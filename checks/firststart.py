"""The first start on a computer that knows nothing of Tiiny People or of a Tiiny (version 6.5; the page on the
network since 6.6), in a real browser: an empty home folder, no tiiny tool, no worlds.
  - the welcome page says that no Tiiny is set up, offers a new world, and shows the version and where the project lives;
  - the world maker has "No Tiiny" chosen and says why (a world that waits for a Tiiny nobody has would be no start);
  - the world it makes runs at once, on stand-in minds; Settings shows the version and the project's address;
  - the start says where other devices can watch, and Settings says the same;
  - the badge and the row of buttons leave each other alone at every width (the buttons move closer, then drop their
    words; at last the badge drops the weather and the counts);
  - every answer forbids being shown in another site's frame, and another site's page is refused;
  - nothing is written into the home folder but the world.
usage: firststart.py OUT"""
import json, os, shutil, subprocess, sys, time, urllib.error, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.dont_write_bytecode = True
from playwright.sync_api import sync_playwright
out = os.path.abspath(sys.argv[1]); PORT = 18875
os.makedirs(out, exist_ok=True)
home = f"{out}/home"
shutil.rmtree(home, ignore_errors=True); os.makedirs(home)
env = {k: v for k, v in os.environ.items() if not k.startswith(("XDG_", "TIINY"))}
env["HOME"] = home
VERSION = json.load(open(f"{ROOT}/static/version.json"))["version"]
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--no-browser", "--port", str(PORT)], env=env, stdout=open(f"{out}/first-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
def head(path, headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", headers=headers or {}), timeout=10) as r:
            return r.status, r.headers
    except urllib.error.HTTPError as e:
        with e: return e.code, e.headers
errs, results = [], []
def check(what, ok, *more):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + what, *([] if ok and not more else more), flush=True)
def until(fn, secs, every=0.5):
    t0 = time.time()
    while time.time() - t0 < secs:
        got = fn()
        if got: return got
        time.sleep(every)
    return fn()
