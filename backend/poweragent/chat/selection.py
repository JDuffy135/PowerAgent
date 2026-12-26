"""Turn a question, an optional Trends selection and a previous scope into permitted reads."""
from datetime import date
import re
from urllib.parse import parse_qs
from uuid import UUID

from pydantic import Field

from poweragent.analytics import services as analytics
from poweragent.records.source_editor import Kind, record
from poweragent.search import services as search, wording
from poweragent.training.periods import Input, period_rows, require_row
from poweragent.training.exercises import preferences
from poweragent.chat.dates import BLOCKS, dates, recent, rolling

CHARTS = {"training": analytics.TrainingQuery, "strength": analytics.StrengthQuery,
          "body": analytics.BodyQuery, "annual": analytics.AnnualQuery, "compare": analytics.CompareQuery}
BODY = {"nutrition": r"nutrition|kcal|calories|calorie|macros?|protein|carbs?|carbohydrate|fat intake",
        "bodyweight": r"body ?weight|weigh[- ]?ins?|weigh|weight now|current weight|my weight|latest weight",
        "measurements": r"circumference|measurements?|arm size|waist"}
GEAR = {"elbow_wraps": ("elbow wraps?", "wrapped"), "belt": ("belt", "belted"),
        "straps": ("straps?", "strapped")}


class Source(Input):
    kind: Kind
    id: UUID


class Reference(Input):
    label: str = Field(max_length=500)
    details: list[str] = Field(default_factory=list, max_length=100)
    source: Source | None = None
    query: str | None = Field(None, max_length=4096)
    kind: Kind | None = None
    site: str | None = Field(None, max_length=200)
    measure: str | None = Field(None, max_length=50)


def chart(account, ref):
    """Never fetch a client URL or use client-supplied display text as evidence."""
    if ref.source and not ref.query:
        record(account, ref.source.kind, ref.source.id)
        return {"source": ref.source.model_dump(mode="json"), "tool": ref.source.kind}
    paths = (ref.query or "").split()
    if ref.source or not 1 <= len(paths) <= 2:
        raise ValueError()
    queries = []
    for path in paths:
        route, _, raw = path.partition("?")
        service = route.removeprefix("analytics/")
        if service not in CHARTS or len(paths) > 1 and service != "body":
            raise ValueError()
        values = {key: items if key in ("exercise_id", "period", "purpose", "day", "reps") else items[0]
                  for key, items in parse_qs(raw, strict_parsing=True).items()}
        parsed = CHARTS[service](**values)
        filters = parsed.model_dump(mode="json", exclude_none=True, exclude_defaults=True)
        for key in getattr(parsed, "exercise_id", []):
            search.exercise(account, key)
        for kind in ("block", "phase"):
            for key in ([filters[kind + "_id"]] if kind + "_id" in filters else []) + [
                    p.split(":")[1] for p in filters.get("period", []) if p.startswith(kind + ":")]:
                require_row(period_rows(account, kind + "s"), UUID(key), "Period")
        filters.pop("include_sets", None)
        filters.pop("kind", None)  # The attachment names its record type.
        queries.append(filters)
    result = {"tool": service, "filters": queries[0], "measure": ref.measure}
    if service == "body":
        result.update(tool=ref.kind if ref.kind in BODY else "bodyweight", site=ref.site)
        if len(paths) > 1:
            result["body_ranges"] = queries
    return result


def exercise_label(item):
    return " · ".join(dict.fromkeys(str(item[k]) for k in search.IDENTITY if item.get(k)))


def candidates(account, text, slot, end):
    items = search.library(account)
    found = search.named_exercises(items, text, search.lexemes(account, text))
    matches = found["matches"]
    if slot and not (found["basis"] == "name" and any(
            x["name"].lower() not in ("bench press", "bench", slot) for x in matches)):
        return [items[x["id"]] for x in preferences(account, end) if x["slot"] == slot]
    if not matches and re.search(r"\bholds?\b", text):
        matches = [item for item in items.values() if "hold" in item["words"]]
    if len(matches) > 1:
        preferred = [item for item in matches if item.get("grip") and item["grip"].lower() in text]
        if preferred:
            return preferred
    return matches


