"""The assembly, watched in a real browser against a stand-in Tiiny: the bell and its notice, the ring round the fire,
words called out to everyone, the count over every head and over the fire, the story's card. A world is made that
stands a quarter of an hour before the bell. Never touches a real device.   usage: assemblycheck.py OUT [nofire]
(nofire: a town without a meeting place, on a third evening: it gathers round a campfire in its middle)"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, record
from playwright.sync_api import sync_playwright
out = sys.argv[1]; bare = "nofire" in sys.argv[2:]; PORT = 18806
os.makedirs(out, exist_ok=True)
fake = FakeTiiny(running=())
fake.vary = True
cfg = fake.config(out)
data = f"{out}/aw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
rules = host.rules_for({"classic": True, "bots": 10})
rec, state = record.Record.create(f"{data}/gathering.db", 21, rules, "Gathering")
day = rules["day"]
state["tick"] = day * 3 + rules["assembly"]["at"] - 15            # a quarter of an hour before the bell, on a third evening
cx, cy = state["center"]
for b in state["bots"].values():
    b.update(hunger=12.0, energy=88.0, pack={"food": 3})
if not bare:
    state["buildings"]["h900"] = {"id": "h900", "kind": "meeting_place", "pos": [cx + 3, cy + 1], "done": True, "progress": 999.0, "by": "b1", "since": 0, "name": "", "touched": state["tick"]}
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(state["tick"]),))
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(state["tick"]),))
rec._snapshot(state)
rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.3)
rec.close()
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "gathering", "--port", str(PORT), "--pace", "0.3", "--data", data, "--tiiny-config", cfg],
                       stdout=open(f"{out}/assembly-server.log", "w"), stderr=subprocess.STDOUT)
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
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(1500)
        pg.click("#sound"); pg.wait_for_timeout(200)             # with the small sounds on: the bell, the murmur and the cheer are made (and must not break anything)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        def wait(expr, secs, what):
            t0 = time.time()
            while time.time() - t0 < secs:
                got = A(expr)
                if got: return got
                pg.wait_for_timeout(250)
            print(f"  (waited {secs} s in vain for: {what})", flush=True)
            return None
        notes = lambda: " | ".join(pg.locator("#notices .notice").all_inner_texts())
        meet = wait("A.cur && A.cur.meet ? A.cur.meet : null", 40, "the bell")
        pg.wait_for_timeout(600)
        told = notes()
        pg.screenshot(path=f"{out}/assembly-1-bell.png")
        check("the bell rings: the page says so, and where", bool(meet) and "The bell rings" in told and ("campfire" not in told) and (("round a fire in its middle" in told) if bare else ("at the meeting place" in told)), told[:200])
        going = wait("A.cur.bots.filter(b => b.task === 'attend').length >= 5 ? A.cur.bots.filter(b => b.task === 'attend').length : 0", 30, "five on their way")
        check("most of the town sets out for it", bool(going), str(going))
        opened = wait("A.cur.meet && A.cur.meet.open ? A.cur.bots.filter(b => b.task === 'attend' && !b.moving).map(b => [b.id, b.x, b.y]) : null", 60, "the assembly to open")
        pg.wait_for_timeout(500)
        pg.screenshot(path=f"{out}/assembly-2-ring.png")
        m = A("A.cur.meet")
        ring = [(x - m["x"]) ** 2 + (y - m["y"]) ** 2 for _, x, y in (opened or [])]
        check("they stand in a ring round the fire, each on a place of its own", bool(opened) and len(opened) >= 5 and all(8 <= d <= 18 for d in ring) and len({(x, y) for _, x, y in opened}) == len(opened), f"{opened} {m}")
        check("the page says that it has begun, and who is missing", "The assembly begins" in notes(), notes()[:300])
        loud = wait("A.cur.bots.filter(b => b.said && b.said_to === 'all' && A.cur.t - b.said_t <= b.hold).map(b => [b.id, b.said])[0]", 60, "words called out to everyone")
        pg.wait_for_timeout(700)
        pg.screenshot(path=f"{out}/assembly-3-loud.png")
        check("someone proposes a custom aloud, to everyone", bool(loud) and loud[1].startswith("We "), str(loud))
        answer = wait(f"A.cur.bots.filter(b => b.said && b.said_to === 'all' && A.cur.t - b.said_t <= b.hold && b.id !== '{loud[0] if loud else ''}').map(b => [b.id, b.said])[0]", 60, "an answer")
        pg.wait_for_timeout(700)
        pg.screenshot(path=f"{out}/assembly-4-answer.png")
        check("and others answer, for it or against", bool(answer) and any(w in answer[1].lower() for w in ("for it", "against it", "yes", "no")), str(answer))
        counted = wait("A.cur.meet && A.cur.meet.custom ? A.cur.meet : null", 90, "the count")
        pg.wait_for_timeout(900)
        pg.screenshot(path=f"{out}/assembly-5-count.png")
        shown = W("({count: w.shown.count, signs: w.shown.signs})")
        votes = (counted or {}).get("votes", {})
        yes = sum(1 for v in votes.values() if v)
        check("the count stands over the fire", bool(counted) and shown["count"] and shown["count"]["text"] == counted["custom"]["text"] and (shown["count"]["yes"], shown["count"]["no"]) == (yes, len(votes) - yes), f"{shown['count']} {counted}")
        seen = {k: v for k, v in shown["signs"].items() if v in ("aye", "nay")}
        check("and over every head, who was for it and who against", bool(votes) and len(seen) >= len(votes) - 1 and all(seen[k] == ("aye" if votes[k] else "nay") for k in seen), f"{seen} {votes}")
        gone = wait("A.cur.meet ? null : 1", 60, "them to go home")
        pg.wait_for_timeout(800)
        pg.screenshot(path=f"{out}/assembly-6-home.png")
        check("then they go home", bool(gone) and not A("A.cur.bots.some(b => b.task === 'attend')"))
        ev = get("/api/events?from=0&kinds=bell,assembly,dispersed,custom,say&limit=4000")["events"]
        k = [e["k"] for e in ev if e["k"] != "say"]
        check("the record holds it in its order", k[:4] == ["bell", "assembly", "custom", "dispersed"], str(k))
        pg.click("#dock .btn[data-card='story']"); pg.wait_for_timeout(1500)
        story = pg.inner_text(".card.right")
        pg.screenshot(path=f"{out}/assembly-7-story.png")
        check("the story tells it as one: who came, what was called out, the count", ("The town gathered " + ("round a fire in its middle" if bare else "at the meeting place")) in story and "for" in story and "against" in story
              and (loud[1] if loud else "§") in story, story[:400])
        # the past shows it as it was
        custom = next(e for e in ev if e["k"] == "custom")
        pg.evaluate("t => import('/static/js/util.js').then(m => m.bus.emit('seek', t))", custom["t"] + 3); pg.wait_for_timeout(2500)
        back = W("({count: w.shown.count, signs: Object.values(w.shown.signs).filter(s => s === 'aye' || s === 'nay').length})")
        pg.screenshot(path=f"{out}/assembly-8-past.png")
        check("looked at later, the count is over the fire and the heads again", bool(back["count"]) and back["signs"] >= 2, str(back))
        pg.close()
        # on a phone, in the past
        ctx2 = b.new_context(viewport={"width": 390, "height": 780}, device_scale_factor=2)
        ph = ctx2.new_page()
        ph.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(1800)
        ph.evaluate("t => import('/static/js/util.js').then(m => m.bus.emit('seek', t))", custom["t"] + 3); ph.wait_for_timeout(2500)
        ph.evaluate("([x, y]) => import('/static/js/world.js').then(w => w.flyTo(x, y, 1.1))", custom["pos"]); ph.wait_for_timeout(1500)
        ph.screenshot(path=f"{out}/assembly-9-phone.png")
        wide = ph.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        check("on a phone nothing sticks out sideways", wide)
        b.close()
    check("no errors on the page", not errs, "; ".join(errs[:4]))
finally:
    srv.terminate()
    try: srv.wait(10)
    except Exception: srv.kill()
    fake.close()
print(f"{sum(checks)} of {len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
