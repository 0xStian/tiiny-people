"""A town on the real Tiiny, looked at for what version 5.2 adds: a fresh town at four times the usual speed with
quick nights and voices, its page open over the land with the sound on. Noted while it runs: every walk to look
around, how much of the land has been looked at day by day, each place found (who, when, where) and the name it
got, who goes out to the places, whether anyone gets into trouble far from home; how evenly the town's minutes
arrive at the page (a choice no longer holds the town up), how long anyone stood thinking, whether two voices ever
sounded at once and how many lines stayed words; at the end the map from far above, and from the world's own file
how often a walk was chosen, how long the walks took, and what was refused.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realland.py OUT MINUTES [SEED]      (CHAT_MODEL=… in the environment: with that chat model instead of the usual one)"""
import json, os, signal, socket, subprocess, sys, time, urllib.request, shutil, collections, sqlite3
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import society, tiiny
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2]); PORT = 18845; SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 31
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
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "Farfield", "--seed", str(SEED), "--port", str(PORT), "--data", data, "--no-browser"] + (["--tiiny-config", CFG] if CFG else [])
                       + (["--chat-model", os.environ["CHAT_MODEL"]] if os.environ.get("CHAT_MODEL") else []),       # (CHAT_MODEL: another chat model than the usual one)
                       stdout=open(f"{out}/land-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
errs, t0, pics = [], time.time(), 0
stamp = lambda: f"{int(time.time() - t0) // 60:3d}:{int(time.time() - t0) % 60:02d}"
clock = lambda t: f"day {t // 1440 + 1} {t % 1440 // 60:02d}:{t % 60:02d}"
looked, lowest, seen_notes = {}, {}, []
try:
    for _ in range(120):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if srv.poll() is not None:
        sys.exit("the town did not start: " + open(f"{out}/land-server.log").read()[-300:])
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None, args=["--autoplay-policy=no-user-gesture-required"])
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:300]))
        pg.on("console", lambda m: errs.append("console: " + m.text[:300]) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        def picture(name):
            global pics
            pics += 1; pg.screenshot(path=f"{out}/land-{pics:02d}-{name}.png")
        start = get("/api/world")["last"]
        c = A("A.W.center")
        W(f"(w.flyTo({c[0]}, {c[1]}), w.zoomTo(0.8))")
        pg.click("#speed .btn:has-text('4×')"); pg.wait_for_timeout(1200)
        try:                                           # voices, with the page's speaker on: as its owner has it
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}/api/settings", data=json.dumps({"voices": True}).encode(), headers={"Content-Type": "application/json"}, method="POST"), timeout=20)
            pg.click("#sound")
        except Exception as e:
            print("  (voices could not be switched on:", e, ")", flush=True)
        S = lambda expr: pg.evaluate(f"import('/static/js/sound.js').then(s => {expr})")
        print(f"  {stamp()}  the world: {dict((k, get('/api/world')[k]) for k in ('auto', 'pace', 'seconds_per_tick', 'quick', 'voices'))}", flush=True)
        last_min, known, far_out = -1, set(), {}
        arrived, thinking, fps = {}, [], []            # when each minute of the town reached the page (ms), how many stood thinking at each look, pictures a second
        while time.time() - t0 < minutes * 60:
            now = time.time() - t0
            cur = A("A.cur ? {t: A.cur.t, age: A.cur.age_name, paused: A.S.paused, why: A.S.why, n: A.cur.bots.length, tick: A.W.seconds_per_tick, "
                    "bots: A.cur.bots.map(b => [b.id, b.name, b.task, !!b.far, b.x, b.y, Math.round(b.low)])} : null")
            if not cur:
                pg.wait_for_timeout(500); continue
            t = cur["t"]
            run = W("({at: w.play.at.slice(), ts: w.play.frames.map(f => f.t), passing: !!(w.play.frames.length && false), fps: w.runs().fps})")
            passing = A("!!A.S.passing")
            for ms, tt in zip(run["at"], run["ts"]):
                arrived.setdefault(tt, (ms, passing or cur["paused"]))
            thinking.append(sum(1 for q in cur["bots"] if not q[2]))
            fps.append(run["fps"])
            for bid, name, task, far, x, y, low in cur["bots"]:
                lowest[name] = min(lowest.get(name, 100), low)
                d = abs(x - c[0]) + abs(y - c[1])
                if d > far_out.get(name, (0,))[0]: far_out[name] = (d, clock(t), task)
            for q in W("w.thePlaces()"):
                if q["id"] not in known:
                    known.add(q["id"])
                    print(f"  {stamp()}  {clock(t)}  a place is known: {q['kind']} at {q['x']},{q['y']}", flush=True)
                    W(f"(w.flyTo({q['x']}, {q['y']}), w.zoomTo(1.8))"); pg.wait_for_timeout(2600); picture(q["kind"]); W(f"(w.flyTo({c[0]}, {c[1]}), w.zoomTo(0.8))")
            n = " | ".join(pg.locator("#notices .notice").all_inner_texts())
            for line in n.split(" | "):
                if any(word in line for word in ("has found", "has seen", "called the", "From the crag", "as was seen")) and line not in seen_notes:
                    seen_notes.append(line); print(f"  {stamp()}  {clock(t)}  notice: {line[:200].replace(chr(10), ' ')}", flush=True)
            minute = int(now // 60)
            if minute != last_min and minute % 5 == 0:
                last_min = minute
                land = pg.evaluate("fetch('/api/town?t=live').then(r => r.json()).then(d => d.land)") or {}
                looked[t // 1440 + 1] = f"{land.get('seen')} of {land.get('parts')}"
                print(f"  {stamp()}  {clock(t)}, a {cur['age']} of {cur['n']}, {cur['tick']} s a minute; looked at {land.get('seen')} of {land.get('parts')} parts; places known {len(land.get('places') or [])} of {land.get('there')}"
                      + (f" | waiting: {cur['why']}" if cur["paused"] else ""), flush=True)
            pg.wait_for_timeout(450)
        tiny = A("A.S.tiiny || {}")
        righted = A("(A.S.thoughts || {}).righted || {}")
        unspoken = A("(A.S.thoughts || {}).unspoken")
        heard = S("({played: s.voices.played, dropped: s.voices.dropped, most: s.voices.most, log: s.voices.log.map(e => [Math.round(e.start), Math.round(e.end)])})")
        how = W("w.runs()")
        land = pg.evaluate("fetch('/api/town?t=live').then(r => r.json()).then(d => d.land)") or {}
        picture("end")
        W("w.zoomTo(0.36)"); pg.wait_for_timeout(5200)
        themap = W("w.shown.map")
        picture("map")
        b.close()
    w = get("/api/world")
    frame = get("/api/frame?nodes=1")
    db = sqlite3.connect(f"file:{data}/farfield.db?mode=ro", uri=True)       # everything that happened, read from the world's own file
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events ORDER BY n")]
    used = db.execute("SELECT purpose, SUM(n), ROUND(SUM(seconds), 1), SUM(written) FROM usage GROUP BY purpose ORDER BY 2 DESC").fetchall()
    told = db.execute("SELECT tick, bot, prompt FROM asks WHERE purpose = 'choice' ORDER BY n").fetchall()
    db.close()
    span = w["last"] - start
    days = span / 1440
    night = lambda t: t % 1440 >= 1320 or t % 1440 < 360
    name = {x["id"]: x["name"] for x in frame["bots"]}
    print(f"\n== {w['name']} (seed {SEED}): {clock(w['last'])}; {len(frame['bots'])} inhabitants; a {frame.get('age_name')}; {span / 60:.1f} world hours ({days:.2f} days) in {minutes:.0f} minutes: {minutes / max(0.01, days):.1f} minutes a world day")
    chose = [e for e in ev if e["k"] == "choose"]
    kinds = collections.Counter(e["intent"].split(":")[0] for e in chose)
    print(f"   choices: {len(chose)}, that is {len(chose) / max(0.01, days):.0f} a world day; at night {sum(1 for e in chose if night(e['t']))}; by kind: {dict(kinds.most_common(12))}")
    walks = [e for e in chose if e["intent"] == "explore"]
    offered = sum(1 for _, _, p in told if "where nobody has looked yet" in (p or ""))
    ended = [e for e in ev if e["k"] == "done" and e["what"] == "explore"]
    took = []
    for e in ended:
        begun = max((x["t"] for x in walks if x["bot"] == e["bot"] and x["t"] <= e["t"]), default=None)
        if begun is not None: took.append(e["t"] - begun)
    print(f"   walks to look around: chosen {len(walks)} times ({100 * len(walks) / max(1, len(chose)):.0f}% of all choices, {len(walks) / max(0.01, days):.0f} a world day); the walk to where nobody has looked was on offer in {offered} of {len(told)} choices; "
          f"finished {len(ended)}, of which somewhere new {sum(1 for e in ended if e.get('new'))}; minutes a finished walk took: {sorted(took)[::max(1, len(took) // 10)]}")
    print(f"   the land: {land.get('seen')} of {land.get('parts')} parts looked at (9 at the start); day by day: {looked}")
    found = [e for e in ev if e["k"] == "discovered"]
    print("   places found:", [(clock(e["t"]), name.get(e["bot"], e["bot"]), e["kind"], e["way"], e["far"], e.get("how", "")) for e in found], f"of {land.get('there')}")
    named = [e for e in ev if e["k"] == "named"]
    print("   names given to places:", [(e["kind"], e["name"]) for e in named if e.get("mark")], "| to buildings:", [(e["kind"], e["name"]) for e in named if not e.get("mark")],
          f"| saying another thing or only what it is: {[(e['kind'], e['name']) for e in named if society.name_again(e['name'], e['kind'])]}; asked for anew: {righted.get('named anew', 0)}, left unnamed: {righted.get('left unnamed', 0)}")
    print("   out at a place:", dict(collections.Counter(e["kind"] for e in ev if e["k"] == "visited")), "| chosen:", kinds.get("outing", 0), "| seen from the crag:", [clock(e["t"]) for e in ev if e["k"] == "sighted"])
    said = [e for e in ev if e["k"] == "say" and e.get("topic") in ("a find", "the old stones")]
    print("   talk about it:", [(e["topic"], name.get(e["bot"], e["bot"]), e["text"][:140]) for e in said][:6])
    print("   refused:", dict(collections.Counter(e["intent"].split(":")[0] for e in ev if e["k"] == "refused")), "| died:", [(e["name"], e["why"]) for e in ev if e["k"] == "died"])
    # how evenly the town's minutes arrived at the page, at four times the usual speed (0.5 s a minute): by day, without the nights that pass quickly and the times the town stood still for another app
    ts = sorted(arrived)
    gaps = sorted((arrived[b][0] - arrived[a][0]) / 1000 for a, b in zip(ts, ts[1:]) if b == a + 1 and not arrived[a][1] and not arrived[b][1])
    if gaps:
        pick = lambda q: gaps[min(len(gaps) - 1, int(len(gaps) * q))]
        print(f"   the town's minutes at the page ({len(gaps)} of them, set to 0.5 s): median {pick(0.5):.2f} s, nine in ten within {pick(0.9):.2f} s, 99 in 100 within {pick(0.99):.2f} s, the longest {gaps[-1]:.1f} s; "
              f"over 1 s: {sum(1 for g in gaps if g > 1)} ({100 * sum(1 for g in gaps if g > 1) / len(gaps):.1f}%), over 2 s: {sum(1 for g in gaps if g > 2)}, over 4 s: {sum(1 for g in gaps if g > 4)}")
    waits = []                                         # from the end of what someone did to the minute its next choice was carried out
    free = {}
    for e in ev:
        if e["k"] == "done" and e.get("bot"): free[e["bot"]] = e["t"]
        elif e["k"] == "choose" and e["bot"] in free: waits.append(e["t"] - free.pop(e["bot"]))
    waits.sort()
    if waits:
        print(f"   minutes of the town between the end of one thing and the choice of the next ({len(waits)} choices): median {waits[len(waits) // 2]}, nine in ten within {waits[int(len(waits) * 0.9)]}, the longest {waits[-1]}; "
              f"standing and thinking at any one look: {sum(thinking) / max(1, len(thinking)):.2f} of {len(frame['bots'])} on average, {max(thinking)} at the most")
    over = [(p, q) for p, q in zip(heard["log"], heard["log"][1:]) if p[1] and q[0] < p[1] - 5]
    print(f"   voices: {heard['played']} lines heard, {heard['most']} at once at the most, {len(over)} begun before the one before had ended; {heard['dropped']} not said because their turn came too late; "
          f"{unspoken} lines of other talks stayed words; spoken lines in the story: {sum(1 for e in ev if e['k'] == 'say' and e.get('voice'))} of {sum(1 for e in ev if e['k'] == 'say')}")
    print(f"   the page (a test browser that draws without a graphics card): {sorted(fps)[len(fps) // 2] if fps else '?'} pictures a second at the median; at the end {how}")
    print("   the lowest anyone's need got (100 is well; hunger, tiredness or health, whichever is worst):", dict(sorted(lowest.items(), key=lambda kv: kv[1])[:5]), "| furthest from the middle:", dict(sorted(far_out.items(), key=lambda kv: -kv[1][0])[:4]))
    print("   the notices the page showed of it:", seen_notes)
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
    print("server log, last lines:\n" + "".join(open(f"{out}/land-server.log").readlines()[-7:]))
