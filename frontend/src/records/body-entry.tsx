import { useEffect, useRef, useState, type FormEvent } from "react";
import { accountRequest, AccountRequestError } from "../account-api";
import { DateField } from "../date-field";

export type BodyKind = "bodyweight" | "measurements" | "nutrition";
export const bodyKinds = ["bodyweight", "measurements", "nutrition"] as const;

type Site = { name: string; bilateral: boolean };
type Options = { today: string; display_units: "imperial" | "metric"; sites: Site[] };
type Reading = { value: string; unit: string; condition: string; approximate: boolean };
type Side = "" | "left" | "right" | "both" | "independent";
type Daily = {
  supplied_kcal: string | null; estimated_kcal: string | null;
  protein_g: string | null; carbohydrate_g: string | null; fat_g: string | null; notes: string | null;
};
type Candidate = {
  id: string; weight: string; unit: string; recorded_at: string | null;
  notes: string | null; approximate: boolean;
};
type Plan = {
  token: string; candidates?: Candidate[]; requires_order?: boolean; site?: string;
  incoming?: Daily; existing?: Daily | null; requires_replacement?: boolean;
};
type Result = { ids: string[]; current_weight_id?: string | null };
const nutrients = [
  ["supplied_kcal", "Calories", "kcal"], ["protein_g", "Protein", "g"],
  ["carbohydrate_g", "Carbohydrate", "g"], ["fat_g", "Fat", "g"],
] as const;

function NutritionSummary({ title, daily }: { title: string; daily: Daily }) {
  return <div>
    <h4>{title}</h4>
    <dl>{nutrients.map(([key, label, unit]) => {
      const estimated = key === "supplied_kcal" && daily[key] === null && daily.estimated_kcal !== null;
      const value = estimated ? daily.estimated_kcal : daily[key];
      return <div key={key}><dt>{label}</dt><dd>{value === null ? "Blank" :
        `${value} ${unit}${estimated ? " · Estimated" : ""}`}</dd></div>;
    })}</dl>
    {daily.notes && <p>{daily.notes}</p>}
  </div>;
}

function ReadingFields({ label, reading, onChange, bodyweight = false }: {
  label: string; reading: Reading; onChange: (reading: Reading) => void; bodyweight?: boolean;
}) {
  const units = bodyweight ? ["lb", "kg"] : ["in", "cm"];
  return <div className="profile-row">
    <label>{label}<input type="number" min="0" step="any" required value={reading.value}
      onChange={event => onChange({ ...reading, value: event.target.value })} /></label>
    <label>{label} unit<select value={reading.unit} onChange={event => onChange({ ...reading, unit: event.target.value })}>
      {units.map(unit => <option key={unit}>{unit}</option>)}
    </select></label>
    {!bodyweight && <label>{label} condition<select value={reading.condition}
      onChange={event => onChange({ ...reading, condition: event.target.value })}>
      <option value="">Unspecified</option><option value="flexed">Flexed</option><option value="relaxed">Relaxed</option>
    </select></label>}
    <label className="profile-check"><input type="checkbox" checked={reading.approximate}
      onChange={event => onChange({ ...reading, approximate: event.target.checked })} /> Approximate {label.toLowerCase()}</label>
  </div>;
}

