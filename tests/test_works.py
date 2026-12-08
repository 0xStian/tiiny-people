"""After the city (engine 26): a great work that a city decides on at its assembly and everyone builds in three
stages, and what each changes once it stands; the offices a town fills for a season from two the world names; a fifth
stage, the great city; and a town from before that is given all this when it is opened."""
import json, os, tempfile, unittest
from town import engine, host, minds, record, runner
from tests.test_growth import still, world, stands, flat, village, do, kinds, hours, RULES
from tests.test_life import sleep, to
from tests.test_wild import steps, assembled, trading
from tests.test_laws import keep, town
from tests.test_thoughts import WithThoughts
from town import bots as botlib, society, story

DAY = RULES["day"]
CAT, WORKS, OFFICES = RULES["laws"]["kinds"], RULES["works"], RULES["offices"]
GREAT = [k for k, b in RULES["buildings"].items() if b.get("great")]


def city(seed=7, water=((6, -12, 12, 12),)):
    """A city on plain land with water to the east: a store full of everything, three shelters, a meeting place."""
    s, rules = town(seed)
    flat(s, rules, water=water)
    s["age"] = 3
    s["buildings"]["h71"]["goods"].update(food=200, wood=120, stone=120, bricks=60, iron=20, cloth=20)
    engine._memo.clear()
    return s, rules


def decided(s, rules, kind="mill", by="b1"):
    """The town has voted for this great work."""
    ev = engine.command(s, rules, {"bot": by, "custom": "", "law": kind, "yes": ["b1", "b2", "b3"], "no": ["b4"]})
    engine._memo.clear()
    return ev[0]


def raised(s, rules, kind="mill", level=3):
    """This great work stands, in so many of its stages."""
    b = stands(s, kind, (-2, 6), "h80", level=level)
    s["works"] = {"wanted": "", "done": {kind: s["tick"]} if level >= len(WORKS["stages"]) else {}}
    engine._memo.clear()
    return b


class Rules(unittest.TestCase):
    def test_every_great_work_is_a_building_and_a_matter_for_the_assembly(self):
        self.assertEqual(GREAT, ["lighthouse", "mill", "school", "bathhouse"])
        for k in GREAT:
            self.assertIn(k, engine.BUILDABLE)
            kind = CAT[k]
            self.assertEqual((kind["work"], kind["free"], kind["first"], kind["needs"]["great"], kind["needs"]["age"]), (True, True, 2, True, 3), k)
            self.assertTrue(kind["text"].startswith("We build ") and kind["does"].startswith("Once it stands, ") and kind["a"].startswith("a "), k)
        self.assertEqual(CAT["calls"]["first"], 1)                                          # a great work comes before a name
        self.assertEqual(len(WORKS["stages"]), 3)
        self.assertTrue(all(st.get("cost") and st.get("work") for st in WORKS["stages"][1:]))
        self.assertEqual(list(OFFICES["kinds"]), ["speaker", "keeper", "captain"])
        self.assertEqual(RULES["greater"]["has"], ["great_work", "speaker"])


class Deciding(unittest.TestCase):
    def test_a_city_is_offered_the_great_works_and_a_town_is_not(self):
        s, rules = city()
        s["tick"] = DAY * 4 + 1040; engine._memo.clear()
        on = engine.offers(s, rules, "b1")
        self.assertEqual(sorted(o["id"] for o in on), ["lighthouse", "mill", "school"])     # (no bathhouse: nobody has found a hot spring)
        self.assertTrue(all(o["first"] and o["work"] for o in on))
        s["age"] = 2; engine._memo.clear()
        self.assertFalse([o for o in engine.offers(s, rules, "b1") if o.get("work")])

    def test_voted_for_it_is_decided_on_and_voted_down_it_rests(self):
        s, rules = city()
        s["tick"] = DAY * 4 + 1040; engine._memo.clear()
        no = engine.command(s, rules, {"bot": "b1", "custom": "", "law": "school", "yes": ["b1"], "no": ["b2", "b3"]})[0]
        self.assertEqual((no["kept"], no["work"], s.get("works"), s["tried"]), (False, "school", None, {"school": s["tick"]}))
        self.assertNotIn("school", [o["id"] for o in engine.offers(s, rules, "b1")])
        ev = decided(s, rules, "mill")
        self.assertEqual((ev["kept"], ev["work"], ev["text"], ev["does"]), (True, "mill", CAT["mill"]["text"], CAT["mill"]["does"]))
        self.assertEqual((s["works"]["wanted"], engine.wanted_work(s, rules), engine.work_under_way(s, rules), "mill" in s.get("laws", {})), ("mill", "mill", "mill", False))
        self.assertEqual([o["id"] for o in engine.offers(s, rules, "b1") if o.get("work")], [])   # one at a time
        self.assertEqual(engine.command(s, rules, {"bot": "b2", "custom": "", "law": "lighthouse", "yes": ["b1", "b2"], "no": []}), [])
        self.assertIn("mill", engine._lacks(s, rules))
        self.assertNotIn("lighthouse", engine._lacks(s, rules))

    def test_a_great_work_comes_before_a_name_and_the_proposer_chooses_which(self):
        from tests.test_watcher import believing
        s, rules = city()
        believing(s)
        s["tick"] = DAY * 4 + 1040; engine._memo.clear()
        self.assertTrue(engine.fits(s, rules, "calls"))
        self.assertEqual(sorted(o["id"] for o in engine.offers(s, rules, "b1")), ["lighthouse", "mill", "school"])
        assembled(s, rules)
        cmd = engine.propose(s, rules)
        self.assertIn(cmd["law"], ("lighthouse", "mill", "school"))
        like = lambda b, k: engine.leaning(s, rules, s["bots"][b], k)
        self.assertGreaterEqual(max(like(cmd["bot"], k) for k in ("lighthouse", "mill", "school")), 0.5)      # put forward by one who is for it
        decided(s, rules, cmd["law"])
        self.assertEqual([o["id"] for o in engine.offers(s, rules, "b1")], ["calls"])        # and with a work under way, the name has its evening

    def test_the_bathhouse_needs_the_hot_spring_found(self):
        s, rules = city()
        rules["marks"] = json.loads(json.dumps(RULES["marks"]))
        cx, cy = s["center"]
        s["marks"] = {"m1": {"id": "m1", "kind": "spring", "pos": [cx - 14, cy + 3]}}
        engine._memo.clear()
        self.assertFalse(engine.fits(s, rules, "bathhouse"))
        s["marks"]["m1"]["found"] = {"by": "b1", "t": 5}
        engine._memo.clear()
        self.assertTrue(engine.fits(s, rules, "bathhouse"))
        decided(s, rules, "bathhouse")
        site = engine._site_for(s, rules, "bathhouse")
        self.assertEqual(max(abs(site[0] - (cx - 14)), abs(site[1] - (cy + 3))), 2)          # two steps from the spring, on the side of the town
        self.assertEqual(site[0], cx - 12)


