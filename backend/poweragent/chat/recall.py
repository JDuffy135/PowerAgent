"""Separate discussion, intent and measured follow-through."""
from datetime import timedelta
import re

from poweragent.analytics import services as analytics
from poweragent.chat import evidence, memory
from poweragent.chat.dates import experiment_window, DAY
from poweragent.training.exercises import preferences
from poweragent.training.periods import period_rows, rows


def intent(account, question, anchor):
    text = question.lower()
    kind = memory.classify(account, text)
    experiment = re.search(r"\b(accessor\w*|experiment|change|pushdowns?|we discussed|our plan|that decision)\b", text)
    outcome = re.search(r"\b(help\w*|work(?:ed)?|improv\w*|effect\w*|impact|results?|follow.through|pay off|made a difference)\b", text)
    history = re.search(r"\b(remember\w*|decid\w*|decision\w*|discuss\w*|prefer(?:ences?)?|conclusions?|hypothes[ie]s|"
                        r"interpretation\w*|agreed?|earlier chat|past conversation|saved memor\w*|what did (?:we|i) (?:say|choose|plan))\b", text)
    if kind:
        tool = "capture"
    elif experiment and outcome and not re.search(r"\b(should|could|might|would|try|suggest)\b", text):
        tool = "experiment"
    elif history and not re.search(r"\b(setup|settings?|pad|seat|cue)\b", text):
        tool = "history"
    else:
        return
    return dict(tool=tool, filters={}, anchor=str(anchor), detail=False, notes=[], topic=question[:500],
                analyst=tool == "experiment", investigate=False, timed=False, suggest=False)


def link(item):
    return evidence.citation("memories", item, item["discussed"])


def describe(e, item, detail=False):
    label = item["kind"].capitalize()
    if item["status"] == "historical":
        label = "Earlier " + label.lower() + " · no longer current"
    if item["status"] == "needs_review":
        label = "Historical interpretation · Needs review"
    e.add(f"{label} · {item['origin']} · {item['statement']}", [link(item), *item["messages"]], detail=detail)


def discussions(e):
    # Only original suggestions can be recalled as suggestions. A reply quoting
    # another conversation is never searched for a new decision or hypothesis.
    return rows(e.account, """SELECT id,anchor,conversation_id,question,reply FROM chat_requests
        WHERE user_id=%s AND NOT excluded AND status='complete'
        AND plan->>'tool' NOT IN ('capture','history','experiment')
        AND (plan->>'suggest'='true' OR plan->>'investigate'='true')
        ORDER BY submitted DESC""")


def topics(text):
    return set(re.findall(r"\b[a-z]{4,}\b", text.lower())) - set(
        "that what when where were this have from about saved remember earlier with your decision discussed".split())


def history(e):
    text = e.plan["topic"]
    e.tools.append("memory")
    items = memory.memories(e.account)
    if e.plan["tool"] == "capture":
        kind = memory.classify(e.account, text)
        if kind == "abandon":
            e.add("I’ll treat a matching decision as historical. Training records are unchanged.")
        else:
            e.add("Saved your " + kind + ". This records intent only. Training history is unchanged.")
        return
    experiment = e.plan["tool"] == "experiment"
    for earlier in discussions(e):
        question = earlier["question"]
        if not (topics(question) & topics(text) or
                experiment and re.search(r"accessor|pushdown|experiment", question, re.I)):
            continue
        source = dict(kind="conversations", id=str(earlier["id"]), conversation_id=str(earlier["conversation_id"]),
                      date=str(earlier["anchor"]))
        for line in earlier["reply"]["lines"]:
            if line["text"].startswith(("Optional experiment", "Hypothesis to check")):
                e.add("Earlier assistant discussion only · " + line["text"], [source], detail=bool(e.lines))
        if len(e.lines) >= 6:
            break
    if not experiment:
        if re.search(r"\b(?:say|said|wrote|discuss|talk|mention)\w*\b", text, re.I):
            past = rows(e.account, """SELECT id,conversation_id,anchor,question FROM chat_requests
                WHERE user_id=%s AND NOT excluded AND status='complete'
                AND coalesce(plan->>'tool','') NOT IN ('history','experiment')
                ORDER BY submitted DESC""")
            for row in past:
                if topics(row["question"]) & topics(text):
                    e.add("Earlier lifter message · " + row["question"],
                          [dict(kind="conversations", id=str(row["id"]), conversation_id=str(row["conversation_id"]),
                                date=str(row["anchor"]))])
                    if len(e.lines) >= 8:
                        break
        for item in items:
            if item["kind"] == "correction":
                continue
            describe(e, item)
        if not e.lines:
            e.gaps.append("No eligible saved memory or matching discussion found.")
        return
    choices = [item for item in items if item["kind"] == "decision"]
    named = memory.named(e.account, text)
    targets = {p["id"] for p in preferences(e.account, e.anchor)}
    if named and named not in targets:
        choices = [m for m in choices if m["exercise_id"] == named]
    elif re.search(r"accessor|experiment", text, re.I):
        choices = [m for m in choices if m["exercise_id"] not in targets]
    if any(m["status"] == "active" for m in choices):
        choices = [m for m in choices if m["status"] == "active"]
    if not choices:
        e.add("No explicit decision found. A suggestion alone does not establish adoption. Follow-through is unverified.")
        return
    if len(choices) > 1:
        for item in choices:
            describe(e, item)
        e.gaps.append("Which decision should I check? Specify the exercise.")
        return
    item = choices[0]
    describe(e, item)
    if item["status"] != "active":
        e.gaps.append("This experiment is historical. Its end date needs confirmation.")
        return
    follow_through(e, item)


