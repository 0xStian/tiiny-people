"""The town painted on the Tiiny (planned for version 7.3), measured before it is built: for a few inhabitants of one
recorded town (a copy: the file is only read), the chat model says how that one would paint the town, and the Tiiny's
picture model paints it. Noted: the words, the seconds each took, the share of the NPU, and the pictures themselves
(saved beside OUT.txt). Only the name "Tiiny People" is sent; what is loaded is given back; the Tiiny is left as found.
usage: paintprobe.py WORLD.db OUT.txt [PICTURE_MODEL]"""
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
    """Do it; when the Tiiny is at work for someone else or still loading, wait and try again, as a town does."""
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

sched = rec = None
try:
    path = os.path.join(tmp, "town.db")
    shutil.copy(src, path)
    rec = record.Record(path)
    rec.engine_changed(host.RULES); rec.completed(host.RULES)
    rules = rec.rules()
    day = rules["day"]
    last = rec.last_tick()
    at = (last // day) * day + 600                                           # ten in the morning of the latest day this town has had
    if at > last: at -= day
    state = rec.state_at(at)
    host.new_land(rec, state)
    rec.tick = state["tick"]
    rules["since"] = dict(rules.get("since") or {}, watcher=0, laws=0, works=0, offices=0, greater=0, hard=0, ills=0, calamities=0, kin=0)       # (what 7.2 adds is known at that moment too)
    state["hard"] = "some"
    W = rules["watcher"]
    sched = scheduler.Scheduler(dev, roles=("chat",))
    sched.meter = rec.note
    T = society.Thoughts(sched, rec, seed=11, sync=True)
    T._voiced = lambda *a, **k: {}
    asked = []                                   # every request: (role, purpose, seconds)
    decide, chat = sched.decide, sched.chat
    def timed_decide(state_, questions, timeout=60, purpose="choice", bot=""):
        t0 = time.time(); r = patiently(lambda: decide(state_, questions, timeout, purpose=purpose, bot=bot)); asked.append(("decision", purpose, time.time() - t0)); return r
    def timed_chat(system, user, max_tokens=60, thinking=False, purpose="", bot="", **kw):
        t0 = time.time(); r = patiently(lambda: chat(system, user, max_tokens, thinking, purpose=purpose, bot=bot, **kw)); asked.append(("chat", purpose, time.time() - t0)); return r
    sched.decide, sched.chat = timed_decide, timed_chat
    t0 = time.time()
    patiently(sched.ready)
    mine.update(m for m in dev.running()[0] if m not in before)
    say(f"the town: {state['name']}, day {state['tick'] // day + 1}, {len(state['bots'])} inhabitants, {engine.age_name(state, rules)}; models ready after {time.time() - t0:.0f} s: "
        f"{ {r: sched.model(r).split('/')[-1] for r in ('decision', 'chat')} }")
    T._look(state, rules, [])
    grown = [b for b in engine.grown(state, rules) if not (b["task"] and b["task"]["kind"] == "rest")]
    names = {b["id"]: b["name"] for b in state["bots"].values()}
    for b in state["bots"].values():             # everyone has a moment to choose in: awake, fed, with nothing to do
        b.update(task=None, hunger=min(b["hunger"], 30.0), energy=max(b["energy"], 70.0))
        b.pop("pause", None)

    import base64
    PAINTER = sys.argv[3] if len(sys.argv) > 3 else "Tongyi-MAI/Z-Image-Turbo"
    DESCRIBE = ("\n\nIt is the end of the {season}. {name} paints a picture of {town} on a board, with the colours {he} has made from berries, clay and soot.{view} "
                "What is in the picture? Two sentences in {his} own manner: what {he} paints, from where it is seen, and what is in the middle of it. No names.")
    WORDS = {"lighthouse": "a lighthouse at the water's edge", "mill": "a mill with a bakery", "school": "a school", "bathhouse": "a bathhouse at the hot spring",
             "monument": "a stone monument", "shrine": "a shrine", "bridge": "a bridge over the water", "meeting_place": "a meeting place with a fire", "well": "a well",
             "healer": "a healer's hut", "smithy": "a smithy", "kiln": "a kiln", "weaver": "a weaver's hut", "workshop": "a workshop", "pen": "a sheep pen", "store": "a store"}
    def view(state, rules):
        """What stands in the town, as someone would list it who paints it: the great works first, then the wall, then the rest."""
        kinds = collections.Counter(b["kind"] for b in state["buildings"].values() if b["done"])
        out = [WORDS[k] for k in ("lighthouse", "mill", "school", "bathhouse") if kinds.get(k)]
        if (state.get("wall") or {}).get("closed"):
            out.append("a wall with gates and towers round it")
        homes = kinds.get("house", 0) + kinds.get("shelter", 0)
        out += [WORDS[k] for k in ("monument", "shrine", "bridge") if kinds.get(k)]
        out += ([f"{'many' if homes > 8 else 'a few'} houses with roofs of thatch"] if homes else []) + (["fields"] if kinds.get("field") else [])
        out += [WORDS[k] for k in ("meeting_place", "well", "healer", "smithy", "kiln", "weaver", "pen") if kinds.get(k)]
        return f" What stands in the town: {', '.join(out[:9])}." if out else ""
    STYLE = "A naive folk painting on a wooden board: {what} Simple shapes, thick paint, warm earthy colours."       # (with "painted by a small creature with a brush", the brush was in three of four, once in a hand)
    t0 = time.time()
    dev.load(PAINTER)
    while PAINTER not in dev.running()[0] and time.time() - t0 < 300:
        time.sleep(3)
    mine.update(m for m in dev.running()[0] if m not in before)
    say(f"the picture model {PAINTER.split('/')[-1]} loaded after {time.time() - t0:.0f} s; loaded now: {[m.split('/')[-1] for m in dev.running()[0]]}")
    season = engine.clock(state, rules)["season"]
    for i, b in enumerate(grown[:4]):
        t1 = time.time()
        if i == 0:
            say("   view:", view(state, rules))
        words = T._chat(T._sit(state, rules, b["id"]) + DESCRIBE.format(season=season, name=b["name"], town=state["name"], view=view(state, rules), **botlib.pro(b)), 90, sentences=2, purpose="paint", bot=b["id"])
        said = time.time() - t1
        prompt = STYLE.format(what=words.strip())
        t2 = time.time()
        status, data = dev.call("POST", "/v1/image/generate", {"model": PAINTER, "prompt": prompt, "width": 576, "height": 384, "app_id": tiiny.APP}, timeout=900, raw=True)
        took = time.time() - t2
        ok = 200 <= status < 300 and (data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff" or data[:4] == b"RIFF")
        if not ok and data[:1] == b"{":
            try:
                j = json.loads(data)
                for key in ("image", "b64_json", "data"):
                    v = j.get(key)
                    if isinstance(v, list) and v: v = v[0].get("b64_json") if isinstance(v[0], dict) else v[0]
                    if isinstance(v, str):
                        data = base64.b64decode(v.split(",", 1)[-1]); ok = True; break
            except Exception:
                pass
        path = os.path.splitext(out)[0] + f"-{i + 1}.png"
        if ok:
            open(path, "wb").write(data)
        say(f"  {b['name']:9} words {said:.1f} s | picture {took:.1f} s, {status}, {len(data) // 1024} KB {'saved' if ok else 'NOT a picture: ' + data[:200].decode('utf-8', 'replace')}")
        say(f"     “{words.strip()}”")

    by = collections.defaultdict(list)
    for role, purpose, secs in asked:
        by[(role, purpose)].append(secs)
    say("\n=== how long the Tiiny took (seconds a request: median, the slowest; how many)")
    for (role, purpose), secs in sorted(by.items()):
        secs.sort()
        say(f"  {role:8} {purpose:8} {secs[len(secs) // 2]:.2f}  {secs[-1]:.2f}  ({len(secs)})")
except tiiny.Unavailable as e:
    say(f"\ncould not be asked: {e}")
finally:
    gave = sched.close() if sched else []
    if rec: rec.close()
    time.sleep(3)
    left = [m for m in dev.running()[0] if m in mine]
    if left:                                     # (something of the Tiiny's own was working with it at that moment: when that is over, it goes too)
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
