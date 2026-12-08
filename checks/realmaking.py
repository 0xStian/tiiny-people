"""A town on the real Tiiny that already has its workplaces and materials (a world prepared for it: store, workshop,
weaver, kiln, smithy, well, two shelters, a meeting place, two fields; everyone has done some work), with its page open,
watched for what gets made: every tool, garment and good as it is made, a picture of the first of each; what breaks,
what is given; the trails that wear in and what gets paved; the town's age; the assemblies. At the end: who holds and
wears what, the trades, what the models were asked.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realmaking.py OUT MINUTES [voices]"""
import json, os, signal, subprocess, sys, time, urllib.request, shutil, collections
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
from town import engine, host, record, tiiny
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2]); voices = "voices" in sys.argv[3:]; PORT = 18824
os.makedirs(out, exist_ok=True)
dev = tiiny.Device()
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| others at work:", busy, flush=True)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
data = f"{out}/tw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
rules = host.rules_for({"classic": True, "bots": 10, "season": "autumn"})
rec, state = record.Record.create(f"{data}/workshops.db", 21, rules, "Workshops")
cx, cy = state["center"]
at = {"store": (4, 0), "workshop": (-4, 1), "weaver": (0, 4), "kiln": (3, -4), "smithy": (-3, -4), "well": (6, 3), "shelter": (-6, -2), "meeting_place": (0, -6), "field": None, "shelter2": (7, -3)}
for i, (kind, d) in enumerate(at.items()):
    hid, kind = f"h9{i}", kind.rstrip("2")
    pos = [cx + d[0], cy + d[1]] if d else engine._site_for(state, rules, kind)
    state["buildings"][hid] = {"id": hid, "kind": kind, "pos": pos, "done": True, "progress": 9999.0, "by": "b1", "since": 0, "name": "", "touched": state["tick"]}
    if kind == "store":
        state["buildings"][hid]["goods"] = {"food": 90, "wood": 60, "stone": 60, "reeds": 40, "clay": 12, "ore": 24, "cloth": 6, "iron": 3}
    if kind == "field":
        state["buildings"][hid].update(planted=state["tick"], grown=0)
    engine._memo.clear()
homes = ["h96"] * 3 + ["h99"] * 3
for i, b in enumerate(state["bots"].values()):
    b.update(hunger=10.0, energy=92.0, pack={"food": 3}, home=homes[i] if i < len(homes) else None)
    b["skill"] = {["wood", "stone", "build", "farm", "fish"][i % 5]: 70 if i < 5 else 20}      # everyone has done some work: a tool is worth making
