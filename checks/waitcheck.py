"""A town that asks more of the Tiiny than it answers (version 6.1). The stand-in Tiiny here answers one choice after
the other and takes 2.6 s over each: at four times the usual speed that is far from enough for ten inhabitants, as
a real one's second is not enough for twenty. (With 1.8 s the town waited seven of its minutes in one run and eleven
in another: seven is where the page begins to say so, and the check stood on that edge.) Checked in a browser:
  - at a fixed 4x the page says so, once: a notice with what they wait and a button for Auto, and Settings says it too;
  - with Auto the town runs at the pace at which the Tiiny keeps up: the Auto button says how fast that is, Settings
    too, and by the world's own record they stand for fewer of their own minutes between two tasks than before.
usage: waitcheck.py OUT"""
import json, os, re, shutil, sqlite3, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from playwright.sync_api import sync_playwright
out = sys.argv[1]; PORT = 18862
os.makedirs(out, exist_ok=True)
fake = FakeTiiny(running=())
fake.lean = {"company": 2, "wood": 3, "stone": 2, "build": 5, "work": 6, "explore": 2, "idle": 0.3, "sleep": 0.4}
fake.delay = {"/v1/systemone": 2.6, "/v1/chat/completions": 2.5}
fake.one_by_one = 0.2
cfg = fake.config(out)
shutil.rmtree(f"{out}/wt", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "wait", "--seed", "21", "--port", str(PORT), "--pace", "0.5", "--data", f"{out}/wt", "--tiiny-config", cfg, "--no-browser"],
                       stdout=open(f"{out}/wait-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
errs, results = [], []
def check(ok, what, *more):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + what, *more, flush=True)
def until(fn, secs, every=1.0):
    t0 = time.time()
    while time.time() - t0 < secs:
        got = fn()
        if got: return got
        time.sleep(every)
    return fn()
marks = {}
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    until(lambda: not get("/api/world").get("paused"), 120)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, bypass_csp=True).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        notices = lambda: pg.evaluate("() => [...document.querySelectorAll('#notices .notice')].map(n => n.innerText)")
        label = lambda: pg.evaluate("() => document.querySelector('#speed [data-pace=\"auto\"] .label').textContent")
        check(label() == "Auto" and get("/api/world")["auto"] is False, "the town runs at the speed that was set, and the Auto button says only Auto:", label())

        # -- at a fixed 4x: the notice, once it has been so for a minute and a half
        said = until(lambda: next((n for n in notices() if "asks more of the Tiiny than it answers" in n), None), 300)
        w = get("/api/world"); marks["fixed"] = (w["last"], time.time()); c = w.get("choices") or {}
        m = re.search(r"\((\d+) choices a minute\): whoever has finished something stands for about (\d+) of their own minutes", said or "")
        check(m and int(m.group(2)) >= 7, "at a fixed 4x the page says that the Tiiny cannot keep up, with what they wait:", (said or "no notice").replace("\n", " | ")[:330])
        check(said and "Run it with Auto" in said and "How it runs" in said, "the notice offers Auto and where to read more")
        check(c.get("n", 0) >= 30 and c["median"] / 0.5 >= 7, "and that is what the town itself counts:", c, f"= {c.get('median', 0) / 0.5:.0f} world minutes at the median")
        pg.screenshot(path=f"{out}/wait-notice.png")
        pg.click("#dock .btn[data-card='settings']"); pg.wait_for_timeout(1600)
        line = pg.inner_text("#runs")
        check("The Tiiny answers no faster than that. With Auto the town runs as fast as it can choose for all of them" in line, "Settings says it too:", line[line.find("Whoever has finished"):][:420])
        kept = pg.evaluate("() => Object.keys(localStorage).filter(k => k.includes(':hinted:slow:'))")
        check(len(kept) == 1, "the page keeps that it has said so (it says it once for a town):", kept)

        # -- Auto, from the notice's own button
        pg.evaluate("() => [...document.querySelectorAll('#notices .notice .acts button')].find(b => b.textContent === 'Run it with Auto').click()")
        check(until(lambda: get("/api/world")["auto"] is True, 10), "the notice's button lets the town choose its own speed")
        eased = until(lambda: (lambda t: t if re.fullmatch(r"Auto \d\.\d×", t) else None)(label()), 120)
        w = get("/api/world"); marks["auto"] = (w["last"], time.time())
        check(eased and 1.0 <= float(eased[5:8]) <= 3.6 and w["brisk"] > 0.55, "with Auto the town eases off, and the Auto button says how fast it goes now:", eased, "| its pace between scenes:", w["brisk"], "s a world minute")
        pg.wait_for_timeout(150000)                         # (two and a half minutes at its own pace, to see what they wait now)
        w = get("/api/world"); marks["end"] = (w["last"], time.time()); c = w.get("choices") or {}
        lab = label(); line = pg.inner_text("#runs")
        m = re.search(r"Auto runs the town at (\d\.\d)× for it instead of 4×\.", line)
        check(m and re.fullmatch(r"Auto \d\.\d×", lab) and abs(float(m.group(1)) - 2 / w["brisk"]) < 0.35, "Settings says how fast Auto runs the town:", m.group(0) if m else line[-300:], "| the button:", lab, "| the town:", w["brisk"])
        check(0.55 < w["brisk"] <= 2.0 and w["seconds_per_tick"] in (w["brisk"], 2.0), "the town's own pace lies between the usual speed and four times that:", w["brisk"], w["seconds_per_tick"])
        pg.screenshot(path=f"{out}/wait-auto.png")
        check(not any("asks more of the Tiiny" in n for n in notices()), "and nothing more is said about it")
        check(not errs, "no errors on the page", errs[:3])
        b.close()
finally:
    srv.terminate()
    try: srv.wait(20)
    except Exception: srv.kill()
    fake.close()

# -- by the world's own record: how long they stood between two tasks, at the fixed speed and with Auto
def stood(db, a, b):
    last, gaps = {}, []
    for tick, kind, bot in db.execute("SELECT tick, kind, bot FROM events WHERE kind IN ('done', 'choose') AND tick >= ? AND tick < ? ORDER BY n", (a, b)):
        if kind == "done": last[bot] = tick
        elif bot in last:
            g = tick - last.pop(bot)
            if 0 <= g <= 240: gaps.append(g)
    gaps.sort()
    return gaps
if "end" in marks:
    db = sqlite3.connect(f"file:{out}/wt/wait.db?mode=ro", uri=True)
    first = db.execute("SELECT min(tick) FROM events").fetchone()[0]
    fixed, auto = stood(db, first, marks["fixed"][0]), stood(db, marks["auto"][0] + 20, marks["end"][0] + 1)
    med = lambda g: g[len(g) // 2] if g else -1
    pace = (marks["end"][1] - marks["auto"][1]) / max(1, marks["end"][0] - marks["auto"][0])
    print(f"stood between two tasks, by the world's record: at a fixed 4x {med(fixed)} world minutes at the median ({len(fixed)} times); with Auto {med(auto)} ({len(auto)} times), at {pace:.2f} s a world minute ({2 / pace:.1f}x)")
    check(len(auto) >= 12 and med(auto) <= 6 and med(auto) < med(fixed), "with Auto they stand for fewer of their own minutes than at the fixed speed, and not for long")
    db.close()
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
