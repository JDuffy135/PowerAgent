"""Source inventory and deterministic parsing for the four text import tabs."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
import re

KINDS = ("workouts", "nutrition", "bodyweight", "measurements")
NUMBER = r"\d{1,10}(?:\.\d{1,10})?"
WEIGHT_UNIT = r"kg|kgs|kilograms?|lbs?|pounds?"
LENGTH_UNIT = r'inches|inch|in|cm|centimeters?|["″”]'
MONTHS = {name[:3].casefold(): i for i, name in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"), 1)}
MONTH = "|".join(MONTHS)
YEAR = r"(?:19|20)\d{2}"
# Mistyped years such as 0202 or 20226 stay part of the date, so they are questioned instead of dropped.
# After a month and day, a number that could be a quantity counts as a year only where nothing else fits.
WORD_YEAR = (rf"(?:,?\s+(?:{YEAR}(?!\s*(?:k?cal|g|kgs?|lbs?)\b)|0\d{{3}}|20\d{{3}})(?!\d)"
             rf"|,\s+\d{{4}}(?=\s*(?:$|[:(–—-]))|,\s+\d{{3}}(?=\s*:\s*\S))")
DATE = re.compile(
    rf"^(?:date\s*:\s*)?(?:(?P<iso>\d{{4,5}}-\d{{1,2}}-\d{{1,2}}|(?:20|02)\d-\d{{2}}-\d{{2}})"
    rf"|(?P<numeric>\d{{1,2}}/\s*~?\d{{1,2}}(?:/\d{{2,5}})?)"
    rf"|(?P<words>(?:{MONTH})[a-z]*\.?\s+~?\d{{1,2}}(?:st|nd|rd|th)?{WORD_YEAR}?))"
    rf"(?![\w./])", re.I)
SECTION = re.compile(
    rf"^(?:(?P<year>{YEAR})\s+)?"
    r"(?P<label>(?:monthly )?(?:body ?weights?|weigh[- ]ins?)(?: tracking| log| history)?|"
    r"(?:limb|body) measurements?|circumferences?|measurements?|"
    r"nutrition(?: summaries| log)?|daily macros|"
    r"workouts?(?: log)?|(?:lifting|training)(?: log| notes)?)"
    rf"(?:\s+(?P<trailing_year>{YEAR}))?"
    rf"(?:\s*\(?(?:in\s+)?(?P<unit>{WEIGHT_UNIT}|{LENGTH_UNIT})(?:\s*,[^()]*)?\)?)?\s*:?\s*$", re.I)
# A log can open with the span it covers. That line is not a session.
SPAN = re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4}\s*[-–—]\s*[\d?]{1,2}/[\d?]{1,2}/[\d?]{2,4}$")
LINK = re.compile(r"^https?://\S+(?:\s*\([^()]*\))?$", re.I)
NEARBY = 120
INLINE_LABEL = r"body ?weight|weigh[- ]in|nutrition|macros|(?:limb )?measurements?"
INLINE_KIND = re.compile(rf"^({INLINE_LABEL})\s*:\s*", re.I)
LABEL_FIRST = re.compile(rf"^({INLINE_LABEL})\s+(?=\S)", re.I)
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
    value = raw.strip().strip("*#=_").strip()
    return re.sub(r"^[-•–](?:\s+|$)", "", value).strip("[]").strip()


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


def source_date(value, source):
    """Read a date in the context of its passage and note when the upload's import year completed it."""
    dated, rest = date_prefix(value, source.year)
    if dated and dated["logged_on"] and source.import_year and not written_date(dated["original_date"])[0]:
        dated["year_from_import"] = True
    return dated, rest


def date_first(value):
    """Read "Bodyweight Jan 1: 191 lb" as "Jan 1 Bodyweight: 191 lb"."""
    label = LABEL_FIRST.match(value)
    dated = label and DATE.match(value[label.end():])
    if not dated or value[label.end() + dated.end():].lstrip()[:1] != ":":
        return value
    return f"{dated[0]} {label[1]}{value[label.end() + dated.end():]}"


def make_date(year, month, day):
    if not year:
        return None
    year = int(year) + (2000 if len(str(year)) <= 2 else 0)
    if not re.fullmatch(YEAR, str(year)):
        return None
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
    title_year: int | None = None
    # The year came from the lifter's setting for this upload, not from the file.
    import_year: bool = False
    inferred: bool = False
    # Why the date needs review, with the likeliest date when the file or the calendar suggests one.
    date_check: dict | None = None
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


