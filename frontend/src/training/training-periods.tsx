import { DateField } from "../date-field";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { accountRequest, AccountRequestError } from "../account-api";
import { SavedWorkout } from "../records/manual-workout";

export type PeriodView = "blocks" | "phases" | "workouts" | "compare";
type Kind = "blocks" | "phases";
type Scope = "assigned" | "calendar";
type Range = { starts_on: string; ends_on: string | null };
type Period = Range & {
  id: string; revision: number; name: string; goal?: string | null; notes: string | null;
  status: "ongoing" | "completed" | "upcoming";
  first_workout?: string | null; last_workout?: string | null;
};
type Workout = {
  id: string; revision: number; logged_on: string; approximate_date: boolean; description: string;
  block_id: string | null; block_name: string | null; week: number | null; days: number[];
  explicitly_unassigned: boolean;
};
type Index = { today: string; blocks: Period[]; phases: Period[] };
type Overlap = Range & { id: string; name: string };
type Boundary = { before: Period; after: Period; overlaps: Overlap[] };
type Draft = Record<string, unknown>;
type Plan = {
  token: string; ready: boolean; before: Period | Workout | null; after?: Period | Workout;
  displaced?: Workout[]; overlaps?: Overlap[]; boundary_edits?: Boundary[];
  shared_date?: Workout[]; requires_date_review?: boolean; covering?: Period[];
};
type Comparison = {
  period: Period; kind: Kind; scope: Scope; elapsed_through: string | null;
  training_dates: number; program_days: number;
  counts: Record<string, { count: number; first: string | null; last: string | null }>;
  records: { workouts: Workout[]; bodyweight: DatedRecord[]; nutrition: DatedRecord[]; measurements: DatedRecord[] };
};
type DatedRecord = { id: string; logged_on: string };

const views: Record<PeriodView, string> = {
  blocks: "Blocks", phases: "Phases", workouts: "Workout assignments", compare: "Compare periods",
};
const recordLabels = { workouts: "Workouts", bodyweight: "Weigh-ins", nutrition: "Nutrition entries",
  measurements: "Limb measurements" } as const;
const requestFailure = "Training periods are unavailable. Try again.";

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : requestFailure;
}

function dates(range: Range) {
  return range.ends_on ? `${range.starts_on} to ${range.ends_on}` : `${range.starts_on} onward`;
}

function periodName(period: Period) {
  return `${period.name} · ${dates(period)}`;
}

function workoutName(workout: Workout) {
  return `${workout.logged_on}${workout.approximate_date ? " (approximate)" : ""} · ${workout.description || "Workout"}`;
}

function assignment(workout: Workout) {
  if (!workout.block_id) return workout.explicitly_unassigned ? "Explicitly unassigned" : "Unassigned";
  const week = workout.week ? ` · Week ${workout.week}` : "";
  const days = workout.days.length ? ` · ${workout.days.length === 1 ? "Day" : "Days"} ${workout.days.join(", ")}` : "";
  return workout.block_name + week + days;
}

function program(data: FormData, suffix = "") {
  const week = field(data, "week" + suffix);
  const dayText = field(data, "days" + suffix);
  const days = dayText ? dayText.split(",").map(day => {
    if (!/^\s*[1-9][0-9]*\s*$/.test(day)) throw new Error("Enter program days as positive numbers separated by commas.");
    return Number(day);
  }) : [];
  return { week: week ? Number(week) : null, days };
}

function field(data: FormData, name: string) {
  return String(data.get(name) ?? "").trim();
}

function ProgramFields({ suffix = "", source }: { suffix?: string; source?: Workout }) {
  return <div className="profile-row">
    <label>Program week<input name={"week" + suffix} type="number" min={1} step={1} defaultValue={source?.week ?? ""} /></label>
    <label>Program days<input name={"days" + suffix} inputMode="text" placeholder="4, 5"
      defaultValue={source?.days.join(", ") ?? ""} /></label>
  </div>;
}

function BlockOptions({ blocks }: { blocks: Period[] }) {
  return blocks.map(block => <option key={block.id} value={block.id}>{periodName(block)}</option>);
}

