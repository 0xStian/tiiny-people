"""More places on the land (engine 32), for worlds made from 8.0 on (rules["places"]).

Beside the five places hidden in every land since engine 19 (a hot spring, old standing stones, a giant tree, a bee
tree, a lookout crag), a land of its own has four more kinds, each where the ground is right for it:

  the ruins of an old house, on open ground: dressed stone to carry home, and whoever first looks round them finds
      something its people left behind
  a waterfall, where water falls over rock: fish below it, a swim in summer, and in winter it hangs frozen
  a cave, in a rock face that looks out on open ground: ore round its mouth, nobody inside it gets wet, and whoever
      first goes in with a torch finds what is painted on its walls
  a lily pond, at the edge of the water: reeds round it, and two who sit there together come back closer

Like the older five they lie a good way out, and the town knows of each from the moment someone comes upon it. They
are put down when the founders settle (a world made with this part), or, for a world made by 8.0 to 8.3, on the
first moment this version opens it (a `seed` command kept with the world): from the world's seed, so the past plays
again as it was. A place of these kinds is kept with the older five in state["marks"]; what it is comes from this
part of the rules (engine.place_rule)."""
from __future__ import annotations

from . import engine as E

KINDS = ("ruins", "waterfall", "cave", "pond")
FRONT = ((1, 0), (0, 1))                   # the sides one sees of a tile: what faces that way is seen (a waterfall, a cave's mouth)
SIDES = ((1, 0), (0, 1), (-1, 0), (0, -1))


def part(state, rules, t=None):
    """This part's rules, where it holds: a world with a land of its own, from the moment it was given the part."""
    return E.since(rules, "places", state["tick"] if t is None else t) if state.get("land") else None


def seed(state, rules) -> list:
    """Put the four kinds down, once: each on the ground that is right for it, a good way out from the town's middle
    and from the other places, where nobody has looked yet if the land still has such parts (a town that has looked
    everywhere comes upon them on its walks). Returns the places put down."""
    rule = part(state, rules)
    if not rule or "places" in state.get("seeded", []):
        return []
    state["seeded"] = list(state.get("seeded", [])) + ["places"]
    w, h = state["size"]
    rows, nodes, marks = state["rows"], state["nodes"], state.setdefault("marks", {})
    T = {name: t["char"] for name, t in rules["terrain"].items()}
    meadow, soil, forest, rock, water = T["meadow"], T["soil"], T["forest"], T["rock"], T["water"]
    steps = E._land(state, rules)[2]
    lo, hi = rule["near"]
    n, seen = rules["marks"]["block"], state.get("seen") or {}
    held = [b["pos"] for b in state["buildings"].values()]
    at = lambda x, y: rows[y][x] if 0 <= x < w and 0 <= y < h else ""
    around = lambda x, y, r: [rows[b][a] for b in range(max(0, y - r), min(h, y + r + 1)) for a in range(max(0, x - r), min(w, x + r + 1))]
    many = lambda x, y, r, chars: sum(1 for c in around(x, y, r) if c in chars)
    open_ = (meadow, soil)
    def faces(x, y, chars, sides):         # the first side (in a fixed order) on which the neighbour is one of `chars`
        return next(([dx, dy] for dx, dy in sides if at(x + dx, y + dy) in chars), None)
    fits = {       # the ground each kind wants, and what it makes do with where the land has no such place: (fit, the side it faces)
        "ruins": ((lambda x, y: at(x, y) in open_ and many(x, y, 1, open_) == 9, lambda x, y: None),
                  (lambda x, y: at(x, y) in open_ and many(x, y, 1, open_) >= 7, lambda x, y: None)),
        "waterfall": ((lambda x, y: at(x, y) == rock and many(x, y, 2, (rock,)) >= 8 and faces(x, y, water, FRONT), lambda x, y: faces(x, y, water, FRONT)),
                      (lambda x, y: at(x, y) == rock and faces(x, y, water, FRONT), lambda x, y: faces(x, y, water, FRONT)),
                      (lambda x, y: at(x, y) != water and rock in around(x, y, 2) and faces(x, y, water, FRONT), lambda x, y: faces(x, y, water, FRONT)),
                      (lambda x, y: at(x, y) != water and rock in around(x, y, 3) and faces(x, y, water, FRONT), lambda x, y: faces(x, y, water, FRONT))),
        "cave": ((lambda x, y: at(x, y) == rock and many(x, y, 1, (rock,)) >= 6 and faces(x, y, open_ + (forest,), FRONT), lambda x, y: faces(x, y, open_ + (forest,), FRONT)),
                 (lambda x, y: at(x, y) == rock and many(x, y, 1, (rock,)) >= 4 and faces(x, y, open_ + (forest,), FRONT), lambda x, y: faces(x, y, open_ + (forest,), FRONT))),
        "pond": ((lambda x, y: at(x, y) in open_ + (forest,) and faces(x, y, water, FRONT) and many(x, y, 2, (water,)) <= 8, lambda x, y: faces(x, y, water, FRONT)),
                 (lambda x, y: at(x, y) in open_ + (forest,) and faces(x, y, water, SIDES), lambda x, y: faces(x, y, water, SIDES))),
    }
    rng = E.Rng(state["seed"] * 69069 + 23)
    put = []
    for kind in rule["kinds"]:
        if kind not in fits or any(m["kind"] == kind for m in marks.values()):
            continue
        roll = rng.next()              # drawn for every kind, so that a land without rock still has its other places where they would be
        for fit, face in fits[kind]:
            free = [(x, y) for y in range(3, h - 3) for x in range(3, w - 3) if steps[y * w + x] >= lo and f"{x},{y}" not in nodes and fit(x, y)
                    and all(abs(x - m["pos"][0]) + abs(y - m["pos"][1]) >= rule["apart"] for m in marks.values()) and all(abs(x - p[0]) + abs(y - p[1]) >= 5 for p in held)]
            unseen = [s for s in free if f"{s[0] // n},{s[1] // n}" not in seen]
            near = [s for s in unseen or free if steps[s[1] * w + s[0]] <= hi]
            spots = near or unseen or free
            if spots:
                x, y = spots[roll % len(spots)]
                mid = f"m{max([int(k[1:]) for k in marks] + [0]) + 1}"
                marks[mid] = dict({"id": mid, "kind": kind, "pos": [x, y]}, **({"face": face(x, y)} if face(x, y) else {}))
                put.append(marks[mid])
                break
    return put


