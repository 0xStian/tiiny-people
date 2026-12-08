"""What the town asks of the Tiiny is counted and kept: per model and purpose, the latest exchanges word for word,
a look at the device for the page, and what a viewer may set. Against the stand-in Tiiny."""
import json, os, threading, time, unittest, urllib.error, urllib.request
from town import bots as botlib
from town import engine, minds, record, runner, scheduler, server, society, tiiny
from tests.fake_tiiny import CHAT, DECISION, EMBED
from tests.test_thoughts import WithThoughts, ALL
from tests.test_minds import RULES


class Counted(WithThoughts):
    def town(self, **kw):
        town = super().town(**kw)
        self.sched.meter = town.record.note
        return town

    def test_every_request_is_counted_by_model_and_purpose(self):
        town = self.town()
        for _ in range(4):
            town.turn()
        rec = town.record
        used = {(u["role"], u["purpose"]): u for u in rec.used()}
        asked = lambda path: len(self.fake.asked(path))
        self.assertEqual(sum(u["n"] for u in rec.used() if u["role"] == "decision"), asked("/v1/systemone"))
        self.assertEqual(sum(u["n"] for u in rec.used() if u["role"] == "chat"), asked("/v1/chat/completions"))
        self.assertEqual(sum(u["n"] for u in rec.used() if u["role"] == "embedding"), asked("/v1/embeddings"))
        self.assertEqual((used[("chat", "plan")]["n"], used[("chat", "plan")]["model"], used[("chat", "plan")]["read"]), (10, CHAT, 3000))
        self.assertGreater(used[("chat", "plan")]["written"], 100)
        self.assertGreaterEqual(used[("decision", "choice")]["n"], 10)
        self.assertEqual(used[("decision", "choice")]["model"], DECISION)
        self.assertGreater(used[("decision", "choice")]["read"], 0)                       # the device says what it read
        self.assertIn(("chat", "bio"), used)
        self.assertEqual(used[("embedding", "memory")]["model"], EMBED)
        self.assertEqual(sum(h["chat"] for h in rec.used_by_hour(24)), asked("/v1/chat/completions"))
        self.assertEqual(len(rec.used_by_hour(24)), 24)
        # the count is the world's: it is still there when the file is opened again
        path = rec.path
        again = record.Record(path)
        self.addCleanup(again.close)
        self.assertEqual(again.used(), rec.used())

    def test_the_latest_exchanges_are_kept_word_for_word(self):
        town = self.town()
        for _ in range(3):
            town.turn()
        rec, s = town.record, town.state
        latest = rec.asks(500)
        self.assertEqual([a["n"] for a in latest], sorted((a["n"] for a in latest), reverse=True))        # newest first
        self.assertNotIn("prompt", latest[0])
        bid = sorted(s["bots"])[0]
        name = s["bots"][bid]["name"]
        choice = town.record.events(0, 10 ** 9, kinds=["choose"], bot=bid, own=True)[0]
        got = rec.ask(bot=bid, purposes=["choice"], tick=choice["t"])
        self.assertEqual((got["role"], got["model"], got["bot"], got["tick"]), ("decision", DECISION, bid, choice["t"]))
        self.assertTrue(got["prompt"].startswith(name))
        self.assertIn(f"What does {name} do next?", got["prompt"])
        self.assertIn("  - ", got["prompt"])                                                              # and the choices it was given
        odds = json.loads(got["answer"])["q"]
        self.assertAlmostEqual(sum(odds.values()), 1.0, places=3)
        plan = rec.ask(bot=bid, purposes=["plan"], tick=s["tick"])
        self.assertEqual((plan["role"], plan["answer"][:30]), ("chat", "Today I fetch stone, so that w"))
        self.assertIn("What does", plan["prompt"])
        self.assertEqual(rec.ask(n=plan["n"])["prompt"], plan["prompt"])
        self.assertIsNone(rec.ask(bot="b999", purposes=["choice"], tick=s["tick"]))
        self.assertIsNone(rec.ask(n=10 ** 9))

    def test_only_the_latest_are_kept(self):
        town = self.town()
        rec = town.record
        keep, record.ASKS_KEPT = record.ASKS_KEPT, 100
        self.addCleanup(setattr, record, "ASKS_KEPT", keep)
        for i in range(450):
            rec.note("chat", CHAT, "talk", "b1", 1.0, 300, 20, f"asked {i}", f"answered {i}", at=7200.0 + i)
        count = rec.db.execute("SELECT COUNT(*), MIN(n), MAX(n) FROM asks").fetchone()
        self.assertEqual(count[2], 450)
        self.assertLessEqual(count[0], 100 + 200)                         # trimmed every 200 requests, down to the latest hundred
        self.assertEqual(rec.asks(1)[0]["n"], 450)
        self.assertEqual(rec.used()[0], {"role": "chat", "model": CHAT, "purpose": "talk", "n": 450, "seconds": 450.0, "read": 135000, "written": 9000})
        hours = rec.used_by_hour(3, now=7200.0 + 3600)                    # two o'clock and three o'clock, as hours since 1970
        self.assertEqual([(h["hour"], h["chat"], h["written"]) for h in hours], [(1, 0, 0), (2, 450, 9000), (3, 0, 0)])

    def test_what_a_viewer_sets_is_kept_with_the_world(self):
        town = self.town()
        rec = town.record
        self.assertEqual(rec.setting("budget", 30000), 30000)
        rec.set_setting("budget", 15000)
        rec.set_setting("models", {"chat": "Other/Small-Chat"})
        again = record.Record(rec.path)
        self.addCleanup(again.close)
        self.assertEqual((again.setting("budget"), again.setting("models")), (15000, {"chat": "Other/Small-Chat"}))
        self.assertEqual(again.meta("seed"), rec.meta("seed"))            # a setting never touches what the world is


