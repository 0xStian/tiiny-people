"""Which chat model writes a town best? The same scenes of one recorded town, written by each of several chat models
on the real Tiiny, without running the town: pairs meet and talk, the evening's plans and thoughts are asked for,
a few passing thoughts, the day's chronicle. For each model: how long a talk and a line take, how much it writes
a second, how many lines the town's own guards would not let be said (a line that repeats another, a stranger's
name, a line cut off), and every line it wrote. At the end the scenes side by side, model under model, for whoever
judges by reading. Only the name "Tiiny People" is sent; each model is loaded beside the decision and the embedding
model and unloaded again; the Tiiny is left as it was found.
usage: chatprobe.py WORLD.db OUT.txt MODEL [MODEL…]     (WORLD.db is copied for each model; options by environment:
       TALKS=6 PLANS=4 MUSES=4 THINK=1 (also try the plans with "thinking" switched on))"""
import collections, json, os, shutil, sys, tempfile, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import engine, host, minds, record, scheduler, society, tiiny

src, out, models = sys.argv[1], sys.argv[2], sys.argv[3:]
TALKS, PLANS, MUSES, THINK = int(os.environ.get("TALKS", 6)), int(os.environ.get("PLANS", 4)), int(os.environ.get("MUSES", 4)), bool(os.environ.get("THINK"))
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", dev.others_busy(), flush=True)
if dev.others_busy() or pending:
    sys.exit("the Tiiny is in use: not now")
shares = {m["id"]: float(m.get("npu_usage") or 0) for m in dev.models()}
missing = [m for m in models if m not in shares]
if missing:
    sys.exit(f"not on the Tiiny: {missing}")
tmp = tempfile.mkdtemp()
results, table = {}, []
mine = set()                                         # what this run had loaded: all of it is unloaded again before it ends

def patiently(fn, most=420):
    """Do it; when the Tiiny is at work for someone else (its own software takes a chat model for a job of its own
    now and then) or still loading, wait and try again, as a town does: for seven minutes at the most."""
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
log = open(out, "w")
def say(*a):
    print(*a, flush=True); print(*a, file=log, flush=True)

