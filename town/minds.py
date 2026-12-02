"""Minds: who decides what a bot does next. A mind only ever picks one of engine.options().

OnTiiny asks the Tiiny's decision model. It reads who the bot is, how it feels and what the town is like (situation),
and gives odds for each kind of thing the bot could do; the bot's temperament decides how boldly it draws from them.
A second question settles which one when a kind has several (whom to visit, what to build). The model writes no
text and takes about half a second. What was measured about it, and why the questions are worded as they are, is in
docs/DEVICE_NOTES.md.

Scripted is the stand-in for building and balancing the world, and for running without a Tiiny: it weighs each
option by the bot's needs and nature, with a little chance.
"""

from __future__ import annotations

import collections
import json
import os
import threading
import time

from . import bots as botlib
from . import engine
from .tiiny import Unavailable


def weigh(state, rules, bot, opt) -> float:
    """How much a bot is drawn to an option, from its needs and its nature. Used by Scripted, and later as the hint a
    model's own odds are compared with."""
    kind, _, arg = opt["id"].partition(":")
    tr = bot["traits"]
    food = bot["pack"].get("food", 0)
    night = engine.clock(state, rules)["night"]
    sky = engine.weather(state, rules)
    rough = sky["sky"] == "storm" or (sky["cold"] and bool(bot["home"]))      # weather to be indoors in, for whoever has a door to close
    if rough and kind in ("gather", "help", "farm", "build", "explore", "talk", "idle", "wall", "pave", "improve", "move", "herd", "shear", "outing") and bot["hunger"] < 65:
        return 0
    if engine.wolves_about(state):         # a pack is about: indoors, unless hunger drives it out; and someone to the tower
        if kind == "watch":            # someone has to: the careful sooner than the others
            return 100 + 100 * tr["careful"]
        if kind == "rest":
            return 150
        if kind not in ("eat", "take") and bot["hunger"] < 80:
            return 0
    if kind == "eat":
        return bot["hunger"] * 1.2 if bot["hunger"] > 45 else 0
    if kind == "gather" and arg in engine.MATERIALS:       # reeds, clay, ore: fetched while something waits for them (the world offers it only then)
        waits = _waits(state, rules, arg)
        return (46 if waits else 34) + 12 * tr["hardworking"] - (25 if night else 0) - 3 * bot["pack"].get(arg, 0)
    if kind == "make":             # a tool for its own hands first; then what the town is short of; a garment sooner when it is cold
        what, _, rest = arg.partition(":")
        cold = engine.clock(state, rules)["season"] in ("autumn", "winter") or sky["cold"]
        if what in (rules.get("tools") or {}):
            return 58 + 12 * tr["hardworking"] - (30 if night else 0)
        if what in (rules.get("clothes") or {}):
            return (30 + 35 * tr["generous"] if rest else 40) + (28 if cold else 0) - (30 if night else 0)
        return 46 + 10 * tr["hardworking"] - (30 if night else 0)
    if kind == "gather":
        if arg == "food":
            stock = sum(b.get("goods", {}).get("food", 0) for b in state["buildings"].values()) / max(1, len(state["bots"]))
            return max(0.0, 75 - 14 * food - 4 * stock) + bot["hunger"] * 0.3 + 15 * tr["careful"]
        waits = _waits(state, rules, arg)
        short = waits or any(_wanted(state, rules).get(k, 0) > 5 and bot["pack"].get(arg, 0) < 4 for k, r in rules["buildings"].items() if arg in r["cost"])
        return (45 if waits else 30 if short else 8) + 14 * tr["hardworking"] - (25 if night else 0) - 3 * bot["pack"].get(arg, 0)
    if kind == "take":
        return bot["hunger"] * 0.9 if food == 0 else 0
    if kind == "store":
        return 20 + 5 * sum(bot["pack"].values()) + 20 * tr["generous"]
    if kind == "rest":
        return (100 - bot["energy"]) * (1.5 if night else 0.7) + (35 if night else 0) + (60 if rough else 0)
    if kind == "talk":
        return (100 - bot["social"]) * (0.3 + 0.6 * tr["sociable"]) - (20 if night else 0)
    if kind == "give":
        return 15 + 45 * tr["generous"]
    if kind == "raise":
        return 55
    if kind == "help":             # (its own house a little before the town's works: nobody else will see to it)
        site = state["buildings"].get(arg) or {}
        return 40 + 35 * tr["hardworking"] - (30 if night else 0) + (12 if bot["id"] in (site.get("owners") or ()) else 0)
    if kind == "farm":
        return 50 + 20 * tr["careful"]
    if kind == "build" and arg == "house":       # a home of its own: sooner for whoever has no bed at all, and once the town's own needs are seen to
        return (50 if not bot["home"] else 34) + 12 * tr["careful"] - (30 if night else 0) - (14 if max(_wanted(state, rules).values()) >= 50 else 0)
    if kind == "build":
        want = _wanted(state, rules).get(arg, 0)
        return 0 if want <= 5 else want + 15 * tr["hardworking"] - (30 if night else 0)
    if kind == "improve":          # its house a step finer, when the materials are there
        return 40 + 12 * tr["careful"] - (30 if night else 0)
    if kind == "move":
        return 62 - (30 if night else 0)
    if kind in ("herd", "shear"):  # sheep for the pen, wool for cloth
        return (44 if kind == "herd" else 48) + 14 * tr["hardworking"] - (30 if night else 0)
    if kind == "wall":             # the town's long work: when little else presses
        return 36 + 30 * tr["hardworking"] - (30 if night else 0)
    if kind == "explore" and opt.get("spot"):      # where nobody has looked around yet: the curious go, early rather than late, fed and rested
        late = engine.clock(state, rules)["minute"] > 15 * 60
        return 0 if night or bot["hunger"] > 50 or bot["energy"] < 40 else 9 + 30 * tr["curious"] - (14 if late else 0)
    if kind == "explore":
        return 6 + 22 * tr["curious"] - (20 if night else 0)
    if kind == "outing":            # a place the town knows of: a bath for whoever is cold or worn, the tree for the quiet, the crag on a winter's afternoon, honey like other food
        place = ((state.get("marks") or {}).get(arg) or {}).get("kind")
        if night:
            return 0
        if place == "spring":
            return (70 if (bot.get("feel") or [""])[0] in ("freezing", "soaked") else 12) + (100 - bot["energy"]) * 0.25
        if place == "greattree":
            return 9 + 14 * (1 - tr["sociable"]) + 8 * tr["curious"]
        if place == "crag":
            return 18 + 50 * tr["careful"] if engine.wolf_weather(state, rules) else 7 + 14 * tr["curious"]
        if place == "beetree":
            stock = sum(b.get("goods", {}).get("food", 0) for b in state["buildings"].values()) / max(1, len(state["bots"]))
            return max(0.0, 62 - 14 * food - 4 * stock) + bot["hunger"] * 0.3
        return 0
    if kind == "watch":            # (no pack is about yet, but one was seen coming: someone stands ready at the tower)
        return 60 + 80 * tr["careful"]
    if kind == "idle":
        return 12
    if kind == "pave":             # when nothing presses: the town's ways, stone by stone
        return 22 + 16 * tr["hardworking"] - (30 if night else 0)
    if kind == "attend":           # when the bell rings most go; a loner less gladly, and whoever is hungry or worn out sees to that first
        what = (state.get("assembly") or {}).get("kind")
        if what == "feast":        # (at a feast there is something to eat)
            return 0 if bot["energy"] <= 12 else 100 + 40 * tr["sociable"]
        if what == "funeral":
            return 0 if bot["hunger"] >= 80 or bot["energy"] <= 12 else 110
        return 0 if bot["hunger"] >= 65 or bot["energy"] <= 20 else 85 + 40 * tr["sociable"]
    return 0


def _waits(state, rules, res) -> bool:
    """Is something that is being built waiting for this material right now (a site, a house being raised, a part of the wall)?"""
    return any(res in engine.lacking(b) for b in state["buildings"].values()) or any(p["need"].get(res, 0) > 0 and p.get("begun") for _, p in engine._wall_open(state, rules))


