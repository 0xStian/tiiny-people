"""What a choice costs and how it could cost less, asked of the real Tiiny without running a town: with the grown
inhabitants of one recorded town at its latest moment, each made free to choose,
  1. the two questions of a choice, each in its own request (as a town asks them), and both in one request: seconds,
     and whether the odds stay what they were;
  2. the same choice read from a shorter text (without the town's customs; and from next to nothing): seconds for
     each, and whether the choice changes;
  3. several requests at once, against the same number one after the other;
  4. a choice while a chat model is loaded beside the decision model, idle and writing, for two chat models;
  5. the choice to raise a child, for every two who could, in five wordings: the odds it gets; and the other's
     answer, asked in three ways.
Only the name "Tiiny People" is sent; what this loads it unloads again; the Tiiny is left as found.
usage: choiceprobe.py WORLD.db OUT.txt"""
import collections, json, os, shutil, statistics, sys, tempfile, threading, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, scheduler, tiiny

src, out = sys.argv[1], sys.argv[2]
ONLY = set((os.environ.get("ONLY") or "1,2,3,4,5").split(","))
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
def free_again(most=420):
    t0 = time.time()
    while (dev.others_busy() or dev.in_use()) and time.time() - t0 < most:
        time.sleep(5)
    return not dev.others_busy()
med = lambda xs: statistics.median(xs) if xs else 0.0
p90 = lambda xs: sorted(xs)[int(len(xs) * 0.9)] if xs else 0.0
top = lambda odds: max(odds, key=odds.get) if odds else ""
far = lambda a, b: max((abs(a.get(k, 0) - b.get(k, 0)) for k in set(a) | set(b)), default=0.0)

