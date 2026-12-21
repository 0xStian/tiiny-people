"""Lives of their own (engine 30), in a world made from 8.0 on: an ambition each (offered in the evening, chosen by
the mind, a work that carries its maker's name or something to come to), the works and what they are good for, free
time spent on something, stages that ask for fewer inhabitants. A town from before round 8 gets none of it. (What
the page draws of it is looked at in a browser: checks/livescheck.py.)"""
import collections, copy, json, os, tempfile, unittest
from town import bots as botlib
from town import engine, host, lives, minds, record, runner, server, society, story
from tests.test_founding import land_rules, before, turn, founded
from tests.test_thoughts import WithThoughts


def at(s, rules, day, hour, minute=0):
    """The world moved to that moment (its clock only)."""
    s["tick"] = day * rules["day"] + hour * 60 + minute


def ready(s, rules):
    """Everyone grown, fed, rested, idle and at the camp."""
    for b in s["bots"].values():
        b.update(task=None, hunger=10.0, energy=90.0)


def offer(s, rules, day=3):
    """The evening's offers: the world stepped over 19:00 of `day`."""
    at(s, rules, day, 18, 59)
    turn(s, rules)
    return s.get("wants") or {}


class Given(unittest.TestCase):
    def test_a_world_from_before_round_8_lives_as_it_did(self):
        rules = before(land_rules(11))
        s = engine.new_world(11, rules, "T")
        self.assertIsNone(lives.part(s, rules))
        ready(s, rules)
        self.assertEqual(offer(s, rules), {})
        at(s, rules, 3, 20)
        self.assertFalse([o for o in engine.options(s, rules, "b1") if o["group"] in ("leisure", "ambition")])
        self.assertEqual(engine._next_age(s, rules)["people"][1], rules["ages"][1].get("people", 0))

    def test_what_8_1_adds_is_given_to_a_world_of_8_0_and_not_to_one_from_before(self):
        usual = land_rules(11)
        for land, gets in ((True, True), (False, False)):
            with tempfile.TemporaryDirectory() as d:
                old = copy.deepcopy(usual)
                old["start"]["land"] = land
                for k in ("orchard", "garden", "lookout", "bench", "hut", "cairn", "tavern"):
                    old["buildings"].pop(k)
                    old["land"]["place"].pop(k)
                old.pop("lives")
                rec, s = record.Record.create(os.path.join(d, "w.db"), 11, old, "T")
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '29')")
                self.assertTrue(rec.engine_changed(usual))
                got = rec.rules()
                self.assertEqual("lives" in got, gets, land)
                self.assertEqual("orchard" in got["buildings"], gets)
                self.assertEqual("orchard" in got["land"]["place"], gets)
                if gets:
                    self.assertEqual(got["since"]["lives"], rec.last_tick())          # (from the moment it was opened: its past plays as it was)
                rec.close()