def follow_through(e, item):
    text = item["statement"]
    blocks = period_rows(e.account, "blocks") if "next block" in text.lower() else []
    try:
        window = experiment_window(text, item["discussed"], e.anchor, blocks)
    except (ValueError, OverflowError):
        e.gaps.append("Follow-through is unverified. Check the dates in the saved decision.")
        return
    if window is None:
        e.gaps.append("Follow-through is unverified. Identify the next block or add a start date to the decision.")
        return
    start, end, block = window
    if not item["exercise_id"] or start > end:
        e.gaps.append("Follow-through is unverified. Check the exercise and start date in Saved memories.")
        return
    e.scope.append(f"Follow-through · {start} to {end}" + (" · " + block["name"] if block else ""))
    data = e.query("training", analytics.TrainingQuery, analytics.training, first=str(start), last=str(end),
                   exercise_id=[item["exercise_id"]], include_sets=True, block_id=block["id"] if block else None)
    performed = {key: row for key, row in data["sets"].items() if row["result"] == "completed" and
                 (row["full_reps"] or row["duration_input"] or row["distance"])}
    if not performed:
        e.add("No completed accessory sets logged in this period. Follow-through is unverified.")
        return
    days = {row["on"] for row in performed.values()}
    sessions = {row["workout_id"] for row in performed.values()}
    length = (end-start).days + 1
    e.add(f"Logged follow-through · {item['exercise']} · {len(performed)} completed sets in {len(sessions)} sessions "
          f"on {len(days)} dates over {length} days ({7 * len(days)/length:.2f} training days per week).",
          e.links(performed))
    e.contributors(performed)
    target = [x for x in preferences(e.account, end) if re.search(r"\b" + x["slot"] + r"\b", e.plan["topic"], re.I)]
    if len(target) == 1 and start.toordinal() > length:
        before = start - timedelta(days=length)
        e.filters = dict(period=[f"{before}:{start-DAY}", f"{start}:{end}"], exercise_id=[str(target[0]["id"])])
        evidence.compare(e)
        goals = [b for b in period_rows(e.account, "blocks") if b["goal"] and b["starts_on"] <= end
                 and (not b["ends_on"] or b["ends_on"] >= before)]
        for b in goals:
            e.add("Block goal · " + b["goal"], [evidence.citation("blocks", b)], detail=True)
        for row in e.sets.values():
            if row["activity_notes"] and row["exercise_id"] == str(target[0]["id"]):
                e.add("Training note · " + row["activity_notes"],
                      [evidence.citation("workouts", e.workouts[row["workout_id"]])], detail=True)
    else:
        e.gaps.append("Name the target lift to compare performance before and during the experiment.")
    e.add("Logged frequency may differ from the plan. Changes in practice, technique and recovery can also affect "
          "performance. These observations cannot establish a cause.")


def context(e):
    """Add only matching saved context to a fresh analysis."""
    if not (e.plan.get("investigate") or e.plan.get("suggest") or e.plan["tool"] in ("notes","strength","compare","annual")):
        return
    for item in memory.memories(e.account):
        if item["kind"] not in ("interpretation", "decision", "preference") or item["status"] == "historical":
            continue
        old = item["scope"]
        match = bool(item["exercise_id"]) and str(item["exercise_id"]) in e.filters.get("exercise_id", [])
        match |= bool(set(old.get("slots", [])) & set(e.plan.get("slots", [])))
        if match or (old.get("topic") and topics(old["topic"]) & topics(e.plan.get("topic", ""))):
            describe(e, item, detail=item["status"] != "needs_review")
            if item["status"] == "needs_review":
                e.gaps.append("This saved interpretation is historical. Check the current results before replacing it.")


def changes(e, key):
    prior = rows(e.account, """SELECT r.reply FROM memory_support s JOIN chat_requests r
        ON (r.user_id,r.id)=(s.user_id,s.request_id)
        WHERE s.user_id=%s AND s.memory_id=%s ORDER BY r.submitted DESC LIMIT 1""", (key,))
    if not prior or not prior[0]["reply"]:
        e.gaps.append("Some original evidence is unavailable. Only surviving records contribute.")
        return
    previous = prior[0]["reply"]
    original = {(s["kind"],s["id"]): s["revision"] for s in memory.links_for(previous)}
    now = {(s["kind"],s["id"]): s["revision"] for s in memory.links_for(e.answer())}
    changed = sum(original[k] != now[k] for k in original.keys() & now.keys())
    e.scope.append(f"Evidence since the saved analysis · {len(now.keys()-original.keys())} new sources · "
                   f"{changed} revised · {len(original.keys()-now.keys())} no longer cited")