class Renamed(WithThoughts):
    """Until 6.0 the program sent the name "Terrarium". The device keeps its counts under a name for good."""

    def test_what_the_device_counted_under_the_old_name_is_added(self):
        dev = self.sched.device
        self.assertEqual((tiiny.APP, tiiny.FORMER), ("Tiiny People", ("Terrarium",)))
        self.fake.counted = {"Tiiny People": [300, 40, 5], "Some Other App": [9000, 900, 90]}
        before = len(self.fake.requests)
        self.assertEqual(dev.counted(), {"today": {"read": 300, "written": 40, "requests": 5}, "ever": 340, "former": 0})
        self.assertEqual(len(self.fake.requests) - before, 2)             # a device that never saw the old name is not asked about it
        self.fake.counted["Terrarium"] = [100, 20, 3]
        self.assertEqual(dev.counted(), {"today": {"read": 400, "written": 60, "requests": 8}, "ever": 460, "former": 120})

    def test_a_town_of_the_old_name_is_another_app(self):
        self.fake.busy = ["Terrarium"]                                     # an older version still running a town on the same Tiiny
        self.assertEqual(self.sched.device.others_busy(), ["Terrarium"])
        self.fake.busy = ["Tiiny People"]
        self.assertEqual(self.sched.device.others_busy(), [])


class Looking(WithThoughts):
    def test_a_look_at_the_device(self):
        town = self.town()
        self.sched.meter = town.record.note
        for _ in range(2):
            town.turn()
        self.clock.t += 10
        self.sched.ours = {CHAT}
        self.fake.busy = ["Some Other App"]
        look = self.sched.overview()
        self.assertTrue(look["reachable"])
        self.assertEqual([(m["id"], m["role"], m["ours"], m["share"]) for m in look["models"]],
                         [(DECISION, "decision", False, 17.0), (CHAT, "chat", True, 28.0), (EMBED, "embedding", False, 1.0)])
        self.assertEqual((look["used"], look["memory"][1]), (46.0, 47.9))
        self.assertEqual(look["busy"], [{"app": "Some Other App", "model": CHAT, "what": "chat"}])
        self.assertEqual((look["device"]["name"], look["device"]["os"]), ("Stand-in Tiiny", "0.0.0"))
        # a Tiiny since the update of late November 2026 no longer says its name and its version in that answer:
        # the name is asked of its account service, the version of its update service (which wants the key)
        self.fake.newer, self.fake.system = True, "0.1.60"
        self.assertEqual(self.sched.device.info()["device_model_name"], "Test")
        self.assertEqual((self.sched.device.info()["device_name"], self.sched.device.info()["tiiny_os"]), ("Stand-in Tiiny", "0.1.60"))
        asked = self.fake.asked("/api/v2/device")
        self.assertTrue(asked and all(r["host"] == tiiny.UPDATES and r["auth"] for r in asked), asked[:1])
        named = [r for r in self.fake.asked("/api/v1/connect") if (r["body"] or {}).get("auth_key")]
        self.assertTrue(named and all(r["host"] == tiiny.AUTH and not r["auth"] for r in named), named[:1])     # (the account service is told the key in the question, not in a header)
        self.fake.newer = False
        chats = len(self.fake.asked("/v1/chat/completions"))
        self.assertEqual((look["count"]["today"]["requests"], look["count"]["today"]["read"]), (chats, chats * 300))
        self.assertEqual([m["id"] for m in look["fits"]["chat"]], ["Other/Big-Model", "Other/Small-Chat", CHAT])
        self.assertEqual([m["id"] for m in look["fits"]["decision"]], [DECISION])
        before = len(self.fake.requests)
        self.assertIs(self.sched.overview(), look)                        # asked again at once: the same look, no new request
        self.assertEqual(len(self.fake.requests), before)
        # one read that fails isn't a Tiiny that is gone: the last good look stands for a few seconds, then it is said
        real, self.clock.t = self.sched.device.npu, self.clock.t + 5

        def broken():
            raise tiiny.Unavailable("The Tiiny isn't answering (TimeoutError). Is it switched on?", "off")
        self.sched.device.npu = broken
        self.assertIs(self.sched.overview(), look)
        self.clock.t += self.sched.STALE + 1
        gone = self.sched.overview()
        self.assertEqual((gone["reachable"], gone["kind"]), (False, "off"))
        self.sched.device.npu = real
        self.clock.t += 10
        self.assertTrue(self.sched.overview()["reachable"])
        # a locked device: said in words at once, nothing raised
        self.clock.t += 10
        self.fake.locked = True
        gone = self.sched.overview()
        self.assertEqual((gone["reachable"], gone["kind"]), (False, "locked"))
        self.assertIn("locked", gone["why"])

    def test_another_model_for_a_job(self):
        self.fake.running = []
        town = self.town()
        for _ in range(20):                                               # the town loads its three models, one after the other
            try:
                self.sched.ready()
                break
            except Exception:
                self.clock.t += 5
        self.assertEqual(sorted(self.fake.running), sorted([DECISION, CHAT, EMBED]))
        gave = self.sched.set_model("chat", "Other/Small-Chat")
        self.assertEqual(gave, [CHAT])                                    # it had loaded that one itself: given back
        self.assertNotIn(CHAT, self.fake.running)
        self.assertEqual(self.sched.model("chat"), "Other/Small-Chat")
        self.assertIn("Loading Small-Chat", str(self.why()))
        self.clock.t += 5
        self.sched.ready()
        self.assertIn("Other/Small-Chat", self.fake.running)
        self.assertEqual(self.sched.status()["models"]["chat"], "Other/Small-Chat")


