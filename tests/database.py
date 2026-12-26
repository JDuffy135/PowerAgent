"""Run against the disposable DB through scripts/test-db, as the app role."""

import os
from datetime import date as calendar_date, datetime, time
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import psycopg
from poweragent.core.readiness import ready
from poweragent.accounts.auth import scope as set_owner
from poweragent.accounts.profiles import age_on
from poweragent.core.units import display_quantity
from poweragent.records.workout_entry import proposed_date, time_of_day

assert proposed_date(datetime(2026, 1, 1, 3, 59)) == calendar_date(2025, 12, 31)
assert proposed_date(datetime(2026, 1, 1, 4, 0)) == calendar_date(2026, 1, 1)
for hour, minute, expected in [(3, 59, "Night"), (4, 0, "Morning"), (11, 59, "Morning"),
                               (12, 0, "Afternoon"), (17, 59, "Afternoon"), (18, 0, "Night")]:
    assert time_of_day(time(hour, minute), None) == expected
assert time_of_day(None, time(17, 47)) == "Afternoon" and time_of_day(None, None) is None


birth = calendar_date(1997, 7, 2)
assert age_on(birth, calendar_date(2026, 7, 1)) == 28
assert age_on(birth, calendar_date(2026, 7, 2)) == 29
assert age_on(birth, calendar_date(2026, 7, 3)) == 29
assert display_quantity(Decimal("0.000012"), "lb", "imperial") == {"value": "0.00001", "unit": "lb"}
assert display_quantity(Decimal("14.125"), "in", "metric") == {"value": "35.878", "unit": "cm"}
assert display_quantity(Decimal("1"), "mi", "metric") == {"value": "1.61", "unit": "km"}
assert display_quantity(Decimal("150.0"), "g", "metric") == {"value": "150", "unit": "g"}
assert display_quantity(Decimal("2140"), "kcal", "imperial") == {"value": "2140", "unit": "kcal"}


assert ready()
db = psycopg.connect(password=Path(os.environ["DB_PASSWORD_FILE"]).read_text().strip())
db.execute("SET CONSTRAINTS ALL IMMEDIATE")


def one(query, *values):
    return db.execute(query, values).fetchone()[0]


def reject(query, *values, error=psycopg.IntegrityError):
    try:
        with db.transaction():
            db.execute(query, values)
    except error:
        return
    raise AssertionError(query)


def insert(table, **fields):
    columns = ", ".join(fields)
    params = ", ".join(["%s"] * len(fields))
    return one(f"INSERT INTO {table} ({columns}) VALUES ({params}) RETURNING id", *fields.values())


def scope(owner):
    set_owner(db, owner)


assert one("SELECT count(*) FROM accounts") == 0
a, b = uuid4(), uuid4()
for owner in [b, a]:
    scope(owner)
    db.execute("INSERT INTO accounts(user_id) VALUES (%s)", (owner,))
assert one("SELECT count(*) FROM accounts") == 1
reject("INSERT INTO invitations VALUES ('x',now())", error=psycopg.errors.InsufficientPrivilege)
reject("INSERT INTO workouts(user_id,logged_on) VALUES (%s,current_date)", b,
       error=psycopg.errors.InsufficientPrivilege)
date = "2025-01-01"
reject("UPDATE schema_migrations SET checksum='bad'", error=psycopg.errors.InsufficientPrivilege)
reject("UPDATE accounts SET user_id=%s WHERE user_id=%s", uuid4(), a,
       error=psycopg.errors.InsufficientPrivilege)
turn = """INSERT INTO chat_requests(user_id,conversation_id,id,anchor,question,selection,generation,status)
          VALUES (%s,gen_random_uuid(),gen_random_uuid(),current_date,'Synthetic','{}',gen_random_uuid(),'active')"""
