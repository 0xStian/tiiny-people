"""Worlds: making one with choices, looking at it before it is made, switching, the trash, and a world's file leaving
this computer and coming back. Stand-in minds, and the stand-in Tiiny where a world thinks."""
import json, os, sqlite3, tempfile, threading, time, unittest, urllib.error, urllib.request, zlib
from pathlib import Path
from town import engine, host, record, server
from tests.fake_tiiny import CHAT, DECISION, EMBED, FakeTiiny

RULES = json.loads((Path(__file__).resolve().parent.parent / "town" / "rules.json").read_text())


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.fake = FakeTiiny(running=())
        self.addCleanup(self.fake.close)
        self.host = host.Host(os.path.join(self.dir.name, "worlds"), self.fake.config(self.dir.name), pace=0.01)       # worlds in a hurry, whatever they were made with
        self.addCleanup(self.host.close)

    def until(self, test, what, seconds=30):
        # (it returns as soon as `test` holds: the limit only matters when something is wrong. A new world of 8.0 runs
        # its first minutes at about fifty a second here, and GitHub's macOS machines took more than eight seconds
        # for two hundred of them)
        end = time.time() + seconds
        while time.time() < end:
            if test():
                return
            time.sleep(0.02)
        self.fail(what)

    def copy_of(self, wid):
        path, name = self.host.export(wid)
        self.addCleanup(lambda: os.path.exists(path) and os.remove(path))
        return path, name

    def write(self, name, data):
        path = os.path.join(self.dir.name, name)
        with open(path, "wb") as f:
            f.write(data)
        return path


