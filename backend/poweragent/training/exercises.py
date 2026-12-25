"""Exercise identity and independent dated settings, scoped to the signed-in lifter."""
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from poweragent.accounts.auth import ExpectedAccount, Owner, account_info
from poweragent.accounts.profiles import CalendarDate

router = APIRouter(prefix="/api/exercises")
Role = Literal["competition", "variation", "accessory", "hypertrophy", "strength", "health"]
Muscle = Literal[
    "Pecs", "Front delts", "Side delts", "Rear delts", "Rotator cuff", "Lats", "Upper back",
    "Spinal erectors", "Biceps", "Triceps", "Forearms", "Core", "Quads", "Hamstrings", "Glutes",
    "Adductors", "Abductors", "Calves",
]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
SLOTS = {"squat": ("low_bar", "high_bar"), "deadlift": ("conventional", "sumo")}
GENERIC = {"squat": "squat", "squats": "squat", "bench": "bench", "bench press": "bench",
           "deadlift": "deadlift", "deadlifts": "deadlift"}
BASELINE = "-infinity"
EMPTY_MUSCLES = {"primary": [], "secondary": []}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Identity(Input):
    name: Label
    manufacturer: Label | None = None
    machine: Label | None = None
    grip: Label | None = None
    execution: Literal["unilateral", "bilateral"] | None = None
    distinguishing_label: Label | None = None
    resistance: Literal["unknown", "weight", "setting", "band", "fixed"] = "unknown"
    bodyweight: bool = False
    load_meaning: Literal["total", "per_hand", "per_side", "added", "assistance"] | None = None
    import_weight_unit: Literal["lb", "kg"] | None = None
    aliases: list[Label] = Field(default_factory=list, max_length=100)
    confirm_aliases: bool = False
    confirm_unit: bool = False

    @model_validator(mode="after")
    def check_resistance(self):
        if self.resistance != "weight" and (self.load_meaning or self.import_weight_unit):
            raise ValueError("Select weight resistance before setting load meaning or an import weight unit.")
        if len({alias_key(label) for label in self.aliases}) != len(self.aliases):
            raise ValueError("Enter each alias once.")
        return self


class IdentityCreate(Identity):
    creation_key: UUID | None = None


class IdentityEdit(Identity):
    revision: int = Field(ge=1)


class Muscles(Input):
    primary: list[Muscle] = Field(default_factory=list, max_length=18)
    secondary: list[Muscle] = Field(default_factory=list, max_length=18)

    @model_validator(mode="after")
    def separate_groups(self):
        if len(set(self.primary + self.secondary)) != len(self.primary + self.secondary):
            raise ValueError("Assign each muscle to at most one list.")
        return self


class Timing(Input):
    mode: Literal["dated", "all"]
    effective_on: CalendarDate | None = None
    revision: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def require_date(self):
        if (self.mode == "dated") != (self.effective_on is not None):
            raise ValueError("Choose an effective date for a dated change.")
        return self


class SettingEdit(Timing):
    setting: Literal["type", "muscles", "link"]
    role: Role | None = None
    muscles: Muscles | None = None
    target_id: UUID | None = None
    linked: bool | None = None

    @model_validator(mode="after")
    def match_setting(self):
        if self.setting == "type" and self.muscles is None and self.target_id is None and self.linked is None:
            return self
        if self.setting == "muscles" and self.muscles is not None and self.role is None and self.target_id is None and self.linked is None:
            return self
        if self.setting == "link" and self.target_id is not None and self.linked is not None and self.role is None and self.muscles is None:
            return self
        raise ValueError("Supply values for the selected setting only.")


class LinkDecision(Input):
    exercise_id: UUID
    target_id: UUID
    action: Literal["keep", "end", "redirect"]
    redirect_to: UUID | None = None

    @model_validator(mode="after")
    def require_target(self):
        if (self.action == "redirect") != (self.redirect_to is not None):
            raise ValueError("Choose a target for each redirected link.")
        return self


class Switch(Timing):
    slot: Literal["squat", "deadlift"]
    exercise_id: UUID
    outgoing_role: Role | None = "variation"
    incoming_role: Role | None = "competition"
    links: list[LinkDecision] = Field(default_factory=list)


def alias_key(label):
    return " ".join(label.casefold().split())


