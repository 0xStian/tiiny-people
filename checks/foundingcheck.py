"""A world of 8.0 in a browser, against the stand-in Tiiny. The world maker: a climate to choose (its look shows in
the picture), the three places where the founders may settle, as stakes in the picture and in words. A world made from
it: the founders stand at the edge of the land, with the stakes, while each of them is asked where to settle (slowly,
as on a Tiiny); then the founding: a notice, the view goes to the new middle, the story and the ribbon tell it, one of
them says a few words. The town that grows its own way: a builder marks out a site where it chose. A world from before
looks as it did. On a phone too. About four minutes.
usage: foundingcheck.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import CHAT, DECISION, EMBED, FakeTiiny
from town import engine, host, record
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18863
os.makedirs(out, exist_ok=True)
data = f"{out}/worlds"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
checks = []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(),
                                                                                  headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="POST"), timeout=30))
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

# a world from before, made the way older versions made one (its rules without the land of 8.0)
old_rules = host.rules_for({"classic": True, "bots": 6, "seed": 9})
rec, s = record.Record.create(f"{data}/oldtown.db", 9, old_rules, "Oldtown")
rec.set_setting("minds", "stand-in")
rec.close()

fake = FakeTiiny(running=(DECISION, CHAT, EMBED))
fake.vary = True
cfg = fake.config(out)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--port", str(PORT), "--data", data, "--tiiny-config", cfg, "--no-browser"],
                       stdout=open(f"{out}/server.log", "w"), stderr=subprocess.STDOUT)
try:
    until(lambda: get("/api/worlds"), 30)
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path="/usr/lib64/chromium-browser/headless_shell", args=["--no-sandbox"])
        pg = br.new_page(viewport={"width": 1280, "height": 800})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)

        # -- the world maker
        pg.evaluate("import('/static/js/maker.js').then(m => m.openMaker())"); pg.wait_for_timeout(2500)
        labels = pg.locator(".maker .field:has(> span:text-is('Climate')) button").all_inner_texts()
        check("the maker offers a climate: the seed's choice or one of five", labels == ["Surprise me", "Birch vale", "Pine highland", "Oak lowland", "Reedy marsh", "Rocky coast"], labels)
        pg.locator(".maker button:text-is('Pine highland')").click(); pg.wait_for_timeout(2500)
        facts = pg.locator(".maker .facts").inner_text()
        check("its land is told in words: the climate, where they come in, the three places", "Pine highland." in facts and "come into the land from" in facts
              and all(f"{i}. " in facts for i in (1, 2, 3)) and "The stakes in the picture mark the places." in facts, facts[:300])
        check("and wild sheep, as many as there will be once they have settled", "wild sheep graze" in facts, facts[-200:])
        pg.screenshot(path=f"{out}/1-maker.png")

        # -- a world made from it: the founders at the edge of the land, asked one after the other
        fake.delay = {"/v1/systemone": 1.3}
        spec = {"name": "Firstwater", "seed": 4242, "minds": "tiiny", "bots": 8, "map": {"shape": "lakeside", "size": 64, "climate": "pine"}}
        made = post("/api/worlds", spec)
        check("the world is made", made.get("ok"), made)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        world = get("/api/world")
        sites = (get("/api/frame").get("arriving") or {}).get("sites") or []
        check("the page is told where they may settle, while they stand at the edge of the land", len(sites) == 3 and world["look"]["climate"] == "pine", (len(sites), world.get("look")))
        if sites:
            mx, my = sum(q["x"] for q in sites) / 3, sum(q["y"] for q in sites) / 3
            W(f"(w.flyTo({mx}, {my}), w.zoomTo(0.55))"); pg.wait_for_timeout(1800)
        stakes = W("w.shown.stakes")
        check("the three places stand in the picture as stakes, numbered", sorted(stakes or []) == [1, 2, 3], stakes)
        check("the land is drawn in its own look (pine highland)", W("w.shown.look") == "pine")
        pg.screenshot(path=f"{out}/2-arriving.png")

        # -- the founding
        note = until(lambda: pg.locator(".notice:has-text('The founders have chosen where')").count() and pg.locator(".notice:has-text('The founders have chosen where')").first.inner_text(), 60)
        check("a notice says where they chose to settle and how many were for it", note and "Firstwater" in note and " of 8 were for it" in note, note)
        fr = get("/api/frame")
        check("the stakes are gone and the town's middle is where they chose", "arriving" not in fr and fr["center"] in [[q["x"], q["y"]] for q in sites], fr.get("center"))
        pg.wait_for_timeout(2200)
        cam = W("[w.cam.x, w.cam.y]")
        check("the view goes there", cam and abs(cam[0] - fr["center"][0]) + abs(cam[1] - fr["center"][1]) < 3, (cam, fr["center"]))
        pg.screenshot(path=f"{out}/3-founded.png")
        cards = get("/api/story?from=0").get("cards", [])
        told = [c for c in cards if c.get("kind") == "founded"]
        check("the story tells of the founding", told and told[0]["of"] == 8 and told[0]["why"], told[:1])
        pg.evaluate("import('/static/js/cards/story.js').then(m => m.openStory())"); pg.wait_for_timeout(1800)
        story = pg.locator(".card").last.inner_text()
        check("the story card has it in words, with what one of them said", "The founders came into the land from" in story and "were for this place" in story
              and "said:" in story and "Here we stay" in story, story[:400])
        pg.keyboard.press("Escape"); pg.wait_for_timeout(500)

        # -- a town that grows its own way: a builder marks out a site where it chose
        fake.delay = {}
        post("/api/pace", {"pace": 0.25})
        site = until(lambda: [c for c in get("/api/story?from=0").get("cards", []) if c.get("kind") == "site"], 150, 2)
        check("a site is marked out where its builder chose (one of the places it was offered)", site, "none within the wait")
        pg.screenshot(path=f"{out}/4-first-site.png")

        # -- on a phone
        ph = br.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ph.on("pageerror", lambda e: errors.append("phone: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(2500)
        ph.evaluate("import('/static/js/maker.js').then(m => m.openMaker())"); ph.wait_for_timeout(2500)
        wide = ph.evaluate("document.documentElement.scrollWidth")
        check("the maker with its climates fits a phone", wide <= 391, wide)
        ph.screenshot(path=f"{out}/5-phone-maker.png")
        ph.close()

        # -- a world from before looks as it did
        post("/api/worlds/open", {"id": "oldtown"})
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        ow = get("/api/world")
        check("a world from before has no look of its own, no stakes, no new middle", ow.get("look") is None and "center" not in get("/api/frame") and W("w.shown.look") is None and not W("w.shown.stakes"),
              (ow.get("look"), W("w.shown.look")))
        pg.screenshot(path=f"{out}/6-before.png")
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