TRAINING = re.compile(r"\b(?:workout|block\s*\d+|week\s*\d+|unprogrammed|bike ride|"
                      r"lift(?:ing)? session|training day)\b", re.I)
TRAINING_FIELD = re.compile(r"^(?:reps?|duration|time|distance|sets?)\s*:", re.I)


def trains(items, i, rest):
    """A date with lifting fields nearby starts a workout, whatever came before it."""
    if TRAINING.search(rest):
        return True
    for candidate in items[i + 1:i + 13]:
        if date_prefix(candidate.text)[0] or SECTION.fullmatch(candidate.text):
            return False
        if TRAINING_FIELD.match(candidate.text):
            return True
    return False


def reads_as(kind, value):
    """Whether text after a date is clearly an entry of this type."""
    if kind == "bodyweight":
        value = re.sub(r"\s*\[[^\]]*\]?\s*$", "", value)
        if month := MONTHLY.match(value):
            value = value[month.end():]
        return bool(BODY_WEIGHT.fullmatch(value)) and not NOT_A_READING.search(value)
    if kind == "nutrition":
        return bool(MACRO.search(value))
    reading = MEASUREMENT.fullmatch(value)
    return bool(reading and reading["unit"])


def unlabeled(items, selected):
    """Return how far the selected tab decides the type of a file without any section heading.

    "all" covers every dated line. "entries" covers only readable ones, because the file also holds workouts.
    """
    if selected == "workouts" or any(SECTION.fullmatch(item.text) for item in items):
        return None
    readable = workouts = False
    for i, item in enumerate(items):
        dated, rest = date_prefix(item.text)
        if TRAINING_FIELD.match(item.text) or dated and TRAINING.search(rest):
            workouts = True
        elif not INLINE_KIND.match(rest) and reads_as(selected, rest):
            readable = True
    return ("entries" if workouts else "all") if readable else None


def classify(items, selected="workouts", import_year=None):
    kind = None
    year = unit = title = None
    tab = unlabeled(items, selected)
    for i, item in enumerate(items):
        value = item.text
        if section := SECTION.fullmatch(value):
            kind = kind_for(section["label"])
            year = section["year"] or section["trailing_year"]
            unit = section["unit"]
            item.marker = True
            if i == 0 and kind == "workouts":
                # A title names the log. Its first sessions can belong to the previous year.
                title, year = year, None
        elif re.fullmatch(YEAR, value):
            year = value
            item.marker = True
        elif value.startswith(("- [ ]", "☐")) and not value[5:].strip():
            pass
        else:
            if kind != "workouts":
                value = date_first(value)
            dated, rest = date_prefix(value, year)
            entry = not INLINE_KIND.match(rest)
            if tab and entry and (dated or kind is None):
                # Without headings, the selected tab names the type of every date that is not a workout.
                following = items[i + 1].text if i + 1 < len(items) else ""
                reads = reads_as(selected, rest) or dated and not rest and reads_as(selected, following)
                if dated and trains(items, i, rest):
                    kind = "workouts"
                elif reads or dated and tab == "all":
                    kind = selected
            elif dated and kind != "workouts" and entry and trains(items, i, rest):
                kind, year, unit = "workouts", None, None
            if kind is None and dated and entry:
                kind = "workouts"
        item.context, item.year, item.unit, item.title_year = kind, year, unit, title
        # Explicit inline labels are local to the passage. A workout note remains a workout note.
        if kind != "workouts" or item.column > 1:
            _, rest = date_prefix(value, year)
            if match := INLINE_KIND.match(rest):
                item.context = kind_for(match[1])
        # A year on the date or in a heading is closer evidence. A log title is not.
        if import_year and not item.year:
            item.year, item.import_year = import_year, True


def mark_structure(items, kind):
    for item in items:
        if item.context is not None and item.context != kind:
            item.disposition = "outside"
        elif item.context is None and kind != "workouts":
            item.disposition = "outside"
        elif item.marker:
            item.disposition, item.reason = "omitted", "Section or year heading"
        elif SPAN.fullmatch(item.text):
            item.disposition, item.reason = "omitted", "Dates covered by the log"
        elif LINK.fullmatch(item.text):
            item.disposition, item.reason = "omitted", "Web link"
        elif not item.text or re.fullmatch(r"[-–—=*#_>\s]+|[-*]\s*\[\s*\]", item.text):
            item.disposition, item.reason = "omitted", "Divider or empty checklist"


def written_date(original):
    """Return the year as typed, if any, with the month and day."""
    label = re.sub(r"^date\s*:\s*", "", original, flags=re.I)
    numbers = re.findall(r"\d+", label)
    if named := MONTHS.get(label[:3].casefold()):
        return next(iter(numbers[1:]), None), named, numbers[0]
    if re.match(r"\d+-", label):
        return tuple(numbers)
    return next(iter(numbers[2:]), None), *numbers[:2]


