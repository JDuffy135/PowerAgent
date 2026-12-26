import { useEffect, useRef, useState } from "react";
import { accountRequest, AccountRequestError } from "../account-api";
import type { Reference } from "../trends/trends";
import { Search, type Target } from "./search";

export type Draft = { text: string; reference?: Reference };
export const written = (draft: Draft) => Boolean(draft.text || draft.reference);

type Line = { text: string; sources: (Target & { date: string; approximate?: boolean; set?: number })[] };
type Turn = {
  id: string; conversation_id: string; question: string; status: "active" | "waiting" | "complete" | "stopped" | "outdated";
  attachment?: { tool: string };
  clarify?: { question: string; options: { label: string; id: string }[] };
  reply?: { lines: Line[]; evidence: Line[]; gaps: string[]; scope: string[]; retry: boolean; expanded: boolean };
};
type Open = (link: Target) => void;

function Lines({ lines, open }: { lines: Line[]; open: Open }) {
  return lines.map((line, index) => <p key={index}>{line.text}{" "}
    {line.sources.map((link, i) => <button className="citation" key={i} onClick={() => open(link)}>
      {link.approximate && "≈"}{link.date}{link.set && " · set " + link.set}
    </button>)}
  </p>);
}

function Exchange({ turn, latest, send, open, busy }: {
  turn: Turn; latest: boolean; send: (fields: object) => void; open: Open; busy: boolean;
}) {
  const { reply, clarify, status } = turn;
  const [expanded, setExpanded] = useState(Boolean(reply?.expanded));
  useEffect(() => { if (reply?.expanded) setExpanded(true); }, [reply?.expanded]);
  const stale = status === "outdated";
  return <article>
    <div className="question">{turn.question}{turn.attachment && <small> · {turn.attachment.tool} reference</small>}</div>
    {status === "active" && <p role="status">Checking saved evidence…</p>}
    {stale && <p role="status">Potentially outdated. The evidence changed or a source is unavailable.</p>}
    {status === "stopped" && <p role="status">Generation stopped. Your question is saved.</p>}
    {reply && <>
      <Lines lines={reply.lines} open={open} />
      <small>{reply.scope.join(" · ")}</small>
      {reply.gaps.map((gap, i) => <p className="gap" key={i}>{gap}</p>)}
      {reply.evidence.length > 0 && <details open={expanded} onToggle={e => setExpanded(e.currentTarget.open)}>
        <summary>Show evidence ({reply.evidence.length})</summary>
        {expanded && <Lines lines={reply.evidence} open={open} />}
      </details>}
    </>}
    {clarify && <><p>{clarify.question}</p>
      {latest && <div className="choices">{clarify.options.map(item =>
        <button key={item.id} disabled={busy} onClick={() => send({ choice: item.id })}>{item.label}</button>)}</div>}
    </>}
    {(stale || status === "stopped" || reply?.retry || clarify) &&
      <button disabled={busy} onClick={() => send({ retry: turn.id })}>{stale || clarify ? "Run again" : "Retry"}</button>}
  </article>;
}

