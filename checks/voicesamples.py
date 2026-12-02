"""Samples of the voices a town keeps, made on the real Tiiny: three inhabitants of a recorded world (a copy), their
own lines, each in the voice the town gives it; and one of them as a child and as an elder. Only the voice model is
loaded, and unloaded again.   usage: voicesamples.py WORLD.db OUT"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.dont_write_bytecode = True
from town import record, scheduler, society, tiiny, bots as botlib
path, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
dev = tiiny.Device()
before, pend = dev.running()
if dev.others_busy() or pend: sys.exit("the Tiiny is in use")
rec = record.Record(path)
state, rules = rec.latest(), rec.rules()
sched = scheduler.Scheduler(dev, roles=("decision", "voice"))      # (roles are named; only the voice is made ready)
sched.roles = ("voice",)
t = society.Thoughts(sched, rec, seed=3, sync=True)
try:
    for _ in range(40):
        try: sched.ready()
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
        if "voice" in sched.have: break
        time.sleep(2)
    mid = sched.model("voice")
    print("voice model:", mid, "| how:", sched.voice_mode())
    for bid in state["bots"]:
        rec.drop_voice(bid)                          # the town's own choice, made anew with this version's steps
    says = {}
    for e in rec.events(0, state["tick"], kinds=["say"], limit=2000):
        if len(e["text"].split()) >= 5:
            says.setdefault(e["bot"], []).append(e["text"])
    who = sorted(says, key=lambda b: -len(says[b]))[:3]
    everyone = {b: t.voice(b, society.voice_how(state["bots"][b], botlib.stage(state["bots"][b], state["tick"], rules))) for b in sorted(state["bots"])}
    print("the town's voices:", {state["bots"][b]["name"]: (v["name"], v["rate"]) for b, v in everyone.items()})
    with open(os.path.join(out, "lines.txt"), "w") as f:
        f.write("Who\tVoice (one of the model's ten), and how fast it is played\tSeconds to make\tWhat it says\n")
        for bid in who:
            name, v = state["bots"][bid]["name"], everyone[bid]
            picks = says[bid][:: max(1, len(says[bid]) // 4)][:4]
            for i, text in enumerate(picks):
                t0 = time.time()
                data = sched.speak(text, v, bid)
                open(os.path.join(out, f"{name}-{i + 1}.wav"), "wb").write(data)
                f.write(f"{name}-{i + 1}.wav\t{v['name']} x {v['rate']}\t{time.time() - t0:.1f}\t{text}\n")
        bid = who[0]
        name = state["bots"][bid]["name"]
        for stage in ("child", "elder"):
            v = t.voice(bid, society.voice_how(state["bots"][bid], stage))
            data = sched.speak(society.SAMPLE, v, bid)
            open(os.path.join(out, f"{name}-as-{'a-child' if stage == 'child' else 'an-elder'}.wav"), "wb").write(data)
            f.write(f"{name}-as-{'a-child' if stage == 'child' else 'an-elder'}.wav\t{v['name']} x {v['rate']}\t\t{society.SAMPLE}\n")
    print(open(os.path.join(out, "lines.txt")).read())
finally:
    print("unloaded:", sched.close()); rec.close(); time.sleep(2)
    print("as found:", sorted(dev.running()[0]) == sorted(before))
