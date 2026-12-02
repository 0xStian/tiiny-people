"""The town's story as the page shows it: talks as exchanges, buildings with their people, a creature's diary and
life, and the routes that serve them. Stand-in minds only; no Tiiny, real or pretended, is asked."""
import json, os, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
from town import bots as botlib
from town import engine, minds, record, runner, server, story

RULES = json.loads((Path(__file__).resolve().parent.parent / "town" / "rules.json").read_text())
DAY = RULES["day"]


class Nobody:
    """Minds that decide nothing: the test says what happens."""

    def pending(self, state, rules):
        return []


class Day(unittest.TestCase):
    """A small town whose first day the test writes itself."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        rec, state = record.Record.create(os.path.join(self.dir.name, "s.db"), 3, RULES, "Riverside")
        self.addCleanup(rec.close)
        self.town = runner.Town(rec, state, Nobody())
        self.rec, self.s = rec, state
        self.a, self.b, self.c = sorted(state["bots"])[:3]
        for x in state["bots"].values():
            x.update(task=None, pack={}, hunger=0.0, energy=100.0)
        rec._snapshot(state)

    def at(self, tick, *commands):
        """Run to `tick`, then give these commands there."""
        while self.s["tick"] < tick:
            self.town.apply([])
        self.town.apply(list(commands))

    def name(self, bid):
        return self.s["bots"][bid]["name"]

    def a_day(self):
        """A first day with a little of everything, and a talk that runs over midnight."""
        a, b, c, s = self.a, self.b, self.c, self.s
        s["bots"][a]["pack"] = {"wood": 4}
        self.at(400, {"bot": a, "intent": "build:field"})
        while not s["buildings"]:
            self.town.apply([])
        hid = next(iter(s["buildings"]))
        self.town.apply([{"bot": a, "say": "Here we will grow our food.", "model": "Chat-8B"}])
        self.at(500, {"bot": a, "say": "Good morning!", "to": b, "model": "Chat-8B"})
        self.at(504, {"bot": b, "say": "Good morning to you.", "to": a})
        self.at(560, {"bot": c, "goal": "Today I fetch stone.", "model": "Chat-8B"})
        self.at(600, {"bot": a, "say": "Shall we fish later?", "to": b})                    # the same two, an hour and a half later: another talk
        s["bots"][b]["pack"] = {"wood": 0}
        s["buildings"][hid]["need"] = {}
        s["buildings"][hid]["progress"] = RULES["buildings"]["field"]["work"] - 1
        s["bots"][b]["pos"] = list(s["buildings"][hid]["pos"])
        self.at(700, {"bot": b, "intent": f"help:{hid}"})
        self.at(720, {"bot": b, "name": "“Long Acre.”", "building": hid})
        self.at(1150, {"bot": c, "custom": "We share our fish.", "yes": [c, a], "no": [b], "model": "Chat-8B"})
        self.at(1270, {"bot": c, "note": "I liked this day.", "kind": "reflection"})
        self.at(DAY - 2, {"bot": a, "say": "It is late.", "to": c})
        self.at(DAY + 1, {"bot": c, "say": "Sleep well.", "to": a})
        self.at(DAY + 4, {"chronicle": "A field was laid out and finished.", "day": 0, "model": "Chat-8B"})
        self.at(DAY + 30)
        return hid

class Told(Day):
    def test_talks_are_exchanges_and_a_day_is_cards(self):
        hid = self.a_day()
        a, b, c = self.a, self.b, self.c
        day = story.cards(self.rec, self.rec.first_tick(), DAY - 1)
        kinds = [x["kind"] for x in day]
        self.assertEqual(kinds, ["site", "talk", "talk", "built", "custom", "talk"])
        site, talk, later, built, custom, late = day
        self.assertEqual((site["bot"], site["building"], site["what"], site["said"]), (a, hid, "field", "Here we will grow our food."))   # its own words belong to the site
        self.assertEqual([(l["bot"], l["text"]) for l in talk["lines"]], [(a, "Good morning!"), (b, "Good morning to you.")])
        self.assertEqual((talk["a"], talk["b"], talk["model"]), (a, b, "Chat-8B"))
        self.assertEqual(later["lines"][0]["text"], "Shall we fish later?")                  # after a long silence it is another talk
        self.assertEqual((later["kind"], later["a"], later["b"]), ("talk", a, b))
        self.assertEqual((built["bot"], built["name"], built["helpers"]), (b, "Long Acre", [a]))
        self.assertEqual((custom["kept"], custom["for"], custom["against"], custom["yes"], custom["no"]), (True, [c, a], [b], 2, 1))
        # the talk that began before midnight belongs to its day, with the answer given after midnight
        self.assertEqual([l["text"] for l in late["lines"]], ["It is late.", "Sleep well."])
        nxt = story.cards(self.rec, DAY, DAY + 30)
        self.assertEqual([x["kind"] for x in nxt], ["chronicle"])
        self.assertEqual((nxt[0]["day"], nxt[0]["text"], nxt[0]["model"]), (0, "A field was laid out and finished.", "Chat-8B"))
        # whoever looks at 23:59 doesn't see what was said afterwards
        then = story.cards(self.rec, self.rec.first_tick(), DAY - 1, upto=DAY - 1)
        self.assertEqual([l["text"] for l in then[-1]["lines"]], ["It is late."])
        with_thoughts = [x["kind"] for x in story.cards(self.rec, self.rec.first_tick(), DAY - 1, thoughts=True)]
        self.assertEqual((with_thoughts.count("plan"), with_thoughts.count("note")), (1, 1))
        self.assertEqual([p[1] for p in story.pins(self.rec, self.rec.first_tick(), self.s["tick"])], ["site", "built", "custom"])

    def test_each_founder_keeps_its_own_words(self):
        a, b, s = self.a, self.b, self.s
        for x in (a, b):
            s["bots"][x]["pack"] = {"wood": 4}
        self.at(400, {"bot": a, "intent": "build:field"}, {"bot": b, "intent": "build:field"})
        while len(s["buildings"]) < 2:
            self.town.apply([])
        t = s["tick"]
        self.at(t + 3, {"bot": a, "say": "Here we will grow our food."})                 # two sites one after the other, and both founders speak:
        self.at(t + 9, {"bot": b, "say": "And here the beans."})                         # the second a little late (its words were spoken by the voice model first)
        cards = story.cards(self.rec, 0, s["tick"])
        sites = {c["bot"]: c for c in cards if c["kind"] == "site"}
        self.assertEqual((sites[a]["said"], sites[b]["said"]), ("Here we will grow our food.", "And here the beans."))
        self.assertEqual((sites[a]["said_t"], sites[b]["said_t"]), (t + 3, t + 9))        # the moment they were said: to hear them again
        self.assertEqual([c for c in cards if c["kind"] == "said"], [])                   # neither is told a second time

    def test_two_who_talk_again_within_minutes_have_one_talk(self):
        says = [{"t": 10, "bot": "b1", "to": "b2", "text": "one"}, {"t": 14, "bot": "b2", "to": "b1", "text": "two"}, {"t": 18, "bot": "b1", "to": "b2", "text": "three"},
                {"t": 20, "bot": "b3", "to": None, "text": "aloud"}, {"t": 22, "bot": "b3", "to": "b4", "text": "other pair"}, {"t": 18 + story.GAP + 1, "bot": "b2", "to": "b1", "text": "later"}]
        got = story.talks(says)
        self.assertEqual([[l["text"] for l in t["lines"]] for t in got], [["one", "two", "three"], ["aloud"], ["other pair"], ["later"]])
        self.assertEqual([(t["a"], t["b"]) for t in got], [("b1", "b2"), ("b3", None), ("b3", "b4"), ("b2", "b1")])

    def test_a_creature_has_a_diary_talks_a_life_and_deeds(self):
        hid = self.a_day()
        a, b, c = self.a, self.b, self.c
        diary = story.diary(self.rec, c, self.s["tick"], 12, DAY)
        self.assertEqual([(e["kind"], e["text"]) for e in diary], [("evening", "I liked this day."), ("plan", "Today I fetch stone.")])     # newest first
        self.assertEqual(diary[1]["model"], "Chat-8B")
        self.assertEqual(story.diary(self.rec, a, self.s["tick"], 12, DAY), [])
        mine = story.bot_talks(self.rec, a, self.s["tick"], 6, DAY)
        self.assertEqual([[l["text"] for l in t["lines"]] for t in mine], [["It is late.", "Sleep well."], ["Shall we fish later?"], ["Good morning!", "Good morning to you."], ["Here we will grow our food."]])
        self.assertEqual(story.bot_talks(self.rec, b, self.s["tick"], 6, DAY)[0]["lines"][0]["text"], "Shall we fish later?")
        life = story.life(self.rec, b, self.s["tick"])
        self.assertEqual([e["k"] for e in life["events"]], ["named", "built"])
        self.assertEqual((life["deeds"]["built"], life["deeds"]["sites"]), (1, 0))
        founder = story.life(self.rec, a, self.s["tick"])
        self.assertEqual(([e["k"] for e in founder["events"]], founder["deeds"]["sites"]), (["site"], 1))
        proposer = story.life(self.rec, c, self.s["tick"])
        self.assertEqual([(e["k"], e["kept"]) for e in proposer["events"]], [("custom", True)])

    def test_a_building_knows_its_people(self):
        hid = self.a_day()
        got = story.building(self.rec, self.s, RULES, hid)
        self.assertEqual((got["kind"], got["name"], got["done"], got["by"], got["said"]), ("field", "Long Acre", True, self.a, "Here we will grow our food."))
        self.assertEqual((got["brought"], got["finished_by"], got["named_by"]), ({self.a: {"wood": 4}}, self.b, self.b))
        self.assertEqual(got["cost"], {"wood": 4})
        self.assertEqual(story.building(self.rec, self.s, RULES, "h999"), {})
        # at a past moment it was still a site
        then = self.rec.state_at(520)
        was = story.building(self.rec, then, RULES, hid)
        self.assertEqual((was["done"], was["name"], was["need"], was["finished"]), (False, "", {}, None))

    def test_the_town_at_a_glance(self):
        self.a_day()
        got = story.town(self.rec, self.s, RULES)
        self.assertEqual(got["customs"], ["We share our fish."])
        self.assertEqual(got["homes"], [{"id": "", "who": sorted(self.s["bots"])}])              # nobody has a bed yet
        self.assertEqual({r["what"] for r in got["records"]} >= {"oldest", "most talkative"}, True)
        talker = next(r for r in got["records"] if r["what"] == "most talkative")
        self.assertEqual((talker["bot"], talker["text"]), (self.a, "4 lines spoken"))
        self.assertEqual(got["gone"], [])


class Served(Day):
    """The same story, asked for the way the page asks."""

    def serve(self):
        live = server.Live(self.town, pace=0.01)
        httpd = server.serve(live, 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        self.port = httpd.server_address[1]
        return live

    def get(self, path, headers=None, method="GET", body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method, data=body, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                raw = r.read()
                return r.status, json.loads(raw) if r.headers.get("Content-Type", "").startswith("application/json") else raw, r.headers
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read() or b"{}"), e.headers

    def test_the_page_gets_what_it_draws(self):
        hid = self.a_day()
        live = self.serve()
        a, b, c = self.a, self.b, self.c
        app = self.get("/api/app")[1]
        self.assertEqual((app["version"], app["engine"], app["name"], app["worlds"]), (server.VERSION, engine.ENGINE, "Riverside", False))
        self.assertEqual(json.loads((server.STATIC / "version.json").read_text())["version"], server.VERSION)
        world = self.get("/api/world")[1]
        self.assertEqual((world["name"], world["minds"], world["hold"], world["seasons"][0]), ("Riverside", "stand-in", False, "spring"))
        frame = self.get("/api/frame?nodes=1")[1]
        bot = next(x for x in frame["bots"] if x["id"] == a)
        self.assertEqual(sorted(bot["look"]), ["belly", "ears", "eyes", "tail"])
        self.assertIn(bot["mood"], ("content", "cheerful", "hungry", "tired", "lonely"))
        field = next(x for x in frame["buildings"] if x["id"] == hid)
        self.assertEqual((field["by"], field["hue"], field["name"], field["done"]), (a, self.s["bots"][a]["hue"], "Long Acre", True))
        # the moment a line hangs in the air: who said it, to whom, since when and for how long
        then = self.get("/api/frame?t=505")[1]
        said = next(x for x in then["bots"] if x["id"] == b)
        self.assertEqual((said["said"], said["said_t"], said["said_to"], said["hold"]), ("Good morning to you.", 504, a, engine.line_time("Good morning to you.")))
        card = self.get(f"/api/bot?id={a}")[1]
        self.assertEqual((card["name"], card["byname"], card["bio"], card["choice"]), (self.name(a), botlib.byname(self.s["bots"][a]), "", None))
        self.assertEqual(len(card["nature"]), 6)
        self.assertEqual(card["nature"][0][2:], [botlib.fill(w, self.s["bots"][a]) for w in botlib.WORDS["curious"]])
        self.assertEqual(card["sex"], self.s["bots"][a]["sex"])
        self.assertEqual(self.get(f"/api/bot?id={c}&part=diary")[1]["diary"][0]["text"], "I liked this day.")
        self.assertEqual(len(self.get(f"/api/bot?id={a}&part=talks")[1]["talks"]), 4)
        self.assertEqual(self.get(f"/api/bot?id={b}&part=life")[1]["deeds"]["built"], 1)
        self.assertEqual(self.get(f"/api/bot?id={a}&part=mind")[1], {"choices": [], "memories": []})
        self.assertEqual(self.get("/api/bot?id=b999")[1], {})
        first = self.rec.first_tick()
        cards = self.get(f"/api/story?from={first}&to={DAY - 1}")[1]["cards"]
        self.assertEqual([x["kind"] for x in cards], ["site", "talk", "talk", "built", "custom", "talk"])
        self.assertEqual(len(self.get(f"/api/story?from={first}&to={DAY - 1}&now={DAY - 1}")[1]["cards"][-1]["lines"]), 1)
        self.assertEqual([p[1] for p in self.get("/api/pins")[1]["pins"]], ["site", "built", "custom"])
        self.assertEqual(self.get(f"/api/building?id={hid}")[1]["name"], "Long Acre")
        self.assertEqual(self.get(f"/api/building?id={hid}&t=520")[1]["done"], False)
        self.assertEqual(self.get("/api/town")[1]["customs"], ["We share our fish."])
        self.assertEqual(self.get("/api/town?t=600")[1]["customs"], [])

    def test_the_page_itself_and_what_it_may_change(self):
        live = self.serve()
        status, page, head = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn(b'<script type="module" src="/static/js/main.js">', page)
        self.assertIn("default-src 'self'", head["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'", head["Content-Security-Policy"])          # no other site shows the town in a frame of its own
        self.assertEqual((head["X-Frame-Options"], head["Cross-Origin-Resource-Policy"]), ("DENY", "same-origin"))
        status, js, head = self.get("/static/js/main.js")
        self.assertEqual((status, head["Content-Type"], head["X-Content-Type-Options"]), (200, "text/javascript; charset=utf-8", "nosniff"))
        status, _, head = self.get("/api/app")                                            # ... and what it answers is handed to no other site's page
        self.assertEqual((status, head["X-Content-Type-Options"], head["Cross-Origin-Resource-Policy"], head["X-Frame-Options"]), (200, "nosniff", "same-origin", "DENY"))
        self.assertEqual([v for k, v in head.items() if k == "X-Content-Type-Options"], ["nosniff"])      # (said once)
        # another site's page may not ask, not even to look; this page may, and so may an address someone typed
        for site, want in (("cross-site", 403), ("same-site", 403), ("same-origin", 200), ("none", 200)):
            self.assertEqual(self.get("/api/world", headers={"Sec-Fetch-Site": site})[0], want, site)
        self.assertEqual(self.get("/", headers={"Sec-Fetch-Site": "cross-site"})[0], 200)                # (a link to the page from elsewhere still opens it)
        self.assertEqual(self.get("/api/pace", {"Content-Type": "application/json", "Sec-Fetch-Site": "cross-site"}, "POST", b'{"pace": 1}')[0], 403)
        for name in ("js/world.js", "js/models.js", "js/creature.js", "js/hud.js", "js/cards/character.js", "js/cards/story.js", "css/app.css", "sheet.html", "version.json"):
            self.assertEqual(self.get("/static/" + name)[0], 200, name)
        self.assertEqual(self.get("/static/../town/rules.json")[0], 404)
        self.assertEqual(self.get("/static/js/%2e%2e/%2e%2e/tiiny_people.py")[0], 404)
        self.assertEqual(self.get("/api/world", headers={"Host": "evil.example"})[0], 403)
        # speed and pause: only from this page
        head = {"Content-Type": "application/json"}
        self.assertEqual(self.get("/api/pace", dict(head, Origin="http://evil.example"), "POST", b'{"pace": 1}')[0], 403)
        self.assertEqual(self.get("/api/pace", {"Content-Type": "text/plain"}, "POST", b'{"pace": 1}')[0], 403)
        self.assertEqual(live.pace, 0.01)
        status, got, _ = self.get("/api/pace", head, "POST", b'{"pace": 1}')
        self.assertEqual((status, got["pace"], live.pace), (200, 1.0, 1.0))
        self.assertEqual(self.get("/api/pace", head, "POST", b'{"pace": 99}')[1]["pace"], server.PACES[1])     # within what a viewer may set
        self.assertEqual(self.get("/api/pace", head, "POST", b'{"pace": true}')[1]["pace"], server.PACES[1])
        self.assertEqual(self.get("/api/pace", head, "POST", b'not json')[0], 400)
        self.assertEqual(self.get("/api/release", head, "POST", b'{}')[0], 404)                               # no Tiiny in this town to let go of
        # a pause holds the world where it is, and says so
        live.pace = 0.01
        th = threading.Thread(target=live.run, daemon=True)
        th.start()
        self.addCleanup(lambda: (live.stop(), th.join(5)))
        end = time.time() + 5
        while live.state["tick"] < self.rec.first_tick() + 5 and time.time() < end:
            time.sleep(0.01)
        self.assertEqual(self.get("/api/pace", head, "POST", b'{"hold": true}')[1]["hold"], True)
        end = time.time() + 5
        while not live.paused and time.time() < end:
            time.sleep(0.01)
        tick = live.state["tick"]
        time.sleep(0.15)
        world = self.get("/api/world")[1]
        self.assertEqual((live.state["tick"], world["paused"], world["why_kind"], world["hold"]), (tick, True, "pause", True))
        self.get("/api/pace", head, "POST", b'{"hold": false}')
        end = time.time() + 5
        while live.state["tick"] < tick + 5 and time.time() < end:
            time.sleep(0.01)
        self.assertGreater(live.state["tick"], tick)
        self.assertFalse(live.paused)


if __name__ == "__main__":
    unittest.main()


class Bonds(unittest.TestCase):
    """What the story knows of who stands with whom: what a talk was about and what came of it, what one thinks of
    another, a life as the chronicler tells it, and the town's circles and feuds."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.rec, self.state = record.Record.create(os.path.join(self.dir.name, "b.db"), 5, RULES)
        self.addCleanup(self.rec.close)

    def tell(self, *commands):
        s = self.state
        events = []
        for c in commands:
            events += engine.command(s, RULES, c)
        tick = s["tick"]
        events += engine.step(s, RULES)
        self.rec.save_tick(tick, list(commands), events, s)
        return events

    def test_a_talk_keeps_its_subject_and_what_came_of_it(self):
        s = self.state
        a, b, c = sorted(s["bots"])[:3]
        first = s["tick"]
        self.tell({"bot": a, "say": "You voted against me in front of everyone.", "to": b, "topic": "a grievance", "model": "Some-Chat"})
        self.tell({"bot": b, "say": "Because your custom was foolish.", "to": a})
        self.tell({"bot": a, "bond": b, "by": -0.15, "why": "They fell out over the vote."})
        self.tell({"bot": a, "say": "Fine weather.", "to": c, "topic": "the weather"})          # the next talk begins at once: it is another one
        self.tell({"bot": c, "say": "It is.", "to": a})
        self.tell({"bot": a, "bond": c, "by": 0.02, "why": "They agreed about the weather."})
        cards = [x for x in story.cards(self.rec, first, s["tick"]) if x["kind"] == "talk"]
        self.assertEqual([(x["a"], x["b"], x["topic"], x["left"], x["outcome"], len(x["lines"])) for x in cards],
                         [(a, b, "a grievance", "quarrel", "They fell out over the vote.", 2), (a, c, "the weather", "", "They agreed about the weather.", 2)])
        self.assertFalse([x for x in story.cards(self.rec, first, s["tick"]) if x["kind"] in ("bond", "quarrel")])          # the quarrel is told with its talk, not beside it
        mine = story.bot_talks(self.rec, b, s["tick"], 3, RULES["day"])
        self.assertEqual([(x["topic"], x["left"]) for x in mine], [("a grievance", "quarrel")])
        life = story.life(self.rec, a, s["tick"])
        self.assertEqual([(e["k"], e["other"], e["why"]) for e in life["events"] if e["k"] == "quarrel"], [("quarrel", b, "They fell out over the vote.")])
        self.assertEqual([e["k"] for e in story.life(self.rec, b, s["tick"])["events"] if e["k"] == "quarrel"], ["quarrel"])    # for both of them

    def test_hard_words_and_a_grievance_had_out_are_told_as_such(self):
        s = self.state
        a, b, c = sorted(s["bots"])[:3]
        first = s["tick"]
        self.tell({"bot": a, "say": "You have been avoiding the work again.", "to": b, "topic": "work"})
        self.tell({"bot": b, "say": "That is not your business.", "to": a})
        self.tell({"bot": a, "bond": b, "by": -0.08, "why": "Neither gave way."})
        self.tell({"bot": b, "say": "I did not like how we parted.", "to": a, "topic": "a grievance"})
        self.tell({"bot": a, "say": "Nor did I.", "to": b})
        self.tell({"bot": b, "bond": a, "by": 0.01, "why": "They let it rest.", "aired": True}, {"bot": c, "bond": a, "by": -0.03, "one": True, "why": "Someone spoke ill of it"})
        cards = [x for x in story.cards(self.rec, first, s["tick"]) if x["kind"] == "talk"]
        self.assertEqual([(x["topic"], x["left"], x["outcome"]) for x in cards], [("work", "words", "Neither gave way."), ("a grievance", "aired", "They let it rest.")])
        self.assertEqual([(e["k"], e["other"]) for e in story.life(self.rec, a, s["tick"])["events"]][:2], [("aired", b), ("words", b)])
        self.assertFalse([x for x in story.cards(self.rec, first, s["tick"]) if x["kind"] == "sway"])       # what one hears of a third makes no story of its own
        self.assertEqual(story.camps(s)["odds"], [])                                                       # and what was had out is over

    def test_what_one_thinks_of_another_and_a_life_told(self):
        s = self.state
        a, b = sorted(s["bots"])[:2]
        self.tell({"bot": a, "note": "I was glad of the rain today.", "kind": "reflection"}, {"bot": a, "note": "Too proud by half.", "kind": "opinion:" + b})
        self.tell({"bot": a, "note": "A good neighbour after all.", "kind": "opinion:" + b}, {"bot": a, "note": "It came when the town was young.", "kind": "story", "model": "Some-Chat"})
        self.assertEqual(story.thinks(self.rec, a, s["tick"]), {b: {"t": s["tick"] - 1, "text": "A good neighbour after all."}})     # the latest of them
        self.assertEqual(story.thinks(self.rec, b, s["tick"]), {})
        told = story.saga(self.rec, a, s["tick"])
        self.assertEqual((told["text"], told["model"]), ("It came when the town was young.", "Some-Chat"))
        self.assertEqual(story.saga(self.rec, b, s["tick"]), {})
        self.assertEqual([e["text"] for e in story.diary(self.rec, a, s["tick"], 3, RULES["day"])], ["I was glad of the rain today."])     # the diary holds its own thoughts only
        self.assertFalse([x for x in story.cards(self.rec, 0, s["tick"], thoughts=True) if x["kind"] == "note" and "neighbour" in x.get("text", "")])

    def test_who_stands_with_whom(self):
        s = self.state
        a, b, c, d, e = sorted(s["bots"], key=lambda k: int(k[1:]))[:5]
        for x in s["bots"].values():
            x["bonds"] = {}
        like = lambda x, y, l: [s["bots"][p]["bonds"].__setitem__(q, {"k": 0.8, "l": l}) for p, q in ((x, y), (y, x))]
        like(a, b, 0.7); like(b, c, 0.5); like(d, e, -0.5)
        s["bots"][a]["bonds"][c] = {"k": 0.5, "l": 0.9}                                      # liked by one side only: that is no bond
        got = story.camps(s)
        self.assertEqual(got["circles"], [[a, b, c]])                                        # a is b's friend and b is c's: one circle
        self.assertEqual(got["odds"], [{"a": d, "b": e, "why": "", "who": ""}])
        self.assertNotIn(a, got["alone"])
        self.assertIn(d, got["alone"])
        engine._grudge(s, s["bots"][a], s["bots"][b], "Bob had food while Olanu starved")
        got = story.camps(s)
        self.assertEqual(got["circles"], [[b, c]])                                           # a grudge takes one out of the circle
        self.assertIn({"a": a, "b": b, "why": "Bob had food while Olanu starved", "who": a}, got["odds"])                    # whose grievance it is
        self.assertEqual(story.town(self.rec, s, RULES)["camps"], got)
