"""Their own culture (engine 28): what a town remembers (its founding, each new stage, the wall closed, a great work
finished, its first wedding, the death of its last founder); the words it carves into its stone; a feast it founds for
a day it remembers, kept every year; a name for each year that ends; the town's song, a verse at every feast; and
paintings of the town, made on the Tiiny's picture model, which is borrowed for them and given back."""
import json, os, tempfile, threading, unittest, urllib.error, urllib.request
from town import engine, host, minds, record, runner, scheduler, server, society, story, tiiny
from tests.fake_tiiny import ADD_ON, BIG, CHAT, DECISION, EMBED, PAINTER, painting
from tests.test_growth import do, stands, village, world, RULES
from tests.test_life import to
from tests.test_laws import town
from tests.test_wild import assembled
from tests.test_thoughts import WithThoughts

DAY = RULES["day"]
YEAR = engine.year_days(RULES) * DAY
C = RULES["culture"]


def kinds(events, k):
    return [e for e in events if e["k"] == k]


def with_stone(s, hid="h99"):
    stands(s, "monument", (4, 4), hid)
    return s


class Moments(unittest.TestCase):
    def test_every_town_remembers_its_founding_and_what_it_lives_through(self):
        s, rules = world(7)
        name = s["name"]
        self.assertEqual(engine.moments(s, rules), [{"t": 0, "why": f"{name} was founded", "short": "the founding"}])
        s["tick"] = 3 * DAY
        engine._moment(s, rules, "the town became a village", "the village")
        self.assertEqual([m["short"] for m in engine.moments(s, rules)], ["the founding", "the village"])
        self.assertIsNone(s.get("carve"))                                                  # no monument: nothing waits to be carved
        for i in range(20):
            engine._moment(s, rules, f"thing {i} happened", f"thing {i}")
        kept = engine.moments(s, rules)
        self.assertEqual((len(kept), kept[0]["short"], kept[-1]["short"]), (C["moments"] + 1, "the founding", "thing 19"))      # the newest dozen, and the founding always
        with_stone(s)
        engine._moment(s, rules, "the town's wall was closed", "the wall")
        self.assertEqual(s["carve"], {"t": 3 * DAY, "why": "the town's wall was closed"})
        engine._moment(s, rules, "Mira and Tob were wed, the first wedding", "the first wedding", carve=False)
        self.assertEqual(s["carve"]["why"], "the town's wall was closed")                  # (a wedding is remembered, not carved)

    def test_a_new_stage_a_great_work_and_the_last_founder_are_remembered(self):
        s, rules = town()
        s["tick"] = 5 * DAY
        events = []
        engine._grow(s, rules, events)
        self.assertEqual([e["name"] for e in kinds(events, "age")], [])                     # (not grown yet: nothing new)
        self.assertEqual([m["short"] for m in engine.moments(s, rules)], ["the founding"])
        nxt = engine._next_age(s, rules)
        engine._moment(s, rules, f"the town became {nxt['a']}", f"the {nxt['name']}")
        self.assertEqual(engine.moments(s, rules)[-1], {"t": 5 * DAY, "why": f"the town became {nxt['a']}", "short": f"the {nxt['name']}"})

    def test_a_world_without_the_rules_remembers_nothing(self):
        rules = json.loads(json.dumps(RULES))
        del rules["culture"]
        s = engine.new_world(7, rules)
        self.assertEqual((engine.moments(s, rules), engine.year_due(dict(s, tick=YEAR), rules), engine.occasion(s, rules)), ([], None, None))
        engine._moment(s, rules, "something", "it")
        self.assertNotIn("moments", s)


