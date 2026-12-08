"""Town life, watched in a real browser against a stand-in Tiiny: a world prepared on the morning of the harvest feast,
with one who died in the night (a burial at ten), a pair with a newborn the town hasn't seen, two with an old grudge,
and one whose dream is about to come true. Then it runs through that day and the next evening: the burial, the feast,
the assembly at which the child is shown and the two have it out. Pictures of each, the notices, the cards, the story.
Never touches a real device.   usage: lifecheck.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import bots as botlib
from town import engine, host, record
from playwright.sync_api import sync_playwright
out = sys.argv[1]; PORT = 18814
os.makedirs(out, exist_ok=True)
fake = FakeTiiny(running=())
fake.vary = True
fake.lean = {"attend": 60, "work": 2, "explore": 0.3, "idle": 0.3, "store": 0.4, "sleep": 0.4}
cfg = fake.config(out)
data = f"{out}/lw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
rules = host.rules_for({"classic": True, "bots": 10, "season": "autumn"})
rules["moots"]["settle"] = 5.0                                  # (the two will most likely make it up: the world lets that be nine in ten at the most, so the checks below take either ending)
rules["feasts"]["peace"] = 0.0                                  # (and not already at the feast: their grudge is to come before the assembly)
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
        b["goods"] = {"food": 90, "wood": 40, "stone": 40}
state["age"] = 1
shelters = [k for k, b in state["buildings"].items() if b["kind"] == "shelter"]
for i, b in enumerate(B.values()):
    b.update(hunger=12.0, energy=92.0, pack={"food": 3}, home=shelters[i // 3] if i < 9 else None, born=b["born"] - 0, looked=state["tick"])      # (each has had its long walk for these two days: this evening everyone is to hear the bell)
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
fake.lean.update({f"talk:{sore['id']}": 0.0001, f"talk:{at['id']}": 0.0001})      # (nobody goes over to the two with the old grudge: it is to come before the assembly, not to be had out on the way)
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
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(t),))
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
rec._snapshot(state)
rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.3)
rec.close()
names = {k: b["name"] for k, b in B.items()}
print(f"prepared: {dead['name']} died in the night, the graveyard is at {state['graveyard']}; {she['name']} and {he['name']} have a newborn; {sore['name']} is sore at {at['name']}; {dreamer['name']} dreams of a friend", flush=True)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "harvest", "--port", str(PORT), "--pace", "0.3", "--data", data, "--tiiny-config", cfg],
                       stdout=open(f"{out}/life-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="POST")))
checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None, args=["--autoplay-policy=no-user-gesture-required"])
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(1500)
        pg.click("#sound"); pg.wait_for_timeout(200)             # with the small sounds on (the toll, the singing: they must not break anything)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        emit = lambda name, arg: pg.evaluate("([n, a]) => import('/static/js/util.js').then(m => m.bus.emit(n, a))", [name, arg])
        fly = lambda x, y, z: (pg.evaluate("([x, y, z]) => import('/static/js/world.js').then(w => w.flyTo(x, y, z))", [x, y, z]), pg.wait_for_timeout(1500))
        notes = lambda: " | ".join(pg.locator("#notices .notice").all_inner_texts())
        said, seen_notes = [], []
        def wait(expr, secs, what):
            t0 = time.time()
            while time.time() - t0 < secs:
                n = notes()
                if n and (not seen_notes or seen_notes[-1] != n): seen_notes.append(n)
                got = A(expr)
                if got: return got
                pg.wait_for_timeout(250)
            print(f"  (waited {secs} s in vain for: {what})", flush=True)
            return None
        heard = lambda: " || ".join(seen_notes + [notes()])       # every notice seen so far, and what stands there now
        gx, gy = state["graves"][0]["pos"]
        check("the page has the stone in the graveyard", W("w.theGraves().map(s => s[3])") == [dead["name"]], str(W("w.theGraves()")))
        # -- the dream comes true at the full hour; then the burial
        got = wait("A.cur.bots.some(b => b.came_true != null) ? A.cur.t : 0", 40, "a dream to come true")
        pg.wait_for_timeout(700)
        check("a dream comes true, and the page says whose and which", bool(got) and f"What {dreamer['name']} longed for all" in heard() and "has come true: to have one friend" in heard(), heard()[-400:])
        meet = wait("A.cur.meet && A.cur.meet.kind === 'funeral' ? A.cur.meet : null", 40, "the burial's bell")
        pg.wait_for_timeout(600)
        check("the bell tolls for the burial", bool(meet) and f"The bell tolls: {dead['name']} is laid to rest in the graveyard this morning." in heard(), heard()[-300:])
        opened = wait("A.cur.meet && A.cur.meet.open ? A.cur.bots.filter(b => b.task === 'attend' && !b.moving).length : 0", 90, "the burial to begin")
        fly(gx, gy, 1.8); pg.screenshot(path=f"{out}/life-1-burial.png")
        check("those who knew the dead stand at the grave, and the page says so", bool(opened) and "at the grave of " + dead["name"] in heard(), heard()[-300:])
        loud = wait("A.cur.bots.filter(b => b.said && b.said_to === 'all').map(b => b.said)[0]", 40, "words at the grave")
        pg.wait_for_timeout(600); pg.screenshot(path=f"{out}/life-2-farewell.png")
        check("one of them says a few words of farewell, loudly", bool(loud) and dead["name"] in loud, str(loud))
        wait("A.cur.meet ? null : 1", 60, "them to go home")
        emit("pick", {"bot": dead["id"], "still": True}); pg.wait_for_timeout(1500)
        card = pg.inner_text(".card.left")
        pg.screenshot(path=f"{out}/life-3-grave-card.png")
        check("a stone opens the life it stands for", dead["name"] in card and "died of old age" in card and "lies in the town’s graveyard" in card and "talks" in card.lower(), card[:400])
        pg.keyboard.press("Escape")
        # -- on to the evening: the feast
        post("/api/pace", {"pace": 0.25})                          # (as fast as a viewer may set it)
        meet = wait("A.cur.meet && A.cur.meet.kind === 'feast' ? A.cur.meet : null", 200, "the feast's bell")
        check("in the evening the bell rings for the harvest feast", bool(meet) and "today is the harvest feast" in heard(), heard()[-300:])
        opened = wait("A.cur.meet && A.cur.meet.open ? A.cur.meet : null", 120, "the feast to begin")
        pg.wait_for_timeout(1200)
        fly(meet["x"], meet["y"], 1.35); pg.screenshot(path=f"{out}/life-4-feast.png")
        signs = W("Object.values(w.shown.signs).filter(s => s === 'note').length")
        check("the feast begins: the town eats from the store, and sings", bool(opened) and "The harvest feast has begun" in heard() and "food from the store is on the table" in heard() and signs >= 3, f"{signs} {heard()[-300:]}")
        pg.wait_for_timeout(1500); pg.screenshot(path=f"{out}/life-5-toast.png")
        toast = [e["text"] for e in get(f"/api/events?from={opened['open']}&kinds=say&limit=200")["events"] if e.get("to") == "all"]
        check("someone says a few words to everyone", bool(toast), str(toast))
        wait("A.cur.meet ? null : 1", 120, "the feast to end")
        fed = get("/api/frame")
        check("everyone who came is merry", sum(1 for x in fed["bots"] if x["mood"] == "merry") >= 5, str([x["mood"] for x in fed["bots"]]))
        # -- the next evening: the assembly, with the newborn and the two who are sore
        wait(f"A.cur.t > {3 * day} + 14 * 60 ? 1 : 0", 560, "the next afternoon")
        fake.lean.update({"attend": 600, "sleep": 0.001, "make": 0.001, "material": 0.001, "company": 0.01})      # (nobody lies down or begins something long before the bell: the two are to stand there)
        meet = wait(f"A.cur.meet && !A.cur.meet.kind && A.cur.t > {3 * day} ? A.cur.meet : null", 560, "the next evening's bell")
        opened = wait("A.cur.meet && A.cur.meet.open ? A.cur.meet : null", 120, "the assembly to open")
        pg.wait_for_timeout(1500)
        fly(meet["x"], meet["y"], 1.35); pg.screenshot(path=f"{out}/life-6-assembly.png")
        check("at the assembly the newborn is shown, and the two are called to have it out", bool(opened) and "shows the town" in heard() and "newborn, Pip" in heard() and "are called to have it out before everyone" in heard(), heard()[-400:])
        gone = wait("A.cur.meet ? null : 1", 150, "the assembly to end")
        pg.wait_for_timeout(1200)
        made_up = "had it out before the whole town, and made it up" in heard()
        check("they have it out, and the page says how it ended (" + ("they made it up" if made_up else "they did not agree") + ")",
              bool(gone) and (made_up or "had it out before the whole town: they did not agree, but it has been said" in heard()), heard()[-300:])
        post("/api/pace", {"pace": 2.0})
        pg.click("#dock .btn[data-card='story']"); pg.wait_for_timeout(1800)
        st = pg.inner_text(".card.right")
        pg.screenshot(path=f"{out}/life-7-story.png")
        check("the story tells the assembly with the child and the dispute", "showed the town a newborn: Pip" in st and "were called to have it out before everyone" in st and ("They made it up." if made_up else "They did not agree, but it has been said.") in st and "undefined" not in st, st[:900])
        more = pg.locator(".card.right button", has_text="Earlier days")
        if more.count(): more.first.click(); pg.wait_for_timeout(1800)
        st = pg.inner_text(".card.right")
        pg.screenshot(path=f"{out}/life-8-story-earlier.png")
        check("and the day before: the burial, the feast, the dream", f"{dead['name']} was laid to rest" in st and "The town kept the harvest feast" in st and "longed for all life long has come true" in st and "undefined" not in st and "null" not in st, st[:1500])
        pg.locator(".card.right .filters .btn", has_text="Family").click(); pg.wait_for_timeout(1000)
        fam = pg.inner_text(".card.right")
        check("the family filter has the burial and the dream", "laid to rest" in fam and "has come true" in fam, fam[:500])
        emit("pick", {"bot": she["id"]}); pg.wait_for_timeout(1500)
        pg.click(".card.left .tab:nth-child(1)"); pg.wait_for_timeout(800)
        about = pg.inner_text(".card.left")
        pg.screenshot(path=f"{out}/life-9-card.png")
        check("an inhabitant's card names its mate, and says how far its dream is", "A pair with" in about and he["name"] in about and "longs for" in about.lower(), about[-700:])
        emit("pick", {"bot": dreamer["id"]}); pg.wait_for_timeout(1500)
        pg.click(".card.left .tab:nth-child(1)"); pg.wait_for_timeout(800)
        about = pg.inner_text(".card.left")
        check("and whose dream has come true, since when", "dream has come true" in about.lower() and "it came true on day 3" in about, about[-700:])
        pg.keyboard.press("Escape")
        pg.click("#dock .btn[data-card='town']"); pg.wait_for_timeout(1800)
        tw = pg.inner_text(".card.right")
        pg.screenshot(path=f"{out}/life-10-town.png")
        check("the town's card lists the pairs, the dreams come true and the graveyard", "PAIRS" in tw.upper() and "DREAMS COME TRUE" in tw.upper() and "IN THE GRAVEYARD" in tw.upper() and dead["name"] in tw and "undefined" not in tw, tw[:900])
        pins = get("/api/pins")
        kinds_ = [p[1] for p in (pins.get("pins", pins) if isinstance(pins, dict) else pins)]
        check("the ribbon marks the dream and the feast", "dream" in kinds_ and "feast" in kinds_, str(kinds_))
        # the past: the feast as it was
        ev = get(f"/api/events?from={t}&kinds=feast,funeral&limit=50")["events"]
        feast = next(e for e in ev if e["k"] == "feast")
        emit("seek", feast["t"] + 6); pg.wait_for_timeout(3000)
        fly(feast["pos"][0], feast["pos"][1], 1.35); pg.screenshot(path=f"{out}/life-11-past-feast.png")
        check("looked at later, the feast is there again", A("A.cur.meet && A.cur.meet.kind === 'feast' && A.cur.meet.open > 0"), str(A("A.cur.meet")))
        pg.close()
        ph = b.new_context(viewport={"width": 390, "height": 780}, device_scale_factor=2).new_page()
        ph.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(2200)
        ph.evaluate("([x, y]) => import('/static/js/world.js').then(w => w.flyTo(x, y, 1.2))", [gx, gy]); ph.wait_for_timeout(1500)
        ph.screenshot(path=f"{out}/life-12-phone.png")
        check("on a phone nothing sticks out sideways", ph.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
        b.close()
    check("no errors on the page", not errs, "; ".join(errs[:4]))
finally:
    srv.terminate()
    try: srv.wait(10)
    except Exception: srv.kill()
    fake.close()
    print("server log, last lines:\n" + "".join(open(f"{out}/life-server.log").readlines()[-3:]))
print(f"{sum(checks)} of {len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
