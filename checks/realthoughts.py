"""Thoughts over heads in a town on the real Tiiny, with its page open and one inhabitant followed (another every few
minutes): which thoughts the page showed, how many passing thoughts the chat model wrote and what they cost, how long
two who meet wait for the first line of their talk, and pictures of moments with a thought on the screen.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realthoughts.py OUT MINUTES"""
import json, os, subprocess, sys, time, urllib.request, shutil, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.dont_write_bytecode = True
from town import tiiny
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2]); PORT = 18814
os.makedirs(out, exist_ok=True)
dev = tiiny.Device()
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| others at work:", busy, flush=True)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
shutil.rmtree(f"{out}/tw", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", os.path.join(os.environ.get("TIINY_PEOPLE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tiiny_people.py"), "--world", "Willowbank", "--seed", "52", "--port", str(PORT), "--pace", "0.5", "--data", f"{out}/tw", "--no-browser"],
                       stdout=open(f"{out}/thoughts-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=30))
errs, seen, ribbons, shots = [], {}, set(), 0
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        emit = lambda name, arg: pg.evaluate("([n, a]) => import('/static/js/util.js').then(m => m.bus.emit(n, a))", [name, arg])
        ids = [x["id"] for x in get("/api/frame")["bots"]]
        t0 = time.time(); turn = -1; most = 0
        while time.time() - t0 < minutes * 60:
            now = int((time.time() - t0) // 300)                # another inhabitant every five minutes
            if now != turn:
                turn = now
                awake = [x["id"] for x in get("/api/frame")["bots"] if x["task"] != "rest"] or ids
                emit("pick", {"bot": awake[now % len(awake)]}); pg.wait_for_timeout(1200)
                pg.click("#dock [data-card=story]") if pg.locator(".card.right").count() == 0 else None
                print(f"  {int((time.time() - t0) / 60):3d} min: following {awake[now % len(awake)]}; day {get('/api/world')['last'] // 1440 + 1}, {get('/api/world')['last'] % 1440 // 60:02d}h", flush=True)
            s = pg.evaluate("import('/static/js/world.js').then(m => JSON.parse(JSON.stringify(m.shown)))")
            full = [(k, v) for k, v in s["thoughts"].items() if v["full"]]
            most = max(most, len(full))
            for k, v in s["thoughts"].items():
                seen.setdefault((k, v["text"]), [v["kind"], False])
                seen[(k, v["text"])][1] |= v["full"]
            ribbons |= set(s["ribbons"])
            talking = pg.evaluate("import('/static/js/util.js').then(m => m.A.cur.bots.filter(b => b.said && m.A.cur.t - b.said_t <= b.hold).length)")
            sel = pg.evaluate("import('/static/js/util.js').then(m => m.A.selected)")
            mine = s["thoughts"].get(sel) or {}
            if shots < 10 and mine.get("full") and mine.get("kind") in ("passing", "view", "plan") and (talking or s["ribbons"] or len(full) > 1) and time.time() - t0 > 240:
                shots += 1
                pg.screenshot(path=f"{out}/town-new-{shots}.png")
                print(f"      picture {shots}: {mine['kind']} “{mine['text'][:70]}” | speaking {talking} | ribbons {len(s['ribbons'])}", flush=True)
                pg.wait_for_timeout(6000)
            pg.wait_for_timeout(400)
        w = get("/api/world")
        print(f"ran {minutes:.0f} min: day {w['last'] // 1440 + 1}, {w['last'] % 1440 // 60:02d}:{w['last'] % 60:02d}")
        kinds = collections.Counter(v[0] for v in seen.values())
        print("thoughts the page showed (different ones):", dict(kinds), "| of them in full:", dict(collections.Counter(v[0] for v in seen.values() if v[1])), "| at most at once:", most, "| ribbons:", len(ribbons))
        ev = get("/api/events?from=0&kinds=plan,note,bond,greet,say,choose&limit=20000")["events"]
        notes = collections.Counter(str(e.get("kind")).split(":")[0] for e in ev if e["k"] == "note")
        print("recorded: plans", sum(e["k"] == "plan" for e in ev), "| notes", dict(notes), "| talks with an outcome", sum(1 for e in ev if e["k"] == "bond" and e.get("why")))
        passing = [e for e in ev if e["k"] == "note" and e.get("kind") == "passing"]
        names = {x["id"]: x["name"] for x in get("/api/frame")["bots"]}
        for e in passing: print(f"   d{e['t'] // 1440 + 1} {e['t'] % 1440 // 60:02d}:{e['t'] % 60:02d} {names.get(e['bot'])}: {e['text']}")
        waits = []
        for g in (e for e in ev if e["k"] == "greet"):
            first = next((e["t"] for e in ev if e["k"] == "say" and e["bot"] == g["a"] and e.get("to") == g["b"] and 0 <= e["t"] - g["t"] <= 60), None)
            if first is not None: waits.append(first - g["t"])
        if waits: print(f"from meeting to the first line: {sum(waits) / len(waits):.1f} ticks on average ({sum(waits) / len(waits) * 0.5:.1f} s at this speed), {max(waits)} at the most, over {len(waits)} talks")
        t = get("/api/tiiny")
        print("asked:", [(r["purpose"], r["n"], r["seconds"], r["read"], r["written"]) for r in t["used"] if r["role"] == "chat"])
        st = t["status"]["tiiny"]
        print("the chat model wrote", st.get("hour"), "tokens in the last hour of a budget of", st.get("budget"))
        print("page errors:", errs[:6] or "none")
        b.close()
finally:
    srv.send_signal(2)
    try: srv.wait(40)
    except Exception: srv.kill()
    time.sleep(3)
    after, _ = dev.running()
    print("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before), flush=True)
    print(open(f"{out}/thoughts-server.log").read()[-500:])
