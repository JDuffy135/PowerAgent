"""Persist installation changes and account-scoped delivery."""
from psycopg.types.json import Jsonb


def publish(db, selection):
    previous, = db.execute("SELECT selection FROM model_configuration").fetchone()
    if previous == selection:
        return

    previous, notice = db.execute("""
        SELECT selection, active_notice FROM model_configuration FOR UPDATE
    """).fetchone()
    if previous == selection:
        return
    hosted = {role: choice for role, choice in selection.items() if choice["mode"] == "hosted"}
    changed = {role: choice for role, choice in hosted.items() if previous.get(role) != choice}
    if changed:
        notice, = db.execute("""
            INSERT INTO model_configuration_notices (hosted_roles) VALUES (%s) RETURNING id
        """, (Jsonb(changed),)).fetchone()
    elif not hosted:
        notice = None
    db.execute("""
        UPDATE model_configuration SET selection=%s, active_notice=%s, revision=gen_random_uuid()
    """,
               (Jsonb(selection), notice))


def revision(db, *, lock=False):
    query = "SELECT revision FROM model_configuration"
    return db.execute(query + (" FOR SHARE" if lock else "")).fetchone()[0]


def pending(db, owner):
    rows = db.execute("""
        SELECT n.id, n.hosted_roles FROM model_configuration_notices n
        JOIN accounts a ON a.user_id=%s AND a.created_at <= n.issued_at
        LEFT JOIN model_notice_deliveries d ON (d.user_id,d.notice_id)=(a.user_id,n.id)
        WHERE d.notice_id IS NULL ORDER BY n.issued_at, n.id
    """, (owner,)).fetchall()
    return [{"id": key, "roles": roles} for key, roles in rows]


def mark_delivered(db, owner, notice):
    db.execute("""
        INSERT INTO model_notice_deliveries (user_id, notice_id)
        SELECT a.user_id, n.id FROM accounts a
        JOIN model_configuration_notices n ON n.id=%s AND a.created_at <= n.issued_at
        WHERE a.user_id=%s
        ON CONFLICT DO NOTHING
    """, (notice, owner))
    return db.execute("""
        SELECT 1 FROM model_notice_deliveries WHERE user_id=%s AND notice_id=%s
    """, (owner, notice)).fetchone() is not None


def hosted_state(db, owner, selection):
    """Check the active deployment and account before sending hosted content."""
    current, notice = db.execute("""
        SELECT selection, active_notice FROM model_configuration FOR SHARE
    """).fetchone()
    if current != selection or notice is None:
        return "configuration_changed"
    if not db.execute("SELECT 1 FROM accounts WHERE user_id=%s", (owner,)).fetchone():
        return "account_unavailable"
    # An account created after the change saw the active disclosure at signup.
    if pending(db, owner):
        return "notice_pending"
    return None
