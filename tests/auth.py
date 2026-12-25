"""HTTPS integration checks. Run only inside scripts/smoke's disposable project."""
from concurrent.futures import ThreadPoolExecutor
import http.client
from http.cookies import SimpleCookie
import json
import os
from pathlib import Path
import secrets
import ssl
import subprocess
import sys

from profile_checks import verify_setup
from exercise_checks import verify_exercises
from period_checks import verify_periods
from workout_checks import verify_workouts
from body_checks import verify_body_entry
from source_checks import verify_sources

assert os.environ["COMPOSE_PROJECT_NAME"].startswith("pa-smoke-")
stage, port, directory = sys.argv[1:]
origin = f"https://localhost:{port}"
context = ssl.create_default_context(cafile=f"{directory}/ca.crt")
state = Path(directory) / "sessions"


def host(*args):
    return subprocess.check_output(args, text=True).strip()


def sql(statement):
    return host("docker", "compose", "exec", "-T", "db", "psql", "-XqAt", "-U", "postgres",
                "-d", "poweragent", "-v", "ON_ERROR_STOP=1", "-c", statement)


def request(action, body=None, cookie="", status=200, source=None, header=True, account=None):
    headers = {"Cookie": cookie, "Origin": source or origin, "Content-Type": "application/json"}
    if account is not None:
        headers["X-PowerAgent-Account"] = account
    if header:
        headers["X-PowerAgent"] = "1"
    conn = http.client.HTTPSConnection("localhost", int(port), context=context, timeout=10)
    path = "/api/" + action if action.startswith(("profile", "exercises", "periods", "workouts", "body-entry", "sources")) else "/api/auth/" + action
    conn.request("GET" if body is None else "POST", path,
                 None if body is None else json.dumps(body), headers)
    response = conn.getresponse()
    raw = response.read()
    conn.close()
    if isinstance(status, tuple):
        assert response.status in status
        return response.status
    assert response.status == status, (action, status, response.status)
    assert "no-store" in response.getheader("Cache-Control", "")
    for key in ("password", "code"):
        if body and key in body:
            assert body[key].encode() not in raw
    cookies = SimpleCookie(response.getheader("Set-Cookie", ""))
    if status == 200 and action in ("register", "login", "logout"):
        token = cookies["__Host-poweragent"]
        assert token["secure"] and token["httponly"] and token["samesite"].lower() == "strict"
        assert token["path"] == "/" and not token["domain"]
        assert int(token["max-age"]) == (0 if action == "logout" else 43200)
        return cookies.output(header="", attrs=[]).strip()
    return json.loads(raw)


def check_isolation(a, b):
    # Exercise the actual request dependency against a private record without
    # adding a test-only browser route or passing bearer secrets as arguments.
    code = """
import json, sys
from contextlib import contextmanager
from starlette.requests import Request
from auth import signed_in

for cookie, expected in zip(json.load(sys.stdin), [1, 0]):
    request = Request({"type": "http", "headers": [(b"cookie", cookie.encode())]})
    with contextmanager(signed_in)(request) as account:
        assert account.db.execute("SELECT count(*) FROM workouts").fetchone()[0] == expected
"""
    subprocess.run(["docker", "compose", "exec", "-T", "api", "python", "-c", code],
                   input=json.dumps([a, b]), text=True, check=True)


def session(cookie, name, records=None):
    result = request("session", cookie=cookie)
    assert result["username"] == name
    assert result["setupComplete"] == (records is not None)
    assert sorted(result["recordTypes"]) == sorted(records or [])


if stage == "restart":
    a, b, revoked, period_state, workout_state, body_state, source_state = json.loads(state.read_text())
    session(a, "alpha", ["workouts", "nutrition", "bodyweight", "measurements"])
    session(b, "beta", ["bodyweight"])
    check_isolation(a, b)
    profile = request("profile", cookie=a, account="alpha")
    assert profile["background"]["notes"] == "Synthetic alpha"
    assert profile["current_weight"]["original"] == {"value": "92.50", "unit": "kg"}
    assert request("profile", cookie=b, account="beta")["background"]["notes"] is None
    library = request("exercises?q=high%20row", cookie=a, account="alpha")
    assert library["exercises"][0]["grip"] == "High"
    assert request("exercises?q=high%20row", cookie=b, account="beta")["exercises"] == []
    period_cookie, phase, merged = period_state
    comparison = request(f"periods/phases/{phase}/coverage", cookie=period_cookie, account="periods-alpha")
    assert merged in {row["id"] for row in comparison["records"]["workouts"]}
    manual_cookie, manual_id = workout_state
    saved = request("workouts/" + manual_id, cookie=manual_cookie, account="manual-alpha")
    assert saved["activities"][1]["sets"][3]["full_reps"] == 25
    body_cookie, weight_id = body_state
    session(body_cookie, "body-alpha", ["bodyweight", "measurements", "nutrition"])
    assert request("profile", cookie=body_cookie, account="body-alpha")["current_weight"]["id"] == weight_id
    source_cookie, deleted_source = source_state
    request("sources/bodyweight/" + deleted_source, cookie=source_cookie, account="source-alpha", status=404)
    request("session", cookie=revoked, status=401)
    assert request("models") == {"operator": "local", "analyst": "hosted"}
    print("Sessions, revocation and mixed model disclosure passed after restart")
    sys.exit()

