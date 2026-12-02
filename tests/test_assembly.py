"""The assembly: late in the afternoon a bell calls the town together. Whoever wants to goes there, they stand in a ring round
the fire, one proposes a custom aloud, a few answer loudly, everyone who came votes, and then they go home."""
import json, os, tempfile, unittest
from pathlib import Path
from town import bots as botlib
from town import engine, host, minds, record, runner, server, society, story
from tests.test_thoughts import WithThoughts
from tests.fake_tiiny import FOR, AGAINST, stands_against

RULES = json.loads((Path(__file__).resolve().parent.parent / "town" / "rules.json").read_text())
RULE = RULES["assembly"]
BELL = RULE["at"] - 1          # the minute before the bell


def still(rules):
    r = json.loads(json.dumps(rules))
    r.pop("weather", None)
    return r


def evening(seed=4, day=1, place=True, rules=None):
    """A town a minute before the bell, with a meeting place three steps from its middle."""
    rules = still(rules or RULES)
    engine._memo.clear()
    s = engine.new_world(seed, rules)
    s["tick"] = rules["day"] * day + BELL
    for b in s["bots"].values():
        b.update(task=None, hunger=10.0, energy=90.0)
    if place:
        cx, cy = s["center"]
        s["buildings"]["h900"] = {"id": "h900", "kind": "meeting_place", "pos": [cx + 3, cy], "done": True, "progress": 999.0, "by": "b1", "since": 0, "name": ""}
    return s, rules


def kinds(events, *want):
    return [e for e in events if e["k"] in want]


def everyone_goes(s, rules, but=()):
    for bid in sorted(s["bots"]):
        if bid not in but and engine.free(s["bots"][bid]):
            engine.command(s, rules, {"bot": bid, "intent": "attend"})


def run(s, rules, ticks, until=None):
    out = []
    for _ in range(ticks):
        new = engine.step(s, rules)
        out += new
        if until and kinds(new, until):
            break
    return out


class Bell(unittest.TestCase):
    def test_the_bell_rings_and_work_stops(self):
        s, rules = evening()
        a, b, c, d = sorted(s["bots"])[:4]
        A, B, C, D = (s["bots"][x] for x in (a, b, c, d))
        A["task"] = {"kind": "gather", "arg": "wood", "path": [], "left": 9, "wait": 0, "spot": list(A["pos"]), "got": 0}
        B["task"] = {"kind": "rest", "arg": "", "path": [], "left": 30, "wait": 0}
        C["task"] = {"kind": "talk", "arg": d, "path": [], "left": 9, "wait": 0, "met": True}
        self.assertNotIn("attend", [o["id"] for o in engine.options(s, rules, sorted(s["bots"])[5])])       # nothing to go to yet
        bell = kinds(engine.step(s, rules), "bell")
        self.assertEqual(len(bell), 1)
        meet = s["assembly"]
        self.assertEqual((bell[0]["pos"], bell[0]["site"], meet["pos"], meet["site"], meet["open"]), (meet["pos"], "h900", s["buildings"]["h900"]["pos"], "h900", 0))
        self.assertIsNone(A["task"])                               # work stops
        self.assertEqual((B["task"]["kind"], C["task"]["kind"]), ("rest", "talk"))       # whoever sleeps, sleeps on; a talk is finished first
        e = sorted(s["bots"])[5]
        opt = next(o for o in engine.options(s, rules, e) if o["id"] == "attend")        # going there is a choice now, for everyone
        self.assertEqual((opt["group"], opt["short"]), ("attend", "the assembly at the meeting place, which is about to begin"))
        self.assertIn("The bell has rung: the town's assembly at the meeting place is about to begin", minds.situation(s, rules, e))
        self.assertEqual(minds.kind_text("attend", [opt], s["bots"][e]),
                         "go to the assembly at the meeting place, which is about to begin: the bell has rung, and the town gathers there now to decide together")
        self.assertEqual(kinds(run(s, rules, 3), "bell"), [])      # once an evening

    def test_when_no_bell_rings(self):
        s, rules = evening(day=1, place=False)                     # no meeting place: only every third evening, in the middle of the town
        self.assertEqual(kinds(engine.step(s, rules), "bell"), [])
        self.assertIsNone(s.get("assembly"))
        s, rules = evening(day=3, place=False)
        bell = kinds(engine.step(s, rules), "bell")
        self.assertEqual((bell[0]["pos"], bell[0]["site"]), (s["center"], ""))
        self.assertIn("the assembly at the middle of the town", next(o["text"] for o in engine.options(s, rules, "b1") if o["id"] == "attend"))
        s, rules = evening()                                       # fewer than three grown-ups are no assembly
        for bid in sorted(s["bots"])[2:]:
            del s["bots"][bid]
        self.assertEqual(kinds(engine.step(s, rules), "bell"), [])
        rules = json.loads(json.dumps(RULES))                      # and nobody is called out into a storm
        rules["weather"] = dict(rules.get("weather") or {}, wet=1.0, storm=1.0, kind="usual")
        for seed in range(3, 60):
            s, _ = evening(seed)
            s["tick"] = rules["day"] + BELL
            if engine.weather(dict(s, tick=s["tick"] + 1), rules)["sky"] == "storm":
                self.assertEqual(kinds(engine.step(s, rules), "bell"), [])
                break
        else:
            self.fail("no stormy evening among these towns")
        old = still(RULES)                                         # a world whose rules know no assembly has none
        del old["assembly"]
        s, _ = evening()
        self.assertEqual(kinds(engine.step(s, old), "bell"), [])


