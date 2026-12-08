"""A town that grows outward: its ages (camp, village, town, city), the trails its people wear into the land and the
paths they pave, bridges to land nobody could reach, houses of their own, and a wall round it all."""
import contextlib, json, os, shutil, tempfile, unittest
from pathlib import Path
from town import bots as botlib
from town import engine, host, minds, record, runner, server, story

RULES = json.loads((Path(__file__).resolve().parent.parent / "town" / "rules.json").read_text())


@contextlib.contextmanager
def folder(test):
    """A folder for the worlds of one test. It goes when the test is over, after what the test closes on its way out
    (`addCleanup(rec.close)`), and not where the `with` ends: Windows deletes no file that is still open."""
    tmp = tempfile.mkdtemp()
    test.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
    yield tmp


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


def stands(s, kind, at, hid=None, **more):
    hid = hid or f"h9{len(s['buildings'])}"
    cx, cy = s["center"]
    s["buildings"][hid] = dict({"id": hid, "kind": kind, "pos": [cx + at[0], cy + at[1]], "done": True, "progress": 9999.0, "by": "b1", "since": 0, "name": "", "touched": 0}, **more)
    if kind == "store":
        s["buildings"][hid]["goods"] = {}
    engine._memo.clear()
    return s["buildings"][hid]


def ids(s, rules, bid):
    return [o["id"] for o in engine.options(s, rules, bid)]


def hours(s, rules, n=1):
    out = []
    for _ in range(60 * n):
        out += engine.step(s, rules)
    return out