assert request("models") == {"operator": "local", "analyst": "local"}
request("session", status=401)
expired_invite = host("scripts/account", "invite")
sql("UPDATE invitations SET expires_at=now()")
invite = host("scripts/account", "invite")
alpha = dict(username="Alpha", password=secrets.token_urlsafe())
beta = dict(username="beta", password=secrets.token_urlsafe())
signup = dict(alpha, code=invite)
request("register", dict(alpha, code=expired_invite), status=400)
request("register", signup, source="https://unrelated.invalid", status=403)
request("register", signup, header=False, status=403)
request("register", dict(signup, user_id="ignored"), status=422)
request("register", dict(signup, password=secrets.token_hex(5)), status=422)
a = request("register", signup)
session(a, "alpha")
request("register", dict(beta, code=invite), status=400)
second = host("scripts/account", "invite")
request("register", dict(signup, username="alpha", code=second), status=409)
b = request("register", dict(beta, code=second))
session(b, "beta")
assert request("session?user_id=alpha", cookie=b)["username"] == "beta"
assert sql("SELECT count(*) FROM credentials WHERE password_hash LIKE '$argon2id$%'") == "2"
assert sql("SELECT count(*) FROM profiles") == "0"
owner = sql("SELECT user_id FROM credentials WHERE username='alpha'")
sql(f"INSERT INTO workouts(user_id,logged_on,notes) VALUES ('{owner}',current_date,'synthetic')")
bad = dict(beta, password=secrets.token_urlsafe())
generic = request("login", dict(bad, username="missing"), status=401)
for _ in range(5):
    assert request("login", bad, status=401) == generic
request("login", beta, status=429)
sql("UPDATE login_attempts SET until_at=now()")
temporary = request("login", beta)
sql("UPDATE sessions SET expires_at=now() WHERE user_id IN (SELECT user_id FROM credentials WHERE username='beta')")
request("session", cookie=temporary, status=401)
b = request("login", beta)
check_isolation(a, b)
old = request("login", alpha)
assert old != a
replacement = dict(alpha, password=secrets.token_urlsafe())
expired = host("scripts/account", "reset", "Alpha")
sql("UPDATE password_resets SET expires_at=now()")
request("reset", dict(replacement, code=expired), status=400)
code = host("scripts/account", "reset", "alpha")
request("reset", dict(beta, code=code), status=400)
request("reset", dict(replacement, code=code))
request("reset", dict(replacement, code=code), status=400)
for cookie in (a, old):
    request("session", cookie=cookie, status=401)
session(b, "beta")
request("login", alpha, status=401)
a = request("login", replacement)
session(a, "alpha")
assert sql(f"SELECT count(*) FROM credentials JOIN workouts USING(user_id) WHERE username='alpha' AND user_id='{owner}' AND notes='synthetic'") == "1"
request("logout", {}, b)
request("session", cookie=b, status=401)
revoked = b
b = request("login", beta)
verify_setup(request, sql, a, b)
session(a, "alpha", ["workouts", "bodyweight"])
session(b, "beta", ["bodyweight"])
sql(f"""INSERT INTO nutrition(user_id,logged_on,supplied_kcal) VALUES ('{owner}',current_date,2000);
        INSERT INTO circumferences(user_id,logged_on,measurement,unit,site,side)
        VALUES ('{owner}',current_date,35,'cm','arm','both')""")
session(a, "alpha", ["workouts", "nutrition", "bodyweight", "measurements"])
session(b, "beta", ["bodyweight"])

# Two simultaneous redemptions must create exactly one more account.
shared = host("scripts/account", "invite")


def redeem(name):
    return request("register", dict(username=name, password=secrets.token_urlsafe(), code=shared),
                   status=(200, 400))


with ThreadPoolExecutor(2) as pool:
    assert sorted(pool.map(redeem, ["gamma", "delta"])) == [200, 400]
assert sql("SELECT count(*) FROM accounts") == "3"
print("Invitation, signup, session, CSRF, throttling, reset and logout checks passed")

verify_exercises(request, host, sql, a, b)
period_state = verify_periods(request, host, sql)
workout_state = verify_workouts(request, host, sql, a)
body_state = verify_body_entry(request, host, sql, b)
source_state = verify_sources(request, host, sql, b)
state.write_text(json.dumps([a, b, revoked, period_state, workout_state, body_state, source_state]))
