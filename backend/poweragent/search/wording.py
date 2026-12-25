"""Text rules for search. Offsets always refer to the note exactly as saved."""
import re

PASSAGE = 100
OVERLAP = 40
# Training notes run on with dashes, commas and asides more often than full stops.
PIECE = re.compile(r".+?(?:[.!?;,)]+(?=\s|$)|\s-+\s|\s(?=\()|\n+|$)", re.S)
WORD = re.compile(r"\w+(?:['’]\w+)*")
QUOTED = re.compile(r'["“”]([^"“”]*)["“”]')
SPACES = re.compile(r"\s+")

# Lifters describe tiredness in many everyday words that share no root.
TIREDNESS = re.compile(
    r"\b(?:fatigu\w*|tired\w*|exhaust\w*|worn[\s-]+out|asleep|sleep(?:y|ier|iness)|drained|wiped(?:[\s-]+out)?"
    r"|letharg\w*|sluggish\w*|run[\s-]?down|beat[\s-]up|no energy|low energy)\b", re.I)

BREAK = re.compile(r"[.;:!?\n()]|\s-+\s|\b(?:but|however|although|though|yet|except|because|since|so|then|just|only)\b", re.I)
DENIAL = re.compile(
    r"\b(?:no|not|never|without|none|zero|cannot|(?:is|are|was|were|do|does|did|has|have|had|ca|could|would|should|wo)n['’]?t)\b", re.I)
DENIED_AFTER = re.compile(r"[\s-]*free\b", re.I)
DENIAL_REACH = 5


def passages(text):
    """Short overlapping spans, so one remark in a long note keeps its own meaning."""
    pieces = []
    for match in PIECE.finditer(text):
        start, end = match.span()
        while end - start > PASSAGE:
            cut = text.rfind(" ", start + 1, start + PASSAGE)
            cut = cut if cut > 0 else start + PASSAGE
            pieces.append((start, cut))
            start = cut
        pieces.append((start, end))
    spans = []
    first = 0
    while first < len(pieces):
        after = first + 1
        while after < len(pieces) and pieces[after][1] - pieces[first][0] <= PASSAGE:
            after += 1
        start, end = pieces[first][0], pieces[after - 1][1]
        inside = text[start:end]
        if re.search(r"\w", inside):
            spans.append((start + len(inside) - len(inside.lstrip()), end - len(inside) + len(inside.rstrip())))
        if after == len(pieces):
            break
        back = after
        while back > first + 1 and pieces[after - 1][1] - pieces[back - 1][0] <= OVERLAP:
            back -= 1
        first = back
    return spans


def parse(query):
    """Return quoted phrases and the remaining words of a search."""
    phrases = [phrase.strip() for phrase in QUOTED.findall(query)]
    return [phrase for phrase in phrases if phrase], QUOTED.sub(" ", query).strip()


def phrase_pattern(phrase):
    """Match the exact wording. Letter case, line breaks and apostrophe style may differ."""
    words = [re.sub("['’]", "['’]", re.escape(word)) for word in SPACES.split(phrase)]
    before = r"(?<!\w)" if re.match(r"\w", phrase) else ""
    after = r"(?!\w)" if re.search(r"\w$", phrase) else ""
    return re.compile(before + r"\s+".join(words) + after, re.I)


def denied(text, start, end):
    """Whether the wording around one matched term denies it, as in “no shoulder pain”."""
    if DENIED_AFTER.match(text, end):
        return True
    breaks = [match.end() for match in BREAK.finditer(text, 0, start)]
    clause = text[breaks[-1] if breaks else 0:start]
    if "," in clause:
        # A comma ends the denial unless it separates items of the denied list.
        head, tail = clause.rsplit(",", 1)
        if not re.match(r"\s*(?:or|nor)\b", tail, re.I):
            clause = tail
        else:
            clause = head + tail
    cues = [match.end() for match in DENIAL.finditer(clause)]
    return bool(cues) and len(WORD.findall(clause, cues[-1])) < DENIAL_REACH


def excerpt(text, start, end, limit=280):
    """A readable span around the best match, cut at word boundaries."""
    if len(text) <= limit:
        return 0, len(text)
    spare = max(0, limit - (end - start)) // 2
    left = max(0, min(start - spare, len(text) - limit))
    right = min(len(text), max(end, left + limit))
    if left:
        space = text.find(" ", left, start)
        left = space + 1 if space >= 0 else left
    if right < len(text):
        space = text.rfind(" ", end, right)
        right = space if space >= 0 else right
    return left, right


def same_wording(text):
    return SPACES.sub(" ", text).strip().casefold()
