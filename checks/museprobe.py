"""Passing thoughts, tried on the real Tiiny with the inhabitants of a recorded world (a copy; nothing runs): each is
put to a handful of doings, the thought layer picks what the thought turns on and asks the chat model, as in a town
where someone follows that inhabitant. Shows every thought with what it turned on, whether it was kept, and how long
it took; then counts. Only the name "Tiiny People" is sent; what this loads it unloads again.
usage: museprobe.py WORLD.db [THOUGHTS-PER-INHABITANT] [INHABITANTS]"""
import os
import sys, time, collections, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
from town import engine, minds, record, scheduler, society, tiiny

path, per = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6
few = int(sys.argv[3]) if len(sys.argv) > 3 else 8
dev = tiiny.Device()
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", busy)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
rec = record.Record(path)
rec.engine_changed()
state, rules = rec.latest(), rec.rules()
rec.tick = state["tick"]
sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
sched.roles = ("chat", "embedding")                 # (no choices are made here)
sched.meter = rec.note
t = society.Thoughts(sched, rec, seed=5, sync=True)
names = {k: b["name"] for k, b in state["bots"].items()}
try:
    t0 = time.time()
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - t0:.0f} s: {sched.status()['models']}", flush=True)
    t._look(state, rules, [])                       # what was said lately in that world is known to the guards
    raw = []
    chat = sched.chat
    def watch(system, user, max_tokens=60, thinking=False, purpose="", bot="", on_text=None, stop=None):
        out = chat(system, user, max_tokens, thinking, purpose=purpose, bot=bot, on_text=on_text, stop=stop)
        if purpose == "muse": raw.append(" ".join(str(out).split()))
        return out
    sched.chat = watch
    ids = sorted(state["bots"])[:few]
    site = next((b["id"] for b in state["buildings"].values() if not b["done"]), next(iter(state["buildings"]), ""))
    doings = lambda bid, other: [{"kind": "gather", "arg": "wood", "path": [[1, 1]]}, {"kind": "gather", "arg": "food", "path": []}, {"kind": "help", "arg": site, "path": []},
                                 {"kind": "explore", "arg": "", "path": [[1, 1]]}, {"kind": "store", "arg": site, "path": [[1, 1]]}, {"kind": "rest", "arg": "", "path": [[1, 1]]},
                                 {"kind": "eat", "arg": "", "path": []}, {"kind": "talk", "arg": other, "path": [[1, 1]]}, {"kind": "idle", "arg": "", "path": []}, {"kind": "gather", "arg": "stone", "path": []}]
    took, kept, lost, facets, words = [], collections.defaultdict(list), [], collections.Counter(), []
    for bid in ids:
        other = next(o for o in ids if o != bid)
        print(f"\n== {names[bid]} ({society.botlib.nature(state['bots'][bid])}; it {society.botlib.speech(state['bots'][bid])}) ==")
        for i in range(per):
            task = dict(doings(bid, other)[(i + ids.index(bid)) % 10], left=5, wait=0)
            state["bots"][bid]["task"] = task
            t.jobs.clear(); t.done.clear(); del raw[:]
            t.mused.pop(bid, None)
            state["tick"] += 40
            if task["kind"] == "talk":            # (on its way to someone it has a view of, the page shows that view: no thought is written)
                t.memory.recent = (lambda orig: lambda *a, **k: [] if k.get("kinds") == ["opinion"] else orig(*a, **k))(t.memory.recent)
            t._muse(state, rules, bid)
            job = next((j for _, _, j in t.jobs if j["kind"] == "muse"), None)
            if not job:
                print(f"   (no thought asked for: {minds.now(state, bid)})"); continue
            s0 = time.time()
            t._work_through()
            took.append(time.time() - s0)
            note = next((c["note"] for c in t.done if c.get("kind") == "passing"), None)
            facets[(t.facets.get(bid) or [''])[-1]] += 1
            mark = "  " if note else "✗ "
            print(f"   {mark}[{job['doing']} · {(t.facets.get(bid) or [''])[-1]}] {note or ('RAW: ' + raw[-1] if raw else '(nothing)')}   ({took[-1]:.1f} s)" + (f"   <- {raw[-1]}" if note and raw and raw[-1] != note else ""))
            if note: kept[bid].append(note); words.append(len(note.split()))
            elif raw: lost.append(raw[-1])
    all_kept = [x for xs in kept.values() for x in xs]
    grams = lambda s: {tuple(w[i:i + 4]) for w in [re.findall(r"[a-z’']+", s.lower())] for i in range(len(w) - 3)}
    again = sum(1 for xs in kept.values() for i, x in enumerate(xs) if any(grams(x) & grams(y) for y in xs[:i]))
    town = sum(1 for i, x in enumerate(all_kept) if any(grams(x) & grams(y) for y in all_kept[:i]))
    print(f"\n{len(all_kept)} thoughts kept, {len(lost)} not kept; {sum(took) / max(1, len(took)):.2f} s each on average (longest {max(took or [0]):.1f}); {sum(words) / max(1, len(words)):.1f} words each")
    print(f"begin with “I”: {sum(1 for x in all_kept if re.match(r'^I\\b', x))}; speak to someone (“you”): {sum(1 for x in all_kept if re.search(r'\\byou(r)?\\b', x, re.I))}; "
          f"name another inhabitant: {sum(1 for x in all_kept if any(n in x for n in names.values()))}; use four words in a row of an earlier thought of the same one: {again}, of anyone: {town}")
    print("what they turned on:", dict(facets.most_common()))
    print("not kept:", lost[:12])
    u = rec.used()
    print("asked:", [(r["purpose"], r["n"], r["seconds"], r["read"], r["written"]) for r in u if r["purpose"] in ("muse",)])
finally:
    gave = sched.close()
    rec.close()
    time.sleep(2)
    after, _ = dev.running()
    print("\nunloaded:", [m.split("/")[-1] for m in gave], "| loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
