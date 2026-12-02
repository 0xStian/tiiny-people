"""Wild animals and visitors, watched in a real browser against a stand-in Tiiny: a town prepared on the morning of a
winter day on which the trader comes, with a pen (two sheep in it), a wild flock out on the meadows and a wall
whose towers stand. Then the day runs: the trader comes, swaps at the store and tells what goes on elsewhere; the
wild sheep are herded home; in the afternoon a stranger comes and waits by the fire, asks the assembly whether to
stay, and is answered; at night wolves come, the town wakes, someone keeps watch at a tower, and they turn back.
Birds and a deer, the cards, the story, the past, a phone, the model sheet. Never touches a real device.
usage: wildcheck.py OUT"""
import json, os, re, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from playwright.sync_api import sync_playwright
import wildprep
out = sys.argv[1]; PORT = 18816
os.makedirs(out, exist_ok=True)
fake = FakeTiiny(running=())
fake.vary = True
fake.yes = 0.93
fake.lean = {"work": 2, "build": 0.5, "home": 0.3, "make": 0.5, "material": 0.5, "wood": 1, "stone": 1, "explore": 0.2, "idle": 0.3, "store": 0.3, "company": 14,
             "herd": 0.001, "shear": 0.001}                    # (the sheep wait until the check looks at them)
