"""Who thinks for a town: said plainly in the world maker, and changeable afterwards. Stand-in Tiiny only."""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from playwright.sync_api import sync_playwright
out = sys.argv[1]; PORT = 18806
fake = FakeTiiny(running=())
cfg = fake.config(out)
shutil.rmtree(f"{out}/mw", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--port", str(PORT), "--data", f"{out}/mw", "--tiiny-config", cfg],
                       stdout=open(f"{out}/minds-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
try:
    for _ in range(80):
        try: get("/api/app"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2000)
        txt = lambda sel: pg.inner_text(sel)
        pg.click("text=A new world"); pg.wait_for_timeout(1500)
        check("the maker starts with full minds and says what that means", "chooses, plans, talks and remembers" in txt(".maker") and pg.locator(".maker .opts .btn.on:has-text('Full minds')").count() == 1, txt(".maker")[-500:])
        pg.click(".maker .opts .btn:has-text('Silent town')"); pg.wait_for_timeout(400)
        check("a silent town is called that, and it says nobody will speak", "Nobody plans, speaks or writes a diary" in txt(".maker") and "can be changed later" in txt(".maker"), txt(".maker")[-500:])
        pg.screenshot(path=f"{out}/m-maker.png")
        pg.fill(".maker input[type=text] >> nth=0", "Quiet Ford")
        pg.click("text=Create this world")
        t0 = time.time()
        while time.time() - t0 < 30 and fake.running != ["PelaAI/KnowLine-4B-Gen5.5"]: time.sleep(0.5)
        pg.wait_for_timeout(2500)
        check("a silent town loads the decision model only", fake.running == ["PelaAI/KnowLine-4B-Gen5.5"] and get("/api/world")["mode"] == "decisions", str(fake.running))
        pg.click("#dock [data-card=tiiny]"); pg.wait_for_timeout(1500)
        check("the Tiiny tab says why nobody speaks, and offers full minds", "This is a silent town" in txt(".card.right") and pg.locator(".card.right .btn:has-text('Give it full minds')").count() == 1, txt(".card.right")[:300])
        pg.screenshot(path=f"{out}/m-silent.png")
        pg.click(".card.right .btn:has-text('Give it full minds')")
        t0 = time.time()
        while time.time() - t0 < 40 and len(fake.running) != 3: time.sleep(0.5)
        pg.wait_for_timeout(3000)
        check("one press gives it full minds: the chat and embedding models are loaded too, the town goes on", len(fake.running) == 3 and get("/api/world")["mode"] == "tiiny" and get("/api/app")["world"] == "quiet-ford", str(fake.running))
        pg.click("#dock [data-card=settings]"); pg.wait_for_timeout(900)
        check("Settings shows who thinks for the town", "WHO THINKS FOR THIS TOWN" in txt(".card.right").upper() and pg.locator(".card.right .opts .btn.on:has-text('Full minds')").count() == 1, txt(".card.right")[:200])
        pg.click(".card.right .opts .btn:has-text('No Tiiny')")
        t0 = time.time()
        while time.time() - t0 < 30 and fake.running: time.sleep(0.5)
        pg.wait_for_timeout(2500)
        check("and No Tiiny gives every model back", fake.running == [] and get("/api/world")["mode"] == "stand-in" and get("/api/world")["minds"] == "stand-in", str(fake.running))
        check("no page errors", not errs, str(errs[:4]))
        b.close()
finally:
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()
    log = open(f"{out}/minds-server.log").read()
    check("nothing went wrong in the program", "Traceback" not in log, log[-400:])
    fake.close()
print(f"{sum(checks)}/{len(checks)} passed")
