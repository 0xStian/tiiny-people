"""Being one of them on the real Tiiny (version 6.4): a copy of a world that already exists is run for a few minutes
at its own speed, and one of its inhabitants is led the way the page leads it. Taken by the hand; when it has
nothing to do, sent to talk with the neighbour the world offers first; when the two stand together, two lines are
"typed" for it, and the other's answers are waited for; the talk is ended, and the inhabitant handed back.
Said at the end: how long the other took to answer a typed line beside the running town, whether the decision model
was asked to choose for the led one meanwhile (it must not be), how fast the town went while the led one waited, and
whether the minds chose for it again afterwards. The lines themselves go to OUT/talk.txt (they name the world's
inhabitants: for whoever owns the world). Only the name "Tiiny People" is sent; the town gives its models back.
usage: realplay.py OUT MINUTES WORLD.db|WORLD.terrarium|WORLD.tiinypeople [CHAT_MODEL]"""
import collections, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.error, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
out, minutes, src = sys.argv[1], float(sys.argv[2]), sys.argv[3]
CHAT = sys.argv[4] if len(sys.argv) > 4 else ""
PORT = 18869
os.makedirs(out, exist_ok=True)
CFG = os.environ.get("TIINY_CONFIG")                   # (a stand-in's, to try the script itself)
dev = tiiny.Device(CFG or tiiny.CONFIG)
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| others at work:", busy, flush=True)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
with socket.socket() as probe:
    if probe.connect_ex(("127.0.0.1", PORT)) == 0:
        sys.exit(f"something already answers on port {PORT}: an earlier town of this script is still running")
wid = os.path.splitext(os.path.basename(src))[0].split("-day")[0]
data = f"{out}/tw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
shutil.copy(src, f"{data}/{wid}.db")
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", wid, "--port", str(PORT), "--data", data, "--no-browser"] + (["--chat-model", CHAT] if CHAT else []) + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/play-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
def post(p, body, timeout=60):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        with e: return dict(json.loads(e.read() or b"{}"), status=e.code)
names_now = lambda frame, bid: next((b["name"] for b in frame["bots"] if b["id"] == bid), bid)
t0 = time.time()
stamp = lambda: f"{int(time.time() - t0) // 60:3d}:{int(time.time() - t0) % 60:02d}"
clock = lambda t: f"day {t // 1440 + 1} {t % 1440 // 60:02d}:{t % 60:02d}"
start = began = None
seen = []
try:
    for _ in range(240):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if srv.poll() is not None:
        sys.exit("the town did not start: " + open(f"{out}/play-server.log").read()[-400:])
    w = get("/api/world")
    start = w["last"]
    print(f"  {stamp()}  opened: {w['name']}, {clock(start)}; models: {(w.get('tiiny') or {}).get('models')}", flush=True)
    LINES = ["Good morning. What are you working on today?", "Is there anything the town still needs before winter?"]
    notes = open(f"{out}/talk.txt", "w")
    led, phase, took, typed, waited, asked = "", "wait", [], 0, [], True
    marks = {}
    while time.time() - t0 < minutes * 60:
        time.sleep(1.0)
        try:
            w = get("/api/world")
            if w.get("paused"):
                continue
            if began is None: began = (time.time(), w["last"])
            if phase == "wait" and time.time() - began[0] > 45:
                frame = get("/api/frame")
                led = next(b["id"] for b in frame["bots"] if b.get("stage", "adult") != "child")
                print(f"  {stamp()}  {clock(w['last'])}: taking one of them by the hand:", post("/api/play", {"bot": led}), flush=True)
                marks["taken"] = (time.time(), w["last"]); phase = "free"
            elif phase == "free":
                d = get(f"/api/options?bot={led}")
                if d.get("free") and d.get("led") == led:
                    waited.append(w["seconds_per_tick"])
                    talk = next((o for o in d["options"] if o["id"].startswith("talk:")), None)
                    if talk and len(waited) >= 4:                  # (a few looks at the town's pace while it waits, then the choice)
                        print(f"  {stamp()}  {clock(w['last'])}: it has nothing to do; the town goes at {sorted(waited)[len(waited) // 2]} s a world minute meanwhile; chosen: {talk['id'].split(':')[0]} with a neighbour", flush=True)
                        post("/api/play", {"bot": led, "intent": talk["id"]}); phase = "walk"; marks["chosen"] = time.time()
            elif phase == "walk":
                d = get(f"/api/options?bot={led}")
                if d.get("hand"):
                    print(f"  {stamp()}  {clock(w['last'])}: they stand together after {time.time() - marks['chosen']:.0f} s: the talk is ours to say", flush=True); phase = "say"
                elif d.get("free") and time.time() - marks["chosen"] > 20:
                    phase = "free"                             # (the neighbour had gone, or the world refused: once more)
            elif phase == "say":
                d = get(f"/api/options?bot={led}")
                h = d.get("hand")
                if not h:
                    print(f"  {stamp()}  {clock(w['last'])}: the talk is over", flush=True); phase = "back"
                elif not h["waiting"] and typed < len(LINES) and len(h["lines"]) % 2 == 0:
                    sent = time.time(); print("    ", post("/api/play", {"bot": led, "say": LINES[typed]}), flush=True); typed += 1
                    while time.time() - sent < 90:
                        time.sleep(0.5)
                        h2 = (get(f"/api/options?bot={led}").get("hand") or {})
                        if h2 and not h2.get("waiting") and len(h2.get("lines", [])) % 2 == 0 and len(h2["lines"]) >= 2 * typed:
                            took.append(time.time() - sent)
                            print(f"  {stamp()}  line {typed}: answered after {took[-1]:.1f} s", flush=True)
                            print(f"{names_now(get('/api/frame'), h2['lines'][-2][0])}: {h2['lines'][-2][1]}\n{names_now(get('/api/frame'), h2['lines'][-1][0])}: {h2['lines'][-1][1]}\n", file=notes, flush=True)
                            break
                    else:
                        print(f"  {stamp()}  line {typed}: no answer within 90 s", flush=True)
                elif typed >= len(LINES) and not h["waiting"]:
                    post("/api/play", {"bot": led, "end": True}); phase = "back"
            elif phase == "back":
                marks["back"] = (time.time(), w["last"])
                print(f"  {stamp()}  {clock(w['last'])}: handed back:", post("/api/play", {"bot": ""}), flush=True); phase = "done"
        except Exception as e:
            print(f"  {stamp()}  (no answer from the town: {str(e)[:100]})", flush=True)
    w = get("/api/world"); ended = (time.time(), w["last"])
    names = {b["id"]: b["name"] for b in get("/api/frame")["bots"]}
