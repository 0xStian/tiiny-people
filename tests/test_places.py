"""More places on the land (engine 32), in a world made from 8.0 on: where the ruins, the waterfall, the cave and the
lily pond come to lie, what there is round each once it is found, what an outing to each does, how it is told, and
that the past plays again as it was. A world of 8.0 to 8.3 gets them on the first moment it is opened by this version,
by a command kept with it; a town from before round 8 never. (What the page draws of it is looked at in a browser:
checks/placescheck.py.)"""
import copy, os, tempfile, unittest
from town import engine, host, minds, places, record, runner, server, society, story
from tests.test_founding import land_rules, before, turn, founded


def mine(s) -> dict:
    """The places of engine 32 in a world, by kind."""
    return {m["kind"]: m for m in (s.get("marks") or {}).values() if m["kind"] in places.KINDS}


def found_by(s, rules, kind, bid="b1"):
    """Someone has come upon a place of this kind: [the events]."""
    m, ev = mine(s)[kind], []
    engine._find(s, rules, s["bots"][bid], m, ev)
    return m, ev


def go(s, rules, bid, m):
    """Someone is out at the place, the outing all but over: [the events of its end]."""
    b = s["bots"][bid]
    b["pos"] = list(m["pos"])
    b["task"] = {"kind": "outing", "arg": m["id"], "path": [], "left": 1, "wait": 0, "spot": list(m["pos"])}
    if m["kind"] == "waterfall" and engine.clock(s, rules)["season"] == "summer":
        b["task"]["swim"] = True
    ev = []
    engine._finish(s, rules, b, engine.Rng(5), ev)
    return ev


class Given(unittest.TestCase):
    def test_the_founders_settle_and_the_land_has_its_four_more_places(self):
        for seed, shape in ((11, "valley"), (41, "lakeside"), (12, "highland")):
            s, rules, _ = founded(seed, shape)
            got = mine(s)
            self.assertIn("ruins", got, (seed, shape))
            self.assertIn("pond", got, (seed, shape))
            self.assertEqual(s["seeded"].count("places"), 1)
            fresh = engine.new_world(seed, rules, "T")
            self.assertEqual(mine(fresh), {})                                         # (not before the founders have chosen where to settle)
            turn(fresh, rules, [{"settle": 0, "votes": {}}])
            self.assertEqual({k: m["pos"] for k, m in mine(fresh).items()}, {k: m["pos"] for k, m in got.items()})
            self.assertFalse(any(m.get("found") for m in mine(fresh).values()))      # (nobody knows of them yet)
            w, steps = s["size"][0], engine._land(s, rules)[2]
            for m in got.values():
                self.assertGreaterEqual(steps[m["pos"][1] * w + m["pos"][0]], rules["places"]["near"][0])       # a good way out from the town's middle

    def test_each_lies_where_the_ground_is_right_for_it(self):
        T = None
        for seed, shape in ((11, "valley"), (41, "lakeside"), (12, "highland"), (13, "island"), (14, "forest")):
            s, rules, _ = founded(seed, shape)
            T = {k: t["char"] for k, t in rules["terrain"].items()}
            at = lambda x, y: s["rows"][y][x]
            for kind, m in mine(s).items():
                x, y = m["pos"]
                self.assertNotEqual(at(x, y), T["water"])
                if kind == "ruins":
                    self.assertIn(at(x, y), (T["meadow"], T["soil"]))
                if kind in ("waterfall", "pond"):
                    fx, fy = m["face"]
                    self.assertEqual(at(x + fx, y + fy), T["water"], (kind, seed))   # it looks out over water
                if kind == "waterfall":
                    self.assertIn(m["face"], ([1, 0], [0, 1]))                      # (the side one sees: the water falls towards whoever watches)
                    self.assertTrue(any(at(x + dx, y + dy) == T["rock"] for dx in range(-2, 3) for dy in range(-2, 3)))
                if kind == "cave":
                    fx, fy = m["face"]
                    self.assertEqual(at(x, y), T["rock"])
                    self.assertIn(at(x + fx, y + fy), (T["meadow"], T["soil"], T["forest"]))      # its mouth looks out on open ground

    def test_the_same_seed_puts_them_in_the_same_places(self):
        a, rules, _ = founded(41, "lakeside")
        b, _, _ = founded(41, "lakeside")
        self.assertEqual(mine(a), mine(b))

    def test_a_town_from_before_round_8_never_has_them(self):
        rules = before(land_rules(11))
        s = engine.new_world(11, rules, "T")
        for _ in range(60):
            turn(s, rules)
        self.assertIsNone(places.part(s, rules))
        self.assertEqual(places.seed(s, rules), [])
        self.assertEqual(mine(s), {})
        self.assertEqual(engine.command(s, rules, {"seed": ["places"]}), [])
        self.assertEqual(mine(s), {})

    def test_a_world_of_8_0_to_8_3_gets_them_when_it_is_opened_and_its_past_plays_as_it_was(self):
        usual = land_rules(41, "lakeside")
        old = copy.deepcopy(usual)
        old.pop("places")
        old["nodes"].pop("rubble")
        with tempfile.TemporaryDirectory() as d:
            rec, s = record.Record.create(os.path.join(d, "w.db"), 41, old, "T")
            town_ = runner.Town(rec, s, minds.Scripted(41))
            for _ in range(int(1.5 * old["day"])):
                town_.turn()
            self.assertEqual(mine(s), {})
            with rec.lock:
                rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '31')")
            self.assertTrue(rec.engine_changed(usual))
            rules = rec.rules()
            self.assertIn("places", rules)
            self.assertIn("rubble", rules["nodes"])
            self.assertEqual(rules["since"]["places"], rec.last_tick())
            added = host.new_land(rec, s)
            self.assertEqual(added, ["places"])
            self.assertTrue(mine(s))
            self.assertEqual(host.new_land(rec, s), [])                                  # (once)
            town_ = runner.Town(rec, s, minds.Scripted(41))
            town_.rules = rules
            for _ in range(120):
                town_.turn()
            engine._memo.clear()
            self.assertEqual(engine.digest(rec.latest()), engine.digest(s))                # the past plays again as it was, places and all
            rec.close()

    def test_a_town_from_before_round_8_that_is_opened_is_not_given_them(self):
        usual = land_rules(11)
        with tempfile.TemporaryDirectory() as d:
            old = before(usual)
            old.pop("places")
            old["nodes"].pop("rubble")
            rec, s = record.Record.create(os.path.join(d, "w.db"), 11, old, "T")
            with rec.lock:
                rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '31')")
            rec.engine_changed(usual)
            self.assertNotIn("places", rec.rules())
            self.assertNotIn("rubble", rec.rules()["nodes"])
            self.assertNotIn("places", host.new_land(rec, s))
            rec.close()