class Ambitions(unittest.TestCase):
    def setUp(self):
        self.s, self.rules, _ = founded(43)
        ready(self.s, self.rules)

    def test_in_the_evening_a_few_are_offered_what_suits_them(self):
        self.assertEqual(offer(self.s, self.rules, day=1), {})                   # (not on the first days)
        wants = offer(self.s, self.rules, day=3)
        self.assertEqual(len(wants), self.rules["lives"]["ambitions"]["evening"])
        for bid, w in wants.items():
            self.assertTrue(1 <= len(w["kinds"]) <= 3)
            self.assertTrue(all(k in self.rules["lives"]["ambitions"]["kinds"] for k in w["kinds"]))
            self.assertNotIn("cairn", w["kinds"])                                # (nobody it was close to has died)
            self.assertNotIn("mend", w["kinds"])                                 # (nobody it has fallen out with)
            self.assertNotIn("tavern", w["kinds"])                               # (a camp is not yet a village)
        firsts = [w["kinds"][0] for w in wants.values()]
        self.assertEqual(len(firsts), len(set(firsts)), firsts)                  # (two offered the same evening are not offered the same thing first)

    def test_one_is_chosen_and_kept_with_its_words(self):
        bid, w = sorted(offer(self.s, self.rules).items())[0]
        ev = turn(self.s, self.rules, [{"bot": bid, "ambition": w["kinds"][0]}])
        e = next(e for e in ev if e["k"] == "ambition")
        amb = self.s["bots"][bid]["ambition"]
        self.assertEqual((e["what"], e["kind"], amb["kind"]), ("chosen", w["kinds"][0], w["kinds"][0]))
        self.assertTrue(amb["text"] and e["text"] == amb["text"])
        self.assertNotIn(bid, self.s["wants"])
        self.assertEqual(self.s["bots"][bid]["feel"][0], "eager")
        turn(self.s, self.rules, [{"bot": bid, "note": "I have always wanted this.", "kind": "ambition"}])
        self.assertEqual(self.s["bots"][bid]["ambition"]["words"], "I have always wanted this.")
        self.assertIn("I have always wanted this.", minds.situation(self.s, self.rules, bid))
        self.assertIn(f"has set {botlib.pro(self.s['bots'][bid])['his']} heart on this", minds.situation(self.s, self.rules, bid))

    def test_what_was_not_offered_is_not_taken(self):
        bid, w = sorted(offer(self.s, self.rules).items())[0]
        other = next(k for k in self.rules["lives"]["ambitions"]["kinds"] if k not in w["kinds"])
        self.assertEqual([e for e in turn(self.s, self.rules, [{"bot": bid, "ambition": other}]) if e["k"] == "ambition"], [])
        self.assertIsNone(self.s["bots"][bid].get("ambition"))

    def test_without_the_tiiny_each_chooses_by_its_nature(self):
        wants = offer(self.s, self.rules)
        cmds = [c for c in minds.Scripted(43).pending(self.s, self.rules) if "ambition" in c]
        self.assertEqual(sorted(c["bot"] for c in cmds), sorted(wants))
        self.assertTrue(all(c["ambition"] in wants[c["bot"]]["kinds"] for c in cmds))

    def test_one_of_a_kind_per_town_where_a_town_has_one(self):
        b = self.s["bots"]["b1"]
        hid = f"h{self.s['next']}"
        self.s["next"] += 1
        spot = engine._places(self.s, self.rules, "lookout", by=b)[0]["pos"]
        self.s["buildings"][hid] = {"id": hid, "kind": "lookout", "pos": spot, "done": True, "progress": 9999.0, "by": "b1", "since": 0, "touched": 0, "name": "", "owners": ["b1"]}
        engine._memo.clear()
        for bot in engine.grown(self.s, self.rules):
            self.assertNotIn("lookout", lives.offers(self.s, self.rules, bot))