class Building(unittest.TestCase):
    def test_a_lighthouse_stands_at_the_water_s_edge(self):
        s, rules = city()
        decided(s, rules, "lighthouse")
        x, y = engine._site_for(s, rules, "lighthouse")
        cx, cy = s["center"]
        self.assertEqual((x, s["rows"][y][x], s["rows"][y][x + 1]), (cx + 5, ".", "~"))
        self.assertIsNone(engine._site_for(s, rules, "lighthouse", at=[cx - 4, cy + 4]))     # (it has a place of its own: it can't be pointed elsewhere)
        dry, drules = city(water=())
        decided(dry, drules, "lighthouse")
        self.assertIsNone(engine._site_for(dry, drules, "lighthouse"))                       # no water, no lighthouse

    def test_it_is_built_in_three_stages_by_everyone(self):
        s, rules = city()
        decided(s, rules, "mill")
        for b in s["bots"].values():
            b["pack"] = {"wood": 8, "stone": 4}
        self.assertIn("build:mill", [o["id"] for o in engine.options(s, rules, "b1")])
        got = do(s, rules, "b1", "build:mill", most=200)
        site = kinds(got, "site")[0]
        hid = site["building"]
        b = s["buildings"][hid]
        self.assertEqual((site["kind"], b["done"], s["works"]["wanted"]), ("mill", False, "mill"))
        self.assertEqual([o["id"] for o in engine.offers(dict(s, tick=DAY * 4 + 1040), rules, "b2") if o.get("work")], [])
        b["need"], b["progress"] = {}, engine.work_of(rules, b) - 1                          # (everything brought, the last stroke to do)
        s["bots"]["b2"].update(pos=list(b["pos"]), task={"kind": "help", "arg": hid, "path": [], "left": 5, "wait": 0})
        events = steps(s, rules, 8)
        self.assertEqual([(e["kind"], e["bot"]) for e in kinds(events, "built")], [("mill", "b2")])
        self.assertEqual((b["done"], b["level"], b["up"]["level"], b["up"]["need"], b["up"]["work"], s["works"]["wanted"]), (True, 1, 2, WORKS["stages"][1]["cost"], WORKS["stages"][1]["work"], ""))
        self.assertIsNone(engine.work_done(s, rules, "mill"))                                # its first storey changes nothing yet
        self.assertEqual(engine.work_under_way(s, rules), "mill")
        opts = [o for o in engine.options(s, rules, "b3") if o["id"] == f"help:{hid}"]
        self.assertTrue(opts and opts[0]["group"] == "work", opts)                           # everyone is offered to bring what the next stage takes
        for level in (2, 3):
            b["up"]["need"], b["up"]["progress"] = {}, b["up"]["work"] - 1
            s["bots"]["b3"].update(pos=list(b["pos"]), task={"kind": "help", "arg": hid, "path": [], "left": 5, "wait": 0})
            events = steps(s, rules, 8)
            ev = kinds(events, "work")
            self.assertEqual([(e["kind"], e["level"], e["of"], e["done"], e["bot"]) for e in ev], [("mill", level, 3, level == 3, "b3")])
        self.assertEqual((b["level"], "up" in b, s["works"]["done"]["mill"] > 0, engine.work_under_way(s, rules), engine.works_done(s, rules)), (3, False, True, "", ["mill"]))
        self.assertEqual(engine.work_done(s, rules, "mill")["yield"], 1.5)
        self.assertEqual(s["feast_due"], "the feast for the mill and bakery")
        s["tick"] = DAY * 5 + 1040; engine._memo.clear()
        self.assertEqual(sorted(o["id"] for o in engine.offers(s, rules, "b1")), ["lighthouse", "school"])      # the next one can be decided on: each of them once

    def test_a_stage_waits_for_as_long_as_it_takes(self):
        s, rules = city()
        b = raised(s, rules, "school", level=1)
        engine._stage(s, rules, b, "b1", s["tick"])
        sleep(s)
        s["tick"] = 9 * DAY - 2; engine._memo.clear()
        steps(s, rules, 4)
        self.assertEqual(b["up"]["level"], 2)                                                # (a house's raising would have been given up after five days)