export function Chat({ username, visible, full, toggleFull, close, drafts, setDrafts, active, setActive, openSource }: {
  username: string; visible: boolean; full: boolean; toggleFull: () => void; close: () => void; active: number;
  setActive: (active: number) => void; drafts: Draft[]; setDrafts: (drafts: Draft[]) => void; openSource: Open;
}) {
  const dirty = drafts.some(written);
  useEffect(() => {
    if (!dirty) return;
    function warn(event: BeforeUnloadEvent) { event.preventDefault(); event.returnValue = true; }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  const { text, reference } = drafts[active];
  const question = useRef<HTMLTextAreaElement>(null);
  const change = (next: Partial<Draft>) => setDrafts(drafts.map((draft, index) => index === active ? { ...draft, ...next } : draft));
  const [search, setSearch] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [current, setCurrent] = useState(0);
  const [pending, setPending] = useState<{ id: string; draft: number; sent?: Draft }>();
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const lifetime = useRef(new AbortController());
  const latest = turns.at(-1);
  const busy = !ready || Boolean(pending) || latest?.status === "active";
  const draftsRef = useRef(drafts);
  draftsRef.current = drafts;
  const submitted = useRef(false);
  const list = useRef<HTMLDivElement>(null);
  useEffect(() => {
    lifetime.current = new AbortController();
    return () => lifetime.current.abort();
  }, []);
  useEffect(() => { if (reference) setSearch(false); }, [reference]);

  useEffect(() => {
    if (!visible || pending) return;
    const controller = new AbortController();
    setReady(false);
    setError(old => old === "Could not reconnect to Chat." ? "" : old);
    accountRequest<Turn[]>(username, "chat", controller.signal).then(data => {
      if (!controller.signal.aborted) {
        setTurns(data);
        setReady(true);
      }
    }).catch(() => { if (!controller.signal.aborted) setError("Could not reconnect to Chat."); });
    return () => controller.abort();
  }, [visible, username, attempt, pending]);

  function received(turn: Turn, request: NonNullable<typeof pending>) {
    if (lifetime.current.signal.aborted) return;
    if (request.sent && request.sent === draftsRef.current[request.draft]) {
      setDrafts(draftsRef.current.map((d, i) => i === request.draft ? { text: "" } : d));
    }
    setTurns(old => [...old.filter(t => t.id !== turn.id && t.conversation_id === turn.conversation_id), turn]);
    setCurrent(request.draft);
    submitted.current = false;
    setPending(undefined);
    setError("");
  }

  // One poll per outstanding ID, independent of panel/full-screen transitions.
  useEffect(() => {
    if (!visible || (pending && submitted.current)) return;
    const id = pending?.id ?? (latest?.status === "active" ? latest.id : undefined);
    if (!id) return;
    const controller = new AbortController();
    let timer: number;
    async function check() {
      try {
        const turn = await accountRequest<Turn>(username, "chat/" + id, controller.signal);
        if (controller.signal.aborted) return;
        if (pending) received(turn, pending);
        else {
          setError("");
          if (turn.status !== "active") setTurns(old => old.map(t => t.id === id ? turn : t));
          else timer = window.setTimeout(check, 900);
        }
      } catch (reason) {
        if (controller.signal.aborted) return;
        if (reason instanceof AccountRequestError && reason.status === 404) {
          setPending(undefined);
          setAttempt(x => x + 1);
          setError("Question unavailable. Check your draft before sending again.");
        } else {
          setError("Connection interrupted. Checking the original request…");
          timer = window.setTimeout(check, 2500);
        }
      }
    }
    timer = window.setTimeout(check, 500);
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [username, latest?.id, latest?.status, pending, visible, attempt]);

  useEffect(() => {
    if (list.current && latest) {
      list.current.scrollTop = list.current.lastElementChild instanceof HTMLElement ?
        list.current.lastElementChild.offsetTop : list.current.scrollHeight;
    }
  }, [latest?.id]);

  async function send(fields?: object) {
    if (busy || submitted.current) return;
    const replace = Boolean(latest && active !== current);
    if (replace && !window.confirm("Replace your saved conversation? Its questions and answers will be removed permanently. Training records and unsent drafts stay.")) return;
    const request = { id: crypto.randomUUID(), draft: active, sent: fields ? undefined : drafts[active] };
    submitted.current = true;
    setPending(request);
    setError("");
    try {
      const turn = await accountRequest<Turn>(username, "chat", lifetime.current.signal, {
        id: request.id, previous_id: latest?.id, conversation_id: replace || !latest ? crypto.randomUUID() : latest.conversation_id,
        replace, ...(fields ?? { text, reference }),
      });
      received(turn, request);
    } catch (reason) {
      submitted.current = false;
      if (reason instanceof AccountRequestError && reason.status && reason.status < 500) {
        setPending(undefined);
        setError(reason.message);
      } else {
        setPending({ ...request });
        setError("Checking whether your question arrived…");
      }
    }
  }

  return <>
    <div className="chat-actions">
      <button onClick={toggleFull}>{full ? "Return to panel" : "Expand to full screen"}</button>
      {!full && <button onClick={close}>Close panel</button>}
      <button aria-pressed={search} onClick={() => setSearch(!search)}>{search ? "Back to conversation" : "Search"}</button>
    </div>
    <Search visible={visible && search} username={username} open={openSource} />
    <div hidden={search}>
      <div className="choices">
        <label>Conversation
          <select value={active} onChange={e => setActive(Number(e.target.value))}>
            {drafts.map((_, i) => <option key={i} value={i}>Conversation {i + 1}{i === current && latest ? " · saved" : ""}</option>)}
          </select>
        </label>
        <button onClick={() => { setActive(drafts.length); setDrafts([...drafts, { text: "" }]); }}>New conversation</button>
      </div>
      {active === current && turns.length > 0 && <div className="exchanges" aria-label="Messages" role="log" tabIndex={0} ref={list}>
        {turns.map(turn => <Exchange key={turn.id} turn={turn} latest={latest === turn} send={send} busy={busy} open={openSource} />)}
      </div>}
      {error && <p role="alert">{error} {!pending && <button onClick={() => setAttempt(x => x + 1)}>Reconnect</button>}</p>}
      {reference && <section className="profile-group" aria-label="Attached reference">
        <strong>Asking about · {reference.label}</strong>
        {reference.details.length > 0 && <ul>{reference.details.map((item, index) => <li key={index}>{item}</li>)}</ul>}
        <div className="choices">
          {reference.source && <button onClick={() => openSource(reference.source!)}>Open source</button>}
          <button onClick={() => { change({ reference: undefined }); question.current?.focus(); }}>Remove reference</button>
        </div>
      </section>}
      <form onSubmit={event => { event.preventDefault(); void send(); }}>
        <label>Draft question
          <textarea ref={question} rows={3} required maxLength={4000} value={text} aria-describedby="draft-info"
            placeholder="Ask about your saved training" onChange={e => change({ text: e.target.value })} />
        </label>
        <button disabled={busy || !text.trim()}>{pending ? "Sending…" : "Send question"}</button>
      </form>
      <p id="draft-info">Drafts stay in this tab until reload or sign-out. Only the active conversation is saved. Open a dated source to make corrections.</p>
    </div>
  </>;
}
