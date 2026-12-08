"""The viewer's web server (standard library): the page, and the world as JSON, live or at any past moment.

The page only draws. Every frame it shows, of now or of the past, is worked out here from the record. Looking at
the past replays a copy; the living world is never touched by a viewer.

It only answers requests addressed to this computer (town/net.py), so a web page elsewhere can't read it; what
another site's page asks of it is turned away, and no other site can show it in a frame. Since 6.6 it is on the
network unless told otherwise: other devices may look, and only this computer changes things, unless the town was
opened to every device (--open, and always in a container).
"""

from __future__ import annotations

import collections
import json
import mimetypes
import os
import sqlite3
import sys
import socketserver
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import bots as botlib
from . import engine
from . import net
from . import progress
from . import society
from . import story
from .memory import Memory
from .record import SNAP_EVERY
from .tiiny import Unavailable

STATIC = Path(__file__).resolve().parent.parent / "static"
WATCHING = "Only the computer that runs this town can change things."      # what another device is told when it asks for more than a look
WATCHERS_MAY = ("/api/watching", "/api/listening")      # what a watching device may say all the same: whom it follows, that its sound is on
PACES = (0.25, 4.0)         # the quickest and the slowest a viewer may set, in seconds per world minute
QUICK = 0.04                # a minute of a night in which the whole town sleeps and nothing stirs: eight hours in twenty seconds
UNHURRIED, BRISK = 2.0, 0.5 # the two paces of a town that chooses its own speed: while there is something to hear or to fear, and in between
# In between it is brisk only as far as its minds keep up. A Tiiny answers about one choice a second, whatever is asked of it (two at a time, a
# shorter text, both questions at once: docs/DEVICE_NOTES.md, "What a choice costs"), and a town of twenty at four times the usual speed needs one a second:
# there each stood ten of their own minutes between two tasks (measured on 2026-12-01). So a town that chooses its own speed runs at the pace at which
# they wait WAIT world minutes for a choice, no faster than BRISK and no slower than UNHURRIED. It looks every LOOK seconds and goes a third of the way.
WAIT, LOOK = 5.0, 15.0
GONE, IDLE = 20.0, 90.0      # seconds: the page of whoever leads an inhabitant has not asked for so long (it is closed); they have chosen nothing for so long while it stands idle
BUDGETS = (5000, 200000)    # the least and the most tokens an hour a viewer may let the chat model write for the town
NEWS = ("ambition", "founded", "tale", "born", "died", "site", "built", "say", "day", "custom", "named", "abandoned", "plan", "chronicle", "greet", "declined", "storm", "bond", "sky", "note", "bell", "assembly", "dispersed", "made", "gave", "broke", "skilled", "wornout", "age", "paved",
        "raising", "raised", "moved", "heir", "wall", "dream", "pair", "catch", "feast", "funeral",
        "wolves", "bitten", "raid", "taken", "herded", "lambs", "guest", "trade", "joined", "turned", "discovered", "sighted", "relic", "titled", "dog", "vision",
        "deed", "wish", "granted", "unanswered", "elected", "work",
        "ill", "recovered", "tended", "omen", "calamity", "over", "burnt", "doused", "mended", "wed", "promised", "of_age", "taught", "founders", "hard",
        "verse", "painted", "year_named")      # what the page hears of as it happens
try:
    VERSION = json.loads((STATIC / "version.json").read_text())["version"]      # read once: the page compares it with the file as it is now
except (OSError, ValueError, KeyError):
    VERSION = "?"


THOUGHTS = 40                                      # ticks a thought stays in the frames after it was had: the page shows each for a few seconds of that
MINDED = ("plan", "note", "bond")                  # the events thoughts are read from
ENDED = {"quarrel": "They quarrelled.", "words": "They parted on bad terms.", "made up": "They made up.", "aired": "They had it out."}      # what came of a talk, where its last line says nothing


class Mind:
    """What the inhabitants have just had in mind, for the frames: a plan, an evening thought, what one makes of a
    neighbour, a passing thought; what has just come of a talk; and each one's latest view of each neighbour (shown
    as it walks up to it). All of it is read from what was recorded, so the past shows the same thoughts as the day
    they were had, and nothing here changes the world."""

    def __init__(self, record=None, upto=None):
        self.record, self.upto = record, upto      # `upto`: for a look at the past, the last moment that is looked at
        self.had = {}                              # bot -> [[t, kind, text, about, leaning]], the latest few
        self.came = []                             # [{"t", "a", "b", "text", "left"}], the latest few
        self.views = {}                            # (bot, other) -> [(t, text, leaning)]
        self.read = set()                          # bots whose earlier views have been read from the record
        self.lock = threading.Lock()

    @classmethod
    def of(cls, record, start: int, end: int):
        """For a stretch of the past: what was thought from just before `start` to `end`."""
        mind = cls(record, end)
        mind.take(record.events(max(0, start - THOUGHTS), end, kinds=list(MINDED), limit=4000))
        return mind

    def take(self, events):
        with self.lock:
            for e in events:
                k, kind = e["k"], str(e.get("kind") or "")
                if k == "plan":
                    self._had(e["bot"], [e["t"], "plan", e["text"], "", None])
                elif k == "note" and kind in ("reflection", "passing"):
                    self._had(e["bot"], [e["t"], "evening" if kind == "reflection" else "passing", e["text"], "", None])
                elif k == "note" and kind.startswith("opinion:"):
                    other = kind.partition(":")[2]
                    self._had(e["bot"], [e["t"], "view", e["text"], other, e.get("lean")])
                    self._view(e["bot"], other, (e["t"], e["text"], e.get("lean")))
                elif k == "bond":                  # (a note of the chronicler's, kind "story", is nobody's thought)
                    how = story.left(e)
                    text = e.get("why") or ENDED.get(how, "")
                    if text:
                        self.came = (self.came + [{"t": e["t"], "a": e["bot"], "b": e["other"], "text": text, "left": how}])[-12:]

    def _had(self, bot, thought):
        self.had[bot] = (self.had.get(bot, []) + [thought])[-6:]

    def _view(self, bot, other, view):
        have = self.views.setdefault((bot, other), [])
        if view not in have:
            have.append(view)
            have.sort(key=lambda v: v[0])
            del have[:-4]

    def at(self, t: int) -> tuple:
        """({bot: its thoughts of the last while, oldest first}, what came of the talks of the last while), as the world
        stood at tick `t`: what happened during a tick shows in the moment after it, as a spoken line does."""
        with self.lock:
            had = {b: [x for x in xs if t - THOUGHTS <= x[0] < t][-3:] for b, xs in self.had.items()}
            return {b: xs for b, xs in had.items() if xs}, [c for c in self.came if t - THOUGHTS <= c["t"] < t]

    def view(self, bot: str, other: str, t: int):
        """What `bot` made of `other` at that moment, the latest it had come to: (t, text, leaning), or None."""
        if bot not in self.read and self.record:   # what it came to think earlier: read once, when it first walks up to someone
            self.read.add(bot)
            last = self.upto if self.upto is not None else self.record.last_tick()
            for e in self.record.events(0, last, kinds=["note"], bot=bot, own=True, limit=3000):
                kind = str(e.get("kind") or "")
                if kind.startswith("opinion:"):
                    with self.lock:
                        self._view(bot, kind.partition(":")[2], (e["t"], e["text"], e.get("lean")))
        with self.lock:
            return next((v for v in reversed(self.views.get((bot, other), [])) if v[0] < t), None)


