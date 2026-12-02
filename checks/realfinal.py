"""The last check on the real Tiiny: a town with full minds and voices for a whole world day, a page that listens,
one line of the past spoken on request. Only "Tiiny People" is sent; what the town loads it gives back.
usage: realfinal.py OUT MINUTES"""
import json, os, subprocess, sys, time, urllib.request, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.dont_write_bytecode = True
from town import tiiny, society, engine
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2]); PORT = 18813
dev = tiiny.Device()
before = dev.running(); count0 = dev.counted()
print("before:", [m.split("/")[-1] for m in before[0]], before[1])
shutil.rmtree(f"{out}/fw", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", os.path.join(os.environ.get("TIINY_PEOPLE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tiiny_people.py"), "--world", "Willowbank", "--seed", "52", "--port", str(PORT), "--pace", "0.5", "--data", f"{out}/fw"],
                       stdout=open(f"{out}/final-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=30))
errs, waits = [], {}
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None, args=["--autoplay-policy=no-user-gesture-required"])
        pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        pg.click("#dock [data-card=settings]"); pg.wait_for_timeout(800)
        pg.locator(".card.right .house", has_text="Speak aloud").locator(".btn").click(); pg.wait_for_timeout(1500)
        pg.click("#sound"); pg.wait_for_timeout(500)
        t0 = time.time()
        while time.time() - t0 < 60 and not get("/api/world")["tiiny"].get("voice_ready"): time.sleep(1)
        pg.wait_for_timeout(1500)
        print("voices on from the page:", get("/api/world")["voices"], "| ready:", get("/api/world")["tiiny"].get("voice_ready"), "| the card says:", pg.inner_text(".card.right p.tiiny, .card.right .tiny >> nth=1")[:120] if pg.locator(".card.right .tiny").count() > 1 else "")
        pg.keyboard.press("Escape")
        t0 = time.time(); shot = False
        while time.time() - t0 < minutes * 60:
            w = get("/api/world")
            if w["paused"] and "goes on in" not in w["why"]: waits[w["why"][:60]] = waits.get(w["why"][:60], 0) + 1
            if not shot and time.time() - t0 > minutes * 60 * 0.3:          # the README's picture: a moment when two talk, well into the first day
                who = pg.evaluate("import('/static/js/util.js').then(m => { const b = m.A.cur.bots.find(b => b.said && b.said_to); return b ? b.id : null; })")
                if who:
                    pg.evaluate("id => import('/static/js/util.js').then(m => m.bus.emit('pick', {bot: id}))", who); pg.wait_for_timeout(1300)
                    pg.click("#dock [data-card=story]"); pg.wait_for_timeout(1400)
                    pg.screenshot(path=f"{out}/town-new.png"); shot = True
                    print("picture taken at tick", get("/api/world")["last"])
                    pg.keyboard.press("Escape"); pg.wait_for_timeout(300); pg.keyboard.press("Escape")
                    continue
                pg.wait_for_timeout(250); continue
            time.sleep(2)
        w = get("/api/world")
        print(f"ran {minutes} min: tick {w['last']} (day {w['last'] // 1440 + 1}, {w['last'] % 1440 // 60:02d}:{w['last'] % 60:02d}) | waited for: {waits}")
        ev = get("/api/events?from=0&kinds=say,custom,named,note,plan,built,site,chronicle,bio,born,greet,meet&limit=9000")["events"]
        kinds = {}
        for e in ev: kinds[e["k"]] = kinds.get(e["k"], 0) + 1
        print("events:", kinds)
        fr = get("/api/frame"); names = {x["id"]: x["name"] for x in fr["bots"]}
        says = [e for e in ev if e["k"] == "say"]; voiced = [e for e in says if e.get("voice")]
        pairs = [(a, c) for a, c in zip(says, says[1:]) if c["bot"] == a.get("to") and c.get("to") == a["bot"] and c["t"] - a["t"] < 45]
        print(f"lines: {len(says)}, with a voice: {len(voiced)} | answers: {len(pairs)}, each after the line before was heard: {all(c['t'] - a['t'] >= a['hold'] for a, c in pairs)}")
        t = get("/api/tiiny")
        asked = {(u["role"], u["purpose"]): u for u in t["used"]}
        talk, speech = asked.get(("chat", "talk")), asked.get(("voice", "speech"))
        print(f"   written lines asked for: {talk['n'] if talk else 0} at {talk['seconds'] / talk['n']:.2f} s | voices made: {speech['n'] if speech else 0} at {speech['seconds'] / speech['n']:.2f} s" if talk and speech else "   (no talk or no speech)")
        print("   kind of voices:", t["status"]["tiiny"]["voices"], "| NPU:", [(m["id"].split("/")[-1], m["role"], m["ours"], m["share"]) for m in t["look"]["models"]], "used", t["look"]["used"])
        heard = pg.evaluate("performance.getEntriesByType('resource').filter(e => e.name.includes('/api/voice?key=')).length")
        print("   sounds the page fetched to play:", heard)
        # a line of the past, spoken on request: through the page's own button in the story
        pg.click("#dock [data-card=story]"); pg.wait_for_timeout(2500)
        n = pg.locator(".card.right .said .hear").count()
        made = speech["n"] if speech else 0
        btn = pg.locator(".card.right .said .hear").last
        btn.click(); t1 = time.time()
        while time.time() - t1 < 30 and "busy" in (btn.get_attribute("class") or ""): pg.wait_for_timeout(250)
        took = time.time() - t1
        again = {(u["role"], u["purpose"]): u for u in get("/api/tiiny")["used"]}.get(("voice", "speech"))
        print(f"   speakers beside lines in the story: {n} | pressed the oldest shown: done after {took:.1f} s (making it and playing it), failed: {'failed' in (btn.get_attribute('class') or '')}, voices made went {made} -> {again['n'] if again else 0}")
        old = says[0]
        data = urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/voice?bot={old['bot']}&t={old['t']}", timeout=60).read()
        os.makedirs(f"{out}/tts", exist_ok=True); open(f"{out}/tts/past-line.wav", "wb").write(data)
        print(f"   the day's first line again, on request: “{old['text']}” by {names.get(old['bot'])}: {len(data) // 1024} KB, {society.wav_seconds(data):.1f} s of speech")
        pg.screenshot(path=f"{out}/real-final.png")
        for kind, label in (("bio", "portraits"), ("plan", "plans"), ("note", "evening thoughts"), ("chronicle", "chronicle"), ("custom", "customs"), ("named", "names")):
            got = [e for e in ev if e["k"] == kind]
            print(f"--- {label} ({len(got)}):")
            for e in got[:4]: print("  ", names.get(e.get("bot"), ""), "|", (e.get("text") or e.get("name")) + (f" ({e['yes']} for, {e['no']} against, kept: {e['kept']})" if kind == "custom" else ""))
        print("--- said:")
        for e in says[:10] + says[-6:]: print(f"  d{e['t'] // 1440 + 1} {e['t'] % 1440 // 60:02d}:{e['t'] % 60:02d} {names.get(e['bot'])} -> {names.get(e.get('to')) or 'aloud'}: {e['text']}")
        chat_n = sum(u["n"] for u in t["used"] if u["role"] == "chat"); chat_read = sum(u["read"] for u in t["used"] if u["role"] == "chat"); chat_written = sum(u["written"] for u in t["used"] if u["role"] == "chat")
        time.sleep(6)
        c1 = dev.counted()
        print(f"town's own count of chat (before the story was opened): {chat_n} requests, {chat_read} read, {chat_written} written | the device since the start: {c1['today']['requests'] - count0['today']['requests']} requests, "
              f"{c1['today']['read'] - count0['today']['read']} read, {c1['today']['written'] - count0['today']['written']} written")
        b.close()
finally:
    srv.terminate()
    try: srv.wait(60)
    except Exception: srv.kill()
    time.sleep(3)
    after = dev.running()
    log = open(f"{out}/final-server.log").read()
    print("after:", [m.split("/")[-1] for m in after[0]], after[1], "| as found:", sorted(after[0]) == sorted(before[0]), "| tracebacks:", log.count("Traceback"), "| page errors:", errs[:3])
    print(log[-230:])
