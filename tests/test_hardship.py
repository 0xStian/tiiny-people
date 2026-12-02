"""What makes life in the town hard, and what keeps it from being senseless: hunger and what a body does about it,
the sky and what it costs, grudges and how they end, and the ways creatures walk."""
import json, os, tempfile, unittest
from pathlib import Path
from town import bots as botlib
from town import engine, host, minds, record, story

RULES = json.loads((Path(__file__).resolve().parent.parent / "town" / "rules.json").read_text())


def world(seed=3, **changes):
    rules = json.loads(json.dumps(RULES))
    rules.update(changes)
    engine._memo.clear()
    s = engine.new_world(seed, rules)
    for b in s["bots"].values():
        b["task"] = None
    return s, rules


def still(rules):
    """The same rules under a sky that never changes."""
    r = json.loads(json.dumps(rules))
    r.pop("weather", None)
    return r


def a_moment(s, rules, want):
    """Move the world's clock to the start of the next block of time whose sky is `want`(sky dict) -> bool."""
    for block in range(s["tick"] // engine.BLOCK + 1, s["tick"] // engine.BLOCK + 4000):
        if want(engine.weather(s, rules, block * engine.BLOCK), engine.clock(dict(s, tick=block * engine.BLOCK), rules)):
            s["tick"] = block * engine.BLOCK
            return s["tick"]
    raise AssertionError("no such sky in 4000 blocks")


def ids(s, rules, bid):
    return [o["id"] for o in engine.options(s, rules, bid)]


class Hunger(unittest.TestCase):
    def test_food_has_room_of_its_own(self):
        s, rules = world()
        rules = still(rules)
        a = sorted(s["bots"])[0]
        A = s["bots"][a]
        A["pack"] = {"wood": rules["carry"]}                       # its arms are full
        self.assertEqual((engine.room(rules, A, "wood"), engine.room(rules, A, "stone"), engine.room(rules, A, "food")), (0, 0, rules["carry_food"]))
        self.assertIn("gather:food", ids(s, rules, a))
        self.assertNotIn("gather:wood", ids(s, rules, a))
        engine.command(s, rules, {"bot": a, "intent": "gather:food"})
        for _ in range(200):
            if not A["task"]:
                break
            engine.step(s, rules)
        self.assertGreater(A["pack"].get("food", 0), 0)
        self.assertEqual(A["pack"]["wood"], rules["carry"])
        # and a pouch that is full takes no more food, whatever its arms hold
        A["pack"] = {"food": rules["carry_food"]}
        self.assertNotIn("gather:food", ids(s, rules, a))
        self.assertEqual(engine.room(rules, A, "wood"), rules["carry"])

    def test_a_yard_full_of_wood_leaves_the_shelves_free_for_food(self):
        s, rules = world()
        rules = still(rules)
        a = sorted(s["bots"])[0]
        A = s["bots"][a]
        yard = rules["buildings"]["store"]["yard"]
        s["buildings"]["h900"] = {"id": "h900", "kind": "store", "pos": list(A["pos"]), "done": True, "progress": 9999.0, "by": a, "since": 0, "name": "",
                                  "goods": {"wood": yard, "stone": yard, "food": 4}}
        A["pack"] = {"wood": 12, "food": 6}
        self.assertIn("store", ids(s, rules, a))                   # the food still has a place
        engine.command(s, rules, {"bot": a, "intent": "store"})
        for _ in range(20):
            engine.step(s, rules)
        self.assertEqual((s["buildings"]["h900"]["goods"]["food"], A["pack"]), (8, {"wood": 12, "food": 2}))
        A["task"] = None
        self.assertNotIn("store", ids(s, rules, a))                # nothing it carries fits any more
        self.assertNotIn("take:food", ids(s, rules, a))            # (it has two to eat: nobody walks to the store for a third)
        A["pack"]["food"] = 1
        self.assertIn("take:food", ids(s, rules, a))               # but food can be fetched, with arms full of wood
        A["pack"] = {"food": 3}
        self.assertNotIn("store", ids(s, rules, a))                # and nobody carries a single piece of food over there
        A["pack"] = {"food": 6}
        self.assertIn("store", ids(s, rules, a))
        A["pack"] = {"food": 2, "stone": 4}
        self.assertNotIn("store", ids(s, rules, a))                # (the yard is full of stone)
        s["buildings"]["h900"]["goods"]["stone"] = 0
        self.assertIn("store", ids(s, rules, a))                   # four of something is worth the walk

    def test_nobody_fetches_wood_nobody_needs(self):
        s, rules = world()
        rules = still(rules)
        for rule in rules["buildings"].values():
            rule["most"] = [0, 0]                                  # a town that has everything it can use
        a = sorted(s["bots"])[0]
        A = s["bots"][a]
        self.assertEqual(engine._lacks(s, rules), [])
        self.assertNotIn("gather:wood", ids(s, rules, a))
        self.assertNotIn("gather:stone", ids(s, rules, a))
        self.assertIn("gather:food", ids(s, rules, a))
        s["buildings"]["h901"] = {"id": "h901", "kind": "shelter", "pos": [A["pos"][0] + 2, A["pos"][1]], "done": False, "progress": 0.0, "by": a, "since": 0,
                                  "touched": s["tick"], "name": "", "need": {"wood": 12}}
        self.assertIn("gather:wood", ids(s, rules, a))             # a site waits for wood: now there is a use for it
        self.assertNotIn("gather:stone", ids(s, rules, a))
        A["pack"] = {"wood": 12}
        self.assertNotIn("gather:wood", ids(s, rules, a))          # and it carries all the site asks for
        del s["buildings"]["h901"]
        A["pack"] = {}
        s["buildings"]["h900"] = {"id": "h900", "kind": "store", "pos": list(A["pos"]), "done": True, "progress": 9999.0, "by": a, "since": 0, "name": "", "goods": {"wood": 5}}
        self.assertIn("gather:wood", ids(s, rules, a))             # a store keeps a small reserve
        s["buildings"]["h900"]["goods"]["wood"] = rules["reserve"]
        self.assertNotIn("gather:wood", ids(s, rules, a))

    def test_a_starving_body_goes_for_food_by_itself(self):
        s, rules = world()
        rules = still(rules)
        a = sorted(s["bots"])[0]
        A = s["bots"][a]
        for b in s["bots"].values():
            b["pos"] = [0, 0]
        A.update(pos=list(s["center"]), pack={"wood": 12}, hunger=95.0)
        # the only food left on the land is further away than a creature normally looks
        dist, _ = engine.reach(s, rules, A["pos"], far=True)
        w = s["size"][0]
        far = {k: dist[int(k.split(",")[1]) * w + int(k.split(",")[0])] for k, n in s["nodes"].items() if rules["nodes"][n["kind"]]["gives"] == "food"}
        key = max(far, key=lambda k: (far[k], k))
        self.assertGreater(far[key], engine.REACH)
        for k in list(s["nodes"]):
            if k != key and rules["nodes"][s["nodes"][k]["kind"]]["gives"] == "food":
                del s["nodes"][k]
        engine._memo.clear()
        self.assertNotIn("gather:food", ids(s, rules, a))          # no mind is offered it: it is out of sight
        ate, low = None, 100.0
        for _ in range(900):
            events = engine.step(s, rules)                         # nobody chooses anything: the body acts
            low = min(low, A["health"])
            if any(e["k"] == "done" and e.get("what") == "eat" and e.get("reflex") and e["bot"] == a for e in events):
                ate = s["tick"]
                break
        self.assertIsNotNone(ate)
        self.assertLess(A["hunger"], 95.0)
        self.assertEqual(A["pack"]["wood"], 12)                    # it didn't have to put anything down for it
        # where there is nothing to eat at all, it doesn't walk in circles: it looks again now and then
        del s["nodes"][key]
        A.update(hunger=95.0, pack={}, task=None)
        engine._memo.clear()
        engine.step(s, rules)
        self.assertIsNone(A["task"])
        self.assertGreater(A["fetch_at"], s["tick"])

    def test_a_harvest_that_does_not_fit_stays_on_the_field(self):
        s, rules = world()
        rules = still(rules)
        a, b = sorted(s["bots"])[:2]
        A, B = s["bots"][a], s["bots"][b]
        s["buildings"]["h902"] = {"id": "h902", "kind": "field", "pos": list(A["pos"]), "done": True, "progress": 9999.0, "by": a, "since": 0, "name": "",
                                  "planted": 1, "grown": 9999, "ready": True}
        A["pack"] = {"wood": 12, "food": rules["carry_food"] - 3}
        self.assertIn("farm:h902", ids(s, rules, a))
        engine.command(s, rules, {"bot": a, "intent": "farm:h902"})
        got = None
        for _ in range(60):
            for e in engine.step(s, rules):
                if e["k"] == "done" and e.get("what") == "farm":
                    got = e["got"]
        field = s["buildings"]["h902"]
        self.assertEqual((got, A["pack"]["food"], field["crop"], field["ready"]), (3, rules["carry_food"], rules["buildings"]["field"]["yield"] - 3, True))
        self.assertNotIn("farm:h902", ids(s, rules, a))            # its pouch is full and there is no store: it leaves the rest
        B.update(pos=list(A["pos"]), pack={}, task=None)
        engine.command(s, rules, {"bot": b, "intent": "farm:h902"})
        for _ in range(60):
            engine.step(s, rules)
        self.assertEqual((B["pack"]["food"], field.get("crop"), field["ready"]), (7, None, False))     # the next one takes it, and the field is sown again
        self.assertEqual(field["grown"] < 100, True)

    def test_eating_goes_on_while_someone_talks_to_it(self):
        s, rules = world()
        rules = still(rules)
        a = sorted(s["bots"])[0]
        A = s["bots"][a]
        A.update(hunger=96.0, pack={"food": 2}, pause=40)
        for _ in range(rules["eat_time"] + 2):
            engine.step(s, rules)
        self.assertLess(A["hunger"], 70.0)

    def test_a_gift_never_overfills_a_pouch(self):
        s, rules = world()
        rules = still(rules)
        a, b = sorted(s["bots"])[:2]
        A, B = s["bots"][a], s["bots"][b]
        for x in s["bots"].values():
            x["pos"] = [0, 0]
        A.update(pos=list(s["center"]), pack={"food": 5})
        B.update(pos=[s["center"][0] + 1, s["center"][1]], hunger=70.0, pack={"food": rules["carry_food"] - 1})
        self.assertNotIn(f"give:{b}", ids(s, rules, a))            # it has room for one more only
        B["pack"] = {"food": 1, "wood": 12}
        self.assertIn(f"give:{b}", ids(s, rules, a))               # arms full of wood are no reason not to be given food

    def test_the_story_says_how_someone_came_to_starve(self):
        s, rules = world()
        rules = still(rules)
        a = sorted(s["bots"])[0]
        A = s["bots"][a]
        for k in list(s["nodes"]):
            del s["nodes"][k]                                      # a land with nothing to eat on it
        A.update(pack={"wood": 3}, hunger=100.0, health=0.0, ate=rules["day"] * 2 + 5, home=None, sex="she")
        s["tick"] = rules["day"] * 5 - 1
        died = [e for e in engine.step(s, rules) if e["k"] == "died" and e["bot"] == a]
        self.assertEqual((died[0]["why"], died[0]["pack"], died[0]["ate"], died[0]["home"], died[0]["food"]), ("hunger", {"wood": 3}, rules["day"] * 2 + 5, False, 0))
        self.assertEqual(story.last_days(died[0], rules["day"]),
                         "She had last eaten on day 3. She carried 3 wood, and nothing to eat. There was nothing to eat anywhere she could walk to. She had no bed.")
        self.assertEqual(story.last_days(dict(died[0], sex="he", food=2, home="h1"), rules["day"]),
                         "He had last eaten on day 3. He carried 3 wood, and nothing to eat. Food lay within his reach in 2 places, but he came too late.")
        old = {k: v for k, v in died[0].items() if k != "sex"}            # a death recorded before they were she and he is told as it was
        self.assertTrue(story.last_days(old, rules["day"]).startswith("It had last eaten on day 3. It carried 3 wood"))
        self.assertEqual(story.last_days({"why": "old age", "pack": {}}, rules["day"]), "")
        self.assertEqual(story.last_days({"why": "hunger"}, rules["day"]), "")             # a death from before such things were kept


class Ways(unittest.TestCase):
    def test_nobody_walks_through_a_building(self):
        s, rules = world()
        rules = still(rules)
        cx, cy = s["center"]                                       # the middle of the map is open meadow, nine tiles across
        a = sorted(s["bots"])[0]
        A = s["bots"][a]
        A["pos"] = [cx - 3, cy]
        straight = engine._way(s, engine.reach(s, rules, A["pos"])[1], [cx + 3, cy])
        self.assertIn([cx, cy], straight)
        s["buildings"]["h900"] = {"id": "h900", "kind": "shelter", "pos": [cx, cy], "done": True, "progress": 9999.0, "by": a, "since": 0, "name": ""}
        dist, prev = engine.reach(s, rules, A["pos"])
        around = engine._way(s, prev, [cx + 3, cy])
        self.assertNotIn([cx, cy], around)                         # the way leads around it
        self.assertEqual(around[-1], [cx + 3, cy])
        self.assertEqual(engine._way(s, prev, [cx, cy])[-1], [cx, cy])            # but one can walk to it
        home = engine._way(s, engine.reach(s, rules, [cx, cy])[1], [cx + 3, cy])
        self.assertEqual(home[-1], [cx + 3, cy])                   # and away from it
        s["buildings"]["h900"]["kind"] = "field"
        self.assertIn([cx, cy], engine._way(s, engine.reach(s, rules, A["pos"])[1], [cx + 3, cy]))       # a field is open ground

    def test_no_building_closes_a_strip_of_land(self):
        s, rules = world()
        water = rules["terrain"]["water"]["char"]
        cx, cy = s["center"]
        rows = [list(r) for r in s["rows"]]
        for x in range(cx - 4, cx + 5):                            # a strip of land one tile wide, water on both sides
            rows[cy - 1][x] = rows[cy + 1][x] = water
        s["rows"] = ["".join(r) for r in rows]
        self.assertTrue(engine._narrow(s, rules, cx, cy))
        self.assertFalse(engine._narrow(s, rules, cx, cy + 3))
        site = engine._site_for(s, rules, "shelter")
        self.assertFalse(engine._narrow(s, rules, site[0], site[1]))

    def test_the_maker_counts_the_land_it_shows(self):
        # the same seed with more water is another land: what lies within reach is counted anew
        dry = host.preview({"seed": 5, "bots": 6, "map": {"size": 48, "shape": "island", "water": 0.2}})
        wet = host.preview({"seed": 5, "bots": 6, "map": {"size": 48, "shape": "island", "water": 1.0}})
        engine._memo.clear()
        again = host.preview({"seed": 5, "bots": 6, "map": {"size": 48, "shape": "island", "water": 1.0}})
        self.assertEqual(wet["near"], again["near"])
        self.assertNotEqual(dry["world"]["rows"], wet["world"]["rows"])


class Sky(unittest.TestCase):
    def test_the_sky_depends_on_nothing_but_the_seed_and_the_time(self):
        s, rules = world(7)
        t = s["tick"] + 5000
        self.assertEqual(engine.weather(s, rules, t), engine.weather(json.loads(json.dumps(s)), rules, t))
        engine._memo.clear()
        first = [engine.weather(s, rules, b * engine.BLOCK)["sky"] for b in range(400)]
        other, _ = world(8)
        self.assertNotEqual(first, [engine.weather(other, rules, b * engine.BLOCK)["sky"] for b in range(400)])
        self.assertEqual(first, [engine.weather(s, rules, b * engine.BLOCK)["sky"] for b in range(400)])
        self.assertTrue(set(first) <= set(engine.SKIES))
        self.assertEqual(engine.weather(s, still(rules)), {"sky": "clear", "wind": 0.0, "snow": 0.0, "cold": False, "none": True})
        late = dict(rules, weather=dict(rules["weather"], **{"from": 10 ** 6}))                    # a world that got its weather later: none before
        self.assertTrue(engine.weather(s, late, 999999).get("none"))
        self.assertFalse(engine.weather(s, late, 10 ** 6).get("none"))

    def test_every_season_has_its_weather(self):
        s, rules = world(11)
        year = rules["season_days"] * 4 * rules["day"]
        seen = {}
        for t in range(0, 3 * year, engine.BLOCK):
            season = engine.clock(dict(s, tick=t), rules)["season"]
            sky = engine.weather(s, rules, t)
            seen.setdefault(season, []).append(sky["sky"])
            if sky["sky"] == "snow":
                self.assertEqual(season, "winter")
            if sky["sky"] == "rain":
                self.assertNotEqual(season, "winter")
            if season == "summer":
                self.assertEqual(sky["snow"], 0.0)                 # no snow lies in summer
        share = lambda season, skies: sum(1 for x in seen[season] if x in skies) / len(seen[season])
        for season in rules["seasons"]:
            self.assertGreater(share(season, ("clear", "cloudy", "fog")), 0.5, season)             # mostly one can be outside
            self.assertGreater(share(season, ("rain", "snow", "storm")), 0.08, season)             # but something falls in every season
            self.assertLess(share(season, ("storm",)), 0.12, season)
        self.assertGreater(share("autumn", ("rain", "storm")), share("summer", ("rain", "storm")))
        self.assertTrue(any(engine.weather(s, rules, t)["snow"] > 0.5 for t in range(0, 3 * year, engine.BLOCK)))

    def test_the_cold_bites_whoever_has_no_roof(self):
        s, rules = world()
        t = a_moment(s, rules, lambda sky, now: sky["cold"] and now["night"] and sky["sky"] in ("clear", "cloudy"))
        a, b, c = sorted(s["bots"])[:3]
        A, B, C = s["bots"][a], s["bots"][b], s["bots"][c]
        for x in s["bots"].values():
            x.update(pos=[0, 0], hunger=20.0, health=80.0, task=None)
        s["nodes"] = {}                                            # a bare land: whoever starves here finds nothing
        cx, cy = s["center"]
        s["buildings"]["h900"] = {"id": "h900", "kind": "shelter", "pos": [cx, cy], "done": True, "progress": 9999.0, "by": a, "since": 0, "name": ""}
        A.update(pos=[cx, cy], home="h900", task={"kind": "rest", "arg": "", "path": [], "left": 400, "wait": 0})     # asleep at home
        B.update(pos=[cx + 2, cy], task={"kind": "rest", "arg": "", "path": [], "left": 400, "wait": 0})              # asleep under the open sky
        C.update(pos=[cx + 4, cy], hunger=100.0, health=3.0, pack={})                                                          # out in it, and starving
        for _ in range(100):
            engine.step(s, rules)
        self.assertGreater(A["health"], 80.0)                      # under a roof it mends
        self.assertAlmostEqual(B["health"], 80.0 - 100 * rules["needs"]["cold_damage"], places=1)
        self.assertEqual((B["feel"][0], botlib.mood(B)), ("freezing", "freezing"))
        B["sex"] = "he"
        self.assertIn("is freezing: he has no roof over his head in this cold", minds.body(B))
        self.assertIn("bitterly cold", minds.when(s, rules))
        # the cold alone kills nobody who has eaten; with hunger it does, and the story says so
        B["health"] = 0.02                                         # one more cold minute would take it below nothing
        s["tick"] = (s["tick"] // rules["day"] + 1) * rules["day"] - 1
        died = [e for e in engine.step(s, rules) if e["k"] == "died"]
        self.assertIn(b, s["bots"])
        self.assertEqual(s["bots"][b]["health"], 1.0)
        self.assertEqual([(e["bot"], e["why"]) for e in died], [(c, "hunger and cold")])

    def test_a_storm_undoes_work_and_keeps_everyone_from_fishing(self):
        s, rules = world()
        a = sorted(s["bots"])[0]
        A = s["bots"][a]
        cx, cy = s["center"]
        work = rules["buildings"]["shelter"]["work"]
        s["buildings"]["h900"] = {"id": "h900", "kind": "shelter", "pos": [cx + 2, cy], "done": False, "progress": 600.0, "by": a, "since": 0, "touched": 0, "name": "", "need": {}}
        s["buildings"]["h901"] = {"id": "h901", "kind": "store", "pos": [cx - 2, cy], "done": True, "progress": 9999.0, "by": a, "since": 0, "name": "", "goods": {}}
        t = a_moment(s, rules, lambda sky, now: sky["sky"] == "storm")
        s["tick"] = t - 1
        s["buildings"]["h900"]["touched"] = t
        events = engine.step(s, rules)
        storm = [e for e in events if e["k"] == "storm"]
        self.assertEqual([(e["building"], e["lost"]) for e in storm], [("h900", 5)])
        self.assertEqual(s["buildings"]["h900"]["progress"], 600.0 - 0.05 * work)
        self.assertEqual(s["buildings"]["h901"]["progress"], 9999.0)                      # what is finished stands
        self.assertIn("storm is raging", minds.when(s, rules))
        # fishing
        for k in list(s["nodes"]):
            del s["nodes"][k]
        s["nodes"][f"{cx + 1},{cy}"] = {"kind": "fish", "stock": 8, "back": 0}
        A.update(pos=[cx, cy], pack={}, task=None, hunger=30.0)
        engine._memo.clear()
        self.assertNotIn("gather:food", ids(s, rules, a))
        self.assertIn("gather:food", ids(s, still(rules), a))
        # and whoever is out in it tires faster than under a roof
        B = s["bots"][sorted(s["bots"])[1]]
        A.update(energy=50.0, pos=[cx, cy])
        B.update(energy=50.0, pos=[cx - 2, cy], task=None)         # in the store
        engine.step(s, rules)
        self.assertLess(A["energy"], B["energy"])

    def test_rain_helps_what_grows(self):
        s, rules = world()
        cx, cy = s["center"]
        t = a_moment(s, rules, lambda sky, now: sky["sky"] == "rain" and now["season"] != "winter")
        t += 20 - t % 20 if t % 20 else 0
        field = lambda: {"id": "h900", "kind": "field", "pos": [cx, cy], "done": True, "progress": 9999.0, "by": "b1", "since": 0, "name": "", "planted": 1, "grown": 0}
        wet, dry = json.loads(json.dumps(s)), json.loads(json.dumps(s))
        for w in (wet, dry):
            w["tick"] = t - 1
            w["buildings"]["h900"] = field()
            w["nodes"] = {f"{cx + 1},{cy}": {"kind": "berries", "stock": 0, "back": t + 400}}
        engine.step(wet, rules)
        engine.step(dry, still(rules))
        self.assertEqual((wet["buildings"]["h900"]["grown"], dry["buildings"]["h900"]["grown"]), (30, 20))
        self.assertEqual((wet["nodes"][f"{cx + 1},{cy}"]["back"], dry["nodes"][f"{cx + 1},{cy}"]["back"]), (t + 390, t + 400))

    def test_a_world_chooses_its_weather(self):
        self.assertNotIn("weather", host.rules_for({"weather": "none"}))
        usual, harsh, gentle = (host.rules_for({"weather": k})["weather"] for k in ("usual", "harsh", "gentle"))
        self.assertEqual(host.rules_for({})["weather"], usual)
        self.assertGreater(harsh["cold"], usual["cold"])
        self.assertLess(gentle["storm"], usual["storm"])
        self.assertEqual(host.preview({"weather": "harsh"})["world"]["weather"], "harsh")


class Grudges(unittest.TestCase):
    def pair(self):
        s, rules = world()
        rules = still(rules)
        a, b, c = sorted(s["bots"])[:3]
        for x in s["bots"].values():
            x.update(pos=[0, 0], task=None)
        cx, cy = s["center"]
        s["bots"][a]["pos"], s["bots"][b]["pos"], s["bots"][c]["pos"] = [cx, cy], [cx + 1, cy], [cx, cy + 1]
        for x, y in ((a, b), (b, a), (a, c), (c, a), (b, c), (c, b)):
            s["bots"][x]["bonds"][y] = {"k": 0.6, "l": 0.5}
        return s, rules, a, b, c

    def test_what_another_is_to_someone(self):
        s, rules, a, b, c = self.pair()
        A = s["bots"][a]
        A["sex"] = "she"
        self.assertEqual(engine.knows(A, b), "a friend")
        A["bonds"][b]["l"] = 0.8
        self.assertEqual(engine.knows(A, b), "a close friend")
        A["bonds"][b] = {"k": 0.0, "l": 0.0}
        self.assertEqual(engine.knows(A, b), "a stranger")
        A["bonds"][b] = {"k": 0.06, "l": 0.03}                     # one talk later it is no stranger any more (on the device a neighbour of four days was still called one)
        self.assertEqual((engine.knows(A, b), engine.stands(A, b)), ("someone she has met", "met"))
        A["bonds"][b] = {"k": 0.6, "l": 0.2}
        self.assertEqual((engine.knows(A, b), engine.stands(A, b)), ("someone she knows", "known"))
        engine._grudge(s, A, s["bots"][b], "Bob took her seat")
        self.assertEqual((engine.knows(A, b), engine.sore(A, b)), ("someone she is sore at", "Bob took her seat"))
        self.assertIn("someone she has a bone to pick with", next(o["text"] for o in engine.options(s, rules, a) if o["id"] == f"talk:{b}"))      # as the choice to go to it is worded
        A["bonds"][b]["l"] = -0.5
        self.assertEqual(engine.knows(A, b), "someone she can't stand")
        self.assertIn("someone she can't stand", next(o["text"] for o in engine.options(s, rules, a) if o["id"] == f"talk:{b}"))

    def test_a_quarrel_and_making_up(self):
        s, rules, a, b, c = self.pair()
        A, B = s["bots"][a], s["bots"][b]
        out = engine.command(s, rules, {"bot": a, "bond": b, "by": -0.5, "why": "They fell out over who should fetch the stone."})
        self.assertEqual((out[0]["k"], out[0]["by"], out[0]["quarrel"], out[0]["why"]), ("bond", -0.2, True, "They fell out over who should fetch the stone."))
        self.assertEqual((A["bonds"][b]["l"], B["bonds"][a]["l"]), (0.3, 0.3))
        A["sex"], B["sex"] = "she", "he"
        self.assertEqual((engine.knows(A, b), engine.knows(B, a)), ("someone she is sore at", "someone he is sore at"))
        self.assertEqual((engine.stands(A, b), engine.stands(B, a)), ("sore", "sore"))
        self.assertEqual((A["feel"][0], B["feel"][0]), ("angry", "angry"))
        self.assertIn(f"is angry with {B['name']} after their quarrel", minds.body(A))
        # standing together doesn't mend it
        engine.command(s, rules, {"bot": a, "intent": f"talk:{b}"})
        for _ in range(rules["talk_time"] + 3):
            engine.step(s, rules)
        self.assertLessEqual(A["bonds"][b]["l"], 0.3)
        # a small thing changes nothing between them; kind words end it
        self.assertNotIn("quarrel", engine.command(s, rules, {"bot": a, "bond": b, "by": -0.03})[0])
        out = engine.command(s, rules, {"bot": b, "bond": a, "by": 0.1, "why": "Asa said it was sorry."})
        self.assertTrue(out[0]["made_up"])
        self.assertEqual((engine.sore(A, b), engine.sore(B, a), A["feel"][0]), ("", "", "relieved"))
        self.assertEqual(engine.command(s, rules, {"bot": a, "bond": a, "by": 0.1}), [])
        self.assertEqual(engine.command(s, rules, {"bot": a, "bond": "nobody", "by": 0.1}), [])
        self.assertEqual(engine.command(s, rules, {"bot": a, "bond": b, "by": "much"}), [])

    def test_bad_terms_a_grievance_had_out_and_what_one_hears_of_a_third(self):
        s, rules, a, b, c = self.pair()
        A, B, C = s["bots"][a], s["bots"][b], s["bots"][c]
        # a talk that left them plainly further apart, without being a quarrel: on bad terms, both sore, nobody in a rage
        A["sex"], B["sex"] = "she", "he"
        out = engine.command(s, rules, {"bot": a, "bond": b, "by": -0.08, "why": "Neither gave way."})[0]
        self.assertEqual((out["by"], out.get("words"), out.get("quarrel")), (-0.08, True, None))
        self.assertEqual((engine.sore(A, b), engine.sore(B, a)), (f"she had words with {B['name']}", f"he had words with {A['name']}"))
        self.assertFalse(A.get("feel"))
        # whoever was sore already stays so for the older reason, and from then
        engine._grudge(s, A, C, f"{C['name']} took her seat")
        since = A["sore"][c][1]
        s["tick"] += 50
        engine.command(s, rules, {"bot": a, "bond": c, "by": -0.07})
        self.assertEqual((A["sore"][c], engine.sore(C, a)), ([f"{C['name']} took her seat", since], f"{botlib.pro(C)['he']} had words with {A['name']}"))
        # an ordinary talk ends nothing; a grievance said to the other's face does, unless that ends in a new quarrel
        self.assertNotIn("aired", engine.command(s, rules, {"bot": a, "bond": b, "by": 0.02})[0])
        self.assertTrue(engine.sore(A, b))
        out = engine.command(s, rules, {"bot": a, "bond": b, "by": 0.02, "aired": True})[0]
        self.assertEqual((out.get("aired"), out.get("made_up"), engine.sore(A, b), engine.sore(B, a)), (True, None, "", ""))
        self.assertFalse(A.get("feel"))                             # it is over; nobody is glad about it as after kind words
        out = engine.command(s, rules, {"bot": a, "bond": c, "by": -0.15, "aired": True})[0]
        self.assertEqual((out.get("quarrel"), out.get("aired"), bool(engine.sore(A, c))), (True, None, True))
        self.assertNotIn("aired", engine.command(s, rules, {"bot": b, "bond": c, "by": 0.0, "aired": True})[0])        # nothing stood between those two
        # what one hears of a third changes what it makes of it, and nothing else
        was = (B["bonds"][c]["l"], C["bonds"][b]["l"], B["bonds"][c]["k"])
        out = engine.command(s, rules, {"bot": b, "bond": c, "by": -0.03, "one": True, "why": f"{A['name']} spoke ill of it"})
        self.assertEqual(out, [{"t": s["tick"], "k": "sway", "bot": b, "other": c, "by": -0.03, "why": f"{A['name']} spoke ill of it"}])
        self.assertEqual((B["bonds"][c]["l"], C["bonds"][b]["l"], B["bonds"][c]["k"]), (round(was[0] - 0.03, 3), was[1], was[2]))
        self.assertEqual(engine.sore(B, c), "")

    def test_what_one_thinks_of_another_colours_how_it_likes_it(self):
        s, rules, a, b, c = self.pair()
        A, B = s["bots"][a], s["bots"][b]
        was = A["bonds"][b]["l"]
        out = engine.command(s, rules, {"bot": a, "note": f"{B['name']} shares whatever it has.", "kind": f"opinion:{b}", "lean": 0.8})[0]
        self.assertEqual((out["k"], out["kind"], out["lean"], out.get("sore")), ("note", f"opinion:{b}", 0.8, None))
        self.assertEqual((A["bonds"][b]["l"], B["bonds"][a]["l"]), (round(was + 0.04, 3), was))         # its own view only
        # cross enough, and it is sore at the other for what it finds
        A["sex"] = "he"
        out = engine.command(s, rules, {"bot": a, "note": f"{B['name']} never lifts a hand at the shelter.", "kind": f"opinion:{b}", "lean": -0.9})[0]
        self.assertEqual((out["lean"], out["sore"]), (-0.9, True))
        self.assertEqual((engine.sore(A, b), engine.knows(A, b)), (f"he finds that {B['name']} never lifts a hand at the shelter", "someone he is sore at"))
        self.assertEqual(engine.sore(B, a), "")
        since = A["sore"][b][1]
        s["tick"] += 30
        self.assertNotIn("sore", engine.command(s, rules, {"bot": a, "note": f"{B['name']} is lazy.", "kind": f"opinion:{b}", "lean": -1})[0])       # sore already: for the first reason
        self.assertEqual(A["sore"][b][1], since)
        # a mild remark, a note about nobody, or one without a leaning changes nothing between them
        was = A["bonds"][c]["l"]
        self.assertNotIn("sore", engine.command(s, rules, {"bot": a, "note": "Slow, but steady.", "kind": f"opinion:{c}", "lean": -0.3})[0])
        self.assertEqual(A["bonds"][c]["l"], round(was - 0.015, 3))
        for cmd in ({"note": "A quiet day.", "kind": "reflection", "lean": -1}, {"note": "Fine.", "kind": f"opinion:{c}"}, {"note": "Me.", "kind": f"opinion:{a}", "lean": -1},
                    {"note": "Who?", "kind": "opinion:nobody", "lean": -1}, {"note": "Hm.", "kind": f"opinion:{c}", "lean": "very"}):
            self.assertNotIn("lean", engine.command(s, rules, dict(cmd, bot=a))[0])
        self.assertEqual((A["bonds"][c]["l"], engine.sore(A, c)), (round(was - 0.015, 3), ""))
        # nobody is at odds with the whole town over what it thinks: sore at two, a third view stays a view
        d = next(k for k in sorted(s["bots"]) if k not in (a, b, c))
        self.assertTrue(engine.command(s, rules, {"bot": a, "note": f"{s['bots'][c]['name']} hoards the fish.", "kind": f"opinion:{c}", "lean": -0.9})[0]["sore"])
        self.assertNotIn("sore", engine.command(s, rules, {"bot": a, "note": f"{s['bots'][d]['name']} hoards the wood.", "kind": f"opinion:{d}", "lean": -0.9})[0])
        self.assertEqual(sorted(A["sore"]), sorted([b, c]))

    def test_where_grudges_come_from_and_how_they_fade(self):
        s, rules, a, b, c = self.pair()
        A, B, C = s["bots"][a], s["bots"][b], s["bots"][c]
        # a custom voted down: the proposer takes it hardest from whoever it knows best among those against
        A["traits"]["stubborn"] = 0.2
        A["bonds"][c]["k"] = 0.9
        A["sex"] = "she"
        engine.command(s, rules, {"bot": a, "custom": "We rise before the sun.", "yes": [a], "no": [b, c]})
        self.assertEqual((engine.sore(A, c), engine.sore(A, b)), (f"{C['name']} voted against the custom she proposed", ""))
        self.assertEqual(A["bonds"][c]["l"], 0.42)
        engine.command(s, rules, {"bot": b, "custom": "We share our fish.", "yes": [a, b], "no": [c]})        # one that is kept hurts nobody
        self.assertEqual(B.get("sore"), {})
        # turned down
        out = engine.command(s, rules, {"bot": b, "intent": f"raise:{a}", "consent": False}) if f"raise:{a}" in ids(s, rules, b) else None
        if out:
            self.assertIn(f"turned {botlib.pro(B)['him']} down", engine.sore(B, a))
        # someone starves while another has food to spare
        B.update(hunger=100.0, health=0.0, pack={})
        C["pack"] = {"food": 6}
        A["pack"] = {"food": 1}
        s["tick"] = (s["tick"] // rules["day"] + 1) * rules["day"] - 1
        engine.step(s, rules)
        self.assertNotIn(b, s["bots"])
        self.assertEqual(engine.sore(A, c), f"{C['name']} had food while {B['name']} starved")
        self.assertEqual(A["feel"][0], "grieving")
        self.assertEqual(engine.sore(C, a), "")                    # the one who had the food bears no grudge for it
        self.assertNotIn(f"give:{c}", ids(s, rules, a))
        # it fades with the days
        for _ in range(rules["sore_days"] + 1):
            s["tick"] = (s["tick"] // rules["day"] + 1) * rules["day"] - 1
            engine.step(s, rules)
        self.assertEqual(engine.sore(A, c), "")

    def test_food_is_not_given_to_someone_one_cannot_stand(self):
        s, rules, a, b, c = self.pair()
        A, B = s["bots"][a], s["bots"][b]
        A["pack"], B["hunger"] = {"food": 5}, 80.0
        self.assertIn(f"give:{b}", ids(s, rules, a))
        A["bonds"][b]["l"] = -0.6
        self.assertNotIn(f"give:{b}", ids(s, rules, a))

    def test_whose_building_it_would_be_helping(self):
        s, rules, a, b, c = self.pair()
        A = s["bots"][a]
        cx, cy = s["center"]
        s["buildings"]["h900"] = {"id": "h900", "kind": "shelter", "pos": [cx + 3, cy], "done": False, "progress": 0.0, "by": b, "since": 0, "touched": s["tick"], "name": "", "need": {"wood": 12}}
        A["pack"] = {"wood": 4}
        self.assertEqual(next(o["text"] for o in engine.options(s, rules, a) if o["id"] == "help:h900"), "bring wood to the shelter that is being built")
        engine._grudge(s, A, s["bots"][b], "x")
        A["sex"] = "she"
        self.assertIn(f", which {s['bots'][b]['name']} laid out, someone she is sore at", next(o["text"] for o in engine.options(s, rules, a) if o["id"] == "help:h900"))


class WhoTheyAre(unittest.TestCase):
    def test_everyone_has_a_manner_of_speaking_and_a_dream(self):
        s, rules = world(5)
        speech = [b["speech"] for b in s["bots"].values()]
        dreams = [b["dream"] for b in s["bots"].values()]
        self.assertEqual((len(set(speech)), len(set(dreams))), (len(speech), len(dreams)))          # each its own, among ten
        self.assertTrue(set(speech) <= set(botlib.SPEECH) and set(dreams) <= set(botlib.DREAMS))
        old = {"id": "b3", "name": "Olanu", "traits": {t: 0.5 for t in botlib.TRAITS}}           # someone from a world made before
        self.assertEqual((botlib.speech(old), botlib.dream(old)), (botlib.speech(dict(old)), botlib.dream(dict(old))))
        self.assertIn(botlib.speech(old), [botlib.fill(t, old) for t in botlib.SPEECH])
        b = next(iter(s["bots"].values()))
        b["traits"].update(curious=0.95, hardworking=0.9, generous=0.15, sociable=0.5, careful=0.5, stubborn=0.5)
        self.assertEqual(botlib.nature(b), "restless and curious, tireless, self-reliant")
        self.assertNotIn("hill", " ".join(w for pair in botlib.WORDS.values() for w in pair))         # nothing a model could take for a place in the world

    def test_a_world_from_before_gets_its_weather_from_now_on(self):
        with tempfile.TemporaryDirectory() as d:
            rules = still(RULES)
            rec, state = record.Record.create(os.path.join(d, "old.db"), 4, rules)
            try:
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '9')")
                self.assertTrue(rec.engine_changed())
                now = rec.rules()["weather"]
                self.assertEqual((now["kind"], now["from"]), ("usual", rec.last_tick()))
                self.assertTrue(engine.weather(state, rec.rules(), rec.last_tick() - 1).get("none"))
                self.assertFalse(rec.engine_changed())             # only once
            finally:
                rec.close()
        with tempfile.TemporaryDirectory() as d:                   # a world made without weather by this version keeps its still sky
            rec, state = record.Record.create(os.path.join(d, "calm.db"), 4, still(RULES))
            try:
                self.assertFalse(rec.engine_changed())
                self.assertNotIn("weather", rec.rules())
            finally:
                rec.close()


if __name__ == "__main__":
    unittest.main()
