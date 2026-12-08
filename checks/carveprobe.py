"""Words for the town's stone (version 7.3), asked of everyone who stood at the last assembly of a recorded town (a copy:
the file is only read), the way the town asks; for each answer that carved_line() refuses, asked once more with a
sentence added. Loads only the chat model, gives it back, leaves the Tiiny as found; only the name "Tiiny People" is
sent. usage: carveprobe.py WORLD.db"""
import os, shutil, sys, tempfile, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, record, scheduler, society, tiiny
AGAIN = " Twelve words at the most: only the line itself, as it will stand in the stone."
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
print("loaded before:", before, pending, dev.others_busy(), flush=True)
if dev.others_busy() or pending:
    sys.exit("busy")
tmp = tempfile.mkdtemp(); shutil.copy(sys.argv[1], tmp + "/w.db")
rec = record.Record(tmp + "/w.db")
rules = rec.rules()
meet = next(e for e in reversed(rec.events(0, rec.last_tick(), kinds=["assembly"], limit=5)))
state = rec.state_at(meet["t"] + 2)
there = [state["bots"][b] for b in meet["there"] if b in state["bots"]]
sched = scheduler.Scheduler(dev, roles=("chat",))
T = society.Thoughts(sched, rec, seed=3, sync=True)
T._look(state, rules, [])
mine = []
try:
    t0 = time.time()
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind not in ("loading", "busy") or time.time() - t0 > 300: raise
            time.sleep(3)
    mine = [m for m in dev.running()[0] if m not in before]
    first = again = 0
    for b in there:
        ask = T._sit(state, rules, b["id"]) + society.CARVE.format(name=b["name"], why=f"{state['name']} was founded", day=1, **botlib.pro(b))
        raw = sched.chat(T._system(), ask, 40, purpose="carve", bot=b["id"])
        line = society.carved_line(society.tidy(raw, 1))
        first += bool(line)
        note = ""
        if not line:
            raw2 = sched.chat(T._system(), ask + AGAIN, 30, purpose="carve", bot=b["id"])
            line = society.carved_line(society.tidy(raw2, 1))
            again += bool(line)
            note = f" | again: {' '.join(raw2.split())!r}"
        print(f"  {b['name']:8} {' '.join(raw.split())!r}{note}\n{'':11}-> {line!r}", flush=True)
    print(f"usable at once: {first} of {len(there)}; of the others, usable when asked again: {again}", flush=True)
finally:
    for m in mine:
        try: dev.unload(m)
        except Exception as e: print("could not unload", m, e)
    time.sleep(3)
    after = dev.running()[0]
    print("loaded after:", after, "| as found:", sorted(after) == sorted(before))
    rec.close(); shutil.rmtree(tmp, ignore_errors=True)
