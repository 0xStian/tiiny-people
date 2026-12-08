"""The town's story, made from what was recorded: talks as exchanges, buildings with who laid them out and who helped,
votes with who was for and against, a creature's diary, its life and its deeds. Nothing here changes the world or
asks a model; it only reads the record, so it works for the past as for now.
"""

from __future__ import annotations

from . import bots as botlib
from . import engine

TOLD = ["ambition", "founded", "tale", "say", "site", "built", "named", "born", "died", "custom", "abandoned", "chronicle", "storm", "bond", "assembly", "made", "gave", "broke", "skilled", "age", "paved",
        "raised", "moved", "heir", "wall", "dream", "pair", "catch", "feast", "funeral",
        "wolves", "bitten", "raid", "taken", "herded", "lambs", "guest", "trade", "joined", "turned",
        "discovered", "sighted", "titled", "dog", "vision", "led", "deed", "wish", "granted", "unanswered", "elected", "work",
        "ill", "recovered", "omen", "calamity", "over", "burnt", "doused", "mended", "wed", "promised", "of_age", "taught", "founders", "hard",
        "painted", "year_named", "verse", "relic"]     # what the town's story is made of
MARKS = (1, 25, 50, 100, 200, 400)        # how many stretches of paved path are worth telling of
GOODS = ("cloth", "bricks", "iron")       # what is made to make other things of: no story in each piece (the first of them is told)
MEETS = 180       # ticks an assembly lasts at the most (rules: assembly.most), with a little to spare
PINS = ["ambition", "founded", "tale", "site", "built", "born", "died", "custom", "abandoned", "age", "wall", "dream", "feast", "wolves", "joined", "discovered", "titled", "deed", "elected", "work", "calamity", "burnt", "founders", "wed", "painted", "year_named"]      # what gets a mark on the time ribbon
GAP = 30          # ticks of silence after which two who talk again are having another talk
WORDS_AFTER = 40  # ticks within which what a founder says aloud is about the site it has just marked out (society.Thoughts.KEEP)
# (something happens every day) which moments of an incident get a card in the story, and a mark on the time ribbon; and the words said about it
TALE_CARDS = {"bard": ("came", "sang"), "peddler": ("came", "bought"), "travellers": ("came",), "lost": ("strayed", "missing", "found", "home"), "bear": ("came", "driven", "left", "swiped"),
              "bumper": ("began",), "blight": ("began", "stopped", "over"), "mice": ("began", "rid", "over"), "star": ("fell", "found", "laid", "over"),
              "map": ("map", "hoard", "reached", "over"), "race": ("called", "won", "off"), "theft": ("missing", "caught"), "windfall": ("felled",)}
TALE_PINS = {"bard": ("sang",), "peddler": ("bought",), "lost": ("found", "home"), "bear": ("came",), "bumper": ("began",), "blight": ("began",), "mice": ("began",),
             "star": ("fell", "laid"), "map": ("hoard", "reached"), "race": ("won",), "theft": ("caught",), "windfall": ("felled",)}
