"""Source inventory and deterministic parsing for the four text import tabs."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
import re

KINDS = ("workouts", "nutrition", "bodyweight", "measurements")
NUMBER = r"\d{1,10}(?:\.\d{1,10})?"
WEIGHT_UNIT = r"kg|kgs|kilograms?|lbs?|pounds?"
LENGTH_UNIT = r'inches|inch|in|cm|centimeters?|["″]'
MONTHS = {name[:3].casefold(): i for i, name in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"), 1)}
MONTH = "|".join(MONTHS)
YEAR = r"(?:19|20)\d{2}"
DATE = re.compile(
    rf"^(?:date\s*:\s*)?(?:(?P<iso>{YEAR}-\d{{1,2}}-\d{{1,2}})"
    rf"|(?P<numeric>\d{{1,2}}/\s*~?\d{{1,2}}(?:/\d{{2,4}})?)"
    rf"|(?P<words>(?:{MONTH})[a-z]*\.?\s+~?\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+{YEAR})?))"
    rf"(?![\w./])", re.I)
SECTION = re.compile(
    rf"^(?:(?P<year>{YEAR})\s+)?"
    r"(?P<label>monthly (?:body ?weights?|weigh[- ]ins?)|body ?weights?|weigh[- ]ins?|"
    r"(?:limb|body) measurements?|circumferences?|measurements?|"
    r"nutrition(?: summaries| log)?|daily macros|"
    r"workouts?(?: log)?|(?:lifting|training) log|lifting notes)"
    rf"(?:\s+(?P<trailing_year>{YEAR}))?"
    rf"(?:\s*\(?(?:in\s+)?(?P<unit>{WEIGHT_UNIT}|{LENGTH_UNIT})\)?)?\s*:?\s*$", re.I)
INLINE_KIND = re.compile(r"^(body ?weight|weigh[- ]in|nutrition|macros|(?:limb )?measurements?)\s*:\s*", re.I)
FIELDS = ("parsed", "review", "previously_imported", "omitted", "unrecognized", "outside")


def normalized_key(value):
    return " ".join(value.casefold().split())


def weight_unit(value):
    key = value.casefold()
    return "kg" if key.startswith(("kg", "kilo")) else "lb"


def kind_for(label):
    label = label.casefold()
    if "weight" in label or "weigh" in label:
        return "bodyweight"
    if "measure" in label or "circumference" in label:
        return "measurements"
    if "nutrition" in label or "macro" in label:
        return "nutrition"
    return "workouts"


def clean(raw):
    return raw.strip().strip("*#=_").strip().strip("[]").strip()


def date_prefix(value, year=None):
    match = DATE.match(value)
    if not match:
        return None, value
    original = match[0]
    parts = re.findall(r"\d+", original)
    if match["iso"]:
        yyyy, month, day = parts
    elif match["numeric"]:
        month, day, *years = parts
        yyyy = years[0] if years else year
    else:
        label = re.sub(r"^date\s*:\s*", "", original, flags=re.I)
        month = MONTHS[label[:3].casefold()]
        day, *years = parts
        yyyy = years[0] if years else year
    parsed = make_date(yyyy, month, day)
    return {"logged_on": parsed, "original_date": original,
            "date_precision": "approximate" if "~" in original else "day"}, value[match.end():].lstrip(" \t:–—-")


def make_date(year, month, day):
    if not year:
        return None
    year = int(year)
    if year < 100:
        year += 2000
    try:
        return date(year, int(month), int(day)).isoformat()
    except ValueError:
        return None


@dataclass
class Passage:
    line: int
    column: int
    excerpt: str
    context: str | None = None
    year: int | None = None
    unit: str | None = None
    marker: bool = False
    disposition: str = "unrecognized"
    reason: str | None = None

    @property
    def id(self):
        return f"{self.line}.{self.column}"

    @property
    def text(self):
        return clean(self.excerpt)

    def as_dict(self):
        return {"id": self.id, "line": self.line, "column": self.column, "excerpt": self.excerpt,
                "disposition": self.disposition, "reason": self.reason}


@dataclass
class Preview:
    kind: str
    records: list = field(default_factory=list)
    questions: list = field(default_factory=list)

    def ask(self, code, message, source, *, record=None, target=None, proposed=None, related=()):
        keys = list(dict.fromkeys([source.id, *(item.id for item in related)]))
        for item in (source, *related):
            item.disposition = "review"
        self.questions.append({"id": f"q{len(self.questions) + 1}", "code": code, "message": message,
                               "sources": keys, "record": record, "target": target, "proposed": proposed})

    def result(self, passages, fallback):
        count = Counter(p.disposition for p in passages)
        visible = []
        for index, passage in enumerate(passages):
            if passage.disposition == "outside":
                continue
            item = passage.as_dict()
            if passage.disposition == "unrecognized":
                item["adjacent"] = [p.id for p in passages[max(0, index - 1):index + 2]
                                    if p is not passage and p.disposition != "outside"]
            visible.append(item)
        return {"kind": self.kind, "fallback": fallback, "records": self.records,
                "questions": self.questions, "passages": visible,
                "coverage": {"passages": len(passages), "lines": len({p.line for p in passages}),
                             "counts": {state: count[state] for state in FIELDS}}}


def inventory(text):
    items = []
    for line, raw in enumerate(text.splitlines(), 1):
        cursor = 0
        # A typed segment after a divider can belong to another tab on the same line.
        for separator in re.finditer(r"\|\s*(?=(?:workouts?|body ?weight|weigh[- ]in|nutrition|macros|(?:limb )?measurements?)\s*:)",
                                     raw, flags=re.I):
            if raw[cursor:separator.start()].strip():
                items.append(Passage(line, cursor + 1, raw[cursor:separator.start()]))
            cursor = separator.end()
        if raw[cursor:].strip():
            items.append(Passage(line, cursor + 1, raw[cursor:]))
    return items


def classify(items):
    kind = None
    year = unit = None
    for i, item in enumerate(items):
        value = item.text
        if section := SECTION.fullmatch(value):
            kind = kind_for(section["label"])
            year = section["year"] or section["trailing_year"]
            unit = section["unit"]
            item.marker = True
        elif re.fullmatch(YEAR, value):
            year = value
            item.marker = True
        elif value.startswith(("- [ ]", "☐")) and not value[5:].strip():
            pass
        else:
            dated, rest = date_prefix(value, year)
            # A date with lifting fields nearby starts a workout even after a preamble.
            if dated and kind != "workouts" and not INLINE_KIND.match(rest):
                following = []
                for candidate in items[i + 1:i + 13]:
                    if date_prefix(candidate.text)[0] or SECTION.fullmatch(candidate.text):
                        break
                    following.append(candidate.text)
                if (re.search(r"\b(?:workout|block\s*\d+|week\s*\d+|unprogrammed|bike ride|"
                              r"lift(?:ing)? session|training day)\b", rest, re.I)
                        or any(re.match(r"^(?:reps?|duration|time|distance|sets?)\s*:", x, re.I)
                               for x in following)):
                    kind, year, unit = "workouts", None, None
            if kind is None and dated and not INLINE_KIND.match(rest):
                kind = "workouts"
        item.context, item.year, item.unit = kind, year, unit
        # Explicit inline labels are local to the passage. A workout note remains a workout note.
        if kind != "workouts" or item.column > 1:
            _, rest = date_prefix(value, year)
            if match := INLINE_KIND.match(rest):
                item.context = kind_for(match[1])


def mark_structure(items, kind):
    for item in items:
        if item.context is not None and item.context != kind:
            item.disposition = "outside"
        elif item.context is None and kind != "workouts":
            item.disposition = "outside"
        elif item.marker:
            item.disposition, item.reason = "omitted", "Section or year heading"
        elif not item.text or re.fullmatch(r"[-–—=*#_\s]+|[-*]\s*\[\s*\]", item.text):
            item.disposition, item.reason = "omitted", "Divider or empty checklist"


def measure(value, unit, *, approximate=False, basis="explicit"):
    return {"value": value, "unit": unit, "approximate": approximate, "basis": basis}


BODY_WEIGHT = re.compile(
    rf"^\s*(?P<approx>[~≈]?)(?P<value>{NUMBER})\s*(?P<unit>{WEIGHT_UNIT})?(?![\w.])"
    r"(?P<tail>\s*(?:\([+-][^()]*\))?\s*(?:@\s*\d{1,2}:\d{2}(?::\d{2})?\s*)?)"
    r"(?:\s*[-–—]\s*(?P<notes>.+))?\s*$", re.I)
MONTHLY = re.compile(rf"^(?P<month>{MONTH})[a-z]*\.?(?:\s+(?P<year>{YEAR}))?\s*[:=]\s*", re.I)
NUTRIENT = r"protein|carbohydrates?|carbs?|fat|kcal|calories?"
MACRO = re.compile(
    rf"(?<!\w)(?:(?P<first>{NUTRIENT})\s*(?:[:=]\s*)?(?P<amount>{NUMBER})\s*(?:g|kcal|calories?)?"
    rf"|(?P<value>{NUMBER})\s*(?:g\s*)?(?P<last>{NUTRIENT}))\b", re.I)
NUTRIENT_KEYS = {"protein": "protein_g", "fat": "fat_g"}
MEASUREMENT = re.compile(
    rf"^(?P<site>[^:=\d~≈]+?)\s*[:=]?\s*(?P<approx>~|≈|about\s+|approx\.?\s+)?"
    rf"(?P<value>{NUMBER})\s*(?P<unit>{LENGTH_UNIT})?(?P<tail>\s*.*?)\s*$", re.I)
SIDED = re.compile(
    rf"\b(?P<side>left|right|both(?:\s+sides)?)\b\s*[:=]?\s*"
    rf"(?P<approx>[~≈]?)(?P<value>{NUMBER})\s*(?P<unit>{LENGTH_UNIT})?", re.I)


def parse_body(preview, items, *, occupied_dates):
    current_date = None
    current_header = None
    explicit_days = set(occupied_dates)
    monthly_records = []
    by_date = defaultdict(list)
    for source in items:
        if source.disposition == "omitted" and source.marker:
            current_date = current_header = None
        if source.disposition != "unrecognized":
            continue
        dated, rest = date_prefix(source.text, source.year)
        if dated is not None:
            current_date, current_header = dated, source
            if not rest:
                source.disposition = "parsed"
                continue
        inline = INLINE_KIND.match(rest)
        if inline:
            rest = rest[inline.end():]
            if not dated and (inline_date := date_prefix(rest, source.year))[0]:
                current_date, rest = inline_date
                current_header = source
        effective_date = current_date
        month = MONTHLY.match(rest) if preview.kind == "bodyweight" else None
        if month:
            effective_date = {"logged_on": make_date(month["year"] or source.year,
                                                     MONTHS[month["month"][:3].casefold()], 1),
                              "original_date": month[0].rstrip(": ="), "date_precision": "month",
                              "day_defaulted": True}
            rest = rest[month.end():]
        base = {**(effective_date or {"logged_on": None, "date_precision": None}),
                "id": source.id, "sources": [source.id], "label": None}
        if not month and current_header and current_header is not source:
            base["sources"].insert(0, current_header.id)
        if preview.kind == "bodyweight":
            if re.search(r"\b(goal|target|guess|peak|estimated)\b", rest, re.I):
                source.disposition, source.reason = "omitted", "Comment, estimate or goal"
                continue
            if not (reading := BODY_WEIGHT.fullmatch(rest)):
                if inline:
                    preview.ask("missing_weight", "Provide the dedicated weigh-in value and unit.", source)
                continue
            supplied_unit = reading["unit"] or source.unit
            base["label"] = "Weigh-in"
            base["weight"] = measure(reading["value"], weight_unit(supplied_unit) if supplied_unit else None,
                                     approximate=bool(reading["approx"]),
                                     basis="explicit" if reading["unit"] else "section" if source.unit else None)
            base["time"] = reading["tail"].strip().split("@")[-1].strip() if "@" in reading["tail"] else None
            base["notes"] = reading["notes"]
            if not supplied_unit or Decimal(reading["value"]) <= 0:
                preview.ask("weight", "Confirm a positive reading and its unit.", source, record=base["id"])
            if month:
                monthly_records.append((base, source))
            elif base["logged_on"]:
                explicit_days.add(base["logged_on"])
        elif preview.kind == "nutrition":
            values = defaultdict(list)
            for token in MACRO.finditer(rest):
                label = (token["first"] or token["last"]).casefold()
                key = NUTRIENT_KEYS.get(label, "carbohydrate_g" if label.startswith("carb") else "supplied_kcal")
                values[key].append(token["amount"] or token["value"])
            if not values and not inline:
                continue
            for key in ("protein_g", "carbohydrate_g", "fat_g", "supplied_kcal"):
                base[key] = values[key][0] if len(values[key]) == 1 else None
            base["label"] = "Nutrition"
            base["estimated_kcal"] = None
            if any(len(v) > 1 for v in values.values()):
                preview.ask("nutrition_conflict", "Review the repeated quantities for one daily summary.",
                            source, record=base["id"])
            elif base["supplied_kcal"] is None:
                macros = [base["protein_g"], base["carbohydrate_g"], base["fat_g"]]
                if all(value is not None for value in macros):
                    base["estimated_kcal"] = str(sum(Decimal(v) * factor for v, factor in zip(macros, (4, 4, 9))))
                else:
                    preview.ask("missing_nutrition", "Supply calories or all three macros.", source, record=base["id"])
            if base["logged_on"]:
                by_date[base["logged_on"]].append((base, source))
        else:
            reading = MEASUREMENT.fullmatch(rest)
            if not reading:
                continue
            site = reading["site"].strip()
            tail = reading["tail"]
            side_re = r"\b(left|right|both(?: sides)?)\b"
            condition_re = r"\b(flexed|relaxed)\b"
            qualifiers = site + " " + tail
            sided = list(SIDED.finditer(rest))
            site = re.sub(side_re + "|" + condition_re, "", site, flags=re.I).strip(" ()-")
            site = {"arms": "Upper arms", "arm": "Upper arms"}.get(site.casefold(), site)
            base["label"] = site or "Measurement"
            condition = re.search(condition_re, qualifiers, re.I)
            base["condition"] = condition[1].lower() if condition else None
            side = re.search(side_re, qualifiers, re.I)
            if not sided:
                sided = [reading]
            base["readings"] = []
            for value in sided:
                input_unit = value["unit"] or source.unit
                unit = ("cm" if input_unit.lower().startswith(("cm", "centi")) else "in") if input_unit else None
                qualifier = (value.groupdict().get("side") or (side[1] if side else "")).lower()
                base["readings"].append({**measure(value["value"], unit, approximate=bool(value["approx"]),
                                                   basis="explicit" if value["unit"] else "section" if unit else None),
                                         "side": "both" if qualifier.startswith("both") else qualifier or None})
            if (not site or site.casefold() in {"leg", "legs", "limb", "limbs"}
                    or any(not item["unit"] or Decimal(item["value"]) <= 0 for item in base["readings"])):
                preview.ask("measurement", "Confirm an ambiguous site, unit, or circumference.", source,
                            record=base["id"])
        if not base["logged_on"] or base["date_precision"] == "approximate":
            preview.ask("date", "Confirm the date for this reading.", source, record=base["id"])
        if source.disposition != "review":
            source.disposition = "parsed"
        preview.records.append(base)

    for base, source in monthly_records:
        if base["logged_on"] in explicit_days:
            source.disposition, source.reason = "omitted", "An explicitly dated first-day reading takes priority"
            preview.records.remove(base)
            preview.questions = [q for q in preview.questions if q["record"] != base["id"]]
    for records in by_date.values():
        if len(records) > 1:
            for base, source in records:
                preview.ask("daily_summary", "Choose one summary for this date. Values remain separate.",
                            source, record=base["id"], related=tuple(s for _, s in records if s is not source))


def parse_text(kind, text, *, account_unit="lb", override=None, exercise_units=None, occupied_dates=()):
    from workout_import import parse_workouts

    items = inventory(text)
    classify(items)
    mark_structure(items, kind)
    preview = Preview(kind)
    if kind == "workouts":
        parse_workouts(preview, items, exercise_units or {}, override, account_unit)
    else:
        parse_body(preview, items, occupied_dates=occupied_dates)
    return preview.result(items, {"unit": override or account_unit, "basis": "upload" if override else "account"}
                          if kind == "workouts" else None)
