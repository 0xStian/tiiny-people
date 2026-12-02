"""A lived-in look: the moon that goes round, and names that fit what they name. (What the page draws of it is looked
at in a browser: checks/lookcheck.py.)"""
import json, os, tempfile, unittest
from town import engine, host, minds, record, runner, server, society
from tests.test_growth import still, world, stands, village, kinds
from tests.test_life import to
from tests.test_thoughts import WithThoughts, RULES


class Moon(unittest.TestCase):
    def test_it_goes_round_in_eight_days(self):
        s, rules = village(7)
        self.assertEqual(rules["moon"], {"days": 8})
        seen = []
        for d in range(9):
            to(s, rules, 23 * 60, day=d)
            engine.step(s, rules)
            seen.append(engine.clock(s, rules)["moon"])
        self.assertEqual(sorted(seen[:8]), list(range(8)))                                  # every phase once: none (0), waxing, full (4), waning
        self.assertEqual(seen[8], seen[0])
        self.assertEqual([(b - a) % 8 for a, b in zip(seen, seen[1:])], [1] * 8)            # one step a night
        d = seen.index(3)
        to(s, rules, 2 * 60, day=d + 1)
        engine.step(s, rules)
        self.assertEqual(engine.clock(s, rules)["moon"], 3)                                 # after midnight it is still that night's moon
        to(s, rules, 12 * 60, day=d + 1)
        engine.step(s, rules)
        self.assertEqual(engine.clock(s, rules)["moon"], 4)                                 # (by day: the one that rises tonight)
        self.assertEqual(server.frame(s, rules)["clock"]["moon"], 4)                        # the page is told
        other, _ = village(8)
        to(other, rules, 23 * 60, day=0)
        engine.step(other, rules)
        self.assertNotEqual(engine.clock(other, rules)["moon"], seen[0])                    # another land, another night of the round

    def test_the_models_are_told_of_a_full_moon_and_of_none(self):
        s, rules = village(7)
        told = {}
        for d in range(8):
            to(s, rules, 23 * 60, day=d)
            engine.step(s, rules)
            told[engine.clock(s, rules)["moon"]] = minds.situation(s, rules, "b1")
        self.assertIn("The moon is full tonight. It is dark", told[4])
        self.assertIn("There is no moon tonight. It is dark", told[0])
        self.assertTrue(all("moon" not in told[p] for p in (1, 2, 3, 5, 6, 7)))
        to(s, rules, 12 * 60)
        engine.step(s, rules)
        self.assertNotIn("moon", minds.situation(s, rules, "b1"))                           # by day nobody speaks of it

    def test_a_world_from_before_has_a_moon_from_the_moment_it_is_opened(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = still()
            del rules["moon"]
            engine._memo.clear()
            rec, s = record.Record.create(os.path.join(tmp, "old.db"), 7, rules, "Old")
            self.addCleanup(rec.close)
            self.assertNotIn("moon", engine.clock(s, rules))
            town = runner.Town(rec, s, minds.Scripted(2))
            for _ in range(120):
                town.turn()
            with rec.lock:
                rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '17')")
            rec._snapshot(s)
            t0 = rec.last_tick()
            self.assertTrue(rec.engine_changed(host.RULES))
            now = rec.rules()
            self.assertEqual((now["moon"], now["since"]["moon"]), ({"days": 8}, t0))
            self.assertIn("moon", engine.clock(rec.latest(), now))
            self.assertNotIn("moon", engine.clock(rec.state_at(t0 - 50), now))             # its past had none


