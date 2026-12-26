"""Apply an already rechecked plan inside the request's account-locked transaction."""
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from poweragent.training.exercises import IdentityCreate, alias_key, bump, save_identity
from poweragent.imports.plan import body_draft, check
from poweragent.training.periods import assign_workout
from poweragent.records.source_editor import TABLES, apply_workout, insert_values, record, update_values, values_for
from poweragent.records.source_history import REVISION_KEYS, capture
from poweragent.records.workout_entry import Result, WorkoutEntry, insert_workout, normalize_entries, set_evidence


def clock(value):
    if value:
        for fmt in ("%H:%M", "%H:%M:%S", "%I:%M%p", "%I:%M:%S%p"):
            try:
                return datetime.strptime(value.replace(" ", ""), fmt).time().isoformat()
            except ValueError:
                continue
        raise HTTPException(422, "Correct the clock time.")


def saved_part(activity):
    """Leave out positions without any result, as workout entry does. None means nothing remains to save."""
    noted = bool((activity.get("notes") or "").strip())
    rows = []
    for row in activity["sets"]:
        if row.get("pending_result"):
            continue
        value = Result(**result(row, False))
        if set_evidence(value) or noted and (value.load or value.setting):
            rows.append(row)
    return dict(activity, sets=rows) if rows or noted or activity.get("skipped") else None