function BodyForm({ kind, username, options, signal, dirty, saved, refresh, reload }: {
  kind: BodyKind; username: string; options: Options; signal: AbortSignal;
  dirty: (value: boolean) => void; saved: () => void; refresh: () => void; reload: () => void;
}) {
  const metric = options.display_units === "metric";
  const blankReading = (): Reading => ({
    value: "", unit: kind === "bodyweight" ? (metric ? "kg" : "lb") : (metric ? "cm" : "in"),
    condition: "", approximate: false,
  });
  const [date, setDate] = useState(options.today);
  const [time, setTime] = useState("");
  const [notes, setNotes] = useState("");
  const [siteChoice, setSiteChoice] = useState("");
  const [custom, setCustom] = useState("");
  const [side, setSide] = useState<Side>("");
  const [first, setFirst] = useState(blankReading);
  const [second, setSecond] = useState(blankReading);
  const [values, setValues] = useState({ supplied_kcal: "", protein_g: "", carbohydrate_g: "", fat_g: "" });
  const [review, setReview] = useState<{ plan: Plan; draft: object; submission: string }>();
  const [result, setResult] = useState<Result>();
  const [latest, setLatest] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const action = useRef<HTMLHeadingElement>(null);
  const site = options.sites[Number(siteChoice)] as Site | undefined;
  const bilateral = siteChoice === "custom" || (siteChoice !== "" && site?.bilateral);
  const measurement = (plan: Plan) => <ul>{(side === "independent" ?
    [["Left", first], ["Right", second]] as const : [[
      side === "both" ? "Both sides, shared" : side === "left" ? "Left" : side === "right" ? "Right" : "", first,
    ]] as const).map(([label, reading]) => <li key={label}>
      {plan.site}{label && ` · ${label}`} · {reading.approximate && "≈"}{reading.value} {reading.unit}
      {reading.condition && ` · ${reading.condition}`}
    </li>)}</ul>;

  useEffect(() => {
    if (review) action.current?.focus();
  }, [review, result]);

  function failure(error: unknown) {
    if (signal.aborted) return;
    if (error instanceof AccountRequestError) {
      if (error.status === 401 || error.message === "Account changed. Check your session.") refresh();
      const field = error.fields[0]?.split(".")[0];
      const label = {
        logged_on: "Date", recorded_at: "Time", weight: "Weight", readings: "Circumference", site: "Measurement site",
        supplied_kcal: "Calories", protein_g: "Protein", carbohydrate_g: "Carbohydrate", fat_g: "Fat", notes: "Notes",
      }[field];
      setError(label ? `${label} · ${error.message}` : error.message);
    } else setError("The request failed. Try again.");
  }

  function change() {
    dirty(true);
    setError("");
  }

  async function preview(event: FormEvent) {
    event.preventDefault();
    const base = { logged_on: date, notes: notes || null, kind };
    const circumference = ({ value, unit, condition, approximate }: Reading, onSide: Side) => ({
      value, unit, approximate, side: onSide || null, flexed: condition ? condition === "flexed" : null,
    });
    const draft = kind === "bodyweight" ? { ...base, recorded_at: time || null,
      approximate: first.approximate, weight: { value: first.value, unit: first.unit } } :
      kind === "measurements" ? { ...base, site: siteChoice === "custom" ? custom : site?.name, readings: side === "independent" ?
        [circumference(first, "left"), circumference(second, "right")] : [circumference(first, side)] } :
      { ...base, ...Object.fromEntries(Object.entries(values).map(([key, value]) => [key, value || null])) };
    setBusy(true);
    setError("");
    try {
      const plan = await accountRequest<Plan>(username, "body-entry/preview", signal, draft);
      if (!signal.aborted) {
        setLatest("");
        setReview({ plan, draft, submission: crypto.randomUUID() });
      }
    } catch (error) { failure(error); }
    finally { if (!signal.aborted) setBusy(false); }
  }

  async function confirm() {
    if (!review) return;
    setBusy(true);
    setError("");
    try {
      const result = await accountRequest<Result>(username, "body-entry/save", signal, {
        draft: review.draft, token: review.plan.token, submission_id: review.submission,
        latest: latest || null, replace: review.plan.requires_replacement === true,
      });
      if (!signal.aborted) {
        setResult(result);
        dirty(false);
        saved();
        refresh();
      }
    } catch (error) { failure(error); }
    finally { if (!signal.aborted) setBusy(false); }
  }

  const plan = review?.plan;
  return <>
    {error && <p role="alert">{error}</p>}
    {result && plan ? <section>
      <h3 tabIndex={-1} ref={action}>Saved · {date}</h3>
      {plan.incoming && <NutritionSummary title="Daily summary" daily={plan.incoming} />}
      {kind === "bodyweight" && <p>{first.value} {first.unit}
        {result.ids.includes(result.current_weight_id ?? "") && " · Current profile weight"}</p>}
      {kind === "measurements" && measurement(plan)}
      <button type="button" onClick={reload}>Enter another</button>
    </section> : plan ? <section>
      <h3 tabIndex={-1} ref={action}>Review entry · {date}</h3>
      {plan.requires_order ? <fieldset disabled={busy}><legend>Which weigh-in came last?</legend>
        {plan.candidates?.map(candidate => <label className="profile-check" key={candidate.id}>
          <input type="radio" name="latest-bodyweight" checked={latest === candidate.id}
            onChange={() => setLatest(candidate.id)} />
          {candidate.id === "new" ? "New weigh-in" : "Saved weigh-in"} · {candidate.approximate && "≈"}
          {candidate.weight} {candidate.unit} · {candidate.recorded_at ?? "Time unspecified"}
          {candidate.notes && ` · ${candidate.notes}`}
        </label>)}
      </fieldset> : kind === "bodyweight" && <p>{first.value} {first.unit}{time && ` at ${time}`}</p>}
      {plan.site && measurement(plan)}
      {kind !== "nutrition" && notes && <p className="workout-note">{notes}</p>}
      {plan.requires_replacement && plan.existing && <NutritionSummary title="Saved summary" daily={plan.existing} />}
      {plan.incoming && <NutritionSummary title="Proposed summary" daily={plan.incoming} />}
      <div className="choices">
        <button type="button" disabled={busy || (plan.requires_order && !latest)} onClick={confirm}>
          {plan.requires_replacement ? "Replace saved summary" : "Save entry"}
        </button>
        {plan.requires_replacement && <button type="button" disabled={busy} onClick={() => {
          dirty(false);
          reload();
        }}>Keep saved summary</button>}
        <button type="button" disabled={busy} onClick={() => { setReview(undefined); setError(""); }}>Edit entry</button>
      </div>
    </section> : <form onSubmit={preview} onChange={change}>
      <fieldset disabled={busy}>
        <legend>{kind === "bodyweight" ? "Weigh-in" : kind === "measurements" ? "Circumference" : "Daily nutrition"}</legend>
        <DateField label="Date" required today={options.today} past value={date} onChange={event => setDate(event.target.value)} />
        {kind === "bodyweight" && <>
          <ReadingFields label="Weight" reading={first} onChange={setFirst} bodyweight />
          <label>Time (optional)<input type="time" step="1" value={time} onChange={event => setTime(event.target.value)} /></label>
        </>}
        {kind === "measurements" && <>
          <label>Measurement site<select required value={siteChoice} onChange={event => {
            setSiteChoice(event.target.value);
            if (options.sites[Number(event.target.value)]?.bilateral === false) setSide("");
          }}>
            <option value="">Choose a site</option>
            {options.sites.map((option, index) => <option key={option.name} value={index}>{option.name}</option>)}
            <option value="custom">Custom site</option>
          </select></label>
          {siteChoice === "custom" && <label>Custom site name<input required maxLength={160} value={custom}
            onChange={event => setCustom(event.target.value)} /></label>}
          {bilateral && <label>Side<select value={side} onChange={event => setSide(event.target.value as Side)}>
            <option value="">Unspecified</option><option value="left">Left</option><option value="right">Right</option>
            <option value="both">Both sides, one shared reading</option>
            <option value="independent">Independent left and right readings</option>
          </select></label>}
          <ReadingFields label={side === "independent" ? "Left circumference" : "Circumference"}
            reading={first} onChange={setFirst} />
          {side === "independent" && <ReadingFields label="Right circumference" reading={second} onChange={setSecond} />}
        </>}
        {kind === "nutrition" && <>
          <p>Enter calories or all three macros.</p>
          <div className="profile-row">{nutrients.map(([key, label, unit]) =>
            <label key={key}>{label} ({unit})<input type="number" min="0" step="any" value={values[key]}
              onChange={event => setValues({ ...values, [key]: event.target.value })} /></label>)}</div>
        </>}
        <label>Notes (optional)<textarea maxLength={20000} value={notes} onChange={event => setNotes(event.target.value)} /></label>
        <button type="submit">Review entry</button>
      </fieldset>
    </form>}
  </>;
}