function Overlaps({ items }: { items?: Overlap[] }) {
  if (!items?.length) return null;
  return <div>
    <p>Overlapping dates</p>
    <ul>{items.map(item => <li key={item.id}>{item.name} · {dates(item)}</li>)}</ul>
  </div>;
}

function Effects({ plan }: { plan: Plan }) {
  return <>
    {plan.after && "starts_on" in plan.after && <p>
      {plan.before && "starts_on" in plan.before ? `${dates(plan.before)} → ` : ""}{dates(plan.after)}
    </p>}
    {plan.after && "logged_on" in plan.after && plan.before && "logged_on" in plan.before && <>
      <p>{workoutName(plan.before)} → {workoutName(plan.after)}</p>
      <p>{assignment(plan.before)} → {assignment(plan.after)}</p>
    </>}
    <Overlaps items={plan.overlaps} />
    {plan.covering && plan.covering.length > 1 && <p>Blocks covering the workout date · {plan.covering.map(periodName).join(" / ")}</p>}
    {plan.boundary_edits?.map(edit => <div key={edit.before.id} className="profile-group">
      <strong>{edit.before.name}</strong>
      <p>{dates(edit.before)} → {dates(edit.after)}</p>
      <Overlaps items={edit.overlaps} />
    </div>)}
  </>;
}

type Request = <T>(path: string, signal: AbortSignal, body?: object) => Promise<T>;

function useEditor(endpoint: string, request: Request, signal: AbortSignal, saved: () => void) {
  const [review, setReview] = useState<{ draft: Draft; plan: Plan; submission: string }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [conflict, setConflict] = useState(false);

  async function submit(makeDraft: () => Draft) {
    if (busy) return;
    setBusy(true);
    setError("");
    setConflict(false);
    try {
      if (review?.plan.ready) {
        await request(endpoint + "/save", signal,
          { draft: review.draft, token: review.plan.token, submission_id: review.submission });
        if (!signal.aborted) saved();
      } else {
        const draft = makeDraft();
        const plan = await request<Plan>(endpoint + "/preview", signal, draft);
        if (!signal.aborted) setReview({ draft, plan, submission: crypto.randomUUID() });
      }
    } catch (failure) {
      if (signal.aborted) return;
      if (failure instanceof AccountRequestError && failure.status === 409) {
        setReview(undefined);
        setConflict(true);
      }
      setError(errorMessage(failure));
    } finally {
      if (!signal.aborted) setBusy(false);
    }
  }

  function reset() {
    setReview(undefined);
    setError("");
    setConflict(false);
  }
  useEffect(() => { setBusy(false); }, [signal]);
  return { review, busy, error, conflict, submit, reset };
}

function ConflictReview({ opened, current, proposed, accept }: {
  opened: Draft; current: Draft | null; proposed: Draft; accept: () => void;
}) {
  if (!current) return <p role="status">Loading the currently saved record…</p>;
  const fields = Object.keys(proposed).filter(key =>
    JSON.stringify(opened[key]) !== JSON.stringify(proposed[key]) ||
    JSON.stringify(opened[key]) !== JSON.stringify(current[key]));
  function show(value: unknown) {
    if (value === null || value === undefined || value === "") return "Blank";
    return Array.isArray(value) ? value.join(", ") || "Blank" : String(value);
  }
  return <section className="profile-group">
    {fields.length ? <table>
      <thead><tr><th>Field</th><th>When opened</th><th>Currently saved</th><th>Your edit</th></tr></thead>
      <tbody>{fields.map(key => <tr key={key}><th scope="row">{key.replaceAll("_", " ")}</th>
        <td>{show(opened[key])}</td><td>{show(current[key])}</td><td>{show(proposed[key])}</td></tr>)}</tbody>
    </table> : <p>The saved record has a newer revision.</p>}
    <button type="button" onClick={accept}>Use current revision and review again</button>
  </section>;
}