class Worlds(Base):
    def test_what_a_maker_chooses_becomes_the_worlds_rules(self):
        r = host.rules_for({"map": {"size": 48, "water": 0.9, "forest": 2, "rock": "x", "shape": "island"}, "bots": 6, "season": "autumn", "season_days": 4,
                            "life": "short", "land": "plenty", "custom": "  We greet\nthe sun.  ", "founders": [{"name": "Olanu!"}, {"roll": 3}, "junk", {"traits": {"curious": 7, "nope": 1}}]})
        self.assertEqual(r["map"], {"size": 48, "water": 0.9, "forest": 1.0, "rock": 0.5, "shape": "island"})
        self.assertEqual((r["start"]["bots"], r["first_season"], r["season_days"], r["start"]["custom"]), (6, 2, 4, "We greet the sun."))
        self.assertEqual(r["start"]["founders"], [{"name": "Olanu"}, {"roll": 3}, {}, {"traits": {"curious": 1.0}}])
        self.assertEqual((r["life"]["adult_days"], r["child"]["cooldown_days"]), (8, 4))
        self.assertGreater(r["nodes"]["tree"]["density"], RULES["nodes"]["tree"]["density"])
        self.assertEqual(r["start"]["food_each"], 6)
        usual = host.rules_for({})
        self.assertEqual((usual["map"], usual["start"]["bots"], usual["life"], usual["nodes"]), ({"size": 64, "water": 0.5, "forest": 0.5, "rock": 0.5, "shape": "valley"}, 10, RULES["life"], RULES["nodes"]))
        self.assertEqual(host.rules_for("nonsense")["start"]["bots"], 10)
        self.assertEqual(host.rules_for({"bots": 500, "map": {"size": 4}})["start"]["bots"], 16)
        # the usual choices give a land of its own (8.0); without it, the land a world has always had
        self.assertTrue(usual["start"]["land"])
        self.assertNotEqual(engine.new_world(21, usual)["rows"], engine.new_world(21, RULES)["rows"])
        self.assertEqual(engine.new_world(21, dict(usual, start=dict(usual["start"], land=False)))["rows"], engine.new_world(21, RULES)["rows"])
        self.assertEqual(host.slug("  Riverside by the Lake! "), "riverside-by-the-lake")
        self.assertEqual(host.slug("../../etc"), "etc")
        self.assertEqual(host.slug(""), "world")

    def test_a_world_can_be_looked_at_before_it_is_made(self):
        look = host.preview({"seed": 21, "name": "Riverside", "bots": 5, "map": {"shape": "island"}})
        self.assertEqual((look["seed"], look["world"]["name"], len(look["founders"]), len(look["frame"]["bots"])), (21, "Riverside", 5, 5))
        self.assertEqual(look["world"]["rows"][0], "~" * 64)                                # the sea all around
        self.assertEqual(sorted(look["founders"][0]), ["about", "byname", "id", "likes", "name", "quirk", "sex", "traits"])
        self.assertTrue(look["near"]["wood"] > 0 and look["near"]["food"] > 0)
        self.assertEqual(look["frame"]["nodes"][0][2] in RULES["nodes"], True)
        again = host.preview({"seed": 21, "name": "Riverside", "bots": 5, "map": {"shape": "island"}})
        self.assertEqual(again, look)                                                       # the same choices, the same world
        other = host.preview({"seed": 21, "bots": 5, "map": {"shape": "island"}, "founders": [{}, {"roll": 1}]})
        names = lambda p: [f["name"] for f in p["founders"]]
        self.assertEqual([a == b for a, b in zip(names(look), names(other))], [True, False, True, True, True])     # one rolled again, the others as they were
        self.assertEqual(self.host.ids(), [])                                               # looking makes nothing
        dry = host.preview({"seed": 3, "map": {"rock": 0.0, "water": 0.0}})
        self.assertTrue(any("stone" in w for w in dry["warnings"]) or dry["near"].get("stone", 0) >= 4)
        self.assertNotEqual(host.preview({})["seed"], host.preview({})["seed"])             # no seed given: a new one each time

    def test_worlds_are_made_opened_one_at_a_time_and_put_in_the_trash(self):
        h = self.host
        a = h.create({"name": "Riverside", "seed": 5, "minds": "stand-in", "pace": 1.0, "bots": 4})
        b = h.create({"name": "Riverside", "seed": 6, "minds": "stand-in", "pace": 0.01})
        self.assertEqual((a, b), ("riverside", "riverside-2"))                              # never in the place of a world that is there
        self.assertIsNone(h.live)
        cards = {w["id"]: w for w in h.worlds()}
        self.assertEqual((cards[a]["name"], cards[a]["day"], cards[a]["bots"], cards[a]["minds"], cards[a]["open"]), ("Riverside", 1, 4, "stand-in", False))
        self.assertEqual((cards[a]["thumb"]["size"], len(cards[a]["thumb"]["rows"]), cards[b]["bots"]), ([64, 64], 64, 10))
        live = h.open(a)
        self.assertEqual((h.open_id, live.pace, live.sched, live.record.setting("pace")), (a, 0.02, None, 1.0))       # the hurry asked for at the start goes before the world's own speed
        self.until(lambda: live.state["tick"] > live.record.first_tick() + 30, "the world never ran")
        self.assertIs(h.open(a), live)                                                      # already open: the same world goes on
        self.assertTrue(next(w for w in h.worlds() if w["id"] == a)["open"])
        other = h.open(b)                                                                   # another one: the first is closed
        self.assertTrue(live.stopping)
        self.assertEqual(h.open_id, b)
        tick = record.Record(h.path(a))
        self.addCleanup(tick.close)
        self.assertEqual(tick.last_tick(), live.state["tick"])                              # and kept where it was
        made_before, _ = record.Record.create(os.path.join(h.data, "Old_Town.db"), 3, RULES, "Old_Town")       # as an early version named its files
        made_before.close()
        self.assertIn("Old_Town", h.ids())
        self.assertEqual(h.open("Old_Town").state["name"], "Old_Town")
        h.open(b)
        with self.assertRaises(host.Refused):
            h.open("no-such-world")
        with self.assertRaises(host.Refused):
            h.open("../riverside")
        gone = h.remove(b)                                                                  # the open one, too: stopped, then moved away
        self.assertIsNone(h.live)
        self.assertTrue(os.path.exists(gone) and os.path.dirname(gone).endswith("trash"))
        self.assertEqual(h.ids(), ["Old_Town", a])
        self.assertFalse([f for f in os.listdir(h.data) if f.startswith("riverside-2")])

    def test_a_world_that_thinks_uses_the_tiiny_and_gives_it_back(self):
        h = self.host
        wid = h.create({"name": "Thinkers", "seed": 4, "pace": 0.01})
        live = h.open(wid)
        self.assertEqual(live.mode, "tiiny")
        live.RETRY = 0.05
        self.until(lambda: sorted(self.fake.running) == sorted([DECISION, CHAT, EMBED]) and live.state["tick"] > live.record.first_tick() + 5, "it never thought", 20)
        self.assertGreater(len(live.record.used()), 0)                                      # what it asked is counted in its file
        gave = h.close()
        self.assertEqual((sorted(gave), self.fake.running), (sorted([DECISION, CHAT, EMBED]), []))
        # who thinks can be changed for a world that is there: a silent town gets full minds, and gives them up again
        silent = h.create({"name": "Silent", "seed": 4, "minds": "decisions"})
        live = h.open(silent)
        live.RETRY = 0.05
        self.assertEqual((live.mode, live.thoughts, live.status()["mode"]), ("decisions", None, "decisions"))
        self.until(lambda: self.fake.running == [DECISION], "the decision model never came", 20)
        full = h.rethink("tiiny")
        full.RETRY = 0.05
        self.assertEqual((full.mode, h.open_id, full.record.setting("minds")), ("tiiny", silent, "tiiny"))
        self.assertIsNotNone(full.thoughts)
        self.until(lambda: sorted(self.fake.running) == sorted([DECISION, CHAT, EMBED]), "the chat model never came", 20)
        seen, opened = [], h.open                                                                       # while its minds are started anew the world is neither open nor closed:
        h.open = lambda wid, *a, **kw: (seen.append((h.live, h.open_id, h.changing)), opened(wid, *a, **kw))[1]
        self.assertEqual((h.rethink("stand-in").sched, self.fake.running), (None, []))                 # and without a Tiiny: everything is given back
        h.open = opened
        self.assertEqual((seen, h.changing, h.open_id), ([(None, None, silent)], None, silent))        # a page that asks then is told it is still this world (and doesn't leave for the welcome page)
        with self.assertRaises(host.Refused):
            h.rethink("telepathy")
        h.close()
        with self.assertRaises(host.Refused):
            h.rethink("tiiny")
        # asked for when starting, stand-ins go before what the world was made with
        quiet = host.Host(h.data, self.fake.config(self.dir.name), minds="stand-in", pace=0.01)
        self.addCleanup(quiet.close)
        self.assertEqual((quiet.open(wid).sched, quiet.live.mode), (None, "stand-in"))

    def test_a_world_leaves_as_one_file_and_comes_back(self):
        h = self.host
        wid = h.create({"name": "Riverside", "seed": 5, "minds": "stand-in", "pace": 0.01, "custom": "We greet the sun."})
        live = h.open(wid)
        self.until(lambda: live.state["tick"] > live.record.first_tick() + 200, "the world never ran")
        path, name = self.copy_of(wid)                                                      # taken while it runs
        self.assertEqual(name, "riverside-day1.tiinypeople")
        self.assertFalse(os.path.exists(path + "-wal"))
        with open(path, "rb") as f:
            raw = f.read()
        self.assertTrue(raw.startswith(b"SQLite format 3"))
        self.assertNotIn(b"test-key-not-a-real-one", raw)                                   # no key, no address: a world's file holds the world only
        self.assertNotIn(b"127.0.0.1", raw)
        self.assertEqual(host.check_file(path)["name"], "Riverside")
        back = h.adopt(path, "")
        self.assertEqual((back, os.path.exists(path)), ("riverside-2", False))              # beside the first, never over it
        twin = record.Record(h.path(back))
        self.addCleanup(twin.close)
        self.assertGreater(twin.last_tick(), twin.first_tick() + 100)
        self.assertEqual(engine.digest(twin.state_at(twin.first_tick() + 60)), twin.check(twin.first_tick() + 60))     # its past replays as it happened
        self.assertEqual(twin.latest()["customs"], ["We greet the sun."])
        h.close()
        cold, _ = self.copy_of(wid)                                                         # a world that isn't running can be copied too
        self.assertEqual(h.adopt(cold, "Another name"), "another-name")

    def test_a_file_that_is_no_world_is_not_taken_in(self):
        h = self.host
        wid = h.create({"name": "Riverside", "seed": 5, "minds": "stand-in"})
        good, _ = self.copy_of(wid)

        def spoiled(change):
            path = os.path.join(self.dir.name, f"bad-{os.urandom(3).hex()}.terrarium")
            with open(good, "rb") as f, open(path, "wb") as out:
                out.write(f.read())
            db = sqlite3.connect(path)
            change(db)
            db.commit()
            db.close()
            return path
        bomb = zlib.compress(b"0" * (80 * 1024 * 1024))
        cases = {
            "not a database": lambda: self.write("junk.terrarium", b"this is not a world at all"),
            "a database of something else": lambda: spoiled(lambda db: db.execute("DROP TABLE commands")),
            "a trigger": lambda: spoiled(lambda db: db.execute("CREATE TRIGGER t AFTER INSERT ON meta BEGIN DELETE FROM events; END")),
            "a view": lambda: spoiled(lambda db: db.execute("CREATE VIEW v AS SELECT * FROM meta")),
            "from a newer version": lambda: spoiled(lambda db: db.execute("UPDATE meta SET value = '999' WHERE key = 'engine'")),
            "rules that are no rules": lambda: spoiled(lambda db: db.execute("UPDATE meta SET value = '{\"day\": 1}' WHERE key = 'rules'")),
            "no rules": lambda: spoiled(lambda db: db.execute("DELETE FROM meta WHERE key = 'rules'")),
            "a snapshot that isn't one": lambda: spoiled(lambda db: db.execute("UPDATE snapshots SET state = ?", (b"garbage",))),
            "a snapshot that unpacks to far too much": lambda: spoiled(lambda db: db.execute("UPDATE snapshots SET state = ?", (bomb,))),
            "a map too large": lambda: spoiled(lambda db: db.execute("UPDATE snapshots SET state = ?", (zlib.compress(json.dumps({"size": [900, 900], "rows": [], "bots": {}}).encode()),))),
        }
        for what, make in cases.items():
            path = make()
            with self.assertRaises(host.Refused, msg=what):
                h.adopt(path, "evil")
            self.assertFalse(os.path.exists(path), what)                                    # and it isn't left lying about
        self.assertEqual(h.ids(), [wid])
        self.assertEqual(host.check_file(good)["engine"], engine.ENGINE)
        # and a broken file that is already in the folder doesn't take the list of worlds down with it
        with open(os.path.join(h.data, "broken.db"), "wb") as f:
            f.write(b"SQLite format 3\x00" + b"junk" * 100)
        cards = {w["id"]: w for w in h.worlds()}
        self.assertEqual((cards["broken"]["broken"], cards[wid]["broken"]), (True, False))


