"""The town's story, made from what was recorded: talks as exchanges, buildings with who laid them out and who helped,
votes with who was for and against, a creature's diary, its life and its deeds. Nothing here changes the world or
asks a model; it only reads the record, so it works for the past as for now.
"""

from __future__ import annotations

from . import bots as botlib
from . import engine

TOLD = ["say", "site", "built", "named", "born", "died", "custom", "abandoned", "chronicle", "storm", "bond", "assembly", "made", "gave", "broke", "skilled", "age", "paved",
        "raised", "moved", "heir", "wall", "dream", "pair", "catch", "feast", "funeral",
        "wolves", "bitten", "raid", "taken", "herded", "lambs", "guest", "trade", "joined", "turned",
        "discovered", "sighted", "titled", "dog", "vision", "led"]     # what the town's story is made of
MARKS = (1, 25, 50, 100, 200, 400)        # how many stretches of paved path are worth telling of
GOODS = ("cloth", "bricks", "iron")       # what is made to make other things of: no story in each piece (the first of them is told)
MEETS = 180       # ticks an assembly lasts at the most (rules: assembly.most), with a little to spare
PINS = ["site", "built", "born", "died", "custom", "abandoned", "age", "wall", "dream", "feast", "wolves", "joined", "discovered", "titled"]      # what gets a mark on the time ribbon
GAP = 30          # ticks of silence after which two who talk again are having another talk
WORDS_AFTER = 40  # ticks within which what a founder says aloud is about the site it has just marked out (society.Thoughts.KEEP)


def left(e) -> str:
    """How a talk left the two, from what the world made of it (a `bond` event): "quarrel", "words" (they parted on
    bad terms), "made up", "aired" (a grievance was had out), "closer", "apart" or ""."""
    return ("quarrel" if e.get("quarrel") else "words" if e.get("words") else "made up" if e.get("made_up") else "aired" if e.get("aired")
            else "closer" if e.get("by", 0) >= 0.03 else "apart" if e.get("by", 0) <= -0.03 else "")


def talks(says: list, bonds=()) -> list:
    """`say` events (oldest first) as exchanges: [{"t", "a", "b", "lines": [{"t", "bot", "text"}], "model", "topic",
    "outcome", "left"}]. A line said to nobody in particular is an exchange of one, with "b" None. `bonds`: the
    `bond` events of the same time: what came of a talk ("outcome"), and how it left the two ("left": "quarrel",
    "words" (they parted on bad terms), "made up", "aired" (a grievance was had out), "closer", "apart" or "")."""
    out, open_ = [], {}
    for e in says:
        to = e.get("to")
        line = {"t": e["t"], "bot": e["bot"], "text": e["text"]}
        if to == "all":                    # called out to everyone, at the assembly (in the town's story it is told with that: see cards)
            out.append({"t": e["t"], "a": e["bot"], "b": None, "lines": [line], "model": e.get("model", ""), "loud": True})
            continue
        if not to:
            out.append({"t": e["t"], "a": e["bot"], "b": None, "lines": [line], "model": e.get("model", "")})
            continue
        key = tuple(sorted((e["bot"], to)))
        talk = open_.get(key)
        if talk and e["t"] - talk["lines"][-1]["t"] <= GAP and not e.get("topic"):
            talk["lines"].append(line)
        else:
            talk = open_[key] = {"t": e["t"], "a": e["bot"], "b": to, "lines": [line], "model": e.get("model", ""), "topic": e.get("topic", ""), "outcome": "", "left": ""}
            out.append(talk)
    for e in bonds:                          # what came of a talk is recorded when its last line has been heard
        pair = {e["bot"], e["other"]}
        talk = next((x for x in reversed(out) if x["b"] and {x["a"], x["b"]} == pair and 0 <= e["t"] - x["lines"][-1]["t"] <= 3 * GAP), None)
        if talk:
            talk["outcome"] = e.get("why", "")
            talk["left"] = left(e)
    return out


def last_days(e: dict, day_len: int) -> str:
    """What the record knows of how someone came to starve, in a sentence or two: when it last ate, what it carried,
    whether there was food it could have walked to. "" for a death of old age, or one from before such things were kept."""
    if not str(e.get("why", "")).startswith("hunger") or "pack" not in e:
        return ""
    bits, w = [], botlib.pro(e)                # (a death from before they were she and he is told as it was: "it")
    if e.get("ate") is not None:
        bits.append(f"{w['He']} had last eaten on day {e['ate'] // day_len + 1}.")
    carried = " and ".join(f"{n} {r}" for r, n in sorted(e["pack"].items()))
    bits.append(f"{w['He']} carried {carried}, and nothing to eat." if carried else f"{w['He']} carried nothing.")
    if "food" in e:
        bits.append(f"There was nothing to eat anywhere {w['he']} could walk to." if not e["food"]
                    else f"Food lay within {w['his']} reach in {e['food']} place{'s' if e['food'] != 1 else ''}, but {w['he']} came too late.")
    if not e.get("home"):
        bits.append(f"{w['He']} had no bed.")
    return " ".join(bits)


