import { useEffect, useRef, useState } from "react";

import { accountRequest } from "../account-api";

export const modelRoles = { operator: "Operator", analyst: "Analyst", embedding: "Embeddings" };
type Role = keyof typeof modelRoles;
export type Choice = { mode: "local" | "hosted" | null; provider: string; model: string | null; status?: string };
export type ModelChoices = Record<Role, Choice>;
export type ModelNotice = { id: string; roles: Partial<ModelChoices> };

const providers: Record<string, string> = { ollama: "Ollama", openai: "OpenAI" };
const states: Record<string, string> = {
  available: "Available",
  not_configured: "Model not configured",
  invalid_configuration: "Invalid provider or endpoint configuration",
  model_unavailable: "Model unavailable",
  unsupported_model: "Model does not support this role",
  local_only_required: "Ollama must run in local-only mode with a local model",
  credentials_missing: "Provider credentials missing",
  credentials_rejected: "Provider rejected credentials or access",
  unavailable: "Provider unavailable",
  timeout: "Provider timed out",
  busy: "Provider busy",
  invalid_response: "Provider returned an invalid response",
};

function selection(choice: Choice) {
  return [choice.mode, providers[choice.provider], choice.model].filter(Boolean).join(" · ") ||
    "Invalid provider configuration";
}

export function ModelChoicesView({ choices }: { choices: ModelChoices }) {
  return <ul className="model-choices">
    {(Object.keys(modelRoles) as Role[]).map(role => <li key={role}>
      <strong>{modelRoles[role]}</strong> · {selection(choices[role])}
      {choices[role].status && <> · {states[choices[role].status] ?? "Status unavailable"}</>}
    </li>)}
  </ul>;
}

export function ModelStatus({ username, close }: { username: string; close: () => void }) {
  const [models, setModels] = useState<ModelChoices | null>();
  const [attempt, setAttempt] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => {
    const controller = new AbortController();
    accountRequest<ModelChoices>(username, "auth/models/status", controller.signal).then(data => {
      if (!controller.signal.aborted) setModels(data);
    }).catch(() => {
      if (!controller.signal.aborted) setModels(null);
    });
    return () => controller.abort();
  }, [username, attempt]);
  return <section className="surface model-status" aria-labelledby="model-status-heading">
    <h2 id="model-status-heading" tabIndex={-1} ref={heading}>Model status</h2>
    {models ? <ModelChoicesView choices={models} /> :
      <p role="status">{models === null ? "Unable to check model status." : "Checking model status…"}</p>}
    <div className="choices">
      <button type="button" disabled={models === undefined}
        onClick={() => { setModels(undefined); setAttempt(value => value + 1); }}>Refresh status</button>
      <button type="button" onClick={close}>Close model status</button>
    </div>
  </section>;
}

export function ModelChangeNotice({ notice, username, openStatus, refresh }: {
  notice: ModelNotice; username: string; openStatus: () => void; refresh: () => void;
}) {
  const [dismissed, setDismissed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const request = useRef<AbortController>(null);
  useEffect(() => {
    setBusy(false);
    return () => request.current?.abort();
  }, []);

  async function dismiss() {
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setError(false);
    try {
      await accountRequest(username, `auth/models/notices/${notice.id}/dismiss`, controller.signal, {});
      if (controller.signal.aborted) return;
      setDismissed(true);
      refresh();
    } catch {
      if (!controller.signal.aborted) setError(true);
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  if (dismissed) return null;
  return <section className="surface model-status" aria-labelledby={`notice-${notice.id}`}>
    <h2 id={`notice-${notice.id}`}>Model configuration changed</h2>
    <div role="status"><ul className="model-choices">
      {(Object.entries(notice.roles) as [Role, Choice][]).map(([role, choice]) =>
        <li key={role}>{modelRoles[role]} · {selection(choice)}</li>)}
    </ul></div>
    <p>A hosted provider may receive relevant training records, uploaded passages, conversations
      and sensitive profile information when handling a request.</p>
    {error && <p role="alert">Could not dismiss the notice. Try again.</p>}
    <div className="choices">
      <button type="button" onClick={openStatus}>View model status</button>
      <button type="button" disabled={busy} onClick={dismiss}>Dismiss notice</button>
    </div>
  </section>;
}
