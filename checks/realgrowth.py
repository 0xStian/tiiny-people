"""A town on the real Tiiny that is ready to grow outward (a world prepared for it: a town of the third age by what
stands and by its goods, on a land with an island, but with no house, no bridge and no wall yet), with its page open,
watched for what the models make of it: houses marked out, built and raised, the bridge, the wall marked out and its
parts, trails and paving, the assemblies. At the end: who lives where, how far the wall is, what was chosen how often
(and how often it was a walk to the store), what the plans and talks were about.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realgrowth.py OUT MINUTES [voices]"""
import json, os, signal, subprocess, sys, time, urllib.request, shutil, collections
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
from town import engine, host, record, tiiny
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2]); voices = "voices" in sys.argv[3:]; PORT = 18826
os.makedirs(out, exist_ok=True)
CFG = os.environ.get("TIINY_CONFIG")                   # (a stand-in's, to try the script itself)
dev = tiiny.Device(CFG or tiiny.CONFIG)
PACE = os.environ.get("TOWN_PACE", "0.5")
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| others at work:", busy, flush=True)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
data = f"{out}/tw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
rules = host.rules_for({"classic": True, "bots": 10, "season": "summer"})
rec, state = record.Record.create(f"{data}/outward.db", 3, rules, "Outward")
cx, cy = state["center"]
t = state["tick"] = rules["day"] * 9 + 420                   # seven in the morning of the tenth day
ids = sorted(state["bots"], key=lambda k: int(k[1:]))
def stand(kind, **more):
    hid = f"h{state['next']}"; state["next"] += 1
    state["buildings"][hid] = dict({"id": hid, "kind": kind, "pos": engine._site_for(state, rules, kind), "done": True, "progress": 9999.0, "by": ids[len(state["buildings"]) % len(ids)], "since": t - 4000, "name": "", "touched": t}, **more)
    engine._memo.clear()
    return state["buildings"][hid]
for kind in ("shelter", "store", "field", "workshop", "well", "meeting_place", "shelter", "field", "weaver", "kiln", "smithy", "shelter", "field"):
    b = stand(kind)
    if kind == "store":
        b["goods"] = {"food": 110, "wood": 130, "stone": 140, "bricks": 60, "reeds": 16, "cloth": 6, "iron": 4, "clay": 8, "ore": 6}
    if kind == "field":
        b.update(planted=t - 2000, grown=2400)
shelters = [k for k, b in state["buildings"].items() if b["kind"] == "shelter"]
for i, b in enumerate(state["bots"].values()):
    b.update(hunger=10.0, energy=92.0, pack={"food": 3}, home=shelters[i // 3] if i < 9 else None)
    b["skill"] = {["wood", "stone", "build", "farm", "fish"][i % 5]: 60, "build": 40}
    b["tools"] = {"hammer": ["stone", 70]}
state["age"] = 2                                             # a town by what stands (it would need twelve inhabitants: it is given, to see what a town does)
site = engine._bridge_site(state, rules)
print("prepared:", len(state["buildings"]), "buildings; a place for a bridge:", site and (site["to"], len(site["span"]), site["foot"]), flush=True)
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(state["tick"]),))
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(state["tick"]),))
rec._snapshot(state)
rec.set_setting("minds", "tiiny"); rec.set_setting("pace", float(PACE))
rec.close()
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "outward", "--port", str(PORT), "--pace", PACE, "--data", data, "--no-browser"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/making-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=30))
def post(p, body):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"})
    return json.load(urllib.request.urlopen(req, timeout=30))
