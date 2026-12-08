"""What a town has reached, as a tree (town/progress.py): the stages, and branch by branch what is done, under way,
possible now and still locked, with when it was reached and by whom. Read from the world's rules, so that it is right
for an older world too; and it changes nothing."""
import json, os, tempfile, threading, unittest, urllib.request
from town import engine, minds, progress, record, runner, server
from tests.test_growth import RULES, still, world, stands

DAY = RULES["day"]


class Rec:
    """A record that holds what the test says happened."""

    def __init__(self, events=(), first=360):
        self.ev, self.first = sorted(events, key=lambda e: e["t"]), first

    def events(self, start, end, kinds=None, bot=None, limit=2000, own=False):
        return [e for e in self.ev if start <= e["t"] <= end and (not kinds or e["k"] in kinds)][-limit:]

    def first_tick(self):
        return self.first


def tree(s, rules, events=()):
    engine._memo.clear()
    return progress.tree(Rec(events), s, rules)


def nodes(d) -> dict:
    return {n["key"]: n for b in d["branches"] for n in b["nodes"]}


def branch(d, key) -> list:
    return next(b for b in d["branches"] if b["key"] == key)["nodes"]


class Stages(unittest.TestCase):
    def test_a_camp_on_its_first_morning(self):
        s, rules = world(7)
        d = tree(s, rules)
        self.assertEqual([(x["name"], x["state"], x.get("now", False), x.get("t")) for x in d["stages"]],
                         [("camp", "done", True, 360), ("village", "next", False, None), ("town", "later", False, None), ("city", "later", False, None), ("great city", "later", False, None)])
        self.assertEqual(d["stages"][1]["asks"], ["4 inhabitants", "5 things built", "a shelter", "a store", "a field"])
        self.assertEqual(d["stages"][3]["asks"], ["18 inhabitants", "22 things built", "a smithy", "a closed wall round it"])
        self.assertEqual(d["next"], {"name": "village", "a": "a village", "people": [10, 4], "stands": [0, 5],
                                     "has": [{"name": "a shelter", "done": False}, {"name": "a store", "done": False}, {"name": "a field", "done": False}]})
        n = nodes(d)
        self.assertEqual((n["gather"]["state"], n["gather"]["t"]), ("done", 360))                       # what the land gives is theirs from the first day
        self.assertEqual({k: n[k]["state"] for k in ("shelter", "field", "store", "workshop", "well", "meeting_place", "monument")},
                         {k: "open" for k in ("shelter", "field", "store", "workshop", "well", "meeting_place", "monument")})
        # what is locked says what it waits for, in the world's own words for it
        self.assertEqual((n["house"]["state"], n["house"]["needs"]), ("locked", ["a shelter", "a store", "a workshop", "to be a village"]))
        self.assertEqual((n["weaver"]["state"], n["weaver"]["needs"]), ("locked", ["a store", "a workshop"]))
        self.assertEqual((n["cloth"]["state"], n["cloth"]["needs"]), ("locked", ["a weaver's hut"]))
        self.assertEqual((n["clothes"]["state"], n["clothes"]["needs"]), ("locked", ["a weaver's hut", "cloth first"]))
        self.assertEqual((n["tools:iron"]["state"], n["tools:iron"]["needs"]), ("locked", ["a smithy", "iron first"]))
        self.assertEqual((n["wall"]["state"], n["wall"]["needs"]), ("locked", ["to be a town"]))
        self.assertEqual((n["paved"]["state"], n["paved"]["needs"]), ("locked", ["to be a village"]))
        self.assertEqual((n["jetty"]["needs"], n["lodge"]["needs"], n["quarry"]["needs"]), (["to be a town"],) * 3)
        self.assertEqual((n["house2"]["needs"], n["house3"]["needs"]), (["a kiln", "a timber house first"], ["to be a town", "a brick house with a chimney first"]))
        self.assertEqual((n["trade:wood"]["state"], n["trade:wood"]["text"]), ("open", "nobody is practised at it yet"))
        self.assertEqual((n["trade:smith"]["state"], n["trade:smith"]["needs"], n["trade:weave"]["needs"]), ("locked", ["a smithy"], ["a weaver's hut"]))
        self.assertEqual((d["done"], d["of"]), (sum(1 for x in n.values() if x["state"] == "done"), len(n)))
        self.assertEqual([b["key"] for b in d["branches"]], ["homes", "food", "making", "works", "together", "sky", "kin", "ours", "land", "trades"])      # (and "hard" where times are hard)
        # whoever watches: nothing has been done to the town yet, so nobody believes, asks or builds a shrine
        self.assertEqual([(n[k]["state"], n[k].get("needs", [])) for k in ("deeds", "believers", "wishes", "granted", "shrine", "name")],
                         [("open", []), ("locked", ["something nobody can explain"]), ("locked", ["someone to believe"]), ("locked", ["a wish spoken aloud"]),
                          ("locked", ["to be a village", "half of the town to believe"]), ("locked", ["half of the town to believe"])])

    def test_the_stage_it_is_at_and_what_the_next_one_still_asks_for(self):
        s, rules = world(7)
        s["age"], s["tick"] = 1, 3 * DAY
        for i, kind in enumerate(("shelter", "store", "field", "workshop", "well")):
            stands(s, kind, (3 * i - 6, 4))
        d = tree(s, rules, [{"t": 2000, "k": "age", "age": 1, "name": "village", "people": 10, "stands": 5}])
        self.assertEqual([(x["name"], x["state"], x.get("now", False), x.get("t")) for x in d["stages"]],
                         [("camp", "done", False, 360), ("village", "done", True, 2000), ("town", "next", False, None), ("city", "later", False, None), ("great city", "later", False, None)])
        self.assertEqual((d["next"]["name"], d["next"]["people"], d["next"]["stands"]), ("town", [10, 12], [5, 12]))
        self.assertEqual(d["next"]["has"], [{"name": "a workshop", "done": True}, {"name": "a well", "done": True}, {"name": "a meeting place", "done": False}, {"name": "a weaver's hut", "done": False}])
        n = nodes(d)
        self.assertEqual((n["house"]["state"], n["weaver"]["state"], n["paved"]["state"], n["kiln"]["state"]), ("open", "open", "open", "open"))
        self.assertEqual(n["smithy"]["needs"], ["a kiln"])
        # a city: after it comes the great city (7.1), which asks for more of everything, a great work and a speaker
        s["age"], s["tick"] = 3, 70 * DAY
        ages = [{"t": 2000, "k": "age", "age": 1, "name": "village"}, {"t": 30000, "k": "age", "age": 2, "name": "town"}, {"t": 99000, "k": "age", "age": 3, "name": "city"}]
        d = tree(s, rules, ages)
        self.assertEqual(([x["state"] for x in d["stages"]], d["stages"][3]["now"], d["stages"][3]["t"]), (["done"] * 4 + ["next"], True, 99000))
        self.assertEqual((d["stages"][4]["asks"], d["next"]["name"], d["next"]["has"]), (["24 inhabitants", "30 things built", "a great work", "a speaker"], "great city",
                                                                                         [{"name": "a great work", "done": False}, {"name": "a speaker", "done": False}]))
        s["offices"] = {"speaker": {"bot": "b2", "t": 0, "until": 10 ** 9}}
        self.assertEqual(tree(s, rules, ages)["next"]["has"], [{"name": "a great work", "done": False}, {"name": "a speaker", "done": True}])
        # a great city: nothing comes after it; and in a world that knows no such stage, nothing comes after a city
        s["age"] = 4
        d = tree(s, rules, ages + [{"t": 100000, "k": "age", "age": 4, "name": "great city"}])
        self.assertEqual(([x["state"] for x in d["stages"]], d["stages"][4]["now"], d["next"]), (["done"] * 5, True, None))
        s["age"] = 3
        del rules["greater"]
        d = tree(s, rules, ages)
        self.assertEqual(([x["state"] for x in d["stages"]], d["next"]), (["done"] * 4, None))


