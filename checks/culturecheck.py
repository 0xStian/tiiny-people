"""Their own culture (version 7.3), in a real browser against the stand-in Tiiny: four prepared towns of one land.
  - Songford, on the evening of a feast: the toast, then a new verse of the town's song; a notice, the Ours tab of the
    Town card (the song, with its two lines), the story (filter Ours);
  - Stonebrook, with a monument and its founding waiting to be carved: at the assembly the proposer's own words are
    put to the vote and carved; a notice, the Ours tab (the stone), the monument's own card;
  - Paintwick, the morning after spring has ended: one of them paints the town on the picture model, which is
    borrowed for it and given back; the town stands still meanwhile and the page says why; a notice with the painting,
    the painting large, the gallery on the Ours tab, a second painting asked for with the button; the Settings switch;
    a watching device sees no button; the tab on a phone;
  - Yearsend, at the turn of its first year: the chronicler names the year; a notice, the Ours tab, the book;
    and a feast of the town's own, proposed and kept at an assembly on another evening of the same town.
About five minutes. usage: culturecheck.py OUT"""
import json, os, shutil, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny, PAINTER
from town import engine, host, record
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18891
os.makedirs(out, exist_ok=True)
idle = lambda left: {"kind": "idle", "arg": "", "path": [], "left": left, "wait": 0}
RULES = host.RULES
DAY, SD, AT = RULES["day"], RULES["season_days"], RULES["assembly"]["at"]
YEAR = engine.year_days(RULES) * DAY
VERSE = "We raised our roofs against the rain,\nAnd stood together through the pain."
LINE = "Here we stood together, and the stone remembers."


