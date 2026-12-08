"""Whoever watches (version 7.0), asked of the real Tiiny without running a town: the new questions and sentences,
put to the models with the inhabitants of one recorded town (a copy of it: the file is only read).
  1. Does what someone believes move what it chooses? The first question ("what does … do next") with "ask whoever
     watches for …" among the choices, for a town short of food and for one short of nothing: the odds the decision
     model gives the wish.
  2. The wish in words (the chat model): is it spoken to someone ("you"), does it say what is asked for, is it a
     whole sentence, do two neighbours say the same?
  3. The thanks in words.
  4. The name the town gives whoever watches: what the chat model proposes, and how many of its names can stand.
  5. The votes on the three customs about it, by believers and by those who believe nothing (the decision model reads
     one sentence about that): does the sentence move the vote?
  6. A talk about a deed, between one who believes and one who does not.
Only the name "Tiiny People" is sent; the town's own models are loaded and given back; the Tiiny is left as found.
usage: skyprobe.py WORLD.db OUT.txt"""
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
    rules["since"] = dict(rules.get("since") or {}, watcher=0, laws=0)       # (whoever watches is known at that moment too: this is about the questions, not the town's past)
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

    def town(believe, short=False, name="", deed="rain"):
        """The town at that moment with something done to it today, everyone believing so much, and (short) no food."""
        st = json.loads(json.dumps(state))
        st["watch"] = {"deeds": 3, "day": -1, "today": 0, "skies": [], "wishes": [], "next": 1, "name": name,
                       "last": dict({"t": st["tick"] - 90, "deed": deed}, **({"sign": "rainbow"} if deed == "sign" else {"what": "food", "n": W["gift"]["food"]} if deed == "gift" else {"sky": "rain"}))}
        for b in st["bots"].values():
            b["belief"] = believe if not callable(believe) else believe(b)
        if short:
            for b in st["bots"].values():
                b["pack"].pop("food", None)
            for h in st["buildings"].values():
                if h.get("goods"): h["goods"]["food"] = 0
        engine._memo.clear()
        return st

    def gathered(st):
        """The evening's bell has rung and everyone has come (the world's own steps: no model is asked). Returns the
        event with which the assembly opened, or None when that evening held something else (a feast, a burial)."""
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

    if os.environ.get("ONLY") == "assembly":        # only this: the assembly at which a name for whoever watches is the evening's matter, from its first word to the count
        say("\n=== The assembly at which the name is the evening's matter (twelve of the grown ones believe; nobody is asked which custom)")
        for more in range(6):
            st = town(lambda b, n=[0]: (n.__setitem__(0, n[0] + 1) or (0.9 if n[0] % 3 == 1 else 0.6)) if n[0] < 0.7 * len(state["bots"]) else 0.0)
            st["tick"] += more * day
            e = gathered(st)
            if e:
                break
        if not e:
            say("  (no plain assembly in six evenings)")
        else:
            say(f"  {minds.when(st, rules)} {len(e['there'])} have come; believers among the grown: {engine.believers(st, rules)}; on offer: {[(o['id'], o.get('first')) for o in engine.offers(st, rules, e['there'][0])]}")
            T.done.clear(); T.jobs.clear()
            T._look(st, rules, [])
            T.jobs.clear()                            # (only the assembly: no plans or portraits beside it)
            T._assemble(st, rules, e)
            T._work_through()
            who = lambda bid: st["bots"][bid]["name"] if bid in st["bots"] else bid
            for c in list(T.done):
                if "say" in c:
                    say(f"     {who(c['bot'])}: {c['say']}")
                elif "custom" in c:
                    say(f"  the count: {len(c['yes'])} for, {len(c['no'])} against | law: {c.get('law')} | name: {c.get('name')!r} | proposed by {who(c['bot'])} (believes {engine.belief(st['bots'][c['bot']]):.2f})")
                    got = engine.command(st, rules, {k: v for k, v in c.items() if not k.startswith("_")})
                    for ev in got:
                        say(f"  the world: kept {ev.get('kept')} | {ev.get('text')} | {ev.get('does')}")
                    say(f"  from then on they say: “ask {engine.whoever(st)} for rain for the fields, aloud, by the fire”")
            asked_ = [(p, round(s, 2)) for r, p, s in asked]
            say(f"  asked of the Tiiny for it: {dict(collections.Counter(p for p, _ in asked_))}; seconds: {sorted(s for _, s in asked_)}")
        raise SystemExit(0)

    # 1. the choice
    say("\n=== 1. What does a believer do next? The odds the decision model gives “ask whoever watches for …” among everything else it could do (the first question, by kinds)")
    for label, believe, short in (("certain, the town short of food", 0.9, True), ("believes, the town short of food", 0.6, True), ("certain, the town short of nothing", 0.9, False), ("believes, short of nothing", 0.6, False)):
        st = town(believe, short)
        rows, drawn = [], 0
        for b in grown[:8]:
            opts = engine.options(st, rules, b["id"])
            wish = next((o for o in opts if o["group"] == "wish"), None)
            if not wish:
                continue
            groups = minds.kinds(opts)
            crit = {g: minds.kind_text(g, groups[g], st["bots"][b["id"]]) for g in groups}
            odds = sched.decide(minds.situation(st, rules, b["id"]), {"q": {"type": "choice", "instructions": minds.QUESTION.format(name=b["name"], **botlib.pro(b)), "criteria": crit}}, purpose="choice", bot=b["id"])["q"]
            top = sorted(odds.items(), key=lambda kv: -kv[1])
            rank = [k for k, _ in top].index("wish") + 1 if "wish" in odds else 0
            rows.append((b["name"], odds.get("wish", 0.0), rank, len(top), top[0][0], wish["text"]))
        if rows:
            say(f"  {label}: the wish gets {sum(r[1] for r in rows) / len(rows):.3f} on average (from {min(r[1] for r in rows):.3f} to {max(r[1] for r in rows):.3f}) of {rows[0][3]} kinds; it is the first choice of {sum(1 for r in rows if r[2] == 1)} of {len(rows)}")
            say(f"     the choice reads: “{rows[0][5]}”")
            say("     " + " | ".join(f"{n} {p:.3f} (#{rk}, first: {first})" for n, p, rk, _, first, _ in rows))
        else:
            say(f"  {label}: nobody is offered a wish")

    # 2. the wish in words
    say("\n=== 2. The wish in words (the chat model). Kept as said unless it tells about the speaker by name, or is a neighbour's sentence again")
    kept = total = 0
    said = []
    for i, (kind, where, name) in enumerate((("rain", "shrine", ""), ("rain", "fire", ""), ("clear", "shrine", ""), ("food", "fire", ""), ("food", "shrine", "the Quiet Eye"), ("wood", "shrine", ""), ("sign", "fire", ""), ("sign", "shrine", "the Far Hand"),
                                              ("rain", "shrine", "the Quiet Eye"), ("food", "fire", ""))):
        st = town(0.9, kind == "food", name)
        b = grown[i % len(grown)]
        whom = engine.whoever(st)
        ask = society.WISH.format(name=b["name"], where="to the shrine" if where == "shrine" else "to the fire", someone=whom + (", as the town calls whoever watches over it," if name else ""),
                                  whom=whom if name else "who that is", what=W["wish"]["kinds"][kind], **T._pro(b["id"]))
        text = society.aloud(T._chat(T._sit(st, rules, b["id"]) + ask, 45, sentences=2, purpose="wish", bot=b["id"]), b["name"])
        ok = society.addressed(text, b["name"]) and not any(society.same(text, o) for o in said)
        total += 1; kept += ok; said.append(text)
        say(f"  {kind:5} {where:6} {b['name']:9} {'kept ' if ok else 'LEFT '} | {text}")
    say(f"  {kept} of {total} kept; says “you”: {sum(1 for t in said if ' you' in ' ' + t.lower())} of {total}; whole sentences: {sum(1 for t in said if society.WHOLE.search(t or ''))} of {total}")

    # 3. the thanks
    say("\n=== 3. The thanks in words")
    for i, (kind, came) in enumerate((("rain", "rain came out of a sky that held none"), ("food", f"a crate with {W['gift']['food']} food lay by the fire, and nobody had brought it"), ("clear", "the sky has cleared"),
                                       ("sign", "a light with a long tail crossed the night sky"), ("wood", f"a crate with {W['gift']['wood']} wood lay by the fire, and nobody had brought it"), ("rain", "rain is falling"))):
        st = town(0.9)
        b = grown[(i + 3) % len(grown)]
        text = society.aloud(T._chat(T._sit(st, rules, b["id"]) + society.THANKS.format(name=b["name"], someone=engine.whoever(st), what=W["wish"]["kinds"][kind], came=came, **T._pro(b["id"])), 30, sentences=1, purpose="thanks", bot=b["id"]), b["name"])
        say(f"  {kind:5} {b['name']:9} {'kept ' if society.addressed(text, b['name']) else 'LEFT '} | {text}")

    # 4. the name
    say("\n=== 4. The name the town gives whoever watches (the chat model proposes; a name that can stand is a few words of letters)")
    st = town(0.9)
    got = []
    for b in grown[:12]:
        raw = T._chat(T._sit(st, rules, b["id"]) + society.WHOSE.format(name=b["name"]), 10, sentences=1, purpose="name", bot=b["id"])
        name = engine.whose_name(society.named(raw))
        name = "the " + name[4:] if name.lower().startswith("the ") else name
        got.append(name)
        say(f"  {b['name']:9} {'stands' if name else 'NONE  '} | {raw!r} -> {name!r}")
    say(f"  {sum(1 for n in got if n)} of {len(got)} can stand; {len(set(n for n in got if n))} different ones: {sorted(set(n for n in got if n))}")
    one = next((n for n in got if n), W["names"][0])
    b = grown[0]
    gist = engine.law_text(rules, "calls", "gist", name=one)
    text = T._chat(T._sit(st, rules, b["id"]) + society.CUSTOM_OF.format(name=b["name"], gist=gist, **T._pro(b["id"])), 40, sentences=1, purpose="custom", bot=b["id"])
    pick = {"gist": gist, "text": engine.law_text(rules, "calls", "text", name=one)}
    say(f"  proposed aloud by {b['name']}: {text!r} -> {'kept' if society.own_words(text, pick) == text and one.lower() in text.lower() else 'the plain words: ' + pick['text']}")

    # 5. the votes
    say("\n=== 5. The votes on the three customs, by a town that is certain, one that wonders and one that believes nothing (yes-odds of the decision model)")
    proposer, voters = grown[0], grown[1:11]
    for key in ("calls", "offering", "ourselves"):
        row = []
        for label, believe in (("certain", 0.9), ("wonders", 0.3), ("nothing", 0.0)):
            st = town(believe)
            if key == "offering":
                st["buildings"]["h990"] = {"id": "h990", "kind": "shrine", "pos": [st["center"][0] + 4, st["center"][1] + 4], "done": True, "progress": 9999.0, "by": proposer["id"], "since": 0, "name": "", "touched": 0}
                engine._memo.clear()
            name = W["names"][0] if key == "calls" else ""
            o = {"text": engine.law_text(rules, key, "text", name=name), "does": engine.law_text(rules, key, "does", name=name)}
            odds = [sched.decide(minds.situation(st, rules, v["id"]), {"q": {"type": "noul", "instructions": minds.vote_words(o, proposer["name"], engine.knows(v, proposer["id"]), v["name"], o["text"])}},
                                 purpose="vote", bot=v["id"])["q"].get("yes", 0.5) for v in voters]
            row.append(f"{label}: {sum(odds) / len(odds):.2f} ({sum(1 for p in odds if p > 0.5)} of {len(odds)} for it)")
        say(f"  {key:10} " + " | ".join(row))

    # 6. a talk about a deed
    say("\n=== 6. A talk about a deed, between one who is certain and one who believes nothing (the topic the writer is given, and what the two say)")
    for deed in ("rain", "gift", "sign"):
        A, B = grown[1], grown[2]
        st = town(lambda b: 0.9 if b["id"] == A["id"] else 0.0, deed=deed)
        tops = T._topics(st, rules, st["bots"][A["id"]], st["bots"][B["id"]])
        topic = next((x for x in tops if x[1] == "a wonder"), None)
        if not topic:
            say("  (no such topic)"); continue
        say(f"  [{topic[2]}]")
        script = sched.chat(T._system(), society.about(st, rules, A["id"]) + " " + society.card(st["bots"][B["id"]], botlib.stage(st["bots"][B["id"]], st["tick"], rules)) +
                            society.SCENE.format(a=A["name"], b=B["name"], topic=topic[2], n=topic[3]), 150, purpose="talk", bot=A["id"])
        for line in str(script).splitlines():
            if line.strip():
                say("     " + line.strip())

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
