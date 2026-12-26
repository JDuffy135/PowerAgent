import type { SourceKind, SourceLink } from "../records/source-editor";

// Responses from /api/analytics. Values arrive exact, with a rounded value in the display unit.
type Quantity = { value: string; unit: string; display: { value: string; unit: string } };
type Plain = { value: string; display: string };
type Best = { value: Quantity; set_ids: string[]; dates: string[] };
type Reason = { reason: string; count: number };
type Exercise = { id: string; name: string };
export type Period = {
  first: string | null; last: string | null; first_basis: string; through_today: boolean; scope: string;
  named: { kind: string; id: string; name: string; starts_on: string; ends_on: string | null; status: string }[];
  sessions_outside_block?: { count: number };
};
export type Workout = {
  id: string; on: string; approximate_date: boolean; description: string; block: string | null; week: number | null; days: number[];
  work: { exercise: string; kind: string; sets: number; seconds: Plain | null; distance: Quantity | null }[];
};
type SetRow = {
  workout_id: string; exercise: string; exercise_id: string; on: string; position: number; result: string;
  full_reps: number | null; reported_reps: string | null; purpose: string | null; notes: string | null;
  execution_side: string | null; straps: boolean | null; belt: boolean | null; elbow_wraps: boolean | null; equipment: string | null;
  duration_input: string | null; result_text: string | null;
  load: (Quantity & { entered: { value: string; unit: string }; convention: string; approximate: boolean }) | null;
  effort: { rating: string | null; status: string };
};
type Estimate = { unavailable: string } | { calculation_reps: string; formula: string; e1rm: Quantity };
type Evidence = {
  sets: Record<string, SetRow>; workouts: Record<string, Workout>;
  estimates: Record<string, { performed_reps: number | null; unadjusted: Estimate; adjusted: Estimate }>;
};
type Base = { today: string; withheld_imports: number };
type Volume = { convention: string; value: Quantity; sets: number; of_sets: number };
export type Training = Base & {
  period: Period; workouts: Record<string, Workout>;
  dates: { on: string; workout_ids: string[]; sets: number; full_reps: number; load_volume: Volume[] }[];
  volume: { sets: number; full_reps: number; load_volume: Volume[]; load_not_counted: Reason[]; excluded: Reason[] };
  effort: { threshold: Plain; sets_at_or_above: number } &
    Record<"reported" | "assumed" | "below" | "uncertain" | "assumed_uncertain" | "needs_review" | "unknown", string[]>;
  frequency: { workout_ids: string[]; training_date_count: number; sessions: number; dates_per_week: Plain | null;
    weeks: { first: string; last: string; training_dates: number; sessions: number; workout_ids: string[] }[];
    unlogged_spans: { first: string; last: string; days: number }[] };
  timed: { exercise_id: string; kind: string; dates: { on: string; workout_ids: string[]; seconds: Plain | null; distance: Quantity | null }[] }[];
  exercises: { exercise: Exercise }[]; excluded_by_filters: Reason[];
  coverage: { saved_sessions: number; first_saved: string | null; last_saved: string | null;
    sessions_without_matching_work: string[]; sessions_with_pending_review: string[];
    approximate_dates_near_endpoints: { workout_id: string }[] };
};
const strengthNames = { heaviest_single: "Observed single", unadjusted_e1rm: "Unadjusted e1RM", adjusted_e1rm: "RPE-adjusted e1RM" };
type Line = keyof typeof strengthNames;
const lines = Object.keys(strengthNames) as Line[];
type Group = { overall: Best | null; period: Best | null };
export type Strength = Base & Evidence & {
  period: Period; excluded_by_filters: Reason[]; approximate_dates_near_endpoints: { workout_id: string }[];
  exercises: { exercise: Exercise; excluded: Reason[]; other_resistance: { kind: string }[]; series: {
    convention: string; side: string | null; measures: Record<string, Group & { excluded: Reason[] }>;
    rep_records: { at_least: (Group & { reps: number })[]; exact: (Group & { reps: number })[] };
    sessions: ({ workout_id: string; on: string } & Record<Line, Best | null>)[];
  }[] }[];
};
type Window = { first: string; last: string; best: Best | null; nearest: Best | null };
type Endpoints = { opening: Window; closing: Window; change: { difference: Quantity; percent: Plain | null } | null;
  peak: Best | null; latest: Best | null; unavailable: string[] };
