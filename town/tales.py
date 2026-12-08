"""Something happens every day (engine 31), for worlds made from 8.0 on (rules["storyteller"]).

Each morning the storyteller looks back over the last two days: how much happened that the town would tell of. After a
quiet stretch something is likely to happen today, after a lively one less so, and never more than two things at once.
What it may be is drawn from a catalogue, each kind in its seasons, some days after the last of its kind, some only
once or twice in a town's life:

  a wandering bard, who sings the town's past by the fire     a peddler with wares the town has never had
  a family of travellers, who ask the assembly to stay        a child lost in the forest, and a search
  a bear at the berry bushes                                  a year of plenty, or a blight on the bushes
  mice in the store                                           a falling star, and whoever finds where it fell
  an old map, and an expedition                               a footrace on a feast day
  food gone from the store, and suspicion                     a storm that fells a stretch of forest

Each is an episode of hours or days. What anyone does about it is that one's own choice, an option like any other (to
search, to drive the bear off, to rid the store of mice, to run); what is decided for the town is a question for the
decision model (which of the peddler's wares to buy, where the star-stone is to lie); what is said is the chat
model's. Everything is drawn from the world's seed, day by day, so the past plays again as it was. An incident is
told as events {"k": "tale", "kind", "what", "id", ...}.
"""
from __future__ import annotations

from . import bots as botlib
from . import engine as E

# What the town would tell of: the storyteller counts these, day by day (an incident's own events count too).
STIRS = {"site", "built", "born", "died", "joined", "turned", "elected", "wed", "pair", "age", "titled", "discovered", "feast", "funeral", "calamity", "burnt",
         "doused", "deed", "granted", "trade", "painted", "year_named", "dream", "of_age", "ill", "recovered", "catch", "lambs", "herded", "custom", "promised",
         "work", "raised", "dog", "tale", "bitten", "raid", "taken", "relic"}
TASKS = ("listen", "search", "chase", "burn", "mice", "seek", "expedition", "race", "guard")      # what someone can do about an incident
BARD_PASTS = ("{he} walks from town to town with a lute on {his} back, and sings of what happened in each",
              "{he} learnt the old songs from {his} grandmother, and makes new ones of every town {he} passes through",
              "{he} has sung in every town between the mountains and the sea, and remembers them all")
TRAVEL_PASTS = ("{he} has come with {his} family from a valley where the harvest failed three years running",
                "the river took the village where {he} and {his} family lived, and they have been on the road since",
                "{he} and {his} family come from a town in the hills that grew too crowded to feed everyone",
                "{he} and {his} family were the last to leave a village that everyone else had given up")
PEDDLER_PASTS = ("{he} pulls a cart of wares from town to town, things nobody here has seen before",
                 "{he} comes from the towns by the sea with a cart of wares, and goes back with whatever {he} gets for them")
RELICS = ("an old bronze bell", "a stone face with a worn smile", "a rusted crown", "a carved staff", "a clay horse with one ear", "a ring of green copper")
THIEVES = ("a fox", "a badger", "a pair of crows")
WARES = {"seedlings": "seedlings of berry bushes, to plant near the town: more berries close by from now on",
         "bees": "a hive of bees, to set up by the town: honey from now on",
         "cat": "a cat for the store: no mouse will get at the town's food again",
         "tool": "an iron {tool}, finer than any the town has, for {name}, who {does} most"}
TOOL_FOR = {"axe": "cuts wood", "pick": "breaks stone", "hammer": "builds", "hoe": "works the fields", "rod": "catches fish"}


def part(state, rules):
    """The storyteller's rules, where this world has them (from the moment it was given them): only a world with a land
    of its own (made from 8.0 on); one made as before has no storyteller, whatever its rules hold."""
    return E.since(rules, "storyteller", state["tick"]) if state.get("land") else None


def _st(state) -> dict:
    return state.setdefault("tales", {"n": 0, "stir": [], "last": {}, "had": {}, "now": [], "asks": [], "treasures": []})


def under_way(state, kind=None) -> list:
    """The incidents going on now (of one kind)."""
    return [i for i in (state.get("tales") or {}).get("now", ()) if kind is None or i["kind"] == kind]


def _ev(state, inc, what, **more) -> dict:
    return dict({"t": state["tick"], "k": "tale", "kind": inc["kind"], "what": what, "id": inc["id"]}, **more)


def _grown(state, rules, b) -> bool:
    return botlib.stage(b, state["tick"], rules) != "child"