export function BodyEntry({ kind, username, active, dirty, saved, refresh }: {
  kind: BodyKind; username: string; active: boolean; dirty: (value: boolean) => void;
  saved: () => void; refresh: () => void;
}) {
  const [attempt, setAttempt] = useState(0);
  const [loaded, setLoaded] = useState<{ options: Options; signal: AbortSignal }>();
  const [loadError, setLoadError] = useState(false);
  const [started, setStarted] = useState(false);
  if (active && !started) setStarted(true);

  useEffect(() => {
    if (!started) return;
    const controller = new AbortController();
    accountRequest<Options>(username, "body-entry/form", controller.signal).then(options => {
      if (!controller.signal.aborted) {
        setLoaded({ options, signal: controller.signal });
        setLoadError(false);
      }
    }).catch(error => {
      if (!controller.signal.aborted) {
        setLoadError(true);
        if (error.status === 401 || error.message === "Account changed. Check your session.") refresh();
      }
    });
    return () => controller.abort();
  }, [username, started, attempt, refresh]);

  function reload() {
    setLoaded(undefined);
    setLoadError(false);
    setAttempt(previous => previous + 1);
  }

  return <div hidden={!active}>
    {loadError && <><p role="alert">Unable to load entry options.</p><button onClick={reload}>Retry</button></>}
    {loaded ? <BodyForm kind={kind} username={username} options={loaded.options} signal={loaded.signal}
      dirty={dirty} saved={saved} refresh={refresh} reload={reload} /> :
      !loadError && active && <p role="status">Loading entry options…</p>}
  </div>;
}
