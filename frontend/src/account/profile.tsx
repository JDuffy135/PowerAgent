import { accountRequest, AccountRequestError } from "../account-api";
import { DateField } from "../date-field";
import { useEffect, useRef, useState, type FormEvent } from "react";

const proportions = {
  torso: ["Torso length (sitting height)", "Sit upright and measure vertically from the seat surface to the top of the head."],
  femur: ["Femur length", "Measure from the bony point on the outside of the hip to the knee joint on the same side."],
  wingspan: ["Wingspan", "Extend both arms straight out to the sides and measure between the tips of the middle fingers."],
};
type Proportion = keyof typeof proportions;
const keys = Object.keys(proportions) as Proportion[];
const liftNames: Record<string, string> = {
  low_bar: "Low-bar squat", high_bar: "High-bar squat", conventional: "Conventional deadlift", sumo: "Sumo deadlift",
};
type Quantity = { value: string; unit: string };
type Limits = { lower: string; upper: string };
type Classification = { category: string; method: string; ratio?: string; rule?: string };
type Background = {
  lifting_years?: string | null; sports?: { name: string; years: string }[];
  weight_class?: Quantity | null; notes?: string | null; lifetime_natural?: boolean | null;
  on_cycle?: boolean | null; current_drugs?: string | null; drug_history?: string | null;
};
type ProfileData = {
  today: string; signup_date: string; revision: number | null; setup_complete: boolean;
  birth_date: string | null; age: number | null; gender: string | null;
  height: (Quantity & { feet: number | null }) | null; height_display: Quantity | null;
  display_units: string | null; import_weight_unit: string; background: Background;
  proportions: Partial<Record<Proportion, { measurement?: Quantity; self_reported?: string }>>;
  thresholds: Partial<Record<Proportion, Limits>>; defaults: Record<Proportion, Limits>;
  classifications: Partial<Record<Proportion, Classification>>;
  proportion_displays: Partial<Record<Proportion, Quantity>>;
  weight_class_display: Quantity | null;
  squat: string | null; deadlift: string | null; competition_lifts: { id: string; name: string }[];
  current_weight: { id: string; date: string; time: string | null; original: Quantity; display: Quantity } | null;
  weight_ambiguous: boolean;
};

function profileRequest<T>(username: string, path: string, signal: AbortSignal, body?: object) {
  return accountRequest<T>(username, "profile" + path, signal, body);
}

function value(data: FormData, name: string) {
  return String(data.get(name) ?? "").trim();
}

function quantity(data: FormData, name: string) {
  return { value: value(data, name), unit: value(data, name + "_unit") };
}

function proportionInputs(data: FormData) {
  const height = quantity(data, "height");
  return {
    height: { ...height, unit: height.unit === "ft" ? "in" : height.unit,
      feet: height.unit === "ft" ? Number(value(data, "height_feet")) : null },
    proportions: Object.fromEntries(keys.map(key => {
      if (data.has(key + "_category")) return [key, { self_reported: value(data, key + "_category") || null }];
      const measurement = quantity(data, key);
      return [key, { measurement: measurement.value ? measurement : null }];
    })),
    thresholds: Object.fromEntries(keys.flatMap(key => data.has(key + "_lower") ? [[key, {
      lower: value(data, key + "_lower"), upper: value(data, key + "_upper"),
    }]] : [])),
  };
}

function YesNo({ name, label, saved, onChange }: {
  name: string; label: string; saved?: boolean | null; onChange?: (value: string) => void;
}) {
  return <label>{label}
    <select name={name} defaultValue={saved == null ? "" : String(saved)} onChange={e => onChange?.(e.target.value)}>
      <option value="">Unanswered</option><option value="true">Yes</option><option value="false">No</option>
    </select>
  </label>;
}

function NumberField({ name, label, saved, required, integer }: {
  name: string; label: string; saved?: string | null; required?: boolean; integer?: boolean;
}) {
  return <label>{label}<input type="number" name={name} defaultValue={saved ?? ""} required={required}
    min={0} step={integer ? 1 : "any"} /></label>;
}

function QuantityFields({ name, label, saved, units, required }: {
  name: string; label: string; saved?: Quantity | null; units: string[]; required?: boolean;
}) {
  return <div className="profile-row">
    <NumberField name={name} label={label} saved={saved?.value} required={required} />
    <label>Unit<select name={name + "_unit"} defaultValue={saved?.unit ?? units[0]} aria-label={label + " unit"}>
      {units.map(unit => <option key={unit}>{unit}</option>)}
    </select></label>
  </div>;
}