class Found(unittest.TestCase):
    def test_what_there_is_round_each_once_it_is_found(self):
        s, rules, _ = founded(41, "lakeside")
        T = {k: t["char"] for k, t in rules["terrain"].items()}
        want = {"ruins": "rubble", "waterfall": "fish", "cave": "ore", "pond": "reeds"}
        for kind, m in mine(s).items():
            before_ = {k for k, n in s["nodes"].items() if n["kind"] == want[kind]}
            found_by(s, rules, kind)
            new = {k for k, n in s["nodes"].items() if n["kind"] == want[kind]} - before_
            self.assertTrue(new, kind)
            for key in new:
                x, y = map(int, key.split(","))
                self.assertLessEqual(abs(x - m["pos"][0]) + abs(y - m["pos"][1]), 6)
                if want[kind] == "ore":
                    self.assertEqual(s["rows"][y][x], T["rock"])
                if want[kind] in ("fish", "reeds"):
                    self.assertTrue(any(s["rows"][y + dy][x + dx] == T["water"] for dx, dy in places.SIDES))      # on the shore

    def test_the_town_hears_of_it_and_its_finder_names_it(self):
        s, rules, _ = founded(41, "lakeside")
        m, ev = found_by(s, rules, "ruins")
        self.assertEqual([e["kind"] for e in ev if e["k"] == "discovered"], ["ruins"])
        self.assertEqual(engine.mark_name(rules, m, a=True), "the ruins of an old house")
        m["name"] = "Greywall"
        self.assertEqual(engine.mark_name(rules, m), "Greywall, the old ruins")
        for kind in mine(s):
            if kind != "ruins":
                found_by(s, rules, kind)
        f = server.frame(s, rules, nodes=True)
        self.assertTrue(any(q["kind"] == "ruins" for q in f["places"]))
        faced = [q for q in f["places"] if q["kind"] in ("waterfall", "pond", "cave")]
        self.assertTrue(faced and all("face" in q for q in faced))