def cards(record, start: int, end: int, thoughts: bool = False, upto: int = None) -> list:
    """What happened between two ticks, as cards for the story (oldest first). `thoughts` adds what the inhabitants
    planned and thought in the evening. A talk belongs to where it began, with all its lines: also those said after
    `end`, as long as they were said by `upto` (the moment the viewer is at)."""
    kinds = [k for k in TOLD if k != "say"] + (["plan", "note"] if thoughts else [])
    events = record.events(start, end, kinds=kinds, limit=4000)
    last = end + 3 * GAP if upto is None else min(end + 3 * GAP, max(end, upto))
    says = record.events(max(0, start - 3 * GAP), last, kinds=["say"], limit=4000)
    weighed = record.events(max(0, start - 3 * GAP), last + 3 * GAP, kinds=["bond"], limit=2000)
    names = {e["building"]: e["name"] for e in events if e["k"] == "named" and e.get("building")}
    places = {e["mark"]: e["name"] for e in events if e["k"] == "named" and e.get("mark")}
    helped = {}
    sites = {e["building"] for e in events if e["k"] in ("site", "built")}
    if sites:
        for e in record.events(max(0, start - 10 * 1440), end, kinds=["brought"], limit=4000):
            if e.get("building") in sites:
                who = helped.setdefault(e["building"], [])
                if e["bot"] not in who:
                    who.append(e["bot"])
    out = []
    day_len = record.rules()["day"]
    for talk in talks(says, weighed):
        if start <= talk["t"] <= end and not talk.get("loud"):
            out.append(dict(talk, kind="talk" if talk["b"] else "said"))
    # An assembly is one card: who came and who stayed away, what was proposed and what was called out about it, and the count
    bound = end + MEETS if upto is None else min(end + MEETS, max(end, upto))
    after = record.events(max(0, start - MEETS), bound, kinds=["assembly", "feast", "funeral", "custom", "dispersed", "say", "joined", "turned"], limit=4000) \
        if any(e["k"] in ("assembly", "custom", "feast", "funeral", "joined", "turned") for e in events) else []
    counted = set()
    for e in [e for e in after if e["k"] in ("assembly", "feast", "funeral")]:
        over = next((d for d in after if d["k"] == "dispersed" and d["t"] >= e["t"]), None)
        until = over["t"] if over else e["t"] + MEETS
        custom = next((c for c in after if c["k"] == "custom" and c.get("pos") and e["t"] <= c["t"] <= until), None) if e["k"] == "assembly" else None
        if custom:
            counted.add(custom["t"])
        asked = next((c for c in after if c["k"] in ("joined", "turned") and not c.get("unasked") and e["t"] <= c["t"] <= until), None) if e["k"] == "assembly" else None
        if asked:                          # a stranger asked to stay, and the town answered: told with the assembly it happened at
            counted.add((asked["t"], asked["bot"]))
        if start <= e["t"] <= end:
            card = {"t": e["t"], "kind": e["k"], "pos": e.get("pos"), "site": e.get("site", ""), "there": (over or e)["there"], "away": (over or e)["away"],
                    "lines": [{"t": s["t"], "bot": s["bot"], "text": s["text"]} for s in after if s["k"] == "say" and s.get("to") == "all" and e["t"] <= s["t"] <= until]}
            if e["k"] == "feast":
                card.update(name=e["name"], ate=(over or {}).get("ate", e.get("ate", 0)), peace=e.get("peace") or [])
            elif e["k"] == "funeral":
                card.update(names=e.get("names") or [], dead=e.get("dead") or [])
            else:
                card.update(shown=e.get("shown") or [], dispute=(over or {}).get("dispute") or e.get("dispute"))
                if e.get("stranger"):
                    card["stranger"] = dict(e["stranger"], **({"stays": asked["k"] == "joined", "yes": asked["yes"], "no": asked["no"], "for": asked.get("for", []), "against": asked.get("against", []),
                                                               "model": asked.get("model", "")} if asked else {}))
            if custom:
                card.update(bot=custom["bot"], text=custom["text"], kept=custom["kept"], yes=custom["yes"], no=custom["no"],
                            model=custom.get("model", ""), **{"for": custom.get("for", []), "against": custom.get("against", [])}, **counts(custom))
            out.append(card)
    for e in says:                         # a story told to everyone by the fire in the evening: a card of its own
        if e.get("topic") == "a story by the fire" and start <= e["t"] <= end:
            out.append({"t": e["t"], "kind": "tale", "bot": e["bot"], "text": e["text"], "model": e.get("model", "")})
    for e in events:
        k = e["k"]
        if k in ("say", "named", "bond", "assembly", "feast", "funeral") or (k == "custom" and e["t"] in counted) or (k in ("joined", "turned") and (e["t"], e["bot"]) in counted):
            continue                       # (a quarrel, or a making up, is told with the talk it happened in; a count with its assembly)
        if (k == "wolves" and e.get("what") == "gone") or (k == "guest" and e.get("what") != "came"):
            continue                       # (that the wolves came is told, and that someone arrived: not each going)
        if k == "note" and (e.get("kind") or "").startswith(("opinion", "story", "passing")):
            continue                       # (what someone thinks of another, what went through its mind in passing, and its life as the chronicler tells it, are on its own card)
        if (k == "made" and (e.get("for") or (e["what"] in GOODS and not e.get("first")))) or (k == "skilled" and e.get("level") == "practised"):
            continue                       # (a gift is told when it is handed over; cloth is cloth; and everyone gets practised at something)
        if k == "paved" and not any(e["all"] - e["n"] < m <= e["all"] for m in MARKS):
            continue                       # (the first stretch of paved path, and then every so many)
        if k == "wall" and not wall_told(e):
            continue                       # (the wall when it is marked out, its gates and towers, every fourth part, and the day it is closed)
        card = {"t": e["t"], "kind": k}
        if k == "wolves":
            card.update(what=e["what"], n=e.get("n", 0), bot=e.get("bot"), pos=e.get("pos"))
        elif k in ("bitten", "herded"):
            card.update(bot=e["bot"], n=e.get("n", 0), building=e.get("building"), pos=e.get("pos"))
        elif k in ("raid", "taken", "lambs"):
            card.update(building=e.get("building") or e.get("pen") or "", food=e.get("food", 0), n=e.get("n", 0), pos=e.get("pos"))
        elif k == "guest":
            card.update(bot=e["bot"], name=e["name"], who=e["kind"], sex=e.get("sex", ""), again=bool(e.get("again")), pos=e.get("pos"))
        elif k == "trade":
            card.update(bot=e["bot"], name=e["name"], took=e["took"], gave=e["gave"], building=e.get("building"), pos=e.get("pos"))
        elif k in ("joined", "turned"):
            card.update(bot=e["bot"], name=e["name"], sex=e.get("sex", ""), yes=e["yes"], no=e["no"], unasked=bool(e.get("unasked")), pos=e.get("pos"), **{"for": e.get("for", []), "against": e.get("against", [])})
        if k == "discovered":      # a place out on the land that nobody knew of: who came upon it, where, and what it was named that day
            card.update(bot=e["bot"], mark=e["mark"], what=e["kind"], way=e.get("way", ""), far=e.get("far", 0), how=e.get("how", ""), pos=e.get("pos"), name=places.get(e["mark"], ""))
        elif k == "sighted":
            card.update(bot=e["bot"], mark=e["mark"], pos=e.get("pos"))
        if k == "dream":
            card.update(bot=e["bot"], dream=e["dream"], how=e.get("how", ""), pos=e.get("pos"))
        elif k == "pair":
            card.update(bot=e["bot"], other=e["other"])
        elif k == "catch":
            card.update(bot=e["bot"], size=e["size"], pos=e.get("pos"))
        elif k == "wall":
            card.update(bot=e["bot"], what=e["what"], part=e.get("kind", ""), done=e.get("done", 0), of=e.get("of", e.get("parts", 0)), closed=bool(e.get("closed")),
                        gates=e.get("gates", 0), towers=e.get("towers", 0), pos=e.get("pos"))
        elif k in ("raised", "moved", "heir"):
            card.update(bot=e["bot"], building=e["building"], level=e.get("level", 0), owners=e.get("owners", []), pos=e.get("pos"))
        elif k == "paved":
            card.update(bot=e["bot"], n=e["all"], pos=e.get("pos"))
        elif k == "age":
            card.update(age=e["age"], name=e["name"], people=e.get("people", 0), stands=e.get("stands", 0))
        elif k == "made":
            card.update(bot=e["bot"], what=e["what"], tier=e.get("tier", ""), first=bool(e.get("first")), building=e.get("at"))
        elif k == "gave":
            card.update(bot=e["bot"], to=e["to"], what=e["what"])
        elif k == "broke":
            card.update(bot=e["bot"], what=e["tool"], tier=e["tier"])
        elif k == "skilled":
            card.update(bot=e["bot"], work=e["work"], level=e["level"])
        elif k == "titled":
            card.update(bot=e["bot"], title=e["title"], was=e.get("was", ""), why=e.get("why", ""), pos=e.get("pos"))
        elif k == "dog":
            card.update(bot=e.get("bot", ""), what=e["what"], name=e.get("name", ""), dog=e.get("dog", ""), pos=e.get("pos"))
        elif k == "vision":
            card.update(bot=e["bot"], text=e["text"], pos=e.get("pos"))
        elif k == "led":           # whoever watches the town took this one by the hand, was away for a while, or let go again
            card.update(bot=e["bot"], what=e["what"], since=e.get("since"), pos=e.get("pos"))
        if k == "storm":
            card.update(building=e["building"], what=e["kind"], lost=e["lost"])

        if k in ("site", "built"):
            card.update(bot=e["bot"], building=e["building"], what=e["kind"], pos=e.get("pos"), name=names.get(e["building"], ""),
                        helpers=[h for h in helped.get(e["building"], []) if h != e["bot"]])
            card.update({key: e[key] for key in ("span", "to", "owners") if key in e})      # a bridge: how long, and where to; a house: whose
        elif k == "born":
            card.update(bot=e["bot"], name=e["name"], parents=e["parents"], sex=e.get("sex", ""))
        elif k == "died":
            card.update(bot=e["bot"], name=e["name"], why=e["why"], days=e["days"], last=last_days(e, day_len))
        elif k == "custom":
            card.update(bot=e["bot"], text=e["text"], kept=e["kept"], yes=e["yes"], no=e["no"], **{"for": e.get("for", []), "against": e.get("against", [])}, **counts(e))
        elif k == "abandoned":
            card.update(what=e["kind"])
        elif k == "chronicle":
            card.update(day=e["day"], text=e["text"])
        elif k in ("plan", "note"):
            card.update(bot=e["bot"], text=e["text"])
        if e.get("model"):
            card["model"] = e["model"]
        out.append(card)
    # a founder's own words belong to the site it laid out (they come a little later: they are written, and maybe spoken, first)
    said = [c for c in out if c["kind"] == "said"]
    for c in [c for c in out if c["kind"] == "site"]:
        s = next((s for s in said if s["a"] == c["bot"] and 0 <= s["t"] - c["t"] <= WORDS_AFTER), None)
        if s:
            c.update(said=s["lines"][0]["text"], said_t=s["t"])
            said.remove(s)
            out.remove(s)
    return sorted(out, key=lambda c: c["t"])


