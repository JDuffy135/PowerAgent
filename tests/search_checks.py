"""Synthetic A15, A16 and search isolation checks over the disposable HTTPS stack.

A small labelled history states which sources each search needs, which are only possible
matches and which are distractors. Live runs use the real local embedding model.
"""
import os
from pathlib import Path
import secrets
import time
from uuid import uuid4

from analytics_checks import Lifter, done, lift

LIVE = os.environ.get("POWERAGENT_CHECK_MODELS") == "1"
SETUP = "0 holes visible above the chest pad selector and 2 below the seat selector. Explosive start, controlled negative"


class Searcher(Lifter):
    def find(self, query, status=200, **filters):
        return self.use("search", dict(query=query, **filters), status)

    def settled(self, query="synthetic", **filters):
        """Wait until the worker has indexed every current note."""
        for _ in range(180):
            result = self.find(query, **filters)
            if result["coverage"]["meaning"]["status"] == "complete":
                return result
            time.sleep(1)
        raise AssertionError(result["coverage"])


class Embeddings:
    """The embedding service of the disposable project, real or synthetic."""

    def __init__(self, host):
        self.host = host
        self.name = os.environ["COMPOSE_PROJECT_NAME"] + "-embeddings-" + secrets.token_hex(4)

    def start(self):
        if LIVE:
            self.host("docker", "compose", "start", "ollama")
            return
        self.host("docker", "run", "-d", "--rm", "--name", self.name, "--network", os.environ["COMPOSE_PROJECT_NAME"] + "_models",
                  "--network-alias", "ollama", os.environ["COMPOSE_PROJECT_NAME"] + "-api", "python", "-c",
                  Path(__file__).with_name("embedding_stub.py").read_text())

    def stop(self):
        if LIVE:
            self.host("docker", "compose", "stop", "ollama")
        else:
            self.host("docker", "stop", self.name)


def days(result, **wanted):
    return {row["date"] for row in result["results"] if all(row[key] == value for key, value in wanted.items())}


def on(result, day, text=""):
    row, = [row for row in result["results"] if row["date"] == day and text in row["excerpt"]]
    return row


def signup(request, host, name, password=None):
    cookie = request("register", dict(username=name, password=password or secrets.token_urlsafe(),
                                      code=host("scripts/account", "invite")))
    c = Searcher(request, name, cookie)
    c.use("profile/setup", dict(birth_date="1998-01-10", gender="Synthetic", height={"value": "180", "unit": "cm"},
          display_units="imperial", initial_weight={"value": "190", "unit": "lb"}, weigh_date="2025-06-01",
          squat="low_bar", deadlift="conventional"))
    return c


def machine(c, name, **fields):
    return c.use("exercises", dict(name=name, resistance="weight", load_meaning="total", confirm_aliases=True, **fields))["id"]


