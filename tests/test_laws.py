"""Customs that count: the world has a catalogue of customs that change something (a day of rest, a night watch by
turns, no work after dark, a tree planted for every one felled, a feast at every full moon, strangers welcome or sent
on; and how the town looks: its doors, lanterns, flowers, a flag). At the assembly the world offers a few that fit,
the proposer chooses, the town votes; and a custom it has kept for some days can be put to the vote again."""
import json, os, tempfile, threading, unittest
from unittest import mock
from town import bots as botlib
from town import engine, host, minds, record, runner, server, society, story
from tests.test_growth import still, world, stands, flat, village, do, kinds, ids, RULES
from tests.test_life import sleep, to
from tests.test_wild import winter, steps, assembled, home, waiting
from tests.test_thoughts import WithThoughts

CAT = RULES["laws"]
DAY = RULES["day"]


def keep(s, key, t=0, by="b1", **more):
    """The town keeps this custom (as if it had been voted for at `t`)."""
    kind = CAT["kinds"][key]
    colour = more.pop("colour", "blue" if kind.get("colour") else "")
    s.setdefault("laws", {})[key] = dict({"t": t, "by": by, "text": kind["text"].replace("{colour}", colour)}, **({"colour": colour} if colour else {}), **more)
    engine._memo.clear()
    return s["laws"][key]


def offered(s, rules, start=2, bid="b1"):
    """The evening of the first day from `start` on which the world has customs on offer (it has on about every second one): the state's clock is set to it."""
    day = next(d for d in range(start, start + 60) if engine._noise(s["seed"], 7103, d) < rules["laws"]["chance"])
    s["tick"] = DAY * day + 1040
    engine._memo.clear()
    return engine.offers(s, rules, bid)


def tower(s):
    cx, cy = s["center"]
    s["wall"] = {"box": [cx - 7, cy - 7, cx + 7, cy + 7], "parts": [{"kind": "tower", "tiles": [[cx + 7, cy + 7]], "need": {}, "work": 1, "progress": 1, "done": True}], "t": 0, "by": "b1", "closed": False}
    engine._memo.clear()


def town(seed=7):
    """A village that has everything a custom could ask for but a tower: three shelters, a store with food, a workshop, a meeting place."""
    s, rules = village(seed)
    stands(s, "shelter", (-5, 2), "h73")
    stands(s, "shelter", (-5, -2), "h74")
    stands(s, "meeting_place", (2, 3), "h75")
    s["buildings"]["h71"]["goods"]["food"] = 80
    return s, rules


class Catalogue(unittest.TestCase):
    def test_every_custom_has_its_words_and_says_what_it_does(self):
        for key, kind in CAT["kinds"].items():
            for part in ("text", "gist", "does"):
                self.assertTrue(kind[part].strip(), (key, part))
            self.assertTrue(kind["text"].startswith("We "), key)                # as someone would say it at the assembly
            self.assertTrue(kind["gist"].startswith("that "), key)             # "… wants to propose a custom to everyone: that …"
            self.assertTrue(kind["does"][0].isupper() and kind["does"].endswith("."), key)
            self.assertEqual("{colour}" in kind["text"], bool(kind.get("colour")), key)
            self.assertTrue(set(kind.get("for", {})) <= set(botlib.TRAITS), key)
            self.assertTrue(all(o in CAT["kinds"] for o in kind.get("drops", ())), key)
        self.assertEqual(sum(1 for k in CAT["kinds"].values() if k.get("look")), 4)      # four change how the town looks, the rest how it lives

    def test_a_custom_is_on_offer_once_the_town_has_what_it_is_about(self):
        s, rules = world(7)
        self.assertEqual((engine.offers(s, rules, "b1"), engine.laws(s, rules)), ([], {}))        # a camp with nothing built: nothing fits yet
        fits = lambda: [k for k in CAT["kinds"] if engine.fits(s, rules, k) and k not in ("carve", "feastday")]       # (what the town makes its own, 7.3: test_culture.py)
        stands(s, "shelter", (-3, 0), "h70")
        self.assertEqual(fits(), ["dusk"])                                      # a roof to go home to: work could be laid down at dark
        self.assertFalse(engine.fits(s, rules, "feastday"))
        s["age"] = 1
        self.assertEqual(fits(), ["restday", "dusk", "welcome", "sendon"])      # a village: a day of rest, and what to do about strangers
        self.assertTrue(engine.fits(s, rules, "feastday"))                      # and a feast of its own, for the day it was founded
        stands(s, "shelter", (-5, 2), "h73")
        self.assertIn("flowers", fits())
        stands(s, "shelter", (-5, -2), "h74")
        self.assertEqual(fits()[-3:], ["doors", "lanterns", "flowers"])
        stands(s, "workshop", (3, 0), "h72")
        self.assertIn("replant", fits())
        stands(s, "meeting_place", (2, 3), "h75")
        self.assertIn("flag", fits())
        store = stands(s, "store", (0, -3), "h71")
        store["goods"]["food"] = 4 * len(s["bots"]) - 1
        self.assertNotIn("moonfeast", fits())                                   # a feast at every full moon: only a town with a full store proposes that
        store["goods"]["food"] += 1
        self.assertIn("moonfeast", fits())
        self.assertNotIn("nightwatch", fits())
        tower(s)
        self.assertIn("nightwatch", fits())                                     # and a watch by turns once a tower stands
        rules["wolves"]["kind"] = "none"
        self.assertNotIn("nightwatch", fits())                                  # (not in a land without wolves)
        del rules["strangers"]
        self.assertFalse({"welcome", "sendon"} & set(fits()))

    def test_the_offer_is_a_few_that_fit_and_changes_from_evening_to_evening(self):
        s, rules = town()
        seen, days = set(), []
        for day in range(2, 42):
            s["tick"] = DAY * day + 1040
            on = engine.offers(s, rules, "b1")
            if not on:                                                          # an evening without an offer: that one is for a custom of the town's own making
                continue
            days.append(day)
            self.assertEqual(len(on), CAT["offer"])
            self.assertEqual(len({o["id"] for o in on}), CAT["offer"])
            for o in on:
                name = o.get("name") or o.get("carve") or o.get("occasion") or ""          # (a name for whoever watches, words for the stone, the day of a feast of the town's own)
                self.assertEqual((o["id"], o["text"], o["gist"], o["does"]), (o["law"], engine.law_text(rules, o["law"], "text", o["colour"], name),
                                                                             engine.law_text(rules, o["law"], "gist", o["colour"], name), engine.law_text(rules, o["law"], "does", o["colour"], name)))
                self.assertNotIn("{", o["text"] + o["gist"] + o["does"])
            self.assertEqual(on, engine.offers(s, rules, "b1"))                 # (the same evening, the same offer)
            seen |= {o["id"] for o in on}
        self.assertTrue(12 <= len(days) <= 28, days)                            # on about every second evening the world has something on offer
        self.assertGreaterEqual(len(seen), 9)                                   # and over those evenings nearly all of what fits has come up
        # a custom with a colour is proposed in the proposer's favourite one: everyone has one, and they differ
        colours = {b: engine.law_colour(s, rules, "doors", b) for b in sorted(s["bots"])}
        self.assertTrue(set(colours.values()) <= set(CAT["colours"]) and len(set(colours.values())) >= 3, colours)
        self.assertEqual(engine.law_colour(s, rules, "lanterns", "b1"), "")
        self.assertIn(colours["b3"], engine.law_text(rules, "doors", "text", colours["b3"]))

    def test_a_town_keeps_a_handful_and_no_more(self):
        s, rules = town()
        for key in ("restday", "dusk", "replant", "lanterns"):
            keep(s, key)
        self.assertTrue(engine.fits(s, rules, "flowers"))
        keep(s, "sendon")
        self.assertEqual(len(engine.laws(s, rules)), CAT["most"])
        self.assertEqual([k for k in CAT["kinds"] if engine.fits(s, rules, k)], ["welcome", "feastday"])      # only what would take another's place: to welcome strangers ends sending them on
                                                                                                        # (and a feast of the town's own, which takes no custom's place)
        self.assertEqual(sorted(o["id"] for o in offered(s, rules)), ["feastday", "welcome"])

    def test_who_is_for_what_follows_from_their_nature(self):
        s, rules = town()
        A, B = s["bots"]["b1"], s["bots"]["b2"]
        A["traits"].update(hardworking=0.95, sociable=0.1, careful=0.9, generous=0.1)
        B["traits"].update(hardworking=0.1, sociable=0.95, careful=0.1, generous=0.9)
        lean = lambda bot, key: engine.leaning(s, rules, bot, key)
        self.assertLess(lean(A, "restday"), 0.2)
        self.assertGreater(lean(B, "restday"), 0.9)
        self.assertGreater(lean(A, "nightwatch"), lean(B, "nightwatch"))
        self.assertGreater(lean(B, "welcome"), 0.8)
        self.assertGreater(lean(A, "sendon"), lean(B, "sendon"))
        self.assertTrue(all(0.05 <= lean(bot, key) <= 0.95 for bot in (A, B) for key in CAT["kinds"]))