class Works(unittest.TestCase):
    def setUp(self):
        self.s, self.rules, _ = founded(43)
        ready(self.s, self.rules)
        at(self.s, self.rules, 3, 9)
        self.bot = self.s["bots"]["b2"]
        self.s["wants"] = {"b2": {"t": self.s["tick"], "kinds": ["bench"]}}
        turn(self.s, self.rules, [{"bot": "b2", "ambition": "bench"}])
        self.bot.update(task=None, pack={"wood": 8})

    def test_its_maker_chooses_where_then_it_is_built_with_help_and_named(self):
        opts = [o for o in engine.options(self.s, self.rules, "b2") if o["group"] == "ambition"]
        self.assertTrue(opts and all(o["id"].startswith("build:bench@") for o in opts))
        self.assertEqual(len({tuple(o["spot"]) for o in opts}), len(opts))
        o = opts[0]
        events = turn(self.s, self.rules, [{"bot": "b2", "intent": o["id"]}])
        for _ in range(60):
            events += turn(self.s, self.rules)
        site = next(e for e in events if e["k"] == "site")
        b = self.s["buildings"][site["building"]]
        self.assertEqual((b["kind"], b["pos"], b["owners"]), ("bench", o["spot"], ["b2"]))
        self.assertEqual(self.bot["ambition"]["work"], b["id"])
        helper = self.s["bots"]["b3"]
        helper.update(task=None, pack={"wood": 4}, hunger=10.0, energy=90.0)
        help_ = next(x for x in engine.options(self.s, self.rules, "b3") if x["id"] == f"help:{b['id']}")
        self.assertIn(f"{self.bot['name']}'s bench", help_["text"])                # (anyone may help: it is somebody's)
        for _ in range(3 * self.rules["day"]):
            for who in ("b2", "b3"):
                o_ = self.s["bots"][who]
                if o_["task"] is None:
                    o_.update(hunger=10.0, energy=90.0, pack={"wood": 4})
                    turn_cmds = [{"bot": who, "intent": f"help:{b['id']}"}] if any(x["id"] == f"help:{b['id']}" for x in engine.options(self.s, self.rules, who)) else []
                    events += turn(self.s, self.rules, turn_cmds)
            events += turn(self.s, self.rules)
            if b["done"]:
                break
        self.assertTrue(b["done"])
        e = next(e for e in events if e["k"] == "ambition" and e["what"] == "fulfilled")
        self.assertEqual((e["bot"], e["building"], e["name"]), ("b2", b["id"], f"{self.bot['name']}'s bench"))
        self.assertEqual(b["name"], f"{self.bot['name']}'s bench")
        self.assertIsNone(self.bot["ambition"])
        self.assertEqual(self.bot["ambitions_done"][-1]["kind"], "bench")
        self.assertGreater(self.bot["ambition_rest"], self.s["tick"])

    def test_a_maker_who_is_gone_keeps_the_name(self):
        hid = f"h{self.s['next']}"
        self.s["next"] += 1
        self.s["buildings"][hid] = {"id": hid, "kind": "bench", "pos": [1, 1], "done": False, "progress": 0.0, "by": "b2", "since": 0, "touched": 0, "name": "", "need": {}, "owners": ["b2"]}
        name = self.bot["name"]
        self.s["gone"]["b2"] = {"id": "b2", "name": name, "born": 0, "died": self.s["tick"], "why": "old", "parents": [], "hue": 1}
        del self.s["bots"]["b2"]
        ev = []
        lives.built(self.s, self.rules, self.s["buildings"][hid], self.s["bots"]["b3"], ev)
        self.assertEqual(self.s["buildings"][hid]["name"], f"{name}'s bench")
        self.assertEqual(ev[0]["what"], "finished")


class Goals(unittest.TestCase):
    def setUp(self):
        self.s, self.rules, _ = founded(43)
        ready(self.s, self.rules)
        at(self.s, self.rules, 4, 21)

    def give(self, bid, kind):
        self.s["wants"] = {bid: {"t": self.s["tick"], "kinds": [kind]}}
        turn(self.s, self.rules, [{"bot": bid, "ambition": kind}])
        return self.s["bots"][bid]["ambition"]

    def test_to_become_a_master_of_a_trade(self):
        b = self.s["bots"]["b4"]
        b["skill"] = {"wood": 120}
        amb = self.give("b4", "master")
        self.assertEqual(amb["trade"], "wood")
        self.assertIn("master woodcutter", amb["text"])
        b["skill"]["wood"] = 260
        at(self.s, self.rules, 4, 21, 59)
        ev = turn(self.s, self.rules)
        self.assertTrue([e for e in ev if e["k"] == "ambition" and e["what"] == "fulfilled" and e["bot"] == "b4"])

    def test_to_make_peace(self):
        a, b = self.s["bots"]["b5"], self.s["bots"]["b6"]
        a["bonds"]["b6"] = {"k": 0.5, "l": -0.6}
        amb = self.give("b5", "mend")
        self.assertEqual(amb["for"], "b6")
        self.assertIn(b["name"], amb["text"])
        self.assertEqual(lives.progress(self.s, self.rules, a)[0], 0.0)
        a["bonds"]["b6"]["l"] = 0.2
        at(self.s, self.rules, 4, 21, 59)
        self.assertTrue([e for e in turn(self.s, self.rules) if e["k"] == "ambition" and e["what"] == "fulfilled" and e["bot"] == "b5"])

    def test_to_walk_to_every_corner(self):
        b = self.s["bots"]["b7"]
        amb = self.give("b7", "explore")
        cx, cy = self.s["center"]
        far = next([x, y] for y in range(self.s["size"][1]) for x in range(self.s["size"][0]) if abs(x - cx) + abs(y - cy) >= 20 and self.s["rows"][y][x] in ".,")
        b["pos"] = far
        for _ in range(self.rules["lives"]["ambitions"]["kinds"]["explore"]["goal"]):
            lives.explored(self.s, self.rules, b)
        self.assertEqual(lives.progress(self.s, self.rules, b)[0], 1.0)