db.execute(turn, (a,))
reject(turn.replace("gen_random_uuid()", "(SELECT conversation_id FROM chat_requests LIMIT 1)", 1), a)
reject(turn, b, error=psycopg.errors.InsufficientPrivilege)
request_id = one("SELECT id FROM chat_requests")
memory_id = insert("memories", user_id=a, kind="decision", statement="Synthetic", origin="Lifter")
db.execute("INSERT INTO memory_support VALUES (%s,%s,%s)",(a,memory_id,request_id))
for column, key in (("request_id", request_id), ("memory_id", memory_id)):
    passage_sql = f"""INSERT INTO search_passages(user_id,note_id,field,digest,method,starts,ends,embedding,{column})
                      VALUES (%s,%s,'synthetic',gen_random_uuid(),'test',0,%s,'[1,0]',%s)"""
    db.execute(passage_sql,(a,key,1,key))
    reject(passage_sql,a,key,0,key)
    reject(passage_sql,a,uuid4(),1,key)
assert one("SELECT count(*) FROM search_passages") == 2
scope(b)
assert one("SELECT count(*) FROM memories") == one("SELECT count(*) FROM memory_support") == 0
assert one("SELECT count(*) FROM search_passages") == 0
reject("INSERT INTO memory_support VALUES (%s,%s,%s)",b,memory_id,request_id)
reject(passage_sql,b,memory_id,1,memory_id)
assert one("SELECT count(*) FROM chat_requests") == 0
scope(a)
db.execute("DELETE FROM memories")
db.execute("DELETE FROM chat_requests")
assert one("SELECT count(*) FROM search_passages") == 0
block = insert("blocks", user_id=a, name="Open", starts_on=date)
assert one("SELECT ends_on FROM blocks WHERE id=%s", block) is None
reject("INSERT INTO blocks(user_id,name,starts_on) VALUES (%s,'future',current_date+1)", a)
reject("UPDATE blocks SET ends_on=starts_on-1 WHERE id=%s", block)
insert("phases", user_id=a, name="Open", starts_on=date)
insert("phases", user_id=a, name="Overlap", starts_on=date, ends_on=date)
scope(b)
reject("INSERT INTO workouts(user_id,logged_on,block_id) VALUES (%s,%s,%s)", b, date, block)
scope(a)
reject("INSERT INTO workouts(user_id,logged_on,week) VALUES (%s,%s,1)", a, date)
reject("INSERT INTO workouts(user_id,logged_on,block_id) VALUES (%s,'2024-12-31',%s)", a, block)
w, continued = [insert("workouts", user_id=a, logged_on=date, block_id=block, week=3)
                for _ in range(2)]
unlabelled = insert("workouts", user_id=a, logged_on=date, block_id=block)
reject("UPDATE workouts SET explicitly_unassigned=true WHERE id=%s", unlabelled)
submission = "INSERT INTO period_submissions VALUES (%s,%s,'workout','{}',%s)"
db.execute(submission, (a, uuid4(), unlabelled))
scope(b)
assert one("SELECT count(*) FROM period_submissions") == 0
reject(submission, b, uuid4(), unlabelled)
scope(a)

day = "INSERT INTO program_days VALUES (%s,%s,3,%s)"
for workout, number in [(w, 4), (w, 5), (continued, 5)]:
    db.execute(day, (a, workout, number))
reject(day, a, w, 4)
reject(day, a, unlabelled, 5)
scope(b)
reject(day, b, w, 4)
scope(a)
reject("UPDATE workouts SET week=NULL WHERE id=%s", w)
reject("UPDATE blocks SET starts_on='2025-01-02' WHERE id=%s", block)
reject("UPDATE workouts SET user_id=%s WHERE id=%s", b, unlabelled)
reject("UPDATE workouts SET id=%s WHERE id=%s", uuid4(), w)
assert one("SELECT count(*) FROM workouts WHERE user_id=%s AND logged_on=%s", a, date) == 3

exercise = insert("exercises", user_id=a, name="Lift")
scope(b)
foreign = insert("exercises", user_id=b, name="Lift")
scope(a)
db.execute("INSERT INTO exercise_aliases VALUES (%s,%s,'Synthetic alias','synthetic alias')", (a, exercise))
reject("INSERT INTO exercise_aliases VALUES (%s,%s,'Foreign alias','foreign alias')", a, foreign)
reject("INSERT INTO exercise_links VALUES (%s,%s,%s,'-infinity',true)", a, exercise, foreign)
reject("INSERT INTO competition_preferences VALUES (%s,'bench','-infinity',%s)", a, foreign)
reject("INSERT INTO exercise_settings VALUES (%s,%s,'type','-infinity','42')", a, exercise)
scope(b)
assert one("SELECT count(*) FROM exercise_aliases") == 0
scope(a)

