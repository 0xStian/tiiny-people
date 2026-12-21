"""Wild animals and visitors: wolves on winter nights, sheep on the far meadows and in the pen, the trader who comes
by every few days, and strangers who ask the assembly whether they may stay."""
import json, os, unittest
from town import bots as botlib
from town import engine, host, minds, record, runner, server, society, story
from tests.test_growth import still, world, stands, flat, village, do, kinds, ids, folder
from tests.test_life import sleep, to
from tests.test_thoughts import WithThoughts
from tests.fake_tiiny import DECISION, CHAT


def winter(s, rules, minute=None, day=0):
    """It is winter from the first day on; the clock stands just before `minute` (dusk, if none is given)."""
    rules["first_season"] = 3
    rules["wolves"]["chance"] = {"shy": 1.0, "bold": 1.0}
    to(s, rules, rules["night"][0] if minute is None else minute, day)


def wolf(s, at, n=1, **more):
    """A wolf, so many steps from the middle; its den lies at the western edge."""
    cx, cy = s["center"]
    s.setdefault("beasts", {})[f"w{n}"] = dict({"id": f"w{n}", "kind": "wolf", "pos": [cx + at[0], cy + at[1]], "den": [0, cy], "full": False, "path": [], "wait": 0}, **more)
    return s["beasts"][f"w{n}"]


def sheep(s, at, n=1, pen="", wool=0):
    cx, cy = s["center"]
    spot = list(s["buildings"][pen]["pos"]) if pen else [cx + at[0], cy + at[1]]
    s.setdefault("beasts", {})[f"s{n}"] = {"id": f"s{n}", "kind": "sheep", "pos": list(spot), "flock": list(spot), "pen": pen, "wool": wool}
    return s["beasts"][f"s{n}"]


def home(s, hid="h70", but=()):
    """Everyone lies asleep in the shelter, but those named."""
    for b in s["bots"].values():
        if b["id"] not in but:
            b.update(pos=list(s["buildings"][hid]["pos"]), home=hid, hunger=0.0, energy=50.0, task={"kind": "rest", "arg": "", "path": [], "left": 10 ** 7, "wait": 0})


def steps(s, rules, n):
    out = []
    for _ in range(n):
        out += engine.step(s, rules)
    return out


