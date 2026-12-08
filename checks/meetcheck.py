"""Meeting them, in a browser against the stand-in Tiiny: Hearthside on a summer evening, a quarter past seven. A dog
has taken to one of them and has a name; one has earned a byname; five are still up by the fire.
The dog is in the picture, at its owner's side; the owner's card says so. A question is asked on that card and
answered, and is still there when the card is opened again; a dream is sent (a notice, the card, the story), and
no second one that day. At half past seven the oldest by the fire tells a day of the town's past, and the story
has it. The story's cards for the byname, the dog and the dream. On a phone too. About three minutes.
usage: meetcheck.py OUT"""
import json, os, shutil, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import bots as botlib
from town import engine, host, record, society
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18828
os.makedirs(out, exist_ok=True)
idle = lambda left: {"kind": "idle", "arg": "", "path": [], "left": left, "wait": 0}

data = f"{out}/hearthside"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data, exist_ok=True)
rules = host.rules_for({"classic": True, "bots": 10, "season": "summer", "weather": "none", "wolves": "none"})
rec, s = record.Record.create(os.path.join(data, "town.db"), 7, rules, "Hearthside")
day = rules["day"]
s["age"] = 1
ids = sorted(s["bots"], key=lambda k: int(k[1:]))
homes = []
for kind in ("shelter", "store", "field", "workshop", "meeting_place", "shelter", "shelter", "house"):
    hid = f"h{s['next']}"; s["next"] += 1
    b = s["buildings"][hid] = {"id": hid, "kind": kind, "pos": list(engine._site_for(s, rules, kind)), "done": True, "progress": 9999.0, "by": ids[len(s["buildings"]) % len(ids)], "since": 0, "name": "", "touched": 0}
    engine._memo.clear()
    if kind == "store": b["goods"] = {"food": 160, "wood": 60, "stone": 40}
    if kind == "house": b.update(level=1, owners=[ids[0]])
    if kind in ("shelter", "house"): homes.append(hid)
    if kind == "field": b.update(planted=0, grown=600)
t = s["tick"] = 8 * day + society.Thoughts.TALE_AT - 15
fire = next(b["pos"] for b in s["buildings"].values() if b["kind"] == "meeting_place")
spots = [(-2, 1), (-1, 2), (1, 2), (2, 1), (2, -1)]
for i, k in enumerate(ids):
    b = s["bots"][k]
    home = s["buildings"][homes[-1] if i == 0 else homes[i % (len(homes) - 1)]]
    b.update(hunger=8.0, energy=92.0, pack={"food": 4}, home=home["id"], born=t - (700 if i == 2 else 300) * day, walked=t, looked=t)
    if i < 5: b.update(pos=[fire[0] + spots[i][0], fire[1] + spots[i][1]], task=idle(120))
    else: b.update(pos=list(home["pos"]), energy=40.0, task={"kind": "rest", "arg": "", "path": [], "left": 10 ** 6, "wait": 0})
    for o in ids:
        if o != k: b["bonds"][o] = {"k": 0.3, "l": 0.2}
owner, finder, teller = ids[0], ids[1], ids[2]
s.setdefault("beasts", {})["d1"] = {"id": "d1", "kind": "dog", "pos": [s["bots"][owner]["pos"][0] + 1, s["bots"][owner]["pos"][1]], "owner": owner, "name": "Bramble", "since": t - 2 * day}
s["bots"][finder]["title"] = "the Finder"
s["titles"] = {"finder": finder}
he = botlib.pro(s["bots"][finder])["he"]
past = [{"k": "chronicle", "day": 2, "text": "The store was finished, and in the evening the whole town stood by it and was glad.", "t": 3 * day - 1},
        {"k": "titled", "bot": finder, "key": "finder", "title": "the Finder", "was": "the Curious", "why": f"{he} has found two places out on the land that nobody knew of", "t": t - 300},
        {"k": "dog", "what": "stays", "bot": owner, "dog": "d1", "name": "", "t": t - 240}]
with rec.lock:
    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(3 * day - 1),)); rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
    for e in past:
        rec.db.execute("INSERT INTO events (tick, kind, bot, data) VALUES (?, ?, ?, ?)", (e["t"], e["k"], e.get("bot", ""), json.dumps(e)))
    rec.db.commit()
rec._snapshot(s)
rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.3); rec.set_setting("quick", False)
N = {k: b["name"] for k, b in s["bots"].items()}
SEX = {k: b["sex"] for k, b in s["bots"].items()}
center = s["center"]
rec.close()

checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))
fake = FakeTiiny(running=())
fake.vary = True
fake.lean = {"idle": 900, "sleep": 0.01}
cfg = fake.config(out)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "town", "--port", str(PORT), "--data", data, "--tiiny-config", cfg, "--no-browser"], stdout=open(f"{out}/meet-server.log", "w"), stderr=subprocess.STDOUT)
print(f"prepared: Hearthside on the evening of day 9; {N[owner]} has a dog, {N[finder]} is called the Finder, {N[teller]} is the oldest by the fire", flush=True)
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        notes = lambda: " | ".join(pg.locator("#notices .notice").all_inner_texts())
        seen = []
        def wait(expr, secs, what, of=None, every=200):
            t0 = time.time()
            while time.time() - t0 < secs:
                n = notes()
                if n and (not seen or seen[-1] != n): seen.append(n)
                got = (of or W)(expr)
                if got: return got
                pg.wait_for_timeout(every)
            print(f"  (waited {secs} s in vain for: {what})", flush=True)
            return None
        heard = lambda: " || ".join(seen + [notes()])
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        post("/api/pace", {"hold": True})
        # (whatever is said to everyone is noted as it is shown: the story by the fire lasts a few seconds, and the check may be looking elsewhere just then)
        pg.evaluate("import('/static/js/util.js').then(m => { window.__loud = []; setInterval(() => { for (const b of (m.A.cur && m.A.cur.bots) || []) if (b.said && b.said_to === 'all' && !window.__loud.some(x => x.said === b.said)) window.__loud.push({id: b.id, said: b.said}); }, 100); })")
        frame = get("/api/frame")
        dog = [q for q in frame.get("beasts") or [] if q["kind"] == "dog"]
        check("the page is told of the dog: whose it is and what it is called", [(q["owner"], q["name"]) for q in dog] == [(owner, "Bramble")], str(dog))
        W(f"(w.cam.follow = false, w.flyTo({fire[0]}, {fire[1]}), w.zoomTo(2.1))"); pg.wait_for_timeout(2600)
        check("and draws it", W("w.shown.beasts")["d1"] == "dog", str(W("w.shown.beasts")))
        pg.screenshot(path=f"{out}/meet-01-fire.png")
        # ---- the owner's card: the dog, a question, a dream
        pg.evaluate(f"import('/static/js/cards/character.js').then(m => m.openCharacter('{owner}'))"); pg.wait_for_timeout(1500)
        card = lambda: pg.inner_text(".card.left")
        him = botlib.pro({"sex": SEX[owner]})["him"]
        check("the owner's card says so", f"Has a dog, Bramble, that follows {him} everywhere." in card(), card()[:500])
        check("the card says where to ask", pg.locator(".card.left .who .ask").count() == 1 and [t for t in pg.locator(".card.left .tab").all_inner_texts()][:2] == ["About", "Ask"], str(pg.locator(".card.left .tab").all_inner_texts()))
        pg.locator(".card.left .who .ask").click(); pg.wait_for_timeout(900)
        q = pg.locator(".card.left .meet input").first
        check("the Ask tab has a field for a question, and the tab stands at the top of the card", q.get_attribute("placeholder") == f"Ask {N[owner]} something…" and not q.is_disabled()
              and pg.evaluate("(() => { const c = document.querySelector('.card.left'), s = c.querySelector('.stick'); return s.getBoundingClientRect().top - c.getBoundingClientRect().top < 6; })()"), str(q.get_attribute("placeholder")))
        q.fill("What do you like best about this town?")
        pg.wait_for_timeout(700)                   # (the card is drawn anew meanwhile: what was typed stays)
        check("what is typed stays while the card is drawn anew", q.input_value() == "What do you like best about this town?", q.input_value())
        q.press("Enter")
        got = wait("document.querySelector('.card.left .meet .meet-a') ? document.querySelector('.card.left .meet .meet-a').innerText : ''", 15, "the answer", of=pg.evaluate)
        check("the question is answered as the inhabitant would", got == "I am well, thank you. The store is nearly full, and I like that.", str(got))
        check("and the question stands above its answer", pg.inner_text(".card.left .meet .meet-q") == "What do you like best about this town?" and q.input_value() == "")
        told = [r["body"]["messages"][1]["content"] for r in fake.asked("/v1/chat/completions") if "A voice that" in r["body"]["messages"][1]["content"]]
        check("the chat model was asked once, as that inhabitant, with the question", len(told) == 1 and f"asks {him}: “What do you like best about this town?”" in told[0] and told[0].startswith(N[owner]), str(told)[:300])
        pg.screenshot(path=f"{out}/meet-02-asked.png")
        events0 = len(get(f"/api/story?from=0&to={10 ** 9}")["cards"]) if False else None
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        pg.evaluate(f"import('/static/js/cards/character.js').then(m => m.openCharacter('{owner}'))"); pg.wait_for_timeout(1500)
        check("opened again, the card is on its Ask tab and still has what was asked and answered (kept in the browser)", "I am well, thank you." in pg.inner_text(".card.left .meet"), pg.inner_text(".card.left .pane")[:200])
        d = pg.locator(".card.left .meet .dreams input")
        d.fill("A bridge of light over the water."); d.press("Enter"); pg.wait_for_timeout(600)
        check("a dream is sent from the card", "Sent." in pg.inner_text(".card.left .meet .dreams"), pg.inner_text(".card.left .meet .dreams"))
        post("/api/pace", {"hold": False})
        got = wait(f"(A.cur.dreamt ? 1 : 0)", 20, "the dream to reach the town", of=A)
        pg.wait_for_timeout(1500)
        check("a notice tells of it, and the card shows the dream", f"A dream was sent to {N[owner]}: “A bridge of light over the water.”" in heard() and "a dream that is still with" in card().lower(), heard()[-300:] + " // " + card()[:300])
        check("no second dream that day", d.is_disabled() and d.get_attribute("placeholder") == "The town has had its dream for today", str(d.get_attribute("placeholder")))
        pg.screenshot(path=f"{out}/meet-03-dream.png")
        pg.keyboard.press("Escape")
        # ---- the one with a byname
        pg.evaluate(f"import('/static/js/cards/character.js').then(m => m.openCharacter('{finder}'))"); pg.wait_for_timeout(1500)
        check("whoever earned a byname is called by it on the card", "the Finder" in pg.inner_text(".card.left h2"), pg.inner_text(".card.left h2"))
        pg.keyboard.press("Escape")
        # ---- the story by the fire
        tale = wait("(window.__loud || []).find(x => x.said.startsWith('I remember')) || null", 60, "the story by the fire", of=pg.evaluate)
        check("at half past seven the oldest by the fire tells a day of the town's past", bool(tale) and tale["id"] == teller and "The store was finished" in tale["said"], str(tale)[:300])
        pg.wait_for_timeout(1200)
        pg.screenshot(path=f"{out}/meet-04-tale.png")
        post("/api/pace", {"hold": True})
        pg.evaluate("import('/static/js/cards/story.js').then(m => m.openStory())"); pg.wait_for_timeout(2500)
        story = " ".join(pg.locator(".card").all_inner_texts())
        flat = " ".join(story.split())
        want = {"the tale": f"By the fire, {N[teller]} told of a day from the town’s past", "the dream": "A dream was sent to " + N[owner], "the byname": f"{N[finder]} is called the Finder now",
                "the dog": "The dog that came with the trader has taken to " + N[owner]}
        check("the story has the tale, the dream, the byname and the dog", all(x in flat for x in want.values()), "missing: " + ", ".join(k for k, x in want.items() if x not in flat) + " // " + flat[:700])
        pg.screenshot(path=f"{out}/meet-05-story.png")
        pg.keyboard.press("Escape")
        mem = get(f"/api/bot?id={owner}&t=live")
        check("the dreamer's card carries the dream for the day", mem.get("vision") == "A bridge of light over the water." and mem.get("dog") == {"id": "d1", "name": "Bramble"}, str({k: mem.get(k) for k in ("vision", "dog")}))
        # ---- on a phone
        phone = b.new_context(viewport={"width": 390, "height": 780}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pp = phone.new_page()
        pp.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        pp.goto(f"http://127.0.0.1:{PORT}/"); pp.wait_for_timeout(2500)
        pp.evaluate(f"import('/static/js/cards/character.js').then(m => m.openCharacter('{finder}'))"); pp.wait_for_timeout(1500)
        pp.locator(".card.left .tab", has_text="Ask").click(); pp.wait_for_timeout(700)
        box = pp.locator(".meet input").first.bounding_box()
        check("on a phone the question field fits the card", box and box["x"] >= 0 and box["x"] + box["width"] <= 390 and box["width"] > 150, str(box))
        pp.screenshot(path=f"{out}/meet-06-phone.png")
        phone.close()
        check("no errors on the page", not errs, str(errs[:3]))
        pg.goto("about:blank"); pg.wait_for_timeout(200)
        b.close()
finally:
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()
    fake.close() if hasattr(fake, "close") else None
print(f"{sum(checks)} of {len(checks)} checks passed")
