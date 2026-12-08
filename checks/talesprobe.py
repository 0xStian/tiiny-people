"""Does the Tiiny take part in what happens (8.2)? A new world grown by stand-in minds; then, one incident at a time,
everyone grown is asked the first question of a choice the way the town asks it (both orders): what share goes to
doing something about it (search for a lost child, drive a bear off, hear a bard, rid the store of mice, run a
race, keep watch at the store), and what to instead. And the town's two questions, asked of ten each with every
answer named first once: which of the peddler's wares to buy, where to lay a star-stone. Loads only the decision
model it asks with, gives it back, leaves the Tiiny as found; only the name "Tiiny People" is sent.
usage: talesprobe.py"""
import collections, copy, os, statistics as st, sys, tempfile, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, runner, scheduler, tales, tiiny

dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
print("loaded before:", before, pending, dev.others_busy(), flush=True)
if dev.others_busy() or pending:
    sys.exit("busy")
rules = host.rules_for({"map": {"shape": "lakeside", "size": 64, "climate": "birch"}, "seed": 41, "bots": 10, "season": "summer"})
d = tempfile.mkdtemp()
rec, s = record.Record.create(os.path.join(d, "w.db"), 41, rules, "Probetown")
town = runner.Town(rec, s, minds.Scripted(41))
D = rules["day"]
while s["tick"] < 6 * D + 7 * 60:
    town.turn()
s["tales"] = {"n": 0, "stir": [], "last": {}, "had": {}, "now": [], "asks": [], "treasures": []}
base = copy.deepcopy(s)


def setup(kind):
    """The world at the moment an incident asks something of everyone: [(state, the incident)]."""
    x = copy.deepcopy(base)
    ev = []
    if kind == "lost":
        kid = x["bots"]["b10"]
        kid.update(born=x["tick"] - 20 * D, parents=["b1", "b2"], home=next(b["id"] for b in x["buildings"].values() if b["kind"] in ("shelter", "house") and b["done"]), hunger=5.0, energy=95.0, task=None)
        x["tick"] = 6 * D + 14 * 60 + 50
        inc = tales.begin(x, rules, "lost", ev)
        while inc["stage"] != "missing":
            engine.step(x, rules)
    elif kind == "race":
        x["feast_due"] = "the summer feast"
        x["tick"] = 6 * D + 7 * 59
        inc = tales.begin(x, rules, "race", ev)
        while inc["stage"] != "called":
            engine.step(x, rules)
    elif kind == "theft":
        x["tick"] = 6 * D + 6 * 60
        inc = tales.begin(x, rules, "theft", ev)
        while inc["stage"] != "suspected":
            engine.step(x, rules)
        while engine.clock(x, rules)["hour"] < 19:
            engine.step(x, rules)
    elif kind == "bard":
        x["tick"] = 6 * D + 12 * 60
        inc = tales.begin(x, rules, "bard", ev)
        inc["at"] = x["tick"] + 1
        while not (inc["stage"] == "come" and x["guests"][inc["bot"]]["here"] and x["tick"] >= 6 * D + 18 * 60):
            engine.step(x, rules)
    elif kind == "bear":
        x["tick"] = 6 * D + 7 * 58
        inc = tales.begin(x, rules, "bear", ev)
        while inc["stage"] != "eating":
            engine.step(x, rules)
    elif kind == "mice":
        x["tick"] = 6 * D + 6 * 58
        inc = tales.begin(x, rules, "mice", ev)
        while inc["stage"] != "on":
            engine.step(x, rules)
    return x, inc


