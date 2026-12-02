"""Thoughts and memory: what the chat model adds, against the stand-in Tiiny."""
import collections
import json, os, tempfile, threading, time, unittest
from pathlib import Path
from town import bots as botlib
from town import engine, memory, minds, record, runner, scheduler, server, society, tiiny
from tests.fake_tiiny import CHAT, DECISION, EMBED, FakeTiiny, vector
from tests.test_minds import Base, Clock, RULES

ALL = ("decision", "chat", "embedding")


class WithThoughts(Base):
    running = (DECISION, CHAT, EMBED)

    def setUp(self):
        super().setUp()
        self.sched = scheduler.Scheduler(self.dev, roles=ALL, clock=self.clock)

    def town(self, seed=4, name="w.db", sync=True, arrange=None):
        rec, state = record.Record.create(os.path.join(self.dir.name, name), seed, RULES)
        self.addCleanup(rec.close)
        if arrange:
            arrange(state)
            rec._snapshot(state)
        self.thoughts = society.Thoughts(self.sched, rec, seed=seed, sync=sync)
        self.addCleanup(self.thoughts.stop)
        return runner.Town(rec, state, minds.OnTiiny(self.sched, seed=seed, thoughts=self.thoughts))

    def events(self, town, *kinds):
        return town.record.events(0, 10 ** 9, kinds=list(kinds))

    def chats(self):
        return [r["body"] for r in self.fake.asked("/v1/chat/completions")]


