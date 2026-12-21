"""The minds that ask the Tiiny, and sharing the device, against a stand-in Tiiny (tests/fake_tiiny.py)."""
import json, os, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
from town import engine, minds, record, runner, scheduler, server, tiiny
from tests.fake_tiiny import BIG, CHAT, DECISION, KEY, FakeTiiny

RULES = json.loads((Path(__file__).resolve().parent.parent / "town" / "rules.json").read_text())


class Clock:
    """Time the test moves by hand."""
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class Base(unittest.TestCase):
    running = (DECISION,)

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.fake = FakeTiiny(running=self.running)
        self.addCleanup(self.fake.close)
        self.clock = Clock()
        self.dev = tiiny.Device(self.fake.config(self.dir.name))
        self.sched = scheduler.Scheduler(self.dev, clock=self.clock)

    def town(self, seed=4, name="w.db"):
        rec, state = record.Record.create(os.path.join(self.dir.name, name), seed, RULES)
        self.addCleanup(rec.close)
        return runner.Town(rec, state, minds.OnTiiny(self.sched, seed=seed))

    def why(self, fn=None):
        with self.assertRaises(tiiny.Unavailable) as c:
            (fn or self.sched.ready)()
        return c.exception

    def stops(self):
        return [r["path"] for r in self.fake.requests if r["path"].endswith("/stop")]

    def always_refused(self, mind, state, rules, words):
        """What `mind` decides when the Tiiny refuses the question that holds `words` every time it is asked: the world
        is told what is wrong and waits, GIVE_UP - 1 times, and then it is decided without the Tiiny."""
        self.fake.refuses = words
        for _ in range(minds.OnTiiny.GIVE_UP - 1):
            e = self.why(lambda: mind.pending(state, rules))
            self.assertEqual((e.kind, "refused by the test" in str(e)), ("error", True), e)
        return mind.pending(state, rules)