def display_name_key(label):
    key = alias_key(label.replace("-", " "))
    if key in {"low bar squats", "high bar squats"}:
        return key.removesuffix("s")
    return key


def library_info(account, expected, *, lock=False):
    info = account_info(account, expected)
    if not info["setup_complete"]:
        raise HTTPException(409, "Finish profile setup first.")
    info["revision"] = account.db.execute(
        "SELECT library_revision FROM accounts WHERE user_id=%s" + (" FOR UPDATE" if lock else ""),
        (account.user_id,)).fetchone()[0]
    return info


def bump(account):
    account.db.execute("UPDATE accounts SET library_revision=library_revision+1 WHERE user_id=%s",
                       (account.user_id,))


def exercise(account, exercise_id):
    with account.db.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute("SELECT * FROM exercises WHERE user_id=%s AND id=%s",
                             (account.user_id, exercise_id)).fetchone()
    if not row:
        raise HTTPException(404, "Exercise unavailable.")
    return row


def preferences(account, as_of):
    with account.db.cursor(row_factory=dict_row) as cursor:
        return cursor.execute("""
            SELECT DISTINCT ON (p.slot) p.slot,e.id,e.name,e.starter_key,p.effective_on::text AS effective_on
            FROM competition_preferences p JOIN exercises e ON (e.user_id,e.id)=(p.user_id,p.exercise_id)
            WHERE p.user_id=%s AND p.effective_on <= %s ORDER BY p.slot, p.effective_on DESC
        """, (account.user_id, as_of)).fetchall()


def resolved_settings(account, exercise_id, as_of):
    """Shared lookup for an exercise occurrence, including backfilled workouts."""
    rows = account.db.execute("""
        SELECT DISTINCT ON (setting) setting,value FROM exercise_settings
        WHERE user_id=%s AND exercise_id=%s AND effective_on <= %s
        ORDER BY setting,effective_on DESC
    """, (account.user_id, exercise_id, as_of)).fetchall()
    settings = {"type": None, "muscles": EMPTY_MUSCLES, **dict(rows)}
    with account.db.cursor(row_factory=dict_row) as cursor:
        settings["links"] = cursor.execute("""
            SELECT e.id,e.name FROM (
                SELECT DISTINCT ON (target_id) target_id,linked FROM exercise_links
                WHERE user_id=%s AND exercise_id=%s AND effective_on <= %s
                ORDER BY target_id,effective_on DESC
            ) l JOIN exercises e ON e.user_id=%s AND e.id=l.target_id
            WHERE l.linked ORDER BY e.name,e.id
        """, (account.user_id, exercise_id, as_of, account.user_id)).fetchall()
    return settings


@router.get("")
def list_exercises(account: Owner, expected: ExpectedAccount,
                   q: Annotated[str, Query(max_length=160)] = "", on: date | None = None):
    info = library_info(account, expected)
    as_of = on or info["today"]
    with account.db.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute("""
            SELECT e.*, coalesce(a.labels, ARRAY[]::text[]) AS aliases,
                (SELECT value FROM exercise_settings h
                 WHERE (h.user_id,h.exercise_id)=(e.user_id,e.id) AND setting='type'
                 AND effective_on <= %s ORDER BY effective_on DESC LIMIT 1) AS type
            FROM exercises e LEFT JOIN LATERAL (
                SELECT array_agg(label ORDER BY alias_key) AS labels,
                       array_agg(alias_key) AS search_keys
                FROM exercise_aliases WHERE (user_id,exercise_id)=(e.user_id,e.id)
            ) a ON true
            WHERE e.user_id=%s AND (
                strpos(lower(e.name),lower(%s)) > 0
                OR EXISTS (SELECT 1 FROM unnest(a.search_keys) k WHERE strpos(k,%s) > 0))
            ORDER BY lower(e.name),e.id
        """, (as_of, account.user_id, q.strip(), alias_key(q))).fetchall()
    return {"exercises": rows, "preferences": preferences(account, as_of),
            "revision": info["revision"], "today": info["today"]}


