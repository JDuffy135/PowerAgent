import { useEffect, useRef, useState } from "react";
import { accountRequest, AccountRequestError } from "../account-api";
import type { Reference } from "../trends/trends";
import { Deletion, Memories, type Memory, type Preview, type Write } from "./memories";
import { Search, type Target } from "./search";

export type Draft = { id?: string; title?: string; text: string; reference?: Reference };
export const written = (draft: Draft) => Boolean(draft.text || draft.reference);

type Line = { inference?: boolean; text: string; sources: (Target & { date: string; approximate?: boolean; set?: number })[] };
export type Turn = {
  review?: string; submitted?: string; excluded?: boolean;
  id: string; conversation_id: string; question: string; status: "active" | "waiting" | "complete" | "stopped" | "outdated";
  attachment?: { tool: string };
  clarify?: { question: string; options: { label: string; id: string }[] };
  reply?: { lines: Line[]; evidence: Line[]; gaps: string[]; scope: string[]; retry: boolean; expanded: boolean };
};
type Open = (link: Target) => void;

function Lines({ lines, open, remember, offset=0, replacing }: {
  lines: Line[]; open: Open; remember?: (line: number) => void; offset?: number; replacing?: boolean;
}) {
  return lines.map((line, index) => <p key={index}>{line.text}{" "}
    {line.sources.map((link, i) => <button className="citation" key={i} onClick={() => open(link)}>
      {link.approximate && "≈"}{link.date}{link.set && " · set " + link.set}
    </button>)}
    {line.inference && remember && <button onClick={() => remember(offset+index)}>{replacing ? "Confirm replacement" : "Remember"}</button>}
  </p>);
}