class Choices(Base):
    def test_every_choice_is_asked_of_the_tiiny_under_the_towns_name(self):
        town = self.town()
        for _ in range(240):
            town.turn()
        asked = self.fake.asked("/v1/systemone")
        chose = town.record.events(0, 10 ** 9, kinds=["choose"])
        refused = town.record.events(0, 10 ** 9, kinds=["refused"])
        self.assertGreater(len(chose), 20)
        self.assertLessEqual(len(refused), len(chose) // 10)
        self.assertGreaterEqual(len(asked), len(chose))
        self.assertTrue(all(r["body"]["app_id"] == "Tiiny People" and r["auth"] == "Bearer " + KEY and r["body"]["model"] == DECISION for r in asked))
        names = {b["name"] for b in town.state["bots"].values()}
        self.assertTrue(all(str(r["body"]["state"]).split()[0] in names for r in asked))
        self.assertTrue(all(0 < sum(e["odds"]["kind"].values()) <= 1.05 and len(e["odds"]["kind"]) <= 6 for e in chose))   # the likeliest few are kept
        self.assertTrue(any("which" in e["odds"] for e in chose))          # a second question: whom, or which one
        self.assertFalse(self.fake.asked("/v1/chat/completions"))
        self.assertEqual(self.sched.status()["decisions"], len(asked))

    def test_the_past_comes_back_without_asking_again(self):
        town = self.town(seed=9)
        for _ in range(400):
            town.turn()
        rec, live = town.record, engine.digest(town.state)
        self.fake.close()                                                  # from here on nobody can be asked
        self.fake = FakeTiiny()
        self.assertEqual(engine.digest(rec.latest()), live)
        first = rec.first_tick()
        for tick in (first + 60, first + 120, first + 300):
            self.assertEqual(engine.digest(rec.state_at(tick)), rec.check(tick), tick)
        self.assertEqual(engine.digest(rec.state_at(first + 77)), engine.digest(rec.state_at(first + 77)))
        self.assertFalse(self.fake.requests)

    def test_what_the_model_leans_to_is_what_the_bots_do(self):
        self.fake.lean = {"idle": 400}
        town = self.town()
        for _ in range(60):
            town.turn()
        chose = [e["intent"] for e in town.record.events(0, 10 ** 9, kinds=["choose"])]
        self.assertGreater(chose.count("idle"), len(chose) * 0.8, chose)

    def test_a_starving_bot_reads_that_it_is_starving(self):
        town = self.town()
        bid = sorted(town.state["bots"])[0]
        town.state["bots"][bid].update(hunger=93.0, energy=9.0, social=4.0)
        text = minds.situation(town.state, RULES, bid, "cut wood (twice)")
        for words in ("is starving", "hardly stand", "feels lonely", "Lately", "cut wood (twice)", "The camp of 10 has no shelter"):
            self.assertIn(words, text)
        self.assertNotIn("93", text)                                       # words, not numbers: the model weighs them better
        town.state["bots"][bid].update(hunger=10.0, energy=90.0, social=80.0)
        self.assertIn("feels fine", minds.situation(town.state, RULES, bid))

    def test_kinds_count_neighbours_once(self):
        town = self.town()
        bid = sorted(town.state["bots"])[0]
        opts = engine.options(town.state, RULES, bid)
        groups = minds.kinds(opts)
        self.assertGreater(len([o for o in opts if o["id"].startswith("talk:")]), 1)
        self.assertEqual(len([g for g in groups if g == "company"]), 1)
        self.assertTrue(all(o["group"] in minds.GROUP for o in opts))
        self.assertTrue(all(g in minds.WHICH for g, m in groups.items() if len(m) > 1))
        self.assertIn(" or ", minds.kind_text("company", groups["company"]))

    def test_a_careful_bot_takes_the_likeliest(self):
        rng = engine.Rng(5)
        odds = {"a": 0.5, "b": 0.3, "c": 0.17, "d": 0.03}
        careful = [minds.draw(odds, 0.3, rng) for _ in range(400)]
        bold = [minds.draw(odds, 1.1, rng) for _ in range(400)]
        self.assertGreater(careful.count("a"), 300)
        self.assertLess(bold.count("a"), 260)
        self.assertNotIn("d", careful + bold)                              # what the model finds very unlikely isn't done
        self.assertIsNone(minds.draw({}, 1, rng))

    def test_answers_as_a_list_are_read_too(self):
        self.fake.as_list = True
        self.fake.lean = {"idle": 400}
        town = self.town()
        for _ in range(30):
            town.turn()
        chose = [e["intent"] for e in town.record.events(0, 10 ** 9, kinds=["choose"])]
        self.assertGreater(chose.count("idle"), len(chose) * 0.8, chose)

    def test_no_odds_three_times_and_the_bot_idles(self):
        self.fake.no_odds = True
        town = self.town()
        for _ in range(2 * len(town.state["bots"]) * minds.OnTiiny.GIVE_UP):
            try:
                town.turn()
                break
            except tiiny.Unavailable as e:
                self.assertEqual(e.kind, "error")
        chose = town.record.events(0, 10 ** 9, kinds=["choose"])
        self.assertTrue(chose and all(e["intent"] == "idle" for e in chose), chose)

    def test_a_proposal_turned_down_is_part_of_the_past(self):
        town = self.town()
        s = town.state
        a, b = sorted(s["bots"])[:2]
        s["buildings"]["h900"] = {"id": "h900", "kind": "shelter", "pos": list(s["bots"][a]["pos"]), "done": True, "progress": 999.0, "by": a, "since": 0, "name": ""}
        for x, y in ((a, b), (b, a)):
            s["bots"][x].update(home="h900", pos=list(s["bots"][a]["pos"]), pack={"food": 10}, task=None)
            s["bots"][x]["bonds"][y] = {"k": 0.9, "l": 0.9}
        s["bots"][a]["sex"], s["bots"][b]["sex"] = "she", "he"
        town.record._snapshot(s)                                           # the world as the test arranged it
        self.assertIn(f"raise:{b}", [o["id"] for o in engine.options(s, RULES, a)])
        self.fake.lean, self.fake.yes = {"family": 5000, "sleep": 0}, 0.0      # nobody lies down in the free bed meanwhile
        town.turn()
        self.assertIn([a, b], [[e["bot"], e["by"]] for e in town.record.events(0, 10 ** 9, kinds=["declined"])])
        asked = [q["instructions"] for r in self.fake.asked("/v1/systemone") for q in r["body"]["questions"].values() if q["type"] == "noul"]
        names = town.state["bots"][a]["name"], town.state["bots"][b]["name"]
        self.assertIn(f"{names[0]}, who is {engine.knows(s['bots'][b], a)} to {names[1]}, asks {names[1]} to raise a child together now. The town has a bed and food for one more. Does {names[1]} say yes?", asked)
        self.assertEqual(s["bots"][a]["asked"], {b: town.record.first_tick()})
        self.assertNotIn(f"raise:{b}", [o["id"] for o in engine.options(s, RULES, a) if s["bots"][a]["task"] is None])
        for _ in range(5):
            town.turn()
        self.assertEqual(engine.digest(town.record.latest()), engine.digest(s))
        self.fake.yes = 1.0
        for x in (a, b):
            s["bots"][x].update(asked={}, task=None)
        s.pop("child_asked", None)                                         # (and the days between two askings in a town are over)
        town.record._snapshot(s)
        town.turn()
        self.assertEqual({s["bots"][a]["task"]["kind"], s["bots"][b]["task"]["kind"]}, {"raise"})
        for _ in range(RULES["child"]["time"] + 30):
            town.turn()
        self.assertEqual(len(town.record.events(0, 10 ** 9, kinds=["born"])), 1)
        self.assertEqual(engine.digest(town.record.latest()), engine.digest(s))


class ChoiceOfOne(Base):
    """A choice of one is no question: the Tiiny refuses it ("choice needs 2..255 criteria, got 1"), and what it
    would answer is known."""
    def test_it_is_never_sent_and_its_answer_is_known(self):
        one = {"type": "choice", "instructions": "Which?", "criteria": {"stay": "stay here"}}
        self.assertEqual(self.sched.decide("Mira stands by the fire.", {"q": one}), {"q": {"stay": 1.0}})
        self.assertFalse(self.fake.asked("/v1/systemone"))
        self.assertEqual(self.sched.status()["decisions"], 0)              # (nobody was asked: nothing to count)

    def test_what_is_asked_beside_it_still_is(self):
        one = {"type": "choice", "instructions": "Which?", "criteria": {"stay": "stay here"}}
        two = {"type": "choice", "instructions": "Which?", "criteria": {"stay": "stay here", "go": "go home"}}
        got = self.sched.decide("Mira stands by the fire.", {"a": one, "b": two, "c": {"type": "noul", "instructions": "Is she glad?"}})
        self.assertEqual(got["a"], {"stay": 1.0})
        self.assertEqual((sorted(got["b"]), sorted(got["c"])), (["go", "stay"], ["no", "yes"]))
        asked = self.fake.asked("/v1/systemone")
        self.assertEqual([sorted(r["body"]["questions"]) for r in asked], [["b", "c"]])

    def test_the_stand_in_refuses_one_as_the_real_one_does(self):
        one = {"q0": {"type": "choice", "instructions": "Which?", "criteria": {"stay": "stay here"}}}
        e = self.why(lambda: self.dev.decide(DECISION, "Mira stands by the fire.", one))
        self.assertEqual((str(e), e.kind), ("The Tiiny answered 400: questions.q0: choice needs 2..255 criteria, got 1", "error"))


class Sharing(Base):
    def test_a_locked_tiiny_stops_the_world_and_changes_nothing(self):
        town = self.town()
        before = engine.digest(town.state)
        self.fake.locked = True
        e = self.why(town.think)
        self.assertEqual(e.kind, "locked")
        self.assertIn("unlocks it", str(e))
        self.assertEqual(engine.digest(town.state), before)
        self.fake.locked = False
        town.turn()
        self.assertEqual(town.state["tick"], town.record.first_tick() + 1)

    def test_a_tiiny_that_is_off(self):
        town = self.town()
        self.fake.close()
        self.assertEqual(self.why(town.think).kind, "off")
        self.fake = FakeTiiny()
        missing = tiiny.Device(os.path.join(self.dir.name, "nothing-here.json"))
        e = self.why(scheduler.Scheduler(missing).ready)
        self.assertEqual(e.kind, "unset")                                  # no Tiiny chosen yet: said so, with where to do it
        self.assertIn("welcome page", str(e))

    def test_it_steps_aside_while_another_app_works_and_a_while_after(self):
        self.sched.ready()
        self.clock.t += 10
        self.fake.busy = ["Tiiny Control Panel"]
        e = self.why()
        self.assertEqual(e.kind, "busy")
        self.assertIn("Tiiny Control Panel", str(e))
        self.fake.busy = []
        self.clock.t += 5
        self.assertIn("just in use", str(self.why()))
        self.clock.t += scheduler.Scheduler.QUIET
        self.sched.ready()
        self.fake.busy = ["Tiiny People"]                                     # its own work is not somebody else's
        self.clock.t += 10
        self.sched.ready()

    def test_an_unnamed_program_counts_as_someone_else(self):
        self.fake.busy = ["API"]
        self.assertIn("API", str(self.why()))


class Loading(Base):
    running = ()

    def test_it_loads_its_model_when_there_is_room_and_gives_it_back(self):
        self.fake.load_time = 0.3
        e = self.why()
        self.assertEqual(e.kind, "loading")
        self.assertIn("KnowLine-4B-Gen5.5", str(e))
        self.assertEqual(self.why().kind, "loading")
        time.sleep(0.35)
        self.sched.ready()
        self.assertEqual(self.sched.ours, {DECISION})
        self.assertEqual(len(self.fake.asked(f"/api/v1/models/{DECISION}/start")), 1)
        self.assertEqual(self.sched.close(), [DECISION])
        self.assertEqual(self.fake.running, [])

    def test_a_model_that_was_already_there_stays(self):
        self.fake.running = [DECISION]
        self.sched.ready()
        self.assertEqual(self.sched.close(), [])
        self.assertEqual(self.fake.running, [DECISION])
        self.assertFalse(self.stops())

    def test_no_room_means_waiting_never_unloading(self):
        self.fake.running = [BIG]
        e = self.why()
        self.assertEqual(e.kind, "model")
        self.assertIn("No room", str(e))
        self.assertIn("Big-Model", str(e))
        self.assertEqual(self.fake.running, [BIG])
        self.assertFalse([r for r in self.fake.requests if r["method"] == "POST" and "/api/v1/models/" in r["path"]])
        self.fake.running = []
        self.clock.t += 5
        self.assertEqual(self.why().kind, "loading")
        self.sched.ready()

    def test_a_model_taken_away_is_asked_for_again_only_after_a_while(self):
        self.why()
        self.sched.ready()
        self.clock.t += 10
        self.fake.running = []                                             # someone needed the room
        e = self.why()
        self.assertEqual(e.kind, "model")
        self.assertIn("was unloaded", str(e))
        self.clock.t += scheduler.Scheduler.BACK - 10
        self.assertIn("was unloaded", str(self.why()))
        self.assertEqual(len(self.fake.asked(f"/api/v1/models/{DECISION}/start")), 1)
        self.clock.t += 20
        self.assertEqual(self.why().kind, "loading")
        self.sched.ready()
        self.assertEqual(len(self.fake.asked(f"/api/v1/models/{DECISION}/start")), 2)

    def test_a_model_gone_in_the_middle_of_a_turn(self):
        town = self.town()
        self.why(town.think)
        town.turn()
        self.clock.t += 1                                                  # within the time the last look still counts
        self.fake.running = []
        for b in town.state["bots"].values():
            b["task"] = None
        self.assertEqual(self.why(town.think).kind, "model")              # the request itself says: not loaded
        self.assertIn("was unloaded", str(self.why(town.think)))

    def test_letting_go_and_taking_up_again(self):
        self.fake.running = [CHAT]                                         # someone else's model
        self.why()
        self.sched.ready()
        self.assertEqual(self.sched.release(), [DECISION])
        self.assertEqual(self.fake.running, [CHAT])
        self.assertEqual(self.why().kind, "held")
        self.clock.t += 500
        self.assertEqual(self.why().kind, "held")
        self.sched.resume()
        self.assertEqual(self.why().kind, "loading")
        self.sched.ready()
        self.assertEqual(self.stops(), [f"/api/v1/models/{DECISION}/stop"])

    def test_a_named_model_and_one_the_tiiny_does_not_have(self):
        s = scheduler.Scheduler(self.dev, models={"decision": "Nobody/Has-This"}, clock=self.clock)
        e = self.why(s.ready)
        self.assertEqual(e.kind, "model")
        self.assertIn("Nobody/Has-This", str(e))
        self.fake.models = [m for m in self.fake.models if m["type"] != "Text Classification"]
        e = self.why(scheduler.Scheduler(self.dev, clock=self.clock).ready)
        self.assertIn("has no decision model", str(e))


class Living(Base):
    """The world's own thread and the page's two buttons."""

    def start(self):
        town = self.town()
        live = server.Live(town, pace=0.01, sched=self.sched)
        live.RETRY = 0.05
        httpd = server.serve(live, 0)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        th = threading.Thread(target=live.run, daemon=True)
        th.start()

        def stop():
            live.stop()
            th.join(5)
            httpd.shutdown()
            httpd.server_close()
        self.addCleanup(stop)
        return live, port

    def until(self, test, what, seconds=5):
        end = time.time() + seconds
        while time.time() < end:
            if test():
                return
            time.sleep(0.02)
        self.fail(what)

    def call(self, port, path, method="GET", headers=None):
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, data=b"{}" if method == "POST" else None, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read() or b"{}")

    def test_the_world_waits_for_the_tiiny_and_goes_on_by_itself(self):
        self.fake.locked = True
        live, port = self.start()
        self.until(lambda: live.paused, "never paused")
        tick = live.state["tick"]
        time.sleep(0.2)
        self.assertEqual(live.state["tick"], tick)
        world = self.call(port, "/api/world")[1]
        self.assertTrue(world["paused"])
        self.assertEqual((world["why_kind"], world["minds"]), ("locked", "tiiny"))
        self.fake.locked = False
        self.until(lambda: live.state["tick"] > tick + 20 and not live.paused, "never went on")
        self.assertEqual(self.call(port, "/api/world")[1]["tiiny"]["models"], {"decision": DECISION})

    def test_a_model_another_app_is_working_with_is_not_pulled_from_under_it(self):
        # (seen on a real device: the Tiiny's own software ran a job on the chat model a town had loaded, and the town's stop unloaded it)
        from tests.fake_tiiny import CHAT
        self.fake.running = []
        sched = scheduler.Scheduler(self.dev, roles=("decision", "chat"), clock=self.clock)
        for _ in range(8):
            self.clock.t += 5
            try:
                sched.ready()
                break
            except tiiny.Unavailable:
                pass
        self.assertEqual(sorted(sched.ours), sorted([DECISION, CHAT]))
        waited = []
        sched.nap = lambda s: (waited.append(s), setattr(self.clock, "t", self.clock.t + s))
        self.fake.busy = ["TiinyOS"]                               # another app is in the middle of something with the chat model
        self.assertEqual(self.dev.in_use(), {CHAT: ["TiinyOS"]})
        self.assertEqual(sched.release(), [DECISION])             # letting go at once: the other one goes, that one stays
        self.assertEqual((sched.left, sorted(sched.ours), self.fake.running), ({CHAT: ["TiinyOS"]}, [CHAT], [CHAT]))
        self.assertEqual(waited, [])
        self.assertEqual(sched.close(), [])                        # stopping: the town waits a little for the other app
        self.assertEqual((sum(waited), sched.left, self.fake.running), (sched.LEAVE, {CHAT: ["TiinyOS"]}, [CHAT]))       # and if that isn't done by then, the model stays, and the town says so
        del waited[:]
        sched.nap = lambda s: (waited.append(s), setattr(self.clock, "t", self.clock.t + s), setattr(self.fake, "busy", []))
        self.assertEqual(sched.close(), [CHAT])                    # done within the wait: given back as always
        self.assertEqual((waited, sched.left, self.fake.running, sched.ours), ([1.0], {}, [], set()))

    def test_let_go_and_resume_from_the_page_only(self):
        self.fake.running = []
        live, port = self.start()
        self.until(lambda: live.state["tick"] > live.record.first_tick() + 10, "never ran")
        json_head = {"Content-Type": "application/json"}
        self.assertEqual(self.call(port, "/api/release", "POST", dict(json_head, Origin="http://evil.example"))[0], 403)
        self.assertEqual(self.call(port, "/api/release", "POST", {"Content-Type": "text/plain"})[0], 403)
        self.assertEqual(self.call(port, "/api/world", headers={"Host": "evil.example"})[0], 403)
        self.assertFalse(live.paused)
        status, got = self.call(port, "/api/release", "POST", dict(json_head, Origin=f"http://127.0.0.1:{port}"))
        self.assertEqual((status, got["unloaded"]), (200, [DECISION]))
        self.until(lambda: live.paused and live.kind == "held", "not held")
        self.assertEqual(self.fake.running, [])
        time.sleep(0.1)
        tick = live.state["tick"]
        time.sleep(0.2)
        self.assertEqual(live.state["tick"], tick)                         # it stands still at once, not at the next choice
        self.assertEqual(self.call(port, "/api/resume", "POST", json_head)[0], 200)
        self.until(lambda: live.state["tick"] > tick + 10 and not live.paused, "never resumed")
        self.assertEqual(self.fake.running, [DECISION])


