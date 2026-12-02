"""Being one of them, second half (version 6.4), in a real browser against the stand-in Tiiny: Fernhollow again, three
days old, now with the stand-in's chat model, so that the town has words.
  - you lead someone, point at a neighbour, and walk over: the talk is yours to say. A typed line is said in the town
    as yours, the other answers in its own manner, and the two stay together; "End the talk" ends it;
  - you come as someone new: a form on the People card, a stranger of your making walks in and waits by the fire;
    when the bell has rung and the town is gathered, the bar asks for your plea; it is said as yours; the town
    answers, and either you live there from then on and lead the one you came as, or the stranger walks on.
About six minutes (the afternoon has to pass until the bell).   usage: wordscheck.py OUT"""
import json, os, re, shutil, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from playwright.sync_api import sync_playwright
out = sys.argv[1]; PORT = 18867
os.makedirs(out, exist_ok=True)
data = f"{out}/wd"
shutil.rmtree(data, ignore_errors=True)
run = [sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "Fernhollow", "--data", data, "--no-browser"]
grown = subprocess.run(run + ["--seed", "14", "--minds", "stand-in", "--days", "3"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
print("prepared:", (grown.stdout.strip().splitlines() or ["?"])[-1][:120], flush=True)
fake = FakeTiiny(running=())
fake.vary = True
fake.lean = {"attend": 400, "company": 0.05}                    # (they come when the bell rings; and they leave the talking to whoever is led)
fake.delay = {"/v1/systemone": 0.03, "/v1/chat/completions": 0.5}
cfg = fake.config(out)
srv = subprocess.Popen(run + ["--minds", "tiiny", "--port", str(PORT), "--pace", "0.5", "--tiiny-config", cfg], stdout=open(f"{out}/words-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
def post(p, body):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="POST")
    return json.load(urllib.request.urlopen(req, timeout=10))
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
    until(lambda: not get("/api/world").get("paused") and get("/api/world").get("thoughts"), 120)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, bypass_csp=True).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        bar = pg.locator("#playbar")
        # ---- a talk that is yours to say
        frame = get("/api/frame")
        me = next(x for x in frame["bots"] if x.get("stage", "adult") != "child")
        bid, name = me["id"], me["name"]
        pg.evaluate(f"import('/static/js/play.js').then(m => m.start('{bid}'))")
        until(lambda: get(f"/api/options?bot={bid}")["free"] and get("/api/frame")["led"] == bid, 150)
        opts = get(f"/api/options?bot={bid}")["options"]
        talk = next((o for o in opts if o["id"].startswith("talk:")), None)
        other = talk["id"].split(":")[1] if talk else next(x["id"] for x in frame["bots"] if x["id"] != bid)
        oname = next(x["name"] for x in frame["bots"] if x["id"] == other)
        t0 = get("/api/world")["last"]
        post("/api/play", {"bot": bid, "intent": f"talk:{other}"})
        hand = until(lambda: get(f"/api/options?bot={bid}").get("hand"), 60)
        for _ in range(3):                                         # (the neighbour may have gone to do something, or be in the middle of another talk: then the next one the world offers)
            if hand: break
            until(lambda: get(f"/api/options?bot={bid}")["free"], 90)
            talk = next((o for o in get(f"/api/options?bot={bid}")["options"] if o["id"].startswith("talk:") and o["id"] != f"talk:{other}"), None) or next((o for o in get(f"/api/options?bot={bid}")["options"] if o["id"].startswith("talk:")), None)
            if not talk: time.sleep(3); continue
            other = talk["id"].split(":")[1]; oname = next(x["name"] for x in get("/api/frame")["bots"] if x["id"] == other)
            post("/api/play", {"bot": bid, "intent": talk["id"]})
            hand = until(lambda: get(f"/api/options?bot={bid}").get("hand"), 60)
        check("you walk over to a neighbour, and the talk is yours to say: the bar has a field for it", hand and hand["with"] == other and until(lambda: bar.locator(".play-say input").count() == 1 and f"Say something to {oname}" in (bar.locator(".play-say input").get_attribute("placeholder") or ""), 8), hand)
        q = bar.locator(".play-say input")
        q.fill("Good morning. How is the field coming on?"); q.press("Enter")
        lines = until(lambda: (lambda h: h and len(h["lines"]) >= 2 and h)(get(f"/api/options?bot={bid}").get("hand")), 30)
        said = until(lambda: (lambda xs: len(xs) >= 2 and xs)([e for e in get(f"/api/events?from={t0}&kinds=say&limit=80")["events"] if {e["bot"], e.get("to")} == {bid, other}]), 30) or []      # (a line is in the town's record once the one before it has been heard)
        check("a typed line is said in the town as yours, and the other answers in its own manner", lines and [(e["bot"], e.get("model")) for e in said[-2:]] == [(bid, "you"), (other, "Qwen3-8B")] and said[-2]["text"] == "Good morning. How is the field coming on?", [(e["bot"], e["text"][:40], e.get("model")) for e in said[-2:]])
        shown = until(lambda: bar.locator(".play-said p").count() >= 2 and bar.locator(".play-said").inner_text(), 8)
        check("the bar shows both lines, and the field is free for the next", shown and "Good morning." in shown and oname in shown and not bar.locator(".play-say input").is_disabled(), (shown or "")[:160].replace("\n", " | "))
        pg.screenshot(path=f"{out}/words-01-talk.png")
        d = get(f"/api/options?bot={bid}")
        check("the two are still together while words are on their way", d["talking"] and d["doing"] and d["doing"]["kind"] == "talk", d.get("doing"))
        bar.locator(".btn", has_text="End the talk").click()
        over = until(lambda: get(f"/api/options?bot={bid}").get("hand") is None, 10)
        bond = until(lambda: [e for e in get(f"/api/events?from={t0}&kinds=bond&limit=40")["events"] if {e["bot"], e.get("other")} == {bid, other}], 40)
        check("“End the talk” ends it, and what it did to the two is weighed like any other talk", over and bond, bond[:1])
        bar.locator(".btn", has_text="Hand back").click(); until(lambda: get("/api/frame")["led"] == "", 8)
        # ---- coming as someone new
        post("/api/pace", {"pace": 0.5, "auto": False, "hold": False})
        pg.click("#dock .btn[data-card='people']"); pg.wait_for_timeout(1200)
        pg.locator(".card.right .be-one button.link", has_text="come as someone new").click(); pg.wait_for_timeout(500)
        check("the People card offers to come as someone new, and the bar asks who", "Come to the town as someone new" in bar.inner_text() and bar.locator(".play-say input").count() == 2, bar.inner_text()[:100].replace("\n", " | "))
        bar.locator(".play-say input").first.fill("Hubert")
        bar.locator(".play-say .seg .btn", has_text=re.compile("^he$")).click()
        bar.locator(".play-say input").nth(1).fill("mended nets in a harbour town far to the south")
        bar.locator(".btn", has_text="Walk in").click()
        guest = until(lambda: (get("/api/options").get("guest")), 10)
        check("a stranger of your making walks in from the edge of the land", guest and guest["name"] == "Hubert" and until(lambda: "You are Hubert, a stranger" in bar.inner_text(), 6), guest, bar.inner_text()[:80])
        gid = guest["id"] if guest else ""
        here = until(lambda: (get("/api/options").get("guest") or {}).get("here"), 200)
        check("and waits by the fire for the assembly", here and until(lambda: "waits by the fire" in bar.inner_text(), 6), bar.inner_text()[:120].replace("\n", " | "))      # (the bar asks every second and a half)
        pg.screenshot(path=f"{out}/words-02-stranger.png")
        t1 = get("/api/world")["last"]
        floor = until(lambda: (lambda f: f and f["kind"] == "plea" and f)(get("/api/options").get("floor")), 420, 0.4)      # the afternoon passes; the bell; the town gathers
        field = until(lambda: bar.locator(".play-floor input").count() == 1, 6, 0.3)
        check("when the town is gathered the bar asks for your plea", floor and field, floor, get("/api/world")["last"] - t1)
        if field:
            bar.locator(".play-floor input").fill("I mend nets and I eat little. Let me stay."); bar.locator(".play-floor .btn", has_text="Say it").click()
        plea = until(lambda: [e for e in get(f"/api/events?from={t1}&kinds=say&limit=200")["events"] if e["bot"] == gid and e.get("to") == "all"], 40)
        check("it is said to the town as yours", plea and plea[0]["text"] == "I mend nets and I eat little. Let me stay." and plea[0].get("model") == "you", plea[:1])
        answer = until(lambda: [e for e in get(f"/api/events?from={t1}&kinds=joined,turned&limit=20")["events"] if e["bot"] == gid], 120)
        if answer and answer[0]["k"] == "joined":
            led = until(lambda: get("/api/frame")["led"] == gid, 10)
            check("the town says yes: you live there from then on, and lead the one you came as", led and until(lambda: "You lead Hubert" in bar.inner_text(), 10), f"{answer[0]['yes']} for, {answer[0]['no']} against", bar.inner_text()[:60])
        else:
            check("the town says no: the stranger walks on, and the page says so", answer and until(lambda: bar.is_hidden() or "walks on" in bar.inner_text(), 20), answer[:1])
        pg.screenshot(path=f"{out}/words-03-answer.png")
        check("no errors on the page", not errs, errs[:3])
        b.close()
finally:
    srv.terminate()
    try: srv.wait(20)
    except Exception: srv.kill()
    fake.close()
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