class Wolves(unittest.TestCase):
    def test_a_pack_comes_on_a_winter_night_and_is_gone_by_morning(self):
        s, rules = village(7)
        home(s)
        s["beasts"] = {}
        winter(s, rules)
        came = kinds(steps(s, rules, 2), "wolves")
        self.assertEqual([(e["what"], 2 <= e["n"] <= 3) for e in came], [("came", True)])
        w, h = s["size"]
        self.assertTrue(came[0]["pos"][0] in (0, w - 1) or came[0]["pos"][1] in (0, h - 1))          # out of the dark, at the edge of the land
        self.assertTrue(engine.wolves_about(s))
        self.assertTrue(all(b["task"] is None for b in s["bots"].values()))                          # their howling has woken the town: everyone chooses anew
        self.assertIn(f"The howling of wolves has woken the town: {came[0]['n']} of them are about tonight.", minds.situation(s, rules, "b1"))
        self.assertNotIn("would turn them back", minds.situation(s, rules, "b1"))                    # (no tower stands here)
        home(s)                                                                                      # (and they turn over)
        self.assertEqual(server.frame(s, rules)["wolves"], True)
        self.assertEqual(sorted(q["kind"] for q in server.frame(s, rules)["beasts"]), ["wolf"] * came[0]["n"])
        events = steps(s, rules, rules["day"] // 2)                                                  # until well after dawn
        self.assertEqual([e["what"] for e in kinds(events, "wolves")], ["gone"])
        self.assertFalse(engine.wolves_about(s))
        self.assertEqual(kinds(events, "bitten") + kinds(events, "fled"), [])                         # everyone slept under a roof
        self.assertNotIn("wolves", server.frame(s, rules))
        # not in summer, and not in a land without wolves
        s2, rules2 = village(7)
        rules2["wolves"]["chance"] = {"shy": 1.0, "bold": 1.0}
        to(s2, rules2, rules2["night"][0])
        self.assertEqual(kinds(steps(s2, rules2, 3), "wolves"), [])
        none = host.rules_for({"wolves": "none", "season": "winter"})
        self.assertNotIn("wolves", none)
        self.assertEqual(host.rules_for({"wolves": "bold"})["wolves"]["kind"], "bold")
        self.assertEqual(host.rules_for({})["wolves"]["kind"], "shy")

    def test_whoever_is_alone_outdoors_is_bitten_but_nobody_dies_of_it(self):
        s, rules = village(7)
        home(s, but=("b1", "b2", "b3"))
        winter(s, rules, minute=30, day=1)                       # half past midnight
        cx, cy = s["center"]
        A, B, C = (s["bots"][k] for k in ("b1", "b2", "b3"))
        for bot, at in ((A, (14, 9)), (B, (-14, 9)), (C, (-14, 10))):
            bot.update(pos=[cx + at[0], cy + at[1]], home=None, health=20.0, hunger=0.0, energy=50.0, task={"kind": "rest", "arg": "", "path": [], "left": 10 ** 7, "wait": 0})
        wolf(s, (15, 9), 1)                                      # beside the one who lies alone
        wolf(s, (-15, 9), 2)                                     # and beside the two who lie together
        events = steps(s, rules, 2)
        self.assertEqual([e["bot"] for e in kinds(events, "bitten")], ["b1"])
        self.assertEqual((int(A["health"]), A["feel"][0], botlib.feeling(A)), (rules["wolves"]["floor"], "shaken", "is shaken: a wolf went for him in the night" if A["sex"] == "he" else "is shaken: a wolf went for her in the night"))
        self.assertEqual((int(B["health"]), int(C["health"])), (20, 20))                              # company keeps them off
        self.assertTrue(s["beasts"]["w1"]["full"])                                                    # it has had enough
        A["health"], s["beasts"]["w1"]["full"], s["beasts"]["w1"]["wait"] = 5.0, False, 0
        A["pos"] = list(s["beasts"]["w1"]["pos"])
        again = steps(s, rules, 1)
        self.assertEqual((len(kinds(again, "bitten")), int(A["health"])), (1, 5))                     # whoever is weaker than that already is not made weaker
        # the fire keeps them off, too
        fire = stands(s, "meeting_place", (14, 5), "h75")
        A.update(pos=[fire["pos"][0], fire["pos"][1] + 2], health=50.0)
        wolf(s, (14, 11), 3)
        self.assertEqual(kinds(steps(s, rules, 12), "bitten"), [])
        self.assertGreaterEqual(A["health"], 50.0)
        self.assertGreater(abs(s["beasts"]["w3"]["pos"][0] - fire["pos"][0]) + abs(s["beasts"]["w3"]["pos"][1] - fire["pos"][1]), rules["wolves"]["fire"])      # it waits outside the light

    def test_whoever_sees_one_runs_for_home(self):
        s, rules = village(7)
        home(s, but=("b1",))
        winter(s, rules, minute=30, day=1)
        cx, cy = s["center"]
        A = s["bots"]["b1"]
        A.update(pos=[cx + 9, cy + 6], home="h70", task={"kind": "gather", "arg": "wood", "path": [[cx + 10, cy + 6]], "left": 5, "wait": 0, "spot": [cx + 10, cy + 6], "got": 0}, pause=3)
        wolf(s, (13, 8))
        events = steps(s, rules, 1)
        self.assertEqual([(e["bot"], e["pos"]) for e in kinds(events, "fled")], [("b1", [cx + 9, cy + 6])])
        self.assertEqual((A["task"]["kind"], A["task"]["reflex"], A["task"]["path"][-1], A["feel"][0], A["pause"]), ("flee", True, s["buildings"]["h70"]["pos"], "afraid", 0))
        self.assertEqual(minds.now(s, "b1"), "running for home: wolves")
        events = steps(s, rules, 40)
        self.assertEqual((A["pos"], kinds(events, "bitten")), (s["buildings"]["h70"]["pos"], []))     # it got there, and is safe under its roof
        self.assertEqual(len(kinds(events, "fled")), 0)                                               # (it runs once, not at every step)
        done = [e for e in steps(s, rules, 60) if e["k"] == "done" and e["bot"] == "b1"]
        self.assertEqual([(e["what"], e["reflex"]) for e in done][:1], [("flee", True)])
        # the stand-in minds stay in while a pack is about, unless hunger drives them out
        A["task"] = None
        opts = {o["id"]: minds.weigh(s, rules, A, o) for o in engine.options(s, rules, "b1")}
        self.assertEqual(max(opts, key=opts.get), "rest")
        self.assertEqual({k for k, v in opts.items() if v > 0}, {"rest"})

    def test_they_raid_a_store_that_no_closed_wall_guards(self):
        s, rules = village(7)
        home(s)
        winter(s, rules, minute=30, day=1)
        store = s["buildings"]["h71"]
        store["goods"]["food"] = 30
        wolf(s, (9, -3), 1)
        wolf(s, (10, -3), 2, wait=4)
        events = steps(s, rules, 60)
        self.assertEqual([(e["building"], e["food"]) for e in kinds(events, "raid")], [("h71", rules["wolves"]["steal"])] * 2)
        self.assertEqual(store["goods"]["food"], 30 - 2 * rules["wolves"]["steal"])
        self.assertTrue(all(q["full"] for q in engine._beasts(s, "wolf")))                             # and off they go
        # behind a closed wall the store is safe: they come as far as the gate
        s2, rules2 = village(7)
        home(s2)
        winter(s2, rules2, minute=30, day=1)
        s2["buildings"]["h71"]["goods"]["food"] = 30
        cx, cy = s2["center"]
        s2["wall"] = {"box": [cx - 7, cy - 7, cx + 7, cy + 7], "parts": [{"kind": "gate", "tiles": [[cx + 7, cy]], "need": {}, "work": 1, "progress": 1, "done": True}], "t": 0, "by": "b1", "closed": True}
        wolf(s2, (12, 0), 1)
        events = steps(s2, rules2, 90)
        self.assertEqual(kinds(events, "raid"), [])
        self.assertEqual(s2["buildings"]["h71"]["goods"]["food"], 30)
        self.assertGreater(s2["beasts"]["w1"]["pos"][0], cx + 7)                                       # outside it stayed

    def test_a_sheep_is_enough_for_the_whole_pack(self):
        s, rules = village(7)
        home(s)
        winter(s, rules, minute=30, day=1)
        s["buildings"]["h71"]["goods"]["food"], s["beasts"] = 0, {}
        pen = stands(s, "pen", (12, 0), "h76")
        for i in range(3):
            sheep(s, None, i + 1, pen="h76")
        wolf(s, (16, 0), 1)
        wolf(s, (17, 0), 2, wait=3)
        events = steps(s, rules, 30)
        self.assertEqual([(e["what"], e["pen"]) for e in kinds(events, "taken")], [("sheep", "h76")])
        self.assertEqual(len(engine._beasts(s, "sheep")), 2)
        self.assertTrue(all(q["full"] for q in engine._beasts(s, "wolf")))
        self.assertEqual(engine._pen_room(s, rules, pen), rules["buildings"]["pen"]["holds"] - 2)

    def test_a_watch_at_a_tower_turns_them_back(self):
        s, rules = village(7)
        home(s, but=("b1",))
        winter(s, rules, minute=30, day=1)
        cx, cy = s["center"]
        A = s["bots"]["b1"]
        A.update(pos=[cx + 4, cy + 4], task=None, home="h70")
        self.assertNotIn("watch", ids(s, rules, "b1"))                                                  # no pack, no watch
        wolf(s, (30, 0), 1)
        wolf(s, (31, 0), 2, wait=2)
        self.assertNotIn("watch", ids(s, rules, "b1"))                                                  # and no tower to keep it at
        s["wall"] = {"box": [cx - 7, cy - 7, cx + 7, cy + 7], "parts": [{"kind": "tower", "tiles": [[cx + 7, cy + 7]], "need": {}, "work": 1, "progress": 1, "done": True}], "t": 0, "by": "b1", "closed": False}
        engine._memo.clear()
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "watch")
        self.assertEqual((opt["group"], opt["text"]), ("watch", "keep watch at the tower: wolves turn back from a town that is watched, and then its sheep and its store are safe and everyone can sleep"))
        self.assertEqual(minds.kind_text("watch", [opt], A), "go and keep watch at the tower, so that the wolves turn back and leave the town's sheep and its store alone")
        told = minds.situation(s, rules, "b1")
        self.assertIn("The howling of wolves has woken the town: 2 of them are about tonight. Whoever is alone outdoors is in danger; a roof, company, the fire and a closed wall keep them off. "
                      "They are after the sheep and the food in the store: only someone keeping watch at the tower would turn them back.", told)
        self.assertTrue(told.endswith("It is dark."), told[-80:])                                       # (nobody is told to sleep through it)
        self.assertGreater(minds.weigh(s, rules, A, opt), 60)
        events = engine.command(s, rules, {"bot": "b1", "intent": "watch"})
        self.assertEqual(minds.now(s, "b1"), "off to the tower, to keep watch")
        for _ in range(40):
            events += engine.step(s, rules)
            if kinds(events, "wolves"):
                break
        turned = kinds(events, "wolves")[0]
        self.assertEqual((turned["what"], turned["bot"], turned["n"]), ("turned", "b1", 2))
        self.assertEqual(minds.now(s, "b1"), "keeping watch at the tower")
        self.assertTrue(all(q["full"] for q in engine._beasts(s, "wolf")))
        self.assertIn("Wolves were about tonight; they are slinking off again.", minds.situation(s, rules, "b2"))
        self.assertNotIn("watch", ids(s, rules, "b2"))                                                  # one is enough
        events = steps(s, rules, 200)
        self.assertEqual([e["what"] for e in kinds(events, "wolves")], ["gone"])
        self.assertEqual([e["what"] for e in events if e["k"] == "done" and e["bot"] == "b1"], ["watch"])      # and then the watch is over
        self.assertEqual(kinds(events, "bitten"), [])
        told = minds.lately(events, s, "b1")
        self.assertIn("kept watch at the tower", told)


