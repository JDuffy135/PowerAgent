"""The browser supplies a bearer cookie. Only its server-side row selects an owner."""
import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated
from uuid import UUID, uuid4

import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from poweragent.models import notices as model_notices
from poweragent.models.runtime import models
from poweragent.core.readiness import connect

router = APIRouter(prefix="/api/auth")
COOKIE = "__Host-poweragent"
LIFETIME = timedelta(hours=12)
hasher = PasswordHasher()
dummy_hash = hasher.hash(secrets.token_urlsafe())


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")
    password: SecretStr = Field(min_length=1, max_length=256)


class NewPassword(Login):
    password: SecretStr = Field(min_length=15, max_length=256)
    code: SecretStr = Field(min_length=1, max_length=128)


class Registration(NewPassword):
    modelDisclosure: UUID


def digest(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


def session_key(request):
    return digest(request.cookies.get(COOKIE, ""))


def scope(db, owner):
    db.execute("SELECT set_config('poweragent.user_id', %s, true)", (str(owner),))


@dataclass(frozen=True)
class Account:
    db: psycopg.Connection
    user_id: UUID


def signed_in(request: Request):
    with connect() as db:
        row = db.execute("""
            SELECT user_id FROM sessions WHERE digest=%s AND expires_at>clock_timestamp()
        """, (session_key(request),)).fetchone()
        if not row:
            raise HTTPException(401, "Sign in to continue.")
        scope(db, row[0])
        yield Account(db, row[0])


Owner = Annotated[Account, Depends(signed_in, scope="function")]
ExpectedAccount = Annotated[str, Header(alias="X-PowerAgent-Account")]


def account_info(account, expected):
    with account.db.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute("""
            SELECT username, setup_complete, created_at::date AS signup_date, current_date AS today
            FROM accounts JOIN credentials USING(user_id) WHERE user_id=%s
        """, (account.user_id,)).fetchone()
    if row["username"] != expected:
        raise HTTPException(409, "Account changed. Check your session.")
    return row


@router.get("/session")
def session(account: Account = Depends(signed_in, scope="function")):
    model_notices.publish(account.db, models.disclosure())
    username, complete = account.db.execute("""
        SELECT username, setup_complete FROM accounts JOIN credentials USING(user_id)
        WHERE user_id=%s
    """, (account.user_id,)).fetchone()
    # Presence is enough for navigation. Do not fetch records or count history.
    types = []
    if complete:
        rows = account.db.execute("""
            SELECT 'workouts' WHERE EXISTS (SELECT FROM workouts WHERE user_id=%(owner)s)
            UNION ALL
            SELECT 'nutrition' WHERE EXISTS (SELECT FROM nutrition WHERE user_id=%(owner)s)
            UNION ALL
            SELECT 'bodyweight' WHERE EXISTS (SELECT FROM weigh_ins WHERE user_id=%(owner)s)
            UNION ALL
            SELECT 'measurements' WHERE EXISTS (SELECT FROM circumferences WHERE user_id=%(owner)s)
        """, {"owner": account.user_id})
        types = [kind for kind, in rows]
    return {"username": username, "setupComplete": complete, "recordTypes": types,
            "modelNotices": model_notices.pending(account.db, account.user_id)}


@router.get("/models")
def disclosure():
    with connect() as db:
        choices = models.disclosure()
        model_notices.publish(db, choices)
        return {"choices": choices, "revision": model_notices.revision(db)}


@router.get("/models/status")
def model_status(account: Owner, expected: ExpectedAccount):
    account_info(account, expected)
    return models.status()


@router.post("/models/notices/{notice_id}/dismiss")
def dismiss_notice(notice_id: UUID, account: Owner, expected: ExpectedAccount):
    account_info(account, expected)
    if not model_notices.mark_delivered(account.db, account.user_id, notice_id):
        raise HTTPException(404, "Model notice unavailable.")
    return {"ok": True}


def start_session(db, owner, request, response):
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE digest=%s OR expires_at<=now()", (session_key(request),))
    db.execute("INSERT INTO sessions VALUES (%s,%s,clock_timestamp()+%s)",
               (digest(token), owner, LIFETIME))
    response.set_cookie(COOKIE, token, max_age=int(LIFETIME.total_seconds()),
                        secure=True, httponly=True, samesite="strict")
    return {"ok": True}


@router.post("/register")
def register(data: Registration, request: Request, response: Response):
    with connect() as db:
        model_notices.publish(db, models.disclosure())
        if data.modelDisclosure != model_notices.revision(db, lock=True):
            raise HTTPException(409, "Model settings changed. Review the current disclosure and try again.")
        used = db.execute("DELETE FROM invitations WHERE digest=%s AND expires_at>now()",
                          (digest(data.code.get_secret_value()),))
        if not used.rowcount:
            raise HTTPException(400, "Check your invitation code or request a new one.")
        owner = uuid4()
        scope(db, owner)
        db.execute("INSERT INTO accounts(user_id) VALUES (%s)", (owner,))
        created = db.execute("""
            INSERT INTO credentials VALUES (%s,%s,%s) ON CONFLICT (username) DO NOTHING
        """, (owner, data.username.lower(), hasher.hash(data.password.get_secret_value())))
        if not created.rowcount:
            raise HTTPException(409, "Choose another username.")
        return start_session(db, owner, request, response)


@router.post("/login")
def login(data: Login, request: Request, response: Response):
    name = data.username.lower()
    with connect() as db:
        # Serialize attempts across processes, including for unknown names.
        db.execute("DELETE FROM login_attempts WHERE until_at<=now()")
        failures = db.execute("""
            INSERT INTO login_attempts VALUES (%s,1,now()+interval '5 minutes')
            ON CONFLICT (username) DO UPDATE SET failures=login_attempts.failures+1
            RETURNING failures
        """, (name,)).fetchone()[0]
        if failures > 5:
            raise HTTPException(429, "Too many attempts. Try again in five minutes.")
        # A concurrent reset either precedes verification or revokes this session.
        row = db.execute("SELECT user_id,password_hash FROM credentials WHERE username=%s FOR UPDATE",
                         (name,)).fetchone()
        try:
            hasher.verify(row[1] if row else dummy_hash, data.password.get_secret_value())
        except VerifyMismatchError:
            row = None
        if row:
            db.execute("DELETE FROM login_attempts WHERE username=%s", (name,))
            return start_session(db, row[0], request, response)
    # Commit the failure counter before reporting the error.
    raise HTTPException(401, "Incorrect username or password.")


@router.post("/reset")
def reset(data: NewPassword):
    name = data.username.lower()
    with connect() as db:
        db.execute("DELETE FROM login_attempts WHERE username=%s", (name,))
        row = db.execute("""
            DELETE FROM password_resets r USING credentials c
            WHERE r.user_id=c.user_id AND c.username=%s AND r.digest=%s AND r.expires_at>now()
            RETURNING r.user_id
        """, (name, digest(data.code.get_secret_value()))).fetchone()
        if not row:
            raise HTTPException(400, "Check your username and reset code.")
        db.execute("UPDATE credentials SET password_hash=%s WHERE user_id=%s",
                   (hasher.hash(data.password.get_secret_value()), row[0]))
        db.execute("DELETE FROM sessions WHERE user_id=%s", row)
    return {"ok": True}


@router.post("/logout")
def logout(request: Request, response: Response):
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE digest=%s", (session_key(request),))
    response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
    return {"ok": True}