class Branches(unittest.TestCase):
    def test_what_stands_says_since_when_and_who_laid_it_out(self):
        s, rules = world(7)
        s["tick"] = 2 * DAY
        a, b = sorted(s["bots"])[:2]
        one = stands(s, "shelter", (-5, 4), hid="h1", by=a, since=400)
        d = tree(s, rules, [{"t": 400, "k": "site", "bot": a, "building": "h1", "kind": "shelter", "pos": one["pos"]},
                            {"t": 900, "k": "built", "bot": b, "building": "h1", "kind": "shelter", "pos": one["pos"]}])
        n = nodes(d)["shelter"]
        self.assertEqual((n["state"], n["t"], n["by"], n["n"], n["look"], n["name"], n["depth"]), ("done", 900, a, 1, {"building": "h1"}, "a shelter", 0))       # whoever laid it out, on the day it was finished
        self.assertNotIn("count", n)                                                            # (one of them: nothing to count)
        # a second one going up
        stands(s, "shelter", (6, -4), hid="h2", done=False, progress=rules["buildings"]["shelter"]["work"] * 0.4, by=b, since=1500, need={})
        n = nodes(tree(s, rules, [{"t": 900, "k": "built", "bot": b, "building": "h1", "kind": "shelter", "pos": one["pos"]}]))["shelter"]
        self.assertEqual((n["state"], n["by"], n["text"]), ("done", b, "another is going up: 40%"))          # (no word of who laid it out: then whoever finished it)
        # something that is only a site yet is under way, with how far it is
        stands(s, "store", (0, 5), hid="h3", done=False, progress=rules["buildings"]["store"]["work"] * 0.25, by=a, since=1600, need={})
        n = nodes(tree(s, rules))["store"]
        self.assertEqual((n["state"], n["p"], n["by"], n["look"]), ("doing", 0.25, a, {"building": "h3"}))
        # what stood once and stands no more was reached all the same
        del s["buildings"]["h1"], s["buildings"]["h2"]
        n = nodes(tree(s, rules, [{"t": 900, "k": "built", "bot": b, "building": "h1", "kind": "shelter", "pos": one["pos"]}]))["shelter"]
        self.assertEqual((n["state"], n["t"], n["n"] if "n" in n else 0, n["count"]), ("done", 900, 0, "none stands now"))
        self.assertNotIn("look", n)

    def test_houses_and_how_fine_they_get(self):
        s, rules = world(7)
        s["age"], s["tick"] = 2, 20 * DAY
        a, b, c = sorted(s["bots"])[:3]
        for i, kind in enumerate(("shelter", "store", "workshop", "kiln")):
            stands(s, kind, (3 * i - 6, 5))
        levels = rules["houses"]["levels"]
        stands(s, "house", (-6, -4), hid="h10", owners=[a], level=1, by=a)
        stands(s, "house", (-2, -4), hid="h11", owners=[b], level=2, by=b, up={"level": 3, "need": {}, "progress": levels[2]["work"] * 0.5, "work": levels[2]["work"], "by": b, "since": 0, "touched": 0})
        ev = [{"t": 5000, "k": "built", "bot": a, "building": "h10", "kind": "house", "pos": [0, 0]}, {"t": 9000, "k": "raised", "bot": b, "building": "h11", "level": 2, "pos": [0, 0], "owners": [b]}]
        n = nodes(tree(s, rules, ev))
        self.assertEqual([(x["key"], x["depth"]) for x in branch(tree(s, rules, ev), "homes")], [("shelter", 0), ("house", 1), ("house2", 2), ("house3", 3)])
        self.assertEqual((n["house"]["state"], n["house"]["t"], n["house"]["count"]), ("done", 5000, "2 stand"))
        self.assertEqual((n["house2"]["state"], n["house2"]["name"], n["house2"]["t"], n["house2"]["by"], n["house2"]["count"], n["house2"]["look"]),
                         ("done", "a brick house with a chimney", 9000, b, "1 of the 2 houses", {"building": "h11"}))
        self.assertEqual((n["house3"]["state"], n["house3"]["name"], n["house3"]["p"], n["house3"]["by"]), ("doing", "a house of two floors with a garden", 0.5, b))
        del s["buildings"]["h11"]["up"]                     # nobody is raising it: it could be done now
        self.assertEqual((nodes(tree(s, rules, ev))["house3"]["state"], nodes(tree(s, rules, ev))["house3"].get("needs")), ("open", None))
        s["age"] = 1                                        # ... in a town: a village has to grow first
        self.assertEqual((nodes(tree(s, rules, ev))["house3"]["state"], nodes(tree(s, rules, ev))["house3"]["needs"]), ("locked", ["to be a town"]))

    def test_what_is_made_and_with_what(self):
        s, rules = world(7)
        s["tick"] = 9 * DAY
        a, b = sorted(s["bots"])[:2]
        for i, kind in enumerate(("store", "workshop", "well", "weaver", "kiln")):
            stands(s, kind, (3 * i - 6, 5), hid=f"h2{i}")
        n = nodes(tree(s, rules))
        self.assertEqual({k: n[k]["state"] for k in ("tools:stone", "cloth", "bricks", "clothes", "smithy", "iron", "tools:iron")},
                         {"tools:stone": "open", "cloth": "open", "bricks": "open", "clothes": "locked", "smithy": "open", "iron": "locked", "tools:iron": "locked"})
        self.assertEqual((n["clothes"]["needs"], n["iron"]["needs"], n["tools:stone"]["text"]), (["cloth first"], ["a smithy"], "whoever works with one is a third faster"))
        s["made"] = {"stone axe": 2, "stone pick": 1, "cloth": 7, "hat": 2, "scarf": 1}
        ev = [{"t": 3000, "k": "made", "bot": a, "what": "axe", "at": "h21", "first": True, "tier": "stone"}, {"t": 3100, "k": "made", "bot": b, "what": "pick", "at": "h21", "tier": "stone"},
              {"t": 5000, "k": "made", "bot": b, "what": "cloth", "at": "h23", "first": True}, {"t": 6000, "k": "made", "bot": a, "what": "scarf", "at": "h23", "first": True},
              {"t": 6100, "k": "made", "bot": b, "what": "hat", "at": "h23", "first": True}]
        d = tree(s, rules, ev)
        n = nodes(d)
        self.assertEqual((n["tools:stone"]["state"], n["tools:stone"]["t"], n["tools:stone"]["by"], n["tools:stone"]["count"], n["tools:stone"]["look"]), ("done", 3000, a, "3 made", {"building": "h21"}))
        self.assertEqual((n["cloth"]["t"], n["cloth"]["by"], n["cloth"]["count"]), (5000, b, "7 made"))
        self.assertEqual((n["clothes"]["state"], n["clothes"]["name"], n["clothes"]["t"], n["clothes"]["by"], n["clothes"]["count"], n["clothes"]["text"]),
                         ("done", "clothes: cloaks, hats, scarves", 6000, a, "3 made", "2 hats, 1 scarf"))
        # the tree of it: the workshop at the root, tools and the huts under it, what each makes under that
        self.assertEqual([(x["key"], x["depth"]) for x in branch(d, "making")],
                         [("workshop", 0), ("tools:stone", 1), ("weaver", 1), ("cloth", 2), ("clothes", 3), ("kiln", 1), ("bricks", 2), ("smithy", 2), ("iron", 3), ("tools:iron", 4)])

    def test_the_wall_from_its_marking_out_to_its_closing(self):
        s, rules = world(7)
        s["age"], s["tick"] = 2, 30 * DAY
        a, b = sorted(s["bots"])[:2]
        self.assertEqual((nodes(tree(s, rules))["wall"]["state"], nodes(tree(s, rules))["wall"]["name"]), ("open", "a wall round the town"))
        part = lambda kind, done: {"kind": kind, "tiles": [[20, 20]], "need": {}, "work": 300, "progress": 300 if done else 0, "done": done}
        s["wall"] = {"box": [18, 18, 44, 44], "parts": [part("wall", True), part("gate", True), part("tower", False), part("wall", False)], "t": 40000, "by": a, "closed": False}
        ev = [{"t": 40000, "k": "wall", "what": "planned", "bot": a, "parts": 4, "gates": 1, "towers": 1, "pos": [20, 20]},
              {"t": 40500, "k": "wall", "what": "part", "bot": b, "part": 0, "kind": "wall", "done": 1, "of": 4, "pos": [20, 20]},
              {"t": 41000, "k": "wall", "what": "part", "bot": b, "part": 1, "kind": "gate", "done": 2, "of": 4, "pos": [20, 20]}]
        n = nodes(tree(s, rules, ev))
        self.assertEqual((n["wall"]["state"], n["wall"]["t"], n["wall"]["by"], n["wall"]["count"], n["wall"]["look"]), ("done", 40000, a, "4 parts", {"pos": [20, 20]}))
        self.assertEqual((n["gates"]["state"], n["gates"]["count"], n["gates"]["p"], n["gates"]["t"], n["gates"]["by"], n["gates"]["depth"]), ("doing", "1 of 2 stand", 0.5, 41000, b, 1))
        self.assertEqual((n["closed"]["state"], n["closed"]["p"], n["closed"]["count"]), ("doing", 0.5, "2 of its 4 parts stand"))
        for q in s["wall"]["parts"]:
            q["done"] = True
        s["wall"]["closed"] = True
        n = nodes(tree(s, rules, ev + [{"t": 43000, "k": "wall", "what": "part", "bot": a, "part": 3, "kind": "wall", "done": 4, "of": 4, "pos": [20, 20]}]))
        self.assertEqual((n["gates"]["state"], n["closed"]["state"], n["closed"]["t"], n["closed"]["by"]), ("done", "done", 43000, a))

    def test_living_together_the_land_and_the_trades(self):
        s, rules = world(7)
        s["tick"] = 40 * DAY
        a, b, c = sorted(s["bots"])[:3]
        n = nodes(tree(s, rules))
        self.assertEqual({k: n[k]["state"] for k in ("assembly", "customs", "laws", "feasts", "pairs", "children", "strangers", "trade", "bynames", "dreams", "dog")},
                         {k: "open" for k in ("assembly", "customs", "laws", "feasts", "pairs", "children", "strangers", "trade", "bynames", "dreams", "dog")})
        self.assertEqual(n["children"]["depth"], 1)                                             # (a child comes of a pair)
        s["customs"] = ["We mend what we break."]
        s["laws"] = {"restday": {"t": 9000, "by": b, "text": "We rest on every fifth day."}}
        s["bots"][a]["pair"], s["bots"][b]["pair"] = b, a
        s["bots"][c]["skill"] = {"wood": 120}
        ev = [{"t": 1020, "k": "assembly", "there": [a, b], "away": [], "pos": [0, 0], "site": ""}, {"t": 4000, "k": "assembly", "there": [a], "away": [], "pos": [0, 0], "site": ""},
              {"t": 1030, "k": "custom", "bot": a, "text": "We mend what we break.", "yes": 2, "no": 0, "kept": True}, {"t": 4010, "k": "custom", "bot": c, "text": "We sing at dusk.", "yes": 0, "no": 1, "kept": False},
              {"t": 9000, "k": "custom", "bot": b, "text": "We rest on every fifth day.", "yes": 2, "no": 0, "kept": True, "law": "restday"},
              {"t": 2500, "k": "feast", "name": "the harvest feast", "there": [a], "away": [], "ate": 4, "peace": [], "pos": [0, 0], "site": ""},
              {"t": 7000, "k": "pair", "bot": a, "other": b}, {"t": 7200, "k": "born", "bot": "b40", "name": "Pip", "sex": "she", "parents": [a, b]},
              {"t": 8000, "k": "joined", "bot": "b41", "name": "Sevi", "sex": "he", "yes": 3, "no": 1, "pos": [0, 0]}, {"t": 8100, "k": "turned", "bot": "b42", "name": "Orn", "sex": "he", "yes": 1, "no": 3, "pos": [0, 0]},
              {"t": 8500, "k": "titled", "bot": c, "key": "finder", "title": "the Finder", "was": "the Quiet", "why": "she has found two places", "pos": [0, 0]},
              {"t": 8600, "k": "dream", "bot": a, "dream": "to see the far shore", "how": "walked there", "pos": [0, 0]},
              {"t": 3000, "k": "skilled", "bot": c, "work": "wood", "level": "practised"}, {"t": 6000, "k": "trade", "bot": a, "name": "Marn", "pos": [0, 0]}]
        d = tree(s, rules, ev)
        n = nodes(d)
        self.assertEqual((n["assembly"]["state"], n["assembly"]["t"], n["assembly"]["count"]), ("done", 1020, "2 assemblies"))
        self.assertEqual((n["customs"]["state"], n["customs"]["t"], n["customs"]["by"], n["customs"]["count"], n["customs"]["items"]), ("done", 1030, a, "1 it lives by", [{"text": "We mend what we break."}]))
        self.assertEqual((n["laws"]["state"], n["laws"]["count"], n["laws"]["t"], n["laws"]["by"]), ("done", "1 of 5 held now", 9000, b))
        self.assertEqual((n["laws"]["items"][0]["text"], n["laws"]["items"][0]["by"], n["laws"]["items"][0]["sub"][:34]), ("We rest on every fifth day.", b, "Every fifth day is a day of rest: "))
        self.assertEqual((n["feasts"]["count"], n["feasts"]["text"], n["pairs"]["count"], n["pairs"]["t"], n["children"]["count"], n["children"]["text"], n["children"]["t"]),
                         ("1 feast", "the harvest feast", "1 pair now", 7000, "1 child", "Pip", 7200))
        self.assertEqual((n["strangers"]["count"], n["strangers"]["text"], n["trade"]["count"]), ("1 newcomer", "Sevi (1 sent on)", "1 exchange"))
        self.assertEqual((n["bynames"]["state"], n["bynames"]["count"], n["bynames"]["items"]), ("done", f"1 of {len(rules['titles'])}", [{"text": "the Finder: she has found two places", "t": 8500, "by": c}]))
        # a custom that counts can be voted away again: what was reached stays reached, and the count says what is held now
        del s["laws"]["restday"]
        gone = nodes(tree(s, rules, ev + [{"t": 20000, "k": "custom", "bot": c, "text": "We rest on every fifth day.", "yes": 2, "no": 1, "kept": True, "law": "restday", "drop": True}]))["laws"]
        self.assertEqual((gone["state"], gone["count"], gone["t"], gone.get("items")), ("done", "0 of 5 held now", 9000, None))
        s["laws"] = {"restday": {"t": 9000, "by": b, "text": "We rest on every fifth day."}}
        self.assertEqual((n["dreams"]["count"], n["dreams"]["items"]), ("1 dream", [{"text": "to see the far shore", "t": 8600, "by": a}]))
        self.assertEqual((n["trade:wood"]["state"], n["trade:wood"]["name"], n["trade:wood"]["by"], n["trade:wood"]["t"], n["trade:wood"]["text"], n["trade:wood"]["look"]),
                         ("done", "the town’s woodcutter", c, 3000, "skilled: 120 pieces of that work", {"bot": c}))
        # the land: how much of it anyone has looked at, the places found, and those that are still out there
        marks = sorted(s["marks"].values(), key=lambda m: m["id"])
        self.assertEqual((n["looked"]["state"], n["places"]["name"], n["places"]["state"]), ("doing", f"{len(marks)} more places out there", "open"))
        bee = next(m for m in marks if m["kind"] == "beetree")
        self.assertEqual((n["honey"]["state"], n["honey"]["needs"]), ("locked", ["a bee tree that stands somewhere out on the land, and that nobody has found yet"]))
        bee["found"] = {"by": b, "t": 5000}
        bee["name"] = "The Humming Oak"
        engine._memo.clear()
        n = nodes(tree(s, rules, ev))
        self.assertEqual((n["honey"]["state"], n["honey"]["t"], n["honey"]["by"], n["honey"]["look"]), ("done", 5000, b, {"place": bee["id"]}))
        place = n[f"place:{bee['id']}"]
        self.assertEqual((place["state"], place["name"], place["t"], place["by"], place["look"], place["depth"]), ("done", "The Humming Oak", 5000, b, {"place": bee["id"]}, 1))
        self.assertEqual(place["text"][:12], "a bee tree, ")
        self.assertEqual(n["places"]["name"], f"{len(marks) - 1} more places out there")
        # wolves: they came twice, and a watch turned them back once
        ev += [{"t": 30000, "k": "wolves", "what": "came", "n": 3, "pos": [0, 0]}, {"t": 31500, "k": "wolves", "what": "came", "n": 2, "pos": [0, 0]}, {"t": 31600, "k": "wolves", "what": "turned", "bot": c, "n": 2, "pos": [0, 0]}]
        w = nodes(tree(s, rules, ev))["wolves"]
        self.assertEqual((w["state"], w["t"], w["by"], w["count"], w["text"]), ("done", 31600, c, "1 night", "of the 2 nights they came"))

    def test_the_tree_as_it_stood_then(self):
        s, rules = world(7)
        s["tick"] = 5 * DAY
        a = sorted(s["bots"])[0]
        stands(s, "shelter", (-5, 4), hid="h1", by=a)
        ev = [{"t": 900, "k": "built", "bot": a, "building": "h1", "kind": "shelter", "pos": [0, 0]}, {"t": 6000, "k": "feast", "name": "the thaw feast", "there": [a], "away": [], "ate": 2, "peace": [], "pos": [0, 0], "site": ""}]
        now = nodes(tree(s, rules, ev))
        self.assertEqual((now["shelter"]["state"], now["feasts"]["state"]), ("done", "done"))
        then = json.loads(json.dumps(s))                    # the world as it was on its second day: the shelter stood, the feast was still to come
        then["tick"] = DAY + 500
        was = nodes(tree(then, rules, ev))
        self.assertEqual((was["shelter"]["state"], was["feasts"]["state"]), ("done", "open"))