class Thinking(WithThoughts):
    def test_a_plan_in_the_morning_is_what_the_bot_has_in_mind(self):
        town = self.town()
        town.turn()
        town.turn()
        plan = "Today I fetch stone, so that we can build a store."                         # one sentence: what it sets out to do
        self.assertTrue(all(b["goal"] == plan for b in town.state["bots"].values()), [b["goal"] for b in town.state["bots"].values()])
        self.assertEqual(len(self.events(town, "plan")), 10)
        asked = [c for c in self.chats() if "set out to do today" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 10)
        self.assertTrue(all(r["body"]["app_id"] == "Tiiny People" for r in self.fake.asked("/v1/embeddings")))     # memories too: unnamed work would look like another app's
        self.assertTrue(self.fake.asked("/v1/embeddings"))
        self.assertTrue(all(c["app_id"] == "Tiiny People" and c["model"] == CHAT and c["messages"][0]["content"] == society.SYSTEM.format(town=town.state["name"])
                            and c["chat_template_kwargs"] == {"enable_thinking": False} for c in asked))
        names = {b["name"] for b in town.state["bots"].values()}
        self.assertEqual({c["messages"][1]["content"].split()[0].rstrip(",") for c in asked}, names)
        told = asked[0]["messages"][1]["content"]
        self.assertIn("What " + told.split()[0].rstrip(",") + " could do today: ", told)        # a plan is chosen from what can be done
        self.assertIn("get food: ", told)
        me = next(b for b in town.state["bots"].values() if b["name"] == told.split()[0].rstrip(","))
        self.assertIn(f"{botlib.pro(me)['He']} {botlib.speech(me)}.", told)                  # and said in her or his own manner
        self.assertTrue(told.startswith(f"{me['name']} ({me['sex']}), called "))             # the writer is told who is a she and who a he
        self.assertIn(f"One sentence in {botlib.pro(me)['his']} own words and manner", told)
        others = told.split("The others in the town: ")[1].split(".")[0]
        self.assertEqual(sorted(others.replace(" and ", ", ").split(", ")), sorted(botlib.called(b) for b in town.state["bots"].values() if b is not me))
        for sex in botlib.SEXES:                                                             # no sentence about its nature that it could say again
            self.assertNotIn(botlib.fill(botlib.WORDS["curious"][1], {"sex": sex}), " ".join(c["messages"][1]["content"] for c in asked))
        bid = sorted(town.state["bots"])[0]
        self.assertEqual([m["kind"] for m in self.thoughts.memory.recent(bid, town.state["tick"])], ["plan"])
        for _ in range(40):
            town.turn()
        self.assertEqual(len(self.events(town, "plan")), 10)                               # one a day
        said = [r["body"]["state"] for r in self.fake.asked("/v1/systemone")][-1]
        self.assertIn("has in mind: Today I fetch stone", said)                             # and from then on the decision model reads it

    def test_a_model_that_writes_is_told_who_lives_there_and_what_the_town_could_use(self):
        town = self.town()
        town.turn()
        asked = [c["messages"][1]["content"] for c in self.chats() if "set out to do today" in c["messages"][1]["content"]][0]
        names = [b["name"] for b in town.state["bots"].values()]
        me = asked.split()[0].rstrip(",")
        self.assertTrue(all(n in asked for n in names))
        self.assertIn("The others in the town: ", asked)
        self.assertNotIn(me, asked.split("The others in the town: ")[1].split(".")[0])
        self.assertIn("The town could still use: shelters (12 wood each), a store (10 wood and 6 stone)", asked)
        chosen = self.fake.asked("/v1/systemone")[0]["body"]["state"]
        self.assertNotIn("The others in the town", chosen)                 # the model that only chooses gets the short version
        self.assertEqual(self.chats()[0]["temperature"], 0.8)
        s = town.state
        for k in ("shelter", "field"):
            for i in range(5):
                s["buildings"][f"h9{k[0]}{i}"] = {"id": f"h9{k[0]}{i}", "kind": k, "pos": [i, 0], "done": True, "progress": 1.0, "by": "b1", "since": 0, "name": ""}
        self.assertNotIn("shelters (", minds.could_use(s, RULES))
        self.assertIn("a store (10 wood and 6 stone)", minds.could_use(s, RULES))

    def test_they_do_not_say_the_same_thing_twice(self):
        self.fake.lean = {"company": 500}
        town = self.town()
        town.rules["talk_again"] = 0
        for _ in range(140):
            town.turn()
        scenes = [c["messages"][1]["content"] for c in self.chats() if "Write what the two say as a script" in c["messages"][1]["content"]]
        lines = [(e["bot"], e["to"], e["text"]) for e in self.events(town, "say")]
        self.assertEqual(len(lines), len(set(lines)))                      # this model has only one thing to say: the second time they stay silent
        greets = self.events(town, "greet")
        pairs = [(e["a"], e["b"]) for e in greets]
        self.assertGreater(len(pairs), len(set(pairs)))                    # though some did meet twice
        opened = [e for e in self.events(town, "say") if e.get("topic")]
        self.assertGreater(len(scenes), len(opened))                       # a talk whose first line was an old one was asked for once more, about something else
        self.assertFalse([s for s in scenes if "not to be said" in s])     # and no list of what not to say: a small model says exactly that (seen on the device)
        self.assertTrue(society.same("Good morning, Olami. Let’s work together on the meeting place.", "Good morning Olami, let’s work together on the meeting place!"))
        self.assertFalse(society.same("Good morning, Olami. Let’s work together on the meeting place.", "How is the shelter coming along?"))

    def test_after_finishing_a_building_it_plans_anew(self):
        town = self.town()
        s = town.state
        a = sorted(s["bots"])[0]
        town.turn()
        town.turn()
        old = s["bots"][a]["goal"]
        self.assertTrue(old)
        s["buildings"]["h900"] = {"id": "h900", "kind": "field", "pos": list(s["bots"][a]["pos"]), "done": False, "progress": 479.0, "by": a, "since": 0, "name": "", "need": {}}
        s["bots"][a]["task"] = {"kind": "help", "arg": "h900", "path": [], "left": 1, "wait": 0}
        town.record._snapshot(s)
        self.fake.say = "Now I want to fish by the lake, because the store is empty."
        for _ in range(4):
            town.turn()
        self.assertEqual(s["bots"][a]["goal"], "Now I want to fish by the lake, because the store is empty.")
        asked = [c["messages"][1]["content"] for c in self.chats() if "has just finished the field" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)
        self.assertIn(f"had this in mind: “{old}” That was then.", asked[0])
        self.assertIn(f"Something new, not what {botlib.pro(s['bots'][a])['he']} had in mind before.", asked[0])
        self.assertNotIn("has in mind:", asked[0])

    def test_two_bots_meet_stop_and_speak(self):
        self.fake.lean = {"company": 500}
        town = self.town()
        s = town.state
        a = b = None
        for _ in range(140):
            town.turn()
            greets = self.events(town, "greet")
            if greets:
                a, b = greets[0]["a"], greets[0]["b"]
                if [e for e in self.events(town, "meet") if {e["a"], e["b"]} == {a, b}]:
                    break
        A, B = s["bots"][a]["name"], s["bots"][b]["name"]
        says = [e for e in self.events(town, "say") if {e["bot"], e["to"]} == {a, b}]
        self.assertEqual((says[0]["bot"], says[0]["to"]), (a, b))
        self.assertEqual(says[0]["text"], "Good morning! Shall we build something together?")      # two sentences, no more
        self.assertEqual((says[1]["bot"], says[1]["text"]), (b, "Yes, let us do that. The town needs a store."))   # the quotation marks are gone
        self.assertEqual(says[0]["model"], "Qwen3-8B")                                             # kept with the model that wrote it
        # one speaks, then the other: the answer comes when the first line has been heard, and they stay together until the last
        gaps = [(y["t"] - x["t"], engine.line_time(x["text"])) for x, y in zip(says, says[1:])]
        self.assertTrue(all(gap >= need for gap, need in gaps), gaps)
        meet = [e for e in self.events(town, "meet") if {e["a"], e["b"]} == {a, b}][0]
        self.assertGreaterEqual(meet["t"], says[-1]["t"] + engine.line_time(says[-1]["text"]))
        self.assertEqual(len(says), 3)                                                             # the stage direction in between was nobody's line
        self.assertEqual((says[2]["bot"], says[2]["text"]), (a, "Until later, then."))
        self.assertTrue(says[0]["topic"] and "topic" not in says[1])                               # the first line says what the talk is about
        mem_a = self.thoughts.memory.recent(a, s["tick"], kinds=["talk"], about=b)
        mem_b = self.thoughts.memory.recent(b, s["tick"], kinds=["talk"], about=a)
        gist = f"We talked ({says[0]['topic']}). They agreed to build a store together."
        self.assertEqual((mem_a[-1]["text"], mem_b[-1]["text"]), (gist, gist))                     # what came of it is what the two remember, not every word
        scene = [c["messages"][1]["content"] for c in self.chats() if f"{A} walks up to {B}." in c["messages"][1]["content"]][0]
        self.assertTrue(scene.startswith(f"{botlib.called(s['bots'][a])}, called ") and f"to {A}, {B} is a stranger" in scene and f"{botlib.called(s['bots'][b])}, called " in scene, scene[:400])
        self.assertIn(f"{botlib.pro(s['bots'][a])['He']} {botlib.speech(s['bots'][a])}.", scene)       # each in her or his own manner
        self.assertNotIn(s["bots"][a]["goal"], scene.split("walks up to")[0])                      # its plan is not among what it is handed to recite
        weighed = [e for e in self.events(town, "bond") if {e["bot"], e["other"]} == {a, b}]
        self.assertEqual([(e["by"], e["why"]) for e in weighed], [(0.0, "They agreed to build a store together.")])     # what the talk did to the two
        self.assertGreaterEqual(weighed[0]["t"], says[-1]["t"])
        judged = [r["body"] for r in self.fake.asked("/v1/systemone") if "How did this talk leave" in json.dumps(r["body"]["questions"])]
        self.assertIn(f"{A}: Good morning! Shall we build something together?", judged[0]["state"])

    def test_the_one_spoken_to_stays_and_listens(self):
        rec, state = record.Record.create(os.path.join(self.dir.name, "p.db"), 4, RULES)
        self.addCleanup(rec.close)
        a, b = sorted(state["bots"])[:2]
        state["bots"][b]["pos"] = [state["bots"][a]["pos"][0] + 1, state["bots"][a]["pos"][1]]
        engine.command(state, RULES, {"bot": a, "intent": f"talk:{b}"})
        engine.command(state, RULES, {"bot": b, "intent": "explore"})
        events = engine.step(state, RULES)
        self.assertEqual([(e["a"], e["b"]) for e in events if e["k"] == "greet"], [(a, b)])
        self.assertEqual(state["bots"][b]["pause"], RULES["talk_time"] - 1)                # for as long as the other talks
        self.assertEqual(engine.options(state, RULES, b), [])
        where = list(state["bots"][b]["pos"])
        met = []
        for _ in range(RULES["talk_time"] - 1):
            met += [e for e in engine.step(state, RULES) if e["k"] == "meet"]
            self.assertEqual(state["bots"][b]["pos"], where)
        self.assertEqual(len(met), 1)
        for _ in range(8):
            engine.step(state, RULES)
        self.assertNotEqual(state["bots"][b]["pos"], where)                                # and then goes its way
        # someone who has lain down to sleep isn't talked to
        c, d = sorted(state["bots"])[2:4]
        state["bots"][d]["pos"] = list(state["bots"][c]["pos"])
        engine.command(state, RULES, {"bot": c, "intent": f"talk:{d}"})
        state["bots"][d]["task"] = {"kind": "rest", "arg": "", "path": [], "left": 30, "wait": 0}
        out = []
        for _ in range(3):
            out += engine.step(state, RULES)
        self.assertFalse([e for e in out if e["k"] in ("greet", "meet") and e.get("a") == c])
        self.assertTrue([e for e in out if e["k"] == "done" and e["bot"] == c and e.get("missed")])

    def test_everyone_is_introduced_in_a_sentence(self):
        town = self.town()
        for _ in range(8):
            town.turn()
        bios = self.events(town, "bio")
        self.assertEqual(sorted(e["bot"] for e in bios), sorted(town.state["bots"]))             # each of them once
        for b in town.state["bots"].values():           # told of her as “she” and of him as “he”
            self.assertEqual(b["bio"], f"{b['name']} is a careful little creature who hums while {b['sex']} works and never passes a puddle without a second look.")
        self.assertEqual(bios[0]["model"], "Qwen3-8B")
        asked = [c["messages"] for c in self.chats() if "Introduce" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 10)
        self.assertEqual(asked[0][0]["content"], society.TELLER.format(town=town.state["name"]))  # told by the chronicler, not by the bot itself, and of the town by its own name
        bot = town.state["bots"][sorted(town.state["bots"])[0]]
        text = next(m[1]["content"] for m in asked if m[1]["content"].startswith(bot["name"]))
        self.assertIn(bot["quirk"], text)
        for _ in range(6):
            town.turn()
        self.assertEqual(len(self.events(town, "bio")), 10)

    def test_a_founder_says_what_it_is_laying_out(self):
        def arrange(state):
            for b in state["bots"].values():
                b["pack"] = {"wood": 6}
        self.fake.lean = {"build": 9000}
        town = self.town(arrange=arrange)
        for _ in range(60):
            town.turn()
            if [e for e in self.events(town, "say") if not e["to"]]:
                break
        site = self.events(town, "site")[0]
        said = [e for e in self.events(town, "say") if e["bot"] == site["bot"] and not e["to"]]
        self.assertEqual(said[0]["text"], "Here our store will stand, close to everyone.")
        self.assertLessEqual(said[0]["t"] - site["t"], 3)
        asked = [c["messages"][1]["content"] for c in self.chats() if "marked out the place" in c["messages"][1]["content"]]
        self.assertIn(f"has just marked out the place where a {site['kind'].replace('_', ' ')} will stand", asked[0])
        self.assertIn("I marked out the place for a", " ".join(m["text"] for m in self.thoughts.memory.recent(site["bot"], town.state["tick"], kinds=["event"])))

    def test_at_midnight_the_day_is_told(self):
        def arrange(state):
            for b in state["bots"].values():
                b["pack"] = {"wood": 6}
        self.fake.lean = {"build": 9000}
        town = self.town(arrange=arrange)
        for _ in range(40):
            town.turn()
            if self.events(town, "site"):
                break
        site = self.events(town, "site")[0]
        town.state["tick"] = RULES["day"] - 2
        town.record._snapshot(town.state)
        for _ in range(5):
            town.turn()
        told = self.events(town, "chronicle")
        self.assertEqual([(e["day"], e["model"]) for e in told], [(0, "Qwen3-8B")])
        self.assertTrue(told[0]["text"].startswith("It was a busy day in the town."))
        asked = [c["messages"] for c in self.chats() if "Tell the story of this day" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)
        name = town.state["bots"][site["bot"]]["name"]
        self.assertIn(f"- {name} marked out the place for a {site['kind'].replace('_', ' ')}.", asked[0][1]["content"])
        self.assertIn("Day 1 in the town of", asked[0][1]["content"])
        for _ in range(5):
            town.turn()
        self.assertEqual(len(self.events(town, "chronicle")), 1)

    def test_what_is_still_to_be_said_stays_unsaid_once_the_two_have_parted(self):
        town = self.town()
        s = town.state
        a, b = sorted(s["bots"])[:2]
        s["bots"][b]["pos"] = [s["bots"][a]["pos"][0] + 1, s["bots"][a]["pos"][1]]
        t = self.thoughts
        for n, (who, to) in enumerate(((a, b), (b, a), (a, b))):
            t.done.append({"bot": who, "say": f"Line number {n} of this talk.", "to": to, "_talk": 7, "_n": n})
        self.assertEqual(t.speaking_next(), [a, b])
        first = t.collect(s)
        self.assertEqual([c["say"] for c in first], ["Line number 0 of this talk."])            # one at a time
        self.assertNotIn("_talk", first[0])
        self.assertEqual(t.collect(s), [])                                                      # the answer waits until the line has been heard
        s["tick"] += engine.line_time("Line number 0 of this talk.")
        self.assertEqual([c["bot"] for c in t.collect(s)], [b])
        s["bots"][b]["pos"] = [s["bots"][a]["pos"][0] + 9, s["bots"][a]["pos"][1]]              # they part
        s["tick"] += 10
        self.assertEqual(t.collect(s), [])
        self.assertEqual((list(t.done), t.speaking_next()), ([], []))

    def test_two_stay_together_while_their_words_are_on_the_way(self):
        town = self.town()
        s, t = town.state, self.thoughts
        a, b = sorted(s["bots"])[:2]
        for x in s["bots"].values():
            x["task"] = None
        s["bots"][b]["pos"] = [s["bots"][a]["pos"][0] + 1, s["bots"][a]["pos"][1]]
        engine.command(s, RULES, {"bot": a, "intent": f"talk:{b}"})
        engine.step(s, RULES)
        self.assertTrue(s["bots"][a]["task"]["met"])
        t.open_talks[5] = {"a": a, "b": b, "t": s["tick"], "written": False}          # a model that takes its time over the first line
        told = 0
        for _ in range(RULES["talk_time"] + 20):                                        # far longer than a talk without words would last
            for cmd in t.collect(s):
                told += 1
                self.assertEqual(cmd, {"bot": a, "wait": b})
                self.assertEqual(engine.command(s, RULES, cmd), [])                     # it is no event: nothing to tell
            engine.step(s, RULES)
        self.assertEqual((s["bots"][a]["task"]["kind"], bool(s["bots"][b]["pause"])), ("talk", True))      # still standing together
        self.assertTrue(3 <= told <= (RULES["talk_time"] + 20) // (engine.WAIT - 3) + 1, told)             # told now and then, not every minute
        t.done.append({"bot": a, "say": "Here it is at last.", "to": b, "_talk": 5, "_n": 0})
        t.open_talks[5]["written"] = True
        out = t.collect(s)
        self.assertEqual([c.get("say") or "wait" for c in out], ["Here it is at last."])                    # said, and nothing more to wait for
        self.assertEqual(t.open_talks, {})
        # they don't wait for ever, and not for someone who has walked away
        t.open_talks[6] = {"a": a, "b": b, "t": s["tick"] - t.STAY - 1, "written": False}
        self.assertEqual((t.collect(s), t.open_talks), ([], {}))
        t.open_talks[7] = {"a": a, "b": b, "t": s["tick"], "written": False}
        s["bots"][b]["pos"] = [s["bots"][a]["pos"][0] + 9, s["bots"][a]["pos"][1]]
        self.assertEqual((t.collect(s), t.open_talks), ([], {}))
        # and to wait means nothing outside a talk
        c = sorted(s["bots"])[2]
        s["bots"][c]["task"] = None
        engine.command(s, RULES, {"bot": c, "wait": a})
        self.assertEqual((s["bots"][c]["task"], s["bots"][a].get("pause", 0) <= s["bots"][a].get("pause", 0)), (None, True))

    def test_a_line_is_only_what_was_said(self):
        t = society.tidy
        # a greeting, a yes, a name called keep their first word (they once lost it: "Hello, Lusa." came out as "Lusa.")
        for line in ("Hello, Brubas. I like the sound of the water too.", "Yes, I will come.", "Rokko, I have berries for you.", "Hi, Dobsa! Want to fish?"):
            self.assertEqual(t(line), line)
        self.assertEqual(t('Asafi says, "Good morning."'), "Good morning.")
        self.assertEqual(t("Asafi: Good morning, Miro."), "Good morning, Miro.")
        self.assertEqual(t('Then Eliwen smiles and says, "I understand."'), "I understand.")                       # seen on the device, like the next two
        self.assertEqual(t('Dobko says, "You did not finish it. The shelter is still not done." Dobko adds, "We need more wood and stone to complete it."'),
                         "You did not finish it. The shelter is still not done.")
        self.assertEqual(t('Fayra says, "Good night, Zuli. I carry some food, but not much else." Fayra adds, "Let me share this with you, if you\'re hungry."'),
                         "Good night, Zuli. I carry some food, but not much else.")
        self.assertEqual(t('"Yes," says Wimko, "let us go."'), "Yes, let us go.")
        self.assertEqual(t('Pimbas says "no" often. It is calm.', spoken=False), 'Pimbas says "no" often. It is calm.')    # a storyteller's sentence is left alone
        self.assertEqual(t("I brought some wood for the meeting place. Faymi said: “I do not need your help.”"), "I brought some wood for the meeting place.")
        self.assertEqual(t("*smiles* I understand. (nods) Come with me."), "I understand. Come with me.")
        self.assertEqual(t('I said, "let us build", but nobody came.'), 'I said, "let us build", but nobody came.')  # its own tale stays
        self.assertEqual(t('Koren said, "come with me", and I went.'), 'Koren said, "come with me", and I went.')    # and what it tells of another
        self.assertEqual(t("Asafi says, Good morning."), "Good morning.")
        self.assertEqual(t("I have some wood. Would you like to help build the"), "I have some wood.")              # cut off by the model's limit
        # what a creature does is not what it says
        a = society.aloud
        self.assertEqual(a("Wimko tilts its head, then moves on. It does not ask about the meeting place.", "Wimko"), "")
        self.assertEqual(a("Then Pimbas walks away, leaving the food on the table.", "Pimbas"), "")
        self.assertEqual(a("Koren taps the ground with a stick. I thought you'd be busy, but I needed help.", "Koren"), "I thought you'd be busy, but I needed help.")
        self.assertEqual(a("Good morning, Dobsa. I'm Rokro.", "Rokro"), "Good morning, Dobsa. I'm Rokro.")
        self.assertEqual(a("Rokro is my name. What is yours?", "Rokro"), "Rokro is my name. What is yours?")
        self.assertEqual(a("Wimko, come here!", "Dobsa"), "Wimko, come here!")
        # a sentence that was cut off ends where it can
        self.assertEqual(society.whole("Rokro is a cheerful adult who is always ready to share a meal with anyone who stops by, and remembers every face but never the na"),
                         "Rokro is a cheerful adult who is always ready to share a meal with anyone who stops by.")
        self.assertEqual(society.whole("Dobsa is a quiet creature that lives by its own"), "Dobsa is a quiet creature that lives by its own…")
        self.assertEqual(society.whole("Pimbas is calm."), "Pimbas is calm.")
        # a building's name out of a sentence that tells of it (seen on the device: "The new shelter is called the Safe Nest.")
        for said, name in (("The new shelter is called the Safe Nest.", "The Safe Nest"), ("The First Rest.", "The First Rest"), ('I call it "Stone House".', "Stone House"), ("Deep Glimmer Well", "Deep Glimmer Well")):
            self.assertEqual(engine.clean_name(society.named(said)), name)
        # a custom the town has, said again or made longer, is no new custom
        old = "We share the best view of each hill with the one who climbs it last."
        self.assertTrue(society.echoes("We take turns sharing the best view of each hill with the one who climbs it last, and also with those who worked hardest", old))
        self.assertTrue(society.echoes(old, old))
        self.assertFalse(society.echoes("We take turns gathering food so no one is ever left hungry.", old))

    left = {"left": {"closer": 0.2, "same": 0.6, "apart": 0.2}, "row": {"yes": 0.1, "no": 0.9}, "warm": {"yes": 0.1, "no": 0.9}}      # how the talks of these tests are weighed

    def scene(self, town, a, b, answers, topic="small talk", cands=None, third=""):
        """Have a talk written by a model that answers with `answers`, one after the other. Returns (what was said
        as [(bot, words)], what the model was asked each time)."""
        s, t = town.state, self.thoughts
        A, B = s["bots"][a]["name"], s["bots"][b]["name"]
        asked = []

        def chat(system, user, tokens=60, thinking=False, purpose="", bot="", on_text=None):
            asked.append(user)
            text = answers.pop(0).format(A=A, B=B) if answers else ""
            if on_text:
                for piece in text.split(" "):          # piece by piece, as it is written
                    on_text(piece + " ")
            return text
        self.sched.chat = chat
        self.judged = getattr(self, "judged", [])
        self.sched.decide = lambda state, questions, timeout=60, purpose="", bot="": (self.judged.append(questions), dict(self.left))[1]
        t.done.clear()
        key = next(t.talk_ids)
        t._think_talk({"kind": "talk", "tick": s["tick"], "key": key, "a": a, "b": b, "A": A, "B": B, "topic": topic, "told": "Nothing in particular.", "lines": 3,
                       "cands": cands or [(1, "small talk", "Nothing in particular.", 2), (1, "the weather", "They talk about the weather.", 2)], "scene": "…", "third": third,
                       "how_a": "", "how_b": "", "rel_ab": "a stranger", "rel_ba": "a stranger", "plan_a": s["bots"][a].get("goal", ""), "plan_b": s["bots"][b].get("goal", "")})
        return [(c["bot"], c["say"]) for c in t.done if "say" in c], asked

    def test_only_what_is_said_makes_a_line_of_a_talk(self):
        town = self.town()
        a, b = sorted(town.state["bots"])[:2]
        # what someone does is nobody's line; a heading, a list sign and bold letters are only a way of writing
        said, asked = self.scene(town, a, b, ["Here is their talk:\n**{A}:** Good morning. Shall we fish today?\n{B} hums a soft tune and looks at the water.\n"
                                              "- {B}: *smiles* If the water is calm, yes.\n{A}: {A} nods and walks off.\nSo: They will fish together if the water is calm."])
        self.assertEqual(said, [(a, "Good morning. Shall we fish today?"), (b, "If the water is calm, yes.")])
        self.assertEqual(len(asked), 1)
        bond = [c for c in self.thoughts.done if "bond" in c]
        self.assertEqual([(c["bot"], c["bond"], c["by"], c["why"], c["_n"]) for c in bond], [(a, b, 0.0, "They will fish together if the water is calm.", 2)])
        # a talk that doesn't begin with whoever came over isn't theirs; nobody speaks twice in a row
        said, _ = self.scene(town, a, b, ["{B}: You again.\n{A}: Me again.", "{A}: The reeds are high this year.\n{A}: Higher than ever.\n{B}: So they are, I waded through them."])
        self.assertEqual(said, [(a, "The reeds are high this year."), (b, "So they are, I waded through them.")])
        # a model that writes no script at all: they stand together without words
        said, asked = self.scene(town, a, b, ["I am sorry, I cannot write that.", "Nothing."])
        self.assertEqual((said, len(asked)), ([], 2))

    def test_an_old_line_ends_a_talk_and_an_old_opening_is_asked_for_anew(self):
        town = self.town()
        a, b, c = sorted(town.state["bots"])[:3]
        first = "{A}: The berries by the water are ripe at last.\n{B}: Then I know where I am going this morning."
        said, _ = self.scene(town, a, b, [first])
        self.assertEqual(len(said), 2)
        # the same opening again, to someone else: asked once more, about something else
        said, asked = self.scene(town, a, c, [first, "{A}: Did the rain keep you awake as well?\n{B}: Not a wink of sleep, no."])
        self.assertEqual(said, [(a, "Did the rain keep you awake as well?"), (c, "Not a wink of sleep, no.")])
        self.assertEqual(len(asked), 2)
        self.assertIn("They talk about the weather.", asked[1])                           # another subject than the first time
        # an answer that only repeats what it was told ends the talk there (seen on the device)
        said, _ = self.scene(town, b, c, ["{A}: I have food. Let’s find more berries together.\n{B}: I have food. Let’s find more berries together.\n{A}: Good."])
        self.assertEqual(said, [(b, "I have food. Let’s find more berries together.")])
        # and nobody passes on as its own what it was told this morning (seen on the device, too)
        said, asked = self.scene(town, c, a, ["{A}: I have food. Let’s find more berries together.", "{A}: I have food. Let’s find more berries together."])
        self.assertEqual((said, len(asked)), ([], 2))
        # a short word of thanks may be said to everyone
        self.assertEqual(self.scene(town, a, b, ["{A}: Thank you.\n{B}: Gladly."])[0][0], (a, "Thank you."))
        self.assertEqual(self.scene(town, a, c, ["{A}: Thank you.\n{B}: Any time."])[0][0], (a, "Thank you."))

    def test_worn_phrases_and_recited_plans_are_not_said(self):
        town = self.town()
        s, t = town.state, self.thoughts
        a, b, c = sorted(s["bots"])[:3]
        # a run of four words used twice already isn't said a third time ("I cannot sit still" came sixteen times in a real town)
        t._heard(a, b, "I cannot sit still when there is wood to cut.")
        t._heard(a, c, "You know me, I cannot sit still for long.")
        self.assertEqual(t._fit(a, b, "Come along, I cannot sit still today."), "worn")
        self.assertEqual(t._fit(c, b, "Come along, I cannot sit still today."), "")          # someone else may say it
        self.assertEqual(t._fit(a, b, "Come along, the fish are biting today."), "")
        # reciting one's plan is no talk
        s["bots"][a]["goal"] = "Today I fetch stone from the grey rocks, so that we can build a store."
        said, asked = self.scene(town, a, b, ["{A}: Today I fetch stone from the grey rocks, so that we can build a store.\n{B}: Good.", "{A}: My back aches already.\n{B}: Then sit down a while."])
        self.assertEqual(said[0], (a, "My back aches already."))
        self.assertNotIn("not to be said", " ".join(asked))          # and no list of what not to say is handed over: a small model says exactly that (seen on the device)
        # a line that means what an earlier one meant is the same line again, however it is put
        vecs = {"The store is nearly empty, we should fill it.": [1, 0, 0, 0], "We ought to fill the store, it is all but empty.": [0.98, 0.1, 0, 0], "Have you seen the heron by the reeds?": [0, 1, 0, 0]}
        self.sched.embed = lambda texts, purpose="", bot="": [vecs.get(x) for x in texts]
        t._heard(b, a, "The store is nearly empty, we should fill it.", vecs["The store is nearly empty, we should fill it."])
        self.assertEqual(t._fit(b, c, "We ought to fill the store, it is all but empty."), "alike")
        self.assertEqual(t._fit(b, c, "Have you seen the heron by the reeds?"), "")
        # what the whole town keeps saying, nobody says again
        for word, x in zip(("Come", "Quick", "Listen", "Friends", "Well", "Now", "Hear"), sorted(s["bots"])[:7]):
            t._heard(x, None, f"{word}, let us build the shelter together now.")
        self.assertEqual(t.worn.most(3), ["let us build the shelter together now"])           # as long as it is worn
        self.assertEqual(t._fit(sorted(s["bots"])[8], None, "Friends! Let us build the shelter together."), "worn")
        # a model that doesn't stop: a talk of three lines may run to four, no further
        said, _ = self.scene(town, b, c, ["{A}: One.\n{B}: Two.\n{A}: Three.\n{B}: Four.\n{A}: Five.\n{B}: Six.\n{A}: Seven.\nSo: They counted."])
        self.assertEqual(len(said), 4)

    def test_a_talk_leaves_two_closer_or_further_apart(self):
        town = self.town()
        s, t = town.state, self.thoughts
        a, b = sorted(s["bots"])[:2]
        A, B = s["bots"][a], s["bots"][b]
        for x, y in ((A, B), (B, A)):
            x["bonds"][y["id"]] = {"k": 0.6, "l": 0.5}
        for x in s["bots"].values():
            x.update(task=None, pos=[0, 0])
        A["pos"], B["pos"] = list(s["center"]), [s["center"][0] + 1, s["center"][1]]
        engine.command(s, RULES, {"bot": a, "intent": f"talk:{b}"})
        engine.step(s, RULES)

        def weighed(left, row, warm, lines):
            self.left = {"left": dict(zip(("closer", "same", "apart"), left)), "row": {"yes": row}, "warm": {"yes": warm}}
            self.scene(town, a, b, [lines])
            out = []
            for _ in range(40):                                      # the lines come out one after the other, then what came of them
                for cmd in t.collect(s):
                    out += engine.command(s, RULES, cmd)
                engine.step(s, RULES)
            return [e for e in out if e["k"] == "bond"]
        # a quarrel: only when the talk left them further apart and harsh words fell (two questions, one answer each)
        ev = weighed((0.02, 0.03, 0.95), 0.9, 0.02, "{A}: You voted against me in front of everyone.\n{B}: Because your custom was foolish.\nSo: They fell out over the vote.")
        self.assertEqual([(e["by"], e.get("quarrel"), e["why"]) for e in ev], [(-0.15, True, "They fell out over the vote.")])
        self.assertEqual((engine.stands(A, b), engine.stands(B, a)), ("sore", "sore"))
        A["task"] = {"kind": "talk", "arg": b, "path": [], "left": 12, "wait": 0, "met": True}
        # an apology: closer, and warm
        ev = weighed((0.95, 0.03, 0.02), 0.3, 0.9, "{A}: I was wrong to shout. I am sorry.\n{B}: I was no better, come and sit.\nSo: They made it up.")
        self.assertEqual([(e["by"], e.get("made_up")) for e in ev], [(0.1, True)])
        self.assertEqual(engine.knows(A, b), "a friend")
        A["task"] = {"kind": "talk", "arg": b, "path": [], "left": 12, "wait": 0, "met": True}
        # anything else moves them a little, and makes no story (seen on the device: a dry exchange got "apart" 0.74, but "quarrel" only 0.24)
        ev = weighed((0.08, 0.18, 0.74), 0.24, 0.5, "{A}: The store looks well stocked today.\n{B}: You always notice such things.\nSo: Nothing much.")
        self.assertEqual([(e["by"], e.get("quarrel")) for e in ev], [(-0.03, None)])
        self.left = type(self).left

    def weigh(self, town, a, b, left, row, warm, lines, **how):
        """Two who stand together have a talk, written as `lines` and weighed as told; returns what the world made of it."""
        s, t = town.state, self.thoughts
        A, B = s["bots"][a], s["bots"][b]
        for x in s["bots"].values():
            x.update(task=None, pos=[0, 0])
        A["pos"], B["pos"] = list(s["center"]), [s["center"][0] + 1, s["center"][1]]
        A["task"] = {"kind": "talk", "arg": b, "path": [], "left": 12, "wait": 0, "met": True}
        self.left = {"left": dict(zip(("closer", "same", "apart"), left)), "row": {"yes": row}, "warm": {"yes": warm}, "end": dict(getattr(self, "end", {}))}
        self.addCleanup(setattr, self, "left", type(self).left)
        self.scene(town, a, b, [lines], **how)
        out = []
        for _ in range(40):
            for cmd in t.collect(s):
                out += engine.command(s, RULES, cmd)
            engine.step(s, RULES)
        return [e for e in out if e["k"] in ("bond", "sway")]

    def test_bad_terms_a_grievance_had_out_and_gossip_that_sways(self):
        town = self.town()
        s, t = town.state, self.thoughts
        a, b, c = sorted(s["bots"])[:3]
        A, B, C = s["bots"][a], s["bots"][b], s["bots"][c]
        for x in (A, B, C):
            for y in (A, B, C):
                if x is not y:
                    x["bonds"][y["id"]] = {"k": 0.6, "l": 0.5}
        # plainly further apart, though no quarrel (as weighed on the device: "apart" 0.89, "quarrel" 0.38): they part on bad terms
        ev = self.weigh(town, a, b, (0.04, 0.07, 0.89), 0.38, 0.02, "{A}: You have been avoiding the work again.\n{B}: That is not your business.\nSo: Neither gave way.")
        self.assertEqual([(e["by"], e.get("words"), e.get("quarrel"), e["why"]) for e in ev], [(-0.08, True, None, "Neither gave way.")])
        self.assertEqual((engine.sore(A, b), engine.sore(B, a)), (f"{botlib.pro(A)['he']} had words with {B['name']}", f"{botlib.pro(B)['he']} had words with {A['name']}"))
        # further apart and nearly a quarrel counts too; a dry exchange doesn't
        self.assertEqual(self.weigh(town, a, c, (0.1, 0.25, 0.65), 0.5, 0.1, "{A}: The wood pile is a mess.\n{B}: Then stack it yourself.\nSo: The pile stays as it is.")[0]["by"], -0.08)
        self.assertEqual(self.weigh(town, b, c, (0.1, 0.25, 0.65), 0.3, 0.1, "{A}: The water is cold this morning.\n{B}: It always is.\nSo: Cold water.")[0]["by"], -0.03)
        # the next time the two meet that is what the talk is about, and what counts is how it ends (a grievance holds an accusation by its nature)
        self.assertTrue({"a grievance", "making up"} <= {k for _, k, _, _ in t._topics(s, RULES, A, B)})
        ended = lambda settled, opened, worse: setattr(self, "end", {"settled": settled, "open": opened, "worse": worse})
        ended(0.05, 0.86, 0.08)                   # left open: it has said its piece, and that is over; the other is still sore
        ev = self.weigh(town, a, b, (0.1, 0.3, 0.6), 0.5, 0.1, "{A}: I did not like how we parted yesterday.\n{B}: I saw it my way, and I still do.\nSo: They let it rest.", topic="a grievance")
        self.assertEqual([(e["by"], e.get("aired"), e.get("made_up")) for e in ev], [(0.0, True, None)])
        self.assertEqual((engine.sore(A, b), engine.sore(B, a)), ("", ""))
        asked = self.judged[-1]
        self.assertEqual((set(asked), set(asked["end"]["criteria"])), ({"left", "row", "warm", "end"}, {"settled", "open", "worse"}))
        engine._grudge(s, B, A, "x")
        ended(0.08, 0.69, 0.23)                   # an apology that isn't taken changes nothing
        ev = self.weigh(town, a, b, (0.04, 0.08, 0.88), 0.41, 0.4, "{A}: I have come to say I am sorry.\n{B}: Not yet, I cannot hear it.\nSo: Not forgiven yet.", topic="making up")
        self.assertEqual(([(e["by"], e.get("aired")) for e in ev], bool(engine.sore(B, a))), ([(0.0, None)], True))
        ended(0.79, 0.2, 0.01)                    # one that is: they have made up, though the judge of ordinary talks heard a quarrel in it
        ev = self.weigh(town, a, b, (0.36, 0.08, 0.56), 0.57, 0.67, "{A}: I am sorry for what I said by the pile.\n{B}: Then we will not speak of it again.\nSo: They are good again.", topic="making up")
        self.assertEqual(([(e["by"], e.get("made_up")) for e in ev], engine.sore(B, a)), ([(0.1, True)], ""))
        engine._grudge(s, B, A, "x")
        ended(0.3, 0.6, 0.1)                      # or one after which they are plainly closer, and warm with each other
        ev = self.weigh(town, a, b, (0.72, 0.1, 0.18), 0.3, 0.73, "{A}: I came because of the other day.\n{B}: Let us not be enemies, then.\nSo: No more enemies.", topic="making up")
        self.assertEqual(([(e["by"], e.get("made_up")) for e in ev], engine.sore(B, a)), ([(0.1, True)], ""))
        engine._grudge(s, A, B, "x")
        ended(0.19, 0.46, 0.34)                   # and in a quarrel: further apart, harsh words, and rather worse than settled
        ev = self.weigh(town, a, b, (0.04, 0.08, 0.88), 0.75, 0.03, "{A}: You keep every good berry for yourself.\n{B}: You do not care about anyone at all.\nSo: Neither would listen.", topic="a grievance")
        self.assertEqual([(e["by"], e.get("quarrel"), e.get("aired")) for e in ev], [(-0.15, True, None)])
        ended(0.27, 0.65, 0.08)                   # harsh in the middle, sorry at the end: no quarrel
        ev = self.weigh(town, a, b, (0.08, 0.14, 0.78), 0.64, 0.5, "{A}: You never even try to break a stone.\n{B}: I am sorry about that, truly.\nSo: One was sorry.", topic="a grievance")
        self.assertEqual([(e["by"], e.get("quarrel"), e.get("aired")) for e in ev], [(0.0, None, True)])
        self.assertEqual((engine.sore(A, b), engine.sore(B, a)), ("", ""))
        # an ordinary talk leaves a grievance where it is
        ev = self.weigh(town, a, c, (0.4, 0.4, 0.2), 0.2, 0.3, "{A}: The berries by the rocks are ripe.\n{B}: Good to hear that.\nSo: Ripe berries.")
        self.assertEqual((ev[0].get("aired"), bool(engine.sore(A, c))), (None, True))
        # gossip: it speaks ill of the one it is sore at, the two get on, and the listener thinks a little less of the third
        was = (B["bonds"][c]["l"], C["bonds"][b]["l"])
        ev = self.weigh(town, a, b, (0.8, 0.15, 0.05), 0.05, 0.4, "{A}: That one never stacks what it cuts.\n{B}: I have seen that too.\nSo: They agree about the pile.", topic="gossip", third=c)
        self.assertEqual([(e["k"], e["bot"], e["other"], e["by"]) for e in ev], [("sway", b, c, -0.03), ("bond", a, b, 0.04)])
        self.assertEqual((B["bonds"][c]["l"], C["bonds"][b]["l"]), (round(was[0] - 0.03, 3), was[1]))
        ev = self.weigh(town, a, b, (0.1, 0.5, 0.4), 0.1, 0.1, "{A}: And it leaves its tools in the rain.\n{B}: Leave me out of this.\nSo: No more of that.", topic="gossip", third=c)
        self.assertEqual([e["k"] for e in ev], ["bond"])            # the listener wouldn't hear of it: nothing changes for the third

    def test_what_one_thinks_of_another_is_a_sentence_about_it_and_can_rankle(self):
        town = self.town()
        s, t = town.state, self.thoughts
        a, b = sorted(s["bots"])[:2]
        A, B = s["bots"][a], s["bots"][b]
        A["bonds"][b] = {"k": 0.3, "l": 0.2}
        answers, leans, asked, weighed = [], [], [], []

        def chat(system, user, tokens=60, thinking=False, purpose="", bot="", on_text=None):
            asked.append(user)
            return answers.pop(0)

        def decide(state, questions, timeout=60, purpose="", bot=""):
            weighed.append((state, questions))
            return {"q": dict(leans.pop(0))}
        self.sched.chat, self.sched.decide = chat, decide

        def evening(answer, lean=None):
            answers[:], leans[:] = [answer.format(B=B["name"])], [lean] if lean else []
            t.done.clear()
            t._think_reflect({"kind": "reflect", "tick": s["tick"], "bot": a, "name": A["name"], "sit": "…", "doings": "cut wood", "today": 0,
                              "angle": "What annoyed it today?", "who": [B["name"]], "ids": {B["name"]: b}})
            out = []
            for cmd in t.collect():
                out += engine.command(s, RULES, cmd)
            return [(e["kind"], e["text"], e.get("lean"), e.get("sore")) for e in out if e["k"] == "note"]
        # as it is asked for: a sentence that begins with the other's name. It is fond of it, and likes it a little more
        got = evening("I cut wood all day. I was glad of the company.\n{B} is steady and shares what it has.", {"fond": 0.8, "plain": 0.15, "cross": 0.05})
        self.assertEqual(got, [("reflection", "I cut wood all day. I was glad of the company.", None, None), (f"opinion:{b}", f"{B['name']} is steady and shares what it has.", 0.75, None)])
        self.assertIn(f"begin that line with the name “{B['name']}”", asked[0])
        self.assertEqual(A["bonds"][b]["l"], 0.238)                # a twentieth of how fond: 0.2 + 0.05 × 0.75
        self.assertIn(f"What {A['name']} thinks of {B['name']}: {B['name']} is steady and shares what it has.", weighed[0][0])
        self.assertEqual(set(weighed[0][1]["q"]["criteria"]), {"fond", "plain", "cross"})
        self.assertEqual(t.memory.recent(a, s["tick"], kinds=["opinion"], about=b)[-1]["text"], f"{B['name']} is steady and shares what it has.")
        # written as a note instead: put right. Cross: it is sore at the other for what it finds, and will say so
        got = evening("I worked alone again. Nobody came to help.\n{B}: Never lifts a hand at the shelter.", {"fond": 0.02, "plain": 0.08, "cross": 0.9})
        self.assertEqual(got[1], (f"opinion:{b}", f"{B['name']} never lifts a hand at the shelter.", -0.88, True))
        self.assertEqual(engine.sore(A, b), f"{botlib.pro(A)['he']} finds that {B['name']} never lifts a hand at the shelter")
        topics = {k: text for _, k, text, _ in t._topics(s, RULES, A, B)}
        self.assertIn(f"{A['name']} is sore at {B['name']}: {botlib.pro(A)['he']} finds that {B['name']} never lifts a hand at the shelter. {A['name']} says so to {B['name']}'s face.", topics["a grievance"])
        # "It …" and a remark without its verb are made sentences about the other
        self.assertEqual(evening("I am tired tonight. I rest.\n{B}: It hums far too loud at night.", {"fond": 0.3, "plain": 0.4, "cross": 0.3})[1][1], f"{B['name']} hums far too loud at night.")
        self.assertEqual(evening("I am cold tonight. I wait.\n{B}: A patient builder, if a slow one.", {"fond": 0.3, "plain": 0.4, "cross": 0.3})[1][1], f"{B['name']} is a patient builder, if a slow one.")
        # words spoken to the other are no opinion of it (seen on the device); nor is what was thought of someone in the same words before
        self.assertEqual([k for k, *_ in evening("I am hungry tonight. I eat.\n{B}: You know I have no bed.")], ["reflection"])
        self.assertEqual([k for k, *_ in evening("I am sleepy tonight. I go.\n{B} is a patient builder, but too proud.")], ["reflection"])
        self.assertEqual(len(weighed), 4)                           # and nothing was weighed that wasn't kept

    def test_what_came_of_a_talk_wherever_the_model_writes_it(self):
        town = self.town()
        t = self.thoughts
        a, b, c = sorted(town.state["bots"])[:3]
        came = lambda: [x["why"] for x in t.done if "bond" in x]
        # at the end of the last line (seen on the device), and nothing after it
        said, _ = self.scene(town, a, b, ["{A}: Do you eat berries?\n{B}: I do.\n{A}: Then come and pick some with me.\n{B}: I will. So: They will pick berries together.\n{A}: And I bring a basket."])
        self.assertEqual([w for _, w in said], ["Do you eat berries?", "I do.", "Then come and pick some with me.", "I will."])
        self.assertEqual(came(), ["They will pick berries together."])
        # behind a speaker's name: nobody says it
        said, _ = self.scene(town, a, c, ["{A}: Where is your bed, then?\n{B}: Under the old pine, for now.\n{A}: So: Neither has a roof yet."])
        self.assertEqual(([w for _, w in said], came()), (["Where is your bed, then?", "Under the old pine, for now."], ["Neither has a roof yet."]))
        # one that was cut off in the middle says nothing: then the talk is remembered by its first line
        said, _ = self.scene(town, a, c, ["{A}: The frost took the last of the beans.\n{B}: Then we dig the patch over tomorrow.\nSo: {A} and {B}"])
        self.assertEqual((len(said), came()), (2, [""]))
        # “so” as a word someone says stays what it is
        said, _ = self.scene(town, b, c, ["{A}: So you came after all. I said so: you would.\n{B}: I did, and I am glad of it.\nSo: Both are glad."])
        self.assertEqual(([w for _, w in said][0], came()), ("So you came after all. I said so: you would.", ["Both are glad."]))

    def test_a_talk_goes_on_when_the_answer_was_one_given_before(self):
        town = self.town()
        s, t = town.state, self.thoughts
        a, b = sorted(s["bots"])[:2]
        A, B = s["bots"][a]["name"], s["bots"][b]["name"]
        t._heard(b, a, "The heron stands by the reeds every morning.")              # what it told this neighbour the other day
        said, asked = self.scene(town, a, b, ["{A}: Have you seen the heron today?\n{B}: The heron stands by the reeds every morning.\n{A}: Then I go there.\nSo: One goes to the reeds.",
                                               "{B}: Not today, I was at the store till noon.\n{A}: Then I look for it myself.\nSo: They will look for the heron."])
        self.assertEqual(said, [(a, "Have you seen the heron today?"), (b, "Not today, I was at the store till noon."), (a, "Then I look for it myself.")])
        self.assertEqual(len(asked), 2)                                             # the talk is taken up where it broke off, once
        self.assertIn(f"{A} has walked up to {B}. Nothing in particular.\n\nTheir talk so far:\n{A}: Have you seen the heron today?\n\nWrite how it goes on, as a script of 2 more lines, taking turns, {B} first.", asked[1])
        self.assertEqual([x["why"] for x in t.done if "bond" in x], ["They will look for the heron."])
        # a short answer may be given to the same neighbour another day (on the device a talk ended at “I know.”) – though not twice in one talk
        t._heard(b, a, "I know.")
        said, asked = self.scene(town, a, b, ["{A}: The nights grow colder now.\n{B}: I know.\n{A}: We need a roof before the snow.\n{B}: I know.\nSo: They need a roof."])
        self.assertEqual(([w for _, w in said], len(asked)), (["The nights grow colder now.", "I know.", "We need a roof before the snow."], 1))

    def test_nobody_sets_out_or_founds_in_a_neighbours_words(self):
        town = self.town()
        s, t = town.state, self.thoughts
        a, b = sorted(s["bots"])[:2]
        A, B = s["bots"][a]["name"], s["bots"][b]["name"]
        answers, asked = [], []

        def chat(system, user, tokens=60, thinking=False, purpose="", bot="", on_text=None):
            asked.append(user)
            return answers.pop(0)
        self.sched.chat = chat
        plan = lambda who, name, others: t._think_plan({"kind": "plan", "tick": s["tick"], "bot": who, "name": name, "sit": "…", "old": "", "after": "", "menu": "look around; fetch stone", "others": others})
        answers[:] = ["Today I walk off and look around.", "Today I fetch stone for the store."]
        t.done.clear()
        plan(a, A, ["Today I walk off and look around.", "Today I sleep."])            # (two with one plan, word for word, were seen on the device)
        self.assertEqual(([x["goal"] for x in t.done if "goal" in x], len(asked)), (["Today I fetch stone for the store."], 2))
        self.assertTrue(asked[1].endswith(society.OTHER))
        answers[:] = ["Today I walk off and look around."]
        t.done.clear()
        plan(b, B, ["Today I fetch stone for the store."])                             # nobody else has that in mind: it stands
        self.assertEqual([x["goal"] for x in t.done if "goal" in x], ["Today I walk off and look around."])
        found = lambda who, name: t._think_found({"kind": "found", "tick": s["tick"], "bot": who, "name": name, "what": "a shelter", "sit": "…"})
        answers[:] = ["This spot holds good ground and a clear view.", "This spot holds good ground and a clear view.", "Here the wind cannot reach us."]
        t.done.clear()
        found(a, A)
        found(b, B)
        self.assertEqual([(x["bot"], x["say"]) for x in t.done if "say" in x], [(a, "This spot holds good ground and a clear view."), (b, "Here the wind cannot reach us.")])

    def test_a_passing_thought_for_whoever_is_followed(self):
        from town import story
        town = self.town()
        s, t = town.state, self.thoughts
        a, b = sorted(s["bots"])[:2]
        A, B = s["bots"][a], s["bots"][b]
        passing = lambda: [e for e in self.events(town, "note") if e["kind"] == "passing"]
        asked = lambda: [c for c in self.chats() if "What goes through" in c["messages"][1]["content"]]
        waiting = lambda: [j for _, _, j in t.jobs if j["kind"] == "muse"]
        for _ in range(10):                                                         # nobody is followed: choices are made, and no thought is asked for
            town.turn()
        self.assertTrue([e for e in self.events(town, "choose") if e["bot"] == a])
        self.assertEqual((passing(), asked()), ([], []))
        t.watched = lambda: a                                                       # someone follows it: its next choice is worth a thought
        self.fake.vary = True
        for _ in range(500):                                                        # (it chooses anew whenever it has finished something: every hour or so)
            town.turn()
            if len(passing()) >= 2:
                break
        got = passing()
        self.assertGreaterEqual(len(got), 2)
        self.assertEqual(({e["bot"] for e in got}, got[0]["model"]), ({a}, "Qwen3-8B"))                # only the followed one's, kept with the model that wrote it
        self.assertTrue(all(y["t"] - x["t"] >= 8 for x, y in zip(got, got[1:])), [e["t"] for e in got])       # twelve seconds apart at the least (a tick is two here)
        chose = [e["t"] for e in self.events(town, "choose") if e["bot"] == a and e["t"] >= got[0]["t"]]
        self.assertTrue(any(all(abs(e["t"] - c) > 2 for c in chose) for e in got[1:]) or len(chose) >= len(got))      # at one thing for long, it has a thought now and then all the same
        ask = asked()[0]
        self.assertEqual((ask["messages"][0]["content"], ask["max_tokens"]), (society.SYSTEM.format(town=s["name"]), 34))
        told = ask["messages"][1]["content"]
        self.assertTrue(told.startswith(f"{botlib.called(A)}, called ") and f"\n\n{A['name']} is " in told and "Write only the thought itself" in told, told[-400:])
        self.assertIn(f"in {botlib.pro(A)['his']} own manner", told)
        self.assertNotIn("The town of", told)                                                       # a light setting: who it is, the hour, what it carries, how it feels (not all a plan is told)
        self.assertNotIn(A.get("goal") or "no plan at all", told)                                     # its plan is not handed over to be thought once more
        texts = [e["text"] for e in got]
        # it drives nothing: the model that chooses never reads it, and it is no memory
        town.turn()
        self.assertFalse([r for r in self.fake.asked("/v1/systemone") if any(x in json.dumps(r["body"]) for x in texts)])
        self.assertFalse(set(texts) & {m["text"] for m in t.memory.recent(a, s["tick"], limit=50)})
        # the town's story and the diary's plans leave it out; the card has it, newest first
        self.assertFalse([c for c in story.cards(town.record, 0, s["tick"], thoughts=True) if c.get("text") in texts])
        self.assertFalse(set(texts) & {e["text"] for e in story.diary(town.record, a, s["tick"], 3, RULES["day"])})
        self.assertEqual([e["text"] for e in story.passing(town.record, a, s["tick"], RULES["day"])], texts[::-1])
        self.assertEqual(story.passing(town.record, b, s["tick"], RULES["day"]), [])
        # one at a time, and not sooner than the last allows
        t.jobs.clear()
        t.mused[a] = s["tick"]
        t._muse(s, RULES, a)
        self.assertEqual(waiting(), [])
        t.mused[a] = s["tick"] - 8
        t._muse(s, RULES, a)
        t._muse(s, RULES, a)
        self.assertEqual(len(waiting()), 1)
        self.assertIn(waiting()[0]["facet"].split()[0], (botlib.pro(A)["He"], botlib.pro(A)["His"]))      # what it turns on is chosen from what is there, and told of her or him
        # the same thought again, one told about it instead of thought by it, or its plan once more: better none
        n = len(passing())
        own = botlib.pro(A)
        for say in (texts[-1], f"{A['name']} looks at the wood and smiles.", f"{own['He']} looks at the wood and smiles.", f"{own['His']} feet ache from the long way.",
                    "Today I fetch stone, so that we can build a store.", "Hm.",
                    "The basket is nearly full and the path is long and the sun is low and my feet are sore and the store is far and"):
            A["goal"] = "Today I fetch stone, so that we can build a store."
            self.fake.say = say
            t.jobs.clear()
            t.mused.pop(a, None)
            t._muse(s, RULES, a)
            t._work_through()
            for cmd in t.collect(s):
                engine.command(s, RULES, cmd)
        self.assertEqual(len(self.thoughts.musings[a][0]), n)                                         # (nothing was added to what it has thought)
        # “X thinks: …”, as the model likes to begin (seen on the device): the thought alone is kept
        self.fake.say = f"{A['name']} thinks: The reeds are taller than last week."
        t.jobs.clear()
        t.mused.pop(a, None)
        t._muse(s, RULES, a)
        t._work_through()
        self.assertEqual(self.thoughts.musings[a][0][-1], "The reeds are taller than last week.")
        # a thought about someone else may well begin with “He” or “She”: only the thinker's own word shows that it was told about
        other = botlib.pro({"sex": "he" if A["sex"] == "she" else "she"})
        self.fake.say = f"{other['He']} never thanks anyone, that one."
        t.jobs.clear()
        t.mused.pop(a, None)
        t._muse(s, RULES, a)
        t._work_through()
        self.assertEqual(self.thoughts.musings[a][0][-1], f"{other['He']} never thanks anyone, that one.")
        # told by its byname, a part of what it thought before, or what a neighbour has just thought: none of these (all seen on the device)
        byname = society.botlib.byname(A)
        t._mused(b, "Rain is good, I say.")
        for say in (f"{byname[:1].upper()}{byname[1:]} is tired of searching.", "The reeds are taller.", "Rain is good, I say."):
            self.fake.say = say
            t.jobs.clear()
            t.mused.pop(a, None)
            t._muse(s, RULES, a)
            t._work_through()
            self.assertEqual(self.thoughts.musings[a][0][-1], f"{other['He']} never thanks anyone, that one.", say)
        # the model is told to stop at the first full stop (it would go on and on): the thought is its first sentence, and the stop is put back
        self.assertEqual(asked()[-1]["stop"], ["."])
        for say, kept in (("Wet moss smells of autumn", "Wet moss smells of autumn."), ("Why is the heron so late today? It was here", "Why is the heron so late today?")):
            self.fake.say = say
            t.jobs.clear()
            t.mused.pop(a, None)
            t._muse(s, RULES, a)
            t._work_through()
            self.assertEqual(self.thoughts.musings[a][0][-1], kept)
        t.done.clear()
        self.fake.say = None
        # plans and talk come first: beyond six tenths of the hour's budget no passing thought is written
        self.sched.budget, before = 1, len(asked())
        t.jobs.clear()
        t.mused.pop(a, None)
        t._muse(s, RULES, a)
        t._work_through()
        self.assertEqual((len(asked()), waiting()), (before, []))
        self.sched.budget = 30000
        # on its way to someone it has a view of, or a grudge against, the page shows that: no thought is written
        A.update(task=None, pause=0, pos=list(s["center"]))                                          # (free, with nobody talking to it just now)
        B.update(task=None, pause=0, pos=[s["center"][0] + 5, s["center"][1]])
        for o in s["bots"].values():       # (the others stand further off: whoever is nearest is offered first)
            if o["id"] not in (a, b):
                o.update(task=None, pos=[s["center"][0] - 9, s["center"][1] + int(o["id"][1:]) - 5])
        engine.command(s, RULES, {"bot": a, "intent": f"talk:{b}"})
        t.jobs.clear()
        t.mused.pop(a, None)
        t._muse(s, RULES, a)
        self.assertEqual(len(waiting()), 1)                                                           # (to a neighbour it has no view of: a thought like any other)
        t.jobs.clear()
        t.mused.pop(a, None)
        engine._grudge(s, A, B, f"it had words with {B['name']}")
        t._muse(s, RULES, a)
        self.assertEqual(waiting(), [])
        self.assertEqual(society.minds.now(s, a), f"walking over to {B['name']} for a talk")

    def test_a_talk_is_about_what_is_really_there(self):
        town = self.town()
        s, t = town.state, self.thoughts
        a, b, c = sorted(s["bots"])[:3]
        A, B, C = s["bots"][a], s["bots"][b], s["bots"][c]
        kinds = lambda x, y: {k: text for _, k, text, _ in t._topics(s, RULES, x, y)}
        first = kinds(A, B)
        self.assertIn("first words", first)                                                 # two who have hardly spoken
        self.assertIn(society.botlib.dream(A), first["a dream"])
        self.assertNotIn("a grievance", first)
        A["bonds"][b] = {"k": 0.06, "l": 0.03}                                               # one talk later they have spoken (on the device a pair had “first words” three times)
        self.assertNotIn("first words", kinds(A, B))
        for x, y in ((A, B), (B, A)):
            x["bonds"][y["id"]] = {"k": 0.7, "l": 0.6}
        engine._grudge(s, A, B, f"{B['name']} voted against the custom {botlib.pro(A)['he']} proposed")
        B.update(hunger=80.0)
        C.update(feel=["grieving", s["tick"] + 500, "Olanu"])
        now = kinds(A, B)
        self.assertNotIn("first words", now)
        self.assertIn(f"{A['name']} is sore at {B['name']}: {B['name']} voted against the custom {botlib.pro(A)['he']} proposed. {A['name']} says so to {B['name']}'s face.", now["a grievance"])
        # how it goes when they speak of it follows from who the two are: a mild one says it is sorry more often than a stubborn one
        he = botlib.pro(B)["he"]                    # (it is the other one who answers: she says she is sorry, he that he is)
        took = lambda: collections.Counter("sorry" if f"says {he} is sorry" in x else "row" if f"gives as good as {he} gets" in x else "calm" for x in (kinds(A, B)["a grievance"] for _ in range(200)))
        B["traits"].update(stubborn=0.1, generous=0.9)
        mild = took()
        B["traits"].update(stubborn=0.95, generous=0.1)
        B["bonds"][a]["l"] = 0.0
        hard = took()
        self.assertGreater(mild["sorry"], 150)
        self.assertEqual(mild["row"], 0)
        self.assertGreater(hard["row"], 120)
        self.assertEqual(hard["sorry"], 0)
        B["bonds"][a]["l"] = 0.6
        self.assertTrue({"sees the matter differently", "lets it be good again", "not ready to forgive"} <= {w for w in ("sees the matter differently", "lets it be good again", "not ready to forgive")
                                                                                                           for _ in range(80) if w in kinds(B, A)["making up"]})
        self.assertIn("is hungry", now["hunger"])
        self.assertIn(f"fondly: {B['name']} {B['quirk']}", now["teasing"])                   # friends tease
        self.assertIn(f"{A['name']} is sore at {B['name']}: {B['name']} voted against", kinds(B, A)["making up"])       # and the other way round: the one who caused it comes over
        self.assertIn("grieves for Olanu", kinds(A, C)["comfort"])
        self.assertIn(f"about {B['name']}, behind {botlib.pro(B)['his']} back", kinds(A, C)["gossip"])          # whoever it is sore at is talked about with a third
        # what this pair had lately comes up again only rarely, and never the subject just passed over
        seen = set()
        cands = t._topics(s, RULES, A, C)
        t.topics[tuple(sorted((a, c)))] = ["comfort", "gossip"]
        for _ in range(60):
            seen.add(t._pick(cands, a, c, skip=("a dream",))[0])
        self.assertNotIn("a dream", seen)
        self.assertGreater(len(seen), 3)
        picks = [t._pick(cands, a, c)[0] for _ in range(300)]
        self.assertLess(picks.count("comfort") + picks.count("gossip"), 60)                 # though they weigh the most of all

    def test_a_child_is_not_named_like_a_neighbour(self):
        self.town()
        answer = []
        self.sched.chat = lambda system, user, tokens=60, thinking=False, purpose="", bot="": answer[0]
        for said, taken, want in (("Korvi.", {"Miro", "Sena"}, "Korvi"), ("Korvi.", {"Koren", "Sena"}, ""), ("Rokka", {"Rokko"}, ""), ("korvi", {"Korvi"}, ""),
                                  ("Li", set(), ""), ("Tamsin the Brave", {"Miro"}, "Tamsin")):
            answer[:] = [said]
            self.assertEqual(self.thoughts.child_name("Miro", "Sena", taken), want, (said, taken))      # "" lets the world find a name of its own

    def test_a_plan_is_in_its_own_words(self):
        town = self.town()
        t = self.thoughts
        b = sorted(town.state["bots"])[0]
        job = lambda: {"kind": "plan", "tick": town.state["tick"], "bot": b, "name": "Zulo", "sit": "…", "old": "", "after": ""}
        answers, asked = [], []
        self.sched.chat = lambda system, user, tokens=60, thinking=False, purpose="", bot="": (asked.append(user), answers.pop(0))[1]
        self.sched.embed = lambda texts, purpose="", bot="": [None] * len(texts)
        answers[:] = ["Zulo wants to find a friend and share food with Asali.", "I want to find a friend today, and share my food."]      # seen on the device
        t._think_plan(job())
        self.assertEqual([c["goal"] for c in t.done if "goal" in c], ["I want to find a friend today, and share my food."])
        self.assertTrue(asked[-1].endswith(society.MINE.format(**t._pro(b))))
        t.done.clear()
        answers[:] = ["Zulo wants to rest.", "Zulo will rest by the water."]              # told about twice: it keeps the plan it had
        t._think_plan(job())
        self.assertEqual(list(t.done), [])

    # (how a custom is proposed and voted on, in person: tests/test_assembly.py)
    def test_no_meeting_place_no_custom_on_most_days(self):
        def arrange(state):
            state["tick"] = RULES["day"] + 1130
        town = self.town(arrange=arrange)
        for _ in range(25):
            town.turn()
        self.assertFalse(self.events(town, "custom"))

    def test_late_in_the_evening_each_bot_looks_back(self):
        def arrange(state):
            state["tick"] = 1255
        town = self.town(arrange=arrange)
        for _ in range(8):
            town.turn()
        notes = self.events(town, "note")
        self.assertEqual(len(notes), 10)
        self.assertTrue(all(e["kind"] == "reflection" and e["text"].startswith("Today the work on the store") for e in notes))
        bid = sorted(town.state["bots"])[0]
        mem = self.thoughts.memory.recent(bid, town.state["tick"], kinds=["reflection"])
        self.assertEqual((len(mem), mem[0]["weight"]), (1, 0.8))
        asked = [c["messages"][1]["content"] for c in self.chats() if "It is evening" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 10)
        self.assertIn("Today ", asked[0])

    def test_a_builder_names_what_it_built_and_parents_name_their_child(self):
        town = self.town()
        s = town.state
        a, b = sorted(s["bots"])[:2]
        s["buildings"]["h900"] = {"id": "h900", "kind": "store", "pos": list(s["bots"][a]["pos"]), "done": False, "progress": 179.0, "by": a, "since": 0, "name": "", "goods": {}}
        s["buildings"]["h901"] = {"id": "h901", "kind": "shelter", "pos": [s["bots"][a]["pos"][0] + 1, s["bots"][a]["pos"][1]], "done": True, "progress": 999.0, "by": a, "since": 0, "name": ""}
        for x, y in ((a, b), (b, a)):
            s["bots"][x].update(home="h901", pos=list(s["bots"][a]["pos"]), pack={"food": 10})
            s["bots"][x]["bonds"][y] = {"k": 0.9, "l": 0.9}
        town.record._snapshot(s)
        self.fake.lean, self.fake.yes = {"work": 9000, "family": 3000, "sleep": 0}, 1.0
        for _ in range(RULES["child"]["time"] + 260):                       # first everyone builds, then the two have time for each other
            town.turn()
            if self.events(town, "born"):
                town.turn()                                                 # the thoughts hear of it with the next tick
                town.turn()
                break
        named = self.events(town, "named")
        self.assertEqual([(e["kind"], e["name"]) for e in named], [("store", "The Stone House")])
        self.assertEqual(s["buildings"]["h900"]["name"], "The Stone House")
        born = self.events(town, "born")
        self.assertEqual([e["name"] for e in born], ["Korvi"])
        child = born[0]["bot"]
        self.assertIn("I was born, the child of", self.thoughts.memory.recent(child, s["tick"])[-1]["text"])
        self.assertEqual(engine.digest(town.record.latest()), engine.digest(s))

    def test_the_past_with_words_in_it_comes_back_without_the_tiiny(self):
        self.fake.lean = {"company": 6}
        town = self.town(seed=6)
        for _ in range(300):
            town.turn()
        kinds = {e["k"] for e in town.record.events(0, 10 ** 9)}
        self.assertTrue({"say", "plan", "greet", "meet", "choose"} <= kinds, kinds)
        rec, live = town.record, engine.digest(town.state)
        self.fake.close()
        self.fake = FakeTiiny()
        self.assertEqual(engine.digest(rec.latest()), live)
        first = rec.first_tick()
        for tick in (first + 60, first + 180, first + 240):
            self.assertEqual(engine.digest(rec.state_at(tick)), rec.check(tick), tick)
        self.assertFalse(self.fake.requests)
        bid = sorted(town.state["bots"])[0]
        self.assertFalse(self.thoughts.memory.recent(bid, first - 1))                      # before the start it remembered nothing
        self.assertTrue(self.thoughts.memory.recent(bid, rec.last_tick()))

    def test_without_the_chat_model_the_world_waits(self):
        town = self.town()
        town.turn()
        self.clock.t += 10
        self.fake.running = [DECISION, EMBED]
        for b in town.state["bots"].values():
            b["task"] = None
        e = self.why(town.think)
        self.assertEqual(e.kind, "model")
        self.assertIn("Qwen3-8B", str(e))

    def test_over_its_budget_the_town_keeps_the_evening_thoughts_to_itself(self):
        def arrange(state):
            state["tick"] = 1255
        self.sched.budget = 5
        town = self.town(arrange=arrange)
        for _ in range(8):
            town.turn()
        self.assertTrue(self.sched.over_budget())
        self.assertEqual(len(self.events(town, "plan")), 10)                               # plans are still made
        self.assertFalse(self.events(town, "note"))
        self.clock.t += 3700                                                               # an hour later the count starts anew
        self.assertFalse(self.sched.over_budget())

    def test_the_town_loads_its_three_models_one_after_the_other(self):
        self.fake.running = []
        seen = []
        for _ in range(6):
            try:
                self.sched.ready()
                break
            except tiiny.Unavailable as e:
                self.assertEqual(e.kind, "loading")
                seen.append(str(e))
        self.assertEqual(seen, ["Loading KnowLine-4B-Gen5.5 on the Tiiny…", "Loading Qwen3-8B on the Tiiny…", "Loading Qwen3-Embedding-0.6B on the Tiiny…"])
        self.assertEqual(self.sched.status()["models"], {"decision": DECISION, "chat": CHAT, "embedding": EMBED})
        self.assertEqual(sorted(self.sched.close()), sorted([DECISION, CHAT, EMBED]))
        self.assertEqual(self.fake.running, [])


class Background(WithThoughts):
    """With the page, thoughts are had in a thread of their own and the world's tick doesn't wait for them."""

    def test_thoughts_arrive_while_the_world_goes_on(self):
        town = self.town(sync=False)
        live = server.Live(town, pace=0.01, sched=self.sched, thoughts=self.thoughts)
        th = threading.Thread(target=live.run, daemon=True)
        th.start()
        self.addCleanup(lambda: (live.stop(), th.join(5)))
        end = time.time() + 10
        while time.time() < end and not (all(b["goal"] for b in town.state["bots"].values()) and town.state["tick"] > town.record.first_tick() + 20):
            time.sleep(0.05)
        self.assertTrue(all(b["goal"] for b in town.state["bots"].values()))
        self.assertGreater(town.state["tick"], town.record.first_tick() + 20)
        self.assertEqual(live.status()["thoughts"]["made"]["plan"], 10)
        self.assertIn("hour", live.status()["tiiny"])


class Remembering(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.rec, _ = record.Record.create(os.path.join(self.dir.name, "m.db"), 1, RULES)
        self.addCleanup(self.rec.close)
        self.mem = memory.Memory(self.rec)

    def test_likeness(self):
        a, b, c = memory.pack(vector("the store needs stone")), memory.pack(vector("stone for the store")), memory.pack(vector("berries taste sweet today"))
        self.assertGreater(memory.likeness(a, b), memory.likeness(a, c))
        self.assertAlmostEqual(memory.likeness(a, a), 1.0, places=3)
        self.assertEqual(memory.likeness(a, b""), 0.0)
        self.assertEqual(len(a), 32)

    def test_what_comes_to_mind(self):
        day = RULES["day"]
        stone, berries, quiet, other = [1, 0, 0, 0, 0, 0], [0, 1, 0, 0, 0, 0], [0, 0, 1, 0, 0, 0], [0, 0, 0, 0, 0, 1]   # subjects, as directions
        self.mem.add(100, "b1", "talk", "Sena said the store needs stone", 0.4, "b2", stone)
        self.mem.add(110, "b1", "talk", "Olanu talked about berries by the lake", 0.4, "b3", berries)
        self.mem.add(120, "b1", "reflection", "A quiet day, nothing much", 0.8, "", quiet)
        self.mem.add(130, "b2", "talk", "someone else's memory about stone", 0.4, "b1", stone)
        got = self.mem.recall("b1", 200, [0.9, 0.1, 0, 0, 0, 0], k=1)                        # asked about stone: what is like it comes first
        self.assertEqual([m["text"] for m in got], ["Sena said the store needs stone"])
        self.assertEqual([m["text"] for m in self.mem.recall("b1", 200, other, k=1)], ["A quiet day, nothing much"])   # nothing alike: what mattered most
        self.assertEqual(len(self.mem.recall("b1", 105, berries, k=3)), 1)                    # at tick 105 only one thing had happened
        self.mem.add(150, "b1", "event", "an old thing", 0.1, "", [0, 0, 0, 1, 0, 0])
        self.mem.add(150 + 20 * day, "b1", "event", "a new thing", 0.1, "", [0, 0, 0, 0, 1, 0])
        got = self.mem.recall("b1", 150 + 20 * day, other, k=2)                              # twenty days on: what is fresh, and what mattered
        self.assertEqual([m["text"] for m in got], ["A quiet day, nothing much", "a new thing"])
        self.assertEqual([m["text"] for m in self.mem.recent("b1", 10 ** 9, about="b2")], ["Sena said the store needs stone"])
        self.assertEqual([m["kind"] for m in self.mem.recent("b1", 125, limit=2)], ["reflection", "talk"])
        self.assertEqual(len(self.mem.recent("b1", 10 ** 9, since=140)), 2)

    def test_she_is_she_and_he_is_he(self):
        who = {"Iniwen": "she", "Kolo": "he", "Yorka": "she"}
        r = lambda text, about="": society.regender(text, who, about)
        # a model that calls a she “he” (or the other way round) is put right where the sentence names whom it means
        self.assertEqual(r("I thought of Iniwen, because he shared his fire. He is kind."), "I thought of Iniwen, because she shared her fire. She is kind.")
        self.assertEqual(r("Kolo is patient, but she never listens. The cloak is hers."), "Kolo is patient, but he never listens. The cloak is his.")
        self.assertEqual(r("Iniwen’s roof leaks, and he will not mend it himself."), "Iniwen’s roof leaks, and she will not mend it herself.")
        self.assertEqual(r("I saw Kolo. I gave her my berries, and her fish."), "I saw Kolo. I gave him my berries, and his fish.")
        self.assertEqual(r("Ask Kolo. Tell her the store is empty, and bring her home."), "Ask Kolo. Tell him the store is empty, and bring him home.")
        self.assertEqual(r("I like Iniwen. The best berries are his, and I told him so."), "I like Iniwen. The best berries are hers, and I told her so.")
        # two are named, or nobody is: it can't be told who is meant, and nothing is touched
        self.assertEqual(r("Yorka and Kolo quarrelled, and he left."), "Yorka and Kolo quarrelled, and he left.")
        self.assertEqual(r("She never lifts a hand at the shelter."), "She never lifts a hand at the shelter.")
        self.assertEqual(r("The heron stood in the reeds. It hurt itself."), "The heron stood in the reeds. It hurt itself.")
        # unless it is known from the start whom the words are about
        self.assertEqual(r("She never lifts a hand at the shelter.", "Kolo"), "He never lifts a hand at the shelter.")
        self.assertEqual(r("Kolo is right. And Yorka? He only laughs."), "Kolo is right. And Yorka? She only laughs.")
        self.assertEqual(society.regender("Kolo gave her his cloak.", {}), "Kolo gave her his cloak.")
        self.assertEqual(society.tidy("Kolo: She helped build the well and never complained."), "She helped build the well and never complained.")      # (tidy itself changes no word)

    def test_tidy_and_names(self):
        self.assertEqual(society.tidy('“Hello there.  How are you?” She smiled. And left.'), "Hello there. How are you?")
        self.assertEqual(society.tidy("One.\nTwo.\nThree.", sentences=1), "One.")
        self.assertEqual(society.tidy("**Bold** words"), "Bold words")
        self.assertEqual(society.tidy('Asafi says, "Then I will share my food, but I hope you will come later.'), "Then I will share my food, but I hope you will come later.")
        self.assertEqual(society.tidy("Iniro: No, thank you."), "No, thank you.")
        self.assertEqual(society.tidy("I understand, Iniro."), "I understand, Iniro.")
        self.assertEqual(society.tidy("Good morning, Bruka. I have food."), "Good morning, Bruka. I have food.")
        self.assertTrue(society.tidy("word " * 100).endswith("…"))
        self.assertLessEqual(len(society.tidy("word " * 100)), 241)
        self.assertEqual(engine.clean_name('“The Stone House.”'), "The Stone House")
        self.assertEqual(engine.clean_name("  'Sena’s Rest'! "), "Sena’s Rest")
        self.assertEqual(engine.clean_name(None), "")
        self.assertEqual(society.named("The new shelter, the safe place, the rest of us."), "The New Shelter")      # one name, not three (and written as a name)
        self.assertEqual(society.named("The new shelter is called the Safe Nest."), "The Safe Nest")
        self.assertEqual(society.named("“The Stone House.”"), "The Stone House.")


if __name__ == "__main__":
    unittest.main()
