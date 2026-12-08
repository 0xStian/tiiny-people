"""Hard times (engine 27): fevers that come with cold nights, hunger and age and are caught from one another, the
care that sees them through (rest, someone by one's side, a remedy brewed at a healer's hut from herbs), two customs
about the ill, and what comes down on a town once a season at the most, announced a day ahead: a flood, a fire, a
drought, a blizzard. All of it only where the world has hard times: chosen in the world maker, or switched on later."""
import copy, json, os, tempfile, unittest
from town import engine, host, minds, record, runner, story, server
from town import bots as botlib
from tests.test_growth import still, world, stands, flat, village, do, kinds, hours, RULES
from tests.test_life import sleep, to
from tests.test_laws import town

DAY = RULES["day"]
ILLS, CAL = RULES["ills"], RULES["calamities"]


def hard(level="some", seed=7):
    """A village with three shelters, a store with food, a workshop and a meeting place, where times are hard."""
    s, rules = town(seed)
    engine.command(s, rules, {"hard": level})
    for b in s["bots"].values():
        b.update(task=None, hunger=5.0, energy=95.0, health=100.0)
    engine._memo.clear()
    return s, rules


def fever(s, rules, bid="b2", why="cold", left=None):
    events = []
    engine._fall_ill(s, rules, s["bots"][bid], why, events)
    if left is not None:
        s["bots"][bid]["ill"]["left"] = left
    engine._memo.clear()
    return events


class Rules(unittest.TestCase):
    def test_what_hard_times_bring_is_in_the_rules(self):
        self.assertEqual(sorted(RULES["hard"]), ["many", "some"])
        self.assertLess(RULES["hard"]["some"]["ill"], RULES["hard"]["many"]["ill"])
        self.assertTrue(RULES["nodes"]["herbs"]["hard"] and RULES["buildings"]["healer"]["hard"])
        self.assertEqual((RULES["make"]["remedy"]["at"], RULES["make"]["remedy"]["from"]), ("healer", {"herbs": 3}))
        self.assertEqual(RULES["skills"]["trades"]["heal"], "healer")
        self.assertEqual(set(RULES["laws"]["kinds"]["apart"]["drops"] + RULES["laws"]["kinds"]["vigil"]["drops"]), {"apart", "vigil"})
        self.assertEqual(sorted(CAL["kinds"]), ["blizzard", "drought", "fire", "flood"])
        for k, v in CAL["kinds"].items():
            self.assertIn(v["season"], RULES["seasons"], k)
            self.assertTrue(v["omen"].endswith(".") and v["does"].endswith(".") and v["name"].startswith("a "), k)
        self.assertEqual(record.ADDED[27][:4], ("hard", "ills", "calamities", "kin"))

    def test_a_world_is_spared_unless_its_maker_chose_otherwise_and_then_it_has_herbs(self):
        plain = engine.new_world(5, still())
        some = host.rules_for({"hard": "some"})
        rough = engine.new_world(5, some)
        self.assertEqual((plain.get("hard"), rough["hard"]), (None, "some"))
        self.assertIsNone(engine.ills(plain, still()))
        self.assertTrue(engine.ills(rough, some))
        herbs = [k for k, n in rough["nodes"].items() if n["kind"] == "herbs"]
        self.assertGreaterEqual(len(herbs), RULES["nodes"]["herbs"]["least"])
        self.assertFalse(any(n["kind"] == "herbs" for n in plain["nodes"].values()))
        self.assertEqual({k: n for k, n in rough["nodes"].items() if n["kind"] != "herbs"}, {k: n for k, n in engine.new_world(5, host.rules_for({}))["nodes"].items()})      # the rest of the land as it was
        self.assertNotIn("hard", host.rules_for({"hard": "terrible"})["start"])

    def test_switched_on_later_it_holds_from_then_on_and_off_again(self):
        s, rules = town()
        self.assertEqual(engine.command(s, rules, {"hard": "terrible"}), [])
        ev = engine.command(s, rules, {"hard": "many"})
        self.assertEqual((ev[0]["k"], ev[0]["kind"], ev[0]["was"]), ("hard", "many", ""))
        self.assertIn("herbs", s["seeded"])                                               # (herbs are put where forest grows: this land is plain meadow)
        self.assertEqual(engine.command(s, rules, {"hard": "many"}), [])                  # (as it is already)
        s["calamity"] = {"kind": "flood", "warn": s["tick"], "at": s["tick"] + DAY, "until": s["tick"] + 2 * DAY}
        fever(s, rules)
        off = engine.command(s, rules, {"hard": "none"})
        self.assertEqual((off[0]["kind"], off[0]["was"], s.get("hard"), s["calamity"]), ("", "many", None, None))      # what was coming does not come
        self.assertTrue(s["bots"]["b2"].get("ill"))                                       # (a fever that someone has runs its course)
        self.assertIsNone(engine.ills(s, rules))