function ProportionFields({ name, data, result, changed, error }: {
  name: Proportion; data: ProfileData; result?: Classification; changed: () => void; error: boolean;
}) {
  const [label, instructions] = proportions[name];
  const saved = data.proportions[name];
  const display = data.proportion_displays[name];
  const [manual, setManual] = useState(Boolean(saved?.self_reported));
  return <fieldset className="profile-group">
    <legend>{label}</legend>
    <p>{instructions}</p>
    {!manual && display && <p>Saved measurement · {display.value} {display.unit}</p>}
    <div hidden={manual}>
      <fieldset disabled={manual}>
        <QuantityFields name={name} label={label + " measurement"} saved={saved?.measurement} units={["in", "cm"]} />
      </fieldset>
    </div>
    <label className="profile-check"><input type="checkbox" checked={manual} onChange={event => {
      setManual(event.target.checked);
      changed();
    }} />I don’t have this measurement</label>
    {manual && <label>Self-reported category
      <select name={name + "_category"} defaultValue={saved?.self_reported ?? ""}>
        <option value="">Unanswered</option><option value="short">Short</option>
        <option value="average">Average</option><option value="long">Long</option>
      </select>
    </label>}
    {result && <p className="profile-result">{result.category} · {result.method === "measured"
      ? `${result.ratio}% of standing height · ${result.rule} thresholds` : "self-reported"}</p>}
    {error && <p role="alert">Check the measurement or self-reported category.</p>}
  </fieldset>;
}

function ThresholdFields({ name, data, result, changed, error }: {
  name: Proportion; data: ProfileData; result?: Classification; changed: () => void; error: boolean;
}) {
  const [label, instructions] = proportions[name];
  const defaults = data.defaults[name];
  const [custom, setCustom] = useState(Boolean(data.thresholds[name]));
  const [limits, setLimits] = useState(data.thresholds[name] ?? defaults);
  return <fieldset className="profile-group">
    <legend>{label}</legend>
    <p>{instructions}</p>
    <p>Default average range {defaults.lower}–{defaults.upper}%{result?.ratio && ` · Current ratio ${result.ratio}%`}</p>
    {custom ? <>
      <div className="profile-row">
        {(["lower", "upper"] as const).map(bound => <label key={bound}>{bound === "lower" ? "Lower" : "Upper"} limit (%)
          <input type="number" min="0" step="any" required name={name + "_" + bound} value={limits[bound]}
            onChange={event => setLimits({ ...limits, [bound]: event.target.value })} />
        </label>)}
      </div>
      <button type="button" onClick={() => {
        setLimits(defaults);
        setCustom(false);
        changed();
      }}>Reset to defaults</button>
      {error && <p role="alert">Use positive limits with the lower limit below the upper limit.</p>}
    </> : <button type="button" onClick={() => { setCustom(true); changed(); }}>Customize range</button>}
    {result?.method === "measured" && <p className="profile-result">Preview · {result.category} · {result.rule} thresholds</p>}
  </fieldset>;
}

function CurrentWeight({ data, addWeight, openWeight }: { data: ProfileData; addWeight: () => void; openWeight?: (id: string) => void }) {
  const [expanded, setExpanded] = useState(false);
  const weight = data.current_weight;
  return <section className="surface">
    <h2>Current weight</h2>
    {weight ? <>
      <p><strong>{weight.display.value} {weight.display.unit}</strong> · {weight.date}
        {weight.time && ` at ${weight.time}`}</p>
      <a href={openWeight ? `#source/bodyweight/${weight.id}` : `#weigh-in-${weight.id}`}
        aria-controls={openWeight ? undefined : `weigh-in-${weight.id}`}
        onClick={event => {
          if (openWeight && (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)) return;
          event.preventDefault();
          if (openWeight) openWeight(weight.id);
          else setExpanded(true);
        }}>View weigh-in</a>
      <div id={`weigh-in-${weight.id}`} hidden={!expanded} tabIndex={-1}
        ref={element => { if (expanded) element?.focus(); }}>
        <p>Recorded weight · {weight.original.value} {weight.original.unit}</p>
      </div>
    </> : data.weight_ambiguous ? <p>More than one weigh-in could be the latest.</p> :
      <button type="button" onClick={addWeight}>Add weigh-in</button>}
  </section>;
}

