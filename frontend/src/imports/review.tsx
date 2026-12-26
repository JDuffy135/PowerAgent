import { useState } from "react";
import { RecordDetails, type RecordPreview, type Preview, type PreviewQuestion } from "./preview";
import { fieldsOf, showValue, type Values } from "../records/source-values";
import { sourceHref } from "../records/source-editor";
import { DateField } from "../date-field";

export type IndexEntry = { id: string; kind: Review["kind"]; started: string; saved: boolean; unresolved: boolean };
export type Decision = { action: string; ids?: string[]; value?: string; alias?: boolean; remember?: boolean; block?: string; details?: Record<string, string> };
type Counts = Record<"new" | "update" | "omitted" | "unchanged" | "withheld" | "unresolved" | "conflict", number>;
type Choice = { value: string; label: string };
type Member = { id: string; date: string; source: string; label: string; time?: string;
  saved?: boolean; excerpt?: string; values?: object };
type Question = PreviewQuestion & { id: string; code: string; message: string; choices: Choice[]; group?: string;
  library?: boolean; record?: string; edit?: string; date?: string; members?: Member[]; proposed?: object; target?: object; observed?: string[]; session_count?: number };
type Staged = RecordPreview & { excerpt: string; action: string; deleted?: boolean; reason?: string;
  pending: string[]; linked?: { upload_id: string; pending: boolean }; target?: string;
  current?: object; original?: object; candidates?: { id: string; values: object }[]; repeated?: string[];
  fragment?: boolean; block_id?: string; create_block?: string; details?: Record<string, string> };
export type Review = Omit<Preview, "questions" | "records"> & {
  warning?: string; id: string; revision: number; token: string; summary: boolean; position: number; totals: Counts;
  kind: "workouts" | "nutrition" | "bodyweight" | "measurements"; records: Staged[];
  questions: Question[]; review_units: boolean; receipt?: { totals: Counts };
  library: { id: string; name: string; machine?: string; manufacturer?: string; grip?: string }[];
  proposals?: { name: string; starts_on: string; ends_on: string | null; observed: string[] }[];
  closures?: { name: string; end: string; displaced: object[] }[];
  moves: { id: string; date: string; block_id?: string }[]; blocks: { id: string; name: string }[];
};
type Decide = (d: Decision) => void;

function CountsView({ totals }: { totals: Counts }) {
  return <p role="status">{totals.new} new · {totals.update} updates · {totals.unchanged} unchanged
    {" · "}{totals.omitted} omitted · {totals.withheld} withheld · {totals.unresolved} unresolved questions
    {totals.conflict > 0 && ` · ${totals.conflict} conflicts`}</p>;
}

function Evidence({ label, value }: { label: string; value?: object }) {
  if (!value) return null;
  const snapshot = value as { original?: Values; values?: Values };
  function fields(values: Values) {
    return <dl>{fieldsOf(values).filter(item => item.value != null && item.value !== "").map((item, index) =>
      <div key={index}><dt>{item.label}</dt><dd>{showValue(item.value)}</dd></div>)}</dl>;
  }
  return <details><summary>{label}</summary>
    {snapshot.original && <><strong>Original entry</strong>{fields(snapshot.original)}<strong>Current entry</strong></>}
    {fields(snapshot.values ?? value as Values)}
  </details>;
}

function DateEdit({ member, decide, review }: { member: Member; decide: Decide; review: Review }) {
  const [day, setDay] = useState(member.date);
  const [block, setBlock] = useState("");
  return <article>
    <h5>{member.saved ? "Saved" : "Incoming"} · {member.label} {member.time}</h5>
    <p>Original {member.source} · Current {member.date}</p>
    {member.excerpt && <blockquote>{member.excerpt}</blockquote>}
    <Evidence label="Saved session and activities" value={member.values} />
    <div className="choices">
      <DateField label={`New date for ${member.label}`} past value={day} onChange={e => setDay(e.target.value)} />
      {member.saved && <label>Block after edit<select value={block} onChange={e => setBlock(e.target.value)}>
        <option value="">Use date</option><option value="none">Leave unassigned</option>
        {review.blocks.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}
      </select></label>}
      <button disabled={!day || day === member.date}
        onClick={() => decide({ action: "date", ids: [member.id], value: day, block })}>Edit date</button>
    </div>
  </article>;
}

