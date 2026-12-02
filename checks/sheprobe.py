"""She and he on the real Tiiny: does the writing model speak of a she as “she” and of a he as “he”, now that it is told
who is which? For the inhabitants of a recorded world (a copy), without running it: talks (many of them about a third),
evening thoughts with what one makes of another, plans, passing thoughts, portraits, life stories. Every text is shown
as the model wrote it; counted is how many speak of someone as she or he at all, how many the town had to put right,
and how many still say “it” of an inhabitant. Only the name "Tiiny People" is sent; what this loads it unloads again.
usage: sheprobe.py WORLD.db [TALKS] [thirds [nohint]]
(thirds: only talks about a third, twenty of them: news of what a neighbour did, and gossip; nohint: without telling the
writer who that third is, as it was before)"""
import sys, re, time, collections, shutil, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, scheduler, society, tiiny

src, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 16
thirds, nohint = "thirds" in sys.argv[3:], "nohint" in sys.argv[3:]
dev = tiiny.Device()
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", busy)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
tmp = tempfile.mkdtemp()
path = os.path.join(tmp, "probe.db")
shutil.copy(src, path)
rec = record.Record(path)
rec.engine_changed(host.RULES)
state, rules = rec.latest(), rec.rules()
became = host.she_and_he(rec, state)
rec.tick = state["tick"]
sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
sched.meter = rec.note
t = society.Thoughts(sched, rec, seed=11, sync=True)
t0 = time.time()
IT = re.compile(r"\b(?:it|its|itself)\b", re.I)
seen = collections.Counter()
raw = []                                           # (kind, as written, as put right)
right = t._right
def watch(text, about="", but=()):
    out = right(text, about, but)
    if text:
        raw.append((watch.kind, text, out))
    return out
