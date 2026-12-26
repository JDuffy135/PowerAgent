import { useEffect, useRef, useState } from "react";
import { accountRequest } from "../account-api";
import type { Write } from "./memories";
import type { SourceKind } from "../records/source-editor";
import type { Options } from "../trends/trend-data";

export type Target = { kind: SourceKind | "blocks" | "phases" | "conversations" | "memories"; conversation_id?: string; id: string; activity_id?: string; set_id?: string; revision?: number };
type Match = {
  conversation_id?: string; status?: string; interpretation?: { kind: string; statement: string };
  source: Target; date: string; approximate_date: boolean; end_date?: string;
  wording: "related" | "denied" | "mixed" | "mentioned"; excerpt: string; shortened: boolean;
  exercise?: { name: string; grip?: string; machine?: string }; location: { note_id?: string; field: string; set_id?: string; activity_id?: string };
  session?: { description: string; unresolved_import: boolean }; matched_by: string[];
};
type Results = {
  results: Match[]; total: number; more: boolean; offset: number;
  coverage: { notes_searched: number; meaning: { status: string; compared: number; notes: number } };
};
const cue = { related: "Related · possible interpretation only", denied: "Denied · possible negation, check wording",
  mixed: "Mixed wording", mentioned: "Mentioned" };
const initial = { query: "", first: "", last: "", exercise_id: "", block_id: "", phase_id: "", kind: "" };

