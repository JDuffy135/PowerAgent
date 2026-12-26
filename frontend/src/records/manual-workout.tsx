import { DateField } from "../date-field";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { accountRequest, AccountRequestError } from "../account-api";
import { ValueChanges, type Source, type Values } from "./source-values";

type Exercise = {
  id: string; name: string; aliases: string[]; manufacturer: string | null; machine: string | null;
  grip: string | null; execution: string | null; distinguishing_label: string | null;
  type: string | null; resistance: string; bodyweight: boolean; load_meaning: string | null;
};
type ExerciseDetail = Exercise & { muscles: { primary: string[]; secondary: string[] }; links: { id: string; name: string }[] };
type Block = { id: string; name: string; starts_on: string; ends_on: string | null };
type Options = { today: string; proposed_date: string; display_units: string; exercises: Exercise[]; blocks: Block[] };
type SetDraft = {
  key: string; id?: string; resistance: string; load: string; loadUnit: string; loadMeaning: string; approximateLoad: boolean;
  setting: string; reps: string; fullReps: string; outcome: string; reportedResult: string; round: string;
  purpose: string; rpe: string; notes: string; straps: string; belt: string; elbowWraps: string; side: string;
  duration: string; approximateDuration: boolean; distance: string; distanceUnit: string;
  approximateDistance: boolean; intensity: string;
};
type Activity = { key: string; id?: string; kind: "exercise" | "cardio"; exercise: string; notes: string;
  equipment: string; skipped: boolean; sets: SetDraft[] };
type Group = { key: string; id?: string; kind: "superset" | "circuit"; members: Activity[] };
type Entry = Activity | Group;
type Session = { date: string; approximate: boolean; start: string; end: string; description: string;
  notes: string; block: string; week: string; days: string };
type Shared = { id: string; revision: number; description: string; logged_on: string; original_logged_on: string | null;
  started_at: string | null; ended_at: string | null; activities: string[]; durations: string[] };
type PreviewActivity = { name: string; sets: SavedResult[]; notes?: string | null; skipped?: boolean };
type Plan = {
  token: string; ready: boolean; stage: "dates" | "assignment" | "review"; shared?: Shared[];
  block?: Block; covering?: Block[]; boundary_edits?: { before: Block; after: Block; overlaps: Block[] }[];
  entries?: (PreviewActivity | { kind: string; members: PreviewActivity[] })[];
  omitted_sets?: number; omitted_activities?: number; time_of_day?: string | null;
  explicitly_unassigned?: boolean;
};
type Saved = { id: string; logged_on: string; description: string };
type Request = <T>(path: string, signal: AbortSignal, body?: object) => Promise<T>;
type Failure = { path: string; message: string };

const kinds = { exercise: "Exercise", cardio: "Cardio", superset: "Superset", circuit: "Circuit" };
const roles: Record<string, string> = { competition: "Competition lift", variation: "Variation", accessory: "Accessory",
  hypertrophy: "General hypertrophy", strength: "General strength", health: "Movement health" };
const conventions: Record<string, string> = { total: "Total", per_hand: "Per hand", per_side: "Per side",
  added: "Added load", assistance: "Assistance" };
const purposes = { warmup: "Warm-up", top: "Top set", backdown: "Backdown", working: "Standard working set" };
const outcomes = { completed: "Completed", partial: "Partial", missed: "Missed", skipped: "Skipped", unknown: "Unknown" };

function newSet(unit: string, round = ""): SetDraft {
  return {
    key: crypto.randomUUID(), resistance: "auto", load: "", loadUnit: unit, loadMeaning: "", approximateLoad: false,
    setting: "", reps: "", fullReps: "", outcome: "", reportedResult: "", round, purpose: "", rpe: "", notes: "",
    straps: "", belt: "", elbowWraps: "", side: "", duration: "", approximateDuration: false, distance: "",
    distanceUnit: unit === "kg" ? "km" : "mi", approximateDistance: false, intensity: "",
  };
}

function newActivity(kind: Activity["kind"], unit: string, grouped = false): Activity {
  return { key: crypto.randomUUID(), kind, exercise: "", notes: "", equipment: "", skipped: false,
    sets: [newSet(unit, grouped ? "1" : "")] };
}

function newSession(day: string): Session {
  return { date: day, approximate: false, start: "", end: "", description: "", notes: "",
    block: "auto", week: "", days: "" };
}

function isGroup(entry: Entry): entry is Group { return "members" in entry; }

function swap<T>(list: T[], index: number, offset: number) {
  const next = [...list];
  [next[index], next[index + offset]] = [next[index + offset], next[index]];
  return next;
}

function blockName(block: Block) {
  return `${block.name} · ${block.starts_on}${block.ends_on ? " to " + block.ends_on : " onward"}`;
}

function identityName(exercise: Exercise) {
  return [exercise.name, exercise.manufacturer, exercise.machine, exercise.grip, exercise.execution,
    exercise.distinguishing_label].filter(Boolean).join(" · ");
}

function mode(result: SetDraft, exercise?: Exercise) {
  return result.resistance === "auto" ? exercise?.resistance ?? "weight" : result.resistance;
}

