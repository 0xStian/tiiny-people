"""The pictures of the documents for 8.4, taken against the stand-in Tiiny so that no real device shows: a lakeside
town of stand-in minds on its sixth day, at half past nine on a summer evening, with someone out at each of the four more kinds
of place (places.png: the four side by side) and the town in its golden hour (golden-hour.png). They go to docs/images/.
usage: pictures84.py OUT"""
import base64, json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, minds, places, record, runner
from playwright.sync_api import sync_playwright
out, docs = sys.argv[1], f"{ROOT}/docs/images"; PORT = 18809
os.makedirs(out, exist_ok=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
BARE = "() => { for (const e of document.body.children) if (e.id !== 'world') e.style.display = 'none'; }"      # (the land alone: no bar, no faces, no notices)

data = f"{out}/riverglen"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
rules = host.rules_for({"map": {"shape": "lakeside", "size": 64, "climate": "oak"}, "seed": 41, "bots": 10, "season": "summer", "weather": "none"})      # (a clear evening: clouds dull the gold)
rec, s = record.Record.create(os.path.join(data, "riverglen.db"), 41, rules, "Riverglen")
town = runner.Town(rec, s, minds.Scripted(41))
D = rules["day"]
while s["tick"] < 5 * D + 21 * 60 + 35:
    town.turn()
t = s["tick"]
mine = {m["kind"]: m for m in s["marks"].values() if m["kind"] in places.KINDS}
ids = sorted(s["bots"], key=lambda k: int(k[1:]))
for i, (kind, m) in enumerate(sorted(mine.items())):
    if not m.get("found"):
        engine._find(s, rules, s["bots"][ids[i]], m, [])
    b = s["bots"][ids[i + 2]]
    b.update(pos=list(m["pos"]), hunger=8.0, energy=80.0, task={"kind": "outing", "arg": m["id"], "path": [], "left": 600, "wait": 0, "spot": list(m["pos"])})
    if kind == "waterfall":
        b["task"]["swim"] = True
for b in sorted((b for b in s["buildings"].values() if b["done"] and b["kind"] in ("house", "shelter", "store", "workshop", "weaver", "smithy")), key=lambda b: b["id"])[:7]:
    b["touched"] = t - 40 * D                     # (the first of them have stood a month and more: the years show)
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(t),))
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
rec._snapshot(s)
rec.set_setting("minds", "stand-in"); rec.set_setting("pace", 4.0); rec.set_setting("quick", False)      # (the slowest: four seconds a minute, so the evening stays golden)
spots = {k: m["pos"] for k, m in mine.items()}
faces = {k: m.get("face") or [1, 0] for k, m in mine.items()}
center = list(s["center"])
rec.close()

fake = FakeTiiny(running=())
cfg = fake.config(out)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "riverglen", "--port", str(PORT), "--data", data, "--tiiny-config", cfg, "--no-browser"],
                       stdout=open(f"{out}/server.log", "w"), stderr=subprocess.STDOUT)
try:
    for _ in range(80):
        try:
            get("/api/world"); break
        except Exception:
            time.sleep(0.3)
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or "/usr/lib64/chromium-browser/headless_shell", args=["--no-sandbox"])
        town_pg = br.new_page(viewport={"width": 1280, "height": 720})
        town_pg.goto(f"http://127.0.0.1:{PORT}/"); town_pg.wait_for_timeout(3000)
        town_pg.keyboard.press("Escape"); town_pg.evaluate(BARE); town_pg.wait_for_timeout(400)
        town_pg.evaluate("([x, y]) => import('/static/js/world.js').then(w => (w.flyTo(x, y), w.zoomTo(1.25)))", [center[0] + 1, center[1] + 1]); town_pg.wait_for_timeout(2600)
        light = town_pg.evaluate("import('/static/js/world.js').then(w => w.shown.light)")
        town_pg.screenshot(path=f"{docs}/golden-hour.png")
        pg = br.new_page(viewport={"width": 640, "height": 400}, device_scale_factor=2)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        pg.keyboard.press("Escape"); pg.evaluate(BARE); pg.wait_for_timeout(500)
        shots = []
        for kind in ("ruins", "waterfall", "cave", "pond"):
            if kind not in spots:
                continue
            x, y = spots[kind]
            fx, fy = faces[kind]
            pg.evaluate("([x, y]) => import('/static/js/world.js').then(w => (w.flyTo(x, y), w.zoomTo(2.3)))", [x + fx * 0.4 + 0.1, y + fy * 0.4 - 0.3]); pg.wait_for_timeout(2600)
            f = f"{out}/{kind}.png"
            pg.screenshot(path=f)
            shots.append(f)
        cells = "".join(f'<img src="data:image/png;base64,{base64.b64encode(open(f, "rb").read()).decode()}" style="width:640px;height:400px;display:block">' for f in shots)
        sheet = br.new_page(viewport={"width": 1280, "height": 800})
        sheet.set_content(f"<html><body style='margin:0'><div style='display:grid;grid-template-columns:640px 640px;gap:0'>{cells}</div></body></html>"); sheet.wait_for_timeout(500)
        sheet.screenshot(path=f"{docs}/places.png")
        print("pictures:", [os.path.basename(f) for f in shots], "| the light:", light)
        br.close()
finally:
    srv.terminate()
    try:
        srv.wait(timeout=15)
    except Exception:
        srv.kill()
    fake.close()