function ProfileForm({ data, setup, username, signal, saved, sessionChanged, dirty, reload, openLibrary }: {
  data: ProfileData; setup: boolean; username: string; signal: AbortSignal;
  saved: (data?: ProfileData) => void; sessionChanged: () => void; dirty: (value: boolean) => void;
  reload: () => void; openLibrary?: () => void;
}) {
  const form = useRef<HTMLFormElement>(null);
  const [heightUnit, setHeightUnit] = useState(data.height?.feet != null ? "ft" : data.height?.unit ?? "in");
  const [onCycle, setOnCycle] = useState(String(data.background.on_cycle));
  const [squat, setSquat] = useState(data.squat ?? "");
  const [deadlift, setDeadlift] = useState(data.deadlift ?? "");
  const [sports, setSports] = useState(data.background.sports ?? []);
  const [version, setVersion] = useState(0);
  const [previewInput, setPreviewInput] = useState("");
  const [results, setResults] = useState(data.classifications);
  const [previewInvalid, setPreviewInvalid] = useState(false);
  const [error, setError] = useState<AccountRequestError>();
  const [busy, setBusy] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const changed = () => {
    dirty(true);
    setConfirmed(false);
    setVersion(previous => previous + 1);
  };
  const invalid = (field: string) => error?.fields.includes(field) || undefined;

  useEffect(() => { setBusy(false); }, [signal]);

  useEffect(() => {
    const payload = JSON.stringify(proportionInputs(new FormData(form.current!)));
    setPreviewInput(payload);
  }, [version]);
  useEffect(() => {
    if (!previewInput || !version) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      profileRequest<typeof results>(username, "/preview", AbortSignal.any([signal, controller.signal]), JSON.parse(previewInput))
        .then(result => {
          if (controller.signal.aborted || signal.aborted) return;
          setResults(result);
          setPreviewInvalid(false);
        })
        .catch(() => {
          if (!controller.signal.aborted && !signal.aborted) setPreviewInvalid(true);
        });
    }, 300);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [previewInput, username, signal]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const input = new FormData(event.currentTarget);
    const nullable = (name: string) => value(input, name) || null;
    const yesNo = (name: string) => nullable(name) === null ? null : value(input, name) === "true";
    const body = {
      ...proportionInputs(input), birth_date: value(input, "birth_date"), gender: value(input, "gender"),
      display_units: value(input, "display_units"),
      import_weight_unit: value(input, "import_weight_unit") || data.import_weight_unit,
      squat: squat || null, deadlift: deadlift || null,
      background: {
        lifting_years: nullable("lifting_years"), sports,
        weight_class: nullable("weight_class") ? quantity(input, "weight_class") : null,
        notes: nullable("notes"), lifetime_natural: yesNo("lifetime_natural"), on_cycle: yesNo("on_cycle"),
        current_drugs: nullable("current_drugs"), drug_history: nullable("drug_history"),
      },
      ...(setup ? { initial_weight: quantity(input, "initial_weight"), weigh_date: nullable("weigh_date") }
        : { revision: data.revision }),
    };
    setBusy(true);
    setError(undefined);
    setConfirmed(false);
    try {
      const next = await profileRequest<ProfileData>(username, setup ? "/setup" : "/settings", signal, body);
      if (signal.aborted) return;
      dirty(false);
      setConfirmed(true);
      if (!setup) {
        setResults(next.classifications);
        setPreviewInvalid(false);
      }
      saved(setup ? undefined : next);
    } catch (failure) {
      if (signal.aborted) return;
      if (failure instanceof AccountRequestError) {
        setError(failure);
        if (failure.status === 401 || failure.message === "Account changed. Check your session.") sessionChanged();
      } else {
        setError(new AccountRequestError("Save unconfirmed. Your answers are still here. Try saving again."));
      }
    } finally {
      if (!signal.aborted) setBusy(false);
    }
  }

  const background = data.background;
  return <form className="profile-form" ref={form} onChange={changed} onSubmit={submit}
    onInvalidCapture={event => {
      const details = (event.target as HTMLElement).closest("details");
      if (details) details.open = true;
    }}>
    <fieldset disabled={busy}>
      <section className="surface">
        <h2>{setup ? "Required information" : "Personal information"}</h2>
        <div className="profile-row">
          <label>Date of birth<input name="birth_date" type="date" required max={data.today}
            defaultValue={data.birth_date ?? ""} aria-invalid={invalid("birth_date")}
            aria-describedby={invalid("birth_date") ? "birth-error" : undefined} />
            {invalid("birth_date") && <span id="birth-error" role="alert">Enter a valid birth date on or before today.</span>}
          </label>
          <label>Gender<input name="gender" required maxLength={160} defaultValue={data.gender ?? ""}
            aria-invalid={invalid("gender")} /></label>
        </div>
        {data.age !== null && <p>Age · {data.age} years</p>}
        {data.height_display && <p>Standing height · {data.height_display.value} {data.height_display.unit}</p>}
        <div className="profile-row">
          {heightUnit === "ft" && <NumberField name="height_feet" label="Height in feet"
            saved={String(data.height?.feet ?? "")} integer required />}
          <NumberField name="height" label={heightUnit === "ft" ? "Additional inches" : "Height"}
            saved={data.height?.value} required />
          <label>Height unit<select name="height_unit" value={heightUnit} onChange={e => setHeightUnit(e.target.value)}>
            <option value="in">in</option><option value="cm">cm</option><option value="ft">ft + in</option>
          </select></label>
        </div>
        {invalid("height") && <p role="alert">Enter a positive height. With feet, enter fewer than 12 additional inches.</p>}
        {setup && <>
          <QuantityFields name="initial_weight" label="Initial bodyweight" units={["lb", "kg"]} required />
          <DateField label="Weigh-in date" name="weigh_date" today={data.signup_date} max={data.signup_date} past
            defaultValue={data.signup_date} aria-invalid={invalid("weigh_date")} />
        </>}
        <div className="profile-row">
          <label>Preferred units<select name="display_units" required defaultValue={data.display_units ?? ""}>
            <option value="" disabled>Select display units</option>
            <option value="imperial">Imperial</option><option value="metric">Metric</option>
          </select></label>
          {!setup && <label>Default import weight unit<select name="import_weight_unit" defaultValue={data.import_weight_unit}>
            <option>lb</option><option>kg</option>
          </select></label>}
        </div>
      </section>
      {setup && <p>All sections below are optional. You can skip them and return to them from Profile.</p>}
      <details className="surface">
        <summary>Background and sports</summary>
        <NumberField name="lifting_years" label="Years seriously training" saved={background.lifting_years} />
        {sports.map((sport, index) => <div key={index} className="profile-row">
          <label>Sport<input required maxLength={160} value={sport.name} onChange={e =>
            setSports(sports.map((item, i) => i === index ? { ...item, name: e.target.value } : item))} /></label>
          <label>Years practiced<input type="number" required min={0} step="any" value={sport.years} onChange={e =>
            setSports(sports.map((item, i) => i === index ? { ...item, years: e.target.value } : item))} /></label>
          <button type="button" onClick={() => { setSports(sports.filter((_, i) => i !== index)); changed(); }}>
            Remove sport
          </button>
        </div>)}
        <button type="button" disabled={sports.length >= 100}
          onClick={() => { setSports([...sports, { name: "", years: "" }]); changed(); }}>Add sport</button>
        <label>General notes<textarea name="notes" rows={4} maxLength={20000} defaultValue={background.notes ?? ""} /></label>
      </details>
      <details className="surface">
        <summary>Competition preferences</summary>
        {data.weight_class_display && <p>Declared class · {data.weight_class_display.value} {data.weight_class_display.unit}</p>}
        <QuantityFields name="weight_class" label="Current competition weight class" units={["lb", "kg"]}
          saved={background.weight_class} />
        <div className="profile-row">
          <label>Competition squat<select value={squat} onChange={e => setSquat(e.target.value)} disabled={Boolean(data.squat)}>
            <option value="">Pending</option><option value="low_bar">Low bar</option><option value="high_bar">High bar</option>
          </select></label>
          <label>Competition deadlift<select value={deadlift} onChange={e => setDeadlift(e.target.value)} disabled={Boolean(data.deadlift)}>
            <option value="">Pending</option><option value="conventional">Conventional</option><option value="sumo">Sumo</option>
          </select></label>
        </div>
        {setup ? <p>{liftNames[squat] || "Squat pending"} · Bench press · {liftNames[deadlift] || "Deadlift pending"}</p> :
          <p>{data.competition_lifts.map(lift => lift.name).join(" · ")}</p>}
        <p>Initial choices apply to earlier workouts.</p>
        {!setup && <button type="button" onClick={openLibrary}>Manage competition lifts in Exercise library</button>}
      </details>
      <details className="surface">
        <summary>Performance-enhancing drug history</summary>
        <YesNo name="lifetime_natural" label="Lifetime natural?" saved={background.lifetime_natural} />
        <YesNo name="on_cycle" label="Currently on cycle?" saved={background.on_cycle} onChange={setOnCycle} />
        {onCycle === "true" && <label>Drugs currently taken
          <textarea name="current_drugs" rows={3} maxLength={20000} defaultValue={background.current_drugs ?? ""} />
        </label>}
        <label>Previous experience with performance-enhancing drugs
          <textarea name="drug_history" rows={4} maxLength={20000} defaultValue={background.drug_history ?? ""} />
        </label>
      </details>
      <details className="surface">
        <summary>Body proportions</summary>
        {keys.map(key => <ProportionFields key={key} name={key} data={data} changed={changed}
          result={(previewInvalid ? {} : results)[key]} error={Boolean(invalid("proportions"))} />)}
      </details>
      {!setup && <details className="surface">
        <summary>Advanced</summary>
        <h2>Body proportion thresholds</h2>
        <p>Both endpoints are included in the average range. Save changes to apply the preview.</p>
        {keys.map(key => <ThresholdFields key={key} name={key} data={data} changed={changed}
          result={(previewInvalid ? {} : results)[key]} error={Boolean(invalid("thresholds"))} />)}
      </details>}
      {error && <p role="alert">{error.message}{error.fields.length > 0 && " " + error.fields.map(field =>
        field.replaceAll("_", " ")).join(", ") + "."}</p>}
      {!setup && error?.status === 409 && <button type="button" onClick={reload}>Reload Profile</button>}
      {confirmed && !setup && <p role="status">Profile saved.</p>}
      <button>{busy ? "Saving…" : setup ? "Complete setup" : "Save profile"}</button>
    </fieldset>
  </form>;
}

