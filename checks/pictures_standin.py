"""The two pictures of the documents that show a Tiiny's own things (the world maker with its "Tiiny is ready", and the
Tiiny tab), taken from a town on the stand-in Tiiny, so that no real device's name or address shows. The stand-in
takes as long over an answer as a real Tiiny does. They go to docs/images/. usage: pictures_standin.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from playwright.sync_api import sync_playwright
out, docs = sys.argv[1], f"{ROOT}/docs/images"; PORT = 18804
os.makedirs(out, exist_ok=True)
fake = FakeTiiny(running=())
fake.lean = {"company": 2.5, "wood": 4, "stone": 3, "build": 6, "work": 9, "explore": 0.4, "idle": 0.3, "sleep": 0.5}
fake.delay = {"/v1/systemone": 0.6, "/v1/chat/completions": 1.8, "/v1/embeddings": 0.1}       # (about what a real one takes)
cfg = fake.config(out)
shutil.rmtree(f"{out}/pw", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--port", str(PORT), "--pace", "0.15", "--data", f"{out}/pw", "--tiiny-config", cfg],
                       stdout=open(f"{out}/pictures-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))
try:
    for _ in range(80):
        try: get("/api/app"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1).new_page()
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2000)
        pg.click("text=A new world"); pg.wait_for_timeout(1500)
        pg.fill(".maker input[type=text] >> nth=0", "Riverside")
        pg.fill(".maker input[type=number]", "21"); pg.wait_for_timeout(400)
        pg.click(".maker .opts .btn:has-text('Lakeside')"); pg.wait_for_timeout(1300)
        pg.screenshot(path=f"{docs}/maker.png")
        pg.click(".maker .opts .btn:has-text('Valley')"); pg.wait_for_timeout(900)
        pg.click("text=Create this world"); pg.wait_for_timeout(3000)
        t0 = time.time()
        while time.time() - t0 < 480 and get("/api/world")["last"] < 1440 + 9 * 60 + 10: time.sleep(1)      # until the morning of the second day
        post("/api/pace", {"pace": 0.5})
        pg.reload(); pg.wait_for_timeout(2500)
        pg.click("#dock [data-card=story]"); pg.wait_for_timeout(1200)
        t0 = time.time(); who = None
        while time.time() - t0 < 240 and not who:
            who = pg.evaluate("import('/static/js/util.js').then(m => { const b = m.A.cur.bots.find(b => b.said && b.said_to); return b ? b.id : null; })")
            if not who: pg.wait_for_timeout(150)
        print("someone speaks:", who, "tick", get("/api/world")["last"])
        if who:
            pg.evaluate("id => import('/static/js/util.js').then(m => m.bus.emit('pick', {bot: id}))", who); pg.wait_for_timeout(1300)
        pg.screenshot(path=f"{out}/town-standin.png")          # the README's town picture comes from a real run
        post("/api/pace", {"pace": 2})
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        pg.click("#dock [data-card=tiiny]"); pg.wait_for_timeout(2500)
        pg.set_viewport_size({"width": 1280, "height": 1100}); pg.wait_for_timeout(900)
        pg.screenshot(path=f"{docs}/tiiny.png")
        b.close()
finally:
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()
    fake.close()
for n in ("maker", "tiiny"):
    print(n, round(os.path.getsize(f"{docs}/{n}.png") / 1024), "KB")
