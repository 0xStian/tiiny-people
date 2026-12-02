"""Asking the town beside a town that runs on the real Tiiny (version 6.3): a copy of a world that already exists is
run for a few minutes at its own speed, and while its models choose, talk and write, three questions about the town
are put to it the way the page puts them (POST /api/answer without an inhabitant). Said at the end: how long each
answer took beside the running town, how many of the record's sentences the chronicler was given, how many of the
answer's sentences the guard left out, whether the town went on meanwhile, and that nothing of it reached the world.
The answers themselves are written to OUT/answers.txt (they name the world's inhabitants: for whoever owns the world).
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realask.py OUT MINUTES WORLD.db|WORLD.terrarium|WORLD.tiinypeople [CHAT_MODEL]"""
import collections, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.error, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
out, minutes, src = sys.argv[1], float(sys.argv[2]), sys.argv[3]
CHAT = sys.argv[4] if len(sys.argv) > 4 else ""
PORT = 18859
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
                       stdout=open(f"{out}/ask-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
def post(p, body, timeout=60):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        with e: return dict(json.loads(e.read() or b"{}"), status=e.code)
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
        sys.exit("the town did not start: " + open(f"{out}/ask-server.log").read()[-400:])
    w = get("/api/world")
    start = w["last"]
    print(f"  {stamp()}  opened: {w['name']}, {clock(start)}; models: {(w.get('tiiny') or {}).get('models')}", flush=True)
    QUESTIONS = ["who is the new person who just came to the town", "has anyone of them come close to death?", "who is the architect or builder of the town?"]
    asked, last_tree = [], True
    notes = open(f"{out}/answers.txt", "w")
    while time.time() - t0 < minutes * 60:
        time.sleep(20)
        try:
            w = get("/api/world")
            if w.get("paused"):
                print(f"  {stamp()}  {clock(w['last'])}: paused: {w.get('why', '')[:80]}", flush=True); continue
            if began is None: began = (time.time(), w["last"])
            if time.time() - began[0] < 90 or len(asked) >= len(QUESTIONS) * 2:       # (asked once the town is under way; every question twice, some minutes apart)
                continue
            q = QUESTIONS[len(asked) % len(QUESTIONS)]
            a = time.time(); got = post("/api/answer", {"question": q}, timeout=180); secs = time.time() - a
            after = get("/api/world")
            asked.append({"q": q, "secs": secs, "error": got.get("error"), "given": len(got.get("from") or []), "of": got.get("of"), "left_out": got.get("left_out", 0),
                          "sentences": len([p for p in (got.get("text") or "").replace("!", ".").replace("?", ".").split(".") if p.strip()]), "moved": after["last"] - w["last"]})
            print(f"  {stamp()}  {clock(w['last'])}: asked “{q}”: {secs:.1f} s, given {asked[-1]['given']} of {asked[-1]['of']} sentences, {asked[-1]['sentences']} sentences back"
                  + (f", {asked[-1]['left_out']} left out" if asked[-1]["left_out"] else "") + (f"; ERROR: {got['error']}" if got.get("error") else "") + f"; the town went on {asked[-1]['moved']} world minutes meanwhile", flush=True)
            print(f"{clock(w['last'])} | {q}\n   {got.get('text') or got.get('error')}\n   told: " + " || ".join(f["text"] for f in got.get("from") or []) + "\n", file=notes, flush=True)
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

if start is not None and asked:
    import sqlite3
    db = sqlite3.connect(f"file:{data}/{wid}.db?mode=ro", uri=True)
    ok = [x for x in asked if not x["error"]]
    secs = sorted(x["secs"] for x in ok)
    print(f"\n== from {clock(start)} to {clock(ended[1])}: {(ended[1] - start) / 60:.1f} world hours in {minutes:.0f} minutes; {len(asked)} questions asked beside the running town, {len(ok)} answered")
    if secs:
        print(f"   an answer took {secs[len(secs) // 2]:.1f} s at the median ({secs[0]:.1f} to {secs[-1]:.1f}); the first, which read the hourly copies for how hard each has had it: {asked[0]['secs']:.1f} s")
        print(f"   the chronicler was given {min(x['given'] for x in ok)} to {max(x['given'] for x in ok)} of {ok[0]['of']} sentences; sentences in the answers: {sum(x['sentences'] for x in ok)}, left out by the guard: {sum(x['left_out'] for x in ok)}")
        print(f"   the town went on meanwhile: {min(x['moved'] for x in ok)} to {max(x['moved'] for x in ok)} world minutes during an answer")
    said = [json.loads(d) for (d,) in db.execute("SELECT data FROM events WHERE tick >= ? AND kind IN ('say', 'note', 'plan', 'chronicle')", (start,))]
    leaked = sum(1 for e in said for x in asked if x["q"] in json.dumps(e))
    used = db.execute("SELECT COUNT(*), SUM(seconds) FROM asks WHERE at >= ? AND purpose = 'town'", (t0,)).fetchone()
    print(f"   in the town's own record: {used[0]} requests for it ({(used[1] or 0):.0f} s of the models' time); of {len(said)} things said, thought and written in the town meanwhile, the questions stand in {leaked}")
    print(f"   kept with the world for the next question: how hard each has had it, up to {clock(json.loads(dict(db.execute('SELECT key, value FROM meta')).get('lows', '{}')).get('upto', 0))}")
    log = open(f"{out}/ask-server.log").read()
    print("   errors in the town's own log:", log.count("Traceback"))
    db.close()