TALE_WORDS = {("bard", "sang"): "song", ("lost", "found"): "the lost child", ("race", "won"): "the footrace", ("theft", "caught"): "the theft", ("star", "found"): "the star",
              ("map", "hoard"): "the old map", ("peddler", "came"): "peddler"}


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
            out.append(dict({"t": e["t"], "a": e["bot"], "b": None, "lines": [line], "model": e.get("model", "")}, **({"topic": e["topic"]} if e.get("topic") else {})))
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
    after = record.events(max(0, start - MEETS), bound, kinds=["assembly", "feast", "funeral", "custom", "dispersed", "say", "joined", "turned", "elected"], limit=4000) \
        if any(e["k"] in ("assembly", "custom", "feast", "funeral", "joined", "turned", "elected") for e in events) else []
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
        chosen = next((c for c in after if c["k"] == "elected" and e["t"] <= c["t"] <= until), None) if e["k"] == "assembly" else None
        if chosen:                         # an office was filled that evening: told with its assembly, too
            counted.add((chosen["t"], "elected"))
        if start <= e["t"] <= end:
            card = {"t": e["t"], "kind": e["k"], "pos": e.get("pos"), "site": e.get("site", ""), "there": (over or e)["there"], "away": (over or e)["away"],
                    "lines": [{"t": s["t"], "bot": s["bot"], "text": s["text"]} for s in after if s["k"] == "say" and s.get("to") == "all" and e["t"] <= s["t"] <= until]}
            if e["k"] == "feast":
                card.update(name=e["name"], ate=(over or {}).get("ate", e.get("ate", 0)), peace=e.get("peace") or [], **({"wedding": e["wedding"]} if e.get("wedding") else {}))
            elif e["k"] == "funeral":
                card.update(names=e.get("names") or [], dead=e.get("dead") or [])
            else:
                card.update(shown=e.get("shown") or [], dispute=(over or {}).get("dispute") or e.get("dispute"))
                if e.get("stranger"):
                    card["stranger"] = dict(e["stranger"], **({"stays": asked["k"] == "joined", "yes": asked["yes"], "no": asked["no"], "for": asked.get("for", []), "against": asked.get("against", []),
                                                               "model": asked.get("model", "")} if asked else {}))
            if chosen:
                card["elected"] = {"bot": chosen["bot"], "other": chosen["other"], "office": chosen["office"], "name": chosen["name"], "yes": chosen["yes"], "no": chosen["no"], "does": chosen.get("does", ""),
                                   "for": chosen.get("for", []), "against": chosen.get("against", []), "again": bool(chosen.get("again")), "model": chosen.get("model", "")}
            if custom:
                card.update(bot=custom["bot"], text=custom["text"], kept=custom["kept"], yes=custom["yes"], no=custom["no"],
                            model=custom.get("model", ""), **{"for": custom.get("for", []), "against": custom.get("against", [])}, **counts(custom))
            out.append(card)
    for e in says:                         # a story told to everyone by the fire in the evening: a card of its own
        if e.get("topic") == "a story by the fire" and start <= e["t"] <= end:
            out.append({"t": e["t"], "kind": "tale", "bot": e["bot"], "text": e["text"], "model": e.get("model", "")})
    for e in events:
        k = e["k"]
        if k in ("say", "named", "bond", "assembly", "feast", "funeral") or (k == "custom" and e["t"] in counted) or (k in ("joined", "turned") and (e["t"], e["bot"]) in counted) \
                or (k == "elected" and (e["t"], "elected") in counted):
            continue                       # (a quarrel, or a making up, is told with the talk it happened in; a count with its assembly)
        if (k == "wolves" and e.get("what") == "gone") or (k == "guest" and e.get("what") != "came"):
            continue                       # (that the wolves came is told, and that someone arrived: not each going)
        if (k == "taught" and not e.get("level")) or (k == "wed" and e.get("name")) or (k == "over" and e.get("kind") == "fire") or (k == "calamity" and e.get("kind") == "fire"):
            continue                       # (a lesson when it makes someone practised; a wedding with its feast; a fire by how it ended)
        if k == "note" and (e.get("kind") or "").startswith(("opinion", "story", "passing")):
            continue                       # (what someone thinks of another, what went through its mind in passing, and its life as the chronicler tells it, are on its own card)
        if (k == "made" and (e.get("for") or (e["what"] in GOODS and not e.get("first")))) or (k == "skilled" and e.get("level") == "practised"):
            continue                       # (a gift is told when it is handed over; cloth is cloth; and everyone gets practised at something)
        if k == "tale" and e.get("what") not in TALE_CARDS.get(e.get("kind"), ()):
            continue                       # (of an incident, the moments that tell it: not each step of it)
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
            card.update(bot=e["bot"], mark=e["mark"], pos=e.get("pos"), **({"from": e["from"]} if e.get("from") else {}))
        elif k == "relic":         # (more places, engine 32) what was found in the old ruins, or in the cave
            card.update(bot=e["bot"], mark=e["mark"], what=e["what"], place=e["kind"], pos=e.get("pos"), name=places.get(e["mark"], ""))
        if k == "dream":
            card.update(bot=e["bot"], dream=e["dream"], how=e.get("how", ""), pos=e.get("pos"))
        elif k == "pair":
            card.update(bot=e["bot"], other=e["other"])
        elif k == "catch":
            card.update(bot=e["bot"], size=e["size"], pos=e.get("pos"))
        elif k == "ambition":      # (lives of their own) what someone set its heart on, and the day it came true (in its own words)
            if e.get("what") not in ("chosen", "fulfilled", "finished"):
                continue
            words = next((s for s in says if s.get("topic") == e.get("name") and s["bot"] == e["bot"] and e["t"] <= s["t"] <= e["t"] + 90), None) if e.get("name") else None
            card.update(bot=e["bot"], what=e["what"], ambition=e.get("kind", ""), text=e.get("text", ""), name=e.get("name", ""), building=e.get("building"),
                        finished_by=e.get("finished_by"), since=e.get("since"), pos=e.get("pos"), **({"words": words["text"]} if words else {}))
        elif k == "tale":          # (something happens every day) a moment of an incident, with what was said about it (the bard's song, the finder's words …)
            topic = TALE_WORDS.get((e["kind"], e["what"]))
            said = [x for x in says if topic and e["t"] <= x["t"] <= e["t"] + 240 and (x.get("topic") == topic or (topic == "peddler" and x["bot"] == e.get("bot")))]
            card.update(kind="incident", tale=e["kind"], what=e["what"], **{k2: v for k2, v in e.items() if k2 not in ("t", "k", "kind", "what")},
                        **({"words": said[0]["text"], "said_by": said[0]["bot"]} if said else {}))
        elif k == "founded":       # (a world of 8.0) where the founders chose to settle, how many were for it, and what one of them said
            words = next((s for s in says if s.get("topic") == "the founding" and e["t"] <= s["t"] <= e["t"] + 120), None)
            card.update(why=e["why"], site=e["site"], pos=e.get("pos"), side=e.get("from", ""), votes=e.get("votes") or {}, **{"for": e.get("for", 0), "of": e.get("of", 0)},
                        **({"bot": words["bot"], "words": words["text"]} if words else {}))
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
        elif k == "elected":       # an office filled: who was chosen over whom, and who was for which of the two
            card.update(bot=e["bot"], other=e["other"], office=e["office"], name=e["name"], yes=e["yes"], no=e["no"], does=e.get("does", ""), again=bool(e.get("again")), pos=e.get("pos"),
                        **{"for": e.get("for", []), "against": e.get("against", [])})
        elif k == "work":          # a stage of a great work finished, or the work itself
            card.update(bot=e["bot"], building=e["building"], what=e["kind"], a=e.get("a", ""), level=e["level"], of=e["of"], done=bool(e["done"]), does=e.get("does", ""), pos=e.get("pos"))
        elif k == "deed":          # what whoever watches did to the town: rain, a clear sky, a gift by the fire, a sign; and who saw it
            card.update(deed=e["deed"], what=e.get("what", ""), n=e.get("n", 0), sign=e.get("sign", ""), sky=e.get("sky", ""), saw=e.get("saw", []), wish=e.get("wish", ""), pos=e.get("pos"))
        elif k in ("wish", "granted", "unanswered"):       # what someone asked of whoever watches, and what became of it
            card.update(bot=e["bot"], wish=e["wish"], want=e["kind"], what=e["what"], at=e.get("at", ""), by=e.get("by", ""), pos=e.get("pos"))
        elif k == "ill":           # hard times (7.2): a fever, and how it passed
            card.update(bot=e["bot"], why=e["why"], other=e.get("from", ""), pos=e.get("pos"))
        elif k == "recovered":
            card.update(bot=e["bot"], days=e["days"], by=e.get("by", []), remedy=bool(e.get("remedy")), pos=e.get("pos"))
        elif k in ("omen", "calamity", "over"):            # what the sky said, what came down, and its end
            card.update(what=e["kind"], name=e.get("name", ""), text=e.get("text", ""), at=e.get("at"), until=e.get("until"), by=e.get("by", ""),
                        fields=e.get("fields", 0), paved=e.get("paved", 0), bridges=e.get("bridges", 0))
        elif k in ("burnt", "doused"):
            card.update(building=e["building"], what=e["kind"], by=e.get("by", []), owners=e.get("owners", []), lived=e.get("lived", []), burnt=e.get("burnt", 100), rain=bool(e.get("rain")), pos=e.get("pos"))
        elif k == "mended":
            card.update(bot=e["bot"], building=e["building"], what=e["kind"], pos=e.get("pos"))
        elif k in ("wed", "promised"):                     # two who share a roof (a wedding of its own is told with its feast)
            card.update(bot=e["bot"], other=e["other"], pos=e.get("pos"))
        elif k == "of_age":
            card.update(bot=e["bot"], work=e["trade"], name=e["name"], tool=e.get("tool", ""), tier=e.get("tier", ""), pos=e.get("pos"))
        elif k == "taught":
            card.update(bot=e["bot"], other=e["other"], work=e["work"], level=e.get("level", ""), pos=e.get("pos"))
        elif k == "founders":
            card.update(bot=e["bot"], name=e["name"], sex=e.get("sex", ""), alive=e.get("alive", 0))
        elif k == "hard":
            card.update(what=e["kind"], was=e.get("was", ""))
        elif k == "painted":                               # their own culture (engine 28): a painting, a year's name, a verse of the town's song
            card.update(bot=e["bot"], picture=e["picture"], words=e.get("words", ""), by=e.get("with", ""), when=e.get("when", ""))
        elif k == "year_named":
            card.update(year=e["year"], name=e["name"])
        elif k == "verse":
            card.update(bot=e["bot"], text=e["text"], feast=e.get("feast", ""))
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
    for kind, topic in (("wish", "a wish"), ("granted", "thanks for it")):      # and so do the words of a wish, and the thanks for what came
        for c in [c for c in out if c["kind"] == kind]:
            s = next((s for s in said if s["a"] == c["bot"] and s.get("topic") == topic and 0 <= s["t"] - c["t"] <= 2 * WORDS_AFTER), None)
            if s:
                c.update(said=s["lines"][0]["text"], said_t=s["t"], model=s.get("model", ""))
                said.remove(s)
                out.remove(s)
    return sorted(out, key=lambda c: c["t"])


