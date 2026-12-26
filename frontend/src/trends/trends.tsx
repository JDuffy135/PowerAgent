import { useEffect, useRef, useState, type ReactNode } from "react";
import { accountRequest } from "../account-api";
import { Chart, domain, GAP_DAYS, longDate, pointLabel } from "./chart";
import type { SourceKind, SourceLink } from "../records/source-editor";
import {
  annualView, bodyView, conventions, measures, show, signed, strengthView, trainingView, type Annual, type Body, type Comparison,
  type Contributor, type NamedPeriod, type Options, type Period, type RecordTable, type Strength, type Training, type View,
} from "./trend-data";

const kinds: Record<SourceKind, string> = {
  workouts: "Workouts", nutrition: "Nutrition", bodyweight: "Bodyweight", measurements: "Limb Measurements",
};
const ranges = ["All dates", "Last 28 days", "Last 12 months", "Custom dates"];
const purposes: Record<string, string> = {
  top: "Top sets", backdown: "Back-down sets", working: "Working sets", warmup: "Warm-ups", unlabeled: "Unlabeled sets",
};
const equipment = { straps: "Straps", belt: "Belt", elbow_wraps: "Elbow wraps" };
type Gear = keyof typeof equipment;
const gear = Object.keys(equipment) as Gear[];
const cleared = { block: "", phase: "", exercise: "", site: "", purpose: "", rpe: "", straps: "", belt: "", elbow_wraps: "" };
type Filters = typeof cleared;
type Choice = { period: string; first: string; last: string };
/** What the lifter asked about. Chat keeps it on the draft until they remove it. */
export type Reference = { label: string; details: string[]; source?: SourceLink; query?: string; kind?: SourceKind; site?: string; measure?: string };
export type Dates = { range: string; first: string; last: string };
export type Browser = {
  kind: SourceKind; dates: Dates; listed: boolean; interval?: { first: string; last: string }; context?: string;
  back: string; changed: (link: SourceLink) => void;
};

const shift = (date: string, days: number) => new Date(Date.parse(date + "T00:00:00Z") + days * 86400000).toISOString().slice(0, 10);

function yearBefore(date: string) {
  const [year, ...rest] = date.split("-");
  const same = rest.join("-");
  return shift(`${Number(year) - 1}-${same === "02-29" ? "02-28" : same}`, 1);
}

function interval({ range, first, last }: Dates, today: string) {
  if (range === "Last 28 days") return { first: shift(today, -27), last: today };
  if (range === "Last 12 months") return { first: yearBefore(today), last: today };
  return range === "Custom dates" ? { first, last } : { first: "", last: "" };
}

const periodDates = (item: NamedPeriod) => `${item.starts_on} to ${item.ends_on ?? "today, ongoing"}`;

function PeriodOptions({ options, prefix = false }: { options: Options; prefix?: boolean }) {
  return <>{(["blocks", "phases"] as const).map(kind => options[kind].length > 0 && <optgroup key={kind} label={kind === "blocks" ? "Blocks" : "Phases"}>
    {options[kind].map(item => <option key={item.id} value={(prefix ? kind.slice(0, -1) + ":" : "") + item.id}>{item.name} · {periodDates(item)}</option>)}
  </optgroup>)}</>;
}

function Records({ table, id, choose }: { table: RecordTable; id: string; choose: (id: string) => void }) {
  return <div className="record-scroll"><table className="record-table">
    <caption>{table.title}</caption>
    <thead><tr><th scope="col">Record</th>{table.columns.map(column => <th scope="col" key={column}>{column}</th>)}</tr></thead>
    <tbody>{table.rows.map((row, line) => <tr key={row.name}><th scope="row">{row.name}</th>
      {row.cells.map((cell, index) => <td key={index}>
        {cell.missing && <span>{cell.missing}</span>}
        {cell.sources.length ? <button type="button" aria-label={`${row.name}, ${table.columns[index]}: ${cell.missing ? cell.missing + " " : ""}${cell.value}, ${cell.dates}. Show sources`}
          onClick={() => choose(`${id}/${line}/${index}`)}>{cell.value}</button> : <span>{cell.value}</span>}
        {cell.dates && <span>{cell.dates}</span>}{cell.equipment && <span>{cell.equipment}</span>}
      </td>)}</tr>)}</tbody>
  </table></div>;
}

