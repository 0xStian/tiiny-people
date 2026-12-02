"""The Progress tab beside a town that runs on the real Tiiny (version 6.2): a copy of a world that already exists
is run for a few minutes at its own speed, and while its models choose, talk and write, the page's question "what
has the town reached" is asked every twenty seconds. Said at the end: how long the answer took while the town ran,
what the tree holds (in numbers: no name of the world's is printed), whether it is the same tree the program makes
from the world's file afterwards, and what was newly reached in those minutes.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realprogress.py OUT MINUTES WORLD.db|WORLD.terrarium|WORLD.tiinypeople [CHAT_MODEL]"""
import collections, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.error, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
out, minutes, src = sys.argv[1], float(sys.argv[2]), sys.argv[3]
CHAT = sys.argv[4] if len(sys.argv) > 4 else ""
PORT = 18858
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
                       stdout=open(f"{out}/progress-server.log", "w"), stderr=subprocess.STDOUT)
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
        sys.exit("the town did not start: " + open(f"{out}/progress-server.log").read()[-400:])
    w = get("/api/world")
    start = w["last"]
    print(f"  {stamp()}  opened: {w['name']}, {clock(start)}; models: {(w.get('tiiny') or {}).get('models')}", flush=True)
    took, first_tree, last_tree = [], None, None
    while time.time() - t0 < minutes * 60:
        time.sleep(20)
        try:
            w = get("/api/world")
            if w.get("paused"):
                print(f"  {stamp()}  {clock(w['last'])}: paused: {w.get('why', '')[:80]}", flush=True); continue
            a = time.time(); tr = get("/api/progress"); took.append(time.time() - a)
            if began is None: began = (time.time(), w["last"])
            first_tree = first_tree or tr; last_tree = tr
            past = get(f"/api/progress?t={max(start - 1440, tr['t'] - 2880)}")          # (and the tree of a moment two days back, as the page asks for it when the past is shown)
            if len(took) % 6 == 1:
                print(f"  {stamp()}  {clock(tr['t'])}: {tr['done']} of {tr['of']} reached ({', '.join(str(b['done']) + '/' + str(b['of']) for b in tr['branches'])}); answered in {1000 * took[-1]:.0f} ms; two days back: {past['done']} of {past['of']}", flush=True)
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

if start is not None and last_tree:
    sys.path.insert(0, ROOT)
    from town import engine, progress, record
    rec = record.Record(f"{data}/{wid}.db")
    try:
        state, rules = rec.latest(), rec.rules()
        mine = progress.tree(rec, state, rules)
        took.sort()
        print(f"\n== from {clock(start)} to {clock(ended[1])}: {(ended[1] - start) / 60:.1f} world hours in {minutes:.0f} minutes; the tree was asked for {len(took)} times while the town ran")
        print(f"   the answer took {1000 * took[len(took) // 2]:.0f} ms at the median, {1000 * took[-1]:.0f} ms at the most")
        flat = lambda tr: {n["key"]: n["state"] for b in tr["branches"] for n in b["nodes"]}
        states = lambda tr: {k: sum(1 for v in flat(tr).values() if v == k) for k in ("done", "doing", "open", "locked")}
        print(f"   at the end: {mine['done']} of {mine['of']} reached {states(mine)}; by branch: {', '.join(b['key'] + ' ' + str(b['done']) + '/' + str(b['of']) for b in mine['branches'])}")
        print(f"   stages: {[(s['name'], s['state'], ('day ' + str(s['t'] // 1440 + 1)) if s.get('t') is not None else '') for s in mine['stages']]}; the next one: {mine['next'] and {k: mine['next'][k] for k in ('name', 'people', 'stands')}}")
        same = last_tree["t"] <= state["tick"] and all(flat(mine).get(k) in (v, "done", "doing") for k, v in flat(last_tree).items())
        print(f"   the last tree the page got (at {clock(last_tree['t'])}) and the one made from the world's file afterwards (at {clock(state['tick'])}) agree: {same}")
        new = sorted(k for k, v in flat(mine).items() if v == "done" and flat(first_tree).get(k) != "done")
        dated = {n["key"]: n.get("t") for b in mine["branches"] for n in b["nodes"]}
        print(f"   newly reached in these minutes: {[(k.split(':')[0], clock(dated[k]) if dated.get(k) is not None else '') for k in new] or 'nothing'}")
        dates = [n["t"] for b in mine["branches"] for n in b["nodes"] if n.get("t") is not None]
        print(f"   entries with a day: {len(dates)} of {mine['of']}, none after the moment shown: {all(t <= state['tick'] for t in dates)}; with someone who did it: {sum(1 for b in mine['branches'] for n in b['nodes'] if n.get('by'))}; with somewhere to look: {sum(1 for b in mine['branches'] for n in b['nodes'] if n.get('look'))}")
        log = open(f"{out}/progress-server.log").read()
        print("   errors in the town's own log:", log.count("Traceback"))
    finally:
        rec.close()
