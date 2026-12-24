import os
from pathlib import Path
from tempfile import TemporaryFile

import psycopg


def ready() -> bool:
    try:
        with TemporaryFile(dir=os.environ["UPLOAD_DIR"]) as probe:
            probe.write(b"ready")
            probe.flush()
        password = Path(os.environ["DB_PASSWORD_FILE"]).read_text().strip()
        with psycopg.connect(password=password, connect_timeout=3) as conn:
            return conn.execute("SELECT 1").fetchone() == (1,)
    except (OSError, psycopg.Error):
        return False