function ReassignmentFields({ workout, blocks }: { workout: Workout; blocks: Period[] }) {
  const [destination, setDestination] = useState("");
  return <fieldset className="profile-group">
    <legend>{workoutName(workout)}</legend>
    <p>{assignment(workout)}</p>
    <label>New assignment<select required name={workout.id} value={destination}
      onChange={event => setDestination(event.target.value)}>
      <option value="">Choose an assignment</option><option value="unassigned">Leave unassigned</option>
      <BlockOptions blocks={blocks} />
    </select></label>
    {destination && destination !== "unassigned" && <ProgramFields key={destination} suffix={workout.id} />}
  </fieldset>;
}

function PeriodEditor({ kind, index, initial, request, signal, saved, cancel, dirty }: {
  kind: Kind; index: Index; initial: Period | null; request: Request; signal: AbortSignal;
  saved: () => void; cancel: () => void; dirty: () => void;
}) {
  const [base, setBase] = useState(initial);
  const [latest, setLatest] = useState<Period | null>(null);
  const [proposed, setProposed] = useState<Draft>({});
  const editor = useEditor("/" + kind, request, signal, saved);
  const review = editor.review;
  useEffect(() => {
    if (!base || !editor.conflict) return;
    request<Index>("", signal).then(result => {
      if (!signal.aborted) setLatest(result[kind].find(row => row.id === base.id) ?? null);
    }).catch(() => {});
  }, [editor.conflict, base, kind, signal]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void editor.submit(() => {
      if (review) {
        return { ...review.draft, decisions: review.plan.displaced?.map(workout => {
          const target = field(data, workout.id);
          return { workout_id: workout.id, block_id: target === "unassigned" ? null : target,
            ...program(data, workout.id) };
        }) };
      }
      const fields = {
        name: field(data, "name"), starts_on: field(data, "starts_on"), ends_on: field(data, "ends_on") || null,
        goal: field(data, "goal") || null, notes: field(data, "notes") || null,
      };
      setProposed(fields);
      return { ...fields, ...(base ? { id: base.id, revision: base.revision } : {}) };
    });
  }

  const noun = kind === "blocks" ? "block" : "phase";
  return <form className="surface" onSubmit={submit} onChange={dirty}>
    <fieldset disabled={editor.busy}>
      <h2>{initial ? "Edit " : "New "}{noun}</h2>
      <fieldset disabled={Boolean(review)} hidden={Boolean(review)}>
        <label>Name<input name="name" maxLength={160} required defaultValue={initial?.name} /></label>
        <div className="profile-row">
          <DateField label="Start date" name="starts_on" required today={index.today} defaultValue={initial?.starts_on ?? index.today}
            max={kind === "blocks" ? index.today : undefined} past={kind === "blocks"} />
          <DateField label="End date" name="ends_on" today={index.today} defaultValue={initial?.ends_on ?? ""} />
        </div>
        <p>Leave the end date blank to keep this {noun} open.</p>
        {kind === "blocks" && <label>Goal<textarea name="goal" rows={2} maxLength={20000} defaultValue={initial?.goal ?? ""} /></label>}
        <label>Notes<textarea name="notes" rows={3} maxLength={20000} defaultValue={initial?.notes ?? ""} /></label>
      </fieldset>
      {review && <div className="profile-group" aria-label="Preview">
        <h3>Review {noun} changes</h3>
        <Effects plan={review.plan} />
        {Boolean(review.plan.displaced?.length) && (review.plan.ready ?
          <ul>{review.plan.displaced!.map(workout => {
            const decisions = review.draft.decisions as { workout_id: string; block_id: string | null; week: number | null; days: number[] }[];
            const choice = decisions.find(item => item.workout_id === workout.id)!;
            return <li key={workout.id}>{workoutName(workout)} → {choice.block_id
              ? assignment({ ...workout, ...choice, block_name: index.blocks.find(block => block.id === choice.block_id)?.name ?? "Selected block" })
              : "Explicitly unassigned"}</li>;
          })}</ul> : <>
            <p>These workouts would fall outside the new range. Choose an assignment for each.</p>
            {review.plan.displaced!.map(workout =>
              <ReassignmentFields key={workout.id} workout={workout} blocks={index.blocks.filter(block => block.id !== base?.id)} />)}
          </>)}
      </div>}
      {editor.error && <p role="alert">{editor.error}</p>}
      {base && editor.conflict && <ConflictReview opened={base} current={latest} proposed={proposed}
        accept={() => { if (latest) setBase(latest); setLatest(null); editor.reset(); }} />}
      <div className="choices">
        <button>{editor.busy ? "Working…" : review?.plan.ready ? "Confirm save" : review ? "Review assignments" : "Preview changes"}</button>
        {review && <button type="button" onClick={editor.reset}>Revise draft</button>}
        <button type="button" onClick={cancel}>Cancel</button>
      </div>
    </fieldset>
  </form>;
}

