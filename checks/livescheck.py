"""Lives of their own (8.1) in a browser, with stand-in minds: a new world grown to a summer's evening, then made
ready. Someone lays the last strokes on the bench she or he had set a heart on: the notice, its name, the maker's card
(what was set and what came of it), the bench's own card, the story. Someone is offered ambitions this evening and
chooses one: the notice. Five spend their free time: fishing, swimming, singing, whittling, picking flowers: drawn so.
The works are drawn. On a phone too. No errors on the page. About four minutes.
usage: livescheck.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, lives, minds, record, runner
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18874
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

# -- the world, grown and made ready
rules = host.rules_for({"map": {"shape": "lakeside", "size": 64, "climate": "birch"}, "seed": 41, "bots": 10, "season": "summer"})
rec, s = record.Record.create(f"{data}/livetown.db", 41, rules, "Livetown")
town = runner.Town(rec, s, minds.Scripted(41))
while s["tick"] < 5 * rules["day"] + 17 * 60 + 50:      # the sixth day, ten to six in the evening, in summer
    town.turn()
t = s["tick"]
assert engine.clock(s, rules)["season"] == "summer"
free = [b for b in engine.grown(s, rules) if not (b.get("ambition") or {}).get("work")]
maker, chooser = free[0], free[1]
maker_name = maker["name"]
place = engine._places(s, rules, "bench", by=maker)[0]["pos"]
hid = f"h{s['next']}"
s["next"] += 1
work = rules["buildings"]["bench"]["work"]
s["buildings"][hid] = {"id": hid, "kind": "bench", "pos": list(place), "done": False, "progress": round(work * 0.85, 2), "by": maker["id"], "since": t - 600, "touched": t - 10,
                       "name": "", "need": {}, "owners": [maker["id"]]}
maker["ambition"] = {"kind": "bench", "t": t - 900, "work": hid, "text": lives.words(s, rules, "bench", maker), "words": "A bench by the water, where anyone may sit."}
maker.update(pos=list(place), task={"kind": "help", "arg": hid, "path": [], "left": 1, "wait": 0}, hunger=10.0, energy=90.0)
chooser.update(ambition=None, ambition_rest=0, task={"kind": "idle", "arg": "", "path": [], "left": 30, "wait": 0}, hunger=10.0, energy=90.0)
s.setdefault("wants", {})[chooser["id"]] = {"t": t, "kinds": lives.offers(s, rules, chooser) or ["explore"]}
dist_at = lambda b: engine.reach(s, rules, b["pos"])[0]
doing = {}
for b, kind in zip(free[2:7], ("fish", "swim", "sing", "whittle", "flowers")):
    spot = lives._spot(s, rules, b, dist_at(b), rules["lives"]["leisure"]["kinds"][kind]["where"])
    if spot:
        b.update(pos=list(spot), task={"kind": "leisure", "arg": kind, "path": [], "left": 400, "wait": 0, "spot": list(spot)}, hunger=10.0, energy=90.0)
        doing[b["id"]] = kind
works = [b for b in s["buildings"].values() if lives.own_work(rules, b["kind"]) and b["done"]]
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
rec._snapshot(s)
rec.set_setting("minds", "stand-in"); rec.set_setting("pace", 0.6); rec.set_setting("quick", False)
center, chooser_id, maker_id = list(s["center"]), chooser["id"], maker["id"]
rec.close()
print("ready:", {"maker": maker_name, "bench": hid, "chooser": chooser_id, "offered": s["wants"][chooser_id]["kinds"], "free time": doing, "works": [(b["kind"], b.get("name")) for b in works]}, flush=True)

fake = FakeTiiny(running=())
cfg = fake.config(out)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "livetown", "--port", str(PORT), "--data", data, "--tiiny-config", cfg, "--no-browser"],
                       stdout=open(f"{out}/server.log", "w"), stderr=subprocess.STDOUT)
try:
    until(lambda: get("/api/world"), 30)
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path="/usr/lib64/chromium-browser/headless_shell", args=["--no-sandbox"])
        pg = br.new_page(viewport={"width": 1280, "height": 800})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(1500)
        pg.evaluate("""() => { window.__said = []; new MutationObserver(() => { for (const n of document.querySelectorAll('.notice')) if (!window.__said.includes(n.innerText)) window.__said.push(n.innerText); })
                              .observe(document.body, {subtree: true, childList: true}); }""")      # (every notice, while it shows: they come and go)
        said = lambda word: next((x for x in pg.evaluate("window.__said") if word in x), None)
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        W(f"(w.flyTo({place[0]}, {place[1]}), w.zoomTo(0.8))"); pg.wait_for_timeout(2500)
        chose = until(lambda: said("heart on something"), 90)
        check("someone offered ambitions this evening chooses one: a notice says what", chose and "heart on something: to " in chose, chose)
        stands = until(lambda: said("stands:"), 120)
        check("the bench stands: a notice names it after its maker", stands and f"{maker_name}'s bench stands" in stands and "had set" in stands, stands)
        pg.screenshot(path=f"{out}/1-bench.png")
        poses = W("w.shown.poses")
        want = {"fish": "sit", "swim": "swim", "sing": "sit", "whittle": "whittle", "flowers": "flowers"}
        got = {doing[b]: poses.get(b) for b in doing}
        check("free time is drawn: fishing and singing sit by the water, a swim in it, whittling, flowers in hand", all(got[k] == want[k] for k in got) and len(got) >= 4, got)
        W(f"(w.flyTo({center[0]}, {center[1]}), w.zoomTo(0.85))"); pg.wait_for_timeout(2000)
        pg.screenshot(path=f"{out}/2-free-time.png")
        fr = get("/api/frame")
        bench = next((b for b in fr["buildings"] if b["id"] == hid), {})
        check("the frame tells whose work it is and that it is done", bench.get("done") and bench.get("owners") == [maker_id] and bench.get("name") == f"{maker_name}'s bench", bench)
        check("whoever chose has its ambition in the frame", any(b["id"] == chooser_id and b.get("ambition") for b in fr["bots"]), [b.get("ambition") for b in fr["bots"] if b["id"] == chooser_id])
        pg.evaluate("id => import('/static/js/util.js').then(m => m.bus.emit('pick', {bot: id, show: true}))", maker_id); pg.wait_for_timeout(2500)
        card = pg.locator(".card").first.inner_text()
        check("the maker's card: what was set, and that it came true", "heart on" in card and f"done on day" in card and f"{maker_name}'s bench" in card, card[:600])
        pg.evaluate("() => { const c = [...document.querySelectorAll('.card')].pop(); const h = c && [...c.querySelectorAll('h3')].find(h => h.textContent.includes('heart on')); if (h) h.scrollIntoView(); }")
        pg.wait_for_timeout(600); pg.screenshot(path=f"{out}/3-maker.png")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
        pg.evaluate("id => import('/static/js/util.js').then(m => m.bus.emit('pick', {building: id, show: true}))", hid); pg.wait_for_timeout(2500)
        bcard = pg.locator(".card").first.inner_text()
        check("the bench's own card: made by its maker, who had set a heart on it", f"Made by {maker_name}, who had set" in bcard, bcard[:400])
        pg.screenshot(path=f"{out}/4-bench-card.png")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
        pg.evaluate("import('/static/js/cards/story.js').then(m => m.openStory())"); pg.wait_for_timeout(2500)
        story = pg.locator(".card").last.inner_text()
        check("the story tells it", f"finished {maker_name}'s bench" in story and "set " in story and "heart on something" in story, story[:500])
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        ph = br.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ph.on("pageerror", lambda e: errors.append("phone: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(3000)
        ph.evaluate("id => import('/static/js/util.js').then(m => m.bus.emit('pick', {bot: id, show: true}))", maker_id); ph.wait_for_timeout(2500)
        wide = ph.evaluate("document.documentElement.scrollWidth")
        check("the card with what was set fits a phone", wide <= 391, wide)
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
