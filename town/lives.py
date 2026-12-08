"""Lives of their own (engine 30), for worlds made from 8.0 on (rules["lives"]): every grown inhabitant sets its
heart on something beyond today, and free time is spent on something.

An ambition is chosen in the evening from three the world offers, by what suits that one (its nature, its trade, its
town and its land): a work that will carry its name (an orchard, a garden, a lookout on high ground, a bench where the
view is best, a hut in the woods, a cairn for someone it lost, a tavern), or something to come to (to walk to every
corner of the land, to become the town's master of a trade, to make peace with someone it has fallen out with). The
choice is a command ({"bot", "ambition": kind}), so the past plays again as it was. A work goes the way of a house of
one's own: its maker chooses where, of two or three places told in words, marks it out, brings what it takes and
builds it, and anyone may help. When it stands it is named after its maker ("Mira's orchard"), that is told, its maker
is proud (and the first to make one of its kind may be called after it), and it is of use: an orchard bears fruit, and
at a bench, a garden, a hut, a cairn, the lookout or the tavern there is somewhere to spend an evening. A while after
one ambition has come true, the next is chosen. A work outlives its maker, and keeps its name.

Free time (a day of rest, the evening, after dark): instead of standing about, something that suits the moment and
the one doing it: fishing for fun, swimming in summer, sliding on the ice in winter, playing with the children,
whittling, singing by the water, picking flowers, watching the stars, an evening at somebody's work. It cheers, and
those who spend it side by side grow a little closer.
"""
from __future__ import annotations

from . import bots as botlib
from . import engine as E

NAMES = {"orchard": "orchard", "garden": "garden", "lookout": "lookout", "bench": "bench", "hut": "hut", "cairn": "cairn", "tavern": "tavern"}


def part(state, rules):
    """The rules of lives of their own, where this world has them (from the moment it was given them): only a world
    with a land of its own (made from 8.0 on) lives so; one made as before does not, whatever its rules hold."""
    return E.since(rules, "lives", state["tick"]) if state.get("land") else None


def own_work(rules, kind) -> bool:
    """Is this kind of building somebody's own work (an orchard, a bench …), not the town's?"""
    return bool((rules["buildings"].get(kind) or {}).get("own"))


def people(state, rules, name: str, usual: int) -> int:
    """How many inhabitants a stage asks for: fewer where lives are their own (a town has things to do at every stage)."""
    lv = part(state, rules)
    return int((lv.get("people") or {}).get(name, usual)) if lv else usual


# -- ambitions ----------------------------------------------------------------------------------------------------------
def _best_trade(bot):
    """Its most practised trade and how much it has done of it: (trade, count); (None, 0) without one."""
    sk = bot.get("skill") or {}
    best = max(sorted(sk), key=lambda k: sk[k], default=None)
    return (best, sk[best]) if best else (None, 0)


def _loss(state, bot):
    """Someone it was close to who has died, for whom no cairn stands or is being raised: the id, or None."""
    raised = {b.get("for") for b in state["buildings"].values() if b["kind"] == "cairn"} | {(o.get("ambition") or {}).get("for") for o in state["bots"].values()}
    close = sorted((bond.get("l", 0), gid) for gid, bond in bot["bonds"].items() if gid in state["gone"] and state["gone"][gid].get("died") is not None
                   and bond.get("l", 0) >= 0.35 and gid not in raised)
    return close[-1][1] if close else None


def _foe(state, bot):
    """Someone in the town it has fallen out with (the worst of them): the id, or None."""
    bad = sorted((bond.get("l", 0), o) for o, bond in bot["bonds"].items() if o in state["bots"] and E.stands(bot, o) in ("foe", "sore"))
    return bad[0][1] if bad else None


def words(state, rules, kind, bot, amb=None) -> str:
    """What an ambition is, in words for the models and the page ("plant an orchard", "raise a cairn for Tobo");
    `amb`: the ambition once chosen (whom it is for, the trade, as they were then)."""
    rule, amb = part(state, rules)["ambitions"]["kinds"][kind], amb or {}
    who = amb.get("for") or (_loss(state, bot) if kind == "cairn" else _foe(state, bot) if kind == "mend" else None)
    name = (state["bots"].get(who) or state["gone"].get(who) or {}).get("name", "someone") if who else "someone"
    trade = amb.get("trade") or _best_trade(bot)[0]
    return rule["text"].replace("{his}", botlib.pro(bot)["his"]).replace("{dead}", name).replace("{foe}", name) \
        .replace("{trade}", (rules["skills"]["trades"].get(trade) or "craftsman") if trade else "craftsman")