def _wanted(state, rules) -> dict:
    """How much the town lacks each kind of building, as the stand-in minds see it: homes first, then a store, fields
    for every third mouth, and one of each of the rest."""
    bots = state["bots"]
    have = {k: sum(1 for b in state["buildings"].values() if b["kind"] == k) for k in engine.BUILDABLE}
    done = {b["kind"] for b in state["buildings"].values() if b["done"]}
    have["workshop"] = have["workshop"] if "workshop" in done else 0          # (what is made at a workplace waits until that workplace stands)
    have["kiln"] = have.get("kiln", 0)
    beds = have["shelter"] * rules["buildings"]["shelter"]["beds"]
    lodgers = sum(1 for b in bots.values() if not (b["home"] and (state["buildings"].get(b["home"]) or {}).get("kind") == "house"))      # whoever has no house of its own to sleep in
    return {"shelter": 70 if beds < lodgers else 30 if beds < lodgers + 2 else 0,      # a roof for everyone first; then a bed to spare, or no child can be born
            "store": 60 if not have["store"] else 0,
            "field": 50 if have["field"] * 3 < len(bots) else 0, "workshop": 35 if not have["workshop"] else 0,
            "meeting_place": 34 if not have["meeting_place"] else 0, "well": 20 if not have["well"] else 0,      # (a place to gather before the workplaces)
            # the workplaces, once the town stands: a weaver for clothes, a kiln for bricks, and with bricks a smithy
            "weaver": 32 if not have.get("weaver") and have["workshop"] else 0, "kiln": 28 if not have.get("kiln") and have["workshop"] else 0,
            "smithy": 30 if not have.get("smithy") and have.get("kiln") else 0,
            # out on the land, once it is a town: where fish stand, in the forest, in the rock
            "jetty": 27 if not have.get("jetty") else 0, "lodge": 26 if not have.get("lodge") else 0, "quarry": 25 if not have.get("quarry") else 0,
            "monument": 12 if not have["monument"] and len(bots) >= 12 else 0, "pen": (24 if have.get("pen") else 31) if have.get("weaver") else 0,       # (another one is on offer only once every pen is full)
            # and outward: a bridge where the land has a place for one, a wall once it is a town
            "bridge": 30, "wall": 28}


def dog_named(state, rules) -> list:
    """Where nobody writes a name for it: a dog that has taken to someone is given one of the usual names, a while
    after it stayed. Returns the command for it ([] at any other moment)."""
    out = []
    for q in engine._beasts(state, "dog") if engine.since(rules, "dog", state["tick"]) else ():
        if q.get("owner") in state["bots"] and not q.get("name") and state["tick"] - q.get("since", 0) == rules["dog"]["name_after"]:
            out.append({"bot": q["owner"], "name": botlib.DOGS[(state["seed"] + int(q["owner"][1:])) % len(botlib.DOGS)], "dog": q["id"]})
    return out


class Scripted:
    """Chooses by weigh() plus chance, with its own random numbers. Asks nobody and answers at once."""

    def __init__(self, seed: int = 1):
        self.rng = engine.Rng(seed * 7919 + 13)

    def pending(self, state, rules) -> list:
        out = []
        meet = state.get("assembly")
        if meet and meet["open"] and meet.get("stranger") and state["tick"] - meet["open"] >= ADMIT_AFTER:      # a stranger asks to stay: those who stand there answer by who they are
            yes, no = engine.welcome(state, rules, [k for k in sorted(state["bots"]) if engine.attending(state, state["bots"][k])])
            out.append({"admit": meet["stranger"], "yes": yes, "no": no})
        out += dog_named(state, rules)
        if meet and meet["open"] and meet.get("stranger"):
            pass
        elif meet and meet["open"] and state["tick"] - meet["open"] == ADMIT_AFTER:      # on some evenings one of them proposes a custom that counts, and the others answer by who they are
            custom = engine.propose(state, rules)
            if custom:
                out.append(custom)
        mine = engine.led(state)                     # whoever watches the town chooses for this one
        for bid in sorted(state["bots"]):
            bot = state["bots"][bid]
            if not engine.free(bot) or bid == mine:
                continue
            opts = engine.options(state, rules, bid)
            if not opts:
                continue
            scored = sorted(((w + self.rng.random() * 18, o["id"]) for w, o in ((weigh(state, rules, bot, o), o) for o in opts) if w > 0), reverse=True)
            if not scored:
                scored = [(0, "idle")]
            cmd = {"bot": bid, "intent": scored[0][1]}
            if cmd["intent"].startswith("raise:"):
                other = state["bots"][cmd["intent"].split(":")[1]]
                cmd["consent"] = other["task"] is None or other["task"]["kind"] not in ("rest", "raise")
            out.append(cmd)
        return out


# -- what a model reads ------------------------------------------------------------------------------------------------
def _list(items, last="and") -> str:
    items = list(items)
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {last} {items[-1]}"


def _count(n, word) -> str:
    return f"a {word}" if n == 1 else f"{n} {word}s"


def when(state, rules) -> str:
    """The moment in words: the day, the season and what it means, the time of day."""
    now = engine.clock(state, rules)
    h = now["hour"]
    part = ("deep in the night" if h < 5 or h >= 23 else "early in the morning" if h < 8 else "in the morning" if h < 12 else "around noon" if h < 14
            else "in the afternoon" if h < 18 else "in the evening" if h < 22 else "late in the evening")
    text = f"Day {now['day'] + 1}, {now['season']}, {h:02d}:{now['minute'] % 60:02d}, {part}."
    if now["season"] == "winter":
        text += " It is winter: nothing grows, and the town lives on what it has stored."
    elif now["season"] == "autumn":
        left = rules["season_days"] - now["day"] % rules["season_days"]
        text += f" Winter comes in {_count(left, 'day')[2:] if left == 1 else str(left) + ' days'}; then nothing grows."
    quiet = engine.no_work(state, rules)       # what the town has agreed on about work, when it bears on this moment
    if quiet == "rest":
        text += " Today is the town's day of rest: by its custom nobody builds, fetches wood or stone, or makes things today."
    elif quiet == "dark":
        text += " By the town's custom all work is laid down when it gets dark."
    return text + sky_words(state, rules)


def sky_words(state, rules) -> str:
    """The weather in a sentence or two, with what it means; "" on a fair day."""
    sky = engine.weather(state, rules)
    winter = engine.clock(state, rules)["season"] == "winter"
    said = {"rain": " It is raining.", "snow": " Snow is falling.", "fog": " Fog lies over the land.",
            "storm": " A snowstorm is raging: nobody can fish, and work on unfinished buildings is being undone." if winter
                     else " A storm is raging: nobody can fish, and work on unfinished buildings is being undone."}.get(sky["sky"], "")
    if sky["cold"]:
        said += " It is bitterly cold: whoever has no roof overhead loses strength."
    return said


