"""Something happens every day (8.2) in a browser, with stand-in minds: a new world grown to a summer's evening, and
then much at once, so that one evening shows it: a bear at the berry bushes, mice in the store, a stretch of forest a
storm felled, a blight on the bushes, a lost child, a wandering bard who sings by the fire, a star that falls in the
night, and a star-stone the town keeps by its fire. The notices for each; the bear, the mice, the felled trees, the
sick bushes, the star's streak and where it lies; the bard's lute and whoever sits to listen; the story's cards. On
a phone too. No errors on the page. About five minutes.
usage: talescheck.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, minds, record, runner, tales
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18877
os.makedirs(out, exist_ok=True)
data = f"{out}/worlds"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
checks = []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
def until(fn, secs, step=0.5):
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

# -- the world, grown to a summer's evening; then the evening's incidents
rules = host.rules_for({"map": {"shape": "lakeside", "size": 64, "climate": "oak"}, "seed": 41, "bots": 10, "season": "summer"})
rec, s = record.Record.create(f"{data}/taletown.db", 41, rules, "Taletown")
town = runner.Town(rec, s, minds.Scripted(41))
D = rules["day"]
while s["tick"] < 6 * D + 17 * 60:          # the seventh day, five in the afternoon
    town.turn()
s["tales"] = {"n": 0, "stir": [], "last": {}, "had": {}, "now": [], "asks": [], "treasures": []}       # (whatever the days brought so far: the evening starts afresh)
for b in s["buildings"].values():
    b.pop("mice", None)
for n in s["nodes"].values():
    n.pop("fallen", None); n.pop("blight", None)
for k in [k for k, q in (s.get("beasts") or {}).items() if q["kind"] in ("bear", "fox", "wolf")]:
    del s["beasts"][k]
store = tales._store(s)
if not store:
    raise SystemExit("no store by the seventh day: another seed")
store["goods"]["food"] = max(store["goods"].get("food", 0), 60)
cx, cy = s["center"]
ev = []
bard = tales.begin(s, rules, "bard", ev)
bard["at"] = s["tick"] + 1
kid = next((b for b in s["bots"].values() if engine.botlib.stage(b, s["tick"], rules) == "child"), None) or s["bots"]["b10"]
kid.update(born=s["tick"] - 20 * D, parents=kid.get("parents") or ["b1", "b2"], home=kid.get("home") or store["id"], hunger=5.0, energy=95.0, task=None)
lost = tales.begin(s, rules, "lost", ev)
if lost:
    lost.update(at=s["tick"] + 2, missed=s["tick"] + 150)
while not (s.get("guests") or {}).get(bard.get("bot", ""), {}).get("here"):        # the bard walks in from the edge of the land
    town.turn()
    if s["tick"] > 6 * D + 19 * 60:
        break
for kind in ("mice", "blight", "windfall"):
    inc = tales.begin(s, rules, kind, ev)
    if inc and kind != "windfall":
        inc["at"] = s["tick"] + (40 if kind == "mice" else 60)         # (once the page is open)
bushes = tales._bushes(s, rules, *rules["storyteller"]["kinds"]["bear"]["near"])
if len(bushes) < 3:
    for dx, dy in ((7, 2), (8, 3), (7, 4)):
        if s["rows"][cy + dy][cx + dx] not in ("~", ":"):
            s["nodes"][f"{cx + dx},{cy + dy}"] = {"kind": "berries", "stock": 6, "back": 0}
bear = tales.begin(s, rules, "bear", ev)
bear["at"] = s["tick"] + 30
night = next(s["tick"] + dt for dt in range(200, 600) if engine.clock(dict(s, tick=s["tick"] + dt), rules)["night"])
star = {"id": f"i{s['tales']['n'] + 1}", "kind": "star", "t": s["tick"], "day": 6, "stage": "due", "at": night + 5,
        "spot": tales._land_at(s, rules, 12, 20, s["center"], ("meadow", "soil")), "way": "north"}
s["tales"]["n"] += 1
s["tales"]["now"].append(star)                 # (whatever the sky: a star falls a little later this evening)
dist, _ = engine.reach(s, rules, s["center"], far=True)
s["tales"]["treasures"].append({"kind": "star", "pos": engine._beside(s, rules, dist, engine.hearth(s)) or list(s["center"]), "where": "fire", "by": "b1", "t": s["tick"] - D})
bard["sing"] = s["tick"] + 110
t = s["tick"]
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
rec._snapshot(s)
rec.set_setting("minds", "stand-in"); rec.set_setting("pace", 0.5); rec.set_setting("quick", False)
bard_id, kid_id, store_id, hearth = bard.get("bot"), kid["id"], store["id"], engine.hearth(s)
print("ready:", engine.clock(s, rules)["hour"], "h;", {"bard": bard_id, "here": s["guests"][bard_id]["here"], "lost": bool(lost), "under way": [(i["kind"], i["stage"]) for i in s["tales"]["now"]],
                                                       "felled": sum(1 for n in s["nodes"].values() if n.get("fallen")), "blighted": sum(1 for n in s["nodes"].values() if n.get("blight"))}, flush=True)
rec.close()

fake = FakeTiiny(running=())
cfg = fake.config(out)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "taletown", "--port", str(PORT), "--data", data, "--tiiny-config", cfg, "--no-browser"],
                       stdout=open(f"{out}/server.log", "w"), stderr=subprocess.STDOUT)
try:
    until(lambda: get("/api/world"), 30)
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or "/usr/lib64/chromium-browser/headless_shell", args=["--no-sandbox"])
        pg = br.new_page(viewport={"width": 1280, "height": 800})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(1200)
        pg.evaluate("""() => { window.__said = []; new MutationObserver(() => { for (const n of document.querySelectorAll('.notice')) if (!window.__said.includes(n.innerText)) window.__said.push(n.innerText); })
                              .observe(document.body, {subtree: true, childList: true}); }""")      # (every notice, while it shows: they come and go)
        said = lambda word: next((x for x in pg.evaluate("window.__said") if word in x), None)
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        came = until(lambda: said("A bear has come"), 60)
        check("a bear at the berry bushes: a notice says two together can drive it off", came and "Two or more" in came, came)
        shown = until(lambda: (lambda x: x if "bear" in x.get("beasts", {}).values() else None)(W("w.shown")), 30)
        check("the bear is drawn", shown, W("w.shown.beasts"))
        q = next((b for b in get("/api/frame").get("beasts", []) if b["kind"] == "bear"), None)
        if q:
            W(f"(w.flyTo({q['x']}, {q['y']}), w.zoomTo(1.1))"); pg.wait_for_timeout(1800); pg.screenshot(path=f"{out}/1-bear.png")
        mice = until(lambda: said("mice in the store"), 30)
        check("mice in the store: a notice", mice, pg.evaluate("window.__said")[-6:])
        W(f"(w.flyTo({cx}, {cy}), w.zoomTo(0.9))"); pg.wait_for_timeout(2200)
        tl = W("w.shown.tales")
        check("the mice are drawn at the store", store_id in (tl.get("mice") or []) or said("rid the store"), tl)
        check("the town keeps a star-stone by its fire: drawn", "star" in (tl.get("treasures") or []), tl)
        W(f"(w.flyTo({hearth[0]}, {hearth[1]}), w.zoomTo(1.15))"); pg.wait_for_timeout(1500)
        lute = until(lambda: W("w.shown.tools")[bard_id] == "lute" or None, 30)
        check("the bard waits by the fire with a lute", lute, W("w.shown.tools"))
        sitting = lambda: [b["id"] for b in get("/api/frame")["bots"] if b.get("task") == "listen" and not b.get("moving") and W("w.shown.poses").get(b["id"]) == "sit"]
        listening = until(sitting, 50)
        check("whoever comes to hear the bard sits by the fire", listening, [(b["id"], b.get("task")) for b in get("/api/frame")["bots"]])
        pg.screenshot(path=f"{out}/2-listening.png")
        sang = until(lambda: said("sings of the town"), 90)
        check("the bard sings: a notice says how many listen", sang and "listen" in sang, pg.evaluate("window.__said")[-6:])
        pg.screenshot(path=f"{out}/3-bard.png")
        tl = until(lambda: (lambda x: x if x.get("felled", 0) >= 4 and x.get("blighted", 0) >= 1 else None)(W("w.shown.tales")), 20) or W("w.shown.tales")
        check("the felled trees lie on the ground, and the sick bushes wither", tl.get("felled", 0) >= 4 and tl.get("blighted", 0) >= 1, tl)
        missing = until(lambda: said("has not come home"), 90)
        check("a lost child: the town misses it, and a notice says so", missing and "lost in the forest" in missing, pg.evaluate("window.__said")[-6:])
        sign = until(lambda: W("w.shown.signs")[kid_id] == "cloud" or None, 20) if missing else None
        check("the lost child is drawn alone and upset", sign, W(f"w.shown.signs['{kid_id}']") if missing else "")
        k = next((b for b in get("/api/frame")["bots"] if b["id"] == kid_id), None)
        if k:
            W(f"(w.flyTo({k['x']}, {k['y']}), w.zoomTo(1.2))"); pg.wait_for_timeout(1800); pg.screenshot(path=f"{out}/4-lost.png")
        W(f"(w.flyTo({star['spot'][0]}, {star['spot'][1]}), w.zoomTo(0.8))")
        fell = until(lambda: said("A star falls"), 200, step=0.2)
        check("a star falls in the night: a notice", fell, pg.evaluate("window.__said")[-6:])
        streak = until(lambda: W("w.shown.tales").get("streak") or None, 4, step=0.2)
        check("its streak is drawn across the sky", streak, W("w.shown.tales"))
        W(f"w.zoomTo(1.1)"); pg.wait_for_timeout(2200)
        lies = W("w.shown.tales")
        check("where it fell, it glows", "star:lies" in (lies.get("now") or []), lies)
        pg.screenshot(path=f"{out}/5-star.png")
        pg.evaluate("import('/static/js/cards/story.js').then(m => m.openStory())"); pg.wait_for_timeout(2600)
        story = pg.locator(".card").last.inner_text()
        check("the story tells the evening's incidents", "bear" in story and ("bard" in story or "sings" in story) and "star" in story, story[:700])
        pg.screenshot(path=f"{out}/6-story.png")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        ph = br.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ph.on("pageerror", lambda e: errors.append("phone: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(3000)
        ph.evaluate("import('/static/js/cards/story.js').then(m => m.openStory())"); ph.wait_for_timeout(2500)
        wide = ph.evaluate("document.documentElement.scrollWidth")
        check("the story with the incidents fits a phone", wide <= 391, wide)
        ph.screenshot(path=f"{out}/7-phone.png")
        ph.close()
        check("no errors on the page", not errors, errors[:3])
        print("notices:", json.dumps(pg.evaluate("window.__said"))[:1500])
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
