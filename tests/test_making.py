"""Things to make: reeds, clay and ore on the land; a weaver, a kiln and a smithy; tools that make work quicker and
wear out; clothes against the cold and the rain; practice that makes a trade; and nothing made that nobody needs."""
import json, os, tempfile, unittest
from pathlib import Path
from town import bots as botlib
from town import engine, host, mapgen, minds, record, runner, server, story

RULES = json.loads((Path(__file__).resolve().parent.parent / "town" / "rules.json").read_text())


def still(rules=RULES):
    r = json.loads(json.dumps(rules))
    r.pop("weather", None)
    return r


def world(seed=3, **changes):
    rules = still()
    rules.update(changes)
    engine._memo.clear()
    s = engine.new_world(seed, rules)
    for b in s["bots"].values():
        b.update(task=None, hunger=5.0, energy=95.0)
    return s, rules


def stands(s, kind, at, hid=None):
    """A finished building of this kind, `at` steps from the town's middle."""
    hid = hid or f"h9{len(s['buildings'])}"
    cx, cy = s["center"]
    s["buildings"][hid] = {"id": hid, "kind": kind, "pos": [cx + at[0], cy + at[1]], "done": True, "progress": 9999.0, "by": "b1", "since": 0, "name": "", "touched": 0}
    if kind == "store":
        s["buildings"][hid]["goods"] = {}
    engine._memo.clear()
    return s["buildings"][hid]


def ids(s, rules, bid):
    return [o["id"] for o in engine.options(s, rules, bid)]


def do(s, rules, bid, intent, most=600):
    """Choose it and let time pass until the task is over; returns what happened."""
    out = engine.command(s, rules, {"bot": bid, "intent": intent})
    assert out[0]["k"] == "choose", out
    for _ in range(most):
        out += engine.step(s, rules)
        if s["bots"][bid]["task"] is None:
            break
    return out


class Land(unittest.TestCase):
    def test_reeds_clay_and_ore_are_on_the_land_and_the_trees_stand_where_they_stood(self):
        s, rules = world(7)
        kinds = {}
        for n in s["nodes"].values():
            kinds[n["kind"]] = kinds.get(n["kind"], 0) + 1
        self.assertTrue(all(kinds.get(k, 0) >= 4 for k in ("reeds", "clay", "ore")), kinds)       # a few places of each at the least
        self.assertEqual(s["seeded"], ["reeds", "clay", "ore", "sheep", "marks", "ways"])       # (and wild sheep on its far meadows, and places nobody knows of yet; and no way runs under anything)
        water = rules["terrain"]["water"]["char"]
        for key, n in s["nodes"].items():
            x, y = (int(v) for v in key.split(","))
            if n["kind"] == "reeds":                   # at the shore
                self.assertTrue(any(s["rows"][y + dy][x + dx] == water for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + dx < 64 and 0 <= y + dy < 64))
            elif n["kind"] in ("clay", "ore"):
                self.assertEqual(s["rows"][y][x], rules["terrain"]["soil" if n["kind"] == "clay" else "rock"]["char"])
        old = still()                                  # the rules of a world from before: the same seed gave the same trees, berries, boulders and fish
        for k in ("reeds", "clay", "ore"):
            del old["nodes"][k]
        del old["islet"]                               # (and no island was put into its water)
        del old["flocks"]                              # (nor sheep on its meadows)
        del old["marks"]                               # (nor places to find)
        del old["crops"]                               # (and a way could still run under a field)
        before = engine.new_world(7, old)
        isle = {f"{x},{y}" for y in range(64) for x in range(64) if s["rows"][y][x] != before["rows"][y][x]}
        self.assertEqual({k: n for k, n in s["nodes"].items() if n["kind"] not in ("reeds", "clay", "ore") and k not in isle}, before["nodes"])
        self.assertEqual((before["seeded"], [b["name"] for b in before["bots"].values()]), ([], [b["name"] for b in s["bots"].values()]))

    def test_a_world_from_before_gets_them_once(self):
        with tempfile.TemporaryDirectory() as d:
            old = still()
            for k in ("reeds", "clay", "ore"):
                del old["nodes"][k]
            for k in ("weaver", "kiln", "smithy"):
                del old["buildings"][k]
            for k in ("make", "tools", "tiers", "clothes", "skills"):
                del old[k]
            rec, state = record.Record.create(os.path.join(d, "old.db"), 7, old)
            try:
                del state["seeded"]
                state["buildings"]["h1"] = {"id": "h1", "kind": "shelter", "pos": [10, 10], "done": True, "progress": 9.0, "by": "b1", "since": 0, "name": ""}
                rec._snapshot(state)
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '11')")
                self.assertTrue(rec.engine_changed(host.RULES))
                rules = rec.rules()
                self.assertTrue(all(k in rules for k in ("make", "tools", "tiers", "clothes", "skills")) and "weaver" in rules["buildings"] and "ore" in rules["nodes"])
                self.assertEqual(rules["since"]["make"], rec.last_tick())              # they hold from now on: its past plays as it was
                self.assertIsNone(engine.since(rules, "skills", rec.last_tick() - 1))
                self.assertEqual(host.new_land(rec, state), ["reeds", "clay", "ore", "sheep", "marks", "ways"])      # (and the places nobody knows of yet: see test_land; and what ran under a field is taken up: see test_growth)
                new = engine.new_world(7, still(host.RULES))["nodes"]
                mine = {k: n["kind"] for k, n in state["nodes"].items() if n["kind"] in ("reeds", "clay", "ore")}
                fresh = {k: n["kind"] for k, n in new.items() if n["kind"] in ("reeds", "clay", "ore")}
                self.assertTrue(len(mine) >= 12 and len(set(mine.items()) & set(fresh.items())) >= 0.9 * len(fresh), (len(mine), len(fresh)))      # where a new world of its seed has them
                self.assertNotIn("10,10", mine)                                        # and never where something stands
                self.assertEqual(host.new_land(rec, state), [])                        # once
                town = runner.Town(rec, state, minds.Scripted(5))
                for _ in range(30):
                    town.turn()
                self.assertEqual(engine.digest(rec.latest()), engine.digest(state))    # kept with the world: the past played again has them too
            finally:
                rec.close()