export type Annual = Base & Evidence & {
  first: string; last: string; window_days: number; coverage: { saved_sessions: number; first_saved: string | null; last_saved: string | null };
  lifts: { slot: string; status: string; filters_not_applicable: string[]; exercises: { exercise: Exercise;
    competition_from: string; competition_through: string; series: Record<Line, Endpoints>;
    equipment_differences: Record<string, unknown>; excluded_by_filters: Reason[] }[] }[];
};
type Reading = Quantity & { id: string; on: string; notes: string | null; approximate: boolean; recorded_at?: string | null;
  defaulted_day?: boolean; entered: { value: string; unit: string } };
type Difference = { difference: Quantity; percent: Plain | null } | null;
export type Body = { today: string; period: Period; withheld_imports: Record<string, number>;
  bodyweight: { readings: Reading[]; change: Difference };
  circumference: { site: string; side: string | null; flexed: boolean | null; readings: Reading[]; change: Difference }[];
  nutrition: { dates: number; elapsed_days: number; metrics: Record<Nutrient, { dates: number; average: Quantity | null }>;
    records: { id: string; on: string; notes: string | null; estimated: boolean; values: Record<Nutrient, Quantity | null> }[] };
};
export type Comparison = { changes: { earlier: number; later: number; measures: { measure: string; exercise_id?: string; convention?: string; side?: string | null;
  earlier: Quantity | Plain | null; later: Quantity | Plain | null; change: { difference: Quantity | Plain; percent: Plain | null } | null }[] }[] };
export type Options = { today: string; exercises: { id: string; name: string; sets: number; type: string | null; grip?: string; machine?: string; distinguishing_label?: string }[];
  blocks: NamedPeriod[]; phases: NamedPeriod[] };
export type NamedPeriod = { id: string; name: string; starts_on: string; ends_on: string | null; status: string };
type Nutrient = "kcal" | "protein_g" | "carbohydrate_g" | "fat_g";

// What the page draws

export type Contributor = { link: SourceLink; label: string; details: string[] };
export type Point = {
  key: string; series: number; on: string; span?: { first: string; last: string }; value: number; shown: string;
  note?: string; hollow?: boolean; explained?: boolean; contributors: Contributor[];
};
export type ChartData = { key: string; title: string; unit: string; series: string[]; bar?: boolean; whole?: boolean; points: Point[]; missing?: string };
export type RecordRow = { name: string; cells: { missing?: string; value: string; dates: string; equipment: string; sources: Contributor[] }[] };
export type RecordTable = { title: string; columns: string[]; rows: RecordRow[]; more?: boolean; exercise?: string };
export type View = { period: Period; charts: ChartData[]; tables: RecordTable[]; coverage: string[]; summary: string[] };

export const measures = {
  workouts: {
    strength: "Strength and rep records", annual: "Competition lifts over a year", sessions: "Training sessions",
    weeks: "Training dates per week", sets: "Working sets", reps: "Completed reps", load: "Load volume",
    time: "Recorded time", distance: "Recorded distance",
  },
  bodyweight: { bodyweight: "Bodyweight" },
  measurements: { circumference: "Circumference" },
  nutrition: { kcal: "Calories", protein_g: "Protein", carbohydrate_g: "Carbohydrate", fat_g: "Fat" },
} satisfies Record<SourceKind, Record<string, string>>;
export const conventions: Record<string, string> = {
  total: "total load", per_hand: "load per hand", per_side: "load per side", added: "added load", assistance: "assistance",
};
const reasonNames: Record<string, string> = {
  result_unconfirmed: "result not confirmed", warmup: "warm-up", timed_without_reps: "timed without reps", partial_only: "partial reps only",
  unsuccessful_attempt: "missed attempt", reps_uncertain: "uncertain rep count", load_unknown: "unknown load or unit",
  equipment_setting: "machine or band setting", fixed_resistance: "fixed resistance", assistance: "assisted",
  contains_miss: "set with a miss", contains_partial: "set with a partial rep", performed_single: "performed single", no_rep_count: "no rep count",
  no_completed_rep: "no completed rep", different_rep_count: "other rep counts", effort_missing: "no RPE recorded", above_ten_reps: "more than 10 reps",
  effort_approximate: "approximate RPE", effort_range: "RPE range", effort_bounded: "open-ended RPE", adjusted_reps_above_ten: "more than 10 adjusted reps",
  load_not_total: "load is not a total", purpose_different: "different set purpose", effort_below: "below the RPE", effort_unknown: "effort not recorded",
  effort_uncertain: "uncertain effort", effort_assumed_uncertain: "assumed effort only", effort_needs_review: "effort left in a note",
};
const readable = (value: string) => reasonNames[value] ?? value.replaceAll("_", " ");
const plural = (count: number, one: string, many = one + "s") => `${count.toLocaleString("en-US")} ${count === 1 ? one : many}`;
export const show = (item: Quantity | Plain) => typeof item.display === "string" ? item.display :
  `${Number(item.display.value).toLocaleString("en-US", { maximumFractionDigits: 4 })} ${item.display.unit}`;
