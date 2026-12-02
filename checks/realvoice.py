"""Voices on the real Tiiny: a town with full minds and the voice model, a page that listens. Only "Tiiny People" is
sent; what the town loads it gives back.   usage: realvoice.py OUT MINUTES"""
import json, os, subprocess, sys, time, urllib.request, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.dont_write_bytecode = True
from town import tiiny, society, engine
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2]); PORT = 18811
dev = tiiny.Device()
before = dev.running()
print("before:", [m.split("/")[-1] for m in before[0]], before[1])
shutil.rmtree(f"{out}/vw", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", os.path.join(os.environ.get("TIINY_PEOPLE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tiiny_people.py"), "--world", "Voicerun", "--seed", "33", "--port", str(PORT), "--pace", "0.5", "--data", f"{out}/vw"],
                       stdout=open(f"{out}/voice-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))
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
        pg.locator(".card.right .house", has_text="Speak aloud").locator(".btn").click(); pg.wait_for_timeout(1200)      # voices on, from the page
        pg.keyboard.press("Escape")
        pg.click("#sound"); pg.wait_for_timeout(500)                                                                      # and the speaker
        print("voices switched on from the page:", get("/api/world")["voices"], "| speaker:", pg.get_attribute("#sound", "aria-pressed"))
        t0 = time.time()
        while time.time() - t0 < minutes * 60:
            w = get("/api/world")
            if w["paused"] and "goes on in" not in w["why"]: waits[w["why"][:60]] = waits.get(w["why"][:60], 0) + 1
            time.sleep(2)
        w = get("/api/world")
        print(f"ran {minutes} min: tick {w['last']} (day {w['last'] // 1440 + 1}, {w['last'] % 1440 // 60:02d}:{w['last'] % 60:02d}) | waited for: {waits}")
        says = get("/api/events?from=0&kinds=say&limit=4000")["events"]
        voiced = [e for e in says if e.get("voice")]
        names = {x["id"]: x["name"] for x in get("/api/frame")["bots"]}
        print(f"lines spoken: {len(says)}, of them with a voice: {len(voiced)}")
        for e in voiced[:6]: print(f"   {names.get(e['bot'])}: “{e['text']}” held {e['hold']} ticks (words alone would hold {engine.line_time(e['text'])})")
        t = get("/api/tiiny")
        for u in t["used"]:
            if u["role"] in ("voice",) or u["purpose"] in ("talk",): print(f"   {u['role']:6} {u['model'].split('/')[-1]:30} {u['purpose']:7} n={u['n']:3} {u['seconds'] / u['n']:.2f} s each")
        print("   NPU:", [(m["id"].split("/")[-1], m["role"], m["ours"], m["share"]) for m in t["look"]["models"]], "used", t["look"]["used"], "| kind of voices:", t["status"]["tiiny"]["voices"])
        heard = pg.evaluate("performance.getEntriesByType('resource').filter(e => e.name.includes('/api/voice')).length")
        print("   sounds the page fetched to play:", heard)
        if voiced:
            last = voiced[-1]
            try:
                data = urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/voice?key={last['voice']}", timeout=20).read()
                open(f"{out}/tts/town-line.wav", "wb").write(data)
                print(f"   the latest line as sound: {len(data) // 1024} KB, {society.wav_seconds(data):.1f} s: “{last['text']}” by {names.get(last['bot'])} -> saved as tts/town-line.wav")
            except Exception as e:
                print("   the latest line's sound:", e)
        pg.screenshot(path=f"{out}/real-voice.png")
        b.close()
finally:
    srv.terminate()
    try: srv.wait(60)
    except Exception: srv.kill()
    time.sleep(3)
    after = dev.running()
    log = open(f"{out}/voice-server.log").read()
    print("after:", [m.split("/")[-1] for m in after[0]], after[1], "| as found:", sorted(after[0]) == sorted(before[0]), "| tracebacks:", log.count("Traceback"), "| page errors:", errs[:3])
    print(log[-200:])
