"""What 6.0 changed, in a browser against the stand-in Tiiny: Hearthside, a town of ten that has talked for a while.
The name (the page's titles; only "Tiiny People" is sent to the device; what the browser kept under the old name is
carried over). The inhabitant's card (how much of a tab's text shows at four window sizes and on a phone; seven tabs
side by side; the slim line that stays with them; the Ask tab; the wider card, remembered). The past ("go to this
moment" on a talk: played from just before it as it happened, its lines in the picture one after the other; every
speed measured; stop, steps of a minute and an hour, the clock; a line spoken again; back to now). About four minutes.
usage: sixcheck.py OUT"""
import json, os, re, shutil, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import host, record
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18830
os.makedirs(out, exist_ok=True)
data = f"{out}/hearthside"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data, exist_ok=True)
rules = host.rules_for({"classic": True, "bots": 10, "season": "summer", "weather": "none", "wolves": "none"})
rec, s = record.Record.create(os.path.join(data, "town.db"), 7, rules, "Hearthside")
rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.25); rec.set_setting("quick", False); rec.set_setting("voices", True)
N = {k: b["name"] for k, b in s["bots"].items()}
rec.close()

checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))
fake = FakeTiiny(running=())
fake.vary = True
fake.lean = {"company": 600, "sleep": 0.01}
cfg = fake.config(out)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "town", "--port", str(PORT), "--data", data, "--tiiny-config", cfg, "--no-browser"], stdout=open(f"{out}/six-server.log", "w"), stderr=subprocess.STDOUT)
OLD = """if (!localStorage.getItem('six-seeded')) { localStorage.setItem('six-seeded', '1');
  localStorage.setItem('terrarium:prefs', JSON.stringify({thoughts: 'mine', work: false}));
  localStorage.setItem('terrarium.asked.Hearthside.b1', JSON.stringify([{q: 'An old question?', a: 'An old answer, from before the new name.', t: 1}])); }"""
