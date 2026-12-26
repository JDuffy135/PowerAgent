"""Synthetic A17, A18 and A21. Run inside the disposable HTTPS test stack."""
from uuid import uuid4
import secrets

from analytics_checks import done, lift
from chat_checks import ask, submit, wait
from search_checks import signup, Searcher, Embeddings, LIVE


def action(c, kind, item=None, status=200, **fields):
    if item:
        fields.update(id=item["id"], revision=item["revision"])
    data = dict(action=kind, submission_id=str(uuid4()), **fields)
    saved = c.use("chat/memories", data, status)
    if status == 200:
        assert c.use("chat/memories", data) == saved
        return saved["id"]


def one(c, kind):
    item, = [x for x in c.use("chat/memories") if x["kind"] == kind]
    return item


def lifts(c):
    return {x["starter_key"]: x["id"] for x in c.use("workouts/form")["exercises"]}


# One controlled history per paraphrase. Required evidence at each step:
# proposal only, adoption without completed work, two sessions plus bench
# improvement and a causal qualification, then the corrected decision only.
PROMPTS = ["Did the accessory change we discussed help my bench?", "Did our accessory experiment work for bench?",
           "Did pushdowns help my bench?", "What was the impact of the accessory change on bench?",
           "Did the experiment improve my bench?"]


def decision(c, index):
    ids = lifts(c)
    bench, push = ids["bench"], ids["rope_pushdown"]
    before = c.log("2026-11-25", lift(bench, done(200)))
    suggestion = ask(c, "What small accessory change could I try for bench?")
    assert "Optional experiment" in str(suggestion) and "pushdown" in str(suggestion)
    source = c.use("chat")[-1]
    ask(c, "Maybe I'll try pushdowns.")
    assert not c.use("chat/memories")
    prompt = PROMPTS[index]
    discussion = ask(c, prompt, fresh=True)
    assert all(x in str(discussion) for x in ("No explicit decision", source["id"], "assistant discussion", "analyst"))
    ask(c, "I’ll try pushdowns twice a week starting 2026-12-01.", fresh=True)
    choice = one(c, "decision")
    unlogged = ask(c, prompt, fresh=True)
    assert all(x in str(unlogged) for x in ("unverified", choice["id"], choice["messages"][0]["id"], "twice"))
    assert "Logged follow-through" not in str(unlogged)
    first = c.log("2026-12-03", lift(push, done(40, 10)))
    second = c.log("2026-12-08", lift(bench, done(210)), lift(push, done(40, 11)))
    result = ask(c, prompt, fresh=True)
    assert all(x in str(result) for x in (first, second, before, "2 completed sets in 2 sessions", "200 lb",
               "210 lb", "+10 lb", "cannot establish a cause", "analyst")), result["gaps"]
    assert not result["retry"]
    action(c, "edit", choice, statement="I’ll try pushdowns once a week starting 2026-12-01.")
    action(c, "forget", choice, status=409)
    corrected = ask(c, prompt, fresh=True)
    assert "once a week" in str(corrected) and "twice" not in str(corrected)
    assert not c.find('"twice a week"', sources=["conversations","memories"])["results"]
    print("A17", index+1, "passed", flush=True)


