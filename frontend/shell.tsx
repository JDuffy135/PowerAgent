import { useEffect, useLayoutEffect, useRef, useState, type FormEvent } from "react";

const kinds = {
  workouts: "Workouts", nutrition: "Nutrition", bodyweight: "Bodyweight",
  measurements: "Limb Measurements",
};
type Kind = keyof typeof kinds;
const types = Object.keys(kinds) as Kind[];
type Page = "Upload" | "Trends" | "Profile";
const destinations = ["Upload", "Trends", "Chat"] as const;
export type Account = { username: string; setupComplete: boolean; recordTypes: Kind[] };

export function isAccount(value: Partial<Account> | null): value is Account {
  return typeof value?.username === "string" && value.username.length > 0 &&
    typeof value.setupComplete === "boolean" && Array.isArray(value.recordTypes) &&
    value.recordTypes.every(kind => types.includes(kind));
}

function Upload({ kind, select }: { kind: Kind; select: (kind: Kind) => void }) {
  const [method, setMethod] = useState("Enter manually");
  return <>
    <div className="choices" role="group" aria-label="Record type">
      {types.map(key => <button key={key} aria-pressed={kind === key}
        onClick={() => select(key)}>{kinds[key]}</button>)}
    </div>
    <section className="surface">
      <h2>{kinds[kind]}</h2>
      <div className="choices" role="group" aria-label="Entry method">
        {["Enter manually", "Import text file"].map(item =>
          <button key={item} aria-pressed={item === method} onClick={() => setMethod(item)}>{item}</button>)}
      </div>
      <p role="status">{method === "Enter manually" ? "Manual entry" : "File import"} for
        {" "}{kinds[kind]} is still in development.</p>
    </section>
  </>;
}

function Trends({ records, openUpload }: { records: Kind[]; openUpload: (kind: Kind) => void }) {
  const [kind, setKind] = useState<Kind>(records[0] ?? "workouts");
  const [range, setRange] = useState("All dates");
  return <>
    <div className="filters">
      <label>Record type
        <select value={kind} onChange={e => setKind(e.target.value as Kind)}>
          {types.map(key => <option key={key} value={key}>{kinds[key]}</option>)}
        </select>
      </label>
      <label>Date range
        <select value={range} onChange={e => setRange(e.target.value)}>
          {["All dates", "Last 28 days", "Last 12 months"].map(item => <option key={item}>{item}</option>)}
        </select>
      </label>
    </div>
    <section className="surface">
      <h2>{kinds[kind]} · {range}</h2>
      {records.includes(kind) ?
        <p role="status">You have saved records of this type. Charts and date filtering are still in development.</p> :
        <><p role="status">No {kinds[kind].toLowerCase()} records yet.</p>
          <button onClick={() => openUpload(kind)}>Go to Upload · {kinds[kind]}</button></>}
    </section>
  </>;
}