def elapsed(seconds):
    """Keep a minute or more readable, as it would be typed by hand."""
    if seconds is None or Decimal(seconds) < 60 or Decimal(seconds) % 1:
        return seconds
    minutes, rest = divmod(int(Decimal(seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{rest:02}" if hours else f"{minutes}:{rest:02}"


def result(row, grouped):
    load, duration, distance = row["load"], row.get("duration"), row.get("distance")
    value = dict(reps=row.get("reported_reps"), full_reps=row.get("full_reps"),
                 reported_result=row.get("original_result") or None, outcome=row.get("outcome"),
                 round_number=(row.get("round") or row["position"]) if grouped else None, notes=row.get("set_note"),
                 **{key: row.get(key) for key in ("straps", "belt", "elbow_wraps", "rpe")})
    if load.get("unit") in ("lb", "kg"):
        value["load"] = {k: load.get(k) for k in ("value", "unit", "meaning")}
    elif load["kind"] == "setting":
        value.update(setting=load["label"], resistance="band" if "band" in load["label"].lower() else "setting")
    elif load["kind"] == "fixed":
        value["resistance"] = "fixed"
    else:
        value["resistance"] = "unknown"
    if duration:
        value.update(duration=elapsed(duration["value"]), approximate_duration=duration["approximate"])
    if distance:
        value["distance"] = {k: distance[k] for k in ("value", "unit", "approximate")}
    return value


class Writer:
    def __init__(self, plan, upload):
        self.plan, self.upload = plan, upload
        self.account = plan.account
        self.db, self.owner = self.account.db, self.account.user_id
        self.created = {}
        self.units = {}
        self.blocks = {}

    def exercise(self, a):
        key = a["exercise_id"]
        if key == "create":
            label = a["label"]
            if label not in self.created:
                weighted = any(s["load"]["kind"] == "weight" for s in a["sets"])
                self.created[label] = save_identity(self.account, IdentityCreate(
                    name=label, resistance="weight" if weighted else "unknown"))["id"]
            key = self.created[label]
        if a.get("alias"):
            alias = alias_key(a["label"])
            if self.plan.aliases.get(alias) != str(key):
                ok = self.db.execute("""INSERT INTO exercise_aliases VALUES (%s,%s,%s,%s)
                    ON CONFLICT DO NOTHING RETURNING alias_key""", (self.owner, key, a["label"], alias)).fetchone()
                check(ok, "That alias already belongs to another exercise.")
                self.plan.aliases[alias] = str(key)
                bump(self.account)
        if unit := a.get("remember"):
            check(self.units.setdefault(key, unit) == unit, "Choose one reusable preference per exercise.")
            ok = self.db.execute("""UPDATE exercises SET import_weight_unit=%s
                WHERE user_id=%s AND id=%s AND resistance='weight' RETURNING id""", (unit, self.owner, key)).fetchone()
            check(ok, "Only weight exercises can remember a unit.")
            bump(self.account)
        return str(key)

    def workout(self, e):
        r, item = e["record"], e["item"]
        block = self.blocks.get(r.get("create_block"), r.get("block_id"))
        old = record(self.account, "workouts", UUID(e["target"])) if e["target"] else None
        ids = item.get("ids", {})
        members = {}
        entries = []
        written = []
        for a in e["ready"]:
            if a["kind"] == "cardio":
                a["sets"] = [dict(position=1, load={"kind": "unknown"}, duration=a["duration"], distance=a["distance"])]
            if part := saved_part(a):
                written.append(part)
        for a in written:
            if a.get("group"):
                members.setdefault(a["group"], []).append(a)
        for a in written:
            group = a.get("group")
            grouped = len(members.get(group, [])) > 1
            key = self.exercise(a)
            a["saved_identity"] = key
            sets = [dict(id=ids.get(f'{a["id"]}:{row["position"]}'), **result(row, grouped)) for row in a["sets"]]
            activity = dict(id=ids.get(a["id"]), kind=a["kind"], exercise_id=key, sets=sets,
                            notes=a.get("notes"), skipped=a.get("skipped", False))
            if grouped:
                if a is members[group][0]:
                    entries.append(dict(kind=a["group_kind"], members=[], id=ids.get("group:" + group)))
                entries[-1]["members"].append(activity)
            else:
                entries.append(activity)
        draft = WorkoutEntry(logged_on=r["logged_on"], approximate_date=r.get("date_precision") == "approximate",
            description=r["label"], notes="\n".join(r["notes"]) or None, started_at=clock(r.get("start_time")),
            ended_at=clock(r.get("end_time")), assignment="assign" if block else "unassign" if r.get("unassigned") else "auto",
            block_id=block, week=r.get("week"), days=r.get("days", []), entries=entries)
        entries, _, _ = normalize_entries(self.account, draft, old)
        e["written"] = written
        data = dict(entries=entries, explicitly_unassigned=bool(r.get("unassigned")))
        if old:
            session = draft.model_dump()
            apply_workout(self.account, old, dict(data, session=session, boundary_edits=[],
                          after=dict(session, explicitly_unassigned=data["explicitly_unassigned"])))
            return old["id"]
        return insert_workout(self.account, draft, data, block, item["record"].get("logged_on"))

    def body(self, e):
        kind, r = self.plan.kind, e["record"]
        draft = body_draft(kind, r)
        columns = dict(logged_on=draft.logged_on, notes=draft.notes)
        if kind == "bodyweight":
            columns.update(weight=draft.weight.value, unit=draft.weight.unit, recorded_at=draft.recorded_at,
                           approximate=draft.approximate, date_precision={"month": "month", "approximate": "approximate"}
                           .get(r["date_precision"], "exact"))
        elif kind == "measurements":
            v = draft.readings[0]
            columns.update(site=draft.site, side=v.side, flexed=v.flexed, approximate=v.approximate,
                           measurement=v.value, unit=v.unit, approximate_date=r["date_precision"] == "approximate")
        else:
            columns.update(draft.model_dump(exclude={"kind"}))
        if e["target"]:
            key = UUID(e["target"])
            old = record(self.account, kind, key)
            capture(self.account, kind, key, old["revision"], values_for(kind, old), "edit")
            update_values(self.db, TABLES[kind], self.owner, key, columns)
            return key
        return insert_values(self.db, TABLES[kind], dict(columns, user_id=self.owner))

    def retain(self, e, key):
        kind, item = self.plan.kind, e["item"]
        occurrence = item.get("occurrence")
        pending = None
        applied = e["action"] in {"new", "update"}
        if e["pending"]:
            # A held replacement can have completely different activities. Only
            # bind child IDs once this interpretation actually entered history.
            if key and applied:
                row = record(self.account, kind, key)
                item.update(target=str(key), base=dict(revision=row["revision"], values=values_for(kind, row)))
                if kind == "workouts":
                    ids = {}
                    for a, saved in zip(e["written"], row["activities"], strict=True):
                        ids[a["id"]] = str(saved["id"])
                        if saved["group_id"]:
                            ids["group:" + a["group"]] = str(saved["group_id"])
                        item.setdefault("identities", {})[a["id"]] = a["saved_identity"]
                        for s, stored in zip(a["sets"], saved["sets"], strict=True):
                            ids[f'{a["id"]}:{s["position"]}'] = str(stored["id"])
                    item["ids"] = ids
                    item["membership"] = {k: e["record"].get(k) for k in ("week", "days", "unassigned")}
                    item["membership"]["block_id"] = str(row["block_id"]) if row["block_id"] else None
            if any(q["id"] in e["pending"] and q["code"] in {"closure", "displaced"} for q in self.plan.questions):
                item["closure_start"] = e.get("closure_start") or item.get("closure_start")
            else:
                item.pop("closure_start", None)
            item["pending_block"] = any(q["id"] in e["pending"] and q["code"] in {"block", "program"}
                                        for q in self.plan.questions)
            if self.plan.state["moves"] and not self.plan.moves:
                item["moves"] = self.plan.state["moves"]
            else:
                item.pop("moves", None)
            item["passages"] = [p for p in self.plan.state["passages"] if p["id"] in item["sources"]]
            pending = Jsonb(item)
        decisions = Jsonb(dict(action=e["action"], answers=item["answers"], date=item.get("date"),
                               fallback=self.plan.state.get("fallback"),
                               import_year=self.plan.state.get("import_year"), sources=item["sources"]))
        column = REVISION_KEYS[kind]
        if occurrence:
            self.db.execute(f"""UPDATE source_occurrences SET {column}=%s,pending=%s,decisions=%s
                WHERE user_id=%s AND id=%s""", (key, pending, decisions, self.owner, occurrence))
        else:
            occurrence = self.db.execute(f"""
                INSERT INTO source_occurrences(user_id,upload_id,excerpt,original_date,fingerprint,decisions,pending,{column})
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                (self.owner, self.upload, item["excerpt"], item["record"].get("original_date"),
                 bytes.fromhex(item["fingerprint"]), decisions, pending, key)).fetchone()[0]
        if key and applied and kind == "workouts":
            self.db.execute("INSERT INTO workout_sources VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                            (self.owner, key, occurrence))
            if pending:
                # Linking evidence advances the parent revision too.
                self.db.execute("""UPDATE source_occurrences SET pending=jsonb_set(pending,'{base,revision}',
                    (SELECT to_jsonb(revision) FROM workouts WHERE user_id=%s AND id=%s))
                    WHERE user_id=%s AND id=%s""", (self.owner, key, self.owner, occurrence))

    def apply(self, selected=None):
        entries = [e for e in self.plan.entries if selected is None or e["id"] in selected]
        for move in self.plan.moves:
            assign_workout(self.account, UUID(move["id"]), logged_on=move["date"], approximate_date=False,
                           block_id=move.get("block_id"), explicitly_unassigned=move.get("unassigned", False),
                           week=move.get("week"), days=move.get("days", []))
        for label, spec in self.plan.proposals.items():
            if not any(e["record"].get("create_block") == label for e in entries):
                continue
            fields = {k: spec.get(k) for k in ("name", "starts_on", "ends_on", "goal", "notes")}
            self.blocks[label] = insert_values(self.db, "blocks", dict(user_id=self.owner, **fields))
        for closure in self.plan.closures:
            e = next((e for e in entries if e["id"] == closure["record"]), None)
            if not e:
                continue
            update_values(self.db, "blocks", self.owner, closure["id"], dict(ends_on=closure["end"]))
            for row in closure["displaced"]:
                target = row["to"]
                if target == "new":
                    target = self.blocks.get(e["record"].get("create_block"), e["record"].get("block_id"))
                assign_workout(self.account, UUID(row["id"]), logged_on=row["date"],
                               approximate_date=row["approximate"], block_id=None if target == "none" else target,
                               explicitly_unassigned=target == "none", week=None, days=[])
        saved = {}
        for e in entries:
            if e.get("linked") or e.get("deleted") and e["action"] == "omitted":
                continue
            check(e["action"] != "conflict", "Review the changed source first.")
            key = UUID(e["target"]) if e["target"] else None
            if e["action"] in {"new", "update"}:
                try:
                    key = self.workout(e) if self.plan.kind_workout else self.body(e)
                except ValidationError as error:
                    raise HTTPException(422, "Correct this entry before saving. " + error.errors()[0]["msg"]) from None
            if not key and e["item"].get("reviewed") and e["action"] == "withheld":
                key = UUID(e["item"]["reviewed"]["id"])
            self.retain(e, key)
            if key:
                saved[e["id"]] = key
        for order in self.plan.orders:
            candidates = [saved[k] if k in saved else UUID(k) for k in order["ids"]]
            latest = candidates[order["ids"].index(order["latest"])]
            self.db.execute("""INSERT INTO weigh_in_order VALUES (%s,%s,%s,%s)
                ON CONFLICT (user_id,logged_on) DO UPDATE SET latest_id=excluded.latest_id,candidates=excluded.candidates""",
                (self.owner, order["date"], latest, candidates))
