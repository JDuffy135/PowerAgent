"""Operating checks for one disposable installation. Run only through scripts/test-deployment."""
import http.client
from http.cookies import SimpleCookie
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import sys
from threading import Thread
import time
from uuid import uuid4

from analytics_checks import Lifter, done, lift
from chat_checks import submit, wait

PROJECT = os.environ["COMPOSE_PROJECT_NAME"]
assert PROJECT.startswith("pa-deploy-")
tmp = Path(sys.argv[1])
storage, private = Path(os.environ["STORAGE_DIR"]), Path(os.environ["PRIVATE_DIR"])
ADDRESS, NAME = os.environ["LAN_ADDRESS"], os.environ["LAN_HOST"]
PASSWORD = secrets.token_urlsafe()
# Each marks a kind of personal text that must never reach a log.
MARKS = {kind: f"zq{kind}{secrets.token_hex(4)}" for kind in
         ("user", "note", "upload", "question", "search", "broken", "rejected")}
logs = []


def host(*args, **options):
    return subprocess.run(args, text=True, check=True, stdout=subprocess.PIPE, **options).stdout.strip()


def command(name, *args, expect=None):
    done = subprocess.run(["scripts/" + name, *args], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if expect is None:
        assert done.returncode == 0, done.stdout
    else:
        assert done.returncode and expect in done.stdout and "Traceback" not in done.stdout, done.stdout
    return done.stdout


def running():
    return set(host("docker", "ps", "--filter", f"label=com.docker.compose.project={PROJECT}",
                    "--format", '{{.Label "com.docker.compose.service"}}').split())


def refused(expect):
    before = running()
    command("start", expect=expect)
    assert running() == before, running()


def stop():
    """Containers take their logs with them, so read those first."""
    logs.append(host("docker", "compose", "logs", "--no-color", stderr=subprocess.STDOUT))
    command("stop")
    assert not running()


def lan_port():
    return int(host("docker", "compose", "port", "proxy", "444").rsplit(":", 1)[1])


class Connection(http.client.HTTPSConnection):
    """Resolve the home network name like the Mac does, and verify the certificate against it."""

    def connect(self):
        raw = socket.create_connection((ADDRESS, self.port), self.timeout)
        self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


def fetch(path, body=None, headers=(), name=NAME, timeout=60):
    context = ssl.create_default_context(cafile=private / "root.crt")
    port = lan_port()
    conn = Connection(name, port, context=context, timeout=timeout)
    conn.request("GET" if body is None else "POST", path, None if body is None else json.dumps(body),
                 {"Origin": f"https://{name}:{port}", "Content-Type": "application/json", "X-PowerAgent": "1", **dict(headers)})
    response = conn.getresponse()
    raw = response.read()
    conn.close()
    return response, raw


def request(action, body=None, cookie="", status=200, account=None):
    headers = {"Cookie": cookie} | ({"X-PowerAgent-Account": account} if account else {})
    response, raw = fetch("/api/" + action, body, headers)
    assert response.status == status, (action.split("?")[0], status, response.status, raw)
    if action in ("auth/register", "auth/login") and status == 200:
        return SimpleCookie(response.getheader("Set-Cookie")).output(header="", attrs=[]).strip()
    return json.loads(raw)


def sql(statement):
    return host("docker", "compose", "exec", "-T", "db", "psql", "-XqAt", "-U", "postgres", "-d", "poweragent",
                "-v", "ON_ERROR_STOP=1", "-c", statement)


def staged(text):
    """Pending imports live in the protected database. No copy may be left in a file or another table."""
    files = host("docker", "compose", "exec", "-T", "worker", "sh", "-c", 'find "$UPLOAD_DIR" /tmp -type f')
    assert not files, files
    dump = host("docker", "compose", "exec", "-T", "db", "pg_dump", "-U", "postgres", "--data-only", "poweragent")
    return dump.count(text)


def first_start():
    refused("Missing private directory")
    command("init-dev")
    command("init-dev", expect="Refusing to initialize over existing volume")
    host("docker", "compose", "build", "api", stderr=subprocess.DEVNULL)
    refused("The database is empty")
    host("docker", "compose", "up", "-d", "--wait", "db", stderr=subprocess.DEVNULL)
    command("migrate", "--to", "13", "--disposable")
    host("docker", "compose", "down", stderr=subprocess.DEVNULL)
    refused("at schema 13 and this version needs 14")
    host("docker", "compose", "up", "-d", "--wait", "db", stderr=subprocess.DEVNULL)
    command("migrate")
    output = command("start", "--build")
    assert NAME in output and "synthetic · unavailable" in output
    print("First installation, empty and outdated database checks passed", flush=True)


def network():
    published = set()
    for line in host("docker", "compose", "ps", "--format", "json").splitlines():
        row = json.loads(line)
        published |= {(row["Service"], p["URL"], p["TargetPort"]) for p in row["Publishers"] or [] if p["PublishedPort"]}
    assert published == {("proxy", "127.0.0.1", 443), ("proxy", ADDRESS, 444)}, published
    try:
        fetch("/")
    except (ConnectionError, ssl.SSLError, http.client.HTTPException):
        pass
    else:
        raise AssertionError("An unlisted device was served")
    os.environ["LAN_CLIENTS"] = "private_ranges"
    command("start")
    response, page = fetch("/")
    assert response.status == 200 and b"<title>PowerAgent</title>" in page
    assert response.getheader("X-Frame-Options") == "DENY"
    try:
        fetch("/", name="another.test")
    except ssl.SSLError:
        pass
    else:
        raise AssertionError("The certificate must name only this installation")
    print("Only the chosen address is published. Unlisted clients and wrong names are refused", flush=True)


def fixture():
    identity = dict(username=MARKS["user"], password=PASSWORD)
    cookie = request("auth/register", identity | dict(code=command("account", "invite").strip(),
                     modelDisclosure=request("auth/models")["revision"]))
    c = Lifter(request, MARKS["user"], cookie)
    c.use("profile/setup", dict(birth_date="1998-01-10", gender="Synthetic", height={"value": "180", "unit": "cm"},
          display_units="imperial", initial_weight={"value": "190", "unit": "lb"}, weigh_date="2026-01-01",
          squat="low_bar", deadlift="conventional"))
    bench = next(x["id"] for x in c.use("workouts/form")["exercises"] if x["starter_key"] == "bench")
    c.log("2026-11-05", lift(bench, done(225, 5)), notes=MARKS["note"])
    return c, bench


def temporary_files(c):
    text = f"2026-11-20\nBench press (90kgx1)\nReps: 5\nNotes: {MARKS['upload']}"
    unselected = "zqunselected"
    c.post(c.start(text), "cancel")
    assert not staged(MARKS["upload"]), "A cancelled import must leave nothing"
    review = c.start(f"Bodyweight\n2026-11-21 191 lb\n\n2026-11-22\nBench press (90kgx1)\nReps: 5\nNotes: {unselected}",
                     "bodyweight")
    c.save(review)
    assert not staged(unselected), "A saved import must drop the text that was not saved"
    pending = c.start(text)
    assert staged(MARKS["upload"])
    print("Uploaded text disappears after cancelling or saving and stays for a pending review", flush=True)
    return pending


def provoke_errors(c, bench):
    """Errors are where frameworks and databases like to quote the data involved."""
    request("auth/login", dict(username=MARKS["user"], password=MARKS["rejected"]), status=401)
    c.use("search", dict(query=MARKS["search"]))
    c.use("workouts/" + MARKS["rejected"], status=422)
    c.use("workouts/preview", dict(logged_on=MARKS["rejected"]), status=422)
    submitted = submit(c, f"What did I bench on 2026-11-05? {MARKS['question']}", fresh=True)
    assert wait(c, submitted)["status"] in ("complete", "stopped", "failed")
    draft = dict(logged_on="2026-11-06", entries=[lift(bench, done(200))], notes=MARKS["broken"])
    plan = c.use("workouts/preview", draft)
    save = dict(draft=draft, token=plan["token"], submission_id=str(uuid4()))
    sql("""CREATE FUNCTION leak() RETURNS trigger LANGUAGE plpgsql AS $$
           BEGIN RAISE EXCEPTION 'quoted %', new.notes USING DETAIL=new.notes; END $$;
           CREATE TRIGGER leak BEFORE INSERT ON workouts FOR EACH ROW EXECUTE FUNCTION leak()""")
    try:
        c.use("workouts/save", save, status=503)
        sql("""CREATE OR REPLACE FUNCTION leak() RETURNS trigger LANGUAGE plpgsql AS $$
               BEGIN PERFORM (new.notes)::numeric; RETURN new; END $$""")
        c.use("workouts/save", save, status=503)
    finally:
        sql("DROP TRIGGER leak ON workouts; DROP FUNCTION leak()")


def storage_failures():
    stop()
    away = tmp / "locked"
    storage.rename(away)
    storage.mkdir()
    refused("Missing private directory")
    assert not any(storage.iterdir()), "Nothing may be written while the volume is locked"
    # Separate private directory, locked data.
    (storage / "private").mkdir()
    for item in (away / "private").iterdir():
        (storage / "private" / item.name).write_bytes(item.read_bytes())
    refused("Missing storage directory")
    # A different or empty disk at the same place.
    for name in ("database", "uploads", "certificates"):
        (storage / name).mkdir()
    refused("no longer holds this installation")
    assert not any((storage / "database").iterdir())
    for name in ("database", "uploads", "certificates"):
        (storage / name).rmdir()
    for item in (storage / "private").iterdir():
        item.unlink()
    (storage / "private").rmdir()
    storage.rmdir()
    away.rename(storage)
    marker = private / "installation.json"
    known = marker.read_text()
    marker.write_text(json.dumps({"id": "0" * 32}))
    refused("is not the one this installation used before")
    marker.write_text(known)
    command("start")
    print("Locked, missing, empty and replaced storage stop the start without writing", flush=True)


def snapshot(c, pending):
    return [c.use("sources?kind=workouts"), c.use("analytics/training"), c.use("chat"),
            c.use("imports/" + pending["id"]), c.use("profile")]


REMOTE = PROJECT + "-remote"


def remote_database():
    """PostgreSQL on another machine, reachable only over TLS at this PC's network address."""
    certificates = tmp / "tls"
    certificates.mkdir()
    run = lambda *args: subprocess.run(["openssl", *args], check=True, cwd=certificates, stderr=subprocess.DEVNULL)
    run("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=Synthetic database CA",
        "-keyout", "ca.key", "-out", "ca.crt")
    run("req", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=database.test", "-keyout", "server.key", "-out", "server.csr")
    (certificates / "names").write_text("subjectAltName=DNS:database.test")
    run("x509", "-req", "-in", "server.csr", "-CA", "ca.crt", "-CAkey", "ca.key", "-CAcreateserial", "-days", "2",
        "-extfile", "names", "-out", "server.crt")
    (private / "database_ca.crt").write_bytes((certificates / "ca.crt").read_bytes())
    image = json.loads(host("docker", "compose", "config", "--format", "json"))["services"]["db"]["image"]
    setup = """
        install -o postgres -m 600 /tls/server.key /tmp/server.key; install -o postgres /tls/server.crt /tmp/server.crt
        printf 'local all all trust\\nhostssl poweragent postgres,poweragent all scram-sha-256\\n' > /tmp/hba.conf
        exec docker-entrypoint.sh postgres -c ssl=on -c ssl_cert_file=/tmp/server.crt -c ssl_key_file=/tmp/server.key \
             -c hba_file=/tmp/hba.conf -c timezone=Pacific/Auckland"""
    with socket.create_server((ADDRESS, 0)) as probe:
        port = str(probe.getsockname()[1])
    host("docker", "run", "-d", "--name", REMOTE, "-p", f"{ADDRESS}:{port}:5432", "-v", f"{certificates}:/tls:ro",
         "-v", f"{private}/admin_password:/admin:ro", "-e", "POSTGRES_PASSWORD_FILE=/admin", "-e", "POSTGRES_DB=poweragent",
         "--entrypoint", "bash", image, "-c", setup)
    for _ in range(60):
        if not subprocess.run(["docker", "exec", REMOTE, "pg_isready", "-qh", "127.0.0.1"]).returncode:
            break
        time.sleep(1)
    return port


def separate_database(c, pending):
    before = snapshot(c, pending)
    settings = dict(DATABASE_ADDRESS=ADDRESS, PGHOST="database.test", PGPORT=remote_database())
    local = {key: os.environ.get(key) for key in (*settings, "COMPOSE_FILE")}
    os.environ.update(settings)
    command("move-database", expect="Run scripts/stop first")
    os.environ.update({key: value for key, value in local.items() if value})
    stop()
    os.environ.update(settings)
    os.environ["PGHOST"] = "wrong-name.test"
    command("move-database", expect="The local database is still the one in use")
    os.environ["PGHOST"] = "database.test"
    subprocess.run(["docker", "exec", REMOTE, "psql", "-qU", "postgres", "poweragent", "-c", "CREATE TABLE occupied()"], check=True)
    command("move-database", expect="already has tables")
    subprocess.run(["docker", "exec", REMOTE, "psql", "-qU", "postgres", "poweragent", "-c", "DROP TABLE occupied"], check=True)
    print(command("move-database"), flush=True)
    os.environ["COMPOSE_FILE"] = "compose.yaml:compose.remote-db.yaml:compose.lan.yaml"
    command("start")
    assert running() == {"api", "worker", "proxy"}
    assert snapshot(c, pending) == before
    command("migrate")
    assert command("account", "invite").strip()
    for service in ("api", "worker"):
        secrets_there = host("docker", "compose", "exec", "-T", service, "ls", "/run/secrets")
        assert "admin_password" not in secrets_there
        assert host("docker", "compose", "exec", "-T", service, "python", "-c",
                    "from poweragent.core.readiness import connect\n"
                    "with connect() as c: print(c.execute('SHOW timezone').fetchone()[0], c.info.host, "
                    "c.execute('SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()').fetchone()[0])").endswith("database.test True")
    print("Moved over verified TLS with the same records, conversation and pending review", flush=True)

    volumes = host("docker", "volume", "ls", "-q")
    # A slow controlled model keeps an answer in progress while the database disappears.
    models = PROJECT + "-models"
    host("docker", "run", "-d", "--name", models, "--network", PROJECT + "_models", "--network-alias", "ollama", PROJECT + "-api",
         "python", "-c", Path(__file__).with_name("embedding_stub.py").read_text())
    time.sleep(2)
    asked = submit(c, "Explain slow synthetic bench stall on 2026-11-05", fresh=True)
    time.sleep(.5)
    progress = c.use("chat/" + asked["id"])
    assert progress["status"] == "active", progress
    host("docker", "network", "disconnect", "bridge", REMOTE)
    start = time.monotonic()
    response, raw = fetch("/api/sources?kind=workouts", headers={"Cookie": c.cookie, "X-PowerAgent-Account": c.name})
    assert response.status == 503 and b"Database unavailable" in raw, (response.status, raw)
    waited = time.monotonic() - start
    assert waited < 30, waited
    assert running() == {"api", "worker", "proxy"} and host("docker", "volume", "ls", "-q") == volumes
    time.sleep(25)  # Longer than a connection may stay silent.
    host("docker", "network", "connect", "bridge", REMOTE)
    for _ in range(30):
        if fetch("/api/health")[0].status == 200:
            break
        time.sleep(1)
    interrupted = wait(c, asked)
    assert interrupted["status"] == "stopped", interrupted["status"]
    c.use("chat/delete", dict(conversation_id=asked["conversation_id"],
          token=c.use("chat/delete", dict(conversation_id=asked["conversation_id"]))["token"]))
    host("docker", "rm", "-f", models)
    assert snapshot(c, pending) == before
    print(f"A disconnected database gave an explicit failure after {waited:.0f} s and recovered without a restart", flush=True)
    stop()
    host("docker", "stop", REMOTE)
    refused("is unreachable")
    # The old copy must not quietly take over again.
    os.environ.update({key: value for key, value in local.items() if value})
    refused("refused the connection")
    host("docker", "start", REMOTE)
    os.environ.update(settings, COMPOSE_FILE="compose.yaml:compose.remote-db.yaml:compose.lan.yaml")
    command("start")
    assert snapshot(c, pending) == before
    print("An unavailable database or the retired local copy never starts a replacement history", flush=True)


def interrupted_save(c, bench):
    """A save in progress when the app stops either commits whole or leaves nothing."""
    draft = dict(logged_on="2026-11-08", entries=[lift(bench, done(205))])
    plan = c.use("workouts/preview", draft)
    save = dict(draft=draft, token=plan["token"], submission_id=str(uuid4()))
    sql("""CREATE FUNCTION slow() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN PERFORM pg_sleep(4); RETURN new; END $$;
           CREATE TRIGGER slow BEFORE INSERT ON workouts FOR EACH ROW EXECUTE FUNCTION slow()""")
    outcome = []

    def send():
        try:
            outcome.append(c.use("workouts/save", save))
        except (OSError, AssertionError, http.client.HTTPException) as error:
            outcome.append(type(error).__name__)
    thread = Thread(target=send)
    thread.start()
    time.sleep(1.5)
    stop()
    thread.join()
    host("docker", "compose", "up", "-d", "--wait", "db", stderr=subprocess.DEVNULL)
    sql("DROP TRIGGER slow ON workouts; DROP FUNCTION slow()")
    command("start")
    assert c.use("workouts/save", save)["id"]
    assert sql("SELECT count(*) FROM workouts WHERE logged_on='2026-11-08'") == "1"
    print("A save interrupted by stopping kept one session after a retry", flush=True)


def audit():
    logs.append(host("docker", "compose", "logs", "--no-color", stderr=subprocess.STDOUT))
    text = "\n".join(logs)
    known = [*MARKS.values(), PASSWORD, *((private / name).read_text().strip() for name in ("app_password", "admin_password"))]
    found = [kind for kind, value in zip([*MARKS, "password", "app_password", "admin_password"], known) if value in text]
    assert not found, found
    assert "operation=POST /api/workouts/save status=503" in text and "sqlstate=P0001" in text
    assert "Traceback" not in text and "cookie" not in text.lower()
    for service in ("api", "worker", "proxy"):
        key = host("docker", "compose", "ps", "-q", service)
        config = json.loads(host("docker", "inspect", "--format", "{{json .HostConfig}}", key))
        assert config["LogConfig"]["Config"] == {"max-size": "5m", "max-file": "3"}
        assert config["RestartPolicy"]["Name"] in ("", "no"), "Nothing may start by itself after a reboot"
    print(f"{len(text.splitlines())} log lines hold no personal text, credentials or tracebacks", flush=True)


first_start()
network()
c, bench = fixture()
pending = temporary_files(c)
provoke_errors(c, bench)
interrupted_save(c, bench)
storage_failures()
assert c.use("imports/" + pending["id"])["id"] == pending["id"]
separate_database(c, pending)
c.post(c.use("imports/" + pending["id"]), "cancel")
audit()
stop()
print("Deployment checks passed")
