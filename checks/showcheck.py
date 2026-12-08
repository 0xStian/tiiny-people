"""The town as a show, in a browser against the stand-in Tiiny: a town prepared on a summer afternoon, an hour and
a half before the bell. Auto speed and the Watch button; what the director shows and says (someone at work, a talk from its
first word, the assembly until it is over); a touch gives the camera back; the night passes quickly once everyone is
asleep, nobody is asked anything meanwhile, and the chronicle's notice still arrives; in the morning they wake; the
film of the town so far, a saved picture and a saved video; the chronicle as a book; a phone. About six minutes.
usage: showcheck.py OUT"""
import json, os, re, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, record
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18818
data = f"{out}/sw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data, exist_ok=True)


def prepare():
    """Lanternfield on the afternoon of its third day: a village of ten with beds for all, a full store and a meeting place."""
    rules = host.rules_for({"classic": True, "bots": 10, "season": "summer", "weather": "none", "wolves": "none"})
    rec, state = record.Record.create(os.path.join(data, "lanternfield.db"), 5, rules, "Lanternfield")
    t = state["tick"] = 2 * rules["day"] + 15 * 60 + 30
    state["age"] = 1
    ids = sorted(state["bots"], key=lambda k: int(k[1:]))
    homes = []
    for kind in ("shelter", "store", "field", "workshop", "well", "meeting_place", "shelter", "field", "shelter"):
        hid = f"h{state['next']}"
        state["next"] += 1
        b = state["buildings"][hid] = {"id": hid, "kind": kind, "pos": list(engine._site_for(state, rules, kind)), "done": True, "progress": 9999.0, "by": ids[len(state["buildings"]) % len(ids)],
                                       "since": t - 2000, "name": "", "touched": t}
        engine._memo.clear()
        if kind == "store":
            b["goods"] = {"food": 110, "wood": 60, "stone": 40}
        if kind == "shelter":
            homes.append(hid)
        if kind == "field":
            b.update(planted=t - 1000, grown=600)
    for i, b in enumerate(state["bots"][k] for k in ids):
        b.update(hunger=10.0, energy=70.0, pack={"food": 4}, home=homes[min(2, i // 4)])
        for o in ids:
            if o != b["id"]:
                b["bonds"][o] = {"k": 0.3, "l": 0.2}
    with rec.lock:
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(t),))
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
    rec._snapshot(state)
    rec.set_setting("minds", "tiiny")
    rec.set_setting("pace", 0.3)
    fire = next(b for b in state["buildings"].values() if b["kind"] == "meeting_place")
    rec.close()
    return rules, t, fire


rules, t0, fire = prepare()
print(f"prepared: Lanternfield on the afternoon of its third day, the fire at {fire['pos']}", flush=True)
fake = FakeTiiny(running=())
fake.vary = True
fake.lean = {"company": 9, "work": 2, "wood": 1.5, "stone": 1, "sleep": 0.02, "idle": 0.4, "explore": 0.3, "attend": 400, "build": 0.2}
cfg = fake.config(out)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "lanternfield", "--port", str(PORT), "--data", data, "--tiiny-config", cfg, "--no-browser"],
                       stdout=open(f"{out}/show-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))
world = lambda *keys: {k: get("/api/world").get(k) for k in keys}
checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None, args=["--autoplay-policy=no-user-gesture-required"])
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, accept_downloads=True)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/watch.js').then(w => {expr})")
        F = lambda expr: pg.evaluate(f"import('/static/js/film.js').then(m => {{ const film = m.film; return {expr}; }})")
        cam = lambda: pg.evaluate("import('/static/js/world.js').then(w => [w.cam.x, w.cam.y, w.cam.z])")
        notes = lambda: " | ".join(pg.locator("#notices .notice").all_inner_texts())
        seen_notes, seen_shots = [], []
        def wait(expr, secs, what, of=None):
            t0 = time.time()
            while time.time() - t0 < secs:
                n = notes()
                if n and (not seen_notes or seen_notes[-1] != n): seen_notes.append(n)
                s = W("[w.state.shot && w.state.shot.kind, w.state.caption]")
                if s[0] and (not seen_shots or seen_shots[-1] != s): seen_shots.append(s)
                got = (of or A)(expr)
                if got: return got
                pg.wait_for_timeout(200)
            print(f"  (waited {secs} s in vain for: {what})", flush=True)
            return None
        heard = lambda: " || ".join(seen_notes + [notes()])
        clock = lambda: A("A.cur.clock.hour * 100 + A.cur.clock.minute % 60")

        # -- the speeds
        labels = pg.locator("#speed .btn").all_inner_texts()
        check("the ribbon has a speed the town chooses for itself, and the dock a Watch button", labels[-1] == "Auto" and pg.locator("#watch").inner_text() == "Watch", str(labels))
        pg.click("#speed .btn >> text=Auto"); pg.wait_for_timeout(700)
        w1 = world("auto", "pace", "seconds_per_tick")
        on = lambda label: "on" in pg.locator(f"#speed .btn:has-text('{label}')").get_attribute("class").split()
        check("Auto: brisk while nothing is to be heard, and the button says so", w1["auto"] is True and w1["seconds_per_tick"] == 0.5 and on("Auto"), str(w1))
        pg.click("#speed .btn >> text=2×"); pg.wait_for_timeout(700)
        w2 = world("auto", "pace", "seconds_per_tick")
        check("a speed of one's own ends it", w2 == {"auto": False, "pace": 1.0, "seconds_per_tick": 1.0} and not on("Auto") and on("2×"), str(w2))
        post("/api/pace", {"pace": 0.3})
        pg.screenshot(path=f"{out}/show-01-hud.png")

        # -- watch mode
        pg.click("#watch"); pg.wait_for_timeout(1200)
        hud = pg.evaluate("document.getElementById('hud').className")
        hidden = pg.evaluate("['roster', 'dock', 'ribbon'].map(id => getComputedStyle(document.getElementById(id)).display)")
        check("Watch: the page steps aside, and the town chooses its own speed", "watching" in hud and hidden == ["none"] * 3 and pg.is_visible("#caption") and world("auto")["auto"] is True and W("w.state.on"), f"{hud} {hidden}")
        first = wait("w.state.shot && ['wander', 'talk'].includes(w.state.shot.kind) && w.state.caption ? [w.state.shot.kind, w.state.shot.bot, w.state.caption] : null", 20, "a first shot", of=W)
        # (looked at in one go, and again for a few seconds: the director may have gone on to another shot since the first one, and the camera takes a moment to get there)
        SNAP = """import('/static/js/watch.js').then(w => import('/static/js/util.js').then(m => import('/static/js/world.js').then(wd => { const s = w.state.shot, b = s && m.A.cur.by[s.bot];
          return s && b ? {kind: s.kind, bot: s.bot, name: b.name, caption: w.state.caption, shown: document.querySelector('#caption p').innerText, cam: [wd.cam.x, wd.cam.y], at: [b.x, b.y], selected: m.A.selected} : null; })))"""
        good = lambda x: bool(x) and x["shown"].startswith(x["name"]) and x["shown"] == x["caption"] and abs(x["cam"][0] - x["at"][0]) + abs(x["cam"][1] - x["at"][1]) < 3.5 and x["selected"] == x["bot"]
        snap, t0 = None, time.time()
        while time.time() - t0 < 6:
            pg.wait_for_timeout(500); snap = pg.evaluate(SNAP)
            if good(snap): break
        check("it looks at one of them, and the line says who and what", bool(first) and good(snap), f"{first} | {snap}")
        pg.screenshot(path=f"{out}/show-02-watching.png")
        talk = wait("w.state.shot && w.state.shot.kind === 'talk' && w.state.shot.spoke ? w.state.shot.pair : null", 60, "a talk with words", of=W)
        line = wait("w.state.shot && w.state.shot.kind === 'talk' && / and .*: /.test(w.state.caption) ? w.state.caption : null", 8, "what the talk is about", of=W)
        pg.screenshot(path=f"{out}/show-03-talk.png")
        names = [A(f"A.cur.by['{x}'].name") for x in (talk or [])]
        check("a talk is shown from its first word, and the line says what it is about", bool(talk) and bool(line) and all(n in line for n in names), f"{talk} {names} | {line} | {seen_shots[-6:]}")
        during, over = [], False                     # while the two talk, the camera stays with them, whatever else is finished or begun meanwhile
        for _ in range(450):                         # (a long talk at the unhurried speed lasts over a minute: forty seconds were not always enough to see its end)
            now = W("[w.state.shot && w.state.shot.kind, w.state.shot && w.state.shot.pair, w.state.shot && w.state.shot.bot]")
            pair = set(talk or [])
            still = A("[%s].some(id => { const x = A.cur.by[id]; return x && (x.task === 'talk' || x.pause || (x.said && A.cur.t - x.said_t <= x.hold)); })" % ", ".join(f"'{x}'" for x in pair))
            if not still:
                over = True
                break
            during.append((now[0], tuple(now[1] or ())))
            pg.wait_for_timeout(200)
        check("and it is not left in its middle for something smaller", bool(talk) and (over or len(during) >= 400) and all(k == "talk" and set(p) == pair for k, p in during), f"{len(during)} looks, its end seen: {over}; {during[:6]}")
        fake.lean.update({"company": 2.5})

        # -- five o'clock: the bell, the assembly, unhurried
        rung = wait("w.state.shot && w.state.shot.kind === 'gathering' ? w.state.caption : null", 120, "the bell", of=W)
        check("the bell: the camera goes to the fire and stays", bool(rung) and "The bell rings" in rung, str(rung))
        opened = wait("A.cur.meet && A.cur.meet.open ? 1 : 0", 120, "the assembly to open")
        pg.wait_for_timeout(1500)
        c = cam()
        slow = world("seconds_per_tick", "auto")
        check("the assembly has opened: the town takes its time, and the line says who came",
              bool(opened) and slow == {"seconds_per_tick": 2.0, "auto": True} and "The assembly begins" in pg.inner_text("#caption p") and abs(c[0] - fire["pos"][0]) + abs(c[1] - fire["pos"][1]) < 2.5,
              f"{slow} | {pg.inner_text('#caption p')} | cam {c}")
        pg.screenshot(path=f"{out}/show-04-assembly.png")
        custom = wait("/custom/.test(w.state.caption) ? w.state.caption : null", 150, "the custom in the line", of=W)
        still_there = W("w.state.shot && w.state.shot.kind")
        check("it stays for the proposal and the count", bool(custom) and still_there == "gathering", f"{custom} | {still_there} | {seen_shots[-5:]}")
        pg.screenshot(path=f"{out}/show-05-count.png")
        wait("A.cur.meet ? 0 : 1", 90, "them to go home")
        pg.wait_for_timeout(2500)
        brisk = world("seconds_per_tick")
        after = W("w.state.shot && w.state.shot.kind")
        check("they go home: brisk again, and the camera finds something else", brisk["seconds_per_tick"] == 0.5 and after and after != "gathering", f"{brisk} {after}")

        # -- a touch gives the camera back
        pg.mouse.move(700, 430); pg.mouse.down(); pg.mouse.up(); pg.wait_for_timeout(1200)
        back = world("auto", "pace", "seconds_per_tick")
        check("a touch gives the camera back, and the speed it had", not W("w.state.on") and "watching" not in pg.evaluate("document.getElementById('hud').className") and pg.is_hidden("#caption")
              and pg.is_visible("#ribbon") and back == {"auto": False, "pace": 0.3, "seconds_per_tick": 0.3}, str(back))
        pg.keyboard.press("Escape")

        # -- the evening, and the night
        fake.lean.update({"sleep": 600, "company": 0.01, "work": 0.01, "wood": 0.01, "stone": 0.01, "idle": 0.01, "explore": 0.01, "attend": 0.01, "build": 0.01, "eat": 0.5})
        post("/api/pace", {"pace": 0.25})
        asked = lambda: len(fake.asked("/v1/systemone"))
        fell = wait("A.S.passing ? A.cur.t : 0", 240, "the whole town to be asleep")
        began, n0, tick0 = time.time(), asked(), fell or 0
        pg.wait_for_timeout(900)
        badge = pg.inner_text("#badge")
        w3 = world("passing", "seconds_per_tick", "pace", "quick")
        check("everyone is asleep: the night passes, and the badge says so", bool(fell) and w3["passing"] is True and w3["seconds_per_tick"] == 0.04 and w3["pace"] == 0.25 and "the night passes" in badge, f"{w3} | {badge}")
        pg.screenshot(path=f"{out}/show-06-night.png")
        dawn = wait("!A.cur.clock.night ? A.cur.t : 0", 120, "the morning")
        took, n1 = time.time() - began, asked()
        ticks = (dawn or 0) - tick0
        check("a whole night in well under a minute, and nobody was asked what to do", bool(dawn) and ticks >= 300 and took < 60 and n1 - n0 <= 2, f"{ticks} world minutes in {took:.0f} s; {n1 - n0} requests to the decision model")
        check("what happened in it reached the page all the same: the chronicle's notice", "has been written into the chronicle" in heard(), heard()[-300:])
        fake.lean.update({"sleep": 0.02, "company": 2, "work": 2, "wood": 1.5, "idle": 0.4})
        up = wait("A.cur.bots.filter(b => b.task !== 'rest').length >= 8 ? A.cur.clock.hour * 100 + A.cur.clock.minute % 60 : 0", 120, "the town to be up")
        firsts = wait("!A.S.passing ? 1 : 0", 10, "the usual pace")
        check("in the morning they wake, not all at once, and the usual pace is back", bool(up) and 600 <= up <= 720 and world("passing", "seconds_per_tick") == {"passing": False, "seconds_per_tick": 0.25}, f"{up} {world('passing', 'seconds_per_tick')}")
        # quick nights can be switched off
        pg.click("#dock [data-card=settings]"); pg.wait_for_timeout(900)
        text = pg.inner_text(".card.right")
        pg.click("#quick"); pg.wait_for_timeout(700)
        off = world("quick")
        pg.click("#quick"); pg.wait_for_timeout(700)
        check("Settings has the switch for quick nights, and a picture of the view to save", "Quick nights" in text and "Save this view as a picture" in text and off == {"quick": False} and world("quick") == {"quick": True}, f"{off} | {text[-400:]}")
        with pg.expect_download(timeout=8000) as dl:
            pg.click("#snap")
        pic = dl.value.path()
        check("a picture of the view is saved: the town alone, as a PNG", dl.value.suggested_filename.startswith("Lanternfield-day-") and dl.value.suggested_filename.endswith(".png") and os.path.getsize(pic) > 20000
              and open(pic, "rb").read(8) == b"\x89PNG\r\n\x1a\n", f"{dl.value.suggested_filename} {os.path.getsize(pic)}")
        shutil.copy(pic, f"{out}/show-07-saved-view.png")
        pg.keyboard.press("Escape")

        # -- the town so far, as a film
        post("/api/pace", {"hold": True})
        pg.click("#dock [data-card=story]"); pg.wait_for_timeout(1200)
        pg.click(".keeps .btn >> text=The town so far"); pg.wait_for_timeout(2500)
        got = F("[film.on, film.frames.length, film.whole, film.playing]")
        hours = (get("/api/world")["last"] - t0) // 60
        check("the film: a picture for every hour of the past, and it plays", got[0] and got[2] and got[1] >= hours and got[1] >= 13 and "filming" in pg.evaluate("document.getElementById('hud').className")
              and pg.is_hidden("#ribbon") and "lanternfield" in pg.inner_text("#badge").lower() and "the past" in pg.inner_text("#badge").lower(), f"{got} of {hours} hours | {pg.inner_text('#badge')}")
        a0 = F("film.at"); pg.wait_for_timeout(700); a1 = F("film.at")
        day_label = pg.inner_text("#caption .day")
        check("it moves on, and says which day it shows", (a1 > a0 or a1 == got[1] - 1) and re.match(r"Day \d+, summer", day_label), f"{a0} {a1} {day_label}")
        pg.screenshot(path=f"{out}/show-08-film.png")
        wait("!film.playing && film.at === film.frames.length - 1 ? 1 : 0", 30, "the end of the film", of=F)
        check("at its end it stops, and can be played again", pg.inner_text("#caption .btn >> nth=0") == "Again", pg.inner_text("#caption"))
        with pg.expect_download(timeout=8000) as dl:
            pg.click("#caption .btn >> text=Save this picture")
        check("a picture of the film is saved", dl.value.suggested_filename.endswith(".png") and os.path.getsize(dl.value.path()) > 20000, dl.value.suggested_filename)
        can = pg.evaluate("!!(window.MediaRecorder && document.getElementById('world').captureStream)")
        if can:
            with pg.expect_download(timeout=60000) as dl:
                pg.click("#caption .btn >> text=Save as video")
            vid = dl.value.path()
            head = open(vid, "rb").read(4)
            saved = F("film.saved")
            check("the film is saved as a video", dl.value.suggested_filename.startswith("Lanternfield-days-") and os.path.getsize(vid) > 30000 and head == b"\x1a\x45\xdf\xa3" and saved["type"].startswith("video/"),
                  f"{dl.value.suggested_filename} {os.path.getsize(vid)} {head} {saved}")
            shutil.copy(vid, f"{out}/show-film.webm")
        else:
            check("this browser cannot record a canvas: the button says so and is off", pg.locator("#caption .btn >> text=Save as video").is_disabled())
        pg.click("#caption .btn >> text=Back to now"); pg.wait_for_timeout(1500)
        check("back to now: the page as it was, and the living town", not F("film.on") and A("A.live") and pg.is_visible("#ribbon") and pg.is_hidden("#caption") and A("A.cur.t") == get("/api/world")["last"], str(A("[A.live, A.cur.t]")))
        post("/api/pace", {"hold": False})

        # -- the chronicle as a book
        bk = ctx.new_page()
        bk.on("pageerror", lambda e: errs.append("book pageerror: " + str(e)))
        bk.goto(f"http://127.0.0.1:{PORT}/book"); bk.wait_for_timeout(1500)
        text = bk.inner_text("main")
        check("the chronicle as a book: the day that was written, with its date", "The chronicle of Lanternfield" in text and re.search(r"DAY 3\s*·\s*SUMMER", text.upper()) and "Print, or save as PDF" in text and len(text) > 200, text[:500])
        bk.screenshot(path=f"{out}/show-09-book.png", full_page=True)
        bk.close()

        # -- a phone
        ph = ctx.new_page(); ph.set_viewport_size({"width": 390, "height": 760})
        ph.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(2500)
        ph.click("#watch"); ph.wait_for_timeout(2500)
        box = ph.evaluate("(() => { const r = document.getElementById('caption').getBoundingClientRect(); return [r.left, r.right, document.documentElement.scrollWidth]; })()")
        check("on a phone the line fits, and nothing sticks out sideways", box[0] >= 0 and box[1] <= 390 and box[2] <= 390 and ph.is_visible("#caption"), str(box))
        ph.screenshot(path=f"{out}/show-10-phone.png")
        ph.click("#caption .btn"); ph.wait_for_timeout(600)
        ph.close()
        check("no page errors", not errs, "; ".join(errs[:4]))
        sent = [r["body"].get("app_id") for r in fake.requests if isinstance(r.get("body"), dict) and "app_id" in r["body"]]
        check("only the name “Tiiny People” was sent to the device", sent and set(sent) == {"Tiiny People"}, str(set(sent)))
        b.close()
finally:
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()
    fake.close()
print(f"\n{sum(checks)} of {len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
