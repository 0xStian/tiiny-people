"""Pictures of a town under every sky and in every season, from a world on stand-in minds (no Tiiny is asked).
The page's own "/?season=…&sky=…&snow=…&wind=…" shows any look at once.   usage: skyshots.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
from playwright.sync_api import sync_playwright
out = sys.argv[1]; PORT = 18794
os.makedirs(out, exist_ok=True)
shutil.rmtree(f"{out}/sw", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", os.path.join(os.environ.get("TIINY_PEOPLE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tiiny_people.py"), "--world", "skies", "--seed", "21", "--port", str(PORT), "--pace", "0.02", "--minds", "stand-in", "--data", f"{out}/sw", "--no-browser"],
                       stdout=open(f"{out}/sky-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))
errs = []
LOOKS = [("spring-clear", "season=spring&sky=clear&snow=0"), ("summer-rain", "season=summer&sky=rain&snow=0&wind=0.3"), ("summer-storm", "season=summer&sky=storm&snow=0&wind=0.9"),
         ("autumn-fog", "season=autumn&sky=fog&snow=0"), ("autumn-clear", "season=autumn&sky=clear&snow=0"), ("winter-bare", "season=winter&sky=cloudy&snow=0"),
         ("winter-snow", "season=winter&sky=snow&snow=0.9&wind=0.2"), ("winter-storm", "season=winter&sky=storm&snow=1&wind=1")]
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    t0 = time.time()
    while time.time() - t0 < 200 and get("/api/world")["last"] < 4 * 1440 + 600:      # four days: a town with houses, at ten in the morning
        time.sleep(0.5)
    post("/api/pace", {"pace": 2.0})
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        for name, q in LOOKS if len(sys.argv) < 3 else [l for l in LOOKS if l[0] in sys.argv[2:]]:
            pg = b.new_context(viewport={"width": 1280, "height": 760}, device_scale_factor=1).new_page()
            pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
            pg.goto(f"http://127.0.0.1:{PORT}/?{q}"); pg.wait_for_timeout(4500)
            pg.screenshot(path=f"{out}/sky-{name}.png")
            pg.close()
        b.close()
finally:
    srv.terminate()
    try: srv.wait(15)
    except Exception: srv.kill()
print("page errors:", errs[:6] or "none")