def counts(e) -> dict:
    """What a vote on a custom that counts was about, for its card: which one ("law"), what it changes ("does"), its
    colour; or which one was put to the vote again ("drop", "was"); and what ended with it ("ended")."""
    return {k: e[k] for k in ("law", "does", "colour", "drop", "was", "ended") if e.get(k)}


def wall_told(e) -> bool:
    """Is this happening at the town's wall worth telling of? Its marking out, each gate and tower, every fourth part, its closing."""
    return e.get("what") == "planned" or bool(e.get("closed")) or e.get("kind") in ("gate", "tower") or e.get("done", 0) % 4 == 0


def pins(record, first: int, last: int) -> list:
    """The moments worth a mark on the time ribbon: [[tick, kind]]."""
    out = []
    for e in record.events(first, last, kinds=PINS, limit=3000):
        if (e["k"] == "wall" and not (e.get("what") == "planned" or e.get("closed"))) or (e["k"] == "wolves" and e.get("what") != "came"):
            continue
        if e["k"] != "custom" or e.get("kept"):
            out.append([e["t"], e["k"]])
    return out


def diary(record, bid: str, upto: int, days: int, day_len: int) -> list:
    """What a creature planned and what it thought in the evening, newest first: [{"t", "kind", "text", "model"}]."""
    out = []
    for e in record.events(max(0, upto - days * day_len), upto, kinds=["plan", "note"], bot=bid, own=True, limit=400):
        if e["k"] == "note" and (e.get("kind") or "").startswith(("opinion", "story", "passing")):
            continue                       # those have their own places on the card
        out.append({"t": e["t"], "kind": "plan" if e["k"] == "plan" else "evening", "text": e["text"], "model": e.get("model", "")})
    return out[::-1]


