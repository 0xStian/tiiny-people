"""Town life on the real Tiiny, for a prepared town without running it as a town:
  1. the bell for a feast, and for a burial: does the decision model have them go? (as they are; very hungry; worn out)
  2. what the chat model writes when the town stands together for something other than a vote: a farewell at a grave,
     a word at a feast (each of the kinds of feast), a parent showing a newborn, two having it out before everyone
     (as the town decided it would end: made up, or left open)
  3. a talk in which a dream that has come true is told, and one with the news that two are a pair
Only the name "Tiiny People" is sent; what this loads it unloads again.
usage: lifeprobe.py [TIMES] [again]      (again: only what was worded anew after the first probe: the feast for the
                                           hungry, two who have it out, a dream come true told to a neighbour)"""
import sys, time, collections, shutil, os, tempfile, json
sys.path.insert(0, os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))       # (a copy of the program can be run instead of the one being worked on)
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, scheduler, society, tiiny

n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
again = "again" in sys.argv[2:]
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", busy)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
tmp = tempfile.mkdtemp()
rules = host.rules_for({"classic": True, "bots": 10, "season": "autumn"})
rec, base = record.Record.create(os.path.join(tmp, "probe.db"), 21, rules, "Harvest")
day, (cx, cy) = rules["day"], base["center"]
t0 = base["tick"] = 2 * day + 590                              # the third day of autumn (the harvest feast is today), ten to ten
ids = sorted(base["bots"], key=lambda k: int(k[1:]))
def stand(state, kind, **more):
    hid = f"h{state['next']}"; state["next"] += 1
    state["buildings"][hid] = dict({"id": hid, "kind": kind, "pos": engine._site_for(state, rules, kind), "done": True, "progress": 9999.0, "by": ids[0], "since": 0, "name": "", "touched": t0}, **more)
    engine._memo.clear()
    return state["buildings"][hid]
for kind in ("shelter", "store", "field", "workshop", "well", "meeting_place", "shelter", "shelter"):
    b = stand(base, kind)
    if kind == "store":
        b["goods"] = {"food": 90, "wood": 40, "stone": 40}