class Homes(unittest.TestCase):
    def test_a_frame_says_whom_the_town_knows_for_which_work(self):
        s, rules = village(7)                                                              # (a home shows what the one who lives there is known for)
        ids = sorted(s["bots"], key=lambda k: int(k[1:]))
        self.assertFalse([b for b in server.frame(s, rules)["bots"] if "trade" in b])       # nobody is practised yet
        least = rules["skills"]["levels"][0][0]
        s["bots"][ids[0]]["skill"] = {"fish": least + 4}
        s["bots"][ids[1]]["skill"] = {"fish": least + 9, "wood": least - 1}                 # more of it: the town knows this one for it
        s["bots"][ids[2]]["skill"] = {"smith": least}
        told = {b["id"]: b["trade"] for b in server.frame(s, rules)["bots"] if "trade" in b}
        self.assertEqual(told, {ids[1]: "fish", ids[2]: "smith"})
        self.assertEqual(told, {who: work for work, who in engine.trades(s, rules).items()})

    def test_the_page_alone_draws_what_gathers_round_a_home(self):
        s, rules = village(7)                                                              # nothing of it is kept with the world or sent in a frame
        frame = server.frame(s, rules)
        for b in frame["buildings"]:
            self.assertFalse({"patina", "woodpile", "bench", "flowers"} & set(b))
        home = stands(s, "shelter", (4, 4), since=s["tick"] - 900, touched=s["tick"] - 400)
        shown = next(b for b in server.frame(s, rules)["buildings"] if b["id"] == home["id"])
        self.assertEqual((shown["since"], shown["stands"]), (s["tick"] - 900, s["tick"] - 400))     # (the page counts a home's days from when the last hand was laid on it)
        site = stands(s, "shelter", (6, 4), done=False, progress=1.0)
        self.assertNotIn("stands", next(b for b in server.frame(s, rules)["buildings"] if b["id"] == site["id"]))


