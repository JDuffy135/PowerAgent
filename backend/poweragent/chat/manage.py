"""Explicit lifter controls. No model has access to these writes."""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from psycopg.types.json import Jsonb
from pydantic import Field

from poweragent.accounts.auth import Owner, ExpectedAccount
from poweragent.chat import memory
from poweragent.search.wording import phrase_pattern
from poweragent.training.exercises import exercise
from poweragent.training.periods import Input, permitted, rows

router = APIRouter()


class Action(Input):
    submission_id: UUID
    action: Literal["remember", "replace", "pin", "correct", "meaning", "edit", "forget", "archive"]
    id: UUID | None = None
    revision: int | None = None
    request_id: UUID | None = None
    line: int = Field(0, ge=0)
    exercise_id: UUID | None = None
    statement: str = Field("", max_length=4000)
    wording: str = Field("", max_length=500)
    context: str = Field("", max_length=500)
    note_id: UUID | None = None
    field: str | None = None


def check(condition, message="Check the memory and its source.", status=422):
    if not condition:
        raise HTTPException(status, message)


def interpretation(account, data, old):
    found = rows(account, """SELECT * FROM chat_requests WHERE user_id=%s AND id=%s
        AND status='complete' AND NOT excluded AND reply IS NOT NULL""", (data.request_id,))
    check(found, "Answer unavailable.", 404)
    turn = found[0]
    lines = turn["reply"]["lines"] + turn["reply"]["evidence"]
    check(data.line < len(lines) and lines[data.line].get("inference"))
    statement = lines[data.line]["text"]
    # A passage quoted in the statement leaves with its record. See delete_source.
    plan = {**turn["plan"], "quotes": [s["id"] for s in lines[data.line]["sources"]]}
    links = memory.links_for(turn["reply"])
    stamp = memory.version(account, plan, links)
    check(stamp and stamp == turn["evidence_version"], "Evidence changed. Run again first.", 409)
    if old:
        check(old["kind"] == "interpretation" and old["status"] == "needs_review" and
              turn["selection"].get("review") == str(old["id"]) and
              turn["selection"].get("revision") == old["revision"], "Review a fresh comparison first.", 409)
        key = old["id"]
        memory.suppress(account, key)
        account.db.execute("DELETE FROM memory_support WHERE user_id=%s AND memory_id=%s", (account.user_id, key))
        account.db.execute("""UPDATE memories SET statement=%s,evidence=%s,evidence_version=%s,scope=%s,
            status='active',discussed=current_date,origin='Assistant inference' WHERE user_id=%s AND id=%s""",
            (statement, Jsonb(links), stamp, Jsonb(plan), account.user_id, key))
    else:
        check(not turn["selection"].get("review"), "Confirm replacement on the existing memory.", 409)
        existing = rows(account, """SELECT m.id FROM memories m JOIN memory_support s
            ON (s.user_id,s.memory_id)=(m.user_id,m.id) WHERE m.user_id=%s AND s.request_id=%s
            AND m.kind='interpretation' AND m.statement=%s""", (data.request_id, statement))
        if existing:
            return existing[0]["id"]
        key, = account.db.execute("""INSERT INTO memories(user_id,kind,statement,origin,exercise_id,scope,evidence,evidence_version)
            VALUES (%s,'interpretation',%s,'Assistant inference',%s,%s,%s,%s) RETURNING id""",
            (account.user_id, statement, turn["exercise_id"], Jsonb(plan), Jsonb(links), stamp)).fetchone()
    memory.support(account, key, turn["id"])
    return key


