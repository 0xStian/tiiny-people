"""The questions lives of their own (version 8.1) adds, asked of the Tiiny the way a town asks them, in two new worlds
grown for some days by stand-in minds (copies, nothing runs): which of the ambitions offered someone sets its heart
on (every one named first once: how much the order sways it, how the choices spread, beside what the stand-ins would
take), what it thinks about that in its own words, what a maker says when its work stands, and how someone spends
free time on a summer's evening (in both orders). Loads only what it asks with, gives it back, leaves the Tiiny as
found; only the name "Tiiny People" is sent. usage: livesprobe.py [days]"""
import collections, os, statistics as st, sys, tempfile, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, lives, minds, record, runner, scheduler, society, tiiny

DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 9
WORLDS = [(43, "valley", "oak"), (41, "lakeside", "birch")]
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
print("loaded before:", before, pending, dev.others_busy(), flush=True)
if dev.others_busy() or pending:
    sys.exit("busy")
grown = []
for seed, shape, climate in WORLDS:            # first the towns, without the Tiiny
    rules = host.rules_for({"map": {"shape": shape, "size": 64, "climate": climate}, "seed": seed, "bots": 10, "season": "summer"})
    d = tempfile.mkdtemp()
    rec, s = record.Record.create(os.path.join(d, "w.db"), seed, rules, "Probetown")
    town = runner.Town(rec, s, minds.Scripted(seed))
    while s["tick"] < DAYS * rules["day"] + 18 * 60:
        town.turn()
    grown.append((rec, s, rules))
    print(f"grown: {shape} {climate}, day {s['tick'] // rules['day'] + 1}, {len(s['bots'])} inhabitants, "
          f"{sum(1 for b in s['buildings'].values() if lives.own_work(rules, b['kind']) and b['done'])} works", flush=True)
sched = scheduler.Scheduler(dev, roles=("decision", "chat"))
mine, took = [], []
try:
    t0 = time.time()
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind not in ("loading", "busy") or time.time() - t0 > 400: raise
            time.sleep(3)
    mine = [m for m in dev.running()[0] if m not in before]
    print("ready after", round(time.time() - t0), "s; loaded now:", dev.running()[0], flush=True)
    first_top, picks, nature = collections.Counter(), collections.Counter(), collections.Counter()
    for rec, s, rules in grown:
        T = society.Thoughts(sched, rec, seed=3, sync=True)
        T._look(s, rules, [])
        print(f"\n== {s['land']['climate']}, day {s['tick'] // rules['day'] + 1}", flush=True)
        for bot in engine.grown(s, rules):          # which of three: everyone grown, as if it were offered tonight
            kinds = lives.offers(s, rules, bot)
            if len(kinds) < 2:
                continue
            told = {k: lives.words(s, rules, k, bot) for k in kinds}
            ask = minds.AMBITION.format(name=bot["name"], town="Probetown", days=f"{s['tick'] // rules['day']} days", **botlib.pro(bot))
            a = time.time()
            got = sched.decide(minds.situation(s, rules, bot["id"]), minds.all_ways(ask, told), purpose="ambition", bot=bot["id"])
            took.append(time.time() - a)
            for name, ans in sorted(got.items()):
                if ans:
                    first_top["first named on top"] += max(ans, key=ans.get) == list(minds.all_ways(ask, told)[name]["criteria"])[0]
                    first_top["answers"] += 1
            odds = minds.odds_for(got, list(told))
            pick = max(odds, key=odds.get)
            picks[pick] += 1
            nature[kinds[0]] += 1
            tr = ", ".join(f"{k[:4]} {v:.1f}" for k, v in sorted(bot["traits"].items()))
            print(f"  {bot['name']:8} " + " | ".join(f"{k} {odds[k]:.2f}" for k in kinds) + f"  -> {pick} (by nature: {kinds[0]})   ({tr})", flush=True)
            amb = {"kind": pick, "text": told[pick]}
            raw = sched.chat(T._system(), T._sit(s, rules, bot["id"]) + society.AMBITION.format(name=bot["name"], text=amb["text"], **T._pro(bot["id"])), 50, purpose="ambition", bot=bot["id"])
            print(f"           words: {' '.join(raw.split())!r} -> {society.whole(society.tidy(raw, 1, spoken=False))!r}", flush=True)
        for b in [b for b in s["buildings"].values() if lives.own_work(rules, b["kind"]) and b["done"]][:3]:      # what a maker says when its work stands
            maker = s["bots"].get((b.get("owners") or [None])[0])
            if maker:
                raw = sched.chat(T._system(), T._sit(s, rules, maker["id"]) + society.FULFILLED.format(name=maker["name"], work=b["name"], **T._pro(maker["id"])), 40, purpose="fulfilled", bot=maker["id"])
                print(f"  {maker['name']} at {b['name']}: {' '.join(raw.split())!r} -> {society.aloud(society.tidy(raw, 1), maker['name'])!r}", flush=True)
        n = 0
        for bot in engine.grown(s, rules):           # free time on a summer's evening
            if n >= 3:
                break
            bot.update(task=None, hunger=15.0, energy=80.0)
            groups = minds.kinds(engine.options(s, rules, bot["id"]))
            members = groups.get("leisure", [])
            if len(members) < 2:
                continue
            n += 1
            ask = minds.WHICH["leisure"].format(name=bot["name"], **botlib.pro(bot))
            crit = {m["id"]: m.get("short") or m["text"] for m in members}
            two = {"q0": {"type": "choice", "instructions": ask, "criteria": crit}, "q1": {"type": "choice", "instructions": ask, "criteria": dict(reversed(list(crit.items())))}}
            a = time.time()
            got = sched.decide(minds.situation(s, rules, bot["id"]), two, purpose="which", bot=bot["id"])
            took.append(time.time() - a)
            odds = minds.odds_for(got, list(crit))
            print(f"  {bot['name']} has free time: " + " | ".join(f"{crit[k][:40]} {odds[k]:.2f}" for k in crit), flush=True)
        T.stop()
    print(f"\nambitions asked: {sum(picks.values())}; the one named first came out on top in {first_top['first named on top']} of {first_top['answers']} answers (by chance about a third);"
          f" the Tiiny's picks {dict(picks)}; the stand-ins' would be {dict(nature)}")
    print(f"a question took {st.median(took):.2f} s (median), {max(took):.2f} s at the most")
finally:
    for m in mine:
        try:
            dev.unload(m)
        except Exception as e:
            print("could not unload", m, e)
    time.sleep(3)
    after = dev.running()[0]
    print("loaded after:", after, "| as found:", sorted(after) == sorted(before))
    for rec, _, _ in grown:
        rec.close()