export const signed = (item: Quantity | Plain) => (item.value.startsWith("-") || Number(item.value) === 0 ? "" : "+") + show(item);
const amount = (item: Quantity) => Number(item.display.value);

export function clock(seconds: string) {
  const total = Math.round(Number(seconds));
  const pad = (value: number) => String(value).padStart(2, "0");
  const hours = Math.floor(total / 3600);
  return `${hours ? hours + ":" + pad(Math.floor(total / 60) % 60) : Math.floor(total / 60)}:${pad(total % 60)}`;
}

function reasons(label: string, items: Reason[]) {
  return items.length ? [`${label}: ${items.map(item => `${item.count} ${readable(item.reason)}`).join(", ")}.`] : [];
}

function equipment(row: SetRow) {
  const known = ([["straps", "straps"], ["belt", "belt"], ["elbow_wraps", "elbow wraps"]] as const)
    .flatMap(([field, name]) => row[field] === null ? [] : [row[field] ? name : `no ${name}`]);
  const text = [...known, row.equipment].filter(Boolean).join(", ");
  return text ? text[0].toUpperCase() + text.slice(1) : "Equipment not recorded";
}

function workoutSource(workout: Workout, work = true): Contributor {
  const place = [workout.block, workout.week && `Week ${workout.week}`, workout.days.length && `Day ${workout.days.join(", ")}`]
    .filter(Boolean).join(" · ");
  return { link: { kind: "workouts", id: workout.id },
    label: `${workout.on}${workout.approximate_date ? " (approximate)" : ""} · ${workout.description || "Workout"}`,
    details: [place || "No training block", ...(work ? workout.work.map(item => [item.exercise,
      item.seconds || item.distance || item.kind === "cardio" ? [item.seconds ? clock(item.seconds.value) : "time unknown",
        item.distance ? show(item.distance) : item.kind === "cardio" ? "distance unknown" : null].filter(Boolean).join(", ") : null,
      item.kind === "cardio" ? null : plural(item.sets, "set")].filter(Boolean).join(" · ")) : [])] };
}

function setSource(id: string, data: Evidence, line?: string): Contributor {
  const row = data.sets[id];
  const workout = data.workouts[row.workout_id];
  const load = row.load && `${row.load.approximate ? "≈" : ""}${show(row.load)}${
    row.load.entered.unit === row.load.display.unit ? "" : ` (entered ${row.load.entered.value} ${row.load.entered.unit})`}`;
  const result = row.full_reps === null ? row.result_text ?? readable(row.result) : row.full_reps === 0 ? readable(row.result) :
    `${row.full_reps} ${row.full_reps === 1 ? "rep" : "reps"}`;
  const effort = row.effort.rating ? `RPE ${row.effort.rating} reported` : row.effort.status === "assumed" ? "RPE 8 or higher assumed from the exercise type" :
    row.effort.status === "needs_review" ? "Effort left in a note" : "RPE not recorded";
  const found = line && data.estimates[id]?.[line === "adjusted_e1rm" ? "adjusted" : "unadjusted"];
  const steps = [];
  if (found && "formula" in found && row.load) {
    const reps = found.calculation_reps;
    if (line === "adjusted_e1rm") steps.push(`Adjustment: ${row.full_reps} performed + (10 − RPE ${row.effort.rating}) = ${reps} calculation reps`);
    steps.push(`${found.formula === "epley" ? "Epley" : "Brzycki"}: ${show(row.load)} × ${
      found.formula === "epley" ? `(1 + ${reps} ÷ 30)` : `36 ÷ (37 − ${reps})`} = ${show(found.e1rm)} estimated`);
  }
  return { link: { kind: "workouts", id: row.workout_id },
    label: `${row.on} · ${row.exercise} · ${[load, result].filter(Boolean).join(" × ")}`,
    details: [`Set ${row.position} · ${[row.purpose && `${row.purpose === "warmup" ? "warm-up" : row.purpose} set`, row.execution_side, effort]
      .filter(Boolean).join(" · ")}`, equipment(row), ...steps, ...workoutSource(workout, false).details.map(item =>
        `${workout.description || "Workout"} · ${item}`)] };
}