class WhatItChanges(unittest.TestCase):
    def test_a_lighthouse_brings_the_trader_and_strangers_more_often(self):
        def came(with_light):
            s, rules = trading(7, wood=60)
            s["age"] = 3
            if with_light:
                raised(s, rules, "lighthouse")
            out = []
            for day in range(1, 13):
                to(s, rules, rules["trader"]["at"], day=day)
                s["guests"], s["came"] = {}, {}
                out += [(day, e["kind"]) for e in kinds(steps(s, rules, 3), "guest") if e["what"] == "came"]
            return out
        usual, lit = came(False), came(True)
        self.assertEqual([d for d, k in usual if k == "trader"], [4, 9])
        self.assertEqual([d for d, k in lit if k == "trader"], [2, 5, 8, 11])

    def test_a_mill_makes_a_harvest_go_further_and_food_keep(self):
        s, rules = city()
        field = stands(s, "field", (4, 4), planted=0, grown=10 ** 6, ready=True)
        bot = s["bots"]["b1"]
        def harvest():
            field.update(ready=True); field.pop("crop", None)
            bot.update(pos=list(field["pos"]), pack={}, task={"kind": "farm", "arg": field["id"], "path": [], "left": 1, "wait": 0})
            got = next(e for e in steps(s, rules, 3) if e["k"] == "done" and e["bot"] == "b1")["got"]
            return got + field.get("crop", 0)
        self.assertEqual(harvest(), rules["buildings"]["field"]["yield"])
        self.assertEqual(engine.town_most(s, rules), 30)
        raised(s, rules, "mill")
        self.assertEqual(harvest(), 15)
        self.assertEqual(engine.town_most(s, rules), 40)
        raised(s, rules, "mill", level=2)
        self.assertEqual((harvest(), engine.town_most(s, rules)), (rules["buildings"]["field"]["yield"], 30))      # (not before it stands in all its stages)

    def test_with_a_mill_and_with_a_keeper_food_in_the_store_keeps(self):
        def spoiled(mill=False, keeper=False):
            s, rules = city()
            s["buildings"]["h71"]["goods"]["food"] = 1000
            if mill:
                raised(s, rules, "mill")
            if keeper:
                s["offices"] = {"keeper": {"bot": "b2", "t": 0, "until": 10 ** 9}}
            sleep(s)
            to(s, rules, 0, day=3); steps(s, rules, 1)
            return 1000 - s["buildings"]["h71"]["goods"]["food"]
        plain, milled, kept, both = spoiled(), spoiled(mill=True), spoiled(keeper=True), spoiled(True, True)
        self.assertTrue(48 <= plain <= 52 and 23 <= milled <= 27 and 31 <= kept <= 36 and 15 <= both <= 19, (plain, milled, kept, both))

    def test_a_school_teaches_every_child_a_trade_and_everyone_learns_faster(self):
        s, rules = city()
        bot = s["bots"]["b1"]
        bot["skill"] = {}
        for _ in range(10):
            engine._used(s, rules, bot, "wood", [])
        self.assertEqual(bot["skill"]["wood"], 10)
        raised(s, rules, "school")
        for _ in range(10):
            engine._used(s, rules, bot, "wood", [])
        self.assertEqual(bot["skill"]["wood"], 25)                                           # ten pieces of work count as fifteen

    def test_a_bathhouse_makes_a_bath_rest_more_and_heal(self):
        s, rules = city()
        rules["marks"] = json.loads(json.dumps(RULES["marks"]))
        cx, cy = s["center"]
        s["marks"] = {"m1": {"id": "m1", "kind": "spring", "pos": [cx - 6, cy + 3], "found": {"by": "b1", "t": 5}}}
        def bathe():
            bot = s["bots"]["b1"]
            bot.update(pos=[cx - 6, cy + 3], energy=20.0, health=50.0, task={"kind": "outing", "arg": "m1", "path": [], "left": 1, "wait": 0})
            steps(s, rules, 2)
            return round(bot["energy"]), round(bot["health"])
        plain = bathe()
        raised(s, rules, "bathhouse")
        bath = bathe()
        rest = rules["marks"]["kinds"]["spring"]["rest"]
        self.assertEqual((plain[0], bath[0]), (20 + rest, 20 + 2 * rest))
        self.assertGreaterEqual(bath[1] - plain[1], 24)