group = insert("activity_groups", user_id=a, workout_id=w, kind="superset")
activity = "INSERT INTO activities(user_id,workout_id,exercise_id,group_id,position) VALUES (%s,%s,%s,%s,1)"
reject(activity, a, w, foreign, group)
reject(activity, a, continued, exercise, group)
x, y = [insert("activities", user_id=a, workout_id=w, exercise_id=exercise, group_id=group,
               position=p) for p in (1, 2)]
upload = insert("uploads", user_id=a, record_type="workout")
scope(b)
reject("INSERT INTO source_occurrences(user_id,upload_id,excerpt) VALUES (%s,%s,'x')", b, upload)
scope(a)
source = insert("source_occurrences", user_id=a, upload_id=upload, excerpt="synthetic")
scope(b)
other = insert("workouts", user_id=b, logged_on=date)
assert one("SELECT count(*) FROM workouts WHERE id=%s", w) == 0
assert one("SELECT count(*) FROM source_occurrences WHERE id=%s", source) == 0
assert db.execute("UPDATE workouts SET notes='wrong' WHERE id=%s", (w,)).rowcount == 0
assert db.execute("DELETE FROM workouts WHERE id=%s", (w,)).rowcount == 0
reject("INSERT INTO workout_sources VALUES (%s,%s,%s)", b, other, source)
scope(a)
db.execute("INSERT INTO workout_sources VALUES (%s,%s,%s)", (a, w, source))

# Search reads notes with the caller's row security. Its index follows the source.
notes = "SELECT count(*) FROM search_notes WHERE note_id=%s AND field='notes'"
passage = """INSERT INTO search_passages(user_id,note_id,field,digest,method,starts,ends,embedding,workout_id,activity_id)
             VALUES (%s,%s,'notes',md5('x')::uuid,'synthetic',0,1,'[1,0]',%s,%s)"""
db.execute("UPDATE activities SET notes='synthetic cue' WHERE id=%s", (x,))
assert one(notes, x) == 1 and one(notes, y) == 0
db.execute(passage, (a, x, w, x))
reject(passage, a, y, w, x)
reject(passage, a, foreign, w, None)
reject("UPDATE search_passages SET starts=0", error=psycopg.errors.InsufficientPrivilege)
scope(b)
assert one(notes, x) == 0 and one("SELECT count(*) FROM search_passages") == 0
reject(passage, a, w, w, None, error=psycopg.errors.InsufficientPrivilege)
reject(passage, b, w, w, None)
scope(a)

revision = "SELECT revision FROM workouts WHERE id=%s"
before = one(revision, w)
s = insert("activity_sets", user_id=a, workout_id=w, activity_id=x, group_id=group,
           round_number=2, position=1, resistance="weight", load=Decimal("92.5000"),
           load_unit="kg", load_meaning="per_side", reported_reps=Decimal("0.99"),
           full_reps=0, partial=True, partial_fraction=Decimal("0.99"), rpe=8, rpe_kind="range", rpe_end=9)
assert one(revision, w) > before
assert db.execute("UPDATE workouts SET notes='stale' WHERE id=%s AND revision=%s", (w, before)).rowcount == 0
partner = insert("activity_sets", user_id=a, workout_id=w, activity_id=y, group_id=group,
                 round_number=2, position=1, reported_reps=14)
before = one(revision, w)
db.execute("UPDATE activity_sets SET notes='edited' WHERE id=%s", (s,))
assert one(revision, w) > before
assert one("SELECT reported_reps FROM activity_sets WHERE id=%s AND round_number=2", partner) == 14
assert one("""SELECT count(*) FROM activity_sets s WHERE user_id=%s AND workout_id IN
    (SELECT workout_id FROM program_days WHERE user_id=%s AND day IN (4,5))""", a, a) == 2
