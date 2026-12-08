"""A town on the real Tiiny, looked at for what version 7.1 adds: offices and great works. A copy of a world that
already exists is opened (it is given the new rules as any older world is) and run at four times the usual speed, with
quick nights and without voices. Noted while it runs: every bell, assembly, election, decision on a great work and
stage finished. At the end, from the world's own file: what was said at the assemblies, how the voices fell, what the
town holds now, and how long each kind of request took.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realworks.py OUT MINUTES WORLD.db|WORLD.terrarium [HH:MM[+DAYS]]
HH:MM: the copy is first run on with stand-in minds, without the Tiiny, until that time of its day (to begin shortly
before the evening's assembly, say); +DAYS: and so many days further."""
import collections, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
out, minutes, src = sys.argv[1], float(sys.argv[2]), sys.argv[3]
begin = sys.argv[4] if len(sys.argv) > 4 else ""
PORT = 18851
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
if begin:                                              # on to that time of day, with stand-in minds: the Tiiny is not asked for it
    from town import engine, host, minds, record, runner
    rec = record.Record(f"{data}/{wid}.db")
    rec.engine_changed(host.RULES); rec.completed(host.RULES)
    state = rec.latest()
    host.new_land(rec, state)
    town = runner.Town(rec, state, minds.Scripted(11))
    want, more = int(begin[:2]) * 60 + int(begin[3:5]), int(begin[6:] or 0) if "+" in begin else 0
    while state["tick"] % 1440 != want:
        town.turn()
    for _ in range(more * 1440):
        town.turn()
    print(f"  run on without the Tiiny to day {state['tick'] // 1440 + 1} {begin[:5]}; offices held by then: {sorted((state.get('offices') or {}))}; the town is {engine.age_name(state, town.rules, True)}", flush=True)
    rec.close()
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", wid, "--port", str(PORT), "--data", data, "--no-browser", "--local"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/works-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
def post(p, body):
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="POST"), timeout=30))
    except urllib.error.HTTPError as e:
        with e:
            return json.loads(e.read() or b"{}")
t0 = time.time()
stamp = lambda: f"{int(time.time() - t0) // 60:3d}:{int(time.time() - t0) % 60:02d}"
clock = lambda t: f"day {t // 1440 + 1} {t % 1440 // 60:02d}:{t % 60:02d}"
start = w = town = tiny = None
try:
    for _ in range(240):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if srv.poll() is not None:
        sys.exit("the town did not start: " + open(f"{out}/works-server.log").read()[-400:])
    w = get("/api/world")
    start = w["last"]
    print(f"  {stamp()}  opened: {w['name']}, {clock(start)}; made by an earlier version: {w.get('older')}", flush=True)
    try:
        post("/api/settings", {"voices": False})
    except Exception as e:
        print("  (voices could not be switched off:", str(e)[:120], ")", flush=True)
    print(f"  {stamp()}  speed:", post("/api/pace", {"pace": 0.5, "quick": True, "auto": False}), flush=True)
    seen, stood = set(), 0
    while time.time() - t0 < minutes * 60:
        time.sleep(4)
        try:
            w = get("/api/world")
            ev = get(f"/api/events?from={start}&kinds=bell,assembly,elected,custom,work,dispersed,feast&limit=400")["events"]
        except Exception as e:
            print(f"  {stamp()}  (no answer from the town: {str(e)[:100]})", flush=True); continue
        if w.get("paused") or w.get("why"):
            stood += 1
            if stood % 15 == 1:
                print(f"  {stamp()}  the town stands still: {w.get('why') or w.get('paused')}", flush=True)
            continue
        for e in ev:
            key = (e["t"], e["k"], e.get("bot"), e.get("office"))
            if key in seen:
                continue
            seen.add(key)
            k = e["k"]
            what = (f"the bell ({e.get('kind') or 'assembly'})" if k == "bell" else f"the assembly opens: {len(e['there'])} came" + (", a stranger asks" if e.get("stranger") else ", a dispute" if e.get("dispute") else "") if k == "assembly"
                    else f"{e['bot']} is chosen as {e['name']}, {e['yes']} to {e['no']} over {e['other']}" if k == "elected"
                    else f"a great work: {e['work']} {'DECIDED ON' if e['kept'] else 'voted down'} {e['yes']}:{e['no']}" if k == "custom" and e.get("work")
                    else f"a custom proposed ({e.get('law') or e.get('drop') or 'of its own making'}): {'kept' if e['kept'] else 'no'} {e['yes']}:{e['no']}" if k == "custom"
                    else f"stage {e['level']} of {e['of']} of the {e['kind']} finished" if k == "work" else f"the feast begins: {e.get('name')}" if k == "feast" else "they go home")
            print(f"  {stamp()}  {clock(e['t'])}: {what}", flush=True)
    w = get("/api/world")
    town = get("/api/town?t=live")
    tiny = get("/api/tiiny")
