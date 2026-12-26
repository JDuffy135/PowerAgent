import { useEffect, useState } from "react";
import { accountRequest } from "../account-api";
import type { Options } from "../trends/trend-data";
import type { Target } from "./search";
import type { Turn } from "./chat";

type Link = Target & {date: string};
export type Memory = {
  id: string; revision: number; kind: string; statement: string; status: string; origin: string; discussed: string;
  messages: Link[]; evidence: Link[]; exercise?: string; wording?: string; context?: string;
  scope: { topic?: string; filters?: Record<string, unknown>; metric?: string };
};
export type Write = (data: object) => Promise<void>;
type Controls = { save: Write; open: (target: Target) => void; review: (id: string) => void; busy: boolean };

function Item({ item, save, open, busy, review }: Controls & {item: Memory}) {
  const { id, revision, kind } = item;
  const [draft, setDraft] = useState<Memory & {original:string}>();
  const [meaning, generalize] = useState(false);
  const conflict = draft && draft.revision !== revision;
  const stale = item.status === "needs_review";
  return <article>
    <small>{kind} · {item.origin} · {item.discussed} · {item.exercise} {stale ? "Needs review" : item.status}</small>
    {item.wording && <p>“{item.wording}” · {item.context}</p>}
    <p><strong>{item.statement}</strong></p>
    {item.scope.topic && <p>{item.scope.topic} · {item.scope.metric}</p>}
    {item.scope.filters && <small>{Object.entries(item.scope.filters).filter(([k]) => k !== "exercise_id")
      .map(([k,v]) => k.replaceAll("_"," ") + " " + v).join(" · ")}</small>}
    <div>{[...item.messages, ...item.evidence].map((source,i) =>
      <button key={i} className="citation" onClick={() => open(source)}>{source.kind} · {source.date}
        {source.revision && " · rev " + source.revision}</button>)}</div>
    {stale && kind === "interpretation" && <p className="gap">Evidence changed. The earlier interpretation remains historical until you approve a replacement.</p>}
    {stale && kind === "correction" && <p className="gap">The wording changed. Clarify the current occurrence in Search.</p>}
    {draft ? <form onSubmit={event => {
      event.preventDefault();
      void save({ action: meaning ? "meaning" : "edit", id, revision, statement: draft.statement,
        wording: draft.wording || "", context: draft.context || "" }).then(() => setDraft(undefined)).catch(() => {});
    }}>
      {conflict && <p role="alert">When opened · {draft.original}<br/>Currently saved · {item.statement}. Review your edit before saving again.</p>}
      {(meaning || kind === "meaning") && <>
        <label>Wording<input required value={draft.wording} onChange={e => setDraft({...draft, wording:e.target.value})}/></label>
        <label>Context<input required value={draft.context ?? ""} onChange={e => setDraft({...draft, context:e.target.value})}/></label>
      </>}
      <label>Your edit<textarea required value={draft.statement} onChange={e => setDraft({...draft, statement:e.target.value})}/></label>
      <div className="choices"><button disabled={busy}>{meaning ? "Save reusable meaning" : "Save correction"}</button>
        <button type="button" onClick={() => setDraft(undefined)}>Cancel</button></div>
    </form> : <div className="choices">
      {stale && kind === "interpretation" && <button disabled={busy} onClick={() => review(id)}>Revisit with current evidence</button>}
      <button disabled={busy} onClick={() => { generalize(false); setDraft({...item, original:item.statement}); }}>Edit</button>
      {kind === "correction" && <button disabled={busy} onClick={() => {
        generalize(true); setDraft({...item, original:item.statement});
      }}>Remember this meaning</button>}
      {["decision","preference"].includes(kind) && item.status === "active" &&
        <button disabled={busy} onClick={() => void save({action:"archive", id, revision}).catch(() => {})}>No longer current</button>}
      <button disabled={busy} onClick={() => {
        if (window.confirm("Remove this memory from recall and search? Original messages and training entries stay readable.")) {
          void save({action:"forget", id, revision}).catch(() => {});
        }
      }}>{kind === "pin" ? "Unpin" : "Forget"}</button>
    </div>}
  </article>;
}

export function Memories({ items, selected, username, ...props }: Controls & {
  items: Memory[]; selected?: string; username: string;
}) {
  const [options, setOptions] = useState<Options>();
  useEffect(() => {
    const controller = new AbortController();
    accountRequest<Options>(username, "analytics/options", controller.signal).then(setOptions).catch(() => {});
    return () => controller.abort();
  }, [username]);
  return <section aria-label="Saved memories">
    <p>Preferences and decisions are saved automatically. Remember saves an assistant inference. These controls leave training records unchanged.</p>
    <details><summary>Pin a preferred setup</summary>
      <form onSubmit={event => {
        event.preventDefault();
        const form = event.currentTarget;
        void props.save({action:"pin", ...Object.fromEntries(new FormData(form))}).then(() => form.reset()).catch(() => {});
      }}>
        <label>Exercise to pin<select name="exercise_id" required>
          <option value="">Choose a specific exercise</option>
          {options?.exercises.map(e => <option key={e.id} value={e.id}>{[e.name,e.machine,e.grip,e.distinguishing_label].filter(Boolean).join(" · ")}</option>)}
        </select></label>
        <label>Preferred setup or cue<input required name="statement"/></label>
        <button disabled={props.busy}>Pin setup</button>
      </form>
    </details>
    {selected && !items.some(item => item.id === selected) && <p>Memory unavailable.</p>}
    {!items.length && <p>No saved memories.</p>}
    {[...items].sort((a,b) => Number(b.id===selected)-Number(a.id===selected))
      .map(item => <Item key={item.id} item={item} {...props}/>)}
  </section>;
}

export type Preview = { token: string; messages: Turn[]; remove: Memory[]; keep: Memory[] };
export function Deletion({ preview, cancel, confirm }: {preview: Preview; cancel: () => void; confirm: () => void}) {
  return <section>
    <h2>Delete conversation permanently?</h2>
    <p>Training records stay. Messages and search entries will be removed. Replies quoting this exchange in other chats will become unavailable. No separate summaries are stored. This cannot be undone.</p>
    <details><summary>Messages to remove ({preview.messages.length} exchanges)</summary>
      {preview.messages.map(t => <article key={t.id}><strong>{t.question}</strong>
        {t.reply && [...t.reply.lines,...t.reply.evidence].map((l,i) => <p key={i}>{l.text}</p>)}</article>)}
    </details>
    <h3>Memories to remove ({preview.remove.length})</h3>
    {preview.remove.map(m => <p key={m.id}>{m.statement}</p>)}
    <h3>Independent support remains ({preview.keep.length})</h3>
    {preview.keep.map(m => <p key={m.id}>{m.statement}</p>)}
    <div className="choices"><button onClick={cancel}>Cancel</button><button className="danger" onClick={confirm}>Delete permanently</button></div>
  </section>;
}