assert one("SELECT reported_reps FROM activity_sets WHERE id=%s", s) == Decimal("0.99")
assert one("SELECT round(load_lb*0.45359237,4) FROM activity_sets WHERE id=%s", s) == Decimal("92.5000")
reject("UPDATE activity_sets SET workout_id=%s WHERE id=%s", continued, s)
for change in ["load_unit='cm'", "load=-1", "duration_input='-1'", "duration_input='10:60'", "reported_reps=-1",
               "rpe=11", "rpe_end=7", "rpe_kind='<',rpe=0,rpe_end=NULL",
               "load_meaning='assistance',load=0", "distance_unit='kg',distance=1"]:
    reject(f"UPDATE activity_sets SET {change} WHERE id=%s", s)
db.execute("UPDATE activity_sets SET load=0,load_meaning='added',rpe=0,rpe_end=10 WHERE id=%s", (s,))
assert one("SELECT load_lb FROM activity_sets WHERE id=%s", s) == 0
assert one("SELECT load_lb FROM activity_sets WHERE id=%s", partner) is None

for entered, seconds in [("0.0100", "0.0100"), ("30:00", "1800"), ("1:02:03.45", "3723.45")]:
    assert one("UPDATE activity_sets SET duration_input=%s WHERE id=%s RETURNING duration_seconds",
               entered, partner) == Decimal(seconds)
assert one("UPDATE activity_sets SET distance=1609.344,distance_unit='m' WHERE id=%s RETURNING distance_mi",
           partner) == 1
before = one(revision, w)
db.execute("SET CONSTRAINTS ALL DEFERRED")
db.execute("UPDATE activities SET position=3-position WHERE workout_id=%s", (w,))
db.execute("SET CONSTRAINTS ALL IMMEDIATE")
assert one(revision, w) > before
assert one("SELECT position FROM activities WHERE id=%s", x) == 2

profile = insert("profiles", user_id=a, height=Decimal("10.5"), height_feet=5, height_unit="in")
assert one("SELECT height_in FROM profiles WHERE id=%s", profile) == Decimal("70.5")
reject("INSERT INTO profiles(user_id) VALUES (%s)", a)
reject("UPDATE profiles SET height=0,height_feet=NULL WHERE id=%s", profile)
for unit, factor in [("kg","0.45359237"), ("cm","2.54"), ("km","1.609344"), ("m","1609.344")]:
    for value in [Decimal("92.500000"), Decimal("0.0000000000000000000000000123")]:
        assert one("SELECT round(canonical(%s,%s)*%s,scale(%s))", value, unit, Decimal(factor), value) == value
for _ in range(2):
    reading = insert("weigh_ins", user_id=a, logged_on=date, weight=Decimal("92.5000"), unit="kg")
for units in ["imperial", "metric"] * 3:
    db.execute("UPDATE profiles SET display_units=%s WHERE id=%s", (units, profile))
assert one("SELECT weight::text FROM weigh_ins WHERE id=%s AND revision=1", reading) == "92.5000"
for bad in ["0","-1","NaN","Infinity"]:
    reject("UPDATE weigh_ins SET weight=%s WHERE id=%s", bad, reading)
measure = insert("circumferences", user_id=a, logged_on=date, measurement=Decimal("35.8775"),
                 unit="cm", site="arm", side="both")
assert one("SELECT measurement_in FROM circumferences WHERE id=%s", measure) == Decimal("14.125")
meal = insert("nutrition", user_id=a, logged_on=date, protein_g=150, carbohydrate_g=250, fat_g=60)
assert one("SELECT estimated_kcal FROM nutrition WHERE id=%s", meal) == 2140
scope(b)
insert("nutrition", user_id=b, logged_on=date, supplied_kcal=0)
scope(a)
reject("INSERT INTO nutrition(user_id,logged_on,supplied_kcal) VALUES (%s,%s,1)", a, date)
reject("UPDATE nutrition SET fat_g=NULL WHERE id=%s", meal)
db.execute("UPDATE nutrition SET supplied_kcal=2000, fat_g=0 WHERE id=%s", (meal,))
assert one("SELECT estimated_kcal FROM nutrition WHERE id=%s", meal) is None
db.execute("DELETE FROM workouts WHERE id=%s", (w,))
assert one("SELECT count(*) FROM activity_sets WHERE workout_id=%s", w) == 0
assert one("SELECT count(*) FROM search_passages") == 0
assert one("SELECT count(*) FROM workouts WHERE id=%s", continued) == 1
db.rollback()
db.close()
print("Ownership, membership, revisions, dates and decimal checks passed")
