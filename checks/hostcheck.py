"""The page on the network (version 6.6), in a real browser: one town, open twice. Once as the computer that runs it,
once as another device, which watches; and once more as another device of a town opened to all (--open).
  - the computer has every control, and Settings says where others can watch;
  - another device sees the town move, says "watching" by its name, and has no control it could not use: the speed
    shows but cannot be set, no Worlds button, no asking, no leading, no stranger, nothing to set for the town;
  - what it may do works: cards, the story, the past;
  - should it ask for a change all the same, the program refuses and the page says why;
  - what the computer changes shows on the other device; a town that is closed sends it to the welcome page, which
    offers nothing to press and shows the town again as soon as one is open;
  - its top fits every window width and a phone;
  - a town opened to all gives another device everything.
"Another device" is played by a second door to the same town whose server is told that nobody is near (on one
computer every request comes from that computer). Stand-in minds: no Tiiny is asked.
usage: hostcheck.py OUT"""
import json, os, shutil, sys, threading, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from playwright.sync_api import sync_playwright
from town import host as hosts, net, server
out = os.path.abspath(sys.argv[1]); HERE, THERE, OPEN = 18876, 18877, 18878
os.makedirs(out, exist_ok=True)
data = f"{out}/worlds"
shutil.rmtree(data, ignore_errors=True)
FAR = lambda client, here: False              # nobody is this computer: whoever asks is another device
host = hosts.Host(data, f"{out}/no-tiiny/config.json", pace=0.5)
doors = [server.serve(host, HERE, bind="127.0.0.1"), server.serve(host, THERE, bind="127.0.0.1", near=FAR), server.serve(host, OPEN, bind="127.0.0.1", near=FAR, open=True)]
doors[0].hosted = doors[1].hosted = doors[2].hosted = True       # (as if started without --local; the check itself stays on this computer)
for d in doors:
    threading.Thread(target=d.serve_forever, daemon=True).start()
errs, results = [], []
def check(what, ok, *more):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + what, *([] if ok and not more else more), flush=True)
def until(fn, secs, every=0.3):
    t0 = time.time()
    while time.time() - t0 < secs:
        got = fn()
        if got: return got
        time.sleep(every)
    return fn()