@router.get("/match")
def match_name(name: Label, on: date, account: Owner, expected: ExpectedAccount):
    library_info(account, expected)
    key = alias_key(name)
    alias = account.db.execute("""
        SELECT exercise_id FROM exercise_aliases WHERE user_id=%s AND alias_key=%s
    """, (account.user_id, key)).fetchone()
    slot = GENERIC.get(key)
    if slot:
        preference = next((row for row in preferences(account, on) if row["slot"] == slot), None)
        return {"alias": alias[0] if alias else None, "preference": preference,
                "alias_conflict": bool(alias and preference and alias[0] != preference["id"]),
                "requires_review": not alias or preference is None or alias[0] != preference["id"]}
    normalized = display_name_key(name)
    matches = account.db.execute("""
        SELECT id,name FROM exercises WHERE user_id=%s ORDER BY id
    """, (account.user_id,)).fetchall()
    ids = [exercise_id for exercise_id, label in matches if display_name_key(label) == normalized]
    if alias and alias[0] not in ids:
        ids.append(alias[0])
    return {"matches": ids, "requires_review": len(ids) != 1}


@router.get("/{exercise_id}")
def detail(exercise_id: UUID, account: Owner, expected: ExpectedAccount, on: date | None = None):
    info = library_info(account, expected)
    row = exercise(account, exercise_id)
    row["aliases"] = [label for label, in account.db.execute("""
        SELECT label FROM exercise_aliases WHERE user_id=%s AND exercise_id=%s ORDER BY alias_key
    """, (account.user_id, exercise_id))]
    as_of = on or info["today"]
    return {**row, **resolved_settings(account, exercise_id, as_of), "on": as_of}


def save_identity(account, data, current=None):
    db = account.db
    owner = account.user_id
    if isinstance(data, IdentityCreate) and data.creation_key:
        existing = db.execute("SELECT id FROM exercises WHERE user_id=%s AND creation_key=%s",
                              (owner, data.creation_key)).fetchone()
        if existing:
            return {"id": existing[0]}
    previous = []
    if current:
        previous = [label for label, in db.execute("""
            SELECT label FROM exercise_aliases WHERE user_id=%s AND exercise_id=%s
        """, (owner, current["id"]))]
    new_aliases = set(data.aliases) - set(previous)
    if new_aliases and not data.confirm_aliases:
        raise HTTPException(422, "Confirm that the new aliases can be reused for this exercise.")
    if data.import_weight_unit and not data.confirm_unit and (
        not current or current["import_weight_unit"] != data.import_weight_unit
    ):
        raise HTTPException(422, "Confirm the reusable import weight unit.")
    fields = data.model_dump(exclude={"aliases", "confirm_aliases", "confirm_unit", "revision"})
    if data.resistance == "weight" and not data.load_meaning:
        fields["load_meaning"] = "added" if data.bodyweight else "total"

    if current:
        assignments = ", ".join(f"{key}=%({key})s" for key in fields)
        key = current["id"]
        db.execute(f"UPDATE exercises SET {assignments} WHERE user_id=%(owner)s AND id=%(id)s",
                   {**fields, "owner": owner, "id": key})
        db.execute("DELETE FROM exercise_aliases WHERE user_id=%s AND exercise_id=%s", (owner, key))
    else:
        columns = ", ".join(fields)
        values = ", ".join(f"%({key})s" for key in fields)
        key = db.execute(f"INSERT INTO exercises (user_id,{columns}) VALUES (%(owner)s,{values}) RETURNING id",
                         {**fields, "owner": owner}).fetchone()[0]
    for label in data.aliases:
        row = db.execute("""
            INSERT INTO exercise_aliases VALUES (%s,%s,%s,%s)
            ON CONFLICT DO NOTHING RETURNING alias_key
        """, (owner, key, label, alias_key(label))).fetchone()
        if not row:
            raise HTTPException(409, "An alias already belongs to another exercise.")
    bump(account)
    return {"id": key}


@router.post("")
def create(data: IdentityCreate, account: Owner, expected: ExpectedAccount):
    library_info(account, expected, lock=True)
    return save_identity(account, data)


@router.post("/{exercise_id}/identity")
def edit_identity(exercise_id: UUID, data: IdentityEdit, account: Owner, expected: ExpectedAccount):
    library_info(account, expected, lock=True)
    current = exercise(account, exercise_id)
    if data.revision != current["revision"]:
        raise HTTPException(409, "Exercise changed. Reload it and review your edits.")
    return save_identity(account, data, current)