def review(c):
    bench = lifts(c)["bench"]
    reply = ask(c, "Why has my bench stalled in December from 2026-12-01 to 2026-12-20?", fresh=True)
    turn = c.use("chat")[-1]
    assert not any(x["kind"] == "interpretation" for x in c.use("chat/memories"))
    def remember(reply, request, old=None):
        i = next(i for i,x in enumerate(reply["lines"]) if x.get("inference"))
        return action(c, "replace" if old else "remember", old, request_id=request, line=i)
    key = remember(reply, turn["id"])
    c.log("2026-12-17", lift(lifts(c)["low_bar"], done(320)))
    assert one(c, "interpretation")["status"] == "active"
    # Earlier result never cited this newly qualifying set.
    c.log("2026-12-18", lift(bench, done(230)))
    flagged = one(c, "interpretation")
    assert flagged["status"] == "needs_review"
    fresh = ask(c, review=key)
    assert "230 lb" in str(fresh) and one(c, "interpretation") == flagged
    assert remember(fresh, c.use("chat")[-1]["id"], flagged) == key
    current = one(c, "interpretation")
    assert current["status"] == "active"
    action(c, "edit", current, statement="synthetic moonstone conclusion")
    assert "moonstone" in str(ask(c, "What conclusions did we save?"))
    original = c.use("chat")[-1]
    action(c, "forget", one(c, "interpretation"))
    assert "moonstone" in str(c.use("chat")) and c.use("chat")[-1]["excluded"]
    assert "moonstone" not in str(ask(c, "What conclusions did we save?"))
    assert "moonstone" not in str(ask(c, "What do you remember?", fresh=True))
    return original


def check_absent(c, original, deleted, survivor):
    assert not c.find('"moonstone"', sources=["conversations","memories"])["results"]
    assert "moonstone" in str(c.use("chat/" + original["id"]))
    prior = c.use("chat?conversation_id=" + original["conversation_id"])[-1]
    payload = dict(id=str(uuid4()), conversation_id=prior["conversation_id"],
                   previous_id=prior["id"], text="What conclusions do you remember?")
    c.use("chat", payload)
    continued = wait(c,payload)
    assert continued["status"] == "complete" and "moonstone" not in str(continued)
    c.use("chat", dict(id=str(uuid4()), conversation_id=prior["conversation_id"],
          previous_id=payload["id"],retry=original["id"]), 404)
    assert "moonstone" not in str(ask(c, "What conclusions do you remember?", fresh=True))
    c.use("chat/" + deleted["id"], status=404)
    c.use("chat", deleted, status=409)
    assert survivor in str(c.use("chat/memories"))
    assert "230 lb" in str(ask(c, "Best bench single in 2026?", fresh=True))


def deletion(c, other):
    statement = "I prefer neutral grip for rows"
    ask(c, statement, fresh=True)
    matches = c.find('"neutral grip"', sources=["conversations","memories"])
    assert {x["source"]["kind"] for x in matches["results"]} == {"conversations","memories"}
    assert any(x["location"]["field"] == "user" for x in matches["results"])
    deleted = submit(c, "I'll try synthetic amber curls.", fresh=True)
    wait(c, deleted)
    ask(c, statement)
    cid = deleted["conversation_id"]
    other.use("chat/delete", dict(conversation_id=cid), 404)
    other.use("chat?conversation_id="+cid, status=404)
    body = dict(conversation_id=cid)
    preview = c.use("chat/delete", body)
    assert len(preview["messages"]) == 2 and len(preview["keep"]) == len(preview["remove"]) == 1
    assert "amber" in preview["remove"][0]["statement"]
    assert c.use("chat/delete", body) == preview  # Cancel and reopen.
    ask(c, "What did we decide?", fresh=True)
    ask(c, statement, fresh=True)
    c.use("chat/delete", dict(body, token=preview["token"]), 409)
    preview = c.use("chat/delete", body)
    c.use("chat/delete", dict(body, token=preview["token"]))
    assert "amber" not in str(c.use("chat/memories"))
    survivor = one(c, "preference")
    assert len(survivor["messages"]) == 2 and cid not in str(survivor)
    assert not c.find('"amber"', sources=["conversations","memories"])["total"]
    return deleted, survivor["id"]


