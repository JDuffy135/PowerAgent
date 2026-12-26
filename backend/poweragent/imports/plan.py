"""Rebuild a review from its immutable evidence, explicit answers and current history."""
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import date, timedelta
import re
from hashlib import sha256
import json
from typing import TypedDict
from uuid import UUID

from fastapi import HTTPException
from langgraph.graph import END, START, StateGraph
from pydantic import TypeAdapter, ValidationError

from poweragent.records.body_entry import Draft
from poweragent.training.exercises import GENERIC, display_name_key
from poweragent.imports.text import normalized_key
from poweragent.training.periods import period_rows, rows
from poweragent.records.source_editor import TABLES, fingerprint_source, record, values_for, history
from poweragent.records.source_history import REVISION_KEYS
from poweragent.records.workout_entry import encode, rating
from poweragent.imports.workouts import reported_result

TYPES = dict(workouts="workout", bodyweight="bodyweight", nutrition="nutrition", measurements="circumference")
BODY = TypeAdapter(Draft)
SKIP = ("skip", "Skip")
UNITS = [("lb", "Pounds (lb)"), ("kg", "Kilograms (kg)")]
DATE_CODES = {"date", "workout_date", "shared_date"}


def token(data):
    return sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def check(condition, message):
    if not condition:
        raise HTTPException(422, message)


def source_ids(r):
    return sorted(set(r["sources"]).union(*(a["sources"] for a in r.get("activities", []))),
                  key=lambda key: tuple(map(int, key.split("."))))


def prepare(account, preview):
    kind = preview["kind"]
    passages = {p["id"]: p for p in preview["passages"]}
    report = preview["coverage"]
    check(len(passages) + report["counts"]["outside"] == report["passages"] == sum(report["counts"].values()),
          "Incomplete coverage. Rescan the file.")
    questions = defaultdict(list)
    for q in preview["questions"]:
        if q["record"] and q["code"] not in DATE_CODES | {"daily_summary"}:
            questions[q["record"]].append(q)
    records = list(preview["records"])
    missing = {key for q in preview["questions"] if not q["record"] and q["code"] == "missing_weight"
               for key in q["sources"]}
    for p in passages.values():
        if p["disposition"] == "unrecognized" or p["id"] in missing:
            records.append(dict(id=p["id"], sources=[p["id"]], label="Unrecognized", fragment=True,
                                logged_on=None))
    items = []
    for r in records:
        ids = source_ids(r)
        for q in questions[r["id"]]:
            ids.extend(k for k in q["sources"] if k not in ids)
        excerpt = "\n".join(passages[key]["excerpt"] for key in ids)
        # Include inherited date and unit context, never a line number, filename or mutable default.
        context = [r.get("logged_on"), r.get("original_date"), excerpt.strip(),
                   [v["unit"] for v in [r.get("weight", {}), *r.get("readings", [])] if v.get("basis") == "section"],
                   [s["load"]["unit"] for a in r.get("activities", []) for s in a["sets"]
                    if s["load"].get("basis") == "section"]]
        if r.get("fragment"):
            context.append([passages[k]["excerpt"] for k in passages[r["id"]].get("adjacent", [])])
        parts = r.get("readings") or [None]
        for i, part in enumerate(parts):
            value = r if len(parts) == 1 else dict(r, readings=[part], id=f'{r["id"]}-{i}')
            items.append(dict(sequence=len(items), record=value, excerpt=excerpt, sources=ids, issues=questions[r["id"]],
                              answers={}, fingerprint=fingerprint_source(account, kind, [context, i]).hex()))
    return dict(kind=kind, items=items, coverage=report, passages=preview["passages"],
                fallback=preview["fallback"], import_year=preview.get("import_year"), moves={}, confirmed=[], position=0, summary=False)


def body_draft(kind, r):
    result = dict(kind=kind, logged_on=r["logged_on"], notes=r.get("notes"))
    if kind == "bodyweight":
        weight = r["weight"]
        result.update(weight=dict(value=weight["value"], unit=weight["unit"]),
                      recorded_at=r.get("time"), approximate=weight["approximate"])
    elif kind == "measurements":
        result.update(site=r["label"], readings=[dict(value=v["value"], unit=v["unit"], side=v["side"],
            approximate=v["approximate"], flexed={"flexed": True, "relaxed": False}.get(r.get("condition")))
            for v in r["readings"]])
    else:
        result.update({k: r[k] for k in ("protein_g", "carbohydrate_g", "fat_g", "supplied_kcal")})
    return BODY.validate_python(result)


def options(*pairs):
    return [dict(value=k, label=v) for k, v in pairs]