function Select({ value, change, options, label, blank }: {
  value: string; change: (value: string) => void; options: Record<string, string>; label: string; blank?: string;
}) {
  return <label>{label}<select value={value} onChange={event => change(event.target.value)}>
    {blank && <option value="">{blank}</option>}
    {Object.entries(options).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
  </select></label>;
}

function Check({ value, change, children }: { value: boolean; change: (value: boolean) => void; children: ReactNode }) {
  return <label className="profile-check"><input type="checkbox" checked={value}
    onChange={event => change(event.target.checked)} />{children}</label>;
}

function FieldProblem({ failure, field }: { failure?: Failure; field: string }) {
  if (failure?.path === field || (failure?.path.startsWith(field + ".") && field.endsWith(".load")))
    return <p role="alert">{failure.message}</p>;
  return null;
}

function Move({ index, length, move, remove, label }: {
  index: number; length: number; move: (offset: number) => void; remove: () => void; label: string;
}) {
  return <div className="choices">
    <button type="button" aria-label={`Move ${label} up`} disabled={index === 0} onClick={() => move(-1)}>Move up</button>
    <button type="button" aria-label={`Move ${label} down`} disabled={index === length - 1} onClick={() => move(1)}>Move down</button>
    <button type="button" aria-label={`Remove ${label}`} onClick={remove}>Remove</button>
  </div>;
}

// Matches counted_reps on the server. Blank means the result alone does not say.
function countedReps({ reps, outcome }: SetDraft) {
  const whole = reps.trim() === "" ? NaN : Math.trunc(Number(reps));
  const counts = !["partial", "skipped", "unknown"].includes(outcome) || (outcome === "partial" && Number(reps) !== whole);
  return !Number.isNaN(whole) && counts ? String(whole) : outcome === "missed" ? "0" : "";
}

function ResultFields({ result, change, grouped, cardio, exercise, failure, path, children }: {
  result: SetDraft; change: (result: SetDraft) => void; grouped: boolean; cardio: boolean; exercise?: Exercise;
  failure?: Failure; path: string; children: ReactNode;
}) {
  const resistance = cardio ? "unknown" : mode(result, exercise);
  const update = <K extends keyof SetDraft>(key: K, value: SetDraft[K]) => {
    const next = { ...result, [key]: value };
    // A saved count that followed from the old result must not outlive it. A separately confirmed count stays.
    if ((key === "reps" || key === "outcome") &&
        (result.fullReps === countedReps(result) || (key === "outcome" && value === "completed"))) next.fullReps = "";
    change(next);
  };
  function text(key: keyof SetDraft, label: string, inputMode?: "decimal" | "numeric") {
    return <label>{label}<input value={String(result[key])} inputMode={inputMode}
      onChange={event => update(key, event.target.value)} /></label>;
  }
  function error(key: string) { return <FieldProblem failure={failure} field={path + "." + key} />; }
  return <>
    {grouped && <>{text("round", "Round", "numeric")}{error("round_number")}</>}
    {!cardio && <>
      {exercise?.resistance === "fixed" && result.resistance === "auto" ? <p>Fixed resistance</p> :
        <Select label="Resistance" value={result.resistance} change={value => update("resistance", value)}
          options={{ auto: "Exercise default", weight: "Weight", setting: "Equipment setting", band: "Band",
            fixed: "Fixed resistance", unknown: "Unknown" }} />}
      {resistance === "weight" && <>
        <div className="profile-row">
          {text("load", "Load", "decimal")}
          <Select label="Load unit" value={result.loadUnit} change={value => update("loadUnit", value)} options={{ lb: "lb", kg: "kg" }} />
          <Select label="Load meaning" value={result.loadMeaning} change={value => update("loadMeaning", value)}
            options={conventions} blank={conventions[exercise?.load_meaning ?? (exercise?.bodyweight ? "added" : "total")]} />
        </div>
        <Check value={result.approximateLoad} change={value => update("approximateLoad", value)}>Approximate load</Check>
        {error("load")}
      </>}
      {(resistance === "band" || resistance === "setting") && <>{text("setting", resistance === "band" ? "Band label" : "Equipment setting")}
        {error("setting")}</>}
    </>}
    <div className="profile-row">
      {!cardio && text("reps", "Reported reps", "decimal")}
      <Select label="Outcome" value={result.outcome} change={value => update("outcome", value)}
        options={outcomes} blank="Unspecified" />
      {text("reportedResult", "Original result text")}
    </div>
    {error("reps")}{error("outcome")}
    {(!cardio && (result.outcome === "partial" || result.outcome === "missed" || result.fullReps)) &&
      <>{text("fullReps", "Confirmed full reps (if known)", "numeric")}{error("full_reps")}</>}
    {cardio ? <>
      <div className="profile-row">{text("duration", "Duration (seconds, MM:SS or HH:MM:SS)")}
        {text("distance", "Distance (optional)", "decimal")}
        <Select label="Distance unit" value={result.distanceUnit} change={value => update("distanceUnit", value)}
          options={{ mi: "mi", km: "km", m: "m" }} /></div>
      <div className="profile-row">
        <Check value={result.approximateDuration} change={value => update("approximateDuration", value)}>Approximate duration</Check>
        <Check value={result.approximateDistance} change={value => update("approximateDistance", value)}>Approximate distance</Check>
      </div>
      {text("intensity", "Intensity")}{error("duration")}{error("distance")}
    </> : <details>
      <summary>Timed effort and equipment</summary>
      {text("duration", "Duration (seconds, MM:SS or HH:MM:SS)")}{error("duration")}
      <Check value={result.approximateDuration} change={value => update("approximateDuration", value)}>Approximate duration</Check>
      <div className="profile-row">
        <Select label="Execution side" value={result.side} change={value => update("side", value)}
          options={{ left: "Left", right: "Right", both: "Both", alternating: "Alternating" }} blank="Unknown" />
        {([["straps", "Straps"], ["belt", "Belt"], ["elbowWraps", "Elbow wraps"]] as const).map(([key, label]) =>
          <Select key={key} label={label} value={result[key]} change={value => update(key, value)}
            options={{ yes: "Yes", no: "No" }} blank="Unknown" />)}
      </div>
    </details>}
    <div className="profile-row">
      {!cardio && <Select label="Set purpose" value={result.purpose} change={value => update("purpose", value)}
        options={purposes} blank="Unspecified" />}
      {text("rpe", "RPE")}
    </div>
    {error("rpe")}
    {!cardio && !result.rpe && exercise?.type && !["competition", "variation"].includes(exercise.type) &&
      (!result.outcome || result.outcome === "completed" || result.outcome === "partial") && <p>Assumed RPE 8+</p>}
    <label>{cardio ? "Result notes" : "Set notes"}<textarea rows={2} value={result.notes} maxLength={20000}
      onChange={event => update("notes", event.target.value)} /></label>
    {children}
  </>;
}

function ExercisePicker({ activity, options, date, request, signal, openLibrary, choose, failure, path }: {
  activity: Activity; options: Options; date: string; request: Request; signal: AbortSignal; openLibrary: () => void;
  choose: (id: string) => void; failure?: Failure; path: string;
}) {
  const [query, setQuery] = useState("");
  const [detail, setDetail] = useState<ExerciseDetail>();
  const [error, setError] = useState("");
  const selected = options.exercises.find(item => item.id === activity.exercise);
  const key = query.trim().toLowerCase();
  const matches = options.exercises.filter(item => item.id === selected?.id ||
    [identityName(item), ...item.aliases].some(text => text.toLowerCase().includes(key)));
  async function openDetail() {
    setError("");
    try {
      const result = await request<ExerciseDetail>(`exercises/${activity.exercise}?on=${encodeURIComponent(date)}`, signal);
      if (!signal.aborted) setDetail(result);
    } catch (failure) {
      if (!signal.aborted) setError(failure instanceof Error ? failure.message : "Unable to load exercise.");
    }
  }
  return <>
    <label>Search exercises by name or alias<input type="search" value={query} onChange={event => setQuery(event.target.value)} /></label>
    <label>{activity.kind === "cardio" ? "Cardio activity" : "Exercise"}
      <select value={activity.exercise} onChange={event => { setDetail(undefined); choose(event.target.value); }}>
        <option value="">Choose a library entry</option>
        {matches.map(item => <option key={item.id} value={item.id}>{identityName(item)}</option>)}
      </select>
    </label>
    <FieldProblem field={path + ".exercise_id"} failure={failure} />
    <div className="choices">
      {selected && <button type="button" onClick={openDetail}>Inspect exercise</button>}
      <button type="button" onClick={openLibrary}>Exercise library</button>
    </div>
    {error && <p role="alert">{error}</p>}
    {detail?.id === activity.exercise && detail && <div className="profile-group">
      <p>{identityName(detail)} · {roles[detail.type ?? ""] ?? "Unclassified"}</p>
      {detail.aliases.length > 0 && <p>Aliases · {detail.aliases.join(", ")}</p>}
      <p>Primary muscles · {detail.muscles.primary.join(", ") || "Unclassified"}</p>
      <p>Secondary muscles · {detail.muscles.secondary.join(", ") || "Unclassified"}</p>
      <p>Competition links · {detail.links.map(link => link.name).join(", ") || "None"}</p>
    </div>}
  </>;
}

function ActivityFields({ activity, replace, options, date, request, signal, openLibrary, grouped, failure, path, children }: {
  activity: Activity; replace: (activity: Activity) => void; options: Options; date: string; request: Request;
  signal: AbortSignal; openLibrary: () => void; grouped: boolean; failure?: Failure; path: string; children: ReactNode;
}) {
  const exercise = options.exercises.find(item => item.id === activity.exercise);
  const cardio = activity.kind === "cardio";
  const nextRound = Math.max(0, ...activity.sets.map(result => Number(result.round) || 0)) + 1;
  const unit = options.display_units === "metric" ? "kg" : "lb";
  return <fieldset className="profile-group workout-activity">
    <legend>{exercise?.name ?? kinds[activity.kind]}</legend>
    <ExercisePicker activity={activity} options={options} date={date} request={request} signal={signal}
      openLibrary={openLibrary} failure={failure} path={path} choose={id => replace({ ...activity, exercise: id })} />
    <label>Equipment or setup<input value={activity.equipment} onChange={event => replace({ ...activity, equipment: event.target.value })} /></label>
    <label>{cardio ? "Activity notes" : "Exercise notes"}<textarea rows={2} value={activity.notes} maxLength={20000}
      onChange={event => replace({ ...activity, notes: event.target.value })} /></label>
    <Check value={activity.skipped} change={value => replace({ ...activity, skipped: value })}>Skipped this activity</Check>
    {!activity.skipped && <>
      {activity.sets.map((result, index) => <fieldset key={result.key} className="profile-group workout-result">
        <legend>{cardio ? "Cardio result" : "Set"} {index + 1}</legend>
        <ResultFields result={result} exercise={exercise} grouped={grouped} cardio={cardio} failure={failure}
          path={`${path}.sets.${index}`} change={value =>
            replace({ ...activity, sets: activity.sets.map(item => item.key === result.key ? value : item) })}>
          <Move index={index} length={activity.sets.length} label={`set ${index + 1}`}
            move={offset => replace({ ...activity, sets: swap(activity.sets, index, offset) })}
            remove={() => replace({ ...activity, sets: activity.sets.filter(item => item.key !== result.key) })} />
        </ResultFields>
      </fieldset>)}
      <button type="button" onClick={() => replace({ ...activity, sets: [...activity.sets,
        newSet(unit, grouped ? String(nextRound) : "")] })}>{cardio ? "Add cardio result" : "Add set"}</button>
    </>}
    {children}
  </fieldset>;
}

function when(value: string) { return value.trim() || null; }
function note(value: string) { return value.trim() ? value : null; }
function integer(value: string) {
  if (!value.trim()) return null;
  if (!/^\d+$/.test(value.trim()) || !Number.isSafeInteger(Number(value))) throw new Error("Enter a whole number.");
  return Number(value);
}
function tri(value: string) { return value ? value === "yes" : null; }

function toActivity(activity: Activity, options: Options, grouped: boolean) {
  const identity = options.exercises.find(item => item.id === activity.exercise);
  return {
    id: activity.id, kind: activity.kind, exercise_id: activity.exercise || null, notes: note(activity.notes),
    equipment: note(activity.equipment), skipped: activity.skipped,
    sets: activity.skipped ? [] : activity.sets.map(result => {
      const cardio = activity.kind === "cardio";
      const resistance = cardio ? "unknown" : mode(result, identity);
      const weight = resistance === "weight" && when(result.load);
      return {
        id: result.id, resistance: cardio ? "unknown" : result.resistance,
        load: weight ? { value: weight, unit: result.loadUnit, meaning: result.loadMeaning || null,
          approximate: result.approximateLoad } : null,
        setting: ["setting", "band"].includes(resistance) ? when(result.setting) : null,
        reps: cardio ? null : when(result.reps), full_reps: cardio ? null : integer(result.fullReps),
        outcome: result.outcome || null, reported_result: when(result.reportedResult),
        round_number: grouped ? integer(result.round) : null, purpose: cardio ? null : result.purpose || null,
        rpe: when(result.rpe), notes: note(result.notes), straps: cardio ? null : tri(result.straps),
        belt: cardio ? null : tri(result.belt), elbow_wraps: cardio ? null : tri(result.elbowWraps),
        execution_side: cardio ? null : result.side || null, duration: when(result.duration),
        approximate_duration: result.approximateDuration,
        distance: cardio && when(result.distance) ? { value: when(result.distance), unit: result.distanceUnit,
          approximate: result.approximateDistance } : null, intensity: cardio ? when(result.intensity) : null,
      };
    }),
  };
}

function selectedBlock(session: Session) {
  return /^unprogrammed(?:\b|_)/i.test(session.description.trim()) ? "unassign" : session.block;
}

function coveringBlocks(options: Options, date: string) {
  return options.blocks.filter(block => block.starts_on <= date && (!block.ends_on || date <= block.ends_on));
}

function reviewTime(start: string, end: string) {
  const time = start || end;
  if (!time) return "";
  const hour = Number(time.slice(0, 2));
  return hour >= 4 && hour < 12 ? "Morning" : hour >= 12 && hour < 18 ? "Afternoon" : "Night";
}

function WorkoutReview({ plan, session, entries, options, editSaved, correction }: {
  plan: Plan; session: Session; entries: Entry[]; options: Options; editSaved: (id: string) => void; correction?: boolean;
}) {
  if (plan.stage === "dates") return <section className="surface">
    <h2>Check workout dates</h2>
    <p>{correction ? "Proposed workout" : "New workout"} · {session.date} · {session.description || "Workout"} {[session.start, session.end].filter(Boolean).join(" to ")}</p>
    <p>{entries.flatMap(entry => isGroup(entry) ? entry.members : [entry])
      .map(entry => options.exercises.find(item => item.id === entry.exercise)?.name).filter(Boolean).join(", ")}</p>
    {plan.shared?.length ? <ul className="period-records">{plan.shared.map(workout => <li key={workout.id}>
      <strong>{workout.description || "Saved workout"} · {workout.logged_on}</strong>
      {workout.original_logged_on && workout.original_logged_on !== workout.logged_on &&
        <span>Originally logged on {workout.original_logged_on}</span>}
      {(workout.started_at || workout.ended_at) && <span>{[workout.started_at, workout.ended_at].filter(Boolean).join(" to ")}</span>}
      <span>{[...workout.activities, ...workout.durations].join(" · ")}</span>
      <button type="button" onClick={() => editSaved(workout.id)}>Edit saved workout date</button>
    </li>)}</ul> : <p>The date is free now. Check the assignment again.</p>}
  </section>;
  if (plan.stage === "assignment") return <section className="surface">
    <h2>Review the block assignment</h2>
    <p>Choose a block or unassign this workout before saving.</p>
    {plan.covering?.length ? <ul>{plan.covering.map(block => <li key={block.id}>{blockName(block)}</li>)}</ul> : null}
  </section>;
  return <section className="surface">
    <h2>Review workout</h2>
    <p>{session.date} · {session.description || "Workout"}{plan.time_of_day && " · " + plan.time_of_day}</p>
    <p>{plan.block ? blockName(plan.block) : plan.explicitly_unassigned ? "Explicitly unassigned" : "Unassigned"}</p>
    {plan.boundary_edits?.map(change => <div key={change.before.id} className="profile-group">
      <p>{blockName(change.before)} → {blockName(change.after)}</p>
      {change.overlaps.length > 0 && <p>Overlaps · {change.overlaps.map(blockName).join(" / ")}</p>}
    </div>)}
    {session.notes && <p className="workout-note">{session.notes}</p>}
    <ul>{plan.entries?.map((entry, index) => <li key={index}>
      {"members" in entry && <strong>{entry.kind === "circuit" ? "Circuit" : "Superset"}</strong>}
      {("members" in entry ? entry.members : [entry]).map((member, position) =>
        <details key={position}>
          <summary>{member.name} · {member.skipped ? "Skipped" : `${member.sets.length} ${member.sets.length === 1 ? "result" : "results"}`}</summary>
          {member.notes && <p className="workout-note">{member.notes}</p>}
          <ol>{member.sets.map((set, index) => <li key={index}>
            {resultSummary(set) || "Result unknown"}
            {set.notes && <p className="workout-note">{set.notes}</p>}
          </li>)}</ol>
        </details>)}
    </li>)}</ul>
    {Boolean(plan.omitted_sets || plan.omitted_activities) &&
      <p>Omitting {plan.omitted_sets} result rows and {plan.omitted_activities} activities without recorded results or notes.</p>}
  </section>;
}

type SavedResult = {
  id: string; position: number; round_number: number | null; resistance: string; setting: string | null;
  setting_kind: string | null; load: string | null; load_unit: string | null; load_meaning: string | null;
  approximate_load: boolean; reported_reps: string | null; full_reps: number | null; outcome: string | null;
  missed: boolean | null; partial: boolean | null; partial_fraction: string | null; result_text: string | null;
  duration_input: string | null; approximate_duration: boolean; distance: string | null; distance_unit: string | null;
  approximate_distance: boolean; intensity: string | null; rpe_input: string | null; purpose: string | null;
  execution_side: string | null; straps: boolean | null; belt: boolean | null; elbow_wraps: boolean | null; notes: string | null;
};
type SavedSession = Saved & {
  time_of_day: string | null; approximate_date: boolean; started_at: string | null; ended_at: string | null;
  notes: string | null; block_name: string | null; week: number | null; days: number[];
  activities: { id: string; name: string; group_kind: string | null; group_id: string | null; skipped: boolean;
    kind: string; notes: string | null; equipment: string | null; classification: string | null; sets: SavedResult[] }[];
};

function resultSummary(result: SavedResult) {
  const equipment = ([["straps", "Straps"], ["belt", "Belt"], ["elbow_wraps", "Elbow wraps"]] as const)
    .flatMap(([key, label]) => result[key] === null ? [] : [`${label} ${result[key] ? "yes" : "no"}`]);
  return [
    result.round_number && `Round ${result.round_number}`,
    result.load !== null && `${result.approximate_load ? "Approx. " : ""}${result.load} ${result.load_unit} ${conventions[result.load_meaning ?? ""]}`,
    result.setting && `${result.setting_kind === "band" ? "Band" : "Setting"} ${result.setting}`,
    result.resistance === "fixed" && "Fixed resistance",
    result.reported_reps !== null && `${result.reported_reps} reported reps`,
    result.full_reps !== null && `${result.full_reps} full reps`, result.partial && "Partial rep",
    result.outcome ? outcomes[result.outcome as keyof typeof outcomes] : result.missed ? "Missed" : null,
    result.result_text, result.duration_input && `${result.approximate_duration ? "Approx. " : ""}${result.duration_input}${result.duration_input.includes(":") ? "" : " s"} duration`,
    result.distance !== null && `${result.approximate_distance ? "Approx. " : ""}${result.distance} ${result.distance_unit}`,
    result.intensity, result.rpe_input && `RPE ${result.rpe_input}`, result.purpose && purposes[result.purpose as keyof typeof purposes],
    result.execution_side, ...equipment,
  ].filter(Boolean).join(" · ");
}

export function SavedWorkout({ id, username }: { id: string; username: string }) {
  const [record, setRecord] = useState<SavedSession>();
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    accountRequest<SavedSession>(username, "workouts/" + id, controller.signal)
      .then(result => { if (!controller.signal.aborted) { setRecord(result); setError(false); } })
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [username, id, attempt]);
  if (error) return <p role="alert">Unable to open the saved workout. <button type="button" onClick={() => setAttempt(attempt + 1)}>Retry</button></p>;
  if (!record) return <p role="status">Loading workout…</p>;
  return <section className="surface">
    <h2>{record.description || "Workout"}</h2>
    <p>{record.logged_on}{record.approximate_date && " (approximate)"}{record.time_of_day && " · " + record.time_of_day}
      {(record.started_at || record.ended_at) && " · " + [record.started_at, record.ended_at].filter(Boolean).join(" to ")}</p>
    {record.block_name && <p>{record.block_name}{record.week && ` · Week ${record.week}`}
      {record.days.length > 0 && ` · Days ${record.days.join(", ")}`}</p>}
    {record.notes && <p className="workout-note">{record.notes}</p>}
    {record.activities.map((activity, index) => <section className="profile-group" key={activity.id}>
      {activity.group_id && activity.group_id !== record.activities[index - 1]?.group_id &&
        <p>{kinds[activity.group_kind as keyof typeof kinds]}</p>}
      <h3>{activity.name}</h3>
      {activity.skipped && <p>Skipped</p>}
      {activity.equipment && <p>{activity.equipment}</p>}
      {activity.notes && <p className="workout-note">{activity.notes}</p>}
      {activity.sets.length > 0 && <ol>{activity.sets.map(result => <li key={result.id}>
        {resultSummary(result) || "Result unknown"}
        {result.notes && <p className="workout-note">{result.notes}</p>}
      </li>)}</ol>}
    </section>)}
  </section>;
}