export function Profile({ setup, username, refresh, dirty, addWeight, openLibrary, libraryVersion, weightVersion, openWeight }: {
  openLibrary?: () => void; libraryVersion?: number; weightVersion?: number; openWeight?: (id: string) => void;
  setup: boolean; username: string; refresh: () => void; dirty: (value: boolean) => void; addWeight: () => void;
}) {
  const [data, setData] = useState<ProfileData>();
  const [loadError, setLoadError] = useState(false);
  const [loadedVersion, setLoadedVersion] = useState(0);
  const [attempt, setAttempt] = useState(0);
  const [signal, setSignal] = useState<AbortSignal>();
  const draftDirty = useRef(false);

  function markDirty(value: boolean) {
    draftDirty.current = value;
    dirty(value);
  }

  function reload() {
    if (draftDirty.current && !window.confirm("Discard your unsaved profile changes and reload?")) return;
    markDirty(false);
    setData(undefined);
    setLoadError(false);
    setAttempt(previous => previous + 1);
  }

  useEffect(() => {
    const request = new AbortController();
    setSignal(request.signal);
    profileRequest<ProfileData>(username, "", request.signal).then(next => {
      if (request.signal.aborted) return;
      if (setup && next.setup_complete) refresh();
      else if (!draftDirty.current) {
        setData(next);
        setLoadedVersion(previous => previous + 1);
      } else {
        setData(previous => previous && { ...previous, current_weight: next.current_weight,
          weight_ambiguous: next.weight_ambiguous });
      }
      setLoadError(false);
    }).catch(error => {
      if (request.signal.aborted) return;
      setLoadError(true);
      if (error.status === 401 || error.message === "Account changed. Check your session.") refresh();
    });
    return () => request.abort();
  }, [username, attempt, setup, refresh, libraryVersion, weightVersion]);

  return <>
    {loadError && <><p role="alert">Unable to load Profile.</p>
      <button onClick={reload}>Retry Profile</button></>}
    {data && signal ? <>
      {!setup && <CurrentWeight data={data} addWeight={addWeight} openWeight={openWeight} />}
      <ProfileForm key={loadedVersion} data={data} setup={setup} username={username} signal={signal}
        dirty={markDirty} reload={reload} openLibrary={openLibrary} sessionChanged={refresh}
        saved={next => { if (next) setData(next); else refresh(); }} />
    </> : !loadError && <p role="status">Loading Profile…</p>}
  </>;
}