function withheld(count: number) {
  return count ? [`${plural(count, "imported record")} not saved yet, so not included.`] : [];
}

function trainingCoverage(data: Training) {
  const { coverage, frequency } = data;
  return [
    `${plural(coverage.saved_sessions, "saved session")}${coverage.first_saved ? ` from ${coverage.first_saved} to ${coverage.last_saved}` : ""}.`,
    ...(coverage.sessions_without_matching_work.length ? [`${plural(coverage.sessions_without_matching_work.length, "session")} without matching work.`] : []),
    ...(data.period.sessions_outside_block?.count ? [`${plural(data.period.sessions_outside_block.count, "session")} on these dates outside the block.`] : []),
    ...(coverage.sessions_with_pending_review.length ? [`${plural(coverage.sessions_with_pending_review.length, "session")} with values waiting for review.`] : []),
    ...(coverage.approximate_dates_near_endpoints.length ? [`${plural(coverage.approximate_dates_near_endpoints.length, "approximate date")} near the start or end.`] : []),
    ...(frequency.unlogged_spans.length ? [`${plural(frequency.unlogged_spans.length, "stretch", "stretches")} of 7 or more days without a matching record. These are missing records, not confirmed rest.`] : []),
    ...reasons("Left out by filters", data.excluded_by_filters), ...withheld(data.withheld_imports),
  ];
}

export function trainingView(measure: string, data: Training): View {
  const sources = (ids: string[]) => ids.map(id => workoutSource(data.workouts[id]));
  const chart = (key: string, title: string, unit: string, points: Point[], extra: Partial<ChartData> = {}): ChartData =>
    ({ key, title, unit, series: [title], points, bar: true, ...extra });
  const point = (on: string, value: number, shown: string, ids: string[], extra: Partial<Point> = {}): Point =>
    ({ key: on, series: 0, on, value, shown, contributors: sources(ids), ...extra });
  const summary: string[] = [];
  let charts: ChartData[] = [];
  if (measure === "sessions") {
    const dates = new Map<string, string[]>();
    for (const id of data.frequency.workout_ids) dates.set(data.workouts[id].on, [...dates.get(data.workouts[id].on) ?? [], id]);
    charts = [chart(measure, "Training sessions", "sessions per date", [...dates].map(([on, ids]) =>
      point(on, ids.length, plural(ids.length, "session"), ids)), { whole: true })];
    summary.push(`${plural(data.frequency.sessions, "session")} on ${plural(data.frequency.training_date_count, "date")}`);
  } else if (measure === "weeks") {
    charts = [chart(measure, "Training dates", "dates per week, Monday to Sunday", data.frequency.weeks.map(week =>
      point(week.first, week.training_dates, plural(week.training_dates, "training date"), week.workout_ids,
        { span: { first: week.first, last: week.last }, note: plural(week.sessions, "session") })), { whole: true })];
    if (data.frequency.dates_per_week) summary.push(`${data.frequency.dates_per_week.display} training dates per week on average`);
  } else if (measure === "sets" || measure === "reps") {
    const sets = measure === "sets";
    charts = [chart(measure, sets ? "Working sets" : "Completed reps", `${sets ? "sets" : "reps"} per date`, data.dates.map(item =>
      point(item.on, sets ? item.sets : item.full_reps, sets ? plural(item.sets, "set") : plural(item.full_reps, "rep"), item.workout_ids)), { whole: true })];
    summary.push(`${plural(data.volume.sets, "set")} and ${plural(data.volume.full_reps, "completed rep")}`,
      ...reasons("Not counted", data.volume.excluded));
    const { effort } = data;
    summary.push(`${plural(effort.sets_at_or_above, "set")} at RPE ${effort.threshold.display} or higher: ${effort.reported.length} reported, ${
      effort.assumed.length} assumed from the exercise type. ${effort.unknown.length} with unknown effort, ${effort.below.length} below, ${
      effort.uncertain.length + effort.assumed_uncertain.length + effort.needs_review.length} uncertain.`);
  } else if (measure === "load") {
    charts = data.volume.load_volume.map(total => chart(total.convention, `Load volume, ${conventions[total.convention]}`,
      `${total.value.display.unit} per date`, data.dates.flatMap(item => {
        const found = item.load_volume.find(load => load.convention === total.convention);
        return found ? [point(item.on, amount(found.value), show(found.value), item.workout_ids,
          found.sets < found.of_sets ? { note: `${found.sets} of ${found.of_sets} sets have this load` } : {})] : [];
      })));
    summary.push(...data.volume.load_volume.map(item => `${show(item.value)} ${conventions[item.convention]}, from ${item.sets} of ${plural(item.of_sets, "set")}`),
      ...reasons("Load not counted", data.volume.load_not_counted));
  } else {
    const time = measure === "time";
    const names = new Map(data.exercises.map(item => [item.exercise.id, item.exercise.name]));
    charts = data.timed.map(item => {
      const known = item.dates.filter(date => time ? date.seconds : date.distance);
      const unknown = item.dates.length - known.length;
      const unit = time ? "minutes" : known[0]?.distance?.display.unit ?? "distance";
      return chart(item.exercise_id + item.kind, names.get(item.exercise_id) ?? "Activity", `${unit} per date`, known.map(date =>
        point(date.on, time ? Number(date.seconds!.value) / 60 : amount(date.distance!), time ? clock(date.seconds!.value) : show(date.distance!),
          date.workout_ids, time && item.kind === "cardio" && !date.distance ? { note: "Distance unknown" } : {})),
      unknown ? { missing: `${plural(unknown, "date")} with no recorded ${time ? "time" : "distance"}: ${
        item.dates.filter(date => !(time ? date.seconds : date.distance)).map(date => date.on).join(", ")}. Left blank rather than shown as zero.` } : {});
    }).filter(item => item.points.length || item.missing);
  }
  return { period: data.period, charts: charts.filter(item => item.points.length || item.missing), tables: [], coverage: trainingCoverage(data), summary };
}

