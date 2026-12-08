"""After the city (version 7.1), asked of the real Tiiny without running a town: the new questions and sentences,
put to the models with the inhabitants of one recorded town (a copy of it: the file is only read).
  1. What each of two who stand for an office says to the town (the chat model): one sentence, beginning with "I".
  2. Whom each of the others is for (the decision model's "which of these"): does it follow what the two have done,
     and how the voter stands to each?
  3. Which great work a proposer takes (the decision model, of those a city could build), its words for each (the
     chat model), and how the town votes on each, told what it would change.
  4. One whole assembly at which an office is filled, and one at which a great work is decided on, from the first
     word to the count.
Only the name "Tiiny People" is sent; the town's own models are loaded and given back; the Tiiny is left as found.
usage: worksprobe.py WORLD.db OUT.txt"""
import collections, json, os, shutil, sys, tempfile, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, scheduler, society, tiiny

src, out = sys.argv[1], sys.argv[2]
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", dev.others_busy(), flush=True)
if dev.others_busy() or pending:
    sys.exit("the Tiiny is in use: not now")
tmp = tempfile.mkdtemp()
mine = set()
log = open(out, "w")
def say(*a):
    print(*a, flush=True); print(*a, file=log, flush=True)

def patiently(fn, most=420):
    """Do it; when the Tiiny is at work for someone else or still loading, wait and try again, as a town does."""
    t0, told = time.time(), False
    while True:
        try:
            return fn()
        except tiiny.Unavailable as e:
            if e.kind not in ("busy", "loading") or time.time() - t0 > most:
                raise
            if e.kind == "busy" and not told:
                print(f"     (waiting: {e})", flush=True); told = True
            time.sleep(4)

def free_again(most=420):
    t0 = time.time()
    while (dev.others_busy() or dev.in_use()) and time.time() - t0 < most:
        time.sleep(5)
    return not dev.others_busy()

