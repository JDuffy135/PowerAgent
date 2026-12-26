"""Find ratings (RPE and reps in reserve) in workout text. Every one is a proposal until the lifter accepts it."""
from dataclasses import dataclass
from decimal import Decimal
import re

from poweragent.imports.text import normalized_key

NUM = r"(?:\d{1,3}(?:\.\d{1,2})?|\.\d{1,2})"
QUALIFIERS = {
    "<": r"<|less than|under|below", ">": r">|more than|over|above", "<=": r"<=|≤|at most|up to",
    ">=": r">=|≥|at least", "~": r"~|≈|about|around|approximately|approx\.?|roughly|maybe|probably|nearly|almost|like",
}
QUALIFIER = "|".join(QUALIFIERS[key] for key in ("<=", ">=", "<", ">", "~"))
# A range is tight, or joined by a word: "8-9", "8 to 9", "1 maybe 2".
VALUE = rf"(?P<low>{NUM})(?:(?:[-–—/]|\s+(?:to|or|maybe)\s+)(?P<high>{NUM}))?"
END = r"(?!\d|\.\d|\s*%)"
LINK = r"\s*(?:was|of|is|felt|[:=@])?\s*"
RESERVE = r"(?:RIR\b|(?:more\s+)?reps?\s+(?:left\s+)?in\s+(?:reserve|the\s+tank)|(?:left\s+)?in\s+the\s+tank)"
MENTIONS = [(scale, re.compile(pattern, re.I)) for scale, pattern in (
    ("RPE", rf"(?:(?P<before>{QUALIFIER})\s*(?:an?\s+)?)?\bRPE{LINK}(?:(?P<after>{QUALIFIER})\s*)?{VALUE}"
            rf"(?P<tail>\+|\s?ish\b)?{END}"),
    ("RIR", rf"\bRIR{LINK}(?:(?P<before>{QUALIFIER})\s*)?{VALUE}(?P<tail>\+|\s?ish\b)?{END}"),
    ("RPE", rf"(?:(?P<before>{QUALIFIER})\s*)?(?<![\d.]){VALUE}(?P<tail>\+|\s?ish)?\s*RPE\b(?!\s*[:=@]?\s*\d)"),
    ("RIR", rf"(?:(?P<before>{QUALIFIER})\s*)?(?<![\d.]){VALUE}(?P<tail>\+|\s?ish)?\s*{RESERVE}(?!\s*[:=@]?\s*\d)"),
)]
BESIDE = re.compile(rf"@\s*(?P<before>[~≈<>≤≥]=?)?\s*{VALUE}(?P<tail>\+)?\s*$", re.I)
ONE = rf"(?:[~≈<>≤≥]=?\s*)?{NUM}(?:[-–—]{NUM})?\+?|N/?A|-"
LIST = re.compile(rf"\b(?P<scale>RPE|RIR)s?{LINK}(?P<items>(?:{ONE})(?:\s*[,/]\s*(?:{ONE}))+)(?=\s*(?:[.;\n,]|$))", re.I)
SINGLE = re.compile(rf"(?P<before>[~≈<>≤≥]=?)?\s*{VALUE}(?P<tail>\+)?", re.I)
FIELD = re.compile(r"^(?:RPE|RIR)s?\s*[:=]\s*\S", re.I)
# A prescription, another day's rating or a denial says nothing about these sets.
ELSEWHERE = re.compile(
    r"\b(?:target\w*|goal|aim\w*|plan(?:ned|ning)?|prescribed|supposed|should|want(?:ed)?|programmed|scheduled|cap(?:ped)?|"
    r"(?:last|next|previous) (?:time|week|session|workout|block|month)|previously|yesterday|usually|normally|not)\b|n['’]t\b", re.I)
ORDINALS = {word: n for n, words in enumerate((("first", "1st"), ("second", "2nd"), ("third", "3rd"), ("fourth", "4th"),
                                               ("fifth", "5th"), ("sixth", "6th")), 1) for word in words}