class Outings(unittest.TestCase):
    def options(self, s, rules, bid):
        return {o["id"]: o for o in engine.options(s, rules, bid)}

    def test_once_found_each_is_an_outing_in_its_own_words(self):
        s, rules, _ = founded(41, "lakeside")
        for kind in mine(s):
            found_by(s, rules, kind)
        got = self.options(s, rules, "b2")
        lines = {m["kind"]: got.get(f"outing:{m['id']}", {}).get("text", "") for m in mine(s).values()}
        self.assertIn("look round", lines["ruins"])
        self.assertIn("who lived there", lines["ruins"])
        if "cave" in lines:
            self.assertIn("with a torch", lines["cave"])
        self.assertIn("lilies", lines["pond"])
        if "waterfall" in lines:
            season = engine.clock(s, rules)["season"]
            self.assertIn({"summer": "swim", "winter": "frozen"}.get(season, "listen to the water"), lines["waterfall"])

    def test_the_first_to_look_round_the_ruins_finds_something_and_only_the_first(self):
        s, rules, _ = founded(41, "lakeside")
        m, _ = found_by(s, rules, "ruins")
        ev = go(s, rules, "b2", m)
        relic = [e for e in ev if e["k"] == "relic"]
        self.assertEqual(len(relic), 1)
        self.assertIn(relic[0]["what"], rules["places"]["kinds"]["ruins"]["finds"])
        self.assertEqual(s["bots"]["b2"]["feel"][0], "wonder")
        self.assertEqual(m["relic"]["by"], "b2")
        self.assertFalse([e for e in go(s, rules, "b3", m) if e["k"] == "relic"])
        self.assertEqual(story.relic_text(relic[0], "Mira"), f"Mira found {relic[0]['what']} in the old ruins.")

    def test_two_at_the_lily_pond_together_come_away_closer(self):
        s, rules, _ = founded(41, "lakeside")
        m, _ = found_by(s, rules, "pond")
        a, b = s["bots"]["b2"], s["bots"]["b3"]
        was = a["bonds"].get("b3", {"l": 0})["l"]
        b.update(pos=list(m["pos"]), task={"kind": "outing", "arg": m["id"], "path": [], "left": 9, "wait": 0, "spot": list(m["pos"])})
        ev = go(s, rules, "b2", m)
        self.assertGreater(a["bonds"]["b3"]["l"], was)
        self.assertEqual([e for e in ev if e["k"] == "done"][0].get("with"), ["b3"])

    def test_in_summer_one_swims_under_the_waterfall_and_is_rested(self):
        for seed, shape in ((41, "lakeside"), (11, "valley"), (12, "highland"), (13, "island")):
            s, rules, _ = founded(seed, shape)
            if "waterfall" in mine(s):
                break
        else:
            self.skipTest("no waterfall in these lands")
        m, _ = found_by(s, rules, "waterfall")
        while engine.clock(s, rules)["season"] != "summer":
            s["tick"] += rules["day"]
        b = s["bots"]["b2"]
        b["energy"] = 40.0
        ev = go(s, rules, "b2", m)
        done = [e for e in ev if e["k"] == "done"][0]
        self.assertTrue(done.get("swam"))
        k = rules["places"]["kinds"]["waterfall"]
        self.assertAlmostEqual(b["energy"], 40.0 + k["rest"] + k["swim"], places=2)
        self.assertEqual(minds.visiting(s, {"kind": "outing", "arg": m["id"], "path": [], "swim": True}, {"his": "her"}), "swimming under the waterfall")

    def test_in_a_cave_nobody_gets_wet(self):
        s, rules, _ = founded(41, "lakeside")
        if "cave" not in mine(s):
            self.skipTest("no cave in this land")
        m, _ = found_by(s, rules, "cave")
        self.assertIn(tuple(m["pos"]), places.dry(s, rules))

    def test_a_curious_stand_in_mind_wants_to_go(self):
        s, rules, _ = founded(41, "lakeside")
        tr = {"curious": 0.9, "sociable": 0.2, "careful": 0.2}
        for kind in mine(s):
            self.assertGreater(places.weigh(s, rules, s["bots"]["b2"], kind, tr), 10, kind)

    def test_a_town_of_stand_in_minds_comes_upon_them_and_its_past_plays_as_it_was(self):
        rules = land_rules(41, "lakeside")
        with tempfile.TemporaryDirectory() as d:
            rec, s = record.Record.create(os.path.join(d, "w.db"), 41, rules, "T")
            town_ = runner.Town(rec, s, minds.Scripted(41))
            got = []
            while s["tick"] < 12 * rules["day"]:
                got += town_.turn()
            self.assertTrue(mine(s))
            self.assertTrue([e for e in got if e["k"] == "discovered" and e["kind"] in places.KINDS], "nobody came upon any of the four in twelve days")
            engine._memo.clear()
            self.assertEqual(engine.digest(rec.latest()), engine.digest(s))           # (the past plays again as it was)
            rec.close()


class Told(unittest.TestCase):
    def test_a_find_is_told(self):
        self.assertIn("relic", story.TOLD)
        self.assertIn("relic", story.HEADS)
        e = {"t": 0, "k": "relic", "bot": "b1", "mark": "m6", "kind": "cave", "what": "paintings of deer and hunters on its walls", "pos": [3, 3]}
        self.assertEqual(story.relic_text(e, "Kodo"), "Kodo went into the cave with a torch and found paintings of deer and hunters on its walls.")
        self.assertIn("ruins", society.PLACES)
        self.assertIn("lily", society.PLACE_WORDS["pond"])
        self.assertIn("relic", __import__("town.tales", fromlist=["STIRS"]).STIRS)


if __name__ == "__main__":
    unittest.main()