def passing(record, bid: str, upto: int, day_len: int, most: int = 20) -> list:
    """What went through a creature's mind in passing, while someone followed it: the latest, newest first."""
    notes = record.events(max(0, upto - 3 * day_len), upto, kinds=["note"], bot=bid, own=True, limit=600)
    return [{"t": e["t"], "text": e["text"], "model": e.get("model", "")} for e in notes if e.get("kind") == "passing"][-most:][::-1]


def thinks(record, bid: str, upto: int) -> dict:
    """What a creature thinks of the others, in its own words: {other: {"t", "text"}}, the latest of each."""
    out = {}
    for e in record.events(0, upto, kinds=["note"], bot=bid, own=True, limit=3000):
        kind = e.get("kind") or ""
        if kind.startswith("opinion:"):
            out[kind.partition(":")[2]] = {"t": e["t"], "text": e["text"]}
    return out


def saga(record, bid: str, upto: int) -> dict:
    """A creature's life so far as the chronicler last told it: {"t", "text", "model"}, or {}."""
    told = [e for e in record.events(0, upto, kinds=["note"], bot=bid, own=True, limit=3000) if e.get("kind") == "story"]
    return {"t": told[-1]["t"], "text": told[-1]["text"], "model": told[-1].get("model", "")} if told else {}


def camps(state) -> dict:
    """Who stands with whom: {"circles": [[ids]] (in each, everyone is the friend of someone else in it, both ways),
    "odds": [{"a", "b", "why", "who"}] (two who can't stand each other, or of whom one, "who", is sore at the other: "why"),
    "alone": [ids]}."""
    bots = state["bots"]
    ids = sorted(bots, key=lambda k: int(k[1:]))
    both = lambda a, b: min(bots[a]["bonds"].get(b, {}).get("l", 0), bots[b]["bonds"].get(a, {}).get("l", 0))
    group = {i: i for i in ids}

    def top(i):
        while group[i] != i:
            i = group[i]
        return i
    odds = []
    for n, a in enumerate(ids):
        for b in ids[n + 1:]:
            why = engine.sore(bots[a], b) or engine.sore(bots[b], a)
            if both(a, b) > 0.4 and not why:
                group[top(b)] = top(a)
            elif why or min(bots[a]["bonds"].get(b, {}).get("l", 0), bots[b]["bonds"].get(a, {}).get("l", 0)) < -0.3:
                odds.append({"a": a, "b": b, "why": why, "who": (a if engine.sore(bots[a], b) else b) if why else ""})
    circles = {}
    for i in ids:
        circles.setdefault(top(i), []).append(i)
    return {"circles": [c for c in circles.values() if len(c) > 1], "odds": odds, "alone": [c[0] for c in circles.values() if len(c) == 1]}


