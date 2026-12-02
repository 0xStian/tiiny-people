"""She and he: who is which, how the town speaks of its own, who can raise a child, which voice someone gets, and what
a world from before they were either is given."""
import json, os, tempfile, unittest
from pathlib import Path
from town import bots as botlib
from town import engine, host, minds, record, runner, scheduler, server, society

RULES = json.loads((Path(__file__).resolve().parent.parent / "town" / "rules.json").read_text())


def world(seed=3, bots=None, founders=None):
    rules = json.loads(json.dumps(RULES))
    if bots:
        rules["start"]["bots"] = bots
    if founders is not None:
        rules["start"]["founders"] = founders
    engine._memo.clear()
    s = engine.new_world(seed, rules)
    for b in s["bots"].values():
        b["task"] = None
    return s, rules


def a_pair(s, a, b):
    """Two who could raise a child, as far as beds, food and liking go."""
    A, B = s["bots"][a], s["bots"][b]
    s["buildings"]["h900"] = {"id": "h900", "kind": "shelter", "pos": list(A["pos"]), "done": True, "progress": 9999.0, "by": a, "since": 0, "name": ""}
    for x, y in ((A, B), (B, A)):
        x.update(task=None, home="h900", pos=list(A["pos"]), pack={"food": 8}, hunger=5.0, energy=95.0)
        x["bonds"][y["id"]] = {"k": 1.0, "l": 1.0}
    return A, B


