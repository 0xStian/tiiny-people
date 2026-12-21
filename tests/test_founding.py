"""A world made from 8.0 on (engine 29): a land of its own (rivers with fords, a climate, a shape of its own), founders
who come into it at its edge and choose where to settle, a town that grows its own way (a builder chooses among places
described in words), a wall that follows the town round, and a look of its own on the page. A world from before keeps
everything as it was. (What the page draws of it is looked at in a browser: checks/foundingcheck.py.)"""
import collections, copy, json, os, tempfile, unittest
from town import engine, host, mapgen, minds, record, runner, server, society, story
from tests.test_thoughts import WithThoughts


def land_rules(seed=11, shape="valley", climate=None, bots=10, size=64):
    m = {"shape": shape, "size": size}
    if climate:
        m["climate"] = climate
    return host.rules_for({"map": m, "seed": seed, "bots": bots})


def before(rules):
    """The same rules for a world from before: without the land of 8.0."""
    r = copy.deepcopy(rules)
    r["start"]["land"] = False
    return r


def turn(s, rules, cmds=()):
    """One minute of the world, with what was decided for it."""
    ev = []
    for c in cmds:
        ev += engine.command(s, rules, c)
    return ev + engine.step(s, rules)


def founded(seed=11, shape="valley", site=0, climate=None):
    """A new world whose founders have settled at place `site` and walked there."""
    rules = land_rules(seed, shape, climate)
    s = engine.new_world(seed, rules, "T")
    ev = turn(s, rules, [{"settle": site, "votes": {}}])
    for _ in range(240):
        turn(s, rules)
    return s, rules, ev


def near(s, x, y, r):
    return [b for b in s["bots"].values() if abs(b["pos"][0] - x) + abs(b["pos"][1] - y) <= r]


