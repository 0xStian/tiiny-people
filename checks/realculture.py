"""A town on the real Tiiny, looked at for what version 7.3 adds: their own culture. A copy of a world that already
exists is opened (it is given the new rules as any older world is) and run on with stand-in minds to the first
morning of the next season, a little before ten; then set up: its founding waits to be carved into its monument (the
town needs one), and the bell that evening rings for a feast. Then it runs on the Tiiny, at four times the usual
speed with quick nights and without voices, through the painting at ten (the town stands still for it), the feast
(a toast and a verse for the town's song) and the next evening's assembly (words for the stone, put to the vote).
Noted while it runs: every bell, feast, verse, painting, custom, and how long the town stood still and why. At the
end, from the world's own file: the verse, the words carved, the painting (saved beside OUT) and what its painter said,
and how long each kind of request took.
Only the name "Tiiny People" is sent; the town loads its own models (and borrows its picture model) and gives them back.
With "evening" after the world, it starts instead at twenty to five on the fifth day of that season (after the
offices have been filled, one an evening, and on no feast day): its stone is cleared of what the town carved on the
way there, and at the bell the words for its founding are the evening's matter. (No painting that day.)
usage: realculture.py OUT MINUTES WORLD.db|WORLD.terrarium [evening]"""
import collections, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
out, minutes, src = sys.argv[1], float(sys.argv[2]), sys.argv[3]
evening = len(sys.argv) > 4 and sys.argv[4] == "evening"
PORT = 18853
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
from town import engine, host, minds, record, runner
rec = record.Record(f"{data}/{wid}.db")
rec.engine_changed(host.RULES); rec.completed(host.RULES)
state = rec.latest()
host.new_land(rec, state)
town_ = runner.Town(rec, state, minds.Scripted(11))
rules_ = town_.rules
day_, sd = rules_["day"], rules_["season_days"]
morning = (state["tick"] // day_ // sd + 1) * sd * day_ + ((4 * day_ + 16 * 60 + 40) if evening else rules_["culture"]["paint"]["at"] - 5)      # the first day of the next season, five minutes before ten (or its fifth, at twenty to five)
while state["tick"] < morning:
    town_.turn()
if not any(b["kind"] == "monument" and b["done"] for b in state["buildings"].values()):
    sys.exit("this town has no monument: nothing can be carved")
if evening:
    state["stone"] = []                                                    # (what the stand-in minds carved on the way: the device's words are wanted)
    if not engine.work_under_way(state, rules_):                           # (and a great work on offer would be the evening's matter before them: one is decided on already)
        great = next((k for k in ("school", "mill", "lighthouse", "bathhouse") if engine.fits(state, rules_, k)), "")
        if great:
            state["works"] = dict(state.get("works") or {}, wanted=great, t=state["tick"] - day_, by=sorted(state["bots"])[0])
            state["works"].setdefault("done", {})
state["carve"] = {"t": 0, "why": f"{state['name']} was founded"}           # (as the monument's being finished does in a town of 7.3)
if not evening:
    state["feast_due"] = "the feast for the new season"                   # the bell this evening rings for a feast
engine._memo.clear()
rec._snapshot(state)
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(state["tick"]),)); rec.db.commit()
print(f"  run on without the Tiiny to day {state['tick'] // day_ + 1} {state['tick'] % day_ // 60:02d}:{state['tick'] % 60:02d} ({engine.clock(state, rules_)['season']}); "
      f"the town is {engine.age_name(state, rules_, True)}; set up: its founding waits to be carved" + ("" if evening else ", a feast tonight"), flush=True)