base["age"] = 1
shelters = [k for k, b in base["buildings"].items() if b["kind"] == "shelter"]
for i, b in enumerate(base["bots"].values()):
    b.update(hunger=15.0, energy=88.0, pack={"food": 3}, home=shelters[i // 3] if i < 9 else None, task=None, pos=[cx + 1 + i % 3, cy + 2 + i // 4])
    for o in base["bots"]:
        if o != b["id"]:
            b["bonds"][o] = {"k": 0.3, "l": 0.2}
rec._snapshot(base)
rec.tick = base["tick"]
sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
sched.meter = rec.note
T = society.Thoughts(sched, rec, seed=23, sync=True)
start = time.time()
names = {k: b["name"] for k, b in base["bots"].items()}

def fresh():
    engine._memo.clear()
    return json.loads(json.dumps(base))

def gather(state, until, who=None):
    """Everyone called goes; returns what happens up to the event `until`."""
    for b in who or sorted(state["bots"]):
        if state["bots"][b]["task"] is None and any(o["id"] == "attend" for o in engine.options(state, rules, b)):
            engine.command(state, rules, {"bot": b, "intent": "attend"})
    out = []
    for _ in range(200):
        out += engine.step(state, rules)
        if any(e["k"] == until for e in out):
            break
    return out

def words(state, events, label):
    T._voiced = lambda *a: {}
    T._look(state, rules, [])                # (who lives there, and who is a she and who a he)
    T.done.clear(); T.jobs.clear(); T.busy.clear()
    took = time.time()
    for e in events:                         # only what the gathering asks for: no plans, no portraits
        if e["k"] in ("feast", "funeral"):
            T._gathered(state, rules, e)
        elif e["k"] == "assembly":
            T._assemble(state, rules, e)
    T._work_through()
    said = [(names.get(c["bot"], c["bot"]), c["say"]) for c in T.done if "say" in c and c.get("to") == "all"]
    print(f"   [{label}] ({time.time() - took:.1f} s) " + (" / ".join(f"{who}: {text}" for who, text in said) or "(nothing was said)"), flush=True)
    return said

try:
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - start:.0f} s: {sched.status()['models']}", flush=True)
    mind = minds.OnTiiny(sched, seed=5)
    def asked(state, label, who, change=lambda b: {}):
        first, odds_of = collections.Counter(), []
        for bid in who:
            keep = json.loads(json.dumps(state["bots"][bid]))
            state["bots"][bid].update(change(state["bots"][bid]))
            engine._memo.clear()
            groups = minds.kinds(engine.options(state, rules, bid))
            if "attend" not in groups:
                state["bots"][bid].clear(); state["bots"][bid].update(keep)
                continue
            text = minds.situation(state, rules, bid, "")
            odds = mind._ask(text, minds.QUESTION.format(name=names[bid], **botlib.pro(state["bots"][bid])), {g: minds.kind_text(g, groups[g], state["bots"][bid]) for g in groups}, "choice", bid)
            top = sorted(odds.items(), key=lambda kv: -kv[1])[:3]
            first[top[0][0]] += 1; odds_of.append(odds.get("attend", 0.0))
            state["bots"][bid].clear(); state["bots"][bid].update(keep)
        print(f"   [{label}] going is the likeliest for {first['attend']} of {len(odds_of)}; its odds: {min(odds_of or [0]):.2f} to {max(odds_of or [0]):.2f}, {sum(odds_of) / max(1, len(odds_of)):.2f} on average; the likeliest otherwise: {dict(first)}", flush=True)
    print("\n== 1. The bell for a feast, and for a burial: who goes?")
    s = fresh()
    s["tick"] = 2 * day + rules["assembly"]["at"] - 1
    rung = [e for e in engine.step(s, rules) if e["k"] == "bell"]
    print("   the bell:", rung)
    asked(s, "the harvest feast", ids)
    asked(s, "the feast, very hungry and nothing to eat", ids, lambda b: {"hunger": 72.0, "pack": {}})
    asked(s, "the feast, worn out", ids, lambda b: {"energy": 11.0})
    told = minds.situation(s, rules, ids[0], "")
    print("   what the model is told, for one of them:\n   " + told[-700:] + "\n")
    groups = minds.kinds(engine.options(s, rules, ids[0]))
    print("   the choice as it is worded: " + minds.kind_text("attend", groups["attend"], s["bots"][ids[0]]) + "\n")
    s = fresh()
    dead = s["bots"].pop(ids[8])
    s["gone"][dead["id"]] = {"id": dead["id"], "name": dead["name"], "born": dead["born"], "died": 2 * day, "why": "old age", "parents": [], "hue": dead["hue"], "sex": dead.get("sex", "")}
    for i, o in enumerate(s["bots"].values()):
        o["bonds"][dead["id"]] = {"k": 0.5 if i < 6 else 0.02, "l": 0.6 if i == 2 else 0.3 if i < 6 else 0.0}
    engine._bury(s, rules, [s["gone"][dead["id"]]], [])
    s["tick"] = 2 * day + rules["funerals"]["at"] - 1
    rung = [e for e in engine.step(s, rules) if e["k"] == "bell"]
    print("   the bell:", rung, "| called:", [names[k] for k in s["assembly"]["invited"]])
    if not again:
        asked(s, "a burial, for those who knew the dead", s["assembly"]["invited"])
        asked(s, "the burial, very hungry and nothing to eat", s["assembly"]["invited"], lambda b: {"hunger": 72.0, "pack": {}})
    told = minds.situation(s, rules, s["assembly"]["invited"][0], "")
    print("   what the model is told, for one of them:\n   " + told[-600:] + "\n")
    # -- 2. the words
    print("== 2. What is said when the town stands together")
    T._look(base, rules, [])
    for i in range(0 if again else n):       # a farewell at a grave: another one has died each time
        s = fresh()
        gone = s["bots"].pop(ids[(3 * i + 8) % len(ids)])
        s["gone"][gone["id"]] = {"id": gone["id"], "name": gone["name"], "born": gone["born"], "died": 2 * day, "why": ("old age", "hunger", "hunger and cold")[i % 3], "parents": [], "hue": gone["hue"], "sex": gone.get("sex", "")}
        for k, o in enumerate(s["bots"].values()):
            o["bonds"][gone["id"]] = {"k": 0.5, "l": 0.7 if k == i else 0.3}
        engine._bury(s, rules, [s["gone"][gone["id"]]], [])
        s["tick"] = 2 * day + rules["funerals"]["at"] - 1
        ev = engine.step(s, rules) + gather(s, "funeral")
        words(s, ev, f"at the grave of {gone['name']} ({s['gone'][gone['id']].get('sex')}), who died of {s['gone'][gone['id']]['why']}")
    feasts = [("the harvest feast", 2 * day), ("the feast of the long night", (rules["season_days"] + 3) * day), ("the thaw feast", 2 * rules["season_days"] * day), ("the feast for the new town", 5 * day)]
    for i in range(0 if again else max(n, len(feasts))):
        name, at = feasts[i % len(feasts)]
        s = fresh()
        if "new" in name:
            s["feast_due"], s["age"] = name, 2
        s["tick"] = at + rules["assembly"]["at"] - 1
        ev = engine.step(s, rules)
        assert s.get("assembly") and s["assembly"].get("name") == name, (name, s.get("assembly"), engine.clock(s, rules))
        ev += gather(s, "feast")
        words(s, ev, name)
    for i in range(0 if again else n):       # a newborn shown, and a custom after it
        s = fresh()
        a, b = ids[(2 * i) % len(ids)], ids[(2 * i + 1) % len(ids)]
        A, B = s["bots"][a], s["bots"][b]
        if A.get("sex") == B.get("sex"):
            B["sex"] = "he" if A.get("sex") == "she" else "she"
        A["pair"], B["pair"] = b, a
        kid = botlib.new_bot(engine.Rng(5 + i), "b40", ("Pip", "Tavi", "Moro")[i % 3], list(A["pos"]), s["tick"] - day, parents=sorted([a, b]), food=2, others=s["bots"].values(), sex=("she", "he")[i % 2])
        kid["home"], kid["byname"] = A["home"], "the Small"
        s["bots"]["b40"] = kid
        names["b40"] = kid["name"]
        s["unshown"] = ["b40"]
        s["tick"] = 3 * day + rules["assembly"]["at"] - 1
        ev = engine.step(s, rules) + gather(s, "assembly")
        opened = next(e for e in ev if e["k"] == "assembly")
        said = words(s, ev, f"{names[opened['shown'][0]['by']]} shows the town {kid['name']} ({kid['sex']})")
        print("      then:", [(c.get("custom"), len(c.get("yes", [])), len(c.get("no", []))) for c in T.done if "custom" in c])
    for i in range(2 * n):                   # two called to have it out: made up, or left open
        s = fresh()
        a, b = ids[(3 * i + 1) % len(ids)], ids[(3 * i + 4) % len(ids)]
        A, B = s["bots"][a], s["bots"][b]
        why = (botlib.fill("{} took the last berries and left {him} none", A, B["name"]), botlib.fill("{} voted against the custom {he} proposed", A, B["name"]),
               botlib.fill("{he} finds that {} never lends a hand", A, B["name"]))[i % 3]
        engine._grudge(s, A, B, why)
        A["sore"][b][1] = s["tick"] - 2 * day
        rules["moots"]["settle"] = 5.0 if i % 2 == 0 else -5.0
        s["tick"] = 3 * day + rules["assembly"]["at"] - 1
        ev = engine.step(s, rules) + gather(s, "assembly")
        opened = next(e for e in ev if e["k"] == "assembly")
        words(s, ev, f"{names[a]} ({A.get('sex')}) is sore at {names[b]} ({B.get('sex')}): {why}. It is to end: {opened['dispute']['ends']}")
    # -- 3. told in a talk
    print("\n== 3. Told in a talk")
    s = fresh()
    T._look(s, rules, [])
    came = [(19, {"thanked": 1}), (13, {"gifts": 12}), (10, {"warmed": {o: 5 for o in ids[3:9]}})]      # three dreams, each come true in the way the world knows it
    for i in range(n):
        a, b, c = ids[(2 * i) % len(ids)], ids[(2 * i + 3) % len(ids)], ids[(2 * i + 5) % len(ids)]
        A = s["bots"][a]
        pa = botlib.pro(A)
        A["dream"], A["tally"], A["came_true"] = botlib.DREAMS[came[i % 3][0]], dict(came[i % 3][1]), s["tick"] - 30
        dream = next(x[2] for x in society.Thoughts._topics(T, s, rules, A, s["bots"][b]) if x[1] == "a dream come true")       # as a talk is really told it
        for kind, text in (("a dream come true", dream),) + (() if again else (("news", f"{names[a]} has news for {names[b]}: {names[c]} and {names[ids[(2 * i + 6) % len(ids)]]} are a pair now."),)):
            T._topics = lambda st, r, x, y, kind=kind, text=text: [(9, kind, text, 3)]
            T.done.clear(); T.busy.clear(); T.jobs.clear(); T.topics.clear()
            T._talk(s, rules, {"a": a, "b": b})
            T._work_through()
            print(f"   [{kind}] {text}\n      " + " / ".join(f"{names[c2['bot']]}: {c2['say']}" for c2 in T.done if "say" in c2))
    u = rec.used()
    print("\n asked:", [(r["purpose"], r["n"], round(r["seconds"], 1), r["written"]) for r in u])
finally:
    print("\nat work on the Tiiny just now:", dev.in_use())
    gave = sched.close()
    rec.close()
    shutil.rmtree(tmp, ignore_errors=True)
    time.sleep(2)
    after, _ = dev.running()
    print("unloaded:", [m.split("/")[-1] for m in gave], "| loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
