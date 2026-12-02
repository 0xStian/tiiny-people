"""Getting a Tiiny ready: finding it, choosing it, logging in (and stopping before the Tiiny locks itself),
unlocking, and what it has for a town. Only ever against the stand-in Tiiny: no password goes to a real device."""
import json, os, stat, tempfile, threading, unittest, urllib.error, urllib.request
from pathlib import Path
from town import host, server, setup, tiiny
from tests.fake_tiiny import BIG, CHAT, DECISION, EMBED, KEY, PASSWORD, FakeTiiny


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.fake = FakeTiiny(running=())
        self.addCleanup(self.fake.close)
        self.config = os.path.join(self.dir.name, "tiiny", "config.json")       # a computer that has never heard of a Tiiny
        self.here = f"127.0.0.1:{self.fake.port}"
        self.setup = setup.Setup(tiiny.Device(self.config))

    def saved(self):
        with open(self.config) as f:
            return json.load(f)


class Ready(Base):
    def test_from_nothing_to_ready(self):
        s = self.setup
        self.assertEqual((s.status()["state"], s.status()["has_key"]), ("unset", False))
        found = setup.discover(wait=0.6, port=self.fake.udp_port, targets=["127.0.0.1"])
        self.assertEqual(found, [{"name": "Stand-in Tiiny", "address": "127.0.0.1", "serial": "TEST-0001"}])
        self.assertEqual(setup.discover(wait=0.3, port=self.fake.udp_port, targets=[]), [])
        st = s.use("http://" + self.here + "/")
        self.assertEqual((st["state"], st["address"]), ("login", self.here))                # it answers, but doesn't know this computer
        self.assertEqual(self.saved(), {"deviceAddress": self.here})
        if os.name == "posix":                                                              # (Windows has no such setting: there the user's own folder guards the file)
            self.assertEqual(stat.S_IMODE(os.stat(self.config).st_mode), 0o600)             # only its owner may read it
        st = s.login(PASSWORD)
        self.assertEqual((st["state"], st["has_key"]), ("ok", True))
        self.assertEqual(self.saved(), {"deviceAddress": self.here, "account": {"authKey": KEY}})
        self.assertNotIn(PASSWORD, Path(self.config).read_text())                           # the password itself is kept nowhere
        self.assertEqual(self.fake.passwords, [PASSWORD])
        self.assertEqual(tiiny.Device(self.config).running(), ([], []))                     # and the town can talk to it now

    def test_what_is_in_the_config_stays(self):
        os.makedirs(os.path.dirname(self.config))
        with open(self.config, "w") as f:
            json.dump({"deviceAddress": "10.0.0.9", "theme": "dark", "account": {"authKey": "old-key", "email": "kept"}}, f)
        self.setup.use(self.here)
        self.assertEqual(self.saved(), {"deviceAddress": self.here, "theme": "dark", "account": {"email": "kept"}})      # (the key was the other Tiiny's: see below)
        self.assertNotIn("old-key", json.dumps(self.fake.requests))
        self.setup.login(PASSWORD)
        self.assertEqual(self.saved(), {"deviceAddress": self.here, "theme": "dark", "account": {"authKey": KEY, "email": "kept"}})

    def test_a_key_is_never_sent_to_another_address(self):
        """The key is the Tiiny's that gave it. Whatever answers at an address someone chose instead (a neighbour's
        Tiiny, or something that only says it is one) is sent no key: it is logged in to with its own password."""
        s = self.setup
        s.use(self.here)
        self.assertEqual(s.login(PASSWORD)["state"], "ok")
        other = FakeTiiny(running=())
        self.addCleanup(other.close)
        there = f"127.0.0.1:{other.port}"
        st = s.use(there)
        self.assertEqual((st["state"], st["has_key"], st["address"]), ("login", False, there))
        self.assertIn(self.here, st["why"])                                                 # it says whose key this computer has
        self.assertIn("not sent to another address", st["why"])
        self.assertEqual(self.saved(), {"deviceAddress": there, "account": {}})             # ... and the file holds no key for the new address
        sent = json.dumps(other.requests)
        self.assertTrue(other.requests)                                                     # (it was asked how it is)
        self.assertNotIn(KEY, sent)                                                         # ... without the key, in the body or in the head
        with self.assertRaises(setup.Refused):
            s.unlock()                                                                      # nor does unlocking send it
        self.assertNotIn(KEY, json.dumps(other.requests))
        # a new run finds an address and no key: nothing to send there either
        fresh = setup.Setup(tiiny.Device(self.config))
        self.assertEqual((fresh.status()["state"], fresh.status()["has_key"]), ("login", False))
        self.assertIn("doesn't know this computer yet", fresh.status()["why"])
        self.assertNotIn(KEY, json.dumps(other.requests))
        # back to the Tiiny it belongs to, in the same run: its key is there again, no password is asked for
        st = s.use(self.here)
        self.assertEqual((st["state"], st["has_key"]), ("ok", True))
        self.assertEqual(self.saved(), {"deviceAddress": self.here, "account": {"authKey": KEY}})
        self.assertEqual(len(self.fake.passwords), 1)
        # the same address again changes nothing
        self.assertEqual(s.use("http://" + self.here + "/")["state"], "ok")
        self.assertEqual(self.saved(), {"deviceAddress": self.here, "account": {"authKey": KEY}})

    def test_addresses_that_are_none(self):
        for bad in ("", "   ", "192.168.1.50; rm -rf /", "a b", "http://", "x" * 300, "host:port", "-leading.example"):
            with self.assertRaises(setup.Refused, msg=bad):
                self.setup.use(bad)
        self.assertFalse(os.path.exists(self.config))
        self.assertEqual(setup.clean_address(" HTTPS://Tiiny.Local:8080/ "), "tiiny.local:8080")
        self.assertEqual(setup.clean_address("192.168.1.50"), "192.168.1.50")

    def test_it_stops_before_the_tiiny_locks_itself(self):
        s = self.setup
        s.use(self.here)
        with self.assertRaises(setup.Refused) as c:
            s.login("wrong-one")
        self.assertIn("once more", str(c.exception))
        self.assertEqual(s.status()["tries_left"], 1)
        with self.assertRaises(setup.Refused) as c:
            s.login("wrong-two")
        self.assertIn("Tiiny People stops here", str(c.exception))
        with self.assertRaises(setup.Refused) as c:
            s.login(PASSWORD)                                                               # even the right one: it isn't sent any more
        self.assertIn("Two passwords were refused", str(c.exception))
        self.assertEqual(self.fake.passwords, ["wrong-one", "wrong-two"])                   # the Tiiny saw two tries, never a third
        self.assertNotIn("account", self.saved())
        with self.assertRaises(setup.Refused):
            s.login("")
        self.assertEqual(len(self.fake.passwords), 2)
        # a right password in between starts the count anew
        fresh = setup.Setup(tiiny.Device(self.config))
        with self.assertRaises(setup.Refused):
            fresh.login("wrong")
        self.assertEqual(fresh.login(PASSWORD)["state"], "ok")
        self.assertEqual(fresh.status()["tries_left"], setup.TRIES)

    def test_a_tiiny_that_did_not_answer_is_not_a_wrong_try(self):
        s = self.setup
        s.use(self.here)
        self.fake.close()
        with self.assertRaises(setup.Refused):
            s.login(PASSWORD)
        self.assertEqual(s.refused, {})
        self.assertEqual(s.status()["state"], "off")
        self.fake = FakeTiiny()

    def test_a_restarted_tiiny_is_unlocked_with_the_key(self):
        s = self.setup
        s.use(self.here)
        with self.assertRaises(setup.Refused):
            s.unlock()                                                                      # no key yet
        self.fake.locked = True
        self.assertEqual(s.login(PASSWORD)["state"], "ok")                                  # logging in unlocks, as Tiiny's own tool does
        self.assertFalse(self.fake.locked)
        self.fake.locked = True
        self.assertEqual(s.status()["state"], "locked")
        self.assertEqual(s.unlock()["state"], "ok")
        self.assertEqual(len(self.fake.passwords), 1)                                       # no password was needed for that
        # a key the Tiiny doesn't know (any more), a Tiiny nobody has set up
        setup.write_config(self.config, lambda cfg: cfg["account"].update(authKey="stale"))
        self.assertEqual((s.status()["state"], "again" in s.status()["why"]), ("login", True))
        self.fake.new = True
        self.assertEqual(s.status()["state"], "new")
        with self.assertRaises(setup.Refused) as c:
            s.login(PASSWORD)
        self.assertIn("hasn't been set up", str(c.exception))
        self.assertEqual(s.refused, {})

    def test_what_the_tiiny_has_for_a_town(self):
        s = self.setup
        s.use(self.here)
        s.login(PASSWORD)
        got = s.models()
        self.assertEqual((got["ok"], got["fits"], got["share"]), (True, True, 46.0))
        self.assertEqual([(r["role"], r["pick"], r["get"]) for r in got["roles"] if r["needed"]], [("decision", DECISION, ""), ("chat", CHAT, ""), ("embedding", EMBED, "")])
        self.assertEqual([(r["role"], r["needed"]) for r in got["roles"]][3:], [("voice", False)])        # and one a town can do without
        self.fake.models.append({"id": "Other/Picture-Model", "type": "Text-to-Image", "npu_usage": 62})
        self.fake.running = ["Other/Picture-Model"]                                         # someone else's large model is loaded
        got = s.models()
        self.assertEqual((got["ok"], got["fits"], got["others"]), (True, False, 62.0))      # all there, but no room beside it right now
        self.fake.running = []
        self.fake.models = [m for m in self.fake.models if m["id"] != DECISION]             # a Tiiny without a decision model
        got = s.models()
        self.assertEqual((got["ok"], got["roles"][0]["pick"], got["roles"][0]["get"]), (False, "", "PelaAI/KnowLine-4B-Gen5.5"))
        self.fake.locked = True
        self.assertEqual((s.models()["ok"], "locked" in s.models()["why"]), (False, True))

    def test_a_logged_out_computer_is_told_so(self):
        dev = tiiny.Device(self.fake.config(self.dir.name))
        setup.write_config(dev.config, lambda cfg: cfg["account"].update(authKey="stale"))
        with self.assertRaises(tiiny.Unavailable) as c:
            dev.running()
        self.assertEqual(c.exception.kind, "login")


