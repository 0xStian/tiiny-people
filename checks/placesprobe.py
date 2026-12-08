"""More places on the land (8.4) on the real Tiiny, for a town grown by stand-in minds without running it as a town:
  1. what the decision model chooses on an ordinary summer morning with all nine places known (the five of every
     land, and the ruins, the waterfall, the cave and the lily pond of a land of its own): how often an outing is the
     likeliest kind, and within it, which place
  2. what the chat model writes: a name for each of the four, and what asking once more brings
Only the name "Tiiny People" is sent; what this loads it unloads again.
usage: placesprobe.py [TIMES]   (TIMES: how many finders name each place, 4 if left out)"""
import collections, json, os, shutil, sys, tempfile, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, places, record, runner, scheduler, society, tiiny

n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", busy, flush=True)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
tmp = tempfile.mkdtemp()
rules = host.rules_for({"map": {"shape": "lakeside", "size": 64, "climate": "oak"}, "seed": 41, "bots": 10, "season": "summer"})
rec, base = record.Record.create(os.path.join(tmp, "probe.db"), 41, rules, "Probetown")
town = runner.Town(rec, base, minds.Scripted(41))
day = rules["day"]
while base["tick"] < 5 * day + 9 * 60:
    town.turn()
ids = sorted(base["bots"], key=lambda k: int(k[1:]))
for b in base["bots"].values():
    b.update(task=None, pause=0, hunger=min(b["hunger"], 20.0), energy=max(b["energy"], 75.0), been={})
rec._snapshot(base)
rec.tick = base["tick"]
names = {k: b["name"] for k, b in base["bots"].items()}
place = lambda s, kind: next(m for m in s["marks"].values() if m["kind"] == kind)
kinds = [m["kind"] for m in sorted(base["marks"].values(), key=lambda m: int(m["id"][1:]))]
print("day", base["tick"] // day + 1, engine.clock(base, rules)["season"], "| places on the land:", kinds, flush=True)


def fresh(found=()):
    engine._memo.clear()
    s = json.loads(json.dumps(base))
    for kind in found:
        m = place(s, kind)
        if not m.get("found"):
            engine._find(s, rules, s["bots"][ids[1]], m, [])
            m["found"]["t"] = s["tick"] - 2 * day
        s["bots"][ids[1]]["feel"] = None
    return s


sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
sched.meter = rec.note
T = society.Thoughts(sched, rec, seed=37, sync=True)
T._voiced = lambda *a: {}
start = time.time()
try:
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - start:.0f} s: {sched.status()['models']}", flush=True)
    mind = minds.OnTiiny(sched, seed=5)

    print("\n== 1. What the decision model chooses")
    s = fresh(kinds)
    first, odds_of, picks, took, last = collections.Counter(), [], collections.Counter(), time.time(), ""
    for bid in ids:
        bot = s["bots"][bid]
        groups = minds.kinds(engine.options(s, rules, bid))
        if "place" not in groups:
            continue
        last = minds.kind_text("place", groups["place"], bot)
        odds = mind._ask(minds.situation(s, rules, bid, ""), minds.QUESTION.format(name=names[bid], **botlib.pro(bot)), {g: minds.kind_text(g, groups[g], bot) for g in groups}, "choice", bid)
        first[max(odds, key=odds.get)] += 1
        odds_of.append(odds.get("place", 0.0))
        if len(groups["place"]) > 1:
            w = mind._ask(minds.situation(s, rules, bid, ""), minds.WHICH["place"].format(name=names[bid], **botlib.pro(bot)), {m["id"]: m.get("short") or m["text"] for m in groups["place"]}, "which", bid)
            for k, v in w.items():
                picks[(s["marks"].get(k.partition(":")[2]) or {}).get("kind", k)] += v
    print(f"   an outing was on offer to {len(odds_of)} of 10 and the likeliest kind for {first['place']}; its odds: {min(odds_of or [0]):.2f} to {max(odds_of or [0]):.2f}, "
          f"{sum(odds_of) / max(1, len(odds_of)):.2f} on average; the likeliest kinds: {dict(first)}", flush=True)
    print("   within it (the second question, shares summed over the ten): " + ", ".join(f"{k} {v / max(1, len(odds_of)):.2f}" for k, v in picks.most_common()), flush=True)
    print(f"   {(time.time() - took) / max(1, len(odds_of)):.1f} s each; as the model reads the outings: {last[:600]}", flush=True)

    print("\n== 2. What the chat model writes: names")
    s = fresh()
    for kind in places.KINDS:
        if kind not in kinds:
            continue
        m, tally, shown, took = place(s, kind), collections.Counter(), [], time.time()
        what = engine.place_rule(rules, kind)["a"]
        way = engine.compass(s["center"], m["pos"])
        where = f"to the {way} of the town" if way else "not far from the town"
        for bid in ids[:n]:
            sit = T._sit(s, rules, bid)
            ask = society.PLACE.format(name=names[bid], what=what, where=where)      # (the wording the town uses)
            name = engine.clean_name(society.named(T._chat(sit + ask, 12, sentences=1, purpose="name", bot=bid)))
            tally["asked"] += 1
            hint = society.name_again(name, kind) if name else ""
            line = name or "(none)"
            if hint:
                wrong = society.misnamed(name, kind)
                tally[f"says “{wrong}”" if wrong else "only says what it is"] += 1
                name2 = engine.clean_name(society.named(T._chat(sit + ask + hint, 12, sentences=1, purpose="name", bot=bid), but=name))
                still = not name2 or bool(society.name_again(name2, kind))
                tally["left unnamed" if still else "a name of its own when asked once more"] += 1
                line += f"  →  {name2 or '(none)'}{' (will not do either: left unnamed)' if still else ''}"
            shown.append(line)
        print(f"   [{what}] {dict(tally)}; {(time.time() - took) / max(1, tally['asked']):.1f} s a name: " + " | ".join(shown), flush=True)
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
