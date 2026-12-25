export type Value = string | number | boolean | null | Value[] | Values;
export type Values = { [field: string]: Value };
export type Source = {
  id: string; revision: number; kind: string; values: Values; original: Values;
  history: { revision: number; recorded_at: string; origin?: string; snapshot: Values }[];
  source: { id: string; excerpt: string; original_date: string | null }[];
  activities: { id: string; name: string }[]; date_precision?: string; original_logged_on: string | null; estimated_kcal: string | null;
};
export type FieldValue = { field: string; member?: string; label: string; value: Value };

const labels: Record<string, string> = {
  logged_on: "Date", supplied_kcal: "Calories (kcal)", protein_g: "Protein (g)", carbohydrate_g: "Carbohydrate (g)",
  fat_g: "Fat (g)", recorded_at: "Time", started_at: "Started at", ended_at: "Ended at", flexed: "Condition",
  week: "Program week", days: "Program days", value: "Circumference", rpe: "RPE", block_id: "Training block",
  notes: "Notes", measurement: "Circumference", exercise_id: "Exercise", round_number: "Round", approximate_date: "Approximate date",
};
export function fieldName(field: string) {
  return labels[field] ?? field[0].toUpperCase() + field.slice(1).replaceAll("_", " ");
}

export function showValue(value: Value | undefined): string {
  if (value === null || value === undefined || value === "") return "Blank";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Array.isArray(value)) return value.map(showValue).join(", ") || "Blank";
  if (typeof value === "object") {
    if (typeof value.value === "string" && value.unit) return `${value.approximate ? "≈" : ""}${value.value} ${value.unit}`;
    return Object.entries(value).map(([field, item]) => `${fieldName(field)} · ${showValue(item)}`).join(", ");
  }
  return String(value);
}

export function same(a: Value | undefined, b: Value | undefined): boolean {
  if (a == null || b == null) return a == null && b == null;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((item, index) => same(item, b[index]));
  if (typeof a === "object" && typeof b === "object" && !Array.isArray(a) && !Array.isArray(b)) {
    return [...new Set([...Object.keys(a), ...Object.keys(b)])].every(key => same(a[key], b[key]));
  }
  return a === b;
}

function objects(value: Value | undefined): Values[] {
  return Array.isArray(value) ? value.filter((item): item is Values => item !== null && typeof item === "object" && !Array.isArray(item)) : [];
}

export function fieldsOf(values: Values, names: Source["activities"] = []): FieldValue[] {
  function fields(node: Values, prefix = ""): FieldValue[] {
    const member = typeof node.id === "string" ? node.id : undefined;
    return Object.entries(node).filter(([field]) =>
      !["entries", "id", "members", "sets", "kind", "assignment", "shared_date_review"].includes(field)
    ).map(([field, value]) => ({ field, member, value, label: prefix + fieldName(field) }));
  }

  function activity(node: Values, position: number) {
    const name = names.find(item => item.id === node.id)?.name ?? `Exercise ${position + 1}`;
    return [...fields(node, name + " · "), ...objects(node.sets).flatMap((set, index) =>
      fields(set, `${name} · Set ${index + 1} · `))];
  }

  return [...fields(values), ...objects(values.entries).flatMap((entry, index) => entry.members ?
    objects(entry.members).flatMap(activity) : activity(entry, index))];
}

export function fieldKey(field: FieldValue) { return `${field.member ?? ""}:${field.field}`; }

export function ValueChanges({ opened, current, proposed, names }: {
  opened: Values; current: Values; proposed: Values; names?: Source["activities"];
}) {
  const latest = new Map(fieldsOf(current, names).map(item => [fieldKey(item), item]));
  const edits = new Map(fieldsOf(proposed, names).map(item => [fieldKey(item), item]));
  const previous = new Map(fieldsOf(opened, names).map(item => [fieldKey(item), item]));
  const keys = [...new Set([...latest.keys(), ...edits.keys(), ...previous.keys()])];
  const changed = keys.filter(key => !same(previous.get(key)?.value, latest.get(key)?.value) ||
    !same(previous.get(key)?.value, edits.get(key)?.value));
  const order = (record: Values) => objects(record.entries).map(item => {
    const entry = (member: Values) => {
      const name = names?.find(match => match.id === member.id)?.name ?? "Exercise";
      return `${name} [${objects(member.sets).map((set, index) => set.id ?
        `set ${setPositions.get(String(set.id)) ?? index + 1}` : "new set").join(", ")}]`;
    };
    return item.members ? `${item.kind} (${objects(item.members).map(entry).join(", ")})` : entry(item);
  }).join(" → ");
  const setPositions = new Map<string, number>();
  for (const entry of objects(opened.entries)) {
    for (const member of objects(entry.members).length ? objects(entry.members) : [entry]) {
      objects(member.sets).forEach((set, index) => { if (set.id) setPositions.set(String(set.id), index + 1); });
    }
  }
  return <table className="source-table">
    <thead><tr><th>Field</th><th>When opened</th><th>Currently saved</th><th>Your edit</th></tr></thead>
    <tbody>{changed.map(key => <tr key={key}>
      <th scope="row">{(previous.get(key) ?? latest.get(key) ?? edits.get(key))?.label}</th>
      <td>{showValue(previous.get(key)?.value)}</td>
      <td>{showValue(latest.get(key)?.value)}</td>
      <td>{showValue(edits.get(key)?.value)}</td>
    </tr>)}
    {opened.entries && <tr><th scope="row">Workout structure</th><td>{order(opened)}</td>
      <td>{order(current)}</td><td>{order(proposed)}</td></tr>}</tbody>
  </table>;
}
