"""The questions a world of 8.0 adds (version 8.0), asked of the Tiiny the way a town asks them. Where the founders
settle: each founder of three new worlds is asked, the three places named in both orders; are their answers spread
over the places, and how much does the order sway them? What one of them says at the founding (the chat model). Where
a builder puts what it builds: the "which" question with places, in both orders, after three stand-in days. Loads only
what it asks with, gives it back, leaves the Tiiny as found; only the name "Tiiny People" is sent.
usage: foundingprobe.py [worlds]"""
import collections, os, statistics as st, sys, tempfile, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, runner, scheduler, society, tiiny

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
WORLDS = [(101, "valley"), (102, "lakeside"), (103, "island"), (104, "valley"), (105, "lakeside")][:N]
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
print("loaded before:", before, pending, dev.others_busy(), flush=True)
if dev.others_busy() or pending:
    sys.exit("busy")
sched = scheduler.Scheduler(dev, roles=("decision", "chat"))
mine, tmp = [], tempfile.mkdtemp()
took = []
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
    first_top, votes_all = collections.Counter(), collections.Counter()
    for seed, shape in WORLDS:
        rules = host.rules_for({"map": {"shape": shape, "size": 64}, "seed": seed, "bots": 10})
        state = engine.new_world(seed, rules, "Probetown")
        arr = state["arriving"]
        told = {f"s{i + 1}": q["why"] for i, q in enumerate(arr["sites"])}
        print(f"\n== {shape}, {rules['land']['climates'][state['land']['climate']]['name']}, from {arr['from']}: " + " | ".join(f"{k}: {v}" for k, v in told.items()), flush=True)
        votes = {}
        for bid in sorted(state["bots"], key=lambda k: int(k[1:])):
            bot = state["bots"][bid]
            a = time.time()
            got = sched.decide(minds.situation(state, rules, bid), minds.all_ways(minds.SETTLE.format(name=bot["name"], side=arr["from"]), told), purpose="settle", bot=bid)
            took.append(time.time() - a)
            odds = minds.odds_for(got, list(told))
            q, r = got.get("q0") or {}, got.get("q2") or {}
            for name, ans in sorted(got.items()):         # which place came out on top when it was named first
                if ans:
                    first_top["first named on top"] += max(ans, key=ans.get) == list((minds.all_ways("", told)[name]["criteria"]))[0]
                    first_top["answers"] += 1
            first_top["asked"] += 1
            vote = max(odds, key=odds.get)
            votes[bid] = vote
            tr = ", ".join(f"{k} {v:.1f}" for k, v in sorted(bot["traits"].items()))
            print(f"  {bot['name']:9} q0 {' '.join(f'{q.get(k, 0):.2f}' for k in told)} | q2 {' '.join(f'{r.get(k, 0):.2f}' for k in told)} | mean {' '.join(f'{odds[k]:.2f}' for k in told)} -> {vote}   ({tr})", flush=True)
        c = collections.Counter(votes.values())
        votes_all.update(c)
        win = minds.founding({b: int(v[1:]) - 1 for b, v in votes.items()}, len(arr["sites"]))
        print(f"  votes: {dict(sorted(c.items()))}; settled at s{win + 1}; by nature (stand-ins): {dict(collections.Counter(f's{v + 1}' for v in engine.settle_votes(state, rules).values()))}", flush=True)

        # the founding words
        engine.command(state, rules, {"settle": win, "votes": {b: int(v[1:]) - 1 for b, v in votes.items()}})
        with tempfile.TemporaryDirectory() as d:
            rec, _ = record.Record.create(os.path.join(d, "w.db"), seed, rules, "Probetown")
            T = society.Thoughts(sched, rec, seed=seed, sync=True)
            T._look(state, rules, [])
            speaker = max(sorted(state["bots"].values(), key=lambda b: int(b["id"][1:])), key=lambda b: b["traits"]["sociable"])
            for n in range(2):
                ask = T._sit(state, rules, speaker["id"]) + society.FOUNDING.format(name=speaker["name"], side=arr["from"], why=state["founded"]["why"], **T._pro(speaker["id"]))
                raw = sched.chat(T._system(), ask, 40, purpose="founding", bot=speaker["id"])
                print(f"  founding words ({speaker['name']}): {' '.join(raw.split())!r} -> {society.aloud(society.tidy(raw, 1), speaker['name'])!r}", flush=True)
            T.stop()
            rec.close()

        # where to build: three stand-in days, then the "which" question with places, both orders
        with tempfile.TemporaryDirectory() as d:
            rec, s2 = record.Record.create(os.path.join(d, "w.db"), seed, rules, "Probetown")
            town = runner.Town(rec, s2, minds.Scripted(seed))
            for _ in range(3 * rules["day"]):
                town.turn()
            rec.close()
        asked = 0
        for bid in sorted(s2["bots"], key=lambda k: int(k[1:])):
            if asked >= 3:
                break
            bot = s2["bots"][bid]
            bot.update(task=None, pack={"wood": 8, "stone": 6, "food": 2}, hunger=10.0, energy=90.0)
            groups = minds.kinds(engine.options(s2, rules, bid))
            for g in ("build", "home"):
                members = [m for m in groups.get(g, []) if "@" in m["id"]]
                if len(members) < 2:
                    continue
                ask = minds.WHICH[g].format(name=bot["name"], **botlib.pro(bot)).replace("Which one?", "Which one, and where?").replace("What?", "What, and where?")
                crit = {m["id"]: m.get("short") or m["text"] for m in members}
                a = time.time()
                two = {"q0": {"type": "choice", "instructions": ask, "criteria": crit}, "q1": {"type": "choice", "instructions": ask, "criteria": dict(reversed(list(crit.items())))}}
                got = sched.decide(minds.situation(s2, rules, bid), two, purpose="which", bot=bid)
                took.append(time.time() - a)
                odds = minds.odds_for(got, list(crit))
                print(f"  {bot['name']} ({g}): {ask}", flush=True)
                for m in members:
                    print(f"     {odds[m['id']]:.2f}  in order {got['q0'].get(m['id'], 0):.2f} reversed {got['q1'].get(m['id'], 0):.2f}  {crit[m['id']]}  lean {m.get('lean')}", flush=True)
                asked += 1
    print(f"\nfounders asked: {first_top['asked']}; the place named first came out on top in {first_top['first named on top']} of {first_top['answers']} answers (by chance: a third); votes over the places: {dict(sorted(votes_all.items()))}")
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