def found(state, rules, mark):
    """Someone has come upon one of these places: what there is to fetch round it is there from now on (stone from the
    ruins, fish below the waterfall, ore at the cave's mouth, reeds round the pond), on free ground of the kind it
    needs, the nearest first."""
    k = E.place_rule(rules, mark["kind"])
    kind, many = (k.get("around") or [None, 0])
    if not kind or kind not in rules["nodes"]:
        return
    w, h = state["size"]
    rows, nodes = state["rows"], state["nodes"]
    T = {name: t["char"] for name, t in rules["terrain"].items()}
    taken = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values()} | {tuple(m["pos"]) for m in (state.get("marks") or {}).values()}
    want = rules["nodes"][kind].get("terrain")
    shore = lambda x, y: rows[y][x] != T["water"] and any(0 <= x + dx < w and 0 <= y + dy < h and rows[y + dy][x + dx] == T["water"] for dx, dy in SIDES)
    ok = {"shore": shore, "rock": lambda x, y: rows[y][x] == T["rock"]}.get(want, lambda x, y: rows[y][x] in (T["meadow"], T["soil"]))
    x0, y0 = mark["pos"]
    spots = sorted((abs(x - x0) + abs(y - y0), y, x) for y in range(max(0, y0 - 3), min(h, y0 + 4)) for x in range(max(0, x0 - 3), min(w, x0 + 4))
                   if (x, y) != (x0, y0) and f"{x},{y}" not in nodes and (x, y) not in taken and ok(x, y))
    for _, y, x in spots[:many]:
        nodes[f"{x},{y}"] = {"kind": kind, "stock": rules["nodes"][kind]["stock"], "back": 0}


def season(state, rules) -> str:
    return E.clock(state, rules)["season"]


def outing(state, rules, bot, m, called, d, fresh) -> tuple:
    """The line for an outing to one of these places, as the options read it: (text, brief), or ("", "")."""
    if not fresh:
        return "", ""
    kind, s = m["kind"], season(state, rules)
    if kind == "ruins":
        return (f"look round {called}, {d} steps away: who lived there, and what did they leave behind?", f"look round {called} ({d} steps away)")
    if kind == "waterfall":
        if s == "summer":
            return (f"swim in the pool under {called}, {d} steps away: cold, clear water, and whoever has swum there is rested and glad of it all day",
                    f"swim under {called} ({d} steps away)")
        if s == "winter":
            return (f"go and see {called}, {d} steps away: in the cold it hangs frozen over the rock", f"go and see {called} frozen ({d} steps away)")
        return (f"sit by {called}, {d} steps away, and listen to the water: whoever has sat there is rested and glad", f"sit by {called} ({d} steps away)")
    if kind == "cave":
        return (f"go into {called} with a torch, {d} steps away, and see how far back it goes", f"go into {called} ({d} steps away)")
    if kind == "pond":
        return (f"sit by {called}, {d} steps away, among the reeds and the lilies: a quiet place, and two who sit there together come back closer",
                f"sit by {called} ({d} steps away)")
    return "", ""


