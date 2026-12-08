"""The new page, checked in a real browser against a stand-in Tiiny: the HUD, every card, the past, the waiting
card, notices, a phone, the dark look. Never touches a real device.   usage: check_page.py OUT [keep]"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny, NAMED, CUSTOMS
from playwright.sync_api import sync_playwright
out = sys.argv[1]; keep = len(sys.argv) > 2; PORT = 18798
fake = FakeTiiny(running=())
fake.vary = True                   # a talk is something new each time, as with a real model (a town refuses what was said before)
fake.lean = {"company": 2, "wood": 4, "stone": 3, "build": 6, "work": 9, "explore": 0.3, "idle": 0.3, "sleep": 0.5}
cfg = fake.config(out)
if not keep: shutil.rmtree(f"{out}/cw", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "check", "--seed", "21", "--port", str(PORT), "--pace", "0.04", "--data", f"{out}/cw", "--tiiny-config", cfg],
                       stdout=open(f"{out}/check-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))
checks, errs, missing = [], [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    t0 = time.time()
    while time.time() - t0 < 400:
        w = get("/api/world")
        if w["last"] >= 1500: break
        time.sleep(1)
    post("/api/pace", {"pace": 0.3})
    ev = get("/api/events?from=0&kinds=say,custom,named,note,plan,built,site,chronicle,bio&limit=6000")["events"]
    kinds = {}
    for e in ev: kinds[e["k"]] = kinds.get(e["k"], 0) + 1
    check("the town reached its second day with words, sites, a custom and a chronicle", w["last"] >= 1500 and all(kinds.get(k) for k in ("say", "plan", "site", "built", "custom", "chronicle", "bio")), str(kinds))
    met = get("/api/events?from=0&kinds=bell,assembly,dispersed&limit=200")["events"]
    loud = [e for e in ev if e["k"] == "say" and e.get("to") == "all" and e.get("topic") != "the founding"]      # (a world of 8.0: what one of the founders said when they had chosen where to settle comes first)
    custom = next((e for e in ev if e["k"] == "custom"), {})
    check("on its first evening the bell rang, the town gathered, someone proposed aloud and those who came voted",
          [e["k"] for e in met][:3] == ["bell", "assembly", "dispersed"] and loud and loud[0]["text"] == custom.get("text") and custom.get("pos") == met[0]["pos"]
          and custom["yes"] + custom["no"] <= len(met[1]["there"]) and met[1]["t"] < loud[0]["t"] < custom["t"] < met[2]["t"], f"{[e['k'] for e in met]} {loud[:2]} {custom}")
    site = next(e for e in ev if e["k"] == "site")
    before = get(f"/api/frame?t={site['t'] - 2}")
    founder = next(b for b in before["bots"] if b["id"] == site["bot"])
    check("a site isn't there until its founder stands on the spot, marking it out",
          not [b for b in before["buildings"] if b["id"] == site["building"]] and (founder["task"], founder["moving"], [founder["x"], founder["y"]]) == ("found", False, site["pos"]), str(founder))
    says = [e for e in ev if e["k"] == "say" and e["to"]]
    pair = next((a, b) for a, b in zip(says, says[1:]) if b["bot"] == a["to"] and b["to"] == a["bot"] and b["t"] - a["t"] < 20)
    check("an answer comes after the line it answers has been heard", pair[1]["t"] - pair[0]["t"] >= pair[0]["hold"], f"{pair[0]['t']} {pair[1]['t']} hold {pair[0]['hold']}")
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None, args=["--autoplay-policy=no-user-gesture-required"])
        def page(vp, scheme="light", route=None):
            ctx = b.new_context(viewport=vp, device_scale_factor=1, color_scheme=scheme)
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
            pg.on("response", lambda r: missing.append(f"{r.status} {r.url.split(str(PORT))[-1]}") if r.status >= 400 else None)      # (which request it was that failed)
            if route: route(pg)
            pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2000)
            return pg
        pg = page({"width": 1440, "height": 900})
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        emit = lambda name, arg: pg.evaluate("([n, a]) => import('/static/js/util.js').then(m => m.bus.emit(n, a))", [name, arg])
        txt = lambda sel: pg.inner_text(sel)
        check("the page starts: no veil, the town's name in the badge and the title", "gone" in pg.get_attribute("#boot", "class") and "check" in txt("#badge") and "Day" in txt("#badge") and pg.title() == "check · Tiiny People", txt("#badge"))
        check("a face for each inhabitant, six buttons in the dock, the ribbon", pg.locator("#roster .face").count() == 10 and pg.locator("#dock .btn[data-card]").count() == 6 and pg.locator("#track canvas").count() == 1)
        pg.click("#sound"); pg.wait_for_timeout(300); on = pg.get_attribute("#sound", "aria-pressed"); pg.click("#sound"); pg.wait_for_timeout(200)
        check("the speaker button switches the small sounds on and off; the page starts silent", on == "true" and pg.get_attribute("#sound", "aria-pressed") == "false", str(on))
        # an inhabitant's card
        pg.click("#roster .face:nth-child(2)"); pg.wait_for_timeout(1400)
        who = A("A.selected"); name = A("A.names[A.selected]")
        card = txt(".card.left")
        check("a click on a face follows that inhabitant and opens its card", who and name in card and "the " in card and pg.locator(".card.left .gauge").count() == 4 and pg.locator(".card.left .tab").count() == 7
              and pg.evaluate("import('/static/js/world.js').then(w => w.cam.follow)"), card[:160])
        check("its face in the roster is marked", pg.locator("#roster .face.picked").count() == 1)
        check("the card has its portrait, a one-sentence introduction and what it has in mind", pg.locator(".card.left .face.big canvas").count() == 1 and f"{name} is a careful little creature who hums while " in card and "HAS IN MIND" in card.upper(), card[:300])
        tabs = {}
        for i, tab in enumerate(("about", "ask", "diary", "talks", "friends", "mind", "life")):
            pg.click(f".card.left .tab:nth-child({i + 1})"); pg.wait_for_timeout(700); tabs[tab] = pg.inner_text(".card.left .pane")
            if tab == "about": traits = pg.locator(".card.left .trait").count()
        check("About: its nature as six pairs, its ways, family and home", traits == 6 and "NATURE" in tabs["about"].upper() and "Loves" in tabs["about"] and "FAMILY" in tabs["about"].upper(), tabs["about"][:200])
        pg.locator(".card.left .tab", has_text="Mind").click(); pg.wait_for_timeout(700)
        pg.locator(".card.left details.more summary", has_text="What the model was told").first.click(); pg.wait_for_timeout(900)
        check("Mind: what the decision model was told before it gave its odds", name in txt(".card.left .words") and "do next?" in txt(".card.left .words"), txt(".card.left .words")[:200])
        check("Diary: its plan in its own words, with the model that wrote it", "Today I fetch stone" in tabs["diary"] and "A good neighbour" not in tabs["diary"] and "written by Qwen3-8B" in tabs["diary"] and "Day 1" in tabs["diary"], tabs["diary"][:200])
        check("Mind: the odds of its last choice, and the decision model's name", "KnowLine-4B-Gen5.5" in tabs["mind"] and "chose to" in tabs["mind"], tabs["mind"][:200])
        check("Life: nine counts of what it has done", tabs["life"].upper().count("\n") > 9 and "wood cut" in tabs["life"] and (" STORY" in tabs["life"].upper()), tabs["life"][:200])
        talker = says[0]["bot"]
        emit("pick", {"bot": talker}); pg.wait_for_timeout(1200)
        pg.locator(".card.left .tab", has_text="Talks").click(); pg.wait_for_timeout(900)
        check("Talks: what was said, as an exchange", pg.locator(".card.left .said").count() >= 1 and says[0]["text"] in pg.inner_text(".card.left"), pg.inner_text(".card.left")[-300:])
        pg.locator(".card.left .tab", has_text="Friends").click(); pg.wait_for_timeout(700)
        if pg.locator(".card.left .friend").count():
            pg.locator(".card.left .friend").first.click(); pg.wait_for_timeout(1200)
            check("Friends: a click on a friend opens that one, and follows it", A("A.selected") not in (None, talker) and pg.locator("#roster .face.picked").count() == 1, str(A("A.selected")))
        pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
        check("Escape closes the card and lets go of the inhabitant", pg.locator(".card.left").count() == 0 and A("A.selected") is None)
        # a building
        emit("pick", {"building": site["building"]}); pg.wait_for_timeout(1300)
        bc = txt(".card.left")
        check("a building's card says who laid it out, when, in its own words, and who brought what", "LAID OUT BY" in bc.upper() and "Here our store will stand" in bc and "WHO BROUGHT WHAT" in bc.upper() and A(f"A.names['{site['bot']}']") in bc, bc[:300])
        pg.keyboard.press("Escape")
        # the story (once the first day's chronicle is written: that is just after its midnight)
        t0 = time.time()
        while time.time() - t0 < 60 and not get("/api/events?from=1440&kinds=chronicle&limit=3")["events"]: time.sleep(0.4)
        pg.click("#dock [data-card=story]"); pg.wait_for_timeout(1600)
        st = txt(".card.right")
        check("the story: days, the chronicle, talks, a vote", "Day 1" in st and "Day 2" in st and "FROM THE CHRONICLE" in st.upper() and "It was a busy day in the town." in st and "talked" in st and " for" in st and "against" in st, st[:300])
        check("a talk in the story keeps its order: who came over speaks first", pg.locator(".card.right .item .talk").count() > 0)
        pg.click(".card.right .filters .btn:nth-child(2)"); pg.wait_for_timeout(900)
        only = pg.evaluate("[...document.querySelectorAll('.card.right .item .token')].every(t => t.classList.contains('k-talk') || t.classList.contains('k-said'))")
        check("the Talk filter shows talks only", only and pg.locator(".card.right .item").count() > 0)
        pg.click(".card.right .filters .btn:nth-child(1)"); pg.wait_for_timeout(700)
        pg.locator(".card.right .item .link", has_text="go to this moment").last.click(); pg.wait_for_timeout(1600)
        check("“go to this moment” shows the past, and says so", A("A.live") is False and "THE PAST" in txt("#badge").upper() and "Back to now" in txt("#live") and pg.is_hidden("#speed") and pg.is_visible("#replay"), txt("#badge"))
        check("and plays it from there as it happened", "Stop" in txt("#play") and pg.eval_on_selector("#step", "e => e.value") == "1", txt("#play"))
        pg.select_option("#step", "10m"); pg.wait_for_timeout(1200); t1 = A("A.cur.t"); pg.wait_for_timeout(1200); t2 = A("A.cur.t")
        check("a faster speed covers ground", t2 - t1 >= 6, f"{t1} {t2}")
        pg.click("#play"); pg.wait_for_timeout(500); t1 = A("A.cur.t"); pg.wait_for_timeout(700); t2 = A("A.cur.t")
        check("Stop stops it, Play plays on", t1 == t2 and "Play" in txt("#play"), f"{t1} {t2}")
        pg.click("#play"); pg.wait_for_timeout(1200)
        check("Play plays the past from there", A("A.cur.t") > t2 or A("A.live") is True, f"{t2} {A('A.cur.t')}")
        pg.click("#live"); pg.wait_for_timeout(1400)
        check("Back to now", A("A.live") is True and "Live" in txt("#live") and pg.is_visible("#speed"))
        # thoughts over heads: what was in mind at a moment shows in a bubble over whoever had it
        shown = lambda p=None: (p or pg).evaluate("import('/static/js/world.js').then(m => JSON.parse(JSON.stringify(m.shown)))")
        plans = [e for e in get("/api/events?from=0&kinds=plan&limit=400")["events"] if e["t"] < 420]       # the first morning: all ten make their plan within a few minutes, standing together
        at = max(e["t"] for e in plans) + 2
        one = [e for e in plans if e["t"] >= at - 7][0]
        emit("seek", at); pg.wait_for_timeout(1500)
        emit("pick", {"bot": one["bot"]}); pg.wait_for_timeout(1500)
        s = shown(); mine = s["thoughts"].get(one["bot"]) or {}
        check("the past shows what was in mind then: a plan as a thought bubble over whoever made it", (mine.get("kind"), mine.get("text"), mine.get("full")) == ("plan", one["text"], True), f"{one} {str(s)[:300]}")
        check("three thought bubbles at the most, the followed one's among them; the others keep a small sign",
              len(s["thoughts"]) >= 4 and sum(v["full"] for v in s["thoughts"].values()) == 3, str({k: v["full"] for k, v in s["thoughts"].items()}))
        pg.screenshot(path=f"{out}/check-thoughts.png")
        A("(A.thoughts = 'mine')"); pg.wait_for_timeout(300); s = shown()
        check("“only who I follow” shows that one's thought and no other", [k for k, v in s["thoughts"].items() if v["full"]] == [one["bot"]], str(s)[:200])
        A("(A.thoughts = 'off')"); pg.wait_for_timeout(300); s = shown()
        check("“off” shows no thought at all", (s["thoughts"], s["ribbons"]) == ({}, []), str(s)[:200])
        A("(A.thoughts = 'all')")
        came = [e for e in get("/api/events?from=0&kinds=bond&limit=400")["events"] if e.get("why")][-1]
        emit("seek", came["t"] + 2); pg.wait_for_timeout(1200)
        emit("pick", {"bot": came["bot"]}); pg.wait_for_timeout(1500)
        check("what came of a talk shows between the two for a while", came["why"] in shown()["ribbons"], f"{came} {shown()}")
        pg.screenshot(path=f"{out}/check-ribbon.png")
        pg.click("#live"); pg.wait_for_timeout(1400)
        # the one that is followed: the Tiiny writes what goes through its mind (asked of the chat model, shown as a thought, kept on its card)
        post("/api/pace", {"pace": 0.04}); t0 = time.time()                    # (by day: at night it sleeps, and thinks nothing)
        while time.time() - t0 < 120 and not 7 <= get("/api/frame")["clock"]["hour"] < 15: time.sleep(0.5)
        post("/api/pace", {"pace": 0.3})
        awake = next(b["id"] for b in get("/api/frame")["bots"] if b["task"] != "rest")
        used = get("/api/tiiny")["status"]["tiiny"]
        post("/api/settings", {"budget": 120000})                               # (this town has lived two days in two minutes: its hour's budget is long spent, and passing thoughts are the first thing to go)
        emit("pick", {"bot": awake}); pg.wait_for_timeout(1200)
        t0 = time.time(); passing = None
        while time.time() - t0 < 110 and not passing:
            pg.wait_for_timeout(500)
            passing = next((v for k, v in shown()["thoughts"].items() if v["kind"] == "passing" and k == awake), None)      # (its own: not one still hanging over whoever was followed before)
        asked = [r["body"] for r in fake.asked("/v1/chat/completions") if "What goes through" in r["body"]["messages"][1]["content"]]
        who = A("A.selected")
        check("whoever is followed has passing thoughts, written by the Tiiny and shown over its head", bool(passing) and passing["full"] and any(a["messages"][1]["content"].split(",")[0].split(" (")[0] == A("A.names[A.selected]") and a.get("stop") == ["."] for a in asked), f"{passing} {len(asked)} | written this hour {used.get('hour')} of {used.get('budget')} | followed {awake} {A('A.selected')} live {A('A.live')} | notes {[(e['t'], e['bot'], e['text']) for e in get('/api/events?kinds=note&limit=400')['events'] if e.get('kind') == 'passing']} | now {get('/api/frame')['t']} {[(b['id'], b['task'], b.get('mind')) for b in get('/api/frame')['bots'] if b['id'] == awake]} | {shown()} | asked {[a['messages'][1]['content'][-260:-150] for a in asked]}")
        pg.screenshot(path=f"{out}/check-passing.png")
        pg.locator(".card.left .tab", has_text="Diary").click(); pg.wait_for_timeout(900)
        check("the diary keeps them under “In passing”", "IN PASSING" in txt(".card.left").upper() and passing["text"] in txt(".card.left"), txt(".card.left")[-300:])
        emit("pick", {}); pg.wait_for_timeout(600)
        post("/api/settings", {"budget": 30000})
        n = len(asked); pg.wait_for_timeout(9000)
        later = [r for r in fake.asked("/v1/chat/completions") if "What goes through" in r["body"]["messages"][1]["content"]]
        check("nobody followed: no more passing thoughts are asked for", len(later) <= n + 1 and get("/api/tiiny")["status"]["thoughts"]["doing"] is None or len(later) <= n + 1, f"{n} {len(later)}")
        # the other panels
        pg.click("#dock [data-card=town]"); t0 = time.time(); tw = ""
        while time.time() - t0 < 12 and "WHAT STANDS" not in tw.upper(): pg.wait_for_timeout(300); tw = txt(".card.right")      # as soon as it has filled in
        check("Town: who lives where, what stands, the customs", "WHO LIVES WHERE" in tw.upper() and "WHAT STANDS" in tw.upper() and any(c in tw for c in CUSTOMS), tw[:200])
        pg.click("#dock [data-card=people]"); pg.wait_for_timeout(900); pe = txt(".card.right")
        check("People: everyone with how they are and what they do", pg.locator(".card.right .person").count() == 10 and "null" not in pe and "undefined" not in pe, pe[-120:])
        drawn = pg.evaluate("[...document.querySelectorAll('.card.right .signs canvas')].map(c => { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) n += d[i] > 0; return n; })")
        check("People: what the signs over their heads mean, each drawn", len(drawn) == 13 and "Has a fever" in pe and all(n > 20 for n in drawn) and "Humming a tune, or whistling" in pe and "Has met someone" in pe and "Has something in mind" in pe and "Voted for it" in pe and "Voted against it" in pe and "Asking whoever watches for something" in pe, f"{drawn} {pe[-260:]}")
        pg.evaluate("document.querySelector('.card.right .signs').scrollIntoView({block: 'end'})"); pg.wait_for_timeout(200); pg.screenshot(path=f"{out}/check-signs.png")
        pg.click("#dock [data-card=tiiny]"); pg.wait_for_timeout(900); ti = txt(".card.right")
        check("Tiiny: the three models and what they did", "KnowLine-4B-Gen5.5" in ti and "Qwen3-8B" in ti and "Qwen3-Embedding-0.6B" in ti and "choices" in ti, ti[:200])
        check("Tiiny: the NPU as a bar with a key, what each model was asked for, the last day, the device's own count",
              pg.locator(".card.right .npu span").count() == 3 and "46" not in "" and "free" in ti and "talks" in ti and "talks weighed" in ti and "plans" in ti and "memories stored" in ti
              and pg.locator(".card.right .hours svg").count() == 2 and "chat requests today" in ti and "Stand-in Tiiny" in ti, ti[:400])
        pg.locator(".card.right .asked").first.click(); pg.wait_for_timeout(900)
        check("Tiiny: a request opens to what the model was told and what it answered", pg.locator(".card.right .words").count() == 1 and "WAS TOLD" in txt(".card.right .words").upper(), txt(".card.right .words")[:160] if pg.locator(".card.right .words").count() else "")
        pg.click(".card.right .seg .btn:has-text('Calm')"); pg.wait_for_timeout(1500)
        check("Tiiny: the hour's budget can be set, and is kept with the world", get("/api/tiiny")["status"]["tiiny"]["budget"] == 15000 and "15,000" in txt(".card.right"))
        pg.click(".card.right .seg .btn:has-text('Normal')"); pg.wait_for_timeout(1200)
        # voices: a switch in Settings, the Tiiny's voice model beside the three, a speaker beside the lines of the past
        pg.click("#dock [data-card=settings]"); pg.wait_for_timeout(800)
        vs = pg.locator(".card.right .house", has_text="Speak aloud")
        check("Settings: a switch for voices, off at first, with what it means", vs.count() == 1 and "Off" in vs.inner_text() and "voice model speaks" in txt(".card.right"), txt(".card.right")[:300])
        pg.click("#dock [data-card=story]"); pg.wait_for_timeout(1200)
        check("without voices no line has a speaker beside it", pg.locator(".card.right .said").count() > 0 and pg.locator(".card.right .hear").count() == 0)
        pg.click("#dock [data-card=settings]"); pg.wait_for_timeout(800)
        pg.locator(".card.right .house", has_text="Speak aloud").locator(".btn").click(); pg.wait_for_timeout(800)
        t0 = time.time()
        while time.time() - t0 < 40 and not get("/api/world")["tiiny"].get("voice_ready"): pg.wait_for_timeout(300)
        pg.wait_for_timeout(1500)
        check("switched on, the town loads the voice model beside its three, and the card says to switch the speaker on",
              NAMED in fake.running and len(fake.running) == 4 and get("/api/world")["voices"] is True and "Switch on the speaker" in txt(".card.right"), f"{fake.running} | {txt('.card.right')[:400]}")
        pg.click("#sound"); pg.wait_for_timeout(1500)
        check("with the speaker on it says how they sound", "a voice of their own" in txt(".card.right") and "women’s voices for a she" in txt(".card.right"), txt(".card.right")[:400])
        pg.evaluate("performance.setResourceTimingBufferSize(4000); performance.clearResourceTimings()")      # (a page remembers 250 requests, and this one has made more by now)
        t0 = time.time(); heard = 0
        while time.time() - t0 < 150 and not heard:
            heard = pg.evaluate("performance.getEntriesByType('resource').filter(e => e.name.includes('/api/voice?key=')).length"); pg.wait_for_timeout(400)
        voiced = [e for e in get("/api/events?kinds=say&limit=80")["events"] if e.get("voice")]
        check("a line that is said comes with its voice, and the page plays it", heard > 0 and voiced and voiced[-1]["hold"] >= 3, f"{heard} {voiced[-1:]}")
        pg.click("#dock [data-card=story]"); pg.wait_for_timeout(1500)
        n, lines = pg.evaluate("[document.querySelectorAll('.card.right .said .hear').length, document.querySelectorAll('.card.right .said').length]")      # at one moment: the story grows
        made = len(fake.asked("/v1/audio/speech"))
        old_line = pg.locator(".card.right .said .hear").last
        old_line.click(); pg.wait_for_timeout(2500)
        got = pg.evaluate("performance.getEntriesByType('resource').filter(e => e.name.includes('/api/voice?bot=')).length")
        check("every line in the story has a speaker beside it; pressing one has the Tiiny speak that line of the past",
              n == lines and n > 0 and got == 1 and len(fake.asked("/v1/audio/speech")) > made and "failed" not in (old_line.get_attribute("class") or ""),
              f"{n} {lines} {got} {made} {len(fake.asked('/v1/audio/speech'))} {old_line.get_attribute('class')}")
        pg.screenshot(path=f"{out}/check-voices.png")
        pg.click("#roster .face:nth-child(3)"); pg.wait_for_timeout(1300)
        pg.click(".card.left .tab:nth-child(1)"); pg.wait_for_timeout(700)
        pg.locator(".card.left .voicing .btn:has-text('voice')").first.click(); pg.wait_for_timeout(2000)
        pg.screenshot(path=f"{out}/check-voicing.png")
        sample = lambda: [r["body"] for r in fake.asked("/v1/audio/speech") if r["body"]["input"].startswith("Good morning. This is how I sound")]      # (the town goes on talking meanwhile)
        first = sample()[-1]
        pg.locator(".card.left .voicing button:has-text('Another voice')").click(); pg.wait_for_timeout(2500)
        second = sample()[-1]
        check("an inhabitant's card lets one hear its voice, and gives it another when asked",
              first["input"].startswith("Good morning. This is how I sound") and first.get("voice") in ("F1", "F2", "F3", "F4", "F5", "M1", "M2", "M3", "M4", "M5")
              and len(sample()) >= 2 and second.get("voice") != first.get("voice"), f"{first} {second}")
        emit("pick", {}); pg.wait_for_timeout(400)
        pg.click("#sound"); pg.wait_for_timeout(300)
        pg.click("#dock [data-card=settings]"); pg.wait_for_timeout(800)
        pg.locator(".card.right .house", has_text="Speak aloud").locator(".btn").click(); pg.wait_for_timeout(1500)
        check("switched off, the voice model is given back", NAMED not in fake.running and len(fake.running) == 3 and get("/api/world")["voices"] is False, str(fake.running))
        pg.click("#dock [data-card=tiiny]"); pg.wait_for_timeout(900)
        pg.click("text=Let go of the Tiiny"); pg.wait_for_timeout(1500)
        check("letting go: the models are given back and a card says why the town stands still", fake.running == [] and "let go of the Tiiny" in txt("#wait") and pg.is_visible("#wait"), txt("#wait"))
        pg.click("#wait button"); pg.wait_for_timeout(1200)
        loading = pg.inner_text("#wait")
        t0 = time.time()
        while time.time() - t0 < 30 and not (len(fake.running) == 3 and pg.is_hidden("#wait")): pg.wait_for_timeout(300)
        check("Resume takes the Tiiny up at once: the card says which model is loading", "Loading" in loading, loading)
        check("Resume: the town loads its models again and goes on", len(fake.running) == 3 and pg.is_hidden("#wait"), str(fake.running) + " | " + pg.inner_text("#wait") + " | " + json.dumps({k: v for k, v in get("/api/world").items() if k in ("paused", "why", "why_kind", "hold")}))
        fake.locked = True
        try: pg.wait_for_selector("#wait:not([hidden])", timeout=60000)       # it notices when it next needs the Tiiny
        except Exception: pass
        pg.wait_for_timeout(500)
        check("a locked Tiiny is said in plain words", "The Tiiny is locked" in txt("#wait"), txt("#wait"))
        fake.locked = False; pg.wait_for_timeout(3500)
        pg.click(".ribbon [data-pace=hold]"); pg.wait_for_timeout(1200)
        tick = get("/api/world")["last"]; pg.wait_for_timeout(900)
        check("the pause button holds the world", "Paused" in txt("#wait") and get("/api/world")["last"] == tick, txt("#wait"))
        pg.click("#wait button"); pg.wait_for_timeout(1500)
        check("and Go on lets it run", pg.is_hidden("#wait") and get("/api/world")["last"] > tick)
        pg.keyboard.press("Escape")
        t0 = time.time(); seen = ""
        while time.time() - t0 < 150 and not seen:
            if pg.locator(".notice").count(): seen = txt(".notice")
            pg.wait_for_timeout(300)
        check("what happens is announced as it happens", bool(seen), seen)
        pg.screenshot(path=f"{out}/check-desktop.png")
        # the page is newer than the program: it says so instead of misbehaving
        old = page({"width": 900, "height": 700}, route=lambda p: p.route("**/static/version.json", lambda r: r.fulfill(status=200, content_type="application/json", body='{"version": "0.0"}')))
        check("a page newer than the running program asks for a restart", "start it again" in old.inner_text("#boot") and "gone" not in (old.get_attribute("#boot", "class") or ""), old.inner_text("#boot"))
        dark = page({"width": 1280, "height": 800}, "dark")
        check("the dark look has dark paper", dark.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--paper').trim()") == "#2b2621")
        ph = page({"width": 390, "height": 844})
        box = lambda sel: ph.evaluate("s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }", sel)
        bd, dk, rs, rb = box("#badge"), box("#dock"), box("#roster"), box("#ribbon")
        apart = lambda a, c: a[2] <= c[0] or c[2] <= a[0] or a[3] <= c[1] or c[3] <= a[1]
        check("phone: nothing sticks out sideways, badge and dock don't cover each other, faces sit above the ribbon",
              ph.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1") and apart(bd, dk) and rs[3] <= rb[1] + 1, f"{bd} {dk} {rs} {rb}")
        ph.evaluate("([n, a]) => import('/static/js/util.js').then(m => m.bus.emit(n, a))", ["seek", at]); ph.wait_for_timeout(1800)
        s = shown(ph)
        check("phone: two thought bubbles at the most", len(s["thoughts"]) >= 3 and sum(v["full"] for v in s["thoughts"].values()) <= 2, str({k: v["full"] for k, v in s["thoughts"].items()}))
        ph.screenshot(path=f"{out}/check-phone-thoughts.png")
        ph.click("#live"); ph.wait_for_timeout(900)
        ph.click("#roster .face:nth-child(1)"); ph.wait_for_timeout(1300)
        cb = box(".card.left")
        check("phone: a card comes up from below and leaves the town in sight", cb[0] <= 1 and cb[2] >= 389 and cb[1] >= 844 * 0.3, str(cb))
        ph.screenshot(path=f"{out}/check-phone.png")
        sh = b.new_context(viewport={"width": 1640, "height": 900}).new_page()
        sh.on("pageerror", lambda e: errs.append("sheet: " + str(e)))
        sh.goto(f"http://127.0.0.1:{PORT}/static/sheet.html"); sh.wait_for_timeout(900)
        check("the model sheet draws", sh.evaluate("document.getElementById('sheet').width > 1000"))
        check("no page errors anywhere", not errs, str(errs[:4]) + " | " + str(missing[:6]))
        b.close()
finally:
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()
    time.sleep(0.3)
    log = open(f"{out}/check-server.log").read()
    check("stopping gives the three models back, and nothing went wrong in the program", fake.running == [] and "Traceback" not in log, f"{fake.running} | {log[-300:]!r}")
    fake.close()
print(f"{sum(checks)}/{len(checks)} passed")
