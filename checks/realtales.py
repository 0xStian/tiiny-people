"""Something happens every day (8.2) on the real Tiiny, with full minds and its page, for some minutes: a new world
grown by stand-in minds to half past four of an afternoon; then a peddler comes to the store (the Tiiny chooses what
the town buys, and the peddler calls out in its own words), a wandering bard comes to sing by the fire at half past
seven (who goes to hear it is the Tiiny's choice; the song is the chat model's), and a child wanders off into the
forest (who searches is the Tiiny's choice; the finder's words the chat model's). Its own data folder (nothing of
yours is touched); only the name "Tiiny People" is sent; what was loaded before is noted and compared afterwards, and
the town unloads only what it loaded. usage: realtales.py OUT MINUTES [days]"""
import collections, json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import engine, host, lives, minds, record, runner, tales, tiiny
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2])
DAYS = int(sys.argv[3]) if len(sys.argv) > 3 else 6
PORT = 18815
dev = tiiny.Device()
before = dev.running()
print("before:", [m.split("/")[-1] for m in before[0]], before[1], "| others busy:", dev.others_busy(), flush=True)
if before[1] or dev.others_busy():
    sys.exit("busy: not now")
data = f"{out}/rl"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
rules = host.rules_for({"map": {"shape": "valley", "size": 64, "climate": "oak"}, "seed": 47, "bots": 10, "season": "summer"})
rec, s = record.Record.create(f"{data}/taletown.db", 47, rules, "Taletown")
town = runner.Town(rec, s, minds.Scripted(47))
while s["tick"] < (DAYS - 1) * rules["day"] + 16 * 60 + 30:
    town.turn()
s["tales"] = {"n": 0, "stir": [], "last": {}, "had": {}, "now": [], "asks": [], "treasures": []}
for k in [k for k, g in (s.get("guests") or {}).items()]:
    engine._depart(s, s["guests"][k])
ev = []
ped = tales.begin(s, rules, "peddler", ev)
ped["at"] = s["tick"] + 2
bard = tales.begin(s, rules, "bard", ev)
bard["at"] = s["tick"] + 40
kid = next((b for b in s["bots"].values() if engine.botlib.stage(b, s["tick"], rules) == "child"), None) or s["bots"]["b10"]
kid.update(born=s["tick"] - 20 * rules["day"], parents=kid.get("parents") or ["b1", "b2"], hunger=5.0, energy=95.0, task=None,
           home=kid.get("home") or next(b["id"] for b in s["buildings"].values() if b["kind"] in ("shelter", "house") and b["done"]))
lost = tales.begin(s, rules, "lost", ev)
if lost:
    lost["at"] = s["tick"] + 30
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(s["tick"]),))
rec._snapshot(s)
start = s["tick"]
print(f"grown by stand-ins to day {DAYS}, 16:30: {len(s['bots'])} inhabitants; under way: {[(i['kind'], i['stage']) for i in s['tales']['now']]}; lost child: {kid['name']}", flush=True)
rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 2.0)
rec.close()
srv = subprocess.Popen([sys.executable, "-B", os.path.join(ROOT, "tiiny_people.py"), "--world", "taletown", "--data", data, "--port", str(PORT), "--no-browser"],
                       stdout=open(f"{out}/realtales-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=30))
errs, waits = [], {}
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or "/usr/lib64/chromium-browser/headless_shell", args=["--no-sandbox"])
        pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        t0, shot = time.time(), False
        while time.time() - t0 < minutes * 60:
            w = get("/api/world")
            if w["paused"]: waits[w["why"][:70]] = waits.get(w["why"][:70], 0) + 1
            if not shot and time.time() - t0 > minutes * 40:
                c = w["center"]
                pg.evaluate("([x, y]) => import('/static/js/world.js').then(w => (w.flyTo(x, y), w.zoomTo(1.0)))", c); pg.wait_for_timeout(2500)
                pg.screenshot(path=f"{out}/realtales-town.png"); shot = True
            time.sleep(2)
        w = get("/api/world")
        print(f"ran {minutes} min: from day {start // 1440 + 1} 16:30 to day {w['last'] // 1440 + 1}, {w['last'] % 1440 // 60:02d}:{w['last'] % 60:02d}")
        print("waited for:", {k: v for k, v in waits.items() if "goes on in" not in k})
        ev = get(f"/api/events?from={start}&kinds=tale,say,choose,joined,titled&limit=9000")["events"]
        names = {x["id"]: x["name"] for x in get("/api/frame")["bots"] + get("/api/frame").get("guests", [])}
        for e in [e for e in ev if e["k"] == "tale"]:
            print(f"  d{e['t'] // 1440 + 1} {e['t'] % 1440 // 60:02d}:{e['t'] % 60:02d} {e['kind']:8} {e['what']:8} " + json.dumps({k: v for k, v in e.items() if k not in ("t", "k", "kind", "what", "id", "pos")})[:220]
                  + (f" (by {e['model']})" if e.get("model") else ""))
        for e in [e for e in ev if e["k"] == "say" and e.get("topic") in ("song", "peddler", "the lost child", "the footrace", "the theft", "the star", "the old map")]:
            print(f"  {e.get('topic')}: {names.get(e['bot'], e['bot'])}: {e['text']!r}")
        chose = collections.Counter(e["intent"].split(":")[0] for e in ev if e["k"] == "choose")
        print("chosen:", {k: v for k, v in chose.items() if k in tales.TASKS}, "| of", sum(chose.values()), "choices")
        t = get("/api/tiiny")
        print("--- usage, by model and purpose:")
        for u in t["used"]: print(f"  {u['role']:9} {u['model'].split('/')[-1]:22} {u['purpose']:10} n={u['n']:4} {u['seconds'] / u['n']:.2f} s each")
        b.close()
finally:
    srv.terminate()
    try: srv.wait(40)
    except Exception: srv.kill()
    time.sleep(3)
    after = dev.running()
    log = open(f"{out}/realtales-server.log").read()
    print("after:", [m.split("/")[-1] for m in after[0]], after[1], "| as found:", sorted(after[0]) == sorted(before[0]), "| tracebacks:", log.count("Traceback"), "| page errors:", errs[:3])