def weigh(state, rules, bot, kind, tr) -> float:
    """How much a stand-in mind wants an outing to one of these places (the decision model is asked on the device)."""
    if kind == "ruins":
        return 7 + 26 * tr["curious"]
    if kind == "waterfall":
        return (10 if season(state, rules) == "summer" else 5) + 16 * tr["curious"] + (100 - bot["energy"]) * 0.12
    if kind == "cave":
        return 5 + 28 * tr["curious"] - 8 * tr["careful"]
    if kind == "pond":
        partner = bot.get("pair") and (state["bots"].get(bot["pair"]) or {}).get("task") is None
        return 7 + 12 * (1 - tr["sociable"]) + 6 * tr["curious"] + (10 if partner else 0)
    return 0


GLAD = {"ruins": "a look round the old ruins", "cave": "going into the cave", "pond": "a while by the lily pond"}


def glad(state, rules, kind) -> str:
    """What someone is glad of after an outing here (for the feeling's why)."""
    if kind == "waterfall":
        return {"summer": "a swim under the waterfall", "winter": "the waterfall hung with ice"}.get(season(state, rules), "an hour by the waterfall")
    return GLAD.get(kind, "")


def visited(state, rules, bot, m, done, events):
    """What an outing to one of these places did, beyond rest and gladness (said in its rules): the first to look round
    the ruins finds something its people left behind, the first in the cave what is painted on its walls; in summer
    the swim under the waterfall rests the more; two at the lily pond together come away closer."""
    t, k = state["tick"], E.place_rule(rules, m["kind"])
    if m["kind"] == "waterfall" and (bot["task"] or {}).get("swim"):
        bot["energy"] = round(min(100.0, bot["energy"] + k.get("swim", 0)), 3)
        done["swam"] = True
    if k.get("finds") and not m.get("relic"):
        what = k["finds"][int(E._noise(state["seed"], 9173 + int(m["id"][1:]), 0) * len(k["finds"]))]
        m["relic"] = {"by": bot["id"], "t": t, "what": what}
        E._feel(bot, "wonder", t, 480, what)
        E._count(state, rules, bot, "relic")
        events.append({"t": t, "k": "relic", "bot": bot["id"], "mark": m["id"], "kind": m["kind"], "what": what, "pos": list(m["pos"])})
    if k.get("closer"):
        with_ = [o for o in (state["bots"][q] for q in sorted(state["bots"])) if o is not bot and o["task"] and o["task"]["kind"] == "outing" and o["task"]["arg"] == m["id"]
                 and not o["task"]["path"] and abs(o["pos"][0] - bot["pos"][0]) + abs(o["pos"][1] - bot["pos"][1]) <= 2]
        for o in with_:
            for a, c in ((bot, o), (o, bot)):
                bond = a["bonds"].setdefault(c["id"], {"k": 0.0, "l": 0.0})
                bond["k"] = round(min(1.0, bond["k"] + 0.02), 3)
                bond["l"] = round(min(1.0, bond["l"] + k["closer"]), 3)
        if with_:
            done["with"] = [o["id"] for o in with_]


def dry(state, rules) -> set:
    """Where nobody gets wet: in a cave the town knows of."""
    if not part(state, rules):
        return set()
    return {tuple(m["pos"]) for m in E.found_places(state) if (E.place_rule(rules, m["kind"]) or {}).get("dry")}


# What someone is doing out there, and has done (for the models and the page's words)
def visiting(task, kind, his) -> str:
    if task["path"]:
        return {"ruins": f"on {his} way out to the old ruins", "waterfall": f"on {his} way out to the waterfall", "cave": f"on {his} way out to the cave",
                "pond": f"on {his} way out to the lily pond"}.get(kind, "")
    return {"ruins": "looking round the old ruins", "waterfall": "swimming under the waterfall" if task.get("swim") else "sitting by the waterfall",
            "cave": "exploring the cave with a torch", "pond": "sitting by the lily pond"}.get(kind, "")


DID = {"ruins": "looked round the old ruins", "cave": "went into the cave with a torch", "pond": "sat by the lily pond"}


def did(e) -> str:
    if e.get("place") == "waterfall":
        return "swam under the waterfall" if e.get("swam") else "sat by the waterfall"
    return DID.get(e.get("place"), "")