class OlderWorlds(unittest.TestCase):
    def test_a_world_shows_only_what_its_rules_know(self):
        """A world from before houses, ages, things made and the places out on the land: no stage line, no branch
        for what it does not have; and a world that was given them later has them from that moment on."""
        s, rules = world(7)
        for key in ("ages", "houses", "wall", "bridges", "make", "tiers", "clothes", "skills", "marks", "outposts", "flocks", "wolves", "laws", "titles", "dog", "dreams", "feasts", "strangers", "trader", "pairs", "watcher", "works", "greater", "offices", "kin", "hard", "ills", "calamities", "culture"):
            rules.pop(key, None)
        rules["trails"] = None
        s.pop("marks", None)
        d = tree(s, rules)
        self.assertEqual((d["stages"], d["next"]), ([], None))
        self.assertEqual([b["key"] for b in d["branches"]], ["homes", "food", "works", "together"])
        self.assertEqual(sorted(nodes(d)), ["assembly", "children", "customs", "field", "gather", "meeting_place", "monument", "shelter", "store", "well"])
        # given later: from that moment on
        s, rules = world(7)
        s["tick"] = 3 * DAY
        rules["since"] = {"houses": 4 * DAY, "ages": 4 * DAY, "titles": 2 * DAY}
        d = tree(s, rules)
        self.assertEqual((d["stages"], "house" in nodes(d), "bynames" in nodes(d)), ([], False, True))
        s["tick"] = 4 * DAY
        d = tree(s, rules)
        self.assertEqual((len(d["stages"]), "house" in nodes(d)), (5, True))


