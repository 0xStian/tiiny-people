"""The Progress tab (version 6.2), in a real browser: Mossford, a stand-in town that has really run for three weeks
(grown here without the page first, so that its record tells when things happened and who did them).
  - the stage in the corner badge opens the town's card on its Progress tab; the stages stand on one line with the
    day each was reached, and what the next one asks for is said in numbers;
  - the tree: every entry the program has, in the state it has, what is locked says what it waits for;
  - "look" takes the camera there and opens its card; a day goes back to that moment, and the tree is then the one
    of that day; a branch folds away and stays folded; the Town tab is what it was; a phone.
No Tiiny, real or stand-in, is asked.   usage: progresscheck.py OUT [DAYS]"""
import json, os, re, shutil, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.dont_write_bytecode = True
from playwright.sync_api import sync_playwright
out = sys.argv[1]; days = int(sys.argv[2]) if len(sys.argv) > 2 else 21; PORT = 18864
os.makedirs(out, exist_ok=True)
data = f"{out}/pw"
shutil.rmtree(data, ignore_errors=True)
run = [sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "Mossford", "--minds", "stand-in", "--data", data, "--no-browser"]
grown = subprocess.run(run + ["--seed", "14", "--days", str(days)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
print("prepared:", (grown.stdout.strip().splitlines() or ["?"])[-1][:200], flush=True)
srv = subprocess.Popen(run + ["--port", str(PORT), "--pace", "2"], stdout=open(f"{out}/progress-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
errs, results = [], []
def check(what, ok, *more):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + what, *([] if ok and not more else more), flush=True)
try:
    for _ in range(120):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    took = []
    for _ in range(5):
        t0 = time.time(); api = get("/api/progress"); took.append(time.time() - t0)
    took.sort()
    states = lambda d: {k: sum(1 for b in d["branches"] for n in b["nodes"] if n["state"] == k) for k in ("done", "doing", "open", "locked")}
    check(f"the program answers with the tree within a fifth of a second ({1000 * took[2]:.0f} ms at the median; {api['of']} entries, {states(api)})", took[2] < 0.2 and api["of"] >= 40)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, bypass_csp=True).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        post = lambda body: pg.evaluate("b => fetch('/api/pace', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Tiiny-People': '1'}, body: JSON.stringify(b)}).then(r => r.json())", body)
        post({"hold": True}); pg.wait_for_timeout(600)       # (the town stands still while it is looked at: what the page shows and what the program says are of the same moment)
        api = get("/api/progress")
        now = next(s for s in api["stages"] if s.get("now"))
        # ---- the stage in the badge, the two tabs
        stage = pg.locator("#badge .stage")
        check("the corner badge says the stage, and it is a button", stage.count() == 1 and stage.inner_text() == now["name"], stage.inner_text() if stage.count() else "none")
        stage.click(); pg.wait_for_timeout(1500)
        tabs = pg.evaluate("() => [...document.querySelectorAll('.card.right .tab')].map(t => [t.textContent, t.classList.contains('on')])")
        check("a press on it opens the town's card on its Progress tab", tabs[:3] == [["Town", False], ["Progress", True], ["Sky", False]] and all(not on for _, on in tabs[3:]), tabs)
        # ---- the stages on one line
        line = pg.evaluate("() => [...document.querySelectorAll('.card.right .stages li')].map(li => [li.querySelector('b').textContent, li.className.replace(' goes', ''), li.querySelector('small').textContent])")
        day = lambda t: f"day {t // 1440 + 1}"
        want = [[s["name"], s["state"] + (" at" if s.get("now") else ""), day(s["t"]) if s["state"] == "done" and s.get("t") is not None else "next" if s["state"] == "next" else ""] for s in api["stages"]]
        check("the stages stand on one line, each with the day it was reached; the one it is at is marked", line == want and sum(1 for x in line if " at" in x[1]) == 1, line)
        says = pg.inner_text(".card.right .stagebox")
        nxt = api["next"]
        check("what the next one asks for is said in numbers" if nxt else "a city: the page says that nothing comes after it",
              (f"To be {nxt['a']} it needs:" in says and f"{min(nxt['people'])} of {nxt['people'][1]}" in says and f"{min(nxt['stands'])} of {nxt['stands'][1]}" in says and all(h["name"] in says for h in nxt["has"]))
              if nxt else "the last stage there is" in says, says.replace("\n", " | ")[:300])
        # ---- the tree
        shown = pg.evaluate("""() => [...document.querySelectorAll('.card.right .ptree li')].map(li => { const n = li.querySelector(':scope > .pnode'); let d = 0; for (let e = li.parentElement; e && !e.classList.contains('ptree'); e = e.parentElement) if (e.tagName === 'UL') d++;
            return [li.dataset.key, n.className.replace('pnode ', ''), d, n.querySelector('.pname b').textContent]; })""")
        flat = [[n["key"], n["state"], n["depth"], n["name"][0].upper() + n["name"][1:]] for br in api["branches"] for n in br["nodes"]]
        check(f"the tree has every entry the program has, in its state and at its place ({len(flat)} of them)", shown == flat, [x for x in zip(shown, flat) if x[0] != x[1]][:3], len(shown), len(flat))
        chips = pg.evaluate("() => [...document.querySelectorAll('.card.right .pjump')].map(c => c.textContent.trim())")
        check("above it, a chip for every branch says how much of it is reached", chips == [f"{br['done']}/{br['of']}" for br in api["branches"]] and f"{api['done']} of {api['of']}" in pg.inner_text(".card.right .pask.total"), chips)
        locked = next((n for br in api["branches"] for n in br["nodes"] if n["state"] == "locked"), None)
        if locked:
            text = pg.inner_text(f".card.right .ptree li[data-key='{locked['key']}'] > .pnode")
            check("what is locked says what it waits for", "needs " + ", ".join(locked["needs"]) in text, text.replace("\n", " | ")[:200])
        doing = next((n for br in api["branches"] for n in br["nodes"] if n["state"] == "doing" and n.get("p") is not None), None)
        if doing:
            text = pg.inner_text(f".card.right .ptree li[data-key='{doing['key']}'] > .pnode")
            check("what is under way says how far it is", f"{int(doing['p'] * 100 + 0.5)}%" in text or f"{round(doing['p'] * 100)}%" in text, text.replace("\n", " | ")[:200])       # (the page rounds a half up, Python to the even)
        pg.screenshot(path=f"{out}/progress-01.png")
        pg.locator(".card.right").screenshot(path=f"{out}/progress-02-card.png")
        # ---- "look": the camera goes there, and its card opens
        built = next(n for br in api["branches"] for n in br["nodes"] if n["state"] == "done" and (n.get("look") or {}).get("building") and n.get("t") and n.get("t", 0) > api["stages"][0]["t"] + 600)
        row = pg.locator(f".card.right .ptree li[data-key='{built['key']}'] > .pnode")
        row.locator("button.link", has_text="look").click(); pg.wait_for_timeout(1800)
        hid = built["look"]["building"]
        at = next(x for x in get("/api/frame")["buildings"] if x["id"] == hid)
        cam = W("[w.cam.x, w.cam.y]")
        check("“look” takes the camera there and opens its card", pg.locator(".card.left").count() == 1 and abs(cam[0] - at["x"]) < 6 and abs(cam[1] - at["y"]) < 6, cam, [at["x"], at["y"]], built["name"])
        # ---- a day: the past, from that moment; and the tree of that day
        row.locator("button.link", has_text=re.compile(r"^day \d+$")).click(); pg.wait_for_timeout(2500)
        t_then = A("A.cur.t")
        check("a press on its day goes back to that moment, and plays it", A("A.live") is False and built["t"] - 2 <= t_then <= built["t"] + 6 and "Stop" in pg.inner_text("#play"), t_then, built["t"])
        pg.click("#play"); pg.wait_for_timeout(1200)       # (stopped, so that the page and the program are asked about the same moment)
        t_then = A("A.cur.t")
        then = get(f"/api/progress?t={t_then}")
        note = pg.inner_text(".card.right .pane")
        shown_then = pg.evaluate("() => [...document.querySelectorAll('.card.right .ptree li')].map(li => [li.dataset.key, li.querySelector(':scope > .pnode').className.replace('pnode ', '')])")
        check("the tree is then the one of that day", f"As it stood on day {t_then // 1440 + 1}." in note and shown_then == [[n["key"], n["state"]] for br in then["branches"] for n in br["nodes"]] and then["done"] < api["done"],
              f"{then['done']} of {then['of']} then, {api['done']} of {api['of']} now", note[:60].replace("\n", " | "))
        locked = next((n for br in then["branches"] for n in br["nodes"] if n["state"] == "locked"), None)
        text = pg.inner_text(f".card.right .ptree li[data-key='{locked['key']}'] > .pnode") if locked else ""
        check("what was locked then says what it waited for", locked and "needs " + ", ".join(locked["needs"]) in text, text.replace("\n", " | ")[:200])
        pg.locator(".card.right").screenshot(path=f"{out}/progress-03-then.png")
        pg.click("#live"); pg.wait_for_timeout(1800)
        back = pg.evaluate("() => [...document.querySelectorAll('.card.right .ptree li')].map(li => [li.dataset.key, li.querySelector(':scope > .pnode').className.replace('pnode ', '')])")
        check("back at now it is today's again", A("A.live") is True and back == [[x[0], x[1]] for x in flat] and "As it stood" not in pg.inner_text(".card.right .pane"))
        # ---- a branch folds away, and stays folded
        first = api["branches"][0]["key"]
        pg.locator(f".card.right details.pbr[data-key='{first}'] > summary").click(); pg.wait_for_timeout(400)
        folded = lambda page=pg: page.evaluate("() => [...document.querySelectorAll('.card.right details.pbr')].filter(d => !d.open).map(d => d.dataset.key)")
        check("a branch folds away at a press on its name", folded() == [first], folded())
        pg.reload(); pg.wait_for_timeout(3000)
        pg.click("#dock .btn[data-card='town']"); pg.wait_for_timeout(1500)
        check("after a reload the Town button opens the tab that was open last, and the branch is still folded",
              pg.evaluate("() => [...document.querySelectorAll('.card.right .tab')].filter(t => t.classList.contains('on')).map(t => t.textContent)") == ["Progress"] and folded() == [first], folded())
        pg.locator(".card.right .pjump").nth(0).click(); pg.wait_for_timeout(500)
        check("a press on a branch's chip unfolds it and brings it up", folded() == [] and pg.evaluate("() => { const d = document.querySelector('.card.right details.pbr').getBoundingClientRect(), b = document.querySelector('.card.right .card-body').getBoundingClientRect(); return d.top - b.top; }") < 80)
        # ---- the Town tab is what it was, and leads here
        pg.locator(".card.right .tab", has_text="Town").click(); pg.wait_for_timeout(1500)
        town = pg.inner_text(".card.right .pane")
        check("the Town tab holds what the town's card held", all(x in town for x in ("WHO LIVES WHERE", "PUT BY", "WHAT STANDS", "CUSTOMS", "THE TOWN SO FAR")) and pg.locator(".card.right .ptree").count() == 0, town[:120].replace("\n", " | "))
        pg.locator(".card.right .pane .bio button.link", has_text="What it has reached").click(); pg.wait_for_timeout(1200)
        check("and its first sentence leads to what the town has reached", pg.locator(".card.right .ptree").count() >= 5)
        # ---- the picture for the README: a smaller window, the card beside the town
        post({"hold": False})
        doc = b.new_context(viewport={"width": 1280, "height": 760}, device_scale_factor=1, bypass_csp=True).new_page()
        doc.goto(f"http://127.0.0.1:{PORT}/"); doc.wait_for_timeout(3000)
        doc.evaluate("() => localStorage.removeItem('tiinypeople:progfold')"); doc.click("#badge .stage"); doc.wait_for_timeout(1500)
        doc.screenshot(path=f"{out}/progress-doc.png")
        # ---- a phone
        ph = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, bypass_csp=True).new_page()
        ph.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(3000)
        ph.evaluate("() => document.querySelector('#badge .stage').click()"); ph.wait_for_timeout(1500)
        wide = ph.evaluate("() => [document.documentElement.scrollWidth > innerWidth + 1, [...document.querySelectorAll('.card.right .stages li, .card.right .pnode, .card.right .pjump')].filter(e => e.getBoundingClientRect().right > innerWidth + 1 || e.getBoundingClientRect().left < -1).length]")
        check("on a phone the stage line and the tree fit: nothing sticks out sideways", wide == [False, 0] and ph.locator(".card.right .ptree li").count() == len(flat), wide)
        ph.screenshot(path=f"{out}/progress-04-phone.png")
        check("no errors on the page", not errs, errs[:3])
        b.close()
finally:
    srv.terminate()
    try: srv.wait(20)
    except Exception: srv.kill()
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
