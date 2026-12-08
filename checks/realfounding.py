"""A world of 8.0 on the real Tiiny, with full minds and its page, for some minutes: made the way the world maker makes
one, its founders come in at the edge of the land and each is asked where to settle; one of them says a few words; the
town begins to grow where its builders choose. Its own data folder (nothing of yours is touched); only the name
"Tiiny People" is sent; what was loaded before is noted and compared afterwards, and the town unloads only what it
loaded. usage: realfounding.py OUT MINUTES [climate]"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2])
climate = sys.argv[3] if len(sys.argv) > 3 else None
PORT = 18812
dev = tiiny.Device()
before = dev.running()
print("before:", [m.split("/")[-1] for m in before[0]], before[1], "| others busy:", dev.others_busy(), flush=True)
if before[1] or dev.others_busy():
    sys.exit("busy: not now")
data = f"{out}/rf"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
srv = subprocess.Popen([sys.executable, "-B", os.path.join(ROOT, "tiiny_people.py"), "--data", data, "--port", str(PORT), "--no-browser"],
                       stdout=open(f"{out}/realfounding-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=30))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(),
                                                                                  headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="POST"), timeout=120))
errs, waits = [], {}
try:
    for _ in range(80):
        try: get("/api/worlds"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or "/usr/lib64/chromium-browser/headless_shell", args=["--no-sandbox"])
        pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        spec = {"name": "Newholm", "seed": 8080, "minds": "tiiny", "bots": 10, "map": dict({"shape": "lakeside", "size": 64}, **({"climate": climate} if climate else {}))}
        t_made = time.time()
        made = post("/api/worlds", spec)
        print("made:", made, flush=True)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        fr = get("/api/frame")
        if fr.get("arriving"):
            s = fr["arriving"]["sites"]
            pg.evaluate("([x, y]) => import('/static/js/world.js').then(w => (w.flyTo(x, y), w.zoomTo(0.55)))", [sum(q["x"] for q in s) / len(s), sum(q["y"] for q in s) / len(s)])
            pg.wait_for_timeout(1500); pg.screenshot(path=f"{out}/real-arriving.png")
            print("arriving, places:", [q["why"] for q in s], flush=True)
        t0 = time.time(); founded_at = None; shot = False
        while time.time() - t0 < minutes * 60:
            w = get("/api/world")
            if w["paused"]: waits[w["why"][:70]] = waits.get(w["why"][:70], 0) + 1
            if founded_at is None and w.get("founded"):
                founded_at = time.time() - t_made
                pg.wait_for_timeout(2500); pg.screenshot(path=f"{out}/real-founded.png")
            if not shot and time.time() - t0 > minutes * 45:
                c = get("/api/world")["center"]
                pg.evaluate("([x, y]) => import('/static/js/world.js').then(w => (w.flyTo(x, y), w.zoomTo(0.9)))", c); pg.wait_for_timeout(2500)
                pg.screenshot(path=f"{out}/real-town.png"); shot = True
            time.sleep(2)
        w = get("/api/world")
        print(f"ran {minutes} min: tick {w['last']} (day {w['last'] // 1440 + 1}, {w['last'] % 1440 // 60:02d}:{w['last'] % 60:02d}); founded after {founded_at and round(founded_at)} s; paused now: {w['paused']} {w['why'][:80]}")
        print("waited for:", {k: v for k, v in waits.items() if "goes on in" not in k})
        ev = get("/api/events?from=0&kinds=founded,say,site,built,plan&limit=9000")["events"]
        names = {x["id"]: x["name"] for x in get("/api/frame")["bots"]}
        f = next((e for e in ev if e["k"] == "founded"), None)
        if f:
            print(f"founded: place {f['site'] + 1}, {f['why']!r}; {f['for']} of {f['of']} for it; votes {f['votes']}")
        for e in [e for e in ev if e["k"] == "say" and e.get("topic") == "the founding"]:
            print(f"  the founding, {names.get(e['bot'])} to all: {e['text']!r}")
        cx, cy = w["center"]
        for e in [e for e in ev if e["k"] in ("site", "built")][:24]:
            print(f"  d{e['t'] // 1440 + 1} {e['t'] % 1440 // 60:02d}:{e['t'] % 60:02d} {e['k']:5} {e['kind']:13} at {e['pos'][0] - cx:+d},{e['pos'][1] - cy:+d} from the middle, by {names.get(e.get('bot'), e.get('bot'))}")
        for e in [e for e in ev if e["k"] == "plan"][:4]:
            print(f"  plan, {names.get(e.get('bot'))}: {e.get('text')}")
        t = get("/api/tiiny")
        print("--- usage, by model and purpose:")
        for u in t["used"]: print(f"  {u['role']:9} {u['model'].split('/')[-1]:22} {u['purpose']:10} n={u['n']:4} {u['seconds'] / u['n']:.2f} s each")
        pg.screenshot(path=f"{out}/real-end.png")
        b.close()
finally:
    srv.terminate()
    try: srv.wait(40)
    except Exception: srv.kill()
    time.sleep(3)
    after = dev.running()
    log = open(f"{out}/realfounding-server.log").read()
    print("after:", [m.split("/")[-1] for m in after[0]], after[1], "| as found:", sorted(after[0]) == sorted(before[0]), "| tracebacks:", log.count("Traceback"), "| page errors:", errs[:3])