cfg = fake.config(out)
data = f"{out}/ww"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
P = wildprep.town(data)
state, t, pen, fire, store, (fx, fy), towers = P["state"], P["t"], P["pen"], P["fire"], P["store"], P["flock"], P["towers"]
cx, cy = state["center"]
print(f"prepared: a pen at {pen['pos']} with two sheep, a wild flock of four at {[fx, fy]}, {len(towers)} towers, the store at {store['pos']}, the fire at {fire['pos']}", flush=True)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "wildwood", "--port", str(PORT), "--pace", "0.3", "--data", data, "--tiiny-config", cfg, "--no-browser"],
                       stdout=open(f"{out}/wild-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="POST")))
checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None, args=["--autoplay-policy=no-user-gesture-required"])
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(1500)
        pg.click("#sound"); pg.wait_for_timeout(200)             # with the small sounds on (a howl, a bleat: they must not break anything)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        emit = lambda name, arg: pg.evaluate("([n, a]) => import('/static/js/util.js').then(m => m.bus.emit(n, a))", [name, arg])
        fly = lambda x, y, z: (pg.evaluate("([x, y, z]) => import('/static/js/world.js').then(w => w.flyTo(x, y, z))", [x, y, z]), pg.wait_for_timeout(1500))
        notes = lambda: " | ".join(pg.locator("#notices .notice").all_inner_texts())
        seen_notes = []
        def wait(expr, secs, what):
            t0 = time.time()
            while time.time() - t0 < secs:
                n = notes()
                if n and (not seen_notes or seen_notes[-1] != n): seen_notes.append(n)
                got = A(expr)
                if got: return got
                pg.wait_for_timeout(250)
            print(f"  (waited {secs} s in vain for: {what})", flush=True)
            return None
        heard = lambda: " || ".join(seen_notes + [notes()])       # every notice seen so far, and what stands there now
        clock = lambda: A("A.cur.clock.hour * 100 + A.cur.clock.minute % 60")
        # -- the pen and the wild flock
        check("the page is given the sheep: two in the pen, four out on the meadows", A("[A.cur.beasts.filter(q => q.pen).length, A.cur.beasts.filter(q => !q.pen).length]") == [2, 4], str(A("A.cur.beasts")))
        fly(fx, fy, 1.9)
        check("the wild flock is drawn where it grazes", sorted(W("Object.values(w.shown.beasts)")) == ["sheep"] * 4, str(W("w.shown.beasts")))
        pg.screenshot(path=f"{out}/wild-01-flock.png")
        fly(pen["pos"][0], pen["pos"][1], 2.2); pg.screenshot(path=f"{out}/wild-02-pen.png")
        emit("pick", {"building": pen["id"]}); pg.wait_for_timeout(1300)
        card = pg.inner_text(".card.left")
        check("a pen's card says what it holds", "its sheep (2 of 6)" in card.lower() and "1 of them has wool to be shorn" in card and "one is a lamb" in card and "4 more still graze out on the meadows: someone can herd them home" in card, card[:500])
        pg.screenshot(path=f"{out}/wild-03-pen-card.png"); pg.keyboard.press("Escape")
        # -- on the page only: birds, and a deer at the forest's edge
        W("(w.ambientForce({birds: 'wedge', deer: []}), 1)")
        fly(cx, cy, 0.9)
        wild = wait("import('/static/js/world.js').then(w => w.shown.wild.birds && w.shown.wild.deer ? w.shown.wild : null)", 20, "birds and a deer")
        if wild:
            fly(wild["deer"][0], wild["deer"][1], 2.0)
        pg.screenshot(path=f"{out}/wild-03b-deer.png")
        check("birds cross the picture, and a deer stands where meadow meets forest", bool(wild) and wild["birds"] == 7 and wild["deer"][2] in ("graze", "alert"), str(wild))
        # -- nine o'clock: the trader
        gid = wait("(A.cur.guests || []).filter(g => g.guest === 'trader').map(g => g.id)[0]", 60, "the trader")
        pg.wait_for_timeout(700)
        name = A(f"A.names['{gid}']") if gid else "?"
        check("the trader comes, and the page says so", bool(gid) and f"{name}, the trader, is on the way to the town, with goods and with news from elsewhere." in heard(), heard()[-300:])
        fake.lean[f"talk:{gid}"] = 60                           # (in this town they are curious about whoever comes from elsewhere)
        emit("pick", {"bot": gid}); pg.wait_for_timeout(1600)
        check("it is drawn as one of them, on its way, with its packs", bool(W(f"w.drawn['{gid}']")) and A(f"A.cur.guests[0].moving && A.cur.bots.length === 10 && !A.cur.bots.some(b => b.id === '{gid}')"), str(A("A.cur.guests")))
        pg.screenshot(path=f"{out}/wild-04-trader.png")
        card = pg.inner_text(".card.left")
        check("its card says who it is", name in card and "a trader who is passing through" in card and "goes from town to town" in card and "has news from elsewhere" in card.lower() and "Fed" not in card, card[:400])
        post("/api/pace", {"pace": 0.25})
        wait("(A.cur.guests || []).some(g => g.here) ? 1 : 0", 120, "the trader to reach the store")
        pg.wait_for_timeout(900)
        m = re.search(r"the trader, took (\d+ \w+) from the store and left (\d+ \w+) for it", heard())
        check("it swaps at the store: something the town has plenty of, for something it lacks", bool(m) and m.group(1) in ("12 wood", "12 food"), heard()[-300:])      # (since the town wants wood for its outposts, the food is what it has to spare)
        fly(store["pos"][0], store["pos"][1], 2.0); pg.screenshot(path=f"{out}/wild-05-at-the-store.png")
        said = wait(f"(A.cur.guests || []).filter(g => g.said).map(g => g.said)[0]", 100, "someone to talk with the trader")
        pg.wait_for_timeout(500); pg.screenshot(path=f"{out}/wild-06-news.png")
        check("someone comes to hear what goes on elsewhere, and the trader answers", bool(said), str(said))
        told = wait("A.cur.bots.map(b => b.id)[0] && 1", 5, "") and None
        cards = get(f"/api/story?from={t}&to={t + 400}")["cards"]
        talk = [c for c in cards if c["kind"] == "talk" and gid in (c["a"], c["b"])]
        check("the story has their talk, and what it was about", bool(talk) and talk[0]["topic"] in ("news from elsewhere", "the trade", "the road") and len(talk[0]["lines"]) >= 2, str(talk[:1]))
        fake.lean.update({"company": 1, f"talk:{gid}": 1, "work": 40, "herd": 300})                     # and now someone goes for the wild sheep
        # -- the wild sheep are herded home
        got = wait("A.cur.beasts.filter(q => q.led).length", 120, "a herder among the wild sheep")
        pg.wait_for_timeout(600)
        herder = A("(A.cur.bots.find(b => b.task === 'herd') || {}).id")
        if herder:
            emit("pick", {"bot": herder}); pg.wait_for_timeout(1500)
        pg.screenshot(path=f"{out}/wild-07-herding.png")
        check("someone herds the wild sheep: they come along at its heels", bool(got) and bool(herder), str(A("A.cur.beasts")))
        pg.keyboard.press("Escape")
        wait("A.cur.beasts.filter(q => q.pen).length >= 4 ? 1 : 0", 150, "the flock to be home")
        pg.wait_for_timeout(700)
        check("they are in the pen, and the page says who brought them", A("A.cur.beasts.filter(q => q.pen).length") == 4 and bool(re.search(r"has herded 2 wild sheep home to the pen", heard())), heard()[-300:])
        fly(pen["pos"][0], pen["pos"][1], 2.2); pg.screenshot(path=f"{out}/wild-08-pen-full.png")
        emit("pick", {"building": pen["id"]}); pg.wait_for_timeout(1300)
        card = pg.inner_text(".card.left")
        check("two places stay free for the lambs, and the card says so", "its sheep (4 of 6)" in card.lower() and "The room that is left is kept for the lambs of spring." in card
              and "2 more still graze out on the meadows." in card and "herd:" + pen["id"] not in str(A("A.cur.bots.map(b => b.intent)")), card[:500])
        pg.keyboard.press("Escape")
        fake.lean.update({"herd": 1, "shear": 200})
        gone = wait("(A.cur.guests || []).length ? 0 : 1", 200, "the trader to go on")
        emit("card", "town"); pg.wait_for_timeout(1500)
        town = pg.inner_text(".card.right")
        check("the trader goes on, and the town's card remembers", bool(gone) and f"{name}, the trader, comes by every few days: last on day 5" in town and "4 sheep in the pen" in town and "On winter nights wolves may come (bold)" in town, town[-900:])
        pg.screenshot(path=f"{out}/wild-09-town-card.png"); pg.keyboard.press("Escape")
        shorn = wait("A.cur.bots.some(b => (b.pack || {}).wool) || A.cur.buildings.some(b => (b.goods || {}).wool) ? 1 : 0", 120, "wool")
        check("the sheep are shorn: there is wool", bool(shorn), str(A("A.cur.bots.map(b => b.pack)")))
        fake.lean.update({"shear": 1, "work": 2, "company": 6})
        # -- two in the afternoon: a stranger
        sid = wait("(A.cur.guests || []).filter(g => g.guest === 'stranger').map(g => g.id)[0]", 260, "the stranger")
        pg.wait_for_timeout(700)
        sname = A(f"A.names['{sid}']") if sid else "?"
        check("a stranger comes, and the page says what for", bool(sid) and bool(re.search(rf"A stranger, {sname}, is on the way to the town: (she|he) wants to ask the assembly whether (she|he) may stay\.", heard())), heard()[-300:])
        wait("(A.cur.guests || []).some(g => g.here) ? 1 : 0", 120, "the stranger to reach the fire")
        emit("pick", {"bot": sid}); pg.wait_for_timeout(1600)
        card = pg.inner_text(".card.left")
        pg.screenshot(path=f"{out}/wild-10-stranger.png")
        check("it waits by the fire, and its card says where it comes from", "a stranger who asks to stay" in card and "waits by the fire" in card and bool(re.search(r"(She|He) is a (practised |skilled |master )?\w+\.", card)), card[:500])
        pg.keyboard.press("Escape")
        fake.lean.update({"attend": 400, "company": 1})
        # -- five o'clock: the bell, the stranger's question, the town's answer
        wait("A.cur.meet ? 1 : 0", 300, "the bell")
        fly(fire["pos"][0], fire["pos"][1], 1.7)
        # (its words come a moment after the assembly opens and stand for a few seconds: looked for from the bell on, not after other things)
        plea = wait(f"(A.cur.guests || []).filter(g => g.said && g.said_to === 'all').map(g => g.said)[0]", 300, "the stranger's own words")
        pg.wait_for_timeout(300); pg.screenshot(path=f"{out}/wild-11-plea.png")
        check("the assembly opens with the stranger's question", bool(A("A.cur.meet && A.cur.meet.open")) and f"{sname}, the stranger, asks whether" in heard(), heard()[-300:])
        check("the stranger asks aloud, in its own words", bool(plea) and "Let me stay" in plea, str(plea))
        count = wait("import('/static/js/world.js').then(w => w.shown.count)", 60, "the count")
        pg.wait_for_timeout(500); pg.screenshot(path=f"{out}/wild-12-count.png")
        check("everyone who stands there answers, and the count is shown", bool(count) and count["text"] == f"{sname} may stay and live with us." and count["kept"] and count["yes"] > count["no"], str(count))
        ribbon = W("w.shown.count && 1")
        wait(f"A.cur.bots.some(b => b.id === '{sid}') ? 1 : 0", 20, "the newcomer among them")
        pg.wait_for_timeout(700)
        check("the town takes the stranger in, and the page says so", A("A.cur.bots.length") == 11 and bool(re.search(rf"{sname} may stay: \d+ for it, \d+ against\. (She|He) lives in Wildwood from now on\.", heard())), heard()[-300:])
        wait("A.cur.meet ? 0 : 1", 60, "them to go home")
        emit("pick", {"bot": sid}); pg.wait_for_timeout(1600)
        card = pg.inner_text(".card.left")
        pg.screenshot(path=f"{out}/wild-13-newcomer.png")
        check("the newcomer's card: one of them now, with where it came from", "came as a stranger on day 5" in card and "Fed" in card and "a stranger who asks to stay" not in card, card[:500])
        pg.keyboard.press("Escape")
        emit("card", "story"); pg.wait_for_timeout(1800)
        pg.locator(".filters button", has_text="Customs").click(); pg.wait_for_timeout(1500)
        story = pg.inner_text(".card.right")
        pg.screenshot(path=f"{out}/wild-14-story.png")
        check("the story tells the assembly with the question and the answer", f"{sname}, a stranger, asked the town whether" in story and "The town took" in story and f"{sname} lives here now." in story and "Let me stay" in story, story[:900])
        pg.locator(".filters button", has_text="The land & guests").click(); pg.wait_for_timeout(1500)
        story = pg.inner_text(".card.right")
        check("and what came from elsewhere that day", f"{name}, the trader, came to the town" in story and "from the store and left" in story and "wild sheep home to the pen" in story, story[:900])
        pg.keyboard.press("Escape")
        # -- ten at night: wolves
        # (the howling wakes them once, and whoever is woken chooses at once: so the stand-in leans to the watch before they come, and the
        # world goes slowly while the check looks at the wolves)
        fake.lean.update({"attend": 1, "sleep": 30, "work": 2, "company": 1, "watch": 900})
        came = wait("A.cur.wolves ? A.cur.beasts.filter(q => q.kind === 'wolf') : null", 420, "the wolves")
        post("/api/pace", {"pace": 4})
        pg.wait_for_timeout(900)
        check("at dusk wolves come out of the dark, and the page says so", bool(came) and bool(re.search(r"Wolves! [34] of them have come out of the dark\.", heard())), heard()[-300:])
        woke = A("A.cur.bots.filter(b => b.task !== 'rest').length")
        if came:
            fly(came[0]["x"], came[0]["y"], 2.0)
        pg.wait_for_timeout(1500)
        check("they are drawn where they are", "wolf" in W("Object.values(w.shown.beasts)"), str(W("w.shown.beasts")))
        pg.screenshot(path=f"{out}/wild-15-wolves.png")
        emit("card", "town"); pg.wait_for_timeout(1500)
        check("the town's card knows they are about", "Wolves are about tonight." in pg.inner_text(".card.right") and "Came as strangers, and were taken in" in pg.inner_text(".card.right"), pg.inner_text(".card.right")[-600:])
        pg.keyboard.press("Escape")
        post("/api/pace", {"pace": 0.3})                               # the howling has woken them: someone goes to the tower
        watcher = wait("(A.cur.bots.find(b => b.task === 'watch') || {}).id", 60, "someone to go and keep watch")
        if watcher:
            emit("pick", {"bot": watcher}); pg.wait_for_timeout(1200)
        fake.lean.update({"watch": 1, "sleep": 60})
        turned = wait("A.cur.beasts.filter(q => q.kind === 'wolf').every(q => q.full) ? 1 : 0", 90, "the wolves to turn back")
        pg.wait_for_timeout(900); pg.screenshot(path=f"{out}/wild-16-watch.png")
        check("someone keeps watch at a tower, and the wolves turn back", bool(watcher) and bool(turned) and "keeps watch at the tower: the wolves turn back." in heard(), heard()[-300:])
        pg.keyboard.press("Escape")
        wait("A.cur.wolves ? 0 : 1", 240, "the wolves to be gone")
        pg.wait_for_timeout(700)
        check("then they are gone, and nobody was bitten", "The wolves are gone." in heard() and "has bitten" not in heard(), heard()[-300:])
        # -- the past: the trader at the store, as it was
        emit("seek", t + 110); pg.wait_for_timeout(2600)
        past = A("(A.cur.guests || []).map(g => [g.guest, g.name])")
        fly(store["pos"][0], store["pos"][1], 1.6); pg.screenshot(path=f"{out}/wild-18-past.png")
        check("the past shows who was there", past == [["trader", name]] and not A("A.live"), str(past))
        emit("live", None); pg.wait_for_timeout(1500)
        ctx2 = b.new_context(viewport={"width": 390, "height": 780}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ph = ctx2.new_page()
        ph.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(2200)
        ph.evaluate("([x, y]) => import('/static/js/world.js').then(w => w.flyTo(x, y, 1.1))", pen["pos"]); ph.wait_for_timeout(1500)
        ph.screenshot(path=f"{out}/wild-19-phone.png")
        check("on a phone nothing sticks out sideways", ph.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
        sh = b.new_context(viewport={"width": 1500, "height": 1000}, device_scale_factor=1).new_page()
        sh.on("pageerror", lambda e: errs.append("sheet pageerror: " + str(e)))
        sh.goto(f"http://127.0.0.1:{PORT}/static/sheet.html?z=2"); sh.wait_for_timeout(1200)
        sh.screenshot(path=f"{out}/wild-20-sheet.png", full_page=True, clip={"x": 0, "y": 40 + 140 * 22 - 6, "width": 1490, "height": 140 * 4 + 12})
        check("the model sheet draws the pen, the animals, the guests and the ways", not [e for e in errs if "sheet" in e])
        b.close()
    check("no page errors", not errs, "; ".join(errs[:4]))
    asked = [r["body"] for r in fake.asked("/v1/chat/completions")]
    check("only the name “Tiiny People” was sent to the device", all(c.get("app_id") == "Tiiny People" for c in asked) and len(asked) > 10, str(len(asked)))
finally:
    srv.terminate()
    try: srv.wait(20)
    except Exception: srv.kill()
    fake.close()
print(f"\n{sum(checks)} of {len(checks)} checks passed")
log = open(f"{out}/wild-server.log").read()
if "Traceback" in log:
    print("the server's log has a traceback:\n" + log[-1500:])
print("exit", 0 if all(checks) else 1)