class Names(WithThoughts):
    def test_the_word_for_another_kind_of_thing(self):
        for name, kind, wrong in (("The Bridge of Seven Reeds", "pen", "bridge"), ("The Reed Path", "bridge", ""), ("The Miller's Store", "store", ""), ("The Stonewell", "well", ""),
                                  ("The Well of Voices", "meeting_place", "well"), ("The Bold Forge", "smithy", ""), ("The Friendly House", "shelter", ""), ("The Store of Hands", "workshop", "store"),
                                  ("The Old Tower", "house", "tower"), ("The Fold", "pen", ""), ("The Quiet Rest", "shelter", "")):
            self.assertEqual(society.misnamed(name, kind), wrong, (name, kind))

    def test_a_name_that_only_says_what_it_is(self):
        for name, kind, plain in (("The New Shelter", "shelter", True), ("A new shelter", "shelter", True), ("The Town's First Well", "well", True), ("The Meeting Place", "meeting_place", True),
                                  ("The Fold", "pen", True), ("The Sheep Pen", "pen", False), ("The Quiet Place", "shelter", False), ("The Well of Thirst", "well", False),
                                  ("The Thrifty's New Shelter", "shelter", False), ("The New Nest", "shelter", False), ("The Old Store", "store", True), ("The Store of Plenty", "store", False)):
            self.assertEqual(society.nameless(name, kind), plain, (name, kind))
        self.assertEqual(society.named("The Thrifty's new shelter"), "The Thrifty's New Shelter")       # a name is written as one
        self.assertEqual(society.named("The new shelter is called the hearth of tools."), "The Hearth of Tools")
        self.assertEqual(society.named("“the store of plenty”"), "The Store of Plenty")
        self.assertEqual(society.named("The First Pen The Sheep's Rest", but="The First Pen"), "The Sheep's Rest")      # the old name said once more before the new one
        self.assertEqual(society.named("“The First Pen” becomes “The Windy Fold”.", but="The First Pen"), "The Windy Fold")
        self.assertEqual(society.named("The First Pen.", but="The First Pen"), "")                                      # only the old one again: no name
        self.assertEqual(society.named("The Hearth and the Hearthkeeper's"), "The Hearth")                              # cut off after five words: it ends where it can
        self.assertEqual(society.named("The Sheep's"), "")
        self.assertEqual(society.named("The Hot Spring of Stones", but="The Hot Spring"), "The Hot Spring of Stones")    # (the old name built upon is one name: nothing is taken out of it)
        self.assertEqual(society.named("The Honey Tree The Sting"), "The Honey Tree")                                   # two run together: the first
        self.assertEqual(society.name_again("The Tree Is Old", "greattree"), " A name, not a sentence: two or three words, such as only this one could be called.")
        self.assertEqual(society.name_again("The Ring of Stones", "stones"), " That only says what it is. Give it a name of its own, one without the words “ring” and “stones”.")
        self.assertEqual(society.name_again("The Silent Circle", "stones"), "")

    def test_such_a_name_is_asked_for_once_more_too(self):
        town, s, a, asked = self.built(["The New Store.", "The Long Shelf."])
        self.assertEqual([(e["kind"], e["name"]) for e in self.events(town, "named")], [("store", "The Long Shelf")])
        self.assertEqual(len(asked), 2)
        self.assertTrue(asked[1].endswith("Answer with a name of two or three words. That only says what it is. Give it a name of its own, one without the word “store”."), asked[1][-200:])

    def test_and_left_out_when_it_comes_back_as_plain(self):
        town, s, a, asked = self.built(["The New Store.", "The First Store."])
        for _ in range(20):
            town.turn()
        self.assertEqual((len(asked), self.events(town, "named"), s["buildings"]["h900"]["name"]), (2, [], ""))       # rather none

    def test_a_name_something_else_has_is_asked_for_once_more(self):
        self.assertTrue(society.is_taken("Long Shelf", ["The Long Shelf"]) and society.is_taken("the long shelf.", ["The Long Shelf"]))      # with or without its "the": one name
        self.assertFalse(society.is_taken("The Long Shelves", ["The Long Shelf"]) or society.is_taken("The", ["The Long Shelf"]) or society.is_taken("The Long Shelf", []))
        town, s, a, asked = self.built(["The Long Shelf.", "The Quiet Corner."], have="The Long Shelf")
        self.assertEqual([(e["kind"], e["name"]) for e in self.events(town, "named")], [("store", "The Quiet Corner")])
        self.assertEqual(len(asked), 2)
        self.assertTrue(asked[1].endswith("Something in the town is called “The Long Shelf” already: this one needs another name."), asked[1][-200:])

    def test_and_rather_none_than_one_that_is_taken(self):
        town, s, a, asked = self.built(["The Long Shelf.", "Long Shelf."], have="The Long Shelf")
        for _ in range(20):
            town.turn()
        self.assertEqual((len(asked), self.events(town, "named"), s["buildings"]["h900"]["name"]), (2, [], ""))

    def built(self, names, have=""):
        town = self.town()
        s = town.state
        a = sorted(s["bots"])[0]
        if have:                           # something that stands in the town already, and what it is called
            s["buildings"]["h800"] = {"id": "h800", "kind": "well", "pos": [s["bots"][a]["pos"][0] + 6, s["bots"][a]["pos"][1]], "done": True, "progress": 999.0, "by": a, "since": 0, "name": have}
        s["buildings"]["h900"] = {"id": "h900", "kind": "store", "pos": list(s["bots"][a]["pos"]), "done": False, "progress": 179.0, "by": a, "since": 0, "name": "", "goods": {}}
        town.record._snapshot(s)
        self.fake.lean = {"work": 9000, "sleep": 0}
        self.fake.names = list(names)
        for _ in range(60):
            town.turn()
            if self.events(town, "named"):
                break
        asked = [c["messages"][-1]["content"] for c in self.chats() if "call it" in c["messages"][-1]["content"]]
        return town, s, a, asked

    def test_a_name_with_another_thing_in_it_is_asked_for_once_more(self):
        town, s, a, asked = self.built(["The Bridge of Hands.", "“The Long Shelf.”"])
        self.assertEqual([(e["kind"], e["name"]) for e in self.events(town, "named")], [("store", "The Long Shelf")])
        self.assertEqual(len(asked), 2)
        self.assertNotIn("must not say", asked[0])
        self.assertTrue(asked[1].endswith("Answer with a name of two or three words. It is a store, not a bridge: the name must not say “bridge”."), asked[1][-200:])
        self.assertEqual({k: v for k, v in self.thoughts.righted.items() if "name" in k}, {"named anew": 1})        # (counted, so that a town can say how often it happens)

    def test_and_rather_none_than_a_wrong_one(self):
        town, s, a, asked = self.built(["The Bridge of Hands.", "The Old Well."])
        for _ in range(20):
            town.turn()
        self.assertEqual((len(asked), self.events(town, "named"), s["buildings"]["h900"]["name"]), (2, [], ""))
        self.assertTrue(s["buildings"]["h900"]["done"])
        self.assertEqual({k: v for k, v in self.thoughts.righted.items() if "name" in k}, {"named anew": 1, "left unnamed": 1})


if __name__ == "__main__":
    unittest.main()
