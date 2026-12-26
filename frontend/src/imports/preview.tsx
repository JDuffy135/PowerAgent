import { useEffect, useRef, useState, type FormEvent } from "react";

import { ImportReview, type IndexEntry, type Review, type Decision } from "./review";
import { accountRequest } from "../account-api";

type Kind = "workouts" | "nutrition" | "bodyweight" | "measurements";
type Quantity = { value: string; unit: string | null; approximate?: boolean; side?: string };
type Load = Partial<Quantity> & { kind: string; label?: string; meaning?: string; original?: string; basis?: string };
type Result = { position: number; round?: number; load: Load; duration?: Quantity; full_reps?: number;
  original_result?: string; outcome?: string; pending_result?: boolean; rpe?: string };
type Activity = { id: string; label: string; kind: string; group?: string; group_kind?: string;
  duration?: Quantity; distance?: Quantity; notes?: string; skipped?: boolean; sets: Result[] };
export type RecordPreview = { id: string; logged_on: string | null; original_date?: string; date_precision?: string; year_inferred?: boolean; year_from_import?: boolean;
  label: string; sources: string[]; notes?: string | string[]; activities?: Activity[]; week?: number;
  days?: number[]; unassigned?: boolean; block_label?: string; weight?: Quantity; time?: string;
  readings?: Quantity[]; condition?: string; supplied_kcal?: string; estimated_kcal?: string;
  protein_g?: string; carbohydrate_g?: string; fat_g?: string };
type Passage = { id: string; line: number; column: number; excerpt: string; disposition: string;
  reason?: string; adjacent?: string[] };
export type PreviewQuestion = { id: string; key?: string; code: string; message: string; sources?: string[]; record?: string;
  target?: { round?: number; result?: string; records?: string[] }; proposed?: { value?: string; load?: string;
  unit?: string; rpe?: string; reported_reps?: string; outcome?: string; full_reps?: number } };
export type Preview = { records: RecordPreview[]; questions: PreviewQuestion[]; passages: Passage[];
  fallback?: { unit: string; basis: string }; import_year?: number | null; coverage: { lines: number; passages: number;
    counts: Record<string, number> } };
type Suggestion = { label: string; source: string; quote: string };
type Draft = { review?: Review; decisions?: Decision[]; file?: File; unit?: string; year?: string; busy?: boolean; error?: string; preview?: Preview;
  payload?: { kind: Kind; text: string; weight_unit: string | null; import_year: number | null } };
type SuggestionState = { busy?: boolean; result?: Suggestion | null; error?: string };

const dispositions = {
  parsed: "Successfully parsed", review: "Requires review", previously_imported: "Previously imported",
  omitted: "Intentionally omitted", unrecognized: "Unrecognized", outside: "Outside selected upload type",
};
const selectCount = 40;
const maxBytes = 2 * 1024 * 1024;

function formatQuantity(quantity?: Partial<Quantity>) {
  if (!quantity?.value) return "Unknown";
  return `${quantity.approximate ? "≈" : ""}${quantity.value}${quantity.unit ? " " + quantity.unit : " · unit pending"}`;
}

function LoadLabel({ load }: { load: Load }) {
  if (load.kind === "weight") return <>{formatQuantity(load)}{load.meaning && load.meaning !== "total" ?
    " " + load.meaning.replaceAll("_", " ") : ""}{load.basis && " · " + load.basis}</>;
  return <>{load.label ?? ({ bodyweight: "Bodyweight", fixed: "Fixed resistance", unknown: "Load unknown",
    pending: "Load pending review", unresolved: "Unclear load" } as Record<string, string>)[load.kind] ?? "Load unknown"}</>;
}

