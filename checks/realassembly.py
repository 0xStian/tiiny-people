"""A town on the real Tiiny with its page open, watched for its assemblies: when the bell rings the page looks at the
place, and what happens is timed and photographed (the ring, words called out to everyone, the count). At the end:
every assembly with who came, what was proposed and called out and how the count went; who is she and who he, and
(with voices) which voice each got; how often the town had to put a wrong “he” or “she” right; births.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realassembly.py OUT MINUTES [voices] [keep]"""
import json, os, signal, sqlite3, subprocess, sys, time, urllib.request, shutil, collections
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
from town import tiiny
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2]); voices = "voices" in sys.argv[3:]; PORT = 18822
os.makedirs(out, exist_ok=True)
dev = tiiny.Device()
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| others at work:", busy, flush=True)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
if "keep" not in sys.argv[3:]:                     # (with "keep" the town of an earlier run goes on from where it was)
    shutil.rmtree(f"{out}/tw", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "Emberfold", "--seed", "61", "--port", str(PORT), "--pace", "0.5", "--data", f"{out}/tw", "--no-browser"],
                       stdout=open(f"{out}/assembly-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=30))
def post(p, body):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"})
    return json.load(urllib.request.urlopen(req, timeout=30))
errs, shots, log = [], 0, []
stamp = lambda: f"{int((time.time() - t0) // 60):3d}:{int((time.time() - t0) % 60):02d}"
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    t0 = time.time()
    if voices:
        for _ in range(40):
            try:
                print("voices:", post("/api/settings", {"voices": True}), flush=True); break
            except Exception:
                time.sleep(1)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        last_min, on, seen_lines, heard = -1, None, set(), 0
        while time.time() - t0 < minutes * 60:
            if voices and time.time() - heard > 5:
                heard = time.time()
                try: post("/api/listening", {"on": True})
                except Exception: pass
            cur = A("A.cur ? {t: A.cur.t, meet: A.cur.meet || null, there: A.cur.bots.filter(b => b.task === 'attend' && !b.moving).length, going: A.cur.bots.filter(b => b.task === 'attend').length, "
                    "loud: A.cur.bots.filter(b => b.said && b.said_to === 'all' && A.cur.t - b.said_t <= b.hold).map(b => [b.id, b.name, b.said, b.said_t]), paused: A.S.paused, why: A.S.why} : null")
            if not cur:
                pg.wait_for_timeout(500); continue
            minute = int((time.time() - t0) // 60)
            if minute != last_min and minute % 3 == 0:
                last_min = minute
                print(f"  {stamp()}  day {cur['t'] // 1440 + 1}, {cur['t'] % 1440 // 60:02d}:{cur['t'] % 60:02d}" + (f" | waiting: {cur['why']}" if cur["paused"] else ""), flush=True)
            meet = cur["meet"]
            if meet and not on:                    # the bell has rung: go and look
                on = {"t": meet["t"], "at": time.time(), "opened": None, "count": None}
                print(f"  {stamp()}  the bell (tick {meet['t']}, {'at the meeting place' if meet['site'] else 'in the middle of the town'})", flush=True)
                W(f"w.flyTo({meet['x']}, {meet['y']}, 1.45)"); pg.wait_for_timeout(1500)
                shots += 1; pg.screenshot(path=f"{out}/real-{shots}-bell.png")
            if on and meet:
                if meet["open"] and not on["opened"]:
                    on["opened"] = time.time()
                    print(f"  {stamp()}  it opens after {meet['open'] - meet['t']} ticks ({on['opened'] - on['at']:.0f} s): {cur['there']} stand there, {cur['going'] - cur['there']} on the way", flush=True)
                    pg.wait_for_timeout(600); shots += 1; pg.screenshot(path=f"{out}/real-{shots}-ring.png")
                for bid, name, text, at in cur["loud"]:
                    if (bid, at) not in seen_lines:
                        seen_lines.add((bid, at))
                        print(f"  {stamp()}  {name} calls out ({(time.time() - (on['opened'] or on['at'])):.0f} s after it opened): {text}", flush=True)
                        pg.wait_for_timeout(1800); shots += 1; pg.screenshot(path=f"{out}/real-{shots}-loud.png")
                if meet.get("custom") and not on["count"]:
                    on["count"] = time.time()
                    votes = meet["votes"]
                    print(f"  {stamp()}  the count ({on['count'] - (on['opened'] or on['at']):.0f} s after it opened): {sum(1 for v in votes.values() if v)} for, {sum(1 for v in votes.values() if not v)} against; kept: {meet['custom']['kept']}", flush=True)
                    pg.wait_for_timeout(1500); shots += 1; pg.screenshot(path=f"{out}/real-{shots}-count.png")
            if on and not meet:
                print(f"  {stamp()}  they go home, {time.time() - on['at']:.0f} s after the bell", flush=True)
                on = None
            pg.wait_for_timeout(350)
        righted = A("(A.S.thoughts || {}).righted || {}")
        tiny = A("A.S.tiiny || {}")
        pg.screenshot(path=f"{out}/real-end.png")
        b.close()
    w = get("/api/world")
    ev = get("/api/events?from=0&kinds=bell,assembly,dispersed,custom,say,born,died,built,bond&limit=8000")["events"]
    frame = get("/api/frame")
    names = {x["id"]: x["name"] for x in frame["bots"]}
    n = lambda bid: names.get(bid, bid)
    print(f"\n== {w['name']}: day {w['last'] // 1440 + 1}, {w['last'] % 1440 // 60:02d}h; {len(frame['bots'])} inhabitants")
    print("   who is which:", ", ".join(f"{x['name']} ({x['sex']})" for x in frame["bots"]))
    print("   built:", [e["kind"] for e in ev if e["k"] == "built"], "| born:", [(e["name"], e.get("sex")) for e in ev if e["k"] == "born"], "| died:", [e["name"] for e in ev if e["k"] == "died"])
    print("   a wrong “he” or “she” put right:", righted)
    print("   the town's models:", {k: tiny.get(k) for k in ("chat_s", "decision_s", "chats", "decisions", "hour", "budget")})
    meets = [e for e in ev if e["k"] in ("bell", "assembly", "dispersed", "custom") or (e["k"] == "say" and e.get("to") == "all")]
    print("\n== the assemblies")
    for e in meets:
        when = f"day {e['t'] // 1440 + 1} {e['t'] % 1440 // 60:02d}:{e['t'] % 60:02d}"
        if e["k"] == "bell": print(f" {when}  the bell ({'meeting place' if e['site'] else 'the middle of the town'})")
        elif e["k"] == "assembly": print(f" {when}  it opens: {len(e['there'])} there ({', '.join(n(x) for x in e['there'])}); away: {', '.join(n(x) for x in e['away']) or 'nobody'}")
        elif e["k"] == "say": print(f" {when}    {n(e['bot'])}: {e['text']}   [held {e['hold']} ticks{', spoken' if e.get('voice') else ''}]")
        elif e["k"] == "custom": print(f" {when}  the count: {e['yes']} for ({', '.join(n(x) for x in e['for'])}), {e['no']} against ({', '.join(n(x) for x in e['against']) or 'nobody'}); kept: {e['kept']}")
        elif e["k"] == "dispersed": print(f" {when}  they go home; came {len(e['there'])}, stayed away {', '.join(n(x) for x in e['away']) or 'nobody'}; had opened: {e['opened']}")
    talks = [e for e in ev if e["k"] == "say" and e.get("to") not in (None, "all")]
    print(f"\n== besides: {len(talks)} lines in talks, {sum(1 for e in ev if e['k'] == 'bond' and e.get('quarrel'))} quarrels, {sum(1 for e in ev if e['k'] == 'bond' and e.get('made_up'))} made up")
    print("   page errors:", errs[:5] or "none")
finally:
    try: print("\nat work on the Tiiny just now:", dev.in_use(), flush=True)
    except Exception as e: print("(could not ask who is at work:", e, ")")
    srv.send_signal(signal.SIGINT)
    try: srv.wait(60)
    except Exception: srv.kill()
    time.sleep(3)
    try:
        db = sqlite3.connect(f"{out}/tw/emberfold.db")
        kept = db.execute("SELECT bot, model, kind, name, rate FROM voices").fetchall()
        db.close()
        if kept: print("kept voices:", [(names.get(b, b), nm, r) for b, m, k, nm, r in kept] if "names" in dir() else kept)
    except Exception as e:
        print("(no voices read:", e, ")")
    after, _ = dev.running()
    print("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
    print("server log, last lines:\n" + "".join(open(f"{out}/assembly-server.log").readlines()[-6:]))
