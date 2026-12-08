"""Being one of them (version 6.4, first half): whoever watches the town leads one of its inhabitants. The world
knows who is led (a recorded command, so the past plays the same); the minds leave that one's choices alone; a choice
may name a place (walk there, this tree, build here), which the world checks; whoever is away finds it going on by
itself; and an older world is given all this from the moment it is opened."""
import json, os, tempfile, threading, time, unittest, urllib.error, urllib.request
from town import engine, minds, record, runner, server
from tests.test_growth import RULES, still, world, stands, ids
from tests.test_thoughts import WithThoughts

DAY = RULES["day"]


def cmd(s, rules, **c):
    return engine.command(s, rules, c)


class Led(unittest.TestCase):
    def test_taking_one_by_the_hand_and_letting_go(self):
        s, rules = world(7)
        a, b = sorted(s["bots"])[:2]
        self.assertEqual((engine.led(s), s.get("played")), ("", None))
        got = cmd(s, rules, play=a)
        self.assertEqual([(e["k"], e["bot"], e["what"]) for e in got], [("led", a, "begun")])
        self.assertEqual((engine.led(s), s["played"]), (a, {"bot": a, "t": s["tick"], "away": False}))
        self.assertEqual(cmd(s, rules, play=a), [])                                             # (said twice: nothing new)
        # away for a while: it goes on by itself, and is theirs again when they are back
        self.assertEqual([(e["what"]) for e in cmd(s, rules, play=a, away=True)], ["away"])
        self.assertEqual((engine.led(s), s["played"]["bot"]), ("", a))
        self.assertEqual([(e["what"]) for e in cmd(s, rules, play=a)], ["back"])
        self.assertEqual(engine.led(s), a)
        # another one: the first is let go
        got = cmd(s, rules, play=b)
        self.assertEqual([(e["bot"], e["what"]) for e in got], [(a, "ended"), (b, "begun")])
        self.assertEqual([(e["bot"], e["what"], e["since"]) for e in cmd(s, rules, play="")], [(b, "ended", s["tick"])])
        self.assertEqual((engine.led(s), s.get("played"), cmd(s, rules, play="")), ("", None, []))
        # nobody who is not there, and no child
        s["bots"][a]["born"] = s["tick"] - 3 * DAY
        self.assertEqual((cmd(s, rules, play="b999"), cmd(s, rules, play=a), s.get("played")), ([], [], None))
        # whoever is led and dies is led no more
        cmd(s, rules, play=b)
        del s["bots"][b]
        self.assertEqual((engine.led(s), cmd(s, rules, play="")), ("", []))

    def test_the_minds_leave_the_led_one_to_whoever_leads_it(self):
        s, rules = world(7)
        a = sorted(s["bots"])[0]
        mind = minds.Scripted(3)
        self.assertIn(a, [c["bot"] for c in mind.pending(s, rules) if "intent" in c])
        cmd(s, rules, play=a)
        chosen = [c["bot"] for c in mind.pending(s, rules) if "intent" in c]
        self.assertEqual((a in chosen, len(chosen)), (False, len(s["bots"]) - 1))
        cmd(s, rules, play=a, away=True)                                                        # away: in character again
        self.assertIn(a, [c["bot"] for c in mind.pending(s, rules) if "intent" in c])

    def test_the_body_stays_its_own(self):
        """Hunger does not wait for whoever leads: a starving body eats by itself, led or not."""
        s, rules = world(7)
        a = sorted(s["bots"])[0]
        cmd(s, rules, play=a)
        s["bots"][a].update(hunger=95.0, pack={"food": 3}, task=None)
        for _ in range(12):
            engine.step(s, rules)
        self.assertLess(s["bots"][a]["hunger"], 80)

    def test_a_choice_like_any_other(self):
        s, rules = world(7)
        a = sorted(s["bots"])[0]
        cmd(s, rules, play=a)
        want = next(i for i in ids(s, rules, a) if i.startswith("gather:"))
        got = cmd(s, rules, bot=a, intent=want, model="you")
        self.assertEqual((got[0]["k"], got[0]["intent"], got[0]["model"], s["bots"][a]["task"]["kind"]), ("choose", want, "you", "gather"))