def bot_talks(record, bid: str, upto: int, days: int, day_len: int) -> list:
    """The exchanges a creature took part in, newest first."""
    says = [e for e in record.events(max(0, upto - days * day_len), upto, kinds=["say"], bot=bid, limit=1200) if e["bot"] == bid or e.get("to") == bid]
    weighed = record.events(max(0, upto - days * day_len), upto, kinds=["bond"], bot=bid, limit=600)
    return talks(says, weighed)[::-1][:40]


def life(record, bid: str, upto: int) -> dict:
    """A creature's life in its marks and in numbers: {"events": [...], "deeds": {...}}."""
    events, deeds = [], {"wood": 0, "stone": 0, "food": 0, "built": 0, "shifts": 0, "talks": 0, "gifts": 0, "sites": 0, "children": 0, "made": 0}
    mine = record.events(0, upto, kinds=["done"], bot=bid, own=True, limit=200000)          # its own doings by the index; the rare rest by a search
    for e in mine + record.events(0, upto, kinds=["site", "built", "named", "born", "custom", "meet", "declined", "bond", "made", "gave", "skilled", "raised", "moved", "heir", "wall",
                                                  "dream", "pair", "catch", "bitten", "herded", "joined", "wolves", "discovered"], bot=bid, limit=20000):
        k, own = e["k"], e.get("bot") == bid
        if k in ("bitten", "herded", "joined", "wolves"):      # a wolf's bite, sheep herded home, the day it was taken in, a night's watch
            if own and (k != "wolves" or e.get("what") == "turned"):
                events.append({"t": e["t"], "k": "watch" if k == "wolves" else k, "n": e.get("n", 0), "yes": e.get("yes", 0), "no": e.get("no", 0)})
            continue
        if k == "dream":
            if own:
                events.append({"t": e["t"], "k": "dream", "dream": e["dream"]})
            continue
        if k == "pair":
            if bid in (e["bot"], e["other"]):
                events.append({"t": e["t"], "k": "pair", "other": e["other"] if own else e["bot"]})
            continue
        if k == "catch":
            if own:
                events.append({"t": e["t"], "k": "catch", "size": e["size"]})
            continue
        if k in ("raised", "moved", "heir"):      # its house: a step finer, moved into, come down to it
            if own or (k != "heir" and bid in e.get("owners", [])):
                events.append({"t": e["t"], "k": k, "building": e["building"], "level": e.get("level", 0)})
            continue
        if k == "wall":
            if own and (e.get("what") == "planned" or e.get("closed")):
                events.append({"t": e["t"], "k": "wall", "what": "closed" if e.get("closed") else "planned"})
            continue
        if k == "made" and own:            # what it made: counted; a tool, a garment and the first of anything are also told
            deeds["made"] += 1
            if e["what"] not in GOODS or e.get("first"):
                events.append({"t": e["t"], "k": "made", "what": e["what"], "tier": e.get("tier", ""), "for": e.get("for", ""), "first": bool(e.get("first"))})
            continue
        if k == "gave":
            if e.get("to") == bid:
                events.append({"t": e["t"], "k": "given", "what": e["what"], "other": e["bot"]})
            continue
        if k == "skilled":
            if own and e.get("level") != "practised":
                events.append({"t": e["t"], "k": "skilled", "work": e["work"], "level": e["level"]})
            continue
        if k == "done" and own:
            if e["what"] == "gather" and e.get("res") in deeds:
                deeds[e["res"]] += e.get("got", 0)
            elif e["what"] in ("help", "wall") and not e.get("lacks") and not e.get("missed"):
                deeds["shifts"] += 1
        elif k == "meet":
            deeds["talks"] += 1
            deeds["gifts"] += 1 if e.get("gift") and e.get("a") == bid else 0
        elif k == "site" and own:
            deeds["sites"] += 1
            events.append({"t": e["t"], "k": "site", "what": e["kind"], "building": e["building"]})
        elif k == "built" and own:
            deeds["built"] += 1
            events.append({"t": e["t"], "k": "built", "what": e["kind"], "building": e["building"]})
        elif k == "named" and own:
            events.append(dict({"t": e["t"], "k": "named", "what": e["kind"], "name": e["name"]}, **({"mark": e["mark"]} if e.get("mark") else {"building": e.get("building")})))
        elif k == "discovered" and own:
            events.append({"t": e["t"], "k": "discovered", "what": e["kind"], "mark": e["mark"], "way": e.get("way", "")})
        elif k == "born":
            if own:
                events.append({"t": e["t"], "k": "born", "parents": e["parents"]})
            elif bid in e.get("parents", []):
                deeds["children"] += 1
                events.append({"t": e["t"], "k": "child", "name": e["name"], "bot": e["bot"], "with": [p for p in e["parents"] if p != bid]})
        elif k == "custom" and own:
            events.append({"t": e["t"], "k": "custom", "text": e["text"], "kept": e["kept"]})
        elif k == "declined":
            events.append({"t": e["t"], "k": "declined" if own else "said_no", "other": e["by"] if own else e["bot"]})
        elif k == "bond" and (e.get("quarrel") or e.get("made_up") or e.get("words") or e.get("aired")) and bid in (e["bot"], e["other"]):
            how = "quarrel" if e.get("quarrel") else "words" if e.get("words") else "made_up" if e.get("made_up") else "aired"
            events.append({"t": e["t"], "k": how, "other": e["other"] if own else e["bot"], "why": e.get("why", "")})
    return {"events": sorted(events, key=lambda e: e["t"])[-60:][::-1], "deeds": deeds}