class WhoIsWhich(unittest.TestCase):
    def test_founders_are_half_she_and_half_he(self):
        for seed in (1, 2, 7, 12):
            for n in (4, 6, 10, 16):
                s, _ = world(seed, bots=n)
                self.assertEqual(sum(1 for b in s["bots"].values() if b["sex"] == "she"), n // 2, (seed, n))       # a town of four has two of each
        s, _ = world(5, bots=5)
        self.assertEqual(sorted(sum(1 for b in s["bots"].values() if b["sex"] == w) for w in botlib.SEXES), [2, 3])
        self.assertEqual([b["sex"] for b in world(9)[0]["bots"].values()], [b["sex"] for b in world(9)[0]["bots"].values()])       # the same seed, the same town

    def test_whoever_makes_the_world_may_say_who_is_which(self):
        plain, _ = world(4, bots=4)
        s, _ = world(4, bots=4, founders=[{"sex": "he"}, {"sex": "he"}, {"sex": "neither"}, {}])
        self.assertEqual((s["bots"]["b1"]["sex"], s["bots"]["b2"]["sex"]), ("he", "he"))
        self.assertEqual([s["bots"][b]["sex"] for b in ("b3", "b4")], [plain["bots"][b]["sex"] for b in ("b3", "b4")])       # nonsense, or nothing: as it was
        for bid in plain["bots"]:                                  # and nothing else about anyone is another
            self.assertEqual({k: v for k, v in s["bots"][bid].items() if k != "sex"}, {k: v for k, v in plain["bots"][bid].items() if k != "sex"})
        # someone else in a founder's place is what that founder was
        other, _ = world(4, bots=4, founders=[{"roll": 3}])
        self.assertNotEqual(other["bots"]["b1"]["name"], plain["bots"]["b1"]["name"])
        self.assertEqual(other["bots"]["b1"]["sex"], plain["bots"]["b1"]["sex"])
        spec = host.rules_for({"bots": 4, "founders": [{"sex": "she", "name": "Mira"}, {"sex": "it"}]})["start"]["founders"]
        self.assertEqual(spec, [{"name": "Mira", "sex": "she"}, {}])
        look = host.preview({"seed": 4, "bots": 4, "founders": [{"sex": "she"}, {"sex": "she"}, {"sex": "she"}]})
        self.assertEqual([f["sex"] for f in look["founders"]][:3], ["she", "she", "she"])
        self.assertEqual([b["sex"] for b in look["frame"]["bots"]][:3], ["she", "she", "she"])                # the page is told, for every word it says about them

    def test_a_child_has_a_mother_and_a_father(self):
        s, rules = world(6)
        a, b = sorted(s["bots"])[:2]
        A, B = a_pair(s, a, b)
        can = lambda x, y: f"raise:{y}" in [o["id"] for o in engine.options(s, rules, x)]
        for sexes, ok in ((("she", "she"), False), (("he", "he"), False), (("she", "he"), True), (("he", "she"), True)):
            A["sex"], B["sex"] = sexes
            self.assertEqual((can(a, b), can(b, a)), (ok, ok), sexes)
        self.assertEqual(engine.command(s, rules, {"bot": b, "intent": f"raise:{a}", "consent": True})[0]["k"], "choose")
        A["sex"] = "he"                                            # (were the world to change under them: no child of two of a kind is begun)
        self.assertFalse(can(a, b))

    def test_a_child_is_a_girl_or_a_boy_by_chance_leaning_to_the_fewer(self):
        born = {"she": 0, "he": 0}
        for seed in range(1, 41):                                  # forty towns of nine men and one woman, a child in each
            s, rules = world(seed)
            a, b = sorted(s["bots"])[:2]
            A, B = a_pair(s, a, b)
            for x in s["bots"].values():
                x["sex"] = "he"
            A["sex"] = "she"
            engine.command(s, rules, {"bot": a, "intent": f"raise:{b}", "consent": True})
            events = []
            for _ in range(rules["child"]["time"] + 5):
                events += engine.step(s, rules)
            birth = [e for e in events if e["k"] == "born"]
            self.assertEqual(len(birth), 1, seed)
            child = s["bots"][birth[0]["bot"]]
            self.assertIn(child["sex"], botlib.SEXES)
            self.assertEqual(birth[0]["sex"], child["sex"])        # the story can say “a girl” or “a boy”
            born[child["sex"]] += 1
        self.assertGreater(born["she"], born["he"])                # more girls where women are few
        self.assertGreater(born["he"], 5)                          # but it stays chance

    def test_the_words_for_her_and_for_him(self):
        she, he, old = {"sex": "she"}, {"sex": "he"}, {}
        self.assertEqual(botlib.fill("{He} mends {his} roof {himself}; it is {hers}, and nobody helps {him}.", she), "She mends her roof herself; it is hers, and nobody helps her.")
        self.assertEqual(botlib.fill("{He} mends {his} roof {himself}; it is {hers}, and nobody helps {him}.", he), "He mends his roof himself; it is his, and nobody helps him.")
        self.assertEqual(botlib.fill("{He} mends {his} roof {himself}; nobody helps {him}.", old), "It mends its roof itself; nobody helps it.")      # one of a past from before
        self.assertEqual(botlib.fill("is hurt: {} turned {him} down", she, "Kolo"), "is hurt: Kolo turned her down")
        for table in (botlib.QUIRKS, botlib.SPEECH, botlib.DREAMS, [w for pair in botlib.WORDS.values() for w in pair], list(botlib.FEELINGS.values())):
            for text in table:
                for who in (she, he):
                    said = botlib.fill(text, who, "Yorka")
                    self.assertNotIn("{", said)
                    self.assertNotRegex(said, r"\b(?:its|itself)\b")           # nobody in the town is an “it” (things still are: “even when it stings”)
        s, _ = world(8)
        b = next(iter(s["bots"].values()))
        b.update(sex="she", quirk="hums while {he} works", speech=botlib.SPEECH[10], dream=botlib.DREAMS[0], likes="rain")
        self.assertEqual((botlib.quirk(b), botlib.speech(b), botlib.dream(b)), ("hums while she works", "speaks in sayings of her own making", "to have a home of her own by the water"))
        b["sex"] = "he"
        self.assertEqual((botlib.quirk(b), botlib.dream(b)), ("hums while he works", "to have a home of his own by the water"))
        self.assertIn(f"{b['name']} hums while he works and loves rain.", botlib.describe(b, True))
        b["quirk"] = "hums while it works"                         # as a world from before has kept it: the same quirk, said of him
        self.assertEqual(botlib.quirk(b), "hums while he works")
        self.assertEqual((botlib.called(b), botlib.called({"name": "Olanu"})), (f"{b['name']} (he)", "Olanu"))

    def test_what_the_models_are_told(self):
        s, rules = world(4)
        a, b = sorted(s["bots"])[:2]
        A, B = s["bots"][a], s["bots"][b]
        A.update(sex="she", home=None, hunger=90.0, energy=10.0, pack={"food": 3})
        B["sex"] = "he"
        told = minds.situation(s, rules, a, full=True)
        for bit in ("She is an adult.", "She has no bed.", "She has no close friends yet.", "is starving: her stomach hurts and she can think of little else than food",
                    "She is so tired that she can hardly stand.", f"{B['name']} (he)"):
            self.assertIn(bit, told)
        self.assertNotRegex(told, r"\b(?:It|Its) (?:is an?|has|friends)\b")
        self.assertEqual(minds.QUESTION.format(name="Mina", **botlib.pro(A)),
                         "What does Mina do next? A pressing need of her body comes first; otherwise she follows her nature and what she has in mind.")
        self.assertEqual(minds.kind_text("give", [{"id": "give:b2", "text": "Kolo"}], B), "give two of his food to someone hungry: Kolo")
        self.assertIn("eat now from the 3 food she carries", [o["text"] for o in engine.options(s, rules, a)])
        A["task"] = None
        self.assertEqual(minds.now(s, a), "standing about, making up her mind")
        # the writer's card of someone, and of the others
        card = society.card(B, "adult")
        self.assertTrue(card.startswith(f"{B['name']} (he), called ") and f". He {botlib.speech(B)}." in card, card)
        self.assertIn("speak of one another by name or as “she” and “he”, never as “it”", society.SYSTEM)
        self.assertIn("never as “it”", society.TELLER)
        self.assertEqual(society.THINKS.format(name="Mina", who="Kolo", who_he="he").count("“he”"), 1)

    def test_a_voice_for_her_and_one_for_him(self):
        self.assertEqual((scheduler.voice_sex("F3"), scheduler.voice_sex("M1"), scheduler.voice_sex("Vivian"), scheduler.voice_sex("")), ("she", "he", "", ""))
        model = "Supertone/supertonic-3"
        self.assertEqual((scheduler.voices_of(model, "she"), scheduler.voices_of(model, "he")), (("F1", "F2", "F3", "F4", "F5"), ("M1", "M2", "M3", "M4", "M5")))
        self.assertEqual(len(scheduler.voices_of(model)), 10)
        self.assertEqual(scheduler.voices_of("Other/Unknown-TTS", "she"), ())
        s, _ = world(4)
        b = next(iter(s["bots"].values()))
        b["sex"] = "she"
        how = society.voice_how(b, "adult")
        self.assertEqual(how["sex"], "she")
        self.assertIn("a young woman", how["describe"])
        b["sex"] = "he"
        self.assertIn("a young man", society.voice_of(b, "adult"))
        self.assertIn("an old man", society.voice_of(b, "elder"))
        self.assertIn("a small boy", society.voice_of(b, "child"))


class FromBefore(unittest.TestCase):
    """A world made before its inhabitants were she and he."""
    def old_world(self, d, name="old.db"):
        rec, state = record.Record.create(os.path.join(d, name), 4, RULES)
        for b in state["bots"].values():
            del b["sex"]
        a, b, c = sorted(state["bots"])[:3]
        A, B = state["bots"][a], state["bots"][b]
        A.update(quirk="hums while it works", dream="to have a home of its own by the water", bio=f"{A['name']} is a quiet one; it hums at its work.")
        A["sore"] = {b: [f"it quarrelled with {B['name']}", state["tick"]]}
        B["sore"] = {a: [f"{A['name']} turned it down when it asked to raise a child", state["tick"]], c: [f"{state['bots'][c]['name']} voted against the custom it proposed", state["tick"]]}
        state["gone"]["b77"] = {"id": "b77", "name": "Olanu", "born": 0, "died": 5, "why": "old age", "parents": [], "traits": dict(A["traits"]), "hue": 3}
        rec._snapshot(state)
        with rec.lock:
            rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '10')")
        return rec, state, a, b, c

    def test_everyone_gets_to_be_she_or_he_once_and_for_good(self):
        with tempfile.TemporaryDirectory() as d:
            rec, state, a, b, c = self.old_world(d)
            try:
                model = "Supertone/supertonic-3"
                rec.keep_voice(a, model, "named", "M2", 1.06)                 # whoever has been heard as a man is one, and as a woman
                rec.keep_voice(b, model, "named", "F4", 1.0)
                rec.keep_voice(c, "Qwen/Qwen3-TTS-Base", "copied", "adult", 1.0, society.SAMPLE, b"RIFFxxxx")
                self.assertEqual(botlib.pro(state["bots"][a])["he"], "it")    # until then: as that world spoke of them
                self.assertTrue(rec.engine_changed())
                became = host.she_and_he(rec, state)
                self.assertEqual(set(became), set(state["bots"]) | {"b77"})
                self.assertEqual((became[a], became[b]), ("he", "she"))
                living = [w for bid, w in became.items() if bid != "b77"]              # the others: whichever the town has fewer of, so that it has as many of each
                self.assertEqual((living.count("she"), living.count("he")), (5, 5))
                self.assertEqual(became["b77"], botlib.sex_of({"id": "b77", "name": "Olanu"}))        # (the dead: what their names tell, always the same)
                A, B = state["bots"][a], state["bots"][b]
                self.assertTrue(all(x["sex"] in botlib.SEXES for x in list(state["bots"].values()) + list(state["gone"].values())))
                self.assertNotIn("bio", A)                                    # the sentence that said “it” is written anew
                self.assertEqual((botlib.quirk(A), botlib.dream(A)), ("hums while he works", "to have a home of his own by the water"))
                self.assertEqual(engine.sore(A, b), f"he quarrelled with {B['name']}")
                self.assertEqual(engine.sore(B, a), f"{A['name']} turned her down when she asked to raise a child")
                self.assertEqual(engine.sore(B, c), f"{state['bots'][c]['name']} voted against the custom she proposed")
                self.assertEqual(rec.named_voices(), {a: "M2", b: "F4"})      # their voices stay; one made from a description (of neither) is made anew
                self.assertIsNone(rec.voice(c, "Qwen/Qwen3-TTS-Base"))
                self.assertEqual(host.she_and_he(rec, state), {})             # once
                # it is kept with the world: the past played again says the same, and so does the file opened anew
                town = runner.Town(rec, state, minds.Scripted(5))
                for _ in range(40):
                    town.turn()
                self.assertEqual(engine.digest(rec.latest()), engine.digest(state))
                before = rec.state_at(rec.first_tick())
                self.assertNotIn("sex", before["bots"][a])                    # what was before stays as it was: there they are “it”
                self.assertEqual(server.frame(before, RULES)["bots"][0]["sex"], "")
                self.assertEqual(next(x for x in server.frame(state, RULES)["bots"] if x["id"] == a)["sex"], "he")
                self.assertEqual(server.bot_card(state, RULES, a)["sex"], "he")
            finally:
                rec.close()

    def test_closed_before_a_single_turn_it_is_given_again(self):
        with tempfile.TemporaryDirectory() as d:
            rec, state, a, b, c = self.old_world(d)
            rec.engine_changed()
            first = host.she_and_he(rec, state)
            rec.close()
            rec = record.Record(os.path.join(d, "old.db"))
            try:
                self.assertFalse(rec.engine_changed())
                again = rec.latest()                                          # (the world stands where it stood: what it was given there is not in it yet)
                self.assertEqual(host.she_and_he(rec, again), first)          # the same for everyone
                town = runner.Town(rec, again, minds.Scripted(5))
                for _ in range(10):
                    town.turn()
                self.assertEqual(engine.digest(rec.latest()), engine.digest(again))
            finally:
                rec.close()

    def test_two_who_are_left_are_a_she_and_a_he(self):
        for seed in range(1, 9):                                   # whatever their names: a town of two can go on
            with tempfile.TemporaryDirectory() as d:
                rec, state = record.Record.create(os.path.join(d, "two.db"), seed, RULES)
                try:
                    for bid in sorted(state["bots"])[2:]:
                        del state["bots"][bid]
                    for b in state["bots"].values():
                        del b["sex"]
                    self.assertEqual(sorted(host.she_and_he(rec, state).values()), ["he", "she"], seed)
                finally:
                    rec.close()

    def test_its_past_is_played_as_it_was(self):
        s, rules = world(6)
        del rules["pairs"]                                         # (a past from before there were pairs, too)
        for x in s["bots"].values():
            del x["sex"]
        a, b = sorted(s["bots"])[:2]
        A, B = a_pair(s, a, b)
        self.assertIn(f"raise:{b}", [o["id"] for o in engine.options(s, rules, a)])        # nobody asked who was what, then
        engine.command(s, rules, {"bot": a, "intent": f"raise:{b}", "consent": True})
        rng = None
        events = []
        for _ in range(rules["child"]["time"] + 5):
            events += engine.step(s, rules)
        child = s["bots"][next(e for e in events if e["k"] == "born")["bot"]]
        self.assertNotIn("sex", child)                             # and a child of that past is what they all were
        self.assertEqual(engine.knows(A, b), "a close friend")
        engine._grudge(s, A, B, "x")
        self.assertEqual(engine.knows(A, b), "someone it is sore at")
        self.assertIn("It has a bed in a shelter.", minds.situation(s, rules, a))


