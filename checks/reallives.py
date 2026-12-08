"""Lives of their own (8.1) on the real Tiiny, with full minds and its page, for some minutes: a new world grown by
stand-in minds to half past six of an evening, then run on: the evening's ambitions are asked of the Tiiny, written in
the inhabitants' own words, free time is chosen, works go on. Its own data folder (nothing of yours is touched); only
the name "Tiiny People" is sent; what was loaded before is noted and compared afterwards, and the town unloads only
what it loaded. usage: reallives.py OUT MINUTES [days]"""
import collections, json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import engine, host, lives, minds, record, runner, tiiny
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2])
DAYS = int(sys.argv[3]) if len(sys.argv) > 3 else 6
PORT = 18813
dev = tiiny.Device()
before = dev.running()
print("before:", [m.split("/")[-1] for m in before[0]], before[1], "| others busy:", dev.others_busy(), flush=True)
if before[1] or dev.others_busy():
    sys.exit("busy: not now")
data = f"{out}/rl"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
rules = host.rules_for({"map": {"shape": "valley", "size": 64, "climate": "oak"}, "seed": 47, "bots": 10, "season": "summer"})
rec, s = record.Record.create(f"{data}/lifetown.db", 47, rules, "Lifetown")
town = runner.Town(rec, s, minds.Scripted(47))
while s["tick"] < (DAYS - 1) * rules["day"] + 18 * 60 + 30:
    town.turn()
start = s["tick"]
print(f"grown by stand-ins to day {DAYS}, 18:30: {len(s['bots'])} inhabitants, works {[b.get('name') for b in s['buildings'].values() if lives.own_work(rules, b['kind']) and b['done']]}, "
      f"set on {[(b['name'], b['ambition']['kind']) for b in s['bots'].values() if b.get('ambition')]}", flush=True)
rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 2.0)
rec.close()
srv = subprocess.Popen([sys.executable, "-B", os.path.join(ROOT, "tiiny_people.py"), "--world", "lifetown", "--data", data, "--port", str(PORT), "--no-browser"],
                       stdout=open(f"{out}/reallives-server.log", "w"), stderr=subprocess.STDOUT)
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
                pg.screenshot(path=f"{out}/reallives-town.png"); shot = True
            time.sleep(2)
        w = get("/api/world")
        print(f"ran {minutes} min: from day {start // 1440 + 1} 18:30 to day {w['last'] // 1440 + 1}, {w['last'] % 1440 // 60:02d}:{w['last'] % 60:02d}")
        print("waited for:", {k: v for k, v in waits.items() if "goes on in" not in k})
        ev = get(f"/api/events?from={start}&kinds=ambition,note,say,done,titled&limit=9000")["events"]
        names = {x["id"]: x["name"] for x in get("/api/frame")["bots"]}
        for e in [e for e in ev if e["k"] == "ambition"]:
            print(f"  d{e['t'] // 1440 + 1} {e['t'] % 1440 // 60:02d}:{e['t'] % 60:02d} {e['what']:9} {names.get(e['bot'], e['bot'])}: {e.get('text') or e.get('name')}" + (f" (by {e['model']})" if e.get("model") else ""))
        for e in [e for e in ev if e["k"] == "note" and e.get("kind") == "ambition"]:
            print(f"  in {names.get(e['bot'], e['bot'])}'s own words: {e['text']!r}")
        for e in [e for e in ev if e["k"] == "say" and e.get("to") == "all" and e.get("topic", "").endswith(("orchard", "garden", "lookout", "bench", "hut", "cairn", "tavern"))]:
            print(f"  {names.get(e['bot'], e['bot'])} at {e['topic']}: {e['text']!r}")
        free = collections.Counter(e.get("arg", "").split(":")[0] for e in ev if e["k"] == "done" and e.get("what") == "leisure")
        print("free time spent:", dict(free))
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
    log = open(f"{out}/reallives-server.log").read()
    print("after:", [m.split("/")[-1] for m in after[0]], after[1], "| as found:", sorted(after[0]) == sorted(before[0]), "| tracebacks:", log.count("Traceback"), "| page errors:", errs[:3])
