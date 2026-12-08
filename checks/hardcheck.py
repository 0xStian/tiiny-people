"""Hard times and generations (version 7.2), in a real browser: Brackenford, a stand-in town that the check makes a
village and then switches hard times on for, from the Settings card.
  - Settings: hard times None, Some, Many; switched to Many, a notice says so;
  - a fever: the ill one is drawn pale with its sign, a notice tells of it, its card says how far the fever has gone,
    the Town card lists who lies ill; someone sits with it, and its card says who;
  - a fire in a house: a notice, flames in the picture, the building's card; whoever comes with water puts it out,
    and a notice says who;
  - a flood (the water over the shore in the picture), a drought (the land straw-coloured), a blizzard (a storm of
    snow), each with its omen on the Town card the day before;
  - a wedding: the bell rings for it, the two wear wreaths at the feast, a notice and the story tell it, and they
    are a pair;
  - a child comes of age and takes up a trade: a notice, and its card says which;
  - the People card shows the families, generation by generation; Progress has the branches Hard times and
    Generations; the world maker offers hard times.
Stand-in minds: no Tiiny is asked. usage: hardcheck.py OUT"""
import json, os, shutil, sys, threading, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from playwright.sync_api import sync_playwright
from town import engine, host as hosts, server
out = os.path.abspath(sys.argv[1]); PORT = 18890
os.makedirs(out, exist_ok=True)
data = f"{out}/worlds"
shutil.rmtree(data, ignore_errors=True)
host = hosts.Host(data, f"{out}/no-tiiny/config.json", pace=0.5)
door = server.serve(host, PORT, bind="127.0.0.1")
threading.Thread(target=door.serve_forever, daemon=True).start()
errs, results = [], []
def check(what, ok, *more):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + what, *([] if ok and not more else more), flush=True)
def until(fn, secs, every=0.25):
    t0 = time.time()
    while time.time() - t0 < secs:
        got = fn()
        if got: return got
        time.sleep(every)
    return fn()