errs, shots, seen, firsts = [], 0, 0, set()
WATCH = "age,paved,bell,assembly,custom,dispersed,built,site,born,died,raising,raised,moved,heir,wall,abandoned,named"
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
                    shots += 1; pg.screenshot(path=f"{out}/growth-{shots:02d}-town.png")
            for e in get(f"/api/events?from={seen + 1}&kinds={WATCH}&limit=400")["events"]:
                seen = max(seen, e["t"])
                n = lambda bid: cur["names"].get(bid, bid)
                when = f"day {e['t'] // 1440 + 1} {e['t'] % 1440 // 60:02d}:{e['t'] % 60:02d}"
                k = e["k"]
                if k == "wall":
                    what = "marked out the town's wall: " + f"{e['parts']} parts, {e['gates']} gates, {e['towers']} towers" if e["what"] == "planned" else ("closed the wall" if e.get("closed") else f"finished a {'stretch' if e['kind'] == 'wall' else e['kind']} of the wall") + f" ({e.get('done')} of {e.get('of')})"
                    print(f"  {stamp()}  {when}  {n(e['bot'])} {what}", flush=True)
                    if e["what"] == "planned" or e.get("closed") or e["kind"] != "wall" or e["done"] % 3 == 0:
                        W(f"w.flyTo({e['pos'][0]}, {e['pos'][1]}, 1.3)"); pg.wait_for_timeout(1700)
                        shots += 1; pg.screenshot(path=f"{out}/growth-{shots:02d}-wall.png")
                elif k in ("raising", "raised", "moved", "heir"):
                    print(f"  {stamp()}  {when}  {n(e['bot'])}: {k}" + (f" to {e.get('level')}" if e.get("level") else ""), flush=True)
                    if k == "raised":
                        W(f"w.flyTo({e['pos'][0]}, {e['pos'][1]}, 1.7)"); pg.wait_for_timeout(1700)
                        shots += 1; pg.screenshot(path=f"{out}/growth-{shots:02d}-raised.png")
                elif k == "named": print(f"  {stamp()}  {when}  {n(e['bot'])} called the {e['kind']} “{e['name']}”", flush=True)
                elif k == "abandoned": print(f"  {stamp()}  {when}  given up: {e['kind']}" + (" (its raising)" if e.get("raising") else ""), flush=True)
                elif k == "age": print(f"  {stamp()}  {when}  the town is a {e['name']} now ({e['people']} inhabitants, {e['stands']} things built)", flush=True)
                elif k == "paved": print(f"  {stamp()}  {when}  {n(e['bot'])} paved {e['n']} stretches ({e['all']} in all)", flush=True)
                elif k in ("site", "built"):
                    print(f"  {stamp()}  {when}  {n(e['bot'])} {'marked out' if k == 'site' else 'finished'} a {e['kind']}" + (f" ({e.get('span')} tiles, to the {e.get('to')})" if e["kind"] == "bridge" else ""), flush=True)
                    if e["kind"] in ("house", "bridge"):
                        W(f"w.flyTo({e['pos'][0]}, {e['pos'][1]}, 1.6)"); pg.wait_for_timeout(1700)
                        shots += 1; pg.screenshot(path=f"{out}/growth-{shots:02d}-{e['kind']}-{'site' if k == 'site' else 'built'}.png")
                elif k == "bell":
                    print(f"  {stamp()}  {when}  the bell", flush=True)
                    W(f"w.flyTo({e['pos'][0]}, {e['pos'][1]}, 1.45)")
                elif k == "assembly":
                    print(f"  {stamp()}  {when}  the assembly opens: {len(e['there'])} there, away: {', '.join(n(x) for x in e['away']) or 'nobody'}", flush=True)
                    pg.wait_for_timeout(900); shots += 1; pg.screenshot(path=f"{out}/growth-{shots:02d}-assembly.png")
                elif k == "custom":
                    print(f"  {stamp()}  {when}  {n(e['bot'])} proposed “{e['text']}”: {e['yes']} for, {e['no']} against; kept: {e['kept']}", flush=True)
                    pg.wait_for_timeout(1500); shots += 1; pg.screenshot(path=f"{out}/growth-{shots:02d}-count.png")
                elif k == "dispersed": print(f"  {stamp()}  {when}  they go home; came {len(e['there'])}, stayed away: {', '.join(n(x) for x in e['away']) or 'nobody'}", flush=True)
                elif k in ("born", "died"): print(f"  {stamp()}  {when}  {e['name']} {'was born' if k == 'born' else 'died of ' + e['why']}", flush=True)
            pg.wait_for_timeout(700)
        righted = A("(A.S.thoughts || {}).righted || {}")
        tiny = A("A.S.tiiny || {}")
        W(f"w.flyTo({cx}, {cy}, 1.0)"); pg.wait_for_timeout(1300)
        pg.screenshot(path=f"{out}/growth-end.png")
        W(f"w.flyTo({cx}, {cy}, 0.6)"); pg.wait_for_timeout(1800)
        pg.screenshot(path=f"{out}/growth-end-wide.png")
        b.close()
    w = get("/api/world")
    frame = get("/api/frame?nodes=1")
    import sqlite3                                     # everything that happened, read from the world's own file (the page's route gives only so many at a time)
    db = sqlite3.connect(f"file:{data}/outward.db?mode=ro", uri=True)
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events WHERE tick >= ? ORDER BY n", (start,))]
    db.close()
    names = {x["id"]: x["name"] for x in frame["bots"]}
    print(f"\n== {w['name']}: day {w['last'] // 1440 + 1}, {w['last'] % 1440 // 60:02d}h; {len(frame['bots'])} inhabitants; a {frame.get('age_name')}; {(w['last'] - start) / 60:.1f} world hours watched")
    B = {x["id"]: x for x in frame["buildings"]}
    print("   houses:", [(", ".join(names.get(o, o) for o in x.get("owners") or []) or "nobody", "level", x.get("level"), "done" if x["done"] else f"{int(x['p'] * 100)}%", ("raising " + str(int(x["up"]["p"] * 100)) + "%") if x.get("up") else "") for x in frame["buildings"] if x["kind"] == "house"])
    print("   bridges:", [(len(x.get("span") or []), "done" if x["done"] else f"{int(x['p'] * 100)}%", x.get("need")) for x in frame["buildings"] if x["kind"] == "bridge"])
    wall = frame.get("wall")
    print("   wall:", (sum(1 for q in wall["parts"] if q["done"]), len(wall["parts"]), wall["closed"], frame.get("walling")) if wall else None)
    print("   who lives where:", {x["name"]: (B.get(x["home"], {}).get("kind") if x["home"] else None) for x in frame["bots"]})
    ways = collections.Counter(x[2] for x in frame.get("ways") or [])
    print(f"   ways: trail {ways[1]} tiles, trodden deep {ways[2]}, paved {ways[3]}")
    chosen = collections.Counter(e["intent"].split(":")[0] + (":" + e["intent"].split(":")[1] if e["intent"].startswith(("gather:", "build:")) else "") for e in ev if e["k"] == "choose")
    total = sum(chosen.values())
    print(f"   choices: {total}:", dict(chosen.most_common(30)))
    print(f"   of them walks to the store: bring {chosen['store']}, fetch {chosen['take']} = {100 * (chosen['store'] + chosen['take']) / max(1, total):.0f}% (it was 24% before the rule was changed)")
    kinds = collections.Counter()
    for e in ev:
        if e["k"] == "choose" and e.get("odds", {}).get("kind"):
            kinds[max(e["odds"]["kind"], key=e["odds"]["kind"].get)] += 1
    print("   the kind the decision model thought likeliest:", dict(kinds.most_common(16)))
    topics = collections.Counter(e.get("topic") for e in ev if e["k"] == "say" and e.get("topic"))
    print("   what the talks were about:", dict(topics.most_common(18)))
    plans = [e["text"] for e in ev if e["k"] == "plan"]
    about = [p for p in plans if any(x in p.lower() for x in ("house", "bridge", "wall", "tower", "gate", "island", "pave", "trail", "brick", "home"))]
    print(f"   plans: {len(plans)}; of them about a house, the bridge, the wall or the ways: {len(about)}")
    for p in about[:16]: print("     -", p[:180])
    said = [e for e in ev if e["k"] == "say" and not e.get("to")]
    for e in ev:
        if e["k"] in ("site",) and e["kind"] in ("house", "bridge") or (e["k"] == "wall" and e.get("what") == "planned"):
            words = next((x["text"] for x in said if x["bot"] == e["bot"] and 0 <= x["t"] - e["t"] <= 40), None)
            print(f"   {names.get(e['bot'])} marked out {'the wall' if e['k'] == 'wall' else 'a ' + e['kind']} and said: {words}")
    for e in ev:
        if e["k"] == "named": print(f"   {names.get(e['bot'])} called the {e['kind']} “{e['name']}”")
    for e in ev:
        if e["k"] == "say" and e.get("topic") in ("news", "something made"):
            t1 = e["t"]
            lines = [x for x in ev if x["k"] == "say" and t1 <= x["t"] <= t1 + 40 and {x["bot"], x.get("to")} == {e["bot"], e.get("to")}][:4]
            if e["topic"] == "something made" or any(x in " ".join(l["text"] for l in lines).lower() for x in ("house", "bridge", "wall", "town")):
                print(f"   [{e['topic']}] " + " / ".join(f"{names.get(l['bot'])}: {l['text']}" for l in lines))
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