class GreatCity(unittest.TestCase):
    def test_a_city_with_a_great_work_and_a_speaker_becomes_a_great_city(self):
        s, rules = city()
        for i in range(30):
            stands(s, "shelter", (2 * (i % 10) - 16, 8 + 2 * (i // 10)), f"h9{i:02d}")
        for i in range(14):
            s["bots"][f"b{40 + i}"] = dict(json.loads(json.dumps(s["bots"]["b1"])), id=f"b{40 + i}", name=f"New{i}")
        sleep(s)
        nxt = engine._next_age(s, rules)
        self.assertEqual((nxt["name"], nxt["a"], nxt["people"], nxt["lacks"]), ("great city", "a great city", [24, 24], ["great_work", "speaker"]))
        self.assertIn("To be a great city it still needs a great work and a speaker.", minds.could_use(s, rules))
        self.assertEqual(kinds(hours(s, rules), "age"), [])
        raised(s, rules, "school")
        self.assertEqual(engine._next_age(s, rules)["lacks"], ["speaker"])
        s["offices"] = {"speaker": {"bot": "b2", "t": 0, "until": 10 ** 9}}
        grew = kinds(hours(s, rules), "age")
        self.assertEqual([(e["age"], e["name"]) for e in grew], [(4, "great city")])
        self.assertEqual((engine.age_name(s, rules), engine.age_name(s, rules, True), engine._next_age(s, rules)), ("great city", "a great city", None))
        self.assertIn("The great city of 24 has", minds.town_facts(s, rules))

    def test_a_world_that_knows_no_stage_after_the_city_ends_there(self):
        s, rules = city()
        del rules["greater"]
        engine._memo.clear()
        self.assertIsNone(engine._next_age(s, rules))
        self.assertEqual(engine.age_name(s, rules), "city")


class Offices(unittest.TestCase):
    def setUp(self):
        self.s, self.rules = town()
        self.s["age"] = 2
        for i, b in enumerate(sorted(self.s["bots"].values(), key=lambda b: int(b["id"][1:]))):
            b["traits"].update(sociable=0.5, careful=0.5)
            b["tally"] = {}

    def test_the_two_who_have_done_most_stand_for_it(self):
        s, rules = self.s, self.rules
        s["bots"]["b4"]["tally"] = {"kept": 2}
        s["bots"]["b7"]["tally"] = {"made_up": 2, "kept": 1}
        self.assertEqual(engine.candidates(s, rules, "speaker"), ["b7", "b4"])
        s["bots"]["b9"]["traits"]["sociable"] = 1.0
        s["bots"]["b9"]["tally"] = {"kept": 4}
        self.assertEqual(engine.candidates(s, rules, "speaker"), ["b9", "b7"])
        s["offices"] = {"keeper": {"bot": "b9", "t": 0, "until": 10 ** 9}}
        self.assertEqual(engine.candidates(s, rules, "speaker"), ["b7", "b4"])               # one office each

    def test_an_office_is_filled_at_the_assembly_for_a_season(self):
        s, rules = self.s, self.rules
        s["bots"]["b4"]["tally"], s["bots"]["b7"]["tally"] = {"kept": 2}, {"kept": 3}
        self.assertEqual(engine.election_due(s, rules), "")                                  # not without an assembly
        assembled(s, rules)
        self.assertEqual(engine.election_due(s, rules), "speaker")
        cmd = engine.elect(s, rules)
        self.assertEqual((cmd["elect"], cmd["a"], cmd["b"], sorted(cmd["for"] + cmd["against"])), ("speaker", "b7", "b4", sorted(s["bots"])))
        self.assertIn("b7", cmd["for"]); self.assertIn("b4", cmd["against"])                 # each is for itself
        t = s["tick"]
        ev = engine.command(s, rules, {"elect": "speaker", "a": "b7", "b": "b4", "for": ["b7", "b1", "b2"], "against": ["b4", "b3", "b5", "b6"]})[0]
        self.assertEqual((ev["k"], ev["office"], ev["bot"], ev["other"], ev["yes"], ev["no"], ev["name"]), ("elected", "speaker", "b4", "b7", 4, 3, "speaker"))
        self.assertEqual(s["offices"]["speaker"], {"bot": "b4", "t": t, "until": t + rules["season_days"] * DAY})
        self.assertEqual((engine.holder(s, rules, "speaker")["id"], engine.office_of(s, rules, "b4"), engine.office_of(s, rules, "b7")), ("b4", "speaker", ""))
        self.assertEqual((s["bots"]["b4"]["feel"][0], s["assembly"]["custom"]["office"], s["assembly"]["votes"]["b7"], s["assembly"]["votes"]["b3"]), ("proud", "speaker", 0, 1))
        self.assertEqual(engine.election_due(s, rules), "")                                  # one matter an evening
        self.assertIsNone(engine.propose(s, rules))
        def evening(later):
            """The next plain assembly from so many days on (an evening with a feast, or with a stranger who asks to stay,
            is passed over: those come first): what is due at it."""
            day = s["tick"] // DAY + later
            while True:
                s["assembly"] = None
                to(s, rules, 1, day=day); assembled(s, rules)
                meet = s["assembly"]
                if not (meet.get("kind") or meet.get("stranger") or meet.get("dispute")):
                    return engine.election_due(s, rules)
                self.assertEqual(engine.election_due(s, rules), "")
                day += 1
        # the next evening: the keeper of the store; no captain without a tower
        self.assertEqual(evening(1), "keeper")
        engine.command(s, rules, engine.elect(s, rules))
        self.assertEqual(evening(1), "")
        # a season on, the speaker's office is open again; and at once when whoever holds an office has died
        del s["bots"][s["offices"]["keeper"]["bot"]]
        self.assertEqual(evening(1), "keeper")
        engine.command(s, rules, engine.elect(s, rules))
        self.assertEqual(evening(rules["season_days"]), "speaker")

    def test_a_tie_goes_to_whoever_has_done_more_and_strangers_to_the_election_are_refused(self):
        s, rules = self.s, self.rules
        s["bots"]["b4"]["tally"], s["bots"]["b7"]["tally"] = {"kept": 2}, {"kept": 3}
        assembled(s, rules)
        self.assertEqual(engine.command(s, rules, {"elect": "speaker", "a": "b1", "b": "b2", "for": ["b1"], "against": []}), [])       # not the two the world named
        self.assertEqual(engine.command(s, rules, {"elect": "captain", "a": "b7", "b": "b4", "for": ["b7"], "against": []}), [])
        ev = engine.command(s, rules, {"elect": "speaker", "a": "b7", "b": "b4", "for": ["b7", "b1", "nobody"], "against": ["b4", "b1", "b2"]})[0]
        self.assertEqual((ev["bot"], ev["yes"], ev["no"], ev["for"], ev["against"]), ("b7", 2, 2, ["b7", "b1"], ["b4", "b2"]))     # nobody counts twice

    def test_a_village_fills_no_offices_and_nor_does_a_handful(self):
        s, rules = self.s, self.rules
        s["age"] = 1
        assembled(s, rules)
        self.assertEqual((engine.election_due(s, rules), engine.elect(s, rules)), ("", None))

    def test_what_the_offices_change(self):
        s, rules = self.s, self.rules
        self.assertEqual([engine.in_office(s, rules, k) for k in OFFICES["kinds"]], [None, None, None])
        s["offices"] = {k: {"bot": f"b{i + 1}", "t": 0, "until": 10 ** 9} for i, k in enumerate(OFFICES["kinds"])}
        self.assertEqual(engine.in_office(s, rules, "speaker")["settle"], 0.25)
        del s["bots"]["b1"]                                                                  # whoever held it has died: nobody holds it
        self.assertIsNone(engine.in_office(s, rules, "speaker"))

    def test_a_keeper_strikes_the_better_bargain(self):
        def swap(keeper):
            s, rules = trading(7, wood=80, stone=20)
            stands(s, "kiln", (6, 4), "h77", done=False, progress=0.0, need={"stone": 0, "clay": 12})      # (the town has use for clay: the trader has something to leave)
            if keeper:
                s["offices"] = {"keeper": {"bot": "b2", "t": 0, "until": 10 ** 9}}
            to(s, rules, rules["trader"]["at"], day=rules["trader"]["every"] - 1)
            return next(e for e in steps(s, rules, 400) if e["k"] == "trade")
        plain, kept = swap(False), swap(True)
        self.assertEqual((sum(plain["gave"].values()), sum(kept["gave"].values()), plain["took"], kept["took"]), (6, 9, kept["took"], plain["took"]))

    def test_a_captain_has_the_tower_manned_on_winter_nights_without_a_custom(self):
        from tests.test_laws import tower
        from tests.test_wild import winter
        s, rules = self.s, self.rules
        tower(s)
        winter(s, rules)
        engine._memo.clear()
        self.assertEqual(engine.watch_turn(s, rules), [])
        s["offices"] = {"captain": {"bot": "b3", "t": 0, "until": 10 ** 9}}
        engine._memo.clear()
        self.assertEqual(len(engine.watch_turn(s, rules)), 2)

    def test_a_speaker_sends_word_to_whoever_is_far_out(self):
        s, rules = self.s, self.rules
        rules["marks"] = json.loads(json.dumps(RULES["marks"]))
        def far_out(speaker):
            st = json.loads(json.dumps(s))
            if speaker:
                st["offices"] = {"speaker": {"bot": "b2", "t": 0, "until": 10 ** 9}}
            to(st, rules, rules["assembly"]["at"])
            for o in st["bots"].values():
                o.update(task=None, hunger=10.0, energy=90.0)
            st["bots"]["b9"]["pos"] = [st["center"][0] - 30, st["center"][1] + 25]
            engine._memo.clear()
            engine.step(st, rules)
            return (st.get("assembly") or {}).get("far", [])
        self.assertEqual((far_out(False), far_out(True)), (["b9"], []))


class NoModel(unittest.TestCase):
    def test_a_town_that_asks_no_model_fills_its_offices_and_decides_on_a_great_work(self):
        with tempfile.TemporaryDirectory() as d:
            rec, state = record.Record.create(os.path.join(d, "w.db"), 5, host.RULES)
            try:
                town_ = runner.Town(rec, state, minds.Scripted(5))
                elected, decided_, days = [], [], 0
                while days < 40 and not (len(elected) >= 2 and decided_):
                    for _ in range(DAY):
                        events = town_.turn()
                        elected += kinds(events, "elected")
                        decided_ += [e for e in kinds(events, "custom") if e.get("work") and e["kept"]]
                    days += 1
                    if engine.age(state, town_.rules) < 3 and days >= 6:                    # (the stand-in town is made a city, to see what a city does)
                        state["age"] = 3
                self.assertGreaterEqual(len(elected), 2, days)
                self.assertEqual([e["office"] for e in elected][:2], ["speaker", "keeper"])
                self.assertTrue(all(e["bot"] in e["for"] and e["yes"] >= e["no"] for e in elected))
                self.assertTrue(decided_, days)
                self.assertEqual(engine.digest(rec.latest()), engine.digest(state))             # and the past plays the same
            finally:
                rec.close()


class FromBefore(unittest.TestCase):
    def test_a_town_from_before_is_given_it_when_it_is_opened(self):
        with tempfile.TemporaryDirectory() as d:
            old = json.loads(json.dumps(host.RULES))
            for key in ("works", "greater", "offices"):
                del old[key]
            for k in GREAT:
                del old["buildings"][k], old["laws"]["kinds"][k]
            rec, state = record.Record.create(os.path.join(d, "old.db"), 7, old)
            try:
                state["tick"], state["age"] = 3 * DAY, 3
                rec._snapshot(state)
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '25')")
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(state["tick"]),))
                self.assertIsNone(engine._next_age(state, old))
                self.assertTrue(rec.engine_changed(host.RULES))
                rules = rec.rules()
                self.assertEqual((engine.ENGINE >= 26, record.ADDED[26][:3]), (True, ("works", "greater", "offices")))
                self.assertEqual([rules["since"][k] for k in ("works", "greater", "offices")], [3 * DAY] * 3)
                self.assertTrue(all(k in rules["buildings"] and k in rules["laws"]["kinds"] for k in GREAT))
                self.assertEqual(engine._next_age(state, rules)["name"], "great city")
                self.assertEqual(engine.age_name(dict(state, tick=3 * DAY - 1), rules), "city")
                self.assertIsNone(engine._next_age(dict(state, tick=3 * DAY - 1), rules))     # its past knew no stage after the city
                self.assertFalse(engine.fits(dict(state, tick=3 * DAY - 1), rules, "mill"))
            finally:
                rec.close()