if __name__ == "__main__":
    unittest.main()


class Beside(Base):
    """Choices made beside the world: a minute does not wait for a choice longer than it lasts. (Only when whoever
    turns the world says until when it may wait; a town run without its page waits for every choice, as ever.)"""

    def resting(self, s, but=()):
        for bid, b in s["bots"].items():
            if bid not in but:
                b["task"] = {"kind": "rest", "arg": "", "path": [], "left": 500, "wait": 0}
        return s

    def chosen(self, cmds):
        return [c["bot"] for c in cmds if "intent" in c]

    def test_a_minute_does_not_wait_for_a_choice_longer_than_it_lasts(self):
        self.fake.delay = {"/v1/systemone": 0.12}
        town = self.town()
        s, n = town.state, len(town.state["bots"])                  # everyone is free at the start: a choice is due for each of them at once
        t0 = time.monotonic()
        cmds = town.think(until=time.monotonic() + 0.05)
        self.assertLess(time.monotonic() - t0, 1.0)                 # (waited for, they would take n times 0.12 s and more; a slow computer adds its own time)
        first = self.chosen(cmds)
        self.assertLess(len(first), n)
        got, turns = list(first), 0
        town.apply(cmds)
        while len(set(got)) < n and turns < 400:
            cmds = town.think(until=time.monotonic() + 0.05)
            got += self.chosen(cmds)
            town.apply(cmds)
            turns += 1
        self.assertEqual(len(set(got)), n)                          # each of them got its choice, in the minute its answer came
        self.assertGreater(turns, 3)                                # and the world went on meanwhile
        chose = town.record.events(0, 10 ** 9, kinds=["choose"])
        self.assertGreaterEqual(len({e["bot"] for e in chose}), n - 1)
        self.assertEqual(engine.digest(town.record.latest()), engine.digest(s))       # kept as it happened: the past plays the same

    def test_without_a_limit_every_choice_is_waited_for(self):
        self.fake.delay = {"/v1/systemone": 0.02}
        town = self.town()
        cmds = town.think()
        self.assertEqual(sorted(self.chosen(cmds)), sorted(town.state["bots"]))
        self.assertEqual(town.minds._workers, [])                    # nobody was asked beside the world

    def test_an_answer_for_someone_who_is_busy_by_now_is_dropped(self):
        self.fake.delay = {"/v1/systemone": 0.2}
        town = self.town()
        s = town.state
        a = sorted(s["bots"])[0]
        self.resting(s, but=(a,))
        self.assertEqual(self.chosen(town.think(until=time.monotonic() + 0.01)), [])        # asked; the answer is on its way
        self.assertIn(a, town.minds._asked)
        s["bots"][a]["task"] = {"kind": "idle", "arg": "", "path": [], "left": 50, "wait": 0}      # something else has come up for it meanwhile
        time.sleep(0.8)
        self.assertEqual(self.chosen(town.think(until=time.monotonic() + 0.01)), [])
        self.assertEqual(town.minds._asked, {})                     # (and the answer is not kept for later: free again, it is asked anew)
        s["bots"][a]["task"] = None
        asked = len(self.fake.asked("/v1/systemone"))
        town.think(until=time.monotonic() + 0.01)
        time.sleep(0.8)
        self.assertEqual(self.chosen(town.think(until=time.monotonic() + 0.01)), [a])
        self.assertGreater(len(self.fake.asked("/v1/systemone")), asked)

    def test_whoever_has_waited_too_long_is_waited_for(self):
        self.fake.delay = {"/v1/systemone": 0.5}
        town = self.town()
        s = town.state
        a = sorted(s["bots"])[0]
        self.resting(s, but=(a,))
        town.minds.PATIENCE = 0.25
        t0 = time.monotonic()
        self.assertEqual(self.chosen(town.think(until=time.monotonic() + 0.01)), [])
        self.assertLess(time.monotonic() - t0, 0.45)                # (it did not wait for the answer, which takes 0.5 s)
        time.sleep(0.3)                                             # its patience is over: the world waits with it now, as it always did
        t1 = time.monotonic()
        got = self.chosen(town.think(until=time.monotonic() + 0.01))
        self.assertTrue(got == [a] or time.monotonic() - t1 > 0.1, (got, time.monotonic() - t1))
        while not got:
            got = self.chosen(town.think(until=time.monotonic() + 0.01))
        self.assertEqual(got, [a])

    def test_a_tiiny_that_cannot_be_asked_stops_the_world_as_before(self):
        town = self.town()
        s = town.state
        a = sorted(s["bots"])[0]
        self.resting(s, but=(a,))
        self.fake.no_odds = True                                    # it answers, but with nothing to choose by
        seen = 0
        for _ in range(60):
            try:
                cmds = town.think(until=time.monotonic() + 0.3)
            except tiiny.Unavailable as e:
                seen += 1
                self.assertEqual(e.kind, "error")
                continue
            if self.chosen(cmds):
                break
        self.assertEqual(seen, minds.OnTiiny.GIVE_UP - 1)           # said to the world twice (it stands still and asks again), then that one does nothing for a while
        self.assertEqual([(c["bot"], c["intent"], c["why"]) for c in cmds if "intent" in c], [(a, "idle", "no answer from the decision model")])

    def test_closing_ends_the_workers(self):
        self.fake.delay = {"/v1/systemone": 0.05}
        town = self.town()
        town.think(until=time.monotonic() + 0.01)
        workers = list(town.minds._workers)
        self.assertEqual((len(workers), all(w.is_alive() for w in workers)), (minds.OnTiiny.AT_ONCE, True))
        town.minds.close()
        for w in workers:
            w.join(3)
        self.assertFalse(any(w.is_alive() for w in workers))
        self.assertEqual((len(town.minds._queue), town.minds._asked), (0, {}))

    def test_two_choices_are_on_their_way_at_once_and_no_more(self):
        """The Tiiny answers one decision at a time, but a second one that is already there is answered the sooner
        (measured: twelve choices in 9.7 s two at a time, 11.3 s one after the other; three at a time are no quicker)."""
        self.fake.delay = {"/v1/systemone": 0.15}
        town = self.town()
        most, now, lock = [0], [0], threading.Lock()
        real = town.minds.sched.device.decide
        def counted(*a, **k):
            with lock:
                now[0] += 1; most[0] = max(most[0], now[0])
            try:
                return real(*a, **k)
            finally:
                with lock: now[0] -= 1
        town.minds.sched.device.decide = counted
        got, turns, n = [], 0, len(town.state["bots"])
        while len(set(got)) < n and turns < 400:
            cmds = town.think(until=time.monotonic() + 0.05)
            got += self.chosen(cmds)
            town.apply(cmds)
            turns += 1
        self.assertEqual(len(set(got)), n)                                                 # everyone got its choice
        self.assertEqual(most[0], minds.OnTiiny.AT_ONCE)                                   # two at a time: as many as it answers the sooner for
        self.assertEqual(scheduler.AT_ONCE, minds.OnTiiny.AT_ONCE)
        # and the town knows how long they stood waiting: for the page ("How it runs")
        town.minds.close()                                                                 # (whoever has finished something short meanwhile is asked no more)
        for worker in town.minds._workers:
            worker.join(3)
        w = town.minds.waits()
        self.assertGreaterEqual(w["n"], n)
        self.assertTrue(0.1 <= w["median"] <= w["slow"] <= 6.0 and w["a_minute"] > 0 and w["waiting"] == 0, w)
        self.assertEqual(minds.OnTiiny(self.sched, seed=1).waits(), {"n": 0, "median": 0.0, "slow": 0.0, "waiting": 0, "a_minute": 0.0})