def frame(state, rules, nodes=False, mind=None) -> dict:
    """What the page needs to draw one moment. `mind`: what has just been thought, and what came of talks (a Mind)."""
    t = state["tick"]
    had, came = mind.at(t) if mind else ({}, [])
    hues = {k: b["hue"] for k, b in state["bots"].items()}
    hues.update({k: g.get("hue", 0) for k, g in state["gone"].items()})
    known = {who: work for work, who in engine.trades(state, rules).items()}      # whom the town knows for which work (its home shows it)
    held = {v["bot"]: k for k, v in (state.get("offices") or {}).items() if engine.holder(state, rules, k)} if engine.offices(state, rules) else {}      # who holds which office
    def seen(b):                       # an inhabitant, or a guest, as the page draws it
        task, said = b["task"], b["said"]
        to = task["path"][-1] if task and task["path"] else task.get("site") if task and task["kind"] == "found" else None
        step = None                    # where its next step leads, and how much of that step is behind it (slow ground takes several ticks)
        if task and task["path"]:
            nx, ny = task["path"][0]
            cost, wait = engine.step_cost(state, rules, nx, ny) or 1, task.get("wait", 0)
            step = [nx, ny, round((cost - wait) / cost, 2) if 0 < wait < cost else 0]
        one = {"id": b["id"], "name": b["name"], "x": b["pos"][0], "y": b["pos"][1], "hue": b["hue"], "shape": b["shape"], "look": b.get("look"),
               "task": task["kind"] if task else None, "moving": bool(task and task["path"]), "arg": task["arg"] if task else "", "to": to,
               "step": step, "way": task["path"][:8] if task and task["path"] else None, "reflex": bool(task and task.get("reflex")),
               "pack": b["pack"], "load": sum(b["pack"].values()), "pause": bool(b.get("pause")), "home": b["home"],
               "said": said[1] if said else None, "said_t": said[0] if said else None, "said_to": said[2] if said and len(said) > 2 else None,
               "hold": said[3] if said and len(said) > 3 else 20, "voice": said[4] if said and len(said) > 4 else None,
               "stage": botlib.stage(b, t, rules), "mood": botlib.mood(b), "quirk": botlib.quirk(b), "sex": b.get("sex", ""),
               "low": min(100 - b["hunger"], b["energy"], b["health"])}
        if b["id"] in known:
            one["trade"] = known[b["id"]]
        if task and task["kind"] == "explore" and task.get("spot"):       # off to where nobody has looked around yet
            one["far"] = True
        if task and task["kind"] == "lost":                              # (something happens every day) a child lost in the forest, or found and on its way home
            one["lost"] = "home" if task.get("home") else "astray"
        if b.get("tools"):             # its tools, by what they are made of: the page draws the one for what it is doing
            one["tools"] = {k: v[0] for k, v in b["tools"].items()}
        if b.get("wear"):              # what it wears, each in its colour
            one["wear"] = engine.wears(b)
        if b.get("pair") in state["bots"]:
            one["pair"] = b["pair"]
        if b.get("ambition") and engine.lives.part(state, rules):       # (lives of their own) what it has set its heart on, and how far that has come
            share, where = engine.lives.progress(state, rules, b)
            one["ambition"] = {"kind": b["ambition"]["kind"], "text": b["ambition"]["text"], "p": round(share, 2), "where": where, "t": b["ambition"]["t"],
                               **({"words": b["ambition"]["words"]} if b["ambition"].get("words") else {}), **({"work": b["ambition"]["work"]} if b["ambition"].get("work") else {})}
        if b.get("ambitions_done"):
            one["done"] = [{"kind": d["kind"], "text": d["text"], "t": d["t"], **({"work": d["work"]} if d.get("work") else {})} for d in b["ambitions_done"][-6:]]
        if b.get("came_true") is not None:
            one["came_true"] = b["came_true"]
        if task and task["kind"] == "wish" and not task["path"]:       # it stands and asks whoever watches for something
            one["asks"] = task["arg"]
        if b["id"] in held:            # the town chose it for an office: its name shows it
            one["office"] = held[b["id"]]
        if b.get("ill"):               # a fever: the page draws it pale, under a blanket when it lies down
            one["ill"] = round(max(0.0, b["ill"]["left"]) / max(1, (rules.get("ills") or {}).get("course", 1)), 2)
        if task and task["kind"] == "tend":
            one["tends"] = task["arg"]
        if task and task["kind"] == "douse":
            one["douses"] = task["arg"]
        if task and task["kind"] == "make":
            one["at"] = task.get("at")
        if task and task["kind"] == "herd":
            one["out"] = bool(task.get("out"))
        if had.get(b["id"]):
            one["mind"] = had[b["id"]]
        if mind and task and task["kind"] in ("talk", "give") and task["path"] and task["arg"] in state["bots"]:      # walking up to someone: what it makes of that one
            view, why = mind.view(b["id"], task["arg"], t), engine.sore(b, task["arg"])
            if view or why:
                one["view"] = {"of": task["arg"], "text": view[1] if view else "", "lean": view[2] if view else None, "sore": why}
        return one
    bots = [seen(state["bots"][k]) for k in sorted(state["bots"])]
    out = {"t": t, "clock": engine.clock(state, rules), "sky": engine.weather(state, rules), "nodes_v": state["nodes_v"], "gone": len(state["gone"]), "bots": bots,
           "age": engine.age(state, rules), "age_name": engine.age_name(state, rules), "ways_v": state.get("ways_v", 0), "led": (state.get("played") or {}).get("bot", ""),
           "buildings": [{"id": b["id"], "kind": b["kind"], "x": b["pos"][0], "y": b["pos"][1], "done": b["done"], "name": b.get("name", ""),
                          "p": round(min(1.0, b["progress"] / engine.work_of(rules, b)), 2) if not b["done"] else 1.0, "ready": bool(b.get("ready")),
                          "grow": round(min(1.0, b.get("grown", 0) / rules["buildings"]["field"]["grow"]), 2) if b["kind"] == "field" and b.get("planted") is not None else 0,
                          "need": engine.lacking(b) if not b["done"] else None, "by": b.get("by"), "hue": hues.get(b.get("by"), 40), "since": b.get("since", 0),
                          **({"stands": b.get("touched", b.get("since", 0))} if b["done"] else {}),         # since when it stands: the last hand was laid on it then
                          "goods": b.get("goods"), "crop": b.get("crop", 0),
                          **({"fire": round(max(0.0, b["fire"]["heat"]) / 100, 2), "burnt": round(b["fire"]["burnt"] / 100, 2)} if b.get("fire") else {}),
                          **({"scorched": b["scorched"]} if b.get("scorched") is not None else {}),
                          **({"mice": b["mice"]} if b.get("mice") else {}),
                          **({"mend": {"p": round(min(1.0, b["up"]["progress"] / b["up"]["work"]), 2), "need": engine.lacking(b)}} if (b.get("up") or {}).get("mend") else {})}
                         for b in (state["buildings"][k] for k in sorted(state["buildings"]))]}
    if state.get("land"):              # a world of 8.0: its middle is where the founders chose (until they have, where they stand), and while they
        out["center"] = state["center"]        # stand at the edge of the land, the places they may choose
        if state.get("arriving"):
            a = state["arriving"]
            out["arriving"] = {"from": a["from"], "sites": [{"n": i + 1, "x": q["pos"][0], "y": q["pos"][1], "why": q["why"]} for i, q in enumerate(a["sites"])]}
    for b, shown in zip((state["buildings"][k] for k in sorted(state["buildings"])), out["buildings"]):
        if b["kind"] == "bridge":      # from its foot across the water: the tiles it spans, and what it takes in all
            shown.update(span=b.get("span") or [], cost={r: n * len(b.get("span") or [1]) for r, n in (rules.get("bridges") or rules["buildings"]["bridge"])["cost"].items()})
        elif (rules["buildings"].get(b["kind"]) or {}).get("great"):       # a great work: how many of its stages stand, and whether the next one is rising
            shown.update(level=b.get("level", 1) if b["done"] else 0, of=len((rules.get("works") or {}).get("stages") or [1]))
            if b.get("up"):
                shown["up"] = {"level": b["up"]["level"], "p": round(min(1.0, b["up"]["progress"] / b["up"]["work"]), 2), "need": engine.lacking(b), "hue": hues.get(b["up"].get("by"), 40)}
        elif engine.lives.own_work(rules, b["kind"]):      # (lives of their own) somebody's work: whose it is (whoever made it, gone or not), and for whom a cairn stands
            shown.update(owners=list(b.get("owners") or ()), maker=engine.lives.name_of(state, rules, b).rpartition("'s ")[0] if b["kind"] != "cairn" else "",
                         **({"for": (state["gone"].get(b["for"]) or state["bots"].get(b["for"]) or {}).get("name", "")} if b.get("for") else {}))
        elif b["kind"] == "house":     # whose it is, how fine it is, and whether it is being raised
            shown.update(level=b.get("level", 1), owners=[o for o in b.get("owners") or () if o in state["bots"]])
            if b.get("up"):
                shown["up"] = {"level": b["up"]["level"], "p": round(min(1.0, b["up"]["progress"] / b["up"]["work"]), 2), "need": engine.lacking(b), "hue": hues.get(b["up"].get("by"), 40)}
    guests = state.get("guests") or {}
    if guests:                         # whoever is in the town from elsewhere: drawn and heard like an inhabitant, but none of them
        out["guests"] = [dict(seen(guests[k]), guest=guests[k]["guest"], here=bool(guests[k]["here"]), leaving=bool(guests[k].get("leaving"))) for k in sorted(guests)]
    beasts = state.get("beasts") or {}
    if beasts:                         # sheep on the meadows and in the pens, wolves in the night
        pace, day = (rules.get("wolves") or {}).get("pace", 2), rules["day"]
        out["beasts"] = []
        for k in sorted(beasts, key=lambda k: (k[0], int(k[1:]))):
            q = beasts[k]
            one = {"id": k, "kind": q["kind"], "x": q["pos"][0], "y": q["pos"][1]}
            if q["kind"] == "dog":             # the town's dog: whose it is, what it is called, whether it lies asleep at the door
                one.update(owner=q.get("owner") or "", led=q.get("owner") or q.get("with") or "", name=q.get("name") or "", asleep=bool(q.get("asleep")))
            elif q["kind"] == "sheep":
                grows = max(1, (rules.get("flocks") or {}).get("wool_days", 3) * day)             # how far its wool has grown since it was shorn: 1 is ready
                one.update(pen=q.get("pen") or "", wool=1 if q["wool"] <= t else round(max(0.0, 1 - (q["wool"] - t) / grows), 2), lamb=bool(q.get("lamb")) and t - q["lamb"] < 6 * day,
                           led=q.get("with") or "")
            else:
                if q["path"] and 0 <= q["wait"] < pace - 1:
                    one["step"] = [q["path"][0][0], q["path"][0][1], round((pace - 1 - q["wait"]) / pace, 2)]
                one["full"] = bool(q["full"])
            out["beasts"].append(one)
        if engine.wolves_about(state):
            out["wolves"] = True
    told = engine.tales.frame(state, rules)
    if told:                           # (something happens every day) what is going on, where; what the town keeps of it (a star-stone by the fire)
        out["tales"] = told
    wall = state.get("wall")
    if wall:                           # the parts of the wall that are being built just now, and how far each is (the wall itself comes with the land)
        out["walling"] = [[i, round(min(1.0, q["progress"] / q["work"]), 2), {r: n for r, n in q["need"].items() if n > 0}] for i, q in enumerate(wall["parts"]) if q.get("begun") and not q["done"]]
    if came:
        out["came"] = came
    if engine.since(rules, "visions", t) and state.get("visioned") == t // rules["day"]:
        out["dreamt"] = True               # a dream has been sent today: the next one tomorrow
    watch = engine.shown(state, rules)
    if watch:                          # whoever watches: the deeds left today, the gift by the fire, the sign in the sky, the wishes that wait
        out["watch"] = watch
    quiet = engine.no_work(state, rules)
    if quiet:                          # a custom has laid the work down: "rest" (the day of rest), "dark" (after dark)
        out["quiet"] = quiet
    look = {c["key"]: c["colour"] or 1 for c in engine.kept_customs(state, rules) if c["look"]}
    if look:                           # what the town has agreed on about its looks: doors of one colour, a lantern at every door, flowers at every window, a flag
        out["laws"] = look
    c = engine.calamity(state, rules)
    if c:                              # what the sky said is coming (from the omen on), or what is upon the town: a flood over the shore, a drought, a blizzard
        out["calamity"] = dict({"kind": c["kind"], "warn": c["warn"], "at": c["at"], "until": c["until"], "upon": c["at"] <= t < c["until"]}, **({"building": c["building"]} if c.get("building") else {}))
    meet = state.get("assembly")
    if meet:                           # the town is called together: where, whether it has begun, and how the count went
        out["meet"] = dict({"t": meet["t"], "x": meet["pos"][0], "y": meet["pos"][1], "site": meet["site"], "open": meet["open"], "votes": meet.get("votes") or {}},
                           **({"custom": meet["custom"]} if meet.get("custom") else {}), **({"kind": meet["kind"], "name": meet.get("name") or ", ".join(meet.get("names") or [])} if meet.get("kind") else {}),
                           **({"dispute": meet["dispute"]} if meet.get("dispute") else {}), **({"wedding": meet["wedding"]} if meet.get("wedding") else {}))
    if nodes:
        out["nodes"] = [[int(k.split(",")[0]), int(k.split(",")[1]), n["kind"], n["stock"]] + (["fallen"] if n.get("fallen") else ["blight"] if n.get("blight") else []) for k, n in state["nodes"].items()]      # (a tree the storm felled, a bush with the blight on it)
        out["ways"] = engine.worn(state, rules)       # trails worn into the land, and paved paths: [x, y, 1 | 2 | 3]
        out["graves"] = [[g["pos"][0], g["pos"][1], g["id"], g["name"], g.get("hue", 0)] for g in state.get("graves") or []]      # a stone for each of the dead
        if engine.since(rules, "marks", t):        # the places out on the land that someone has found (of the others the page is told nothing)
            out["places"] = [dict({"id": m["id"], "kind": m["kind"], "x": m["pos"][0], "y": m["pos"][1], "name": m.get("name", ""), "by": m["found"]["by"], "t": m["found"]["t"]},
                                  **({"face": m["face"]} if m.get("face") else {})) for m in engine.found_places(state)]      # (a waterfall, a cave's mouth, a pond: which side it faces)
            seen = state.get("seen") or {}
            out["seen"] = [[bx, by] for bx, by, _ in engine._blocks(state, rules) if f"{bx},{by}" in seen]
        if wall:                       # the town's wall as it is planned: every part with its tiles, and which of them stand
            out["wall"] = {"box": wall["box"], "closed": bool(wall.get("closed")), "by": wall.get("by"), "hue": hues.get(wall.get("by"), 40),
                           "parts": [{"kind": q["kind"], "tiles": q["tiles"], "done": q["done"]} for q in wall["parts"]]}
    return out