COUNTS = {"two": 2, "three": 3, "four": 4, "five": 5}
SEVERAL = re.compile(r"\b(?P<end>first|last|final)\s+(?P<count>\d|two|three|four|five)\s+(?:sets?\b)?", re.I)
NTH = re.compile(r"\b(?P<nth>first|second|third|fourth|fifth|sixth|\d(?:st|nd|rd|th))\s+(?:set|one)\b|"
                 r"\bsets?\s+(?P<from>\d{1,2})(?:\s*(?P<join>-|–|to|and|&)\s*(?P<to>\d{1,2}))?\b", re.I)


@dataclass
class Row:
    """A performed set the rating could describe."""
    member: int
    position: int
    load: str | None


def number(value):
    return format(value.normalize(), "f")


def rating(scale, match):
    """Return the RPE for one match, or None when it is not a rating from 0 to 10."""
    groups = match.groupdict()
    low = Decimal(groups["low"])
    high = Decimal(groups["high"]) if groups.get("high") else None
    words = " ".join((groups.get("before") or groups.get("after") or "").lower().split())
    sign = next((key for key, pattern in QUALIFIERS.items() if words and re.fullmatch(pattern, words)), "")
    tail = (groups.get("tail") or "").strip().lower()
    sign = {"+": ">=", "ish": "~"}.get(tail, sign)
    if scale.upper() == "RIR":
        low, high = (10 - high, 10 - low) if high is not None else (10 - low, None)
        if high is not None and high < low:
            low, high = high, low
        sign = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}.get(sign, sign)
    if not 0 <= low <= 10 or high is not None and not low < high <= 10:
        return None
    if high is not None:
        # A range already states its own uncertainty.
        return f"{number(low)}–{number(high)}"
    if sign == "<" and low == 0 or sign == ">" and low == 10:
        return None
    return {"<=": "≤", ">=": "≥"}.get(sign, sign) + number(low)


def split_rating(token):
    """Separate "5 @8" or "5 (2 RIR)" into the result and its rating."""
    for scale, pattern in (*MENTIONS, ("RPE", BESIDE)):
        for match in pattern.finditer(token):
            if match.start() and not token[match.end():].strip(" )") and (value := rating(scale, match)):
                result = token[:match.start()].rstrip(" @(,")
                if result:
                    return result, value
    return token, None


def clauses(text):
    """Yield clause bounds with the sentence each belongs to. A decimal point or "approx." ends nothing."""
    start = sentence = 0
    for match in re.finditer(r"[;\n]|\.(?!\d)(?<!approx\.)|,|\s+(?:but|then|and then)\s+|$", text, re.I):
        yield start, match.end(), sentence
        start = match.end()
        sentence += match[0].strip() in {";", ".", ""}


def indicated(text, rows):
    """Return the sets a clause names, or None when it names none of them."""
    positions = sorted({row.position for row in rows})
    if re.search(r"\b(?:all|every|each|both)\b[^,]*\b(?:sets?|\d)\b|\bacross\b|\bthroughout\b", text, re.I):
        return positions
    if match := SEVERAL.search(text):
        count = COUNTS.get(match["count"].lower()) or int(match["count"])
        return positions[:count] if match["end"].lower() == "first" else positions[-count:]
    if match := NTH.search(text):
        if match["nth"]:
            word = match["nth"].lower()
            wanted = [ORDINALS.get(word) or int(word[0])]
        else:
            first, last = int(match["from"]), int(match["to"] or match["from"])
            wanted = [first, last] if match["join"] in {"and", "&"} else range(first, last + 1)
        return [n for n in positions if n in wanted] or None
    if re.search(r"\b(?:last|final)\b", text, re.I):
        return positions[-1:]
    if re.search(r"\bfirst\b(?! time)", text, re.I):
        return positions[:1]
    # A stated load names its sets when every listed exercise agrees on them.
    if len({row.member for row in rows}) > 1:
        return None
    loads = {row.position: Decimal(row.load) for row in rows if row.load}
    stated = {Decimal(value) for value in re.findall(NUM, text)}
    if found := [n for n, load in loads.items() if load in stated and load > 0]:
        return found
    if len(loads) == len(rows) and len(set(loads.values())) > 1:
        top = max(loads.values())
        heaviest = [n for n, load in loads.items() if load == top]
        if re.search(r"\btop (?:set|single|double|triple)\b", text, re.I) and len(heaviest) == 1:
            return heaviest
        if re.search(r"\bback[- ]?(?:offs?|downs?)\b", text, re.I):
            return [n for n in loads if n not in heaviest]
    return None


