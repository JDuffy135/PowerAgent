"""Apply a lifter's clarification at its source, or an explicitly saved
expression in a matching context. Never rewrite the original note."""
import re

from poweragent.search import wording
from poweragent.training.periods import rows


def subject(text):
    if re.search(r"\b(rep|bar|set|lift)\b", text, re.I):
        return "movement"
    if re.search(r"\b(i|my|me|feel\w*|felt|wasn['’]?t)\b", text, re.I):
        return "lifter"


def annotate(account, notes, query):
    rules = rows(account, """SELECT id,kind,statement,wording,context,exercise_id,note_id,field,evidence_version,
            revision,discussed FROM memories WHERE user_id=%s AND kind IN ('meaning','correction')
            AND status='active' ORDER BY kind,id""")
    for note in notes:
        if note["kind"] in ("memories", "conversations"):
            continue
        for rule in rules:
            local = rule["kind"] == "correction"
            if local:
                if (rule["note_id"], rule["field"], rule["evidence_version"]) != (
                        note["note_id"], note["field"], str(note["digest"])):
                    continue
            elif rule["exercise_id"] and rule["exercise_id"] != note["exercise_id"]:
                continue
            text = note["content"]
            match = wording.phrase_pattern(rule["wording"]).search(text)
            if not match:
                continue
            if not local:
                clause = wording.BREAK.split(text[:match.start()])[-1] + match.group()
                expected = subject(rule["wording"]) or subject(rule["context"])
                if (wording.denied(text, *match.span()) or (expected and subject(clause) != expected)
                        or (not expected and rule["context"].casefold() not in text.casefold())):
                    continue
            note["interpretation"] = {k: rule[k] for k in (
                "kind", "statement", "wording", "context", "id", "revision", "discussed")}
            note["meaning_match"] = bool(set(query) & set(wording.WORD.findall(rule["statement"].casefold())))
            break
