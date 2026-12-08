"""Customs that count, in a browser against the stand-in Tiiny: three prepared towns of one and the same land.
Lanternfield on the evening of a day of rest: the town keeps four customs (doors and shutters in one colour, a lantern
at every door, one flag, a day of rest): the page is told what changes its looks and draws it; a notice says what
today is; the Town card says what each custom changes; then the bell rings, someone is asked which custom to propose
and proposes one that counts, the town votes, and the notice, the story and the Town card say what it changed. A
custom that was given up earlier that day is told as that. On a phone too.
The same town at night (flowers at every window as well): the lanterns burn. Plainfield, the same town without
customs: none of it is drawn. About four minutes.
usage: lawcheck.py OUT"""
import json, os, shutil, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, record
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18824
os.makedirs(out, exist_ok=True)
idle = lambda left: {"kind": "idle", "arg": "", "path": [], "left": left, "wait": 0}
RULES = host.RULES
CAT = RULES["laws"]["kinds"]


def prepare(name, minute, laws, want="", rest=False, asleep=False):
    """A village of ten with shelters, two houses, a store, a workshop, a weaver and a meeting place; the customs in
    `laws` ({key: colour or 1}) as if they had been taken up two days ago. `want`: on a day on which that custom is
    on offer at the assembly; `rest`: and which is the day of rest."""
    data = f"{out}/{name.lower().replace(' ', '-')}"
    shutil.rmtree(data, ignore_errors=True); os.makedirs(data, exist_ok=True)
    rules = host.rules_for({"classic": True, "bots": 10, "season": "summer", "weather": "none", "wolves": "none"})
    rec, state = record.Record.create(os.path.join(data, "town.db"), 7, rules, name.split(" ")[0])
    day = rules["day"]
    state["age"] = 1
    ids = sorted(state["bots"], key=lambda k: int(k[1:]))
    homes = []
    for kind in ("shelter", "store", "field", "workshop", "meeting_place", "shelter", "shelter", "weaver", "house", "house", "field"):
        hid = f"h{state['next']}"
        state["next"] += 1
        b = state["buildings"][hid] = {"id": hid, "kind": kind, "pos": list(engine._site_for(state, rules, kind)), "done": True, "progress": 9999.0, "by": ids[len(state["buildings"]) % len(ids)],
                                       "since": 0, "name": "", "touched": 0}
        engine._memo.clear()
        if kind == "store":
            b["goods"] = {"food": 160, "wood": 60, "stone": 40}
        if kind == "house":
            b.update(level=1 + len(homes) % 2, owners=[ids[len(homes)]])
        if kind in ("shelter", "house"):
            homes.append(hid)
        if kind == "field":
            b.update(planted=0, grown=600)
    for key, colour in laws.items():
        state.setdefault("laws", {})[key] = dict({"t": 0, "by": ids[1], "text": CAT[key]["text"].replace("{colour}", str(colour))}, **({"colour": colour} if CAT[key].get("colour") else {}))
    fits = lambda d: (not want or want in [o["id"] for o in engine.offers(dict(state, tick=d * day + 1040), rules, ids[0])]) and (not rest or d % CAT["restday"]["every"] == CAT["restday"]["every"] - 1) \
        and engine.clock(dict(state, tick=d * day + minute), rules)["season"] == "summer"
    d = next(d for d in range(3, 400) if fits(d))
    t = state["tick"] = d * day + minute
    for key in state.get("laws", {}):
        state["laws"][key]["t"] = t - 2 * day
    for b in state["buildings"].values():
        b.update(since=t - 3 * day, touched=t - day)
    for i, b in enumerate(state["bots"][k] for k in ids):
        home = state["buildings"][homes[i % len(homes)]]
        b.update(hunger=8.0, energy=92.0, pack={"food": 4}, home=home["id"], pos=[state["center"][0] - 3 + i, state["center"][1] + 10], born=t - 300 * day, task=idle(700 + i), walked=t, looked=t)
        if asleep:
            b.update(pos=list(home["pos"]), energy=40.0, task={"kind": "rest", "arg": "", "path": [], "left": 10 ** 6, "wait": 0})
        for o in ids:
            if o != b["id"]:
                b["bonds"][o] = {"k": 0.3, "l": 0.2}
    return rec, state, rules, ids, data, d