def town_facts(state, rules) -> str:
    """What the town has, in a sentence or two."""
    n = len(state["bots"])
    done, sites = {}, []
    for b in sorted(state["buildings"].values(), key=lambda b: b["id"]):
        if b["done"]:
            done[b["kind"]] = done.get(b["kind"], 0) + 1
        job = engine.job_of(b)
        if not job:
            continue
        what = f"a {b['kind'].replace('_', ' ')}" + (" that is being raised" if b["done"] else "")
        if engine.lacking(b):
            sites.append(f"{what} (still needs {_list(f'{n} {r}' for r, n in sorted(engine.lacking(b).items()))})")
        else:
            sites.append(f"{what} ({int(100 * job['progress'] / engine.work_of(rules, b))}% done)")
    parts = []
    beds = done.get("shelter", 0) * rules["buildings"]["shelter"]["beds"]
    parts.append(f"{_count(done['shelter'], 'shelter')} with {beds} beds" if beds else "no shelter, so everyone sleeps outside")
    goods = {}
    for b in state["buildings"].values():
        for r, v in (b.get("goods") or {}).items():
            goods[r] = goods.get(r, 0) + v
    if done.get("store"):
        yard = [f"{goods[r]} {r}" for r in ("wood", "stone", "reeds", "clay", "ore", "wool", "cloth", "bricks", "iron") if goods.get(r)]
        parts.append(f"{_count(done['store'], 'store')} holding {goods.get('food', 0)} food" + (f" (and {_list(yard)} in its yard)" if yard else ""))
    else:
        parts.append("no store")
    parts.append(_count(done["field"], "field") if done.get("field") else "no field")
    parts += [f"a {k.replace('_', ' ')}" for k in ("workshop", "weaver", "kiln", "smithy", "well", "meeting_place", "monument") if done.get(k)]
    if done.get("house"):
        parts.append(_count(done["house"], "house") + " that " + ("belongs to its builder" if done["house"] == 1 else "belong to their builders"))
    if done.get("bridge"):
        parts.append(_count(done["bridge"], "bridge") + " across the water")
    if done.get("pen"):
        flock = sum(1 for q in engine._beasts(state, "sheep") if q.get("pen"))
        wild = sum(1 for q in engine._beasts(state, "sheep") if not q.get("pen"))
        parts.append(f"a pen with {flock} sheep" if flock else "a pen that stands empty" + (f" ({wild} wild sheep graze on the far meadows)" if wild else ""))
    wall = state.get("wall")
    if wall:
        stand = sum(1 for q in wall["parts"] if q["done"])
        parts.append("a closed wall round it, with gates and towers" if wall.get("closed") else f"a wall round it that is being built ({stand} of its {len(wall['parts'])} parts stand)")
    text = f"The {engine.age_name(state, rules)} of {n} has {_list(parts)}."
    if sites:
        text += f" Being built: {_list(sites)}."
    return text


def dwelling(state, rules, bot) -> str:
    """Where a bot sleeps, in a sentence: a bed in a shelter, a house of its own (and what kind), its parents' house, or nowhere."""
    p = botlib.pro(bot)
    home = state["buildings"].get(bot["home"]) if bot["home"] else None
    if not home:
        return f"{p['He']} has no bed."
    if home["kind"] != "house":
        return f"{p['He']} has a bed in a shelter."
    levels = (rules.get("houses") or {}).get("levels") or [{}]
    kind = levels[min(home.get("level", 1), len(levels)) - 1].get("name", "a house")
    names = [state["bots"][o]["name"] for o in home.get("owners") or () if o in state["bots"] and o != bot["id"]]
    if bot["id"] in (home.get("owners") or ()):
        return f"{p['He']} has a house of {p['his']} own" + (f", together with {names[0]}" if names else "") + f": {kind}."
    return f"{p['He']} lives in {_list(names)}'s house." if names else f"{p['He']} lives in a house."


def owns(state, rules, bot) -> str:
    """What a bot has made its own, and what it is known for: its tools, its clothes, its trade. "" for one with nothing of the kind."""
    p, bits = botlib.pro(bot), []
    tools = [f"{'an' if tier[0] in 'aeiou' else 'a'} {tier} {kind}" for kind, (tier, _) in sorted((bot.get("tools") or {}).items())]
    if tools:
        bits.append(f"{p['He']} has {_list(tools)}.")
    wear = sorted(bot.get("wear") or {})
    if wear:
        bits.append(f"{p['He']} wears {_list(('a ' + w) for w in wear)}.")
    trade = [rules["skills"]["trades"][w] for w, who in sorted(engine.trades(state, rules).items()) if who == bot["id"]]
    if trade:
        bits.append(f"{p['He']} is the town's {_list(trade)}.")
    if bot.get("pair") in state["bots"]:
        bits.append(f"{p['He']} and {state['bots'][bot['pair']]['name']} are a pair.")
    dog = engine.dog_of(state, bot) if engine.since(rules, "dog", state["tick"]) else None
    if dog:                        # a dog that came with the trader and has taken to this one
        bits.append(f"{p['He']} has a dog" + (f", {dog['name']}," if dog.get("name") else "") + f" that follows {p['him']} everywhere.")
    if bot.get("came_true") is not None:
        bits.append(f"What {p['he']} longed for all {p['his']} life has come true: {botlib.dream(bot)}.")
    return (" " + " ".join(bits)) if bits else ""


def body(bot) -> str:
    """How the bot feels, in words. Only what presses is said: the decision model weighs words far better than numbers."""
    bits, p = [], botlib.pro(bot)
    none = "" if bot["pack"].get("food", 0) else f" and has nothing to eat with {p['him']}"
    if bot["hunger"] >= 85:
        bits.append(f"is starving: {p['his']} stomach hurts and {p['he']} can think of little else than food")
    elif bot["hunger"] >= 65:
        bits.append("is very hungry" + none)
    elif bot["hunger"] >= 45:
        bits.append("is getting hungry" + none)
    if bot["energy"] <= 12:
        bits.append(f"is so tired that {p['he']} can hardly stand")
    elif bot["energy"] <= 30:
        bits.append("is tired and longs for sleep")
    if bot["social"] <= 20:
        bits.append("feels lonely")
    if bot["health"] < 50:
        bits.append("is weak from having gone hungry too long")
    feels = botlib.feeling(bot)
    if not bits:
        return f"{bot['name']} feels fine: fed, rested and not lonely." + (f" {p['He']} {feels}." if feels else "")
    if feels:
        bits.append(feels)
    return f"{bot['name']} {bits[0]}." + "".join(f" {p['He']} {b}." for b in bits[1:])


def land_facts(state, rules, full=True) -> str:
    """What the town knows of the land round it: how much of it anyone has looked around in, and the places found so
    far. Without `full` only how many: whoever is asked to choose reads each place among its choices, with what it
    is good for, whenever it is good for something. (Listed here as well, five places made every choice of a grown
    town 250 characters longer, and the decision model takes about a fifth of a millisecond for each.)"""
    if not engine.since(rules, "marks", state["tick"]) or not state.get("marks"):
        return ""
    seen, parts = engine.looked(state, rules)
    share = "all" if seen >= parts else "most" if seen * 4 >= parts * 3 else "about half" if seen * 5 >= parts * 2 else "about a third" if seen * 4 >= parts else "only a small part"
    text = f" Of the land round the town, {share} has been looked at so far."
    places = engine.found_places(state)
    if places and not full:
        return text + (" Out there the town knows of one place." if len(places) == 1 else f" Out there the town knows of {len(places)} places.")
    if places:
        where = lambda m: (lambda way: f"to the {way}" if way else "close by")(engine.compass(state["center"], m["pos"]))
        text += " Out there the town knows of " + _list(f"{engine.mark_name(rules, m, a=not m.get('name'))} {where(m)}" for m in places) + "."
    return text


def customs_told(state, rules, full=False) -> str:
    """The town's customs as a model reads them. The ones of someone's own making are words the town lives by: they
    work only by being read, so every model reads them. The ones that count do what they say whether anyone reads
    them or not (and when one bears on the moment, the moment says so: see when()); only a model that writes reads
    those too, in the words of whoever proposed them."""
    kept = [c["text"] for c in engine.kept_customs(state, rules)] if full else []
    return " ".join(kept + state["customs"][-5:])


def custom_told(e, who: str = "", mine: bool = False) -> str:
    """What became of a proposal at the assembly, as a clause without its full stop (`e`: the custom event). `who`:
    the proposer's name; `mine`: as the proposer itself remembers it. A custom given up is told as that."""
    text, kept = e.get("text", ""), e.get("kept")
    if e.get("drop"):
        was = str(e.get("was", "")).rstrip(".!")
        if mine:
            return f"I proposed that the town give up its custom “{was}”, " + ("and it did" if kept else "and the town kept it")
        return f"{who} proposed that the town give up its custom “{was}”, " + ("and the town gave it up" if kept else "and the town kept it")
    if mine:
        return f"The town took up the custom I proposed: “{text}”" if kept else f"I proposed a custom, “{text}”, and the town said no"
    return f"The town took up a custom that {who} proposed: “{text}”" if kept else f"{who} proposed a custom, “{text}”, and the town said no"


