"""The world repeats itself exactly, and its past can be brought back. Run: python3 -m unittest -v (in the project folder)."""
import json, os, tempfile, unittest
from pathlib import Path
from town import bots as botlib
from town import engine, minds, record, runner

RULES = json.loads((Path(__file__).resolve().parent.parent / "town" / "rules.json").read_text())


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = lambda name: os.path.join(self.dir.name, name)

    def run_world(self, name, seed, ticks):
        rec, state = record.Record.create(self.path(name), seed, RULES)
        self.addCleanup(rec.close)
        town = runner.Town(rec, state, minds.Scripted(seed))
        for _ in range(ticks):
            town.turn()
        return rec, town

    def found(self, s, bid, kind, steps=300):
        """Let a bot choose to build, and step until it has walked there and marked the place out. Returns the site."""
        before = set(s["buildings"])
        out = engine.command(s, RULES, {"bot": bid, "intent": f"build:{kind}"})
        self.assertEqual(out[0]["k"], "choose", out)
        self.assertEqual(set(s["buildings"]), before)              # nothing stands there until its founder does
        for _ in range(steps):
            if set(s["buildings"]) - before:
                break
            engine.step(s, RULES)
        (hid,) = set(s["buildings"]) - before
        return hid

    def test_rng_is_the_same_everywhere(self):
        r = engine.Rng(42)
        self.assertEqual([r.next() for _ in range(3)], [13679457532755275413, 2949826092126892291, 5139283748462763858])

    def test_same_seed_same_world(self):
        a = self.run_world("a.db", 7, 2500)[1].state
        b = self.run_world("b.db", 7, 2500)[1].state
        c = self.run_world("c.db", 8, 2500)[1].state
        self.assertEqual(engine.digest(a), engine.digest(b))
        self.assertNotEqual(engine.digest(a), engine.digest(c))

    def test_every_option_can_be_chosen(self):
        rec, town = self.run_world("o.db", 3, 600)
        state = town.state
        seen = set()
        for bid in sorted(state["bots"]):
            state["bots"][bid]["task"] = None
            for opt in engine.options(state, RULES, bid):
                trial = json.loads(json.dumps(state))
                out = engine.command(trial, RULES, {"bot": bid, "intent": opt["id"], "consent": True})
                self.assertNotIn("refused", [e["k"] for e in out], opt["id"])
                self.assertIn(opt["group"], minds.GROUP, opt["id"])
                seen.add(opt["id"].split(":")[0])
        self.assertTrue({"gather", "rest", "explore"} <= seen, seen)
        self.assertEqual(engine.command(state, RULES, {"bot": sorted(state["bots"])[0], "intent": "fly:away"})[0]["k"], "refused")

    def test_the_past_comes_back_exactly(self):
        rec, town = self.run_world("r.db", 11, 3200)   # past many snapshots (one a world hour) and beyond
        live = engine.digest(town.state)
        self.assertEqual(engine.digest(rec.latest()), live)
        first = rec.first_tick()
        for tick in (first + 60, first + 600, 1440, 1440 + 60, 1440 * 2 + 120, rec.last_tick() - rec.last_tick() % 60):
            want = rec.check(tick)
            self.assertIsNotNone(want, tick)
            self.assertEqual(engine.digest(rec.state_at(tick)), want, tick)
        # between two snapshots the moment is worked out again from the commands, and comes out the same every time
        mid = [engine.digest(rec.state_at(first + 60 * 7 + 31)) for _ in range(2)]
        self.assertEqual(mid[0], mid[1])
        step = rec.state_at(first + 60 * 7 + 30)
        for cmd in [json.loads(r[0]) for r in rec.db.execute("SELECT data FROM commands WHERE tick = ? ORDER BY n", (first + 60 * 7 + 30,))]:
            engine.command(step, RULES, cmd)
        engine.step(step, RULES)
        self.assertEqual(engine.digest(step), mid[0])
        self.assertFalse(rec.engine_changed())
        rec.close()
        again = record.Record(self.path("r.db"))   # the file alone is enough
        self.addCleanup(again.close)
        self.assertEqual(engine.digest(again.latest()), live)
        self.assertGreater(len(again.events(first, first + 600, kinds=["choose"])), 5)

    def test_a_town_gets_no_more_buildings_than_it_can_use(self):
        rec, town = self.run_world("m.db", 3, 5)
        s = town.state
        bid = sorted(s["bots"])[0]
        s["bots"][bid].update(task=None, pack={"wood": 12})
        self.assertEqual(engine._most(s, RULES, "field"), 5)               # ten inhabitants
        self.assertIn("build:field", [o["id"] for o in engine.options(s, RULES, bid)])
        gather = {o["group"]: o["brief"] for o in engine.options(s, RULES, sorted(s["bots"])[1]) if o["id"].startswith("gather:")}
        self.assertIn("the town needs stone for a store", gather.get("stone", "the town needs stone for a store"))
        self.assertIn("it takes 4 wood", next(o["short"] for o in engine.options(s, RULES, bid) if o["id"] == "build:field"))
        for i in range(5):
            s["buildings"][f"h9{i}"] = {"id": f"h9{i}", "kind": "field", "pos": [i, 0], "done": True, "progress": 999.0, "by": bid, "since": 0, "name": ""}
        ids = [o["id"] for o in engine.options(s, RULES, bid)]
        self.assertNotIn("build:field", ids)
        self.assertIn("build:shelter", ids)
        self.assertEqual(engine.command(s, RULES, {"bot": bid, "intent": "build:field"})[0]["k"], "refused")

    def test_buildings_leave_lanes_between_them(self):
        rec, town = self.run_world("l.db", 3, 5)
        s = town.state
        bid = sorted(s["bots"])[0]
        spots = []
        for i in range(6):
            s["bots"][bid].update(task=None, pack={"wood": 12})
            for b in s["buildings"].values():
                b["done"] = True
            spots.append(self.found(s, bid, "shelter" if i < 4 else "field"))
        houses = [b["pos"] for b in s["buildings"].values() if b["kind"] == "shelter"]
        self.assertEqual(len(houses), 4)
        for i, a in enumerate(houses):
            for b in houses[i + 1:]:
                self.assertGreater(max(abs(a[0] - b[0]), abs(a[1] - b[1])), 1, (a, b))     # never wall to wall, not even at the corners
        self.assertEqual(len([b for b in s["buildings"].values() if b["kind"] == "field"]), 2)

    def test_a_building_is_brought_together_and_then_built(self):
        rec, town = self.run_world("b.db", 3, 5)
        s = town.state
        a, b = sorted(s["bots"])[:2]
        for x in s["bots"].values():
            x.update(task=None, pack={})
        s["bots"][a]["pack"] = {"wood": 5, "food": 2}
        hid = self.found(s, a, "shelter")                                         # more than one can carry: it starts with what it has
        seen = []
        for _ in range(40):
            seen += [e for e in engine.step(s, RULES) if e["k"] in ("brought", "done") and e.get("bot") == a]
            if s["bots"][a]["task"] is None:
                break
        self.assertEqual(seen[0]["res"], {"wood": 5})
        self.assertEqual(engine.lacking(s["buildings"][hid]), {"wood": 7})
        self.assertEqual((seen[-1]["k"], seen[-1]["lacks"]), ("done", {"wood": 7}))     # it can't go on alone
        self.assertEqual(s["buildings"][hid]["progress"], 0)
        self.assertNotIn(f"help:{hid}", [o["id"] for o in engine.options(s, RULES, a)])  # nothing left to bring
        gather = {o["group"]: o.get("brief", "") for o in engine.options(s, RULES, a)}
        self.assertIn("the shelter being built still needs 7 wood", gather.get("wood", "the shelter being built still needs 7 wood"))
        s["bots"][b]["pack"] = {"wood": 9}
        opt = next(o for o in engine.options(s, RULES, b) if o["id"] == f"help:{hid}")
        self.assertEqual(opt["text"], "bring wood to the shelter that is being built")
        engine.command(s, RULES, {"bot": b, "intent": f"help:{hid}"})
        for _ in range(60):
            engine.step(s, RULES)
        self.assertEqual(engine.lacking(s["buildings"][hid]), {})
        self.assertEqual(s["bots"][b]["pack"], {"wood": 2})                       # it kept what wasn't needed
        self.assertGreater(s["buildings"][hid]["progress"], 0)                    # and went straight to work
        self.assertEqual(next(o for o in engine.options(s, RULES, a) if o["id"] == f"help:{hid}")["text"], "work on the unfinished shelter")
        # a site nobody touches for five days is given up
        s["buildings"][hid]["touched"] = s["tick"] - 6 * RULES["day"]
        s["bots"][b]["task"] = None
        s["tick"] = (s["tick"] // RULES["day"] + 1) * RULES["day"] - 1
        gone = [e for e in engine.step(s, RULES) if e["k"] == "abandoned"]
        self.assertEqual([(e["building"], e["kind"]) for e in gone], [(hid, "shelter")])
        self.assertNotIn(hid, s["buildings"])

    def test_a_site_appears_only_where_its_founder_stands(self):
        rec, town = self.run_world("f.db", 3, 5)
        s = town.state
        a, b, c = sorted(s["bots"])[:3]
        for x in s["bots"].values():
            x.update(task=None, pack={})
        cx, cy = s["center"]
        s["bots"][a].update(pos=[cx + 9, cy], pack={"wood": 6})      # some way off
        engine.command(s, RULES, {"bot": a, "intent": "build:shelter"})
        task = s["bots"][a]["task"]
        self.assertEqual((task["kind"], task["arg"]), ("found", "shelter"))
        self.assertTrue(task["path"])
        self.assertEqual(s["buildings"], {})
        site = task["site"]
        # while it is on its way the place is held: a second founder gets another one, and the kind counts as begun
        s["bots"][b]["pack"] = {"wood": 6}
        self.assertEqual(engine._claims(s), [("shelter", site)])
        engine.command(s, RULES, {"bot": b, "intent": "build:shelter"})
        other = s["bots"][b]["task"]["site"]
        self.assertGreater(max(abs(site[0] - other[0]), abs(site[1] - other[1])), 1, (site, other))
        s["bots"][c]["pack"] = {"wood": 6}
        self.assertFalse([o["id"] for o in engine.options(s, RULES, c) if o["id"].startswith("build:")])    # two sites on the way are enough
        seen = []
        for _ in range(120):
            events = engine.step(s, RULES)
            seen += [e for e in events if e["k"] == "site"]
            for e in events:
                if e["k"] == "site":
                    self.assertEqual(s["bots"][e["bot"]]["pos"], e["pos"])                # it stands on the very tile
                    self.assertEqual(s["buildings"][e["building"]]["by"], e["bot"])
            if len(seen) == 2:
                break
        self.assertEqual(sorted(e["bot"] for e in seen), [a, b])
        self.assertEqual(sorted(tuple(e["pos"]) for e in seen), sorted([tuple(site), tuple(other)]))
        self.assertEqual(engine._claims(s), [])
        # a founder whose body calls on the way lays out nothing, and the place is free again
        for x in s["bots"].values():
            x.update(task=None, pack={})
        for h in s["buildings"].values():
            h["done"] = True
        s["bots"][c].update(pos=[cx + 9, cy + 2], pack={"wood": 6, "food": 1})
        engine.command(s, RULES, {"bot": c, "intent": "build:shelter"})
        s["bots"][c]["hunger"] = 95.0
        engine.step(s, RULES)
        self.assertEqual(s["bots"][c]["task"]["kind"], "eat")
        self.assertEqual(engine._claims(s), [])
        self.assertEqual(len(s["buildings"]), 2)

    def test_nobody_builds_from_afar(self):
        rec, town = self.run_world("g.db", 3, 5)
        s = town.state
        a, b = sorted(s["bots"])[:2]
        for x in s["bots"].values():
            x.update(task=None, pack={})
        s["bots"][a]["pack"] = {"wood": 12}
        hid = self.found(s, a, "shelter")
        for _ in range(10):
            engine.step(s, RULES)
        self.assertEqual(engine.lacking(s["buildings"][hid]), {})
        # a helper whose way was cut short doesn't work on the building from where it stands: it walks on
        site = s["buildings"][hid]["pos"]
        s["bots"][b].update(pos=[site[0] + 6, site[1]], energy=100.0, hunger=0.0)
        s["bots"][b]["task"] = {"kind": "help", "arg": hid, "path": [], "left": 1, "wait": 0}
        before = s["buildings"][hid]["progress"]
        s["bots"][a]["task"] = None
        engine.step(s, RULES)
        self.assertEqual(s["buildings"][hid]["progress"], before)
        self.assertTrue(s["bots"][b]["task"]["path"])
        for _ in range(40):
            engine.step(s, RULES)
            if s["buildings"][hid]["progress"] > before:
                break
        self.assertEqual(s["bots"][b]["pos"], site)
        self.assertGreater(s["buildings"][hid]["progress"], before)

    def test_words_keep_a_talk_going_until_they_are_heard(self):
        rec, town = self.run_world("w.db", 3, 5)
        s = town.state
        a, b = sorted(s["bots"])[:2]
        for x in s["bots"].values():
            x.update(task=None, pos=[0, 0])                 # the others are far away: these two have only each other
        s["bots"][a]["pos"] = list(s["center"])
        s["bots"][b]["pos"] = [s["center"][0] + 1, s["center"][1]]
        engine.command(s, RULES, {"bot": a, "intent": f"talk:{b}"})
        for _ in range(RULES["talk_time"] - 2):
            engine.step(s, RULES)
        self.assertTrue(s["bots"][a]["task"]["met"])
        line = "I have been thinking about the store all morning, and I believe we should put it right beside the well."
        out = engine.command(s, RULES, {"bot": b, "say": line, "to": a, "model": "Some-Chat-Model"})
        hold = engine.line_time(line)
        self.assertEqual((out[0]["hold"], out[0]["model"], hold), (hold, "Some-Chat-Model", 2 + 20 // 4))
        self.assertEqual(s["bots"][b]["said"], [s["tick"], line, a, hold])
        self.assertEqual(s["bots"][a]["task"]["left"], hold + 1)               # the one who came over stays
        self.assertEqual(s["bots"][b]["pause"], hold + 1)                      # and so does the one who speaks
        met = []
        for i in range(hold + 3):
            met += [e for e in engine.step(s, RULES) if e["k"] == "meet"]
            if i < hold - 1:
                self.assertEqual((met, s["bots"][b]["said"][1]), ([], line))
        self.assertEqual(len(met), 1)
        self.assertIsNone(s["bots"][b]["said"])                                # heard, and gone from the air
        # words to someone who isn't in a talk with the speaker hold nobody
        c = sorted(s["bots"])[2]
        s["bots"][c]["task"] = None
        engine.command(s, RULES, {"bot": c, "say": "Good morning, everyone!"})
        self.assertEqual(s["bots"][c]["said"][2:], [None, 2])
        self.assertIsNone(s["bots"][c]["task"])

    def test_feelings_come_from_what_happens_and_pass(self):
        rec, town = self.run_world("e.db", 3, 5)
        s = town.state
        a, b = sorted(s["bots"])[:2]
        for x in s["bots"].values():
            x.update(task=None, pack={}, hunger=10.0, energy=90.0, social=80.0)
        self.assertEqual(botlib.mood(s["bots"][a]), "cheerful")
        s["bots"][a]["pack"] = {"wood": 4}
        hid = self.found(s, a, "field")
        s["buildings"][hid]["progress"] = RULES["buildings"]["field"]["work"] - 1
        for _ in range(30):
            if s["buildings"][hid]["done"]:
                break
            engine.step(s, RULES)
        self.assertEqual(s["bots"][a]["feel"][0], "proud")
        self.assertEqual(botlib.mood(s["bots"][a]), "proud")
        s["bots"][a]["sex"] = "she"
        self.assertIn("She is proud: she has just finished the field.", minds.body(s["bots"][a]))
        s["bots"][a]["hunger"] = 90.0
        self.assertEqual(botlib.mood(s["bots"][a]), "starving")               # what presses comes first
        s["bots"][a]["hunger"] = 10.0
        for _ in range(250):
            engine.step(s, RULES)
        self.assertIsNone(s["bots"][a]["feel"])
        # turned down: hurt
        s["buildings"]["h900"] = {"id": "h900", "kind": "shelter", "pos": list(s["bots"][a]["pos"]), "done": True, "progress": 9999.0, "by": a, "since": 0, "name": ""}
        for x, y in ((a, b), (b, a)):
            s["bots"][x].update(task=None, home="h900", pos=list(s["bots"][a]["pos"]), pack={"food": 8})
            s["bots"][x]["bonds"][y] = {"k": 1.0, "l": 1.0}
        s["bots"][a]["sex"], s["bots"][b]["sex"] = "she", "she"
        self.assertNotIn(f"raise:{b}", [o["id"] for o in engine.options(s, RULES, a)])       # a child has a mother and a father
        s["bots"][b]["sex"] = "he"
        self.assertIn(f"raise:{b}", [o["id"] for o in engine.options(s, RULES, a)])
        self.assertIn(f"raise:{a}", [o["id"] for o in engine.options(s, RULES, b)])
        out = engine.command(s, RULES, {"bot": a, "intent": f"raise:{b}", "consent": False})
        self.assertEqual(out[0]["k"], "declined")
        self.assertEqual(s["bots"][a]["feel"][0], "hurt")
        self.assertIn(f"She is hurt: {s['bots'][b]['name']} turned her down.", minds.body(s["bots"][a]))
        self.assertEqual(engine.sore(s["bots"][a], b), f"{s['bots'][b]['name']} turned her down when she asked to raise a child")
        # a gift makes grateful, a death is mourned by those who liked the one who died
        s["bots"][a].update(task=None, pack={"food": 5})
        s["bots"][b].update(task=None, hunger=70.0, pack={"food": 1})
        engine.command(s, RULES, {"bot": a, "intent": f"give:{b}"})
        for _ in range(RULES["talk_time"] + 3):
            engine.step(s, RULES)
        self.assertEqual(s["bots"][b]["feel"][0], "grateful")
        s["bots"][b]["health"] = 0.0
        s["bots"][b]["hunger"] = 100.0
        s["tick"] = (s["tick"] // RULES["day"] + 1) * RULES["day"] - 1
        died = [e for e in engine.step(s, RULES) if e["k"] == "died"]
        self.assertEqual([e["bot"] for e in died], [b])
        self.assertEqual(s["bots"][a]["feel"][0], "grieving")
        self.assertIn("grieves for", minds.body(s["bots"][a]))

    def test_a_town_grows_as_far_as_it_has_beds_and_no_further_than_its_most(self):
        rec, town = self.run_world("n.db", 3, 5)
        s = town.state
        ids = sorted(s["bots"])
        pos = list(s["bots"][ids[0]]["pos"])
        for i in range(4):                                                          # four shelters: twelve beds for ten
            s["buildings"][f"h9{i}"] = {"id": f"h9{i}", "kind": "shelter", "pos": [pos[0] + 2 * i, pos[1] + 3], "done": True, "progress": 9999.0, "by": ids[0], "since": 0, "name": ""}
        for i, bid in enumerate(ids):
            s["bots"][bid].update(task=None, home=f"h9{i // 3}", pos=list(pos), pack={"food": 12})
            for other in ids:
                if other != bid:
                    s["bots"][bid]["bonds"][other] = {"k": 1.0, "l": 1.0}
        pairs = [(ids[i], ids[i + 1]) for i in range(0, 10, 2)]
        can = lambda a, b: f"raise:{b}" in [o["id"] for o in engine.options(s, RULES, a)]
        self.assertTrue(can(*pairs[0]))
        engine.command(s, RULES, {"bot": pairs[0][0], "intent": f"raise:{pairs[0][1]}", "consent": True})
        self.assertFalse(can(*pairs[1]))                                            # (in a town the question is put only every few days)
        del s["child_asked"]                                                        # those days over, with the first child still on the way:
        self.assertTrue(can(*pairs[1]))                                             # two beds are free: a second child may come
        engine.command(s, RULES, {"bot": pairs[1][0], "intent": f"raise:{pairs[1][1]}", "consent": True})
        del s["child_asked"]
        self.assertFalse(can(*pairs[2]))                                            # both are spoken for now, though nobody sleeps in them yet
        for _ in range(RULES["child"]["time"] + 5):
            engine.step(s, RULES)
        self.assertEqual(len(s["bots"]), 12)
        self.assertEqual(sorted(b["home"] for b in s["bots"].values() if b["parents"]), ["h93", "h93"])     # each child has its bed
        # with beds enough, the town's own limit holds: children on the way count
        s["buildings"]["h99"] = {"id": "h99", "kind": "shelter", "pos": [pos[0], pos[1] - 3], "done": True, "progress": 9999.0, "by": ids[0], "since": 0, "name": ""}
        rules = json.loads(json.dumps(RULES))
        rules["child"].update(town_most=13, cooldown_days=0)
        for x in s["bots"].values():
            x["task"] = None
        for bid in pairs[2] + pairs[3]:                                             # a little apart from the crowd: a creature looks to its nearest neighbours
            s["bots"][bid]["pos"] = [pos[0] + 2, pos[1]]
        ok = lambda a, b: f"raise:{b}" in [o["id"] for o in engine.options(s, rules, a)]
        self.assertTrue(ok(*pairs[2]))
        engine.command(s, rules, {"bot": pairs[2][0], "intent": f"raise:{pairs[2][1]}", "consent": True})
        self.assertFalse(ok(*pairs[3]))                                             # twelve live there and one is coming: that is the most

    def test_inhabitants_have_looks_and_quirks_and_children_take_after_their_parents(self):
        rec, town = self.run_world("k.db", 3, 5)
        s = town.state
        bots = [s["bots"][k] for k in sorted(s["bots"])]
        for x in bots:
            self.assertEqual(sorted(x["look"]), ["belly", "ears", "eyes", "tail"])
            self.assertIn(x["quirk"], botlib.QUIRKS)
            self.assertIn(x["likes"], botlib.LIKES)
            self.assertTrue(botlib.byname(x).startswith("the "))
        self.assertGreater(len({json.dumps(x["look"], sort_keys=True) for x in bots}), 5)      # they don't all look alike
        self.assertIn(bots[0]["quirk"], botlib.describe(bots[0], full=True))
        self.assertNotIn(bots[0]["quirk"], botlib.describe(bots[0]))
        rng = engine.Rng(5)
        a, b = bots[0], bots[1]
        kids = [botlib.child_look(rng, a, b) for _ in range(200)]
        same = sum(1 for look, _ in kids for k in look if look[k] in (a["look"][k], b["look"][k]))
        self.assertGreater(same / 800, 0.85)                                                    # nearly always a parent's feature
        self.assertTrue(all(0 <= hue < 360 for _, hue in kids))

    def test_everyone_is_told_apart(self):
        """Names that begin and end unlike each other, and a quirk and a liking of one's own: "Rokko" and "Rokro" in
        one town were mixed up by whoever watched, and by the models."""
        start = lambda name: next(x for x in botlib.STARTS if name.startswith(x))
        end = lambda name: next(x for x in botlib.ENDS if name.endswith(x))
        for seed in range(1, 40):
            rules = json.loads(json.dumps(RULES))
            rules["start"]["bots"] = 16
            bots = list(engine.new_world(seed, rules)["bots"].values())
            for of in (lambda b: start(b["name"]), lambda b: end(b["name"]), lambda b: b["quirk"], lambda b: b["likes"]):
                self.assertEqual(len({of(b) for b in bots}), 16)
            marked = lambda b: sorted(botlib.TRAITS, key=lambda t: (abs(b["traits"][t] - 0.5), t), reverse=True)[:3]
            for b in bots:                                                                      # a byname says something true: one of its three most marked traits
                self.assertIn(b["byname"], [names[t][b["traits"][t] >= 0.5] for t in marked(b) for names in (botlib.BYNAMES, botlib.OR)])
            self.assertEqual(len({b["byname"] for b in bots[:10]}), 10)                         # and the first ten are each called something else
            self.assertGreaterEqual(len({b["byname"] for b in bots}), 14)
        old = {"traits": dict(bots[0]["traits"])}                                               # someone from a world made before bynames were kept: the trait that marks it most
        self.assertEqual(botlib.byname(old), botlib.BYNAMES[marked(old)[0]][old["traits"][marked(old)[0]] >= 0.5])
        # a founder rolled again fits in with the others, and they stay who they were
        rules = json.loads(json.dumps(RULES))
        before = engine.new_world(7, rules)["bots"]
        rules["start"]["founders"] = [None, None, {"roll": 3}]
        after = engine.new_world(7, rules)["bots"]
        same = lambda bots: {k: {x: y for x, y in v.items() if x != "byname"} for k, v in bots.items() if k != "b3"}       # (what they are called may shift with who is there)
        self.assertEqual(same(before), same(after))
        self.assertNotEqual(before["b3"]["name"], after["b3"]["name"])
        for of in (lambda b: start(b["name"]), lambda b: b["quirk"], lambda b: b["likes"]):
            self.assertEqual(len({of(b) for b in after.values()}), len(after))
        # a child gets a name unlike the living, and a quirk none of them has
        rng, taken = engine.Rng(11), {b["name"] for b in after.values()}
        name = botlib.new_name(rng, taken)
        self.assertNotIn(start(name), {start(n) for n in taken})
        child = botlib.new_bot(rng, "b99", name, [0, 0], 0, others=after.values())
        self.assertNotIn(child["quirk"], {b["quirk"] for b in after.values()})
        self.assertNotIn(child["likes"], {b["likes"] for b in after.values()})
        # when every start and every quirk is taken, it goes on all the same
        many = set()
        for _ in range(len(botlib.STARTS) * len(botlib.ENDS)):
            many.add(botlib.new_name(rng, many))
        self.assertEqual(len(many), len(botlib.STARTS) * len(botlib.ENDS))                      # every name there is, each once
        self.assertNotIn(botlib.new_name(rng, many), many)
        crowd = [{"quirk": q, "likes": l} for q in botlib.QUIRKS for l in botlib.LIKES[:1]] + [{"quirk": "", "likes": l} for l in botlib.LIKES]
        self.assertIn(botlib.new_bot(rng, "b100", "Miro", [0, 0], 0, others=crowd)["quirk"], botlib.QUIRKS)

    def test_what_a_mind_writes_is_kept_with_the_model_that_wrote_it(self):
        rec, town = self.run_world("y.db", 3, 5)
        s = town.state
        a = sorted(s["bots"])[0]
        out = engine.command(s, RULES, {"bot": a, "bio": "  Miro is a careful\ncreature who hums.  ", "model": "Chat-8B"})
        self.assertEqual((out[0]["k"], out[0]["text"], out[0]["model"]), ("bio", "Miro is a careful creature who hums.", "Chat-8B"))
        self.assertEqual(s["bots"][a]["bio"], "Miro is a careful creature who hums.")
        out = engine.command(s, RULES, {"chronicle": "It was a quiet day.", "day": 2})
        self.assertEqual(out, [{"t": s["tick"], "k": "chronicle", "day": 2, "text": "It was a quiet day."}])
        self.assertEqual(engine.command(s, RULES, {"chronicle": "  "}), [])
        out = engine.command(s, RULES, {"bot": a, "custom": "We share our fish.", "yes": [a, "b2", "b3"], "no": ["b4"]})
        self.assertEqual((out[0]["kept"], out[0]["for"], out[0]["against"]), (True, [a, "b2", "b3"], ["b4"]))
        self.assertEqual(s["bots"][a]["feel"][0], "glad")

    def test_two_who_just_talked_do_not_walk_up_to_each_other_again_at_once(self):
        rec, town = self.run_world("t.db", 3, 5)
        s = town.state
        a, b = sorted(s["bots"])[:2]
        for x in s["bots"].values():
            x.update(task=None, pos=[0, 0])                 # the others are far away: these two have only each other
        s["bots"][a]["pos"] = list(s["center"])
        s["bots"][b]["pos"] = [s["center"][0] + 1, s["center"][1]]
        s["bots"][sorted(s["bots"])[2]]["pos"] = [s["center"][0], s["center"][1] + 2]      # and one neighbour more
        self.assertIn(f"talk:{b}", [o["id"] for o in engine.options(s, RULES, a)])
        engine.command(s, RULES, {"bot": a, "intent": f"talk:{b}"})
        for _ in range(RULES["talk_time"] + 2):
            engine.step(s, RULES)
        self.assertEqual(s["bots"][a]["met"][b], s["bots"][b]["met"][a])
        for x in (a, b):
            s["bots"][x]["task"] = None
        self.assertNotIn(f"talk:{b}", [o["id"] for o in engine.options(s, RULES, a)])
        self.assertNotIn(f"talk:{a}", [o["id"] for o in engine.options(s, RULES, b)])
        self.assertTrue([o for o in engine.options(s, RULES, a) if o["id"].startswith("talk:")])      # others are still there to talk to
        s["bots"][b]["hunger"], s["bots"][a]["pack"] = 80.0, {"food": 5}
        self.assertIn(f"give:{b}", [o["id"] for o in engine.options(s, RULES, a)])                    # but food for a hungry one doesn't wait
        s["tick"] += RULES["talk_again"]
        self.assertIn(f"talk:{b}", [o["id"] for o in engine.options(s, RULES, a)])
        # two who set out towards each other at the same moment have one talk, not two
        c, d = sorted(s["bots"])[2:4]
        for x in s["bots"].values():
            x["task"] = None
        s["bots"][c]["pos"], s["bots"][d]["pos"] = [10, 10], [14, 10]
        s["rows"][10] = s["rows"][10][:8] + "........" + s["rows"][10][16:]
        for key in [k for k in s["nodes"] if k.split(",")[1] == "10" and 8 <= int(k.split(",")[0]) < 16]:
            del s["nodes"][key]
        engine.command(s, RULES, {"bot": c, "intent": f"talk:{d}"})
        engine.command(s, RULES, {"bot": d, "intent": f"talk:{c}"})
        seen = []
        for _ in range(60):
            seen += [e["k"] for e in engine.step(s, RULES) if e["k"] in ("greet", "meet") and {e["a"], e["b"]} == {c, d}]
        self.assertEqual(seen, ["greet", "meet"])

    def test_a_shift_of_work_ends_and_looking_around_can_feed(self):
        rec, town = self.run_world("s.db", 3, 5)
        s = town.state
        a = sorted(s["bots"])[0]
        s["bots"][a].update(task=None, pack={"wood": 4}, energy=100.0, hunger=0.0)
        hid = self.found(s, a, "field")
        ticks = 0
        while s["bots"][a]["task"] is not None and ticks < 400:
            engine.step(s, RULES)
            ticks += 1
        self.assertFalse(s["buildings"][hid]["done"])                             # a field takes more than one shift
        self.assertLess(ticks, RULES["shift"] + 40)
        self.assertGreater(s["buildings"][hid]["progress"], 40)
        found = 0
        for i in range(60):                                                       # looking around: now and then something to eat
            s["bots"][a].update(task=None, pack={}, walked=-10 ** 9)              # (as if each walk were hours after the last)
            engine.command(s, RULES, {"bot": a, "intent": "explore"})
            for _ in range(80):
                if s["bots"][a]["task"] is None:
                    break
                engine.step(s, RULES)
            found += s["bots"][a]["pack"].get("food", 0) > 0
        self.assertTrue(5 < found < 40, found)

    def test_looking_at_the_past_changes_nothing(self):
        rec, town = self.run_world("p.db", 5, 900)
        before = engine.digest(town.state)
        rec.state_at(rec.first_tick() + 300)
        self.assertEqual(engine.digest(town.state), before)


if __name__ == "__main__":
    unittest.main()