class NewName(Base):
    """The program was called Terrarium until 6.0. What was kept under that name is still found."""

    def test_the_worlds_folder_is_renamed_once_with_everything_in_it(self):
        base = os.path.join(self.dir.name, "data")
        new, old = os.path.join(base, "tiiny-people"), os.path.join(base, "terrarium")
        self.assertEqual(host.data_home(base), (new, ""))                  # nothing from before: the new folder, and nothing to say
        os.makedirs(os.path.join(old, "trash"))
        rec, _ = record.Record.create(os.path.join(old, "riverside.db"), 5, RULES, "Riverside")
        rec.close()
        with open(os.path.join(old, "settings.json"), "w") as f:
            json.dump({"models": {"chat": CHAT}}, f)
        folder, said = host.data_home(base)
        self.assertEqual(folder, new)
        self.assertIn("have moved", said)
        self.assertFalse(os.path.exists(old))
        self.assertEqual(sorted(os.listdir(new)), ["riverside.db", "settings.json", "trash"])
        h = host.Host(folder, self.fake.config(self.dir.name), minds="stand-in", pace=0.01)
        self.addCleanup(h.close)
        self.assertEqual((h.ids(), h.prefs), (["riverside"], {"models": {"chat": CHAT}}))     # its worlds, and what this computer prefers
        self.assertEqual(host.data_home(base), (new, ""))                  # the next start: it is where it belongs

    def test_a_folder_in_which_a_town_is_open_is_left_where_it_is(self):
        base = os.path.join(self.dir.name, "data")
        new, old = os.path.join(base, "tiiny-people"), os.path.join(base, "terrarium")
        os.makedirs(old)
        rec, _ = record.Record.create(os.path.join(old, "riverside.db"), 5, RULES, "Riverside")      # (open: its file has a "-shm" beside it)
        folder, said = host.data_home(base)
        self.assertEqual(folder, old)
        self.assertIn("a town is open there", said)
        self.assertTrue(os.path.exists(os.path.join(old, "riverside.db")) and not os.path.exists(new))
        rec.close()
        self.assertEqual(host.data_home(base)[0], new)                     # the old program has stopped: now it moves
        os.makedirs(old)                                                   # and should both ever be there, the new one is the one
        self.assertEqual(host.data_home(base), (new, ""))

    def test_a_world_saved_under_the_old_name_opens(self):
        wid = self.host.create({"name": "Riverside", "seed": 5, "minds": "stand-in"})
        path, name = self.copy_of(wid)
        self.assertTrue(name.endswith(".tiinypeople"))
        old = os.path.join(self.dir.name, "riverside-day1.terrarium")     # as a world was called when it was saved before 6.0
        os.replace(path, old)
        self.assertEqual(host.check_file(old)["name"], "Riverside")
        self.assertEqual(self.host.adopt(old), "riverside-2")


