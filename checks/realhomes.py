"""A town on the real Tiiny, looked at for what version 5.1 draws: a fresh town whose second night has a full moon, its
page open over the whole town, at its own speed with quick nights. Noted while it runs: what gathers round the homes
and when, loads on backs, who sits by the fire, dances or plays, lit windows and sleepers indoors at night, the
night's tint by the moon, butterflies, fish and fireflies; at the end the map from far above, the names the town gave
(and how often one was asked for again), and from the world's own file what the decision model was told of the moon
and what it chose on those nights.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realhomes.py OUT MINUTES"""
import json, os, signal, socket, subprocess, sys, time, urllib.request, shutil, collections, sqlite3
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import society, tiiny
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2]); PORT = 18839; SEED = 27          # (seed 27: nearly full on the first night, full on the second)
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
data = f"{out}/tw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "Lookfield", "--seed", str(SEED), "--port", str(PORT), "--data", data, "--no-browser"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/look-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST"), timeout=20))
errs, t0, pics = [], time.time(), 0
stamp = lambda: f"{int(time.time() - t0) // 60:3d}:{int(time.time() - t0) % 60:02d}"
clock = lambda t: f"day {t // 1440 + 1} {t % 1440 // 60:02d}:{t % 60:02d}"
first = {}                             # what was seen for the first time, and when: "woodpile" -> world tick
nights = collections.defaultdict(lambda: {"lit": 0, "abed": 0, "indoors": 0, "tint": 0.0, "moon": None, "shine": 0, "glow": 0, "lights": 0})
seen = collections.Counter()           # how many looks showed it
hours = {}
try:
    for _ in range(120):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if srv.poll() is not None:
        sys.exit("the town did not start: " + open(f"{out}/look-server.log").read()[-300:])
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:300]))
        pg.on("console", lambda m: errs.append("console: " + m.text[:300]) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        def picture(name):
            global pics
            pics += 1; pg.screenshot(path=f"{out}/look-{pics:02d}-{name}.png")
        start = get("/api/world")["last"]
        c = A("A.W.center")
        W(f"(w.flyTo({c[0]}, {c[1]}), w.zoomTo(1.15))")
        pg.click("#speed .btn:has-text('Auto')"); pg.wait_for_timeout(1200)
        print(f"  {stamp()}  the world: {dict((k, get('/api/world')[k]) for k in ('auto', 'pace', 'seconds_per_tick', 'quick'))}", flush=True)
        last_min, taken = -1, set()
        def once(what, t, extra=""):
            if what not in first:
                first[what] = t
                print(f"  {stamp()}  {clock(t)}  first seen: {what}{' ' + extra if extra else ''}", flush=True)
                return True
        while time.time() - t0 < minutes * 60:
            now = time.time() - t0
            cur = A("A.cur ? {t: A.cur.t, age: A.cur.age_name, paused: A.S.paused, why: A.S.why, n: A.cur.bots.length, tick: A.W.seconds_per_tick, passing: A.S.passing, clock: A.cur.clock, "
                    "known: A.cur.bots.filter(b => b.trade).map(b => b.name + ' (' + b.trade + ')'), meet: A.cur.meet ? [A.cur.meet.kind || 'assembly', A.cur.meet.open] : null} : null")
            if not cur:
                pg.wait_for_timeout(500); continue
            t = cur["t"]
            hours.setdefault(t // 60, now)
            sh = W("({patina: w.shown.patina, loads: w.shown.loads, poses: w.shown.poses, wild: w.shown.wild, night: w.shown.night, lit: w.shown.lit.length, abed: w.shown.abed, indoors: w.shown.indoors.length, lights: w.shown.lights})")
            for hid, things in (sh["patina"] or {}).items():
                for thing in things:
                    if once(thing, t, f"at {hid}") and "homes" not in taken and len(first) >= 2:
                        taken.add("homes"); pg.wait_for_timeout(600); picture("homes")
            for what in set((sh["loads"] or {}).values()): seen[f"a load of {what}"] += 1; once(f"a load of {what}", t)
            for what in set((sh["poses"] or {}).values()):
                seen[what] += 1
                if once(what, t) and what not in taken:
                    taken.add(what); pg.wait_for_timeout(500); picture(what)
            wild = sh["wild"] or {}
            for what, n in (("butterflies", wild.get("flies", 0)), ("a fish rising", int(bool(wild.get("fish")))), ("fireflies", wild.get("glow", 0))):
                if n: seen[what] += 1; once(what, t)
            if cur["known"]: once("known for a trade: " + ", ".join(cur["known"]), t)
            nt = sh["night"] or {}
            if cur["clock"]["night"] and nt.get("dark", 0) == 1:
                nd = nights[(t - 360) // 1440]         # (the night that began on that day)
                nd.update(lit=max(nd["lit"], sh["lit"]), abed=max(nd["abed"], sum((sh["abed"] or {}).values())), indoors=max(nd["indoors"], sh["indoors"]), tint=nt.get("tint", 0), moon=cur["clock"].get("moon"),
                          shine=max(nd["shine"], nt.get("shine", 0)), glow=max(nd["glow"], wild.get("glow", 0)), lights=max(nd["lights"], sh["lights"]))
                if "night" not in taken and sh["lit"] >= 1 and sum((sh["abed"] or {}).values()) >= 2:
                    taken.add("night"); picture("night")
            minute = int(now // 60)
            if minute != last_min and minute % 5 == 0:
                last_min = minute
                print(f"  {stamp()}  {clock(t)}, a {cur['age']} of {cur['n']}, {cur['tick']} s a minute, moon {cur['clock'].get('moon')}" + (f" | waiting: {cur['why']}" if cur["paused"] else ""), flush=True)
            pg.wait_for_timeout(450)
        tiny = A("A.S.tiiny || {}")
        righted = A("(A.S.thoughts || {}).righted || {}")
        picture("end")
        W("w.zoomTo(0.4)"); pg.wait_for_timeout(5200)
        themap = W("w.shown.map")
        picture("map")
        b.close()
    w = get("/api/world")
    frame = get("/api/frame?nodes=1")
    db = sqlite3.connect(f"file:{data}/lookfield.db?mode=ro", uri=True)       # everything that happened, read from the world's own file
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events ORDER BY n")]
    used = db.execute("SELECT purpose, SUM(n), ROUND(SUM(seconds), 1), SUM(written) FROM usage GROUP BY purpose ORDER BY 2 DESC").fetchall()
    told = db.execute("SELECT tick, bot, prompt, answer FROM asks WHERE purpose = 'choice' ORDER BY n").fetchall()
    db.close()
    span = w["last"] - start
    days = span / 1440
    night = lambda t: t % 1440 >= 1320 or t % 1440 < 360
    print(f"\n== {w['name']}: {clock(w['last'])}; {len(frame['bots'])} inhabitants; a {frame.get('age_name')}; {span / 60:.1f} world hours ({days:.2f} days) in {minutes:.0f} minutes: {minutes / max(0.01, days):.1f} minutes a world day")
    chose = [e for e in ev if e["k"] == "choose"]
    at_night = [e for e in chose if night(e["t"])]
    print(f"   choices: {len(chose)}, that is {len(chose) / max(0.01, days):.0f} a world day; at night {len(at_night)} ({100 * len(at_night) / max(1, len(chose)):.0f}%)")
    print("   seen for the first time:", {k: clock(v) for k, v in sorted(first.items(), key=lambda kv: kv[1])})
    print("   looks that showed it:", dict(seen.most_common()))
    print("   round the homes at the end:", json.dumps(sh["patina"]))
    for d, nd in sorted(nights.items()):
        print(f"   the night after day {d + 1}: moon {nd['moon']}, tint {nd['tint']}; windows lit at most {nd['lit']}, asleep indoors at most {nd['indoors']}; lights on the ground {nd['lights']}; the moon on {nd['shine']} tiles of water; fireflies at most {nd['glow']}")
    by_moon = collections.defaultdict(collections.Counter)
    intent = {(e["t"], e["bot"]): e["intent"].split(":")[0] for e in chose}
    for tick, bot, prompt, answer in told:
        if night(tick):
            said = "a full moon" if "The moon is full tonight." in (prompt or "") else "no moon" if "There is no moon tonight." in (prompt or "") else "nothing said of the moon"
            by_moon[said][intent.get((tick, bot), "?")] += 1
    print("   chosen at night, by what the model was told of the moon:", {k: dict(v.most_common(6)) for k, v in by_moon.items()})
    named = [(e["kind"], e["name"]) for e in ev if e["k"] == "named"]
    print(f"   names the town gave: {named}; saying another thing: {[(k, n) for k, n in named if society.misnamed(n, k)]}; asked for anew: {righted.get('named anew', 0)}, left unnamed: {righted.get('left unnamed', 0)}")
    print("   the map from far above:", json.dumps(themap))
    print("   built:", [(e["t"] // 1440 + 1, e["kind"]) for e in ev if e["k"] == "built"])
    print("   asked of the models (purpose, how often, seconds, tokens written):", used)
    print("   the town's models:", {k: tiny.get(k) for k in ("chat_s", "decision_s", "chats", "decisions", "hour", "budget")})
    print("   page errors:", errs[:5] or "none")
finally:
    try: print("\nat work on the Tiiny just now:", dev.in_use(), flush=True)
    except Exception as e: print("(could not ask who is at work:", e, ")")
    if srv.poll() is None:
        srv.send_signal(signal.SIGINT)
        try: srv.wait(240)
        except Exception: print("the town did not stop in four minutes: stopped by force"); srv.kill()
    time.sleep(3)
    after, _ = dev.running()
    print("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
    print("server log, last lines:\n" + "".join(open(f"{out}/look-server.log").readlines()[-7:]))
