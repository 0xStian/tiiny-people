"""What a painting costs a town that goes on meanwhile (planned for version 7.3), measured on the Tiiny: how fast the
town's decision model and chat model answer on their own, and while the picture model paints; and how long a smaller
picture takes and how large it is. Lists the Tiiny's picture models first. Only the name "Tiiny People" is sent; what
is loaded is given back; the Tiiny is left as found.
usage: paintload.py OUT.txt [PICTURE_MODEL]"""
import os, statistics, sys, threading, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import scheduler, tiiny

out = sys.argv[1]
PAINTER = sys.argv[2] if len(sys.argv) > 2 else "Tongyi-MAI/Z-Image-Turbo"
PROMPT = ("A naive folk painting on a wooden board: a small town of wooden houses by a river, a fire burning in the middle, "
          "dark pines behind it under a grey sky. Simple shapes, thick paint, warm earthy colours.")
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)
before, pending = dev.running()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", dev.others_busy(), flush=True)
if dev.others_busy() or pending:
    sys.exit("the Tiiny is in use: not now")
log = open(out, "w")
def say(*a):
    print(*a, flush=True); print(*a, file=log, flush=True)

for m in dev.models():
    if "image" in str(m.get("type") or "").lower():
        say(f"  picture model? {m['id']:58} type {m.get('type')!s:22} NPU {m.get('npu_usage')}%")

def patiently(fn, most=420):
    t0 = time.time()
    while True:
        try:
            return fn()
        except tiiny.Unavailable as e:
            if e.kind not in ("busy", "loading") or time.time() - t0 > most:
                raise
            time.sleep(4)

mine, sched = set(), None
STATE = "Pell is a small creature in a small town between a forest and the water. It is evening; Pell is hungry and tired, and the store holds food."
Q = {"q": {"type": "choice", "instructions": "What does Pell do next?", "criteria": {"eat": "eat something from the store", "sleep": "go to sleep", "talk": "talk with a neighbour"}}}

def decisions(n):
    took = []
    for _ in range(n):
        t0 = time.time(); sched.decide(STATE, Q, purpose="probe"); took.append(time.time() - t0)
    return took

def a_chat():
    t0 = time.time()
    sched.chat("You write short answers.", "Say in one short sentence what a small creature sees at the edge of a forest.", 40, purpose="probe")
    return time.time() - t0

def paint(w, h, also=None):
    t0 = time.time()
    status, data = dev.call("POST", "/v1/image/generate", dict({"model": PAINTER, "prompt": PROMPT, "width": w, "height": h, "app_id": tiiny.APP}, **(also or {})), timeout=900, raw=True)
    return status, data, time.time() - t0

try:
    sched = scheduler.Scheduler(dev, roles=("decision", "chat"))
    patiently(sched.ready)
    mine.update(m for m in dev.running()[0] if m not in before)
    say("the town's models:", sched.model("decision").split("/")[-1], "and", sched.model("chat").split("/")[-1])
    decisions(2); a_chat()                              # (warm)
    alone = decisions(10)
    chat_alone = [a_chat() for _ in range(3)]
    say(f"alone:            decision median {statistics.median(alone):.2f} s, slowest {max(alone):.2f} s | chat {statistics.median(chat_alone):.1f} s")

    dev.load(PAINTER)
    t0 = time.time()
    while PAINTER not in dev.running()[0] and time.time() - t0 < 300:
        time.sleep(1.5)
    mine.add(PAINTER)
    say(f"{PAINTER.split('/')[-1]} loaded after {time.time() - t0:.0f} s")
    st, data, s_alone = paint(768, 512)
    say(f"a picture alone:  768x512 in {s_alone:.1f} s, status {st}, {len(data) // 1024} KB")

    got = {}
    th = threading.Thread(target=lambda: got.update(r=paint(768, 512)))
    th.start(); time.sleep(2)
    during, chat_during = [], []
    while th.is_alive():
        during += decisions(1)
        if len(during) % 3 == 0 and th.is_alive():
            chat_during.append(a_chat())
    th.join()
    st, data, s_busy = got["r"]
    say(f"while painting:   decisions took {[round(x, 1) for x in during]} s | chats took {[round(x, 1) for x in chat_during]} s | the picture took {s_busy:.1f} s, status {st}")

    st, data, s_small = paint(512, 336)
    say(f"a smaller one:    512x336 in {s_small:.1f} s, status {st}, {len(data) // 1024} KB, starts {data[:4]!r}")
    st, data, s_steps = paint(768, 512, {"steps": 4})
    say(f"with steps 4:     768x512 in {s_steps:.1f} s, status {st}, {len(data) // 1024} KB")
finally:
    for mid in sorted(mine):
        try:
            dev.unload(mid)
        except Exception as e:
            print("could not unload", mid, e)
    time.sleep(3)
    after = dev.running()[0]
    say(f"(unloaded: {[m.split('/')[-1] for m in sorted(mine)]})\nloaded after: {[m.split('/')[-1] for m in after]} | as found: {sorted(after) == sorted(before)}")