function WorkoutEditor({ workout, index, request, signal, saved, cancel, dirty, username }: {
  workout: Workout; index: Index; request: Request; signal: AbortSignal; saved: () => void;
  cancel: () => void; dirty: () => void; username: string;
}) {
  const [base, setBase] = useState(workout);
  const [showResults, setShowResults] = useState(false);
  const [proposedDate, setProposedDate] = useState(workout.logged_on);
  const [action, setAction] = useState("keep");
  const [block, setBlock] = useState("");
  const [latest, setLatest] = useState<Workout | null>(null);
  const [proposed, setProposed] = useState<Draft>({});
  const endpoint = "/workouts/" + workout.id;
  const editor = useEditor(endpoint, request, signal, saved);
  const review = editor.review;

  useEffect(() => {
    if (!editor.conflict) return;
    request<Workout>(endpoint, signal).then(result => {
      if (!signal.aborted) setLatest(result);
    }).catch(() => {});
  }, [editor.conflict, endpoint, signal]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void editor.submit(() => {
      if (review?.plan.requires_date_review) return {
        ...review.draft, shared_date_review: review.plan.shared_date?.map(({ id, revision }) => ({ id, revision })),
      };
      const position = action === "assign" || (action === "keep" && base.block_id) ? program(data) : null;
      const logged_on = field(data, "logged_on");
      const approximate_date = data.has("approximate_date");
      setProposed({ logged_on, approximate_date, block_id: action === "assign" ? block :
        action === "unassign" ? null : base.block_id, week: position?.week ?? null, days: position?.days ?? [] });
      return { revision: base.revision, logged_on, approximate_date, action,
        block_id: action === "assign" ? block : null, program: position };
    });
  }

  return <form className="surface" onSubmit={submit} onChange={dirty}>
    <fieldset disabled={editor.busy}>
      <h2>{workoutName(workout)}</h2>
      <p>{assignment(base)}</p>
      <button type="button" aria-expanded={showResults} onClick={() => setShowResults(!showResults)}>View recorded results</button>
      {showResults && <SavedWorkout id={workout.id} username={username} />}
      <fieldset disabled={Boolean(review)} hidden={Boolean(review)}>
        <DateField label="Workout date" name="logged_on" required today={index.today} max={index.today} past value={proposedDate}
          onChange={event => {
            setProposedDate(event.target.value);
            if (base.explicitly_unassigned && event.target.value !== base.logged_on && action === "assign") setAction("keep");
          }} />
        <label className="profile-check"><input name="approximate_date" type="checkbox" defaultChecked={workout.approximate_date} />
          Approximate date</label>
        <label>Block assignment<select value={action} onChange={event => setAction(event.target.value)}>
          <option value="keep">Keep saved assignment</option>
          <option value="assign" disabled={base.explicitly_unassigned && proposedDate !== base.logged_on}>Choose a block</option>
          <option value="unassign">Leave explicitly unassigned</option>
        </select></label>
        {action === "assign" && <label>Block<select required value={block} onChange={event => setBlock(event.target.value)}>
          <option value="">Choose a block</option><BlockOptions blocks={index.blocks} />
        </select></label>}
        {(action === "assign" && block || action === "keep" && base.block_id) &&
          <ProgramFields key={action + block} source={action === "keep" || block === base.block_id ? base : undefined} />}
      </fieldset>
      {review && <div className="profile-group" aria-label="Preview">
        {review.plan.requires_date_review ? <>
          <h3>Review shared date</h3>
          {review.plan.shared_date?.length ? <>
            <p>These workouts already use the proposed date.</p>
            <ul>{review.plan.shared_date.map(item => <li key={item.id}>{workoutName(item)}</li>)}</ul>
          </> : <p>The date is free now. Continue to review the assignment.</p>}
        </> : <>
          <h3>Review workout changes</h3>
          <Effects plan={review.plan} />
        </>}
      </div>}
      {editor.error && <p role="alert">{editor.error}</p>}
      {editor.conflict && <ConflictReview opened={base} current={latest} proposed={proposed}
        accept={() => { if (latest) setBase(latest); setLatest(null); editor.reset(); }} />}
      <div className="choices">
        <button>{editor.busy ? "Working…" : review?.plan.ready ? "Confirm save" :
          review?.plan.requires_date_review ? (review.plan.shared_date?.length ? "Keep sessions separate" : "Continue review") : "Preview changes"}</button>
        {review && <button type="button" onClick={editor.reset}>Revise draft</button>}
        <button type="button" onClick={cancel}>Cancel</button>
      </div>
    </fieldset>
  </form>;
}

