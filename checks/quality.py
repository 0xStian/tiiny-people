"""What the models wrote in a recorded world, looked at for the usual slips: lines cut off, stage directions, he/she,
someone called by another's name, two lines alike.   usage: quality.py WORLD.db"""
import os
import sys, re, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.dont_write_bytecode = True
from town import record, society
rec = record.Record(sys.argv[1])
state = rec.latest()
names = {k: v["name"] for k, v in state["bots"].items()}; names.update({k: v["name"] for k, v in state["gone"].items()})
ev = rec.events(0, state["tick"], limit=100000)
kinds = collections.Counter(e["k"] for e in ev)
says = [e for e in ev if e["k"] == "say"]
texts = [(e["k"], e.get("bot"), e.get("to"), e.get("text") or e.get("goal") or "") for e in ev if e["k"] in ("say", "plan", "note", "custom", "bio", "chronicle")]
print("events:", dict(kinds))
cut = [(k, names.get(b), t) for k, b, to, t in texts if t and not re.search(r"[.!?…”\"]$", t)]
print(f"\n-- not ending like a sentence: {len(cut)} of {len(texts)}")
for c in cut[:12]: print("   ", c[0], c[1], "|", c[2][-110:])
pron = [(k, names.get(b), t) for k, b, to, t in texts if re.search(r"\b(he|she|him|her|his|hers|himself|herself)\b", t, re.I)]
print(f"\n-- he/she/him/her: {len(pron)} of {len(texts)}  by kind: {dict(collections.Counter(p[0] for p in pron))}")
for c in pron[:8]: print("   ", c[0], c[1], "|", c[2][:150])
stage = [(k, names.get(b), t) for k, b, to, t in texts if k == "say" and (re.search(r"[“\"]", t) or re.search(r"\b(says|smiles|nods|laughs|replies|answers)\b", t))]
print(f"\n-- quotes or stage directions in spoken lines: {len(stage)} of {len(says)}")
for c in stage[:10]: print("   ", c[1], "|", c[2][:150])
wrong = []
for e in says:
    if not e.get("to"): continue
    others = {n for i, n in names.items() if i not in (e["to"],)}
    first = re.match(r"^(?:Good (?:morning|evening|day|night)|Hello|Hi|Hey|Thank you|Thanks)?,? ?([A-Z][a-z]+)[,.!]", e["text"])
    m = re.match(r"^(?:Good (?:morning|evening|day|night|afternoon)|Hello|Hi|Hey|Thank you|Thanks),? ([A-Z][a-z]+)\b", e["text"])
    if m and m.group(1) in others and m.group(1) != names.get(e["to"]):
        wrong.append((names.get(e["bot"]), names.get(e["to"]), e["text"]))
print(f"\n-- greeted by another's name: {len(wrong)} of {len(says)}")
for c in wrong[:10]: print("   ", c[0], "->", c[1], "|", c[2][:120])
selfname = [(names.get(e["bot"]), e["text"]) for e in says if re.search(r"\b" + re.escape(names.get(e["bot"], "~")) + r"\b", e["text"])]
print(f"\n-- speaks of itself by name: {len(selfname)} of {len(says)}")
for c in selfname[:8]: print("   ", c[0], "|", c[1][:150])
seen, alike = [], 0
for e in says:
    if any(society.same(e["text"], o) for o in seen[-40:]): alike += 1
    seen.append(e["text"])
print(f"\n-- a line nearly the same as one of the 40 before it: {alike} of {len(says)}")
print("\n-- names:", sorted(names.values()))
print("-- quirks:", collections.Counter(b.get("quirk") for b in state["bots"].values()).most_common(4))
print("-- likes:", collections.Counter(b.get("likes") for b in state["bots"].values()).most_common(4))
lens = sorted(len(e["text"].split()) for e in says)
print("-- words per spoken line: median", lens[len(lens) // 2], "longest", lens[-1])
print("\n-- customs:", state["customs"])