def counts(e) -> dict:
    """What a vote on a custom that counts was about, for its card: which one ("law"), what it changes ("does"), its
    colour; or which one was put to the vote again ("drop", "was"); and what ended with it ("ended")."""
    return {k: e[k] for k in ("law", "does", "colour", "drop", "was", "ended", "work", "a") if e.get(k)}


def wall_told(e) -> bool:
    """Is this happening at the town's wall worth telling of? Its marking out, each gate and tower, every fourth part, its closing."""
    return e.get("what") == "planned" or bool(e.get("closed")) or e.get("kind") in ("gate", "tower") or e.get("done", 0) % 4 == 0


def pins(record, first: int, last: int) -> list:
    """The moments worth a mark on the time ribbon: [[tick, kind]]."""
    out = []
    for e in record.events(first, last, kinds=PINS, limit=3000):
        if (e["k"] == "wall" and not (e.get("what") == "planned" or e.get("closed"))) or (e["k"] == "wolves" and e.get("what") != "came") \
                or (e["k"] == "ambition" and e.get("what") != "fulfilled") or (e["k"] == "tale" and e.get("what") not in TALE_PINS.get(e.get("kind"), ())):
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
                                                  "dream", "pair", "catch", "bitten", "herded", "joined", "wolves", "discovered", "granted", "elected", "work",
                                                  "ill", "recovered", "wed", "of_age", "taught", "burnt", "doused"], bot=bid, limit=20000):
        k, own = e["k"], e.get("bot") == bid
        if k in ("ill", "recovered"):      # a fever it had, or sat someone through
            if own:
                events.append({"t": e["t"], "k": k, "days": e.get("days", 0), "other": e.get("from", "")})
            elif k == "recovered" and bid in (e.get("by") or ()):
                events.append({"t": e["t"], "k": "tended", "other": e["bot"]})
            continue
        if k == "wed":
            if bid in (e["bot"], e["other"]):
                events.append({"t": e["t"], "k": "wed", "other": e["other"] if own else e["bot"], "feast": bool(e.get("name"))})
            continue
        if k == "of_age":
            if own:
                events.append({"t": e["t"], "k": "of_age", "name": e["name"], "tool": e.get("tool", ""), "tier": e.get("tier", "")})
            continue
        if k == "taught":                  # a lesson that made someone practised: whoever gave it, and whoever was given it
            if e.get("level") and (own or e.get("other") == bid):
                events.append({"t": e["t"], "k": "taught" if own else "learnt", "other": e["other"] if own else e["bot"], "work": e["work"], "level": e["level"]})
            continue
        if k in ("burnt", "doused"):
            if bid in (e.get("by") or ()):
                events.append({"t": e["t"], "k": "doused", "building": e["building"], "burnt": k == "burnt"})
            elif bid in (e.get("owners") or ()) or bid in (e.get("lived") or ()):
                events.append({"t": e["t"], "k": "fire", "building": e["building"], "burnt": k == "burnt"})
            continue
        if k == "elected":                 # an office it was chosen for, or stood for
            if own or e.get("other") == bid:
                events.append({"t": e["t"], "k": "elected" if own else "stood", "name": e["name"], "other": e["other"] if own else e["bot"], "yes": e["yes"], "no": e["no"]})
            continue
        if k == "work":
            if own and e.get("done"):
                events.append({"t": e["t"], "k": "work", "a": e.get("a", "a great work")})
            continue
        if k == "granted":                 # what it asked of whoever watches, and got
            if own:
                events.append({"t": e["t"], "k": "granted", "what": e["what"], "by": e.get("by", "")})
            continue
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
    elif rule.get("great") and rules.get("works"):       # a great work: which of its stages stand, what the one that is rising still takes, and what it changes once it stands
        law, stages = (rules.get("laws") or {}).get("kinds", {}).get(b["kind"]) or {}, rules["works"]["stages"]
        level = b.get("level", 1) if b["done"] else 0
        more = {"great": {"a": law.get("a", b["kind"]), "does": law.get("does", ""), "level": level, "of": len(stages), "stages": [st.get("name", "") for st in stages], "done": bool(engine.work_done(state, rules, b["kind"])),
                          "up": {"level": b["up"]["level"], "progress": round(min(1.0, b["up"]["progress"] / b["up"]["work"]), 3), "need": engine.lacking(b), "cost": dict(stages[b["up"]["level"] - 1].get("cost") or {})} if b.get("up") else None}}
    elif b["kind"] == "monument" and b["done"] and engine.culture(state, rules):      # the words carved into the town's stone (engine 28)
        more = {"carved": [{"text": x["text"], "t": x["t"], "bot": x["by"]} for x in engine.stone_lines(state)], "carve": (state.get("carve") or {}).get("why", "")}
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
            **({"fire": {"heat": round(max(0.0, b["fire"]["heat"])), "burnt": int(b["fire"]["burnt"]), "t": b["fire"]["t"], "by": [k for k in b["fire"]["by"] if k in state["bots"]]}} if b.get("fire") else {}),
            **({"scorched": b["scorched"]} if b.get("scorched") is not None else {}),
            **({"own": {"maker": (b.get("owners") or [None])[0], "maker_name": (state["bots"].get((b.get("owners") or [None])[0]) or state["gone"].get((b.get("owners") or [None])[0]) or {}).get("name", ""),
                        "gone": (b.get("owners") or [None])[0] not in state["bots"], "fruit": (rules["buildings"][b["kind"]].get("fruit") or None),
                        **({"for": (state["gone"].get(b["for"]) or state["bots"].get(b["for"]) or {}).get("name", "")} if b.get("for") else {})}}
               if engine.lives.own_work(rules, b["kind"]) else {}),       # (lives of their own) whose work it is, for whom a cairn stands, and whether it bears
            **({"mend": {"need": engine.lacking(b), "progress": round(min(1.0, b["up"]["progress"] / b["up"]["work"]), 3), "since": b["up"]["since"]}} if (b.get("up") or {}).get("mend") else {}),
            "at_work": sorted(k for k, o in state["bots"].items() if o["task"] and o["task"]["kind"] == "make" and o["task"].get("at") == hid and not o["task"]["path"])}


