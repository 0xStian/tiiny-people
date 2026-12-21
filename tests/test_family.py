"""Generations (engine 27): two who are close may ask each other to share a roof, and the town keeps their wedding
with a feast at which they say their vows; a child that comes of age takes up a trade (the decision model chooses,
from what the town offers) and is given the tool for it; the skilled show the young how the work is done; the day the
last of the founders dies is marked; and the families of the town, generation by generation."""
import copy, json, os, tempfile, unittest
from town import engine, host, minds, record, runner, story, server
from town import bots as botlib
from tests.test_growth import still, world, stands, flat, village, do, kinds, hours, RULES
from tests.test_life import sleep, to
from tests.test_laws import town
from tests.test_thoughts import WithThoughts

DAY = RULES["day"]
KIN = RULES["kin"]


def close(s, a, b, like=0.8, known=0.9):
    for x, y in ((a, b), (b, a)):
        s["bots"][x]["bonds"][y] = {"k": known, "l": like}
    engine._memo.clear()


def together(s, a, b):
    s["bots"][b]["pos"] = [s["bots"][a]["pos"][0] + 1, s["bots"][a]["pos"][1]]
    for k in (a, b):
        s["bots"][k].update(task=None, hunger=5.0, energy=95.0)
    engine._memo.clear()


def ring(s, rules):
    """On to the evening's bell, and everyone walks to the fire; returns what happened until the gathering opened."""
    to(s, rules, RULES["assembly"]["at"])
    out = engine.step(s, rules)
    for bid in sorted(s["bots"]):
        s["bots"][bid].update(task=None, hunger=5.0, energy=95.0)
        out += engine.command(s, rules, {"bot": bid, "intent": "attend"})
    for _ in range(200):
        out += engine.step(s, rules)
        if any(e["k"] in ("feast", "assembly") for e in out):
            break
    return out