function Detail({ title, items, open, ask, close }: {
  title: string; items: Contributor[]; open: (item: Contributor) => void; ask: (item: Contributor) => void; close: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, [title]);
  return <section className="point-detail" aria-label="Selected point" onKeyDown={event => {
    if (event.key !== "Escape") return;
    event.stopPropagation();
    close();
  }}>
    <h3 ref={heading} tabIndex={-1}>{title}</h3>
    <p>{items.length === 1 ? "1 source record" : `${items.length} source records`}</p>
    <ul className="period-records">{items.map((item, index) => <li key={index}>
      <strong>{item.label}</strong>
      {item.details.map((detail, line) => <span key={line}>{detail}</span>)}
      <div className="choices">
        <button type="button" aria-label={`Open record · ${item.label}`} onClick={() => open(item)}>Open record</button>
        <button type="button" aria-label={`Ask about this · ${item.label}`} onClick={() => ask(item)}>Ask about this</button>
      </div>
    </li>)}</ul>
    <button type="button" onClick={close}>Close details</button>
  </section>;
}

function SourceList({ view, open }: { view: View; open: (item: Contributor) => void }) {
  const [limit, setLimit] = useState(50);
  const rows = view.charts.flatMap(chart => chart.points.flatMap(point => point.contributors.map(item => ({
    item, on: point.on, value: [view.charts.length > 1 && chart.title, chart.series.length > 1 && chart.series[point.series], point.shown, point.note]
      .filter(Boolean).join(" · ") })))).sort((a, b) => b.on.localeCompare(a.on));
  if (!rows.length) return null;
  return <details className="source-list">
    <summary>Source records for this chart · {rows.length}</summary>
    <ul className="period-records">{rows.slice(0, limit).map((row, index) => <li key={index}>
      <button type="button" onClick={() => open(row.item)}>{row.item.label}</button>
      <span>Point: {row.value}</span>{row.item.details.map((detail, line) => <span key={line}>{detail}</span>)}
    </li>)}</ul>
    {rows.length > limit && <button type="button" onClick={() => setLimit(limit + 50)}>Show 50 more</button>}
  </details>;
}

const changeNames: Record<string, string> = {
  sessions: "Sessions", training_dates: "Training dates", dates_per_week: "Training dates per week", sets: "Working sets",
  sets_per_week: "Working sets per week", full_reps: "Completed reps", heaviest_load: "Heaviest completed load",
  heaviest_single: "Observed single", heaviest_attempt: "Heaviest attempt", unadjusted_e1rm: "Unadjusted e1RM", adjusted_e1rm: "RPE-adjusted e1RM",
};

function Changes({ data, names, strength }: { data: Comparison; names: string[]; strength: boolean }) {
  return <>{data.changes.map(change => {
    const rows = change.measures.filter(item => Boolean(item.exercise_id) === strength);
    return rows.length > 0 && <div className="record-scroll" key={change.earlier}><table className="record-table">
      <caption>Change between periods</caption>
      <thead><tr><th scope="col">Measure</th><th scope="col">{names[change.earlier]}</th><th scope="col">{names[change.later]}</th><th scope="col">Change</th></tr></thead>
      <tbody>{rows.map(item => {
        const [name, convention] = item.measure.split(":");
        const label = [changeNames[name] ?? "Load volume", (convention || item.convention && item.convention !== "total") &&
          conventions[convention ?? item.convention!], item.side && `${item.side} side`].filter(Boolean).join(", ");
        return <tr key={label}><th scope="row">{label}</th>
          <td>{item.earlier ? show(item.earlier) : "No result"}</td><td>{item.later ? show(item.later) : "No result"}</td>
          <td>{item.change ? <>{signed(item.change.difference)}{item.change.percent && <span>{signed(item.change.percent)}%</span>}</> : "Unavailable"}</td>
        </tr>;
      })}</tbody>
    </table></div>;
  })}</>;
}

