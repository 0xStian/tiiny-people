"""A choice is made a moment before it is carried out (a mind takes its time to answer), and the world goes on
meanwhile. Since engine 23 a choice to walk up to a neighbour that the world would not offer again, but that can
still be carried out, is: one chosen talk in six was refused before, in a town of twenty on a Tiiny."""
import unittest
from town import engine, record
from tests.test_growth import world, flat, stands, ids, kinds
from tests.test_life import couple


def crowd(n=12, seed=3, **changes):
    """A flat world with `n` inhabitants in a row east of the first: the first has more neighbours than the world offers to talk to."""
    s, rules = world(seed, **changes)
    flat(s, rules)
    order = sorted(s["bots"], key=lambda k: int(k[1:]))
    rng = engine.Rng(5)
    while len(order) < n:                                   # (a new world has ten: two more come as they would be born)
        from town import bots as botlib
        bid = f"b{s['next']}"; s["next"] += 1
        s["bots"][bid] = botlib.new_bot(rng, bid, f"Extra{len(order)}", list(s["center"]), -400 * rules["day"], food=3, others=s["bots"].values())
        order.append(bid)
    cx, cy = s["center"]
    for i, k in enumerate(order):
        s["bots"][k].update(pos=[cx + 2 * i, cy], task=None, hunger=5.0, energy=95.0, pack={"food": 4})
    engine._memo.clear()
    return s, rules, order


class Late(unittest.TestCase):
    def test_a_talk_that_is_no_longer_offered_but_can_still_happen_is_carried_out(self):
        s, rules, order = crowd()
        a = order[0]
        offered = [i.split(":")[1] for i in ids(s, rules, a) if i.startswith("talk:")]
        self.assertEqual(offered, order[1:5])                                   # the four nearest; the world offers no more
        far = order[9]                                                          # eighteen steps away: not offered, but within call
        out = engine.command(s, rules, {"bot": a, "intent": f"talk:{far}"})
        self.assertEqual([e["k"] for e in out], ["choose"])
        self.assertEqual((s["bots"][a]["task"]["kind"], s["bots"][a]["task"]["arg"]), ("talk", far))
        for _ in range(60):                                                     # and they meet
            out += engine.step(s, rules)
        self.assertEqual([(e["a"], e["b"]) for e in kinds(out, "greet")], [(a, far)])

    def test_not_when_the_other_sleeps_is_out_of_reach_or_was_just_talked_with(self):
        for why, arrange in (("asleep", lambda s, a, o: s["bots"][o].update(task={"kind": "rest", "arg": "", "path": [], "left": 500, "wait": 0})),
                             ("at the assembly", lambda s, a, o: s["bots"][o].update(task={"kind": "attend", "arg": "", "path": [], "left": 50, "wait": 0, "spot": list(s["bots"][o]["pos"])})),
                             ("out of reach", lambda s, a, o: s["bots"][o].update(pos=[s["bots"][a]["pos"][0] + 27, s["bots"][a]["pos"][1]])),
                             ("just talked with", lambda s, a, o: s["bots"][a].setdefault("met", {}).update({o: s["tick"] - 5})),
                             ("oneself", None), ("nobody", None)):
            s, rules, order = crowd()
            a, far = order[0], order[9]
            if arrange: arrange(s, a, far)
            who = a if why == "oneself" else "b999" if why == "nobody" else far
            out = engine.command(s, rules, {"bot": a, "intent": f"talk:{who}"})
            self.assertEqual([e["k"] for e in out], ["refused"], why)
            self.assertIsNone(s["bots"][a]["task"], why)

    def test_whoever_is_busy_is_not_given_it(self):
        s, rules, order = crowd()
        a, far = order[0], order[9]
        s["bots"][a]["task"] = {"kind": "idle", "arg": "", "path": [], "left": 9, "wait": 0}
        self.assertEqual([e["k"] for e in engine.command(s, rules, {"bot": a, "intent": f"talk:{far}"})], ["refused"])
        self.assertEqual(s["bots"][a]["task"]["kind"], "idle")

    def test_food_for_a_hungry_neighbour_who_is_no_longer_offered(self):
        s, rules, order = crowd()
        a, far = order[0], order[9]
        s["bots"][far]["hunger"] = 70.0
        self.assertNotIn(f"give:{far}", ids(s, rules, a))
        self.assertEqual([e["k"] for e in engine.command(s, rules, {"bot": a, "intent": f"give:{far}"})], ["choose"])
        self.assertEqual((s["bots"][a]["task"]["kind"], s["bots"][a]["task"]["arg"]), ("give", far))
        s, rules, order = crowd()
        a, far = order[0], order[9]
        s["bots"][far]["hunger"] = 70.0
        s["bots"][a]["pack"] = {"food": 2}                                      # not enough to give of
        self.assertEqual([e["k"] for e in engine.command(s, rules, {"bot": a, "intent": f"give:{far}"})], ["refused"])
        s, rules, order = crowd()
        a, far = order[0], order[9]                                             # the other is not hungry (any more)
        self.assertEqual([e["k"] for e in engine.command(s, rules, {"bot": a, "intent": f"give:{far}"})], ["refused"])

    def test_a_child_that_was_chosen_is_not_lost_to_a_changed_list(self):
        s, rules, order = crowd()
        stands(s, "shelter", (0, -3), "h70")
        a, far = order[0], order[9]
        A, B = couple(s, rules, a, far)
        cx, cy = s["center"]
        A["pos"], B["pos"] = [cx, cy], [cx + 18, cy]                            # (the two as far apart as before: the helper put them side by side)
        self.assertNotIn(f"raise:{far}", ids(s, rules, a))                      # six others stand nearer
        out = engine.command(s, rules, {"bot": a, "intent": f"raise:{far}", "consent": True})
        self.assertEqual([e["k"] for e in out], ["choose"])
        self.assertEqual((A["task"]["kind"], B["task"]["kind"]), ("raise", "raise"))
        s, rules, order = crowd()                                               # two who could not raise one are not given it this way either
        a, far = order[0], order[9]
        self.assertEqual([e["k"] for e in engine.command(s, rules, {"bot": a, "intent": f"raise:{far}", "consent": True})], ["refused"])

    def test_a_world_from_before_refuses_it_as_it_did(self):
        s, rules, order = crowd()
        rules = dict(rules)
        del rules["choices"]                                                    # the rules of a world made before engine 23
        a, far = order[0], order[9]
        self.assertEqual([e["k"] for e in engine.command(s, rules, {"bot": a, "intent": f"talk:{far}"})], ["refused"])
        s, rules, order = crowd()
        rules = dict(rules, since={"choices": s["tick"] + 100})                 # and one that was opened later has it from that moment on, not in its past
        self.assertEqual([e["k"] for e in engine.command(s, rules, {"bot": a, "intent": f"talk:{far}"})], ["refused"])
        s["tick"] += 100
        self.assertEqual([e["k"] for e in engine.command(s, rules, {"bot": a, "intent": f"talk:{far}"})], ["choose"])
        self.assertEqual(record.ADDED[23], ("choices",))
        self.assertGreaterEqual(engine.ENGINE, 23)

    def test_what_is_offered_is_what_it_was(self):
        s, rules, order = crowd()
        a = order[0]
        s["bots"][order[2]]["task"] = {"kind": "rest", "arg": "", "path": [], "left": 500, "wait": 0}
        offered = [i.split(":")[1] for i in ids(s, rules, a) if i.startswith("talk:")]
        self.assertEqual(offered, [order[1], order[3], order[4], order[5]])     # whoever sleeps is not offered; the next nearest is