def ordinary_remarks(c):
    """Remarks and requests are answered as messages. Only training commitments and preferences are kept."""
    bench = lifts(c)["bench"]
    c.log("2026-11-25", lift(bench, done(200)))
    key = c.use("exercises", dict(name="Zercher", resistance="weight"))["id"]
    for text in ("I'll be traveling next week.", "I like to see how my bench moved this year", "I'll check my squat later.",
                 "I'm no longer hungry.", "I'll upload the rest of my workouts tomorrow", "I like this chart", "I will call my sister"):
        reply = str(ask(c, text, fresh=True))
        assert "Saved your" not in reply and "historical" not in reply, text
        assert not c.use("chat/memories"), text
    assert "200 lb" in str(ask(c, "I like to see how my bench moved this year", fresh=True))
    for count, (text, kind) in enumerate((("I'll deload next week.", "decision"), ("I plan to eat 180 g protein a day", "decision"),
            ("I'll try Zerchers twice a week", "decision"), ("I prefer short answers", "preference"),
            ("I like neutral grip for rows", "preference"), ("My goal is a 500 lb deadlift", "preference")), 1):
        assert "Saved your " + kind in str(ask(c, text, fresh=True)), text
        assert len(c.use("chat/memories")) == count
    assert next(x for x in c.use("chat/memories") if "Zerchers" in x["statement"])["exercise_id"] == key


def meanings(c, other):
    bench = lifts(c)["bench"]
    for day, note in enumerate(("I felt glassy", "I felt glassy", "The rep felt glassy", "I never felt glassy"), 1):
        c.log("2026-10-0"+str(day), lift(bench, done(100), notes=note))
    def notes():
        return {r["date"]: r for r in c.find('"glassy"')["results"]}
    source = notes()["2026-10-01"]
    args = dict(statement="Low readiness", wording="glassy", context="I felt", field="notes",
                note_id=source["location"]["note_id"], revision=source["source"]["revision"])
    action(other, "correct", status=404, **args)
    action(c, "correct", **args)
    assert sum(bool(r["interpretation"]) for r in notes().values()) == 1
    action(c, "meaning", one(c, "correction"), statement="Low readiness", wording="glassy", context="I felt")
    assert [day for day,r in sorted(notes().items()) if r["interpretation"]] == ["2026-10-01","2026-10-02"]
    action(c, "forget", one(c, "meaning"))
    assert sum(bool(r["interpretation"]) for r in notes().values()) == 1
    assert "User-corrected" in str(ask(c, 'Search notes for "glassy" on 2026-10-01', fresh=True))
    assert "Low readiness" not in str(ask(c, 'Search notes for "glassy" on 2026-10-02', fresh=True))
    clarified = dict(id=str(uuid4()), conversation_id=c.use("chat")[-1]["conversation_id"],
                     previous_id=c.use("chat")[-1]["id"], text="That note meant I lost my brace.")
    assert "this occurrence only" in str(c.use("chat",clarified))
    assert "lost my brace" in str(notes()["2026-10-02"]["interpretation"])
    action(c, "pin", exercise_id=bench, statement="Chest pad 3")
    c.log("2026-12-20", lift(bench, done(200), notes="Chest pad 4"))
    reply = ask(c, "What is my preferred bench setup?", fresh=True)
    assert "Chest pad 3" in str(reply) and "Chest pad 4" in str(reply)
    action(c, "edit", one(c, "pin"), statement="Chest pad 5")
    assert "Chest pad 5" in str(c.use("search/recall", dict(exercise_id=bench)))
    action(c, "forget", one(c, "pin"))
    assert not c.use("search/recall", dict(exercise_id=bench))["preferred"]