export function RecordDetails({ record }: { record: RecordPreview }) {
  return <>
    <p>Source {record.sources.map(id => id.split(".")[0]).join(", ")}
      {record.original_date && ` · ${record.original_date}`}
      {record.date_precision === "month" && " · first day defaulted"}
      {record.date_precision === "approximate" && " · approximate date"}
      {record.year_inferred && " · year taken from nearby dates"}
      {record.year_from_import && " · import year"}</p>
    {record.unassigned && <p>Unassigned</p>}
    {record.block_label && <p>{record.block_label}{record.week && ` · Week ${record.week}`}
      {Boolean(record.days?.length) && ` · Days ${record.days!.join(", ")}`}</p>}
    {record.weight && <p>{formatQuantity(record.weight)}{record.time && ` · ${record.time}`}</p>}
    {record.readings && <ul>{record.readings.map((reading, index) => <li key={index}>
      {formatQuantity(reading)}{reading.side && ` · ${reading.side}`}{record.condition && ` · ${record.condition}`}
    </li>)}</ul>}
    {record.label === "Nutrition" && <p>{record.supplied_kcal != null && `${record.supplied_kcal} kcal · reported. `}
      {record.estimated_kcal != null && `${record.estimated_kcal} kcal · estimated. `}
      {record.protein_g != null && `${record.protein_g} g protein. `}
      {record.carbohydrate_g != null && `${record.carbohydrate_g} g carbohydrates. `}
      {record.fat_g != null && `${record.fat_g} g fat.`}</p>}
    {record.notes && <p>{Array.isArray(record.notes) ? record.notes.join("\n") : record.notes}</p>}
    {record.activities?.map(activity => <div key={activity.id}>
      <h4>{activity.label}{activity.group_kind && ` · ${activity.group_kind}`}</h4>
      {activity.skipped && <p>Skipped</p>}
      {activity.kind === "cardio" && <p>Time {formatQuantity(activity.duration)} · Distance {formatQuantity(activity.distance)}</p>}
      {activity.notes && <p>{activity.notes}</p>}
      {activity.sets.length > 0 && <ol>{activity.sets.map(set => <li key={set.position}>
        {set.round && `Round ${set.round} · `}<LoadLabel load={set.load} />
        {set.pending_result ? " · Result pending review" : set.duration ? ` · ${formatQuantity(set.duration)}` :
          set.original_result ? ` · ${set.original_result} reported` : " · Reps unknown"}
        {set.outcome && !set.pending_result && ` · ${set.outcome}`}
        {set.rpe && ` · RPE ${set.rpe}`}
      </li>)}</ol>}
    </div>)}
  </>;
}

function PageControls({ page, total, label, update }: {
  page: number; total: number; label: string; update: (page: number) => void;
}) {
  if (total <= selectCount) return null;
  return <div className="choices" aria-label={label} role="group">
    <button type="button" disabled={!page} onClick={() => update(page - 1)}>Previous</button>
    <span>{page * selectCount + 1}–{Math.min((page + 1) * selectCount, total)} of {total}</span>
    <button type="button" disabled={(page + 1) * selectCount >= total} onClick={() => update(page + 1)}>Next</button>
  </div>;
}