class Fetching(unittest.TestCase):
    def test_material_is_fetched_only_while_something_waits_for_it(self):
        s, rules = world(7)
        a = "b1"
        self.assertFalse([i for i in ids(s, rules, a) if i in ("gather:reeds", "gather:clay", "gather:ore")])       # a camp has no use for reeds
        stands(s, "store", (2, 2)); stands(s, "workshop", (-2, 2))
        self.assertIn("gather:reeds", ids(s, rules, a))                                # a weaver could be built now, and it takes reeds
        opt = next(o for o in engine.options(s, rules, a) if o["id"] == "gather:reeds")
        self.assertEqual(opt["group"], "material")
        self.assertIn("the town needs reeds for a weaver", opt["brief"])
        self.assertNotIn("gather:ore", ids(s, rules, a))                               # nothing asks for ore yet
        self.assertNotIn("build:smithy", ids(s, rules, a))                             # and a smithy needs a kiln to stand first
        s["bots"][a]["pack"] = {"wood": 3}
        self.assertIn("build:weaver", ids(s, rules, a))
        self.assertNotIn("build:kiln", ids(s, rules, a))                               # a kiln needs a well
        stands(s, "well", (0, -3))
        s["bots"][a]["pack"] = {"stone": 3}
        self.assertIn("build:kiln", ids(s, rules, a))
        text = minds.kind_text("material", [opt], s["bots"][a])
        self.assertTrue(text.startswith("fetch material for making things: cut reeds"), text)


