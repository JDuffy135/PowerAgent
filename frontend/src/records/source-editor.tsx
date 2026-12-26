import { DateField } from "../date-field";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { accountRequest, AccountRequestError } from "../account-api";
import { ManualWorkout, SavedWorkout } from "./manual-workout";
import type { Browser, Reference } from "../trends/trends";
import { fieldKey, fieldName, fieldsOf, same, showValue, ValueChanges, type Source, type Value, type Values } from "./source-values";

export type SourceKind = "workouts" | "bodyweight" | "measurements" | "nutrition";
export type SourceLink = { kind: SourceKind; id: string; set_id?: string; activity_id?: string; revision?: number };
export function sourceHref(link: SourceLink) { return `#source/${link.kind}/${link.id}`; }

export function sourceFromHash(): SourceLink | undefined {
  const match = /^#source\/(workouts|bodyweight|measurements|nutrition)\/([a-f0-9-]{36})$/i.exec(window.location.hash);
  if (match) return { kind: match[1].toLowerCase() as SourceKind, id: match[2] };
}
type Summary = { id: string; logged_on: string; label: string };
type Restore = { revision: number; field: string; member?: string };
type Review = {
  token: string; ready: boolean; after?: Values; estimated_kcal?: string | null; stage?: "dates" | "review";
  shared?: { id: string; revision: number; logged_on: string; original_logged_on?: string; started_at?: string;
    description: string; activities: string[]; durations: string[] }[];
  ordering?: { date: string; latest?: string; candidates: {
    id: string; recorded_at: string | null; weight: string; unit: string; notes?: string;
  }[] }[];
  boundary_edits?: { before: { name: string; starts_on: string; ends_on: string | null };
    after: { starts_on: string; ends_on: string | null }; overlaps: { name: string }[] }[];
};
type Outcome = { deleted?: boolean; logged_on?: string; id?: string };
type Action = "edit" | "restore" | "delete";
type Props = {
  username: string; refresh: () => void; dirty: (value: boolean) => void;
  openLibrary: () => void; manageBlocks: () => void; editWorkoutDate: (id: string) => void;
  ask: (reference: Reference) => void;
};

const names = { workouts: "Workout", bodyweight: "Weigh-in", measurements: "Circumference", nutrition: "Daily nutrition" };