class Gathering(unittest.TestCase):
    def test_they_walk_there_and_stand_in_a_ring(self):
        s, rules = evening()
        engine.step(s, rules)
        everyone_goes(s, rules)
        meet, places = s["assembly"], {}
        cx, cy = meet["pos"]
        for bid, bot in s["bots"].items():
            self.assertEqual(bot["task"]["kind"], "attend")
            places[bid] = tuple(bot["task"]["spot"])
        self.assertEqual(len(set(places.values())), len(places))                   # a place for each
        ring = {(cx + dx, cy + dy) for r in engine.RINGS[:2] for dx, dy in r}
        self.assertTrue(set(places.values()) <= ring)                              # ten of them: the first ring, and two in the second
        self.assertEqual(len(set(places.values()) & {(cx + dx, cy + dy) for dx, dy in engine.RINGS[0]}), 8)
        self.assertTrue(all(8 <= (x - cx) ** 2 + (y - cy) ** 2 <= 10 for x, y in places.values()))      # three steps from the fire, with room between them
        self.assertFalse(all(engine.attending(s, b) for b in s["bots"].values()))  # they have to walk there first
        opened = kinds(run(s, rules, 40, until="assembly"), "assembly")[0]
        self.assertTrue(all(engine.attending(s, b) and tuple(b["pos"]) == places[b["id"]] for b in s["bots"].values()))
        self.assertEqual((len(opened["there"]), opened["away"]), (10, []))         # it waits for whoever is on the way
        self.assertEqual([o["id"] for o in engine.options(s, rules, "b1")], [])    # whoever stands there is not asked what to do next

    def test_no_place_in_the_water_or_where_something_stands(self):
        s, rules = evening()
        cx, cy = s["buildings"]["h900"]["pos"]
        rows = [list(r) for r in s["rows"]]
        water = rules["terrain"]["water"]["char"]
        for dx, dy in ((2, 2), (3, 0)):
            rows[cy + dy][cx + dx] = water
        s["rows"] = ["".join(r) for r in rows]
        s["buildings"]["h901"] = {"id": "h901", "kind": "shelter", "pos": [cx - 2, cy - 2], "done": True, "progress": 999.0, "by": "b1", "since": 0, "name": ""}
        engine._memo.clear()
        engine.step(s, rules)
        everyone_goes(s, rules)
        spots = {tuple(b["task"]["spot"]) for b in s["bots"].values() if b["task"]}
        self.assertEqual(len(spots), 10)
        self.assertFalse(spots & {(cx + 2, cy + 2), (cx + 3, cy), (cx - 2, cy - 2)})

    def test_it_opens_when_half_are_there_or_when_it_is_time(self):
        s, rules = evening()
        engine.step(s, rules)
        five = sorted(s["bots"])[:5]
        everyone_goes(s, rules, but=sorted(s["bots"])[5:])
        for bid in sorted(s["bots"])[5:]:
            s["bots"][bid]["task"] = {"kind": "rest", "arg": "", "path": [], "left": 400, "wait": 0}
        events = run(s, rules, RULE["wait"] + 15, until="assembly")
        opened = kinds(events, "assembly")[0]
        self.assertEqual((opened["there"], opened["away"]), (five, sorted(s["bots"])[5:]))       # half of the ten, and nobody else on the way: it begins
        self.assertTrue(RULE["gather"] <= opened["t"] - s["assembly"]["t"] < RULE["wait"])       # (not at once: everyone gets a moment to make up their mind)
        self.assertEqual((s["assembly"]["open"], s["assembly"]["end"]), (opened["t"], opened["t"] + RULE["length"]))
        self.assertIn("the assembly at the meeting place, which has begun", next(o["text"] for o in engine.options(dict(s, bots=dict(s["bots"], b9=dict(s["bots"]["b9"], task=None))), rules, "b9") if o["id"] == "attend"))
        # fewer than half: it waits for them, and then begins with whoever came
        s, rules = evening()
        engine.step(s, rules)
        everyone_goes(s, rules, but=sorted(s["bots"])[3:])
        for bid in sorted(s["bots"])[3:]:
            s["bots"][bid]["task"] = {"kind": "rest", "arg": "", "path": [], "left": 400, "wait": 0}
        events = run(s, rules, RULE["wait"] + 15, until="assembly")
        self.assertEqual(kinds(events, "assembly")[0]["t"] - s["assembly"]["t"], RULE["wait"])
        self.assertEqual(len(kinds(events, "assembly")[0]["there"]), 3)
        # one alone is no assembly
        s, rules = evening()
        engine.step(s, rules)
        everyone_goes(s, rules, but=sorted(s["bots"])[1:])
        for bid in sorted(s["bots"])[1:]:
            s["bots"][bid]["task"] = {"kind": "rest", "arg": "", "path": [], "left": 400, "wait": 0}
        events = run(s, rules, RULE["wait"] + 15, until="dispersed")
        self.assertEqual(kinds(events, "assembly"), [])
        gone = kinds(events, "dispersed")[0]
        self.assertEqual((gone["opened"], gone["there"], len(gone["away"])), (False, ["b1"], 9))
        self.assertIsNone(s["assembly"])
        self.assertIsNone(s["bots"]["b1"]["task"])

    def test_children_come_along_but_have_no_say(self):
        s, rules = evening()
        kid = s["bots"]["b3"]
        kid["born"] = s["tick"] - 5 * rules["day"]
        self.assertEqual(botlib.stage(kid, s["tick"], rules), "child")
        engine.step(s, rules)
        self.assertIn("attend", [o["id"] for o in engine.options(s, rules, "b3")])
        everyone_goes(s, rules, but=sorted(s["bots"])[5:])         # five go, one of them the child: four of nine grown-ups are not half
        for bid in sorted(s["bots"])[5:]:
            s["bots"][bid]["task"] = {"kind": "rest", "arg": "", "path": [], "left": 400, "wait": 0}
        opened = kinds(run(s, rules, RULE["wait"] + 15, until="assembly"), "assembly")[0]
        self.assertEqual(opened["t"] - s["assembly"]["t"], RULE["wait"])
        self.assertIn("b3", opened["there"])
        self.assertNotIn("b3", opened["away"])
        self.assertEqual(len(opened["away"]), 5)


