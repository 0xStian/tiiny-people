"""Where ill feeling comes from, tried on the real Tiiny with the inhabitants of a recorded world (a copy; nothing runs):
  1. opinions: the ones a town formed, weighed by the decision model from fond to cross;
  2. an evening: each inhabitant looks back and says what it makes of whoever it dealt with most;
  3. grievances: some are given a grudge (in memory), walk up to the other, and say so; then the other comes to make up.
Only the name "Tiiny People" is sent; what this loads it unloads again.
usage: dramaprobe.py WORLD.db [PAIRS]"""
import os
import sys, json, time, collections, sqlite3
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
from town import engine, minds, record, scheduler, society, tiiny, bots as botlib

path, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6
dev = tiiny.Device()
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", busy)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
rec = record.Record(path)
rec.engine_changed()
state, rules = rec.latest(), rec.rules()
rec.tick = state["tick"]
sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
sched.meter = rec.note
t = society.Thoughts(sched, rec, seed=11, sync=True)
names = {k: b["name"] for k, b in state["bots"].items()}
try:
    t0 = time.time()
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - t0:.0f} s: {sched.status()['models']}", flush=True)
    t._look(state, rules, [])
    judged = []
    decide = sched.decide
    def watch(text, ask, **kw):
        out = decide(text, ask, **kw)
        judged.append(out)
        return out
    sched.decide = watch

    print("\n== 1. opinions a town formed, weighed ==")
    old = [(e["bot"], e["kind"].partition(":")[2], e["text"]) for e in rec.events(0, state["tick"], kinds=["note"], limit=400) if str(e.get("kind", "")).startswith("opinion:")]
    hand = [("b1", "b2", "{w} shares its fish with anyone who asks."), ("b1", "b2", "{w} is the best builder the town has."), ("b1", "b2", "{w} gathers berries in the morning."),
            ("b1", "b2", "{w} is quiet and keeps to the water."), ("b1", "b2", "{w} never lifts a hand at the shelter."), ("b1", "b2", "{w} ate while the others went hungry."),
            ("b1", "b2", "{w} talks behind everyone's back."), ("b1", "b2", "{w} is patient, but too slow.")]
    kept = 0
    for me, who, text in old + [(a, b, x.format(w=names[b])) for a, b, x in hand]:
        if who not in names or me not in names:
            continue
        t.opined = society.Phrases(keep=60, worn=1, n=3)
        line = text if text.startswith(names[who]) else f"{names[who]}: {text}"
        opinion = t._opinion([line], names[who])
        if not opinion:
            print(f"   (no opinion: {text})"); continue
        lean = t._lean(names[me], names[who], opinion, me)
        q = judged[-1]["q"]
        kept += 1
        print(f"   lean {lean:+.2f}  (fond {q.get('fond', 0):.2f} plain {q.get('plain', 0):.2f} cross {q.get('cross', 0):.2f}) {'SORE' if lean <= engine.CROSS else '    '} {names[me]} of {opinion}")

    print("\n== 2. an evening ==")
    t.opined = society.Phrases(keep=60, worn=1, n=3)
    now = engine.clock(state, rules)
    today = state["tick"] - now["minute"]
    for i, bid in enumerate(sorted(state["bots"])):
        bot = state["bots"][bid]
        met = collections.Counter({o: 1 for o, at in (bot.get("met") or {}).items() if o in state["bots"]})
        best = max(bot["bonds"], key=lambda o: bot["bonds"][o]["k"], default=None)
        who = [names[(met.most_common(1) or [(best, 0)])[0][0]]]
        t.done.clear()
        doings = minds.lately(rec.events(today, state["tick"], kinds=minds.LATELY, bot=bid, limit=60), state, bid, most=8)
        s0 = time.time()
        t._think_reflect({"kind": "reflect", "tick": state["tick"], "bot": bid, "name": names[bid], "sit": t._sit(state, rules, bid), "doings": doings or "did nothing much", "today": today,
                          "angle": society.ANGLES[i % len(society.ANGLES)].format(name=names[bid]), "who": who, "ids": {names[o]: o for o in state["bots"]}})
        for c in t.done:
            if c.get("kind") == "reflection": print(f"   {names[bid]} ({time.time() - s0:.1f} s): {c['note']}")
            elif "note" in c: print(f"      of {who[0]}: {c['note']}   [lean {c.get('lean')}]")
        if not any("opinion" in str(c.get("kind")) for c in t.done):
            print(f"      (no opinion of {who[0]} kept)")

    print("\n== 3. grievances, said to the other's face ==")
    ids = sorted(state["bots"])
    why = ["it finds that {B} never lifts a hand at the shelter", "it had words with {B}", "{B} voted against the custom it proposed", "it finds that {B} keeps the best berries for itself",
           "it finds that {B} talks behind its back", "{B} had food while a neighbour went hungry", "it quarrelled with {B}", "it finds that {B} leaves all the stone-breaking to others"]
    rng = engine.Rng(3)
    tally = collections.Counter()
    for i in range(n):
        a = ids[rng.next() % len(ids)]
        b = ids[(ids.index(a) + 1 + rng.next() % (len(ids) - 1)) % len(ids)]
        A, B = state["bots"][a], state["bots"][b]
        for x, y in ((A, B), (B, A)):
            x["bonds"].setdefault(y["id"], {"k": 0.3, "l": 0.2})
            x.get("sore", {}).pop(y["id"], None)
        engine._grudge(state, A, B, why[i % len(why)].format(B=B["name"]))
        for first, second, topic in ((a, b, "a grievance"), (b, a, "making up")):
            X, Y = state["bots"][first], state["bots"][second]
            if topic == "making up" and not engine.sore(Y, first):
                break
            t.done.clear(); t.busy.clear(); del judged[:]
            s0 = time.time()
            t._talk(state, rules, {"a": first, "b": second})
            job = t.jobs[0][2]
            cand = next((c for c in job["cands"] if c[1] == topic), None)
            if not cand:
                print(f"   (no “{topic}” among the subjects of {names[first]} and {names[second]})"); t.jobs.clear(); t.busy.clear(); break
            job["topic"], job["told"], job["lines"] = cand[1], cand[2], cand[3]
            t._work_through()
            says = [c for c in t.done if "say" in c]
            bond = next((c for c in t.done if "bond" in c and not c.get("one")), None)
            print(f"\n[{i + 1}] {names[first]} walks up to {names[second]} — {topic}: {job['told'][:150]}  ({time.time() - s0:.1f} s)")
            for c in says:
                print(f"   {names[c['bot']]}: {c['say']}")
            if bond:
                ev = engine.command(state, rules, {k: v for k, v in bond.items() if not k.startswith("_")})[0]
                j = next((x for x in judged if "left" in x), {})
                how = "QUARREL" if ev.get("quarrel") else "HARD WORDS" if ev.get("words") else "MADE UP" if ev.get("made_up") else "HAD OUT" if ev.get("aired") else "as before"
                tally[topic + ": " + how] += 1
                print(f"   So: {bond['why'] or '(nothing)'}   [{bond['by']:+.2f} {how}; apart {j.get('left', {}).get('apart', 0):.2f} closer {j.get('left', {}).get('closer', 0):.2f} quarrel? {j.get('row', {}).get('yes', 0):.2f} warm? {j.get('warm', {}).get('yes', 0):.2f}]")
            else:
                tally[topic + ": no talk"] += 1
    print("\n", dict(tally))
finally:
    gave = sched.close()
    rec.close()
    time.sleep(2)
    after, _ = dev.running()
    print("\nunloaded:", [m.split("/")[-1] for m in gave], "| loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
