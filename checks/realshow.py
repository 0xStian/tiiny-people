"""A town on the real Tiiny, watched the way version 5.0 means it to be watched: a fresh town with its page open in
watch mode (so at its own speed, with quick nights). Noted while it runs: what the director shows and says, the pace
of the world, how long each night takes; and at the end, from the world's own file: how many choices were asked for a
world day and how many of them at night (before 5.0: about 290 a day, a third of them at night), what was written
while the town slept, and what the models were asked.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realshow.py OUT MINUTES [voices]"""
import json, os, signal, subprocess, sys, time, urllib.request, shutil, collections, sqlite3
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2]); voices = "voices" in sys.argv[3:]; PORT = 18833
os.makedirs(out, exist_ok=True)
CFG = os.environ.get("TIINY_CONFIG")                   # (a stand-in's, to try the script itself)
dev = tiiny.Device(CFG or tiiny.CONFIG)
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| others at work:", busy, flush=True)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
import socket
with socket.socket() as probe:
    if probe.connect_ex(("127.0.0.1", PORT)) == 0:
        sys.exit(f"something already answers on port {PORT}: an earlier town of this script is still running")
data = f"{out}/tw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "Showfield", "--seed", "21", "--port", str(PORT), "--data", data, "--no-browser"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/show-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST"), timeout=20))
errs, t0, pics = [], time.time(), 0
stamp = lambda: f"{int(time.time() - t0) // 60:3d}:{int(time.time() - t0) % 60:02d}"
clock = lambda t: f"day {t // 1440 + 1} {t % 1440 // 60:02d}:{t % 60:02d}"
shots, paces, hours = [], [], {}        # [real second, kind, caption]; [real second, seconds a tick, passing]; world hour -> the real second it began
try:
    for _ in range(120):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if srv.poll() is not None:                 # (the port was taken: whatever answers there is not this town)
        sys.exit("the town did not start: " + open(f"{out}/show-server.log").read()[-300:])
    if voices:
        print("voices:", post("/api/settings", {"voices": True}), flush=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None, args=["--autoplay-policy=no-user-gesture-required"])
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:300]))
        pg.on("console", lambda m: errs.append("console: " + m.text[:300]) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/watch.js').then(w => {expr})")
        def picture(name):
            global pics
            pics += 1; pg.screenshot(path=f"{out}/show-{pics:02d}-{name}.png")
        start = get("/api/world")["last"]
        if voices:
            pg.click("#sound"); pg.wait_for_timeout(300)
        pg.click("#watch"); pg.wait_for_timeout(1500)
        print(f"  {stamp()}  watch mode: {W('w.state.on')}; the world: {dict((k, get('/api/world')[k]) for k in ('auto', 'pace', 'seconds_per_tick', 'quick'))}", flush=True)
        heard, last_min, taken = 0, -1, set()
        while time.time() - t0 < minutes * 60:
            if voices and time.time() - heard > 5:
                heard = time.time()
                try: post("/api/listening", {"on": True})
                except Exception: pass
            now = time.time() - t0
            cur = A("A.cur ? {t: A.cur.t, age: A.cur.age_name, paused: A.S.paused, why: A.S.why, n: A.cur.bots.length, tick: A.W.seconds_per_tick, passing: A.S.passing, asleep: A.cur.bots.filter(b => b.task === 'rest').length} : null")
            if not cur:
                pg.wait_for_timeout(500); continue
            hours.setdefault(cur["t"] // 60, now)
            s = W("[w.state.on, w.state.shot && w.state.shot.kind, w.state.caption]")
            if not s[0]:                               # (should the page have been touched: back into watch mode)
                pg.click("#watch"); pg.wait_for_timeout(800); continue
            if s[1] and (not shots or shots[-1][1:] != s[1:]):
                shots.append([now, s[1], s[2]])
                if s[1] not in taken and s[1] in ("talk", "gathering", "night", "wander", "built", "site", "rift", "guest", "born"):
                    taken.add(s[1]); pg.wait_for_timeout(1200); picture(s[1])
                if s[1] in ("gathering", "rift", "born", "died", "guest", "wolves", "night") or (s[1] == "talk" and ": " in (s[2] or "") and len([x for x in shots if x[1] == "talk"]) % 6 == 1):
                    print(f"  {stamp()}  {clock(cur['t'])}  [{s[1]}] {s[2]}", flush=True)
            p = [cur["tick"], bool(cur["passing"])]
            if not paces or paces[-1][1:] != p:
                paces.append([now] + p)
                if cur["passing"]:
                    print(f"  {stamp()}  {clock(cur['t'])}  everyone is asleep: the night passes", flush=True)
                    pg.wait_for_timeout(400); picture("night-passes")
                elif len(paces) > 1 and paces[-2][2]:
                    print(f"  {stamp()}  {clock(cur['t'])}  someone is up: back to {cur['tick']} s a minute ({cur['asleep']} of {cur['n']} asleep)", flush=True)
            minute = int(now // 60)
            if minute != last_min and minute % 5 == 0:
                last_min = minute
                print(f"  {stamp()}  {clock(cur['t'])}, a {cur['age']} of {cur['n']}, {cur['tick']} s a minute" + (f" | waiting: {cur['why']}" if cur["paused"] else ""), flush=True)
            pg.wait_for_timeout(400)
        tiny = A("A.S.tiiny || {}")
        picture("end")
        pg.mouse.move(700, 430); pg.mouse.down(); pg.mouse.up(); pg.wait_for_timeout(1200)        # a touch: the page comes back
        back = get("/api/world")
        print(f"  {stamp()}  a touch: watching {W('w.state.on')}; the world: {dict((k, back[k]) for k in ('auto', 'pace', 'seconds_per_tick'))}", flush=True)
        b.close()
    w = get("/api/world")
    frame = get("/api/frame?nodes=1")
    db = sqlite3.connect(f"file:{data}/showfield.db?mode=ro", uri=True)       # everything that happened, read from the world's own file
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events ORDER BY n")]
    used = db.execute("SELECT purpose, SUM(n), ROUND(SUM(seconds), 1), SUM(written) FROM usage GROUP BY purpose ORDER BY 2 DESC").fetchall()
    asks = db.execute("SELECT tick, purpose FROM asks ORDER BY n").fetchall()
    db.close()
    span = w["last"] - start
    days = span / 1440
    night = lambda t: t % 1440 >= 1320 or t % 1440 < 360
    print(f"\n== {w['name']}: {clock(w['last'])}; {len(frame['bots'])} inhabitants; a {frame.get('age_name')}; {span / 60:.1f} world hours ({days:.2f} days) in {minutes:.0f} minutes: {minutes / max(0.01, days):.1f} minutes a world day")
    chose = [e for e in ev if e["k"] == "choose"]
    kinds = collections.Counter(e["intent"].split(":")[0] for e in chose)
    at_night = [e for e in chose if night(e["t"])]
    print(f"   choices: {len(chose)}, that is {len(chose) / max(0.01, days):.0f} a world day; at night {len(at_night)} ({100 * len(at_night) / max(1, len(chose)):.0f}%); to sleep {kinds['rest']} ({100 * kinds['rest'] / max(1, len(chose)):.0f}%)")
    print("   by kind:", dict(kinds.most_common(20)))
    print("   chosen at night:", dict(collections.Counter(e["intent"].split(":")[0] for e in at_night).most_common(8)))
    by_night = collections.Counter(p for t, p in asks if night(t))
    print("   asked of the models at night (purpose: how often):", dict(by_night.most_common(12)))
    # each night: how long it took, and how long of that it passed quickly
    quick = [(paces[i][0], paces[i + 1][0] if i + 1 < len(paces) else minutes * 60) for i in range(len(paces)) if paces[i][2]]
    for d in sorted({h // 24 for h in hours}):
        h0, h1 = d * 24 + 22, d * 24 + 30
        if h0 in hours and h1 in hours:
            a, z = hours[h0], hours[h1]
            fast = sum(max(0, min(z, q1) - max(a, q0)) for q0, q1 in quick)
            print(f"   the night after day {d + 1}: {z - a:.0f} s from ten to six, of which {fast:.0f} s passing quickly")
    day_hours = [hours[h + 1] - hours[h] for h in hours if h + 1 in hours and 6 <= h % 24 < 22]
    print(f"   a world hour by day: {sum(day_hours) / max(1, len(day_hours)):.0f} s on average ({len(day_hours)} hours)")
    spent = collections.Counter()
    for i, (t, tick, passing) in enumerate(paces):
        spent["the night passing" if passing else f"{tick} s a minute"] += (paces[i + 1][0] if i + 1 < len(paces) else minutes * 60) - t
    print("   real seconds at each pace:", {k: round(v) for k, v in spent.most_common()})
    shown = collections.Counter()
    for i, (t, kind, cap) in enumerate(shots):
        shown[kind] += (shots[i + 1][0] if i + 1 < len(shots) else minutes * 60) - t
    cuts = collections.Counter(kind for i, (t, kind, cap) in enumerate(shots) if i == 0 or shots[i - 1][1] != kind or kind in ("talk", "wander"))
    print("   what the director showed (seconds):", {k: round(v) for k, v in shown.most_common()})
    talks = [s for s in shots if s[1] == "talk"]
    print(f"   talk shots: {len({s[2].split(':')[0] for s in talks})}; with what it was about in the line: {len({s[2] for s in talks if ': ' in s[2]})}; talks in the town: {sum(1 for e in ev if e['k'] == 'greet')}")
    for s in [x for x in shots if x[1] == "talk" and ": " in x[2]][:8]: print("      " + s[2])
    for s in [x for x in shots if x[1] in ("gathering", "rift", "born", "guest", "built", "site")][:14]: print(f"      [{s[1]}] {s[2]}")
    print("   built:", [(e["t"] // 1440 + 1, e["kind"]) for e in ev if e["k"] == "built"])
    print("   asked of the models (purpose, how often, seconds, tokens written):", used)
    print("   the town's models:", {k: tiny.get(k) for k in ("chat_s", "decision_s", "chats", "decisions", "hour", "budget")})
    print("   page errors:", errs[:5] or "none")
finally:
    try: print("\nat work on the Tiiny just now:", dev.in_use(), flush=True)
    except Exception as e: print("(could not ask who is at work:", e, ")")
    srv.send_signal(signal.SIGINT)
    try: srv.wait(240)                     # (giving back five models takes longer than a minute)
    except Exception: print("the town did not stop in four minutes: stopped by force"); srv.kill()
    time.sleep(3)
    after, _ = dev.running()
    print("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
    print("server log, last lines:\n" + "".join(open(f"{out}/show-server.log").readlines()[-7:]))