class Tools(unittest.TestCase):
    def town(self):
        s, rules = world(7)
        stands(s, "store", (2, 2), "h80")["goods"].update(wood=20, stone=20)
        stands(s, "workshop", (-2, 2), "h81")
        return s, rules

    def test_a_tool_for_whoever_really_does_the_work(self):
        s, rules = self.town()
        a = "b1"
        A = s["bots"][a]
        self.assertFalse([i for i in ids(s, rules, a) if i.startswith("make:")])       # it has cut no wood yet: no axe for it
        A["skill"] = {"wood": rules["tiers"]["stone"]["after"]}
        opt = next(o for o in engine.options(s, rules, a) if o["id"] == "make:axe:stone")
        he = botlib.pro(A)
        self.assertEqual(opt["text"], f"make {he['himself']} a stone axe at the workshop: with it {he['he']} cuts wood a third faster (takes 2 wood and 2 stone)")
        self.assertEqual(opt["group"], "make")
        self.assertEqual(minds.kind_text("make", [opt], A), f"make something: make {he['himself']} a stone axe at the workshop")
        s["buildings"]["h80"]["goods"].update(stone=1)                                  # without the materials at hand there is nothing to choose
        self.assertNotIn("make:axe:stone", ids(s, rules, a))
        s["buildings"]["h80"]["goods"].update(stone=20)
        child = s["bots"]["b2"]
        child.update(born=s["tick"] - 3 * rules["day"], skill={"wood": 50})
        self.assertFalse([i for i in ids(s, rules, "b2") if i.startswith("make:")])     # (a child makes nothing)

    def test_making_it_takes_time_and_materials_and_then_it_is_its_own(self):
        s, rules = self.town()
        a = "b1"
        A = s["bots"][a]
        A["skill"] = {"wood": 12}
        events = do(s, rules, a, "make:axe:stone")
        made = [e for e in events if e["k"] == "made"]
        self.assertEqual((made[0]["what"], made[0]["tier"], made[0]["at"], made[0]["first"]), ("axe", "stone", "h81", True))
        self.assertEqual(A["tools"], {"axe": ["stone", rules["tiers"]["stone"]["uses"]]})
        self.assertEqual(s["buildings"]["h80"]["goods"], {"wood": 18, "stone": 18})     # taken from the store's yard
        self.assertEqual(A["pos"], s["buildings"]["h81"]["pos"])
        self.assertGreaterEqual(made[0]["t"] - events[0]["t"], rules["tiers"]["stone"]["time"])
        self.assertEqual(A["skill"]["stone"], 1)                                        # (making it is a mason's practice)
        self.assertNotIn("make:axe:stone", ids(s, rules, a))                            # it has one now
        self.assertIn("has a stone axe.", minds.situation(s, rules, a))
        again = do(s, rules, "b2", "gather:wood") and None
        s["bots"]["b2"]["skill"] = {"wood": 12}
        second = [e for e in do(s, rules, "b2", "make:axe:stone") if e["k"] == "made"][0]
        self.assertNotIn("first", second)                                              # the town's first is told; the second is an axe

    def test_with_it_the_work_goes_faster_and_it_wears_out(self):
        s, rules = self.town()
        a, b = "b1", "b2"
        A, B = s["bots"][a], s["bots"][b]
        A["tools"] = {"axe": ["stone", 3]}
        self.assertEqual((engine.pace(s, rules, A, "wood"), engine.pace(s, rules, B, "wood"), engine.pace(s, rules, A, "stone")), (1.35, 1.0, 1.0))
        time = rules["nodes"]["tree"]["time"]
        self.assertEqual((engine._takes(s, rules, A, "wood", time), engine._takes(s, rules, B, "wood", time)), (11, 15))
        A["tools"] = {"axe": ["iron", 300]}
        self.assertEqual(engine._takes(s, rules, A, "wood", time), 8)
        A["tools"] = {"axe": ["stone", 3]}
        B["pos"] = list(A["pos"])
        fast = do(s, rules, a, "gather:wood")
        slow = do(s, rules, b, "gather:wood")
        got = lambda ev, bid: next(e for e in ev if e["k"] == "done" and e["bot"] == bid)
        self.assertEqual((got(fast, a)["got"], got(slow, b)["got"]), (4, 4))
        self.assertLess(got(fast, a)["t"] - fast[0]["t"], got(slow, b)["t"] - slow[0]["t"])
        broke = [e for e in fast if e["k"] == "broke"]
        self.assertEqual((broke[0]["tool"], broke[0]["tier"], A.get("tools")), ("axe", "stone", {}))      # three more trees, and it broke
        self.assertEqual((A["skill"]["wood"], B["skill"]["wood"]), (4, 4))             # and every tree is practice

    def test_iron_for_whoever_does_a_great_deal_of_it_once_there_is_a_smithy(self):
        s, rules = self.town()
        a = "b1"
        A = s["bots"][a]
        A.update(skill={"wood": 80}, tools={"axe": ["stone", 40]})
        self.assertFalse([i for i in ids(s, rules, a) if i.startswith("make:axe")])     # it has its axe of stone, and no smithy stands
        stands(s, "kiln", (4, -2), "h82"); stands(s, "smithy", (-4, -2), "h83")
        self.assertNotIn("make:axe:iron", ids(s, rules, a))                             # no iron at hand
        self.assertIn("gather:ore", ids(s, rules, a))                                   # but now ore is worth fetching
        s["buildings"]["h80"]["goods"].update(ore=6)
        self.assertIn("make:iron", ids(s, rules, a))
        made = [e for e in do(s, rules, a, "make:iron") if e["k"] == "made"]
        self.assertEqual((made[0]["what"], made[0]["n"], A["pack"].get("iron")), ("iron", 1, 1))
        do(s, rules, a, "make:iron")
        self.assertIn("make:axe:iron", ids(s, rules, a))
        do(s, rules, a, "make:axe:iron")
        self.assertEqual(A["tools"]["axe"], ["iron", rules["tiers"]["iron"]["uses"]])
        self.assertAlmostEqual(engine.pace(s, rules, A, "wood"), 1.8 * 1.1)             # and it is practised by now
        B = s["bots"]["b2"]
        B["skill"] = {"wood": 20}                                                       # twenty trees are not enough for iron: stone for that one
        s["buildings"]["h80"]["goods"].update(iron=4)
        self.assertEqual([i for i in ids(s, rules, "b2") if i.startswith("make:axe")], ["make:axe:stone"])