GIVES = {"spring": "A bath in it takes cold and wet out of the bones, rests, and keeps the cold off for hours.",
         "stones": "Loose stones lie about the ring, to carry home; and nobody knows who set it there.",
         "greattree": "A quiet place to sit: whoever has sat under it is glad of it for the rest of the day.",
         "beetree": "There is honey in it, three food at a time, and it comes back within a day (not in winter).",
         "crag": "From up there one sees the land for twelve tiles around; on a winter's afternoon, a pack of wolves that will come at nightfall.",
         # (more places, engine 32)
         "ruins": "Dressed stone lies about it, to carry home; and whoever first looked round it found something its people left behind.",
         "waterfall": "Fish below it; in summer a swim in its pool rests and gladdens; in winter it hangs frozen over the rock.",
         "cave": "Ore at its mouth; nobody inside it gets wet; and whoever first went in with a torch found what is on its walls.",
         "pond": "Reeds round it; a quiet place to sit, and two who sit there together come away closer."}


def relic_text(e, who) -> str:
    """What someone found at one of the places of engine 32, in a sentence."""
    return f"{who} went into the cave with a torch and found {e['what']}." if e.get("kind") == "cave" else f"{who} found {e['what']} in the old ruins."


def land(state, rules) -> dict:
    """What the town knows of the land round it: how much of it has been looked at, and the places found so far."""
    if not engine.since(rules, "marks", state["tick"]) or not state.get("marks"):
        return None
    seen, parts = engine.looked(state, rules)
    return {"seen": seen, "parts": parts, "there": len(state["marks"]),
            "places": [{"id": m["id"], "kind": m["kind"], "name": m.get("name", ""), "word": engine.place_rule(rules, m["kind"])["word"], "by": m["found"]["by"], "t": m["found"]["t"],
                        "way": engine.compass(state["center"], m["pos"]), "pos": m["pos"]} for m in engine.found_places(state)]}


