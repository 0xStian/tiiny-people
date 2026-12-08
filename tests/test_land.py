"""A land with secrets: places to find (a hot spring, old standing stones, a giant tree, a bee tree, a lookout crag),
looking around where nobody has looked, what each place gives, wolves seen coming from the crag, and outposts out
where the land gives most. (What the page draws of it is looked at in a browser: checks/landcheck.py.)"""
import json, os, unittest
from town import bots as botlib
from town import engine, host, minds, record, runner, server, society, story
from tests.test_growth import still, world, stands, ids, hours, folder
from tests.test_life import to
from tests import test_wild                                # (the module, not its test classes: a class named here would be run here a second time)
from tests.test_wild import winter, steps
from tests.test_thoughts import WithThoughts, RULES


def place(s, kind):
    return next(m for m in s["marks"].values() if m["kind"] == kind)


def beside(s, rules, m, far=3):
    """A tile `far` steps from a place that can be walked on, and the way from there to the place."""
    dist, prev = engine.reach(s, rules, m["pos"])
    w = s["size"][0]
    spot = min(((abs(d - far), i) for i, d in enumerate(dist) if d >= far), default=None)[1]
    return [spot % w, spot // w]


def found(s, rules, kind, by="b1"):
    """The place of that kind, come upon by someone."""
    m = place(s, kind)
    if not m.get("found"):
        engine._find(s, rules, s["bots"][by], m, [])
    return m


def go(s, rules, bid, intent, most=600):
    """Choose it and see it through: everything that happened until the task was over."""
    out = engine.command(s, rules, {"bot": bid, "intent": intent})
    for _ in range(most):
        if s["bots"][bid]["task"] is None:
            break
        out += engine.step(s, rules)
    return out


class Places(unittest.TestCase):
    def test_five_places_where_the_ground_is_right_and_the_seed_says(self):
        s, rules = world(7)
        w = s["size"][0]
        T = {name: t["char"] for name, t in rules["terrain"].items()}
        self.assertEqual([m["kind"] for m in s["marks"].values()], ["spring", "stones", "greattree", "beetree", "crag"])
        self.assertIn("marks", s["seeded"])
        steps_ = engine._land(s, rules)[2]
        lo, hi = rules["marks"]["near"]
        ground = {"spring": T["rock"], "stones": T["meadow"], "greattree": T["forest"], "beetree": T["forest"], "crag": T["rock"]}
        n = rules["marks"]["block"]
        for m in s["marks"].values():
            x, y = m["pos"]
            self.assertEqual(s["rows"][y][x], ground[m["kind"]], m)
            self.assertGreaterEqual(steps_[y * w + x], lo, m)                              # a good way from the town's middle, on land one can walk to
            self.assertNotIn(f"{x},{y}", s["nodes"])                                        # where nothing grows
            self.assertNotIn(f"{x // n},{y // n}", s["seen"])                               # and not where the town has looked already
            self.assertNotIn("found", m)
        spots = [m["pos"] for m in s["marks"].values()]
        self.assertTrue(all(abs(a[0] - b[0]) + abs(a[1] - b[1]) >= rules["marks"]["apart"] for i, a in enumerate(spots) for b in spots[i + 1:]))
        near = lambda x, y, r: {s["rows"][b][a] for b in range(y - r, y + r + 1) for a in range(x - r, x + r + 1)}
        self.assertIn(T["water"], near(*place(s, "spring")["pos"], 4))                      # the spring by the water, the tree deep in the forest, the stones in the open
        self.assertEqual(near(*place(s, "greattree")["pos"], 1), {T["forest"]})
        self.assertLessEqual(near(*place(s, "stones")["pos"], 1), {T["meadow"], T["soil"]})
        self.assertIn(T["meadow"], near(*place(s, "beetree")["pos"], 2))
        again, _ = world(7)
        self.assertEqual(again["marks"], s["marks"])                                        # the same seed, the same places
        other, _ = world(8)
        self.assertNotEqual([m["pos"] for m in other["marks"].values()], spots)
        self.assertEqual(len(s["seen"]), 9)                                                 # the town has looked around its own middle, and no further
        self.assertEqual(engine.looked(s, rules)[0], 9)
        bare, _ = world(7, marks=None)                                                      # a world without them: its trees stand where they stood
        self.assertEqual((bare.get("marks"), bare["nodes"], bare["rows"]), (None, s["nodes"], s["rows"]))

    def test_every_land_of_the_world_maker_has_places(self):
        lands = {"valley": {"shape": "valley", "water": 0.5, "forest": 0.5, "rock": 0.5}, "lakeside": {"shape": "lakeside", "water": 0.6, "forest": 0.5, "rock": 0.5},
                 "forest": {"shape": "valley", "water": 0.45, "forest": 0.9, "rock": 0.45}, "highlands": {"shape": "valley", "water": 0.3, "forest": 0.4, "rock": 0.9},
                 "island": {"shape": "island", "water": 0.5, "forest": 0.5, "rock": 0.55}}
        for name, land in lands.items():
            for seed in (3, 11):
                engine._memo.clear()
                rules = host.rules_for({"bots": 10, "map": land})
                s = engine.new_world(seed, rules)
                if s.get("arriving"):           # (a world of 8.0: the places are put out once its founders have settled)
                    engine.command(s, rules, {"settle": 0, "votes": {}})
                self.assertGreaterEqual(len(s["marks"]), 4, (name, seed, [m["kind"] for m in s["marks"].values()]))
                reach = engine._land(s, rules)[2]
                self.assertTrue(all(reach[m["pos"][1] * s["size"][0] + m["pos"][0]] > 0 for m in s["marks"].values()), (name, seed))

    def test_nobody_is_told_of_a_place_that_has_not_been_found(self):
        s, rules = world(7)
        frame = server.frame(s, rules, nodes=True)
        self.assertEqual((frame["places"], sorted(map(tuple, frame["seen"]))), ([], sorted(tuple(int(v) for v in k.split(",")) for k in s["seen"])))
        self.assertNotIn("places", server.frame(s, rules))                                  # (it comes with the land, not with every picture)
        told = minds.situation(s, rules, "b1")
        self.assertIn("Of the land round the town, only a small part has been looked at so far.", told)
        self.assertNotIn("Out there the town knows of", told)
        self.assertEqual([o["id"] for o in engine.options(s, rules, "b1") if o["group"] == "place"], [])
        with folder(self) as d:
            rec, state = record.Record.create(os.path.join(d, "w.db"), 7, rules)
            self.addCleanup(rec.close)
            self.assertEqual(story.place(rec, state, rules, "m1"), {})
            self.assertEqual(story.land(state, rules), {"seen": 9, "parts": engine.looked(state, rules)[1], "there": 5, "places": []})

    def test_whoever_comes_close_finds_it(self):
        s, rules = world(7)
        m, A = place(s, "stones"), s["bots"]["b1"]
        start = beside(s, rules, m, 5)
        dist, prev = engine.reach(s, rules, start)
        A.update(pos=start, task={"kind": "idle", "arg": "", "path": engine._way(s, prev, m["pos"]), "left": 3, "wait": 0})
        v = s["nodes_v"]
        events = []
        while "found" not in m:
            events += engine.step(s, rules)
        e = next(x for x in events if x["k"] == "discovered")
        self.assertEqual((e["bot"], e["mark"], e["kind"], e["pos"]), ("b1", m["id"], "stones", m["pos"]))
        self.assertEqual(e["way"], engine.compass(s["center"], m["pos"]))
        self.assertEqual(e["far"], engine._land(s, rules)[2][m["pos"][1] * s["size"][0] + m["pos"][0]])
        self.assertLessEqual(max(abs(A["pos"][0] - m["pos"][0]), abs(A["pos"][1] - m["pos"][1])), rules["marks"]["find"])     # from two tiles off
        self.assertEqual((m["found"]["by"], A["feel"][0], A["feel"][2], A["tally"]["discovered"]), ("b1", "delighted", "a ring of old standing stones nobody knew of", 1))
        self.assertGreater(s["nodes_v"], v)                                                 # the page fetches the land anew
        self.assertEqual(s["nodes"][f"{m['pos'][0]},{m['pos'][1]}"], {"kind": "loose", "stock": 36, "back": 0})       # loose stones lie about the ring: something to fetch
        frame = server.frame(s, rules, nodes=True)
        self.assertEqual(frame["places"], [{"id": m["id"], "kind": "stones", "x": m["pos"][0], "y": m["pos"][1], "name": "", "by": "b1", "t": m["found"]["t"]}])
        self.assertIn(f"Out there the town knows of a ring of old standing stones to the {e['way']}.", minds.situation(s, rules, "b2", full=True))
        self.assertIn("Out there the town knows of one place.", minds.situation(s, rules, "b2"))      # (whoever only chooses reads how many: each place is among its choices when it is good for something)
        self.assertEqual([x for x in steps(s, rules, 30) if x["k"] == "discovered"], [])    # once

    def test_which_way(self):
        c = [40, 40]
        for to_, word in (([40, 20], "north-east"), ([60, 40], "south-east"), ([25, 25], "north"), ([55, 55], "south"), ([55, 25], "east"), ([25, 55], "west"), ([20, 40], "north-west"),
                          ([40, 60], "south-west"), ([41, 41], ""), ([52, 30], "east"), ([58, 34], "south-east"), ([60, 36], "south-east")):
            self.assertEqual(engine.compass(c, to_), word, to_)                             # as the picture shows the land: up is north


class Looking(unittest.TestCase):
    def test_a_walk_goes_where_nobody_has_looked_and_says_which_way(self):
        s, rules = world(7)
        A = s["bots"]["b1"]
        A["pos"] = list(s["center"])
        far = engine._unseen(s, rules, A["pos"])
        n = rules["marks"]["block"]
        self.assertNotIn(f"{far[0] // n},{far[1] // n}", s["seen"])
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "explore")
        way = engine.compass(A["pos"], far)
        self.assertEqual((opt["spot"], opt["group"]), (far, "explore"))
        self.assertEqual(opt["text"], f"walk off to the {way} and look around where nobody has looked yet: there may be something to find")
        self.assertEqual(minds.kind_text("explore", [opt], A), opt["text"])                 # the decision model reads the whole of it
        events = go(s, rules, "b1", "explore", 900)
        done = next(e for e in events if e["k"] == "done" and e["what"] == "explore")
        self.assertTrue(done["new"])
        self.assertIn(f"{far[0] // n},{far[1] // n}", s["seen"])                            # that part of the land is known now
        self.assertLessEqual(abs(A["pos"][0] - far[0]) + abs(A["pos"][1] - far[1]), 0)
        self.assertEqual(engine.looked(s, rules)[0], 10)
        self.assertIn("looked around where nobody had looked before", minds.lately([done], s, "b1"))
        A["walked"] = -10 ** 9
        self.assertEqual(A["looked"], done["t"])
        self.assertEqual(next(o for o in engine.options(s, rules, "b1") if o["id"] == "explore"), {"id": "explore", "text": "walk off and look around", "group": "explore"})      # a long walk is not for every day:
        self.assertEqual(rules["marks"]["walk_again"], 2 * rules["day"])                    # for two days its walks are short ones, as they always were
        self.assertIn("spot", next(o for o in engine.options(s, rules, "b2") if o["id"] == "explore"))       # (someone else may go)
        A["looked"] -= 2 * rules["day"]
        nxt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "explore")
        self.assertNotEqual(nxt["spot"], far)                                               # the next long walk goes somewhere else
        for bx, by, _ in engine._blocks(s, rules):                                          # and once all of it is known, a walk is a walk again
            s["seen"][f"{bx},{by}"] = 1
        self.assertEqual(next(o for o in engine.options(s, rules, "b1") if o["id"] == "explore"), {"id": "explore", "text": "walk off and look around", "group": "explore"})
        self.assertIn("Of the land round the town, all has been looked at so far.", minds.situation(s, rules, "b1"))

    def test_a_child_stays_near(self):
        s, rules = world(7)
        s["bots"]["b1"]["born"] = s["tick"] - 3 * rules["day"]
        self.assertEqual(next(o for o in engine.options(s, rules, "b1") if o["id"] == "explore"), {"id": "explore", "text": "walk off and look around", "group": "explore"})

    def test_looking_around_finds_what_lies_in_that_part(self):
        s, rules = world(7)
        m, A = place(s, "greattree"), s["bots"]["b1"]
        n = rules["marks"]["block"]
        target = next(spot for bx, by, spot in engine._blocks(s, rules) if (bx, by) == (m["pos"][0] // n, m["pos"][1] // n))
        A.update(pos=list(target), task={"kind": "explore", "arg": "", "path": [], "left": 1, "wait": 0, "spot": list(target)})
        events = engine.step(s, rules)
        seen_it = max(abs(target[0] - m["pos"][0]), abs(target[1] - m["pos"][1])) <= rules["marks"]["find"] + 2
        self.assertEqual(bool([e for e in events if e["k"] == "discovered" and e["mark"] == m["id"]]), seen_it)       # whoever looks around with care sees four tiles far
        self.assertIn(f"{m['pos'][0] // n},{m['pos'][1] // n}", s["seen"])

    def test_a_part_nobody_can_get_to_is_not_tried_for_ever(self):
        s, rules = world(7)
        A = s["bots"]["b1"]
        far = engine._unseen(s, rules, A["pos"])
        A["task"] = {"kind": "explore", "arg": "", "path": [], "left": 1, "wait": 0, "spot": list(far), "legs": 6}      # it has walked six stretches and is still not there
        n = rules["marks"]["block"]
        engine.step(s, rules)
        self.assertIsNone(A["task"])
        self.assertIn(f"{far[0] // n},{far[1] // n}", s["seen"])
        self.assertNotEqual(engine._unseen(s, rules, A["pos"]), far)


    def test_from_far_out_one_still_gets_to_the_store_and_home_to_bed(self):
        s, rules = world(7)                                                                 # (further than one sees from there: before, both were refused, and one froze where it stood)
        cx, cy = s["center"]
        w = s["size"][0]
        store, home = stands(s, "store", (0, 2), "h90"), stands(s, "shelter", (2, 0), "h91")
        store["goods"] = {"food": 20}
        dist, _ = engine.reach(s, rules, store["pos"], far=True)
        far = max(((d, i) for i, d in enumerate(dist) if engine.REACH + 15 < d < engine.REACH + 60), default=None)[1]
        A = s["bots"]["b1"]
        A.update(pos=[far % w, far // w], pack={"wood": 6, "food": 1}, home="h91", hunger=5.0, energy=80.0, task=None)
        near, _ = engine.reach(s, rules, A["pos"])
        self.assertEqual(near[store["pos"][1] * w + store["pos"][0]], -1)                   # out of sight from where it stands
        self.assertIn("store", ids(s, rules, "b1"))
        events = go(s, rules, "b1", "store", 900)
        self.assertEqual([e for e in events if e["k"] == "refused"], [])
        self.assertEqual((A["pos"], A["pack"].get("wood", 0), store["goods"].get("wood")), (store["pos"], 0, 6))       # it walked there in stretches and laid its wood down
        A.update(pos=[far % w, far // w], task=None, energy=30.0)
        to(s, rules, 23 * 60)
        engine.command(s, rules, {"bot": "b1", "intent": "rest"})
        self.assertTrue(A["task"]["path"] and A["task"]["spot"] == home["pos"])
        for _ in range(900):
            engine.step(s, rules)
            if A["pos"] == home["pos"]:
                break
        self.assertEqual((A["pos"], A["task"]["kind"]), (home["pos"], "rest"))              # and sleeps in its own bed, not where the first stretch ended
        old, rules0 = world(7, marks=None)                                                  # (a world from before: as it was)
        stands(old, "store", (0, 2), "h90")["goods"] = {"food": 20}
        old["bots"]["b1"].update(pos=[far % w, far // w], pack={"wood": 6, "food": 1}, task=None)
        self.assertEqual([e["k"] for e in engine.command(old, rules0, {"bot": "b1", "intent": "store"})], ["refused"])

    def test_whoever_is_too_far_out_does_not_hear_the_bell(self):
        s, rules = world(7)
        to(s, rules, rules["assembly"]["at"])
        cx, cy = s["center"]
        A, B = s["bots"]["b1"], s["bots"]["b2"]
        ear = rules["assembly"]["earshot"]
        reach = engine._land(s, rules)[2]
        w = s["size"][0]
        far = next([x, y] for y in range(3, 60) for x in range(3, 60) if reach[y * w + x] > 0 and abs(x - cx) + abs(y - cy) == ear + 4)
        A.update(pos=far, task={"kind": "explore", "arg": "", "path": [], "left": 40, "wait": 0, "spot": far})      # out on a long walk
        B.update(pos=[cx + 3, cy], task={"kind": "idle", "arg": "", "path": [], "left": 40, "wait": 0})
        events = steps(s, rules, 3)
        self.assertEqual([e["k"] for e in events if e["k"] == "bell"], ["bell"])
        self.assertEqual(s["assembly"]["far"], ["b1"])
        self.assertEqual((A["task"]["kind"], B["task"]), ("explore", None))                 # the one is not called back, the other stops and chooses anew
        self.assertIn("attend", ids(s, rules, "b2"))
        A["task"] = None
        self.assertNotIn("attend", ids(s, rules, "b1"))                                     # and knows nothing of it
        self.assertIn("The bell has rung", minds.situation(s, rules, "b2"))
        self.assertNotIn("The bell has rung", minds.situation(s, rules, "b1"))
        old, rules0 = world(7, marks=None)                                                  # in a world without places to walk to, everyone hears it, as always
        to(old, rules0, rules0["assembly"]["at"])
        old["bots"]["b1"].update(pos=far, task={"kind": "explore", "arg": "", "path": [], "left": 40, "wait": 0})
        steps(old, rules0, 3)
        self.assertEqual((old["assembly"].get("far"), old["bots"]["b1"]["task"]), (None, None))


class Gifts(unittest.TestCase):
    def near(self, s, rules, m, bid="b1"):
        A = s["bots"][bid]
        A.update(pos=beside(s, rules, m, 4), task=None, hunger=5.0, energy=60.0)
        return A

    def test_honey_from_the_bee_tree(self):
        s, rules = world(7)
        m = found(s, rules, "beetree", by="b2")
        A = self.near(s, rules, m)
        key = f"{m['pos'][0]},{m['pos'][1]}"
        self.assertEqual(s["nodes"][key], {"kind": "honey", "stock": 9, "back": 0})
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == f"outing:{m['id']}")
        self.assertEqual(opt["group"], "place")
        self.assertRegex(opt["text"], r"^take honey from the bee tree, \d+ steps away: 3 food at a time, and it comes back$")
        self.assertRegex(minds.kind_text("place", [opt], A), r"^go out to a place the town knows of: take honey from the bee tree \(\d+ steps away\)$")
        food = A["pack"].get("food", 0)
        events = go(s, rules, "b1", f"outing:{m['id']}")
        done = next(e for e in events if e["k"] == "done")
        self.assertEqual((done["what"], done["res"], done["got"]), ("gather", "food", min(6, rules["carry_food"] - food)))      # three at a time, twice before the pouch or the tree is done
        self.assertEqual(A["pack"]["food"], food + done["got"])
        s["nodes"][key]["stock"] = 0
        self.assertNotIn(f"outing:{m['id']}", ids(s, rules, "b1"))                           # nothing left in it for now
        self.assertEqual(rules["nodes"]["honey"]["regrow"], rules["day"])                   # (it comes back within a day, like berries do in theirs)

    def test_a_bath_in_the_hot_spring(self):
        s, rules = world(7)
        m = found(s, rules, "spring", by="b2")
        A = self.near(s, rules, m)
        vid = f"outing:{m['id']}"
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == vid)
        self.assertRegex(opt["text"], r"^bathe in the hot spring, \d+ steps away: the warm water takes the cold and the wet out of the bones, and whoever has bathed there is rested and glad$")
        self.assertEqual(minds.now(s, "b1"), "standing about, making up his mind" if botlib.pro(A)["he"] == "he" else "standing about, making up her mind")
        engine.command(s, rules, {"bot": "b1", "intent": vid})
        self.assertIn("way out to the hot spring", minds.now(s, "b1"))
        t0, events = s["tick"], []
        while A["task"] and A["task"]["path"]:
            events += engine.step(s, rules)
        self.assertEqual((A["pos"], minds.now(s, "b1")), (m["pos"], "bathing in the hot spring"))
        arrived = s["tick"]
        while A["task"]:
            events += engine.step(s, rules)
        self.assertEqual(s["tick"] - arrived, rules["marks"]["kinds"]["spring"]["stay"])    # forty minutes in the water
        seen = next(e for e in events if e["k"] == "visited")
        self.assertEqual((seen["bot"], seen["mark"], seen["kind"]), ("b1", m["id"], "spring"))
        self.assertEqual((A["feel"][0], A["feel"][2], A["been"][m["id"]], A["warm"]), ("delighted", "a bath in the hot spring", seen["t"], seen["t"] + 300))
        self.assertGreater(A["energy"], 60 + 30 - 0.05 * (s["tick"] - t0) - 1)              # rested by it
        self.assertIn("bathed in the hot spring", minds.lately([e for e in events if e["k"] == "done"], s, "b1"))
        self.assertNotIn(vid, ids(s, rules, "b1"))                                          # not again for two days,
        A["feel"] = ["freezing", s["tick"] + 30, ""]
        self.assertIn(vid, ids(s, rules, "b1"))                                             # unless one is cold or wet through

    def test_the_water_keeps_the_cold_off(self):
        s, rules = world(7, weather={"wet": 0.0, "cold": 1.0, "storm": 0.0})
        winter(s, rules, 23 * 60)                                                           # a winter night: the cold bites whoever has no roof
        m = found(s, rules, "spring", by="b2")
        A, B = s["bots"]["b1"], s["bots"]["b3"]
        for b in (A, B):
            b.update(health=80.0, hunger=5.0, energy=80.0, home="", feel=None)
        A.update(pos=list(m["pos"]), task={"kind": "outing", "arg": m["id"], "path": [], "left": 20, "wait": 0, "spot": list(m["pos"])})
        B.update(pos=[m["pos"][0], m["pos"][1]], task={"kind": "idle", "arg": "", "path": [], "left": 90, "wait": 0})
        steps(s, rules, 15)
        self.assertGreaterEqual(A["health"], 80.0)                                          # in the water nobody is cold,
        self.assertLess(B["health"], 80.0)                                                  # beside it one is
        self.assertEqual(B["feel"][0], "freezing")
        steps(s, rules, 60)
        self.assertIsNone(A["task"])
        self.assertGreaterEqual(A["health"], 80.0)                                          # and the warmth stays in the bones for hours
        self.assertNotEqual((A.get("feel") or [""])[0], "freezing")

    def test_a_while_under_the_giant_tree(self):
        s, rules = world(7)
        m = found(s, rules, "greattree", by="b2")
        A = self.near(s, rules, m)
        vid = f"outing:{m['id']}"
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == vid)
        self.assertRegex(opt["text"], r"^sit a while under the giant tree, \d+ steps away: a quiet place, and whoever has sat there is glad of it$")
        events = go(s, rules, "b1", vid)
        self.assertEqual((A["feel"][0], A["feel"][2], A["feel"][1] - A["been"][m["id"]]), ("delighted", "a while under the giant tree", 720))
        self.assertEqual([e["kind"] for e in events if e["k"] == "visited"], ["greattree"])
        self.assertNotIn(vid, ids(s, rules, "b1"))
        s["tick"] += rules["day"]
        self.assertNotIn(vid, ids(s, rules, "b1"))
        s["tick"] += rules["day"]
        self.assertIn(vid, ids(s, rules, "b1"))                                             # the day after tomorrow again
        m["name"] = "Old Greybark"
        self.assertRegex(next(o for o in engine.options(s, rules, "b1") if o["id"] == vid)["text"], r"^sit a while under Old Greybark, the giant tree, ")

    def test_loose_stones_at_the_old_ring(self):
        s, rules = world(7)
        m = found(s, rules, "stones", by="b2")
        A = self.near(s, rules, m)
        A["pos"] = [m["pos"][0] + 1, m["pos"][1]]                                           # right beside the ring
        stands(s, "store", (0, 3), done=False, progress=0.0, need={"stone": 6})             # something waits for stone
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "gather:stone")
        self.assertEqual(opt["spot"], m["pos"])                                             # the nearest stone there is
        self.assertRegex(opt["text"], r"^carry off loose stones from the old ring \d+ steps away to get stone$")
        events = go(s, rules, "b1", "gather:stone")
        self.assertEqual(next(e for e in events if e["k"] == "done")["got"], 4)             # two at a time
        self.assertNotIn(f"outing:{m['id']}", ids(s, rules, "b1"))                           # (no walk of its own: stone is stone)


class Crag(unittest.TestCase):
    def up(self, s, rules, bid="b1"):
        m = found(s, rules, "crag", by="b2")
        A = s["bots"][bid]
        A.update(pos=list(m["pos"]), task={"kind": "outing", "arg": m["id"], "path": [], "left": 1, "wait": 0, "spot": list(m["pos"])}, hunger=5.0, energy=80.0)
        return m, A

    def test_from_up_there_one_sees_the_land_around(self):
        s, rules = world(7)
        m, A = self.up(s, rules)
        n, sight = rules["marks"]["block"], rules["marks"]["kinds"]["crag"]["sight"]
        hidden = [o for o in s["marks"].values() if not o.get("found")]
        before = set(s["seen"])
        events = engine.step(s, rules)
        new = set(s["seen"]) - before
        want = {f"{bx},{by}" for bx, by, _ in engine._blocks(s, rules) if f"{bx},{by}" not in before and max(abs(bx * n + n // 2 - m["pos"][0]), abs(by * n + n // 2 - m["pos"][1])) <= sight}
        self.assertEqual(new, want)
        self.assertGreaterEqual(len(new), 3)                                                # several parts of the land at once
        self.assertEqual(next(e for e in events if e["k"] == "done")["new"], len(new))
        in_sight = [o["id"] for o in hidden if max(abs(o["pos"][0] - m["pos"][0]), abs(o["pos"][1] - m["pos"][1])) <= sight]
        self.assertEqual([(e["mark"], e.get("how")) for e in events if e["k"] == "discovered"], [(mid, "crag") for mid in in_sight])      # and what lies there is found from above
        self.assertEqual((A["feel"][0], A["feel"][2]), ("delighted", "the view from up there") if not in_sight else (A["feel"][0], A["feel"][2]))
        self.assertEqual([e["kind"] for e in events if e["k"] == "visited"], ["crag"])
        self.assertEqual(minds.lately([e for e in events if e["k"] == "done"], s, "b1"), "looked out over the land from the crag")

    def test_whether_a_pack_comes_is_settled_at_noon(self):
        s, rules = world(7)
        winter(s, rules, 12 * 60)
        self.assertNotIn("wolves_due", s)
        engine.step(s, rules)
        engine.step(s, rules)
        self.assertEqual(s["wolves_due"], {"day": 0, "come": True})                         # (in these rules a pack comes every winter night)
        events = steps(s, rules, 10 * 60 + 5)
        self.assertEqual([e["what"] for e in events if e["k"] == "wolves"][:1], ["came"])
        self.assertNotIn("wolves_due", s)
        quiet, rules2 = world(7)
        winter(quiet, rules2, 12 * 60)
        rules2["wolves"]["chance"] = {"shy": 0.0, "bold": 0.0}
        events = steps(quiet, rules2, 10 * 60 + 5)
        self.assertEqual([e for e in events if e["k"] == "wolves"], [])
        old, rules3 = world(7, marks=None)                                                  # a world without places: settled at nightfall, as it always was
        winter(old, rules3, 12 * 60)
        steps(old, rules3, 5)
        self.assertNotIn("wolves_due", old)
        self.assertEqual([e["what"] for e in steps(old, rules3, 10 * 60) if e["k"] == "wolves"][:1], ["came"])

    def test_a_pack_is_seen_from_the_crag_hours_before_dark(self):
        s, rules = world(7)
        winter(s, rules, 14 * 60)
        s["wolves_due"] = {"day": 0, "come": True}
        m, A = self.up(s, rules)
        cx, cy = s["center"]
        self.assertTrue(engine.wolf_weather(s, rules))
        events = steps(s, rules, 2)
        seen = next(e for e in events if e["k"] == "sighted")
        self.assertEqual((seen["bot"], seen["mark"], s["wolves_due"]["seen"], A["feel"][0]), ("b1", m["id"], "b1", "afraid"))
        self.assertEqual(engine.warned(s, rules), "b1")
        told = minds.situation(s, rules, "b3")
        self.assertIn(f"From the crag {A['name']} saw a pack of wolves in the hills today: they will come at nightfall. Whoever is alone outdoors tonight is in danger.", told)
        self.assertNotIn("watch", ids(s, rules, "b3"))                                      # no tower stands
        s["wall"] = {"box": [cx - 7, cy - 7, cx + 7, cy + 7], "parts": [{"kind": "tower", "tiles": [[cx + 7, cy + 7]], "need": {}, "work": 1, "progress": 1, "done": True}], "t": 0, "by": "b1", "closed": False}
        self.assertNotIn("watch", ids(s, rules, "b3"))                                      # not in the afternoon,
        self.assertIn("Whoever keeps watch at a tower then turns them back.", minds.situation(s, rules, "b3"))
        to(s, rules, rules["night"][0] - 100)
        s["wolves_due"] = {"day": engine.clock(s, rules)["day"], "come": True, "seen": "b1"}
        B = s["bots"]["b3"]
        B.update(pos=[cx + 5, cy + 5], task=None, hunger=5.0, energy=80.0)
        opt = next(o for o in engine.options(s, rules, "b3") if o["id"] == "watch")         # but from two hours before nightfall someone can stand ready
        self.assertEqual(opt["text"], "keep watch at the tower tonight: a pack was seen coming from the crag, and wolves turn back at once from a town that stands ready")
        self.assertGreater(minds.weigh(s, rules, B, opt), 60)
        self.assertEqual(minds.kind_text("watch", [opt], B), "go and keep watch at the tower tonight: a pack was seen coming from the crag, and wolves turn back from a town that stands ready")
        engine.command(s, rules, {"bot": "b3", "intent": "watch"})
        for b in s["bots"].values():
            if b["id"] != "b3":
                b.update(pos=[cx, cy], task={"kind": "rest", "arg": "", "path": [], "left": 10 ** 6, "wait": 0}, hunger=0.0, energy=50.0)
        events = steps(s, rules, 110)
        came = next(e for e in events if e["k"] == "wolves" and e["what"] == "came")
        self.assertTrue(came["ready"])
        self.assertEqual([e["what"] for e in events if e["k"] == "wolves"][:2], ["came", "turned"])
        self.assertTrue(all(b["task"] and b["task"]["kind"] == "rest" for b in s["bots"].values() if b["id"] != "b3"))       # nobody was woken: the town saw them coming

    def test_the_lookout_is_on_offer_on_a_winters_afternoon(self):
        s, rules = world(7)
        m = found(s, rules, "crag", by="b2")
        A = s["bots"]["b1"]
        A.update(pos=beside(s, rules, m, 4), task=None, been={m["id"]: s["tick"]})
        vid = f"outing:{m['id']}"
        self.assertNotIn(vid, ids(s, rules, "b1"))                                          # it has been up there today
        winter(s, rules, 13 * 60)
        A["been"][m["id"]] = s["tick"] - 300
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == vid)
        self.assertRegex(opt["text"], r"^climb the lookout crag, \d+ steps away, and look out over the land: on a winter's day a pack of wolves is seen from up there hours before dark$")
        self.assertRegex(minds.kind_text("place", [opt], A), r"^go out to a place the town knows of: climb the lookout crag \(\d+ steps away\) to see whether wolves will come tonight$")
        careful, bold = dict(A, traits=dict(A["traits"], careful=1.0)), dict(A, traits=dict(A["traits"], careful=0.0))
        self.assertGreater(minds.weigh(s, rules, careful, opt), minds.weigh(s, rules, bold, opt) + 40)       # the careful go
        to(s, rules, rules["night"][0] - 120)
        self.assertNotIn(vid, ids(s, rules, "b1"))                                          # not so late that one would not be home before dark


class Outposts(unittest.TestCase):
    def town(self, seed=7):
        s, rules = world(seed)
        s["age"] = 2
        return s, rules

    def test_out_where_the_land_gives_most(self):
        s, rules = self.town()
        w = s["size"][0]
        reach = engine._land(s, rules)[2]
        water = rules["terrain"]["water"]["char"]
        rule = rules["outposts"]
        for kind, what in (("jetty", "fish"), ("lodge", "tree"), ("quarry", "boulder")):
            site = engine._site_for(s, rules, kind)
            self.assertIsNotNone(site, kind)
            x, y = site
            self.assertTrue(rule["from"] <= reach[y * w + x] <= rule["to"], (kind, reach[y * w + x]))       # a good way out, where one can walk to
            near = sum(1 for k, n in s["nodes"].items() if n["kind"] == what and abs(int(k.split(",")[0]) - x) <= rule["within"] and abs(int(k.split(",")[1]) - y) <= rule["within"])
            self.assertGreaterEqual(near, rule["least"], kind)                                              # among what it is for
            self.assertNotIn(f"{x},{y}", s["nodes"])
            self.assertNotEqual(s["rows"][y][x], water)
            if kind == "jetty":
                self.assertTrue(any(s["rows"][y + dy][x + dx] == water for dx, dy in engine.SIDES))           # a jetty on the shore
            self.assertEqual(engine._site_for(s, rules, kind), site)                                        # (asked twice, the same place)

    def test_once_it_is_a_town(self):
        s, rules = self.town()
        for i, kind in enumerate(("shelter", "store", "field", "workshop", "well", "meeting_place", "weaver")):
            stands(s, kind, (3 * (i % 4) - 5, 4 + 3 * (i // 4)))
        self.assertTrue({"jetty", "lodge", "quarry"} <= set(engine._lacks(s, rules)))
        A = s["bots"]["b1"]
        A["pack"] = {"wood": 6, "stone": 3, "food": 2}
        opts = {o["id"]: o for o in engine.options(s, rules, "b1")}
        self.assertEqual(opts["build:jetty"]["text"], "start building a jetty with a boat, out where the fish stand: whoever fishes near it catches more (the town has 0)")
        self.assertIn("a jetty (16 wood)", minds.could_use(s, rules))
        self.assertGreater(minds._wanted(s, rules)["jetty"], 20)
        s["age"] = 1
        self.assertFalse({"jetty", "lodge", "quarry"} & set(engine._lacks(s, rules)))       # a village builds none
        s["age"] = 2
        early = dict(rules, since={"outposts": s["tick"] + 10})                              # nor does a world from before, in its past
        self.assertFalse({"jetty", "lodge", "quarry"} & set(engine._lacks(s, early)))

    def test_more_comes_of_the_work_near_one(self):
        s, rules = self.town()
        site = engine._site_for(s, rules, "lodge")
        lodge = stands(s, "lodge", (site[0] - s["center"][0], site[1] - s["center"][1]))
        self.assertEqual(engine.outposts(s, rules), [(lodge["pos"], "tree")])
        r = rules["outposts"]["reach"]
        tree = min((k for k, n in s["nodes"].items() if n["kind"] == "tree" and abs(int(k.split(",")[0]) - site[0]) <= r and abs(int(k.split(",")[1]) - site[1]) <= r),
                   key=lambda k: abs(int(k.split(",")[0]) - site[0]) + abs(int(k.split(",")[1]) - site[1]))
        tx, ty = (int(v) for v in tree.split(","))
        A = s["bots"]["b1"]
        A.update(pos=list(lodge["pos"]), pack={}, task=None)
        stands(s, "store", (0, 3), done=False, progress=0.0, need={"wood": 9})              # something waits for wood
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "gather:wood")
        self.assertIn("out by the lodge, where more comes of it", opt["text"])
        events = go(s, rules, "b1", "gather:wood")
        self.assertEqual(next(e for e in events if e["k"] == "done")["got"], 8)             # two at a stroke instead of one, and twice the load: eight logs from one walk
        far = min((k for k, n in s["nodes"].items() if n["kind"] == "tree" and n["stock"] > 0 and (abs(int(k.split(",")[0]) - site[0]) > r + 6 or abs(int(k.split(",")[1]) - site[1]) > r + 6)),
                  key=lambda k: abs(int(k.split(",")[0]) - s["center"][0]) + abs(int(k.split(",")[1]) - s["center"][1]))
        fx, fy = (int(v) for v in far.split(","))
        A.update(pos=[fx, fy], pack={}, task=None)
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "gather:wood")
        self.assertNotIn("lodge", opt["text"])                                              # far from it, a tree is a tree
        events = go(s, rules, "b1", "gather:wood")
        self.assertEqual(next(e for e in events if e["k"] == "done")["got"], 4)

    def test_the_wall_is_not_drawn_round_an_outpost_and_nothing_is_built_on_a_place(self):
        s, rules = self.town()
        for i, kind in enumerate(("shelter", "store", "workshop", "well")):
            stands(s, kind, (3 * i - 5, 3))
        box = engine._plan_wall(s, rules)["box"]
        site = engine._site_for(s, rules, "quarry")
        stands(s, "quarry", (site[0] - s["center"][0], site[1] - s["center"][1]))
        self.assertEqual(engine._plan_wall(s, rules)["box"], box)
        for m in s["marks"].values():                                                       # a place, known or not: nothing is built on it or right beside it
            for kind in ("shelter", "field"):
                rows = [list(r) for r in s["rows"]]
                spot = engine._site_for(s, rules, kind)
                self.assertTrue(spot is None or max(abs(spot[0] - m["pos"][0]), abs(spot[1] - m["pos"][1])) > 1)
        m = place(s, "stones")
        cx, cy = s["center"]
        s["center"] = [m["pos"][0] + 1, m["pos"][1]]                                        # (were the town's middle right there)
        engine._memo.clear()
        spot = engine._site_for(s, rules, "store")
        self.assertGreater(max(abs(spot[0] - m["pos"][0]), abs(spot[1] - m["pos"][1])), 1)


    def test_an_outpost_cuts_no_ground_off_and_nothing_is_built_where_a_bridge_lands(self):
        for seed in (3, 7, 11):
            s, rules = self.town(seed)
            w = s["size"][0]
            for kind in ("jetty", "lodge", "quarry"):
                site = engine._site_for(s, rules, kind)
                if site:                                                                    # (nobody walks through a building: what lies beyond it must stay within reach)
                    walk = engine._ground(s, rules)
                    self.assertEqual(engine._cut_off(s, walk, {site[1] * w + site[0]}), set(), (seed, kind, site))
        s, rules = self.town()
        cx, cy = s["center"]
        free = engine._site_for(s, rules, "store")
        stands(s, "bridge", (free[0] - cx - 1, free[1] - cy), span=[[free[0], free[1]]], far=[free[0] + 1, free[1]], to="island", saves=0)       # (were a bridge to land right there)
        spot = engine._site_for(s, rules, "store")
        self.assertGreater(abs(spot[0] - free[0]) + abs(spot[1] - free[1]), 1)              # the store goes elsewhere
        self.assertGreater(abs(spot[0] - free[0] - 1) + abs(spot[1] - free[1]), 1)


class Words(WithThoughts):
    def found_by(self, kind="spring", names=("Steamwater.",)):
        town = self.town()
        s = town.state
        a = sorted(s["bots"], key=lambda k: int(k[1:]))[0]
        m = place(s, kind)
        self.fake.names = list(names)
        self.fake.lean = {"sleep": 0, "work": 5}
        start = beside(s, RULES, m, 4)
        dist, prev = engine.reach(s, RULES, start)
        s["bots"][a].update(pos=start, task={"kind": "idle", "arg": "", "path": engine._way(s, prev, m["pos"]), "left": 2, "wait": 0})
        town.record._snapshot(s)
        for _ in range(60):
            town.turn()
            if any(e.get("mark") for e in self.events(town, "named")) or (not names and "found" in m and _ > 30):
                town.turn()                    # (and one more, in which the thought layer hears of the name)
                town.turn()
                break
        asked = [c["messages"][-1]["content"] for c in self.chats() if "It is" in c["messages"][-1]["content"] and "to name" in c["messages"][-1]["content"]]
        return town, s, a, m, asked

    def test_whoever_finds_a_place_names_it(self):
        town, s, a, m, asked = self.found_by()
        A = s["bots"][a]
        way = engine.compass(s["center"], m["pos"])
        self.assertEqual([(e["bot"], e["mark"], e["kind"], e["name"]) for e in self.events(town, "named")], [(a, m["id"], "spring", "Steamwater")])
        self.assertEqual(m["name"], "Steamwater")
        self.assertTrue(asked[0].endswith(f"\n\n{A['name']} has just found a hot spring to the {way} of the town, where nobody from the town had been. It is {A['name']}'s to name. "
                                          f"{A['name']} gives it a name, as one names a place one is fond of. Answer with that name, two or three words."), asked[0][-300:])
        mem = [x["text"] for x in self.thoughts.memory.recent(a, s["tick"], kinds=["event"])]
        self.assertIn(f"I found a hot spring to the {way} of the town, where nobody had been before me.", mem)
        self.assertIn("I called the hot spring I found “Steamwater”.", mem)
        self.assertEqual(engine.mark_name(RULES, m), "Steamwater, the hot spring")
        self.assertIn(f"Out there the town knows of Steamwater, the hot spring to the {way}.", minds.situation(s, RULES, a, full=True))
        frame = server.frame(s, RULES, nodes=True)
        self.assertEqual(frame["places"][0]["name"], "Steamwater")
        card = story.place(town.record, s, RULES, m["id"])
        self.assertEqual((card["name"], card["by"], card["named_by"], card["way"], card["a"], card["been"]), ("Steamwater", a, a, way, "a hot spring", []))
        self.assertTrue(card["gives"].startswith("A bath in it takes cold and wet out of the bones"))
        land = story.land(s, RULES)
        self.assertEqual((land["there"], [p["name"] for p in land["places"]]), (len(s["marks"]), ["Steamwater"]))
        cards = [c for c in story.cards(town.record, 0, s["tick"]) if c["kind"] == "discovered"]              # the story tells of it, with the name it got that day
        self.assertEqual([(c["bot"], c["mark"], c["what"], c["way"], c["name"], c["pos"]) for c in cards], [(a, m["id"], "spring", way, "Steamwater", m["pos"])])
        self.assertIn([m["found"]["t"], "discovered"], story.pins(town.record, 0, s["tick"]))                    # and the time ribbon has a mark for it
        life = [(e["k"], e.get("what"), e.get("name", "")) for e in story.life(town.record, a, s["tick"])["events"] if e["k"] in ("discovered", "named")]
        self.assertEqual(life, [("named", "spring", "Steamwater"), ("discovered", "spring", "")])                # and so does its finder's life (the newest first)

    def test_a_name_that_only_says_what_it_is_is_asked_for_once_more(self):
        town, s, a, m, asked = self.found_by("greattree", ("The Giant Tree.", "Old Greybark."))
        self.assertEqual([e["name"] for e in self.events(town, "named") if e.get("mark")], ["Old Greybark"])
        self.assertEqual(len(asked), 2)
        self.assertTrue(asked[1].endswith("That only says what it is. Give it a name of its own, one without the words “giant” and “tree”."), asked[1][-120:])
        for name, kind, plain in (("The Hot Spring", "spring", True), ("The Old Stones", "stones", True), ("The Bee Tree", "beetree", True), ("The Lookout Crag", "crag", True),
                                  ("Steamwater", "spring", False), ("The Sleeping Giants", "stones", False), ("The Humming Oak", "beetree", False), ("Windy Seat", "crag", False)):
            self.assertEqual(society.nameless(name, kind), plain, name)
        self.assertEqual(society.name_again("The Warm Well", "spring"), " It is a hot spring, not a well: the name must not say “well”.")
        self.assertEqual(society.name_again("The Spring Nest", "shelter"), "")              # (a spring, a tree, a stone are anybody's words)
        self.assertEqual(society.name_again("The Crag House", "house"), " It is a house, not a crag: the name must not say “crag”.")

    def test_what_was_found_is_on_the_finders_mind_until_it_is_told(self):
        town, s, a, m, asked = self.found_by()
        b = next(k for k in sorted(s["bots"]) if k != a)
        A, B = s["bots"][a], s["bots"][b]
        topics = {k: (wgt, text) for wgt, k, text, _ in self.thoughts._topics(s, RULES, A, B)}
        way = engine.compass(s["center"], m["pos"])
        self.assertEqual(topics["a find"], (16, f"{A['name']} has found Steamwater, the hot spring to the {way} of the town, where nobody had been. Its water is warm: a bath there takes the cold out of the bones. "
                                                f"{A['name']} tells {B['name']} about it."))
        self.assertNotIn("a find", {k for _, k, _, _ in self.thoughts._topics(s, RULES, B, A)})       # (it is the finder's to tell)
        ring = place(s, "stones")
        engine._find(s, RULES, B, ring, [])
        topics = {k: text for _, k, text, _ in self.thoughts._topics(s, RULES, A, B)}
        self.assertIn("stand old stones in a ring, set there long before the town. Who set them there, and what for? The two wonder about it.", topics["the old stones"])


class FromBefore(unittest.TestCase):
    older = test_wild.Before.older

    def test_a_world_made_while_this_version_was_being_built_gets_the_numbers_that_came_late(self):
        with folder(self) as tmp:
            rules = still()
            del rules["marks"]["walk_again"], rules["assembly"]["earshot"]                  # as the rules stood on an afternoon in between
            rules["marks"]["again"] = 1440
            del rules["wolves"]                                                             # (and a part its maker left out)
            engine._memo.clear()
            rec, s = record.Record.create(os.path.join(tmp, "between.db"), 7, rules, "Between")
            self.addCleanup(rec.close)
            self.assertFalse(rec.engine_changed(host.RULES))                                # it is of this engine: no "made by an earlier version"
            self.assertEqual(sorted(rec.completed(host.RULES)), ["assembly.earshot", "marks.walk_again"])
            now = rec.rules()
            self.assertEqual((now["marks"]["walk_again"], now["assembly"]["earshot"], now["marks"]["again"]), (2880, 32, 1440))      # what it lacked; what it has stays
            self.assertNotIn("wolves", now)
            self.assertNotIn("since", now)
            self.assertEqual(rec.completed(host.RULES), [])                                 # once

    def test_a_world_from_before_gets_its_places_and_its_outposts(self):
        with folder(self) as tmp:
            rec, s = self.older(tmp, record.ADDED[19], 18)
            self.addCleanup(rec.close)
            self.assertEqual((s.get("marks"), s.get("seen"), "marks" in s["seeded"]), (None, None, False))
            rules = rec.rules()
            self.assertFalse({"marks", "outposts"} & set(rules) or {"honey", "loose"} & set(rules["nodes"]) or {"jetty", "lodge", "quarry"} & set(rules["buildings"]))
            explore = next(o for o in engine.options(dict(s, bots={k: dict(b, task=None, pause=0, walked=-10 ** 9) for k, b in s["bots"].items()}), rules, "b1") if o["id"] == "explore")
            self.assertEqual(explore["text"], "walk off and look around")                   # as it was
            t0 = rec.last_tick()
            past = engine.digest(rec.state_at(t0 - 500))
            self.assertTrue(rec.engine_changed(host.RULES))
            rules = rec.rules()
            self.assertTrue({"marks", "outposts"} <= set(rules) and {"honey", "loose"} <= set(rules["nodes"]) and {"jetty", "lodge", "quarry"} <= set(rules["buildings"]))
            self.assertEqual((rules["since"]["marks"], rules["since"]["outposts"]), (t0, t0))               # from now on: its past plays as it was
            self.assertEqual(engine.digest(rec.state_at(t0 - 500)), past)
            self.assertIn("marks", host.new_land(rec, s))
            self.assertEqual(sorted(m["kind"] for m in s["marks"].values()), sorted(["spring", "stones", "greattree", "beetree", "crag"]))
            self.assertTrue(all(abs(m["pos"][0] - b["pos"][0]) + abs(m["pos"][1] - b["pos"][1]) >= 5 for m in s["marks"].values() for b in s["buildings"].values()))      # none where something stands
            self.assertEqual(len(s["seen"]), 9)
            self.assertEqual(host.new_land(rec, s), [])                                     # once
            town = runner.Town(rec, s, minds.Scripted(5))
            for _ in range(rules["day"]):
                town.turn()
            self.assertEqual(engine.digest(rec.latest()), engine.digest(s))                 # kept with the world: its past played again has them too
            self.assertEqual(engine.digest(rec.state_at(t0 + 700)), engine.digest(rec.state_at(t0 + 700)))


if __name__ == "__main__":
    unittest.main()