class Clothes(unittest.TestCase):
    def town(self, **goods):
        s, rules = world(7, weather={"wet": 0.0, "cold": 1.0, "storm": 1.0, "kind": "usual"})
        stands(s, "store", (2, 2), "h80")["goods"].update(goods)
        stands(s, "workshop", (-2, 2), "h81"); stands(s, "weaver", (2, -3), "h84")
        return s, rules

    def test_cloth_from_reeds_and_clothes_from_cloth(self):
        s, rules = self.town(reeds=12)
        a = "b1"
        A = s["bots"][a]
        self.assertEqual([i for i in ids(s, rules, a) if i.startswith("make:")], ["make:cloth"])       # no cloth yet: that comes first
        made = [e for e in do(s, rules, a, "make:cloth") if e["k"] == "made"][0]
        self.assertEqual((made["what"], made["n"], made["first"], A["pack"]["cloth"], s["buildings"]["h80"]["goods"]["reeds"]), ("cloth", 1, True, 1, 8))
        do(s, rules, a, "make:cloth")
        self.assertIn("make:hat", ids(s, rules, a))                                    # two cloth: a hat (in spring; a cloak takes four)
        events = do(s, rules, a, "make:hat")
        self.assertEqual(sorted(A["wear"]), ["hat"])
        hue, until = A["wear"]["hat"]
        self.assertTrue(0 <= hue < 360 and until == [e for e in events if e["k"] == "made"][0]["t"] + rules["clothes"]["hat"]["days"] * rules["day"])
        self.assertNotIn("cloth", A["pack"])
        self.assertIn("wears a hat.", minds.situation(s, rules, a))
        self.assertEqual(engine.wears(A), {"hat": hue})

    def test_what_they_are_good_for(self):
        s, rules = self.town()
        a, b = "b1", "b2"
        A, B = s["bots"][a], s["bots"][b]
        A["wear"] = {"cloak": [200, 10 ** 9], "scarf": [30, 10 ** 9]}
        self.assertEqual((engine._warmth(rules, A), engine._warmth(rules, B)), ((0.4, True), (1.0, False)))
        for seed_tick in range(s["tick"], s["tick"] + 400 * engine.BLOCK, engine.BLOCK):       # a cold night, and a rainy day
            sky = engine.weather(dict(s, tick=seed_tick), rules)
            if sky["cold"]:
                break
        s["tick"] = seed_tick
        for x in (A, B):
            x.update(home=None, health=80.0, hunger=10.0, task=None)
        for _ in range(100):
            if not engine.weather(s, rules)["cold"]:
                break
            engine.step(s, rules)
        self.assertLess(80.0 - A["health"], 0.45 * (80.0 - B["health"]))                # the cold costs the one in cloak and scarf less than half
        self.assertGreater(80.0 - B["health"], 0.5)
        for seed_tick in range(s["tick"], s["tick"] + 2000 * engine.BLOCK, engine.BLOCK):
            if engine.weather(dict(s, tick=seed_tick), rules)["sky"] == "rain":
                break
        s["tick"] = seed_tick
        for x in (A, B):
            x.update(feel=None, likes="a quiet day")
        engine.step(s, rules)
        self.assertEqual((A.get("feel"), B["feel"][0]), (None, "soaked"))               # and the rain runs off it

    def test_whoever_has_been_freezing_thinks_of_a_cloak_first(self):
        s, rules = self.town(cloth=8, wood=20, stone=20)
        s["tick"] += 15 * rules["day"]                                                 # autumn: the cloak is the garment of the season
        self.assertEqual(engine.clock(s, rules)["season"], "autumn")
        a = "b1"
        A = s["bots"][a]
        A.update(skill={"wood": 12}, born=A["born"] - 0)
        made = [o for o in engine.options(s, rules, a) if o["id"].startswith("make:")]
        self.assertEqual([o["id"] for o in made][:2], ["make:axe:stone", "make:cloak"])   # a tool for its hands first, as a rule
        self.assertNotIn("freezing", made[1]["text"])
        A["chilled"] = s["tick"] - 100                                                  # the cold has bitten it last night
        made = [o for o in engine.options(s, rules, a) if o["id"].startswith("make:")]
        self.assertEqual([o["id"] for o in made][:2], ["make:cloak", "make:axe:stone"])
        he = botlib.pro(A)
        self.assertEqual(made[0]["text"], f"sew a cloak for {he['himself']} at the weaver's: {he['he']} has been freezing, and it halves what the cold costs and keeps the rain off (takes 4 cloth)")
        A["chilled"] = s["tick"] - 2 * rules["day"]                                     # (long ago: forgotten)
        self.assertEqual([o["id"] for o in engine.options(s, rules, a) if o["id"].startswith("make:")][0], "make:axe:stone")

    def test_they_wear_out(self):
        s, rules = self.town()
        A = s["bots"]["b1"]
        day = rules["day"]
        A["wear"] = {"hat": [120, s["tick"] + 2 * day]}
        events = []
        for _ in range(3 * day):
            events += engine.step(s, rules)
        gone = [e for e in events if e["k"] == "wornout"]
        self.assertEqual((gone[0]["bot"], gone[0]["what"], A["wear"]), ("b1", "hat", {}))
        self.assertTrue(2 * day <= gone[0]["t"] - (s["tick"] - 3 * day) <= 3 * day)

    def test_something_for_a_friend_is_carried_over(self):
        s, rules = self.town(cloth=6)
        a, b = "b1", "b2"
        A, B = s["bots"][a], s["bots"][b]
        A["wear"] = {k: [10, 10 ** 9] for k in rules["clothes"]}                        # it is clothed itself
        self.assertFalse([i for i in ids(s, rules, a) if i.startswith("make:")])        # and has no friend yet who isn't
        A["bonds"][b] = {"k": 0.8, "l": 0.6}
        B["bonds"][a] = {"k": 0.8, "l": 0.6}
        gift = [i for i in ids(s, rules, a) if i.startswith("make:")]
        self.assertEqual(gift, [f"make:hat:{b}"])
        opt = next(o for o in engine.options(s, rules, a) if o["id"] == gift[0])
        self.assertEqual(opt["text"], f"make a hat for {B['name']}, who has none: it keeps the rain off")
        liked = B["bonds"][a]["l"]
        events = do(s, rules, a, gift[0])
        made = [e for e in events if e["k"] == "made"][0]
        gave = [e for e in events if e["k"] == "gave"][0]
        self.assertEqual((made["for"], gave["bot"], gave["to"], gave["what"]), (b, a, b, "hat"))
        self.assertGreater(gave["t"], made["t"])                                       # made at the weaver's, then brought over
        self.assertEqual((sorted(B["wear"]), "gift" in A), (["hat"], False))
        self.assertEqual(B["feel"][0], "touched")
        self.assertIn(f"is touched: {A['name']} made {botlib.pro(B)['him']} a hat", minds.body(B))
        self.assertGreater(B["bonds"][a]["l"], liked + 0.1)
        # something comes between: what was made is still brought, later; and if the friend is gone, its maker wears it
        s2, rules2 = self.town(cloth=6)
        A2, B2 = s2["bots"][a], s2["bots"][b]
        A2["wear"] = {k: [10, 10 ** 9] for k in rules2["clothes"] if k != "hat"}
        A2.update(gift=["hat", 40, 10 ** 9], gift_for=b)
        opt = next(o for o in engine.options(s2, rules2, a) if o["id"] == f"give:{b}")
        self.assertEqual((opt["thing"], opt["text"]), ("hat", f"bring {B2['name']} the hat {botlib.pro(A2)['he']} made for {botlib.pro(B2)['him']}"))
        later = do(s2, rules2, a, f"give:{b}")
        self.assertEqual(([e["what"] for e in later if e["k"] == "gave"], sorted(B2["wear"]), "gift" in A2), (["hat"], ["hat"], False))
        A2.update(gift=["hat", 40, 10 ** 9], gift_for="b99")
        s2["tick"] = (s2["tick"] // rules2["day"] + 1) * rules2["day"] - 1
        engine.step(s2, rules2)
        self.assertEqual((sorted(A2["wear"]), "gift" in A2), (["cloak", "hat", "scarf"], False))
        greet = [e for e in events if e["k"] == "greet"][0]
        self.assertEqual((greet["a"], greet["b"], greet["gift"], greet["thing"]), (a, b, True, "hat"))       # (so that what the two say is about the hat, not about food)


class Trades(unittest.TestCase):
    def test_practice_makes_a_trade(self):
        s, rules = world(7)
        a, b = "b1", "b2"
        A, B = s["bots"][a], s["bots"][b]
        self.assertEqual((engine.level(rules, A, "wood"), engine.trades(s, rules)), ((1.0, ""), {}))
        events = []
        A["skill"] = {"wood": 29}
        engine._used(s, rules, A, "wood", events)
        self.assertEqual((events[0]["k"], events[0]["work"], events[0]["level"]), ("skilled", "wood", "practised"))
        self.assertEqual((engine.level(rules, A, "wood"), engine.pace(s, rules, A, "wood")), ((1.1, "practised"), 1.1))
        A["skill"]["wood"] = 250
        self.assertEqual(engine.level(rules, A, "wood"), (1.4, "master"))
        B["skill"] = {"wood": 40, "weave": 31}
        self.assertEqual(engine.trades(s, rules), {"wood": a, "weave": b})              # whoever has done most of it, once practised
        self.assertIn("is the town's woodcutter.", minds.situation(s, rules, a))
        self.assertIn("is the town's weaver.", minds.situation(s, rules, b))
        card = server.bot_card(s, rules, a)
        self.assertEqual([(x["work"], x["level"], x["trade"], x["known"]) for x in card["skills"]], [("wood", "master", "woodcutter", True)])
        self.assertEqual(story.town.__name__, "town")

    def test_a_child_has_watched_its_parents(self):
        s, rules = world(6)
        a, b = sorted(s["bots"])[:2]
        A, B = s["bots"][a], s["bots"][b]
        stands(s, "shelter", (1, 1), "h70")
        for x, y in ((A, B), (B, A)):
            x.update(task=None, home="h70", pos=list(A["pos"]), pack={"food": 8})
            x["bonds"][y["id"]] = {"k": 1.0, "l": 1.0}
        A["sex"], B["sex"] = "she", "he"
        A["skill"], B["skill"] = {"weave": 120, "wood": 10}, {"fish": 40}
        engine.command(s, rules, {"bot": a, "intent": f"raise:{b}", "consent": True})
        events = []
        for _ in range(rules["child"]["time"] + 5):
            events += engine.step(s, rules)
        child = s["bots"][next(e for e in events if e["k"] == "born")["bot"]]
        self.assertEqual(child["skill"], {"weave": rules["skills"]["child"]})


class Told(unittest.TestCase):
    def test_the_minds_have_weights_and_words_for_it(self):
        s, rules = world(7)
        A = s["bots"]["b1"]
        w = lambda oid, bot=A: minds.weigh(s, rules, bot, {"id": oid})
        self.assertGreater(w("make:axe:stone"), 50)
        self.assertGreater(w("make:cloth"), 40)
        self.assertGreater(w("gather:reeds"), 30)
        generous, mean = dict(A, traits=dict(A["traits"], generous=0.95)), dict(A, traits=dict(A["traits"], generous=0.05))
        self.assertGreater(w("make:scarf:b2", generous), w("make:scarf:b2", mean))
        self.assertIn("material", minds.GROUP)
        self.assertEqual(minds.WHICH["make"].format(name="Mina", **botlib.pro(A)), "Mina wants to make something. What?")
        self.assertEqual((minds.made("axe:stone"), minds.made("axe:iron"), minds.made("scarf:b7"), minds.made("cloth")), ("a stone axe", "an iron axe", "a scarf", "cloth"))
        ev = [{"t": 5, "k": "made", "bot": "b1", "what": "axe", "tier": "stone"}, {"t": 6, "k": "made", "bot": "b1", "what": "scarf", "for": "b2"},
              {"t": 7, "k": "gave", "bot": "b1", "to": "b2", "what": "scarf"}, {"t": 8, "k": "broke", "bot": "b1", "tool": "axe", "tier": "stone"}]
        told = minds.lately(ev, s, "b1")
        self.assertIn("made a stone axe", told)
        self.assertIn(f"made a scarf for {s['bots']['b2']['name']}", told)
        self.assertIn("broke", told)
        self.assertIn(f"was given a scarf by {A['name']}", minds.lately(ev, s, "b2"))

    def test_the_page_and_the_story_get_it(self):
        with tempfile.TemporaryDirectory() as d:
            rec, s = record.Record.create(os.path.join(d, "w.db"), 7, still())
            try:
                rules = rec.rules()
                stands(s, "store", (2, 2), "h80")["goods"].update(wood=20, stone=20, cloth=8)
                stands(s, "workshop", (-2, 2), "h81"); stands(s, "weaver", (2, -3), "h84")
                A = s["bots"]["b1"]
                A.update(skill={"wood": 12}, task=None, hunger=5.0, energy=95.0)
                rec._snapshot(s)
                town = runner.Town(rec, s, minds.Scripted(3))
                town.apply([{"bot": "b1", "intent": "make:axe:stone"}])
                for _ in range(200):
                    town.apply([])
                    if A["task"] is None:
                        break
                self.assertEqual(engine.digest(rec.latest()), engine.digest(s))        # the past played again makes the same axe
                frame = server.frame(s, rules)
                mine = next(b for b in frame["bots"] if b["id"] == "b1")
                self.assertEqual(mine["tools"], {"axe": "stone"})
                card = server.bot_card(s, rules, "b1")
                self.assertEqual([(x["kind"], x["tier"], x["left"], x["of"]) for x in card["tools"]], [("axe", "stone", 80, 80)])
                A["wear"] = {"cloak": [210, s["tick"] + 3 * rules["day"]]}
                self.assertEqual(next(b for b in server.frame(s, rules)["bots"] if b["id"] == "b1")["wear"], {"cloak": 210})
                self.assertEqual([(x["kind"], x["hue"], x["days"]) for x in server.bot_card(s, rules, "b1")["wear"]], [("cloak", 210, 3)])
                cards = [c for c in story.cards(rec, rec.first_tick(), s["tick"]) if c["kind"] == "made"]
                self.assertEqual([(c["bot"], c["what"], c["tier"], c["first"]) for c in cards], [("b1", "axe", "stone", True)])
                life = story.life(rec, "b1", s["tick"])
                self.assertEqual((life["deeds"]["made"], [e["k"] for e in life["events"]]), (1, ["made"]))
                self.assertEqual(story.town(rec, s, rules)["made"], {"stone axe": 1})
            finally:
                rec.close()


if __name__ == "__main__":
    unittest.main()