class Recorded(unittest.TestCase):
    """A town that has really run, with its record: the tree holds at every moment of it, and reading it changes nothing."""

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        engine._memo.clear()
        cls.rec, cls.s = record.Record.create(os.path.join(cls.dir.name, "p.db"), 14, still(), "Treefield")
        cls.town = runner.Town(cls.rec, cls.s, minds.Scripted(14))
        for _ in range(3 * DAY):
            cls.town.turn()

    @classmethod
    def tearDownClass(cls):
        cls.rec.close()
        cls.dir.cleanup()

    def well_formed(self, d, t):
        seen = set()
        for b in d["branches"]:
            self.assertEqual((b["done"], b["of"]), (sum(1 for n in b["nodes"] if n["state"] == "done"), len(b["nodes"])))
            self.assertEqual(b["nodes"][0]["depth"], 0, b["key"])
            depth = 0
            for n in b["nodes"]:
                self.assertTrue({"key", "name", "depth", "state"} <= set(n) and n["name"] and n["state"] in ("done", "doing", "open", "locked"), n)
                self.assertNotIn(n["key"], seen)
                seen.add(n["key"])
                self.assertLessEqual(n["depth"], depth + 1, n)                                  # nothing hangs deeper than one step under what stands above it
                depth = n["depth"]
                self.assertTrue(n.get("t") is None or 0 <= n["t"] <= t, n)                      # nothing reached after the moment that is shown
                self.assertTrue(n.get("p") is None or 0 <= n["p"] <= 1, n)
                self.assertTrue(n["state"] == "locked" or not n.get("needs"), n)                # only what is locked waits for something
                self.assertTrue(n["state"] != "locked" or n["needs"], n)                        # ... and says what for
                self.assertTrue(n.get("by") is None or n["by"] in self.s["bots"] or n["by"] in self.s["gone"], n)
        self.assertEqual((d["done"], d["of"]), (sum(b["done"] for b in d["branches"]), len(seen)))
        json.dumps(d)

    def test_it_holds_at_every_moment_and_changes_nothing(self):
        rules = self.town.rules
        before = json.dumps(self.s, sort_keys=True)
        d = progress.tree(self.rec, self.s, rules)
        self.assertEqual(json.dumps(self.s, sort_keys=True), before)
        self.well_formed(d, self.s["tick"])
        n = nodes(d)
        self.assertEqual((n["shelter"]["state"], n["store"]["state"], n["field"]["state"]), ("done", "done", "done"))       # a stand-in town has these by its third day
        built = {e["kind"]: e for e in reversed(self.rec.events(0, self.s["tick"], kinds=["built"], limit=1000))}
        self.assertEqual(n["shelter"]["t"], built["shelter"]["t"])                              # the day the first one was finished, from the record
        self.assertEqual(n["shelter"]["look"], {"building": built["shelter"]["building"]})
        counts = []
        for t in range(self.rec.first_tick(), self.s["tick"] + 1, 6 * 60):                     # every six hours of its past: the tree as it stood then
            then = self.rec.state_at(t)
            engine._memo.clear()
            was = progress.tree(self.rec, then, rules)
            self.well_formed(was, t)
            counts.append(was["done"])
        self.assertEqual(counts[0], 1)                                                          # on the first morning: only what the land gives
        self.assertTrue(all(b >= a for a, b in zip(counts, counts[1:])), counts)                # and what is reached stays reached
        self.assertGreater(counts[-1], 8)

    def test_the_page_asks_for_it_now_and_for_a_moment_of_the_past(self):
        live = server.Live(self.town, pace=0.01)
        httpd = server.serve(live, 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        get = lambda path: json.load(urllib.request.urlopen(f"http://127.0.0.1:{httpd.server_address[1]}{path}", timeout=10))
        engine._memo.clear()
        now, then = get("/api/progress"), get(f"/api/progress?t={self.rec.first_tick() + 30}")
        self.assertEqual((now["t"], then["t"]), (self.s["tick"], self.rec.first_tick() + 30))
        self.assertEqual(now, json.loads(json.dumps(progress.tree(self.rec, self.s, self.town.rules))))
        self.assertEqual((then["done"], nodes(then)["shelter"]["state"]), (1, "open"))
        self.assertGreater(now["done"], then["done"])


if __name__ == "__main__":
    unittest.main()
