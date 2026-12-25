"""Snapshots taken before a committed correction, scoped to the source lifetime."""
from psycopg.types.json import Jsonb

from poweragent.records.workout_entry import editable_workout, workout_record

REVISION_KEYS = {"workouts": "workout_id", "bodyweight": "weight_id",
                 "measurements": "measurement_id", "nutrition": "nutrition_id"}


def capture(account, kind, key, revision, values, origin):
    column = REVISION_KEYS[kind]
    account.db.execute(f"""
        INSERT INTO source_revisions(user_id,{column},revision,snapshot,origin)
        VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING
    """, (account.user_id, key, revision, Jsonb(values), origin))


def capture_workout(account, key):
    row = workout_record(account, key)
    capture(account, "workouts", key, row["revision"], editable_workout(row), "assignment")
