"""The world: what exists, what a bot may do right now, and what one tick changes. It needs no model.

The whole world is one JSON-able dict (`state`). Two things change it: step(), which moves time on by one tick (one
world minute), and command(), which carries out a choice a mind made. Given the same state and the same commands at
the same ticks, the world always turns out the same; that is what makes rewinding possible (record.py). So nothing
here may depend on the clock, on dict order of anything unsorted, or on Python's own random numbers.

A mind never changes the world directly. It picks one of options(): what is possible for that bot at this moment.
"""

from __future__ import annotations

import hashlib
import heapq
import json

from . import bots as botlib
from . import mapgen

ENGINE = 32         # goes up whenever a change here makes the same commands lead to another world (see record.py)
MASK = (1 << 64) - 1
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))
BUILDABLE = ("shelter", "store", "field", "workshop", "well", "meeting_place", "weaver", "kiln", "smithy", "pen", "monument", "shrine",      # what a town builds for all (a bridge too, where the land has a place for one)
             "jetty", "lodge", "quarry", "lighthouse", "mill", "school", "bathhouse", "healer")                                                                                                # and, once it is a town, out where the land gives most
OPEN = ("field", "bridge")     # what stands on a tile without being in anyone's way: a field is open ground, a bridge is there to be walked over
GATHERED = ("food", "wood", "stone", "reeds", "clay", "ore", "herbs")      # what the land gives
MATERIALS = ("reeds", "clay", "ore", "herbs")                      # of those, what is only good for making things
MADE = ("cloth", "bricks", "iron")                                 # what is made of those, to make other things of
ROOFS = ("shelter", "store", "workshop", "house")       # what keeps the cold and the rain off whoever is inside
WAIT = 6            # ticks two stay together when they are told to wait for words that are on their way
STARVING = 88       # hunger from which the body takes over: it eats what it carries, and goes for food if it carries none
BLOCK = 180         # the sky holds for three world hours at a time
SKIES = ("clear", "cloudy", "fog", "rain", "storm", "snow")


class Rng:
    """A small random generator (splitmix64) whose whole state is one number kept in the world."""

    def __init__(self, s):
        self.s = s & MASK

    def next(self) -> int:
        self.s = (self.s + 0x9E3779B97F4A7C15) & MASK
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return z ^ (z >> 31)

    def random(self) -> float:
        return (self.next() >> 11) / (1 << 53)

    def randint(self, a, b) -> int:
        return a + self.next() % (b - a + 1)

    def choice(self, seq):
        return seq[self.next() % len(seq)]


# -- making a world ----------------------------------------------------------------------------------------------------
def new_world(seed: int, rules: dict, name: str = "New town") -> dict:
    rng = Rng(seed)
    founding = rules.get("land") if (rules.get("start") or {}).get("land") else None      # a world made from 8.0 on: land of its own, and founders who choose where to settle
    if founding:
        rows, nodes, land = mapgen.make_land(rng, rules)
        center = list(land["arrival"])               # (the town's middle is where they come in, until they have chosen: see the `settle` command)
    else:
        rows, nodes, center = mapgen.make(rng, rules)
    later = _later(rules)
    wet = None
    if founding:               # (clay lies by the water: in a land of 8.0 it is dug from wet soil, by the rivers and the shores)
        river = {tuple(p) for p in land["rivers"]}
        water = rules["terrain"]["water"]["char"]
        near = mapgen._sums(len(rows[0]), len(rows), lambda x, y: rows[y][x] == water or (x, y) in river)
        wet = {"clay": lambda x, y: 1.0 if mapgen._within(near, len(rows[0]), len(rows), x, y, 3) else 0.15}
    mapgen.add(Rng(seed * 2862933555777941757 + 3037000493), rows, nodes, rules, later, scale=founding["climates"][land["climate"]].get("nodes") if founding else None, where=wet)
    state = {"v": 1, "name": name, "seed": seed, "tick": rules["day"] // 4, "size": [len(rows[0]), len(rows)], "rows": rows,
             "nodes": nodes, "center": center, "bots": {}, "gone": {}, "buildings": {}, "next": 1, "customs": [], "nodes_v": 1, "seeded": later}
    if founding:
        state["land"] = {"climate": land["climate"], "height": land["height"], "rivers": land["rivers"]}
        state["arriving"] = {"sites": land["sites"] or [{"pos": list(land["arrival"]), "why": "where they came into the land", "kind": "open"}],      # (never seen without one: 420 lands of every kind had three)
                             "at": land["arrival"], "from": land["from"]}
        come = _arrivals(state, rules, land["arrival"], rules["start"]["bots"])
    taken = set()
    who = Rng(seed * 2654435761 + 97)       # the founders come from numbers of their own: another land, or more of them, and they stay who they are
    for i in range(rules["start"]["bots"]):
        bid = f"b{state['next']}"
        state["next"] += 1
        nm = botlib.new_name(who, taken)
        taken.add(nm)
        pos = [center[0] + who.randint(-3, 3), center[1] + who.randint(-3, 3)]
        if founding:                               # (they stand together where they came in, on the land)
            pos = list(come[i % len(come)])
        b = botlib.new_bot(who, bid, nm, pos, state["tick"] - rules["day"] * who.randint(rules["life"]["adult_days"], rules["life"]["adult_days"] * 3),
                           food=rules["start"]["food_each"], others=state["bots"].values(), sex=botlib.SEXES[(i + seed) % 2])      # in turn: a town of four has two of each
        state["bots"][bid] = b
    state["rng"] = rng.s
    # what whoever made the world asked for: a founder rolled again (everything about it but where and when it was
    # born, from numbers of its own, so the others stay who they are), a name, a nature
    for i, want in enumerate(rules["start"].get("founders") or []):
        b = state["bots"].get(f"b{i + 1}")
        if not b or not isinstance(want, dict):
            continue
        if want.get("roll"):
            own = Rng(seed * 1000003 + (i + 1) * 7919 + int(want["roll"]) * 104729)
            rest = [o for o in state["bots"].values() if o is not b]
            fresh = botlib.new_bot(own, b["id"], botlib.new_name(own, {o["name"] for o in rest}), b["pos"], b["born"], food=rules["start"]["food_each"], others=rest)
            b.update({k: fresh[k] for k in ("name", "traits", "hue", "shape", "look", "quirk", "likes", "speech", "dream")})
        name = clean_name(want.get("name"), 14)
        if name and name not in {o["name"] for o in state["bots"].values() if o is not b}:
            b["name"] = name
        if want.get("sex") in botlib.SEXES:
            b["sex"] = want["sex"]
        for t, v in (want.get("traits") or {}).items() if isinstance(want.get("traits"), dict) else ():
            if t in b["traits"] and isinstance(v, (int, float)):
                b["traits"][t] = round(max(0.0, min(1.0, float(v))), 2)
    taken = set()
    for bid in sorted(state["bots"], key=lambda k: int(k[1:])):          # what each is called, once they are who they will be
        state["bots"][bid]["byname"] = botlib.byname(state["bots"][bid], taken)
        taken.add(state["bots"][bid]["byname"])
    custom = " ".join(str(rules["start"].get("custom") or "").split())[:160]
    if custom:
        state["customs"].append(custom)
    if founding:                                   # what lies out on the land is put down once they have settled (a good way from where they did); until then they wait together
        for b in state["bots"].values():
            b["task"] = {"kind": "idle", "arg": "", "path": [], "left": 10 ** 6, "wait": 0, "arriving": True}
        if rules["start"].get("hard") in (rules.get("hard") or {}):
            state["hard"] = rules["start"]["hard"]
            _herbs(state, rules)
        return state
    if rules.get("islet") and since(rules, "bridges", state["tick"]) and not _bridge_site(state, rules):
        # a land with nothing beyond its water gets a small island in it, within reach of a bridge
        mapgen.islet(Rng(seed * 6364136223846793005 + 1442695040888963407), rows, nodes, rules, center, lambda: bool(_bridge_site(state, rules)))
    if rules.get("flocks"):
        _seed_sheep(state, rules, Rng(seed * 48271 + 11))
        state["seeded"] = state["seeded"] + ["sheep"]
    if rules.get("marks"):
        _seed_marks(state, rules, Rng(seed * 69069 + 5))
        state["seeded"] = state["seeded"] + ["marks"]
    if rules.get("crops"):
        state["seeded"] = state["seeded"] + ["ways"]       # (no way runs under anything here: see the `seed` command)
    if rules["start"].get("hard") in (rules.get("hard") or {}):       # what its maker chose: hard times, some or many (see hard())
        state["hard"] = rules["start"]["hard"]
        _herbs(state, rules)
    return state


def look_of(state, rules):
    """How a world of 8.0 looks on the page, from its climate with a touch of its own seed: a tint for each kind of
    ground ([hue turn in degrees, saturation times, lightness times]), the colour of its shores, its kinds of tree
    with their weights, the colours of its roofs and walls. None for a world of before (the page draws it as ever)."""
    land = state.get("land")
    if not land or not rules.get("land"):
        return None
    clim = rules["land"]["climates"][land["climate"]]
    look, j = clim["look"], lambda i: _noise(state["seed"], 8301, i)
    tint = {ch: [round(h + (j(i) - 0.5) * 10, 1), round(s * (0.94 + 0.12 * j(10 + i)), 3), round(l * (0.97 + 0.06 * j(20 + i)), 3)]
            for i, (ch, (h, s, l)) in enumerate(sorted(look["tint"].items()))}
    roofs, k = list(look["roof"]), int(j(40) * len(look["roof"]))
    return {"climate": land["climate"], "name": clim["name"], "tint": tint, "shore": look.get("shore"), "trees": dict(clim["trees"]),
            "roofs": roofs[k:] + roofs[:k], "walls": list(look["wall"])}

# -- a world made from 8.0 on: the founders arrive, and choose where to settle ---------------------------------------------
def land_of(state, rules):
    """The rules part "land" for a world made from 8.0 on (its land, its founding, a town that grows its own way);
    None for every world from before, which keeps its land, its square and its look."""
    return rules.get("land") if state.get("land") else None


def _arrivals(state, rules, at, n) -> list:
    """Where the founders stand when they come in: the n walkable tiles nearest the one they come in by."""
    w, h = state["size"]
    walk = lambda x, y: 0 <= x < w and 0 <= y < h and state["rows"][y][x] in {rules["terrain"][k]["char"] for k in ("meadow", "soil", "forest")}
    spots = sorted((abs(x - at[0]) + abs(y - at[1]), y, x) for y in range(max(0, at[1] - 6), min(h, at[1] + 7)) for x in range(max(0, at[0] - 6), min(w, at[0] + 7)) if walk(x, y))
    return [[x, y] for _, y, x in spots[:max(1, n)]] or [list(at)]


SETTLE_LIKES = {"river": {"generous": 0.5, "careful": 0.4, "sociable": 0.3}, "water": {"sociable": 0.4, "generous": 0.4, "curious": 0.2},
                "forest": {"hardworking": 0.5, "curious": 0.4}, "rock": {"hardworking": 0.5, "stubborn": 0.5},
                "soil": {"careful": 0.6, "generous": 0.3}, "open": {"sociable": 0.5, "curious": 0.3}}


def settle_votes(state, rules) -> dict:
    """Where each founder wants to settle, by its nature, with a little chance in it (for a town that asks no model):
    {bot: the place's number}."""
    arr = state.get("arriving") or {}
    votes = {}
    for bid in sorted(state["bots"], key=lambda k: int(k[1:])):
        bot = state["bots"][bid]
        like = lambda i, s: sum(w * (bot["traits"].get(t, 0.5) - 0.5) for t, w in sorted(SETTLE_LIKES.get(s["kind"], {}).items())) + 0.25 * _noise(state["seed"], 8101 + i, int(bid[1:]))
        votes[bid] = max(range(len(arr.get("sites") or [])), key=lambda i: (like(i, arr["sites"][i]), -i))
    return votes


def _found_town(state, rules, cmd):
    """The founders have chosen where to settle (cmd: {"settle": the place's number, "votes": {bot: number}}): the town's
    middle is there from now on, what lies out on the land is put down a good way from it, and they all walk there."""
    arr, t = state.get("arriving"), state["tick"]
    i = cmd.get("settle")
    if not arr or not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < len(arr["sites"]):
        return []
    site = arr["sites"][i]
    state["center"] = list(site["pos"])
    del state["arriving"]
    state["founded"] = {"t": t, "site": i, "why": site["why"], "kind": site["kind"], "from": arr["from"]}
    if rules.get("flocks") and "sheep" not in state["seeded"]:
        _seed_sheep(state, rules, Rng(state["seed"] * 48271 + 11))
        state["seeded"] = state["seeded"] + ["sheep"]
    if rules.get("marks") and "marks" not in state["seeded"]:
        _seed_marks(state, rules, Rng(state["seed"] * 69069 + 5))
        state["seeded"] = state["seeded"] + ["marks"]
    places.seed(state, rules)          # (more places, engine 32: the ruins, the waterfall, the cave, the lily pond)
    if rules.get("crops") and "ways" not in state["seeded"]:
        state["seeded"] = state["seeded"] + ["ways"]
    camp = _arrivals(state, rules, state["center"], len(state["bots"]) + 9)[1:]       # (round the place itself, where the fire will burn)
    for n, bid in enumerate(sorted(state["bots"], key=lambda k: int(k[1:]))):
        bot = state["bots"][bid]
        spot = camp[n % len(camp)] if camp else state["center"]
        _, prev = reach(state, rules, bot["pos"], far=True)
        bot["task"] = {"kind": "idle", "arg": "", "path": _way(state, prev, spot), "left": 3, "wait": 0}
    votes = {str(k): int(v) for k, v in sorted((cmd.get("votes") or {}).items()) if k in state["bots"] and isinstance(v, int) and not isinstance(v, bool)}
    state["nodes_v"] = state.get("nodes_v", 0) + 1
    return [{"t": t, "k": "founded", "site": i, "pos": list(site["pos"]), "why": site["why"], "from": arr["from"], "votes": votes,
             "for": sum(1 for v in votes.values() if v == i), "of": len(votes)}]


def _later(rules) -> list:
    """The kinds of thing on the land that a later version added (reeds, clay, ore), in the order of the rules."""
    return [k for k, n in rules["nodes"].items() if n.get("later")]


def since(rules, key, t):
    """A part of the rules that a world from before was given later ("assembly", "make", "skills" …): it holds from the
    moment it was given (rules["since"]), so that the past of such a world plays as it was. None before that, or
    without it."""
    part = rules.get(key)
    return part if part and t >= (rules.get("since") or {}).get(key, 0) else None


def digest(state: dict) -> str:
    return hashlib.sha256(json.dumps(state, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# -- the map -----------------------------------------------------------------------------------------------------------
def _chars(rules):
    return {t["char"]: name for name, t in rules["terrain"].items()}


def terrain(state, rules, x, y) -> str:
    return _chars(rules)[state["rows"][y][x]]


def building_at(state, x, y):
    for b in state["buildings"].values():
        if b["pos"][0] == x and b["pos"][1] == y:
            return b
    return None


def _costs(state, rules):
    """Steps it takes to enter each tile (0: can't), as one flat list. Where many feet have gone a trail is worn in,
    which makes forest and rock quicker to cross; a paved path is quick whatever lies under it."""
    w, h = state["size"]
    key = ("costs", state["seed"], hash(tuple(state["rows"])), state["tick"], state.get("ways_v", 0), len(state["buildings"]), sum(1 for b in state["buildings"].values() if b["done"]))
    hit = _memo.get("costs")
    if hit and hit[0] == key:
        return hit[1]
    by_char = {t["char"]: t["cost"] for t in rules["terrain"].values()}
    cost = [by_char[c] for row in state["rows"] for c in row]
    rule = since(rules, "trails", state["tick"])
    if rule:
        ease = {rules["terrain"][name]["char"]: c for name, c in rule["ease"].items()}
        rows = state["rows"]
        for k, wear in (state.get("trails") or {}).items():
            if wear >= rule["trail"]:
                x, _, y = k.partition(",")
                x, y = int(x), int(y)
                if rows[y][x] in ease:
                    cost[y * w + x] = ease[rows[y][x]]
        for k in state.get("paved") or {}:
            x, _, y = k.partition(",")
            if cost[int(y) * w + int(x)]:
                cost[int(y) * w + int(x)] = 1
    crops = since(rules, "crops", state["tick"])
    for b in state["buildings"].values():
        if b["kind"] in ("path", "bridge") and b["done"]:
            for x, y in b.get("span") or [b["pos"]]:     # a bridge is walked over along its whole span
                cost[y * w + x] = 1
        elif crops and b["kind"] == "field":             # a field is open ground, but nobody walks through the crop who can go round it
            x, y = b["pos"]
            if cost[y * w + x]:
                cost[y * w + x] = max(cost[y * w + x], crops["step"])
    for part in (state.get("wall") or {}).get("parts", ()):
        if part["done"] and part["kind"] != "gate":      # a wall that stands lets nobody through; its gates do
            for x, y in part["tiles"]:
                cost[y * w + x] = 0
    _memo["costs"] = (key, cost)
    return cost


def _tread(state, rules, pos, taken):
    """Someone has stepped onto a tile: where many do, a trail wears in. (Not where something stands, nor on a path
    that is paved already.) A tile that becomes a trail, or a well-trodden one, changes what the page draws."""
    rule = since(rules, "trails", state["tick"])
    if not rule or (pos[0], pos[1]) in taken or state["rows"][pos[1]][pos[0]] == rules["terrain"]["water"]["char"]:      # (nor on the planks of a bridge)
        return
    key = f"{pos[0]},{pos[1]}"
    if key in (state.get("paved") or {}):
        return
    trails = state.setdefault("trails", {})
    was = trails.get(key, 0)
    if was < rule["most"]:
        trails[key] = was + 1
        if was + 1 in (rule["trail"], rule["road"]):
            state["ways_v"] = state.get("ways_v", 0) + 1


def _under(state, rules) -> set:
    """The tiles on which something stands that no way runs under ("x,y"): none is paved there, and the trail that ran
    there is gone. (A bridge is a way itself. Empty in a world from before this was so.)"""
    if not since(rules, "crops", state["tick"]):
        return set()
    return {f"{b['pos'][0]},{b['pos'][1]}" for b in state["buildings"].values() if b["kind"] != "bridge"}


def _may_pave(state, rules) -> bool:
    """May more be paved? A village paves its busiest way, a town its streets: so many stretches at each age (rules: trails.pave.most)."""
    most = rules["trails"]["pave"].get("most")
    return not most or len(state.get("paved") or {}) < most[min(age(state, rules), len(most) - 1)]


def worn(state, rules, least=None) -> list:
    """The tiles a trail runs over, as [x, y, how]: how is 1 for a trail, 2 for one trodden deep, 3 for a paved path."""
    rule = since(rules, "trails", state["tick"]) or {}
    out = []
    for k, wear in (state.get("trails") or {}).items():
        if rule and wear >= rule["trail"]:
            x, _, y = k.partition(",")
            out.append([int(x), int(y), 2 if wear >= rule["road"] else 1])
    for k in state.get("paved") or {}:
        x, _, y = k.partition(",")
        out.append([int(x), int(y), 3])
    return sorted(out)


def step_cost(state, rules, x, y) -> int:
    """Ticks it takes to step onto one tile (0: nobody can)."""
    return _costs(state, rules)[y * state["size"][0] + x]


REACH = 70          # a bot looks this many steps around itself; what lies further it must walk towards first
_memo = {}          # work that only depends on the state, kept so it isn't done twice in a tick (never part of the state)


def _sides(w, h):
    key = ("sides", w, h)
    if key not in _memo:
        _memo[key] = [[ny * w + nx for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if 0 <= nx < w and 0 <= ny < h]
                      for y in range(h) for x in range(w)]
    return _memo[key]


def reach(state, rules, start, far=False):
    """How far the tiles around `start` are on foot, and the way back: (dist, prev), flat lists; -1 where there's no
    way within REACH steps (`far`: no way at all; that search is for a body that must find food wherever it is).
    A building can be walked to and away from, never through; fields are open ground."""
    w, h = state["size"]
    walls = sorted(b["pos"][1] * w + b["pos"][0] for b in state["buildings"].values() if b["kind"] not in OPEN)
    key = ("reach", state["seed"], hash(tuple(state["rows"])), state["tick"], start[0], start[1], tuple(walls),
           sum(1 for b in state["buildings"].values() if b["done"]), state.get("ways_v", 0))
    slot = "far_reach" if far else "last_reach"
    hit = _memo.get(slot)
    if hit and hit[0] == key:
        return hit[1]
    cost, sides, walls = _costs(state, rules), _sides(w, h), set(walls)
    dist, prev = [-1] * (w * h), [-1] * (w * h)
    s = start[1] * w + start[0]
    dist[s] = 0
    heap = [(0, s)]
    most = 10 ** 9 if far else REACH
    while heap:
        d, i = heapq.heappop(heap)
        if d != dist[i] or d >= most or (i in walls and i != s):
            continue
        for j in sides[i]:
            c = cost[j]
            if c and (dist[j] < 0 or d + c < dist[j]):
                dist[j], prev[j] = d + c, i
                heapq.heappush(heap, (d + c, j))
    _memo[slot] = (key, (dist, prev))
    return dist, prev


def _way(state, prev, goal) -> list:
    w = state["size"][0]
    out, i = [], goal[1] * w + goal[0]
    while prev[i] >= 0:
        out.append([i % w, i // w])
        i = prev[i]
    return out[::-1]


def _towards(state, rules, start, goal) -> list:
    """The way from `start` to `goal`. When the goal lies further than a bot can see (REACH), the way to the spot
    within sight that is closest to it. [] when it is there already, or when there is no way at all."""
    dist, prev = reach(state, rules, start)
    w = state["size"][0]
    if dist[goal[1] * w + goal[0]] >= 0:
        return _way(state, prev, goal)
    best = None
    for i, d in enumerate(dist):
        if d > 0:
            x, y = i % w, i // w
            key = (abs(x - goal[0]) + abs(y - goal[1]), d, y, x)
            if best is None or key < best[0]:
                best = (key, [x, y])
    return _way(state, prev, best[1]) if best else []


def _go_on(state, rules, bot, goal) -> bool:
    """Its way ended before it got there (the place was further than it could see): take the next stretch. False
    when there is no way, or it has tried long enough."""
    task = bot["task"]
    if task.get("legs", 0) >= 6:
        return False
    path = _towards(state, rules, bot["pos"], goal)
    if not path:
        return False
    task["path"], task["legs"] = path, task.get("legs", 0) + 1
    return True


def _nearest(state, dist, spots):
    """The closest of `spots` ([x, y] lists) that can be reached, ties broken by position; None if none can."""
    w = state["size"][0]
    best = None
    for x, y in spots:
        d = dist[y * w + x]
        if d >= 0 and (best is None or (d, y, x) < best[0]):
            best = ((d, y, x), [x, y])
    return (best[1], best[0][0]) if best else (None, -1)


# -- time --------------------------------------------------------------------------------------------------------------
def clock(state, rules) -> dict:
    day_len = rules["day"]
    day = state["tick"] // day_len
    minute = state["tick"] % day_len
    dusk, dawn = rules["night"]
    turn = day // rules["season_days"] + rules.get("first_season", 0)        # a world may begin in another season than spring
    out = {"day": day, "minute": minute, "hour": minute // 60, "night": minute >= dusk or minute < dawn,
           "season": rules["seasons"][turn % len(rules["seasons"])], "year": day // (rules["season_days"] * len(rules["seasons"]))}
    moon = since(rules, "moon", state["tick"])
    if moon:                       # the moon goes round in so many days: 0 is no moon, 4 the full moon (where a land's round begins follows from its seed)
        nights = day if minute >= dawn else day - 1                # (the night that began yesterday evening is still that night's moon)
        out["moon"] = ((nights + state["seed"]) % moon["days"]) * 8 // moon["days"]
    return out


# -- the sky -----------------------------------------------------------------------------------------------------------
SKY = {   # from how wet the air is: (rain or snow, a storm, clouds); a storm also needs wind, except in summer
    "spring": (0.698, 0.874, 0.575), "summer": (0.784, 0.86, 0.656), "autumn": (0.656, 0.837, 0.52), "winter": (0.656, 0.85, 0.52),
}


def _noise(seed, salt, i) -> float:
    """A number from 0 to 1 that depends on nothing but the world's seed, `salt` and `i`."""
    z = (seed * 0x9E3779B97F4A7C15 + salt * 0xBF58476D1CE4E5B9 + i * 0x94D049BB133111EB) & MASK
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
    return ((z ^ (z >> 31)) >> 11) / (1 << 53)


def _drift(seed, salt, block, span) -> float:
    """Noise that changes smoothly over `span` blocks: weather comes and goes, it doesn't flicker."""
    i, f = divmod(block, span)
    f = f / span
    f = f * f * (3 - 2 * f)
    return _noise(seed, salt, i) * (1 - f) + _noise(seed, salt, i + 1) * f


def _sky(seed, rules, block) -> tuple:
    """(the sky, the wind) for one block of time."""
    w = rules["weather"]
    tick = block * BLOCK
    day, hour = tick // rules["day"], (tick % rules["day"]) // 60
    season = rules["seasons"][(day // rules["season_days"] + rules.get("first_season", 0)) % len(rules["seasons"])]
    wet, wind = _drift(seed, 11, block, 3) + w.get("wet", 0.0), _drift(seed, 23, block, 2)
    falls, storm, clouds = SKY.get(season, SKY["spring"])
    if wet >= storm and (wind >= 0.43 or season == "summer"):
        sky = "storm"
    elif wet >= falls:
        sky = "snow" if season == "winter" else "rain"
    elif 4 <= hour < 9 and season in ("spring", "autumn") and wind < 0.36 and wet >= clouds - 0.1:
        sky = "fog"
    else:
        sky = "cloudy" if wet >= clouds else "clear"
    return sky, round(wind, 2), season


def weather(state, rules, tick=None) -> dict:
    """The sky at a moment: {"sky": one of SKIES, "wind": 0 to 1, "snow": how much snow lies (0 to 1), "cold": does
    it bite whoever has no roof}. It depends on nothing but the world's seed, its rules and the time, so the past
    always shows the sky it had. A world without weather in its rules has a clear, still sky."""
    w = rules.get("weather")
    t = state["tick"] if tick is None else tick
    if not w or t < w.get("from", 0):
        return {"sky": "clear", "wind": 0.0, "snow": 0.0, "cold": False, "none": True}
    block, seed = t // BLOCK, state["seed"]
    key = ("sky", seed, block, w.get("wet", 0.0), w.get("from", 0), rules["season_days"], rules.get("first_season", 0), rules["day"])
    hit = _memo.get("last_sky")
    if not hit or hit[0] != key:
        snow = 0.0
        for b in range(max(w.get("from", 0) // BLOCK, block - 16), block + 1):      # snow that fell lies for a while; rain and a mild day take it away
            sky, wind, season = _sky(seed, rules, b)
            snow += 0.2 if sky == "snow" or (sky == "storm" and season == "winter") else -0.3 if sky in ("rain", "storm") else -0.02 if season == "winter" else -0.15
            snow = max(0.0, min(1.0, snow))
        hit = _memo["last_sky"] = (key, {"sky": sky, "wind": wind, "snow": round(snow, 2), "winter": season == "winter"})
    out = dict(hit[1])
    c = state.get("calamity") if rules.get("calamities") else None
    if c and c["at"] <= t < c["until"] and c["kind"] == "drought" and out["sky"] != "clear":
        out["sky"], out["dry"] = "clear", True          # a drought: whatever the air would have brought, nothing falls
    elif c and c["at"] <= t < c["until"] and c["kind"] == "blizzard":
        out["sky"], out["wind"], out["snow"], out["blizzard"] = "storm", 1.0, 1.0, True
    elif state.get("snowed") is not None and 0 <= t - state["snowed"] < 2160:       # (what a blizzard left lies for a day and a half)
        out["snow"] = max(out["snow"], round(1 - (t - state["snowed"]) / 2160, 2))
    sent = _sent(state, t)
    if sent:                       # a sky that whoever watches sent holds for its hours, whatever the air would have brought
        out["sky"], out["wind"], out["sent"] = ("snow" if sent == "rain" and out["winter"] else sent), min(out["wind"], 0.3), True
    dusk, dawn = rules["night"]
    minute = t % rules["day"]
    out["cold"] = out.pop("winter") and (minute >= dusk or minute < dawn or out["sky"] in ("snow", "storm"))
    return out


# -- whoever watches: what is done to the town from outside it, what the town makes of that, and what it asks for -------
# (Engine 25. A town used to know nothing of whoever watches it. Now that one can do a deed a day: send rain, clear the
# sky, leave a gift by the fire, show a sign. Whoever sees it comes to believe that someone watches over the town; a
# believer may ask for something aloud, and be answered or not. A deed enters the world as a command like any other.)
DEEDS = ("rain", "clear", "gift", "sign")
FALLS = ("rain", "storm", "snow")
SEEN = {"rain": "rain came out of a sky that held none", "snow": "snow came out of a sky that held none", "clear": "the sky cleared all at once",
        "gift": "a crate lay by the fire that nobody had brought", "comet": "a light with a long tail crossed the night sky", "rainbow": "a rainbow stood over the town though no rain had fallen"}
GRANTS = {"rain": ("rain", ""), "clear": ("clear", ""), "food": ("gift", "food"), "wood": ("gift", "wood"), "stone": ("gift", "stone"), "sign": ("sign", "")}      # the deed that answers each kind of wish


def watcher(state, rules):
    """The rules about whoever watches the town (a world from before has them from the moment it was given them)."""
    return since(rules, "watcher", state["tick"])


def _watch(state) -> dict:
    """What the world keeps of whoever watches, for whatever is about to change it: the skies that were sent, the gift
    by the fire, the sign in the sky, the wishes that wait, the name the town gave, how many deeds there were and when."""
    return state.setdefault("watch", {"deeds": 0, "day": -1, "today": 0, "skies": [], "wishes": [], "next": 1, "name": ""})


def watcher_name(state) -> str:
    """What the town has agreed to call whoever watches over it; "" while it has no name for them."""
    return (state.get("watch") or {}).get("name", "")


def whoever(state) -> str:
    """How the town speaks of whoever watches over it: by the name it gave, or without one."""
    return watcher_name(state) or "whoever watches over the town"


def _sent(state, t):
    """The sky that was sent for this moment, or None."""
    for a, b, sky in reversed((state.get("watch") or {}).get("skies") or ()):
        if a <= t < b:
            return sky
    return None


def hearth(state) -> list:
    """Where the town's fire burns: at its meeting place once that stands, in the middle of the camp before."""
    place = next((b for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["kind"] == "meeting_place" and b["done"]), None)
    return list(place["pos"]) if place else list(state["center"])


def _beside(state, rules, dist, pos):
    """A free place next to `pos` that can be walked to (the nearest); None when there is none."""
    (w, h), water = state["size"], rules["terrain"]["water"]["char"]
    walls = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["kind"] != "field"}
    spots = [[pos[0] + dx, pos[1] + dy] for dy in (-1, 0, 1) for dx in (-1, 0, 1)
             if (dx or dy) and 0 <= pos[0] + dx < w and 0 <= pos[1] + dy < h and state["rows"][pos[1] + dy][pos[0] + dx] != water and (pos[0] + dx, pos[1] + dy) not in walls]
    return _nearest(state, dist, spots)[0]


def belief(bot) -> float:
    """How much this one believes that someone watches over the town: from 0 (rain is only rain) to 1 (certain)."""
    return float(bot.get("belief", 0.0))


def believes(state, rules, bot) -> str:
    """What this one makes of it, as a word: "" while nothing has happened that asked for an explanation; then "no",
    "wonders", "yes" or "sure"."""
    rule = watcher(state, rules)
    if not rule or not (state.get("watch") or {}).get("deeds"):
        return ""
    b, k = belief(bot), rule["belief"]
    return "sure" if b >= k["sure"] else "yes" if b >= k["from"] else "wonders" if b >= k["wonders"] else "no"


def believers(state, rules) -> tuple:
    """(how many of the grown ones believe that someone watches over the town, how many grown ones there are)."""
    rule, folk = watcher(state, rules), grown(state, rules)
    return (sum(1 for b in folk if belief(b) >= rule["belief"]["from"]) if rule else 0), len(folk)


def _moved(bot, by: float):
    """What it believes moves: a little more easily in the curious, less in the stubborn; never below none or past certain."""
    if by > 0:
        by *= max(0.4, min(1.6, 1 + 0.5 * (bot["traits"].get("curious", 0.5) - 0.5) - 0.6 * (bot["traits"].get("stubborn", 0.5) - 0.5)))
    bot["belief"] = round(max(0.0, min(1.0, belief(bot) + by)), 3)


def _witness(state, rules, deed, seen_as) -> list:
    """A deed is seen by whoever is awake (a gift: by whoever is awake near the fire) and heard of by everyone else:
    what each of the grown ones believes moves by that. `seen_as`: what it looked like (a key of SEEN). Returns who saw it."""
    rule, t = watcher(state, rules), state["tick"]
    at, saw = hearth(state), []
    for bot in grown(state, rules):
        awake = not (bot["task"] and bot["task"]["kind"] == "rest" and not bot["task"]["path"])
        seen = awake and (deed != "gift" or abs(bot["pos"][0] - at[0]) + abs(bot["pos"][1] - at[1]) <= rule["near"])
        _moved(bot, rule["belief"]["sign" if deed == "sign" else "seen"] if seen else rule["belief"]["told"])
        if seen:
            saw.append(bot["id"])
            _feel(bot, "amazed", t, 240, SEEN[seen_as])
    return saw


def deeds_left(state, rules) -> int:
    """How many deeds whoever watches may still do today."""
    rule, w = watcher(state, rules), state.get("watch") or {}
    return max(0, rule["deeds"] - (w.get("today", 0) if w.get("day") == state["tick"] // rules["day"] else 0)) if rule else 0


def deed_fits(state, rules, deed, what="") -> str:
    """Why this deed can't be done just now, in words for whoever watches; "" when it can."""
    rule = watcher(state, rules)
    if not rule:
        return "This world knows no deeds."
    if deed not in DEEDS or (deed == "gift" and what not in rule["gift"]):
        return "There is no such deed."
    if not deeds_left(state, rules):
        return "You have done your deed for today."
    sky = weather(state, rules)
    if deed in ("rain", "clear") and sky.get("none"):
        return "This world's sky never changes."
    if deed == "rain" and sky["sky"] in FALLS:
        return "It is snowing already." if sky["sky"] == "snow" else "It is raining already."
    if deed == "clear" and sky["sky"] == "clear":
        return "The sky is clear already."
    return ""


def _deed(state, rules, deed, what, events, wish=None):
    """The deed is done (deed_fits() has said it can be): the world changes, and whoever sees it is not the same after."""
    rule, t, w = watcher(state, rules), state["tick"], _watch(state)
    day = t // rules["day"]
    ev = {"t": t, "k": "deed", "deed": deed}
    events.append(ev)
    if deed in ("rain", "clear"):
        was = weather(state, rules)["sky"]
        until = (t // BLOCK + 1 + rule["sky"]) * BLOCK               # (to the end of a stretch of sky: the next one is the world's own again)
        w["skies"] = [s for s in w["skies"] if s[1] > t - 20 * BLOCK][-12:] + [[t, until, deed]]
        now = weather(state, rules)["sky"]
        ev.update(until=until, sky=now)
        if now != was:
            events.append({"t": t, "k": "sky", "sky": now, "was": was, "sent": True})
    elif deed == "gift":
        at, n = hearth(state), rule["gift"][what]
        left = n
        for s in _stores(state):
            put = min(left, _room(rules, s, what))
            if put:
                s["goods"][what] = s["goods"].get(what, 0) + put
                left -= put
        for bot in sorted(grown(state, rules), key=lambda b: (abs(b["pos"][0] - at[0]) + abs(b["pos"][1] - at[1]), int(b["id"][1:]))):       # a camp without a store: into the arms of whoever is nearest
            put = min(left, room(rules, bot, what))
            if put:
                bot["pack"][what] = bot["pack"].get(what, 0) + put
                left -= put
        w["gift"] = {"t": t, "what": what, "n": n - left, "pos": at, "until": t + rules["day"] // 2}
        ev.update(what=what, n=n - left, pos=at)
    else:
        w["sign"] = {"t": t, "kind": "comet" if clock(state, rules)["night"] else "rainbow", "until": t + rule["sign"]}
        ev.update(sign=w["sign"]["kind"], until=w["sign"]["until"])
    w["deeds"], w["today"], w["day"] = w["deeds"] + 1, (w["today"] if w.get("day") == day else 0) + 1, day
    w["last"] = dict({"t": t, "deed": deed}, **({"what": what, "n": ev["n"]} if deed == "gift" else {"sign": ev["sign"]} if deed == "sign" else {"sky": ev["sky"]}))
    ev["saw"] = _witness(state, rules, deed, ev.get("sign") or ("snow" if ev.get("sky") == "snow" else deed))
    if wish:
        ev["wish"] = wish


def _town_wish(state, rules) -> str:
    """What the town is shortest of that a deed could give: "food", "clear" (the sky has been against it), "rain" (the
    fields stand dry), "wood" or "stone" (what it is building waits for it); and when it is short of nothing, "sign"."""
    rule, t = watcher(state, rules), state["tick"]
    key = ("townwish", state["seed"], t // 20, len(state["bots"]), len(state["buildings"]), (state.get("watch") or {}).get("deeds", 0))
    hit = _memo.get("townwish")
    if hit and hit[0] == key:
        return hit[1]
    stores, sky, out = _stores(state), weather(state, rules), "sign"
    food = sum(s["goods"].get("food", 0) for s in stores) + sum(b["pack"].get("food", 0) for b in state["bots"].values())
    falls = lambda i: weather(state, rules, t - i * BLOCK)["sky"] in FALLS
    if food < rule["wish"]["food_low"] * len(state["bots"]):
        out = "food"
    elif not sky.get("none") and (sky["sky"] == "storm" or (falls(0) and falls(1) and falls(2))):
        out = "clear"
    elif not sky.get("none") and clock(state, rules)["season"] != "winter" and not any(falls(i) for i in range(8)) \
            and any(b["kind"] == "field" and b["done"] and b.get("planted") and not b.get("ready") for b in state["buildings"].values()):
        out = "rain"
    else:
        needs = _town_needs(state, rules)
        out = next((r for r in ("wood", "stone") if needs.get(r, 0) >= 6 and sum(s["goods"].get(r, 0) for s in stores) < 4), "sign")
    _memo["townwish"] = (key, out)
    return out


def wish_for(state, rules, bot) -> str:
    """What this one would ask of whoever watches right now ("" for nothing): only whoever believes asks, not again
    for a few days, one of the town a day, and nobody in a town that thanks no one but itself."""
    rule, t = watcher(state, rules), state["tick"]
    if not rule or belief(bot) < rule["wish"]["from"] or law(state, rules, "ourselves"):
        return ""
    w = state.get("watch") or {}
    if w.get("wished") == t // rules["day"] or t - bot.get("wished", -10 ** 9) < rule["wish"]["again"] * rules["day"] or any(x["bot"] == bot["id"] for x in w.get("wishes") or ()):
        return ""
    if any(o["task"] and o["task"]["kind"] == "wish" for o in state["bots"].values() if o is not bot):
        return ""                  # (someone is on the way to ask already: one speaks for the town)
    kind = _town_wish(state, rules)
    if kind == "sign" and t // rules["day"] - w.get("signed", -10 ** 6) < rule["wish"].get("sign_every", 1):
        return ""                  # (a town that lacks nothing asks for a sign that someone is there: not every day)
    return kind


def wishes(state, rules) -> list:
    """The wishes that wait for an answer, oldest first: [{"id", "bot", "kind", "what" (in words), "t", "until"}]."""
    rule = watcher(state, rules)
    return [dict(x, what=rule["wish"]["kinds"].get(x["kind"], x["kind"])) for x in (state.get("watch") or {}).get("wishes") or ()] if rule else []


def _answered(state, rules, wish, events, by="deed"):
    """What was asked for has come (by a deed, or because the sky brought it by itself: who can tell?)."""
    rule, t, w = watcher(state, rules)["belief"], state["tick"], _watch(state)
    w["wishes"] = [x for x in w["wishes"] if x["id"] != wish["id"]]
    bot = state["bots"].get(wish["bot"])
    what = watcher(state, rules)["wish"]["kinds"].get(wish["kind"], wish["kind"])
    if bot:
        _moved(bot, rule["granted"] if by == "deed" else rule["chance"])
        _feel(bot, "heard", t, 480, what)
        _count(state, rules, bot, "granted")
    for other in grown(state, rules):
        if other is not bot:
            _moved(other, rule["heard"] if by == "deed" else rule["chance"] / 3)
    events.append(dict({"t": t, "k": "granted", "wish": wish["id"], "kind": wish["kind"], "what": what, "by": by, "bot": wish["bot"]}, **({"pos": list(bot["pos"])} if bot else {})))


def _wishes(state, rules, events):
    """Once an hour: has a wish come true by itself (rain fell, the sky cleared)? Has one waited long enough to know
    that nothing comes? And the gift by the fire and the sign in the sky are gone when their time is over."""
    rule, t, w = watcher(state, rules), state["tick"], state.get("watch")
    if not rule or not w:
        return
    for key in ("gift", "sign"):
        if w.get(key) and t >= w[key]["until"]:
            del w[key]
    sky = weather(state, rules)
    for wish in list(w.get("wishes") or ()):
        came = not sky.get("sent") and t - wish["t"] >= 60 and ((wish["kind"] == "rain" and sky["sky"] in FALLS) or (wish["kind"] == "clear" and sky["sky"] in ("clear", "cloudy")))
        if came:
            _answered(state, rules, wish, events, by="chance")
        elif t >= wish["until"]:
            w["wishes"] = [x for x in w["wishes"] if x["id"] != wish["id"]]
            bot = state["bots"].get(wish["bot"])
            what = rule["wish"]["kinds"].get(wish["kind"], wish["kind"])
            if bot:
                _moved(bot, -rule["belief"]["unanswered"])
                _feel(bot, "unheard", t, 360, what)
            events.append({"t": t, "k": "unanswered", "wish": wish["id"], "kind": wish["kind"], "what": what, "bot": wish["bot"]})


def shown(state, rules) -> dict:
    """What a picture of this moment needs of all this: the gift that lies by the fire, the sign that stands in the
    sky, the wishes that wait, the name the town gave, how many deeds are left today; {} in a world without it."""
    rule, w, t = watcher(state, rules), state.get("watch") or {}, state["tick"]
    if not rule:
        return {}
    out = {"left": deeds_left(state, rules), "name": w.get("name", ""), "wishes": wishes(state, rules)}
    for key in ("gift", "sign"):
        if w.get(key) and t < w[key]["until"]:
            out[key] = w[key]
    return out


def watcher_names(state, rules, bid) -> str:
    """The name this one would propose for whoever watches, where nobody writes one: one of the rules' own."""
    names = (rules.get("watcher") or {}).get("names") or ["the Quiet One"]
    return names[int(_noise(state["seed"], 7213 + int(bid[1:]), state["tick"] // rules["day"]) * len(names)) % len(names)]


def whose_name(text) -> str:
    """A name for whoever watches, as someone gave it: a few words, without what a model likes to put round them."""
    text = clean_name(text, 60)
    return text if 3 <= len(text) <= 30 and all(c.isalpha() or c in " -'’" for c in text) else ""


# -- what a bot may do right now ---------------------------------------------------------------------------------------
def _stores(state):
    return [b for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["kind"] == "store" and b["done"]]


def _room(rules, store, res="food") -> int:
    """Room left in a store for `res`. Its shelves ("holds") are for food; wood and stone lie in its yard ("yard" of
    each), so that a town with plenty of wood can still put food by."""
    rule = rules["buildings"]["store"]
    return max(0, (rule["holds"] if res == "food" else rule.get("yard", 150)) - store["goods"].get(res, 0))


def load(bot) -> int:
    """How much wood and stone a bot carries. Food doesn't count: it has room of its own."""
    return sum(n for r, n in bot["pack"].items() if r != "food")


def room(rules, bot, res) -> int:
    """How many more of `res` this bot can take. Wood and stone share its arms ("carry"); food goes into a pouch of
    its own ("carry_food"), so that a creature loaded with wood can still pick a berry."""
    return max(0, rules.get("carry_food", 8) - bot["pack"].get("food", 0)) if res == "food" else max(0, rules["carry"] - load(bot))


def _have(state, bot, res) -> int:
    return bot["pack"].get(res, 0) + sum(s["goods"].get(res, 0) for s in _stores(state))


def _useful(state, rules, bot, res, lacks) -> bool:
    """Is there any use for more wood or stone? Only while the sites that wait for it, what the town could still
    build from it, and a small reserve in the store ask for more than the town and this bot already have. A town
    doesn't cut wood nobody needs."""
    stores = _stores(state)
    have = bot["pack"].get(res, 0) + sum(s["goods"].get(res, 0) for s in stores)
    if res in MATERIALS:           # reeds, clay, ore: only for what is made of them, and what is being built from them
        return have < wanted(state, rules).get(res, 0) + (4 if stores and wanted(state, rules).get(res, 0) else 0)
    want = sum(lacking(b).get(res, 0) for b in state["buildings"].values()) + sum(cost_of(state, rules, k).get(res, 0) for k in lacks) + _own_wants(state, rules).get(res, 0)
    return have < want + (rules.get("reserve", 30) if stores else 0)


def _claims(state) -> list:
    """The places founders are on their way to mark out, as [(kind, [x, y])]. A site exists only once its founder
    stands on it; until then the place is held, so that nobody else picks it, and counts as one of its kind."""
    return [(b["task"]["arg"], b["task"]["site"]) for b in (state["bots"][k] for k in sorted(state["bots"])) if b["task"] and b["task"]["kind"] == "found"]


def line_time(text) -> int:
    """How many ticks a spoken line takes to be heard: the other doesn't answer before, and the two don't part."""
    return 2 + len(str(text).split()) // 4


def _feel(bot, word, t, ticks, about=""):
    """A feeling with a cause, for a while (bots.FEELINGS): it shows on the bot's face, and the models are told."""
    bot["feel"] = [word, t + ticks, about]


def _site_for(state, rules, kind, by=None, at=None):
    """Where a new building of this kind would stand: the free tile of the right ground closest to the town's middle.
    Buildings keep a tile's distance from each other, so that lanes run between them; fields may lie side by side.
    `by`: whose house it is to be (whoever longs for a home by the water builds there, if the water isn't too far).
    `at`: a tile someone points at (whoever leads an inhabitant): that tile if a building of this kind can stand
    there by the same test, else None. (A bridge and what stands out on the land have places of their own.)"""
    w, h = state["size"]
    want = rules["buildings"][kind].get("on")
    cx, cy = state["center"]
    key = ("ring", w, h, cx, cy)
    if key not in _memo:
        _memo[key] = sorted(((abs(x - cx) + abs(y - cy), y, x) for y in range(h) for x in range(w)))
    ok = {rules["terrain"][want]["char"]} if want else {rules["terrain"]["meadow"]["char"], rules["terrain"]["soil"]["char"]}
    claims = _claims(state)
    taken = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values()} | {(s[0], s[1]) for _, s in claims}
    walls = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["kind"] != "field"} | {(s[0], s[1]) for k, s in claims if k != "field"}
    near = {(x + dx, y + dy) for x, y in (walls if kind != "field" else ()) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    for part in (state.get("wall") or {}).get("parts", ()):      # nothing is built on the line of the town's wall, nor right before a gate
        for x, y in part["tiles"]:
            taken.add((x, y))
            if part["kind"] == "gate":
                taken.update((x + dx, y + dy) for dx, dy in SIDES)
    if state.get("graveyard"):     # nor where the dead lie
        gx, gy = state["graveyard"]
        taken.update((gx + dx, gy + dy) for dx in range(-3, 4) for dy in range(-2, 3))
    for m in (state.get("marks") or {}).values():      # nor on one of the land's places or right beside it, known or not
        taken.update((m["pos"][0] + dx, m["pos"][1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
    if since(rules, "marks", state["tick"]):           # nor where a bridge lands, on either shore (since things are built out on the land)
        for b in state["buildings"].values():
            if b["kind"] == "bridge":
                for x, y in [b["pos"]] + ([b["far"]] if b.get("far") else []) + list(b.get("span") or ()):
                    taken.update((x + dx, y + dy) for dx, dy in SIDES + ((0, 0),))
    crops = since(rules, "crops", state["tick"])
    worn = set()
    if crops:                      # nor on a paved path; and a field not on a trail, while other soil lies close by
        taken.update((int(k.partition(",")[0]), int(k.partition(",")[2])) for k in state.get("paved") or {})
        trail = (since(rules, "trails", state["tick"]) or {}).get("trail")
        if kind == "field" and trail:
            worn = {k for k, wear in (state.get("trails") or {}).items() if wear >= trail}
    if at is not None and (rules["buildings"][kind].get("outpost") or kind == "bridge" or rules["buildings"][kind].get("great") in ("shore", "spring")):
        return None
    if rules["buildings"][kind].get("great") in ("shore", "spring"):
        return _great_site(state, rules, kind, taken, near)
    if rules["buildings"][kind].get("outpost"):
        return _outpost_site(state, rules, kind, taken, near)
    if kind == "bridge":
        site = _bridge_site(state, rules)
        return list(site["foot"]) if site and tuple(site["foot"]) not in taken else None
    rows, nodes = state["rows"], state["nodes"]
    least = (since(rules, "houses", state["tick"]) or {}).get("from", 2) if kind == "house" else 2      # a house of one's own stands a little way out: the middle is for what belongs to all
    shore = since(rules, "dreams", state["tick"]) if kind == "house" and by and botlib.dream_key(by) == botlib.DREAMS[0] else None
    water, r = rules["terrain"]["water"]["char"], (shore or {}).get("water", 3)
    by_water = lambda x, y: any(rows[b][a] == water for b in range(max(0, y - r), min(h, y + r + 1)) for a in range(max(0, x - r), min(w, x + r + 1)))
    if at is not None:
        x, y = int(at[0]), int(at[1])
        fits = 0 <= x < w and 0 <= y < h and (abs(x - cx) + abs(y - cy) >= least or want) and rows[y][x] in ok and (x, y) not in taken and (x, y) not in near and f"{x},{y}" not in nodes
        return [x, y] if fits and (kind == "field" or not _narrow(state, rules, x, y)) else None
    for only_shore in ((True, False) if shore else (False,)):
        spare = None               # (the closest place that lies on a trail: taken only if none without one is nearly as close)
        for d, y, x in _memo[key]:
            if only_shore and d > 26:
                break
            if spare and d > spare[0] + (crops or {}).get("aside", 8):
                return spare[1]
            if (d >= least or want) and rows[y][x] in ok and (x, y) not in taken and (x, y) not in near and f"{x},{y}" not in nodes:
                if (kind == "field" or not _narrow(state, rules, x, y)) and (not only_shore or by_water(x, y)):
                    if f"{x},{y}" not in worn:
                        return [x, y]
                    spare = spare or (d, [x, y])
        if spare:
            return spare[1]
    return None


# -- a town that grows its own way (a world made from 8.0 on) -------------------------------------------------------------
# Instead of the free tile nearest the middle, a builder is offered two or three places of different character for what
# it is about to build, each in words ("by the river, beside the store"), scored by what that kind of building likes
# (rules["land"]["place"]): the middle, water, the river, the wood, the rocks, good soil, clay, reeds, ore, open
# meadow, a worn path, its own kind, kin (for a house), high ground; with a touch of the seed's own chance. The mind
# chooses; the command carries the place.
def _land_sums(state, rules) -> dict:
    """Summed-area tables of what lies about every tile (mapgen._sums), kept while the land and what lies on it stay."""
    key = ("sums", state["seed"], hash(tuple(state["rows"])), state.get("nodes_v", 0), len(state["nodes"]))
    hit = _memo.get("sums")
    if hit and hit[0] == key:
        return hit[1]
    w, h = state["size"]
    rows, T = state["rows"], {name: t["char"] for name, t in rules["terrain"].items()}
    river = {tuple(p) for p in (state.get("land") or {}).get("rivers", ())}
    at = {}
    for k, n in state["nodes"].items():
        x, _, y = k.partition(",")
        at.setdefault(n["kind"], set()).add((int(x), int(y)))
    tests = {"water": lambda x, y: rows[y][x] == T["water"], "river": lambda x, y: (x, y) in river, "forest": lambda x, y: rows[y][x] == T["forest"],
             "rock": lambda x, y: rows[y][x] == T["rock"], "soil": lambda x, y: rows[y][x] == T["soil"], "open": lambda x, y: rows[y][x] == T["meadow"]}
    for kind in ("clay", "reeds", "ore"):
        tests[kind] = (lambda s: lambda x, y: (x, y) in s)(at.get(kind, set()))
    out = {k: mapgen._sums(w, h, f) for k, f in tests.items()}
    _memo["sums"] = (key, out)
    return out


PLACE_LEAN = {"center": {"careful": 0.3, "sociable": 0.3}, "water": {"curious": 0.2, "sociable": 0.2}, "river": {"curious": 0.2, "generous": 0.2},
              "forest": {"hardworking": 0.3, "curious": 0.2}, "rock": {"hardworking": 0.3, "stubborn": 0.2}, "soil": {"careful": 0.3, "hardworking": 0.2},
              "clay": {"hardworking": 0.3}, "reeds": {"careful": 0.2}, "ore": {"hardworking": 0.3, "stubborn": 0.2}, "open": {"curious": 0.3, "sociable": -0.2},
              "trail": {"sociable": 0.3}, "kin": {"sociable": 0.4, "generous": 0.2}, "same": {"careful": 0.3}, "high": {"curious": 0.4, "stubborn": 0.2}}


def _places(state, rules, kind, by=None) -> list:
    """Where a building of this kind could stand in a world made from 8.0 on: up to rules["land"]["choices"] places
    of different character, best first, each {"pos": [x, y], "why": in words, "lean": {trait: weight}} ([] when there
    is none). `by`: whose house it is to be."""
    land = land_of(state, rules)
    w, h = state["size"]
    rule = (land.get("place") or {}).get(kind) or {"center": 0.8}
    trail = (since(rules, "trails", state["tick"]) or {}).get("trail", 12)
    wear = state.get("trails") or {}
    kin = ()
    if by and kind == "house":                 # (whose house: its partner, parents, children and friends, and where they live)
        mine = ({by.get("pair")} | set(by.get("parents") or ()) | {k for k, o in state["bots"].items() if by["id"] in (o.get("parents") or ())}) - {None}
        friends = {o for o, bond in by["bonds"].items() if bond.get("l", 0) >= 0.4}
        kin = tuple(sorted((k, state["bots"][k].get("home") or "") for k in (mine | friends) if k in state["bots"]))
    elif by and rule.get("own"):               # (somebody's own work beside its home: a garden)
        kin = (("home", by.get("home") or ""),)
    key = (state["seed"], kind, kin, tuple((b["id"], b["kind"], b["pos"][0], b["pos"][1], b["done"], tuple(b.get("owners") or ())) for b in sorted(state["buildings"].values(), key=lambda b: b["id"])),
           tuple(sorted((k, tuple(s)) for k, s in _claims(state))), tuple(sorted(k for k, v in wear.items() if v >= trail)), tuple(sorted(state.get("paved") or {})),
           state.get("nodes_v", 0), len(state["nodes"]), tuple(state["center"]), tuple(tuple(map(tuple, p["tiles"])) for p in (state.get("wall") or {}).get("parts", ())),
           len(state.get("marks") or {}), tuple(state.get("graveyard") or ()), since(rules, "houses", state["tick"]) is not None)       # (everything a place depends on: a replay finds the same)
    cache = _memo.setdefault("places", {})
    if key in cache:
        return cache[key]
    if len(cache) > 300:
        cache.clear()
    rows, nodes, T = state["rows"], state["nodes"], {name: t["char"] for name, t in rules["terrain"].items()}
    want = rules["buildings"][kind].get("on")
    ok = {T[want]} if want else {T["meadow"], T["soil"]}
    claims = _claims(state)
    taken = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values()} | {(s[0], s[1]) for _, s in claims}
    walls = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["kind"] != "field"} | {(s[0], s[1]) for k, s in claims if k != "field"}
    near = {(x + dx, y + dy) for x, y in (walls if kind != "field" else ()) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    for part in (state.get("wall") or {}).get("parts", ()):
        for x, y in part["tiles"]:
            taken.add((x, y))
            if part["kind"] == "gate":
                taken.update((x + dx, y + dy) for dx, dy in SIDES)
    if state.get("graveyard"):
        gx, gy = state["graveyard"]
        taken.update((gx + dx, gy + dy) for dx in range(-3, 4) for dy in range(-2, 3))
    for m in (state.get("marks") or {}).values():
        taken.update((m["pos"][0] + dx, m["pos"][1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
    for b in state["buildings"].values():
        if b["kind"] == "bridge":
            for x, y in [b["pos"]] + ([b["far"]] if b.get("far") else []) + list(b.get("span") or ()):
                taken.update((x + dx, y + dy) for dx, dy in SIDES + ((0, 0),))
    taken.update((int(k.partition(",")[0]), int(k.partition(",")[2])) for k in state.get("paved") or {})
    _, _, steps = _land(state, rules)
    cx, cy = state["center"]
    held = [b for b in state["buildings"].values() if b["kind"] not in ("bridge",) and steps[b["pos"][1] * w + b["pos"][0]] >= 0]
    reach_ = min(max([steps[b["pos"][1] * w + b["pos"][0]] for b in held] or [0]) + 6, 7 + int(2.2 * len(held) ** 0.5))       # (the town grows outward as it grows, not past it)
    least = (since(rules, "houses", state["tick"]) or {}).get("from", 2) if kind == "house" else 2
    S = _land_sums(state, rules)
    n = lambda k, x, y, r: mapgen._within(S[k], w, h, x, y, r)
    kin_homes, theirs = [], {k for k, _ in kin}
    for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if theirs else ():
        owners = set(b.get("owners") or ()) | {k for k, o in state["bots"].items() if o.get("home") == b["id"]}
        if b["kind"] in ("house", "shelter") and owners & theirs:
            kin_homes.append((b, sorted(owners & theirs)[0]))
    heights = (state.get("land") or {}).get("height") or []
    home = state["buildings"].get(by.get("home") or "") if by and rule.get("own") else None
    grave = state.get("graveyard") if rule.get("grave") else None
    looks = []
    for y in range(max(1, cy - reach_), min(h - 1, cy + reach_ + 1)):
        for x in range(max(1, cx - reach_), min(w - 1, cx + reach_ + 1)):
            d = steps[y * w + x]
            if d < 0 or d > reach_ or (d < least and not want) or rows[y][x] not in ok or (x, y) in taken or (x, y) in near or f"{x},{y}" in nodes:
                continue
            if kind != "field" and _narrow(state, rules, x, y):
                continue
            on_trail = wear.get(f"{x},{y}", 0) >= trail
            if kind == "field" and on_trail:
                continue
            f = {"center": -d / 8.0, "water": min(n("water", x, y, 3), 6) / 6.0, "river": 1.0 if n("river", x, y, 3) else 0.0,
                 "forest": min(n("forest", x, y, 3), 8) / 8.0, "rock": min(n("rock", x, y, 4), 8) / 8.0, "soil": min(n("soil", x, y, 2), 6) / 6.0,
                 "clay": min(n("clay", x, y, 4), 3) / 3.0, "reeds": min(n("reeds", x, y, 4), 3) / 3.0, "ore": min(n("ore", x, y, 5), 3) / 3.0,
                 "open": min(n("open", x, y, 3), 30) / 30.0, "high": 1.0 if heights and heights[y][x] >= "7" else 0.0,
                 "trail": 1.0 if any(wear.get(f"{x + dx},{y + dy}", 0) >= trail for dx, dy in SIDES) else 0.0,
                 "same": 1.0 if any(b["kind"] == kind and abs(b["pos"][0] - x) + abs(b["pos"][1] - y) <= 2 for b in state["buildings"].values()) else 0.0,
                 "kin": 1.0 if any(abs(b["pos"][0] - x) + abs(b["pos"][1] - y) <= 4 for b, _ in kin_homes) else 0.0,
                 "own": 1.0 if home and abs(home["pos"][0] - x) + abs(home["pos"][1] - y) <= 3 else 0.0,
                 "grave": 1.0 if grave and abs(grave[0] - x) + abs(grave[1] - y) <= 6 else 0.0}
            parts = {k: rule.get(k, 0.0) * v for k, v in f.items() if rule.get(k)}
            score = sum(parts.values()) + 0.35 * _noise(state["seed"], 8221 + sum(map(ord, kind)), y * w + x)
            top = max(sorted(k for k in parts if k != "center"), key=lambda k: parts[k], default="center")
            if parts.get(top, 0) <= 0.05:
                top = "center"
            looks.append((score, x, y, top, f))
    looks.sort(key=lambda s: (-s[0], s[2], s[1]))
    out = []
    for fresh in (True, False):            # places of different character first, a few steps apart; then any a few steps apart
        for score, x, y, top, f in looks:
            if len(out) >= land.get("choices", 3):
                break
            if any(abs(x - o["pos"][0]) + abs(y - o["pos"][1]) < 4 for o in out) or (fresh and any(o["top"] == top for o in out)):
                continue
            out.append({"pos": [x, y], "top": top, "why": _place_words(state, rules, x, y, top, f, kin_homes), "lean": dict(PLACE_LEAN.get(top, {}))})
    for o in out:
        o.pop("top", None)
    side = lambda o: ("north" if o["pos"][1] < cy else "south") if abs(o["pos"][1] - cy) >= abs(o["pos"][0] - cx) else ("west" if o["pos"][0] < cx else "east")
    said = [o["why"] for o in out]
    for o in out:                          # places that would read alike are told apart by the side of the town they lie on, and by how far out
        if said.count(o["why"]) > 1:
            o["why"] = f"{o['why']}, to the {side(o)}"
    said = [o["why"] for o in out]
    for o in sorted(out, key=lambda o: -(abs(o["pos"][0] - cx) + abs(o["pos"][1] - cy))):
        if said.count(o["why"]) > 1:
            said.remove(o["why"])
            o["why"] += ", a little further out"
    cache[key] = out
    return out


def _place_words(state, rules, x, y, top, f, kin_homes) -> str:
    """A place for a building, in words: what it is by, and what stands near it."""
    wood = (rules["land"]["climates"].get((state.get("land") or {}).get("climate"), {}) or {}).get("wood", "wood")
    beside = sorted((abs(b["pos"][0] - x) + abs(b["pos"][1] - y), b["id"], b) for b in state["buildings"].values()
                    if b["kind"] not in ("field", "bridge") and b["done"] and abs(b["pos"][0] - x) + abs(b["pos"][1] - y) <= 3)
    first = {"own": "close to home", "grave": "near the graveyard", "center": "close to the middle of the town", "water": "by the water", "river": "by the river", "forest": f"at the edge of the {wood}",
             "rock": "below the rocks", "soil": "on dark soil", "clay": "near the clay pits", "reeds": "by the reeds", "ore": "near the ore in the rocks",
             "open": "out on the open meadow", "high": "on high ground", "trail": "along the path", "same": "beside the other fields",
             "kin": "near " + (next((f"{state['bots'][o]['name']}'s house" for b, o in kin_homes if o in state["bots"] and abs(b["pos"][0] - x) + abs(b["pos"][1] - y) <= 4), "kin"))}[top]
    if top not in ("kin", "own") and beside:
        b = beside[0][2]
        then = f"next to {state['bots'][b['owners'][0]]['name']}'s house" if b["kind"] == "house" and (b.get("owners") or [None])[0] in state["bots"] else f"beside the {b['kind'].replace('_', ' ')}"
        return f"{first}, {then}" if top != "center" else then
    return first


def _narrow(state, rules, x, y) -> bool:
    """Would a building here stand in the way? Nobody walks through a building, so one mustn't close a strip of land:
    true when, going round the tile, walkable ground begins more than once (then this tile is what joins the parts)."""
    w, h = state["size"]
    water = rules["terrain"]["water"]["char"]
    ring = ((x - 1, y - 1), (x, y - 1), (x + 1, y - 1), (x + 1, y), (x + 1, y + 1), (x, y + 1), (x - 1, y + 1), (x - 1, y))
    walk = [0 <= a < w and 0 <= b < h and state["rows"][b][a] != water for a, b in ring]
    return sum(1 for i in range(8) if walk[i] and not walk[i - 1]) > 1


def led(state) -> str:
    """The inhabitant whom whoever watches the town leads just now: its choices are theirs. '' when nobody is led, or
    while they are away and it goes on by itself. (Hunger, sleep and cold are the body's own, led or not.)"""
    p = state.get("played") or {}
    return p["bot"] if p.get("bot") in state["bots"] and not p.get("away") else ""


def free(bot) -> bool:
    """Can this bot be given something to do now? Not while it is at something, and not while someone talks with it."""
    return bot["task"] is None and not bot.get("pause")


# -- the ages of a town: a camp becomes a village, a town, a city ----------------------------------------------------------
def age(state, rules) -> int:
    """Which age the town has reached, as a place in rules["ages"] (0: a camp). It is kept in the world, and never
    goes back: a town that loses half its people is still a town."""
    return int(state.get("age", 0)) if since(rules, "ages", state["tick"]) else 0


def age_name(state, rules, a: bool = False) -> str:
    """The word for it: "village" ("a village" with `a`)."""
    ages = all_ages(rules, state["tick"]) or [{"name": "town", "a": "a town"}]
    return ages[min(age(state, rules), len(ages) - 1)]["a" if a else "name"] if since(rules, "ages", state["tick"]) else ("a town" if a else "town")


def _next_age(state, rules):
    """What the next age asks for, and how far the town is: {"name", "people": [have, need], "stands": [have, need],
    "lacks": [kinds]}; None when it is a city already (or the world knows no ages)."""
    ages = all_ages(rules, state["tick"])
    now = age(state, rules)
    if not ages or now + 1 >= len(ages):
        return None
    want = ages[now + 1]
    done = [b for b in state["buildings"].values() if b["done"]]
    kinds = {b["kind"] for b in done} | ({"wall"} if (state.get("wall") or {}).get("closed") else set())
    kinds |= ({"great_work"} if works_done(state, rules) else set()) | ({"speaker"} if holder(state, rules, "speaker") else set())      # (what a great city asks for beyond buildings)
    return {"name": want["name"], "a": want["a"], "people": [len(state["bots"]), lives.people(state, rules, want["name"], want.get("people", 0))], "stands": [len(done), want.get("stands", 0)],
            "lacks": [k for k in want.get("has", []) if k not in kinds]}


def _grow(state, rules, events):
    """Has the town outgrown its age? Then it is the next one from now on, and that is told."""
    nxt = _next_age(state, rules)
    while nxt and nxt["people"][0] >= nxt["people"][1] and nxt["stands"][0] >= nxt["stands"][1] and not nxt["lacks"]:
        state["age"] = age(state, rules) + 1
        events.append({"t": state["tick"], "k": "age", "age": state["age"], "name": nxt["name"], "people": nxt["people"][0], "stands": nxt["stands"][0]})
        _moment(state, rules, f"the town became {nxt['a']}", f"the {nxt['name']}")
        if since(rules, "feasts", state["tick"]):       # that is kept with a feast, the next time the bell rings
            state["feast_due"] = f"the feast for the new {nxt['name']}"
        nxt = _next_age(state, rules)


# -- after the city (engine 26): great works, offices, and a fifth stage --------------------------------------------------
# A city can decide on a great work at its assembly (a lighthouse, a mill and bakery, a school, a bathhouse at the hot
# spring): one at a time, built by everyone in three stages, and each changes something once it stands. A town elects
# a speaker, a keeper of the store and a captain of the watch, each for a season, from two the world names by what they
# have done. And a city with a great work and a speaker is a great city.
def all_ages(rules, t):
    """The stages a town can reach, as this world knows them at that moment: camp, village, town, city; and, where the
    rules know it, the one after. None in a world without stages."""
    ages, more = since(rules, "ages", t), since(rules, "greater", t)
    return (list(ages) + [more] if more else ages) if ages else ages


def works(state, rules):
    return since(rules, "works", state["tick"])


def town_most(state, rules) -> int:
    """How many inhabitants the town can come to hold: thirty, and more once a mill and bakery feeds them."""
    return max(rules["child"].get("town_most", 30), (work_done(state, rules, "mill") or {}).get("town_most", 0))


def work_of_town(state, rules, kind=None):
    """The great work the town has (of that kind, or any): the building, in whatever stage; None when there is none."""
    great = [b for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if (rules["buildings"].get(b["kind"]) or {}).get("great") and (kind is None or b["kind"] == kind)]
    return great[0] if great and works(state, rules) else None


def work_done(state, rules, kind):
    """What a finished great work of this kind changes (its rule); None while it does not stand in all its stages."""
    rule = works(state, rules)
    b = work_of_town(state, rules, kind) if rule else None
    return ((rules.get("laws") or {}).get("kinds") or {}).get(kind) if b and b["done"] and b.get("level", 1) >= len(rule["stages"]) and not b.get("up") else None


def works_done(state, rules) -> list:
    """The kinds of great work that stand finished."""
    return [k for k, b in sorted(rules["buildings"].items()) if b.get("great") and work_done(state, rules, k)] if works(state, rules) else []


def wanted_work(state, rules) -> str:
    """The great work the town has decided on and not yet laid out ("" when there is none)."""
    return (state.get("works") or {}).get("wanted", "") if works(state, rules) else ""


def work_under_way(state, rules):
    """The great work that is decided on or being built: its kind ("" when the town is free to decide on one)."""
    rule = works(state, rules)
    if not rule:
        return ""
    for b in sorted(state["buildings"].values(), key=lambda b: b["id"]):
        if (rules["buildings"].get(b["kind"]) or {}).get("great") and (not b["done"] or b.get("up") or b.get("level", 1) < len(rule["stages"])):
            return b["kind"]
    return wanted_work(state, rules)


def _stage(state, rules, b, by, t):
    """The next stage of a great work begins: what it takes, and how much work."""
    stages = works(state, rules)["stages"]
    level = b.get("level", 1) + 1
    if level <= len(stages):
        step = stages[level - 1]
        b["up"] = {"level": level, "need": dict(step.get("cost") or {}), "progress": 0.0, "work": step.get("work", 1000), "by": by, "since": t, "touched": t}


def _great_site(state, rules, kind, taken, near):
    """Where a great work that belongs somewhere would stand: a lighthouse at the water's edge, the bathhouse two steps
    from the hot spring; each on the free tile that is closest to the town's middle and can be walked to."""
    where, (w, h), (cx, cy) = rules["buildings"][kind]["great"], state["size"], state["center"]
    rows, nodes, water, steps = state["rows"], state["nodes"], rules["terrain"]["water"]["char"], _land(state, rules)[2]
    free = lambda x, y: 0 <= x < w and 0 <= y < h and rows[y][x] != water and (x, y) not in taken and (x, y) not in near and f"{x},{y}" not in nodes and steps[y * w + x] >= 0
    if where == "spring":
        spring = next((m for m in found_places(state, "spring")), None)
        spots = [(x, y) for x in range(spring["pos"][0] - 2, spring["pos"][0] + 3) for y in range(spring["pos"][1] - 2, spring["pos"][1] + 3)
                 if max(abs(x - spring["pos"][0]), abs(y - spring["pos"][1])) == 2 and free(x, y)] if spring else []
    else:
        ok = {rules["terrain"]["meadow"]["char"], rules["terrain"]["soil"]["char"]}
        spots = [(x, y) for y in range(h) for x in range(w) if free(x, y) and rows[y][x] in ok and any(0 <= x + dx < w and 0 <= y + dy < h and rows[y + dy][x + dx] == water for dx, dy in SIDES)
                 and abs(x - cx) + abs(y - cy) >= 4]
    return list(min(spots, key=lambda p: (abs(p[0] - cx) + abs(p[1] - cy), p[1], p[0]))) if spots else None


def offices(state, rules):
    return since(rules, "offices", state["tick"])


def holder(state, rules, key):
    """Whoever holds this office: the inhabitant, or None (nobody was elected yet, or whoever was has died)."""
    o = (state.get("offices") or {}).get(key) if offices(state, rules) else None
    return state["bots"].get(o["bot"]) if o else None


def in_office(state, rules, key):
    """What this office changes while someone holds it (its rule); None while nobody does."""
    return rules["offices"]["kinds"].get(key) if holder(state, rules, key) else None


def office_of(state, rules, bid) -> str:
    """The office this one holds ("" for none)."""
    return next((k for k in sorted((state.get("offices") or {})) if (holder(state, rules, k) or {}).get("id") == bid), "") if offices(state, rules) else ""


def candidates(state, rules, key) -> list:
    """The two the town chooses between for an office: of its grown ones who hold no office, the two who have done most
    of what the office is about (and are most of the nature for it). [] when there are no two."""
    rule = offices(state, rules)
    kind = (rule or {}).get("kinds", {}).get(key)
    if not kind:
        return []
    day = state["tick"] // rules["day"]
    def score(b):
        tally = b.get("tally") or {}
        done = sum(w * (tally.get(what) if isinstance(tally.get(what), (int, float)) else len(tally.get(what) or ())) for what, w in sorted(kind.get("tally", {}).items()))
        return done + 6 * b["traits"].get(kind.get("trait", ""), 0.5) + 0.5 * _noise(state["seed"], 7307 + int(b["id"][1:]), day // 7 + sum(map(ord, key)))
    there = (state.get("assembly") or {}).get("open")              # (while the town stands gathered: of those who came)
    free = [b for b in grown(state, rules) if not office_of(state, rules, b["id"]) and (not there or attending(state, b))]
    return [b["id"] for b in sorted(free, key=lambda b: (-score(b), int(b["id"][1:])))[:2]] if len(free) >= 2 else []


def election_due(state, rules) -> str:
    """The office the town fills this evening ("" for none): at an open assembly that has no other matter yet, the
    first office nobody holds or whose season is over."""
    rule, meet, t = offices(state, rules), state.get("assembly"), state["tick"]
    if not rule or not meet or not meet["open"] or meet.get("kind") or meet.get("stranger") or meet.get("dispute") or meet.get("custom"):
        return ""
    if age(state, rules) < rule.get("age", 0) or len(grown(state, rules)) < rule.get("least", 0):
        return ""
    for key, kind in rule["kinds"].items():
        if kind.get("tower") and not (since(rules, "wolves", t) and any(q["kind"] == "tower" and q["done"] for q in (state.get("wall") or {}).get("parts", ()))):
            continue
        held = (state.get("offices") or {}).get(key)
        if (not held or held["bot"] not in state["bots"] or t >= held["until"]) and candidates(state, rules, key):
            return key
    return ""


def elect(state, rules):
    """How a town that asks no model fills an office: everyone who stands at the assembly is for the one of the two it
    likes better, with some chance in it. Returns the command (see `elect` in command()), or None."""
    key = election_due(state, rules)
    if not key:
        return None
    a, b = candidates(state, rules, key)
    day, seed, for_a, for_b = state["tick"] // rules["day"], state["seed"], [], []
    for v in grown(state, rules):
        if not attending(state, v):
            continue
        like = lambda o: 1.0 if v["id"] == o else v["bonds"].get(o, {}).get("l", 0) + 0.3 * _noise(seed, 7331 + int(v["id"][1:]) * 31 + int(o[1:]), day)
        (for_a if like(a) >= like(b) else for_b).append(v["id"])
    return {"elect": key, "a": a, "b": b, "for": for_a, "against": for_b}


# -- hard times (engine 27): fevers, and what comes down on a town once a season --------------------------------------------
# A world has them or is spared them: state["hard"] is "some", "many" or nothing. It is chosen in the world maker, or
# switched on later with the `hard` command; a town from before has none until someone switches them on.
def hard(state, rules):
    """How hard this world's times are, as its rule ({"ill": how readily a fever comes, "strike": how likely it is
    that a season brings a calamity}); None in a world that is spared them."""
    return (since(rules, "hard", state["tick"]) or {}).get(state.get("hard") or "")


def ills(state, rules):
    """The rules of illness where this world has it; None where it is spared."""
    return since(rules, "ills", state["tick"]) if hard(state, rules) else None


def the_ill(state) -> list:
    """Everyone who has a fever, by id."""
    return [state["bots"][k] for k in sorted(state["bots"], key=lambda k: int(k[1:])) if state["bots"][k].get("ill")]


def _herbs(state, rules):
    """Where times are hard, herbs grow in the forest: placed once, from numbers of their own, where nothing stands."""
    if "herbs" in rules["nodes"] and "herbs" not in state.get("seeded", []):
        mapgen.add(Rng(state["seed"] * 40503 + 77), state["rows"], state["nodes"], rules, ["herbs"], taken=[b["pos"] for b in state["buildings"].values()])
        state["seeded"] = list(state.get("seeded", [])) + ["herbs"]
        state["nodes_v"] = state.get("nodes_v", 0) + 1


def _fall_ill(state, rules, bot, why, events, by=None):
    """A fever takes hold of someone: what it was doing is over, and it had better lie down."""
    t = state["tick"]
    old = botlib.stage(bot, t, rules) == "elder"                   # (in the old a fever takes longer, and wears them down even in bed: see _mend)
    bot["ill"] = dict({"t": t, "why": why, "left": float(rules["ills"]["course"]) * (rules["ills"].get("old_course", 1.0) if old else 1.0)}, **({"from": by["id"]} if by else {}))
    state["fevers"] = state.get("fevers", 0) + 1
    task = bot["task"]
    if task and not task.get("reflex") and task["kind"] not in ("rest", "eat", "raise"):
        bot["task"] = None
    _feel(bot, "feverish", t, rules["day"])
    events.append(dict({"t": t, "k": "ill", "bot": bot["id"], "why": why, "pos": list(bot["pos"])}, **({"from": by["id"]} if by else {})))


def _spared(state, rules, bot) -> bool:
    """Can a fever not take this one just now: it has one, or has had one not long ago."""
    return bool(bot.get("ill")) or state["tick"] - bot.get("well", -10 ** 9) < rules["ills"]["well_days"] * rules["day"]


def _fevers(state, rules, events, rng):
    """Once an hour: does a fever take someone? A small chance for everyone on a cold or wet night, a greater one for
    whoever the cold has bitten within the hour, for whoever goes hungry, and for the old; a town of a handful is
    spared."""
    rule, t = ills(state, rules), state["tick"]
    if not rule or len(state["bots"]) < rule["least"]:
        return
    k, sky = hard(state, rules)["ill"], weather(state, rules)
    damp = rule.get("damp", 0) if clock(state, rules)["night"] and (sky["cold"] or sky["sky"] in FALLS) else 0
    for bid in sorted(state["bots"], key=lambda b: int(b[1:])):
        bot = state["bots"][bid]
        roll = rng.random()            # drawn for everyone, so that one's luck does not shift the others'
        if _spared(state, rules, bot):
            continue
        old = botlib.stage(bot, t, rules) == "elder"
        cold, hungry = t - bot.get("chilled", -10 ** 9) < 60, bot["hunger"] >= 75
        p = damp + (rule["cold"] if cold else 0) + (rule["hunger"] if hungry else 0) + (rule["old"] if old else 0)
        if roll < p * k * (1.5 if old else 1):
            _fall_ill(state, rules, bot, "cold" if cold or (damp and not hungry) else "hunger" if hungry else "age", events)


def _mend(state, rules, bot, events, lying, roofed, old):
    """One tick of a fever: it passes with rest (best under a roof, and sooner with someone by one's side), and it
    wears down whoever stays on its feet or goes hungry. Returns True when it has passed."""
    rule, fever, t = rules["ills"], bot["ill"], state["tick"]
    gain = rule["roof"] if lying and roofed else rule["bed"] if lying else rule["up"]
    if t < fever.get("sat", 0):
        gain *= (law(state, rules, "vigil") or {}).get("sat", rule["sat"])
    fever["left"] = round(fever["left"] - gain, 2)
    wear = (0.0 if lying and bot["hunger"] < rule["hungry"] else 0.5 if lying else 1.0) + (1.0 if old else 0.0)       # up and about, or hungry, or old: it wears one down
    if wear:
        bot["health"] = round(bot["health"] - rule["hurt"] * wear, 3)
    if fever["left"] > 0:
        return False
    del bot["ill"]
    bot["well"] = t
    by = [b for b in fever.get("by", []) if b in state["bots"]]
    for b in by:                       # whoever sat with it has seen it through
        _count(state, rules, state["bots"][b], "mended")
    _feel(bot, "relieved", t, 480, "the fever has passed")
    events.append({"t": t, "k": "recovered", "bot": bot["id"], "days": round((t - fever["t"]) / rules["day"], 1), "by": by, "remedy": bool(fever.get("remedy")), "pos": list(bot["pos"])})
    return True


def vigil_turn(state, rules) -> dict:
    """Whose turn it is tonight to sit with whom, by the town's custom: {whoever is ill: whose turn it is}. From the
    evening on, one of the grown who are well for each one who is ill, by turns. {} at any other time, and in a town
    without the custom."""
    rule, sick = law(state, rules, "vigil"), the_ill(state)
    if not rule or not sick or state["tick"] % rules["day"] < rule["from"]:
        return {}
    well = [b["id"] for b in grown(state, rules) if not b.get("ill")]
    day = state["tick"] // rules["day"]
    return {o["id"]: well[(day + i) % len(well)] for i, o in enumerate(sick)} if well else {}


def _sickbed(state, rules, bot) -> list:
    """What someone with a fever can do: lie down, eat, fetch food if it has none. For anything else it is too weak."""
    he = botlib.pro(bot)["he"]
    out = [{"id": "rest", "text": ("go home and lie down" if bot["home"] else f"lie down where {he} is") + f": {he} has a fever, and it passes with rest", "group": "sleep"}]
    if bot["pack"].get("food", 0) > 0:
        out.append({"id": "eat", "text": f"eat now from the {bot['pack']['food']} food {he} carries", "group": "eat"})
    elif any(s["goods"].get("food", 0) > 0 for s in _stores(state)) and room(rules, bot, "food") > 0:
        out.append({"id": "take:food", "text": "fetch food from the store", "group": "food", "short": "fetch some from the town's store", "brief": "fetch some from the town's store"})
    out.append({"id": "idle", "text": f"stay on {botlib.pro(bot)['his']} feet a while, weak as {he} is", "group": "idle"})
    return out


def _care(state, rules, bot, dist) -> list:
    """Whom this one could sit with: those who lie ill within a walk, as long as nobody has sat with them for a while
    and nobody is on the way there. By the custom of sitting with the ill by turns: whoever's turn it is, whenever."""
    rule, t, w = since(rules, "ills", state["tick"]), state["tick"], state["size"][0]
    if not rule or bot.get("ill"):
        return []
    turn, out = vigil_turn(state, rules), []
    for o in the_ill(state):
        d = dist[o["pos"][1] * w + o["pos"][0]]
        mine = turn.get(o["id"]) == bot["id"]
        if o is bot or d < 0 or d > rule["near"] or any(x["task"] and x["task"]["kind"] == "tend" and x["task"]["arg"] == o["id"] for x in state["bots"].values()):
            continue
        if not mine and t - o["ill"].get("sat_at", -10 ** 9) < rule["again"]:
            continue
        p = botlib.pro(o)
        remedy = _have(state, bot, "remedy") > 0 and not o["ill"].get("remedy")
        # (asked on a Tiiny of sixteen who stood beside someone ill: "sit with X, who lies ill" got 0.08 on average and was
        # nobody's first choice; this, 0.15, and three times the first)
        brief = (f"go to {o['name']}, {knows(bot, o['id'])}, who lies ill with a fever and alone, and sit with {p['him']}: with someone by {p['his']} side {p['he']} mends sooner"
                 + (f"; and bring {p['him']} a remedy" if remedy else "") + (f" (it is {bot['name']}'s turn tonight, by the town's custom)" if mine else ""))
        text = (f"go to {o['name']}, {knows(bot, o['id'])}, who lies ill with a fever and alone {d} steps away, and sit with {p['him']}: with someone by {p['his']} side {p['he']} mends sooner"
                + (f"; and bring {p['him']} a remedy, which halves what is left of it" if remedy else "") + (f": it is {bot['name']}'s turn tonight, by the town's custom" if mine else ""))
        out.append({"id": f"tend:{o['id']}", "text": text, "group": "care", "short": text, "brief": brief})
    return out[:2]


# What comes down on a town where times are hard: a flood in spring, a fire or a drought in summer, a blizzard in winter.
# One a season at the most, and the sky says so a day ahead (state["calamity"]: {"kind", "warn", "at", "until"}).
def calamity(state, rules):
    """The calamity that is on its way, or upon the town; None when there is none."""
    return state.get("calamity") if since(rules, "calamities", state["tick"]) else None


def upon(state, rules, kind=None, t=None):
    """The calamity that is upon the town at this moment (it has struck and is not over); None before and after.
    With `kind`: only if it is of that kind."""
    c, t = state.get("calamity") if rules.get("calamities") else None, state["tick"] if t is None else t
    return c if c and c["at"] <= t < c["until"] and kind in (None, c["kind"]) else None


def shore(state, rules) -> set:
    """The land that lies beside water: {(x, y)}. That is where a flood stands."""
    key = ("shore", state["seed"], state["size"][0], state["size"][1], sum(1 for b in state["buildings"].values() if b["kind"] == "bridge"))
    hit = _memo.get("shore")
    if hit and hit[0] == key:
        return hit[1]
    (w, h), rows, water = state["size"], state["rows"], rules["terrain"]["water"]["char"]
    out = {(x, y) for y in range(h) for x in range(w) if rows[y][x] != water and any(0 <= x + dx < w and 0 <= y + dy < h and rows[y + dy][x + dx] == water for dx, dy in SIDES)}
    _memo["shore"] = (key, out)
    return out


def _in_reach(state, rules, kind) -> list:
    """What a calamity of this kind would strike, as things stand: the fields, paved stretches and bridges by the water
    for a flood, the dwellings for a fire, the fields for a drought. A blizzard strikes everyone."""
    done = [b for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["done"]]
    if kind == "flood":
        wet = shore(state, rules)
        return [b["id"] for b in done if (b["kind"] == "field" and tuple(b["pos"]) in wet) or (b["kind"] == "bridge" and not b.get("up"))] \
            + sorted(k for k in (state.get("paved") or {}) if (int(k.partition(",")[0]), int(k.partition(",")[2])) in wet)
    if kind == "fire":
        return [b["id"] for b in done if b["kind"] in ("house", "shelter") and not b.get("up")]
    if kind == "drought":
        return [b["id"] for b in done if b["kind"] == "field"]
    return ["everyone"]


def _alarm(state, rules, pos, far, events=None):
    """Something is the matter at `pos`: whoever is within earshot stops work, wakes, and chooses anew."""
    for bot in state["bots"].values():
        task = bot["task"]
        if abs(bot["pos"][0] - pos[0]) + abs(bot["pos"][1] - pos[1]) <= far and task and not task.get("reflex") and (task["kind"] in STOPS or task["kind"] == "rest"):
            bot["task"] = None


def _strike(state, rules, c, events, rng):
    """The calamity that was coming is here: what it does at once."""
    t, v = state["tick"], rules["calamities"]["kinds"][c["kind"]]
    ev = {"t": t, "k": "calamity", "kind": c["kind"], "name": v["name"], "until": c["until"]}
    if c["kind"] == "flood":           # the water comes over its banks: what grows by it is lost, paved ways are washed out, and bridges need mending
        wet, fields, washed, spans = shore(state, rules), 0, 0, 0
        for hid in sorted(state["buildings"]):
            b = state["buildings"][hid]
            if b["kind"] == "field" and b["done"] and tuple(b["pos"]) in wet:
                fields += 1 if b.get("planted") or b.get("ready") or b.get("crop") else 0
                b["planted"], b["grown"], b["ready"] = 0, 0, False
                b.pop("crop", None)
            elif b["kind"] == "bridge" and b["done"] and not b.get("up"):
                b["up"] = {"mend": True, "level": b.get("level", 1), "need": dict(v["mend"]), "progress": 0.0, "work": v["work"], "by": "", "since": t, "touched": t}
                spans += 1
        for key in sorted(state.get("paved") or {}):
            roll = rng.random()
            if (int(key.partition(",")[0]), int(key.partition(",")[2])) in wet and roll < v["paved"]:
                del state["paved"][key]
                washed += 1
        for key in [k for k in sorted(state.get("trails") or {}) if (int(k.partition(",")[0]), int(k.partition(",")[2])) in wet]:
            del state["trails"][key]
        state["ways_v"] = state.get("ways_v", 0) + 1
        ev.update(fields=fields, paved=washed, bridges=spans)
    elif c["kind"] == "fire":          # a dwelling catches fire in the night
        homes = _in_reach(state, rules, "fire")
        if not homes:
            state["calamity"] = None
            return
        b = state["buildings"][homes[rng.randint(0, len(homes) - 1)]]
        b["fire"] = {"t": t, "heat": float(v["heat"]), "burnt": 0.0, "by": []}
        c["building"] = b["id"]
        _alarm(state, rules, b["pos"], rules["calamities"]["hear"])
        for o in state["bots"].values():       # whoever sleeps in it is out of it at once
            if o["home"] == b["id"]:
                _feel(o, "frightened", t, 240, "the fire")
        ev.update(building=b["id"], of=b["kind"], pos=list(b["pos"]), owners=list(b.get("owners") or ()))
    events.append(ev)


def _fires(state, rules, events, falls):
    """A fire grows while nobody fights it, and eats the house: water puts it out, bucket by bucket, and so does rain.
    A house that has burnt through is gone."""
    t, v = state["tick"], rules["calamities"]["kinds"]["fire"]
    for hid in sorted(k for k, b in state["buildings"].items() if b.get("fire")):
        b = state["buildings"][hid]
        f = b["fire"]
        f["heat"] = round(min(100.0, f["heat"] + v["grow"]) - (v["rain"] if falls else 0), 2)
        f["burnt"] = round(f["burnt"] + v["burn"] * max(0.0, f["heat"]) / 100, 3)
        if f["heat"] > 0 and f["burnt"] < 100:
            continue
        by = [k for k in f["by"] if k in state["bots"]]
        if f["heat"] <= 0:             # out: it stands, scorched
            del b["fire"]
            b["scorched"] = t
            for k in by:
                _count(state, rules, state["bots"][k], "doused")
                _feel(state["bots"][k], "relieved", t, 240, "the fire is out")
            events.append({"t": t, "k": "doused", "building": hid, "kind": b["kind"], "by": by, "burnt": int(f["burnt"]), "rain": bool(falls), "pos": list(b["pos"]), "owners": list(b.get("owners") or ())})
        else:                          # burnt to the ground: whoever lived there has no roof now
            lived = sorted(k for k, o in state["bots"].items() if o["home"] == hid)
            for o in state["bots"].values():
                if o["home"] == hid:
                    o["home"] = None
                    _feel(o, "grieving", t, rules["day"], "the house that burnt down")
                if o["task"] and o["task"].get("arg") == hid:
                    o["task"] = None
            del state["buildings"][hid]
            state["nodes_v"] = state.get("nodes_v", 0) + 1
            events.append({"t": t, "k": "burnt", "building": hid, "kind": b["kind"], "name": b.get("name", ""), "by": by, "lived": lived, "pos": list(b["pos"]), "owners": list(b.get("owners") or ())})
        c = state.get("calamity")
        if c and c["kind"] == "fire" and c.get("building") == hid:
            state["calamity"] = None
            events.append({"t": t, "k": "over", "kind": "fire", "name": v["name"]})


def _calamities(state, rules, events, rng, now, falls):
    """Every tick: a fire burns; what was coming strikes when its hour has come; what is upon the town ends. And once
    a day, where times are hard: does this season bring something (one a season at the most, never in its last days,
    and a camp is spared)? Then the sky says so a day ahead."""
    rule, t = since(rules, "calamities", state["tick"]), state["tick"]
    if not rule:
        return
    if any(b.get("fire") for b in state["buildings"].values()):
        _fires(state, rules, events, falls)
    c = state.get("calamity")
    if c:
        v = rule["kinds"][c["kind"]]
        if t == c["at"]:
            _strike(state, rules, c, events, rng)
        elif c["kind"] == "drought" and c["at"] < t < c["until"] and _sent(state, t) == "rain":      # rain that was sent ends a drought
            state["calamity"] = None
            events.append({"t": t, "k": "over", "kind": "drought", "name": v["name"], "by": "rain"})
        elif t >= c["until"]:
            state["calamity"] = None
            if c["kind"] == "blizzard":
                state["snowed"] = t        # (the snow it left lies for a while)
            events.append({"t": t, "k": "over", "kind": c["kind"], "name": v["name"]})
        return
    level = hard(state, rules)
    if not level or now["minute"] != 0 or age(state, rules) < rule["age"]:
        return
    season, left = now["day"] // rules["season_days"], rules["season_days"] - now["day"] % rules["season_days"]
    if state.get("struck") == season or left <= rule["spare"]:
        return
    roll, pick = rng.random(), rng.random()
    fit = [k for k, v in rule["kinds"].items() if v["season"] == now["season"] and _in_reach(state, rules, k)]
    if fit and roll < 1 - (1 - level["strike"]) ** (1 / max(1, rules["season_days"] - rule["spare"])):
        kind = fit[min(len(fit) - 1, int(pick * len(fit)))]
        v = rule["kinds"][kind]
        at = t + rules["day"] + v["at"]
        state["calamity"] = {"kind": kind, "warn": t, "at": at, "until": at + v.get("length", 30 * rules["day"])}
        state["struck"] = season
        events.append({"t": t, "k": "omen", "kind": kind, "name": v["name"], "at": at, "text": v["omen"]})


# -- generations (engine 27): weddings, coming of age, and what the skilled pass on to the young ----------------------------
def kin(state, rules):
    return since(rules, "kin", state["tick"])


def related(a, b) -> bool:
    """Parent and child, or two who have a parent in common."""
    pa, pb = set(a.get("parents") or ()), set(b.get("parents") or ())
    return a["id"] in pb or b["id"] in pa or bool(pa & pb)


def _can_wed(state, rules, a, b) -> bool:
    """May `a` ask `b` to share a roof: both grown and neither a pair with anyone, close and well known to each other,
    not kin, not asked in the last days, and no wedding waiting to be held."""
    rule, t = (kin(state, rules) or {}).get("wed"), state["tick"]
    if not rule or not since(rules, "pairs", t) or a.get("pair") or b.get("pair") or related(a, b) or wedding_due(state, rules):
        return False
    bond, back = a["bonds"].get(b["id"], {"k": 0, "l": 0}), b["bonds"].get(a["id"], {"k": 0, "l": 0})
    if bond["l"] < rule["bond"] or bond["k"] < rule["known"] or back["l"] <= 0:
        return False
    return t - a.get("asked", {}).get(b["id"], -10 ** 9) >= rule["again"] * rules["day"]


def wedding_due(state, rules, now=False):
    """The wedding that waits to be held: {"a", "b", "t", "tries"}, as long as both are there and neither has become a
    pair with someone since; None otherwise. With `now`: only if it can be held tonight (neither of the two lies ill:
    a wedding waits for the bride or the groom to be well)."""
    w = state.get("wedding") if kin(state, rules) else None
    if not w:
        return None
    a, b = state["bots"].get(w["a"]), state["bots"].get(w["b"])
    other = lambda x, y: x.get("pair") and x["pair"] != y["id"]          # (two who became a pair meanwhile, through a child, are still wed)
    return w if a and b and not other(a, b) and not other(b, a) and not (now and (a.get("ill") or b.get("ill"))) else None


def trades_open(state, rules) -> list:
    """The trades someone can take up in this town as it stands: the work on the land always; weaving, smithing, the
    sheep and healing where the town has the place for them."""
    done = {b["kind"] for b in state["buildings"].values() if b["done"]}
    needs = {"weave": "weaver", "smith": "smithy", "herd": "pen", "heal": "healer"}
    return [w for w in (since(rules, "skills", state["tick"]) or {}).get("trades", {}) if needs.get(w, "") in done | {""} and (w != "heal" or ills(state, rules))]


def trade_for(state, rules, bot) -> str:
    """The trade a young one takes up when nobody chooses for it: what it has practised most; else the one the town
    has the fewest hands for."""
    open_ = trades_open(state, rules)
    if not open_:
        return ""
    skill = bot.get("skill") or {}
    best = max(open_, key=lambda w: (skill.get(w, 0), -open_.index(w)))
    if skill.get(best, 0) > 0:
        return best
    hands = lambda w: sum(1 for o in state["bots"].values() if o.get("trade") == w or (o.get("skill") or {}).get(w, 0) >= rules["skills"]["levels"][0][0])
    return min(open_, key=lambda w: (hands(w), open_.index(w)))


def _take_trade(state, rules, bot, work, events):
    """A young one has come of age and takes up its trade: it is practised at it from this day, and is given the tool
    for it, the best the town can make, if it has none."""
    t, rite = state["tick"], kin(state, rules)["of_age"]
    skill = bot.setdefault("skill", {})
    skill[work] = max(skill.get(work, 0), rite["skill"])
    bot["trade"] = work
    made = {b["kind"] for b in state["buildings"].values() if b["done"]}
    tool = tool_for(rules, work) if since(rules, "tools", t) else ""
    tiers = [tier for tier, r in (rules.get("tiers") or {}).items() if r["at"] in made]
    given = bool(tool and tiers and not (bot.get("tools") or {}).get(tool))
    if given:
        bot.setdefault("tools", {})[tool] = [tiers[-1], rules["tiers"][tiers[-1]]["uses"]]
    state["of_age"] = [k for k in state.get("of_age") or [] if k != bot["id"]]
    name = rules["skills"]["trades"][work]
    _feel(bot, "proud", t, 480, f"being a {name} now")
    events.append(dict({"t": t, "k": "of_age", "bot": bot["id"], "trade": work, "name": name, "pos": list(bot["pos"])}, **({"tool": tool, "tier": tiers[-1]} if given else {})))


def lesson(state, rules, old, young) -> str:
    """What `old` could show `young`: the work `old` is skilled at and `young` knows less than half as well, the one
    `old` has done most of. "" when there is nothing to show, when the two are not a generation apart, when the
    young one was shown something in the last days, or when `old` has taught someone today already."""
    rule, t = (kin(state, rules) or {}).get("teach"), state["tick"]
    if not rule or not since(rules, "skills", t) or old.get("guest") or young.get("guest"):
        return ""
    apart = (young["born"] - old["born"]) // rules["day"]
    if apart < rules["life"]["adult_days"] or botlib.age_days(young, t, rules) >= rules["life"]["adult_days"] + rule["young"]:
        return ""
    if t - young.get("shown", -10 ** 9) < rule["again"] * rules["day"] or t - max((old.get("taught") or {"": -10 ** 9}).values()) < rule.get("daily", 1) * rules["day"]:
        return ""                  # (a young one is shown something every few days, and nobody teaches all day)
    mine, theirs = old.get("skill") or {}, young.get("skill") or {}
    works = sorted((w for w in rules["skills"]["trades"] if mine.get(w, 0) >= rule["least"] and theirs.get(w, 0) * 2 < mine[w]), key=lambda w: (-mine[w], w))
    return works[0] if works else ""


# -- their own culture (engine 28): a stone the town carves, years with names, feasts of their own, paintings -----------------
# What the town remembers (moments()): the day it was founded, each new stage, the wall closed, a great work finished,
# the first wedding, the last founder's death. Once it has a monument, a line may be carved into it for the newest of
# them (state["carve"] is the one waiting; the first line is for the founding), a feast of its own may be founded for
# any of them (state["own_feasts"]), and each year that ends is given a name (state["years"]). The town's song and its
# paintings are words and pictures, not the world's own: they are in the record (say events with the topic "verse",
# and painted events; the pictures themselves are kept beside the world: record.py).
def culture(state, rules):
    return since(rules, "culture", state["tick"])


def year_days(rules) -> int:
    return rules["season_days"] * len(rules["seasons"])


def moments(state, rules) -> list:
    """What the town remembers, oldest first: [{"t", "why", "short"}], its founding first (every town has that one,
    also one from before there were moments)."""
    if not culture(state, rules):
        return []
    return [{"t": 0, "why": f"{state['name']} was founded", "short": "the founding"}] + (state.get("moments") or [])


def _monument(state) -> bool:
    return any(b["kind"] == "monument" and b["done"] for b in state["buildings"].values())


def _moment(state, rules, why, short, carve=True):
    """Something the town will remember happened just now: kept (the newest dozen), and, where a monument stands, a
    line for it may be carved."""
    if not culture(state, rules):
        return
    t = state["tick"]
    kept = state.setdefault("moments", [])
    kept.append({"t": t, "why": why, "short": short})
    del kept[:-rules["culture"].get("moments", 12)]
    if carve and _monument(state):
        state["carve"] = {"t": t, "why": why}


def stone_lines(state) -> list:
    return state.get("stone") or []


def carve_line(state, rules) -> str:
    """The line waiting to be carved, in plain words, where nobody finds better ones: "The wall was closed on day 40." """
    c = state.get("carve") or {}
    return f"{c['why'][:1].upper()}{c['why'][1:]} on day {c['t'] // rules['day'] + 1}." if c else ""


def carved(text, most=120) -> str:
    """A line for the stone as someone gave it: one line, without the quotation marks around it; its full stop stays."""
    text = " ".join(str(text or "").replace("“", " ").replace("”", " ").replace('"', " ").split()).strip(" ,:;'’*_-")
    return (text[:most].rsplit(" ", 1)[0] + "." if len(text) > most else text) if text else ""


def occasion(state, rules):
    """What a feast of the town's own could be kept for: the oldest moment the town remembers that has no feast yet
    (nor one voted down a little while ago). None when there is none, or the town keeps enough feasts of its own."""
    rule = culture(state, rules)
    if not rule or len(state.get("own_feasts") or []) >= rule.get("feasts", 3):
        return None
    kept, tried = {f["why"] for f in state.get("own_feasts") or []}, state.get("tried") or {}
    for m in moments(state, rules):
        if m["why"] not in kept and state["tick"] - tried.get("feastday:" + m["why"], -10 ** 9) >= rules["laws"]["again"] * rules["day"]:
            return m
    return None


def own_feast_today(state, rules):
    """The feast of the town's own that is kept today, if any: its name. (Not on the day it was founded.)"""
    if not culture(state, rules):
        return None
    day = clock(state, rules)["day"]
    return next((f["name"] for f in state.get("own_feasts") or [] if f["on"] == day % year_days(rules) and day > f["t"] // rules["day"]), None)


def year_due(state, rules):
    """The year that has ended last, by its number from 0, while it has no name yet; None otherwise. (In a town from
    before there were names, the years that ended before are left without.)"""
    if not culture(state, rules):
        return None
    n = clock(state, rules)["year"] - 1
    if n < 0 or str(n) in (state.get("years") or {}) or (n + 1) * year_days(rules) * rules["day"] < (rules.get("since") or {}).get("culture", 0):
        return None
    return n


def year_name(state, rules, n) -> str:
    """A plain name for a year that has ended, by what the town remembers of it ("the year of the wall"); else by
    what there was most of in it: farewells, children, strangers, building; else "the quiet year"."""
    start, end = n * year_days(rules) * rules["day"], (n + 1) * year_days(rules) * rules["day"]
    of = [m for m in moments(state, rules) if start <= m["t"] < end]
    if of:
        return f"the year of {of[-1]['short']}"
    within = lambda t: t is not None and start <= t < end
    died = sum(1 for g in state["gone"].values() if within(g.get("died")))
    born = sum(1 for b in list(state["bots"].values()) + list(state["gone"].values()) if b.get("parents") and within(b.get("born")))
    came = sum(1 for b in state["bots"].values() if within(b.get("came")))
    built = sum(1 for b in state["buildings"].values() if b["done"] and within(b.get("since")))
    return ("the year of farewells" if died >= 2 and died >= born else "the year of the children" if born >= 2 else "the year of the strangers" if came >= 2
            else "the year of building" if built >= 4 else "the quiet year")


# -- a town that grows outward: bridges, houses of their own, a wall ---------------------------------------------------------
def job_of(b):
    """What is being worked on at a building: the building itself while it is unfinished; the raising of a house that
    stands (b["up"]); None when nothing is. It holds the "need" and the "progress" of that work."""
    return b if not b["done"] else b.get("up")


def work_of(rules, b) -> float:
    """How much work it takes in all: a bridge more the longer it is, a house's raising what its next step takes."""
    return (job_of(b) or b).get("work") or rules["buildings"][b["kind"]]["work"]


def cost_of(state, rules, kind) -> dict:
    """What the next building of a kind takes. A bridge takes so much for every tile of water it crosses."""
    if kind == "bridge":
        site, per = _bridge_site(state, rules), rules["bridges"]["cost"]
        return {r: n * len(site["span"]) for r, n in per.items()} if site else dict(per)
    return rules["buildings"][kind]["cost"]


def _land(state, rules) -> tuple:
    """The land as the feet know it, whatever grows or stands on it: (which piece of land every tile belongs to, 0 for
    water; how many tiles each piece has; how many steps every tile is from the town's middle, -1 where no way
    leads). A finished bridge joins what it connects."""
    w, h = state["size"]
    spans = sorted(tuple(t) for b in state["buildings"].values() if b["kind"] == "bridge" and b["done"] for t in b.get("span") or ())
    key = ("land", state["seed"], hash(tuple(state["rows"])), tuple(spans), tuple(state["center"]))
    hit = _memo.get("land")
    if hit and hit[0] == key:
        return hit[1]
    water = rules["terrain"]["water"]["char"]
    walk = [c != water for row in state["rows"] for c in row]
    for x, y in spans:
        walk[y * w + x] = True
    sides = _sides(w, h)
    piece, sizes = [0] * (w * h), [0]
    for i in range(w * h):
        if walk[i] and not piece[i]:
            n = len(sizes)
            sizes.append(0)
            piece[i], stack = n, [i]
            while stack:
                j = stack.pop()
                sizes[n] += 1
                for k in sides[j]:
                    if walk[k] and not piece[k]:
                        piece[k] = n
                        stack.append(k)
    steps = [-1] * (w * h)
    s = state["center"][1] * w + state["center"][0]
    steps[s], row = 0, [s]
    while row:
        nxt = []
        for i in row:
            for j in sides[i]:
                if walk[j] and steps[j] < 0:
                    steps[j] = steps[i] + 1
                    nxt.append(j)
        row = nxt
    _memo["land"] = (key, (piece, sizes, steps))
    return piece, sizes, steps


def _bridge_site(state, rules):
    """Where the town's next bridge would go: {"foot": the tile of its own shore it starts from, "span": the tiles of
    water it crosses, "far": where it comes to land, "to": "island" (land nobody can reach on foot) or "shore" (its
    own land, a long way round the water), "saves": how many steps shorter the way becomes}. None when no water
    within reach is worth crossing. A bridge runs straight, over six tiles of water at the most."""
    rule = since(rules, "bridges", state["tick"])
    if not rule:
        return None
    piece, sizes, steps = _land(state, rules)
    w, h = state["size"]
    taken = sorted((b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["kind"] != "bridge")
    spans = sorted(tuple(t) for b in state["buildings"].values() if b["kind"] == "bridge" and b["done"] for t in b.get("span") or ())
    key = ("bridge", state["seed"], hash(tuple(state["rows"])), tuple(spans), tuple(state["center"]), tuple(taken), json.dumps(rule, sort_keys=True))
    hit = _memo.get("bridge")
    if hit and hit[0] == key:
        return hit[1]
    water, rows, taken = rules["terrain"]["water"]["char"], state["rows"], set(taken)
    home = piece[state["center"][1] * w + state["center"][0]]
    best = None
    for y in range(h):
        for x in range(w):
            d0 = steps[y * w + x]
            if piece[y * w + x] != home or not 0 <= d0 <= rule["near"] or (x, y) in taken:
                continue
            for dx, dy in SIDES:
                span, px, py = [], x + dx, y + dy
                while 0 <= px < w and 0 <= py < h and rows[py][px] == water and len(span) <= rule["span"]:
                    span.append([px, py])
                    px, py = px + dx, py + dy
                if not 1 <= len(span) <= rule["span"] or not (0 <= px < w and 0 <= py < h) or (px, py) in taken:
                    continue
                there = piece[py * w + px]
                if there != home and sizes[there] >= rule["least"]:      # land beyond the water: the shorter the bridge and the nearer its foot, the better
                    score, to, saves = (0, len(span) * 6 + d0, y, x, dy, dx), "island", 0
                elif there == home and steps[py * w + px] - (d0 + len(span) + 1) >= rule["saves"]:
                    saves = steps[py * w + px] - (d0 + len(span) + 1)    # the town's own land, a long way round: the more it saves for every tile of bridge, the better
                    score, to = (1, -saves / (len(span) + 2), y, x, dy, dx), "shore"
                else:
                    continue
                if best is None or score < best[0]:
                    best = (score, {"foot": [x, y], "span": span, "far": [px, py], "to": to, "saves": saves})
    _memo["bridge"] = (key, best[1] if best else None)
    return best[1] if best else None


def house_of(state, bot):
    """The house that is this one's own (it built it, or it belongs to it together with whoever did); None."""
    for hid in sorted(state["buildings"]):
        b = state["buildings"][hid]
        if b["kind"] == "house" and bot["id"] in (b.get("owners") or ()):
            return b
    return None


def partner(state, bot):
    """This one's mate: whoever it is a pair with; in a world that knows no pairs, whoever it has a child with (the
    latest child counts, among those still alive). None when there is nobody."""
    if bot.get("pair"):
        return state["bots"].get(bot["pair"])
    best = None
    for kid in list(state["bots"].values()) + list(state["gone"].values()):
        other = next((p for p in kid.get("parents") or () if p != bot["id"]), None) if bot["id"] in (kid.get("parents") or ()) else None
        if other in state["bots"] and (best is None or (kid["born"], kid["id"]) > best[0]):
            best = ((kid["born"], kid["id"]), other)
    return state["bots"][best[1]] if best else None


def _pair(state, rules, a, b, events):
    """A he and a she who raise a child are a pair from then on, and live under one roof: in the house of whichever
    has one (the finer one, if both have); the other's house stands empty then, for whoever has none."""
    if not since(rules, "pairs", state["tick"]) or a.get("pair") or b.get("pair"):
        return
    a["pair"], b["pair"] = b["id"], a["id"]
    events.append({"t": state["tick"], "k": "pair", "bot": a["id"], "other": b["id"]})
    ha, hb = house_of(state, a), house_of(state, b)
    if ha and hb and ha is not hb:
        keep, leave, mover = (ha, hb, b) if (ha.get("level", 1), ha["done"]) >= (hb.get("level", 1), hb["done"]) else (hb, ha, a)
        leave["owners"] = [o for o in leave["owners"] if o != mover["id"]]
        keep["owners"] = [o for o in keep["owners"] if o != mover["id"]] + [mover["id"]]
        for o in state["bots"].values():           # whoever lived with the one that moves comes along
            if o["home"] == leave["id"] and not leave["owners"]:
                o["home"] = keep["id"] if keep["done"] else None
    elif ha or hb:
        house, mover = (ha, b) if ha else (hb, a)
        if mover["id"] not in house["owners"]:
            house["owners"] = house["owners"] + [mover["id"]]
    house = house_of(state, a)
    if house and house["done"]:
        _move_in(state, rules, house, events)
    elif not house:                                # no house yet: a bed side by side in the shelter, where there is one
        for x, y in ((a, b), (b, a)):
            if x["home"] and y["home"] != x["home"] and _free_bed(state, rules, x["home"]):
                y["home"] = x["home"]
                break


def _move_in(state, rules, house, events):
    """A house stands and belongs to someone: they live there from now on, and their children with them, as far as
    it has beds."""
    owners = [state["bots"][o] for o in house.get("owners") or () if o in state["bots"]]
    beds = rules["buildings"]["house"].get("beds", 4)
    for bot in owners:
        bot["home"] = house["id"]
    for kid in (state["bots"][k] for k in sorted(state["bots"])):
        here = sum(1 for o in state["bots"].values() if o["home"] == house["id"])
        if here < beds and kid["home"] != house["id"] and botlib.stage(kid, state["tick"], rules) == "child" and any(p in house["owners"] for p in kid.get("parents") or ()):
            kid["home"] = house["id"]


def _households(state, rules, events):
    """Once a day, who lives where is put in order. Whoever has a child with a house's owner, and no house, belongs
    to it too. A house whose owners are no more goes to whoever still lives in it, the eldest; if nobody does, it
    stands empty until someone moves in. Children live with their parents."""
    if since(rules, "pairs", state["tick"]):           # (in a world from before there were pairs: whoever has a child together is one from now on)
        for kid in sorted(state["bots"].values(), key=lambda k: (-k["born"], k["id"])):
            two = [state["bots"][p] for p in kid.get("parents") or () if p in state["bots"]]
            if len(two) == 2 and not two[0].get("pair") and not two[1].get("pair"):
                _pair(state, rules, two[0], two[1], events)
    if not since(rules, "houses", state["tick"]):
        return
    for hid in sorted(state["buildings"]):
        b = state["buildings"][hid]
        if b["kind"] != "house":
            continue
        owners = [o for o in b.get("owners") or () if o in state["bots"]]
        if b["done"] and not owners:
            heirs = sorted((o for o in state["bots"].values() if o["home"] == hid), key=lambda o: (o["born"], o["id"]))
            if heirs:
                owners = [heirs[0]["id"]]
                events.append({"t": state["tick"], "k": "heir", "bot": heirs[0]["id"], "building": hid, "pos": b["pos"]})
        b["owners"] = owners
        for o in list(owners):
            mate = partner(state, state["bots"][o])
            if mate and mate["id"] not in b["owners"] and len(b["owners"]) < 2 and not house_of(state, mate):
                b["owners"] = b["owners"] + [mate["id"]]
        if b["done"]:
            _move_in(state, rules, b, events)


def _ground(state, rules) -> list:
    """Where feet can go at all, wall or no wall: the land, and every bridge, built or begun (a flat list of yes and no)."""
    w = state["size"][0]
    water = rules["terrain"]["water"]["char"]
    walk = [c != water for row in state["rows"] for c in row]
    for b in state["buildings"].values():
        if b["kind"] == "bridge":
            for x, y in b.get("span") or ():
                walk[y * w + x] = True
    return walk


def _cut_off(state, walk, shut) -> set:
    """The ground that can be walked to from the town's middle with no wall at all, and can't with `shut` (tiles, as
    numbers) closed: what a wall would cut off."""
    w, h = state["size"]
    sides, (cx, cy) = _sides(w, h), state["center"]

    def reached(shut):
        seen, stack = {cy * w + cx}, [cy * w + cx]
        while stack:
            i = stack.pop()
            for j in sides[i]:
                if walk[j] and j not in seen and j not in shut:
                    seen.add(j)
                    stack.append(j)
        return seen
    return reached(()) - reached(shut) - set(shut)


def _step_off(state, rules, bot) -> bool:
    """Whoever stands walled in steps down to the nearest ground from which the town can be walked to. That is: on a
    part of the wall that has just been finished, with wall or water on every side (a corner tower on an islet shut
    in the two who built it, and they starved there); or on a part that is still to be built, when its neighbours
    were finished round it (one stood on the place for a corner tower while the stretches to both sides of it were
    closed, and starved a day later: both in stand-in towns of forty-five days). True when it had to."""
    w, h = state["size"]
    cost = _costs(state, rules)
    x, y = bot["pos"]
    cx, cy = state["center"]
    beside = lambda a, b: any(0 <= a + dx < w and 0 <= b + dy < h and cost[(b + dy) * w + a + dx] for dx, dy in SIDES)
    home = lambda a, b: reach(state, rules, [a, b], far=True)[0][cy * w + cx] >= 0
    if beside(x, y):               # there is ground to step onto: shut in all the same only on the wall's own line, in a pocket of it from which no way leads home
        if not any(bot["pos"] in q["tiles"] for q in (state.get("wall") or {}).get("parts", ())) or home(x, y):
            return False
    steps = _land(state, rules)[2]
    near = sorted((max(abs(a - x), abs(b - y)), abs(a - x) + abs(b - y), b, a) for b in range(max(0, y - 6), min(h, y + 7)) for a in range(max(0, x - 6), min(w, x + 7))
                  if (a, b) != (x, y) and cost[b * w + a] and steps[b * w + a] >= 0 and not building_at(state, a, b))
    spot = next(((a, b) for _, _, b, a in near[:24] if beside(a, b) and home(a, b)), None) or next(((a, b) for _, _, b, a in near if beside(a, b)), None)
    if not spot:                   # (not the tile it stands on, and not another one that is shut in)
        return False
    bot["pos"] = [spot[0], spot[1]]
    if bot["task"]:
        bot["task"]["path"] = []
    return True


def _plan_wall(state, rules):
    """The town's wall, planned: a ring round everything that stands (fields may lie before it), two tiles out. Towers
    at its corners; a gate in every side, where the most feet go (or in its middle); a gate, too, wherever ground
    would be cut off without one (a bridge is ground: what lies beyond it stays within reach). What lies in water
    needs no wall. Returns {"box", "parts"}, each part
    {"kind": "wall" | "gate" | "tower", "tiles", "need", "work", "progress", "done"}; None when nothing stands yet."""
    if land_of(state, rules):
        plan = _plan_wall_outline(state, rules)      # (a town of 8.0 gets a wall that follows it, not a box)
        if plan:
            return plan
    rule = rules["wall"]
    w, h = state["size"]
    far = lambda k: bool((rules["buildings"].get(k) or {}).get("outpost"))       # (an outpost stands out on the land: the wall is not drawn round it)
    held = [b["pos"] for b in state["buildings"].values() if b["kind"] not in OPEN and not far(b["kind"])] + [s for k, s in _claims(state) if k not in OPEN and k != "wall" and not far(k)]
    if not held:
        return None
    cx, cy = state["center"]
    m, least = rule["margin"], rule.get("least", 6)
    x0, x1 = max(0, min(min(p[0] for p in held) - m, cx - least)), min(w - 1, max(max(p[0] for p in held) + m, cx + least))
    y0, y1 = max(0, min(min(p[1] for p in held) - m, cy - least)), min(h - 1, max(max(p[1] for p in held) + m, cy + least))
    water = rules["terrain"]["water"]["char"]
    stands = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values()}
    ring = [(x, y0) for x in range(x0, x1)] + [(x1, y) for y in range(y0, y1)] + [(x, y1) for x in range(x1, x0, -1)] + [(x0, y) for y in range(y1, y0, -1)]
    corners = {(x0, y0), (x1, y0), (x1, y1), (x0, y1)}
    land = lambda x, y: 0 <= x < w and 0 <= y < h and state["rows"][y][x] != water
    kind = {t: ("tower" if t in corners else "wall") for t in ring if land(*t) and t not in stands}
    wear = lambda t: 10 ** 6 if f"{t[0]},{t[1]}" in (state.get("paved") or {}) else (state.get("trails") or {}).get(f"{t[0]},{t[1]}", 0)
    side_of = lambda t: 0 if t[1] == y0 else 2 if t[1] == y1 else 1 if t[0] == x1 else 3
    inward = ((0, 1), (-1, 0), (0, -1), (1, 0))
    for side in range(4):          # a gate in every side: where the trail crosses it, else in its middle
        through = []
        for t in ring:
            if kind.get(t) == "wall" and side_of(t) == side:
                dx, dy = inward[side]
                if land(t[0] + dx, t[1] + dy) and land(t[0] - dx, t[1] - dy) and (t[0] + dx, t[1] + dy) not in stands:
                    mid = abs(t[0] - (x0 + x1) / 2) if side in (0, 2) else abs(t[1] - (y0 + y1) / 2)
                    through.append((-wear(t), mid, t))
        if through:
            kind[min(through)[2]] = "gate"
    sides = _sides(w, h)
    walk = _ground(state, rules)   # (the plan once looked at the land alone: a stretch was built across the landing of the bridge to an
    for _ in range(12):            # islet, and five who were at work beyond it starved with a full store) Wherever ground would be cut off, one more gate
        shut = {y * w + x for (x, y), k in kind.items() if k != "gate"}
        lost = _cut_off(state, walk, shut)
        if not lost:
            break
        fix = sorted(t for t, k in kind.items() if k == "wall" and any(j in lost for j in sides[t[1] * w + t[0]]) and any(j not in lost and j not in shut and walk[j] for j in sides[t[1] * w + t[0]]))
        if not fix:
            fix = sorted(t for t, k in kind.items() if k == "wall" and any(j in lost for j in sides[t[1] * w + t[0]]))
        if not fix:
            break
        kind[min(fix, key=lambda t: (-wear(t), abs(t[0] - cx) + abs(t[1] - cy), t))] = "gate"
    parts, run = [], []

    def close():
        n = -(-len(run) // rule["stretch"])        # a long run in stretches of four tiles at the most, as even as they come
        for i in range(n):
            tiles = run[len(run) * i // n: len(run) * (i + 1) // n]
            parts.append({"kind": "wall", "tiles": [list(t) for t in tiles], "need": {r: v * len(tiles) for r, v in rule["wall"]["cost"].items()},
                          "work": rule["wall"]["work"] * len(tiles), "progress": 0.0, "done": False})
        del run[:]
    for t in ring:
        k = kind.get(t)
        if k == "wall" and (not run or side_of(run[-1]) == side_of(t)):
            run.append(t)
            continue
        close()
        if k == "wall":
            run.append(t)
        elif k:
            parts.append({"kind": k, "tiles": [list(t)], "need": dict(rule[k]["cost"]), "work": rule[k]["work"], "progress": 0.0, "done": False})
    close()
    return {"box": [x0, y0, x1, y1], "parts": parts} if parts else None


def _plan_wall_outline(state, rules):
    """The wall of a town of 8.0: it follows the town round, a margin out from everything that stands, smoothed and
    without holes; land that would be shut in between the town and the water is taken in. Towers where it turns, five
    or six of them spread round it; a gate in each quarter where the most feet go; the same parts as a wall of before,
    each with the way its tiles run ("along"), and the rows within it ("inside": [y, x0, x1]). The edge of the land and
    the water close it where the town reaches that far. None where it can't be walked round as one ring (then the
    box is used)."""
    import math
    rule = rules["wall"]
    w, h = state["size"]
    rows = state["rows"]
    water = rules["terrain"]["water"]["char"]
    land = lambda x, y: 0 <= x < w and 0 <= y < h and rows[y][x] != water
    far = lambda k: bool((rules["buildings"].get(k) or {}).get("outpost"))
    held = [b["pos"] for b in state["buildings"].values() if b["kind"] not in OPEN and not far(b["kind"])] + [s for k, s in _claims(state) if k not in OPEN and k != "wall" and not far(k)]
    if not held:
        return None
    m = rule["margin"] + 1.5
    inside = {(x, y) for px, py in held for y in range(int(py - m), int(py + m) + 1) for x in range(int(px - m), int(px + m) + 1)
              if (x - px) ** 2 + (y - py) ** 2 <= m * m}
    for _ in range(2):                                # smoothed: what lies between two bulges is taken in
        grow = {(x + dx, y + dy) for x, y in inside for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        inside |= {q for q in grow if all((q[0] + dx, q[1] + dy) in grow for dx in (-1, 0, 1) for dy in (-1, 0, 1))}
    x0, x1 = min(x for x, _ in inside) - 2, max(x for x, _ in inside) + 2
    y0, y1 = min(y for _, y in inside) - 2, max(y for _, y in inside) + 2
    box = lambda q: x0 <= q[0] <= x1 and y0 <= q[1] <= y1
    border = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if x in (x0, x1) or y in (y0, y1)]

    def flood(seeds, through):
        out, stack = set(seeds), list(seeds)
        while stack:
            x, y = stack.pop()
            for dx, dy in SIDES:
                q = (x + dx, y + dy)
                if box(q) and q not in out and q not in inside and through(q):
                    out.add(q)
                    stack.append(q)
        return out
    outside = flood([q for q in border if q not in inside], lambda q: True)           # without holes: what can't be reached from outside is within
    inside = {(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if (x, y) not in outside}
    ashore = flood([q for q in border if q not in inside and land(*q)], lambda q: land(*q))      # land shut in between the town and the water: within
    left = {(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if (x, y) not in inside and (x, y) not in ashore and land(x, y)}
    while left:
        piece, stack = set(), [min(left)]
        while stack:
            q = stack.pop()
            if q in left:
                left.discard(q)
                piece.add(q)
                stack.extend((q[0] + dx, q[1] + dy) for dx, dy in SIDES)
        if len(piece) <= 40 and any((x + dx, y + dy) in inside for x, y in piece for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
            inside |= piece
    ring = {(x + dx, y + dy) for x, y in inside for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - inside
    start = min(ring, key=lambda q: (q[1], q[0]))
    order, seen, cur, heading = [start], {start}, start, (1, 0)
    turns = lambda d: [(-d[1], d[0]), d, (d[1], -d[0]), (-d[0], -d[1])]        # (left first: the town stays on the same side)
    while True:
        nxt = None
        for d in turns(heading):
            q = (cur[0] + d[0], cur[1] + d[1])
            if q in ring and q not in seen:
                nxt, heading = q, d
                break
        if not nxt:
            break
        order.append(nxt)
        seen.add(nxt)
        cur = nxt
    if len(order) < 0.9 * len(ring) or abs(order[-1][0] - start[0]) + abs(order[-1][1] - start[1]) > 2:
        return None                                   # (not one ring when walked round: a box, as before)
    ring, on_ring = order, set(order)
    stands = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values()}
    n = len(ring)
    run_of = lambda i: "x" if ring[i - 1][1] == ring[i][1] == ring[(i + 1) % n][1] else "y" if ring[i - 1][0] == ring[i][0] == ring[(i + 1) % n][0] else \
        ("x" if ring[(i + 1) % n][1] == ring[i][1] else "y")
    mx, my = sum(p[0] for p in held) / len(held), sum(p[1] for p in held) / len(held)
    kind, towers, gap = {}, [], max(7, n // 6)
    for i, q in enumerate(ring):
        if not land(*q) or q in stands:
            continue
        a, b = ring[i - 1], ring[(i + 1) % n]
        if a[0] != b[0] and a[1] != b[1] and all(min(abs(i - j), n - abs(i - j)) >= gap for j in towers):
            kind[q] = "tower"
            towers.append(i)
        else:
            kind[q] = "wall"
    wear = lambda q: 10 ** 6 if f"{q[0]},{q[1]}" in (state.get("paved") or {}) else (state.get("trails") or {}).get(f"{q[0]},{q[1]}", 0)
    passable = lambda q: any((q[0] + dx, q[1] + dy) in inside and land(q[0] + dx, q[1] + dy) and (q[0] + dx, q[1] + dy) not in stands and
                             (q[0] - dx, q[1] - dy) not in inside and (q[0] - dx, q[1] - dy) not in on_ring and land(q[0] - dx, q[1] - dy) for dx, dy in SIDES)
    quarter = lambda q: int(((math.atan2(q[1] - my, q[0] - mx) + math.pi) / (2 * math.pi)) * 4) % 4
    for k in range(4):                                # a gate in every quarter: where the trail crosses it, else in its middle
        cands = [q for q in ring if kind.get(q) == "wall" and quarter(q) == k and passable(q)]
        if cands:
            best = min((-wear(q), i) for i, q in enumerate(cands))
            kind[cands[best[1]] if best[0] < 0 else cands[len(cands) // 2]] = "gate"
    sides, walk = _sides(w, h), _ground(state, rules)
    cx, cy = state["center"]
    for _ in range(12):                               # wherever ground would be cut off, one more gate (as with a wall of before)
        shut = {y * w + x for (x, y), k in kind.items() if k != "gate"}
        lost = _cut_off(state, walk, shut)
        if not lost:
            break
        fix = sorted(q for q, k in kind.items() if k == "wall" and any(j in lost for j in sides[q[1] * w + q[0]]) and any(j not in lost and j not in shut and walk[j] for j in sides[q[1] * w + q[0]]))
        if not fix:
            fix = sorted(q for q, k in kind.items() if k == "wall" and any(j in lost for j in sides[q[1] * w + q[0]]))
        if not fix:
            break
        kind[min(fix, key=lambda q: (-wear(q), abs(q[0] - cx) + abs(q[1] - cy), q))] = "gate"
    parts, run = [], []

    def close():
        k = -(-len(run) // rule["stretch"])
        for i in range(k):
            tiles = run[len(run) * i // k: len(run) * (i + 1) // k]
            parts.append({"kind": "wall", "tiles": [list(q) for q, _ in tiles], "along": [a for _, a in tiles], "need": {r: v * len(tiles) for r, v in rule["wall"]["cost"].items()},
                          "work": rule["wall"]["work"] * len(tiles), "progress": 0.0, "done": False})
        del run[:]
    for i, q in enumerate(ring):
        k = kind.get(q)
        if k == "wall" and (not run or abs(run[-1][0][0] - q[0]) + abs(run[-1][0][1] - q[1]) <= 1):
            run.append((q, run_of(i)))
            continue
        close()
        if k == "wall":
            run.append((q, run_of(i)))
        elif k:
            parts.append({"kind": k, "tiles": [list(q)], "along": [run_of(i)], "need": dict(rule[k]["cost"]), "work": rule[k]["work"], "progress": 0.0, "done": False})
    close()
    spans = []
    for y in range(y0, y1 + 1):
        xs = sorted(x for x in range(x0, x1 + 1) if (x, y) in inside)
        for x in xs:
            if spans and spans[-1][0] == y and spans[-1][2] == x - 1:
                spans[-1][2] = x
            else:
                spans.append([y, x, x])
    xs, ys = [q[0] for q in ring], [q[1] for q in ring]
    return {"box": [max(0, min(xs)), max(0, min(ys)), min(w - 1, max(xs)), min(h - 1, max(ys))], "parts": parts, "outline": True, "inside": spans} if parts else None

def _mend_wall(state, rules) -> list:
    """A wall never cuts ground off. Wherever a part of the wall as it is planned, built or not, would leave ground out
    of reach that feet could get to without it (over a bridge too), one tile of that part becomes a gate: a gate still
    to be built where the part is, one that stands where the part stands. So a bridge marked out after the wall was
    planned keeps its landing, and a wall of an older world that had cut an islet off opens again. Returns the tiles."""
    wall = state.get("wall")
    if not wall or not wall.get("parts"):
        return []
    rule, w = rules["wall"], state["size"][0]
    sides, walk, (cx, cy) = _sides(*state["size"]), _ground(state, rules), state["center"]
    wear = lambda t: 10 ** 6 if f"{t[0]},{t[1]}" in (state.get("paved") or {}) else (state.get("trails") or {}).get(f"{t[0]},{t[1]}", 0)
    opened = []
    for _ in range(12):
        shut = {t[1] * w + t[0] for q in wall["parts"] if q["kind"] != "gate" for t in q["tiles"]}
        lost = _cut_off(state, walk, shut)
        if not lost:
            break
        at = [(i, n) for i, q in enumerate(wall["parts"]) if q["kind"] != "gate" for n, t in enumerate(q["tiles"]) if any(j in lost for j in sides[t[1] * w + t[0]])]
        through = [(i, n) for i, n in at if any(walk[j] and j not in lost and j not in shut                       # one with ground on its other side that is within reach
                                                 for j in sides[wall["parts"][i]["tiles"][n][1] * w + wall["parts"][i]["tiles"][n][0]])]
        if not at:
            break
        tile = lambda p: wall["parts"][p[0]]["tiles"][p[1]]
        i, n = min(through or at, key=lambda p: (wall["parts"][p[0]]["kind"] != "wall", -wear(tile(p)), abs(tile(p)[0] - cx) + abs(tile(p)[1] - cy), tile(p)))
        q = wall["parts"][i]

        def piece(kind, tiles, share):
            cost = rule[kind]["cost"]
            new = {"kind": kind, "tiles": [list(t) for t in tiles], "need": {r: v * (len(tiles) if kind == "wall" else 1) for r, v in cost.items()},
                   "work": rule[kind]["work"] * (len(tiles) if kind == "wall" else 1), "progress": 0.0, "done": False}
            if q["done"]:                      # what stands, stands: the stretch as it was, with a gate in it
                new.update(done=True, progress=new["work"], need={r: 0 for r in new["need"]})
            elif kind == "wall":               # what was begun stays begun, with its share of the work done and of the stone brought
                new["progress"] = round(q["progress"] * share, 2)
                new["need"] = {r: min(v, -(-q["need"].get(r, 0) * len(tiles) // len(q["tiles"]))) for r, v in new["need"].items()}
                if q.get("begun"):
                    new["begun"] = True
            return new
        tiles = q["tiles"]
        wall["parts"][i:i + 1] = ([piece("wall", tiles[:n], n / len(tiles))] if n else []) + [piece("gate", [tiles[n]], 0)] \
            + ([piece("wall", tiles[n + 1:], (len(tiles) - n - 1) / len(tiles))] if tiles[n + 1:] else [])
        opened.append(list(tiles[n]))
    if opened:
        state["ways_v"] = state.get("ways_v", 0) + 1           # the page draws it anew, and the ways are found anew
        for b in state["bots"].values():                       # (the parts are numbered anew: whoever was at work on one chooses again)
            if b["task"] and b["task"]["kind"] == "wall":
                b["task"] = None
    return opened


def walled(state, pos) -> bool:
    """Does this place lie inside the town's wall, and is that wall closed?"""
    return behind_wall(state, pos)


def behind_wall(state, pos, edge=False) -> bool:
    """Does this place lie within the town's closed wall? A wall of before: within its box (`edge`: the line of the
    box counts too, as it does for the wolves); a wall that follows its town (8.0): within its rows, or (`edge`) on it."""
    wall = state.get("wall")
    if not (wall and wall.get("closed")):
        return False
    if wall.get("inside") is not None:
        if any(y == pos[1] and x0 <= pos[0] <= x1 for y, x0, x1 in wall["inside"]):
            return True
        return edge and any(q[0] == pos[0] and q[1] == pos[1] for part in wall["parts"] for q in part["tiles"])
    b = wall["box"]
    return (b[0] <= pos[0] <= b[2] and b[1] <= pos[1] <= b[3]) if edge else (b[0] < pos[0] < b[2] and b[1] < pos[1] < b[3])


def _labour(state, rules, bot, task, job, total, events, done, name) -> bool:
    """A shift of work on something that is being built (`job` holds its "need" and "progress", `total` is the work
    it takes in all): first whatever this one has of the materials it waits for, then the work itself. True when
    it stays at it: it works on for a shift, as long as it has the strength; then it looks up and chooses anew."""
    t = state["tick"]
    job["touched"] = t
    task["worked"] = task.get("worked", 0) + 10
    fit = bot["energy"] > 15 and bot["hunger"] < 85 and task["worked"] < rules.get("shift", 60)
    brought = {}
    for res, n in sorted((job.get("need") or {}).items()):
        n = min(n, _have(state, bot, res)) if n > 0 else 0
        if n:
            _spend(state, bot, res, n)
            job["need"][res] -= n
            brought[res] = n
    left = {r: n for r, n in (job.get("need") or {}).items() if n > 0}
    if brought:
        events.append(dict({"t": t, "k": "brought", "bot": bot["id"], "res": brought, "lacks": left}, **name))
    if left:
        done["lacks"] = left                       # nothing more to do here until someone brings the rest
        return False
    if brought:
        return fit                                 # everything is there now: to work
    speed = 1.0 + (0.5 if any(x["kind"] == "workshop" and x["done"] for x in state["buildings"].values()) else 0) + 0.4 * bot["traits"]["hardworking"]
    speed *= pace(state, rules, bot, "build")      # a hammer, and a practised hand
    _used(state, rules, bot, "build", events)
    job["progress"] = round(job["progress"] + speed * 10, 2)
    return fit and job["progress"] < total


# -- wild animals: wolves on winter nights, sheep on the far meadows -------------------------------------------------------------
def names(state) -> dict:
    """Everyone the world knows by name, {id: name}: its inhabitants, its dead, whoever is its guest just now, and
    whoever has passed through."""
    out = {k: v["name"] for k, v in (state.get("away") or {}).items()}
    out.update({k: v["name"] for k, v in state["gone"].items()})
    out.update({k: v["name"] for k, v in (state.get("guests") or {}).items()})
    out.update({k: v["name"] for k, v in state["bots"].items()})
    return out


def _edge(state, rules, rng):
    """A place at the edge of the land from which the town can be walked to: where whoever comes from elsewhere
    appears. (On land that touches no edge: one of the places furthest from the town's middle.)"""
    w, h = state["size"]
    dist, _ = reach(state, rules, state["center"], far=True)
    rim = [[x, y] for y in range(h) for x in range(w) if (x in (0, w - 1) or y in (0, h - 1)) and dist[y * w + x] > 0]
    if not rim:
        far = max(dist)
        rim = [[i % w, i // w] for i, d in enumerate(dist) if d > 0 and d >= 0.85 * far]
    return list(rim[rng.next() % len(rim)]) if rim else None


def _beasts(state, kind) -> list:
    return [b for _, b in sorted((state.get("beasts") or {}).items()) if b["kind"] == kind]


def _seed_sheep(state, rules, rng):
    """The wild sheep of a land: a flock or two on meadows a good way from the town's middle."""
    rule = rules.get("flocks")
    if not rule:
        return
    w, h = state["size"]
    _, _, steps = _land(state, rules)
    meadow, (lo, hi) = rules["terrain"]["meadow"]["char"], rule["near"]
    held = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values()}
    spots = [(x, y) for y in range(2, h - 2) for x in range(2, w - 2) if state["rows"][y][x] == meadow and lo <= steps[y * w + x] <= hi
             and f"{x},{y}" not in state["nodes"] and (x, y) not in held]
    beasts = state.setdefault("beasts", {})
    n = max([int(k[1:]) for k in beasts if k.startswith("s")] or [0])
    for _ in range(rule["flocks"]):
        if not spots:
            break
        ax, ay = spots[rng.next() % len(spots)]
        spots = [q for q in spots if abs(q[0] - ax) + abs(q[1] - ay) > 14]       # the next flock grazes somewhere else
        for i in range(rng.randint(*rule["sheep"])):
            n += 1
            x, y = ax + (i % 3) - 1, ay + i // 3
            if state["rows"][y][x] != meadow or steps[y * w + x] < 0:          # (not in the water, nor among the trees)
                x, y = ax, ay
            beasts[f"s{n}"] = {"id": f"s{n}", "kind": "sheep", "pos": [x, y], "flock": [ax, ay], "pen": "", "wool": 0}


# -- the land's secrets: places to find, looking around, and outposts ---------------------------------------------------
def compass(a, b) -> str:
    """Which way `b` lies from `a` as the picture shows the land (north is up): "north-east", "south", …; "" when it
    is right there."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    ew, ns = dx - dy, dx + dy          # to the right in the picture, and down it
    if abs(ew) + abs(ns) < 4:
        return ""
    north = "" if abs(ns) * 5 < abs(ew) * 2 else "south" if ns > 0 else "north"
    east = "" if abs(ew) * 5 < abs(ns) * 2 else "east" if ew > 0 else "west"
    return north + ("-" if north and east else "") + east


def _blocks(state, rules) -> list:
    """The land in parts of so many tiles a side (rules["marks"]["block"]), for looking around: [(bx, by, [x, y])],
    where [x, y] is the tile of that part nearest its middle that can be walked to from the town (over its bridges).
    A part nobody can walk to is left out."""
    n = rules["marks"]["block"]
    w, h = state["size"]
    _, _, steps = _land(state, rules)
    key = ("blocks", n, _memo["land"][0])
    hit = _memo.get("blocks")
    if hit and hit[0] == key:
        return hit[1]
    out = []
    for by in range(0, h, n):
        for bx in range(0, w, n):
            mx, my = min(w - 1, bx + n // 2), min(h - 1, by + n // 2)
            best = min(((abs(x - mx) + abs(y - my), y, x) for y in range(by, min(h, by + n)) for x in range(bx, min(w, bx + n)) if steps[y * w + x] >= 0), default=None)
            if best:
                out.append((bx // n, by // n, [best[2], best[1]]))
    _memo["blocks"] = (key, out)
    return out


def looked(state, rules) -> tuple:
    """How much of the land the town has looked around in: (parts seen, parts there are to walk to)."""
    seen = state.get("seen") or {}
    blocks = _blocks(state, rules)
    return sum(1 for bx, by, _ in blocks if f"{bx},{by}" in seen), len(blocks)


def _unseen(state, rules, pos):
    """The nearest part of the land in which nobody has looked around yet: the tile to walk to, or None."""
    seen = state.get("seen") or {}
    best = min(((abs(s[0] - pos[0]) + abs(s[1] - pos[1]), by, bx, s) for bx, by, s in _blocks(state, rules) if f"{bx},{by}" not in seen), default=None)
    return list(best[3]) if best else None


def _seed_marks(state, rules, rng):
    """The land's secrets (rules["marks"]): one place of each kind where the ground is right for it, a good way from
    the town's middle and from each other, on land the town can walk to. Nobody knows of them until someone comes
    by. And what the town has looked at so far: the land round its middle."""
    rule = rules.get("marks")
    if not rule:
        return
    w, h = state["size"]
    rows, nodes = state["rows"], state["nodes"]
    T = {name: t["char"] for name, t in rules["terrain"].items()}
    _, _, steps = _land(state, rules)
    lo, hi = rule["near"]
    n = rule["block"]
    cx, cy = state["center"]
    seen = state.setdefault("seen", {})
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            seen.setdefault(f"{cx // n + dx},{cy // n + dy}", state["tick"])
    held = [b["pos"] for b in state["buildings"].values()]
    around = lambda x, y, r: [rows[b][a] for b in range(max(0, y - r), min(h, y + r + 1)) for a in range(max(0, x - r), min(w, x + r + 1))]
    only = lambda x, y, r, chars: all(c in chars for c in around(x, y, r))
    open_, wood, rock, water = (T["meadow"], T["soil"]), (T["forest"],), (T["rock"],), T["water"]
    fits = {       # the ground each kind wants, and what it makes do with where the land has no such place
        "spring": (lambda x, y: rows[y][x] == rock[0] and water in around(x, y, 2), lambda x, y: rows[y][x] == rock[0] and water in around(x, y, 4), lambda x, y: rows[y][x] == rock[0]),
        "stones": (lambda x, y: rows[y][x] == open_[0] and only(x, y, 2, open_), lambda x, y: rows[y][x] == open_[0] and only(x, y, 1, open_)),
        "greattree": (lambda x, y: rows[y][x] == wood[0] and only(x, y, 2, wood), lambda x, y: rows[y][x] == wood[0] and only(x, y, 1, wood)),
        "beetree": (lambda x, y: rows[y][x] == wood[0] and open_[0] in around(x, y, 1) and water not in around(x, y, 1), lambda x, y: rows[y][x] == wood[0] and open_[0] in around(x, y, 2)),
        "crag": (lambda x, y: rows[y][x] == rock[0] and only(x, y, 1, rock), lambda x, y: rows[y][x] == rock[0]),
    }
    marks = state.setdefault("marks", {})
    for kind in rule["kinds"]:
        if kind not in fits or any(m["kind"] == kind for m in marks.values()):
            continue
        roll = rng.next()              # drawn for every kind, so that a land without rock still has its other places where they would be
        for fit in fits[kind]:
            free = [(x, y) for y in range(3, h - 3) for x in range(3, w - 3) if steps[y * w + x] >= lo and f"{x},{y}" not in nodes and f"{x // n},{y // n}" not in seen and fit(x, y)
                    and all(abs(x - m["pos"][0]) + abs(y - m["pos"][1]) >= rule["apart"] for m in marks.values()) and all(abs(x - p[0]) + abs(y - p[1]) >= 5 for p in held)]
            near = [s for s in free if (steps[s[1] * w + s[0]] >= (lo + hi) // 2 if kind == "crag" else steps[s[1] * w + s[0]] <= hi)]       # (the crag stands far out, the others within a morning's walk)
            spots = near or free
            if spots:
                x, y = spots[roll % len(spots)]
                mid = f"m{len(marks) + 1}"
                marks[mid] = {"id": mid, "kind": kind, "pos": [x, y]}
                break


def found_places(state, kind=None) -> list:
    """The places the town knows of, in the order they were found."""
    return sorted((m for m in (state.get("marks") or {}).values() if m.get("found") and (kind is None or m["kind"] == kind)), key=lambda m: (m["found"]["t"], int(m["id"][1:])))


def place_rule(rules, kind) -> dict:
    """What a place on the land of this kind is: one of the five of engine 19 (rules["marks"]), or of the four a land
    of its own has since engine 32 (rules["places"]: the ruins, the waterfall, the cave, the lily pond)."""
    return rules["marks"]["kinds"].get(kind) or ((rules.get("places") or {}).get("kinds") or {}).get(kind) or {}


def mark_name(rules, m, a=False) -> str:
    """A place in words: "the hot spring" ("a hot spring" with `a`), or by the name its finder gave it: "Steamwater, the hot spring"."""
    k = place_rule(rules, m["kind"])
    return f"{m['name']}, the {k['word']}" if m.get("name") else (k["a"] if a else f"the {k['word']}")


def _find(state, rules, bot, mark, events, how=""):
    """Someone has come upon one of the land's secrets: from now on the town knows of it."""
    t, w = state["tick"], state["size"][0]
    rule = place_rule(rules, mark["kind"])
    mark["found"] = {"by": bot["id"], "t": t}
    key = f"{mark['pos'][0]},{mark['pos'][1]}"
    if rule.get("node") in rules["nodes"] and key not in state["nodes"]:       # a bee tree has honey, an old ring loose stones: something to fetch there from now on
        state["nodes"][key] = {"kind": rule["node"], "stock": rules["nodes"][rule["node"]]["stock"], "back": 0}
    if mark["kind"] in places.KINDS:   # (more places, engine 32) what there is to fetch round it: stone, fish, ore, reeds
        places.found(state, rules, mark)
    state["nodes_v"] += 1              # (the page asks for the land anew: the place is on it now)
    _count(state, rules, bot, "discovered")
    _feel(bot, "delighted", t, 240, f"{rule['a']} nobody knew of")
    events.append(dict({"t": t, "k": "discovered", "bot": bot["id"], "mark": mark["id"], "kind": mark["kind"], "pos": list(mark["pos"]), "way": compass(state["center"], mark["pos"]),
                        "far": _land(state, rules)[2][mark["pos"][1] * w + mark["pos"][0]]}, **({"how": how} if how else {})))


def _look(state, rules, bot, events, far=0, how=""):
    """Whoever comes close to a place nobody knows of finds it (`far`: looking around with care, one sees further)."""
    r = max(far, rules["marks"]["find"])
    for mid in sorted(state.get("marks") or {}, key=lambda k: int(k[1:])):
        m = state["marks"][mid]
        if not m.get("found") and max(abs(m["pos"][0] - bot["pos"][0]), abs(m["pos"][1] - bot["pos"][1])) <= r:
            _find(state, rules, bot, m, events, how)


def outposts(state, rules) -> list:
    """The outposts that stand: [(where, the kind of thing on the land each is for)]."""
    if not since(rules, "outposts", state["tick"]):
        return []
    return [(b["pos"], rules["buildings"][b["kind"]]["outpost"]) for b in (state["buildings"][k] for k in sorted(state["buildings"])) if b["done"] and (rules["buildings"].get(b["kind"]) or {}).get("outpost")]


def _outpost_site(state, rules, kind, taken, near):
    """Where an outpost would stand: out at what it is for (a jetty on a shore where fish stand, a lodge among trees,
    a quarry among boulders), a good way from the town's middle, on a tile nothing stands or grows on. The place with
    the most of it around wins, and of two alike the nearer one."""
    rule, what = since(rules, "outposts", state["tick"]), rules["buildings"][kind]["outpost"]
    if not rule:
        return None
    w, h = state["size"]
    rows, nodes = state["rows"], state["nodes"]
    key = ("outpost", kind, _land(state, rules) and _memo["land"][0], len(nodes), tuple(sorted(taken)), len(state.get("marks") or {}))
    hit = _memo.get("outpost:" + kind)
    if hit and hit[0] == key:
        return hit[1]
    water = rules["terrain"]["water"]["char"]
    steps, r = _land(state, rules)[2], rule["within"]
    sums = [[0] * (w + 1) for _ in range(h + 1)]           # how many of it stand in any square of the land, from sums over its corners
    for y in range(h):
        row, above, line = sums[y + 1], sums[y], 0
        for x in range(w):
            n = nodes.get(f"{x},{y}")
            line += 1 if n and n["kind"] == what else 0
            row[x + 1] = above[x + 1] + line
    marks = {(m["pos"][0] + dx, m["pos"][1] + dy) for m in (state.get("marks") or {}).values() for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    fits = []
    for y in range(2, h - 2):
        for x in range(2, w - 2):
            d = steps[y * w + x]
            if not rule["from"] <= d <= rule["to"] or rows[y][x] == water or (x, y) in taken or (x, y) in near or (x, y) in marks or f"{x},{y}" in nodes:
                continue
            if what == "fish" and not any(rows[y + dy][x + dx] == water for dx, dy in SIDES):
                continue                   # a jetty stands on the shore
            x0, x1, y0, y1 = max(0, x - r), min(w, x + r + 1), max(0, y - r), min(h, y + r + 1)
            n = sums[y1][x1] - sums[y0][x1] - sums[y1][x0] + sums[y0][x0]
            if n >= rule["least"] and not _narrow(state, rules, x, y):
                fits.append((-n, d, y, x))
    # Nobody walks through a building, and out on the land one tile can be all that joins two parts of it (the end of
    # a bridge, a neck of rock between two lakes): the best place that cuts no ground off. (A jetty at the far end of
    # the bridge once shut two on their island, where they starved: stand-in towns, forty-five days.)
    walk = _ground(state, rules)
    for b in state["buildings"].values():
        if b["kind"] not in OPEN:
            walk[b["pos"][1] * w + b["pos"][0]] = False
    walk[state["center"][1] * w + state["center"][0]] = True
    site = next(([x, y] for _, _, y, x in sorted(fits)[:40] if not _cut_off(state, walk, {y * w + x})), None)
    _memo["outpost:" + kind] = (key, site)
    return site


def _pen_room(state, rules, pen, herd=False) -> int:
    """How many more sheep a pen holds. `herd`: how many more a herder brings home to it: a few places are left free
    (flocks.spare), for the lambs of spring. (Herded full, a pen never had a lamb: in six towns of forty-five days, none.)"""
    room = rules["buildings"]["pen"]["holds"] - sum(1 for q in _beasts(state, "sheep") if q.get("pen") == pen["id"])
    return max(0, room - (rules.get("flocks") or {}).get("spare", 0)) if herd else room


def wolves_about(state) -> bool:
    """Is a pack about right now?"""
    return any(b["kind"] == "wolf" for b in (state.get("beasts") or {}).values())


def sleeps_on(state, rules, bot) -> bool:
    """Does a sleeper sleep on, rested or not? At night, until morning (rules: sleep.through), and whoever is no early
    riser a little past dawn (sleep.late minutes at the most). Not under an open sky when rain, snow or bitter cold
    come down: that one wakes as its strength allows, as everyone did before. (Hunger wakes, and so does the howling
    of wolves. Without this, a sleeper was rested after half an hour and asked what to do next all night long: in a
    town on a Tiiny, 373 of 1,741 choices in seven days were “sleep”, chosen again.)"""
    rule = since(rules, "sleep", state["tick"])
    if not rule or not rule.get("through"):
        return False
    now = clock(state, rules)
    late = int(rule.get("late", 0) * (1.0 - bot["traits"].get("hardworking", 0.5)))
    if not (now["night"] or rules["night"][1] <= now["minute"] < rules["night"][1] + late):
        return False
    if any(b["done"] and b["kind"] in ROOFS and b["pos"] == bot["pos"] for b in state["buildings"].values()):
        return True
    sky = weather(state, rules)
    return sky["sky"] not in ("rain", "storm", "snow") and not sky["cold"]


def all_asleep(state, rules) -> bool:
    """Is it night, with every inhabitant asleep and nothing astir: no pack about, no gathering called, no guest on the
    road? Nothing in such a night wants to be seen or decided (whoever turns the world may let it pass quickly)."""
    if not state["bots"] or not clock(state, rules)["night"] or state.get("assembly") or wolves_about(state):
        return False
    if any(g["task"] and g["task"].get("path") for g in (state.get("guests") or {}).values()):
        return False
    return all(b["task"] and b["task"]["kind"] == "rest" and not b["task"]["path"] for b in state["bots"].values())


def scene(state, rules) -> bool:
    """Is there something to hear or to fear just now: a gathering that has opened, or a hungry wolf close to someone
    who is up, to the sheep or to a store? (Whoever lets the town choose its own speed sees these unhurried.)"""
    meet = state.get("assembly")
    if meet and meet.get("open"):
        return True
    hungry = [q["pos"] for q in _beasts(state, "wolf") if not q.get("full")]
    if not hungry:
        return False
    near = (rules.get("wolves") or {}).get("sight", 6) + 2
    marks = [b["pos"] for b in state["bots"].values() if not (b["task"] and b["task"]["kind"] == "rest")]
    marks += [q["pos"] for q in _beasts(state, "sheep")] + [s["pos"] for s in _stores(state)]
    return any(abs(w[0] - m[0]) + abs(w[1] - m[1]) <= near for w in hungry for m in marks)


def _wolves(state, rules, events, rng, storm):
    """Winter nights: a pack may come out of the dark, from the edge of the land. They go for whoever is alone
    outdoors (no roof, nobody near, far from the fire), for sheep, and for a store that no closed wall guards; a
    fire and a closed wall they keep away from. Whoever sees one runs for home. When someone keeps watch at a tower
    they turn back; and at dawn, or when they have had what they came for, they go where they came from."""
    rule, t = since(rules, "wolves", state["tick"]), state["tick"]
    kind = (rule or {}).get("kind")
    if not rule or kind not in rule["chance"]:
        return
    now = clock(state, rules)
    pack = _beasts(state, "wolf")
    if not pack:
        ahead = since(rules, "marks", t)       # (since the land has a crag: a pack that comes at nightfall is in the hills from noon on, and can be seen from up there)
        if ahead and now["season"] == "winter" and now["minute"] == rules["day"] // 2 and state["bots"]:
            state["wolves_due"] = {"day": now["day"], "come": rng.random() < rule["chance"][kind]}
        due = state.get("wolves_due") if ahead else None
        today = bool(due) and due.get("day") == now["day"]
        if now["season"] == "winter" and now["minute"] == rules["night"][0] and not storm and state["bots"] and (due["come"] if today else rng.random() < rule["chance"][kind]):
            den = _edge(state, rules, rng)
            if den:
                n = rng.randint(*rule["pack"][kind])
                beasts = state.setdefault("beasts", {})
                for i in range(n):         # one after the other out of the dark
                    beasts[f"w{i + 1}"] = {"id": f"w{i + 1}", "kind": "wolf", "pos": list(den), "den": list(den), "full": False, "path": [], "wait": 4 * i}
                ready = ((today and bool(due.get("seen"))) or bool(law(state, rules, "nightwatch")) or bool(in_office(state, rules, "captain"))) and any(b["task"] and b["task"]["kind"] == "watch" and not b["task"]["path"] for b in state["bots"].values())
                events.append(dict({"t": t, "k": "wolves", "what": "came", "n": n, "pos": list(den)}, **({"ready": True} if ready else {})))
                for b in state["bots"].values() if not ready else ():       # they are heard before they are seen: whoever slept is awake, and chooses anew (most turn over; someone may go to the tower)
                    if b["task"] and b["task"]["kind"] == "rest" and not b["task"].get("reflex"):      # (a town that saw them coming and has someone at the tower sleeps on)
                        b["task"] = None
        if now["minute"] == rules["night"][0]:
            state.pop("wolves_due", None)
        return
    beasts, w = state["beasts"], state["size"][0]
    inside = lambda p: behind_wall(state, p, edge=True)      # behind a closed wall: its gates are shut at night
    fires = sorted(b["pos"] for b in state["buildings"].values() if b["kind"] == "meeting_place" and b["done"]) + ([state["assembly"]["pos"]] if state.get("assembly") else [])
    lit = lambda p: any(abs(p[0] - f[0]) + abs(p[1] - f[1]) <= rule["fire"] for f in fires)
    roofs = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["done"] and b["kind"] in ROOFS}
    people = [state["bots"][k] for k in sorted(state["bots"])]
    dogs = since(rules, "dog", t)
    alone = lambda bot: (bot["pos"][0], bot["pos"][1]) not in roofs and not inside(bot["pos"]) and not lit(bot["pos"]) and \
        not any(o is not bot and abs(o["pos"][0] - bot["pos"][0]) + abs(o["pos"][1] - bot["pos"][1]) <= 2 for o in people) and not (dogs and _dog_near(state, rules, bot))
    for q in _beasts(state, "dog") if dogs else ():       # a dog barks when a wolf comes within its sight: its owner is awake at once, and the wolf stops short
        near = [w_ for w_ in pack if not w_["full"] and abs(w_["pos"][0] - q["pos"][0]) + abs(w_["pos"][1] - q["pos"][1]) <= dogs["sight"]]
        if near and q.get("barked") != now["day"]:
            q["barked"] = now["day"]
            owner = state["bots"].get(q.get("owner"))
            if owner and owner["task"] and owner["task"]["kind"] == "rest" and not owner["task"].get("reflex"):
                owner["task"] = None
            for w_ in near:
                w_["wait"] = max(w_["wait"], 8)
            events.append({"t": t, "k": "dog", "what": "barked", "dog": q["id"], "name": q.get("name", ""), "bot": q.get("owner", ""), "pos": list(q["pos"])})
    watcher = next((b for b in people if b["task"] and b["task"]["kind"] == "watch" and not b["task"]["path"]), None)
    hungry = [q for q in pack if not q["full"]]
    if hungry and (watcher or not now["night"] or now["season"] != "winter"):
        for q in hungry:           # someone keeps watch at a tower, or day is breaking: they turn back
            q["full"], q["path"] = True, []
        if watcher:
            events.append({"t": t, "k": "wolves", "what": "turned", "bot": watcher["id"], "n": len(hungry), "pos": list(hungry[0]["pos"])})
            _count(state, rules, watcher, "watched")
    for wolf in pack:
        if wolf["id"] not in beasts:
            continue
        if wolf["wait"] > 0:
            wolf["wait"] -= 1
            continue
        if wolf["full"]:
            goal = wolf["den"]
            if wolf["pos"] == goal:
                del beasts[wolf["id"]]
                continue
        else:
            near = lambda p: abs(p[0] - wolf["pos"][0]) + abs(p[1] - wolf["pos"][1])
            prey = sorted((near(b["pos"]), b["id"]) for b in people if near(b["pos"]) <= rule["sight"] and alone(b))
            sheep = sorted((near(q["pos"]), q["id"]) for q in _beasts(state, "sheep") if near(q["pos"]) <= rule["sight"] and not inside(q["pos"]) and not lit(q["pos"]))
            stores = sorted((near(b["pos"]), b["id"]) for b in _stores(state) if b["goods"].get("food", 0) > 0 and not inside(b["pos"]) and not lit(b["pos"]))
            if prey and prey[0][0] <= 1:                         # it has reached someone who is alone: a bite, and it has had enough
                bot = state["bots"][prey[0][1]]
                bot["health"] = round(max(min(bot["health"], rule["floor"]), bot["health"] - rule["wound"]), 3)      # (nobody dies of a wolf alone)
                _feel(bot, "shaken", t, rules["day"] // 2)
                events.append({"t": t, "k": "bitten", "bot": bot["id"], "pos": list(bot["pos"])})
                wolf["full"] = True
            elif sheep and sheep[0][0] <= 1:                     # a sheep is enough for the whole pack
                gone = beasts.pop(sheep[0][1])
                events.append({"t": t, "k": "taken", "what": "sheep", "pos": list(gone["pos"]), "pen": gone.get("pen", "")})
                for q in _beasts(state, "wolf"):
                    q["full"], q["path"] = True, []
            elif stores and stores[0][0] <= 1:
                store = state["buildings"][stores[0][1]]
                n = min(rule["steal"], store["goods"].get("food", 0))
                store["goods"]["food"] -= n
                events.append({"t": t, "k": "raid", "building": store["id"], "food": n, "pos": list(store["pos"])})
                wolf["full"] = True
            if wolf["full"]:
                wolf["path"], wolf["wait"] = [], 3
                continue
            goal = state["bots"][prey[0][1]]["pos"] if prey else beasts[sheep[0][1]]["pos"] if sheep else state["buildings"][stores[0][1]]["pos"] if stores else state["center"]
        if not wolf["path"] or abs(wolf.get("goal", goal)[0] - goal[0]) + abs(wolf.get("goal", goal)[1] - goal[1]) > 2:
            wolf["path"], wolf["goal"] = _towards(state, rules, wolf["pos"], list(goal))[:8], list(goal)
            if not wolf["path"]:
                if wolf["full"]:   # no way back to where it came from: it slinks off all the same
                    del beasts[wolf["id"]]
                else:
                    wolf["wait"] = 6
                continue
        nxt = wolf["path"][0]
        if not wolf["full"] and (inside(nxt) or lit(nxt)):      # a closed gate, the light of a fire: not that way. It waits there, in the dark
            wolf["path"], wolf["wait"] = [], 8
            continue
        wolf["pos"] = wolf["path"].pop(0)
        wolf["wait"] = rule["pace"] - 1
    if not wolves_about(state):
        events.append({"t": t, "k": "wolves", "what": "gone"})
        for bot in people:         # and whoever kept watch can go to bed
            if bot["task"] and bot["task"]["kind"] == "watch":
                bot["task"]["left"] = min(bot["task"]["left"], 3)
        return
    for bot in people:             # whoever sees one runs for home (with no roof of its own to run to: for the nearest roof, or the fire)
        task = bot["task"]
        if (task and task["kind"] in ("flee", "watch")) or (bot["pos"][0], bot["pos"][1]) in roofs or inside(bot["pos"]) or lit(bot["pos"]):
            continue
        if any(abs(q["pos"][0] - bot["pos"][0]) + abs(q["pos"][1] - bot["pos"][1]) <= rule["fear"] and not q["full"] for q in _beasts(state, "wolf")):
            home = state["buildings"].get(bot["home"]) if bot["home"] else None
            dist, prev = reach(state, rules, bot["pos"])
            spot = home["pos"] if home and dist[home["pos"][1] * w + home["pos"][0]] >= 0 else _nearest(state, dist, [list(q) for q in sorted(roofs)] + [list(f) for f in fires])[0]
            if spot:
                bot["task"] = {"kind": "flee", "arg": "", "path": _way(state, prev, spot), "left": 40, "wait": 0, "reflex": True}
                bot["pause"] = 0
                _feel(bot, "afraid", t, 120)
                events.append({"t": t, "k": "fled", "bot": bot["id"], "pos": list(bot["pos"])})


def _sheep(state, rules, events, rng):
    """Sheep graze where they are; whoever is herding has its flock at its heels; on the first day of spring there are lambs in the pens."""
    rule, t = since(rules, "flocks", state["tick"]), state["tick"]
    flock = _beasts(state, "sheep") if rule and state.get("beasts") else []
    if not flock:
        return
    w, h = state["size"]
    water = rules["terrain"]["water"]["char"]
    for q in flock:
        if q.get("with"):
            lead = state["bots"].get(q["with"])
            if lead and lead["task"] and lead["task"]["kind"] == "herd":         # being herded: at the herder's heels
                q["pos"] = list(lead["pos"])
                continue
            q.pop("with")                                      # its herder was called away: it grazes where it was left
            q["flock"] = list(q["pos"])
        if not q.get("pen") and t % 30 == int(q["id"][1:]) % 30:   # a step now and then, never far from where the flock grazes
            r = _noise(state["seed"], int(q["id"][1:]) + 7, t // 30)
            dx, dy = ((1, 0), (-1, 0), (0, 1), (0, -1), (0, 0))[int(r * 5) % 5]
            x, y = q["pos"][0] + dx, q["pos"][1] + dy
            ax, ay = q["flock"]
            if 0 <= x < w and 0 <= y < h and state["rows"][y][x] != water and abs(x - ax) + abs(y - ay) <= rule["graze"] and not building_at(state, x, y):
                q["pos"] = [x, y]
    now = clock(state, rules)
    if now["minute"] == 0 and now["season"] == "spring" and now["day"] % rules["season_days"] == 0 and now["day"] > 0:
        for pen in sorted((b for b in state["buildings"].values() if b["kind"] == "pen" and b["done"]), key=lambda b: b["id"]):
            here = [q for q in _beasts(state, "sheep") if q.get("pen") == pen["id"]]
            born = min(len(here) // 2, _pen_room(state, rules, pen))
            for _ in range(born):
                n = 1 + max([int(k[1:]) for k in state["beasts"] if k.startswith("s")] or [0])
                state["beasts"][f"s{n}"] = {"id": f"s{n}", "kind": "sheep", "pos": list(pen["pos"]), "flock": list(pen["pos"]), "pen": pen["id"],
                                            "wool": t + rule["wool_days"] * rules["day"], "lamb": t}
            if born:
                events.append({"t": t, "k": "lambs", "n": born, "building": pen["id"], "pos": list(pen["pos"])})


# -- whoever comes from elsewhere: the trader, and strangers who ask to stay -------------------------------------------------
def anyone(state, bid):
    """An inhabitant by its id, or a guest who is in the town just now; None."""
    return state["bots"].get(bid) or (state.get("guests") or {}).get(bid)


GUEST_IS = {"bard": "a wandering bard, who sings of the towns {he} passes through and will sing here by the fire tonight",
            "peddler": "a peddler with a cart of wares from far away", "traveller": "one of a family of travellers who have come to ask whether they may stay"}


def guest_is(g) -> str:
    """What a guest is to the town, in words."""
    if g["guest"] in GUEST_IS:         # (something happens every day: guests of the storyteller's)
        return botlib.fill(GUEST_IS[g["guest"]], g)
    return "a trader who is passing through and knows what goes on elsewhere" if g["guest"] == "trader" else botlib.fill("a stranger who has come to ask whether {he} may stay", g)


def news_of(g) -> str:
    """What a trader tells whoever comes to talk next: each one hears something else, while there is anything left."""
    news = g.get("news") or []
    return news[len(g.get("told") or []) % len(news)] if news else ""


def past_of(state, rules, g) -> str:
    """Where a stranger comes from and what it can do, in a sentence or two ("" for someone the world knows nothing of)."""
    skill = g.get("skill") or {}
    work = max(sorted(skill), key=lambda k: skill[k]) if skill else ""
    trade = ((rules.get("skills") or {}).get("trades") or {}).get(work)
    said = botlib.fill(g["past"], g) if g.get("past") else ""
    out = said[:1].upper() + said[1:] + "." if said else ""
    if trade:
        word = level(rules, g, work)[1]
        out += f" {botlib.pro(g)['He']} is a {word + ' ' if word else ''}{trade}."
    return out.strip()


def _arrive(state, rules, rng, kind, goal, until):
    """Someone comes from the edge of the land: like an inhabitant to look at and to talk to, but no part of the town.
    The trader is the same one every time; a stranger has a past, and a trade it is practised in."""
    away = state.setdefault("away", {})
    back = next((k for k in sorted(away) if away[k].get("guest") == kind and away[k].get("traits")), None) if kind == "trader" else None
    den = (list(away[back]["den"]) if back else None) or _edge(state, rules, rng)
    if not den:
        return None
    if back:                       # the trader, back along the way it knows
        g = away.pop(back)
    else:
        gid = f"b{state['next']}"
        state["next"] += 1
        taken = set(names(state).values())
        days = rng.randint(rules["life"]["adult_days"] + 20, rules["life"]["old_days"] - 60)
        g = botlib.new_bot(rng, gid, botlib.new_name(rng, taken), list(den), state["tick"] - days * rules["day"], food=3, others=state["bots"].values(), sex=botlib.SEXES[rng.next() % 2])
        g.update(guest=kind, den=list(den), told=[])
        g["byname"] = botlib.byname(g, {botlib.byname(o) for o in state["bots"].values()})
        if kind == "stranger":
            trades_ = sorted((rules.get("skills") or {}).get("trades") or {})
            g["past"] = botlib.PASTS[rng.next() % len(botlib.PASTS)]
            if trades_:
                g["skill"] = {trades_[rng.next() % len(trades_)]: rng.randint(40, 130)}
    if kind == "trader":           # news from elsewhere: two things it hasn't told here before
        had = set(g.get("known") or [])
        fresh = [i for i in range(len(botlib.NEWS)) if i not in had] or list(range(len(botlib.NEWS)))
        picks = []
        for _ in range(min(2, len(fresh))):
            picks.append(fresh.pop(rng.next() % len(fresh)))
        g.update(news=[botlib.NEWS[i] for i in picks], known=sorted(had | set(picks)), told=[], visits=g.get("visits", 0) + 1)
        g.pop("swap", None)
    g.update(pos=list(den), until=until, goal_pos=list(goal), here=False, said=None, pause=0, feel=None,
             task={"kind": "visit", "arg": "", "path": _towards(state, rules, den, list(goal)), "left": 0, "wait": 0})
    g.pop("leaving", None)
    state.setdefault("guests", {})[g["id"]] = g
    return g


def _depart(state, g):
    """A guest has left the land: the town remembers who it was (and the trader will be back)."""
    state["guests"].pop(g["id"], None)
    keep = dict(g, task=None, said=None) if g["guest"] == "trader" else {k: g[k] for k in ("id", "name", "guest", "hue", "shape", "look") if k in g}
    if g.get("sex"):
        keep["sex"] = g["sex"]
    keep["left"] = state["tick"]
    state.setdefault("away", {})[g["id"]] = keep


def _guests(state, rules, events, rng, storm):
    """The trader comes along the same way every few days, swaps what the town has too much of for what it lacks,
    tells what goes on elsewhere, and goes on. Now and then a stranger comes and waits by the fire, to ask the
    assembly whether to stay."""
    t, now = state["tick"], clock(state, rules)
    trade, strange = since(rules, "trader", t), since(rules, "strangers", t)
    if not trade and not strange:
        return
    guests = state.get("guests") or {}
    came, today, late = state.get("came") or {}, now["day"], (rules.get("assembly") or {}).get("at", 1020) + 60       # (whoever can't come at its hour, in a storm or while another guest is there, comes later that day)
    light = work_done(state, rules, "lighthouse") or {}          # (a lighthouse brings them more often)
    every = lambda rule, kind: light.get("trader_every" if kind == "trader" else "strangers_every") or rule["every"]
    due = lambda rule, kind: bool(rule) and rule["at"] <= now["minute"] < late and today % every(rule, kind) == every(rule, kind) - 1 and came.get(kind) != today
    if not guests and state["bots"] and not storm and not now["night"] and not wolves_about(state) and age(state, rules) >= 1 and (due(trade, "trader") or due(strange, "stranger")):
        w, h = state["size"]
        store = next(iter(_stores(state)), None)
        place = next((b for b in (state["buildings"][k] for k in sorted(state["buildings"])) if b["kind"] == "meeting_place" and b["done"]), None)

        def beside(pos):           # a free place to stand, next to it
            dist, _ = reach(state, rules, state["center"])
            return _nearest(state, dist, [[pos[0] + dx, pos[1] + dy] for dx, dy in SIDES if 0 <= pos[0] + dx < w and 0 <= pos[1] + dy < h and not building_at(state, pos[0] + dx, pos[1] + dy)])[0]
        if due(trade, "trader") and store:
            g = _arrive(state, rules, rng, "trader", beside(store["pos"]) or state["center"], t + 10 ** 6)
            state["came"] = dict(came, trader=today)
            if g:
                dogs = since(rules, "dog", t)
                with_dog = bool(dogs) and g.get("visits", 1) >= dogs["visit"] and not _beasts(state, "dog")       # on a later visit a dog runs beside the trader: it may take to someone here
                if with_dog:
                    state.setdefault("beasts", {})["d1"] = {"id": "d1", "kind": "dog", "pos": list(g["pos"]), "with": g["id"], "owner": "", "name": ""}
                events.append(dict({"t": t, "k": "guest", "what": "came", "kind": "trader", "bot": g["id"], "name": g["name"], "sex": g.get("sex", ""), "again": g.get("visits", 1) > 1, "pos": list(g["pos"])},
                                   **({"dog": True} if with_dog else {})))
        elif due(strange, "stranger") and len(state["bots"]) < town_most(state, rules) \
                and any(b["kind"] == "shelter" and b["done"] and _free_bed(state, rules, b["id"]) for b in state["buildings"].values()):
            g = _arrive(state, rules, rng, "stranger", beside((place or {"pos": state["center"]})["pos"]) or state["center"], t + strange["days"] * rules["day"])
            state["came"] = dict(came, stranger=today)
            if g:
                events.append({"t": t, "k": "guest", "what": "came", "kind": "stranger", "bot": g["id"], "name": g["name"], "sex": g.get("sex", ""), "pos": list(g["pos"])})
    cost = taken = None
    for gid in sorted(state.get("guests") or {}):
        g = state["guests"][gid]
        task = g["task"]
        if g["said"] and t - g["said"][0] > (g["said"][3] + 2 if len(g["said"]) > 3 else 40):
            g["said"] = None
        if g.get("pause", 0) > 0:      # someone is talking with it
            g["pause"] -= 1
            continue
        if task["path"]:               # on its way, as an inhabitant walks: slow ground takes longer, and where it walks a trail wears in
            if task["wait"] <= 0:
                cost = cost or _costs(state, rules)
                task["wait"] = cost[task["path"][0][1] * state["size"][0] + task["path"][0][0]] or 1
            task["wait"] -= 1
            if task["wait"] <= 0:
                g["pos"] = task["path"].pop(0)
                if taken is None:
                    taken = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["kind"] != "bridge"}
                _tread(state, rules, g["pos"], taken)
            continue
        if g.get("leaving"):
            if g["pos"] != g["den"]:
                task["path"] = _guest_way(state, rules, g["pos"], g["den"])
            if g["pos"] == g["den"] or not task["path"]:
                _depart(state, g)
                events.append({"t": t, "k": "guest", "what": "left", "kind": g["guest"], "bot": gid, "name": g["name"]})
            continue
        if not g["here"]:
            if g["pos"] != g["goal_pos"]:
                task["path"] = _guest_way(state, rules, g["pos"], g["goal_pos"])
                if task["path"]:
                    continue
            g["here"] = True
            if g["guest"] == "trader":     # at the store: what the town has too much of, for what it lacks
                g["until"] = t + trade["stay"]
                swap = _swap(state, rules, trade)
                if swap:
                    g["swap"] = swap
                    events.append(dict({"t": t, "k": "trade", "bot": gid, "name": g["name"], "pos": list(g["pos"])}, **swap))
        elif t >= g["until"] and (state.get("assembly") or {}).get("stranger") != gid and (t >= g["until"] + 120 or not any(
                b["task"] and b["task"]["kind"] == "talk" and b["task"]["arg"] == gid for b in state["bots"].values())):
            g["leaving"] = True            # (it waits for whoever is on the way over for a word, but not for ever)
            if g["guest"] == "stranger":   # nobody answered it: it walks on
                events.append({"t": t, "k": "turned", "bot": gid, "name": g["name"], "sex": g.get("sex", ""), "yes": 0, "no": 0, "for": [], "against": [], "unasked": True, "pos": list(g["pos"])})


def _guest_way(state, rules, start, goal) -> list:
    """The way a guest walks on from here. Where the storyteller is (a world of 8.2): the whole way, however far, so
    that nobody who has a long way to go is caught between two stretches that each end nearer the other (a bard was,
    on day 8 of a test town, for days). A world from before walks as it always did, stretch by stretch."""
    if tales.part(state, rules):
        dist, prev = reach(state, rules, start, far=True)
        if dist[goal[1] * state["size"][0] + goal[0]] >= 0:
            return _way(state, prev, goal)
    return _towards(state, rules, start, goal)


def _swap(state, rules, rule):
    """The trader's bargain with the town's store: a good measure of whatever its yard holds most of beyond what the
    town keeps, for a smaller one of something it has use for and hasn't got (or food, when the store is low).
    None when the town has nothing to spare, or lacks nothing the trader carries."""
    store = next(iter(_stores(state)), None)
    if not store:
        return None
    goods, want = store["goods"], wanted(state, rules)
    keep = lambda r: max(rule.get("keep_food", 60) if r == "food" else rule["keep"], want.get(r, 0))       # (what its own works wait for is not to spare)
    spare = sorted(((goods.get(r, 0) - keep(r), r) for r in ("wood", "stone", "food", "reeds", "clay")), reverse=True)
    if spare[0][0] < rule["takes"]:
        return None
    gives_ = spare[0][1]
    carried = [r for r in ("iron", "bricks", "cloth", "ore", "clay", "reeds") if r in rules["nodes"] or r in (rules.get("make") or {})]
    short = [r for r in carried if r != gives_ and want.get(r, 0) > goods.get(r, 0)]
    if not short and gives_ != "food" and goods.get("food", 0) < rule.get("low_food", 20):
        short = ["food"]
    if not short:
        return None
    gave = int(rule["gives"] * (in_office(state, rules, "keeper") or {}).get("trade", 1))       # (a keeper of the store strikes the better bargain)
    goods[gives_] -= rule["takes"]
    goods[short[0]] = goods.get(short[0], 0) + gave
    return {"took": {gives_: rule["takes"]}, "gave": {short[0]: gave}, "building": store["id"]}


def welcome(state, rules, voters) -> tuple:
    """How those who stand at the assembly answer a stranger when nobody asks a model: each by its nature, with some
    chance in it. Returns (who is for it, who against)."""
    t = state["tick"] // rules["day"]
    custom = sum((law(state, rules, k) or {}).get("odds", 0) for k in ("welcome", "sendon"))      # (what the town has agreed on about strangers sways everyone)
    warm = lambda b: _noise(state["seed"], int(b[1:]) + 131, t) < rules["strangers"]["welcome"] + 0.3 * (state["bots"][b]["traits"]["generous"] - 0.5) + custom
    voters = [b for b in voters if b in state["bots"] and botlib.stage(state["bots"][b], state["tick"], rules) != "child"]
    return [b for b in voters if warm(b)], [b for b in voters if not warm(b)]


def _settle(state, rules, gid, yes, no, events):
    """The town has answered a stranger who asked to stay: with more for it than against, it lives here from now on."""
    g = (state.get("guests") or {}).get(gid)
    if not g or g["guest"] != "stranger" or g.get("leaving"):
        return
    t = state["tick"]
    yes = [v for v in dict.fromkeys(yes) if v in state["bots"]]
    no = [v for v in dict.fromkeys(no) if v in state["bots"] and v not in yes]
    meet = state.get("assembly")
    said = {"t": t, "bot": gid, "name": g["name"], "sex": g.get("sex", ""), "yes": len(yes), "no": len(no), "for": yes, "against": no, "pos": list(g["pos"])}
    if len(yes) > len(no):
        del state["guests"][gid]
        for key in ("guest", "den", "until", "goal_pos", "here", "leaving", "told"):
            g.pop(key, None)
        g.update(task=None, came=t, pause=0)
        g["home"] = next((b["id"] for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["kind"] == "shelter" and b["done"] and _free_bed(state, rules, b["id"])), None)
        g["byname"] = botlib.byname(dict(g, byname=""), {botlib.byname(o) for o in state["bots"].values()})
        state["bots"][gid] = g
        for v in yes:
            _bond(state["bots"][v], g, k=0.05, like=0.05)
        _feel(g, "welcome", t, rules["day"])
        if g.get("family"):            # (something happens every day: a family of travellers stays together)
            tales.settled(state, rules, g, True, said)
        events.append(dict(said, k="joined"))
        if g.pop("yours", None) and since(rules, "play", t):       # the stranger whoever watches the town came as: taken in, and theirs to lead from this moment
            was = state.get("played")
            if was and was.get("bot") in state["bots"]:
                events.append({"t": t, "k": "led", "bot": was["bot"], "what": "ended", "since": was["t"]})
            state["played"] = {"bot": gid, "t": t, "away": False}
            events.append({"t": t, "k": "led", "bot": gid, "what": "begun", "pos": list(g["pos"])})
    else:
        g["leaving"] = True
        if g.get("family"):
            tales.settled(state, rules, g, False, said)
        events.append(dict(said, k="turned"))
    if meet and meet["open"]:              # counted at the assembly, for everyone to see; and then they go home
        meet["votes"] = dict({v: 0 for v in no}, **{v: 1 for v in yes})
        meet["custom"] = {"bot": gid, "text": f"{g['name']} may stay and live with us.", "kept": len(yes) > len(no), "t": t, "stranger": True}
        meet["end"] = min(t + rules["assembly"]["after"], meet["t"] + rules["assembly"]["most"])
        meet["stranger"] = ""


# -- bynames from deeds: what someone has done can become what the town calls it -------------------------------------------
def _titles(state, rules, events):
    """Once an hour: has someone done what a byname is given for (rules["titles"]: so many of a deed that is counted,
    or a trade the town knows it for)? The first to get there is called so from then on, and nobody else is; and
    whoever has earned one byname keeps it."""
    rule, t = since(rules, "titles", state["tick"]), state["tick"]
    if not rule:
        return
    held = state.setdefault("titles", {})
    known = trades(state, rules) if since(rules, "skills", t) else {}
    for key in sorted(rule):
        if key in held:
            continue
        want = rule[key]
        for bid in sorted(state["bots"], key=lambda k: int(k[1:])):
            bot = state["bots"][bid]
            if bot.get("title") or botlib.stage(bot, t, rules) == "child":
                continue
            n = (bot.get("tally") or {}).get(want.get("tally"), 0) if want.get("tally") else 0
            if (want.get("tally") and isinstance(n, (int, float)) and n >= want["n"]) or (want.get("trade") and known.get(want["trade"]) == bid):
                was = botlib.byname(bot)
                bot["title"], held[key] = want["name"], bid
                _feel(bot, "honoured", t, 480, want["name"])
                events.append({"t": t, "k": "titled", "bot": bid, "key": key, "title": want["name"], "was": was, "why": botlib.fill(want["why"], bot), "pos": list(bot["pos"])})
                break


# -- a dog: it comes with the trader, takes to someone, and stays ------------------------------------------------------------
def dog_of(state, bot):
    """The dog that has taken to this one, or None."""
    return next((q for q in _beasts(state, "dog") if q.get("owner") == bot["id"]), None)


def _dog_near(state, rules, bot) -> bool:
    """Is its dog beside it right now?"""
    q = dog_of(state, bot)
    return bool(q) and abs(q["pos"][0] - bot["pos"][0]) + abs(q["pos"][1] - bot["pos"][1]) <= rules["dog"]["near"]


def _takes_to(state, rules, dog, bot, events):
    """The dog stays with this one from now on."""
    dog.update(owner=bot["id"], since=state["tick"])
    dog.pop("with", None)
    _feel(bot, "delighted", state["tick"], 480, "the dog that has taken to " + botlib.pro(bot)["him"])
    events.append({"t": state["tick"], "k": "dog", "what": "stays", "bot": bot["id"], "dog": dog["id"], "name": dog.get("name", ""), "pos": list(bot["pos"])})


def _dogs(state, rules, events):
    """A dog keeps to whoever it has taken to: at the heels by day, at the door while that one sleeps indoors. One
    that came with the trader and has taken to nobody leaves with the trader again. When its owner dies it takes to
    whoever stood closest to that one (a partner, a child, a friend)."""
    rule = since(rules, "dog", state["tick"])
    for q in _beasts(state, "dog") if rule else ():
        owner = state["bots"].get(q.get("owner"))
        if q.get("owner") and not owner:           # its owner is no more
            gone = state["gone"].get(q["owner"]) or {}
            kin = [b for b in state["bots"].values() if b["id"] == gone.get("pair") or q["owner"] in (b.get("parents") or ())]
            heir = min(kin or list(state["bots"].values()), key=lambda b: (abs(b["pos"][0] - q["pos"][0]) + abs(b["pos"][1] - q["pos"][1]), b["id"]), default=None)
            if not heir:
                del state["beasts"][q["id"]]
                continue
            _takes_to(state, rules, q, heir, events)
            owner = heir
        lead = owner or (state.get("guests") or {}).get(q.get("with"))
        if not lead:                               # the trader has gone, and it had taken to nobody: it went along
            del state["beasts"][q["id"]]
            continue
        task = lead.get("task")
        q["asleep"] = bool(owner and task and task["kind"] == "rest" and not task["path"])
        far = abs(lead["pos"][0] - q["pos"][0]) + abs(lead["pos"][1] - q["pos"][1])
        if far > 6:                                # (left behind by a long way: it catches up)
            q["pos"] = list(lead["pos"])
        elif far > 1:                              # at the heels: a step a minute towards whoever it keeps to
            dx, dy = lead["pos"][0] - q["pos"][0], lead["pos"][1] - q["pos"][1]
            step = [q["pos"][0] + (dx > 0) - (dx < 0), q["pos"][1]] if abs(dx) >= abs(dy) else [q["pos"][0], q["pos"][1] + (dy > 0) - (dy < 0)]
            if state["rows"][step[1]][step[0]] != rules["terrain"]["water"]["char"] or building_at(state, step[0], step[1]):
                q["pos"] = step
            else:
                q["pos"] = list(lead["pos"])       # (water in the way: round it, at its owner's side)


# -- dreams: what each one longs for all its life can come true ---------------------------------------------------------------
def _count(state, rules, bot, what, n=1, other=None):
    """Something this one did, or that happened to it, is counted: a dream may hang on it (bot["tally"])."""
    if not since(rules, "dreams", state["tick"]):
        return
    tally = bot.setdefault("tally", {})
    if other is not None:          # with whom: so many different ones, so often in all
        tally.setdefault(what, {})[other] = tally.get(what, {}).get(other, 0) + n
    elif what in ("hungry", "row"):
        tally[what] = state["tick"]                # when it last was
    else:
        tally[what] = tally.get(what, 0) + n


def dream_of(state, rules, bot) -> tuple:
    """How far what this one longs for has come true: (a share from 0 to 1, where it stands, in a few words). 1 is: it
    has come true. Every dream of bots.DREAMS hangs on something the world can see."""
    rule, t, day, bid = rules["dreams"], state["tick"], rules["day"], bot["id"]
    D, key = botlib.DREAMS, botlib.dream_key(bot)
    i = D.index(key) if key in D else -1
    tally, p = bot.get("tally") or {}, botlib.pro(bot)
    began = max(bot["born"], (rules.get("since") or {}).get("dreams", 0))
    part = lambda n, of: max(0.0, min(1.0, n / of))
    house = house_of(state, bot)
    if i == 0:                     # a home of its own by the water
        if not house:
            return 0.0, "no house yet"
        w, h = state["size"]
        water, (x, y), r = rules["terrain"]["water"]["char"], house["pos"], rule["water"]
        near = any(state["rows"][b][a] == water for b in range(max(0, y - r), min(h, y + r + 1)) for a in range(max(0, x - r), min(w, x + r + 1)))
        return (1.0 if house["done"] else 0.6, "a house by the water" if house["done"] else "the house by the water is being built") if near else (0.4, "a house, but not by the water")
    if i == 1:                     # to see a child of its own grow up
        kids = [o for o in state["bots"].values() if bid in (o.get("parents") or ())]
        if not kids:
            return 0.0, "no child yet"
        best = max(kids, key=lambda o: (botlib.age_days(o, t, rules), o["id"]))
        grown_ = botlib.stage(best, t, rules) != "child"
        return (1.0, f"{best['name']} is grown up") if grown_ else (0.3 + 0.7 * part(botlib.age_days(best, t, rules), rules["life"]["adult_days"]) * 0.99, f"{best['name']} is {botlib.age_days(best, t, rules)} days old")
    if i == 2:                     # the one everyone comes to for advice
        n = tally.get("visits", 0)
        return part(n, rule["visits"]), f"{min(n, rule['visits'])} of {rule['visits']} times someone came to {p['him']}"
    if i == 3:                     # to see the far shore of the water once
        if tally.get("crossed"):
            return 1.0, f"{p['he']} has stood on the far shore"
        bridges = [b for b in state["buildings"].values() if b["kind"] == "bridge"]
        return (0.6, "a bridge leads there now") if any(b["done"] for b in bridges) else (0.3, "a bridge is being built") if bridges else (0.0, "no bridge leads there")
    if i == 4:                     # to build something that stands when it is gone
        if tally.get("lasting"):
            return 1.0, f"what {p['he']} built will stand"
        mine = any(b.get("by") == bid and not b["done"] and b["kind"] in ("monument", "bridge") for b in state["buildings"].values()) or ((state.get("wall") or {}).get("by") == bid)
        return (0.5, f"{p['he']} has begun it") if mine else (0.0, "a monument, a bridge, a tower or a gate of the wall would be such a thing")
    if i == 5:                     # to never go hungry again
        days = (t - max(tally.get("hungry", 0), began)) / day
        food = sum(s["goods"].get("food", 0) for s in _stores(state))
        full = days >= rule["fed_days"] and food >= rule["larder"]
        return (1.0 if full else min(0.95, part(days, rule["fed_days"])), f"{int(days)} of {rule['fed_days']} days without hunger" + ("" if food >= rule["larder"] else f", and the store holds {food} food"))
    if i == 6:                     # one friend it can tell everything
        both = max([min(b["l"], state["bots"][o]["bonds"].get(bid, {}).get("l", 0)) for o, b in bot["bonds"].items() if o in state["bots"]] or [0.0])
        who = max(((min(b["l"], state["bots"][o]["bonds"].get(bid, {}).get("l", 0)), o) for o, b in bot["bonds"].items() if o in state["bots"]), default=(0, ""))[1]
        return part(both, rule["close"]), (f"{state['bots'][who]['name']} is that friend" if both >= rule["close"] else f"closest to {state['bots'][who]['name']}" if who and both > 0.2 else "nobody that close yet")
    if i == 7:                     # to be left in peace
        days = (t - max(tally.get("row", 0), began)) / day
        sore_ = bool(bot.get("sore")) or any(bid in (o.get("sore") or {}) for o in state["bots"].values())
        return (1.0 if days >= rule["peace_days"] and not sore_ else min(0.9, part(days, rule["peace_days"])), f"{int(days)} of {rule['peace_days']} days without a cross word" + (", but something stands between " + p["him"] + " and a neighbour" if sore_ else ""))
    if i in (8, 9):                # the best builder the town has known; the finest field in the town
        work = "build" if i == 8 else "farm"
        n, top = (bot.get("skill") or {}).get(work, 0), trades(state, rules).get(work) == bid
        need = (rules.get("skills") or {"levels": [[0, 0, ""], [0, 0, ""], [250, 0, ""]]})["levels"][-1][0] if i == 8 else rule["harvests"]
        n = n if i == 8 else tally.get("harvests", 0)
        return (1.0 if n >= need and top else min(0.95, part(n, need)), (f"{n} of {need} pieces of building work" if i == 8 else f"{n} of {need} harvests") + ("" if top else f", and someone else is the town's {'builder' if i == 8 else 'farmer'}"))
    if i == 10:                    # to make the town laugh
        glad = tally.get("warmed") or {}
        return (min(part(len(glad), rule["circle"]), part(sum(glad.values()), rule["laughs"])),
                f"{min(sum(glad.values()), rule['laughs'])} of {rule['laughs']} glad talks, with {min(len(glad), rule['circle'])} of {rule['circle']} neighbours")
    if i == 11:                    # to know every tree in the forest
        return part(tally.get("walks", 0), rule["walks"]), f"{min(tally.get('walks', 0), rule['walks'])} of {rule['walks']} walks through the land"
    if i == 12:                    # everyone under a roof before winter
        if tally.get("roofed"):
            return 1.0, "winter came, and everyone had a roof"
        housed = sum(1 for o in state["bots"].values() if o["home"])
        return 0.9 * part(housed, max(1, len(state["bots"]))), f"{housed} of {len(state['bots'])} have a bed; it counts on the first day of winter"
    if i == 13:                    # to be remembered for something kind
        n = tally.get("gifts", 0) + 3 * tally.get("garments", 0)
        gave = [f"{k} {w if k != 1 else w1}" for k, w, w1 in ((tally.get("gifts", 0), "gifts of food", "gift of food"), (tally.get("garments", 0), "things made for others", "thing made for someone else")) if k]
        return part(n, rule["kind"]), " and ".join(gave) or "nothing given away yet"
    if i == 14:                    # the biggest fish anyone has seen
        return (1.0, f"{p['he']} caught it: {tally['record']} cm") if tally.get("record") else (min(0.9, part(tally.get("fish", 0), 30)), f"{tally.get('fish', 0)} fish caught, none the biggest yet")
    if i == 15:                    # to have the last word, for once
        return (1.0, f"the town took up what {p['he']} proposed") if tally.get("kept") else (0.0, f"no custom of {p['his']} has been taken up yet")
    if i == 16:                    # the place where the berries grow thickest
        return part(tally.get("finds", 0), rule["finds"]), f"{min(tally.get('finds', 0), rule['finds'])} of {rule['finds']} finds on {p['his']} walks"
    if i == 17:                    # to grow old among friends
        friends = sum(1 for o, b in bot["bonds"].items() if o in state["bots"] and b["l"] > 0.4)
        old = botlib.stage(bot, t, rules) == "elder"
        return (1.0 if old and friends >= rule["friends"] else min(0.95, part(botlib.age_days(bot, t, rules), rules["life"]["old_days"]) * part(friends, rule["friends"])),
                f"{'old' if old else 'not old yet'}, with {friends} friend{'s' if friends != 1 else ''}")
    if i == 18:                    # to never owe anyone anything
        gave, got = tally.get("gifts", 0) + tally.get("garments", 0), tally.get("got", 0)
        return 0.5 * part(gave, rule["gifts"]) + 0.25 * (gave >= got) + 0.25 * bool(house and house["done"]), f"gave {gave} times, was given {got} times" + ("" if house and house["done"] else ", and has no house of " + p["his"] + " own")
    if i == 19:                    # to be thanked, just once, without having to ask
        return (1.0, "someone came to thank " + p["him"]) if tally.get("thanked") else (min(0.8, 0.8 * part(tally.get("gifts", 0) + tally.get("garments", 0), 3)), "nobody has come to thank " + p["him"] + " yet")
    return 0.0, ""


def _dreams(state, rules, events):
    """Once an hour: has what someone longs for come true? Then it is told, and that one is happy for days."""
    rule, t = since(rules, "dreams", state["tick"]), state["tick"]
    if not rule:
        return
    first_winter_day = clock(state, rules)["season"] == "winter" and clock(dict(state, tick=t - rules["day"]), rules)["season"] != "winter" and clock(state, rules)["hour"] == 0
    if first_winter_day and state["bots"] and all(b["home"] for b in state["bots"].values()):
        for b in state["bots"].values():           # winter has come, and everyone has a roof: whoever longed for that has seen it
            _count(state, rules, b, "roofed")
    for bid in sorted(state["bots"]):
        bot = state["bots"][bid]
        if bot.get("came_true") is None and dream_of(state, rules, bot)[0] >= 1.0:
            bot["came_true"] = t
            _feel(bot, "fulfilled", t, rule["days"] * rules["day"], botlib.dream(bot))
            events.append({"t": t, "k": "dream", "bot": bid, "dream": botlib.dream(bot), "how": dream_of(state, rules, bot)[1], "pos": list(bot["pos"])})


# -- tools, practice and clothes -------------------------------------------------------------------------------------------
WORK = {"tree": "wood", "boulder": "stone", "ore": "stone", "clay": "stone", "fish": "fish"}      # the kind of work it is to gather from each (picking berries and cutting reeds takes no tool)


def tool_for(rules, work: str) -> str:
    """The tool a kind of work is done with ("wood": "axe"); "" when it takes none."""
    return next((k for k, t in (rules.get("tools") or {}).items() if t["for"] == work), "")


def level(rules, bot, work: str) -> tuple:
    """How practised this one is at a kind of work: (how much faster that makes it, the word for it or "")."""
    done, out = (bot.get("skill") or {}).get(work, 0), (1.0, "")
    for least, faster, word in (rules.get("skills") or {}).get("levels", []):
        if done >= least:
            out = (faster, word)
    return out


def pace(state, rules, bot, work: str) -> float:
    """How much faster than with bare, unpractised hands this one does a kind of work: its tool, and its practice."""
    t, f = state["tick"], 1.0
    if not work:
        return f
    have = (bot.get("tools") or {}).get(tool_for(rules, work)) if since(rules, "tools", t) else None
    if have:
        f *= rules["tiers"][have[0]]["speed"]
    if since(rules, "skills", t):
        f *= level(rules, bot, work)[0]
    if work == "herd" and since(rules, "dog", t) and dog_of(state, bot):       # with a dog the sheep are in the pen in half the time
        f *= rules["dog"]["herd"]
    return f


def _takes(state, rules, bot, work: str, time: int) -> int:
    """How many ticks a piece of work takes this one that takes `time` with bare, unpractised hands."""
    return max(1, int(round(time / pace(state, rules, bot, work))))


def _used(state, rules, bot, work: str, events):
    """A piece of work is done: it is practice, and it wears the tool. A tool that is worn out breaks."""
    t = state["tick"]
    if not work:
        return
    if since(rules, "skills", t):
        skill = bot.setdefault("skill", {})
        was = level(rules, bot, work)[1]
        every = (work_done(state, rules, "school") or {}).get("practice")          # (with a school, every second piece of work counts twice)
        if every:
            bot.setdefault("learnt", {})[work] = bot.get("learnt", {}).get(work, 0) + 1
        skill[work] = skill.get(work, 0) + (2 if every and bot["learnt"][work] % every == 0 else 1)
        now = level(rules, bot, work)[1]
        if now != was:                             # practised, skilled, a master: the town hears of it
            events.append({"t": t, "k": "skilled", "bot": bot["id"], "work": work, "level": now})
    kind = tool_for(rules, work) if since(rules, "tools", t) else ""
    have = (bot.get("tools") or {}).get(kind)
    if have:
        have[1] -= 1
        if have[1] <= 0:
            del bot["tools"][kind]
            events.append({"t": t, "k": "broke", "bot": bot["id"], "tool": kind, "tier": have[0]})


def trades(state, rules) -> dict:
    """Who the town knows for which work: {work: bot id}, whoever has done most of it, once that one is practised."""
    out = {}
    if not since(rules, "skills", state["tick"]):
        return out
    least = rules["skills"]["levels"][0][0]
    for work in rules["skills"]["trades"]:
        best = max(((b.get("skill") or {}).get(work, 0), -int(b["id"][1:]), b["id"]) for b in state["bots"].values()) if state["bots"] else (0, 0, "")
        if best[0] >= least:
            out[work] = best[2]
    return out


def wears(bot) -> dict:
    """What this one wears: {"cloak": hue, …}."""
    return {k: v[0] for k, v in sorted((bot.get("wear") or {}).items())}


def _warmth(rules, bot) -> tuple:
    """What its clothes do for it: (the part of the cold's cost that is left, whether the rain stays off it)."""
    cold, dry = 1.0, False
    for kind in bot.get("wear") or {}:
        rule = (rules.get("clothes") or {}).get(kind) or {}
        cold *= rule.get("cold", 1.0)
        dry = dry or bool(rule.get("dry"))
    return cold, dry


# -- what is worth making: nothing is made, and nothing fetched, that nobody needs ------------------------------------------
def _lacking_tools(state, rules, bot) -> list:
    """The tools this one could do with and hasn't got, the one for the work it does most first: [(tool, tier)], the
    tier being the best the town can make right now that it has done enough of that work for ("after" in the rules:
    a tool is for whoever really does the work, and one of iron for whoever does a great deal of it)."""
    t = state["tick"]
    if not since(rules, "tools", t) or botlib.stage(bot, t, rules) == "child":
        return []
    made = {b["kind"] for b in state["buildings"].values() if b["done"]}
    tiers = [tier for tier, r in rules["tiers"].items() if r["at"] in made]          # in the order of the rules: stone, then iron
    if not tiers:
        return []
    skill, have, out = bot.get("skill") or {}, bot.get("tools") or {}, []
    order = list(rules["tiers"])
    for kind, rule in rules["tools"].items():
        mine, done = have.get(kind), skill.get(rule["for"], 0)
        better = [tier for tier in tiers if done >= rules["tiers"][tier].get("after", 0) and (not mine or order.index(tier) > order.index(mine[0]))]
        if better:
            out.append((-done, list(rules["tools"]).index(kind), kind, better[-1]))
    return [(kind, tier) for _, _, kind, tier in sorted(out)]


def _lacking_clothes(state, rules, bot) -> list:
    """The garments this one hasn't got, the one the season asks for first: in autumn and winter the cloak, then the
    scarf; in spring and summer a hat against the rain."""
    if not since(rules, "clothes", state["tick"]):
        return []
    cold = clock(state, rules)["season"] in ("autumn", "winter")
    order = ("cloak", "scarf", "hat") if cold else ("hat", "scarf", "cloak")
    return [k for k in order if k in rules["clothes"] and k not in (bot.get("wear") or {})] + [k for k in rules["clothes"] if k not in order and k not in (bot.get("wear") or {})]


def _begun(state) -> tuple:
    """What a choice can begin within a tick, as far as it changes what the town has use for: the places being marked
    out, the houses being raised, the parts of the wall that are begun."""
    return (tuple(sorted(k for k, _ in _claims(state))), sum(1 for b in state["buildings"].values() if b.get("up")),
            sum(1 for p in (state.get("wall") or {}).get("parts", ()) if p.get("begun")))


def _next_level(state, rules, house):
    """The step a house could be raised by now: its rule (rules["houses"]["levels"]), or None when it is as fine as a
    house gets, is being raised already, or the town isn't far enough for the next step."""
    rule = since(rules, "houses", state["tick"])
    if not rule or not house["done"] or house.get("up") or house.get("level", 1) >= len(rule["levels"]):
        return None
    step = rule["levels"][house.get("level", 1)]
    done = {b["kind"] for b in state["buildings"].values() if b["done"]}
    return step if step.get("age", 0) <= age(state, rules) and all(n in done for n in step.get("needs", ())) else None


def _town_needs(state, rules) -> dict:
    """What the town's own works still wait for, or will: the sites of what belongs to all, the buildings it could
    still raise, the parts of its wall that are being built. A house is raised from what that leaves."""
    need = {}
    for b in state["buildings"].values():
        if b["kind"] != "house":
            for res, n in lacking(b).items():
                need[res] = need.get(res, 0) + n
    for kind in _lacks(state, rules):
        for res, n in cost_of(state, rules, kind).items():
            need[res] = need.get(res, 0) + n
    for _, part in _wall_open(state, rules):
        for res, n in part["need"].items():
            if n > 0:
                need[res] = need.get(res, 0) + n
    return need


def _wall_open(state, rules) -> list:
    """The parts of the town's wall that can be worked on now, as [(number, part)]: those that are begun, and as long
    as fewer than two are, the next one along the ring."""
    wall = state.get("wall") if since(rules, "wall", state["tick"]) else None
    if not wall or wall.get("closed"):
        return []
    out = [(i, p) for i, p in enumerate(wall["parts"]) if not p["done"] and p.get("begun")]
    if len(out) < rules["wall"].get("open", 2):
        out += [(i, p) for i, p in enumerate(wall["parts"]) if not p["done"] and not p.get("begun")][:1]
    return out


def _own_wants(state, rules) -> dict:
    """What the town has use for beyond its sites and the buildings it could still raise: wood for a house someone
    could build, what the next step of a house takes (two houses at a time), what the open parts of its wall wait for."""
    key = ("own", state["seed"], state["tick"], len(state["buildings"]), sum(1 for b in state["buildings"].values() if b["done"]), state.get("ways_v", 0), _begun(state))
    hit = _memo.get("own")
    if hit and hit[0] == key:
        return hit[1]
    want, t = {}, state["tick"]
    add = lambda res, n: want.__setitem__(res, want.get(res, 0) + n)
    rule = since(rules, "houses", t)
    if rule:
        done = {b["kind"] for b in state["buildings"].values() if b["done"]}
        housed = {o for b in state["buildings"].values() if b["kind"] == "house" for o in b.get("owners") or ()}
        if rule.get("age", 0) <= age(state, rules) and all(n in done for n in rule.get("needs", ())) \
                and any(k not in housed and botlib.stage(b, t, rules) != "child" for k, b in state["bots"].items()):
            for res, n in rules["buildings"]["house"]["cost"].items():
                add(res, n)
        steps = [s for s in (_next_level(state, rules, state["buildings"][k]) for k in sorted(state["buildings"]) if state["buildings"][k]["kind"] == "house") if s]
        for step in steps[:2]:
            for res, n in step["cost"].items():
                add(res, n)
    for _, part in _wall_open(state, rules):
        for res, n in part["need"].items():
            if n > 0:
                add(res, n)
    _memo["own"] = (key, want)
    return want


def wanted(state, rules) -> dict:
    """How much of everything that is made, or only good for making, the town has use for right now: {thing: n}. Sites
    that wait, buildings it could still raise, clothes and tools someone lacks, and what those are made of in turn.
    (Wood and stone for building are counted as before, by _useful.)"""
    key = ("wanted", state["seed"], state["tick"], len(state["buildings"]), sum(1 for b in state["buildings"].values() if b["done"]), _begun(state), state.get("fevers", 0), state.get("hard", ""))
    hit = _memo.get("wanted")
    if hit and hit[0] == key:
        return hit[1]
    t, want = state["tick"], {}
    add = lambda res, n: want.__setitem__(res, want.get(res, 0) + n)
    for b in state["buildings"].values():
        for res, n in lacking(b).items():
            add(res, n)
    for kind in _lacks(state, rules):
        for res, n in cost_of(state, rules, kind).items():
            add(res, n)
    for res, n in _own_wants(state, rules).items():        # houses that could be raised, and the wall's next parts
        add(res, n)
    make = since(rules, "make", t) or {}
    made = {b["kind"] for b in state["buildings"].values() if b["done"]}
    bots = [state["bots"][k] for k in sorted(state["bots"])]
    if make:
        for garment in rules.get("clothes") or {}:
            if make[garment]["at"] in made:
                lack = sum(1 for b in bots if garment not in (b.get("wear") or {}))
                for res, n in make[garment]["from"].items():
                    add(res, n * min(lack, 4))             # a few at a time: nobody weaves for a whole town in a day
        for tier, rule in (rules.get("tiers") or {}).items():
            if rule["at"] in made:
                lack = sum(1 for b in bots if any(x == tier for _, x in _lacking_tools(state, rules, b)[:1]))
                for res, n in rule["from"].items():
                    if res not in ("wood", "stone"):
                        add(res, n * min(lack, 3))
        for good in ("cloth", "iron", "bricks"):           # and what those are made of, as long as its workplace stands
            rule = make[good]
            if rule["at"] in made and want.get(good, 0) > 0:
                short = max(0, want[good] + rule.get("keep", 0) - sum(s["goods"].get(good, 0) for s in _stores(state)) - sum(b["pack"].get(good, 0) for b in bots))
                batches = -(-short // rule["gives"])
                for res, n in rule["from"].items():
                    if res not in ("wood", "stone"):
                        add(res, n * batches)
        brew = make.get("remedy") if ills(state, rules) else None
        if brew and brew["at"] in made:                    # a remedy for everyone who lies ill and has had none, and one put by
            short = max(0, sum(1 for b in bots if b.get("ill") and not b["ill"].get("remedy")) + brew.get("keep", 0) - sum(s["goods"].get("remedy", 0) for s in _stores(state)) - sum(b["pack"].get("remedy", 0) for b in bots))
            for res, n in brew["from"].items():
                add(res, n * short)
    _memo["wanted"] = (key, want)
    return want


def _making(state, rules, bot) -> list:
    """What this one could set about making right now, the most wanted first, three things at the most: [(id, what it
    is in words, where)]. A tool it lacks; a garment it lacks; cloth, bricks or iron the town is short of; a garment for a
    friend or a child who has none. Only what its workplace stands for and the materials are at hand for."""
    t = state["tick"]
    make = since(rules, "make", t)
    if not make or botlib.stage(bot, t, rules) == "child":
        return []
    places = {}
    for hid in sorted(state["buildings"]):
        b = state["buildings"][hid]
        if b["done"]:
            places.setdefault(b["kind"], b)
    at_hand = lambda need: all(_have(state, bot, res) >= n for res, n in need.items())
    p, out = botlib.pro(bot), []
    for kind, tier in _lacking_tools(state, rules, bot)[:2]:
        rule = rules["tiers"][tier]
        if rule["at"] in places and at_hand(rule["from"]):
            takes = " and ".join(f"{n} {r}" for r, n in rule["from"].items())
            out.append((f"make:{kind}:{tier}", f"make {p['himself']} {'an' if tier[0] in 'aeiou' else 'a'} {tier} {kind} at the {rule['at']}: with it {p['he']} {rules['tools'][kind]['good']} "
                        f"{rule['how']} (takes {takes})", places[rule["at"]]["id"]))
    lack = _lacking_clothes(state, rules, bot)
    cold = t - bot.get("chilled", -10 ** 9) < rules["day"]      # the cold has bitten it since yesterday: then a cloak comes before a tool
    for garment in lack[:1]:
        rule = make[garment]
        if rule["at"] in places and at_hand(rule["from"]):
            takes = " and ".join(f"{n} {r}" for r, n in rule["from"].items())
            why = f"{p['he']} has been freezing, and it" if cold and rules["clothes"][garment].get("cold", 1.0) < 1.0 else "it"
            out.insert(0 if cold else len(out), (f"make:{garment}", f"{rule['text']} for {p['himself']} at the weaver's: {why} {rules['clothes'][garment]['good']} (takes {takes})", places[rule["at"]]["id"]))
    want = wanted(state, rules)
    wool = (since(rules, "flocks", t) or {}).get("cloth")
    if wool and "weaver" in places and at_hand(wool) and sum(s["goods"].get("cloth", 0) for s in _stores(state)) + bot["pack"].get("cloth", 0) < want.get("cloth", 0) + make["cloth"].get("keep", 0) \
            and room(rules, bot, "cloth") >= 1:
        out.append(("make:cloth:wool", f"weave cloth at the weaver from {wool['wool']} wool: clothes are made of it, and wool is quicker to weave than reeds", places["weaver"]["id"]))
    for good in ("cloth", "bricks", "iron"):
        rule = make[good]
        have = sum(s["goods"].get(good, 0) for s in _stores(state)) + bot["pack"].get(good, 0)
        if rule["at"] in places and at_hand(rule["from"]) and have < want.get(good, 0) + rule.get("keep", 0) and room(rules, bot, good) >= rule["gives"]:
            takes = " and ".join(f"{n} {r}" for r, n in rule["from"].items())
            why = {"cloth": "clothes are made of it", "bricks": "the town builds with them", "iron": "tools of iron last, and work goes almost twice as fast with them"}[good]
            out.append((f"make:{good}", f"{rule['text']} at the {rule['at']} from {takes}: {why}", places[rule["at"]]["id"]))
    brew = make.get("remedy") if ills(state, rules) else None
    if brew and brew["at"] in places and at_hand(brew["from"]) and room(rules, bot, "remedy") >= 1:
        sick = [o["name"] for o in the_ill(state) if not o["ill"].get("remedy")]
        have = sum(s["goods"].get("remedy", 0) for s in _stores(state)) + sum(o["pack"].get("remedy", 0) for o in state["bots"].values())
        if have < len(sick) + brew.get("keep", 0):
            takes = " and ".join(f"{n} {r}" for r, n in brew["from"].items())
            why = (f"{' and '.join(sick[:3])} {'lie' if len(sick) > 1 else 'lies'} ill, and a remedy halves what is left of a fever" if sick else "so that one is at hand when a fever comes")
            out.insert(0, ("make:remedy", f"{brew['text']} at the healer's hut from {takes}: {why}", places[brew["at"]]["id"]))
    if not lack and "weaver" in places:                    # it is clothed itself: something for a friend, or a child of its own, who has none
        near = sorted((o for o in state["bots"].values() if o is not bot and (bot["bonds"].get(o["id"], {}).get("l", 0) > 0.4 or bot["id"] in o.get("parents", []))),
                      key=lambda o: (-bot["bonds"].get(o["id"], {}).get("l", 0), o["id"]))
        for o in near[:3]:
            garment = next((g for g in _lacking_clothes(state, rules, o) if at_hand(make[g]["from"])), None)
            if garment:
                out.append((f"make:{garment}:{o['id']}", f"{make[garment]['text']} for {o['name']}, who has none: it {rules['clothes'][garment]['good']}", places["weaver"]["id"]))
                break
    return out[:3]


# -- the assembly: in the evening the town gathers in person, round the fire, to decide together --------------------------
# Where they stand, as steps from the fire: a ring three steps out, with room between them (seen from the side, as the
# page shows the land, whoever stands closer hides the others), and the next ring when it is full: thirty-two places in all.
RINGS = (((2, 2), (-2, -2), (2, -2), (-2, 2), (3, 0), (-3, 0), (0, 3), (0, -3)), ((3, 1), (-3, -1), (-1, 3), (1, -3), (1, 3), (-1, -3), (-3, 1), (3, -1)),
         ((3, 2), (-3, -2), (-2, 3), (2, -3), (2, 3), (-2, -3), (-3, 2), (3, -2)), ((4, 0), (-4, 0), (0, 4), (0, -4), (3, 3), (-3, -3), (3, -3), (-3, 3)))
STOPS = ("gather", "help", "farm", "found", "store", "take", "explore", "idle", "wall", "pave", "leisure", "pick")      # what the bell interrupts: work, and doing nothing


def grown(state, rules) -> list:
    """Everyone who has a say in the town: all but the children, by id."""
    return [state["bots"][k] for k in sorted(state["bots"]) if botlib.stage(state["bots"][k], state["tick"], rules) != "child"]


def called(state, rules) -> list:
    """Who the gathering that is on is for: the grown at an assembly or a feast, whoever knew the dead at a burial."""
    meet = state.get("assembly") or {}
    if meet.get("kind") == "funeral":
        return [state["bots"][k] for k in sorted(state["bots"]) if k in meet.get("invited", ())]
    return grown(state, rules)


def gathering(meet, bot=None) -> tuple:
    """A gathering in words: (what it is, what it is good for), for whoever is asked whether to go."""
    where = "the meeting place" if meet["site"] else "the middle of the town"
    what = "has begun" if meet["open"] else "is about to begin"
    if meet.get("kind") == "feast" and meet.get("wedding"):
        own = bot and bot.get("id") in meet["wedding"]
        return (f"{botlib.pro(bot)['his']} own wedding at {where}, which {what}" if own else f"{meet['name']} at {where}, which {what}",
                "the bell has rung, the town is gathering, and it cannot be held without the two of them" if own else
                "the bell has rung: the two share a roof from today, the whole town comes to see it, and there is food from the store for everyone who comes, and singing")
    if meet.get("kind") == "feast":
        return f"{meet['name']} at {where}, which {what}", "the bell has rung, and the whole town makes merry there together: there is food from the store for everyone who comes, and singing"
    if meet.get("kind") == "funeral":
        names = " and ".join(meet.get("names") or ["someone"])
        p = botlib.pro(bot or {})
        return f"the graveyard, where {names} {'are' if len(meet.get('names') or []) > 1 else 'is'} laid to rest", f"the bell tolls, and whoever knew {'them' if len(meet.get('names') or []) > 1 else names} takes leave there; {p['he']} did"
    return f"the assembly at {where}, which {what}", "the bell has rung, and the town gathers there now to decide together"


def feast_today(state, rules):
    """The feast this day is kept for, by its name; None on an ordinary day. A feast for a new age comes first."""
    rule = since(rules, "feasts", state["tick"])
    if not rule:
        return None
    if state.get("feast_due"):
        return state["feast_due"]
    now = clock(state, rules)
    own = own_feast_today(state, rules)        # a feast of the town's own, on its day of the year: on the day of one of the world's, the two are one feast
    for name, (season, day) in rule["days"].items():
        if now["season"] == season and now["day"] % rules["season_days"] == min(day, rules["season_days"] - 1) and now["day"] > 0:
            return f"{own} and {name}" if own else name
    if own:
        return own
    moon = law(state, rules, "moonfeast")      # a town that feasts at every full moon: while its store holds enough for everyone
    if moon and now.get("moon") == 4 and sum(s["goods"].get("food", 0) for s in _stores(state)) >= moon["food"] * len(state["bots"]):
        return moon["name"]
    return None


def _graveyard(state, rules):
    """Where the town lays its dead to rest: a quiet place at its edge, chosen when it is first needed."""
    if state.get("graveyard"):
        return state["graveyard"]
    w, h = state["size"]
    cx, cy = state["center"]
    far, water = rules["funerals"]["far"], rules["terrain"]["water"]["char"]
    held = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values()} | {tuple(t) for q in (state.get("wall") or {}).get("parts", ()) for t in q["tiles"]}
    dist, _ = reach(state, rules, [cx, cy], far=True)
    best = None
    for y in range(2, h - 2):
        for x in range(2, w - 2):
            d = abs(x - cx) + abs(y - cy)
            if not far <= d <= far + 10 or dist[y * w + x] < 0:
                continue
            free = all(state["rows"][y + dy][x + dx] != water and (x + dx, y + dy) not in held and f"{x + dx},{y + dy}" not in state["nodes"] for dy in (-1, 0, 1) for dx in (-2, -1, 0, 1, 2))
            if free and (best is None or (d, y, x) < best[0]):
                best = ((d, y, x), [x, y])
    state["graveyard"] = best[1] if best else [max(2, min(w - 3, cx + far)), cy]
    return state["graveyard"]


def _bury(state, rules, dead: list, events):
    """Someone has died: a stone with the name is set in the graveyard, and the burial is called for the morning."""
    rule = since(rules, "funerals", state["tick"])
    if not rule or not dead:
        return
    gx, gy = _graveyard(state, rules)
    graves = state.setdefault("graves", [])
    for g in dead:
        i = len(graves)
        graves.append({"id": g["id"], "name": g["name"], "pos": [gx - 2 + i % 5, gy - 1 + (i // 5) % 3], "t": g["died"], "hue": g.get("hue", 0)})
    state["burial"] = {"dead": [g["id"] for g in dead] + (state.get("burial") or {}).get("dead", []), "t": state["tick"]}


def _mourners(state, rules, dead: list) -> list:
    """Who knew the dead: whoever had talked with one of them more than once, was fond of one, or is kin. Everyone, if nobody did."""
    least = rules["funerals"]["knew"]
    kin = {p for d in dead for p in (state["gone"].get(d) or {}).get("parents", [])} | {k for k, b in state["bots"].items() if any(d in (b.get("parents") or ()) for d in dead)}
    out = [k for k, b in sorted(state["bots"].items()) if k in kin or any(b["bonds"].get(d, {}).get("k", 0) >= least or b["bonds"].get(d, {}).get("l", 0) > 0.2 for d in dead)]
    return out or sorted(state["bots"])


def attending(state, bot) -> bool:
    """Is this one standing at the assembly right now?"""
    task = bot["task"]
    return bool(state.get("assembly") and task and task["kind"] == "attend" and not task["path"] and bot["pos"] == task["spot"])


def _standing(state, rules, bot, dist):
    """Where this one would stand at the assembly: the free place nearest to it in the innermost ring that has one;
    one it can't see a way to yet if all the others are too far (it walks towards it); None when every place is taken."""
    meet = state["assembly"]
    (cx, cy), (w, h) = meet["pos"], state["size"]
    taken = {tuple(o["task"]["spot"]) for o in state["bots"].values() if o is not bot and o["task"] and o["task"]["kind"] == "attend"}
    walls = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["kind"] != "field"}
    water = rules["terrain"]["water"]["char"]
    far = None
    for ring in RINGS:
        open_ = [[cx + dx, cy + dy] for dx, dy in ring if 0 <= cx + dx < w and 0 <= cy + dy < h and state["rows"][cy + dy][cx + dx] != water
                 and (cx + dx, cy + dy) not in walls and (cx + dx, cy + dy) not in taken]
        spot, _ = _nearest(state, dist, open_)
        if spot:
            return spot
        far = far or (open_[0] if open_ else None)
    return far


def _disperse(state, rules, events):
    """The assembly is over: everyone goes their own way again. Who was there knows the others a little better."""
    meet, t = state["assembly"], state["tick"]
    came = [b for b in meet["came"] if b in state["bots"]]
    for i, a in enumerate(came):
        for b in came[i + 1:]:
            _bond(state["bots"][a], state["bots"][b], k=0.01)
    for bot in state["bots"].values():
        if bot["task"] and bot["task"]["kind"] == "attend":
            bot["task"] = None
    kind = meet.get("kind", "")
    away = [b["id"] for b in called(state, rules) if b["id"] not in came]
    ev = {"t": t, "k": "dispersed", "there": came, "away": away, "opened": bool(meet["open"]), "pos": meet["pos"]}
    if kind:
        ev.update(kind=kind, name=meet.get("name", ""))
    if kind == "feast":
        ev["ate"] = meet.get("ate", 0)
    if kind == "funeral":          # whoever took leave is a little lighter for it
        for b in came if meet["open"] else ():
            who = state["bots"][b]
            if not who.get("feel") or who["feel"][0] == "grieving":
                _feel(who, "comforted", t, rules["day"] // 2, " and ".join(meet.get("names") or ["the dead"]))
    else:
        state["assembled"] = {"t": t, "there": came, "away": away}      # the last one: who came and who stayed away is remembered
    if meet.get("stranger") and meet["open"]:      # nobody has answered the stranger (no mind found the words in time): those who stood there answer by who they are
        _settle(state, rules, meet["stranger"], *welcome(state, rules, came), events)
    quarrel = meet.get("dispute")
    if quarrel and meet["open"] and quarrel["a"] in came and quarrel["b"] in came:      # two were called to have it out before everyone
        a, b = state["bots"][quarrel["a"]], state["bots"][quarrel["b"]]
        if quarrel["ends"] == "settled":
            for x, y in ((a, b), (b, a)):
                (x.get("sore") or {}).pop(y["id"], None)
                _feel(x, "relieved", t, 240, y["name"])
                _count(state, rules, x, "made_up")
            _bond(a, b, like=0.06)
        ev["dispute"] = dict(quarrel)
        state["disputed"] = t
    state["assembly"] = None
    events.append(ev)


def _feed(state, rules, meet, who) -> int:
    """At a feast: whoever has come (and hasn't yet) eats from the store, and is merry. Returns how much was eaten."""
    rule, t, ate = rules["feasts"], state["tick"], 0
    fed = meet.setdefault("fed", [])
    for k in who:
        if k in fed:
            continue
        bot = state["bots"][k]
        n = min(rule["each"], sum(s["goods"].get("food", 0) for s in _stores(state)))
        if n:
            _spend(state, dict(bot, pack={}), "food", n)           # from the store, not from its own pouch
            bot["hunger"] = round(max(0.0, bot["hunger"] - n * rules["food_value"]), 3)
            bot["ate"] = t
            ate += n
        bot["social"] = 100.0
        _feel(bot, "merry", t, rule["merry"], meet["name"])
        fed.append(k)
    meet["ate"] = meet.get("ate", 0) + ate
    return ate


def _begin(state, rules, meet, here, voices, events, rng):
    """The gathering opens. At a burial, those who came stand at the grave. At a feast everyone eats from the store, is
    merry, and some who had something between them let it be good again. At an assembly a newborn is shown to
    the town, and two who are sore at each other may be called to have it out before everyone."""
    t, kind = state["tick"], meet.get("kind", "")
    away = [k for k in voices if k not in here]
    if kind == "funeral":
        events.append({"t": t, "k": "funeral", "dead": meet["dead"], "names": meet["names"], "there": here, "away": away, "pos": meet["pos"]})
        return
    if kind == "feast" and meet.get("wedding"):
        a, b = (state["bots"].get(k) for k in meet["wedding"])
        due = wedding_due(state, rules)
        if due and a["id"] in here and b["id"] in here:        # both stand by the fire: they are a pair from this moment, and the town eats and sings
            _pair(state, rules, a, b, events)
            _bond(a, b, k=0.1, like=0.15)
            for x, y in ((a, b), (b, a)):
                _count(state, rules, x, "wed")
            state["wedding"] = None
            events.append({"t": t, "k": "wed", "bot": a["id"], "other": b["id"], "name": meet["name"], "pos": meet["pos"]})
            if culture(state, rules) and not state.get("first_wed"):          # (the town's first wedding: something it will remember)
                state["first_wed"] = t
                _moment(state, rules, f"{a['name']} and {b['name']} were wed, the first wedding", "the first wedding", carve=False)
        else:
            if due:                    # one of the two has not come: not tonight (after a few evenings they are a pair without a feast)
                due["tries"] += 1
                if due["tries"] >= rules["kin"]["wed"]["tries"]:
                    _pair(state, rules, a, b, events)
                    events.append({"t": t, "k": "wed", "bot": a["id"], "other": b["id"], "name": "", "pos": meet["pos"], "quiet": True})
                    state["wedding"] = None
            else:
                state["wedding"] = None
            for k in ("kind", "name", "wedding"):          # the town has gathered all the same: an assembly like any other
                meet.pop(k, None)
            meet["end"] = t + rules["assembly"]["length"]
            kind = ""
    if kind == "feast":
        rule, peace = rules["feasts"], []
        ate = _feed(state, rules, meet, here)
        for i, a in enumerate(here):
            for b in here[i + 1:]:
                A, B = state["bots"][a], state["bots"][b]
                if (sore(A, b) or sore(B, a)) and rng.random() < rule["peace"]:      # at a feast a grudge is easily let go
                    (A.get("sore") or {}).pop(b, None)
                    (B.get("sore") or {}).pop(a, None)
                    _bond(A, B, like=0.05)
                    peace.append([a, b])
        events.append(dict({"t": t, "k": "feast", "name": meet["name"], "there": here, "away": away, "ate": ate, "peace": peace, "pos": meet["pos"], "site": meet["site"]},
                           **({"wedding": list(meet["wedding"])} if meet.get("wedding") else {})))
        for k in meet.get("wedding") or ():                # (the two are merry longer than the rest)
            _feel(state["bots"][k], "joyful", t, rules["kin"]["wed"]["merry"], state["bots"][[x for x in meet["wedding"] if x != k][0]]["name"])
        return
    ev = {"t": t, "k": "assembly", "there": here, "away": away, "pos": meet["pos"], "site": meet["site"]}
    asker = next((g for _, g in sorted((state.get("guests") or {}).items()) if g["guest"] == "stranger" and g["here"] and not g.get("leaving")), None)
    if asker:                      # a stranger waits by the fire to ask whether to stay: that is the evening's matter
        meet["stranger"] = asker["id"]
        ev["stranger"] = {"bot": asker["id"], "name": asker["name"], "sex": asker.get("sex", ""), "past": past_of(state, rules, asker)}
    moots = since(rules, "moots", t)
    if moots:
        shown = [c for c in state.get("unshown") or [] if c in state["bots"] and any(p in here for p in state["bots"][c].get("parents") or ())]
        if shown:                  # a child born since the last assembly is shown to the town by its parents
            for c in shown:
                for k in here:
                    if k != c:
                        _bond(state["bots"][k], state["bots"][c], k=0.05, like=0.02)
            state["unshown"] = [c for c in state["unshown"] if c not in shown]
            meet["shown"] = shown
            ev["shown"] = [{"child": c, "name": state["bots"][c]["name"], "by": next(p for p in state["bots"][c]["parents"] if p in here)} for c in shown]
        old = t - moots["dispute_days"] * rules["day"]
        rifts = sorted((state["bots"][a]["sore"][b][1], a, b) for a in here for b in here if a != b and a in voices and b in voices and sore(state["bots"][a], b) and state["bots"][a]["sore"][b][1] <= old)
        if rifts and not asker and t - state.get("disputed", -10 ** 9) >= 2 * rules["day"]:      # the oldest grudge between two who stand there: they are called to have it out (not every evening)
            _, a, b = rifts[0]
            A, B = state["bots"][a], state["bots"][b]
            mild = sum(0.5 * (x["traits"]["generous"] - 0.5) - 0.6 * (x["traits"]["stubborn"] - 0.5) for x in (A, B))
            meet["dispute"] = {"a": a, "b": b, "why": sore(A, b), "ends": "settled" if rng.random() < max(0.1, min(0.9, moots["settle"] + mild + (in_office(state, rules, "speaker") or {}).get("settle", 0))) else "open"}
            ev["dispute"] = dict(meet["dispute"])
    events.append(ev)


# -- customs that count: what a town has agreed on changes how it lives, and how it looks ----------------------------
# The catalogue is rules["laws"]["kinds"]: each custom with the words for it ("text": as someone says it, "gist": what
# is proposed, "does": what it changes), what a town needs before it can be proposed ("needs"), who is for it by
# nature ("for"), and its numbers. What a town keeps is state["laws"]: {key: {"t", "by", "text", "colour"?, "voted"?}}.
LAID_DOWN = ("help", "build", "pave", "make", "improve", "herd", "shear", "wall")      # what a custom of rest lays down: work on what is being built, and the making of things


def laws(state, rules) -> dict:
    """The customs in force that do something, by their key. Empty in a world whose rules know none."""
    return (state.get("laws") or {}) if since(rules, "laws", state["tick"]) else {}


def law(state, rules, key):
    """What the rules say of a custom the town keeps; None while it does not keep it."""
    return rules["laws"]["kinds"].get(key) if key in laws(state, rules) else None


def law_text(rules, key, which="does", colour="", name="") -> str:
    """A custom of the catalogue in words: its "text" (as someone would say it), "gist" (what is proposed) or "does" (what it changes)."""
    return rules["laws"]["kinds"][key][which].replace("{colour}", colour or "one colour").replace("{name}", name or "by a name of the town's own")


def law_colour(state, rules, key, bid) -> str:
    """The colour this one would propose for a custom that has a colour: everyone has a favourite ("" for a custom without)."""
    kind = rules["laws"]["kinds"].get(key) or {}
    names = rules["laws"]["colours"]
    return names[(int(bid[1:]) * 7 + state["seed"] + len(key)) % len(names)] if kind.get("colour") else ""


def kept_customs(state, rules) -> list:
    """The customs that count, oldest first, for whoever shows them or tells of them: [{"key", "text" (the proposer's
    words), "does", "by", "t", "look" (it changes only how the town looks), "colour", "next"}]. "next": for a day
    of rest, the day it falls on next (today, if it is today)."""
    out, day = [], state["tick"] // rules["day"]
    for key, v in sorted(laws(state, rules).items(), key=lambda kv: (kv[1]["t"], kv[0])):
        kind = rules["laws"]["kinds"].get(key) or {}
        one = {"key": key, "text": v["text"], "does": law_text(rules, key, "does", v.get("colour", ""), v.get("name", "")) if kind else "", "by": v.get("by", ""), "t": v["t"],
               "look": bool(kind.get("look")), "colour": v.get("colour", "")}
        if key == "restday" and kind:
            one["next"] = day + (kind["every"] - 1 - day % kind["every"])
        out.append(one)
    return out


def rest_day(state, rules) -> bool:
    """Is today the day of rest the town has agreed on (every so-many-th day of the world)?"""
    rule = law(state, rules, "restday")
    return bool(rule) and (state["tick"] // rules["day"]) % rule["every"] == rule["every"] - 1


def after_dark(state, rules) -> bool:
    """Has the work been laid down for the night, by the town's custom: from a while before nightfall until morning?"""
    rule = law(state, rules, "dusk")
    minute = state["tick"] % rules["day"]
    return bool(rule) and (minute >= rules["night"][0] - rule["from"] or minute < rules["night"][1])


def no_work(state, rules) -> str:
    """Why nobody works just now, by a custom of the town: "dark" (after dark), "rest" (the day of rest); "" while work goes on."""
    return "dark" if after_dark(state, rules) else "rest" if rest_day(state, rules) else ""


def _lay_down(state, rules):
    """The work is laid down (see no_work): whoever is at it stops and chooses anew, as when the bell rings. Looked at
    every twenty minutes, so the last stroke falls within that. What is being made at a workplace, and sheep that
    are being driven home, are seen to the end: a pot half fired is not left in the kiln."""
    why = no_work(state, rules)
    for bot in state["bots"].values() if why else ():
        task = bot["task"]
        if task and not task.get("reflex") and (task["kind"] in ("help", "found", "pave", "wall") or (task["kind"] == "gather" and task["arg"] != "food") or (task["kind"] == "farm" and why == "dark")):
            bot["task"] = None


def _laid_down(opt, why) -> bool:
    """Is this one of the things a custom of rest lays down? Food is always seen to; the fields rest only at night."""
    kind, _, arg = opt["id"].partition(":")
    return kind in LAID_DOWN or (kind == "gather" and arg != "food") or (kind == "farm" and why == "dark")


def watch_turn(state, rules) -> list:
    """Whose turn it is to keep watch at the tower tonight, by the town's custom: on a winter's evening, from a while
    before nightfall, the one whose night it is; and whoever comes next, should that one not have gone by the time
    half of that while is over. [] at any other time, and in a town without the custom."""
    rule, now = law(state, rules, "nightwatch") or in_office(state, rules, "captain"), clock(state, rules)
    if not rule or now["season"] != "winter" or now["minute"] < rules["night"][0] - rule["ahead"] or not since(rules, "wolves", state["tick"]):
        return []
    who = [b["id"] for b in grown(state, rules) if botlib.stage(b, state["tick"], rules) == "adult"] or [b["id"] for b in grown(state, rules)]
    if not who:
        return []
    i = now["day"] % len(who)
    return [who[i]] + ([who[(i + 1) % len(who)]] if len(who) > 1 and now["minute"] >= rules["night"][0] - rule["ahead"] // 2 else [])


def fits(state, rules, key) -> bool:
    """Can this custom of the catalogue be proposed now? Not while the town keeps it; not before the town has what it
    is about (a tower for a watch, a full store for a feast); and not when the town keeps as many as it can, unless
    taking this one up ends another (to welcome strangers ends sending them on)."""
    cat, t = since(rules, "laws", state["tick"]), state["tick"]
    kind, have = ((cat or {}).get("kinds") or {}).get(key), laws(state, rules)
    if not kind or key in have:
        return False
    if not kind.get("free") and sum(1 for k in have if not (cat["kinds"].get(k) or {}).get("free")) >= cat["most"] and not any(o in have for o in kind.get("drops", ())):
        return False               # (a name for whoever watches takes no custom's place)
    need = kind.get("needs") or {}
    done = [b["kind"] for b in state["buildings"].values() if b["done"]]
    if age(state, rules) < need.get("age", 0) or sum(1 for k in done if k in ("shelter", "house")) < need.get("homes", 0) or any(k not in done for k in need.get("built", ())):
        return False
    if need.get("tower") and not any(q["kind"] == "tower" and q["done"] for q in (state.get("wall") or {}).get("parts", ())):
        return False
    if need.get("deeds", 0) > (state.get("watch") or {}).get("deeds", 0) or (need.get("unnamed") and watcher_name(state)):
        return False
    if state["tick"] - (state.get("tried") or {}).get(key, -10 ** 9) < cat["again"] * rules["day"]:
        return False               # (voted down a few days ago: not again so soon)
    if need.get("believers") and not (lambda a, n: n > 0 and a / n >= need["believers"])(*believers(state, rules)):
        return False
    if need.get("great") and (work_under_way(state, rules) or work_of_town(state, rules, key) or not rules["buildings"].get(key)):
        return False               # (one great work at a time, and each of them once)
    if need.get("mark") and not (since(rules, "marks", t) and found_places(state, need["mark"])):
        return False               # (a bathhouse where nobody has found the hot spring)
    if need.get("fevers") and (not ills(state, rules) or state.get("fevers", 0) < need["fevers"]):
        return False               # (a custom about the ill, in a town that has known no fever)
    if need.get("carve") and (not state.get("carve") or len(stone_lines(state)) >= rules["culture"].get("stone", 12)):
        return False               # (a line for the stone: only when something has happened that is worth one)
    if need.get("occasion") and not occasion(state, rules):
        return False
    for r in need.get("rules", ()):
        part = since(rules, r, t)
        if not part or (r == "wolves" and part.get("kind") not in part["chance"]):
            return False
    return not need.get("food") or sum(s["goods"].get("food", 0) for s in _stores(state)) >= need["food"] * len(state["bots"])


def leaning(state, rules, bot, key) -> float:
    """How much this one is for a custom of the catalogue, by its nature: from 0 to 1 (0.5: it could go either way)."""
    cat = rules["laws"]
    kind = cat["kinds"][key]
    lean = kind.get("lean", cat["lean"]) + sum(w * (bot["traits"].get(trait, 0.5) - 0.5) for trait, w in sorted((kind.get("for") or {}).items()))
    lean += kind.get("belief", 0) * (belief(bot) - 0.5)       # (a custom about whoever watches: a believer is for it, or against)
    return max(0.05, min(0.95, lean))


def offers(state, rules, bid) -> list:
    """What `bid` could propose to the town tonight from the catalogue: up to `offer` customs that fit, each
    {"id", "law" or "drop", "gist", "text", "does", "colour"}; which of those that fit come up changes from evening
    to evening. One of them may be a custom the town keeps and could give up again: one it has kept for `again`
    days without voting on it anew, and of those the one this proposer likes least (if it likes it little).
    The world has something on offer on about every second evening (`chance`): the other evenings are for customs
    of the town's own making, where someone writes them. (Asked on a Tiiny with three of the catalogue and "one of
    its own making" to choose from, the decision model took one of its own in 1 round of 16.)"""
    cat, bot, t = since(rules, "laws", state["tick"]), state["bots"].get(bid), state["tick"]
    if not cat or not bot:
        return []
    day, out = t // rules["day"], []
    firsts = [k for k in sorted(cat["kinds"]) if cat["kinds"][k].get("first") and fits(state, rules, k)]       # matters that are an evening's own: a great work, a name for whoever watches
    top = max((int(cat["kinds"][k]["first"]) for k in firsts), default=0)
    first = sorted((k for k in firsts if int(cat["kinds"][k]["first"]) == top), key=lambda k: (_noise(state["seed"], 7001 + sum(map(ord, k)), day), k))       # (of several great works the proposer chooses)
    if not first and _noise(state["seed"], 7103, t // rules["day"]) >= cat["chance"]:
        return []
    order = first or sorted((k for k in cat["kinds"] if fits(state, rules, k)), key=lambda k: (_noise(state["seed"], 7001 + sum(map(ord, k)), day), k))
    for key in order[:max(cat["offer"], len(first))]:
        colour = law_colour(state, rules, key, bid)
        kind_ = cat["kinds"][key]
        name = watcher_names(state, rules, bid) if kind_.get("name") else carve_line(state, rules) if kind_.get("carve") else occasion(state, rules)["why"] if kind_.get("feast") else ""
        out.append(dict({"id": key, "law": key, "colour": colour}, **({"name": name} if name and kind_.get("name") else {}), **({"first": True} if first else {}), **({"work": True} if kind_.get("work") else {}),
                        **({"carve": name, "why": state["carve"]["why"], "on": state["carve"]["t"] // rules["day"] + 1} if kind_.get("carve") else {}), **({"occasion": name} if kind_.get("feast") else {}), **{w: law_text(rules, key, w, colour, name) for w in ("gist", "text", "does")}))
    old = sorted((leaning(state, rules, bot, k), k) for k, v in laws(state, rules).items() if k in cat["kinds"] and t - max(v["t"], v.get("voted", 0)) >= cat["again"] * rules["day"])
    if old and old[0][0] < 0.5 and not first:
        key = old[0][1]
        kept = laws(state, rules)[key]
        said = kept["text"].rstrip(".!")
        out = out[:cat["offer"] - 1] + [{"id": "drop:" + key, "drop": key, "colour": kept.get("colour", ""), "was": kept["text"], "gist": f"that the town give up one of its customs: “{kept['text']}”",
                                         "text": f"We give up our custom: “{said}.”", "does": law_text(rules, key, "does", kept.get("colour", ""), kept.get("name", ""))}]
    return out


def keen(state, rules, there, on, choose):
    """Who puts an evening's own matter before the town (`on`: tonight's offers): one of those who stand there and are
    for it, picked by `choose`; None when the evening has no matter of its own, or nobody is for it."""
    if not on or not on[0].get("first"):
        return None
    some = [b for b in there if max(leaning(state, rules, b, o["law"]) for o in on) >= 0.5]
    return choose(some) if some else None


def propose(state, rules):
    """What a town that asks no model proposes and decides at its assembly, by who they are: on an evening on which
    the world has customs on offer, one of those who stand there proposes the one it likes best, and the others say
    yes or no by their nature, with some chance in it. Returns the command (see `custom` in command()), or None."""
    cat, meet = since(rules, "laws", state["tick"]), state.get("assembly")
    if not cat or not meet or not meet["open"] or meet.get("kind") or meet.get("stranger") or meet.get("dispute") or meet.get("custom"):
        return None
    day, seed = state["tick"] // rules["day"], state["seed"]
    here = [b for b in grown(state, rules) if attending(state, b)]
    if len(here) < 2:
        return None
    who = here[int(_noise(seed, 7109, day) * len(here)) % len(here)]
    on = offers(state, rules, who["id"])
    if not on:
        return None
    who = keen(state, rules, here, on, lambda some: some[int(_noise(seed, 7109, day) * len(some)) % len(some)]) or who
    on = offers(state, rules, who["id"])
    like = lambda b, o: 1 - leaning(state, rules, b, o["drop"]) if o.get("drop") else leaning(state, rules, b, o["law"])
    mark = lambda o: sum(map(ord, o["id"]))
    best = max(on, key=lambda o: (like(who, o) + 0.3 * _noise(seed, 7127 + mark(o), day), o["id"]))
    yes, no = [who["id"]], []
    for b in here:
        if b is not who:
            (yes if _noise(seed, 7151 + int(b["id"][1:]), day * 31 + mark(best)) < like(b, best) else no).append(b["id"])
    return dict({"bot": who["id"], "custom": best["text"], "yes": yes, "no": no}, **({"drop": best["drop"]} if best.get("drop") else {"law": best["law"]}),
                **({"name": best["name"]} if best.get("name") else {}))


QUARREL, WORDS, MADE_UP = -0.12, -0.06, 0.08      # how far a talk moves two apart for it to be a quarrel, or to have left them on bad terms; and together, for them to have made up
CROSS, GRUDGES = -0.7, 2                          # how cross what one thinks of another has to be for it to be sore at it; and at how many it can be sore that way at once


def sore(bot, other: str) -> str:
    """Why this bot is sore at another one right now, in words ("it voted against its custom"); "" when it isn't."""
    hit = (bot.get("sore") or {}).get(other)
    return hit[0] if hit else ""


def stands(bot, other: str) -> str:
    """What another bot is to this one, as a word for the code: "foe" (can't stand), "sore", "stranger", "met",
    "known", "friend" or "close"."""
    bond = bot["bonds"].get(other, {"k": 0, "l": 0})
    if bond["l"] < -0.3:
        return "foe"
    if sore(bot, other):
        return "sore"
    if bond["k"] < 0.05:           # they have never talked (a talk is worth 0.06)
        return "stranger"
    if bond["k"] < 0.15:
        return "met"
    return "close" if bond["l"] > 0.7 else "friend" if bond["l"] > 0.4 else "known"


KNOWS = {"foe": "someone {he} can't stand", "sore": "someone {he} is sore at", "stranger": "a stranger", "met": "someone {he} has met",
         "known": "someone {he} knows", "friend": "a friend", "close": "a close friend"}


def knows(bot, other: str) -> str:
    """What another bot is to this one, in words ("someone she is sore at", "her mate")."""
    how = stands(bot, other)
    if bot.get("pair") == other:
        return botlib.fill("{his} mate" if how not in ("foe", "sore") else "{his} mate, whom {he} is sore at", bot)
    return botlib.fill(KNOWS[how], bot)


def _grudge(state, bot, other, why: str, like: float = 0.0):
    """Something `other` did has hurt `bot`: it is sore at it for a few days (or until they make up), and likes it less."""
    if other["id"] == bot["id"]:
        return
    bot.setdefault("sore", {})[other["id"]] = [why, state["tick"]]
    if like:
        bond = bot["bonds"].setdefault(other["id"], {"k": 0.0, "l": 0.0})
        bond["l"] = round(max(-1.0, min(1.0, bond["l"] + like)), 3)


def clean_name(text, most=40) -> str:
    """A name as a model gave it, without the quotation marks, full stops and line breaks models like to add."""
    text = " ".join(str(text or "").replace("“", " ").replace("”", " ").replace('"', " ").split())
    return text.strip(" .,:;!?'’*_-")[:most].strip()


def _most(state, rules, kind) -> int:
    """How many buildings of a kind a town of this size can use ("most" in the rules: a base, and so many per
    inhabitant). The world offers no more: a town of ten doesn't lay out fourteen fields."""
    base, per = rules["buildings"][kind].get("most", [99, 0])
    most = int(base + per * len(state["bots"]))
    if kind == "shelter" and since(rules, "houses", state["tick"]):        # shelters are for whoever has no house: beds for those, and two to spare
        housed = sum(1 for b in state["bots"].values() if b["home"] and (state["buildings"].get(b["home"]) or {}).get("kind") == "house")
        most = min(most, -(-(len(state["bots"]) - housed + 2) // rules["buildings"]["shelter"]["beds"]))
    return most


def _lacks(state, rules) -> list:
    """The kinds of building the town could still use, in the order of BUILDABLE."""
    have = {}
    for b in state["buildings"].values():
        have[b["kind"]] = have.get(b["kind"], 0) + 1
    for kind, _ in _claims(state):
        have[kind] = have.get(kind, 0) + 1
    done = {b["kind"] for b in state["buildings"].values() if b["done"]}
    now = age(state, rules)
    out = [k for k in BUILDABLE if k in rules["buildings"] and have.get(k, 0) < _most(state, rules, k) and all(n in done for n in rules["buildings"][k].get("needs", ()))
           and (not rules["buildings"][k].get("believers") or (lambda a, n: n > 0 and a / n >= rules["buildings"][k]["believers"])(*believers(state, rules)))
           and (not rules["buildings"][k].get("great") or wanted_work(state, rules) == k)
           and (not rules["buildings"][k].get("hard") or ills(state, rules))
           and rules["buildings"][k].get("age", 0) <= now and (not rules["buildings"][k].get("outpost") or since(rules, "outposts", state["tick"])) and (k != "pen" or (since(rules, "flocks", state["tick"]) and _beasts(state, "sheep") and not any(
               b["kind"] == "pen" and (not b["done"] or _pen_room(state, rules, b) > 0) for b in state["buildings"].values())))]      # (a pen where there are sheep; another one once every pen is full)
    span = since(rules, "bridges", state["tick"])      # a bridge, where the land has a place for one: one at a time
    if span and span.get("age", 0) <= now and all(n in done for n in span.get("needs", ())) and have.get("bridge", 0) < int(span["most"][0] + span["most"][1] * len(state["bots"])) \
            and not any(k == "bridge" for k, _ in _claims(state)) and not any(b["kind"] == "bridge" and not b["done"] for b in state["buildings"].values()) and _bridge_site(state, rules):
        out.append("bridge")
    return out


def lacking(b) -> dict:
    """The materials a building site still waits for (or a house that is being raised): {"wood": 7}. Empty once
    everything has been brought."""
    return {r: n for r, n in ((job_of(b) or {}).get("need") or {}).items() if n > 0}


def options(state, rules, bid) -> list:
    """Everything this bot could start now; a mind picks one. Each is {"id", "text", "group", "short", "brief"}: the
    texts are for a model to read. "group" is the kind of thing it is (several neighbours to talk to are one kind,
    "company"); "short" tells the options of one group apart, "brief" names it in a list."""
    bot = state["bots"][bid]
    if not free(bot):
        return []
    if bot.get("ill") and since(rules, "ills", state["tick"]):       # a fever: it lies down, eats, and little else
        return _sickbed(state, rules, bot)
    now = clock(state, rules)
    he = botlib.pro(bot)["he"]
    stage = botlib.stage(bot, state["tick"], rules)
    dist, _ = reach(state, rules, bot["pos"])
    w = state["size"][0]
    out = []
    storm = weather(state, rules)["sky"] == "storm"
    gives = {k: r["gives"] for k, r in rules["nodes"].items()}
    found = {}
    posts = outposts(state, rules)     # near an outpost more comes of the work: it is worth a longer walk
    reach_, pull = (rules["outposts"]["reach"], rules["outposts"]["pull"]) if posts else (0, 0)
    for key, n in state["nodes"].items():
        if n["stock"] > 0 and not (storm and n["kind"] == "fish"):       # nobody fishes in a storm
            x, _, y = key.partition(",")
            x, y = int(x), int(y)
            d = dist[y * w + x]
            res = gives[n["kind"]]
            by = bool(posts) and any(k == n["kind"] and abs(q[0] - x) <= reach_ and abs(q[1] - y) <= reach_ for q, k in posts)
            felled = 6 if n.get("fallen") else 0       # (a tree the storm felled: quick work, worth a longer walk)
            if d >= 0 and (res not in found or (d - (pull if by else 0) - felled, y, x) < found[res][:3]):
                found[res] = (d - (pull if by else 0) - felled, y, x, d, by)
    lacks = _lacks(state, rules)
    for res in GATHERED:
        if res not in found or room(rules, bot, res) <= 0 or (res != "food" and not _useful(state, rules, bot, res, lacks)):
            continue                   # nothing of it near, no room for it, or no use for it
        spot, d = [found[res][2], found[res][1]], found[res][3]
        kind = state["nodes"][f"{spot[0]},{spot[1]}"]["kind"]
        what = f"{rules['nodes'][kind]['text']} {d} steps away" + (f", out by the {next(k for k in BUILDABLE if (rules['buildings'].get(k) or {}).get('outpost') == kind)}, where more comes of it" if found[res][4] else "")
        if state["nodes"][f"{spot[0]},{spot[1]}"].get("fallen"):
            what = f"cut up a tree the storm felled, {d} steps away (quick work)"
        # what it is good for: a creature knows that the shelter being built waits for wood, and what stone could become
        waits = [f"the {b['kind'].replace('_', ' ')} being {'raised' if b['done'] else 'built'} still needs {lacking(b)[res]} {res}" for b in sorted(state["buildings"].values(), key=lambda b: b["id"])
                 if res in lacking(b)]
        waits += [f"the town wall still needs {p['need'][res]} {res}" for _, p in _wall_open(state, rules) if p["need"].get(res, 0) > 0 and p.get("begun")]
        uses = [f"a {k.replace('_', ' ')}" for k in lacks if res in cost_of(state, rules, k)]
        becomes = {"reeds": "cloth, and cloth clothes", "clay": "bricks", "ore": "iron, and iron tools that last", "herbs": "a remedy against fever"}.get(res)
        brief = what + (f" ({waits[0]})" if waits else f" (the town needs {res} for {' and '.join(uses[:3])})" if uses else f" ({res} becomes {becomes})" if becomes else "")
        out.append({"id": f"gather:{res}", "text": f"{what} to get {res}", "spot": spot, "group": "material" if res in MATERIALS else res, "short": brief if res in MATERIALS else what, "brief": brief})
    if bot["pack"].get("food", 0) > 0:
        out.append({"id": "eat", "text": f"eat now from the {bot['pack']['food']} food {he} carries", "group": "eat"})
    stores = _stores(state)
    if stores:
        # (On the device a town with a store made every fourth choice a walk to it: one piece of food brought, three fetched, and
        # back again. So: food is fetched by whoever has hardly any, and goods are brought by whoever really carries some.)
        keep = since(rules, "stores", state["tick"])
        if any(s["goods"].get("food", 0) > 0 for s in stores) and room(rules, bot, "food") > 0 and (not keep or bot["pack"].get("food", 0) < keep["fetch_below"]):
            out.append({"id": "take:food", "text": "fetch food from the store", "group": "food", "short": "fetch some from the town's store", "brief": "fetch some from the town's store"})
        fits = any(n - (2 if r == "food" else 0) > 0 and any(_room(rules, s, r) > 0 for s in stores) for r, n in bot["pack"].items())
        worth = load(bot) >= keep["bring"] or bot["pack"].get("food", 0) >= keep["bring_food"] if keep else sum(bot["pack"].values()) > 2
        if fits and worth:
            out.append({"id": "store", "text": f"bring what {he} carries to the town's store, keeping two food", "group": "store"})
    out.append({"id": "rest", "text": "go home and sleep" if bot["home"] else "lie down and sleep under the open sky", "group": "sleep"})
    meet = state.get("assembly")
    if meet and (meet.get("kind") != "funeral" or bid in meet.get("invited", ())) and bid not in meet.get("far", ()):       # the bell has rung: whether to go is everyone's own choice (whoever was too far out to hear it knows nothing of it)
        spot = _standing(state, rules, bot, dist)
        if spot and (dist[spot[1] * w + spot[0]] >= 0 or _towards(state, rules, bot["pos"], spot)):
            say, why = gathering(meet, bot)
            out.append({"id": "attend", "text": f"go to {say}: {why}", "group": "attend", "spot": spot, "short": say, "brief": f"{say}: {why}"})
    others = [o for o in sorted(state["bots"].values(), key=lambda o: o["id"]) if o["id"] != bid] + [g for _, g in sorted((state.get("guests") or {}).items()) if g["here"] and not g.get("leaving")]
    near = []
    for o in others:
        d = dist[o["pos"][1] * w + o["pos"][0]]
        if _within_call(o, d):
            near.append((d, o["id"], o))
    again, talks = rules.get("talk_again", 0), 0
    apart = law(state, rules, "apart") if since(rules, "ills", state["tick"]) else None
    for d, _, o in sorted(near, key=lambda x: (not x[2].get("guest"), x[0], x[1]))[:6]:       # (whoever is here from elsewhere first: among many neighbours it would not be offered at all)
        rel, how = knows(bot, o["id"]), stands(bot, o["id"])
        if o.get("guest"):             # whoever comes from elsewhere: said so, whatever else one makes of them
            rel = guest_is(o)
        if o.get("ill") and since(rules, "ills", state["tick"]):       # (a fever is caught from one another: it is said, and a town that keeps its ill apart does not walk up to them)
            rel += ", who has a fever"
        just = state["tick"] - bot.get("met", {}).get(o["id"], -10 ** 9) < again      # two who have just talked don't walk up to each other again right away
        if not just and talks < 4 and not (apart and o.get("ill")):
            talks += 1
            # (asked on the device with 30 choices of a town: "someone it is sore at" was gone to with odds of 0.25, by chance
            # alone it would have been 0.42; "a bone to pick with" with 0.32. Whoever is sore stays away a little, not for good.)
            whom = botlib.fill("someone {he} has a bone to pick with", bot) if how == "sore" else rel
            out.append({"id": f"talk:{o['id']}", "text": f"go and talk with {o['name']}, {whom}, {d} steps away", "group": "company",
                        "short": f"{o['name']}, {whom}, {d} steps away", "brief": f"{o['name']} ({whom})"})
        if bot["pack"].get("food", 0) >= 3 and o["hunger"] > 55 and room(rules, o, "food") >= 2 and how != "foe":
            out.append({"id": f"give:{o['id']}", "text": f"give two food to {o['name']}, who is hungry", "group": "give", "short": o["name"], "brief": o["name"]})
        if stage == "adult" and not o.get("guest") and botlib.stage(o, state["tick"], rules) == "adult" and _can_raise(state, rules, bot, o):
            out.append({"id": f"raise:{o['id']}", "text": f"raise a child together with {o['name']}", "group": "family", "short": o["name"], "brief": o["name"]})
        if stage != "child" and not o.get("guest") and botlib.stage(o, state["tick"], rules) != "child" and _can_wed(state, rules, bot, o):
            text = f"ask {o['name']}, {rel}, to share a roof from now on as a pair, and to be wed before the town"
            out.append({"id": f"wed:{o['id']}", "text": text, "group": "wed", "short": f"{o['name']}, {rel}", "brief": o["name"]})
        work = lesson(state, rules, bot, o) if stage != "child" and not just else ""
        if work:                       # someone young, and something this one is skilled at: it can show how it is done
            trade = rules["skills"]["trades"][work]
            text = f"show {o['name']}, who is young, how the work of a {trade} is done: {bot['name']} is {level(rules, bot, work)[1] or 'practised'} at it, and {o['name']} learns it sooner that way"
            out.append({"id": f"teach:{o['id']}", "text": text, "group": "teach", "short": f"{o['name']}: the work of a {trade}", "brief": f"{o['name']} (the work of a {trade})", "work": work})
    if stage != "child":
        for b in sorted(state["buildings"].values(), key=lambda b: b["id"]):
            what = b["kind"].replace("_", " ")
            job = job_of(b)
            by = state["bots"].get(job.get("by")) if job and job.get("by") != bid else None
            hard = by and stands(bot, by["id"]) in ("foe", "sore")      # whose work it would be helping
            whose = f", which {by['name']} laid out, {knows(bot, by['id'])}" if hard and not b["done"] else ""
            if b["kind"] == "house" or lives.own_work(rules, b["kind"]):       # a house is somebody's: "Mina's house", "her own house"; so is somebody's own work
                mine = bid in (b.get("owners") or ())
                names = [state["bots"][o]["name"] for o in b.get("owners") or () if o in state["bots"]]
                noun = "house" if b["kind"] == "house" else lives.NAMES[b["kind"]]
                what = f"{botlib.pro(bot)['his']} own {noun}" if mine else f"{names[0]}'s {noun}" if names else f"the {noun} nobody owns"
                whose = f" ({by['name']} is {knows(bot, by['id'])})" if hard and not mine else ""
            if job:
                need = lacking(b)
                own = lives.own_work(rules, b["kind"])
                the = "" if b["kind"] == "house" or own else "the "
                group = "home" if b["kind"] == "house" and bid in (b.get("owners") or ()) else "ambition" if own and bid in (b.get("owners") or ()) else "work"
                if need:           # a site waits for its materials first: whoever has some can bring them
                    has = [r for r in sorted(need) if _have(state, bot, r) > 0]
                    if has:
                        text = f"bring {' and '.join(has)} to {the}{what}, which is being {'raised' if b['done'] else 'built'}{whose}" if b["kind"] == "house" or own else \
                            f"bring {' and '.join(has)} to the {what}, which the flood has damaged and which is being mended" if job.get("mend") else \
                            f"bring {' and '.join(has)} to the {what} that is being built{whose}"
                        out.append({"id": f"help:{b['id']}", "text": text, "group": group, "short": text, "brief": text})
                else:
                    part = int(100 * job["progress"] / work_of(rules, b))
                    text = f"mend the {what}, which the flood has damaged" if job.get("mend") else \
                        f"work on raising {what}{whose}" if b["done"] else f"work on {what}, which is unfinished{whose}" if b["kind"] == "house" or own else f"work on the unfinished {what}{whose}"
                    out.append({"id": f"help:{b['id']}", "text": text, "group": group, "short": text.replace(whose, "") + f" ({part}% done){whose}" if whose else f"{text} ({part}% done)",
                                "brief": f"{text} ({part}% done)" if group == "home" else text})
            elif b["kind"] == "field" and (b.get("ready") or not b.get("planted")) and not now["season"] == "winter":
                if b.get("ready") and room(rules, bot, "food") <= 0 and not any(_room(rules, s, "food") > 0 for s in stores):
                    continue           # nowhere to put a harvest: it stays on the field
                if upon(state, rules, "flood") and tuple(b["pos"]) in shore(state, rules):
                    continue           # (it stands under water: nothing is sown there until the flood has gone)
                job = "harvest a ripe field" if b.get("ready") else "sow an empty field"
                out.append({"id": f"farm:{b['id']}", "text": job, "group": "field", "short": job, "brief": job})
        own = ("house", "wall")        # (a house is its builder's own affair, and the wall a work beside everything else: neither holds up what the town builds)
        open_sites = sum(1 for b in state["buildings"].values() if not b["done"] and b["kind"] not in own) + sum(1 for k, _ in _claims(state) if k not in own)
        land = land_of(state, rules)
        for kind in _lacks(state, rules):
            rule, cost = rules["buildings"][kind], cost_of(state, rules, kind)
            if land and open_sites < 2 and any(_have(state, bot, r) > 0 for r in cost) and kind != "bridge" and not rule.get("outpost") and not rule.get("great"):
                count = sum(1 for b in state["buildings"].values() if b["kind"] == kind)
                takes = " and ".join(f"{n} {r}" for r, n in cost.items())
                for p in _places(state, rules, kind):           # (in a world of 8.0 the builder chooses where: two or three places, each in words)
                    out.append({"id": f"build:{kind}@{p['pos'][0]},{p['pos'][1]}", "text": f"start building {rule['text']}, {p['why']} (the town has {count})", "group": "build",
                                "short": f"{rule['text']}, {p['why']} (it takes {takes}; the town has {count or 'none'})", "brief": f"a {kind.replace('_', ' ')}",
                                "spot": p["pos"], "lean": p["lean"]})
                continue
            if open_sites < 2 and any(_have(state, bot, r) > 0 for r in cost) and _site_for(state, rules, kind):
                count = sum(1 for b in state["buildings"].values() if b["kind"] == kind)
                takes = " and ".join(f"{n} {r}" for r, n in cost.items())       # it brings what it has; the town brings the rest
                text = rule["text"]
                if kind == "bridge":       # where it leads, and what that is good for
                    site = _bridge_site(state, rules)
                    n = len(site["span"])
                    text = f"a bridge across {n} tile{'s' if n > 1 else ''} of water, " + ("to land nobody has ever set foot on: there is more to find there" if site["to"] == "island" else
                                                                                         f"which saves everyone a walk of {site['saves']} steps round the water")
                out.append({"id": f"build:{kind}", "text": f"start building {text} (the town has {count})", "group": "build",
                            "short": f"{text} (it takes {takes}; the town has {count or 'none'})", "brief": f"a {kind.replace('_', ' ')}"})
        out += _own_options(state, rules, bot, dist)
        out += _care(state, rules, bot, dist)
        for b in sorted((b for b in state["buildings"].values() if b.get("fire")), key=lambda b: b["id"]):       # something burns: water puts it out
            d = dist[b["pos"][1] * w + b["pos"][0]]
            if d >= 0:
                names = [state["bots"][o]["name"] for o in b.get("owners") or () if o in state["bots"]]
                what = (f"{botlib.pro(bot)['his']} own house" if bid in (b.get("owners") or ()) else f"{names[0]}'s house" if names else "a house") if b["kind"] == "house" else f"the {b['kind'].replace('_', ' ')}"
                well = any(q["kind"] == "well" and q["done"] for q in state["buildings"].values())
                text = f"fetch water{' from the well' if well else ''} and put out the fire at {what}, {d} steps away: it burns, and left alone it burns to the ground"
                out.append({"id": f"douse:{b['id']}", "text": text, "group": "fire", "short": text, "brief": f"put out the fire at {what}"})
    ways = since(rules, "trails", state["tick"])
    if ways and stage != "child" and age(state, rules) >= ways["pave"].get("age", 0) and _have(state, bot, "stone") >= ways["pave"]["stone"] and _may_pave(state, rules):
        paved, under = state.get("paved") or {}, _under(state, rules)
        deep = sorted((-wear, k) for k, wear in (state.get("trails") or {}).items() if wear >= ways["road"] and k not in paved and k not in under)
        deep = [[int(k.partition(",")[0]), int(k.partition(",")[2])] for _, k in deep[:12]]      # of the stretches trodden deepest, the nearest
        spot, d = _nearest(state, dist, deep)
        if spot:                   # a trail trodden deep can be paved: stone by stone
            text = f"pave the most trodden trail with stone, {d} steps away ({len(deep)} stretches of it are worn deep): on a paved path everyone walks quicker, in forest and over rock too"
            out.append({"id": "pave", "text": text, "group": "work", "spot": spot, "short": text, "brief": "pave the most trodden trail with stone"})
    if bot.get("gift") and bot.get("gift_for") in state["bots"]:      # what it made for someone and hasn't handed over yet (something came between)
        o = state["bots"][bot["gift_for"]]
        if dist[o["pos"][1] * w + o["pos"][0]] >= 0 and not (o["task"] and o["task"]["kind"] in ("rest", "raise", "attend")):
            text = f"bring {o['name']} the {bot['gift'][0]} {he} made for {botlib.pro(o)['him']}"
            out.append({"id": f"give:{o['id']}", "text": text, "group": "give", "short": text, "brief": text, "thing": bot["gift"][0]})
            out[:] = [x for i, x in enumerate(out) if x["id"] != f"give:{o['id']}" or i == len(out) - 1]      # (not also as a gift of food)
    for mid, text, place in _making(state, rules, bot):        # something to make, where the town has the workplace and the materials for it
        b = state["buildings"][place]
        if dist[b["pos"][1] * w + b["pos"][0]] >= 0 or _towards(state, rules, bot["pos"], b["pos"]):
            out.append({"id": mid, "text": text, "group": "make", "short": text, "brief": text.split(":")[0], "place": place})
    stroll = since(rules, "walks", state["tick"])      # (in a town on the device every fifth choice was a walk, once the store was no longer the thing to do)
    places = since(rules, "marks", state["tick"])
    if not stroll or state["tick"] - bot.get("walked", -10 ** 9) >= stroll["again"]:
        rested = places and state["tick"] - bot.get("looked", -10 ** 9) >= places.get("walk_again", 0)       # (a long walk to look around is not for every day: on the device it drew nine of ten at once)
        far = _unseen(state, rules, bot["pos"]) if rested and stage != "child" else None
        if far:                        # where nobody has looked around yet: a walk with a point
            way = compass(bot["pos"], far)
            text = f"walk off {'to the ' + way if way else 'a little way'} and look around where nobody has looked yet: there may be something to find"
            out.append({"id": "explore", "text": text, "group": "explore", "spot": far, "short": text, "brief": text})
        else:
            out.append({"id": "explore", "text": "walk off and look around", "group": "explore"})
    for m in found_places(state) if places and stage != "child" else ():      # the places the town knows of: each is good for something
        k, (x, y), mid = place_rule(rules, m["kind"]), m["pos"], m["id"]
        d = dist[y * w + x]
        if d < 0:
            continue                   # further than one walks in one go
        called, text, brief = mark_name(rules, m), "", ""
        fresh = state["tick"] - (bot.get("been") or {}).get(mid, -10 ** 9) >= places["again"]
        if m["kind"] == "spring" and (fresh or (bot.get("feel") or [""])[0] in ("freezing", "soaked")):
            text = f"bathe in {called}, {d} steps away: the warm water takes the cold and the wet out of the bones, and whoever has bathed there is rested and glad"
            brief = f"bathe in {called} ({d} steps away), which warms and rests"
        elif m["kind"] == "greattree" and fresh:
            text = f"sit a while under {called}, {d} steps away: a quiet place, and whoever has sat there is glad of it"
            brief = f"sit a while under {called} ({d} steps away)"
        elif m["kind"] == "crag" and (fresh or (wolf_weather(state, rules) and state["tick"] - (bot.get("been") or {}).get(mid, -10 ** 9) >= 240)):
            cold = wolf_weather(state, rules)      # (what it is good for today is said where the first question reads it, too)
            text = f"climb {called}, {d} steps away, and look out over the land: " + ("on a winter's day a pack of wolves is seen from up there hours before dark" if cold else
                                                                                         "from up there one sees further than anyone has walked")
            brief = f"climb {called} ({d} steps away) " + ("to see whether wolves will come tonight" if cold else "and look out over the land")
        elif k.get("node") and (state["nodes"].get(f"{x},{y}") or {}).get("stock", 0) > 0 and room(rules, bot, rules["nodes"][k["node"]]["gives"]) > 0 and m["kind"] == "beetree":
            text = f"take honey from {called}, {d} steps away: {rules['nodes'][k['node']]['per']} food at a time, and it comes back"
            brief = f"take honey from {called} ({d} steps away)"
        elif m["kind"] in places_mod.KINDS:      # (more places, engine 32) the ruins, the waterfall, the cave, the lily pond
            text, brief = places_mod.outing(state, rules, bot, m, called, d, fresh)
        if text:
            out.append({"id": f"outing:{mid}", "text": text, "group": "place", "spot": [x, y], "short": text, "brief": brief})
    ask = wish_for(state, rules, bot) if stage != "child" else ""
    if ask:                            # whoever believes may ask for what the town is short of: at the shrine, or by the fire where there is none
        shrine = next((b for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["kind"] == "shrine" and b["done"]), None)
        spot = _beside(state, rules, dist, shrine["pos"] if shrine else hearth(state))
        if spot:
            text = f"ask {whoever(state)} for {watcher(state, rules)['wish']['kinds'][ask]}, aloud, {'at the shrine' if shrine else 'by the fire'}"
            out.append({"id": f"wish:{ask}", "text": text, "group": "wish", "spot": spot, "short": text, "brief": text})
    out += lives.options(state, rules, bot, dist)          # (lives of their own: toward what it has set its heart on, fruit, free time)
    out += tales.options(state, rules, bot, dist)          # (something happens every day: what it can do about what is going on)
    out.append({"id": "idle", "text": "stay here a while and do nothing in particular", "group": "idle"})
    quiet = no_work(state, rules)      # a day of rest, or after dark in a town that lays its work down then: none of that is on offer
    return [o for o in out if not _laid_down(o, quiet)] if quiet else out


def _within_call(other, d) -> bool:
    """Can someone who stands `d` steps from `other` walk up to it for a talk, a gift or a child: near enough, and the
    other neither asleep, raising a child nor standing at the assembly?"""
    return 0 <= d <= 25 and not (other["task"] and other["task"]["kind"] in ("rest", "raise", "attend"))


def _late(state, rules, bot, intent):
    """A choice that is not among what the world offers this bot now, but was a moment ago, and can still be carried
    out: to walk up to a neighbour (for a talk, with food for one who is hungry, to raise a child). Returns it as an
    option, or None.

    A mind answers a little after it was asked (on a Tiiny a second or two: two to four world minutes at four times
    the usual speed), and the world offers only the nearest six to talk to, four of them at the most. In a town of
    twenty that list changes from minute to minute, so one chosen talk in six was no longer on it when the answer
    came, though the neighbour stood a few steps away: refused, and the chooser stood thirteen more minutes to be
    asked again. The world now looks at whether the two can still meet, not at whether it would offer it again."""
    kind, _, oid = intent.partition(":")
    other = anyone(state, oid)
    if kind not in ("talk", "give", "raise") or not other or other is bot or not free(bot):
        return None
    if other.get("guest") and not (other.get("here") and not other.get("leaving")):
        return None
    t, w = state["tick"], state["size"][0]
    dist, _ = reach(state, rules, bot["pos"])
    if not _within_call(other, dist[other["pos"][1] * w + other["pos"][0]]):
        return None
    if kind == "talk":
        return {"id": intent, "group": "company"} if t - bot.get("met", {}).get(oid, -10 ** 9) >= rules.get("talk_again", 0) else None
    if kind == "give":
        if bot.get("gift") and bot.get("gift_for") == oid and not other.get("guest"):       # what it made for that one
            return {"id": intent, "group": "give", "thing": bot["gift"][0]}
        ok = bot["pack"].get("food", 0) >= 3 and other["hunger"] > 55 and room(rules, other, "food") >= 2 and stands(bot, oid) != "foe"
        return {"id": intent, "group": "give"} if ok else None
    grown = lambda b: botlib.stage(b, t, rules) == "adult"
    return {"id": intent, "group": "family"} if not other.get("guest") and grown(bot) and grown(other) and _can_raise(state, rules, bot, other) else None


def wolf_weather(state, rules) -> bool:
    """Is it the afternoon of a winter's day on which a pack could come at nightfall: the hours in which it can be
    seen from the crag, with time left to be home before dark?"""
    now = clock(state, rules)
    rule = since(rules, "wolves", state["tick"])
    return bool(rule) and rule.get("kind") in rule["chance"] and now["season"] == "winter" and rules["day"] // 2 <= now["minute"] < rules["night"][0] - 180


def warned(state, rules) -> str:
    """Whoever saw a pack from the crag today, while it has not come yet ('' when nobody did)."""
    due = state.get("wolves_due") or {}
    return due.get("seen", "") if due.get("day") == clock(state, rules)["day"] and not _beasts(state, "wolf") else ""


def _own_options(state, rules, bot, dist) -> list:
    """What a grown inhabitant can do for a home of its own, and for the town's wall: build a house, move into one
    that stands empty, raise its house by a step; plan the wall, work on it."""
    t, bid, out = state["tick"], bot["id"], []
    p, w = botlib.pro(bot), state["size"][0]
    done = {b["kind"] for b in state["buildings"].values() if b["done"]}
    now = age(state, rules)
    rule = since(rules, "houses", t)
    if rule:
        mine, mate = house_of(state, bot), partner(state, bot)
        theirs = house_of(state, mate) if mate else None
        if mine:
            step = _next_level(state, rules, mine)
            held = _town_needs(state, rules) if step else {}       # (bricks the smithy or a tower waits for are not for a private wall)
            if step and any(_have(state, bot, r) > 0 for r in step["cost"]) and all(_have(state, bot, r) - held.get(r, 0) >= n for r, n in step["cost"].items() if r in MADE):
                takes = " and ".join(f"{n} {r}" for r, n in step["cost"].items())
                text = f"raise {p['his']} house: {step['text']} (it takes {takes}): {botlib.fill(step['good'], bot)}"
                out.append({"id": f"improve:{mine['id']}", "text": text, "group": "home", "short": text, "brief": f"raise {p['his']} own house by a step ({step['text']}): {botlib.fill(step['good'], bot)}"})
        elif not theirs and rule.get("age", 0) <= now and all(n in done for n in rule.get("needs", ())) and not (mate and mate["task"] and mate["task"]["kind"] == "found" and mate["task"]["arg"] == "house"):
            empty = next((state["buildings"][k] for k in sorted(state["buildings"]) if state["buildings"][k]["kind"] == "house" and state["buildings"][k]["done"]
                          and not [o for o in state["buildings"][k].get("owners") or () if o in state["bots"]]), None)
            sites = sum(1 for b in state["buildings"].values() if b["kind"] == "house" and not b["done"]) + sum(1 for k, _ in _claims(state) if k == "house")
            who = f"{p['himself']} and {mate['name']}" if mate else p["himself"]
            if empty and (dist[empty["pos"][1] * w + empty["pos"][0]] >= 0 or _towards(state, rules, bot["pos"], empty["pos"])):
                text = f"move into the house that stands empty: a home for {who}, where {p['he']} rests better than in a shelter"
                out.append({"id": f"move:{empty['id']}", "text": text, "group": "home", "short": text, "brief": f"move into the house that stands empty, a home for {who}"})
            elif not empty and sites < rule.get("open", 2) and any(_have(state, bot, r) > 0 for r in rules["buildings"]["house"]["cost"]) and land_of(state, rules):
                takes = " and ".join(f"{n} {r}" for r, n in rules["buildings"]["house"]["cost"].items())
                for pl in _places(state, rules, "house", by=bot):       # (in a world of 8.0: where, of two or three places)
                    text = f"build a house for {who} {pl['why']} (it takes {takes}): a home of {p['his']} own, where {p['he']} rests better than in a shelter, and which can be made finer later"
                    out.append({"id": f"build:house@{pl['pos'][0]},{pl['pos'][1]}", "text": text, "group": "home", "short": f"a house {pl['why']}", "spot": pl["pos"], "lean": pl["lean"],
                                "brief": f"build a house for {who}: a home of {p['his']} own, where {p['he']} rests better than in a shelter"})
            elif not empty and sites < rule.get("open", 2) and any(_have(state, bot, r) > 0 for r in rules["buildings"]["house"]["cost"]):
                spot = _site_for(state, rules, "house", by=bot)
                if spot:
                    takes = " and ".join(f"{n} {r}" for r, n in rules["buildings"]["house"]["cost"].items())
                    text = f"build a house for {who} (it takes {takes}): a home of {p['his']} own, where {p['he']} rests better than in a shelter, and which can be made finer later"
                    out.append({"id": "build:house", "text": text, "group": "home", "short": text, "spot": spot,
                                "brief": f"build a house for {who}: a home of {p['his']} own, where {p['he']} rests better than in a shelter"})
    rule = since(rules, "wall", t)
    if rule and not state.get("wall") and rule.get("age", 0) <= now and not any(k == "wall" for k, _ in _claims(state)) and _have(state, bot, "stone") > 0:
        key = ("plan", state["seed"], hash(tuple(state["rows"])), t // rules["day"], tuple(sorted((b["pos"][0], b["pos"][1]) for b in state["buildings"].values())), len(_claims(state)))
        hit = _memo.get("plan")
        if not hit or hit[0] != key:               # (looked at by everyone, every time they choose: worked out once a day, and when something new stands)
            hit = _memo["plan"] = (key, _plan_wall(state, rules))
        plan = hit[1]
        if plan:
            text = (f"mark out a wall round the town, with towers and gates ({len(plan['parts'])} parts, built one after the other): the work of many days, "
                    "and behind a closed wall no storm undoes what is being built")
            out.append({"id": "build:wall", "text": text, "group": "build", "short": text, "brief": "a wall round the town", "spot": plan["parts"][0]["tiles"][0]})
    flocks = since(rules, "flocks", t)
    pens = [b for b in (state["buildings"][k] for k in sorted(state["buildings"])) if b["kind"] == "pen" and b["done"]] if flocks else []
    if pens:
        wild = [s for s in _beasts(state, "sheep") if not s.get("pen") and not s.get("with")]
        pen = next((b for b in pens if _pen_room(state, rules, b, herd=True) > 0), None)
        if wild and pen and not any(o["task"] and o["task"]["kind"] == "herd" for o in state["bots"].values()):
            s0 = min(wild, key=lambda s: (abs(s["flock"][0] - bot["pos"][0]) + abs(s["flock"][1] - bot["pos"][1]), s["id"]))
            if _towards(state, rules, bot["pos"], s0["flock"]) or bot["pos"] == s0["flock"]:
                far = abs(s0["flock"][0] - bot["pos"][0]) + abs(s0["flock"][1] - bot["pos"][1])
                text = f"go and herd the wild sheep home to the pen (they graze about {far} steps away): they give wool for cloth, and in spring there are lambs"
                out.append({"id": f"herd:{pen['id']}", "text": text, "group": "work", "short": text, "brief": "herd the wild sheep home to the pen", "spot": list(s0["flock"])})
        for pen in pens:
            woolly = sum(1 for s in _beasts(state, "sheep") if s.get("pen") == pen["id"] and s["wool"] <= t)
            if woolly and (dist[pen["pos"][1] * w + pen["pos"][0]] >= 0 or _towards(state, rules, bot["pos"], pen["pos"])):
                text = f"shear the sheep in the pen ({woolly} have wool): wool becomes cloth at the weaver's, quicker than reeds do"
                out.append({"id": f"shear:{pen['id']}", "text": text, "group": "work", "short": text, "brief": "shear the sheep in the pen"})
                break
    ahead = bool(warned(state, rules)) and clock(state, rules)["minute"] >= rules["night"][0] - 120       # a pack was seen from the crag: from the evening on someone can stand ready
    turn = bid in watch_turn(state, rules)         # (or it is this one's night at the tower, by the town's custom)
    if since(rules, "wolves", t) and (ahead or turn or any(not q["full"] for q in _beasts(state, "wolf"))):       # a pack is about: someone can keep watch at a tower, if one stands
        towers = [q["tiles"][0] for q in (state.get("wall") or {}).get("parts", ()) if q["kind"] == "tower" and q["done"]]
        if towers and not any(o["task"] and o["task"]["kind"] == "watch" for o in state["bots"].values()):
            spots = [[x + dx, y + dy] for x, y in towers for dx, dy in SIDES if 0 <= x + dx < w and 0 <= y + dy < state["size"][1]]
            spot, _ = _nearest(state, dist, spots)
            if spot:
                text = "keep watch at the tower: wolves turn back from a town that is watched, and then its sheep and its store are safe and everyone can sleep"
                if ahead:
                    text = "keep watch at the tower tonight: a pack was seen coming from the crag, and wolves turn back at once from a town that stands ready"
                elif turn and not _beasts(state, "wolf"):
                    text = f"keep watch at the tower tonight: it is {p['his']} turn by the town's custom, and wolves turn back at once from a town that stands ready"
                brief = ("go and keep watch at the tower tonight: a pack was seen coming from the crag, and wolves turn back from a town that stands ready" if ahead else
                         f"go and keep watch at the tower tonight: it is {p['his']} turn, by the town's custom" if turn and not _beasts(state, "wolf") else
                         "go and keep watch at the tower, so that the wolves turn back and leave the town's sheep and its store alone")
                out.append({"id": "watch", "text": text, "group": "watch", "short": text, "brief": brief, "spot": spot})
    best = None
    for i, part in _wall_open(state, rules):       # the wall: the nearest part it can do something for
        need = {r: n for r, n in part["need"].items() if n > 0}
        has = [r for r in sorted(need) if _have(state, bot, r) > 0]
        if need and not has:
            continue                               # it waits for materials this one hasn't got
        x, y = part["tiles"][0]
        d = dist[y * w + x]
        if d < 0 and not _towards(state, rules, bot["pos"], [x, y]):
            continue
        if best is None or (d if d >= 0 else 10 ** 6, i) < best[0]:
            best = ((d if d >= 0 else 10 ** 6, i), i, part, has)
    if best:
        _, i, part, has = best
        parts = state["wall"]["parts"]
        what, stand = rules["wall"][part["kind"]]["text"], sum(1 for q in parts if q["done"])
        text = (f"bring {' and '.join(has)} to the town wall, where {what} is being built" if has else f"work on the town wall: {what}, {int(100 * part['progress'] / part['work'])}% done")
        out.append({"id": f"wall:{i}", "text": f"{text} ({stand} of its {len(parts)} parts stand)", "group": "work", "short": f"{text} ({stand} of its {len(parts)} parts stand)",
                    "brief": f"bring {' and '.join(has)} to the town wall" if has else "work on the town wall"})
    return out


def _can_raise(state, rules, a, b) -> bool:
    c = rules["child"]
    if a.get("sex") and a.get("sex") == b.get("sex") and not (kin(state, rules) and a.get("pair") == b["id"]):       # a she and a he; or two who are wed, whatever they are
        return False
    if any(x.get("pair") in state["bots"] and x["pair"] != y["id"] for x, y in ((a, b), (b, a))):      # and whoever is a pair with someone raises children with that one
        return False
    cool = c["cooldown_days"] * rules["day"]
    bond = a["bonds"].get(b["id"], {"k": 0, "l": 0})
    if bond["l"] < c["min_bond"] or bond["k"] < 0.5 or state["tick"] - a["last_child"] < cool or state["tick"] - b["last_child"] < cool:
        return False
    if state["tick"] - a.get("asked", {}).get(b["id"], -10 ** 9) < rules["day"]:   # turned down: not again today
        return False
    pace = (since(rules, "choices", state["tick"]) or {}).get("child_days", 0)      # and in a town the question is put only every few days, whoever puts it to whom
    if pace and state["tick"] - state.get("child_asked", -10 ** 9) < pace * rules["day"]:
        return False
    if a["pack"].get("food", 0) + b["pack"].get("food", 0) + sum(s["goods"].get("food", 0) for s in _stores(state)) < c["food"]:
        return False
    coming = sum(1 for o in state["bots"].values() if o["task"] and o["task"]["kind"] == "raise" and not o["task"].get("second"))      # children already on the way
    kind = lambda hid: (state["buildings"].get(hid) or {}).get("kind")
    beds = sum(rules["buildings"]["shelter"]["beds"] for h in state["buildings"].values() if h["kind"] == "shelter" and h["done"]) \
        - sum(1 for o in state["bots"].values() if o["home"] and kind(o["home"]) != "house")
    for hid in sorted({x["home"] for x in (a, b) if x["home"] and kind(x["home"]) == "house"}):       # and the beds that are free in a house of their own
        beds += rules["buildings"]["house"]["beds"] - sum(1 for o in state["bots"].values() if o["home"] == hid)
    return len(state["bots"]) + coming < town_most(state, rules) and beds - coming > 0 and _bed_for_child(state, rules, a, b) is not None


def _bed_for_child(state, rules, a, b):
    """The shelter a child of these two would sleep in: with one of its parents if there is room, else wherever in
    the town a bed is free. None when every bed is taken: a town grows only as far as it has built."""
    homes = [x["home"] for x in (a, b)]
    for hid in sorted(homes, key=lambda hid: (state["buildings"].get(hid) or {}).get("kind") != "house"):      # (a house of their own before a bed in the shelter)
        if _free_bed(state, rules, hid):
            return hid
    for h in sorted(state["buildings"].values(), key=lambda h: h["id"]):
        if h["kind"] == "shelter" and h["done"] and _free_bed(state, rules, h["id"]):
            return h["id"]
    return None


def _free_bed(state, rules, hid) -> bool:
    home = state["buildings"].get(hid) if hid else None
    return bool(home) and sum(1 for o in state["bots"].values() if o["home"] == hid) < rules["buildings"][home["kind"]].get("beds", 0)


def _spend(state, bot, res, n):
    take = min(n, bot["pack"].get(res, 0))
    if take:
        bot["pack"][res] -= take
        if not bot["pack"][res]:
            del bot["pack"][res]
    for s in _stores(state):
        if take >= n:
            break
        got = min(n - take, s["goods"].get(res, 0))
        if got:
            s["goods"][res] -= got
            take += got


# -- carrying out a choice ---------------------------------------------------------------------------------------------
def command(state, rules, cmd: dict) -> list:
    """Carry out what a mind decided. A choice: {"bot", "intent"} with an id from options(); one that isn't possible
    (any more) is refused with a "refused" event and the world stays as it was. And what a mind puts into words:
      {"bot", "say", "to"?, "hold"?, "voice"?, "topic"?}  words spoken aloud; a talk lasts until they have been heard ("hold"
                                               ticks; "voice" names the sound of them, which is kept outside the world;
                                               "topic": what the talk these words open is about). "to": "all" is said
                                               loudly, to everyone: at the assembly, which lasts until it has been heard
      {"assembly": "hold"}                     the town is gathered and words are on their way: it stays together a little longer
      {"bot", "bond", "by", "why"?}            a talk has left two closer (by > 0) or further apart: a quarrel, a making up
      {"bot", "goal"}                          what the bot has in mind from now on
      {"bot", "note", "kind"?}                 a thought worth keeping; it changes nothing but belongs to the story
      {"bot", "custom", "yes": [], "no": []}   a custom the bot proposed and how the town voted: kept by a majority
      {"bot", "name", "building"}              the name the bot gives a building
      {"bot", "wait": other}                   the two are in a talk and words are on their way: they stay together a little longer
      {"bot", "bio"}                           who the bot is, in a sentence, as a storyteller would say it
      {"chronicle", "day"}                     the story of a day, as the town's chronicler tells it
      {"sexes": {bot: "she" | "he"}}           a world from before they were she and he: who is which, from now on
      {"seed": [kind, …]}                      a world from before its land had reeds, clay or ore: they are placed now
    Any of them may carry "model": the model that made it. It is kept with what happened."""
    events = _command(state, rules, cmd)
    if cmd.get("model") and events:
        events[0]["model"] = str(cmd["model"])[:60]
    if events:
        tales.counted(state, rules, events)
    return events


def _command(state, rules, cmd: dict) -> list:
    t = state["tick"]
    if "chronicle" in cmd:
        text = " ".join(str(cmd["chronicle"]).split())[:700]
        day = cmd.get("day")
        return [{"t": t, "k": "chronicle", "day": day if isinstance(day, int) else 0, "text": text}] if text else []
    if "play" in cmd:              # whoever watches the town takes one of them by the hand, lets go again, or is away for a while
        if not since(rules, "play", t):
            return []
        bid, was = str(cmd["play"] or ""), state.get("played") or {}
        if was and was.get("bot") not in state["bots"]:
            was = {}
            state.pop("played", None)
        if not bid:
            if not was:
                return []
            state.pop("played", None)
            return [{"t": t, "k": "led", "bot": was["bot"], "what": "ended", "since": was["t"]}]
        who = state["bots"].get(bid)
        if not who or botlib.stage(who, t, rules) == "child":
            return []
        if was.get("bot") == bid:          # the same one: gone away for a while (it goes on by itself meanwhile), or back
            away = bool(cmd.get("away"))
            if bool(was.get("away")) == away:
                return []
            was["away"] = away
            return [{"t": t, "k": "led", "bot": bid, "what": "away" if away else "back"}]
        ended = [{"t": t, "k": "led", "bot": was["bot"], "what": "ended", "since": was["t"]}] if was else []
        state["played"] = {"bot": bid, "t": t, "away": False}
        return ended + [{"t": t, "k": "led", "bot": bid, "what": "begun", "pos": list(who["pos"])}]
    if "come" in cmd:              # whoever watches the town comes to it as a stranger of their own making: from the edge of the land, like any stranger, to ask the assembly whether to stay
        made = cmd["come"] if isinstance(cmd["come"], dict) else {}
        strange = since(rules, "strangers", t)
        if not since(rules, "play", t) or not strange or any(g.get("guest") == "stranger" for g in (state.get("guests") or {}).values()):
            return []                  # (one stranger at a time, in a world that knows strangers)
        place = next((b for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["kind"] == "meeting_place" and b["done"]), None)
        spot = (place or {"pos": state["center"]})["pos"]
        dist, _ = reach(state, rules, spot)
        w_ = state["size"][0]
        goal = next(([spot[0] + dx, spot[1] + dy] for dx, dy in SIDES + ((1, 1), (-1, -1)) if 0 <= spot[0] + dx < w_ and 0 <= spot[1] + dy < state["size"][1] and dist[(spot[1] + dy) * w_ + spot[0] + dx] >= 0), list(spot))
        g = _arrive(state, rules, Rng(state["seed"] * 1000003 + t), "stranger", goal, t + strange["days"] * rules["day"])
        if not g:
            return []
        name = clean_name(made.get("name"), 14)
        if name and name not in set(names(state).values()) - {g["name"]}:
            g["name"] = name
        if made.get("sex") in botlib.SEXES:
            g["sex"] = made["sex"]
        if isinstance(made.get("traits"), dict):
            g["traits"] = dict(g["traits"], **{k: max(0.0, min(1.0, float(v))) for k, v in made["traits"].items() if k in botlib.TRAITS and isinstance(v, (int, float)) and not isinstance(v, bool)})
        past = " ".join(str(made.get("past") or "").split())[:120]
        if past:
            g["past"] = past.replace("{", "(").replace("}", ")")
        g["byname"] = botlib.byname(dict(g, byname=""), {botlib.byname(o) for o in state["bots"].values()})
        g["yours"] = True
        return [{"t": t, "k": "guest", "what": "came", "kind": "stranger", "bot": g["id"], "name": g["name"], "sex": g.get("sex", ""), "pos": list(g["pos"]), "yours": True}]
    if "assembly" in cmd:          # nothing is told, and nothing changes but how long they stay
        meet = state.get("assembly")
        if meet and meet["open"] and cmd["assembly"] == "hold":
            meet["end"] = max(meet["end"], min(t + 8, meet["t"] + rules["assembly"]["most"]))
        return []
    if "settle" in cmd:            # a world made from 8.0 on: the founders have chosen where to settle
        return _found_town(state, rules, cmd)
    if "ambition" in cmd:          # (lives of their own, engine 30) what someone has set its heart on, of what it was offered
        return lives.choose(state, rules, cmd)
    if "tale" in cmd:              # (something happens every day, engine 31) what the town decided about an incident: which ware, where the star-stone lies
        return tales.answer(state, rules, cmd)
    if "seed" in cmd:              # a world from before: its land gets what a later version added to new ones (reeds, clay, ore), once
        asked = cmd["seed"] if isinstance(cmd["seed"], list) else []
        if state.get("arriving"):          # (not while the founders of a world of 8.0 have yet to settle: that comes with the founding)
            asked = [k for k in asked if k not in ("sheep", "marks", "ways")]
        kinds = [k for k in _later(rules) if k in asked and k not in state.get("seeded", [])]
        if kinds:
            mapgen.add(Rng(state["seed"] * 2862933555777941757 + 3037000493), state["rows"], state["nodes"], rules, kinds,
                       taken=[b["pos"] for b in state["buildings"].values()])
            state["seeded"] = [k for k in _later(rules) if k in kinds or k in state.get("seeded", [])] + [k for k in state.get("seeded", []) if k not in _later(rules)]
            state["nodes_v"] += 1
        if "sheep" in asked and "sheep" not in state.get("seeded", []) and rules.get("flocks"):      # and wild sheep on its far meadows
            _seed_sheep(state, rules, Rng(state["seed"] * 48271 + 11))
            state["seeded"] = list(state.get("seeded", [])) + ["sheep"]
        if "marks" in asked and "marks" not in state.get("seeded", []) and rules.get("marks"):       # and the places nobody knows of yet
            _seed_marks(state, rules, Rng(state["seed"] * 69069 + 5))
            state["seeded"] = list(state.get("seeded", [])) + ["marks"]
        if "places" in asked:              # (more places, engine 32) a world of 8.0 to 8.3: the four more kinds of place, from now on
            places.seed(state, rules)
        if "ways" in asked and "ways" not in state.get("seeded", []) and rules.get("crops"):         # and whatever trail or stones ran under a field or a building are taken up
            under = sorted(f"{b['pos'][0]},{b['pos'][1]}" for b in state["buildings"].values() if b["kind"] != "bridge")
            gone = [k for k in under if (state.get("trails") or {}).pop(k, None) is not None] + [k for k in under if (state.get("paved") or {}).pop(k, None) is not None]
            if gone:
                state["ways_v"] = state.get("ways_v", 0) + 1
            state["seeded"] = list(state.get("seeded", [])) + ["ways"]
        return []
    if "sexes" in cmd:             # nobody is turned into the other: only who has none yet gets one
        for bid, sex in sorted(cmd["sexes"].items() if isinstance(cmd["sexes"], dict) else []):
            who = state["bots"].get(bid) or state["gone"].get(bid)
            if who and sex in botlib.SEXES and who.get("sex") not in botlib.SEXES:
                who["sex"] = sex
                who.pop("bio", None)                 # who it is in a sentence said “it”: that is written anew
                for why in (who.get("sore") or {}).values():
                    why[0] = botlib.resaid(why[0], who)
        return []
    if "admit" in cmd:             # the town's answer to a stranger who asked to stay
        events = []
        _settle(state, rules, str(cmd["admit"]), [str(x) for x in cmd.get("yes") or []][:60], [str(x) for x in cmd.get("no") or []][:60], events)
        return events
    if "elect" in cmd:             # the town fills an office: of two candidates the one with more voices holds it for a season
        key, rule, two = str(cmd["elect"]), offices(state, rules), candidates(state, rules, str(cmd["elect"]))
        if not rule or election_due(state, rules) != key or [cmd.get("a"), cmd.get("b")] != two:
            return []
        there = {b["id"] for b in grown(state, rules)}
        for_a = [str(x) for x in (cmd.get("for") or []) if str(x) in there][:60]
        for_b = [str(x) for x in (cmd.get("against") or []) if str(x) in there and str(x) not in for_a][:60]
        won, lost, yes, no = (two[0], two[1], for_a, for_b) if len(for_a) >= len(for_b) else (two[1], two[0], for_b, for_a)       # (a tie goes to the one who has done more)
        kind, bot, meet = rule["kinds"][key], state["bots"][won], state["assembly"]
        was = (state.get("offices") or {}).get(key, {}).get("bot", "")
        state.setdefault("offices", {})[key] = {"bot": won, "t": t, "until": t + rules["season_days"] * rules["day"]}
        _feel(bot, "proud", t, 480, f"being chosen as {kind['a']}")
        _count(state, rules, bot, "elected")
        text = f"{bot['name']} is {kind['a']}"
        meet["votes"] = dict({v: 0 for v in no if v in state["bots"]}, **{v: 1 for v in yes if v in state["bots"]})
        meet["custom"] = {"bot": won, "text": text, "kept": True, "t": t, "office": key}
        meet["end"] = min(t + rules["assembly"]["after"], meet["t"] + rules["assembly"]["most"])
        return [dict({"t": t, "k": "elected", "office": key, "name": kind["name"], "bot": won, "other": lost, "yes": len(yes), "no": len(no), "for": yes, "against": no, "does": kind["does"],
                      "pos": meet["pos"]}, **({"again": True} if was == won else {"was": was} if was in state["bots"] else {}))]
    if "year" in cmd:              # the year that has ended is given its name (the chronicler's, or a plain one)
        n, name = cmd.get("year"), clean_name(cmd.get("name"), 60)
        if not culture(state, rules) or not isinstance(n, int) or isinstance(n, bool) or n < 0 or n >= clock(state, rules)["year"] or not name or str(n) in (state.get("years") or {}):
            return []
        state.setdefault("years", {})[str(n)] = name
        return [{"t": t, "k": "year_named", "year": n, "name": name}]
    if "hard" in cmd:              # hard times are switched on, made harder or milder, or switched off: from this moment on
        kinds = since(rules, "hard", t)
        want = str(cmd["hard"] or "")
        want = "" if want == "none" else want
        if not kinds or (want and want not in kinds) or want == (state.get("hard") or ""):
            return []
        was, state["hard"] = state.get("hard") or "", want
        if want:
            _herbs(state, rules)
        else:                      # spared from now on: what was coming does not come (a fever that someone has runs its course)
            state.pop("hard", None)
            if (state.get("calamity") or {}).get("at", 0) > t:
                state["calamity"] = None
        return [{"t": t, "k": "hard", "kind": want, "was": was}]
    if "deed" in cmd:              # whoever watches the town does something to it: rain, a clear sky, a gift by the fire, a sign
        deed, what, events = str(cmd["deed"]), str(cmd.get("what") or ""), []
        if not deed_fits(state, rules, deed, what):
            _deed(state, rules, deed, what, events)
        return events
    if "grant" in cmd:             # ... or answers a wish that waits: with the deed it asked for
        wish = next((x for x in (state.get("watch") or {}).get("wishes") or () if x["id"] == str(cmd["grant"])), None)
        events = []
        if wish and watcher(state, rules) and not deed_fits(state, rules, *GRANTS[wish["kind"]]):
            _deed(state, rules, *GRANTS[wish["kind"]], events, wish=wish["id"])
            _answered(state, rules, wish, events)
        return events
    bot = anyone(state, cmd.get("bot")) if "say" in cmd or "bond" in cmd or "wait" in cmd else state["bots"].get(cmd.get("bot"))
    if not bot:
        return []
    if "say" in cmd:
        text = str(cmd["say"])[:240]
        loud = cmd.get("to") == "all"
        to = "all" if loud else cmd.get("to") if anyone(state, cmd.get("to")) and cmd.get("to") != bot["id"] else None
        hold = cmd.get("hold")
        hold = max(1, min(40, hold)) if isinstance(hold, int) else line_time(text)
        voice = str(cmd["voice"])[:40] if cmd.get("voice") else ""
        bot["said"] = [t, text, to, hold] + ([voice] if voice else [])
        meet = state.get("assembly")
        if loud and meet and meet["open"] and (attending(state, bot) or bot.get("guest")):       # the town listens until it has been said
            meet["end"] = max(meet["end"], min(t + hold + 4, meet["t"] + rules["assembly"]["most"]))
        if to and not loud:
            other = anyone(state, to)
            for x, y in ((bot, other), (other, bot)):     # whichever of the two came over: their talk lasts until this has been heard
                task = x["task"]
                if task and task["kind"] in ("talk", "give") and task["arg"] == y["id"] and task.get("met"):
                    task["left"] = max(task["left"], hold + 1)
                    y["pause"] = max(y.get("pause", 0), hold + 1)
        about = {"topic": " ".join(str(cmd["topic"]).split())[:24]} if cmd.get("topic") else {}      # what the talk it opens is about
        said = [dict({"t": t, "k": "say", "bot": bot["id"], "to": to, "text": text, "hold": hold}, **({"voice": voice} if voice else {}), **about)]
        if about.get("topic") == "verse" and loud and culture(state, rules):      # a new verse of the town's song, sung at a feast: it belongs to the song from now on
            said.append({"t": t, "k": "verse", "bot": bot["id"], "text": text, "feast": (meet or {}).get("name") or ""})
        return said
    if "wait" in cmd:              # whoever came over stays, and so does the one it talks with; nothing else changes, and nothing is told
        other, task = anyone(state, cmd["wait"]), bot["task"]
        if other and task and task["kind"] in ("talk", "give") and task["arg"] == other["id"] and task.get("met"):
            task["left"] = max(task["left"], WAIT)
            other["pause"] = max(other.get("pause", 0), WAIT)
        return []
    if "bond" in cmd:              # a talk has left two closer, or further apart
        other, by = anyone(state, cmd["bond"]), cmd.get("by")
        if not other or other is bot or not isinstance(by, (int, float)) or isinstance(by, bool):
            return []
        by = max(-0.2, min(0.2, float(by)))
        why = " ".join(str(cmd.get("why") or "").split())[:140]
        if cmd.get("one"):         # only what this one makes of the other has changed (it heard something about it): the two didn't talk
            bond = bot["bonds"].setdefault(other["id"], {"k": 0.0, "l": 0.0})
            bond["l"] = round(max(-1.0, min(1.0, bond["l"] + by)), 3)
            return [{"t": t, "k": "sway", "bot": bot["id"], "other": other["id"], "by": round(by, 2), "why": why}]
        _bond(bot, other, like=by)
        ev = {"t": t, "k": "bond", "bot": bot["id"], "other": other["id"], "by": round(by, 2), "why": why}
        pair = ((bot, other), (other, bot))
        if by <= WORDS:
            for x, _ in pair:
                _count(state, rules, x, "row")
        if by <= QUARREL:          # a quarrel: both are sore, for days
            for x, y in pair:
                _grudge(state, x, y, f"{botlib.pro(x)['he']} quarrelled with {y['name']}")
                _feel(x, "angry", t, 240, y["name"])
            ev["quarrel"] = True
        elif by <= WORDS:          # they parted on bad terms: both are sore (whoever was already stays so for the older reason)
            for x, y in pair:
                if not sore(x, y["id"]):
                    _grudge(state, x, y, f"{botlib.pro(x)['he']} had words with {y['name']}")
            ev["words"] = True
        elif by >= MADE_UP or cmd.get("aired"):       # kind words, or a grievance said to the other's face without a new quarrel: what stood between them is over
            for x, y in pair:
                if sore(x, y["id"]):
                    del x["sore"][y["id"]]
                    if by >= MADE_UP:
                        _feel(x, "relieved", t, 240, y["name"])
                        _count(state, rules, x, "made_up")
                    ev["made_up" if by >= MADE_UP else "aired"] = True
        return [ev]
    if "bio" in cmd:
        bot["bio"] = " ".join(str(cmd["bio"]).split())[:240]
        return [{"t": t, "k": "bio", "bot": bot["id"], "text": bot["bio"]}] if bot["bio"] else []
    if "goal" in cmd:
        bot["goal"] = " ".join(str(cmd["goal"]).split())[:300]
        return [{"t": t, "k": "plan", "bot": bot["id"], "text": bot["goal"]}]
    if "note" in cmd:
        kind, text = str(cmd.get("kind") or "thought")[:20], " ".join(str(cmd["note"]).split())[:400]
        ev = {"t": t, "k": "note", "bot": bot["id"], "kind": kind, "text": text}
        if kind == "ambition" and lives.part(state, rules) and bot.get("ambition") and not bot["ambition"].get("words") and text:
            bot["ambition"]["words"] = text[:240]       # (lives of their own) in its own words, from now on told with it
        other, lean = state["bots"].get(kind.partition(":")[2]) if kind.startswith("opinion:") else None, cmd.get("lean")
        if other and other is not bot and isinstance(lean, (int, float)) and not isinstance(lean, bool):
            lean = max(-1.0, min(1.0, float(lean)))        # what it has come to think of the other colours how it likes it: fond (1) to cross (-1)
            bond = bot["bonds"].setdefault(other["id"], {"k": 0.0, "l": 0.0})
            bond["l"] = round(max(-1.0, min(1.0, bond["l"] + 0.05 * lean)), 3)
            ev["lean"] = round(lean, 2)
            if lean <= CROSS and text and not sore(bot, other["id"]) and len(bot.get("sore") or {}) < GRUDGES:       # it holds that against the other: sore, until the two have it out or it fades
                _grudge(state, bot, other, f"{botlib.pro(bot)['he']} finds that " + text.rstrip(".!…")[:110])
                ev["sore"] = True
        return [ev]
    if "custom" in cmd:
        text = " ".join(str(cmd["custom"]).split())[:160]
        yes, no = len(cmd.get("yes") or []), len(cmd.get("no") or [])
        cat = since(rules, "laws", t)
        key, drop = (str(cmd.get("law") or ""), str(cmd.get("drop") or "")) if cat else ("", "")
        more, why = {}, f"{{}} voted against the custom {botlib.pro(bot)['he']} proposed"
        if drop:                   # a custom the town keeps, put to the vote again: with more for giving it up than against, it ends
            old = laws(state, rules).get(drop)
            if not old or drop not in cat["kinds"] or t - max(old["t"], old.get("voted", 0)) < cat["again"] * rules["day"]:
                return []
            text = text or "We give up our custom: “" + old["text"].rstrip(".!") + ".”"
            kept = yes > no
            more = {"drop": drop, "was": old["text"], "does": law_text(rules, drop, "does", old.get("colour", ""), old.get("name", "")), "ended": [drop] if kept else []}
            why = f"{{}} wanted to keep a custom {botlib.pro(bot)['he']} wanted gone"
            if kept:
                del state["laws"][drop]
                if old.get("name"):        # the name it gave whoever watches is given up with it: they are nameless again
                    _watch(state)["name"] = ""
            else:
                old["voted"] = t           # it stays, and is not voted on again for a while
        elif key:                  # a custom of the catalogue: it counts from the moment the town takes it up
            if not fits(state, rules, key):
                return []
            colour = law_colour(state, rules, key, bot["id"])
            name = (whose_name(cmd.get("name")) or watcher_names(state, rules, bot["id"])) if cat["kinds"][key].get("name") else ""      # (a name for whoever watches: the proposer's own)
            if cat["kinds"][key].get("carve"):         # a line for the stone: the proposer's own words, or plain ones that say what happened
                name = carved(cmd.get("line")) or carve_line(state, rules)
                text = text or law_text(rules, key, "text", "", name)
            elif cat["kinds"][key].get("feast"):       # a feast of the town's own: for the oldest moment it remembers that has none
                name = occasion(state, rules)["why"]
            text = text or law_text(rules, key, "text", colour, name)
            kept = yes > no
            more = dict({"law": key, "does": law_text(rules, key, "does", colour, name)}, **({"colour": colour} if colour else {}), **({"name": name} if name else {}),
                        **({"work": key, "a": cat["kinds"][key]["a"]} if cat["kinds"][key].get("work") else {}))
            if kept and cat["kinds"][key].get("work"):      # a great work is decided on: from now on someone can mark out its place, and everyone builds
                state["works"] = dict(state.get("works") or {}, wanted=key, t=t, by=bot["id"])
                state["works"].setdefault("done", {})
            elif cat["kinds"][key].get("carve"):           # carved, or not: either way the matter is settled for this time
                if kept:
                    state.setdefault("stone", []).append({"t": t, "by": bot["id"], "text": name, "why": state["carve"]["why"]})
                    more["carved"] = name
                else:
                    state.setdefault("tried", {})[key] = t
                state["carve"] = None
            elif cat["kinds"][key].get("feast"):
                m = occasion(state, rules)
                if kept:
                    state.setdefault("own_feasts", []).append({"name": f"the feast of {m['short']}", "why": m["why"], "on": (m["t"] // rules["day"]) % year_days(rules), "t": t, "by": bot["id"]})
                    more["feast"] = f"the feast of {m['short']}"
                else:
                    state.setdefault("tried", {})["feastday:" + m["why"]] = t
            elif kept:
                have = state.setdefault("laws", {})
                more["ended"] = [o for o in cat["kinds"][key].get("drops", ()) if o in have]      # (to welcome strangers ends sending them on)
                for o in more["ended"]:
                    del have[o]
                have[key] = dict({"t": t, "by": bot["id"], "text": text}, **({"colour": colour} if colour else {}), **({"name": name} if name else {}))
                if name:
                    _watch(state)["name"] = name
            elif cat["kinds"][key].get("first"):
                state.setdefault("tried", {})[key] = t     # (an evening's own matter that the town said no to: it rests for some days)
        else:                      # one of the proposer's own making: words the town lives by, and the models read
            kept = bool(text) and yes > no and text not in state["customs"]
            if kept:
                state["customs"].append(text)
                del state["customs"][:-rules.get("customs", 6)]      # a town keeps a handful; the oldest fades
        if kept:
            _feel(bot, "glad", t, 240)
            _count(state, rules, bot, "kept")
        elif text:                 # voted down: it takes that hardest from whoever it knows best among those who said no
            against = sorted((state["bots"][v] for v in (cmd.get("no") or []) if v in state["bots"] and v != bot["id"]),
                             key=lambda v: (-bot["bonds"].get(v["id"], {}).get("k", 0), v["id"]))
            for v in against[:2 if bot["traits"]["stubborn"] >= 0.6 else 1]:
                if bot["bonds"].get(v["id"], {}).get("k", 0) > 0:      # someone it has talked with at least
                    _grudge(state, bot, v, why.format(v["name"]), like=-0.08)
        ev = dict({"t": t, "k": "custom", "bot": bot["id"], "text": text, "yes": yes, "no": no, "kept": kept,
                   "for": [str(x) for x in (cmd.get("yes") or [])][:60], "against": [str(x) for x in (cmd.get("no") or [])][:60]}, **more)
        meet = state.get("assembly")
        if meet and meet["open"] and text:         # counted at the assembly: everyone sees who was for it and who against, and then they go home
            meet["votes"] = dict({v: 0 for v in ev["against"] if v in state["bots"]}, **{v: 1 for v in ev["for"] if v in state["bots"]})
            meet["custom"] = dict({"bot": bot["id"], "text": text, "kept": kept, "t": t}, **{k: more[k] for k in ("law", "drop") if k in more})
            meet["end"] = min(t + rules["assembly"]["after"], meet["t"] + rules["assembly"]["most"])
            ev["pos"] = meet["pos"]
        return [ev]
    if "vision" in cmd:            # a dream sent to someone by whoever watches the town: one a world day, and it is with the dreamer for a day
        text, day = " ".join(str(cmd["vision"]).split())[:160], t // rules["day"]
        if not since(rules, "visions", t) or not text or state.get("visioned") == day or botlib.stage(bot, t, rules) == "child":
            return []
        state["visioned"] = day
        bot["vision"] = [text, t]
        return [{"t": t, "k": "vision", "bot": bot["id"], "text": text, "pos": list(bot["pos"])}]
    if "painted" in cmd:           # a painting of the town by one of them (the picture itself is kept beside the world: record.keep_picture)
        if not culture(state, rules) or not isinstance(cmd["painted"], int) or isinstance(cmd["painted"], bool):
            return []
        return [{"t": t, "k": "painted", "bot": bot["id"], "picture": cmd["painted"], "words": " ".join(str(cmd.get("words") or "").split())[:300], "with": str(cmd.get("with") or "")[:60],
                 "when": " ".join(str(cmd.get("when") or "").split())[:40], "pos": list(bot["pos"])}]
    if "trade" in cmd:             # a young one that has come of age takes up a trade: whoever chooses for it has chosen
        work = str(cmd["trade"])
        if not kin(state, rules) or bot["id"] not in (state.get("of_age") or []) or work not in trades_open(state, rules):
            return []
        events = []
        _take_trade(state, rules, bot, work, events)
        return events
    if "name" in cmd and cmd.get("dog"):       # the dog, named by whoever it has taken to
        q, name = (state.get("beasts") or {}).get(cmd["dog"]), clean_name(cmd["name"], 16)
        if not q or q.get("kind") != "dog" or q.get("owner") != bot["id"] or not name or q.get("name"):
            return []
        q["name"] = name
        return [{"t": t, "k": "named", "bot": bot["id"], "dog": q["id"], "kind": "dog", "name": name, "pos": list(q["pos"])}]
    if "name" in cmd and cmd.get("mark"):      # a place on the land, named by whoever found it
        m, name = (state.get("marks") or {}).get(cmd["mark"]), clean_name(cmd["name"])
        if not m or not m.get("found") or not name:
            return []
        m["name"] = name
        state["nodes_v"] += 1
        return [{"t": t, "k": "named", "bot": bot["id"], "mark": m["id"], "kind": m["kind"], "name": name, "pos": list(m["pos"])}]
    if "name" in cmd:
        b = state["buildings"].get(cmd.get("building"))
        name = clean_name(cmd["name"])
        if not b or not name:
            return []
        b["name"] = name
        return [{"t": t, "k": "named", "bot": bot["id"], "building": b["id"], "kind": b["kind"], "name": name}]
    intent = str(cmd.get("intent") or "")
    opts = {o["id"]: o for o in options(state, rules, bot["id"])}
    point = cmd.get("spot") if since(rules, "play", t) and isinstance(cmd.get("spot"), (list, tuple)) and len(cmd["spot"]) == 2 else None      # a place whoever leads this one points at
    if point is not None:
        w_, h_ = state["size"]
        point = [int(point[0]), int(point[1])]
        if not (0 <= point[0] < w_ and 0 <= point[1] < h_):
            return [{"t": t, "k": "refused", "bot": bot["id"], "intent": intent}]
        if intent == "go":                      # to that place, and a little while there: nothing the minds choose, so nothing they are offered
            dist_, prev_ = reach(state, rules, bot["pos"])
            if not free(bot) or (dist_[point[1] * w_ + point[0]] < 0 and point != list(bot["pos"])):
                return [{"t": t, "k": "refused", "bot": bot["id"], "intent": intent}]
            bot["task"] = {"kind": "idle", "arg": "", "path": _way(state, prev_, point), "left": int(rules["play"].get("go", 10)), "wait": 0}
            return [{"t": t, "k": "choose", "bot": bot["id"], "intent": "go", "spot": point}]
        kind_, _, arg_ = intent.partition(":")
        if intent in opts and kind_ == "gather":          # this tree, this rock: if it is of that kind, has something left and can be walked to
            node = state["nodes"].get(f"{point[0]},{point[1]}")
            dist_, _ = reach(state, rules, bot["pos"])
            if not node or rules["nodes"][node["kind"]]["gives"] != arg_ or node.get("stock", 0) <= 0 or min((dist_[(point[1] + dy) * w_ + point[0] + dx] for dx, dy in SIDES + ((0, 0),)
                                                                                                             if 0 <= point[0] + dx < w_ and 0 <= point[1] + dy < h_ and dist_[(point[1] + dy) * w_ + point[0] + dx] >= 0), default=-1) < 0:
                return [{"t": t, "k": "refused", "bot": bot["id"], "intent": intent}]
            opts[intent] = dict(opts[intent], spot=point)
        elif kind_ == "build" and (intent in opts or any(o.startswith(intent + "@") for o in opts)):         # here: if a building of that kind can stand here by the world's own test
            site = _site_for(state, rules, arg_, at=point) if arg_ in rules["buildings"] else None
            if not site:
                return [{"t": t, "k": "refused", "bot": bot["id"], "intent": intent}]
            base = opts.get(intent) or opts[next(o for o in sorted(opts) if o.startswith(intent + "@"))]
            opts[intent] = dict(base, spot=site)
    if intent not in opts and since(rules, "choices", t):      # chosen a moment ago, from what was on offer then: carried out if it still can be
        late = _late(state, rules, bot, intent)
        if late:
            opts[intent] = late
    if intent not in opts:
        return [{"t": t, "k": "refused", "bot": bot["id"], "intent": intent}]
    kind, _, arg = intent.partition(":")
    if kind == "build":
        arg = arg.partition("@")[0]          # (in a world of 8.0 a place is chosen with it: "build:field@12,30"; the place is the option's spot)
    dist, prev = reach(state, rules, bot["pos"])
    task = {"kind": kind, "arg": arg, "path": [], "left": 0, "wait": 0}
    if kind == "gather":
        spot = opts[intent]["spot"]
        node = state["nodes"][f"{spot[0]},{spot[1]}"]["kind"]
        quick = 2 if state["nodes"][f"{spot[0]},{spot[1]}"].get("fallen") else 1      # (a tree already down is cut up in half the time)
        task.update(path=_way(state, prev, spot), spot=spot, left=_takes(state, rules, bot, WORK.get(node, ""), rules["nodes"][node]["time"] // quick), got=0)
    elif kind == "make":           # to the workplace, and there for as long as the thing takes; the materials are taken when it is done
        what, _, rest = arg.partition(":")
        rule = rules["tiers"][rest] if what in rules["tools"] else rules["make"][what]
        place = state["buildings"][opts[intent]["place"]]
        if (what, rest) == ("cloth", "wool"):
            rule = dict(rule, time=rule["time"] // 2)
        task.update(path=_towards(state, rules, bot["pos"], place["pos"]), left=_takes(state, rules, bot, rule.get("skill", ""), rule["time"]), at=place["id"])
    elif kind == "eat":
        task["left"] = rules["eat_time"]
    elif kind in ("take", "store"):
        stores = [s["pos"] for s in _stores(state) if (s["goods"].get("food", 0) > 0 if kind == "take" else any(_room(rules, s, r) > 0 for r in bot["pack"]))]
        spot, _ = _nearest(state, dist, stores)
        if not spot and stores and since(rules, "marks", t):       # further out than one sees from here (they walk far now): towards the nearest store, in stretches
            far = min(stores, key=lambda q: (abs(q[0] - bot["pos"][0]) + abs(q[1] - bot["pos"][1]), q[1], q[0]))
            way = _towards(state, rules, bot["pos"], far)
            if not way:
                return [{"t": t, "k": "refused", "bot": bot["id"], "intent": intent}]
            task.update(path=way, left=3, spot=list(far))
        elif not spot:
            return [{"t": t, "k": "refused", "bot": bot["id"], "intent": intent}]
        else:
            task.update(path=_way(state, prev, spot), left=3)
    elif kind == "rest":
        if not bot["home"]:   # an empty bed anywhere becomes home
            for b in sorted(state["buildings"].values(), key=lambda b: b["id"]):
                if b["kind"] == "shelter" and b["done"] and _free_bed(state, rules, b["id"]):
                    bot["home"] = b["id"]
                    break
        home = state["buildings"].get(bot["home"]) if bot["home"] else None
        if home and dist[home["pos"][1] * state["size"][0] + home["pos"][0]] >= 0:
            task["path"] = _way(state, prev, home["pos"])
        elif home and since(rules, "marks", t):        # home lies further than one sees from here: towards it, in stretches (and not to sleep where the first of them ends)
            task.update(path=_towards(state, rules, bot["pos"], home["pos"]), spot=list(home["pos"]))
        task["left"] = 30   # a rest is never shorter than this, so a bot doesn't lie down and get up every minute
    elif kind == "idle":
        task["left"] = 20
    elif kind == "pave":           # to the stretch, a stone laid, and on to the next: a few at a time
        spot = opts[intent]["spot"]
        task.update(path=_way(state, prev, spot), spot=spot, left=_takes(state, rules, bot, "build", rules["trails"]["pave"]["time"]), got=0)
    elif kind == "attend":         # to its place in the ring round the fire, and there until the assembly is over
        spot = opts[intent]["spot"]
        task.update(path=_towards(state, rules, bot["pos"], spot), spot=spot, left=1)
    elif kind in ("talk", "give", "raise", "teach"):
        other = anyone(state, arg)
        if kind == "teach":         # a talk with a purpose: the two stand together, and one shows the other
            task.update(kind="talk", teach=opts[intent]["work"])
            kind = "talk"
        if kind == "raise" and since(rules, "choices", t):
            state["child_asked"] = t                   # asked, whatever the answer: the next one in this town not before some days have passed
        if kind == "raise" and not cmd.get("consent"):
            bot.setdefault("asked", {})[arg] = t
            _feel(bot, "hurt", t, 240, other["name"])
            _grudge(state, bot, other, botlib.fill("{} turned {him} down when {he} asked to raise a child", bot, other["name"]), like=-0.1)
            return [{"t": t, "k": "declined", "bot": bot["id"], "by": arg, "intent": intent}]
        task.update(path=_way(state, prev, other["pos"])[:-1], left=rules["talk_time"] if kind != "raise" else rules["child"]["time"])
        if kind == "give" and opts[intent].get("thing"):
            task["thing"] = opts[intent]["thing"]
        if kind == "raise":
            _spend(state, bot, "food", rules["child"]["food"] // 2)
            _spend(state, other, "food", rules["child"]["food"] - rules["child"]["food"] // 2)
            other["task"] = {"kind": "raise", "arg": bot["id"], "path": [], "left": rules["child"]["time"] + len(task["path"]) * 2, "wait": 0, "second": True}
            child = clean_name(cmd.get("child"), 12)
            if child.isalpha() and len(child) >= 3:
                task["child"] = child[0].upper() + child[1:].lower()      # the name the parents chose
    elif kind == "build":       # it walks to the place and marks it out; only then is there a site (see _finish)
        site = opts[intent].get("spot") or _site_for(state, rules, arg)
        task.update(kind="found", site=site, path=_towards(state, rules, bot["pos"], site), left=rules.get("found_time", 5))
    elif kind == "improve":     # its own house, a step finer: the work begins at once, and whoever chose it is the first to bring what it has
        house = state["buildings"][arg]
        step = _next_level(state, rules, house)
        house["up"] = {"level": house.get("level", 1) + 1, "need": dict(step["cost"]), "progress": 0.0, "work": step["work"], "by": bot["id"], "since": t, "touched": t}
        task.update(kind="help", path=_towards(state, rules, bot["pos"], house["pos"]), left=1)
    elif kind == "herd":        # out to where the wild sheep graze, and home to the pen with them
        spot = opts[intent]["spot"]
        task.update(path=_towards(state, rules, bot["pos"], spot), spot=spot, left=8, out=True)
    elif kind == "shear":
        task.update(path=_towards(state, rules, bot["pos"], state["buildings"][arg]["pos"]), left=_takes(state, rules, bot, "herd", rules["flocks"]["shear"]))
    elif kind == "watch":       # to the foot of the tower, and there for the night
        task.update(path=_way(state, prev, opts[intent]["spot"]), left=rules["wolves"]["watch"])
    elif kind == "move":        # into a house that stands empty
        task.update(path=_towards(state, rules, bot["pos"], state["buildings"][arg]["pos"]), left=5)
    elif kind == "wall":        # to the part of the wall that is being built: it is begun now, and stays so until it stands
        part = state["wall"]["parts"][int(arg)]
        part["begun"] = True
        task.update(path=_towards(state, rules, bot["pos"], part["tiles"][0]), left=1)
    elif kind in ("help", "farm"):
        task.update(path=_towards(state, rules, bot["pos"], state["buildings"][arg]["pos"]), left=1 if kind == "help" else _takes(state, rules, bot, "farm", 25))
    elif kind == "explore" and opts[intent].get("spot"):      # to where nobody has looked around yet: a long walk, taken in stretches
        task.update(path=_towards(state, rules, bot["pos"], opts[intent]["spot"]), spot=list(opts[intent]["spot"]), left=5)
    elif kind == "explore":
        rng = Rng(state["rng"])
        w, h = state["size"]
        for _ in range(30):
            x, y = bot["pos"][0] + rng.randint(-14, 14), bot["pos"][1] + rng.randint(-14, 14)
            if 0 <= x < w and 0 <= y < h and dist[y * w + x] > 0:
                task["path"] = _way(state, prev, [x, y])
                break
        state["rng"] = rng.s
        task["left"] = 5
    elif kind == "wed":             # asked, and answered: if it is a yes, the two are promised, and the wedding is held when the bell next rings in the evening
        other = state["bots"][arg]
        bot.setdefault("asked", {})[arg] = t
        if not cmd.get("consent"):
            _feel(bot, "hurt", t, 240, other["name"])
            return [{"t": t, "k": "declined", "bot": bot["id"], "by": arg, "intent": intent}]
        state["wedding"] = {"a": bot["id"], "b": arg, "t": t, "tries": 0}
        _bond(bot, other, like=0.05)
        for x, y in ((bot, other), (other, bot)):
            _feel(x, "joyful", t, 480, y["name"])
        bot["idle"] = 0
        return [{"t": t, "k": "choose", "bot": bot["id"], "intent": intent}, {"t": t, "k": "promised", "bot": bot["id"], "other": arg, "pos": list(bot["pos"])}]
    elif kind == "douse":           # to the fire with water, bucket after bucket (quicker where a well stands)
        b, v = state["buildings"][arg], rules["calamities"]["kinds"]["fire"]
        well = any(q["kind"] == "well" and q["done"] for q in state["buildings"].values())
        task.update(path=_way(state, prev, b["pos"])[:-1], left=v["well"] if well else v["bucket"])
    elif kind == "tend":            # to the bedside of whoever is ill, and there for a while
        other = state["bots"][arg]
        near = dist[other["pos"][1] * state["size"][0] + other["pos"][0]] >= 0
        task.update(path=_way(state, prev, other["pos"])[:-1] if near else _towards(state, rules, bot["pos"], other["pos"]), left=rules["ills"]["sit"])
    elif kind == "wish":            # to the shrine, or to the fire, and there for as long as the asking takes
        task.update(path=_way(state, prev, opts[intent]["spot"]), spot=list(opts[intent]["spot"]), left=watcher(state, rules)["wish"]["stay"])
    elif kind == "outing":          # out to a place the town knows of
        m = state["marks"][arg]
        place = place_rule(rules, m["kind"])
        if place.get("node"):      # something to fetch there: that is gathering, at that place
            node = state["nodes"][f"{m['pos'][0]},{m['pos'][1]}"]["kind"]
            task = {"kind": "gather", "arg": rules["nodes"][node]["gives"], "path": _way(state, prev, m["pos"]), "left": _takes(state, rules, bot, WORK.get(node, ""), rules["nodes"][node]["time"]), "wait": 0,
                    "spot": list(m["pos"]), "got": 0}
        else:
            task.update(path=_way(state, prev, m["pos"]), spot=list(m["pos"]), left=place.get("stay", 10))
            if m["kind"] == "waterfall" and clock(state, rules)["season"] == "summer":
                task["swim"] = True        # (more places, engine 32: in summer one swims in the pool under the waterfall)
    elif kind in ("leisure", "pick"):      # (lives of their own) something for free time, or fruit from an orchard
        lives.start(state, rules, bot, task, opts[intent], prev)
    elif kind in tales.TASKS:              # (something happens every day) something done about an incident
        tales.start(state, rules, bot, task, opts[intent], prev)
    bot["task"], bot["idle"] = task, 0
    ev = {"t": t, "k": "choose", "bot": bot["id"], "intent": intent}
    if cmd.get("odds"):
        ev["odds"] = cmd["odds"]
    if cmd.get("why"):
        ev["why"] = str(cmd["why"])[:200]
    if kind == "improve":          # the town sees it: a house is being raised
        house = state["buildings"][arg]
        return [ev, {"t": t, "k": "raising", "bot": bot["id"], "building": arg, "level": house["up"]["level"], "pos": house["pos"]}]
    return [ev]


# -- one tick ----------------------------------------------------------------------------------------------------------
def _bond(a, b, k=0.0, like=0.0):
    for x, y in ((a, b), (b, a)):
        bond = x["bonds"].setdefault(y["id"], {"k": 0.0, "l": 0.0})
        bond["k"] = round(min(1.0, bond["k"] + k), 3)
        bond["l"] = round(max(-1.0, min(1.0, bond["l"] + like)), 3)


def _finish(state, rules, bot, rng, events):
    """The work of a task is done: what it brings about."""
    task, t = bot["task"], state["tick"]
    kind, arg = task["kind"], task["arg"]
    done = {"t": t, "k": "done", "bot": bot["id"], "what": kind}
    if arg:
        done["arg"] = arg
    if task.get("reflex"):
        done["reflex"] = True      # the body's doing, not a choice
    again = False
    if kind == "gather":
        key = f"{task['spot'][0]},{task['spot'][1]}"
        node = state["nodes"].get(key)
        res = rules["nodes"][node["kind"]]["gives"] if node else arg
        if node and node["stock"] > 0 and room(rules, bot, res) > 0:
            rule = rules["nodes"][node["kind"]]
            x, y = task["spot"]
            more = rules["outposts"]["more"] if any(k == node["kind"] and abs(q[0] - x) <= rules["outposts"]["reach"] and abs(q[1] - y) <= rules["outposts"]["reach"] for q, k in outposts(state, rules)) else 0
            n = min(rule["per"] + more + tales.more(state, rules, node["kind"]), node["stock"], room(rules, bot, res))      # (near an outpost more comes of it; in a time of plenty too)
            node["stock"] -= n
            bot["pack"][res] = bot["pack"].get(res, 0) + n
            task["got"] += n
            state["nodes_v"] += 1
            work = WORK.get(node["kind"], "")
            _used(state, rules, bot, work, events)
            if node["kind"] == "fish" and since(rules, "dreams", t):       # every fish has a size, and the biggest anyone has seen is remembered
                size = 18 + int(rng.random() * 50) + min(24, (bot.get("skill") or {}).get("fish", 0) // 6)
                fish = state.setdefault("fish", {"n": 0, "best": 0, "by": ""})
                fish["n"] += 1
                _count(state, rules, bot, "fish")
                if size > fish["best"]:
                    fish["best"], fish["by"] = size, bot["id"]
                    if fish["n"] >= rules["dreams"]["fish"]:           # (the first few are each "the biggest so far": no news in that)
                        bot.setdefault("tally", {})["record"] = size
                        events.append({"t": t, "k": "catch", "bot": bot["id"], "size": size, "pos": list(bot["pos"])})
            if node["stock"] == 0:
                node["back"] = t + rule["regrow"] if rule["regrow"] else 0
                node.pop("fallen", None)           # (a felled tree that has been cut up: a stump, and in time a tree again)
                young = law(state, rules, "replant")       # a town that plants a tree for every one it fells: near it the forest comes back sooner
                if young and node["kind"] == "tree" and max(abs(x - state["center"][0]), abs(y - state["center"][1])) <= young["near"]:
                    node["back"] = t + int(rule["regrow"] * young["regrow"])
                    done["planted"] = True
            elif task["got"] < rules["gather_batch"] * (2 if more else 1) and room(rules, bot, res) > 0 and not (task.get("reflex") and task["got"] >= 2):      # (near an outpost a walk brings twice the load)
                task["left"], again = _takes(state, rules, bot, work, rule["time"] // (2 if node.get("fallen") else 1)), True       # (a starving one doesn't stay to fill its pouch: it eats)
        done.update(got=task["got"], res=arg)
    elif kind == "pave":
        ways, key = rules["trails"], f"{task['spot'][0]},{task['spot'][1]}"
        if bot["pos"] == task["spot"] and key not in (state.get("paved") or {}) and key not in _under(state, rules) and _have(state, bot, "stone") >= ways["pave"]["stone"]:
            _spend(state, bot, "stone", ways["pave"]["stone"])
            state.setdefault("paved", {})[key] = 1
            (state.get("trails") or {}).pop(key, None)
            state["ways_v"] = state.get("ways_v", 0) + 1
            task["got"] += 1
            _used(state, rules, bot, "build", events)
            if task["got"] < ways["pave"]["batch"] and _have(state, bot, "stone") >= ways["pave"]["stone"] and _may_pave(state, rules):      # on to the next stretch that is worn deep, if one is near
                dist, prev = reach(state, rules, bot["pos"])
                paved, under = state["paved"], _under(state, rules)
                deep = [[int(k.partition(",")[0]), int(k.partition(",")[2])] for k, wear in (state.get("trails") or {}).items() if wear >= ways["road"] and k not in paved and k not in under]
                spot, d = _nearest(state, dist, deep)
                if spot and d <= 12:
                    task.update(path=_way(state, prev, spot), spot=spot, left=_takes(state, rules, bot, "build", ways["pave"]["time"]))
                    again = True
        done.update(got=task["got"])
        if task["got"] and not again:
            events.append({"t": t, "k": "paved", "bot": bot["id"], "n": task["got"], "pos": list(bot["pos"]), "all": len(state["paved"])})
    elif kind == "make":
        _make(state, rules, bot, rng, events, done)
        if bot["task"] is not task:    # (what it made is for someone else: it is on its way there now)
            events.append(done)
            return
    elif kind == "eat":
        if bot["pack"].get("food", 0) > 0:
            _spend(state, bot, "food", 1)
            bot["hunger"] = max(0.0, bot["hunger"] - rules["food_value"])
            bot["ate"] = t
    elif kind in ("take", "store"):
        if task.get("spot") and bot["pos"] != task["spot"] and _go_on(state, rules, bot, task["spot"]):
            task["left"] = 3           # (not there yet: the next stretch)
            return
        store = building_at(state, *bot["pos"])
        if store and store["kind"] == "store":
            if kind == "take":
                n = min(3, store["goods"].get("food", 0), room(rules, bot, "food"))
                if n > 0:
                    store["goods"]["food"] -= n
                    bot["pack"]["food"] = bot["pack"].get("food", 0) + n
            else:
                for res in sorted(bot["pack"]):
                    n = min(bot["pack"][res] - (2 if res == "food" else 0), _room(rules, store, res))
                    if n > 0:
                        store["goods"][res] = store["goods"].get(res, 0) + n
                        bot["pack"][res] -= n
                bot["pack"] = {r: n for r, n in bot["pack"].items() if n > 0}
    elif kind == "rest":           # until rested; at night until morning, whoever lies under a roof or under a kind sky
        night = clock(state, rules)["night"]
        if (sleeps_on(state, rules, bot) or bot["energy"] < (97 if night else 90)) and bot["hunger"] < 90:
            task["left"], again = 10, True
        elif bot.get("ill") and bot["hunger"] < 75:        # with a fever it stays down, until hunger gets it up
            task["left"], again = 20, True
    elif kind == "douse":          # a bucket on the fire, and back for the next while it burns
        b, v = state["buildings"].get(arg), rules["calamities"]["kinds"]["fire"]
        f = (b or {}).get("fire")
        if f:
            f["heat"] = round(f["heat"] - v["douse"], 2)
            f["by"] = [k for k in f["by"] if k != bot["id"]] + [bot["id"]]
            if f["heat"] > 0:
                well = any(q["kind"] == "well" and q["done"] for q in state["buildings"].values())
                task["left"], again = v["well"] if well else v["bucket"], True
    elif kind == "tend":           # at the bedside: the fever passes sooner for a while, a remedy halves what is left of it, and whoever is hungry is given to eat
        other, rule = state["bots"].get(arg), rules["ills"]
        fever = (other or {}).get("ill")
        if fever and abs(other["pos"][0] - bot["pos"][0]) + abs(other["pos"][1] - bot["pos"][1]) > 3:
            if _go_on(state, rules, bot, other["pos"]):        # (it has got up and gone somewhere: after it)
                task["left"] = rule["sit"]
                return
            fever = None
        if fever:
            fever["sat"], fever["sat_at"] = t + rule["sat_for"], t
            fever["by"] = [b for b in fever.get("by", []) if b != bot["id"]] + [bot["id"]]
            ev = {"t": t, "k": "tended", "bot": bot["id"], "other": other["id"], "pos": list(other["pos"])}
            if _have(state, bot, "remedy") > 0 and not fever.get("remedy"):
                _spend(state, bot, "remedy", 1)
                fever["left"], fever["remedy"] = round(fever["left"] * rule["remedy"], 2), True
                ev["remedy"] = True
            food = min(rule["food"], bot["pack"].get("food", 0) - 1, room(rules, other, "food")) if other["hunger"] >= 50 else 0
            if food > 0:                               # (it keeps one for itself)
                bot["pack"]["food"] -= food
                other["pack"]["food"] = other["pack"].get("food", 0) + food
                _count(state, rules, bot, "gifts")
                ev["food"] = food
            _bond(bot, other, k=0.05, like=0.06)
            other["social"] = round(min(100.0, other["social"] + rules["needs"]["talk_social"]), 3)
            _count(state, rules, bot, "tended")
            for _ in range(rule.get("practice", 1)):
                _used(state, rules, bot, "heal", events)
            _feel(other, "grateful", t, 240, bot["name"])
            events.append(ev)
            fever_on = ills(state, rules)
            if fever_on and not law(state, rules, "apart") and not _spared(state, rules, bot) and rng.random() < fever_on["catch"] * 0.5 * hard(state, rules)["ill"]:
                _fall_ill(state, rules, bot, "caught", events, by=other)       # (whoever sits with the ill may catch it)
        else:
            done["missed"] = True
    elif kind in ("talk", "give"):
        other = anyone(state, arg)
        if other and task.get("met"):
            warm = 0.03 + 0.05 * (bot["traits"]["sociable"] + other["traits"]["sociable"]) / 2 + (rng.random() - 0.35) * 0.06
            thing = task.get("thing")                      # something it made for the other: a cloak, a hat, a scarf
            if thing and bot.get("gift") and bot["gift"][0] == thing:
                other.setdefault("wear", {})[thing] = bot.pop("gift")[1:]
                bot.pop("gift_for", None)
                warm += 0.1
                _count(state, rules, bot, "garments")
                _count(state, rules, other, "got")
                _feel(other, "touched", t, 480, f"{bot['name']} made {botlib.pro(other)['him']} a {thing}")
                events.append({"t": t, "k": "gave", "bot": bot["id"], "to": other["id"], "what": thing})
            gift = min(2, bot["pack"].get("food", 0), room(rules, other, "food")) if kind == "give" and not thing else 0
            if gift > 0:
                _spend(state, bot, "food", gift)
                other["pack"]["food"] = other["pack"].get("food", 0) + gift
                warm += 0.08
                _count(state, rules, bot, "gifts")
                _count(state, rules, other, "got")
                _feel(other, "grateful", t, 180, bot["name"])
                if sore(other, bot["id"]):                 # a gift to someone who was sore at the giver: that is making up
                    del other["sore"][bot["id"]]
            if sore(bot, other["id"]) or sore(other, bot["id"]):
                warm = min(warm, 0.0)                      # two with something between them don't grow closer by standing together
            if bot.get("feel") and bot["feel"][0] in ("grateful", "touched") and str(bot["feel"][2]).startswith(other["name"]):
                _count(state, rules, other, "thanked")     # it came over full of thanks: the other is thanked without having asked
            if warm >= 0.05:                               # a glad talk, for both
                _count(state, rules, bot, "warmed", other=other["id"])
                _count(state, rules, other, "warmed", other=bot["id"])
            double = law(state, rules, "restday")["social"] if rest_day(state, rules) else 1       # (on the day of rest company counts double)
            _bond(bot, other, k=0.06 * double, like=warm * (double if warm > 0 else 1))
            for x, y in ((bot, other), (other, bot)):
                x["social"] = min(100.0, x["social"] + rules["needs"]["talk_social"] * double)
                x.setdefault("met", {})[y["id"]] = t
            fever_on = ills(state, rules) if not other.get("guest") and bool(bot.get("ill")) != bool(other.get("ill")) else None
            if fever_on:                                   # one of the two has a fever: the other may have caught it
                sick, well = (bot, other) if bot.get("ill") else (other, bot)
                if not _spared(state, rules, well) and rng.random() < fever_on["catch"] * hard(state, rules)["ill"]:
                    _fall_ill(state, rules, well, "caught", events, by=sick)
            if task.get("teach") and kin(state, rules) and not other.get("guest"):      # shown how the work is done: the young one is the better at it for that
                work, rule = task["teach"], kin(state, rules)["teach"]
                was = level(rules, other, work)[1]
                other.setdefault("skill", {})[work] = other.get("skill", {}).get(work, 0) + rule["gives"]
                bot.setdefault("taught", {})[other["id"]] = t
                other["shown"] = t
                _count(state, rules, bot, "taught")
                _bond(bot, other, like=0.04)
                events.append(dict({"t": t, "k": "taught", "bot": bot["id"], "other": other["id"], "work": work, "pos": list(other["pos"])}, **({"level": level(rules, other, work)[1]} if level(rules, other, work)[1] != was else {})))
            if other.get("guest") == "trader" and news_of(other):       # what the trader told: it has news to tell now
                bot["heard"] = [news_of(other), t, other["name"]]
                other["told"] = (other.get("told") or []) + [bot["id"]]
            stray = next((q for q in _beasts(state, "dog") if q.get("with") == other["id"] and not q.get("owner")), None) if other.get("guest") == "trader" else None
            if stray and not bot.get("guest") and botlib.stage(bot, t, rules) != "child" and not dog_of(state, bot):      # the dog that came with the trader takes to whoever came over
                _takes_to(state, rules, stray, bot, events)
            events.append(dict({"t": t, "k": "meet", "a": bot["id"], "b": other["id"], "gift": kind == "give"}, **({"guest": other["guest"]} if other.get("guest") else {})))
        else:
            done["missed"] = True
    elif kind == "raise":
        other = state["bots"].get(arg)
        if other and not task.get("second"):
            home = _bed_for_child(state, rules, bot, other)
            cid = f"b{state['next']}"
            state["next"] += 1
            taken = {b["name"] for b in state["bots"].values()} | {g["name"] for g in state["gone"].values()}
            name = task["child"] if task.get("child") and task["child"] not in taken else botlib.new_name(rng, taken)
            look, hue = botlib.child_look(rng, bot, other)
            child = botlib.new_bot(rng, cid, name, bot["pos"], t, parents=sorted([bot["id"], other["id"]]), traits=botlib.child_traits(rng, bot, other), food=2,
                                   look=look, hue=hue, others=state["bots"].values())
            best = max(((p.get("skill") or {}).get(w, 0), w) for p in (bot, other) for w in sorted((since(rules, "skills", t) or {}).get("trades", {}))) if since(rules, "skills", t) else (0, "")
            if best[0] >= rules["skills"]["levels"][0][0] if best[1] else False:      # what a parent is practised at, the child has watched from the first day
                child["skill"] = {best[1]: rules["skills"]["child"]}
            taught = work_done(state, rules, "school") if since(rules, "skills", t) else None
            if taught:                 # and where there is a school, every child learns a trade: its parents', or one the town has few of
                trades = sorted(rules["skills"]["trades"])
                trade = best[1] if best[0] >= rules["skills"]["levels"][0][0] and best[1] else trades[rng.randint(0, len(trades) - 1)]
                child["skill"] = {trade: max(taught["child"], (child.get("skill") or {}).get(trade, 0))}
            if bot.get("sex"):         # (a town whose past is played again from before they were she and he: as it was)
                shes = sum(1 for o in state["bots"].values() if o.get("sex") == "she")
                lean = 0.5 + 0.15 * (1 if 2 * shes < len(state["bots"]) else -1 if 2 * shes > len(state["bots"]) else 0)      # chance, leaning a little to whichever the town has fewer of
                child["sex"] = "she" if rng.random() < lean else "he"
            child["home"] = home
            child["byname"] = botlib.byname(child, {botlib.byname(o) for o in state["bots"].values()})
            state["bots"][cid] = child
            bot["last_child"] = other["last_child"] = t
            _bond(bot, other, k=0.1, like=0.1)
            _pair(state, rules, bot, other, events)        # (if they have a house, their child lives there from now on: see _move_in)
            for p in (bot, other):
                _bond(p, child, k=0.6, like=0.6)
                _feel(p, "joyful", t, 480, name)
            events.append({"t": t, "k": "born", "bot": cid, "name": name, "parents": child["parents"], "sex": child.get("sex", "")})
            if since(rules, "moots", t):               # to be shown to the town at its next assembly
                state["unshown"] = (state.get("unshown") or []) + [cid]
    elif kind == "found":
        site = task["site"]
        if bot["pos"] != site:
            if _go_on(state, rules, bot, site):
                task["left"] = rules.get("found_time", 5)
                return
            done["missed"] = True
        elif arg == "wall":            # the wall is planned from where things stand now, and its first part begun
            plan = None if state.get("wall") else _plan_wall(state, rules)
            if not plan:
                done["missed"] = True
            else:
                state["wall"] = dict(plan, t=t, by=bot["id"], closed=False)
                state["ways_v"] = state.get("ways_v", 0) + 1
                kinds = [q["kind"] for q in plan["parts"]]
                events.append({"t": t, "k": "wall", "what": "planned", "bot": bot["id"], "parts": len(kinds), "gates": kinds.count("gate"), "towers": kinds.count("tower"),
                               "box": plan["box"], "pos": list(site)})
                dist, _ = reach(state, rules, bot["pos"])
                first = min(range(len(kinds)), key=lambda i: (dist[plan["parts"][i]["tiles"][0][1] * state["size"][0] + plan["parts"][i]["tiles"][0][0]] % (10 ** 6), i))      # (the nearest it can see a way to)
                plan["parts"][first]["begun"] = True
                bot["task"] = {"kind": "wall", "arg": str(first), "path": _towards(state, rules, bot["pos"], plan["parts"][first]["tiles"][0]), "left": 1, "wait": 0}
                return
        elif building_at(state, site[0], site[1]) or (arg == "bridge" and (_bridge_site(state, rules) or {}).get("foot") != site) or (arg == "house" and house_of(state, bot)) \
                or (lives.own_work(rules, arg) and not lives.wants_site(state, rules, bot, arg)):
            done["missed"] = True          # (something stands there by now; or its mate has marked out a house for the two of them meanwhile)
        else:
            hid = f"h{state['next']}"
            state["next"] += 1
            b = state["buildings"][hid] = {"id": hid, "kind": arg, "pos": list(site), "done": False, "progress": 0.0, "by": bot["id"], "since": t, "touched": t,
                                           "name": "", "need": dict(cost_of(state, rules, arg))}
            if arg == "store":
                b["goods"] = {}
            elif arg == "bridge":          # one work from shore to shore: the longer, the more it takes
                over = _bridge_site(state, rules)
                b.update(span=over["span"], far=over["far"], to=over["to"], saves=over["saves"], work=rules["bridges"]["work"] * len(over["span"]))
            elif arg == "house":           # its builder's own, and of whoever it has a child with
                mate = partner(state, bot)
                b.update(owners=[bot["id"]] + ([mate["id"]] if mate and not house_of(state, mate) else []), level=1)
            elif lives.own_work(rules, arg):     # (lives of their own) its maker's work
                lives.begun(state, rules, bot, b)
            if arg != "bridge" and since(rules, "crops", t):          # the trail that ran here is gone: something stands on it now
                was = (state.get("trails") or {}).pop(f"{site[0]},{site[1]}", 0)
                if was >= (since(rules, "trails", t) or {}).get("trail", 10 ** 9):
                    state["ways_v"] = state.get("ways_v", 0) + 1
            events.append(dict({"t": t, "k": "site", "bot": bot["id"], "building": hid, "kind": arg, "pos": list(site)}, **({"span": len(b["span"]), "to": b["to"]} if arg == "bridge" else {})))
            bot["task"] = {"kind": "help", "arg": hid, "path": [], "left": 1, "wait": 0}     # and at once it brings what it has
            return
    elif kind == "help":
        b = state["buildings"].get(arg)
        job = job_of(b) if b else None
        if job and bot["pos"] != b["pos"]:
            if _go_on(state, rules, bot, b["pos"]):
                task["left"] = 1
                return
            done["missed"] = True
        elif job:
            total = work_of(rules, b)
            stay = _labour(state, rules, bot, task, job, total, events, done, {"building": b["id"], "kind": b["kind"]})
            if job["progress"] >= total and b["done"] and (rules["buildings"].get(b["kind"]) or {}).get("great"):      # a stage of a great work is finished: the next one begins, or it stands
                b["level"] = job["level"]
                del b["up"]
                stages = len(works(state, rules)["stages"]) if works(state, rules) else b["level"]
                _stage(state, rules, b, bot["id"], t) if b["level"] < stages else None
                events.append({"t": t, "k": "work", "bot": bot["id"], "building": b["id"], "kind": b["kind"], "level": b["level"], "of": stages, "pos": b["pos"], "done": b["level"] >= stages,
                               "a": (rules["laws"]["kinds"].get(b["kind"]) or {}).get("a", "a great work"), "does": (rules["laws"]["kinds"].get(b["kind"]) or {}).get("does", "")})
                _feel(bot, "proud", t, 480 if b["level"] >= stages else 240, law_text(rules, b["kind"], "a") if b["kind"] in rules["laws"]["kinds"] else b["kind"])
                if b["level"] >= stages:   # it stands: kept with a feast the next time the bell rings, and what it changes holds from now on
                    state.setdefault("works", {}).setdefault("done", {})[b["kind"]] = t
                    great_a = (rules["laws"]["kinds"].get(b["kind"]) or {}).get("a", "a great work")
                    _moment(state, rules, f"{great_a} was finished", "the " + great_a.split(" ", 1)[1].split(" at ")[0])
                    _count(state, rules, bot, "lasting")
                    if since(rules, "feasts", t):
                        state["feast_due"] = "the feast for the " + law_text(rules, b["kind"], "a").partition(" ")[2] if b["kind"] in rules["laws"]["kinds"] else "the feast for the great work"
            elif job["progress"] >= total and b["done"] and job.get("mend"):      # what the flood damaged is whole again
                del b["up"]
                events.append({"t": t, "k": "mended", "bot": bot["id"], "building": b["id"], "kind": b["kind"], "pos": b["pos"]})
                _feel(bot, "proud", t, 240, b["kind"].replace("_", " "))
            elif job["progress"] >= total and b["done"]:      # a house raised by a step: finer from now on
                b["level"] = job["level"]
                del b["up"]
                events.append({"t": t, "k": "raised", "bot": bot["id"], "building": b["id"], "level": b["level"], "pos": b["pos"], "owners": list(b.get("owners") or ())})
                _feel(bot, "proud", t, 240, "the house")
            elif job["progress"] >= total:
                b["done"] = True
                b.pop("work", None)
                more = {"span": len(b["span"]), "to": b["to"], "far": b["far"]} if b["kind"] == "bridge" else {"owners": list(b.get("owners") or ())} if b["kind"] == "house" or lives.own_work(rules, b["kind"]) else {}
                events.append(dict({"t": t, "k": "built", "bot": bot["id"], "building": b["id"], "kind": b["kind"], "pos": b["pos"]}, **more))
                if lives.own_work(rules, b["kind"]):    # (lives of their own) somebody's work stands: named after its maker, and what it set its heart on has come true
                    lives.built(state, rules, b, bot, events)
                if b["kind"] == "monument" and culture(state, rules) and not stone_lines(state) and not state.get("carve"):
                    state["carve"] = {"t": 0, "why": f"{state['name']} was founded"}       # (the first line it carves: for its founding)
                if b["kind"] in ("monument", "bridge"):    # something that will stand when they are gone: whoever laid it out, and whoever finished it
                    for who in {bot["id"], b.get("by")} & set(state["bots"]):
                        _count(state, rules, state["bots"][who], "lasting")
                _feel(bot, "proud", t, 240, b["kind"].replace("_", " "))
                if (rules["buildings"].get(b["kind"]) or {}).get("great") and works(state, rules):      # the first storey of a great work stands: its second stage begins at once
                    b["level"] = 1
                    if state.get("works", {}).get("wanted") == b["kind"]:
                        state["works"]["wanted"] = ""
                    _stage(state, rules, b, bot["id"], t)
                if b["kind"] == "shelter" and not bot["home"]:
                    bot["home"] = b["id"]
                elif b["kind"] == "house":
                    _move_in(state, rules, b, events)
            elif stay:
                task["left"], again = 10, True
    elif kind == "herd":
        pen = state["buildings"].get(arg)
        goal = task["spot"] if task.get("out") else (pen["pos"] if pen else bot["pos"])
        if not pen or not pen["done"]:
            done["missed"] = True
        elif abs(bot["pos"][0] - goal[0]) + abs(bot["pos"][1] - goal[1]) > (2 if task.get("out") else 0):
            if _go_on(state, rules, bot, goal):
                task["left"] = 8
                return
            done["missed"] = True
        elif task.get("out"):          # among the sheep: as many as the pen has room for come along
            flock = [s for s in _beasts(state, "sheep") if not s.get("pen") and not s.get("with") and s["flock"] == task["spot"]][:_pen_room(state, rules, pen, herd=True)]
            for s in flock:
                s["with"] = bot["id"]
            if flock:
                task.update(out=False, legs=0, path=_towards(state, rules, bot["pos"], pen["pos"]), left=8)
                return
            done["missed"] = True
        else:                          # home: into the pen with them
            flock = [s for s in _beasts(state, "sheep") if s.get("with") == bot["id"]]
            for s in flock:
                s.pop("with")
                s.update(pen=pen["id"], pos=list(pen["pos"]), flock=list(pen["pos"]))        # (with the wool they have on them)
            for _ in flock:
                _used(state, rules, bot, "herd", events)
            if flock:
                events.append({"t": t, "k": "herded", "bot": bot["id"], "n": len(flock), "building": pen["id"], "pos": list(pen["pos"])})
            else:
                done["missed"] = True
    elif kind == "shear":
        pen = state["buildings"].get(arg)
        if pen and bot["pos"] != pen["pos"]:
            if _go_on(state, rules, bot, pen["pos"]):
                task["left"] = _takes(state, rules, bot, "herd", rules["flocks"]["shear"])
                return
            done["missed"] = True
        elif pen:
            n = 0
            for s in _beasts(state, "sheep"):
                if s.get("pen") == pen["id"] and s["wool"] <= t:
                    s["wool"] = t + rules["flocks"]["wool_days"] * rules["day"]
                    n += 1
            fits = min(n, room(rules, bot, "wool"))
            if fits:
                bot["pack"]["wool"] = bot["pack"].get("wool", 0) + fits
            for st in _stores(state):
                put = min(n - fits, _room(rules, st, "wool"))
                if put:
                    st["goods"]["wool"] = st["goods"].get("wool", 0) + put
                    fits += put
            done["got"] = n
            if n:
                _used(state, rules, bot, "herd", events)
                events.append({"t": t, "k": "sheared", "bot": bot["id"], "n": n, "building": pen["id"], "pos": list(pen["pos"])})
    elif kind == "move":
        house = state["buildings"].get(arg)
        free_ = bool(house) and house["kind"] == "house" and house["done"] and not [o for o in house.get("owners") or () if o in state["bots"]] and not house_of(state, bot)
        if free_ and bot["pos"] != house["pos"]:
            if _go_on(state, rules, bot, house["pos"]):
                task["left"] = 5
                return
            done["missed"] = True
        elif free_:
            mate = partner(state, bot)
            house["owners"] = [bot["id"]] + ([mate["id"]] if mate and not house_of(state, mate) else [])
            _move_in(state, rules, house, events)
            events.append({"t": t, "k": "moved", "bot": bot["id"], "building": house["id"], "owners": list(house["owners"]), "pos": house["pos"]})
        else:
            done["missed"] = True
    elif kind == "wall":
        wall = state.get("wall")
        part = wall["parts"][int(arg)] if wall and arg.isdigit() and int(arg) < len(wall["parts"]) else None
        if part and not part["done"] and bot["pos"] != part["tiles"][0]:
            if _go_on(state, rules, bot, part["tiles"][0]):
                task["left"] = 1
                return
            done["missed"] = True
        elif part and not part["done"]:
            stay = _labour(state, rules, bot, task, part, part["work"], events, done, {"building": "", "kind": "wall", "part": int(arg)})
            if part["progress"] >= part["work"]:        # it stands: nobody walks through it any more (through a gate they do), and what stood in its line is gone
                part["done"] = True
                part.pop("begun", None)
                state["ways_v"] = state.get("ways_v", 0) + 1
                for x, y in part["tiles"] if part["kind"] != "gate" else ():
                    (state.get("trails") or {}).pop(f"{x},{y}", None)
                    if state["nodes"].pop(f"{x},{y}", None):
                        state["nodes_v"] += 1
                for o in state["bots"].values() if part["kind"] != "gate" else ():       # whoever stood on it while building steps down, should there be no ground beside it;
                    if any(abs(o["pos"][0] - x) + abs(o["pos"][1] - y) <= 2 for x, y in part["tiles"]):      # and so does whoever stands on the next part and is shut in by this one
                        _step_off(state, rules, o)
                stand = sum(1 for q in wall["parts"] if q["done"])
                ev = {"t": t, "k": "wall", "what": "part", "bot": bot["id"], "part": int(arg), "kind": part["kind"], "done": stand, "of": len(wall["parts"]), "pos": part["tiles"][0]}
                if part["kind"] != "wall" or stand == len(wall["parts"]):
                    _count(state, rules, bot, "lasting")
                if stand == len(wall["parts"]):         # the ring is closed
                    wall["closed"] = True
                    ev["closed"] = True
                    _moment(state, rules, "the town's wall was closed", "the wall")
                    _feel(bot, "proud", t, 480, "the town's wall")
                events.append(ev)
            elif stay:
                task["left"], again = 10, True
        else:
            done["missed"] = True
    elif kind in ("leisure", "pick"):    # (lives of their own) what came of an hour of free time, or of taking fruit
        if lives.finish(state, rules, bot, task, done, events, rng):
            return
    elif kind in tales.TASKS:            # (something happens every day) what came of something done about an incident
        if tales.finish(state, rules, bot, task, done, events):
            return
    elif kind == "explore":            # whoever looks around sometimes comes back with something to eat, except in winter
        if task.get("spot") and bot["pos"] != task["spot"] and _go_on(state, rules, bot, task["spot"]):
            task["left"] = 5           # (not there yet: the next stretch)
            return
        luck = rng.random()
        if since(rules, "walks", t):
            bot["walked"] = t
        _count(state, rules, bot, "walks")
        if luck < rules.get("forage", 0) and clock(state, rules)["season"] != "winter" and room(rules, bot, "food") > 0:
            n = min(2 if luck < rules["forage"] / 3 else 1, room(rules, bot, "food"))
            bot["pack"]["food"] = bot["pack"].get("food", 0) + n
            done.update(got=n, res="food")
            _count(state, rules, bot, "finds")
        if since(rules, "marks", t):       # it has looked around: that part of the land is known from now on, and what lies in it is found
            if task.get("spot"):
                bot["looked"] = t
            n, seen = rules["marks"]["block"], state.setdefault("seen", {})
            for x, y in ([task["spot"]] if task.get("spot") else []) + [bot["pos"]]:      # (a part it could not get to counts too: nobody tries for ever)
                if f"{x // n},{y // n}" not in seen:
                    seen[f"{x // n},{y // n}"] = t
                    done["new"] = True
            lives.explored(state, rules, bot)
            _look(state, rules, bot, events, far=rules["marks"]["find"] + 2)
    elif kind == "wish":
        rule = watcher(state, rules)
        if not rule or bot["pos"] != task.get("spot") or wish_for(state, rules, bot) != arg:       # (someone else has asked today meanwhile, or the town no longer lacks it)
            done["missed"] = True
        else:
            w = _watch(state)
            wid, w["next"] = f"w{w['next']}", w["next"] + 1
            at = "shrine" if any(b["kind"] == "shrine" and b["done"] and max(abs(b["pos"][0] - bot["pos"][0]), abs(b["pos"][1] - bot["pos"][1])) <= 1 for b in state["buildings"].values()) else "fire"
            w["wishes"].append({"id": wid, "bot": bot["id"], "kind": arg, "t": t, "until": t + rule["wish"]["wait"]})
            w["wished"], bot["wished"] = t // rules["day"], t
            if arg == "sign":
                w["signed"] = t // rules["day"]
            bot["pause"] = max(bot.get("pause", 0), 6)      # (it stands there a moment longer: what it asked is still in the air)
            events.append({"t": t, "k": "wish", "bot": bot["id"], "wish": wid, "kind": arg, "what": rule["wish"]["kinds"][arg], "at": at, "pos": list(bot["pos"])})
    elif kind == "outing":
        m = (state.get("marks") or {}).get(arg)
        if not m or bot["pos"] != m["pos"]:
            done["missed"] = True
        else:
            place = place_rule(rules, m["kind"])
            bot.setdefault("been", {})[arg] = t
            done["place"] = m["kind"]
            bath = work_done(state, rules, "bathhouse") if m["kind"] == "spring" else None
            if place.get("rest"):
                bot["energy"] = round(min(100.0, bot["energy"] + place["rest"] * (bath or {}).get("rest", 1)), 3)
            if bath:                       # (in a bathhouse the warm water mends, too)
                bot["health"] = round(min(100.0, bot["health"] + bath["heal"]), 3)
                done["bath"] = True
            if place.get("warm"):          # the warmth of the water stays in the bones for hours: the cold does not bite meanwhile
                bot["warm"] = t + place["warm"]
            if place.get("glad"):
                _feel(bot, "delighted", t, place["glad"], {"spring": "a bath in the hot spring", "greattree": "a while under the giant tree"}.get(m["kind"]) or places.glad(state, rules, m["kind"]) or "the view from up there")
            if place.get("sight"):         # from up there every part of the land within sight counts as looked at, and what lies in it is found
                n, seen, new = rules["marks"]["block"], state.setdefault("seen", {}), 0
                for bx, by, _ in _blocks(state, rules):
                    if f"{bx},{by}" not in seen and max(abs(bx * n + n // 2 - m["pos"][0]), abs(by * n + n // 2 - m["pos"][1])) <= place["sight"]:
                        seen[f"{bx},{by}"] = t
                        new += 1
                if new:
                    done["new"] = new
                _look(state, rules, bot, events, far=place["sight"], how="crag")
                due = state.get("wolves_due") or {}
                if due.get("come") and not due.get("seen") and wolf_weather(state, rules) and due.get("day") == clock(state, rules)["day"]:
                    due["seen"] = bot["id"]            # a pack in the hills, hours before dark: the town will know
                    _feel(bot, "afraid", t, 180)
                    events.append({"t": t, "k": "sighted", "bot": bot["id"], "mark": arg, "pos": list(m["pos"])})
            if m["kind"] in places.KINDS:      # (more places, engine 32) what the first to look round finds; a swim; two together
                places.visited(state, rules, bot, m, done, events)
            events.append({"t": t, "k": "visited", "bot": bot["id"], "mark": arg, "kind": m["kind"], "pos": list(m["pos"])})
    elif kind == "farm":
        b = state["buildings"].get(arg)
        if b and b["done"] and bot["pos"] != b["pos"]:
            if _go_on(state, rules, bot, b["pos"]):
                task["left"] = _takes(state, rules, bot, "farm", 25)
                return
            done["missed"] = True
        elif b and b["done"]:
            _used(state, rules, bot, "farm", events)
            if b.get("ready"):
                whole = "crop" not in b
                n = left = b.pop("crop", None) or int(rules["buildings"]["field"]["yield"] * (work_done(state, rules, "mill") or {}).get("yield", 1))      # what stands on the field (half as much again where a mill grinds it)
                share = law(state, rules, "offering") if whole else None
                if share and n > share["share"] and any(q["kind"] == "shrine" and q["done"] for q in state["buildings"].values()):
                    n = left = n - share["share"]          # the town's custom: a share of every harvest is left at the shrine
                    events.append({"t": t, "k": "offered", "bot": bot["id"], "n": share["share"]})
                fits = min(left, room(rules, bot, "food"))
                if fits:
                    bot["pack"]["food"] = bot["pack"].get("food", 0) + fits
                    left -= fits
                for s in _stores(state):                   # what the harvester can't carry goes to the store
                    put = min(left, _room(rules, s, "food"))
                    if put:
                        s["goods"]["food"] = s["goods"].get("food", 0) + put
                        left -= put
                done["got"] = n - left
                _count(state, rules, bot, "harvests")
                if left:                                   # and what fits nowhere stays on the field, for whoever comes next
                    b["crop"] = left
                    bot["task"] = None
                    events.append(done)
                    return
                b["ready"] = False
            b["planted"], b["grown"] = t, 0
    if again:
        return
    bot["task"] = None
    events.append(done)


def _make(state, rules, bot, rng, events, done):
    """It has stood at the workplace for as long as the thing takes: the materials are taken (from what it carries and
    from the store), and the thing is there. A tool is its own from now on; cloth, bricks and iron it carries, or lays
    in the store's yard; a garment it puts on, or carries to whoever it made it for."""
    task, t = bot["task"], state["tick"]
    what, _, rest = task["arg"].partition(":")
    place = state["buildings"].get(task.get("at"))
    tool = what in (rules.get("tools") or {})
    rule = (rules["tiers"].get(rest) if tool else rules["make"].get(what)) or {}
    if (what, rest) == ("cloth", "wool") and rules.get("flocks"):      # woven from wool instead of reeds, in half the time
        rule, rest = dict(rule, **{"from": rules["flocks"]["cloth"], "time": rule["time"] // 2}), ""
    if not place or not place["done"] or not rule:
        done["missed"] = True
        return
    if bot["pos"] != place["pos"]:
        if _go_on(state, rules, bot, place["pos"]):
            task["left"] = _takes(state, rules, bot, rule.get("skill", ""), rule["time"])
            bot["task"] = dict(task)       # (still at it: the caller sees a new task and leaves it be)
            done["on"] = True
            return
        done["missed"] = True
        return
    if any(_have(state, bot, res) < n for res, n in rule["from"].items()):
        done["missed"] = True              # someone else has used what it counted on
        return
    for res, n in sorted(rule["from"].items()):
        _spend(state, bot, res, n)
    _used(state, rules, bot, rule.get("skill", ""), events)
    made = {"t": t, "k": "made", "bot": bot["id"], "what": what, "at": place["id"]}
    key = f"{rest} {what}" if tool else what
    count = state.setdefault("made", {})
    count[key] = count.get(key, 0) + 1
    if count[key] == 1:
        made["first"] = True               # the first of its kind in the town: that is told
    if tool:
        bot.setdefault("tools", {})[what] = [rest, rules["tiers"][rest]["uses"]]
        made["tier"] = rest
    elif what in (rules.get("clothes") or {}):
        hue = (bot["hue"] + 97 + rng.randint(0, 11) * 30) % 360          # a colour of its own, not its maker's
        garment = [hue, t + rules["clothes"][what]["days"] * rules["day"]]
        other = state["bots"].get(rest) if rest else None
        if other and other is not bot:     # for someone else: it carries it there
            bot["gift"], bot["gift_for"] = [what] + garment, other["id"]
            made["for"] = other["id"]
            dist, prev = reach(state, rules, bot["pos"])
            way = _way(state, prev, other["pos"])[:-1] if dist[other["pos"][1] * state["size"][0] + other["pos"][0]] >= 0 else _towards(state, rules, bot["pos"], other["pos"])
            events.append(made)
            bot["task"] = {"kind": "give", "arg": other["id"], "path": way, "left": rules["talk_time"], "wait": 0, "thing": what}
            return
        bot.setdefault("wear", {})[what] = garment
    else:
        n = rule["gives"]
        fits = min(n, room(rules, bot, what))
        if fits:
            bot["pack"][what] = bot["pack"].get(what, 0) + fits
        for s in _stores(state):           # what it can't carry lies in the store's yard
            put = min(n - fits, _room(rules, s, what))
            if put:
                s["goods"][what] = s["goods"].get(what, 0) + put
                fits += put
        made["n"] = n
    events.append(made)


def _fetch_food(state, rules, bot):
    """The body of a starving bot that carries nothing to eat goes for food by itself: to the store if that has some,
    else to the nearest food on the whole land, however far (the one thing a body looks beyond REACH for). Returns
    the task, or None when there is no food it could walk to."""
    dist, prev = reach(state, rules, bot["pos"], far=True)
    w = state["size"][0]
    storm = weather(state, rules)["sky"] == "storm"
    best = None
    for s in _stores(state):
        d = dist[s["pos"][1] * w + s["pos"][0]]
        if s["goods"].get("food", 0) > 0 and d >= 0 and (best is None or d < best[0]):
            best = (d, list(s["pos"]), "take")
    for key in sorted(state["nodes"]):
        n = state["nodes"][key]
        if n["stock"] > 0 and rules["nodes"][n["kind"]]["gives"] == "food" and not (storm and n["kind"] == "fish"):
            x, _, y = key.partition(",")
            d = dist[int(y) * w + int(x)]
            if d >= 0 and (best is None or d < best[0]):
                best = (d, [int(x), int(y)], "gather")
    if not best:
        return None
    _, spot, kind = best
    task = {"kind": kind, "arg": "food", "path": _way(state, prev, spot), "left": 3, "wait": 0, "reflex": True}
    if kind == "gather":
        node = state["nodes"][f"{spot[0]},{spot[1]}"]["kind"]
        task.update(spot=spot, left=_takes(state, rules, bot, WORK.get(node, ""), rules["nodes"][node]["time"]), got=0)
    return task


def step(state, rules) -> list:
    """Move the world on by one tick. Returns what happened, as events."""
    rng = Rng(state["rng"])
    state["tick"] += 1
    t = state["tick"]
    events = []
    now = clock(state, rules)
    needs = rules["needs"]
    w = state["size"][0]
    if now["minute"] == 0:
        events.append({"t": t, "k": "day", "day": now["day"], "season": now["season"], "year": now["year"]})
        if culture(state, rules) and not stone_lines(state) and not state.get("carve") and _monument(state):
            state["carve"] = {"t": 0, "why": f"{state['name']} was founded"}      # (a monument with nothing carved into it: its first words are for the founding; also in a town from before)
    winter = now["season"] == "winter"
    sky = weather(state, rules)
    falls, storm, cold = sky["sky"] in ("rain", "storm", "snow"), sky["sky"] == "storm", sky["cold"]
    force = rules.get("weather") or {}
    if t % BLOCK == 0 and not sky.get("none"):
        was = weather(state, rules, t - 1)["sky"]
        if was != sky["sky"] and not weather(state, rules, t - 1).get("none"):
            events.append({"t": t, "k": "sky", "sky": sky["sky"], "was": was})
        if storm and not sky.get("blizzard"):              # a storm undoes some of the work on whatever stands unfinished; behind a closed wall it undoes nothing (a blizzard is snow, not a gale)
            for hid in sorted(state["buildings"]):
                b = state["buildings"][hid]
                job, work = job_of(b), work_of(rules, b)
                lost = round(min(job["progress"], 0.05 * work * force.get("storm", 1.0)), 2) if job and b["kind"] != "field" and not walled(state, b["pos"]) else 0
                if lost > 0:
                    job["progress"] = round(job["progress"] - lost, 2)
                    events.append({"t": t, "k": "storm", "building": hid, "kind": b["kind"], "lost": int(round(100 * lost / work))})
            for part in (state.get("wall") or {}).get("parts", ()):
                lost = round(min(part["progress"], 0.05 * part["work"] * force.get("storm", 1.0)), 2) if not part["done"] else 0
                if lost > 0:
                    part["progress"] = round(part["progress"] - lost, 2)
                    events.append({"t": t, "k": "storm", "building": "", "kind": "wall", "lost": int(round(100 * lost / part["work"]))})
            tales.storm(state, rules, events)          # (something happens every day: now and then a storm fells a stretch of forest)
    if t % 60 == 0:   # once an hour: has the camp become a village, the village a town? has someone's dream come true? has someone earned a byname?
        _grow(state, rules, events)
        _dreams(state, rules, events)
        _wishes(state, rules, events)
        _titles(state, rules, events)
        _fevers(state, rules, events, rng)
        lives.hourly(state, rules, events)
    if t % 20 == 0 and (state.get("wall") or {}).get("parts"):      # a wall never cuts ground off: looked at once, and again whenever a bridge is marked out
        spans = sum(1 for b in state["buildings"].values() if b["kind"] == "bridge")
        if state["wall"].get("bridges") != spans:
            state["wall"]["bridges"] = spans
            _mend_wall(state, rules)
    if t % 20 == 0 and state.get("laws"):
        _lay_down(state, rules)
    if t % 20 == 0:   # things grow back, fields ripen; rain helps what grows
        rain = sky["sky"] in ("rain", "storm") and not winter
        dry = upon(state, rules, "drought")
        slow = rules["calamities"]["kinds"]["drought"]["grow"] if dry else 1
        for key in sorted(state["nodes"]):
            n = state["nodes"][key]
            rule = rules["nodes"][n["kind"]]
            if n["stock"] == 0 and n["back"]:
                if rain and rule.get("rain", n["kind"] == "berries"):
                    n["back"] -= 10
                elif dry and rule.get("rain", n["kind"] == "berries"):       # (and what the rain helps comes back half as fast without any)
                    n["back"] += 10
                if t >= n["back"] and (rule["winter"] or not winter):
                    n["stock"], n["back"] = rule["stock"], 0
                    state["nodes_v"] += 1
        for b in state["buildings"].values():
            if b["kind"] == "field" and b["done"] and b.get("planted") and not b.get("ready") and not winter:
                b["grown"] = b.get("grown", 0) + int((30 if rain else 20) * slow)
                if b["grown"] >= rules["buildings"]["field"]["grow"]:
                    b["ready"] = True
    rule, meet = since(rules, "assembly", t), state.get("assembly")
    graves, burial = since(rules, "funerals", t), state.get("burial")
    if graves and burial and not meet and now["minute"] == graves["at"] and not storm:
        # The bell tolls: whoever died in the night is laid to rest this morning, and those who knew them are called
        dead = [d for d in burial["dead"] if d in state["gone"]]
        grave = next((g for g in state.get("graves", []) if dead and g["id"] == dead[0]), None)
        if grave and state["bots"]:
            invited = _mourners(state, rules, dead)
            state["assembly"] = {"t": t, "pos": list(grave["pos"]), "site": "", "open": 0, "end": 0, "came": [], "votes": {}, "kind": "funeral", "dead": dead,
                                 "names": [state["gone"][d]["name"] for d in dead], "invited": invited}
            for bid in invited:
                bot = state["bots"][bid]
                if bot["task"] and bot["task"]["kind"] in STOPS and not bot["task"].get("reflex"):
                    bot["task"] = None
            events.append({"t": t, "k": "bell", "pos": list(grave["pos"]), "site": "", "kind": "funeral", "names": state["assembly"]["names"]})
        state["burial"] = None
    elif rule and not meet and now["minute"] == rule["at"]:
        # The bell: every evening once the town has a meeting place, every third evening in the middle of the town before that; and on a feast day
        place = next((state["buildings"][k] for k in sorted(state["buildings"]) if state["buildings"][k]["kind"] == "meeting_place" and state["buildings"][k]["done"]), None)
        feast = feast_today(state, rules)
        wed = wedding_due(state, rules, now=True) if not feast else None      # (a feast day comes first: the wedding is held the evening after; and not while one of the two lies ill)
        if len(grown(state, rules)) >= rule["least"] and (place or feast or wed or now["day"] % rule["every"] == 0) and not storm:       # (nobody is called out into a storm)
            state["assembly"] = {"t": t, "pos": list(place["pos"] if place else state["center"]), "site": place["id"] if place else "", "open": 0, "end": 0, "came": [], "votes": {}}
            if feast:
                state["assembly"].update(kind="feast", name=feast)
                state.pop("feast_due", None)
            elif wed:                  # a wedding is a feast the town keeps for two
                feast = f"the wedding of {state['bots'][wed['a']]['name']} and {state['bots'][wed['b']]['name']}"
                state["assembly"].update(kind="feast", name=feast, wedding=[wed["a"], wed["b"]])
            ear = rule.get("earshot") if since(rules, "marks", t) and not (in_office(state, rules, "speaker") or {}).get("word") else None       # (since they walk far to look around: whoever is too far out does not hear the bell; a speaker sends word)
            away = sorted(k for k, b in state["bots"].items() if ear and abs(b["pos"][0] - state["assembly"]["pos"][0]) + abs(b["pos"][1] - state["assembly"]["pos"][1]) > ear)
            if away:
                state["assembly"]["far"] = away
            for bot in state["bots"].values():         # work stops: everyone chooses anew, and going there is one of the choices
                if bot["task"] and bot["task"]["kind"] in STOPS and not bot["task"].get("reflex") and bot["id"] not in away:
                    bot["task"] = None
            events.append(dict({"t": t, "k": "bell", "pos": state["assembly"]["pos"], "site": state["assembly"]["site"]}, **({"kind": "feast", "name": feast} if feast else {}),
                               **({"wedding": state["assembly"]["wedding"]} if state["assembly"].get("wedding") else {})))
    elif meet and rule:
        kind = meet.get("kind", "")
        here = [k for k in sorted(state["bots"]) if attending(state, state["bots"][k])]
        meet["came"] += [k for k in here if k not in meet["came"]]
        voices = [b["id"] for b in called(state, rules)]
        there = [k for k in here if k in voices]
        least = 1 if kind == "funeral" else 2
        wait, most = (graves["wait"], graves["wait"] + graves["length"] + 60) if kind == "funeral" and graves else (rule["wait"], rule["most"])
        if not meet["open"]:
            coming = [k for k in voices if k not in here and state["bots"][k]["task"] and state["bots"][k]["task"]["kind"] == "attend"]
            enough = len(there) >= least and len(there) * 2 >= len(voices) and not coming and t - meet["t"] >= rule.get("gather", 0)
            couple = [k for k in meet.get("wedding") or () if k in state["bots"]]
            if couple and not all(k in here for k in couple) and t - meet["t"] < most - 30 and any(state["bots"][k]["task"] and state["bots"][k]["task"]["kind"] == "attend" for k in couple if k not in here):
                pass                       # a wedding waits for the two whose wedding it is, while they are on their way
            elif enough or t - meet["t"] >= wait:
                if len(there) >= least:        # half of them are there and nobody else is on the way, or it is time: it begins
                    meet["open"] = t
                    meet["end"] = t + (graves["length"] if kind == "funeral" else rules["feasts"]["length"] if kind == "feast" else rule["length"])
                    _begin(state, rules, meet, here, voices, events, rng)
                else:                      # hardly anyone came: no assembly tonight
                    _disperse(state, rules, events)
        elif t >= meet["end"] or t - meet["t"] >= most or len(there) < least:
            _disperse(state, rules, events)
        elif kind == "feast" and meet.get("open"):              # whoever comes late to a feast still gets something to eat
            _feed(state, rules, meet, here)
    _wolves(state, rules, events, rng, storm)
    _sheep(state, rules, events, rng)
    _guests(state, rules, events, rng, storm)
    _calamities(state, rules, events, rng, now, falls)
    if state.get("beasts"):
        _dogs(state, rules, events)
    tales.turn(state, rules, events)                   # (something happens every day: the storyteller's morning, and what is going on)
    cost = taken = shores = None
    roofs = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["done"] and b["kind"] in ROOFS}
    hidden = bool(since(rules, "marks", t)) and any(not m.get("found") for m in (state.get("marks") or {}).values())       # is there still something on the land that nobody knows of?
    sound = law(state, rules, "dusk")["rest"] if after_dark(state, rules) else 1       # (a town that lays its work down when it gets dark sleeps the better for it)
    springs = {tuple(m["pos"]) for m in found_places(state, "spring")} if since(rules, "marks", t) else set()
    caves = places.dry(state, rules)                    # (more places, engine 32: in a cave nobody gets wet)
    for bid in sorted(state["bots"]):
        bot = state["bots"][bid]
        task = bot["task"]
        working = bool(task) and not task["path"] and task["kind"] in ("gather", "help", "farm", "found", "wall")
        resting = bool(task) and not task["path"] and task["kind"] == "rest"
        age = botlib.stage(bot, t, rules)
        child = age == "child"
        roofed = (bot["pos"][0], bot["pos"][1]) in roofs or (bool(task) and task["kind"] == "outing" and not task["path"] and (tuple(bot["pos"]) in springs or tuple(bot["pos"]) in caves))       # (in the hot spring nobody is cold or wet; in a cave, not wet)
        bot["hunger"] = round(min(100.0, bot["hunger"] + needs["hunger_per_tick"] * (0.6 if resting else 1) * (0.7 if child else 1)), 3)
        if bot["hunger"] >= 65 and t % 20 == 0:
            _count(state, rules, bot, "hungry")
        bot["social"] = round(max(0.0, bot["social"] - needs["social_per_tick"]), 3)
        if resting:
            home = state["buildings"].get(bot["home"]) if bot["home"] else None
            at_home = bool(home) and home["pos"] == bot["pos"]
            gain = needs["rest_shelter"] if at_home else needs["rest_outdoors"] * (0.6 if falls and not roofed else 1)       # a wet bed of grass rests less
            if at_home and home["kind"] == "house":        # under a roof of one's own one rests best, and better the finer the house
                gain = rules["houses"]["levels"][min(home.get("level", 1), len(rules["houses"]["levels"])) - 1].get("rest", gain)
            bot["energy"] = round(min(100.0, bot["energy"] + gain * sound), 3)
        else:
            out_in_it = needs.get("storm_energy", 0.02) if storm and not roofed else 0
            bot["energy"] = round(max(0.0, bot["energy"] - needs["energy_per_tick"] - (needs["work_energy"] if working else 0) - out_in_it), 3)
        bitten = cold and not roofed and t >= bot.get("warm", 0)       # the cold bites whoever has no roof over its head (and has not just come from the hot spring)
        warm, dry = _warmth(rules, bot) if bot.get("wear") else (1.0, False)       # less so in a cloak or a scarf; and a cloak or a hat keeps the rain off
        if bot["hunger"] >= 100:
            bot["health"] = round(bot["health"] - needs["starve_damage"], 3)
        elif bot["hunger"] < 60 and bot["health"] < 100 and not bitten and not bot.get("ill"):
            bot["health"] = round(min(100.0, bot["health"] + needs["heal"]), 3)
        if bitten:
            deep = rules["calamities"]["kinds"]["blizzard"]["cold"] if storm and sky.get("blizzard") else 1       # (in a blizzard the cold bites harder)
            bot["health"] = round(bot["health"] - needs.get("cold_damage", 0.03) * force.get("cold", 1.0) * (1.5 if age == "elder" else 1) * warm * deep, 3)
            bot["chilled"] = t
        if bot.get("ill") and rules.get("ills"):       # a fever: it passes with rest, and wears down whoever stays on its feet or goes hungry
            _mend(state, rules, bot, events, resting, roofed, age == "elder")
        if bot["said"] and t - bot["said"][0] > (bot["said"][3] + 2 if len(bot["said"]) > 3 else 40):
            bot["said"] = None
        if bot.get("feel") and t >= bot["feel"][1]:
            bot["feel"] = None
        if bot.get("vision") and t - bot["vision"][1] >= (rules.get("visions") or {}).get("days", 1) * rules["day"]:
            del bot["vision"]              # a dream that was sent fades after a day
        if (falls or bitten) and not roofed and (not bot.get("feel") or bot["feel"][0] in ("soaked", "freezing", "delighted")):
            if bitten:
                _feel(bot, "freezing", t, 30)
            elif sky["sky"] != "snow" and not (dry and not storm):       # rain: most are soaked, a few love it; under a hat or in a cloak it runs off (a storm goes through everything)
                loves = "rain" in str(bot.get("likes") or "") and not storm
                _feel(bot, "delighted" if loves else "soaked", t, 30, "the rain" if loves else "")
        # reflexes: a starving body eats what it carries, or goes for food if it carries none; an exhausted one drops asleep
        if bot["hunger"] >= STARVING and bot["pack"].get("food", 0) > 0:
            if not (task and task["kind"] == "eat"):
                task = bot["task"] = {"kind": "eat", "arg": "", "path": [], "left": rules["eat_time"], "wait": 0, "reflex": True}
        elif (bot["hunger"] >= STARVING and t >= bot.get("fetch_at", 0)
              and not (task and (task["kind"] == "raise" or (task["kind"] in ("gather", "take") and task["arg"] == "food")))):
            fetch = _fetch_food(state, rules, bot)
            if not fetch and state.get("wall") and _step_off(state, rules, bot):       # (walled in, in a world from before: down from the wall first)
                fetch = _fetch_food(state, rules, bot)
            if fetch:
                task = bot["task"] = fetch
            else:
                bot["fetch_at"] = t + 30           # nothing to eat anywhere it can walk to: it looks again in a while
        elif bot["energy"] <= 0 and not resting:
            task = bot["task"] = {"kind": "rest", "arg": "", "path": [], "left": 10, "wait": 0, "reflex": True}
        if bot.get("pause", 0) > 0:        # someone is talking with it: it stays and listens, unless its body has taken over
            bot["pause"] -= 1
            if not (task and task.get("reflex")):
                continue
        if not task:
            bot["idle"] += 1
            continue
        if task["kind"] in ("talk", "give") and not task["path"] and not task.get("met"):
            other = anyone(state, task["arg"])
            asleep = other and other["task"] and other["task"]["kind"] in ("rest", "raise") and not other["task"]["path"]
            if other and not asleep and abs(other["pos"][0] - bot["pos"][0]) + abs(other["pos"][1] - bot["pos"][1]) <= 3:
                task["met"] = True         # the other stops what it is doing for as long as they talk
                other["pause"] = max(other.get("pause", 0), task["left"])
                _count(state, rules, other, "visits")
                if other["task"] and other["task"]["kind"] == "talk" and other["task"]["arg"] == bid and not other["task"].get("met"):
                    other["task"] = None   # it was on its way over for the very same talk: that is this one
                more = {"thing": task["thing"]} if task.get("thing") else {}
                if task.get("teach"):      # one shows the other how a piece of work is done
                    more["teach"] = task["teach"]
                if other.get("guest"):     # someone from elsewhere: what there is to hear from them
                    more.update(guest=other["guest"], told=news_of(other) if other["guest"] == "trader" else past_of(state, rules, other))
                events.append(dict({"t": t, "k": "greet", "a": bid, "b": other["id"], "gift": task["kind"] == "give"}, **more))
            else:
                task["left"] = 1           # nobody there to talk to
        if task["kind"] == "attend" and not task["path"]:
            if not state.get("assembly"):
                bot["task"] = None
            elif bot["pos"] != task["spot"]:       # its way ended before it got there: the next stretch, or it gives up
                if not _go_on(state, rules, bot, task["spot"]):
                    bot["task"] = None
            else:                                  # there, among the others: that is company
                bot["social"] = round(min(100.0, bot["social"] + rules["assembly"]["social"]), 3)
            continue
        if task["kind"] == "rest" and task.get("spot") and not task["path"] and not task.get("reflex"):
            if bot["pos"] != task["spot"] and _go_on(state, rules, bot, task["spot"]):
                pass                               # the next stretch of the way home
            else:
                task.pop("spot")                   # home, or no way there: it lies down where it is
        if task["path"]:
            if task["wait"] <= 0:
                if cost is None:
                    cost = _costs(state, rules)
                nx, ny = task["path"][0]
                task["wait"] = cost[ny * w + nx] or 1
                if bot.get("ill") and rules.get("ills"):       # with a fever every step is slow
                    task["wait"] = int(task["wait"] * rules["ills"]["slow"] + 0.5)
                if task.get("slow"):                           # (a footrace: the slower runners lose a step now and then)
                    tales.on_step(bot, task)
            task["wait"] -= 1
            if task["wait"] <= 0:
                bot["pos"] = task["path"].pop(0)
                if taken is None:
                    taken = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["kind"] != "bridge"}
                    shores = {tuple(b["far"]) for b in state["buildings"].values() if b["kind"] == "bridge" and b["done"] and b.get("far")}
                _tread(state, rules, bot["pos"], taken)
                if hidden:
                    _look(state, rules, bot, events)
                if shores and tuple(bot["pos"]) in shores and not (bot.get("tally") or {}).get("crossed"):
                    _count(state, rules, bot, "crossed")       # it has stood on the far shore
            continue
        task["left"] -= 1
        if task["left"] <= 0:
            _finish(state, rules, bot, rng, events)
    weak = (rules.get("ills") or {}).get("hungry", 101)
    for bot in state["bots"].values():   # nobody dies of anything but hunger or old age: whoever has eaten in time, and
        if bot["health"] <= 0 and bot["hunger"] < 100:       # whoever is only cold, hangs on by a thread
            if not (bot.get("ill") and (bot["hunger"] >= weak or botlib.stage(bot, t, rules) == "elder")):      # (but a fever takes the old, and whoever goes hungry with it)
                bot["health"] = 1.0
    if now["minute"] == 0 and watcher(state, rules) and (state.get("watch") or {}).get("deeds"):      # what the town believes fades a little with every day on which nothing comes
        fade = rules["watcher"]["belief"]["fade"] * (0 if law(state, rules, "offering") else (law(state, rules, "ourselves") or {}).get("fade", 1))
        for bid in sorted(state["bots"]):
            if state["bots"][bid].get("belief"):
                _moved(state["bots"][bid], -fade)
    if now["minute"] == 0:   # once a day: stored food spoils a little; old age, and those who starved; old grudges fade
        for s in _stores(state):
            if s["goods"].get("food", 0) > 0:
                keeps = (work_done(state, rules, "mill") or {}).get("spoil", 1) * (in_office(state, rules, "keeper") or {}).get("spoil", 1)      # (flour and bread keep; and so does what a keeper looks after)
                s["goods"]["food"] -= int(s["goods"]["food"] * rules["spoil_per_day"] * keeps + rng.random())
        for hid in sorted(state["buildings"]):          # a site nobody has touched for five days is given up
            b = state["buildings"][hid]
            if not b["done"] and t - b.get("touched", b["since"]) > 5 * rules["day"]:
                del state["buildings"][hid]
                for o in state["bots"].values():
                    if o["task"] and o["task"].get("arg") == hid:
                        o["task"] = None
                events.append({"t": t, "k": "abandoned", "building": hid, "kind": b["kind"]})
            elif b["done"] and b.get("up") and not b["up"].get("mend") and not (rules["buildings"].get(b["kind"]) or {}).get("great") and t - b["up"].get("touched", b["up"]["since"]) > 5 * rules["day"]:      # and so is the raising of a house (the house stays as it was; a great work waits for as long as it takes)
                del b["up"]
                for o in state["bots"].values():
                    if o["task"] and o["task"]["kind"] == "help" and o["task"].get("arg") == hid:
                        o["task"] = None
                events.append({"t": t, "k": "abandoned", "building": hid, "kind": b["kind"], "raising": True})
        life = rules["life"]
        rite = (kin(state, rules) or {}).get("of_age")
        for bid in [k for k in state.get("of_age") or [] if k in state["bots"]] if rite else ():      # whoever came of age yesterday and was given no trade takes one by itself
            work = trade_for(state, rules, state["bots"][bid])
            if work:
                _take_trade(state, rules, state["bots"][bid], work, events)
        if rite:
            state["of_age"] = [k for k in sorted(state["bots"], key=lambda k: int(k[1:])) if state["bots"][k].get("parents") and not state["bots"][k].get("guest")
                               and botlib.age_days(state["bots"][k], t, rules) == life["adult_days"] and trades_open(state, rules)]      # (born in the town: the founders and whoever came were grown already)
        for bid in sorted(state["bots"]):
            bot = state["bots"][bid]
            days = botlib.age_days(bot, t, rules)
            old = days >= life["old_days"] and rng.random() < 0.004 + 0.05 * (days - life["old_days"]) / max(1, life["max_days"] - life["old_days"])
            if bot["health"] <= 0 or old or days >= life["max_days"]:
                starved = bot["health"] <= 0
                fever = starved and bool(bot.get("ill")) and bot["hunger"] < 100
                why = "a fever" if fever else ("hunger and cold" if t - bot.get("chilled", -10 ** 9) < rules["day"] else "hunger") if starved else "old age"
                starved = starved and not fever
                state["gone"][bid] = dict({"id": bid, "name": bot["name"], "born": bot["born"], "died": t, "why": why, "parents": bot["parents"], "hue": bot["hue"]},
                                          **({"sex": bot["sex"]} if bot.get("sex") else {}),
                                          **({"shape": bot["shape"], "look": bot.get("look"), **{k: bot[k] for k in ("came", "trade") if bot.get(k) is not None}} if kin(state, rules) else {}))      # (its face, for the families)
                del state["bots"][bid]
                for b in state["buildings"].values():       # what was its own is its own no longer (see _households)
                    if bid in (b.get("owners") or ()):
                        b["owners"] = [o for o in b["owners"] if o != bid]
                for o in state["bots"].values():            # and whoever was its mate is alone
                    if o.get("pair") == bid:
                        del o["pair"]
                left = [state["bots"][k] for k in sorted(state["bots"])]
                had = sorted((o for o in left if o["pack"].get("food", 0) >= 4), key=lambda o: (-o["pack"]["food"], o["id"]))[:2]
                for o in left:
                    if o["task"] and o["task"].get("arg") == bid:
                        o["task"] = None
                    if o["bonds"].get(bid, {}).get("l", 0) > 0.3:
                        _feel(o, "grieving", t, rules["day"], bot["name"])
                        for p in had if starved else ():       # and it doesn't forgive those who had food to spare
                            _grudge(state, o, p, f"{p['name']} had food while {bot['name']} starved", like=-0.2)
                # what the story will want to know: what it carried, when it last ate, whether it had a bed, and whether there was food it could have walked to
                dead = {"t": t, "k": "died", "bot": bid, "name": bot["name"], "sex": bot.get("sex", ""), "why": why, "days": days, "pack": {r: n for r, n in bot["pack"].items() if n},
                        "ate": bot.get("ate"), "home": bool(bot["home"])}
                if starved:
                    dist, _ = reach(state, rules, bot["pos"], far=True)
                    dead["food"] = sum(1 for key, n in state["nodes"].items() if n["stock"] > 0 and rules["nodes"][n["kind"]]["gives"] == "food"
                                       and dist[int(key.partition(",")[2]) * w + int(key.partition(",")[0])] >= 0) + sum(1 for s in _stores(state) if s["goods"].get("food", 0) > 0)
                events.append(dead)
                first = lambda o: not o.get("parents") and o.get("came") is None       # (whoever was there on the first day)
                if kin(state, rules) and first(bot) and not state.get("founders_gone") and not any(first(o) for o in state["bots"].values()):
                    state["founders_gone"] = t         # the last of those who founded the town: a day the chronicle marks
                    _moment(state, rules, f"{bot['name']}, the last of the founders, died", f"{bot['name']}")
                    events.append({"t": t, "k": "founders", "bot": bid, "name": bot["name"], "sex": bot.get("sex", ""), "day": t // rules["day"] + 1, "alive": len(state["bots"])})
        died = sorted((g for g in state["gone"].values() if g["died"] == t), key=lambda g: g["id"])
        if died and since(rules, "funerals", t):        # a stone for each (and for whoever died before the town had a graveyard), and a burial in the morning
            known = {g["id"] for g in state.get("graves") or []}
            late = sorted((g for g in state["gone"].values() if g["id"] not in known and g["died"] < t), key=lambda g: (g["died"], g["id"]))
            _bury(state, rules, late, events)
            state["burial"] = None
            _bury(state, rules, died, events)
            state["nodes_v"] += 1
        fade = rules.get("sore_days", 4) * rules["day"]
        for bot in state["bots"].values():
            for oid in [o for o, (_, since) in (bot.get("sore") or {}).items() if t - since > fade or o not in state["bots"]]:
                del bot["sore"][oid]
        _households(state, rules, events)
        ways = since(rules, "trails", t)
        if ways and state.get("trails"):                # a trail nobody walks grows over
            marks, changed = (ways["trail"], ways["road"]), False
            for key in sorted(state["trails"]):
                was = state["trails"][key]
                now_ = int(was * ways["fade"])
                changed = changed or any((was >= m) != (now_ >= m) for m in marks)
                if now_ > 0:
                    state["trails"][key] = now_
                else:
                    del state["trails"][key]
            if changed:
                state["ways_v"] = state.get("ways_v", 0) + 1
        for bid in sorted(state["bots"]):               # clothes wear out: after their time they are rags
            bot = state["bots"][bid]
            if bot.get("gift") and bot.get("gift_for") not in state["bots"]:      # whoever it was made for is no more: its maker wears it
                what, hue, until = bot.pop("gift")
                bot.pop("gift_for", None)
                bot.setdefault("wear", {}).setdefault(what, [hue, until])
            for kind in [k for k, v in sorted((bot.get("wear") or {}).items()) if t >= v[1]]:
                del bot["wear"][kind]
                events.append({"t": t, "k": "wornout", "bot": bid, "what": kind})
    tales.counted(state, rules, events)                # (what happened, for the storyteller to weigh tomorrow morning)
    state["rng"] = rng.s
    return events


from . import lives  # noqa: E402  (lives of their own, engine 30: it builds on what is above, and is called from it)
from . import tales  # noqa: E402  (something happens every day, engine 31: the same)
from . import places  # noqa: E402  (more places on the land, engine 32: the same)
places_mod = places