class Stone(unittest.TestCase):
    def test_the_first_words_are_for_the_founding_once_the_monument_stands(self):
        s, rules = town()
        name = s["name"]
        self.assertFalse(engine.fits(s, rules, "carve"))
        site = stands(s, "monument", (4, 4), "h99", done=False, progress=float(rules["buildings"]["monument"]["work"] - 4), need={})
        events = do(s, rules, "b1", "help:h99")
        self.assertTrue(kinds(events, "built") and site["done"])
        self.assertEqual(s["carve"], {"t": 0, "why": f"{name} was founded"})
        self.assertEqual(engine.carve_line(s, rules), f"{name} was founded on day 1.")
        self.assertTrue(engine.fits(s, rules, "carve"))
        s["tick"] = (s["tick"] // DAY + 1) * DAY + 1040; engine._memo.clear()
        on = engine.offers(s, rules, "b1")
        self.assertEqual([(o["id"], o.get("first")) for o in on], [("carve", True)])          # the evening's own matter
        self.assertEqual((on[0]["text"], on[0]["why"], on[0]["on"]), (f"We carve into our stone: “{name} was founded on day 1.”", f"{name} was founded", 1))

    def test_a_monument_that_stood_before_gets_its_first_words_at_midnight(self):
        s, rules = town()
        with_stone(s)                                                                       # (it stood before there were words to carve)
        s["tick"] = 3 * DAY - 1
        engine.step(s, rules)
        self.assertEqual(s["carve"], {"t": 0, "why": f"{s['name']} was founded"})
        s["carve"] = None
        s["stone"] = [{"t": 0, "by": "b1", "text": "x", "why": ""}]
        s["tick"] = 4 * DAY - 1
        engine.step(s, rules)
        self.assertIsNone(s["carve"])                                                       # (once something is carved, only what happens next is)

    def test_the_town_votes_on_the_words_and_they_stay(self):
        s, rules = town()
        with_stone(s)
        s["tick"] = 9 * DAY + 1040
        engine._moment(s, rules, "the town's wall was closed", "the wall")
        engine._memo.clear()
        ev = engine.command(s, rules, {"bot": "b2", "custom": "", "law": "carve", "line": "“Behind this wall we sleep in peace.”", "yes": ["b1", "b2"], "no": ["b3"]})[0]
        self.assertEqual((ev["kept"], ev["carved"], ev["text"]), (True, "Behind this wall we sleep in peace.", "We carve into our stone: “Behind this wall we sleep in peace.”"))
        self.assertEqual(engine.stone_lines(s), [{"t": s["tick"], "by": "b2", "text": "Behind this wall we sleep in peace.", "why": "the town's wall was closed"}])
        self.assertIsNone(s["carve"])
        self.assertFalse(engine.fits(s, rules, "carve"))                                    # nothing waits to be carved now
        self.assertNotIn("carve", engine.laws(s, rules))                                    # (it is no custom the town keeps)
        engine._moment(s, rules, "a lighthouse was finished", "the lighthouse")
        no = engine.command(s, rules, {"bot": "b3", "custom": "", "law": "carve", "yes": ["b3"], "no": ["b1", "b2"]})[0]
        self.assertEqual((no["kept"], no["name"], len(engine.stone_lines(s)), s["carve"], s["tried"]["carve"]), (False, "A lighthouse was finished on day 10.", 1, None, s["tick"]))

    def test_plain_words_where_none_are_given_and_a_dozen_lines_at_the_most(self):
        s, rules = town()
        with_stone(s)
        s["tick"] = 4 * DAY + 1040
        engine._moment(s, rules, "the town became a hamlet", "the hamlet")
        ev = engine.command(s, rules, {"bot": "b1", "custom": "", "law": "carve", "line": "  ", "yes": ["b1", "b2"], "no": []})[0]
        self.assertEqual(ev["carved"], "The town became a hamlet on day 5.")
        s["stone"] = [{"t": 0, "by": "b1", "text": f"line {i}", "why": ""} for i in range(C["stone"])]
        engine._moment(s, rules, "the town became a town", "the town")
        self.assertFalse(engine.fits(s, rules, "carve"))                                    # the stone is full
        self.assertEqual((engine.carved("“A very long line " + "and more " * 30 + "”")[-1], len(engine.carved("x " * 100)) <= 121), (".", True))

    def test_a_town_that_asks_no_model_carves_the_plain_words(self):
        s, rules = town()
        with_stone(s)
        for b in s["bots"].values():
            b["traits"]["sociable"] = 0.9
        engine._moment(s, rules, "the town's wall was closed", "the wall")
        assembled(s, rules)
        cmd = engine.propose(s, rules)
        self.assertEqual((cmd["law"], cmd["custom"]), ("carve", f"We carve into our stone: “The town's wall was closed on day {s['carve']['t'] // DAY + 1}.”"))


class OwnFeasts(unittest.TestCase):
    def test_a_feast_for_the_oldest_day_it_remembers_kept_every_year(self):
        s, rules = town()
        self.assertEqual(engine.occasion(s, rules)["short"], "the founding")
        self.assertTrue(engine.fits(s, rules, "feastday"))
        s["tick"] = 3 * DAY + 1040
        ev = engine.command(s, rules, {"bot": "b1", "custom": "", "law": "feastday", "yes": ["b1", "b2"], "no": ["b3"]})[0]
        self.assertEqual((ev["kept"], ev["feast"], ev["name"]), (True, "the feast of the founding", f"{s['name']} was founded"))
        self.assertEqual(s["own_feasts"], [{"name": "the feast of the founding", "why": f"{s['name']} was founded", "on": 0, "t": 3 * DAY + 1040, "by": "b1"}])
        self.assertNotIn("feastday", engine.laws(s, rules))
        self.assertIsNone(engine.own_feast_today(s, rules))
        s["tick"] = YEAR + 300; engine._memo.clear()                                       # the first day of the next year: the day it was founded, and of the thaw feast
        self.assertEqual((engine.own_feast_today(s, rules), engine.feast_today(s, rules)), ("the feast of the founding", "the feast of the founding and the thaw feast"))
        s["tick"] = YEAR + DAY + 300
        self.assertIsNone(engine.own_feast_today(s, rules))
        s["own_feasts"][0]["on"] = 1                                                          # (on a day of its own it is that feast alone)
        self.assertEqual(engine.feast_today(s, rules), "the feast of the founding")

    def test_the_next_one_is_for_the_next_day_remembered_and_three_at_the_most(self):
        s, rules = town()
        s["tick"] = 2 * DAY
        for i, (why, short) in enumerate((("the town became a hamlet", "the hamlet"), ("the town's wall was closed", "the wall"), ("a mill and bakery was finished", "the mill and bakery"))):
            s["tick"] += DAY
            engine._moment(s, rules, why, short)
        s["tick"] = 6 * DAY + 1040
        no = engine.command(s, rules, {"bot": "b1", "custom": "", "law": "feastday", "yes": ["b1"], "no": ["b2", "b3"]})[0]
        self.assertEqual((no["kept"], engine.occasion(s, rules)["short"]), (False, "the hamlet"))          # a day voted down rests: the next one is offered
        for _ in range(3):
            engine.command(s, rules, {"bot": "b1", "custom": "", "law": "feastday", "yes": ["b1", "b2"], "no": []})
        self.assertEqual([f["name"] for f in s["own_feasts"]], ["the feast of the hamlet", "the feast of the wall", "the feast of the mill and bakery"])
        self.assertEqual([f["on"] for f in s["own_feasts"]], [3, 4, 5])
        self.assertIsNone(engine.occasion(s, rules))
        self.assertFalse(engine.fits(s, rules, "feastday"))

    def test_a_camp_founds_no_feast(self):
        s, rules = world(7)
        self.assertFalse(engine.fits(s, rules, "feastday"))


class Years(unittest.TestCase):
    def test_a_year_that_ends_is_named_after_what_the_town_remembers_of_it(self):
        s, rules = town()
        self.assertIsNone(engine.year_due(s, rules))
        s["tick"] = YEAR
        self.assertEqual((engine.year_due(s, rules), engine.year_name(s, rules, 0)), (0, "the year of the founding"))
        s["tick"] = YEAR + 5 * DAY
        engine._moment(s, rules, "the town's wall was closed", "the wall")
        s["tick"] = 2 * YEAR + 10
        self.assertEqual((engine.year_due(s, rules), engine.year_name(s, rules, 1)), (1, "the year of the wall"))
        self.assertEqual(engine.command(s, rules, {"year": 2, "name": "the year of nothing"}), [])          # (not over yet)
        ev = engine.command(s, rules, {"year": 1, "name": "“The year of the long wall.”"})[0]
        self.assertEqual((ev["k"], ev["year"], ev["name"], s["years"]), ("year_named", 1, "The year of the long wall", {"1": "The year of the long wall"}))
        self.assertEqual(engine.command(s, rules, {"year": 1, "name": "again"}), [])
        self.assertIsNone(engine.year_due(s, rules))
        self.assertEqual(engine.year_name(dict(s, moments=[]), rules, 1), "the quiet year")

    def test_the_stand_in_minds_name_it_at_once(self):
        s, rules = town()
        s["tick"] = YEAR + 30
        cmds = [c for c in minds.Scripted(3).pending(s, rules) if "year" in c]
        self.assertEqual(cmds, [{"year": 0, "name": "the year of the founding"}])

    def test_years_that_ended_before_a_town_had_names_stay_without(self):
        s, rules = town()
        rules = dict(rules, since=dict(rules.get("since") or {}, culture=YEAR + 3 * DAY))
        s["tick"] = YEAR + 4 * DAY
        self.assertIsNone(engine.year_due(s, rules))
        s["tick"] = 2 * YEAR
        self.assertEqual(engine.year_due(s, rules), 1)

    def test_a_town_from_before_is_given_it_when_it_is_opened(self):
        with tempfile.TemporaryDirectory() as d:
            old = json.loads(json.dumps(host.RULES))
            del old["culture"], old["laws"]["kinds"]["carve"], old["laws"]["kinds"]["feastday"]
            rec, state = record.Record.create(os.path.join(d, "old.db"), 7, old)
            try:
                state["tick"] = 3 * DAY
                rec._snapshot(state)
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '27')")
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(state["tick"]),))
                self.assertEqual((engine.ENGINE >= 28, record.ADDED[28]), (True, ("culture", "laws.kinds.carve", "laws.kinds.feastday")))
                self.assertTrue(rec.engine_changed(host.RULES))
                rules = rec.rules()
                self.assertEqual((rules["culture"], rules["since"]["culture"]), (host.RULES["culture"], 3 * DAY))
                self.assertEqual(engine.moments(dict(state, tick=3 * DAY - 1), rules), [])           # its past knew nothing of it
                self.assertEqual([m["short"] for m in engine.moments(state, rules)], ["the founding"])
                self.assertEqual(engine.year_due(dict(state, tick=YEAR + 1), rules), 0)               # its first year ended after it was opened: that one gets a name
                self.assertIsNone(engine.year_due(dict(state, tick=YEAR + 3), dict(rules, since=dict(rules["since"], culture=YEAR + 2))))      # (one that had ended before: none)
            finally:
                rec.close()