class Uses(unittest.TestCase):
    def setUp(self):
        self.s, self.rules, _ = founded(43)
        ready(self.s, self.rules)

    def work(self, kind, pos=None, owner="b1"):
        hid = f"h{self.s['next']}"
        self.s["next"] += 1
        pos = pos or engine._places(self.s, self.rules, kind, by=self.s["bots"][owner])[0]["pos"]
        self.s["buildings"][hid] = {"id": hid, "kind": kind, "pos": list(pos), "done": True, "progress": 9999.0, "by": owner, "since": 0, "touched": 0, "owners": [owner]}
        self.s["buildings"][hid]["name"] = lives.name_of(self.s, self.rules, self.s["buildings"][hid])
        engine._memo.clear()
        return self.s["buildings"][hid]

    def test_an_orchard_bears_from_its_second_week_and_anyone_may_pick(self):
        b = self.work("orchard")
        fruit = self.rules["buildings"]["orchard"]["fruit"]
        at(self.s, self.rules, 2, 5, 59)
        turn(self.s, self.rules)
        self.assertFalse((b.get("goods") or {}).get("food"))
        at(self.s, self.rules, fruit["days"] + 1, 5, 59)
        turn(self.s, self.rules)
        self.assertEqual(b["goods"]["food"], fruit["food"])
        picker = self.s["bots"]["b5"]
        picker.update(pack={}, hunger=40.0, task=None)
        o = next(o for o in engine.options(self.s, self.rules, "b5") if o["id"] == f"pick:{b['id']}")
        ev = turn(self.s, self.rules, [{"bot": "b5", "intent": o["id"]}])
        for _ in range(200):
            ev += turn(self.s, self.rules)
            if picker["task"] is None:
                break
        self.assertGreater(picker["pack"].get("food", 0), 0)
        self.assertLess(b["goods"]["food"], fruit["food"])

    def test_free_time_is_spent_on_something_and_side_by_side_brings_closer(self):
        day = next(d for d in range(8, 14) if (at(self.s, self.rules, d, 18) or True) and engine.weather(self.s, self.rules).get("sky") in ("clear", "cloudy", "fog"))
        at(self.s, self.rules, day, 18)                                           # (a summer's evening without a storm)
        self.assertEqual(engine.clock(self.s, self.rules)["season"], "summer")
        opts = [o for o in engine.options(self.s, self.rules, "b1") if o["group"] == "leisure"]
        kinds = {o["id"].split(":")[1] for o in opts}
        self.assertTrue({"fish", "sing", "whittle"} & kinds or {"swim"} & kinds, kinds)
        at(self.s, self.rules, day, 10)                                           # (in the morning of a work day: work)
        if not engine.no_work(self.s, self.rules):
            self.assertFalse([o for o in engine.options(self.s, self.rules, "b1") if o["group"] == "leisure"])
        at(self.s, self.rules, day, 18)
        o = next(o for o in engine.options(self.s, self.rules, "b1") if o["group"] == "leisure" and o["id"] != "leisure:whittle")
        a, c = self.s["bots"]["b1"], self.s["bots"]["b2"]
        before_l = a["bonds"].get("b2", {}).get("l", 0.0)
        turn(self.s, self.rules, [{"bot": "b1", "intent": o["id"]}, {"bot": "b2", "intent": o["id"]}] if any(x["id"] == o["id"] for x in engine.options(self.s, self.rules, "b2")) else [{"bot": "b1", "intent": o["id"]}])
        done = []
        for _ in range(300):
            done += [e for e in turn(self.s, self.rules) if e["k"] == "done" and e.get("what") == "leisure"]
            if a["task"] is None:
                break
        self.assertTrue([e for e in done if e["bot"] == "b1"])
        if c["task"] is None and [e for e in done if e["bot"] == "b2"]:
            self.assertGreater(a["bonds"]["b2"]["l"], before_l)

    def test_from_the_lookout_the_land_is_seen_and_a_pack_in_the_hills(self):
        b = self.work("lookout")
        at(self.s, self.rules, 23, 17, 30)                                         # (a winter's evening on which a pack will come)
        self.s["wolves_due"] = {"day": engine.clock(self.s, self.rules)["day"], "come": True}
        bot = self.s["bots"]["b3"]
        bot.update(task=None, hunger=10.0, energy=90.0)
        self.s["seen"] = {}                                                       # (nothing looked at yet)
        seen = 0
        spot = engine._beside(self.s, self.rules, engine.reach(self.s, self.rules, b["pos"])[0], b["pos"])
        bot["pos"] = list(spot)
        bot["task"] = {"kind": "leisure", "arg": f"visit:{b['id']}", "path": [], "left": 1, "wait": 0, "spot": list(spot)}
        ev = turn(self.s, self.rules)
        if engine.wolf_weather(self.s, self.rules):
            self.assertTrue([e for e in ev if e["k"] == "sighted" and e.get("from") == b["name"]], ev)
        self.assertGreater(len(self.s["seen"]), seen)


