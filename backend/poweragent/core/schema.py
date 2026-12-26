"""Append-only SQL migrations shared by the offline installer and readiness."""

import hashlib
import re
from pathlib import Path


def migrations():
    files = sorted((Path(__file__).resolve().parents[2] / "migrations").glob("*.sql"))
    if not files:
        raise ValueError("No migrations found")
    for version, path in enumerate(files, 1):
        if not re.fullmatch(rf"{version:03d}_[a-z_]+\.sql", path.name):
            raise ValueError(f"Unexpected migration name or gap at {path.name}")
        content = path.read_bytes()
        yield path.name, hashlib.sha256(content).hexdigest(), content.decode()


EXPECTED = [(name, checksum) for name, checksum, _ in migrations()]


REQUIRED_TABLES = {
    "credentials", "invitations", "password_resets", "sessions", "login_attempts",
    "accounts", "exercises", "blocks", "phases", "workouts", "program_days",
    "activities", "activity_groups", "activity_sets", "uploads", "source_occurrences",
    "workout_sources", "profiles", "weigh_ins", "circumferences", "nutrition",
    "exercise_aliases", "exercise_settings", "exercise_links", "competition_preferences", "exercise_starters",
    "period_submissions", "weigh_in_order", "nutrition_revisions", "source_revisions", "source_fingerprint_key", "deleted_source_markers",
    "model_configuration", "model_configuration_notices", "model_notice_deliveries", "search_passages", "chat_requests",
    "memories", "memory_support", "memory_actions", "chat_retired",
}


def compatible(conn):
    if conn.execute("SELECT to_regclass('public.schema_migrations')").fetchone()[0] is None:
        return False
    history = conn.execute(
        "SELECT name, checksum FROM public.schema_migrations ORDER BY name"
    ).fetchall()
    tables = conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
    ).fetchall()
    vector = conn.execute("SELECT FROM pg_extension WHERE extname='vector'").fetchone()
    return (history == EXPECTED and vector is not None
            and REQUIRED_TABLES.issubset(name for name, in tables))
