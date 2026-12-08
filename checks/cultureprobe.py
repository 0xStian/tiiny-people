"""Their own culture (version 7.3) on the Tiiny, with one recorded town (a copy: the file is only read), as the town
asks for it: words for the town's stone at three moments (and how the town votes on them), verses of the town's song
at a feast (each singer hearing the verse before), names for the town's years, whether a proposer takes up a feast of
the town's own and how the town votes on it, and one painting made the way the town makes it (the picture model
borrowed and given back). Noted: what was asked and answered, what the town's checks keep of it, and the seconds.
Only the name "Tiiny People" is sent; what is loaded is given back; the Tiiny is left as found.
usage: cultureprobe.py WORLD.db OUT.txt"""
import collections, json, os, random, shutil, statistics, sys, tempfile, time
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
    rules["since"] = dict(rules.get("since") or {}, watcher=0, laws=0, works=0, offices=0, greater=0, hard=0, ills=0, calamities=0, kin=0, culture=0)       # (what 7.2 adds is known at that moment too)
    state["hard"] = "some"
    W = rules["watcher"]
    sched = scheduler.Scheduler(dev, roles=("decision", "chat"))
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

    rnd = random.Random(5)
    pick = lambda xs, n: [xs[i] for i in sorted(rnd.sample(range(len(xs)), min(n, len(xs))))]
    CAT = rules["laws"]["kinds"]
    for e in rec.events(0, state["tick"], kinds=["age", "wall"], limit=400):      # what a town of 7.3 would remember of its past (this one is older)
        if e["k"] == "age":
            state.setdefault("moments", []).append({"t": e["t"], "why": f"the town became {rules['ages'][e['age']]['a']}", "short": f"the {e['name']}"})
        elif e.get("closed"):
            state.setdefault("moments", []).append({"t": e["t"], "why": "the town's wall was closed", "short": "the wall"})
    say("what the town remembers:", [(m["t"] // day + 1, m["short"]) for m in engine.moments(state, rules)])

    def votes(text, kind, proposer, n=8):
        """The odds of yes of n voters for a proposal of this kind, as the town asks them."""
        odds = []
        for v in pick([b for b in grown if b is not proposer], n):
            q = {"q": {"type": "noul", "instructions": minds.vote_words({"law": kind, "does": CAT[kind]["does"]}, proposer["name"], engine.knows(v, proposer["id"]), v["name"], text)}}
            odds.append(sched.decide(minds.situation(state, rules, v["id"]), q, purpose="vote", bot=v["id"])["q"].get("yes", 0.5))
        return odds

    # -- words for the stone
    say("\n=== words for the stone (society.CARVE): the answer, and what carved_line() keeps")
    lines = []
    for m in [{"t": 0, "why": f"{state['name']} was founded"}] + [x for x in engine.moments(state, rules) if x["short"] in ("the wall", "the city", "the town")][:2]:
        for b in pick(grown, 3):
            raw = sched.chat(T._system(), T._sit(state, rules, b["id"]) + society.CARVE.format(name=b["name"], why=m["why"], day=m["t"] // day + 1, **botlib.pro(b)), 40, purpose="carve", bot=b["id"])
            line = society.carved_line(society.tidy(raw, 1))
            lines.append((b, line))
            say(f"  {b['name']:9} ({m['why']}): {' '.join(raw.split())!r}\n{'':14}-> {line!r}")
    kept = [(b, x) for b, x in lines if x]
    say(f"  kept {len(kept)} of {len(lines)}")
    say("\n=== the town votes on words for its stone (minds.VOTE_LAW): odds of yes")
    for b, line in kept[:3]:
        text = CAT["carve"]["text"].replace("{name}", line)
        odds = votes(text, "carve", b)
        say(f"  {text}\n{'':4}yes {sorted(round(o, 2) for o in odds)}, median {statistics.median(odds):.2f}")

    # -- verses of the town's song: as the town asks (A), and a second wording (B)
    VERSE_B = society.VERSE.replace("Two short lines that rhyme, in simple words, about what happened: only the two lines, one below the other.",
                                    "Two short lines about the one thing in it that mattered most to {him}, in simple words; the last words of the two lines rhyme. Only the two lines, one below the other.")
    YEAR_B = society.YEAR.replace("Name this year: a few words, beginning with “the year of”. Only the name.", "Name this year: “the year of” and at most four words more. Only the name.")
    at = state["tick"]
    told = [c["text"] for c in rec.events(max(0, at - 4 * day), at, kinds=["chronicle"], limit=3) if c.get("text")]
    singers = pick(grown, 6)
    for label, prompt in (("A", society.VERSE), ("B", VERSE_B)):
      say(f"\n=== verses of the town's song ({label}), each singer hearing the verse before; what happened: {len(told)} chronicle entries")
      last, song = "", []
      for b in singers:
        ask = T._sit(state, rules, b["id"]) + prompt.format(feast="the harvest feast", name=b["name"], happened=" ".join(told) or "the days went by much as before.",
                                                                   last=f" The verse before went: “{last.replace(chr(10), ' / ')}”." if last else "", **botlib.pro(b))
        raw = sched.chat(T._system(), ask, 70, purpose="verse", bot=b["id"])
        verse = society.verse_of(raw)
        again = bool(verse and last and (society.same(verse, last) or society.echoes(verse, last)))
        ends = [w.strip(".,!?;:’'\"").lower()[-3:] for w in (x.split()[-1] for x in verse.split(chr(10)))] if verse else []
        say(f"  {b['name']:9} {' / '.join(raw.split(chr(10)))!r}\n{'':14}-> {verse.replace(chr(10), ' / ')!r}{'  (the verse before, again: not sung)' if again else ''}{'  [ends: ' + ' / '.join(ends) + ']' if ends else ''}")
        if verse and not again:
            song.append(verse); last = verse
      say(f"  {len(song)} of 6 sung")

    # -- the years
    names = engine.names(state)
    for label, prompt in (("A", society.YEAR), ("B", YEAR_B)):
        say(f"\n=== names for the years ({label}), asked of the chronicler")
        for n in range(engine.clock(state, rules)["year"]):
            facts = T._year_facts(state, rules, n, names)
            raw = sched.chat(T._teller(), prompt.format(n=n + 1, town=state["name"], facts="\n".join("- " + f for f in facts)), 24, purpose="year")
            say(f"  year {n + 1} ({len(facts)} facts: {facts[:4]}…): {' '.join(raw.split())!r} -> {society.year_words(raw)!r} | plain: {engine.year_name(state, rules, n)!r}")

    # -- a feast of the town's own
    say("\n=== a feast of their own: is it taken up when on offer (minds.WHICH_CUSTOM), and voted for (VOTE_LAW)?")
    m = engine.moments(state, rules)[0]
    gist = CAT["feastday"]["gist"].replace("{name}", m["why"])
    others = [k for k in ("restday", "lanterns", "flowers", "moonfeast") if k not in (state.get("laws") or {})][:2]
    crit = dict({"feastday": gist}, **{k: CAT[k]["gist"].replace("{colour}", "blue") for k in others}, own=minds.OWN_CUSTOM.format(**botlib.pro(grown[0])))
    took = []
    for b in pick(grown, 8):
        odds = sched.decide(minds.situation(state, rules, b["id"]), {"q": {"type": "choice", "instructions": minds.WHICH_CUSTOM.format(name=b["name"], **botlib.pro(b)), "criteria": crit}},
                            purpose="propose", bot=b["id"])["q"]
        took.append(odds.get("feastday", 0))
        say(f"  {b['name']:9} " + ", ".join(f"{k} {v:.2f}" for k, v in sorted(odds.items(), key=lambda kv: -kv[1])))
    say(f"  feastday: median {statistics.median(took):.2f} (against {list(crit)})")
    text = CAT["feastday"]["text"].replace("{name}", m["why"])
    odds = votes(text, "feastday", grown[0])
    say(f"  vote on “{text}”: yes {sorted(round(o, 2) for o in odds)}, median {statistics.median(odds):.2f}")

    # -- a painting, the way the town makes one
    say("\n=== a painting through the town's own code (society._think_paint, scheduler.paint)")
    sched.ready()
    say(f"  the picture model the town would use: {sched.paints}")
    T.jobs.clear()
    T._paint(state, rules, "the end of the autumn")
    job = T.jobs.pop()[2]
    t0 = time.time()
    T._think_paint(job)
    took_s = time.time() - t0
    done = [c for c in T.done if "painted" in c]
    if done:
        pic = rec.picture(done[0]["painted"])
        open(os.path.splitext(out)[0] + "-paint.png", "wb").write(pic)
        say(f"  {job['name']} painted it in {took_s:.1f} s in all ({len(pic) // 1024} KB, saved): {done[0]['words']!r}")
    else:
        say(f"  no painting: {T.paint_why}")
    say(f"  loaded after the painting: {[x.split('/')[-1] for x in dev.running()[0]]}")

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
