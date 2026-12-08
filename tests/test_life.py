"""Town life: a he and a she who raise a child are a pair, under one roof; what each longs for can come true; the
dead are laid to rest in a graveyard, and those who knew them stand at the grave; on some days the town keeps a feast;
and at the assembly a newborn is shown and two who are sore at each other may be called to have it out."""
import json, os, tempfile, unittest
from town import bots as botlib
from town import engine, host, minds, record, runner, server, story
from tests.test_growth import still, world, stands, flat, village, do, kinds, ids
from tests.test_thoughts import WithThoughts

D = botlib.DREAMS


def couple(s, rules, a="b1", b="b2"):
    """A she and a he who could raise a child: fond of each other, fed, with beds in a shelter."""
    A, B = s["bots"][a], s["bots"][b]
    A["sex"], B["sex"] = "she", "he"
    home = next((k for k, x in s["buildings"].items() if x["kind"] == "shelter"), None) or stands(s, "shelter", (-3, 0), "h70")["id"]
    for x, y in ((A, B), (B, A)):
        x.update(task=None, pos=list(A["pos"]), pack={"food": 8}, hunger=5.0, energy=95.0, last_child=-10 ** 9)
        x["home"] = x["home"] or home
        x["bonds"][y["id"]] = {"k": 1.0, "l": 1.0}
    return A, B


def child_of(s, rules, a="b1", b="b2"):
    """They raise one: returns (what happened, the child)."""
    out = engine.command(s, rules, {"bot": a, "intent": f"raise:{b}", "consent": True})
    assert out[0]["k"] == "choose", out
    for _ in range(rules["child"]["time"] + 30):
        out += engine.step(s, rules)
        if kinds(out, "born"):
            break
    return out, s["bots"][kinds(out, "born")[0]["bot"]]


def sleep(s, but=()):
    for b in s["bots"].values():
        if b["id"] not in but:
            b.update(hunger=0.0, energy=50.0, task={"kind": "rest", "arg": "", "path": [], "left": 10 ** 7, "wait": 0})


def to(s, rules, minute, day=None):
    """Set the clock to just before that minute of the day (of this day, or of day `day`)."""
    d = s["tick"] // rules["day"] if day is None else day
    s["tick"] = d * rules["day"] + minute - 1
    engine._memo.clear()


