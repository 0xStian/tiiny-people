"""The town as a show: a sleep that lasts the night, nights that pass quickly while the whole town sleeps, a speed the
town chooses for itself, and the film of its past."""
import json, os, tempfile, time, unittest
from town import bots as botlib
from town import engine, host, minds, record, runner, server, story
from tests.test_growth import still, world, stands, flat, village, do, kinds, ids
from tests.test_life import to
from tests.test_wild import home, steps, winter, wolf, sheep


def abed(s, rules, bid="b1", energy=99.0, hunger=5.0, hid="h70"):
    """One of them lies asleep in the shelter, as good as rested; the sleep has ten minutes left as it was chosen."""
    b = s["bots"][bid]
    b.update(pos=list(s["buildings"][hid]["pos"]), home=hid, energy=energy, hunger=hunger, task={"kind": "rest", "arg": "", "path": [], "left": 10, "wait": 0})
    return b


class Sleep(unittest.TestCase):
    def test_a_sleep_at_night_lasts_until_morning(self):
        s, rules = village(7)
        dusk, dawn = rules["night"]
        self.assertEqual(rules["sleep"], {"through": True, "late": 40})
        to(s, rules, dusk + 30)
        A = abed(s, rules)
        A["traits"]["hardworking"] = 1.0                                                        # an early riser: up at dawn
        for _ in range(dawn + rules["day"] - dusk - 30 - 2):
            engine.step(s, rules)
            self.assertEqual((A["task"] or {}).get("kind"), "rest", engine.clock(s, rules))          # rested long ago, and asleep all the same
        self.assertEqual(engine.clock(s, rules)["minute"], dawn - 3)
        woke = None
        for _ in range(30):
            engine.step(s, rules)
            if A["task"] is None:
                woke = engine.clock(s, rules)["minute"]
                break
        self.assertTrue(woke is not None and dawn <= woke <= dawn + 12, woke)                    # morning: up, and what now is its choice again
        # whoever is no early riser sleeps a little longer
        to(s, rules, dawn - 5)
        B = abed(s, rules, "b2")
        B["traits"]["hardworking"] = 0.0
        woke = None
        for _ in range(80):
            engine.step(s, rules)
            if B["task"] is None:
                woke = engine.clock(s, rules)["minute"]
                break
        self.assertTrue(woke is not None and dawn + 40 <= woke <= dawn + 52, woke)
        # by day a rest is a rest: until rested
        to(s, rules, 13 * 60)
        C = abed(s, rules, "b3", energy=95.0)
        steps(s, rules, 12)
        self.assertIsNone(C["task"])

    def test_hunger_wakes_and_so_do_wolves(self):
        s, rules = village(7)
        s["beasts"] = {}
        to(s, rules, rules["night"][0] + 60)
        A = abed(s, rules, hunger=89.5)
        A["pack"] = {}
        steps(s, rules, 30)
        self.assertNotEqual((A["task"] or {}).get("kind"), "rest")                               # hungry: up, and after food
        home(s)
        winter(s, rules)
        B = abed(s, rules, "b2")
        self.assertTrue(kinds(steps(s, rules, 2), "wolves"))
        self.assertIsNone(B["task"])                                                             # the howling: everyone chooses anew

    def test_under_an_open_sky_in_the_rain_nobody_sleeps_on(self):
        s, rules = village(7)
        cx, cy = s["center"]
        to(s, rules, rules["night"][0] + 60)
        A = s["bots"]["b1"]
        A.update(pos=[cx + 9, cy + 9], home="", energy=99.0, hunger=5.0, task={"kind": "rest", "arg": "", "path": [], "left": 10, "wait": 0})
        self.assertTrue(engine.sleeps_on(s, rules, A))                                           # a fair night under the stars: asleep till morning
        real = engine.weather
        try:
            engine.weather = lambda state, rules, t=None: dict(real(state, rules, t), sky="rain")
            self.assertFalse(engine.sleeps_on(s, rules, A))                                      # rain: it wakes as its strength allows
            B = abed(s, rules, "b2")
            self.assertTrue(engine.sleeps_on(s, rules, B))                                       # under a roof it sleeps on
        finally:
            engine.weather = real

    def test_a_world_from_before_sleeps_on_from_the_moment_it_is_opened(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = still()
            del rules["sleep"]
            engine._memo.clear()
            rec, s = record.Record.create(os.path.join(tmp, "old.db"), 7, rules, "Old")
            self.addCleanup(rec.close)
            self.assertFalse(engine.sleeps_on(s, rules, s["bots"]["b1"]))                        # as it was: nobody sleeps on
            town = runner.Town(rec, s, minds.Scripted(2))
            for _ in range(200):
                town.turn()
            with rec.lock:
                rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', '16')")
            rec._snapshot(s)
            t0 = rec.last_tick()
            past = engine.digest(rec.state_at(t0 - 100))
            self.assertTrue(rec.engine_changed(host.RULES))
            now = rec.rules()
            self.assertEqual((now["sleep"], now["since"]["sleep"]), (host.RULES["sleep"], t0))
            self.assertEqual(engine.digest(rec.state_at(t0 - 100)), past)                        # its past plays as it was


class Quiet(unittest.TestCase):
    def test_the_whole_town_asleep(self):
        s, rules = village(7)
        s["beasts"] = {}
        home(s)
        to(s, rules, rules["night"][0] + 30)
        engine.step(s, rules)
        self.assertTrue(engine.all_asleep(s, rules))
        s["bots"]["b3"]["task"] = None                                                           # one of them is up
        self.assertFalse(engine.all_asleep(s, rules))
        home(s)
        s["bots"]["b3"]["task"]["path"] = [[1, 1]]                                               # or still on the way to bed
        self.assertFalse(engine.all_asleep(s, rules))
        home(s)
        wolf(s, (-30, 0))                                                                        # or a pack is about
        self.assertFalse(engine.all_asleep(s, rules))
        s["beasts"] = {}
        s["assembly"] = {"t": s["tick"], "open": False, "pos": list(s["center"])}                # or the town has been called together
        self.assertFalse(engine.all_asleep(s, rules))
        del s["assembly"]
        s["guests"] = {"b90": {"id": "b90", "guest": "stranger", "here": True, "task": {"kind": "visit", "path": [[2, 2]]}}}       # or someone is on the road
        self.assertFalse(engine.all_asleep(s, rules))
        s["guests"]["b90"]["task"]["path"] = []                                                  # (a stranger who waits by the fire keeps nobody up)
        self.assertTrue(engine.all_asleep(s, rules))
        to(s, rules, 12 * 60)
        engine._memo.clear()
        self.assertFalse(engine.all_asleep(s, rules))                                            # and by day never

    def test_something_to_hear_or_to_fear(self):
        s, rules = village(7)
        s["beasts"] = {}
        home(s)
        self.assertFalse(engine.scene(s, rules))
        s["assembly"] = {"t": s["tick"], "open": False, "pos": list(s["center"])}
        self.assertFalse(engine.scene(s, rules))                                                 # the bell has rung: they are on the way
        s["assembly"]["open"] = True
        self.assertTrue(engine.scene(s, rules))                                                  # it has opened
        del s["assembly"]
        w = wolf(s, (-30, 0))
        self.assertFalse(engine.scene(s, rules))                                                 # a pack far out, and the town asleep
        cx, cy = s["center"]
        store = s["buildings"]["h71"]
        w["pos"] = [store["pos"][0] - 5, store["pos"][1]]
        self.assertTrue(engine.scene(s, rules))                                                  # at the store
        w["full"] = True
        self.assertFalse(engine.scene(s, rules))                                                 # on its way home it frightens nobody


class _Idle:
    """A thought layer that says whether it has anything left to write."""
    def __init__(self):
        self.left = False
        self.hear = self.pace = self.watched = None

    def idle(self):
        return not self.left

    def status(self):
        return {}


class Pace(unittest.TestCase):
    def live(self, thoughts=None, **settings):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine._memo.clear()
        rec, s = record.Record.create(os.path.join(tmp.name, "w.db"), 7, still(), "Pace")
        self.addCleanup(rec.close)
        for key, value in settings.items():
            rec.set_setting(key, value)
        town = runner.Town(rec, s, minds.Scripted(2))
        return server.Live(town, pace=1.0, thoughts=thoughts), s, town.rules

    def asleep(self, s, rules):
        to(s, rules, rules["night"][0] + 30)
        for b in s["bots"].values():
            b.update(hunger=0.0, energy=50.0, task={"kind": "rest", "arg": "", "path": [], "left": 10 ** 7, "wait": 0})
        s["beasts"] = {}
        engine.step(s, rules)

    def test_a_quiet_night_passes_quickly(self):
        live, s, rules = self.live()
        self.assertEqual((live.quick, live.auto, live.speed(), live.passing), (True, False, 1.0, False))        # by day: the pace that was set
        self.asleep(s, rules)
        self.assertEqual((live.speed(), live.passing, live.tempo), (server.QUICK, True, server.QUICK))
        self.assertLess(server.QUICK * (rules["day"] - rules["night"][0] + rules["night"][1]), 25)                # a whole night in under half a minute
        status = live.status()
        self.assertEqual((status["seconds_per_tick"], status["pace"], status["passing"], status["quick"], status["auto"]), (server.QUICK, 1.0, True, True, False))
        s["bots"]["b2"]["task"] = None                                                                           # someone wakes
        self.assertEqual((live.speed(), live.passing), (1.0, False))
        self.asleep(s, rules)
        live.quick = False                                                                                       # switched off: a night like any hour
        self.assertEqual((live.speed(), live.passing), (1.0, False))

    def test_not_while_something_is_still_being_written(self):
        mind = _Idle()
        live, s, rules = self.live(thoughts=mind)
        self.assertEqual(mind.pace(), 1.0)                                                                        # the thought layer is told what a tick takes just now
        self.asleep(s, rules)
        mind.left = True                                                                                          # an evening thought, or the day's chronicle
        self.assertEqual((live.speed(), live.passing), (1.0, False))
        mind.left = False
        self.assertEqual((live.speed(), live.passing, mind.pace()), (server.QUICK, True, server.QUICK))

    def test_a_town_that_chooses_its_own_speed(self):
        live, s, rules = self.live(auto=True)
        self.assertEqual((live.auto, live.speed()), (True, server.BRISK))                                         # nothing to hear: brisk
        s["assembly"] = {"t": s["tick"], "open": True, "pos": list(s["center"]), "kind": ""}
        self.assertEqual(live.speed(), server.UNHURRIED)                                                          # the assembly has opened: unhurried
        del s["assembly"]
        self.asleep(s, rules)
        self.assertEqual(live.speed(), server.QUICK)                                                              # and the night passes
        live.quick = False
        self.assertEqual(live.speed(), server.BRISK)

    def test_a_town_that_chooses_its_own_speed_eases_off_while_its_minds_cannot_keep_up(self):
        """A town of twenty at four times the usual speed asks as much of the decision model as a Tiiny answers:
        each stood ten of its own minutes between two tasks. With Auto the town runs as fast as they can be chosen for."""
        live, s, rules = self.live(auto=True)
        waited = {"n": 20, "median": 6.0, "slow": 15.0, "waiting": 3, "a_minute": 30.0}
        live.town.minds.waits = lambda span=300.0: dict(waited)
        look = lambda: (setattr(live, "weighed", 0.0), live.speed())[1]                 # (as if the seconds between two looks had passed)
        self.assertEqual((live.speed(), live.status()["brisk"]), (server.BRISK, server.BRISK))    # (looked at only every few seconds)
        want = 6.0 / server.WAIT                                                        # six seconds are WAIT world minutes at this pace
        self.assertAlmostEqual(look(), server.BRISK + (want - server.BRISK) / 3, places=3)        # a third of the way there
        for _ in range(30):
            look()
        self.assertAlmostEqual(live.speed(), want, places=2)                            # and there it stays
        self.assertAlmostEqual(live.status()["brisk"], want, places=2)                  # (the page says how fast that is)
        waited["median"] = 30.0                                                         # however long they wait: never slower than the usual speed
        for _ in range(30):
            look()
        self.assertAlmostEqual(live.speed(), server.UNHURRIED, places=2)
        waited["median"] = 1.0                                                          # the Tiiny keeps up again: back to four times as fast
        for _ in range(30):
            look()
        self.assertEqual(live.speed(), server.BRISK)
        live.brisk = 1.0
        waited.update(n=3)                                                              # too few choices to tell by: as it is
        self.assertEqual(look(), 1.0)
        waited.update(n=0, median=0.0, waiting=2)                                       # nothing answered and two waiting: as it is
        self.assertEqual(look(), 1.0)
        waited.update(waiting=0)                                                        # nobody chose anything lately: brisk again
        for _ in range(30):
            look()
        self.assertEqual(live.speed(), server.BRISK)
        live.brisk = 1.0
        s["assembly"] = {"t": s["tick"], "open": True, "pos": list(s["center"]), "kind": ""}
        self.assertEqual(live.speed(), server.UNHURRIED)                                # a scene is unhurried whatever the minds do
        del s["assembly"]
        self.assertEqual(live.speed(), 1.0)
        live.auto = False
        self.assertEqual(live.speed(), 1.0)                                             # (the viewer's own speed, 1.0 in this test, is the viewer's own)
        live.pace = 0.5
        self.assertEqual((live.speed(), live.status()["seconds_per_tick"]), (0.5, 0.5))

    def test_what_the_viewer_sets_is_kept_with_the_world(self):
        live, s, rules = self.live()
        httpd = server.serve(live, 0)
        import threading, urllib.request
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        def post(body):
            req = urllib.request.Request(f"http://127.0.0.1:{httpd.server_address[1]}/api/pace", method="POST", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as r:
                return json.loads(r.read())
        self.assertEqual(post({"auto": True}), {"ok": True, "pace": 1.0, "auto": True, "quick": True, "hold": False})
        self.assertEqual((live.record.setting("auto"), live.speed()), (True, server.BRISK))
        got = post({"pace": 0.5})                                                                                 # a speed of one's own ends it
        self.assertEqual((got["auto"], got["pace"], live.record.setting("auto"), live.speed()), (False, 0.5, False, 0.5))
        self.assertEqual((post({"quick": False})["quick"], live.record.setting("quick")), (False, False))
        self.assertEqual(post({"auto": "yes", "quick": 1})["auto"], False)                                        # (only yes or no is taken)
        again = server.Live(live.town, pace=live.record.setting("pace", 2.0))
        self.assertEqual((again.auto, again.quick, again.pace), (False, False, 0.5))

    def test_no_listener_misses_what_happened_between_two_pictures(self):
        live, s, rules = self.live()
        self.assertEqual((len(live.news), live.newsn), (0, 0))
        live.town.last_events = [{"t": 5, "k": "day", "day": 1}, {"t": 5, "k": "done", "bot": "b1"}, {"t": 5, "k": "chronicle", "day": 0, "text": "…"}]
        with live.lock:
            for e in live.town.last_events:
                if e["k"] in server.NEWS:
                    live.newsn += 1
                    live.news.append((live.newsn, e))
        self.assertEqual([(n, e["k"]) for n, e in live.news], [(1, "day"), (2, "chronicle")])                    # numbered as they come; only what the page hears of


class Keepsakes(unittest.TestCase):
    """The film of the town so far, and its chronicle as a book."""
    def town(self, hours=5):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine._memo.clear()
        rec, s = record.Record.create(os.path.join(tmp.name, "w.db"), 7, still(), "Keeps")
        self.addCleanup(rec.close)
        town = runner.Town(rec, s, minds.Scripted(2))
        for _ in range(60 * hours):
            town.turn()
        return town, rec, s

    def test_the_film_is_made_of_the_copies_the_world_keeps(self):
        town, rec, s = self.town()
        first = rec.first_tick()
        kept = rec.copies(first, 100)
        self.assertEqual([c["tick"] for c in kept], [first] + [first + 60 * h for h in range(1, 6)])       # the first moment, and one a world hour
        self.assertEqual(engine.digest(kept[2]), engine.digest(rec.state_at(first + 120)))                 # each is the world as it stood then
        self.assertEqual([c["tick"] for c in rec.copies(first + 61, 2)], [first + 120, first + 180])       # from a moment on, so many
        self.assertEqual([c["tick"] for c in rec.copies(first, 10, every=2)], [first, first + 120, first + 240])
        live = server.Live(town, pace=1.0)
        httpd = server.serve(live, 0)
        import threading, urllib.request
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        get = lambda path: json.loads(urllib.request.urlopen(f"http://127.0.0.1:{httpd.server_address[1]}{path}", timeout=5).read())
        got = get(f"/api/film?from={first}&n=4")
        self.assertEqual(([f["t"] for f in got["frames"]], got["last"]), ([first, first + 60, first + 120, first + 180], s["tick"]))
        one = got["frames"][1]
        self.assertTrue(one["nodes"] and "ways" in one and len(one["bots"]) == 10 and one["clock"]["hour"] == (first + 60) // 60 % 24, sorted(one))       # everything a picture needs: the land as it was, too
        self.assertEqual([f["t"] for f in get(f"/api/film?from={first + 200}&n=48")["frames"]], [first + 240, first + 300])
        self.assertEqual(len(get("/api/film?n=999&every=999")["frames"]), 1)                              # (what is asked for is kept within bounds)

    def test_the_chronicle_as_a_book(self):
        town, rec, s = self.town(hours=2)
        rules = town.rules
        day = rules["day"]
        s["tick"] = day + 5                                                                               # just after the first midnight
        town.apply([{"chronicle": "They cut wood all day, and Pim marked out the store.", "day": 0}])
        b = stands(s, "store", (0, -3), "h71")
        rec.save_tick(s["tick"], [], [{"t": day + 40, "k": "built", "bot": "b1", "building": "h71", "kind": "store", "pos": b["pos"]},
                                      {"t": day + 50, "k": "custom", "bot": "b2", "text": "We share our fish.", "kept": True, "yes": 5, "no": 1},
                                      {"t": day + 55, "k": "custom", "bot": "b3", "text": "We rise late.", "kept": False, "yes": 1, "no": 5},
                                      {"t": day + 60, "k": "born", "bot": "b20", "name": "Pip", "parents": ["b1", "b2"], "sex": "she"}], s)
        s["tick"] = 2 * day + 3
        town.apply([{"chronicle": "The store was finished, and the town took up its first custom.", "day": 1}])
        got = story.book(rec, rules, engine.names(s), s["tick"])
        self.assertEqual([(d["day"], d["season"], d["year"], d["text"]) for d in got["days"]],
                         [(0, "spring", 0, "They cut wood all day, and Pim marked out the store."), (1, "spring", 0, "The store was finished, and the town took up its first custom.")])
        self.assertEqual(got["days"][1]["marks"], ["The store was finished.", "A custom was taken up: “We share our fish.”", "Pip was born."])        # what the day is remembered by
        self.assertEqual(story.book(rec, rules, {}, day + 100)["days"][-1]["day"], 0)                     # (up to a moment: no further)
        self.assertTrue((server.STATIC / "book.html").is_file() and (server.STATIC / "js" / "book.js").is_file())


if __name__ == "__main__":
    unittest.main()
