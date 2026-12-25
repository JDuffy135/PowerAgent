import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { accountRequest, AccountRequestError } from "../account-api";

const roles = {
  "": "Unclassified", competition: "Competition lift", variation: "Variation", accessory: "Accessory",
  hypertrophy: "General hypertrophy", strength: "General strength", health: "Movement health",
};
const muscles = [
  "Pecs", "Front delts", "Side delts", "Rear delts", "Rotator cuff", "Lats", "Upper back",
  "Spinal erectors", "Biceps", "Triceps", "Forearms", "Core", "Quads", "Hamstrings", "Glutes",
  "Adductors", "Abductors", "Calves",
];
const identityFields = {
  name: "Name", manufacturer: "Manufacturer", machine: "Machine", grip: "Grip",
  distinguishing_label: "Distinguishing label",
};
const settings = { type: "Type", muscles: "Muscle assignments", link: "Competition lift link" };
type Role = keyof typeof roles;
type Setting = keyof typeof settings;
type Info = { id: string; name: string };
type Exercise = Info & {
  revision: number; starter_key: string | null; manufacturer: string | null; machine: string | null;
  grip: string | null; distinguishing_label: string | null; execution: string | null;
  resistance: string; bodyweight: boolean; load_meaning: string | null; import_weight_unit: string | null;
  aliases: string[]; type: Exclude<Role, ""> | null;
};
type Details = Exercise & { muscles: { primary: string[]; secondary: string[] }; links: Info[]; on: string };
type Preference = Info & { slot: string; starter_key: string; effective_on: string };
type Library = { exercises: Exercise[]; today: string; preferences: Preference[] };
type Change = {
  exercise_name: string; setting: Setting; from: string; until: string | null;
  before: unknown; after: unknown; workout_dates: string[];
  replaces: { on: string; value: unknown }[];
};
type AffectedLink = {
  exercise_id: string; target_id: string; exercise_name: string; target_name: string;
  from: string; until: string | null; replaces: { on: string; value: boolean }[];
};
type Plan = {
  revision: number; changes: Change[]; links?: AffectedLink[]; alias_conflicts?: string[];
  outgoing?: string; incoming?: string; redirect_targets?: Info[]; from?: string; until?: string | null;
  replaces?: { on: string; name: string }[];
};
type Request = <T>(path: string, body?: object) => Promise<T>;

function field(form: FormData, name: string) {
  return String(form.get(name) ?? "").trim();
}

function errorText(error: unknown) {
  return error instanceof AccountRequestError ? error.message : "Exercise library request failed. Try again.";
}

