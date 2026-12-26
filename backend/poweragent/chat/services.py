"""Account-bound checkpoints. Polling and reconnects never schedule inference."""
from datetime import date
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException
from psycopg.types.json import Jsonb
from pydantic import Field

from poweragent.accounts.auth import Owner, ExpectedAccount
from poweragent.chat.selection import Input, Reference, chart, resolve
from poweragent.chat.workflow import GENERATION, run
from poweragent.training.periods import permitted, rows

router = APIRouter(prefix="/api/chat")


class Submission(Input):
    id: UUID
    conversation_id: UUID
    previous_id: UUID | None = None
    text: str = Field("", max_length=4000)
    reference: Reference | None = None
    choice: UUID | None = None
    retry: UUID | None = None
    replace: bool = False


def turns(account, key=None):
    account.db.execute("""
        UPDATE chat_requests SET status='stopped' WHERE user_id=%s AND status='active'
        AND (generation<>%s OR submitted < clock_timestamp() - interval '15 minutes')
    """, (account.user_id, GENERATION))
    return rows(account, """SELECT id,conversation_id,question,anchor,selection,status,plan,reply
        FROM chat_requests WHERE user_id=%s AND (%s::uuid IS NULL OR id=%s) ORDER BY submitted,id""", (key, key))


def public(item):
    return {**{key: item[key] for key in ("id", "conversation_id", "question", "status", "reply")},
            "attachment": item["selection"].get("reference"),
            "clarify": (item["plan"] or {}).get("clarify") if item["status"] == "waiting" else None}


@router.get("")
def history(account: Owner, expected: ExpectedAccount):
    permitted(account, expected)
    return [public(item) for item in turns(account)]


@router.get("/{key}")
def status(key: UUID, account: Owner, expected: ExpectedAccount):
    permitted(account, expected)
    if found := turns(account, key):
        return public(found[0])
    raise HTTPException(404, "Question unavailable.")


def prepare(account, data, saved):
    last = saved[-1] if saved else None
    if data.previous_id != (last["id"] if last else None):
        raise HTTPException(409, "Chat changed in another tab. Reopen Chat before sending.")
    if last and last["status"] == "active":
        raise HTTPException(409, "An answer is already in progress.")
    if last and last["conversation_id"] != data.conversation_id:
        if not data.replace:
            raise HTTPException(409, "Confirm starting a new conversation.")
        last = None
    anchor = date.today()
    question = data.text.strip()
    selection = {}
    if data.retry or data.choice:
        if not last or data.reference or question or (data.retry and data.choice):
            raise ValueError()
        original = last if data.choice else next((x for x in saved if x["id"] == data.retry), None)
        if not original:
            raise HTTPException(404, "Question unavailable.")
        selection = original["selection"]
        question, anchor = original["question"], original["anchor"]
        if data.choice:
            if last["status"] != "waiting":
                raise HTTPException(409, "This question has already been resolved.")
            pending = last["plan"]["clarify"]
            current = resolve(account, question, anchor, selection.get("previous"), selection.get("reference"),
                              selection.get("choices", {}), {"tool": last["plan"]["tool"]})
            if current.get("clarify") != pending or not any(opt["id"] == str(data.choice) for opt in pending["options"]):
                raise HTTPException(409, "Choices changed. Run the question again.")
            selection.setdefault("choices", {})[pending["field"]] = str(data.choice)
    elif data.reference:
        selection["reference"] = chart(account, data.reference)
    elif last and last["plan"]:
        selection["previous"] = {k: v for k, v in last["plan"].items()
                                 if k in ("tool", "metric", "filters", "slots", "source", "site", "body_ranges")}
    if not question or "\x00" in question:
        raise ValueError()
    return anchor, question, selection


@router.post("")
def submit(data: Submission, background: BackgroundTasks, account: Owner, expected: ExpectedAccount):
    permitted(account, expected, lock=True)
    saved = turns(account)
    for old in saved:
        if old["id"] == data.id:
            if old["conversation_id"] != data.conversation_id:
                raise HTTPException(409, "That request ID is in use.")
            return public(old)
    try:
        anchor, question, selection = prepare(account, data, saved)
    except ValueError:
        raise HTTPException(422, "Check the question and attached selection.") from None
    if saved and saved[-1]["conversation_id"] != data.conversation_id:
        account.db.execute("DELETE FROM chat_requests WHERE user_id=%s", (account.user_id,))
    account.db.execute("""
        INSERT INTO chat_requests(user_id,conversation_id,id,question,anchor,selection,generation,status)
        VALUES (%s,%s,%s,%s,%s,%s,%s,'active')
    """, (account.user_id, data.conversation_id, data.id, question, anchor, Jsonb(selection), GENERATION))
    background.add_task(run, account.user_id, expected, data.id)
    return public(turns(account, data.id)[0])