class Lobby(Base):
    """The same through the page's routes."""

    def serve(self):
        httpd = server.serve(self.host, 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        self.port = httpd.server_address[1]

    def call(self, path, body=None, headers=None, raw=None):
        head = {"Content-Type": "application/json"} if raw is None else {"Content-Type": "application/octet-stream", "X-Tiiny-People": "1"}
        head.update(headers or {})
        data = raw if raw is not None else json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method="POST" if data is not None else "GET", data=data, headers=head)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                got = r.read()
                return r.status, json.loads(got) if r.headers.get("Content-Type", "").startswith("application/json") else got, r.headers
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read() or b"{}"), e.headers

    def test_without_a_world_the_page_gets_the_welcome(self):
        self.serve()
        self.assertEqual(self.call("/api/app")[1]["world"], None)
        self.assertEqual(self.call("/api/worlds")[1]["worlds"], [])
        self.assertEqual(self.call("/")[0], 200)
        for path in ("/api/world", "/api/frame", "/api/story", "/api/tiiny", "/api/stream"):
            status, got, _ = self.call(path)
            self.assertEqual((status, got.get("lobby")), (409, True), path)
        self.assertEqual(self.call("/api/pace", {"pace": 1})[0], 409)
        spec = {"seed": 21, "bots": 4, "map": {"shape": "lakeside"}}
        look = self.call("/api/preview?spec=" + urllib.parse.quote(json.dumps(spec)))[1]
        self.assertEqual((look["seed"], len(look["founders"]), look["world"]["size"]), (21, 4, [64, 64]))
        self.assertEqual(self.call("/api/preview?spec=not-json")[0], 200)                    # nonsense gives the usual world

    def test_a_world_is_made_played_left_and_removed_from_the_page(self):
        self.serve()
        status, got, _ = self.call("/api/worlds", {"name": "Riverside", "seed": 5, "minds": "stand-in", "pace": 0.01, "bots": 4})
        self.assertEqual((status, got), (200, {"ok": True, "id": "riverside"}))
        self.assertEqual((self.call("/api/app")[1]["world"], self.call("/api/app")[1]["name"]), ("riverside", "Riverside"))
        self.until(lambda: self.call("/api/world")[1]["last"] > 400, "it never ran")
        self.assertEqual(len(self.call("/api/frame")[1]["bots"]), 4)
        status, away, _ = self.call("/api/away?from=0")                                    # (8.3) while you were away: the headlines of a stretch of time
        self.assertEqual((status, sorted(away)), (200, ["chronicle", "from", "heads", "more", "to"]))
        self.assertEqual(self.call("/api/pace", {"pace": 0.5})[1]["pace"], 0.5)
        self.assertEqual(self.call("/api/worlds/close", {})[1]["ok"], True)
        self.assertEqual(self.call("/api/world")[0], 409)
        self.host.pace = None                                                               # nothing asked for at the start: the world's own speed counts
        self.assertEqual(self.call("/api/worlds/open", {"id": "riverside"})[1], {"ok": True, "id": "riverside"})
        self.assertEqual(self.call("/api/world")[1]["seconds_per_tick"], 0.5)               # the speed it was left at
        self.assertEqual(self.call("/api/worlds/open", {"id": "nope"})[0], 400)
        self.assertEqual(self.call("/api/world")[1]["mode"], "stand-in")
        self.assertEqual(self.call("/api/worlds/minds", {"minds": "decisions"})[1], {"ok": True, "minds": "decisions"})       # who thinks, changed from the page
        self.assertEqual((self.call("/api/world")[1]["mode"], self.call("/api/worlds")[1]["worlds"][0]["minds"]), ("decisions", "decisions"))
        self.assertEqual(self.call("/api/worlds/minds", {"minds": "nonsense"})[0], 400)
        self.assertEqual(self.call("/api/worlds/minds", {"minds": "stand-in"})[1]["minds"], "stand-in")
        self.assertEqual(self.call("/api/worlds/open", {"id": "riverside"}, {"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.call("/api/worlds/remove", {"id": "riverside"})[1], {"ok": True})
        self.assertEqual((self.call("/api/worlds")[1]["worlds"], self.call("/api/app")[1]["world"]), ([], None))

    def test_a_world_is_downloaded_and_sent_back_through_the_page(self):
        self.serve()
        self.call("/api/worlds", {"name": "Riverside", "seed": 5, "minds": "stand-in", "pace": 0.01})
        self.until(lambda: self.call("/api/world")[1]["last"] > 500, "it never ran")
        status, data, head = self.call("/api/worlds/export?id=riverside")
        self.assertEqual((status, head["Content-Type"], head["Content-Disposition"]), (200, "application/octet-stream", 'attachment; filename="riverside-day1.tiinypeople"'))
        self.assertTrue(data.startswith(b"SQLite format 3"))
        self.until(lambda: os.listdir(os.path.join(self.host.data, "tmp")) == [], "the copy made for sending is gone (a moment after the last of it was sent)")
        self.assertEqual(self.call("/api/worlds/export?id=nope")[0], 404)
        status, got, _ = self.call("/api/worlds/import?name=Riverside%20again", raw=data)
        self.assertEqual((status, got), (200, {"ok": True, "id": "riverside-again"}))
        self.assertEqual(sorted(w["id"] for w in self.call("/api/worlds")[1]["worlds"]), ["riverside", "riverside-again"])
        # only this page may send a world in, and only a world is taken
        self.assertEqual(self.call("/api/worlds/import", raw=data, headers={"X-Tiiny-People": "0"})[0], 403)
        self.assertEqual(self.call("/api/worlds/import", raw=data, headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.call("/api/worlds/import", raw=data, headers={"Content-Type": "text/plain"})[0], 403)
        status, got, _ = self.call("/api/worlds/import", raw=b"not a world")
        self.assertEqual((status, got["error"]), (400, "That file isn't a Tiiny People world."))
        keep, host.MOST_UPLOAD = host.MOST_UPLOAD, 1000
        self.addCleanup(setattr, host, "MOST_UPLOAD", keep)
        self.assertEqual(self.call("/api/worlds/import", raw=data)[0], 413)
        self.assertEqual(len(self.host.ids()), 2)
        self.assertEqual(os.listdir(os.path.join(self.host.data, "tmp")), [])


if __name__ == "__main__":
    unittest.main()
