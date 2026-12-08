"""Does the Tiiny ever choose free time? Well-fed, rested inhabitants of a new world grown by stand-in minds, on a summer's
evening (and on the same evening made a day of rest), asked the first question of a choice the way a town asks it:
what share of each answer goes to free time, and what it goes to instead. Loads only the decision model it asks
with, gives it back, leaves the Tiiny as found; only the name "Tiiny People" is sent. usage: leisureprobe.py"""
import collections, os, statistics as st, sys, tempfile, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, lives, minds, record, runner, scheduler, tiiny

dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
print("loaded before:", before, pending, dev.others_busy(), flush=True)
if dev.others_busy() or pending:
    sys.exit("busy")
rules = host.rules_for({"map": {"shape": "lakeside", "size": 64, "climate": "birch"}, "seed": 41, "bots": 10, "season": "summer"})
d = tempfile.mkdtemp()
rec, s = record.Record.create(os.path.join(d, "w.db"), 41, rules, "Probetown")
town = runner.Town(rec, s, minds.Scripted(41))
while s["tick"] < 5 * rules["day"] + 18 * 60 + 40:
    town.turn()
if os.environ.get("LEISURE_WORDS"):            # (another wording for the kind, to try: "{}" takes the choices, {his} …)
    minds.GROUP["leisure"] = os.environ["LEISURE_WORDS"]
    print("worded:", minds.GROUP["leisure"], flush=True)
sched = scheduler.Scheduler(dev, roles=("decision",))
mine, took = [], []
try:
    t0 = time.time()
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind not in ("loading", "busy") or time.time() - t0 > 300: raise
            time.sleep(3)
    mine = [m for m in dev.running()[0] if m not in before]
    for label, rest in (("a summer's evening", False), ("the same evening, made a day of rest", True)):
        if rest:                       # (the town keeps every fifth day as a day of rest: the fifth day, the same hour)
            s.setdefault("laws", {})["restday"] = {"t": 0}
            s["tick"] = 4 * rules["day"] + 18 * 60 + 40
            assert engine.rest_day(s, rules) and engine.clock(s, rules)["season"] == "summer"
        shares, tops = [], collections.Counter()
        print(f"\n== {label}", flush=True)
        for bot in engine.grown(s, rules):
            bot.update(task=None, hunger=15.0, energy=80.0, social=60.0)
            groups = minds.kinds(engine.options(s, rules, bot["id"]))
            if "leisure" not in groups:
                print(f"  {bot['name']}: no free time on offer", flush=True)
                continue
            names = sorted(groups)
            ask = minds.QUESTION.format(name=bot["name"], **botlib.pro(bot))
            a = time.time()
            crit = {g: minds.kind_text(g, groups[g], bot) for g in names}
            got = sched.decide(minds.situation(s, rules, bot["id"]), {"q0": {"type": "choice", "instructions": ask, "criteria": crit},
                                                                       "q1": {"type": "choice", "instructions": ask, "criteria": dict(reversed(list(crit.items())))}}, purpose="choice", bot=bot["id"])
            took.append(time.time() - a)
            odds = minds.odds_for(got, names)          # (asked in the order given and the reverse one: the order sways nothing)
            shares.append(odds.get("leisure", 0.0))
            top = max(odds, key=odds.get)
            tops[top] += 1
            print(f"  {bot['name']:8} free time {odds.get('leisure', 0):.2f}; top: {top} {odds[top]:.2f}; others: " + ", ".join(f"{k} {v:.2f}" for k, v in sorted(odds.items(), key=lambda kv: -kv[1])[:5]), flush=True)
        if shares:
            print(f"  free time's share: median {st.median(shares):.2f}, highest {max(shares):.2f}; came out on top {tops.get('leisure', 0)} times of {len(shares)}; tops {dict(tops)}", flush=True)
    print(f"\na question took {st.median(took):.2f} s (median)")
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
