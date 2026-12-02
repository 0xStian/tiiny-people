"""A town on the real Tiiny, looked at for what version 6.0 changes. A new town of ten ("Sixfield") is started on the
small chat model, at four times the usual speed, with voices. Looked at while it runs: under which name the device
lists its work; that the Tiiny card knows a chat model that wrote better and the town changes to it with one request
(what the button on the card sends), and how long that takes; a line of the past spoken again, as the replay asks
for it, and how long that takes; how long a stretch of the past takes to rebuild while the town lives. At the end:
the device's own token count under the new name and under the old one, and what the town's card makes of the two;
who wrote the lines before and after the change; the names given and whether two things got the same one.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realsix.py OUT MINUTES"""
import collections, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.error, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
out, minutes = sys.argv[1], float(sys.argv[2])
PORT, SMALL = 18855, "Qwen/Qwen3-8B"
os.makedirs(out, exist_ok=True)
CFG = os.environ.get("TIINY_CONFIG")                   # (a stand-in's, to try the script itself)
Q = 6 if CFG else 1                                    # (and then everything is looked at six times sooner)
dev = tiiny.Device(CFG or tiiny.CONFIG)
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| others at work:", busy, flush=True)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
with socket.socket() as probe:
    if probe.connect_ex(("127.0.0.1", PORT)) == 0:
        sys.exit(f"something already answers on port {PORT}: an earlier town of this script is still running")
