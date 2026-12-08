"""A lived-in look on the real Tiiny, for a prepared town without running it as a town:
  1. what the decision model chooses at ten past eleven at night, at home and awake: on a night with a full moon, on
     one with no moon, and on a night of which nothing is said (does the moon send anyone out, or keep anyone up?)
  2. what the chat model calls a pen it has just finished while the town is building a bridge: how often the name
     says "bridge", and what comes of asking once more; the same for a well and a shelter
Only the name "Tiiny People" is sent; what this loads it unloads again.
usage: lookprobe.py [TIMES] [names]   (TIMES: how often each of the ten is asked for a name, 1 if left out;
                                      names: only the second part)"""
import sys, time, collections, shutil, os, tempfile, json
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, scheduler, society, tiiny

n = int(sys.argv[1]) if len(sys.argv) > 1 else 1
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", busy)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
tmp = tempfile.mkdtemp()
rules = host.rules_for({"classic": True, "bots": 10, "season": "summer", "weather": "none", "wolves": "none"})
rec, base = record.Record.create(os.path.join(tmp, "probe.db"), 5, rules, "Hearthmere")
day = rules["day"]
base["age"] = 2
ids = sorted(base["bots"], key=lambda k: int(k[1:]))
t = base["tick"] = 9 * day + 15 * 60
homes = []
for kind in ("shelter", "store", "field", "well", "meeting_place", "shelter", "shelter", "pen"):
    hid = f"h{base['next']}"
    base["next"] += 1
    b = base["buildings"][hid] = {"id": hid, "kind": kind, "pos": list(engine._site_for(base, rules, kind)), "done": True, "progress": 9999.0, "by": ids[len(base["buildings"]) % len(ids)],
                                  "since": t - 3 * day, "name": "", "touched": t - 2 * day}
    engine._memo.clear()
    if kind == "store":
        b["goods"] = {"food": 140, "wood": 40, "stone": 30}
    if kind == "shelter":
        homes.append(hid)
    if kind == "field":
        b.update(planted=t - 1000, grown=600)
site = engine._bridge_site(base, rules)
if site:                                            # the town is building a bridge: its place is marked out, and wood has been brought
    hid = f"h{base['next']}"
    base["next"] += 1
    base["buildings"][hid] = {"id": hid, "kind": "bridge", "pos": list(site["foot"]), "done": False, "progress": 0.0, "by": ids[1], "since": t - 400, "touched": t - 30, "name": "",
                              "need": {"wood": 14, "stone": 6}, "span": site["span"], "to": site["to"], "far": site["far"]}
    engine._memo.clear()
print("the town is building a bridge:", bool(site))
for i, b in enumerate(base["bots"][k] for k in ids):
    b.update(hunger=12.0, energy=62.0, pack={"food": 4}, home=homes[i % len(homes)], born=t - 300 * day)
    for o in ids:
        if o != b["id"]:
            b["bonds"][o] = {"k": 0.3, "l": 0.2}
rec._snapshot(base)
rec.tick = base["tick"]
sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
sched.meter = rec.note
T = society.Thoughts(sched, rec, seed=31, sync=True)
T._voiced = lambda *a: {}
start = time.time()
names = {k: b["name"] for k, b in base["bots"].items()}

def fresh():
    engine._memo.clear()
    return json.loads(json.dumps(base))

def night(moon):
    """Ten past eleven on a night with that moon; everyone at home and awake."""
    s = fresh()
    s["tick"] = next(d for d in range(9, 40) if ((d + s["seed"]) % rules["moon"]["days"]) * 8 // rules["moon"]["days"] == moon) * day + 23 * 60 + 10
    for b in s["bots"].values():
        b.update(pos=list(s["buildings"][b["home"]]["pos"]), task=None)
    engine._memo.clear()
    return s

try:
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - start:.0f} s: {sched.status()['models']}", flush=True)
    mind = minds.OnTiiny(sched, seed=5)

    print("\n== 1. What the decision model chooses at ten past eleven at night, at home and awake")
    for label, moon in () if "names" in sys.argv[2:] else (("a night with a full moon", 4), ("a night with no moon", 0), ("a night of which nothing is said", 2)):
        s = night(moon)
        first, odds_all = collections.Counter(), collections.defaultdict(list)
        took = time.time()
        for bid in ids:
            bot = s["bots"][bid]
            groups = minds.kinds(engine.options(s, rules, bid))
            text = minds.situation(s, rules, bid, "")
            odds = mind._ask(text, minds.QUESTION.format(name=names[bid], **botlib.pro(bot)), {g: minds.kind_text(g, groups[g], bot) for g in groups}, "choice", bid)
            first[max(odds, key=odds.get)] += 1
            for g, p in odds.items():
                odds_all[g].append(p)
        mean = {g: round(sum(v) / len(v), 2) for g, v in sorted(odds_all.items(), key=lambda kv: -sum(kv[1]))}
        said = [line for line in text.split("\n") if "moon" in line.lower() or "It is dark" in line]
        print(f"   [{label}] the likeliest: {dict(first)}; the odds on average: {mean}; {(time.time() - took) / len(ids):.2f} s a choice")
        print(f"      what the model is told of the night: {' '.join(said)[-260:] or '(nothing)'}", flush=True)

    print("\n== 2. A name for what was built, while the town is building a bridge")
    s = fresh()
    for thing, what in (("pen", "the town's first pen"), ("well", "the town's first well"), ("shelter", "a new shelter for the town")):
        tally, shown = collections.Counter(), []
        took = time.time()
        for bid in ids * n:
            sit = T._sit(s, rules, bid)
            ask = society.BUILDING.format(name=names[bid], what=what)
            name = engine.clean_name(society.named(T._chat(sit + ask, 12, sentences=1, purpose="name", bot=bid)))
            tally["asked"] += 1
            hint = society.name_again(name, thing) if name else ""
            line = f"{name or '(none)'}"
            if hint:
                wrong = society.misnamed(name, thing)
                tally[f"says “{wrong}”" if wrong else "only says what it is"] += 1
                name2 = engine.clean_name(society.named(T._chat(sit + ask + hint, 12, sentences=1, purpose="name", bot=bid), but=name))
                still = not name2 or bool(society.name_again(name2, thing))
                tally["left unnamed" if still else "a name of its own when asked once more"] += 1
                line += f"  →  {name2 or '(none)'}{' (will not do either: left unnamed)' if still else ''}"
            elif not name:
                tally["no name"] += 1
            shown.append(line)
        print(f"   [{thing}] {dict(tally)}; {(time.time() - took) / max(1, tally['asked']):.1f} s a name")
        print("      " + "\n      ".join(shown), flush=True)
    print("   what the writer is told, for the last of them:\n   " + (sit + ask)[-700:].replace("\n", "\n   "))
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
