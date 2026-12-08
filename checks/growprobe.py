"""A town that grows outward, on the real Tiiny, for a prepared town without running it:
  1. with the new choices among the kinds (a house of one's own, a bridge, marking out the wall, working on the wall,
     paving, raising one's house): what does the decision model choose, and which one within a kind?
  2. what the chat model writes with them: plans, what a founder says of a bridge, a house, the wall; names for a
     bridge and a house; talks that carry the news of them
  3. a talk about something made, in three wordings of what the writer is told: who really made it, by the lines?
Only the name "Tiiny People" is sent; what this loads it unloads again.
usage: growprobe.py [TALKS]"""
import sys, time, collections, shutil, os, tempfile, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, scheduler, society, tiiny

n = int(sys.argv[1]) if len(sys.argv) > 1 else 6
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", busy)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
tmp = tempfile.mkdtemp()
rules = host.rules_for({"classic": True, "bots": 10, "season": "summer"})
rec, state = record.Record.create(os.path.join(tmp, "probe.db"), 3, rules, "Outward")
cx, cy = state["center"]
t0 = state["tick"] = rules["day"] * 12 + 600                  # ten in the morning of the thirteenth day
ids = sorted(state["bots"], key=lambda k: int(k[1:]))
names = {k: b["name"] for k, b in state["bots"].items()}
def stand(kind, **more):
    hid = f"h{state['next']}"; state["next"] += 1
    state["buildings"][hid] = dict({"id": hid, "kind": kind, "pos": engine._site_for(state, rules, kind), "done": True, "progress": 9999.0, "by": ids[0], "since": 0, "name": "", "touched": t0}, **more)
    engine._memo.clear()
    return state["buildings"][hid]
for kind in ("shelter", "store", "field", "workshop", "well", "meeting_place", "shelter", "field", "weaver", "kiln"):
    b = stand(kind)
    if kind == "store":
        b["goods"] = {"food": 90, "wood": 70, "stone": 80, "bricks": 40, "reeds": 10, "cloth": 4}
