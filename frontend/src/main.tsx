import { Activity, useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Shell, isAccount, type Account } from "./shell";
import { createRoot } from "react-dom/client";
import { ModelChoicesView, type ModelChoices } from "./account/model-status";

type Mode = "login" | "register" | "reset";

type Disclosure = { choices: ModelChoices; revision: string };
const titles = { login: "Sign in", register: "Create account", reset: "Reset password" };
const tabs = new BroadcastChannel("poweragent-session");

async function api(path: string, body?: object) {
  return fetch("/api/auth/" + path, {
    cache: "no-store",
    signal: AbortSignal.timeout(10000),
    ...(body && {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-PowerAgent": "1" },
      body: JSON.stringify(body),
    }),
  });
}

function Notice() {
  const [models, setModels] = useState<Disclosure | null>();
  useEffect(() => {
    api("models").then(r => r.ok ? r.json() : null).then(setModels).catch(() => setModels(null));
  }, []);
  return <>
    <p>The installation owner chooses the AI models. See <a href="#models">model status</a>. A hosted provider may receive relevant
      training records, uploaded passages, conversations and profile details, including
      sensitive information such as drug history. Deleting a record here may leave copies
      with the provider.</p>
    {models ? <div id="models" tabIndex={-1}><strong>Model status</strong>
      <ModelChoicesView choices={models.choices} />
      <input type="hidden" name="modelDisclosure" value={models.revision} />
    </div> : <p role="status">{models === null ? "Model status unavailable. Reload to retry." : "Checking model status…"}</p>}
    <button disabled={!models}>{titles.register}</button>
  </>;
}

function App() {
  const [account, setAccount] = useState<Account>();
  const [mode, setMode] = useState<Mode>("login");
  const [busy, setBusy] = useState(true);
  const [message, setMessage] = useState("");
  const [retryLogout, setRetryLogout] = useState(false);
  const [offline, setOffline] = useState(false);
  const [disclosureAttempt, setDisclosureAttempt] = useState(0);
  const epoch = useRef(0);
  const writing = useRef(false);
  // Focus and session events can fire before React removes the old listeners.
  const logoutPending = useRef(false);

  const refresh = useCallback(async () => {
    if (writing.current || logoutPending.current) return;
    const id = ++epoch.current;
    try {
      const response = await api("session");
      if (!response.ok && response.status !== 401) throw Error();
      const current = response.ok ? await response.json() : undefined;
      if (id !== epoch.current) return;
      if (response.ok && !isAccount(current)) throw Error();
      setAccount(current);
      setOffline(false);
    } catch {
      if (id !== epoch.current) return;
      setOffline(true);
    } finally {
      if (id === epoch.current) setBusy(false);
    }
  }, []);

  useEffect(() => {
    function changed() {
      if (logoutPending.current) return;
      ++epoch.current;
      writing.current = false;
      setAccount(undefined);
      setMessage("");
      setMode("login");
      setBusy(true);
      void refresh();
    }
    if (retryLogout) return;
    function hide() {
      if (logoutPending.current) return;
      ++epoch.current;
      setAccount(undefined);
      setBusy(true);
    }
    tabs.onmessage = changed;
    window.addEventListener("pagehide", hide);
    window.addEventListener("pageshow", changed);
    window.addEventListener("focus", refresh);
    const timer = window.setInterval(refresh, 15000);
    void refresh();
    return () => {
      ++epoch.current;
      tabs.onmessage = null;
      window.removeEventListener("pagehide", hide);
      window.removeEventListener("pageshow", changed);
      window.removeEventListener("focus", refresh);
      clearInterval(timer);
    };
  }, [refresh, retryLogout]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (writing.current) return;
    const form = event.currentTarget;
    const action = account || retryLogout ? "logout" : mode;
    const data = Object.fromEntries(new FormData(form));
    const id = ++epoch.current;
    writing.current = true;
    logoutPending.current = action === "logout";
    setBusy(true);
    setMessage("");
    if (account) setAccount(undefined);
    try {
      const response = await api(action, data);
      const result = await response.json();
      if (id !== epoch.current) return;
      if (!response.ok) {
        if (action === "logout") throw Error();
        setMessage(result.detail);
        if (action === "register" && response.status === 409) setDisclosureAttempt(value => value + 1);
        return;
      }
      form.reset();
      logoutPending.current = false;
      setRetryLogout(false);
      setOffline(false);
      setMode("login");
      if (action === "reset") setMessage("Password changed. Sign in again.");
      tabs.postMessage("changed");
      writing.current = false;
      if (!retryLogout) await refresh();
    } catch {
      if (id === epoch.current) {
        setOffline(true);
        setRetryLogout(action === "logout");
        setMessage(action === "logout" ? "Sign-out unconfirmed. Reconnect and try again." : "");
      }
    } finally {
      if (id === epoch.current) {
        writing.current = false;
        setBusy(false);
      }
    }
  }

  return <>
    {account && <Activity mode={offline ? "hidden" : "visible"}>
      <Shell key={account.username} account={account} signOut={submit} refresh={refresh} />
    </Activity>}
    {(!account || offline) && <main>
    <header><span aria-hidden="true">❚┃━┃❚</span> PowerAgent</header>
    {offline ? <>
      <h1>Connection lost</h1>
      <p role="alert">{message || "Unable to confirm your session."}</p>
      {retryLogout ? <form onSubmit={submit}><button disabled={busy}>Retry sign out</button></form>
        : <button onClick={refresh}>Check session</button>}
    </> : busy && !writing.current ? <p role="status">Checking session…</p> :
      <form key={mode} onSubmit={submit} method="post">
        <h1>{titles[mode]}</h1>
        {mode !== "login" && <label>{mode === "register" ? "Invitation" : "Reset"} code
          <input name="code" type="password" autoComplete="one-time-code" required maxLength={128} />
          <span>Ask the installation owner for a single-use code.</span>
        </label>}
        <label>Username
          <input name="username" autoComplete="username" required maxLength={64}
            pattern="[A-Za-z0-9_.\-]+" autoCapitalize="none" />
          {mode === "register" && <span>Use letters A–Z, numbers, dots, underscores or hyphens.</span>}
        </label>
        <label>{mode === "reset" ? "New password" : "Password"}
          <input type="password" name="password" required maxLength={256}
            minLength={mode === "login" ? 1 : 15}
            autoComplete={mode === "login" ? "current-password" : "new-password"} />
          {mode !== "login" && <span>Use at least 15 characters.</span>}
        </label>
        {message && <p role="alert">{message}</p>}
        {mode === "register" ? <fieldset disabled={busy}><Notice key={disclosureAttempt} /></fieldset> :
          <button disabled={busy}>{titles[mode]}</button>}
        <footer>{(mode === "login" ? ["register", "reset"] as const : ["login"] as const).map(next =>
          <button type="button" key={next} disabled={busy} onClick={() => {
            setMessage(""); setMode(next);
          }}>{titles[next]}</button>)}</footer>
      </form>}
  </main>}
  </>;
}

createRoot(document.getElementById("root")!).render(<App />);