sched = scheduler.Scheduler(dev, roles=("decision",))
mine, took = [], []
rng = engine.Rng(41)
try:
    t0 = time.time()
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind not in ("loading", "busy") or time.time() - t0 > 300: raise
            time.sleep(3)
    mine = [m for m in dev.running()[0] if m not in before]
    summary = {}
    for kind in ("lost", "bear", "bard", "mice", "race", "theft"):
        x, inc = setup(kind)
        shares, tops = [], collections.Counter()
        print(f"\n== {kind}: {engine.clock(x, rules)['hour']}:{engine.clock(x, rules)['minute'] % 60:02d}", flush=True)
        for bot in engine.grown(x, rules):
            bot.update(task=None, pause=0, hunger=min(bot["hunger"], 30.0), energy=max(bot["energy"], 60.0))
            groups = minds.kinds(engine.options(x, rules, bot["id"]))
            if "incident" not in groups:
                continue
            names = sorted(groups)
            ask = minds.QUESTION.format(name=bot["name"], **botlib.pro(bot))
            crit = {g: minds.kind_text(g, groups[g], bot) for g in names}
            a = time.time()
            got = sched.decide(minds.situation(x, rules, bot["id"]), {"q0": {"type": "choice", "instructions": ask, "criteria": crit},
                                                                     "q1": {"type": "choice", "instructions": ask, "criteria": dict(reversed(list(crit.items())))}}, purpose="choice", bot=bot["id"])
            took.append(time.time() - a)
            odds = minds.odds_for(got, names)
            shares.append(odds.get("incident", 0.0))
            top = max(odds, key=odds.get)
            tops[top] += 1
            mine_ = bot["id"] in ((x["bots"].get(inc.get("bot")) or {}).get("parents") or ()) if kind == "lost" else bot["id"] == inc.get("suspect")
            print(f"  {bot['name']:8}{' (parent)' if kind == 'lost' and mine_ else ' (suspect)' if kind == 'theft' and mine_ else ''} it {odds.get('incident', 0):.2f}; top: {top} {odds[top]:.2f}; "
                  + ", ".join(f"{k} {v:.2f}" for k, v in sorted(odds.items(), key=lambda kv: -kv[1])[:4]), flush=True)
        if shares:
            summary[kind] = (round(st.median(shares), 2), max(shares), tops.get("incident", 0), len(shares))
            print(f"  share: median {st.median(shares):.2f}, highest {max(shares):.2f}; on top {tops.get('incident', 0)} of {len(shares)}; tops {dict(tops)}", flush=True)
    # the town's questions
    for q in ("buy", "stone"):
        print(f"\n== {q}", flush=True)
        picks, firsts = collections.Counter(), 0
        for bot in engine.grown(base, rules)[:10]:
            x = copy.deepcopy(base)
            x["tick"] = 6 * D + 10 * 60
            if q == "buy":
                inc = tales.begin(x, rules, "peddler", [])
                inc.update(stage="asked", bot="", name="Tamsin")
                inc["wares"] = [w for w in ("seedlings", "bees", "cat", "tool") if w != "tool" or tales._tool_ware(x, rules)][:3]
                ask = {"id": inc["id"], "q": "buy", "bot": bot["id"], "of": list(inc["wares"]) + ["none"], "t": x["tick"]}
            else:
                inc = {"id": "i9", "kind": "star", "t": x["tick"], "day": 6, "stage": "found", "spot": list(x["center"]), "way": "north", "bot": bot["id"], "found": x["tick"]}
                x["tales"]["now"].append(inc)
                ask = {"id": "i9", "q": "stone", "bot": bot["id"], "of": tales._stone_places(x, rules, x["bots"][bot["id"]]), "t": x["tick"]}
            question, told = tales.question(x, rules, ask)
            got = sched.decide(minds.situation(x, rules, bot["id"]), minds.all_ways(question, told), purpose="tale", bot=bot["id"])
            odds = minds.odds_for(got, list(told))
            pick = max(odds, key=odds.get)
            picks[pick] += 1
            q0 = got.get("q0") or {}
            firsts += max(q0, key=q0.get) == list(told)[0] if q0 else 0
            print(f"  {bot['name']:8} {', '.join(f'{k} {v:.2f}' for k, v in sorted(odds.items(), key=lambda kv: -kv[1]))}", flush=True)
        print(f"  most for: {dict(picks)}; in the first order, the one named first came out on top {firsts} times", flush=True)
    print("\nsummary (median share, highest, on top, asked):", summary)
    print(f"a question took {st.median(took):.2f} s (median)")
finally:
    for m in mine:
        try:
            dev.unload(m)
        except Exception as e:
            print("could not unload", m, e)
    time.sleep(3)
    after = dev.running()[0]
    print("loaded after:", after, "| as found:", sorted(after) == sorted(before))
    rec.close()
