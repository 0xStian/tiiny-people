"""The picture of the documents that shows something happening (8.2), taken against the stand-in Tiiny so that no real
device shows: an evening in a lakeside town where a wandering bard has come to sing by the fire and the town gathers
to listen (tales.png). It goes to docs/images/.
usage: pictures82.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, minds, record, runner, tales
from playwright.sync_api import sync_playwright
out, docs = sys.argv[1], f"{ROOT}/docs/images"; PORT = 18808
os.makedirs(out, exist_ok=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
BARE = "() => { for (const e of document.body.children) if (e.id !== 'world') e.style.display = 'none'; }"      # (the land alone: no bar, no faces, no notices)

data = f"{out}/fireside"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
rules = host.rules_for({"map": {"shape": "lakeside", "size": 64, "climate": "birch"}, "seed": 45, "bots": 10, "season": "summer"})
rec, s = record.Record.create(os.path.join(data, "fireside.db"), 45, rules, "Fireside")
town = runner.Town(rec, s, minds.Scripted(45))
D = rules["day"]
DAY = 10                                 # (neither the trader's day nor a stranger's: one guest at a time, and the bard is to come)
while s["tick"] < DAY * D + 16 * 60:
    town.turn()
s["tales"] = {"n": 0, "stir": [], "last": {}, "had": {}, "now": [], "asks": [], "treasures": []}
for k in list(s.get("guests") or {}):
    engine._depart(s, s["guests"][k])
bard = tales.begin(s, rules, "bard", [])
bard["at"] = s["tick"] + 1
while not (s.get("guests") or {}).get(bard.get("bot", ""), {}).get("here"):
    town.turn()
    if s["tick"] > DAY * D + 19 * 60:
        raise SystemExit("the bard did not come: another seed or day")
dist, _ = engine.reach(s, rules, s["center"], far=True)
s["tales"]["treasures"].append({"kind": "star", "pos": engine._beside(s, rules, dist, engine.hearth(s)) or list(s["center"]), "where": "fire", "by": "b1", "t": s["tick"] - 3 * D})
bard["sing"] = DAY * D + 21 * 60 + 30   # (late: the picture is taken at dusk, while they gather to listen)
while s["tick"] < DAY * D + 20 * 60 + 50:
    town.turn()
listen = [b["name"] for b in s["bots"].values() if b["task"] and b["task"]["kind"] == "listen"]
print("evening:", engine.clock(s, rules)["hour"], "h; listening:", listen, flush=True)
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(s["tick"]),))
rec._snapshot(s)
rec.set_setting("minds", "stand-in"); rec.set_setting("pace", 4.0)
hearth = engine.hearth(s)
rec.close()

fake = FakeTiiny(running=())
cfg = fake.config(out)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--port", str(PORT), "--data", data, "--tiiny-config", cfg, "--no-browser", "--world", "fireside", "--pace", "4"],
                       stdout=open(f"{out}/pictures82-server.log", "a"), stderr=subprocess.STDOUT)
try:
    for _ in range(80):
        try:
            get("/api/worlds"); break
        except Exception:
            time.sleep(0.25)
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or "/usr/lib64/chromium-browser/headless_shell", args=["--no-sandbox"])
        pg = br.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1).new_page()
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        pg.evaluate(BARE)
        pg.evaluate("([x, y]) => import('/static/js/world.js').then(w => (w.flyTo(x, y), w.zoomTo(1.45)))", hearth); pg.wait_for_timeout(2500)
        pg.screenshot(path=f"{docs}/tales.png")
        print("poses:", pg.evaluate("import('/static/js/world.js').then(w => w.shown.poses)"), "tools:", pg.evaluate("import('/static/js/world.js').then(w => w.shown.tools)"))
        br.close()
finally:
    srv.terminate()
    try:
        srv.wait(25)
    except Exception:
        srv.kill()
    fake.close()
print("tales", os.path.getsize(f"{docs}/tales.png"), "bytes")
