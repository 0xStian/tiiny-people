"""Being one of them, first half (version 6.4), in a real browser: Fernhollow, a stand-in town of three days. Nobody
is asked: stand-in minds choose for everyone but the one who is led.
  - an inhabitant's card offers "lead her" or "lead him"; a press, and the bar says whom you lead; the minds leave
    that one alone, and while it waits for a choice the town goes at the usual speed whatever was set;
  - a choice from the bar is carried out and kept as yours; a click on free ground offers "Walk here", and the led
    one goes there; a click on a tree offers to cut wood there, and that tree it is;
  - a click on someone else offers a talk; the story tells of it all; a reload finds the bar again;
  - "Hand back": the minds choose for it once more; on a phone the bar fits.
usage: playcheck.py OUT"""
import json, os, re, shutil, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.dont_write_bytecode = True
from playwright.sync_api import sync_playwright
out = sys.argv[1]; PORT = 18866
os.makedirs(out, exist_ok=True)
data = f"{out}/pl"
shutil.rmtree(data, ignore_errors=True)
run = [sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "Fernhollow", "--minds", "stand-in", "--data", data, "--no-browser"]
grown = subprocess.run(run + ["--seed", "14", "--days", "3"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
print("prepared:", (grown.stdout.strip().splitlines() or ["?"])[-1][:140], flush=True)
srv = subprocess.Popen(run + ["--port", str(PORT), "--pace", "0.5"], stdout=open(f"{out}/play-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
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
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, bypass_csp=True).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        frame = get("/api/frame")
        who = next(x for x in frame["bots"] if x.get("stage", "adult") != "child")
        bid, name = who["id"], who["name"]
        pg.evaluate(f"import('/static/js/cards/character.js').then(m => m.openCharacter('{bid}'))"); pg.wait_for_timeout(1500)
        link = pg.locator(".card.left button.lead")
        check("an inhabitant's card offers to lead her or him", link.count() == 1 and re.fullmatch(r"lead (her|him)", link.inner_text() or ""), link.inner_text() if link.count() else "none")
        link.click(); pg.wait_for_timeout(1500)
        bar = pg.locator("#playbar")
        check("a press, and the bar says whom you lead; the camera is with that one", bar.is_visible() and f"You lead {name}" in bar.inner_text() and A("A.selected") == bid and until(lambda: get("/api/frame")["led"] == bid, 6), bar.inner_text()[:80])
        free = until(lambda: get(f"/api/options?bot={bid}")["free"], 120)
        opts = get(f"/api/options?bot={bid}")
        waits = until(lambda: "waits for you" in bar.inner_text(), 8)
        check("when it has finished what it was at, it waits for you, with what it could do now", free and waits and bar.locator(".pgroup").count() >= 4 and len(opts["options"]) >= 5, bar.inner_text().replace("\n", " | ")[:200])
        t_a = get("/api/world")["last"]; pg.wait_for_timeout(6000); w = get("/api/world")
        idle = get(f"/api/options?bot={bid}")
        check("the minds leave it alone, and the town takes its time meanwhile (the usual speed, though four times that was set)", idle["free"] and idle["led"] == bid and w["seconds_per_tick"] == 2 and w["pace"] == 0.5 and 1 <= w["last"] - t_a <= 5, w["seconds_per_tick"], w["last"] - t_a)
        pg.screenshot(path=f"{out}/play-01-bar.png")
        # ---- a choice from the bar
        group = bar.locator(".pgroup", has_text=re.compile(r"\(\d+\)")).first
        many = group.count() == 1
        if many:
            group.click(); pg.wait_for_timeout(400)
            n_list = bar.locator(".play-list .btn").count()
            bar.locator(".play-list .btn").first.click()
        else:
            n_list = 1; bar.locator(".pgroup").first.click()
        chose = until(lambda: [e for e in get(f"/api/events?from={t_a}&kinds=choose&limit=50")["events"] if e["bot"] == bid and e.get("model") == "you"], 10)
        now = get(f"/api/options?bot={bid}")
        check("a choice from the bar is carried out, and kept as yours", chose and not now["free"] and now["doing"] and n_list >= 1 and until(lambda: pg.inner_text("#playbar .play-doing").startswith("is "), 5), chose[:1], now.get("doing"))
        # ---- a click on free ground: walk there
        until(lambda: get(f"/api/options?bot={bid}")["free"], 150)
        pg.wait_for_timeout(1800)
        me = next(x for x in get("/api/frame")["bots"] if x["id"] == bid)
        rows = get("/api/world")["rows"]
        taken = {(x["x"], x["y"]) for x in get("/api/frame")["buildings"]} | {(x["x"], x["y"]) for x in get("/api/frame")["bots"]}
        nodes = W("[...w.theNodes().entries()]")
        node_at = {tuple(int(v) for v in k.split(",")): n for k, n in nodes}
        around = sorted(((abs(dx) + abs(dy), dx, dy) for dx in range(-7, 8) for dy in range(-7, 8) if 2 <= abs(dx) + abs(dy) <= 9))
        clear = lambda x, y: 0 <= y < len(rows) and 0 <= x < len(rows[0]) and rows[y][x] in ".," and all((x + a, y + c) not in node_at and (x + a, y + c) not in taken for a in (-1, 0, 1) for c in (-1, 0, 1))
        spot = next([me["x"] + dx, me["y"] + dy] for _, dx, dy in around if clear(me["x"] + dx, me["y"] + dy))
        sx, sy = W(f"w.toScreen({spot[0]}, {spot[1]})")
        pg.mouse.click(sx, sy); pg.wait_for_timeout(600)
        near = pg.inner_text("#playbar .play-near") if pg.locator("#playbar .play-near").count() else ""
        check("a click on free ground offers to walk there", "This spot:" in near and "Walk here" in near, near.replace("\n", " | ")[:160], spot)
        pg.locator("#playbar .play-near .btn", has_text="Walk here").click()
        there = until(lambda: [x["x"], x["y"]] == spot and True for x in get("/api/frame")["bots"] if x["id"] == bid) if False else until(lambda: next(([x["x"], x["y"]] for x in get("/api/frame")["bots"] if x["id"] == bid)) == spot, 40)
        check("and the led one goes there", there, spot, next(([x["x"], x["y"]] for x in get("/api/frame")["bots"] if x["id"] == bid)))
        # ---- a click on a tree: that tree
        until(lambda: get(f"/api/options?bot={bid}")["free"], 60); pg.wait_for_timeout(1800)
        me = next(x for x in get("/api/frame")["bots"] if x["id"] == bid)
        trees = sorted(((abs(k[0] - me["x"]) + abs(k[1] - me["y"]), k) for k, n in node_at.items() if n[0] == "tree" and n[1] > 0))
        can = any(o["id"] == "gather:wood" for o in get(f"/api/options?bot={bid}")["options"])
        tree = next((k for d, k in trees[1:12] if not any((k[0] + a, k[1] + c) in node_at for a, c in ((1, 0), (0, 1), (1, 1)))), trees[1][1]) if trees else None
        if tree and can:
            pg.evaluate("import('/static/js/world.js').then(w => { w.cam.follow = false; })")
            W(f"(w.cam.x = {tree[0]}, w.cam.y = {tree[1]}, 1)"); pg.wait_for_timeout(700)
            sx, sy = W(f"w.toScreen({tree[0]}, {tree[1]})")
            pg.mouse.click(sx, sy); pg.wait_for_timeout(600)
            near = pg.inner_text("#playbar .play-near") if pg.locator("#playbar .play-near").count() else ""
            check("a click on a tree offers to cut wood there", "This tree:" in near and "Cut wood here" in near, near.replace("\n", " | ")[:160])
            t_b = get("/api/world")["last"]
            pg.locator("#playbar .play-near .btn", has_text="Cut wood here").click()
            ev = until(lambda: [e for e in get(f"/api/events?from={t_b}&kinds=choose&limit=50")["events"] if e["bot"] == bid and e["intent"] == "gather:wood"], 10)
            got = until(lambda: next((x for x in get("/api/frame")["bots"] if x["id"] == bid and x.get("task") == "gather" and not x.get("moving")), None), 90)
            check("and that tree it is: the led one stands by it and cuts", ev and got and abs(got["x"] - tree[0]) + abs(got["y"] - tree[1]) <= 1, tree, got and [got["x"], got["y"]])
        else:
            check("a tree to point at, and room to carry wood", False, trees[:2], can)
        # ---- someone else: a talk
        until(lambda: get(f"/api/options?bot={bid}")["free"], 150); pg.wait_for_timeout(1800)
        other = next(x for x in get("/api/frame")["bots"] if x["id"] != bid)
        pg.evaluate("import('/static/js/world.js').then(w => { w.cam.follow = false; })")
        W(f"(w.cam.x = {other['x']}, w.cam.y = {other['y']}, 1)"); pg.wait_for_timeout(900)
        ox, oy = W(f"(p => w.toScreen(p[0], p[1]))(w.drawn['{other['id']}'] || [{other['x']}, {other['y']}])")
        pg.mouse.click(ox, oy - 8); pg.wait_for_timeout(600)
        near = pg.inner_text("#playbar .play-near") if pg.locator("#playbar .play-near").count() else ""
        check("a click on someone else offers what the two can do", f"With {other['name']}:" in near or "With " in near, near.replace("\n", " | ")[:160])
        # ---- the story, a reload, handing back
        pg.click("#dock .btn[data-card='story']"); pg.wait_for_timeout(1500)
        story = pg.inner_text(".card.right .card-body")
        check("the story tells that you took that one by the hand", f"You took" in story and name in story and "by the hand" in story, story[:160].replace("\n", " | "))
        pg.reload(); pg.wait_for_timeout(3500)
        check("after a reload the bar is there again", pg.locator("#playbar").is_visible() and f"You lead {name}" in pg.inner_text("#playbar"))
        pg.screenshot(path=f"{out}/play-02-later.png")
        pg.locator("#playbar .btn", has_text="Hand back").click()
        gone = until(lambda: get("/api/frame")["led"] == "", 8)
        t_c = get("/api/world")["last"]
        again = until(lambda: [e for e in get(f"/api/events?from={t_c}&kinds=choose&limit=80")["events"] if e["bot"] == bid and e.get("model") != "you"], 150)
        check("“Hand back”: the bar goes, and the minds choose for that one again", gone and pg.locator("#playbar").is_hidden() and again, again[:1])
        check("the town is back at the speed that was set", until(lambda: get("/api/world")["seconds_per_tick"] == 0.5, 6))
        # ---- a phone
        ph = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, bypass_csp=True).new_page()
        ph.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(3000)
        ph.evaluate(f"import('/static/js/play.js').then(m => m.start('{bid}'))"); ph.wait_for_timeout(2500)
        wide = ph.evaluate("() => [document.documentElement.scrollWidth > innerWidth + 1, [...document.querySelectorAll('#playbar, #playbar *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).length]")
        check("on a phone the bar fits", wide == [False, 0] and ph.locator("#playbar").is_visible(), wide)
        ph.screenshot(path=f"{out}/play-03-phone.png")
        ph.evaluate("import('/static/js/play.js').then(m => m.stop())"); ph.wait_for_timeout(800)
        check("no errors on the page", not errs, errs[:3])
        b.close()
finally:
    srv.terminate()
    try: srv.wait(20)
    except Exception: srv.kill()
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
