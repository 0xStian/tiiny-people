"""A town on the real Tiiny on a day with a lot of town life in it (a world prepared for it: the morning of the harvest
feast, one who died in the night and is buried at ten, a pair with a newborn the town hasn't seen, two with an old
grudge, one whose dream is about to come true; a village with a store full of wood and stone, so that houses can be
built), with its page open, watched through that day and the days after: the burial and what is said at the grave,
the feast, the assembly with the child and the two who have it out; and what the fixes of the last town did (houses
of their own, walks, the store).
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: reallife.py OUT MINUTES [voices]"""
import json, os, signal, subprocess, sys, time, urllib.request, shutil, collections
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, record, tiiny
from playwright.sync_api import sync_playwright
out, minutes = sys.argv[1], float(sys.argv[2]); voices = "voices" in sys.argv[3:]; PORT = 18828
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
rules = host.rules_for({"classic": True, "bots": 10, "season": "autumn"})
rules["feasts"]["peace"] = 0.0                                  # (the grudge is to come before the assembly, not to be let go at the feast)
rec, state = record.Record.create(f"{data}/harvest.db", 21, rules, "Harvest")
day, cx, cy = rules["day"], *state["center"]
t = state["tick"] = 2 * day + 575                               # the third day of autumn, 09:35: the harvest feast is today
ids = sorted(state["bots"], key=lambda k: int(k[1:]))
B = state["bots"]
def stand(kind, **more):
    hid = f"h{state['next']}"; state["next"] += 1
    state["buildings"][hid] = dict({"id": hid, "kind": kind, "pos": engine._site_for(state, rules, kind), "done": True, "progress": 9999.0, "by": ids[len(state["buildings"]) % len(ids)], "since": t - 2000, "name": "", "touched": t}, **more)
    engine._memo.clear()
    return state["buildings"][hid]
for kind in ("shelter", "store", "field", "workshop", "well", "meeting_place", "shelter", "shelter"):
    b = stand(kind)
    if kind == "store":
        b["goods"] = {"food": 110, "wood": 120, "stone": 80}
state["age"] = 1
shelters = [k for k, b in state["buildings"].items() if b["kind"] == "shelter"]
for i, b in enumerate(B.values()):
    b.update(hunger=12.0, energy=92.0, pack={"food": 3}, home=shelters[i // 3] if i < 9 else None, born=b["born"] - 0)
    for o in B:
        if o != b["id"]:
            b["bonds"][o] = {"k": 0.3, "l": 0.2}
she, he = B[ids[0]], B[ids[1]]                                   # a pair, and their newborn
she["sex"], he["sex"] = "she", "he"
she["pair"], he["pair"] = he["id"], she["id"]
kid = botlib.new_bot(engine.Rng(5), "b40", "Pip", list(she["pos"]), t - day, parents=sorted([she["id"], he["id"]]), food=2, others=B.values(), sex="she")
kid["home"], kid["byname"] = she["home"], botlib.byname(kid, {botlib.byname(o) for o in B.values()})
B["b40"] = kid
state["unshown"] = ["b40"]
sore, at = B[ids[3]], B[ids[4]]                                 # an old grudge
engine._grudge(state, sore, at, botlib.fill("{} took the last berries and left {him} none", sore, at["name"]))
sore["sore"][at["id"]][1] = t - 2 * day
dreamer, friend = B[ids[2]], B[ids[5]]                           # a dream about to come true: one friend to tell everything
dreamer["dream"] = botlib.DREAMS[6]
dreamer["bonds"][friend["id"]], friend["bonds"][dreamer["id"]] = {"k": 0.9, "l": 0.8}, {"k": 0.9, "l": 0.8}
dead = B.pop(ids[8])                                             # one died in the night
state["gone"][dead["id"]] = {"id": dead["id"], "name": dead["name"], "born": dead["born"], "died": 2 * day, "why": "old age", "parents": [], "hue": dead["hue"], "sex": dead.get("sex", "")}
for o in B.values():
    o["bonds"][dead["id"]] = {"k": 0.5, "l": 0.6 if o is friend else 0.3}
engine._bury(state, rules, [state["gone"][dead["id"]]], [])
state["nodes_v"] += 1
print(f"prepared: {dead['name']} died in the night; {she['name']} and {he['name']} have a newborn, Pip; {sore['name']} is sore at {at['name']}; {dreamer['name']} dreams of a friend ({friend['name']})", flush=True)
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(state["tick"]),))
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(state["tick"]),))
rec._snapshot(state)
rec.set_setting("minds", "tiiny"); rec.set_setting("pace", float(PACE))
rec.close()
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "harvest", "--port", str(PORT), "--pace", PACE, "--data", data, "--no-browser"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/making-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=30))
def post(p, body):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"})
    return json.load(urllib.request.urlopen(req, timeout=30))