function Correction({ record, decide }: { record: Staged; decide: Decide }) {
  const [text, setText] = useState(record.excerpt);
  return <details><summary>Correct entry</summary>
    <label>Complete dated entry with units<textarea rows={5} value={text} onChange={e => setText(e.target.value)} /></label>
    <p>Replaces this staged interpretation and its decisions. The original excerpt stays available.</p>
    <button onClick={() => decide({ action: "correct", ids: [record.id], value: text })}>Preview correction</button>
  </details>;
}

function Answer({ review, question: q, decide }: { review: Review; question: Question; decide: Decide }) {
  const [selected, setSelected] = useState<string[]>([]);
  const [group, setGroup] = useState<string[]>([]);
  const [details, setDetails] = useState<Record<string, string>>({});
  const [choice, setChoice] = useState("");
  const [alias, setAlias] = useState(false);
  const [remember, setRemember] = useState(false);
  const [text, setText] = useState("");
  const record = review.records.find(r => r.id === q.record);
  const matches = q.group ? review.questions.filter(item => item.group === q.group) : [];
  const choices = [...q.choices];
  if (q.library) for (const e of review.library) {
    if (!choices.some(c => c.value === e.id)) choices.push({ value: e.id,
      label: [e.name, e.manufacturer, e.machine, e.grip].filter(Boolean).join(" · ") });
  }
  function answer(value: string, ids = [q.id]) {
    decide({ action: "answer", ids, value, alias, remember,
      details: Object.fromEntries(Object.entries(details).filter(([, v]) => v.trim())) });
  }
  const name = (c: Choice) => {
    const target = c.value.split(":")[1];
    if (target) return c.label + " · " + target.slice(0, 8);
    return c.value === "skip" && review.receipt ? "Decline" : c.label;
  };
  return <section className="question">
    <h4>{q.message} {q.date}</h4>
    {q.members?.map(m => <DateEdit member={m} review={review} decide={decide} key={m.id} />)}
    {record && <>
      <strong>{record.logged_on} · {record.label}</strong>
      <blockquote>{record.excerpt}</blockquote>
      {record.candidates?.map(c => <Evidence key={c.id} label={"Original and current · " + c.id.slice(0, 8)} value={c} />)}
      {record.repeated?.map(id => <blockquote key={id}>Earlier in file · {review.records.find(r => r.id === id)?.excerpt}</blockquote>)}
      <Evidence label="Original reviewed value" value={record.original} />
      <Evidence label="Current saved value" value={record.current} />
      <RecordDetails record={record} />
      {q.target && Object.keys(q.target).length > 0 && <p>Affected · {Object.values(q.target).join(" · ")}</p>}
      {q.proposed && Object.keys(q.proposed).length > 0 && <p>Proposed · {Object.values(q.proposed).join(" ")}</p>}
      {!record.current && <Correction record={record} decide={decide} />}
      {record.fragment && <label>Attach as a note to
        <select value="" onChange={e => decide({ action: "attach", ids: [record.id], value: e.target.value })}>
          <option value="" disabled>Choose entry</option>
          {review.records.filter(r => ["new", "update"].includes(r.action)).map(r =>
            <option key={r.id} value={r.id}>{r.logged_on} · {r.label}</option>)}
        </select></label>}
    </>}
    {q.code === "block" && q.choices.some(c => c.value === "create") && <>
      <p>Observed {q.session_count} sessions · {q.observed?.slice().sort()[0]} to {q.observed?.slice().sort().at(-1)}</p>
      <details><summary>Adjust new block</summary>
        {Object.entries({ name: "Name", starts_on: "Start date", ends_on: "End date (leave blank if still ongoing)",
          goal: "Goal", notes: "Notes" }).map(([k, label]) =>
          <label key={k}>{label}<input type={k.endsWith("_on") ? "date" : "text"} value={details[k] ?? ""}
            onChange={e => setDetails({ ...details, [k]: e.target.value })} /></label>)}
      </details>
    </>}
    {["load_unit", "fallback"].includes(q.code) && <p>Skip keeps confirmed reps without a comparable load.</p>}
    {q.code === "rpe" && <p>Skip keeps the note and leaves the sets unrated.</p>}
    {q.code === "extra_set" && <p>Skip keeps the note and omits the additional set.</p>}
    {q.code === "match" && <p>Update replaces the saved entry. Skip omits this incoming entry.</p>}
    {q.library && <label><input type="checkbox" checked={alias} onChange={e => setAlias(e.target.checked)} />
      Save this heading as a personal alias</label>}
    {["load_unit", "fallback"].includes(q.code) && <label><input type="checkbox" checked={remember}
      onChange={e => setRemember(e.target.checked)} /> Remember unit for this exercise</label>}
    {q.edit && q.code !== "unrecognized" && <div className="choices">
      {["date", "closure"].includes(q.code) ?
        <DateField label={q.edit} past={q.code === "date"} value={text} onChange={e => setText(e.target.value)} /> :
        <label>{q.edit}<input value={text} onChange={e => setText(e.target.value)} /></label>}
      <button disabled={!text.trim()} onClick={() => answer(text)}>Correct</button>
    </div>}
    {choices.length > 5 || matches.length > 1 ? <>
      <label>Decision<select value={choice} onChange={e => { setChoice(e.target.value); setGroup([]); }}>
        <option value="" disabled>Choose a decision</option>
        {choices.map(c => <option key={c.value} value={c.value}>{name(c)}</option>)}
      </select></label>
      <button disabled={!choice} onClick={() => answer(choice)}>Apply to this item</button>
    </> : <div className="choices">{choices.map(c =>
      <button key={c.value} onClick={() => answer(c.value)}>{name(c)}</button>)}</div>}
    {matches.length > 1 && <details><summary>Group review · {matches.length} remaining</summary>
      {matches.map(m => <label key={m.id}><input type="checkbox" checked={selected.includes(m.id)}
        onChange={e => { setGroup([]); setSelected(e.target.checked ? [...selected, m.id] : selected.filter(id => id !== m.id)); }} />
        {m.message}<blockquote>{review.records.find(r => r.id === m.record)?.excerpt}</blockquote></label>)}
      <div className="choices">
        <button disabled={!selected.length || !choice} onClick={() => setGroup(selected)}>Preview selected ({selected.length})</button>
        <button disabled={!choice} onClick={() => setGroup(matches.map(m => m.id))}>Apply to all remaining ({matches.length})</button>
      </div>
      {group.length > 0 && <div>
        <p>{choices.find(c => c.value === choice)?.label} · {group.length} items, this upload only</p>
        {matches.filter(m => group.includes(m.id)).map(m => <blockquote key={m.id}>
          {review.records.find(r => r.id === m.record)?.excerpt}</blockquote>)}
        <button onClick={() => answer(choice, group)}>Confirm group decision</button>
      </div>}
    </details>}
  </section>;
}