def verify_search(request, host, sql, foreign):
    c, other = signup(request, host, "search-alpha"), signup(request, host, "search-beta")
    known = {row["starter_key"]: row["id"] for row in c.use("workouts/form")["exercises"]}
    bench, pull, squat = known["bench"], known["conventional"], known["low_bar"]
    row = machine(c, "Arsenal unilateral low row", manufacturer="Arsenal", grip="Neutral", aliases=["arsenal low row"])
    wide = machine(c, "Arsenal unilateral low row", manufacturer="Arsenal", grip="Wide")
    megamass = machine(c, "Megamass T-bar high row", manufacturer="Megamass")
    block = c.period("blocks", "Winter strength", "2026-11-01", goal="Build a stronger pause off the chest")

    c.log("2026-09-10", lift(bench, done(225, 3), notes="No shoulder pain at all"))
    c.log("2026-09-14", lift(megamass, done(90, 12), notes="Chest pad moved from 2 to 3. Keep 2 for the other row"))
    c.log("2026-10-02", lift(squat, done(315, 5), notes="Knee sleeves were worn and rolled down"))
    c.log("2026-11-05", lift(bench, done(235), notes="Felt fatigued despite good sleep. Top set moved at least as well as last week"))
    c.log("2026-11-16", lift(bench, done(225), notes="Wasnt feeling particularly sexy, had trouble loading my chest and back"))
    c.log("2026-11-20", lift(row, done(170, 12), notes="1 hole visible above the chest pad selector"))
    nov27 = c.log("2026-11-27", lift(pull, done(455), notes="So tired, nearly falling asleep on my way to the gym. Also lost my brace"),
                  notes="Synthetic session remark about parking")
    dec7 = c.log("2026-12-07", lift(bench, done(255), notes="Ugly rep but it went up. Everything after it went well"),
                 lift(row, done(180, 13), done(180, 12), notes=SETUP))
    c.log("2026-12-10", lift(megamass, done(100, 10), notes="Chest pad on 3, seat on 5"))
    c.log("2026-12-11", lift(wide, done(150, 10), notes="4 holes visible above the chest pad selector"))

    # Keywords and recall work before any embedding exists, and say what is missing.
    result = c.find("fatigue")
    assert result["coverage"]["meaning"]["status"] == "unavailable" and result["coverage"]["meaning"]["reason"] == "unavailable"
    assert days(result) == {"2026-11-05", "2026-11-27"}, days(result)
    assert on(result, "2026-11-27")["matched_by"] == ["tiredness_wording"]

    # A15. Direct lookup by date, unaffected by other machines and grips.
    found = c.find("How did I set up the Arsenal low row last time?")["exercises"]
    assert [item["id"] for item in found["matches"]] == [row] and found["basis"] == "name" and not found["ambiguous"]
    found = c.find("Arsenal unilateral low row")["exercises"]
    assert {item["id"] for item in found["matches"]} == {row, wide} and found["ambiguous"]
    recall = c.use("search/recall", dict(exercise_id=row))
    last, = recall["last_performed"]
    assert last == recall["last_setup"][0] and len(recall["last_setup"]) == 1 and recall["setup_unrecorded_since"] == []
    assert last["logged_on"] == "2026-12-07" and last["source"]["id"] == dec7
    entry, = last["entries"]
    assert entry["notes"] == SETUP
    assert [(item["load"]["value"], item["load"]["unit"], item["reps"]) for item in entry["sets"]] == [
        ("180.000000000000" if "." in item["load"]["value"] else "180", "lb", reps) for item, reps in zip(entry["sets"], ("13", "12"))]
    opened = c.use("sources/workouts/" + dec7)
    assert opened["revision"] == last["source"]["revision"]
    assert opened["values"]["entries"][1]["notes"] == SETUP
    again = c.log("2026-12-14", lift(row, done(185, 11)))
    recall = c.use("search/recall", dict(exercise_id=row))
    assert [item["source"]["id"] for item in recall["last_performed"]] == [again]
    assert [item["source"]["id"] for item in recall["last_setup"]] == [dec7]
    assert recall["setup_unrecorded_since"] == ["2026-12-14"]
    twin = c.log("2026-12-14", lift(row, done(190, 9)))
    recall = c.use("search/recall", dict(exercise_id=row))
    assert {item["source"]["id"] for item in recall["last_performed"]} == {again, twin}
    assert recall["last_performed_order_unclear"]
    recall = c.use("search/recall", dict(exercise_id=row, last="2026-11-30"))
    assert [item["logged_on"] for item in recall["last_setup"]] == ["2026-11-20"]
    print("A15 setup recall, unclear order and unrecorded setup passed", flush=True)

    service = Embeddings(host)
    service.start()
    try:
        c.settled()
        # A16. The possible reading is found by meaning and stays labelled as one.
        for query in ("fatigue", "When did I feel worn out?"):
            result = c.find(query)
            top = [item["date"] for item in result["results"]][:5]
            assert {"2026-11-05", "2026-11-16", "2026-11-27"} <= set(top), (query, top)
            assert on(result, "2026-11-27")["wording"] == on(result, "2026-11-05")["wording"] == "mentioned"
            possible = on(result, "2026-11-16", "sexy")
            assert possible["wording"] == "related" and possible["highlights"] == []
            assert possible["matched_by"] == ["meaning"]
            assert "moved at least as well" in on(result, "2026-11-05")["excerpt"]
            assert not [item for item in result["results"] if "Ugly" in item["excerpt"] and item["wording"] != "related"]
        assert result["counts"]["notes_matching_words"] == 2
        result = c.find("shoulder pain")
        assert result["results"][0]["date"] == "2026-09-10" and result["results"][0]["wording"] == "denied"
        assert days(result, wording="mentioned") == set()
        source = on(c.find("falling asleep"), "2026-11-27")
        assert source["source"] == {"kind": "workouts", "id": nov27, "revision": c.use("sources/workouts/" + nov27)["revision"]}
        assert source["exercise"]["id"] == pull and source["session"]["block_name"] == "Winter strength"
        assert source["sets"][0]["load"]["unit"] == "lb" and source["excerpt"][slice(*[source["highlights"][0][k] for k in ("start", "end")])]
        empty = c.find("quarterly tax paperwork")
        assert empty["results"] == [] and empty["coverage"]["meaning"]["status"] == "complete", empty["results"]
        print("A16 meaning, denial and possible interpretations passed" + (" with the live model" if LIVE else ""), flush=True)

        # Quotes, filters, identity and paging.
        assert days(c.find('"chest pad selector"')) == {"2026-11-20", "2026-12-07", "2026-12-11"}
        assert days(c.find('"CHEST  pad selector"', exercise_id=[row])) == {"2026-11-20", "2026-12-07"}
        assert c.find('"chest selector pad"')["results"] == []
        assert days(c.find('"chest pad"', first="2026-12-08", last="2026-12-10")) == {"2026-12-10"}
        assert days(c.find("fatigue", block_id=block)) >= {"2026-11-05", "2026-11-27"}
        assert "2026-09-10" not in days(c.find("shoulder pain", block_id=block))
        goal = c.find("stronger pause", kinds=["blocks"])["results"]
        assert goal[0]["source"]["id"] == block and goal[0]["location"]["field"] == "goal"
        assert days(c.find('"parking"', exercise_id=[pull])) == set() and days(c.find('"parking"')) == {"2026-11-27"}
        first, second = (c.find("chest pad", limit=1, offset=offset) for offset in (0, 1))
        assert first["total"] == second["total"] > 1 and first["more"] and first["results"] != second["results"]
        phase = c.period("phases", "Short cut", "2026-12-08", "2026-12-12")
        assert days(c.find("chest pad", phase_id=phase, kinds=["workouts"])) == {"2026-12-10", "2026-12-11"}
        belted = c.log("2026-12-15", lift(squat, done(365, belt=True), notes="Synthetic belt cue felt good"),
                       lift(pull, done(405, belt=False), notes="Synthetic belt cue felt good"))
        result = c.find("belt cue", belt="used")
        assert [item["exercise"]["id"] for item in result["results"]] == [squat]
        assert [item["exercise"]["id"] for item in c.find("belt cue", belt="not_used")["results"]] == [pull]
        assert all(item["same_wording_on"] == ["2026-12-15"] for item in c.find('"belt cue"')["results"])
        for bad in (dict(query=" "), dict(query="..."), dict(query="x\x00y"), dict(query="x", first="2026-12-02", last="2026-12-01"),
                    dict(query="x", limit=101), dict(query="x", owner="other")):
            c.use("search", bad, 422)
        for missing in (dict(block_id=str(uuid4())), dict(exercise_id=[str(uuid4())])):
            c.find("x", 404, **missing)
        # A rename and a new alias apply to old notes without indexing them again.
        saved = c.use("exercises/" + megamass)
        fields = {key: saved[key] for key in ("manufacturer", "machine", "grip", "execution", "distinguishing_label", "resistance",
                                              "bodyweight", "load_meaning", "import_weight_unit", "revision")}
        c.use(f"exercises/{megamass}/identity", dict(fields, name="Synthetic lever row", aliases=["yellow lever"], confirm_aliases=True))
        renamed = c.find('"yellow lever"')
        assert days(renamed) == {"2026-09-14", "2026-12-10"} and renamed["results"][0]["exercise"]["name"] == "Synthetic lever row"
        assert [item["id"] for item in renamed["exercises"]["matches"]] == [megamass]
        print("Quotes, filters, paging and live exercise names passed", flush=True)

        # A21. Identical notes in another account, then attempts to cross over.
        other_bench = {row["starter_key"]: row["id"] for row in other.use("workouts/form")["exercises"]}["bench"]
        theirs = other.log("2026-11-27", lift(other_bench, done(200), notes="So tired, nearly falling asleep on my way to the gym. Also lost my brace"))
        found = other.settled("fatigue")
        assert [item["source"]["id"] for item in found["results"]] == [theirs] and found["coverage"]["notes_searched"] == 1
        assert theirs not in {item["source"]["id"] for item in c.find("fatigue", limit=100)["results"]}
        assert other.find('"yellow lever"')["exercises"]["matches"] == []
        other.find("fatigue", 404, exercise_id=[row])
        other.find("fatigue", 404, block_id=block)
        other.use("search/recall", dict(exercise_id=row), 404)
        request("search", dict(query="fatigue"), other.cookie, account="search-alpha", status=409)
        request("search", dict(query="fatigue"), account="search-alpha", status=401)
        request("search", dict(query="fatigue"), c.cookie, account="search-alpha", header=False, status=403)

        # Corrections and deletion take effect on the next search, before any indexing.
        def reword(day, text):
            def update(workout):
                workout["entries"][0]["notes"] = text
            return lambda key: c.correct(key, update)

        reword(None, "Lost my brace. I meant bracing, energy was normal")(nov27)
        result = c.find("fatigue")
        assert "2026-11-27" not in days(result, wording="mentioned") and "asleep" not in str(result)
        assert result["coverage"]["meaning"]["status"] in {"partial", "complete"}
        result = c.settled("fatigue")
        assert "2026-11-27" not in days(result, wording="mentioned") and "asleep" not in str(result)
        owner = sql("SELECT user_id FROM credentials WHERE username='search-alpha'")
        count = f"SELECT count(*) FROM search_passages WHERE user_id='{owner}'"
        stale = f"""SELECT count(*) FROM search_passages p WHERE user_id='{owner}' AND NOT EXISTS (SELECT FROM search_notes n
                    WHERE (n.note_id,n.field,n.digest)=(p.note_id,p.field,p.digest))"""
        for _ in range(60):
            if sql(stale) == "0":
                break
            time.sleep(1)
        assert sql(stale) == "0"

        def move(workout):
            workout["logged_on"] = "2026-12-01"
        nov5, = [item["source"]["id"] for item in c.find("fatigued")["results"] if item["date"] == "2026-11-05"]
        before = sql(f"SELECT count(*) FROM search_passages WHERE workout_id='{nov5}'")
        c.correct(nov5, move)
        assert "2026-12-01" in days(c.find("fatigue", first="2026-12-01")) and c.find("fatigue")["coverage"]["meaning"]["status"] == "complete"
        assert sql(f"SELECT count(*) FROM search_passages WHERE workout_id='{nov5}'") == before
        c.edit("sources/workouts/" + nov5, "delete")
        assert sql(f"SELECT count(*) FROM search_passages WHERE workout_id='{nov5}'") == "0"
        assert "fatigued" not in str(c.find("fatigued", limit=100)["results"]).casefold()
        c.edit("sources/workouts/" + belted, "delete")
        assert c.find('"belt cue"')["results"] == []

        # Unfinished import material is not history. A saved note can still flag open questions.
        review = c.start("Dec 16, 2026\nBench\n225 lb x 3\nzebrafish wording in a staged note")
        assert c.find('"zebrafish"')["results"] == []
        c.post(review, "cancel")
        upload = sql(f"INSERT INTO uploads(user_id,record_type) VALUES ('{owner}','workout') RETURNING id")
        sql(f"""INSERT INTO source_occurrences(user_id,upload_id,excerpt,workout_id,pending)
                VALUES ('{owner}','{upload}','walrus excerpt','{dec7}','{{"kind":"synthetic walrus"}}')""")
        assert c.find('"walrus"')["results"] == []
        assert on(c.find("ugly rep"), "2026-12-07", "Ugly")["session"]["unresolved_import"]
        print("Isolation, corrections, moved dates, deletion and unfinished imports passed", flush=True)

        # Rebuild from saved notes. The result matches the original index.
        c.settled()
        signature = f"SELECT md5(string_agg(concat_ws('|',note_id,field,digest,starts,ends),',' ORDER BY note_id,field,starts)) FROM search_passages WHERE user_id='{owner}'"
        expected, size = sql(signature), sql(count)
        earlier = [(item["source"], item["location"], item["wording"]) for item in c.find("fatigue")["results"]]
        host("scripts/rebuild-search")
        c.settled()
        assert (sql(signature), sql(count)) == (expected, size) and int(size) > 0
        assert [(item["source"], item["location"], item["wording"]) for item in c.find("fatigue")["results"]] == earlier
    finally:
        service.stop()

    # The outage keeps names, words, quotes and recall, and reports the reduced coverage.
    result = c.find("chest pad selector")
    assert days(result) >= {"2026-11-20", "2026-12-07", "2026-12-11"}
    assert result["coverage"]["meaning"]["status"] == "unavailable" and not result["counts"]["notes_related_by_meaning_only"]
    assert result["coverage"]["meaning"]["indexed"] == result["coverage"]["meaning"]["notes"]
    print("Rebuilding and reduced coverage during an outage passed", flush=True)
    return [c.cookie, other.cookie, dec7, theirs, expected, signature]


def resume_search(request, sql, state):
    cookie, other_cookie, dec7, theirs, expected, signature = state
    c, other = Searcher(request, "search-alpha", cookie), Searcher(request, "search-beta", other_cookie)
    assert sql(signature) == expected
    assert dec7 in {item["source"]["id"] for item in c.find("chest pad selector")["results"]}
    assert [item["source"]["id"] for item in other.find("fatigue")["results"]] == [theirs]
