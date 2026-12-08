"""Things to make on the real Tiiny, for a prepared town (workshop, weaver, kiln and smithy stand, the store holds
materials, everyone has done some work), without running it:
  1. with two more kinds of thing to do ("fetch material", "make something"): what does the decision model choose?
     as they are in the morning; very hungry; freezing without a cloak in winter; and which thing it makes
  2. what the chat model writes with them: plans, and talks about something made, a broken tool, a gift, a trade
Only the name "Tiiny People" is sent; what this loads it unloads again.
usage: makeprobe.py [TALKS]"""
import sys, time, collections, shutil, os, tempfile, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, scheduler, society, tiiny

n = int(sys.argv[1]) if len(sys.argv) > 1 else 8
dev = tiiny.Device()
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", busy)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
tmp = tempfile.mkdtemp()
rules = host.rules_for({"classic": True, "bots": 10, "season": "autumn"})
rec, state = record.Record.create(os.path.join(tmp, "probe.db"), 21, rules, "Workshops")
cx, cy = state["center"]
at = {"store": (4, 0), "workshop": (-4, 1), "weaver": (0, 4), "kiln": (3, -4), "smithy": (-3, -4), "well": (6, 3), "shelter": (-6, -2), "meeting_place": (0, -5)}
for i, (kind, (dx, dy)) in enumerate(at.items()):
    hid = f"h9{i}"
    state["buildings"][hid] = {"id": hid, "kind": kind, "pos": [cx + dx, cy + dy], "done": True, "progress": 9999.0, "by": "b1", "since": 0, "name": "", "touched": state["tick"]}
    if kind == "store":
        state["buildings"][hid]["goods"] = {"food": 80, "wood": 60, "stone": 60, "reeds": 40, "clay": 12, "ore": 24, "cloth": 8, "iron": 4}
work = ["wood", "stone", "build", "farm", "fish"]
for i, b in enumerate(state["bots"].values()):
    b.update(hunger=15.0, energy=85.0, pack={"food": 3}, home="h96" if i < 3 else None, task=None)
    b["skill"] = {work[i % 5]: 70 if i < 5 else 20}
state["tick"] = rules["day"] * 2 + 600                       # ten in the morning of the third day
state["age"] = 1                                             # a village by what stands there
rec._snapshot(state)
rec.tick = state["tick"]
sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
sched.meter = rec.note
t = society.Thoughts(sched, rec, seed=17, sync=True)
t0 = time.time()
try:
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - t0:.0f} s: {sched.status()['models']}", flush=True)
    bots = state["bots"]
    ids = sorted(bots, key=lambda k: int(k[1:]))
    names = {k: b["name"] for k, b in bots.items()}
    mind = minds.OnTiiny(sched, seed=5)
    engine._memo.clear()
    print("\n== 1. What the decision model chooses, with material to fetch and things to make among the kinds")
    def asked(label, change, which=False):
        first, kinds_n, picks = collections.Counter(), [], collections.Counter()
        for bid in ids:
            keep = json.loads(json.dumps(bots[bid]))
            bots[bid].update(change(bots[bid]))
            engine._memo.clear()
            groups = minds.kinds(engine.options(state, rules, bid))
            text = minds.situation(state, rules, bid, "")
            odds = mind._ask(text, minds.QUESTION.format(name=names[bid], **botlib.pro(bots[bid])), {g: minds.kind_text(g, groups[g], bots[bid]) for g in groups}, "choice", bid)
            top = sorted(odds.items(), key=lambda kv: -kv[1])[:4]
            first[top[0][0]] += 1; kinds_n.append(len(groups))
            line = f"   [{label}] {botlib.called(bots[bid]):15} {len(groups):2} kinds | " + ", ".join(f"{k} {v:.2f}" for k, v in top)
            if which and "make" in groups and len(groups["make"]) > 1:
                w = mind._ask(text, minds.WHICH["make"].format(name=names[bid], **botlib.pro(bots[bid])), {m["id"]: m.get("short") or m["text"] for m in groups["make"]}, "which", bid)
                best = max(w, key=w.get); picks[best.split(":")[1]] += 1
                line += " || which: " + ", ".join(f"{k[5:]} {v:.2f}" for k, v in sorted(w.items(), key=lambda kv: -kv[1]))
            elif "make" in groups:
                line += " || could make: " + ", ".join(m["id"][5:] for m in groups["make"])
            print(line, flush=True)
            bots[bid].clear(); bots[bid].update(keep)
        print(f"   [{label}] the likeliest kind: {dict(first)}; {sum(kinds_n) / len(kinds_n):.1f} kinds to choose from on average" + (f"; would make first: {dict(picks)}" if picks else "") + "\n", flush=True)
    asked("a morning in autumn", lambda b: {}, which=True)
    asked("very hungry, nothing to eat", lambda b: {"hunger": 72.0, "pack": {}})
    cold = lambda b: {"feel": ["freezing", state["tick"] + 500, ""], "home": None, "chilled": state["tick"] - 30}
    asked("freezing, no roof, no cloak", cold, which=True)
    told = minds.situation(state, rules, ids[0], "")
    print("   what the model is told, for one of them:\n   " + told[:1400] + "\n")
    groups = minds.kinds(engine.options(state, rules, ids[0]))
    print("   the kinds it chooses from:\n   - " + "\n   - ".join(minds.kind_text(g, groups[g], bots[ids[0]]) for g in groups) + "\n")
    # -- 2. what the chat model writes
    print("== 2. What the chat model writes")
    t._look(state, rules, [])
    t._voiced = lambda *a: {}
    for bid in ids[:6]:
        t.done.clear(); t.jobs.clear()
        t._add("plan", state["tick"], bot=bid, name=names[bid], sit=t._sit(state, rules, bid), old="", menu=t._menu(state, rules, bid), others=[])
        t._work_through()
        for c in t.done:
            if "goal" in c: print(f"   [plan] {names[bid]}: {c['goal']}")
    a, b = ids[0], ids[1]
    A, B = names[a], names[b]
    pa, pb = botlib.pro(bots[a]), botlib.pro(bots[b])
    subjects = [("something made", f"{A} shows {B} a stone axe of {pa['his']} own: {A} made it today, with {pa['his']} own hands, and is proud of it."),
                ("a broken tool", f"{A}'s stone pick broke today. {pa['He']} tells {B} about it."),
                ("thanks", f"{A} is touched: {B} made {pa['him']} a scarf. {pa['He']} thanks {B}."),
                ("a trade", f"{B} is the town's weaver. {A} asks {pb['him']} how the work goes.")]
    for i in range(n):
        kind, text = subjects[i % len(subjects)]
        a, b = ids[(2 * i) % len(ids)], ids[(2 * i + 3) % len(ids)]
        text = text.replace(A, "§A").replace(B, "§B").replace("§A", names[a]).replace("§B", names[b])
        t._topics = lambda s, r, x, y, kind=kind, text=text: [(9, kind, text, 4)]
        t.done.clear(); t.busy.clear(); t.jobs.clear(); t.topics.clear()
        t._talk(state, rules, {"a": a, "b": b})
        t._work_through()
        print(f"\n   [{kind}] {botlib.called(bots[a])} to {botlib.called(bots[b])}: {text}")
        for c in t.done:
            if "say" in c: print(f"      {names[c['bot']]}: {c['say']}")
            elif "bond" in c and c.get("why"): print(f"      So: {c['why']}")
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