class Helpers(unittest.TestCase):
    def test_a_verse_is_two_lines_whatever_the_model_wraps_round_it(self):
        self.assertEqual(society.verse_of("Here is the new verse:\n1. We raised our roofs against the rain\n2. and stood together through the pain."),
                         "We raised our roofs against the rain\nAnd stood together through the pain.")
        self.assertEqual(society.verse_of("“We built the mill beside the stream, and bread is warm, just like a dream.”"),
                         "We built the mill beside the stream,\nAnd bread is warm, just like a dream.")
        self.assertEqual(society.verse_of("We sang. / We ate."), "")                       # too short to be a song
        self.assertEqual(society.verse_of("One line only and nothing to split it at"), "")
        self.assertEqual(society.verse_of("One line only, with a comma"), "One line only,\nWith a comma")       # (where there is a comma, it is two lines)

    def test_words_for_the_stone_and_a_year_s_name(self):
        self.assertEqual(society.carved_line("I propose we carve: “Here the wall was closed, that we may sleep in peace.”"), "Here the wall was closed, that we may sleep in peace.")
        self.assertEqual(society.carved_line("Stone."), "")
        self.assertEqual(society.carved_line("Here it is. The town stands. Day one began."), "Here it is. The town stands. Day one began.")      # (short sentences in a row stay together)
        self.assertEqual(society.carved_line("We founded it on day one. We keep the forest strong. We watch the tower. We welcome strangers."),
                         "We founded it on day one. We keep the forest strong. We watch the tower.")          # (as many as fit in sixteen words)
        self.assertEqual(society.carved_line("When did we start, and who was first?"), "")                   # (a stone asks nothing)
        self.assertEqual(society.carved_line("Pell speaks fast, the rain drumming, we started here, now we stand, the storm cannot break us, the town endures."), "")
        self.assertEqual(society.year_words("The Year of the Long Wall."), "the year of the Long Wall")
        self.assertEqual(society.year_words("I would call it the year of the wall"), "")
        self.assertEqual(society.year_words("the year of " + "very " * 8 + "long"), "")

    def test_what_stands_in_the_town_for_its_painter(self):
        s, rules = town()
        stands(s, "lighthouse", (6, 0), "h98")
        s["wall"] = {"closed": True, "parts": []}
        view = society.town_view(s, rules)
        self.assertTrue(view.startswith(" What stands in the town: a lighthouse at the water's edge, a wall with gates and towers round it, a few houses with roofs of thatch"), view)
        self.assertIn("a meeting place with a fire", view)