totals = lambda: {k: v.get("total_tokens", 0) for k, v in (dev.ok("GET", "/api/v1/statistics/app_total", timeout=20) or {}).items() if k in (tiiny.APP,) + tiiny.FORMER}
counted0 = totals()
print("the device's own count before, by name:", counted0, flush=True)
data = f"{out}/tw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "Sixfield", "--seed", "66", "--port", str(PORT), "--data", data, "--chat-model", SMALL, "--no-browser"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/six-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p, timeout=30: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=timeout))
def post(p, body, timeout=120):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        with e: return dict(json.loads(e.read() or b"{}"), status=e.code)
t0 = time.time()
stamp = lambda: f"{int(time.time() - t0) // 60:3d}:{int(time.time() - t0) % 60:02d}"
clock = lambda t: f"day {t // 1440 + 1} {t % 1440 // 60:02d}:{t % 60:02d}"
start, names_seen, switched, spoken, rebuilt, card_count = None, collections.Counter(), None, [], [], None
try:
    for _ in range(240):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if srv.poll() is not None:
        sys.exit("the town did not start: " + open(f"{out}/six-server.log").read()[-400:])
    w = get("/api/world")
    start = w["last"]
    print(f"  {stamp()}  opened: {w['name']}, {clock(start)}", flush=True)
    print(f"  {stamp()}  voices on:", {k: v for k, v in post("/api/settings", {"voices": True}).items() if k != "unloaded"}, flush=True)
    print(f"  {stamp()}  speed:", post("/api/pace", {"pace": 0.5, "quick": True, "auto": False}), flush=True)
    last_day = -1
    while time.time() - t0 < minutes * 60:
        time.sleep(4)
        try:
            w = get("/api/world"); frame = get("/api/frame")
        except Exception as e:
            print(f"  {stamp()}  (no answer from the town: {str(e)[:100]})", flush=True); continue
        t, now = w["last"], time.time() - t0
        try:                                              # under which names the device lists the work that is going on
            for occ in dev.npu().get("occupants") or []:
                for m in occ.get("activate_model") or []:
                    for task in m.get("active_tasks") or []:
                        names_seen[str(task.get("display_type") or task.get("app_id") or occ.get("app_id") or "API")] += 1
        except Exception: pass
        if t // 1440 != last_day:
            last_day = t // 1440
            print(f"  {stamp()}  {clock(t)}: {len(frame['bots'])} inhabitants; paused: {w.get('paused')} {w.get('why', '')[:80]}", flush=True)
        if switched is None and now > 240 / Q and not w.get("paused"):       # the Tiiny card's offer: a chat model that wrote better where the two were compared
            look = get("/api/tiiny")
            model = (look["status"].get("tiiny") or {}).get("models", {}).get("chat")
            fits = (look.get("look") or {}).get("fits", {}).get("chat", [])
            mine = next((f.get("about", "") for f in fits if f["id"] == model), "")
            better = [f for f in fits if f.get("about") and f["id"] != model and "more naturally" in f["about"]] if "more naturally" not in mine else []
            print(f"  {stamp()}  the town writes with {model}; chat models on the Tiiny: {[(f['id'].split('/')[-1], f['share']) for f in fits]}; better, by the comparison: {[(f['id'].split('/')[-1], f['about']) for f in better]}", flush=True)
            if better:
                t1 = time.time()
                got = post("/api/settings", {"models": {"chat": better[0]["id"]}})
                switched = {"to": better[0]["id"], "at": t, "asked": time.time() - t1, "answer": {k: v for k, v in got.items()}}
                print(f"  {stamp()}  changed to it in {switched['asked']:.1f} s: {switched['answer']}", flush=True)
            else:
                switched = {}
        if switched and "first" not in switched:            # how long until a line is written by the new one
            says = get(f"/api/events?from={switched['at']}&kinds=say&limit=200")["events"]
            new = [e for e in says if e.get("model") == switched["to"].split("/")[-1]]
            if new:
                switched["first"] = time.time() - t0
                print(f"  {stamp()}  the first line by {switched['to'].split('/')[-1]}: {clock(new[0]['t'])} “{new[0]['text'][:90]}”; loaded now: {[m.split('/')[-1] for m in dev.running()[0]]}", flush=True)
        if len(spoken) < 3 and now > 420 / Q and not w.get("paused"):         # a line of the past, spoken again as the replay asks for it
            says = [e for e in get(f"/api/events?from={start}&kinds=say&limit=400")["events"] if e.get("to") and e["t"] < t - 60 and (e["bot"], e["t"]) not in [(s[0], s[1]) for s in spoken]]
            if says:
                e = says[len(spoken) * 5 % len(says)]
                t1 = time.time()
                try:
                    wav = urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/voice?bot={e['bot']}&t={e['t']}", timeout=90).read()
                    spoken.append((e["bot"], e["t"], time.time() - t1, len(wav), wav[:4] == b"RIFF", e["text"]))
                except urllib.error.HTTPError as err:
                    with err: spoken.append((e["bot"], e["t"], time.time() - t1, 0, False, (err.read() or b"")[:120].decode("utf-8", "replace")))
                print(f"  {stamp()}  a line of {clock(e['t'])} spoken again: {spoken[-1][2]:.1f} s, {spoken[-1][3]} bytes, a sound: {spoken[-1][4]} | {spoken[-1][5][:70]}", flush=True)
        if len(rebuilt) < 3 and now > (300 + 120 * len(rebuilt)) / Q and t - start > 200:      # a stretch of the past, rebuilt while the town lives
            t1 = time.time(); got = get(f"/api/frames?from={t - 150}&n=30&every=1", timeout=60); rebuilt.append((len(got["frames"]), time.time() - t1, len(frame["bots"])))
            print(f"  {stamp()}  thirty minutes of the past rebuilt in {rebuilt[-1][1]:.2f} s while the town runs", flush=True)
    w = get("/api/world"); frame = get("/api/frame")
    time.sleep(8)                                           # (the device writes its statistics in batches)
    look = get("/api/tiiny")
    card_count = (look.get("look") or {}).get("count")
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
    db = sqlite3.connect(f"file:{data}/sixfield.db?mode=ro", uri=True)
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events WHERE tick >= ? ORDER BY n", (start,))]
    asks = db.execute("SELECT tick, role, model, purpose, bot, seconds FROM asks WHERE tick >= ? ORDER BY n", (start,)).fetchall()
    db.close()
    span = w["last"] - start
    print(f"\n== {w['name']}: from {clock(start)} to {clock(w['last'])}: {span / 60:.1f} world hours ({span / 1440:.2f} days) in {minutes:.0f} minutes")
    print("   names under which the device listed work while the town ran (times seen):", dict(names_seen))
    try:
        counted1 = totals()
        print("   the device's own count by name, before -> after:", {k: (counted0.get(k, 0), counted1.get(k, 0)) for k in sorted(set(counted0) | set(counted1))})
        print("   what the program makes of it (tiiny.Device.counted):", dev.counted(), "| on the town's Tiiny card at the end:", card_count)
    except Exception as e: print("   (the device's statistics could not be read:", str(e)[:120], ")")
    says = [e for e in ev if e["k"] == "say"]
    by = collections.Counter(e.get("model", "?") for e in says)
    print(f"   lines said: {len(says)}; written by: {dict(by)}")
    if switched:
        print(f"   the change of chat model: asked at {clock(switched['at'])}, answered in {switched['asked']:.1f} s; the first line by the new one {switched.get('first', 0) - 240 / Q:.0f} s after it was looked for"
              f" | lines by the old one after the change: {sum(1 for e in says if e['t'] > switched['at'] + 30 and e.get('model') == SMALL.split('/')[-1])}")
    print("   lines of the past spoken again (seconds, bytes, a sound):", [(round(s[2], 1), s[3], s[4]) for s in spoken])
    print("   thirty minutes of the past rebuilt while the town ran (frames, seconds, inhabitants):", [(n, round(s, 2), b) for n, s, b in rebuilt])
    named = [e for e in ev if e["k"] == "named"]
    twice = [n for n, k in collections.Counter(e["name"].lower() for e in named).items() if k > 1]
    print(f"   names given: {[e['name'] for e in named]} | the same name twice: {twice or 'none'}")
    print("   customs proposed:", [(clock(e["t"]), e.get("law") or "own", e["kept"], e["text"][:80]) for e in ev if e["k"] == "custom"])
    times = collections.defaultdict(list)
    for t, role, model, purpose, bot, secs in asks: times[(role, model.split("/")[-1], purpose)].append(secs)
    print("   seconds a request (median, slowest, how many):", {f"{r}/{m}/{p}": (round(sorted(s)[len(s) // 2], 2), round(max(s), 1), len(s)) for (r, m, p), s in sorted(times.items()) if len(s) >= 3})
    print("   died:", [(e["name"], e["why"]) for e in ev if e["k"] == "died"], "| refused:", dict(collections.Counter(e["intent"].split(":")[0] for e in ev if e["k"] == "refused")))
    log = open(f"{out}/six-server.log").read()
    print("   errors in the town's own log:", log.count("Traceback"), "| its last lines:\n" + "".join(log.splitlines(True)[-3:]))
