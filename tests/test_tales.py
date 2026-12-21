"""Something happens every day (engine 31), in a world made from 8.0 on: the storyteller's morning draw (seeded, the
likelier the quieter the last days were), each of the incidents from beginning to end (what anyone can do about it,
what the town decides, what is said), how they are told, and that the past plays again as it was. A town from before
round 8 gets none of it. (What the page draws of it is looked at in a browser: checks/talescheck.py.)"""
import copy, json, os, tempfile, unittest
from town import bots as botlib
from town import engine, host, minds, record, runner, server, society, story, tales
from tests.test_founding import land_rules, before, turn, founded
from tests.test_making import stands
from tests.test_thoughts import WithThoughts


def at(s, rules, day, hour, minute=0):
    s["tick"] = day * rules["day"] + hour * 60 + minute


def town(seed=43, shape="valley", food=80):
    """A founded world with a store that holds food and wood, everyone fed and rested."""
    s, rules, _ = founded(seed, shape)
    free = next([dx, dy] for dx, dy in ((2, 2), (-2, 2), (2, -2), (-2, -2), (3, 0), (0, 3), (-3, 0), (0, -3))
                if s["rows"][s["center"][1] + dy][s["center"][0] + dx] not in ("~", ":") and not engine.building_at(s, s["center"][0] + dx, s["center"][1] + dy))
    stands(s, "store", free, "h90")["goods"].update(food=food, wood=40, stone=30)
    for b in s["bots"].values():
        b.update(task=None, hunger=10.0, energy=90.0)
    return s, rules


def run(s, rules, mind, ticks, stop=None):
    """The world run on with these minds: every event, until `stop(events)` or so many ticks."""
    got, end = [], s["tick"] + ticks
    while s["tick"] < end:
        got += turn(s, rules, mind.pending(s, rules))
        if stop and stop(got):
            break
    return got


def told(got, kind, what=None) -> list:
    return [e for e in got if e["k"] == "tale" and e["kind"] == kind and (what is None or e["what"] == what)]


class Given(unittest.TestCase):
    def test_a_world_from_before_round_8_has_no_storyteller(self):
        rules = before(land_rules(11))
        s = engine.new_world(11, rules, "T")
        self.assertIsNone(tales.part(s, rules))
        self.assertIsNone(tales.begin(s, rules, "mice", []) if tales.part(s, rules) else None)
        got = run(s, rules, minds.Scripted(11), 4 * rules["day"])
        self.assertFalse([e for e in got if e["k"] == "tale"])
        self.assertNotIn("tales", s)

    def test_what_8_2_adds_is_given_to_a_world_of_8_0_and_not_to_one_from_before(self):
        usual = land_rules(11)
        for land, gets in ((True, True), (False, False)):
            with tempfile.TemporaryDirectory() as d:
                old = copy.deepcopy(usual)
                old["start"]["land"] = land
                old.pop("storyteller")
                old["nodes"].pop("hive")
                rec, s = record.Record.create(os.path.join(d, "w.db"), 11, old, "T")
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '30')")
                self.assertTrue(rec.engine_changed(usual))
                got = rec.rules()
                self.assertEqual("storyteller" in got, gets, land)
                self.assertEqual("hive" in got["nodes"], gets)
                if gets:
                    self.assertEqual(got["since"]["storyteller"], rec.last_tick())       # (from the moment it was opened: its past plays as it was)
                rec.close()

    def test_a_hive_is_never_placed_by_the_land_maker(self):
        rules = land_rules(41, "lakeside")
        for seed in (41, 42):
            s = engine.new_world(seed, rules, "T")
            self.assertFalse([n for n in s["nodes"].values() if n["kind"] == "hive"])
        old = host.rules_for({"map": {"shape": "valley", "size": 64}, "seed": 41, "bots": 10, "classic": True})
        without = copy.deepcopy(old)
        without["nodes"].pop("hive")
        self.assertEqual(engine.new_world(41, old, "T")["nodes"], engine.new_world(41, without, "T")["nodes"])     # (a land made as before is made the same)