class Served(WithThoughts):
    """With the page's server over the town."""

    def serve(self, town):
        live = server.Live(town, pace=0.01, sched=self.sched, thoughts=self.thoughts)
        httpd = server.serve(live, 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        self.port = httpd.server_address[1]
        return live

    def call(self, path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method="POST" if body is not None else "GET",
                                     data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read() or b"{}")

    def sound(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=10) as r:
            return r.status, r.headers["Content-Type"], r.read()


class Asked(Served):
    """The same, as the page asks for it."""

    def test_the_tiiny_tab_and_the_settings(self):
        town = self.town()
        self.sched.meter = town.record.note
        day = time.localtime()[:3]
        for _ in range(3):
            town.turn()
        self.clock.t += 10
        live = self.serve(town)
        status, got = self.call("/api/tiiny")
        self.assertEqual((status, got["minds"]), (200, "tiiny"))
        self.assertEqual({m["role"] for m in got["look"]["models"]}, {"decision", "chat", "embedding"})
        self.assertEqual(got["used"], town.record.used())
        if time.localtime()[:3] == day:
            self.assertEqual(got["today"], got["used"])                   # it all happened today
        else:                                                             # unless midnight came in between: then today holds no more than all
            count = lambda rows: {(r["role"], r["purpose"]): r["n"] for r in rows}
            self.assertTrue(all(n <= count(got["used"]).get(k, 0) for k, n in count(got["today"]).items()))
        self.assertEqual((len(got["hours"]), len(got["recent"])), (24, min(40, sum(r["n"] for r in got["used"]))))       # the latest forty, or all there were
        self.assertEqual(got["status"]["thoughts"]["doing"], None)
        n = got["recent"][0]["n"]
        self.assertEqual(self.call(f"/api/ask?n={n}")[1]["n"], n)
        bid = sorted(town.state["bots"])[0]
        self.assertIn("do next?", self.call(f"/api/ask?bot={bid}&purpose=choice,which&tick={town.state['tick']}")[1]["prompt"])
        self.assertEqual(self.call("/api/ask?bot=b999&tick=5")[1], {})
        # the hour's budget, within what a viewer may set, and kept with the world
        self.assertEqual(self.call("/api/settings", {"budget": 15000})[1], {"budget": 15000, "ok": True})
        self.assertEqual((self.sched.budget, town.record.setting("budget")), (15000, 15000))
        self.assertEqual(self.call("/api/settings", {"budget": 5})[1]["budget"], server.BUDGETS[0])
        self.assertEqual(self.call("/api/settings", {"budget": True})[1], {"ok": True})
        # another chat model: only one the Tiiny has for that job
        self.assertEqual(self.call("/api/settings", {"models": {"chat": "No/Such-Model"}})[0], 400)
        self.assertEqual(self.call("/api/settings", {"models": {"chat": DECISION}})[0], 400)
        self.assertEqual(self.call("/api/settings", {"models": {"voice": CHAT}})[0], 400)
        status, got = self.call("/api/settings", {"models": {"chat": "Other/Small-Chat"}})
        self.assertEqual((status, got["models"]), (200, {"chat": "Other/Small-Chat"}))
        self.assertEqual((self.sched.model("chat"), town.record.setting("models")), ("Other/Small-Chat", {"chat": "Other/Small-Chat"}))


    def test_voices_from_the_page(self):
        from tests.fake_tiiny import VOICE, spoken
        town = self.town()
        live = self.serve(town)
        self.assertEqual(self.call("/api/world")[1]["voices"], False)
        status, got = self.call("/api/settings", {"voices": True})
        self.assertEqual((status, got["voices"]), (200, True))
        self.assertEqual((self.call("/api/world")[1]["voices"], town.record.setting("voices"), "voice" in self.sched.roles), (True, True, True))
        self.assertFalse(self.thoughts.hear())                                # nobody has said they are listening
        self.assertEqual(self.call("/api/listening", {"on": True})[0], 200)
        self.assertTrue(self.thoughts.hear())
        self.thoughts.voices["b1-7"] = spoken("Good morning to you")
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/voice?key=b1-7", timeout=5) as r:
            self.assertEqual((r.status, r.headers["Content-Type"], r.read()[:4]), (200, "audio/wav", b"RIFF"))
        self.assertEqual(self.call("/api/voice?key=gone")[0], 404)
        self.call("/api/listening", {"on": False})
        self.assertFalse(self.thoughts.hear())
        self.assertEqual(self.call("/api/settings", {"voices": False})[1]["voices"], False)
        self.assertEqual((town.record.setting("voices"), "voice" in self.sched.roles), (False, False))


class Voices(Served):
    """Speaking aloud: an extra job for a voice model that the town can do without. However the voices are made,
    an inhabitant keeps the one it has."""

    def ready(self, want="voice"):
        for _ in range(16):
            self.clock.t += 5
            try:
                self.sched.ready()
            except tiiny.Unavailable:
                continue
            if want in self.sched.have:
                return
        self.fail(f"{want} never became ready: {self.sched.lacks}")

    def how(self, town, bid, stage=None):
        from town import bots as botlib
        bot = town.state["bots"][bid]
        return society.voice_how(bot, stage or botlib.stage(bot, town.state["tick"], RULES), self.thoughts.takes.get(bid, 0))

    def test_everyone_has_a_voice_of_its_own_and_keeps_it(self):
        from tests.fake_tiiny import NAMED, NAMES, tone, voice_hz
        town = self.town()
        s, t = town.state, self.thoughts
        self.assertEqual(self.sched.status()["voices"], "")
        self.assertEqual(self.sched.voices(True), [])
        self.assertEqual(self.sched.model("voice"), NAMED)                          # the one with voices of its own: quickest, and each voice stays what it is
        self.ready()
        self.assertEqual((self.sched.status()["voices"], NAMED in self.sched.ours), ("named", True))
        ids = sorted(s["bots"])
        mine = {b: t.voice(b, self.how(town, b)) for b in ids}
        self.assertEqual({v["kind"] for v in mine.values()}, {"named"})
        self.assertEqual(sorted(v["name"] for v in mine.values()), sorted(NAMES))   # ten inhabitants, ten voices: nobody shares one
        for b in ids:                                                               # a woman's voice for a she, a man's for a he
            self.assertEqual(mine[b]["name"][0], "F" if s["bots"][b]["sex"] == "she" else "M", (b, mine[b]))
        self.assertTrue(all(v["rate"] in society.RATES for v in mine.values()))     # each played a little higher than the model's own
        again = society.Thoughts(self.sched, town.record, seed=9, sync=True)        # after a restart: the same voice, from the world's file
        self.addCleanup(again.stop)
        self.assertEqual({b: again.voice(b, self.how(town, b)) for b in ids}, mine)
        a = ids[0]
        sound = self.sched.speak("Good morning to you all!", mine[a], a)
        asked = self.fake.asked("/v1/audio/speech")[-1]["body"]
        self.assertEqual((asked["model"], asked["voice"], asked["app_id"], "instructions" in asked), (NAMED, mine[a]["name"], "Tiiny People", False))
        self.assertAlmostEqual(tone(sound) / voice_hz(mine[a]["name"]), mine[a]["rate"], places=2)         # that voice, played that much higher
        self.assertAlmostEqual(society.wav_seconds(sound) * mine[a]["rate"], 0.33 * 5, places=2)           # and as much faster
        # a child's voice is higher than the same voice grown up, an elder's lower
        child, old = t.voice(a, self.how(town, a, "child")), t.voice(a, self.how(town, a, "elder"))
        self.assertEqual((child["name"], old["name"]), (mine[a]["name"], mine[a]["name"]))
        self.assertTrue(child["rate"] > mine[a]["rate"] > old["rate"])
        # more inhabitants than voices: the same voice at another height, never the same pair twice
        for i in range(30):
            t.voice(f"x{i}", {"stage": "adult", "describe": "", "take": 0})
        pairs = list(town.record.voices(NAMED).values())
        self.assertEqual(len(pairs), len(set(pairs)))
        # another voice, if someone asks for it (a line it has just said keeps its sound; how it sounds is made anew)
        t.keep_voice(f"{a}-1", b"just said"); t.keep_voice(f"{a}@sample", b"how it sounded")
        t.another_voice(a)
        self.assertEqual((t.voices.get(f"{a}-1"), f"{a}@sample" in t.voices), (b"just said", False))
        new = t.voice(a, self.how(town, a))
        self.assertNotEqual((new["name"], new["rate"]), (mine[a]["name"], mine[a]["rate"]))
        self.assertEqual(new["name"][0], mine[a]["name"][0])                        # another one of hers, or of his
        for _ in range(6):                                                          # and so on through all five, never one of the others'
            t.another_voice(a)
            self.assertEqual(t.voice(a, self.how(town, a))["name"][0], mine[a]["name"][0])
        self.assertEqual(town.record.setting("voice_takes"), {a: 7})
        self.assertEqual(self.sched.voices(False), [NAMED])                         # switched off: the model is given back
        self.assertEqual(self.sched.status()["voices"], "")

    def test_lines_are_voiced_only_while_someone_listens(self):
        from tests.fake_tiiny import NAMED
        self.fake.lean = {"company": 500}
        town = self.town()
        s, t = town.state, self.thoughts
        self.sched.voices(True)
        self.ready()
        for _ in range(60):                                                         # nobody listens: they talk, and no sound is made
            town.turn()
            if self.events(town, "say"):
                break
        self.assertTrue(self.events(town, "say"))
        self.assertFalse(self.fake.asked("/v1/audio/speech"))
        self.assertFalse([e for e in self.events(town, "say") if e.get("voice")])
        t.hear, t.pace = (lambda: True), (lambda: 0.5)                              # now someone does
        n = len(self.events(town, "say"))
        for _ in range(200):
            town.turn()
            if [e for e in self.events(town, "say")[n:] if e.get("voice")]:
                break
        line = [e for e in self.events(town, "say")[n:] if e.get("voice")][0]
        sound = t.voices[line["voice"]]
        secs = society.wav_seconds(sound)
        self.assertEqual(sound[:4], b"RIFF")
        self.assertEqual(line["hold"], max(engine.line_time(line["text"]), min(40, int(secs / 0.5) + 2)))       # the talk lasts as long as the line sounds
        self.assertEqual(self.fake.asked("/v1/audio/speech")[0]["body"]["voice"], town.record.voice(line["bot"], NAMED)["name"])
        frame = server.frame(town.record.state_at(line["t"] + 1), RULES)
        self.assertEqual(next(b for b in frame["bots"] if b["id"] == line["bot"])["voice"], line["voice"])
        self.assertEqual(engine.digest(town.record.latest()), engine.digest(s))                                    # the past with voices in it replays as it was

    def test_nobody_talks_over_anybody(self):
        import time
        town = self.town()
        t = self.thoughts
        self.sched.voices(True)
        self.ready()
        t.hear, t.pace = (lambda: True), (lambda: 0.5)
        how = lambda b: self.how(town, b)
        said = lambda who, text, to: t._voiced(who, text, how(who), to)
        self.assertTrue(said("b1", "Good morning, neighbour!", "b2").get("voice"))
        self.assertTrue(said("b2", "And to you.", "b1").get("voice"))                         # the answer: the same talk
        self.assertEqual(said("b3", "Have you seen my axe?", "b4"), {})                       # another talk meanwhile: shown as words, not spoken
        self.assertEqual(said("b5", "Hear me, all of you!", "all"), {})
        self.assertEqual(t.unspoken, 2)
        t.watched = lambda: "b4"                                                              # whoever is followed takes the word from anyone
        self.assertTrue(said("b3", "Have you seen my axe?", "b4").get("voice"))
        self.assertEqual(said("b1", "Fine weather.", "b2"), {})                               # (and the first talk is the one that waits now)
        t.watched = lambda: ""
        self.assertGreater(t.floor[2] - time.monotonic(), t.FLOOR - 1)                        # the word is kept while the line sounds, and while its answer is written
        t.floor = (t.floor[0], t.floor[1], time.monotonic() - 1)                              # that time is over
        self.assertTrue(said("b5", "Hear me, all of you!", "all").get("voice"))
        self.assertTrue(said("b6", "We hear you.", "all").get("voice"))                       # a gathering: one after the other, each of them heard
        self.assertEqual(said("b1", "Fine weather.", "b2"), {})
        self.assertEqual(len(self.fake.asked("/v1/audio/speech")), 5)                         # and no sound was made for a line that got no voice

    def test_a_voice_made_once_and_spoken_from_ever_after(self):
        from tests.fake_tiiny import NAMED, VOICE, CLONE, tone, voice_hz
        self.fake.models = [m for m in self.fake.models if m["id"] != NAMED]        # a Tiiny with a model that makes voices from descriptions, and one that copies a voice
        town = self.town()
        s, t = town.state, self.thoughts
        self.sched.voices(True)
        self.assertEqual((self.sched.model("voice"), self.sched.copier()), (VOICE, CLONE))
        self.ready("copier")
        self.assertTrue({VOICE, CLONE} <= set(self.fake.running))                   # both loaded by the town, beside its three
        self.assertEqual(self.sched.status()["voices"], "copied")
        self.assertEqual({m["id"]: m["role"] for m in self.sched.overview()["models"] if m["id"] in (VOICE, CLONE)}, {VOICE: "voice", CLONE: "copier"})     # the page can say what each is there for
        a, b = sorted(s["bots"])[:2]
        va = t.voice(a, self.how(town, a))
        made = self.fake.asked("/v1/audio/speech")
        self.assertEqual([(r["body"]["model"], r["body"]["input"], r["body"]["instructions"]) for r in made], [(VOICE, society.SAMPLE, self.how(town, a)["describe"])])
        self.assertEqual((va["kind"], va["said"], va["wav"][:4]), ("copied", society.SAMPLE, b"RIFF"))
        first, second = self.sched.speak("Good morning.", va, a), self.sched.speak("I have been by the water all day long.", t.voice(a, self.how(town, a)), a)
        asked = self.fake.asked("/v1/audio/speech")
        self.assertEqual(len(asked), 3)                                             # the sample once; then a line, and another, from it
        self.assertEqual([(r["body"]["model"], r["body"]["ref_text"], "instructions" in r["body"]) for r in asked[1:]], [(CLONE, society.SAMPLE, False)] * 2)
        self.assertTrue(all(abs(tone(x) - voice_hz(self.how(town, a)["describe"])) < 2 for x in (va["wav"], first, second)))     # one voice, whatever it says (counted from the sound: to a hum or two)
        vb = t.voice(b, self.how(town, b))
        self.assertNotEqual(round(tone(vb["wav"])), round(tone(va["wav"])))         # and someone else's is another
        again = society.Thoughts(self.sched, town.record, seed=9, sync=True)        # kept in the world's file: no new sample after a restart
        self.addCleanup(again.stop)
        n = len(self.fake.asked("/v1/audio/speech"))
        self.assertEqual(again.voice(a, self.how(town, a))["wav"], va["wav"])
        self.assertEqual(len(self.fake.asked("/v1/audio/speech")), n)
        old = t.voice(a, self.how(town, a, "elder"))                                # grown old: its voice is made anew, once
        self.assertNotEqual(old["wav"], va["wav"])
        self.assertEqual(t.voice(a, self.how(town, a, "elder"))["wav"], old["wav"])
        self.assertEqual(sorted(self.sched.voices(False)), sorted([VOICE, CLONE]))  # switched off: both are given back
        self.assertFalse({VOICE, CLONE} & set(self.fake.running))

    def test_described_anew_where_nothing_can_keep_a_voice(self):
        from tests.fake_tiiny import NAMED, VOICE, CLONE
        self.fake.models = [m for m in self.fake.models if m["id"] not in (NAMED, CLONE)]      # only a model that makes a voice from a description
        town = self.town()
        self.sched.voices(True)
        self.ready()
        self.assertEqual((self.sched.status()["voices"], self.sched.copier()), ("described", ""))
        a = sorted(town.state["bots"])[0]
        v = self.thoughts.voice(a, self.how(town, a))
        self.assertEqual(v, {"kind": "described", "describe": self.how(town, a)["describe"]})
        self.assertTrue(v["describe"].startswith("The voice of a"))
        self.sched.speak("Good morning.", v, a)
        self.assertEqual(self.fake.asked("/v1/audio/speech")[0]["body"]["instructions"], v["describe"])
        self.assertIsNone(town.record.voice(a, VOICE))                              # nothing to keep: every line is made anew
        self.assertNotEqual(society.voice_of(town.state["bots"][a], "adult"), society.voice_of(town.state["bots"][a], "adult", take=1))

    def test_one_voice_for_all_played_higher_or_lower(self):
        from tests.fake_tiiny import tone
        self.fake.models = [m for m in self.fake.models if m.get("type") != "Text-to-Speech"] + [{"id": "Other/Plain-Voice", "type": "Text-to-Speech", "npu_usage": 0}]
        town = self.town()
        self.sched.voices(True)
        self.ready()
        self.assertEqual(self.sched.status()["voices"], "one")
        a, b = sorted(town.state["bots"])[:2]
        va = self.thoughts.voice(a, self.how(town, a))
        sound = self.sched.speak("Good morning!", va, a)
        self.assertEqual((va["kind"], sound[:4]), ("one", b"RIFF"))
        body = self.fake.asked("/v1/audio/speech")[0]["body"]
        self.assertTrue("instructions" not in body and "voice" not in body)        # a description or a name means nothing to it
        rates = {self.thoughts.voice(x, self.how(town, x))["rate"] for x in sorted(town.state["bots"])}
        self.assertGreater(len(rates), 2)                                           # told apart by how high they are played

    def test_a_town_never_waits_for_its_voice(self):
        self.fake.models = [m for m in self.fake.models if m.get("type") != "Text-to-Speech"]    # a Tiiny without any voice model
        town = self.town()
        self.sched.voices(True)
        self.clock.t += 5
        self.sched.ready()                                                          # no voice to be had: the town is ready all the same
        self.assertEqual(self.sched.status()["voices"], "none")
        self.thoughts.hear = lambda: True
        self.assertEqual(self.thoughts._voiced("b1", "Good morning!", {"stage": "adult", "describe": "x", "take": 0}), {})
        with self.assertRaises(Exception):
            self.sched.speak("Good morning!")
        town.turn()

    def test_a_voice_model_that_is_not_loaded_is_never_asked(self):
        from tests.fake_tiiny import NAMED
        for m in self.fake.models:                                                  # the Tiiny is full: no room for the voice beside the town's three
            if m["id"] == NAMED:
                m["npu_usage"] = 80
        town = self.town()
        self.sched.voices(True)
        for _ in range(4):
            self.clock.t += 5
            self.sched.ready()                                                      # ready all the same
        st = self.sched.status()
        self.assertEqual((st["voices"], st["voice_ready"]), ("named", False))
        self.assertIn("No room on the Tiiny", st["voice_why"])                      # and the page can say why nobody is heard
        self.assertNotIn(NAMED, self.fake.running)
        self.thoughts.hear = lambda: True
        self.assertEqual(self.thoughts._voiced("b1", "Good morning!", {"stage": "adult", "describe": "x", "take": 0}), {})
        with self.assertRaises(tiiny.Unavailable):
            self.sched.speak("Good morning!")
        self.assertFalse(self.fake.asked("/v1/audio/speech"))                       # nothing was sent to a model that isn't there

    def test_the_past_is_spoken_and_a_voice_is_heard_when_asked_for(self):
        from tests.fake_tiiny import NAMED, tone
        self.fake.lean = {"company": 500}
        town = self.town()
        for _ in range(80):
            town.turn()
            if self.events(town, "say"):
                break
        line = self.events(town, "say")[0]
        for _ in range(5):
            town.turn()
        live = self.serve(town)
        url = f"/api/voice?bot={line['bot']}&t={line['t']}"
        status, got = self.call(url)
        self.assertEqual(status, 503)                                               # voices are off: said so, and nothing is asked of the Tiiny
        self.assertIn("switched off", got["error"])
        self.sched.voices(True)
        self.ready()
        first = self.sound(url)
        self.assertEqual((first[0], first[1], first[2][:4]), (200, "audio/wav", b"RIFF"))
        asked = self.fake.asked("/v1/audio/speech")
        mine = town.record.voice(line["bot"], NAMED)
        self.assertEqual((asked[0]["body"]["input"], asked[0]["body"]["voice"]), (line["text"], mine["name"]))       # the line as it was, in its speaker's voice
        self.assertEqual(self.sound(url), first)
        self.assertEqual(len(self.fake.asked("/v1/audio/speech")), 1)               # heard again: kept, not made again
        self.assertEqual(self.call(f"/api/voice?bot={line['bot']}&t={line['t'] + 3}")[0], 404)       # nothing was said then
        self.assertEqual(self.call("/api/voice?bot=nobody&t=5")[0], 404)
        # how someone sounds, without waiting for it to say something; and another voice for it
        heard = self.sound(f"/api/voice?bot={line['bot']}&sample=1")
        self.assertEqual((heard[0], self.fake.asked("/v1/audio/speech")[-1]["body"]["input"]), (200, society.SAMPLE))
        self.assertAlmostEqual(tone(heard[2]) / tone(first[2]), 1.0, places=2)      # the same voice as the line
        self.assertEqual(self.call("/api/voice/new", {"bot": line["bot"]}), (200, {"ok": True}))
        other = self.sound(f"/api/voice?bot={line['bot']}&sample=1")
        self.assertNotAlmostEqual(tone(other[2]) / tone(heard[2]), 1.0, places=2)
        self.assertEqual(self.call("/api/voice/new", {"bot": "nobody"})[0], 404)


class OverHeads(Served):
    """What has just been thought, and what came of a talk, goes into the frames: the page shows it over heads, on the
    day it was had and whenever that day is looked at again. Read from the record; nothing of it changes the world."""

    def test_what_was_just_thought(self):
        m = server.Mind()
        m.take([{"t": 100, "k": "plan", "bot": "b1", "text": "Today I fetch stone."},
                {"t": 100, "k": "note", "bot": "b1", "kind": "reflection", "text": "I liked the rain today."},
                {"t": 101, "k": "note", "bot": "b1", "kind": "opinion:b2", "text": "Bo never helps.", "lean": -0.8, "sore": True},
                {"t": 102, "k": "note", "bot": "b2", "kind": "passing", "text": "The wood smells good."},
                {"t": 103, "k": "note", "bot": "b2", "kind": "story", "text": "It came when the town was young."},       # the chronicler's, nobody's thought
                {"t": 104, "k": "bond", "bot": "b1", "other": "b2", "by": -0.15, "quarrel": True, "why": "They fell out over the vote."},
                {"t": 105, "k": "bond", "bot": "b1", "other": "b2", "by": -0.08, "words": True, "why": ""},
                {"t": 106, "k": "bond", "bot": "b1", "other": "b2", "by": 0.01, "why": ""},                           # an ordinary talk that came to nothing in words: no ribbon
                {"t": 107, "k": "sway", "bot": "b2", "other": "b3", "by": -0.03, "why": "Someone spoke ill of it"}])
        had, came = m.at(110)
        self.assertEqual(had, {"b1": [[100, "plan", "Today I fetch stone.", "", None], [100, "evening", "I liked the rain today.", "", None], [101, "view", "Bo never helps.", "b2", -0.8]],
                               "b2": [[102, "passing", "The wood smells good.", "", None]]})
        self.assertEqual(came, [{"t": 104, "a": "b1", "b": "b2", "text": "They fell out over the vote.", "left": "quarrel"},
                                {"t": 105, "a": "b1", "b": "b2", "text": "They parted on bad terms.", "left": "words"}])
        self.assertEqual(m.at(100 + server.THOUGHTS + 1)[0], {"b1": [[101, "view", "Bo never helps.", "b2", -0.8]], "b2": [[102, "passing", "The wood smells good.", "", None]]})      # for a while only
        self.assertEqual(m.at(99), ({}, []))                                        # and not before it was had
        self.assertEqual(m.at(400), ({}, []))
        self.assertEqual((m.view("b1", "b2", 110), m.view("b1", "b2", 100), m.view("b2", "b1", 110)), ((101, "Bo never helps.", -0.8), None, None))
        m.take([{"t": 300, "k": "note", "bot": "b1", "kind": "opinion:b2", "text": "Bo is not so bad.", "lean": 0.4}])
        self.assertEqual((m.view("b1", "b2", 400)[1], m.view("b1", "b2", 299)[1]), ("Bo is not so bad.", "Bo never helps."))       # the latest it had come to by then

    def test_frames_carry_thoughts_views_and_what_came_of_a_talk(self):
        town = self.town()
        s = town.state
        a, b, c = sorted(s["bots"])[:3]
        A, B = s["bots"][a], s["bots"][b]
        for x in s["bots"].values():
            x.update(task=None, pos=[0, 0])
        A["pos"], B["pos"] = list(s["center"]), [s["center"][0] + 6, s["center"][1]]
        town.apply([{"bot": a, "note": f"{B['name']} never lifts a hand at the shelter.", "kind": f"opinion:{b}", "lean": -0.9}])      # what it has come to think, some time ago
        for _ in range(server.THOUGHTS + 5):
            town.apply([])
        first = s["tick"]
        town.apply([{"bot": a, "goal": "Today I fetch stone for the store."}, {"bot": c, "note": "The wood smells good when it is wet.", "kind": "passing"}])
        town.apply([{"bot": a, "note": "I liked the rain today.", "kind": "reflection"}, {"bot": a, "bond": c, "by": 0.1, "why": "They will pick berries together."}])
        frame = server.frame(s, RULES, mind=server.Mind.of(town.record, s["tick"], s["tick"]))
        mine = {x["id"]: x for x in frame["bots"]}
        self.assertEqual(mine[a]["mind"], [[first, "plan", "Today I fetch stone for the store.", "", None], [first + 1, "evening", "I liked the rain today.", "", None]])
        self.assertEqual(mine[c]["mind"], [[first, "passing", "The wood smells good when it is wet.", "", None]])
        self.assertNotIn("mind", mine[b])
        self.assertEqual(frame["came"], [{"t": first + 1, "a": a, "b": c, "text": "They will pick berries together.", "left": "closer"}])
        self.assertNotIn("mind", server.frame(s, RULES)["bots"][0])                 # (a frame made without them has none)
        # on its way to someone: what it makes of that one, and that it is sore; not once the two stand together
        self.assertNotIn("view", mine[a])
        engine.command(s, RULES, {"bot": a, "intent": f"talk:{b}"})
        self.assertTrue(A["task"]["path"])
        frame = server.frame(s, RULES, mind=server.Mind.of(town.record, s["tick"], s["tick"]))
        view = next(x for x in frame["bots"] if x["id"] == a)["view"]
        self.assertEqual(view, {"of": b, "text": f"{B['name']} never lifts a hand at the shelter.", "lean": -0.9, "sore": f"{botlib.pro(A)['he']} finds that {B['name']} never lifts a hand at the shelter"})
        A["task"]["path"] = []
        self.assertNotIn("view", next(x for x in server.frame(s, RULES, mind=server.Mind.of(town.record, s["tick"], s["tick"]))["bots"] if x["id"] == a))
        A["task"] = None
        # sore without a view of its own in words: the grudge alone
        engine._grudge(s, s["bots"][c], A, f"it had words with {A['name']}")
        s["bots"][c]["pos"] = [s["center"][0], s["center"][1] + 5]
        engine.command(s, RULES, {"bot": c, "intent": f"talk:{a}"})
        view = next(x for x in server.frame(s, RULES, mind=server.Mind.of(town.record, s["tick"], s["tick"]))["bots"] if x["id"] == c)["view"]
        self.assertEqual(view, {"of": a, "text": "", "lean": None, "sore": f"it had words with {A['name']}"})
        s["bots"][c]["task"] = None
        # the page gets them: now, for a moment of the past, and for a stretch of it played back
        for _ in range(3):
            town.apply([])
        live = self.serve(town)
        got = self.call("/api/frame")[1]
        self.assertEqual(next(x for x in got["bots"] if x["id"] == a)["mind"][0][:3], [first, "plan", "Today I fetch stone for the store."])       # a town that has just been opened knows what was thought a moment ago
        self.assertEqual(got["came"][0]["text"], "They will pick berries together.")
        then = self.call(f"/api/frame?t={first + 2}")[1]
        self.assertEqual([x[1] for x in next(x for x in then["bots"] if x["id"] == a)["mind"]], ["plan", "evening"])
        self.assertNotIn("mind", next(x for x in self.call(f"/api/frame?t={first - 1}")[1]["bots"] if x["id"] == a))       # before it was thought: nothing yet
        played = self.call(f"/api/frames?from={first - 1}&n=5&every=1")[1]["frames"]
        self.assertEqual([len(next(x for x in f["bots"] if x["id"] == a).get("mind", [])) for f in played], [0, 0, 1, 2, 2])
        self.assertEqual(["came" in f for f in played], [False, False, False, True, True])
        for _ in range(server.THOUGHTS + 2):
            town.apply([])
        live.mind.take(town.last_events)
        gone = self.call("/api/frame")[1]
        self.assertTrue(all("mind" not in x for x in gone["bots"]) and "came" not in gone)       # a while later the heads are clear again

    def test_the_page_says_whom_it_follows(self):
        town = self.town()
        live = self.serve(town)
        a = sorted(town.state["bots"])[0]
        self.assertEqual(self.thoughts.watched(), "")
        self.assertEqual(self.call("/api/watching", {"bot": a}), (200, {"ok": True}))
        self.assertEqual(self.thoughts.watched(), a)
        live.watched = (a, time.time() - 1)                                         # the page fell silent (closed, or hidden): nobody is followed any more
        self.assertEqual(self.thoughts.watched(), "")
        self.call("/api/watching", {"bot": a})
        self.call("/api/watching", {"bot": ""})
        self.assertEqual(self.thoughts.watched(), "")
        self.call("/api/watching", {"bot": "nobody"})
        self.assertEqual(self.thoughts.watched(), "")


if __name__ == "__main__":
    unittest.main()