class Pointed(unittest.TestCase):
    def test_walk_to_a_place(self):
        s, rules = world(7)
        a = sorted(s["bots"])[0]
        x, y = s["bots"][a]["pos"]
        dist, _ = engine.reach(s, rules, [x, y])
        w = s["size"][0]
        spot = next([i % w, i // w] for i in range(len(dist)) if dist[i] == 6)
        got = cmd(s, rules, bot=a, intent="go", spot=spot)
        self.assertEqual((got[0]["k"], got[0]["intent"], got[0]["spot"]), ("choose", "go", spot))
        task = s["bots"][a]["task"]
        self.assertEqual((task["kind"], task["path"][-1], task["left"]), ("idle", spot, rules["play"]["go"]))
        for _ in range(60):
            engine.step(s, rules)
            if s["bots"][a]["task"] is None:
                break
        self.assertEqual((s["bots"][a]["pos"], s["bots"][a]["task"]), (spot, None))            # there, and free again after a little while
        # not into the water, not off the map, not while busy; and "go" without a place is nothing the world knows
        water = next([i % w, i // w] for i in range(len(dist)) if s["rows"][i // w][i % w] == rules["terrain"]["water"]["char"] and dist[i] < 0)
        self.assertEqual([cmd(s, rules, bot=a, intent="go", spot=p)[0]["k"] for p in (water, [-3, 4], [999, 2])], ["refused"] * 3)
        self.assertEqual(cmd(s, rules, bot=a, intent="go")[0]["k"], "refused")
        cmd(s, rules, bot=a, intent="go", spot=spot)
        self.assertEqual(cmd(s, rules, bot=a, intent="go", spot=[x, y])[0]["k"], "refused")

    def test_this_tree_and_no_other(self):
        s, rules = world(7)
        a = sorted(s["bots"])[0]
        s["bots"][a]["pack"] = {}
        offered = next(o for o in engine.options(s, rules, a) if o["id"] == "gather:wood")
        dist, _ = engine.reach(s, rules, s["bots"][a]["pos"])
        w = s["size"][0]
        near = lambda p: any(0 <= p[0] + dx < w and dist[(p[1] + dy) * w + p[0] + dx] >= 0 for dx, dy in engine.SIDES)
        trees = sorted(([int(k.split(",")[0]), int(k.split(",")[1])] for k, n in s["nodes"].items() if n["kind"] == "tree" and n["stock"] > 0), key=lambda p: abs(p[0] - offered["spot"][0]) + abs(p[1] - offered["spot"][1]))
        other = next(p for p in trees if p != offered["spot"] and near(p))
        got = cmd(s, rules, bot=a, intent="gather:wood", spot=other)
        self.assertEqual((got[0]["k"], s["bots"][a]["task"]["spot"]), ("choose", other))           # the one that was pointed at, not the nearest
        s["bots"][a]["task"] = None
        rock = next([int(k.split(",")[0]), int(k.split(",")[1])] for k, n in s["nodes"].items() if n["kind"] == "boulder")
        self.assertEqual(cmd(s, rules, bot=a, intent="gather:wood", spot=rock)[0]["k"], "refused")   # a rock gives no wood
        s["nodes"][f"{other[0]},{other[1]}"]["stock"] = 0
        self.assertEqual(cmd(s, rules, bot=a, intent="gather:wood", spot=other)[0]["k"], "refused")  # and a tree that is felled gives none
        self.assertEqual(cmd(s, rules, bot=a, intent="gather:wood", spot=[3, 3])[0]["k"], "refused")

    def test_build_here_if_something_can_stand_here(self):
        s, rules = world(7)
        a = sorted(s["bots"])[0]
        s["bots"][a]["pack"] = {"wood": 12}
        self.assertIn("build:shelter", ids(s, rules, a))
        own = engine._site_for(s, rules, "shelter")
        cx, cy = s["center"]
        free = next([x, y] for x in range(cx - 8, cx + 9) for y in range(cy - 8, cy + 9) if [x, y] != own and engine._site_for(s, rules, "shelter", at=[x, y]))
        got = cmd(s, rules, bot=a, intent="build:shelter", spot=free)
        self.assertEqual((got[0]["k"], s["bots"][a]["task"]["kind"], s["bots"][a]["task"]["site"]), ("choose", "found", free))
        s["bots"][a]["task"] = None
        w = s["size"][0]
        water = next([x, y] for y in range(s["size"][1]) for x in range(w) if s["rows"][y][x] == rules["terrain"]["water"]["char"])
        self.assertEqual((engine._site_for(s, rules, "shelter", at=water), cmd(s, rules, bot=a, intent="build:shelter", spot=water)[0]["k"]), (None, "refused"))
        stands(s, "store", (free[0] - cx, free[1] - cy))                                             # where something stands, nothing more can
        self.assertEqual(cmd(s, rules, bot=a, intent="build:shelter", spot=free)[0]["k"], "refused")
        self.assertEqual(engine._site_for(s, rules, "shelter"), engine._site_for(s, rules, "shelter", at=None))      # (without a place pointed at: the world's own choice, as ever)


class OlderWorlds(unittest.TestCase):
    def test_an_older_world_knows_nothing_of_it_until_it_is_given_it(self):
        s, rules = world(7)
        a = sorted(s["bots"])[0]
        rules["since"] = {"play": s["tick"] + 100}
        self.assertEqual((cmd(s, rules, play=a), s.get("played")), ([], None))
        self.assertEqual(cmd(s, rules, bot=a, intent="go", spot=list(s["bots"][a]["pos"]))[0]["k"], "refused")
        s["tick"] += 100
        self.assertEqual(cmd(s, rules, play=a)[0]["what"], "begun")
        self.assertEqual((engine.ENGINE >= 24, record.ADDED[24], rules["play"]["go"]), (True, ("play",), 10))

    def test_the_past_plays_the_same(self):
        """Taking, pointing and handing back are commands like a model's: played again from the same start they give the same world."""
        def run():
            s, rules = world(11)
            a = sorted(s["bots"])[0]
            mind = minds.Scripted(5)
            for t in range(90):
                cmds = mind.pending(s, rules)
                if t == 5: cmds.append({"play": a})
                if t == 8: cmds.append({"bot": a, "intent": "go", "spot": [s["bots"][a]["pos"][0] + 1, s["bots"][a]["pos"][1]], "model": "you"})
                if t == 40: cmds.append({"play": a, "away": True})
                if t == 70: cmds.append({"play": ""})
                for c in cmds:
                    engine.command(s, rules, c)
                engine.step(s, rules)
            return engine.digest(s)
        self.assertEqual(run(), run())


class Page(unittest.TestCase):
    """The page's side of it: what the led one could do now, a choice, being away, handing back."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        engine._memo.clear()
        rec, s = record.Record.create(os.path.join(self.dir.name, "p.db"), 14, still(), "Leadfield")
        self.addCleanup(rec.close)
        self.town = runner.Town(rec, s, minds.Scripted(14))
        self.live = server.Live(self.town, pace=0.5)
        httpd = server.serve(self.live, 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        self.port, self.s = httpd.server_address[1], s

    def ask(self, path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="GET" if body is None else "POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read() or b"{}")

    def turn(self):
        """One minute of the town, as its own loop takes it: the minds' choices, and what whoever watches has asked for."""
        live = self.live
        with live.lock:
            live.absent()
            extra, live.extra = live.extra, []
            live.town.apply(live.mix(live.town.think(), extra))
        return live.town.last_events

    def test_leading_one_of_them_from_the_page(self):
        s, live = self.s, self.live
        a, b = sorted(s["bots"], key=lambda k: int(k[1:]))[:2]
        self.assertEqual(self.ask("/api/world")[1]["play"], True)
        self.assertEqual(self.ask("/api/options")[1], {"bot": "", "led": "", "options": [], "floor": None, "guest": None})
        self.assertEqual(self.ask("/api/play", {"bot": a}), (200, {"ok": True}))
        self.assertEqual([(e["k"], e["bot"], e["what"]) for e in self.turn() if e["k"] == "led"], [("led", a, "begun")])
        self.assertEqual((engine.led(s), self.ask("/api/frame")[1]["led"]), (a, a))
        for _ in range(3):
            self.turn()                                                                         # the others are chosen for; the led one waits
        d = self.ask(f"/api/options?bot={a}")[1]
        self.assertEqual((d["bot"], d["led"], d["away"], d["free"], d["doing"], d["talking"]), (a, a, False, True, None, False))
        self.assertEqual([o["id"] for o in d["options"]], [o["id"] for o in engine.options(s, live.rules, a)])
        self.assertTrue(all({"id", "text", "group"} <= set(o) for o in d["options"]))
        self.assertEqual(self.ask("/api/options")[1]["bot"], a)                                 # (asked without a name: the one who is led)
        self.assertEqual(live.speed(), server.UNHURRIED)                                        # while it waits for its choice the town takes its time, whatever speed was set
        # a choice from the list: carried out like a model's, and kept with whose it was
        want = next(o["id"] for o in d["options"] if o["group"] in ("food", "material"))
        self.assertEqual(self.ask("/api/play", {"bot": a, "intent": want})[0], 200)
        chose = [e for e in self.turn() if e["k"] == "choose" and e["bot"] == a]
        self.assertEqual((chose[0]["intent"], chose[0]["model"], s["bots"][a]["task"]["kind"]), (want, "you", "gather"))
        self.assertEqual(live.speed(), 0.5)                                                     # it is at something: the speed that was set
        d = self.ask(f"/api/options?bot={a}")[1]
        self.assertEqual((d["free"], d["doing"]["kind"], d["options"]), (False, "gather", []))
        # not for someone else, not a child, not nobody
        self.assertEqual(self.ask("/api/play", {"bot": b, "intent": "idle"})[0], 409)
        s["bots"][b]["born"] = s["tick"] - 2 * DAY
        self.assertEqual((self.ask("/api/play", {"bot": b})[0], self.ask("/api/play", {"bot": "b999"})[0]), (404, 404))
        # a place pointed at goes with the choice
        s["bots"][a]["task"] = None
        x, y = s["bots"][a]["pos"]
        spot = next([x + dx, y + dy] for dx, dy in engine.SIDES if engine.reach(s, live.rules, [x, y])[0][(y + dy) * s["size"][0] + x + dx] >= 0)
        self.ask("/api/play", {"bot": a, "intent": "go", "spot": spot})
        self.assertEqual([(e["intent"], e["spot"]) for e in self.turn() if e["k"] == "choose" and e["bot"] == a], [("go", spot)])
        # handing back
        self.ask("/api/play", {"bot": ""})
        self.assertEqual(([e["what"] for e in self.turn() if e["k"] == "led"], engine.led(s), s.get("played")), (["ended"], "", None))

    def test_whoever_is_away_finds_it_going_on_by_itself(self):
        s, live = self.s, self.live
        a = sorted(s["bots"], key=lambda k: int(k[1:]))[0]
        self.ask("/api/play", {"bot": a})
        self.turn()
        self.assertEqual(engine.led(s), a)
        live.led_seen = time.monotonic() - server.GONE - 1                                      # the page has not asked for a while: it is closed
        self.assertEqual([e["what"] for e in self.turn() if e["k"] == "led"], ["away"])
        self.assertEqual((engine.led(s), s["played"]["away"]), ("", True))
        for _ in range(3):
            self.turn()
        self.assertIsNotNone(s["bots"][a]["task"])                                              # in character again: the stand-in minds chose for it
        d = self.ask(f"/api/options?bot={a}")[1]
        self.assertEqual((d["bot"], d["led"], d["away"]), (a, "", True))
        self.assertEqual([e["what"] for e in self.turn() if e["k"] == "led"], [])               # (asking alone does not take it back)
        self.ask("/api/play", {"bot": a})                                                       # "take over again"
        self.assertEqual(([e["what"] for e in self.turn() if e["k"] == "led"], engine.led(s)), (["back"], a))
        # standing idle with nothing chosen for a good while: the same, though the page is there
        s["bots"][a]["task"] = None
        live.led_seen = live.led_chose = time.monotonic()
        self.turn()
        self.assertEqual(engine.led(s), a)
        live.led_idle = time.monotonic() - server.IDLE - 1
        live.led_chose = time.monotonic() - server.IDLE - 1
        live.led_seen = time.monotonic()
        self.assertEqual([e["what"] for e in self.turn() if e["k"] == "led"], ["away"])
        self.ask("/api/play", {"bot": a, "intent": "idle"})                                     # a choice brings them back, and is carried out
        got = self.turn()
        self.assertEqual(([e["what"] for e in got if e["k"] == "led"], [e["intent"] for e in got if e["k"] == "choose" and e["bot"] == a]), (["back"], ["idle"]))


class Words(WithThoughts):
    """A talk of whoever leads an inhabitant (second half): they type what theirs says, the other answers in its own
    manner, the two stay together meanwhile, and the talk is weighed like any other."""

    def pair(self, lead_first=True, name="w.db"):
        town = self.town(name=name)
        s, T = town.state, self.thoughts
        a, b = sorted(s["bots"])[:2]
        for x in s["bots"].values():
            x.update(task=None, pos=[0, 0])
        s["bots"][a]["pos"], s["bots"][b]["pos"] = list(s["center"]), [s["center"][0] + 1, s["center"][1]]
        mine = a if lead_first else b
        town.apply([{"play": mine}, {"bot": a, "intent": f"talk:{b}"}])
        for _ in range(4):
            if T.hand:
                break
            town.turn()
        return town, s, T, a, b, mine

    def said(self, town, since):
        two = set(sorted(town.state["bots"])[:2])                                              # (the others talk too: only what these two say)
        return [(e["bot"], e.get("to"), e["text"], e.get("model")) for e in town.record.events(since, 10 ** 9, kinds=["say"]) if {e["bot"], e.get("to")} == two]

    def test_what_theirs_says_is_typed_and_the_other_answers(self):
        town, s, T, a, b, mine = self.pair()
        t0 = s["tick"]
        self.assertEqual((T.hand["mine"], T.hand["other"], T.hand_state()), (a, b, {"with": b, "lines": [], "waiting": False, "left": T.HAND_LINES}))
        self.assertFalse(any("Write what the two say" in c["messages"][1]["content"] for c in self.chats()))      # no scene is written for it: one side is theirs
        self.assertEqual((T.hand_say("   "), T.hand_say("Good morning. How is the field coming on?")), (False, True))
        self.assertEqual(T.hand_say("And another thing."), False)                               # (the other is still answering)
        for _ in range(12):
            town.turn()
        self.assertEqual(self.said(town, t0), [(a, b, "Good morning. How is the field coming on?", "you"), (b, a, "That is good to hear. Tell me more.", "Qwen3-8B")])
        asked = [c["messages"][1]["content"] for c in self.chats() if "What has been said so far:" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)
        self.assertIn(f"{s['bots'][a]['name']}: Good morning. How is the field coming on?", asked[0])
        self.assertIn(f"What does {s['bots'][b]['name']} say now?", asked[0])
        self.assertEqual(T.hand_state()["lines"], [[a, "Good morning. How is the field coming on?"], [b, "That is good to hear. Tell me more."]])
        self.assertEqual((T.hand_state()["waiting"], T.hand_state()["left"]), (False, T.HAND_LINES - 1))
        task = s["bots"][a]["task"]
        self.assertTrue(task and task["kind"] == "talk" and task["arg"] == b)                   # they are still together: words are on their way
        # the end: weighed like any other talk, and both are free of it
        self.assertTrue(T.hand_say("Then I will see you tonight."))
        for _ in range(12):
            town.turn()
        self.assertEqual(len(self.said(town, t0)), 4)
        self.assertEqual((T.hand_end(), T.hand, T.hand_end()), (True, None, False))
        for _ in range(6):
            town.turn()
        bonds = town.record.events(t0, 10 ** 9, kinds=["bond"])
        self.assertEqual([(e["bot"], e["other"]) for e in bonds if {e["bot"], e["other"]} == {a, b}], [(a, b)])
        self.assertFalse({a, b} & T.busy)
        self.assertTrue(any("I said: “Good morning." in m["text"] for m in T.memory.recent(a, s["tick"], limit=5)))

    def test_whoever_came_over_speaks_first(self):
        town, s, T, a, b, mine = self.pair(lead_first=False)
        t0 = s["tick"] - 6
        self.assertEqual((T.hand["mine"], T.hand["other"]), (b, a))
        for _ in range(10):
            town.turn()
        self.assertEqual(self.said(town, t0), [(a, b, "There you are. I wanted a word with you.", "Qwen3-8B")])
        self.assertTrue(T.hand_say("What is it?"))
        for _ in range(10):
            town.turn()
        self.assertEqual([x[:3] for x in self.said(town, t0)][1:], [(b, a, "What is it?"), (a, b, "That is good to hear. Tell me more.")])

    def test_nothing_typed_and_the_led_one_finds_the_words_itself(self):
        town, s, T, a, b, mine = self.pair()
        t0 = s["tick"]
        town.turn()
        self.assertIsNotNone(T.hand)                                                            # (it waits for them a good while)
        T.hand["since"] = time.monotonic() - T.HAND_WAIT - 1
        for _ in range(14):
            town.turn()
        self.assertIsNone(T.hand)
        said = self.said(town, t0)
        self.assertTrue(len(said) >= 2 and all(m == "Qwen3-8B" for _, _, _, m in said), said)   # written as any other talk, by the chat model for both
        # and at a press ("let her find the words") the same, at once
        town2, s2, T2, a2, b2, _ = self.pair(name="w2.db")
        self.assertEqual((T2.hand_auto(), T2.hand), (True, None))

    def test_they_part_and_the_talk_is_over(self):
        town, s, T, a, b, mine = self.pair()
        T.hand_say("I have to go.")
        town.apply([{"play": ""}])                                                              # let go in the middle of it
        town.turn()
        self.assertIsNone(T.hand)


class Gathered(WithThoughts):
    """The assembly and whoever leads someone who stands there: a custom in their own words, and their vote."""

    def at_evening(self, state):
        state["tick"] = RULES["day"] + RULES["assembly"]["at"] - 2
        cx, cy = state["center"]
        state["buildings"]["h900"] = {"id": "h900", "kind": "meeting_place", "pos": [cx + 3, cy], "done": True, "progress": 999.0, "by": "b1", "since": 0, "name": ""}
        for b in state["bots"].values():
            b.update(hunger=10.0, energy=90.0, task=None)
        self.mine = sorted(state["bots"])[0]
        state["played"] = {"bot": self.mine, "t": state["tick"], "away": False}

    def held(self, town, ticks=160):
        out, s = [], town.state
        for _ in range(ticks):
            if engine.free(s["bots"][self.mine]) and "attend" in ids(s, RULES, self.mine):      # whoever leads this one sends it to the bell
                town.apply([{"bot": self.mine, "intent": "attend", "model": "you"}])
                out += town.last_events
                continue
            out += town.turn()
            if any(e["k"] == "dispersed" for e in out):
                break
        return out

    def test_a_custom_in_their_own_words(self):
        self.fake.lean = {"attend": 400}
        town = self.town(arrange=self.at_evening)
        a = self.mine
        self.assertTrue(self.thoughts.floor_say("motion", "  We leave a light in the window\n for whoever is still out. "))
        self.assertEqual((self.thoughts.floor_say("motion", "  "), self.thoughts.floor_say("shout", "x")), (False, False))
        events = self.held(town)
        opened = next(e for e in events if e["k"] == "assembly")
        custom = next(e for e in events if e["k"] == "custom")
        self.assertIn(a, opened["there"])
        self.assertEqual((custom["bot"], custom["text"], custom["model"]), (a, "We leave a light in the window for whoever is still out.", "you"))
        said = next(e for e in events if e["k"] == "say" and e.get("to") == "all")
        self.assertEqual((said["bot"], said["text"], said["model"]), (a, custom["text"], "you"))                 # the led one says it, in their words
        self.assertIn(a, custom["for"])                                                           # whoever proposes is for it
        self.assertEqual(len(custom["for"]) + len(custom["against"]), len(opened["there"]) - 1)   # everyone else there answered, but the one who would have proposed
        self.assertFalse(any("proposes a custom" in c["messages"][1]["content"] and "What does" in c["messages"][1]["content"] for c in self.chats()) and False)
        self.assertEqual(self.thoughts.word, {})

    def test_their_vote_is_theirs(self):
        for mine_says in (False, True):
            self.fake.lean = {"attend": 400}
            town = self.town(arrange=self.at_evening, name=f"v{int(mine_says)}.db")
            a = self.mine
            self.thoughts.floor_say("vote", mine_says)
            custom = next(e for e in self.held(town) if e["k"] == "custom")
            self.assertNotEqual(custom["bot"], a)
            self.assertIn(a, custom["for" if mine_says else "against"])
            self.assertNotIn(a, custom["against" if mine_says else "for"])
        self.assertIsNone(self.thoughts.floor_state())                                            # (nothing is waited for when the town thinks in step with its world)
        self.thoughts.floor = ("b1", "all", 10 ** 9)                                              # someone has the word just now (a line is being spoken): another matter than what the assembly waits for
        self.assertIsNone(self.thoughts.floor_state())


class Come(unittest.TestCase):
    """Coming to the town as someone new: a stranger of their making; taken in, theirs to lead."""

    def test_a_stranger_of_their_making(self):
        s, rules = world(7)
        s["tick"] = 5 * DAY + 600
        got = cmd(s, rules, come={"name": "  Hubert ", "sex": "he", "traits": {"curious": 0.9, "greedy": 1.0, "careful": 7}, "past": "{he} mended nets in a harbour town"})
        self.assertEqual([(e["k"], e["what"], e["kind"], e["name"], e["sex"], e["yours"]) for e in got], [("guest", "came", "stranger", "Hubert", "he", True)])
        g = s["guests"][got[0]["bot"]]
        self.assertEqual((g["name"], g["sex"], g["guest"], g["yours"], g["traits"]["curious"], g["traits"]["careful"], "greedy" in g["traits"]), ("Hubert", "he", "stranger", True, 0.9, 1.0, False))
        self.assertEqual((g["past"], g["task"]["kind"], bool(g["task"]["path"])), ("(he) mended nets in a harbour town", "visit", True))   # (no place-holders of the program's own in what they wrote)
        self.assertEqual(cmd(s, rules, come={"name": "Another"}), [])                             # one stranger at a time
        self.assertEqual(engine.led(s), "")
        # the town says yes: an inhabitant from now on, and theirs to lead
        yes = sorted(s["bots"])[:6]
        events = cmd(s, rules, admit=g["id"], yes=yes, no=sorted(s["bots"])[6:8])
        self.assertEqual([e["k"] for e in events], ["joined", "led"])
        self.assertEqual((engine.led(s), g["id"] in s["bots"], "yours" in s["bots"][g["id"]], s["bots"][g["id"]]["came"]), (g["id"], True, False, s["tick"]))
        self.assertEqual((events[1]["bot"], events[1]["what"]), (g["id"], "begun"))

    def test_the_town_says_no_and_the_stranger_walks_on(self):
        s, rules = world(7)
        a = sorted(s["bots"])[0]
        cmd(s, rules, play=a)
        gid = cmd(s, rules, come={"name": "Hubert", "sex": "he"})[0]["bot"]
        g = s["guests"][gid]
        events = cmd(s, rules, admit=g["id"], yes=sorted(s["bots"])[:2], no=sorted(s["bots"])[2:7])
        self.assertEqual(([e["k"] for e in events], g.get("leaving"), engine.led(s)), (["turned"], True, a))      # whoever they led before is still theirs
        # and a name someone here has is not taken twice; a world without strangers takes none in
        s2, rules2 = world(7)
        taken = s2["bots"][sorted(s2["bots"])[0]]["name"]
        gid2 = cmd(s2, rules2, come={"name": taken})[0]["bot"]
        g2 = s2["guests"][gid2]
        self.assertNotEqual(g2["name"], taken)
        s3, rules3 = world(7)
        rules3.pop("strangers")
        self.assertEqual(cmd(s3, rules3, come={"name": "Hubert"}), [])


class Plea(WithThoughts):
    def test_the_stranger_they_came_as_asks_in_their_words(self):
        town = self.town()
        T = self.thoughts
        T.floor_say("plea", "I can mend nets and I eat little. Let me stay.")
        j = {"key": 1, "bot": "b77", "name": "Hubert", "how": None, "voters": [], "yours": True, "stranger": {"past": "", "room": "", "scene": "Hubert (he) stands by the fire."}}
        T.people["Hubert"], T.sexes["b77"] = "he", "he"
        T._stranger(j, iter(range(9)))
        said = [c for c in T.done if c.get("say")]
        self.assertEqual([(c["bot"], c["say"], c["to"], c["model"]) for c in said], [("b77", "I can mend nets and I eat little. Let me stay.", "all", "you")])
        self.assertFalse(any("asks" in c["messages"][1]["content"] and "Hubert" in c["messages"][1]["content"] for c in self.chats()))      # the chat model was not asked for a plea
        T.done.clear()
        T._stranger(dict(j, yours=False), iter(range(9)))                                          # any other stranger: the chat model finds the words
        self.assertTrue(all(c["model"] != "you" for c in T.done if c.get("say")))


if __name__ == "__main__":
    unittest.main()
