"""A town on the real Tiiny on a day on which a lot comes from outside (a world prepared for it, see wildprep.py: a
winter morning in a town with a pen, a wild flock on the meadows, towers but no closed wall; the trader comes at nine,
a stranger at two, the bell rings at five, and wolves come every night), with its page open, watched through that day
and the days after: who goes to talk to the trader and what is said, whether the sheep are herded home and shorn, how
the town answers the stranger, and what happens when the wolves come: does anyone keep watch?
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realwild.py OUT MINUTES [voices]"""
import json, os, signal, subprocess, sys, time, urllib.request, shutil, collections, sqlite3
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from town import tiiny
from playwright.sync_api import sync_playwright
import wildprep
out, minutes = sys.argv[1], float(sys.argv[2]); voices = "voices" in sys.argv[3:]; PORT = 18829
os.makedirs(out, exist_ok=True)
CFG = os.environ.get("TIINY_CONFIG")                   # (a stand-in's, to try the script itself)
dev = tiiny.Device(CFG or tiiny.CONFIG)
PACE = os.environ.get("TOWN_PACE", "0.5")
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| others at work:", busy, flush=True)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
data = f"{out}/tw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
P = wildprep.town(data, pace=float(PACE))
state, pen, fire, store, flock = P["state"], P["pen"], P["fire"], P["store"], P["flock"]
cx, cy = state["center"]
print(f"prepared: Wildwood on the morning of its fifth day, a winter day; a pen with two sheep, a wild flock of four at {flock}, {len(P['towers'])} towers standing, the wall not closed", flush=True)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "wildwood", "--port", str(PORT), "--pace", PACE, "--data", data, "--no-browser"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/wild-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="POST"), timeout=20))
WATCH = "guest,trade,wolves,bitten,raid,taken,herded,sheared,lambs,joined,turned,assembly,bell,dispersed,custom,say,site,built,named,born,died,age,done"
errs, shots, t0 = [], 0, time.time()
stamp = lambda: f"{int(time.time() - t0) // 60:3d}:{int(time.time() - t0) % 60:02d}"
try:
    for _ in range(120):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if voices:
        print("voices:", post("/api/settings", {"voices": True}), flush=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None, args=["--autoplay-policy=no-user-gesture-required"])
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:300]))
        pg.on("console", lambda m: errs.append("console: " + m.text[:300]) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        def shot(name, x=None, y=None, z=1.5, wait=1600):
            global shots
            if x is not None:
                W(f"w.flyTo({x}, {y}, {z})"); pg.wait_for_timeout(wait)
            shots += 1; pg.screenshot(path=f"{out}/wild-{shots:02d}-{name}.png")
        start = get("/api/world")["last"]
        seen, last_min, heard, names = start, -1, 0, {}
        while time.time() - t0 < minutes * 60:
            if voices and time.time() - heard > 5:
                heard = time.time()
                try: post("/api/listening", {"on": True})
                except Exception: pass
            cur = A("A.cur ? {t: A.cur.t, age: A.cur.age_name, paused: A.S.paused, why: A.S.why, names: A.names, wolves: !!A.cur.wolves, n: A.cur.bots.length, guests: (A.cur.guests || []).map(g => [g.id, g.guest, g.x, g.y, g.here])} : null")
            if not cur:
                pg.wait_for_timeout(500); continue
            names.update(cur["names"])
            minute = int((time.time() - t0) // 60)
            if minute != last_min and minute % 4 == 0:
                last_min = minute
                print(f"  {stamp()}  day {cur['t'] // 1440 + 1}, {cur['t'] % 1440 // 60:02d}:{cur['t'] % 60:02d}, a {cur['age']} of {cur['n']}" + (", wolves about" if cur["wolves"] else "") + (f" | waiting: {cur['why']}" if cur["paused"] else ""), flush=True)
                if minute % 8 == 0:
                    shot("town", cx, cy, 1.0, 1300)
            try:
                events = get(f"/api/events?from={seen + 1}&kinds={WATCH}&limit=400")["events"]
            except Exception as e:
                print(f"  {stamp()}  (no answer from the town's own page: {e})", flush=True); events = []
            for e in events:
                seen = max(seen, e["t"])
                n = lambda bid: names.get(bid, bid)
                when = f"day {e['t'] // 1440 + 1} {e['t'] % 1440 // 60:02d}:{e['t'] % 60:02d}"
                k = e["k"]
                if k == "guest":
                    print(f"  {stamp()}  {when}  {e['kind']} {e['name']} {e['what']}" + (" (again)" if e.get("again") else ""), flush=True)
                    if e["what"] == "came": shot(e["kind"], e["pos"][0], e["pos"][1], 1.6)
                elif k == "trade": print(f"  {stamp()}  {when}  the trader took {e['took']} from the store and left {e['gave']}", flush=True); shot("trade", e["pos"][0], e["pos"][1], 1.8)
                elif k == "wolves":
                    print(f"  {stamp()}  {when}  wolves: {e['what']}" + (f" ({e.get('n')})" if e.get("n") else "") + (f", {n(e['bot'])} keeps watch" if e.get("bot") else ""), flush=True)
                    if e["what"] != "gone": shot("wolves-" + e["what"], e["pos"][0], e["pos"][1], 1.6)
                elif k in ("bitten", "raid", "taken"):
                    print(f"  {stamp()}  {when}  {'a wolf bit ' + n(e['bot']) if k == 'bitten' else 'wolves took ' + str(e.get('food')) + ' food from the store' if k == 'raid' else 'the wolves took a sheep' + (' out of the pen' if e.get('pen') else '')}", flush=True)
                    shot(k, e["pos"][0], e["pos"][1], 1.7)
                elif k in ("herded", "sheared", "lambs"): print(f"  {stamp()}  {when}  {n(e.get('bot', ''))} {k}: {e.get('n')}", flush=True); shot(k, pen["pos"][0], pen["pos"][1], 2.0) if k != "sheared" else None
                elif k in ("joined", "turned"):
                    print(f"  {stamp()}  {when}  the stranger {e['name']} {'may stay' if k == 'joined' else 'walks on'}: {e['yes']} for, {e['no']} against" + (" (nobody answered)" if e.get("unasked") else ""), flush=True)
                    pg.wait_for_timeout(1200); shot("count")
                elif k == "done" and e.get("what") in ("watch", "flee"): print(f"  {stamp()}  {when}  {n(e['bot'])}: {e['what']} is over", flush=True)
                elif k == "done": pass
                elif k == "named": print(f"  {stamp()}  {when}  {n(e['bot'])} called the {e['kind']} “{e['name']}”", flush=True)
                elif k == "age": print(f"  {stamp()}  {when}  the town is a {e['name']} now", flush=True)
                elif k in ("site", "built"): print(f"  {stamp()}  {when}  {n(e['bot'])} {'marked out' if k == 'site' else 'finished'} a {e['kind']}", flush=True)
                elif k == "bell": print(f"  {stamp()}  {when}  the bell" + (f" ({e['kind']})" if e.get("kind") else ""), flush=True); W(f"w.flyTo({e['pos'][0]}, {e['pos'][1]}, 1.45)")
                elif k == "say" and e.get("to") == "all":
                    print(f"  {stamp()}  {when}     {n(e['bot'])} says to everyone: {e['text']}", flush=True)
                    if shots < 70: pg.wait_for_timeout(700); shot("loud")
                elif k == "say" and any(g[0] in (e["bot"], e.get("to")) for g in cur["guests"]):
                    print(f"  {stamp()}  {when}     {n(e['bot'])} to {n(e.get('to'))}" + (f" [{e['topic']}]" if e.get("topic") else "") + f": {e['text']}", flush=True)
                    if e.get("topic") and shots < 70: g0 = cur["guests"][0]; shot("talk", g0[2], g0[3], 2.0, 900)
                elif k == "say": pass
                elif k == "assembly":
                    print(f"  {stamp()}  {when}  the assembly opens: {len(e['there'])} there, {len(e['away'])} away" + (f"; {e['stranger']['name']} asks to stay ({e['stranger']['past']})" if e.get("stranger") else ""), flush=True)
                    pg.wait_for_timeout(900); shot("assembly")
                elif k == "custom": print(f"  {stamp()}  {when}  {n(e['bot'])} proposed “{e['text']}”: {e['yes']} for, {e['no']} against", flush=True)
                elif k == "dispersed": print(f"  {stamp()}  {when}  they go home; came {len(e['there'])}", flush=True)
                elif k in ("born", "died"): print(f"  {stamp()}  {when}  {e['name']} {'was born' if k == 'born' else 'died of ' + e['why']}", flush=True)
            pg.wait_for_timeout(700)
        righted = A("(A.S.thoughts || {}).righted || {}")
        tiny = A("A.S.tiiny || {}")
        shot("end", cx, cy, 1.0, 1300)
        shot("end-pen", pen["pos"][0], pen["pos"][1], 1.9)
        b.close()
    w = get("/api/world")
    frame = get("/api/frame?nodes=1")
    db = sqlite3.connect(f"file:{data}/wildwood.db?mode=ro", uri=True)       # everything that happened, read from the world's own file
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events WHERE tick >= ? ORDER BY n", (P["t"],))]
    used = db.execute("SELECT purpose, SUM(n), ROUND(SUM(seconds), 1), SUM(written) FROM usage GROUP BY purpose ORDER BY 2 DESC").fetchall()
    db.close()
    names.update({x["id"]: x["name"] for x in frame["bots"]})
    N = lambda bid: names.get(bid, bid)
    print(f"\n== {w['name']}: day {w['last'] // 1440 + 1}, {w['last'] % 1440 // 60:02d}h; {len(frame['bots'])} inhabitants; a {frame.get('age_name')}; {(w['last'] - start) / 60:.1f} world hours watched")
    beasts = frame.get("beasts") or []
    print(f"   sheep: {sum(1 for q in beasts if q['kind'] == 'sheep' and q['pen'])} in the pen, {sum(1 for q in beasts if q['kind'] == 'sheep' and not q['pen'])} wild (two and four at the start)")
    chosen = collections.Counter(e["intent"].split(":")[0] for e in ev if e["k"] == "choose")
    total = sum(chosen.values())
    print(f"   choices: {total}:", dict(chosen.most_common(30)))
    kinds = collections.Counter(e["k"] + (":" + str(e.get("what") or e.get("kind") or "") if e["k"] in ("wolves", "guest") else "") for e in ev
                                if e["k"] in ("wolves", "bitten", "raid", "taken", "fled", "herded", "sheared", "lambs", "guest", "trade", "joined", "turned"))
    print("   from outside:", dict(kinds))
    guests = {e["bot"]: e for e in ev if e["k"] == "guest" and e["what"] == "came"}
    for gid, g in guests.items():
        talks = [e for e in ev if e["k"] == "greet" and e.get("b") == gid]
        said = [e for e in ev if e["k"] == "say" and gid in (e["bot"], e.get("to")) and e.get("to") != "all"]
        offered = sum(1 for e in ev if e["k"] == "choose" and e["intent"] == f"talk:{gid}")
        print(f"   the {g['kind']} {g['name']}: {offered} chose to go and talk, {len(talks)} talks began, {len(said)} lines said; about: {dict(collections.Counter(e.get('topic') for e in said if e.get('topic')))}")
        for e in said[:14]: print(f"      {N(e['bot'])}: {e['text']}")
    nights = [e["t"] for e in ev if e["k"] == "wolves" and e["what"] == "came"]
    for t1 in nights:                       # each night the wolves came: what those who were woken chose, and what the model thought of keeping watch
        t2 = next((e["t"] for e in ev if e["k"] == "wolves" and e["what"] == "gone" and e["t"] > t1), t1 + 600)
        woke = [e for e in ev if e["k"] == "choose" and t1 <= e["t"] <= t1 + 30]
        odds = [e["odds"]["kind"].get("watch") for e in woke if e.get("odds", {}).get("kind") and "watch" in e["odds"]["kind"]]
        what = collections.Counter(e["intent"].split(":")[0] for e in woke)
        during = collections.Counter(e["k"] for e in ev if t1 <= e["t"] <= t2 and e["k"] in ("bitten", "raid", "taken", "fled"))
        turned = next((N(e["bot"]) for e in ev if e["k"] == "wolves" and e["what"] == "turned" and t1 <= e["t"] <= t2), None)
        print(f"   night of day {t1 // 1440 + 1}: woken, they chose {dict(what)}; keeping watch was offered to {len(odds)}, its odds {min(odds or [0]):.2f} to {max(odds or [0]):.2f}" +
              (f"; {turned} kept watch and they turned back" if turned else "; nobody kept watch") + f"; {dict(during) or 'no harm done'}; gone after {(t2 - t1)} minutes")
    for e in ev:
        if e["k"] == "assembly" and e.get("stranger"):
            t1 = e["t"]
            lines = [x for x in ev if x["k"] == "say" and x.get("to") == "all" and t1 <= x["t"] <= t1 + 160]
            end = next((x for x in ev if x["k"] in ("joined", "turned") and t1 <= x["t"] <= t1 + 200), None)
            print(f"   the stranger before the assembly ({e['stranger']['past']}):")
            for x in lines: print(f"      {N(x['bot'])}: {x['text']}")
            print("      the answer:", (f"{end['k']}, {end['yes']} for and {end['no']} against" + (f", written by {end.get('model')}" if end.get("model") else " (by who they are: no words came in time)")) if end else "none")
    topics = collections.Counter(e.get("topic") for e in ev if e["k"] == "say" and e.get("topic"))
    print("   what the talks were about:", dict(topics.most_common(22)))
    for e in ev:
        if e["k"] == "say" and e.get("topic") in ("news from elsewhere", "wolves", "new here", "news") and not any(g in (e["bot"], e.get("to")) for g in guests):
            t1 = e["t"]
            lines = [x for x in ev if x["k"] == "say" and t1 <= x["t"] <= t1 + 40 and {x["bot"], x.get("to")} == {e["bot"], e.get("to")}][:4]
            text = " ".join(l["text"] for l in lines).lower()
            if e["topic"] != "news" or any(x in text for x in ("wol", "trader", "stranger", "sheep", "lamb", "bitten", "watch")):
                print(f"   [{e['topic']}] " + " / ".join(f"{N(l['bot'])}: {l['text']}" for l in lines))
    plans = [e["text"] for e in ev if e["k"] == "plan"]
    about = [p for p in plans if any(x in p.lower() for x in ("sheep", "wool", "pen", "wol", "trader", "stranger", "watch", "tower", "herd", "flock", "lamb"))]
    print(f"   plans: {len(plans)}; of them about sheep, wolves, the trader or a stranger: {len(about)}")
    for p in about[:14]: print("     -", p[:190])
    for e in ev:
        if e["k"] == "bio" and e["bot"] in [x["bot"] for x in ev if x["k"] == "joined"]: print(f"   the newcomer's portrait: {e['text']}")
    print("   a wrong “he” or “she” put right:", righted)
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
    print("server log, last lines:\n" + "".join(open(f"{out}/wild-server.log").readlines()[-6:]))