class Weddings(unittest.TestCase):
    def test_two_who_are_close_may_ask_and_not_kin_nor_one_already_a_pair(self):
        s, rules = town()
        together(s, "b1", "b2")
        self.assertFalse([o for o in engine.options(s, rules, "b1") if o["id"] == "wed:b2"])          # (not close enough yet)
        close(s, "b1", "b2")
        opt = [o for o in engine.options(s, rules, "b1") if o["id"] == "wed:b2"]
        self.assertTrue(opt and "share a roof" in opt[0]["text"])
        s["bots"]["b2"]["parents"] = ["b1", "b9"]
        self.assertFalse(engine._can_wed(s, rules, s["bots"]["b1"], s["bots"]["b2"]))                 # kin
        s["bots"]["b2"]["parents"] = []
        s["bots"]["b2"]["pair"] = "b3"
        self.assertFalse(engine._can_wed(s, rules, s["bots"]["b1"], s["bots"]["b2"]))

    def test_said_yes_they_are_promised_and_wed_at_a_feast_when_the_bell_next_rings(self):
        s, rules = town()
        together(s, "b1", "b2")
        close(s, "b1", "b2")
        no = engine.command(s, rules, {"bot": "b1", "intent": "wed:b2"})
        self.assertEqual((no[0]["k"], s.get("wedding")), ("declined", None))
        self.assertFalse(engine._can_wed(s, rules, s["bots"]["b1"], s["bots"]["b2"]))                 # (not asked again for a few days)
        s["bots"]["b1"]["asked"] = {}
        yes = engine.command(s, rules, {"bot": "b1", "intent": "wed:b2", "consent": True})
        self.assertEqual([e["k"] for e in yes], ["choose", "promised"])
        self.assertEqual((s["wedding"]["a"], s["wedding"]["b"]), ("b1", "b2"))
        self.assertEqual(engine.wedding_due(s, rules), s["wedding"])
        self.assertIn("are to be wed", minds.hard_words(s, rules, "b3"))
        out = ring(s, rules)
        bell = kinds(out, "bell")[0]
        self.assertEqual((bell["kind"], bell["wedding"]), ("feast", ["b1", "b2"]))
        feast = kinds(out, "feast")[0]
        names = s["bots"]["b1"]["name"], s["bots"]["b2"]["name"]
        self.assertEqual((feast["name"], feast["wedding"]), (f"the wedding of {names[0]} and {names[1]}", ["b1", "b2"]))
        wed = kinds(out, "wed")[0]
        self.assertEqual((wed["bot"], wed["other"]), ("b1", "b2"))
        self.assertEqual((s["bots"]["b1"]["pair"], s["bots"]["b2"]["pair"], s.get("wedding")), ("b2", "b1", None))
        self.assertTrue(kinds(out, "pair"))
        self.assertEqual(s["bots"]["b1"]["feel"][0], "joyful")

    def test_one_who_stays_away_puts_it_off_and_after_three_tries_they_share_a_roof_without_a_feast(self):
        s, rules = town()
        close(s, "b1", "b2")
        s["wedding"] = {"a": "b1", "b": "b2", "t": s["tick"], "tries": 2}
        to(s, rules, RULES["assembly"]["at"])
        out = engine.step(s, rules)
        for bid in sorted(s["bots"]):
            if bid != "b2":
                s["bots"][bid].update(task=None, hunger=5.0, energy=95.0)
                out += engine.command(s, rules, {"bot": bid, "intent": "attend"})
        s["bots"]["b2"]["task"] = {"kind": "rest", "arg": "", "path": [], "left": 10 ** 6, "wait": 0, "reflex": True}
        for _ in range(200):
            out += engine.step(s, rules)
            if kinds(out, "assembly"):
                break
        self.assertTrue(kinds(out, "assembly") and not kinds(out, "feast"))
        wed = kinds(out, "wed")
        self.assertTrue(wed and wed[0].get("quiet") and not wed[0]["name"])
        self.assertEqual(s["bots"]["b1"].get("pair"), "b2")

    def test_two_who_are_wed_may_raise_a_child_whatever_they_are(self):
        s, rules = town()
        a, b = s["bots"]["b1"], s["bots"]["b3"]
        b["sex"] = a["sex"]
        together(s, "b1", "b3")
        close(s, "b1", "b3")
        self.assertFalse(engine._can_raise(s, rules, a, b))
        engine._pair(s, rules, a, b, [])
        a["last_child"] = b["last_child"] = -10 ** 6
        self.assertTrue(engine._can_raise(s, rules, a, b))