function WorkoutList({ index, request, signal, version, open, active }: {
  index: Index; request: Request; signal: AbortSignal; version: number; open: (record: Workout) => void; active: boolean;
}) {
  const [results, setResults] = useState<Workout[]>();
  const [filter, setFilter] = useState("");
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!active) return;
    let stale = false;
    request<Workout[]>("/workouts" + filter, signal).then(data => {
      if (!stale && !signal.aborted) { setResults(data); setError(""); }
    }).catch(failure => { if (!stale && !signal.aborted) setError(errorMessage(failure)); });
    return () => { stale = true; };
  }, [filter, version, attempt, signal, active]);

  return <section className="surface">
    <form onSubmit={event => {
      event.preventDefault();
      const data = new FormData(event.currentTarget);
      try {
        const position = program(data);
        const params = new URLSearchParams();
        if (position.week) params.set("week", String(position.week));
        for (const day of position.days) params.append("day", String(day));
        const block = field(data, "block");
        if (block) params.set("block_id", block);
        setError("");
        const next = params.size ? "?" + params : "";
        if (next !== filter) setResults(undefined);
        setFilter(next);
      } catch (failure) { setError(errorMessage(failure)); }
    }}>
      <label>Filter by block<select name="block"><option value="">All blocks and unassigned</option>
        <BlockOptions blocks={index.blocks} /></select></label>
      <ProgramFields />
      <button>Find workouts</button>
    </form>
    {error && <p role="alert">{error} <button onClick={() => setAttempt(attempt + 1)}>Retry</button></p>}
    {results?.length ? <ul className="period-records">{results.map(workout => <li key={workout.id}>
      <button onClick={() => open(workout)}>{workoutName(workout)}</button>
      <span>{assignment(workout)}</span>
    </li>)}</ul> : results ? <p>No workouts match.</p> : !error && <p role="status">Loading workouts…</p>}
  </section>;
}

function CoverageCard({ result, open }: { result: Comparison; open: (record: Workout) => void }) {
  const period = result.period;
  const ongoing = period.status === "ongoing" && !period.ends_on;
  return <section className="surface">
    <h2>{period.name}</h2>
    <p>{dates(period)} · {ongoing ? "Ongoing through today" : period.status}
      {result.elapsed_through && ` · Elapsed through ${result.elapsed_through}`}</p>
    {period.goal && <p>Goal · {period.goal}</p>}
    <p>{result.scope === "assigned" ? "Assigned workouts with body records from the calendar range" :
      "All records in the calendar range"}</p>
    <p>{result.training_dates} training dates · {result.program_days} numbered program days</p>
    <dl>{Object.entries(recordLabels).map(([key, label]) => {
      const count = result.counts[key];
      return <div key={key}><dt>{label}</dt><dd>{count.count}{count.first && ` · ${count.first}${count.last !== count.first ? " to " + count.last : ""}`}</dd></div>;
    })}</dl>
    {result.records.workouts.length > 0 && <details>
      <summary>Workout sources</summary>
      <ul className="period-records">{result.records.workouts.map(workout => <li key={workout.id}>
        <button onClick={() => open(workout)}>{workoutName(workout)}</button><span>{assignment(workout)}</span>
      </li>)}</ul>
    </details>}
    {(["bodyweight", "nutrition", "measurements"] as const).map(key => result.records[key].length > 0 &&
      <details key={key}><summary>{recordLabels[key]} dates</summary>
        <ul>{result.records[key].map(record => <li key={record.id}>{record.logged_on}</li>)}</ul>
      </details>)}
  </section>;
}

