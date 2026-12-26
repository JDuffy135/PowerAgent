import json
import os
from pathlib import Path
from tempfile import TemporaryFile

import psycopg

from poweragent.core.schema import EXPECTED, compatible

# Report a database machine that disappears instead of waiting on a dead connection.
LOST_CONNECTION = dict(keepalives_idle=10, keepalives_interval=5, keepalives_count=3, tcp_user_timeout=20000)


def connect():
    password = Path(os.environ["DB_PASSWORD_FILE"]).read_text().strip()
    return psycopg.connect(password=password, connect_timeout=3, **LOST_CONNECTION)


def storage_ready():
    try:
        with TemporaryFile(dir=os.environ["UPLOAD_DIR"]) as probe:
            probe.write(b"ready")
            probe.flush()
        return True
    except OSError:
        return False


def ready() -> bool:
    if not storage_ready():
        return False
    try:
        with connect() as conn:
            return compatible(conn)
    except (OSError, psycopg.Error):
        return False


def installation():
    """Tell a first installation from an unreachable, replaced or outdated database. Changes nothing."""
    result = {"storage": storage_ready(), "database": "unreachable", "id": None, "schema": 0, "expected": len(EXPECTED)}
    try:
        with connect() as conn:
            if conn.execute("SELECT to_regclass('public.schema_migrations')").fetchone()[0] is None:
                result["database"] = "empty"
                return result
            # The first ledger row is written once and survives a verified copy or move.
            result["id"], result["schema"] = conn.execute("""
                SELECT md5(min(extract(epoch FROM applied_at))::text),count(*) FROM schema_migrations
            """).fetchone()
            result["database"] = "ready" if compatible(conn) else "incompatible"
    except (OSError, psycopg.Error):
        pass
    return result


if __name__ == "__main__":
    print(json.dumps(installation()))