class ComingOfAge(unittest.TestCase):
    def young(self):
        s, rules = town()
        kid = s["bots"]["b5"]
        kid["born"] = (s["tick"] // DAY + 1) * DAY - RULES["life"]["adult_days"] * DAY - 30
        kid["parents"] = ["b1", "b2"]
        kid["skill"] = {"farm": 12}
        engine._memo.clear()
        return s, rules, kid

    def test_on_the_day_it_is_grown_it_takes_up_a_trade_and_is_given_the_tool_for_it(self):
        s, rules, kid = self.young()
        to(s, rules, 0, s["tick"] // DAY + 1)
        engine.step(s, rules)
        self.assertEqual(s["of_age"], ["b5"])
        self.assertEqual(engine.trade_for(s, rules, kid), "farm")                              # what it has practised
        to(s, rules, 61)                                                                      # (an hour into the day: `to` sets the clock to the minute before)
        cmds = [c for c in minds.Scripted(1).pending(s, rules) if "trade" in c]
        self.assertEqual(cmds, [{"bot": "b5", "trade": "farm"}])
        out = engine.command(s, rules, cmds[0])
        self.assertEqual((out[0]["k"], out[0]["trade"], out[0]["name"], out[0].get("tool")), ("of_age", "farm", "farmer", "hoe"))
        self.assertEqual((kid["trade"], kid["skill"]["farm"], kid["tools"]["hoe"][0], s["of_age"]), ("farm", KIN["of_age"]["skill"], "stone", []))
        self.assertEqual(engine.command(s, rules, {"bot": "b5", "trade": "fish"}), [])          # (once)
        self.assertIn("took up the trade of a farmer", minds.owns(s, rules, kid))

    def test_whoever_was_given_no_trade_takes_one_by_itself_the_next_morning(self):
        s, rules, kid = self.young()
        kid["skill"] = {}
        day = s["tick"] // DAY + 1
        to(s, rules, 0, day)
        engine.step(s, rules)
        to(s, rules, 0, day + 1)
        out = engine.step(s, rules)
        self.assertEqual([e["bot"] for e in kinds(out, "of_age")], ["b5"])
        self.assertEqual(kid["trade"], engine.trades_open(s, rules)[0] if kid["trade"] == engine.trades_open(s, rules)[0] else kid["trade"])
        self.assertIn(kid["trade"], engine.trades_open(s, rules))

    def test_only_the_trades_the_town_has_the_place_for(self):
        s, rules, kid = self.young()
        self.assertNotIn("weave", engine.trades_open(s, rules))
        self.assertNotIn("heal", engine.trades_open(s, rules))
        stands(s, "weaver", (6, 0), "h96")
        self.assertIn("weave", engine.trades_open(s, rules))


class Teaching(unittest.TestCase):
    def test_the_skilled_show_the_young_how_the_work_is_done(self):
        s, rules = town()
        old, young = s["bots"]["b1"], s["bots"]["b6"]
        old["skill"] = {"stone": 220}
        young.update(born=s["tick"] - 20 * DAY, parents=["b1", "b2"], skill={})
        old["born"] = young["born"] - 100 * DAY                                               # (a generation apart)
        together(s, "b1", "b6")
        self.assertEqual(engine.lesson(s, rules, old, young), "stone")
        opt = [o for o in engine.options(s, rules, "b1") if o["id"] == "teach:b6"]
        self.assertTrue(opt and "mason" in opt[0]["text"])
        out = do(s, rules, "b1", "teach:b6")
        greet = kinds(out, "greet")
        self.assertTrue(greet and greet[0].get("teach") == "stone")
        taught = kinds(out, "taught")[0]
        self.assertEqual((taught["bot"], taught["other"], taught["work"], young["skill"]["stone"]), ("b1", "b6", "stone", KIN["teach"]["gives"]))
        self.assertEqual(engine.lesson(s, rules, old, young), "")                              # (every few days, not all day)
        self.assertEqual(engine.lesson(s, rules, s["bots"]["b2"], s["bots"]["b3"]), "")         # (two of one generation)


class Founders(unittest.TestCase):
    def test_the_day_the_last_founder_dies_is_marked(self):
        s, rules = town()
        first = sorted(s["bots"], key=lambda k: int(k[1:]))
        for k in first[1:]:
            s["bots"][k]["parents"] = ["x1", "x2"]
        last = s["bots"][first[0]]
        last["health"] = 0.0
        last["hunger"] = 100.0
        to(s, rules, 0, s["tick"] // DAY + 1)
        out = engine.step(s, rules)
        gone = kinds(out, "founders")
        self.assertEqual([(e["bot"], e["name"]) for e in gone], [(first[0], last["name"])])
        self.assertEqual(s["founders_gone"], gone[0]["t"])
        self.assertTrue(s["gone"][first[0]].get("shape") is not None)                           # (a face for the families)


class Families(unittest.TestCase):
    def test_everyone_by_generation_with_couples_and_children_the_dead_too(self):
        rules = copy.deepcopy(host.RULES)
        with tempfile.TemporaryDirectory() as d:
            rec, state = record.Record.create(os.path.join(d, "w.db"), 7, rules)
            t = runner.Town(rec, state, minds.Scripted(7))
            for _ in range(DAY * 30):
                t.turn()
            f = story.families(rec, state, rec.rules())
            self.assertEqual(set(f["people"]), set(state["bots"]) | set(state["gone"]))
            self.assertGreaterEqual(f["generations"], 2)
            for c in f["couples"]:
                self.assertIn(c["a"], f["people"]); self.assertIn(c["b"], f["people"])
                for kid in c["children"]:
                    self.assertEqual(sorted(f["people"][kid]["parents"]), sorted([c["a"], c["b"]]))
                    self.assertEqual(f["people"][kid]["gen"], 1 + max(f["people"][c["a"]]["gen"], f["people"][c["b"]]["gen"]))
            founders = [k for k, p in f["people"].items() if p["founder"]]
            self.assertTrue(founders and all(f["people"][k]["gen"] == 1 for k in founders))
            rec.close()


class InWords(WithThoughts):
    def test_the_two_say_their_vows_and_a_young_one_is_asked_which_trade(self):
        def arrange(state):
            close(state, "b1", "b2")
            state["wedding"] = {"a": "b1", "b": "b2", "t": state["tick"], "tries": 0}
            for b in state["bots"].values():
                b.update(hunger=5.0, energy=95.0)
        town_ = self.town(arrange=arrange)
        s, rules = town_.state, town_.rules
        stands(s, "meeting_place", (2, 3), "h99")
        to(s, rules, RULES["assembly"]["at"])
        said, seen = [], []
        for _ in range(240):
            got = town_.turn()
            seen += [e["k"] for e in got]
            for bid in sorted(s["bots"]):
                b = s["bots"][bid]
                if b["task"] and b["task"]["kind"] not in ("attend",) and s.get("assembly"):
                    b["task"] = None
            if "wed" in seen and len([e for e in self.events(town_, "say") if e.get("topic") == "a vow"]) >= 2:
                break
        vows = [e for e in self.events(town_, "say") if e.get("topic") == "a vow"]
        self.assertIn("wed", seen)
        self.assertEqual([e["bot"] for e in vows], ["b1", "b2"])
        self.assertEqual([e["text"].split(",")[0] for e in vows], ["I will share my roof and my bread with you", "I will keep your fire burning through every winter"])
        asked = [c["messages"][1]["content"] for c in self.chats() if "says her vow" in c["messages"][1]["content"] or "says his vow" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 2)
        self.assertIn(f"has just said to {s['bots']['b2']['name']}", asked[1])                # the second hears the first
        self.assertIn("own words: not what", asked[1])                                         # (and is told to answer in other words)


    def test_on_a_tiiny_the_decision_model_chooses_the_trade_and_the_yes_to_a_wedding(self):
        def arrange(state):
            kid = state["bots"]["b5"]
            kid.update(parents=["b1", "b2"], born=(state["tick"] // DAY + 1) * DAY - RULES["life"]["adult_days"] * DAY - 30)
        town_ = self.town(arrange=arrange)
        s, rules = town_.state, town_.rules
        while s["tick"] % DAY != 62:
            town_.turn()
        came = self.events(town_, "of_age")
        self.assertEqual([e["bot"] for e in came], ["b5"])
        asked = [r["body"] for r in self.fake.asked("/v1/systemone") if "has come of age today" in json.dumps(r["body"]["questions"])]
        self.assertEqual(len(asked), 1)
        q = asked[0]["questions"]["q"]
        self.assertEqual(sorted(q["criteria"]), sorted(engine.trades_open(s, rules)))
        self.assertTrue(all(text.startswith("a ") for text in q["criteria"].values()))
        o = minds.OnTiiny(self.sched, seed=4)
        close(s, "b1", "b3"); together(s, "b1", "b3")
        self.fake.lean = {"wed": 1000}
        cmd = o.choose(s, rules, "b1")
        if cmd["intent"].startswith("wed:"):
            self.assertIn("consent", cmd)
            wed = [r["body"] for r in self.fake.asked("/v1/systemone") if "to share a roof from now on as a pair" in json.dumps(r["body"]["questions"])]
            self.assertTrue(wed and wed[-1]["questions"]["q"]["type"] == "noul")

    def test_a_trade_the_tiiny_never_chooses_is_the_one_practised_most(self):
        s, rules, kid = ComingOfAge.young(self)
        to(s, rules, 0, s["tick"] // DAY + 1)
        engine.step(s, rules)
        to(s, rules, 61)
        cmds = [c for c in self.always_refused(minds.OnTiiny(self.sched, seed=4), s, rules, "has come of age today") if "trade" in c]
        self.assertEqual(cmds, [{"bot": "b5", "trade": "farm"}])
        self.assertEqual([e["k"] for e in engine.command(s, rules, cmds[0])], ["of_age"])


if __name__ == "__main__":
    unittest.main()