def date_message(r):
    """Say what is wrong with a date and what the file or the calendar suggests."""
    found = r.get("date_check")
    if not found:
        return "Check date before importing this record."
    written = r.get("original_date") or r["logged_on"]
    if r.get("year_from_import") and found["reason"] == "future":
        written = f'{written} with import year {r["logged_on"][:4]}'
    message = {"year": f"The year in {written} looks mistyped.", "future": f"{written} is in the future.",
               "far": f"{written} is far from the dates around it.",
               "missing": f"{written} has no year."}[found["reason"]]
    if not found["suggested"]:
        return message + " Enter the date."
    basis = "from nearby dates in this file" if found["nearby"] else "the latest date this could be"
    return f'{message} Suggested date {found["suggested"]}, {basis}.'


def checked_rating(value):
    """Accept what the workout form accepts. A dash or N/A leaves one set unrated."""
    value = value.strip()
    if value.casefold() in {"", "-", "n/a", "na"}:
        return None
    try:
        rating(value, "rpe")
    except HTTPException as error:
        raise HTTPException(422, error.detail["message"]) from None
    return value


class Plan:
    def __init__(self, account, state):
        self.account = account
        self.state = state
        self.kind = state["kind"]
        self.entries = []
        self.questions = []
        self.moves = []
        self.orders = []
        self.proposals = {}
        self.closures = []
        self.blocks = []
        self.library = {}
        self.live = {}
        self.kind_workout = self.kind == "workouts"
        self.saved = {row["id"]: row for row in encode(rows(account,
            f"SELECT * FROM {TABLES[self.kind]} WHERE user_id=%s ORDER BY id"))}
        if self.kind_workout:
            self.blocks = encode(period_rows(account, "blocks"))
            self.library = {r["id"]: r for r in encode(rows(account, """
                SELECT id,name,revision,grip,machine,manufacturer,import_weight_unit,resistance FROM exercises
                WHERE user_id=%s ORDER BY name,id"""))}
            self.aliases = dict(account.db.execute(
                "SELECT alias_key,exercise_id::text FROM exercise_aliases WHERE user_id=%s", (account.user_id,)))
            self.roles = encode(rows(account, """SELECT slot,exercise_id,effective_on::text AS effective_on FROM competition_preferences
                WHERE user_id=%s ORDER BY effective_on DESC"""))
        self.markers = {bytes(fp).hex() for fp, in account.db.execute(
            "SELECT fingerprint FROM deleted_source_markers WHERE user_id=%s AND kind=%s",
            (account.user_id, self.kind))}
        self.prior = defaultdict(list)
        for match in encode(rows(account, f"""
            SELECT encode(s.fingerprint,'hex') AS fingerprint,s.{REVISION_KEYS[self.kind]} AS target,
                s.upload_id,s.pending IS NOT NULL AS pending,s.decisions
            FROM source_occurrences s JOIN uploads u ON (u.user_id,u.id)=(s.user_id,s.upload_id)
            WHERE s.user_id=%s AND u.record_type=%s AND s.fingerprint IS NOT NULL ORDER BY s.id
        """, (TYPES[self.kind],))):
            self.prior[match["fingerprint"]].append(match)

    def current(self, key):
        if key not in self.live:
            row = record(self.account, self.kind, UUID(key))
            previous = history(self.account, self.kind, UUID(key))
            values = values_for(self.kind, row)
            self.live[key] = dict(id=key, revision=row["revision"], values=values,
                                  original=previous[0]["snapshot"] if previous else values)
        return self.live[key]

    def ask(self, e, key, code, message, choices=(), *, edit=None, group=None, **extra):
        answer = e["item"]["answers"].get(key)
        if answer:
            return answer["value"]
        q = dict(id=e["id"] + ":" + key, key=key, record=e["id"], code=code, message=message,
                 choices=options(*choices), edit=edit, group=group, **extra)
        self.questions.append(q)
        e["pending"].append(q["id"])
        return None

    def dates(self):
        counts = Counter(item["fingerprint"] for item in self.state["items"])
        known = Counter()
        for item in self.state["items"]:
            r = deepcopy(item["record"])
            e = dict(id=r["id"], item=item, record=r, pending=[], action="new", target=item.get("target"))
            self.entries.append(e)
            fp = item["fingerprint"]
            # Keep one earlier decision per saved record. Omitted occurrences have no record to tell them apart.
            matches = list({m["target"] or n: m for n, m in enumerate(self.prior[fp])}.values())
            reviewed = item.get("reviewed")
            if reviewed and reviewed["id"] not in self.saved:
                e.update(action="omitted", reason="The reviewed record was deleted. This update cannot recreate it.")
                continue
            if reviewed and reviewed["revision"] != self.saved[reviewed["id"]]["revision"]:
                e["original"] = reviewed
            # Identical text matches by count. When one copy was deleted, the surplus is offered as deleted.
            if not item.get("occurrence") and known[fp] < len(matches) and (
                    len(matches) == counts[fp] or len(matches) < counts[fp] and fp in self.markers):
                match = matches[known[fp]]
                known[fp] += 1
                e.update(action="unchanged", target=match["target"], linked=match)
                if e["target"] in self.saved:
                    r["logged_on"] = self.saved[e["target"]]["logged_on"]
                elif not match["pending"]:
                    e.update(action="omitted", reason="Previously omitted")
                continue
            if item.get("declined"):
                e["action"] = "unchanged"
                continue
            if item.get("target"):
                current = self.current(item["target"])
                e["current"] = current
                if current["revision"] != item["base"]["revision"]:
                    e["original"] = item["base"]
                    e["action"] = "conflict"
                    self.ask(e, "conflict", "conflict", "Saved values changed. Keep the newer record or explicitly review replacement.",
                             [("keep", "Keep current and decline remaining changes"), ("replace", "Review replacement")])
                    continue
                e["action"] = "update"
            if "replacement" in item:
                r = e["record"] = deepcopy(item["replacement"])
            if item.get("notes"):
                if self.kind_workout:
                    r["notes"].extend(item["notes"])
                else:
                    r["notes"] = "\n".join(filter(None, [r.get("notes"), *item["notes"]]))
            if r.get("fragment"):
                choice = self.ask(e, "fragment", "unrecognized", "Supply a dated entry, attach the text as a note, or omit it.",
                                  [SKIP], edit="Complete entry, including date")
                e["action"] = "omitted" if choice == "skip" else "withheld"
                continue
            found = r.get("date_check") or {}
            approximate = r.get("date_precision") == "approximate"
            if not r["logged_on"] or approximate or found:
                choices = [("suggest", "Use suggested date")] if found.get("suggested") else []
                if r["logged_on"]:
                    choices.append(("accept", "Accept approximate date" if approximate else "Keep date as written"))
                answer = self.ask(e, "date", "date", date_message(r), [*choices, SKIP], edit="Date",
                                  group="date:" + token([found["reason"], choices]) if found.get("suggested") else None)
                if not answer or answer == "skip":
                    e["action"] = "omitted" if answer else "withheld"
                    continue
                if answer == "suggest":
                    r["logged_on"] = found["suggested"]
            if "date" in item:
                r.update(logged_on=item["date"], date_precision="day")
        if self.kind_workout:
            self.collisions()

    def collisions(self):
        groups = defaultdict(list)
        if any(key not in self.saved or self.saved[key]["revision"] != move["revision"]
               for key, move in self.state["moves"].items()):
            # A stale or deleted target must never block opening or cancelling the upload.
            self.state["moves"] = {}
            self.state["confirmed"] = []
            self.state["summary"] = False
            self.state["warning"] = "A saved session changed. Staged date edits were reset. Review the dates again."
        for key, row in self.saved.items():
            move = self.state["moves"].get(key)
            day = move["date"] if move else row["logged_on"]
            groups[day].append(dict(id=key, saved=True, revision=row["revision"], date=day,
                source=row["original_logged_on"] or row["logged_on"], label=row["description"],
                time=row["started_at"] or row["ended_at"]))
            if move:
                self.moves.append(dict(id=key, **move))
        by_id = {}
        for e in self.entries:
            if e["action"] != "new":
                continue
            r = e["record"]
            by_id[e["id"]] = e
            groups[r["logged_on"]].append(dict(id=e["id"], date=r["logged_on"], source=r.get("original_date"),
                label=r["label"], time=r.get("start_time") or r.get("end_time"), excerpt=e["item"]["excerpt"]))
        for day, members in groups.items():
            incoming = [by_id[m["id"]] for m in members if not m.get("saved")]
            moved = [m for m in members if m["id"] in self.state["moves"]]
            if len(members) < 2 or not (incoming or moved):
                continue
            signature = token(members)
            if signature in self.state["confirmed"]:
                continue
            for member in members:
                if member.get("saved"):
                    member["values"] = self.current(member["id"])["values"]
            qid = "date:" + signature
            self.questions.append(dict(id=qid, code="shared_date", message="Check workout dates", date=day,
                members=members, choices=options(("confirm", "Confirm same date")), signature=signature))
            for e in incoming:
                e["action"] = "withheld"
                e["pending"].append(qid)
            if moved:
                self.moves.clear()
        if not self.moves and self.state["moves"]:
            for e in by_id.values():
                if e["record"]["logged_on"] in [self.saved[k]["logged_on"] for k in self.state["moves"]]:
                    e["action"] = "withheld"
                    e["pending"].extend(q["id"] for q in self.questions if q["code"] == "shared_date")

    def matching(self):
        seen = defaultdict(list)
        used = set()
        for e in self.entries:
            if e["action"] != "new":
                continue
            item, r = e["item"], e["record"]
            day = r["logged_on"]
            fp = item["fingerprint"]
            if self.kind == "bodyweight" and r.get("date_precision") == "month" and any(
                    s["logged_on"] == day for s in self.saved.values()):
                e.update(action="omitted", reason="Month start already occupied")
                continue
            deleted = fp in self.markers
            if not deleted and self.markers and not self.kind_workout:
                try:
                    values = body_draft(self.kind, r).model_dump(mode="json", exclude={"kind"})
                    if self.kind == "measurements":
                        v = values.pop("readings")[0]
                        values.update(measurement={k: v.pop(k) for k in ("value", "unit")}, **v)
                    deleted = fingerprint_source(self.account, self.kind, values).hex() in self.markers
                except ValidationError:
                    pass
            if deleted:
                e["deleted"] = True
                if item["answers"].get("deleted", {}).get("value") != "new":
                    e.update(action="omitted", reason="Previously deleted")
                    continue
            candidates = []
            for key, s in self.saved.items():
                current_day = self.state["moves"].get(key, {}).get("date", s["logged_on"])
                if current_day != day:
                    continue
                if self.kind == "measurements" and (s["site"].casefold() != r["label"].casefold()
                                                      or s["side"] != r["readings"][0]["side"]):
                    continue
                candidates.append(key)
            # A corrected date can still have the same original heading.
            if self.kind_workout:
                candidates.extend(k for k, s in self.saved.items() if k not in candidates and
                    s["original_logged_on"] and s["original_logged_on"] == item["record"]["logged_on"] and s["description"] == r["label"])
            identity = day if self.kind == "nutrition" else fp
            repeated = seen[identity]
            if candidates or repeated:
                saved = [self.current(k) for k in candidates]
                e.update(candidates=saved, repeated=list(repeated))
                choices = []
                for key in candidates:
                    choices.append(("keep:" + key, "Keep existing"))
                    if key not in used and key not in self.state["moves"]:
                        choices.append(("update:" + key, "Update"))
                if self.kind != "nutrition":
                    choices.append(("new", "Keep both"))
                elif repeated:
                    choices = [("first", "Keep earlier summary"), ("last", "Use this summary")]
                choices.append(SKIP)
                key = "match:" + token([day, saved, repeated])
                answer = self.ask(e, key, "match", "Compare possible duplicates before saving.", choices)
                if not answer:
                    e["action"] = "withheld"
                elif answer in {"skip", "first"}:
                    e["action"] = "omitted"
                elif answer == "last":
                    for earlier in self.entries:
                        if earlier["id"] in repeated:
                            earlier["action"] = "omitted"
                            self.questions = [q for q in self.questions if q["id"] not in earlier["pending"]]
                            earlier["pending"] = []
                    if candidates:
                        e.update(action="update", target=candidates[0], current=self.current(candidates[0]))
                elif ":" in answer:
                    action, target = answer.split(":")
                    e.update(target=target, action="unchanged" if action == "keep" else "update",
                             current=self.current(target))
                    if action == "update":
                        check(target not in used, "Choose only one update for this record.")
                        used.add(target)
            if e["action"] not in {"omitted", "unchanged"}:
                repeated.append(e["id"])

    def assignment(self, e):
        r = e["record"]
        day, label = r["logged_on"], r.get("block_label")
        if r.get("unassigned"):
            return
        covering = [b for b in self.blocks if b["starts_on"] <= day <= (b["ends_on"] or "9999-12-31")]
        compatible = [b for b in covering if not label or normalized_key(label) == normalized_key(b["name"])]
        if (len(covering) == len(compatible) == 1 and r.get("date_precision") != "approximate"
                and "block:" + day not in e["item"]["answers"]):
            r["block_id"] = covering[0]["id"]
        elif label or covering or r.get("week") or (self.blocks and r.get("date_precision") == "approximate"):
            choices = [(b["id"], b["name"]) for b in covering]
            if label and not compatible:
                choices.append(("create", f"Create open block · {label}"))
            span = self.spans.get(label, [day])
            answer = self.ask(e, "block:" + day, "block", "Choose membership. Skipping leaves the workout unassigned.",
                              [*choices, ("unassign", "Leave unassigned"), SKIP],
                              group="block:" + token([label, choices]) if label and len(covering) < 2 else None,
                              observed=[min(span), max(span)], session_count=len(span))
            if answer == "create" and not compatible:
                r["create_block"] = label
            elif answer == "create":
                r["block_id"] = compatible[0]["id"]
            elif answer in ("skip", "unassign"):
                r["unassigned"] = True
            elif answer:
                check(answer in [b["id"] for b in covering], "Block boundaries changed. Review membership again.")
                r["block_id"] = answer
        if (r.get("week") or r.get("days")) and (r.get("block_id") or r.get("create_block")):
            if self.ask(e, "program", "program", "Keep the proposed week and days? Skip removes labels only.",
                        [("accept", "Keep program labels"), SKIP],
                        group="program:" + token(r.get("block_id") or r["create_block"])) != "accept":
                r.update(week=None, days=[])
        else:
            r.update(week=None, days=[])

    def identity(self, e, a, prefix="exercise:"):
        key = normalized_key(a["label"])
        matches = [k for k, v in self.library.items()
                   if display_name_key(v["name"]) == display_name_key(key) or self.aliases.get(key) == k]
        day = e["record"]["logged_on"]
        role = next((p["exercise_id"] for p in self.roles
                     if p["slot"] == GENERIC.get(key) and p["effective_on"] <= day), None)
        if role and role not in matches:
            matches.insert(0, role)
        qkey = prefix + a["id"]
        if qkey not in e["item"]["answers"] and len(matches) == 1 and (
                key not in GENERIC or self.aliases.get(key) == role == matches[0]):
            return matches[0]
        choices = [(k, " · ".join(filter(None, [self.library[k]["name"], self.library[k]["machine"],
                                               self.library[k]["grip"], "competition" if k == role else None])))
                   for k in matches]
        answer = self.ask(e, qkey, "exercise", f'Choose an identity for {a["label"]}. Skip omits this activity.',
                          [*choices, ("create", "Create separate exercise"), SKIP],
                          group="exercise:" + token([key, matches, role]), library=True)
        if answer in (None, "skip"):
            return None
        check(answer in self.library or answer == "create", "Exercise unavailable.")
        a["alias"] = e["item"]["answers"][qkey].get("alias", False)
        return answer

    def workout(self, e):
        r, item = e["record"], e["item"]
        if "membership" in item and not item.get("pending_block"):
            r.update(item["membership"])
        else:
            self.assignment(e)
        by_heading = defaultdict(list)
        substituted = {q["heading"]: q["proposed"] for q in item["issues"] if q["code"] == "substitution"
                       and q.get("proposed") and item["answers"].get(q["id"], {}).get("value") == "accept"}
        for a in r["activities"]:
            by_heading[a["sources"][0]].append(a)
            if change := substituted.get(a["sources"][0]):
                # The note replaces the listed exercise and results. Both can never count.
                a["label"] += " · substitute"
                load = dict(kind="weight", value=change["load"], unit=change["unit"], meaning="total", basis="review")
                a["sets"] = [dict(position=n, round=None, load=dict(load), **reported_result(reps))
                             for n, reps in enumerate(change["reps"].split(", "), 1)]
                a["exercise_id"] = self.identity(e, a, "substitute:")
            else:
                a["exercise_id"] = item.get("identities", {}).get(a["id"]) or self.identity(e, a)
        for q in item["issues"]:
            code = q["code"]
            target, proposed = q.get("target") or {}, q.get("proposed") or {}
            members = by_heading.get(q.get("heading"), [])
            if target.get("member") and code in {"load_unit", "load", "set_count"}:
                members = [a for a in members if a.get("member", 1) == target["member"]] or members
            sets = [s for a in members for s in a["sets"]]
            choices, edit, group = [], None, None
            if code == "load_unit":
                choices = UNITS
                group = "unit:" + token([members[0]["label"] if members else None, proposed.get("unit"),
                                         target.get("load", "").strip("0123456789. ")])
            elif code == "extra_set" and len(members) == 1:
                choices = [("accept", "Add proposed set")]
                edit = "Load, unit and reps (e.g. 90 kg x 1)"
            elif code == "contradictory_result" and proposed:
                choices = [("accept", "Partial · zero full reps"), ("listed", "Use listed result")]
            elif code == "set_count":
                choices = [("listed", "Pair listed positions only")]
            elif code == "set_result":
                edit = "Corrected reps"
            elif code == "pairing" and reported_result(target["result"]):
                choices = [(a["id"], a["label"]) for a in members]
            elif code in {"continuation", "repeated_field"}:
                choices = [("note", "Attach as session note")]
                if code == "continuation" and proposed:
                    choices.insert(0, ("accept", f'Change set {target["position"]} to {" ".join(proposed.values())}'))
            elif code == "substitution":
                choices = [("listed", "Keep listed exercise and results")]
                if proposed:
                    choices.insert(0, ("accept", "Use the results in the note"))
            elif code == "rpe":
                choices, edit, group = self.rating_choices(q, members)
            answer = self.ask(e, q["id"], code, q["message"], [*choices, SKIP], edit=edit, group=group,
                              proposed=proposed, target=target, sources=q["sources"])
            if code == "load_unit":
                for s in sets:
                    load = s["load"].get("candidate", s["load"])
                    if load.get("slot") == target["slot"] and answer in {"kg", "lb"}:
                        load.update(unit=answer, basis="review")
                        if item["answers"][q["id"]].get("remember"):
                            members[0]["remember"] = answer
            elif code == "extra_set" and answer and answer != "skip":
                if answer != "accept":
                    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(kg|lb)\s*[x×]\s*(\d+)", answer, re.I)
                    check(m, "Enter a load, unit and rep count.")
                    proposed = dict(load=m[1], unit=m[2].lower(), reported_reps=m[3])
                a = members[0]
                pos = max((s["position"] for s in a["sets"]), default=0) + 1
                a["sets"].append(dict(position=pos, round=pos if a.get("group") else None,
                    load=dict(kind="weight", value=proposed["load"], unit=proposed["unit"], basis="review"),
                    **reported_result(proposed["reported_reps"])))
            elif code == "set_result" and answer and answer != "skip":
                result = reported_result(answer)
                check(result, "Enter a valid result.")
                for a in members:
                    for s in a["sets"]:
                        if a.get("member", 1) == target["member"] and s["position"] == target["position"]:
                            s.update(result, pending_result=False)
            elif code == "pairing" and answer and answer != "skip":
                a = next(a for a in members if a["id"] == answer)
                a["sets"].append(dict(position=target["round"], round=target["round"], load=dict(kind="unknown"),
                                      **reported_result(target["result"])))
                a["sets"].sort(key=lambda s: s["position"])
            elif code == "set_count":
                for s in sets:
                    if s["load"]["kind"] == "pending":
                        if answer == "listed":
                            s["load"] = s["load"]["candidate"]
                        else:
                            s["pending_result"] = True
            elif code == "continuation" and answer == "accept":
                for s in sets:
                    if s["position"] == target["position"]:
                        # Without a stated unit the set keeps the unit and any open unit question it had.
                        s["load"] = dict(s["load"], value=proposed["load"], original=proposed["load"],
                                         **(dict(unit=proposed["unit"], basis="review", malformed_unit=None)
                                            if proposed.get("unit") else {}))
            elif code == "rpe" and answer and answer != "skip":
                self.rate(q, members, answer)
            elif code == "substitution" and answer == "accept":
                pass  # Applied before the exercise was matched.
            elif code in {"contradictory_result", "substitution"} and answer in {"listed", "accept"}:
                for s in sets:
                    if s["position"] in target.get("set_positions", [s["position"]]):
                        s.update(pending_result=False)
                        if answer == "accept":
                            s.update(proposed)
            elif answer == "note":
                r["notes"].append(next(p["excerpt"] for p in self.state["passages"] if p["id"] == q["sources"][0]))
        ready = []
        for a in r["activities"]:
            if not a["exercise_id"]:
                continue
            seen = set()
            for s in a["sets"]:
                load = s["load"]
                if load.get("basis") not in {"account", "upload", "exercise"}:
                    continue
                slot = load.get("slot", 0)
                key = f'unit:{a["id"]}:{slot}'
                pref = self.library.get(a["exercise_id"], {}).get("import_weight_unit")
                if key not in item["answers"] and (self.state.get("review_units") or
                        (pref and pref != load["unit"]) or (not pref and load["basis"] == "exercise")):
                    if key not in seen:
                        self.ask(e, key, "fallback", f'Check {load["value"]} {load["unit"]} · {load["basis"]} fallback.',
                                 [*UNITS, SKIP], group="fallback:" + token([load["basis"], load["unit"], pref]))
                    seen.add(key)
                    load.update(unit=None, basis="pending")
                elif key in item["answers"]:
                    answer = item["answers"][key]
                    load.update(unit=None if answer["value"] == "skip" else answer["value"], basis="review")
                    if answer.get("remember") and load["unit"]:
                        a["remember"] = load["unit"]
            if (any(not s.get("pending_result") for s in a["sets"]) or a.get("notes") or a.get("skipped")
                    or a.get("duration") or a.get("distance")):
                ready.append(a)
        e["ready"] = ready
        if not ready and not r["notes"]:
            e["action"] = "withheld" if e["pending"] else "omitted"

    def performed(self, members):
        return [(a.get("member", 1), s) for a in members for s in a["sets"]
                if s.get("full_reps") is not None or s.get("duration") or s.get("pending_result")]

    def rating_choices(self, q, members):
        """A rating with clear sets needs one confirmation. Otherwise the lifter names the sets."""
        if q.get("ratings"):
            return [("accept", "Save effort")], "Corrected RPE", "rpe"
        sets = self.performed(members)
        labels = {a.get("member", 1): a["label"] for a in members}
        if not q["proposed"]:
            return [], f"RPE for each of the {len(sets)} sets, such as 8, 8.5, -", None
        spans = [("named", "The named set")] if q.get("positions") else [
            ("all", "Every set"), ("first", "First set"), ("last", "Last set")]
        if len(labels) == 1:
            return spans, None if q.get("positions") else f"RPE for each of the {len(sets)} sets, such as 8, 8.5, -", "rpe:sets"
        choices = [(f"{span}-{n}", f"{label} · {text.lower()}") for n, label in labels.items() for span, text in spans]
        return [*choices, *((f"{span}-every", f"Each exercise · {text.lower()}") for span, text in spans)], None, None

    def rate(self, q, members, answer):
        sets = self.performed(members)
        span, _, member = answer.partition("-")
        if q.get("ratings"):
            rated = {(x["member"], x["position"]): x["rpe"] for x in q["ratings"]}
            if answer != "accept":
                values = answer.split(",")
                check(len(values) in {1, len(rated)}, "Enter one RPE, or one for each listed set.")
                rated = dict(zip(rated, map(checked_rating, values * len(rated) if len(values) == 1 else values)))
        elif q["proposed"] and span in {"all", "first", "last", "named"}:
            rated = {}
            for n in {n for n, _ in sets if member in {"", "every", str(n)}}:
                positions = sorted(s["position"] for m, s in sets if m == n)
                positions = {"first": positions[:1], "last": positions[-1:], "named": q.get("positions")}.get(span, positions)
                rated.update({(n, position): q["proposed"]["rpe"] for position in positions})
        else:
            values = answer.split(",")
            check(len(values) == len(sets), f"Enter {len(sets)} ratings, one per set. Use - for a set without one.")
            rated = dict(zip([(n, s["position"]) for n, s in sets], map(checked_rating, values)))
        for n, s in sets:
            if value := rated.get((n, s["position"])):
                s["rpe"] = value

    def periods(self):
        """Calculate coverage after date review. A new block never silently closes another."""
        groups = defaultdict(list)
        for e in self.entries:
            if e["action"] in {"new", "update"} and e["record"].get("create_block"):
                groups[e["record"]["create_block"]].append(e)
        for label, entries in groups.items():
            days = sorted(e["record"]["logged_on"] for e in entries)
            specs = [e["item"]["block_spec"] for e in entries if e["item"].get("block_spec")]
            settings = specs[0] if specs else {}
            check(all(s == settings for s in specs), "Use the same block details for this group.")
            start = settings.get("starts_on") or days[0]
            end = settings.get("ends_on")
            check(start <= days[0] and (not end or end >= days[-1]) and start <= date.today().isoformat(),
                  "The block must already have started and cover all selected sessions.")
            self.proposals[label] = dict(settings, name=settings.get("name") or label, starts_on=start, ends_on=end,
                                         observed=days, records=[e["id"] for e in entries])
            entries[0]["closure_start"] = start

        for e in self.entries:
            start = e.get("closure_start") or e["item"].get("closure_start")
            if not start or e["action"] not in {"new", "update"}:
                continue
            for b in self.blocks:
                if b["ends_on"] or b["starts_on"] >= start or b["id"] == e["record"].get("block_id"):
                    continue
                bid = b["id"]
                end = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
                key = "close:" + token([bid, b["revision"], start])
                answer = self.ask(e, key, "closure", f'Close {b["name"]} or leave the blocks overlapping?',
                                  [("close", f"Close on {end}"), SKIP], edit="Other end date")
                if not answer or answer == "skip":
                    continue
                if answer != "close":
                    end = answer
                check(b["starts_on"] <= end, "The end date must cover the block start.")
                revisions = []
                for k, row in self.saved.items():
                    if row["block_id"] != bid or row["logged_on"] <= end:
                        continue
                    targets = [(other["id"], other["name"]) for other in self.blocks
                               if other["id"] != bid and other["starts_on"] <= row["logged_on"] <=
                               (other["ends_on"] or "9999-12-31")]
                    if row["logged_on"] >= start:
                        targets.append(("new", "Move to the new block"))
                    choice = self.ask(e, "displace:" + token([key, end, k, row["revision"]]), "displaced",
                                      f'{row["logged_on"]} · {row["description"]} falls outside {b["name"]}.',
                                      [*targets, ("none", "Leave unassigned"), SKIP])
                    if choice == "skip":
                        revisions = None
                        break
                    revisions.append(dict(id=k, date=row["logged_on"], approximate=row["approximate_date"], to=choice))
                if revisions is not None and all(r["to"] for r in revisions):
                    check(not any(other["record"].get("block_id") == bid and other["record"]["logged_on"] > end
                                  and other["action"] in {"new", "update"} for other in self.entries),
                          "A staged assignment falls outside this closure. Change the date or keep the overlap.")
                    self.closures.append(dict(id=bid, name=b["name"], end=end, displaced=revisions, record=e["id"]))

        # Once creation is confirmed, unlabeled workouts follow date coverage too.
        for e in self.entries:
            r = e["record"]
            if (e["action"] != "new" or r.get("unassigned") or r.get("block_label")
                    or any(":block:" in q for q in e["pending"])):
                continue
            possible = [name for name, b in self.proposals.items()
                        if b["starts_on"] <= r["logged_on"] <= (b["ends_on"] or "9999-12-31")]
            if not possible:
                continue
            if not r.get("block_id") and len(possible) == 1 and r.get("date_precision") != "approximate":
                r["create_block"] = possible[0]
            else:
                choices = [(name, "New · " + name) for name in possible]
                if r.get("block_id"):
                    choices.append((r["block_id"], "Keep existing block assignment"))
                answer = self.ask(e, "overlap:" + token(choices), "block", "Confirm overlapping membership.",
                                  [*choices, SKIP])
                if answer != r.get("block_id"):
                    r.update(block_id=None, week=None, days=[])
                if answer in possible:
                    r["create_block"] = answer

    def weigh_in_order(self):
        by_date = defaultdict(list)
        for e in self.entries:
            if e["action"] in {"new", "update"}:
                by_date[e["record"]["logged_on"]].append(e)
        for day, incoming in by_date.items():
            targets = {e.get("target") for e in incoming}
            readings = [(k, v["recorded_at"], f'{v["weight"]} {v["unit"]} · saved')
                        for k, v in self.saved.items() if v["logged_on"] == day and k not in targets]
            for e in incoming:
                r = e["record"]
                readings.append((e["id"], r.get("time"), e["item"]["excerpt"]))
            latest = max((t for _, t, _ in readings if t), default=None)
            candidates = [(k, label) for k, t, label in readings if not t or t == latest]
            if len(candidates) < 2:
                continue
            anchor = incoming[0]
            key = "order:" + token(readings)
            choice = self.ask(anchor, key, "order", f"Which reading on {day} came last?", candidates)
            if choice:
                self.orders.append(dict(date=day, latest=choice, ids=[k for k, _ in candidates]))
            else:
                # History can retain the individual readings. Profile withholds an ambiguous latest value.
                anchor["order_pending"] = True

    def resolve(self):
        self.spans = defaultdict(list)
        for e in self.entries:
            r = e["record"]
            if r.get("block_label") and r.get("logged_on"):
                self.spans[r["block_label"]].append(r["logged_on"])
        for e in self.entries:
            if e["action"] not in {"new", "update"}:
                continue
            r = e["record"]
            if self.kind_workout:
                self.workout(e)
            else:
                for q in e["item"]["issues"]:
                    choices = UNITS if q["code"] == "weight" else []
                    answer = self.ask(e, q["id"], q["code"], q["message"], [*choices, SKIP])
                    if answer in {"kg", "lb"}:
                        r["weight"]["unit"] = answer
                    else:
                        e["action"] = "omitted" if answer == "skip" else "withheld"
                if e["action"] in {"new", "update"}:
                    try:
                        body_draft(self.kind, r)
                    except ValidationError:
                        skip = self.ask(e, "invalid", "invalid", "Correct the incomplete reading.", [SKIP])
                        e["action"] = "omitted" if skip else "withheld"
            if e["action"] == "update" and e["pending"] and not e["item"].get("target"):
                e["action"] = "withheld"
        if self.kind_workout:
            self.periods()
        if self.kind == "bodyweight":
            self.weigh_in_order()
        self.questions.sort(key=lambda q: q["code"] not in DATE_CODES)
        # A changed source never authorizes a blind replacement when history changes mid-review.
        for e in self.entries:
            if e["action"] == "update" and e.get("current") and e["item"].get("reviewed"):
                e["original"] = e["item"]["reviewed"]

    def report(self):
        counts = Counter(e["action"] for e in self.entries)
        summary = {key: counts[key] for key in ("new", "update", "unchanged", "omitted", "withheld", "conflict")}
        summary["update"] += len(self.moves) + sum(len(c["displaced"]) for c in self.closures)
        summary["unresolved"] = len(self.questions)
        records = []
        dispositions = {}
        for e in self.entries:
            action, item = e["action"], e["item"]
            disposition = ("previously_imported" if action == "unchanged" else "omitted" if action == "omitted"
                           else "review" if e["pending"] else "parsed")
            for key in item["sources"]:
                if dispositions.get(key) != "review":
                    dispositions[key] = disposition
            records.append({**e["record"], "excerpt": item["excerpt"],
                **{k: v for k, v in e.items() if k not in {"record", "item", "ready"}}})
        passages = deepcopy(self.state["passages"])
        for p in passages:
            if p["id"] in dispositions and (p["disposition"] != "unrecognized" or dispositions[p["id"]] != "review"):
                p["disposition"] = dispositions[p["id"]]
        coverage = deepcopy(self.state["coverage"])
        counts = Counter(p["disposition"] for p in passages)
        for key in coverage["counts"]:
            if key != "outside":
                coverage["counts"][key] = counts[key]
        return dict(kind=self.kind, warning=self.state.get("warning"), records=records, questions=self.questions, totals=summary, moves=self.moves,
                    proposals=list(self.proposals.values()), closures=self.closures, orders=self.orders,
                    passages=passages, coverage=coverage, fallback=self.state.get("fallback"),
                    import_year=self.state.get("import_year"),
                    library=list(self.library.values()), blocks=self.blocks, position=self.state["position"],
                    summary=self.state["summary"], review_units=self.state.get("review_units", False))


class ReviewStep(TypedDict):
    plan: Plan


def run_stage(method):
    def run(step: ReviewStep):
        method(step["plan"])
        return step
    return run


# No remote checkpointer or inference. Persist user-visible boundaries in the owning DB transaction.
graph = StateGraph(ReviewStep)
graph.add_sequence([(name, run_stage(method)) for name, method in
                    (("dates", Plan.dates), ("matches", Plan.matching), ("decisions", Plan.resolve))])
graph.add_edge(START, "dates")
graph.add_edge("decisions", END)
workflow = graph.compile()


def build_plan(account, state):
    return workflow.invoke({"plan": Plan(account, state)})["plan"]