export function Search({ username, visible, open, save, revision }: {
  username: string; visible: boolean; save: Write; revision: number; open: (source: Target) => void;
}) {
  const [sources, setSources] = useState(["training_notes", "conversations", "memories"]);
  const [fields, setFields] = useState(initial);
  const [options, setOptions] = useState<Options>();
  const [results, setResults] = useState<Results>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => {
    setResults(undefined);
    setBusy(false);
    return () => pending.current?.abort();
  }, [revision]);
  useEffect(() => {
    if (!visible) return;
    const controller = new AbortController();
    accountRequest<Options>(username, "analytics/options", controller.signal).then(setOptions)
      .catch(() => { if (!controller.signal.aborted) setError("Could not load search filters. You can still search by words and dates."); });
    return () => controller.abort();
  }, [visible, username]);

  async function search(offset = 0) {
    pending.current?.abort();
    const controller = pending.current = new AbortController();
    setBusy(true);
    setError("");
    setResults(undefined);
    const { exercise_id, kind, ...rest } = fields;
    try {
      const response = await accountRequest<Results>(username, "search", controller.signal, {
        ...Object.fromEntries(Object.entries(rest).filter(([, v]) => v)), offset,
        exercise_id: exercise_id ? [exercise_id] : [], kinds: kind ? [kind] : [], sources,
      }, 30000);
      if (!controller.signal.aborted) setResults(response);
    } catch {
      if (!controller.signal.aborted) setError("Search failed. Check the dates and try again.");
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  function bind(name: keyof typeof fields) {
    return { value: fields[name], onChange: (event: { target: { value: string } }) => {
      setFields({ ...fields, [name]: event.target.value });
      setResults(undefined);
    } };
  }
  const meaning = results?.coverage.meaning;
  return <section hidden={!visible} aria-label="Search saved history">
    <form onSubmit={event => { event.preventDefault(); void search(); }}>
      <fieldset disabled={busy}>
        <label>Search for<input type="search" required maxLength={500} placeholder="Words or meaning" {...bind("query")} /></label>
        <p>Use quotation marks for exact wording. Narrow by date or exercise to find less direct matches.</p>
        <div className="choices">
          {Object.entries({training_notes:"Training notes", conversations:"Conversations", memories:"Saved memories"}).map(([k,label]) =>
            <label className="profile-check" key={k}><input type="checkbox" checked={sources.includes(k)} onChange={e => {
              setSources(e.target.checked ? [...sources,k] : sources.filter(x => x!==k));
              setFields({...fields,kind:"", block_id:"", phase_id:""}); setResults(undefined);
            }}/>{label}</label>)}
        </div>
        <div className="filters">
          <label>From<input type="date" {...bind("first")} /></label>
          <label>Through<input type="date" {...bind("last")} /></label>
          <label>Exercise<select {...bind("exercise_id")}><option value="">All exercises</option>
            {options?.exercises.map(e => <option key={e.id} value={e.id}>{[e.name, e.machine, e.grip, e.distinguishing_label].filter(Boolean).join(" · ")}</option>)}
          </select></label>
          {sources.includes("training_notes") && <label>Training source<select {...bind("kind")}><option value="">All selected sources</option>
            {["workouts", "nutrition", "bodyweight", "measurements", "blocks", "phases"].map(k => <option key={k}>{k}</option>)}
          </select></label>}
          {sources.includes("training_notes") && (["blocks", "phases"] as const).map(kind => options?.[kind].length ? <label key={kind}>
            {kind === "blocks" ? "Block" : "Phase"}<select {...bind(kind === "blocks" ? "block_id" : "phase_id")}>
              <option value="">All {kind}</option>{options[kind].map(p => <option key={p.id} value={p.id}>{p.name} · {p.starts_on}</option>)}
            </select></label> : null)}
        </div>
        <button disabled={!sources.length}>{busy ? "Searching…" : "Find matches"}</button>
      </fieldset>
    </form>
    {error && <p role="alert">{error}</p>}
    {results && meaning && <>
      <p role="status">{results.coverage.notes_searched} passages searched · Meaning search {meaning.status} ({meaning.compared}/{meaning.notes} compared).</p>
      {meaning.status !== "complete" && <p>Keyword results are available. Some meaning matches may be missing. Search again to retry.</p>}
      {results.total === 0 ? <p>{meaning.status === "complete" ? "No matching passages." : "No matches in the available results."}</p> :
        <p>{results.offset + 1}–{results.offset + results.results.length} of {results.total} ranked passages. Check the excerpt before interpreting a match.</p>}
      {results.results.map((match, index) => <article key={index}>
        <small>{cue[match.wording]} · {match.matched_by.join(", ").replaceAll("_", " ")}</small>
        <p>{[match.source.kind,match.status?.replace("_"," "),match.conversation_id && "Conversation " + match.conversation_id.slice(0,8), match.exercise?.name, match.exercise?.machine, match.exercise?.grip, match.session?.description, match.location.field].filter(Boolean).join(" · ")}</p>
        <blockquote>{match.excerpt}{match.shortened && " …"}</blockquote>
        {match.interpretation && <p>{match.interpretation.kind === "correction" ? "User-corrected" : "Saved meaning"} · {match.interpretation.statement}</p>}
        <small>{match.source.kind === "conversations" || match.source.kind === "memories" ? "Discussion date" : "Training date"}</small>
        {match.location.note_id && !["conversations","memories"].includes(match.source.kind) &&
          <details><summary>Clarify this occurrence</summary>
            <form onSubmit={e => {
              e.preventDefault();
              void save({action:"correct",note_id:match.location.note_id,field:match.location.field,revision:match.source.revision,
                ...Object.fromEntries(new FormData(e.currentTarget))}).catch(() => {});
            }}>
              <label>Exact wording<input name="wording" required maxLength={500}/></label>
              <label>Meaning here<input name="statement" required/></label>
              <label>Context<input name="context" maxLength={500}/></label>
              <button>Save for this occurrence</button>
            </form>
          </details>}
        {match.session?.unresolved_import && <p>Some details await import review.</p>}
        <button onClick={() => open({ ...match.source, conversation_id: match.conversation_id, activity_id: match.location.activity_id, set_id: match.location.set_id })}>Open {match.approximate_date && "≈"}{match.date}{match.end_date && " to " + match.end_date}</button>
      </article>)}
      <div className="choices">
        {results.offset > 0 && <button onClick={() => search(Math.max(0, results.offset - 20))}>Previous results</button>}
        {results.more && <button onClick={() => search(results.offset + 20)}>Next results</button>}
      </div>
    </>}
  </section>;
}