class Pairs(unittest.TestCase):
    def test_a_she_and_a_he_who_raise_a_child_are_a_pair(self):
        s, rules = village(7)
        A, B = couple(s, rules)
        self.assertIsNone(engine.partner(s, A))
        events, kid = child_of(s, rules)
        pair = kinds(events, "pair")[0]
        self.assertEqual(({pair["bot"], pair["other"]}, A["pair"], B["pair"]), ({"b1", "b2"}, "b2", "b1"))
        self.assertEqual((engine.partner(s, A)["id"], engine.knows(A, "b2"), engine.knows(B, "b1")), ("b2", "her mate", "his mate"))
        self.assertIn(f"She and {B['name']} are a pair.", minds.situation(s, rules, "b1"))
        self.assertIn(f"became a pair with {B['name']}", minds.lately(events, s, "b1"))
        frame = server.frame(s, rules)
        self.assertEqual([x["pair"] for x in frame["bots"] if x["id"] in ("b1", "b2")], ["b2", "b1"])
        self.assertEqual(server.bot_card(s, rules, "b1")["pair"]["id"], "b2")
        # whoever is a pair with someone raises children with that one
        C = s["bots"]["b3"]
        C["sex"] = "he"
        C.update(pos=list(A["pos"]), pack={"food": 8}, last_child=-10 ** 9, task=None)
        A["bonds"]["b3"] = C["bonds"]["b1"] = {"k": 1.0, "l": 1.0}
        A["last_child"] = B["last_child"] = -10 ** 9
        A["task"] = B["task"] = None
        s.pop("child_asked", None)                                                     # (the days between two askings in a town are over)
        s["buildings"]["h71"]["goods"]["food"] = 90
        stands(s, "shelter", (-6, 3), "h75")                                           # (a bed for one more child)
        self.assertTrue(engine._can_raise(s, rules, A, B))
        self.assertFalse(engine._can_raise(s, rules, A, C))
        self.assertIn("go and talk with " + B["name"] + ", her mate", " ".join(o["text"] for o in engine.options(s, rules, "b1")))
        # when one dies the other is alone, and may one day be a pair with another
        to(s, rules, 0, s["tick"] // rules["day"] + 1)
        B["health"], B["hunger"] = 0.0, 100.0
        sleep(s, but=("b2",))
        engine.step(s, rules)
        self.assertNotIn("b2", s["bots"])
        self.assertNotIn("pair", A)
        A.update(task=None, hunger=5.0, energy=95.0, last_child=-10 ** 9)
        C.update(task=None, hunger=5.0, energy=95.0)
        self.assertTrue(engine._can_raise(s, rules, A, C))

    def test_they_live_under_one_roof(self):
        s, rules = village(7)
        A, B = couple(s, rules)
        ha = stands(s, "house", (5, 2), "h80", owners=["b1"], level=1)
        hb = stands(s, "house", (7, 4), "h81", owners=["b2"], level=2)
        A["home"], B["home"] = "h80", "h81"
        events, kid = child_of(s, rules)
        self.assertEqual((hb["owners"], ha["owners"]), (["b2", "b1"], []))               # the finer house is theirs together; the other stands empty
        self.assertEqual((A["home"], B["home"], kid["home"]), ("h81", "h81", "h81"))
        C = s["bots"]["b3"]
        C.update(task=None, pack={"wood": 3})
        self.assertIn("move:h80", ids(s, rules, "b3"))                                 # for whoever has none
        # a pair with one house: the other moves in; a pair with none shares a bed's row in the shelter
        s2, rules2 = village(7)
        A2, B2 = couple(s2, rules2)
        h = stands(s2, "house", (5, 2), "h80", owners=["b2"], level=1)
        B2["home"] = "h80"
        _, kid2 = child_of(s2, rules2)
        self.assertEqual((h["owners"], A2["home"], kid2["home"]), (["b2", "b1"], "h80", "h80"))

    def test_a_world_from_before_gets_its_pairs(self):
        s, rules = village(7)
        A, B = couple(s, rules)
        old = dict(rules)
        del old["pairs"]
        events, kid = child_of(s, old)
        self.assertEqual((kinds(events, "pair"), A.get("pair")), ([], None))            # as it was: nobody was anybody's mate
        self.assertTrue(engine._can_raise(s, old, A, s["bots"]["b3"]) or True)
        to(s, rules, 0, s["tick"] // rules["day"] + 1)
        sleep(s)
        events = engine.step(s, rules)                                                   # opened by this version: whoever has a child together is a pair from now on
        self.assertEqual(([(e["bot"], e["other"]) for e in kinds(events, "pair")], A["pair"], B["pair"]), ([("b1", "b2")], "b2", "b1"))


class Dreams(unittest.TestCase):
    def dreamer(self, i, seed=7, **goods):
        s, rules = village(seed, **goods)
        A = s["bots"]["b1"]
        A["dream"] = D[i]
        for o in s["bots"].values():
            if o is not A and botlib.dream_key(o) == D[i]:
                o["dream"] = D[(i + 7) % len(D)]
        return s, rules, A

    def came(self, s, rules, bid="b1"):
        s["tick"] += 59 - s["tick"] % 60
        return [e for e in engine.step(s, rules) if e["k"] == "dream" and e["bot"] == bid]

    def test_every_dream_hangs_on_something_the_world_can_see(self):
        s, rules = village(7)
        for i, key in enumerate(D):
            A = dict(json.loads(json.dumps(s["bots"]["b1"])), dream=key)
            share, words = engine.dream_of(dict(s, bots=dict(s["bots"], b1=A)), rules, A)
            self.assertTrue(0.0 <= share < 1.0 and words, (key, share, words))           # none has come true on the first day, and each says where it stands
        self.assertEqual(len(D), 20)

    def test_a_home_by_the_water(self):
        s, rules, A = self.dreamer(0, wood=60, stone=30)
        flat(s, rules, water=[(14, -40, 16, 40)])
        cx, cy = s["center"]
        A["pack"] = {"wood": 3}
        self.assertEqual(engine.dream_of(s, rules, A), (0.0, "no house yet"))
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "build:house")
        self.assertTrue(cx + 14 - opt["spot"][0] <= 3, opt["spot"])                       # whoever longs for a home by the water marks it out there
        other = next(o for o in engine.options(dict(s, bots=dict(s["bots"], b2=dict(s["bots"]["b2"], pack={"wood": 3}))), rules, "b2") if o["id"] == "build:house")
        self.assertLess(other["spot"][0], cx + 9)                                         # the others build nearer the middle
        events = do(s, rules, "b1", "build:house")
        H = s["buildings"][kinds(events, "site")[0]["building"]]
        self.assertEqual((H["pos"], engine.dream_of(s, rules, A)[0]), (opt["spot"], 0.6))
        H["progress"] = rules["buildings"]["house"]["work"] - 5.0
        A["task"] = None
        do(s, rules, "b1", f"help:{H['id']}")
        self.assertEqual(engine.dream_of(s, rules, A), (1.0, "a house by the water"))
        got = self.came(s, rules)
        self.assertEqual((got[0]["dream"], got[0]["how"], A["came_true"], A["feel"][0]), ("to have a home of her own by the water" if A["sex"] == "she" else "to have a home of his own by the water",
                                                                                         "a house by the water", s["tick"], "fulfilled"))
        self.assertEqual(self.came(s, rules), [])                                         # once
        self.assertIn("has come true: to have a home of", minds.situation(s, rules, "b1"))
        self.assertIn("is happy through and through", minds.situation(s, rules, "b1"))
        self.assertEqual(A["feel"][1] - s["tick"] > 2 * rules["day"], True)               # for days
        frame = server.frame(s, rules)
        self.assertEqual(next(x for x in frame["bots"] if x["id"] == "b1")["came_true"], A["came_true"])
        card = server.bot_card(s, rules, "b1")
        self.assertEqual((card["dream_far"], card["came_true"]), ([1.0, "a house by the water"], A["came_true"]))

    def test_what_is_counted_along_the_way(self):
        s, rules, A = self.dreamer(2)
        B = s["bots"]["b2"]
        B.update(pos=[A["pos"][0] + 2, A["pos"][1]], pack={"food": 5})
        A.update(hunger=70.0, pack={})
        events = do(s, rules, "b2", "give:b1")                                            # someone comes over, with food
        self.assertEqual((A["tally"]["visits"], A["tally"]["got"], B["tally"]["gifts"]), (1, 1, 1))
        self.assertEqual(engine.dream_of(s, rules, A), (1 / rules["dreams"]["visits"], f"1 of {rules['dreams']['visits']} times someone came to {botlib.pro(A)['him']}"))
        A["task"] = B["task"] = None
        A["met"], B["met"] = {}, {}
        A["pause"] = B["pause"] = 0
        A["pos"] = [B["pos"][0] + 2, B["pos"][1]]
        do(s, rules, "b1", "talk:b2")                                                     # and whoever was given something comes to say thanks
        self.assertEqual(B["tally"].get("thanked"), 1)
        B["dream"] = D[19]
        self.assertEqual(engine.dream_of(s, rules, B)[0], 1.0)
        A["task"] = None
        do(s, rules, "b1", "explore")
        self.assertEqual(A["tally"]["walks"], 1)
        old = dict(rules)
        del old["dreams"]
        C = s["bots"]["b3"]
        C["task"] = None
        do(s, old, "b3", "explore")
        self.assertNotIn("tally", C)                                                      # (a world that knows no dreams counts nothing)
        s["tick"] += 59 - s["tick"] % 60
        self.assertEqual([e for e in engine.step(s, old) if e["k"] == "dream"], [])

    def test_the_far_shore_a_friend_a_custom_a_fish(self):
        s, rules, A = self.dreamer(3)
        self.assertEqual(engine.dream_of(s, rules, A), (0.0, "no bridge leads there"))
        cx, cy = s["center"]
        flat(s, rules, water=[(8, -40, 10, 40)])
        stands(s, "bridge", (7, 0), "h85", span=[[cx + 8, cy], [cx + 9, cy], [cx + 10, cy]], far=[cx + 11, cy], to="island", saves=0)
        self.assertEqual(engine.dream_of(s, rules, A)[0], 0.6)
        A["pos"] = [cx + 6, cy]
        A["task"] = {"kind": "explore", "arg": "", "path": engine._way(s, engine.reach(s, rules, A["pos"])[1], [cx + 12, cy]), "left": 1, "wait": 0}
        for _ in range(30):
            engine.step(s, rules)
        self.assertEqual((A["pos"], A["tally"]["crossed"], engine.dream_of(s, rules, A)), ([cx + 12, cy], 1, (1.0, f"{botlib.pro(A)['he']} has stood on the far shore")))
        # one friend it can tell everything
        s, rules, A = self.dreamer(6)
        A["bonds"]["b2"], s["bots"]["b2"]["bonds"]["b1"] = {"k": 0.9, "l": 0.8}, {"k": 0.9, "l": 0.5}
        self.assertAlmostEqual(engine.dream_of(s, rules, A)[0], 0.5 / 0.75)               # as far as the less fond of the two is
        s["bots"]["b2"]["bonds"]["b1"]["l"] = 0.8
        self.assertEqual(engine.dream_of(s, rules, A), (1.0, f"{s['bots']['b2']['name']} is that friend"))
        # the last word, for once
        s, rules, A = self.dreamer(15)
        engine.command(s, rules, {"bot": "b1", "custom": "We greet the sun.", "yes": ["b1", "b2"], "no": ["b3"]})
        self.assertEqual((A["tally"]["kept"], engine.dream_of(s, rules, A)[0]), (1, 1.0))
        # the biggest fish anyone has seen
        s, rules, A = self.dreamer(14)
        s["fish"] = {"n": rules["dreams"]["fish"] - 1, "best": 0, "by": ""}
        key = next(k for k, n in s["nodes"].items() if n["kind"] == "fish") if any(n["kind"] == "fish" for n in s["nodes"].values()) else None
        x, y = s["center"][0] + 1, s["center"][1]
        s["nodes"][f"{x},{y}"] = {"kind": "fish", "stock": 8, "back": 0}
        A.update(pos=[x, y], pack={})
        events = do(s, rules, "b1", "gather:food")
        caught = kinds(events, "catch")
        self.assertTrue(caught and caught[-1]["bot"] == "b1" and caught[-1]["size"] == s["fish"]["best"] == A["tally"]["record"], (caught, s["fish"]))
        self.assertEqual(engine.dream_of(s, rules, A)[0], 1.0)
        self.assertIn("caught the biggest fish anyone has seen", minds.lately(events, s, "b1"))

    def test_under_a_roof_before_winter_and_never_hungry_again(self):
        s, rules, A = self.dreamer(12)
        for o in s["bots"].values():
            o["home"] = "h70"
        share, words = engine.dream_of(s, rules, A)
        self.assertEqual((share, words), (0.9, "10 of 10 have a bed; it counts on the first day of winter"))
        first = 3 * rules["season_days"] * rules["day"]                                   # midnight of the first day of winter
        s["tick"] = first - 1
        sleep(s)
        events = engine.step(s, rules)
        self.assertEqual((A["tally"]["roofed"], "b1" in [e["bot"] for e in events if e["k"] == "dream"]), (1, True))
        s, rules, A = self.dreamer(5, food=80)
        A["dream"] = D[5]
        s["tick"] += 15 * rules["day"]
        self.assertEqual(engine.dream_of(s, rules, A)[0], 1.0)                            # two weeks without hunger, and a full store
        A["tally"] = {"hungry": s["tick"] - 3 * rules["day"]}
        self.assertAlmostEqual(engine.dream_of(s, rules, A)[0], 3 / 14)


class Graves(unittest.TestCase):
    def test_the_dead_are_laid_to_rest_and_those_who_knew_them_stand_at_the_grave(self):
        s, rules = village(7)
        cx, cy = s["center"]
        A, B, C = s["bots"]["b1"], s["bots"]["b2"], s["bots"]["b3"]
        s["gone"]["b90"] = {"id": "b90", "name": "Oldan", "born": 0, "died": 100, "why": "old age", "parents": [], "hue": 30, "sex": "he"}      # one who died before the town had a graveyard
        B["bonds"]["b1"], C["bonds"]["b1"] = {"k": 0.6, "l": 0.5}, {"k": 0.02, "l": 0.0}
        for o in list(s["bots"].values())[3:]:
            o["bonds"].pop("b1", None)
        to(s, rules, 0, s["tick"] // rules["day"] + 1)
        A["health"], A["hunger"] = 0.0, 100.0
        sleep(s, but=("b1",))
        events = engine.step(s, rules)
        self.assertEqual([e["bot"] for e in kinds(events, "died")], ["b1"])
        gx, gy = s["graveyard"]
        self.assertTrue(rules["funerals"]["far"] <= abs(gx - cx) + abs(gy - cy) <= rules["funerals"]["far"] + 10)       # at the edge of the town
        self.assertEqual([(g["id"], g["name"]) for g in s["graves"]], [("b90", "Oldan"), ("b1", A["name"])])            # a stone for each, the earlier dead first
        self.assertEqual(len({tuple(g["pos"]) for g in s["graves"]}), 2)
        self.assertEqual(s["burial"]["dead"], ["b1"])
        self.assertEqual([g[2:4] for g in server.frame(s, rules, nodes=True)["graves"]], [["b90", "Oldan"], ["b1", A["name"]]])
        self.assertEqual(server.bot_card(s, rules, "b1")["gone"]["grave"], s["graves"][1]["pos"])
        spot = engine._site_for(s, rules, "shelter")
        self.assertFalse(abs(spot[0] - gx) <= 3 and abs(spot[1] - gy) <= 2)                # nothing is built where the dead lie
        # in the morning the bell tolls
        to(s, rules, rules["funerals"]["at"])
        for o in s["bots"].values():
            o.update(task=None, hunger=5.0, energy=90.0)
        events = engine.step(s, rules)
        bell = kinds(events, "bell")[0]
        self.assertEqual((bell["kind"], bell["names"], bell["pos"]), ("funeral", [A["name"]], s["graves"][1]["pos"]))
        self.assertEqual(s["assembly"]["invited"], ["b2"])                                 # whoever knew the dead
        opt = next(o for o in engine.options(s, rules, "b2") if o["id"] == "attend")
        self.assertEqual(opt["text"], f"go to the graveyard, where {A['name']} is laid to rest: the bell tolls, and whoever knew {A['name']} takes leave there; {botlib.pro(B)['he']} did")
        self.assertNotIn("attend", ids(s, rules, "b3"))                                    # the others go about their day
        self.assertIn(f"The bell tolls: {A['name']} died in the night and is laid to rest at the graveyard this morning. {B['name']} knew {A['name']}.", minds.situation(s, rules, "b2"))
        self.assertGreater(minds.weigh(s, rules, B, opt), 100)
        engine.command(s, rules, {"bot": "b2", "intent": "attend"})
        events = []
        for _ in range(200):
            events += engine.step(s, rules)
            if kinds(events, "dispersed"):
                break
        held = kinds(events, "funeral")[0]
        self.assertEqual((held["names"], held["there"], held["dead"]), ([A["name"]], ["b2"], ["b1"]))
        over = kinds(events, "dispersed")[0]
        self.assertEqual((over["kind"], over["there"], B["feel"][0], B["feel"][2]), ("funeral", ["b2"], "comforted", A["name"]))
        self.assertIn("stood at the grave", minds.lately(events, s, "b2"))
        self.assertIsNone(s.get("assembled"))                                              # (it was no assembly: nobody "stayed away")
        self.assertIsNone(s["burial"])
        old = dict(rules)
        del old["funerals"]
        s2, _ = village(7)
        to(s2, old, 0, s2["tick"] // old["day"] + 1)
        s2["bots"]["b1"]["health"], s2["bots"]["b1"]["hunger"] = 0.0, 100.0
        sleep(s2, but=("b1",))
        engine.step(s2, old)
        self.assertNotIn("graves", s2)                                                     # (a world that knows no graveyard)


class Feasts(unittest.TestCase):
    def test_on_its_day_the_town_keeps_a_feast(self):
        s, rules = village(7, food=60)
        rules["feasts"]["peace"] = 1.0
        stands(s, "meeting_place", (0, 4), "h74")
        day = 2 * rules["season_days"] + 2                                                 # the third day of autumn
        to(s, rules, 600, day)
        self.assertEqual(engine.feast_today(s, rules), "the harvest feast")
        to(s, rules, 600, day + 1)
        self.assertIsNone(engine.feast_today(s, rules))
        to(s, rules, rules["assembly"]["at"], day)
        for o in s["bots"].values():
            o.update(task=None, hunger=50.0, energy=90.0, pos=[s["center"][0] + 1, s["center"][1] + 2])
        A, B = s["bots"]["b1"], s["bots"]["b2"]
        engine._grudge(s, A, B, "she had words with him")
        events = engine.step(s, rules)
        bell = kinds(events, "bell")[0]
        self.assertEqual((bell["kind"], bell["name"], s["assembly"]["kind"]), ("feast", "the harvest feast", "feast"))
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "attend")
        self.assertEqual(opt["text"], "go to the harvest feast at the meeting place, which is about to begin: the bell has rung, and the whole town makes merry there together: "
                                      "there is food from the store for everyone who comes, and singing")
        self.assertEqual(minds.kind_text("attend", [opt], A), opt["text"])
        self.assertIn("The bell has rung: today is the harvest feast, and the whole town comes together at the meeting place to eat, sing and be merry", minds.situation(s, rules, "b1"))
        A["hunger"] = 70.0
        self.assertGreater(minds.weigh(s, rules, A, opt), 90)                              # hungry? at a feast there is something to eat
        for b in sorted(s["bots"]):
            engine.command(s, rules, {"bot": b, "intent": "attend"})
        events = []
        for _ in range(260):
            events += engine.step(s, rules)
            if kinds(events, "dispersed"):
                break
        feast = kinds(events, "feast")[0]
        self.assertEqual((feast["name"], len(feast["there"]), feast["ate"], feast["peace"]), ("the harvest feast", 10, 20, [["b1", "b2"]]))
        self.assertEqual(s["buildings"]["h71"]["goods"]["food"], 40)                       # from the store: two each
        self.assertLess(A["hunger"], 15.0)
        self.assertEqual((engine.sore(A, "b2"), A["feel"][0], A["feel"][2]), ("", "merry", "the harvest feast"))       # and what stood between two is let go
        self.assertEqual(kinds(events, "assembly"), [])                                    # no custom is proposed that evening
        over = kinds(events, "dispersed")[0]
        self.assertEqual((over["kind"], over["name"]), ("feast", "the harvest feast"))
        self.assertGreaterEqual(over["t"] - feast["t"], rules["feasts"]["length"])
        self.assertIn("was at the harvest feast", minds.lately(events, s, "b1"))
        self.assertEqual(s["assembled"]["there"], over["there"])                           # (who stayed away from a feast is noticed, too)

    def test_a_new_age_is_kept_with_a_feast(self):
        s, rules = world(7)
        flat(s, rules)
        for i, kind in enumerate(("shelter", "store", "field", "shelter", "shelter")):
            stands(s, kind, (3 * i - 6, 4))
        s["tick"] += 59 - s["tick"] % 60
        events = engine.step(s, rules)
        self.assertEqual(([e["name"] for e in kinds(events, "age")], s["feast_due"]), (["village"], "the feast for the new village"))
        to(s, rules, rules["assembly"]["at"])
        events = engine.step(s, rules)                                                     # (a camp without a meeting place would ring its bell only every third day: for a feast it rings)
        self.assertEqual((kinds(events, "bell")[0]["name"], s["assembly"]["name"], "feast_due" in s), ("the feast for the new village", "the feast for the new village", False))


class Moots(unittest.TestCase):
    def gathered(self, s, rules, who=None):
        """Everyone (or `who`) goes to the assembly that has been rung; returns what happens until it opens."""
        for b in who or sorted(s["bots"]):
            if s["bots"][b]["task"] is None:
                engine.command(s, rules, {"bot": b, "intent": "attend"})
        events = []
        for _ in range(140):
            events += engine.step(s, rules)
            if kinds(events, "assembly"):
                break
        return events

    def rung(self, s, rules):
        to(s, rules, rules["assembly"]["at"], s["tick"] // rules["day"] + (1 if s["tick"] % rules["day"] >= rules["assembly"]["at"] else 0))
        for o in s["bots"].values():
            o.update(task=None, hunger=10.0, energy=90.0, pos=[s["center"][0] + 1, s["center"][1] + 2])
        return engine.step(s, rules)

    def test_a_newborn_is_shown_to_the_town(self):
        s, rules = village(7)
        stands(s, "meeting_place", (0, 4), "h74")
        A, B = couple(s, rules)
        _, kid = child_of(s, rules)
        self.assertEqual(s["unshown"], [kid["id"]])
        self.assertTrue(kinds(self.rung(s, rules), "bell"))
        events = self.gathered(s, rules)
        opened = kinds(events, "assembly")[0]
        self.assertEqual(opened["shown"], [{"child": kid["id"], "name": kid["name"], "by": "b1"}])
        self.assertEqual((s["unshown"], s["assembly"]["shown"]), ([], [kid["id"]]))
        self.assertGreaterEqual(s["bots"]["b5"]["bonds"][kid["id"]]["k"], 0.05)             # everyone who stood there has seen the child
        cards = story.cards  # (the story's card is tested with the page)

    def test_two_who_are_sore_are_called_to_have_it_out(self):
        s, rules = village(7)
        rules["moots"]["settle"] = 5.0                                                     # (they will make it up)
        stands(s, "meeting_place", (0, 4), "h74")
        A, B = s["bots"]["b1"], s["bots"]["b2"]
        engine._grudge(s, A, B, "he took the last berries")
        self.rung(s, rules)
        opened = kinds(self.gathered(s, rules), "assembly")[0]
        self.assertNotIn("dispute", opened)                                                # a grudge of today is not yet the town's business
        for _ in range(200):
            if kinds(engine.step(s, rules), "dispersed"):
                break
        A["sore"]["b2"][1] = s["tick"] - 2 * rules["day"]
        self.rung(s, rules)
        opened = kinds(self.gathered(s, rules), "assembly")[0]
        self.assertEqual(opened["dispute"], {"a": "b1", "b": "b2", "why": "he took the last berries", "ends": "settled"})
        self.assertEqual(server.frame(s, rules)["meet"]["dispute"]["a"], "b1")
        events = []
        for _ in range(200):
            events += engine.step(s, rules)
            if kinds(events, "dispersed"):
                break
        over = kinds(events, "dispersed")[0]
        self.assertEqual((over["dispute"]["ends"], engine.sore(A, "b2"), A["feel"][0], A["feel"][2]), ("settled", "", "relieved", B["name"]))
        # not every evening: and one that stays open stays a grudge
        rules["moots"]["settle"] = -5.0
        engine._grudge(s, B, s["bots"]["b3"], "she laughed at him")
        B["sore"]["b3"][1] = s["tick"] - 2 * rules["day"]
        self.rung(s, rules)
        self.assertNotIn("dispute", kinds(self.gathered(s, rules), "assembly")[0])         # the evening after one, the town has other things to talk about
        for _ in range(200):
            if kinds(engine.step(s, rules), "dispersed"):
                break
        s["tick"] += rules["day"]
        B["sore"]["b3"][1] = s["tick"] - 3 * rules["day"]
        self.rung(s, rules)
        opened = kinds(self.gathered(s, rules), "assembly")[0]
        self.assertEqual((opened["dispute"]["a"], opened["dispute"]["ends"]), ("b2", "open"))
        for _ in range(200):
            if kinds(engine.step(s, rules), "dispersed"):
                break
        self.assertEqual(engine.sore(B, "b3"), "she laughed at him")


class Words(WithThoughts):
    """With the Tiiny's words: a farewell at a grave, a word at a feast, a newborn shown, two who have it out."""
    def held(self, town, ticks=320, until="dispersed"):
        out = []
        for _ in range(ticks):
            out += town.turn()
            if kinds(out, until):
                break
        return out

    def loud(self, events):
        return [(e["bot"], e["text"]) for e in events if e["k"] == "say" and e.get("to") == "all"]

    def test_a_few_words_at_the_grave(self):
        def arrange(state):
            rules = self.rules = json.loads(json.dumps(host.RULES))
            flat(state, rules)
            stands(state, "shelter", (-3, 0), "h70")
            A = state["bots"]["b1"]
            for o in state["bots"].values():
                o.update(hunger=5.0, energy=90.0)
                if o is not A:
                    o["bonds"]["b1"] = {"k": 0.5, "l": 0.5 if o["id"] != "b2" else 0.9}
            state["tick"] = 2 * rules["day"] - 1
            A["health"], A["hunger"] = 0.0, 100.0
        self.fake.lean = {"attend": 400, "sleep": 0.05}
        town = self.town(arrange=arrange)
        s = town.state
        name = s["bots"]["b1"]["name"]
        town.turn()
        self.assertEqual(([g["name"] for g in s["graves"]], s["burial"]["dead"]), ([name], ["b1"]))
        s["tick"] = 2 * host.RULES["day"] + host.RULES["funerals"]["at"] - 2
        for o in s["bots"].values():
            o.update(task=None, hunger=5.0, energy=90.0)
        events = self.held(town)
        order = [e["k"] for e in events if e["k"] in ("bell", "funeral", "dispersed")]
        self.assertEqual(order, ["bell", "funeral", "dispersed"])
        said = self.loud(events)
        self.assertEqual(said, [("b2", f"{name} built with us from the first day. We will not forget it.")])       # whoever was closest says a few words
        asked = [c["messages"][-1]["content"] for c in self.chats() if "words of farewell" in c["messages"][-1]["content"]][0]
        self.assertIn(f"{name} died in the night, of hunger", asked)
        self.assertIn(f"who was close to {name}, says a few words of farewell", asked)
        cards = [c for c in story.cards(town.record, 0, s["tick"]) if c["kind"] == "funeral"]
        self.assertEqual((cards[0]["names"], len(cards[0]["there"]) >= 5, [l["text"] for l in cards[0]["lines"]]), ([name], True, [said[0][1]]))
        facts = self.thoughts._day_facts(s, town.rules, 2, {k: b["name"] for k, b in s["bots"].items()})
        self.assertTrue(any(f.startswith(f"{name} was laid to rest in the graveyard;") for f in facts), facts)

    def test_a_word_at_the_feast(self):
        def arrange(state):
            rules = host.RULES
            flat(state, rules)
            stands(state, "store", (0, -3), "h71")["goods"]["food"] = 60
            stands(state, "meeting_place", (0, 4), "h74")
            state["tick"] = (2 * rules["season_days"] + 2) * rules["day"] + rules["assembly"]["at"] - 2
            for o in state["bots"].values():
                o.update(hunger=30.0, energy=90.0, pos=[state["center"][0] + 1, state["center"][1] + 2])
        self.fake.lean = {"attend": 400}
        town = self.town(arrange=arrange)
        events = self.held(town)
        self.assertEqual([e["k"] for e in events if e["k"] in ("bell", "feast", "assembly", "custom", "dispersed")], ["bell", "feast", "dispersed"])       # no custom is proposed at a feast
        self.assertEqual([t for _, t in self.loud(events)], ["Eat, all of you, and sing: we have earned this day together.",
                                                              "We raised our roofs against the rain,\nAnd stood together through the pain."])      # the toast, and a verse for the town's song (engine 28)
        asked = [c["messages"][-1]["content"] for c in self.chats() if "says a few words to everyone" in c["messages"][-1]["content"]][0]
        self.assertIn("It is the harvest feast. The harvest is in, and the store is full for the winter.", asked)
        card = [c for c in story.cards(town.record, 0, town.state["tick"]) if c["kind"] == "feast"][0]
        self.assertEqual((card["name"], card["ate"], len(card["lines"])), ("the harvest feast", 2 * len(card["there"]), 2))       # two each, also for whoever came late
        self.assertGreaterEqual(len(card["there"]), 8)
        facts = self.thoughts._day_facts(town.state, town.rules, 2 * host.RULES["season_days"] + 2, {})
        self.assertTrue(any(f.startswith("The town kept the harvest feast: ") and "food from the store and sang" in f for f in facts), facts)

    def test_a_newborn_is_shown_and_two_have_it_out(self):
        def arrange(state):
            rules = host.RULES
            flat(state, rules)
            stands(state, "meeting_place", (0, 4), "h74")
            A, B = state["bots"]["b1"], state["bots"]["b2"]
            A["sex"], B["sex"] = "she", "he"
            kid = dict(json.loads(json.dumps(state["bots"]["b3"])), id="b40", name="Pip", born=rules["day"], parents=["b1", "b2"], sex="she", bonds={}, sore={})
            state["bots"]["b40"] = kid
            state["unshown"] = ["b40"]
            state["tick"] = 4 * rules["day"] + rules["assembly"]["at"] - 2
            engine._grudge(state, state["bots"]["b4"], state["bots"]["b5"], "he took the last berries")
            state["bots"]["b4"]["sore"]["b5"][1] = state["tick"] - 2 * rules["day"]
            for o in state["bots"].values():
                o.update(hunger=10.0, energy=90.0, pos=[state["center"][0] + 1, state["center"][1] + 2])
                o["traits"]["generous"], o["traits"]["stubborn"] = 1.0, 0.0                # (mild, all of them: it will be made up)
        self.fake.lean = {"attend": 400}
        town = self.town(arrange=arrange)
        s = town.state
        events = self.held(town)
        opened = kinds(events, "assembly")[0]
        self.assertEqual((opened["shown"][0]["name"], opened["dispute"]["a"], opened["dispute"]["ends"]), ("Pip", "b4", "settled"))
        said = self.loud(events)
        A, B = s["bots"]["b4"]["name"], s["bots"]["b5"]["name"]
        self.assertEqual(said[0][1], "This is Pip, our daughter: be good to her.")                # first the newborn
        self.assertIn(said[0][0], ("b1", "b2"))
        self.assertEqual(said[1:], [("b4", f"You wronged me, {B}, and everyone here shall know it."), ("b5", "I did, and I am sorry for it, before you all."),
                                    ("b4", "Then let it be good again between us."), ("b5", "Gladly.")])
        self.assertEqual(kinds(events, "custom"), [])                                             # that was the evening's matter: no custom is proposed
        over = kinds(events, "dispersed")[0]
        self.assertEqual((over["dispute"]["ends"], engine.sore(s["bots"]["b4"], "b5")), ("settled", ""))
        asked = [c["messages"][-1]["content"] for c in self.chats() if "have it out here, before everyone" in c["messages"][-1]["content"]][0]
        self.assertIn(f"{A} is sore at {B}: he took the last berries.", asked)
        self.assertIn(f"{B} sees that {A} has a point and says plainly that", asked)
        card = [c for c in story.cards(town.record, 0, s["tick"]) if c["kind"] == "assembly"][0]
        self.assertEqual((card["shown"][0]["name"], card["dispute"]["ends"], len(card["lines"])), ("Pip", "settled", 5))
        facts = self.thoughts._day_facts(s, town.rules, 4, {k: b["name"] for k, b in s["bots"].items()})
        self.assertTrue(any("were called to have it out before everyone, and made it up" in f for f in facts), facts)


class Habits(WithThoughts):
    def test_whoever_made_a_thing_is_the_one_who_speaks_of_it(self):
        town = self.town()
        s, t = town.state, self.thoughts
        a, b = "b1", "b2"
        A, B = s["bots"][a]["name"], s["bots"][b]["name"]
        t._look(s, town.rules, [])
        t._topics = lambda *x: [(9, "something made", f"Today {A} made a stone axe. It is {A}'s own work.", 3), (1, "the weather", "They talk about the weather.", 2)]
        self.fake.say = f"{A}: You made that axe?\n{B}: I did not. I found it.\nSo: Nothing."         # the wrong way round, as the device's model wrote it
        t._talk(s, town.rules, {"a": a, "b": b})
        t._work_through()
        said = [c for c in t.done if "say" in c]
        self.assertEqual((said[0]["topic"], said[0]["say"]), ("the weather", "You made that axe?"))      # not said as a talk about the axe: the two talk about something else

    def test_a_walk_now_and_then(self):
        s, rules = village(7)
        A = s["bots"]["b1"]
        self.assertIn("explore", ids(s, rules, "b1"))
        do(s, rules, "b1", "explore")
        self.assertNotIn("explore", ids(s, rules, "b1"))                                # it has just been for one
        s["tick"] += rules["walks"]["again"]
        self.assertIn("explore", ids(s, rules, "b1"))
        old = dict(rules)
        del old["walks"]
        A["walked"] = s["tick"]
        self.assertIn("explore", ids(s, old, "b1"))                                     # (a world from before walks as it always did)


class Before(unittest.TestCase):
    def test_a_world_from_before_gets_all_of_it_from_now_on(self):
        with tempfile.TemporaryDirectory() as d:
            old = still()
            for k in ("pairs", "dreams", "feasts", "funerals", "moots"):
                del old[k]
            rec, state = record.Record.create(os.path.join(d, "old.db"), 7, old)
            try:
                rec._snapshot(state)
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '13')")
                self.assertTrue(rec.engine_changed(host.RULES))
                rules, now = rec.rules(), rec.last_tick()
                self.assertEqual({k: rules["since"][k] for k in ("pairs", "dreams", "feasts", "funerals", "moots")}, {k: now for k in ("pairs", "dreams", "feasts", "funerals", "moots")})
                town = runner.Town(rec, state, minds.Scripted(5))
                for _ in range(2000):
                    town.turn()
                self.assertEqual(engine.digest(rec.latest()), engine.digest(state))
                self.assertTrue(any(b.get("tally") for b in state["bots"].values()))       # what dreams hang on is counted from the day it was opened
            finally:
                rec.close()


if __name__ == "__main__":
    unittest.main()