function Exchange({ turn, latest, send, open, busy, save, memory }: {
  save: Write; memory?: Memory;
  turn: Turn; latest: boolean; send: (fields: object) => void; open: Open; busy: boolean;
}) {
  const { reply, clarify, status } = turn;
  const [declined, setDeclined] = useState(false);
  const [expanded, setExpanded] = useState(Boolean(reply?.expanded));
  useEffect(() => { if (reply?.expanded) setExpanded(true); }, [reply?.expanded]);
  const stale = status === "outdated";
  function remember(line: number) {
    if (memory && !window.confirm("Replace this historical interpretation with the selected inference?")) return;
    void save({action:memory ? "replace" : "remember", line, request_id:turn.id,
      id:memory?.id, revision:memory?.revision}).catch(() => {});
  }
  const controls = turn.excluded || declined || busy || (turn.review && memory?.status !== "needs_review") ? {} :
    {remember, replacing:Boolean(memory)};
  return <article id={"message-"+turn.id} tabIndex={-1}>
    <small>{turn.submitted && new Date(turn.submitted).toLocaleString()} {turn.excluded && " · Excluded from assistant recall"}</small>
    {memory?.status === "needs_review" && <>
      <blockquote>Needs review · {memory.statement}</blockquote>
      {declined ? <p>Earlier interpretation kept for review.</p> :
        <button onClick={() => setDeclined(true)}>Keep earlier interpretation flagged</button>}
    </>}
    <div className="question">{turn.question}{turn.attachment && <small> · {turn.attachment.tool} reference</small>}</div>
    {status === "active" && <p role="status">Checking saved evidence…</p>}
    {stale && <p role="status">Potentially outdated. The evidence changed or a source is unavailable.</p>}
    {status === "stopped" && <p role="status">Generation stopped. Your question is saved.</p>}
    {reply && <>
      <Lines {...controls} lines={reply.lines} open={open} />
      <small>{reply.scope.join(" · ")}</small>
      {reply.gaps.map((gap, i) => <p className="gap" key={i}>{gap}</p>)}
      {reply.evidence.length > 0 && <details open={expanded} onToggle={e => setExpanded(e.currentTarget.open)}>
        <summary>Show evidence ({reply.evidence.length})</summary>
        {expanded && <Lines {...controls} offset={reply.lines.length} lines={reply.evidence} open={open} />}
      </details>}
    </>}
    {clarify && <><p>{clarify.question}</p>
      {latest && <div className="choices">{clarify.options.map(item =>
        <button key={item.id} disabled={busy} onClick={() => send({ choice: item.id })}>{item.label}</button>)}</div>}
    </>}
    {!turn.excluded && (stale || status === "stopped" || reply?.retry || clarify) &&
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
  const [manage, setManage] = useState(false);
  const [memories, setMemories] = useState<Memory[]>([]);
  const [selected, setSelected] = useState<string>();
  const [preview, setPreview] = useState<Preview>();
  const [revision, refresh] = useState(0);
  const [saving, setSaving] = useState(false);
  const initialized = useRef(false);
  const jump = useRef("");
  const lastShown = useRef<string | undefined>(undefined);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [current, setCurrent] = useState(0);
  const [pending, setPending] = useState<{ id: string; draft: number; sent?: Draft }>();
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const lifetime = useRef(new AbortController());
  const latest = active === current ? turns.at(-1) : undefined;
  const busy = saving || active !== current || !ready || Boolean(pending) || latest?.status === "active";
  const draftsRef = useRef(drafts);
  draftsRef.current = drafts;
  const submitted = useRef(false);
  const list = useRef<HTMLDivElement>(null);
  useEffect(() => {
    lifetime.current = new AbortController();
    return () => lifetime.current.abort();
  }, []);
  useEffect(() => {
    if (reference) { setSearch(false); setManage(false); setPreview(undefined); }
  }, [reference]);

  useEffect(() => {
    if (!visible || (!manage && !turns.some(t => t.review))) return;
    const controller = new AbortController();
    accountRequest<Memory[]>(username, "chat/memories", controller.signal)
      .then(items => { if (!controller.signal.aborted) setMemories(items); })
      .catch(() => { if (!controller.signal.aborted) setError("Could not load saved memories."); });
    return () => controller.abort();
  }, [manage, visible, revision, attempt, turns, username]);

  useEffect(() => {
    if (!visible || pending) return;
    const controller = new AbortController();
    setReady(false);
    setError(old => old === "Could not reconnect to Chat." ? "" : old);
    async function load() {
      const {signal} = controller;
      const saved = await accountRequest<{id:string; title:string; updated:string}[]>(username, "chat/conversations", signal);
      if (signal.aborted) return;
      const id = draftsRef.current[active].id ?? (!initialized.current ? saved[0]?.id : undefined);
      const data = id ? await accountRequest<Turn[]>(username, "chat?conversation_id="+id, signal) : [];
      if (signal.aborted) return;
      initialized.current = true;
      const next = draftsRef.current.map((d,i) => i === active ? {...d,id} : {...d});
      for (const entry of saved) {
        const title = entry.updated.slice(0,10) + " · " + entry.title;
        const existing = next.find(d => d.id === entry.id);
        if (existing) existing.title = title;
        else next.push({text:"",id:entry.id,title});
      }
      setDrafts(next);
      setCurrent(active);
      setTurns(data);
      setReady(true);
    }
    load().catch(() => {
      if (!controller.signal.aborted) {
        setTurns([]);
        setError("Could not reconnect to Chat.");
      }
    });
    return () => controller.abort();
  }, [visible, username, active, attempt, pending, revision]);

  function received(turn: Turn, request: NonNullable<typeof pending>) {
    if (lifetime.current.signal.aborted) return;
    setDrafts(draftsRef.current.map((d,i) => i === request.draft ?
      { ...(d === request.sent ? {text:""} : d), id:turn.conversation_id } : d));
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
    if (jump.current && ready && active === current) {
      const article = document.getElementById("message-"+jump.current);
      article?.focus();
      if (article && list.current) list.current.scrollTop = article.offsetTop;
      jump.current = "";
      lastShown.current = latest?.id;
    } else if (list.current && latest && latest.id !== lastShown.current) {
      lastShown.current = latest.id;
      list.current.scrollTop = list.current.lastElementChild instanceof HTMLElement ?
        list.current.lastElementChild.offsetTop : list.current.scrollHeight;
    }
  }, [latest?.id, ready, active]);

  async function send(fields?: object) {
    if (busy || submitted.current) return;
    const request = { id: crypto.randomUUID(), draft: active, sent: fields ? undefined : drafts[active] };
    submitted.current = true;
    setPending(request);
    setError("");
    try {
      const turn = await accountRequest<Turn>(username, "chat", lifetime.current.signal, {
        id: request.id, previous_id: latest?.id, conversation_id: drafts[active].id ?? crypto.randomUUID(),
        ...(fields ?? { text, reference }),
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

  function open(link: Target) {
    if (link.kind === "memories") {
      setSelected(link.id); setManage(true); setSearch(false);
    } else if (link.kind === "conversations" && link.conversation_id) {
      const index = drafts.findIndex(d => d.id === link.conversation_id);
      if (index < 0) setDrafts([...drafts, {id:link.conversation_id,text:""}]);
      jump.current = link.id;
      setReady(false);
      setActive(index < 0 ? drafts.length : index);
      setManage(false); setSearch(false); setAttempt(x => x+1);
    } else openSource(link);
  }

  const save: Write = async fields => {
    if (saving) return;
    setSaving(true); setError("");
    const payload = {submission_id:crypto.randomUUID(), ...fields};
    const write = () => accountRequest<{id:string}>(username, "chat/memories", lifetime.current.signal, payload);
    try {
      const saved = await write().catch(reason => {
        if (reason instanceof AccountRequestError) throw reason;
        return write(); // the same submission ID checks a lost acknowledgement
      });
      setSelected("action" in fields && fields.action === "forget" ? undefined : saved.id);
      setManage(true); setSearch(false); refresh(x => x+1);
    } catch (reason) {
      setError(reason instanceof AccountRequestError ? reason.message : "Could not check whether the memory was saved.");
      setAttempt(x => x+1);
      throw reason;
    } finally { setSaving(false); }
  };

  async function deletion(token?: string) {
    setSaving(true);
    try {
      const data = await accountRequest<Preview>(username,"chat/delete",lifetime.current.signal,
        {conversation_id:drafts[active].id,token});
      if (!token) { setPreview(data); return; }
      setPreview(undefined); setTurns([]); setMemories([]); setReady(false);
      setDrafts(draftsRef.current.map((d,i) => i === active ? {text:d.text, reference:d.reference} : d));
      refresh(x => x+1);
    } catch (reason) {
      setPreview(undefined);
      setError(reason instanceof AccountRequestError ? reason.message : "Check the conversation before trying again.");
      setAttempt(x => x+1);
    } finally { setSaving(false); }
  }

  return <>
    <div className="chat-actions">
      <button onClick={toggleFull}>{full ? "Return to panel" : "Expand to full screen"}</button>
      {!full && <button onClick={close}>Close panel</button>}
      {!preview && <>
        <button aria-pressed={search} onClick={() => { setSearch(!search); setManage(false); }}>{search ? "Back to conversation" : "Search"}</button>
        <button aria-pressed={manage} onClick={() => { setManage(!manage); setSelected(undefined); setSearch(false); }}>{manage ? "Back to conversation" : "Saved memories"}</button>
      </>}
    </div>
    {error && <p role="alert">{error} {!pending && <button onClick={() => setAttempt(x => x + 1)}>Reconnect</button>}</p>}
    <Search visible={visible && search} username={username} open={open} save={save} revision={revision}/>
    {manage && <Memories username={username} items={memories} selected={selected} save={save} open={open} busy={busy}
      review={id => {setManage(false); void send({review:id});}}/>}
    {preview && <fieldset disabled={saving}><Deletion preview={preview} cancel={() => setPreview(undefined)}
      confirm={() => void deletion(preview.token)}/></fieldset>}
    <div hidden={search || manage || !!preview}>
      <div className="choices">
        <label className="conversation">Conversation
          <select disabled={!!pending || saving} value={active} onChange={e => setActive(Number(e.target.value))}>
            {drafts.map((d, i) => <option key={i} value={i}>{d.title || "Conversation " + (i+1)}{written(d) && " · draft"}</option>)}
          </select>
        </label>
        <button disabled={!!pending || saving} onClick={() => { initialized.current = true; setActive(drafts.length); setDrafts([...drafts, { text: "" }]); }}>New conversation</button>
        {drafts[active].id && <button className="danger" disabled={saving || !!pending} onClick={() => void deletion()}>Delete conversation</button>}
      </div>
      {active === current && turns.length > 0 && <div className="exchanges" aria-label="Messages" role="log" tabIndex={0} ref={list}>
        {turns.map(turn => <Exchange key={turn.id} turn={turn} latest={latest === turn} send={send} busy={busy} open={open} save={save} memory={memories.find(m => m.id === turn.review)} />)}
      </div>}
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
      <p id="draft-info">Drafts stay in this tab until reload or sign-out. Sent messages and replies are saved in each conversation. Open a dated source to make corrections.</p>
    </div>
  </>;
}
