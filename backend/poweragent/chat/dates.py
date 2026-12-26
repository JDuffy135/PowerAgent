"""Inclusive user dates and the host-calendar anchor saved with a question."""
import calendar
from datetime import date, timedelta
import re

DAY = timedelta(days=1)
COUNTS = dict(zip("one two three four five six seven eight nine ten eleven twelve".split(), range(1, 13)))
COUNTS.update(few=3, a=1)
COUNT = "|".join(COUNTS) + r"|\d+"
MONTHS = {name.lower(): i for names in (calendar.month_name, calendar.month_abbr)
          for i, name in enumerate(names) if i}
MONTHS["sept"] = 9
EXPLICIT = re.compile(
    r"\b(?:(\d{4}-\d\d-\d\d)|(" + "|".join(MONTHS) +
    r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?|(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?)\b", re.I)
BLOCKS = re.compile(rf"\b(last|past|recent|this|current|ongoing)(?: (?:a )?({COUNT}))?( completed)? blocks?\b")


def count(word, default=1):
    return int(word) if word and word.isdigit() else COUNTS.get(word, default)


def rolling(last, months):
    year, month = divmod(last.year * 12 + last.month - 1 - months, 12)
    return date(year, month + 1, min(last.day, calendar.monthrange(year, month + 1)[1])) + DAY


def occurrences(month, day, around):
    """Every nearby date a phrase like “Dec 15” could mean. Eight years reach any Feb 29."""
    found = [date(year, month, day) for year in range(around.year - 8, around.year + 9)
             if day <= calendar.monthrange(year, month)[1]] if 1 <= month <= 12 and day else []
    if not found:
        raise ValueError("Check the date.")
    return found


def dates(text, today, *, planned=False):
    text = text.lower()
    ending = re.search(r"\b(through|ending|as of|until)\b", text)
    explicit = []
    for match in EXPLICIT.finditer(text):
        iso, month, day, year, m, d, y = match.groups()
        if iso:
            explicit.append(date.fromisoformat(iso))
        else:
            yr = int(year or y or 0)
            parts = MONTHS[month] if month else int(m), int(day or d)
            explicit.append(date(yr + 2000 if yr < 100 else yr, *parts) if year or y else parts)
    if explicit:
        # “Dec 15” asked in January is in the past. In a range either end can supply the year.
        first, last = explicit[0], explicit[-1]
        if isinstance(first, tuple):
            limit = last if isinstance(last, date) else today
            options = occurrences(*first, limit)
            if planned or ending and len(explicit) == 1:
                first = min(options, key=lambda day: abs(day - limit))
            else:
                first = max(day for day in options if day <= limit)
        if len(explicit) == 1:
            last = first
        elif isinstance(last, tuple):
            last = min(day for day in occurrences(*last, first) if day >= first)
        if len(explicit) == 1 and re.search(r"\b(since|starting|from)\b", text):
            if re.search(r"\b(past year|last 12 months)\b", text):
                return rolling(last, 12), last
            last = today
        if len(explicit) == 1 and ending:
            if re.search(r"\b(past year|last 12 months)\b", text):
                return rolling(last, 12), last
            return None, last
        if first > last:
            raise ValueError("Check the date order.")
        return first, last
    if "yesterday" in text:
        return today - DAY, today - DAY
    monday = today - DAY * today.weekday()
    if re.search(r"\b(last|previous) week\b", text):
        return monday - 7 * DAY, monday - DAY
    if "this week" in text:
        return monday, today
    if re.search(r"\b(last|previous) year\b", text):
        return date(today.year - 1, 1, 1), date(today.year, 1, 1) - DAY
    if "this year" in text:
        return date(today.year, 1, 1), today
    if "last month" in text:
        end = today.replace(day=1) - DAY
        return end.replace(day=1), end
    if "this month" in text:
        return today.replace(day=1), today
    period = re.search(rf"\b(?:last|past|previous|rolling) (?:a )?(?:({COUNT}) )?(day|week|month|year)s?\b", text)
    if period:
        amount = count(period[1])
        if not 1 <= amount <= 1000:
            raise ValueError()
        unit = period[2]
        if unit in ("day", "week"):
            return today - DAY * (amount * (7 if unit == "week" else 1) - 1), today
        return rolling(today, amount * (12 if unit == "year" else 1)), today
    if year := re.search(r"\b(20\d\d)\b", text):
        return date(int(year[1]), 1, 1), min(today, date(int(year[1]), 12, 31))
    if "today" in text:
        return today, today
    return None


def experiment_window(text, discussed, today, blocks):
    """Resolve a saved commitment against the date of the follow-up."""
    start, end = discussed + DAY, today
    explicit = list(EXPLICIT.finditer(text))
    if len(explicit) == 1:
        # A lone start date can be in the future when the choice is made.
        point = dates(explicit[0].group(), discussed, planned=True)[0]
        if re.search(r"\b(through|ending|until)\b", text, re.I):
            end = min(today, point)
        else:
            start = point
    elif interval := dates(text, discussed, planned=True):
        start = interval[0] or start
        end = min(end, interval[1] or today)
    block = None
    if "next block" in text.lower():
        candidates = sorted((b for b in blocks if b["starts_on"] >= start), key=lambda b: b["starts_on"])
        if not candidates or (len(candidates) > 1 and candidates[0]["starts_on"] == candidates[1]["starts_on"]):
            return None
        block = candidates[0]
        start, end = block["starts_on"], min(end, block["ends_on"] or end)
    return start, end, block


def recent(blocks, today, phrase, choice=None):
    """Return selected periods, any material tie and number of missing blocks."""
    n = count(phrase[2], 3 if phrase[0].endswith("blocks") else 1)
    if not 1 <= n <= 12:
        raise ValueError()
    eligible = [b for b in blocks if b["starts_on"] <= today]
    current = [b for b in eligible if not b["ends_on"] or b["ends_on"] >= today]
    finished = sorted((b for b in eligible if b not in current), key=lambda b: b["ends_on"], reverse=True)
    selected = []
    if not phrase[3] and current:
        chosen = next((b for b in current if str(b["id"]) == choice), None)
        if len(current) > 1 and not chosen:
            return [], current, 0
        selected.append(chosen or current[0])
    if phrase[1] not in ("this", "current", "ongoing"):
        slots = n - len(selected)
        if 0 < slots < len(finished) and finished[slots-1]["ends_on"] == finished[slots]["ends_on"]:
            cutoff = finished[slots]["ends_on"]
            tied = [b for b in finished if b["ends_on"] == cutoff]
            chosen = next((b for b in tied if str(b["id"]) == choice), None)
            if not chosen:
                return [], tied, 0
            finished.remove(chosen)
            finished.insert(finished.index(next(b for b in finished if b["ends_on"] == cutoff)), chosen)
        selected.extend(finished[:slots])
    return selected[::-1], [], n - len(selected)
