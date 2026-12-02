"""A town on the real Tiiny, looked at for what version 5.4 adds: meeting them. A copy of a world that already exists
is run at four times the usual speed, with quick nights and without voices. While it runs a dream is sent to one
inhabitant, and four are asked a question each, the way the page does it. At the end, from the world's own file:
the answers and how long each took; what the dreamer planned and chose after the dream; every story told by the
fire (who told it, of which day, to how many); bynames earned; whether a dog came, to whom it took, what it was
named; and what each kind of request cost.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realmeet.py OUT MINUTES WORLD.db|WORLD.terrarium"""
import collections, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
out, minutes, src = sys.argv[1], float(sys.argv[2]), sys.argv[3]
PORT = 18849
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
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", wid, "--port", str(PORT), "--data", data, "--no-browser"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/meet-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
def post(p, body, timeout=60):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        with e: return dict(json.loads(e.read() or b"{}"), status=e.code)
import urllib.error
t0 = time.time()
stamp = lambda: f"{int(time.time() - t0) // 60:3d}:{int(time.time() - t0) % 60:02d}"
clock = lambda t: f"day {t // 1440 + 1} {t % 1440 // 60:02d}:{t % 60:02d}"
QUESTIONS = ["What did you do today?", "Who do you like best in this town, and why?", "What do you make of the town's customs?", "What are you going to do tomorrow?", "What was the best day you remember?"]
DREAM = "You stand on the far shore of the water, and the whole town waves to you."
start, answers, dreamer, sent = None, [], "", None
try:
    for _ in range(240):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if srv.poll() is not None:
        sys.exit("the town did not start: " + open(f"{out}/meet-server.log").read()[-400:])
    w = get("/api/world")
    start = w["last"]
    print(f"  {stamp()}  opened: {w['name']}, {clock(start)}", flush=True)
    try: post("/api/settings", {"voices": False})
    except Exception as e: print("  (voices could not be switched off:", str(e)[:120], ")", flush=True)
    print(f"  {stamp()}  speed:", post("/api/pace", {"pace": 0.5, "quick": True, "auto": False}), flush=True)
    asked_at, last_day = [150, 300, 480, 660, 840], -1
    while time.time() - t0 < minutes * 60:
        time.sleep(4)
        try:
            w = get("/api/world"); frame = get("/api/frame")
        except Exception as e:
            print(f"  {stamp()}  (no answer from the town: {str(e)[:100]})", flush=True); continue
        t, now = w["last"], time.time() - t0
        if t // 1440 != last_day:
            last_day = t // 1440
            print(f"  {stamp()}  {clock(t)}: {len(frame['bots'])} inhabitants; a dog: {[(q.get('owner'), q.get('name')) for q in frame.get('beasts') or [] if q['kind'] == 'dog']}", flush=True)
        up = [b for b in frame["bots"] if b.get("task") != "rest" and b.get("stage") != "child"]
        if not sent and now > 90 and not w.get("paused") and up:           # a dream for whoever is up first
            dreamer = up[0]["id"]
            sent = (t, post("/api/dream", {"bot": dreamer, "text": DREAM}))
            print(f"  {stamp()}  {clock(t)}: a dream is sent to {up[0]['name']}: {sent[1]}", flush=True)
        if asked_at and now > asked_at[0] and not w.get("paused") and up:
            asked_at.pop(0)
            who = up[(len(answers) * 3) % len(up)]
            q = QUESTIONS[len(answers) % len(QUESTIONS)]
            t1 = time.time()
            got = post("/api/answer", {"bot": who["id"], "question": q}, timeout=90)
            answers.append((clock(t), who["name"], q, got.get("text") or got.get("error") or str(got), time.time() - t1))
            print(f"  {stamp()}  {clock(t)}: asked {who['name']}: “{q}” -> ({answers[-1][4]:.1f} s) {answers[-1][3]}", flush=True)
    w = get("/api/world")
    frame = get("/api/frame")
    card = get(f"/api/bot?id={dreamer}&t=live") if dreamer else {}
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