@dataclass
class Head:
    """A dated line of the selected type, in file order."""
    item: Passage
    known: date | None
    year: str | None
    month: int | str
    day: int | str


def dated_heads(items, kind):
    heads = []
    for item in items:
        if item.disposition != "unrecognized" or item.context != kind:
            continue
        value = item.text if kind == "workouts" else date_first(item.text)
        dated, rest = date_prefix(value, item.year)
        if not dated and kind != "workouts" and (inline := INLINE_KIND.match(rest)):
            dated, rest = date_prefix(rest[inline.end():], item.year)
        if dated:
            parts = written_date(dated["original_date"])
            known = dated["logged_on"]
        elif kind == "bodyweight" and (month := MONTHLY.match(rest)):
            parts = month["year"], MONTHS[month["month"][:3].casefold()], 1
            known = make_date(month["year"] or item.year or item.title_year, *parts[1:])
        else:
            continue
        heads.append(Head(item, known and date.fromisoformat(known), *parts))
    return heads


def distance(a, b):
    return abs(a - b).days


def beside(heads, i, step, skip=lambda head: False):
    i += step
    while 0 <= i < len(heads):
        head = heads[i]
        if head.known and not head.item.date_check and not skip(head):
            return head.known
        i += step


def flag_years(heads, today):
    """Mark written years that cannot be right, or that break an otherwise close run of dates."""
    for head in heads:
        if head.year and not head.known and not make_date(head.year, 1, 1):
            head.item.date_check = {"reason": "year"}
        elif head.known and head.known > today + timedelta(days=1):
            head.item.date_check = {"reason": "future"}
    stray = []
    for i, head in enumerate(heads):
        if not head.year or not head.known or head.item.date_check:
            continue
        # A few neighbors can share the mistake, as happens in early January.
        near = [beside(heads, i, step, lambda other: distance(other.known, head.known) <= NEARBY) for step in (-1, 1)]
        if all(near) and distance(*near) <= NEARBY and all(distance(head.known, d) > NEARBY for d in near):
            moved = suggested_date(head, near, today)
            if moved and all(distance(moved, d) <= NEARBY for d in near):
                stray.append(i)
    runs = []
    for i in stray:
        if runs and runs[-1][-1] == i - 1:
            runs[-1].append(i)
        else:
            runs.append([i])
    for run in runs:
        if len(run) <= 3:
            for i in run:
                heads[i].item.date_check = {"reason": "far"}


def suggested_date(head, near, today):
    """The same month and day in the year closest to the neighboring dates, never in the future."""
    near = [d for d in near if d]
    years = {d.year + step for d in near for step in (-1, 0, 1)} if near else (
        [int(head.item.year)] if head.item.year else range(today.year, today.year - 9, -1))
    options = [date.fromisoformat(d) for year in years if (d := make_date(year, head.month, head.day))]
    options = [d for d in options if d <= today]
    return min(options, key=lambda d: sum(distance(d, other) for other in near or [today]), default=None)


def suggest_dates(heads, today):
    """Offer a date wherever the year is missing or doubtful. The lifter always decides."""
    for i, head in enumerate(heads):
        check = head.item.date_check
        if head.item.inferred or not check and (head.known or head.year):
            continue
        near = [beside(heads, i, step) for step in (-1, 1)]
        found = suggested_date(head, near, today)
        if not check and not found:
            continue
        head.item.date_check = {"reason": "missing", **(check or {}), "nearby": any(near),
                                "suggested": found.isoformat() if found else None}


