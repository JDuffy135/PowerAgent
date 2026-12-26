import { useRef, useState, type ComponentProps } from "react";

const iso = (year: number, monthDay: string) => {
  const text = `${year}-${monthDay}`;
  const day = new Date(text + "T00:00:00Z");
  return !Number.isNaN(day.getTime()) && day.toISOString().startsWith(text) ? text : undefined;
};

/** The latest occurrence of the same month and day, for a year that cannot be right. */
export function likelyDate(value: string, today: string) {
  const year = Number(today.slice(0, 4));
  for (let back = 0; back < 9; back++) {
    const found = iso(year - back, value.slice(-5));
    if (found && found <= today) return found;
  }
}

/** A date input that questions a mistyped year and offers the likely date. The person decides. */
export function DateField({ label, today = new Date().toLocaleDateString("en-CA"), past = false, onFocus, onBlur, ...input }: {
  label: string; today?: string; past?: boolean } & Omit<ComponentProps<"input">, "type">) {
  const element = useRef<HTMLInputElement>(null);
  const [checked, setChecked] = useState("");
  const [editing, setEditing] = useState(false);
  // Browsers report years such as 0002 while a year is being typed, so wait until the field is left.
  const value = editing ? "" : String(input.value ?? checked);
  const year = Number(value.split("-")[0]);
  const odd = value !== "" && (year < 1900 || year > 2099);
  const future = past && !odd && value > today;
  const suggested = odd || future ? likelyDate(value, today) : undefined;
  function use(date: string) {
    // The native setter lets React see the change in controlled and uncontrolled fields alike.
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(element.current, date);
    element.current!.dispatchEvent(new Event("input", { bubbles: true }));
    setChecked(date);
  }
  return <div className="date-field">
    <label>{label}<input type="date" min="1900-01-01" {...input} ref={element}
      onFocus={event => { setEditing(true); onFocus?.(event); }}
      onBlur={event => { setEditing(false); setChecked(event.target.value); onBlur?.(event); }} /></label>
    {(odd || future) && <p role="status">{odd ? `The year ${value.split("-")[0]} looks mistyped.` : "This date is in the future."}
      {suggested && <> Did you mean {suggested}? <button type="button" onClick={() => use(suggested)}>Use {suggested}</button></>}</p>}
  </div>;
}