class Draw(unittest.TestCase):
    def test_the_morning_draw_is_seeded_and_likelier_after_quiet_days(self):
        s, rules = town()
        rule = rules["storyteller"]
        tales._st(s)["stir"] = [[2, 0], [3, 0]]
        at(s, rules, 4, 6)
        self.assertEqual(tales.quiet(s, rules), 1.0)
        tales._st(s)["stir"] = [[2, 30], [3, 30]]
        self.assertEqual(tales.quiet(s, rules), 0.0)
        a, b = copy.deepcopy(s), copy.deepcopy(s)
        for x in (a, b):
            x["tales"]["stir"] = []
            at(x, rules, 6, 5, 59)
            turn(x, rules)
        self.assertEqual(a.get("tales"), b.get("tales"))
        busy_days = quiet_days = 0
        for day in range(4, 60):            # over many mornings: after quiet days something begins more often than after busy ones
            for stir, counter in ((0, "quiet"), (40, "busy")):
                x = copy.deepcopy(s)
                x["tales"] = {"n": 0, "stir": [[day - 2, stir], [day - 1, stir]], "last": {}, "had": {}, "now": [], "asks": [], "treasures": []}
                at(x, rules, day, 6)
                tales._draw(x, rules, [])
                if x["tales"]["now"]:
                    if counter == "quiet":
                        quiet_days += 1
                    else:
                        busy_days += 1
        self.assertGreater(quiet_days, busy_days)
        self.assertGreater(quiet_days, 30)
        self.assertLessEqual(rule["most"], 2)

    def test_something_happens_on_most_days(self):
        rules = land_rules(41, "lakeside")
        with tempfile.TemporaryDirectory() as d:
            rec, s = record.Record.create(os.path.join(d, "w.db"), 41, rules, "T")
            town_ = runner.Town(rec, s, minds.Scripted(41))
            days = {}
            for _ in range(14 * rules["day"]):
                for e in town_.turn():
                    if e["k"] == "tale":
                        days.setdefault(e["t"] // rules["day"], []).append(e["kind"])
            self.assertGreaterEqual(len([d_ for d_ in days if d_ >= 2]), 6, days)
            self.assertGreaterEqual(len({k for ks in days.values() for k in ks}), 4, days)
            engine._memo.clear()
            self.assertEqual(engine.digest(rec.latest()), engine.digest(s))           # (the past plays again as it was)
            f = server.frame(s, rules)
            self.assertIsInstance(f.get("tales", {}), dict)
            cards = story.cards(rec, 0, s["tick"])
            self.assertTrue([c for c in cards if c["kind"] == "incident"])
            self.assertIn("tale", [k for _, k in story.pins(rec, 0, s["tick"])])
            rec.close()


class Incidents(unittest.TestCase):
    def setUp(self):
        self.s, self.rules = town()
        self.mind = minds.Scripted(43)

    def begin(self, kind, day=4, hour=6):
        at(self.s, self.rules, day, hour)
        ev = []
        inc = tales.begin(self.s, self.rules, kind, ev)
        self.assertIsNotNone(inc, kind)
        return inc, ev

    def test_a_wandering_bard_sings_the_towns_past_by_the_fire(self):
        inc, _ = self.begin("bard")
        got = run(self.s, self.rules, self.mind, 2 * self.rules["day"], stop=lambda g: told(g, "bard", "sang"))
        came, sang = told(got, "bard", "came"), told(got, "bard", "sang")
        self.assertTrue(came and sang)
        self.assertEqual(sang[0]["t"] % self.rules["day"], self.rules["storyteller"]["kinds"]["bard"]["sing"])
        self.assertTrue([e for e in got if e["k"] == "choose" and e["intent"] == f"listen:{inc['id']}"])
        self.assertTrue(sang[0]["there"])
        self.assertEqual(self.s["bots"][sang[0]["there"][0]]["feel"][0], "moved")
        g = self.s["guests"][came[0]["bot"]]
        self.assertEqual(engine.guest_is(g)[:20], "a wandering bard, wh")
        got = run(self.s, self.rules, self.mind, 2 * self.rules["day"], stop=lambda g: not tales.under_way(self.s, "bard"))
        self.assertNotIn(came[0]["bot"], self.s.get("guests") or {})                    # (gone on in the morning)
        self.assertEqual(self.s["away"][came[0]["bot"]]["guest"], "bard")

    def test_a_peddler_sells_the_town_what_its_keeper_chooses(self):
        for ware, check in (("seedlings", lambda s: sum(1 for n in s["nodes"].values() if n["kind"] == "berries")),
                            ("bees", lambda s: sum(1 for n in s["nodes"].values() if n["kind"] == "hive")),
                            ("cat", lambda s: bool((s.get("tales") or {}).get("cat")))):
            s = copy.deepcopy(self.s)
            at(s, self.rules, 4, 6)
            inc = tales.begin(s, self.rules, "peddler", [])
            was = check(s)
            got = run(s, self.rules, minds.Scripted(5), self.rules["day"] // 2, stop=lambda g: (s.get("tales") or {}).get("asks"))
            ask = s["tales"]["asks"][0]
            self.assertEqual(ask["q"], "buy")
            self.assertNotIn("none", ask["of"])                                         # (which of them: the peddler sells something)
            self.assertIn(ware, ask["of"])
            q, words = tales.question(s, self.rules, ask)
            self.assertIn("peddler", q)
            self.assertTrue(all(words[k] for k in words))
            goods = dict(s["buildings"]["h90"]["goods"])
            ev = engine.command(s, self.rules, {"tale": inc["id"], "pick": ware})
            self.assertEqual((ev[0]["what"], ev[0]["ware"]), ("bought", ware))
            self.assertNotEqual(check(s), was, ware)
            (res, n), = ev[0]["paid"].items()
            self.assertEqual(s["buildings"]["h90"]["goods"][res], goods[res] - n)
            self.assertEqual(engine.command(s, self.rules, {"tale": inc["id"], "pick": ware}), [])     # (asked once, answered once)
        s = copy.deepcopy(self.s)
        s["tales"] = {"n": 0, "stir": [], "last": {}, "had": {}, "now": [], "asks": [], "treasures": [], "cat": {"t": 0, "store": "h90"}}
        self.assertEqual(tales._fits(s, self.rules, "mice", self.rules["storyteller"]["kinds"]["mice"]), 0.0)     # (a town with a cat has no mice)

    def test_a_family_of_travellers_stays_together(self):
        for b in ("shelter",):
            stands(self.s, b, (-4, 4), "h91")
            stands(self.s, b, (4, -4), "h92")
        inc, _ = self.begin("travellers", hour=11)
        got = run(self.s, self.rules, self.mind, 3 * 60, stop=lambda g: told(g, "travellers", "came"))
        came = told(got, "travellers", "came")[0]
        head = self.s["guests"][came["bot"]]
        self.assertTrue(came["family"] and head["family"] == came["family"])
        self.assertIn("family", head["past"])
        mate = self.s["guests"][came["family"][0]]
        self.assertEqual((mate["pair"], head["pair"]), (head["id"], mate["id"]))
        self.assertNotEqual(mate.get("sex"), head.get("sex"))
        ev = []
        engine._settle(self.s, self.rules, head["id"], ["b1", "b2", "b3"], ["b4"], ev)
        self.assertEqual(ev[0]["k"], "joined")
        self.assertEqual(ev[0]["family"], came["family"])
        for k in [head["id"]] + came["family"]:
            self.assertIn(k, self.s["bots"])
            self.assertNotIn(k, self.s.get("guests") or {})
        self.assertEqual(self.s["bots"][came["family"][0]]["pair"], head["id"])
        if len(came["family"]) > 1:
            kid = self.s["bots"][came["family"][1]]
            self.assertEqual(botlib.stage(kid, self.s["tick"], self.rules), "child")
            self.assertEqual(kid["parents"], [head["id"], came["family"][0]])

    def test_turned_away_the_family_walks_on_with_whoever_asked(self):
        stands(self.s, "shelter", (-4, 4), "h91")
        stands(self.s, "shelter", (4, -4), "h92")
        self.begin("travellers", hour=11)
        got = run(self.s, self.rules, self.mind, 3 * 60, stop=lambda g: told(g, "travellers", "came"))
        came = told(got, "travellers", "came")[0]
        engine._settle(self.s, self.rules, came["bot"], ["b1"], ["b2", "b3"], [])
        self.assertTrue(all(self.s["guests"][k].get("leaving") for k in [came["bot"]] + came["family"]))

    def test_a_lost_child_is_searched_for_and_found(self):
        kid = self.s["bots"]["b10"]
        kid.update(born=self.s["tick"] - 20 * self.rules["day"], parents=["b1", "b2"], home="h90", hunger=5.0, energy=95.0)
        self.assertEqual(botlib.stage(kid, self.s["tick"], self.rules), "child")
        inc, _ = self.begin("lost", hour=14)
        self.assertEqual(inc["bot"], "b10")
        got = run(self.s, self.rules, self.mind, 5 * 60, stop=lambda g: told(g, "lost", "missing"))
        self.assertTrue(told(got, "lost", "strayed") and told(got, "lost", "missing"))
        self.assertEqual(self.s["bots"]["b10"]["task"]["kind"], "lost")
        self.s["bots"]["b1"].update(task=None, pause=0)
        opts = [o for o in engine.options(self.s, self.rules, "b1") if o["id"] == f"search:{inc['id']}"]
        self.assertTrue(opts and "own child" in opts[0]["text"])
        self.assertGreater(minds.weigh(self.s, self.rules, self.s["bots"]["b1"], opts[0]), 200)          # (a parent goes first)
        got = run(self.s, self.rules, self.mind, 14 * 60, stop=lambda g: told(g, "lost", "found") or told(g, "lost", "home"))
        found = told(got, "lost", "found")
        self.assertTrue(found, [e["what"] for e in got if e["k"] == "tale"])
        self.assertEqual(self.s["bots"]["b10"]["feel"][0], "safe")
        self.assertTrue(self.s["bots"]["b10"]["task"] and self.s["bots"]["b10"]["task"].get("home"))
        self.assertIn(self.s["bots"][found[0]["bot"]]["feel"][0], ("found", "honoured"))

    def test_a_bear_at_the_berry_bushes_is_driven_off_by_three_together(self):
        cx, cy = self.s["center"]
        bushes = tales._bushes(self.s, self.rules, *self.rules["storyteller"]["kinds"]["bear"]["near"])
        if len(bushes) < 3:                 # (a land where they grow further out: three are planted for the test)
            for i, (dx, dy) in enumerate(((8, 1), (9, 2), (8, 3))):
                self.s["nodes"][f"{cx + dx},{cy + dy}"] = {"kind": "berries", "stock": 6, "back": 0}
        inc, _ = self.begin("bear", hour=7)
        got = run(self.s, self.rules, self.mind, 14 * 60, stop=lambda g: told(g, "bear", "driven") or told(g, "bear", "left"))
        self.assertTrue(told(got, "bear", "came"))
        driven = told(got, "bear", "driven")
        if driven:
            self.assertGreaterEqual(len(driven[0]["by"]), self.rules["storyteller"]["kinds"]["bear"]["need"])
            self.assertEqual(self.s["bots"][driven[0]["by"][1]]["feel"][0], "bold")
        else:
            self.assertTrue(told(got, "bear", "left"))
        run(self.s, self.rules, self.mind, 8 * 60, stop=lambda g: not tales.bear(self.s))
        self.assertIsNone(tales.bear(self.s))

    def test_a_time_of_plenty_fills_the_bushes_and_brings_a_feast(self):
        for n in self.s["nodes"].values():
            if n["kind"] == "berries":
                n["stock"] = 0
        inc, ev = self.begin("bumper")
        self.assertEqual(ev[0]["what"], "began")
        self.assertTrue(all(self.s["nodes"][k]["stock"] > 0 for _, _, k in tales._bushes(self.s, self.rules, 0, self.rules["storyteller"]["kinds"]["bumper"]["near"], stocked=False)))
        self.assertEqual(tales.more(self.s, self.rules, "berries"), 1)
        self.assertEqual(tales.more(self.s, self.rules, "tree"), 0)
        self.assertEqual(engine.feast_today(self.s, self.rules), "the feast of plenty")

    def test_a_blight_spreads_unless_the_sick_bushes_are_burnt(self):
        for k in [k for k, n in self.s["nodes"].items() if n["kind"] == "berries"]:
            del self.s["nodes"][k]                       # (the town's own berry bushes, near it and on land it can walk to: the blight comes to these)
        dist, _ = engine.reach(self.s, self.rules, self.s["center"])
        w = self.s["size"][0]
        land = [[x, y] for y in range(self.s["size"][1]) for x in range(w) if 4 <= dist[y * w + x] <= 9 and self.s["rows"][y][x] in (".", ",") and f"{x},{y}" not in self.s["nodes"]
                and not engine.building_at(self.s, x, y)][:8]
        for x, y in land:
            self.s["nodes"][f"{x},{y}"] = {"kind": "berries", "stock": 6, "back": 0}
        inc, _ = self.begin("blight", hour=6)
        got = run(self.s, self.rules, minds.Scripted(3), 90, stop=lambda g: told(g, "blight", "began"))
        sick = tales.blighted(self.s)
        self.assertTrue(sick and all(self.s["nodes"][k]["stock"] == 0 for k in sick))
        self.s["bots"]["b2"].update(task=None, pause=0)
        opts = [o for o in engine.options(self.s, self.rules, "b2") if o["id"].startswith("burn:")]
        self.assertTrue(opts)
        got = run(self.s, self.rules, self.mind, 2 * self.rules["day"], stop=lambda g: not tales.under_way(self.s, "blight"))
        self.assertTrue(told(got, "blight", "stopped") or told(got, "blight", "over"))
        self.assertFalse(tales.blighted(self.s))

    def test_mice_in_the_store_eat_until_someone_rids_it_of_them(self):
        inc, _ = self.begin("mice", hour=6)
        got = run(self.s, self.rules, minds.Scripted(3), 2 * 60, stop=lambda g: told(g, "mice", "began"))
        self.assertTrue(self.s["buildings"]["h90"]["mice"])
        food = self.s["buildings"]["h90"]["goods"]["food"]
        got = run(self.s, self.rules, self.mind, 4 * self.rules["day"], stop=lambda g: told(g, "mice", "rid") or told(g, "mice", "over"))
        self.assertNotIn("mice", self.s["buildings"]["h90"])
        end = (told(got, "mice", "rid") or told(got, "mice", "over"))[0]
        self.assertGreaterEqual(end["ate"], 0)

    def test_a_falling_star_is_found_and_laid_where_its_finder_chooses(self):
        for day in range(4, 40):           # (a night with a clear sky)
            at(self.s, self.rules, day, 6)
            inc = tales.begin(self.s, self.rules, "star", [])
            if inc:
                break
        self.assertIsNotNone(inc)
        got = run(self.s, self.rules, self.mind, 30 * 60, stop=lambda g: told(g, "star", "fell"))
        fell = told(got, "star", "fell")[0]
        self.assertEqual(engine.weather(self.s, self.rules, fell["t"])["sky"], "clear")
        seek = [o for o in engine.options(self.s, self.rules, "b3") if o["id"].startswith("seek:")]
        at_night = engine.clock(self.s, self.rules)["night"]
        self.assertEqual(bool(seek), not at_night)
        got = run(self.s, self.rules, self.mind, 3 * self.rules["day"], stop=lambda g: told(g, "star", "laid") or told(g, "star", "over"))
        laid = told(got, "star", "laid")
        if laid:
            q = self.s["tales"]["treasures"][-1]
            self.assertEqual((q["kind"], q["where"]), ("star", laid[0]["where"]))
            self.assertIn(laid[0]["where"].partition(":")[0], ("fire", "home", "grave"))
            self.assertTrue([m for m in engine.moments(self.s, self.rules) if "star" in m["why"]])

    def test_an_old_map_leads_an_expedition_to_what_nobody_knew_of(self):
        inc, _ = self.begin("map", hour=9)
        got = run(self.s, self.rules, self.mind, 3 * 60, stop=lambda g: told(g, "map", "map"))
        found = told(got, "map", "map")[0]
        self.assertIn(found["shows"], ("place", "hoard"))
        got = run(self.s, self.rules, self.mind, 4 * self.rules["day"], stop=lambda g: not tales.under_way(self.s, "map"))
        done = told(got, "map", "reached") or told(got, "map", "hoard") or told(got, "map", "over")
        self.assertTrue(done or (inc.get("mark") and self.s["marks"][inc["mark"]].get("found")))
        if told(got, "map", "reached"):
            self.assertTrue(self.s["marks"][inc["mark"]]["found"])
            self.assertTrue([e for e in got if e["k"] == "discovered" and e.get("how") == "map"])

    def test_a_footrace_on_a_feast_day_has_a_winner_who_is_remembered(self):
        self.s["feast_due"] = "the feast of the first summer"
        inc, _ = self.begin("race", hour=7)
        got = run(self.s, self.rules, self.mind, 7 * 60, stop=lambda g: told(g, "race", "won") or told(g, "race", "off"))
        self.assertTrue(told(got, "race", "called"))
        won = told(got, "race", "won")
        self.assertTrue(won, [e["what"] for e in got if e["k"] == "tale"])
        self.assertGreaterEqual(len(won[0]["of"]), self.rules["storyteller"]["kinds"]["race"]["least"])
        self.assertTrue(self.s["titles"].get("tale:race") == won[0]["bot"] or self.s["bots"][won[0]["bot"]].get("title"))
        self.assertEqual(won[0]["t"] >= told(got, "race", "started")[0]["t"], True)

    def test_food_gone_from_the_store_is_suspicion_until_the_fox_is_seen(self):
        inc, _ = self.begin("theft", hour=6)
        got = run(self.s, self.rules, self.mind, 2 * self.rules["day"], stop=lambda g: told(g, "theft", "missing"))
        miss = told(got, "theft", "missing")[0]
        self.assertGreater(miss["food"], 0)
        self.assertTrue(told(got, "theft", "night"))
        if miss["suspect"]:
            for k in miss["by"]:
                self.assertIn(miss["suspect"], self.s["bots"][k].get("sore") or {})
        got = run(self.s, self.rules, self.mind, 3 * self.rules["day"], stop=lambda g: told(g, "theft", "caught"))
        caught = told(got, "theft", "caught")[0]
        self.assertIn(caught["thief"], tales.THIEVES)
        if miss["suspect"]:
            for k in miss["by"]:
                self.assertNotIn(miss["suspect"], self.s["bots"][k].get("sore") or {})
                self.assertEqual(self.s["bots"][k]["feel"][0], "ashamed")

    def test_a_storm_fells_trees_that_are_quick_to_cut_up(self):
        cx, cy = self.s["center"]
        for i in range(6):
            self.s["nodes"][f"{cx + 8 + i % 3},{cy - 8 + i // 3}"] = {"kind": "tree", "stock": 12, "back": 0}
        at(self.s, self.rules, 4, 10)
        ev = []
        self.assertIsNotNone(tales.begin(self.s, self.rules, "windfall", ev))
        self.assertEqual(ev[0]["what"], "felled")
        logs = [k for k, n in self.s["nodes"].items() if n.get("fallen")]
        self.assertGreaterEqual(len(logs), self.rules["storyteller"]["kinds"]["windfall"]["least"])
        f = server.frame(self.s, self.rules, nodes=True)
        self.assertTrue([n for n in f["nodes"] if len(n) > 4 and n[4] == "fallen"])
        bot = self.s["bots"]["b3"]
        bot.update(pack={}, task=None)
        wood = next(o for o in engine.options(self.s, self.rules, "b3") if o["id"] == "gather:wood")
        if "storm felled" in wood["text"]:
            key = f"{wood['spot'][0]},{wood['spot'][1]}"
            self.assertIn(key, logs)
            engine.command(self.s, self.rules, {"bot": "b3", "intent": "gather:wood"})
            self.assertLessEqual(bot["task"]["left"], engine._takes(self.s, self.rules, bot, "wood", self.rules["nodes"]["tree"]["time"]) // 2 + 1)
            self.s["nodes"][key]["stock"] = 1
            bot["pos"], bot["task"]["path"], bot["task"]["left"] = list(wood["spot"]), [], 1
            turn(self.s, self.rules)
            self.assertNotIn("fallen", self.s["nodes"][key])          # (cut up: a stump, and in time a tree again)


class Away(unittest.TestCase):
    def test_the_headlines_of_a_time_away_come_weightiest_first(self):
        rules = land_rules(41, "lakeside")
        with tempfile.TemporaryDirectory() as d:
            rec, s = record.Record.create(os.path.join(d, "w.db"), 41, rules, "Awaytown")
            town_ = runner.Town(rec, s, minds.Scripted(41))
            for _ in range(9 * rules["day"]):
                town_.turn()
            got = story.away(rec, s, rules, 2 * rules["day"], s["tick"])
            heads = got["heads"]
            self.assertTrue(heads and len(heads) <= 10)
            self.assertEqual([h["weight"] for h in heads], sorted((h["weight"] for h in heads), reverse=True))
            kinds = [h["kind"] for h in heads]
            self.assertTrue(all(kinds.count(k) <= 3 for k in kinds))                           # (three of a kind at the most)
            self.assertTrue(all(h["text"] and h["where"] and h["ic"] for h in heads))
            self.assertTrue(any(k.startswith("tale:") for k in kinds) or got["more"])
            self.assertGreaterEqual(got["more"], 0)
            quiet = story.away(rec, s, rules, rec.first_tick(), rec.first_tick() + 5)           # the founders' first minutes: nothing that is a headline
            self.assertEqual((quiet["heads"], quiet["more"]), ([], 0))
            rec.close()

    def test_every_moment_of_an_incident_can_be_told_without_the_names_of_another(self):
        n = lambda b: {"b1": "Mira", "b2": "Tobo"}.get(b, "someone")
        moments = [(k, w) for k, ws in story.TALE_CARDS.items() for w in ws] + [("blight", "spread"), ("lost", "strayed"), ("bear", "swiped"), ("peddler", "offers")]
        for k, w in moments:
            text = tales.fact({"kind": k, "what": w}, n)                                      # (the least an event can carry)
            self.assertIsInstance(text, str, (k, w))
        self.assertIn("Mira", tales.fact({"kind": "race", "what": "won", "bot": "b1", "feast": "the harvest feast", "of": ["b1", "b2"]}, n))


class Told(WithThoughts):
    def test_the_tiiny_chooses_the_ware_and_the_bard_sings_in_words(self):
        rules = land_rules(43)
        rec, s = record.Record.create(os.path.join(self.dir.name, "x.db"), 43, rules, "T")
        self.addCleanup(rec.close)
        s2, _ = town()
        s.update(copy.deepcopy(s2))
        self.thoughts = society.Thoughts(self.sched, rec, seed=43, sync=True)
        self.addCleanup(self.thoughts.stop)
        mind = minds.OnTiiny(self.sched, seed=43, thoughts=self.thoughts)
        town_ = runner.Town(rec, s, mind)
        at(s, rules, 4, 8)
        tales.begin(s, rules, "peddler", [])
        got = []
        while s["tick"] < 4 * rules["day"] + 14 * 60 and not [e for e in got if e["k"] == "tale" and e["what"] == "bought"]:
            self.clock.t += 2
            got += town_.turn()
        bought = [e for e in got if e["k"] == "tale" and e["what"] == "bought"]
        self.assertTrue(bought)
        asked = [q for q in self.fake.asked("/v1/systemone") if "has come to the store with wares from far away" in json.dumps(q)]
        self.assertTrue(asked)
        body = json.loads(json.dumps(asked[0]))
        body = body.get("body") or body
        orders = [list(body["questions"][q]["criteria"]) for q in sorted(body["questions"])]
        self.assertEqual(sorted(o[0] for o in orders), sorted(orders[0]))                # (each named first once)
        at(s, rules, 5, 6)
        tales.begin(s, rules, "bard", [])
        while s["tick"] < 5 * rules["day"] + 20 * 60 + 30:
            self.clock.t += 2
            got += town_.turn()
        song = [e for e in got if e["k"] == "say" and e.get("topic") == "song"]
        self.assertTrue(song)
        self.assertEqual(len(song[0]["text"].split("\n")), 4)
        self.assertNotIn("Here is", song[0]["text"])
        cards = story.cards(rec, 4 * rules["day"], s["tick"])
        sang = [c for c in cards if c["kind"] == "incident" and c["tale"] == "bard" and c["what"] == "sang"]
        self.assertTrue(sang and sang[0].get("words"))

    def test_a_ware_the_tiiny_never_chooses_is_chosen_by_nature(self):
        s, rules = town()
        at(s, rules, 4, 8)
        tales.begin(s, rules, "peddler", [])
        for _ in range(6 * 60):
            if s["tales"]["asks"]:
                break
            turn(s, rules)
        ask = copy.deepcopy(s["tales"]["asks"][0])
        self.assertGreater(len(ask["of"]), 1)
        cmds = [c for c in self.always_refused(minds.OnTiiny(self.sched, seed=43), s, rules, "has come to the store with wares from far away") if "tale" in c]
        self.assertEqual(cmds, [{"tale": ask["id"], "pick": tales.by_nature(s, rules, ask)}])
        engine.command(s, rules, cmds[0])
        self.assertFalse(s["tales"]["asks"])                                             # (it is settled, and nobody is asked again)


if __name__ == "__main__":
    unittest.main()
