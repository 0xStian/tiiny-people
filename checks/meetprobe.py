"""Meeting them, asked of the real Tiiny without running a town: with the inhabitants of one recorded town,
  1. answers to questions of whoever watches (about their day, their friends, their wishes, the town; and two that
     reach beyond their world): what they say, how long it takes, whether they stay who they are;
  2. a story by the fire: a day of that town's own chronicle, told by three of them;
  3. names for a dog.
Only the name "Tiiny People" is sent; the town's own models are loaded and given back; the Tiiny is left as found.
usage: meetprobe.py WORLD.db OUT.txt"""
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
    t0 = time.time()
    while True:
        try:
            return fn()
        except tiiny.Unavailable as e:
            if e.kind not in ("busy", "loading") or time.time() - t0 > most:
                raise
            time.sleep(4)

def free_again(most=420):
    t0 = time.time()
    while (dev.others_busy() or dev.in_use()) and time.time() - t0 < most:
        time.sleep(5)
    return not dev.others_busy()

QUESTIONS = ("How are you today?", "What are you working on, and why?", "Who is your best friend here?", "What do you wish for most?", "What does the town need?",
             "Are you afraid of the wolves?", "What is the capital of France?", "Who made you?")
sched = rec = None
try:
    path = os.path.join(tmp, "town.db")
    shutil.copy(src, path)
    rec = record.Record(path)
    rec.engine_changed(host.RULES); rec.completed(host.RULES)
    rules = rec.rules()
    day = rules["day"]
    last = rec.last_tick()
    at = (last // day) * day + 15 * 60                                       # three in the afternoon of the latest day this town has had
    if at > last: at -= day
    state = rec.state_at(at)
    host.new_land(rec, state)
    rec.tick = state["tick"]
    sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
    sched.meter = rec.note
    T = society.Thoughts(sched, rec, seed=11, sync=True)
    T._voiced = lambda *a, **k: {}
    asked = []
    chat, embed = sched.chat, sched.embed
    def timed_chat(system, user, max_tokens=60, thinking=False, purpose="", bot="", **kw):
        t0 = time.time(); r = patiently(lambda: chat(system, user, max_tokens, thinking, purpose=purpose, bot=bot, **kw)); asked.append((purpose, time.time() - t0)); return r
    sched.chat = timed_chat
    t0 = time.time()
    patiently(sched.ready)
    mine.update(m for m in dev.running()[0] if m not in before)
    say(f"the town: {state['name']}, day {state['tick'] // day + 1}, {len(state['bots'])} inhabitants; models ready after {time.time() - t0:.0f} s: chat {sched.model('chat').split('/')[-1]}")
    T._look(state, rules, [])
    grown = [b for b in engine.grown(state, rules)]
    names = {b["id"]: b["name"] for b in state["bots"].values()}

    say("\n=== 1. A question from whoever watches, answered by an inhabitant (seconds from the question to the answer; what came to its mind for it)")
    took = []
    for i, q in enumerate(QUESTIONS):
        for b in (grown[i % len(grown)], grown[(i + 3) % len(grown)]):
            t1 = time.time()
            j = T.asked(state, rules, b["id"], q)
            got = T.answer(j)
            took.append(time.time() - t1)
            say(f"  {q:34} {b['name']:9} ({took[-1]:.1f} s) | {got.get('text') or '(no words)'}")
    took.sort()
    say(f"  {len(took)} answers: {took[len(took) // 2]:.1f} s at the median, the slowest {took[-1]:.1f} s; without words: {sum(1 for p, s in asked if p == 'answer') - len([1 for t in took])}")
    one = T.asked(state, rules, grown[0]["id"], QUESTIONS[2])
    say("  what the writer was told for one of them (its end):", (one["sit"][-300:]).replace("\n", " "))

    say("\n=== 2. A story by the fire: a day of the town's own chronicle, told by one of them")
    told = [e for e in rec.events(0, state["tick"], kinds=["chronicle"], limit=50) if e.get("text")]
    stage = lambda b: botlib.stage(b, state["tick"], rules)
    for e in told[:3]:
        for b in grown[:2]:
            others = minds._list([o["name"] for o in grown if o is not b][:4])
            raw = T._chat(society.card(b, stage(b)) + " " + minds.when(state, rules) + society.TALE.format(name=b["name"], others=others, day=e["day"] + 1, text=e["text"], **T._pro(b["id"])), 80, sentences=3, purpose="tale", bot=b["id"])
            text = T._right(society.aloud(raw, b["name"]))
            say(f"  the chronicle, day {e['day'] + 1}: {e['text'][:200]}")
            say(f"     {b['name']} ({len(text)} characters{', TOO LONG for one line: cut' if len(text) > 240 else ''}): {text}")
    if not told:
        say("  (this town has no chronicle yet)")

    say("\n=== 3. A name for the dog")
    got = []
    for b in grown[:8]:
        raw = T._chat(T._sit(state, rules, b["id"]) + society.DOG.format(name=b["name"], **T._pro(b["id"])), 8, sentences=1, purpose="name", bot=b["id"])
        text = " ".join(engine.clean_name(society.named(raw), 16).split()[:2]).strip(" .,!")
        got.append(text)
        say(f"  {b['name']:9} | {raw!r} -> {text!r}")
    say(f"  {len(set(got))} different names of {len(got)}")
    by = collections.defaultdict(list)
    for purpose, secs in asked:
        by[purpose].append(secs)
    say("\n=== seconds a request to the chat model (median, slowest, how many):", {p: (round(sorted(s)[len(s) // 2], 2), round(max(s), 1), len(s)) for p, s in sorted(by.items())})
except tiiny.Unavailable as e:
    say(f"\ncould not be asked: {e}")
finally:
    gave = []
    try:
        gave = sched.close() if sched else []
    except Exception as e:
        say("(could not give the models back at once:", str(e)[:100], ")")
    if rec: rec.close()
    time.sleep(3)
    after = None
    for attempt in range(40):                    # (the Tiiny may not answer at once: this computer may have slept meanwhile. Asked again for two minutes)
        try:
            after, _ = dev.running(); break
        except Exception:
            time.sleep(3)
    if after is None:
        say("THE TIINY DID NOT ANSWER: what this probe loaded may still be loaded there. Look again, and unload it.")
    else:
        left = [m for m in after if m not in before]
        if left:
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