def could_use(state, rules) -> str:
    """What the town could still build, and from what: so that a plan can be about something real."""
    have = {}
    for b in state["buildings"].values():
        have[b["kind"]] = have.get(b["kind"], 0) + 1
    parts = []
    for kind in engine._lacks(state, rules):
        cost, left = engine.cost_of(state, rules, kind), 1 if kind == "bridge" else engine._most(state, rules, kind) - have.get(kind, 0)
        what = f"a {kind.replace('_', ' ')}" if left == 1 else f"{left} more {kind.replace('_', ' ')}s" if have.get(kind) else f"{kind.replace('_', ' ')}s"
        if kind == "bridge":
            site = engine._bridge_site(state, rules)
            what = "a bridge to land beyond the water" if site["to"] == "island" else "a bridge that saves a long way round the water"
        parts.append(f"{what} ({_list(f'{n} {r}' for r, n in cost.items())}{' each' if left > 1 else ''})")
    rule = engine.since(rules, "wall", state["tick"])
    if rule and not state.get("wall") and rule.get("age", 0) <= engine.age(state, rules):
        parts.append("a wall round it, with gates and towers (stone, and bricks for the towers)")
    text = f"The town could still use: {_list(parts)}." if parts else "The town has every building it can use for now."
    nxt = engine._next_age(state, rules)
    if nxt:                        # what stands between it and the next age: something a plan can be about
        short = ([f"{nxt['people'][1]} inhabitants (it has {nxt['people'][0]})"] if nxt["people"][0] < nxt["people"][1] else []) \
            + ([f"{nxt['stands'][1]} things built (it has {nxt['stands'][0]})"] if nxt["stands"][0] < nxt["stands"][1] else []) \
            + [("a closed wall round it" if k == "wall" else f"a {k.replace('_', ' ')}") for k in nxt["lacks"]]
        if short:
            text += f" To be {nxt['a']} it still needs {_list(short)}."
    return text


def situation(state, rules, bid, lately: str = "", full: bool = False, planning: bool = False) -> str:
    """What a model reads about a bot before it chooses: who it is, the moment, the town, what it has and has done,
    what it has in mind, and last, because it weighs most, how it feels. `full` adds what a model that writes needs
    and one that only chooses doesn't: who else lives there (or it makes names up) and what the town could build.
    `planning` tells what it has in mind as a thing of before: asked for a new plan, a model otherwise copies the old."""
    bot = state["bots"][bid]
    name = bot["name"]
    now = engine.clock(state, rules)
    stage = botlib.stage(bot, state["tick"], rules)
    names = engine.names(state)
    p = botlib.pro(bot)
    who = f"{p['He']} is {'an' if stage[0] in 'ae' else 'a'} {stage}"
    if stage == "child" and bot["parents"]:
        who += f", the child of {_list(names.get(p, 'someone') for p in bot['parents'])}"
    pack = _list(f"{n} {r}" for r, n in sorted(bot["pack"].items())) if bot["pack"] else "nothing"
    friends = [names[o] for o, b in sorted(bot["bonds"].items(), key=lambda kv: (-kv[1]["l"], kv[0])) if o in state["bots"] and b["l"] > 0.4][:3]
    lines = [f"{name} is one of {len(state['bots'])} small creatures living in a town of their own, between forest and water.",
             botlib.describe(bot, full and not planning), who + ".", when(state, rules), town_facts(state, rules) + land_facts(state, rules, full),
             f"{name} carries {pack}. " + dwelling(state, rules, bot) + owns(state, rules, bot),
             f"{p['His']} friends: {_list(friends)}." if friends else f"{p['He']} has no close friends yet."]
    if full:
        known = sorted(state["bots"], key=lambda o: (-bot["bonds"].get(o, {}).get("k", 0), o))
        lines.insert(5, could_use(state, rules))
        lines.append("The others in the town: " + _list(botlib.called(state["bots"][o]) for o in known if o != bid)[:500] + ".")
    customs = customs_told(state, rules, full)
    if customs:
        lines.append("The town's customs: " + customs)
    if lately:
        lines.append(f"Lately {name} {lately}.")
    if bot["goal"]:
        lines.append(f"Until now {name} had this in mind: “{bot['goal']}” That was then." if planning else f"What {name} has in mind: {bot['goal']}")
    meet = state.get("assembly")
    if meet and bid not in meet.get("far", ()):       # the bell has rung: that is known to everyone who was near enough to hear it
        where = "at the meeting place" if meet["site"] else "in the middle of the town"
        if meet.get("kind") == "feast":
            lines.append(f"The bell has rung: today is {meet['name']}, and the whole town comes together {where} to eat, sing and be merry" + (". It has begun." if meet["open"] else ", the others are on their way there."))
        elif meet.get("kind") == "funeral":
            who = _list(meet.get("names") or ["someone"])
            lines.append(f"The bell tolls: {who} died in the night and {'are' if len(meet.get('names') or []) > 1 else 'is'} laid to rest at the graveyard this morning." +
                         (f" {name} knew {'them' if len(meet.get('names') or []) > 1 else who}." if bid in meet.get("invited", ()) else ""))
        else:
            lines.append(f"The bell has rung: the town's assembly {where} " + ("has begun." if meet["open"] else "is about to begin, and the others are on their way there."))
    howl = wolves_words(state, rules)
    if howl:
        lines.append(howl)
    seen = engine.warned(state, rules)
    if seen:                       # a pack was seen from the crag: the town knows what the night will bring
        towers = any(q["kind"] == "tower" and q["done"] for q in (state.get("wall") or {}).get("parts", ()))
        lines.append(f"From the crag {names.get(seen, 'someone')} saw a pack of wolves in the hills today: they will come at nightfall. " +
                     ("Whoever keeps watch at a tower then turns them back." if towers else "Whoever is alone outdoors tonight is in danger."))
    for _, g in sorted((state.get("guests") or {}).items()):
        if g["here"] and not g.get("leaving"):
            lines.append(f"A trader, {g['name']}, is in the town today and knows what goes on elsewhere." if g["guest"] == "trader" else
                         f"A stranger, {g['name']}, has come to the town and waits by the fire to ask at the assembly whether {botlib.pro(g)['he']} may stay.")
    if bot.get("vision"):          # a dream someone sent: it is with the dreamer for a day, and stands before whatever it plans
        lines.append(f"Last night {name} had a dream that is still with {p['him']}: “{bot['vision'][0]}”")
    if bot.get("came") is not None:
        lines.insert(3, f"{name} came to the town as a stranger on day {bot['came'] // rules['day'] + 1}, and was taken in." + (" " + engine.past_of(state, rules, bot) if bot.get("past") else ""))
    lines.append(body(bot))
    if now["night"]:               # (whom the howling has woken is not told to sleep: what to do about the wolves is its own choice)
        if now.get("moon") in (0, 4):
            lines.append("The moon is full tonight." if now["moon"] == 4 else "There is no moon tonight.")
        lines.append("It is dark." if howl and "has woken" in howl else "It is dark, and at night the creatures of the town sleep.")
    return " ".join(lines)


def wolves_words(state, rules) -> str:
    """What everyone knows while a pack is about: the danger and what keeps it off, what the wolves are after, and
    whether anyone keeps watch. "" on a night without wolves."""
    pack = engine._beasts(state, "wolf")
    if not pack:
        return ""
    hungry = [q for q in pack if not q["full"]]
    if not hungry:
        return "Wolves were about tonight; they are slinking off again."
    wall = state.get("wall") or {}
    box = wall["box"] if wall.get("closed") else None
    out = lambda p: not (box and box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3])
    after = (["the sheep"] if any(out(q["pos"]) for q in engine._beasts(state, "sheep")) else []) + \
            (["the food in the store"] if any(s["goods"].get("food", 0) > 0 and out(s["pos"]) for s in engine._stores(state)) else [])
    text = (f"The howling of wolves has woken the town: {len(hungry)} of them are about tonight. Whoever is alone outdoors is in danger; a roof, company, the fire and a closed wall keep them off.")
    watcher = next((state["bots"][k] for k in sorted(state["bots"]) if state["bots"][k]["task"] and state["bots"][k]["task"]["kind"] == "watch"), None)
    towers = any(q["kind"] == "tower" and q["done"] for q in wall.get("parts", ()))
    if watcher:
        text += f" {watcher['name']} keeps watch at the tower, and wolves turn back from a town that is watched."
    elif after:
        text += f" They are after {_list(after)}" + (": only someone keeping watch at the tower would turn them back." if towers else ".")
    return text