class Reached(unittest.TestCase):
    def test_the_progress_tree_shows_the_great_works_and_the_offices(self):
        from tests.test_progress import tree, nodes
        s, rules = world(7)
        n = nodes(tree(s, rules))
        self.assertEqual([(n[k]["state"], n[k]["needs"]) for k in ("lighthouse", "mill", "school", "bathhouse")],
                         [("locked", ["to be a city"])] * 3 + [("locked", ["to be a city", "the hot spring found"])])
        self.assertEqual([(n[f"office:{k}"]["state"], n[f"office:{k}"]["needs"]) for k in OFFICES["kinds"]],
                         [("locked", ["to be a town"]), ("locked", ["to be a town"]), ("locked", ["to be a town", "a tower of the town's wall"])])
        s, rules = city()
        n = nodes(tree(s, rules))
        self.assertEqual([n[k]["state"] for k in ("lighthouse", "mill", "school")], ["open"] * 3)
        self.assertEqual((n["office:speaker"]["state"], n["office:captain"]["needs"]), ("open", ["a tower of the town's wall"]))
        decided(s, rules, "mill")
        n = nodes(tree(s, rules))
        self.assertEqual((n["mill"]["state"], n["mill"]["count"], n["school"]["state"], n["school"]["needs"]), ("doing", "decided on", "locked", ["the great work that is under way finished"]))
        b = raised(s, rules, "mill", level=1)
        engine._stage(s, rules, b, "b1", s["tick"])
        b["up"]["need"], b["up"]["progress"] = {}, b["up"]["work"] / 2
        n = nodes(tree(s, rules))
        self.assertEqual((n["mill"]["state"], n["mill"]["count"], n["mill"]["p"], n["mill"]["look"]), ("doing", "stage 2 of 3", 0.5, {"building": "h80"}))
        s["tick"] = 6000
        raised(s, rules, "mill")
        s["offices"] = {"speaker": {"bot": "b4", "t": 5000, "until": 10 ** 9}}
        d = tree(s, rules, [{"t": 4000, "k": "work", "kind": "mill", "bot": "b3", "level": 3, "done": True}, {"t": 5000, "k": "elected", "office": "speaker", "bot": "b4", "other": "b7"}])
        n = nodes(d)
        self.assertEqual((n["mill"]["state"], n["mill"]["t"], n["mill"]["by"], n["mill"]["text"]), ("done", 4000, "b3", CAT["mill"]["does"].replace("Once it stands, ", "")))
        self.assertEqual((n["office:speaker"]["state"], n["office:speaker"]["by"], n["office:speaker"]["t"], n["office:speaker"]["text"]), ("done", "b4", 5000, OFFICES["kinds"]["speaker"]["does"]))
        self.assertEqual(n["school"]["state"], "open")                                       # and the next one can be decided on
        from town import known
        from tests.test_known import Rec
        told = [f["text"] for f in known.facts(Rec([]), s, rules)]
        self.assertTrue(any(x.startswith("The town's speaker is ") for x in told) and any(x.startswith("The town has built a mill and bakery, a great work. Since it stands, every harvest") for x in told), [x for x in told if "speaker" in x or "mill" in x])