def kept(rec, state, data, **more):
    t = state["tick"]
    with rec.lock:
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(t),))
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
        for e in more.pop("events", []):
            rec.db.execute("INSERT INTO events (tick, kind, bot, data) VALUES (?, ?, ?, ?)", (t, e["k"], e.get("bot", ""), json.dumps(dict(e, t=t))))
        rec.db.commit()
    rec._snapshot(state)
    rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.3); rec.set_setting("quick", False)
    fire = next(b["pos"] for b in state["buildings"].values() if b["kind"] == "meeting_place")
    doors = [b["pos"] for b in state["buildings"].values() if b["kind"] in ("shelter", "house", "store", "workshop", "weaver")]
    rec.close()
    return dict({"data": data, "fire": fire, "doors": doors, "center": state["center"], "names": {k: b["name"] for k, b in state["bots"].items()}, "laws": dict(state.get("laws") or {})}, **more)


LOOKS = {"doors": "blue", "lanterns": 1, "flag": "red"}
rec, s, rules, ids, data, day = prepare("Lanternfield", 16 * 60 + 40, dict(LOOKS, restday=1), want="replant", rest=True)
for k in ids:                       # the bell rings in twenty minutes: until then they have nothing to do
    s["bots"][k]["task"] = idle(19 + int(k[1:]) % 3)
gone = {"k": "custom", "bot": ids[2], "text": "We eat when we are hungry, not when the moon says so.", "yes": 6, "no": 3, "kept": True, "for": ids[:6], "against": ids[6:9],
        "drop": "moonfeast", "was": "We feast together whenever the moon is full.", "does": CAT["moonfeast"]["does"], "ended": ["moonfeast"]}
evening = kept(rec, s, data, events=[gone], day=day, proposer_names=[s["bots"][k]["name"] for k in ids])
rec, s, rules, ids, data, _ = prepare("Lanternfield by night", 23 * 60 + 30, dict(LOOKS, flowers=1), asleep=True)
night = kept(rec, s, data)
rec, s, rules, ids, data, _ = prepare("Plainfield", 16 * 60 + 40, {})
plain = kept(rec, s, data)

checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))
fake = FakeTiiny(running=())
fake.vary = True
cfg = fake.config(out)