class Stages(unittest.TestCase):
    def test_a_town_asks_for_fewer_inhabitants(self):
        s, rules, _ = founded(43)
        s["age"] = 1
        self.assertEqual(engine._next_age(s, rules)["people"][1], rules["lives"]["people"]["town"])
        self.assertLess(rules["lives"]["people"]["town"], rules["ages"][2]["people"])


class OnTheTiiny(WithThoughts):
    def test_the_choice_is_asked_with_each_named_first_once_and_its_words_written(self):
        rules = land_rules(43)
        rec, s = record.Record.create(os.path.join(self.dir.name, "x.db"), 43, rules, "T")
        self.addCleanup(rec.close)
        self.thoughts = society.Thoughts(self.sched, rec, seed=43, sync=True)
        self.addCleanup(self.thoughts.stop)
        town = runner.Town(rec, s, minds.OnTiiny(self.sched, seed=43, thoughts=self.thoughts))
        got = []
        while s["tick"] < 3 * rules["day"] + 19 * 60 + 30:
            self.clock.t += 2
            got += town.turn()
        chosen = [e for e in got if e["k"] == "ambition" and e["what"] == "chosen"]
        self.assertTrue(chosen)
        asked = [q for q in self.fake.asked("/v1/systemone") if "heart on, for the days to come" in json.dumps(q)]
        self.assertGreaterEqual(len(asked), len(chosen))
        body = json.loads(json.dumps(asked[0]))
        body = body.get("body") or body
        orders = [list(body["questions"][q]["criteria"]) for q in sorted(body["questions"])]
        self.assertEqual([o[0] for o in orders], orders[0])                        # (each named first once)
        notes = [e for e in got if e["k"] == "note" and e.get("kind") == "ambition"]
        self.assertTrue(notes)
        self.assertEqual(s["bots"][notes[0]["bot"]]["ambition"]["words"], notes[0]["text"])
        self.assertEqual(engine.digest(rec.latest()), engine.digest(s))