function RoleSelect({ name, label, initial }: { name: string; label: string; initial: Role }) {
  return <label>{label}<select name={name} defaultValue={initial}>
    {Object.entries(roles).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
  </select></label>;
}

function IdentityEditor({ exercise, request, saved, dirty, cancel }: {
  exercise?: Exercise; request: Request; saved: (id: string) => void; dirty: () => void; cancel: () => void;
}) {
  const [creationKey] = useState(() => crypto.randomUUID());
  const [resistance, setResistance] = useState(exercise?.resistance ?? "unknown");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = {
      ...Object.fromEntries(Object.keys(identityFields).map(key => [key, field(form, key) || null])),
      execution: field(form, "execution") || null, resistance, bodyweight: form.has("bodyweight"),
      load_meaning: field(form, "load_meaning") || null,
      import_weight_unit: field(form, "import_weight_unit") || null,
      aliases: field(form, "aliases").split("\n").map(alias => alias.trim()).filter(Boolean),
      confirm_aliases: form.has("confirm_aliases"), confirm_unit: form.has("confirm_unit"),
      ...(exercise ? { revision: exercise.revision } : { creation_key: creationKey }),
    };
    setBusy(true);
    setError("");
    try {
      const result = await request<{ id: string }>(exercise ? `/${exercise.id}/identity` : "", body);
      saved(result.id);
    } catch (error) {
      setError(errorText(error));
    } finally {
      setBusy(false);
    }
  }
  return <form onSubmit={submit} onChange={dirty} className="surface">
    <fieldset disabled={busy}>
      <h2>{exercise ? "Exercise identity" : "New exercise"}</h2>
      <div className="profile-row">
        {Object.entries(identityFields).map(([name, label]) => <label key={name}>{label}
          <input name={name} required={name === "name"} maxLength={160}
            defaultValue={exercise?.[name as keyof typeof identityFields] ?? ""} />
        </label>)}
        <label>Execution<select name="execution" defaultValue={exercise?.execution ?? ""}>
          <option value="">Unspecified</option><option value="unilateral">Unilateral</option>
          <option value="bilateral">Bilateral</option>
        </select></label>
      </div>
      <label>Resistance<select value={resistance} onChange={event => setResistance(event.target.value)}>
        <option value="unknown">Unknown</option><option value="weight">Weight</option>
        <option value="setting">Equipment setting</option><option value="band">Band</option>
        <option value="fixed">Fixed resistance</option>
      </select></label>
      <label className="profile-check"><input type="checkbox" name="bodyweight"
        defaultChecked={exercise?.bodyweight ?? false} />Bodyweight movement</label>
      {resistance === "weight" && <>
        <div className="profile-row">
          <label>Load convention<select name="load_meaning" defaultValue={exercise?.load_meaning ?? ""}>
            <option value="">Automatic</option><option value="total">Total</option>
            <option value="per_hand">Per hand</option><option value="per_side">Per side</option>
            <option value="added">Added load</option><option value="assistance">Assistance</option>
          </select></label>
          <label>Exercise import weight unit<select name="import_weight_unit" defaultValue={exercise?.import_weight_unit ?? ""}>
            <option value="">Use import fallback</option><option>lb</option><option>kg</option>
          </select></label>
        </div>
        <label className="profile-check"><input type="checkbox" name="confirm_unit" />
          Confirm this default for future unmarked weights on this exercise</label>
      </>}
      <label>Aliases, one per line<textarea name="aliases" rows={3} defaultValue={exercise?.aliases.join("\n") ?? ""} /></label>
      <label className="profile-check"><input type="checkbox" name="confirm_aliases" />
        Confirm new aliases for future matches to this exercise</label>
      {error && <p role="alert">{error}</p>}
      <div className="choices">
        <button>{busy ? "Saving…" : "Save exercise"}</button>
        <button type="button" onClick={cancel}>Cancel</button>
      </div>
    </fieldset>
  </form>;
}

function formatValue(setting: Setting, value: unknown) {
  if (setting === "type") return roles[(value ?? "") as Role];
  if (setting === "link") return value ? "Linked" : "Unlinked";
  const groups = value as Details["muscles"];
  return `Primary: ${groups.primary.join(", ") || "Unclassified"} · Secondary: ${groups.secondary.join(", ") || "Unclassified"}`;
}

function period(from: string, until?: string | null) {
  return from === "-infinity" ? "All history" : until ? `From ${from} to before ${until}` : `From ${from}`;
}

function Review({ plan }: { plan: Plan }) {
  return <section className="profile-group" aria-label="Preview">
    <h3>Preview</h3>
    {plan.incoming && <p>{plan.outgoing} → {plan.incoming} · {period(plan.from!, plan.until)}</p>}
    {Boolean(plan.replaces?.length) && <ul>{plan.replaces!.map(item =>
      <li key={item.on}>Replaces {item.name} from {item.on === "-infinity" ? "the start of history" : item.on}</li>)}</ul>}
    <ul>{plan.changes.map(change => <li key={change.exercise_name + change.setting}>
      <strong>{change.exercise_name} · {settings[change.setting]}</strong>
      <div>{period(change.from, change.until)} · {formatValue(change.setting, change.before)} → {formatValue(change.setting, change.after)}</div>
      {change.workout_dates.length > 0 && <div>Workout dates · {change.workout_dates.join(", ")}</div>}
      {change.replaces.map(saved => <div key={saved.on}>Replaces {formatValue(change.setting, saved.value)}
        {" "}from {saved.on === "-infinity" ? "the start of history" : saved.on}</div>)}
    </li>)}</ul>
    {Boolean(plan.alias_conflicts?.length) && <p>Aliases requiring review after the switch · {plan.alias_conflicts!.join(", ")}</p>}
  </section>;
}

function Timing({ today }: { today: string }) {
  const [all, setAll] = useState(false);
  return <div className="profile-row">
    <label>Apply change<select name="mode" onChange={event => setAll(event.target.value === "all")}>
      <option value="dated">Change from a date</option><option value="all">Correct all history</option>
    </select></label>
    {!all && <label>Effective date<input type="date" name="effective_on" defaultValue={today} required /></label>}
  </div>;
}