def building(record, state, rules, hid: str) -> dict:
    """A building's own story: who laid it out and when, who brought what, who worked on it, what it was called."""
    b = state["buildings"].get(hid)
    if not b:
        return {}
    brought, shifts, out = {}, {}, {"site": None, "built": None, "named": None}
    for e in record.events(max(0, b.get("since", 0) - 2), state["tick"], kinds=["site", "brought", "done", "built", "named", "say"], bot=hid, limit=3000):
        k = e["k"]
        if k == "brought" and e.get("building") == hid:
            mine = brought.setdefault(e["bot"], {})
            for r, n in e["res"].items():
                mine[r] = mine.get(r, 0) + n
        elif k == "done" and e.get("arg") == hid and e.get("what") == "help" and not e.get("lacks") and not e.get("missed"):
            shifts[e["bot"]] = shifts.get(e["bot"], 0) + 1
        elif k in ("site", "built", "named") and e.get("building") == hid:
            out[k] = e
    said = ""
    if out["site"]:
        said = next((e["text"] for e in record.events(out["site"]["t"], out["site"]["t"] + WORDS_AFTER, kinds=["say"], bot=out["site"]["bot"], own=True, limit=8)
                     if not e.get("to")), "")
    rule = rules["buildings"][b["kind"]]
    job, more = engine.job_of(b), {}
    if b["kind"] == "bridge":          # how far it reaches, and where to
        more = {"span": len(b.get("span") or []), "to": b.get("to", ""), "saves": b.get("saves", 0), "cost": {r: n * len(b.get("span") or [1]) for r, n in (rules.get("bridges") or rule)["cost"].items()}}
    elif b["kind"] == "house":         # whose it is, how fine it is, and what the next step would be
        levels = (rules.get("houses") or {}).get("levels") or [{}]
        step = engine._next_level(state, rules, b)
        more = {"owners": [o for o in b.get("owners") or () if o in state["bots"]], "level": b.get("level", 1), "levels": len(levels),
                "level_name": levels[min(b.get("level", 1), len(levels)) - 1].get("name", "a house"),
                "up": {"level": b["up"]["level"], "name": levels[min(b["up"]["level"], len(levels)) - 1].get("name", ""), "progress": round(min(1.0, b["up"]["progress"] / b["up"]["work"]), 3),
                       "need": engine.lacking(b), "by": b["up"].get("by")} if b.get("up") else None,
                "next": {"name": step["name"], "cost": step["cost"]} if step else None}
    elif b["kind"] == "pen":           # how many sheep it holds, and how many of them can be shorn
        here = [q for q in engine._beasts(state, "sheep") if q.get("pen") == hid]
        more = {"sheep": len(here), "woolly": sum(1 for q in here if q["wool"] <= state["tick"]), "lambs": sum(1 for q in here if q.get("lamb") and state["tick"] - q["lamb"] < 6 * rules["day"]),
                "wild": sum(1 for q in engine._beasts(state, "sheep") if not q.get("pen")), "room": engine._pen_room(state, rules, b, herd=True)}
    return {"id": hid, "kind": b["kind"], "name": b.get("name", ""), "about": rule["text"], "done": b["done"], "by": b.get("by"), "since": b.get("since", 0),
            "pos": b["pos"], "cost": more.pop("cost", rule["cost"]), "need": engine.lacking(b) if not b["done"] else {},
            "progress": round(min(1.0, b["progress"] / engine.work_of(rules, b)), 3) if not b["done"] else 1.0, "brought": brought, "shifts": shifts, "said": said,
            "finished": out["built"]["t"] if out["built"] else None, "finished_by": out["built"]["bot"] if out["built"] else None,
            "named_by": out["named"]["bot"] if out["named"] else None, "goods": b.get("goods"),
            "lives": sorted(k for k, o in state["bots"].items() if o["home"] == hid) if b["kind"] in ("shelter", "house") else None,
            "ready": bool(b.get("ready")), "beds": rule.get("beds"), "holds": rule.get("holds"), **more,
            "at_work": sorted(k for k, o in state["bots"].items() if o["task"] and o["task"]["kind"] == "make" and o["task"].get("at") == hid and not o["task"]["path"])}