class Votes(unittest.TestCase):
    def proposed(self, s, rules, key=None, yes=("b1", "b2", "b3"), no=("b4",), **more):
        return engine.command(s, rules, dict({"bot": "b1", "custom": more.pop("text", ""), "yes": list(yes), "no": list(no)}, **({"law": key} if key else {}), **more))

    def test_a_custom_of_the_catalogue_counts_from_the_moment_it_is_taken_up(self):
        s, rules = town()
        s["bots"]["b1"]["bonds"]["b4"] = {"k": 0.3, "l": 0.2}
        ev = self.proposed(s, rules, "restday", text="We lay our tools down every fifth day.")
        self.assertEqual(len(ev), 1)
        e = ev[0]
        self.assertEqual((e["k"], e["law"], e["text"], e["kept"], e["yes"], e["no"], e["does"]),
                         ("custom", "restday", "We lay our tools down every fifth day.", True, 3, 1, CAT["kinds"]["restday"]["does"]))
        self.assertEqual(e["ended"], [])
        self.assertEqual(s["laws"], {"restday": {"t": s["tick"], "by": "b1", "text": "We lay our tools down every fifth day."}})
        self.assertEqual(s["customs"], [])                                      # (it is not also one of the customs that are only words)
        self.assertEqual(s["bots"]["b1"]["feel"][0], "glad")
        self.assertFalse(engine.fits(s, rules, "restday"))                      # what the town keeps is not proposed again
        self.assertEqual(self.proposed(s, rules, "restday"), [])
        self.assertEqual(engine.kept_customs(s, rules), [{"key": "restday", "text": "We lay our tools down every fifth day.", "does": CAT["kinds"]["restday"]["does"], "by": "b1", "t": s["tick"],
                                                         "look": False, "colour": "", "next": (s["tick"] // DAY) + (4 - (s["tick"] // DAY) % 5)}])
        # without words of its own (a town that writes none), the catalogue's plain ones stand
        e = self.proposed(s, rules, "dusk")[0]
        self.assertEqual((e["text"], s["laws"]["dusk"]["text"]), (CAT["kinds"]["dusk"]["text"],) * 2)
        # one with a colour: in the proposer's favourite one
        e = self.proposed(s, rules, "doors")[0]
        colour = engine.law_colour(s, rules, "doors", "b1")
        self.assertEqual((e["colour"], e["text"], e["does"], s["laws"]["doors"]["colour"]), (colour, f"We paint every door and shutter in the town {colour}.", f"Every door and shutter in the town is {colour}.", colour))

    def test_voted_down_it_changes_nothing_and_the_proposer_minds(self):
        s, rules = town()
        s["bots"]["b1"]["bonds"]["b4"] = {"k": 0.3, "l": 0.2}
        e = self.proposed(s, rules, "restday", yes=("b1",), no=("b4", "b5"))[0]
        self.assertEqual((e["kept"], e["law"], s.get("laws")), (False, "restday", None))
        self.assertIn("voted against the custom", engine.sore(s["bots"]["b1"], "b4"))
        self.assertTrue(engine.fits(s, rules, "restday"))                       # it can be proposed again another evening
        self.assertEqual(self.proposed(s, rules, "nightwatch"), [])             # (and what does not fit is not taken up, whoever sends it: no tower stands)
        self.assertEqual(self.proposed(s, rules, "no-such-custom"), [])

    def test_a_custom_of_its_own_making_is_kept_as_before(self):
        s, rules = town()
        e = self.proposed(s, rules, text="We greet the sun together.")[0]
        self.assertEqual((e["kept"], s["customs"], s.get("laws"), "law" in e), (True, ["We greet the sun together."], None, False))

    def test_to_welcome_strangers_ends_sending_them_on(self):
        s, rules = town()
        keep(s, "sendon")
        e = self.proposed(s, rules, "welcome")[0]
        self.assertEqual((e["kept"], e["ended"], sorted(s["laws"])), (True, ["sendon"], ["welcome"]))

    def test_one_kept_for_five_days_can_be_put_to_the_vote_again(self):
        s, rules = town()
        A = s["bots"]["b1"]
        A["traits"].update(hardworking=0.95, sociable=0.05)                     # no friend of a day of rest
        offered(s, rules, 3)
        keep(s, "restday", t=s["tick"], by="b2", text="We rest on every fifth day.")
        drop = {"bot": "b1", "custom": "We should work on every day again.", "drop": "restday", "yes": ["b1", "b3", "b4"], "no": ["b2"]}
        self.assertEqual(engine.command(s, rules, drop), [])                    # not yet: it has only just been taken up
        self.assertNotIn("drop:restday", [o["id"] for o in engine.offers(s, rules, "b1")])
        on = offered(s, rules, s["tick"] // DAY + CAT["again"])
        self.assertEqual(len(on), CAT["offer"])
        old = on[-1]
        self.assertEqual((old["id"], old["drop"], old["was"], old["gist"], old["does"]), ("drop:restday", "restday", "We rest on every fifth day.",
                         "that the town give up one of its customs: “We rest on every fifth day.”", CAT["kinds"]["restday"]["does"]))
        self.assertNotIn("drop:restday", [o["id"] for o in engine.offers(s, rules, "b2")] if engine.leaning(s, rules, s["bots"]["b2"], "restday") >= 0.5 else [])      # (whoever likes it does not propose to end it)
        # voted on and kept: it stays, and is not voted on again for another five days
        s["bots"]["b1"]["bonds"]["b2"] = {"k": 0.3, "l": 0.2}
        e = engine.command(s, rules, dict(drop, yes=["b1"], no=["b2", "b3"]))[0]
        self.assertEqual((e["kept"], e["drop"], e["was"], e["ended"], "restday" in s["laws"], s["laws"]["restday"]["voted"]), (False, "restday", "We rest on every fifth day.", [], True, s["tick"]))
        self.assertIn("wanted to keep a custom", engine.sore(A, "b2"))
        self.assertEqual(engine.command(s, rules, drop), [])
        s["tick"] += DAY * CAT["again"]
        # voted on again, with more for giving it up than against: it ends
        e = engine.command(s, rules, drop)[0]
        self.assertEqual((e["k"], e["kept"], e["drop"], e["ended"], e["text"], s["laws"]), ("custom", True, "restday", ["restday"], "We should work on every day again.", {}))
        self.assertFalse(engine.rest_day(dict(s, tick=DAY * 4 + 600), rules))
        self.assertTrue(engine.fits(s, rules, "restday"))                       # (and could be taken up anew one day)
        self.assertEqual(minds.custom_told(e, "Bruli"), "Bruli proposed that the town give up its custom “We rest on every fifth day”, and the town gave it up")
        # whoever votes on it is asked whether to keep it: a yes to that is a no to the proposal
        self.assertEqual(minds.vote_words(old, "Bruli", "a friend", "Mina", "We should work on every day again."),
                         "One of the town's customs is put to the vote again at tonight's assembly: “We rest on every fifth day.” (" + CAT["kinds"]["restday"]["does"] + ") Bruli, who is a friend to Mina, wants the town to give it up. "
                         "Does Mina want the town to keep this custom?")
        self.assertEqual((minds.for_it(old, 0.9), minds.for_it({"law": "dusk"}, 0.9), minds.for_it(None, 0.9)), (0.09999999999999998, 0.9, 0.9))
        # without words of its own
        keep(s, "dusk", t=0)
        e = engine.command(s, rules, {"bot": "b1", "custom": "", "drop": "dusk", "yes": ["b1", "b2"], "no": []})[0]
        self.assertEqual(e["text"], "We give up our custom: “We lay down our work when it gets dark.”")

    def test_the_count_is_shown_at_the_assembly(self):
        s, rules = town()
        assembled(s, rules)
        there = [k for k in sorted(s["bots"]) if engine.attending(s, s["bots"][k])]
        e = engine.command(s, rules, {"bot": there[0], "custom": "", "law": "lanterns", "yes": there[:-1], "no": there[-1:]})[0]
        meet = s["assembly"]
        self.assertEqual((meet["custom"]["law"], meet["custom"]["kept"], meet["custom"]["text"], e["pos"]), ("lanterns", True, CAT["kinds"]["lanterns"]["text"], meet["pos"]))
        self.assertEqual(server.frame(s, rules)["meet"]["custom"]["law"], "lanterns")
        self.assertEqual(server.frame(s, rules)["laws"], {"lanterns": 1})        # and from that moment the page draws it


class Effects(unittest.TestCase):
    WORK = ("gather:wood", "gather:stone", "help:h80", "build:shelter", "build:house", "wall:0")

    def working(self):
        """A town with work on offer of every kind: wood and stone to fetch, a site to work on, something to build, a part of the wall, a field to sow."""
        s, rules = town()
        cx, cy = s["center"]
        s["nodes"][f"{cx + 4},{cy + 4}"] = {"kind": "tree", "stock": 5, "back": 0}
        s["nodes"][f"{cx - 4},{cy + 4}"] = {"kind": "boulder", "stock": 5, "back": 0}
        s["nodes"][f"{cx + 4},{cy - 4}"] = {"kind": "berries", "stock": 5, "back": 0}
        stands(s, "well", (5, 5), "h80", done=False, progress=10.0, need={})
        stands(s, "field", (-2, 5), "h81", planted=False)
        s["wall"] = {"box": [cx - 9, cy - 9, cx + 9, cy + 9], "t": 0, "by": "b1", "closed": False,
                     "parts": [{"kind": "wall", "tiles": [[cx + 9, cy]], "need": {}, "work": 300, "progress": 10.0, "done": False, "begun": True}]}
        s["bots"]["b1"].update(pos=[cx, cy], pack={"wood": 4, "stone": 2, "food": 2})
        engine._memo.clear()
        return s, rules

    def test_on_the_day_of_rest_no_work_for_the_town_is_on_offer_and_company_counts_double(self):
        s, rules = self.working()
        to(s, rules, 600, day=3)                                                # the fourth day
        engine.step(s, rules)
        have = ids(s, rules, "b1")
        for w in self.WORK:
            self.assertIn(w, have)
        keep(s, "restday")
        self.assertFalse(engine.rest_day(s, rules))
        self.assertEqual(ids(s, rules, "b1"), have)                             # on an ordinary day nothing is different
        self.assertNotIn("day of rest", minds.when(s, rules))
        to(s, rules, 600, day=4)                                                # the fifth day
        engine.step(s, rules)
        self.assertTrue(engine.rest_day(s, rules))
        self.assertEqual(engine.no_work(s, rules), "rest")
        rest = ids(s, rules, "b1")
        for w in self.WORK:
            self.assertNotIn(w, rest)
        for o in ("gather:food", "farm:h81", "rest", "explore", "eat", "idle"):      # food is seen to, the fields too; and there is each other
            self.assertIn(o, rest)
        self.assertTrue([o for o in rest if o.startswith("talk:")])
        self.assertIn("Today is the town's day of rest: by its custom nobody builds, fetches wood or stone, or makes things today.", minds.situation(s, rules, "b1"))
        self.assertEqual(engine.command(s, rules, {"bot": "b1", "intent": "gather:wood"})[0]["k"], "refused")
        self.assertEqual(engine.kept_customs(s, rules)[0]["next"], 4)
        # a talk on that day: twice the company
        social = {}
        for day in (3, 4):
            s2, r2 = town()
            keep(s2, "restday")
            to(s2, r2, 600, day=day)
            A, B = s2["bots"]["b1"], s2["bots"]["b2"]
            A.update(pos=list(s2["center"]), social=10.0)
            B.update(pos=[s2["center"][0] + 1, s2["center"][1]], social=10.0, task={"kind": "idle", "arg": "", "path": [], "left": 400, "wait": 0})
            events = do(s2, r2, "b1", "talk:b2")
            self.assertTrue(kinds(events, "meet"))
            social[day] = (A["social"], A["bonds"]["b2"]["k"])
        gain = lambda day: social[day][0] - 10.0
        self.assertAlmostEqual(gain(4) - gain(3), RULES["needs"]["talk_social"], delta=0.5)        # (the second helping, less what a few minutes take)
        self.assertAlmostEqual(social[4][1], 2 * social[3][1], places=3)
        # it is every fifth day of the world, whenever the custom was taken up
        self.assertEqual([d + 1 for d in range(12) if engine.rest_day(dict(s, tick=DAY * d + 600), rules)], [5, 10])

    def test_after_dark_the_work_is_laid_down_and_everyone_rests_better(self):
        s, rules = self.working()
        dusk = RULES["night"][0] - CAT["kinds"]["dusk"]["from"]
        to(s, rules, dusk, day=3)
        engine.step(s, rules)
        have = ids(s, rules, "b1")
        for w in self.WORK + ("farm:h81",):
            self.assertIn(w, have)                                              # a town without the custom works into the evening
        keep(s, "dusk")
        late = ids(s, rules, "b1")
        for w in self.WORK + ("farm:h81",):
            self.assertNotIn(w, late)
        self.assertIn("gather:food", late)                                      # (whoever is hungry still finds something to eat)
        self.assertEqual(engine.no_work(s, rules), "dark")
        self.assertIn("By the town's custom all work is laid down when it gets dark.", minds.situation(s, rules, "b1"))
        s["tick"] -= 2
        self.assertEqual((engine.no_work(s, rules), ids(s, rules, "b1")), ("", have))      # a minute before, everything is on offer
        to(s, rules, RULES["night"][1], day=4)
        self.assertTrue(engine.after_dark(s, rules))                            # until morning
        engine.step(s, rules)
        self.assertFalse(engine.after_dark(s, rules))
        # the night's rest: a little better for everyone
        gained = {}
        for custom in (False, True):
            s2, r2 = town()
            if custom:
                keep(s2, "dusk")
            to(s2, r2, 60, day=3)
            home(s2)
            before = s2["bots"]["b1"]["energy"]
            steps(s2, r2, 60)
            gained[custom] = s2["bots"]["b1"]["energy"] - before
        self.assertAlmostEqual(gained[True], gained[False] * CAT["kinds"]["dusk"]["rest"], places=2)

    def test_whoever_is_at_work_lays_it_down_when_the_time_comes(self):
        s, rules = self.working()
        keep(s, "dusk")
        cx, cy = s["center"]
        dusk = RULES["night"][0] - CAT["kinds"]["dusk"]["from"]
        to(s, rules, dusk - 4, day=3)
        A, B, C, D = (s["bots"][k] for k in ("b1", "b2", "b3", "b4"))
        A.update(pos=[cx + 9, cy], task={"kind": "wall", "arg": "0", "path": [], "left": 1, "wait": 0})                          # at the wall
        B.update(pos=list(s["buildings"]["h80"]["pos"]), task={"kind": "help", "arg": "h80", "path": [], "left": 1, "wait": 0})  # on a site
        C.update(pos=[cx + 4, cy - 4], pack={}, task={"kind": "gather", "arg": "food", "path": [], "left": 90, "wait": 0, "spot": [cx + 4, cy - 4], "got": 0})      # picking berries
        D.update(pos=[cx + 4, cy + 4], pack={}, task={"kind": "gather", "arg": "wood", "path": [], "left": 90, "wait": 0, "spot": [cx + 4, cy + 4], "got": 0})      # felling a tree
        steps(s, rules, 3)
        self.assertEqual([b["task"]["kind"] for b in (A, B, C, D)], ["wall", "help", "gather", "gather"])       # a minute before dark: all at it
        self.assertNotIn("quiet", server.frame(s, rules))
        steps(s, rules, 22)
        self.assertEqual(engine.no_work(s, rules), "dark")
        self.assertEqual((A["task"], B["task"], D["task"]), (None, None, None))                 # within twenty minutes the work is laid down: they choose anew
        self.assertEqual((C["task"] or {}).get("arg"), "food")                                  # (whoever is seeing to food goes on)
        self.assertEqual(server.frame(s, rules)["quiet"], "dark")                               # and the page is told
        # on the day of rest the same, but for the fields
        s2, r2 = self.working()
        keep(s2, "restday")
        to(s2, r2, 600, day=4)
        E, F = s2["bots"]["b1"], s2["bots"]["b2"]
        E.update(pos=[s2["center"][0] + 9, s2["center"][1]], task={"kind": "wall", "arg": "0", "path": [], "left": 1, "wait": 0})
        F.update(pos=list(s2["buildings"]["h81"]["pos"]), task={"kind": "farm", "arg": "h81", "path": [], "left": 60, "wait": 0})
        steps(s2, r2, 21)
        self.assertEqual((E["task"], (F["task"] or {}).get("kind"), server.frame(s2, r2)["quiet"]), (None, "farm", "rest"))

    def test_on_winter_nights_they_keep_watch_by_turns(self):
        s, rules = town()
        tower(s)
        ahead = CAT["kinds"]["nightwatch"]["ahead"]
        winter(s, rules, RULES["night"][0] - ahead, day=2)
        s["beasts"] = {}
        engine.step(s, rules)
        self.assertEqual(engine.watch_turn(s, rules), [])                       # a town without the custom: nobody's turn
        self.assertFalse([b for b in s["bots"] if "watch" in ids(s, rules, b)])
        keep(s, "nightwatch")
        turn = engine.watch_turn(s, rules)
        grown = [b["id"] for b in engine.grown(s, rules)]
        self.assertEqual(turn, [grown[2 % len(grown)]])                         # the third night: the third of them
        me = turn[0]
        self.assertEqual([b for b in sorted(s["bots"]) if "watch" in ids(s, rules, b)], [me])       # it is offered to that one, and to nobody else
        opt = next(o for o in engine.options(s, rules, me) if o["id"] == "watch")
        his = botlib.pro(s["bots"][me])["his"]
        self.assertEqual(opt["text"], f"keep watch at the tower tonight: it is {his} turn by the town's custom, and wolves turn back at once from a town that stands ready")
        self.assertEqual(minds.kind_text("watch", [opt], s["bots"][me]), f"go and keep watch at the tower tonight: it is {his} turn, by the town's custom")
        self.assertGreater(minds.weigh(s, rules, s["bots"][me], opt), 59)
        s["tick"] -= 2
        self.assertEqual(engine.watch_turn(s, rules), [])                       # not before the evening
        s["tick"] += 2 + ahead // 2
        self.assertEqual(engine.watch_turn(s, rules), [me, grown[3 % len(grown)]])      # whoever comes next may go, should that one not have gone
        self.assertEqual(engine.watch_turn(dict(s, tick=DAY * 3 + 1300), rules)[0], grown[3 % len(grown)])       # the next night: the next one
        rules2 = dict(rules, first_season=0)
        self.assertEqual(engine.watch_turn(s, rules2), [])                      # (in spring nobody stands at the tower)
        # the one whose turn it is goes; the others sleep; a pack that comes turns back at once, and nobody is woken
        s["tick"] -= ahead // 2
        engine.command(s, rules, {"bot": me, "intent": "watch"})
        home(s, but=(me,))
        events = steps(s, rules, ahead + 4)
        came = [e for e in kinds(events, "wolves") if e["what"] == "came"]
        self.assertEqual([e.get("ready") for e in came], [True])
        self.assertEqual([(e["what"], e["bot"]) for e in kinds(events, "wolves") if e["what"] == "turned"], [("turned", me)])
        self.assertTrue(all(b["task"] and b["task"]["kind"] == "rest" for k, b in s["bots"].items() if k != me))       # the town slept through it

    def test_near_the_town_a_felled_tree_is_planted_anew(self):
        s, rules = town()
        cx, cy = s["center"]
        near, far = [cx + 5, cy + 5], [cx + CAT["kinds"]["replant"]["near"] + 3, cy]
        for spot in (near, far):
            s["nodes"][f"{spot[0]},{spot[1]}"] = {"kind": "tree", "stock": 1, "back": 0}
        for key in [k for k, n in s["nodes"].items() if n["kind"] == "tree" and k not in (f"{near[0]},{near[1]}", f"{far[0]},{far[1]}")]:
            del s["nodes"][key]
        regrow = RULES["nodes"]["tree"]["regrow"]

        def fell(spot, custom):
            s2 = json.loads(json.dumps(s))
            if custom:
                keep(s2, "replant")
            engine._memo.clear()
            s2["bots"]["b1"].update(pos=[spot[0] - 1, spot[1]], pack={})
            events = do(s2, rules, "b1", "gather:wood")
            done = [e for e in kinds(events, "done") if e["what"] == "gather"][0]
            node = s2["nodes"][f"{spot[0]},{spot[1]}"]
            return node["stock"], node["back"] - done["t"], done.get("planted", False), minds.lately(events, s2, "b1")
        self.assertEqual(fell(near, False), (0, regrow, False, "cut wood"))
        self.assertEqual(fell(near, True), (0, int(regrow * CAT["kinds"]["replant"]["regrow"]), True, "felled a tree and planted a young one in its place"))
        self.assertEqual(fell(far, True), (0, regrow, False, "cut wood"))           # out in the forest a tree comes back in its own time

    def test_a_feast_at_every_full_moon_while_the_store_holds_enough(self):
        s, rules = town()
        full = next(d for d in range(1, 20) if engine.clock(dict(s, tick=DAY * d + 1020), rules)["moon"] == 4 and engine.clock(dict(s, tick=DAY * d + 1020), rules)["season"] == "spring"
                    and d % RULES["season_days"] != 0)
        to(s, rules, RULES["assembly"]["at"], day=full)
        self.assertIsNone(engine.feast_today(s, rules))
        keep(s, "moonfeast")
        self.assertEqual(engine.feast_today(s, rules), "the feast of the full moon")
        self.assertIsNone(engine.feast_today(dict(s, tick=s["tick"] + DAY), rules))        # the day after: an evening like any other
        s["buildings"]["h71"]["goods"]["food"] = CAT["kinds"]["moonfeast"]["food"] * len(s["bots"]) - 1
        self.assertIsNone(engine.feast_today(s, rules))                         # not on an empty store
        s["buildings"]["h71"]["goods"]["food"] = 80
        for b in s["bots"].values():
            b.update(task=None, hunger=30.0, energy=90.0)
        bell = kinds(steps(s, rules, 1), "bell")
        self.assertEqual([(e.get("kind"), e.get("name")) for e in bell], [("feast", "the feast of the full moon")])
        self.assertEqual(story.town(_Rec(), s, rules)["feast"], "the feast of the full moon")
        for b in sorted(s["bots"]):
            engine.command(s, rules, {"bot": b, "intent": "attend"})
        events = steps(s, rules, 140)
        feast = kinds(events, "feast")
        self.assertEqual([(e["name"], e["ate"] > 0) for e in feast], [("the feast of the full moon", True)])
        self.assertTrue(all(b["feel"] and b["feel"][0] == "merry" for k, b in s["bots"].items() if k in feast[0]["there"]))

    def test_strangers_are_welcome_or_sent_on(self):
        yes = {}
        for custom in ("", "welcome", "sendon"):
            s, rules = town()
            if custom:
                keep(s, custom)
            votes = [len(engine.welcome(dict(s, tick=DAY * d + 1040), rules, sorted(s["bots"]))[0]) for d in range(40)]
            yes[custom] = sum(votes) / (40 * len(s["bots"]))
        self.assertGreater(yes["welcome"], yes[""] + 0.15)
        self.assertLess(yes["sendon"], yes[""] - 0.2)
        self.assertGreater(yes["sendon"], 0.2)                                  # (a custom sways everyone; it does not decide for them)
        s, rules, g = waiting(7)
        self.assertNotIn("custom", minds.room_for(s, rules, g))
        keep(s, "welcome")
        self.assertTrue(minds.room_for(s, rules, g).endswith(" By the town's custom whoever comes as a stranger and asks to stay is welcome."))
        del s["laws"]["welcome"]
        keep(s, "sendon")
        self.assertTrue(minds.room_for(s, rules, g).endswith(" By the town's custom it stays as small as it is: a stranger is given a meal and good wishes, and walks on."))


class _Rec:
    """A record that holds nothing (story.town asks it who stands out)."""
    lock = threading.Lock()

    class db:
        class rows(list):
            fetchall = lambda self: []
            fetchone = lambda self: None

        @classmethod
        def execute(cls, *a, **k):
            return cls.rows()

    def events(self, *a, **k):
        return []

    def rules(self):
        return RULES


class StandIn(unittest.TestCase):
    def test_a_town_without_a_tiiny_proposes_and_votes_by_who_they_are(self):
        s, rules = town()
        self.assertIsNone(engine.propose(s, rules))                             # no assembly, nothing proposed
        got = {}
        for day in range(2, 30):
            s2 = json.loads(json.dumps(s))
            engine._memo.clear()
            s2["tick"] = DAY * day
            assembled(s2, rules)
            cmd = engine.propose(s2, rules)
            self.assertEqual(cmd, engine.propose(s2, rules))                    # the same evening, the same proposal
            if cmd:
                there = [k for k in sorted(s2["bots"]) if engine.attending(s2, s2["bots"][k])]
                self.assertIn(cmd["bot"], there)
                self.assertEqual(sorted(cmd["yes"] + cmd["no"]), there)         # everyone who stands there has a say, the proposer for it
                self.assertIn(cmd["bot"], cmd["yes"])
                self.assertIn(cmd["law"], [o["id"] for o in engine.offers(s2, rules, cmd["bot"])])
                self.assertEqual(cmd["custom"], engine.law_text(rules, cmd["law"], "text", engine.law_colour(s2, rules, cmd["law"], cmd["bot"])))
                ev = engine.command(s2, rules, cmd)
                self.assertEqual((ev[0]["k"], ev[0]["law"], ev[0]["kept"]), ("custom", cmd["law"], len(cmd["yes"]) > len(cmd["no"])))
                self.assertIsNone(engine.propose(s2, rules))                    # one evening, one proposal
                got[day] = (cmd["law"], ev[0]["kept"])
        self.assertTrue(8 <= len(got) <= 20, got)                               # on about every second evening
        self.assertGreaterEqual(len({k for k, _ in got.values()}), 4)           # and not always the same one
        self.assertTrue(any(kept for _, kept in got.values()) and any(not kept for _, kept in got.values()), got)

    def test_the_stand_in_mind_sends_it_once_the_assembly_has_stood_a_while(self):
        s, rules = town()
        day = next(d for d in range(2, 30) if self._would(s, rules, d))
        s["tick"] = DAY * day
        assembled(s, rules)
        mind = minds.Scripted(7)
        sent = []
        for _ in range(40):
            cmds = mind.pending(s, rules)
            sent += [c for c in cmds if "custom" in c]
            for c in cmds:
                engine.command(s, rules, c)
            engine.step(s, rules)
            if not s.get("assembly"):
                break
        self.assertEqual(len(sent), 1)
        self.assertEqual(sorted(s["laws"]) if len(sent[0]["yes"]) > len(sent[0]["no"]) else [], [sent[0]["law"]] if len(sent[0]["yes"]) > len(sent[0]["no"]) else [])
        self.assertIsNone(s.get("assembly"))                                    # counted, seen for a while, and then they went home

    def _would(self, s, rules, day):
        s2 = json.loads(json.dumps(s))
        engine._memo.clear()
        s2["tick"] = DAY * day
        assembled(s2, rules)
        return bool(engine.propose(s2, rules))

    def test_one_who_dislikes_a_custom_proposes_to_give_it_up(self):
        s, rules = town()
        for b in s["bots"].values():
            b["traits"].update(hardworking=0.95, sociable=0.05)                 # a town of the tireless, with a day of rest it was talked into
        keep(s, "restday", t=0)
        for key in ("dusk", "replant", "lanterns", "flowers"):                  # (and as many customs as it can keep: nothing new is on offer)
            keep(s, key, t=DAY * 8)
        day = next(d for d in range(8, 40) if self._would(s, rules, d))
        s["tick"] = DAY * day
        assembled(s, rules)
        cmd = engine.propose(s, rules)
        self.assertEqual((cmd.get("drop"), "law" in cmd, cmd["custom"]), ("restday", False, "We give up our custom: “We rest on every fifth day, and do no work for the town then.”"))
        self.assertGreater(len(cmd["yes"]), len(cmd["no"]))
        e = engine.command(s, rules, cmd)[0]
        self.assertEqual((e["kept"], e["ended"], "restday" in s["laws"]), (True, ["restday"], False))


class Told(unittest.TestCase):
    def test_the_models_read_what_bears_on_them(self):
        s, rules = town()
        keep(s, "lanterns", t=5, text="We hang a light by every door.")
        keep(s, "restday", t=9, text="We rest on every fifth day.")
        s["customs"] = ["We greet the sun together."]
        choice, written = minds.situation(s, rules, "b1"), minds.situation(s, rules, "b1", full=True)
        self.assertIn("The town's customs: We greet the sun together.", choice)                 # whoever only chooses reads the customs that are words (the others act by themselves)
        self.assertNotIn("light by every door", choice)
        self.assertIn("The town's customs: We hang a light by every door. We rest on every fifth day. We greet the sun together.", written)     # whoever writes reads them all, oldest first
        self.assertIn("The town's customs: We hang a light by every door. We rest on every fifth day. We greet the sun together.", society.about(s, rules, "b1"))
        self.assertEqual(minds.customs_told(dict(s, customs=[], laws={}), rules, True), "")

    def test_whoever_chooses_reads_how_many_places_are_known_not_each_of_them(self):
        s, rules = town()
        marks = sorted(s["marks"])
        for i, mid in enumerate(marks[:3]):
            s["marks"][mid]["found"] = {"by": "b1", "t": 10 + i}
        s["marks"][marks[0]]["name"] = "Mossy Hollow"
        choice, written = minds.situation(s, rules, "b1"), minds.situation(s, rules, "b1", full=True)
        self.assertIn("Out there the town knows of 3 places.", choice)
        self.assertNotIn("Mossy Hollow", choice)
        self.assertIn("Out there the town knows of Mossy Hollow, the ", written)
        self.assertLess(len(choice), len(written) - 100)
        s["marks"][marks[1]].pop("found"); s["marks"][marks[2]].pop("found")
        self.assertIn("Out there the town knows of one place.", minds.situation(s, rules, "b1"))

    def test_what_became_of_a_proposal_in_words(self):
        e = {"bot": "b1", "text": "We rest every fifth day.", "kept": True, "law": "restday", "does": "Every fifth day is a day of rest."}
        self.assertEqual(minds.custom_told(e, "Mina"), "The town took up a custom that Mina proposed: “We rest every fifth day.”")
        self.assertEqual(minds.custom_told(dict(e, kept=False), "Mina"), "Mina proposed a custom, “We rest every fifth day.”, and the town said no")
        self.assertEqual(minds.custom_told(e, mine=True), "The town took up the custom I proposed: “We rest every fifth day.”")
        gone = {"bot": "b1", "text": "We work every day again.", "kept": False, "drop": "restday", "was": "We rest every fifth day."}
        self.assertEqual(minds.custom_told(gone, mine=True), "I proposed that the town give up its custom “We rest every fifth day”, and the town kept it")
        self.assertEqual(minds.custom_told(dict(gone, kept=True), mine=True), "I proposed that the town give up its custom “We rest every fifth day”, and it did")


class OwnWords(unittest.TestCase):
    def test_the_proposers_sentence_stands_when_it_says_it(self):
        law = {"law": "dusk", "text": "PLAIN", "gist": CAT["kinds"]["dusk"]["gist"]}
        self.assertEqual(society.own_words("We drop our work when the dark falls so we can wake with strength.", law), "We drop our work when the dark falls so we can wake with strength.")
        self.assertEqual(society.own_words("We must stop working when the sun goes down", law), "We must stop working when the sun goes down.")       # a short one that only lacks its full stop gets it
        self.assertEqual(society.own_words("we stop work at dark", law), "we stop work at dark.")      # (some of them write without capitals: that is their manner, and it stands since 7.1)
        for other in ("We share our food with whoever is hungry.", "", "Stop working at dark!", "Well, stop working at dark.", "We lay down our tools at dark and then we go home and sleep and wake and then we do it all again and"):
            self.assertEqual(society.own_words(other, law), "PLAIN", other)     # about something else, nothing at all, not begun with “We”, cut off in the middle
        self.assertFalse(society.says("We share our food with whoever is hungry.", CAT["kinds"]["lanterns"]["gist"]))      # (“hungry” is not “hung”)
        self.assertTrue(society.says("We light a lantern by each door.", CAT["kinds"]["lanterns"]["gist"]))

    def test_a_proposal_to_give_one_up_has_to_say_so(self):
        drop = {"drop": "restday", "was": "We rest on every fifth day.", "text": "PLAIN", "gist": "that the town give up one of its customs: “We rest on every fifth day.”"}
        for said in ("We should stop resting every fifth day.", "We have rested enough, let us work every day again.", "We no longer need a day of rest.", "We can drop the watch at the tower.", "We should give this custom up"):
            self.assertNotEqual(society.own_words(said, drop), "PLAIN", said)
        for said in ("We rest on every fifth day, and do no work for the town then.", "We paint every door and shutter in the town red."):      # (the old custom said over again: seen on a Tiiny)
            self.assertEqual(society.own_words(said, drop), "PLAIN", said)


class Words(WithThoughts):
    """On a Tiiny: the proposer is asked which custom, the writer finds the words, the voters read what it would change."""
    def at_evening(self, state, want=""):
        """The evening of a day on which `want` is among the customs on offer (which of those that fit come up changes from day to day)."""
        cx, cy = state["center"]
        for i, (kind, at) in enumerate((("meeting_place", (3, 0)), ("shelter", (-3, 0)), ("shelter", (-5, 2)), ("shelter", (-5, -2)))):
            state["buildings"][f"h90{i}"] = {"id": f"h90{i}", "kind": kind, "pos": [cx + at[0], cy + at[1]], "done": True, "progress": 999.0, "by": "b1", "since": 0, "name": "", "touched": 0}
        for b in state["bots"].values():
            b.update(hunger=10.0, energy=90.0)
        engine._memo.clear()
        day = next(d for d in range(1, 60) if not want or want in [o["id"] for o in engine.offers(dict(state, tick=DAY * d + RULES["assembly"]["at"] + 20), RULES, "b1")])
        state["tick"] = DAY * day + RULES["assembly"]["at"] - 3
        self.day = day

    def held(self, town, ticks=160):
        out = []
        for _ in range(ticks):
            out += town.turn()
            if [e for e in out if e["k"] == "dispersed"]:
                break
        return out

    def test_the_proposer_chooses_one_that_counts_and_the_town_votes_on_what_it_would_change(self):
        self.fake.lean = {"attend": 400, "lanterns": 400}
        town = self.town(arrange=lambda state: self.at_evening(state, "lanterns"))
        s = town.state
        events = self.held(town)
        custom = kinds(events, "custom")
        self.assertEqual(len(custom), 1, [e["k"] for e in events if e["k"] in ("bell", "assembly", "custom", "dispersed")])
        e = custom[0]
        self.assertEqual((e["law"], e["kept"], e["does"], sorted(s["laws"])), ("lanterns", True, "A lantern burns at every door at night.", ["lanterns"]))
        self.assertEqual(e["text"], "We hang a lantern at every door.")         # (the writer's sentence was about something else: the catalogue's plain words stand)
        self.assertEqual(s["customs"], [])
        asked = [r["body"] for r in self.fake.asked("/v1/systemone") if "may propose a custom" in json.dumps(r["body"]["questions"])]
        self.assertEqual(len(asked), 1)                                         # one question to the model that weighs things: which custom
        q = asked[0]["questions"]["q"]
        name = s["bots"][e["bot"]]["name"]
        self.assertEqual(q["instructions"], minds.WHICH_CUSTOM.format(name=name, **botlib.pro(s["bots"][e["bot"]])))
        self.assertIn("that a lantern be hung at every door, so that the town is lit at night", q["criteria"].values())
        self.assertEqual(q["criteria"]["own"], f"something else: a custom of {botlib.pro(s['bots'][e['bot']])['his']} own making")
        self.assertNotIn("The others in the town", asked[0]["state"])           # (it reads what a chooser reads)
        told = [c["messages"][1]["content"] for c in self.chats() if "wants to propose a custom to everyone" in c["messages"][1]["content"]]
        self.assertEqual(len(told), 1)
        self.assertIn(f"{name} wants to propose a custom to everyone: that a lantern be hung at every door, so that the town is lit at night. What does {name} say, aloud, to everyone?", told[0])
        votes = [r["body"]["questions"]["q"]["instructions"] for r in self.fake.asked("/v1/systemone") if "proposes a custom for the whole town" in json.dumps(r["body"]["questions"])]
        opened = kinds(events, "assembly")[0]
        self.assertEqual(len(votes), len(opened["there"]) - 1)
        self.assertTrue(all("“We hang a lantern at every door.” It would mean this: A lantern burns at every door at night. Does " in v for v in votes), votes[0])
        loud = [c["messages"][1]["content"] for c in self.chats() if "answer, loudly" in c["messages"][1]["content"]]
        self.assertIn("has just proposed a custom for everyone: “We hang a lantern at every door.” It would mean this: A lantern burns at every door at night.", loud[0])
        said = [x for x in kinds(events, "say") if x.get("to") == "all"]
        self.assertEqual(said[0]["text"], "We hang a lantern at every door.")
        # the story tells it with its assembly, and what it changes; the Town card lists it; the page draws it
        card = [c for c in story.cards(town.record, town.record.first_tick(), s["tick"]) if c["kind"] == "assembly"][0]
        self.assertEqual((card["law"], card["does"], card["kept"], card["text"]), ("lanterns", "A lantern burns at every door at night.", True, "We hang a lantern at every door."))
        shown = story.town(town.record, s, RULES)
        self.assertEqual([(c["key"], c["text"], c["does"], c["by"], c["look"]) for c in shown["laws"]], [("lanterns", "We hang a lantern at every door.", "A lantern burns at every door at night.", e["bot"], True)])
        self.assertEqual(shown["customs"], [])
        self.assertEqual(server.frame(s, RULES)["laws"], {"lanterns": 1})
        self.assertNotIn("laws", server.frame(town.record.state_at(opened["t"]), RULES))        # (the past shows the town as it was before)
        mem = [m["text"] for m in self.thoughts.memory.recent(e["bot"], s["tick"], kinds=["event"])]
        self.assertIn("The town took up the custom I proposed: “We hang a lantern at every door.”", mem)
        facts = self.thoughts._day_facts(s, RULES, self.day, {b["id"]: b["name"] for b in s["bots"].values()})
        self.assertTrue([f for f in facts if f.startswith(f"The town took up a custom that {name} proposed: “We hang a lantern at every door.” (") and f.endswith("From then on: A lantern burns at every door at night.")], facts)
        self.assertEqual(engine.digest(town.record.latest()), engine.digest(s))

    def test_the_writers_own_words_stand_when_they_say_it(self):
        self.fake.lean = {"attend": 400, "lanterns": 400}
        self.fake.say = "We light a lantern by each door when night falls."
        town = self.town(arrange=lambda state: self.at_evening(state, "lanterns"))
        s = town.state
        events = self.held(town)
        e = kinds(events, "custom")[0]
        self.assertEqual((e["law"], e["text"], s["laws"]["lanterns"]["text"]), ("lanterns", "We light a lantern by each door when night falls.", "We light a lantern by each door when night falls."))

    def test_on_an_evening_without_an_offer_the_proposer_is_not_asked_which(self):
        self.fake.lean = {"attend": 400}

        def arrange(state):
            self.at_evening(state)
            day = next(d for d in range(1, 60) if engine._noise(state["seed"], 7103, d) >= CAT["chance"])
            state["tick"] = DAY * day + RULES["assembly"]["at"] - 3
        town = self.town(arrange=arrange)
        events = self.held(town)
        e = kinds(events, "custom")[0]
        self.assertEqual((e["text"], "law" in e), ("We share our food with whoever is hungry.", False))       # a custom of its own making, as before
        self.assertFalse([r for r in self.fake.asked("/v1/systemone") if "may propose a custom" in json.dumps(r["body"]["questions"])])

    def given_up(self, yes, say=None):
        """The town keeps a day of rest that someone has had enough of; everyone is asked whether to keep it (the tests' Tiiny says yes to that with odds `yes`)."""
        self.fake.lean = {"attend": 400, "drop:restday": 400}
        self.fake.yes = yes
        self.fake.say = say

        def arrange(state):
            self.at_evening(state, "lanterns")
            for b in state["bots"].values():
                b["traits"].update(hardworking=0.95, sociable=0.05)             # nobody here is a friend of a day of rest: whoever proposes may propose to end it
            state["age"] = 1
            state["laws"] = {"restday": {"t": state["tick"] - DAY * 9, "by": "b2", "text": "We rest on every fifth day."}}
        town = self.town(arrange=arrange)
        return town, self.held(town)

    def test_a_custom_put_to_the_vote_again_is_given_up_when_most_do_not_want_to_keep_it(self):
        town, events = self.given_up(0.02)
        s = town.state
        e = kinds(events, "custom")[0]
        self.assertEqual((e["drop"], e["kept"], e["ended"], e["was"], s["laws"]), ("restday", True, ["restday"], "We rest on every fifth day.", {}))
        self.assertEqual(e["text"], "We give up our custom: “We rest on every fifth day.”")        # (the writer found no words that say so: the plain ones stand)
        self.assertEqual(e["no"], 0)
        told = [c["messages"][1]["content"] for c in self.chats() if "has had enough of it" in c["messages"][1]["content"]]
        self.assertEqual(len(told), 1)
        self.assertIn("The town keeps this custom: “We rest on every fifth day.”", told[0])
        self.assertIn("that starts with “We” and says that this custom should end.", told[0])
        votes = [r["body"]["questions"]["q"]["instructions"] for r in self.fake.asked("/v1/systemone") if "put to the vote again" in json.dumps(r["body"]["questions"])]
        self.assertEqual(len(votes), e["yes"] - 1)
        self.assertTrue(all(v.endswith("want the town to keep this custom?") for v in votes))
        loud = [c["messages"][1]["content"] for c in self.chats() if "answer, loudly" in c["messages"][1]["content"]]
        self.assertIn("has just proposed that the town give up one of its customs: “We rest on every fifth day.” (Until now: Every fifth day is a day of rest", loud[0])
        card = [c for c in story.cards(town.record, town.record.first_tick(), s["tick"]) if c["kind"] == "assembly"][0]
        self.assertEqual((card["drop"], card["was"], card["kept"], card["ended"]), ("restday", "We rest on every fifth day.", True, ["restday"]))
        mem = [m["text"] for m in self.thoughts.memory.recent(e["bot"], s["tick"], kinds=["event"])]
        self.assertIn("I proposed that the town give up its custom “We rest on every fifth day”, and it did.", mem)

    def test_and_kept_when_most_want_to_keep_it(self):
        town, events = self.given_up(0.98, say="We should stop resting on every fifth day.")
        s = town.state
        e = kinds(events, "custom")[0]
        self.assertEqual((e["drop"], e["kept"], e["ended"], e["yes"], "restday" in s["laws"]), ("restday", False, [], 1, True))
        self.assertEqual(e["text"], "We should stop resting on every fifth day.")                 # (the proposer's own words: they say that it should end)
        self.assertEqual(s["laws"]["restday"]["voted"], e["t"])                 # and it is not voted on again for a while

    def test_one_of_its_own_making_is_still_proposed_when_the_proposer_chooses_so(self):
        self.fake.lean = {"attend": 400}                                        # (asked which custom, the tests' Tiiny leans to one of its own unless told otherwise)
        town = self.town(arrange=lambda state: self.at_evening(state, "lanterns"))
        s = town.state
        events = self.held(town)
        e = kinds(events, "custom")[0]
        self.assertEqual((e["text"], e["kept"], "law" in e, s["customs"], s.get("laws")), ("We share our food with whoever is hungry.", True, False, ["We share our food with whoever is hungry."], None))
        asked = [r for r in self.fake.asked("/v1/systemone") if "may propose a custom" in json.dumps(r["body"]["questions"])]
        self.assertEqual(len(asked), 1)                                         # it was asked, and chose a custom of its own making

    def test_a_town_that_only_chooses_decides_on_customs_that_count_too(self):
        self.fake.lean = {"attend": 400, "flag": 400}
        rec, state = record.Record.create(os.path.join(self.dir.name, "silent.db"), 4, RULES)
        self.addCleanup(rec.close)
        self.at_evening(state, "flag")
        rec._snapshot(state)
        town = runner.Town(rec, state, minds.OnTiiny(self.sched, seed=4))        # no thoughts: nobody writes
        events = self.held(town)
        custom = kinds(events, "custom")
        self.assertEqual(len(custom), 1)
        e = custom[0]
        colour = engine.law_colour(state, RULES, "flag", e["bot"])
        self.assertEqual((e["law"], e["text"], e["colour"]), ("flag", f"We fly a {colour} flag over our meeting place and our towers.", colour))
        self.assertEqual(e["yes"] + e["no"], len(kinds(events, "assembly")[0]["there"]))
        self.assertFalse(self.chats())                                          # no words were written for it
        self.assertEqual(server.frame(state, RULES)["laws"], {"flag": colour})

    def test_a_single_custom_on_offer_is_proposed_without_a_question(self):
        self.fake.lean = {"attend": 400}
        rec, state = record.Record.create(os.path.join(self.dir.name, "one.db"), 4, RULES)
        self.addCleanup(rec.close)
        self.at_evening(state, "flag")
        rec._snapshot(state)
        town, offers = runner.Town(rec, state, minds.OnTiiny(self.sched, seed=4)), engine.offers
        with mock.patch.object(engine, "offers", lambda *a: [o for o in offers(*a) if o["id"] == "flag"]):
            events = self.held(town)
        self.assertEqual([e["law"] for e in kinds(events, "custom")], ["flag"])      # (asked to choose among one, the Tiiny answered 400, and nothing was proposed that evening)
        asked = [q for r in self.fake.asked("/v1/systemone") for q in r["body"]["questions"].values()]
        self.assertFalse([q for q in asked if "may propose a custom" in q["instructions"]])
        self.assertTrue([q for q in asked if "Does" in q["instructions"] and "agree" in q["instructions"]])      # the others are still asked what they think of it


class Before(unittest.TestCase):
    def test_a_world_from_before_gets_the_catalogue_and_keeps_its_customs(self):
        with tempfile.TemporaryDirectory() as d:
            old = still(RULES)
            del old["laws"]
            rec, state = record.Record.create(os.path.join(d, "old.db"), 4, old)
            try:
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '20')")
                state["customs"].append("We greet the sun together.")
                rec._snapshot(state)
                self.assertNotIn("laws", rec.rules())
                self.assertEqual(engine.laws(state, rec.rules()), {})
                self.assertEqual(engine.offers(state, rec.rules(), "b1"), [])
                self.assertEqual(engine.no_work(state, rec.rules()), "")
                self.assertTrue(rec.engine_changed(host.RULES))
                rules = rec.rules()
                self.assertEqual((rules["laws"], rules["since"]["laws"]), (RULES["laws"], rec.last_tick()))
                self.assertEqual(state["customs"], ["We greet the sun together."])
                # what it is given holds from that moment on: its past plays as it was
                state["laws"] = {"dusk": {"t": 0, "by": "b1", "text": "We lay down our work when it gets dark."}}
                early = dict(state, tick=rules["since"]["laws"] - 1)
                self.assertEqual((engine.laws(early, rules), engine.laws(state, rules) == state["laws"]), ({}, True))
            finally:
                rec.close()

    def test_a_town_card_and_a_picture_without_customs_say_nothing_of_them(self):
        s, rules = town()
        self.assertNotIn("laws", server.frame(s, rules))
        self.assertEqual(story.town(_Rec(), s, rules)["laws"], [])
        keep(s, "doors", colour="green")
        keep(s, "restday", t=3)
        self.assertEqual(server.frame(s, rules)["laws"], {"doors": "green"})     # only what changes its looks is the picture's business
        self.assertEqual([(c["key"], c["look"], c["colour"]) for c in story.town(_Rec(), s, rules)["laws"]], [("doors", True, "green"), ("restday", False, "")])


if __name__ == "__main__":
    unittest.main()