try:
    for _ in range(160):
        try: get("/api/app"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        ctx = b.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1, bypass_csp=True)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_selector(".lobby", timeout=30000); pg.wait_for_timeout(2500)
        txt = pg.inner_text("body")
        link = pg.locator(".lobby .foot a.home")
        check("the welcome page says that no Tiiny is set up, offers a new world, and shows the version and where the project lives",
              "Tiiny: not set up" in txt and "A new world" in txt and f"Tiiny People {VERSION}" in txt and link.count() == 1 and link.get_attribute("href") == "https://github.com/0xStian/tiiny-people"
              and link.get_attribute("target") == "_blank" and "noopener" in (link.get_attribute("rel") or ""), txt.replace("\n", " | ")[-260:])
        pg.screenshot(path=f"{out}/first-1-welcome.png")
        pg.get_by_text("A new world").first.click(); pg.wait_for_selector(".maker", timeout=10000)
        chosen = until(lambda: "No Tiiny" in pg.evaluate("[...document.querySelectorAll('.maker .opts .btn.on')].map(b => b.textContent)"), 8)
        says = " ".join(pg.evaluate("[...document.querySelectorAll('.maker p.tiny')].map(p => p.textContent)"))
        check("the world maker has “No Tiiny” chosen for a computer that knows none, says why, and offers to set one up",
              chosen and "No Tiiny is set up on this computer" in says and "Set up a Tiiny" in says, says[-300:])
        pg.locator(".maker h3", has_text="Who thinks").scroll_into_view_if_needed(); pg.wait_for_timeout(400)
        pg.screenshot(path=f"{out}/first-2-maker.png")
        pg.locator(".maker .opts .btn", has_text="Full minds").click(); pg.wait_for_timeout(1200)
        says = " ".join(pg.evaluate("[...document.querySelectorAll('.maker p.tiny')].map(p => p.textContent)"))
        check("whoever chooses full minds all the same is told that such a world waits for a Tiiny", "isn’t ready yet" in says and "waits until it is" in says, says[-220:])
        pg.locator(".maker .opts .btn", has_text="No Tiiny").click(); pg.wait_for_timeout(600)
        pg.click(".maker .foot .go")
        w = until(lambda: (lambda x: x if not x.get("lobby") and x.get("last") else None)(json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/world", timeout=10)) if get("/api/app").get("world") else {}), 30)
        t1 = w and w["last"]; time.sleep(8)
        w2 = get("/api/world")
        check("the world it makes runs at once, on stand-in minds", w and w2["last"] > t1 and w2.get("mode") == "stand-in" and not w2.get("paused"), w2.get("mode"), w2.get("paused"), t1, w2.get("last"))
        pg.wait_for_selector("#badge h1", timeout=20000); pg.wait_for_timeout(1500)
        pg.click("#dock [data-card=settings]"); pg.wait_for_timeout(1200)
        about = pg.locator("#madeby")
        a = about.locator("a.home")
        check("Settings shows the version and the project's address", about.count() == 1 and f"Tiiny People {VERSION}" in about.inner_text() and a.get_attribute("href") == "https://github.com/0xStian/tiiny-people",
              about.inner_text() if about.count() else "none")
        said = open(f"{out}/first-server.log").read()
        others = pg.locator("#others")
        check("the start says where other devices can watch, and Settings says the same and that they change nothing (6.6)",
              f"  page    : http://127.0.0.1:{PORT}/" in said and "  network : " in said and "--local: this computer only" in said and others.count() == 1
              and ("can watch this town at" in others.inner_text() and "change nothing" in others.inner_text()), said[-300:], others.inner_text() if others.count() else "")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        # ---- the top of the page at seven widths
        gaps = {}
        for wide in (780, 800, 1024, 1280, 1366, 1440, 1700):
            p2 = b.new_context(viewport={"width": wide, "height": 600}, device_scale_factor=1, bypass_csp=True).new_page()
            p2.goto(f"http://127.0.0.1:{PORT}/"); p2.wait_for_selector("#badge h1", timeout=20000); p2.wait_for_timeout(2200)
            gaps[wide] = p2.evaluate("""() => { const b = document.getElementById('badge').getBoundingClientRect(), d = document.getElementById('dock'), r = d.getBoundingClientRect();
                return {gap: Math.round(r.left - b.right), dock: d.className.replace('dock', '').trim(), brief: document.getElementById('badge').classList.contains('brief'),
                        words: [...d.querySelectorAll('.label')].filter(x => x.offsetWidth > 0).length, top: Math.round(r.top)}; }""")
            if wide in (800, 1280): p2.screenshot(path=f"{out}/first-top-{wide}.png", clip={"x": 0, "y": 0, "width": wide, "height": 84})
            p2.context.close()
        check("the badge and the row of buttons leave each other alone at every width", all(g["gap"] >= 8 for g in gaps.values()), gaps)
        check("a wide window keeps every word on the buttons; a laptop's keeps them closer together; a narrow one drops them, and then the badge drops the weather and the counts",
              gaps[1700]["dock"] == "" and gaps[1700]["words"] >= 7 and gaps[1280]["words"] >= 7 and gaps[1280]["dock"] in ("", "snug") and gaps[800]["dock"] == "tight" and gaps[800]["words"] == 0
              and gaps[780]["brief"] and not gaps[1700]["brief"], gaps)
        # ---- who may ask
        st, h = head("/")
        csp = h.get("Content-Security-Policy", "")
        st2, h2 = head("/api/app")
        check("every answer forbids being shown in another site's frame or handed to another site's page",
              st == 200 and h.get("X-Frame-Options") == "DENY" and "frame-ancestors 'none'" in csp and h2.get("X-Frame-Options") == "DENY" and h2.get("Cross-Origin-Resource-Policy") == "same-origin" and h2.get("X-Content-Type-Options") == "nosniff",
              dict(h2.items()))
        check("what another site's page asks is refused, also when it only looks; this page and an address someone typed are answered",
              head("/api/app", {"Sec-Fetch-Site": "cross-site"})[0] == 403 and head("/api/app", {"Sec-Fetch-Site": "same-origin"})[0] == 200 and head("/api/app", {"Sec-Fetch-Site": "none"})[0] == 200
              and head("/", {"Sec-Fetch-Site": "cross-site"})[0] == 200 and head("/api/app", {"Host": "example.com"})[0] == 403)
        made = sorted(os.path.relpath(os.path.join(d, f), home) for d, _, fs in os.walk(home) for f in fs)
        check("nothing is written into the home folder but the world", made and all(m.startswith(".local/share/tiiny-people/") for m in made) and not os.path.exists(f"{home}/.local/tiiny"), made[:6])
        check("nothing went wrong on the page", not errs, errs[:4])
        b.close()
finally:
    srv.terminate()
    try: srv.wait(30)
    except Exception: srv.kill()
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