class Together(unittest.TestCase):
    def opened(self, away=()):
        s, rules = evening()
        engine.step(s, rules)
        everyone_goes(s, rules, but=away)
        for bid in away:
            s["bots"][bid]["task"] = {"kind": "rest", "arg": "", "path": [], "left": 400, "wait": 0}
        run(s, rules, RULE["wait"] + 15, until="assembly")
        return s, rules

    def test_it_lasts_a_while_and_then_they_go_home(self):
        s, rules = self.opened(away=("b9",))
        opened = s["assembly"]["open"]
        low = {bid: b["social"] for bid, b in s["bots"].items()}
        knew = s["bots"]["b1"]["bonds"].get("b2", {"k": 0.0})["k"]
        events = run(s, rules, 80, until="dispersed")
        gone = kinds(events, "dispersed")[0]
        self.assertEqual(gone["t"], opened + RULE["length"])
        self.assertEqual((gone["opened"], gone["away"], len(gone["there"])), (True, ["b9"], 9))
        self.assertIsNone(s["assembly"])
        self.assertEqual(s["assembled"], {"t": gone["t"], "there": gone["there"], "away": ["b9"]})        # who came and who stayed away is remembered
        self.assertTrue(all(s["bots"][bid]["task"] is None for bid in gone["there"]))
        self.assertGreater(s["bots"]["b1"]["social"], low["b1"] + 5)                                        # standing among the others is company
        self.assertLess(s["bots"]["b9"]["social"], low["b9"])
        self.assertEqual(s["bots"]["b1"]["bonds"]["b2"]["k"], round(knew + 0.01, 3))                      # and whoever was there knows the others a little better
        self.assertNotIn("attend", [o["id"] for o in engine.options(s, rules, "b1")])
        told = minds.lately([gone], s, "b1"), minds.lately([gone], s, "b9")
        self.assertEqual(told, ("was at the town's assembly", "stayed away from the town's assembly"))

    def test_words_said_to_everyone_keep_it_together(self):
        s, rules = self.opened()
        t, end = s["tick"], s["assembly"]["end"]
        self.assertEqual(engine.command(s, rules, {"assembly": "hold"}), [])
        self.assertEqual(s["assembly"]["end"], end)                                # (it lasts longer than that anyway)
        s["tick"] = end - 2
        engine.command(s, rules, {"assembly": "hold"})
        self.assertEqual(s["assembly"]["end"], end + 6)                            # words are on their way: a little longer
        out = engine.command(s, rules, {"bot": "b1", "say": "We share the first catch of every day.", "to": "all", "hold": 12})
        self.assertEqual((out[0]["k"], out[0]["to"], out[0]["hold"]), ("say", "all", 12))
        self.assertEqual(s["bots"]["b1"]["said"][:4], [s["tick"], "We share the first catch of every day.", "all", 12])
        self.assertEqual(s["assembly"]["end"], s["tick"] + 16)                     # until it has been heard
        s["tick"] = s["assembly"]["t"] + RULE["most"] - 3                          # but never past the hour the town has for it
        engine.command(s, rules, {"assembly": "hold"})
        engine.command(s, rules, {"bot": "b2", "say": "No, I am against it.", "to": "all", "hold": 30})
        self.assertEqual(s["assembly"]["end"], s["assembly"]["t"] + RULE["most"])
        gone = kinds(run(s, rules, 10, until="dispersed"), "dispersed")
        self.assertEqual(gone[0]["t"], s["assembled"]["t"])

    def test_the_count_is_seen_and_then_they_go(self):
        s, rules = self.opened(away=("b9", "b8"))
        out = engine.command(s, rules, {"bot": "b1", "custom": "We share our fish.", "yes": ["b1", "b2", "b3", "b4", "b5"], "no": ["b6", "b7", "b10"]})[0]
        self.assertEqual((out["kept"], out["yes"], out["no"], out["pos"]), (True, 5, 3, s["assembly"]["pos"]))
        meet = s["assembly"]
        self.assertEqual(meet["votes"], {"b1": 1, "b2": 1, "b3": 1, "b4": 1, "b5": 1, "b6": 0, "b7": 0, "b10": 0})      # who was for it and who against: over their heads
        self.assertEqual((meet["custom"]["text"], meet["custom"]["kept"], meet["end"]), ("We share our fish.", True, s["tick"] + RULE["after"]))
        self.assertEqual(s["customs"], ["We share our fish."])
        gone = kinds(run(s, rules, 40, until="dispersed"), "dispersed")[0]
        self.assertEqual(gone["t"], out["t"] + RULE["after"])

    def test_a_starving_body_leaves_and_the_assembly_goes_on(self):
        s, rules = self.opened()
        A = s["bots"]["b1"]
        A.update(hunger=95.0, pack={"food": 2})
        engine.step(s, rules)
        self.assertEqual((A["task"]["kind"], A["task"].get("reflex")), ("eat", True))
        self.assertFalse(engine.attending(s, A))
        self.assertIsNotNone(s["assembly"])
        self.assertIn("b1", s["assembly"]["came"])                 # it was there
        # and whoever is very hungry or worn out isn't drawn there in the first place
        B = dict(s["bots"]["b2"], task=None)
        opt = {"id": "attend"}
        self.assertGreater(minds.weigh(s, rules, B, opt), 85)
        self.assertEqual(minds.weigh(s, rules, dict(B, hunger=70.0), opt), 0)
        self.assertEqual(minds.weigh(s, rules, dict(B, energy=15.0), opt), 0)
        shy, fond = dict(B, traits=dict(B["traits"], sociable=0.05)), dict(B, traits=dict(B["traits"], sociable=0.95))
        self.assertLess(minds.weigh(s, rules, shy, opt), minds.weigh(s, rules, fond, opt))

    def test_nobody_walks_up_to_someone_at_the_assembly_for_a_talk(self):
        s, rules = self.opened(away=("b9",))
        s["bots"]["b9"].update(task=None, pos=list(s["bots"]["b1"]["pos"]))
        ids = [o["id"] for o in engine.options(s, rules, "b9")]
        self.assertFalse([i for i in ids if i.startswith("talk:")])
        self.assertIn("attend", ids)