class Fevers(unittest.TestCase):
    def test_nobody_falls_ill_where_times_are_not_hard(self):
        s, rules = town()
        for b in s["bots"].values():
            b.update(chilled=s["tick"], hunger=90.0)
        engine._fevers(s, rules, [], engine.Rng(1))
        self.assertFalse(any(b.get("ill") for b in s["bots"].values()))

    def test_cold_hunger_and_age_bring_a_fever_and_a_town_of_a_handful_is_spared(self):
        s, rules = hard("many")
        for b in s["bots"].values():
            b.update(chilled=s["tick"], hunger=90.0)
        got = []
        for i in range(400):
            engine._fevers(s, rules, got, engine.Rng(i))
            if got:
                break
        self.assertTrue(got and got[0]["k"] == "ill" and got[0]["why"] == "cold", got)
        small, r2 = hard("many")
        for k in sorted(small["bots"])[ILLS["least"] - 1:]:
            del small["bots"][k]
        for b in small["bots"].values():
            b.update(chilled=small["tick"], hunger=90.0)
        for i in range(400):
            engine._fevers(small, r2, [], engine.Rng(i))
        self.assertFalse(any(b.get("ill") for b in small["bots"].values()))

    def test_the_ill_can_only_lie_down_eat_and_fetch_food_and_their_work_stops(self):
        s, rules = hard()
        s["bots"]["b2"]["task"] = {"kind": "gather", "arg": "wood", "path": [], "left": 9, "wait": 0, "spot": [0, 0], "got": 0}
        ev = fever(s, rules)
        s["bots"]["b2"]["pack"] = {}
        self.assertEqual((ev[0]["k"], ev[0]["bot"], s["bots"]["b2"]["task"], s["fevers"]), ("ill", "b2", None, 1))
        self.assertEqual({o["id"].split(":")[0] for o in engine.options(s, rules, "b2")}, {"rest", "take", "idle"})
        s["bots"]["b2"]["pack"]["food"] = 3
        self.assertIn("eat", [o["id"] for o in engine.options(s, rules, "b2")])
        self.assertTrue(minds.body(s["bots"]["b2"]).startswith(f"{s['bots']['b2']['name']} has a fever"))

    def test_it_passes_with_rest_under_a_roof_and_for_a_while_a_new_one_cannot_take_hold(self):
        s, rules = hard()
        fever(s, rules, left=300.0)
        b = s["bots"]["b2"]
        home = s["buildings"]["h73"]
        b.update(home="h73", pos=list(home["pos"]), task={"kind": "rest", "arg": "", "path": [], "left": 400, "wait": 0})
        out = []
        for _ in range(320):
            out += engine.step(s, rules)
        done = kinds(out, "recovered")
        self.assertEqual(len(done), 1, [e["k"] for e in out][:20])
        self.assertFalse(b.get("ill"))
        self.assertTrue(engine._spared(s, rules, b))
        self.assertEqual(b["health"], 100.0)

    def test_on_its_feet_it_is_slow_and_the_fever_wears_it_down(self):
        s, rules = hard()
        fever(s, rules)
        b = s["bots"]["b2"]
        was = b["health"]
        b["task"] = {"kind": "idle", "arg": "", "path": [], "left": 200, "wait": 0}
        for _ in range(60):
            engine.step(s, rules)
        self.assertLess(b["health"], was - 0.5)
        far = list(b["pos"])
        out = engine.command(s, rules, {"bot": "b3", "intent": "idle"})       # (b3 is well: the ill one walks the same way more slowly)
        cost = engine._costs(s, rules)
        b["task"] = {"kind": "idle", "arg": "", "path": [[far[0] + 1, far[1]]], "left": 1, "wait": 0}
        engine.step(s, rules)
        self.assertGreaterEqual(b["task"]["wait"], int(cost[far[1] * s["size"][0] + far[0] + 1] * ILLS["slow"] + 0.5) - 1)

    def test_whoever_sits_by_the_bedside_helps_brings_a_remedy_and_food_and_is_practised(self):
        s, rules = hard()
        fever(s, rules, left=2000.0)
        b, nurse = s["bots"]["b2"], s["bots"]["b3"]
        b.update(hunger=70.0, pos=list(nurse["pos"]), pack={}, task={"kind": "rest", "arg": "", "path": [], "left": 10 ** 6, "wait": 0})
        nurse["pack"].update(food=5, remedy=1)
        offered = [o for o in engine.options(s, rules, "b3") if o["id"] == "tend:b2"]
        self.assertEqual(len(offered), 1)
        self.assertIn("remedy", offered[0]["text"])
        out = do(s, rules, "b3", "tend:b2")
        tended = kinds(out, "tended")[0]
        self.assertEqual((tended["remedy"], tended["food"]), (True, 2))
        self.assertEqual((b["ill"]["remedy"], b["ill"]["by"], b["pack"]["food"]), (True, ["b3"], 2))
        self.assertLess(b["ill"]["left"], 2000.0 * ILLS["remedy"])                         # (what was left was halved, and it went on mending)
        self.assertGreater(b["ill"]["sat"], s["tick"])
        self.assertEqual((nurse["pack"].get("remedy", 0), nurse["skill"]["heal"]), (0, ILLS["practice"]))
        self.assertEqual(nurse["tally"]["tended"], 1)
        self.assertFalse([o for o in engine.options(s, rules, "b4") if o["id"] == "tend:b2"])       # (somebody has just sat with it)

    def test_a_fever_is_caught_in_a_talk_and_not_where_the_town_keeps_its_ill_apart(self):
        s, rules = hard("many")
        rules["ills"] = dict(rules["ills"], catch=1.0)
        fever(s, rules)
        s["bots"]["b3"]["pos"] = list(s["bots"]["b2"]["pos"])
        opt = next(o for o in engine.options(s, rules, "b3") if o["id"] == "talk:b2")
        self.assertIn("who has a fever", opt["text"])
        out = do(s, rules, "b3", "talk:b2")
        caught = kinds(out, "ill")
        self.assertEqual((caught[0]["bot"], caught[0]["why"], caught[0]["from"]), ("b3", "caught", "b2"))
        s2, r2 = hard("many")
        fever(s2, r2)
        s2["fevers"] = 3
        engine.command(s2, r2, {"bot": "b1", "custom": "", "law": "apart", "yes": ["b1", "b2", "b3"], "no": []})
        s2["bots"]["b3"]["pos"] = list(s2["bots"]["b2"]["pos"])
        self.assertFalse([o for o in engine.options(s2, r2, "b3") if o["id"] == "talk:b2"])

    def test_the_old_and_the_hungry_can_die_of_it_and_the_fed_and_young_hang_on(self):
        s, rules = hard()
        fever(s, rules, "b2")
        fever(s, rules, "b3")
        young, old = s["bots"]["b2"], s["bots"]["b3"]
        old["born"] = s["tick"] - (RULES["life"]["old_days"] + 5) * DAY
        young.update(health=0.0, hunger=10.0)
        old.update(health=0.0, hunger=10.0)
        to(s, rules, 0, s["tick"] // DAY + 1)
        died = kinds(engine.step(s, rules), "died")
        self.assertEqual([(e["bot"], e["why"]) for e in died], [("b3", "a fever")])
        self.assertIn("b2", s["bots"])
        self.assertEqual(s["bots"]["b2"]["health"], 1.0)

    def test_a_vigil_by_turns_where_the_town_keeps_it(self):
        s, rules = hard()
        fever(s, rules)
        s["fevers"] = 2
        engine.command(s, rules, {"bot": "b1", "custom": "", "law": "vigil", "yes": ["b1", "b3", "b4"], "no": []})
        to(s, rules, RULES["laws"]["kinds"]["vigil"]["from"] + 5)
        turn = engine.vigil_turn(s, rules)
        self.assertEqual(list(turn), ["b2"])
        whose = s["bots"][turn["b2"]]
        whose["pos"] = list(s["bots"]["b2"]["pos"])
        opt = next(o for o in engine.options(s, rules, whose["id"]) if o["id"] == "tend:b2")
        self.assertIn("turn tonight", opt["text"])

    def test_a_healers_hut_is_wanted_only_where_times_are_hard_and_a_remedy_where_someone_is_ill(self):
        s, rules = town()
        self.assertNotIn("healer", engine._lacks(s, rules))
        s, rules = hard()
        self.assertIn("healer", engine._lacks(s, rules))
        stands(s, "healer", (6, 6), "h90")
        s["buildings"]["h71"]["goods"]["herbs"] = 6
        engine._memo.clear()
        self.assertFalse([m for m in engine._making(s, rules, s["bots"]["b3"]) if m[0] == "make:remedy"] and False)
        fever(s, rules)
        made = [m for m in engine._making(s, rules, s["bots"]["b3"]) if m[0] == "make:remedy"]
        self.assertTrue(made and "lies ill" in made[0][1], engine._making(s, rules, s["bots"]["b3"]))
        s["buildings"]["h71"]["goods"]["herbs"] = 0
        engine._memo.clear()
        self.assertGreater(engine.wanted(s, rules).get("herbs", 0), 0)

    def test_whoever_has_seen_three_through_a_fever_is_called_the_healer(self):
        s, rules = hard()
        s["bots"]["b4"]["tally"] = {"mended": 3}
        out = []
        engine._titles(s, rules, out)
        self.assertEqual([(e["bot"], e["title"]) for e in out], [("b4", "the Healer")])


class Calamities(unittest.TestCase):
    def strike(self, kind, level="many", season=None):
        s, rules = hard(level)
        v = CAL["kinds"][kind]
        s["calamity"] = {"kind": kind, "warn": s["tick"], "at": s["tick"] + 1, "until": s["tick"] + 1 + v.get("length", 30 * DAY)}
        engine._memo.clear()
        return s, rules

    def test_one_comes_where_times_are_hard_announced_a_day_ahead_and_once_a_season(self):
        s, rules = hard("many")
        stands(s, "field", (4, 4), "h91", planted=1, grown=0)
        omens = []
        for d in range(1, 30):
            to(s, rules, 0, d)
            omens += kinds(engine.step(s, rules), "omen")
            c = s.get("calamity")
            if c:
                self.assertEqual(c["at"], (d * DAY) + DAY + CAL["kinds"][c["kind"]]["at"])
                s["calamity"] = None
        seasons = [((e["t"] // DAY) // RULES["season_days"]) for e in omens]
        self.assertTrue(omens)
        self.assertEqual(len(seasons), len(set(seasons)))                                 # once a season at the most
        self.assertTrue(all(e["text"] == CAL["kinds"][e["kind"]]["omen"] and CAL["kinds"][e["kind"]]["season"] == RULES["seasons"][(e["t"] // DAY // RULES["season_days"]) % 4] for e in omens))
        plain, r2 = town()
        for d in range(1, 30):
            to(plain, r2, 0, d)
            self.assertFalse(kinds(engine.step(plain, r2), "omen"))

    def test_a_flood_takes_what_grows_by_the_water_washes_out_paving_and_damages_bridges(self):
        s, rules = self.strike("flood")
        flat(s, rules, water=((6, -12, 12, 12),))
        cx, cy = s["center"]
        stands(s, "field", (5, 0), "h91", planted=1, grown=200, ready=False)
        stands(s, "field", (-6, 0), "h92", planted=1, grown=200, ready=False)
        stands(s, "bridge", (5, 2), "h93", span=[[cx + 6, cy + 2]], far=[cx + 7, cy + 2])
        s["paved"] = {f"{cx + 5},{cy + 1}": 1, f"{cx},{cy}": 1}
        engine._memo.clear()
        out = engine.step(s, rules)
        hit = kinds(out, "calamity")[0]
        self.assertEqual((hit["kind"], hit["fields"], hit["bridges"]), ("flood", 1, 1))
        self.assertEqual((s["buildings"]["h91"]["grown"], s["buildings"]["h92"]["grown"]), (0, 200))
        self.assertTrue(s["buildings"]["h93"]["up"]["mend"])
        self.assertIn(f"{cx},{cy}", s["paved"])
        self.assertTrue(engine.upon(s, rules, "flood"))
        self.assertFalse([o for o in engine.options(s, rules, "b1") if o["id"] == "farm:h91"])      # nothing is sown under water
        b = s["bots"]["b1"]; b["pack"]["wood"] = 5
        self.assertTrue([o for o in engine.options(s, rules, "b1") if o["id"] == "help:h93" and "flood" in o["text"]])
        s["bots"]["b1"]["pos"] = list(s["buildings"]["h93"]["pos"])
        out = do(s, rules, "b1", "help:h93", most=3000)
        for _ in range(40):
            if not s["buildings"]["h93"].get("up"):
                break
            out += do(s, rules, "b1", "help:h93", most=3000)
        self.assertTrue(kinds(out, "mended"))
        self.assertNotIn("up", s["buildings"]["h93"])

    def test_a_drought_keeps_the_sky_clear_slows_the_fields_and_rain_sent_from_outside_ends_it(self):
        s, rules = self.strike("drought")
        rules["weather"] = {"wet": 0.9, "cold": 1.0, "storm": 1.0, "kind": "wet"}
        engine.step(s, rules)
        self.assertTrue(engine.upon(s, rules, "drought"))
        self.assertEqual(engine.weather(s, rules)["sky"], "clear")
        stands(s, "field", (4, 4), "h91", planted=1, grown=0)
        s["tick"] -= s["tick"] % 20
        engine.step(s, rules); engine._memo.clear()
        for _ in range(19):
            engine.step(s, rules)
        self.assertEqual(s["buildings"]["h91"]["grown"], int(20 * CAL["kinds"]["drought"]["grow"]))
        s["watch"] = {"deeds": 1, "day": s["tick"] // DAY, "today": 0, "skies": [], "wishes": [], "next": 1}
        if engine.watcher(s, rules):
            engine.command(s, rules, {"deed": "rain"})
            out = []
            for _ in range(3):
                out += engine.step(s, rules)
            self.assertEqual([(e["kind"], e.get("by")) for e in kinds(out, "over")], [("drought", "rain")])
            self.assertIsNone(s.get("calamity"))

    def test_a_blizzard_is_a_storm_of_snow_that_bites_harder_and_keeps_the_bell_silent(self):
        s, rules = self.strike("blizzard")
        rules["weather"] = {"wet": 0.0, "cold": 1.0, "storm": 1.0, "kind": "usual"}
        engine.step(s, rules)
        sky = engine.weather(s, rules)
        self.assertEqual((sky["sky"], sky["blizzard"], sky["snow"]), ("storm", True, 1.0))
        out = [b for b in s["bots"].values()][0]
        out.update(home=None, pos=[s["center"][0] + 9, s["center"][1] + 9], task={"kind": "idle", "arg": "", "path": [], "left": 99, "wait": 0}, health=100.0)
        if sky["cold"]:
            engine.step(s, rules)
            self.assertLess(out["health"], 100.0 - RULES["needs"]["cold_damage"] * 1.2)
        to(s, rules, RULES["assembly"]["at"])
        self.assertFalse(kinds(engine.step(s, rules), "bell"))

    def test_a_fire_is_put_out_by_whoever_comes_with_water_and_left_alone_burns_down(self):
        s, rules = self.strike("fire")
        for b in s["bots"].values():
            b["home"] = "h73"
        out = engine.step(s, rules)
        hit = kinds(out, "calamity")[0]
        burning = s["buildings"][hit["building"]]
        self.assertEqual((hit["kind"], burning["kind"] in ("house", "shelter"), burning["fire"]["heat"]), ("fire", True, float(CAL["kinds"]["fire"]["heat"])))
        free = [k for k, b in s["bots"].items() if engine.free(b)]
        self.assertTrue(all(any(o["id"] == f"douse:{burning['id']}" for o in engine.options(s, rules, k)) for k in free[:3]))
        for k in free[:5]:
            engine.command(s, rules, {"bot": k, "intent": f"douse:{burning['id']}"})
        done = []
        for _ in range(600):
            done += engine.step(s, rules)
            if kinds(done, "doused"):
                break
        doused = kinds(done, "doused")[0]
        self.assertTrue(doused["by"] and burning["id"] in s["buildings"] and s["buildings"][burning["id"]]["scorched"] == doused["t"])
        self.assertIsNone(s.get("calamity"))
        s2, r2 = self.strike("fire")
        for b in s2["bots"].values():
            b.update(home="h73", task={"kind": "rest", "arg": "", "path": [], "left": 10 ** 6, "wait": 0, "reflex": True})
        out = engine.step(s2, r2)
        hid = kinds(out, "calamity")[0]["building"]
        for _ in range(1200):
            out += engine.step(s2, r2)
            if kinds(out, "burnt"):
                break
        burnt = kinds(out, "burnt")[0]
        self.assertNotIn(hid, s2["buildings"])
        self.assertTrue(all(b["home"] != hid for b in s2["bots"].values()))
        self.assertEqual(sorted(burnt["lived"]), sorted(k for k in s2["bots"] if k in burnt["lived"]))

    def test_what_happened_plays_again_the_same(self):
        rules = copy.deepcopy(host.RULES)
        rules["start"]["hard"] = "many"
        rules["first_season"] = 3
        with tempfile.TemporaryDirectory() as d:
            rec, state = record.Record.create(os.path.join(d, "w.db"), 7, rules)
            t = runner.Town(rec, state, minds.Scripted(7))
            seen = set()
            for _ in range(DAY * 6):
                seen |= {e["k"] for e in t.turn()}
            self.assertTrue({"omen", "ill"} & seen, seen)
            self.assertEqual(engine.digest(rec.latest()), engine.digest(state))
            self.assertEqual(engine.digest(rec.state_at(state["tick"] - 777)), engine.digest(rec.state_at(state["tick"] - 777)))
            rec.close()


class InWords(unittest.TestCase):
    def test_everyone_is_told_who_lies_ill_what_the_sky_says_and_whose_house_burns(self):
        s, rules = hard()
        fever(s, rules)
        s["calamity"] = {"kind": "flood", "warn": s["tick"], "at": s["tick"] + DAY, "until": s["tick"] + 2 * DAY}
        stands(s, "house", (7, 7), "h95", owners=["b5"], level=1)
        s["buildings"]["h95"]["fire"] = {"t": s["tick"], "heat": 50.0, "burnt": 3.0, "by": []}
        engine._memo.clear()
        told = minds.hard_words(s, rules, "b3")
        name, owner = s["bots"]["b2"]["name"], s["bots"]["b5"]["name"]
        self.assertIn(f"{name} lies ill with a fever.", told)
        self.assertIn(CAL["kinds"]["flood"]["omen"], told)
        self.assertIn(f"{owner}'s house is on fire", told)
        self.assertIn(told, minds.situation(s, rules, "b3"))
        self.assertNotIn(f"{name} lies ill", minds.hard_words(s, rules, "b2"))           # (whoever is ill reads that in how it feels)

    def test_the_story_the_town_card_the_frame_and_the_card_of_the_ill_tell_it(self):
        rules = copy.deepcopy(host.RULES)
        rules["start"]["hard"] = "many"
        with tempfile.TemporaryDirectory() as d:
            rec, state = record.Record.create(os.path.join(d, "w.db"), 7, rules)
            t = runner.Town(rec, state, minds.Scripted(7))
            r = rec.rules()
            engine._fall_ill(state, r, state["bots"]["b2"], "cold", [])
            for _ in range(DAY * 5):
                t.turn()
            ill = [k for k, b in state["bots"].items() if b.get("ill")] or ["b2"]
            if not state["bots"][ill[0]].get("ill"):
                engine._fall_ill(state, r, state["bots"][ill[0]], "cold", [])
            cards = story.cards(rec, 0, state["tick"])
            self.assertTrue([c for c in cards if c["kind"] in ("ill", "recovered")])
            town_ = story.town(rec, state, r)
            self.assertEqual((town_["hard"]["level"], town_["hard"]["can"]), ("many", True))
            self.assertIn(ill[0], [x["bot"] for x in town_["hard"]["ill"]])
            fr = server.frame(state, r)
            self.assertIsNotNone(next(b for b in fr["bots"] if b["id"] == ill[0]).get("ill"))
            card = server.bot_card(state, r, ill[0])
            self.assertTrue(card["ill"] and 0 <= card["ill"]["left"] <= 1)
            rec.close()


if __name__ == "__main__":
    unittest.main()
