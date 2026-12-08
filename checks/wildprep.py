"""A town prepared for wild animals and visitors, for the checks that watch one (wildcheck.py against a stand-in,
realwild.py and wildprobe.py on the real Tiiny): the morning of a winter day on which the trader comes, ten
inhabitants in a town of the third age with a store full of wood, a weaver, a kiln, a meeting place, beds to spare,
a pen with two sheep in it (one with wool to be shorn, one a lamb), a wild flock of four out on the meadows, and a
wall whose towers stand (it is not closed). Wolves come that night; the stranger comes on the same day as the trader."""
import os, sys
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import engine, host, record


def town(data, wid="wildwood", name="Wildwood", seed=3, minute=520, pace=0.3, save=True):
    """Makes the world's file in `data` and returns what a check needs to know of it: {"rules", "state", "t", "pen",
    "fire", "store", "flock": [x, y], "towers": [[x, y]], "ids"}. `minute`: the time of day it stands at."""
    rules = host.rules_for({"classic": True, "bots": 10, "season": "winter", "weather": "none", "wolves": "bold"})
    rules["wolves"]["chance"]["bold"] = 1.0                        # they come tonight
    rules["trader"]["stay"] = 80                                   # (the trader is gone again before the stranger comes)
    rules["strangers"]["every"] = rules["trader"]["every"]         # and both come on this, the fifth day
    path = os.path.join(data, f"{wid}.db")
    rec, state = record.Record.create(path, seed, rules, name)
    w = state["size"][0]
    t = state["tick"] = rules["day"] * (rules["trader"]["every"] - 1) + minute
    state["age"] = 2
    ids = sorted(state["bots"], key=lambda k: int(k[1:]))

    def stand(kind, pos=None, **more):
        hid = f"h{state['next']}"
        state["next"] += 1
        pos = pos or engine._site_for(state, rules, kind)
        state["buildings"][hid] = dict({"id": hid, "kind": kind, "pos": list(pos), "done": True, "progress": 9999.0, "by": ids[len(state["buildings"]) % len(ids)], "since": t - 3000,
                                        "name": "", "touched": t}, **more)
        engine._memo.clear()
        return state["buildings"][hid]
    homes = []
    for kind in ("shelter", "store", "field", "workshop", "well", "meeting_place", "shelter", "field", "weaver", "kiln", "shelter", "pen"):
        b = stand(kind)
        if kind == "store":
            b["goods"] = {"food": 140, "wood": 150, "stone": 90, "reeds": 30, "cloth": 2, "clay": 16}
        if kind == "shelter":
            homes.append(b["id"])
        if kind == "field":
            b.update(planted=t - 1000, grown=600)
    of = lambda kind: next(b for b in state["buildings"].values() if b["kind"] == kind)
    pen, fire, store = of("pen"), of("meeting_place"), of("store")
    _, _, far = engine._land(state, rules)
    held = [b["pos"] for b in state["buildings"].values()]
    spots = [(far[y * w + x], y, x) for y in range(3, state["size"][1] - 3) for x in range(3, w - 3) if state["rows"][y][x] == "." and 11 <= far[y * w + x] <= 15
             and all(abs(x - p[0]) + abs(y - p[1]) >= 7 for p in held) and f"{x},{y}" not in state["nodes"]
             and all(state["rows"][y + dy][x + dx] == "." for dx in (-1, 0, 1) for dy in (-1, 0, 1))]
    _, fy, fx = min(spots)
    state["beasts"] = {}
    for i in range(2):                                             # in the pen: one with wool to be shorn, and a lamb (so a herder brings two more: two places stay free for lambs)
        state["beasts"][f"s{i + 1}"] = dict({"id": f"s{i + 1}", "kind": "sheep", "pos": list(pen["pos"]), "flock": list(pen["pos"]), "pen": pen["id"],
                                             "wool": t - 1 if i < 1 else t + 3 * rules["day"]}, **({"lamb": t - 200} if i == 1 else {}))
    for i in range(4):                                             # and a wild flock, a little way out
        state["beasts"][f"s{i + 4}"] = {"id": f"s{i + 4}", "kind": "sheep", "pos": [fx + (i % 3) - 1, fy + i // 3], "flock": [fx, fy], "pen": "", "wool": 0}
    for i, b in enumerate(state["bots"][k] for k in ids):
        b.update(hunger=8.0, energy=92.0, pack={"food": 3}, home=homes[min(2, i // 4)], skill={["wood", "stone", "build", "farm", "fish"][i % 5]: 60},
                 wear={"cloak": [20 + 33 * i, t + 20 * rules["day"]]})
    plan = engine._plan_wall(state, rules)
    state["wall"] = dict(plan, t=t - 2000, by=ids[6], closed=False)
    for i, q in enumerate(plan["parts"]):                          # its towers stand, and half its stretches: it is not closed yet
        if q["kind"] == "tower" or i % 2 == 0:
            q.update(done=True, progress=q["work"], need={r: 0 for r in q["need"]})
    state["ways_v"] = 5
    with rec.lock:
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('first', ?)", (str(t),))
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(t),))
    rec._snapshot(state)
    rec.set_setting("minds", "tiiny")
    rec.set_setting("pace", pace)
    if save:
        rec.close()
    return {"rules": rules, "state": state, "t": t, "pen": pen, "fire": fire, "store": store, "flock": [fx, fy], "ids": ids, "path": path, "rec": None if save else rec,
            "towers": [q["tiles"][0] for q in plan["parts"] if q["kind"] == "tower"]}
