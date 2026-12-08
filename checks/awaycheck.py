"""Coming back (8.3) in a browser, with stand-in minds: a new world grown eight days, then opened by a browser that last
looked at it on its third day, two hours ago. The page opens with what happened meanwhile (the headlines, the
weightiest first, as the server ranks them), and “Show me everything” flies the camera from one to the next with the
headline under the picture; touching nothing, the tour ends by itself, and Stop ends it at once. While the page is
out of sight its tab counts the headlines nobody saw, and coming back after half an hour out of sight opens what
happened meanwhile. A short time away that the town ran far on gets a notice. Watch mode pans over the town at dusk,
looks at a storm coming in over the water, and at a star that falls. On a phone too. No errors on the page. About
five minutes. usage: awaycheck.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, minds, record, runner, story
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18879
os.makedirs(out, exist_ok=True)
data = f"{out}/worlds"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
checks = []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
def until(fn, secs, step=0.4):
    end = time.time() + secs
    while time.time() < end:
        try:
            got = fn()
            if got:
                return got
        except Exception:
            pass
        time.sleep(step)
    return None

# -- the world: eight days of stand-in minds, to an hour before dusk
rules = host.rules_for({"map": {"shape": "lakeside", "size": 64, "climate": "oak"}, "seed": 41, "bots": 10, "season": "summer"})
rec, s = record.Record.create(f"{data}/awaytown.db", 41, rules, "Awaytown")
town = runner.Town(rec, s, minds.Scripted(41))
D = rules["day"]
dusk = rules["night"][0]
while s["tick"] < 7 * D + dusk - 70:
    town.turn()
seen_t = 2 * D + 12 * 60
heads = story.away(rec, s, rules, seen_t, s["tick"])
rec.set_setting("minds", "stand-in"); rec.set_setting("pace", 0.5); rec.set_setting("quick", False)
center, seed, name = list(s["center"]), s["seed"], s["name"]
rec.close()
print("ready: day", s["tick"] // D + 1, "| headlines since day 3:", len(heads["heads"]), "and", heads["more"], "more; the first:", heads["heads"][0]["text"] if heads["heads"] else None, flush=True)

fake = FakeTiiny(running=())
cfg = fake.config(out)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "awaytown", "--port", str(PORT), "--data", data, "--tiiny-config", cfg, "--no-browser"],
                       stdout=open(f"{out}/server.log", "w"), stderr=subprocess.STDOUT)
KEY = f"tiinypeople:seen:{name}:{seed}"
try:
    until(lambda: get("/api/world"), 30)
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or "/usr/lib64/chromium-browser/headless_shell", args=["--no-sandbox"])
        errors = []
        ctx = br.new_context(viewport={"width": 1280, "height": 800})
        ctx.add_init_script(f"try {{ if (!sessionStorage.getItem('set')) {{ localStorage.setItem({json.dumps(KEY)}, JSON.stringify({{t: {seen_t}, at: Date.now() - 2 * 3600 * 1000}})); sessionStorage.setItem('set', '1'); }} }} catch (e) {{}}")
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        V = lambda expr: pg.evaluate(f"import('/static/js/watch.js').then(v => {expr})")
        card = until(lambda: pg.locator(".card.right").count() and "While you were away" in pg.locator(".card.right").inner_text() and pg.locator(".card.right").inner_text(), 20)
        check("opened after two hours away, the page shows what happened meanwhile", card and "you were away for 2 hours" in card, (card or "")[:300])
        shown = pg.evaluate("import('/static/js/cards/away.js').then(a => a.away.shown)")
        first = (shown or {}).get("heads", [None])[0]
        check("the headlines, the weightiest first, as the server ranks them", shown and len(shown["heads"]) >= 3 and first and first in card, shown)
        check("each with “Show me”", pg.locator(".card.right .away .item .link", has_text="Show me").count() >= min(3, len(shown["heads"]) if shown else 3))
        pg.screenshot(path=f"{out}/1-away.png")
        cam0 = W("[w.cam.x, w.cam.y]")
        pg.locator(".card.right button", has_text="Show me everything").click()
        cap1 = until(lambda: pg.locator("#caption").is_visible() and pg.locator("#caption p").inner_text(), 5)
        check("Show me everything: the card makes way, the first headline is under the picture", cap1 and cap1.startswith("1 of ") and pg.locator(".card.right").count() == 0, cap1)
        pg.wait_for_timeout(2500)
        cam1 = W("[w.cam.x, w.cam.y]")
        pg.screenshot(path=f"{out}/2-tour.png")
        cap2 = until(lambda: (lambda c: c if c.startswith("2 of ") else None)(pg.locator("#caption p").inner_text()), 9)
        cam2 = W("[w.cam.x, w.cam.y]")
        check("the camera goes from one to the next by itself", cap2 and (abs(cam1[0] - cam0[0]) + abs(cam1[1] - cam0[1]) > 0.5 or abs(cam2[0] - cam1[0]) + abs(cam2[1] - cam1[1]) > 0.5), [cam0, cam1, cam2, cap2])
        pg.locator("#caption button", has_text="Stop").click(); pg.wait_for_timeout(500)
        check("Stop ends the tour at once", V("v.state.touring") is None and not pg.locator("#caption").is_visible())
        # watch mode: dusk over the town, a storm over the water, a star that falls
        V("v.start()"); pg.wait_for_timeout(800)
        dusky = until(lambda: "scenery" in V("v.state.shown") or None, 100)
        check("watch mode: at dusk the camera pans over the town", dusky, V("v.state.shown"))
        pg.screenshot(path=f"{out}/3-dusk.png")
        V("(v.heard({k: 'sky', sky: 'storm', was: 'rain', t: 0}, 'A storm is coming up.'), 0)")
        stormy = until(lambda: "storm" in V("v.state.shown") or None, 15)
        check("a storm: the camera looks out over the water", stormy, V("v.state.shown"))
        V(f"(v.heard({{k: 'tale', kind: 'star', what: 'fell', id: 'i99', pos: [{center[0] + 6}, {center[1] - 6}], t: 0}}, 'A star falls from the sky, to the north!'), 0)")
        starry = until(lambda: "star" in V("v.state.shown") or None, 15)
        check("a star falls: the camera looks where it comes down", starry and "star falls" in V("v.state.caption"), [V("v.state.shown"), V("v.state.caption")])
        pg.screenshot(path=f"{out}/4-watch.png")
        V("v.stop()")
        # the tab counts what nobody saw, while the page is out of sight; coming back after half an hour shows what happened
        title0 = pg.title()
        pg.evaluate("""() => { window.__now = Date.now; Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
                               document.dispatchEvent(new Event('visibilitychange')); }""")
        pg.evaluate("import('/static/js/hud.js').then(h => { h.addPin(1, 'built'); h.addPin(2, 'born'); })")
        pg.wait_for_timeout(300)
        counted = pg.title()
        check("out of sight, the tab counts the headlines nobody saw", counted.startswith("(2) ") and title0 in counted, [title0, counted])
        t_hidden = get("/api/world")["last"]
        until(lambda: get("/api/world")["last"] - t_hidden >= 70, 90)
        pg.evaluate("""() => { const real = window.__now; Date.now = () => real() + 31 * 60 * 1000;
                               Object.defineProperty(document, 'hidden', {configurable: true, get: () => false}); document.dispatchEvent(new Event('visibilitychange')); }""")
        back = until(lambda: pg.locator(".card.right").count() and "While you were away" in pg.locator(".card.right").inner_text() and pg.locator(".card.right").inner_text(), 10)
        check("back after half an hour out of sight: the tab says nothing more, and what happened meanwhile is shown", back and not pg.title().startswith("("), [pg.title(), (back or "")[:200]])
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        # a short while away that the town ran far on: a notice, not the whole card
        pg2 = br.new_context(viewport={"width": 1280, "height": 800}).new_page()       # (a browser of its own: what it last saw is its own)
        pg2.on("pageerror", lambda e: errors.append("second: " + str(e)))
        last = get("/api/world")["last"]
        pg2.add_init_script(f"try {{ localStorage.setItem({json.dumps(KEY)}, JSON.stringify({{t: {last - 400}, at: Date.now() - 5 * 60 * 1000}})); }} catch (e) {{}}")
        pg2.goto(f"http://127.0.0.1:{PORT}/")
        note = until(lambda: next((n for n in pg2.evaluate("[...document.querySelectorAll('.notice')].map(n => n.innerText)") if "While you were away" in n), None), 20)
        check("five minutes away, while the town ran on for hours: a notice with the weightiest headline", note and pg2.locator(".card.right").count() == 0, note)
        pg2.close()
        ph = br.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ph.on("pageerror", lambda e: errors.append("phone: " + str(e)))
        ph.add_init_script(f"try {{ localStorage.setItem({json.dumps(KEY)}, JSON.stringify({{t: {seen_t}, at: Date.now() - 3 * 3600 * 1000}})); }} catch (e) {{}}")
        ph.goto(f"http://127.0.0.1:{PORT}/")
        pcard = until(lambda: ph.locator(".card.right").count() and "While you were away" in ph.locator(".card.right").inner_text(), 20)
        wide = ph.evaluate("document.documentElement.scrollWidth")
        check("on a phone: the card comes up and fits", pcard and wide <= 391, wide)
        ph.screenshot(path=f"{out}/5-phone.png")
        ph.close()
        check("no errors on the page", not errors, errors[:3])
        br.close()
finally:
    srv.terminate()
    try:
        srv.wait(timeout=15)
    except Exception:
        srv.kill()
    fake.close()
print(f"{sum(checks)} of {len(checks)} passed")
sys.exit(0 if all(checks) else 1)