class Page(Base):
    """The same from the page."""

    def serve(self):
        self.host = host.Host(os.path.join(self.dir.name, "worlds"), self.config)
        self.addCleanup(self.host.close)
        httpd = server.serve(self.host, 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        self.port = httpd.server_address[1]

    def call(self, path, body=None, headers=None):
        head = dict({"Content-Type": "application/json"}, **(headers or {}))
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method="POST" if body is not None else "GET",
                                     data=json.dumps(body).encode() if body is not None else None, headers=head)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read() or b"{}")

    def test_setting_up_from_the_page(self):
        self.serve()
        self.assertEqual(self.call("/api/setup")[1], {"status": {"state": "unset", "address": "", "has_key": False, "name": "", "why": "No Tiiny has been chosen yet.", "tries_left": 2}, "models": None})
        self.assertEqual(self.call("/api/setup/use", {"address": "not an address"})[0], 400)
        self.assertEqual(self.call("/api/setup/use", {"address": self.here})[1]["status"]["state"], "login")
        status, got = self.call("/api/setup/login", {"password": "not-the-password-123"})
        self.assertEqual((status, got["status"]["tries_left"]), (400, 1))
        self.assertNotIn("not-the-password-123", json.dumps(got))                           # a password never comes back
        self.assertEqual(self.call("/api/setup/login", {"password": PASSWORD}, {"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.call("/api/setup/login", {"password": PASSWORD}, {"Content-Type": "text/plain"})[0], 403)
        status, got = self.call("/api/setup/login", {"password": PASSWORD})
        self.assertEqual((status, got["status"]["state"]), (200, "ok"))
        self.assertNotIn(PASSWORD, json.dumps(got))
        ready = self.call("/api/setup")[1]
        self.assertEqual((ready["status"]["state"], ready["models"]["ok"], len(ready["models"]["roles"])), ("ok", True, 4))
        self.fake.locked = True
        self.assertEqual(self.call("/api/setup")[1]["status"]["state"], "locked")
        self.assertEqual(self.call("/api/setup/unlock", {})[1]["status"]["state"], "ok")
        self.assertEqual(self.call("/api/setup/nonsense", {})[0], 404)
        self.assertEqual(self.call("/api/setup", headers={"Host": "evil.example"})[0], 403)


if __name__ == "__main__":
    unittest.main()


class Models(Base):
    """Which model does which job: what the Tiiny has, what its store offers, a choice kept for this computer, and
    fetching one from the store. Only ever against the stand-in."""

    def setUp(self):
        super().setUp()
        self.setup.use(self.here)
        self.setup.login(PASSWORD)

    def role(self, name, got=None):
        return next(r for r in (got or self.setup.models())["roles"] if r["role"] == name)

    def wait(self, model, state="done"):
        import time
        end = time.time() + 5
        while time.time() < end and self.setup.models()["fetching"].get(model, {}).get("state") != state:
            time.sleep(0.05)
        return self.setup.models()["fetching"][model]

    def test_every_job_lists_what_is_there_and_what_could_be(self):
        got = self.setup.models()
        self.assertEqual([r["role"] for r in got["roles"]], ["decision", "chat", "embedding", "voice"])
        self.assertEqual([r["needed"] for r in got["roles"]], [True, True, True, False])
        chat = self.role("chat", got)
        ids = [m["id"] for m in chat["all"]]
        self.assertEqual(ids[:3], [CHAT, "Other/Small-Chat", BIG])                             # on the device first: the one Tiiny People was built with, then by the room they take
        self.assertIn("Other/Fine-Chat", ids)                                                  # and what the store has besides
        self.assertNotIn("Other/Picture-Words", ids)                                           # a model that only rewrites picture prompts writes no talk
        fine = next(m for m in chat["all"] if m["id"] == "Other/Fine-Chat")
        self.assertEqual((fine["status"], fine["share"], fine["params"], fine["size"]), ("not_downloaded", 27.0, "20B", 13000000000))
        self.assertTrue(next(m for m in chat["all"] if m["id"] == CHAT)["ours"])
        voice = self.role("voice", got)
        self.assertEqual(next(m for m in voice["all"] if m["id"] == "Other/Tiny-Voice")["can"], ["Custom Voice"])
        self.assertTrue(got["ok"] and got["store"])                                            # a town can do without a voice
        self.assertEqual(got["share"], 17 + 28 + 1)                                            # the voice counts only once someone has chosen one
        self.fake.offline = True                                                               # no way to the store: what is on the device is still listed
        off = self.setup.models()
        self.assertEqual((off["ok"], off["store"], [m["id"] for m in self.role("chat", off)["all"]]), (True, False, [CHAT, "Other/Small-Chat", BIG]))

    def test_how_the_voices_come_about_with_the_chosen_model(self):
        from tests.fake_tiiny import NAMED, VOICE, CLONE
        voice = self.role("voice")
        self.assertEqual((voice["pick"], voice["voices"], "beside" in voice), (NAMED, "named", False))      # voices of its own: each inhabitant keeps one
        ids = [m["id"] for m in voice["all"]]
        self.assertTrue(NAMED in ids and VOICE in ids and "Other/Tiny-Voice" in ids)
        self.assertFalse({CLONE, "Other/Voice-Copier"} & set(ids))                              # one that only copies a voice can't be the town's voice
        with self.assertRaises(setup.Refused):
            self.setup.prefer("voice", CLONE)
        voice = self.role("voice", self.setup.prefer("voice", VOICE))                         # one that describes voices, with a copier on the device beside it
        self.assertEqual((voice["pick"], voice["voices"], voice["beside"]["id"]), (VOICE, "copied", CLONE))
        self.fake.models = [m for m in self.fake.models if m["id"] != CLONE]                    # without: every line anew, and the store's copier is offered
        voice = self.role("voice")
        self.assertEqual((voice["voices"], voice["beside"]), ("described", {"id": "Other/Voice-Copier", "share": 4.0, "status": "not_downloaded", "size": 900000000}))
        self.setup.fetch("Other/Voice-Copier")
        self.assertEqual(self.wait("Other/Voice-Copier")["state"], "done")
        voice = self.role("voice")
        self.assertEqual((voice["voices"], voice["beside"]["id"]), ("copied", "Other/Voice-Copier"))

    def test_a_choice_is_kept_for_this_computer(self):
        kept = []
        self.setup.save = lambda: kept.append(json.loads(json.dumps(self.setup.prefs)))
        got = self.setup.prefer("chat", "Other/Small-Chat")
        self.assertEqual((self.role("chat", got)["pick"], self.role("chat", got)["chosen"], got["share"]), ("Other/Small-Chat", True, 17 + 20 + 1))
        self.assertEqual(kept, [{"models": {"chat": "Other/Small-Chat"}}])
        for role, model, why in (("chat", "Other/Fine-Chat", "Get it first"), ("chat", DECISION, "no such model for that job"), ("cook", CHAT, "no such job"), ("chat", "Nobody/Nothing", "no such model")):
            with self.assertRaises(setup.Refused) as e:
                self.setup.prefer(role, model)
            self.assertIn(why, str(e.exception))
        got = self.setup.prefer("chat", "")                                                    # let Tiiny People choose again
        self.assertEqual((self.role("chat", got)["pick"], self.role("chat", got)["chosen"], kept[-1]), (CHAT, False, {"models": {}}))

    def test_the_tiiny_fetches_a_model_from_its_store(self):
        self.fake.fetch_time = 0.4
        got = self.setup.fetch("Other/Tiny-Voice")
        self.assertEqual(got["fetching"]["Other/Tiny-Voice"]["state"], "fetching")
        self.assertEqual(self.wait("Other/Tiny-Voice"), {"state": "done", "progress": 100.0, "why": ""})
        voice = self.role("voice")
        self.assertIn("Other/Tiny-Voice", voice["have"])                                       # it is on the device now, and can be chosen
        self.assertEqual(self.role("voice", self.setup.prefer("voice", "Other/Tiny-Voice"))["pick"], "Other/Tiny-Voice")
        asked = [r for r in self.fake.requests if r["path"].endswith("/download/stream")]
        self.assertEqual([(r["method"], r["path"]) for r in asked], [("POST", "/api/v1/models/Other/Tiny-Voice/download/stream")])
        for model, why in (("Other/Tiny-Voice", "on the Tiiny already"), ("Nobody/Nothing", "store has no such model")):
            with self.assertRaises(setup.Refused) as e:
                self.setup.fetch(model)
            self.assertIn(why, str(e.exception))

    def test_a_download_that_fails_says_why(self):
        self.fake.fetch_fails = "not enough room on the disk"
        self.setup.fetch("Other/Fine-Chat")
        got = self.wait("Other/Fine-Chat", "failed")
        self.assertEqual((got["state"], got["why"]), ("failed", "not enough room on the disk"))
        self.assertNotIn("Other/Fine-Chat", self.role("chat")["have"])
        self.fake.fetch_fails = ""
        self.setup.fetch("Other/Fine-Chat")                                                    # and it can be tried again
        self.assertEqual(self.wait("Other/Fine-Chat")["state"], "done")

    def test_the_choice_goes_into_new_and_old_worlds_alike(self):
        data = os.path.join(self.dir.name, "worlds")
        h = host.Host(data, tiiny_config=self.config)
        self.addCleanup(h.close)
        h.setup.prefer("chat", "Other/Small-Chat")
        with open(os.path.join(data, "settings.json")) as f:
            self.assertEqual(json.load(f), {"models": {"chat": "Other/Small-Chat"}})
        again = host.Host(data, tiiny_config=self.config)                                      # it is still there after a restart
        self.addCleanup(again.close)
        self.assertEqual(again.prefs, {"models": {"chat": "Other/Small-Chat"}})
        wid = again.create({"name": "Pref", "bots": 4})
        live = again.open(wid, sync=True)
        self.assertEqual(live.sched.named["chat"], "Other/Small-Chat")
        live.record.set_setting("models", {"chat": BIG})                                       # a world that chose its own keeps that
        again.close()
        self.assertEqual(again.open(wid, sync=True).sched.named["chat"], BIG)
        again.close()
        asked = host.Host(data, tiiny_config=self.config, models={"chat": CHAT})               # and what is asked for when starting goes before both
        self.addCleanup(asked.close)
        self.assertEqual(asked.open(wid, sync=True).sched.named["chat"], CHAT)