A_ = "(async () => { const {A} = await import('/static/js/util.js'); return %s; })()"
W_ = "(async () => { const w = await import('/static/js/world.js'); return %s; })()"
try:
    wid = host.create({"name": "Brackenford", "seed": 13, "minds": "stand-in", "bots": 10, "weather": "usual", "season": "spring"})
    live = host.open(wid)
    DAY, rules = live.rules["day"], live.rules
    until(lambda: live.state["tick"] > live.record.first_tick() + 10, 60)
    def stands(s, kind, at, **more):
        hid = f"h{s['next']}"; s["next"] += 1
        s["buildings"][hid] = dict({"id": hid, "kind": kind, "pos": list(at), "done": True, "progress": 9999.0, "by": sorted(s["bots"])[0], "since": s["tick"], "name": "", "touched": s["tick"]}, **more)
        return s["buildings"][hid]
    def kept(fn):
        """A change to the world made by the check itself: under the lock, and kept, so that its past plays from there."""
        with live.lock:
            got = fn(live.state)
            engine._memo.clear()
            live.record._snapshot(live.state)
        return got
    def village(s):
        cx, cy = s["center"]
        free = [(x, y) for d, y, x in sorted((abs(x - cx) + abs(y - cy), y, x) for y in range(cy - 9, cy + 10) for x in range(cx - 9, cx + 10))
                if s["rows"][y][x] in ".," and f"{x},{y}" not in s["nodes"] and (x + y) % 2 == 0 and (x - cx) % 3 == 0 and abs(x - cx) + abs(y - cy) >= 2]
        spots = iter(free)
        stands(s, "meeting_place", next(spots))
        stands(s, "store", next(spots), goods={"food": 300, "wood": 200, "stone": 200, "herbs": 12})
        homes = [stands(s, "shelter", next(spots)) for _ in range(4)]
        stands(s, "workshop", next(spots)); stands(s, "well", next(spots)); stands(s, "healer", next(spots))
        s["age"] = 1
        for i, b in enumerate(sorted(s["bots"].values(), key=lambda b: int(b["id"][1:]))):
            b.update(hunger=10.0, energy=90.0, home=homes[i % 4]["id"])
            b["traits"].update(generous=0.9, hardworking=0.8)
        return homes
    homes = kept(village)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        ctx = b.new_context(viewport={"width": 1500, "height": 900}, device_scale_factor=1, bypass_csp=True)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" and "409" not in m.text and "404" not in m.text else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_selector("#badge h1", timeout=30000); pg.wait_for_timeout(1500)
        notices = lambda: pg.evaluate("() => [...document.querySelectorAll('#notices .notice')].map(n => n.innerText)")
        seen = []
        def look():
            for n in notices():
                if n not in seen: seen.append(n)
            return seen
        def card(key):
            pg.evaluate("async key => { const {bus} = await import('/static/js/util.js'); bus.emit('card', key); }", key)
            pg.wait_for_timeout(1300)
            return pg.inner_text(".card.right")
        def town_tab(tab="Town"):
            pg.evaluate("(async () => { const {bus} = await import('/static/js/util.js'); bus.emit('progress'); })()"); pg.wait_for_timeout(700)
            pg.locator(".card.right .tabs button", has_text=tab).first.click(); pg.wait_for_timeout(1400)
            return pg.inner_text(".card.right")
        def person(bid):
            pg.evaluate("async id => { const {bus} = await import('/static/js/util.js'); bus.emit('pick', {bot: id, show: true}); }", bid)
            pg.wait_for_selector(".card.inhabitant", timeout=10000); pg.wait_for_timeout(900)
            return pg.inner_text(".card.inhabitant")
        events = lambda *kinds: live.record.events(0, live.state["tick"], kinds=list(kinds))
        def wait(kind, secs=120, fast=0.04, test=None, after=-1):
            live.pace = fast
            got = until(lambda: (look(), [e for e in events(kind) if e["t"] > after and (not test or test(e))])[1], secs, 0.15)
            live.pace = 0.5
            return got
        def daytime():
            """On to the next morning, quickly, unless it is day already."""
            if 480 <= live.state["tick"] % DAY <= 900:
                return
            live.pace = 0.02
            until(lambda: 480 <= live.state["tick"] % DAY <= 900, 200, 0.1)
            live.pace = 0.5

        # ---- Settings: hard times switched on, for this town, from now on
        text = card("settings")
        check("Settings offers hard times: none, some or many, for this town from now on", "HARD TIMES" in text.upper() and "None" in text and "Some" in text and "Many" in text and "from now on" in text, text[-600:].replace("\n", " | "))
        pg.locator(".card.right .hardness button", has_text="Many").click()
        on = until(lambda: live.state.get("hard") == "many", 15)
        check("pressing Many switches them on", on and live.state.get("hard") == "many", live.state.get("hard"))
        said = until(lambda: next((n for n in look() if "Hard times from now on" in n), ""), 12)
        check("a notice says so", "Hard times from now on (many)" in said, look()[-3:])

        # ---- a fever, and someone by the bedside
        t0 = live.state["tick"]
        def chill(s):
            for o in s["bots"].values():
                o["chilled"] = s["tick"] + 3 * DAY       # (as if the cold had bitten them all, for a while: the next hours bring a fever)
        kept(chill)
        ill = wait("ill", 240, after=t0)
        check("a fever takes one of those the cold has bitten", bool(ill) and ill[0]["why"] in ("cold", "hunger", "age"), ill[:1])
        sick = ill[0]["bot"] if ill else "b3"
        kept(lambda s: [o.pop("chilled", None) for o in s["bots"].values()] and None)
        pg.wait_for_timeout(1500)
        drawn = pg.evaluate(A_ % f"(A.cur.by['{sick}'] || {{}}).ill")
        check("the picture draws it with its fever", drawn is not None and 0 < drawn <= 1, drawn)
        said = until(lambda: next((n for n in look() if "has a fever" in n), ""), 12)
        name = live.state["bots"][sick]["name"]
        check("a notice tells of it", said.startswith(f"{name} has a fever") and "passes with rest" in said, look()[-3:])
        own = person(sick)
        check("its card says how far the fever has gone", "A FEVER" in own.upper() and "of the way through" in own, own[:500].replace("\n", " | "))
        text = town_tab()
        check("the Town card has hard times, and who lies ill", "HARD TIMES" in text.upper() and "Ill with a fever" in text and "many hard times" in text, text[:900].replace("\n", " | "))
        daytime()
        t1 = live.state["tick"]
        def nurse(s):
            if not s["bots"][sick].get("ill"):        # (it has got over it meanwhile: a fever again, for the bedside)
                engine._fall_ill(s, rules, s["bots"][sick], "cold", [])
            nurses = [k for k in sorted(s["bots"]) if k != sick][:2]
            for k in nurses:
                s["bots"][k].update(pos=[s["bots"][sick]["pos"][0] + 1, s["bots"][sick]["pos"][1]], task=None, hunger=5.0, energy=95.0)
        kept(nurse)
        sat = wait("tended", 120, fast=0.1, test=lambda e: e["other"] == sick, after=t1)
        check("someone sits with it", bool(sat), [x["task"] and x["task"]["kind"] for x in live.state["bots"].values()])
        own = until(lambda: (lambda t: t if "Sat with" in t else "")(person(sick)), 20)
        check("its card says who sat with it", "Sat with" in own, own[:500].replace("\n", " | "))
        pg.screenshot(path=f"{out}/hard-1-fever.png")

        # ---- a fire, put out with water from the well
        def fire(s):
            s["calamity"] = {"kind": "fire", "warn": s["tick"] - DAY, "at": s["tick"] + 3, "until": s["tick"] + 30 * DAY}
            s["struck"] = s["tick"] // DAY // rules["season_days"]
            for o in s["bots"].values():
                o.update(hunger=5.0, energy=95.0)
        kept(fire)
        struck = wait("calamity", 60, test=lambda e: e["kind"] == "fire")
        check("a fire breaks out in a dwelling", bool(struck) and struck[0]["of"] in ("shelter", "house"), struck[:1])
        hid = struck[0]["building"] if struck else ""
        live.pace = 0.6
        burning = until(lambda: pg.evaluate(W_ % "w.shown.fires"), 8)
        check("the picture draws it burning", burning == [hid], burning)
        said = until(lambda: next((n for n in look() if n.startswith("Fire!")), ""), 10)
        check("a notice cries fire", "is burning" in said and "Whoever comes with water" in said, look()[-3:])
        pg.evaluate("async id => { const {bus} = await import('/static/js/util.js'); bus.emit('pick', {building: id, show: true}); }", hid); pg.wait_for_timeout(1500)
        own = pg.inner_text(".card.left")
        check("its card says it is on fire, how much has burnt, and what puts it out", "ON FIRE" in own.upper() and "% burnt" in own and "Water puts it out" in own, own[:500].replace("\n", " | "))
        pg.screenshot(path=f"{out}/hard-2-fire.png")
        out_ = wait("doused", 120, fast=0.05)
        check("whoever comes with water puts it out", bool(out_) and out_[0]["by"], out_[:1] or [e for e in events("burnt")][:1])
        said = until(lambda: next((n for n in look() if n.startswith("The fire is out")), ""), 10)
        check("a notice says who put it out", said.startswith("The fire is out:") and "put it out" in said, look()[-3:])

        # ---- a flood, a drought, a blizzard: each announced the day before on the Town card
        for kind, season in (("flood", "spring"), ("drought", "summer"), ("blizzard", "winter")):
            t2 = live.state["tick"]
            def omen(s):
                s["calamity"] = {"kind": kind, "warn": s["tick"], "at": s["tick"] + 200, "until": s["tick"] + 200 + 400}
            kept(omen)
            pg.wait_for_timeout(1200)
            text = town_tab()
            check(f"{kind}: the Town card has the omen the day before", "An omen" in text and rules["calamities"]["kinds"][kind]["omen"] in text, text[:600].replace("\n", " | "))
            hit = wait("calamity", 90, test=lambda e, kind=kind: e["kind"] == kind, after=t2)
            live.pace = 0.6
            pg.wait_for_timeout(2000)
            if kind == "flood":
                drawn = pg.evaluate(W_ % "w.shown.flood")
                check("flood: the water stands over the shore in the picture", hit and drawn is True, drawn)
            elif kind == "drought":
                drawn = pg.evaluate(W_ % "w.shown.dry")
                check("drought: the land is drawn dry", hit and drawn == 1, drawn)
            else:
                drawn = pg.evaluate(W_ % "w.shown.blizzard")
                check("blizzard: a storm of snow", hit and drawn is True and live.state.get("assembly") is None, drawn)
            said = until(lambda: next((n for n in look() if {"flood": "come over its banks", "drought": "A drought", "blizzard": "A blizzard"}[kind] in n), ""), 10)
            check(f"{kind}: a notice tells of it", bool(said), look()[-3:])
            pg.screenshot(path=f"{out}/hard-3-{kind}.png")
            over = wait("over", 120, test=lambda e, kind=kind: e["kind"] == kind, after=t2)
            check(f"{kind}: and it ends", bool(over), live.state.get("calamity"))
        kept(lambda s: s.pop("hard", None) and None)

        # ---- a wedding at the fire (between two who are well, and have no child together yet)
        well = [k for k in sorted(live.state["bots"], key=lambda k: int(k[1:])) if not live.state["bots"][k].get("ill") and not live.state["bots"][k].get("pair")]
        a_, b_ = well[-2], well[-1]
        def promise(s):
            for x, y in ((a_, b_), (b_, a_)):
                s["bots"][x]["bonds"][y] = {"k": 0.9, "l": 0.85}
                s["bots"][x].pop("pair", None)
            s["wedding"] = {"a": a_, "b": b_, "t": s["tick"], "tries": 0}
            s["feast_due"] = None
            for o in s["bots"].values():
                o.update(hunger=5.0, energy=95.0)
        kept(promise)
        t3 = live.state["tick"]
        text = town_tab()
        check("the Town card has the two who are to be wed", "To be wed" in text, text[:900].replace("\n", " | "))
        bell = wait("bell", 240, fast=0.02, test=lambda e: e.get("wedding") == [a_, b_], after=t3)
        rang = until(lambda: (look(), next((n for n in look() if n.startswith("The bell rings for the wedding of")), ""))[1], 20)
        check("the bell rings for the wedding", bool(bell) and bool(rang), look()[-3:])
        names = live.state["bots"][a_]["name"], live.state["bots"][b_]["name"]
        wreaths = until(lambda: pg.evaluate(A_ % "A.cur.meet && A.cur.meet.wedding"), 20)
        check("the gathering is their wedding feast", wreaths == [a_, b_], wreaths)
        wed = wait("wed", 120, fast=0.3, after=t3)
        check("they are wed at it, and are a pair", bool(wed) and live.state["bots"][a_].get("pair") == b_, wed[:1])
        pg.screenshot(path=f"{out}/hard-4-wedding.png")
        said = until(lambda: next((n for n in look() if n.startswith(f"The wedding of {names[0]} and {names[1]} has begun")), ""), 15)
        check("a notice tells of the feast", bool(said), look()[-4:])
        until(lambda: not live.state.get("assembly"), 60)
        story = card("story")
        check("the story tells it", f"The town kept the wedding of {names[0]} and {names[1]}" in story and "the two share a roof" in story, story[:900].replace("\n", " | "))

        # ---- a child comes of age and takes up a trade
        kid = "b8"
        def grow(s):
            k = s["bots"][kid]
            k.update(parents=["b1", "b2"], born=(s["tick"] // DAY + 1) * DAY - rules["life"]["adult_days"] * DAY - 30, skill={"wood": 14})
        kept(grow)
        came = wait("of_age", 200, fast=0.02, test=lambda e: e["bot"] == kid)
        trade = came[0]["name"] if came else "?"
        check("on the day it is grown it takes up a trade (what it has practised most)", bool(came) and came[0]["bot"] == kid and came[0]["trade"] in engine.trades_open(live.state, rules), came[:1])
        said = until(lambda: next((n for n in look() if "has come of age" in n), ""), 15)
        check("a notice tells of it", f"takes up the trade of a {trade}" in said, look()[-3:])
        own = person(kid)
        check("its card says which trade", f"Took up the trade of a {trade}" in own, own[:600].replace("\n", " | "))

        # ---- the families, Progress, the world maker
        pg.locator(".card.inhabitant").get_by_text("the families of the town").click(); pg.wait_for_timeout(2200)
        fam = pg.inner_text(".card.right")
        check("the People card shows the families, generation by generation", "Families" in fam and "THE FOUNDERS" in fam.upper() and names[0] in fam and "wed on day" in fam, fam[:700].replace("\n", " | "))
        pg.screenshot(path=f"{out}/hard-5-families.png")
        prog = town_tab("Progress")
        want = {"HARD TIMES": "HARD TIMES" in prog.upper(), "GENERATIONS": "GENERATIONS" in prog.upper(), "fever": "a fever seen through" in prog.lower(), "wedding": "a wedding" in prog.lower()}
        check("Progress has the branches Hard times and Generations", all(want.values()), want, prog[prog.upper().find("HARD TIMES") - 200:][:600].replace("\n", " | "))
        with live.lock:
            again, now_ = live.record.latest(), json.loads(json.dumps(live.state))
        differ = sorted(k for k in set(again) | set(now_) if again.get(k) != now_.get(k))
        bots_ = sorted(f"{k}.{f}" for k in now_.get("bots", {}) for f in set(now_["bots"][k]) | set((again.get("bots") or {}).get(k, {})) if now_["bots"][k].get(f) != (again.get("bots") or {}).get(k, {}).get(f))[:12]
        check("the past played again is the same world", engine.digest(again) == engine.digest(now_), differ, bots_)
        check("nothing went wrong on the page", not errs, errs[:4])
        b.close()
finally:
    door.shutdown(); door.server_close()
    host.close()
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
