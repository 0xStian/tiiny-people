"""Hard times and generations (version 7.2), asked of the real Tiiny without running a town: the new questions and
sentences, put to the models with the inhabitants of one recorded town (a copy of it: the file is only read).
  1. Someone with a fever chooses (the decision model): does it lie down? And whoever stands near one who lies ill:
     does it go and sit with that one? (Odds of each kind of thing to do.)
  2. A house is on fire: does whoever is near run for water?
  3. Asked to share a roof: the yes-odds of the one who is asked, close and less close.
  4. Coming of age: which trade the decision model gives a young one, and whether it follows what it has practised.
  5. The vows at a wedding (the chat model): one sentence each, beginning with "I", the second hearing the first.
  6. What the omens and a fever do to the plans of the day (the chat model): a plan written with an omen told.
Only the name "Tiiny People" is sent; the town's own models are loaded and given back; the Tiiny is left as found.
usage: hardprobe.py WORLD.db OUT.txt"""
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
    rules["since"] = dict(rules.get("since") or {}, watcher=0, laws=0, works=0, offices=0, greater=0, hard=0, ills=0, calamities=0, kin=0)       # (what 7.2 adds is known at that moment too)
    state["hard"] = "some"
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

    names = {b["id"]: b["name"] for b in state["bots"].values()}
    rng = engine.Rng(7)
    def fresh():
        st = json.loads(json.dumps(state))
        engine._memo.clear()
        return st
    def kinds_odds(st, bid):
        """The decision model's odds for each kind of thing to do, as a town asks it."""
        groups = minds.kinds(engine.options(st, rules, bid))
        bot = st["bots"][bid]
        odds = sched.decide(minds.situation(st, rules, bid), {"q": {"type": "choice", "instructions": minds.QUESTION.format(name=bot["name"], **botlib.pro(bot)),
                                                                     "criteria": {g: minds.kind_text(g, groups[g], bot) for g in groups}}}, purpose="choice", bot=bid)["q"] or {}
        return {k: round(v, 2) for k, v in sorted(odds.items(), key=lambda kv: -kv[1])}

    # 1. a fever: the one who has it, and those near
    say("\n=== 1. A fever: the choice of the one who has it, and of those who stand near (odds of each kind; the top three)")
    lie = sit = 0
    for b in grown[:8]:
        st = fresh()
        sick = st["bots"][b["id"]]
        engine._fall_ill(st, rules, sick, "cold", [])
        sick.update(task=None, hunger=30.0, energy=60.0)
        o = kinds_odds(st, b["id"])
        lie += max(o, key=o.get) == "sleep"
        others = [x for x in grown if x["id"] != b["id"]][:1]
        for x in others:
            st["bots"][x["id"]].update(pos=[sick["pos"][0] + 1, sick["pos"][1]], task=None, hunger=20.0, energy=80.0)
            engine._memo.clear()
            near = kinds_odds(st, x["id"])
            sit += max(near, key=near.get) == "care"
            say(f"  {b['name']:9} ill: {dict(list(o.items())[:3])} | {x['name']:9} beside: care {near.get('care', 0):.2f}; top {dict(list(near.items())[:3])}")
    say(f"  the ill chose to lie down first: {lie} of 8; whoever stood beside chose to sit with them first: {sit} of 8")

    # 2. a fire
    say("\n=== 2. A house is on fire: whoever is near (odds of 'put out the fire')")
    house = next((b for b in state["buildings"].values() if b["kind"] in ("house", "shelter") and b["done"]), None)
    run = 0
    for b in grown[:8]:
        st = fresh()
        st["buildings"][house["id"]]["fire"] = {"t": st["tick"], "heat": 60.0, "burnt": 0.0, "by": []}
        st["bots"][b["id"]].update(pos=[house["pos"][0] + 2, house["pos"][1] + 1], task=None)
        engine._memo.clear()
        o = kinds_odds(st, b["id"])
        run += max(o, key=o.get) == "fire"
        say(f"  {b['name']:9} fire {o.get('fire', 0):.2f}; top {dict(list(o.items())[:3])}")
    say(f"  ran for water first: {run} of 8")

    # 3. asked to share a roof
    say("\n=== 3. Asked to share a roof: the yes-odds of the one who is asked")
    for b in grown[:6]:
        for o in grown[6:9]:
            for like in (0.85, 0.3):
                st = fresh()
                for x, y in ((b["id"], o["id"]), (o["id"], b["id"])):
                    st["bots"][x]["bonds"][y] = {"k": 0.9, "l": like}
                yes = sched.decide(minds.situation(st, rules, o["id"]), {"q": {"type": "noul", "instructions": minds.WED.format(a=b["name"], b=o["name"], rel=engine.knows(st["bots"][o["id"]], b["id"]))}},
                                   purpose="consent", bot=o["id"])["q"].get("yes")
                say(f"  {b['name']:9} asks {o['name']:9} ({engine.knows(st['bots'][o['id']], b['id'])}): yes {yes:.2f}")

    # 4. coming of age
    say("\n=== 4. Coming of age: which trade (the decision model), with and without one practised already")
    picked, followed = collections.Counter(), 0
    for b in grown[:10]:
        st = fresh()
        kid = st["bots"][b["id"]]
        work = sorted(rules["skills"]["trades"])[(int(b["id"][1:]) * 3) % len(rules["skills"]["trades"])]
        kid["skill"] = {work: 14} if work in engine.trades_open(st, rules) else {}
        o = minds.OnTiiny(sched, seed=3)
        crit = {w: f"a {rules['skills']['trades'][w]}: {botlib.pro(kid)['he']} {minds.TRADES.get(w, 'works')}" + (" (and has practised it already)" if kid["skill"].get(w, 0) >= 10 else "")
                for w in engine.trades_open(st, rules)}
        odds = sched.decide(minds.situation(st, rules, b["id"]), {"q": {"type": "choice", "instructions": minds.TRADE.format(name=kid["name"], **botlib.pro(kid)), "criteria": crit}}, purpose="trade", bot=b["id"])["q"] or {}
        top = max(odds, key=odds.get) if odds else ""
        picked[top] += 1
        followed += bool(kid["skill"]) and top in kid["skill"]
        say(f"  {kid['name']:9} practised {list(kid['skill']) or 'nothing'}: {dict(sorted(((k, round(v, 2)) for k, v in odds.items()), key=lambda kv: -kv[1])[:4])}")
    say(f"  most likely: {dict(picked)}; followed what it had practised: {followed}")

    # 5. the vows
    say("\n=== 5. The vows (the chat model: one sentence each, beginning with “I”, the second hearing the first)")
    good = total = 0
    for i in range(4):
        a, b = grown[2 * i], grown[2 * i + 1]
        first = ""
        for who, other in ((a, b), (b, a)):
            heard = f" {other['name']} has just said to {who['name']}: “{first}”" if first else ""
            ask = society.VOWS.format(name=who["name"], other=other["name"], other_him=botlib.pro(other)["him"], **botlib.pro(who)).replace(" What does", heard + " What does", 1)
            text = society.aloud(T._chat(T._sit(state, rules, who["id"]) + ask, 40, sentences=1, purpose="vows", bot=who["id"]), who["name"])
            total += 1; good += bool(text) and text.startswith("I")
            say(f"  {who['name']:9} to {other['name']:9} | {text}")
            first = first or text
    say(f"  {good} of {total} began with “I”")

    # 6. what an omen does to the plan of the day
    say("\n=== 6. The plan of the day with an omen told (the chat model)")
    for kind in ("flood", "fire", "blizzard"):
        st = fresh()
        st["calamity"] = {"kind": kind, "warn": st["tick"], "at": st["tick"] + rules["day"], "until": st["tick"] + 2 * rules["day"]}
        engine._memo.clear()
        for b in grown[:2]:
            ask = minds.situation(st, rules, b["id"], full=True, planning=True) + society.PLAN.format(name=b["name"], menu=T._menu(st, rules, b["id"]), **botlib.pro(st["bots"][b["id"]]))
            plan = T._chat(ask, 60, sentences=2, purpose="plan", bot=b["id"])
            say(f"  {kind:9} {b['name']:9} | {plan}")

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
