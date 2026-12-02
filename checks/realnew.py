"""The new version on the real Tiiny: a town with full minds and its page, for some minutes. Only the name
"Tiiny People" is sent. What was loaded before is noted and compared afterwards; the town unloads only what it loaded.
usage: realnew.py OUT MINUTES [extra tiiny_people.py options…]"""
import json, os, subprocess, sys, time, urllib.request, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
from town import tiiny
from playwright.sync_api import sync_playwright
out, minutes, extra = sys.argv[1], float(sys.argv[2]), sys.argv[3:]
PORT = 18810
dev = tiiny.Device()
before = dev.running()
count0 = dev.counted()
print("before:", [m.split("/")[-1] for m in before[0]], before[1], "| device count today:", count0["today"])
shutil.rmtree(f"{out}/rw", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", os.path.join(os.environ.get("TIINY_PEOPLE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tiiny_people.py"), "--world", "Realrun", "--seed", "21", "--port", str(PORT), "--pace", "0.4", "--data", f"{out}/rw"] + extra,
                       stdout=open(f"{out}/real-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
errs, waits = [], {}
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        t0 = time.time(); shot = False
        while time.time() - t0 < minutes * 60:
            w = get("/api/world")
            if w["paused"]: waits[w["why"][:70]] = waits.get(w["why"][:70], 0) + 1
            if not shot and time.time() - t0 > minutes * 30:
                who = pg.evaluate("import('/static/js/util.js').then(m => { const b = m.A.cur.bots.find(b => b.said); return b ? b.id : null; })")
                if who:
                    pg.evaluate("id => import('/static/js/util.js').then(m => m.bus.emit('pick', {bot: id}))", who); pg.wait_for_timeout(1200)
                    pg.click("#dock [data-card=story]"); pg.wait_for_timeout(1200)
                    pg.screenshot(path=f"{out}/real-town.png"); shot = True
                    pg.keyboard.press("Escape"); pg.keyboard.press("Escape")
            time.sleep(2)
        w = get("/api/world")
        print(f"ran {minutes} min: tick {w['last']} (day {w['last'] // 1440 + 1}, {w['last'] % 1440 // 60:02d}:{w['last'] % 60:02d}), paused now: {w['paused']} {w['why'][:80]}")
        print("waited for:", {k: v for k, v in waits.items() if "goes on in" not in k})
        ev = get("/api/events?from=0&kinds=say,custom,named,note,plan,built,site,chronicle,bio,born,greet,meet&limit=9000")["events"]
        kinds = {}
        for e in ev: kinds[e["k"]] = kinds.get(e["k"], 0) + 1
        print("events:", kinds)
        names = {b["id"]: b["name"] for b in get("/api/frame")["bots"]}
        says = [e for e in ev if e["k"] == "say"]
        pairs = [(a, c) for a, c in zip(says, says[1:]) if c["bot"] == a["to"] and c["to"] == a["bot"] and c["t"] - a["t"] < 25]
        print(f"answers: {len(pairs)}; every answer waited until the line before was heard: {all(c['t'] - a['t'] >= a['hold'] for a, c in pairs)}; gaps {sorted(set(c['t'] - a['t'] for a, c in pairs))[:8]}")
        for s in [e for e in ev if e["k"] == "site"][:6]:
            fr = get(f"/api/frame?t={s['t'] - 1}")
            who = next(x for x in fr["bots"] if x["id"] == s["bot"])
            print(f"  site {s['kind']} by {names[s['bot']]}: founder on the spot before it existed: {[who['x'], who['y']] == s['pos'] and who['task'] == 'found' and not any(x['id'] == s['building'] for x in fr['buildings'])}")
        print("--- what was said (first exchanges):")
        for e in says[:8] + says[-4:]: print(f"  d{e['t'] // 1440 + 1} {e['t'] % 1440 // 60:02d}:{e['t'] % 60:02d} {names.get(e['bot'])} -> {names.get(e['to']) or 'aloud'}: {e['text']}")
        for kind, label in (("bio", "portraits"), ("plan", "plans"), ("note", "evening thoughts"), ("chronicle", "chronicle"), ("custom", "customs"), ("named", "names")):
            got = [e for e in ev if e["k"] == kind]
            print(f"--- {label} ({len(got)}):")
            for e in got[:3]: print("  ", names.get(e.get("bot"), ""), "|", (e.get("text") or e.get("name")) + (f" ({e['yes']} for, {e['no']} against, kept: {e['kept']})" if kind == "custom" else ""), "| model:", e.get("model"))
        t = get("/api/tiiny")
        print("--- usage, by model and purpose:")
        for u in t["used"]: print(f"  {u['role']:9} {u['model'].split('/')[-1]:22} {u['purpose']:10} n={u['n']:4} {u['seconds'] / u['n']:.2f} s each, read {u['read']}, written {u['written']}")
        look = t["look"]
        print("NPU as the page shows it:", [(m["id"].split("/")[-1], m["role"], m["ours"], m["share"]) for m in look["models"]], "| used", look["used"], "| memory", look["memory"], "| device name shown:", bool(look["device"].get("name")), "| OS", look["device"].get("os"))
        chat_n = sum(u["n"] for u in t["used"] if u["role"] == "chat"); chat_read = sum(u["read"] for u in t["used"] if u["role"] == "chat"); chat_written = sum(u["written"] for u in t["used"] if u["role"] == "chat")
        time.sleep(6)
        c1 = dev.counted()
        print(f"town's own count: {chat_n} chat requests, {chat_read} read, {chat_written} written | the device counted since the start: {c1['today']['requests'] - count0['today']['requests']} requests, "
              f"{c1['today']['read'] - count0['today']['read']} read, {c1['today']['written'] - count0['today']['written']} written")
        pg.click("#dock [data-card=tiiny]"); pg.wait_for_timeout(2500); pg.screenshot(path=f"{out}/real-tiiny.png")
        bot = says[0]["bot"] if says else list(names)[0]
        mind = get(f"/api/bot?id={bot}&part=mind")
        ask = get(f"/api/ask?bot={bot}&purpose=choice&tick={mind['choices'][0]['t']}") if mind["choices"] else {}
        print("--- what the decision model was told for one choice (start):", (ask.get("prompt") or "")[:300].replace("\n", " / "))
        print("    and answered:", (ask.get("answer") or "")[:200], "| read tokens counted:", ask.get("read"))
        b.close()
finally:
    srv.terminate()
    try: srv.wait(40)
    except Exception: srv.kill()
    time.sleep(3)
    after = dev.running()
    log = open(f"{out}/real-server.log").read()
    print("after:", [m.split("/")[-1] for m in after[0]], after[1], "| as found:", sorted(after[0]) == sorted(before[0]), "| tracebacks:", log.count("Traceback"), "| page errors:", errs[:3])
    print(log[-260:])