class Pictures(unittest.TestCase):
    def test_the_record_keeps_them_and_never_gives_a_number_twice(self):
        with tempfile.TemporaryDirectory() as d:
            rec, state = record.Record.create(os.path.join(d, "w.db"), 7, RULES)
            try:
                png = painting("a town", 64, 40)
                self.assertEqual((rec.keep_picture(10, "b1", PAINTER, png), rec.keep_picture(20, "b2", PAINTER, png)), (1, 2))
                self.assertEqual((rec.picture(2), rec.picture(3)), (png, b""))
                with rec.lock:
                    rec.db.execute("DELETE FROM pictures WHERE n = 1")
                self.assertEqual(rec.keep_picture(30, "b1", PAINTER, png), 3)
            finally:
                rec.close()

    def test_a_painting_is_told_and_only_with_the_rules(self):
        s, rules = town()
        ev = engine.command(s, rules, {"bot": "b1", "painted": 3, "words": "I paint the  wall.", "with": "Z-Image-Turbo"})[0]
        self.assertEqual((ev["k"], ev["picture"], ev["words"], ev["with"]), ("painted", 3, "I paint the wall.", "Z-Image-Turbo"))
        self.assertEqual(engine.command(s, rules, {"bot": "b1", "painted": True}), [])
        old = json.loads(json.dumps(rules)); del old["culture"]
        self.assertEqual(engine.command(s, old, {"bot": "b1", "painted": 4}), [])

    def test_a_picture_comes_as_bytes_or_inside_json(self):
        import base64
        png = painting("x", 16, 16)
        self.assertEqual(tiiny.picture_of(png), png)
        self.assertEqual(tiiny.picture_of(json.dumps({"data": [{"b64_json": base64.b64encode(png).decode()}]}).encode()), png)
        self.assertEqual(tiiny.picture_of(b'{"error": "no"}'), b"")