function ConfirmedEditor({ endpoint, request, fields, timing, children, saved, dirty }: {
  endpoint: string; request: Request; fields: (data: FormData) => object;
  timing: ReactNode; children?: (plan: Plan) => ReactNode; saved: () => void; dirty: () => void;
}) {
  const [review, setReview] = useState<{ plan: Plan; body: object }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      if (!review) {
        const body = { mode: field(form, "mode"), effective_on: field(form, "effective_on") || null, ...fields(form) };
        setReview({ body, plan: await request<Plan>(endpoint + "/preview", body) });
      } else {
        const decisions = review.plan.links?.map(({ exercise_id, target_id }, index) => {
          const value = field(form, `decision-${index}`);
          return { exercise_id, target_id, action: value === "keep" || value === "end" ? value : "redirect",
            redirect_to: value === "keep" || value === "end" ? null : value };
        });
        await request(endpoint === "/competition" ? endpoint + "/confirm" : endpoint,
          { ...review.body, revision: review.plan.revision, ...(decisions ? { links: decisions } : {}) });
        setReview(undefined);
        saved();
      }
    } catch (error) {
      if (error instanceof AccountRequestError && error.status === 409) setReview(undefined);
      setError(errorText(error));
    } finally {
      setBusy(false);
    }
  }
  return <form onSubmit={submit}>
    <fieldset disabled={busy}>
      <fieldset hidden={Boolean(review)} disabled={Boolean(review)} onChange={dirty}>{timing}</fieldset>
      {review && <>
        <Review plan={review.plan} />
        {children?.(review.plan)}
      </>}
      {error && <p role="alert">{error}</p>}
      <div className="choices">
        <button>{busy ? "Working…" : review ? "Confirm change" : "Preview change"}</button>
        {review && <button type="button" onClick={() => setReview(undefined)}>Cancel preview</button>}
      </div>
    </fieldset>
  </form>;
}