rec.close()
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", wid, "--port", str(PORT), "--data", data, "--no-browser", "--local"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/culture-server.log", "w"), stderr=subprocess.STDOUT)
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
start = w = tiny = None
stood = collections.Counter()                          # seconds the town stood still, by why
try:
    for _ in range(240):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if srv.poll() is not None:
        sys.exit("the town did not start: " + open(f"{out}/culture-server.log").read()[-400:])
    w = get("/api/world")
    start = w["last"]
    print(f"  {stamp()}  opened: {w['name']}, {clock(start)}; made by an earlier version: {w.get('older')}", flush=True)
    try:
        post("/api/settings", {"voices": False})
    except Exception as e:
        print("  (voices could not be switched off:", str(e)[:120], ")", flush=True)
    print(f"  {stamp()}  speed:", post("/api/pace", {"pace": 0.5, "quick": True, "auto": False}), flush=True)
    seen, last_why, tick_ = set(), "", time.time()
    while time.time() - t0 < minutes * 60:
        time.sleep(1)
        try:
            w = get("/api/world")
        except Exception as e:
            print(f"  {stamp()}  (no answer from the town: {str(e)[:100]})", flush=True); continue
        why = f"{w.get('why_kind')}: {w.get('why')}" if w.get("paused") else ""
        now_ = time.time()
        if why:
            stood[w.get("why_kind") or "?"] += now_ - tick_
        tick_ = now_
        if why != last_why:
            print(f"  {stamp()}  {clock(w['last'])}: " + (f"the town stands still ({why})" if why else "the town goes on"), flush=True)
            last_why = why
        if int(now_ - t0) % 4:
            continue
        try:
            ev = get(f"/api/events?from={start}&kinds=bell,assembly,feast,dispersed,verse,painted,custom,year_named&limit=600")["events"]
        except Exception:
            continue
        for e in ev:
            key = (e["t"], e["k"], e.get("bot"))
            if key in seen:
                continue
            seen.add(key)
            k = e["k"]
            what = (f"the bell ({e.get('kind') or 'assembly'})" if k == "bell" else f"the assembly opens: {len(e['there'])} came" if k == "assembly"
                    else f"the feast begins: {e.get('name')}, {len(e['there'])} came" if k == "feast" else f"a new verse by {e['bot']}: {e['text']!r}" if k == "verse"
                    else f"{e['bot']} painted the town (picture {e['picture']}, with {e.get('with')}): {e.get('words')!r}" if k == "painted"
                    else f"{e['bot']} proposed {e.get('law') or 'a custom of its own'}: {e['text']!r}, {e['yes']} to {e['no']}, kept: {e['kept']}" if k == "custom"
                    else f"the year {e['year'] + 1} is called {e['name']!r}" if k == "year_named" else f"{k}: {e}")
            print(f"  {stamp()}  {clock(e['t'])}: {what}", flush=True)
    w = get("/api/world")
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
    pics = db.execute("SELECT n, tick, bot, model, length(data), data FROM pictures ORDER BY n").fetchall()
    db.close()
    span = w["last"] - start
    print(f"\n== {w['name']}: from {clock(start)} to {clock(w['last'])}: {span / 60:.1f} world hours ({span / 1440:.2f} days) in {minutes:.0f} minutes")
    print("   stood still (seconds, by why):", {k: round(v) for k, v in stood.items()})
    for k in ("feast", "verse", "painted", "custom", "year_named"):
        some = [e for e in ev if e["k"] == k]
        print(f"   {k}: {len(some)}")
        for e in some[:4]:
            print(f"     {clock(e['t'])} {json.dumps({x: e.get(x) for x in ('bot', 'name', 'text', 'words', 'law', 'carved', 'yes', 'no', 'kept', 'with', 'year') if e.get(x) is not None}, ensure_ascii=False)[:300]}")
    sung = [e for e in ev if e["k"] == "say" and e.get("topic") in ("verse", "song")]
    print(f"   sung at the feast ({len(sung)}): " + " | ".join(f"{e['topic']}: {e['text']!r}" for e in sung))
    loud = [e for e in ev if e["k"] == "say" and e.get("to") == "all" and e.get("topic") not in ("verse", "song")]
    print(f"   said aloud at gatherings ({len(loud)} lines), the first six:")
    for e in loud[:6]: print(f"     {clock(e['t'])} {e.get('bot')}: {e['text'][:180]}")
    for n, tick, bot, model, size, png in pics:
        path = f"{os.path.splitext(out.rstrip('/'))[0]}-painting-{n}.png"
        open(path, "wb").write(png)
        print(f"   painting {n}: {clock(tick)} by {bot} with {model}, {size // 1024} KB, saved as {os.path.basename(path)}")
    for purpose in ("verse", "carve", "paint", "toast", "year"):
        some = [(t, bot, secs, prompt, answer) for t, role, p, bot, secs, prompt, answer in asks if p == purpose]
        print(f"   asked for {purpose}: {len(some)} times" + (f"; seconds at the median {sorted(s for _, _, s, _, _ in some)[len(some) // 2]:.2f}" if some else ""))
        for t, bot, secs, prompt, answer in some[:3]:
            print(f"     {clock(t)} {bot}: {(answer or '')[:170]!r}")
    times = collections.defaultdict(list)
    for t, role, purpose, bot, secs, prompt, answer in asks: times[(role, purpose)].append(secs)
    print("   seconds a request (median, slowest, how many):", {f"{r}/{p}": (round(sorted(s)[len(s) // 2], 2), round(max(s), 1), len(s)) for (r, p), s in sorted(times.items())})
    print("server log, last lines:\n" + "".join(open(f"{out}/culture-server.log").readlines()[-7:]))
