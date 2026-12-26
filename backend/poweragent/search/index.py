"""Local meaning index. The worker fills it from saved notes and any part can be rebuilt."""
import logging
from threading import Event
from time import monotonic

import psycopg
from psycopg import sql

from poweragent.accounts.auth import scope
from poweragent.core.readiness import connect
from poweragent.models.runtime import ModelError, models
from poweragent.search.wording import passages

VERSION = 1  # Raise after changing how notes are split, so every passage is replaced.
SOURCE_COLUMNS = {"workouts": "workout_id", "bodyweight": "weight_id", "measurements": "measurement_id",
                  "nutrition": "nutrition_id", "blocks": "block_id", "phases": "phase_id",
                  "conversations": "request_id", "memories": "memory_id"}
NOTES_PER_BATCH = 25
TEXTS_PER_REQUEST = 64
INTERVAL = 5
LONGEST_WAIT = 60
log = logging.getLogger("poweragent.search")


def method():
    """Vectors from different models or splitting rules are never compared."""
    model = models.choices["embedding"].model
    return f"{model}|{VERSION}" if model else None


def model_text(text, purpose):
    # Nomic models are trained with a task label in front of each text.
    return f"search_{purpose}: {text}" if "nomic-embed-text" in models.choices["embedding"].model else text


def vector(values):
    return "[" + ",".join(map(repr, map(float, values))) + "]"


def discard_outdated(db, owner, current):
    db.execute("""
        DELETE FROM search_passages p WHERE p.user_id=%s AND (p.method<>%s OR NOT EXISTS (
            SELECT FROM search_notes n WHERE (n.user_id,n.note_id,n.field,n.digest)=(p.user_id,p.note_id,p.field,p.digest)))
    """, (owner, current))


def pending_notes(db, owner, current):
    return db.execute("""
        SELECT n.kind,n.source_id,n.note_id,n.activity_id,n.set_id,n.field,n.digest,n.content
        FROM search_notes n WHERE n.user_id=%s AND n.by_meaning AND NOT EXISTS (
            SELECT FROM search_passages p
            WHERE (p.user_id,p.note_id,p.field,p.digest,p.method)=(n.user_id,n.note_id,n.field,n.digest,%s))
        ORDER BY n.last_on DESC NULLS FIRST,n.note_id,n.field LIMIT %s
    """, (owner, current, NOTES_PER_BATCH)).fetchall()


def store(db, owner, current, note, spans, vectors):
    kind, source_id, note_id, activity_id, set_id, field, digest, _ = note
    # The note may have changed while the model worked. Write nothing for old text.
    statement = sql.SQL("""
        INSERT INTO search_passages(user_id,note_id,field,digest,method,starts,ends,embedding,{},activity_id,set_id)
        SELECT %s,%s,%s,%s,%s,%s,%s,%s::vector,%s,%s,%s WHERE EXISTS (
            SELECT FROM search_notes WHERE (user_id,note_id,field,digest)=(%s,%s,%s,%s))
        ON CONFLICT DO NOTHING
    """).format(sql.Identifier(SOURCE_COLUMNS[kind]))
    with db.cursor() as cursor:
        cursor.executemany(statement, [
            (owner, note_id, field, digest, current, start, end, vector(values), source_id, activity_id, set_id,
             owner, note_id, field, digest) for (start, end), values in zip(spans, vectors)])


def index_batch(owner):
    """Index one account's next notes. Return whether more may remain."""
    current = method()
    with connect() as db:
        scope(db, owner)
        discard_outdated(db, owner, current)
        notes = pending_notes(db, owner, current)
    if not notes:
        return False
    spans = [passages(note[-1]) for note in notes]
    texts = [model_text(note[-1][start:end], "document") for note, found in zip(notes, spans) for start, end in found]
    vectors = []
    for first in range(0, len(texts), TEXTS_PER_REQUEST):  # No transaction stays open here.
        vectors.extend(models.embed(texts[first:first + TEXTS_PER_REQUEST]))
    remaining = iter(vectors)
    with connect() as db:
        scope(db, owner)
        db.execute("SELECT 1 FROM accounts WHERE user_id=%s FOR SHARE", (owner,))
        for note, found in zip(notes, spans):
            store(db, owner, current, note, found, [next(remaining) for _ in found])
    return len(notes) == NOTES_PER_BATCH


def owners():
    with connect() as db:
        return [owner for owner, in db.execute("SELECT user_id FROM credentials ORDER BY user_id")]


def index_all():
    """Give each account one batch per turn, so a large import delays nobody else for long."""
    waiting = owners() if method() else []
    while waiting:
        unfinished = []
        for owner in waiting:
            try:
                if index_batch(owner):
                    unfinished.append(owner)
            except psycopg.errors.ForeignKeyViolation:
                unfinished.append(owner)  # A source was deleted meanwhile. Its passages stay out.
        waiting = unfinished


def run(stop: Event):
    wait = INTERVAL
    while not stop.is_set():
        start = monotonic()
        try:
            index_all()
            wait = INTERVAL
        except (ModelError, psycopg.Error, OSError) as error:
            # Record a category only. Database messages can quote personal text.
            category = error.category if isinstance(error, ModelError) else "storage"
            wait = min(wait * 2, LONGEST_WAIT)
            log.info("search_index outcome=%s duration_ms=%d retry_s=%d", category, (monotonic() - start) * 1000, wait)
        except Exception as error:
            wait = LONGEST_WAIT
            log.error("search_index outcome=error type=%s retry_s=%d", type(error).__name__, wait)
        stop.wait(wait)


def clear():
    """Drop every passage. The running worker indexes the current notes again."""
    for owner in owners():
        with connect() as db:
            scope(db, owner)
            db.execute("DELETE FROM search_passages WHERE user_id=%s", (owner,))


if __name__ == "__main__":
    clear()
    print("Meaning index cleared. The worker is rebuilding it from the saved notes.")
