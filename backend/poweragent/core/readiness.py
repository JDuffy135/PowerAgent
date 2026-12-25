import os
from pathlib import Path
from tempfile import TemporaryFile

import psycopg

from poweragent.core.schema import compatible


def connect():
    password = Path(os.environ["DB_PASSWORD_FILE"]).read_text().strip()
    return psycopg.connect(password=password, connect_timeout=3)


def ready() -> bool:
    try:
        with TemporaryFile(dir=os.environ["UPLOAD_DIR"]) as probe:
            probe.write(b"ready")
            probe.flush()
        with connect() as conn:
            return compatible(conn)
    except (OSError, psycopg.Error):
        return False