state["tick"] = rules["day"] * 2 + 480                       # eight in the morning of the third day
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(state["tick"]),))
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(state["tick"]),))
rec._snapshot(state)
rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.5)
rec.close()
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "workshops", "--port", str(PORT), "--pace", "0.5", "--data", data, "--no-browser"],
                       stdout=open(f"{out}/making-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=30))
def post(p, body):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"})
    return json.load(urllib.request.urlopen(req, timeout=30))
errs, shots, seen, firsts = [], 0, 0, set()
WATCH = "made,gave,broke,skilled,wornout,age,paved,bell,assembly,custom,dispersed,built,site,born,died"
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    t0 = time.time()
    stamp = lambda: f"{int((time.time() - t0) // 60):3d}:{int((time.time() - t0) % 60):02d}"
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
        start = get("/api/world")["last"]
        seen = start
        last_min, heard = -1, 0
        while time.time() - t0 < minutes * 60:
            if voices and time.time() - heard > 5:
                heard = time.time()
                try: post("/api/listening", {"on": True})
                except Exception: pass
            cur = A("A.cur ? {t: A.cur.t, age: A.cur.age_name, paused: A.S.paused, why: A.S.why, names: Object.fromEntries(A.cur.bots.map(b => [b.id, b.name])), at: Object.fromEntries(A.cur.bots.map(b => [b.id, [b.x, b.y]]))} : null")
            if not cur:
                pg.wait_for_timeout(500); continue
            minute = int((time.time() - t0) // 60)
            if minute != last_min and minute % 4 == 0:
                last_min = minute
                print(f"  {stamp()}  day {cur['t'] // 1440 + 1}, {cur['t'] % 1440 // 60:02d}:{cur['t'] % 60:02d}, a {cur['age']}" + (f" | waiting: {cur['why']}" if cur["paused"] else ""), flush=True)
                if minute % 8 == 0:
                    W(f"w.flyTo({cx}, {cy}, 1.0)"); pg.wait_for_timeout(1300)
                    shots += 1; pg.screenshot(path=f"{out}/making-{shots:02d}-town.png")
            for e in get(f"/api/events?from={seen + 1}&kinds={WATCH}&limit=400")["events"]:
                seen = max(seen, e["t"])
                n = lambda bid: cur["names"].get(bid, bid)
                when = f"day {e['t'] // 1440 + 1} {e['t'] % 1440 // 60:02d}:{e['t'] % 60:02d}"
                k = e["k"]
                if k == "made":
                    what = (e["tier"] + " " if e.get("tier") else "") + e["what"]
                    print(f"  {stamp()}  {when}  {n(e['bot'])} made {what}" + (f" for {n(e['for'])}" if e.get("for") else "") + (" (the town's first)" if e.get("first") else ""), flush=True)
                    if what not in firsts and e["bot"] in cur["at"] and len(firsts) < 12:
                        firsts.add(what)
                        x, y = cur["at"][e["bot"]]
                        W(f"w.flyTo({x}, {y}, 1.6)"); pg.wait_for_timeout(1500)
                        shots += 1; pg.screenshot(path=f"{out}/making-{shots:02d}-{what.replace(' ', '-')}.png")
                elif k == "gave": print(f"  {stamp()}  {when}  {n(e['bot'])} gave {n(e['to'])} the {e['what']}", flush=True)
                elif k == "broke": print(f"  {stamp()}  {when}  {n(e['bot'])}'s {e['tier']} {e['tool']} broke", flush=True)
                elif k == "skilled": print(f"  {stamp()}  {when}  {n(e['bot'])} is {e['level']} at {e['work']}", flush=True)
                elif k == "age": print(f"  {stamp()}  {when}  the town is a {e['name']} now ({e['people']} inhabitants, {e['stands']} things built)", flush=True)
                elif k == "paved": print(f"  {stamp()}  {when}  {n(e['bot'])} paved {e['n']} stretches ({e['all']} in all)", flush=True)
                elif k in ("site", "built"): print(f"  {stamp()}  {when}  {n(e['bot'])} {'marked out' if k == 'site' else 'finished'} a {e['kind']}", flush=True)
                elif k == "bell":
                    print(f"  {stamp()}  {when}  the bell", flush=True)
                    W(f"w.flyTo({e['pos'][0]}, {e['pos'][1]}, 1.45)")
                elif k == "assembly":
                    print(f"  {stamp()}  {when}  the assembly opens: {len(e['there'])} there, away: {', '.join(n(x) for x in e['away']) or 'nobody'}", flush=True)
                    pg.wait_for_timeout(900); shots += 1; pg.screenshot(path=f"{out}/making-{shots:02d}-assembly.png")
                elif k == "custom":
                    print(f"  {stamp()}  {when}  {n(e['bot'])} proposed “{e['text']}”: {e['yes']} for, {e['no']} against; kept: {e['kept']}", flush=True)
                    pg.wait_for_timeout(1500); shots += 1; pg.screenshot(path=f"{out}/making-{shots:02d}-count.png")
                elif k == "dispersed": print(f"  {stamp()}  {when}  they go home; came {len(e['there'])}, stayed away: {', '.join(n(x) for x in e['away']) or 'nobody'}", flush=True)
                elif k in ("born", "died"): print(f"  {stamp()}  {when}  {e['name']} {'was born' if k == 'born' else 'died of ' + e['why']}", flush=True)
            pg.wait_for_timeout(700)
        righted = A("(A.S.thoughts || {}).righted || {}")
        tiny = A("A.S.tiiny || {}")
        W(f"w.flyTo({cx}, {cy}, 1.0)"); pg.wait_for_timeout(1300)
        pg.screenshot(path=f"{out}/making-end.png")
        b.close()
    w = get("/api/world")
    frame = get("/api/frame?nodes=1")
    import sqlite3                                     # everything that happened, read from the world's own file (the page's route gives only so many at a time)
    db = sqlite3.connect(f"file:{data}/workshops.db?mode=ro", uri=True)
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events WHERE tick >= ? ORDER BY n", (start,))]
    db.close()
    names = {x["id"]: x["name"] for x in frame["bots"]}
    print(f"\n== {w['name']}: day {w['last'] // 1440 + 1}, {w['last'] % 1440 // 60:02d}h; {len(frame['bots'])} inhabitants; a {frame.get('age_name')}; {(w['last'] - start) / 60:.1f} world hours watched")
    made = collections.Counter((e["tier"] + " " if e.get("tier") else "") + e["what"] for e in ev if e["k"] == "made")
    print("   made:", dict(made))
    print("   given:", [(names.get(e["bot"]), e["what"], names.get(e["to"])) for e in ev if e["k"] == "gave"], "| broke:", [(names.get(e["bot"]), e["tier"], e["tool"]) for e in ev if e["k"] == "broke"])
    print("   who holds and wears what:")
    for x in frame["bots"]:
        print(f"     {x['name']:8} ({x['sex']}) tools {x.get('tools') or '-'} | wears {sorted(x.get('wear') or {}) or '-'}")
    town = get("/api/town")
    print("   trades:", {x["trade"]: (names.get(x["bot"]), x["level"], x["done"]) for x in town.get("trades") or []})
    ways = collections.Counter(x[2] for x in frame.get("ways") or [])
    print(f"   ways: trail {ways[1]} tiles, trodden deep {ways[2]}, paved {ways[3]}")
    chosen = collections.Counter(e["intent"].split(":")[0] + (":" + e["intent"].split(":")[1] if e["intent"].startswith(("gather:", "make:")) else "") for e in ev if e["k"] == "choose")
    print("   choices:", dict(chosen.most_common(24)))
    kinds = collections.Counter()
    for e in ev:
        if e["k"] == "choose" and e.get("odds", {}).get("kind"):
            top = max(e["odds"]["kind"], key=e["odds"]["kind"].get)
            kinds[top] += 1
    print("   the kind the decision model thought likeliest:", dict(kinds.most_common(14)))
    topics = collections.Counter(e.get("topic") for e in ev if e["k"] == "say" and e.get("topic"))
    print("   what the talks were about:", dict(topics.most_common(16)))
    for e in ev:
        if e["k"] == "say" and e.get("topic") in ("something made", "a broken tool", "a trade", "thanks"):
            t = e["t"]
            print(f"   [{e['topic']}]")
            for l in [x for x in ev if x["k"] == "say" and t <= x["t"] <= t + 40 and {x["bot"], x.get("to")} == {e["bot"], e.get("to")}][:5]:
                print(f"      {names.get(l['bot'])}: {l['text']}")
    print("   a wrong “he” or “she” put right:", righted)
    print("   the town's models:", {k: tiny.get(k) for k in ("chat_s", "decision_s", "chats", "decisions", "hour", "budget")})
    print("   page errors:", errs[:5] or "none")
finally:
    try: print("\nat work on the Tiiny just now:", dev.in_use(), flush=True)
    except Exception as e: print("(could not ask who is at work:", e, ")")
    srv.send_signal(signal.SIGINT)
    try: srv.wait(60)
    except Exception: srv.kill()
    time.sleep(3)
    after, _ = dev.running()
    print("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
    print("server log, last lines:\n" + "".join(open(f"{out}/making-server.log").readlines()[-6:]))