def quoted_source(c):
    """Permanent deletion also reaches an inference that quotes the record and replies repeating it."""
    bench = lifts(c)["bench"]
    key = c.log("2026-11-16", lift(bench, done(150), notes="Wasnt feeling particularly sexy, synthetic zebrafinch"))
    everywhere = ["memories", "conversations", "training_notes"]
    c.settled()
    reply = ask(c, "Search notes for fatigue on 2026-11-16", fresh=True)
    turn, lines = c.use("chat")[-1], reply["lines"] + reply["evidence"]
    line = next(i for i, x in enumerate(lines) if x.get("inference"))
    action(c, "remember", request_id=turn["id"], line=line)
    assert "zebrafinch" in str(ask(c, "What conclusions did we save?", fresh=True))
    repeated = c.use("chat")[-1]
    path = "sources/workouts/" + key
    draft = dict(action="delete", revision=c.use(path)["revision"])
    plan = c.use(path + "/preview", draft)
    c.use(path + "/save", dict(draft=draft, token=plan["token"], submission_id=str(uuid4())))
    assert "zebrafinch" not in str(c.use("chat/memories"))
    for request in (turn, repeated):
        saved = c.use("chat/" + request["id"])
        assert saved["status"] == "outdated" and "zebrafinch" not in str(saved)
    assert not c.find('"zebrafinch"', sources=everywhere)["total"]
    assert "zebrafinch" not in str(ask(c, "What conclusions did we save?", fresh=True))
    print("A20 deletion through a saved inference and its replies passed", flush=True)


def verify_memory(request, host, sql):
    service = Embeddings(host)
    service.start()
    try:
        c = signup(request, host, "memory-alpha")
        credentials = dict(username="memory-beta",password=secrets.token_urlsafe())
        other = signup(request, host, credentials["username"], credentials["password"])
        for index in range(5 if LIVE else 1):
            decision(signup(request, host, "decision-"+str(index)) if index else c, index)
        shared = shared_upload(c, other)
        isolated(c,other,*shared)
        request("logout",{},other.cookie)
        other.use("chat/memories",status=401)
        other.cookie = request("login",credentials)
        request("chat/memories",cookie=other.cookie,account=c.name,status=409)
        isolated(c,other,*shared)
        original = review(c)
        deleted, survivor = deletion(c, other)
        meanings(c, other)
        action(other, "forget", one(c, "decision"), status=404)
        other.use("chat/"+original["id"], status=404)
        assert not other.find('"pushdowns"', sources=["conversations","memories"])["results"]
        assert "pushdowns" not in str(ask(other, "What did we decide?"))
        if not LIVE:
            approval = signup(request, host, "memory-approval")
            deferred_review(approval)
            quoted_source(signup(request, host, "memory-quotes"))
            ordinary_remarks(signup(request, host, "memory-remarks"))
            ask(approval, "I'll try pushdowns once a week.", fresh=True)
            ask(approval, "I stopped doing pushdowns.")
            assert one(approval, "decision")["status"] == "historical"
            assert "no longer current" in str(ask(approval, "What did I decide?"))
            delayed = submit(c,"Explain slow synthetic bench stall on 2026-12-18",fresh=True)
            body = dict(conversation_id=delayed["conversation_id"])
            preview = c.use("chat/delete",body)
            assert preview["messages"][0]["status"] == "active"
            c.use("chat/delete",dict(body,token=preview["token"]))
        c.settled(sources=["memories","conversations","training_notes"])
        host("scripts/rebuild-search")
        c.settled(sources=["memories","conversations","training_notes"])
        check_absent(c, original, deleted, survivor)
        assert sql("""SELECT count(*) FROM search_passages p JOIN chat_requests r
                      ON (p.user_id,p.request_id)=(r.user_id,r.id) WHERE r.excluded""") == "0"
        if not LIVE:
            c.use("chat/"+delayed["id"],status=404)
            assert not c.find('"slow synthetic"', sources=["conversations"])["total"]
        print("A18 revision, replacement, meanings, pins, forget, deletion, isolation and rebuild passed", flush=True)
        return [c.cookie, other.cookie, original, deleted, survivor, shared]
    finally:
        service.stop()


def resume_memory(request, state):
    a,b,original,deleted,survivor,shared = state
    c = Searcher(request,"memory-alpha",a)
    check_absent(c, original, deleted, survivor)
    assert "Low readiness" in str(c.find('"glassy"'))
    other = Searcher(request,"memory-beta",b)
    isolated(c,other,*shared)
    assert not other.use("chat/memories")
    other.use("chat/"+original["id"], status=404)
    print("A18 and memory isolation after restart passed")