sched = rec = None
try:
    path = os.path.join(tmp, "town.db")
    shutil.copy(src, path)
    rec = record.Record(path)
    rec.engine_changed(host.RULES); rec.completed(host.RULES)
    rules = rec.rules()
    state = rec.latest()
    host.new_land(rec, state)
    day = rules["day"]
    DECISION = None
    # every grown inhabitant, made free to choose at this moment: what it reads, and its two questions
    cases = []
    for bid in sorted(state["bots"], key=lambda k: int(k[1:])):
        bot = state["bots"][bid]
        if botlib.stage(bot, state["tick"], rules) == "child":
            continue
        s = dict(state, bots=dict(state["bots"], **{bid: dict(bot, task=None, pause=0)}))
        groups = minds.kinds(engine.options(s, rules, bid))
        if not groups:
            continue
        pro = botlib.pro(bot)
        text = minds.situation(s, rules, bid, minds.lately_of(rec, s, rules, bid))
        kind = {"type": "choice", "instructions": minds.QUESTION.format(name=bot["name"], **pro), "criteria": {g: minds.kind_text(g, groups[g], bot) for g in groups}}
        which = {g: {"type": "choice", "instructions": minds.WHICH[g].format(name=bot["name"], **pro), "criteria": {m["id"]: m.get("short") or m["text"] for m in members}}
                 for g, members in groups.items() if len(members) > 1 and g in minds.WHICH}
        short = minds.situation(dict(s, customs=[]), rules, bid, minds.lately_of(rec, s, rules, bid))
        bare = f"{bot['name']} is one of {len(state['bots'])} small creatures living in a town of their own, between forest and water. " + botlib.describe(bot) + " " + minds.when(s, rules) + " " + minds.body(bot)
        cases.append({"bid": bid, "name": bot["name"], "state": s, "groups": groups, "text": text, "kind": kind, "which": which, "short": short, "bare": bare})
    say(f"the town: day {state['tick'] // day + 1}, {len(state['bots'])} inhabitants, {len(cases)} of them grown and asked here; what a chooser reads: {int(med([len(c['text']) for c in cases]))} characters at the median "
        f"({min(len(c['text']) for c in cases)} to {max(len(c['text']) for c in cases)}); kinds of thing to choose from: {int(med([len(c['kind']['criteria']) for c in cases]))}; kinds with a second question: {med([len(c['which']) for c in cases]):.0f}")
    sched = scheduler.Scheduler(dev, roles=("decision",))
    t0 = time.time()
    patiently(sched.ready)
    DECISION = sched.model("decision")
    say(f"the decision model {DECISION.split('/')[-1]} is ready after {time.time() - t0:.0f} s")
    def ask(text, questions):
        t1 = time.time()
        got = patiently(lambda: dev.decide(DECISION, text, questions))
        return time.time() - t1, got
    for c in cases[:3]:
        ask(c["text"], {"q": c["kind"]})                       # (the first requests after loading are slower: not counted)

    base = {}
    if "1" in ONLY:
        say("\n=== 1. The two questions of a choice: each in its own request, and both in one")
        a, b, both, moved, moved_w, n_which = [], [], [], [], [], []
        for c in cases:
            s1, got = ask(c["text"], {"q": c["kind"]}); s1b, got_b = ask(c["text"], {"q": c["kind"]})
            a += [s1, s1b]; base[c["bid"]] = got["q"]
            again = far(got["q"], got_b["q"])
            sep = {}
            for g, q in c["which"].items():
                s2, w = ask(c["text"], {"q": q}); b.append(s2); sep[g] = w["q"]
            qs = dict({"q": c["kind"]}, **{"w_" + g: q for g, q in c["which"].items()})
            s3, all_ = ask(c["text"], qs); both.append(s3); n_which.append(len(c["which"]))
            moved.append((far(got["q"], all_["q"]), again, top(got["q"]) == top(all_["q"])))
            moved_w += [(far(sep[g], all_["w_" + g]), top(sep[g]) == top(all_["w_" + g])) for g in sep]
        say(f"  the first question alone ({len(a)} asked): {med(a):.2f} s at the median, nine in ten within {p90(a):.2f} s")
        say(f"  a second question alone ({len(b)} asked): {med(b):.2f} s at the median, nine in ten within {p90(b):.2f} s")
        say(f"  the first and every second question of that choice in one request ({len(both)} asked, {med(n_which):.0f} second questions each at the median, {max(n_which)} at the most): {med(both):.2f} s at the median, nine in ten within {p90(both):.2f} s")
        say(f"  do the odds of the first question stay what they were? The largest change of any odds: {med([m[0] for m in moved]):.3f} at the median, {max(m[0] for m in moved):.3f} at the most"
            f" (asked alone twice, they differ by {med([m[1] for m in moved]):.3f} at the median); the likeliest kind is the same in {sum(1 for m in moved if m[2])} of {len(moved)}")
        if moved_w:
            say(f"  and those of the second questions: {med([m[0] for m in moved_w]):.3f} at the median, {max(m[0] for m in moved_w):.3f} at the most; the likeliest the same in {sum(1 for m in moved_w if m[1])} of {len(moved_w)}")
        share = sum(1 for c in cases if c["which"]) / len(cases)
        say(f"  {100 * share:.0f}% of these choices have a second question at all; in a town a second question is asked only for the kind that was drawn")

    if "2" in ONLY:
        say("\n=== 2. The same choice from a shorter text")
        rows = collections.defaultdict(list)
        for c in cases:
            full = base.get(c["bid"]) or ask(c["text"], {"q": c["kind"]})[1]["q"]
            for key in ("text", "short", "bare"):
                s1, got = ask(c[key], {"q": c["kind"]})
                rows[key].append((len(c[key]), s1, far(full, got["q"]), top(full) == top(got["q"])))
        for key, what in (("text", "as a town asks it"), ("short", "without the town's customs of its own making"), ("bare", "who it is, the moment and how it feels, nothing else")):
            r = rows[key]
            say(f"  {what:55} {int(med([x[0] for x in r])):5} characters: {med([x[1] for x in r]):.2f} s at the median; the odds move by {med([x[2] for x in r]):.3f} at the median ({max(x[2] for x in r):.3f} at the most); the likeliest kind the same in {sum(1 for x in r if x[3])} of {len(r)}")
        t_full, t_bare, n_full, n_bare = med([x[1] for x in rows["text"]]), med([x[1] for x in rows["bare"]]), med([x[0] for x in rows["text"]]), med([x[0] for x in rows["bare"]])
        if n_full > n_bare:
            say(f"  so a thousand characters cost about {1000 * (t_full - t_bare) / (n_full - n_bare):.2f} s, and a request about {t_bare - n_bare * (t_full - t_bare) / (n_full - n_bare):.2f} s whatever it reads (the questions themselves are {int(med([len(json.dumps(c['kind'])) for c in cases]))} characters)")

    if "3" in ONLY:
        say("\n=== 3. Several requests at once")
        some = cases[:12]
        t1 = time.time()
        for c in some: ask(c["text"], {"q": c["kind"]})
        one = time.time() - t1
        say(f"  {len(some)} choices one after the other: {one:.1f} s ({one / len(some):.2f} s each)")
        for n in (2, 3, 4):
            took, lock, todo = [], threading.Lock(), list(some)
            def work():
                while True:
                    with lock:
                        if not todo: return
                        c = todo.pop()
                    s1, _ = ask(c["text"], {"q": c["kind"]})
                    with lock: took.append(s1)
            t1 = time.time()
            ts = [threading.Thread(target=work) for _ in range(n)]
            for t in ts: t.start()
            for t in ts: t.join()
            wall = time.time() - t1
            say(f"  the same {len(some)}, {n} at a time: {wall:.1f} s in all ({wall / len(some):.2f} s a choice; each took {med(took):.2f} s at the median from being sent to being answered)")

    if "4" in ONLY:
        say("\n=== 4. A choice while a chat model is loaded beside the decision model")
        SYSTEM = "You write what the inhabitants of a small town say and think."
        USER = "Tell, in about a hundred and fifty words, how two neighbours meet at the well in the morning and what they talk about."
        for chat in [m for m in ("Qwen/Qwen3-8B", "Qwen/Qwen3.6-35B-A3B") if m in {x["id"] for x in dev.models()}]:
            free_again()
            t1 = time.time()
            patiently(lambda: dev.load(chat))
            while chat not in dev.running()[0] and time.time() - t1 < 300: time.sleep(3)
            say(f"  {chat.split('/')[-1]} loaded beside it in {time.time() - t1:.0f} s")
            dev.chat(chat, SYSTEM, "Say hello.", max_tokens=8)
            idle = [ask(c["text"], {"q": c["kind"]})[0] for c in cases[:12]]
            t1 = time.time(); _, usage = dev.chat(chat, SYSTEM, USER, max_tokens=200); alone = usage["written"] / max(0.01, time.time() - t1)
            stop, wrote = threading.Event(), []
            def write():
                while not stop.is_set():
                    t2 = time.time()
                    try: _, u = dev.chat(chat, SYSTEM, USER, max_tokens=200); wrote.append(u["written"] / max(0.01, time.time() - t2))
                    except tiiny.Unavailable: time.sleep(1)
            th = threading.Thread(target=write); th.start()
            time.sleep(1.5)
            busy = [ask(c["text"], {"q": c["kind"]})[0] for c in cases[:12] * 2]
            stop.set(); th.join()
            say(f"    a choice while it is idle: {med(idle):.2f} s at the median; while it writes: {med(busy):.2f} s (nine in ten within {p90(busy):.2f} s)")
            say(f"    it writes {alone:.0f} tokens a second alone, and {med(wrote):.0f} while choices are asked without a break")
            free_again()
            dev.unload(chat); time.sleep(4)

    if "5" in ONLY:
        say("\n=== 5. To raise a child: the odds the choice gets, by how it is worded; and the other's answer, by how it is asked")
        # every two who could raise a child right now, each way round: the one asked to choose reads it among its other choices
        pairs = []
        grown = lambda b: botlib.stage(b, state["tick"], rules) == "adult"
        for c in cases:
            A = c["state"]["bots"][c["bid"]]
            for oid in sorted(state["bots"], key=lambda k: int(k[1:])):
                O = state["bots"][oid]
                if oid != c["bid"] and grown(A) and grown(O) and engine._can_raise(c["state"], rules, A, O):
                    pairs.append((c, O))
        offered = sum(1 for c in cases if "family" in c["groups"])
        say(f"  {len(pairs)} times someone could raise a child with someone right now ({len({c['bid'] for c, _ in pairs})} of {len(cases)} asked here; the world offers it to {offered} of them at this moment)")
        WORDS = (("as it is asked today", "raise a child together with {who}"),
                 ("with what it means", "raise a child together with {who}: a new inhabitant for the town, and a family of {his} own"),
                 ("with why now", "raise a child together with {who}, whom {he} is close to: the town has a bed and food for one more"),
                 ("why now, shorter", "raise a child together with {who}, whom {he} is close to"),
                 ("as a wish", "have a child with {who} and bring it up together: {he} and {who} are close, and the town has room for a little one"))
        for label, words in WORDS:
            got, tops = [], 0
            for c, O in pairs:
                bot = state["bots"][c["bid"]]
                crit = dict(c["kind"]["criteria"], family=words.format(who=O["name"], **botlib.pro(bot)))
                _, r = ask(c["text"], {"q": dict(c["kind"], criteria=crit)})
                got.append(r["q"].get("family", 0.0)); tops += top(r["q"]) == "family"
            say(f"  {label:22} “{words[:70]}…”: odds {med(got):.3f} at the median, {min(got):.3f} to {max(got):.3f}, {sum(1 for g in got if g >= 0.04)} of {len(got)} at 0.04 or more (below that it is never drawn), the likeliest choice for {tops}")
        ASKS = (("as it is asked today", "{a} asks {b} to raise a child together now. Does {b} say yes?"),
                ("with who asks", "{a}, who is {rel} to {b}, asks {b} to raise a child together now. Does {b} say yes?"),
                ("with who asks, and room", "{a}, who is {rel} to {b}, asks {b} to raise a child together now. The town has a bed and food for one more. Does {b} say yes?"))
        for label, words in ASKS:
            yes = []
            for c, O in pairs:
                oid = O["id"]
                so = dict(state, bots=dict(state["bots"], **{oid: dict(O, task=None, pause=0)}))
                _, r = ask(minds.situation(so, rules, oid, minds.lately_of(rec, so, rules, oid)), {"q": {"type": "noul", "instructions": words.format(a=c["name"], b=O["name"], rel=engine.knows(O, c["bid"]))}})
                yes.append(r["q"].get("yes", 0.0))
            if yes: say(f"  the other's answer, {label:24}: yes with odds {med(yes):.2f} at the median, {min(yes):.2f} to {max(yes):.2f}; over a half in {sum(1 for y in yes if y > 0.5)} of {len(yes)}")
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