export function ImportReview({ review, send, close, open, edited }: {
  review: Review; send: (action: string, decision?: Decision) => void; close: () => void;
  open: (id: string) => void; edited: boolean;
}) {
  const saved = Boolean(review.receipt);
  const decide = (d: Decision) => send(saved ? "preview" : "review", d);
  const questions = review.questions;
  const dates = questions.filter(q => ["date", "shared_date"].includes(q.code));
  const visible = dates.length ? dates : questions;
  const index = Math.min(review.position, visible.length - 1);
  const current = visible[index];
  const [page, setPage] = useState(0);
  const records = review.records.slice(page * 20, page * 20 + 20);
  return <section className="import-report surface">
    {review.warning && <p role="alert">{review.warning}</p>}
    {review.receipt && <>
      <h3>Import saved</h3>
      <CountsView totals={{ ...review.receipt.totals, unresolved: questions.length }} />
      {questions.length > 0 && <h3>Unresolved items · {questions.length}</h3>}
    </>}
    {!saved && <><h3>{review.summary ? "Import summary" : "Review import"}</h3>
      <CountsView totals={review.totals} />
      {review.kind === "workouts" && !review.review_units && !review.summary &&
        <button onClick={() => decide({ action: "units" })}>Review unmarked weights</button>}
      {review.proposals?.map(b => <p key={b.name}>Create {b.name} · {b.starts_on} to {b.ends_on || "ongoing"}</p>)}
      {review.closures?.map(b => <p key={b.name}>Close {b.name} · {b.end} · {b.displaced.length} reassignments</p>)}
      {review.moves.map(m => <p key={m.id}>Move saved session to {m.date} · {review.blocks.find(b => b.id === m.block_id)?.name || "Unassigned"}</p>)}
      {review.moves.length > 0 && <button onClick={() => decide({ action: "reset_dates" })}>Reset date edits</button>}
    </>}
    {!review.summary && current && <>
      <div className="choices">
        <button disabled={index <= 0} onClick={() => decide({ action: "position", value: String(index - 1) })}>Previous question</button>
        <span>{index + 1} of {visible.length}{dates.length ? " date checks" : " questions"}</span>
        <button disabled={index >= visible.length - 1} onClick={() => decide({ action: "position", value: String(index + 1) })}>Next question</button>
      </div>
      <Answer key={review.id + current.id} review={review} question={current} decide={decide} />
    </>}
    {review.records.some(r => r.deleted) && <section><h4>Previously deleted</h4>
      {review.records.filter(r => r.deleted).map(r => <article key={r.id}><blockquote>{r.excerpt}</blockquote>
        <label><input type="checkbox" checked={r.reason !== "Previously deleted"}
          onChange={e => decide({ action: "deleted", ids: [r.id], value: e.target.checked ? "new" : "" })} />
          Import as a new record</label></article>)}</section>}
    {(review.summary || saved || !current) && <>
      {records.map(r => <details key={r.id} open={edited || undefined}>
        <summary>{r.action} · {r.logged_on} · {r.label} {r.reason} {r.pending.length > 0 && "· Pending"}</summary>
        <blockquote>{r.excerpt}</blockquote>
        {r.action === "unchanged" && <p>Original input matched. Saved corrections are retained.</p>}
        <RecordDetails record={r} />
        <Evidence label="Current value" value={r.current} />
        {r.create_block && <p>Create open block · {r.create_block}</p>}
        {r.block_id && <p>Assigned to {review.blocks.find(b => b.id === r.block_id)?.name}</p>}
        {questions.filter(q => r.pending.includes(q.id)).map(q => <p key={q.id}>Withheld · {q.message}</p>)}
        {r.target && <a href={sourceHref({ kind: review.kind, id: r.target })}>View saved source</a>}
        {r.linked?.pending && <button onClick={() => open(r.linked!.upload_id)}>Open unresolved items</button>}
        {!r.linked && !r.current && !r.deleted && <Correction record={r} decide={decide} />}
      </details>)}
      {review.records.length > 20 && <div className="choices">
        <button disabled={!page} onClick={() => setPage(page - 1)}>Previous records</button>
        <button disabled={(page + 1) * 20 >= review.records.length} onClick={() => setPage(page + 1)}>Next records</button>
      </div>}
    </>}
    {!saved && <p>Unanswered questions stay in Unresolved items. Only ready changes enter history.</p>}
    <div className="choices">
      {saved ? edited && <>
        <button onClick={() => send("approve")}>Approve changes</button>
        <button onClick={() => open(review.id)}>Cancel edit</button>
      </> : review.summary ? <>
        <button onClick={() => send("save")}>Save import</button>
        <button onClick={() => decide({ action: "back" })}>Back to review</button>
      </> : <button onClick={() => decide({ action: "summary" })}>{questions.length ? "Bypass all reviews" : "Review summary"}</button>}
      <button onClick={close}>{saved ? "Close" : "Pause import"}</button>
      {!saved && <button onClick={() => { if (window.confirm("Discard the staged entries and all decisions?")) send("cancel"); }}>Cancel import</button>}
    </div>
  </section>;
}