class Flocks(unittest.TestCase):
    def test_a_land_has_wild_sheep_on_its_far_meadows(self):
        s, rules = world(7)
        flock = engine._beasts(s, "sheep")
        rule = rules["flocks"]
        self.assertTrue(rule["sheep"][0] <= len(flock) <= rule["flocks"] * rule["sheep"][1], len(flock))
        self.assertIn("sheep", s["seeded"])
        w = s["size"][0]
        _, _, far = engine._land(s, rules)
        for q in flock:
            self.assertEqual((q["pen"], s["rows"][q["pos"][1]][q["pos"][0]]), ("", "."))
            self.assertTrue(rule["near"][0] <= far[q["flock"][1] * w + q["flock"][0]] <= rule["near"][1])
        engine._memo.clear()
        again = engine.new_world(7, rules)
        self.assertEqual(again["beasts"], s["beasts"])                                                 # the same land, the same sheep
        self.assertEqual(sorted(q["kind"] for q in server.frame(s, rules)["beasts"]), ["sheep"] * len(flock))
        # they graze, never far from where their flock does
        start = {q["id"]: list(q["pos"]) for q in flock}
        for b in s["bots"].values():
            b["task"] = {"kind": "rest", "arg": "", "path": [], "left": 10 ** 7, "wait": 0}
        steps(s, rules, 600)
        self.assertTrue(any(q["pos"] != start[q["id"]] for q in flock))
        self.assertTrue(all(abs(q["pos"][0] - q["flock"][0]) + abs(q["pos"][1] - q["flock"][1]) <= rule["graze"] for q in flock))
        no = still()
        del no["flocks"]
        engine._memo.clear()
        self.assertEqual(engine.new_world(7, no).get("beasts"), None)                                  # (a world that knows no flocks has none)

    def test_a_pen_and_the_wild_sheep_herded_home(self):
        s, rules = village(7, wood=40)
        s["beasts"] = {}
        A = s["bots"]["b1"]
        A["pack"] = {"wood": 5}
        self.assertNotIn("build:pen", ids(s, rules, "b1"))                                             # it takes a weaver first
        stands(s, "weaver", (-3, 4), "h73")
        self.assertNotIn("build:pen", ids(s, rules, "b1"))                                             # and sheep on the land
        cx, cy = s["center"]
        for i in range(4):
            sheep(s, (20, i % 2), i + 1)["flock"] = [cx + 20, cy]
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "build:pen")
        self.assertIn("a pen for sheep, to herd the wild ones into: they give wool, wool becomes cloth, and in spring there are lambs", opt["text"])
        self.assertGreater(minds._wanted(s, rules)["pen"], 5)
        pen = stands(s, "pen", (5, 4), "h76")
        self.assertIn("a pen that stands empty (4 wild sheep graze on the far meadows)", minds.town_facts(s, rules))
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "herd:h76")
        self.assertEqual((opt["group"], opt["spot"], opt["brief"]), ("work", [cx + 20, cy], "herd the wild sheep home to the pen"))
        self.assertIn("they give wool for cloth, and in spring there are lambs", opt["text"])
        self.assertGreater(minds.weigh(s, rules, A, opt), 40)
        engine.command(s, rules, {"bot": "b1", "intent": "herd:h76"})
        self.assertEqual(minds.now(s, "b1"), "off to herd the wild sheep home")
        self.assertNotIn("herd:h76", ids(s, rules, "b2"))                                              # one herder at a time
        events = []
        for _ in range(400):
            events += engine.step(s, rules)
            if any(q.get("with") for q in engine._beasts(s, "sheep")):
                break
        self.assertEqual(sorted(q.get("with") for q in engine._beasts(s, "sheep")), ["b1"] * 4)        # they come along
        self.assertEqual(minds.now(s, "b1"), "driving the sheep home to the pen")
        steps(s, rules, 3)
        self.assertTrue(all(abs(q["pos"][0] - A["pos"][0]) + abs(q["pos"][1] - A["pos"][1]) <= 1 for q in engine._beasts(s, "sheep")))      # at its heels
        self.assertTrue(server.frame(s, rules)["beasts"][0]["led"], "b1")
        for _ in range(400):
            events += engine.step(s, rules)
            if kinds(events, "herded"):
                break
        self.assertEqual([(e["bot"], e["n"], e["building"]) for e in kinds(events, "herded")], [("b1", 4, "h76")])
        self.assertEqual([(q["pen"], q["pos"], q.get("with")) for q in engine._beasts(s, "sheep")], [("h76", pen["pos"], None)] * 4)
        self.assertEqual((engine._pen_room(s, rules, pen), engine._pen_room(s, rules, pen, herd=True), A["skill"]["herd"]), (2, 0, 4))
        self.assertIn("a pen with 4 sheep", minds.town_facts(s, rules))
        self.assertIn("herded 4 wild sheep home to the pen", minds.lately(events, s, "b1"))
        self.assertNotIn("herd:h76", ids(s, rules, "b1"))                                              # none are left out there
        card = story.building(_Rec(rules), s, rules, "h76")
        self.assertEqual((card["sheep"], card["woolly"], card["wild"], card["holds"], card["room"]), (4, 4, 0, 6, 0))            # they came with their wool
        self.assertEqual([(q["pen"], q["wool"]) for q in server.frame(s, rules)["beasts"]], [("h76", 1)] * 4)

    def test_herders_leave_room_for_the_lambs_and_a_full_pen_asks_for_another(self):
        s, rules = village(7, wood=40)
        s["beasts"] = {}
        stands(s, "weaver", (-3, 4), "h73")
        pen = stands(s, "pen", (5, 4), "h76")
        cx, cy = s["center"]
        for i in range(3):
            sheep(s, None, i + 1, pen="h76")
        for i in range(4):
            sheep(s, (20, i % 2), i + 4)["flock"] = [cx + 20, cy]
        self.assertEqual((rules["flocks"]["spare"], engine._pen_room(s, rules, pen), engine._pen_room(s, rules, pen, herd=True)), (2, 3, 1))
        engine.command(s, rules, {"bot": "b1", "intent": "herd:h76"})
        events = []
        for _ in range(900):
            events += engine.step(s, rules)
            if kinds(events, "herded"):
                break
        self.assertEqual([e["n"] for e in kinds(events, "herded")], [1])                               # one of the four comes along: two places stay free
        self.assertEqual(sum(1 for q in engine._beasts(s, "sheep") if q["pen"]), 4)
        self.assertNotIn("herd:h76", ids(s, rules, "b2"))                                              # and nobody goes for the other three
        card = story.building(_Rec(rules), s, rules, "h76")
        self.assertEqual((card["sheep"], card["wild"], card["room"]), (4, 3, 0))
        # in spring the lambs fill it
        home(s)
        to(s, rules, 0, day=rules["season_days"] * len(rules["seasons"]))
        self.assertEqual([e["n"] for e in kinds(steps(s, rules, 2), "lambs")], [2])
        self.assertEqual(engine._pen_room(s, rules, pen), 0)
        # a town of this size has use for one pen; a bigger one starts another once the first is full, and not before
        s["bots"]["b1"].update(task=None, pack={"wood": 12})
        self.assertEqual((engine._most(s, rules, "pen"), "build:pen" in ids(s, rules, "b1")), (1, False))
        rules["buildings"]["pen"]["most"] = [2, 0]
        engine._memo.clear()
        self.assertIn("build:pen", ids(s, rules, "b1"))
        self.assertGreater(minds._wanted(s, rules)["pen"], 5)
        del s["beasts"]["s1"]                                                                          # (room in the first)
        engine._memo.clear()
        self.assertNotIn("build:pen", ids(s, rules, "b1"))

    def test_a_small_town_can_have_a_pen_too(self):
        s, rules = village(7, wood=40)
        for k in sorted(s["bots"], key=lambda k: int(k[1:]))[4:]:
            del s["bots"][k]
        s["beasts"] = {}
        stands(s, "weaver", (-3, 4), "h73")
        sheep(s, (20, 0), 1)
        s["bots"]["b1"].update(task=None, pack={"wood": 12})
        engine._memo.clear()
        self.assertEqual((len(s["bots"]), engine._most(s, rules, "pen")), (4, 1))
        self.assertIn("build:pen", ids(s, rules, "b1"))

    def test_a_herder_who_is_called_away_leaves_them_where_they_are(self):
        s, rules = village(7)
        s["beasts"] = {}
        stands(s, "weaver", (-3, 4), "h73")
        stands(s, "pen", (5, 4), "h76")
        cx, cy = s["center"]
        for i in range(3):
            sheep(s, (18, 0), i + 1)
        engine.command(s, rules, {"bot": "b1", "intent": "herd:h76"})
        for _ in range(400):
            engine.step(s, rules)
            if any(q.get("with") for q in engine._beasts(s, "sheep")):
                break
        steps(s, rules, 6)
        s["bots"]["b1"]["task"] = None                                                                  # something came between
        steps(s, rules, 1)
        here = list(s["beasts"]["s1"]["pos"])
        self.assertLessEqual(abs(here[0] - s["bots"]["b1"]["pos"][0]) + abs(here[1] - s["bots"]["b1"]["pos"][1]), 1)
        self.assertEqual([(q.get("with"), q["flock"], q["pen"]) for q in engine._beasts(s, "sheep")], [(None, here, "")] * 3)
        opt = next(o for o in engine.options(s, rules, "b2") if o["id"] == "herd:h76")
        self.assertEqual(opt["spot"], here)                                                             # whoever goes for them next finds them there

    def test_wool_is_shorn_and_woven_into_cloth(self):
        s, rules = village(7, reeds=0)
        s["beasts"] = {}
        weaver = stands(s, "weaver", (-3, 4), "h73")
        stands(s, "pen", (5, 4), "h76")
        t = s["tick"]
        for i in range(3):
            sheep(s, None, i + 1, pen="h76", wool=t - 1 if i < 2 else t + 5000)
        A = s["bots"]["b1"]
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "shear:h76")
        self.assertEqual((opt["group"], opt["text"]), ("work", "shear the sheep in the pen (2 have wool): wool becomes cloth at the weaver's, quicker than reeds do"))
        events = do(s, rules, "b1", "shear:h76")
        self.assertEqual([(e["bot"], e["n"]) for e in kinds(events, "sheared")], [("b1", 2)])
        self.assertEqual((A["pack"].get("wool"), A["skill"]["herd"]), (2, 1))
        self.assertNotIn("shear:h76", ids(s, rules, "b1"))                                             # until it has grown again
        self.assertTrue(all(q["wool"] > s["tick"] for q in engine._beasts(s, "sheep")))
        self.assertTrue(all(0 <= q["wool"] < 0.2 for q in server.frame(s, rules)["beasts"][:2]))
        # wool becomes cloth at the weaver's, in half the time reeds take, when someone has use for cloth
        opt = next((o for o in engine.options(s, rules, "b1") if o["id"] == "make:cloth:wool"), None)
        self.assertIsNotNone(opt, ids(s, rules, "b1"))
        self.assertEqual((opt["group"], opt["place"]), ("make", "h73"))
        self.assertIn("weave cloth at the weaver from 2 wool", opt["text"])
        self.assertNotIn("make:cloth", ids(s, rules, "b1"))                                            # (there are no reeds)
        A["pos"] = list(weaver["pos"])
        events = engine.command(s, rules, {"bot": "b1", "intent": "make:cloth:wool"})
        self.assertEqual(A["task"]["left"], max(1, round(rules["make"]["cloth"]["time"] // 2 / engine.pace(s, rules, A, rules["make"]["cloth"].get("skill", "")))))
        events += steps(s, rules, A["task"]["left"] + 2)
        made = kinds(events, "made")[0]
        self.assertEqual((made["what"], made["n"], A["pack"].get("wool", 0), A["pack"].get("cloth", 0) + s["buildings"]["h71"]["goods"].get("cloth", 0)),
                         ("cloth", rules["make"]["cloth"]["gives"], 0, rules["make"]["cloth"]["gives"]))
        self.assertIn("made cloth", minds.lately(events, s, "b1"))

    def test_lambs_on_the_first_day_of_spring(self):
        s, rules = village(7)
        s["beasts"] = {}
        pen = stands(s, "pen", (5, 4), "h76")
        for i in range(5):
            sheep(s, None, i + 1, pen="h76")
        home(s)
        year = rules["season_days"] * len(rules["seasons"])
        to(s, rules, 0, day=year)                                                                       # midnight before the first day of the second spring
        events = steps(s, rules, 2)
        self.assertEqual([(e["n"], e["building"]) for e in kinds(events, "lambs")], [(1, "h76")])        # two of five would be born; the pen has room for one
        flock = engine._beasts(s, "sheep")
        self.assertEqual((len(flock), [q["id"] for q in flock if q.get("lamb")], engine._pen_room(s, rules, pen)), (6, ["s6"], 0))
        self.assertEqual([q["lamb"] for q in server.frame(s, rules)["beasts"]], [False] * 5 + [True])
        self.assertEqual(kinds(steps(s, rules, rules["day"]), "lambs"), [])                             # once a year


class _Rec:
    """A record with nothing in it, for what only reads the rules and a few events."""
    def __init__(self, rules):
        self._rules = rules
        self.lock = __import__("threading").Lock()

    def rules(self):
        return self._rules

    def events(self, *a, **k):
        return []


def trading(seed=7, **goods):
    """A village the trader comes to: a store with goods, a meeting place, and beds to spare."""
    s, rules = village(seed, **goods)
    s["beasts"] = {}
    stands(s, "meeting_place", (0, 4), "h74")
    stands(s, "shelter", (-6, 0), "h78")
    stands(s, "shelter", (-9, 0), "h79")
    home(s)
    for i, b in enumerate(s["bots"][k] for k in sorted(s["bots"], key=lambda k: int(k[1:]))):
        b["home"] = ("h70", "h78", "h79")[i // 4]                # four to a shelter: two beds are free in the third
        b["pos"] = list(s["buildings"][b["home"]]["pos"])
    return s, rules


def arrived(s, rules, most=400):
    """Time passes until the guest who is on the way stands where it was going; returns it."""
    g = next(iter(s["guests"].values()))
    for _ in range(most):
        if g["here"]:
            break
        engine.step(s, rules)
    return g


class Trader(unittest.TestCase):
    def test_the_trader_comes_every_few_days_swaps_and_goes_on(self):
        s, rules = trading(7, wood=80, stone=20)
        rule = rules["trader"]
        kiln = stands(s, "kiln", (6, 4), "h77", done=False, progress=0.0, need={"stone": 0, "clay": 12})      # the town has use for clay
        to(s, rules, rule["at"], day=rule["every"] - 2)
        self.assertEqual(kinds(steps(s, rules, 3), "guest"), [])                                        # not today
        to(s, rules, rule["at"], day=rule["every"] - 1)
        came = kinds(steps(s, rules, 2), "guest")
        self.assertEqual([(e["what"], e["kind"], e["again"]) for e in came], [("came", "trader", False)])
        gid = came[0]["bot"]
        g = s["guests"][gid]
        w, h = s["size"]
        self.assertTrue(came[0]["pos"][0] in (0, w - 1) or came[0]["pos"][1] in (0, h - 1))
        self.assertEqual((g["guest"], g["name"], g["here"], len(g["news"]), gid in s["bots"]), ("trader", came[0]["name"], False, 2, False))
        self.assertTrue(all(n in botlib.NEWS for n in g["news"]))
        shown = server.frame(s, rules)["guests"]
        self.assertEqual([(x["id"], x["guest"], x["here"], x["moving"], x["task"]) for x in shown], [(gid, "trader", False, True, "visit")])
        self.assertEqual(len(server.frame(s, rules)["bots"]), 10)                                       # a guest is nobody's neighbour
        events = []
        for _ in range(300):
            events += engine.step(s, rules)
            if kinds(events, "trade"):
                break
        trade = kinds(events, "trade")[0]
        self.assertEqual((trade["took"], trade["gave"], trade["building"], trade["name"]), ({"wood": rule["takes"]}, {"clay": rule["gives"]}, "h71", g["name"]))
        goods = s["buildings"]["h71"]["goods"]
        self.assertEqual((goods["wood"], goods["clay"]), (80 - rule["takes"], rule["gives"]))
        store = s["buildings"]["h71"]["pos"]
        self.assertEqual((g["here"], abs(g["pos"][0] - store[0]) + abs(g["pos"][1] - store[1])), (True, 1))      # it stands at the store
        self.assertIn(f"A trader, {g['name']}, is in the town today and knows what goes on elsewhere.", minds.situation(s, rules, "b1"))
        self.assertGreater(len([k for k, v in s["trails"].items() if v]), 20)                           # where it walked, a trail begins to wear in
        left = []
        for _ in range(rule["stay"] + 400):
            left += engine.step(s, rules)
            if kinds(left, "guest"):
                break
        self.assertEqual([(e["what"], e["kind"], e["bot"]) for e in kinds(left, "guest")], [("left", "trader", gid)])
        self.assertEqual((s["guests"], s["away"][gid]["name"], s["away"][gid]["visits"], engine.names(s)[gid]), ({}, g["name"], 1, g["name"]))
        self.assertNotIn("guests", server.frame(s, rules))
        self.assertEqual(server.bot_card(s, rules, gid)["away"]["guest"], "trader")
        # five days on it is the same one again, along the way it knows, with other news
        first, den = list(g["news"]), list(g["den"])
        to(s, rules, rule["at"], day=2 * rule["every"] - 1)
        again = kinds(steps(s, rules, 2), "guest")
        self.assertEqual([(e["what"], e["bot"], e["name"], e["again"], e["pos"]) for e in again], [("came", gid, g["name"], True, den)])
        self.assertEqual((s["guests"][gid]["visits"], set(s["guests"][gid]["news"]) & set(first), s["away"]), (2, set(), {}))

    def test_a_town_with_nothing_to_spare_or_nothing_it_lacks_is_told_the_news_all_the_same(self):
        s, rules = trading(7, wood=20)                                                                  # nothing to spare
        rule = rules["trader"]
        to(s, rules, rule["at"], day=rule["every"] - 1)
        events = steps(s, rules, 2)
        g = arrived(s, rules)
        self.assertEqual((len(kinds(events, "guest")), g["here"], "swap" in g, s["buildings"]["h71"]["goods"].get("wood")), (1, True, False, 20))
        self.assertEqual(kinds(steps(s, rules, 30), "trade"), [])
        s, rules = trading(7, wood=90)                                                                  # plenty of wood, and a weaver it could build if it had reeds
        to(s, rules, rule["at"], day=rule["every"] - 1)
        trade = kinds(steps(s, rules, 200), "trade")
        self.assertEqual([(e["took"], e["gave"]) for e in trade], [({"wood": 12}, {"reeds": 6})])
        # a store that is low on food is left some
        s, rules = trading(7, wood=90)
        s["buildings"]["h71"]["goods"].update(food=5, reeds=99, clay=99, ore=99, cloth=99, bricks=99, iron=99)      # (and nothing else it lacks)
        to(s, rules, rules["trader"]["at"], day=rules["trader"]["every"] - 1)
        trade = kinds(steps(s, rules, 200), "trade")
        self.assertEqual([(e["took"], e["gave"]) for e in trade], [({"reeds": 12}, {"food": 6})])
        # no store, or still a camp: nobody comes
        for change in (lambda s: s["buildings"].pop("h71"), lambda s: s.update(age=0)):
            s, rules = trading(7, wood=90)
            change(s)
            to(s, rules, rules["trader"]["at"], day=rules["trader"]["every"] - 1)
            self.assertEqual(kinds(steps(s, rules, 3), "guest"), [])

    def test_whoever_talks_with_the_trader_hears_what_goes_on_elsewhere(self):
        s, rules = trading(7, wood=20)
        to(s, rules, rules["trader"]["at"], day=rules["trader"]["every"] - 1)
        steps(s, rules, 2)
        g = arrived(s, rules)
        gid = g["id"]
        A, B = s["bots"]["b1"], s["bots"]["b2"]
        for bot in (A, B):
            bot.update(task=None, pos=[g["pos"][0] + 2, g["pos"][1] + 1], energy=90.0)
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == f"talk:{gid}")
        self.assertEqual(opt["text"], f"go and talk with {g['name']}, a trader who is passing through and knows what goes on elsewhere, 3 steps away")
        self.assertEqual([o for o in ids(s, rules, "b1") if o.endswith(gid) and not o.startswith("talk:")], [])        # nobody raises a child with a guest
        news = engine.news_of(g)
        events = do(s, rules, "b1", f"talk:{gid}")
        greet = kinds(events, "greet")[0]
        self.assertEqual((greet["a"], greet["b"], greet["guest"], greet["told"]), ("b1", gid, "trader", news))
        self.assertEqual(([e.get("guest") for e in kinds(events, "meet")], A["heard"][0], A["heard"][2], g["told"]), (["trader"], news, g["name"], ["b1"]))
        self.assertGreater(A["bonds"][gid]["k"], 0)
        self.assertIn(f"talked with {g['name']}, the trader", minds.lately(events, s, "b1"))
        self.assertNotEqual(engine.news_of(g), news)                                                    # whoever comes next hears something else
        # while someone is on the way over for a word, it does not leave
        g["until"] = s["tick"]
        engine.command(s, rules, {"bot": "b2", "intent": f"talk:{gid}"})
        steps(s, rules, 2)
        self.assertFalse(g.get("leaving"))
        # and what the trader told is in the card
        card = server.bot_card(s, rules, "b1")
        self.assertEqual((card["heard"][0], card["guest"]), (news, ""))
        self.assertEqual((server.bot_card(s, rules, gid)["guest"], server.bot_card(s, rules, gid)["visits"]), ("trader", 1))


def waiting(seed=7, **rule):
    """A village with a stranger who has come and waits by the fire: returns (state, rules, the stranger)."""
    s, rules = trading(seed, wood=20)
    rules["strangers"].update(rule)
    at, every = rules["strangers"]["at"], rules["strangers"]["every"]
    to(s, rules, at, day=every - 1)
    came = kinds(steps(s, rules, 2), "guest")
    assert [(e["what"], e["kind"]) for e in came] == [("came", "stranger")], came
    return s, rules, arrived(s, rules)


def assembled(s, rules):
    """The bell rings that evening and everyone goes: returns what happens until the assembly has opened."""
    to(s, rules, rules["assembly"]["at"])
    for o in s["bots"].values():
        o.update(task=None, hunger=10.0, energy=90.0, pos=[s["center"][0] + 1, s["center"][1] + 2])
    events = engine.step(s, rules)
    for b in sorted(s["bots"]):
        engine.command(s, rules, {"bot": b, "intent": "attend"})
    for _ in range(140):
        events += engine.step(s, rules)
        if kinds(events, "assembly"):
            break
    return events


class Strangers(unittest.TestCase):
    def test_a_stranger_comes_and_waits_by_the_fire(self):
        s, rules, g = waiting()
        fire = s["buildings"]["h74"]["pos"]
        self.assertEqual((g["guest"], g["here"], abs(g["pos"][0] - fire[0]) + abs(g["pos"][1] - fire[1])), ("stranger", True, 1))
        self.assertIn(g["past"], botlib.PASTS)
        (work, n), = g["skill"].items()
        self.assertTrue(work in rules["skills"]["trades"] and 40 <= n <= 130)
        past = engine.past_of(s, rules, g)
        p = botlib.pro(g)
        self.assertTrue(past.startswith(botlib.fill(g["past"], g)[:1].upper()) and past.endswith(f" {p['He']} is a {engine.level(rules, g, work)[1]} {rules['skills']['trades'][work]}."), past)
        self.assertEqual(botlib.stage(g, s["tick"], rules), "adult")
        self.assertIn(f"A stranger, {g['name']}, has come to the town and waits by the fire to ask at the assembly whether {p['he']} may stay.", minds.situation(s, rules, "b1"))
        A = s["bots"]["b1"]
        A.update(task=None, pos=[g["pos"][0] + 1, g["pos"][1] + 1], energy=90.0)
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == f"talk:{g['id']}")
        self.assertIn(f"{g['name']}, a stranger who has come to ask whether {p['he']} may stay", opt["text"])
        greet = kinds(do(s, rules, "b1", f"talk:{g['id']}"), "greet")[0]
        self.assertEqual((greet["guest"], greet["told"]), ("stranger", past))
        card = server.bot_card(s, rules, g["id"])
        self.assertEqual((card["guest"], card["past"], card["dream_far"], card["home"]), ("stranger", past, None, None))
        # no free bed, no stranger; and none in a camp
        for change in (lambda s: s["buildings"].pop("h79") and s["bots"]["b9"].update(home=None) or s["bots"]["b10"].update(home=None), lambda s: s.update(age=0)):
            s2, rules2 = trading(7, wood=20)
            change(s2)
            to(s2, rules2, rules2["strangers"]["at"], day=rules2["strangers"]["every"] - 1)
            self.assertEqual(kinds(steps(s2, rules2, 3), "guest"), [])

    def test_a_stranger_whose_hour_finds_the_trader_there_comes_when_the_trader_has_gone(self):
        s, rules = trading(7, wood=20)
        rules["strangers"]["every"] = rules["trader"]["every"]       # both on the same day
        rules["trader"]["stay"] = 330                                # and the trader is still there at two
        to(s, rules, rules["trader"]["at"], day=rules["trader"]["every"] - 1)
        events = steps(s, rules, 700)
        guests = [(e["what"], e["kind"], e["t"] % rules["day"]) for e in kinds(events, "guest")]
        self.assertEqual([g[:2] for g in guests], [("came", "trader"), ("left", "trader"), ("came", "stranger")])
        self.assertTrue(guests[1][2] > rules["strangers"]["at"] and guests[2][2] == guests[1][2] + 1, guests)       # the minute after the trader was gone
        self.assertEqual(s["came"], {"trader": rules["trader"]["every"] - 1, "stranger": rules["trader"]["every"] - 1})
        self.assertEqual(kinds(steps(s, rules, 30), "guest"), [])     # once a day

    def test_the_assembly_answers_and_the_stranger_lives_there_from_then_on(self):
        s, rules, g = waiting(welcome=5.0)                       # a town that takes everyone in
        gid = g["id"]
        opened = kinds(assembled(s, rules), "assembly")[0]
        self.assertEqual((opened["stranger"]["bot"], opened["stranger"]["name"], opened["stranger"]["past"]), (gid, g["name"], engine.past_of(s, rules, g)))
        self.assertNotIn("dispute", opened)
        meet = s["assembly"]
        self.assertEqual(meet["stranger"], gid)
        mind = minds.Scripted(3)
        self.assertEqual([c for c in mind.pending(s, rules) if "admit" in c], [])                        # not at once: first it is heard
        steps(s, rules, minds.ADMIT_AFTER)
        cmds = [c for c in mind.pending(s, rules) if "admit" in c]
        self.assertEqual((cmds[0]["admit"], len(cmds[0]["yes"]), cmds[0]["no"]), (gid, 10, []))
        events = engine.command(s, rules, cmds[0])
        joined = kinds(events, "joined")[0]
        self.assertEqual((joined["bot"], joined["name"], joined["yes"], joined["no"], len(joined["for"])), (gid, g["name"], 10, 0, 10))
        new = s["bots"][gid]
        self.assertEqual((new["came"], new["home"], new["task"], new["feel"][0], "guest" in new, s["guests"]), (s["tick"], "h79", None, "welcome", False, {}))
        self.assertEqual(len(s["bots"]), 11)
        self.assertGreater(s["bots"]["b1"]["bonds"][gid]["l"], 0)
        self.assertEqual((meet["custom"]["text"], meet["custom"]["kept"], sum(meet["votes"].values()), meet["stranger"]), (f"{g['name']} may stay and live with us.", True, 10, ""))
        shown = server.frame(s, rules)
        self.assertEqual((shown["meet"]["custom"]["kept"], len(shown["bots"]), "guests" in shown), (True, 11, False))
        self.assertEqual([c for c in mind.pending(s, rules) if "admit" in c], [])                        # answered once
        self.assertIn(f"{g['name']} came to the town as a stranger on day {new['came'] // rules['day'] + 1}, and was taken in. {engine.past_of(s, rules, new)}", minds.situation(s, rules, gid))
        self.assertIn("is glad and a little shy: the town has taken", botlib.feeling(new))
        over = steps(s, rules, 60)
        self.assertEqual(len(kinds(over, "dispersed")), 1)
        self.assertEqual(kinds(over, "joined") + kinds(over, "turned"), [])
        self.assertTrue(any(o["id"] == "rest" for o in engine.options(s, rules, gid)))                  # it chooses like anyone now
        self.assertEqual(server.bot_card(s, rules, gid)["came"], new["came"])

    def test_a_town_that_says_no_and_a_town_that_says_nothing(self):
        s, rules, g = waiting(welcome=-5.0)                      # a town that wants nobody
        gid = g["id"]
        assembled(s, rules)
        events = []
        for _ in range(200):                                     # nobody answers in words: when they go home they have answered by who they are
            events += engine.step(s, rules)
            if kinds(events, "dispersed"):
                break
        turned = kinds(events, "turned")[0]
        self.assertEqual((turned["bot"], turned["yes"], turned["no"], turned.get("unasked")), (gid, 0, 10, None))
        self.assertTrue(g["leaving"] and gid in s["guests"])
        left = []
        for _ in range(400):
            left += engine.step(s, rules)
            if kinds(left, "guest"):
                break
        self.assertEqual([(e["what"], e["kind"]) for e in kinds(left, "guest")], [("left", "stranger")])
        self.assertEqual((gid in s["bots"], s["guests"], s["away"][gid]["name"], "traits" in s["away"][gid]), (False, {}, g["name"], False))
        self.assertEqual(server.bot_card(s, rules, gid)["away"]["guest"], "stranger")
        # and one whom no assembly hears walks on after two days
        s, rules, g = waiting()
        rules["assembly"]["least"] = 99                          # (no bell in this town)
        events = steps(s, rules, rules["strangers"]["days"] * rules["day"] + 5)
        turned = kinds(events, "turned")
        self.assertEqual([(e["bot"], e["unasked"], e["yes"], e["no"]) for e in turned], [(g["id"], True, 0, 0)])
        self.assertTrue(g["leaving"])


class Words(WithThoughts):
    """With the Tiiny's words: a talk with the trader, a stranger's plea, what the town calls out, and the count."""
    def held(self, town, ticks=320, until="dispersed"):
        out = []
        for _ in range(ticks):
            out += town.turn()
            if kinds(out, until):
                break
        return out

    def test_a_talk_with_the_trader_is_about_what_goes_on_elsewhere(self):
        def arrange(state):
            rules = host.RULES
            flat(state, rules)
            state["age"], state["beasts"] = 1, {}
            stands(state, "shelter", (-3, 0), "h70")
            stands(state, "store", (0, -3), "h71")["goods"].update(food=60, wood=20)
            for o in state["bots"].values():
                o.update(hunger=5.0, energy=90.0, home="h70")
            state["tick"] = (rules["trader"]["every"] - 1) * rules["day"] + rules["trader"]["at"] - 1
        self.fake.lean = {"sleep": 400, "company": 0.01}
        town = self.town(arrange=arrange)
        s, rules = town.state, town.rules
        for _ in range(200):
            town.turn()
            if s.get("guests") and next(iter(s["guests"].values()))["here"]:
                break
        gid, g = next(iter(s["guests"].items()))
        news = engine.news_of(g)
        A = s["bots"]["b1"]
        A.update(task=None, pos=[g["pos"][0] + 1, g["pos"][1] + 1])
        events = town.apply([{"bot": "b1", "intent": f"talk:{gid}"}])
        for _ in range(90):
            events += town.turn()
            if kinds(events, "bond") and kinds(events, "meet"):
                break
        said = [(e["bot"], e["to"], e["text"]) for e in kinds(events, "say") if gid in (e["bot"], e["to"])]
        self.assertEqual(said, [("b1", gid, f"What goes on elsewhere, {g['name']}?"), (gid, "b1", "More than I can carry. I will tell you what I saw on the way.")])
        self.assertEqual(kinds(events, "say")[0]["topic"] if kinds(events, "say")[0]["bot"] == "b1" else "", "news from elsewhere")
        asked = [c["messages"][-1]["content"] for c in self.chats() if "is a trader who goes from town to town" in c["messages"][-1]["content"]][0]
        p = botlib.pro(g)
        self.assertIn(f"{g['name']} is a trader who goes from town to town with {p['his']} packs, and has stopped in {s['name']} today. {A['name']} has walked over to ask what goes on elsewhere, "
                      f"and knows nothing of it yet: {A['name']}'s first line only asks. Then {g['name']} tells what {p['he']} saw on the way: {news}.", asked)
        self.assertIn(f"{A['name']} lives in the town. {g['name']} does not: {p['he']} is a trader who is passing through and knows what goes on elsewhere.", asked)
        self.assertEqual(A["heard"][0], news)
        # what the trader told is something to tell a neighbour, for a day or two
        B = s["bots"]["b2"]
        topics = self.thoughts._topics(s, rules, A, B)
        tell = f"{A['name']} has heard from {g['name']}, the trader, that {news}. {A['name']} tells {B['name']} about it."
        self.assertIn((16, "news from elsewhere", tell, 3), topics)                               # it is what is on its mind, until it has told someone
        told = [t[2] for t in topics if t[1] == "news"]
        self.assertTrue(told, topics)
        self.assertEqual(self.thoughts._who_is(f"{g['name']}, the trader, took 12 wood", (A["name"], B["name"])), f" ({g['name']} is a {g['sex']}.)")     # the writer is told who that is
        A.update(task=None, pos=[B["pos"][0] + 1, B["pos"][1]])
        B["task"] = None
        self.thoughts._pick = lambda cands, x, y, skip=(): next(c for c in cands if c[1] == "news from elsewhere")[1:]
        events = town.apply([{"bot": "b1", "intent": "talk:b2"}])
        for _ in range(60):
            events += town.turn()
            if kinds(events, "meet"):
                break
        self.assertEqual([e["topic"] for e in kinds(events, "say") if e.get("topic")], ["news from elsewhere"])
        self.assertIn((5, "news from elsewhere", f"{A['name']} has heard from {g['name']}, the trader, that {news}. {A['name']} tells {s['bots']['b3']['name']} about it.", 3),
                      self.thoughts._topics(s, rules, A, s["bots"]["b3"]))                        # told once, it is one thing among others
        cards = [c for c in story.cards(town.record, 0, s["tick"]) if c["kind"] == "guest"]
        self.assertEqual([(c["who"], c["name"], c["bot"]) for c in cards], [("trader", g["name"], gid)])
        facts = self.thoughts._day_facts(s, rules, s["tick"] // rules["day"], engine.names(s))
        self.assertIn(f"{g['name']}, the trader, came to the town.", facts)

    def test_a_stranger_asks_the_town_and_the_town_answers(self):
        def arrange(state):
            rules = host.RULES
            flat(state, rules)
            state["age"], state["beasts"] = 1, {}
            stands(state, "shelter", (-3, 0), "h70")
            stands(state, "shelter", (-6, 0), "h78")
            stands(state, "shelter", (-9, 0), "h79")
            stands(state, "store", (0, -3), "h71")["goods"].update(food=60, wood=20)
            stands(state, "meeting_place", (0, 4), "h74")
            for i, o in enumerate(state["bots"].values()):
                o.update(hunger=5.0, energy=90.0, home=("h70", "h78", "h79")[i // 4])
            state["tick"] = (rules["strangers"]["every"] - 1) * rules["day"] + rules["strangers"]["at"] - 1
        self.fake.lean = {"attend": 400, "sleep": 3, "company": 0.01}
        self.fake.yes = 0.95
        town = self.town(arrange=arrange)
        s, rules = town.state, town.rules
        events = self.held(town, ticks=420, until="dispersed")
        came = kinds(events, "guest")[0]
        gid, name = came["bot"], came["name"]
        opened = kinds(events, "assembly")[0]
        self.assertEqual(opened["stranger"]["bot"], gid)
        loud = [(e["bot"], e["text"]) for e in kinds(events, "say") if e.get("to") == "all"]
        self.assertEqual(loud[0], (gid, "I have walked a long way, and I am good with my hands. Let me stay, and I will work beside you."))       # its own words first
        self.assertTrue(2 <= len(loud) - 1 <= 4 and all(b in s["bots"] and b != gid for b, _ in loud[1:]), loud)                          # then a few of the town
        joined = kinds(events, "joined")[0]
        self.assertEqual((joined["bot"], joined["yes"] > joined["no"], joined["yes"] + joined["no"]), (gid, True, len(opened["there"])))
        self.assertEqual(joined["model"], CHAT.split("/")[-1])
        new = s["bots"][gid]
        self.assertEqual((new["name"], new["came"] is not None, new["home"]), (name, True, "h79"))
        plea = [c["messages"][-1]["content"] for c in self.chats() if "steps forward to ask whether" in c["messages"][-1]["content"]][0]
        p = botlib.pro(new)
        self.assertIn(f"{name} is a stranger here: {p['he']} came to {s['name']} today. {engine.past_of(s, rules, new)} Now the whole town stands round the fire", plea)
        votes = [r["body"] for r in self.fake.asked("/v1/systemone") if "asks at the assembly whether" in json.dumps(r["body"])]
        self.assertEqual(len(votes), len(opened["there"]))
        self.assertRegex(json.dumps(votes[0], ensure_ascii=False), "".join(map(__import__("re").escape, (
            f"{name}, a stranger, has come to the town and asks at the assembly whether {p['he']} may stay and live here. {engine.past_of(s, rules, new)} The town has a bed free for {p['him']}, and ",))) +
            r"(its store is full|enough food in its store)\. Does \w+ want " + p["him"] + r" to stay\?")
        debate = [c["messages"][-1]["content"] for c in self.chats() if "answer, loudly" in c["messages"][-1]["content"]][0]
        self.assertIn(f"{name} ({new['sex']}), a stranger who came to the town today, has just asked all of them whether {p['he']} may stay and live here. {engine.past_of(s, rules, new)}", debate)
        self.assertIn(f", {name} is a stranger.", debate)
        card = next(c for c in story.cards(town.record, 0, s["tick"]) if c["kind"] == "assembly")
        self.assertEqual((card["stranger"]["bot"], card["stranger"]["stays"], card["stranger"]["yes"], [l["bot"] for l in card["lines"]][0]), (gid, True, joined["yes"], gid))
        self.assertEqual([c for c in story.cards(town.record, 0, s["tick"]) if c["kind"] in ("joined", "turned")], [])       # told with its assembly, not twice
        self.assertEqual(story.life(town.record, gid, s["tick"])["events"][-1]["k"], "joined")
        # it is one of them now: a portrait is written, and it says where it came from
        for _ in range(12):
            town.turn()
        bio = [c["messages"][-1]["content"] for c in self.chats() if f"Introduce {name} " in c["messages"][-1]["content"]]
        self.assertTrue(bio and f"{p['He']} came to the town as a stranger, was taken in, and lives here now. {engine.past_of(s, rules, new)}" in bio[-1], bio[-1:])
        self.assertTrue(bio[-1].startswith(f"{name} is ") and f"{name} (" not in bio[-1] and "in one sentence of no more than thirty words" in bio[-1], bio[-1])
        self.assertTrue(any("I came to" in m["text"] and "as a stranger" in m["text"] for m in self.thoughts.memory.recent(gid, s["tick"], limit=5, kinds=["event"])))
        topics = self.thoughts._topics(s, rules, s["bots"]["b1"], new)
        self.assertTrue(any(k == "new here" and f"{name} is new in the town" in text for _, k, text, _ in topics), topics)
        facts = self.thoughts._day_facts(s, rules, s["tick"] // rules["day"], engine.names(s))
        self.assertTrue(any(f.startswith(f"The assembly took in {name}, who had come as a stranger: {joined['yes']} for it, {joined['no']} against.") for f in facts), facts)
        self.assertIn(f"{botlib.called(new)} came to the town as a stranger on day {new['came'] // rules['day'] + 1} and was taken in", self.thoughts._life_facts(s, rules, gid, engine.names(s))[0])

    def test_a_town_that_only_chooses_asks_each_of_them_too(self):
        s, rules, g = waiting()
        rec = record.Record.create(os.path.join(self.dir.name, "d.db"), 7, rules)[0]
        self.addCleanup(rec.close)
        sched = __import__("town.scheduler", fromlist=["x"]).Scheduler(self.dev, roles=("decision",), clock=self.clock)
        mind = minds.OnTiiny(sched, seed=1)
        self.fake.yes = 0.02
        self.fake.lean = {"attend": 400}
        assembled(s, rules)
        steps(s, rules, minds.ADMIT_AFTER)
        cmds = [c for c in mind.pending(s, rules) if "admit" in c]
        self.assertEqual((cmds[0]["admit"], cmds[0]["yes"], len(cmds[0]["no"]), cmds[0]["model"]), (g["id"], [], 10, DECISION.split("/")[-1]))
        asked = [r["body"] for r in self.fake.asked("/v1/systemone") if "asks at the assembly whether" in json.dumps(r["body"])]
        self.assertEqual(len(asked), 10)
        self.assertEqual(kinds(engine.command(s, rules, cmds[0]), "turned")[0]["no"], 10)

    def test_a_stranger_the_tiiny_never_answers_for_is_answered_by_who_they_are(self):
        s, rules, g = waiting(welcome=5.0)                       # a town that takes everyone in
        sched = __import__("town.scheduler", fromlist=["x"]).Scheduler(self.dev, roles=("decision",), clock=self.clock)
        self.fake.lean = {"attend": 400}
        assembled(s, rules)
        steps(s, rules, minds.ADMIT_AFTER)
        cmds = [c for c in self.always_refused(minds.OnTiiny(sched, seed=1), s, rules, "asks at the assembly whether") if "admit" in c]
        self.assertEqual([(c["admit"], len(c["yes"]), c["no"], "model" in c) for c in cmds], [(g["id"], 10, [], False)])
        self.assertEqual(kinds(engine.command(s, rules, cmds[0]), "joined")[0]["yes"], 10)


class Told(unittest.TestCase):
    """What the story and the page are given of it."""
    def test_cards_for_what_wolves_do_and_for_who_comes_by(self):
        with folder(self) as tmp:
            rules = still()
            rec, s = record.Record.create(os.path.join(tmp, "w.db"), 7, rules)
            self.addCleanup(rec.close)
            town = runner.Town(rec, s, minds.Scripted(1))
            events = [{"t": 400, "k": "wolves", "what": "came", "n": 3, "pos": [0, 5]}, {"t": 430, "k": "bitten", "bot": "b1", "pos": [9, 9]},
                      {"t": 440, "k": "raid", "building": "h1", "food": 4, "pos": [5, 5]}, {"t": 450, "k": "taken", "what": "sheep", "pen": "h2", "pos": [6, 6]},
                      {"t": 455, "k": "wolves", "what": "turned", "bot": "b2", "n": 2, "pos": [3, 3]}, {"t": 460, "k": "wolves", "what": "gone"},
                      {"t": 470, "k": "herded", "bot": "b3", "n": 4, "building": "h2", "pos": [6, 6]}, {"t": 480, "k": "lambs", "n": 2, "building": "h2", "pos": [6, 6]},
                      {"t": 500, "k": "guest", "what": "came", "kind": "trader", "bot": "b40", "name": "Halbas", "sex": "he", "again": True, "pos": [79, 6]},
                      {"t": 520, "k": "trade", "bot": "b40", "name": "Halbas", "took": {"wood": 12}, "gave": {"iron": 6}, "building": "h1", "pos": [5, 6]},
                      {"t": 600, "k": "guest", "what": "left", "kind": "trader", "bot": "b40", "name": "Halbas"},
                      {"t": 700, "k": "turned", "bot": "b41", "name": "Mira", "sex": "she", "yes": 0, "no": 0, "for": [], "against": [], "unasked": True, "pos": [4, 4]}]
            for e in events:
                rec.save_tick(e["t"], [], [e], dict(s, tick=e["t"] + 1))
            cards = story.cards(rec, 0, 1000)
            self.assertEqual([(c["kind"], c.get("what") or c.get("who") or "") for c in cards],
                             [("wolves", "came"), ("bitten", ""), ("raid", ""), ("taken", ""), ("wolves", "turned"), ("herded", ""), ("lambs", ""), ("guest", "trader"), ("trade", ""), ("turned", "")])
            by = {c["kind"]: c for c in cards}
            self.assertEqual((by["raid"]["food"], by["taken"]["building"], by["herded"]["n"], by["trade"]["took"], by["trade"]["gave"], by["guest"]["again"], by["turned"]["unasked"]),
                             (4, "h2", 4, {"wood": 12}, {"iron": 6}, True, True))
            self.assertEqual(story.pins(rec, 0, 1000), [[400, "wolves"]])
            self.assertEqual([e["k"] for e in story.life(rec, "b1", 1000)["events"]], ["bitten"])
            self.assertEqual([e["k"] for e in story.life(rec, "b2", 1000)["events"]], ["watch"])
            self.assertEqual([(e["k"], e["n"]) for e in story.life(rec, "b3", 1000)["events"]], [("herded", 4)])
            self.assertTrue(all(k in server.NEWS for k in ("wolves", "bitten", "raid", "taken", "herded", "lambs", "guest", "trade", "joined", "turned")))
            told = story.town(rec, s, rules)
            self.assertEqual((told["flock"]["penned"], told["flock"]["wild"] > 0, told["wolves"], told["wolves_about"], told["guests"], told["trader"], told["newcomers"]),
                             (0, True, "shy", False, [], None, []))


class Before(unittest.TestCase):
    def older(self, tmp, drop, engine_no, days=2):
        """A world as an earlier version made it (without what `drop` names in its rules), run for a while."""
        rules = still()
        for path in drop:
            have, keys = rules, path.split(".")
            for key in keys[:-1]:
                have = have.get(key) or {}
            have.pop(keys[-1], None)
        engine._memo.clear()
        rec, s = record.Record.create(os.path.join(tmp, "old.db"), 7, rules, "Old")
        town = runner.Town(rec, s, minds.Scripted(2))
        for _ in range(days * rules["day"]):
            town.turn()
        with rec.lock:
            rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', ?)", (str(engine_no),))
        rec._snapshot(s)
        return rec, s

    def test_a_world_from_before_gets_all_of_it_from_now_on(self):
        with folder(self) as tmp:
            rec, s = self.older(tmp, record.ADDED[15] + record.ADDED[16], 14)
            self.addCleanup(rec.close)
            self.assertEqual((s.get("beasts"), "sheep" in s["seeded"]), (None, False))
            t0 = rec.last_tick()
            past = engine.digest(rec.state_at(t0 - 500))
            self.assertTrue(rec.engine_changed(host.RULES))
            rules = rec.rules()
            for key in ("wolves", "flocks", "trader", "strangers"):
                self.assertEqual((rules[key], rules["since"][key]), (host.RULES[key], t0), key)
            self.assertEqual((rules["buildings"]["pen"], rules["skills"]["trades"]["herd"]), (host.RULES["buildings"]["pen"], "shepherd"))
            self.assertEqual(engine.digest(rec.state_at(t0 - 500)), past)                                 # its past plays as it was
            state = rec.latest()
            self.assertEqual(host.new_land(rec, state), ["sheep"])                                        # wild sheep on its far meadows, from its own seed
            self.assertTrue(engine._beasts(state, "sheep"))
            self.assertEqual(host.new_land(rec, state), [])                                               # once
            town = runner.Town(rec, state, minds.Scripted(2))
            seen = set()
            for _ in range(5 * rules["day"]):
                seen |= {e["k"] for e in town.turn()}
            self.assertIn("guest", seen)                                                                  # the trader finds it too
            self.assertEqual(engine.digest(rec.latest()), engine.digest(town.state))

    def test_a_world_made_by_the_version_in_the_making(self):
        with folder(self) as tmp:
            rec, s = self.older(tmp, record.ADDED[16], 15, days=1)
            self.addCleanup(rec.close)
            self.assertNotIn("keep_food", rec.rules()["trader"])
            self.assertTrue(rec.engine_changed(host.RULES))
            rules = rec.rules()
            self.assertEqual((rules["trader"]["keep_food"], rules["trader"]["low_food"], rules["skills"]["trades"]["herd"], rules["flocks"]["spare"]), (60, 20, "shepherd", 2))
            self.assertNotIn("wolves", rules.get("since") or {})                                          # what it had from its first day it keeps from its first day
            self.assertFalse(rec.engine_changed(host.RULES))
            state = rec.latest()
            self.assertEqual(host.new_land(rec, state), [])                                               # (its sheep were there already)
            town = runner.Town(rec, state, minds.Scripted(2))
            for _ in range(2 * rules["day"]):
                town.turn()
            self.assertEqual(engine.digest(rec.latest()), engine.digest(town.state))

    def test_a_world_from_an_earlier_version_in_the_making_gets_what_it_lacks(self):
        with folder(self) as tmp:
            rec, s = self.older(tmp, ("houses", "wall", "stores", "buildings.house", "walks"), 14, days=1)      # its number says it had them
            self.addCleanup(rec.close)
            t0 = rec.last_tick()
            self.assertTrue(rec.engine_changed(host.RULES))
            rules = rec.rules()
            for key in ("houses", "wall", "stores", "walks"):
                self.assertEqual((rules[key], rules["since"][key]), (host.RULES[key], t0), key)
            self.assertEqual(rules["buildings"]["house"], host.RULES["buildings"]["house"])
            self.assertNotIn("ages", rules["since"])                                                      # what it had, it has had all along

    def test_a_land_made_without_wolves_stays_without_them(self):
        with folder(self) as tmp:
            rec, s = self.older(tmp, ("wolves",) + record.ADDED[16], 15, days=1)                          # (the world maker left them out)
            self.addCleanup(rec.close)
            self.assertTrue(rec.engine_changed(host.RULES))
            rules = rec.rules()
            self.assertNotIn("wolves", rules)
            self.assertEqual(rules["trader"]["keep_food"], 60)
        with folder(self) as tmp:
            rec, s = self.older(tmp, record.ADDED[15] + record.ADDED[16], 14, days=1)                     # one from before there were any gets the usual
            self.addCleanup(rec.close)
            self.assertTrue(rec.engine_changed(host.RULES))
            self.assertEqual(rec.rules()["wolves"], host.RULES["wolves"])


if __name__ == "__main__":
    unittest.main()