function Compare({ index, request, signal, open, version }: {
  index: Index; request: Request; signal: AbortSignal; open: (record: Workout) => void; version: number;
}) {
  const [left, setLeft] = useState("");
  const [right, setRight] = useState("");
  const [results, setResults] = useState<Comparison[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const paths = [left, right].filter(Boolean).map((value, position) => {
      const scope = field(form, "scope" + position) as Scope;
      return "/" + value + "/coverage?scope=" + (scope || "calendar");
    });
    setBusy(true);
    setError("");
    try {
      const next = await Promise.all(paths.map(path => request<Comparison>(path, signal)));
      if (!signal.aborted) setResults(next);
    } catch (error) {
      if (!signal.aborted) setError(errorMessage(error));
    } finally {
      if (!signal.aborted) setBusy(false);
    }
  }
  useEffect(() => { setBusy(false); }, [signal]);
  useEffect(() => { setResults([]); }, [version]);

  return <>
    <form className="surface" onSubmit={submit}>
      <fieldset disabled={busy}>
        <div className="period-compare">
          {[left, right].map((value, position) => <fieldset key={position} className="profile-group">
            <legend>{position === 0 ? "First period" : "Second period (optional)"}</legend>
            <label>Period<select required={position === 0} value={value}
              onChange={event => (position === 0 ? setLeft : setRight)(event.target.value)}>
              <option value="">Choose a period</option>
              {(["blocks", "phases"] as const).map(kind => <optgroup key={kind} label={views[kind]}>
                {index[kind].map(period =>
                  <option key={period.id} value={kind + "/" + period.id}>{periodName(period)}</option>)}
              </optgroup>)}
            </select></label>
            {value.startsWith("blocks/") && <label>Include<select name={"scope" + position} defaultValue="assigned">
              <option value="assigned">Assigned workouts</option><option value="calendar">Calendar records</option>
            </select></label>}
          </fieldset>)}
        </div>
        <button>{busy ? "Loading…" : "Show coverage"}</button>
      </fieldset>
    </form>
    {error && <p role="alert">{error}</p>}
    <div className="period-compare">{results.map((result, index) =>
      <CoverageCard key={result.period.id + index} result={result} open={open} />)}</div>
  </>;
}

