"""A question about the town (version 6.3), asked of the real Tiiny without running a town: with everything the
record of one recorded town knows (town/known.py), twelve questions are answered by its chronicler, once for each of
two chat models. Said for each: how long the embedding model took over the town's sentences and the chat model over
the answer, which sentences the chronicler was given, and the answer, so that every sentence of it can be read
against what it was given. The world's own names are in what this writes: OUT.txt is for whoever owns the world.
Only the name "Tiiny People" is sent; what this loads it unloads again; the Tiiny is left as found.
usage: askprobe.py WORLD.db OUT.txt [CHAT_MODEL …]      (default: Qwen/Qwen3-8B Qwen/Qwen3.6-35B-A3B)"""
import json, os, shutil, statistics, sys, tempfile, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import engine, host, known, record, scheduler, society, tiiny

src, out = sys.argv[1], sys.argv[2]
CHATS = sys.argv[3:] or ["Qwen/Qwen3-8B", "Qwen/Qwen3.6-35B-A3B"]
QUESTIONS = ["who is the new person who just came to the town", "has anyone of them come close to death?", "who is the architect or builder of the town?",
             "Which couples live here, and do they have children?", "What customs does the town live by?", "Did wolves ever come, and what happened then?",
             "Who is the best at fishing?", "What happened on day 54?", "Who founded the town, and who came later?", "Who has quarrelled, and are any of them still at odds?",
             "What does the town still lack?", "Who is the king of this town, and where is the nearest city?"]
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", dev.others_busy(), flush=True)
if dev.others_busy() or pending:
    sys.exit("the Tiiny is in use: not now")
tmp = tempfile.mkdtemp()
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
med = lambda xs: statistics.median(xs) if xs else 0.0
sched = rec = None
try:
    path = os.path.join(tmp, "town.db")
    shutil.copy(src, path)
    rec = record.Record(path)
    rec.engine_changed(host.RULES); rec.completed(host.RULES)
    rules, state = rec.rules(), rec.latest()
    host.new_land(rec, state)
    t0 = time.time(); lows = rec.lows(); took_lows = time.time() - t0
    t0 = time.time(); facts = known.facts(rec, state, rules, lows); took_facts = time.time() - t0
    kinds = {}
    for f in facts: kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
    say(f"the town: day {state['tick'] // rules['day'] + 1}, {len(state['bots'])} inhabitants; how hard each has had it, read from {len(rec.copies(0, 10 ** 6, 10 ** 6)) and ''}its hourly copies in {took_lows:.1f} s; "
        f"{len(facts)} sentences made in {1000 * took_facts:.0f} ms ({sum(len(f['text']) for f in facts)} characters; {kinds})")
    for n, chat in enumerate(CHATS):
        sched = scheduler.Scheduler(dev, roles=("chat", "embedding"), models={"chat": chat})
        t0 = time.time()
        patiently(sched.ready)
        say(f"\n=== {sched.model('chat').split('/')[-1]} writes; {sched.model('embedding').split('/')[-1]} tells what is alike (ready after {time.time() - t0:.0f} s)")
        T = society.Thoughts(sched, rec, seed=1, sync=True)
        T._look(state, rules, [])
        real_vecs, real_chat = T._vecs, sched.chat
        spent = {"embed": 0.0, "texts": 0, "requests": 0, "chat": 0.0}
        def vecs(texts, purpose="memory", bot=""):
            t1 = time.time(); got = patiently(lambda: real_vecs(texts, purpose, bot)); spent["embed"] += time.time() - t1; spent["texts"] += len(texts); spent["requests"] += 1
            return got
        asked = {}
        def chat_(system, user, max_tokens=60, **more):
            t1 = time.time(); got = patiently(lambda: real_chat(system, user, max_tokens, **more)); spent["chat"] += time.time() - t1; asked["raw"] = got
            return got
        T._vecs, sched.chat = vecs, chat_
        left = 0
        times = []
        for i, q in enumerate(QUESTIONS, 1):
            if os.environ.get("ONLY") and str(i) not in os.environ["ONLY"].split(","):
                continue
            for k in spent: spent[k] = 0
            t1 = time.time()
            jj = T.town_asked(state, rules, q, lows)
            got = T.town_answer(jj)
            took = time.time() - t1
            times.append((took, spent["embed"], spent["chat"]))
            told = got.get("from") or []
            by_words = [f["text"] for f in known.pick(q, facts)]
            say(f"\n--- {i}. {q}")
            like = jj.get("alike") or []
            hits = sum(1 for f in facts if (known.words(q) | {known.ALIKE[w] for w in known.words(q) if w in known.ALIKE}) & known.words(f["text"]))
            say(f"    how alike the embedding model finds its sentences to the question: the likeliest {like[0] if like else '-'}, the fifth {like[4] if len(like) > 4 else '-'}, the middle one {like[len(like) // 2] if like else '-'}; sentences that share a word with it: {hits}")
            say(f"    {took:.1f} s in all: the embedding model {spent['embed']:.2f} s over {spent['texts']} texts in {spent['requests']} requests, the chat model {spent['chat']:.1f} s; "
                f"given {len(told)} of {got.get('of')} sentences ({sum(len(f['text']) for f in told)} characters; {sum(1 for f in told if f['text'] in by_words)} of them the same as by words alone)")
            for f in told:
                say(f"      . [{f['kind']}{', day ' + str(f['t'] // rules['day'] + 1) if 't' in f else ''}] {f['text']}")
            say(f"    >>> {got.get('text') or '(no words)'}")
            if got.get("left_out"):
                left += got["left_out"]
                say(f"    (left out, {got['left_out']} sentence(s) with a name or a number it was not given; as written: {' '.join(str(asked.get('raw', '')).split())})")
        say(f"\n    {sched.model('chat').split('/')[-1]}: an answer took {med([t[0] for t in times]):.1f} s at the median ({min(t[0] for t in times):.1f} to {max(t[0] for t in times):.1f}); of that the chat model {med([t[2] for t in times]):.1f} s; "
            f"the embedding model {times[0][1]:.2f} s for the first question, {med([t[1] for t in times[1:]] or [0]):.2f} s for a later one; sentences left out by the guard: {left}")
        gave = sched.close(); sched = None
        say(f"    given back: {[m.split('/')[-1] for m in gave]}")
        time.sleep(4)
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
        for m in left:
            try:
                if m not in dev.in_use() and not dev.others_busy():
                    dev.unload(m); gave.append(m)
            except Exception as e:
                say("(could not unload", m, str(e)[:80], ")")
        time.sleep(3)
        try: after, _ = dev.running()
        except Exception: pass
        say("\nloaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
    shutil.rmtree(tmp, ignore_errors=True)