CARD = """(() => { const c = document.querySelector('.card.left'), sc = c.querySelector('.card-scroll'), st = c.querySelector('.stick'), tabs = [...c.querySelectorAll('.tab')], box = c.getBoundingClientRect();
  return {width: Math.round(box.width), height: Math.round(box.height), text: Math.round(box.bottom - st.getBoundingClientRect().bottom), stuck: st.classList.contains('stuck'), tabs: tabs.map(t => t.textContent),
          tabsFit: tabs.every(t => t.getBoundingClientRect().left >= box.left && t.getBoundingClientRect().right <= box.right - 2), atTop: Math.round(st.getBoundingClientRect().top - box.top),
          slim: getComputedStyle(c.querySelector('.slim')).display !== 'none' ? c.querySelector('.slim').innerText : '', needs: c.querySelector('.pane').scrollHeight}; })()"""
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    # ---- the town talks for a while: until someone has had a talk of three lines or more
    talk, t0 = None, time.time()
    while time.time() - t0 < 200 and (not talk or get("/api/world")["last"] - s["tick"] < 260):       # (and long enough for the faster speeds to have something to play through)
        time.sleep(2)
        for bid in N if not talk else ():
            got = [x for x in get(f"/api/bot?id={bid}&part=talks")["talks"] if x["b"] and len(x["lines"]) >= 3 and x["lines"][-1]["t"] < get("/api/world")["last"] - 12]
            if got: talk = got[-1]; break
    post("/api/pace", {"hold": True})
    # (the stand-in's lines repeat, and a talk is found on the card by its first line: take one whose first line stands in no other talk of that inhabitant's, or the newer one is gone back to)
    last = get("/api/world")["last"]
    for bid in N if talk else ():
        had = get(f"/api/bot?id={bid}&part=talks")["talks"]
        own = [x for x in had if x["a"] == bid and x["b"] and len(x["lines"]) >= 3 and x["lines"][-1]["t"] < last - 12 and sum(1 for y in had if any(l["text"][:40] == x["lines"][0]["text"][:40] for l in y["lines"])) == 1]
        if own: talk = own[0]; break
    if not talk:
        check("the town had a talk of three lines within two and a half minutes", False); raise SystemExit
    who, lines = talk["a"], talk["lines"]
    print(f"prepared: Hearthside has talked for {get('/api/world')['last'] - s['tick']} world minutes; {N[who]} and {N[talk['b']]} had a talk of {len(lines)} lines from minute {lines[0]['t']} to {lines[-1]['t']}", flush=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        ctx = b.new_context(viewport={"width": 1366, "height": 768}, device_scale_factor=1)
        ctx.add_init_script(OLD)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" and "voice" not in m.text and "Failed to load resource" not in m.text else None)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        txt = lambda sel: pg.inner_text(sel)
        open_card = lambda bid, page=None: ((page or pg).evaluate(f"import('/static/js/cards/character.js').then(m => m.openCharacter('{bid}'))"), (page or pg).wait_for_timeout(1300))
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        # ---- the name
        check("the page is called by the new name", pg.title() == "Hearthside · Tiiny People", pg.title())
        ls = pg.evaluate("({prefs: localStorage.getItem('tiinypeople:prefs'), old: localStorage.getItem('terrarium:prefs')})")
        check("what the browser kept under the old name is carried over (its settings)", ls["old"] is None and json.loads(ls["prefs"] or "{}").get("thoughts") == "mine" and json.loads(ls["prefs"]).get("work") is False, str(ls))
        sent = {r["body"].get("app_id") for r in fake.requests if isinstance(r.get("body"), dict) and "app_id" in r["body"]}
        check("only the name “Tiiny People” was sent to the device", sent == {"Tiiny People"}, str(sent))
        # ---- the card: how much of a tab's text shows
        for (w, h, least) in ((1366, 768, 15), (1536, 864, 19), (1280, 720, 14), (1920, 1080, 25)):
            pg.set_viewport_size({"width": w, "height": h}); pg.wait_for_timeout(300)
            pg.keyboard.press("Escape"); open_card(who)
            first = pg.evaluate(CARD)
            pg.locator(".card.left .tab", has_text="Talks").click(); pg.wait_for_timeout(700)
            m = pg.evaluate(CARD)
            check(f"at {w}×{h} a press on a tab gives its text {least} lines or more (it had {round(first['text'] / 21)} before the press)", m["text"] >= least * 21 and m["stuck"] and m["atTop"] <= 4, str(m))
            if w == 1366:
                check("seven tabs stand side by side, none cut off", m["tabs"] == ["About", "Ask", "Diary", "Talks", "Friends", "Mind", "Life"] and m["tabsFit"], str(m))
                check("a slim line stays with the tabs: whose card it is, and what that one is doing", N[who] in m["slim"] and len(m["slim"].strip()) > len(N[who]) + 3, repr(m["slim"]))
                check("the talk is there to read, with its lines", lines[0]["text"] in txt(".card.left .pane") and lines[1]["text"] in txt(".card.left .pane"), txt(".card.left .pane")[:200])
                pg.screenshot(path=f"{out}/six-01-card.png")
                pg.locator(".card.left .slim .who-up").click(); pg.wait_for_timeout(500)
                check("a press on the name goes back to the top of the card", pg.evaluate("document.querySelector('.card.left .card-scroll').scrollTop") == 0 and not pg.evaluate(CARD)["stuck"])
        pg.set_viewport_size({"width": 1366, "height": 768}); pg.wait_for_timeout(300)
        pg.keyboard.press("Escape"); open_card("b1")
        pg.locator(".card.left .who .ask").click(); pg.wait_for_timeout(900)
        check("the Ask tab holds what was asked before the new name (carried over)", "An old question?" in txt(".card.left .meet") and "An old answer, from before the new name." in txt(".card.left .meet")
              and pg.evaluate("localStorage.getItem('terrarium.asked.Hearthside.b1')") is None, txt(".card.left .meet")[:200])
        pg.locator(".card.left .slim .btn").first.click(); pg.wait_for_timeout(500)
        wide = pg.evaluate(CARD)
        check("the card can be made wider", wide["width"] == 640 and pg.evaluate("localStorage.getItem('tiinypeople:bigcard')") == "1", str(wide))
        pg.screenshot(path=f"{out}/six-02-wide.png")
        pg.reload(); pg.wait_for_timeout(2500); open_card(who)
        check("and the page remembers it", pg.evaluate(CARD)["width"] == 640)
        pg.locator(".card.left .who .tools .btn").first.click(); pg.wait_for_timeout(400)
        check("and narrower again", pg.evaluate(CARD)["width"] == 388 and pg.evaluate("localStorage.getItem('tiinypeople:bigcard')") == "0")
        phone = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pp = phone.new_page(); pp.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        pp.goto(f"http://127.0.0.1:{PORT}/"); pp.wait_for_timeout(2500); open_card(who, pp)
        pp.locator(".card.left .tab", has_text="Talks").click(); pp.wait_for_timeout(800)
        m = pp.evaluate(CARD)
        check("on a phone a press on a tab gives its text 14 lines or more", m["text"] >= 14 * 21 and m["tabsFit"], str(m))
        pp.screenshot(path=f"{out}/six-03-phone.png"); phone.close()
        # ---- the past: a talk, gone back to
        pg.set_viewport_size({"width": 1440, "height": 900}); pg.wait_for_timeout(300)
        pg.click("#sound"); pg.wait_for_timeout(300)                      # (sound on: a replayed line is spoken again)
        spoken0 = len(fake.asked("/v1/audio/speech"))
        pg.keyboard.press("Escape"); open_card(who)
        pg.locator(".card.left .tab", has_text="Talks").click(); pg.wait_for_timeout(900)
        pg.locator(".card.left .entry", has_text=lines[0]["text"][:40]).first.locator("button.link", has_text="go to this moment").click()
        clicked = time.time(); pg.wait_for_timeout(700)
        check("“go to this moment”: the past, playing as it happened, from just before the moment", A("A.live") is False and "THE PAST" in txt("#badge").upper() and "Stop" in txt("#play") and pg.eval_on_selector("#step", "e => e.value") == "1"
              and lines[0]["t"] - 2 <= A("A.cur.t") <= lines[0]["t"] + 1, f"{A('A.cur.t')} for {lines[0]['t']}")
        check("the camera is on whoever it is about", A("A.selected") == who and W("w.cam.follow") is True)
        seen, t1 = [], None
        while time.time() - clicked < 75 and len(seen) < 3:
            for x in W("w.wordsShown()"):          # (the whole town is talking: only what these two say)
                if x["id"] in (talk["a"], talk["b"]) and x["text"] in [l["text"] for l in lines] and x["text"] not in [q[1] for q in seen]: seen.append((round(time.time() - clicked, 1), x["text"], A("A.cur.t")))
            pg.wait_for_timeout(200)
        want = [l["text"] for l in lines[:3]]
        check("its lines stand in the picture one after the other, as they were said", [q[1] for q in seen][:3] == want, str(seen)[:400])
        check("the first of them within eight seconds, the next ones each in its own time", seen and seen[0][0] <= 8 and len(seen) >= 3 and seen[1][0] - seen[0][0] >= 2 and seen[2][0] - seen[1][0] >= 2, str([q[0] for q in seen]))
        pg.screenshot(path=f"{out}/six-04-past.png")
        def speed(seconds):
            a = (time.time(), A("A.cur.t")); pg.wait_for_timeout(int(seconds * 1000)); z = (time.time(), A("A.cur.t")); return (z[1] - a[1]) / (z[0] - a[0])
        v = speed(8); check("as it happened is one world minute in two seconds", 0.4 <= v <= 0.6, f"{v:.2f}")
        spoke = len(fake.asked("/v1/audio/speech")) - spoken0
        check("with the sound on, a replayed line is spoken again", spoke >= 1, str(spoke))
        last, first = get("/api/world")["last"], get("/api/world")["first"]
        def back(to):                                                     # a still of an earlier moment, so that there is past to play through
            pg.evaluate(f"import('/static/js/past.js').then(p => p.seek({to}))"); pg.wait_for_timeout(900)
        for key, low, high, secs in (("2", 0.8, 1.2, 5), ("4", 1.6, 2.4, 5), ("10m", 7.5, 12, 3), ("1h", 35, 75, 1.5)):
            back(first + 2); pg.select_option("#step", key); pg.click("#play"); pg.wait_for_timeout(600)
            v = speed(secs); check(f"the speed “{pg.eval_on_selector('#step', 'e => e.selectedOptions[0].textContent')}” is that fast", low <= v <= high and (A("A.live") or "Stop" in txt("#play")), f"{v:.2f}")
            pg.evaluate("import('/static/js/past.js').then(p => p.stop())"); pg.wait_for_timeout(300)
        back(first + 2); pg.select_option("#step", "6h"); pg.click("#play")
        t_live = time.time()
        while time.time() - t_live < 20 and not A("A.live"): pg.wait_for_timeout(300)
        check("played to its end, the past becomes now", A("A.live") is True and "Live" in txt("#live"))
        back(last - 90)
        m0 = A("A.cur.t"); c0 = txt("#badge .sub"); pg.locator("#world").click(position={"x": 1100, "y": 300}); pg.wait_for_timeout(300)
        pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(700); m1 = A("A.cur.t"); c1 = txt("#badge .sub")
        pg.keyboard.press("Shift+ArrowRight"); pg.wait_for_timeout(700); m2 = A("A.cur.t")
        check("the arrow keys step a world minute, with Shift an hour, and the clock shows every minute", (m1 - m0, m2 - m1) == (-1, 60) and c0 != c1, f"{m0} {m1} {m2} {c0!r} {c1!r}")
        pg.select_option("#step", "1"); pg.locator("#world").click(position={"x": 1100, "y": 300}); pg.wait_for_timeout(300)
        pg.keyboard.press(" "); pg.wait_for_timeout(600)
        check("the space bar plays", "Stop" in txt("#play") and A("A.live") is False, txt("#play"))
        pg.keyboard.press(" "); pg.wait_for_timeout(400)
        check("and stops", "Play" in txt("#play") and A("A.live") is False)
        pg.click("#live"); pg.wait_for_timeout(1400)
        check("Back to now", A("A.live") is True and pg.is_visible("#speed"))
        check("no errors on the page", not errs, str(errs[:3]))
        pg.goto("about:blank"); pg.wait_for_timeout(200)
        b.close()
finally:
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()
    fake.close() if hasattr(fake, "close") else None
print(f"{sum(checks)} of {len(checks)} checks passed")