def place(record, state, rules, mid: str) -> dict:
    """One of the land's places as the town knows it: who found it and when, where it lies, what it is good for, and
    who has been there. {} for one nobody has found (the page is told nothing of those)."""
    m = (state.get("marks") or {}).get(mid)
    if not m or not m.get("found"):
        return {}
    k, t, w = engine.place_rule(rules, m["kind"]), state["tick"], state["size"][0]
    been = {}
    for e in record.events(m["found"]["t"], t, kinds=["visited"], limit=4000):
        if e.get("mark") == mid:
            been[e["bot"]] = (been.get(e["bot"], (0, 0))[0] + 1, e["t"])
    named = next((e for e in record.events(m["found"]["t"], t, kinds=["named"], limit=400) if e.get("mark") == mid), None)
    node = state["nodes"].get(f"{m['pos'][0]},{m['pos'][1]}") if k.get("node") else None
    return {"id": mid, "kind": m["kind"], "a": k["a"], "word": k["word"], "name": m.get("name", ""), "pos": m["pos"], "by": m["found"]["by"], "t": m["found"]["t"],
            "named_by": named["bot"] if named else None, "way": engine.compass(state["center"], m["pos"]), "far": engine._land(state, rules)[2][m["pos"][1] * w + m["pos"][0]],
            "gives": GIVES.get(m["kind"], ""), "been": [{"bot": b, "n": n, "t": last} for b, (n, last) in sorted(been.items(), key=lambda kv: (-kv[1][1], kv[0]))][:12],
            "stock": [node["stock"], rules["nodes"][node["kind"]]["stock"], rules["nodes"][node["kind"]]["gives"]] if node else None,
            **({"face": m["face"]} if m.get("face") else {}), **({"relic": m["relic"]} if m.get("relic") else {})}      # (more places, engine 32: which side it faces; what was found there)