finally:
    try: print("\nat work on the Tiiny just now:", dev.in_use(), flush=True)
    except Exception as e: print("(could not ask who is at work:", str(e)[:100], ")")
    if srv.poll() is None:
        srv.send_signal(signal.SIGINT)
        try: srv.wait(240)
        except Exception: print("the town did not stop in four minutes: stopped by force"); srv.kill()
    time.sleep(3)
    after = None
    for attempt in range(40):                          # (the Tiiny may not answer at once: this computer may have slept while the town ran. Asked again for two minutes)
        try:
            after, _ = dev.running(); break
        except Exception as e:
            if attempt == 0: print("(the Tiiny does not answer yet:", str(e)[:100], ": asking again for a while)", flush=True)
            time.sleep(3)
    if after is None:
        print("THE TIINY DID NOT ANSWER: what this town loaded may still be loaded there. Look again, and unload it.", flush=True)
    else:
        left = [m for m in after if m not in before]
        if left:
            time.sleep(5)
            busy = dev.in_use()
            for m in left:
                if m not in busy and not dev.others_busy():
                    try: dev.unload(m); print("  (given back here:", m.split("/")[-1], ")", flush=True)
                    except Exception as e: print("  (could not unload", m, e, ")", flush=True)
            time.sleep(3)
            after, _ = dev.running()
        print("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before), flush=True)

if start is not None and led:
    import sqlite3
    db = sqlite3.connect(f"file:{data}/{wid}.db?mode=ro", uri=True)
    t_a, t_b = marks.get("taken", (0, start))[1], marks.get("back", (0, ended[1]))[1]
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events WHERE tick >= ? ORDER BY n", (start,))]
    mine = [e for e in ev if e.get("bot") == led]
    print(f"\n== from {clock(start)} to {clock(ended[1])}: one of them led from {clock(t_a)} to {clock(t_b)}")
    print(f"   in the record: {[(e['what']) for e in ev if e['k'] == 'led']}; its choices while led: {[(e['intent'].split(':')[0], e.get('model')) for e in mine if e['k'] == 'choose' and t_a <= e['t'] <= t_b]}")
    asked_for = db.execute("SELECT COUNT(*) FROM asks WHERE bot = ? AND purpose IN ('choice', 'which') AND tick > ? AND tick < ?", (led, t_a + 1, t_b)).fetchone()[0]
    others = db.execute("SELECT COUNT(*) FROM asks WHERE purpose = 'choice' AND tick > ? AND tick < ?", (t_a + 1, t_b)).fetchone()[0]
    print(f"   the decision model was asked to choose for it while it was led: {asked_for} times (and {others} times for the others)")
    if took:
        print(f"   the other answered a typed line after {sorted(took)[len(took) // 2]:.1f} s at the median ({min(took):.1f} to {max(took):.1f}; {len(took)} lines), beside the running town")
    said = [e for e in ev if e["k"] == "say" and led in (e.get("bot"), e.get("to")) and t_a <= e["t"] <= t_b + 30]
    print(f"   lines of that talk in the record: {[(('yours' if e.get('model') == 'you' else e.get('model')), len(e['text'])) for e in said]}; what it did to the two: {[e.get('by') for e in ev if e['k'] == 'bond' and led in (e.get('bot'), e.get('other')) and e['t'] >= t_a][:1]}")
    if waited:
        print(f"   while it waited for a choice the town went at {sorted(waited)[len(waited) // 2]} s a world minute (the usual speed is 2.0; this town's own is {w.get('pace')})")
    after = [e for e in mine if e["k"] == "choose" and e["t"] > t_b]
    print(f"   after it was handed back the minds chose for it again: {bool(after)} ({[(e['intent'].split(':')[0], e.get('model')) for e in after[:2]]})")
    log = open(f"{out}/play-server.log").read()
    print("   errors in the town's own log:", log.count("Traceback"))
    db.close()