try:
    wid = host.create({"name": "Sharefield", "seed": 11, "minds": "stand-in", "bots": 6})
    live = host.open(wid)
    until(lambda: live.state["tick"] > live.record.first_tick() + 40, 60)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        def page(port):
            ctx = b.new_context(viewport={"width": 1500, "height": 900}, device_scale_factor=1, bypass_csp=True)
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(f"pageerror on {port}: " + str(e)))
            pg.on("console", lambda m: errs.append(f"console on {port}: " + m.text) if m.type == "error" and "403" not in m.text and "409" not in m.text else None)      # (a refusal, or a town that was just closed: what the check itself brings about)
            pg.goto(f"http://127.0.0.1:{port}/"); pg.wait_for_selector("#badge h1", timeout=30000); pg.wait_for_timeout(1800)
            return pg
        seen = lambda pg: pg.evaluate("""() => ({tag: [...document.querySelectorAll('#badge h1 .tag')].map(t => t.textContent), speed: [...document.querySelectorAll('#speed .btn')].map(b => b.disabled),
            on: [...document.querySelectorAll('#speed .btn.on')].map(b => b.dataset.pace), dock: [...document.querySelectorAll('#dock .btn')].map(b => b.dataset.card || b.id), body: document.body.className})""")
        own, far = page(HERE), page(THERE)
        a, f = seen(own), seen(far)
        check("the computer that runs it has the speed buttons and the Worlds button, and is not said to watch", a["tag"] == [] and a["speed"] == [False] * 5 and "worlds" in a["dock"] and "onlooker" not in a["body"], a)
        check("another device says “watching” by the town's name; its speed buttons show the speed and cannot be pressed; it has no Worlds button",
              f["tag"] == ["watching"] and f["speed"] == [True] * 5 and len(f["on"]) == 1 and "worlds" not in f["dock"] and "onlooker" in f["body"], f)
        t0 = far.evaluate("(async () => { const {A} = await import('/static/js/util.js'); return A.cur.t; })()")
        moved = until(lambda: far.evaluate("(async () => { const {A} = await import('/static/js/util.js'); return A.cur.t; })()") > t0 + 3, 20)
        check("the town moves on the other device", moved, t0)
        # ---- an inhabitant's card, on both
        bid = sorted(live.state["bots"])[0]
        for pg in (own, far):
            pg.evaluate("async id => { const {bus} = await import('/static/js/util.js'); bus.emit('pick', {bot: id, show: true}); }", bid)
            pg.wait_for_selector(".card.inhabitant", timeout=10000); pg.wait_for_timeout(900)
        card = lambda pg: pg.evaluate("""() => ({tabs: [...document.querySelectorAll('.card.inhabitant .tabs button')].map(b => b.textContent), ask: document.querySelectorAll('.card.inhabitant .link.ask').length,
            lead: document.querySelectorAll('.card.inhabitant .link.lead').length, name: (document.querySelector('.card.inhabitant h2') || {}).textContent})""")
        a, f = card(own), card(far)
        check("on the computer an inhabitant's card has Ask, “ask … something” and “lead …”", "Ask" in a["tabs"] and a["ask"] == 1 and a["lead"] == 1, a)
        check("on the other device the same card opens without them, and with everything there is to read", "Ask" not in f["tabs"] and f["ask"] == 0 and f["lead"] == 0 and {"About", "Diary", "Talks", "Friends", "Mind", "Life"} <= set(f["tabs"]) and f["name"] == a["name"], f)
        far.locator(".card.inhabitant .tabs button", has_text="Life").click(); far.wait_for_timeout(700)
        check("…its tabs can be read there", far.locator(".card.inhabitant .pane").inner_text().strip() != "", "")
        far.screenshot(path=f"{out}/host-1-watching.png")
        # ---- the cards on the right
        def right(pg, key):
            pg.evaluate(f"(async () => {{ const {{bus}} = await import('/static/js/util.js'); bus.emit('card', '{key}'); }})()"); pg.wait_for_timeout(1300)
            return pg.inner_text(".card.right")
        tf, to = right(far, "people"), right(own, "people")
        check("“come as someone new” is offered on the computer, not on the other device", "come as someone new" in to and "come as someone new" not in tf, tf[:120])
        tf, to = right(far, "story"), right(own, "story")
        check("the story can be read on the other device; questions to the town are asked on the computer",
              "Questions to the town are asked on the computer that runs it." in tf and far.locator(".card.right .asktown input").count() == 0 and own.locator(".card.right .asktown input").count() == 1 and len(tf) > 200, tf[:160].replace("\n", " | "))
        tf, to = right(far, "settings"), right(own, "settings")
        check("Settings on the computer say where others can watch, and that they change nothing", "other devices" in to.lower() and "can watch this town at" in to and "change nothing" in to and "--open" in to and "who thinks for this town" in to.lower(), to[-420:].replace("\n", " | "))
        check("Settings on the other device say that it is watching, and offer nothing that belongs to the town",
              "this device" in tf.lower() and "You are watching this town from another device" in tf and "who thinks for this town" not in tf.lower() and far.evaluate("document.getElementById('quick').disabled") is True
              and own.evaluate("document.getElementById('quick').disabled") is False, tf[-300:].replace("\n", " | "))
        check("…but what is this browser's own stays: the sound, thoughts over heads, the picture", far.locator(".card.right .house .btn:not([disabled])").count() >= 3 and far.locator("#snap").count() == 1, "")
        right(far, "tiiny"); right(far, "town")
        # ---- the past
        far.evaluate("(async () => { const {bus} = await import('/static/js/util.js'); const {A} = await import('/static/js/util.js'); bus.emit('seek', A.W.first + 20); })()"); far.wait_for_timeout(1500)
        check("the past can be gone back to on the other device", far.evaluate("(async () => { const {A} = await import('/static/js/util.js'); return [A.live, A.cur.t <= A.W.first + 25]; })()") == [False, True], "")
        far.evaluate("(async () => { const {bus} = await import('/static/js/util.js'); bus.emit('live'); })()"); far.wait_for_timeout(1200)
        # ---- asking for a change all the same
        pace = live.pace
        got = far.evaluate("(async () => { const {post} = await import('/static/js/util.js'); return await post('/api/pace', {pace: 1}); })()"); far.wait_for_timeout(900)
        said = far.inner_text("body")
        check("a change asked for from the other device all the same is refused, and the page says why", got.get("watching") is True and live.pace == pace and "Only the computer that runs this town can change things. This device is watching." in said, got)
        # ---- what the computer changes shows on the other device
        own.locator("#speed .btn[data-pace='0.5']").click()
        both = until(lambda: live.pace == 0.5 and seen(far)["on"] == ["0.5"], 12)
        check("the speed set on the computer shows on the other device", both, seen(far))
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{HERE}/api/worlds/close", data=b"{}", headers={"Content-Type": "application/json"}), timeout=30).read()      # (asked as the computer; its own page starts afresh at that)
        lobby = until(lambda: far.locator(".lobby").count() == 1 and "No town is open just now" in far.inner_text(".lobby"), 30)
        text = far.inner_text(".lobby") if far.locator(".lobby").count() else ""
        check("when the town is closed the other device is at the welcome page, which says so and offers nothing to press",
              lobby and "Sharefield" in text and far.locator(".lobby .acts .btn").count() == 0 and far.locator(".lobby .world .btn").count() == 0 and far.locator(".lobby .tiinychip").count() == 0, text[:300].replace("\n", " | "))
        far.screenshot(path=f"{out}/host-2-closed.png")
        host.open(wid)
        back = until(lambda: far.locator("#badge h1").count() == 1 and far.locator(".lobby").count() == 0 and "Sharefield" in far.inner_text("#badge h1"), 30)
        check("…and shows the town again by itself as soon as it is open", back, far.url)
        # ---- the top of the watching page at seven widths, and on a phone
        gaps = {}
        for wide in (780, 800, 1024, 1280, 1366, 1440, 1700):
            p2 = b.new_context(viewport={"width": wide, "height": 600}, device_scale_factor=1, bypass_csp=True).new_page()
            p2.goto(f"http://127.0.0.1:{THERE}/"); p2.wait_for_selector("#badge h1 .tag.look", timeout=20000); p2.wait_for_timeout(2200)
            gaps[wide] = p2.evaluate("""() => { const b = document.getElementById('badge').getBoundingClientRect(), r = document.getElementById('dock').getBoundingClientRect(); return Math.round(r.left - b.right); }""")
            p2.context.close()
        check("on the watching device too, the badge (with its “watching”) and the row of buttons leave each other alone at every width", all(g >= 8 for g in gaps.values()), gaps)
        phone = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, bypass_csp=True).new_page()
        phone.on("pageerror", lambda e: errs.append("pageerror on the phone: " + str(e)))
        phone.goto(f"http://127.0.0.1:{THERE}/"); phone.wait_for_selector("#badge h1 .tag.look", timeout=20000); phone.wait_for_timeout(2500)
        fits = phone.evaluate("""() => { const w = innerWidth, out = [...document.querySelectorAll('#badge, #dock .btn, #speed .btn, #badge h1 .tag')].filter(e => e.offsetWidth > 0)
            .map(e => e.getBoundingClientRect()).filter(r => r.left < -1 || r.right > w + 1).length; return {wide: document.documentElement.scrollWidth <= w + 1, out}; }""")
        check("on a phone the watching page fits the screen: nothing of its top or its bottom row lies outside", fits["wide"] and fits["out"] == 0, fits)
        phone.screenshot(path=f"{out}/host-3-phone.png")
        phone.context.close()
        # ---- a town opened to every device
        allp = page(OPEN)
        o = seen(allp)
        got = allp.evaluate("(async () => { const {post} = await import('/static/js/util.js'); return await post('/api/pace', {pace: 2}); })()")
        check("a town opened to all (--open) gives another device everything", o["tag"] == [] and o["speed"] == [False] * 5 and "worlds" in o["dock"] and got.get("ok") is True and host.live.pace == 2.0, o)
        to = right(allp, "settings")
        check("…and its Settings say so plainly", "Every device on your network can open this town" in to and "There is no password" in to, to[-300:].replace("\n", " | "))
        check("nothing went wrong on the pages", not errs, errs[:4])
        b.close()
finally:
    for d in doors:
        d.shutdown(); d.server_close()
    host.close()
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