GIVES = {"spring": "A bath in it takes cold and wet out of the bones, rests, and keeps the cold off for hours.",
         "stones": "Loose stones lie about the ring, to carry home; and nobody knows who set it there.",
         "greattree": "A quiet place to sit: whoever has sat under it is glad of it for the rest of the day.",
         "beetree": "There is honey in it, three food at a time, and it comes back within a day (not in winter).",
         "crag": "From up there one sees the land for twelve tiles around; on a winter's afternoon, a pack of wolves that will come at nightfall."}


def land(state, rules) -> dict:
    """What the town knows of the land round it: how much of it has been looked at, and the places found so far."""
    if not engine.since(rules, "marks", state["tick"]) or not state.get("marks"):
        return None
    seen, parts = engine.looked(state, rules)
    return {"seen": seen, "parts": parts, "there": len(state["marks"]),
            "places": [{"id": m["id"], "kind": m["kind"], "name": m.get("name", ""), "word": rules["marks"]["kinds"][m["kind"]]["word"], "by": m["found"]["by"], "t": m["found"]["t"],
                        "way": engine.compass(state["center"], m["pos"]), "pos": m["pos"]} for m in engine.found_places(state)]}


def place(record, state, rules, mid: str) -> dict:
    """One of the land's places as the town knows it: who found it and when, where it lies, what it is good for, and
    who has been there. {} for one nobody has found (the page is told nothing of those)."""
    m = (state.get("marks") or {}).get(mid)
    if not m or not m.get("found"):
        return {}
    k, t, w = rules["marks"]["kinds"][m["kind"]], state["tick"], state["size"][0]
    been = {}
    for e in record.events(m["found"]["t"], t, kinds=["visited"], limit=4000):
        if e.get("mark") == mid:
            been[e["bot"]] = (been.get(e["bot"], (0, 0))[0] + 1, e["t"])
    named = next((e for e in record.events(m["found"]["t"], t, kinds=["named"], limit=400) if e.get("mark") == mid), None)
    node = state["nodes"].get(f"{m['pos'][0]},{m['pos'][1]}") if k.get("node") else None
    return {"id": mid, "kind": m["kind"], "a": k["a"], "word": k["word"], "name": m.get("name", ""), "pos": m["pos"], "by": m["found"]["by"], "t": m["found"]["t"],
            "named_by": named["bot"] if named else None, "way": engine.compass(state["center"], m["pos"]), "far": engine._land(state, rules)[2][m["pos"][1] * w + m["pos"][0]],
            "gives": GIVES.get(m["kind"], ""), "been": [{"bot": b, "n": n, "t": last} for b, (n, last) in sorted(been.items(), key=lambda kv: (-kv[1][1], kv[0]))][:12],
            "stock": [node["stock"], rules["nodes"][node["kind"]]["stock"], rules["nodes"][node["kind"]]["gives"]] if node else None}