class PutRight(unittest.TestCase):
    """What a model writes about a she as “he”, or the other way round."""
    def test_in_what_is_said_and_thought(self):
        from tests.test_thoughts import WithThoughts                          # (a town with its thoughts, against the stand-in)
        case = WithThoughts("town")
        case.setUp()
        try:
            town = case.town()
            s, t = town.state, case.thoughts
            a, b, c = sorted(s["bots"])[:3]
            A, B, C = (s["bots"][x] for x in (a, b, c))
            A["sex"], B["sex"], C["sex"] = "she", "she", "he"
            t._look(s, RULES, [])
            self.assertEqual((t.people[A["name"]], t.people[C["name"]], t.sexes[c]), ("she", "he", "he"))
            self.assertEqual((t._pro(a)["his"], t._pro(C["name"])["he"], t._pro("nobody")["he"]), ("her", "he", "it"))
            # in a plan or a thought: whoever a sentence names
            self.assertEqual(t._right(f"Today I help {C['name']} with her roof."), f"Today I help {C['name']} with his roof.")
            # in a talk the two who speak are “you” to each other: their names say nothing about a “he”; the one they talk about does
            self.assertEqual(t._right(f"{B['name']}, he took my berries!", but=(A["name"], B["name"])), f"{B['name']}, he took my berries!")
            self.assertEqual(t._third(f"{A['name']} wants to talk about {C['name']}, behind his back.", (A["name"], B["name"])), C["name"])
            self.assertEqual(t._right("She never lifts a hand.", C["name"], but=(A["name"], B["name"])), "He never lifts a hand.")
            self.assertEqual(t._third(f"{A['name']} and {B['name']} talk.", (A["name"], B["name"])), "")
            # and the writer of a talk is told who a third is that the talk is about (the two who talk it knows from their cards)
            news = f"{A['name']} has news for {B['name']}: {C['name']} has finished the store."
            self.assertEqual(t._who_is(news, (A["name"], B["name"])), f" ({C['name']} is a he.)")
            self.assertEqual(t._who_is(f"{A['name']} is hungry.", (A["name"], B["name"])), "")
            t.done.clear(); t.jobs.clear()
            t._topics = lambda s_, r_, x, y: [(9, "news", news, 3)]
            t._talk(s, RULES, {"a": a, "b": b})
            t._work_through()
            asked = [c["messages"][1]["content"] for c in case.chats() if f"{A['name']} walks up to {B['name']}." in c["messages"][1]["content"]]
            self.assertIn(f"{news} ({C['name']} is a he.)", asked[-1])
            self.assertEqual(t.status()["righted"]["put right"], 2)             # the town counts how often it had to (the two above; the stand-in's lines needed none)
            self.assertGreaterEqual(t.status()["righted"]["spoke of someone"], 3)
        finally:
            case.doCleanups()
            case.tearDown()


if __name__ == "__main__":
    unittest.main()