class OneByOne(Base):
    def test_the_stand_in_can_answer_one_request_after_the_other_like_the_real_one(self):
        self.fake.delay, self.fake.one_by_one = {"/v1/systemone": 0.2}, 0.05
        ask = lambda: self.dev.decide(DECISION, "A small test.", {"q": {"type": "noul", "instructions": "Yes?"}})
        ask()
        t0 = time.monotonic(); ask(); ask(); one = time.monotonic() - t0
        ts = [threading.Thread(target=ask) for _ in range(4)]
        t0 = time.monotonic()
        for t in ts: t.start()
        for t in ts: t.join()
        four = time.monotonic() - t0
        self.assertGreater(one, 0.38)                               # two, one after the other: twice the whole time
        self.assertTrue(0.55 < four < 2.5, four)                    # four at once: the part before its turn overlaps, the rest does not (4 x 0.15 + 0.05).
                                                                    # What counts is the lower bound: they are not answered all at once (0.2 s). A slow computer adds its own time on top.


class LargerChatModels(unittest.TestCase):
    """The Tiiny lists most of its larger chat models as "Image-Text-to-Text": a town can use them for talk."""

    def test_a_model_that_also_sees_can_be_the_towns_chat_model(self):
        from tests.fake_tiiny import EMBED
        seeing = {"id": "Other/Sees-And-Talks-35B", "type": "Image-Text-to-Text", "npu_usage": 47}
        models = [{"id": DECISION, "type": "Text Classification", "npu_usage": 17}, {"id": EMBED, "type": "Text Embedding", "npu_usage": 1}, seeing,
                  {"id": "Other/Picture-2.1-PE-I2I", "type": "Image-Text-to-Text", "npu_usage": 19},        # (only rewrites what a picture is asked for with)
                  {"id": "Other/Draws", "type": "Text-to-Image", "npu_usage": 23}]
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        fake = FakeTiiny(running=(DECISION,), models=models)
        self.addCleanup(fake.close)
        sched = scheduler.Scheduler(tiiny.Device(fake.config(d.name)), roles=("decision", "chat", "embedding"), clock=Clock())
        self.assertEqual(sched.model("chat"), seeing["id"])
        self.assertEqual([m["id"] for m in sched.overview()["fits"]["chat"]], [seeing["id"]])
        self.assertTrue(scheduler.chats(seeing))
        self.assertFalse(scheduler.chats({"id": "Some/Words", "type": "Text Generation", "supported": ["Prompt Enhance"]}))
        # with a "Text Generation" model beside it, the usual one is still the usual choice: the larger one is there to be chosen
        fake2 = FakeTiiny(running=(DECISION,), models=models + [{"id": CHAT, "type": "Text Generation", "npu_usage": 28}])
        self.addCleanup(fake2.close)
        sched2 = scheduler.Scheduler(tiiny.Device(fake2.config(d.name)), roles=("decision", "chat", "embedding"), clock=Clock())
        self.assertEqual(sched2.model("chat"), CHAT)
        self.assertEqual(sorted(m["id"] for m in sched2.overview()["fits"]["chat"]), sorted([seeing["id"], CHAT]))
        named = scheduler.Scheduler(tiiny.Device(fake2.config(d.name)), roles=("decision", "chat", "embedding"), models={"chat": seeing["id"]}, clock=Clock())
        self.assertEqual(named.model("chat"), seeing["id"])