def resolve(account, question, anchor, previous, reference, choices, proposal):
    text = question.lower()
    def asks(pattern):
        return bool(re.search(r"\b(?:" + pattern + r")\b", text))

    try:
        interval = dates(text, anchor)
    except (ValueError, OverflowError):
        return {"gap": "Check the calendar dates and order of the range.", "anchor": str(anchor),
                "notes": [], "filters": {}, "tool": "clarify", "detail": False}
    blocks = BLOCKS.search(text)
    slots = [s for s in analytics.SLOTS if asks(s + "s?")]
    multi = len(slots) > 1 or asks(r"three lifts|3 lifts|big three|sbd|competition lifts")
    suggestion = asks(r"try|adjustments?|suggest\w*|recommend\w*|what (?:small )?change|what should|advice|tweak\w*")
    if asks(r"maybe|might|thinking of|considering") and "?" not in text:
        suggestion = False
    investigate = asks(r"why|cause\w*|explain|stall\w*|plateau\w*|carryover|correlat\w*|investigate|helped|declin\w*")
    follow = previous and not reference and (asks(
        r"what about|how about|and|instead|those|that|same|there|them|it|again|just|this time|what else|breakdown"
    ) and (" and " not in text or text.startswith(("and ", "what about", "how about"))) or
        suggestion and not slots or text.startswith(("why?", "why is", "why did", "with ", "without ")))
    base = reference or (previous if follow else {}) or {}
    filters = dict(base.get("filters", {}))
    notes = []
    plan = {"filters": filters, "notes": notes, "detail": asks(r"breakdown|details?|full evidence|every set"),
            "suggest": suggestion, "investigate": investigate, "anchor": anchor.isoformat()}
    if base.get("site"):
        plan["site"] = base["site"]
    if base.get("body_ranges") and not interval:
        plan["body_ranges"] = base["body_ranges"]
    if base.get("source") and not (interval or blocks or slots and follow):
        plan["source"] = base["source"]
    if interval or blocks or asks("all time|all dates"):
        for key in ("first", "last", "period", "phase_id", "block_id"):
            filters.pop(key, None)
    if interval:
        for key, day in zip(("first", "last"), interval):
            if day:
                filters[key] = day.isoformat()
    if blocks and blocks[2] and blocks[2].isdigit() and not 1 <= int(blocks[2]) <= 12:
        plan["gap"] = "Choose between one and twelve blocks for this comparison."
        blocks = None
    if blocks:
        chosen, tied, missing = recent(period_rows(account, "blocks"), anchor, blocks, choices.get("block"))
        if missing:
            notes.append(f"{missing} requested block(s) unavailable.")
        if not chosen and not tied:
            plan["gap"] = "No saved blocks qualify for that period."
        filters["period"] = ["block:" + str(b["id"]) for b in chosen]
    else:
        tied = []
        if not interval and not reference and not follow:
            for kind in ("block", "phase"):
                matches = [p for p in period_rows(account, kind + "s") if asks(re.escape(p["name"].lower()))]
                if matches:
                    selected = [p for p in matches if str(p["id"]) == choices.get("block")]
                    if len(matches) > 1 and len({p["name"].lower() for p in matches}) < len(matches) and not selected:
                        tied = matches
                    filters["period"] = [kind + ":" + str(b["id"]) for b in selected or matches]
    if tied:
        plan["clarify"] = {"field": "block", "question": "Which period should I include?",
                           "options": [{"id": str(b["id"]), "label": f"{b['name']} · {b['starts_on']} to {b['ends_on'] or 'ongoing'}",
                                        "revision": b["revision"]} for b in tied]}

    kind = next((k for k, pattern in BODY.items() if asks(pattern)), None)
    setup = asks(r"set[- ]?up|settings?|chest pad|seat|last time|selector")
    tired = bool(wording.TIREDNESS.search(text))
    search_notes = tired or asks(r"pain|hurt|mentioned?|search|felt|feel|notes?|said|wrote|quote")
    timed = asks(r"holds?|grip strength|duration|seconds?")
    tool = base.get("tool")
    if kind:
        tool = kind
    elif multi:
        tool = "annual"
    elif setup and not timed:
        tool = "recall"
    elif search_notes and not investigate:
        tool = "notes"
    elif asks(r"volume|sessions?|frequency|how often|training days|how many|sets|distance|cardio") or timed:
        tool = "training"
    elif asks(r"e1rm|1rm|estimat\w*|strongest|best|heaviest|single|pr|attempts?|max|double|triple"):
        tool = "strength"
    elif slots and (not tool or tool in BODY or tool == "notes"):
        tool = "strength"
    if asks("last time") and (asks("single|best|heaviest") or search_notes):
        tool = "notes" if search_notes else "strength"
    if slots and investigate and not base and not interval and not blocks and not filters.get("period") and not timed:
        tool = "annual"
    if not tool or tool == "workouts":
        tool = proposal.get("tool", "clarify")
    if tool in BODY and filters.get("period"):
        plan["body_ranges"] = [{p.split(":")[0] + "_id": p.split(":")[1]} for p in filters["period"]
                               if p.startswith(("block:", "phase:"))]
    if filters.get("period") and tool not in BODY and tool != "notes":
        tool = "compare"
    if tool == "compare" and not filters.get("period"):
        tool = "strength"
    if (tool == "annual" or (slots and not filters.get("period") and
                            asks(r"progress|improved?|how was|how did|gain\w*|stall\w*") and
                            asks("year|12 months|annual"))) and not plan.get("source"):
        tool = "annual"
        end = date.fromisoformat(filters.get("last", str(anchor)))
        filters.setdefault("first", str(rolling(end, 12)))
        plan["slots"] = slots or base.get("slots") or list(analytics.SLOTS)
        filters.pop("exercise_id", None)
    if "period" not in filters:
        filters.setdefault("last", str(anchor))
    if tool not in BODY and tool != "annual" and not plan.get("source"):
        inherited = base.get("slots", []) if follow and not slots else []
        if tool == "compare" and len(inherited) > 1:
            filters["exercise_id"] = [str(x["id"]) for x in preferences(account, anchor) if x["slot"] in inherited]
        target = slots or inherited
        matches = candidates(account, text, target[0] if len(target) == 1 else None,
                             date.fromisoformat(filters.get("last", str(anchor))))
        if choices.get("exercise"):
            matches = [x for x in matches if str(x["id"]) == choices["exercise"]]
            if not matches:
                plan["gap"] = "That choice changed. Please ask again."
        if len(matches) > 1 and not plan.get("clarify"):
            plan["clarify"] = {"field": "exercise", "question": "Which exercise did you mean?",
                               "options": [{"id": str(x["id"]), "label": exercise_label(x)} for x in matches]}
        if len(matches) == 1:
            filters["exercise_id"] = [str(matches[0]["id"])]
        if not filters.get("exercise_id") and (tool in ("strength", "recall") or slots):
            plan["gap"] = "No saved exercise matches that selection. Specify its name, machine or grip."
    if len(slots) == 1:
        for field in GEAR:
            if field in filters and field not in analytics.SLOT_EQUIPMENT[slots[0]]:
                filters.pop(field)
                notes.append(f"Dropped the {field.replace('_', ' ')} filter because it doesn't apply to {slots[0]}.")
    for key, (name, positive) in GEAR.items():
        if asks(rf"(?:without|no) (?:an? )?{name}|{key.rstrip('s')}less"):
            filters[key] = "not_used"
        elif asks(rf"with (?:an? )?{name}|{positive}"):
            filters[key] = "used"
    if asks("elbow wraps") and not asks("no elbow wraps|without elbow wraps"):
        filters["elbow_wraps"] = "used"
    if asks("all equipment|any equipment"):
        for key in GEAR:
            filters.pop(key, None)
    if asks("top sets?|backdowns?|warm[- ]?ups?"):
        filters["purpose"] = ["top" if asks("top sets?") else "backdown" if asks("backdowns?") else "warmup"]
    if rating := re.search(r"rpe\s*(?:≥|>=|at least)\s*(\d+(?:\.\d+)?)", text):
        filters["min_rpe"] = rating[1]
    if week := re.search(r"program week (\d+)", text):
        filters["week"] = int(week[1])
    plan.update(tool=tool, timed=timed, latest=asks("last|latest|most recent|current|now"),
                analyst=multi or tool == "annual" or investigate or suggestion or timed or
                (proposal.get("analysis") is True and tool in ("compare", "training", "strength") and not setup),
                topic="fatigue" if tired else "shoulder pain" if "shoulder pain" in text else question[:500])
    if asks("single|singles"):
        plan["metric"] = "heaviest_single"
    elif asks("attempt|attempts"):
        plan["metric"] = "heaviest_attempt"
    elif asks("e1rm|estimat\\w*"):
        plan["metric"] = "estimates"
    elif follow and base.get("metric"):
        plan["metric"] = base["metric"]
    if asks("double|triple") or (reps := re.search(r"\b(\d{1,3}) reps?\b", text)):
        plan["reps"] = 2 if asks("double") else 3 if asks("triple") else int(reps[1])
        plan["exact"] = asks("exact|double|triple")
    if asks(r"predict\w*|write (?:me )?a program|schedule|remind\w*|external research|look up online|generate a program"):
        notes.append("I can review saved training. Predictions, programming, reminders and external research are unavailable.")
    if (asks("edit|delete|correct|update|approve") or text.startswith(("change ", "please change "))) and not suggestion:
        notes.append("Chat is read-only. Open a dated source to edit it, or use Upload to review an import.")
    return plan
