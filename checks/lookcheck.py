"""A lived-in look, in a browser against the stand-in Tiiny: two prepared towns.
Hearthmere on a summer evening with a full moon: what has gathered round its homes and what each trade leaves at its
door; a load on a back; two children at play; butterflies, a fish rising; the land as a map with the town's names (on a
phone too); whoever idles by the fire of an evening sits down; at night the windows of those still up are lit, the
others sleep indoors and are not drawn, fireflies come, the moon lies on the water, and the minds are told of it.
Frostmere on a winter night without a moon: a darker night, no glint on the water, a snowman where a child lives, no
flowers, no fireflies. Then the model sheet with everything new on it. About five minutes.
usage: lookcheck.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, record
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18820
os.makedirs(out, exist_ok=True)
idle = lambda left: {"kind": "idle", "arg": "", "path": [], "left": left, "wait": 0}


def prepare(name, season, minute, moon):
    """A town of ten whose homes have stood for six days; eight are known for a trade, two are children; two places have names."""
    data = f"{out}/{name.lower()}"
    shutil.rmtree(data, ignore_errors=True); os.makedirs(data, exist_ok=True)
    rules = host.rules_for({"classic": True, "bots": 10, "season": season, "weather": "usual" if season == "winter" else "none", "wolves": "none"})
    rec, state = record.Record.create(os.path.join(data, f"{name.lower()}.db"), 5, rules, name)
    day = rules["day"]
    def fits(d):
        state["tick"] = d * day + minute
        sky, now = engine.weather(state, rules), engine.clock(state, rules)
        return now["season"] == season and now["moon"] == moon and (season != "winter" or (sky["snow"] >= 0.6 and sky["sky"] in ("clear", "cloudy")))
    t = state["tick"] = next(d for d in range(7, 900) if fits(d)) * day + minute
    state["age"] = 2
    ids = sorted(state["bots"], key=lambda k: int(k[1:]))
    homes = []
    for kind in ("shelter", "store", "field", "workshop", "well", "meeting_place", "shelter", "house", "weaver", "house", "kiln", "smithy", "shelter", "house", "shelter"):
        hid = f"h{state['next']}"
        state["next"] += 1
        b = state["buildings"][hid] = {"id": hid, "kind": kind, "pos": list(engine._site_for(state, rules, kind)), "done": True, "progress": 9999.0, "by": ids[len(state["buildings"]) % len(ids)],
                                       "since": t - 8 * day, "name": {"store": "The Long Table", "well": "Reedwater Well"}.get(kind, ""), "touched": t - 6 * day}
        engine._memo.clear()
        if kind == "store":
            b["goods"] = {"food": 160, "wood": 60, "stone": 40, "reeds": 20, "clay": 20, "ore": 10}
        if kind in ("shelter", "house"):
            homes.append(hid)
        if kind == "house":
            b.update(owners=[ids[len(homes) - 1]], level=1 + len(homes) % 3)
        if kind == "field":
            b.update(planted=t - 1000, grown=600)
    trades = list(rules["skills"]["trades"])
    fire = next(b for b in state["buildings"].values() if b["kind"] == "meeting_place")
    for i, b in enumerate(state["bots"][k] for k in ids):
        b.update(hunger=10.0, energy=88.0, pack={"food": 4}, home=homes[i % len(homes)], skill={trades[i]: 60 + i} if i < 8 else {}, born=t - 300 * day)      # (the eight grown-ups; since 7.2 there is a ninth trade, healing: the children have none)
        for o in ids:
            if o != b["id"]:
                b["bonds"][o] = {"k": 0.3, "l": 0.2}
    kids = [state["bots"][k] for k in ids[8:]]
    cx, cy = state["center"]
    clear = lambda x, y: all(state["rows"][y + dy][x + dx] in ".," and not engine.building_at(state, x + dx, y + dy) for dx in range(-2, 4) for dy in range(-2, 3))
    spot = next((x, y) for r in range(5, 14) for x in range(cx - r, cx + r) for y in range(cy - r, cy + r) if clear(x, y))
    for i, k in enumerate(kids):                    # two children with nothing to do, side by side on the meadow
        k.update(born=t - 3 * day, pos=[spot[0] + i, spot[1]], task=idle(700), wear={"cloak": [30, t], "scarf": [200, t]} if season == "winter" else {})
    fx, fy = fire["pos"]
    by_fire = [state["bots"][k] for k in ids[:3]]
    spots = [(fx + dx, fy + dy) for dx, dy in ((1, 1), (-1, 1), (1, -1), (0, 2), (2, 0), (-1, -1)) if not engine.building_at(state, fx + dx, fy + dy)]
    for b, p in zip(by_fire, spots):                # three with nothing to do near the fire, until twenty past ten
        b.update(pos=list(p), task=idle(232))       # (so that each of them is asked what to do once it is night)
    state["bots"][ids[3]]["pack"] = {"wood": 6, "food": 4}                # one with wood on its back
    for b in (state["bots"][k] for k in ids[3:8]):
        b["task"] = idle(20 + int(b["id"][1:]))     # (the others are asked what they do a little later, each at a time of its own)
    w, h = state["size"]
    water = min(((x, y) for x in range(w) for y in range(h) if state["rows"][y][x] == "~"), key=lambda p: abs(p[0] - cx) + abs(p[1] - cy))
    with rec.lock:
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(t),))
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
    rec._snapshot(state)
    rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.3); rec.set_setting("quick", False)
    known = engine.trades(state, rules)
    lives = {hid: [k for k in ids if state["bots"][k]["home"] == hid] for hid in homes}
    rec.close()
    return {"data": data, "world": name.lower(), "fire": fire["pos"], "ids": ids, "kids": [k["id"] for k in kids], "by_fire": [b["id"] for b in by_fire], "water": water,
            "known": {who: work for work, who in known.items()}, "lives": lives, "day": t // day + 1}


checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))
fake = FakeTiiny(running=())
fake.vary = True
cfg = fake.config(out)
asked = lambda since, words: [1 for r in fake.requests[since:] if words in json.dumps(r.get("body") or "")]


def serve(town):
    srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", town["world"], "--port", str(PORT), "--data", town["data"], "--tiiny-config", cfg, "--no-browser"],
                           stdout=open(f"{out}/look-server-{town['world']}.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    return srv
def stop(srv):
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()


summer = prepare("Hearthmere", "summer", 18 * 60 + 30, 4)
winter = prepare("Frostmere", "winter", 22 * 60 + 15, 0)
print(f"prepared: Hearthmere on the evening of day {summer['day']} of a summer with a full moon; Frostmere on a winter night without a moon (day {winter['day']})", flush=True)
srv = None
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        clock = lambda: A("A.cur.clock.hour * 100 + A.cur.clock.minute % 60")
        def wait(expr, secs, what, of=None, every=200):
            t0 = time.time()
            while time.time() - t0 < secs:
                got = (of or W)(expr)
                if got: return got
                pg.wait_for_timeout(every)
            print(f"  (waited {secs} s in vain for: {what})", flush=True)
            return None
        def until(hhmm, secs=240):
            t0 = time.time()
            while time.time() - t0 < secs and clock() < hhmm: pg.wait_for_timeout(300)
        def look(x, y, z, ms=2600):
            W(f"(w.flyTo({x}, {y}), w.zoomTo({z}))"); pg.wait_for_timeout(ms)

        # ---- Hearthmere: a summer evening
        fake.lean = {"sleep": 0.02, "company": 0.01, "work": 2, "wood": 1, "stone": 1, "idle": 0.5, "explore": 0.2, "store": 0.01, "attend": 0.01}
        srv = serve(summer)
        fx, fy = summer["fire"]
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        post("/api/pace", {"hold": True})                  # (the world waits while what stands still is looked at)
        look(fx, fy, 1.3)
        bots = A("A.cur.bots.map(b => ({id: b.id, name: b.name, trade: b.trade || '', home: b.home, stage: b.stage, task: b.task}))")
        told = {x["id"]: x["trade"] for x in bots if x["trade"]}
        check("a frame says whom the town knows for which work: eight of them, the children for none", told == summer["known"] and len(told) == 8 and not any(told.get(k) for k in summer["kids"]), str(told))
        patina = W("w.shown.patina")
        signs = {hid: [s for s in got if s in ("wood", "stone", "build", "farm", "fish", "weave", "smith", "herd")] for hid, got in patina.items()}
        fitting = all(len(signs.get(hid, [])) == 1 and signs[hid][0] in [summer["known"].get(k) for k in who] for hid, who in summer["lives"].items() if any(summer["known"].get(k) for k in who))
        check("every home shows the trade of someone who lives there, and only one", fitting and len({s[0] for s in signs.values() if s}) >= 6, json.dumps(signs))
        things = [s for got in patina.values() for s in got]
        check("round the homes, six days old in summer: woodpiles, benches, flower boxes; no pumpkins, no snowman",
              all(x in things for x in ("woodpile", "bench", "flowers")) and "pumpkins" not in things and "snowman" not in things, json.dumps(patina))
        pg.screenshot(path=f"{out}/look-01-homes.png")
        loads = W("w.shown.loads")
        check("whoever has wood in its pack carries it where it can be seen", loads.get(summer["ids"][3]) == "wood", str(loads))
        k0, k1 = summer["kids"]
        poses = W("w.shown.poses")
        p0 = W(f"[w.drawn['{k0}'], w.drawn['{k1}']]"); pg.wait_for_timeout(700); p1 = W(f"[w.drawn['{k0}'], w.drawn['{k1}']]")
        moved = lambda a, c: abs(a[0] - c[0]) + abs(a[1] - c[1])
        apart = moved(p1[0], p1[1])
        check("two children with nothing to do play: they chase each other round", poses.get(k0) == "play" and poses.get(k1) == "play" and moved(p0[0], p1[0]) > 0.1 and moved(p0[1], p1[1]) > 0.1 and 0.8 < apart < 1.9,
              f"{poses} {p0} {p1}")
        kx, ky = A(f"[A.cur.by['{k0}'].x, A.cur.by['{k0}'].y]")
        look(kx + 0.5, ky, 2.6, 2200); pg.screenshot(path=f"{out}/look-02-play.png")
        look(fx, fy, 1.3, 1800)
        check("butterflies come over the meadow by themselves on a summer day", bool(wait("w.shown.wild.flies >= 1", 40, "a butterfly")), str(W("w.shown.wild")))
        wx, wy = summer["water"]
        look(wx, wy, 1.6, 2200)
        check("a fish rises on the water", bool(wait("w.shown.wild.fish", 45, "a fish rising", every=120)), str(W("w.shown.wild")))
        look(fx, fy, 1.3, 1500)
        check("seen from near, the land is no map", W("w.shown.map") is None)
        look(fx, fy, 0.4, 5200)
        m = W("w.shown.map") or {}
        check("from far above it is a map: the town's name, what it has grown to, and the names it gave its places",
              m.get("town") == "Hearthmere" and m.get("grown") == "a town of 10" and sorted(m.get("names") or []) == ["Reedwater Well", "The Long Table"] and m.get("k") == 1, json.dumps(m))
        pg.screenshot(path=f"{out}/look-03-map.png")
        ph = b.new_context(viewport={"width": 390, "height": 780}, device_scale_factor=2, is_mobile=True, has_touch=True).new_page()
        ph.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(2500)
        ph.evaluate(f"import('/static/js/world.js').then(w => {{ w.flyTo({fx}, {fy}); w.zoomTo(0.42); }})"); ph.wait_for_timeout(5200)
        pm = ph.evaluate("import('/static/js/world.js').then(w => w.shown.map)") or {}
        check("the map on a phone: the same names, and nothing sticks out sideways", pm.get("town") == "Hearthmere" and len(pm.get("names") or []) == 2 and ph.evaluate("document.documentElement.scrollWidth") <= 390, json.dumps(pm))
        ph.screenshot(path=f"{out}/look-04-map-phone.png"); ph.close()
        look(fx, fy, 1.6, 2600)
        post("/api/pace", {"hold": False})
        until(2012)
        poses = W("w.shown.poses")
        sitting = [k for k in summer["by_fire"] if poses.get(k) == "sit"]
        check("of an evening, whoever has nothing to do by the fire sits down", len(sitting) >= 2 and clock() < 2200, f"{clock()} {poses} {A('A.cur.bots.map(b => [b.id, b.task])')}")
        pg.screenshot(path=f"{out}/look-05-by-the-fire.png")
        since = len(fake.requests)
        fake.lean.update({"sleep": 900, "work": 0.01, "wood": 0.01, "stone": 0.01, "idle": 0.01, "explore": 0.01, "make": 0.01, "material": 0.01})
        until(2306)
        post("/api/pace", {"hold": True})
        look(fx, fy, 1.3, 2400)
        night = W("w.shown.night"); now = A("A.cur.clock")
        title = pg.evaluate("document.querySelector('#badge canvas, .badge canvas, canvas[title]') && document.querySelector('canvas[title]').title")
        check("a night with a full moon: the clock says so, and so does the dial", now.get("moon") == 4 and now.get("night") and title == "A full moon", f"{now} {title!r}")
        check("and it is lighter than a night without one", night.get("dark") == 1 and abs(night.get("tint", 0) - 0.46) < 0.011, str(night))
        lit, abed, indoors = W("w.shown.lit"), W("w.shown.abed"), W("w.shown.indoors")
        frame = {x["id"]: x for x in A("A.cur.bots.map(b => ({id: b.id, task: b.task, home: b.home, x: b.x, y: b.y, moving: b.moving}))")}
        homes = {x["id"]: x for x in A("A.cur.buildings.map(b => ({id: b.id, x: b.x, y: b.y}))")}
        inbed = {k for k, x in frame.items() if x["task"] == "rest" and not x["moving"] and (x["x"], x["y"]) == (homes[x["home"]]["x"], homes[x["home"]]["y"])}
        up = {k for k, x in frame.items() if x["task"] != "rest" or x["moving"]}
        dark_homes = [hid for hid, who in summer["lives"].items() if not any(k in up for k in who)]      # (everyone who lives there is asleep, at home or wherever sleep took them)
        up_homes = [hid for hid, who in summer["lives"].items() if any(k in up for k in who)]
        check("the windows of those still up are lit, a home where everyone sleeps is dark",
              len(dark_homes) >= 1 and len(up_homes) >= 1 and all(h not in lit for h in dark_homes) and all(h in lit for h in up_homes), f"lit {lit} | dark homes {dark_homes} | up {up_homes} | in bed {sorted(inbed)}")
        check("whoever sleeps at home is indoors and not drawn: the house says so", len(inbed) >= 3 and set(indoors) == inbed and sum(abed.values()) == len(inbed), f"{sorted(indoors)} {sorted(inbed)} {abed}")
        check("light falls on the ground from windows, lanterns and the fire", W("w.shown.lights") >= 3, str(W("w.shown.lights")))
        pg.screenshot(path=f"{out}/look-06-night-full-moon.png")
        look(fx, fy, 1.0, 2000)
        check("fireflies come where the trees begin on a summer night", bool(wait("w.shown.wild.glow >= 2", 40, "fireflies")) and W("w.shown.wild.flies") == 0, str(W("w.shown.wild")))
        pg.screenshot(path=f"{out}/look-07-fireflies.png")
        look(wx, wy, 1.3, 2600)
        check("the full moon lies on the water", (W("w.shown.night") or {}).get("shine", 0) >= 1, str(W("w.shown.night")))
        pg.screenshot(path=f"{out}/look-08-moon-on-water.png")
        check("the minds are told that the moon is full", len(asked(since, "The moon is full tonight.")) >= 1 and not asked(0, "There is no moon tonight."), str(len(fake.requests) - since))
        post("/api/pace", {"hold": False})
        pg.goto("about:blank")                             # (the page leaves before its town is closed)
        stop(srv); srv = None

        # ---- Frostmere: a winter night without a moon
        since = len(fake.requests)
        fake.lean = {"sleep": 0.3, "company": 0.01, "work": 2, "wood": 1, "idle": 1, "explore": 0.2, "attend": 0.01}
        srv = serve(winter)
        fx, fy = winter["fire"]
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        look(fx, fy, 1.3)
        until(2306)
        post("/api/pace", {"hold": True}); pg.wait_for_timeout(900)
        night = W("w.shown.night"); now = A("A.cur.clock")
        title = pg.evaluate("document.querySelector('canvas[title]') && document.querySelector('canvas[title]').title")
        check("a night without a moon: the clock says so, and so does the dial", now.get("moon") == 0 and now.get("season") == "winter" and title == "No moon tonight", f"{now} {title!r}")
        check("it is darker than the night with a full moon", night.get("dark") == 1 and abs(night.get("tint", 0) - 0.62) < 0.011, str(night))
        patina = W("w.shown.patina")
        things = [s for got in patina.values() for s in got]
        kid_homes = {hid for hid, who in winter["lives"].items() if any(k in winter["kids"] for k in who)}
        check("in the snow a snowman stands where a child lives, and nowhere else; nothing is in flower",
              kid_homes and all(("snowman" in patina.get(hid, [])) == (hid in kid_homes) for hid in winter["lives"]) and "flowers" not in things and "woodpile" in things, json.dumps(patina))
        pg.screenshot(path=f"{out}/look-09-night-no-moon.png")
        wx, wy = winter["water"]
        look(wx, wy, 1.3, 2600)
        wild = W("w.shown.wild")
        check("no moon on the water, no fireflies, no butterflies", (W("w.shown.night") or {}).get("shine") == 0 and wild.get("glow") == 0 and wild.get("flies") == 0, f"{W('w.shown.night')} {wild}")
        post("/api/pace", {"hold": False})
        wait("1", 1, "")
        t0 = time.time()
        while time.time() - t0 < 60 and not asked(since, "There is no moon tonight."): pg.wait_for_timeout(400)
        check("the minds are told that there is no moon", len(asked(since, "There is no moon tonight.")) >= 1 and not asked(since, "The moon is full tonight."))

        # ---- the model sheet
        sh = ctx.new_page(); sh.set_viewport_size({"width": 1700, "height": 1000})
        sh.on("pageerror", lambda e: errs.append("sheet: " + str(e)))
        sh.goto(f"http://127.0.0.1:{PORT}/static/sheet.html?z=2"); sh.wait_for_timeout(1200)
        size = sh.evaluate("[document.getElementById('sheet').width, document.getElementById('sheet').height]")
        check("the model sheet draws, with the rows for the lived-in look", size[0] > 1000 and size[1] > 70 * 2 * 80, str(size))
        sh.screenshot(path=f"{out}/look-10-sheet.png", full_page=True, clip={"x": 0, "y": 40 + 140 * 26 - 8, "width": 110 + 152 * 9, "height": 140 * 4 + 16})
        sh.close()
        check("no page errors", not errs, "; ".join(errs[:4]))
        sent = [r["body"].get("app_id") for r in fake.requests if isinstance(r.get("body"), dict) and "app_id" in r["body"]]
        check("only the name “Tiiny People” was sent to the device", sent and set(sent) == {"Tiiny People"}, str(set(sent)))
        b.close()
finally:
    if srv: stop(srv)
    fake.close()
print(f"\n{sum(checks)} of {len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
