"""Things to make, watched in a real browser against a stand-in Tiiny: a town that already has its workplaces and
materials in the store (a world prepared for it), run for a few world days; then the land's new things, tools in hands,
clothes on backs, the cards, the story, the notices. Never touches a real device.   usage: makingcheck.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, record
from playwright.sync_api import sync_playwright
out = sys.argv[1]; PORT = 18808
os.makedirs(out, exist_ok=True)
fake = FakeTiiny(running=())
fake.vary = True
fake.lean = {"make": 14, "material": 6, "wood": 3, "stone": 3, "work": 4, "explore": 0.3, "idle": 0.3}
cfg = fake.config(out)
data = f"{out}/mw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
rules = host.rules_for({"classic": True, "bots": 10, "season": "autumn"})
rec, state = record.Record.create(f"{data}/workshops.db", 21, rules, "Workshops")
cx, cy = state["center"]
at = {"store": (4, 0), "workshop": (-4, 1), "weaver": (0, 4), "kiln": (3, -4), "smithy": (-3, -4), "well": (6, 3), "shelter": (-6, -2)}
for i, (kind, (dx, dy)) in enumerate(at.items()):
    hid = f"h9{i}"
    state["buildings"][hid] = {"id": hid, "kind": kind, "pos": [cx + dx, cy + dy], "done": True, "progress": 9999.0, "by": "b1", "since": 0, "name": "", "touched": state["tick"]}
    if kind == "store":
        state["buildings"][hid]["goods"] = {"food": 80, "wood": 60, "stone": 60, "reeds": 40, "clay": 12, "ore": 24, "cloth": 6, "iron": 3}
for i, b in enumerate(state["bots"].values()):
    b.update(hunger=10.0, energy=90.0, pack={"food": 4}, home="h96" if i < 3 else None)
    b["skill"] = {["wood", "stone", "build", "farm", "fish"][i % 5]: 70 if i < 4 else 20}      # everyone has done some work: a tool is worth making
rec._snapshot(state)
rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.05)
rec.close()
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "workshops", "--port", str(PORT), "--pace", "0.05", "--data", data, "--tiiny-config", cfg],
                       stdout=open(f"{out}/making-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="POST")))
checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    t0 = time.time(); w = get("/api/world"); first = w["last"]
    while time.time() - t0 < 300 and w["last"] < first + 1500:            # a good world day at speed
        time.sleep(1); w = get("/api/world")
    post("/api/pace", {"pace": 0.3})
    ev = get("/api/events?from=0&kinds=made,gave,broke,skilled&limit=4000")["events"]
    made = {}
    for e in ev:
        if e["k"] == "made": made[e["what"] + (":" + e["tier"] if e.get("tier") else "")] = made.get(e["what"] + (":" + e["tier"] if e.get("tier") else ""), 0) + 1
    check("in a day the town made tools of stone and of iron, cloth and clothes", any(k.endswith(":stone") for k in made) and any(k.endswith(":iron") for k in made) and made.get("cloth") and any(k in made for k in ("cloak", "hat", "scarf")), str(made))
    fr = get("/api/frame?nodes=1")
    kinds = {n[2] for n in fr["nodes"]}
    check("the land has reeds, clay and ore", {"reeds", "clay", "ore"} <= kinds, str(kinds))
    holders = [b for b in fr["bots"] if b.get("tools")]; clothed = [b for b in fr["bots"] if b.get("wear")]
    check("frames carry what each one holds and wears", len(holders) >= 3 and len(clothed) >= 1, f"{len(holders)} {len(clothed)}")      # (how many have a garment after one day differs from run to run: one, two, three)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        emit = lambda name, arg: pg.evaluate("([n, a]) => import('/static/js/util.js').then(m => m.bus.emit(n, a))", [name, arg])
        pg.evaluate("([x, y]) => import('/static/js/world.js').then(w => w.flyTo(x, y, 1.5))", [cx, cy]); pg.wait_for_timeout(1500)
        pg.screenshot(path=f"{out}/making-1-town.png")
        seasoned = [x for x in holders if int(x["id"][1:]) <= 4] or holders       # (the first four have done seventy pieces of their work: they are good at something)
        who = next((x["id"] for x in seasoned if x.get("wear")), seasoned[0]["id"])
        emit("pick", {"bot": who}); pg.wait_for_timeout(1500)
        pg.click(".card.left .tab:nth-child(1)"); pg.wait_for_timeout(800)
        card = pg.inner_text(".card.left")
        pg.screenshot(path=f"{out}/making-2-card.png")
        check("an inhabitant's card shows its tools with their wear, its clothes, and what it is good at",
              " THINGS" in card.upper() and pg.locator(".card.left .chip.tool .wearbar").count() >= 1 and ("GOOD AT" in card.upper()), card[-500:])
        pg.locator(".card.left .tab", has_text="Life").click(); pg.wait_for_timeout(900)
        life = pg.inner_text(".card.left")
        check("its life tells what it made", "made " in life and ("things made" in life or "thing made" in life), life[-400:])
        pg.click("#dock .btn[data-card='story']"); pg.wait_for_timeout(1500)
        pg.locator(".card.right .filters .btn", has_text="Made").click(); pg.wait_for_timeout(900)
        st = pg.inner_text(".card.right")
        pg.screenshot(path=f"{out}/making-3-story.png")
        check("the story has what was made, under a filter of its own", "made the town’s first" in st and "null" not in st and "undefined" not in st, st[:400])
        pg.click("#dock .btn[data-card='town']"); pg.wait_for_timeout(1800)
        tw = pg.inner_text(".card.right")
        pg.screenshot(path=f"{out}/making-4-town-card.png")
        check("the town card lists what is put by (cloth, iron …), the trades and what was made", "MADE SO FAR" in tw.upper() and ("cloth" in tw or "iron" in tw) and "TRADES" in tw.upper(), tw[:600])
        smithy = next(x for x in fr["buildings"] if x["kind"] == "smithy")
        pg.keyboard.press("Escape"); emit("pick", {"building": smithy["id"]}); pg.wait_for_timeout(1500)
        bc = pg.inner_text(".card.left")
        check("a workplace's card says what is made there", "WHAT IS MADE HERE" in bc.upper() and "iron" in bc, bc[:300])
        # someone at work with a tool in hand: wait for one, look close
        t0 = time.time(); busy = None
        while time.time() - t0 < 60 and not busy:
            busy = A("(A.cur.bots.find(b => ['gather', 'help', 'make'].includes(b.task) && !b.moving && b.tools) || {}).id || null"); pg.wait_for_timeout(400)
        if busy:
            emit("pick", {"bot": busy}); pg.wait_for_timeout(1200)
            pg.evaluate("import('/static/js/world.js').then(w => { w.cam.z = 2.4; })"); pg.wait_for_timeout(900)
            pg.screenshot(path=f"{out}/making-5-atwork.png")
        check("someone is at work with a tool of its own", bool(busy))
        tip = A("A.cur.bots.filter(b => b.task === 'make').map(b => b.arg).join(', ')")
        print("  being made right now:", tip or "(nothing)")
        b.close()
    check("no errors on the page", not errs, "; ".join(errs[:4]))
finally:
    srv.terminate()
    try: srv.wait(10)
    except Exception: srv.kill()
    fake.close()
print(f"{sum(checks)} of {len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