export function TrainingPeriods({ username, active, view, setView, refresh, dirty, workoutToEdit, openedWorkout, periodToEdit, openedPeriod }: {
  periodToEdit?: string; openedPeriod: () => void;
  username: string; active: boolean; view: PeriodView; setView: (view: PeriodView) => void;
  refresh: () => void; dirty: (value: boolean) => void;
  workoutToEdit?: string; openedWorkout: () => void;
}) {
  const [index, setIndex] = useState<Index>();
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [version, setVersion] = useState(0);
  const [signal, setSignal] = useState<AbortSignal>();
  const [editor, setEditor] = useState<{ kind: Kind; period: Period | null } | { workout: Workout }>();
  const unsaved = useRef(false);

  function mark(value: boolean) {
    unsaved.current = value;
    dirty(value);
  }

  function request<T>(path: string, signal: AbortSignal, body?: object) {
    return accountRequest<T>(username, "periods" + path, signal, body).catch(error => {
      if (error instanceof AccountRequestError && (error.status === 401 ||
          error.message === "Account changed. Check your session.")) refresh();
      throw error;
    });
  }

  useEffect(() => {
    const controller = new AbortController();
    setSignal(controller.signal);
    return () => controller.abort();
  }, [username]);

  useEffect(() => {
    if (!active || !signal) return;
    let stale = false;
    request<Index>("", signal).then(result => {
      if (!stale && !signal.aborted) {
        setIndex(result);
        setError("");
        if (periodToEdit && (view === "blocks" || view === "phases")) {
          const period = result[view].find(x => x.id === periodToEdit);
          if (period) { mark(false); setEditor({ kind: view, period }); }
          else setError("This period is unavailable.");
          openedPeriod();
        }
      }
    }).catch(error => { if (!stale && !signal.aborted) setError(errorMessage(error)); });
    return () => { stale = true; };
  }, [active, version, signal, periodToEdit]);

  function canReplace() {
    return !unsaved.current || window.confirm("Discard your unsaved training period changes?");
  }

  function cancel() { mark(false); setEditor(undefined); }
  function open(next: NonNullable<typeof editor>) {
    if (!canReplace()) return;
    mark(false);
    setMessage("");
    setEditor(next);
  }
  function saved() {
    cancel();
    setMessage("Changes saved.");
    setVersion(prior => prior + 1);
  }

  useEffect(() => {
    if (!active || !signal || !workoutToEdit) return;
    const controller = new AbortController();
    const pending = AbortSignal.any([signal, controller.signal]);
    request<Workout>("/workouts/" + workoutToEdit, pending).then(workout => {
      if (!pending.aborted) {
        open({ workout });
        openedWorkout();
      }
    }).catch(error => {
      if (!pending.aborted) {
        setError(errorMessage(error));
        openedWorkout();
      }
    });
    return () => controller.abort();
  }, [active, signal, workoutToEdit]);

  return <div className="training-periods">
    <nav className="choices" aria-label="Training periods">
      {Object.entries(views).map(([key, label]) =>
        <button key={key} aria-pressed={key === view} onClick={() => {
          if (key === view || !canReplace()) return;
          cancel();
          setView(key as PeriodView);
        }}>{label}</button>)}
    </nav>
    {error && <p role="alert">{error} <button onClick={() => setVersion(version + 1)}>Retry</button></p>}
    {message && <p role="status">{message}</p>}
    {index && signal ? <>
      <div hidden={Boolean(editor)}>
        {(view === "blocks" || view === "phases") && <section className="surface">
          <button onClick={() => open({ kind: view, period: null })}>{view === "blocks" ? "New block" : "New phase"}</button>
          {index[view].length ? <ul className="period-records">{index[view].map(period => <li key={period.id}>
            <button onClick={() => open({ kind: view, period })}>{periodName(period)}</button>
            <span>{!period.ends_on && period.status === "ongoing" ? "Ongoing through today" : period.status}</span>
            {period.first_workout && <span>Observed workouts · {period.first_workout}
              {period.last_workout !== period.first_workout && ` to ${period.last_workout}`}</span>}
            {period.goal && <span>Goal · {period.goal}</span>}
          </li>)}</ul> : <p>{view === "blocks" ? "No blocks yet." : "No phases yet."}</p>}
        </section>}
        <div hidden={view !== "workouts"}>
          <WorkoutList index={index} request={request} signal={signal} version={version} active={active && view === "workouts"} open={workout => open({ workout })} />
        </div>
        <div hidden={view !== "compare"}>
          <Compare version={version} index={index} request={request} signal={signal} open={workout => open({ workout })} />
        </div>
      </div>
      {editor && ("workout" in editor ? <WorkoutEditor key={editor.workout.id} workout={editor.workout} index={index} username={username}
        request={request} signal={signal} saved={saved} cancel={cancel} dirty={() => mark(true)} /> :
        <PeriodEditor key={editor.kind + (editor.period?.id ?? "")} kind={editor.kind} initial={editor.period} index={index}
          request={request} signal={signal} saved={saved} cancel={cancel} dirty={() => mark(true)} />)}
    </> : !error && <p role="status">Loading training periods…</p>}
  </div>;
}
