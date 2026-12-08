"""The pictures of the documents that show a place of its own (8.0), taken against the stand-in Tiiny so that no real
device shows: the world maker (maker.png, its climate and the founders' three places), the founders at the edge of a
new land with the stakes of the three places (founding.png), four new worlds side by side, each its own climate,
after a week of stand-in minds (four-lands.png), and an evening in a town with works of their own and some of them in
their free time (lives.png, 8.1). They go to docs/images/. usage: pictures80.py OUT"""
import base64, json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import CHAT, DECISION, EMBED, FakeTiiny
from town import engine, host, minds, record, runner
from playwright.sync_api import sync_playwright
out, docs = sys.argv[1], f"{ROOT}/docs/images"; PORT = 18806
os.makedirs(out, exist_ok=True)
LANDS = [("Birchford", 31, "valley", "birch"), ("Pinemere", 32, "lakeside", "pine"), ("Saltholm", 33, "island", "coast"), ("Reedwater", 35, "lakeside", "marsh")]
fake = FakeTiiny(running=(DECISION, CHAT, EMBED))
cfg = fake.config(out)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(),
                                                                                  headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="POST"), timeout=60))
BARE = "() => { for (const e of document.body.children) if (e.id !== 'world') e.style.display = 'none'; }"      # (the land alone: no bar, no faces, no notices)


def serve(data, extra=()):
    srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--port", str(PORT), "--data", data, "--tiiny-config", cfg, "--no-browser", *extra],
                           stdout=open(f"{out}/pictures80-server.log", "a"), stderr=subprocess.STDOUT)
    for _ in range(80):
        try:
            get("/api/worlds"); break
        except Exception:
            time.sleep(0.25)
    return srv


def stop(srv):
    srv.terminate()
    try:
        srv.wait(25)
    except Exception:
        srv.kill()


# four new worlds, a week of stand-in minds each
grown = []
for name, seed, shape, climate in LANDS:
    data = f"{out}/{name.lower()}"
    shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
    rules = host.rules_for({"map": {"shape": shape, "size": 64, "climate": climate}, "seed": seed, "bots": 10, "season": "summer"})
    rec, s = record.Record.create(os.path.join(data, f"{name.lower()}.db"), seed, rules, name)
    town = runner.Town(rec, s, minds.Scripted(seed))
    for _ in range(7 * rules["day"] + 11 * 60 - s["tick"] % rules["day"]):        # to the eighth morning, 11 o'clock
        town.turn()
    rec.set_setting("minds", "stand-in")
    rec.close()
    grown.append((name, data, s["center"]))
    print(name, climate, "founded", s["founded"]["why"], len(s["buildings"]), "buildings", flush=True)

# an evening with works of their own, and some in their free time
data = f"{out}/evening"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
rules = host.rules_for({"map": {"shape": "lakeside", "size": 64, "climate": "oak"}, "seed": 45, "bots": 10, "season": "summer"})
rec, s = record.Record.create(os.path.join(data, "eveningside.db"), 45, rules, "Eveningside")
town = runner.Town(rec, s, minds.Scripted(45))
while s["tick"] < 10 * rules["day"] + 18 * 60 or (sum(1 for b in s["bots"].values() if b["task"] and b["task"]["kind"] == "leisure") < 3 and s["tick"] % rules["day"] < 21 * 60):
    town.turn()
rec.set_setting("minds", "stand-in"); rec.set_setting("pace", 4.0)
evening = (list(s["center"]), [(b["name"], b["task"]["arg"]) for b in s["bots"].values() if b["task"] and b["task"]["kind"] == "leisure"])
print("evening:", engine.clock(s, rules)["hour"], "h; in free time:", evening[1], flush=True)
rec.close()

with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or "/usr/lib64/chromium-browser/headless_shell", args=["--no-sandbox"])
    # the world maker, and the founders at the edge of a new land
    data = f"{out}/maker"
    shutil.rmtree(data, ignore_errors=True)
    srv = serve(data)
    try:
        pg = br.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1).new_page()
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2000)
        pg.click("text=A new world"); pg.wait_for_timeout(1500)
        pg.fill(".maker input[type=text] >> nth=0", "Riverside")
        pg.fill(".maker input[type=number]", "21"); pg.wait_for_timeout(400)
        pg.click(".maker .opts .btn:has-text('Lakeside')"); pg.wait_for_timeout(900)
        pg.click(".maker .opts .btn:has-text('Birch vale')"); pg.wait_for_timeout(1600)
        pg.screenshot(path=f"{docs}/maker.png")
        fake.delay = {"/v1/systemone": 3.0}                        # (the founders take their time: long enough for a picture)
        post("/api/worlds", {"name": "Riverside", "seed": 21, "minds": "tiiny", "bots": 10, "map": {"shape": "lakeside", "size": 64, "climate": "birch"}})
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        sites = get("/api/frame")["arriving"]["sites"]
        at = get("/api/frame")["bots"][0]
        xs, ys = [q["x"] for q in sites] + [at["x"]], [q["y"] for q in sites] + [at["y"]]
        pg.evaluate(BARE)
        pg.evaluate("([x, y]) => import('/static/js/world.js').then(w => (w.flyTo(x, y), w.zoomTo(0.62)))", [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2]); pg.wait_for_timeout(2500)
        pg.screenshot(path=f"{docs}/founding.png")
        fake.delay = {}
    finally:
        stop(srv)
    # the four lands
    shots = []
    for name, data, center in grown:
        srv = serve(data, ["--world", name.lower(), "--pace", "4"])
        try:
            pg = br.new_context(viewport={"width": 640, "height": 400}, device_scale_factor=2).new_page()
            pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
            pg.evaluate(BARE)
            pg.evaluate("([x, y]) => import('/static/js/world.js').then(w => (w.flyTo(x, y), w.zoomTo(0.62)))", center); pg.wait_for_timeout(2500)
            path = f"{out}/{name.lower()}.png"
            pg.screenshot(path=path)
            shots.append((name, path))
        finally:
            stop(srv)
    cells = "".join(f'<figure><img src="data:image/png;base64,{base64.b64encode(open(p, "rb").read()).decode()}"><figcaption>{n}</figcaption></figure>' for n, p in shots)
    html = ("<html><body style='margin:0;background:#1d2c36'><div style='display:grid;grid-template-columns:640px 640px;gap:0'>" + cells.replace(
        "<figure>", "<figure style='margin:0;position:relative'>").replace("<img ", "<img style='width:640px;height:400px;display:block' ").replace(
        "<figcaption>", "<figcaption style='position:absolute;left:12px;bottom:10px;font:italic 600 18px Georgia,serif;color:#3a2c1d;background:rgba(253,246,227,.9);padding:2px 10px;border-radius:6px'>")
        + "</div></body></html>")
    pg = br.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1).new_page()
    pg.set_content(html); pg.wait_for_timeout(800)
    pg.screenshot(path=f"{docs}/four-lands.png")
    srv = serve(f"{out}/evening", ["--world", "eveningside", "--pace", "4"])
    try:
        pg = br.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1).new_page()
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        pg.evaluate(BARE)
        pg.evaluate("([x, y]) => import('/static/js/world.js').then(w => (w.flyTo(x, y), w.zoomTo(1.05)))", evening[0]); pg.wait_for_timeout(2500)
        pg.screenshot(path=f"{docs}/lives.png")
    finally:
        stop(srv)
    br.close()
fake.close()
for n in ("maker", "founding", "four-lands", "lives"):
    print(n, os.path.getsize(f"{docs}/{n}.png"), "bytes")
