"""A land with secrets, in a browser against the stand-in Tiiny: two prepared towns.
Farwater on a summer morning: nothing is known of the land yet (the page is told of no place, the map lies under a
haze); someone walks past the old standing stones and finds them, names them, and the page shows them, with a card;
a walk to look around goes where nobody has looked; the hot spring, the giant tree and the crag are known and three
go out to them (in the water, under the tree, up on the ledge); the three outposts stand, and their cards say what
they are for; the Town card's land, the story, the map from far above with its names (on a phone too).
Coldwater on a winter afternoon: from the crag someone sees the pack that will come at nightfall; in the evening
someone goes to the tower, and when the wolves come the town sleeps on. Then the model sheet. About six minutes.
usage: landcheck.py OUT"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from town import engine, host, record
from playwright.sync_api import sync_playwright

out = sys.argv[1]; PORT = 18822
os.makedirs(out, exist_ok=True)
idle = lambda left: {"kind": "idle", "arg": "", "path": [], "left": left, "wait": 0}


def prepare(name, season, minute, wolves="none"):
    """A town of ten with what a town has, and its three outposts out on the land; everyone at home with nothing to do for a while."""
    data = f"{out}/{name.lower()}"
    shutil.rmtree(data, ignore_errors=True); os.makedirs(data, exist_ok=True)
    rules = host.rules_for({"classic": True, "bots": 10, "season": season, "weather": "none", "wolves": wolves})
    if wolves != "none":
        rules["wolves"]["chance"] = {"shy": 1.0, "bold": 1.0}
    rec, state = record.Record.create(os.path.join(data, f"{name.lower()}.db"), 7, rules, name)
    day = rules["day"]
    t = state["tick"] = 2 * day + minute
    assert engine.clock(state, rules)["season"] == season
    state["age"] = 2
    ids = sorted(state["bots"], key=lambda k: int(k[1:]))
    homes = []
    for kind in ("shelter", "store", "field", "workshop", "well", "meeting_place", "shelter", "shelter", "weaver", "shelter", "jetty", "lodge", "quarry"):
        hid = f"h{state['next']}"
        state["next"] += 1
        b = state["buildings"][hid] = {"id": hid, "kind": kind, "pos": list(engine._site_for(state, rules, kind)), "done": True, "progress": 9999.0, "by": ids[len(state["buildings"]) % len(ids)],
                                       "since": t - 2 * day, "name": "", "touched": t - day}
        engine._memo.clear()
        if kind == "store":
            b["goods"] = {"food": 160, "wood": 60, "stone": 40}
        if kind == "shelter":
            homes.append(hid)
        if kind == "field":
            b.update(planted=t - 1000, grown=600)
    for i, b in enumerate(state["bots"][k] for k in ids):
        home = state["buildings"][homes[i % len(homes)]]
        b.update(hunger=8.0, energy=92.0, pack={"food": 4}, home=home["id"], pos=list(home["pos"]), born=t - 300 * day, task=idle(700 + i), walked=-10 ** 9)
        for o in ids:
            if o != b["id"]:
                b["bonds"][o] = {"k": 0.3, "l": 0.2}
    return rec, state, rules, ids, data


def kept(rec, state, rules, data, name, **more):
    t = state["tick"]
    with rec.lock:
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(t),))
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
    rec._snapshot(state)
    rec.set_setting("minds", "tiiny"); rec.set_setting("pace", 0.3); rec.set_setting("quick", False)
    place = {m["kind"]: {"id": m["id"], "pos": m["pos"]} for m in state["marks"].values()}
    posts = {b["kind"]: {"id": b["id"], "pos": b["pos"]} for b in state["buildings"].values() if b["kind"] in ("jetty", "lodge", "quarry")}
    fire = next(b["pos"] for b in state["buildings"].values() if b["kind"] == "meeting_place")
    parts = engine.looked(state, rules)
    rec.close()
    return dict({"data": data, "world": name.lower(), "place": place, "posts": posts, "fire": fire, "parts": parts, "center": state["center"]}, **more)


def farwater():
    rec, s, rules, ids, data = prepare("Farwater", "summer", 9 * 60)
    place = {m["kind"]: m for m in s["marks"].values()}
    for kind, by in (("spring", ids[1]), ("greattree", ids[2]), ("crag", ids[3])):      # three places are known already; the stones and the bee tree are not
        engine._find(s, rules, s["bots"][by], place[kind], [])
        place[kind]["found"]["t"] = s["tick"] - 600
    place["spring"]["name"] = "Steamwater"
    stones = place["stones"]
    dist, prev = engine.reach(s, rules, stones["pos"])
    w = s["size"][0]
    far = min(((abs(d - 34), i) for i, d in enumerate(dist) if d >= 34))[1]            # (far enough off that the page is looked at before it gets there)
    walker = s["bots"][ids[0]]                      # one comes walking towards the old stones, of which nobody knows
    start = [far % w, far // w]
    _, back = engine.reach(s, rules, start)
    walker.update(pos=start, task={"kind": "idle", "arg": "", "path": engine._way(s, back, stones["pos"]), "left": 40, "wait": 0})
    out_at = {}
    for kind, bid in (("spring", ids[4]), ("greattree", ids[5]), ("crag", ids[6])):       # three are on their way out to the places the town knows
        m = place[kind]
        d2, p2 = engine.reach(s, rules, m["pos"])
        near = min(((abs(d - 5), i) for i, d in enumerate(d2) if d >= 5))[1]
        at = [near % w, near // w]
        _, to = engine.reach(s, rules, at)
        s["bots"][bid].update(pos=at, task={"kind": "outing", "arg": m["id"], "path": engine._way(s, to, m["pos"]), "left": 300, "wait": 0, "spot": list(m["pos"])})
        out_at[kind] = bid
    looker = s["bots"][ids[7]]                      # and one is free to choose: the stand-in sends it to look around
    looker["task"] = None
    return kept(rec, s, rules, data, "Farwater", walker=ids[0], looker=ids[7], out_at=out_at, names={k: b["name"] for k, b in s["bots"].items()})


def coldwater():
    rec, s, rules, ids, data = prepare("Coldwater", "winter", 14 * 60 + 20, wolves="shy")
    place = {m["kind"]: m for m in s["marks"].values()}
    engine._find(s, rules, s["bots"][ids[1]], place["crag"], [])
    place["crag"]["name"] = "Windy Seat"
    cx, cy = s["center"]
    s["wall"] = {"box": [cx - 8, cy - 8, cx + 8, cy + 8], "parts": [{"kind": "tower", "tiles": [[cx + 8, cy + 8]], "need": {}, "work": 1, "progress": 1, "done": True}], "t": 0, "by": ids[0], "closed": False}
    s["wolves_due"] = {"day": engine.clock(s, rules)["day"], "come": True}
    crag = place["crag"]
    w = s["size"][0]
    d2, _ = engine.reach(s, rules, crag["pos"])
    near = min(((abs(d - 6), i) for i, d in enumerate(d2) if d >= 6))[1]
    at = [near % w, near // w]
    _, to = engine.reach(s, rules, at)
    s["bots"][ids[0]].update(pos=at, task={"kind": "outing", "arg": crag["id"], "path": engine._way(s, to, crag["pos"]), "left": 10, "wait": 0, "spot": list(crag["pos"])},
                             wear={"cloak": [30, s["tick"]], "scarf": [200, s["tick"]]})
    for k in ids[1:]:
        s["bots"][k]["task"] = idle(385 + int(k[1:]))      # (the others are asked what to do from a quarter to nine on, one after the other)
    return kept(rec, s, rules, data, "Coldwater", lookout=ids[0], names={k: b["name"] for k, b in s["bots"].items()})


checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))
fake = FakeTiiny(running=())
fake.vary = True
cfg = fake.config(out)


def serve(town):
    srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", town["world"], "--port", str(PORT), "--data", town["data"], "--tiiny-config", cfg, "--no-browser"],
                           stdout=open(f"{out}/land-server-{town['world']}.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    return srv
def stop(srv):
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()


summer, winter = farwater(), coldwater()
print(f"prepared: Farwater on a summer morning (three places known, two not); Coldwater on a winter afternoon with a pack in the hills", flush=True)
srv = None
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        W = lambda expr: pg.evaluate(f"import('/static/js/world.js').then(w => {expr})")
        clock = lambda: A("A.cur.clock.hour * 100 + A.cur.clock.minute % 60")
        notes = lambda: " | ".join(pg.locator("#notices .notice").all_inner_texts())
        seen_notes = []
        def wait(expr, secs, what, of=None, every=200):
            t0 = time.time()
            while time.time() - t0 < secs:
                n = notes()
                if n and (not seen_notes or seen_notes[-1] != n): seen_notes.append(n)
                got = (of or W)(expr)
                if got: return got
                pg.wait_for_timeout(every)
            print(f"  (waited {secs} s in vain for: {what})", flush=True)
            return None
        heard = lambda: " || ".join(seen_notes + [notes()])
        def look(x, y, z, ms=2600):
            W(f"(w.flyTo({x}, {y}), w.zoomTo({z}))"); pg.wait_for_timeout(ms)
        card = lambda side="left": pg.inner_text(f".card.{side}")

        # ---- Farwater
        fake.lean = {"explore": 900, "sleep": 0.01, "company": 0.01, "work": 0.01, "idle": 0.01, "food": 0.01, "wood": 0.01, "stone": 0.01, "place": 0.01, "store": 0.01, "eat": 0.01}
        fake.names = ["The Sleeping Giants."]
        srv = serve(summer)
        P, N = summer["place"], summer["names"]
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        frame = get("/api/frame?nodes=1")
        known = sorted(q["kind"] for q in frame["places"])
        check("the page is told of the places someone has found, and of no other", known == ["crag", "greattree", "spring"] and sorted(q["kind"] for q in W("w.thePlaces()")) == known, str(frame["places"]))
        look(*P["stones"]["pos"], 1.7, 2200)
        check("where the old stones stand, nothing is drawn yet", P["stones"]["id"] not in W("w.shown.places"), str(W("w.shown.places")))
        seen0 = summer["parts"][0]
        walk = wait(f"(() => {{ const b = A.cur.by['{summer['looker']}']; return b && b.task === 'explore' && b.far ? m.doing(b)[0] : null; }})()", 40, "the walk to look around", of=A)
        check("a walk goes to where nobody has looked, and the page says so", walk == "walking off to look around where nobody has looked yet", str(walk))
        found = wait("w.thePlaces().some(q => q.kind === 'stones')", 90, "the stones to be found")
        pg.wait_for_timeout(800)
        way = engine.compass(summer["center"], P["stones"]["pos"])
        said = heard()
        check("someone walks by and finds them: a notice says who, what and where", bool(found) and f"{N[summer['walker']]} has found a ring of old standing stones, to the {way} of the town. Nobody knew of it." in said, said[-400:])
        check("and from then on they stand in the picture", P["stones"]["id"] in W("w.shown.places"), str(W("w.shown.places")))
        pg.screenshot(path=f"{out}/land-01-found.png")
        named = wait("w.thePlaces().some(q => q.kind === 'stones' && q.name)", 40, "the stones' name")
        pg.wait_for_timeout(600)
        check("the finder names the place", bool(named) and f"{N[summer['walker']]} called the old standing stones “The Sleeping Giants”." in heard(), heard()[-300:])
        pg.evaluate(f"import('/static/js/util.js').then(m => m.bus.emit('pick', {{place: '{P['stones']['id']}'}}))"); pg.wait_for_timeout(1500)
        text = card()
        check("its card: the name, what it is, where it lies, who found it, what it is good for",
              "The Sleeping Giants" in text and f"A ring of old standing stones, to the {way} of the town" in text and "FOUND BY" in text.upper() and N[summer["walker"]] in text and "gave it its name" in text
              and "Loose stones lie about the ring" in text and "36 of 36 loose stones left" in text and pg.locator(".card.left canvas.place-pic").count() == 1, text[:600])
        pg.screenshot(path=f"{out}/land-02-card.png")
        # the three who are out at a place
        poses = wait("(() => { const p = Object.values(w.shown.poses); return ['bathe', 'sit', 'lookout'].every(k => p.includes(k)) ? w.shown.poses : null; })()", 60, "the three to be at their places")
        O = summer["out_at"]
        check("out at the places: one in the warm water, one under the tree, one up on the ledge", bool(poses) and (poses.get(O["spring"]), poses.get(O["greattree"]), poses.get(O["crag"])) == ("bathe", "sit", "lookout"), str(poses))
        doing = A(f"['{O['spring']}', '{O['greattree']}', '{O['crag']}'].map(id => m.doing(A.cur.by[id])[0])")
        check("and the page says so in words", doing == ["bathing in Steamwater", "sitting under the giant tree", "looking out over the land from the crag"], str(doing))
        look(*P["spring"]["pos"], 2.4, 2400); pg.screenshot(path=f"{out}/land-03-bath.png")
        look(*P["crag"]["pos"], 2.2, 2200); pg.screenshot(path=f"{out}/land-04-crag.png")
        # the walk to look around
        more = wait(f"fetch('/api/town?t=live').then(r => r.json()).then(d => d.land.seen > {seen0} ? d.land : null)", 240, "that part of the land to be looked at", of=lambda e: pg.evaluate(e), every=600)
        check("when it has looked around, a part more of the land is known", bool(more) and more["seen"] > seen0 and more["parts"] == summer["parts"][1], str(more))
        # the Town card, the story
        pg.click("#dock button:has-text('Town')"); pg.wait_for_timeout(1500)
        text = card("right")
        # (whoever walks off to look around may come upon the last place nobody knew: then the card says that all are known)
        check("the Town card has the land: how much has been looked at, the places with their finders, and whether there is more",
              "THE LAND ROUND IT" in text.upper() and f"of its {summer['parts'][1]} parts have been looked at" in text and "The Sleeping Giants" in text and "Steamwater" in text
              and ("There is more out there that nobody has found: one place." in text or "Every place this land has is known now." in text), text[-900:])
        pg.evaluate("document.querySelector('.card.right .card-body').scrollTop = [...document.querySelectorAll('.card.right h3')].find(h => h.textContent.includes('The land')).offsetTop - 60"); pg.wait_for_timeout(400)
        pg.screenshot(path=f"{out}/land-05-town-card.png")
        pg.click("#dock button:has-text('Story')"); pg.wait_for_timeout(1800)
        text = card("right")
        check("the story tells of the find, with the name it got", f"found a ring of old standing stones, to the {way} of the town" in text and "It was named “The Sleeping Giants”." in text, text[:900])
        pg.click("#dock button:has-text('Story')"); pg.wait_for_timeout(400)
        # the outposts
        post("/api/pace", {"hold": True})
        said_out = []
        for kind, words in (("jetty", "Whoever fishes within five tiles of it catches three at a time instead of two"), ("lodge", "Whoever cuts wood within five tiles of it"), ("quarry", "Whoever breaks stone within five tiles of it")):
            q = summer["posts"][kind]
            look(*q["pos"], 2.0, 2000)
            pg.evaluate(f"import('/static/js/util.js').then(m => m.bus.emit('pick', {{building: '{q['id']}'}}))"); pg.wait_for_timeout(1200)
            text = card()
            said_out.append("AN OUTPOST" in text.upper() and words in text and "the wall is not drawn round it" in text)
            pg.screenshot(path=f"{out}/land-06-{kind}.png")
        check("the three outposts stand out on the land, and their cards say what they are for", said_out == [True, True, True] and len(summer["posts"]) == 3, str(said_out))
        pg.keyboard.press("Escape")
        # the map
        cx, cy = summer["center"]
        look(cx, cy, 0.36, 5400)
        m = W("w.shown.map") or {}
        check("from far above the places stand on the map by name, and the land nobody has looked at lies under a haze",
              "The Sleeping Giants" in (m.get("apart") or []) and "Steamwater" in m["apart"] and m.get("unknown", 0) >= 10 and "The bee tree" not in m["apart"], json.dumps(m))
        pg.screenshot(path=f"{out}/land-07-map.png")
        ph = b.new_context(viewport={"width": 390, "height": 780}, device_scale_factor=2, is_mobile=True, has_touch=True).new_page()
        ph.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(2500)
        ph.evaluate(f"import('/static/js/util.js').then(m => m.bus.emit('pick', {{place: '{P['spring']['id']}'}}))"); ph.wait_for_timeout(1500)
        box = ph.evaluate("(() => { const r = document.querySelector('.card.left').getBoundingClientRect(), c = document.querySelector('.place-pic').getBoundingClientRect(); return [r.left, r.right, c.left, c.right, document.documentElement.scrollWidth]; })()")
        check("on a phone the place's card fits, picture and all", box[0] >= 0 and box[1] <= 390 and box[2] >= 0 and box[3] <= 390 and box[4] <= 390 and "Steamwater" in ph.inner_text(".card.left"), str(box))
        ph.screenshot(path=f"{out}/land-08-phone.png"); ph.close()
        post("/api/pace", {"hold": False})
        pg.goto("about:blank")
        stop(srv); srv = None

        # ---- Coldwater: a pack seen from the crag
        seen_notes.clear()
        fake.lean = {"watch": 900, "sleep": 20, "explore": 0.01, "company": 0.01, "work": 0.01, "idle": 0.01, "place": 0.01, "food": 0.01, "wood": 0.01, "stone": 0.01, "store": 0.01}
        srv = serve(winter)
        post("/api/pace", {"hold": True})          # (the town waits until the page is there: the lookout stands on the crag for three seconds of this run, and the page has to see it)
        N = winter["names"]
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        look(*winter["place"]["crag"]["pos"], 1.8, 1500)
        post("/api/pace", {"hold": False})
        seen = wait(f"A.cur && A.cur.by['{winter['lookout']}'] && m.doing(A.cur.by['{winter['lookout']}'])[0].includes('looking out') ? 1 : null", 60, "the lookout to be up on the crag", of=A)
        pg.screenshot(path=f"{out}/land-09-lookout.png")
        wait("document.querySelector('#notices') && [...document.querySelectorAll('#notices .notice')].some(n => n.textContent.includes('From the crag'))", 30, "the sighting's notice", of=lambda e: pg.evaluate(e))
        said = heard()
        check("from the crag someone sees the pack hours before dark, and the town is told", bool(seen) and f"From the crag, {N[winter['lookout']]} has seen a pack of wolves in the hills: they will come at nightfall." in said, said[-400:])
        since = len(fake.requests)
        look(*winter["fire"], 1.2, 1500)
        came = wait("A.cur && A.cur.wolves ? 1 : null", 200, "nightfall and the wolves", of=A, every=400)
        pg.wait_for_timeout(1500)
        said = heard()
        told = [1 for r in fake.requests[since:] if "saw a pack of wolves in the hills today: they will come at nightfall. Whoever keeps watch at a tower then turns them back." in json.dumps(r.get("body") or "")]
        check("in the evening the minds are told what the night will bring, and someone goes to the tower", len(told) >= 1 and "keeps watch at the tower" in said or "Someone stands ready at the tower" in said, f"{len(told)} {said[-500:]}")
        check("when the wolves come the town stands ready, and sleeps on", bool(came) and "as was seen from the crag. Someone stands ready at the tower, and the town sleeps on." in said, said[-600:])
        back = "the wolves turn back" in said or bool(wait("document.querySelector('#notices') && [...document.querySelectorAll('#notices .notice')].some(n => n.textContent.includes('the wolves turn back'))", 40, "the wolves to turn back", of=lambda e: pg.evaluate(e)))
        check("and they turn back", back, heard()[-400:])
        pg.screenshot(path=f"{out}/land-10-ready.png")
        pg.click("#dock button:has-text('Story')"); pg.wait_for_timeout(1800)
        text = card("right")
        check("the story has the sighting", "saw a pack of wolves in the hills, hours before dark" in text and "So the town knew what the night would bring." in text, text[:700])

        # ---- the model sheet
        sh = ctx.new_page(); sh.set_viewport_size({"width": 1700, "height": 1000})
        sh.on("pageerror", lambda e: errs.append("sheet: " + str(e)))
        sh.goto(f"http://127.0.0.1:{PORT}/static/sheet.html?z=2"); sh.wait_for_timeout(1200)
        size = sh.evaluate("[document.getElementById('sheet').width, document.getElementById('sheet').height]")
        check("the model sheet draws, with the places and the outposts", size[0] > 1000 and size[1] > 140 * 100, str(size))
        sh.screenshot(path=f"{out}/land-11-sheet.png", full_page=True, clip={"x": 0, "y": 40 + 140 * 34 - 8, "width": 110 + 152 * 9, "height": 140 * 3 + 16})
        sh.close()
        check("no page errors", not errs, "; ".join(errs[:4]))
        sent = [r["body"].get("app_id") for r in fake.requests if isinstance(r.get("body"), dict) and "app_id" in r["body"]]
        check("only the name “Tiiny People” was sent to the device", sent and set(sent) == {"Tiiny People"}, str(set(sent)))
        b.close()
finally:
    if srv: stop(srv)
    fake.close()
print(f"\n{sum(checks)} of {len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