def offers(state, rules, bot) -> list:
    """The ambitions this one may set its heart on now, best fitting first (three at the most): [kind]. What it has
    done already is not offered again; a work only where there is a place for it; the rest by what it needs (a home
    for a garden, someone lost for a cairn, a village for a tavern, land nobody has seen, a trade it is practised at,
    someone it has fallen out with)."""
    lv, t = part(state, rules), state["tick"]
    rule = lv["ambitions"]
    done = {d["kind"] for d in bot.get("ambitions_done") or ()}
    taken = [(o.get("ambition") or {}).get("kind") for o in sorted(state["bots"].values(), key=lambda o: o["id"]) if o is not bot and o.get("ambition")] \
        + [k for b, w in sorted((state.get("wants") or {}).items()) if b != bot["id"] for k in w["kinds"]]      # (and what others were offered tonight)
    seen, there = E.looked(state, rules) if E.since(rules, "marks", t) else (1, 1)
    trade, practised = _best_trade(bot)
    out = []
    for i, kind in enumerate(sorted(rule["kinds"])):
        r = rule["kinds"][kind]
        if kind in done:
            continue
        need = r.get("needs")
        if need == "home" and not bot.get("home"):
            continue
        if need == "loss" and not _loss(state, bot):
            continue
        if need == "village" and E.age(state, rules) < 1:
            continue
        if kind == "tavern" and ("tavern" in taken or any(b["kind"] == "tavern" for b in state["buildings"].values())):
            continue                       # (one tavern in a town)
        if kind == "explore" and (not there or seen / there >= 0.85):
            continue
        if kind == "master" and not (trade and rule["kinds"]["master"].get("from", 30) <= practised < r["goal"]):
            continue
        if kind == "mend" and not _foe(state, bot):
            continue
        same = sum(1 for b in state["buildings"].values() if r.get("work") and b["kind"] == r["work"]) + sum(1 for k in taken if k == kind)
        most = (rules["buildings"].get(r.get("work") or "") or {}).get("most")
        if most and same >= most:
            continue                       # (a town has one lookout, one tavern; three orchards at the most …)
        if r.get("work") and not E._places(state, rules, r["work"], by=bot):
            continue
        like = sum(w * (bot["traits"].get(tr, 0.5) - 0.5) for tr, w in sorted((r.get("likes") or {}).items())) * 2
        like -= rule.get("same", 0.6) * same           # (what others have made, or are making, draws one less)
        like += 0.5 if r.get("skill") and r["skill"] == trade else 0.0
        like += 0.7 * E._noise(state["seed"], 8401 + i, int(bot["id"][1:]) * 1009 + t // rules["day"])      # (and what the day brings to mind)
        out.append((like, kind))
    out.sort(key=lambda x: (-x[0], x[1]))
    return [k for _, k in out[:rule.get("offer", 3)]]


def _extras(state, rules, bot, kind) -> dict:
    """What an ambition of this kind holds on to from the moment it is chosen: whom it is for, the trade, where it began."""
    if kind == "cairn":
        return {"for": _loss(state, bot)}
    if kind == "mend":
        return {"for": _foe(state, bot)}
    if kind == "master":
        return {"trade": _best_trade(bot)[0]}
    if kind == "explore":
        return {"n": 0}
    return {}


def choose(state, rules, cmd) -> list:
    """{"bot", "ambition": kind}: the one it sets its heart on, of those it was offered."""
    t, bid, kind = state["tick"], cmd.get("bot"), cmd.get("ambition")
    offer = (state.get("wants") or {}).get(bid)
    bot = state["bots"].get(bid)
    if not part(state, rules) or not bot or not offer or kind not in offer["kinds"] or bot.get("ambition"):
        return []
    del state["wants"][bid]
    amb = dict({"kind": kind, "t": t, "work": None}, **_extras(state, rules, bot, kind))
    amb["text"] = words(state, rules, kind, bot, amb)
    bot["ambition"] = amb
    E._feel(bot, "eager", t, 6 * 60, amb["text"])
    return [{"t": t, "k": "ambition", "what": "chosen", "bot": bid, "kind": kind, "text": amb["text"], "of": list(offer["kinds"]), "pos": list(bot["pos"]),
             **({"model": cmd["model"]} if isinstance(cmd.get("model"), str) else {})}]


def progress(state, rules, bot) -> tuple:
    """How far its ambition has come: (share from 0 to 1, where it stands in words); (0, "") without one."""
    amb = bot.get("ambition")
    if not amb:
        return 0.0, ""
    lv = part(state, rules)
    r = lv["ambitions"]["kinds"][amb["kind"]]
    p = botlib.pro(bot)
    if r.get("work"):
        b = state["buildings"].get(amb.get("work") or "")
        if not b:
            return 0.0, f"{p['he']} has not chosen the place for it yet"
        job = E.job_of(b)
        share = min(1.0, job["progress"] / E.work_of(rules, b)) if job else 1.0
        need = E.lacking(b)
        return share, (f"the place is marked out; it still needs {' and '.join(f'{n} {r_}' for r_, n in sorted(need.items()))}" if need
                       else f"it is {int(100 * share)}% built")
    if amb["kind"] == "explore":
        return min(1.0, amb.get("n", 0) / r["goal"]), f"{p['he']} has been out to the far parts of the land {amb.get('n', 0)} times of {r['goal']}"
    if amb["kind"] == "master":
        n = (bot.get("skill") or {}).get(amb.get("trade"), 0)
        return min(1.0, n / r["goal"]), f"{p['he']} is {E.level(rules, bot, amb.get('trade'))[1] or 'still learning'}"
    if amb["kind"] == "mend":
        foe = amb.get("for")
        if foe not in state["bots"]:
            return 0.0, ""
        return (1.0 if E.stands(bot, foe) not in ("foe", "sore") and bot["bonds"].get(foe, {}).get("l", 0) >= 0 else 0.0), \
            f"{p['he']} and {state['bots'][foe]['name']} are still at odds"
    return 0.0, ""


def _title(state, rules, bot, kind, events):
    """The first to bring an ambition of this kind about may be called after it ("the Planter"), if it has no byname yet."""
    name = part(state, rules)["ambitions"]["kinds"][kind].get("byname")
    held = state.setdefault("titles", {})
    if not name or bot.get("title") or f"work:{kind}" in held or not E.since(rules, "titles", state["tick"]):
        return
    was = botlib.byname(bot)
    bot["title"], held[f"work:{kind}"] = name, bot["id"]
    E._feel(bot, "honoured", state["tick"], 480, name)
    events.append({"t": state["tick"], "k": "titled", "bot": bot["id"], "key": f"work:{kind}", "title": name, "was": was,
                   "why": f"{botlib.pro(bot)['he']} did what {botlib.pro(bot)['he']} had set {botlib.pro(bot)['his']} heart on: to {bot['ambition']['text'] if bot.get('ambition') else kind}",
                   "pos": list(bot["pos"])})


def _fulfilled(state, rules, bot, events, **more):
    t, amb = state["tick"], bot["ambition"]
    lv = part(state, rules)
    _title(state, rules, bot, amb["kind"], events)
    E._feel(bot, "achieved", t, 8 * 60, amb["text"])
    events.append(dict({"t": t, "k": "ambition", "what": "fulfilled", "bot": bot["id"], "kind": amb["kind"], "text": amb["text"], "since": amb["t"], "pos": list(bot["pos"])}, **more))
    bot.setdefault("ambitions_done", []).append({"kind": amb["kind"], "t": t, "text": amb["text"], **({"work": amb["work"]} if amb.get("work") else {})})
    bot["ambition"] = None
    bot["ambition_rest"] = t + lv["ambitions"].get("rest_days", 2) * rules["day"]


def begun(state, rules, bot, b):
    """The site of somebody's own work has been marked out: it is its maker's, and its ambition knows where it is."""
    b["owners"] = [bot["id"]]
    amb = bot.get("ambition") or {}
    if amb.get("for"):
        b["for"] = amb["for"]
    if amb and (part(state, rules)["ambitions"]["kinds"][amb["kind"]].get("work") == b["kind"]):
        amb["work"] = b["id"]


def wants_site(state, rules, bot, kind) -> bool:
    """Is this a work its ambition still needs a place for?"""
    amb = bot.get("ambition") or {}
    lv = part(state, rules)
    return bool(lv and amb and lv["ambitions"]["kinds"][amb["kind"]].get("work") == kind and not state["buildings"].get(amb.get("work") or ""))


def name_of(state, rules, b) -> str:
    """What a finished work is called: after its maker ("Mira's orchard"); a cairn after the one it was raised for."""
    maker = (b.get("owners") or [b.get("by")])[0]
    who = (state["bots"].get(maker) or state["gone"].get(maker) or {}).get("name", "")
    if b["kind"] == "cairn" and b.get("for"):
        dead = (state["gone"].get(b["for"]) or state["bots"].get(b["for"]) or {}).get("name", "")
        return f"the cairn for {dead}" if dead else "the cairn"
    return f"{who}'s {NAMES.get(b['kind'], b['kind'])}" if who else f"the {NAMES.get(b['kind'], b['kind'])}"


def built(state, rules, b, by, events):
    """Somebody's own work stands: it is named after its maker, and the ambition it was has come true (whoever laid
    the last stone; a maker who is gone keeps the name)."""
    b["name"] = name_of(state, rules, b)
    maker = state["bots"].get((b.get("owners") or [None])[0])
    if maker and (maker.get("ambition") or {}).get("work") == b["id"]:
        _fulfilled(state, rules, maker, events, building=b["id"], name=b["name"], finished_by=by["id"])
    else:
        events.append({"t": state["tick"], "k": "ambition", "what": "finished", "bot": by["id"], "kind": b["kind"], "building": b["id"], "name": b["name"], "pos": list(b["pos"])})


def hourly(state, rules, events):
    """Once an hour: in the evening, whoever has no ambition (and has rested from the last) is offered some; an offer
    nobody took up is let go; a goal that has been reached is told; an ambition that can no longer be is let go; at
    dawn the orchards bear."""
    lv, t = part(state, rules), state["tick"]
    if not lv:
        return
    rule, now = lv["ambitions"], E.clock(state, rules)
    wants = state.setdefault("wants", {})
    for bid in sorted(wants):
        if bid not in state["bots"] or t - wants[bid]["t"] > rule.get("wait", 600):
            del wants[bid]
    for bot in E.grown(state, rules):
        amb = bot.get("ambition")
        if amb:
            r = rule["kinds"][amb["kind"]]
            if r.get("work"):
                if amb.get("work") and amb["work"] not in state["buildings"]:
                    amb["work"] = None                 # (its site is gone: a place is chosen again)
                continue
            if amb["kind"] == "mend" and amb.get("for") not in state["bots"]:
                bot["ambition"], bot["ambition_rest"] = None, t + rules["day"]      # (the other has gone: nothing left to mend)
                continue
            if progress(state, rules, bot)[0] >= 1.0:
                _fulfilled(state, rules, bot, events)
            continue
    if now["hour"] == rule.get("hour", 19) and t >= rule.get("from_day", 2) * rules["day"]:      # a few each evening, whoever has waited longest first
        ready = [b for b in E.grown(state, rules) if not b.get("ambition") and b.get("ambition_rest", 0) <= t and b["id"] not in wants]
        ready.sort(key=lambda b: (b.get("ambition_rest", 0), E._noise(state["seed"], 8411, int(b["id"][1:]) * 31 + t // rules["day"]), b["id"]))
        for bot in ready[:rule.get("evening", 2)]:
            kinds = offers(state, rules, bot)
            if kinds:
                wants[bot["id"]] = {"t": t, "kinds": kinds}
    if now["hour"] == 6 and now["season"] != "winter":      # the orchards bear, from their second week on
        for b in sorted(state["buildings"].values(), key=lambda b: b["id"]):
            fruit = (rules["buildings"].get(b["kind"]) or {}).get("fruit")
            if fruit and b["done"] and t - b.get("touched", b.get("since", 0)) >= fruit["days"] * rules["day"]:
                goods = b.setdefault("goods", {})
                if goods.get("food", 0) < fruit["most"]:
                    goods["food"] = min(fruit["most"], goods.get("food", 0) + fruit["food"])
                    state["nodes_v"] = state.get("nodes_v", 0) + 1


def explored(state, rules, bot):
    """It has come back from a walk to look around: one that took it far out counts toward an ambition to walk to every
    corner of the land."""
    amb, lv = bot.get("ambition") or {}, part(state, rules)
    if lv and amb.get("kind") == "explore":
        cx, cy = state["center"]
        if abs(bot["pos"][0] - cx) + abs(bot["pos"][1] - cy) >= lv["ambitions"]["kinds"]["explore"].get("far", 14):
            amb["n"] = amb.get("n", 0) + 1


# -- what there is to do --------------------------------------------------------------------------------------------------
def free_time(state, rules, bot) -> bool:
    """Is this a moment for something other than work: a day of rest, the evening, after dark (and it is neither
    hungry nor worn out)?"""
    lv = part(state, rules)
    rule = lv["leisure"]
    hour = E.clock(state, rules)["hour"]
    return (bot["hunger"] < rule.get("hungry", 60) and bot["energy"] > rule.get("tired", 25)
            and (bool(E.no_work(state, rules)) or hour >= rule.get("from_hour", 17) or hour < rule.get("until_hour", 6)))


def _ok_now(state, rules, r) -> bool:
    now, sky = E.clock(state, rules), E.weather(state, rules)
    if r.get("seasons") and now["season"] not in r["seasons"]:
        return False
    if now["season"] in (r.get("not") or ()):
        return False
    if r.get("hours") and not r["hours"][0] <= now["hour"] < r["hours"][1]:
        return False
    if r.get("night") and not (now["night"] and sky.get("sky") == "clear"):
        return False
    if not r.get("night") and now["night"] and r.get("where") not in ("work", "home"):
        return False
    return sky.get("sky") not in ("storm", "blizzard") or r.get("where") in ("home",)


def options(state, rules, bot, dist) -> list:
    """What this one can do toward its ambition (begin a work, where), take from an orchard, and do in free time."""
    lv, t, out = part(state, rules), state["tick"], []
    if not lv:
        return out
    w, p = state["size"][0], botlib.pro(bot)
    amb = bot.get("ambition")
    if amb and botlib.stage(bot, t, rules) != "child":
        r = lv["ambitions"]["kinds"][amb["kind"]]
        work = r.get("work")
        if work and not state["buildings"].get(amb.get("work") or ""):
            cost = E.cost_of(state, rules, work)
            takes = " and ".join(f"{n} {r_}" for r_, n in sorted(cost.items()))
            if any(E._have(state, bot, r_) > 0 for r_ in cost) or not cost:
                for pl in E._places(state, rules, work, by=bot):
                    text = f"begin what {p['he']} has set {p['his']} heart on, to {amb['text']}: mark out {p['his']} {NAMES[work]} {pl['why']} (it takes {takes})"
                    out.append({"id": f"build:{work}@{pl['pos'][0]},{pl['pos'][1]}", "text": text, "group": "ambition", "short": f"{p['his']} {NAMES[work]} {pl['why']}",
                                "brief": f"mark out the place for {p['his']} {NAMES[work]}", "spot": pl["pos"], "lean": pl["lean"]})
    for b in sorted(state["buildings"].values(), key=lambda b: b["id"]):     # an orchard bears: whoever has room takes fruit from it
        fruit = (rules["buildings"].get(b["kind"]) or {}).get("fruit")
        if fruit and b["done"] and (b.get("goods") or {}).get("food", 0) > 0 and E.room(rules, bot, "food") > 0:
            d = dist[b["pos"][1] * w + b["pos"][0]]
            spot = E._beside(state, rules, dist, b["pos"]) if d < 0 else b["pos"]
            if d >= 0 or spot:
                text = f"pick fruit at {b.get('name') or 'the orchard'} ({max(d, 1)} steps away; there is fruit for {b['goods']['food']} meals on its trees)"
                out.append({"id": f"pick:{b['id']}", "text": text, "group": "food", "short": f"pick fruit at {b.get('name') or 'the orchard'}", "brief": text, "spot": list(b["pos"])})
    if botlib.stage(bot, t, rules) != "child" and free_time(state, rules, bot):
        out += _leisure(state, rules, bot, dist)
    return out


def _spot(state, rules, bot, dist, where):
    """Where an activity of free time is done, the nearest such place: [x, y] or None (and for "visit", the work too)."""
    w = state["size"][0]
    near = lambda tiles: E._nearest(state, dist, tiles)
    if where == "shore":
        return near(sorted([x, y] for x, y in E.shore(state, rules) if not E.building_at(state, x, y)))[0]
    if where == "meadow":
        x0, y0 = bot["pos"]
        rows, ch = state["rows"], rules["terrain"]["meadow"]["char"]
        tiles = [[x, y] for y in range(max(0, y0 - 10), min(state["size"][1], y0 + 11)) for x in range(max(0, x0 - 10), min(w, x0 + 11))
                 if rows[y][x] == ch and not E.building_at(state, x, y) and f"{x},{y}" not in state["nodes"] and 3 <= dist[y * w + x] <= 14]
        return near(tiles)[0]
    if where == "home":
        home = state["buildings"].get(bot.get("home") or "")
        return E._beside(state, rules, dist, home["pos"]) if home and home["done"] else E._beside(state, rules, dist, E.hearth(state))
    if where == "children":
        kids = [o for o in state["bots"].values() if botlib.stage(o, state["tick"], rules) == "child" and dist[o["pos"][1] * w + o["pos"][0]] >= 0]
        if not kids:
            return None
        kid = min(kids, key=lambda o: (dist[o["pos"][1] * w + o["pos"][0]], o["id"]))
        return E._beside(state, rules, dist, kid["pos"])
    return None


def _leisure(state, rules, bot, dist) -> list:
    rule, out, w = part(state, rules)["leisure"], [], state["size"][0]
    for kind in sorted(rule["kinds"]):
        r = rule["kinds"][kind]
        if kind == "visit" or not _ok_now(state, rules, r):
            continue
        if r.get("wood") and E._have(state, bot, "wood") < r["wood"] and bot["pack"].get("wood", 0) < r["wood"]:
            continue
        spot = _spot(state, rules, bot, dist, r["where"])
        if not spot:
            continue
        out.append({"id": f"leisure:{kind}", "text": r["text"], "group": "leisure", "short": r["text"], "brief": r["text"], "spot": spot, "lean": dict(r.get("likes") or {})})
    if _ok_now(state, rules, rule["kinds"]["visit"]):      # an evening at somebody's work: a bench, a garden, a hut, a cairn, the lookout, the tavern
        works = [b for b in state["buildings"].values() if b["done"] and own_work(rules, b["kind"]) and b["kind"] != "orchard" and dist[b["pos"][1] * w + b["pos"][0]] >= 0]
        for b in sorted(works, key=lambda b: (dist[b["pos"][1] * w + b["pos"][0]], b["id"]))[:2]:
            spot = E._beside(state, rules, dist, b["pos"])
            if spot:
                text = rule["kinds"]["visit"]["text"].replace("{work}", b.get("name") or f"the {b['kind']}")
                out.append({"id": f"leisure:visit:{b['id']}", "text": text, "group": "leisure", "short": text, "brief": text, "spot": spot,
                            "lean": dict((rule["kinds"]["visit"].get("likes") or {}), **({"sociable": 0.6} if b["kind"] == "tavern" else {"curious": 0.3} if b["kind"] == "lookout" else {}))})
    return out


def start(state, rules, bot, task, opt, prev) -> None:
    """A task of free time, or to take fruit: to its place, and there for a while."""
    spot = list(opt["spot"])
    if task["kind"] == "pick":
        task.update(path=E._way(state, prev, spot), spot=spot, left=8)
        return
    rule = part(state, rules)["leisure"]
    task.update(path=E._way(state, prev, spot), spot=spot, left=rule.get("time", 45))


def finish(state, rules, bot, task, done, events, rng) -> bool:
    """A task of free time or of taking fruit has run its course: what came of it. True while it goes on (still on its
    way)."""
    t = state["tick"]
    spot = task.get("spot")
    if spot and bot["pos"] != spot:
        if E._go_on(state, rules, bot, spot):
            task["left"] = 3
            return True
        if task["kind"] == "pick" and abs(bot["pos"][0] - spot[0]) + abs(bot["pos"][1] - spot[1]) <= 1:
            pass                           # (beside the orchard is near enough)
        else:
            done["missed"] = True
            return False
    if task["kind"] == "pick":
        b = state["buildings"].get(task["arg"])
        n = min(3, (b or {}).get("goods", {}).get("food", 0), E.room(rules, bot, "food")) if b else 0
        if n > 0:
            b["goods"]["food"] -= n
            bot["pack"]["food"] = bot["pack"].get("food", 0) + n
            done["got"] = n
            state["nodes_v"] = state.get("nodes_v", 0) + 1
        return False
    kind, _, wid = task["arg"].partition(":")
    rule = part(state, rules)["leisure"]
    w = state["size"][0]
    near = [o for o in (state["bots"][k] for k in sorted(state["bots"])) if o is not bot and abs(o["pos"][0] - bot["pos"][0]) + abs(o["pos"][1] - bot["pos"][1]) <= 3]
    together = [o for o in near if o["task"] and o["task"]["kind"] == "leisure"]
    for o in together:                     # time spent side by side brings the two a little closer
        for a, c in ((bot, o), (o, bot)):
            bond = a["bonds"].setdefault(c["id"], {"k": 0.0, "l": 0.0})
            bond["k"] = round(min(1.0, bond["k"] + 0.02), 3)
            bond["l"] = round(min(1.0, bond["l"] + rule.get("closer", 0.02)), 3)
    if together:
        done["with"] = [o["id"] for o in together]
        E._count(state, rules, bot, "laughs")
    what = {"fish": "an hour of fishing for fun", "swim": "a swim", "skate": "sliding about on the ice", "play": "playing with the children",
            "whittle": "an hour of whittling", "sing": "singing by the water", "flowers": "picking flowers", "stars": "the stars"}.get(kind, "")
    if kind == "fish" and rng.random() < 0.3 and E.room(rules, bot, "food") > 0:
        bot["pack"]["food"] = bot["pack"].get("food", 0) + 1
        done["got"] = 1
    elif kind == "whittle" and bot["pack"].get("wood", 0) > 0:
        bot["pack"]["wood"] -= 1
        bot["pack"] = {r: n for r, n in bot["pack"].items() if n > 0}
        bot.setdefault("skill", {})["build"] = bot.get("skill", {}).get("build", 0) + 1
    elif kind == "sing":
        for o in near:
            E._feel(o, "delighted", t, 120, f"{bot['name']}'s singing")
    elif kind == "play":
        for o in near:
            if botlib.stage(o, t, rules) == "child":
                for a, c in ((bot, o), (o, bot)):
                    bond = a["bonds"].setdefault(c["id"], {"k": 0.0, "l": 0.0})
                    bond["l"] = round(min(1.0, bond["l"] + 0.03), 3)
    elif kind == "visit":
        b = state["buildings"].get(wid)
        if b and b["kind"] == "cairn" and b.get("for"):
            E._feel(bot, "comforted", t, 360, (state["gone"].get(b["for"]) or {}).get("name", "someone"))
            what = ""
        elif b and b["kind"] == "lookout" and E.since(rules, "marks", t):      # from up there one sees far: the land within sight is looked at, and a pack in the hills is seen
            sight = rule.get("sight", 12)
            n, seen = rules["marks"]["block"], state.setdefault("seen", {})
            for bx, by, _ in E._blocks(state, rules):
                if f"{bx},{by}" not in seen and max(abs(bx * n + n // 2 - b["pos"][0]), abs(by * n + n // 2 - b["pos"][1])) <= sight:
                    seen[f"{bx},{by}"] = t
                    done["new"] = True
            E._look(state, rules, bot, events, far=sight, how="crag")
            due = state.get("wolves_due") or {}
            if due.get("come") and not due.get("seen") and E.wolf_weather(state, rules) and due.get("day") == E.clock(state, rules)["day"]:
                due["seen"] = bot["id"]
                E._feel(bot, "afraid", t, 180)
                events.append({"t": t, "k": "sighted", "bot": bot["id"], "mark": "", "building": b["id"], "from": b.get("name") or "the lookout", "pos": list(b["pos"])})
            what = f"the view from {b.get('name') or 'the lookout'}"
        elif b:
            what = f"an evening at {b.get('name') or 'the ' + b['kind']}"
    if kind == "stars":
        E._feel(bot, "amazed", t, 240, "the stars")
    elif what:
        E._feel(bot, "merry", t, 240, what)
    bot["energy"] = max(0.0, bot["energy"] - 1.0)
    return False