sched = rec = None
try:
    path = os.path.join(tmp, "town.db")
    shutil.copy(src, path)
    rec = record.Record(path)
    rec.engine_changed(host.RULES); rec.completed(host.RULES)
    rules = rec.rules()
    day = rules["day"]
    last = rec.last_tick()
    at = (last // day) * day + 600                                           # ten in the morning of the latest day this town has had
    if at > last: at -= day
    state = rec.state_at(at)
    host.new_land(rec, state)
    rec.tick = state["tick"]
    rules["since"] = dict(rules.get("since") or {}, watcher=0, laws=0, works=0, offices=0, greater=0)       # (what 7.1 adds is known at that moment too: this is about the questions, not the town's past)
    W = rules["watcher"]
    sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
    sched.meter = rec.note
    T = society.Thoughts(sched, rec, seed=11, sync=True)
    T._voiced = lambda *a, **k: {}
    asked = []                                   # every request: (role, purpose, seconds)
    decide, chat = sched.decide, sched.chat
    def timed_decide(state_, questions, timeout=60, purpose="choice", bot=""):
        t0 = time.time(); r = patiently(lambda: decide(state_, questions, timeout, purpose=purpose, bot=bot)); asked.append(("decision", purpose, time.time() - t0)); return r
    def timed_chat(system, user, max_tokens=60, thinking=False, purpose="", bot="", **kw):
        t0 = time.time(); r = patiently(lambda: chat(system, user, max_tokens, thinking, purpose=purpose, bot=bot, **kw)); asked.append(("chat", purpose, time.time() - t0)); return r
    sched.decide, sched.chat = timed_decide, timed_chat
    t0 = time.time()
    patiently(sched.ready)
    mine.update(m for m in dev.running()[0] if m not in before)
    say(f"the town: {state['name']}, day {state['tick'] // day + 1}, {len(state['bots'])} inhabitants, {engine.age_name(state, rules)}; models ready after {time.time() - t0:.0f} s: "
        f"{ {r: sched.model(r).split('/')[-1] for r in ('decision', 'chat')} }")
    T._look(state, rules, [])
    grown = [b for b in engine.grown(state, rules) if not (b["task"] and b["task"]["kind"] == "rest")]
    names = {b["id"]: b["name"] for b in state["bots"].values()}
    for b in state["bots"].values():             # everyone has a moment to choose in: awake, fed, with nothing to do
        b.update(task=None, hunger=min(b["hunger"], 30.0), energy=max(b["energy"], 70.0))
        b.pop("pause", None)

    CAT, OFF = rules["laws"]["kinds"], rules["offices"]["kinds"]
    names = {b["id"]: b["name"] for b in state["bots"].values()}
    state["age"] = max(state.get("age", 0), 3)
    state.pop("works", None); state.pop("offices", None)
    engine._memo.clear()

    def gathered(st):
        """The evening's bell has rung and everyone has come (the world's own steps: no model is asked). Returns the
        event with which the assembly opened, or None when that evening held something else."""
        st["tick"] = (st["tick"] // day) * day + rules["assembly"]["at"] - 1
        st.pop("assembly", None); st["guests"] = {}
        for o in st["bots"].values():
            o.update(task=None, hunger=10.0, energy=90.0)
            o.pop("sore", None); o.pop("pause", None)
        engine._memo.clear()
        events = engine.step(st, rules)
        for bid in sorted(st["bots"]):
            engine.command(st, rules, {"bot": bid, "intent": "attend"})
        for _ in range(170):
            events += engine.step(st, rules)
            if any(e["k"] == "assembly" for e in events):
                break
        e = next((e for e in events if e["k"] == "assembly"), None)
        return e if e and not (st.get("assembly") or {}).get("kind") and not e.get("dispute") and not e.get("stranger") else None

    def plain_evening(prepare):
        """A copy of the town on the first evening from now that holds a plain assembly, prepared by `prepare(state)`."""
        for more in range(8):
            st = json.loads(json.dumps(state))
            st["tick"] += more * day
            prepare(st)
            e = gathered(st)
            if e:
                return st, e
        return None, None

    def held(st, e):
        """That assembly, put into words and counted by the models: what was said, and the command that came of it."""
        T.done.clear(); T.jobs.clear()
        T._look(st, rules, [])
        T.jobs.clear()
        T._assemble(st, rules, e)
        T._work_through()
        return list(T.done)

    # 1. the speeches
    say("\n=== 1. What the two who stand for an office say to the town (the chat model: one sentence, beginning with “I”)")
    spoke = 0
    for key, kind in OFF.items():
        two = engine.candidates(state, rules, key)
        if len(two) < 2:
            say(f"  {key}: no two to stand for it"); continue
        a, b = (state["bots"][x] for x in two)
        say(f"  {kind['name']}: {a['name']} ({minds.stands_for(state, rules, key, a['id'])}) and {b['name']} ({minds.stands_for(state, rules, key, b['id'])})")
        for c, o in ((a, b), (b, a)):
            text = society.aloud(T._chat(T._sit(state, rules, c["id"]) + society.SPEECH.format(office=kind["name"], task=kind["task"], name=c["name"], other=o["name"], record=minds.stands_for(state, rules, key, c["id"]), **T._pro(c["id"])), 40, sentences=1, purpose="stand", bot=c["id"]), c["name"])
            spoke += bool(text) and text.startswith("I")
            say(f"     {c['name']:9} | {text}")
    say(f"  {spoke} of {2 * len(OFF)} began with “I”")

    # 2. the voices
    say("\n=== 2. Whom each of the others is for (the decision model, asked which of the two, both ways round in one request): the share for the first of the two")
    for key, kind in OFF.items():
        two = engine.candidates(state, rules, key)
        if len(two) < 2:
            continue
        a, b = two
        odds = []
        for v in grown:
            if v["id"] in two:
                continue
            crit = {c: f"{names[c]}, who is {engine.knows(v, c)} to {v['name']}: {minds.stands_for(state, rules, key, c)}" for c in (a, b)}
            got = sched.decide(minds.situation(state, rules, v["id"]), minds.both_ways(minds.ELECT.format(office=kind["name"], task=kind["task"], name=v["name"]), crit), purpose="elect", bot=v["id"])
            first = lambda o: (o or {}).get(a, 0.5) / max(1e-9, (o or {}).get(a, 0.5) + (o or {}).get(b, 0.5))
            like = v["bonds"].get(a, {}).get("l", 0) - v["bonds"].get(b, {}).get("l", 0)
            odds.append((minds.share_for(got, a, b), like, first(got.get("q")), first(got.get("r"))))
        n = len(odds)
        mx, my = sum(o[0] for o in odds) / n, sum(o[1] for o in odds) / n
        sx, sy = sum((o[0] - mx) ** 2 for o in odds) ** 0.5, sum((o[1] - my) ** 2 for o in odds) ** 0.5
        goes = sum((o[0] - mx) * (o[1] - my) for o in odds) / (sx * sy) if sx and sy else 0.0
        say(f"  {kind['name']:20} {names[a]:9} over {names[b]:9}: {mx:.2f} on average (from {min(o[0] for o in odds):.2f} to {max(o[0] for o in odds):.2f}); named first {sum(o[2] for o in odds) / n:.2f}, named second {sum(o[3] for o in odds) / n:.2f}; "
            f"for {names[a]}: {sum(1 for o in odds if o[0] > 0.5)} of {n}; goes with whom they like better: {goes:+.2f}")

    # 3. a great work
    works = [k for k in CAT if CAT[k].get("work") and (k != "bathhouse" or engine.found_places(state, "spring"))]
    say(f"\n=== 3. A great work (those this city could build: {works})")
    say("  which one a proposer takes (the decision model's odds, and what is drawn):")
    rng, picked = engine.Rng(7), collections.Counter()
    for b in grown[:10]:
        crit = {k: CAT[k]["gist"] for k in works}
        odds = sched.decide(minds.situation(state, rules, b["id"]), {"q": {"type": "choice", "instructions": minds.WHICH_CUSTOM.format(name=b["name"], **botlib.pro(b)), "criteria": crit}}, purpose="propose", bot=b["id"])["q"] or {}
        drawn = minds.draw({k: v for k, v in odds.items() if k in crit}, minds.boldness(b), rng)
        picked[drawn] += 1
        say(f"     {b['name']:9} " + ", ".join(f"{k} {v:.2f}" for k, v in sorted(odds.items(), key=lambda kv: -kv[1])) + f"  -> {drawn}")
    say(f"  drawn: {dict(picked.most_common())}")
    say("  the proposer's words (kept when they begin with “We”, are a whole sentence and say it; else the plain words stand):")
    kept = total = 0
    for i, k in enumerate(works):
        for b in (grown[i % len(grown)], grown[(i + 5) % len(grown)]):
            pick = {"gist": CAT[k]["gist"], "text": CAT[k]["text"]}
            text = T._chat(T._sit(state, rules, b["id"]) + society.CUSTOM_OF.format(name=b["name"], gist=pick["gist"], **T._pro(b["id"])), 40, sentences=1, purpose="custom", bot=b["id"])
            ok = society.own_words(text, pick) != pick["text"] or text == pick["text"]
            total += 1; kept += ok
            say(f"     {k:10} {b['name']:9} {'kept ' if ok else 'PLAIN'} | {text}")
    say(f"  {kept} of {total} kept in the proposer's own words")
    say("  the votes (yes-odds of the decision model, told what the work would change):")
    proposer, voters = grown[0], grown[1:13]
    for k in works:
        o = {"text": CAT[k]["text"], "does": CAT[k]["does"]}
        odds = [sched.decide(minds.situation(state, rules, v["id"]), {"q": {"type": "noul", "instructions": minds.vote_words(o, proposer["name"], engine.knows(v, proposer["id"]), v["name"], o["text"])}}, purpose="vote", bot=v["id"])["q"].get("yes", 0.5) for v in voters]
        lean = [engine.leaning(state, rules, v, k) for v in voters]
        say(f"     {k:10} yes on average {sum(odds) / len(odds):.2f} (from {min(odds):.2f} to {max(odds):.2f}); over a half: {sum(1 for p in odds if p > 0.5)} of {len(odds)} (the stand-in minds would give {sum(lean) / len(lean):.2f})")

    # 4. two whole evenings
    say("\n=== 4a. An assembly at which an office is filled, from the first word to the count")
    st, e = plain_evening(lambda st: None)
    if not e:
        say("  (no plain assembly in eight evenings)")
    else:
        say(f"  {minds.when(st, rules)} {len(e['there'])} have come; the office that is due: {engine.election_due(st, rules)!r}; the two: {[st['bots'][x]['name'] for x in engine.candidates(st, rules, engine.election_due(st, rules))]}")
        n0 = len(asked)
        for c in held(st, e):
            if "say" in c:
                say(f"     {st['bots'][c['bot']]['name']}: {c['say']}")
            elif "elect" in c:
                got = engine.command(st, rules, {k: v for k, v in c.items() if not k.startswith("_")})
                for ev in got:
                    say(f"  the count: {st['bots'][ev['bot']]['name']} is the town's {ev['name']}, {ev['yes']} to {ev['no']} over {st['bots'][ev['other']]['name']}")
        say(f"  asked of the Tiiny for it: {dict(collections.Counter(p for r, p, s in asked[n0:]))}; seconds: {sorted(round(s, 2) for r, p, s in asked[n0:])}")
    say("\n=== 4b. An assembly at which a city decides on a great work")
    def offices_filled(st):
        ids = sorted(st["bots"], key=lambda k: int(k[1:]))
        st["offices"] = {key: {"bot": ids[i], "t": st["tick"], "until": st["tick"] + 30 * day} for i, key in enumerate(OFF)}
    st, e = plain_evening(offices_filled)
    if not e:
        say("  (no plain assembly in eight evenings)")
    else:
        say(f"  {minds.when(st, rules)} {len(e['there'])} have come; on offer: {[(o['id'], o.get('first')) for o in engine.offers(st, rules, e['there'][0])]}")
        n0 = len(asked)
        for c in held(st, e):
            if "say" in c:
                say(f"     {st['bots'][c['bot']]['name']}: {c['say']}")
            elif "custom" in c:
                say(f"  the count: {len(c['yes'])} for, {len(c['no'])} against | {c.get('law')} | proposed by {st['bots'][c['bot']]['name']}")
                for ev in engine.command(st, rules, {k: v for k, v in c.items() if not k.startswith("_")}):
                    say(f"  the world: kept {ev.get('kept')} | {ev.get('text')} | wanted now: {engine.wanted_work(st, rules)!r}")
        say(f"  asked of the Tiiny for it: {dict(collections.Counter(p for r, p, s in asked[n0:]))}; seconds: {sorted(round(s, 2) for r, p, s in asked[n0:])}")

    by = collections.defaultdict(list)
    for role, purpose, secs in asked:
        by[(role, purpose)].append(secs)
    say("\n=== how long the Tiiny took (seconds a request: median, the slowest; how many)")
    for (role, purpose), secs in sorted(by.items()):
        secs.sort()
        say(f"  {role:8} {purpose:8} {secs[len(secs) // 2]:.2f}  {secs[-1]:.2f}  ({len(secs)})")
except tiiny.Unavailable as e:
    say(f"\ncould not be asked: {e}")
finally:
    gave = sched.close() if sched else []
    if rec: rec.close()
    time.sleep(3)
    left = [m for m in dev.running()[0] if m in mine]
    if left:                                     # (something of the Tiiny's own was working with it at that moment: when that is over, it goes too)
        free_again()
        for m in left:
            if m not in dev.in_use():
                dev.unload(m); gave.append(m)
        time.sleep(3)
    after, _ = dev.running()
    say(f"\n(unloaded: {[m.split('/')[-1] for m in gave]})")
    say("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
    log.close()
    shutil.rmtree(tmp, ignore_errors=True)
