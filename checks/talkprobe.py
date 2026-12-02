"""Talks written on the real Tiiny for the inhabitants of a recorded world, without running that world: pairs meet
(in memory), and the thought layer writes their talk as it would in a town. Shows every scene with its subject,
what came of it and how long it took. Only the name "Tiiny People" is sent; what this loads it unloads again.
usage: talkprobe.py WORLD.db [SCENES] [TICK] [CHAT-MODEL]     (WORLD.db: a copy; a few memories are added to it)"""
import os
import sys, json, time, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
from town import engine, minds, record, scheduler, society, tiiny

path, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 12
at = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].isdigit() else None
model = sys.argv[4] if len(sys.argv) > 4 else ""
dev = tiiny.Device()
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", busy)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
rec = record.Record(path)
rec.engine_changed()
state, rules = (rec.state_at(at) if at else rec.latest()), rec.rules()
rec.tick = state["tick"]
sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"), models={"chat": model} if model else None)
sched.meter = rec.note
t = society.Thoughts(sched, rec, seed=11, sync=True)
t0 = time.time()
try:
    while True:                                    # the models load one after the other
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - t0:.0f} s: {sched.status()['models']}", flush=True)
    names = {k: b["name"] for k, b in state["bots"].items()}
    ids = sorted(state["bots"])
    pairs = [(a, b) for a in ids for b in ids if a != b]
    rng = engine.Rng(5)
    stamps, guard = [], collections.Counter()
    fit = t._fit
    def watch(who, to, text, heard=(), plan="", **more):
        why = fit(who, to, text, heard, plan, **more)
        if why: guard[why] += 1; print(f"      (not said, {why}: {text})")
        return why
    t._fit = watch
    voiced = t._voiced
    t._voiced = lambda *a: (stamps.append(time.time()), {})[1]
    t._look(state, rules, [])                      # what was said lately in that world is known to the guards
    stats = collections.Counter()
    first, total, words = [], [], []
    for i in range(n):
        a, b = pairs[rng.next() % len(pairs)]
        del stamps[:]
        t.done.clear(); t.busy.clear()
        start = time.time()
        t._talk(state, rules, {"a": a, "b": b})
        job = t.jobs[0][2]
        t._work_through()
        took = time.time() - start
        says = [c for c in t.done if "say" in c]
        bond = next((c for c in t.done if "bond" in c), None)
        topic = says[0].get("topic") if says else job["topic"]
        print(f"\n[{i + 1}] {names[a]} walks up to {names[b]} — {topic} ({job['rel_ab']} / {job['rel_ba']}); {took:.1f} s" + (f", first line after {stamps[0] - start:.1f} s" if stamps else ""))
        for c in says:
            print(f"   {names[c['bot']]}: {c['say']}")
            words.append(len(c["say"].split()))
        if bond: print(f"   So: {bond['why'] or '(nothing)'}   [closer or apart: {bond['by']:+.2f}]")
        stats["scenes"] += 1; stats["lines"] += len(says); stats["with words"] += bool(says); stats["two or more"] += len(says) >= 2; stats["with outcome"] += bool(bond and bond["why"])
        if stamps: first.append(stamps[0] - start)
        total.append(took)
    print("\n", dict(stats), "| not said:", dict(guard))
    if first:
        print(f" first line after {sum(first) / len(first):.1f} s on average (longest {max(first):.1f}); a whole talk {sum(total) / len(total):.1f} s; {sum(words) / max(1, len(words)):.1f} words a line")
    u = rec.used()
    print(" asked:", [(r["purpose"], r["n"], r["seconds"], r["written"]) for r in u if r["purpose"] in ("talk", "judge", "alike", "memory")])
finally:
    gave = sched.close()
    rec.close()
    time.sleep(2)
    after, _ = dev.running()
    print("\nunloaded:", [m.split("/")[-1] for m in gave], "| loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