class Land(unittest.TestCase):
    def test_a_land_of_its_own(self):
        for seed, shape in ((11, "valley"), (12, "lakeside"), (13, "island")):
            rules = land_rules(seed, shape)
            a, b = engine.new_world(seed, rules, "T"), engine.new_world(seed, rules, "T")
            self.assertEqual(engine.digest(a), engine.digest(b))                         # the same seed, the same land
            self.assertIn(a["land"]["climate"], rules["land"]["climates"])
            self.assertTrue(a["land"]["rivers"], shape)                                  # at least one river runs through it
            self.assertEqual(len(a["land"]["height"]), a["size"][1])
            water = rules["terrain"]["water"]["char"]
            self.assertTrue(all(a["rows"][y][x] in (water, ":") for x, y in a["land"]["rivers"]))      # a river is water, with fords
            fords = [(x, y) for y, row in enumerate(a["rows"]) for x, c in enumerate(row) if c == ":"]
            self.assertTrue(all(engine.step_cost(a, rules, x, y) == rules["terrain"]["ford"]["cost"] for x, y in fords))      # a ford can be walked, slowly

    def test_its_climate_is_chosen_or_the_seed_says(self):
        rules = land_rules(1)
        for clim in rules["land"]["climates"]:
            self.assertEqual(engine.new_world(5, land_rules(5, climate=clim), "T")["land"]["climate"], clim)
        seen = {engine.new_world(s, land_rules(s), "T")["land"]["climate"] for s in range(1, 31)}
        self.assertGreaterEqual(len(seen), 4, seen)

    def test_no_two_lands_put_the_town_in_the_same_place(self):
        firsts = [tuple(engine.new_world(s, land_rules(s), "T")["arriving"]["sites"][0]["pos"]) for s in range(20, 30)]
        self.assertGreaterEqual(len(set(firsts)), 9, firsts)

    def test_clay_lies_by_the_water(self):
        by, all_ = 0, 0
        for seed in range(30, 36):
            s = engine.new_world(seed, land_rules(seed, climate="marsh"), "T")
            water = {(x, y) for y, row in enumerate(s["rows"]) for x, c in enumerate(row) if c == "~"} | {tuple(p) for p in s["land"]["rivers"]}
            for k, n in s["nodes"].items():
                if n["kind"] == "clay":
                    x, y = map(int, k.split(","))
                    all_ += 1
                    by += any((x + dx, y + dy) in water for dx in range(-3, 4) for dy in range(-3, 4))
        self.assertGreater(by / all_, 0.7, (by, all_))

    def test_a_world_from_before_is_made_as_it_always_was(self):
        rules = before(land_rules(11))
        s = engine.new_world(11, rules, "T")
        self.assertNotIn("land", s)
        self.assertNotIn("arriving", s)
        self.assertEqual(s["center"], [s["size"][0] // 2, s["size"][1] // 2])
        self.assertTrue(s["marks"])                                                       # its places are out on the land from the start, as ever
        self.assertIsNone(engine.look_of(s, rules))
        self.assertNotIn(":", "".join(s["rows"]))


class Founding(unittest.TestCase):
    def test_the_founders_come_into_the_land_at_its_edge(self):
        rules = land_rules(11)
        s = engine.new_world(11, rules, "T")
        arr = s["arriving"]
        self.assertEqual(len(arr["sites"]), 3)
        self.assertEqual(len({q["why"] for q in arr["sites"]}), 3)                         # three places, each told apart in words
        for a in arr["sites"]:
            for b in arr["sites"]:
                if a is not b:
                    self.assertGreaterEqual(abs(a["pos"][0] - b["pos"][0]) + abs(a["pos"][1] - b["pos"][1]), rules["land"]["apart"])
        self.assertIn(arr["from"], mapgen.SIDE_NAMES)
        self.assertEqual(s["center"], list(arr["at"]))
        self.assertEqual(len(near(s, arr["at"][0], arr["at"][1], 4)), len(s["bots"]))
        self.assertFalse(s.get("marks"))                                                 # the land's places are put out once they have settled
        self.assertFalse(engine._beasts(s, "sheep"))

    def test_nothing_happens_until_they_have_chosen(self):
        rules = land_rules(11)
        s = engine.new_world(11, rules, "T")
        where = {k: list(b["pos"]) for k, b in s["bots"].items()}
        for _ in range(60):
            turn(s, rules)
        self.assertEqual({k: b["pos"] for k, b in s["bots"].items()}, where)
        self.assertFalse(s["buildings"])
        self.assertIn("arriving", s)
        self.assertFalse(any(engine.free(b) for b in s["bots"].values()))              # (nobody is asked what to do meanwhile)

    def test_they_settle_where_they_chose_and_make_camp(self):
        rules = land_rules(11)
        s0 = engine.new_world(11, rules, "T")
        site = s0["arriving"]["sites"][1]
        s, rules, ev = founded(11, site=1)
        e = next(e for e in ev if e["k"] == "founded")
        self.assertEqual((e["site"], e["pos"], e["why"]), (1, site["pos"], site["why"]))
        self.assertEqual(s["center"], site["pos"])
        self.assertNotIn("arriving", s)
        self.assertEqual(s["founded"]["why"], site["why"])
        self.assertTrue(s["marks"])
        self.assertTrue(engine._beasts(s, "sheep"))
        self.assertEqual(sorted(s["seeded"]), sorted(set(s["seeded"])))                   # (each once)
        self.assertEqual(len(near(s, site["pos"][0], site["pos"][1], 4)), len(s["bots"]))      # all of them at the camp, after four hours

    def test_a_choice_that_is_no_place_is_not_taken(self):
        rules = land_rules(11)
        s = engine.new_world(11, rules, "T")
        for bad in (3, -1, "1", True, None):
            self.assertFalse([e for e in turn(s, rules, [{"settle": bad, "votes": {}}]) if e["k"] == "founded"], bad)
        self.assertIn("arriving", s)

    def test_a_world_opened_before_they_have_chosen_is_given_nothing_on_the_land_yet(self):
        rules = land_rules(11)
        with tempfile.TemporaryDirectory() as d:
            rec, s = record.Record.create(os.path.join(d, "w.db"), 11, rules, "T")
            self.assertEqual(host.new_land(rec, s), [])                                 # (what lies out on the land comes with the founding, once)
            self.assertFalse(s.get("marks"))
            turn(s, rules, [{"settle": 0, "votes": {}}])
            self.assertEqual(host.new_land(rec, s), [])
            self.assertTrue(s["marks"])
            rec.close()

    def test_without_the_tiiny_they_choose_by_their_nature(self):
        rules = land_rules(11)
        s = engine.new_world(11, rules, "T")
        cmds = minds.Scripted(11).pending(s, rules)
        self.assertEqual(len(cmds), 1)
        votes = cmds[0]["votes"]
        self.assertEqual(sorted(votes), sorted(s["bots"]))
        counts = collections.Counter(votes.values())
        self.assertEqual(cmds[0]["settle"], max(sorted(counts), key=lambda i: (counts[i], -i)))
        self.assertEqual(votes, engine.settle_votes(s, rules))                           # by their nature: the same each time

    def test_the_founding_is_kept_and_played_again(self):
        rules = land_rules(12, "lakeside")
        with tempfile.TemporaryDirectory() as d:
            rec, s = record.Record.create(os.path.join(d, "w.db"), 12, rules, "T")
            town = runner.Town(rec, s, minds.Scripted(12))
            seen = []
            for _ in range(400):
                seen += [e for e in town.turn() if e["k"] == "founded"]
            self.assertEqual(len(seen), 1)
            self.assertEqual(engine.digest(rec.latest()), engine.digest(s))
            card = next(c for c in story.cards(rec, 0, s["tick"]) if c["kind"] == "founded")
            self.assertEqual((card["why"], card["of"]), (seen[0]["why"], 10))
            self.assertIn("founded", [k for _, k in story.pins(rec, 0, s["tick"])])
            rec.close()


class OnTheTiiny(WithThoughts):
    def test_each_founder_is_asked_with_every_place_named_first_once_and_one_speaks(self):
        rules = land_rules(21)
        rec, s = record.Record.create(os.path.join(self.dir.name, "x.db"), 21, rules, "T")
        self.addCleanup(rec.close)
        self.thoughts = society.Thoughts(self.sched, rec, seed=21, sync=True)
        self.addCleanup(self.thoughts.stop)
        town = runner.Town(rec, s, minds.OnTiiny(self.sched, seed=21, thoughts=self.thoughts))
        got = []
        for _ in range(40):
            self.clock.t += 2
            got += town.turn()
        asked = [q for q in self.fake.asked("/v1/systemone") if "looking for a place to settle" in json.dumps(q)]
        e = next(e for e in got if e["k"] == "founded")
        self.assertEqual(e["of"], 10)                                                    # every founder had its say
        self.assertEqual(sorted(e["votes"]), sorted(s["bots"]))
        self.assertEqual(e["for"], sum(1 for v in e["votes"].values() if v == e["site"]))
        said = [x for x in got if x["k"] == "say" and x.get("topic") == "the founding"]
        self.assertEqual(len(said), 1)
        self.assertEqual(said[0]["to"], "all")
        card = next(c for c in story.cards(rec, 0, s["tick"]) if c["kind"] == "founded")         # (the story tells it with the founding)
        self.assertEqual((card["words"], card["bot"]), (said[0]["text"], said[0]["bot"]))
        self.assertEqual(len(asked), 10)                                                 # each asked once, with every place named first once
        body = json.loads(json.dumps(asked[0]))
        body = body.get("body") or body
        orders = [list(body["questions"][q]["criteria"]) for q in sorted(body["questions"])]
        self.assertEqual(orders, [["s1", "s2", "s3"], ["s2", "s3", "s1"], ["s3", "s1", "s2"]])

    def test_founders_the_tiiny_never_answers_choose_by_their_nature(self):
        rules = land_rules(21)
        s = engine.new_world(21, rules, "T")
        cmds = self.always_refused(minds.OnTiiny(self.sched, seed=21), s, rules, "looking for a place to settle")
        self.assertEqual(cmds, minds.Scripted(21).pending(s, rules))                     # (as in a town without a Tiiny)
        self.assertEqual([e["k"] for e in engine.command(s, rules, cmds[0])], ["founded"])

    def test_a_single_place_to_settle_is_no_question(self):
        rules = land_rules(21)
        s = engine.new_world(21, rules, "T")
        del s["arriving"]["sites"][1:]
        cmds = minds.OnTiiny(self.sched, seed=21).pending(s, rules)
        self.assertEqual(cmds, [{"settle": 0, "votes": {b: 0 for b in s["bots"]}}])
        self.assertFalse(self.fake.asked("/v1/systemone"))
        self.assertEqual([e["k"] for e in engine.command(s, rules, cmds[0])], ["founded"])


class Places(unittest.TestCase):
    def setUp(self):
        self.s, self.rules, _ = founded(11)
        self.bot = self.s["bots"]["b1"]
        self.bot["pack"] = {"wood": 6, "stone": 4, "food": 2}
        self.bot["task"] = None

    def test_a_building_comes_with_places_to_choose_from(self):
        opts = [o for o in engine.options(self.s, self.rules, "b1") if o["id"].startswith("build:") and "@" in o["id"]]
        self.assertTrue(opts)
        by = collections.defaultdict(list)
        for o in opts:
            by[o["id"].split("@")[0]].append(o)
        for kind, os_ in by.items():
            self.assertLessEqual(len(os_), self.rules["land"]["choices"])
            self.assertEqual(len({tuple(o["spot"]) for o in os_}), len(os_))
            self.assertEqual(len({o["short"] for o in os_}), len(os_), [o["short"] for o in os_])      # each place told apart in words
            for o in os_:
                x, y = o["spot"]
                self.assertEqual(o["id"], f"{kind}@{x},{y}")
                self.assertIsNone(engine.building_at(self.s, x, y))

    def test_the_command_carries_the_place(self):
        o = next(o for o in engine.options(self.s, self.rules, "b1") if o["id"].startswith("build:") and "@" in o["id"])
        events = turn(self.s, self.rules, [{"bot": "b1", "intent": o["id"]}])
        task = self.bot["task"]
        self.assertEqual((task["kind"], task["arg"]), ("found", o["id"].split(":")[1].split("@")[0]))
        self.assertEqual(task["site"], o["spot"])
        for _ in range(200):
            events += turn(self.s, self.rules)
        site = next(e for e in events if e["k"] == "site")
        self.assertEqual(site["pos"], o["spot"])

    def test_the_first_question_names_each_kind_once(self):
        opts = [o for o in engine.options(self.s, self.rules, "b1") if o["group"] == "build"]
        text = minds.kind_text("build", opts, self.bot)
        for brief in {o["brief"] for o in opts}:
            self.assertEqual(text.count(brief), 1, text)

    def test_stand_ins_weigh_a_place_by_their_nature(self):
        o = {"id": "build:house@3,4", "text": "build a house", "group": "home", "lean": {"curious": 0.4, "stubborn": 0.2}}
        keen, plain = copy.deepcopy(self.bot), copy.deepcopy(self.bot)
        keen["traits"].update(curious=1.0, stubborn=1.0)
        plain["traits"].update(curious=0.0, stubborn=0.0)
        w = lambda b: minds.weigh(self.s, self.rules, b, o)
        self.assertGreater(w(keen), w(plain))
        self.assertEqual(minds.weigh(self.s, self.rules, dict(keen, traits=dict(keen["traits"], curious=0.5, stubborn=0.5)), o),
                         minds.weigh(self.s, self.rules, dict(keen, traits=dict(keen["traits"], curious=0.5, stubborn=0.5)), dict(o, id="build:house")))

    def test_a_replay_with_nothing_remembered_finds_the_same_places(self):
        rules = land_rules(15, "lakeside")
        with tempfile.TemporaryDirectory() as d:
            rec, s = record.Record.create(os.path.join(d, "w.db"), 15, rules, "T")
            town = runner.Town(rec, s, minds.Scripted(15))
            seen, chosen = {}, 0
            for _ in range(3 * rules["day"]):
                for e in town.turn():
                    chosen += e["k"] == "site"
                if s["tick"] % 60 == 59:
                    seen[s["tick"]] = engine.digest(s)
            self.assertGreater(chosen, 8)
            for t in sorted(seen):
                engine._memo.clear()                      # (as another process would: nothing remembered from the live run)
                self.assertEqual(engine.digest(rec.state_at(t)), seen[t], t)
            rec.close()

    def test_a_world_from_before_offers_its_buildings_as_before(self):
        rules = before(self.rules)
        s = engine.new_world(11, rules, "T")
        b = s["bots"]["b1"]
        b["pack"] = {"wood": 6, "stone": 4}
        self.assertFalse([o for o in engine.options(s, rules, "b1") if "@" in o["id"]])


class Wall(unittest.TestCase):
    def grown(self, seed=12, shape="valley"):
        rules = land_rules(seed, shape)
        with tempfile.TemporaryDirectory() as d:
            rec, s = record.Record.create(os.path.join(d, "w.db"), seed, rules, "T")
            town = runner.Town(rec, s, minds.Scripted(seed))
            for _ in range(5 * rules["day"]):
                town.turn()
            rec.close()
        return s, rules

    def test_it_follows_the_town_round(self):
        for seed, shape in ((12, "valley"), (15, "lakeside")):
            s, rules = self.grown(seed, shape)
            plan = engine._plan_wall(s, rules)
            self.assertTrue(plan and plan.get("outline"), shape)
            kinds = collections.Counter(q["kind"] for q in plan["parts"])
            self.assertGreaterEqual(kinds["gate"], 2)
            self.assertLessEqual(kinds["tower"], 8)
            for q in plan["parts"]:
                self.assertEqual(len(q["along"]), len(q["tiles"]))
                self.assertTrue(all(a in ("x", "y") for a in q["along"]))
            closed = dict(s, wall=dict(plan, closed=True))
            for b in s["buildings"].values():
                if b["kind"] not in engine.OPEN and not self_outpost(rules, b["kind"]):
                    self.assertTrue(engine.behind_wall(closed, b["pos"]), (shape, b["kind"], b["pos"]))
            self.assertFalse(engine.behind_wall(closed, [0, 0]))

    def test_a_wall_from_before_is_still_a_box(self):
        s = engine.new_world(4, before(land_rules(4)), "T")
        cx, cy = s["center"]
        s["wall"] = {"box": [cx - 5, cy - 5, cx + 5, cy + 5], "parts": [], "closed": True}
        self.assertTrue(engine.behind_wall(s, [cx, cy]))
        self.assertFalse(engine.behind_wall(s, [cx - 5, cy]))
        self.assertTrue(engine.behind_wall(s, [cx - 5, cy], edge=True))
        self.assertFalse(engine.behind_wall(s, [cx - 6, cy], edge=True))


def self_outpost(rules, kind):
    return bool((rules["buildings"].get(kind) or {}).get("outpost"))


class Look(unittest.TestCase):
    def test_a_look_of_its_own(self):
        s, rules, _ = founded(11, climate="pine")
        look = engine.look_of(s, rules)
        self.assertEqual(look["climate"], "pine")
        self.assertEqual(set(look["tint"]), set(rules["land"]["climates"]["pine"]["look"]["tint"]))
        self.assertTrue(look["roofs"] and look["walls"] and look["trees"]["pine"])
        other = engine.look_of(engine.new_world(12, land_rules(12, climate="pine"), "T"), land_rules(12, climate="pine"))
        self.assertNotEqual(look["tint"], other["tint"])                                  # two pine highlands are not quite alike

    def test_the_page_is_told_where_the_middle_is_and_where_they_may_settle(self):
        rules = land_rules(11)
        s = engine.new_world(11, rules, "T")
        f = server.frame(s, rules)
        self.assertEqual(f["center"], s["center"])
        self.assertEqual([q["n"] for q in f["arriving"]["sites"]], [1, 2, 3])
        there = s["arriving"]["sites"][2]["pos"]
        turn(s, rules, [{"settle": 2, "votes": {}}])
        f = server.frame(s, rules)
        self.assertNotIn("arriving", f)
        self.assertEqual(f["center"], there)
        old = engine.new_world(11, before(rules), "T")
        self.assertNotIn("center", server.frame(old, before(rules)))                        # (a world from before: its frames as they were)

    def test_the_world_maker_shows_the_places_and_the_climate(self):
        p = host.preview({"map": {"shape": "lakeside", "size": 64, "climate": "marsh"}, "seed": 77})
        self.assertEqual(p["climate"]["key"], "marsh")
        self.assertEqual(len(p["sites"]), 3)
        self.assertEqual(p["world"]["look"]["climate"], "marsh")
        self.assertGreater(p["sheep"], 0)                                                 # (as many as there will be once they have settled)
        self.assertEqual(len(p["frame"]["arriving"]["sites"]), 3)


if __name__ == "__main__":
    unittest.main()