def _dist(state, rules, a, b) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _land_at(state, rules, near, far, pos=None, terrains=None, salt=0) -> list:
    """A tile of land `near` to `far` steps from `pos` (the town's middle) that can be walked to, free of buildings and
    of what grows; of the given terrains. Drawn by the seed. None when there is none."""
    (w, h), rows = state["size"], state["rows"]
    pos = pos or state["center"]
    dist, _ = E.reach(state, rules, pos, far=True)
    chars = {rules["terrain"][k]["char"] for k in (terrains or ("meadow", "soil", "forest", "rock"))}
    held = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values()}
    out = [[x, y] for y in range(h) for x in range(w) if near <= dist[y * w + x] <= far and rows[y][x] in chars and (x, y) not in held and f"{x},{y}" not in state["nodes"]]
    return out[int(E._noise(state["seed"], 9201 + salt, state["tick"] // rules["day"]) * len(out))] if out else None


def _ring(state, rules, bot, dist, center, kind, arg):
    """A place to stand round `center` that nobody else doing the same has taken: the nearest free one, ring by ring."""
    (w, h), rows, water = state["size"], state["rows"], rules["terrain"]["water"]["char"]
    walls = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["kind"] != "field"}
    taken = {tuple(o["task"]["spot"]) for o in state["bots"].values() if o is not bot and o["task"] and o["task"]["kind"] == kind and o["task"].get("arg") == arg and o["task"].get("spot")}
    for ring in E.RINGS:
        free = [[center[0] + dx, center[1] + dy] for dx, dy in ring if 0 <= center[0] + dx < w and 0 <= center[1] + dy < h and rows[center[1] + dy][center[0] + dx] != water
                and (center[0] + dx, center[1] + dy) not in walls and (center[0] + dx, center[1] + dy) not in taken]
        spot, _ = E._nearest(state, dist, free)
        if spot:
            return spot
    return None


def _guests(state, kind=None) -> list:
    return [g for _, g in sorted((state.get("guests") or {}).items()) if kind is None or g["guest"] == kind]


def _visited(state, rules) -> bool:
    """Is someone from elsewhere in the town, or due today (the trader, a stranger)? Then no other guest comes."""
    if _guests(state):
        return True
    now, came = E.clock(state, rules), state.get("came") or {}
    for key, kind in (("trader", "trader"), ("strangers", "stranger")):
        rule = E.since(rules, key, state["tick"])
        if rule and now["day"] % rule["every"] == rule["every"] - 1 and came.get(kind) != now["day"]:
            return True
    return False


def _store(state):
    """The town's store that holds the most food: the building, or None."""
    stores = E._stores(state)
    return max(stores, key=lambda s: (s["goods"].get("food", 0), s["id"])) if stores else None


def _free_beds(state, rules) -> int:
    beds = rules["buildings"]["shelter"].get("beds", 0)
    return sum(max(0, beds - sum(1 for o in state["bots"].values() if o["home"] == b["id"])) for b in state["buildings"].values() if b["kind"] == "shelter" and b["done"])


def _bushes(state, rules, near, far, stocked=True) -> list:
    """The berry bushes between `near` and `far` steps (as the crow flies) from the town's middle: [(x, y, key)]."""
    cx, cy = state["center"]
    out = []
    for key in sorted(state["nodes"]):
        n = state["nodes"][key]
        if n["kind"] != "berries" or (stocked and n["stock"] <= 0) or n.get("blight"):
            continue
        x, _, y = key.partition(",")
        x, y = int(x), int(y)
        if near <= abs(x - cx) + abs(y - cy) <= far:
            out.append((x, y, key))
    return out


def _title(state, rules, bot, key, name, why, events):
    """The first to do something an incident asks for may be called after it, if it has no byname yet."""
    held = state.setdefault("titles", {})
    if not name or bot.get("title") or key in held or not E.since(rules, "titles", state["tick"]):
        return
    was = botlib.byname(bot)
    bot["title"], held[key] = name, bot["id"]
    E._feel(bot, "honoured", state["tick"], 480, name)
    events.append({"t": state["tick"], "k": "titled", "bot": bot["id"], "key": key, "title": name, "was": was, "why": botlib.fill(why, bot), "pos": list(bot["pos"])})


def _free_tasks(state, kind, iid):
    """Whoever is still at something for an incident that is over stops."""
    for b in state["bots"].values():
        if b["task"] and b["task"]["kind"] == kind and b["task"].get("arg") == iid:
            b["task"] = None


# -- how much happens, and the morning's draw ------------------------------------------------------------------------------
def counted(state, rules, events):
    """What just happened that the town would tell of, counted for its day."""
    if not events or not part(state, rules):
        return
    n = 0
    for e in events:
        k = e["k"]
        if k not in STIRS or (k in ("site", "built") and e.get("kind") == "field") or (k == "dog" and e.get("what") == "barked"):
            continue
        n += 1
    if n:
        st, day = _st(state), state["tick"] // rules["day"]
        if st["stir"] and st["stir"][-1][0] == day:
            st["stir"][-1][1] += n
        else:
            st["stir"].append([day, n])
            del st["stir"][:-4]


def quiet(state, rules) -> float:
    """How quiet the last two days were: 1 when nothing worth telling happened, 0 from a lively pair of days on."""
    rule, st, day = part(state, rules), state.get("tales") or {}, state["tick"] // rules["day"]
    lately = sum(n for d, n in st.get("stir", ()) if day - 2 <= d < day) / 2
    return max(0.0, 1.0 - lately / rule["busy"])


def _fits(state, rules, kind, r) -> float:
    """How fitting an incident of this kind is today (0: not at all; else a factor on its weight)."""
    st, now, t = _st(state), E.clock(state, rules), state["tick"]
    day = now["day"]
    if (r.get("seasons") and now["season"] not in r["seasons"]) or now["season"] in (r.get("not") or ()) or day + 1 < r.get("from_day", 0):
        return 0.0
    if day - st["last"].get(kind, -10 ** 6) < r.get("every", 0) or (r.get("once") and st["had"].get(kind, 0) >= r["once"]) or under_way(state, kind):
        return 0.0
    grown = E.grown(state, rules)
    if kind == "bard":
        return 0.0 if _visited(state, rules) else 1.0 + 0.05 * min(10, len(E.moments(state, rules)))
    if kind == "peddler":
        s = _store(state)
        return 1.0 if s and not _visited(state, rules) and sum(s["goods"].values()) >= 20 else 0.0
    if kind == "travellers":
        return 1.0 if not _visited(state, rules) and _free_beds(state, rules) >= 2 and len(state["bots"]) + 3 <= E.town_most(state, rules) else 0.0
    if kind == "lost":
        kids = [b for b in state["bots"].values() if not _grown(state, rules, b) and b["home"] and not b.get("ill") and b["hunger"] < 40]
        return 1.0 if kids and len(grown) >= 3 else 0.0
    if kind == "bear":
        return 1.0 if len(_bushes(state, rules, *r["near"])) >= 3 and len(grown) >= 3 else 0.0
    if kind == "bumper":
        return 1.0 if len(_bushes(state, rules, 0, r["near"], stocked=False)) >= 4 else 0.0
    if kind == "blight":
        return 1.0 if len(_bushes(state, rules, 0, r["near"], stocked=False)) >= 6 else 0.0
    if kind == "mice":
        s = _store(state)
        return 0.0 if st.get("cat") or not s or s["goods"].get("food", 0) < r["food"] else min(2.0, s["goods"]["food"] / 60)
    if kind == "star":
        return 1.0
    if kind == "map":
        return 1.0 if len(grown) >= 3 else 0.0
    if kind == "race":
        return 1.0 if E.feast_today(state, rules) and sum(1 for b in grown if botlib.stage(b, t, rules) == "adult") >= r["least"] + 1 else 0.0
    if kind == "theft":
        s = _store(state)
        return 1.0 if s and s["goods"].get("food", 0) >= r["food"] and len(grown) >= r["least"] and not st.get("cat") else 0.0
    return 0.0          # (a windfall comes with a storm, not in the morning)


def _draw(state, rules, events):
    """The morning: is something to begin today, and what?"""
    rule = part(state, rules)
    st, day = _st(state), state["tick"] // rules["day"]
    busy = [i for i in st["now"] if i["kind"] != "bumper"]      # (a time of plenty asks nothing of anyone)
    if day + 1 < rule["from_day"] or len(busy) >= rule["most"] or state.get("arriving") or len(state["bots"]) < 2:
        return
    p = rule["chance"] + rule["quiet"] * quiet(state, rules) - (rule["under_way"] if busy else 0.0)
    if E._noise(state["seed"], 9101, day) >= p:
        return
    fit = [(kind, rule["kinds"][kind].get("weight", 0) * _fits(state, rules, kind, rule["kinds"][kind])) for kind in sorted(rule["kinds"])]
    fit = [(k, w) for k, w in fit if w > 0]
    if not fit:
        return
    x = E._noise(state["seed"], 9103, day) * sum(w for _, w in fit)
    kind = fit[-1][0]
    for k, w in fit:
        x -= w
        if x <= 0:
            kind = k
            break
    inc = {"id": f"i{st['n'] + 1}", "kind": kind, "t": state["tick"], "day": day, "stage": "due"}
    if BEGIN[kind](state, rules, rule["kinds"][kind], inc, events) is False:
        return
    st["n"] += 1
    st["last"][kind] = day
    st["had"][kind] = st["had"].get(kind, 0) + 1
    st["now"].append(inc)


def turn(state, rules, events):
    """Every tick: the morning's draw, and every incident that is going on goes on (or ends)."""
    rule = part(state, rules)
    if not rule:
        return
    if state["tick"] % rules["day"] == rule["at"]:
        _draw(state, rules, events)
    if (state.get("beasts") or {}).get("x1"):
        fox_runs(state, rules)
    st = state.get("tales")
    for inc in list((st or {}).get("now", ())):
        if STEP[inc["kind"]](state, rules, rule["kinds"][inc["kind"]], inc, events) is False:
            st["now"].remove(inc)
            st["asks"] = [a for a in st["asks"] if a["id"] != inc["id"]]
            for kind in TASKS:
                _free_tasks(state, kind, inc["id"])


def begin(state, rules, kind, events) -> dict:
    """An incident of this kind begins now, whatever the day would have drawn (for tests and checks): the incident, or
    None when it cannot be."""
    rule = part(state, rules)
    st, day = _st(state), state["tick"] // rules["day"]
    inc = {"id": f"i{st['n'] + 1}", "kind": kind, "t": state["tick"], "day": day, "stage": "due"}
    if kind == "windfall":
        if not _fell(state, rules, rule["kinds"]["windfall"], events, inc["id"]):
            return None
        st["n"] += 1
        st["last"]["windfall"] = day
        st["had"]["windfall"] = st["had"].get("windfall", 0) + 1
        return inc
    if BEGIN[kind](state, rules, rule["kinds"][kind], inc, events) is False:
        return None
    st["n"] += 1
    st["last"][kind] = day
    st["had"][kind] = st["had"].get(kind, 0) + 1
    st["now"].append(inc)
    return inc


# -- a wandering bard ------------------------------------------------------------------------------------------------------
def _begin_bard(state, rules, r, inc, events):
    inc["at"] = inc["day"] * rules["day"] + r["at"]


def _arrive(state, rules, inc, kind, goal, until, salt):
    rng = E.Rng(state["seed"] * 1000003 + 7919 * salt + state["tick"])
    return E._arrive(state, rules, rng, kind, goal, until)


def _step_bard(state, rules, r, inc, events):
    t, day = state["tick"], state["tick"] // rules["day"]
    if inc["stage"] == "due":
        if t < inc["at"]:
            return True
        storm = E.weather(state, rules)["sky"] == "storm"
        if storm or E.clock(state, rules)["night"] or _guests(state):
            if t - inc["at"] >= 180:
                return False           # (not today after all)
            return True
        dist, _ = E.reach(state, rules, state["center"], far=True)
        goal = E._beside(state, rules, dist, E.hearth(state)) or list(state["center"])
        g = _arrive(state, rules, inc, "bard", goal, (inc["day"] + 1) * rules["day"] + r["until"], 1)
        if not g:
            return False
        g["past"] = BARD_PASTS[int(E._noise(state["seed"], 9301, day) * len(BARD_PASTS))]
        inc.update(stage="come", bot=g["id"], name=g["name"], sing=day * rules["day"] + r["sing"], goal=list(goal))
        events.append(_ev(state, inc, "came", bot=g["id"], name=g["name"], sex=g.get("sex", ""), pos=list(g["pos"])))
        return True
    g = (state.get("guests") or {}).get(inc["bot"])
    if not g:
        return False                   # gone on its way
    if inc["stage"] == "come" and t >= inc["sing"] and g["here"]:
        if E.weather(state, rules)["sky"] == "storm" and t - inc["sing"] < 120:
            return True                # (not in a storm: a little later)
        there = [b["id"] for b in (state["bots"][k] for k in sorted(state["bots"])) if _dist(state, rules, b["pos"], g["pos"]) <= 6 and not (b["task"] and b["task"]["kind"] == "rest" and not b["task"]["path"])]
        for k in there:
            b = state["bots"][k]
            E._feel(b, "moved", t, 480, f"{g['name']}, the bard,")
            b["social"] = round(min(100.0, b["social"] + 25), 3)
        inc.update(stage="sung", there=there)
        events.append(_ev(state, inc, "sang", bot=g["id"], name=g["name"], there=there, pos=list(g["pos"])))
        _free_tasks(state, "listen", inc["id"])
    elif inc["stage"] == "come" and t >= inc["sing"] + 180:
        inc["stage"] = "sung"          # (the evening went by without a song)
    return True


# -- a peddler --------------------------------------------------------------------------------------------------------------
def _tool_ware(state, rules):
    """The tool the peddler has for the town: the kind whose work the town does most, for whoever does most of it and
    has no iron one yet: (tool, bot id) or None."""
    if not E.since(rules, "tools", state["tick"]):
        return None
    best = None
    for tool, rule in sorted(rules["tools"].items()):
        for b in E.grown(state, rules):
            n = (b.get("skill") or {}).get(rule["for"], 0)
            if (b.get("tools") or {}).get(tool, [""])[0] != "iron" and n >= 20 and (best is None or n > best[0]):
                best = (n, tool, b["id"])
    return (best[1], best[2]) if best else None


def _wares(state, rules, r) -> list:
    st, out = _st(state), []
    for ware in ("seedlings", "bees", "cat", "tool"):
        if ware == "cat" and st.get("cat"):
            continue
        if ware == "bees" and sum(1 for n in state["nodes"].values() if n["kind"] == "hive") >= 2:
            continue
        if ware == "tool" and not _tool_ware(state, rules):
            continue
        out.append(ware)
    return out[:3] if len(out) > 3 else out


def _begin_peddler(state, rules, r, inc, events):
    inc["at"] = inc["day"] * rules["day"] + r["at"]


def _step_peddler(state, rules, r, inc, events):
    t = state["tick"]
    if inc["stage"] == "due":
        if t < inc["at"]:
            return True
        s = _store(state)
        if not s or t - inc["at"] >= 240:
            return False
        if E.weather(state, rules)["sky"] == "storm" or _guests(state):
            return True
        dist, _ = E.reach(state, rules, state["center"], far=True)
        goal = E._beside(state, rules, dist, s["pos"]) or list(state["center"])
        g = _arrive(state, rules, inc, "peddler", goal, t + r["stay"], 2)
        if not g:
            return False
        g["past"] = PEDDLER_PASTS[int(E._noise(state["seed"], 9311, inc["day"]) * len(PEDDLER_PASTS))]
        inc.update(stage="come", bot=g["id"], name=g["name"], store=s["id"], wares=_wares(state, rules, r))
        events.append(_ev(state, inc, "came", bot=g["id"], name=g["name"], sex=g.get("sex", ""), pos=list(g["pos"])))
        return True
    g = (state.get("guests") or {}).get(inc["bot"])
    if not g:
        return False
    if inc["stage"] == "come" and g["here"]:
        who = _decider(state, rules)
        if not who or not inc["wares"]:
            g["until"] = min(g["until"], t + 30)
            inc["stage"] = "done"
            return True
        _st(state)["asks"].append({"id": inc["id"], "q": "buy", "bot": who["id"], "of": [w for w in inc["wares"] if price(state, rules, w)] or ["none"], "t": t})      # (which of them: asked "or nothing" on a Tiiny, 7 of 10 took nothing, 2026-12-08)
        inc.update(stage="asked", asks=who["id"])
        events.append(_ev(state, inc, "offers", bot=g["id"], name=g["name"], wares=list(inc["wares"]), asks=who["id"], pos=list(g["pos"])))
    elif inc["stage"] == "asked" and t - next((a["t"] for a in _st(state)["asks"] if a["id"] == inc["id"]), t) > 240:
        _st(state)["asks"] = [a for a in _st(state)["asks"] if a["id"] != inc["id"]]
        inc["stage"] = "done"          # nobody decided: it packs up
        g["until"] = min(g["until"], t + 30)
    return True


def _decider(state, rules):
    """Who decides for the town what to buy: whoever keeps the store, or else the eldest."""
    keeper = E.holder(state, rules, "keeper") if (E.offices(state, rules) or {}).get("kinds", {}).get("keeper") else None
    if keeper:
        return keeper
    grown = sorted(E.grown(state, rules), key=lambda b: (b["born"], b["id"]))
    return grown[0] if grown else None


def price(state, rules, ware):
    """What a ware costs the town: so much of what its store has most of to spare; (resource, n) or None."""
    r = part(state, rules)["kinds"]["peddler"]["wares"].get(ware)
    s = _store(state)
    if not s or not r:
        return None
    spare = sorted(((s["goods"].get(k, 0) - (40 if k == "food" else 10), k) for k in ("wood", "stone", "food", "reeds", "clay")), reverse=True)
    n, res = spare[0]
    return (res, r["price"]) if n >= r["price"] else None


def _bought(state, rules, inc, ware, bot, events):
    t, r = state["tick"], part(state, rules)["kinds"]["peddler"]
    g = (state.get("guests") or {}).get(inc["bot"])
    cost = price(state, rules, ware) if ware != "none" else None
    more = {}
    if ware != "none" and cost:
        res, n = cost
        _store(state)["goods"][res] -= n
        more["paid"] = {res: n}
        if ware == "seedlings":
            planted = []
            for i in range(r["wares"]["seedlings"]["n"]):
                spot = _land_at(state, rules, 3, 9, E.hearth(state), ("meadow", "soil"), salt=31 + i)
                if spot:
                    state["nodes"][f"{spot[0]},{spot[1]}"] = {"kind": "berries", "stock": 0, "back": t + 2 * rules["day"]}
                    planted.append(spot)
            more["planted"] = planted
        elif ware == "bees":
            fields = [b["pos"] for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["kind"] in ("field", "garden", "orchard") and b["done"]]
            dist, _ = E.reach(state, rules, state["center"], far=True)
            spot = E._beside(state, rules, dist, fields[0]) if fields else None
            spot = spot if spot and f"{spot[0]},{spot[1]}" not in state["nodes"] else _land_at(state, rules, 2, 7, E.hearth(state), ("meadow", "soil"), salt=41)
            if spot:
                state["nodes"][f"{spot[0]},{spot[1]}"] = {"kind": "hive", "stock": 0, "back": t + rules["day"]}
                more["hive"] = spot
        elif ware == "cat":
            _st(state)["cat"] = {"t": t, "store": _store(state)["id"]}
        elif ware == "tool":
            got = _tool_ware(state, rules)
            if got:
                tool, to = got
                state["bots"][to].setdefault("tools", {})[tool] = ["iron", rules["tiers"]["iron"]["uses"]]
                E._feel(state["bots"][to], "delighted", t, 480, f"a fine iron {tool}")
                more.update(tool=tool, to=to)
        state["nodes_v"] = state.get("nodes_v", 0) + 1
    else:
        ware = ""
    inc["stage"] = "done"
    if g:
        g["until"] = min(g["until"], t + 60)
    events.append(_ev(state, inc, "bought", ware=ware, bot=bot["id"], name=inc.get("name", ""), pos=list((g or bot)["pos"]), **more))


# -- travellers who ask to stay ----------------------------------------------------------------------------------------------
def _begin_travellers(state, rules, r, inc, events):
    inc["at"] = inc["day"] * rules["day"] + r["at"]


def _step_travellers(state, rules, r, inc, events):
    t, day = state["tick"], state["tick"] // rules["day"]
    if inc["stage"] == "due":
        if t < inc["at"]:
            return True
        if t - inc["at"] >= 240 or _free_beds(state, rules) < 2:
            return False
        if E.weather(state, rules)["sky"] == "storm" or _guests(state):
            return True
        place = next((b for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["kind"] == "meeting_place" and b["done"]), None)
        dist, _ = E.reach(state, rules, state["center"], far=True)
        spot = (place or {"pos": state["center"]})["pos"]
        until = t + r["days"] * rules["day"]
        head = _arrive(state, rules, inc, "stranger", E._beside(state, rules, dist, spot) or list(state["center"]), until, 3)
        if not head:
            return False
        head["past"] = TRAVEL_PASTS[int(E._noise(state["seed"], 9321, day) * len(TRAVEL_PASTS))]
        three = _free_beds(state, rules) >= 3 and E._noise(state["seed"], 9323, day) < 0.6
        family = []
        for i in range(2 if three else 1):
            g = _arrive(state, rules, inc, "traveller", list(spot), until, 4 + i)
            if not g:
                break
            g.update(pos=list(head["den"]), den=list(head["den"]), until=until + 600)
            g["with"] = head["id"]
            g["task"] = {"kind": "visit", "arg": "", "path": E._towards(state, rules, head["den"], head["goal_pos"]), "left": 0, "wait": 2 + 3 * i}
            g["goal_pos"] = E._beside(state, rules, dist, head["goal_pos"]) or list(head["goal_pos"])
            if i == 0:                 # the head's mate, of the other sex
                g["sex"] = "he" if head.get("sex") == "she" else "she"
                g["pair"], head["pair"] = head["id"], g["id"]
            else:                      # and their child
                g["born"] = t - int((0.3 + 0.4 * E._noise(state["seed"], 9325, day)) * rules["life"]["adult_days"]) * rules["day"]
                g["parents"] = [head["id"], family[0]]
            family.append(g["id"])
        head["family"] = family
        inc.update(stage="come", bot=head["id"], name=head["name"], family=family)
        events.append(_ev(state, inc, "came", bot=head["id"], name=head["name"], sex=head.get("sex", ""), family=family,
                          names=[state["guests"][k]["name"] for k in family], pos=list(head["pos"])))
        return True
    head = (state.get("guests") or {}).get(inc["bot"])
    if head and head.get("leaving"):   # walked on, or turned away: the family goes with it
        for k in inc.get("family") or ():
            if k in state["guests"]:
                state["guests"][k]["leaving"] = True
    return bool(head)                  # (over once the town has answered, or it has walked on)


def settled(state, rules, g, yes: bool, events_said: dict):
    """The town has answered a stranger who came with a family (engine._settle): they stay with it, or walk on with it."""
    t = state["tick"]
    fam = [k for k in g.get("family") or () if k in (state.get("guests") or {})]
    if not fam:
        return
    if not yes:
        for k in fam:
            state["guests"][k]["leaving"] = True
        return
    for k in fam:
        f = state["guests"].pop(k)
        for key in ("guest", "den", "until", "goal_pos", "here", "leaving", "told", "with"):
            f.pop(key, None)
        f.update(task=None, came=t, pause=0)
        f["home"] = g["home"] if g.get("home") and E._free_bed(state, rules, g["home"]) else \
            next((b["id"] for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["kind"] == "shelter" and b["done"] and E._free_bed(state, rules, b["id"])), None)      # (under the same roof, where there is room)
        f["byname"] = botlib.byname(dict(f, byname=""), {botlib.byname(o) for o in state["bots"].values()})
        state["bots"][k] = f
        E._feel(f, "welcome", t, rules["day"])
    events_said["family"] = fam


# -- a child lost in the forest ----------------------------------------------------------------------------------------------
def _begin_lost(state, rules, r, inc, events):
    kids = sorted((b for b in state["bots"].values() if not _grown(state, rules, b) and b["home"] and not b.get("ill") and b["hunger"] < 40), key=lambda b: b["id"])
    if not kids:
        return False
    kid = kids[int(E._noise(state["seed"], 9331, inc["day"]) * len(kids))]
    spot = _land_at(state, rules, r["far"][0], r["far"][1], state["center"], ("forest",), salt=51)
    if not spot:
        return False
    inc.update(at=inc["day"] * rules["day"] + r["at"], bot=kid["id"], name=kid["name"], spot=spot, way=E.compass(state["center"], spot),
               missed=inc["day"] * rules["day"] + r["missed"])


def _step_lost(state, rules, r, inc, events):
    t = state["tick"]
    kid = state["bots"].get(inc["bot"])
    if not kid:
        return False
    task = kid["task"]
    if inc["stage"] == "due":
        if t < inc["at"]:
            return True
        busy = task and task["kind"] in ("rest", "attend", "raise") or kid.get("pause") or kid.get("ill") or kid["hunger"] >= 40 or kid["energy"] < 50
        if busy:
            return t - inc["at"] < 120          # (another day, then)
        kid["task"] = {"kind": "lost", "arg": inc["id"], "path": E._towards(state, rules, kid["pos"], inc["spot"]), "left": 10 ** 6, "wait": 0, "spot": list(inc["spot"]), "reflex": True}
        inc["stage"] = "astray"
        E._feel(kid, "lost", t, rules["day"])
        events.append(_ev(state, inc, "strayed", bot=kid["id"], name=kid["name"], way=inc["way"], pos=list(kid["pos"])))
        return True
    if not task or task["kind"] != "lost" or task.get("arg") != inc["id"]:
        events.append(_ev(state, inc, "home", bot=kid["id"], name=kid["name"], by="", pos=list(kid["pos"])))      # (hunger, or something else, took it home by itself)
        return False
    if task.get("home"):               # found, and on its way home: there, it is home
        if not task["path"]:
            if kid["pos"] != task["spot"] and E._go_on(state, rules, kid, task["spot"]):
                return True
            kid["task"] = None
            return False
        return True
    if not task["path"] and kid["pos"] != inc["spot"] and task.get("legs", 0) < 6:
        E._go_on(state, rules, kid, inc["spot"])
    if inc["stage"] == "astray" and t >= inc["missed"]:
        parents = [p for p in kid.get("parents") or () if p in state["bots"]]
        for p in parents:
            E._feel(state["bots"][p], "worried", t, rules["day"], kid["name"])
        inc["stage"] = "missing"
        events.append(_ev(state, inc, "missing", bot=kid["id"], name=kid["name"], parents=parents, way=inc["way"], pos=list(kid["pos"])))
    if inc["stage"] == "missing":
        near = r.get("near", 2)
        for b in (state["bots"][k] for k in sorted(state["bots"])):
            st_ = b["task"]
            if b is kid or not st_ or st_["kind"] != "search" or st_.get("arg") != inc["id"]:
                continue
            if _dist(state, rules, b["pos"], kid["pos"]) <= near:
                _found_kid(state, rules, r, inc, kid, b, events)
                return True
            if not st_["path"]:        # where it looked, nobody: on along the trail the child left
                st_["path"] = E._towards(state, rules, b["pos"], kid["pos"])
                st_["left"] = max(st_["left"], 10)
        if t >= (inc["day"] + 1) * rules["day"] + 360:       # morning: it finds its own way home
            _homeward(state, rules, kid)
            E._feel(kid, "lost", t, 120)
            for p in kid.get("parents") or ():
                if p in state["bots"]:
                    E._feel(state["bots"][p], "thankful", t, 480, "the morning that brought " + kid["name"] + " home")
            events.append(_ev(state, inc, "home", bot=kid["id"], name=kid["name"], by="", pos=list(kid["pos"])))
            inc["stage"] = "home"
    return True


def _homeward(state, rules, kid):
    home = state["buildings"].get(kid["home"] or "")
    spot = list(home["pos"]) if home else list(E.hearth(state))
    kid["task"] = {"kind": "lost", "arg": kid["task"].get("arg", "") if kid["task"] else "", "path": E._towards(state, rules, kid["pos"], spot), "left": 10 ** 6, "wait": 0,
                   "spot": spot, "home": True, "reflex": True}


def _found_kid(state, rules, r, inc, kid, finder, events):
    t = state["tick"]
    _homeward(state, rules, kid)
    E._feel(kid, "safe", t, 480, finder["name"])
    E._feel(finder, "found", t, 480, kid["name"])
    E._bond(finder, kid, k=0.1, like=0.15)
    for p in kid.get("parents") or ():
        if p in state["bots"] and p != finder["id"]:
            E._feel(state["bots"][p], "thankful", t, 480, finder["name"])
            E._bond(state["bots"][p], finder, k=0.05, like=0.1)
    E._count(state, rules, finder, "found_child")
    inc["stage"] = "found"
    events.append(_ev(state, inc, "found", bot=finder["id"], child=kid["id"], name=kid["name"], pos=list(kid["pos"])))
    _title(state, rules, finder, "tale:lost", r.get("byname"), "{he} found a lost child in the forest", events)
    _free_tasks(state, "search", inc["id"])


# -- a bear at the berry bushes ----------------------------------------------------------------------------------------------
def _begin_bear(state, rules, r, inc, events):
    bushes = _bushes(state, rules, *r["near"])
    if len(bushes) < 3:
        return False
    crowd = sorted(((-sum(1 for x2, y2, _ in bushes if abs(x2 - x) + abs(y2 - y) <= 5), y, x) for x, y, _ in bushes))
    _, y, x = crowd[0]
    inc.update(at=inc["day"] * rules["day"] + r["at"], spot=[x, y], way=E.compass(state["center"], [x, y]), ate=0)


def bear(state):
    return next(iter(E._beasts(state, "bear")), None)


def _step_bear(state, rules, r, inc, events):
    t = state["tick"]
    if inc["stage"] == "due":
        if t < inc["at"]:
            return True
        if not _bushes(state, rules, 0, 99) or bear(state):
            return False
        den = E._edge(state, rules, E.Rng(state["seed"] * 31 + t))
        state.setdefault("beasts", {})["u1"] = {"id": "u1", "kind": "bear", "pos": list(inc["spot"]), "den": den or list(inc["spot"]), "path": [], "wait": 0, "full": False, "eat": 0}
        inc["stage"] = "eating"
        events.append(_ev(state, inc, "came", way=inc["way"], pos=list(inc["spot"])))
        return True
    q = bear(state)
    if not q:
        return False
    if inc["stage"] == "eating":
        w = state["size"][0]
        roofs = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["done"] and b["kind"] in E.ROOFS}
        chasers = [b for b in (state["bots"][k] for k in sorted(state["bots"])) if b["task"] and b["task"]["kind"] == "chase" and b["task"].get("arg") == inc["id"]]
        close = [b for b in chasers if not b["task"]["path"] and _dist(state, rules, b["pos"], q["pos"]) <= r["fear"]]
        if len(close) >= r["need"]:            # enough of them, shouting and waving: it turns and lumbers off
            by = [b["id"] for b in close]
            for b in close:
                E._feel(b, "bold", t, 480)
                E._count(state, rules, b, "bear")
            _title(state, rules, close[0], "tale:bear", r.get("byname"), "{he} was the first to stand up to a bear at the berry bushes", events)
            q.update(full=True, path=_way(state, rules, q["pos"], q["den"]), wait=0)
            inc.update(stage="leaving", by=by)
            events.append(_ev(state, inc, "driven", by=by, ate=inc["ate"], pos=list(q["pos"])))
            _free_tasks(state, "chase", inc["id"])
            return True
        for b in close:                         # one or two alone with it: it rears up, and they run
            if len(close) < r["need"] and _dist(state, rules, b["pos"], q["pos"]) <= 1 and b["task"]["left"] <= 30:
                b["health"] = round(max(min(b["health"], 20.0), b["health"] - 8), 3)
                E._feel(b, "afraid", t, 240)
                events.append(_ev(state, inc, "swiped", bot=b["id"], pos=list(b["pos"])))
                b["task"] = None
        for b in (state["bots"][k] for k in sorted(state["bots"])):       # whoever comes upon it unawares runs
            task = b["task"]
            if (task and task["kind"] in ("flee", "chase", "rest", "lost")) or (b["pos"][0], b["pos"][1]) in roofs or _dist(state, rules, b["pos"], q["pos"]) > r["fear"]:
                continue
            home = state["buildings"].get(b["home"]) if b["home"] else None
            dist, prev = E.reach(state, rules, b["pos"])
            spot = home["pos"] if home and dist[home["pos"][1] * w + home["pos"][0]] >= 0 else E.hearth(state)
            b["task"] = {"kind": "flee", "arg": "", "path": E._way(state, prev, spot) if dist[spot[1] * w + spot[0]] >= 0 else E._towards(state, rules, b["pos"], spot), "left": 20, "wait": 0, "reflex": True}
            b["pause"] = 0
            E._feel(b, "afraid", t, 120)
        if t >= inc["day"] * rules["day"] + r["gone"]:     # evening: it has had enough, and goes back into the forest
            q.update(full=True, path=_way(state, rules, q["pos"], q["den"]), wait=0)
            inc["stage"] = "leaving"
            events.append(_ev(state, inc, "left", ate=inc["ate"], pos=list(q["pos"])))
            _free_tasks(state, "chase", inc["id"])
            return True
        if q["path"]:
            _walk(state, rules, q, r["pace"])
            return True
        here = [(abs(x - q["pos"][0]) + abs(y - q["pos"][1]), y, x, k) for x, y, k in _bushes(state, rules, 0, 99) if abs(x - q["pos"][0]) + abs(y - q["pos"][1]) <= 10]
        if not here:
            q.update(full=True, path=_way(state, rules, q["pos"], q["den"]))
            inc["stage"] = "leaving"
            events.append(_ev(state, inc, "left", ate=inc["ate"], pos=list(q["pos"])))
            return True
        d, y, x, key = min(here)
        if d <= 1:
            q["eat"] += 1
            if q["eat"] >= r["eat"]:   # a while at a bush, and it is bare
                q["eat"] = 0
                n = state["nodes"][key]
                n["stock"] = max(0, n["stock"] - 3)
                if n["stock"] == 0:
                    n["back"] = t + rules["nodes"]["berries"]["regrow"]
                    inc["ate"] += 1
                state["nodes_v"] = state.get("nodes_v", 0) + 1
        else:
            q["path"] = E._towards(state, rules, q["pos"], [x, y])[:-1] or []
        return True
    if q["path"]:
        _walk(state, rules, q, max(1, r["pace"] - 1))      # (off it goes, quicker than it came)
    else:
        far = _dist(state, rules, q["pos"], q["den"])
        if far > 2 and q.get("legs", 0) < 8:
            q["path"], q["legs"] = _way(state, rules, q["pos"], q["den"]), q.get("legs", 0) + 1
        if not q["path"]:
            del state["beasts"][q["id"]]
            return False
    return True


def _way(state, rules, start, goal) -> list:
    """The whole way from `start` to `goal`, however far (a beast that leaves the land, a guest): [] when there is none."""
    dist, prev = E.reach(state, rules, start, far=True)
    return E._way(state, prev, goal) if dist[goal[1] * state["size"][0] + goal[0]] >= 0 else E._towards(state, rules, start, goal)


def _walk(state, rules, q, pace):
    if q["wait"] > 0:
        q["wait"] -= 1
        return
    q["pos"] = q["path"].pop(0)
    q["wait"] = pace - 1


# -- a year of plenty, and a blight --------------------------------------------------------------------------------------------
def _begin_bumper(state, rules, r, inc, events):
    t, n = state["tick"], 0
    for x, y, key in _bushes(state, rules, 0, r["near"], stocked=False):
        node = state["nodes"][key]
        node["stock"], node["back"] = rules["nodes"]["berries"]["stock"], 0
        n += 1
    state["nodes_v"] = state.get("nodes_v", 0) + 1
    inc.update(stage="on", until=t + r["days"] * rules["day"])
    if E.since(rules, "feasts", t) and not state.get("feast_due"):
        state["feast_due"] = "the feast of plenty"
    events.append(_ev(state, inc, "began", days=r["days"], n=n, feast=state.get("feast_due") == "the feast of plenty"))


def more(state, rules, kind) -> int:
    """What a year of plenty adds to each picking of berries, catch of fish, or take of honey."""
    if kind not in ("berries", "fish", "hive") or not part(state, rules):
        return 0
    return part(state, rules)["kinds"]["bumper"]["more"] if under_way(state, "bumper") else 0


def _step_bumper(state, rules, r, inc, events):
    if state["tick"] >= inc["until"]:
        events.append(_ev(state, inc, "over"))
        return False
    return True


def _begin_blight(state, rules, r, inc, events):
    bushes = _bushes(state, rules, 0, r["near"], stocked=False)
    if len(bushes) < 6:
        return False
    x, y, _ = bushes[int(E._noise(state["seed"], 9341, inc["day"]) * len(bushes))]
    inc.update(at=inc["day"] * rules["day"] + r["at"], spot=[x, y], way=E.compass(state["center"], [x, y]), by=[], burnt=0, spread=0)


def _sicken(state, rules, keys, t):
    for key in keys:
        n = state["nodes"][key]
        n.update(blight=t, stock=0, back=t + 10 ** 7)
    state["nodes_v"] = state.get("nodes_v", 0) + 1


def blighted(state) -> list:
    return sorted(k for k, n in state["nodes"].items() if n.get("blight"))


def _step_blight(state, rules, r, inc, events):
    t = state["tick"]
    if inc["stage"] == "due":
        if t < inc["at"]:
            return True
        x0, y0 = inc["spot"]
        sick = [k for x, y, k in _bushes(state, rules, 0, 99, stocked=False) if abs(x - x0) + abs(y - y0) <= 3][:4]
        if not sick:
            return False
        _sicken(state, rules, sick, t)
        inc.update(stage="on", next=t + rules["day"], until=t + r["days"] * rules["day"])
        events.append(_ev(state, inc, "began", n=len(sick), way=inc["way"], pos=list(inc["spot"])))
        return True
    sick = blighted(state)
    if not sick:
        if inc.get("by"):
            events.append(_ev(state, inc, "stopped", by=list(inc["by"]), burnt=inc["burnt"], pos=list(inc["spot"])))
        return False
    if t >= inc["until"] or inc["spread"] >= r["spread"] and t >= inc["next"]:      # it has run its course: the bushes come back by themselves, in time
        for key in sick:
            state["nodes"][key].pop("blight", None)
            state["nodes"][key]["back"] = t + rules["nodes"]["berries"]["regrow"] * 2
        state["nodes_v"] = state.get("nodes_v", 0) + 1
        events.append(_ev(state, inc, "over", n=len(sick), by=list(inc["by"]), pos=list(inc["spot"])))
        return False
    if t >= inc["next"]:               # a day on: each sick bush gives it to a healthy one near it
        healthy = _bushes(state, rules, 0, 99, stocked=False)
        new = []
        for key in sick:
            x0, _, y0 = key.partition(",")
            near = [k for x, y, k in healthy if abs(x - int(x0)) + abs(y - int(y0)) <= 3 and k not in new]
            if near:
                new.append(near[0])
        inc.update(next=t + rules["day"], spread=inc["spread"] + 1)
        if new:
            _sicken(state, rules, new, t)
            events.append(_ev(state, inc, "spread", n=len(new), sick=len(sick) + len(new), pos=list(inc["spot"])))
    return True


# -- mice in the store -----------------------------------------------------------------------------------------------------------
def _begin_mice(state, rules, r, inc, events):
    s = _store(state)
    if not s:
        return False
    inc.update(at=inc["day"] * rules["day"] + r["at"], store=s["id"], ate=0, by=[])


def _step_mice(state, rules, r, inc, events):
    t = state["tick"]
    s = state["buildings"].get(inc["store"])
    if not s:
        return False
    if inc["stage"] == "due":
        if t < inc["at"]:
            return True
        s["mice"] = r["nests"]
        inc.update(stage="on", until=t + r["days"] * rules["day"])
        events.append(_ev(state, inc, "began", building=s["id"], pos=list(s["pos"])))
        return True
    if not s.get("mice"):
        s.pop("mice", None)
        events.append(_ev(state, inc, "rid", building=s["id"], by=list(inc["by"]), ate=inc["ate"], pos=list(s["pos"])))
        return False
    if t % 60 == 0:                    # every hour they have a little more of the town's food
        n = min(s["goods"].get("food", 0), 1 + s["mice"] // 2)
        if n > 0:
            s["goods"]["food"] -= n
            inc["ate"] += n
    if t >= inc["until"]:
        s.pop("mice", None)
        events.append(_ev(state, inc, "over", building=s["id"], ate=inc["ate"], by=list(inc["by"]), pos=list(s["pos"])))
        return False
    return True


# -- a falling star ----------------------------------------------------------------------------------------------------------------
def _begin_star(state, rules, r, inc, events):
    day = inc["day"]
    for h in (21, 22, 23, 24, 25, 26):
        at = day * rules["day"] + h * 60 + int(E._noise(state["seed"], 9351, day * 31 + h) * 50)
        if E.weather(state, rules, at)["sky"] == "clear" and E.clock(dict(state, tick=at), rules)["night"]:
            spot = _land_at(state, rules, r["far"][0], r["far"][1], state["center"], ("meadow", "soil", "forest", "rock"), salt=61)
            if not spot:
                return False
            inc.update(at=at, spot=spot, way=E.compass(state["center"], spot))
            return True
    return False


def _step_star(state, rules, r, inc, events):
    t = state["tick"]
    if inc["stage"] == "due":
        if t < inc["at"]:
            return True
        roofs = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["done"] and b["kind"] in E.ROOFS}
        saw = [b["id"] for b in (state["bots"][k] for k in sorted(state["bots"])) if not (b["task"] and b["task"]["kind"] == "rest" and not b["task"]["path"]) and (b["pos"][0], b["pos"][1]) not in roofs]
        for k in saw:
            E._feel(state["bots"][k], "amazed", t, 360, "a star fell from the sky")
        inc.update(stage="lies", until=t + r["days"] * rules["day"], saw=saw)
        events.append(_ev(state, inc, "fell", way=inc["way"], saw=saw, pos=list(inc["spot"])))
        return True
    if inc["stage"] == "lies":
        for b in (state["bots"][k] for k in sorted(state["bots"])):
            if b["task"] and b["task"]["kind"] == "seek" and b["task"].get("arg") == inc["id"] and _dist(state, rules, b["pos"], inc["spot"]) <= 1:
                _star_found(state, rules, inc, b, events)
                return True
        if t >= inc["until"]:
            events.append(_ev(state, inc, "over", pos=list(inc["spot"])))
            return False
    if inc["stage"] == "found" and t - inc["found"] > 240:       # nobody said where it is to lie: by the fire
        ask = next((a for a in _st(state)["asks"] if a["id"] == inc["id"]), None)
        if ask:
            _st(state)["asks"].remove(ask)
        _laid(state, rules, inc, "fire", state["bots"].get(inc["bot"]), events)
        return False
    return inc["stage"] in ("lies", "found")


def _star_found(state, rules, inc, b, events):
    t = state["tick"]
    E._feel(b, "amazed", t, 480, "the star-stone in " + botlib.pro(b)["his"] + " hands")
    E._count(state, rules, b, "star")
    inc.update(stage="found", bot=b["id"], found=t)
    events.append(_ev(state, inc, "found", bot=b["id"], pos=list(inc["spot"])))
    _free_tasks(state, "seek", inc["id"])
    _st(state)["asks"].append({"id": inc["id"], "q": "stone", "bot": b["id"], "of": _stone_places(state, rules, b), "t": t})


def _stone_places(state, rules, b) -> list:
    out = ["fire"]
    if b.get("home") and b["home"] in state["buildings"]:
        out.append("home")
    lost = sorted((bond.get("l", 0), gid) for gid, bond in b["bonds"].items() if gid in state["gone"] and bond.get("l", 0) >= 0.3
                  and any(g["id"] == gid for g in state.get("graves") or ()))
    if lost:
        out.append("grave:" + lost[-1][1])
    return out


def _laid(state, rules, inc, where, b, events):
    t = state["tick"]
    if where == "home" and b and b.get("home") in state["buildings"]:
        pos = state["buildings"][b["home"]]["pos"]
    elif where.startswith("grave:"):
        pos = next((g["pos"] for g in state.get("graves") or () if g["id"] == where[6:]), None) or E.hearth(state)
    else:
        where, pos = "fire", E.hearth(state)
    st = _st(state)
    st["treasures"].append({"kind": "star", "pos": list(pos), "where": where, "by": (b or {}).get("id", ""), "t": t})
    who = (b or {}).get("name", "someone")
    E._moment(state, rules, f"{who} found the star that fell to the {inc['way'] or 'land'}", "the falling star", carve=False)
    inc["stage"] = "laid"
    events.append(_ev(state, inc, "laid", bot=(b or {}).get("id", ""), where=where, pos=list(pos),
                      **({"dead": (state["gone"].get(where[6:]) or {}).get("name", "")} if where.startswith("grave:") else {})))


# -- an old map ------------------------------------------------------------------------------------------------------------------
def _begin_map(state, rules, r, inc, events):
    w = state["size"][0]
    dist, _ = E.reach(state, rules, state["center"], far=True)
    marks = [m for m in (state.get("marks") or {}).values() if not m.get("found") and dist[m["pos"][1] * w + m["pos"][0]] >= 0]      # (what can be walked to)
    cx, cy = state["center"]
    if marks:
        m = max(marks, key=lambda m: (abs(m["pos"][0] - cx) + abs(m["pos"][1] - cy), m["id"]))
        inc.update(spot=list(m["pos"]), mark=m["id"])
    else:
        spot = _land_at(state, rules, r["far"][0], r["far"][1], state["center"], ("forest", "rock", "meadow"), salt=71)
        if not spot:
            return False
        inc.update(spot=spot, relic=RELICS[int(E._noise(state["seed"], 9361, inc["day"]) * len(RELICS))])
    inc.update(at=inc["day"] * rules["day"] + r["at"], way=E.compass(state["center"], inc["spot"]))


def _step_map(state, rules, r, inc, events):
    t = state["tick"]
    if inc["stage"] == "due":
        if t < inc["at"]:
            return True
        awake = [b for b in E.grown(state, rules) if not b.get("ill") and not (b["task"] and b["task"]["kind"] in ("rest", "attend"))]
        if not awake:
            return t - inc["at"] < 180
        out = [b for b in awake if b["task"] and b["task"]["kind"] == "gather" and b["task"].get("arg") in ("wood", "stone")]
        finder = max(out or awake, key=lambda b: (b["traits"]["curious"], b["id"]))
        if inc.get("mark") and (state["marks"].get(inc["mark"]) or {}).get("found"):
            return False
        E._feel(finder, "amazed", t, 480, "an old map " + botlib.pro(finder)["he"] + " found")
        inc.update(stage="map", bot=finder["id"], until=t + r["days"] * rules["day"])
        events.append(_ev(state, inc, "map", bot=finder["id"], way=inc["way"], shows="place" if inc.get("mark") else "hoard", pos=list(finder["pos"])))
        return True
    if inc["stage"] == "map":
        if inc.get("mark") and (state["marks"].get(inc["mark"]) or {}).get("found"):
            return False               # (someone came upon it another way)
        for b in (state["bots"][k] for k in sorted(state["bots"])):
            if b["task"] and b["task"]["kind"] == "expedition" and b["task"].get("arg") == inc["id"] and _dist(state, rules, b["pos"], inc["spot"]) <= 1:
                _reached(state, rules, r, inc, b, events)
                return False
        if t >= inc["until"]:
            events.append(_ev(state, inc, "over", bot=inc["bot"], pos=list(inc["spot"])))
            return False
    return True


def _reached(state, rules, r, inc, b, events):
    t = state["tick"]
    party = [o["id"] for o in (state["bots"][k] for k in sorted(state["bots"])) if o["task"] and o["task"]["kind"] == "expedition" and o["task"].get("arg") == inc["id"]
             and _dist(state, rules, o["pos"], inc["spot"]) <= 6]
    if inc.get("mark"):
        E._find(state, rules, b, state["marks"][inc["mark"]], events, how="map")
        events.append(_ev(state, inc, "reached", bot=b["id"], party=party, mark=inc["mark"], pos=list(inc["spot"])))
    else:
        goods = {}
        for k in party:
            o = state["bots"][k]
            for res, n in sorted(r["hoard"].items()):
                if res == "ore" and "ore" not in rules["nodes"]:
                    continue
                got = min(n // max(1, len(party)) + 1, E.room(rules, o, res))
                if got > 0:
                    o["pack"][res] = o["pack"].get(res, 0) + got
                    goods[res] = goods.get(res, 0) + got
        st = _st(state)
        dist, _ = E.reach(state, rules, state["center"], far=True)
        spot = E._beside(state, rules, dist, E.hearth(state)) or E.hearth(state)
        st["treasures"].append({"kind": "relic", "name": inc["relic"], "pos": list(spot), "where": "fire", "by": b["id"], "t": t})
        E._moment(state, rules, f"{b['name']} found {inc['relic']} where an old map led", "the old map", carve=False)
        events.append(_ev(state, inc, "hoard", bot=b["id"], party=party, relic=inc["relic"], goods=goods, pos=list(inc["spot"])))
    for k in party:
        E._feel(state["bots"][k], "delighted", t, 480, "what the old map led to")
        E._count(state, rules, state["bots"][k], "expedition")
    inc["stage"] = "reached"


# -- a footrace on a feast day ------------------------------------------------------------------------------------------------
def _begin_race(state, rules, r, inc, events):
    feast = E.feast_today(state, rules)
    if not feast:
        return False
    start = E.hearth(state)
    (w, h), rows = state["size"], state["rows"]
    dist, _ = E.reach(state, rules, start)
    open_ = {rules["terrain"][k]["char"] for k in ("meadow", "soil")}
    held = {(b["pos"][0], b["pos"][1]) for b in state["buildings"].values() if b["kind"] != "bridge"}
    turns = [[x, y] for y in range(h) for x in range(w) if r["turn"][0] <= dist[y * w + x] <= r["turn"][1] and rows[y][x] in open_ and (x, y) not in held]
    if not turns:
        return False
    turn = turns[int(E._noise(state["seed"], 9371, inc["day"]) * len(turns))]
    inc.update(at=inc["day"] * rules["day"] + r["at"], run=inc["day"] * rules["day"] + r["run"], start=list(start), turn=turn, feast=feast,
               way=E.compass(start, turn))


def runners(state, inc) -> list:
    return [b for b in (state["bots"][k] for k in sorted(state["bots"])) if b["task"] and b["task"]["kind"] == "race" and b["task"].get("arg") == inc["id"]]


def _step_race(state, rules, r, inc, events):
    t = state["tick"]
    if inc["stage"] == "due":
        if t < inc["at"]:
            return True
        inc["stage"] = "called"
        events.append(_ev(state, inc, "called", feast=inc["feast"], turn=inc["turn"], way=inc["way"], pos=list(inc["start"])))
        return True
    if inc["stage"] == "called" and t >= inc["run"]:
        ready = [b for b in runners(state, inc) if not b["task"]["path"] and _dist(state, rules, b["pos"], b["task"]["spot"]) <= 1]
        if len(ready) < r["least"]:
            events.append(_ev(state, inc, "off", n=len(ready), feast=inc["feast"], pos=list(inc["start"])))
            return False
        score = lambda b: (b["energy"] / 100 * 0.5 + 0.25 * b["traits"]["hardworking"] + 0.15 * b["traits"]["stubborn"] - (0.3 if b["hunger"] >= 60 else 0)
                           + 0.5 * E._noise(state["seed"], 9373, int(b["id"][1:]) * 7 + inc["day"]))
        order = sorted(ready, key=lambda b: (-score(b), b["id"]))
        slow = (0, 9, 6, 5, 4, 3, 3, 2)
        for i, b in enumerate(order):
            dist, prev = E.reach(state, rules, b["pos"])
            out = E._way(state, prev, inc["turn"])
            d2, p2 = E.reach(state, rules, inc["turn"])
            back = E._way(state, p2, b["pos"]) if d2[b["pos"][1] * state["size"][0] + b["pos"][0]] >= 0 else []
            b["task"].update(path=out + back, left=20, wait=0, slow=slow[min(i, len(slow) - 1)], steps=0, run=True)
        inc.update(stage="running", runners=[b["id"] for b in order])
        events.append(_ev(state, inc, "started", runners=list(inc["runners"]), feast=inc["feast"], turn=inc["turn"], pos=list(inc["start"])))
        return True
    if inc["stage"] == "running":
        back = [b for b in runners(state, inc) if b["task"].get("run") and not b["task"]["path"]]
        if back:
            best = {k: i for i, k in enumerate(inc["runners"])}
            won = min(back, key=lambda b: best.get(b["id"], 99))
            others = [k for k in inc["runners"] if k != won["id"]]
            E._feel(won, "won", t, 600, inc["feast"])
            E._count(state, rules, won, "races")
            for k in others:
                if k in state["bots"]:
                    E._feel(state["bots"][k], "merry", t, 240, "the footrace")
            inc.update(stage="won", won=won["id"], end=t + 60)
            events.append(_ev(state, inc, "won", bot=won["id"], of=list(inc["runners"]), feast=inc["feast"], pos=list(won["pos"])))
            _title(state, rules, won, "tale:race", r.get("byname"), "{he} won the first footrace the town ran", events)
        elif t - inc["run"] > 240:
            return False
        return True
    if inc["stage"] == "won":
        if all(not b["task"]["path"] for b in runners(state, inc)) or t >= inc["end"]:
            return False
    return True


# -- food gone from the store ---------------------------------------------------------------------------------------------------
def _begin_theft(state, rules, r, inc, events):
    s = _store(state)
    if not s:
        return False
    inc.update(at=(inc["day"] + 1) * rules["day"] + 120, store=s["id"], thief=THIEVES[int(E._noise(state["seed"], 9381, inc["day"]) * len(THIEVES))])


def _fox(state, rules, s):
    """The thief, seen at the store in the dark: off to the edge of the land with what it took."""
    den = E._edge(state, rules, E.Rng(state["seed"] * 37 + state["tick"]))
    dist, _ = E.reach(state, rules, state["center"], far=True)
    at = E._beside(state, rules, dist, s["pos"]) or list(s["pos"])
    state.setdefault("beasts", {})["x1"] = {"id": "x1", "kind": "fox", "pos": list(at), "den": den or list(at), "path": _way(state, rules, at, den) if den else [],
                                             "wait": 3, "full": True, "legs": 0}


def fox_runs(state, rules):
    """The fox, on its way: a step every other tick; gone at the edge of the land."""
    q = (state.get("beasts") or {}).get("x1")
    if not q:
        return
    if q["path"]:
        _walk(state, rules, q, 2)
    elif q["pos"] != q["den"] and q.get("legs", 0) < 6:
        q["path"], q["legs"] = _way(state, rules, q["pos"], q["den"]), q.get("legs", 0) + 1
        if not q["path"]:
            del state["beasts"]["x1"]
    else:
        del state["beasts"]["x1"]


def _step_theft(state, rules, r, inc, events):
    t, D = state["tick"], rules["day"]
    s = state["buildings"].get(inc["store"])
    if not s:
        return False
    if inc["stage"] == "due":
        if t < inc["at"]:
            return True
        n = min(s["goods"].get("food", 0), r["take"][0] + int(E._noise(state["seed"], 9383, inc["day"]) * (r["take"][1] - r["take"][0] + 1)))
        if n <= 0:
            return False
        s["goods"]["food"] -= n
        awake = sorted((abs(b["pos"][0] - s["pos"][0]) + abs(b["pos"][1] - s["pos"][1]), b["id"]) for b in E.grown(state, rules)
                       if not (b["task"] and b["task"]["kind"] == "rest" and not b["task"]["path"]))
        inc.update(stage="taken", food=n, awake=[k for _, k in awake], seen=(inc["day"] + 1) * D + 420, night2=(inc["day"] + 2) * D + 120)
        _fox(state, rules, s)
        events.append(_ev(state, inc, "night", building=s["id"], pos=list(s["pos"])))
        return True
    if inc["stage"] == "taken" and t >= inc["seen"]:
        suspect = state["bots"].get(next((k for k in inc["awake"] if k in state["bots"]), ""))
        if not suspect:
            newest = sorted((b.get("came") or 0, b["id"]) for b in E.grown(state, rules) if b.get("came") is not None)
            suspect = state["bots"].get(newest[-1][1]) if newest else None
        by = []
        if suspect:
            kin = set(suspect.get("parents") or ()) | {suspect.get("pair")} | {o["id"] for o in state["bots"].values() if suspect["id"] in (o.get("parents") or ())}
            doubt = sorted(((b["bonds"].get(suspect["id"], {}).get("l", 0), b["id"]) for b in E.grown(state, rules) if b is not suspect and b["id"] not in kin
                            and b["bonds"].get(suspect["id"], {}).get("l", 0) < 0.25))
            for _, k in doubt[:3]:
                E._grudge(state, state["bots"][k], suspect, f"{{he}} thinks {suspect['name']} took food from the store in the night".replace("{he}", botlib.pro(state["bots"][k])["he"]), like=-0.05)
                by.append(k)
            if by:
                E._feel(suspect, "wronged", t, 2 * D)
        inc.update(stage="suspected", suspect=suspect["id"] if suspect and by else "", by=by)
        events.append(_ev(state, inc, "missing", building=s["id"], food=inc["food"], suspect=inc["suspect"], by=by, pos=list(s["pos"])))
        return True
    if inc["stage"] == "suspected" and t >= inc["night2"]:
        guard = next((b for b in (state["bots"][k] for k in sorted(state["bots"])) if b["task"] and b["task"]["kind"] == "guard" and b["task"].get("arg") == inc["id"]
                      and not b["task"]["path"] and _dist(state, rules, b["pos"], s["pos"]) <= 2), None)
        _fox(state, rules, s)
        if guard:
            _cleared(state, rules, inc, guard, events)
            return False
        n = min(s["goods"].get("food", 0), r["take"][0] // 2 + 1)
        s["goods"]["food"] -= n
        inc.update(stage="again", food=inc["food"] + n, tracks=(inc["day"] + 2) * D + 420)
        return True
    if inc["stage"] == "again" and t >= inc["tracks"]:
        _cleared(state, rules, inc, None, events)
        return False
    return True


def _cleared(state, rules, inc, guard, events):
    """It was an animal all along: whoever thought otherwise of someone in the town knows better now."""
    t = state["tick"]
    suspect = state["bots"].get(inc.get("suspect") or "")
    for k in inc.get("by") or ():
        b = state["bots"].get(k)
        if not b:
            continue
        if suspect and suspect["id"] in (b.get("sore") or {}) and "took food from the store" in b["sore"][suspect["id"]][0]:
            del b["sore"][suspect["id"]]
        if suspect:
            E._feel(b, "ashamed", t, 480, suspect["name"])
            E._bond(b, suspect, like=0.06)
    if suspect:
        E._feel(suspect, "cleared", t, 480)
    if guard:
        E._feel(guard, "proud", t, 240, "watch at the store")
        E._count(state, rules, guard, "watched_store")
    _free_tasks(state, "guard", inc["id"])
    events.append(_ev(state, inc, "caught", thief=inc["thief"], bot=guard["id"] if guard else "", suspect=inc.get("suspect") or "", by=list(inc.get("by") or ()),
                      food=inc["food"], pos=list(state["buildings"][inc["store"]]["pos"])))


# -- a storm fells a stretch of forest -----------------------------------------------------------------------------------------
def storm(state, rules, events):
    """A storm has begun: now and then it fells a stretch of forest near the town (wood for the taking)."""
    rule = part(state, rules)
    if not rule or "windfall" not in rule["kinds"]:
        return
    r, day = rule["kinds"]["windfall"], state["tick"] // rules["day"]
    if day + 1 < rule["from_day"] or state.get("arriving") or day - (state.get("tales") or {}).get("last", {}).get("windfall", -10 ** 6) < r["every"] \
            or E._noise(state["seed"], 9391, state["tick"]) >= r["chance"]:
        return
    st = _st(state)
    iid = f"i{st['n'] + 1}"
    if _fell(state, rules, r, events, iid):
        st["n"] += 1
        st["last"]["windfall"] = day
        st["had"]["windfall"] = st["had"].get("windfall", 0) + 1


def _fell(state, rules, r, events, iid) -> bool:
    t, (cx, cy) = state["tick"], state["center"]
    trees = []
    for key in sorted(state["nodes"]):
        n = state["nodes"][key]
        if n["kind"] == "tree" and n["stock"] > 0 and not n.get("fallen"):
            x, _, y = key.partition(",")
            if r["near"][0] <= abs(int(x) - cx) + abs(int(y) - cy) <= r["near"][1]:
                trees.append((int(x), int(y), key))
    crowds = [(x, y, [k for x2, y2, k in trees if abs(x2 - x) + abs(y2 - y) <= r["radius"]]) for x, y, _ in trees]
    crowds = [c for c in crowds if len(c[2]) >= r["least"]]
    if not crowds:
        return False
    x, y, keys = crowds[int(E._noise(state["seed"], 9393, t) * len(crowds))]
    for key in keys[:8]:
        n = state["nodes"][key]
        n.update(fallen=t, stock=max(n["stock"], r["logs"]))
    state["nodes_v"] = state.get("nodes_v", 0) + 1
    events.append({"t": t, "k": "tale", "kind": "windfall", "what": "felled", "id": iid, "n": min(8, len(keys)), "way": E.compass(state["center"], [x, y]), "pos": [x, y]})
    return True


# -- what anyone can do about it -----------------------------------------------------------------------------------------------
def options(state, rules, bot, dist) -> list:
    """What this one can do about what is going on: [{"id": "<task>:<incident>", "group": "incident", ...}]."""
    rule, out = part(state, rules), []
    st = state.get("tales")
    if not rule or not st or not st.get("now"):
        return out
    t, w = state["tick"], state["size"][0]
    now = E.clock(state, rules)
    stage, p = botlib.stage(bot, t, rules), botlib.pro(bot)
    grown = stage != "child"
    d = lambda pos: dist[pos[1] * w + pos[0]]
    reach_ = lambda pos: d(pos) >= 0 or bool(E._towards(state, rules, bot["pos"], pos))
    for inc in st["now"]:
        kind, iid = inc["kind"], inc["id"]
        r = rule["kinds"][kind]
        if kind == "bard" and inc["stage"] == "come" and now["day"] * rules["day"] + r["listen"] <= t < inc["sing"]:
            spot = _ring(state, rules, bot, dist, inc["goal"], "listen", iid)
            if spot:
                text = f"go to the fire tonight to hear {inc['name']}, a wandering bard, sing of the past of {state['name']}"
                out.append({"id": f"listen:{iid}", "text": text, "group": "incident", "short": text, "brief": text, "spot": spot})
        elif kind == "lost" and inc["stage"] == "missing" and grown:
            kid = state["bots"].get(inc["bot"])
            if kid:
                i = int(bot["id"][1:])
                spot = [max(0, min(w - 1, kid["pos"][0] + (i % 5) - 2)), max(0, min(state["size"][1] - 1, kid["pos"][1] + (i * 3 % 5) - 2))]
                if state["rows"][spot[1]][spot[0]] == rules["terrain"]["water"]["char"]:
                    spot = list(kid["pos"])
                mine = bot["id"] in (kid.get("parents") or ())
                text = (f"search the forest to the {inc['way'] or 'edge of the town'} for {kid['name']}, " + (f"{p['his']} own child, who" if mine else "a child who")
                        + " has not come home; it is getting dark")
                out.append({"id": f"search:{iid}", "text": text, "group": "incident", "short": text, "brief": text, "spot": spot})
        elif kind == "bear" and inc["stage"] == "eating" and grown:
            q = bear(state)
            if q and 0 <= d(q["pos"]) <= 40:
                n = sum(1 for b in state["bots"].values() if b["task"] and b["task"]["kind"] == "chase" and b["task"].get("arg") == iid)
                text = (f"drive the bear away from the berry bushes, {d(q['pos'])} steps away, together with others: two or more, shouting and waving, scare it off"
                        + (f" ({n} {'is' if n == 1 else 'are'} on the way already)" if n else ""))
                out.append({"id": f"chase:{iid}", "text": text, "group": "incident", "short": text, "brief": "drive the bear away from the berry bushes, together with others",
                            "spot": list(q["pos"])})
        elif kind == "blight" and inc["stage"] == "on" and grown and now["hour"] < 20:
            sick = [[int(k.partition(",")[0]), int(k.partition(",")[2])] for k in blighted(state)]
            spot, dd = E._nearest(state, dist, [s for s in sick])
            if not spot:
                near = [E._beside(state, rules, dist, s) for s in sick]
                spot, dd = E._nearest(state, dist, [s for s in near if s])
            if spot:
                text = f"cut out and burn the berry bushes the blight is on, {dd} steps away, before it spreads to the rest ({len(sick)} are sick)"
                out.append({"id": f"burn:{iid}", "text": text, "group": "incident", "short": text, "brief": "cut out and burn the blighted berry bushes", "spot": spot})
        elif kind == "mice" and inc["stage"] == "on" and grown and not now["night"]:
            s = state["buildings"].get(inc["store"])
            spot = E._beside(state, rules, dist, s["pos"]) if s else None
            if spot:
                text = f"save the town's food from the mice in the store: set traps and stop up their holes ({s['mice']} nests left; they eat some of it every hour)"      # (so worded on a Tiiny, 2026-12-08: 0.07 of a morning's choice, against 0.04)
                out.append({"id": f"mice:{iid}", "text": text, "group": "incident", "short": text, "brief": "save the town's food from the mice in the store: set traps and stop up their holes", "spot": spot})
        elif kind == "star" and inc["stage"] == "lies" and grown and not now["night"] and reach_(inc["spot"]):
            far = d(inc["spot"])
            text = f"go out to the {inc['way'] or 'edge of the town'}, where a star fell from the sky, and look for it" + (f" ({far} steps away)" if far >= 0 else " (a long way out)")
            out.append({"id": f"seek:{iid}", "text": text, "group": "incident", "short": text, "brief": "look for the star that fell", "spot": list(inc["spot"])})
        elif kind == "map" and inc["stage"] == "map" and grown and 6 <= now["hour"] < 16 and reach_(inc["spot"]):
            finder = (state["bots"].get(inc["bot"]) or {}).get("name", "someone")
            what = "a place nobody in the town knows of" if inc.get("mark") else "something the people who lived here long ago left behind"
            whose = f"the old map {p['he']} found" if inc["bot"] == bot["id"] else f"the old map {finder} found"
            text = f"set out on an expedition to the {inc['way'] or 'edge of the land'}, where {whose} leads: it shows {what}"
            out.append({"id": f"expedition:{iid}", "text": text, "group": "incident", "short": text, "brief": "set out on the expedition the old map leads to", "spot": list(inc["spot"])})
        elif kind == "race" and inc["stage"] == "called" and stage == "adult" and t < inc["run"] - 10 and bot["hunger"] < 75:
            spot = _ring(state, rules, bot, dist, inc["start"], "race", iid)
            if spot:
                text = f"run in the footrace at noon, on {inc['feast']}: from the fire out to the {inc['way'] or 'far'} meadow and back, before the whole town; whoever wins is remembered"
                out.append({"id": f"race:{iid}", "text": text, "group": "incident", "short": text, "brief": "run in the footrace at noon", "spot": spot})
        elif kind == "theft" and inc["stage"] == "suspected" and grown and (now["hour"] >= 19 or now["hour"] < 1):
            s = state["buildings"].get(inc["store"])
            spot = E._beside(state, rules, dist, s["pos"]) if s else None
            if spot and not any(b["task"] and b["task"]["kind"] == "guard" and b["task"].get("arg") == iid for b in state["bots"].values()):
                mine = bot["id"] == inc.get("suspect")
                text = "keep watch at the store tonight, to see who takes the town's food" + (" (some think it was you: this is how to show them)" if mine else "")
                out.append({"id": f"guard:{iid}", "text": text, "group": "incident", "short": text, "brief": "keep watch at the store tonight", "spot": spot})
    return out


def weigh(state, rules, bot, opt) -> float:
    """How much a stand-in is drawn to doing something about an incident, by its nature and how it stands to it."""
    kind, _, iid = opt["id"].partition(":")
    tr, night = bot["traits"], E.clock(state, rules)["night"]
    inc = next((i for i in under_way(state) if i["id"] == iid), {})
    if bot["hunger"] >= 80 and kind != "search":
        return 0.0
    if kind == "listen":
        return 60 + 40 * tr["sociable"] + 10 * tr["curious"]
    if kind == "search":
        kid = state["bots"].get(inc.get("bot")) or {}
        mine = bot["id"] in (kid.get("parents") or ())
        return 230 if mine else 70 + 60 * tr["generous"] + (40 if bot["bonds"].get(kid.get("id"), {}).get("l", 0) > 0.2 else 0) - (20 if bot["energy"] < 25 else 0)
    if kind == "chase":
        return 45 + 50 * tr["stubborn"] + 25 * (1 - tr["careful"]) - (40 if botlib.stage(bot, state["tick"], rules) == "elder" else 0)
    if kind == "burn":
        return 40 + 30 * tr["careful"] + 15 * tr["hardworking"]
    if kind == "mice":
        return 36 + 30 * tr["careful"] + 10 * tr["hardworking"]
    if kind == "seek":
        return 0 if night else 20 + 60 * tr["curious"]
    if kind == "expedition":
        return 0 if night or bot["energy"] < 40 else 14 + 55 * tr["curious"] + (25 if inc.get("bot") == bot["id"] else 0)
    if kind == "race":
        return 30 + 30 * tr["sociable"] + 20 * tr["stubborn"] - (20 if bot["energy"] < 40 else 0)
    if kind == "guard":
        return 30 + 50 * tr["careful"] + (90 if inc.get("suspect") == bot["id"] else 0)
    return 0.0


def start(state, rules, bot, task, opt, prev):
    """Something done about an incident: to its place, and there for a while."""
    kind, iid = task["kind"], task["arg"]
    spot = list(opt["spot"])
    w = state["size"][0]
    dist, _ = E.reach(state, rules, bot["pos"])
    path = E._way(state, prev, spot) if dist[spot[1] * w + spot[0]] >= 0 else E._towards(state, rules, bot["pos"], spot)
    if kind in ("chase",) and path:
        path = path[:-2] or path[:1]       # (not right up to it)
    inc = next((i for i in under_way(state) if i["id"] == iid), {})
    left = {"listen": max(20, inc.get("sing", 0) + 30 - state["tick"]), "search": 30, "chase": 40, "burn": 25, "mice": part(state, rules)["kinds"]["mice"]["time"],
            "seek": 8, "expedition": 8, "race": 10 ** 6, "guard": _until_dawn(state, rules)}[kind]
    task.update(path=path, spot=spot, left=left)


def _until_dawn(state, rules) -> int:
    """Ticks from now to half past five in the morning (a watch through the night)."""
    t = state["tick"]
    end = (t // rules["day"]) * rules["day"] + 330
    return max(30, (end if end > t else end + rules["day"]) - t)


def finish(state, rules, bot, task, done, events) -> bool:
    """A task done about an incident has run its course: what came of it. True while it goes on."""
    t, kind, iid = state["tick"], task["kind"], task["arg"]
    inc = next((i for i in under_way(state) if i["id"] == iid), None)
    if not inc:
        return False
    spot = task.get("spot")
    if spot and _dist(state, rules, bot["pos"], spot) > (2 if kind == "chase" else 1) and kind not in ("search",):
        if E._go_on(state, rules, bot, spot):
            task["left"] = 3 if kind not in ("listen", "race", "guard") else task["left"]
            return True
        done["missed"] = True
        return False
    r = part(state, rules)["kinds"][inc["kind"]]
    if kind == "search":               # nobody here: on along the trail (the incident finds whoever comes near the child)
        kid = state["bots"].get(inc.get("bot"))
        if kid and inc["stage"] == "missing" and task.get("tries", 0) < 6:
            task.update(path=E._towards(state, rules, bot["pos"], kid["pos"]), left=10, tries=task.get("tries", 0) + 1)
            return True
        return False
    if kind == "chase":                # it stands its ground a while longer, while the bear is there
        if inc["stage"] == "eating" and task.get("tries", 0) < 2:
            q = bear(state)
            if q and _dist(state, rules, bot["pos"], q["pos"]) > 3:
                task["path"] = E._towards(state, rules, bot["pos"], q["pos"])[:-2]
            task.update(left=30, tries=task.get("tries", 0) + 1)
            return True
        return False
    if kind == "burn":
        sick = sorted((abs(int(k.partition(",")[0]) - bot["pos"][0]) + abs(int(k.partition(",")[2]) - bot["pos"][1]), k) for k in blighted(state))
        cut = [k for d_, k in sick if d_ <= 3][:2]
        for k in cut:
            n = state["nodes"][k]
            n.pop("blight", None)
            n.update(stock=0, back=t + rules["nodes"]["berries"]["regrow"])
        if cut:
            state["nodes_v"] = state.get("nodes_v", 0) + 1
            inc["burnt"] += len(cut)
            inc["by"] = [k for k in inc["by"] if k != bot["id"]] + [bot["id"]]
            done["got"] = len(cut)
            E._used(state, rules, bot, "wood", events)
        elif sick and task.get("tries", 0) < 3:          # the nearest sick bush, then
            k = sick[0][1]
            dist, _ = E.reach(state, rules, bot["pos"])
            nxt = E._beside(state, rules, dist, [int(k.partition(",")[0]), int(k.partition(",")[2])])
            if nxt:
                task.update(path=E._towards(state, rules, bot["pos"], nxt), spot=nxt, left=r["burn"], tries=task.get("tries", 0) + 1)
                return True
        return False
    if kind == "mice":
        s = state["buildings"].get(inc.get("store") or "")
        if s and s.get("mice"):
            s["mice"] = max(0, s["mice"] - (2 if bot["traits"]["careful"] >= 0.65 else 1))
            inc["by"] = [k for k in inc["by"] if k != bot["id"]] + [bot["id"]]
            done["got"] = 1
        return False
    if kind in ("seek", "expedition"):         # the incident sees who got there; whoever did not stands and looks about a little, then goes home
        return False
    if kind == "listen":
        return False
    if kind == "race":
        if task.get("run"):
            return False
        task["left"] = 10 ** 6
        return True
    if kind == "guard":
        return False
    return False


def on_step(bot, task):
    """A step of the way, for someone running a race: the slower ones lose a tick now and then."""
    if task.get("slow"):
        task["steps"] = task.get("steps", 0) + 1
        if task["steps"] % task["slow"] == 0:
            task["wait"] += 1


# -- what the town decides: which ware, where the star-stone lies ------------------------------------------------------------------
def answer(state, rules, cmd) -> list:
    """{"tale": incident, "pick": what}: the answer to a question the town was asked (st["asks"])."""
    if not part(state, rules):
        return []
    st = _st(state)
    ask = next((a for a in st["asks"] if a["id"] == cmd.get("tale")), None)
    pick = str(cmd.get("pick") or "")
    inc = next((i for i in st["now"] if i["id"] == cmd.get("tale")), None)
    if not ask or not inc or pick not in ask["of"]:
        return []
    st["asks"].remove(ask)
    bot = state["bots"].get(ask["bot"])
    events = []
    if ask["q"] == "buy" and bot:
        _bought(state, rules, inc, pick, bot, events)
    elif ask["q"] == "stone":
        _laid(state, rules, inc, pick, bot, events)
        st["now"].remove(inc)
    return events


def by_nature(state, rules, ask) -> str:
    """What a stand-in answers, by its nature and the town's needs."""
    bot = state["bots"].get(ask["bot"]) or {"traits": {}}
    tr = bot.get("traits") or {}
    if ask["q"] == "buy":
        food = sum(s["goods"].get("food", 0) for s in E._stores(state)) / max(1, len(state["bots"]))
        score = {"seedlings": 0.5 + (0.3 if food < 6 else 0) + 0.2 * tr.get("careful", 0.5), "bees": 0.45 + (0.3 if food < 6 else 0) + 0.2 * tr.get("curious", 0.5),
                 "cat": 0.4 + 0.3 * tr.get("careful", 0.5) + (0.3 if (state.get("tales") or {}).get("had", {}).get("mice") else 0),
                 "tool": 0.45 + 0.3 * tr.get("hardworking", 0.5), "none": 0.2 + 0.4 * (1 - tr.get("generous", 0.5))}
        x = E._noise(state["seed"], 9401, state["tick"])
        live = [k for k in ask["of"] if k == "none" or price(state, rules, k)]
        best = sorted(live, key=lambda k: (-(score.get(k, 0) + 0.3 * E._noise(state["seed"], 9403 + len(k), int(x * 1000))), k))
        return best[0] if best else "none"
    if any(k.startswith("grave:") for k in ask["of"]) and tr.get("generous", 0.5) >= 0.55:
        return next(k for k in ask["of"] if k.startswith("grave:"))
    if "home" in ask["of"] and tr.get("sociable", 0.5) < 0.4:
        return "home"
    return "fire"


QUESTIONS = {"buy": "{peddler}, a peddler, has come to the store with wares from far away, and {name} is to choose for the town which of them it buys, "
                    "paying with what the store has to spare. Which does {name} buy?",
             "stone": "{name} has found the star that fell from the sky last night: a warm, glittering stone. Where does {name} lay it?"}


def question(state, rules, ask) -> tuple:
    """The question for the decision model, and what each answer means in words: (question, {key: words})."""
    bot = state["bots"][ask["bot"]]
    inc = next(i for i in under_way(state) if i["id"] == ask["id"])
    p = botlib.pro(bot)
    told = {}
    if ask["q"] == "buy":
        for k in ask["of"]:
            if k == "none":
                told[k] = "nothing this time: the town keeps what it has"
                continue
            cost = price(state, rules, k)
            if not cost:
                continue
            text = WARES[k]
            if k == "tool":
                tool, to = _tool_ware(state, rules)
                text = text.format(tool=tool, name=state["bots"][to]["name"] if to != bot["id"] else p["him"] + "self", does=TOOL_FOR.get(tool, "works"))
            told[k] = f"{text} (for {cost[1]} {cost[0]})"
        return QUESTIONS["buy"].format(peddler=inc.get("name", "A peddler"), name=bot["name"]), told
    for k in ask["of"]:
        if k == "fire":
            told[k] = "by the town's fire, for everyone to see"
        elif k == "home":
            told[k] = f"in {p['his']} own home"
        elif k.startswith("grave:"):
            told[k] = f"on the grave of {(state['gone'].get(k[6:]) or {}).get('name', 'someone')}, whom {p['he']} loved"
    return QUESTIONS["stone"].format(name=bot["name"]), told


# -- what the minds are told, and what the page draws ----------------------------------------------------------------------------
def told(state, rules, bot) -> list:
    """What is going on, as plain sentences for someone's situation."""
    if not part(state, rules):
        return []
    out, t = [], state["tick"]
    for inc in under_way(state):
        k, s = inc["kind"], inc["stage"]
        way = inc.get("way") or "edge of the town"
        if k == "bard" and s == "come":
            out.append(f"A wandering bard, {inc['name']}, has come to the town and will sing of its past by the fire tonight.")
        elif k == "peddler" and s in ("come", "asked"):
            out.append(f"A peddler, {inc['name']}, has come to the store with wares nobody here has seen before.")
        elif k == "travellers" and s == "come":
            out.append(f"A family of travellers, {inc['name']} and {'two others' if len(inc.get('family') or ()) == 2 else 'one other'}, have come to ask the assembly whether they may stay.")
        elif k == "lost" and s == "missing":
            mine = bot["id"] in ((state["bots"].get(inc["bot"]) or {}).get("parents") or ())
            out.append(f"{inc['name']}, " + (f"{botlib.pro(bot)['his']} own child, " if mine else "a child, ") + f"has not come home: lost in the forest to the {way}.")
        elif k == "bear" and s == "eating":
            out.append(f"A bear is at the berry bushes to the {way}: two or more together can drive it off.")
        elif k == "bumper":
            out.append("This is a time of plenty: the bushes are heavy with berries, and the water full of fish.")
        elif k == "blight" and s == "on":
            out.append(f"A blight is on the berry bushes to the {way}: it spreads unless the sick bushes are cut out and burnt.")
        elif k == "mice" and s == "on":
            out.append("There are mice in the store: they eat some of the town's food every hour.")
        elif k == "star" and s == "lies":
            out.append(f"A star fell from the sky last night, to the {way}; nobody has found it yet.")
        elif k == "map" and s == "map":
            out.append(f"{(state['bots'].get(inc['bot']) or {}).get('name', 'Someone')} has found an old map: it shows something to the {way}.")
        elif k == "race" and s == "called":
            out.append(f"There is a footrace at noon by the fire, for {inc['feast']}.")
        elif k == "theft" and s in ("suspected", "again"):
            who = (state["bots"].get(inc.get("suspect") or "") or {}).get("name")
            out.append("Food went missing from the store in the night" + (f"; some think {who} took it." if who and who != bot["name"] else "; some think it was you." if who else "."))
    return out


def frame(state, rules) -> dict:
    """What the page draws of what is going on: {"now": [...], "treasures": [...]}; {} where there is nothing."""
    st = state.get("tales") if part(state, rules) else None
    if not st:
        return {}
    now = []
    for inc in st["now"]:
        one = {"id": inc["id"], "kind": inc["kind"], "stage": inc["stage"]}
        for key in ("spot", "way", "bot", "name", "store", "turn", "start", "feast", "runners", "suspect"):
            if inc.get(key) is not None:
                one[key] = inc[key]
        if inc["kind"] == "star" and inc["stage"] != "lies":
            one.pop("spot", None)      # (until it has fallen it is nowhere)
        now.append(one)
    out = {}
    if now:
        out["now"] = now
    if st.get("treasures"):
        out["treasures"] = [dict(q) for q in st["treasures"][-12:]]
    if st.get("cat"):
        out["cat"] = st["cat"]["store"]
    return out


WARE_SHORT = {"seedlings": "seedlings of berry bushes", "bees": "a hive of bees", "cat": "a cat for the store", "tool": "a fine iron tool"}


def fact(e, n) -> str:
    """An incident's event as a plain sentence for the chronicle (`n`: a name for an id); "" for what is not worth telling.
    (Each sentence is made only for its own moment: another moment's names need not be there.)"""
    k, w = e["kind"], e["what"]
    way = f"to the {e['way']}" if e.get("way") else "near the town"
    names = lambda ids: (", ".join(n(b) for b in ids[:-1]) + " and " + n(ids[-1])) if len(ids) > 1 else n(ids[0]) if ids else "someone"
    who = n(e.get("bot") or "")
    said = {
        ("bard", "came"): lambda: f"{e.get('name', 'Someone')}, a wandering bard, came to the town.",
        ("bard", "sang"): lambda: f"In the evening {e.get('name', 'the bard')}, the bard, sang of the town's past by the fire; {len(e.get('there') or [])} listened.",
        ("peddler", "came"): lambda: f"{e.get('name', 'Someone')}, a peddler, came to the store with wares from far away.",
        ("peddler", "bought"): lambda: (f"{who} bought {WARE_SHORT.get(e['ware'], e['ware'])} from the peddler for the town"
                                        + (f", for {next(iter(e['paid'].values()))} {next(iter(e['paid']))}" if e.get("paid") else "") + "."
                                        if e.get("ware") else f"The peddler went on: {who} bought nothing."),
        ("travellers", "came"): lambda: f"A family of travellers, {e.get('name', 'someone')} and {' and '.join(e.get('names') or [])}, came to ask whether they might stay.",
        ("lost", "strayed"): lambda: f"{e.get('name', 'A child')}, a child, wandered off into the forest {way}.",
        ("lost", "missing"): lambda: f"{e.get('name', 'A child')} did not come home: the child was lost in the forest {way}.",
        ("lost", "found"): lambda: f"{who} searched the forest and found {e.get('name', 'the child')}, and brought the child home.",
        ("lost", "home"): lambda: f"{e.get('name', 'The child')} found the way home alone.",
        ("bear", "came"): lambda: f"A bear came to the berry bushes {way}.",
        ("bear", "driven"): lambda: f"{names(e.get('by') or [])} drove the bear away from the berry bushes.",
        ("bear", "left"): lambda: "The bear went back into the forest" + (f", having stripped {e['ate']} bushes." if e.get("ate") else "."),
        ("bear", "swiped"): lambda: f"The bear went for {who}, who had come too close alone.",
        ("bumper", "began"): lambda: "A time of plenty began: the bushes are heavy with berries, and the water is full of fish.",
        ("blight", "began"): lambda: f"A blight fell on the berry bushes {way}.",
        ("blight", "spread"): lambda: f"The blight spread to {e.get('n', 0)} more bushes.",
        ("blight", "stopped"): lambda: f"{names(e.get('by') or [])} cut out and burnt the blighted bushes, and the blight was stopped.",
        ("blight", "over"): lambda: "The blight on the berry bushes burnt itself out.",
        ("mice", "began"): lambda: "Mice got into the store.",
        ("mice", "rid"): lambda: f"{names(e.get('by') or [])} rid the store of the mice" + (f", which had eaten {e['ate']} food." if e.get("ate") else "."),
        ("mice", "over"): lambda: f"The mice left the store, having eaten {e.get('ate', 0)} food.",
        ("star", "fell"): lambda: f"A star fell from the sky {way}" + (f"; {len(e['saw'])} saw it." if e.get("saw") else "."),
        ("star", "found"): lambda: f"{who} found the star that fell: a warm, glittering stone.",
        ("star", "laid"): lambda: f"{who} laid the star-stone " + ("by the town's fire." if e.get("where") == "fire" else f"in {who}'s own home." if e.get("where") == "home"
                                                                   else f"on the grave of {e.get('dead') or 'someone'}."),
        ("star", "over"): lambda: "Nobody found the star that fell.",
        ("map", "map"): lambda: f"{who} found an old map that shows something {way}.",
        ("map", "hoard"): lambda: f"Following the old map, {names(e.get('party') or [e.get('bot', '')])} found {e.get('relic', 'something old')}, left by those who lived here long ago.",
        ("map", "reached"): lambda: f"Following the old map, {who} found a place nobody knew of.",
        ("map", "over"): lambda: "Nobody followed the old map.",
        ("race", "won"): lambda: f"{who} won the footrace at {e.get('feast', 'the feast')}, against {len(e.get('of') or []) - 1} others.",
        ("race", "off"): lambda: "Too few came to run, and there was no footrace.",
        ("theft", "missing"): lambda: f"Food went missing from the store in the night: {e.get('food', 0)}" + (f"; some thought {n(e['suspect'])} had taken it." if e.get("suspect") else "."),
        ("theft", "caught"): lambda: (f"It was {e.get('thief', 'an animal')} that had taken the food" + (f": {who} kept watch at the store and saw it." if e.get("bot") else ": its tracks were found by the store.")
                                      + (f" {n(e['suspect'])} had taken nothing." if e.get("suspect") else "")),
        ("windfall", "felled"): lambda: f"The storm felled {e.get('n', 0)} trees {way}: wood for the taking.",
    }.get((k, w))
    return said() if said else ""


BEGIN = {"bard": _begin_bard, "peddler": _begin_peddler, "travellers": _begin_travellers, "lost": _begin_lost, "bear": _begin_bear, "bumper": _begin_bumper,
         "blight": _begin_blight, "mice": _begin_mice, "star": _begin_star, "map": _begin_map, "race": _begin_race, "theft": _begin_theft}
STEP = {"bard": _step_bard, "peddler": _step_peddler, "travellers": _step_travellers, "lost": _step_lost, "bear": _step_bear, "bumper": _step_bumper,
        "blight": _step_blight, "mice": _step_mice, "star": _step_star, "map": _step_map, "race": _step_race, "theft": _step_theft}
