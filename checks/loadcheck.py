"""How long inhabitants stand waiting for their next choice, by how many they are: a stand-in town is grown with
stand-in minds (to twenty inhabitants or so, and filled up to the number asked for), then run at four times the
usual speed with its minds on a stand-in Tiiny that answers as slowly as the real one and, like it, one request
after the other (a choice 0.94 s, of which 0.13 s before its turn; a second question 0.72 s; a talk 4.3 s). Measured
over ten minutes of the clock: the world's own pace, how long each stood between finishing one thing and being given
the next, how many chosen talks were refused. No browser, no real device.
What it is good for: comparing two versions of the program under the same load. What it is not: a real town. Its
stand-in town of twenty asks 38 questions a minute at 4x, where a town of twenty on a Tiiny asked 65 (it chooses
shorter things more often: eating, bringing to the store, standing about, a word with a neighbour), and nothing
writes beside its choices. In load, its thirty are a real town's twenty.
usage: loadcheck.py OUT [INHABITANTS…]      (the program under TIINY_PEOPLE_ROOT; default 20 30; MINUTES=10; AUTO=1: the town chooses its own speed; CHOICE=0.94: seconds a choice takes)"""
import collections, json, os, shutil, sys, threading, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
import importlib.util
_spec = importlib.util.spec_from_file_location("fake_for_load", os.environ.get("FAKE") or f"{ROOT}/tests/fake_tiiny.py")      # (FAKE: this version's stand-in with an older version's town, to compare the two)
_fake = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_fake)
FakeTiiny = _fake.FakeTiiny
from town import bots as botlib
from town import engine, host, minds, record, runner, scheduler, server, tiiny

out = sys.argv[1]; sizes = [int(x) for x in sys.argv[2:]] or [20, 30]
MINUTES = float(os.environ.get("MINUTES", "10"))
os.makedirs(out, exist_ok=True)
for n in sizes:
    data = f"{out}/load{n}"
    shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
    rules = host.rules_for({"classic": True, "bots": 12, "weather": "gentle", "wolves": "none"})
    rec, s = record.Record.create(os.path.join(data, "town.db"), 11, rules, "Loadfield")
    town = runner.Town(rec, s, minds.Scripted(11))
    for _ in range(30 * rules["day"] + 9 * 60):             # thirty days with stand-in minds, to a morning
        town.turn()
    rng, grown = engine.Rng(n), sorted(s["bots"], key=lambda k: int(k[1:]))
    while len(s["bots"]) < n:                               # filled up: grown newcomers with a bed in a shelter of their own making
        bid = f"b{s['next']}"; s["next"] += 1
        like = s["bots"][grown[len(s["bots"]) % len(grown)]]
        b = botlib.new_bot(rng, bid, botlib.new_name(rng, set(engine.names(s).values())), list(like["pos"]), s["tick"] - 200 * rules["day"], food=4, others=s["bots"].values(), sex=botlib.SEXES[len(s["bots"]) % 2])
        b["home"] = like["home"]
        s["bots"][bid] = b
    for k in sorted(s["bots"], key=lambda k: -int(k[1:]))[:max(0, len(s["bots"]) - n)]:
        if len(s["bots"]) > n: del s["bots"][k]
    engine._memo.clear()
    rec._snapshot(s)
    start = s["tick"]
    fake = FakeTiiny(running=())
    fake.vary = True
    fake.delay = {"/v1/systemone": float(os.environ.get("CHOICE", "0.94")), "/v1/chat/completions": 4.3, "/v1/embeddings": 0.15}
    fake.one_by_one = 0.13
    dev = tiiny.Device(fake.config(data))
    sched = scheduler.Scheduler(dev, roles=("decision",))
    town = runner.Town(rec, s, minds.OnTiiny(sched, seed=5))
    live = server.Live(town, pace=0.5, sched=sched)
    live.quick = False
    live.auto = bool(os.environ.get("AUTO"))
    th = threading.Thread(target=live.run, daemon=True); th.start()
    t0 = time.time(); ticks0 = None; waits = []
    while time.time() - t0 < MINUTES * 60:
        time.sleep(5)
        if ticks0 is None and not live.paused: ticks0 = (time.time(), s["tick"])
        w = town.minds.waits() if hasattr(town.minds, "waits") else None
        if w and w["n"]: waits.append(w)
    ticks1 = (time.time(), s["tick"])
    live.stop(); th.join(20); sched.close()
    ev = rec.events(start, 10 ** 9, kinds=["done", "choose", "refused"], limit=200000)
    last, gaps = {}, []
    for e in ev:
        if e["k"] == "done": last[e["bot"]] = e["t"]
        elif e["k"] == "choose" and e["bot"] in last:
            g = e["t"] - last.pop(e["bot"])
            if 0 <= g <= 240: gaps.append(g)
    gaps.sort()
    chosen = [e for e in ev if e["k"] == "choose"]; refused = [e for e in ev if e["k"] == "refused"]
    talks = sum(1 for e in chosen if e["intent"].startswith("talk:")); rtalks = sum(1 for e in refused if e["intent"].startswith("talk:"))
    pace = (ticks1[0] - ticks0[0]) / max(1, ticks1[1] - ticks0[1]) if ticks0 else 0
    asked = len(fake.asked("/v1/systemone"))
    print(f"{len(s['bots'])} inhabitants, {MINUTES:.0f} minutes at 4x: the world took {pace:.2f} s a world minute (set 0.50); {len(chosen)} choices carried out ({len(chosen) / max(0.01, (ticks1[1] - ticks0[1]) / 1440):.0f} a world day), "
          f"{asked} questions asked ({60 * asked / (MINUTES * 60):.0f} a minute)", flush=True)
    if gaps:
        print(f"   stood between two tasks: {gaps[len(gaps) // 2]} world minutes at the median, one in four over {gaps[len(gaps) * 3 // 4]}, one in ten over {gaps[int(len(gaps) * 0.9)]} ({len(gaps)} times)", flush=True)
    if waits:
        print(f"   as the town itself counts it at the end: {waits[-1]}" + (f"; the pace it chose between scenes: {getattr(live, 'brisk', 0.5):.2f} s a world minute at the end" if live.auto else ""), flush=True)
    print(f"   chosen talks refused: {rtalks} of {talks + rtalks}" + (f" ({100 * rtalks / (talks + rtalks):.0f}%)" if talks + rtalks else "") + f"; everything else refused: {len(refused) - rtalks} of {len(chosen) + len(refused) - talks - rtalks}", flush=True)
    rec.close(); fake.close()