if start is not None:
    db = sqlite3.connect(f"file:{data}/{wid}.db?mode=ro", uri=True)
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events WHERE tick >= ? ORDER BY n", (start,))]
    asks = db.execute("SELECT tick, role, purpose, bot, seconds, prompt, answer FROM asks WHERE tick >= ? ORDER BY n", (start,)).fetchall()
    mem = db.execute("SELECT tick, bot, text FROM memories WHERE tick >= ? AND (text LIKE 'I had a dream%' OR text LIKE 'By the fire%') ORDER BY n", (start,)).fetchall()
    db.close()
    name = {b["id"]: b["name"] for b in frame["bots"]}
    span = w["last"] - start
    print(f"\n== {w['name']}: from {clock(start)} to {clock(w['last'])}: {span / 60:.1f} world hours ({span / 1440:.2f} days) in {minutes:.0f} minutes")
    print("   questions asked and answered (when, whom, the question, the answer, seconds):")
    for a in answers: print(f"     {a[0]} {a[1]}: “{a[2]}” -> {a[3]}  ({a[4]:.1f} s)")
    told = [(t, secs, prompt) for t, role, purpose, bot, secs, prompt, answer in asks if purpose == "answer"]
    print(f"   the chat model was asked for an answer {len(told)} times; what came to mind for the first: {(told[0][2].split('What comes to')[1][:260] if told and 'What comes to' in told[0][2] else '(nothing recalled)')}")
    print("   answers left in the world: events", sum(1 for e in ev if e["k"] in ("answer", "asked")), "| memories of being asked:", 0)
    vis = [e for e in ev if e["k"] == "vision"]
    print("   the dream:", [(clock(e["t"]), name.get(e["bot"]), e["text"]) for e in vis], "| on the card now:", card.get("vision"), "| remembered:", [(clock(t), name.get(b), x[:60]) for t, b, x in mem if x.startswith("I had a dream")])
    if vis:
        t1 = vis[0]["t"]
        plans = [e for e in ev if e["k"] == "plan" and e["bot"] == dreamer and e["t"] >= t1]
        chosen = [e["intent"] for e in ev if e["k"] == "choose" and e["bot"] == dreamer and t1 <= e["t"] <= t1 + 1440]
        print(f"   what {name.get(dreamer)} planned after it: {[(clock(e['t']), e['text'][:160]) for e in plans][:3]}")
        print(f"   and chose in the day after it ({len(chosen)} choices): {dict(collections.Counter(c.split(':')[0] for c in chosen).most_common(8))}")
        seen = [p for t, role, purpose, bot, secs, p, a in asks if purpose in ("choice", "plan") and bot == dreamer and "had a dream" in (p or "")]
        print(f"   the models read the dream in {len(seen)} of {sum(1 for t, role, purpose, bot, secs, p, a in asks if purpose in ('choice', 'plan') and bot == dreamer and t >= t1)} of the dreamer's requests after it")
    tales = [e for e in ev if e["k"] == "say" and e.get("topic") == "a story by the fire"]
    print(f"   stories by the fire: {len(tales)} in {len({e['t'] // 1440 for e in ev if e['k'] == 'day'}) or round(span / 1440)} evenings")
    for e in tales: print(f"     {clock(e['t'])} {name.get(e['bot'])}: {e['text']}")
    print("   who heard them (memories):", collections.Counter(name.get(b) for t, b, x in mem if x.startswith("By the fire")))
    up_late = collections.Counter()
    print("   bynames earned:", [(clock(e["t"]), name.get(e["bot"]), e["title"], e["why"]) for e in ev if e["k"] == "titled"])
    print("   the dog:", [(clock(e["t"]), e["what"], name.get(e.get("bot"), ""), e.get("name", "")) for e in ev if e["k"] == "dog"], [(clock(e["t"]), e["name"]) for e in ev if e["k"] == "named" and e.get("dog")],
          "| the trader came:", [(clock(e["t"]), bool(e.get("dog"))) for e in ev if e["k"] == "guest" and e.get("what") == "came" and e.get("kind") == "trader"])
    times = collections.defaultdict(list)
    for t, role, purpose, bot, secs, prompt, answer in asks: times[(role, purpose)].append(secs)
    print("   seconds a request (median, slowest, how many):", {f"{r}/{p}": (round(sorted(s)[len(s) // 2], 2), round(max(s), 1), len(s)) for (r, p), s in sorted(times.items())})
    print("   died:", [(e["name"], e["why"]) for e in ev if e["k"] == "died"], "| refused:", dict(collections.Counter(e["intent"].split(":")[0] for e in ev if e["k"] == "refused")))
    log = open(f"{out}/meet-server.log").read()
    print("   errors in the town's own log:", log.count("Traceback"), "| its last lines:\n" + "".join(log.splitlines(True)[-3:]))