errs, shots, seen, firsts = [], 0, 0, set()
WATCH = "age,paved,bell,assembly,custom,dispersed,built,site,born,died,raising,raised,moved,heir,wall,abandoned,named,funeral,feast,dream,pair,catch,say"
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
                    shots += 1; pg.screenshot(path=f"{out}/life-{shots:02d}-town.png")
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
                        shots += 1; pg.screenshot(path=f"{out}/life-{shots:02d}-wall.png")
                elif k in ("raising", "raised", "moved", "heir"):
                    print(f"  {stamp()}  {when}  {n(e['bot'])}: {k}" + (f" to {e.get('level')}" if e.get("level") else ""), flush=True)
                    if k == "raised":
                        W(f"w.flyTo({e['pos'][0]}, {e['pos'][1]}, 1.7)"); pg.wait_for_timeout(1700)
                        shots += 1; pg.screenshot(path=f"{out}/life-{shots:02d}-raised.png")
                elif k == "named": print(f"  {stamp()}  {when}  {n(e['bot'])} called the {e['kind']} “{e['name']}”", flush=True)
                elif k == "abandoned": print(f"  {stamp()}  {when}  given up: {e['kind']}" + (" (its raising)" if e.get("raising") else ""), flush=True)
                elif k == "age": print(f"  {stamp()}  {when}  the town is a {e['name']} now ({e['people']} inhabitants, {e['stands']} things built)", flush=True)
                elif k == "paved": print(f"  {stamp()}  {when}  {n(e['bot'])} paved {e['n']} stretches ({e['all']} in all)", flush=True)
                elif k in ("site", "built"):
                    print(f"  {stamp()}  {when}  {n(e['bot'])} {'marked out' if k == 'site' else 'finished'} a {e['kind']}" + (f" ({e.get('span')} tiles, to the {e.get('to')})" if e["kind"] == "bridge" else ""), flush=True)
                    if e["kind"] in ("house", "bridge"):
                        W(f"w.flyTo({e['pos'][0]}, {e['pos'][1]}, 1.6)"); pg.wait_for_timeout(1700)
                        shots += 1; pg.screenshot(path=f"{out}/life-{shots:02d}-{e['kind']}-{'site' if k == 'site' else 'built'}.png")
                elif k == "bell":
                    print(f"  {stamp()}  {when}  the bell" + (f" for {e.get('name') or ', '.join(e.get('names') or [])} ({e['kind']})" if e.get("kind") else ""), flush=True)
                    W(f"w.flyTo({e['pos'][0]}, {e['pos'][1]}, 1.45)")
                elif k in ("funeral", "feast"):
                    print(f"  {stamp()}  {when}  {'the burial of ' + ', '.join(e['names']) if k == 'funeral' else e['name']} begins: {len(e['there'])} there" + (f", {e['ate']} food eaten" if k == "feast" else ""), flush=True)
                    pg.wait_for_timeout(1500); shots += 1; pg.screenshot(path=f"{out}/life-{shots:02d}-{k}.png")
                elif k == "say" and e.get("to") == "all":
                    print(f"  {stamp()}  {when}     {n(e['bot'])} says to everyone: {e['text']}", flush=True)
                    if shots < 60: pg.wait_for_timeout(700); shots += 1; pg.screenshot(path=f"{out}/life-{shots:02d}-loud.png")
                elif k == "say": pass
                elif k == "dream": print(f"  {stamp()}  {when}  what {n(e['bot'])} longed for has come true: {e['dream']} ({e.get('how')})", flush=True)
                elif k == "pair": print(f"  {stamp()}  {when}  {n(e['bot'])} and {n(e['other'])} are a pair", flush=True)
                elif k == "catch": print(f"  {stamp()}  {when}  {n(e['bot'])} caught the biggest fish: {e['size']} cm", flush=True)
                elif k == "assembly":
                    print(f"  {stamp()}  {when}  the assembly opens: {len(e['there'])} there, away: {', '.join(n(x) for x in e['away']) or 'nobody'}" +
                          (f"; shown: {[x['name'] for x in e['shown']]}" if e.get("shown") else "") + (f"; called to have it out: {n(e['dispute']['a'])} and {n(e['dispute']['b'])} ({e['dispute']['why']}), to end {e['dispute']['ends']}" if e.get("dispute") else ""), flush=True)
                    pg.wait_for_timeout(900); shots += 1; pg.screenshot(path=f"{out}/life-{shots:02d}-assembly.png")
                elif k == "custom":
                    print(f"  {stamp()}  {when}  {n(e['bot'])} proposed “{e['text']}”: {e['yes']} for, {e['no']} against; kept: {e['kept']}", flush=True)
                    pg.wait_for_timeout(1500); shots += 1; pg.screenshot(path=f"{out}/life-{shots:02d}-count.png")
                elif k == "dispersed": print(f"  {stamp()}  {when}  they go home; came {len(e['there'])}, stayed away: {', '.join(n(x) for x in e['away']) or 'nobody'}" + (f"; the two: {e['dispute']['ends']}" if e.get("dispute") else ""), flush=True)
                elif k in ("born", "died"): print(f"  {stamp()}  {when}  {e['name']} {'was born' if k == 'born' else 'died of ' + e['why']}", flush=True)
            pg.wait_for_timeout(700)
        righted = A("(A.S.thoughts || {}).righted || {}")
        tiny = A("A.S.tiiny || {}")
        W(f"w.flyTo({cx}, {cy}, 1.0)"); pg.wait_for_timeout(1300)
        pg.screenshot(path=f"{out}/life-end.png")
        W(f"w.flyTo({cx}, {cy}, 0.6)"); pg.wait_for_timeout(1800)
        pg.screenshot(path=f"{out}/life-end-wide.png")
        b.close()
    w = get("/api/world")
    frame = get("/api/frame?nodes=1")
    import sqlite3                                     # everything that happened, read from the world's own file (the page's route gives only so many at a time)
    db = sqlite3.connect(f"file:{data}/harvest.db?mode=ro", uri=True)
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
    print(f"   of them walks to the store: bring {chosen['store']}, fetch {chosen['take']} = {100 * (chosen['store'] + chosen['take']) / max(1, total):.0f}% (24% before the rule, 5% in the last town); "
          f"walks to look around: {chosen['explore']} = {100 * chosen['explore'] / max(1, total):.0f}% (20% in the last town, before a walk was offered only now and then)")
    home = collections.Counter(e["intent"].split(":")[0] for e in ev if e["k"] == "choose" and (e["intent"] in ("build:house",) or e["intent"].startswith(("improve:", "move:")) or (e["intent"].startswith("help:") and (B.get(e["intent"][5:]) or {}).get("kind") == "house")))
    print("   choices for a house (mark one out, work on one, raise it, move in):", dict(home))
    feel = collections.Counter(x["mood"] for x in frame["bots"])
    print("   moods at the end:", dict(feel), "| pairs:", sorted({tuple(sorted((x["id"], x["pair"]))) for x in frame["bots"] if x.get("pair")}), "| dreams come true:", [names.get(x["id"]) for x in frame["bots"] if x.get("came_true") is not None])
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
