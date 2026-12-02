"""A question about the town as a whole (version 6.3): what the record knows, as sentences (town/known.py); which of
them bear on a question; how hard each inhabitant has had it, from the hourly copies (record.lows); and the
chronicler's answer from those sentences and nothing else (society.Thoughts.town_answer, POST /api/answer)."""
import json, os, tempfile, threading, unittest, urllib.error, urllib.request
from town import engine, known, record, server
from tests.test_growth import RULES, still, world, stands
from tests.test_progress import Rec
from tests.test_thoughts import WithThoughts

DAY = RULES["day"]


def told(s, rules, events=(), lows=None):
    engine._memo.clear()
    return known.facts(Rec(events), s, rules, lows)


def having(facts, *parts, kind=None):
    """The one sentence that holds all of these."""
    got = [f for f in facts if all(p in f["text"] for p in parts) and (kind is None or f["kind"] == kind)]
    assert len(got) == 1, (parts, [f["text"][:90] for f in got])
    return got[0]


class Facts(unittest.TestCase):
    def town(self):
        s, rules = world(7)
        s["tick"], s["age"], s["name"] = 40 * DAY + 600, 1, "Brookfield"
        a, b, c, d = sorted(s["bots"], key=lambda k: int(k[1:]))[:4]
        B = s["bots"]
        for i, x in enumerate((a, b, c, d)):
            B[x]["name"], B[x]["sex"] = ("Mina", "Olo", "Sevi", "Tamsin")[i], ("she", "he", "she", "she")[i]
        stands(s, "shelter", (-5, 4), hid="h1", by=a)
        stands(s, "house", (2, -4), hid="h2", by=a, owners=[a, b], level=2)
        B[a].update(home="h2", pair=b, skill={"build": 300, "stone": 40})
        B[b].update(home="h2", pair=a, skill={"fish": 120})
        B[c].update(came=30 * DAY, past="{he} walked away from a town that burned", skill={"weave": 35})
        B[d].update(born=35 * DAY, parents=[a, b])
        ev = [{"t": 2000, "k": "age", "age": 1, "name": "village"},
              {"t": 3000, "k": "site", "bot": a, "building": "h2", "kind": "house", "pos": [0, 0]}, {"t": 5000, "k": "built", "bot": b, "building": "h2", "kind": "house", "pos": [0, 0]},
              {"t": 30 * DAY, "k": "joined", "bot": c, "name": "Sevi", "sex": "she", "yes": 6, "no": 2, "pos": [0, 0]}, {"t": 12 * DAY, "k": "turned", "bot": "b77", "name": "Orn", "sex": "he", "yes": 1, "no": 5, "pos": [0, 0]},
              {"t": 35 * DAY, "k": "born", "bot": d, "name": "Tamsin", "sex": "she", "parents": [a, b]}, {"t": 34 * DAY, "k": "pair", "bot": a, "other": b},
              {"t": 20 * DAY + 100, "k": "gave", "bot": a, "to": b, "what": "food"}, {"t": 38 * DAY, "k": "bitten", "bot": b, "pos": [0, 0]},
              {"t": 38 * DAY - 60, "k": "wolves", "what": "came", "n": 3, "pos": [0, 0]}, {"t": 39 * DAY, "k": "wolves", "what": "came", "n": 2, "pos": [0, 0]}, {"t": 39 * DAY + 5, "k": "wolves", "what": "turned", "bot": a, "n": 2, "pos": [0, 0]},
              {"t": 21 * DAY + 5, "k": "chronicle", "day": 20, "text": "Olo lay weak with hunger until Mina brought him fish. The rain did not stop. Nobody built anything."},
              {"t": 9000, "k": "titled", "bot": b, "key": "angler", "title": "the Angler", "was": "the Quiet", "why": "he caught the biggest fish anyone here has seen", "pos": [0, 0]}]
        B[b]["title"] = "the Angler"
        lows = {a: {"health": [96.0, 5 * DAY], "hunger": [61.0, 5 * DAY], "hungry": 0}, b: {"health": [22.0, 20 * DAY + 300], "hunger": [100.0, 20 * DAY + 60], "hungry": 31},
                c: {"health": [55.0, 31 * DAY], "hunger": [83.0, 31 * DAY], "hungry": 2}}
        return s, rules, ev, lows, (a, b, c, d)

    def test_what_the_record_knows_of_a_town_in_sentences(self):
        s, rules, ev, lows, (a, b, c, d) = self.town()
        f = told(s, rules, ev, lows)
        self.assertTrue(all(set(x) <= {"kind", "text", "t", "day", "bot", "always", "bad"} and x["text"] and x["kind"] in ("town", "came", "who", "sum", "first", "day") for x in f))
        self.assertTrue(all(x.get("day") == x["t"] // DAY + 1 for x in f if "t" in x))
        town = f[0]
        self.assertEqual((town["kind"], town.get("always")), ("town", True))
        self.assertTrue(town["text"].startswith("Brookfield is a village of 10 inhabitants ("), town["text"])
        self.assertIn("on day 41 of its record", town["text"])
        self.assertIn("It became a village on day 2.", town["text"])
        self.assertEqual(having(f, "Nobody has died")["kind"], "town")
        # who came: the stranger with her story and the vote, the child with her parents, the one who was sent on
        came = having(f, "Sevi came to the town as a stranger", kind="came")
        self.assertEqual((came["bot"], came["t"]), (c, 30 * DAY))
        self.assertIn("at the assembly 6 were for it and 2 against. She walked away from a town that burned.", came["text"])
        self.assertEqual(having(f, "Tamsin was born in the town on day 36, the child of Mina and Olo.")["bot"], d)
        self.assertIn("Orn (on day 13, 1 for and 5 against)", having(f, "sent on")["text"])
        new = having(f, "The newest to come to the town is Sevi", kind="sum")
        self.assertIn("a stranger who arrived and was taken in on day 31 (6 for it, 2 against)", new["text"])
        self.assertIn("Sevi is the only stranger the town has taken in.", new["text"])
        self.assertEqual(having(f, "The newest born in the town is Tamsin, on day 36, the child of Mina and Olo.", kind="sum")["bot"], d)
        # every inhabitant: who it is, what it does, where it lives and with whom
        self.assertIn("Mina (she, grown up, ", having(f, "Mina (she", "is one of the town's founders")["text"])
        self.assertIn("The town calls him the Angler since day 7, because he caught the biggest fish anyone here has seen (as it stood on that day).", having(f, "Olo (he")["text"])
        self.assertIn("is a child", having(f, "Tamsin (she")["text"].replace("a child,", "is a child,"))
        work = having(f, "Mina is the town's builder")
        self.assertIn("she is master at building (300 pieces of that work)", work["text"])
        self.assertIn("she laid out 1 of the town's buildings (house)", work["text"])
        home = having(f, "Mina lives in a brick house with a chimney of her own, with her mate Olo.")
        self.assertIn("Her children: Tamsin.", home["text"])
        self.assertEqual(having(f, "Mina has given food to others 1 times, most to Olo.")["bot"], a)
        # how hard each has had it, in plain words by how bad it was: and who helped
        olo = having(f, "Olo came close to death on day 21: his health fell to 22 of 100.")
        self.assertEqual((olo["bad"], olo["bot"], olo["t"]), (2, b, 20 * DAY + 300))
        self.assertIn("The hungriest he has been was on day 21; he has gone hungry for 31 hours in all.", olo["text"])
        self.assertIn("Mina gave him food then.", olo["text"])
        self.assertIn("A wolf bit him on day 39.", olo["text"])
        self.assertEqual(having(f, "Sevi was weak on day 32: her health fell to 55 of 100.")["bad"], 1)
        self.assertIn("has never been in danger: her health has not been below 96 of 100, and she has never gone hungry.", having(f, "Mina has never been in danger")["text"])
        # the town as a whole, by what is asked most
        worst = having(f, "The nearest anyone in the town has come to death: Olo, whose health fell to 22 of 100 on day 21.", kind="sum")
        self.assertIn("Mina gave him food then.", worst["text"])
        self.assertIn("Others who were weak or worse: Sevi (55 of 100, on day 32).", worst["text"])
        self.assertEqual(having(f, "Who has gone hungry: Olo (on day 21, 31 hours in all) and Sevi (on day 32, 2 hours in all).")["bot"], b)
        self.assertEqual(having(f, "Wolves have come to the town on 2 nights, the last time on day 40. On 1 of those 2 nights a watch at the tower turned them back; on the other 1 nobody stood watch. They bit Olo and taken no sheep.".replace("Olo and taken", "Olo and taken"))["kind"], "sum")
        self.assertEqual(having(f, "The town's founders are these 8: ", "Later the town took in 1 stranger (Sevi), and 1 child was born here (Tamsin).")["kind"], "sum")
        lacks = having(f, "To be a town the town still needs 12 inhabitants (it has 10), 12 things built (it has 2), a workshop, a well, a meeting place and a weaver's hut.")
        self.assertIn("What the town still lacks and has not reached yet: ", lacks["text"])
        self.assertIn("a house of two floors with a garden (needs to be a town)", lacks["text"])
        self.assertIn("a store (possible now)", lacks["text"])
        self.assertIn("its builder is Mina (master, 300 pieces of that work)", having(f, "Whom the town knows for which work, because nobody here has done more of it:")["text"])
        build = having(f, "Who builds the town: the most building work has been done by Mina (300 pieces of it, 1 buildings laid out)")
        self.assertIn("Mina is the one the town knows as its builder.", build["text"])
        self.assertEqual(having(f, "There is 1 pair in the town. Mina and Olo are a pair; their child is Tamsin. 1 child has been born here: Tamsin (on day 36).")["kind"], "sum")
        # what it has reached comes from the Progress tree, each with its day; the chronicle with its first two sentences
        self.assertEqual(having(f, "Homes: a house of one's own. The first time was on day 4 (Mina).", kind="first")["t"], 5000)
        day = having(f, "The chronicle of day 21: Olo lay weak with hunger until Mina brought him fish. The rain did not stop.", kind="day")
        self.assertNotIn("Nobody built anything", day["text"])
        self.assertEqual(day["day"], 21)
        json.dumps(f)

    def test_a_town_nothing_has_happened_to_and_one_with_its_dead(self):
        s, rules = world(7)
        f = told(s, rules)
        self.assertEqual(having(f, "Nobody new has come to the town since it was founded")["kind"], "sum")
        self.assertFalse(any("health" in x["text"] for x in f))                                 # (without the hourly copies' lows nothing is said of hardship)
        a = sorted(s["bots"])[0]
        f = told(s, rules, lows={k: {"health": [100.0, 400], "hunger": [30.0, 400], "hungry": 0} for k in s["bots"]})
        self.assertEqual(having(f, "The closest anyone in the town has come to death is ", "whose health once fell to 100 of 100 (on day 1). That is far from dying: nobody in the town has ever been weak or in danger.")["kind"], "sum")
        self.assertEqual(having(f, "Nobody in the town has ever gone hungry for long")["kind"], "sum")
        s["tick"] = 9 * DAY
        s["gone"]["b90"] = {"id": "b90", "name": "Orrin", "born": -100 * DAY, "died": 8 * DAY, "why": "hunger", "sex": "he"}
        f = told(s, rules, [{"t": 8 * DAY, "k": "died", "bot": "b90", "name": "Orrin", "sex": "he", "why": "hunger", "days": 108}], {"b90": {"health": [0.0, 8 * DAY - 60], "hunger": [100.0, 7 * DAY], "hungry": 40}})
        self.assertEqual(having(f, "1 of the town have died: Orrin (on day 9, of hunger).")["t"], 8 * DAY)
        gone = having(f, "Orrin died on day 9 of hunger, 108 days old.")
        self.assertIn("Orrin came close to death on day 8: his health fell to 0 of 100.", gone["text"])


class Picked(unittest.TestCase):
    def setUp(self):
        s, rules, ev, lows, self.who = Facts().town()
        self.f = told(s, rules, ev, lows)

    def top(self, question, **more):
        got = known.pick(question, self.f, **more)
        self.assertTrue(got[0].get("always"))                                                    # the town's own line comes first, whatever is asked
        return got

    def test_the_three_questions_it_was_made_for_find_their_sentences_by_words_alone(self):
        first = lambda question, n=2: {x["text"][:34] for x in self.top(question)[1:1 + n]}
        self.assertEqual(first("who is the new person who just came to the town"), {"The newest to come to the town is ", "The newest born in the town is Tam"})       # the newest stranger, and the newest child
        self.assertEqual(first("has anyone of them come close to death?"), {"Olo came close to death on day 21:", "The nearest anyone in the town has"})          # whom it happened to, and the town's own word on it
        self.assertEqual(first("who is the architect or builder of the town?"), {"Who builds the town: the most buil", "Whom the town knows for which work"})
        self.assertIn("Who has gone hungry: Olo (on day 2", first("did somebody starve?", 3))
        self.assertIn("There is 1 pair in the town. Mina ", first("which couples live here, and do they have kids?", 1))

    def test_a_day_that_is_named_brings_what_happened_on_it(self):
        got = self.top("what happened on day 21?")
        self.assertTrue(got[1]["text"].startswith("The chronicle of day 21:"))
        self.assertTrue(all(x.get("day") == 21 for x in got[1:4]), [x["text"][:50] for x in got[1:4]])

    def test_how_alike_the_embedding_model_finds_them_counts_beside_the_words(self):
        fish = next(i for i, x in enumerate(self.f) if x["text"].startswith("Olo (he"))
        alike = [0.9 if i == fish else 0.1 for i in range(len(self.f))]
        got = self.top("who likes the water?", alike=alike)
        self.assertTrue(got[1]["text"].startswith("Olo (he"))
        self.assertEqual(got[1]["score"], max(x["score"] for x in got[1:]))

    def test_no_more_than_fits_and_only_what_weighs_enough(self):
        got = self.top("who is the new person who just came to the town")
        self.assertTrue(3 <= len(got) - 1 <= 12 and sum(len(x["text"]) for x in got) <= 2600 + len(got[0]["text"]))
        self.assertTrue(all(a["score"] >= b["score"] for a, b in zip(got[1:], got[2:])))        # the weightiest first
        self.assertTrue(all(x["score"] >= 0.6 * got[1]["score"] for x in got[4:]))              # past the first three: only what weighs six tenths of the weightiest
        self.assertLessEqual(sum(1 for x in got if x["kind"] == "day"), 3)
        self.assertLessEqual(sum(1 for x in got if x["kind"] == "first"), 4)
        self.assertEqual(len(self.top("who is new", most=5, within=0.0)), 5)
        wide = known.pick("who is new", self.f, most=48, room=10 ** 6, within=0.0)
        self.assertEqual(len(wide), min(48, len(self.f)))                                        # (for the embedding model: the likeliest four dozen by words)

    def test_words_and_likeness(self):
        self.assertEqual(known.words("Who is the architect or builder of the town?"), {"architect", "build"})
        self.assertEqual((known.ALIKE["architect"], known.ALIKE["coupl"], known.ALIKE["starv"]), ("build", "pair", "hungry"))       # (what a question means, in the record's own words)
        self.assertEqual(known.words("What happened on day 54"), {"54"})
        self.assertEqual(known.cosine([1, 0], [1, 0]), 1.0)
        self.assertEqual((known.cosine([1, 0], [0, 1]), known.cosine([1, 0], None), known.cosine([], []), known.cosine([1, 2], [1])), (0.0, 0.0, 0.0, 0.0))


class Held(unittest.TestCase):
    """What an answer may not hold: someone the chronicler was not told of, a number it was not given."""

    def test_numbers_in_digits_and_in_words(self):
        self.assertEqual(known.numbers("On day 82 she caught a fish of eighty-five centimetres; twenty were there, and one hundred and two stones."), {82, 85, 20, 102})
        self.assertEqual(known.numbers("The one the town knows, and three more."), {1, 3})
        self.assertEqual(known.numbers("nothing here"), set())

    def test_a_sentence_with_a_name_or_a_number_it_was_not_given_is_left_out(self):
        given = "- The newest to come to the town is Sevi, taken in on day 31 (6 for it, 2 against).\n- Wolves have come on 6 nights. On 5 of those 6 nights a watch turned them back."
        names = ["Sevi", "Mina", "Olo"]
        self.assertEqual(known.unsupported("Sevi came on day thirty-one, with six for it.", given, names), [])
        self.assertEqual(known.unsupported("Mina welcomed her.", given, names), ["Mina"])
        self.assertEqual(known.unsupported("She is 40 days old.", given, names), ["40"])
        self.assertEqual(known.unsupported("Two of them stood watch.", given, names), [])           # (a count of two or three it may make itself)
        said = "The newest is Sevi, who came on day 31. Mina and Olo took her in gladly. Wolves came on six nights, and on five of them a watch turned them back."
        self.assertEqual(known.held(said, given, names), ("The newest is Sevi, who came on day 31. Wolves came on six nights, and on five of them a watch turned them back.", 1))
        self.assertEqual(known.held("Mina is the king.", given, names), ("", 1))
        # two habits of a small model, put right without a word: the question said again, and "does not tell" after having told
        self.assertEqual(known.held("Who is new here? The newest is Sevi. The town's record does not tell.", given, names, "who is new here"), ("The newest is Sevi.", 0))
        self.assertEqual(known.held("The town's record does not tell.", given, names, "who is the king"), ("The town's record does not tell.", 0))


class Lows(unittest.TestCase):
    def test_the_lowest_and_the_hungriest_from_the_hourly_copies_read_once(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine._memo.clear()
        rec, s = record.Record.create(os.path.join(tmp.name, "l.db"), 3, still(), "Lowfield")
        self.addCleanup(rec.close)
        a, b = sorted(s["bots"])[:2]
        first = s["tick"]
        for hour, (health, hunger) in enumerate([(100, 10), (90, 85), (40, 95), (55, 99), (80, 20)], 1):
            s["tick"] = first + 60 * hour
            s["bots"][a].update(health=float(health), hunger=float(hunger))
            rec._snapshot(s)
        got = rec.lows()
        self.assertEqual(got[a], {"health": [40.0, first + 180], "hunger": [99.0, first + 240], "hungry": 3})
        self.assertEqual((got[b]["hungry"], got[b]["health"][0] >= 99), (0, True))
        kept = json.loads(rec.meta("lows"))
        self.assertEqual((kept["upto"], kept["bots"][a]["hungry"]), (first + 300, 3))
        # a later call reads only the copies made since
        seen = []
        real = record.inflate
        record.inflate = lambda blob, *x: (seen.append(1), real(blob, *x))[1]
        self.addCleanup(lambda: setattr(record, "inflate", real))
        self.assertEqual(rec.lows()[a]["health"], [40.0, first + 180])
        self.assertEqual(seen, [])
        s["tick"] = first + 360
        s["bots"][a].update(health=12.0, hunger=100.0)
        rec._snapshot(s)
        got = rec.lows()
        self.assertEqual((len(seen), got[a]), (1, {"health": [12.0, first + 360], "hunger": [100.0, first + 360], "hungry": 4}))
        self.assertEqual(rec.lows(hungry=98.0)[a]["hungry"], 2)                                 # (asked with another measure of hunger: read anew)


class Asked(WithThoughts):
    def test_the_chronicler_answers_from_what_the_record_holds_and_nothing_reaches_the_world(self):
        town = self.town()
        town.turn(); town.turn()
        s, T = town.state, self.thoughts
        before = (len(self.events(town)), engine.digest(s), len(T.done))
        self.assertEqual(T.town_asked(s, RULES, "   "), {})
        j = T.town_asked(s, RULES, "  Has anyone come close\n to death? ", {k: {"health": [100.0, 400], "hunger": [20.0, 400], "hungry": 0} for k in s["bots"]})
        self.assertEqual((j["question"], j["tick"], j["facts"][0]["kind"]), ("Has anyone come close to death?", s["tick"], "town"))
        got = T.town_answer(j)
        want = next(f["text"] for f in j["facts"] if f["text"].startswith("The closest anyone in the town has come to death is "))
        self.assertEqual((got["text"], got["model"], got["of"]), ("As the record tells: " + want, "Qwen3-8B", len(j["facts"])))
        self.assertEqual((got["from"][0]["text"], got["from"][1]["text"]), (j["facts"][0]["text"], want))                # what it was told: the town's line, then the weightiest
        self.assertTrue(all(set(f) <= {"text", "kind", "t", "bot"} for f in got["from"]))
        asked = [c for c in self.chats() if "What the town's record tells that may bear on it:" in c["messages"][1]["content"]]
        self.assertEqual(len(asked), 1)
        system, user = asked[0]["messages"][0]["content"], asked[0]["messages"][1]["content"]
        self.assertTrue(system.startswith("You are the chronicler of "))
        self.assertIn("asks: “Has anyone come close to death?”", user)
        self.assertEqual(user.count("\n- "), len(got["from"]))                                  # every sentence it was given stands under the answer
        self.assertIn("Every name, every number and every happening in your answer must stand in the list above", user)
        self.assertIn("Only if nothing in the list bears on the question, answer with this one sentence and nothing else: The town's record does not tell.", user)
        self.assertEqual((asked[0]["temperature"], got["left_out"]), (0.2, 0))                  # asked coolly: it is to stay with what it was told
        self.assertEqual((len(self.events(town)), engine.digest(s), len(T.done)), before)       # no event, nothing changed, nothing to carry out
        # the embedding model is asked once for the likeliest sentences and once for the question; a second question asks only for what is new
        embeds = [r["body"]["input"] for r in self.fake.asked("/v1/embeddings")]
        town_batches = [x for x in embeds if isinstance(x, list) and any(t.startswith("The closest anyone in the town has come to death") for t in x)]
        self.assertEqual((len(town_batches), ["Has anyone come close to death?"] in embeds), (1, True))
        self.assertLessEqual(sum(len(x) for x in embeds[-3:]), 49)
        n = len(embeds)
        T.town_answer(T.town_asked(s, RULES, "Has anyone come close to death?", {k: {"health": [100.0, 400], "hunger": [20.0, 400], "hungry": 0} for k in s["bots"]}))
        self.assertEqual([x for x in self.fake.asked("/v1/embeddings")[n:]][0]["body"]["input"], ["Has anyone come close to death?"])
        self.assertEqual(len(self.fake.asked("/v1/embeddings")), n + 1)

    def test_the_page_asks_about_the_town(self):
        town = self.town()
        town.turn()
        live = server.Live(town, pace=0.01, sched=self.sched, thoughts=self.thoughts)
        httpd = server.serve(live, 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        port = httpd.server_address[1]

        def post(body):
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/answer", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, json.loads(e.read() or b"{}")
        status, got = post({"question": "Who is the newest in town?"})
        self.assertEqual(status, 200)
        self.assertTrue(got["text"].startswith("As the record tells: ") and got["from"] and got["of"] >= len(got["from"]), got)
        self.assertEqual(json.loads(town.record.meta("lows"))["upto"], town.record.last_tick() // 60 * 60)        # how hard each has had it was read on the way, and is kept
        self.assertEqual(post({"question": "  "}), (404, {"error": "Nothing was asked."}))
        self.sched.over_budget = lambda part=1.0: True
        self.assertEqual(post({"question": "Who builds here?"})[0], 429)
        live.thoughts = None
        self.assertEqual(post({"question": "Who builds here?"})[0], 409)


if __name__ == "__main__":
    unittest.main()