class Kept(unittest.TestCase):
    def test_a_town_of_stand_in_minds_gathers_and_the_past_replays(self):
        with tempfile.TemporaryDirectory() as d:
            rec, state = record.Record.create(os.path.join(d, "w.db"), 4, still(RULES))
            try:
                state["tick"] = RULES["day"] * 3 + BELL - 30       # the third evening: also a town without a meeting place gathers
                rec._snapshot(state)
                town = runner.Town(rec, state, minds.Scripted(4))
                events = []
                for _ in range(200):
                    events += town.turn()
                self.assertEqual([e["k"] for e in kinds(events, "bell", "assembly", "dispersed")], ["bell", "assembly", "dispersed"])
                gone = kinds(events, "dispersed")[0]
                self.assertGreaterEqual(len(gone["there"]), 5)
                self.assertEqual(kinds(events, "custom"), [])      # without the Tiiny's words nothing is proposed: they keep each other company
                self.assertEqual(engine.digest(rec.latest()), engine.digest(state))
                mid = kinds(events, "assembly")[0]["t"] + 5
                self.assertEqual(engine.digest(rec.state_at(mid)), engine.digest(rec.state_at(mid)))
                self.assertTrue(rec.state_at(mid)["assembly"]["open"])
            finally:
                rec.close()

    def test_a_world_from_before_gets_its_assembly(self):
        with tempfile.TemporaryDirectory() as d:
            old = still(RULES)
            del old["assembly"]
            rec, state = record.Record.create(os.path.join(d, "old.db"), 4, old)
            try:
                with rec.lock:
                    rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '10')")
                self.assertNotIn("assembly", rec.rules())
                self.assertTrue(rec.engine_changed(host.RULES))
                self.assertEqual(rec.rules()["assembly"], RULES["assembly"])
                self.assertNotIn("weather", rec.rules())           # nothing it has is changed: a still sky stays still
            finally:
                rec.close()