def history(account, exercise_id, setting, target=None):
    if setting == "link":
        rows = account.db.execute("""
            SELECT effective_on::text,linked FROM exercise_links
            WHERE user_id=%s AND exercise_id=%s AND target_id=%s ORDER BY effective_on
        """, (account.user_id, exercise_id, target))
    else:
        rows = account.db.execute("""
            SELECT effective_on::text,value FROM exercise_settings
            WHERE user_id=%s AND exercise_id=%s AND setting=%s ORDER BY effective_on
        """, (account.user_id, exercise_id, setting))
    return [{"on": on, "value": value} for on, value in rows]


def dated_value(timeline, on, default):
    prior = [row["value"] for row in timeline if row["on"] == BASELINE or row["on"] <= on]
    return prior[-1] if prior else default


def change(account, exercise_id, setting, value, on, target=None, preserve_at=None):
    timeline = history(account, exercise_id, setting, target)
    fallback = {"type": None, "link": False, "muscles": EMPTY_MUSCLES}[setting]
    before = dated_value(timeline, on, fallback)
    next_on = next((row["on"] for row in timeline if row["on"] != BASELINE and row["on"] > on), None)
    until = min(d for d in (next_on, preserve_at) if d) if on != BASELINE and (next_on or preserve_at) else None
    dates = [day for day, in account.db.execute("""
        SELECT DISTINCT w.logged_on FROM workouts w JOIN activities a
            ON (a.user_id,a.workout_id)=(w.user_id,w.id)
        WHERE w.user_id=%s AND a.exercise_id=%s AND w.logged_on >= %s
            AND (%s::date IS NULL OR w.logged_on < %s) ORDER BY w.logged_on
    """, (account.user_id, exercise_id, on, until, until))]
    return {
        "exercise_id": exercise_id, "setting": setting, "target_id": target, "from": on,
        "until": until, "workout_dates": dates,
        "before": before, "after": value,
        "replaces": timeline if on == BASELINE else [row for row in timeline if row["on"] == on],
        "restore": {"on": preserve_at, "value": dated_value(timeline, preserve_at, fallback)}
        if preserve_at and not any(row["on"] == preserve_at for row in timeline) else None,
    }


def write_change(account, plan):
    owner = account.user_id
    source = plan["exercise_id"]
    setting = plan["setting"]
    target = plan["target_id"]
    on = plan["from"]
    db = account.db
    if setting == "link":
        prefix = (owner, source, target)
        if on == BASELINE:
            db.execute("DELETE FROM exercise_links WHERE user_id=%s AND exercise_id=%s AND target_id=%s", prefix)
        statement = """
            INSERT INTO exercise_links VALUES (%s,%s,%s,%s,%s)
            ON CONFLICT (user_id,exercise_id,target_id,effective_on) DO UPDATE SET linked=EXCLUDED.linked
        """
        serialize = bool
    else:
        prefix = (owner, source, setting)
        if on == BASELINE:
            db.execute("DELETE FROM exercise_settings WHERE user_id=%s AND exercise_id=%s AND setting=%s", prefix)
        statement = """
            INSERT INTO exercise_settings VALUES (%s,%s,%s,%s,%s)
            ON CONFLICT (user_id,exercise_id,setting,effective_on) DO UPDATE SET value=EXCLUDED.value
        """
        serialize = Jsonb
    db.execute(statement, (*prefix, on, serialize(plan["after"])))
    if restore := plan["restore"]:
        db.execute(statement, (*prefix, restore["on"], serialize(restore["value"])))


def effective(data):
    return data.effective_on.isoformat() if data.effective_on else BASELINE


def check_preview(data, info):
    if data.revision != info["revision"]:
        raise HTTPException(409, "Exercise library changed. Preview the change again.")


def validate_link(account, source, target, on, after):
    exercise(account, target)
    if source == target:
        raise HTTPException(422, "Choose a different exercise for the link target.")
    settings = resolved_settings(account, target, on)
    if after and settings["type"] != "competition":
        raise HTTPException(422, "The target must be a competition lift on the effective date.")