function ClassificationEditor({ exercise, library, request, saved, dirty, mayDiscard }: {
  exercise: Details; library: Library; request: Request; saved: () => void; dirty: () => void; mayDiscard: () => boolean;
}) {
  const [setting, setSetting] = useState<Setting>("type");
  const [target, setTarget] = useState("");
  const linked = exercise.links.some(item => item.id === target);
  const targets = library.exercises.filter(item => item.id !== exercise.id && item.type === "competition");
  const alternatives = [...new Map([...targets, ...exercise.links].map(item => [item.id, item])).values()];
  return <section className="surface">
    <h2>Classification on {exercise.on}</h2>
    <p>{roles[exercise.type ?? ""]}</p>
    <p>{formatValue("muscles", exercise.muscles)}</p>
    <p>Competition lift links · {exercise.links.map(item => item.name).join(", ") || "None"}</p>
    <label>Setting to change<select value={setting} onChange={event => { if (mayDiscard()) setSetting(event.target.value as Setting); }}>
      {Object.entries(settings).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
    </select></label>
    <ConfirmedEditor key={setting} endpoint={`/${exercise.id}/settings`} request={request} saved={saved} dirty={dirty}
      fields={data => {
        if (setting === "type") return { setting, role: field(data, "role") || null };
        if (setting === "muscles") return { setting, muscles: {
          primary: muscles.filter(muscle => field(data, muscle) === "primary"),
          secondary: muscles.filter(muscle => field(data, muscle) === "secondary"),
        } };
        return { setting, target_id: field(data, "target"), linked: field(data, "link_action") === "link" };
      }}
      timing={<>
        <Timing today={exercise.on} />
        {setting === "type" && <RoleSelect name="role" label="Exercise type" initial={exercise.type ?? ""} />}
        {setting === "muscles" && <div className="muscle-picker">
          {muscles.map(muscle => <label key={muscle}>{muscle}
            <select name={muscle} defaultValue={exercise.muscles.primary.includes(muscle) ? "primary" :
              exercise.muscles.secondary.includes(muscle) ? "secondary" : ""}>
              <option value="">Unassigned</option><option value="primary">Primary</option>
              <option value="secondary">Secondary</option>
            </select>
          </label>)}
        </div>}
        {setting === "link" && <div className="profile-row">
          <label>Competition target<select name="target" required value={target} onChange={event => setTarget(event.target.value)}>
            <option value="">Choose a lift</option>
            {alternatives.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></label>
          <label>Link action<select key={target} name="link_action" defaultValue={linked ? "end" : "link"}>
            <option value="link">Add link</option><option value="end">End link</option>
          </select></label>
        </div>}
      </>} />
  </section>;
}

function CompetitionEditor({ library, request, saved, dirty, mayDiscard }: {
  library: Library; request: Request; saved: () => void; dirty: () => void; mayDiscard: () => boolean;
}) {
  const [slot, setSlot] = useState("squat");
  const current = library.preferences.find(item => item.slot === slot);
  const keys = slot === "squat" ? ["low_bar", "high_bar"] : ["conventional", "sumo"];
  const choices = library.exercises.filter(item => keys.includes(item.starter_key ?? ""));
  return <section className="surface">
    <h2>Competition preferences</h2>
    <p>{library.preferences.map(item => item.name).join(" · ")}</p>
    <label>Preference to switch<select value={slot} onChange={event => { if (mayDiscard()) setSlot(event.target.value); }}>
      <option value="squat">Squat</option><option value="deadlift">Deadlift</option>
    </select></label>
    {!current ? <p>Set this pending choice in Profile.</p> :
      <ConfirmedEditor key={slot} endpoint="/competition" request={request} saved={saved} dirty={dirty}
        fields={data => ({
          slot, exercise_id: field(data, "incoming"), outgoing_role: field(data, "outgoing_role") || null,
          incoming_role: field(data, "incoming_role") || null,
        })}
        timing={<>
          <Timing today={library.today} />
          <label>Incoming competition exercise<select name="incoming" required defaultValue="">
            <option value="">Choose a lift</option>
            {choices.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></label>
          <RoleSelect name="outgoing_role" label="Outgoing exercise type" initial="variation" />
          <RoleSelect name="incoming_role" label="Incoming exercise type" initial="competition" />
        </>}
      >{plan => plan.links?.map((link, index) => <fieldset key={link.exercise_id + link.target_id} className="profile-group">
        <label>{link.exercise_name} → {link.target_name}
          <select name={`decision-${index}`} required defaultValue="">
            <option value="">Choose a link decision</option>
            <option value="keep">Keep link</option><option value="end">End link</option>
            {plan.redirect_targets?.filter(item => item.id !== link.exercise_id && item.id !== link.target_id)
              .map(item => <option key={item.id} value={item.id}>Redirect to {item.name}</option>)}
          </select>
        </label>
        <p>{period(link.from, link.until)}</p>
        {link.replaces.map(row => <p key={row.on}>{row.value ? "Linked" : "Unlinked"} from
          {" "}{row.on === "-infinity" ? "the start of history" : row.on}</p>)}
      </fieldset>)}</ConfirmedEditor>}
  </section>;
}

export function ExerciseLibrary({ username, refresh, dirty, changed, active }: {
  username: string; refresh: () => void; dirty: (value: boolean) => void; changed: () => void; active: boolean;
}) {
  const [query, setQuery] = useState("");
  const [on, setOn] = useState("");
  const [library, setLibrary] = useState<Library>();
  const [selected, setSelected] = useState("");
  const [detail, setDetail] = useState<Details>();
  const [version, setVersion] = useState(0);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [editing, setEditing] = useState<"new" | "identity" | "competition">();
  const unsaved = useRef(false);
  const lifetime = useRef<AbortController>(null);

  function mark(value: boolean) {
    unsaved.current = value;
    dirty(value);
  }

  function mayDiscard() {
    if (unsaved.current && !window.confirm("Discard your unsaved exercise changes?")) return false;
    mark(false);
    return true;
  }

  function request<T>(path: string, body?: object, signal?: AbortSignal) {
    return accountRequest<T>(username, "exercises" + path, signal ?? lifetime.current!.signal, body)
      .catch(error => {
        if (error instanceof AccountRequestError && (error.status === 401 ||
            error.message === "Account changed. Check your session.")) refresh();
        throw error;
      });
  }

  useEffect(() => {
    const controller = new AbortController();
    lifetime.current = controller;
    return () => controller.abort();
  }, [username]);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    const date = on ? `?on=${encodeURIComponent(on)}` : "";
    request<Library>(date, undefined, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      setLibrary(result);
      setError("");
    }).catch(error => { if (!controller.signal.aborted) setError(errorText(error)); });
    return () => controller.abort();
  }, [username, on, version, active]);

  useEffect(() => {
    if (!selected || !active || unsaved.current) return;
    const controller = new AbortController();
    const date = on ? `?on=${encodeURIComponent(on)}` : "";
    request<Details>(`/${selected}${date}`, undefined, controller.signal).then(next => {
      if (!controller.signal.aborted) setDetail(next);
    }).catch(error => { if (!controller.signal.aborted) setError(errorText(error)); });
    return () => controller.abort();
  }, [username, on, selected, version, active]);

  function saved(id = selected) {
    mark(false);
    setMessage("Exercise library saved.");
    setEditing(undefined);
    setDetail(undefined);
    setSelected(id);
    setVersion(previous => previous + 1);
    changed();
  }

  const normalized = query.toLowerCase().trim();
  const displayed = library?.exercises.filter(item => [item.name, ...item.aliases]
    .some(text => text.toLowerCase().includes(normalized)));
  return <div className="exercise-library">
    {error && <p role="alert">{error} <button onClick={() => setVersion(previous => previous + 1)}>Retry</button></p>}
    {message && <p role="status">{message}</p>}
    {library ? <>
      <div className="surface">
        <div className="profile-row">
          <label>Search by name or alias<input type="search" value={query} maxLength={160}
            onChange={event => setQuery(event.target.value)} /></label>
          <label>View settings on<input type="date" value={on || library.today} onChange={event => {
            if (!event.target.value || !mayDiscard()) return;
            setEditing(undefined);
            setDetail(undefined);
            setOn(event.target.value);
          }} /></label>
          <button onClick={() => { if (mayDiscard()) setEditing("new"); }}>Add exercise</button>
          <button onClick={() => { if (mayDiscard()) setEditing("competition"); }}>Manage competition preferences</button>
        </div>
        {displayed?.length ? <ul className="exercise-results">{displayed.map(item => {
          const identity = [item.manufacturer, item.machine, item.grip, item.execution, item.distinguishing_label]
            .filter(Boolean);
          return <li key={item.id}><button aria-pressed={selected === item.id && editing !== "new"} onClick={() => {
            if (selected === item.id && !editing || !mayDiscard()) return;
            setEditing(undefined);
            if (selected !== item.id) setDetail(undefined);
            setSelected(item.id);
            setMessage("");
          }}>{item.name}{identity.length > 0 && <small>{identity.join(" · ")}</small>}</button></li>;
        })}</ul> : <p>No exercises match.</p>}
      </div>
      {editing === "competition" ? <CompetitionEditor key={`${on}-${version}`} library={library} request={request}
        saved={() => { saved(); setEditing("competition"); }} dirty={() => mark(true)} mayDiscard={mayDiscard} /> :
        editing === "new" ? <IdentityEditor key="new" request={request} saved={saved}
        dirty={() => mark(true)} cancel={() => { if (mayDiscard()) setEditing(undefined); }} /> :
        detail ? <>
          <section className="surface">
            <h2>{detail.name}</h2>
            <p>{[detail.resistance, detail.load_meaning?.replaceAll("_", " "),
              detail.import_weight_unit && `import default ${detail.import_weight_unit}`].filter(Boolean).join(" · ")}</p>
            {detail.aliases.length > 0 && <p>Aliases · {detail.aliases.join(", ")}</p>}
            {!editing && <button onClick={() => { if (mayDiscard()) setEditing("identity"); }}>Edit identity</button>}
          </section>
          {editing === "identity" ? <IdentityEditor key={detail.id} exercise={detail} request={request}
            saved={saved} dirty={() => mark(true)} cancel={() => { if (mayDiscard()) setEditing(undefined); }} /> :
            <ClassificationEditor key={`${detail.id}-${version}`} exercise={detail} library={library}
              request={request} saved={() => saved()} dirty={() => mark(true)} mayDiscard={mayDiscard} />}
        </> : selected && !error && <p role="status">Loading exercise…</p>}
    </> : !error && <p role="status">Loading exercise library…</p>}
  </div>;
}