const recordNames: Record<string, string> = {
  heaviest_load: "Heaviest completed load", heaviest_single: "Observed single", heaviest_attempt: "Heaviest attempt, completed or not",
  unadjusted_e1rm: "Unadjusted e1RM (estimate)", adjusted_e1rm: "RPE-adjusted e1RM (estimate)",
};

function bestCell(best: Best | null, data: Evidence, line?: string, empty = "No result") {
  if (!best) return { value: empty, dates: "", equipment: "", sources: [] };
  return { value: show(best.value), dates: best.dates.join(", ") + (best.dates.length > 1 ? " (tie)" : ""),
    equipment: [...new Set(best.set_ids.map(id => equipment(data.sets[id])))].join(" / "),
    sources: best.set_ids.map(id => setSource(id, data, line)) };
}

export function strengthView(data: Strength, filtered: boolean): View {
  const tables: RecordTable[] = [];
  const charts: ChartData[] = [];
  const several = data.exercises[0].series.length > 1;
  const summary: string[] = [];
  for (const item of data.exercises) for (const series of item.series) {
    const title = [item.exercise.name, (several || series.convention !== "total") && conventions[series.convention], series.side && `${series.side} side`]
      .filter(Boolean).join(", ");
    const columns = [filtered ? "Best with these filters, all dates" : "Overall record", "Within these dates"];
    const cells = (group: Group, line?: string) => [group.overall, group.period].map(best => bestCell(best, data, line));
    if (Object.values(series.measures).some(group => group.overall)) {
      tables.push({ title: `${title} records`, columns, rows: Object.entries(recordNames).map(([name, label]) =>
        ({ name: label, cells: cells(series.measures[name], name) })) });
      for (const [mode, label] of [["at_least", "Heaviest load for at least this many reps"], ["exact", "Heaviest load for exactly this many reps"]] as const) {
        if (series.rep_records[mode].length) tables.push({ title: `${title} · ${label}`, columns, more: true,
          rows: series.rep_records[mode].map(record => ({ name: plural(record.reps, "rep"), cells: cells(record) })) });
      }
    }
    // Sessions on one date share a point. Its value is the best of them.
    const points = new Map<string, Point>();
    for (const session of series.sessions) for (const [index, line] of lines.entries()) {
      const best = session[line];
      if (!best) continue;
      const key = `${series.convention}${series.side ?? ""}-${index}-${session.on}`;
      const known = points.get(key);
      const contributors = [...known?.contributors ?? [], ...best.set_ids.map(id => setSource(id, data, line))];
      if (known && known.value >= amount(best.value)) known.contributors = contributors;
      else points.set(key, { key, series: index, on: session.on, value: amount(best.value), shown: show(best.value), contributors, explained: index > 0 });
    }
    if (points.size) charts.push({ key: `${item.exercise.id}-${series.convention}-${series.side ?? ""}`, title,
      unit: Object.values(series.measures).map(group => group.overall?.value.display.unit).find(Boolean) ?? "", series: Object.values(strengthNames),
      points: [...points.values()] });
    for (const line of lines) summary.push(...reasons(`${title}, ${strengthNames[line]} left blank`, series.measures[line].excluded));
  }
  const inside = new Set(data.exercises.flatMap(item => item.series.flatMap(series => series.sessions.map(session => session.workout_id))));
  return { period: data.period, charts, tables, summary, coverage: [
    `${plural(inside.size, "session")} with a comparable load.`,
    ...data.exercises.flatMap(item => reasons("Without a comparable load", item.excluded)),
    ...(data.period.sessions_outside_block?.count ? [`${plural(data.period.sessions_outside_block.count, "session")} on these dates outside the block.`] : []),
    ...(data.approximate_dates_near_endpoints.length ? [`${plural(data.approximate_dates_near_endpoints.length, "approximate date")} near the start or end.`] : []),
    ...reasons("Left out by filters", data.excluded_by_filters), ...withheld(data.withheld_imports)] };
}

