"""Host access to the configured database, local or remote. Shared by the owner's commands."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "backend"))

COMPOSE = ["docker", "compose"]
SNAPSHOT = (ROOT / "scripts/snapshot.sql").read_text()
TAKE_SNAPSHOT = "BEGIN; " + SNAPSHOT + "SELECT pg_temp.snapshot(); ROLLBACK;"


def run(cmd, **options):
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE, **options).stdout.strip()


def services(compose=COMPOSE):
    """Every service, including the db-admin profile, which exists only for a remote database."""
    return json.loads(run([*compose, "--profile", "*", "config", "--format", "json"]))["services"]


def tools(compose=COMPOSE):
    """Command prefix for PostgreSQL client programs with the owner's administrator access."""
    if "db" in services(compose):
        return [*compose, "exec", "-T", "-e", "PGUSER=postgres", "-e", "PGDATABASE=poweragent", "db"]
    return [*compose, "run", "--rm", "--no-deps", "-T", "db-admin"]


def psql(statement, prefix, *options):
    return run([*prefix, "psql", "-XqAt", "-v", "ON_ERROR_STOP=1", *options], input=statement.encode()).decode()


def history(prefix):
    if psql("SELECT to_regclass('public.schema_migrations') IS NULL", prefix) == "t":
        return []
    return [tuple(line.split("|")) for line in
            psql("SELECT name, checksum FROM schema_migrations ORDER BY name", prefix).splitlines()]


def host_timezone():
    # Ubuntu normally symlinks /etc/localtime to the installed zoneinfo file.
    zone = str(Path("/etc/localtime").resolve().relative_to("/usr/share/zoneinfo"))
    if not re.fullmatch(r"[A-Za-z0-9_+/-]+", zone):
        sys.exit("Cannot determine the Ubuntu host time zone")
    return zone
