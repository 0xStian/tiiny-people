"""Whoever watches (version 7.0), in a real browser: one town, open on the computer that runs it and on another device.
  - the Town card has a Sky tab: a town to which nothing has happened, and the six deeds that can be done to it;
  - a sign is sent: it stands in the sky, a notice tells of it, the tab says that today's deed is done, and a second
    deed is refused, on the page and by the program;
  - another device sees all of it and can do none of it;
  - once they believe, one of them asks aloud for what the town is short of: a star over its head, a notice with
    "Grant it", a mark on the Town button, the wish on the Sky tab;
  - granted, a crate lies by the fire, the food is in the store, and the town's story tells all of it in order;
  - the past shows the sign again, and offers no deed;
  - a shrine, once it stands, is where the next wish is spoken; Progress has a branch for all this.
"Another device" is played by a second door to the same town whose server is told that nobody is near. Stand-in
minds: no Tiiny is asked.
usage: skycheck.py OUT"""
import json, os, shutil, sys, threading, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from playwright.sync_api import sync_playwright
from town import engine, host as hosts, server
out = os.path.abspath(sys.argv[1]); HERE, THERE = 18886, 18887
os.makedirs(out, exist_ok=True)
data = f"{out}/worlds"
shutil.rmtree(data, ignore_errors=True)
FAR = lambda client, here: False              # nobody is this computer: whoever asks is another device
host = hosts.Host(data, f"{out}/no-tiiny/config.json", pace=0.5)
doors = [server.serve(host, HERE, bind="127.0.0.1"), server.serve(host, THERE, bind="127.0.0.1", near=FAR)]
for d in doors:
    threading.Thread(target=d.serve_forever, daemon=True).start()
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
    wid = host.create({"name": "Skyfield", "seed": 11, "minds": "stand-in", "bots": 8, "weather": "usual"})
    live = host.open(wid)
    DAY, rule = live.rules["day"], live.rules["watcher"]
    until(lambda: live.state["tick"] > live.record.first_tick() + 30, 60)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        def page(port):
            ctx = b.new_context(viewport={"width": 1500, "height": 900}, device_scale_factor=1, bypass_csp=True)
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(f"pageerror on {port}: " + str(e)))
            pg.on("console", lambda m: errs.append(f"console on {port}: " + m.text) if m.type == "error" and "403" not in m.text and "409" not in m.text and "404" not in m.text else None)      # (a refusal the check itself brings about)
            pg.goto(f"http://127.0.0.1:{port}/"); pg.wait_for_selector("#badge h1", timeout=30000); pg.wait_for_timeout(1800)
            return pg
        def sky(pg):
            pg.evaluate("(async () => { const {bus} = await import('/static/js/util.js'); bus.emit('sky'); })()")
            pg.wait_for_selector(".card.right .deeds", timeout=10000); pg.wait_for_timeout(900)
            return pg.inner_text(".card.right")
        deeds = lambda pg: pg.evaluate("() => [...document.querySelectorAll('.card.right .deeds button')].map(b => [b.dataset.deed, b.disabled, b.title])")
        notices = lambda pg: pg.evaluate("() => [...document.querySelectorAll('#notices .notice')].map(n => n.innerText)")
        post = lambda pg, path, body: pg.evaluate("async ([path, body]) => { const {post} = await import('/static/js/util.js'); return await post(path, body); }", [path, body])
        own, far = page(HERE), page(THERE)

        # ---- a town to which nothing has happened
        text = sky(own)
        tabs = own.evaluate("() => [...document.querySelectorAll('.card.right .tabs button')].map(b => b.textContent)")
        check("the Town card has a third tab, Sky", tabs[:3] == ["Town", "Progress", "Sky"], tabs)        # (and since 7.3 a fourth, Ours)
        check("it says that nobody in the town knows that anyone watches, and that nobody asks for anything yet",
              "Nobody in Skyfield knows that anyone watches" in text and "One a day: today’s is still to be done." in text and "Nothing yet: rain is only rain." in text, text[:400].replace("\n", " | "))
        got, now = deeds(own), engine.weather(live.state, live.rules)["sky"]
        check("the six deeds are there: rain, a clear sky, food, wood, stone, a sign", [d[0] for d in got] == ["rain", "clear", "gift:food", "gift:wood", "gift:stone", "sign"], got)
        off = {d[0]: d[1] for d in got}
        check("each can be done unless the sky is that way already (and the button says why not)",
              off["rain"] == (now in engine.FALLS) and off["clear"] == (now == "clear") and not off["sign"] and not off["gift:food"] and all(d[2] for d in got), (now, got))
        own.screenshot(path=f"{out}/sky-1-tab.png")

        # ---- a sign
        day0 = live.state["tick"] // DAY
        own.locator(".card.right .deeds button[data-deed='sign']").click()
        done = until(lambda: (live.state.get("watch") or {}).get("deeds") == 1, 15)
        kind = ((live.state.get("watch") or {}).get("sign") or {}).get("kind")
        check("pressed, the sign is sent: the world has it as a deed", done and kind in ("rainbow", "comet"), live.state.get("watch"))
        shown = until(lambda: own.evaluate(W_ % "w.shown.sky") == kind, 15)
        check("it stands in the sky of the picture, on the computer and on the other device", shown and until(lambda: far.evaluate(W_ % "w.shown.sky") == kind, 15), kind)
        own.wait_for_timeout(1500)
        own.screenshot(path=f"{out}/sky-2-sign.png")
        said = " ".join(notices(own))
        check("a notice tells of it, and how many saw it", ("A rainbow stands over the town" in said or "A light with a long tail crosses the night sky" in said) and ("saw it." in said or "Nobody was awake" in said), said[:300])
        text = until(lambda: (lambda t: t if "Done for today" in t else "")(own.inner_text(".card.right")), 12)
        got = deeds(own)
        check("the tab says that today's deed is done, and every deed is greyed out", "Done for today. The next one tomorrow." in text and all(d[1] for d in got), got)
        check("it shows what they make of it, and tells of the deed under “Lately”", "WHAT THEY MAKE OF IT" in text.upper() and ("whether someone does" in text or "Rain is only rain" in text) and "LATELY" in text.upper() and "saw it" in text, text[-500:].replace("\n", " | "))
        r = post(own, "/api/deed", {"deed": "gift", "what": "food"})
        check("a second deed on the same day is refused by the program too", r.get("error") == "You have done your deed for today." and live.state["watch"]["deeds"] == 1, r)

        # ---- the other device
        text = sky(far)
        got = deeds(far)
        check("another device reads the same tab, and can do no deed", "Deeds are done on the computer that runs the town." in text and len(got) == 6 and all(d[1] for d in got), text[:300].replace("\n", " | "))
        r = post(far, "/api/deed", {"deed": "sign"})
        check("…and should it ask all the same, the program refuses", r.get("watching") is True, r)

        # ---- the next morning: they believe, and the town is short of food
        live.pace = 0.02
        morning = until(lambda: live.state["tick"] // DAY > day0 and 450 <= live.state["tick"] % DAY < 700, 240)
        live.pace = 0.5
        check("(the next morning has come)", morning, live.state["tick"])
        with live.lock:
            for bot in live.state["bots"].values():
                bot["belief"], bot["pack"] = 0.9, {k: v for k, v in bot["pack"].items() if k != "food"}
                bot["hunger"] = min(bot["hunger"], 30.0)
            for h in live.state["buildings"].values():
                if h.get("goods"):
                    h["goods"]["food"] = 0
            engine._memo.clear()
            live.record._snapshot(live.state)          # (the check's own doing: from here on the past plays from this moment)
        own.reload(); own.wait_for_selector("#badge h1", timeout=30000); own.wait_for_timeout(1500)
        sky(far); text = sky(own)
        check("a town that believes: the tab counts them, and says that it is certain", "8 of the 8 grown inhabitants of Skyfield believe that someone watches over it" in text and "that someone watches, and answers · 8" in text, text[:300].replace("\n", " | "))
        left = deeds(own)
        check("a new day: today's deed is there to be done again", not next(d for d in left if d[0] == "sign")[1], left)

        def ask():                                  # one of them who has nothing to do sets out to ask (as the stand-in minds would in time)
            with live.lock:
                if engine.wishes(live.state, live.rules) or any(c.get("intent", "").startswith("wish:") for c in live.extra) or any(x["task"] and x["task"]["kind"] == "wish" for x in live.state["bots"].values()):
                    return True
                for bid in sorted(live.state["bots"]):
                    bot = live.state["bots"][bid]
                    opt = next((o for o in engine.options(live.state, live.rules, bid) if o["group"] == "wish"), None) if engine.free(bot) else None
                    if opt:
                        live.extra.append({"bot": bid, "intent": opt["id"], "model": "check"})
                        return True
            return False
        check("one of them can ask for something", until(ask, 40), [b["task"] and b["task"]["kind"] for b in live.state["bots"].values()])
        asking = until(lambda: next((x["id"] for x in live.state["bots"].values() if x["task"] and x["task"]["kind"] == "wish" and not x["task"]["path"]), None), 120)
        star = until(lambda: own.evaluate(W_ % "w.shown.signs").get(asking) == "wish", 10, 0.15) if asking else False
        check("while it stands and asks, a star is over its head", star, asking)
        wish = until(lambda: (engine.wishes(live.state, live.rules) or [None])[0], 60)
        check("the wish is the world's: for food, which the town is short of", wish and wish["kind"] == "food" and wish["bot"] == asking, wish)
        name = live.state["bots"][wish["bot"]]["name"]
        said = until(lambda: next((n for n in notices(own) if "asks whoever watches over the town for food for the town, aloud, by the fire." in n), ""), 12)
        check("a notice tells of it and offers to grant it", said.startswith(name) and "Grant it" in said and "Show me" in said, notices(own))
        there = until(lambda: next((n for n in notices(far) if "asks whoever watches over the town" in n), ""), 12)
        check("the other device is told too, without the offer", bool(there) and "Grant it" not in there, notices(far))
        mark = until(lambda: own.evaluate("() => { const b = document.querySelector('#dock [data-card=town]'); return [b.classList.contains('wished'), b.title, getComputedStyle(b.querySelector('.wishmark')).display, (r => Math.round(r.left))(b.querySelector('.wishmark svg').getBoundingClientRect()) - (r => Math.round(r.left))(b.querySelector('.wishmark').getBoundingClientRect())]; }"), 8)
        check("the Town button shows that a wish waits: a star in a mark at its corner", mark[0] and "a wish waits" in mark[1] and mark[2] != "none" and 0 <= mark[3] <= 8, mark)
        text = until(lambda: (lambda t: t if "Asks for food for the town" in t else "")(own.inner_text(".card.right")), 12)
        grant = own.evaluate("() => [...document.querySelectorAll('.card.right button[data-wish]')].map(b => [b.dataset.wish, b.disabled, b.title])")
        check("the Sky tab lists the wish, with who asked and a button to grant it", bool(text) and name in text and grant == [[wish["id"], False, grant[0][2]]] and "It is today’s deed." in grant[0][2], grant)
        own.screenshot(path=f"{out}/sky-3-wish.png")
        text = until(lambda: (lambda t: t if "Asks for food for the town" in t else "")(far.inner_text(".card.right")), 12)
        check("the other device sees the wish and has no button for it", bool(text) and far.locator(".card.right button[data-wish]").count() == 0, text[:200])
        r = post(far, "/api/grant", {"wish": wish["id"]})
        check("…and is refused if it asks all the same", r.get("watching") is True and engine.wishes(live.state, live.rules), r)

        # ---- granted
        food = lambda: sum((h.get("goods") or {}).get("food", 0) for h in live.state["buildings"].values()) + sum(x["pack"].get("food", 0) for x in live.state["bots"].values())
        had = food()
        own.locator(f".card.right button[data-wish='{wish['id']}']").click()
        gone = until(lambda: not engine.wishes(live.state, live.rules), 15)
        gift = (live.state.get("watch") or {}).get("gift") or {}
        check("granted, the wish is answered with a gift of food by the fire", gone and gift.get("what") == "food" and gift.get("n") == rule["gift"]["food"] and food() >= had + rule["gift"]["food"] - 4, (gift, had, food()))
        crate = until(lambda: own.evaluate(W_ % "w.shown.gift") == "food", 12)
        own.evaluate("async pos => { const w = await import('/static/js/world.js'); w.lookAt({pos}, 2.2); }", gift.get("pos") or live.state["center"]); own.wait_for_timeout(2600)
        check("a crate lies by the fire in the picture", crate and until(lambda: far.evaluate(W_ % "w.shown.gift") == "food", 12), own.evaluate(W_ % "w.shown.gift"))
        own.screenshot(path=f"{out}/sky-4-crate.png")
        said = until(lambda: next((n for n in notices(own) if "asked for has come: food for the town." in n), ""), 12)
        check("a notice tells that what was asked for has come", said.startswith(f"What {name} asked for has come"), notices(own))
        mark = until(lambda: (lambda m: m if not m[0] else None)(own.evaluate("() => { const b = document.querySelector('#dock [data-card=town]'); return [b.classList.contains('wished'), b.title]; }")), 8)
        text = until(lambda: (lambda t: t if "Done for today" in t else "")(own.inner_text(".card.right")), 12)
        check("the mark is gone, the wish is off the tab, and granting it was the day's deed", mark and mark[1] == "Town" and "Asks for food" not in text and "Done for today" in text and "in answer to a wish" in text, (mark, text[-400:].replace("\n", " | ")))
        heard = live.state["bots"][wish["bot"]]
        check("whoever asked believes more than before, and is moved", heard["belief"] > 0.9 and (heard.get("feel") or [""])[0] == "heard" and heard.get("tally", {}).get("granted") == 1, (heard["belief"], heard.get("feel")))

        # ---- the story, the card, Progress
        own.evaluate("(async () => { const {bus} = await import('/static/js/util.js'); bus.emit('card', 'story'); })()"); own.wait_for_selector(".card.right .item", timeout=15000); own.wait_for_timeout(800)
        own.locator(".card.right button", has_text="The sky").first.click(); own.wait_for_timeout(900)
        story = own.inner_text(".card.right")
        check("the town's story tells it under “The sky”: the wish, the crate, the answer", "asked whoever watches for food for the town, aloud, by the fire" in story and f"A crate with {rule['gift']['food']} food lay by the fire, and nobody had brought it" in story
              and "had asked for came: food for the town" in story and "It was granted." in story and "in answer to a wish" in story, story[:700].replace("\n", " | "))
        own.evaluate("async id => { const {bus} = await import('/static/js/util.js'); bus.emit('pick', {bot: id, show: true}); }", wish["bot"])
        own.wait_for_selector(".card.inhabitant", timeout=10000); own.wait_for_timeout(1000)
        card = own.inner_text(".card.inhabitant")
        check("its card says what it believes", "Is certain that someone watches over the town, and answers." in card, card[:400].replace("\n", " | "))
        own.locator(".card.inhabitant .tabs button", has_text="Life").click(); own.wait_for_timeout(900)
        life = own.inner_text(".card.inhabitant")
        check("…and its life tells that it asked and was answered", "asked whoever watches over the town for food for the town, and it came" in life, life[-300:].replace("\n", " | "))
        own.evaluate("(async () => { const {bus} = await import('/static/js/util.js'); bus.emit('progress'); })()"); own.wait_for_selector(".card.right details.pbr", timeout=10000); own.wait_for_timeout(900)
        prog = own.inner_text(".card.right")
        check("Progress has a branch for it", "WHOEVER WATCHES" in prog.upper() and "omething nobody can explain" in prog and "wish answered" in prog, prog[:200].replace("\n", " | "))

        # ---- the past
        sent = next(e for e in live.record.events(0, live.state["tick"], kinds=["deed"]) if e["deed"] == "sign")
        own.evaluate("async t => { const {bus} = await import('/static/js/util.js'); bus.emit('seek', t); }", sent["t"] + 20); own.wait_for_timeout(2500)
        back = own.evaluate(A_ % "[A.live, A.cur.t, (A.cur.watch || {}).sign ? A.cur.watch.sign.kind : null]")
        check("gone back to the day of the sign, it stands in the sky again", back[0] is False and back[2] == sent["sign"] and own.evaluate(W_ % "w.shown.sky") == sent["sign"], back)
        text = sky(own)
        check("…and the Sky tab offers no deed in the past", "You are looking at the past: a deed is done in the present." in text and all(d[1] for d in deeds(own)), text[:260].replace("\n", " | "))
        own.evaluate("(async () => { const {bus} = await import('/static/js/util.js'); bus.emit('live'); })()"); own.wait_for_timeout(1500)

        # ---- a shrine
        with live.lock:
            s = live.state
            cx, cy = engine.hearth(s)
            spot = next([cx + dx, cy + dy] for dx, dy in ((3, 1), (3, -1), (-3, 1), (2, 3), (-2, 3), (4, 0), (0, 4)) if s["rows"][cy + dy][cx + dx] != live.rules["terrain"]["water"]["char"]
                        and not any(h["pos"] == [cx + dx, cy + dy] for h in s["buildings"].values()))
            s["buildings"]["h990"] = {"id": "h990", "kind": "shrine", "pos": spot, "done": True, "progress": 9999.0, "by": wish["bot"], "since": s["tick"], "name": "", "touched": s["tick"]}
            for bot in s["bots"].values():
                bot.pop("wished", None)
                bot["pack"].pop("food", None)
            for h in s["buildings"].values():      # (short of food again: a town that lacks nothing would ask for a sign, and whoever is certain needs none)
                if h.get("goods"):
                    h["goods"]["food"] = 0
            s["watch"]["wished"] = -1
            one = s["bots"][sorted(s["bots"])[0]]       # (one of them has nothing to do just now: only then does the world say what it could do)
            one["task"] = None; one.pop("pause", None)
            engine._memo.clear()
            live.record._snapshot(s)
            opts = [o for o in engine.options(s, live.rules, one["id"]) if o["group"] == "wish"]
        check("with a shrine standing, the next wish is spoken there", bool(opts) and all(o["text"].endswith("at the shrine") and max(abs(o["spot"][0] - spot[0]), abs(o["spot"][1] - spot[1])) == 1 for o in opts), opts[:1])
        own.reload(); own.wait_for_selector("#badge h1", timeout=30000); own.wait_for_timeout(1500)
        text = sky(own)
        check("the Sky tab says that the town has a shrine", "The town has built a shrine: wishes are spoken there." in text, text[-600:].replace("\n", " | "))
        own.evaluate("async id => { const {bus} = await import('/static/js/util.js'); bus.emit('pick', {building: id, show: true}); }", "h990"); own.wait_for_timeout(2600)
        own.screenshot(path=f"{out}/sky-5-shrine.png")
        tip = own.inner_text(".card.left") if own.locator(".card.left").count() else ""
        check("the shrine has a card of its own", "shrine" in tip.lower(), tip[:200].replace("\n", " | "))
        check("nothing went wrong on the pages", not errs, errs[:4])
        b.close()
finally:
    for d in doors:
        d.shutdown(); d.server_close()
    host.close()
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