export function ManualWorkout({ username, active, dirty, refresh, openLibrary, manageBlocks, editSaved, cancel,
  source, corrected }: {
  username: string; active: boolean; dirty: (value: boolean) => void; refresh: () => void;
  openLibrary: () => void; manageBlocks: () => void; editSaved: (id: string) => void; cancel: () => void; source?: Source; corrected?: (outcome: Saved) => void;
}) {
  const [base, setBase] = useState(source);
  const [conflict, setConflict] = useState<{ latest: Source; proposed: Values }>();
  const [session, setSession] = useState<Session | undefined>(() => source && sessionFrom(source.values));
  const [entries, setEntries] = useState<Entry[]>(() => source ? entriesFrom(source.values) : []);
  const [options, setOptions] = useState<Options>();
  const [signal, setSignal] = useState<AbortSignal>();
  const [review, setReview] = useState<Plan>();
  const [datesAccepted, setDatesAccepted] = useState<{ id: string; revision: number }[]>([]);
  const [saved, setSaved] = useState<Saved>();
  const [showSaved, setShowSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<Failure>();
  const [optionsError, setOptionsError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const submission = useRef("");

  function request<T>(path: string, controller: AbortSignal, body?: object) {
    return accountRequest<T>(username, path, controller, body).catch(error => {
      if (error instanceof AccountRequestError && (error.status === 401 ||
          error.message === "Account changed. Check your session.")) refresh();
      throw error;
    });
  }

  useEffect(() => {
    const controller = new AbortController();
    setSignal(controller.signal);
    setBusy(false);
    return () => controller.abort();
  }, [username]);

  useEffect(() => {
    if (!active || !signal || saved) return;
    const controller = new AbortController();
    const pending = AbortSignal.any([controller.signal, signal]);
    const suffix = session?.date ? "?on=" + encodeURIComponent(session.date) : "";
    request<Options>("workouts/form" + suffix, pending).then(next => {
      if (pending.aborted) return;
      setOptions(next);
      setOptionsError(false);
      setSession(previous => previous ?? newSession(next.proposed_date));
    }).catch(() => { if (!pending.aborted) setOptionsError(true); });
    return () => controller.abort();
  }, [active, signal, session?.date, attempt, saved]);

  function edit<K extends keyof Session>(key: K, value: Session[K]) {
    setSession(previous => previous && { ...previous, [key]: value });
    if (key === "date") setDatesAccepted([]);
    dirty(true);
    setReview(undefined);
    setFailure(undefined);
  }
  function editEntries(next: Entry[]) {
    setEntries(next);
    dirty(true);
    setReview(undefined);
    setFailure(undefined);
  }

  function restart() {
    setSaved(undefined);
    setShowSaved(false);
    setSession(undefined);
    setDatesAccepted([]);
    setEntries([]);
    setReview(undefined);
    setFailure(undefined);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !session || !signal || !options) return;
    setBusy(true);
    setFailure(undefined);
    let proposed: Values | undefined;
    try {
      const block = selectedBlock(session);
      const hasProgram = block !== "unassign" &&
        (block !== "auto" || (base ? Boolean(base.values.block_id) : coveringBlocks(options, session.date).length > 0));
      const draft = {
        logged_on: session.date, approximate_date: session.approximate, started_at: session.start || null,
        ended_at: session.end || null, description: session.description, notes: note(session.notes),
        assignment: ["auto", "unassign"].includes(block) ? block : "assign",
        block_id: ["auto", "unassign"].includes(block) ? null : block,
        week: hasProgram ? integer(session.week) : null,
        days: hasProgram && session.days.trim() ? session.days.split(",").map(integer) : [],
        shared_date_review: review?.stage === "dates" ?
          (review.shared ?? []).map(({ id, revision }) => ({ id, revision })) : datesAccepted,
        entries: entries.map(entry => isGroup(entry) ? { id: entry.id, kind: entry.kind,
          members: entry.members.map(member => toActivity(member, options, true)) } : toActivity(entry, options, false)),
      };
      proposed = JSON.parse(JSON.stringify(draft)) as Values;
      const path = base ? "sources/workouts/" + base.id : "workouts";
      const payload = base ? { revision: base.revision, action: "edit", workout: draft } : draft;
      if (review?.ready) {
        const outcome = await request<Saved>(path + "/save", signal,
          { draft: payload, token: review.token, submission_id: submission.current });
        if (signal.aborted) return;
        dirty(false);
        if (corrected) corrected(outcome);
        else setSaved(outcome);
        refresh();
      } else {
        const next = await request<Plan>(path + "/preview", signal, payload);
        if (!signal.aborted) {
          // Retrying this review repeats one submission. A later edit is a different one.
          submission.current = crypto.randomUUID();
          if (next.stage !== "dates") setDatesAccepted(draft.shared_date_review);
          setReview(next);
        }
      }
    } catch (error) {
      if (signal.aborted) return;
      if (error instanceof AccountRequestError && error.status === 409) {
        setReview(undefined);
        if (base && proposed) {
          try {
            const latest = await request<Source>("sources/workouts/" + base.id, signal);
            if (!signal.aborted && latest.revision !== base.revision) setConflict({ latest, proposed });
          } catch (loadError) {
            if (!signal.aborted) setFailure({ path: "", message: (loadError as Error).message });
            return;
          }
        }
      }
      setFailure({ path: error instanceof AccountRequestError ? error.fields[0] ?? "" : "",
        message: error instanceof Error ? error.message : "Unable to confirm the save. Try again." });
    } finally {
      if (!signal.aborted) setBusy(false);
    }
  }

  if (saved) return <>
    <p role="status">Workout saved · {saved.logged_on}</p>
    <div className="choices">
      <button type="button" onClick={() => setShowSaved(!showSaved)} aria-expanded={showSaved}>View saved workout</button>
      <button type="button" onClick={restart}>New workout</button>
    </div>
    {showSaved && <SavedWorkout id={saved.id} username={username} />}
  </>;
  if (!options || !session || !signal) return optionsError ?
    <p role="alert">Workout settings are unavailable. <button onClick={() => setAttempt(attempt + 1)}>Retry</button></p> :
    <p role="status">Loading workout form…</p>;
  const unit = options.display_units === "metric" ? "kg" : "lb";
  const freeze = Boolean(review && review.stage !== "assignment");
  const automatic = coveringBlocks(options, session.date);
  const blockSelection = selectedBlock(session);
  const unmatched = blockSelection === "auto" && (base ? !base.values.block_id : !automatic.length);
  function replaceEntry(index: number, entry: Entry) {
    editEntries(entries.map((item, position) => position === index ? entry : item));
  }
  const moveToGroup = (activity: Activity, key: string) => {
    editEntries(entries.filter(item => item.key !== activity.key).map(item => isGroup(item) && item.key === key ?
      { ...item, members: [...item.members, { ...activity, sets: activity.sets.map((result, index) =>
        ({ ...result, round: String(index + 1) })) }] } : item));
  };
  return <form className="manual-workout" onSubmit={submit}>
    <fieldset disabled={busy}>
      <fieldset hidden={freeze} disabled={freeze}>
        <section className="surface">
          <div className="profile-row">
            <DateField label="Workout date" required today={options.today} max={options.today} past value={session.date}
              onChange={event => edit("date", event.target.value)} />
            <label>Description<input value={session.description} maxLength={160}
              onChange={event => edit("description", event.target.value)} /></label>
          </div>
          <FieldProblem failure={failure} field="logged_on" />
          <Check value={session.approximate} change={value => edit("approximate", value)}>Approximate workout date</Check>
          <div className="profile-row">
            <label>Started at<input type="time" step="any" value={session.start} onChange={event => edit("start", event.target.value)} /></label>
            <label>Ended at<input type="time" step="any" value={session.end} onChange={event => edit("end", event.target.value)} /></label>
          </div>
          {reviewTime(session.start, session.end) && <p>{reviewTime(session.start, session.end)}</p>}
          <label>Training block<select value={blockSelection} disabled={blockSelection !== session.block} onChange={event => {
            const block = event.target.value;
            const original = base && (block === "auto" || block === base.values.block_id) ? sessionFrom(base.values) : undefined;
            setSession({ ...session, block, week: original?.week ?? "", days: original?.days ?? "" });
            dirty(true); setReview(undefined); setFailure(undefined);
          }}>
            <option value="auto">{base ? "Keep existing assignment" : automatic.length === 1 && !session.approximate ? "Default · " + blockName(automatic[0]) :
              automatic.length > 0 ? "Review blocks covering this date" : "Default · No covering block"}</option>
            <option value="unassign">Unassigned</option>
            {options.blocks.map(block => <option key={block.id} value={block.id}>{blockName(block)}</option>)}
          </select></label>
          <FieldProblem failure={failure} field="assignment" />
          <button type="button" onClick={manageBlocks}>Manage blocks</button>
          {blockSelection !== "unassign" && !unmatched && <div className="profile-row">
            <label>Program week<input type="number" min={1} step={1} value={session.week}
              onChange={event => edit("week", event.target.value)} /></label>
            <label>Program days<input value={session.days} placeholder="4, 5" onChange={event => edit("days", event.target.value)} /></label>
          </div>}
          <label>Session notes<textarea rows={3} value={session.notes} maxLength={20000}
            onChange={event => edit("notes", event.target.value)} /></label>
        </section>
        {entries.map((entry, index) => {
          const path = `entries.${index}`;
          const actions = <Move index={index} length={entries.length} label={`${kinds[entry.kind]} ${index + 1}`}
            move={offset => editEntries(swap(entries, index, offset))}
            remove={() => editEntries(entries.filter(item => item.key !== entry.key))} />;
          if (isGroup(entry)) return <section key={entry.key} className="surface">
            <h2>{kinds[entry.kind]}</h2>
            {source && <Select value={entry.kind} label="Group type" options={{ superset: "Superset", circuit: "Circuit" }}
              change={kind => replaceEntry(index, { ...entry, kind: kind as Group["kind"] })} />}
            <FieldProblem field={path} failure={failure} />
            {entry.members.map((member, memberIndex) => <ActivityFields key={member.key} activity={member} date={session.date}
              options={options} request={request} signal={signal} openLibrary={openLibrary} grouped failure={failure}
              path={`${path}.members.${memberIndex}`} replace={updated =>
                replaceEntry(index, { ...entry, members: entry.members.map(item => item.key === updated.key ? updated : item) })}>
              <Move index={memberIndex} length={entry.members.length} label={`member ${memberIndex + 1}`}
                move={offset => replaceEntry(index, { ...entry, members: swap(entry.members, memberIndex, offset) })}
                remove={() => replaceEntry(index, { ...entry, members: entry.members.filter(item => item.key !== member.key) })} />
              <button type="button" onClick={() => editEntries(entries.flatMap(item => item.key === entry.key ?
                [{ ...entry, members: entry.members.filter(item => item.key !== member.key) },
                  { ...member, sets: member.sets.map(result => ({ ...result, round: "" })) }] : [item]))}>Move out of group</button>
            </ActivityFields>)}
            <div className="choices">
              <button type="button" onClick={() => replaceEntry(index, { ...entry,
                members: [...entry.members, newActivity("exercise", unit, true)] })}>Add exercise to group</button>
              <button type="button" onClick={() => replaceEntry(index, { ...entry,
                members: [...entry.members, newActivity("cardio", unit, true)] })}>Add cardio to group</button>
            </div>
            {actions}
          </section>;
          return <section key={entry.key} className="surface">
            <ActivityFields activity={entry} options={options} date={session.date} request={request} signal={signal}
              openLibrary={openLibrary} grouped={false} path={path} failure={failure} replace={value => replaceEntry(index, value)}>
              {entries.some(isGroup) && <label>Move into group<select value="" onChange={event => moveToGroup(entry, event.target.value)}>
                <option value="">Choose a group</option>
                {entries.filter(isGroup).map((group, index) => <option key={group.key} value={group.key}>{kinds[group.kind]} {index + 1}</option>)}
              </select></label>}
              {actions}
            </ActivityFields>
          </section>;
        })}
        <div className="choices">
          <button type="button" onClick={() => editEntries([...entries, newActivity("exercise", unit)])}>Add exercise</button>
          <button type="button" onClick={() => editEntries([...entries, newActivity("cardio", unit)])}>Add cardio</button>
          {(["superset", "circuit"] as const).map(kind => <button type="button" key={kind}
            onClick={() => editEntries([...entries, { key: crypto.randomUUID(), kind,
              members: [newActivity("exercise", unit, true), newActivity("exercise", unit, true)] }])}>Add {kind}</button>)}
        </div>
      </fieldset>
      {review && <WorkoutReview plan={review} session={session} entries={entries} options={options} correction={Boolean(source)} editSaved={key => {
        setReview(undefined);
        setDatesAccepted([]);
        editSaved(key);
      }} />}
      {failure && <p role="alert">{failure.message}</p>}
      {conflict && base && <section className="surface">
        <h2>Review concurrent changes</h2>
        <ValueChanges opened={base.values} current={conflict.latest.values} proposed={conflict.proposed} names={base.activities} />
        <button type="button" onClick={() => {
          const merged = mergeWorkout(base.values, conflict.latest.values, conflict.proposed);
          setSession(sessionFrom(merged));
          setEntries(entriesFrom(merged));
          setBase(conflict.latest);
          setConflict(undefined);
          setDatesAccepted([]);
          setFailure(undefined);
        }}>Review draft against latest</button>
      </section>}
      {optionsError && <p role="alert">Unable to refresh workout choices. <button type="button"
        onClick={() => setAttempt(attempt + 1)}>Retry</button></p>}
      <div className="choices">
        <button disabled={Boolean(conflict)}>{busy ? "Working…" : review?.ready ? "Save workout" :
          review?.stage === "dates" ? (review.shared?.length ? "Confirm same date" : "Continue review") : "Review workout"}</button>
        {review && <button type="button" onClick={() => { setReview(undefined); setFailure(undefined); }}>{review.stage === "dates" ? source ? "Edit proposed workout date" : "Edit new workout date" : "Edit workout draft"}</button>}
        <button type="button" onClick={cancel}>Cancel workout</button>
      </div>
    </fieldset>
  </form>;
}

function asString(value: unknown) { return value == null ? "" : String(value); }
function flag(value: unknown) { return value == null ? "" : value === true ? "yes" : "no"; }

function sessionFrom(values: Values): Session {
  return {
    date: asString(values.logged_on), approximate: values.approximate_date === true,
    start: asString(values.started_at), end: asString(values.ended_at), description: asString(values.description),
    notes: asString(values.notes), block: asString(values.block_id ?? values.assignment) || "auto",
    week: asString(values.week), days: (values.days as number[] | undefined)?.join(", ") ?? "",
  };
}

function entriesFrom(values: Values): Entry[] {
  const entries = (values.entries ?? []) as Values[];
  const asActivity = (row: Values): Activity => ({
    key: asString(row.id) || crypto.randomUUID(), id: asString(row.id) || undefined,
    kind: row.kind as Activity["kind"], exercise: asString(row.exercise_id), notes: asString(row.notes),
    equipment: asString(row.equipment), skipped: row.skipped === true,
    sets: ((row.sets ?? []) as Values[]).map(result => {
      const load = result.load as Values | undefined;
      const distance = result.distance as Values | undefined;
      const defaults = newSet("lb");
      return {
        ...defaults, key: asString(result.id) || defaults.key, id: asString(result.id) || undefined,
        resistance: asString(result.resistance) || "auto", load: asString(load?.value),
        loadUnit: asString(load?.unit) || defaults.loadUnit, loadMeaning: asString(load?.meaning),
        approximateLoad: load?.approximate === true, setting: asString(result.setting), reps: asString(result.reps),
        fullReps: asString(result.full_reps), outcome: asString(result.outcome), reportedResult: asString(result.reported_result),
        round: asString(result.round_number), purpose: asString(result.purpose), rpe: asString(result.rpe),
        notes: asString(result.notes), straps: flag(result.straps), belt: flag(result.belt), elbowWraps: flag(result.elbow_wraps),
        side: asString(result.execution_side), duration: asString(result.duration), approximateDuration: result.approximate_duration === true,
        distance: asString(distance?.value), distanceUnit: asString(distance?.unit) || defaults.distanceUnit,
        approximateDistance: distance?.approximate === true, intensity: asString(result.intensity),
      };
    }),
  });
  return entries.map(row => row.members ? {
    key: asString(row.id) || crypto.randomUUID(), id: asString(row.id) || undefined,
    kind: row.kind as Group["kind"], members: (row.members as Values[]).map(asActivity),
  } : asActivity(row));
}

// The reviewed draft is authoritative for fields the user changed. Preserve concurrent
// values for untouched fields, including data on retained workout entries.
function mergeWorkout(opened: Values, latest: Values, proposed: Values): Values {
  const merged = { ...latest };
  for (const [field, value] of Object.entries(proposed)) {
    if (field === "shared_date_review") continue;
    const original = opened[field];
    if (JSON.stringify(value ?? null) === JSON.stringify(original ?? null)) continue;
    if (["entries", "members", "sets"].includes(field)) {
      const before = (original ?? []) as Values[];
      const current = (latest[field] ?? []) as Values[];
      const keys = (rows: Values[]) => rows.map(row => row.id ?? null);
      const requested = value as Values[];
      const unchangedOrder = JSON.stringify(keys(before)) === JSON.stringify(keys(requested));
      const rows = unchangedOrder ? current : requested;
      merged[field] = rows.flatMap(row => {
        if (!row.id) return [row];
        const old = before.find(item => item.id === row.id);
        const now = current.find(item => item.id === row.id);
        const edit = requested.find(item => item.id === row.id);
        if (old && now && edit) return [mergeWorkout(old, now, edit)];
        return old && !now ? [] : [row];
      });
    } else {
      merged[field] = value;
    }
  }
  return merged;
}