def serve(town):
    srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "town", "--port", str(PORT), "--data", town["data"], "--tiiny-config", cfg, "--no-browser"],
                           stdout=open(f"{out}/law-server-{os.path.basename(town['data'])}.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    return srv
def stop(srv):
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()


def colours(path, wanted):
    """How many pixels of a picture have exactly each of these colours ({name: (r, g, b)})."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    counts = {rgb: n for n, rgb in im.getcolors(maxcolors=1 << 24)}
    return {name: counts.get(rgb, 0) for name, rgb in wanted.items()}


PAINT = {"door": (0x33, 0x60, 0x9c), "trim": (0x5f, 0x8f, 0xd0), "flag": (0xd2, 0x47, 0x3c), "lit": (0xff, 0xd7, 0x6a), "unlit": (0xd9, 0xcf, 0xa8)}
print(f"prepared: Lanternfield on the evening of day {evening['day'] + 1} (a day of rest, four customs kept), the same town at night, and Plainfield without customs", flush=True)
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
        notes = lambda: " | ".join(pg.locator("#notices .notice").all_inner_texts())
        seen_notes = []
        def wait(expr, secs, what, of=None, every=200):
            t0 = time.time()
            while time.time() - t0 < secs:
                n = notes()
                if n and (not seen_notes or seen_notes[-1] != n): seen_notes.append(n)
                got = (of or W)(expr)
                if got: return got
                pg.wait_for_timeout(every)
            print(f"  (waited {secs} s in vain for: {what})", flush=True)
            return None
        heard = lambda: " || ".join(seen_notes + [notes()])
        def look(x, y, z, ms=2600):
            W(f"(w.cam.follow = false, w.flyTo({x}, {y}), w.zoomTo({z}))"); pg.wait_for_timeout(ms)
        def picture(path, town, z=1.7):
            """The town from above its middle, with nothing in the way: cards closed, the page's own sharpness."""
            pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
            W("w.setCache && w.setCache(false)")
            look(*town["center"], z, 2600)
            pg.screenshot(path=path)
            W("w.setCache && w.setCache(true)")
            return path

        # ---- Plainfield: a town without customs
        fake.lean = {"idle": 900}
        srv = serve(plain)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        post("/api/pace", {"hold": True})
        frame = get("/api/frame")
        check("a town without customs: the page is told of none", "laws" not in frame and "quiet" not in frame, str({k: frame.get(k) for k in ("laws", "quiet")}))
        none = colours(picture(f"{out}/law-01-plain.png", plain), PAINT)
        check("and nothing of them is drawn: no door in the town's colour, no flag, no lantern", none["door"] == 0 and none["flag"] == 0 and none["unlit"] == 0, str(none))
        pg.evaluate("import('/static/js/cards/town.js').then(m => m.openTown())"); pg.wait_for_timeout(1500)
        text = pg.inner_text(".card.right")
        check("its Town card says there are none yet", "None yet. When the bell rings the town gathers, and someone may propose one." in text, text[-300:])
        pg.goto("about:blank"); pg.wait_for_timeout(300)
        stop(srv); srv = None

        # ---- Lanternfield by night: the lanterns burn
        fake.lean = {"sleep": 900}
        srv = serve(night)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        post("/api/pace", {"hold": True})
        frame = get("/api/frame")
        check("at night the page is told of the same customs", frame.get("laws") == {"doors": "blue", "lanterns": 1, "flowers": 1, "flag": "red"}, str(frame.get("laws")))
        picture(f"{out}/law-02-night.png", night)
        lit = W("w.shown.lanterns")
        check("a lantern burns at every door in sight", lit == len(night["doors"]), f"{lit} of {len(night['doors'])}")
        pg.goto("about:blank"); pg.wait_for_timeout(300)
        stop(srv); srv = None

        # ---- Lanternfield on the evening of its day of rest
        fake.lean = {"attend": 900, "replant": 900, "idle": 0.01, "sleep": 0.01}
        srv = serve(evening)
        N = evening["names"]
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        post("/api/pace", {"hold": True})
        frame = get("/api/frame")
        check("the page is told what changes the town's looks, and that today the work is laid down", frame.get("laws") == LOOKS and frame.get("quiet") == "rest", str({k: frame.get(k) for k in ("laws", "quiet")}))
        pg.wait_for_timeout(600)
        check("a notice says that today is the town's day of rest", "Today is the town’s day of rest" in heard(), heard()[-300:])
        seen = colours(picture(f"{out}/law-03-day.png", evening), PAINT)
        check("every door is in the town's colour, lanterns hang beside them, and the flag flies", seen["door"] > 60 and seen["flag"] > 20 and seen["unlit"] > 20, str(seen))
        town = get("/api/town?t=live")
        keys = [c["key"] for c in town["laws"]]
        check("the Town card's data lists the four customs with what each changes", sorted(keys) == ["doors", "flag", "lanterns", "restday"] and all(c["does"] for c in town["laws"])
              and next(c for c in town["laws"] if c["key"] == "restday")["next"] == evening["day"], str(town["laws"])[:400])
        pg.evaluate("import('/static/js/cards/town.js').then(m => m.openTown())"); pg.wait_for_timeout(1500)
        text = pg.inner_text(".card.right")
        check("the Town card shows each custom in its proposer's words, with what it changes",
              all(x in text for x in ("“We paint every door and shutter in the town blue.”", "Every door and shutter in the town is blue.", "“We hang a lantern at every door.”", "A lantern burns at every door at night.",
                                      "“We fly a red flag over our meeting place and our towers.”", "Every fifth day is a day of rest", "Today is that day.", f"Kept since day {evening['day'] - 1}.")), text[-900:])
        pg.locator(".card.right .custom.law").first.scroll_into_view_if_needed(); pg.wait_for_timeout(300)
        pg.screenshot(path=f"{out}/law-04-towncard.png")
        check("with a line that says customs can be put to the vote again", "After five days it can be put to the vote again." in text, text[-300:])
        check("by day no lantern is lit", W("w.shown.lanterns") == 0, str(W("w.shown.lanterns")))
        pg.keyboard.press("Escape")
        # ---- the bell: someone proposes a custom that counts, the town votes
        post("/api/pace", {"hold": False})
        opened = wait("A.cur.meet && A.cur.meet.open", 150, "the assembly to open", of=A)
        check("the bell rings and the town gathers", bool(opened), heard()[-200:])
        counted = wait("A.cur.meet && A.cur.meet.custom ? A.cur.meet.custom : null", 150, "the count", of=A)
        pg.wait_for_timeout(900)
        said = heard()
        check("the count is of a custom that counts", bool(counted) and counted.get("law") == "replant", str(counted))
        does = CAT["replant"]["does"]
        check("the notice says what the town took up, and what it changes", "The town took up a custom" in said and does in said, said[-500:])
        pg.screenshot(path=f"{out}/law-05-count.png")
        wait("!A.cur.meet", 60, "the town to go home", of=A)
        asked = [r["body"]["questions"]["q"] for r in fake.asked("/v1/systemone") if "may propose a custom" in json.dumps(r["body"]["questions"])]
        check("the proposer was asked once which custom, with up to three on offer and one of its own making", len(asked) == 1 and "own" in asked[0]["criteria"] and 2 <= len(asked[0]["criteria"]) <= 4
              and CAT["replant"]["gist"] in asked[0]["criteria"].values(), str(asked)[:500])
        votes = [r["body"]["questions"]["q"]["instructions"] for r in fake.asked("/v1/systemone") if "proposes a custom for the whole town" in json.dumps(r["body"]["questions"])]
        check("and whoever voted read what it would change", len(votes) >= 5 and all(f"It would mean this: {does}" in v for v in votes), str(votes[:1]))
        town = get("/api/town?t=live")
        check("the town keeps five customs now", sorted(c["key"] for c in town["laws"]) == ["doors", "flag", "lanterns", "replant", "restday"], str([c["key"] for c in town["laws"]]))
        pg.evaluate("import('/static/js/cards/story.js').then(m => m.openStory())"); pg.wait_for_timeout(2500)
        story = " ".join(pg.locator(".card").all_inner_texts())
        check("the story tells the assembly with its count and what changed", "The town took the custom up." in story and f"From now on: {does}" in story, story[-900:])
        check("and the custom that was given up earlier that day, as that", "proposed to give a custom up, and the town did" in story and "The custom put to the vote again: “We feast together whenever the moon is full.”" in story, story[:900])
        pg.screenshot(path=f"{out}/law-06-story.png")
        pg.keyboard.press("Escape")
        # ---- on a phone
        phone = b.new_context(viewport={"width": 390, "height": 780}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pp = phone.new_page()
        pp.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        pp.goto(f"http://127.0.0.1:{PORT}/"); pp.wait_for_timeout(2500)
        pp.evaluate("import('/static/js/cards/town.js').then(m => m.openTown())"); pp.wait_for_timeout(1500)
        box = pp.locator(".custom.law").first
        box.scroll_into_view_if_needed(); pp.wait_for_timeout(400)
        wide = pp.evaluate("Math.max(...[...document.querySelectorAll('.custom.law')].map(e => e.getBoundingClientRect().right))")
        check("on a phone the customs fit the card", pp.locator(".custom.law").count() == 5 and wide <= 392, f"{pp.locator('.custom.law').count()} {wide}")
        pp.screenshot(path=f"{out}/law-07-phone.png")
        phone.close()
        check("no errors on the page", not errs, str(errs[:3]))
        b.close()
finally:
    if srv: stop(srv)
    fake.close() if hasattr(fake, "close") else None
print(f"{sum(checks)} of {len(checks)} checks passed")