def infer_years(heads, today):
    """Give an undated year to session headings from their dated neighbors.

    Explicit years anchor both directions. Each heading takes the year closest to the session
    beside it, so newest-first and oldest-first logs both work. Disagreement, long gaps and
    future dates stay without a year and are asked about.
    """
    heads = [(head.item, None if head.item.date_check else head.known, head.month, head.day) for head in heads]
    if all(known for _, known, _, _ in heads):
        return

    def walk(rows, start=None):
        previous, found = start, {}
        for item, known, month, day in rows:
            if not known and previous:
                options = [date.fromisoformat(d) for year in range(previous.year - 1, previous.year + 2)
                           if (d := make_date(year, month, day))]
                near = min(options, key=lambda d: abs(d - previous), default=None)
                known = near if near and abs(near - previous).days <= NEARBY else None
                if known:
                    found[item.id] = known
            previous = known or previous
        return found

    title = next((item.title_year for item, *_ in heads if item.title_year), None)
    if any(known for _, known, _, _ in heads):
        down, up = walk(heads), walk(heads[::-1])
        years = {d.year for d in (*down.values(), *up.values(), *(known for _, known, _, _ in heads if known))}
        if title and int(title) not in years:
            return
        result = {key: down.get(key) or up.get(key) for key in down | up
                  if key not in down or key not in up or down[key] == up[key]}
    elif title:
        first = make_date(title, *heads[0][2:])
        result = walk(heads, date.fromisoformat(first)) if first else {}
        # Without an explicit year a log that crosses New Year has no fixed point.
        if any(d.year != int(title) for d in result.values()):
            return
    else:
        return
    for item, known, _, _ in heads:
        value = result.get(item.id)
        if not known and not item.date_check and value and value <= today:
            item.year, item.inferred = value.year, True


def measure(value, unit, *, approximate=False, basis="explicit"):
    return {"value": value, "unit": unit, "approximate": approximate, "basis": basis}


BODY_WEIGHT = re.compile(
    rf"^\s*(?P<approx>[~≈]?)(?P<value>{NUMBER})\s*(?P<unit>{WEIGHT_UNIT})?(?![\w.])"
    r"(?P<tail>\s*(?:\([+-][^()]*\))?\s*(?:@\s*\d{1,2}:\d{2}(?::\d{2})?\s*)?)"
    r"(?:\s*[-–—]\s*(?P<notes>.+))?\s*$", re.I)
MONTHLY = re.compile(rf"^(?P<month>{MONTH})[a-z]*\.?(?:\s+(?P<year>\d{{3,5}}))?\s*[:=]\s*", re.I)
NOT_A_READING = re.compile(r"\b(goal|target|guess|peak|estimated)\b", re.I)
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
    today = date.today().isoformat()
    monthly_records = []
    by_date = defaultdict(list)
    for source in items:
        if source.disposition == "omitted" and source.marker:
            current_date = current_header = None
        if source.disposition != "unrecognized":
            continue
        dated, rest = source_date(date_first(source.text), source)
        if dated is not None:
            current_date, current_header = dated, source
            if not rest:
                source.disposition = "parsed"
                continue
        inline = INLINE_KIND.match(rest)
        if inline:
            rest = rest[inline.end():]
            if not dated and (inline_date := source_date(rest, source))[0]:
                current_date, rest = inline_date
                current_header = source
        effective_date = current_date
        month = MONTHLY.match(rest) if preview.kind == "bodyweight" else None
        if month:
            first = make_date(month["year"] or source.year or source.title_year,
                              MONTHS[month["month"][:3].casefold()], 1)
            if first and not (month["year"] or source.year) and first > today:
                first = None
            effective_date = {"logged_on": first,
                              "original_date": month[0].rstrip(": ="), "date_precision": "month",
                              "day_defaulted": True}
            if first and source.import_year and not month["year"]:
                effective_date["year_from_import"] = True
            rest = rest[month.end():]
        base = {**(effective_date or {"logged_on": None, "date_precision": None}),
                "id": source.id, "sources": [source.id], "label": None}
        if effective_date and (check := (source if month else current_header).date_check):
            base["date_check"] = check
        if not month and current_header and current_header is not source:
            base["sources"].insert(0, current_header.id)
        if preview.kind == "bodyweight":
            comment = re.search(r"\s*\[([^\]]*)\]?\s*$", rest)
            if comment:
                rest = rest[:comment.start()]
            if NOT_A_READING.search(rest):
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
            base["notes"] = reading["notes"] or (comment and comment[1].strip()) or None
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
        if not base["logged_on"] or base["date_precision"] == "approximate" or base.get("date_check"):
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


def parse_text(kind, text, *, account_unit="lb", override=None, exercise_units=None, occupied_dates=(),
               import_year=None):
    from poweragent.imports.workouts import parse_workouts

    items = inventory(text)
    classify(items, kind, import_year)
    mark_structure(items, kind)
    heads, today = dated_heads(items, kind), date.today()
    flag_years(heads, today)
    if kind == "workouts":
        infer_years(heads, today)
    suggest_dates(heads, today)
    preview = Preview(kind)
    if kind == "workouts":
        parse_workouts(preview, items, exercise_units or {}, override, account_unit)
    else:
        parse_body(preview, items, occupied_dates=occupied_dates)
    result = preview.result(items, {"unit": override or account_unit, "basis": "upload" if override else "account"}
                            if kind == "workouts" else None)
    return {**result, "import_year": import_year}