def save(account, data):
    action, key = data.action, data.id
    text, phrase, context = (v.strip() for v in (data.statement, data.wording, data.context))
    check(not any("\x00" in v for v in (text, phrase, context)))
    db, owner = account.db, account.user_id
    old = None
    if action in ("replace", "edit", "forget", "archive", "meaning"):
        memory.refresh(account)
        old = memory.get(account, key)
        check(data.revision == old["revision"], "Memory changed. Review the current version.", 409)
    if action in ("remember", "replace"):
        return interpretation(account, data, old)
    if action == "forget":
        memory.suppress(account, key)
        db.execute("DELETE FROM memories WHERE user_id=%s AND id=%s", (owner, key))
        return key
    if action == "archive":
        check(old["kind"] in ("decision", "preference"))
        db.execute("UPDATE memories SET status='historical' WHERE user_id=%s AND id=%s", (owner, key))
        return key
    check(text)
    if action == "edit":
        if old["kind"] == "meaning":
            check(phrase and context)
        else:
            phrase, context = old["wording"], old["context"]
        memory.suppress(account, key)
        selected = memory.named(account, text) if old["kind"] in ("preference", "decision") else old["exercise_id"]
        db.execute("""UPDATE memories SET statement=%s,wording=%s,context=%s,exercise_id=%s,
            origin='Lifter correction' WHERE user_id=%s AND id=%s""",
            (text, phrase, context, selected, owner, key))
        return key
    if action == "pin":
        exercise(account, data.exercise_id)
        check(not rows(account, "SELECT id FROM memories WHERE user_id=%s AND exercise_id=%s AND kind='pin'",
                       (data.exercise_id,)), "A pin already exists. Edit the saved pin.", 409)
        return db.execute("""INSERT INTO memories(user_id,kind,statement,origin,exercise_id)
            VALUES (%s,'pin',%s,'Lifter',%s) RETURNING id""", (owner, text, data.exercise_id)).fetchone()[0]
    if action == "meaning":
        check(old["kind"] == "correction" and context and phrase)
        return db.execute("""INSERT INTO memories(user_id,kind,statement,origin,wording,context,exercise_id)
            VALUES (%s,'meaning',%s,'Lifter',%s,%s,%s) RETURNING id""",
            (owner, text, phrase, context, old["exercise_id"])).fetchone()[0]
    result = rows(account, """SELECT * FROM training_notes WHERE user_id=%s AND note_id=%s AND field=%s""",
                  (data.note_id, data.field))
    check(result, "Note unavailable.", 404)
    note = result[0]
    check(note["revision"] == data.revision and phrase and phrase_pattern(phrase).search(note["content"]),
          "Check the wording against the current note.", 409)
    check(not rows(account, """SELECT id FROM memories WHERE user_id=%s AND note_id=%s AND field=%s AND wording=%s""",
                   (data.note_id, data.field, phrase)), "Edit the existing correction.", 409)
    link = dict(kind=note["kind"], id=str(note["source_id"]), date=str(note["first_on"]), revision=data.revision,
                **{k: str(note[k]) for k in ("activity_id", "set_id") if note[k]})
    return db.execute("""INSERT INTO memories(user_id,kind,statement,origin,wording,context,exercise_id,
        note_id,field,evidence,evidence_version) VALUES (%s,'correction',%s,'Lifter',%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
        (owner, text, phrase, context, note["exercise_id"], data.note_id, data.field, Jsonb([link]), str(note["digest"]))).fetchone()[0]


@router.get("/memories")
def listing(account: Owner, expected: ExpectedAccount):
    permitted(account, expected, lock=True)
    return memory.memories(account)


@router.post("/memories")
def change(data: Action, account: Owner, expected: ExpectedAccount):
    permitted(account, expected, lock=True)
    outcome = rows(account, "SELECT result_id FROM memory_actions WHERE user_id=%s AND id=%s", (data.submission_id,))
    if outcome:
        return {"id": outcome[0]["result_id"]}
    key = save(account, data)
    account.db.execute("INSERT INTO memory_actions VALUES (%s,%s,%s)", (account.user_id, data.submission_id, key))
    return {"id": key}


class Deletion(Input):
    conversation_id: UUID
    token: str | None = None


@router.post("/delete")
def delete(data: Deletion, account: Owner, expected: ExpectedAccount):
    permitted(account, expected, lock=True)
    cid = str(data.conversation_id)
    messages = rows(account, """SELECT id,question,reply,status,anchor FROM chat_requests
        WHERE user_id=%s AND conversation_id=%s ORDER BY submitted,id""", (data.conversation_id,))
    check(messages, "Conversation unavailable.", 404)
    result = {"messages": messages, "summaries": [], "remove": [], "keep": []}
    for item in memory.memories(account):
        chats = {s["conversation_id"] for s in item["messages"]}
        if cid in chats:
            result["remove" if chats == {cid} else "keep"].append(item)
    token = memory.digest(result)
    if data.token is None:
        return {**result, "token": token}
    check(token == data.token, "The conversation or its memories changed. Preview again.", 409)
    db, owner = account.db, account.user_id
    deleted = [x["id"] for x in messages]
    lost = [x["id"] for x in result["remove"]]
    memory.exclude(account, deleted + lost, remove=True)
    db.execute("DELETE FROM memories WHERE user_id=%s AND id=ANY(%s)", (owner, lost))
    db.execute("UPDATE memories SET revision=revision+1 WHERE user_id=%s AND id=ANY(%s)",
               (owner, [x["id"] for x in result["keep"]]))
    db.execute("INSERT INTO chat_retired SELECT %s,unnest(%s::uuid[]) ON CONFLICT DO NOTHING",
               (owner, [data.conversation_id, *deleted]))
    db.execute("DELETE FROM chat_requests WHERE user_id=%s AND conversation_id=%s", (owner, data.conversation_id))
    return {"deleted": data.conversation_id}