def town(record, state, rules) -> dict:
    """The town at a moment: who lives where, what is put by, what stands, what it agreed on, and who stands out."""
    bots, t = state["bots"], state["tick"]
    homes = {}
    for b in bots.values():
        homes.setdefault(b["home"] or "", []).append(b["id"])
    goods = {}
    for b in state["buildings"].values():
        for r, n in (b.get("goods") or {}).items():
            goods[r] = goods.get(r, 0) + n
    carried = {}
    for b in bots.values():
        for r, n in b["pack"].items():
            carried[r] = carried.get(r, 0) + n
    records = []
    if bots:
        oldest = min(bots.values(), key=lambda b: (b["born"], b["id"]))
        records.append({"what": "oldest", "bot": oldest["id"], "text": f"{botlib.age_days(oldest, t, rules)} days old"})
        with record.lock:
            said = record.db.execute("SELECT bot, COUNT(*) FROM events WHERE kind = 'say' AND tick <= ? GROUP BY bot ORDER BY 2 DESC, 1", (t,)).fetchall()
            built = record.db.execute("SELECT bot, COUNT(*) FROM events WHERE kind = 'done' AND tick <= ? AND data LIKE ? AND data NOT LIKE ? GROUP BY bot ORDER BY 2 DESC, 1",
                                      (t, '%"what":"help"%', '%"lacks"%')).fetchall()
        for what, rows, word in (("most talkative", said, "lines spoken"), ("busiest builder", built, "shifts of building")):
            row = next((r for r in rows if r[0] in bots), None)
            if row:
                records.append({"what": what, "bot": row[0], "text": f"{row[1]} {word}"})
        best = None
        for a in sorted(bots):
            for o, bond in bots[a]["bonds"].items():
                if o in bots and a < o:
                    both = min(bond["l"], bots[o]["bonds"].get(a, {}).get("l", 0))
                    if both > 0.25 and (best is None or both > best[0]):
                        best = (both, a, o)
        if best:
            records.append({"what": "closest friends", "bot": best[1], "other": best[2], "text": ""})
    known = engine.trades(state, rules)
    trade = [{"work": w, "trade": rules["skills"]["trades"][w], "bot": known[w], "level": engine.level(rules, bots[known[w]], w)[1], "done": bots[known[w]]["skill"][w]}
             for w in rules.get("skills", {}).get("trades", {}) if w in known]
    return {"customs": state["customs"], "laws": engine.kept_customs(state, rules), "goods": goods, "carried": carried, "homes": [{"id": h, "who": sorted(who)} for h, who in sorted(homes.items())], "camps": camps(state),
            "trades": trade, "made": dict(state.get("made") or {}), "age": engine.age(state, rules), "age_name": engine.age_name(state, rules), "next_age": engine._next_age(state, rules),
            "wall": {"parts": len(state["wall"]["parts"]), "done": sum(1 for q in state["wall"]["parts"] if q["done"]), "closed": bool(state["wall"].get("closed")), "by": state["wall"].get("by"),
                     "t": state["wall"].get("t", 0), "gates": sum(1 for q in state["wall"]["parts"] if q["kind"] == "gate"), "towers": sum(1 for q in state["wall"]["parts"] if q["kind"] == "tower")} if state.get("wall") else None,
            "kinds": {k: sum(1 for b in state["buildings"].values() if b["kind"] == k and b["done"]) for k in ("house", "bridge")},
            "pairs": sorted({tuple(sorted((k, b["pair"]))) for k, b in bots.items() if b.get("pair") in bots}), "fish": dict(state.get("fish") or {}),
            "dreams": [{"bot": k, "dream": botlib.dream(b), "t": b["came_true"]} for k, b in sorted(bots.items()) if b.get("came_true") is not None],
            "feast": engine.feast_today(state, rules), "graves": len(state.get("graves") or []), "land": land(state, rules),
            # what lives beside them and who comes by: the sheep, the wolves of this land, the trader, whoever is a guest, whoever was taken in
            "flock": {"wild": sum(1 for q in engine._beasts(state, "sheep") if not q.get("pen")), "penned": sum(1 for q in engine._beasts(state, "sheep") if q.get("pen"))}
                     if engine.since(rules, "flocks", t) else None,
            "wolves": (engine.since(rules, "wolves", t) or {}).get("kind", "none"), "wolves_about": engine.wolves_about(state),
            "guests": [{"id": k, "name": g["name"], "guest": g["guest"], "here": bool(g["here"])} for k, g in sorted((state.get("guests") or {}).items())],
            "trader": next(({"id": k, "name": g["name"], "visits": g.get("visits", 0), "left": g.get("left")} for k, g in sorted({**(state.get("away") or {}), **(state.get("guests") or {})}.items())
                            if g.get("guest") == "trader"), None),
            "newcomers": [{"bot": k, "t": b["came"]} for k, b in sorted(bots.items()) if b.get("came") is not None],
            "paved": len(state.get("paved") or {}),
            "records": records, "gone": sorted(({"id": g["id"], "name": g["name"], "born": g["born"], "died": g["died"], "why": g["why"], "hue": g.get("hue", 0),
                                                 "parents": g.get("parents", [])} for g in state["gone"].values()), key=lambda g: -g["died"])}


def book(record, rules, names: dict, upto: int) -> dict:
    """The chronicle as a book: every day that has been written up, oldest first, with its season, its entry as the
    chronicler wrote it, and what the day is remembered by (what was finished, who was born or died or taken in, what
    the town decided): {"days": [{"day", "season", "year", "text", "marks": [text]}]}."""
    day_len, n = rules["day"], lambda bid: names.get(bid, "someone")
    tales = {e["day"]: e["text"] for e in record.events(0, upto, kinds=["chronicle"], limit=5000)}
    marks = {}
    for e in record.events(0, upto, kinds=["built", "born", "died", "custom", "age", "wall", "joined", "feast", "wolves", "dream", "pair"], limit=20000):
        d, k = e["t"] // day_len, e["k"]
        text = (f"The {e['kind'].replace('_', ' ')} was finished." if k == "built" else
                f"{e['name']} was born." if k == "born" else f"{e['name']} died." if k == "died" else
                f"A custom was given up: “{e.get('was', '')}”" if k == "custom" and e.get("kept") and e.get("drop") else
                f"A custom was taken up: “{e['text']}”" if k == "custom" and e.get("kept") else
                f"The place became a {e['name']}." if k == "age" else
                "The wall was closed." if k == "wall" and e.get("closed") else "A wall was marked out round the town." if k == "wall" and e.get("what") == "planned" else
                f"{e['name']}, who had come as a stranger, was taken in." if k == "joined" else
                f"The town kept {e['name']}." if k == "feast" else
                "Wolves came in the night." if k == "wolves" and e.get("what") == "came" else
                f"What {n(e['bot'])} had longed for came true." if k == "dream" else
                f"{n(e['bot'])} and {n(e['other'])} became a pair." if k == "pair" else "")
        if text and text not in marks.setdefault(d, []):
            marks[d].append(text)
    seasons, per = rules["seasons"], rules["season_days"]
    days = [{"day": d, "season": seasons[(d // per + rules.get("first_season", 0)) % len(seasons)], "year": d // (per * len(seasons)), "text": tales[d], "marks": marks.get(d, [])[:12]}
            for d in sorted(tales)]
    return {"days": days}