function periodText(period: Period) {
  const named = period.named.map(item => `${item.name}, `).join("");
  if (!period.first || !period.last) return `${named}no dates to show yet`;
  return `${named}${longDate(period.first)} to ${longDate(period.last)}${period.through_today ? " (today)" : ""}`;
}

export function Trends({ username, active, records, openUpload, openPeriods, target, setTarget, sourceBrowser, refresh, ask }: {
  username: string; active: boolean; records: SourceKind[]; openUpload: (kind: SourceKind) => void;
  openPeriods: (view: "phases" | "compare") => void; target?: SourceLink; setTarget: (link?: SourceLink) => void;
  sourceBrowser: (browser: Browser) => ReactNode; refresh: () => void; ask: (reference: Reference) => void;
}) {
  const [kind, setKind] = useState<SourceKind>(target?.kind ?? records[0] ?? "workouts");
  const [chosenMeasures, setMeasures] = useState<Record<SourceKind, string>>({
    workouts: "strength", bodyweight: "bodyweight", measurements: "circumference", nutrition: "kcal" });
  const [dates, setDates] = useState<Dates>({ range: "All dates", first: "", last: "" });
  const [filters, setFilters] = useState<Filters>(cleared);
  const [compare, setCompare] = useState<Choice[]>();
  const [options, setOptions] = useState<Options>();
  const [result, setResult] = useState<{ key: string; views: View[]; comparison?: Comparison; sites: string[] }>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [selected, setSelected] = useState<string>();
  const [browse, setBrowse] = useState(false);
  const [opened, setOpened] = useState(Boolean(target));
  const [context, setContext] = useState<{ id: string; label: string }>();
  // A source opens from a detail that itself opened from a point, so each keeps its own way back.
  const initiator = useRef<Element | null>(null);
  const origin = useRef<Element | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  if (target && !opened) setOpened(true);

  const known = records.includes(kind);
  const measure = chosenMeasures[kind];
  const label = (measures[kind] as Record<string, string>)[measure];
  const annual = measure === "annual";
  const comparing = annual ? undefined : compare;
  const set = (change: Partial<Filters>) => setFilters(previous => ({ ...previous, ...change }));
  const lifts = options?.exercises.filter(item => item.sets > 0) ?? [];
  const likely = [...lifts].sort((a, b) => Number(b.type === "competition") - Number(a.type === "competition") || b.sets - a.sets)[0];
  const exercise = kind !== "workouts" || annual ? "" : lifts.some(item => item.id === filters.exercise) ? filters.exercise :
    measure === "strength" ? likely?.id ?? "" : "";
  const range = annual && !["Last 12 months", "Custom dates"].includes(dates.range) ? "Last 12 months" : dates.range;
  const span = options && interval({ ...dates, range }, options.today);

  // One request for the chosen dates, or one for each compared period.
  const shared = new URLSearchParams();
  if (kind === "workouts") {
    for (const field of gear) if (filters[field]) shared.set(field, filters[field]);
    if (!annual) {
      if (exercise) shared.set("exercise_id", exercise);
      if (filters.purpose) shared.set("purpose", filters.purpose);
      if (filters.rpe) shared.set("min_rpe", filters.rpe);
    }
  } else shared.set("kind", kind);
  const endpoint = kind !== "workouts" ? "body" : annual ? "annual" : measure === "strength" ? "strength" : "training";
  function path(period: Record<string, string>) {
    const query = new URLSearchParams(shared);
    for (const [field, value] of Object.entries(period)) if (value) query.set(field, value);
    return `analytics/${endpoint}?${query}`;
  }
  const complete = (choice: Choice) => choice.period === "dates" ? Boolean(choice.first && choice.last) : Boolean(choice.period);
  let paths: string[] = [];
  let changes = "";
  if (span && !(measure === "strength" && !exercise)) {
    if (!comparing) paths = [path({ ...span, ...(annual ? {} : { block_id: filters.block, phase_id: filters.phase }) })];
    else if (comparing.every(complete)) {
      paths = comparing.map(({ period, first, last }) => {
        const [type, id] = period.split(":");
        return path(period === "dates" ? { first, last } : { [type + "_id"]: id });
      });
      if (kind === "workouts") {
        const query = new URLSearchParams(shared);
        for (const choice of comparing) query.append("period", choice.period === "dates" ? `${choice.first}:${choice.last}` : choice.period);
        changes = "analytics/compare?" + query;
      }
    }
  }
  const filtered = Boolean(filters.purpose || filters.rpe || gear.some(field => filters[field]));
  const site = kind === "measurements" ? filters.site : "";
  const key = [measure, site, ...paths].join("|");

  function failed(error: Error & { status?: number }) {
    setError(error.message);
    if (error.status === 401) refresh();
  }

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    accountRequest<Options>(username, "analytics/options", controller.signal).then(next => {
      if (!controller.signal.aborted) { setOptions(next); setError(""); }
    }).catch(error => { if (!controller.signal.aborted) failed(error); });
    return () => controller.abort();
  }, [active, username, attempt]);

  useEffect(() => {
    if (!active || !known || !paths.length) return;
    const controller = new AbortController();
    const load = <T,>(path: string) => accountRequest<T>(username, path, controller.signal, undefined, 30000);
    setBusy(true);
    setError("");
    Promise.all([Promise.all(paths.map(path => load<Training & Strength & Annual & Body>(path))), changes ? load<Comparison>(changes) : undefined])
      .then(([data, comparison]) => {
        if (controller.signal.aborted) return;
        setResult({ key, comparison, sites: kind === "measurements" ? [...new Map(data.flatMap(item => item.circumference.map(row =>
          [row.site.toLowerCase(), row.site]))).values()] : [], views: data.map(item => kind !== "workouts" ? bodyView(kind, measure, site, item) :
            annual ? annualView(item) : measure === "strength" ? strengthView(item, filtered) : trainingView(measure, item)) });
        setBusy(false);
      }).catch(error => {
        if (controller.signal.aborted) return;
        failed(error);
        setBusy(false);
      });
    return () => { controller.abort(); setBusy(false); };
  }, [active, known, key, changes, username, attempt]);

  // Returning from a source puts focus back on the control that opened it.
  const showing = useRef(Boolean(target));
  useEffect(() => {
    if (showing.current && !target && active) {
      const control = initiator.current;
      if (control?.isConnected) (control as HTMLElement).focus();
      else heading.current?.focus();
      initiator.current = null;
    }
    showing.current = Boolean(target);
  }, [target, active]);

  function open(item: Contributor) {
    initiator.current = document.activeElement;
    setContext({ id: item.link.id, label: item.label });
    setTarget(item.link);
  }
  const askEntry = (item: Contributor) => ask({ label: item.label, details: item.details, source: item.link });

  const chosenExercise = lifts.find(item => item.id === exercise);
  const named = (["blocks", "phases"] as const).flatMap((group, index) => {
    const item = options?.[group].find(period => period.id === filters[index ? "phase" : "block"]);
    return item && !comparing && !annual ? [`${index ? "Phase" : "Block"} ${item.name} (${periodDates(item)})`] : [];
  });
  const activeFilters = [...(filters.exercise && exercise ? [chosenExercise!.name] : []), ...named, ...(site ? [site] : []),
    ...(kind !== "workouts" ? [] : [
      ...(annual ? [] : [filters.purpose && purposes[filters.purpose],
        filters.rpe && `RPE ${filters.rpe} or higher${Number(filters.rpe) <= 8 ? ", including sets assumed at RPE 8 or higher" : ", reported only"}`]),
      ...gear.map(field => filters[field] && `${equipment[field]} ${filters[field] === "used" ? "used" : "not used"}`)].filter(Boolean) as string[])];
  const narrowed = activeFilters.length > 0 || dates.range !== "All dates" && !annual;
  function clear() { setFilters(cleared); setDates({ range: "All dates", first: "", last: "" }); }

  const views = result && known && paths.length ? result.views : [];
  const current = result?.key === key;
  const title = [label, measure === "strength" && chosenExercise?.name].filter(Boolean).join(" · ");
  const period = !comparing && current ? views[0]?.period : undefined;

  // Chart points and record cells share one way to look up a selection after a refresh.
  function find(id: string) {
    const [view, type, block, ...rest] = id.split("/");
    if (type === "chart") {
      const chart = views[Number(view)]?.charts.find(item => item.key === decodeURIComponent(block));
      const point = chart?.points.find(item => item.key === rest.join("/"));
      return chart && point && { title: pointLabel(chart, point), items: point.contributors };
    }
    const table = views[Number(view)]?.tables[Number(block)];
    const cell = table?.rows[Number(rest[0])]?.cells[Number(rest[1])];
    return table && cell?.sources.length ? { title: `${table.rows[Number(rest[0])].name}, ${table.columns[Number(rest[1])]}: ${cell.value}`, items: cell.sources } : undefined;
  }
  function choose(id: string) { origin.current = document.activeElement; setSelected(id); }
  function close() {
    const control = origin.current;
    setSelected(undefined);
    if (control?.isConnected) (control as HTMLElement).focus();
  }
  function detail(prefix: string) {
    const found = selected?.startsWith(prefix + "/") ? find(selected) : undefined;
    return found && <Detail {...found} open={open} ask={askEntry} close={close} />;
  }

  function tables(view: View, index: number) {
    const block = (table: RecordTable) => {
      const id = `${index}/table/${view.tables.indexOf(table)}`;
      return <div key={table.title}><Records table={table} id={id} choose={choose} />{detail(id)}
        {table.exercise && <button type="button" onClick={() => {
          setMeasures(previous => ({ ...previous, workouts: "strength" }));
          set({ exercise: table.exercise });
          if (dates.range !== "Custom dates") setDates({ range: "Last 12 months", first: "", last: "" });
          heading.current?.focus();
        }}>View chart · {table.title}</button>}</div>;
    };
    const more = view.tables.filter(table => table.more);
    return <>{view.tables.filter(table => !table.more).map(block)}
      {more.length > 0 && <details><summary>Rep records</summary>{more.map(block)}</details>}</>;
  }

  function charts(view: View, index: number) {
    return view.charts.map(chart => {
      const id = `${index}/chart/${encodeURIComponent(chart.key)}`;
      const matching = views.flatMap(item => item.charts.filter(other => other.key === chart.key && other.points.length));
      return <div key={chart.key}>
        {chart.points.length ? <Chart data={chart} first={view.period.first!} last={view.period.last!} limits={domain(matching)}
          chosen={selected?.startsWith(id + "/") ? selected.slice(id.length + 1) : undefined} choose={point => {
            // One plain record opens directly. An estimate or a shared point explains itself first.
            if (point.contributors.length === 1 && !point.explained) open(point.contributors[0]);
            else choose(`${id}/${point.key}`);
          }} /> : <h3>{chart.title}</h3>}
        {chart.missing && <p>{chart.missing}</p>}
        {!chart.bar && chart.points.length > 1 && <p>Lines join results up to {GAP_DAYS} days apart. Longer gaps stay blank.</p>}
        {detail(id)}
      </div>;
    });
  }

  function notes(view: View) {
    return <>
      {view.summary.length > 0 && <ul className="chart-notes">{view.summary.map(item => <li key={item}>{item}</li>)}</ul>}
      <h3>Coverage</h3>
      <ul className="chart-notes">{view.coverage.map(item => <li key={item}>{item}</li>)}</ul>
      <SourceList key={key} view={view} open={open} />
    </>;
  }

  function askChart() {
    ask({ kind, measure, site: site || undefined, label: `${title} chart`, details: [...views.flatMap(view => [...new Set(view.charts.map(chart => `Units: ${chart.unit}`))]).filter((item, index, all) => all.indexOf(item) === index),
      ...views.map(view => `Dates: ${periodText(view.period)}`), `Filters: ${activeFilters.join(" · ") || "none"}`], query: changes || paths.join(" ") });
  }

  const overlap = views.length === 2 && views.every(view => view.period.first && view.period.last) && (() => {
    const first = views.map(view => view.period.first!).sort()[1];
    const last = views.map(view => view.period.last!).sort()[0];
    return first <= last && `These periods overlap from ${longDate(first)} to ${longDate(last)}. Records on those dates count in both.`;
  })();
  const empty = views.length > 0 && views.every(view => !view.charts.length && (!annual || !view.tables.length));
  const exact = period?.first && period.last ? { first: period.first, last: period.last } : undefined;
  const select = (name: string, field: keyof Filters, blank: string, children: ReactNode) => <label>{name}
    <select value={filters[field]} onChange={event => set({ [field]: event.target.value })}><option value="">{blank}</option>{children}</select></label>;

  return <div className="trends">
    <div hidden={Boolean(target)}>
      <div className="filters">
        <label>Record type
          <select value={kind} onChange={event => { setKind(event.target.value as SourceKind); setSelected(undefined); }}>
            {(Object.keys(kinds) as SourceKind[]).map(item => <option key={item} value={item}>{kinds[item]}</option>)}
          </select>
        </label>
        {Object.keys(measures[kind]).length > 1 && <label>Measure
          <select value={measure} onChange={event => { setMeasures(previous => ({ ...previous, [kind]: event.target.value })); setSelected(undefined); }}>
            {Object.entries(measures[kind]).map(([item, name]) => <option key={item} value={item}>{name}</option>)}
          </select>
        </label>}
        {!comparing && <label>Date range
          <select value={range} onChange={event => setDates(previous => ({ ...previous, range: event.target.value }))}>
            {(annual ? ranges.slice(2) : ranges).map(item => <option key={item}>{item}</option>)}
          </select>
        </label>}
        {!comparing && range === "Custom dates" && <>
          <label>From<input type="date" value={dates.first} onChange={event => setDates(previous => ({ ...previous, first: event.target.value }))} /></label>
          <label>To<input type="date" value={dates.last} onChange={event => setDates(previous => ({ ...previous, last: event.target.value }))} /></label>
        </>}
        {known && options && <>
          {kind === "workouts" && !annual && <label>Exercise
            <select value={exercise} onChange={event => set({ exercise: event.target.value })}>
              {measure !== "strength" && <option value="">All exercises</option>}
              {lifts.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select></label>}
          {kind === "measurements" && select("Body site", "site", "All sites", (result?.sites ?? []).concat(
            filters.site && !result?.sites.includes(filters.site) ? [filters.site] : []).map(item => <option key={item}>{item}</option>))}
          {!comparing && !annual && options.blocks.length > 0 && select("Block", "block", "Any block", <PeriodOptions options={{ ...options, phases: [] }} />)}
          {!comparing && !annual && options.phases.length > 0 && select("Phase", "phase", "Any phase", <PeriodOptions options={{ ...options, blocks: [] }} />)}
        </>}
      </div>
      {known && kind === "workouts" && <details className="more-filters">
        <summary>{annual ? "Equipment" : "Equipment, set purpose and RPE"}</summary>
        <div className="filters">
          {gear.map(field => <label key={field}>{equipment[field]}
            <select value={filters[field]} onChange={event => set({ [field]: event.target.value })}>
              <option value="">Any or not recorded</option><option value="used">Used</option><option value="not_used">Not used</option>
            </select></label>)}
          {!annual && <>
            {select("Set purpose", "purpose", "Any purpose", Object.entries(purposes).map(([value, name]) => <option key={value} value={value}>{name}</option>))}
            {select("RPE", "rpe", "Any RPE", ["6", "7", "8", "8.5", "9", "9.5", "10"].map(value => <option key={value} value={value}>{value} or higher</option>))}
          </>}
        </div>
      </details>}
      <div className="choices">
        {!annual && known && <button aria-pressed={Boolean(comparing)} onClick={() => {
          setSelected(undefined);
          setCompare(compare ? undefined : [{ period: "", first: "", last: "" }, { period: "", first: "", last: "" }]);
        }}>Compare two periods</button>}
        {known && <button type="button" aria-expanded={browse} onClick={() => setBrowse(!browse)}>{browse ? "Hide saved records" : "Browse saved records"}</button>}
        <button onClick={() => openPeriods("phases")}>Manage phases</button>
        <button onClick={() => openPeriods("compare")}>Training period coverage</button>
      </div>
      {comparing && options && <div className="period-compare">{comparing.map((choice, index) => {
        const change = (next: Partial<Choice>) => setCompare(previous => previous?.map((item, position) => position === index ? { ...item, ...next } : item));
        return <fieldset key={index} className="profile-group">
          <legend>{index ? "Second period" : "First period"}</legend>
          <label>Period<select value={choice.period} onChange={event => change({ period: event.target.value })}>
            <option value="">Choose a period</option><PeriodOptions options={options} prefix /><option value="dates">Custom dates</option>
          </select></label>
          {choice.period === "dates" && <div className="profile-row">
            <label>From<input type="date" value={choice.first} onChange={event => change({ first: event.target.value })} /></label>
            <label>To<input type="date" value={choice.last} onChange={event => change({ last: event.target.value })} /></label>
          </div>}
        </fieldset>;
      })}</div>}
    </div>
    {(browse || opened) && sourceBrowser({ kind, dates: { ...dates, range }, listed: browse, interval: exact, back: browse ? "Back to saved records" : "Back to chart",
      context: context && context.id === target?.id ? context.label : undefined,
      changed: link => { if (link.kind !== kind) { setKind(link.kind); setSelected(undefined); } setAttempt(previous => previous + 1); } })}
    <section className="surface trend-results" hidden={Boolean(target)} aria-busy={busy}>
      <h2 ref={heading} tabIndex={-1}>{known ? title : kinds[kind]}{!comparing && ` · ${range}`}</h2>
      {!known ? <><p role="status">No {kinds[kind].toLowerCase()} records yet.</p>
        <button onClick={() => openUpload(kind)}>Go to Upload · {kinds[kind]}</button></> : <>
        {period && <p>{periodText(period)}{period.first_basis === "earliest_record" && period.first ? ", from the first matching record" : ""}</p>}
        <p>Active filters: {activeFilters.join(" · ") || "none"}</p>
        {kind !== "workouts" && filters.block && !comparing && <p>Body records follow the block’s calendar dates. They are not assigned to blocks.</p>}
        <div className="choices">
          {views.length > 0 && current && <button type="button" onClick={askChart}>Ask about this chart</button>}
          {narrowed && <button type="button" onClick={clear}>Clear filters</button>}
        </div>
        {error && <p role="alert">Unable to load this chart. {error} <button onClick={() => setAttempt(attempt + 1)}>Retry chart</button></p>}
        {!error && (busy || !options) && <p role="status">{views.length ? "Updating chart…" : "Loading chart…"}</p>}
        {comparing && options && !comparing.every(complete) && <p>Choose both periods to compare the same measure.</p>}
        {options && measure === "strength" && !exercise && <p role="status">No recorded sets to chart yet.</p>}
        {views.length > 0 && (current || busy) && <div className={current ? undefined : "stale"}>
          {empty && <p role="status">{narrowed || comparing ? "No results match these dates and filters." : "No results for this measure yet."}</p>}
          {views.length === 1 ? <>{tables(views[0], 0)}{charts(views[0], 0)}{notes(views[0])}</> : <>
            {overlap && <p>{overlap}</p>}
            {result?.comparison && <Changes data={result.comparison} strength={measure === "strength"} names={views.map(view => periodText(view.period))} />}
            <div className="period-compare">{views.map((view, index) => <section key={index} aria-label={`${index ? "Second" : "First"} period`}>
              <h3>{periodText(view.period)}</h3>
              {!view.charts.length && <p>No results in this period.</p>}
              {charts(view, index)}{notes(view)}
            </section>)}</div>
          </>}
        </div>}
      </>}
    </section>
  </div>;
}