def sky(record, state, rules) -> dict:
    """Whoever watches, at a moment: the deeds that can be done to the town from outside it (and why one can't just
    now), what each of the grown ones makes of such things, the wishes that wait, the name the town gave, the shrine,
    and what was done and asked lately. {"off": True} for a world that knows none of it."""
    rule, t, w = engine.watcher(state, rules), state["tick"], state.get("watch") or {}
    if not rule:
        return {"off": True}
    minds = {}
    for b in engine.grown(state, rules):
        word = engine.believes(state, rules, b)
        if word:
            minds.setdefault(word, []).append(b["id"])
    shrine = next((b for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["kind"] == "shrine"), None)
    lately = [dict({k: e[k] for k in ("t", "k", "deed", "what", "n", "sign", "sky", "bot", "kind", "by", "at", "wish") if k in e}, **({"saw": len(e["saw"])} if "saw" in e else {}))
              for e in record.events(max(0, t - 8 * rules["day"]), t, kinds=["deed", "wish", "granted", "unanswered"], limit=200)][-24:][::-1]
    customs = [{"key": c["key"], "text": c["text"], "does": c["does"]} for c in engine.kept_customs(state, rules) if c["key"] in ("calls", "offering", "ourselves")]
    return {"left": engine.deeds_left(state, rules), "each": rule["deeds"], "deeds": w.get("deeds", 0), "name": w.get("name", ""),
            "can": {deed: engine.deed_fits(state, rules, deed, "food" if deed == "gift" else "") for deed in engine.DEEDS},
            "gifts": rule["gift"], "until": (t // engine.BLOCK + 1 + rule["sky"]) * engine.BLOCK, "night": bool(engine.clock(state, rules)["night"]),
            "wishes": engine.wishes(state, rules), "minds": minds, "believers": list(engine.believers(state, rules)), "grown": len(engine.grown(state, rules)),
            "shrine": {"id": shrine["id"], "done": shrine["done"]} if shrine else None, "shrine_from": rules["buildings"].get("shrine", {}).get("believers", 0),
            "customs": customs, "lately": lately, "dreams": bool(engine.since(rules, "visions", t))}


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
    held = [{"key": key, "name": kind["name"], "does": kind["does"], "bot": (engine.holder(state, rules, key) or {}).get("id", ""), "t": (state.get("offices") or {}).get(key, {}).get("t"),
             "until": (state.get("offices") or {}).get(key, {}).get("until")} for key, kind in ((engine.offices(state, rules) or {}).get("kinds") or {}).items()] \
        if engine.offices(state, rules) and engine.age(state, rules) >= rules["offices"].get("age", 0) else []
    great = []
    for kind in ([k for k, b in rules["buildings"].items() if b.get("great")] if engine.works(state, rules) else []):
        b, law = engine.work_of_town(state, rules, kind), rules["laws"]["kinds"].get(kind) or {}
        job = engine.job_of(b) if b else None
        if b or engine.wanted_work(state, rules) == kind:
            great.append({"kind": kind, "a": law.get("a", kind), "does": law.get("does", ""), "building": b["id"] if b else "", "level": (b.get("level", 1) if b["done"] else 0) if b else 0,
                          "of": len(rules["works"]["stages"]), "done": bool(engine.work_done(state, rules, kind)), "need": engine.lacking(b) if b and job else {},
                          "p": round(min(1.0, job["progress"] / max(1, engine.work_of(rules, b))), 2) if job else None})
    c, level = engine.calamity(state, rules), engine.hard(state, rules)
    hard = {"level": state.get("hard") if state.get("hard") in (rules.get("hard") or {}) else "", "can": bool(engine.since(rules, "hard", t)), "fevers": state.get("fevers", 0),
            "ill": [{"bot": b["id"], "t": b["ill"]["t"], "why": b["ill"]["why"], "left": round(b["ill"]["left"] / max(1, rules["ills"]["course"]), 2), "remedy": bool(b["ill"].get("remedy")),
                     "by": [k for k in b["ill"].get("by", []) if k in bots]} for b in engine.the_ill(state)] if rules.get("ills") else [],
            "calamity": dict({"what": c["kind"], "name": rules["calamities"]["kinds"][c["kind"]]["name"], "warn": c["warn"], "at": c["at"], "until": c["until"], "upon": c["at"] <= t,
                              "omen": rules["calamities"]["kinds"][c["kind"]]["omen"], "does": rules["calamities"]["kinds"][c["kind"]]["does"]}, **({"building": c["building"]} if c.get("building") else {})) if c else None,
            "fires": [b["id"] for b in state["buildings"].values() if b.get("fire")], "struck": state.get("struck")} \
        if engine.since(rules, "hard", t) else None
    w = engine.wedding_due(state, rules)
    kin = {"wedding": {"a": w["a"], "b": w["b"], "t": w["t"]} if w else None, "of_age": [k for k in state.get("of_age") or [] if k in bots],
           "founders": state.get("founders_gone"), "trades": {k: b["trade"] for k, b in sorted(bots.items()) if b.get("trade")}} if engine.kin(state, rules) else None
    return {"hard": hard, "kin": kin, "offices": held, "works": great, "customs": state["customs"], "laws": engine.kept_customs(state, rules), "goods": goods, "carried": carried, "homes": [{"id": h, "who": sorted(who)} for h, who in sorted(homes.items())], "camps": camps(state),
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


def families(record, state, rules) -> dict:
    """Everyone who has lived in the town, the dead too, by generation: {"people": {id: {...}}, "couples": [...],
    "generations": n, "founders_gone": t}. The founders and whoever came from elsewhere are the first generation, a
    child is one more than the elder of its parents. A couple is two who were a pair (wed, or since a child) or who
    had a child together, with their children."""
    t, bots, gone = state["tick"], state["bots"], state["gone"]
    everyone = dict({k: dict(g, alive=False) for k, g in gone.items()}, **{k: dict(b, alive=True) for k, b in bots.items()})
    gen = {}
    def generation(k, seen=()):
        if k in gen:
            return gen[k]
        p = [x for x in everyone.get(k, {}).get("parents") or () if x in everyone and x not in seen]
        gen[k] = 1 + max((generation(x, seen + (k,)) for x in p), default=0)
        return gen[k]
    couples = {}
    for e in record.events(0, t, kinds=["pair", "wed"], limit=50000):
        key = tuple(sorted((e["bot"], e["other"])))
        c = couples.setdefault(key, {"a": key[0], "b": key[1], "t": e["t"], "wed": None, "children": []})
        if e["k"] == "wed":
            c["wed"] = {"t": e["t"], "feast": bool(e.get("name"))}
    for k, o in everyone.items():
        p = sorted(x for x in o.get("parents") or () if x in everyone)
        if len(p) == 2:
            c = couples.setdefault(tuple(p), {"a": p[0], "b": p[1], "t": o["born"], "wed": None, "children": []})
            c["children"].append(k)
            c["t"] = min(c["t"], o["born"])
    out = []
    for key, c in couples.items():
        if c["a"] in everyone and c["b"] in everyone:
            c["children"].sort(key=lambda k: (everyone[k]["born"], int(k[1:])))
            c["gen"] = max(generation(c["a"]), generation(c["b"]))
            out.append(c)
    out.sort(key=lambda c: (c["gen"], c["t"], c["a"]))
    paired = {x for c in out for x in (c["a"], c["b"])}
    people = {k: {"name": o["name"], "sex": o.get("sex", ""), "hue": o.get("hue", 0), "shape": o.get("shape", 0), "look": o.get("look"), "born": o["born"], "died": o.get("died"),
                  "why": o.get("why", ""), "alive": o["alive"], "gen": generation(k), "parents": [x for x in o.get("parents") or () if x in everyone],
                  "came": o.get("came"), "founder": not o.get("parents") and o.get("came") is None, "alone": k not in paired,
                  "trade": rules["skills"]["trades"].get(o["trade"], "") if o.get("trade") else ""} for k, o in everyone.items()}
    return {"people": people, "couples": out, "generations": max((p["gen"] for p in people.values()), default=0), "founders_gone": state.get("founders_gone"), "day": rules["day"]}


def culture(record, state, rules) -> dict:
    """What the town has made its own (engine 28), now or then: the verses of its song (oldest first), the words in its
    stone, its years with their names, its own feasts, what it remembers, and its paintings. {"has": False} for a
    world without."""
    if not engine.culture(state, rules):
        return {"has": False}
    t, day, per, seasons = state["tick"], rules["day"], rules["season_days"], rules["seasons"]
    names = engine.names(state)
    n = lambda bid: names.get(bid, "someone")
    on = lambda d: {"season": seasons[(d // per + rules.get("first_season", 0)) % len(seasons)], "day": d % per + 1}
    song = [{"t": e["t"], "bot": e["bot"], "name": n(e["bot"]), "text": e["text"], "feast": e.get("feast", "")} for e in record.events(0, t, kinds=["verse"], limit=300)]
    stone = [{"t": x["t"], "bot": x["by"], "name": n(x["by"]), "text": x["text"], "why": x.get("why", "")} for x in engine.stone_lines(state)]
    years = [{"n": int(k), "name": v} for k, v in sorted((state.get("years") or {}).items(), key=lambda kv: int(kv[0]))]
    feasts = [dict({"name": f["name"], "why": f["why"], "t": f["t"], "bot": f["by"], "by": n(f["by"])}, **on(f["on"])) for f in state.get("own_feasts") or []]
    pictures = [{"n": e["picture"], "t": e["t"], "bot": e["bot"], "name": n(e["bot"]), "words": e.get("words", ""), "with": e.get("with", ""), "when": e.get("when", "")}
                for e in record.events(0, t, kinds=["painted"], limit=400)]
    return {"has": True, "song": song, "stone": stone, "years": years, "feasts": feasts, "pictures": pictures, "moments": engine.moments(state, rules),
            "carve": state.get("carve"), "monument": any(b["kind"] == "monument" and b["done"] for b in state["buildings"].values()),
            "year": engine.clock(state, rules)["year"], "year_days": engine.year_days(rules), "most_feasts": rules["culture"].get("feasts", 3)}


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


# -- while you were away (8.3): the headlines of a stretch of time nobody watched ----------------------------------------------
# How much a moment is a headline (what changes the town most, first), what its notice looks like (icon, tone), for the
# kinds of event that can be one; an incident by its moment (tales.py). What is not here is no headline.
HEADS = {"age": (100, "crown", "built"), "work": (90, "star", "built"), "founders": (85, "feather", "died"), "ambition": (80, "star", "built"), "died": (75, "feather", "died"),
         "burnt": (75, "flame", "died"), "born": (70, "sprout", "born"), "joined": (70, "heart", "born"), "calamity": (70, "storm", "died"), "wall": (70, "wall", "built"),
         "painted": (65, "picture", "born"), "wed": (65, "rings", "born"), "discovered": (60, "compass", "named"), "dream": (60, "star", "born"), "year_named": (55, "book", "named"),
         "doused": (55, "drop", "born"), "titled": (50, "crown", "named"), "custom": (45, "scroll", "custom"), "elected": (45, "crown", "custom"), "of_age": (40, "sprout", "born"),
         "built": (35, "hammer", "built"), "pair": (35, "heart", "born"), "catch": (30, "star", "named"), "relic": (50, "compass", "named")}
TALE_HEADS = {("lost", "found"): 75, ("star", "laid"): 70, ("map", "hoard"): 70, ("star", "found"): 65, ("map", "reached"): 65, ("lost", "home"): 60, ("bear", "driven"): 60,
              ("race", "won"): 60, ("theft", "caught"): 55, ("bard", "sang"): 55, ("peddler", "bought"): 50, ("travellers", "came"): 45, ("bumper", "began"): 45,
              ("bear", "left"): 45, ("windfall", "felled"): 40, ("blight", "stopped"): 40, ("blight", "over"): 35, ("mice", "rid"): 30, ("mice", "over"): 30, ("star", "over"): 30}
TALE_ICON = {"bard": "sound", "peddler": "pack", "travellers": "walk", "lost": "heart", "bear": "bear", "bumper": "berry", "blight": "leaf", "mice": "mouse", "star": "star",
             "map": "map", "race": "crown", "theft": "eye", "windfall": "tree2"}


def away(record, state, rules, start: int, end: int, most: int = 10) -> dict:
    """What happened between two moments that whoever watches did not see: the headlines, weightiest first (the town
    grown into a new stage, a great work or somebody's own work that stands, a death, a birth, newcomers, an incident
    and how it ended, the newest painting …), each with where it is to be seen ({"bot"}, {"building"} or {"pos"});
    how many more there were; and the chronicle of the days in between, where it was written."""
    from . import tales
    names = engine.names(state)
    n = lambda bid: names.get(bid, "someone")
    his = lambda bid: botlib.pro(state["bots"].get(bid) or state["gone"].get(bid) or {})["his"]
    town = state.get("name") or "The town"
    heads, best = [], {}
    for e in record.events(start, end, kinds=list(HEADS) + ["tale"], limit=6000):
        k, text, where = e["k"], "", {}
        if k == "tale":
            weight = TALE_HEADS.get((e["kind"], e["what"]))
            if not weight:
                continue
            text, ic, tone = tales.fact(e, n), TALE_ICON.get(e["kind"], "star"), "born" if weight >= 55 else "tale"
            if e["kind"] in ("bear", "blight", "mice", "theft") and e["what"] in ("left", "over"):
                tone = "tale"
        else:
            weight, ic, tone = HEADS[k]
            if k == "age":
                text = f"{town} has grown into a {e['name']}: {e.get('people', 0)} live there now."
            elif k == "work":
                if not e.get("done"):
                    continue
                text = f"{e['a'][:1].upper() + e['a'][1:]} stands, finished: {n(e['bot'])} laid the last stone."
            elif k == "founders":
                text = f"{e['name']}, the last of those who founded {town}, died."
            elif k == "ambition":
                if e.get("what") == "fulfilled" and e.get("name"):
                    text = f"{e['name'][:1].upper() + e['name'][1:]} stands: {n(e['bot'])} did what {his(e['bot'])} heart was set on."
                elif e.get("what") == "fulfilled":
                    weight, ic = 55, "flag"
                    text = f"{n(e['bot'])} did what {his(e['bot'])} heart was set on: to {e.get('text', '')}."
                elif e.get("what") == "finished":
                    weight = 50
                    text = f"{n(e['bot'])} finished {e.get('name', 'a work')}, which its maker did not live to see."
                else:
                    continue
            elif k == "died":
                text = f"{e['name']} died of {e['why']}, {e.get('days', 0)} days old."
            elif k == "burnt":
                text = f"{(n(e['owners'][0]) + chr(8217) + 's house') if e.get('owners') else 'A shelter'} burnt down in the night."
            elif k == "born":
                text = f"{e['name']} was born, the child of {' and '.join(n(p) for p in e.get('parents') or [])}."
            elif k == "joined":
                text = f"{e['name']} came as a stranger" + (f" with {botlib.pro(e)['his']} family" if e.get("family") else "") + " and was taken in."
            elif k == "calamity":
                if e["kind"] == "fire":
                    continue                       # (a fire by how it ended)
                text = {"flood": "The water came over its banks.", "drought": "A drought began: no rain fell for days.", "blizzard": "A blizzard came down on the town."}.get(e["kind"], "")
            elif k == "wall":
                if not e.get("closed"):
                    continue
                text = f"The town's wall is closed: {n(e['bot'])} set the last stone."
            elif k == "painted":
                text = f"{n(e['bot'])} painted the town" + (f": “{e['words']}”" if e.get("words") else ".")
            elif k == "wed":
                if not e.get("name"):
                    continue
                text = f"{n(e['bot'])} and {n(e['other'])} were wed before the whole town."
            elif k == "discovered":
                text = f"{n(e['bot'])} found {engine.place_rule(rules, e['kind'])['a']}" + (f" to the {e['way']} of the town." if e.get("way") else " near the town.")
            elif k == "relic":         # (more places, engine 32) what the first to look round the ruins, or into the cave, found there
                text = relic_text(e, n(e["bot"]))
            elif k == "dream":
                text = f"What {n(e['bot'])} had longed for all {his(e['bot'])} life came true: {e['dream']}."
            elif k == "year_named":
                text = f"The year {e['year'] + 1} ended: the town will remember it as {e['name']}."
            elif k == "doused":
                text = f"{(n(e['owners'][0]) + chr(8217) + 's house') if e.get('owners') else 'A shelter'} caught fire, and " + (f"{n(e['by'][0])} and the others put it out." if e.get("by") else "the rain put it out.")
            elif k == "titled":
                text = f"{n(e['bot'])} is called {e['title']} now: {e['why']}."
            elif k == "custom":
                if not e.get("kept") or e.get("drop"):
                    continue
                if e.get("work"):
                    weight = 60
                    text = f"The town decided to build {e.get('a', 'a great work')}, as {n(e['bot'])} proposed."
                else:
                    text = f"The town took up a custom {n(e['bot'])} proposed: “{e['text'].rstrip('.')}.”"
            elif k == "elected":
                text = f"{n(e['bot'])} is the town's {e['name']} now, chosen {e['yes']} to {e['no']}."
            elif k == "of_age":
                text = f"{n(e['bot'])} came of age, and is a {e['name']} now."
            elif k == "built":
                if e["kind"] in ("field",):
                    continue
                if e["kind"] == "house":
                    who = e.get("owners") or [e["bot"]]
                    text = f"{' and '.join(n(o) for o in who)} {'have' if len(who) > 1 else 'has'} a house of {'their' if len(who) > 1 else his(who[0])} own now."
                else:
                    weight = 40 if e["kind"] in ("bridge", "meeting_place", "store", "smithy", "monument", "shrine", "healer") else weight
                    text = f"{n(e['bot'])} finished the {e['kind'].replace('_', ' ')}."
            elif k == "pair":
                text = f"{n(e['bot'])} and {n(e['other'])} are a pair now."
            elif k == "catch":
                text = f"{n(e['bot'])} caught the biggest fish anyone here has seen: {e['size']} cm."
        if not text:
            continue
        if e.get("building") and k in ("work", "ambition", "built", "burnt", "doused"):
            where = {"building": e["building"]} if k != "burnt" else {"pos": e.get("pos")}
        elif k in ("born", "joined", "titled", "elected", "of_age", "dream", "wed", "pair", "catch") or (k == "tale" and e.get("bot") in state["bots"] and e["kind"] in ("lost", "race", "peddler")):
            where = {"bot": e["bot"]} if e.get("bot") in state["bots"] else {"pos": e["pos"]} if e.get("pos") else {}
        elif e.get("pos"):
            where = {"pos": e["pos"]}
        if not where:                      # (the town as a whole: its middle)
            where = {"pos": list(state.get("center") or [state["size"][0] // 2, state["size"][1] // 2])}
        one = dict({"t": e["t"], "kind": k if k != "tale" else "tale:" + e["kind"], "ic": ic, "tone": tone, "text": text, "weight": weight, "where": where},
                   **({"picture": e["picture"], "bot": e["bot"], "words": e.get("words", ""), "with": e.get("with", ""), "when": e.get("when", "")} if k == "painted" else {}))
        if k == "tale":                    # (of an incident, how it ended: its weightiest moment, one headline)
            key = e.get("id") or e["t"]
            if key in best and best[key]["weight"] >= weight:
                continue
            if key in best:
                heads.remove(best[key])
            best[key] = one
        heads.append(one)
    heads.sort(key=lambda h: (-h["weight"], -h["t"]))
    shown, per = [], {}
    for h in heads:                        # (three of a kind at the most: seven orchards and benches would leave no room for the rest)
        if len(shown) < most and per.get(h["kind"], 0) < 3:
            shown.append(h)
            per[h["kind"]] = per.get(h["kind"], 0) + 1
    chronicle = [{"day": e["day"] + 1, "text": e["text"]} for e in record.events(start, end, kinds=["chronicle"], limit=200) if e.get("text")]
    return {"from": start, "to": end, "heads": shown, "more": len(heads) - len(shown), "chronicle": chronicle[-6:]}