def room_for(state, rules, g) -> str:
    """What the town has for a stranger who asks to stay, in a sentence: a bed, and how much food."""
    bed = any(b["kind"] == "shelter" and b["done"] and engine._free_bed(state, rules, b["id"]) for b in state["buildings"].values())
    food = sum(s["goods"].get("food", 0) for s in engine._stores(state)) / max(1, len(state["bots"]))
    him = botlib.pro(g)["him"]
    custom = (" By the town's custom whoever comes as a stranger and asks to stay is welcome." if engine.law(state, rules, "welcome") else
              " By the town's custom it stays as small as it is: a stranger is given a meal and good wishes, and walks on." if engine.law(state, rules, "sendon") else "")
    return (f"The town has a bed free for {him}" if bed else f"The town has no bed free for {him}") + \
        (", and its store is full." if food >= 6 else ", and enough food in its store." if food >= 2 else (", but" if bed else ", and") + " hardly any food in its store.") + custom


LATELY = ["done", "meet", "built", "brought", "declined", "site", "dispersed", "made", "gave", "broke", "raised", "moved", "wall", "dream", "pair", "catch",
          "herded", "sheared", "bitten", "fled", "joined", "titled", "dog"]


def made(arg: str) -> str:
    """What is being made, in words, from a make task's argument: "axe:stone" → "a stone axe", "scarf:b7" → "a scarf", "cloth" → "cloth"."""
    what, _, rest = str(arg).partition(":")
    if rest in ("stone", "iron"):
        return f"{'an' if rest[0] in 'aeiou' else 'a'} {rest} {what}"
    return what if what in ("cloth", "bricks", "iron") else f"a {what}"      # the events lately() makes words of


def now(state, bid) -> str:
    """What a bot has just set out to do, in words for a model that writes what goes through its mind: "walking over
    to Sena", "off to cut wood", "lying down to sleep"."""
    bot = state["bots"][bid]
    task, p = bot["task"], botlib.pro(bot)
    if not task:
        return f"standing about, making up {p['his']} mind"
    kind, arg, way = task["kind"], task["arg"], bool(task["path"])
    who = (engine.anyone(state, arg) or {}).get("name", "a neighbour")
    site = state["buildings"].get(arg)
    what = site["kind"].replace("_", " ") if site else str(arg).replace("_", " ") if kind == "found" else "building"
    if kind == "make":
        site = state["buildings"].get(task.get("at"))
        what = site["kind"].replace("_", " ") if site else "workshop"
    if kind == "gather":
        return {"food": "off to find food" if way else "gathering food", "wood": "off to cut wood" if way else "cutting wood",
                "stone": "off to break stone" if way else "breaking stone", "reeds": "off to cut reeds" if way else "cutting reeds",
                "clay": "off to dig clay" if way else "digging clay", "ore": "off to the rocks for ore" if way else "breaking ore out of the rock"}.get(arg, "gathering")
    if kind == "help":
        return f"on {p['his']} way to the {what} that is being built" if way else f"at work on the {what}"
    return {"eat": "sitting down to eat", "rest": "going home to sleep" if way else "lying down to sleep",
            "attend": f"on {p['his']} way to the town's assembly" if way else "standing among the others at the town's assembly",
            "pave": "off to pave a stretch of the trail" if way else "laying stones on the trail",
            "wall": f"on {p['his']} way to the town wall" if way else "at work on the town wall",
            "herd": "off to herd the wild sheep home" if task.get("out") else "driving the sheep home to the pen", "shear": "off to the pen" if way else "shearing the sheep",
            "watch": "off to the tower, to keep watch" if way else "keeping watch at the tower", "flee": "running for home: wolves",
            "move": "moving into a house that stood empty",
            "make": f"on {p['his']} way to the {what}" if way else f"at work in the {what}, making {made(task['arg'])}",
            "talk": f"walking over to {who} for a talk", "give": f"bringing some of {p['his']} food to {who}, who is hungry",
            "raise": f"raising a child with {who}", "found": "off to mark out the town's wall" if arg == "wall" else f"off to mark out the place for a {what}",
            "farm": f"on {p['his']} way to the fields" if way else "working in the fields", "store": f"carrying what {p['he']} has gathered to the store",
            "take": "fetching food from the store", "explore": "walking off to look around where nobody has looked yet" if task.get("spot") else "walking off to look around",
            "outing": visiting(state, task, p), "idle": "taking it easy for a while"}.get(kind, "busy")


def visiting(state, task, p) -> str:
    """What someone is doing who is on the way to one of the land's places, or there."""
    kind = ((state.get("marks") or {}).get(task["arg"]) or {}).get("kind")
    way = bool(task["path"])
    return {"spring": f"on {p['his']} way out to the hot spring" if way else "bathing in the hot spring", "greattree": f"on {p['his']} way out to the giant tree" if way else "sitting under the giant tree",
            "crag": f"on {p['his']} way up to the crag" if way else "looking out over the land from the crag"}.get(kind, "out on the land")


def rules_wall(kind) -> str:
    return {"wall": "a stretch", "gate": "a gate", "tower": "a tower"}.get(kind, "a part")