class Children(unittest.TestCase):
    """Three births in 87 days, in a town of twenty on a Tiiny: the choice to raise a child never got the odds from
    which a choice is drawn. It says why now, the one who is asked reads who asks and that there is room, and so that
    a town does not ask for one every hour, the question is put only every few days."""

    def two_couples(self):
        s, rules, order = crowd()
        stands(s, "shelter", (0, -3), "h70"); stands(s, "shelter", (2, -3), "h71")
        stands(s, "store", (0, 3), "h72")["goods"]["food"] = 90
        couple(s, rules, order[0], order[1]); couple(s, rules, order[2], order[3])
        s["bots"][order[2]]["pos"] = s["bots"][order[3]]["pos"] = list(s["bots"][order[0]]["pos"])
        return s, rules, order

    def test_a_town_is_asked_for_a_child_only_every_few_days(self):
        s, rules, (a, b, c, d, *_) = self.two_couples()
        day = rules["day"]
        self.assertEqual(rules["choices"]["child_days"], 4)
        self.assertIn(f"raise:{b}", ids(s, rules, a)); self.assertIn(f"raise:{d}", ids(s, rules, c))
        out = engine.command(s, rules, {"bot": a, "intent": f"raise:{b}", "consent": True})
        self.assertEqual(([e["k"] for e in out], s["child_asked"]), (["choose"], s["tick"]))
        self.assertNotIn(f"raise:{d}", ids(s, rules, c))                        # the other two wait their turn
        self.assertEqual([e["k"] for e in engine.command(s, rules, {"bot": c, "intent": f"raise:{d}", "consent": True})], ["refused"])
        s["tick"] += 4 * day - 1
        self.assertNotIn(f"raise:{d}", ids(s, rules, c))
        s["tick"] += 1
        self.assertIn(f"raise:{d}", ids(s, rules, c))                           # four days on, the question can be put again

    def test_an_asking_that_is_turned_down_counts_too(self):
        s, rules, (a, b, c, d, *_) = self.two_couples()
        out = engine.command(s, rules, {"bot": a, "intent": f"raise:{b}", "consent": False})
        self.assertEqual(([e["k"] for e in out], s["child_asked"]), (["declined"], s["tick"]))
        self.assertNotIn(f"raise:{d}", ids(s, rules, c))                        # (so that a town is not full of people who were turned down today)

    def test_a_world_from_before_asks_as_it_did(self):
        s, rules, (a, b, c, d, *_) = self.two_couples()
        rules = dict(rules); del rules["choices"]
        engine.command(s, rules, {"bot": a, "intent": f"raise:{b}", "consent": True})
        self.assertNotIn("child_asked", s)                                      # nothing new is kept in a world that plays by its old rules
        self.assertIn(f"raise:{d}", ids(s, rules, c))

    def test_the_choice_says_why_now_and_the_other_reads_who_asks(self):
        from town import minds
        s, rules, (a, b, *_) = self.two_couples()
        A, B = s["bots"][a], s["bots"][b]
        groups = minds.kinds(engine.options(s, rules, a))
        self.assertEqual(minds.kind_text("family", groups["family"], A), f"raise a child together with {B['name']}, whom she is close to: the town has a bed and food for one more")
        self.assertEqual(minds.CONSENT.format(a=A["name"], b=B["name"], rel=engine.knows(B, a)),
                         f"{A['name']}, who is {engine.knows(B, a)} to {B['name']}, asks {B['name']} to raise a child together now. The town has a bed and food for one more. Does {B['name']} say yes?")


if __name__ == "__main__":
    unittest.main()