export function annualView(data: Annual): View {
  const tables = data.lifts.flatMap(lift => lift.exercises.map(item => ({
    title: `${lift.slot[0].toUpperCase() + lift.slot.slice(1)} · ${item.exercise.name}${lift.status === "switched" ?
      ` · ${item.competition_from} to ${item.competition_through}` : ""}`,
    exercise: item.exercise.id,
    columns: ["Opening 28 days", "Closing 28 days", "Change", "Peak", "Latest"],
    rows: lines.map(line => {
      const found = item.series[line];
      const windowed = (window: Window) => {
        const cell = bestCell(window.best, data, line, "No result in this window");
        return window.best || !window.nearest ? cell : { ...bestCell(window.nearest, data, line), missing: "No result in this window. Nearest:" };
      };
      return { name: strengthNames[line], cells: [windowed(found.opening), windowed(found.closing),
        { value: found.change ? signed(found.change.difference) : "Unavailable", sources: [], equipment: "", dates: found.change ?
          found.change.percent ? `${signed(found.change.percent)}%` : "" : `No ${found.unavailable.join(" or ")} result` },
        bestCell(found.peak, data, line), bestCell(found.latest, data, line)] };
    }),
  })));
  const summary = data.lifts.flatMap(lift => {
    const name = lift.slot[0].toUpperCase() + lift.slot.slice(1);
    return [...(lift.status === "pending" ? [`${name}: choose a competition exercise in Profile.`] : []),
      ...(lift.status === "switched" ? [`${name}: the competition exercise changed, so each is shown separately.`] : []),
      ...(lift.filters_not_applicable.length ? [`${name}: ${lift.filters_not_applicable.map(readable).join(", ")} filter not applied.`] : []),
      ...lift.exercises.flatMap(item => [...(Object.keys(item.equipment_differences).length ?
        [`${name}: opening and closing singles differ in ${Object.keys(item.equipment_differences).map(readable).join(", ")}.`] : []),
      ...reasons(`${name}, left out by filters`, item.excluded_by_filters)])];
  });
  return { charts: [], tables, summary, coverage: [`${plural(data.coverage.saved_sessions, "saved session")}${data.coverage.first_saved ?
    ` from ${data.coverage.first_saved} to ${data.coverage.last_saved}` : ""}.`, ...withheld(data.withheld_imports)],
    period: { first: data.first, last: data.last, first_basis: "selected", through_today: data.last === data.today, scope: "calendar", named: [] } };
}