function PreviewReport({ preview, kindLabel, suggest, suggestions }: { preview: Preview; kindLabel: string;
  suggest?: (target: string) => void; suggestions: Record<string, SuggestionState> }) {
  const [recordPage, setRecordPage] = useState(0);
  const [questionPage, setQuestionPage] = useState(0);
  const [passagePage, setPassagePage] = useState(0);
  const [filter, setFilter] = useState("unrecognized");
  const passages = preview.passages.filter(passage => filter === "all" || passage.disposition === filter);
  const sources = new Map(preview.passages.map(passage => [passage.id, passage]));
  const lineLabel = (id: string) => {
    const passage = sources.get(id);
    return passage ? `Line ${passage.line}${passage.column > 1 ? `, column ${passage.column}` : ""}` : id;
  };
  function interpretation(id: string) {
    if (!suggest) return null;
    const state = suggestions[id];
    return <>
      <button type="button" disabled={state?.busy} onClick={() => suggest(id)}>
        {state?.busy ? "Asking operator…" : "Ask operator for a suggestion"}
      </button>
      {state?.error && <p role="alert">{state.error}</p>}
      {state?.result === null && <p role="status">No supported suggestion.</p>}
      {state?.result && <p role="status">{state.result.label} · {lineLabel(state.result.source)} · {state.result.quote}</p>}
    </>;
  }
  return <section className="surface import-report" aria-label={`${kindLabel} preview`}>
    <h3>{kindLabel} preview</h3>
    <p role="status">{preview.records.length || "No"} staged {preview.records.length === 1 ? "record" : "records"} ·
      {" "}{preview.questions.length} {preview.questions.length === 1 ? "question" : "questions"}. History is unchanged.</p>
    {preview.records.length === 0 && !preview.questions.length && !preview.coverage.counts.unrecognized &&
      <p>No matching {kindLabel.toLowerCase()} entries. Try another upload type.</p>}
    {preview.fallback && <p>Weight fallback · {preview.fallback.unit} ({preview.fallback.basis})</p>}
    {preview.import_year && <p>Import year · {preview.import_year}</p>}
    <details open><summary>Coverage report · {preview.coverage.passages} passages on {preview.coverage.lines} nonblank lines</summary>
      <ul>{Object.entries(dispositions).map(([key, label]) => <li key={key}>{label} · {preview.coverage.counts[key]}</li>)}</ul>
      <label>Source passages
        <select value={filter} onChange={e => { setFilter(e.target.value); setPassagePage(0); }}>
          <option value="all">All relevant passages</option>
          {Object.entries(dispositions).filter(([key]) => key !== "outside").map(([key, label]) =>
            <option key={key} value={key}>{label}</option>)}
        </select>
      </label>
      {passages.length === 0 && <p>No passages in this category.</p>}
      {passages.slice(passagePage * selectCount, (passagePage + 1) * selectCount).map(passage =>
        <details key={passage.id}><summary>{lineLabel(passage.id)} · {dispositions[passage.disposition as keyof typeof dispositions]}</summary>
          <blockquote>{passage.excerpt}</blockquote>
          {passage.reason && <p>{passage.reason}</p>}
          {passage.adjacent?.map(id => <p key={id}>{lineLabel(id)} · {sources.get(id)?.excerpt}</p>)}
          {passage.disposition === "unrecognized" && interpretation(passage.id)}
        </details>)}
      <PageControls page={passagePage} total={passages.length} label="Source passage pages" update={setPassagePage} />
    </details>
    {preview.questions.length > 0 && <details><summary>Questions · {preview.questions.length}</summary>
      {preview.questions.slice(questionPage * selectCount, (questionPage + 1) * selectCount).map(question =>
        <details key={question.id}><summary>{question.message}</summary>
          {question.sources?.map(id => <blockquote key={id}>{lineLabel(id)} · {sources.get(id)?.excerpt}</blockquote>)}
          {question.target?.records && <ul>{question.target.records.map(id => <li key={id}>
            {preview.records.find(record => record.id === id)?.label}
          </li>)}</ul>}
          {question.proposed && <p>Proposed · {[
            question.proposed.value ?? question.proposed.load, question.proposed.unit,
            question.proposed.reported_reps && `× ${question.proposed.reported_reps}`,
            question.proposed.rpe && `RPE ${question.proposed.rpe}`,
            question.proposed.outcome, question.proposed.full_reps != null && `${question.proposed.full_reps} full reps`,
          ].filter(Boolean).join(" ")}</p>}
          {["continuation", "contradictory_result", "substitution"].includes(question.code) && interpretation(question.key ?? question.id)}
        </details>)}
      <PageControls page={questionPage} total={preview.questions.length} label="Question pages" update={setQuestionPage} />
    </details>}
    {preview.records.length > 0 && <details><summary>Staged records · {preview.records.length}</summary>
      {preview.records.slice(recordPage * selectCount, (recordPage + 1) * selectCount).map(record =>
        <details key={record.id}><summary>{record.logged_on ?? "Date pending"} · {record.label}</summary>
          <RecordDetails record={record} />
        </details>)}
      <PageControls page={recordPage} total={preview.records.length} label="Staged record pages" update={setRecordPage} />
    </details>}
  </section>;
}