def prepare(name, t, monument=False, want="", **more):
    """A village of ten with shelters, a store, a workshop, a field and a meeting place (and a monument), at tick `t`;
    with `want`, on the evening of the first day from `t` on whose assembly has that custom on offer."""
    data = f"{out}/{name.lower()}"
    shutil.rmtree(data, ignore_errors=True); os.makedirs(data, exist_ok=True)
    rules = host.rules_for({"classic": True, "bots": 10, "season": "spring", "weather": "none", "wolves": "none"})
    rec, state = record.Record.create(os.path.join(data, "town.db"), 7, rules, name)
    state["age"] = 1
    ids = sorted(state["bots"], key=lambda k: int(k[1:]))
    homes = []
    for kind in ("shelter", "store", "field", "workshop", "meeting_place", "shelter", "shelter", "well") + (("monument",) if monument else ()):
        hid = f"h{state['next']}"
        state["next"] += 1
        b = state["buildings"][hid] = {"id": hid, "kind": kind, "pos": list(engine._site_for(state, rules, kind)), "done": True, "progress": 9999.0, "by": ids[len(state["buildings"]) % len(ids)],
                                       "since": 0, "name": "", "touched": 0}
        engine._memo.clear()
        if kind == "store":
            b["goods"] = {"food": 200, "wood": 60, "stone": 40}
        if kind == "shelter":
            homes.append(hid)
        if kind == "field":
            b.update(planted=0, grown=600)
    if want:
        t = next(d * DAY + AT - 8 for d in range(t // DAY, t // DAY + 60) if want in [o["id"] for o in engine.offers(dict(state, tick=d * DAY + AT + 20), rules, ids[0])])
    state["tick"] = t
    state.update(more)
    for b in state["buildings"].values():
        b.update(since=max(0, t - 3 * DAY), touched=max(0, t - DAY))
    for i, b in enumerate(state["bots"][k] for k in ids):
        home = state["buildings"][homes[i % len(homes)]]
        b.update(hunger=8.0, energy=92.0, pack={"food": 4}, home=home["id"], pos=[state["center"][0] - 3 + i, state["center"][1] + 6], born=t - 300 * DAY, task=idle(30 + i), walked=t, looked=t)
        for o in ids:
            if o != b["id"]:
                b["bonds"][o] = {"k": 0.3, "l": 0.2}
    with rec.lock:
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(t),))
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
        for d, text in ((t // DAY - 2, "The rain came down all day, and everyone stayed close to the fire."), (t // DAY - 1, "They mended the roofs, and in the evening they sang.")):
            if d >= 0:
                rec.db.execute("INSERT INTO events (tick, kind, bot, data) VALUES (?, ?, ?, ?)", (t - 30, "chronicle", "", json.dumps({"t": t - 30, "k": "chronicle", "day": d, "text": text})))
        rec.db.commit()
    rec._snapshot(state)
    rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.2); rec.set_setting("quick", False)
    town = {"data": data, "t": t, "center": state["center"], "names": {k: b["name"] for k, b in state["bots"].items()}, "name": name,
            "monument": next((b["id"] for b in state["buildings"].values() if b["kind"] == "monument"), None)}
    rec.close()
    return town


songford = prepare("Songford", 3 * DAY + AT - 8, feast_due="the feast for the new hamlet")
stonebrook = prepare("Stonebrook", 4 * DAY + AT - 8, monument=True, carve={"t": 0, "why": "Stonebrook was founded"})
paintwick = prepare("Paintwick", SD * DAY + RULES["culture"]["paint"]["at"] - 3, monument=True)
yearsend = prepare("Yearsend", YEAR - 4)
feastholm = prepare("Feastholm", 5 * DAY, want="feastday")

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
                           stdout=open(f"{out}/culture-server-{town['name'].lower()}.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    return srv
def stop(srv):
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()


print("prepared: Songford (a feast tonight), Stonebrook (words for its stone), Paintwick (spring has ended), Yearsend (its first year ends), Feastholm (a feast of its own on offer)", flush=True)
srv = None
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" and "409" not in m.text and "404" not in m.text else None)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        notes = lambda: " | ".join(pg.locator("#notices .notice").all_inner_texts())
        seen_notes = []
        def wait(expr, secs, what, every=200):
            t0 = time.time()
            while time.time() - t0 < secs:
                n = notes()
                if n and (not seen_notes or seen_notes[-1] != n): seen_notes.append(n)
                got = A(expr)
                if got: return got
                pg.wait_for_timeout(every)
            print(f"  (waited {secs} s in vain for: {what})", flush=True)
            return None
        heard = lambda: " || ".join(seen_notes + [notes()])
        def told(text, secs):
            """Wait until a notice says this."""
            t0 = time.time()
            while time.time() - t0 < secs and text not in heard():
                n = notes()
                if n and (not seen_notes or seen_notes[-1] != n): seen_notes.append(n)
                pg.wait_for_timeout(250)
            if text not in heard():
                print(f"  (waited {secs} s in vain for a notice: {text})", flush=True)
            return text in heard()
        def ours(page=None):
            page = page or pg
            page.evaluate("import('/static/js/cards/town.js').then(m => m.openTown('ours'))"); page.wait_for_timeout(1800)
            return page.inner_text(".card.right")
        has = lambda text, *parts: all(p.lower() in text.lower() for p in parts)       # (headings are drawn in capitals)
        def start(town, lean):
            global srv
            fake.lean = lean
            seen_notes.clear()
            srv = serve(town)
            pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_selector("#badge h1", timeout=30000); pg.wait_for_timeout(1500)
        def leave():
            global srv
            pg.goto("about:blank"); pg.wait_for_timeout(300)
            stop(srv); srv = None

        # ---- Songford: a feast, and a verse for the town's song
        start(songford, {"attend": 900, "idle": 0.01})
        told("A new verse for the town’s song", 160)
        said = heard()
        check("at the feast a new verse is sung, and a notice tells of it", "A new verse for the town’s song" in said and "We raised our roofs against the rain, / And stood together through the pain." in said, said[-400:])
        asked = [r["body"]["messages"][1]["content"] for r in fake.asked("/v1/chat/completions") if "sings the new verse" in r["body"]["messages"][1]["content"]]
        check("the singer was told what happened since the last feast, from the chronicle", len(asked) == 1 and "They mended the roofs, and in the evening they sang." in asked[0], str(asked)[:300])
        text = ours()
        check("the Ours tab has the town's song, its verse on two lines", has(text, "The town’s song (1 verse)", "sung by") and VERSE in text, text[-600:])
        pg.screenshot(path=f"{out}/culture-01-song.png")
        pg.evaluate("import('/static/js/cards/story.js').then(m => m.openStory())"); pg.wait_for_timeout(2500)
        pg.locator(".card .filters button", has_text="Ours").click(); pg.wait_for_timeout(800)
        story = pg.inner_text(".card")
        check("the story, filtered to what is theirs, has the verse", "sang a new verse of the town’s song" in story and "the feast for the new hamlet" in story, story[-500:])
        pg.keyboard.press("Escape")
        leave()

        # ---- Stonebrook: words for its stone
        start(stonebrook, {"attend": 900, "idle": 0.01})
        counted = wait("A.cur.meet && A.cur.meet.custom ? A.cur.meet.custom : null", 160, "the count")
        pg.wait_for_timeout(1500)
        said = heard()
        check("at the assembly the town votes on words for its stone, in the proposer's own words", bool(counted) and counted.get("law") == "carve", str(counted))
        check("a notice says what is carved", f"Words are carved into the town’s stone" in said and f"“{LINE}”" in said, said[-400:])
        wait("!A.cur.meet", 90, "the town to go home")
        text = ours()
        check("the Ours tab shows the stone with the words", has(text, "The stone", "carved on day") and LINE in text, text[-700:])
        pg.screenshot(path=f"{out}/culture-02-stone.png")
        pg.keyboard.press("Escape")
        pg.evaluate(f"import('/static/js/cards/building.js').then(m => m.openBuilding('{stonebrook['monument']}'))"); pg.wait_for_timeout(1800)
        card = pg.inner_text(".card.left")
        check("the monument's own card says what is carved into it", has(card, "Carved into it") and LINE in card, card[-400:])
        pg.keyboard.press("Escape")
        leave()

        # ---- Paintwick: the morning after spring has ended, one of them paints the town
        fake.delay = {"/v1/image/generate": 4.0}
        start(paintwick, {"idle": 900})
        still = wait("A.S.paused && A.S.kind === 'painting' ? A.S.why : null", 90, "the town to stand still for the painting")
        box = pg.inner_text("#wait") if still else ""
        check("while the town is painted it stands still, and the page says why", bool(still) and "is painting the town on the Tiiny" in still and "The town is being painted" in box, f"{still} | {box}")
        pg.screenshot(path=f"{out}/culture-03-painting.png")
        check("the picture model is borrowed for it", PAINTER in fake.running, str(fake.running))
        done = wait("!A.S.paused || A.S.kind !== 'painting'", 60, "the painting to be done")
        pg.wait_for_timeout(1500)
        said = heard()
        check("a notice says who painted the town, in its own words", "has painted the town: “I paint the houses with thatch roofs" in said, said[-400:])
        check("the picture model is given back", PAINTER not in fake.running, str(fake.running))
        prompts = list(fake.painted)
        check("the picture model was asked once, for a painting in the town's style", len(prompts) == 1 and prompts[0].startswith("A naive folk painting on a wooden board: I paint the houses"), str(prompts)[:300])
        sizes = [(r["body"]["width"], r["body"]["height"]) for r in fake.asked("/v1/image/generate")]
        check("at 576 by 384, the size the Tiiny paints in seconds", sizes == [(576, 384)], str(sizes))
        pg.locator("#notices .notice button", has_text="See the painting").first.click(); pg.wait_for_timeout(1200)
        big = pg.evaluate("(() => { const i = document.querySelector('.painting-view img'); return i ? [i.naturalWidth, i.naturalHeight, document.querySelector('.painting-view').innerText] : null; })()")
        check("the painting opens large, with its painter's words", bool(big) and big[0] == 576 and big[1] == 384 and "Painted by" in big[2] and "Z-Image-Turbo" in big[2], str(big)[:300])
        pg.screenshot(path=f"{out}/culture-04-large.png")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        check("and Escape closes it", pg.locator(".painting-view").count() == 0)
        text = ours()
        check("the Ours tab's gallery has the painting", has(text, "Paintings (1)") and pg.locator(".gallery button.painting img").count() == 1, text[:400])
        ok = pg.evaluate("[...document.querySelectorAll('.gallery img')].every(i => i.complete && i.naturalWidth === 576)")
        check("its picture is loaded", ok)
        pg.screenshot(path=f"{out}/culture-05-gallery.png")
        pg.locator(".card.right button", has_text="Paint the town now").click()
        for _ in range(60):
            if len(get("/api/culture")["pictures"]) == 2: break
            pg.wait_for_timeout(500)
        got = get("/api/culture")
        check("a second painting asked for with the button, by another of them", len(got["pictures"]) == 2 and got["pictures"][0]["bot"] != got["pictures"][1]["bot"], str(got["pictures"])[:300])
        pg.wait_for_timeout(2500)
        check("the gallery shows both", has(pg.inner_text(".card.right"), "Paintings (2)") and pg.locator(".gallery button.painting").count() == 2, pg.inner_text(".card.right")[:300])
        pg.keyboard.press("Escape")
        pg.evaluate("import('/static/js/cards/settings.js').then(m => m.openSettings())"); pg.wait_for_timeout(1200)
        s = pg.inner_text(".card")
        check("Settings has a switch for the paintings at the end of each season", has(s, "Paintings", "Each season", "Z-Image-Turbo"), s[:300])
        pg.locator("#paintings").click(); pg.wait_for_timeout(800)
        check("switched off, the town keeps it", A("A.S.paint") is False and get("/api/culture")["seasons"] is False)
        pg.keyboard.press("Escape")
        # a watching device sees no button
        pg.evaluate("import('/static/js/util.js').then(m => { m.A.app.you = 'guest'; })")
        text = ours()
        check("a watching device sees the paintings but no button to ask for one", "Paint the town now" not in text and "A painting is asked for on the computer that runs the town." in text, text[:500])
        pg.evaluate("import('/static/js/util.js').then(m => { m.A.app.you = 'owner'; })")
        pg.keyboard.press("Escape")
        # on a phone
        phone = b.new_context(viewport={"width": 390, "height": 780}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pp = phone.new_page()
        pp.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        pp.goto(f"http://127.0.0.1:{PORT}/"); pp.wait_for_selector("#badge h1", timeout=30000); pp.wait_for_timeout(1500)
        ours(pp)
        wide = pp.evaluate("Math.max(...[...document.querySelectorAll('.gallery button.painting')].map(e => e.getBoundingClientRect().right))")
        check("on a phone the gallery fits the card", pp.locator(".gallery button.painting").count() == 2 and wide <= 390, str(wide))
        pp.screenshot(path=f"{out}/culture-06-phone.png")
        phone.close()
        fake.delay = {}
        leave()

        # ---- Yearsend: its first year ends
        start(yearsend, {"sleep": 900})
        told("will remember it as", 90)
        said = heard()
        check("when the year ends, a notice gives its name", "The year 1 of Yearsend has ended. The town will remember it as the year of the Long Rain." in said, said[-300:])
        asked = [r["body"]["messages"][1]["content"] for r in fake.asked("/v1/chat/completions") if "Name this year" in r["body"]["messages"][1]["content"]]
        check("the chronicler was asked once, and told what the town remembers of the year", len(asked) == 1 and "- Yearsend was founded (day 1)." in asked[0], str(asked)[:300])
        text = ours()
        check("the Ours tab lists the year with its name, and the year now going on", has(text, "Year 1", "The year of the Long Rain", "still going"), text[-600:])
        pg.screenshot(path=f"{out}/culture-07-years.png")
        pg.goto(f"http://127.0.0.1:{PORT}/book"); pg.wait_for_timeout(1800)
        book = pg.inner_text("body")
        check("the book heads the year with its name", "The first year: the year of the Long Rain" in book, book[:400])
        leave()

        # ---- Feastholm: a feast of its own
        start(feastholm, {"attend": 900, "feastday": 900, "idle": 0.01})
        counted = wait("A.cur.meet && A.cur.meet.custom ? A.cur.meet.custom : null", 160, "the count")
        pg.wait_for_timeout(1500)
        said = heard()
        check("the assembly founds a feast of the town's own, for the day it was founded", bool(counted) and counted.get("law") == "feastday", str(counted))
        check("a notice says which feast, and when it is kept", "keeps a feast of its own from now on" in said and "the feast of the founding, every year on the day Feastholm was founded" in said, said[-400:])
        wait("!A.cur.meet", 90, "the town to go home")
        text = ours()
        check("the Ours tab lists it", has(text, "The feast of the founding", "every year, on the 1st day of spring"), text[-500:])
        pg.screenshot(path=f"{out}/culture-08-feast.png")
        leave()
        check("no errors on the page", not errs, str(errs[:3]))
        b.close()
finally:
    if srv:
        stop(srv)
    fake.close()
print(f"{sum(checks)}/{len(checks)} checks passed", flush=True)
sys.exit(0 if all(checks) else 1)