class TheUsualChatModel(unittest.TestCase):
    """Of the chat models that were measured, a town takes by itself the best that is on the Tiiny and fits."""

    def sched(self, models, running=(DECISION,)):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        fake = FakeTiiny(running=running, models=models)
        self.addCleanup(fake.close)
        return scheduler.Scheduler(tiiny.Device(fake.config(d.name)), roles=("decision", "chat", "embedding"), clock=Clock()), fake

    def test_the_best_that_is_there_and_fits(self):
        from tests.fake_tiiny import EMBED
        base = [{"id": DECISION, "type": "Text Classification", "npu_usage": 17}, {"id": EMBED, "type": "Text Embedding", "npu_usage": 1}, {"id": CHAT, "type": "Text Generation", "npu_usage": 28}]
        large = {"id": "Qwen/Qwen3.6-35B-A3B", "type": "Image-Text-to-Text", "npu_usage": 47}
        plain = {"id": "google/gemma-4-26B-A4B-it", "type": "Image-Text-to-Text", "npu_usage": 37}
        other = {"id": "Other/Draws", "type": "Text-to-Image", "npu_usage": 30}
        pick = lambda models, running=(DECISION,): (lambda s: (s.model("decision", running), s.model("chat", running))[1])(self.sched(models, running)[0])
        self.assertEqual(scheduler.PREFER["chat"][-1], CHAT)                       # the smallest stays the last resort
        self.assertEqual(pick(base), CHAT)                                           # only the small one is on the Tiiny: that one, as ever
        self.assertEqual(pick(base + [plain]), plain["id"])                          # a better one is there and fits: 17 + 37 and room to spare
        self.assertEqual(pick(base + [plain, large]), large["id"])                   # the best of those measured
        # something of someone else's is loaded: the large one would not fit beside it (17 + 30 + 47 + 10 spare), the next one does
        self.assertEqual(pick(base + [plain, large, other], (DECISION, other["id"])), plain["id"])
        big = dict(other, npu_usage=52)
        self.assertEqual(pick(base + [plain, large, big], (DECISION, big["id"])), CHAT)      # and beside something larger still, the small one
        # a chat model that is loaded already is taken before any other, whichever it is
        self.assertEqual(pick(base + [plain, large], (DECISION, CHAT)), CHAT)
        # what was measured of them is told where one is chosen
        s, _ = self.sched(base + [plain, large])
        s.model("decision", (DECISION,)); s.model("chat", (DECISION,))
        fits = {m["id"]: m.get("about", "") for m in s.overview()["fits"]["chat"]}
        self.assertIn("more naturally", fits[large["id"]])
        self.assertIn("1.2 s a line", fits[CHAT])