try:
    for model in models:
        short = model.split("/")[-1]
        if not free_again():
            say(f"\n=== {short}: the Tiiny has been in use by something else for seven minutes; stopped here"); break
        path = os.path.join(tmp, short.replace(".", "_") + ".db")
        shutil.copy(src, path)
        rec = record.Record(path)
        rec.engine_changed(host.RULES); rec.completed(host.RULES)
        rules = rec.rules()
        day = rules["day"]
        last = rec.last_tick()
        at = (last // day) * day + society.Thoughts.REFLECT_AT + 5            # the latest evening this town has had: plans and the day's thoughts are due
        if at > last: at -= day
        state = rec.state_at(at)
        host.new_land(rec, state)
        rec.tick = state["tick"]
        sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"), models={"chat": model})
        sched.meter = rec.note
        T = society.Thoughts(sched, rec, seed=11, sync=True)
        R = results[model] = {"talks": [], "plans": [], "thoughts": [], "muses": [], "chronicle": "", "thinking": []}
        asked = []                                   # every request to the chat model: (purpose, seconds, tokens written, text)
        chat = sched.chat
        def timed(system, user, max_tokens=60, thinking=False, purpose="", bot="", **kw):
            n0, t0 = sched.stats["written"], time.time()
            text = chat(system, user, max_tokens, thinking, purpose=purpose, bot=bot, **kw)
            asked.append((purpose, time.time() - t0, sched.stats["written"] - n0, text))
            return text
        sched.chat = timed
        t0 = time.time()
        try:
            patiently(sched.ready)                   # the models load one after the other
            mine.update(m for m in dev.running()[0] if m not in before)
            loaded = time.time() - t0
            say(f"\n=== {short} ({shares[model]:.0f}% of the NPU): ready after {loaded:.0f} s, beside {[m.split('/')[-1] for m in dev.running()[0] if m != model]}")
            names = {k: b["name"] for k, b in state["bots"].items()}
            ids = sorted(state["bots"])
            pairs = [(a, b) for a in ids for b in ids if a != b]
            rng = engine.Rng(5)
            guard, stamps = collections.Counter(), []
            fit = T._fit
            def watch(who, to, text, heard=(), plan="", **kw):
                why = fit(who, to, text, heard, plan, **kw)
                if why: guard[why] += 1
                return why
            T._fit = watch
            T._voiced = lambda *a, **k: (stamps.append(time.time()), {})[1]
            T._look(state, rules, [])
            first, whole = [], []
            for i in range(TALKS):                   # the same pairs for every model
                a, b = pairs[rng.next() % len(pairs)]
                del stamps[:]; T.done.clear(); T.busy.clear()
                start = time.time()
                for attempt in range(3):              # (a talk broken off because the Tiiny was needed elsewhere is begun again)
                    T._talk(state, rules, {"a": a, "b": b})
                    job = T.jobs[0][2]
                    try:
                        T._work_through(); break
                    except tiiny.Unavailable as e:
                        if e.kind not in ("busy", "loading"): raise
                        print(f"     (waiting: {e})", flush=True)
                        if not free_again(): raise
                        del stamps[:]; T.done.clear(); T.busy.clear(); del T.jobs[:]; start = time.time()
                says = [c for c in T.done if "say" in c]
                bond = next((c for c in T.done if "bond" in c), None)
                R["talks"].append({"who": f"{names[a]} walks up to {names[b]}", "topic": (says[0].get("topic") if says else "") or job["topic"], "lines": [f"{names[c['bot']]}: {c['say']}" for c in says],
                                   "so": (bond or {}).get("why") or "", "secs": time.time() - start})
                whole.append(time.time() - start)
                if stamps: first.append(stamps[0] - start)
            # the evening: what each has in mind for tomorrow, and what the day leaves it with
            T.done.clear(); T.busy.clear(); del T.jobs[:]
            T.told = set(ids)                        # (everyone has been introduced: no portraits now)
            T.sung = {b: at // day for b in ids}     # (nor their lives so far)
            T.chronicled = at // day - 1
            T.notice(state, rules, [])
            keep = set(ids[:PLANS])
            T.jobs[:] = [j for j in T.jobs if j[2].get("bot") in keep and j[2]["kind"] in ("plan", "reflect")]
            patiently(T._work_through)
            R["plans"] = [f"{names[c['bot']]}: {c['goal']}" for c in T.done if "goal" in c]
            R["thoughts"] = [f"{names[c['bot']]}{' (of a neighbour)' if str(c.get('kind', '')).startswith('opinion') else ''}: {c['note']}" for c in T.done if c.get("note")]
            # a few passing thoughts, as for someone who is followed
            T.done.clear(); T.busy.clear(); del T.jobs[:]
            for bid in ids[:MUSES]:
                T.mused = {}
                T._muse(state, rules, bid, busy=True)
            patiently(T._work_through)
            R["muses"] = [f"{names[c['bot']]}: {c['note']}" for c in T.done if c.get("kind") == "passing"]
            # the chronicle of the last whole day
            T.done.clear(); T.busy.clear(); del T.jobs[:]
            facts = T._day_facts(state, rules, at // day - 1, names)
            if facts:
                season = rules["seasons"][((at // day - 1) // rules["season_days"] + rules.get("first_season", 0)) % len(rules["seasons"])]
                T._add("chronicle", state["tick"], day=at // day - 1, town=state["name"], season=season, facts=facts)
                patiently(T._work_through)
                R["chronicle"] = next((c["chronicle"] for c in T.done if c.get("chronicle")), "") or "(not kept) " + next((str(a[3]) for a in asked[::-1] if a[0] == "chronicle"), "")
            if THINK:                                # the plans once more, the model thinking before it writes
                for bid in ids[:2]:
                    sit = T._sit(state, rules, bid)
                    t1 = time.time()
                    try:
                        raw = patiently(lambda: chat(T._system(), sit + society.PLAN.format(name=names[bid], menu=T._menu(state, rules, bid), **T._pro(bid)), 700, True, purpose="plan", bot=bid))
                    except tiiny.Unavailable as e:
                        raw = f"(not answered: {e})"
                    R["thinking"].append((names[bid], time.time() - t1, str(raw).split("</think>")[-1].strip()[:300], len(str(raw))))
            by = collections.defaultdict(lambda: [0, 0.0, 0])
            for purpose, secs, written, _ in asked:
                by[purpose][0] += 1; by[purpose][1] += secs; by[purpose][2] += written
            wrote, took = sum(v[2] for v in by.values()), sum(v[1] for v in by.values())
            lines = sum(len(t["lines"]) for t in R["talks"])
            row = {"model": short, "share": shares[model], "loaded": loaded, "talk": sum(whole) / max(1, len(whole)), "first": sum(first) / max(1, len(first)), "lines": lines,
                   "a_line": by["talk"][1] / max(1, lines), "rate": wrote / max(0.1, took), "not_said": dict(guard), "plan": by["plan"][1] / max(1, by["plan"][0]), "plan_asks": by["plan"][0], "plans": len(R["plans"]),
                   "reflect": by["reflect"][1] / max(1, by["reflect"][0]), "righted": dict(T.righted)}
            table.append(row)
            say(f"  {TALKS} talks: {row['talk']:.1f} s each, the first line after {row['first']:.1f} s, {lines} lines said ({row['a_line']:.1f} s a line); not said: {row['not_said'] or 'none'}")
            say(f"  writes {row['rate']:.0f} tokens a second; a plan {row['plan']:.1f} s ({by['plan'][0]} asked for {len(R['plans'])} kept); an evening thought {row['reflect']:.1f} s; set right: {row['righted'] or 'nothing'}")
            for t in R["talks"]:
                say(f"\n  [{t['who']}: {t['topic']}; {t['secs']:.1f} s]")
                for l in t["lines"]: say("     " + l)
                if t["so"]: say("     So: " + t["so"])
            say("\n  plans: " + "\n         ".join(R["plans"] or ["(none)"]))
            say("  evening thoughts: " + "\n         ".join(R["thoughts"] or ["(none)"]))
            say("  passing thoughts: " + "\n         ".join(R["muses"] or ["(none)"]))
            if R["chronicle"]: say("  the chronicle: " + R["chronicle"])
            for name, secs, text, raw in R["thinking"]: say(f"  thinking first, {name}'s plan after {secs:.1f} s ({raw} characters with its thinking): {text}")
        except tiiny.Unavailable as e:
            say(f"\n=== {short}: could not be asked: {e}")
        finally:
            gave = sched.close()
            rec.close()
            time.sleep(3)
            left = [m for m in dev.running()[0] if m in mine]
            if left:                                 # (something of the Tiiny's own was working with it at that moment: when that is over, it goes too)
                free_again()
                for m in left:
                    if m not in dev.in_use():
                        dev.unload(m); gave.append(m)
                time.sleep(3)
            say(f"  (unloaded: {[m.split('/')[-1] for m in gave]})")
    if table:
        say("\n\n=== side by side ===")
        say(f"{'model':<34} {'NPU':>4} {'a talk':>7} {'1st line':>8} {'a line':>7} {'tok/s':>6} {'a plan':>7} {'lines':>6}  not said")
        for r in table:
            say(f"{r['model']:<34} {r['share']:>3.0f}% {r['talk']:>6.1f}s {r['first']:>7.1f}s {r['a_line']:>6.1f}s {r['rate']:>6.0f} {r['plan']:>6.1f}s {r['lines']:>6}  {sum(r['not_said'].values())} {r['not_said'] or ''}")
        for i in range(TALKS):
            heads = [results[m]["talks"][i] for m in models if m in results and len(results[m]["talks"]) > i]
            if not heads: continue
            say(f"\n--- scene {i + 1}: {heads[0]['who']} ---")
            for m in models:
                if m in results and len(results[m]["talks"]) > i:
                    t = results[m]["talks"][i]
                    say(f"  {m.split('/')[-1]} ({t['topic']}; {t['secs']:.1f} s)")
                    for l in t["lines"]: say("      " + l)
                    if t["so"]: say("      So: " + t["so"])
finally:
    time.sleep(2)
    for m in [m for m in dev.running()[0] if m in mine]:      # anything of this run's that is still loaded
        free_again()
        if m not in dev.in_use():
            dev.unload(m)
    time.sleep(2)
    after, _ = dev.running()
    say("\nloaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
    log.close()
    shutil.rmtree(tmp, ignore_errors=True)