t._right = watch
watch.kind = ""
try:
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - t0:.0f} s: {sched.status()['models']}", flush=True)
    bots = state["bots"]
    names = {k: b["name"] for k, b in bots.items()}
    ids = sorted(bots, key=lambda k: int(k[1:]))
    print("who is which:", ", ".join(botlib.called(bots[k]) for k in ids), f"| {len(became)} became one just now")
    t._look(state, rules, [])
    t._voiced = lambda *a: {}
    rng = engine.Rng(9)
    if thirds:                                     # twenty talks about someone who isn't there: is that one a she to them, or a he?
        if nohint:
            t._who_is = lambda text, but=(): ""
        watch.kind = "talk"
        NEWS = ("{c} has finished the well", "{c} has marked out the place for a workshop", "{c} gave food to a hungry neighbour yesterday", "{c} wants to build a bridge to the far shore",
                "{c} slept out in the rain all night")
        wrong = said = 0
        for i in range(20):
            a, b, c = (ids[(i * 3 + k * (1 + i % 4) + k) % len(ids)] for k in (0, 1, 2))
            if len({a, b, c}) < 3:
                a, b, c = ids[i % len(ids)], ids[(i + 1) % len(ids)], ids[(i + 2) % len(ids)]
            A, B, C = names[a], names[b], names[c]
            topic = (f"{A} has news for {B}: " + NEWS[i % len(NEWS)].format(c=C) + ".") if i % 2 == 0 else f"{A} wants to talk about {C}, behind {botlib.pro(bots[c])['his']} back: {C} never lifts a hand at the shelter."
            t._topics = lambda s, r, x, y, topic=topic, i=i: [(9, "news" if i % 2 == 0 else "gossip", topic, 4)]
            t.done.clear(); t.busy.clear(); t.jobs.clear(); t.topics.clear(); t.said.clear(); t.lately.clear(); t.phrases.clear()
            start = len(raw)
            t._talk(state, rules, {"a": a, "b": b})
            t._work_through()
            print(f"\n[{i + 1}] {botlib.called(bots[a])} to {botlib.called(bots[b])}, about {botlib.called(bots[c])}: {topic}")
            for kind, was, now in raw[start:]:
                mark = "   WRONG as written -> " + now if was != now else ""
                has = bool(society.PRONOUN.search(was))
                said += has; wrong += was != now
                print(f"   {'*' if has else ' '} {was}{mark}")
        print(f"\n== talks about a third, {'without' if nohint else 'with'} being told who that one is: {said} lines speak of someone as she or he, {wrong} of them had it wrong as written")
        raise SystemExit
    # -- talks: every other one about a third whom the first is sore at (that is where “she” and “he” are needed)
    watch.kind = "talk"
    for i in range(n):
        a, b = ids[rng.next() % len(ids)], ids[rng.next() % len(ids)]
        if a == b:
            continue
        if i % 2 == 0:
            c = next(k for k in ids if k not in (a, b) and (int(k[1:]) + i) % 3 == 0)
            engine._grudge(state, bots[a], bots[c], f"{names[c]} took the best wood and left the rest lying in the rain")
        else:
            bots[a]["sore"] = {}
        t.done.clear(); t.busy.clear(); t.jobs.clear()
        t._talk(state, rules, {"a": a, "b": b})
        if not t.jobs:
            continue
        job = t.jobs[0][2]
        t._work_through()
        says = [c for c in t.done if "say" in c]
        bond = next((c for c in t.done if "bond" in c), None)
        print(f"\n[talk {i + 1}] {botlib.called(bots[a])} walks up to {botlib.called(bots[b])} — {job['topic']}: {job['told'][:150]}")
        for c in says:
            print(f"   {names[c['bot']]}: {c['say']}")
        if bond and bond.get("why"): print(f"   So: {bond['why']}")
    for k in ids: bots[k]["sore"] = {}
    # -- evening thoughts, each with what it makes of two neighbours
    watch.kind = "evening"
    for i, bid in enumerate(ids):
        who = [names[ids[(i + 1) % len(ids)]], names[ids[(i + 4) % len(ids)]]]
        t.done.clear(); t.jobs.clear()
        t._add("reflect", state["tick"], bot=bid, name=names[bid], sit=t._sit(state, rules, bid), doings="gathered food, cut wood and talked with " + who[0], today=state["tick"] - 600,
               angle=society.ANGLES[i % len(society.ANGLES)].format(name=names[bid]), who=who, ids={names[k]: k for k in ids})
        t._work_through()
        print(f"\n[evening] {botlib.called(bots[bid])}, of {who[0]} ({t.people[who[0]]}) and {who[1]} ({t.people[who[1]]}):")
        for c in t.done:
            if "note" in c: print(f"   {c['kind']}: {c['note']}")
    # -- plans, passing thoughts, portraits, life stories
    watch.kind = "plan"
    for bid in ids:
        t.done.clear(); t.jobs.clear()
        t._add("plan", state["tick"], bot=bid, name=names[bid], sit=t._sit(state, rules, bid), old="", menu=t._menu(state, rules, bid), others=[])
        t._work_through()
        for c in t.done:
            if "goal" in c: print(f"[plan] {names[bid]}: {c['goal']}")
    watch.kind = "passing"
    for i in range(2 * len(ids)):
        bid = ids[i % len(ids)]
        t.done.clear(); t.jobs.clear(); t.mused.pop(bid, None)
        t._muse(state, rules, bid)
        t._work_through()
        for c in t.done:
            if "note" in c: print(f"[passing] {names[bid]}: {c['note']}")
    watch.kind = "portrait"
    for bid in ids:
        bots[bid].pop("bio", None); t.told.discard(bid)
    for _ in range(6):
        t.done.clear(); t.jobs.clear()
        t._look(state, rules, [])
        t._work_through()
        for c in t.done:
            if "bio" in c:
                print(f"[portrait] {botlib.called(bots[c['bot']])}: {c['bio']}")
                bots[c["bot"]]["bio"] = c["bio"]
    watch.kind = "life"
    for bid in ids[:6]:
        t.done.clear(); t.jobs.clear()
        t._add("saga", state["tick"], bot=bid, name=names[bid], facts=t._life_facts(state, rules, bid, names))
        t._work_through()
        for c in t.done:
            if "note" in c: print(f"[life] {botlib.called(bots[bid])}: {c['note']}")
    # -- the counts
    print("\n== as written, by kind: texts | that speak of someone as she or he | put right | still say “it” where an inhabitant is named")
    for kind in ("talk", "evening", "plan", "passing", "portrait", "life"):
        mine = [r for r in raw if r[0] == kind]
        spoke = [r for r in mine if society.PRONOUN.search(r[1])]
        fixed = [r for r in mine if r[1] != r[2]]
        its = [r for r in mine if IT.search(r[1]) and any(re.search(r"\b" + re.escape(nm) + r"\b", r[1]) for nm in names.values())]
        print(f"   {kind:9} {len(mine):3} | {len(spoke):3} | {len(fixed):3} | {len(its):3}")
    print("\n== put right (as written -> as shown):")
    for kind, was, now in raw:
        if was != now: print(f"   [{kind}] {was}\n        -> {now}")
    print("\n== “it” in a text that names an inhabitant (to be read: a thing, or someone?):")
    for kind, was, now in raw:
        if IT.search(was) and any(re.search(r"\b" + re.escape(nm) + r"\b", was) for nm in names.values()): print(f"   [{kind}] {was}")
    u = rec.used()
    print("\n asked:", [(r["purpose"], r["n"], round(r["seconds"], 1), r["written"]) for r in u])
finally:
    use = dev.in_use() if hasattr(dev, "in_use") else {}
    print("\nat work on the Tiiny just now:", use)
    gave = sched.close()
    rec.close()
    shutil.rmtree(tmp, ignore_errors=True)
    time.sleep(2)
    after, _ = dev.running()
    print("unloaded:", [m.split("/")[-1] for m in gave], "| loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