function Chat({ full, toggleFull, close, drafts, setDrafts }: {
  full: boolean; toggleFull: () => void; close: () => void;
  drafts: string[]; setDrafts: (drafts: string[]) => void;
}) {
  const [active, setActive] = useState(0);
  const dirty = drafts.some(Boolean);
  useEffect(() => {
    if (!dirty) return;
    function warn(event: BeforeUnloadEvent) {
      event.preventDefault();
      event.returnValue = true;
    }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  return <>
    <div className="chat-actions">
      <button onClick={toggleFull}>{full ? "Return to panel" : "Expand to full screen"}</button>
      {!full && <button onClick={close}>Close panel</button>}
    </div>
    <label>Conversation
      <select value={active} onChange={e => setActive(Number(e.target.value))}>
        {drafts.map((_, i) => <option key={i} value={i}>Conversation {i + 1}</option>)}
      </select>
    </label>
    <button onClick={() => { setActive(drafts.length); setDrafts([...drafts, ""]); }}>
      New conversation
    </button>
    <label>Draft question
      <textarea rows={6} value={drafts[active]} aria-describedby="draft-info"
        onChange={e => setDrafts(drafts.map((d, i) => i === active ? e.target.value : d))} />
    </label>
    <p id="draft-info">Drafts stay in this tab until you reload or sign out. Sending questions is not available yet.</p>
  </>;
}

export function Shell({ account, signOut }: {
  account: Account; signOut: (event: FormEvent<HTMLFormElement>) => void;
}) {
  // Capture the entry route once. Finishing setup in this session stays on Upload,
  // even when the first weigh-in arrives in the same response.
  const [page, setPage] = useState<Page>(() =>
    account.setupComplete && account.recordTypes.length ? "Trends" : "Upload");
  const [upload, setUpload] = useState<Kind>("workouts");
  const [chat, setChat] = useState<"closed" | "panel" | "full">("closed");
  const [drafts, setDrafts] = useState([""]);
  const [menu, setMenu] = useState(false);
  const avatar = useRef<HTMLButtonElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const chatHeading = useRef<HTMLHeadingElement>(null);
  const full = chat === "full";
  const current = full ? "Chat" : page;

  useEffect(() => {
    if (!menu) return;
    function dismiss(event: Event) {
      if (!avatar.current?.parentElement?.contains(event.target as Node)) setMenu(false);
    }
    document.addEventListener("pointerdown", dismiss);
    document.addEventListener("focusin", dismiss);
    return () => {
      document.removeEventListener("pointerdown", dismiss);
      document.removeEventListener("focusin", dismiss);
    };
  }, [menu]);

  const focusAfterNavigation = useRef<typeof heading | typeof opener | null>(null);
  useLayoutEffect(() => {
    focusAfterNavigation.current?.current?.focus();
    focusAfterNavigation.current = null;
  });

  function go(next: Page | "Chat") {
    setMenu(false);
    const cover = chat === "panel" && window.matchMedia?.("(max-width: 48rem)").matches;
    if (next === "Chat") setChat("full");
    else {
      setPage(next);
      if (full || cover) setChat("closed");
    }
    const target = next === "Chat" ? chatHeading : heading;
    if (current === next && !menu && !cover) target.current?.focus();
    else focusAfterNavigation.current = target;
  }

  function panel(open: boolean) {
    setChat(open ? "panel" : "closed");
    focusAfterNavigation.current = open ? chatHeading : opener;
  }

  if (!account.setupComplete) return <main>
    <header>PowerAgent</header>
    <small>Signed in as {account.username}</small>
    <h1>Profile setup</h1>
    <p>Setup is incomplete. The next step will ask for your date of birth, gender,
      height, bodyweight and preferred units. This form is still in development.</p>
    <form onSubmit={signOut}><button>Sign out</button></form>
  </main>;

  return <div className="shell" onKeyDown={event => {
    if (event.key !== "Escape") return;
    if (menu) { setMenu(false); avatar.current?.focus(); }
    else if (chat === "panel") panel(false);
    else if (full) panel(true);
  }}>
    <header className="bar">
      <strong><span aria-hidden="true">❚┃━┃❚</span>PowerAgent</strong>
      <nav aria-label="Main">
        {destinations.map(item => <button key={item} onClick={() => go(item)}
          aria-current={current === item ? "page" : undefined}>{item}</button>)}
      </nav>
      <div className="account">
        <button className="avatar" ref={avatar} aria-label="Profile" aria-expanded={menu}
          aria-controls="account-options" aria-current={current === "Profile" ? "page" : undefined}
          onClick={() => setMenu(!menu)}>{account.username[0].toUpperCase()}</button>
        <div id="account-options" hidden={!menu}>
          <small>Signed in as {account.username}</small>
          <button onClick={() => go("Profile")}>View profile</button>
          <form id="sign-out" onSubmit={e => {
            e.preventDefault();
            if (!drafts.some(Boolean) ||
                window.confirm("Discard your unsent drafts and sign out?")) signOut(e);
          }}><button>Sign out</button></form>
        </div>
      </div>
    </header>
    <div className={'workspace ' + chat}>
      <main hidden={full} className="page">
        <div className="page-title">
          <h1 tabIndex={-1} ref={heading}>{page}</h1>
          <button ref={opener} aria-expanded={chat === "panel"} aria-controls="chat"
            onClick={() => panel(chat !== "panel")}>{chat === "panel" ? "Hide chat panel" : "Open chat panel"}</button>
        </div>
        <div hidden={page !== "Upload"}><Upload kind={upload} select={setUpload} /></div>
        <div hidden={page !== "Trends"}><Trends records={account.recordTypes}
          openUpload={kind => { setUpload(kind); go("Upload"); }} /></div>
        <section className="surface" hidden={page !== "Profile"}>
          <h2>{account.username}</h2>
          <p>Profile settings and unit preferences are still in development.</p>
        </section>
      </main>
      <section role={full ? "main" : "complementary"} id="chat" aria-label="Chat"
        hidden={chat === "closed"} className="surface">
        <h1 ref={chatHeading} tabIndex={-1}>Chat</h1>
        <Chat drafts={drafts} setDrafts={setDrafts} full={full} toggleFull={() => full ? panel(true) : go("Chat")} close={() => panel(false)} />
      </section>
    </div>
  </div>;
}
