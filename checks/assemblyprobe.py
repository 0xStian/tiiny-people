"""The assembly on the real Tiiny, for the inhabitants of a recorded world (a copy), without running it:
  1. the bell has rung: what does the decision model have each of them do? (as they are; very hungry; worn out)
  2. the assembly, put into words N times: the proposal, the votes, what a few call out, each on the side its vote put
     it on. Whether a line really is for or against what it should be is asked of the decision model, and shown to read.
Only the name "Tiiny People" is sent; what this loads it unloads again.
usage: assemblyprobe.py WORLD.db [N]"""
import sys, time, collections, shutil, os, tempfile, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, scheduler, society, tiiny

src, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6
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
host.she_and_he(rec, state)
rule = rules["assembly"]
sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
sched.meter = rec.note
t = society.Thoughts(sched, rec, seed=13, sync=True)
t0 = time.time()
try:
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - t0:.0f} s: {sched.status()['models']}", flush=True)
    bots = state["bots"]
    ids = sorted(bots, key=lambda k: int(k[1:]))
    names = {k: b["name"] for k, b in bots.items()}
    # an evening with a meeting place, a minute before the bell; everyone awake and free
    day = rules["day"]
    state["tick"] = (state["tick"] // day + 1) * day + rule["at"] - 1
    cx, cy = state["center"]
    if not any(b["kind"] == "meeting_place" and b["done"] for b in state["buildings"].values()):
        spot = engine._site_for(state, rules, "meeting_place") or [cx + 3, cy]
        state["buildings"]["h900"] = {"id": "h900", "kind": "meeting_place", "pos": spot, "done": True, "progress": 999.0, "by": ids[0], "since": 0, "name": "", "touched": state["tick"]}
    for b in bots.values():
        b.update(task=None, pause=0, hunger=min(b["hunger"], 30.0), energy=max(b["energy"], 70.0))
    rec.tick = state["tick"]
    engine._memo.clear()
    rung = [e for e in engine.step(state, rules) if e["k"] == "bell"]
    print("the bell:", rung, "| sky:", engine.weather(state, rules)["sky"])
    assert rung, "no bell"
    mind = minds.OnTiiny(sched, seed=5)
    # -- 1. what the decision model has them do when the bell has rung
    print("\n== 1. The bell has rung. What does each one do? (the odds the decision model gives, the likeliest first)")
    def asked(label, change):
        went, odds_of, first = 0, [], 0
        for bid in ids:
            keep = dict(bots[bid])
            bots[bid].update(change(bots[bid]))
            groups = minds.kinds(engine.options(state, rules, bid))
            text = minds.situation(state, rules, bid, "")
            odds = mind._ask(text, minds.QUESTION.format(name=names[bid], **botlib.pro(bots[bid])), {g: minds.kind_text(g, groups[g], bots[bid]) for g in groups}, "choice", bid)
            top = sorted(odds.items(), key=lambda kv: -kv[1])[:3]
            odds_of.append(odds.get("attend", 0.0)); first += top[0][0] == "attend"
            print(f"   [{label}] {botlib.called(bots[bid]):16} attend {odds.get('attend', 0):.2f} | " + ", ".join(f"{k} {v:.2f}" for k, v in top))
            bots[bid].clear(); bots[bid].update(keep)
        print(f"   [{label}] going is the likeliest choice for {first} of {len(ids)}; its odds on average {sum(odds_of) / len(odds_of):.2f}\n")
    asked("as they are", lambda b: {})
    asked("very hungry, nothing to eat", lambda b: {"hunger": 72.0, "pack": {k: v for k, v in b["pack"].items() if k != "food"}})
    asked("worn out", lambda b: {"energy": 11.0})
    told = minds.situation(state, rules, ids[0], "")
    print("   what the model is told, for one of them:\n   " + told[:1500] + "\n")
    # -- 2. the assembly in words
    print("== 2. The assembly, put into words")
    stance = {"type": "choice", "instructions": "What does the speaker say about the proposed custom?",
              "criteria": {"for": "the speaker is for the custom", "against": "the speaker is against the custom", "unclear": "it cannot be told from these words"}}
    tally = collections.Counter()
    times = []
    t._look(state, rules, [])
    t._voiced = lambda *a: {}
    chat, written = sched.chat, []
    def watched(system, user, tokens=60, thinking=False, purpose="", bot="", on_text=None, stop=None):       # what the model wrote for the answers, as it wrote it
        out = chat(system, user, tokens, thinking=thinking, purpose=purpose, bot=bot, on_text=on_text, stop=stop)
        if purpose == "debate":
            written.append((user.split("answer, loudly, so that all can hear.")[1].split("\n")[0].strip(), out))
        return out
    sched.chat = watched
    fit, refused = t._fit, []
    def fitting(who, to, text, heard=(), plan="", vec=None):
        why = fit(who, to, text, heard, plan, vec)
        if why: refused.append((why, text))
        return why
    t._fit = fitting
    for run in range(n):
        s = json.loads(json.dumps(state))
        for bid in ids:
            if engine.free(s["bots"][bid]):
                engine.command(s, rules, {"bot": bid, "intent": "attend"})
        opened = None
        for _ in range(rule["wait"] + 5):
            got = [e for e in engine.step(s, rules) if e["k"] == "assembly"]
            if got:
                opened = got[0]; break
        if not opened:
            print("   (it did not open)"); continue
        t.done.clear(); t.jobs.clear()
        start = time.time()
        t._assemble(s, rules, opened)
        job = t.jobs[0][2]
        t._work_through()
        took = time.time() - start
        says = [c for c in t.done if "say" in c]
        count = next((c for c in t.done if "custom" in c), None)
        print(f"\n[{run + 1}] {len(opened['there'])} there, {len(opened['away'])} away; {botlib.called(s['bots'][job['bot']])} has the word; written in {took:.1f} s")
        if not count:
            print("   (nothing was proposed: " + (says[0]["say"] if says else "no sentence that begins with “We”") + ")"); tally["no proposal"] += 1; continue
        print(f"   {names[says[0]['bot']]} proposes: {says[0]['say']}")
        print(f"   for: {', '.join(names[v] for v in count['yes'])} | against: {', '.join(names[v] for v in count['no']) or 'nobody'}")
        for c in says[1:]:
            side = "for" if c["bot"] in count["yes"] else "against"
            seen = sched.decide(f"The town's assembly. {names[job['bot']]} has proposed a custom for everyone: “{count['custom']}” {names[c['bot']]} answers loudly: “{c['say']}”", {"q": stance}, purpose="probe", bot=c["bot"])["q"]
            read = max(seen, key=seen.get)
            tally["lines"] += 1; tally["on its side" if read == side else "unclear" if read == "unclear" else "on the other side"] += 1
            print(f"   {names[c['bot']]} ({side}): {c['say']}      [read as {read} {seen[read]:.2f}]")
        for told, out in written:
            print(f"      (told: {told})")
            print("      (as written: " + " / ".join(l for l in str(out).strip().splitlines() if l.strip()) + ")")
        for why, text in refused:
            print(f"      (not said, {why}: {text})")
        del refused[:], written[:]
        tally["proposals"] += 1; tally["kept"] += len(count["yes"]) > len(count["no"]); tally["answers"] += len(says) - 1
        times.append(took)
        if len(count["yes"]) > len(count["no"]):
            state["customs"].append(count["custom"])        # the town has that one now: the next proposal has to be another
    print("\n", dict(tally), f"| an assembly's words took {sum(times) / max(1, len(times)):.1f} s on average (longest {max(times or [0]):.1f})")
    u = rec.used()
    print(" asked:", [(r["purpose"], r["n"], round(r["seconds"], 1), r["written"]) for r in u])
finally:
    print("\nat work on the Tiiny just now:", dev.in_use())
    gave = sched.close()
    rec.close()
    shutil.rmtree(tmp, ignore_errors=True)
    time.sleep(2)
    after, _ = dev.running()
    print("unloaded:", [m.split("/")[-1] for m in gave], "| loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
