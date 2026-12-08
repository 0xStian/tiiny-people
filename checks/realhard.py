"""A town on the real Tiiny, looked at for what version 7.2 adds: hard times and generations. A copy of a world that
already exists is opened (it is given the new rules as any older world is), run on with stand-in minds to the hour
asked for, and then set up for the evening: many hard times, a cold that has bitten everyone (a fever comes within
hours), two who are close and promised to each other (their wedding is at the next bell), a child that comes of age at
the next midnight, and a fire that breaks out at eleven at night. Then it runs on the Tiiny, at four times the usual
speed with quick nights and without voices. Noted while it runs: every bell, wedding, fever, sitting at a bedside,
omen, calamity, fire put out, coming of age. At the end, from the world's own file: the vows, the yes to the wedding,
the trade chosen, what the ill and those beside them chose, and how long each kind of request took.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realhard.py OUT MINUTES WORLD.db|WORLD.terrarium [HH:MM[+DAYS]]"""
import collections, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
out, minutes, src = sys.argv[1], float(sys.argv[2]), sys.argv[3]
begin = sys.argv[4] if len(sys.argv) > 4 else ""
PORT = 18852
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
    from town import bots as botlib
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
    print(f"  run on without the Tiiny to day {state['tick'] // 1440 + 1} {begin[:5]}; the town is {engine.age_name(state, town.rules, True)}", flush=True)
    rules_ = town.rules
    cmd = {"hard": "many"}                       # hard times, as Settings would switch them on: a command, kept with the world
    engine.command(state, rules_, cmd); rec.add_command(state["tick"], cmd)
    day_ = rules_["day"]
    grown_ = sorted(engine.grown(state, rules_), key=lambda b: int(b["id"][1:]))
    free_ = [b for b in grown_ if not b.get("pair")]
    a_, b_ = free_[-2], free_[-1]
    for b in state["bots"].values():               # (as if the cold had bitten all the others: a fever comes within the next hours; the two who are to be wed are spared, or the wedding would wait)
        if b["id"] not in (a_["id"], b_["id"]):
            b["chilled"] = state["tick"] + day_
    for x, y in ((a_, b_), (b_, a_)):
        x["bonds"][y["id"]] = {"k": 0.9, "l": 0.85}
    state["wedding"] = {"a": a_["id"], "b": b_["id"], "t": state["tick"], "tries": 0}
    kid = next((b for b in sorted(state["bots"].values(), key=lambda b: int(b["id"][1:])) if b.get("parents") and botlib.stage(b, state["tick"], rules_) == "child"), None) or grown_[0]
    kid["parents"] = kid.get("parents") or [grown_[1]["id"], grown_[2]["id"]]
    kid["born"] = (state["tick"] // day_ + 1) * day_ - rules_["life"]["adult_days"] * day_ - 30
    at = (state["tick"] // day_) * day_ + rules_["calamities"]["kinds"]["fire"]["at"]
    state["calamity"] = {"kind": "fire", "warn": state["tick"], "at": at, "until": at + 30 * day_}
    state["struck"] = state["tick"] // day_ // rules_["season_days"]
    engine._memo.clear()
    rec._snapshot(state)
    with rec.lock:
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(state["tick"]),)); rec.db.commit()
    print(f"  set up: many hard times; promised {a_['name']} and {b_['name']}; {kid['name']} comes of age at midnight; a fire at {at % day_ // 60}:{at % day_ % 60:02d}", flush=True)
    rec.close()
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", wid, "--port", str(PORT), "--data", data, "--no-browser", "--local"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/hard-server.log", "w"), stderr=subprocess.STDOUT)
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
        sys.exit("the town did not start: " + open(f"{out}/hard-server.log").read()[-400:])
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
            ev = get(f"/api/events?from={start}&kinds=bell,assembly,feast,dispersed,wed,promised,ill,recovered,tended,omen,calamity,over,doused,burnt,of_age,taught,founders&limit=600")["events"]
        except Exception as e:
            print(f"  {stamp()}  (no answer from the town: {str(e)[:100]})", flush=True); continue
        if w.get("paused") or w.get("why"):
            stood += 1
            if stood % 15 == 1:
                print(f"  {stamp()}  the town stands still: {w.get('why') or w.get('paused')}", flush=True)
            continue
        for e in ev:
            key = (e["t"], e["k"], e.get("bot"), e.get("other"))
            if key in seen:
                continue
            seen.add(key)
            k = e["k"]
            n_ = lambda b: (e.get("names") or {}).get(b, b)
            what = (f"the bell ({e.get('kind') or 'assembly'}{', a wedding' if e.get('wedding') else ''})" if k == "bell" else f"the assembly opens: {len(e['there'])} came" if k == "assembly"
                    else f"the feast begins: {e.get('name')}, {len(e['there'])} came" if k == "feast" else f"{e['bot']} and {e['other']} are wed" + (" (without a feast)" if not e.get("name") else "") if k == "wed"
                    else f"{e['bot']} has a fever ({e['why']}{', from ' + e['from'] if e.get('from') else ''})" if k == "ill" else f"{e['bot']}'s fever passed after {e['days']} days, sat with by {e.get('by')}, remedy {e.get('remedy')}" if k == "recovered"
                    else f"{e['bot']} sits with {e['other']}" + (" and brings a remedy" if e.get("remedy") else "") if k == "tended" else f"an omen: {e.get('kind')}" if k == "omen"
                    else f"{e.get('kind')} strikes" + (f" ({e.get('of')} {e.get('building')})" if e.get("building") else "") if k == "calamity" else f"the {e.get('kind')} is over" if k == "over"
                    else f"the fire is out, by {e.get('by')}, {e.get('burnt')}% burnt" if k == "doused" else f"burnt down: {e.get('kind')}" if k == "burnt"
                    else f"{e['bot']} comes of age: a {e['name']}" if k == "of_age" else f"{e['bot']} showed {e['other']} the work ({e.get('level', '')})" if k == "taught" else f"{k}: {e}")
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
    for k in ("promised", "wed", "ill", "recovered", "tended", "omen", "calamity", "doused", "burnt", "of_age", "taught"):
        some = [e for e in ev if e["k"] == k]
        print(f"   {k}: {len(some)}" + (f" | first: { {x: some[0].get(x) for x in ('bot', 'other', 'why', 'from', 'by', 'trade', 'name', 'kind', 'remedy', 'days') if some[0].get(x) is not None} }" if some else ""))
    vows = [e for e in ev if e["k"] == "say" and e.get("topic") == "a vow"]
    print(f"   vows ({len(vows)}):")
    for e in vows: print(f"     {clock(e['t'])} {e['bot']}: {e['text'][:200]}")
    loud = [e for e in ev if e["k"] == "say" and e.get("to") == "all" and e.get("topic") != "a vow"]
    print(f"   said aloud at gatherings ({len(loud)} lines), the first eight:")
    for e in loud[:8]: print(f"     {clock(e['t'])} {e.get('bot')}: {e['text'][:180]}")
    chose = collections.Counter()
    for e in ev:
        if e["k"] == "choose" and e.get("intent", "").split(":")[0] in ("tend", "douse", "wed", "teach"):
            chose[e["intent"].split(":")[0]] += 1
    print("   chosen on the Tiiny:", dict(chose))
    for purpose in ("vows", "consent", "trade"):
        some = [(t, bot, secs, prompt, answer) for t, role, p, bot, secs, prompt, answer in asks if p == purpose]
        print(f"   asked for {purpose}: {len(some)} times" + (f"; seconds at the median {sorted(s for _, _, s, _, _ in some)[len(some) // 2]:.2f}" if some else ""))
        for t, bot, secs, prompt, answer in some[:3]:
            print(f"     {clock(t)} {bot}: {(answer or '')[:170]}")
    times = collections.defaultdict(list)
    for t, role, purpose, bot, secs, prompt, answer in asks: times[(role, purpose)].append(secs)
    print("   seconds a request (median, slowest, how many):", {f"{r}/{p}": (round(sorted(s)[len(s) // 2], 2), round(max(s), 1), len(s)) for (r, p), s in sorted(times.items())})
    print("   died:", [(e["name"], e["why"]) for e in ev if e["k"] == "died"])
    print("server log, last lines:\n" + "".join(open(f"{out}/hard-server.log").readlines()[-7:]))