class Words(WithThoughts):
    """With the Tiiny's words: the proposal, what a few call out about it, and the count."""
    def at_evening(self, state):
        state["tick"] = RULES["day"] + BELL - 2
        cx, cy = state["center"]
        state["buildings"]["h900"] = {"id": "h900", "kind": "meeting_place", "pos": [cx + 3, cy], "done": True, "progress": 999.0, "by": "b1", "since": 0, "name": ""}
        for b in state["bots"].values():
            b.update(hunger=10.0, energy=90.0)

    def held(self, town, ticks=140):
        out = []
        for _ in range(ticks):
            out += town.turn()
            if kinds(out, "dispersed"):
                break
        return out

    def test_someone_proposes_a_few_answer_and_everyone_there_votes(self):
        self.fake.lean = {"attend": 400}                           # the bell rings, and they come
        town = self.town(arrange=self.at_evening)
        s = town.state
        events = self.held(town)
        order = [e["k"] for e in kinds(events, "bell", "assembly", "custom", "dispersed")]
        self.assertEqual(order, ["bell", "assembly", "custom", "dispersed"])
        opened, custom, gone = kinds(events, "assembly")[0], kinds(events, "custom")[0], kinds(events, "dispersed")[0]
        loud = [e for e in kinds(events, "say") if e.get("to") == "all"]
        self.assertTrue(3 <= len(loud) <= 5, loud)                 # the proposal, and two to four who answer
        proposal, answers = loud[0], loud[1:]
        self.assertEqual((proposal["bot"], proposal["text"]), (custom["bot"], "We share our food with whoever is hungry."))
        self.assertIn(proposal["bot"], opened["there"])
        self.assertTrue(opened["t"] <= proposal["t"] < answers[0]["t"] < custom["t"] < gone["t"])
        for one, two in zip(loud, loud[1:]):                       # one after the other: a line when the one before has been heard
            self.assertGreaterEqual(two["t"] - one["t"], one["hold"])
        self.assertEqual(len({e["bot"] for e in answers}), len(answers))           # everyone speaks once
        self.assertNotIn(proposal["bot"], [e["bot"] for e in answers])
        for e in answers:                                          # each on the side its vote put it on: the code says who is for what, the writer finds the words
            self.assertIn(e["bot"], custom["for"] + custom["against"])
            self.assertIn(e["text"], FOR if e["bot"] in custom["for"] else AGAINST, e)
        # everyone who came has a vote, and nobody else
        came = [k for k in gone["there"]]
        self.assertEqual(sorted(custom["for"] + custom["against"]), sorted(k for k in came if k in opened["there"]))
        self.assertEqual(custom["yes"] + custom["no"], len(opened["there"]))
        self.assertEqual((custom["kept"], s["customs"]), (True, ["We share our food with whoever is hungry."]))
        self.assertEqual(gone["t"] - custom["t"], RULE["after"])   # the count is seen for a while, and then they go
        asked = [c["messages"][1]["content"] for c in self.chats() if "answer, loudly" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)                            # one scene for all of them
        names = {b["id"]: b["name"] for b in s["bots"].values()}
        told = asked[0]
        for e in answers:
            who = s["bots"][e["bot"]]
            self.assertEqual(stands_against(told, names[e["bot"]]), e["bot"] in custom["against"])       # the writer is told which side each is on, in words of its own
            self.assertIn(f"{botlib.called(who)}, called ", told)
            self.assertIn(f"To {who['name']}, {names[custom['bot']]} is ", told)
        self.assertIn(f"{botlib.called(s['bots'][custom['bot']])} has just proposed a custom for everyone: “We share our food with whoever is hungry.”", told)
        self.assertIn("in this order: " + ", ".join(names[e["bot"]] for e in answers) + ".", told)
        votes = [r["body"] for r in self.fake.asked("/v1/systemone") if "proposes a custom" in json.dumps(r["body"]["questions"])]
        self.assertEqual(len(votes), len(opened["there"]) - 1)
        self.assertEqual(town.record.latest()["customs"], s["customs"])
        self.assertEqual(engine.digest(town.record.latest()), engine.digest(s))
        for _ in range(40):
            town.turn()
        self.assertEqual(len(self.events(town, "custom")), 1)      # one evening, one proposal

    def test_the_story_tells_it_as_one_and_the_page_is_shown_it(self):
        self.fake.lean = {"attend": 400}
        town = self.town(arrange=self.at_evening)
        s, rec = town.state, town.record
        events = self.held(town)
        opened, custom, gone = kinds(events, "assembly")[0], kinds(events, "custom")[0], kinds(events, "dispersed")[0]
        loud = [e for e in kinds(events, "say") if e.get("to") == "all"]
        cards = story.cards(rec, rec.first_tick(), s["tick"])
        mine = [c for c in cards if c["kind"] == "assembly"]
        self.assertEqual(len(mine), 1)
        card = mine[0]
        self.assertEqual((card["t"], card["site"], card["there"], card["away"]), (opened["t"], "h900", gone["there"], gone["away"]))
        self.assertEqual([(l["bot"], l["text"]) for l in card["lines"]], [(e["bot"], e["text"]) for e in loud])       # the proposal and what was called out, in their order
        self.assertEqual((card["bot"], card["text"], card["kept"], card["yes"], card["no"], card["for"]), (custom["bot"], custom["text"], True, custom["yes"], custom["no"], custom["for"]))
        self.assertFalse([c for c in cards if c["kind"] == "custom"])              # the count is told with its assembly, not once more
        said = {l["text"] for c in cards if c["kind"] in ("talk", "said") for l in c["lines"]}
        self.assertFalse(said & {e["text"] for e in loud})                         # and what was called out to everyone is nobody's talk
        own = story.talks([e for e in rec.events(0, s["tick"], kinds=["say"]) if e["bot"] == custom["bot"]])
        self.assertTrue([t for t in own if t.get("loud") and t["lines"][0]["text"] == custom["text"]])        # (on the proposer's own card it stands as called out)
        self.assertEqual(story.cards(rec, opened["t"] + 1, s["tick"]), [c for c in cards if c["t"] > opened["t"]])    # a stretch that begins after it has no half of it
        # the page: where the town gathers, the words said to everyone, and the count over every head
        during = server.frame(rec.state_at(loud[0]["t"] + 1), RULES)
        self.assertEqual((during["meet"]["x"], during["meet"]["y"], during["meet"]["site"], during["meet"]["open"], during["meet"]["votes"]),
                         (*s["buildings"]["h900"]["pos"], "h900", opened["t"], {}))
        speaker = next(b for b in during["bots"] if b["id"] == loud[0]["bot"])
        self.assertEqual((speaker["said"], speaker["said_to"], speaker["task"], speaker["moving"]), (loud[0]["text"], "all", "attend", False))
        counted = server.frame(rec.state_at(custom["t"] + 1), RULES)["meet"]
        self.assertEqual(counted["votes"], dict({b: 0 for b in custom["against"]}, **{b: 1 for b in custom["for"]}))
        self.assertEqual((counted["custom"]["text"], counted["custom"]["kept"], counted["custom"]["bot"]), (custom["text"], True, custom["bot"]))
        self.assertNotIn("meet", server.frame(s, RULES))                           # they have gone home
        # the chronicler is told, and so is whoever writes for someone who was there, or wasn't
        facts = self.thoughts._day_facts(s, RULES, 1, {b["id"]: b["name"] for b in s["bots"].values()})
        self.assertTrue([f for f in facts if f.startswith(f"The town held its assembly: {len(gone['there'])} came")], facts)
        self.assertIn("was at the town's assembly", minds.lately_of(rec, s, RULES, gone["there"][0]))
        mem = self.thoughts.memory.recent(custom["bot"], s["tick"], kinds=["event"])
        self.assertIn(f"The town took up the custom I proposed: “{custom['text']}”", [m["text"] for m in mem])
        # staying away is noticed: whoever was there asks about it the next day, and whoever wasn't asks what was decided
        there, away = s["bots"][gone["there"][0]], dict(s["bots"][gone["there"][1]])
        s["assembled"] = dict(s["assembled"], there=[there["id"]], away=[away["id"]])
        topics = lambda A, B: {k: text for _, k, text, _ in self.thoughts._topics(s, RULES, A, B)}
        he = botlib.pro(away)["he"]
        self.assertEqual(topics(there, away)["the assembly"], f"The town held its assembly, and {away['name']} did not come. {there['name']} was there, and asks {away['name']} why {he} stayed away.")
        self.assertIn(f"{away['name']} asks {there['name']}, who was there, what was said and decided.", topics(away, there)["the assembly"])
        s["tick"] += RULES["day"]
        self.assertNotIn("the assembly", topics(there, away))                      # a day later it is no longer talked about

    def test_a_custom_the_town_votes_down_is_not_kept(self):
        self.fake.lean, self.fake.yes = {"attend": 400}, 0.0
        town = self.town(arrange=self.at_evening)
        events = self.held(town)
        custom = kinds(events, "custom")[0]
        self.assertEqual((custom["kept"], custom["yes"], town.state["customs"]), (False, 1, []))
        answers = [e for e in kinds(events, "say") if e.get("to") == "all"][1:]
        self.assertTrue(answers and all(e["text"] in AGAINST for e in answers))    # nobody but the proposer was for it: nobody speaks for it

    def test_who_stays_away_has_no_vote(self):
        self.fake.lean = {"attend": 400}

        def arrange(state):
            self.at_evening(state)
            for bid in sorted(state["bots"])[6:]:                  # four of the ten sleep through it
                state["bots"][bid]["task"] = {"kind": "rest", "arg": "", "path": [], "left": 400, "wait": 0}
                state["bots"][bid]["energy"] = 5.0
        town = self.town(arrange=arrange)
        events = self.held(town)
        opened, custom, gone = kinds(events, "assembly")[0], kinds(events, "custom")[0], kinds(events, "dispersed")[0]
        asleep = set(sorted(town.state["bots"])[6:])
        self.assertTrue(asleep <= set(opened["away"]) and asleep <= set(gone["away"]))
        self.assertEqual(sorted(custom["for"] + custom["against"]), sorted(opened["there"]))      # whoever stood there when it began, and nobody else
        self.assertTrue(4 <= custom["yes"] + custom["no"] <= 6)
        self.assertFalse(set(custom["for"] + custom["against"]) & asleep)

    def test_not_the_same_voices_every_evening_and_each_stands_to_it_in_words_of_its_own(self):
        town = self.town()
        s, t = town.state, self.thoughts
        t._look(s, RULES, [])
        ids = sorted(s["bots"])
        voters = [{"id": b, "name": s["bots"][b]["name"], "sit": "…", "rel": "a friend", "how": None, "card": society.card(s["bots"][b], "adult"), "keen": 0.9 if i < 4 else 0.3} for i, b in enumerate(ids[1:])]
        job = {"kind": "assembly", "key": 7, "tick": s["tick"], "bot": ids[0], "name": s["bots"][ids[0]]["name"], "sit": "…", "customs": [], "voters": voters, "how": None}
        asked = []
        self.sched.chat = lambda system, user, tokens=60, thinking=False, purpose="", bot="", on_text=None, stop=None: (asked.append(user), "")[1]
        side = {v["id"]: i % 2 == 0 for i, v in enumerate(voters)}
        spoke = []
        for _ in range(6):
            t._debate(job, "We greet each other in the morning.", side, {v["id"]: 0.3 for v in voters}, iter(range(99)))
            spoke.append(set(t.spoke))
            for v in voters:
                if v["id"] in t.spoke:
                    self.assertEqual(stands_against(asked[-1], v["name"]), not side[v["id"]])      # whatever the words: for is for, against is against
        self.assertTrue(all(len(x) == 4 for x in spoke))                              # nine have a vote: four of them answer
        self.assertFalse(spoke[0] == spoke[1] == spoke[2])                             # not the same four every evening
        self.assertGreater(len(set().union(*spoke)), 5)
        said = " ".join(a.split("answer, loudly, so that all can hear.")[1].split("\n")[0] for a in asked)
        self.assertGreaterEqual(sum(1 for words in ("all for it", "finds it fair", "glad that someone said it", "wants none of it", "more trouble than good", "done well without", "doubts that anyone", "a little offended") if words in said), 4)

    def test_what_is_told_about_a_speaker_is_no_line(self):
        town = self.town()
        s, t = town.state, self.thoughts
        t._look(s, RULES, [])
        a, b = sorted(s["bots"])[:2]
        A, B = s["bots"][a]["name"], s["bots"][b]["name"]
        job = {"kind": "assembly", "key": 7, "tick": s["tick"], "bot": a, "name": A, "sit": "…", "customs": [], "how": None,
               "voters": [{"id": b, "name": B, "sit": "…", "rel": "a friend", "how": None, "card": "…", "keen": 0.5}]}
        self.sched.chat = lambda system, user, tokens=60, thinking=False, purpose="", bot="", on_text=None, stop=None: on_text(f"{B}: {B} cheers: Stories bring us together!\n")
        t._debate(job, "We tell a story every full moon.", {b: True}, {b: 0.4}, iter(range(99)))
        self.assertEqual([c["say"] for c in t.done if "say" in c], ["Stories bring us together!"])       # “Senwen cheers: …” (seen on the device): the words alone

    def test_only_one_of_them_begins_with_i_say(self):
        town = self.town()
        s, t = town.state, self.thoughts
        t._look(s, RULES, [])
        a, b, c, d = sorted(s["bots"])[:4]
        name = lambda x: s["bots"][x]["name"]
        job = {"kind": "assembly", "key": 7, "tick": s["tick"], "bot": a, "name": name(a), "sit": "…", "customs": [], "how": None,
               "voters": [{"id": x, "name": name(x), "sit": "…", "rel": "a friend", "how": None, "card": "…", "keen": 0.5} for x in (b, c, d)]}
        lines = {b: "I say no, it's not fair. Why should we give our extra to strangers?", c: "I say yes, at last someone speaks sense. Sharing makes us all stronger.", d: "I say no. Never."}
        self.sched.chat = lambda system, user, tokens=60, thinking=False, purpose="", bot="", on_text=None, stop=None: on_text("".join(
            f"{n}: {lines[x]}\n" for n in user.split("in this order: ")[1].split(". Begin")[0].split(", ") for x in lines if name(x) == n))
        t._debate(job, "We share our extra food with the ones who have none.", {b: False, c: True, d: False}, {b: 0.4, c: 0.4, d: 0.4}, iter(range(99)))
        said = [c_["say"] for c_ in t.done if "say" in c_]
        self.assertEqual(len(said), 2)
        self.assertTrue(said[0].startswith("I say"), said)                                 # the first one to say it that way may
        self.assertTrue(said[1] in ("It's not fair. Why should we give our extra to strangers?", "At last someone speaks sense. Sharing makes us all stronger.", "I say no. Never."), said)
        self.assertEqual(society.I_SAY.sub("", "I say yes, for every tale is a thread."), "every tale is a thread.")

    def test_told_about_instead_of_spoken_it_is_asked_once_more(self):
        town = self.town()
        s, t = town.state, self.thoughts
        t._look(s, RULES, [])
        a, b, c = sorted(s["bots"])[:3]
        A, B, C = (s["bots"][x]["name"] for x in (a, b, c))
        job = {"kind": "assembly", "key": 7, "tick": s["tick"], "bot": a, "name": A, "sit": "…", "customs": [], "how": None,
               "voters": [{"id": x, "name": s["bots"][x]["name"], "sit": "…", "rel": "a friend", "how": None, "card": "…", "keen": 0.5} for x in (b, c)]}
        answers, asked = [f"{B}: {B} says it’s unnecessary, and is tired of being asked.\n{C}: {C} agrees, and is happy someone thought of it.\n",      # seen on the device
                          f":{B}: No. I lend nothing that I need myself.\n\n:{C}: Yes, and gladly: we are neighbours.\n"], []       # (and so was a colon before each name)
        self.sched.chat = lambda system, user, tokens=60, thinking=False, purpose="", bot="", on_text=None, stop=None: (asked.append(user), on_text(answers.pop(0)))[0]
        t._debate(job, "We lend our baskets to whoever asks.", {b: False, c: True}, {b: 0.4, c: 0.4}, iter(range(99)))
        self.assertEqual([c_["say"] for c_ in t.done if "say" in c_], ["No. I lend nothing that I need myself.", "Yes, and gladly: we are neighbours."])
        self.assertEqual((len(asked), asked[1].endswith(society.SPOKEN), "(“I”, “we”, “you”)" in asked[0]), (2, True, True))

    def test_no_custom_twice_and_none_cut_off(self):
        town = self.town()
        t = self.thoughts
        b = sorted(town.state["bots"])[0]
        have = ["We share the best view of each hill with the one who climbs it last."]
        job = lambda: {"kind": "assembly", "key": 7, "tick": town.state["tick"], "bot": b, "name": "Miro", "sit": "…", "customs": list(have), "voters": [], "how": None}
        answers, asked = [], []
        self.sched.chat = lambda system, user, tokens=60, thinking=False, purpose="", bot="", on_text=None, stop=None: (asked.append(user), answers.pop(0))[1]
        answers[:] = ["We take turns sharing the best view of each hill with the one who climbs it last, and also with the old.", "We greet each other every morning."]
        t._think_assembly(job())
        self.assertEqual([c["custom"] for c in t.done if "custom" in c], ["We greet each other every morning."])       # asked once more, for something else
        self.assertEqual([(c["say"], c["to"], c["_n"]) for c in t.done if "say" in c], [("We greet each other every morning.", "all", 0)])      # and said aloud, before the count
        self.assertTrue(asked[1].endswith(society.OTHER))
        t.done.clear()
        answers[:] = ["We share the best view of each hill with the one who climbs it last.", "We share the best view of each hill with the one who climbs it last, always."]
        t._think_assembly(job())
        self.assertEqual(list(t.done), [])                                                                              # the same again: nothing is proposed tonight
        answers[:] = ["We take turns gathering food so that no one in the town is ever left"]
        t._think_assembly(job())
        self.assertEqual(list(t.done), [])                                                                              # cut off in the middle: no custom

    def test_a_custom_in_the_mould_of_the_ones_before_is_asked_for_again(self):
        town = self.town()
        t = self.thoughts
        b = sorted(town.state["bots"])[0]
        job = lambda: {"kind": "assembly", "key": 7, "tick": town.state["tick"], "bot": b, "name": "Miro", "sit": "…", "customs": [], "voters": [], "how": None}
        answers, asked = [], []
        self.sched.chat = lambda system, user, tokens=60, thinking=False, purpose="", bot="", on_text=None, stop=None: (asked.append(user), answers.pop(0))[1]
        # two customs with one turn of phrase are a town's own way of speaking; a third one in it is a rut
        for said in ("We bake bread together at every new moon to keep the old ways alive.", "We mend the nets as one each spring to keep the old ways alive."):
            answers[:] = [said]
            t._think_assembly(job())
        self.assertEqual(len([c for c in t.done if "custom" in c]), 2)
        t.done.clear(); del asked[:]
        answers[:] = ["We walk the bounds at midsummer to keep the old ways alive.", "We mend each other's tools before the first frost."]
        t._think_assembly(job())
        self.assertEqual([c["custom"] for c in t.done if "custom" in c], ["We mend each other's tools before the first frost."])
        self.assertTrue(asked[1].endswith(society.OTHER + " Without the words “to keep the old ways alive”."), asked[1][-160:])       # told which turn of phrase to do without
        t.done.clear()
        answers[:] = ["We carve a post for every child to keep the old ways alive.", "We greet the rain as it comes to keep the old ways alive."]
        t._think_assembly(job())
        self.assertEqual(list(t.done), [])                                                                              # the old mould twice more: nothing is proposed tonight
        # a town that is opened again knows the customs proposed before, whatever became of them
        again = society.Thoughts(self.sched, town.record, seed=3, sync=True)
        for text, kept in (("We bake bread together at every new moon to keep the old ways alive.", True), ("We mend the nets as one each spring to keep the old ways alive.", False)):
            engine.command(town.state, town.rules, {"bot": b, "custom": text, "yes": [b] if kept else [], "no": [] if kept else [b]})
        town.record.save_tick(town.state["tick"], [], [{"t": town.state["tick"], "k": "custom", "bot": b, "text": text, "kept": kept} for text, kept in
                                                         (("We bake bread together at every new moon to keep the old ways alive.", True), ("We mend the nets as one each spring to keep the old ways alive.", False))], town.state)
        again._look(town.state, town.rules, [])
        self.assertEqual(again.moulds.turns("We walk the bounds at midsummer to keep the old ways alive."), ["to keep the old ways alive"])

    def test_over_its_budget_the_town_stands_together_without_a_proposal(self):
        self.fake.lean = {"attend": 400}
        town = self.town(arrange=self.at_evening)
        self.sched.over_budget = lambda part=1.0: True
        events = self.held(town)
        self.assertEqual([e["k"] for e in kinds(events, "bell", "assembly", "custom", "dispersed")], ["bell", "assembly", "dispersed"])
        self.assertEqual(kinds(events, "dispersed")[0]["t"] - kinds(events, "assembly")[0]["t"], RULE["length"])
        self.assertFalse([e for e in kinds(events, "say") if e.get("to") == "all"])

    def test_what_was_still_to_be_said_when_they_went_home_stays_unsaid(self):
        town = self.town()
        s, t = town.state, self.thoughts
        t.done.append({"bot": "b1", "say": "We keep quiet by the water.", "to": "all", "_meet": 99, "_n": 0})
        t.done.append({"bot": "b1", "custom": "We keep quiet by the water.", "yes": ["b1"], "no": [], "_meet": 99, "_n": 1})
        self.assertEqual(t.collect(s), [])                         # no assembly is on: nothing of it reaches the world
        self.assertEqual(list(t.done), [])


if __name__ == "__main__":
    unittest.main()