function SourceFields({ kind, values, change }: { kind: SourceKind; values: Values; change: (field: string, value: Value) => void }) {
  const text = (field: string, type = "text", required = false) => <label key={field}>{fieldName(field)}
    <input type={type} required={required} value={String(values[field] ?? "")}
      onChange={event => change(field, event.target.value || null)} min={type === "number" ? "0" : undefined}
      step={type === "number" || type === "time" ? "any" : undefined} />
  </label>;
  const choice = (field: string, options: [string, string][], convert: (value: string) => Value = value => value || null) =>
    <label>{fieldName(field)}<select value={String(values[field] ?? "")}
      onChange={event => change(field, convert(event.target.value))}>
      {options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select></label>;
  const weight = values.weight as Values | undefined;
  const measurement = values.measurement as Values | undefined;
  return <>
    <DateField label={fieldName("logged_on")} required past value={String(values.logged_on ?? "")}
      onChange={event => change("logged_on", event.target.value || null)} />
    {kind === "bodyweight" && <>
      <div className="profile-row">
        <label>Weight<input required type="number" min="0" step="any" value={String(weight?.value ?? "")}
          onChange={event => change("weight", { ...weight, value: event.target.value })} /></label>
        <label>Weight unit<select value={String(weight?.unit ?? "")}
          onChange={event => change("weight", { ...weight, unit: event.target.value })}>
          <option>lb</option><option>kg</option>
        </select></label>
      </div>
      {text("recorded_at", "time")}
    </>}
    {kind === "measurements" && <>
      {text("site", "text", true)}
      <div className="profile-row">
        <label>Circumference<input required type="number" min="0" step="any" value={String(measurement?.value ?? "")}
          onChange={event => change("measurement", { ...measurement, value: event.target.value })} /></label>
        <label>Circumference unit<select value={String(measurement?.unit ?? "")}
          onChange={event => change("measurement", { ...measurement, unit: event.target.value })}>
          <option>in</option><option>cm</option>
        </select></label>
      </div>
      {choice("side", [["", "Unspecified"], ["left", "Left"], ["right", "Right"], ["both", "Both sides, shared"]])}
      {choice("flexed", [["", "Unspecified"], ["true", "Flexed"], ["false", "Relaxed"]],
        value => value ? value === "true" : null)}
    </>}
    {kind !== "nutrition" && <label className="profile-check"><input type="checkbox" checked={values.approximate === true}
      onChange={event => change("approximate", event.target.checked)} /> Approximate reading</label>}
    {kind === "nutrition" && <>
      <p>Enter calories or all three macros.</p>
      <div className="profile-row">{["supplied_kcal", "protein_g", "carbohydrate_g", "fat_g"].map(field => text(field, "number"))}</div>
    </>}
    <label>Notes<textarea value={String(values.notes ?? "")} onChange={event => change("notes", event.target.value || null)} /></label>
  </>;
}

function CitedResult({ link, source }: { link: SourceLink; source: Source }) {
  const id = link.set_id || link.activity_id;
  const fields = id ? fieldsOf(source.values, source.activities).filter(f =>
    f.member === id && f.value != null && f.field !== "exercise_id") : [];
  return <>
    {link.revision && link.revision !== source.revision &&
      <p role="status">This source changed after it was cited. Current values appear below.</p>}
    {id && <aside className="profile-group" aria-label="Cited result">
      <strong>{link.set_id ? "Cited set" : "Cited exercise"}</strong>
      {fields.length ? <dl className="source-values">{fields.map(field =>
        <div key={fieldKey(field)}><dt>{field.label}</dt><dd>{showValue(field.value)}</dd></div>)}</dl> :
        <p>This part of the workout is unavailable.</p>}
    </aside>}
  </>;
}

function Snapshot({ values, names }: { values: Values; names?: Source["activities"] }) {
  return <dl className="source-values">{fieldsOf(values, names).filter(item => item.value !== null).map(item =>
    <div key={fieldKey(item)}><dt>{item.label}</dt><dd>{showValue(item.value)}</dd></div>)}</dl>;
}

function historyFields(item: Source["history"][number], after: Values, names: Source["activities"]) {
  const opened = new Map(fieldsOf(item.snapshot, names).map(field => [fieldKey(field), field]));
  const updated = new Map(fieldsOf(after, names).map(field => [fieldKey(field), field]));
  return [...new Set([...opened.keys(), ...updated.keys()])].flatMap(key => {
    const previous = opened.get(key);
    const next = updated.get(key);
    if (same(previous?.value, next?.value)) return [];
    if (!previous && next) return [{ previous: { ...next, value: null }, next }];
    if (previous && !next) return [{ previous, next: { ...previous, value: null } }];
    return previous && next ? [{ previous, next }] : [];
  });
}

function SourceHistory({ source, restore }: { source: Source; restore: (target: Restore) => void }) {
  return <details>
    <summary>Correction history</summary>
    {source.history.length === 0 ? <p>No earlier revisions.</p> : source.history.map((item, index) => {
      const fields = historyFields(item, source.history[index + 1]?.snapshot ?? source.values, source.activities);
      const current = new Set(fieldsOf(source.values, source.activities).map(field => field.member));
      return <section className="profile-group" key={item.revision}>
        <h4>Revision {item.revision} · {item.recorded_at.slice(0, 10)}{item.origin && ` · ${item.origin}`}</h4>
        {fields.length ? <ul>{fields.map(({ previous, next }) => <li key={fieldKey(previous)}>
          <p>{previous.label} · {showValue(previous.value)} → {showValue(next.value)}</p>
          {current.has(previous.member) && <button type="button"
            aria-label={`Restore this value · ${previous.label}`}
            onClick={() => restore({ revision: item.revision, field: previous.field, member: previous.member })}>
            Restore this value
          </button>}
        </li>)}</ul> : <p>The workout structure or assignment changed.</p>}
        <details><summary>View revision</summary><Snapshot values={item.snapshot} names={source.activities} /></details>
      </section>;
    })}
  </details>;
}

function Editor({ link, source, signal, complete, back, backLabel, context, ...props }: Props & {
  link: SourceLink; source: Source; signal: AbortSignal; backLabel: string; context?: string;
  complete: (outcome: Outcome, date: string) => void; back: () => void;
}) {
  const [base, setBase] = useState(source);
  const [action, setAction] = useState<Action>();
  const [fields, setFields] = useState<Values>({});
  const [restore, setRestore] = useState<Restore>();
  const [review, setReview] = useState<Review>();
  const [latest, setLatest] = useState<Record<string, string>>({});
  const [dateReviews, setDateReviews] = useState<{ id: string; revision: number }[]>([]);
  const [assignment, setAssignment] = useState("keep");
  const [blocks, setBlocks] = useState<{ id: string; name: string }[]>([]);
  const [conflict, setConflict] = useState<Source>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submission = useRef(crypto.randomUUID());
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  const endpoint = `sources/${link.kind}/${link.id}`;

  useEffect(() => {
    if (restore?.field !== "logged_on" || link.kind !== "workouts") return;
    accountRequest<{ blocks: { id: string; name: string }[] }>(props.username, "workouts/form", signal)
      .then(result => { if (!signal.aborted) setBlocks(result.blocks); })
      .catch(error => { if (!signal.aborted) setError(error.message); });
  }, [link.kind, restore?.field, props.username, signal]);

  function reset(next?: Action) {
    setAction(next);
    setReview(undefined);
    setFields({});
    setLatest({});
    setDateReviews([]);
    setAssignment("keep");
    setRestore(undefined);
    setConflict(undefined);
    setError("");
    submission.current = crypto.randomUUID();
    props.dirty(Boolean(next));
  }

  const restored = restore && base.history.find(item => item.revision === restore.revision);
  const currentFields = fieldsOf(base.values, base.activities);
  const currentField = restore && currentFields.find(item => item.field === restore.field && item.member === restore.member);
  const oldField = restored && (fieldsOf(restored.snapshot, base.activities)
    .find(item => item.field === restore.field && item.member === restore.member) ??
    (currentField && { ...currentField, value: null }));
  const proposed = { ...base.values, ...fields, ...(oldField && !oldField.member ? { [oldField.field]: oldField.value } : {}) };

  async function submit(event?: FormEvent) {
    event?.preventDefault();
    if (busy || conflict) return;
    setBusy(true);
    setError("");
    try {
      const reviewed = review?.stage === "dates" ? (review.shared ?? []).map(({ id, revision }) => ({ id, revision })) : dateReviews;
      const draft = { revision: base.revision, action, fields, restore, latest, reviewed_dates: reviewed,
        workout_assignment: assignment === "keep" || assignment === "unassign" ? assignment : "assign",
        workout_block: assignment === "keep" || assignment === "unassign" ? null : assignment };
      if (review?.ready) {
        const outcome = await accountRequest<Outcome>(props.username, endpoint + "/save", signal,
          { draft, token: review.token, submission_id: submission.current });
        if (!signal.aborted) complete(outcome, String(base.values.logged_on));
      } else {
        const next = await accountRequest<Review>(props.username, endpoint + "/preview", signal, draft);
        if (!signal.aborted) {
          setReview(next);
          if (next.stage !== "dates") setDateReviews(reviewed);
        }
      }
    } catch (error) {
      if (signal.aborted) return;
      setError((error as Error).message);
      if (error instanceof AccountRequestError) {
        if (error.status === 401 || error.message === "Account changed. Check your session.") props.refresh();
        else if (error.status === 409) {
          setReview(undefined);
          try {
            const current = await accountRequest<Source>(props.username, endpoint, signal);
            if (!signal.aborted && current.revision !== base.revision) setConflict(current);
          } catch (readError) {
            if (!signal.aborted) setError((readError as Error).message);
          }
        }
      }
    } finally { if (!signal.aborted) setBusy(false); }
  }

  if (action === "edit" && link.kind === "workouts") return <>
    <h2>Edit saved workout</h2>
    <ManualWorkout username={props.username} active source={base} dirty={props.dirty} refresh={props.refresh}
      openLibrary={props.openLibrary} manageBlocks={props.manageBlocks} editSaved={props.editWorkoutDate}
      corrected={outcome => complete(outcome, String(base.values.logged_on))}
      cancel={() => { if (window.confirm("Discard this workout draft?")) reset(); }} />
  </>;

  return <section className="surface">
    <button type="button" onClick={back}>{backLabel}</button>
    <h2 ref={heading} tabIndex={-1}>{names[link.kind]} · {String(base.values.logged_on)}</h2>
    {context && <p>Opened from · {context}</p>}
    <CitedResult link={link} source={base} />
    {link.kind === "workouts" ? <SavedWorkout id={link.id} username={props.username} /> :
      <Snapshot values={base.values} />}
    {base.estimated_kcal !== null && <p>{base.estimated_kcal} kcal · Estimated</p>}
    {base.date_precision === "month" && <p>Monthly reading · first day defaulted</p>}
    {base.original_logged_on && base.original_logged_on !== base.values.logged_on &&
      <p>Originally logged on {base.original_logged_on}</p>}
    <details><summary>Original entry</summary><Snapshot values={base.original} names={base.activities} />
      {base.source.map(item => <blockquote key={item.id}>{item.original_date && <p>{item.original_date}</p>}
        <p className="workout-note">{item.excerpt}</p></blockquote>)}
    </details>
    {!action && <>
      <SourceHistory source={base} restore={target => { reset("restore"); setRestore(target); }} />
      <div className="choices">
        <button type="button" onClick={() => reset("edit")}>Edit</button>
        <button type="button" onClick={() => reset("delete")}>Delete permanently</button>
        <button type="button" onClick={() => props.ask({ source: { kind: link.kind, id: link.id }, details: context ? [context] : [],
          label: [names[link.kind], base.values.logged_on, base.values.description || base.values.site ||
            (base.values.weight && showValue(base.values.weight))].filter(Boolean).join(" · ") })}>Ask about this</button>
      </div>
    </>}
    {action && <form onSubmit={submit}>
      <fieldset disabled={busy}>
        <legend>{action === "edit" ? "Edit source" : action === "restore" ? "Restore this value" : "Review deletion"}</legend>
        {action === "edit" && !review && <SourceFields kind={link.kind} values={proposed}
          change={(field, value) => { setFields(previous => ({ ...previous, [field]: value })); setError(""); }} />}
        {action === "delete" && <p>This removes the {names[link.kind].toLowerCase()}, its correction history
          {link.kind === "workouts" && ", its exercises and sets"}, and its exclusive source evidence. Deletion cannot be undone.</p>}
        {action === "restore" && oldField && <div className="profile-row">
          <p>Currently saved · {currentField?.label} · {showValue(currentField?.value)}</p>
          <p>Previous value · {showValue(oldField.value)}</p>
        </div>}
        {action === "restore" && link.kind === "workouts" && restore?.field === "logged_on" && <label>Training block
          <select value={assignment} onChange={event => { setAssignment(event.target.value); setReview(undefined); }}>
            <option value="keep">Keep existing membership and expand its block if needed</option>
            <option value="unassign">Unassigned</option>
            {blocks.map(block => <option key={block.id} value={block.id}>{block.name}</option>)}
          </select></label>}
        {review?.stage === "dates" && <section>
          <h3>Check workout dates</h3>
          {review.shared?.map(item => <div key={item.id}><p>{item.logged_on} · {item.description || "Workout"}
            {item.started_at && ` · ${item.started_at}`} · {[...item.activities, ...item.durations].join(", ")}</p>
            {item.original_logged_on && item.original_logged_on !== item.logged_on && <p>Originally logged on {item.original_logged_on}</p>}
            <button type="button" onClick={() => props.editWorkoutDate(item.id)}>Edit saved workout date</button>
          </div>)}
        </section>}
        {review?.ordering?.map(item => <label key={item.date}>Latest weigh-in on {item.date}
          <select disabled={review.ready} value={item.latest ?? latest[item.date] ?? ""}
            onChange={event => setLatest(previous => ({ ...previous, [item.date]: event.target.value }))}>
            <option value="" disabled>Choose the latest reading</option>
            {item.candidates.map(candidate => <option key={candidate.id} value={candidate.id}>
              {candidate.weight} {candidate.unit} · {candidate.recorded_at ?? "Time unspecified"}{candidate.notes && ` · ${candidate.notes}`}
            </option>)}
          </select></label>)}
        {review?.boundary_edits?.map(item => <p key={item.before.name}>
          {item.before.name} expands to {item.after.starts_on} through {item.after.ends_on ?? "ongoing"}
          {item.overlaps.length > 0 && ` · Overlaps ${item.overlaps.map(block => block.name).join(", ")}`}
        </p>)}
        {review?.ready && review.after && link.kind !== "workouts" && <section>
          <h3>Proposed record</h3><Snapshot values={review.after} />
          {review.estimated_kcal != null && <p>{review.estimated_kcal} kcal · Estimated</p>}
        </section>}
        {conflict && <section>
          <h3>Review concurrent changes</h3>
          <ValueChanges opened={base.values} current={conflict.values} proposed={proposed} names={base.activities} />
          <button type="button" onClick={() => {
            setBase(conflict);
            setConflict(undefined);
            setError("");
            setDateReviews([]);
            setLatest({});
          }}>Review against latest revision</button>
        </section>}
        {error && <p role="alert">{error}</p>}
        <div className="choices">
          <button disabled={Boolean(conflict) || Boolean(review?.ordering?.some(item => !item.latest && !latest[item.date]))}>{busy ? "Working…" :
            review?.ready ? action === "delete" ? "Delete permanently" : action === "restore" ? "Confirm restoration" : "Save correction" :
            review?.stage === "dates" ? "Confirm same date" : action === "delete" ? "Preview deletion" : "Preview change"}</button>
          {review && action === "edit" && <button type="button" onClick={() => setReview(undefined)}>Edit draft</button>}
          <button type="button" onClick={() => reset()}>Cancel</button>
        </div>
      </fieldset>
    </form>}
  </section>;
}

export function SourceBrowser({ kind, dates, listed, interval, context, back: backLabel, target, setTarget, active, changed, ...props }: Props & Browser & {
  target?: SourceLink; setTarget: (link?: SourceLink) => void; active: boolean;
}) {
  const [offset, setOffset] = useState(0);
  const [attempt, setAttempt] = useState(0);
  const [list, setList] = useState<{ records: Summary[]; more: boolean }>();
  const [selected, setSelected] = useState<{ data: Source; signal: AbortSignal }>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState<{ message: string; link?: SourceLink }>();
  const editing = useRef(false);
  const chosen = target && `${target.kind}/${target.id}`;
  const { range } = dates;
  const custom = range === "Custom dates" ? { first: dates.first, last: dates.last } : { first: "", last: "" };
  const filters = `${kind}:${range}:${custom.first}:${custom.last}`;
  const previousFilters = useRef(filters);

  function markDirty(value: boolean) {
    editing.current = value;
    props.dirty(value);
  }

  useEffect(() => {
    if (previousFilters.current !== filters) {
      previousFilters.current = filters;
      setOffset(0);
      setList(undefined);
    }
  }, [filters]);

  useEffect(() => {
    if (!active || chosen || !listed) return;
    const controller = new AbortController();
    setError("");
    const query = new URLSearchParams({ kind, span: range === "Last 28 days" ? "28" : range === "Last 12 months" ? "year" : "all",
      offset: String(offset), ...(custom.first && { first: custom.first }), ...(custom.last && { last: custom.last }) });
    accountRequest<{ records: Summary[]; more: boolean }>(props.username, "sources?" + query, controller.signal).then(next => {
      if (!controller.signal.aborted) setList(next);
    }).catch(error => {
      if (!controller.signal.aborted) {
        setError(error.message);
        if (error.status === 401) props.refresh();
      }
    });
    return () => controller.abort();
  }, [active, chosen, listed, filters, offset, attempt, props.username, props.refresh]);

  useEffect(() => {
    if (!chosen) return;
    const controller = new AbortController();
    setSelected(undefined);
    setError("");
    accountRequest<Source>(props.username, "sources/" + chosen, controller.signal).then(data => {
      if (!controller.signal.aborted) setSelected({ data, signal: controller.signal });
    }).catch(error => {
      if (!controller.signal.aborted) {
        setError(error.message);
        if (error.status === 401) props.refresh();
      }
    });
    return () => controller.abort();
  }, [chosen, attempt, props.username, props.refresh]);

  function back() {
    if (editing.current && !window.confirm("Discard your source edit?")) return;
    markDirty(false);
    setTarget(undefined);
  }

  if (target) return selected?.data.id === target.id && !selected.signal.aborted ?
    <Editor key={chosen} {...props} link={target} source={selected.data} signal={selected.signal}
      dirty={markDirty} back={back} backLabel={backLabel} context={context} complete={(outcome, oldDate) => {
        markDirty(false);
        const outside = outcome.logged_on && interval && (outcome.logged_on < interval.first || outcome.logged_on > interval.last);
        setNotice({ message: outcome.deleted ? "Source permanently deleted." : outcome.logged_on !== oldDate ?
          `Correction saved. The record is now dated ${outcome.logged_on}.${outside ?
            ` That is outside the dates shown (${interval.first} to ${interval.last}), so it no longer appears in this view.` : ""}` : "Correction saved.",
          link: outcome.deleted ? undefined : target });
        changed(target);
        props.refresh();
        setTarget(undefined);
        setAttempt(previous => previous + 1);
      }} /> : <section className="surface">
      <button onClick={back}>{backLabel}</button>
      {error ? <><p role="alert">{error}</p><button onClick={() => setAttempt(previous => previous + 1)}>Retry source</button></> :
        <p role="status">Loading source…</p>}
    </section>;
  if (!listed && !notice) return null;
  return <section className="surface">
    {listed && <h3>Saved records</h3>}
    {notice && <><p role="status">{notice.message}</p>
      {notice.link && <button onClick={() => setTarget(notice.link)}>Open corrected record</button>}</>}
    {listed && error && <><p role="alert">{error}</p><button onClick={() => setAttempt(previous => previous + 1)}>Retry records</button></>}
    {!listed ? null : list ? <>
      {list.records.length ? <ul className="period-records">{list.records.map(row => <li key={row.id}>
        <a href={sourceHref({ kind, id: row.id })} onClick={event => {
          if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
          event.preventDefault();
          setTarget({ kind, id: row.id });
        }}>{row.logged_on} · {row.label}</a>
      </li>)}</ul> : <p>No records in this date range.</p>}
      <div className="choices">
        {offset > 0 && <button onClick={() => { setList(undefined); setOffset(offset - 50); }}>Previous records</button>}
        {list.more && <button onClick={() => { setList(undefined); setOffset(offset + 50); }}>More records</button>}
      </div>
    </> : !error && <p role="status">Loading records…</p>}
  </section>;
}
