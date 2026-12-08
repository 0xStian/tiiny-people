"""After the city (version 7.1), in a real browser: Greatford, a stand-in town that is made a town and then a city
by the check itself (its state is set and kept, so that its past plays from there).
  - an evening on which the town fills an office: the count over the fire, a notice, a mark by the name of whoever
    was chosen, the office on the Town card, on that inhabitant's card and in the story of that assembly;
  - an evening on which a city decides on a great work: a notice, the work on the Town card as decided on;
  - the work is marked out and raised through its three stages: the Town card and the building's own card say which
    stage it is at and what it waits for, a notice tells of each stage, and the picture draws it at every stage;
  - finished, it changes what it says it changes, Progress has it as reached, and the Town card says what a great
    city still asks for.
Stand-in minds: no Tiiny is asked.
usage: workscheck.py OUT"""
import json, os, shutil, sys, threading, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from playwright.sync_api import sync_playwright
from town import engine, host as hosts, server
out = os.path.abspath(sys.argv[1]); PORT = 18889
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
    wid = host.create({"name": "Greatford", "seed": 11, "minds": "stand-in", "bots": 10, "weather": "none"})
    live = host.open(wid)
    DAY, rules = live.rules["day"], live.rules
    until(lambda: live.state["tick"] > live.record.first_tick() + 10, 60)
    def stands(s, kind, at, **more):
        hid = f"h{s['next']}"; s["next"] += 1
        s["buildings"][hid] = dict({"id": hid, "kind": kind, "pos": list(at), "done": True, "progress": 9999.0, "by": sorted(s["bots"])[0], "since": s["tick"], "name": "", "touched": s["tick"]}, **more)
        return s["buildings"][hid]
    with live.lock:                                 # a town from its first morning on: a meeting place, a store with everything, roofs for all; and everyone of a careful, hardworking nature
        s = live.state
        cx, cy = s["center"]
        free = [(x, y) for d, y, x in sorted((abs(x - cx) + abs(y - cy), y, x) for y in range(cy - 9, cy + 10) for x in range(cx - 9, cx + 10))
                if s["rows"][y][x] in ".," and f"{x},{y}" not in s["nodes"] and (x + y) % 2 == 0 and (x - cx) % 3 == 0 and abs(x - cx) + abs(y - cy) >= 2]
        spots = iter(free)
        stands(s, "meeting_place", next(spots))
        store = stands(s, "store", next(spots), goods={"food": 300, "wood": 200, "stone": 200, "bricks": 80, "iron": 20, "cloth": 20})
        for _ in range(4):
            stands(s, "shelter", next(spots))
        stands(s, "workshop", next(spots))
        s["age"] = 2
        for i, b in enumerate(sorted(s["bots"].values(), key=lambda b: int(b["id"][1:]))):
            b["traits"].update(careful=0.95, hardworking=0.9, sociable=0.7)
            b["tally"] = dict(b.get("tally") or {}, kept=3 if i == 3 else 2 if i == 6 else 0)
            b.update(hunger=10.0, energy=90.0)
        engine._memo.clear()
        live.record._snapshot(s)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        ctx = b.new_context(viewport={"width": 1500, "height": 900}, device_scale_factor=1, bypass_csp=True)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" and "409" not in m.text and "404" not in m.text else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_selector("#badge h1", timeout=30000); pg.wait_for_timeout(1500)
        notices = lambda: pg.evaluate("() => [...document.querySelectorAll('#notices .notice')].map(n => n.innerText)")
        seen = []                                    # every notice the page showed, kept as they come (each stays only for some seconds)
        def look():
            for n in notices():
                if n not in seen: seen.append(n)
            return seen
        def card(key, tab=None):
            pg.evaluate("async ([key, tab]) => { const {bus} = await import('/static/js/util.js'); if (key === 'town' && tab) bus.emit(tab === 'progress' ? 'progress' : 'sky'); else bus.emit('card', key); }", [key, tab])
            pg.wait_for_timeout(1300)
            return pg.inner_text(".card.right")
        def town_tab():
            pg.evaluate("(async () => { const {bus} = await import('/static/js/util.js'); bus.emit('progress'); })()"); pg.wait_for_timeout(700)
            pg.locator(".card.right .tabs button", has_text="Town").first.click(); pg.wait_for_timeout(1400)
            return pg.inner_text(".card.right")
        def to_evening(day):
            """Quickly on to shortly before that day's bell, then at a pace at which things can be seen."""
            live.pace = 0.02
            ok = until(lambda: live.state["tick"] >= day * DAY + rules["assembly"]["at"] - 6, 400, 0.1)
            live.pace = 0.4
            return ok
        events = lambda *kinds: live.record.events(0, live.state["tick"], kinds=list(kinds))

        # ---- an office is filled
        day = live.state["tick"] // DAY
        check("(the first evening has come)", to_evening(day), live.state["tick"])
        text = town_tab()
        check("before the first election the Town card lists the offices, with nobody in them", "OFFICES" in text.upper() and text.count("nobody yet") >= 2 and "Filled at an assembly" in text, text[:300].replace("\n", " | "))
        chosen = until(lambda: (look(), events("elected"))[1], 150)
        check("the town fills an office at its assembly: the speaker first", bool(chosen) and chosen[0]["office"] == "speaker" and chosen[0]["bot"] in ("b4", "b7") and chosen[0]["other"] in ("b4", "b7"), chosen[:1])
        e = chosen[0]
        name, other = live.state["bots"][e["bot"]]["name"], live.state["bots"][e["other"]]["name"]
        count = until(lambda: (lambda c: c if c and "speaker" in c["text"] else None)(pg.evaluate(W_ % "w.shown.count")), 8, 0.15)
        check("the count stands over the fire: who it is, and how many were for each", bool(count) and count["text"] == f"{name} is the town's speaker" and (count["yes"], count["no"]) == (e["yes"], e["no"]), count)
        pg.screenshot(path=f"{out}/works-1-elected.png")
        said = until(lambda: next((n for n in look() if "is the town’s speaker" in n), ""), 10)
        check("a notice tells of it, with what the office changes", said.startswith(f"{name} is the town’s speaker, chosen {e['yes']} to {e['no']} over {other}.") and "Quarrels brought before the town are settled more often" in said, look()[-3:])
        mark = until(lambda: pg.evaluate(A_ % f"(A.cur.by['{e['bot']}'] || {{}}).office"), 8)
        check("whoever was chosen wears the mark of the office by the name", mark == "speaker", mark)
        text = until(lambda: (lambda t: t if "until day" in t else "")(pg.inner_text(".card.right")), 15)       # (the card looks again every few world minutes)
        check("the Town card says who holds the office, since when and until when, and what it changes",
              "Speaker" in text and f"since day {day + 1}, until day {day + 1 + rules['season_days']}" in text and "whoever is far out on the land is sent word" in text and "Keeper of the store" in text, text[:500].replace("\n", " | "))
        pg.evaluate("async id => { const {bus} = await import('/static/js/util.js'); bus.emit('pick', {bot: id, show: true}); }", e["bot"])
        pg.wait_for_selector(".card.inhabitant", timeout=10000); pg.wait_for_timeout(900)
        own = pg.inner_text(".card.inhabitant")
        check("that inhabitant's card says so", f"The town’s speaker, chosen on day {day + 1} for a season." in own, own[:400].replace("\n", " | "))
        pg.locator(".card.inhabitant .tabs button", has_text="Life").click(); pg.wait_for_timeout(800)
        life = pg.inner_text(".card.inhabitant")
        check("…and its life tells of it", f"was chosen as the town’s speaker, {e['yes']} to {e['no']} over {other}" in life, life[-300:].replace("\n", " | "))
        until(lambda: not live.state.get("assembly"), 60)
        story = card("story")
        check("the story tells it with that evening's assembly", f"{name} was chosen as the town’s speaker, over {other}." in story and f"{e['yes']} for" in story and "Nothing was proposed" not in story.split("The town gathered")[1][:600], story[:500].replace("\n", " | "))

        # ---- a city decides on a great work
        with live.lock:                              # a city now, with its other offices filled, so that the next evening is free for a great work
            s = live.state                           # (a town with stone and bricks to spare has a tower within the day, and would choose its captain first)
            s["age"] = 3
            others = [k for k in sorted(s["bots"]) if k != e["bot"]]
            for key, who in (("keeper", others[0]), ("captain", others[1])):
                s["offices"][key] = {"bot": who, "t": s["tick"], "until": s["tick"] + 30 * DAY}
            engine._memo.clear()
            live.record._snapshot(s)
        check("(the next evening has come)", to_evening(day + 1), live.state["tick"])
        voted = until(lambda: (look(), [c for c in events("custom") if c.get("work")])[1], 150)
        check("a city decides on a great work at its assembly", bool(voted) and voted[0]["kept"] and voted[0]["work"] in ("lighthouse", "mill", "school") and live.state["works"]["wanted"] == voted[0]["work"], voted[:1])
        work, a = voted[0]["work"], voted[0]["a"]
        said = until(lambda: next((n for n in look() if "has decided on a great work" in n), ""), 10)
        check("a notice tells of it, and of what the work will change", f"proposed to build {a}" in said and "Once it stands," in said, look()[-3:])
        text = until(lambda: (lambda t: t if "GREAT WORKS" in t.upper() else "")(town_tab()), 20)
        check("the Town card has it as decided on", "decided on: its place is still to be marked out" in text or "stage 1 of 3" in text, text[:700].replace("\n", " | "))

        # ---- marked out, and raised in three stages
        live.pace = 0.03
        site = until(lambda: engine.work_of_town(live.state, rules, work), 300)
        check("someone marks out its place", bool(site), [x["task"] and x["task"]["kind"] for x in live.state["bots"].values()])
        hid = site["id"]
        def last_stroke():
            """Everything is there and all but the last stroke is done (the check's own doing): the next one who works on it finishes the stage."""
            with live.lock:
                bld = live.state["buildings"][hid]
                job = engine.job_of(bld)
                job["need"], job["progress"] = {}, engine.work_of(rules, bld) - 1
                bld["touched"] = live.state["tick"]
                engine._memo.clear()
                live.record._snapshot(live.state)
        live.pace = 0.4
        pg.evaluate("async id => { const {bus} = await import('/static/js/util.js'); bus.emit('pick', {building: id, show: true}); }", hid); pg.wait_for_timeout(1500)
        own = pg.inner_text(".card.left")
        check("its own card says that it is a great work, at its first stage, and what it will change", "A GREAT WORK: STAGE 1 OF 3" in own.upper() and "Once it stands," in own and "1. Its first storey: being built" in own, own[:500].replace("\n", " | "))
        pg.screenshot(path=f"{out}/works-2-site.png")
        live.pace = 0.05
        for level in (1, 2, 3):
            last_stroke()
            done = until(lambda: (look(), (lambda bld: bld["done"] and bld.get("level", 0) >= level and (level == 3 or bld.get("up")))(live.state["buildings"][hid]))[1], 240, 0.2)
            bld = live.state["buildings"][hid]
            check(f"stage {level} is finished by whoever works on it next" + ("" if level == 3 else ", and the next stage begins: it waits for what it takes"),
                  done and (level == 3 or (bld["up"]["level"] == level + 1 and set(bld["up"]["need"]) == set(rules["works"]["stages"][level]["cost"])
                                           and all(n <= rules["works"]["stages"][level]["cost"][r] for r, n in bld["up"]["need"].items()))), (bld.get("level"), bld.get("up")))       # (some of it may be there already: they are quick)
            live.pace = 0.4
            pg.wait_for_timeout(1800)
            shown = pg.evaluate(A_ % f"(b => b && [b.level, b.of, b.up ? b.up.level : null])(A.cur.buildings.find(x => x.id === '{hid}'))")
            check(f"…and the picture has it at stage {level}", shown == [level, 3, level + 1 if level < 3 else None], shown)
            pg.screenshot(path=f"{out}/works-3-stage{level}.png")
            live.pace = 0.05
        live.pace = 0.4
        said = until(lambda: next((n for n in look() if "stands, finished" in n), ""), 12)
        check("a notice tells that it stands, and what holds from now on", said.startswith(a[0].upper() + a[1:] + " stands, finished:") and "From now on" in said and any("Stage 2 of 3" in n for n in look()), look()[-4:])
        check("it changes what it says it changes", bool(engine.work_done(live.state, rules, work)) and engine.works_done(live.state, rules) == [work] and live.state.get("feast_due", "").startswith("the feast for the "), live.state.get("works"))
        own = until(lambda: (lambda t: t if "FINISHED" in t.upper() else "")(pg.inner_text(".card.left")), 12)
        check("its card says that it is finished, and what it changes since", "A GREAT WORK, FINISHED" in own.upper() and "Since it stands:" in own, own[:400].replace("\n", " | "))
        text = until(lambda: (lambda t: t if "stands, finished" in t else "")(town_tab()), 20)
        check("the Town card has it as finished, and says what a great city still asks for",
              "Since it stands:" in text and "To be a great city it still needs 24 inhabitants (it has 10)" in text and "a great work" not in text.split("To be a great city")[1].split(".")[0] and "a speaker" not in text.split("To be a great city")[1].split(".")[0],
              text[:400].replace("\n", " | "))
        prog = card("town", "progress")
        check("Progress has the fifth stage, the great work as reached and the office as held", "great city" in prog.lower() and a.partition(" ")[2] in prog.lower() and "a speaker" in prog.lower(), prog[:300].replace("\n", " | "))
        check("the past played again is the same world", engine.digest(live.record.latest()) == engine.digest(live.state), "")
        check("nothing went wrong on the page", not errs, errs[:4])
        b.close()
finally:
    door.shutdown(); door.server_close()
    host.close()
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