def lately_of(record, state, rules, bid, most=5) -> str:
    """lately() for a bot's last half day, from the record."""
    t = state["tick"]
    return lately(record.events(t - rules["day"] // 2, t, kinds=LATELY, bot=bid, limit=14), state, bid, most)


def lately(events, state, bid, most=5) -> str:
    """A bot's last doings as a few words, oldest first: "cut wood (3 times), talked with Sena, worked on the shelter"."""
    names = engine.names(state)
    out = []
    for e in events:
        k, text = e["k"], ""
        if k == "done" and e.get("bot") == bid:
            what, arg = e["what"], e.get("arg", "")
            if what == "gather" and e.get("got"):
                text = {"food": "gathered food", "wood": "cut wood", "stone": "broke stone", "reeds": "cut reeds", "clay": "dug clay", "ore": "broke ore out of the rock"}.get(e.get("res"), "gathered")
                if e.get("planted"):
                    text = "felled a tree and planted a young one in its place"
            elif what == "explore":
                text = "looked around and found something to eat" if e.get("got") else "looked around where nobody had looked before" if e.get("new") else "looked around"
            elif what == "outing" and not e.get("missed"):
                text = {"spring": "bathed in the hot spring", "greattree": "sat a while under the giant tree", "crag": "looked out over the land from the crag"}.get(e.get("place"), "")
            elif what == "help" and not e.get("lacks"):
                b = state["buildings"].get(arg)
                text = f"worked on the {b['kind'].replace('_', ' ') if b else 'building'}"
            elif what == "talk" and e.get("missed"):
                text = f"looked for {names.get(arg, 'someone')} in vain"
            elif what == "pave" and e.get("got"):
                text = "paved a stretch of the trail"
            elif what == "wall" and not e.get("lacks") and not e.get("missed"):
                text = "worked on the town wall"
            else:
                text = {"eat": "ate", "rest": "slept", "store": "brought goods to the store", "take": "fetched food from the store", "farm": "worked in the fields",
                        "explore": "looked around", "raise": "raised a child", "watch": "kept watch at the tower"}.get(what, "")
        elif k == "meet":
            other = names.get(e["b"] if e["a"] == bid else e["a"], "someone") + ({"trader": ", the trader", "stranger": ", the stranger"}.get(e.get("guest"), "") if e["a"] == bid else "")
            text = (f"gave food to {other}" if e["a"] == bid else f"was given food by {other}") if e.get("gift") else f"talked with {other}"
        elif k == "brought" and e.get("bot") == bid:
            text = f"brought {' and '.join(sorted(e['res']))} to the {'town wall' if e['kind'] == 'wall' else e['kind'].replace('_', ' ') + ' that is being built'}"
        elif k == "raised" and (e.get("bot") == bid or bid in e.get("owners", ())):
            text = f"raised {botlib.pro(state['bots'][bid])['his'] if bid in state['bots'] else 'the'} house by a step" if bid in e.get("owners", ()) else "helped raise a house"
        elif k == "moved" and bid in e.get("owners", ()):
            text = "moved into a house that stood empty"
        elif k == "wall" and e.get("bot") == bid:
            text = "marked out a wall round the town" if e.get("what") == "planned" else "closed the town's wall" if e.get("closed") else f"finished {rules_wall(e.get('kind'))} of the town wall"
        elif k == "built" and e.get("bot") == bid:
            text = f"finished the {e['kind'].replace('_', ' ')}"
        elif k == "site" and e.get("bot") == bid:
            text = f"marked out the place for a {e['kind'].replace('_', ' ')}"
        elif k == "made" and e.get("bot") == bid:
            text = f"made {made(e['what'] + (':' + e['tier'] if e.get('tier') else ''))}" + (f" for {names.get(e['for'], 'someone')}" if e.get("for") else "")
        elif k == "gave":
            text = f"gave {names.get(e['to'], 'someone')} the {e['what']}" if e.get("bot") == bid else f"was given a {e['what']} by {names.get(e['bot'], 'someone')}" if e.get("to") == bid else ""
        elif k == "broke" and e.get("bot") == bid:
            text = f"broke {botlib.pro(state['bots'][bid])['his'] if bid in state['bots'] else 'the'} {e['tier']} {e['tool']}"
        elif k == "dispersed" and e.get("opened") and e.get("kind") == "feast":
            text = f"was at {e.get('name') or 'the feast'}" if bid in e.get("there", ()) else f"stayed away from {e.get('name') or 'the feast'}" if bid in e.get("away", ()) else ""
        elif k == "dispersed" and e.get("opened") and e.get("kind") == "funeral":
            text = "stood at the grave" if bid in e.get("there", ()) else ""
        elif k == "dispersed" and e.get("opened"):
            text = "was at the town's assembly" if bid in e.get("there", ()) else "stayed away from the town's assembly" if bid in e.get("away", ()) else ""
        elif k == "herded" and e.get("bot") == bid:
            text = f"herded {e['n']} wild sheep home to the pen"
        elif k == "sheared" and e.get("bot") == bid:
            text = "sheared the sheep"
        elif k == "bitten" and e.get("bot") == bid:
            text = "was bitten by a wolf in the night"
        elif k == "fled" and e.get("bot") == bid:
            text = "ran home from the wolves"
        elif k == "joined" and e.get("bot") == bid:
            text = "asked the assembly to stay, and was taken in"
        elif k == "titled" and e.get("bot") == bid:
            text = f"was given a byname by the town: {e['title']}"
        elif k == "dog" and e.get("bot") == bid and e.get("what") == "stays":
            text = "was taken to by the dog that came with the trader"
        elif k == "dream" and e.get("bot") == bid:
            text = "saw the dream of a lifetime come true"
        elif k == "pair" and bid in (e.get("bot"), e.get("other")):
            text = f"became a pair with {names.get(e['other'] if e['bot'] == bid else e['bot'], 'someone')}"
        elif k == "catch" and e.get("bot") == bid:
            text = f"caught the biggest fish anyone has seen ({e['size']} cm)"
        elif k == "declined":
            text = f"asked {names.get(e['by'], 'someone')} to raise a child and was turned down" if e.get("bot") == bid else f"turned down {names.get(e['bot'], 'someone')}, who asked to raise a child"
        if not text:
            continue
        if out and out[-1][0] == text:
            out[-1][1] += 1
        else:
            out.append([text, 1])
    return ", ".join(t if n == 1 else f"{t} ({'twice' if n == 2 else str(n) + ' times'})" for t, n in out[-most:])


# -- the minds on the Tiiny ----------------------------------------------------------------------------------------
ADMIT = "{g}, a stranger, has come to the town and asks at the assembly whether {g_he} may stay and live here.{past} {room} Does {name} want {g_him} to stay?"
ADMIT_AFTER = 8      # ticks after an assembly has opened at which a town that writes no words answers a stranger
# Customs that count (the world's catalogue): which of those on offer tonight someone proposes, and whether another agrees.
# Whoever is asked reads what the custom would change, not only the words for it: a vote is on what will be different.
WHICH_CUSTOM = "At tonight's assembly {name} may propose a custom to the town. What does {he} propose? {He} follows {his} nature and what {he} cares about."
OWN_CUSTOM = "something else: a custom of {his} own making"
VOTE_LAW = "{p}, who is {rel} to {name}, proposes a custom for the whole town: “{text}” It would mean this: {does} Does {name} agree?"
# One the town keeps, put to the vote again: asked like the first time, whether to keep it. (Asked on a Tiiny "Does … agree
# to give it up?", none of nine said yes to any of three customs, 0.04 to 0.21 on average: the model holds on to what is.)
VOTE_AGAIN = ("One of the town's customs is put to the vote again at tonight's assembly: “{was}” ({does}) {p}, who is {rel} to {name}, wants the town to give it up. "
              "Does {name} want the town to keep this custom?")


def vote_words(pick, p: str, rel: str, name: str, text: str) -> str:
    """The question to someone who votes on a custom of the catalogue (`pick`: one of engine.offers()). For one that
    is put to the vote again the question is whether to keep it: see for_it()."""
    if pick.get("drop"):
        return VOTE_AGAIN.format(p=p, rel=rel, name=name, was=pick["was"], does=pick["does"])
    return VOTE_LAW.format(p=p, rel=rel, name=name, text=text, does=pick["does"])


def for_it(pick, yes: float) -> float:
    """The odds that a voter is for the proposal, from the odds of its "yes" to vote_words(): whoever wants to keep a
    custom that is put to the vote again is against the proposal to give it up."""
    return 1.0 - yes if pick and pick.get("drop") else yes
# To raise a child. The choice says why now: as "raise a child together with …" it got odds of 0.017 at the median for the 24 times someone in a town of
# twenty could have chosen it, and never the 0.04 from which a choice is drawn at all (three births in 87 days); with these words 0.041, 13 of 24 from 0.04
# up. And whoever is asked reads who asks and that there is room: yes with odds of 0.62 at the median, against 0.49 (KnowLine-4B-Gen5.5, 2026-12-01).
CONSENT = "{a}, who is {rel} to {b}, asks {b} to raise a child together now. The town has a bed and food for one more. Does {b} say yes?"
QUESTION = "What does {name} do next? A pressing need of {his} body comes first; otherwise {he} follows {his} nature and what {he} has in mind."
GROUP = {   # a kind of thing to do, as the first question names it; {} takes the choices of that kind
    "eat": "{}", "food": "get food: {}", "wood": "{}", "stone": "{}", "store": "{}", "sleep": "{}",
    "company": "spend time with someone nearby: {}", "give": "give two of {his} food to someone hungry: {}", "family": "raise a child together with {}, whom {he} is close to: the town has a bed and food for one more",
    "work": "{}", "field": "work in the fields: {}", "build": "start a new building for the town: {}", "explore": "{}", "idle": "{}",
    "attend": "go to {}",
    "home": "{}", "watch": "{}",
    "material": "fetch material for making things: {}", "make": "make something: {}",
    "place": "go out to a place the town knows of: {}",
}
WHICH = {   # the second question, when a kind has several choices
    "food": "{name} wants food. Where does {he} get it?", "company": "{name} wants company. Whom does {he} go to?",
    "give": "{name} wants to give food away. To whom?", "family": "{name} wants to raise a child. With whom?",
    "work": "{name} wants to work for the town. On what?", "field": "{name} wants to work in the fields. What does {he} do?",
    "build": "{name} wants to start a new building for the town. Which one?",
    "material": "{name} wants to fetch material. Which?", "make": "{name} wants to make something. What?",
    "home": "{name} wants to do something for a home of {his} own. What?",
    "place": "{name} wants to go out to a place the town knows of. Which, and what for?",
}


def kinds(opts: list) -> dict:
    """The options sorted into kinds: {kind: [options]}, choices that read the same counted once."""
    out = {}
    for o in opts:
        group = out.setdefault(o["group"], [])
        if not any(x.get("short", x["text"]) == o.get("short", o["text"]) for x in group):
            group.append(o)
    return out


def kind_text(group: str, members: list, bot=None) -> str:
    """A kind of thing to do with its choices, as the first question names it; `bot`: whose choice it is (for "his", "her")."""
    return GROUP[group].format(_list([m.get("brief") or m["text"] for m in members], "or"), **botlib.pro(bot or {}))


def boldness(bot) -> float:
    """How freely a bot draws from the odds: a careful one nearly always takes the likeliest, one that takes chances
    follows the odds as they are."""
    return max(0.3, min(1.1, 0.45 + 0.5 * (1 - bot["traits"]["careful"]) + 0.2 * (bot["traits"]["curious"] - 0.5)))


def draw(odds: dict, bold: float, rng):
    """One of the keys, by its odds sharpened or flattened by `bold` (1: as they are). What the model thinks very
    unlikely is left out."""
    live = {k: v for k, v in odds.items() if v > 0}
    if not live:
        return None
    top = max(live.values())
    weights = {k: (v / top) ** (1 / bold) for k, v in live.items() if v >= 0.04 or v == top}
    x = rng.random() * sum(weights.values())
    for k in sorted(weights):
        x -= weights[k]
        if x <= 0:
            return k
    return max(weights, key=weights.get)


def _top(odds: dict, n=6) -> dict:
    return {k: round(v, 2) for k, v in sorted(odds.items(), key=lambda kv: -kv[1])[:n] if v >= 0.005}


class OnTiiny:
    """Every choice is the decision model's. `sched` is a scheduler.Scheduler: it says when the Tiiny may be used.
    `thoughts` (society.Thoughts) adds what the chat model writes: plans, talk, reflections; without it the bots
    choose from moment to moment."""

    GIVE_UP = 3      # after this many answers without odds for one bot, it does nothing for a while and the town goes on
    AT_ONCE = 2      # choices that are being made beside the world at the same time: two requests on their way to the Tiiny are answered the sooner (scheduler.AT_ONCE)
    PATIENCE = 10.0  # seconds: whoever has waited this long for its choice, the world waits with (see `pending`)
    beside = True    # choices can be made beside the world (whoever turns the world may give `pending` a moment `until`)

    def __init__(self, sched, seed=None, thoughts=None):
        self.sched, self.thoughts = sched, thoughts
        self.rng = engine.Rng(seed if seed is not None else int.from_bytes(os.urandom(8), "big"))
        self.record = self.town = None
        self._tick, self._made, self._words, self._failed = None, {}, [], {}
        self._proposed = None      # the assembly at which a town that only chooses was last asked for a custom
        # choices that are being made beside the world: who was asked ({bid: {"at", "cmd"?}}), who is still to be asked, and what went wrong
        self._cv, self._asked, self._queue, self._error, self._workers, self._stop = threading.Condition(), {}, collections.deque(), None, [], False
        self._dice = threading.Lock()         # (two choices are made at a time: each draws its numbers in turn)
        self._waited = collections.deque(maxlen=240)      # how long the latest choices took from being asked for to being there: (when, seconds)

    def attach(self, town):
        self.town, self.record = town, town.record

    def _lately(self, state, rules, bid) -> str:
        return lately_of(self.record, state, rules, bid) if self.record else ""

    def _shuffled(self, items: list) -> list:
        items = list(items)
        with self._dice:
            for i in range(len(items) - 1, 0, -1):      # the order a model reads options in sways it a little: mix it
                j = self.rng.randint(0, i)
                items[i], items[j] = items[j], items[i]
        return items

    def _draw(self, odds: dict, bold: float):
        with self._dice:
            return draw(odds, bold, self.rng)

    def _ask(self, text, question, criteria: dict, purpose="choice", bot="") -> dict:
        odds = self.sched.decide(text, {"q": {"type": "choice", "instructions": question, "criteria": criteria}}, purpose=purpose, bot=bot)["q"]
        if not odds:
            raise Unavailable("The decision model answered without odds.", "error")
        return odds

    def choose(self, state, rules, bid) -> dict:
        """Ask the model what this bot does next; returns the command."""
        bot = state["bots"][bid]
        groups = kinds(engine.options(state, rules, bid))
        text = situation(state, rules, bid, self._lately(state, rules, bid))
        name, bold = bot["name"], boldness(bot)
        odds = self._ask(text, QUESTION.format(name=name, **botlib.pro(bot)), {g: kind_text(g, groups[g], bot) for g in self._shuffled(groups)}, "choice", bid)
        group = self._draw(odds, bold)
        seen = {"kind": _top(odds)}
        members = groups[group]
        intent = members[0]["id"]
        if len(members) > 1:
            which = self._ask(text, WHICH[group].format(name=name, **botlib.pro(bot)), {m["id"]: m.get("short") or m["text"] for m in self._shuffled(members)}, "which", bid)
            intent = self._draw(which, bold)
            seen["which"] = _top(which)
        cmd = {"bot": bid, "intent": intent, "odds": seen, "model": self.sched.model("decision").split("/")[-1]}
        if intent.startswith("raise:"):
            other = intent.split(":")[1]
            oname = state["bots"][other]["name"]
            yes = self.sched.decide(situation(state, rules, other, self._lately(state, rules, other)),
                                    {"q": {"type": "noul", "instructions": CONSENT.format(a=name, b=oname, rel=engine.knows(state["bots"][other], bid))}},
                                    purpose="consent", bot=other)["q"].get("yes")
            if yes is None:
                raise Unavailable("The decision model answered without odds.", "error")
            with self._dice:
                cmd["consent"] = self.rng.random() < yes
            seen["yes"] = round(yes, 2)
            if cmd["consent"] and self.thoughts:      # the parents choose the name
                taken = {b["name"] for b in state["bots"].values()} | {g["name"] for g in state["gone"].values()}
                child = self.thoughts.child_name(name, oname, taken)
                if child:
                    cmd["child"] = child
        return cmd

    def pending(self, state, rules, until=None) -> list:
        """Commands for every bot that has nothing to do. Raises Unavailable when the Tiiny can't be asked now; what
        was already answered for this tick is kept, so asking again goes on where it stopped.

        `until` (a moment of time.monotonic()): the world does not wait for a choice beyond it. A choice takes the
        decision model half a second to a second, and when the bell rings ten are due in the same minute: a world
        that waits for each of them stands still for seconds, and at four times the usual speed it lurches at every
        single one. So with `until` the choices are made beside the world, one after the other as before, each on a
        copy of the moment it was asked in; whatever is answered by `until` is carried out in this minute, the rest
        in the minutes in which it arrives, and whoever is still choosing stands and thinks meanwhile. An answer
        for someone who has been given something else to do in between (a talk, a flight) is dropped, and one that
        no longer fits is refused by the world like any other: both are asked anew. Whoever has waited PATIENCE
        seconds makes the world wait after all: a Tiiny that is slow slows the town, it does not leave it idle.
        Without `until` (tests, a town run without its page) every choice is waited for, as it always was."""
        tick = state["tick"]
        if tick != self._tick:
            self._tick, self._made, self._words = tick, {}, []
        if self.thoughts:
            if self.sched.held:
                self.sched.ready()
            self.thoughts.notice(state, rules, self.town.last_events if self.town else [])
            self._words += self.thoughts.collect(state)
        mine = engine.led(state)                     # whoever watches the town chooses for this one: the model is not asked
        need = [bid for bid in sorted(state["bots"]) if engine.free(state["bots"][bid]) and (tick, bid) not in self._made and bid != mine]
        if need or self.sched.held or self.sched.eager:      # told to let go: the world stands still at once, not at the next choice;
            self.sched.ready()                                # told to go on: its models are loaded at once, too
        if until is not None:
            self._beside(state, rules, need, until)
            need = []
        for bid in need:
            try:
                self._made[(tick, bid)] = self.choose(state, rules, bid)
                self._failed.pop(bid, None)
            except Unavailable as e:
                if e.kind != "error":
                    raise
                self._failed[bid] = self._failed.get(bid, 0) + 1
                if self._failed[bid] < self.GIVE_UP:
                    raise
                self._failed.pop(bid)
                self._made[(tick, bid)] = {"bot": bid, "intent": "idle", "why": "no answer from the decision model"}
        if not self.thoughts and (tick, "dog") not in self._made:       # (and where nobody writes, a dog gets one of the usual names)
            for cmd in dog_named(state, rules):
                self._made[(tick, "dog")] = cmd
        if not self.thoughts and (tick, "") not in self._made:          # a town that only chooses still answers a stranger who asks to stay: each of those who stand there is asked
            asked = self._admit(state, rules) or self._propose(state, rules)
            if asked:
                self._made[(tick, "")] = asked
        return self._words + [self._made[k] for k in sorted(self._made)]

    def _beside(self, state, rules, need, until):
        """Ask whoever needs a choice and has not been asked yet; take the answers that are there by `until`."""
        tick = state["tick"]
        with self._cv:
            for bid in [b for b in self._asked if b not in state["bots"]]:
                del self._asked[bid]                          # (whoever is no more needs no answer)
            new = [bid for bid in need if bid not in self._asked]
        if new:
            moment = json.loads(json.dumps(state))            # the moment they are asked in: the world moves on meanwhile
            with self._cv:
                for bid in new:
                    self._asked[bid] = {"at": time.monotonic()}
                    self._queue.append((bid, moment, rules))
                self._workers = [w for w in self._workers if w.is_alive()]
                if len(self._workers) < self.AT_ONCE:      # (as many as the Tiiny answers the sooner for: scheduler.AT_ONCE)
                    self._stop = False
                    for i in range(len(self._workers), self.AT_ONCE):
                        self._workers.append(threading.Thread(target=self._work, name=f"choices-{i + 1}", daemon=True))
                        self._workers[-1].start()
                self._cv.notify_all()
        with self._cv:
            while True:
                if self._error:                               # the Tiiny could not be asked: said here, where the world can stand still for it
                    e, self._error = self._error, None
                    raise e
                waiting = [a["at"] for a in self._asked.values() if "cmd" not in a]
                now = time.monotonic()
                if not waiting or (now >= until and now - min(waiting) < self.PATIENCE):
                    break
                self._cv.wait(0.05 if now >= until else max(0.002, min(0.05, until - now)))
            now = time.monotonic()
            done = sorted((bid, a["cmd"], now - a["at"]) for bid, a in self._asked.items() if "cmd" in a)
            for bid, _, took in done:
                del self._asked[bid]
                self._waited.append((now, took))
        for bid, cmd, _ in done:
            if engine.free(state["bots"][bid]):               # (still with nothing to do: otherwise it is asked again when it is)
                self._made[(tick, bid)] = cmd

    def _work(self):
        """A worker beside the world (there are AT_ONCE of them): one choice after the other, as the Tiiny answers them."""
        while True:
            with self._cv:
                while not self._queue and not self._stop:
                    self._cv.wait(1.0)
                if self._stop:
                    return
                bid, moment, rules = self._queue.popleft()
                if bid not in self._asked:
                    continue
            cmd = error = None
            try:
                cmd = self.choose(moment, rules, bid)
            except Unavailable as e:
                error = e
            except Exception as e:                            # (anything else that goes wrong in a mind is the world's to hear of, too)
                error = e
            with self._cv:
                if cmd is not None:
                    self._failed.pop(bid, None)
                    if bid in self._asked:
                        self._asked[bid]["cmd"] = cmd
                else:
                    kind = getattr(error, "kind", "")
                    self._failed[bid] = self._failed.get(bid, 0) + 1 if kind == "error" else self._failed.get(bid, 0)
                    if kind == "error" and self._failed[bid] >= self.GIVE_UP:      # no odds for it, three times: it does nothing for a while and the town goes on
                        self._failed.pop(bid)
                        if bid in self._asked:
                            self._asked[bid]["cmd"] = {"bot": bid, "intent": "idle", "why": "no answer from the decision model"}
                    else:
                        self._asked.pop(bid, None)            # asked again at the next turn of the world
                        self._error = error
                self._cv.notify_all()

    def waits(self, span: float = 300.0) -> dict:
        """How long the inhabitants have stood waiting for their choices lately (the last five minutes of the clock):
        {"n": choices, "median", "slow" (nine in ten were there within that), "waiting" (asked and not answered right
        now), "a_minute" (choices answered a minute)}, in seconds. For the page: a town of twenty at four times the
        usual speed asks more of the decision model than a town of ten at the usual one, and that shows as standing."""
        now = time.monotonic()
        with self._cv:
            took = sorted(s for at, s in self._waited if now - at <= span)
            waiting = sum(1 for a in self._asked.values() if "cmd" not in a)
            since = min((at for at, _ in self._waited if now - at <= span), default=now)
        if not took:
            return {"n": 0, "median": 0.0, "slow": 0.0, "waiting": waiting, "a_minute": 0.0}
        return {"n": len(took), "median": round(took[len(took) // 2], 2), "slow": round(took[int(len(took) * 0.9)], 2), "waiting": waiting,
                "a_minute": round(60 * len(took) / max(20.0, now - since), 1)}

    def close(self):
        """The world is closed: nobody is asked any more."""
        with self._cv:
            self._stop = True
            self._queue.clear()
            self._asked.clear()
            self._cv.notify_all()

    def _propose(self, state, rules):
        """A town that only chooses still decides on customs that count: one of those who stand at the assembly is
        asked which of the customs on offer tonight it proposes, and each of the others whether it agrees. (No words
        of their own are written for it: the custom is recorded in the catalogue's plain ones.)"""
        meet = state.get("assembly")
        if not meet or not meet["open"] or meet.get("kind") or meet.get("stranger") or meet.get("dispute") or meet.get("custom") \
                or state["tick"] - meet["open"] < ADMIT_AFTER or self._proposed == meet["t"]:
            return None
        self._proposed = meet["t"]
        here = [b for b in engine.grown(state, rules) if engine.attending(state, b)]
        who = here[self.rng.randint(0, len(here) - 1)] if len(here) >= 2 else None
        on = engine.offers(state, rules, who["id"]) if who else []
        if not on:
            return None
        name, pro = who["name"], botlib.pro(who)
        odds = self._ask(situation(state, rules, who["id"], self._lately(state, rules, who["id"])), WHICH_CUSTOM.format(name=name, **pro),
                         {o["id"]: o["gist"] for o in self._shuffled(on)}, "propose", who["id"])
        pick = next((o for o in on if o["id"] == draw({k: v for k, v in odds.items() if k in {o["id"] for o in on}}, boldness(who), self.rng)), None)
        if not pick:
            return None
        yes, no = [who["id"]], []
        for b in here:
            if b is who:
                continue
            ask = {"q": {"type": "noul", "instructions": vote_words(pick, name, engine.knows(b, who["id"]), b["name"], pick["text"])}}
            p = for_it(pick, self.sched.decide(situation(state, rules, b["id"], self._lately(state, rules, b["id"])), ask, purpose="vote", bot=b["id"])["q"].get("yes", 0.5))
            (yes if self.rng.random() < p else no).append(b["id"])
        return dict({"bot": who["id"], "custom": pick["text"], "yes": yes, "no": no, "model": self.sched.model("decision").split("/")[-1]},
                    **({"drop": pick["drop"]} if pick.get("drop") else {"law": pick["law"]}))

    def _admit(self, state, rules):
        meet = state.get("assembly")
        g = (state.get("guests") or {}).get((meet or {}).get("stranger") or "")
        if not meet or not meet["open"] or not g or state["tick"] - meet["open"] < ADMIT_AFTER:
            return None
        yes, no, p = [], [], botlib.pro(g)
        past, room = engine.past_of(state, rules, g), room_for(state, rules, g)
        for bid in sorted(state["bots"]):
            bot = state["bots"][bid]
            if not engine.attending(state, bot) or botlib.stage(bot, state["tick"], rules) == "child":
                continue
            ask = {"q": {"type": "noul", "instructions": ADMIT.format(g=g["name"], g_he=p["he"], g_him=p["him"], past=" " + past if past else "", room=room, name=bot["name"])}}
            odds = self.sched.decide(situation(state, rules, bid, self._lately(state, rules, bid)), ask, purpose="vote", bot=bid)["q"].get("yes", 0.5)
            (yes if self.rng.random() < odds else no).append(bid)
        return {"admit": g["id"], "yes": yes, "no": no, "model": self.sched.model("decision").split("/")[-1]}