def setting_plan(account, exercise_id, data):
    row = exercise(account, exercise_id)
    on = effective(data)
    if data.setting == "link":
        validate_link(account, exercise_id, data.target_id, on, data.linked)
    value = {"type": data.role, "muscles": data.muscles.model_dump() if data.muscles else None,
             "link": data.linked}[data.setting]
    plan = change(account, exercise_id, data.setting, value, on, data.target_id)
    plan["exercise_name"] = row["name"]
    return plan


@router.post("/{exercise_id}/settings/preview")
def preview_setting(exercise_id: UUID, data: SettingEdit, account: Owner, expected: ExpectedAccount):
    info = library_info(account, expected, lock=True)
    return {"revision": info["revision"], "changes": [setting_plan(account, exercise_id, data)]}


@router.post("/{exercise_id}/settings")
def save_setting(exercise_id: UUID, data: SettingEdit, account: Owner, expected: ExpectedAccount):
    check_preview(data, library_info(account, expected, lock=True))
    write_change(account, setting_plan(account, exercise_id, data))
    bump(account)
    return {"ok": True}


def affected_links(account, outgoing, incoming, on):
    with account.db.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute("""
            SELECT DISTINCT ON (l.exercise_id,l.target_id) l.exercise_id,l.target_id,
                e.name AS exercise_name, t.name AS target_name
            FROM exercise_links l
            JOIN exercises e ON (l.user_id,l.exercise_id)=(e.user_id,e.id)
            JOIN exercises t ON (l.user_id,l.target_id)=(t.user_id,t.id)
            WHERE l.user_id=%(owner)s AND (l.target_id=%(outgoing)s OR l.exercise_id=%(incoming)s)
                AND CASE WHEN %(on)s='-infinity' THEN l.linked ELSE
                    l.effective_on <= %(on)s::date AND l.linked AND NOT EXISTS (
                        SELECT 1 FROM exercise_links later
                        WHERE (later.user_id,later.exercise_id,later.target_id)=
                            (l.user_id,l.exercise_id,l.target_id)
                        AND later.effective_on > l.effective_on AND later.effective_on <= %(on)s::date
                    ) END
            ORDER BY l.exercise_id,l.target_id,l.effective_on DESC
        """, {"owner": account.user_id, "outgoing": outgoing,
              "incoming": incoming, "on": on}).fetchall()
    return rows


def switch_plan(account, data):
    db = account.db
    on = effective(data)
    incoming = exercise(account, data.exercise_id)
    if incoming["starter_key"] not in SLOTS[data.slot]:
        raise HTTPException(422, "Choose a competition exercise for this slot.")
    timeline = [{"on": when, "value": key, "name": name} for when, key, name in db.execute("""
        SELECT p.effective_on::text,p.exercise_id,e.name
        FROM competition_preferences p JOIN exercises e ON (p.user_id,p.exercise_id)=(e.user_id,e.id)
        WHERE p.user_id=%s AND p.slot=%s ORDER BY p.effective_on
    """, (account.user_id, data.slot))]
    outgoing_id = dated_value(timeline, on, None)
    if outgoing_id is None or (outgoing_id == incoming["id"] and data.mode == "dated"):
        raise HTTPException(422, "Choose a different exercise for an existing competition preference.")
    if data.mode == "all" and outgoing_id == incoming["id"]:
        outgoing_id = next((row["value"] for row in reversed(timeline) if row["value"] != incoming["id"]), outgoing_id)
    outgoing = exercise(account, outgoing_id)
    next_on = next((row["on"] for row in timeline if row["on"] > on), None) if data.mode == "dated" else None
    outgoing_ids = {row["value"] for row in timeline} if data.mode == "all" else {outgoing_id}
    outgoing_ids.discard(incoming["id"])
    changes = []
    links = {}
    for old_id in sorted(outgoing_ids, key=str):
        old = exercise(account, old_id)
        changes.append({**change(account, old_id, "type", data.outgoing_role, on, preserve_at=next_on),
                        "exercise_name": old["name"]})
        for link in affected_links(account, old_id, incoming["id"], on):
            links[(link["exercise_id"], link["target_id"])] = link
    if not outgoing_ids:
        for link in affected_links(account, None, incoming["id"], on):
            links[(link["exercise_id"], link["target_id"])] = link
    changes.append({**change(account, incoming["id"], "type", data.incoming_role, on, preserve_at=next_on),
                    "exercise_name": incoming["name"]})
    type_overrides = {row["exercise_id"]: row["after"] for row in changes}
    with db.cursor(row_factory=dict_row) as cursor:
        candidates = cursor.execute("""
            SELECT e.id,e.name,(
                SELECT value #>> '{}' FROM exercise_settings
                WHERE (user_id,exercise_id)=(e.user_id,e.id) AND setting='type' AND effective_on<=%s
                ORDER BY effective_on DESC LIMIT 1
            ) AS role
            FROM exercises e WHERE e.user_id=%s ORDER BY e.name,e.id
        """, (on, account.user_id)).fetchall()
    targets = [{"id": row["id"], "name": row["name"]} for row in candidates
               if type_overrides.get(row["id"], row["role"]) == "competition"]
    for pair, link in links.items():
        link_plan = change(account, pair[0], "link", False, on, pair[1], next_on)
        link.update({"from": on, "until": link_plan["until"], "replaces": link_plan["replaces"]})
    aliases = [label for label, key in db.execute("""
        SELECT label,alias_key FROM exercise_aliases
        WHERE user_id=%s AND exercise_id<>%s ORDER BY alias_key
    """, (account.user_id, incoming["id"])) if GENERIC.get(key) == data.slot]
    return {"changes": changes, "links": list(links.values()), "alias_conflicts": aliases,
            "redirect_targets": targets,
            "outgoing": outgoing["name"], "incoming": incoming["name"], "incoming_id": incoming["id"],
            "from": on, "until": next_on,
            "replaces": timeline if data.mode == "all" else [row for row in timeline if row["on"] == on]}


