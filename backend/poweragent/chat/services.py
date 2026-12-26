"""Account-bound checkpoints. Polling and reconnects never schedule inference."""
from datetime import date
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException
from psycopg.types.json import Jsonb
from pydantic import Field

from poweragent.accounts.auth import Owner, ExpectedAccount
from poweragent.chat import manage, memory
from poweragent.chat.selection import Input, Reference, chart, resolve
from poweragent.chat.workflow import GENERATION, RUNNING, run
from poweragent.training.periods import permitted, rows

router = APIRouter(prefix="/api/chat")
router.include_router(manage.router)


class Submission(Input):
    id: UUID
    conversation_id: UUID
    previous_id: UUID | None = None
    text: str = Field("", max_length=4000)
    reference: Reference | None = None
    choice: UUID | None = None
    retry: UUID | None = None
    review: UUID | None = None


def turns(account, key=None, conversation=None):
    account.db.execute("""
        UPDATE chat_requests SET status='stopped' WHERE user_id=%s AND status='active'
        AND (generation<>%s OR NOT id=ANY(%s) OR submitted < clock_timestamp() - interval '15 minutes')
    """, (account.user_id, GENERATION, list(RUNNING)))
    return rows(account, """SELECT id,conversation_id,question,anchor,selection,status,plan,reply,excluded,submitted
        FROM chat_requests WHERE user_id=%s AND (%s::uuid IS NULL OR id=%s) AND
        (%s::uuid IS NULL OR conversation_id=%s) ORDER BY submitted,id""", (key, key, conversation, conversation))


def public(item):
    return {**{key: item[key] for key in ("id", "conversation_id", "question", "status", "reply", "submitted", "excluded")},
            "review": item["selection"].get("review"),
            "attachment": item["selection"].get("reference"),
            "clarify": (item["plan"] or {}).get("clarify") if item["status"] == "waiting" else None}


@router.get("")
def history(account: Owner, expected: ExpectedAccount, conversation_id: UUID | None = None):
    permitted(account, expected)
    if conversation_id is None:
        latest = rows(account, """SELECT conversation_id FROM chat_requests WHERE user_id=%s
            ORDER BY submitted DESC,id DESC LIMIT 1""")
        if not latest:
            return []
        conversation_id = latest[0]["conversation_id"]
    saved = turns(account, conversation=conversation_id)
    if not saved:
        raise HTTPException(404, "Conversation unavailable.")
    return [public(item) for item in saved]


@router.get("/conversations")
def conversations(account: Owner, expected: ExpectedAccount):
    permitted(account, expected)
    return rows(account, """SELECT conversation_id AS id,max(submitted) AS updated,
        (array_agg(left(question,70) ORDER BY submitted,id))[1] AS title FROM chat_requests
        WHERE user_id=%s GROUP BY conversation_id ORDER BY updated DESC""")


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
    anchor = date.today()
    question = data.text.strip()
    selection = {}
    if data.review:
        memory.refresh(account)
        item = memory.get(account, data.review)
        if (item["status"] != "needs_review" or item["kind"] != "interpretation" or
                data.retry or data.choice or data.reference or question):
            raise HTTPException(409, "Review this memory again.")
        selection = {"review": str(data.review), "revision": item["revision"]}
        question = "Revisit the saved interpretation with current evidence."
    elif data.retry or data.choice:
        if not last or data.reference or question or (data.retry and data.choice):
            raise ValueError()
        original = last if data.choice else next((x for x in saved if x["id"] == data.retry), None)
        if not original or original["excluded"]:
            raise HTTPException(404, "Question unavailable.")
        selection = {**original["selection"], "repeat": str(original["id"])}
        question, anchor = original["question"], original["anchor"]
        if data.choice:
            if last["status"] != "waiting":
                raise HTTPException(409, "This question has already been resolved.")
            pending = last["plan"]["clarify"]
            current = resolve(account, question, anchor, selection.get("previous"), selection.get("reference"),
                              selection.get("choices", {}), {"tool": last["plan"].get("tool")})
            if current.get("clarify") != pending or not any(opt["id"] == str(data.choice) for opt in pending["options"]):
                raise HTTPException(409, "Choices changed. Run the question again.")
            selection.setdefault("choices", {})[pending["field"]] = str(data.choice)
    elif data.reference:
        selection["reference"] = chart(account, data.reference)
    elif (last and not last["excluded"] and last["plan"] and
          last["plan"].get("tool") not in ("history", "capture", "experiment")):
        selection["previous"] = {k: v for k, v in last["plan"].items()
                                 if k in ("tool", "metric", "filters", "slots", "source", "site", "body_ranges")}
    if not question or "\x00" in question:
        raise ValueError()
    return anchor, question, selection


@router.post("")
def submit(data: Submission, background: BackgroundTasks, account: Owner, expected: ExpectedAccount):
    permitted(account, expected, lock=True)
    if rows(account, "SELECT id FROM chat_retired WHERE user_id=%s AND id=ANY(%s)", ([data.id, data.conversation_id],)):
        raise HTTPException(409, "Conversation deleted. Start a new conversation.")
    if old := turns(account, data.id):
        if old[0]["conversation_id"] != data.conversation_id:
            raise HTTPException(409, "That request ID is in use.")
        return public(old[0])
    saved = turns(account, conversation=data.conversation_id)
    try:
        anchor, question, selection = prepare(account, data, saved)
    except ValueError:
        raise HTTPException(422, "Check the question and attached selection.") from None
    account.db.execute("""
        INSERT INTO chat_requests(user_id,conversation_id,id,question,anchor,selection,generation,status)
        VALUES (%s,%s,%s,%s,%s,%s,%s,'active')
    """, (account.user_id, data.conversation_id, data.id, question, anchor, Jsonb(selection), GENERATION))
    if selection.get("repeat"):
        account.db.execute("UPDATE chat_requests SET dependencies=ARRAY[%s] WHERE user_id=%s AND id=%s",
                           (UUID(selection["repeat"]), account.user_id, data.id))
    if not data.retry and not data.choice and (kind := memory.classify(account, question)):
        selected = memory.capture(account, data.id, question, anchor, kind)
        account.db.execute("UPDATE chat_requests SET exercise_id=%s WHERE user_id=%s AND id=%s",
                           (selected, account.user_id, data.id))
    if not (data.retry or data.choice or data.reference):
        clarification = memory.clarify(account, saved[-1] if saved else None, data.id, question)
        if clarification is not None:
            message = ("Saved for this occurrence only. Use Remember this meaning in Saved memories to reuse it."
                       if clarification else "Select one passage in Search to clarify it, or edit its correction in Saved memories.")
            reply = {"lines": [{"text": message, "sources": []}], "gaps": [], "scope": [], "tools": ["memory"],
                     "evidence": [], "retry": False, "expanded": False}
            account.db.execute("UPDATE chat_requests SET status='complete',reply=%s WHERE user_id=%s AND id=%s",
                               (Jsonb(reply), account.user_id, data.id))
            return public(turns(account, data.id)[0])
    RUNNING.add(data.id)
    background.add_task(run, account.user_id, expected, data.id)
    return public(turns(account, data.id)[0])