class Borrowed(WithThoughts):
    """The picture model is loaded for a painting and given back right after."""

    def test_the_plain_picture_model_is_borrowed_and_given_back(self):
        self.assertEqual(self.sched.painter(), PAINTER)                                     # not the add-on that takes less room
        self.sched.ready()
        before = list(self.fake.running)
        data = self.sched.paint("A naive folk painting of a town.", 576, 384, bot="b1")
        self.assertEqual(data[:4], b"\x89PNG")
        self.assertEqual((self.fake.painted, sorted(self.fake.running), self.sched.ours & {PAINTER}, self.sched.painting), (["A naive folk painting of a town."], sorted(before), set(), ""))
        self.assertTrue(any(r["path"].endswith(PAINTER + "/start") for r in self.fake.requests) and any(r["path"].endswith(PAINTER + "/stop") for r in self.fake.requests))
        body = next(r["body"] for r in self.fake.requests if r["path"] == "/v1/image/generate")
        self.assertEqual((body["width"], body["height"], body["app_id"]), (576, 384, "Tiiny People"))

    def test_one_that_was_loaded_already_stays(self):
        self.fake.running.append(PAINTER)
        self.sched.paint("a town", 576, 384)
        self.assertIn(PAINTER, self.fake.running)
        self.assertFalse(any(r["path"].endswith("/stop") for r in self.fake.requests))

    def test_without_room_there_is_no_painting(self):
        self.fake.running = [BIG]
        with self.assertRaises(tiiny.Unavailable) as c:
            self.sched.paint("a town", 576, 384)
        self.assertEqual(c.exception.kind, "model")
        self.assertIn("No room on the Tiiny for Z-Image-Turbo", str(c.exception))
        self.assertEqual(self.fake.running, [BIG])

    def test_without_a_picture_model_there_is_none(self):
        self.fake.models = [m for m in self.fake.models if m["id"] not in (PAINTER, ADD_ON)]
        self.sched._list = None
        self.assertEqual(self.sched.painter(), "")
        with self.assertRaises(tiiny.Unavailable):
            self.sched.paint("a town", 576, 384)