class OneLeft(WithThoughts):
    """Sooner or later someone is offered a single ambition. Asked to choose among that one, the Tiiny
    answered 400, the same question was asked again every two seconds, and the town stood still for good (issue 1)."""
    def stuck(self, *kinds):
        """A town at the minute after the evening's offers, with one of its people offered just these."""
        s, rules, _ = founded(43)
        ready(s, rules)
        at(s, rules, 16, 19, 1)
        rec, s2 = record.Record.create(os.path.join(self.dir.name, "x.db"), 43, rules, "T")
        self.addCleanup(rec.close)
        s2.clear()
        s2.update(copy.deepcopy(s))
        bid = sorted(s2["bots"])[0]
        s2["wants"] = {bid: {"t": s2["tick"], "kinds": list(kinds)}}
        rec._snapshot(s2)
        self.thoughts = society.Thoughts(self.sched, rec, seed=43, sync=True)
        self.addCleanup(self.thoughts.stop)
        return runner.Town(rec, s2, minds.OnTiiny(self.sched, seed=43, thoughts=self.thoughts)), bid

    def heart(self):
        return [r for r in self.fake.asked("/v1/systemone") if "heart on, for the days to come" in json.dumps(r["body"]["questions"])]

    def test_it_is_taken_without_a_question_and_the_town_goes_on(self):
        town, bid = self.stuck("bench")
        t = town.state["tick"]
        got = [e for _ in range(5) for e in town.turn()]
        self.assertEqual(town.state["tick"], t + 5)
        chosen = [e for e in got if e["k"] == "ambition" and e["what"] == "chosen"]
        self.assertEqual([(e["bot"], e["kind"]) for e in chosen], [(bid, "bench")])
        self.assertNotIn("model", chosen[0])                               # (no model chose it, and none is named for it)
        self.assertFalse(self.heart())
        self.assertEqual(town.state["bots"][bid]["ambition"]["kind"], "bench")

    def test_a_question_the_tiiny_always_refuses_does_not_hold_the_town_for_good(self):
        town, bid = self.stuck("bench", "garden", "hut")
        self.fake.refuses = "heart on, for the days to come"
        t = town.state["tick"]
        for _ in range(minds.OnTiiny.GIVE_UP - 1):                         # it says what is wrong, and asks again ...
            e = self.why(town.turn)
            self.assertEqual((e.kind, town.state["tick"]), ("error", t))
        got = town.turn()                                                  # ... and then settles it as a town without a Tiiny does
        self.assertEqual(town.state["tick"], t + 1)
        chosen = [e for e in got if e["k"] == "ambition" and e["what"] == "chosen"]
        self.assertEqual([e["bot"] for e in chosen], [bid])
        self.assertIn(chosen[0]["kind"], ("bench", "garden", "hut"))
        self.assertNotIn("model", chosen[0])
        self.assertEqual(len(self.heart()), minds.OnTiiny.GIVE_UP)
        self.assertEqual(engine.digest(town.record.latest()), engine.digest(town.state))      # (and the past plays again as it was)

    def test_a_tiiny_that_is_away_is_waited_for_however_long_it_takes(self):
        town, bid = self.stuck("bench", "garden", "hut")
        self.fake.locked = True
        for _ in range(3 * minds.OnTiiny.GIVE_UP):                         # (locked, off or busy with another app: that passes, and nothing is settled without it)
            self.clock.t += 60
            self.assertEqual(self.why(town.turn).kind, "locked")
        self.fake.locked = False
        self.clock.t += 60
        got = town.turn()
        chosen = [e for e in got if e["k"] == "ambition" and e["what"] == "chosen"]
        self.assertEqual([(e["bot"], e.get("model")) for e in chosen], [(bid, "KnowLine-4B-Gen5.5")])


class Seen(unittest.TestCase):
    def test_the_page_and_the_story_are_told(self):
        rules = land_rules(41, "lakeside")
        with tempfile.TemporaryDirectory() as d:
            rec, s = record.Record.create(os.path.join(d, "w.db"), 41, rules, "T")
            town = runner.Town(rec, s, minds.Scripted(41))
            for _ in range(8 * rules["day"]):
                town.turn()
            f = server.frame(s, rules)
            withs = [b for b in f["bots"] if b.get("ambition")]
            self.assertTrue(withs)
            self.assertTrue(all(0 <= b["ambition"]["p"] <= 1 and b["ambition"]["text"] for b in withs))
            works = [b for b in f["buildings"] if lives.own_work(rules, b["kind"]) and b["done"]]
            self.assertTrue(works and all(b["owners"] for b in works))
            cards = story.cards(rec, 0, s["tick"])
            self.assertTrue([c for c in cards if c["kind"] == "ambition" and c["what"] == "fulfilled" and c.get("name")])
            self.assertIn("ambition", [k for _, k in story.pins(rec, 0, s["tick"])])
            card = story.building(rec, s, rules, works[0]["id"])
            self.assertEqual(card["own"]["maker"], works[0]["owners"][0])
            engine._memo.clear()
            self.assertEqual(engine.digest(rec.state_at(s["tick"] - 1)) is not None, True)
            self.assertEqual(engine.digest(rec.latest()), engine.digest(s))
            rec.close()


if __name__ == "__main__":
    unittest.main()
