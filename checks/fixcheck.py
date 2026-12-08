"""What a nine-day town showed its owner, in a browser against the stand-in Tiiny. Roundfield, a town of ten on a
summer morning at four times the usual speed, with voices: "look" in a card goes there and marks it (a building far
out, a place, a face; from far above; on a phone); the picture made from kept patches is the picture drawn tile by
tile; nobody talks over anybody; the pick is a dull knock; Settings says how it runs; the Town card says when winter
is; the dock has a Film button. Lastleaf, on the last evening of autumn: winter comes, and the page says so. Daysend,
three days old: its film as a GIF, a picture a day. And a very sharp screen in a browser that draws without a
graphics card: the picture is made of fewer pixels until it is smooth. About seven minutes.
usage: fixcheck.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny, NAMED
from town import engine, host, record
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops

out = sys.argv[1]; PORT = 18853
os.makedirs(out, exist_ok=True)
idle = lambda n: {"kind": "idle", "arg": "", "path": [], "left": n, "wait": 0}


def prepare(name, season, minute, day=2, wolves="none", outposts=True, free=False):
    data = f"{out}/{name.lower()}"
    shutil.rmtree(data, ignore_errors=True); os.makedirs(data, exist_ok=True)
    rules = host.rules_for({"classic": True, "bots": 10, "season": season, "weather": "none", "wolves": wolves})
    rec, state = record.Record.create(os.path.join(data, f"{name.lower()}.db"), 7, rules, name)
    t = state["tick"] = day * rules["day"] + minute
    state["age"] = 2
    ids = sorted(state["bots"], key=lambda k: int(k[1:]))
    homes = []
    for kind in ("shelter", "store", "field", "workshop", "well", "meeting_place", "shelter", "shelter", "field", "shelter") + (("jetty", "lodge", "quarry") if outposts else ()):
        hid = f"h{state['next']}"
        state["next"] += 1
        b = state["buildings"][hid] = {"id": hid, "kind": kind, "pos": list(engine._site_for(state, rules, kind)), "done": True, "progress": 9999.0, "by": ids[len(state["buildings"]) % len(ids)],
                                       "since": t - 2 * rules["day"], "name": "", "touched": t - rules["day"]}
        engine._memo.clear()
        if kind == "store": b["goods"] = {"food": 160, "wood": 60, "stone": 40}
        if kind == "shelter": homes.append(hid)
        if kind == "field": b.update(planted=t - 1000, grown=600)
    fire = next(b for b in state["buildings"].values() if b["kind"] == "meeting_place")
    for i, b in enumerate(state["bots"][k] for k in ids):
        home = state["buildings"][homes[i % len(homes)]]
        b.update(hunger=8.0, energy=92.0, pack={"food": 4}, home=home["id"], born=t - 300 * rules["day"], walked=-10 ** 9)
        if not free: b.update(pos=list(home["pos"]), task=idle(900 + i))
        for o in ids:
            if o != b["id"]: b["bonds"][o] = {"k": 0.35, "l": 0.25}
    cx, cy = state["center"]
    for i in range(2, 9):                                    # a way out of the middle: trodden, and paved for a stretch (a lantern or two)
        if f"{cx + i},{cy + 1}" not in {f"{q['pos'][0]},{q['pos'][1]}" for q in state["buildings"].values()}:
            (state.setdefault("paved", {}) if i < 6 else state.setdefault("trails", {}))[f"{cx + i},{cy + 1}"] = 1 if i < 6 else 60
    found = None
    if state.get("marks"):
        found = next(m for m in state["marks"].values() if m["kind"] == "spring")
        engine._find(state, rules, state["bots"][ids[1]], found, [])
        found["found"]["t"] = t - 600; found["name"] = "Steamwater"
    with rec.lock:
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(t),)); rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
    rec._snapshot(state)
    rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.5); rec.set_setting("quick", False)
    rec.close()
    return {"data": data, "world": name.lower(), "rules": rules, "t": t, "place": found and {"id": found["id"], "pos": found["pos"]}, "center": [cx, cy]}


checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))


def serve(town, fake, minds=None):
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/app", timeout=2); sys.exit(f"port {PORT} is taken")
    except SystemExit: raise
    except Exception: pass
    srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", town["world"], "--port", str(PORT), "--data", town["data"], "--tiiny-config", fake.config(out), "--no-browser"]
                           + (["--minds", minds] if minds else []), stdout=open(f"{out}/{town['world']}-server.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(120):
        try: get("/api/world"); return srv
        except Exception: time.sleep(0.25)
    raise SystemExit("the program did not start: " + open(f"{out}/{town['world']}-server.log").read()[-500:])


def stop(srv):
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()


def page(b, w=1440, h=900, dpr=1, phone=False):
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=dpr, accept_downloads=True, is_mobile=phone, has_touch=phone)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2600)
    return ctx, pg


def tools(pg):
    Wd = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
    A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
    def until(fn, secs, step=120):
        t0 = time.time()
        while time.time() - t0 < secs:
            got = fn()
            if got: return got
            pg.wait_for_timeout(step)
        return None
    return Wd, A, until


fake = FakeTiiny(running=())
fake.vary = True
fake.lean = {"company": 40, "work": 1.5, "wood": 1, "stone": 3, "sleep": 0.02, "idle": 0.3, "explore": 0.2, "attend": 2, "build": 0.2}
fake.delay = {"/v1/systemone": 0.3, "/v1/chat/completions": 0.9, "/v1/audio/speech": 0.4}
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None, args=["--autoplay-policy=no-user-gesture-required"])

        # ---------------------------------------------------------------- Roundfield: a summer morning, four times as fast
        town = prepare("Roundfield", "summer", 9 * 60, free=True)
        srv = serve(town, fake)
        try:
            ctx, pg = page(b)
            Wd, A, until = tools(pg)
            f = get("/api/frame?nodes=1")
            built = [x for x in f["buildings"] if x["kind"] != "field"]
            cx, cy = town["center"]
            far = max(built, key=lambda x: abs(x["x"] - cx) + abs(x["y"] - cy))
            print(f"prepared: Roundfield, {len(f['bots'])} inhabitants, {len(f['buildings'])} buildings; the furthest is the {far['kind']} at {[far['x'], far['y']]}, {abs(far['x'] - cx) + abs(far['y'] - cy)} steps from the middle", flush=True)

            # -- the picture: from kept patches, and the same as drawn tile by tile
            c = until(lambda: (lambda k: k if k["patches"] > 0 and k["baked"] == 0 and k["live"] == 0 else None)(Wd("({...w.cache})")), 6)
            check("the ground is shown from kept patches, and what grows from kept pictures", bool(c) and c["sprites"] > 3 and c["nodes"] > 50, str(c or Wd("({...w.cache})")))
            post("/api/pace", {"hold": True}); pg.wait_for_timeout(600)
            pg.add_style_tag(content="#hud.cmp { display: none !important; }")
            same = []
            for z, off in ((1.5, (0.4, 0.2)), (1.0, (3.1, -2.4)), (0.5, (0.0, 0.0))):
                shots = {}
                pg.evaluate("document.getElementById('hud').classList.add('cmp')")
                for on in (True, False):
                    Wd(f"(w.setCache({'true' if on else 'false'}), w.cam.follow = false, w.cam.to = null, w.cam.zto = null, w.cam.x = {cx + off[0]}, w.cam.y = {cy + off[1]}, w.cam.z = {z}, 1)")
                    pg.wait_for_timeout(1200)
                    shots[on] = f"{out}/fix-same-z{z}-{'kept' if on else 'drawn'}.png"; pg.screenshot(path=shots[on])
                pg.evaluate("document.getElementById('hud').classList.remove('cmp')")
                P, Q = Image.open(shots[True]).convert("RGB"), Image.open(shots[False]).convert("RGB")
                diff = ImageChops.difference(P, Q).convert("L").point(lambda v: 255 if v > 40 else 0)
                part = sum(1 for v in diff.getdata() if v) / (P.width * P.height)
                bg = (0x1d, 0x2c, 0x36)
                holes = sum(1 for p, q in zip(P.getdata(), Q.getdata()) if max(abs(p[0] - bg[0]), abs(p[1] - bg[1]), abs(p[2] - bg[2])) < 4 and max(abs(q[0] - bg[0]), abs(q[1] - bg[1]), abs(q[2] - bg[2])) > 24)
                same.append((z, round(part * 100, 2), holes))
            Wd("(w.setCache(true), 1)")
            check("the picture from kept patches is the picture drawn tile by tile, close up and from far above", all(p < 1.5 and h < 40 for _, p, h in same), f"(zoom, % differing by more than a shade, pixels of nothing): {same}")
            post("/api/pace", {"hold": False, "pace": 0.5})

            # -- look: there, and marked
            cam = lambda: Wd("[w.cam.x, w.cam.y, w.cam.z]")
            Wd(f"(w.cam.follow = false, w.cam.to = null, w.cam.x = {cx}, w.cam.y = {cy}, w.cam.z = 1.2, 1)")
            pg.click("#dock [data-card=town]"); pg.wait_for_timeout(900)
            looks = pg.locator(".card.right button.link", has_text="look")
            n_built = len(built)
            check("the Town card has a look for everything that stands, and for every place that was found", looks.count() == n_built + 1, f"{looks.count()} for {n_built} buildings and a place")
            t0 = time.time()
            looks.nth(built.index(far)).click()
            there = until(lambda: (lambda c: c if abs(c[0] - far["x"]) + abs(c[1] - far["y"]) < 0.6 else None)(cam()), 2.0, step=60)
            took = time.time() - t0
            m = Wd("w.shown.mark")
            check("look: the camera is there within a second and a half", bool(there) and took < 1.6, f"{took:.2f} s, cam {cam()} wanted {[far['x'], far['y']]}")
            check("and it is marked: a ring goes out from it and an arrow bobs above", bool(m) and m.get("building") == far["id"] and m["left"] > 0.5, str(m))
            pg.screenshot(path=f"{out}/fix-01-look.png")
            check("its card opens beside, as before", pg.locator(".card.left").count() == 1 and Wd("w.shown.held") == {"building": far["id"]}, str(Wd("w.shown.held")))
            pg.wait_for_timeout(5600)
            check("the mark goes after five seconds; a quiet ring stays while the card is open", Wd("w.shown.mark") is None and Wd("w.shown.held") == {"building": far["id"]}, f"{Wd('w.shown.mark')} {Wd('w.shown.held')}")
            pg.screenshot(path=f"{out}/fix-02-held.png")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
            check("the card closed, the ring is gone", Wd("w.shown.held") is None and pg.locator(".card.left").count() == 0)
            # from far above and far away: it also comes closer
            Wd(f"(w.cam.follow = false, w.cam.to = null, w.cam.x = 6, w.cam.y = 70, w.cam.z = 0.45, 1)"); pg.wait_for_timeout(400)
            pg.click("#dock [data-card=town]"); pg.wait_for_timeout(300)
            if pg.locator(".card.right").count() == 0: pg.click("#dock [data-card=town]"); pg.wait_for_timeout(700)
            looks = pg.locator(".card.right button.link", has_text="look")
            t0 = time.time()
            looks.nth(n_built).click()
            spot = town["place"]["pos"]
            there = until(lambda: (lambda c: c if abs(c[0] - spot[0]) + abs(c[1] - spot[1]) < 0.6 and c[2] > 1.3 else None)(cam()), 2.5, step=60)
            took = time.time() - t0
            m = Wd("w.shown.mark")
            check("look at a place, from the far corner and from far above: there, closer, and marked", bool(there) and took < 2.2 and bool(m) and m.get("place") == town["place"]["id"], f"{took:.2f} s, cam {cam()} wanted {spot}, mark {m}")
            pg.screenshot(path=f"{out}/fix-03-place.png")
            pg.click("#dock [data-card=people]"); pg.wait_for_timeout(700)
            who = pg.locator(".card.right button.person").nth(3)
            name = who.locator("b").inner_text()
            who.click(); pg.wait_for_timeout(1300)
            sel = A("A.selected"); m = Wd("w.shown.mark"); at = A(f"[A.cur.by['{sel}'].x, A.cur.by['{sel}'].y, A.cur.by['{sel}'].name]") if sel else None
            c = cam()
            check("a face in a card: that one is followed, and marked", bool(sel) and at[2] == name and bool(m) and m.get("bot") == sel and abs(c[0] - at[0]) + abs(c[1] - at[1]) < 3, f"{name} {sel} {at} cam {c} mark {m}")
            pg.screenshot(path=f"{out}/fix-04-face.png")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(300)

            # -- the Town card on winter and the wolves; the dock
            W0 = get("/api/world")
            pg.click("#dock [data-card=town]"); pg.wait_for_timeout(900)
            text = pg.locator(".card.right").inner_text()
            sd = W0["season_days"]; turn = town["t"] // W0["day"] // sd
            away = (W0["seasons"].index("winter") - (turn + W0.get("first_season", 0))) % len(W0["seasons"])
            check("the Town card has a button for the film of the town so far", pg.locator(".card.right button", has_text="Watch it as a film").count() == 1)
            dock = pg.locator("#dock .btn").all_inner_texts()
            check("the dock has a Film button beside Watch", dock[:2] == ["Watch", "Film"], str(dock))
            pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
            print(f"  (this town was made without wolves; winter is {away} seasons away: day {(turn + away) * sd + 1})", flush=True)

            # -- voices: nobody talks over anybody
            post("/api/settings", {"voices": True})
            until(lambda: NAMED in fake.running, 20)
            pg.click("#sound"); pg.wait_for_timeout(500)
            Sd = lambda expr: pg.evaluate(f"import('/static/js/sound.js').then(s => {expr})")
            got = until(lambda: (lambda v: v if v["played"] >= 6 else None)(Sd("({played: s.voices.played, dropped: s.voices.dropped, most: s.voices.most})")), 150, step=1000)
            log = Sd("s.voices.log.map(e => [Math.round(e.start), Math.round(e.end)])")
            over = [(p, q) for p, q in zip(log, log[1:]) if p[1] and q[0] < p[1] - 5]
            st = get("/api/tiiny")["status"].get("thoughts") or {}
            check("voices: several lines were heard, and never two at once", bool(got) and got["most"] <= 1 and not over, f"{got or Sd('({...s.voices})')} overlaps {over[:3]} log {log[-6:]}")
            check("the town gave only one talk a voice at a time, and says how many lines stayed words", isinstance(st.get("unspoken"), int), str(st))
            print(f"  (heard {got and got['played']} lines, {got and got['dropped']} not said because their turn came too late; {st.get('unspoken')} lines of other talks were shown as words only)", flush=True)

            # -- the pick, in numbers
            old, new = Sd("s.strokeOf('pick', true)"), Sd("s.strokeOf('pick')")
            axe = Sd("s.strokeOf('axe')")
            check("the pick is a dull knock now: far lower, and less than half as loud", new["pitch"] < 0.5 * old["pitch"] and new["pitch"] < 1000 and new["loud"] < 0.5 * old["loud"] and new["peak"] < old["peak"] and new["loud"] > 0.0005, f"before {old} now {new}")
            print(f"  (a stroke of the pick before: most of it at about {old['pitch']} Hz, strength {old['loud']}, peak {old['peak']}; now: about {new['pitch']} Hz, strength {new['loud']} ({round(new['loud'] / old['loud'] * 100)}%), peak {new['peak']}; the axe: {axe})", flush=True)

            # -- Settings: how it runs
            pg.click("#dock [data-card=settings]"); pg.wait_for_timeout(1500)
            runs = pg.locator("#runs").inner_text()
            import re
            check("Settings says how it runs: pictures a second, what one takes, how the minutes arrive", bool(re.search(r"\d+ pictures a second; one takes [\d.]+ ms to work out\. A minute of the town arrives every [\d.]+ s \(set: 0\.5 s\)", runs)), runs)
            sw = pg.locator(".card.right .house", has_text="Sounds of work")
            check("and has a switch for the sounds of work, and one to keep the picture always sharp", sw.count() == 1 and "On" in sw.inner_text() and pg.locator(".card.right .house", has_text="Always sharp").count() == 1)
            sw.locator("button").click(); pg.wait_for_timeout(200)
            check("switched off, no tool is heard", Sd("(s.hit({tool: 'pick', near: 1}), s.soundOn())") is True and "Off" in sw.inner_text() and pg.evaluate("JSON.parse(localStorage.getItem('tiinypeople:prefs')).work") is False)
            sw.locator("button").click()
            print(f"  ({runs})", flush=True)
            pg.screenshot(path=f"{out}/fix-05-settings.png")
            pg.keyboard.press("Escape")
            ctx.close()

            # -- a phone: look goes there, in the part of the picture the card leaves free
            ctx, pg = page(b, 390, 844, 3, phone=True)
            Wd, A, until = tools(pg)
            pg.tap("#dock [data-card=town]"); pg.wait_for_timeout(900)
            looks = pg.locator(".card.right button.link", has_text="look")
            looks.nth(built.index(far)).scroll_into_view_if_needed(); looks.nth(built.index(far)).tap()
            there = until(lambda: (lambda c: c if abs(c[0] - far["x"]) + abs(c[1] - far["y"]) < 0.6 else None)(Wd("[w.cam.x, w.cam.y, w.cam.z]")), 2.5, step=60)
            m, ins = Wd("w.shown.mark"), Wd("({...w.inset})")
            box = pg.evaluate("(() => { const r = document.querySelector('#dock').getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom, innerWidth]; })()")
            check("on a phone: there, marked, and shown in the half the card leaves free", bool(there) and bool(m) and m.get("building") == far["id"] and ins["bottom"] > 300 and pg.locator(".card").count() == 1, f"{there} {m} {ins}")
            check("the dock with its Film button fits a phone's width", box[0] >= 0 and box[1] <= box[4], str(box))
            pg.screenshot(path=f"{out}/fix-06-phone.png")
            ctx.close()
        finally:
            stop(srv)

        # ---------------------------------------------------------------- Lastleaf: the last evening of autumn
        fake2 = FakeTiiny(running=())
        town = prepare("Lastleaf", "autumn", 23 * 60 + 52, day=6, wolves="shy", outposts=False)
        srv = serve(town, fake2, minds="stand-in")
        try:
            post("/api/pace", {"hold": True})              # (the world stands still until the card has been read: winter is eight minutes away)
            ctx, pg = page(b)
            Wd, A, until = tools(pg)
            W0 = get("/api/world")
            check("(prepared: minutes before winter)", A("A.cur.clock.season") == "autumn" and W0["wolves"] == "shy", str(W0.get("wolves")))
            pg.click("#dock [data-card=town]"); pg.wait_for_timeout(900)
            text = pg.locator(".card.right").inner_text()
            check("the Town card says when winter begins", "On winter nights wolves may come (shy). Winter begins on day 8." in text, text[text.find("On winter"):][:160])
            post("/api/pace", {"pace": 0.3, "hold": False})
            note = until(lambda: next((n for n in pg.locator("#notices .notice").all_inner_texts() if "Winter has come" in n), None), 40, step=300)
            check("on the first morning of winter a notice says so, and that wolves may come", bool(note) and "wolves may come out of the dark" in note, str(note))
            pg.wait_for_timeout(2600)
            text = pg.locator(".card.right").inner_text()
            check("and the Town card: it is winter now, until day 14", "It is winter now, until day 14." in text, text[text.find("On winter"):][:160])
            c = until(lambda: (lambda k: k if k["patches"] > 0 and k["live"] == 0 else None)(Wd("({...w.cache})")), 6)
            check("the season moves on, and the kept patches with it", bool(c), str(c))
            pg.screenshot(path=f"{out}/fix-07-winter.png")
            ctx.close()
        finally:
            stop(srv); fake2.close()

        # ---------------------------------------------------------------- Daysend: three days of a town, as a GIF
        data = f"{out}/daysend"; shutil.rmtree(data, ignore_errors=True); os.makedirs(data, exist_ok=True)
        fake3 = FakeTiiny(running=())
        subprocess.run([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "Daysend", "--seed", "11", "--days", "3", "--minds", "stand-in", "--data", data, "--tiiny-config", fake3.config(out), "--no-browser"],
                       stdout=open(f"{out}/daysend-run.log", "w"), stderr=subprocess.STDOUT, timeout=300)
        srv = serve({"world": "daysend", "data": data}, fake3, minds="stand-in")
        try:
            ctx, pg = page(b)
            Wd, A, until = tools(pg)
            F = lambda expr: pg.evaluate(f"import('/static/js/film.js').then(m => {{ const film = m.film; return {expr}; }})")
            post("/api/pace", {"hold": True})
            pg.click("#film"); pg.wait_for_timeout(1200)
            check("the Film button in the dock opens the film of the town so far", F("film.on") is True and pg.locator("#caption button", has_text="Save as GIF").count() == 1, str(F("film.on")))
            until(lambda: F("film.whole"), 30, step=300)
            with pg.expect_download(timeout=120000) as dl:
                pg.locator("#caption button", has_text="Save as GIF").click()
            path = f"{out}/fix-daysend.gif"; dl.value.save_as(path)
            saved = F("film.saved")
            im = Image.open(path)
            frames = getattr(im, "n_frames", 1)
            sizes = set()
            for i in range(frames): im.seek(i); sizes.add(im.size)
            colours = len(set(Image.open(path).convert("RGB").getdata()))
            check("Save as GIF: a picture for each day that has had its noon, 640 wide, playing round and round", frames == 3 and sizes == {(640, im.size[1])} and im.info.get("loop") == 0 and saved and saved["type"] == "image/gif" and saved["pictures"] == 3 and colours > 40,
                  f"{frames} pictures {sizes} loop {im.info.get('loop')} saved {saved} colours {colours}")
            first = Image.open(path).convert("RGB")
            first.save(f"{out}/fix-08-gif-first.png")
            print(f"  (the GIF: {os.path.getsize(path) // 1024} KB for {frames} pictures of {im.size[0]}x{im.size[1]}; named {saved and saved['name']})", flush=True)
            check("the film is where it was afterwards, and can be left", F("film.gif") is None and pg.locator("#caption button", has_text="Back to now").count() == 1)
            pg.locator("#caption button", has_text="Back to now").click(); pg.wait_for_timeout(600)
            ctx.close()

            # -- a very sharp screen, drawn without a graphics card: fewer pixels until it is smooth
            ctx, pg = page(b, 1920, 1080, 2)
            Wd, A, until = tools(pg)
            post("/api/pace", {"hold": False, "pace": 0.5})
            Wd("(w.cam.z = 1.2, 1)"); pg.wait_for_timeout(3000)
            before = Wd("[w.runs().fps, w.canvas().width, w.sharp.at]")
            Wd("(w.sharp.force = true, 1)")
            stepped = until(lambda: (lambda s: s if s[2] >= 1 else None)(Wd("[w.runs().fps, w.canvas().width, w.sharp.at, w.sharp.stuck]")), 14, step=400)
            pg.wait_for_timeout(9000)
            after = Wd("[w.runs().fps, w.canvas().width, w.sharp.at, w.sharp.stuck]")
            if before[0] >= 42:
                check("(this browser held the sharp picture: nothing to do, and nothing was done)", after[2] == 0, f"{before} {after}")
            else:
                check("too slow at full sharpness: the picture is made of fewer pixels, and it runs better for it", bool(stepped) and after[1] < before[1] and (after[0] >= before[0] * 1.12 or after[3]), f"before {before}, stepped {stepped}, after {after}")
            print(f"  (3840x2160 pixels: {before[0]} pictures a second; then {after[1]} pixels wide: {after[0]} a second; step {after[2]}{', given up: not the pixels' if after[3] else ''})", flush=True)
            pg.screenshot(path=f"{out}/fix-09-sharp.png")
            ctx.close()
        finally:
            stop(srv); fake3.close()
        b.close()
finally:
    fake.close()
bad = [e for e in errs if "favicon" not in e]
check("no page errors", not bad, " || ".join(bad[:4]))
print(f"\n{sum(checks)} of {len(checks)} pass")