class Words(WithThoughts):
    """What the Tiiny writes for the town's culture."""

    def a_town(self, day=2, minute=600, arrange_more=None):
        def arrange(state):
            cx, cy = state["center"]
            for i, (kind, at) in enumerate((("meeting_place", (3, 0)), ("shelter", (-3, 0)), ("shelter", (-5, 2)), ("shelter", (-5, -2)), ("store", (0, -4)), ("monument", (5, 4)))):
                state["buildings"][f"h90{i}"] = dict({"id": f"h90{i}", "kind": kind, "pos": [cx + at[0], cy + at[1]], "done": True, "progress": 999.0, "by": "b1", "since": 0, "name": "", "touched": 0},
                                                     **({"goods": {"food": 80}} if kind == "store" else {}))
            for b in state["bots"].values():
                b.update(hunger=10.0, energy=90.0)
            state["age"] = 1
            state["tick"] = DAY * day + minute
            if arrange_more:
                arrange_more(state)
            engine._memo.clear()
        return self.town(arrange=arrange)

    def until(self, town_, kind, most=260):
        events = []
        for _ in range(most):
            events += town_.turn()
            if kinds(events, kind):
                break
        return events

    def test_a_verse_at_every_feast_and_an_older_one_sung_again(self):
        self.fake.lean = {"attend": 400}
        town_ = self.a_town(minute=RULES["assembly"]["at"] - 3, arrange_more=lambda st: st.update(feast_due="the feast for the new hamlet"))
        events = self.until(town_, "dispersed")
        verse = kinds(events, "verse")
        self.assertEqual(len(verse), 1, [e["k"] for e in events if e["k"] in ("bell", "feast", "say", "verse", "dispersed")])
        self.assertEqual((verse[0]["text"], verse[0]["feast"]), ("We raised our roofs against the rain,\nAnd stood together through the pain.", "the feast for the new hamlet"))
        sung = [e for e in kinds(events, "say") if e.get("topic") in ("verse", "song")]
        self.assertEqual([e["topic"] for e in sung], ["verse"])                             # (no song yet to sing again)
        asked = [c["messages"][1]["content"] for c in self.chats() if "sings the new verse" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)
        self.assertIn("It is the feast for the new hamlet.", asked[0])
        self.assertNotIn("The verse before went", asked[0])
        # the next feast: the verse sung again, and a new one
        s = town_.state
        s["feast_due"] = "the feast for the new hamlet"
        s["tick"] = (s["tick"] // DAY + 1) * DAY + RULES["assembly"]["at"] - 3
        for b in s["bots"].values():
            b.update(task=None, hunger=10.0, energy=90.0)
        engine._memo.clear()
        events = self.until(town_, "dispersed")
        sung = [(e["topic"], e["text"]) for e in kinds(events, "say") if e.get("topic") in ("verse", "song")]
        self.assertEqual(sung, [("song", "We raised our roofs against the rain,\nAnd stood together through the pain."), ("verse", "We sang beside the fire tonight,\nAnd every face was warm and bright.")])
        asked = [c["messages"][1]["content"] for c in self.chats() if "sings the new verse" in c["messages"][1]["content"]]
        self.assertIn("The verse before went: “We raised our roofs against the rain, / And stood together through the pain.”", asked[-1])
        self.assertEqual([v["text"] for v in story.culture(town_.record, s, town_.rules)["song"]], [verse[0]["text"], "We sang beside the fire tonight,\nAnd every face was warm and bright."])

    def test_the_words_for_the_stone_are_the_proposer_s_own(self):
        self.fake.lean = {"attend": 400}

        def due(state):
            state["carve"] = {"t": 0, "why": f"{state['name']} was founded"}
            at = RULES["assembly"]["at"]
            state["tick"] = DAY * 3 + at - 3
        town_ = self.a_town(arrange_more=due)
        events = self.until(town_, "dispersed")
        custom = kinds(events, "custom")
        self.assertEqual(len(custom), 1, [e["k"] for e in events if e["k"] in ("bell", "assembly", "custom", "dispersed")])
        e = custom[0]
        self.assertEqual((e["law"], e["kept"], e["carved"], e["text"]), ("carve", True, "Here we stood together, and the stone remembers.", "We carve into our stone: “Here we stood together, and the stone remembers.”"))
        asked = [c["messages"][1]["content"] for c in self.chats() if "propose to carve?" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)
        self.assertIn(f"Now this is to be carved: {town_.state['name']} was founded, on day 1.", asked[0])
        self.assertEqual([x["text"] for x in engine.stone_lines(town_.state)], ["Here we stood together, and the stone remembers."])

    def test_the_chronicler_names_the_year(self):
        town_ = self.a_town(day=engine.year_days(RULES), minute=2)
        for _ in range(3):
            town_.turn()
        named = self.events(town_, "year_named")
        self.assertEqual([(e["year"], e["name"]) for e in named], [(0, "the year of the Long Rain")])
        asked = [c["messages"][1]["content"] for c in self.chats() if "Name this year" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)
        self.assertIn(f"The year 1 of {town_.state['name']} has ended.", asked[0])
        self.assertIn(f"- {town_.state['name']} was founded (day 1).", asked[0])

    def test_a_year_the_chronicler_does_not_name_gets_the_plain_name_half_a_day_on(self):
        self.fake.say = "I could not say."
        town_ = self.a_town(day=engine.year_days(RULES), minute=2)
        town_.turn()
        self.assertEqual(self.events(town_, "year_named"), [])
        town_.state["tick"] = YEAR + DAY // 2 + 1; engine._memo.clear()
        town_.turn()
        self.assertEqual([(e["year"], e["name"]) for e in self.events(town_, "year_named")], [(0, "the year of the founding")])

    def test_at_the_end_of_a_season_one_of_them_paints_the_town(self):
        town_ = self.a_town(day=RULES["season_days"], minute=C["paint"]["at"] - 1)
        s = town_.state
        s["bots"]["b5"]["traits"]["curious"] = 0.99
        for _ in range(3):
            town_.turn()
        painted = self.events(town_, "painted")
        self.assertEqual(len(painted), 1)
        p = painted[0]
        self.assertEqual((p["bot"], p["picture"], p["with"], p["when"]), ("b5", 1, "Z-Image-Turbo", "the end of the spring"))
        self.assertEqual(p["words"], "I paint the houses with thatch roofs and the wall around them, seen from the hill. The fire burns in the middle of the town.")
        self.assertEqual(town_.record.picture(1)[:4], b"\x89PNG")
        self.assertEqual(self.fake.painted, [C["paint"]["style"].format(what=p["words"])])
        asked = [c["messages"][1]["content"] for c in self.chats() if "paints a picture of" in c["messages"][1]["content"]]
        self.assertIn("It is the end of the spring.", asked[0])
        self.assertIn("What stands in the town: a stone monument, a few houses with roofs of thatch, a meeting place with a fire.", asked[0])
        self.assertNotIn(PAINTER, self.fake.running)                                         # given back
        for _ in range(3):
            town_.turn()
        self.assertEqual(len(self.events(town_, "painted")), 1)                              # one a season
        self.assertEqual(self.thoughts.paint_now(s, town_.rules), "")                        # and one when asked for: by another of them
        town_.turn()
        last = self.events(town_, "painted")[-1]
        self.assertEqual((last["bot"] != "b5", last["when"]), (True, "a summer day"))

    def test_a_town_opened_later_that_day_paints_once_the_tiiny_has_been_looked_at(self):
        town_ = self.a_town(day=RULES["season_days"], minute=16 * 60 + 30)            # (opened in the afternoon of the first day of summer)
        self.assertIsNone(self.sched.paints)
        self.assertIn("not reached the Tiiny yet", self.thoughts.paint_now(town_.state, town_.rules))
        for _ in range(3):
            town_.turn()
        self.assertEqual(len(self.events(town_, "painted")), 1)                              # (not taken for a Tiiny without a picture model before it was looked at)

    def test_a_painting_goes_before_whatever_else_is_waiting_to_be_written(self):
        self.assertEqual(min(society.Thoughts.FIRST.values()), society.Thoughts.FIRST["paint"])      # (the town stands still for it: nothing else waits behind it)

    def test_switched_off_there_is_none_at_the_end_of_a_season_but_one_can_be_asked_for(self):
        town_ = self.a_town(day=RULES["season_days"], minute=C["paint"]["at"] - 1)
        town_.record.set_setting("paint", False)
        for _ in range(3):
            town_.turn()
        self.assertEqual(self.events(town_, "painted"), [])
        self.assertEqual(self.thoughts.paint_now(town_.state, town_.rules), "")
        town_.turn()
        self.assertEqual(len(self.events(town_, "painted")), 1)

    def test_why_there_is_no_painting(self):
        town_ = self.a_town()
        self.fake.models = [m for m in self.fake.models if m["id"] not in (PAINTER, ADD_ON)]
        self.sched._list = None
        self.sched.paints = ""
        self.assertIn("no picture model", self.thoughts.paint_now(town_.state, town_.rules))

    def test_the_town_stands_still_while_it_is_painted(self):
        town_ = self.a_town()
        self.thoughts.painting = {"bot": "b2", "name": town_.state["bots"]["b2"]["name"], "since": 0}
        with self.assertRaises(tiiny.Unavailable) as c:
            town_.think()
        self.assertEqual((c.exception.kind, str(c.exception)), ("painting", f"{town_.state['bots']['b2']['name']} is painting the town on the Tiiny…"))
        self.thoughts.painting = None


class Page(Words):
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
                    raw = r.read()
                    return r.status, json.loads(raw) if r.headers.get("Content-Type", "").startswith("application/json") else raw
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, json.loads(e.read() or b"{}")
        return live, call

    def test_the_culture_tab_the_pictures_and_the_paint_button(self):
        town_ = self.a_town()
        self.sched.ready()
        live, call = self.served(town_)
        got = call("/api/culture")[1]
        self.assertEqual((got["has"], got["song"], got["stone"], got["years"], got["feasts"], got["pictures"], got["painter"], got["painting"], got["seasons"], got["writes"]),
                         (True, [], [], [], [], [], PAINTER, None, True, True))
        self.assertEqual([m["short"] for m in got["moments"]], ["the founding"])
        self.assertEqual(call("/api/picture?n=1"), (404, {"error": "There is no such painting."}))
        self.assertEqual(call("/api/paint", {}), (200, {"ok": True}))
        self.assertEqual(call("/api/paint", {}), (409, {"error": "A painting is on its way already."}))
        with live.lock:
            town_.apply(town_.think())
        got = call("/api/culture")[1]
        self.assertEqual([(p["n"], p["bot"]) for p in got["pictures"]], [(1, self.events(town_, "painted")[0]["bot"])])
        status, data = call("/api/picture?n=1")
        self.assertEqual((status, data[:4]), (200, b"\x89PNG"))
        self.assertEqual(call("/api/settings", {"paint": False})[1]["paint"], False)
        self.assertEqual(live.status()["paint"], False)
        self.assertIn("painted", server.NEWS)
