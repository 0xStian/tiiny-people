"""Meeting them: a question to an inhabitant, answered as she or he would; bynames earned by deeds; a story told by
the fire in the evening; a dog that comes with the trader and stays; and a dream that can be sent to someone."""
import json, os, tempfile, threading, unittest, urllib.error, urllib.request
from town import bots as botlib
from town import engine, host, minds, record, runner, server, society, story
from tests.test_growth import still, world, stands, flat, village, do, kinds, ids, RULES
from tests.test_life import sleep, to
from tests.test_wild import winter, steps, home, trading, arrived, wolf
from tests.test_thoughts import WithThoughts

DAY = RULES["day"]


class Titles(unittest.TestCase):
    def hour(self, s, rules):
        s["tick"] = (s["tick"] // 60) * 60 + 58
        return steps(s, rules, 2)

    def test_a_deed_earns_a_byname_and_the_first_to_get_there_keeps_it(self):
        s, rules = village(7)
        A, B, C = s["bots"]["b1"], s["bots"]["b2"], s["bots"]["b3"]
        was = botlib.byname(A)
        A["tally"] = {"discovered": 1}
        self.assertEqual(kinds(self.hour(s, rules), "titled"), [])              # one place found: not yet
        A["tally"]["discovered"] = 2
        B["tally"] = {"discovered": 3}
        got = kinds(self.hour(s, rules), "titled")
        self.assertEqual(len(got), 1)                                           # the first to get there (the others stay what they were called)
        e = got[0]
        he = botlib.pro(A)["he"]
        self.assertEqual((e["bot"], e["key"], e["title"], e["was"], e["why"]), ("b1", "finder", "the Finder", was, f"{he} has found two places out on the land that nobody knew of"))
        self.assertEqual((A["title"], botlib.byname(A), s["titles"], B.get("title")), ("the Finder", "the Finder", {"finder": "b1"}, None))
        self.assertEqual(A["feel"][0], "honoured")
        self.assertIn("is proud: the town calls " + botlib.pro(A)["him"] + " the Finder now", minds.situation(s, rules, "b1"))
        self.assertIn(", called the Finder:", society.card(A, "adult"))        # whoever writes for her or him reads it
        self.assertEqual(server.bot_card(s, rules, "b1")["byname"], "the Finder")
        self.assertEqual(kinds(self.hour(s, rules), "titled"), [])              # once
        # whoever has one keeps it, and earns no second; another one earns that
        A["tally"]["kept"] = 2
        C["tally"] = {"kept": 2}
        got = kinds(self.hour(s, rules), "titled")
        self.assertEqual([(x["bot"], x["title"]) for x in got], [("b3", "the Lawgiver")])
        self.assertEqual(minds.lately(got, s, "b3"), "was given a byname by the town: the Lawgiver")
        # a child is not called anything yet
        kid = s["bots"]["b4"]
        kid["born"] = s["tick"] - 3 * DAY
        kid["tally"] = {"gifts": 9}
        self.assertEqual(kinds(self.hour(s, rules), "titled"), [])
        kid["born"] = s["tick"] - 80 * DAY
        self.assertEqual([x["title"] for x in kinds(self.hour(s, rules), "titled")], ["the Open-handed"])

    def test_every_byname_has_its_deed(self):
        for key, want in RULES["titles"].items():
            self.assertTrue(want["name"].startswith("the ") and "{he}" in want["why"], key)
            self.assertTrue(want.get("trade") or (want.get("tally") and want["n"] >= 1), key)
        taken = set()
        for names in (botlib.BYNAMES, botlib.OR):
            for pair in names.values():
                taken |= set(pair)
        self.assertFalse({t["name"] for t in RULES["titles"].values()} & taken)         # none of them is a byname someone could have by nature

    def test_the_towns_shepherd_is_called_that(self):
        s, rules = village(7)
        s["bots"]["b2"]["skill"] = {"herd": 120}
        self.assertEqual(engine.trades(s, rules).get("herd"), "b2")
        got = kinds(self.hour(s, rules), "titled")
        self.assertEqual([(e["bot"], e["title"]) for e in got], [("b2", "the Shepherd")])

    def test_a_quarrel_made_up_is_counted(self):
        s, rules = village(7)
        A, B = s["bots"]["b1"], s["bots"]["b2"]
        engine._grudge(s, A, B, "he had words with " + B["name"])
        engine.command(s, rules, {"bot": "b1", "bond": "b2", "by": 0.1})
        self.assertEqual((A["tally"].get("made_up"), engine.sore(A, "b2")), (1, ""))

    def test_a_world_from_before_gives_no_bynames_until_it_is_given_the_rule(self):
        s, rules = village(7)
        rules["since"] = {"titles": s["tick"] + 500}
        s["bots"]["b1"]["tally"] = {"discovered": 2}
        self.assertEqual(kinds(self.hour(s, rules), "titled"), [])
        s["tick"] += 600
        self.assertEqual(len(kinds(self.hour(s, rules), "titled")), 1)


class Dog(unittest.TestCase):
    def comes(self, visits=1):
        """The trader is on the way to the town on a later visit; returns (state, rules, what happened, the trader)."""
        s, rules = trading(7, wood=80)
        rule = rules["trader"]
        if visits:                             # it has been here before
            g = {"id": "b90", "name": "Wimlo", "guest": "trader", "traits": {t: 0.5 for t in botlib.TRAITS}, "den": [0, s["center"][1]], "visits": visits, "known": [], "hue": 30, "shape": 1,
                 "look": {}, "sex": "he", "pack": {}, "bonds": {}, "hunger": 0.0, "energy": 90.0, "social": 50.0, "health": 100.0, "home": None, "born": 0, "parents": [], "byname": "the Trader", "goal": ""}
            s.setdefault("away", {})["b90"] = g
        to(s, rules, rule["at"], day=rule["every"] - 1)
        events = steps(s, rules, 2)
        return s, rules, events, next(iter(s["guests"].values()))

    def test_on_a_later_visit_a_dog_runs_beside_the_trader(self):
        s, rules, events, g = self.comes(visits=0)
        self.assertEqual((kinds(events, "guest")[0].get("dog"), engine._beasts(s, "dog")), (None, []))      # not on the first visit
        s, rules, events, g = self.comes(visits=1)
        came = kinds(events, "guest")[0]
        self.assertEqual((came["again"], came["dog"]), (True, True))
        dog = engine._beasts(s, "dog")[0]
        self.assertEqual((dog["id"], dog["with"], dog["owner"], dog["name"]), ("d1", g["id"], "", ""))
        self.assertLessEqual(abs(dog["pos"][0] - g["pos"][0]) + abs(dog["pos"][1] - g["pos"][1]), 1)
        arrived(s, rules)
        self.assertLessEqual(abs(dog["pos"][0] - g["pos"][0]) + abs(dog["pos"][1] - g["pos"][1]), 1)       # it keeps to the trader's heels
        shown = [q for q in server.frame(s, rules)["beasts"] if q["kind"] == "dog"]
        self.assertEqual([(q["id"], q["owner"], q["led"], q["name"], q["asleep"]) for q in shown], [("d1", "", g["id"], "", False)])
        # nobody comes over: when the trader goes, the dog goes along
        for _ in range(900):
            engine.step(s, rules)
            if not s.get("guests"):
                break
        self.assertEqual((s.get("guests"), engine._beasts(s, "dog")), ({}, []))
        # (a town that has a dog gets no second one)
        s, rules, events, g = self.comes(visits=1)
        self.assertEqual(len(engine._beasts(s, "dog")), 1)

    def taken(self):
        s, rules, events, g = self.comes(visits=1)
        arrived(s, rules)
        A = s["bots"]["b1"]
        A.update(pos=[g["pos"][0] + 2, g["pos"][1]], task=None, hunger=5.0, energy=90.0)
        events = do(s, rules, "b1", f"talk:{g['id']}")
        return s, rules, events, g, A

    def test_it_takes_to_whoever_comes_over_to_talk_and_stays(self):
        s, rules, events, g, A = self.taken()
        stays = kinds(events, "dog")
        self.assertEqual([(e["what"], e["bot"], e["dog"]) for e in stays], [("stays", "b1", "d1")])
        dog = engine._beasts(s, "dog")[0]
        self.assertEqual((dog["owner"], "with" in dog, engine.dog_of(s, A) is dog, A["feel"][0]), ("b1", False, True, "delighted"))
        him = botlib.pro(A)["him"]
        self.assertIn(f"has a dog that follows {him} everywhere.", minds.situation(s, rules, "b1"))
        self.assertIn(f"has a dog that follows {him} everywhere.", society.about(s, rules, "b1"))
        self.assertIn("was taken to by the dog that came with the trader", minds.lately(events, s, "b1"))
        self.assertEqual(server.bot_card(s, rules, "b1")["dog"], {"id": "d1", "name": ""})
        # the next one who talks with the trader gets no dog: there is one, and it has chosen
        B = s["bots"]["b2"]
        B.update(pos=[g["pos"][0] + 2, g["pos"][1]], task=None, hunger=5.0, energy=90.0)
        self.assertEqual(kinds(do(s, rules, "b2", f"talk:{g['id']}"), "dog"), [])
        # it follows at the heels, wherever its owner goes
        A.update(pos=[s["center"][0] + 9, s["center"][1] + 6], task={"kind": "idle", "arg": "", "path": [], "left": 60, "wait": 0})
        steps(s, rules, 3)
        self.assertLessEqual(abs(dog["pos"][0] - A["pos"][0]) + abs(dog["pos"][1] - A["pos"][1]), 1)
        # the trader goes; the dog stays
        for _ in range(900):
            engine.step(s, rules)
            if not s.get("guests"):
                break
        self.assertEqual(len(engine._beasts(s, "dog")), 1)
        # asleep at the door while its owner sleeps at home
        house = s["buildings"][A["home"]]
        A.update(pos=list(house["pos"]), task={"kind": "rest", "arg": "", "path": [], "left": 500, "wait": 0})
        steps(s, rules, 2)
        self.assertTrue(dog["asleep"])
        self.assertTrue([q for q in server.frame(s, rules)["beasts"] if q["kind"] == "dog"][0]["asleep"])

    def test_its_owner_names_it(self):
        s, rules, events, g, A = self.taken()
        dog = engine._beasts(s, "dog")[0]
        mind = minds.Scripted(7)
        named = []
        for _ in range(rules["dog"]["name_after"] + 3):
            for c in mind.pending(s, rules):
                named += [e for e in engine.command(s, rules, c) if e["k"] == "named"]
            engine.step(s, rules)
        self.assertEqual(len(named), 1)                                         # after a while, and once
        self.assertEqual((named[0]["dog"], named[0]["bot"], named[0]["name"], dog["name"]), ("d1", "b1", dog["name"], named[0]["name"]))
        self.assertIn(dog["name"], botlib.DOGS)
        him = botlib.pro(A)["him"]
        self.assertIn(f"has a dog, {dog['name']}, that follows {him} everywhere.", minds.situation(s, rules, "b1"))
        self.assertEqual(engine.command(s, rules, {"bot": "b1", "name": "Other", "dog": "d1"}), [])      # it has its name
        dog["name"] = ""
        self.assertEqual(engine.command(s, rules, {"bot": "b2", "name": "Mine", "dog": "d1"}), [])       # and only its owner gives it one
        self.assertEqual(engine.command(s, rules, {"bot": "b1", "name": "Pip", "dog": "d1"})[0]["name"], "Pip")

    def test_with_a_dog_the_sheep_are_home_in_half_the_time(self):
        s, rules, events, g, A = self.taken()
        B = s["bots"]["b2"]
        self.assertEqual(engine.pace(s, rules, A, "herd"), rules["dog"]["herd"] * engine.pace(s, rules, B, "herd"))
        self.assertEqual(engine.pace(s, rules, A, "wood"), engine.pace(s, rules, B, "wood"))
        self.assertEqual(engine._takes(s, rules, A, "herd", 40), 20)

    def test_a_wolf_does_not_take_its_owner_for_alone_and_it_barks(self):
        s, rules, events, g, A = self.taken()
        dog = engine._beasts(s, "dog")[0]
        for k in list(s["guests"]):
            engine._depart(s, s["guests"][k])
        home(s, but=("b1",))
        winter(s, rules, 60, day=2)                                             # one o'clock on a winter night
        cx, cy = s["center"]
        A.update(pos=[cx + 12, cy + 9], task={"kind": "idle", "arg": "", "path": [], "left": 400, "wait": 0}, hunger=5.0)      # out on the meadow, far from every roof and from the fire
        dog["pos"] = [cx + 12, cy + 10]
        w = wolf(s, (16, 9))                                                    # four steps away, hungry
        events = steps(s, rules, 30)
        self.assertEqual([e["bot"] for e in kinds(events, "bitten")], [])       # it does not go for whoever has a dog beside it
        barked = kinds(events, "dog")
        self.assertEqual([(e["what"], e["dog"], e["bot"]) for e in barked], [("barked", "d1", "b1")])       # and the dog barks: once that night
        # without the dog beside it, it would have been bitten
        s2, rules2, _, _, A2 = self.taken()
        for k in list(s2["guests"]):
            engine._depart(s2, s2["guests"][k])
        del s2["beasts"]["d1"]
        home(s2, but=("b1",))
        winter(s2, rules2, 60, day=2)
        A2.update(pos=[cx + 12, cy + 9], task={"kind": "idle", "arg": "", "path": [], "left": 400, "wait": 0}, hunger=5.0)
        wolf(s2, (16, 9))
        got = steps(s2, rules2, 30)
        self.assertTrue(kinds(got, "bitten") or kinds(got, "fled"))

    def test_when_its_owner_dies_it_takes_to_whoever_was_closest(self):
        s, rules, events, g, A = self.taken()
        B = s["bots"]["b2"]
        A["pair"], B["pair"] = "b2", "b1"
        s["gone"]["b1"] = dict(A, died=s["tick"], why="old age")
        del s["bots"]["b1"]
        events = steps(s, rules, 2)
        self.assertEqual([(e["what"], e["bot"]) for e in kinds(events, "dog")], [("stays", "b2")])
        self.assertEqual(engine._beasts(s, "dog")[0]["owner"], "b2")


class Vision(unittest.TestCase):
    def test_a_dream_can_be_sent_once_a_day_and_is_with_the_dreamer_for_a_day(self):
        s, rules = village(7)
        to(s, rules, 120, day=3)
        A = s["bots"]["b1"]
        e = engine.command(s, rules, {"bot": "b1", "vision": "  A bridge of  light over the water.  "})
        self.assertEqual([(x["k"], x["bot"], x["text"]) for x in e], [("vision", "b1", "A bridge of light over the water.")])
        self.assertEqual((A["vision"], s["visioned"]), (["A bridge of light over the water.", s["tick"]], 3))
        him = botlib.pro(A)["him"]
        told = f"Last night {A['name']} had a dream that is still with {him}: “A bridge of light over the water.”"
        self.assertIn(told, minds.situation(s, rules, "b1"))
        self.assertIn(told, society.about(s, rules, "b1"))                      # so it stands before whatever she or he plans next
        self.assertTrue(server.frame(s, rules)["dreamt"])
        self.assertEqual(server.bot_card(s, rules, "b1")["vision"], "A bridge of light over the water.")
        self.assertEqual(engine.command(s, rules, {"bot": "b2", "vision": "Another."}), [])       # one a world day, for the whole town
        steps(s, rules, DAY - 60)
        self.assertNotIn("dreamt", server.frame(s, rules))                      # the next day another one can be sent
        self.assertIn("vision", A)
        steps(s, rules, 61)
        self.assertNotIn("vision", A)                                           # and after a day it has faded
        self.assertNotIn("had a dream", minds.situation(s, rules, "b1"))
        self.assertEqual(len(engine.command(s, rules, {"bot": "b2", "vision": "Another."})), 1)
        kid = s["bots"]["b3"]
        kid["born"] = s["tick"] - 2 * DAY
        s["visioned"] = -1
        self.assertEqual(engine.command(s, rules, {"bot": "b3", "vision": "No."}), [])            # children dream their own dreams
        self.assertEqual(engine.command(s, rules, {"bot": "b2", "vision": "   "}), [])
        old = dict(rules)
        del old["visions"]
        self.assertEqual(engine.command(s, old, {"bot": "b2", "vision": "No."}), [])              # (a world that knows no sent dreams)


class Asked(WithThoughts):
    def test_an_inhabitant_answers_a_question_and_nothing_of_it_reaches_the_world(self):
        town = self.town()
        town.turn(); town.turn()
        s, T = town.state, self.thoughts
        bid = sorted(s["bots"])[0]
        name = s["bots"][bid]["name"]
        T.memory.add(s["tick"], bid, "event", "I finished the store.", 0.8)
        before = (len(self.events(town)), len(T.memory.recent(bid, s["tick"], limit=50)), engine.digest(s), len(T.done))
        j = T.asked(s, RULES, bid, "  What did you build,\n and why? ")
        self.assertEqual((j["bot"], j["name"], j["question"], j["asleep"]), (bid, name, "What did you build, and why?", False))
        got = T.answer(j)
        self.assertEqual((got["text"], got["model"]), ("I am well, thank you. The store is nearly full, and I like that.", "Qwen3-8B"))
        asked = [c["messages"][1]["content"] for c in self.chats() if "A voice that" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)
        him = botlib.pro(s["bots"][bid])["him"]
        self.assertIn(f"A voice that {name} cannot see, friendly and curious, asks {him}: “What did you build, and why?”", asked[0])
        self.assertIn(f"What comes to {name}'s mind: ", asked[0])               # what she or he remembers that bears on it
        self.assertIn("I finished the store.", asked[0])
        self.assertTrue(asked[0].startswith(f"{botlib.called(s['bots'][bid])}, called "))
        after = (len(self.events(town)), len(T.memory.recent(bid, s["tick"], limit=50)), engine.digest(s), len(T.done))
        self.assertEqual(after, before)                                         # no event, no memory, nothing changed, nothing to carry out
        self.assertEqual(T.asked(s, RULES, "b999", "Who are you?"), {})
        self.assertEqual(T.asked(s, RULES, bid, "   "), {})
        s["bots"][bid]["task"] = {"kind": "rest", "arg": "", "path": [], "left": 99, "wait": 0}
        self.assertTrue(T.asked(s, RULES, bid, "Are you awake?")["asleep"])

    def test_the_page_asks_and_is_answered(self):
        town = self.town()
        town.turn()
        live = server.Live(town, pace=0.01, sched=self.sched, thoughts=self.thoughts)
        httpd = server.serve(live, 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        port = httpd.server_address[1]

        def post(path, body):
            req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, json.loads(e.read() or b"{}")
        bid = sorted(town.state["bots"])[0]
        status, got = post("/api/answer", {"bot": bid, "question": "How are you today?"})
        self.assertEqual((status, got["text"]), (200, "I am well, thank you. The store is nearly full, and I like that."))
        self.assertEqual(post("/api/answer", {"bot": "nobody", "question": "Hello?"})[0], 404)
        was = town.state["bots"][bid]["task"]
        town.state["bots"][bid]["task"] = {"kind": "rest", "arg": "", "path": [], "left": 99, "wait": 0}
        status, got = post("/api/answer", {"bot": bid, "question": "Are you awake?"})
        self.assertEqual((status, got["error"]), (409, f"{town.state['bots'][bid]['name']} is asleep. Ask again in the morning."))
        town.state["bots"][bid]["task"] = was          # (the test's own doing, undone: the world knows nothing of it)
        # a dream is sent: it waits for the town's next turn, is carried out and recorded like any other command, and no second one is taken that day
        status, got = post("/api/dream", {"bot": bid, "text": "A bridge of light over the water."})
        self.assertEqual((status, got), (200, {"ok": True}))
        self.assertEqual(post("/api/dream", {"bot": bid, "text": "Another."})[0], 409)
        self.assertEqual(live.extra, [{"bot": bid, "vision": "A bridge of light over the water."}])
        with live.lock:
            extra, live.extra = live.extra, []
            town.apply(town.think() + extra)
        self.assertEqual(town.state["bots"][bid]["vision"][0], "A bridge of light over the water.")
        self.assertEqual([e["text"] for e in self.events(town, "vision")], ["A bridge of light over the water."])
        self.assertEqual(engine.digest(town.record.latest()), engine.digest(town.state))            # the past plays the same: it was a command
        self.assertEqual(post("/api/dream", {"bot": bid, "text": "Another."})[0], 409)
        mem = [m["text"] for m in self.thoughts.memory.recent(bid, town.state["tick"] + 5, kinds=["event"])] or (town.turn() and [m["text"] for m in self.thoughts.memory.recent(bid, town.state["tick"], kinds=["event"])])
        self.assertIn("I had a dream: “A bridge of light over the water.”", mem)

    def test_a_town_that_writes_no_words_cannot_be_asked(self):
        rec, state = record.Record.create(os.path.join(self.dir.name, "silent.db"), 4, RULES)
        self.addCleanup(rec.close)
        town = runner.Town(rec, state, minds.Scripted(4))
        live = server.Live(town, pace=0.01)
        httpd = server.serve(live, 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        req = urllib.request.Request(f"http://127.0.0.1:{httpd.server_address[1]}/api/answer", data=json.dumps({"bot": "b1", "question": "Hello?"}).encode(), headers={"Content-Type": "application/json"}, method="POST")
        with self.assertRaises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(req, timeout=10)
        self.assertEqual(err.exception.code, 409)
        err.exception.close()


class Tale(WithThoughts):
    def by_the_fire(self, state):
        """Half past seven on the evening of the third day: a meeting place stands, and five are still up beside it."""
        state["tick"] = 2 * DAY + society.Thoughts.TALE_AT - 2
        cx, cy = state["center"]
        state["buildings"]["h900"] = {"id": "h900", "kind": "meeting_place", "pos": [cx + 3, cy], "done": True, "progress": 999.0, "by": "b1", "since": 0, "name": "", "touched": 0}
        idle = lambda: {"kind": "idle", "arg": "", "path": [], "left": 300, "wait": 0}
        for i, b in enumerate(state["bots"][k] for k in sorted(state["bots"], key=lambda k: int(k[1:]))):
            b.update(hunger=5.0, energy=90.0, task=idle() if i < 5 else {"kind": "rest", "arg": "", "path": [], "left": 900, "wait": 0}, pos=[cx + 3 + (i % 3) - 1, cy + 1 + i // 3] if i < 5 else [cx - 9, cy - 9])
        state["bots"]["b2"]["born"] = state["tick"] - 3 * DAY              # one of those by the fire is a child
        state["bots"]["b3"]["born"] = state["tick"] - 700 * DAY            # and one is the oldest: the one who tells

    def test_in_the_evening_the_oldest_by_the_fire_tells_a_day_of_the_towns_past(self):
        self.fake.lean = {"idle": 900}
        town = self.town(arrange=self.by_the_fire)
        s, rec = town.state, town.record
        with rec.lock:
            rec.db.execute("INSERT INTO events (tick, kind, bot, data) VALUES (?, 'chronicle', '', ?)", (DAY - 1, json.dumps({"t": DAY - 1, "k": "chronicle", "day": 0, "text": "A store was marked out near the middle, and the neighbours talked a great deal."})))
            rec.db.commit()
        events = []
        for _ in range(30):
            events += town.turn()
        told = [e for e in kinds(events, "say") if e.get("topic") == "a story by the fire"]
        self.assertEqual(len(told), 1)                                          # one story, once that evening
        e = told[0]
        self.assertEqual((e["bot"], e["to"], e["text"]), ("b3", "all", "I remember that day well. A store was marked out near the middle, and the neighbours talked a great deal."))
        asked = [c["messages"][1]["content"] for c in self.chats() if "tells them of a day from the town's past" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)
        name = s["bots"]["b3"]["name"]
        self.assertIn("What the chronicle says of that day (day 1): “A store was marked out near the middle, and the neighbours talked a great deal.”", asked[0])
        self.assertIn(f"{name} sits by the fire with ", asked[0])
        heard = {k: [m for m in self.thoughts.memory.recent(k, s["tick"], kinds=["event"]) if m["text"].startswith(f"By the fire {name} told of day 1: ")] for k in ("b1", "b2", "b4", "b3", "b7")}
        self.assertEqual({k: len(v) for k, v in heard.items()}, {"b1": 1, "b2": 1, "b4": 1, "b3": 0, "b7": 0})       # whoever sat there remembers it; not the teller, not whoever slept
        self.assertGreater(heard["b2"][0]["weight"], heard["b1"][0]["weight"])  # a child most of all
        for _ in range(60):
            events += town.turn()
        self.assertEqual(len([e for e in kinds(events, "say") if e.get("topic") == "a story by the fire"]), 1)
        cards = [c for c in story.cards(rec, rec.first_tick(), s["tick"]) if c["kind"] == "tale"]
        self.assertEqual([(c["bot"], c["text"], c["t"]) for c in cards], [("b3", e["text"], e["t"])])       # the story tells it as a card of its own

    def test_a_story_that_runs_long_ends_at_a_full_stop(self):
        long = "I remember when the field was finished and the mark for the store was set. I found the crag to the south and called it Stone Spire, and I built the meeting place we call the Hearth. Zusa built the store there and named it after the first stone she ever carried home."
        self.assertEqual(society.within(long, 240), "I remember when the field was finished and the mark for the store was set. I found the crag to the south and called it Stone Spire, and I built the meeting place we call the Hearth.")
        self.assertEqual(society.within("Short. And sweet.", 240), "Short. And sweet.")
        self.assertEqual(society.within("One sentence that is far too long for the room there is " * 6, 240), "")

    def test_no_story_without_a_chronicle_or_with_too_few_by_the_fire(self):
        self.fake.lean = {"idle": 900}
        town = self.town(arrange=self.by_the_fire)                             # (nothing has been chronicled yet)
        events = []
        for _ in range(30):
            events += town.turn()
        self.assertFalse([e for e in kinds(events, "say") if e.get("topic") == "a story by the fire"])


class Words(WithThoughts):
    def test_whoever_the_dog_takes_to_names_it_in_words_of_its_own(self):
        town = self.town()
        town.turn()
        s, T = town.state, self.thoughts
        s.setdefault("beasts", {})["d1"] = {"id": "d1", "kind": "dog", "pos": list(s["bots"]["b1"]["pos"]), "owner": "b1", "name": "", "since": s["tick"]}
        T._look(s, RULES, [{"t": s["tick"], "k": "dog", "what": "stays", "bot": "b1", "dog": "d1", "name": ""}])
        T._work_through()
        named = [c for c in T.done if c.get("dog")]
        self.assertEqual([(c["bot"], c["name"], c["dog"]) for c in named], [("b1", "Bramble", "d1")])
        asked = [c["messages"][1]["content"] for c in self.chats() if "A dog came to the town with the trader" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)
        self.assertIn("A dog that came with the trader has taken to me, and stays.", [m["text"] for m in T.memory.recent("b1", s["tick"], kinds=["event"])])


class Before(unittest.TestCase):
    def test_a_world_from_before_gets_bynames_a_dog_and_sent_dreams_from_now_on(self):
        with tempfile.TemporaryDirectory() as d:
            old = still(RULES)
            for k in ("titles", "dog", "visions"):
                del old[k]
            rec, state = record.Record.create(os.path.join(d, "old.db"), 4, old)
            try:
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '21')")
                self.assertEqual(engine.command(state, rec.rules(), {"bot": "b1", "vision": "No."}), [])
                self.assertTrue(rec.engine_changed(host.RULES))
                rules = rec.rules()
                self.assertEqual([(k, rules[k] == RULES[k], rules["since"][k]) for k in ("titles", "dog", "visions")], [(k, True, rec.last_tick()) for k in ("titles", "dog", "visions")])
            finally:
                rec.close()


if __name__ == "__main__":
    unittest.main()