finally:
    try: print("\nat work on the Tiiny just now:", dev.in_use(), flush=True)
    except Exception as e: print("(could not ask who is at work:", e, ")")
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
        if left:                                       # the town could not give its models back when it stopped: done here, unless someone is at work with them
            time.sleep(5)
            busy = dev.in_use()
            for m in left:
                if m not in busy and not dev.others_busy():
                    try: dev.unload(m); print("  (given back here:", m.split("/")[-1], ")", flush=True)
                    except Exception as e: print("  (could not unload", m, e, ")", flush=True)
            time.sleep(3)
            after, _ = dev.running()
        print("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before), flush=True)

if start is not None and w and tiny is not None:
    db = sqlite3.connect(f"file:{data}/{wid}.db?mode=ro", uri=True)       # everything that happened, read from the world's own file
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events WHERE tick >= ? ORDER BY n", (start,))]
    asks = db.execute("SELECT tick, role, purpose, bot, seconds, prompt, answer FROM asks WHERE tick >= ? ORDER BY n", (start,)).fetchall()
    db.close()
    span = w["last"] - start
    print(f"\n== {w['name']}: from {clock(start)} to {clock(w['last'])}: {span / 60:.1f} world hours ({span / 1440:.2f} days) in {minutes:.0f} minutes")
    chosen = [e for e in ev if e["k"] == "elected"]
    print(f"   offices filled: {[(clock(e['t']), e['office'], e['bot'], e['other'], e['yes'], e['no']) for e in chosen]}")
    print(f"   great works decided on: {[(clock(e['t']), e['work'], e['kept'], e['yes'], e['no'], e['text']) for e in ev if e['k'] == 'custom' and e.get('work')]}; stages finished: {[(clock(e['t']), e['kind'], e['level']) for e in ev if e['k'] == 'work']}")
    loud = [e for e in ev if e["k"] == "say" and e.get("to") == "all"]
    print(f"   said aloud at the assemblies ({len(loud)} lines):")
    for e in loud[:40]: print(f"     {clock(e['t'])} {e.get('bot')}: {e['text'][:190]}")
    for purpose in ("stand", "elect"):
        some = [(t, bot, secs, prompt, answer) for t, role, p, bot, secs, prompt, answer in asks if p == purpose]
        print(f"   asked for {'the words of one who stands' if purpose == 'stand' else 'a voice'}: {len(some)} times" + (f"; seconds at the median {sorted(s for _, _, s, _, _ in some)[len(some) // 2]:.2f}" if some else ""))
        for t, bot, secs, prompt, answer in some[:3]:
            print(f"     {clock(t)} {bot}: {(answer or '')[:170]}")
    print("   the town now:", {"offices": [(o["key"], o["bot"]) for o in town.get("offices") or []], "works": [(x["kind"], x["level"], x["done"]) for x in town.get("works") or []], "stage": town.get("age_name")})
    times = collections.defaultdict(list)
    for t, role, purpose, bot, secs, prompt, answer in asks: times[(role, purpose)].append(secs)
    print("   seconds a request (median, slowest, how many):", {f"{r}/{p}": (round(sorted(s)[len(s) // 2], 2), round(max(s), 1), len(s)) for (r, p), s in sorted(times.items())})
    print("   refused:", dict(collections.Counter(e["intent"].split(":")[0] for e in ev if e["k"] == "refused")), "| died:", [(e["name"], e["why"]) for e in ev if e["k"] == "died"])
    print("server log, last lines:\n" + "".join(open(f"{out}/works-server.log").readlines()[-7:]))