class Ages(unittest.TestCase):
    def test_a_camp_becomes_a_village_and_a_town(self):
        s, rules = world(7)
        self.assertEqual((engine.age(s, rules), engine.age_name(s, rules), engine.age_name(s, rules, True)), (0, "camp", "a camp"))
        nxt = engine._next_age(s, rules)
        self.assertEqual((nxt["name"], nxt["people"], nxt["stands"], nxt["lacks"]), ("village", [10, 4], [0, 5], ["shelter", "store", "field"]))
        self.assertIn("The camp of 10 has no shelter", minds.town_facts(s, rules))
        self.assertIn("To be a village it still needs 5 things built (it has 0), a shelter, a store and a field.", minds.could_use(s, rules))
        for i, kind in enumerate(("shelter", "store", "field", "shelter")):
            stands(s, kind, (3 * i - 5, 4))
        self.assertEqual([e for e in hours(s, rules) if e["k"] == "age"], [])                # four things stand: not yet
        stands(s, "shelter", (6, -4))
        grown = [e for e in hours(s, rules) if e["k"] == "age"]
        self.assertEqual([(e["age"], e["name"], e["people"], e["stands"]) for e in grown], [(1, "village", 10, 5)])
        self.assertEqual((s["age"], engine.age_name(s, rules, True)), (1, "a village"))
        self.assertIn("The village of 10 has", minds.town_facts(s, rules))
        self.assertEqual(engine._next_age(s, rules)["lacks"], ["workshop", "well", "meeting_place", "weaver"])
        self.assertEqual([e for e in hours(s, rules) if e["k"] == "age"], [])                # told once
        # it never goes back
        for hid in list(s["buildings"])[:3]:
            del s["buildings"][hid]
        hours(s, rules)
        self.assertEqual(engine.age(s, rules), 1)
        frame = server.frame(s, rules)
        self.assertEqual((frame["age"], frame["age_name"]), (1, "village"))

    def test_a_city_needs_people_and_a_closed_wall(self):
        s, rules = world(7)
        s["age"] = 2
        for i, kind in enumerate(["smithy"] + ["shelter"] * 21):
            stands(s, kind, (2 * (i % 8) - 8, 6 + 2 * (i // 8)))
        nxt = engine._next_age(s, rules)
        self.assertEqual((nxt["name"], nxt["people"], nxt["stands"], nxt["lacks"]), ("city", [10, 18], [22, 22], ["wall"]))
        s["wall"] = {"closed": True}
        self.assertEqual(engine._next_age(s, rules)["lacks"], [])
        self.assertEqual([e for e in hours(s, rules) if e["k"] == "age"], [])                # ten are no city
        for i in range(8):
            s["bots"][f"b{20 + i}"] = dict(json.loads(json.dumps(s["bots"]["b1"])), id=f"b{20 + i}", name=f"New{i}")
        self.assertEqual([e["name"] for e in hours(s, rules) if e["k"] == "age"], ["city"])
        after = engine._next_age(s, rules)                                                    # after a city comes a great city (7.1): it asks for more of everything, a great work and a speaker
        self.assertEqual((after["name"], after["people"], after["stands"], after["lacks"]), ("great city", [18, 24], [22, 30], ["great_work", "speaker"]))
        self.assertIn("To be a great city it still needs 24 inhabitants (it has 18), 30 things built (it has 22), a great work and a speaker.", minds.could_use(s, rules))
        del rules["greater"]; engine._memo.clear()
        self.assertIsNone(engine._next_age(s, rules))                                         # (in a world that knows no stage after the city, nothing comes after it)
        self.assertNotIn("To be", minds.could_use(s, rules))

    def test_a_world_from_before_gets_its_age_when_it_is_opened(self):
        with tempfile.TemporaryDirectory() as d:
            old = still()
            del old["ages"]
            rec, state = record.Record.create(os.path.join(d, "old.db"), 7, old)
            try:
                for i, kind in enumerate(("shelter", "store", "field", "shelter", "shelter")):
                    stands(state, kind, (3 * i - 6, 4))
                rec._snapshot(state)
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '12')")
                self.assertEqual((engine.age(state, old), engine.age_name(state, old, True)), (0, "a town"))       # its past knew no ages: there it is "the town", as it was
                self.assertTrue(rec.engine_changed(host.RULES))
                rules = rec.rules()
                self.assertEqual(rules["since"]["ages"], rec.last_tick())
                town = runner.Town(rec, state, minds.Scripted(5))
                events = []
                for _ in range(61):
                    events += town.turn()
                self.assertEqual([e["name"] for e in events if e["k"] == "age"], ["village"])
                cards = [c for c in story.cards(rec, rec.first_tick(), state["tick"]) if c["kind"] == "age"]
                self.assertEqual([(c["name"], c["people"]) for c in cards], [("village", 10)])
                self.assertEqual([p[1] for p in story.pins(rec, rec.first_tick(), state["tick"]) if p[1] == "age"], ["age"])
                self.assertEqual(engine.digest(rec.latest()), engine.digest(state))
            finally:
                rec.close()


class Ways(unittest.TestCase):
    def walk(self, s, rules, bid, to, times=1):
        """Send someone back and forth between where it stands and `to`."""
        bot = s["bots"][bid]
        home = list(bot["pos"])
        for i in range(2 * times):
            goal = to if i % 2 == 0 else home
            dist, prev = engine.reach(s, rules, bot["pos"])
            bot["task"] = {"kind": "explore", "arg": "", "path": engine._way(s, prev, goal), "left": 1, "wait": 0}
            while bot["task"] and bot["task"]["path"]:
                engine.step(s, rules)
            bot["task"] = None
        return home

    def test_where_many_feet_go_a_trail_wears_in(self):
        s, rules = world(7)
        rule = rules["trails"]
        a = "b1"
        cx, cy = s["center"]
        s["bots"][a]["pos"] = [cx, cy]
        self.assertEqual((engine.worn(s, rules), s.get("ways_v", 0)), ([], 0))
        self.walk(s, rules, a, [cx + 4, cy], times=5)                                  # ten times along four tiles: not a trail yet
        self.assertEqual(s["trails"][f"{cx + 2},{cy}"], 10)
        self.assertEqual(engine.worn(s, rules), [])
        self.walk(s, rules, a, [cx + 4, cy], times=1)
        way = engine.worn(s, rules)
        self.assertEqual(sorted(w[:2] for w in way if w[2] == 1)[:3], [[cx + 1, cy], [cx + 2, cy], [cx + 3, cy]])       # twelve: it shows
        self.assertGreater(s["ways_v"], 0)                                             # (the page is told to fetch the land anew)
        self.assertEqual(server.frame(s, rules, nodes=True)["ways"], way)
        self.assertEqual(server.frame(s, rules)["ways_v"], s["ways_v"])
        self.walk(s, rules, a, [cx + 4, cy], times=15)
        self.assertEqual([w[2] for w in engine.worn(s, rules) if w[:2] == [cx + 2, cy]], [2])        # trodden deep
        s["trails"][f"{cx + 2},{cy}"] = 500
        self.walk(s, rules, a, [cx + 4, cy], times=1)
        self.assertEqual(s["trails"][f"{cx + 2},{cy}"], 500)                           # (it wears no deeper than deep)
        # nothing wears in where something stands
        stands(s, "shelter", (2, 1))
        s["bots"][a]["pos"] = [cx, cy + 1]
        self.walk(s, rules, a, [cx + 2, cy + 1], times=3)
        self.assertNotIn(f"{cx + 2},{cy + 1}", s["trails"])
        self.assertEqual(s["trails"][f"{cx + 1},{cy + 1}"], 6)

    def test_a_trail_makes_forest_and_rock_quicker_to_cross(self):
        s, rules = world(7)
        w = s["size"][0]
        forest = rules["terrain"]["forest"]["char"]
        x, y = next((x, y) for y in range(64) for x in range(64) if s["rows"][y][x] == forest)
        self.assertEqual(engine._costs(s, rules)[y * w + x], 2)
        s["trails"] = {f"{x},{y}": rules["trails"]["trail"] - 1}
        s["ways_v"] = 1
        self.assertEqual(engine._costs(s, rules)[y * w + x], 2)
        s["trails"][f"{x},{y}"] += 1
        s["ways_v"] = 2
        self.assertEqual(engine._costs(s, rules)[y * w + x], 1)                        # a trail through the forest: as quick as a meadow
        rock = rules["terrain"]["rock"]["char"]
        rx, ry = next((x, y) for y in range(64) for x in range(64) if s["rows"][y][x] == rock)
        s["trails"][f"{rx},{ry}"] = 99
        s["ways_v"] = 3
        self.assertEqual(engine._costs(s, rules)[ry * w + rx], 2)                      # over rock: two instead of three
        s["paved"] = {f"{rx},{ry}": 1}
        s["ways_v"] = 4
        self.assertEqual(engine._costs(s, rules)[ry * w + rx], 1)                      # paved: quick whatever lies under it

    def test_a_trail_nobody_walks_grows_over(self):
        s, rules = world(7)
        cx, cy = s["center"]
        s["trails"] = {f"{cx + 1},{cy}": 12, f"{cx + 2},{cy}": 60, f"{cx + 3},{cy}": 1}
        s["ways_v"] = 5
        for b in s["bots"].values():
            b.update(task={"kind": "rest", "arg": "", "path": [], "left": 99999, "wait": 0}, pos=[cx - 6, cy - 6], hunger=0.0)
        s["tick"] = rules["day"] * 2 - 1
        engine.step(s, rules)
        self.assertEqual(s["trails"], {f"{cx + 1},{cy}": 10, f"{cx + 2},{cy}": 51})    # a little less every day; the faintest is gone
        self.assertEqual(s["ways_v"], 6)                                               # one of them is no trail any more
        self.assertEqual(engine.worn(s, rules), [[cx + 2, cy, 2]])

    def test_a_village_paves_what_is_trodden_deep(self):
        s, rules = world(7)
        a = "b1"
        A = s["bots"][a]
        cx, cy = s["center"]
        A["pos"] = [cx, cy]
        s["trails"] = {f"{cx + i},{cy}": 60 for i in range(2, 9)}
        s["ways_v"] = 1
        A["pack"] = {"stone": 6}
        self.assertNotIn("pave", ids(s, rules, a))                                      # a camp paves nothing
        s["age"] = 1
        opt = next(o for o in engine.options(s, rules, a) if o["id"] == "pave")
        self.assertEqual((opt["group"], opt["spot"], opt["brief"]), ("work", [cx + 2, cy], "pave the most trodden trail with stone"))
        self.assertIn("(7 stretches of it are worn deep)", opt["text"])
        A["pack"] = {}
        self.assertNotIn("pave", ids(s, rules, a))                                      # without a stone at hand there is nothing to lay
        A["pack"] = {"stone": 6}
        engine.command(s, rules, {"bot": a, "intent": "pave"})
        events = []
        for _ in range(200):
            events += engine.step(s, rules)
            if A["task"] is None:
                break
        batch = rules["trails"]["pave"]["batch"]
        laid = [e for e in events if e["k"] == "paved"][0]
        self.assertEqual((laid["n"], laid["all"], A["pack"]["stone"]), (batch, batch, 6 - batch))        # four stretches at a time, a stone each
        self.assertEqual(sorted(s["paved"]), sorted(f"{cx + i},{cy}" for i in range(2, 2 + batch)))
        self.assertFalse(set(s["paved"]) & set(s["trails"]))                           # what is paved wears no more
        self.assertEqual([w[2] for w in engine.worn(s, rules)], [3] * batch + [2] * (7 - batch))
        self.assertEqual(A["skill"]["build"], batch)                                    # and it is a builder's practice
        self.assertIn("paved a stretch of the trail", minds.lately(events, s, a))
        self.assertGreater(minds.weigh(s, rules, A, {"id": "pave"}), 20)
        # a village paves its busiest way and no more: so many stretches at each age
        s["paved"].update({f"{cx + i},{cy + 9}": 1 for i in range(rules["trails"]["pave"]["most"][1] - len(s["paved"]))})
        A["task"] = None
        self.assertNotIn("pave", ids(s, rules, a))
        s["age"] = 2
        self.assertIn("pave", ids(s, rules, a))                                         # a town paves its streets


def flat(s, rules, water=(), rock=()):
    """The land made plain meadow (nothing grows on it), with water and rock where asked: [(x0, y0, x1, y1)] in steps from the middle."""
    w, h = s["size"]
    cx, cy = s["center"]
    rows = [["."] * w for _ in range(h)]
    for ch, areas in (("~", water), ("^", rock)):
        for x0, y0, x1, y1 in areas:
            for y in range(max(0, cy + y0), min(h, cy + y1 + 1)):
                for x in range(max(0, cx + x0), min(w, cx + x1 + 1)):
                    rows[y][x] = ch
    s["rows"] = ["".join(r) for r in rows]
    s["nodes"] = {}
    engine._memo.clear()
    return s


def do(s, rules, bid, intent, most=900):
    """Choose it and let time pass until the task is over; returns what happened."""
    out = engine.command(s, rules, {"bot": bid, "intent": intent})
    assert out[0]["k"] == "choose", out
    for _ in range(most):
        out += engine.step(s, rules)
        if s["bots"][bid]["task"] is None:
            break
    return out


def village(seed=7, **goods):
    """A village on plain land: a shelter, a store with goods in it, a workshop."""
    s, rules = world(seed)
    flat(s, rules)
    s["age"] = 1
    stands(s, "shelter", (-3, 0), "h70")
    stands(s, "store", (0, -3), "h71")["goods"].update(dict({"food": 60}, **goods))
    stands(s, "workshop", (3, 0), "h72")
    return s, rules


def kinds(events, k):
    return [e for e in events if e["k"] == k]


class Bridges(unittest.TestCase):
    def test_a_land_with_nothing_beyond_its_water_gets_an_island(self):
        plain = still()
        del plain["islet"]
        found = 0
        for seed in (3, 5, 7, 11):
            engine._memo.clear()
            before = engine.new_world(seed, plain)
            had = engine._bridge_site(before, plain)
            engine._memo.clear()
            s = engine.new_world(seed, still())
            isle = [(x, y) for y in range(64) for x in range(64) if s["rows"][y][x] != before["rows"][y][x]]
            if had:                                # a land that has a place for a bridge stays as it is
                self.assertEqual(isle, [])
                continue
            found += 1
            self.assertGreaterEqual(len(isle), 8)
            self.assertTrue(all(before["rows"][y][x] == "~" and s["rows"][y][x] != "~" for x, y in isle))       # land where water was, and nothing else is changed
            site = engine._bridge_site(s, still())
            self.assertEqual(site["to"], "island")
            self.assertTrue(1 <= len(site["span"]) <= 6 and tuple(site["far"]) in isle)
            piece, sizes, steps = engine._land(s, still())
            self.assertEqual(steps[site["far"][1] * 64 + site["far"][0]], -1)           # nobody can walk there
            on = [s["nodes"].get(f"{x},{y}", {}).get("kind") for x, y in isle]
            self.assertTrue("ore" in on or "boulder" in on, on)                         # rock in its middle, with something in it
            self.assertEqual([b["name"] for b in s["bots"].values()], [b["name"] for b in before["bots"].values()])
            self.assertEqual({k: n for k, n in s["nodes"].items() if tuple(int(v) for v in k.split(",")) not in isle}, before["nodes"])
        self.assertGreaterEqual(found, 2)

    def town(self):
        s, rules = village(7, wood=60, stone=30)
        flat(s, rules, water=[(8, -40, 10, 40)])                                       # a channel three tiles wide, east of the town: beyond it lies land nobody can reach
        return s, rules

    def test_where_a_bridge_goes(self):
        s, rules = self.town()
        cx, cy = s["center"]
        site = engine._bridge_site(s, rules)
        self.assertEqual((site["foot"], site["span"], site["far"], site["to"]), ([cx + 7, cy], [[cx + 8, cy], [cx + 9, cy], [cx + 10, cy]], [cx + 11, cy], "island"))
        self.assertEqual(engine.cost_of(s, rules, "bridge"), {"wood": 18, "stone": 6})  # so much for every tile of water
        flat(s, rules, water=[(8, -40, 14, 40)])
        self.assertIsNone(engine._bridge_site(s, rules))                                # seven tiles of water: too wide
        flat(s, rules, water=[(8, -40, 10, 40)])
        a = "b1"
        A = s["bots"][a]
        A["pack"] = {"wood": 4}
        self.assertIn("build:bridge", ids(s, rules, a))
        opt = next(o for o in engine.options(s, rules, a) if o["id"] == "build:bridge")
        self.assertEqual(opt["text"], "start building a bridge across 3 tiles of water, to land nobody has ever set foot on: there is more to find there (the town has 0)")
        self.assertIn("(it takes 18 wood and 6 stone; the town has none)", opt["short"])
        self.assertIn("a bridge to land beyond the water (18 wood and 6 stone)", minds.could_use(s, rules))
        s["age"] = 0
        self.assertNotIn("build:bridge", ids(s, rules, a))                              # a camp builds no bridge
        s["age"] = 1
        del s["buildings"]["h72"]
        engine._memo.clear()
        self.assertNotIn("build:bridge", ids(s, rules, a))                              # nor a village without a workshop
        old = dict(rules)
        del old["bridges"]
        self.assertIsNone(engine._bridge_site(s, old))                                  # (a world that knows no bridges)

    def test_it_is_built_from_shore_to_shore_and_then_the_land_beyond_is_theirs(self):
        s, rules = self.town()
        cx, cy = s["center"]
        w = s["size"][0]
        a, b = "b1", "b2"
        A = s["bots"][a]
        A.update(pos=[cx + 2, cy], pack={"wood": 4})
        dist, _ = engine.reach(s, rules, [cx + 7, cy], far=True)
        self.assertEqual(dist[cy * w + cx + 11], -1)
        events = do(s, rules, a, "build:bridge")
        site = kinds(events, "site")[0]
        self.assertEqual((site["kind"], site["pos"], site["span"], site["to"]), ("bridge", [cx + 7, cy], 3, "island"))
        hid = site["building"]
        B = s["buildings"][hid]
        self.assertEqual((B["span"], B["far"], B["work"], B["done"]), ([[cx + 8, cy], [cx + 9, cy], [cx + 10, cy]], [cx + 11, cy], 3 * rules["bridges"]["work"], False))
        self.assertEqual(engine.lacking(B), {})                                         # the store had it all: brought by whoever marked it out
        self.assertEqual(s["buildings"]["h71"]["goods"]["wood"], 60 - 14)
        self.assertNotIn("build:bridge", ids(s, rules, b))                              # one bridge at a time
        frame = server.frame(s, rules)
        shown = next(x for x in frame["buildings"] if x["id"] == hid)
        self.assertEqual((shown["span"], shown["cost"], shown["done"]), (B["span"], {"wood": 18, "stone": 6}, False))
        B["progress"] = B["work"] - 5.0
        A["task"] = None
        events = do(s, rules, a, f"help:{hid}")
        built = kinds(events, "built")[0]
        self.assertEqual((built["kind"], built["span"], built["to"], built["far"]), ("bridge", 3, "island", [cx + 11, cy]))
        dist, _ = engine.reach(s, rules, [cx + 7, cy], far=True)
        self.assertEqual(dist[cy * w + cx + 11], 4)                                     # across: a step a tile
        self.assertGreater(dist[(cy + 5) * w + cx + 20], 0)                             # and on into the land beyond
        self.assertIsNone(engine._bridge_site(s, rules))                                # nothing else lies beyond water here
        self.assertNotIn("build:bridge", ids(s, rules, b))
        # walked over, not round: and its planks don't wear into a trail
        A["task"] = {"kind": "explore", "arg": "", "path": engine._way(s, engine.reach(s, rules, A["pos"])[1], [cx + 12, cy]), "left": 1, "wait": 0}
        self.assertIn([cx + 9, cy], A["task"]["path"])
        for _ in range(40):
            engine.step(s, rules)
        self.assertEqual(A["pos"], [cx + 12, cy])
        self.assertFalse([k for k in s.get("trails", {}) if k in (f"{cx + 8},{cy}", f"{cx + 9},{cy}", f"{cx + 10},{cy}")])
        self.assertIn(f"{cx + 11},{cy}", s["trails"])
        self.assertIn("a bridge across the water", minds.town_facts(s, rules))
        self.assertEqual(engine._next_age(s, rules)["stands"][0], 4)                    # it is one of the things the town has built

    def test_a_long_way_round_is_cut_short(self):
        s, rules = village(7, wood=60, stone=30)
        flat(s, rules, water=[(-20, 5, 20, 6)])                                         # a long arm of water south of the town: the land beyond is the town's own, a long way round
        cx, cy = s["center"]
        site = engine._bridge_site(s, rules)
        self.assertEqual((site["to"], site["foot"], len(site["span"]), site["far"]), ("shore", [cx, cy + 4], 2, [cx, cy + 7]))
        self.assertEqual(site["saves"], 42)                                             # twenty-odd steps to its end and as many back, instead of straight across
        s["bots"]["b1"]["pack"] = {"wood": 2}
        opt = next(o for o in engine.options(s, rules, "b1") if o["id"] == "build:bridge")
        self.assertIn("a bridge across 2 tiles of water, which saves everyone a walk of 42 steps round the water", opt["text"])
        flat(s, rules, water=[(-6, 5, 6, 6)])
        self.assertIsNone(engine._bridge_site(s, rules))                                # a pond one walks round in a moment needs none


class Houses(unittest.TestCase):
    def test_a_house_of_ones_own(self):
        s, rules = village(7, wood=60, stone=30)
        a, b = "b1", "b2"
        A, B = s["bots"][a], s["bots"][b]
        A["pack"] = {"wood": 3}
        opt = next(o for o in engine.options(s, rules, a) if o["id"] == "build:house")
        he = botlib.pro(A)
        self.assertEqual(opt["text"], f"build a house for {he['himself']} (it takes 22 wood and 4 stone): a home of {he['his']} own, where {he['he']} rests better than in a shelter, and which can be made finer later")
        self.assertEqual((opt["group"], minds.kind_text("home", [opt], A)), ("home", f"build a house for {he['himself']}: a home of {he['his']} own, where {he['he']} rests better than in a shelter"))
        self.assertGreater(minds.weigh(s, rules, A, opt), 30)
        s["age"] = 0
        self.assertNotIn("build:house", ids(s, rules, a))                               # a camp has other things to see to
        s["age"] = 1
        s["bots"]["b3"].update(born=s["tick"] - 3 * rules["day"], pack={"wood": 3})
        self.assertNotIn("build:house", ids(s, rules, "b3"))                            # (a child builds none)
        events = do(s, rules, a, "build:house")
        site = kinds(events, "site")[0]
        hid = site["building"]
        H = s["buildings"][hid]
        cx, cy = s["center"]
        self.assertEqual((H["kind"], H["owners"], H["level"], H["done"]), ("house", [a], 1, False))
        self.assertGreaterEqual(abs(H["pos"][0] - cx) + abs(H["pos"][1] - cy), rules["houses"]["from"])       # a little way out: the middle belongs to all
        B["pack"] = {"wood": 3}
        self.assertIn("build:house", ids(s, rules, b))                                  # two houses may be going up at a time
        rules["houses"]["open"] = 1
        self.assertNotIn("build:house", ids(s, rules, b))                               # (not more than the town's rule allows)
        rules["houses"]["open"] = 2
        helps = next(o for o in engine.options(s, rules, b) if o["id"] == f"help:{hid}")
        self.assertEqual(helps["text"], f"work on {A['name']}'s house, which is unfinished")       # but a neighbour can lend a hand
        mine = next(o for o in engine.options(s, rules, a) if o["id"] == f"help:{hid}") if engine.free(A) else None
        H["progress"] = rules["buildings"]["house"]["work"] - 5.0
        A["task"] = None
        own = next(o for o in engine.options(s, rules, a) if o["id"] == f"help:{hid}")
        self.assertEqual((own["text"], own["group"], helps["group"]), (f"work on {he['his']} own house, which is unfinished", "home", "work"))       # its own affair; for a neighbour, one of the town's works
        self.assertTrue(minds.kind_text("home", [own], A).startswith(f"work on {he['his']} own house, which is unfinished ("))
        events = do(s, rules, a, f"help:{hid}")
        built = kinds(events, "built")[0]
        self.assertEqual((built["kind"], built["owners"], A["home"]), ("house", [a], hid))
        self.assertEqual(engine.house_of(s, A)["id"], hid)
        self.assertIn(f"has a house of {he['his']} own: a timber house.", minds.situation(s, rules, a))
        self.assertNotIn("build:house", ids(s, rules, a))                               # it has one
        self.assertIn("build:house", ids(s, rules, b))                                  # and now the next can build
        self.assertIn("a house that belongs to its builder", minds.town_facts(s, rules))
        frame = server.frame(s, rules)
        self.assertEqual([(x["level"], x["owners"]) for x in frame["buildings"] if x["id"] == hid], [(1, [a])])
        card = server.bot_card(s, rules, a)["home"]
        self.assertEqual((card["kind"], card["own"], card["level"]), ("house", True, 1))
        # in a house of its own it rests better than in the shelter
        B.update(home="h70", pos=list(s["buildings"]["h70"]["pos"]), energy=40.0, task={"kind": "rest", "arg": "", "path": [], "left": 50, "wait": 0})
        A.update(pos=list(H["pos"]), energy=40.0, task={"kind": "rest", "arg": "", "path": [], "left": 50, "wait": 0})
        for _ in range(40):
            engine.step(s, rules)
        self.assertAlmostEqual(A["energy"] - 40.0, 40 * rules["houses"]["levels"][0]["rest"], places=1)
        self.assertAlmostEqual(B["energy"] - 40.0, 40 * rules["needs"]["rest_shelter"], places=1)

    def test_it_is_raised_in_two_steps(self):
        s, rules = village(7, wood=60, stone=30, bricks=40)
        a = "b1"
        A = s["bots"][a]
        H = stands(s, "house", (5, 2), "h80", owners=[a], level=1)
        A["home"] = "h80"
        self.assertFalse([i for i in ids(s, rules, a) if i.startswith("improve:")])     # bricks alone are not enough: nobody here knows how to fire them
        stands(s, "kiln", (3, -4), "h73")
        opt = next(o for o in engine.options(s, rules, a) if o["id"] == "improve:h80")
        he = botlib.pro(A)
        self.assertEqual(opt["text"], f"raise {he['his']} house: walls of brick instead of timber, and a chimney (it takes 16 bricks and 6 stone): a warm house, in which {he['he']} rests better still")
        self.assertEqual(opt["group"], "home")
        self.assertFalse([i for i in ids(s, rules, "b2") if i.startswith("improve:")])  # (it is not b2's house)
        s["buildings"]["h71"]["goods"].update(bricks=0, stone=0)
        self.assertFalse([i for i in ids(s, rules, a) if i.startswith("improve:")])     # nothing at hand to begin with
        self.assertEqual(engine._own_wants(s, rules).get("bricks"), 16)                 # but the town knows that bricks are wanted now
        s["buildings"]["h71"]["goods"].update(bricks=40, stone=30)
        engine._memo.clear()
        out = engine.command(s, rules, {"bot": a, "intent": "improve:h80"})
        self.assertEqual([e["k"] for e in out], ["choose", "raising"])
        self.assertEqual((H["up"]["level"], H["up"]["need"], H["done"], A["home"]), (2, {"bricks": 16, "stone": 6}, True, "h80"))       # it stays a home while it is being raised
        self.assertEqual(engine.lacking(H), {"bricks": 16, "stone": 6})
        events = []
        for _ in range(200):
            events += engine.step(s, rules)
            if A["task"] is None:
                break
        self.assertEqual((kinds(events, "brought")[0]["res"], engine.lacking(H)), ({"bricks": 16, "stone": 6}, {}))
        self.assertIn("a house that is being raised", minds.town_facts(s, rules))
        frame = server.frame(s, rules)
        up = next(x for x in frame["buildings"] if x["id"] == "h80")["up"]
        self.assertEqual((up["level"], up["need"]), (2, {}))
        other = next(o for o in engine.options(s, rules, "b2") if o["id"] == "help:h80")
        self.assertTrue(other["text"].startswith(f"work on raising {A['name']}'s house"), other["text"])
        H["up"]["progress"] = H["up"]["work"] - 5.0
        A["task"] = None
        events = do(s, rules, a, "help:h80")
        raised = kinds(events, "raised")[0]
        self.assertEqual((raised["level"], raised["owners"], H["level"], "up" in H), (2, [a], 2, False))
        self.assertIn("a brick house with a chimney.", minds.situation(s, rules, a))
        self.assertFalse([i for i in ids(s, rules, a) if i.startswith("improve:")])     # two floors are for a town
        s["age"] = 2
        self.assertEqual((engine._town_needs(s, rules).get("bricks"), s["buildings"]["h71"]["goods"]["bricks"]), (16, 24))
        self.assertFalse([i for i in ids(s, rules, a) if i.startswith("improve:")])     # and the town's own works come first: the smithy it could build takes sixteen bricks
        s["buildings"]["h71"]["goods"]["bricks"] = 36
        opt = next(o for o in engine.options(s, rules, a) if o["id"] == "improve:h80")
        self.assertIn("a second floor on top, and a garden beside it (it takes 20 bricks and 12 wood)", opt["text"])
        engine.command(s, rules, {"bot": a, "intent": "improve:h80"})
        H["up"]["need"] = {"bricks": 0, "wood": 0}
        H["up"]["progress"] = 300.0
        # a storm undoes some of the work, and a raising nobody touches for five days is given up: the house stays as it was
        s["bots"][a]["task"] = None
        for b in s["bots"].values():
            b.update(hunger=0.0, task={"kind": "rest", "arg": "", "path": [], "left": 10 ** 6, "wait": 0})
        events = []
        for _ in range(6 * rules["day"]):
            events += engine.step(s, rules)
        gone = kinds(events, "abandoned")[0]
        self.assertEqual((gone["building"], gone.get("raising"), H["level"], "up" in H, H["done"]), ("h80", True, 2, False, True))
        s["age"] = 2
        H["level"] = 3
        self.assertIsNone(engine._next_level(s, rules, H))                              # finer than that a house doesn't get

    def test_shelters_are_for_whoever_has_no_house(self):
        s, rules = village(7, wood=60, stone=30)
        self.assertEqual(engine._most(s, rules, "shelter"), 4)                          # ten without a house: beds for them and two to spare
        self.assertGreater(minds._wanted(s, rules)["shelter"], 0)
        for i, b in enumerate(s["bots"].values()):
            H = stands(s, "house", (8 + 2 * i, 6), f"h8{i}", owners=[b["id"]], level=1)
            b["home"] = H["id"]
        self.assertEqual(engine._most(s, rules, "shelter"), 1)                          # everyone lives in a house: one shelter is plenty
        self.assertNotIn("shelter", engine._lacks(s, rules))
        self.assertEqual(minds._wanted(s, rules)["shelter"], 0)
        old = dict(rules)
        del old["houses"]
        self.assertEqual(engine._most(s, old, "shelter"), 5)                            # (as a world from before counts)

    def test_who_lives_in_it(self):
        s, rules = village(7, wood=60, stone=30)
        a, b, c = "b1", "b2", "b3"
        A, B, C = s["bots"][a], s["bots"][b], s["bots"][c]
        A["sex"], B["sex"] = "she", "he"
        self.assertIsNone(engine.partner(s, A))
        kid = dict(json.loads(json.dumps(C)), id="b40", name="Pip", born=s["tick"] - 2 * rules["day"], parents=[a, b], home="h70")
        s["bots"]["b40"] = kid
        self.assertEqual((engine.partner(s, A)["id"], engine.partner(s, B)["id"]), (b, a))      # whoever one has a child with
        A["pack"] = {"wood": 3}
        opt = next(o for o in engine.options(s, rules, a) if o["id"] == "build:house")
        self.assertIn(f"build a house for herself and {B['name']} (it takes", opt["text"])
        events = do(s, rules, a, "build:house")
        hid = kinds(events, "site")[0]["building"]
        H = s["buildings"][hid]
        self.assertEqual(H["owners"], [a, b])                                           # it is theirs together
        B["pack"] = {"wood": 3}
        self.assertNotIn("build:house", ids(s, rules, b))
        H["progress"] = rules["buildings"]["house"]["work"] - 5.0
        A["task"] = None
        do(s, rules, a, f"help:{hid}")
        self.assertEqual((A["home"], B["home"], kid["home"]), (hid, hid, hid))          # and their child's home too
        self.assertIn(f"has a house of his own, together with {A['name']}", minds.situation(s, rules, b))
        self.assertIn(f"lives in {A['name']} and {B['name']}'s house.", minds.situation(s, rules, "b40"))
        self.assertTrue(engine._free_bed(s, rules, hid))                                # three in four beds
        self.assertEqual(engine._bed_for_child(s, rules, A, B), hid)                    # the next child would sleep there too, not in the shelter
        # a couple in a house of their own can raise a child even when every bed in the shelter is taken
        for i, o in enumerate(x for x in s["bots"].values() if x["id"] not in (a, b, "b40")):
            o["home"] = "h70" if i < 3 else None
        A["bonds"][b] = B["bonds"][a] = {"k": 0.9, "l": 0.9}
        A["last_child"] = B["last_child"] = -10 ** 9
        s["buildings"]["h71"]["goods"]["food"] = 80
        self.assertTrue(engine._can_raise(s, rules, A, B))
        s["bots"]["b41"] = dict(json.loads(json.dumps(kid)), id="b41", name="Pop", home=hid)
        self.assertFalse(engine._can_raise(s, rules, A, B))                             # (until the house is full)
        del s["bots"]["b41"]
        # the house outlives its builders: it goes to whoever still lives in it; and one that stands empty can be moved into
        s["tick"] = (s["tick"] // rules["day"] + 1) * rules["day"] - 1
        A["health"], A["hunger"] = 0.0, 100.0
        B["health"], B["hunger"] = 0.0, 100.0
        events = engine.step(s, rules)
        self.assertEqual(sorted(e["bot"] for e in kinds(events, "died")), [a, b])
        heir = kinds(events, "heir")[0]
        self.assertEqual((heir["bot"], heir["building"], H["owners"]), ("b40", hid, ["b40"]))
        s["bots"]["b40"]["health"], s["bots"]["b40"]["hunger"] = 0.0, 100.0
        s["tick"] += rules["day"] - 1
        engine.step(s, rules)
        self.assertEqual(H["owners"], [])
        d = "b4"
        D = s["bots"][d]
        D.update(task=None, hunger=5.0, energy=90.0, pack={"wood": 3})
        got = [i for i in ids(s, rules, d) if i.startswith(("move:", "build:house"))]
        self.assertEqual(got, [f"move:{hid}"])                                          # nobody builds while a house stands empty
        events = do(s, rules, d, f"move:{hid}")
        moved = kinds(events, "moved")[0]
        self.assertEqual((moved["bot"], H["owners"], D["home"]), (d, [d], hid))
        self.assertIn("moved into a house that stood empty", minds.lately(events, s, d))


class Wall(unittest.TestCase):
    def town(self, **more):
        s, rules = village(7, wood=80, stone=140, bricks=40)
        s["age"] = 2
        for i, at in enumerate([(-5, -5), (5, 5), (5, -4), (-4, 5)]):
            stands(s, "shelter", at, f"h9{i}")
        return s, rules

    def test_the_plan(self):
        s, rules = self.town()
        cx, cy = s["center"]
        plan = engine._plan_wall(s, rules)
        self.assertEqual(plan["box"], [cx - 7, cy - 7, cx + 7, cy + 7])                 # two tiles out from the outermost buildings
        tiles = [tuple(t) for q in plan["parts"] for t in q["tiles"]]
        self.assertEqual((len(tiles), len(set(tiles))), (4 * 14, 4 * 14))               # the whole ring, every tile once
        by = {}
        for q in plan["parts"]:
            by.setdefault(q["kind"], []).append(q)
        self.assertEqual(sorted(tuple(q["tiles"][0]) for q in by["tower"]), sorted([(cx - 7, cy - 7), (cx + 7, cy - 7), (cx + 7, cy + 7), (cx - 7, cy + 7)]))      # towers at the corners
        self.assertEqual(sorted(tuple(q["tiles"][0]) for q in by["gate"]), sorted([(cx, cy - 7), (cx + 7, cy), (cx, cy + 7), (cx - 7, cy)]))                      # a gate in the middle of every side
        self.assertTrue(all(1 <= len(q["tiles"]) <= rules["wall"]["stretch"] for q in by["wall"]))
        self.assertEqual(sum(len(q["tiles"]) for q in by["wall"]), 4 * 14 - 8)
        one = by["wall"][0]
        self.assertEqual((one["need"], one["work"]), ({"stone": 3 * len(one["tiles"])}, 300 * len(one["tiles"])))
        self.assertEqual(by["tower"][0]["need"], {"stone": 8, "bricks": 6})
        # a gate goes where the feet go
        s["trails"] = {f"{cx + 3},{cy - 7}": 60, f"{cx - 7},{cy + 4}": 20}
        s["paved"] = {f"{cx + 7},{cy - 2}": 1}
        gates = sorted(tuple(q["tiles"][0]) for q in engine._plan_wall(s, rules)["parts"] if q["kind"] == "gate")
        self.assertEqual(gates, sorted([(cx + 3, cy - 7), (cx + 7, cy - 2), (cx, cy + 7), (cx - 7, cy + 4)]))
        # what lies in water needs no wall; and no land is cut off from the town
        s["trails"], s["paved"] = {}, {}
        flat(s, rules, water=[(-40, 7, 40, 9)])                                          # the south side of the ring lies in a river
        plan = engine._plan_wall(s, rules)
        self.assertFalse([t for q in plan["parts"] for t in q["tiles"] if t[1] == cy + 7])
        self.assertEqual(len([q for q in plan["parts"] if q["kind"] == "tower"]), 2)
        flat(s, rules, water=[(8, -40, 9, -1), (8, 1, 9, 40)])                           # east of the wall a strip of land between wall and water, cut in two by the gate's own way out
        plan = engine._plan_wall(s, rules)
        w = s["size"][0]
        shut = {t[1] * w + t[0] for q in plan["parts"] if q["kind"] != "gate" for t in q["tiles"]}
        seen, stack = {cy * w + cx}, [cy * w + cx]
        while stack:
            i = stack.pop()
            for j in engine._sides(w, s["size"][1])[i]:
                if s["rows"][j // w][j % w] != "~" and j not in seen and j not in shut:
                    seen.add(j)
                    stack.append(j)
        land = {y * w + x for y in range(s["size"][1]) for x in range(w) if s["rows"][y][x] != "~"}
        self.assertEqual(land - seen - shut, set())                                     # every tile of land can still be walked to

    def islet(self):
        """The town with water to its north-east and an islet in it, three tiles by three, whose south shore lies where the ring runs."""
        s, rules = self.town()
        cx, cy = s["center"]
        flat(s, rules, water=[(2, -12, 9, -6)])
        rows = [list(r) for r in s["rows"]]
        for y in range(cy - 9, cy - 6):
            for x in range(cx + 4, cx + 7):
                rows[y][x] = "."
        s["rows"] = ["".join(r) for r in rows]
        engine._memo.clear()
        return s, rules

    def test_the_plan_leaves_a_gate_where_a_bridge_lands(self):
        s, rules = self.islet()
        cx, cy = s["center"]
        of = lambda plan, x, y: next((q for q in plan["parts"] if [x, y] in q["tiles"]), None)
        plan = engine._plan_wall(s, rules)
        self.assertEqual([of(plan, cx + x, cy - 7)["kind"] for x in (4, 5, 6)], ["wall"] * 3)       # nobody gets there: a wall like any other
        # a bridge along the ring's line, from the town's shore to the islet: it lands where a stretch of wall was to stand
        stands(s, "bridge", (1, -7), "h80", span=[[cx + 2, cy - 7], [cx + 3, cy - 7]], far=[cx + 4, cy - 7], to="island", saves=0, done=False, progress=0.0)
        plan = engine._plan_wall(s, rules)
        self.assertEqual([of(plan, cx + x, cy - 7)["kind"] for x in (4, 5, 6)], ["gate", "wall", "wall"])       # (begun is enough: what will lie beyond it stays within reach)
        self.assertIsNone(of(plan, cx + 1, cy - 7))                                     # and where the bridge begins nothing is built
        w = s["size"][0]
        shut = {t[1] * w + t[0] for q in plan["parts"] if q["kind"] != "gate" for t in q["tiles"]}
        self.assertEqual(engine._cut_off(s, engine._ground(s, rules), shut), set())

    def test_a_wall_planned_before_its_bridge_is_opened_where_the_bridge_lands(self):
        s, rules = self.islet()
        cx, cy = s["center"]
        w = s["size"][0]
        s["wall"] = dict(engine._plan_wall(s, rules), t=0, by="b1", closed=False)
        parts = s["wall"]["parts"]
        i = next(i for i, q in enumerate(parts) if [cx + 5, cy - 7] in q["tiles"])
        q = parts[i]
        self.assertEqual((q["kind"], q["tiles"], q["need"], q["work"]), ("wall", [[cx + 4, cy - 7], [cx + 5, cy - 7], [cx + 6, cy - 7]], {"stone": 9}, 900))
        q.update(begun=True, progress=300.0, need={"stone": 3})                         # begun: a third of the work done, six of nine stones brought
        A = s["bots"]["b1"]
        A["task"] = {"kind": "wall", "arg": str(i + 2), "path": [], "left": 5, "wait": 0}
        before, v = len(parts), s.get("ways_v", 0)
        for _ in range(20):
            engine.step(s, rules)
        self.assertEqual((len(parts), s["wall"]["bridges"]), (before, 0))               # nothing is cut off: nothing changes
        # a bridge from inside the town to the islet, one tile of water: it lands in the middle of that stretch
        stands(s, "bridge", (5, -5), "h80", span=[[cx + 5, cy - 6]], far=[cx + 5, cy - 7], to="island", saves=0)
        A["task"] = {"kind": "wall", "arg": str(i + 2), "path": [], "left": 5, "wait": 0}
        for _ in range(20):
            engine.step(s, rules)
        self.assertEqual([(p["kind"], p["tiles"], p["done"], p.get("begun"), p["progress"], p["need"], p["work"]) for p in parts[i:i + 3]],
                         [("wall", [[cx + 4, cy - 7]], False, True, 100.0, {"stone": 1}, 300),
                          ("gate", [[cx + 5, cy - 7]], False, None, 0.0, rules["wall"]["gate"]["cost"], rules["wall"]["gate"]["work"]),
                          ("wall", [[cx + 6, cy - 7]], False, True, 100.0, {"stone": 1}, 300)])
        self.assertEqual((len(parts), s["wall"]["bridges"], s["ways_v"] > v), (before + 2, 1, True))
        self.assertTrue(A["task"] is None or A["task"]["kind"] != "wall")               # the parts are numbered anew: it chooses again
        for p in parts:                                                                 # the whole wall is built
            p.update(done=True, progress=p["work"], need={r: 0 for r in p["need"]})
            p.pop("begun", None)
        engine._memo.clear()
        dist, _ = engine.reach(s, rules, s["center"], far=True)
        self.assertGreater(dist[(cy - 9) * w + cx + 5], 0)                              # and the far side of the islet is still a walk away
        self.assertEqual(engine._mend_wall(s, rules), [])

    def test_a_wall_that_has_cut_an_islet_off_is_opened(self):
        s, rules = self.islet()                                                         # as an earlier version left it: the stretch stands across the landing
        cx, cy = s["center"]
        w = s["size"][0]
        s["wall"] = dict(engine._plan_wall(s, rules), t=0, by="b1", closed=False)
        stands(s, "bridge", (1, -7), "h80", span=[[cx + 2, cy - 7], [cx + 3, cy - 7]], far=[cx + 4, cy - 7], to="island", saves=0)
        parts = s["wall"]["parts"]
        for p in parts:
            if p["tiles"][0][1] == cy - 7:
                p.update(done=True, progress=p["work"], need={r: 0 for r in p["need"]})
        B = s["bots"]["b2"]
        B.update(pos=[cx + 5, cy - 9], hunger=50.0, pack={}, task=None)                 # someone was at work beyond it
        engine._memo.clear()
        dist, _ = engine.reach(s, rules, B["pos"], far=True)
        self.assertEqual(dist[cy * w + cx], -1)                                         # walled out
        for _ in range(20):
            engine.step(s, rules)
        gates = sorted(tuple(p["tiles"][0]) for p in parts if p["kind"] == "gate" and p["done"] and p["tiles"][0][1] == cy - 7 and p["tiles"][0][0] > cx)
        self.assertEqual(gates, [(cx + 1, cy - 7), (cx + 4, cy - 7)])                   # the stretch stands as it stood, with a gate at either end of the bridge
        self.assertEqual([(p["kind"], p["done"]) for p in parts if [cx + 5, cy - 7] in p["tiles"]], [("wall", True)])
        dist, _ = engine.reach(s, rules, B["pos"], far=True)
        self.assertGreater(dist[cy * w + cx], 0)                                        # and there is a way home

    def test_whoever_finishes_a_part_with_wall_or_water_on_every_side_steps_down(self):
        s, rules = self.town()                                                          # (a corner tower on an islet shut in the two who built it)
        cx, cy = s["center"]
        w = s["size"][0]
        x, y = cx + 9, cy + 2
        water, meadow = rules["terrain"]["water"]["char"], rules["terrain"]["meadow"]["char"]
        for yy in range(y - 2, y + 3):                                                  # a corner of the land: water to the east and to the north of the tower's tile
            s["rows"][yy] = "".join(water if (xx > x or yy < y) and abs(xx - x) <= 2 else meadow if abs(xx - x) <= 2 else c for xx, c in enumerate(s["rows"][yy]))
        for key in [k for k in s["nodes"] if abs(int(k.split(",")[0]) - x) <= 2 and abs(int(k.split(",")[1]) - y) <= 2]:
            del s["nodes"][key]
        part = lambda kind, tiles, done: {"kind": kind, "tiles": tiles, "need": {}, "work": 10, "progress": 10 if done else 9, "done": done, "begun": not done}
        s["wall"] = {"box": [cx - 9, cy - 9, x, y], "t": 0, "by": "b1", "closed": False,
                     "parts": [part("wall", [[x - 1, y]], True), part("wall", [[x, y + 1]], True), part("tower", [[x, y]], False)]}
        engine._memo.clear()
        A, B = s["bots"]["b1"], s["bots"]["b2"]
        for b in (A, B):
            b.update(pos=[x, y], hunger=5.0, energy=90.0, task={"kind": "wall", "arg": "2", "path": [], "left": 1, "wait": 0})
        events = []
        for _ in range(40):
            events += engine.step(s, rules)
            if s["wall"]["parts"][2]["done"]:
                break
        self.assertTrue(s["wall"]["parts"][2]["done"])
        cost = engine._costs(s, rules)
        for b in (A, B):                                                                # both stand on open ground now, beside what they built, and can walk home
            self.assertNotEqual(b["pos"], [x, y])
            self.assertTrue(cost[b["pos"][1] * w + b["pos"][0]] and max(abs(b["pos"][0] - x), abs(b["pos"][1] - y)) <= 2, b["pos"])
            dist, _ = engine.reach(s, rules, b["pos"], far=True)
            self.assertGreater(dist[cy * w + cx], 0)
        C = s["bots"]["b3"]                                                             # (whoever has ground beside it stays where it is)
        C["pos"] = [x - 2, y + 1]
        self.assertFalse(engine._step_off(s, rules, C))
        D = s["bots"]["b4"]                                                             # and whoever is walled in in a world from before gets down when hunger drives it
        D.update(pos=[x, y], hunger=95.0, pack={}, task=None)
        stands(s, "store", (0, 2), "h95")["goods"] = {"food": 9}
        engine.step(s, rules)
        self.assertNotEqual(D["pos"], [x, y])
        self.assertEqual((D["task"]["kind"], D["task"].get("reflex")), ("take", True))

    def test_whoever_stands_on_a_part_still_to_be_built_is_not_shut_in_by_the_parts_beside_it(self):
        s, rules = self.town()                                                          # (one stood on the place for a corner tower while both stretches beside it were closed)
        cx, cy = s["center"]
        w = s["size"][0]
        x, y = cx + 9, cy + 2
        water, meadow = rules["terrain"]["water"]["char"], rules["terrain"]["meadow"]["char"]
        for yy in range(y - 2, y + 3):                                                  # a corner of the land: water to the east and to the north of the tower's tile
            s["rows"][yy] = "".join(water if (xx > x or yy < y) and abs(xx - x) <= 2 else meadow if abs(xx - x) <= 2 else c for xx, c in enumerate(s["rows"][yy]))
        for key in [k for k in s["nodes"] if abs(int(k.split(",")[0]) - x) <= 2 and abs(int(k.split(",")[1]) - y) <= 2]:
            del s["nodes"][key]
        part = lambda kind, tiles, done: {"kind": kind, "tiles": tiles, "need": {}, "work": 10, "progress": 10 if done else 9, "done": done, "begun": not done}
        s["wall"] = {"box": [cx - 9, cy - 9, x, y], "t": 0, "by": "b1", "closed": False,
                     "parts": [part("wall", [[x - 1, y]], True), part("wall", [[x, y + 1]], False), part("tower", [[x, y]], False)]}
        engine._memo.clear()
        A, B = s["bots"]["b1"], s["bots"]["b2"]
        A.update(pos=[x, y], hunger=5.0, energy=90.0, task={"kind": "idle", "arg": "", "path": [], "left": 300, "wait": 0})      # stands on the tower's place, which is not built yet
        B.update(pos=[x, y + 1], hunger=5.0, energy=90.0, task={"kind": "wall", "arg": "1", "path": [], "left": 1, "wait": 0})     # and closes the stretch beside it
        for _ in range(40):
            engine.step(s, rules)
            if s["wall"]["parts"][1]["done"]:
                break
        self.assertTrue(s["wall"]["parts"][1]["done"] and not s["wall"]["parts"][2]["done"])
        cost = engine._costs(s, rules)
        self.assertNotEqual(A["pos"], [x, y])                                           # it is not left on a tile with wall and water on every side
        self.assertTrue(cost[A["pos"][1] * w + A["pos"][0]], A["pos"])
        for b in (A, B):                                                                # and each of the two can walk home (the builder has ground beside the stretch it stands on)
            dist, _ = engine.reach(s, rules, b["pos"], far=True)
            self.assertGreater(dist[cy * w + cx], 0)
        # in a world where that has happened already, hunger gets them down: not onto the tile they stand on
        C = s["bots"]["b3"]
        C.update(pos=[x, y], hunger=95.0, pack={}, task=None)
        stands(s, "store", (0, 2), "h95")["goods"] = {"food": 9}
        engine.step(s, rules)
        self.assertNotEqual(C["pos"], [x, y])
        self.assertEqual((C["task"]["kind"], C["task"].get("reflex")), ("take", True))
        # a pocket of two tiles on the wall's line, both still to be built, wall and water round them: no way home from either
        s["wall"]["parts"][1].update(done=False, progress=1)
        s["wall"]["parts"].append(part("wall", [[x, y + 2]], True))
        engine._memo.clear()
        D = s["bots"]["b4"]
        D.update(pos=[x, y + 1], hunger=5.0, task=None)
        s["rows"][y + 1] = "".join(water if xx == x - 1 else c for xx, c in enumerate(s["rows"][y + 1]))      # (water where the way out of it was)
        engine._memo.clear()
        self.assertFalse(engine.reach(s, rules, D["pos"], far=True)[0][cy * w + cx] >= 0)
        self.assertTrue(engine._step_off(s, rules, D))
        self.assertGreater(engine.reach(s, rules, D["pos"], far=True)[0][cy * w + cx], 0)
        # whoever stands on the wall's line and can walk home stays where it is
        E = s["bots"]["b5"]
        gate = part("gate", [[cx - 9, cy]], False)
        s["wall"]["parts"].append(gate)
        E.update(pos=[cx - 9, cy], task=None)
        engine._memo.clear()
        self.assertFalse(engine._step_off(s, rules, E))

    def test_it_is_marked_out_by_a_town_and_built_part_by_part(self):
        s, rules = self.town()
        cx, cy = s["center"]
        w = s["size"][0]
        a, b = "b1", "b2"
        A, B = s["bots"][a], s["bots"][b]
        A.update(pos=[cx - 5, cy - 6], pack={"stone": 4})
        s["age"] = 1
        self.assertNotIn("build:wall", ids(s, rules, a))                                # a village has no use for a wall
        s["age"] = 2
        opt = next(o for o in engine.options(s, rules, a) if o["id"] == "build:wall")
        self.assertEqual(opt["group"], "build")
        self.assertTrue(opt["text"].startswith("mark out a wall round the town, with towers and gates (24 parts, built one after the other)"), opt["text"])
        self.assertIn("a wall round it, with gates and towers", minds.could_use(s, rules))
        self.assertEqual(engine._next_age(s, rules)["lacks"], ["smithy", "wall"])
        events = engine.command(s, rules, {"bot": a, "intent": "build:wall"})
        while not kinds(events, "wall"):
            events += engine.step(s, rules)
        planned = kinds(events, "wall")[0]
        self.assertEqual((planned["what"], planned["parts"], planned["gates"], planned["towers"], planned["box"]), ("planned", 24, 4, 4, [cx - 7, cy - 7, cx + 7, cy + 7]))
        wall = s["wall"]
        self.assertEqual((wall["by"], wall["closed"], len(wall["parts"])), (a, False, 24))
        self.assertNotIn("build:wall", ids(s, rules, b))                                # it is marked out once
        first = next(i for i, q in enumerate(wall["parts"]) if q.get("begun"))
        self.assertEqual((A["task"]["kind"], A["task"]["arg"]), ("wall", str(first)))   # and whoever marked it out begins with the part nearest
        for _ in range(120):
            events += engine.step(s, rules)
            if A["task"] is None:
                break
        part = wall["parts"][first]
        self.assertEqual((kinds(events, "brought")[-1]["kind"], [n for n in part["need"].values() if n > 0]), ("wall", []))       # stone from its arms and from the store
        B.update(pos=list(part["tiles"][0]), pack={})                                    # (of the parts that can be worked on, the nearest is offered)
        opt = next(o for o in engine.options(s, rules, b) if o["id"].startswith("wall:"))
        self.assertEqual((opt["id"], opt["group"]), (f"wall:{first}", "work"))
        self.assertTrue(opt["text"].startswith("work on the town wall: a tower, ") and opt["text"].endswith("(0 of its 24 parts stand)"), opt["text"])
        self.assertGreater(minds.weigh(s, rules, B, opt), 30)
        frame = server.frame(s, rules, nodes=True)
        self.assertEqual((frame["walling"][0][0], len(frame["wall"]["parts"]), frame["wall"]["closed"]), (first, 24, False))
        # a part that stands lets nobody through; a gate does
        part["progress"] = part["work"] - 5.0
        v = s.get("ways_v", 0)
        s["nodes"][f"{part['tiles'][0][0]},{part['tiles'][0][1]}"] = {"kind": "tree", "stock": 5, "back": 0}
        A["task"] = None
        events = do(s, rules, a, f"wall:{first}")
        done = kinds(events, "wall")[0]
        self.assertEqual((done["what"], done["kind"], done["done"], done["of"], part["done"]), ("part", "tower", 1, 24, True))
        self.assertGreater(s["ways_v"], v)
        x, y = part["tiles"][0]
        self.assertEqual(engine._costs(s, rules)[y * w + x], 0)
        self.assertNotIn(f"{x},{y}", s["nodes"])                                        # what stood in its line is gone
        self.assertIn("worked on the town wall", minds.lately(events, s, a))
        self.assertIn("a wall round it that is being built (1 of its 24 parts stand)", minds.town_facts(s, rules))
        self.assertEqual(sorted(i for i, q in engine._wall_open(s, rules)), sorted(i for i, q in enumerate(wall["parts"]) if not q["done"])[:1])      # then the next one along the ring
        # nothing is built on its line, nor right before a gate
        ring = {tuple(t) for q in wall["parts"] for t in q["tiles"]}
        gates = [tuple(q["tiles"][0]) for q in wall["parts"] if q["kind"] == "gate"]
        for i in range(60):
            spot = engine._site_for(s, rules, "shelter")
            self.assertNotIn(tuple(spot), ring)
            self.assertFalse([g for g in gates if abs(g[0] - spot[0]) + abs(g[1] - spot[1]) == 1])
            stands(s, "shelter", (spot[0] - cx, spot[1] - cy), f"h5{i:02d}")

    def test_closed_it_keeps_the_storm_out_and_makes_a_city(self):
        s, rules = self.town()
        rules = json.loads(json.dumps(host.RULES))                                       # with weather
        rules["weather"] = dict(rules["weather"], kind="usual")
        cx, cy = s["center"]
        w = s["size"][0]
        a = "b1"
        A = s["bots"][a]
        plan = engine._plan_wall(s, rules)
        s["wall"] = dict(plan, t=s["tick"], by=a, closed=False)
        for q in plan["parts"][:-1]:
            q.update(done=True, progress=q["work"], need={r: 0 for r in q["need"]})
        last = plan["parts"][-1]
        last.update(need={r: 0 for r in last["need"]}, progress=last["work"] - 5.0, begun=True)
        s["ways_v"] = s.get("ways_v", 0) + 1
        engine._memo.clear()
        self.assertFalse(engine.walled(s, [cx, cy]))
        A.update(pos=list(last["tiles"][0]), task=None, pack={})
        events = do(s, rules, a, f"wall:{len(plan['parts']) - 1}")
        closed = kinds(events, "wall")[0]
        self.assertEqual((closed["closed"], closed["done"], closed["of"], s["wall"]["closed"]), (True, 24, 24, True))
        self.assertTrue(engine.walled(s, [cx, cy]) and not engine.walled(s, [cx + 9, cy]) and not engine.walled(s, [cx + 7, cy]))
        self.assertIn("a closed wall round it, with gates and towers", minds.town_facts(s, rules))
        self.assertEqual(engine._wall_open(s, rules), [])
        # out and in only through the gates
        dist, prev = engine.reach(s, rules, [cx, cy])
        gates = [q["tiles"][0] for q in plan["parts"] if q["kind"] == "gate"]
        out = [cx + 9, cy + 3]
        self.assertGreater(dist[out[1] * w + out[0]], 0)
        way = engine._way(s, prev, out)
        self.assertTrue([g for g in gates if g in way], way)
        self.assertFalse([t for q in plan["parts"] if q["kind"] != "gate" for t in q["tiles"] if t in way])
        # the storm: what is unfinished inside loses nothing, what stands outside does
        inside = stands(s, "shelter", (2, 5), "h60", done=False, progress=400.0, need={"wood": 0})
        outside = stands(s, "shelter", (11, 0), "h61", done=False, progress=400.0, need={"wood": 0})
        for b in s["bots"].values():
            b.update(hunger=0.0, task={"kind": "rest", "arg": "", "path": [], "left": 10 ** 7, "wait": 0})
        t = s["tick"] - s["tick"] % engine.BLOCK
        while engine.weather(dict(s, tick=t), rules)["sky"] != "storm":
            t += engine.BLOCK
        s["tick"] = t - 1
        events = engine.step(s, rules)
        self.assertEqual([e["building"] for e in kinds(events, "storm")], ["h61"])
        self.assertEqual((inside["progress"], outside["progress"] < 400.0), (400.0, True))
        # a town with a closed wall, a smithy, enough built and enough people is a city
        stands(s, "smithy", (-2, 5), "h62")
        for i in range(14):
            stands(s, "house", (10 + i, 12), f"h4{i:02d}", owners=[], level=1)
        for i in range(8):
            s["bots"][f"b{30 + i}"] = dict(json.loads(json.dumps(s["bots"]["b2"])), id=f"b{30 + i}", name=f"New{i}")
        self.assertEqual(engine._next_age(s, rules)["lacks"], [])
        s["tick"] += 59 - s["tick"] % 60
        self.assertEqual([e["name"] for e in engine.step(s, rules) if e["k"] == "age"], ["city"])


class Before(unittest.TestCase):
    def test_a_world_from_before_gets_all_of_it_from_now_on(self):
        with tempfile.TemporaryDirectory() as d:
            old = still()
            for k in ("ages", "trails", "bridges", "houses", "wall", "stores", "islet"):
                del old[k]
            del old["buildings"]["house"]
            old["buildings"]["bridge"] = {"cost": {"wood": 6}, "work": 200, "on": "water", "text": "a bridge across the water"}
            rec, state = record.Record.create(os.path.join(d, "old.db"), 7, old)
            try:
                for b in state["bots"].values():
                    b["pack"] = {"food": 3}
                rec._snapshot(state)
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '12')")
                self.assertIn("store", [o["id"] for o in engine.options(dict(state, buildings=dict(stands(state, "store", (2, 2), "h80") and state["buildings"])), old, "b1")])
                self.assertTrue(rec.engine_changed(host.RULES))
                rules = rec.rules()
                now = rec.last_tick()
                self.assertEqual({k: rules["since"][k] for k in ("ages", "trails", "bridges", "houses", "wall", "stores")}, {k: now for k in ("ages", "trails", "bridges", "houses", "wall", "stores")})
                self.assertTrue("house" in rules["buildings"] and "islet" not in rules)                 # (its land stays as it is)
                self.assertEqual(rules["buildings"]["bridge"]["work"], 200)                             # what it had is not changed
                town = runner.Town(rec, state, minds.Scripted(5))
                for _ in range(1500):
                    town.turn()
                self.assertEqual(engine.digest(rec.latest()), engine.digest(state))
                self.assertEqual(engine.digest(rec.state_at(now + 700)), engine.digest(rec.state_at(now + 700)))
                self.assertGreater(len(state.get("trails", {})), 20)                                     # they wear trails into it from the first day
            finally:
                rec.close()


if __name__ == "__main__":
    unittest.main()


class WaysAndFields(unittest.TestCase):
    """No path through a field: nothing is laid out on a paved stretch, a field not on a trail while other soil lies
    close; where something is founded the trail under it is gone; nobody paves where something stands; a field is
    walked round; and a world that has stones under a field is put right once."""

    def village(self):
        s, rules = world()
        s["age"] = 1
        a = sorted(s["bots"])[0]
        return s, rules, a, s["bots"][a]

    def test_a_field_is_not_laid_out_on_a_trail_nor_anything_on_a_paved_path(self):
        s, rules, a, A = self.village()
        first = engine._site_for(s, rules, "field")
        s["trails"] = {f"{first[0]},{first[1]}": rules["trails"]["trail"]}                     # a trail has worn in exactly there
        engine._memo.clear()
        beside = engine._site_for(s, rules, "field")
        self.assertNotEqual(beside, first)
        cx, cy = s["center"]
        near = lambda p: abs(p[0] - cx) + abs(p[1] - cy)
        self.assertLessEqual(near(beside), near(first) + rules["crops"]["aside"])              # other soil close by: the field goes there
        s["trails"][f"{first[0]},{first[1]}"] = rules["trails"]["trail"] - 1                   # (a few steps are no trail yet)
        self.assertEqual(engine._site_for(s, rules, "field"), first)
        # where every piece of soil close by has a trail, the nearest is taken after all (a town needs its fields)
        soil = rules["terrain"]["soil"]["char"]
        s["trails"] = {f"{x},{y}": 99 for y, row in enumerate(s["rows"]) for x, ch in enumerate(row) if ch == soil}
        self.assertEqual(engine._site_for(s, rules, "field"), first)
        # a paved stretch is nobody's building ground, whatever is to stand there
        s["trails"] = {}
        s["paved"] = {f"{first[0]},{first[1]}": 1}
        self.assertNotEqual(engine._site_for(s, rules, "field"), first)
        shelter = engine._site_for(s, rules, "shelter")
        s["paved"] = {f"{shelter[0]},{shelter[1]}": 1}
        self.assertNotEqual(engine._site_for(s, rules, "shelter"), shelter)
        # a world from before this was so keeps choosing as it did
        old = json.loads(json.dumps(rules)); old["since"] = {"crops": s["tick"] + 1}
        s["paved"] = {f"{first[0]},{first[1]}": 1}
        self.assertEqual(engine._site_for(s, old, "field"), first)

    def test_where_something_is_founded_the_trail_under_it_is_gone(self):
        s, rules, a, A = self.village()
        site = engine._site_for(s, rules, "shelter")
        key = f"{site[0]},{site[1]}"
        s["trails"] = {key: 60}
        A["pos"] = [site[0] + 1, site[1]]; A["pack"] = {"wood": 12}
        v = s.get("ways_v", 0)
        self.assertEqual(engine.command(s, rules, {"bot": a, "intent": "build:shelter"})[0]["k"], "choose")
        for _ in range(300):
            engine.step(s, rules)
            if any(b["kind"] == "shelter" for b in s["buildings"].values()):
                break
        self.assertTrue(any(b["kind"] == "shelter" and b["pos"] == site for b in s["buildings"].values()))
        self.assertNotIn(key, s["trails"])
        self.assertGreater(s.get("ways_v", 0), v)                                              # (the page draws the land anew)
        self.assertEqual([w for w in engine.worn(s, rules) if w[:2] == site], [])

    def test_nobody_paves_where_something_stands(self):
        s, rules, a, A = self.village()
        cx, cy = s["center"]
        field = stands(s, "field", (2, 0), planted=0, grown=0)
        s["trails"] = {f"{cx + 2},{cy}": 120, f"{cx + 3},{cy}": 60}                           # trodden deep under the field (from before it was laid out), and beside it
        A["pos"] = [cx + 1, cy]; A["pack"]["stone"] = 8
        opt = next(o for o in engine.options(s, rules, a) if o["id"] == "pave")
        self.assertEqual(opt["spot"], [cx + 3, cy])                                            # the stretch beside it, never the field's own tile
        engine.command(s, rules, {"bot": a, "intent": "pave"})
        for _ in range(120):
            engine.step(s, rules)
            if not A["task"]:
                break
        self.assertIn(f"{cx + 3},{cy}", s["paved"])
        self.assertNotIn(f"{cx + 2},{cy}", s["paved"])
        # and with nothing else to pave, paving is not offered at all
        s["trails"] = {f"{cx + 2},{cy}": 120}
        A["task"] = None
        engine._memo.clear()
        self.assertNotIn("pave", ids(s, rules, a))
        # (a world from before this was so: as it was)
        old = json.loads(json.dumps(rules)); old["since"] = {"crops": s["tick"] + 1}
        engine._memo.clear()
        self.assertIn("pave", ids(s, old, a))

    def test_a_field_is_walked_round(self):
        s, rules, a, A = self.village()
        cx, cy = s["center"]
        w = s["size"][0]
        soil, meadow = rules["terrain"]["soil"]["char"], rules["terrain"]["meadow"]["char"]
        for y in range(cy - 3, cy + 4):                                                       # open ground round the middle, so that only the field matters
            s["rows"][y] = s["rows"][y][:cx - 2] + meadow * 12 + s["rows"][y][cx + 10:]
        for k in [k for k in s["nodes"] if cx - 2 <= int(k.split(",")[0]) < cx + 10 and cy - 3 <= int(k.split(",")[1]) <= cy + 3]:
            del s["nodes"][k]
        stands(s, "field", (3, 0), planted=0, grown=0)
        self.assertEqual(engine._costs(s, rules)[cy * w + cx + 3], rules["crops"]["step"])     # stepping onto it takes as long as onto rock
        A["pos"] = [cx, cy]
        dist, prev = engine.reach(s, rules, A["pos"])
        way = engine._way(s, prev, [cx + 6, cy])
        self.assertNotIn([cx + 3, cy], way)                                                    # straight across would be six steps; round it is as many, and no crop is trodden
        self.assertEqual(len(way), 6 + 2)
        # whoever works the field still steps onto it
        self.assertGreaterEqual(dist[cy * w + cx + 3], 0)
        # a world from before this was so: across, as ever
        old = json.loads(json.dumps(rules)); old["since"] = {"crops": s["tick"] + 1}
        engine._memo.clear()
        self.assertEqual(engine._costs(s, old)[cy * w + cx + 3], 1)

    def test_a_world_with_stones_under_a_field_is_put_right_once(self):
        with folder(self) as tmp:
            rules = still()
            del rules["crops"]                                                                  # as the rules were before
            engine._memo.clear()
            rec, s = record.Record.create(os.path.join(tmp, "before.db"), 7, rules, "Before")
            self.addCleanup(rec.close)
            cx, cy = s["center"]
            field = stands(s, "field", (2, 0), planted=0, grown=0)
            house = stands(s, "shelter", (0, 3))
            bridge = stands(s, "bridge", (5, 5), span=[[cx + 5, cy + 6]], far=[cx + 5, cy + 7])
            s["paved"] = {f"{cx + 2},{cy}": 1, f"{cx + 3},{cy}": 1, f"{cx + 5},{cy + 5}": 1}
            s["trails"] = {f"{cx},{cy + 3}": 80, f"{cx + 1},{cy + 3}": 80}
            s["seeded"] = [k for k in s.get("seeded", []) if k != "ways"]
            rec._snapshot(s)
            with rec.lock:
                rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '19')")
            self.assertTrue(rec.engine_changed(host.RULES))                                     # made by the version before: it gets the new part of the rules, from now on
            now = rec.rules()
            self.assertEqual((now["crops"]["step"], now["since"]["crops"]), (3, s["tick"]))
            state = rec.latest()
            self.assertIn("ways", host.new_land(rec, state))
            self.assertEqual(sorted(state["paved"]), sorted([f"{cx + 3},{cy}", f"{cx + 5},{cy + 5}"]))      # the stones under the field are gone; those beside it and at the bridge's foot lie on
            self.assertEqual(state["trails"], {f"{cx + 1},{cy + 3}": 80})                        # and the trail under the shelter
            self.assertIn("ways", state["seeded"])
            self.assertEqual(host.new_land(rec, state), [])                                     # once
            town = runner.Town(rec, state, minds.Scripted(5))
            for _ in range(90):
                town.turn()
            self.assertEqual(engine.digest(rec.latest()), engine.digest(state))                  # and its past plays as it was, the repair with it