@router.post("/competition/preview")
def preview_switch(data: Switch, account: Owner, expected: ExpectedAccount):
    info = library_info(account, expected, lock=True)
    return {"revision": info["revision"], **switch_plan(account, data)}


@router.post("/competition/confirm")
def confirm_switch(data: Switch, account: Owner, expected: ExpectedAccount):
    check_preview(data, library_info(account, expected, lock=True))
    plan = switch_plan(account, data)
    on = plan["from"]
    expected_links = {(row["exercise_id"], row["target_id"]) for row in plan["links"]}
    provided = {(item.exercise_id, item.target_id): item for item in data.links}
    if expected_links != set(provided) or len(provided) != len(data.links):
        raise HTTPException(422, "Confirm a decision for every affected link.")
    link_changes = {}
    for pair, item in provided.items():
        if item.action == "keep":
            continue
        link_changes[pair] = False
        if item.action == "redirect":
            if item.redirect_to == item.target_id or item.redirect_to == item.exercise_id:
                raise HTTPException(422, "Choose a different target for the redirect.")
            if item.redirect_to == data.exercise_id:
                if data.incoming_role != "competition":
                    raise HTTPException(422, "A redirect to the incoming exercise requires a competition role.")
            else:
                new_role = next((row for row in plan["changes"] if row["exercise_id"] == item.redirect_to), None)
                if new_role and new_role["after"] != "competition":
                    raise HTTPException(422, "A redirect requires a competition lift after the switch.")
                if not new_role:
                    validate_link(account, item.exercise_id, item.redirect_to, on, True)
    for item in data.links:
        if item.action == "redirect":
            pair = (item.exercise_id, item.redirect_to)
            if pair in link_changes and not link_changes[pair]:
                raise HTTPException(422, "A redirect conflicts with another link being ended.")
            link_changes[pair] = True
    for (source, target), linked in link_changes.items():
        plan["changes"].append(change(account, source, "link", linked, on, target, plan["until"]))
    for row in plan["changes"]:
        write_change(account, row)
    db = account.db
    if on == BASELINE:
        db.execute("DELETE FROM competition_preferences WHERE user_id=%s AND slot=%s",
                   (account.user_id, data.slot))
    db.execute("""
        INSERT INTO competition_preferences VALUES (%s,%s,%s,%s)
        ON CONFLICT (user_id,slot,effective_on) DO UPDATE SET exercise_id=EXCLUDED.exercise_id
    """, (account.user_id, data.slot, on, data.exercise_id))
    # Advance the profile revision so a stale Profile edit cannot change a preference.
    db.execute("UPDATE profiles SET revision=revision WHERE user_id=%s", (account.user_id,))
    bump(account)
    return {"ok": True}
