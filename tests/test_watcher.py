"""Whoever watches (engine 25): a deed a day from outside the world (rain, a clear sky, a gift by the fire, a sign),
what the town comes to believe, the wishes a believer speaks and how they are answered, the shrine, the customs
about it, the name the town gives, and a town from before that is given all this when it is opened."""
import json, os, tempfile, unittest
from town import bots as botlib
from town import engine, host, minds, record
from tests.test_growth import still, world, stands, village, ids, hours, RULES
from tests.test_life import sleep, to
from tests.test_wild import steps
from tests.test_laws import keep, offered, town
from tests.test_thoughts import WithThoughts
from town import runner, server, society, story
import threading, urllib.error, urllib.request

W = RULES["watcher"]
DAY, BLOCK = RULES["day"], engine.BLOCK
SKY = {"wet": 0.0, "cold": 1.0, "storm": 1.0}


def kinds(events, k):
    return [e for e in events if e["k"] == k]


def under_a_sky(seed=7, maker=village):
    """A village under a sky that changes (the tests' usual world has none)."""
    s, rules = maker(seed)
    rules["weather"] = dict(SKY)
    engine._memo.clear()
    return s, rules


def a_dry_hour(s, rules, sky=("clear", "cloudy"), start=1):
    """Set the clock to a morning hour at which the sky is of one of these kinds; returns the tick."""
    for block in range(start * DAY // BLOCK, 400 * DAY // BLOCK):
        t = block * BLOCK + 5
        if 480 <= t % DAY < 900 and engine.weather(s, rules, t)["sky"] in sky:
            s["tick"] = t
            engine._memo.clear()
            return t
    raise AssertionError("no such hour in four hundred days")


def believing(s, level=0.9, but=()):
    for b in s["bots"].values():
        if b["id"] not in but:
            b["belief"] = level
    s.setdefault("watch", {"deeds": 3, "day": -1, "today": 0, "skies": [], "wishes": [], "next": 1, "name": ""})["deeds"] = 3
    engine._memo.clear()


class Rules(unittest.TestCase):
    def test_the_rules_say_what_a_deed_is_and_what_can_be_asked_for(self):
        self.assertEqual(set(W["wish"]["kinds"]), set(engine.GRANTS))                      # every wish has the deed that answers it
        self.assertTrue(all(deed in engine.DEEDS and (not what or what in W["gift"]) for deed, what in engine.GRANTS.values()))
        self.assertEqual(set(engine.SEEN), {"rain", "snow", "clear", "gift", "comet", "rainbow"})
        self.assertEqual(set(minds.HAPPENED) | {"gift"}, set(engine.SEEN))                   # what the town saw, and how the models are told of it
        k = W["belief"]
        self.assertTrue(0 < k["wonders"] < W["wish"]["from"] <= k["from"] < k["sure"] <= 1)
        self.assertTrue(all(engine.whose_name(n) == n for n in W["names"]), W["names"])
        for word in ("amazed", "heard", "unheard"):
            self.assertIn(word, botlib.FEELINGS)
        self.assertIn("shrine", engine.BUILDABLE)
        self.assertEqual(RULES["titles"]["heard"]["tally"], "granted")

    def test_what_is_said_to_someone_is_kept_and_what_is_told_about_the_speaker_is_not(self):
        for text in ("You watch over us. Please let the rain fill the fields.", "Why does the sky hide its face? Give water to the fields.", "I am Miro, the Settled. Give me food for the town."):
            self.assertTrue(society.addressed(text, "Miro"), text)
        for text in ("", "Miro looks up and asks the sky for rain."):
            self.assertFalse(society.addressed(text, "Miro"), text)

    def test_a_name_someone_gives_is_a_few_words(self):
        self.assertEqual(engine.whose_name(' “The Quiet Eye.” '), "The Quiet Eye")
        self.assertEqual(engine.whose_name("the One-Who-Listens"), "the One-Who-Listens")
        for bad in ("", "x", "We call them: the eye, the hand and 12 others", "the Eye (I think)", "a" * 40):
            self.assertEqual(engine.whose_name(bad), "", bad)


class Deeds(unittest.TestCase):
    def test_rain_that_is_sent_falls_now_and_the_past_keeps_the_sky_it_had(self):
        s, rules = under_a_sky()
        t = a_dry_hour(s, rules)
        before = engine.weather(s, rules)["sky"]
        self.assertEqual(engine.deed_fits(s, rules, "rain"), "")
        events = engine.command(s, rules, {"deed": "rain"})
        self.assertEqual([e["k"] for e in events], ["deed", "sky"])
        self.assertEqual((events[1]["sky"], events[1]["was"], events[1]["sent"]), ("rain", before, True))
        until = events[0]["until"]
        self.assertEqual((until % BLOCK, (until - t) // BLOCK), (0, W["sky"]))               # to the end of a stretch of sky
        self.assertEqual((engine.weather(s, rules)["sky"], engine.weather(s, rules).get("sent")), ("rain", True))
        self.assertEqual(engine.weather(s, rules, t - 1)["sky"], before)                    # a moment ago it had not begun
        self.assertEqual(engine.weather(s, rules, until - 1)["sky"], "rain")
        self.assertNotIn("sent", engine.weather(s, rules, until))                            # and after its hours the sky is the world's own again
        self.assertEqual(engine.deed_fits(s, rules, "rain"), "You have done your deed for today.")
        self.assertEqual(engine.command(s, rules, {"deed": "sign"}), [])                     # one deed a day
        self.assertEqual(s["watch"]["deeds"], 1)

    def test_rain_makes_what_grows_grow(self):
        s, rules = under_a_sky()
        a_dry_hour(s, rules)
        field = stands(s, "field", (4, 4), planted=s["tick"], grown=0)
        dry = json.loads(json.dumps(s))
        engine.command(s, rules, {"deed": "rain"})
        sleep(s); sleep(dry)
        steps(s, rules, 60); engine._memo.clear(); steps(dry, rules, 60)
        self.assertGreater(field["grown"], dry["buildings"][field["id"]]["grown"])

    def test_in_winter_it_is_snow_and_a_sky_can_be_cleared(self):
        s, rules = under_a_sky()
        rules["first_season"] = 3
        t = a_dry_hour(s, rules)
        self.assertEqual(kinds(engine.command(s, rules, {"deed": "rain"}), "sky")[0]["sky"], "snow")
        self.assertEqual(engine.deed_fits(dict(s, tick=t + DAY), rules, "rain"), "It is snowing already." if engine.weather(s, rules, t + DAY)["sky"] == "snow" else "")
        s2, rules2 = under_a_sky()
        a_dry_hour(s2, rules2, sky=("rain", "storm"))
        self.assertEqual(engine.deed_fits(s2, rules2, "rain"), "It is raining already.")
        events = engine.command(s2, rules2, {"deed": "clear"})
        self.assertEqual((kinds(events, "sky")[0]["sky"], engine.weather(s2, rules2)["sky"]), ("clear", "clear"))
        self.assertEqual(engine.deed_fits(dict(s2, tick=s2["tick"] + DAY), rules2, "clear"), "The sky is clear already." if engine.weather(s2, rules2, s2["tick"] + DAY)["sky"] == "clear" else "")

    def test_a_gift_lies_by_the_fire_and_is_in_the_store(self):
        s, rules = under_a_sky()
        a_dry_hour(s, rules)
        store = s["buildings"]["h71"]
        had = store["goods"].get("food", 0)
        events = engine.command(s, rules, {"deed": "gift", "what": "food"})
        self.assertEqual((events[0]["what"], events[0]["n"], events[0]["pos"]), ("food", W["gift"]["food"], engine.hearth(s)))
        self.assertEqual(store["goods"]["food"], had + W["gift"]["food"])
        self.assertEqual((s["watch"]["gift"]["what"], s["watch"]["gift"]["pos"]), ("food", engine.hearth(s)))
        hours(s, rules, 13)
        self.assertNotIn("gift", s["watch"])                                                 # the crate is gone by the evening
        self.assertEqual(engine.command(dict(s), rules, {"deed": "gift", "what": "gold"}), [])
        # a camp without a store: into the arms of whoever is nearest
        c, crules = world(7, weather=dict(SKY))
        a_dry_hour(c, crules)
        carried = sum(b["pack"].get("wood", 0) for b in c["bots"].values())
        got = engine.command(c, crules, {"deed": "gift", "what": "wood"})[0]["n"]
        self.assertEqual(sum(b["pack"].get("wood", 0) for b in c["bots"].values()), carried + got)
        self.assertGreater(got, 0)

    def test_a_sign_is_a_comet_by_night_and_a_rainbow_by_day(self):
        s, rules = under_a_sky()
        a_dry_hour(s, rules)
        ev = engine.command(s, rules, {"deed": "sign"})[0]
        self.assertEqual((ev["sign"], s["watch"]["sign"]["kind"], ev["until"] - s["tick"]), ("rainbow", "rainbow", W["sign"]))
        to(s, rules, 30, day=s["tick"] // DAY + 1)
        steps(s, rules, 1)
        self.assertEqual(engine.command(s, rules, {"deed": "sign"})[0]["sign"], "comet")
        hours(s, rules, 4)
        self.assertNotIn("sign", s["watch"])

    def test_a_world_whose_sky_never_changes_takes_gifts_and_signs_only(self):
        s, rules = village(7)
        self.assertEqual(engine.deed_fits(s, rules, "rain"), "This world's sky never changes.")
        self.assertEqual(engine.deed_fits(s, rules, "gift", "food"), "")
        old = still()
        del old["watcher"]
        engine._memo.clear()
        o = engine.new_world(7, old)
        self.assertEqual((engine.deed_fits(o, old, "sign"), engine.command(o, old, {"deed": "sign"})), ("This world knows no deeds.", []))


class Belief(unittest.TestCase):
    def test_whoever_sees_a_deed_believes_a_little_more_and_whoever_sleeps_only_hears_of_it(self):
        s, rules = under_a_sky()
        a_dry_hour(s, rules)
        self.assertEqual([engine.believes(s, rules, b) for b in s["bots"].values()], [""] * len(s["bots"]))      # nothing has happened that asked for an explanation
        sleep(s, but=("b1", "b2"))
        ev = engine.command(s, rules, {"deed": "rain"})[0]
        self.assertEqual(ev["saw"], ["b1", "b2"])
        seen, told = s["bots"]["b1"]["belief"], s["bots"]["b3"]["belief"]
        self.assertTrue(0 < told < seen < W["belief"]["from"], (told, seen))
        self.assertEqual(s["bots"]["b1"]["feel"][0], "amazed")
        self.assertIn(engine.believes(s, rules, s["bots"]["b1"]), ("wonders", "no"))
        self.assertEqual(engine.believers(s, rules), (0, len(engine.grown(s, rules))))

    def test_a_gift_is_seen_by_whoever_is_near_the_fire(self):
        s, rules = under_a_sky()
        a_dry_hour(s, rules)
        at = engine.hearth(s)
        for i, b in enumerate(sorted(s["bots"].values(), key=lambda b: int(b["id"][1:]))):
            b.update(task=None, pos=[at[0] + (1 if i < 3 else 20), at[1]])
        self.assertEqual(engine.command(s, rules, {"deed": "gift", "what": "food"})[0]["saw"], ["b1", "b2", "b3"])

    def test_the_stubborn_come_to_it_slowly_and_the_curious_fast(self):
        a, b = {"traits": {"curious": 0.9, "stubborn": 0.1}}, {"traits": {"curious": 0.1, "stubborn": 0.9}}
        engine._moved(a, 0.2); engine._moved(b, 0.2)
        self.assertGreater(a["belief"], 0.2); self.assertLess(b["belief"], 0.2)
        engine._moved(a, -5); engine._moved(b, 5)
        self.assertEqual((a["belief"], b["belief"]), (0.0, 1.0))

    def test_it_fades_with_the_days_unless_the_town_keeps_it(self):
        s, rules = under_a_sky(maker=town)
        believing(s, 0.6)
        sleep(s)
        to(s, rules, 0, day=5); steps(s, rules, 1)
        self.assertAlmostEqual(s["bots"]["b1"]["belief"], 0.6 - W["belief"]["fade"], places=3)
        stands(s, "shrine", (6, 6))
        keep(s, "offering")
        to(s, rules, 0, day=6); steps(s, rules, 1)
        self.assertAlmostEqual(s["bots"]["b1"]["belief"], 0.6 - W["belief"]["fade"], places=3)      # a town that leaves its share keeps what it believes
        del s["laws"]["offering"]
        keep(s, "ourselves")
        to(s, rules, 0, day=7); steps(s, rules, 1)
        self.assertAlmostEqual(s["bots"]["b1"]["belief"], 0.6 - 4 * W["belief"]["fade"], places=3)  # and one that thanks no one loses it three times as fast

    def test_a_dream_come_true_or_a_deed_makes_a_town_of_believers(self):
        s, rules = under_a_sky()
        day = a_dry_hour(s, rules) // DAY
        for i in range(4):
            a_dry_hour(s, rules, start=day + 1 + i)
            day = s["tick"] // DAY
            for b in s["bots"].values():
                b["task"] = None
            self.assertEqual(len(engine.command(s, rules, {"deed": "sign"})), 1, i)
        yes, of = engine.believers(s, rules)
        self.assertGreater(yes, of // 2)
        self.assertIn(engine.believes(s, rules, max(s["bots"].values(), key=engine.belief)), ("yes", "sure"))


class Wishes(unittest.TestCase):
    def setUp(self):
        self.s, self.rules = under_a_sky(maker=town)
        a_dry_hour(self.s, self.rules)
        believing(self.s)

    def test_only_whoever_believes_asks_and_one_of_the_town_a_day(self):
        s, rules = self.s, self.rules
        s["bots"]["b2"]["belief"] = 0.1
        self.assertEqual(engine.wish_for(s, rules, s["bots"]["b2"]), "")
        self.assertNotIn("wish", [o["group"] for o in engine.options(s, rules, "b2")])
        kind = engine.wish_for(s, rules, s["bots"]["b1"])
        self.assertIn(kind, W["wish"]["kinds"])
        opt = next(o for o in engine.options(s, rules, "b1") if o["group"] == "wish")
        self.assertEqual((opt["id"], opt["text"]), (f"wish:{kind}", f"ask whoever watches over the town for {W['wish']['kinds'][kind]}, aloud, by the fire"))
        at = engine.hearth(s)
        self.assertTrue(max(abs(opt["spot"][0] - at[0]), abs(opt["spot"][1] - at[1])) == 1)
        self.assertEqual(engine.command(s, rules, {"bot": "b1", "intent": opt["id"]})[0]["k"], "choose")
        events = steps(s, rules, 40)
        made = kinds(events, "wish")
        self.assertEqual([(e["bot"], e["kind"], e["at"], e["what"]) for e in made], [("b1", kind, "fire", W["wish"]["kinds"][kind])])
        self.assertEqual([(x["id"], x["bot"], x["what"]) for x in engine.wishes(s, rules)], [(made[0]["wish"], "b1", W["wish"]["kinds"][kind])])
        self.assertEqual(engine.wish_for(s, rules, s["bots"]["b3"]), "")                     # someone has asked today
        self.assertNotIn("wish", [o["group"] for o in engine.options(s, rules, "b3")])
        s["tick"] += DAY; engine._memo.clear()
        self.assertEqual(engine.wish_for(s, rules, s["bots"]["b1"]), "")                     # and b1 not again for a few days
        self.assertTrue(engine.wish_for(s, rules, s["bots"]["b3"]))

    def test_at_the_shrine_where_there_is_one_and_by_the_name_the_town_gave(self):
        s, rules = self.s, self.rules
        shrine = stands(s, "shrine", (8, 2))
        s["watch"]["name"] = "the Far Eye"
        opt = next(o for o in engine.options(s, rules, "b1") if o["group"] == "wish")
        self.assertIn("ask the Far Eye for ", opt["text"]); self.assertTrue(opt["text"].endswith("at the shrine"))
        self.assertEqual(max(abs(opt["spot"][0] - shrine["pos"][0]), abs(opt["spot"][1] - shrine["pos"][1])), 1)
        engine.command(s, rules, {"bot": "b1", "intent": opt["id"]})
        self.assertEqual(kinds(steps(s, rules, 60), "wish")[0]["at"], "shrine")

    def test_what_the_town_is_short_of_is_what_is_asked_for(self):
        s, rules = self.s, self.rules
        for b in s["bots"].values():
            b["pack"]["food"] = 0
        s["buildings"]["h71"]["goods"]["food"] = 0
        engine._memo.clear()
        self.assertEqual(engine._town_wish(s, rules), "food")
        s["buildings"]["h71"]["goods"]["food"] = 100
        engine._memo.clear()
        self.assertIn(engine._town_wish(s, rules), ("sign", "wood", "stone", "rain"))
        s["buildings"]["h71"]["goods"].update(wood=60, stone=0)
        stands(s, "well", (9, 3), done=False, progress=0.0, need={"stone": 12})
        self.assertEqual(engine._town_wish(s, rules), "stone" if engine._town_needs(s, rules).get("stone", 0) >= 6 else "sign")
        a_dry_hour(s, rules, sky=("storm",))
        self.assertEqual(engine._town_wish(s, rules), "clear")

    def test_a_wish_granted_is_the_deed_it_asked_for_and_moves_everyone(self):
        s, rules = self.s, self.rules
        for b in s["bots"].values():
            b["pack"]["food"] = 0
        s["buildings"]["h71"]["goods"]["food"] = 0
        believing(s, 0.5)
        opt = next(o for o in engine.options(s, rules, "b1") if o["group"] == "wish")
        self.assertEqual(opt["id"], "wish:food")
        engine.command(s, rules, {"bot": "b1", "intent": opt["id"]})
        wid = kinds(steps(s, rules, 40), "wish")[0]["wish"]
        events = engine.command(s, rules, {"grant": wid})
        self.assertEqual([e["k"] for e in events], ["deed", "granted"])
        self.assertEqual((events[0]["deed"], events[0]["what"], events[0]["wish"], events[1]["by"], events[1]["bot"]), ("gift", "food", wid, "deed", "b1"))
        self.assertEqual(s["buildings"]["h71"]["goods"]["food"], W["gift"]["food"])
        self.assertEqual(engine.wishes(s, rules), [])
        self.assertGreater(s["bots"]["b1"]["belief"], s["bots"]["b3"]["belief"])             # whoever asked most of all
        self.assertGreater(s["bots"]["b3"]["belief"], 0.5)
        self.assertEqual((s["bots"]["b1"]["feel"][0], s["bots"]["b1"]["tally"]["granted"]), ("heard", 1))
        self.assertEqual(engine.command(s, rules, {"grant": wid}), [])                       # once
        self.assertEqual(engine.deeds_left(s, rules), 0)                                     # and it was the day's deed

    def test_a_wish_can_come_true_by_itself_or_not_at_all(self):
        s, rules = self.s, self.rules
        w = s["watch"]
        w["wishes"] = [{"id": "w1", "bot": "b1", "kind": "rain", "t": s["tick"], "until": s["tick"] + W["wish"]["wait"]},
                       {"id": "w2", "bot": "b2", "kind": "food", "t": s["tick"], "until": s["tick"] + 120}]
        sleep(s)
        was = s["bots"]["b2"]["belief"]
        events = steps(s, rules, 181)
        self.assertEqual([(e["wish"], e["bot"]) for e in kinds(events, "unanswered")], [("w2", "b2")])
        self.assertAlmostEqual(s["bots"]["b2"]["belief"], was - W["belief"]["unanswered"], places=3)
        self.assertEqual(s["bots"]["b2"]["feel"][0], "unheard")
        t = next(b * BLOCK + 60 for b in range(s["tick"] // BLOCK + 1, s["tick"] // BLOCK + 400) if engine.weather(s, rules, b * BLOCK + 60)["sky"] in engine.FALLS)
        w["wishes"][0]["until"] = t + DAY
        s["tick"] = t - 1; engine._memo.clear()
        came = kinds(steps(s, rules, 1), "granted")
        self.assertEqual([(e["wish"], e["by"]) for e in came], [("w1", "chance")])           # rain fell: who can tell why?
        self.assertEqual(engine.wishes(s, rules), [])

    def test_a_town_that_lacks_nothing_asks_for_a_sign_and_not_every_day(self):
        s, rules = self.s, self.rules
        s["buildings"]["h71"]["goods"].update(food=200, wood=60, stone=60)
        for b in s["buildings"].values():
            b.pop("planted", None)                                                           # (no field stands dry)
        engine._memo.clear()
        self.assertEqual(engine._town_wish(s, rules), "sign")
        opt = next(o for o in engine.options(s, rules, "b1") if o["group"] == "wish")
        self.assertEqual(opt["id"], "wish:sign")
        engine.command(s, rules, {"bot": "b1", "intent": opt["id"]})
        self.assertEqual([e["kind"] for e in kinds(steps(s, rules, 40), "wish")], ["sign"])
        day = s["tick"] // DAY
        quiet = lambda: engine.weather(s, rules)["sky"] not in ("storm",) and not all(engine.weather(s, rules, s["tick"] - i * BLOCK)["sky"] in engine.FALLS for i in range(3))
        for later in (1, 2):
            s["tick"] = (day + later) * DAY + 600; engine._memo.clear()
            if quiet():
                self.assertEqual((engine._town_wish(s, rules), engine.wish_for(s, rules, s["bots"]["b3"])), ("sign", ""), later)      # not the next day, nor the one after
        s["tick"] = (day + W["wish"]["sign_every"]) * DAY + 600; engine._memo.clear()
        if quiet():
            self.assertEqual(engine.wish_for(s, rules, s["bots"]["b3"]), "sign")

    def test_one_speaks_for_the_town_at_a_time(self):
        s, rules = self.s, self.rules
        opt = next(o for o in engine.options(s, rules, "b1") if o["group"] == "wish")
        self.assertTrue(engine.wish_for(s, rules, s["bots"]["b3"]))
        engine.command(s, rules, {"bot": "b1", "intent": opt["id"]})
        self.assertEqual(s["bots"]["b1"]["task"]["kind"], "wish")
        self.assertEqual(engine.wish_for(s, rules, s["bots"]["b3"]), "")                     # b1 is on the way to ask: nobody else sets out
        self.assertEqual([e["k"] for e in engine.command(s, rules, {"bot": "b3", "intent": opt["id"]})], ["refused"])
        self.assertTrue(engine.wish_for(s, rules, s["bots"]["b1"]))                          # (its own errand does not stand in its way)

    def test_a_town_that_thanks_no_one_asks_for_nothing(self):
        s, rules = self.s, self.rules
        self.assertTrue(engine.wish_for(s, rules, s["bots"]["b1"]))
        keep(s, "ourselves")
        self.assertEqual(engine.wish_for(s, rules, s["bots"]["b1"]), "")


class Customs(unittest.TestCase):
    def test_what_each_needs(self):
        s, rules = under_a_sky(maker=town)
        self.assertEqual([k for k in ("calls", "offering", "ourselves") if engine.fits(s, rules, k)], [])      # a town that has seen nothing
        s["watch"] = {"deeds": 2, "day": -1, "today": 0, "skies": [], "wishes": [], "next": 1, "name": ""}
        self.assertEqual([k for k in ("calls", "offering", "ourselves") if engine.fits(s, rules, k)], ["ourselves"])
        believing(s)
        self.assertEqual([k for k in ("calls", "offering", "ourselves") if engine.fits(s, rules, k)], ["calls", "ourselves"])
        stands(s, "shrine", (8, 2))
        self.assertTrue(engine.fits(s, rules, "offering"))
        s["watch"]["name"] = "the Far Eye"
        self.assertFalse(engine.fits(s, rules, "calls"))                                    # named once

    def test_the_town_gives_whoever_watches_a_name(self):
        s, rules = under_a_sky(maker=town)
        believing(s)
        for k in ("restday", "dusk", "lanterns", "flowers", "replant"):
            keep(s, k)
        self.assertTrue(engine.fits(s, rules, "calls"))                                     # a name takes no custom's place
        self.assertFalse(engine.fits(s, rules, "moonfeast"))
        default = engine.watcher_names(s, rules, "b1")
        self.assertIn(default, W["names"])
        self.assertEqual(engine.law_text(rules, "calls", "text", name=default), f"We call whoever watches over us {default}.")
        voted_down = engine.command(s, rules, {"bot": "b1", "custom": "", "law": "calls", "name": "the Kind Hand", "yes": ["b1"], "no": ["b2", "b3"]})[0]
        self.assertEqual((voted_down["kept"], voted_down["name"], engine.watcher_name(s)), (False, "the Kind Hand", ""))
        s["tick"] += rules["laws"]["again"] * DAY; engine._memo.clear()                      # (a name the town said no to rests for some days)
        ev = engine.command(s, rules, {"bot": "b1", "custom": "We call whoever watches over us the Kind Hand.", "law": "calls", "name": "“the Kind Hand”", "yes": ["b1", "b2"], "no": ["b3"]})[0]
        self.assertEqual((ev["kept"], ev["name"], ev["does"]), (True, "the Kind Hand", "The town has a name for whoever watches over it: the Kind Hand."))
        self.assertEqual((engine.watcher_name(s), engine.whoever(s), s["laws"]["calls"]["name"]), ("the Kind Hand", "the Kind Hand", "the Kind Hand"))
        self.assertEqual(next(c for c in engine.kept_customs(s, rules) if c["key"] == "calls")["does"], ev["does"])
        other = engine.command(dict(json.loads(json.dumps(s)), laws={}, watch=dict(s["watch"], name="")), rules, {"bot": "b1", "custom": "", "law": "calls", "name": "12 !!", "yes": ["b1", "b2"], "no": []})[0]
        self.assertIn(other["name"], W["names"])                                            # words that are no name: one of the world's own

    def test_a_name_is_an_evening_s_own_matter_and_rests_after_a_no(self):
        s, rules = under_a_sky(maker=town)
        believing(s)
        at = lambda day: s.update(tick=DAY * day + 1040) or engine._memo.clear()
        quiet = next(d for d in range(2, 60) if engine._noise(s["seed"], 7103, d) >= rules["laws"]["chance"])      # an evening on which the world would have nothing on offer
        for day in (quiet, quiet + 1, quiet + 2):
            at(day)
            self.assertEqual([o["id"] for o in engine.offers(s, rules, "b1")], ["calls"], day)                  # the name alone, on every evening, until the town has one
        said_no = engine.command(s, rules, {"bot": "b1", "custom": "", "law": "calls", "name": "the Kind Hand", "yes": ["b1"], "no": ["b2", "b3"]})[0]
        self.assertEqual((said_no["kept"], s["tried"]), (False, {"calls": s["tick"]}))
        again = rules["laws"]["again"]
        for day in range(quiet + 3, quiet + 2 + again):
            at(day)
            self.assertNotIn("calls", [o["id"] for o in engine.offers(s, rules, "b1")], day)                    # voted down: it rests
            self.assertEqual(engine.command(s, rules, {"bot": "b1", "custom": "", "law": "calls", "yes": ["b1", "b2"], "no": []}), [])
        at(quiet + 2 + again)
        self.assertEqual([o["id"] for o in engine.offers(s, rules, "b1")], ["calls"])
        self.assertTrue(engine.command(s, rules, {"bot": "b1", "custom": "", "law": "calls", "name": "the Kind Hand", "yes": ["b1", "b2"], "no": ["b3"]})[0]["kept"])
        at(quiet + 3 + again)
        self.assertNotIn("calls", [o["id"] for d in range(quiet + 3 + again, quiet + 20 + again) for o in (at(d), engine.offers(s, rules, "b1"))[1]])      # named: the other customs have their evenings again

    def test_the_name_is_put_before_the_town_by_one_who_is_for_it(self):
        s, rules = under_a_sky(maker=town)
        believing(s, 0.0, but=("b4", "b7"))
        for bid in ("b4", "b7"):
            s["bots"][bid]["belief"] = 0.95
        s["watch"]["deeds"] = 3
        s["tick"] = DAY * 3 + 1040; engine._memo.clear()
        self.assertFalse(engine.fits(s, rules, "calls"))                                    # two of ten believe: no matter for the town yet
        for bid in ("b1", "b2", "b3", "b5"):
            s["bots"][bid]["belief"] = 0.55
        engine._memo.clear()
        on = engine.offers(s, rules, "b9")
        self.assertEqual([(o["id"], o.get("first")) for o in on], [("calls", True)])
        there = [s["bots"][b] for b in sorted(s["bots"])]
        for pick in (lambda some: some[0], lambda some: some[-1]):
            who = engine.keen(s, rules, there, on, pick)
            self.assertGreaterEqual(engine.leaning(s, rules, who, "calls"), 0.5)
            self.assertGreaterEqual(engine.belief(who), 0.5)                                 # (one who believes: nobody names what it thinks is not there)
        self.assertIsNone(engine.keen(s, rules, there, [{"id": "restday", "law": "restday"}], lambda some: some[0]))
        self.assertIsNone(engine.keen(s, rules, [s["bots"]["b9"]], on, lambda some: some[0]) if engine.leaning(s, rules, s["bots"]["b9"], "calls") < 0.5 else None)
        from tests.test_wild import assembled
        assembled(s, rules)
        cmd = engine.propose(s, rules)
        self.assertEqual((cmd["law"], cmd["name"] in W["names"], engine.belief(s["bots"][cmd["bot"]]) >= 0.5), ("calls", True, True))

    def test_a_town_can_give_the_name_up_again(self):
        s, rules = under_a_sky(maker=town)
        believing(s)
        s["tick"] = DAY * 3 + 1040
        engine.command(s, rules, {"bot": "b1", "custom": "", "law": "calls", "name": "the Kind Hand", "yes": ["b1", "b2"], "no": []})
        s["tick"] += (rules["laws"]["again"] + 1) * DAY; engine._memo.clear()
        ev = engine.command(s, rules, {"bot": "b2", "custom": "", "drop": "calls", "yes": ["b1", "b2"], "no": ["b3"]})[0]
        self.assertEqual((ev["kept"], ev["was"], ev["does"]), (True, "We call whoever watches over us the Kind Hand.", "The town has a name for whoever watches over it: the Kind Hand."))
        self.assertEqual((engine.watcher_name(s), engine.whoever(s), "calls" in s["laws"]), ("", "whoever watches over the town", False))
        self.assertTrue(engine.fits(s, rules, "calls"))                                     # and may find another one

    def test_a_town_that_asks_no_model_proposes_a_name_by_itself(self):
        s, rules = under_a_sky(maker=town)
        believing(s)
        named = [o for d in range(2, 40) for o in offered(s, rules, start=d) if o["id"] == "calls"]
        self.assertTrue(named)
        self.assertEqual(named[0]["text"], f"We call whoever watches over us {named[0]['name']}.")
        self.assertIn(named[0]["name"], named[0]["gist"])

    def test_a_share_of_every_harvest_is_left_at_the_shrine(self):
        s, rules = under_a_sky(maker=town)
        believing(s)
        stands(s, "shrine", (8, 2))
        keep(s, "offering")
        field = stands(s, "field", (4, 4), planted=0, grown=10 ** 6, ready=True)
        bot = s["bots"]["b1"]
        bot.update(pos=list(field["pos"]), pack={}, task={"kind": "farm", "arg": field["id"], "path": [], "left": 1, "wait": 0})
        events = steps(s, rules, 3)
        left = kinds(events, "offered")
        self.assertEqual([(e["bot"], e["n"]) for e in left], [("b1", rules["laws"]["kinds"]["offering"]["share"])])
        got = next(e for e in events if e["k"] == "done" and e["bot"] == "b1")["got"]
        self.assertEqual(got, rules["buildings"]["field"]["yield"] - 2)


class Shrine(unittest.TestCase):
    def test_a_town_that_believes_wants_a_shrine(self):
        s, rules = under_a_sky(maker=town)
        self.assertNotIn("shrine", engine._lacks(s, rules))
        believing(s, 0.3)
        self.assertNotIn("shrine", engine._lacks(s, rules))
        believing(s)
        self.assertIn("shrine", engine._lacks(s, rules))
        s["bots"]["b1"]["pack"]["stone"] = 4                                                 # (whoever has something to build it with is offered to begin)
        self.assertIn("build:shrine", ids(s, rules, "b1"))
        stands(s, "shrine", (8, 2))
        self.assertNotIn("shrine", engine._lacks(s, rules))                                  # one

    def test_whoever_was_answered_twice_is_called_the_heard(self):
        s, rules = under_a_sky(maker=town)
        believing(s)
        s["bots"]["b2"].setdefault("tally", {})["granted"] = 2
        sleep(s)
        got = kinds(hours(s, rules, 1), "titled")
        self.assertEqual([(e["bot"], e["title"]) for e in got], [("b2", "the Heard")])


class FromBefore(unittest.TestCase):
    def test_a_town_from_before_is_given_it_when_it_is_opened_and_its_past_stays(self):
        with tempfile.TemporaryDirectory() as d:
            old = json.loads(json.dumps(host.RULES))
            del old["watcher"], old["buildings"]["shrine"], old["titles"]["heard"]
            for k in ("calls", "offering", "ourselves"):
                del old["laws"]["kinds"][k]
            rec, state = record.Record.create(os.path.join(d, "old.db"), 7, old)
            try:
                state["tick"] = 3 * DAY
                rec._snapshot(state)
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '24')")
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(state["tick"]),))
                self.assertEqual(engine.deed_fits(state, old, "sign"), "This world knows no deeds.")
                self.assertEqual((engine.ENGINE >= 25, record.ADDED[25]), (True, ("watcher", "buildings.shrine", "laws.kinds.calls", "laws.kinds.offering", "laws.kinds.ourselves", "titles.heard")))
                self.assertTrue(rec.engine_changed(host.RULES))
                rules = rec.rules()
                self.assertEqual((rules["watcher"], rules["since"]["watcher"]), (host.RULES["watcher"], 3 * DAY))
                self.assertIn("shrine", rules["buildings"]); self.assertIn("calls", rules["laws"]["kinds"]); self.assertIn("heard", rules["titles"])
                self.assertIsNone(engine.watcher(dict(state, tick=3 * DAY - 1), rules))      # its past knew nothing of it
                self.assertEqual(engine.deed_fits(state, rules, "sign"), "")
                self.assertEqual(engine.command(state, rules, {"deed": "sign"})[0]["k"], "deed")
            finally:
                rec.close()


class Votes(unittest.TestCase):
    def test_a_believer_is_for_a_name_and_a_share_and_against_thanking_no_one(self):
        s, rules = under_a_sky(maker=town)
        believing(s)
        yes, no = dict(s["bots"]["b1"], belief=1.0), dict(s["bots"]["b1"], belief=0.0)
        for key, sign in (("calls", 1), ("offering", 1), ("ourselves", -1)):
            self.assertGreater(sign * (engine.leaning(s, rules, yes, key) - engine.leaning(s, rules, no, key)), 0.3, key)
        self.assertEqual(engine.leaning(s, rules, yes, "restday"), engine.leaning(s, rules, no, "restday"))      # (and what it believes says nothing about a day of rest)

    def test_a_town_that_asks_no_model_asks_for_things_and_builds_a_shrine(self):
        with tempfile.TemporaryDirectory() as d:
            rec, state = record.Record.create(os.path.join(d, "w.db"), 5, host.RULES)
            try:
                town_ = runner.Town(rec, state, minds.Scripted(5))
                for _ in range(DAY):
                    town_.turn()
                believing(state, 0.95)
                asked, built = [], []
                for day in range(9):
                    for _ in range(DAY):
                        events = town_.turn()
                        asked += kinds(events, "wish")
                        built += [e for e in kinds(events, "built") if e["kind"] == "shrine"]
                    believing(state, 0.95)             # (nothing comes in this test: they go on believing all the same)
                    if built and asked and asked[-1]["t"] > built[0]["t"]:
                        break
                self.assertGreaterEqual(len(asked), 3, [e["kind"] for e in asked])
                self.assertEqual(len({e["t"] // DAY for e in asked}), len(asked))                 # one of the town a day
                self.assertTrue(all(e["kind"] in W["wish"]["kinds"] for e in asked))
                self.assertEqual(len(built), 1, engine._lacks(state, town_.rules))               # a town of believers builds itself a shrine
                self.assertEqual([e["at"] for e in asked if e["t"] < built[0]["t"]][-1:] + [asked[-1]["at"]], ["fire", "shrine"])      # and from then on asks there
                over = [e for e in asked if e["t"] + W["wish"]["wait"] <= state["tick"] - 60]
                came = rec.events(0, state["tick"], kinds=["granted", "unanswered"])
                self.assertGreaterEqual(len(came), len(over))                                     # every wish comes to an end: it came by itself, or it did not
                self.assertTrue(all(e.get("by", "chance") == "chance" for e in came))
            finally:
                rec.close()


class Told(WithThoughts):
    """On a Tiiny: both models are told what happened and what each one makes of it; a wish, the thanks for what came
    and the name the town gives are in its own words."""
    def a_town(self, minute=600, day=2, food=80, want=""):
        def arrange(state):
            cx, cy = state["center"]
            for i, (kind, at) in enumerate((("meeting_place", (3, 0)), ("shelter", (-3, 0)), ("shelter", (-5, 2)), ("shelter", (-5, -2)), ("store", (0, -4)))):
                state["buildings"][f"h90{i}"] = dict({"id": f"h90{i}", "kind": kind, "pos": [cx + at[0], cy + at[1]], "done": True, "progress": 999.0, "by": "b1", "since": 0, "name": "", "touched": 0},
                                                     **({"goods": {"food": food}} if kind == "store" else {}))
            for b in state["bots"].values():
                b.update(hunger=10.0, energy=90.0, pack={} if not food else b["pack"])
            believing(state)
            state["tick"] = DAY * day + minute
            if want:                   # the evening of a day on which this custom is among those on offer
                at = RULES["assembly"]["at"]
                d = next(d for d in range(1, 60) if want in [o["id"] for o in engine.offers(dict(state, tick=DAY * d + at + 20), RULES, "b1")])
                state["tick"] = DAY * d + at - 3
            engine._memo.clear()
        return self.town(arrange=arrange)

    def says(self, town_, topic):
        return [(e["bot"], e["text"]) for e in self.events(town_, "say") if e.get("topic") == topic]

    def test_whoever_saw_a_deed_remembers_it_and_both_models_are_told_what_each_makes_of_it(self):
        town_ = self.a_town()
        s, rules = town_.state, town_.rules
        deed = kinds(town_.apply([{"deed": "sign"}]), "deed")[0]
        self.assertEqual((deed["sign"], len(deed["saw"])), ("rainbow", 10))
        town_.turn()
        seen = "a rainbow stood over the town though no rain had fallen"
        self.assertIn(f"I saw it myself: {seen}.", [m["text"] for m in self.thoughts.memory.recent("b1", s["tick"])])
        b1, b2 = s["bots"]["b1"], s["bots"]["b2"]
        b2["belief"] = 0.0
        for told in (minds.situation(s, rules, "b1"), society.about(s, rules, "b1")):
            self.assertIn(f"Today {seen}. {b1['name']} is certain that someone watches over the town, and answers.", told)
        self.assertIn(f"{b2['name']} thinks nobody watches over the town: rain is only rain, and luck is luck.", minds.situation(s, rules, "b2"))
        self.assertTrue(any("watches over the town" in r["body"]["state"] for r in self.fake.asked("/v1/systemone")))      # the model that chooses reads it
        topic = next(x for x in self.thoughts._topics(s, rules, b1, b2) if x[1] == "a wonder")
        self.assertEqual((topic[0], topic[2]), (9, f"Today {seen}. {b1['name']} is certain that someone watches over the town, and answers; {b2['name']} thinks it was chance and nothing more. "
                                                   "The two talk about it."))
        b2["belief"] = b1["belief"]
        self.assertIn(f"{b1['name']} is certain that someone watches over the town, and answers, and so does {b2['name']}.", next(x for x in self.thoughts._topics(s, rules, b1, b2) if x[1] == "a wonder")[2])
        facts = self.thoughts._day_facts(s, rules, s["tick"] // DAY, engine.names(s))
        self.assertIn("A rainbow stood over the town though no rain had fallen. Nobody in the town knows how.", facts)
        s["tick"] += DAY + 5; engine._memo.clear()
        s["bots"]["b1"].pop("feel", None)                                                    # (its amazement has passed)
        self.assertNotIn("rainbow", minds.situation(s, rules, "b1"))                          # the talk of a day, not of a week
        self.assertIn("is certain that someone watches", minds.situation(s, rules, "b1"))    # what it believes stays

    def test_a_town_to_which_nothing_has_happened_is_told_nothing_of_it(self):
        town_ = self.town()
        town_.turn()
        self.assertNotIn("watches over", minds.situation(town_.state, town_.rules, "b1") + society.about(town_.state, town_.rules, "b1"))
        self.assertFalse([x for x in self.thoughts._topics(town_.state, town_.rules, town_.state["bots"]["b1"], town_.state["bots"]["b2"]) if x[1] in ("a wonder", "a wish")])

    def test_a_wish_is_spoken_in_their_own_words_and_so_are_the_thanks(self):
        self.fake.lean = {"wish": 400}
        town_ = self.a_town(food=0)
        s, rules = town_.state, town_.rules
        events = []
        for _ in range(80):
            events += town_.turn()
            if kinds(events, "wish"):
                break
        wish = kinds(events, "wish")[0]
        who = s["bots"][wish["bot"]]
        self.assertEqual((wish["kind"], wish["what"], wish["at"]), ("food", "food for the town", "fire"))
        for _ in range(3):
            town_.turn()
        self.assertEqual(self.says(town_, "a wish"), [(who["id"], "Whoever you are, hear me: we are short of it. Send it to us, I ask you.")])
        asked = [c["messages"][1]["content"] for c in self.chats() if "speaks aloud all the same" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)
        p = botlib.pro(who)
        self.assertTrue(asked[0].endswith(f"\n\n{who['name']} has come to the fire to ask whoever watches over the town for food for the town. Nobody has ever seen who that is; "
                                          f"{who['name']} speaks aloud all the same, as to someone who listens. What does {who['name']} say? One or two short sentences in {p['his']} own manner: "
                                          f"{p['he']} says “you” to the one {p['he']} asks, and says what {p['he']} asks for."), asked[0][-420:])
        self.assertIn(f"I asked whoever watches over the town for food for the town, aloud, by the fire.", [m["text"] for m in self.thoughts.memory.recent(who["id"], s["tick"])])
        self.assertIn("asked whoever watches over the town for food, aloud", minds.lately_of(town_.record, s, rules, who["id"]))        # (what it did lately, as both models read it)
        other = next(b for b in s["bots"].values() if b is not who)
        self.assertIn(f"{who['name']} has asked whoever watches over the town for food for the town.", minds.situation(s, rules, other["id"]))
        self.assertIn(f"{who['name']} has asked whoever watches over the town for food for the town, and waits for an answer.", minds.situation(s, rules, who["id"]))
        self.assertTrue([x for x in self.thoughts._topics(s, rules, who, other) if x[1] == "a wish"])
        # it is answered: a crate by the fire, and thanks
        events = town_.apply([{"grant": wish["wish"]}])
        self.assertEqual([e["k"] for e in events if e["k"] in ("deed", "granted")], ["deed", "granted"])
        for _ in range(3):
            town_.turn()
        self.assertEqual(self.says(town_, "thanks for it"), [(who["id"], "Thank you, whoever you are: you heard me.")])
        thanked = [c["messages"][1]["content"] for c in self.chats() if "gives thanks, aloud" in c["messages"][1]["content"]]
        self.assertIn(f"{who['name']} asked whoever watches over the town for food for the town, aloud, and now it has come: a crate with {W['gift']['food']} food lay by the fire, and nobody had brought it.", thanked[0])
        self.assertIn("I asked whoever watches over the town for food for the town, and it came.", [m["text"] for m in self.thoughts.memory.recent(who["id"], s["tick"])])
        # and the town's story tells it: the wish with its words, the deed, the answer with the thanks
        cards = story.cards(town_.record, 0, s["tick"])
        w, d, g = (next(c for c in cards if c["kind"] == k) for k in ("wish", "deed", "granted"))
        self.assertEqual((w["bot"], w["want"], w["what"], w["at"], w["said"]), (who["id"], "food", "food for the town", "fire", "Whoever you are, hear me: we are short of it. Send it to us, I ask you."))
        self.assertEqual((d["deed"], d["what"], d["n"], d["wish"]), ("gift", "food", W["gift"]["food"], wish["wish"]))
        self.assertEqual((g["bot"], g["by"], g["said"]), (who["id"], "deed", "Thank you, whoever you are: you heard me."))
        self.assertFalse([c for c in cards if c["kind"] == "said" and c["a"] == who["id"]])     # (the words belong to their cards)
        self.assertIn([d["t"], "deed"], story.pins(town_.record, 0, s["tick"]))
        self.assertEqual([e["what"] for e in story.life(town_.record, who["id"], s["tick"])["events"] if e["k"] == "granted"], ["food for the town"])
        facts = self.thoughts._day_facts(s, rules, s["tick"] // DAY, engine.names(s))
        self.assertIn(f"{who['name']} asked whoever watches over the town for food for the town, aloud, by the fire.", facts)
        self.assertIn(f"{who['name']} had asked for food for the town, and it came.", facts)
        self.assertIn(f"A crate with {W['gift']['food']} food lay by the fire, and nobody had brought it. Nobody in the town knows how.", facts)

    def test_the_town_names_whoever_watches_in_words_of_its_own(self):
        self.fake.lean = {"attend": 400, "calls": 400}
        town_ = self.a_town(want="calls")
        s, rules = town_.state, town_.rules
        events = []
        for _ in range(170):
            events += town_.turn()
            if kinds(events, "dispersed"):
                break
        custom = kinds(events, "custom")
        self.assertEqual(len(custom), 1, [e["k"] for e in events if e["k"] in ("bell", "assembly", "custom", "dispersed")])
        e = custom[0]
        self.assertEqual((e["law"], e["name"], e["kept"], e["text"]), ("calls", "the Quiet Eye", True, "We call the one who watches over us the Quiet Eye from now on."))
        self.assertEqual(e["does"], "The town has a name for whoever watches over it: the Quiet Eye.")
        self.assertEqual((engine.watcher_name(s), s["laws"]["calls"]["name"]), ("the Quiet Eye", "the Quiet Eye"))
        named = [c["messages"][1]["content"] for c in self.chats() if "call whoever watches over the town" in c["messages"][1]["content"]]
        self.assertEqual(len(named), 1)
        self.assertFalse([r for r in self.fake.asked("/v1/systemone") if "may propose a custom" in json.dumps(r["body"]["questions"])])      # it is the evening's matter: nobody is asked which custom
        self.assertTrue(named[0].endswith("Answer with the name alone: two or three words, beginning with “the”."))
        told = [c["messages"][1]["content"] for c in self.chats() if "wants to propose a custom to everyone" in c["messages"][1]["content"]]
        self.assertIn("that whoever watches over the town be called the Quiet Eye from now on. What does", told[0])
        votes = [r["body"]["questions"]["q"]["instructions"] for r in self.fake.asked("/v1/systemone") if "proposes a custom for the whole town" in json.dumps(r["body"]["questions"])]
        self.assertTrue(votes and all("It would mean this: The town has a name for whoever watches over it: the Quiet Eye." in v for v in votes))
        self.assertIn("is certain that the Quiet Eye watches over the town, and answers.", minds.situation(s, rules, "b1"))
        self.assertIn("the Quiet Eye", minds.customs_told(s, rules, True))
        self.assertFalse(engine.fits(s, rules, "calls"))
        # from then on a wish is addressed by that name
        s["tick"] = (s["tick"] // DAY + 1) * DAY + 600; engine._memo.clear()
        opt = next(o for o in engine.options(s, rules, "b1") if o["group"] == "wish")
        self.assertIn("ask the Quiet Eye for ", opt["text"])


class Reached(unittest.TestCase):
    def test_the_progress_tree_has_a_branch_for_it(self):
        from tests.test_progress import tree, nodes
        s, rules = under_a_sky(maker=town)
        a_dry_hour(s, rules)
        with tempfile.TemporaryDirectory() as d:
            rec, _ = record.Record.create(os.path.join(d, "w.db"), 7, rules)
            try:
                tell = lambda events: rec.save_tick(s["tick"], [], events, s)
                tell(engine.command(s, rules, {"deed": "sign"}))
                got = progress_of(rec, s, rules)
                self.assertEqual((got["deeds"]["state"], got["deeds"]["count"], got["believers"]["state"], got["believers"]["count"], got["shrine"]["needs"]),
                                 ("done", "1 deed", "doing", "0 of 10 believe it", ["half of the town to believe"]))
                self.assertEqual((got["wishes"]["state"], got["granted"]["state"], got["name"]["state"]), ("open", "locked", "locked"))
                believing(s)
                s["tick"] += 3; engine._memo.clear()
                s["watch"]["wishes"] = [{"id": "w1", "bot": "b2", "kind": "sign", "t": s["tick"], "until": s["tick"] + DAY}]
                tell([{"t": s["tick"], "k": "wish", "bot": "b2", "wish": "w1", "kind": "sign", "what": "a sign that someone is there", "at": "fire", "pos": [1, 1]}])
                s["tick"] += DAY; engine._memo.clear()
                tell(engine.command(s, rules, {"grant": "w1"}))
                tell(engine.command(s, rules, {"bot": "b1", "custom": "", "law": "calls", "name": "the Far Eye", "yes": ["b1", "b2"], "no": []}))
                got = progress_of(rec, s, rules)
                self.assertEqual((got["believers"]["state"], got["wishes"]["count"], got["wishes"]["text"], got["granted"]["state"], got["granted"]["by"]), ("done", "1 wish", "1 came, 0 did not", "done", "b2"))
                self.assertEqual((got["name"]["state"], got["name"]["name"], got["name"]["by"], got["shrine"]["state"]), ("done", "a name for whoever watches: the Far Eye", "b1", "open"))
                stands(s, "shrine", (8, 2))
                self.assertEqual(progress_of(rec, s, rules)["shrine"]["state"], "done")
                from town import known
                told = [f["text"] for f in known.facts(rec, s, rules)]
                self.assertTrue(any(x.startswith("10 of the 10 grown inhabitants believe that someone watches over the town, and the town calls that someone the Far Eye.") for x in told), [x for x in told if "watches" in x])
            finally:
                rec.close()


def progress_of(rec, s, rules) -> dict:
    from town import progress
    return {n["key"]: n for b in progress.tree(rec, s, rules)["branches"] if b["key"] == "sky" for n in b["nodes"]}


class Page(Told):
    """What the page is sent, and what it may send."""
    def served(self, town_):
        live = server.Live(town_, pace=0.01, sched=self.sched, thoughts=self.thoughts)
        httpd = server.serve(live, 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        port = httpd.server_address[1]

        def call(path, body=None):
            req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=None if body is None else json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="GET" if body is None else "POST")
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, json.loads(e.read() or b"{}")
        return live, call

    def turn(self, live, town_):
        with live.lock:
            extra, live.extra = live.extra, []
            return town_.apply(town_.think() + extra)

    def test_a_deed_is_a_command_like_any_other_and_one_a_day(self):
        town_ = self.a_town()
        s = town_.state
        live, call = self.served(town_)
        sky = call("/api/sky")[1]
        self.assertEqual((sky["left"], sky["each"], sky["can"]["sign"], sky["can"]["gift"], sky["gifts"], sky["name"], sky["wishes"]), (1, 1, "", "", W["gift"], "", []))
        self.assertEqual((sky["believers"], sorted(sky["minds"]), len(sky["minds"]["sure"])), ([10, 10], ["sure"], 10))
        self.assertEqual(call("/api/deed", {"deed": "thunder"}), (409, {"error": "There is no such deed."}))
        self.assertEqual(call("/api/deed", {"deed": "gift", "what": "gold"}), (409, {"error": "There is no such deed."}))
        self.assertEqual(call("/api/grant", {"wish": "w9"}), (404, {"error": "That wish waits no longer."}))
        self.assertEqual(call("/api/deed", {"deed": "gift", "what": "wood"}), (200, {"ok": True}))
        self.assertEqual(call("/api/deed", {"deed": "sign"}), (409, {"error": "You have done your deed for today."}))       # (the first one has not even been carried out yet)
        self.assertEqual(live.extra, [{"deed": "gift", "what": "wood"}])
        events = self.turn(live, town_)
        self.assertEqual([(e["deed"], e["what"], e["n"]) for e in kinds(events, "deed")], [("gift", "wood", W["gift"]["wood"])])
        self.assertEqual(engine.digest(town_.record.latest()), engine.digest(s))                     # the past plays the same: it was a command
        self.assertEqual(call("/api/deed", {"deed": "sign"}), (409, {"error": "You have done your deed for today."}))
        frame = call("/api/frame")[1]
        self.assertEqual((frame["watch"]["left"], frame["watch"]["gift"]["what"], frame["watch"]["gift"]["pos"], frame["watch"]["wishes"]), (0, "wood", engine.hearth(s), []))
        sky = call("/api/sky")[1]
        self.assertEqual((sky["left"], sky["deeds"], sky["can"]["rain"], [(e["k"], e["deed"], e["saw"]) for e in sky["lately"]]), (0, 4, "You have done your deed for today.", [("deed", "gift", len(kinds(events, "deed")[0]["saw"]))]))
        self.assertEqual(call(f"/api/bot?id=b1")[1]["believes"], "sure")
        then = call(f"/api/sky?t={s['tick'] - 2}")[1]                                              # and a moment ago it had not been done
        self.assertEqual((then["left"], then["lately"]), (1, []))
        self.assertIn("deed", server.NEWS); self.assertIn("wish", server.NEWS)

    def test_a_wish_is_shown_and_can_be_granted_from_the_page(self):
        self.fake.lean = {"wish": 400}
        town_ = self.a_town(food=0)
        s = town_.state
        live, call = self.served(town_)
        for _ in range(80):
            if kinds(self.turn(live, town_), "wish"):
                break
        wish = call("/api/frame")[1]["watch"]["wishes"]
        self.assertEqual([(x["kind"], x["what"]) for x in wish], [("food", "food for the town")])
        asks = [b for b in call(f"/api/frame?t={wish[0]['t'] - 1}")[1]["bots"] if b.get("asks")]
        self.assertEqual([(b["id"], b["asks"]) for b in asks], [(wish[0]["bot"], "food")])           # (a moment before, it stood there and asked)
        self.assertEqual(call("/api/grant", {"wish": wish[0]["id"]}), (200, {"ok": True}))
        self.assertEqual(call("/api/grant", {"wish": wish[0]["id"]}), (409, {"error": "You have done your deed for today."}))
        events = self.turn(live, town_)
        self.assertEqual([e["k"] for e in events if e["k"] in ("deed", "granted")], ["deed", "granted"])
        sky = call("/api/sky")[1]
        self.assertEqual((sky["wishes"], sky["left"], [e["k"] for e in sky["lately"]]), ([], 0, ["granted", "deed", "wish"]))
        self.assertEqual(engine.digest(town_.record.latest()), engine.digest(s))