def listed(match, rows, paired):
    """Read "RPE 8, 8.5, 9" as one rating per set. Return None when the numbers do not line up."""
    text = match["items"]
    members = sorted({row.member for row in rows})
    positions = sorted({row.position for row in rows})
    groups = [part.strip() for part in text.split(",")]
    if not paired and "," not in text:
        groups = [part.strip() for part in text.split("/")]
    if len(groups) != len(positions):
        return None
    found = []
    for position, group in zip(positions, groups):
        parts = [part.strip() for part in group.split("/")] if paired and group.upper() != "N/A" else [group]
        if len(parts) not in {1, len(members)}:
            return None
        for member, part in zip(members, parts * len(members) if len(parts) == 1 else parts):
            if re.fullmatch(r"N/?A|-", part, re.I):
                continue
            single = SINGLE.fullmatch(part)
            value = single and rating(match["scale"], single)
            if not value:
                return None
            found.append(dict(member=member, position=position, rpe=value))
    return found


def scan(text, rows, titles):
    """Return ratings tied to named sets, then ratings whose sets the text does not say."""
    known, open_ = [], []
    if not rows:
        return known, open_
    paired = len({row.member for row in rows}) > 1
    spans = list(clauses(text))
    used = []

    def clause(position):
        return next(i for i, (start, end, _) in enumerate(spans) if start <= position < end or end == len(text))

    def outside(match):
        return any(match.start() < end and match.end() > start for start, end in used)

    for match in LIST.finditer(text):
        first = clause(match.start())
        if ELSEWHERE.search(text[spans[first][0]:match.end()]):
            used.append(match.span())
        elif found := listed(match, rows, paired):
            used.append(match.span())
            known.extend(dict(item, words=match[0]) for item in found)
        elif "," in match["items"]:
            used.append(match.span())
            open_.append(dict(rpe=None, words=match[0], positions=None))
    for scale, pattern in MENTIONS:
        for match in pattern.finditer(text):
            if outside(match):
                continue
            used.append(match.span())
            value = rating(scale, match)
            index = clause(match.start())
            start, end, sentence = spans[index]
            end = max(end, match.end())
            if not value or ELSEWHERE.search(text[start:end]):
                continue
            others = [m.end() for _, p in MENTIONS for m in p.finditer(text, start, end)
                      if m.end() <= match.start() or m.start() >= match.end()]
            # With two ratings in one clause, only the words leading up to each belong to it.
            around = (text[max([start, *(n for n in others if n <= match.start())]):match.start()] if others else
                      text[start:match.start()] + " " + text[match.end():end])
            positions = indicated(around, rows)
            if positions is None and index and spans[index - 1][2] == sentence:
                # "Last set was tough, RPE 9" names the set one clause earlier.
                before = text[spans[index - 1][0]:spans[index - 1][1]]
                if not ELSEWHERE.search(before) and not any(p.search(before) for _, p in MENTIONS):
                    positions = indicated(before, rows)
                    around = before + around
            if positions is None and len({row.position for row in rows}) == 1:
                positions = [rows[0].position]
            named = [n for n, title in enumerate(titles, 1) if normalized_key(title) in normalized_key(around)]
            members = {row.member for row in rows}
            if positions and (len(members) == 1 or len(named) == 1):
                known.extend(dict(member=row.member, position=row.position, rpe=value, words=match[0])
                             for row in rows if row.position in positions and (len(members) == 1 or row.member == named[0]))
            else:
                open_.append(dict(rpe=value, words=match[0], positions=positions))
    return known, open_
