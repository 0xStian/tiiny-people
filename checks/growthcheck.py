"""A town that grows outward, watched in a real browser against a stand-in Tiiny: a world prepared as a town of the third
age, on a land with an island: houses in their three kinds (one being built, one being raised), a bridge half built,
a wall marked out with some of its parts standing, trails worn in and a stretch paved. Then it runs for a good day:
the bridge is finished, parts of the wall go up. Pictures of each, the cards, the story, a phone, the past.
Never touches a real device.   usage: growthcheck.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, record
from playwright.sync_api import sync_playwright
out = sys.argv[1]; PORT = 18812
os.makedirs(out, exist_ok=True)
fake = FakeTiiny(running=())
fake.vary = True
fake.lean = {"work": 16, "build": 6, "home": 6, "make": 2, "material": 2, "wood": 3, "stone": 4, "explore": 0.3, "idle": 0.2, "store": 0.4, "company": 0.6}
cfg = fake.config(out)
data = f"{out}/gw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
rules = host.rules_for({"classic": True, "bots": 12})
rec, state = record.Record.create(f"{data}/outward.db", 3, rules, "Outward")
cx, cy = state["center"]
w = state["size"][0]
t = state["tick"] = rules["day"] * 20 + 540                    # nine in the morning of the twenty-first day
state["age"] = 2
ids = sorted(state["bots"], key=lambda k: int(k[1:]))
def stand(kind, pos=None, **more):
    hid = f"h{state['next']}"; state["next"] += 1
    pos = pos or engine._site_for(state, rules, kind)
    state["buildings"][hid] = dict({"id": hid, "kind": kind, "pos": list(pos), "done": True, "progress": 9999.0, "by": ids[len(state["buildings"]) % len(ids)], "since": t - 3000, "name": "", "touched": t}, **more)
    engine._memo.clear()
    return state["buildings"][hid]
for kind in ("shelter", "store", "field", "workshop", "well", "meeting_place", "shelter", "field", "weaver", "kiln", "smithy"):
    b = stand(kind)
    if kind == "store":
        b["goods"] = {"food": 140, "wood": 150, "stone": 150, "bricks": 70, "reeds": 20, "cloth": 6, "iron": 4, "clay": 10, "ore": 6}
    if kind == "field":
        b.update(planted=t - 1000, grown=1500)
levels = rules["houses"]["levels"]
h1 = stand("house", owners=[ids[0]], level=1, by=ids[0])
h2 = stand("house", owners=[ids[1]], level=2, by=ids[1], up={"level": 3, "need": {"bricks": 0, "wood": 0}, "progress": levels[2]["work"] * 0.5, "work": levels[2]["work"], "by": ids[1], "since": t - 300, "touched": t})
h3 = stand("house", owners=[ids[2], ids[3]], level=3, by=ids[2])
h4 = stand("house", owners=[ids[4]], level=1, by=ids[4], done=False, progress=rules["buildings"]["house"]["work"] * 0.4, need={"wood": 0, "stone": 0})
site = engine._bridge_site(state, rules)
assert site and site["to"] == "island", site
bridge = stand("bridge", pos=site["foot"], done=False, progress=rules["bridges"]["work"] * len(site["span"]) * 0.55, need={"wood": 0, "stone": 0}, span=site["span"], far=site["far"], to=site["to"], saves=0,
               work=rules["bridges"]["work"] * len(site["span"]), by=ids[5])
for b, home in zip(ids, [h1["id"], h2["id"], h3["id"], h3["id"]] + [next(k for k, x in state["buildings"].items() if x["kind"] == "shelter")] * 3):
    state["bots"][b]["home"] = home
for i, b in enumerate(state["bots"].values()):
    b.update(hunger=8.0, energy=92.0, pack={"food": 3}, skill={["wood", "stone", "build", "farm", "fish"][i % 5]: 80, "build": 60}, tools={"hammer": ["stone", 60]})
dist, prev = engine.reach(state, rules, [cx, cy], far=True)
way = engine._way(state, prev, site["foot"])                     # the way from the middle to the bridge: trodden deep, and its first stretch paved
state["paved"] = {f"{x},{y}": 1 for x, y in way[:8] if not engine.building_at(state, x, y)}
east = [(cx + i, cy + 1) for i in range(1, 9)]                   # and a way eastwards, trodden deep
state["trails"] = {f"{x},{y}": 70 for x, y in east if state["rows"][y][x] != "~" and not engine.building_at(state, x, y)}
plan = engine._plan_wall(state, rules)
state["wall"] = dict(plan, t=t - 2000, by=ids[6], closed=False)
n = len(plan["parts"])
for q in plan["parts"][: n * 2 // 3]:
    q.update(done=True, progress=q["work"], need={r: 0 for r in q["need"]})
plan["parts"][n * 2 // 3].update(begun=True, need={r: 0 for r in plan["parts"][n * 2 // 3]["need"]}, progress=plan["parts"][n * 2 // 3]["work"] * 0.5)
state["ways_v"] = 5
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(t),))
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
rec._snapshot(state)
rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.3)
rec.close()
print(f"prepared: {len(state['buildings'])} buildings, wall of {n} parts ({n * 2 // 3} stand), bridge of {len(site['span'])} tiles from {site['foot']}, island at {site['far']}", flush=True)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "outward", "--port", str(PORT), "--pace", "0.3", "--data", data, "--tiiny-config", cfg],
                       stdout=open(f"{out}/growth-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="POST")))
checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    fr = get("/api/frame?nodes=1")
    B = {x["id"]: x for x in fr["buildings"]}
    check("frames say what age the town is, and carry houses with their owners and kinds", fr["age_name"] == "town" and B[h3["id"]]["level"] == 3 and B[h3["id"]]["owners"] == [ids[2], ids[3]] and B[h2["id"]]["up"]["level"] == 3,
          str((fr.get("age_name"), B[h3["id"]], B[h2["id"]])))
    check("a bridge comes with the tiles it spans and what it takes", B[bridge["id"]]["span"] == site["span"] and B[bridge["id"]]["cost"] == {"wood": 6 * len(site["span"]), "stone": 2 * len(site["span"])}, str(B[bridge["id"]]))
    check("the wall comes with the land: every part, which stand, and which is rising", len(fr["wall"]["parts"]) == n and sum(q["done"] for q in fr["wall"]["parts"]) == n * 2 // 3 and fr["walling"][0][0] == n * 2 // 3, str(fr.get("walling")))
    check("and the ways: a trodden trail, a paved stretch", {x[2] for x in fr["ways"]} >= {2, 3}, str(fr["ways"][:5]))
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        emit = lambda name, arg: pg.evaluate("([n, a]) => import('/static/js/util.js').then(m => m.bus.emit(n, a))", [name, arg])
        fly = lambda x, y, z: (pg.evaluate("([x, y, z]) => import('/static/js/world.js').then(w => w.flyTo(x, y, z))", [x, y, z]), pg.wait_for_timeout(1600))
        post("/api/pace", {"pace": 4.0})                           # slowly, for the pictures
        badge = pg.inner_text("#badge")
        check("the badge says what the town has become", "town" in badge.split("Day")[0], badge)
        fly(cx, cy, 0.62); pg.screenshot(path=f"{out}/growth-1-town.png")
        fly(cx, cy, 1.0); pg.screenshot(path=f"{out}/growth-2-middle.png")
        hx, hy = h3["pos"]; fly(hx, hy, 1.9); pg.screenshot(path=f"{out}/growth-3-houses.png")
        bx, by = site["span"][len(site["span"]) // 2]; fly(bx, by, 1.7); pg.screenshot(path=f"{out}/growth-4-bridge.png")
        gate = next(q for q in plan["parts"] if q["kind"] == "gate" and q["done"]) if any(q["kind"] == "gate" and q["done"] for q in plan["parts"]) else plan["parts"][0]
        gx, gy = gate["tiles"][0]; fly(gx, gy, 1.7); pg.screenshot(path=f"{out}/growth-5-gate.png")
        rx, ry = plan["parts"][n * 2 // 3]["tiles"][0]; fly(rx, ry, 1.7); pg.screenshot(path=f"{out}/growth-6-rising.png")
        px, py = way[4]; fly(px, py, 1.9); pg.screenshot(path=f"{out}/growth-7-paved.png")
        # a stone road, drawn alone on a plain ground and measured: nothing of it may lie outside the band it is, and none of it may be dark
        # (its joints were once strokes longer than the road is wide, drawn twice a hair apart: "weird black lines going across them")
        road = pg.evaluate("""() => Promise.all([import('/static/js/models.js'), import('/static/js/iso.js')]).then(([m, iso]) => {
          const out = [];
          for (const to of [[3, 3, 0, 0], [0, 0, 3, 3], [3, 0, 3, 0], [3, 3, 3, 3], [0, 3, 0, 0], [0, 0, 0, 0]]) {
            const c = document.createElement('canvas'); c.width = 240; c.height = 160;
            const g = c.getContext('2d'); g.fillStyle = 'rgb(0,200,0)'; g.fillRect(0, 0, 240, 160); g.setTransform(1, 0, 0, 1, 120, 80);
            m.drawWay(g, 0, 0, 3, to);
            const d = g.getImageData(0, 0, 240, 160).data, hw = iso.TW / 2, hh = iso.TH / 2, lone = !to.some(Boolean), h = (lone ? 0.24 : 0.16) + 0.05;
            let outside = 0, dark = 255, drawn = 0;
            for (let y = 0; y < 160; y++) for (let x = 0; x < 240; x++) {
              const i = 4 * (y * 240 + x), r = d[i], gr = d[i + 1], b = d[i + 2];
              if (r === 0 && gr === 200 && b === 0) continue;
              drawn++;
              const px = x + 0.5 - 120, py = y + 0.5 - 80, u = (px / hw + py / hh) / 2, v = (py / hh - px / hw) / 2;       // where on the tile it lies
              const arm = (a, b, on) => Math.abs(b) <= h && (on ? a >= -h && a <= 0.57 : false);
              const inside = (Math.abs(u) <= h && Math.abs(v) <= h) || arm(u, v, to[0]) || arm(-u, v, to[1]) || arm(v, u, to[2]) || arm(-v, u, to[3]);
              if (!inside) outside++;
              dark = Math.min(dark, 0.3 * r + 0.59 * gr + 0.11 * b);
            }
            out.push([to.join(''), drawn, outside, Math.round(dark)]);
          }
          return out;
        })""")
        check("a stone road keeps to its own width, and its joints are no dark lines across it", all(n > 60 and stray == 0 and dark >= 108 for _, n, stray, dark in road), str(road))
        shown = W("({wall: w.theWall() ? w.theWall().parts.filter(q => q.done).length : -1})")
        check("the page has the wall", shown["wall"] == n * 2 // 3, str(shown))
        # the cards
        emit("pick", {"building": h3["id"]}); pg.wait_for_timeout(1500)
        card = pg.inner_text(".card.left")
        names = [state["bots"][i]["name"] for i in ids]
        pg.screenshot(path=f"{out}/growth-8-house-card.png")
        check("a house's card says whose it is and how fine", f"{names[2]} and {names[3]}’s house" in card and "two floors" in card and "as fine as a house gets" in card and "of 4 beds" in card.lower(), card[:500])
        emit("pick", {"building": h2["id"]}); pg.wait_for_timeout(1500)
        card = pg.inner_text(".card.left")
        check("one that is being raised says to what, and how far", "BEING RAISED" in card.upper() and "two floors" in card.lower() and "% done" in card, card[:500])
        emit("pick", {"building": bridge["id"]}); pg.wait_for_timeout(1500)
        card = pg.inner_text(".card.left")
        pg.screenshot(path=f"{out}/growth-9-bridge-card.png")
        check("the bridge's card says how far it reaches and where to", "bridge" in card.lower() and f"{len(site['span'])} tile" in card and "nobody could reach on foot" in card and "% built" in card, card[:500])
        pg.keyboard.press("Escape")
        pg.click("#dock .btn[data-card='town']"); pg.wait_for_timeout(1800)
        tw = pg.inner_text(".card.right")
        pg.screenshot(path=f"{out}/growth-10-town-card.png")
        check("the town's card: what it is and what it needs to be a city, the wall and how far it is, the houses by their owners",
              "Outward is a town." in tw and "To be a city it still needs" in tw and "a closed wall round it" in tw and "The town wall, being built" in tw and f"{n * 2 // 3} of its {n} parts stand" in tw
              and f"{names[0]}’s house" in tw and "a timber house" in tw and "paved with stone" in tw and "undefined" not in tw and "null" not in tw, tw[:900])
        me = ids[2]
        emit("pick", {"bot": me}); pg.wait_for_timeout(1500)
        pg.click(".card.left .tab:nth-child(1)"); pg.wait_for_timeout(800)
        about = pg.inner_text(".card.left")
        check("an owner's card says that it has a house of its own, and with whom", "Has a house of" in about and f"together with {names[3]}" in about and "two floors" in about, about[-400:])
        pg.keyboard.press("Escape")
        # let it run: the bridge gets finished, the wall grows
        post("/api/pace", {"pace": 0.05})
        t0, seen = time.time(), {}
        while time.time() - t0 < 240 and not (seen.get("bridge") and seen.get("part")):
            for e in get(f"/api/events?from={t}&kinds=built,wall,raised&limit=400")["events"]:
                if e["k"] == "built" and e["kind"] == "bridge": seen["bridge"] = e
                if e["k"] == "built" and e["kind"] == "house": seen["house"] = e
                if e["k"] == "wall" and e["what"] == "part": seen["part"] = e
                if e["k"] == "raised": seen["raised"] = e
            time.sleep(1)
        post("/api/pace", {"pace": 2.0}); pg.wait_for_timeout(2500)
        check("in a day or two of work the bridge is finished", bool(seen.get("bridge")), str(list(seen)))
        check("and more of the wall stands", bool(seen.get("part")) and seen["part"]["done"] > n * 2 // 3, str(seen.get("part")))
        print("  also seen:", {k: (v.get("level"), v.get("owners")) for k, v in seen.items() if k in ("raised", "house")})
        fr2 = get("/api/frame?nodes=1")
        fly(bx, by, 1.7); pg.screenshot(path=f"{out}/growth-11-bridge-done.png")
        shown = W("({wall: w.theWall().parts.filter(q => q.done).length})")
        check("the page follows: the wall it shows has grown", shown["wall"] == sum(q["done"] for q in fr2["wall"]["parts"]) > n * 2 // 3, f"{shown} {sum(q['done'] for q in fr2['wall']['parts'])}")
        fly(cx, cy, 0.62); pg.screenshot(path=f"{out}/growth-12-town-later.png")
        pg.click("#dock .btn[data-card='story']"); pg.wait_for_timeout(1500)
        pg.locator(".card.right .filters .btn", has_text="Building").click(); pg.wait_for_timeout(1200)
        st = pg.inner_text(".card.right")
        pg.screenshot(path=f"{out}/growth-13-story.png")
        told = [e for e in get(f"/api/events?from={t}&kinds=wall&limit=400")["events"] if e.get("kind") in ("gate", "tower") or e.get("done", 0) % 4 == 0 or e.get("closed")]
        check("the story tells of the bridge, and of the wall where a gate, a tower or every fourth part is done", "finished the bridge: the land beyond the water can be reached now" in st and ("of the town wall" in st or "wall is closed" in st or not told)
              and "undefined" not in st and "null" not in st, st[:700])
        pins = get("/api/pins")
        check("the ribbon marks the bridge", any(p[1] == "built" for p in pins.get("pins", pins) if isinstance(p, list)), str(pins)[:200])
        # the past shows the wall as it stood then
        emit("seek", t + 5); pg.wait_for_timeout(3000)
        back = W("({wall: w.theWall() ? w.theWall().parts.filter(q => q.done).length : -1})")
        fly(bx, by, 1.7); pg.screenshot(path=f"{out}/growth-14-past.png")
        check("looked at later, the past has the wall and the bridge as they were then", back["wall"] == n * 2 // 3 and A(f"A.cur.buildings.find(b => b.id === '{bridge['id']}').done") is False, str(back))
        pg.close()
        ctx2 = b.new_context(viewport={"width": 390, "height": 780}, device_scale_factor=2)
        ph = ctx2.new_page()
        ph.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(2200)
        ph.evaluate("([x, y]) => import('/static/js/world.js').then(w => w.flyTo(x, y, 0.9))", [cx, cy]); ph.wait_for_timeout(1500)
        ph.click("#dock .btn[data-card='town']"); ph.wait_for_timeout(1500)
        ph.screenshot(path=f"{out}/growth-15-phone.png")
        check("on a phone nothing sticks out sideways", ph.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
        b.close()
    check("no errors on the page", not errs, "; ".join(errs[:4]))
finally:
    srv.terminate()
    try: srv.wait(10)
    except Exception: srv.kill()
    fake.close()
    print("server log, last lines:\n" + "".join(open(f"{out}/growth-server.log").readlines()[-4:]))
print(f"{sum(checks)} of {len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