def bot_card(state, rules, bid) -> dict:
    """Who a creature is and how it is, for its card."""
    b = engine.anyone(state, bid)
    if not b:
        g = state["gone"].get(bid)
        grave = next((x["pos"] for x in state.get("graves") or [] if x["id"] == bid), None)
        away = (state.get("away") or {}).get(bid)
        if away:                       # someone who came through and is no longer here: the trader between two visits, a stranger who walked on
            return {"away": {"id": bid, "name": away["name"], "sex": away.get("sex", ""), "guest": away["guest"], "left": away.get("left", 0), "visits": away.get("visits", 0),
                             "hue": away.get("hue", 0), "shape": away.get("shape", 0), "look": away.get("look")}}
        return {"gone": dict(g, days=(g["died"] - g["born"]) // rules["day"], sex=g.get("sex", ""), grave=grave)} if g else {}
    t = state["tick"]
    names = engine.names(state)
    who = lambda ids: [{"id": i, "name": names.get(i, "someone"), "here": i in state["bots"]} for i in ids]
    home = state["buildings"].get(b["home"]) if b["home"] else None
    kids = sorted(k for k, o in list(state["bots"].items()) + list(state["gone"].items()) if bid in o.get("parents", []))
    return {"id": bid, "name": b["name"], "byname": botlib.byname(b), "stage": botlib.stage(b, t, rules), "days": botlib.age_days(b, t, rules),
            "sex": b.get("sex", ""), "about": botlib.describe(b), "bio": b.get("bio", ""), "quirk": botlib.quirk(b), "likes": b.get("likes", ""),
            "speech": botlib.speech(b), "dream": botlib.dream(b), "pair": who([b["pair"]])[0] if b.get("pair") in state["bots"] else None,
            "dream_far": list(engine.dream_of(state, rules, b)) if engine.since(rules, "dreams", t) and not b.get("guest") else None, "came_true": b.get("came_true"),
            **({"ambition": dict({k: b["ambition"][k] for k in ("kind", "text", "t", "words", "work") if b["ambition"].get(k) is not None},
                                 far=list(engine.lives.progress(state, rules, b)))} if b.get("ambition") and engine.lives.part(state, rules) else {}),
            **({"ambitions_done": [{"kind": x["kind"], "text": x["text"], "t": x["t"], **({"work": x["work"], "name": (state["buildings"].get(x["work"]) or {}).get("name", "")} if x.get("work") else {})}
                                   for x in b["ambitions_done"]]} if b.get("ambitions_done") else {}),
            # someone from elsewhere: what it is to the town, what it brought; and for one who was taken in, when it came and where from
            "guest": b.get("guest", ""), "visits": b.get("visits", 0), "swap": b.get("swap"), "news": engine.news_of(b) if b.get("guest") == "trader" else "",
            "came": b.get("came"), "past": engine.past_of(state, rules, b) if b.get("past") else "", "heard": b.get("heard") if b.get("heard") and t - b["heard"][1] < 2 * rules["day"] else None,
            "nature": [[tr, b["traits"][tr], botlib.fill(botlib.WORDS[tr][0], b), botlib.fill(botlib.WORDS[tr][1], b)] for tr in botlib.TRAITS],
            "mood": botlib.mood(b), "feel": botlib.feeling(b),
            "hunger": b["hunger"], "energy": b["energy"], "social": b["social"], "health": b["health"], "pack": b["pack"], "carry": rules["carry"],
            "carry_food": rules.get("carry_food", 8), "load": engine.load(b),
            "tools": [{"kind": k, "tier": v[0], "left": v[1], "of": rules["tiers"][v[0]]["uses"], "good": rules["tools"][k]["good"]} for k, v in sorted((b.get("tools") or {}).items())
                      if v[0] in rules.get("tiers", {}) and k in rules.get("tools", {})],
            "wear": [{"kind": k, "hue": v[0], "days": max(0, -(-(v[1] - t) // rules["day"])), "good": rules["clothes"][k]["good"]} for k, v in sorted((b.get("wear") or {}).items())
                     if k in rules.get("clothes", {})],
            "skills": [{"work": w, "done": n, "level": engine.level(rules, b, w)[1], "trade": rules["skills"]["trades"].get(w, w), "known": engine.trades(state, rules).get(w) == bid}
                       for w, n in sorted((b.get("skill") or {}).items(), key=lambda kv: (-kv[1], kv[0])) if n and "skills" in rules],
            "home": {"id": home["id"], "kind": home["kind"], "name": home.get("name", ""), "pos": home["pos"], "own": bid in (home.get("owners") or ()), "level": home.get("level", 1),
                     "owners": who([o for o in home.get("owners") or () if o in state["bots"]])} if home else None,
            "task": b["task"] and {"kind": b["task"]["kind"], "arg": b["task"]["arg"], "moving": bool(b["task"]["path"])},
            "dog": (lambda q: {"id": q["id"], "name": q.get("name", "")} if q else None)(engine.dog_of(state, b) if engine.since(rules, "dog", t) else None),
            "title": b.get("title", ""), "vision": b["vision"][0] if b.get("vision") else "",
            "believes": engine.believes(state, rules, b) if not b.get("guest") and botlib.stage(b, t, rules) != "child" else "", "belief": round(engine.belief(b), 2),
            "watcher": engine.watcher_name(state),
            "office": (lambda key: dict(rules["offices"]["kinds"][key], key=key, t=state["offices"][key]["t"], until=state["offices"][key]["until"]) if key else None)(engine.office_of(state, rules, bid)),
            "ill": {"t": b["ill"]["t"], "why": b["ill"]["why"], "left": round(max(0.0, b["ill"]["left"]) / max(1, rules["ills"]["course"]), 2), "remedy": bool(b["ill"].get("remedy")),
                    "other": b["ill"].get("from", ""), "by": who([k for k in b["ill"].get("by", []) if k in state["bots"]])} if b.get("ill") and rules.get("ills") else None,
            "well": b.get("well"), "trade": {"work": b["trade"], "name": rules["skills"]["trades"].get(b["trade"], b["trade"])} if b.get("trade") else None,
            "promised": (lambda w: who([w["b"] if w["a"] == bid else w["a"]])[0] if w and bid in (w["a"], w["b"]) else None)(engine.wedding_due(state, rules)),
            "goal": b.get("goal", ""), "parents": who(b["parents"]), "children": who(kids), "hue": b["hue"], "shape": b["shape"], "look": b.get("look"),
            "bonds": sorted(({"id": o, "name": names.get(o, o), "k": v["k"], "l": v["l"], "word": engine.knows(b, o), "here": o in state["bots"], "sore": engine.sore(b, o)}
                             for o, v in b["bonds"].items() if v["k"] >= 0.05 or engine.sore(b, o)), key=lambda x: (-x["l"], x["id"]))[:14]}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "TiinyPeople"

    def log_message(self, fmt, *args):
        pass

    def end_headers(self):
        """Every answer tells the browser three things: take it as the kind it says it is, hand it to no other site's
        page, and show it in nobody's frame."""
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        super().end_headers()

    def send_json(self, obj, status=200):
        data = json.dumps(obj, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def local(self) -> bool:
        """Is this request addressed to this computer: by an IP address, as localhost, or by one of its names?"""
        return net.addressed(self.headers.get("Host"), self.server.names)

    def full(self) -> bool:
        """May whoever asks change things? This computer itself may; another device only when the town was opened to
        every device."""
        if self.server.open:
            return True
        try:
            here = self.connection.getsockname()[0]
        except OSError:
            here = ""
        return self.server.near(self.client_address[0], here)

    def foreign(self) -> bool:
        """Does another site's page ask this? A browser says where a request comes from (Sec-Fetch-Site): this page's
        own requests and an address someone typed are answered; a request another site makes, even one that only
        looks, is not. (A program that is no browser says nothing of the kind: it is on this computer anyway.)"""
        return self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none")

    def do_POST(self):
        try:
            self.post()
        except (BrokenPipeError, ConnectionResetError):       # whoever asked has gone (a page that was reloaded): nobody to answer
            self.close_connection = True

    def post(self):
        """What a viewer may change: the town's speed, and whether it uses the Tiiny. Only from this page: a request
        from another site is turned away (it can't send JSON here without asking first, and isn't answered)."""
        host = self.server.host
        live = host.live
        origin = self.headers.get("Origin")
        url = urllib.parse.urlsplit(self.path)
        path, kind = url.path, (self.headers.get("Content-Type") or "").split(";")[0].strip()
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        ours = self.local() and not self.foreign() and not (origin and urllib.parse.urlsplit(origin).netloc != self.headers.get("Host"))
        if path == "/api/worlds/import":             # a world's file, as it is: only from this page (the header can't be set from another site)
            if not ours or kind != "application/octet-stream" or self.headers.get("X-Tiiny-People") != "1" or not hasattr(host, "adopt"):
                self.close_connection = True
                return self.send_json({"error": "Not allowed."}, 403)
            if not self.full():
                self.close_connection = True
                return self.send_json({"error": WATCHING, "watching": True}, 403)
            return self.take_in(host, length, {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}.get("name", ""))
        raw = self.rfile.read(min(length, 65536)) if length > 0 else b""
        if not ours or kind != "application/json":
            return self.send_json({"error": "Not allowed."}, 403)
        if path not in WATCHERS_MAY and not self.full():       # another device, and the town is not open to all: it watches
            return self.send_json({"error": WATCHING, "watching": True}, 403)
        try:
            body = json.loads(raw or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except ValueError:
            return self.send_json({"error": "Bad request"}, 400)
        if path.startswith("/api/setup/") and hasattr(host, "setup"):       # finding the Tiiny, logging in, unlocking
            try:
                if path == "/api/setup/scan":
                    from . import setup as setups
                    return self.send_json({"ok": True, "found": setups.discover()})
                if path == "/api/setup/use":
                    out = host.setup.use(str(body.get("address") or ""))
                elif path == "/api/setup/login":            # the password goes on to the Tiiny and is neither kept nor written down
                    out = host.setup.login(str(body.get("password") or ""))
                elif path == "/api/setup/unlock":
                    out = host.setup.unlock()
                elif path == "/api/setup/models":           # which model does a job, on this computer
                    return self.send_json({"ok": True, "status": host.setup.status(), "models": host.setup.prefer(str(body.get("role") or ""), str(body.get("model") or ""))})
                elif path == "/api/setup/fetch":            # have the Tiiny download a model from its store
                    return self.send_json({"ok": True, "status": host.setup.status(), "models": host.setup.fetch(str(body.get("model") or ""))})
                else:
                    return self.send_json({"error": "Not found"}, 404)
            except Exception as e:
                if e.__class__.__name__ != "Refused":
                    raise
                return self.send_json({"error": str(e), "status": host.setup.status()}, 400)
            if live:
                live.wake.set()               # a town that was waiting for this tries again at once
            return self.send_json({"ok": True, "status": out})
        if path.startswith("/api/worlds") and hasattr(host, "worlds"):
            try:
                if path == "/api/worlds":            # a new world, and into it
                    wid = host.create(body)
                    host.open(wid)
                    return self.send_json({"ok": True, "id": wid})
                if path == "/api/worlds/open":
                    host.open(str(body.get("id") or ""))
                    return self.send_json({"ok": True, "id": host.open_id})
                if path == "/api/worlds/close":
                    return self.send_json({"ok": True, "unloaded": host.stop()})      # (stopped by someone: not gone on with by itself at the next start)
                if path == "/api/worlds/minds":      # who thinks for the open world, from now on
                    return self.send_json({"ok": True, "minds": host.rethink(str(body.get("minds") or "")).mode})
                if path == "/api/worlds/remove":
                    host.remove(str(body.get("id") or ""))
                    return self.send_json({"ok": True})
            except Exception as e:
                if e.__class__.__name__ != "Refused":
                    raise
                return self.send_json({"error": str(e)}, 400)
            return self.send_json({"error": "Not found"}, 404)
        if live is None:
            return self.send_json({"error": "No world is open.", "lobby": True}, 409)
        if path == "/api/pace":
            if isinstance(body.get("pace"), (int, float)) and not isinstance(body.get("pace"), bool):
                live.pace, live.auto = max(PACES[0], min(PACES[1], float(body["pace"]))), False      # a speed of the viewer's own
            if isinstance(body.get("auto"), bool):
                live.auto = body["auto"]
            if isinstance(body.get("quick"), bool):
                live.quick = body["quick"]
            if isinstance(body.get("hold"), bool):
                live.hold = body["hold"]
            live.record.set_setting("pace", live.pace)
            live.record.set_setting("auto", live.auto)
            live.record.set_setting("quick", live.quick)
            live.speed()
            live.wake.set()
            live.changed()
            return self.send_json({"ok": True, "pace": live.pace, "auto": live.auto, "quick": live.quick, "hold": live.hold})
        if path == "/api/answer":                    # a question of whoever watches, to one inhabitant: answered by the chat model as that one, and kept nowhere
            if not live.thoughts:
                return self.send_json({"error": "Nobody in this town finds words: it runs without the Tiiny's chat model."}, 409)
            if not body.get("bot"):                  # ... or about the town as a whole: answered by its chronicler from what the record holds, and from nothing else
                if not " ".join(str(body.get("question") or "").split()):
                    return self.send_json({"error": "Nothing was asked."}, 404)
                if live.sched.over_budget():
                    return self.send_json({"error": "The chat model has written its share for this hour. Ask again in a while."}, 429)
                lows = live.record.lows()            # (how hard each has had it, from the hourly copies: a few seconds the first time in a long past, kept from then on)
                with live.lock:
                    j = live.thoughts.town_asked(live.state, live.rules, body.get("question"), lows)
                try:
                    got = live.thoughts.town_answer(j)
                except Unavailable as e:
                    return self.send_json({"error": str(e)}, 503)
                return self.send_json(got or {"error": "The chronicler found no words."}, 200 if got else 502)
            with live.lock:
                j = live.thoughts.asked(live.state, live.rules, str(body.get("bot") or ""), body.get("question"))
            if not j:
                return self.send_json({"error": "Nobody of that name lives here, or nothing was asked."}, 404)
            if j["asleep"]:
                return self.send_json({"error": f"{j['name']} is asleep. Ask again in the morning."}, 409)
            if live.sched.over_budget():
                return self.send_json({"error": "The chat model has written its share for this hour. Ask again in a while."}, 429)
            try:
                got = live.thoughts.answer(j)
            except Unavailable as e:
                return self.send_json({"error": str(e)}, 503)
            return self.send_json(got or {"error": f"{j['name']} found no words."}, 200 if got else 502)
        if path == "/api/play":                      # whoever watches the town leads one of its inhabitants: taking it by the hand, a choice for it, handing it back
            bid = str(body.get("bot") or "")
            with live.lock:
                s = live.state
                if not engine.since(live.rules, "play", s["tick"]):
                    return self.send_json({"error": "In this world nobody can be led."}, 409)
                was = (s.get("played") or {}).get("bot", "")
                if any(k in body for k in ("vote", "propose", "plea", "say", "end", "auto")) and not live.thoughts:
                    return self.send_json({"error": "Nobody in this town finds words: it runs without the Tiiny's chat model."}, 409)
                if any(k in body for k in ("vote", "propose", "plea")):      # their word to the assembly: the vote of the one they lead, a custom in their own words, the plea of the stranger they came as
                    meet = s.get("assembly")
                    if not meet or not meet.get("open"):
                        return self.send_json({"error": "The town is not gathered just now."}, 409)
                    ok = live.thoughts.floor_say("vote", body["vote"]) if "vote" in body else live.thoughts.floor_say("motion", body.get("propose")) if "propose" in body else live.thoughts.floor_say("plea", body.get("plea"))
                    live.led_seen = live.led_chose = time.monotonic()
                    return self.send_json({"ok": True} if ok else {"error": "Nothing was said."}, 200 if ok else 409)
                if "come" in body:                   # they come to the town as a stranger of their own making
                    if any(g.get("guest") == "stranger" for g in (s.get("guests") or {}).values()):
                        return self.send_json({"error": "A stranger is in the town already: one at a time."}, 409)
                    if not engine.since(live.rules, "strangers", s["tick"]):
                        return self.send_json({"error": "This world takes in no strangers."}, 409)
                    live.extra.append({"come": body["come"] if isinstance(body["come"], dict) else {}})
                    live.led_seen = live.led_chose = time.monotonic()
                    live.wake.set()
                    return self.send_json({"ok": True})
                if any(k in body for k in ("say", "end", "auto")):       # a talk of the one they lead: what it says, as they typed it; its end; or "find the words yourself"
                    if not was or bid != was or not live.thoughts:
                        return self.send_json({"error": "There is no talk of yours just now."}, 409)
                    ok = live.thoughts.hand_end() if body.get("end") else live.thoughts.hand_auto() if body.get("auto") else live.thoughts.hand_say(body.get("say"))
                    live.led_seen = live.led_chose = time.monotonic()
                    live.wake.set()
                    return self.send_json({"ok": True} if ok else {"error": "That cannot be said just now: the other one is still answering, or the talk is over."}, 200 if ok else 409)
                if "intent" not in body:             # take this one by the hand; or, without a name, let go
                    if bid and (bid not in s["bots"] or botlib.stage(s["bots"][bid], s["tick"], live.rules) == "child"):
                        return self.send_json({"error": "Nobody of that name can be led: a grown inhabitant of this town it has to be."}, 404)
                    if bid or was:
                        live.extra.append({"play": bid})
                        live.led_seen = time.monotonic()
                else:
                    if not was or bid != was:
                        return self.send_json({"error": "You are not leading that one."}, 409)
                    if (s.get("played") or {}).get("away"):
                        live.extra.append({"play": bid, "away": False})
                    cmd = {"bot": bid, "intent": str(body["intent"])[:60], "model": "you"}
                    if isinstance(body.get("spot"), list) and len(body["spot"]) == 2 and all(isinstance(v, (int, float)) for v in body["spot"]):
                        cmd["spot"] = [int(body["spot"][0]), int(body["spot"][1])]
                    live.extra.append(cmd)
                    live.led_seen = live.led_chose = time.monotonic()
            live.wake.set()
            return self.send_json({"ok": True})
        if path == "/api/dream":                     # a dream sent to one inhabitant: one a world day; it enters the world as a command like any other
            bid, text = str(body.get("bot") or ""), " ".join(str(body.get("text") or "").split())[:160]
            with live.lock:
                s, day = live.state, live.state["tick"] // live.rules["day"]
                if not engine.since(live.rules, "visions", s["tick"]):
                    return self.send_json({"error": "This world knows no sent dreams."}, 409)
                if bid not in s["bots"] or not text:
                    return self.send_json({"error": "Nobody of that name lives here, or the dream is empty."}, 404)
                if botlib.stage(s["bots"][bid], s["tick"], live.rules) == "child":
                    return self.send_json({"error": "Children dream their own dreams."}, 409)
                if s.get("visioned") == day or any("vision" in c for c in live.extra):
                    return self.send_json({"error": "The town has had its dream for today. Another one can be sent tomorrow."}, 409)
                live.extra.append({"bot": bid, "vision": text})
            live.wake.set()
            return self.send_json({"ok": True})
        if path in ("/api/deed", "/api/grant"):      # whoever watches does something to the town (rain, a clear sky, a gift by the fire, a sign), or answers a wish
            with live.lock:                          # with the deed it asked for: one a world day; it enters the world as a command like any other
                s = live.state
                if path == "/api/grant":
                    wish = next((x for x in engine.wishes(s, live.rules) if x["id"] == str(body.get("wish") or "")), None)
                    if not wish:
                        return self.send_json({"error": "That wish waits no longer."}, 404)
                    deed, what = engine.GRANTS[wish["kind"]]
                    cmd = {"grant": wish["id"]}
                else:
                    deed, what = str(body.get("deed") or ""), str(body.get("what") or "")
                    cmd = dict({"deed": deed}, **({"what": what} if what else {}))
                why = engine.deed_fits(s, live.rules, deed, what) or ("You have done your deed for today." if sum(1 for c in live.extra if "deed" in c or "grant" in c) >= engine.deeds_left(s, live.rules) else "")
                if why:
                    return self.send_json({"error": why}, 409)
                live.extra.append(cmd)
            live.wake.set()
            return self.send_json({"ok": True})
        if path == "/api/hard":                      # hard times switched on (some or many) or off, for this town, from now on (Settings)
            want = str(body.get("hard") or "")
            with live.lock:
                s = live.state
                if not engine.since(live.rules, "hard", s["tick"]) or want not in ("none", *live.rules["hard"]):
                    return self.send_json({"error": "This world knows no hard times."}, 409)
                if want == (s.get("hard") or "none"):
                    return self.send_json({"ok": True, "hard": want})
                live.extra.append({"hard": want})
            live.wake.set()
            return self.send_json({"ok": True, "hard": want})
        if path == "/api/paint":                     # one of them paints the town now (on the Tiiny's picture model: the town stands still for the few seconds it takes)
            if not live.thoughts:
                return self.send_json({"error": "Paintings are made on the Tiiny: this town runs without its chat model."}, 409)
            with live.lock:
                why = live.thoughts.paint_now(live.state, live.rules)
            if why:
                return self.send_json({"error": why}, 409)
            live.wake.set()
            return self.send_json({"ok": True})
        if path == "/api/voice/new" and live.thoughts:      # another voice for an inhabitant than the one it has
            bid = str(body.get("bot") or "")
            if bid not in live.state["bots"]:
                return self.send_json({"error": "Nobody of that name lives here."}, 404)
            live.thoughts.another_voice(bid)
            return self.send_json({"ok": True})
        if path == "/api/watching":                  # the page follows an inhabitant (it says so every few seconds): only then are passing thoughts written for it
            bid = str(body.get("bot") or "")
            mine, now = self.full(), time.time()
            if mine or now >= live.watched_here:      # (a watching device's word counts while this computer's own page follows nobody)
                live.watched = (bid, now + 30) if bid in live.state["bots"] else ("", 0.0)
                if mine:
                    live.watched_here = live.watched[1]
            return self.send_json({"ok": True})
        if path == "/api/listening":                 # the page has its sound on (it says so every few seconds): only then are voices made
            who, now = self.client_address[0], time.time()         # (kept for each device: one that switches its sound off doesn't silence another's)
            hearing = {k: v for k, v in live.hearing.items() if v > now and k != who}
            if body.get("on"):
                hearing[who] = now + 40
            live.hearing = hearing
            live.heard = max(hearing.values(), default=now - 1)
            return self.send_json({"ok": True})
        if path == "/api/settings" and live.sched:
            said = {}
            if isinstance(body.get("voices"), bool) and live.thoughts:
                said["voices"] = body["voices"]
                said["unloaded"] = live.sched.voices(body["voices"])
                live.record.set_setting("voices", body["voices"])
            if isinstance(body.get("paint"), bool):       # a painting at the end of each season, or only when asked for
                live.record.set_setting("paint", body["paint"])
                said["paint"] = body["paint"]
            if isinstance(body.get("budget"), int) and not isinstance(body.get("budget"), bool):
                live.sched.budget = said["budget"] = max(BUDGETS[0], min(BUDGETS[1], body["budget"]))
                live.record.set_setting("budget", said["budget"])
            for role, model in (body.get("models") or {}).items() if isinstance(body.get("models"), dict) else ():
                fits = [m["id"] for m in live.sched.overview()["fits"].get(role, [])]
                if role not in live.sched.roles or model not in fits:
                    return self.send_json({"error": f"The Tiiny has no such model for that: {model}"}, 400)
                gave = live.sched.set_model(role, model)
                live.record.set_setting("models", dict(live.record.setting("models", {}), **{role: model}))
                said.setdefault("models", {})[role] = model
                said["unloaded"] = said.get("unloaded", []) + gave
            live.wake.set()
            live.changed()
            return self.send_json(dict(said, ok=True))
        if path not in ("/api/release", "/api/resume") or not live.sched:
            return self.send_json({"error": "Not found"}, 404)
        if path == "/api/release":
            gave = live.sched.release()
            left = live.sched.left
            live.pause("The town has let go of the Tiiny. It goes on when you press Resume." + ("".join(
                f" {m.split('/')[-1]} stays loaded for now: {' and '.join(apps)} is working with it." for m, apps in sorted(left.items()))), "held")
            return self.send_json({"ok": True, "unloaded": gave, "left": left})
        live.sched.resume()
        live.wake.set()
        self.send_json({"ok": True})

    def take_in(self, host, length, name):
        """A world file sent to this computer: saved bit by bit (never more than it said it would be), then checked."""
        if length <= 0 or length > host_most(host):
            self.close_connection = True
            return self.send_json({"error": "That file is too large to be a world." if length > 0 else "Nothing was sent."}, 413 if length > 0 else 400)
        path, left = host.upload_path(), length
        try:
            with open(path, "wb") as f:
                while left > 0:
                    chunk = self.rfile.read(min(left, 1 << 20))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            if left:
                raise OSError("The file didn't arrive whole.")
            wid = host.adopt(path, name)
        except Exception as e:
            if os.path.exists(path):
                os.remove(path)
            if e.__class__.__name__ not in ("Refused", "OSError"):
                raise
            return self.send_json({"error": str(e)}, 400)
        self.send_json({"ok": True, "id": wid})

    def send_file(self, path, name):
        size = os.path.getsize(path)
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(size))
        self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with open(path, "rb") as f:
            while True:
                chunk = f.read(1 << 20)
                if not chunk:
                    break
                self.wfile.write(chunk)

    def do_GET(self):
        if not self.local():
            return self.send_json({"error": "This page only answers under this computer's own address or name."}, 403)
        url = urllib.parse.urlsplit(self.path)
        if url.path.startswith("/api/") and self.foreign():
            return self.send_json({"error": "Only this page may ask that."}, 403)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
        host = self.server.host
        live = host.live
        try:
            if url.path == "/":
                return self.static("index.html")
            if url.path == "/book":         # the chronicle as a book: a page of its own, that prints well
                return self.static("book.html")
            if url.path.startswith("/static/"):
                return self.static(url.path[len("/static/"):])
            if url.path == "/api/app":
                mine = self.full()                   # (this computer, or a town open to all: everything; another device: a look)
                return self.send_json({"version": VERSION, "engine": engine.ENGINE, "world": host.open_id if live else getattr(host, "changing", None), "name": live.state["name"] if live else "",
                                       "worlds": hasattr(host, "worlds"), "you": "host" if mine else "guest", "open": bool(self.server.open), "hosted": bool(self.server.hosted),
                                       "container": bool(self.server.container), "port": self.server.server_address[1],
                                       "addresses": net.addresses() if mine and self.server.hosted and not self.server.container else []})
            if hasattr(host, "worlds"):
                if url.path == "/api/worlds":
                    return self.send_json({"worlds": host.worlds(), "open": host.open_id, "folder": host.data if self.full() else "", "version": VERSION})      # (where the files lie is this computer's own business)
                if url.path == "/api/preview":       # the world a spec would make: for the world maker, and for the picture behind the welcome
                    try:
                        spec = json.loads(q.get("spec") or "{}")
                    except ValueError:
                        spec = {}
                    return self.send_json(host.preview(spec))
                if url.path == "/api/setup":         # where things stand with the Tiiny, and whether it has what a town needs
                    if not self.full():              # (the Tiiny is set up from this computer; a watching device's page never asks)
                        return self.send_json({"error": WATCHING, "watching": True}, 403)
                    st = host.setup.status()
                    return self.send_json({"status": st, "models": host.setup.models() if st["state"] == "ok" else None})
                if url.path == "/api/worlds/export":
                    if not self.full():              # a world's file holds everything the town ever said: for this computer only
                        return self.send_json({"error": WATCHING, "watching": True}, 403)
                    try:
                        path, name = host.export(q.get("id", ""))
                    except Exception as e:
                        if e.__class__.__name__ != "Refused":
                            raise
                        return self.send_json({"error": str(e)}, 404)
                    try:
                        return self.send_file(path, name)
                    finally:
                        os.remove(path)
            if live is None:
                return self.send_json({"error": "No world is open.", "lobby": True}, 409)
            day = live.rules["day"]
            if url.path == "/api/world":
                s, r = live.state, live.rules
                return self.send_json({"name": s["name"], "seed": s["seed"], "size": s["size"], "rows": s["rows"], "center": s["center"], "first": live.record.first_tick(),
                                       "last": s["tick"], "day": day, "night": r["night"], "seasons": r["seasons"], "season_days": r["season_days"],
                                       "first_season": r.get("first_season", 0), "play": bool(engine.since(r, "play", s["tick"])), "carry": r["carry"], "carry_food": r.get("carry_food", 8), "life": r["life"], "buildings": r["buildings"],
                                       "weather": (r.get("weather") or {}).get("kind", "none"), "wolves": (r.get("wolves") or {}).get("kind", "none"), "block": (r.get("marks") or {}).get("block", 8), "older": bool(getattr(live, "changed_engine", False)), "older_from": getattr(live, "came_from", None),
                                       "hard": s.get("hard") or "none" if engine.since(r, "hard", s["tick"]) else None,
                                       "look": engine.look_of(s, r), "founded": s.get("founded"),
                                       **live.status()})
            if url.path == "/api/frame":
                then = self.at(q)
                now = then["tick"] >= live.state["tick"]
                return self.send_json(frame(then, live.rules, nodes=q.get("nodes") == "1", mind=live.mind if now else Mind.of(live.record, then["tick"], then["tick"])))
            if url.path == "/api/frames":   # a stretch of the past, replayed once and sampled
                start = max(live.record.first_tick(), int(q.get("from", 0)))
                every, n = max(1, min(1440, int(q.get("every", 1)))), max(1, min(240, int(q.get("n", 60))))
                mind = Mind.of(live.record, start, start + n * every)
                if every % SNAP_EVERY == 0:     # whole hours apart: the copies the world keeps of itself, nothing is played again
                    return self.send_json({"frames": [frame(s, live.rules, mind=mind) for s in live.record.copies(start, n, every // SNAP_EVERY) if s["tick"] <= live.state["tick"]]})
                return self.send_json({"frames": [frame(s, live.rules, mind=mind) for s in live.record.walk(start, n, every)]})
            if url.path == "/api/film":     # the past in the copies that are kept, one a world hour: for the film of the town so far
                n, every = max(1, min(48, int(q.get("n", 24)))), max(1, min(24, int(q.get("every", 1))))
                frames = [frame(s, live.rules, nodes=True) for s in live.record.copies(max(live.record.first_tick(), int(q.get("from", 0))), n, every)]
                return self.send_json({"frames": frames, "last": live.state["tick"]})
            if url.path == "/api/bot":
                state = self.at(q)
                bid, t = q.get("id", ""), state["tick"]
                part = q.get("part", "")
                if part == "diary":
                    return self.send_json({"diary": story.diary(live.record, bid, t, 12, day), "passing": story.passing(live.record, bid, t, day)})
                if part == "talks":
                    return self.send_json({"talks": story.bot_talks(live.record, bid, t, 6, day)})
                if part == "life":
                    return self.send_json(story.life(live.record, bid, t))
                if part == "mind":
                    return self.send_json({"choices": [e for e in live.record.events(max(0, t - day), t, kinds=["choose"], bot=bid, own=True, limit=12) if e.get("odds")][::-1],
                                           "memories": Memory(live.record).recent(bid, t, limit=10)})
                card = bot_card(state, live.rules, bid)
                if card.get("gone"):               # whoever has died: the life the stone stands for
                    card["gone"].update(saga=story.saga(live.record, bid, t), life=story.life(live.record, bid, t),
                                        bio=next((e["text"] for e in reversed(live.record.events(0, t, kinds=["bio"], bot=bid, own=True, limit=40))), ""))
                if card.get("id"):
                    last = [e for e in live.record.events(max(0, t - day), t, kinds=["choose"], bot=bid, own=True, limit=6) if e.get("odds")]
                    card["choice"] = last[-1] if last else None
                    card["saga"] = story.saga(live.record, bid, t)
                    thinks = story.thinks(live.record, bid, t)
                    for other in card["bonds"]:
                        other["thinks"] = thinks.get(other["id"], {}).get("text", "")
                return self.send_json(card)
            if url.path == "/api/story":     # the town's story between two moments, as cards
                end = self.upto(q)
                start = int(q["from"]) if q.get("from", "").isdigit() else end - end % day
                now = int(q["now"]) if q.get("now", "").isdigit() else live.state["tick"]
                return self.send_json({"from": start, "to": end, "cards": story.cards(live.record, start, end, thoughts=q.get("thoughts") == "1", upto=min(now, live.state["tick"]))})
            if url.path == "/api/book":      # (with what the town has made its own: the names of its years, its song, its stone)
                ours = story.culture(live.record, live.state, live.rules)
                return self.send_json(dict(story.book(live.record, live.rules, engine.names(live.state), live.state["tick"]), name=live.state["name"], seed=live.state["seed"],
                                           years={str(y["n"]): y["name"] for y in ours.get("years") or []}, song=ours.get("song") or [], stone=ours.get("stone") or [], day=live.rules["day"]))
            if url.path == "/api/away":      # (8.3) what happened while whoever looks was away: the headlines, weightiest first, and the chronicle of those days
                end = self.upto(q)
                start = max(live.record.first_tick(), int(q["from"])) if q.get("from", "").isdigit() else max(0, end - day)
                return self.send_json(story.away(live.record, live.state, live.rules, start, end))
            if url.path == "/api/pins":
                return self.send_json({"pins": story.pins(live.record, live.record.first_tick(), live.state["tick"])})
            if url.path == "/api/place":         # one of the land's places, as the town knows it
                return self.send_json(story.place(live.record, self.at(q), live.rules, q.get("id", "")))
            if url.path == "/api/building":
                return self.send_json(story.building(live.record, self.at(q), live.rules, q.get("id", "")))
            if url.path == "/api/tiiny":     # who thinks for the town, what the device is doing, and what was asked of it
                rec, today = live.record, time.localtime()
                midnight = int(time.mktime(today[:3] + (0, 0, 0) + today[6:]) // 3600)
                return self.send_json({"minds": "tiiny" if live.sched else "stand-in", "status": live.status(), "look": live.sched.overview() if live.sched else None,
                                       "used": rec.used(), "today": rec.used(midnight), "hours": rec.used_by_hour(24), "recent": rec.asks(40)})
            if url.path == "/api/voice":     # the sound of a line: one that was just spoken (kept for the latest only), or one of the past, spoken now
                try:
                    data = self.spoken(live, q)
                except Unavailable as e:
                    return self.send_json({"error": str(e)}, 503)
                if not data:
                    return self.send_json({"error": "That line's sound is no longer kept."}, 404)
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return self.wfile.write(data)
            if url.path == "/api/ask":       # one exchange with a model, word for word
                if q.get("n", "").isdigit():
                    got = live.record.ask(n=int(q["n"]))
                else:
                    got = live.record.ask(bot=q.get("bot", ""), purposes=[p for p in q.get("purpose", "choice").split(",") if p][:6], tick=int(q.get("tick", 0)))
                return self.send_json(got or {})
            if url.path == "/api/history":   # the town at the start of each of its days, up to a moment
                return self.send_json({"days": live.record.days(day, int(q["t"]) if q.get("t", "").isdigit() else None)})
            if url.path == "/api/town":      # what the town has agreed on and put by, now or then
                return self.send_json(story.town(live.record, self.at(q), live.rules))
            if url.path == "/api/families":  # everyone who has lived here, by generation, with whom each was a pair and whose child each is: now or then
                return self.send_json(story.families(live.record, self.at(q), live.rules))
            if url.path == "/api/culture":   # what the town has made its own: its song, its stone, its years, its feasts, its paintings; now or then
                out = story.culture(live.record, self.at(q), live.rules)
                if live.thoughts:
                    st = live.thoughts.status()
                    out.update(painter=live.thoughts.paints(), painting=st["painting"], paint_why=st["paint_why"])
                return self.send_json(dict(out, seasons=bool(live.record.setting("paint", True)), writes=bool(live.thoughts)))
            if url.path == "/api/picture":   # one of the town's paintings, by its number
                data = live.record.picture(int(q["n"])) if q.get("n", "").isdigit() else b""
                if not data:
                    return self.send_json({"error": "There is no such painting."}, 404)
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg" if data[:3] == b"\xff\xd8\xff" else "image/webp" if data[:4] == b"RIFF" else "image/png")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "private, max-age=86400")
                self.end_headers()
                return self.wfile.write(data)
            if url.path == "/api/sky":       # what the town makes of whoever watches it, what it asks for, and what can be done to it from outside: now or then
                return self.send_json(story.sky(live.record, self.at(q), live.rules))
            if url.path == "/api/options":   # for whoever leads an inhabitant: what it is at, and what it could do now (the world's own list, the one a model reads)
                with live.lock:
                    s, bid = live.state, q.get("bot") or engine.led(live.state) or (live.state.get("played") or {}).get("bot", "")
                    bot = s["bots"].get(bid)
                    if not bot:
                        mine = next((g for g in (s.get("guests") or {}).values() if g.get("yours")), None)      # the stranger whoever watches the town came as, until the town has answered
                        return self.send_json({"bot": "", "led": engine.led(s), "options": [], "floor": live.thoughts.floor_state() if live.thoughts else None,
                                               "guest": {"id": mine["id"], "name": mine["name"], "here": bool(mine.get("here")), "leaving": bool(mine.get("leaving"))} if mine else None})
                    if self.full():                  # (the page of whoever leads is there; a watching device's look says nothing about that)
                        live.led_seen = time.monotonic()
                    task = bot["task"]
                    opts = engine.options(s, live.rules, bid) if engine.free(bot) else []
                    return self.send_json({"bot": bid, "led": engine.led(s), "away": bool((s.get("played") or {}).get("away")), "free": engine.free(bot), "t": s["tick"],
                                           "doing": {"kind": task["kind"], "arg": task.get("arg", ""), "moving": bool(task.get("path")), "left": int(task.get("left", 0))} if task else None,
                                           "hand": live.thoughts.hand_state() if live.thoughts and engine.led(s) == bid else None,
                                           "floor": live.thoughts.floor_state() if live.thoughts else None, "gathered": bool((s.get("assembly") or {}).get("open")) and engine.attending(s, bot),
                                           "talking": bool(bot.get("pause")) or bool(task and task["kind"] in ("talk", "give") and task.get("met")), "options": [{k: o[k] for k in ("id", "text", "group", "short", "spot", "place") if o.get(k) is not None} for o in opts]})
            if url.path == "/api/progress":  # what the town has reached, as a tree: the stages, and branch by branch what is done, under way, possible and locked; now or then
                return self.send_json(progress.tree(live.record, self.at(q), live.rules))
            if url.path == "/api/events":
                end = self.upto(q)
                kinds = [k for k in q.get("kinds", "born,died,built,day,meet,say,custom,named").split(",") if k]
                return self.send_json({"events": live.record.events(int(q.get("from") or max(0, end - 3 * day)), end, kinds=kinds, limit=int(q.get("limit", 200)))})
            if url.path == "/api/stream":
                return self.stream()
            self.send_json({"error": "Not found"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except sqlite3.Error:                         # the world was closed while this was being answered
            self.send_json({"error": "That world has just been closed.", "lobby": True}, 409)
        except (ValueError, KeyError) as e:
            self.send_json({"error": f"Bad request: {e}"}, 400)

    def spoken(self, live, q):
        """The sound for /api/voice, or None. With `bot` and `t` it is a line of the past: the voice model speaks it
        now, in the voice its speaker had then (raises Unavailable when the town has no voice at the moment)."""
        if not live.thoughts:
            return None
        if "key" in q:
            return live.thoughts.voices.get(q["key"])
        bid, sample = q.get("bot", ""), q.get("sample") == "1"          # `sample`: not a line it said, but how it sounds
        t = live.state["tick"] if sample else int(q.get("t", -1))
        key = f"{bid}@{'sample' if sample else t}"
        if key in live.thoughts.voices:
            return live.thoughts.voices[key]
        said = [{"text": society.SAMPLE}] if sample else live.record.events(t, t, kinds=["say"], bot=bid, own=True, limit=4)
        if not said:
            return None
        if "voice" not in live.sched.roles:
            raise Unavailable("This town's voices are switched off (Settings).", "model")
        who = self.at({"t": str(t)})["bots"].get(bid)
        if not who:
            return None
        live.sched.ready()                 # not while the Tiiny works for someone else, or the town has let go of it
        voice = live.thoughts.voice(bid, society.voice_how(who, botlib.stage(who, t, live.rules), live.thoughts.takes.get(bid, 0)))
        if sample and voice["kind"] == "copied":
            data = voice["wav"]            # the very sample its voice is copied from
        else:
            data = live.sched.speak(said[-1]["text"], voice, bid)
        live.thoughts.keep_voice(key, data)
        return data

    def upto(self, q) -> int:
        return int(q["to"]) if q.get("to", "").isdigit() else int(q["t"]) if q.get("t", "").isdigit() else self.server.host.live.state["tick"]

    def at(self, q):
        live = self.server.host.live
        if q.get("t") in (None, "", "live") or int(q["t"]) >= live.state["tick"]:
            with live.lock:
                return json.loads(json.dumps(live.state))
        return live.record.state_at(int(q["t"]))

    def static(self, name):
        path = (STATIC / name).resolve()
        if STATIC not in path.parents or not path.is_file():
            return self.send_json({"error": "Not found"}, 404)
        data = path.read_bytes()
        kind = "text/javascript" if path.suffix == ".js" else mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", kind + ("; charset=utf-8" if path.suffix in (".html", ".js", ".css", ".json") else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def stream(self):
        """The living world, a frame per tick, as server-sent events."""
        live = self.server.host.live
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        seen, heard = -1, live.newsn
        while not live.stopping:
            with live.cond:
                live.cond.wait_for(lambda: live.version != seen or live.stopping, timeout=15)
                fresh, seen = live.version != seen, live.version
            if fresh:
                with live.lock:
                    data = frame(live.state, live.rules, mind=live.mind)
                    data["events"] = [e for n, e in live.news if n > heard]      # everything since the last frame this listener was sent, also of ticks it was not shown
                    heard = live.newsn
                data.update(live.status())
                self.wfile.write(b"data: " + json.dumps(data, separators=(",", ":")).encode() + b"\n\n")
            else:
                self.wfile.write(b": waiting\n\n")
            self.wfile.flush()
            if fresh and live.passing:
                time.sleep(0.08)           # a night that passes quickly: a dozen pictures a second are plenty


class Live:
    """The living world and the thread that turns it. With minds on the Tiiny (`sched` given), the world stands still
    whenever they can't answer, says why, and tries again by itself."""

    RETRY = 2.0      # seconds between tries while the world waits for the Tiiny

    def __init__(self, town, pace=2.0, sched=None, thoughts=None):
        self.town, self.record, self.state, self.rules = town, town.record, town.state, town.rules
        self.pace, self.sched, self.thoughts = pace, sched, thoughts
        self.auto = bool(self.record.setting("auto", False))      # the town chooses its own speed (the viewer's choice, kept with the world)
        self.quick = bool(self.record.setting("quick", True))     # quiet nights pass quickly
        self.tempo, self.passing = pace, False                    # what a tick takes just now, and whether a night is passing
        self.brisk, self.weighed = BRISK, time.monotonic()        # the town's own speed between scenes (it eases off where its minds cannot keep up), and when that was last looked at
        self.news, self.newsn = collections.deque(maxlen=800), 0  # what the page hears of as it happens: (number, event), so that no listener misses one
        self.lock, self.cond, self.wake = threading.Lock(), threading.Condition(), threading.Event()
        self.version = 0
        self.paused, self.why, self.kind, self.stopping = False, "", "", False
        self.hold = False            # paused by whoever watches: the world waits, the models stay where they are
        self.extra = []              # commands of whoever watches (a dream sent to someone, a choice for the one they lead): carried out with the next turn, and recorded like any other
        self.led_seen = self.led_chose = time.monotonic()         # when the page of whoever leads an inhabitant last asked what it could do, and last chose for it
        self.led_idle = None                                      # since when the led one has stood with nothing to do
        self.heard = 0.0             # until when someone is known to be listening with the sound on
        self.hearing = {}            # ... and which devices said so, each until when
        self.watched = ("", 0.0)     # the inhabitant someone is following, and until when that is known
        self.watched_here = 0.0      # ... and until when this computer's own page said so (its word goes before a watching device's)
        self.mind = Mind(self.record)
        last = self.record.last_tick()
        self.mind.take(self.record.events(max(0, last - THOUGHTS), last, kinds=list(MINDED), limit=400))
        if thoughts:
            thoughts.hear = lambda: time.time() < self.heard
            thoughts.pace = lambda: self.tempo
            thoughts.watched = lambda: self.watched[0] if time.time() < self.watched[1] else ""

    def status(self) -> dict:
        out = {"paused": self.paused, "why": self.why, "why_kind": self.kind, "minds": "tiiny" if self.sched else "stand-in", "file_mb": round(self.record.size() / 1e6, 1),
               "seconds_per_tick": self.tempo, "pace": self.pace, "auto": self.auto, "brisk": self.brisk, "quick": self.quick, "passing": self.passing,
               "hold": self.hold, "voices": bool(self.sched and "voice" in self.sched.roles), "paint": bool(self.record.setting("paint", True)), "mode": getattr(self, "mode", "decisions" if self.sched and not self.thoughts else "tiiny" if self.sched else "stand-in")}
        if self.sched:
            out["tiiny"] = self.sched.status()
        if self.thoughts:
            out["thoughts"] = self.thoughts.status()
        if hasattr(self.town.minds, "waits"):      # how long they stand waiting for their choices (minds on the Tiiny)
            out["choices"] = self.town.minds.waits()
        return out

    def changed(self):
        with self.cond:
            self.version += 1
            self.cond.notify_all()

    def speed(self) -> float:
        """What the next tick takes, in seconds. While the whole town sleeps and nothing stirs, a night passes quickly
        (unless that is switched off; and not while the thought layer still has something to write: it is given its
        time). Otherwise the pace the viewer set, or, where the town chooses its own speed, unhurried while there is
        something to hear or to fear and brisk in between."""
        with self.lock:
            asleep = self.quick and engine.all_asleep(self.state, self.rules)
            scene = self.auto and not asleep and engine.scene(self.state, self.rules)
        self.passing = bool(asleep and (not self.thoughts or self.thoughts.idle()))
        self.tempo = QUICK if self.passing else (UNHURRIED if scene else self.eased()) if self.auto else self.pace
        mine = self.state["bots"].get(engine.led(self.state))
        if mine and engine.free(mine) and not self.passing:       # the one who is led stands and waits for its choice: the town goes at the usual speed meanwhile
            self.tempo = max(self.tempo, UNHURRIED)
        return self.tempo

    @staticmethod
    def mix(commands, extra) -> list:
        """What the minds want done and what whoever watches asked for, as one list for this minute. A choice of
        theirs for the one they lead stands instead of a choice the minds made for it in the same minute (they were
        away, and are back with this very choice)."""
        mine = {c.get("bot") for c in extra if "intent" in c} | {c["play"] for c in extra if c.get("play") and not c.get("away")}       # (and whoever is taken by the hand in this minute is not also sent off by the minds)
        return [c for c in extra if "play" in c] + [c for c in commands if not ("intent" in c and c.get("bot") in mine)] + [c for c in extra if "play" not in c]

    def absent(self):
        """Whoever leads an inhabitant and has gone away (the page closed, or nothing chosen for a good while with the
        inhabitant standing idle) leaves it to itself: it goes on in character, and is theirs again at their next
        choice. Said to the world as a command, so that the past plays the same."""
        played = self.state.get("played") or {}
        bot = self.state["bots"].get(played.get("bot", ""))
        if not bot or played.get("away") or any("play" in c for c in self.extra):
            return
        now = time.monotonic()
        self.led_idle = (self.led_idle or now) if engine.free(bot) else None
        if now - self.led_seen > GONE or (self.led_idle and now - max(self.led_idle, self.led_chose) > IDLE):
            self.extra.append({"play": played["bot"], "away": True})
            self.led_idle = None

    def eased(self) -> float:
        """The pace of a town that chooses its own speed, between scenes: four times the usual one, or as much slower as
        keeps its inhabitants from standing long for their choices (see WAIT). Looked at every few seconds and changed
        by a third of the way each time, so that the town's pace does not lurch."""
        now = time.monotonic()
        if now - self.weighed >= LOOK and hasattr(self.town.minds, "waits"):
            self.weighed = now
            w = self.town.minds.waits(span=3 * LOOK)
            if w["n"] >= 6:                                   # the pace at which what they wait now would be WAIT world minutes
                self.brisk += (min(UNHURRIED, max(BRISK, w["median"] / WAIT)) - self.brisk) / 3
            elif not w["n"] and not w["waiting"]:             # (nobody chose anything lately: no reason to hold back)
                self.brisk += (BRISK - self.brisk) / 3
            self.brisk = BRISK if self.brisk < BRISK * 1.02 else round(self.brisk, 3)
        return self.brisk

    def pause(self, why, kind=""):
        if (self.paused, self.why) != (bool(why), why):
            self.paused, self.why, self.kind = bool(why), why, kind if why else ""
            self.changed()

    def stop(self):
        self.stopping = True
        if hasattr(self.town.minds, "close"):
            self.town.minds.close()          # (nobody is asked for a choice any more)
        self.wake.set()
        self.changed()

    def run(self):
        nxt = time.monotonic()
        while not self.stopping:
            began = time.monotonic()
            if self.hold:
                self.pause("You paused the town.", "pause")
                self.wake.wait(30)
                self.wake.clear()
                nxt = time.monotonic()
                continue
            try:
                commands = self.town.think(began + self.tempo * 0.85)      # with minds on the Tiiny this is where the time goes (but no longer than this minute lasts: a choice that takes longer is made beside the world); the world isn't locked meanwhile
            except Unavailable as e:
                self.pause(str(e), e.kind)
                self.wake.wait(self.RETRY)
                self.wake.clear()
                nxt = time.monotonic()
                continue
            except Exception:
                traceback.print_exc(file=sys.stderr)
                self.pause("Something went wrong in the town's minds. It tries again; the details are where Tiiny People was started.", "error")
                self.wake.wait(5 * self.RETRY)
                self.wake.clear()
                nxt = time.monotonic()
                continue
            if self.stopping:
                break
            self.pause("")
            with self.lock:
                self.absent()
                extra, self.extra = self.extra, []
                self.town.apply(self.mix(commands, extra))
                self.mind.take(self.town.last_events)
                for e in self.town.last_events:
                    if e["k"] in NEWS:
                        self.newsn += 1
                        self.news.append((self.newsn, e))
            pace = self.speed()
            self.changed()
            now = time.monotonic()
            nxt = max(nxt + pace, now - 2 * pace)     # fell behind (slow answers, or the computer slept): two ticks are made up for, no more,
            delay = max(nxt - now, pace / 2 - (now - began))      # and at twice the pace at most: a town that lurches is no town to watch
            if delay > 0:
                self.wake.wait(delay)
                self.wake.clear()


class One:
    """A host with a single world that is already there: for tests, and wherever no folder of worlds is wanted."""

    def __init__(self, live):
        self.live, self.open_id = live, "world"


def host_most(host) -> int:
    from . import host as hosts
    return hosts.MOST_UPLOAD


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        """Bind as the standard server does, but without asking the network for this computer's full name. The
        standard one asks at every start (`socket.getfqdn`), for a variable nothing here reads; for a server that
        listens on every address the question is about the computer's own name, and where nobody answers for that
        name the start waits for it."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def serve(what, port: int = 8780, bind: str = "127.0.0.1", open: bool = False, names=(), near=None):
    """The web server for a host (host.Host), or for one living world. `bind`: the address it listens on ("" for every
    address of this computer: the page is on the network). `open`: other devices may do what this computer may.
    `names`: other names this computer is reached by. `near`: who counts as this computer (net.near; tests say
    otherwise to be "another device")."""
    httpd = Server((bind, port), Handler)
    httpd.open, httpd.near = bool(open), near or net.near
    httpd.hosted = not (bind.startswith("127.") or bind in ("localhost", "::1"))
    httpd.names = {str(n).strip().lower() for n in names if str(n).strip()} | net.own_names()
    httpd.container = bool(os.environ.get("TIINY_PEOPLE_CONTAINER"))
    httpd.host = what if hasattr(what, "open_id") else One(what)
    return httpd