shelters = [k for k, b in state["buildings"].items() if b["kind"] == "shelter"]
for i, b in enumerate(state["bots"].values()):
    b.update(hunger=15.0, energy=85.0, pack={"food": 2, "stone": 2} if i % 2 else {"food": 2, "wood": 3}, home=shelters[i // 3] if i < 6 else None, task=None)
    b["skill"] = {["wood", "stone", "build", "farm", "fish"][i % 5]: 40}
    b["tools"] = {"hammer": ["stone", 50]}
state["age"] = 1
rec._snapshot(state)
rec.tick = state["tick"]
sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
sched.meter = rec.note
T = society.Thoughts(sched, rec, seed=17, sync=True)
start = time.time()
try:
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - start:.0f} s: {sched.status()['models']}", flush=True)
    bots = state["bots"]
    mind = minds.OnTiiny(sched, seed=5)
    engine._memo.clear()
    print("\n== 1. What the decision model chooses, with the new choices among the kinds")
    def asked(label, watch, change=lambda b: {}):
        first, kinds_n, picked, odds_of = collections.Counter(), [], collections.Counter(), collections.defaultdict(list)
        shown = False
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
            for g, want in watch.items():
                if g not in groups:
                    continue
                odds_of[g].append(odds.get(g, 0.0))
                members = groups[g]
                if len(members) > 1:
                    w = mind._ask(text, minds.WHICH[g].format(name=names[bid], **botlib.pro(bots[bid])), {m["id"]: m.get("short") or m["text"] for m in members}, "which", bid)
                    best = max(w, key=w.get); picked[(g, best.split(":")[0] + ":" + best.split(":")[-1] if best.startswith("build") else best.split(":")[0])] += 1
                    line += f" || {g}: " + ", ".join(f"{k} {v:.2f}" for k, v in sorted(w.items(), key=lambda kv: -kv[1])[:4])
                else:
                    line += f" || {g}: only {members[0]['id']}"
            print(line, flush=True)
            if not shown and all(g in groups for g in watch):
                shown = True
                told = "\n   - ".join(minds.kind_text(g, groups[g], bots[bid]) for g in groups)
            bots[bid].clear(); bots[bid].update(keep)
        print(f"   [{label}] the likeliest kind: {dict(first)}; {sum(kinds_n) / len(kinds_n):.1f} kinds on average; mean odds where offered: " +
              ", ".join(f"{g} {sum(v) / len(v):.2f} (offered to {len(v)})" for g, v in odds_of.items()) + (f"; picked within a kind: {dict(picked)}" if picked else ""), flush=True)
        if shown:
            print("   the kinds one of them chooses from:\n   - " + told + "\n", flush=True)
    asked("a village: a house, a bridge", {"home": 1, "build": 1})
    asked("the same, with no bed", {"home": 1, "build": 1}, lambda b: {"home": None})
    # a house of its own, a kiln, bricks at hand: raise it?
    house = stand("house", owners=[ids[0]], level=1, by=ids[0])
    bots[ids[0]]["home"] = house["id"]
    asked("one of them has a house: raise it?", {"home": 1})
    # a town: the wall can be marked out
    state["age"] = 2
    asked("a town: mark out a wall?", {"build": 1})
    plan = engine._plan_wall(state, rules)
    state["wall"] = dict(plan, t=state["tick"] - 500, by=ids[1], closed=False)
    for q in plan["parts"][:4]:
        q.update(done=True, progress=q["work"], need={r: 0 for r in q["need"]})
    plan["parts"][4]["begun"] = True
    state["ways_v"] = 3
    cxs = [(cx + i, cy + 1) for i in range(1, 9)]
    state["trails"] = {f"{x},{y}": 70 for x, y in cxs if state["rows"][y][x] != "~" and not engine.building_at(state, x, y)}
    asked("the wall is marked out, a trail is trodden deep", {"work": 1})
    told = minds.situation(state, rules, ids[2], "", full=True)
    print("   what a writing model is told, for one of them:\n   " + told[:1900] + "\n")
    # -- 2. what the chat model writes
    print("== 2. What the chat model writes")
    T._look(state, rules, [])
    T._voiced = lambda *a: {}
    for bid in ids[:6]:
        T.done.clear(); T.jobs.clear()
        T._add("plan", state["tick"], bot=bid, name=names[bid], sit=T._sit(state, rules, bid), old="", menu=T._menu(state, rules, bid), others=[])
        T._work_through()
        for c in T.done:
            if "goal" in c: print(f"   [plan] {names[bid]}: {c['goal']}")
    site = engine._bridge_site(state, rules)
    said = []
    for label, events in (("a bridge marked out", [{"t": state["tick"], "k": "site", "bot": ids[3], "building": "h900", "kind": "bridge", "pos": site["foot"], "span": len(site["span"]), "to": site["to"]}]),
                          ("a house marked out", [{"t": state["tick"], "k": "site", "bot": ids[4], "building": "h901", "kind": "house", "pos": [cx + 5, cy + 5]}]),
                          ("the wall marked out", [{"t": state["tick"], "k": "wall", "what": "planned", "bot": ids[5], "parts": len(plan["parts"]), "gates": 4, "towers": 4, "box": plan["box"], "pos": plan["parts"][0]["tiles"][0]}]),
                          ("a bridge finished", [{"t": state["tick"], "k": "built", "bot": ids[6], "building": house["id"], "kind": "bridge", "pos": site["foot"], "span": len(site["span"]), "to": site["to"], "far": site["far"]}]),
                          ("a house finished", [{"t": state["tick"], "k": "built", "bot": ids[0], "building": house["id"], "kind": "house", "pos": house["pos"], "owners": [ids[0]]}])):
        T.done.clear(); T.jobs.clear()
        state["tick"] += 1; T.tick = None
        T.notice(state, rules, events)
        for c in T.done:
            if "say" in c: print(f"   [{label}] {names[c['bot']]} says: {c['say']}")
            elif "name" in c: print(f"   [{label}] {names[c['bot']]} calls it: {c['name']}")
    news = [("the bridge", "{A} has news for {B}: the bridge is finished, and {C} laid the last plank: the land beyond the water can be reached now."),
            ("the wall", "{A} has news for {B}: {C} has marked out a wall round the town, with gates and towers."),
            ("a house", "{A} has news for {B}: {C} has finished a house of {his} own."),
            ("a town now", "{A} has news for {B}: the place has grown into a town.")]
    for i in range(n):
        kind, text = news[i % len(news)]
        a, b, c = ids[(2 * i) % len(ids)], ids[(2 * i + 3) % len(ids)], ids[(2 * i + 5) % len(ids)]
        text = text.format(A=names[a], B=names[b], C=names[c], his=botlib.pro(bots[c])["his"])
        T._topics = lambda s, r, x, y, text=text: [(9, "news", text, 3)]
        T.done.clear(); T.busy.clear(); T.jobs.clear(); T.topics.clear()
        T._talk(state, rules, {"a": a, "b": b})
        T._work_through()
        print(f"\n   [news: {kind}] {botlib.called(bots[a])} to {botlib.called(bots[b])}: {text}")
        for c2 in T.done:
            if "say" in c2: print(f"      {names[c2['bot']]}: {c2['say']}")
            elif "bond" in c2 and c2.get("why"): print(f"      So: {c2['why']}")
    # -- 3. something made: who made it, by the lines?
    print("\n== 3. A talk about something made, in three wordings of what the writer is told")
    wordings = [("as it is", "{A} shows {B} a stone axe of {his} own: {A} made it today, with {his} own hands, and is proud of it."),
                ("holds it out", "{A} has made {himself} a stone axe today, with {his} own hands. {A} holds it out for {B} to see and tells {B} how it went."),
                ("B had no part", "Today {A} made a stone axe. It is {A}'s own work, and {A} is the one who speaks of it first; {B} sees it for the first time.")]
    for label, text0 in wordings:
        for i in range(max(3, n // 2)):
            a, b = ids[(3 * i + 1) % len(ids)], ids[(3 * i + 6) % len(ids)]
            text = text0.format(A=names[a], B=names[b], his=botlib.pro(bots[a])["his"], himself=botlib.pro(bots[a])["himself"])
            T._topics = lambda s, r, x, y, text=text: [(9, "something made", text, 3)]
            T.done.clear(); T.busy.clear(); T.jobs.clear(); T.topics.clear()
            T._talk(state, rules, {"a": a, "b": b})
            T._work_through()
            lines = [f"{names[c2['bot']]}: {c2['say']}" for c2 in T.done if "say" in c2]
            print(f"   [{label}] {names[a]} made it, {names[b]} is shown it | " + " / ".join(lines))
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
