"""A land of its own, more of it (8.4), in a browser with stand-in minds: a lakeside town grown six days, on a summer
evening. The four more kinds of place are known (the ruins of an old house, a waterfall, a cave, a lily pond) and
someone is out at each: looking round the old walls, in the pool under the waterfall, at the cave's mouth with a
torch, by the lily pond; the one at the ruins is the first ever and finds something its people left behind (a
notice, the place's card, the story). The evening light is golden, and the light of the hour is as it should be over
the day and the seasons (a winter's evening dark long before the town's night; deep night as it always was). The
older houses show their years (moss on the roof, damp at the foot of the walls, ivy), and each house its own shape;
a town from before 8.0 keeps its one house and no wear. The model sheet; on a phone too. No errors on the page. About
four minutes. usage: placescheck.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, minds, places, record, runner
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18885
os.makedirs(out, exist_ok=True)
data = f"{out}/worlds"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
checks = []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
def until(fn, secs, step=0.4):
    end = time.time() + secs
    while time.time() < end:
        try:
            got = fn()
            if got:
                return got
        except Exception:
            pass
        time.sleep(step)
    return None

# -- the town: six days of stand-in minds, to a summer evening; then the four places known, and someone out at each
rules = host.rules_for({"map": {"shape": "lakeside", "size": 64, "climate": "oak"}, "seed": 41, "bots": 10, "season": "summer"})
rec, s = record.Record.create(f"{data}/riverglen.db", 41, rules, "Riverglen")
town = runner.Town(rec, s, minds.Scripted(41))
D = rules["day"]
while s["tick"] < 5 * D + 20 * 60 + 40:
    town.turn()
t = s["tick"]
assert engine.clock(s, rules)["season"] == "summer", engine.clock(s, rules)
mine = {m["kind"]: m for m in s["marks"].values() if m["kind"] in places.KINDS}
assert {"ruins", "pond"} <= set(mine), mine
ids = sorted(s["bots"], key=lambda k: int(k[1:]))
for i, (kind, m) in enumerate(sorted(mine.items())):
    if not m.get("found"):
        engine._find(s, rules, s["bots"][ids[i]], m, [])
        m["found"]["t"] = t - 300
mine.get("waterfall", {}).update(name="Silverfall") if "waterfall" in mine else None
mine["ruins"].pop("relic", None)
out_at, w = {}, s["size"][0]
for i, (kind, m) in enumerate(sorted(mine.items())):        # one out at each: at the place already, the outing nearly over at the ruins
    b = s["bots"][ids[i + 2]]
    b.update(pos=list(m["pos"]), hunger=8.0, energy=80.0, task={"kind": "outing", "arg": m["id"], "path": [], "left": 50 if kind == "ruins" else 400, "wait": 0, "spot": list(m["pos"])})
    if kind == "waterfall":
        b["task"]["swim"] = True
    b.setdefault("been", {}).pop(m["id"], None)
    out_at[kind] = b["id"]
old = sorted((b for b in s["buildings"].values() if b["done"] and b["kind"] in ("house", "shelter", "store", "workshop", "weaver", "smithy")), key=lambda b: b["id"])
for b in old[: max(2, len(old) // 2)]:            # half of them have stood a month and more (since the last hand was laid on them)
    b["touched"] = t - 40 * D
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(t),))
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
rec._snapshot(s)
rec.set_setting("minds", "stand-in"); rec.set_setting("pace", 0.5); rec.set_setting("quick", False)
names = {k: b["name"] for k, b in s["bots"].items()}
where = {k: {"id": m["id"], "pos": m["pos"], "face": m.get("face")} for k, m in mine.items()}
center = list(s["center"])
rec.close()
print("ready: day", t // D + 1, "| places:", {k: v["pos"] for k, v in where.items()}, "| out at them:", out_at, "| old buildings:", len(old[: max(2, len(old) // 2)]), flush=True)

fake = FakeTiiny(running=())
cfg = fake.config(out)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "riverglen", "--port", str(PORT), "--data", data, "--tiiny-config", cfg, "--no-browser"],
                       stdout=open(f"{out}/server.log", "w"), stderr=subprocess.STDOUT)
try:
    until(lambda: get("/api/world"), 30)
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or "/usr/lib64/chromium-browser/headless_shell", args=["--no-sandbox"])
        errors = []
        pg = br.new_page(viewport={"width": 1280, "height": 800})
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        until(lambda: W("w.shown.places && w.shown.places.length >= 0 && w.shown.light"), 20)
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        light = W("w.shown.light")
        check("a summer evening: the light is golden, not yet dark", light and light["kind"] == "dusk" and light["warm"] > 0.3 and light["dark"] == 0, light)
        curve = pg.evaluate("""import('/static/js/weather.js').then(w => { const W = {night: [1320, 360]}, at = (h, s) => w.lightOf(h * 60, s, W);
            return {deep: ['spring', 'summer', 'autumn', 'winter'].map(s => at(23.5, s).dark), dawn: at(6.3, 'summer'), noon: at(13, 'winter'), winterEve: at(21.5, 'winter').dark, summerEve: at(21.5, 'summer').dark,
                    early: at(4.5, 'autumn').dark}; })""")
        check("the light of the hour: deep night as always, a pink dawn, a winter's evening dark long before the town's night",
              curve["deep"] == [1, 1, 1, 1] and curve["early"] == 1 and curve["dawn"]["kind"] == "dawn" and curve["dawn"]["warm"] > 0.5 and curve["noon"]["dark"] == 0 and curve["noon"]["warm"] == 0
              and curve["winterEve"] > 0.5 and curve["summerEve"] == 0, curve)
        pg.screenshot(path=f"{out}/1-evening.png")
        poses = W("w.shown.poses")                                     # (at once: the one at the ruins is not there for long)
        got = {k: poses.get(b) for k, b in out_at.items()}
        want = {"ruins": "stand", "waterfall": "bathe", "cave": "stand", "pond": "sit"}
        check("out at them: looking round the old walls, in the pool under the waterfall, at the cave's mouth, by the lily pond", all(got[k] == want[k] for k in got), got)
        doing = pg.evaluate("(o) => import('/static/js/util.js').then(u => Object.fromEntries(Object.entries(o).map(([k, id]) => [k, u.doing(u.A.cur.by[id])[0]])))", out_at)
        check("and what each is doing is said in words", all(doing.get(k, "").startswith(v) for k, v in (("ruins", "looking round"), ("waterfall", "swimming under"), ("cave", "exploring"), ("pond", "sitting by")) if k in doing), doing)
        # each of the four, flown to
        shots = {}
        for kind in ("ruins", "waterfall", "cave", "pond"):
            if kind not in where:
                continue
            W(f"w.lookAt({{place: {json.dumps(where[kind]['id'])}}}, 1.9)"); pg.wait_for_timeout(2600)
            shots[kind] = until(lambda: where[kind]["id"] in (W("w.shown.places") or []), 6)
            if kind == "cave":                                   # (what someone holds is known of whoever is in sight)
                torch = until(lambda: W("w.shown.tools").get(out_at["cave"]) == "torch", 8)
            pg.screenshot(path=f"{out}/2-{kind}.png")
        check("the page shows each of the four where it lies", all(shots.values()) and len(shots) >= 3, shots)
        check("whoever is at the cave's mouth holds a torch", "cave" not in where or torch, W("w.shown.tools"))
        # the first to look round the ruins finds something
        note = until(lambda: next((n for n in pg.evaluate("[...document.querySelectorAll('.notice')].map(n => n.innerText)") if "old ruins" in n), None), 180)
        check("the first to look round the ruins finds something its people left behind: a notice", note and names[out_at["ruins"]] in note, note)
        pg.locator(".notice", has_text="old ruins").locator("button", has_text="Show me").first.click(); pg.wait_for_timeout(1500)
        card = until(lambda: pg.locator(".card.left").inner_text(), 8) or ""
        check("the ruins' card: what it is good for, and what was found there", "what was found there" in card.lower() and "Dressed stone" in card, card[:400])
        pg.screenshot(path=f"{out}/3-ruins-card.png", full_page=False)
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        if "waterfall" in where:
            pg.evaluate(f"import('/static/js/cards/place.js').then(c => c.openPlace({json.dumps(where['waterfall']['id'])}))"); pg.wait_for_timeout(1500)
            wcard = pg.locator(".card.left").inner_text()
            check("the waterfall's card, by its name, with its picture", "Silverfall" in wcard and pg.locator(".card.left canvas.place-pic").count() == 1, wcard[:300])
            pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        # the years on the buildings, and each house its own
        W(f"w.lookAt({{pos: {json.dumps(center)}}}, 1.5)"); pg.wait_for_timeout(3000)
        pg.screenshot(path=f"{out}/3-town.png")
        wear = W("w.shown.wear")
        kinds = {x for v in wear.values() for x in v}
        check("the older buildings show their years: moss on the roofs, damp at the foot of the walls", "roof moss" in kinds and "damp" in kinds, wear)
        gate = pg.evaluate("""Promise.all([import('/static/js/models.js'), import('/static/js/world.js')]).then(([m, w]) => {
            const g = document.createElement('canvas').getContext('2d'), b = {id: 'b9', kind: 'house', x: 0, y: 0, done: true, p: 1, level: 1, need: {}};
            return {old: m.drawWear(g, b, {world: null, age: 60}).length, oldShape: m.houseLook(b, {world: null}).classic === true,
                    mine: m.drawWear(g, b, {world: {roofs: ['#a4503c'], walls: ['#ddd']}, age: 60}).length, shapes: new Set(['b1', 'b2', 'b3', 'b4', 'b5', 'b6', 'b7', 'b8'].map(id => JSON.stringify(m.houseLook({id}, {world: {roofs: ['#a4503c']}})))).size}; })""")
        check("each house its own shape in a world of 8.0 on; a town from before keeps its one house, and no wear", gate["old"] == 0 and gate["oldShape"] and gate["mine"] > 0 and gate["shapes"] >= 5, gate)
        # the story
        pg.evaluate("import('/static/js/cards/story.js').then(s => s.openStory())"); pg.wait_for_timeout(1800)
        story = pg.locator(".card.right").inner_text() if pg.locator(".card.right").count() else ""
        check("the story tells of what was found in the ruins", "in the old ruins" in story, story[:300])
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        sh = br.new_page(viewport={"width": 1640, "height": 900})
        sh.on("pageerror", lambda e: errors.append("sheet: " + str(e)))
        sh.goto(f"http://127.0.0.1:{PORT}/static/sheet.html?z=2"); sh.wait_for_timeout(1500)
        hh = sh.evaluate("document.getElementById('sheet').getBoundingClientRect().height")
        sh.screenshot(path=f"{out}/4-sheet.png", full_page=True, clip={"x": 0, "y": hh - 330, "width": 1490, "height": 330})
        check("the model sheet draws the four, in their seasons", hh > 1000)
        sh.close()
        ph = br.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ph.on("pageerror", lambda e: errors.append("phone: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(2500)
        ph.keyboard.press("Escape")
        ph.evaluate(f"import('/static/js/cards/place.js').then(c => c.openPlace({json.dumps(where['ruins']['id'])}))"); ph.wait_for_timeout(1500)
        wide = ph.evaluate("document.documentElement.scrollWidth")
        check("on a phone: a place's card comes up and fits", ph.locator(".card.left").count() and wide <= 391, wide)
        ph.screenshot(path=f"{out}/5-phone.png")
        ph.close()
        check("no errors on the page", not errors, errors[:3])
        br.close()
finally:
    srv.terminate()
    try:
        srv.wait(timeout=15)
    except Exception:
        srv.kill()
    fake.close()
print(f"{sum(checks)} of {len(checks)} passed")
sys.exit(0 if all(checks) else 1)