def shared_upload(c, other):
    text = """2024-03-14 Lift
Bench press (90kgx1, 82.5Gx4)
Reps: 1,8,8,7,7
Notes: Also did a 100 kg single."""
    for client in (c, other):
        review = client.start(text)
        bench = lifts(client)["bench"]
        while required := [q for q in review["questions"] if q["code"] not in ("load_unit","extra_set")]:
            q = required[0]
            value = bench if q["code"] == "exercise" else q["choices"][0]["value"]
            review = client.step(review,"answer",q["id"],value=value)
        saved = client.save(review)
        if client is c:
            pending = saved["id"]
            source = c.ask("training", first="2024-03-14", last="2024-03-14")["frequency"]["workout_ids"][0]
            c.correct(source, lambda w: w.update(notes="Alpha private firefly"))
        else:
            for code, value in (("load_unit","kg"), ("extra_set","accept")):
                q = next(q for q in saved["questions"] if q["code"] == code)
                d = dict(action="answer", ids=[q["id"]],value=value)
                saved = client.post(client.post(saved,"preview",d),"approve",d)
    c.use("profile/settings", dict(revision=c.use("profile")["revision"], birth_date="1998-01-10",
          gender="Synthetic", height=dict(value="180",unit="cm"), display_units="imperial",
          squat="low_bar", deadlift="conventional", thresholds={"femur":{"lower":"22","upper":"25"}}))
    return source,pending


def isolated(c, other, source, pending):
    other.use("imports/"+pending,status=404)
    other.use("sources/workouts/"+source,status=404)
    assert c.use("profile")["thresholds"] and not other.use("profile")["thresholds"]
    for client, sets, best in ((c,5,"198.4 lb"),(other,6,"220.5 lb")):
        chart = client.ask("training",first="2024-03-14",last="2024-03-14")
        assert chart["volume"]["sets"] == sets and bool(chart["coverage"]["sessions_with_pending_review"]) == (client is c)
        assert best in str(ask(client, "Best bench single on 2024-03-14?", fresh=True))
        assert bool(client.find('"firefly"')["total"]) == (client is c)
    assert "pushdowns" not in str(ask(other, "What do you remember?"))


def deferred_review(c):
    """Approve an omitted single after the comparison was saved."""
    review = c.start("2024-03-14 Lift\nBench press (90kgx1)\nReps: 1\nNotes: Also did a 100 kg single.")
    while required := [q for q in review["questions"] if q["code"] != "extra_set"]:
        q = required[0]
        review = c.answer(review,q["code"],lifts(c)["bench"] if q["code"] == "exercise" else None)
    saved = c.save(review)
    question = "Why did my bench stall between 2024-03-01 and 2024-03-31?"
    comparison = ask(c, question, fresh=True)
    turn = c.use("chat")[-1]
    index = next(i for i, line in enumerate(comparison["lines"]) if line.get("inference"))
    assert "198.4 lb" in str(comparison) and "220.5 lb" not in str(comparison)
    action(c, "remember", request_id=turn["id"], line=index)
    assert one(c, "interpretation")["status"] == "active"
    q = next(q for q in saved["questions"] if q["code"] == "extra_set")
    decision_data = dict(action="answer", ids=[q["id"]], value="accept")
    c.post(c.post(saved, "preview", decision_data), "approve", decision_data)
    assert one(c, "interpretation")["status"] == "needs_review"
    fresh = ask(c, question, fresh=True)
    assert "220.5 lb" in str(fresh) and "Needs review" in str(fresh)
    assert turn["reply"] == c.use("chat/" + turn["id"])["reply"]
    action(c, "forget", one(c, "interpretation"))
    assert "220.5 lb" in str(ask(c, "Best bench single on 2024-03-14?", fresh=True))
    print("Deferred approval changed the saved comparison. Recalculation, decline and forget passed.")