export function siteName(item: Body["circumference"][number]) {
  return [item.site, item.side === "both" ? "both sides, shared" : item.side ? `${item.side} side` : "side not recorded",
    item.flexed === null ? "flexed or relaxed not recorded" : item.flexed ? "flexed" : "relaxed"].join(", ");
}

export function bodyView(kind: Exclude<SourceKind, "workouts">, measure: string, site: string, data: Body): View {
  const reading = (item: Reading, on = item.on): Point => ({ key: item.id, series: 0, on, value: amount(item), shown: show(item),
    hollow: item.approximate || item.defaulted_day,
    note: [item.approximate && "Approximate", item.defaulted_day && "Monthly reading, first day assumed", item.recorded_at?.slice(0, 5)]
      .filter(Boolean).join(", ") || undefined,
    contributors: [{ link: { kind, id: item.id }, label: `${item.on}${item.recorded_at ? " " + item.recorded_at.slice(0, 5) : ""} · ${show(item)}`,
      details: [`Entered as ${item.entered.value} ${item.entered.unit}`, ...(item.notes ? [item.notes] : [])] }] });
  const changed = (name: string, change: Difference) => change ? [`${name}: ${signed(change.difference)} from the first to the last date`] : [];
  const charts: ChartData[] = [];
  const summary: string[] = [];
  const coverage: string[] = [];
  if (kind === "bodyweight") {
    const { readings, change } = data.bodyweight;
    charts.push({ key: kind, title: "Bodyweight", unit: readings[0]?.display.unit ?? "", series: ["Bodyweight"], points: merge(readings.map(item => reading(item))) });
    coverage.push(`${plural(readings.length, "weigh-in")} on ${plural(new Set(readings.map(item => item.on)).size, "date")}.`, ...withheld(data.withheld_imports.bodyweight));
    summary.push(...changed("Bodyweight", change));
  } else if (kind === "measurements") {
    for (const item of data.circumference.filter(item => !site || item.site.toLowerCase() === site.toLowerCase())) {
      charts.push({ key: siteName(item), title: siteName(item), unit: item.readings[0].display.unit, series: [item.site], points: merge(item.readings.map(row => reading(row))) });
      summary.push(...changed(siteName(item), item.change));
    }
    coverage.push(`${plural(charts.reduce((total, chart) => total + chart.points.reduce((sum, point) => sum + point.contributors.length, 0), 0), "measurement")}.`,
      ...withheld(data.withheld_imports.circumference));
  } else {
    const name = measures.nutrition[measure as Nutrient];
    const known = data.nutrition.records.filter(item => item.values[measure as Nutrient]);
    charts.push({ key: measure, title: name, unit: measure === "kcal" ? "kcal per date" : "g per date", series: [name], bar: true, points: known.map(item => {
      const value = item.values[measure as Nutrient]!;
      const estimated = measure === "kcal" && item.estimated;
      return { key: item.id, series: 0, on: item.on, value: amount(value), shown: show(value), note: estimated ? "Estimated from macros" : undefined,
        contributors: [{ link: { kind, id: item.id }, label: `${item.on} · ${show(value)}${estimated ? " · Estimated" : ""}`, details: item.notes ? [item.notes] : [] }] };
    }) });
    const { average } = data.nutrition.metrics[measure as Nutrient];
    if (average) summary.push(`${show(average)} average over ${plural(known.length, "recorded date")}`);
    coverage.push(`${plural(known.length, "date")} with ${name.toLowerCase()} recorded, of ${plural(data.nutrition.elapsed_days, "day")} shown.`,
      ...(known.length < data.nutrition.dates ? [`${plural(data.nutrition.dates - known.length, "daily summary", "daily summaries")} without ${name.toLowerCase()}. Left blank rather than shown as zero.`] : []),
      ...withheld(data.withheld_imports.nutrition));
  }
  return { period: data.period, charts: charts.filter(item => item.points.length), tables: [], coverage, summary };
}

/** Equal readings on one date share a mark, so neither hides the other. */
function merge(points: Point[]) {
  const result: Point[] = [];
  for (const point of points) {
    const same = result.find(item => item.on === point.on && item.shown === point.shown);
    if (same) same.contributors.push(...point.contributors);
    else result.push(point);
  }
  return result;
}