export function ImportPreview({ username, kind, kindLabel, active, refresh }: {
  username: string; kind: Kind; kindLabel: string; active: boolean; refresh: () => void;
}) {
  const [drafts, setDrafts] = useState<Partial<Record<Kind, Draft>>>({});
  const [suggestions, setSuggestions] = useState<Record<string, SuggestionState>>({});
  const requests = useRef<Partial<Record<Kind, AbortController>>>({});
  const suggestionRequests = useRef(new Map<string, AbortController>());
  useEffect(() => () => {
    Object.values(requests.current).forEach(request => request?.abort());
    suggestionRequests.current.forEach(request => request.abort());
  }, []);
  const current = drafts[kind] ?? {};
  const [index, setIndex] = useState<IndexEntry[]>([]);
  const [indexError, setIndexError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!active || current.review) return;
    const controller = new AbortController();
    accountRequest<IndexEntry[]>(username, "imports", controller.signal).then(result => {
      if (!controller.signal.aborted) { setIndex(result); setIndexError(false); }
    }).catch(() => { if (!controller.signal.aborted) setIndexError(true); });
    return () => controller.abort();
  }, [active, current.review, attempt, username]);
  function close() {
    clear();
    update({ review: undefined, file: undefined, decisions: [] });
    setAttempt(n => n + 1);
  }
  async function open(id: string, recovering = false) {
    clear();
    const controller = new AbortController();
    requests.current[kind] = controller;
    update({ busy: true, file: undefined });
    try {
      const review = await accountRequest<Review>(username, "imports/" + id, controller.signal, undefined, 60000);
      if (!controller.signal.aborted) {
        update({ review, preview: review.receipt ? undefined : review, decisions: [],
          error: recovering ? "Connection interrupted. Showing the latest saved state. Check it before retrying." : undefined });
        if (review.receipt) refresh();
      }
    } catch (error) {
      if (!controller.signal.aborted) update({ error: (error as Error).message });
    } finally {
      if (!controller.signal.aborted) update({ busy: false });
    }
  }
  async function send(action: string, decision?: Decision) {
    const r = current.review;
    if (!r || current.busy) return;
    const controller = new AbortController();
    requests.current[kind] = controller;
    update({ busy: true, error: undefined });
    const decisions = [...(current.decisions ?? []), ...(decision ? [decision] : [])];
    try {
      const review = await accountRequest<Review>(username, "imports/" + r.id, controller.signal,
        { revision: r.revision, token: r.token, action, decisions }, 120000);
      if (controller.signal.aborted) return;
      if (action === "cancel") return close();
      update({ review, preview: review.receipt ? undefined : review,
        payload: review.receipt ? undefined : current.payload, file: undefined,
        decisions: action === "preview" ? decisions : [] });
      if (action === "save" || action === "approve") refresh();
    } catch (error) {
      if (controller.signal.aborted) return;
      if (["save", "approve"].includes(action) && !(error as { status?: number }).status) {
        await open(r.id, true);
      } else update({ error: (error as Error).message });
    } finally {
      if (!controller.signal.aborted) update({ busy: false });
    }
  }
  function update(change: Partial<Draft>) {
    setDrafts(previous => ({ ...previous, [kind]: { ...previous[kind], ...change } }));
  }
  function clear() {
    requests.current[kind]?.abort();
    for (const [key, request] of suggestionRequests.current) {
      if (key.startsWith(kind + "/")) {
        request.abort();
        suggestionRequests.current.delete(key);
      }
    }
    setSuggestions(previous => Object.fromEntries(Object.entries(previous).filter(([key]) => !key.startsWith(kind + "/"))));
    update({ preview: undefined, payload: undefined, busy: false, error: undefined });
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!current.file || current.busy) return;
    clear();
    const controller = new AbortController();
    requests.current[kind] = controller;
    update({ busy: true });
    try {
      const bytes = await current.file.arrayBuffer();
      if (bytes.byteLength !== current.file.size) throw Error("Incomplete coverage. Read the file again before continuing.");
      const raw = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
      if (controller.signal.aborted) return;
      const payload = { kind, text: raw, weight_unit: kind === "workouts" ? current.unit || null : null,
        import_year: current.year ? Number(current.year) : null };
      const preview = await accountRequest<Preview & Review>(username, "imports/preview", controller.signal, { ...payload, stage: true }, 60000);
      if (!controller.signal.aborted) update({ preview, payload, review: preview.id ? preview : undefined, decisions: [] });
    } catch (error) {
      if (!controller.signal.aborted) update({ error: error instanceof TypeError ?
        "Unable to read this file as UTF-8 text or reach PowerAgent." : (error as Error).message });
    } finally {
      if (!controller.signal.aborted) update({ busy: false });
    }
  }

  async function suggest(id: string) {
    if (!current.payload) return;
    const key = kind + "/" + id;
    const controller = new AbortController();
    suggestionRequests.current.set(key, controller);
    const save = (state: SuggestionState) => {
      if (!controller.signal.aborted) setSuggestions(previous => ({ ...previous, [key]: state }));
    };
    save({ busy: true });
    try {
      const { suggestion } = await accountRequest<{ suggestion: Suggestion | null }>(username, "imports/preview",
        controller.signal, { ...current.payload, suggest: id }, 195000);
      save({ result: suggestion });
    } catch (error) {
      save({ error: (error as Error).message });
    } finally {
      if (suggestionRequests.current.get(key) === controller) suggestionRequests.current.delete(key);
    }
  }

  return <div hidden={!active} className="import-preview">
    {!current.review && <>
      {indexError && <button onClick={() => setAttempt(n => n + 1)}>Retry loading imports</button>}
      {["Resume import", "Unresolved items", "Saved imports"].map((label, i) => {
        const entries = index.filter(r => r.kind === kind && (i === 0 ? !r.saved : i === 1 ? r.unresolved : r.saved && !r.unresolved));
        return entries.length > 0 && <details key={label} open={i !== 2}>
          <summary>{label} · {entries.length}</summary>
          {entries.map(r => <button key={r.id} disabled={current.busy} onClick={() => open(r.id)}>
            {kindLabel} · {new Date(r.started).toLocaleString()} · {r.id.slice(0, 6)}
          </button>)}
        </details>;
      })}
    <form onSubmit={submit}>
      <p>Only {kindLabel.toLowerCase()} will be imported. You can use this file again on another tab.</p>
      <label>Text file
        <input key={kind} type="file" accept=".txt,.log,text/plain" disabled={current.busy}
          onChange={e => {
            clear();
            const file = e.target.files?.[0];
            update({ file: file && file.size <= maxBytes ? file : undefined,
              error: file && file.size > maxBytes ? "Choose a text file no larger than 2 MiB." : undefined });
          }} />
      </label>
      {current.file && <p>{current.file.name}</p>}
      {kind === "workouts" && <label>Weight unit for unmarked entries
        <select value={current.unit ?? ""} disabled={current.busy} onChange={e => {
          clear(); update({ unit: e.target.value });
        }}>
          <option value="">Account import preference</option><option value="lb">Pounds (lb)</option>
          <option value="kg">Kilograms (kg)</option>
        </select>
      </label>}
      <label>Import year (optional)
        <input type="number" min={1900} max={new Date().getFullYear()} step={1} value={current.year ?? ""} disabled={current.busy}
          aria-describedby={`import-year-${kind}`} onChange={e => { clear(); update({ year: e.target.value }); }} />
      </label>
      <p id={`import-year-${kind}`}>Used for every date in this file written without a year. Leave blank to work it out from nearby dates or ask.</p>
      <button disabled={current.busy || !current.file}>{current.busy ? "Reading file…" : "Preview text file"}</button>
      {current.preview && <button type="button" onClick={() => { clear(); update({ file: undefined }); }}>Discard preview</button>}
    </form></>}
    {current.error && <p role="alert">{current.error} {current.review &&
      <button disabled={current.busy} onClick={() => open(current.review!.id)}>Resume latest review</button>}</p>}
    {current.review && <fieldset disabled={current.busy} aria-busy={current.busy}>
      <ImportReview review={current.review} close={close} open={open} send={send}
        edited={Boolean(current.decisions?.some(d => d.action !== "position"))} />
    </fieldset>}
    {current.preview && <PreviewReport key={kind} preview={current.preview} kindLabel={kindLabel}
      suggest={current.payload ? suggest : undefined} suggestions={Object.fromEntries(Object.entries(suggestions).filter(([key]) =>
        key.startsWith(kind + "/")).map(([key, value]) => [key.split("/")[1], value]))} />}
  </div>;
}