class InWords(WithThoughts):
    """On a Tiiny: the two who stand for an office each say why, everyone else is asked whom it is for; a great work is
    proposed in the proposer's words, and the town votes on what it would change."""
    def a_town(self, age=2, tallies=None, goods=None):
        def arrange(state):
            cx, cy = state["center"]
            for i, (kind, at) in enumerate((("meeting_place", (3, 0)), ("shelter", (-3, 0)), ("shelter", (-5, 2)), ("shelter", (-5, -2)), ("store", (0, -4)))):
                state["buildings"][f"h90{i}"] = dict({"id": f"h90{i}", "kind": kind, "pos": [cx + at[0], cy + at[1]], "done": True, "progress": 999.0, "by": "b1", "since": 0, "name": "", "touched": 0},
                                                     **({"goods": dict({"food": 80}, **(goods or {}))} if kind == "store" else {}))
            for b in state["bots"].values():
                b.update(hunger=10.0, energy=90.0, tally=dict((tallies or {}).get(b["id"], {})))
                b["traits"].update(sociable=0.5, careful=0.5)
            state["age"] = age
            state["tick"] = DAY * 2 + RULES["assembly"]["at"] - 3
            engine._memo.clear()
        return self.town(arrange=arrange)

    def held(self, town_, ticks=170):
        out = []
        for _ in range(ticks):
            out += town_.turn()
            if kinds(out, "dispersed"):
                break
        return out

    def test_an_office_is_filled_in_their_own_words(self):
        self.fake.lean = {"attend": 400, "b7": 3}
        town_ = self.a_town(tallies={"b4": {"kept": 2}, "b7": {"made_up": 3, "kept": 1}})
        s, rules = town_.state, town_.rules
        events = self.held(town_)
        chosen = kinds(events, "elected")
        self.assertEqual(len(chosen), 1, [e["k"] for e in events if e["k"] in ("bell", "assembly", "custom", "elected", "dispersed")])
        e = chosen[0]
        a, b = s["bots"]["b7"], s["bots"]["b4"]
        self.assertEqual((e["office"], e["name"], sorted((e["bot"], e["other"])), e["yes"] + e["no"]), ("speaker", "speaker", ["b4", "b7"], len(kinds(events, "assembly")[0]["there"])))
        self.assertEqual(engine.holder(s, rules, "speaker")["id"], e["bot"])
        said = [c["messages"][1]["content"] for c in self.chats() if "to be chosen? One sentence" in c["messages"][1]["content"]]
        self.assertEqual(len(said), 2)
        he = botlib.pro(a)["he"]
        self.assertIn(f"Tonight it chooses its speaker for the season to come. {OFFICES['kinds']['speaker']['task']} Two stand for it, {a['name']} and {b['name']}. "
                      f"What speaks for {a['name']}: the town took up 1 custom {he} proposed and {he} has made peace after 3 quarrels. {a['name']} steps forward.", said[0])       # (told what speaks for the one who speaks)
        lines = [(x["bot"], x["text"]) for x in self.events(town_, "say") if x.get("to") == "all"]
        self.assertEqual(lines, [("b7", f"I will hear everyone out, {b['name']} too, and say plainly what was decided."), ("b4", f"I will hear everyone out, {a['name']} too, and say plainly what was decided.")])
        asked = [r["body"] for r in self.fake.asked("/v1/systemone") if "Whom is" in json.dumps(r["body"]["questions"])]
        self.assertEqual(len(asked), e["yes"] + e["no"] - 2)                                # everyone but the two, who are each for themselves
        q = asked[0]["questions"]["q"]
        self.assertTrue(q["instructions"].startswith("Tonight the town chooses its speaker for the season to come. " + OFFICES["kinds"]["speaker"]["task"] + " Two stand for it. Whom is "))
        self.assertEqual(sorted(q["criteria"]), ["b4", "b7"])
        r = asked[0]["questions"]["r"]                                                      # asked both ways round in one request: a model leans to whoever is named first
        self.assertEqual((list(r["criteria"]), r["instructions"], r["criteria"]), (list(q["criteria"])[::-1], q["instructions"], q["criteria"]))
        self.assertEqual(sorted(asked[0]["questions"]), ["q", "r"])
        self.assertIn(f"{a['name']}, who is ", q["criteria"]["b7"])
        self.assertIn(f"the town took up 1 custom {botlib.pro(a)['he']} proposed and {botlib.pro(a)['he']} has made peace after 3 quarrels", q["criteria"]["b7"])
        self.assertIn("b7", e["for"] if e["bot"] == "b7" else e["against"]); self.assertIn("b4", e["for"] if e["bot"] == "b4" else e["against"])
        self.assertFalse(kinds(events, "custom"))                                            # one matter an evening
        town_.turn()
        won, lost = e["bot"], e["other"]
        self.assertIn(f"The town chose me as its speaker: {e['yes']} were for me, {e['no']} for {s['bots'][lost]['name']}.", [m["text"] for m in self.thoughts.memory.recent(won, s["tick"])])
        self.assertIn(f"I stood to be the town's speaker, and the town chose {s['bots'][won]['name']}.", [m["text"] for m in self.thoughts.memory.recent(lost, s["tick"])])
        self.assertIn(f"The town has chosen {s['bots'][won]['name']} as its speaker for this season.", minds.situation(s, rules, won))
        self.assertIn(f"Its speaker is {s['bots'][won]['name']}.", minds.town_facts(s, rules))
        cards = story.cards(town_.record, 0, s["tick"])
        meet = next(c for c in cards if c["kind"] == "assembly")
        self.assertEqual((meet["elected"]["bot"], meet["elected"]["name"], meet["elected"]["yes"], len(meet["lines"])), (won, "speaker", e["yes"], 2))
        self.assertFalse([c for c in cards if c["kind"] == "elected"])                       # (told with its assembly)
        self.assertEqual([x["k"] for x in story.life(town_.record, won, s["tick"])["events"] if x["k"] in ("elected", "stood")], ["elected"])
        self.assertEqual([x["k"] for x in story.life(town_.record, lost, s["tick"])["events"] if x["k"] in ("elected", "stood")], ["stood"])
        facts = self.thoughts._day_facts(s, rules, s["tick"] // DAY, engine.names(s))
        self.assertIn(f"The town chose {s['bots'][won]['name']} as its speaker, {e['yes']} to {e['no']} over {s['bots'][lost]['name']}.", facts)
        shown = story.town(town_.record, s, rules)
        self.assertEqual([(o["key"], o["bot"]) for o in shown["offices"]], [("speaker", won), ("keeper", ""), ("captain", "")])
        self.assertEqual(engine.digest(town_.record.latest()), engine.digest(s))

    def test_a_city_decides_on_a_great_work_and_the_proposer_chooses_which(self):
        self.fake.lean = {"attend": 400, "mill": 400}
        town_ = self.a_town(age=3)
        s, rules = town_.state, town_.rules
        s["offices"] = {k: {"bot": f"b{i + 1}", "t": 0, "until": 10 ** 9} for i, k in enumerate(("speaker", "keeper"))}      # (its offices are filled: the evening is free for a great work)
        town_.record._snapshot(s)
        events = self.held(town_)
        custom = kinds(events, "custom")
        self.assertEqual(len(custom), 1, [e["k"] for e in events if e["k"] in ("bell", "assembly", "custom", "elected", "dispersed")])
        e = custom[0]
        self.assertEqual((e["law"], e["work"], e["a"], e["kept"], e["text"]), ("mill", "mill", "a mill and bakery", True, "We build a mill and a bakery, all of us together."))
        self.assertEqual((engine.wanted_work(s, rules), "mill" in engine._lacks(s, rules)), ("mill", True))
        which = [r["body"]["questions"]["q"] for r in self.fake.asked("/v1/systemone") if "may propose a custom" in json.dumps(r["body"]["questions"])]
        self.assertEqual(len(which), 1)
        self.assertEqual(sorted(which[0]["criteria"]), ["lighthouse", "mill", "school"])     # the great works, and nothing else: no custom of its own making tonight
        votes = [r["body"]["questions"]["q"]["instructions"] for r in self.fake.asked("/v1/systemone") if "proposes a custom for the whole town" in json.dumps(r["body"]["questions"])]
        self.assertTrue(votes and all("It would mean this: Once it stands, every harvest gives half as much again" in v for v in votes))
        town_.turn()
        self.assertIn("The town decided to build a mill and bakery, as I proposed.", [m["text"] for m in self.thoughts.memory.recent(e["bot"], s["tick"])])
        self.assertIn("The town has decided to build a mill and bakery: its place is not marked out yet.", minds.town_facts(s, rules))
        facts = self.thoughts._day_facts(s, rules, s["tick"] // DAY, engine.names(s))
        self.assertTrue(any(f.startswith(f"The town decided to build a mill and bakery, as {s['bots'][e['bot']]['name']} proposed ({e['yes']} for, {e['no']} against). Once it stands, every harvest") for f in facts), facts)
        shown = story.town(town_.record, s, rules)
        self.assertEqual([(w["kind"], w["level"], w["done"], w["building"]) for w in shown["works"]], [("mill", 0, False, "")])
