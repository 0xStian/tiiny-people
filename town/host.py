"""Everything a running Tiiny People holds: the folder its worlds are kept in, the one that is open, how new ones are made,
and how a world leaves this computer and comes back (a backup is the world's own file, copied while it runs).

One world is open at a time. Opening another closes the first: its minds stop, the models the town loaded on the
Tiiny are given back, its file is closed.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import threading
import time
from pathlib import Path

from . import bots as botlib
from . import engine, mapgen, minds, places, record, runner, scheduler, server, society, tiiny
from . import setup as setups

RULES = json.loads((Path(__file__).resolve().parent / "rules.json").read_text())
MINDS = ("tiiny", "decisions", "stand-in")
LIVES = {       # how long a life is, in world days: grown up, old, the most; and how long two wait before another child
    "short": {"adult_days": 8, "old_days": 70, "max_days": 100, "cooldown_days": 4, "min_bond": 0.35},
    "normal": None,
    "long": {"adult_days": 112, "old_days": 1120, "max_days": 1680, "cooldown_days": 28, "min_bond": 0.5},
}
LAND = {        # how much the land gives: how thick things grow, how fast they grow back, what a walk turns up, what each founder carries
    "scarce": {"density": 0.6, "regrow": 1.5, "forage": 0.6, "food_each": 2},
    "normal": None,
    "plenty": {"density": 1.4, "regrow": 0.7, "forage": 1.3, "food_each": 6},
}
WEATHER = {     # how much the sky asks of a town: how often it rains and storms, how hard the cold bites, how much a storm undoes
    "none": None,
    "gentle": {"wet": -0.06, "cold": 0.5, "storm": 0.5},
    "usual": {"wet": 0.0, "cold": 1.0, "storm": 1.0},
    "harsh": {"wet": 0.06, "cold": 1.6, "storm": 1.5},
}
MOST_UPLOAD = 2 * 1024 ** 3      # a world file larger than this isn't taken in
NEEDED = {"meta", "snapshots", "commands", "events"}


def data_home(base: str = None) -> tuple:
    """The folder the worlds are kept in when none is named: `tiiny-people` in the user's data folder. Until 6.0 the
    program was called Terrarium and the folder `terrarium`: a folder of that name is renamed, once, with everything
    in it (the worlds, what this computer prefers, the trash). Not while a town is open in it (an older version is
    still running: its files would move from under it): then the old folder is used as it is. Returns (the folder,
    a line that says what was done or why not; "" when there is nothing to say)."""
    base = base or os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    new, old = os.path.join(base, "tiiny-people"), os.path.join(base, "terrarium")
    if os.path.isdir(new) or not os.path.isdir(old):
        return new, ""
    try:
        if any(f.endswith("-shm") for f in os.listdir(old)):       # (a world's file has that beside it while a program has it open)
            return old, f"your worlds are still in {old}: a town is open there. Stop the program that runs it, and they move to {new} at the next start."
        os.rename(old, new)
    except OSError as e:
        return old, f"your worlds stay in {old}: the folder could not be renamed ({e.__class__.__name__})."
    return new, f"your worlds have moved with the program's new name: {old} is {new} now."


class Refused(Exception):
    """Something asked of the host can't be done; str() says why, in words for the page."""


def slug(name: str) -> str:
    """A file name for a world's name: letters, digits, - and _."""
    s = re.sub(r"[^a-z0-9_-]+", "-", str(name or "").lower()).strip("-_")[:40]
    return s or "world"


def known(wid) -> bool:
    """Can this be a world's id? New worlds get tidy ones (slug); a world made by an early version may have capitals."""
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{1,60}", str(wid or "")))


def _part(value, least, most, usual):
    try:
        return max(least, min(most, type(usual)(value)))
    except (TypeError, ValueError):
        return usual


def rules_for(spec: dict) -> dict:
    """The rules of a new world, from what its maker chose (everything optional; unknown choices are the usual ones)."""
    spec = spec if isinstance(spec, dict) else {}
    r = json.loads(json.dumps(RULES))
    m = spec.get("map") if isinstance(spec.get("map"), dict) else {}
    r["map"] = {"size": _part(m.get("size"), 32, 96, 64), "water": _part(m.get("water"), 0.0, 1.0, 0.5), "forest": _part(m.get("forest"), 0.0, 1.0, 0.5),
                "rock": _part(m.get("rock"), 0.0, 1.0, 0.5), "shape": m.get("shape") if m.get("shape") in mapgen.SHAPES else "valley"}
    if r.get("land") and not spec.get("classic"):          # a world made from 8.0 on: land of its own, founders who choose where to settle, a town that grows its own way
                               # ("classic": a world made the way it was before 8.0, for the checks of what came before; the world maker never asks for it)
        r["start"]["land"] = True
        if m.get("climate") in r["land"]["climates"]:
            r["map"]["climate"] = m["climate"]          # (else the seed chooses one)
    n = r["start"]["bots"] = _part(spec.get("bots"), 2, 16, 10)
    founders = []
    for f in (spec.get("founders") if isinstance(spec.get("founders"), list) else [])[:n]:
        f = f if isinstance(f, dict) else {}
        one = {}
        if isinstance(f.get("roll"), int) and 0 < f["roll"] < 100000:
            one["roll"] = f["roll"]
        if engine.clean_name(f.get("name"), 14):
            one["name"] = engine.clean_name(f.get("name"), 14)
        if isinstance(f.get("traits"), dict):
            one["traits"] = {t: _part(v, 0.0, 1.0, 0.5) for t, v in f["traits"].items() if t in botlib.TRAITS}
        if f.get("sex") in botlib.SEXES:
            one["sex"] = f["sex"]
        founders.append(one)
    r["start"]["founders"] = founders
    r["start"]["custom"] = " ".join(str(spec.get("custom") or "").split())[:160]
    r["first_season"] = r["seasons"].index(spec["season"]) if spec.get("season") in r["seasons"] else 0
    r["season_days"] = _part(spec.get("season_days"), 2, 28, 7)
    life = LIVES.get(spec.get("life"))
    if life:
        r["life"] = {k: life[k] for k in ("adult_days", "old_days", "max_days")}
        r["child"].update(cooldown_days=life["cooldown_days"], min_bond=life["min_bond"])
    land = LAND.get(spec.get("land"))
    if land:
        for node in r["nodes"].values():
            node["density"] = round(node["density"] * land["density"], 3)
            node["regrow"] = int(node["regrow"] * land["regrow"])
        r["forage"] = round(r["forage"] * land["forage"], 3)
        r["start"]["food_each"] = land["food_each"]
    if spec.get("hard") in (r.get("hard") or {}):
        r["start"]["hard"] = spec["hard"]          # hard times: fevers and calamities (see engine.hard); a choice that can be changed later in Settings
    if spec.get("wolves") == "none":
        r.pop("wolves", None)            # a land without wolves
    elif spec.get("wolves") in ("shy", "bold"):
        r["wolves"]["kind"] = spec["wolves"]
    kind = spec.get("weather") if spec.get("weather") in WEATHER else "usual"
    if WEATHER[kind] is None:
        r.pop("weather", None)           # a world under a sky that never changes
    else:
        r["weather"] = dict(WEATHER[kind], kind=kind)
    return r


def seed_of(spec) -> int:
    seed = spec.get("seed") if isinstance(spec, dict) else None
    if isinstance(seed, int) and not isinstance(seed, bool) and 0 <= seed < 2 ** 53:
        return seed
    return int.from_bytes(os.urandom(4), "big")


def preview(spec: dict) -> dict:
    """The world a spec would make, without making it: its land, its founders, and what its land holds within a
    creature's reach of the middle (with a warning where that is too little to build a town on)."""
    rules, seed = rules_for(spec), seed_of(spec)
    name = engine.clean_name((spec or {}).get("name"), 40) or "A new town"
    state = engine.new_world(seed, rules, name)
    arriving = state.get("arriving")
    if arriving and arriving["sites"]:          # (what lies near is what lies near the best of the places they may choose)
        state = dict(state, center=list(arriving["sites"][0]["pos"]))
    dist, _ = engine.reach(state, rules, state["center"])
    w = state["size"][0]
    near, all_ = {}, {}
    for key, node in state["nodes"].items():
        x, y = (int(v) for v in key.split(","))
        gives = rules["nodes"][node["kind"]]["gives"]
        all_[node["kind"]] = all_.get(node["kind"], 0) + 1
        if dist[y * w + x] >= 0:
            near[gives] = near.get(gives, 0) + 1
    warn = []
    if not near.get("stone"):
        warn.append("No stone within reach of the middle: no store, well or workshop can be built.")
    elif near["stone"] < 4:
        warn.append("Very little stone within reach: stores and wells will take long.")
    if not near.get("wood"):
        warn.append("No wood within reach of the middle: nothing can be built.")
    if near.get("food", 0) < 8:
        warn.append("Little to eat within reach: the first days will be hungry.")
    lacks = [w for w, res in (("reeds for cloth", "reeds"), ("clay for bricks", "clay"), ("ore for iron", "ore")) if res in rules["nodes"] and not near.get(res)]
    if lacks:
        warn.append(f"No {' and no '.join(lacks)} within reach of the middle: the town will have to do without, or go far for it.")
    site = engine._bridge_site(state, rules)          # is there water worth a bridge: land beyond it, or a long way round?
    t = state["tick"]
    climate = (state.get("land") or {}).get("climate")
    sheep = len(engine._beasts(state, "sheep"))
    if arriving and arriving["sites"]:          # (in a world of 8.0 the wild sheep are put out when the founders have settled: as many as if they settle at the first place)
        import copy
        then = copy.deepcopy(state)
        engine._found_town(then, rules, {"settle": 0, "votes": {}})
        sheep = len(engine._beasts(then, "sheep"))
    return {"seed": seed, "bridge": {"to": site["to"], "span": len(site["span"]), "saves": site["saves"], "far": site["far"]} if site else None,
            "climate": dict(rules["land"]["climates"][climate], key=climate) if climate else None,
            "sites": [{"pos": s["pos"], "why": s["why"]} for s in (arriving or {}).get("sites", [])], "arrival": (arriving or {}).get("at"), "from": (arriving or {}).get("from"),
            "sheep": sheep,       # the wild sheep on its far meadows
            "world": {"name": name, "seed": seed, "size": state["size"], "rows": state["rows"], "center": state["center"], "first": t, "last": t, "day": rules["day"],
                      "night": rules["night"], "seasons": rules["seasons"], "season_days": rules["season_days"], "first_season": rules.get("first_season", 0),
                      "carry": rules["carry"], "life": rules["life"], "weather": (rules.get("weather") or {}).get("kind", "none"), "wolves": (rules.get("wolves") or {}).get("kind", "none"),
                      "buildings": rules["buildings"], "seconds_per_tick": 2.0, "paused": False, "why": "", "why_kind": "", "minds": "stand-in", "hold": False, "file_mb": 0,
                      "look": engine.look_of(state, rules)},
            "frame": server.frame(state, rules, nodes=True), "counts": all_, "near": near, "warnings": warn,
            "founders": [{"id": b["id"], "name": b["name"], "byname": botlib.byname(b), "sex": b["sex"], "about": botlib.describe(b), "quirk": botlib.quirk(b), "likes": b["likes"], "traits": b["traits"]}
                         for b in (state["bots"][k] for k in sorted(state["bots"], key=lambda k: int(k[1:])))]}


def she_and_he(rec, state) -> dict:
    """A world from before its inhabitants were she and he: everyone who is neither yet becomes one of the two, for
    good. Whoever has a voice of the voice model's own is what that voice is (F3: she; M1: he). The others, in the
    order they came into the world, become whichever the town has fewer of (so that a town of two is a she and a he,
    and can go on), and where it has as many of each, what their names tell. Voices made from a description are made
    anew (they were described as neither). It is given to the world as a command and kept with it, so the past played
    again says the same. Returns who became what."""
    rules = rec.rules()
    voices = rec.named_voices()
    order = lambda bots: sorted(bots.values(), key=lambda b: (len(b["id"]), b["id"]))
    lacks = lambda b: b.get("sex") not in botlib.SEXES
    sexes = {b["id"]: scheduler.voice_sex(voices.get(b["id"], "")) for b in order(state["gone"]) + order(state["bots"]) if lacks(b)}
    count = {sex: sum(1 for b in state["bots"].values() if (b.get("sex") if not lacks(b) else sexes[b["id"]]) == sex) for sex in botlib.SEXES}
    for b in order(state["bots"]):
        if lacks(b) and not sexes[b["id"]]:
            sexes[b["id"]] = "she" if count["she"] < count["he"] else "he" if count["he"] < count["she"] else botlib.sex_of(b)
            count[sexes[b["id"]]] += 1
    for b in order(state["gone"]):
        if lacks(b) and not sexes[b["id"]]:
            sexes[b["id"]] = botlib.sex_of(b)
    if sexes:
        cmd = {"sexes": sexes}
        engine.command(state, rules, cmd)
        rec.add_command(state["tick"], cmd)
        rec.drop_copied_voices()
    return sexes


def new_land(rec, state) -> list:
    """A world from before its land had reeds, clay or ore gets them now, where a new world of its seed has them and
    nothing stands; and wild sheep, and the places nobody knows of yet; and a trail or stones that ran under a field or
    a building are taken up ("ways"). Given to the world as a command and kept with it. Returns the kinds that were
    added."""
    rules = rec.rules()
    if state.get("arriving"):          # (a world of 8.0 whose founders have not chosen where to settle: what lies out on the land comes with the founding)
        return []
    kinds = [k for k in engine._later(rules) if k not in state.get("seeded", [])] + (["sheep"] if rules.get("flocks") and "sheep" not in state.get("seeded", []) else []) \
        + (["marks"] if rules.get("marks") and "marks" not in state.get("seeded", []) else []) \
        + (["ways"] if rules.get("crops") and "ways" not in state.get("seeded", []) else []) \
        + (["places"] if places.part(state, rules) and "places" not in state.get("seeded", []) else [])
    if kinds:
        cmd = {"seed": kinds}
        engine.command(state, rules, cmd)
        rec.add_command(state["tick"], cmd)
    return kinds


def check_file(path: str) -> dict:
    """Is this file a world this version can open? Returns {"name", "day", "engine"}; raises Refused saying what is
    wrong. A world file comes from someone else's computer, so nothing in it is trusted: it is opened for reading
    only, must hold tables and nothing that runs by itself, and its numbers must be those of a town."""
    try:
        with open(path, "rb") as f:
            if f.read(16) != b"SQLite format 3\x00":
                raise Refused("That file isn't a Tiiny People world.")
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except (OSError, sqlite3.Error):
        raise Refused("That file can't be read as a Tiiny People world.")
    try:
        db.execute("PRAGMA trusted_schema = OFF")
        things = db.execute("SELECT type, name FROM sqlite_master").fetchall()
        if any(kind in ("trigger", "view") for kind, _ in things):
            raise Refused("That file holds more than a world: it isn't taken in.")
        if not NEEDED <= {name for kind, name in things if kind == "table"}:
            raise Refused("That file isn't a Tiiny People world.")
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise Refused("That world file is damaged.")
        meta = dict(db.execute("SELECT key, value FROM meta").fetchall())
        try:
            rules, made = json.loads(meta["rules"]), int(meta.get("engine", 1))
            last, day = int(meta["last"]), int(rules["day"])
            int(meta["seed"])
        except (KeyError, ValueError, TypeError):
            raise Refused("That file isn't a Tiiny People world.")
        if made > engine.ENGINE:
            raise Refused("That world was made by a newer version of Tiiny People than this one. Update Tiiny People first.")
        if not 60 <= day <= 100000 or not isinstance(rules.get("buildings"), dict) or not isinstance(rules.get("nodes"), dict):
            raise Refused("That world's rules aren't those of a town.")
        row = db.execute("SELECT state FROM snapshots ORDER BY tick DESC LIMIT 1").fetchone()
        try:
            state = json.loads(record.inflate(row[0]))
            w, h = state["size"]
            ok = 16 <= w <= 128 and 16 <= h <= 128 and len(state["rows"]) == h and all(len(r) == w for r in state["rows"]) and len(state["bots"]) <= 500
        except (TypeError, ValueError, KeyError, IndexError):
            ok = False
        if not ok:
            raise Refused("That world file is damaged.")
        return {"name": engine.clean_name(meta.get("name"), 40) or "A town", "day": last // day + 1, "engine": made}
    except sqlite3.Error:
        raise Refused("That world file is damaged.")
    finally:
        db.close()


class Host:
    def __init__(self, data: str, tiiny_config: str = tiiny.CONFIG, minds: str = None, models: dict = None, pace: float = None):
        self.data = os.path.abspath(data)
        os.makedirs(self.data, exist_ok=True)
        self.device = tiiny.Device(tiiny_config)
        self.prefs = self._prefs()      # what this computer prefers, whatever world is open: {"models": {job: model}}
        self.setup = setups.Setup(self.device, self.prefs, self._keep)
        self.minds, self.models, self.pace = minds, dict(models or {}), pace       # what was asked for when starting: it goes before a world's own settings
        self.lock = threading.RLock()
        self.live = self.thread = self.sched = self.thoughts = self.record = None
        self.changing = None            # the world whose minds are being started anew: for a moment it is neither closed nor open
        self.open_id = None
        self._seen = {}

    def _prefs(self) -> dict:
        try:
            with open(os.path.join(self.data, "settings.json"), encoding="utf-8") as f:
                got = json.load(f)
            return got if isinstance(got, dict) else {}
        except (OSError, ValueError):
            return {}

    def _keep(self):
        tmp = os.path.join(self.data, ".settings.json")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.prefs, f, indent=2)
            f.write("\n")
        os.replace(tmp, os.path.join(self.data, "settings.json"))

    # -- the worlds in the folder ---------------------------------------------------------------------------------------
    def path(self, wid: str) -> str:
        if not known(wid):
            raise Refused("No such world.")
        return os.path.join(self.data, wid + ".db")

    def ids(self) -> list:
        return sorted(f[:-3] for f in os.listdir(self.data) if f.endswith(".db") and known(f[:-3]))

    def _look(self, wid: str) -> dict:
        """What a world's card shows, read from its file without opening the world."""
        path = self.path(wid)
        st = os.stat(path)
        key = (st.st_mtime_ns, st.st_size)
        hit = self._seen.get(wid)
        if hit and hit[0] == key:
            return hit[1]
        out = {"id": wid, "name": wid, "day": 1, "bots": 0, "gone": 0, "buildings": 0, "customs": 0, "engine": 0, "minds": "tiiny", "thumb": None, "broken": False}
        try:
            db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            try:
                meta = dict(db.execute("SELECT key, value FROM meta").fetchall())
                rules = json.loads(meta["rules"])
                state = json.loads(record.inflate(db.execute("SELECT state FROM snapshots ORDER BY tick DESC LIMIT 1").fetchone()[0]))
            finally:
                db.close()
            done = [b for b in state["buildings"].values() if b["done"]]
            out.update(name=meta.get("name") or wid, day=int(meta["last"]) // rules["day"] + 1, bots=len(state["bots"]), gone=len(state["gone"]),
                       buildings=len([b for b in done if b["kind"] != "field"]), customs=len(state["customs"]) + len(state.get("laws") or {}), engine=int(meta.get("engine", 1)),
                       minds=json.loads(meta.get("set:minds", '"tiiny"')), seed=int(meta["seed"]),
                       thumb={"size": state["size"], "rows": state["rows"], "marks": [[b["pos"][0], b["pos"][1], b["kind"]] for b in done]})
        except (sqlite3.Error, KeyError, ValueError, TypeError, IndexError):
            out["broken"] = True
        self._seen[wid] = (key, out)
        return out

    def worlds(self) -> list:
        """Every world in the folder, the one played last first."""
        out = []
        for wid in self.ids():
            path = self.path(wid)
            size = sum(os.path.getsize(p) for p in (path, path + "-wal") if os.path.exists(p))
            one = dict(self._look(wid), open=wid == self.open_id, played=os.path.getmtime(path + "-wal") if os.path.exists(path + "-wal") else os.path.getmtime(path),
                       mb=round(size / 1e6, 1))
            if one["open"] and self.live:
                s = self.live.state
                one.update(day=s["tick"] // self.live.rules["day"] + 1, bots=len(s["bots"]), gone=len(s["gone"]),
                           buildings=len([b for b in s["buildings"].values() if b["done"] and b["kind"] != "field"]), customs=len(s["customs"]) + len(s.get("laws") or {}), played=time.time())
            out.append(one)
        return sorted(out, key=lambda w: (not w["open"], -w["played"]))

    # -- making, opening, closing -----------------------------------------------------------------------------------------
    def create(self, spec: dict) -> str:
        """Make a new world from what its maker chose. Returns its id. It isn't opened yet."""
        spec = spec if isinstance(spec, dict) else {}
        with self.lock:
            name = engine.clean_name(spec.get("name"), 40) or "New town"
            wid = base = slug(name)
            n = 1
            while os.path.exists(self.path(wid)):
                n += 1
                wid = f"{base}-{n}"
            rec, _ = record.Record.create(self.path(wid), seed_of(spec), rules_for(spec), name)
            try:
                rec.set_setting("minds", spec.get("minds") if spec.get("minds") in MINDS else "tiiny")
                rec.set_setting("pace", _part(spec.get("pace"), server.PACES[0], server.PACES[1], 2.0))
            finally:
                rec.close()
            return wid

    def open(self, wid: str, sync: bool = False):
        """Open a world and let it run (closing the one that was open). Returns its Live; with `sync` (a run without
        the page) nothing is started, and thoughts are finished within the tick they belong to."""
        with self.lock:
            path = self.path(wid)
            if not os.path.exists(path):
                raise Refused("No such world.")
            if self.open_id == wid and self.live:
                return self.live
            self.close()
            rec = record.Record(path)
            was = rec.meta("engine", "1")
            older = rec.engine_changed(RULES)  # first: a world from an earlier version may get new rules here (weather, from now on; the assembly)
            rec.completed(RULES)               # (and one made while a version was in the making, the numbers that came late to it)
            state = rec.latest()
            she_and_he(rec, state)
            new_land(rec, state)
            mode = self.minds or rec.setting("minds", "tiiny")
            sched = thoughts = None
            if mode != "stand-in":
                full = mode == "tiiny"
                kept, mine = rec.setting("models", {}), self.prefs.get("models") if isinstance(self.prefs.get("models"), dict) else {}
                # which model does what: what was asked for when starting, else what this world chose, else what this computer prefers, else Tiiny People's own pick
                sched = scheduler.Scheduler(self.device, roles=("decision", "chat", "embedding") if full else ("decision",),
                                            models={r: self.models.get(r) or kept.get(r) or mine.get(r, "") for r in setups.JOBS}, budget=rec.setting("budget"))
                sched.meter = rec.note
                thoughts = society.Thoughts(sched, rec, sync=sync) if full else None
                if full and rec.setting("voices", False):
                    sched.voices(True)
                town = runner.Town(rec, state, minds.OnTiiny(sched, thoughts=thoughts))
            else:
                town = runner.Town(rec, state, minds.Scripted(state["seed"] + state["tick"]))
            live = server.Live(town, pace=max(0.02, self.pace or rec.setting("pace", 2.0)), sched=sched, thoughts=thoughts)
            live.mode, live.changed_engine = mode, older
            live.came_from = int(was) if older and was.isdigit() else None       # the engine it was made by, for a word about what is new to it
            self.live, self.sched, self.thoughts, self.record, self.open_id = live, sched, thoughts, rec, wid
            if not sync:
                self._running(wid)
                self.thread = threading.Thread(target=live.run, daemon=True, name="world")
                self.thread.start()
            return live

    def _running(self, wid):
        """Note which world runs (None: none). A start with --resume goes on with it: so a town on a machine that is
        always on is back by itself after a restart or an update. The note stays when the program ends (`close`),
        and goes when someone stops or removes the world (`stop`, `remove`)."""
        if self.prefs.get("running") == wid:
            return
        if wid:
            self.prefs["running"] = wid
        else:
            self.prefs.pop("running", None)
        try:
            self._keep()
        except OSError:                 # (a folder that can't be written: the town runs all the same)
            pass

    def stop(self) -> list:
        """Stop the open world because someone said so (the page's "Stop it"). Unlike `close`, which also ends every
        run of the program, this is remembered: the world isn't gone on with by itself at the next start."""
        with self.lock:
            self._running(None)
            return self.close()

    def close(self) -> list:
        """Stop the open world. Returns the models that were given back to the Tiiny."""
        with self.lock:
            live, gave = self.live, []
            if not live:
                return gave
            live.stop()
            if self.thread:
                self.thread.join(20)          # let a turn that is being written finish
            if self.thoughts:
                self.thoughts.stop()
            if self.sched:
                gave = self.sched.close()
                self.left = dict(self.sched.left)      # what stayed loaded because another app was in the middle of something with it
            self.record.close()
            self.live = self.thread = self.sched = self.thoughts = self.record = self.open_id = None
            return gave

    def rethink(self, mode: str):
        """Change who thinks for the open world ("tiiny", "decisions", "stand-in"), from now on. Its minds are
        stopped and started anew: the models it no longer needs are given back, the ones it needs now are loaded."""
        with self.lock:
            if not self.live:
                raise Refused("No world is open.")
            if mode not in MINDS:
                raise Refused("There is no such way of thinking.")
            wid = self.changing = self.open_id      # a page that asks meanwhile is told the world is still the open one
            try:
                self.record.set_setting("minds", mode)
                self.minds = None           # what was asked for when starting no longer goes before the world's own choice
                self.close()
                return self.open(wid)
            finally:
                self.changing = None

    def remove(self, wid: str) -> str:
        """Take a world out of the list. Its file is moved to the folder's "trash", not deleted."""
        with self.lock:
            path = self.path(wid)
            if not os.path.exists(path):
                raise Refused("No such world.")
            if self.open_id == wid:
                self.close()
            if self.prefs.get("running") == wid:
                self._running(None)
            self._settle(path)
            trash = os.path.join(self.data, "trash")
            os.makedirs(trash, exist_ok=True)
            to = os.path.join(trash, f"{wid}-{time.strftime('%Y%m%d-%H%M%S')}.db")
            os.replace(path, to)
            self._seen.pop(wid, None)
            return to

    @staticmethod
    def _settle(path: str):
        """Bring everything a world's file still has waiting beside it into the file itself."""
        db = sqlite3.connect(path)
        try:
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            db.close()
        for extra in ("-wal", "-shm"):
            if os.path.exists(path + extra):
                os.remove(path + extra)

    # -- a world leaves this computer, a world comes in --------------------------------------------------------------------
    def export(self, wid: str) -> tuple:
        """A copy of a world as one file, taken while the world runs. Returns (the copy's path, a name for it); the
        caller deletes the copy when it has been sent."""
        with self.lock:
            path = self.path(wid)
            if not os.path.exists(path):
                raise Refused("No such world.")
            tmp = os.path.join(self.data, "tmp")
            os.makedirs(tmp, exist_ok=True)
            out = os.path.join(tmp, f"{wid}-{os.urandom(4).hex()}.tiinypeople")
            mine = self.open_id == wid and self.record is not None       # the world that is running: copied through its own connection,
            src = self.record.db if mine else sqlite3.connect(f"file:{path}?mode=ro", uri=True)      # between two of its ticks
            dst = sqlite3.connect(out)
            try:
                if mine:
                    with self.record.lock:
                        src.backup(dst)
                else:
                    src.backup(dst)
                dst.execute("PRAGMA journal_mode=DELETE")                 # one file that needs nothing beside it
            finally:
                dst.close()
                if not mine:
                    src.close()
            look = self._look(wid) if self.open_id != wid else {"day": self.live.state["tick"] // self.live.rules["day"] + 1}
            return out, f"{wid}-day{look['day']}.tiinypeople"

    def adopt(self, upload: str, name: str = "") -> str:
        """Take in a world file that was sent here (already saved at `upload`). It is checked first, and never put
        in the place of a world that is there. Returns the new world's id."""
        with self.lock:
            try:
                found = check_file(upload)
                wid = base = slug(engine.clean_name(name, 40) or found["name"])
                n = 1
                while os.path.exists(self.path(wid)):
                    n += 1
                    wid = f"{base}-{n}"
                os.replace(upload, self.path(wid))
                return wid
            finally:
                if os.path.exists(upload):
                    os.remove(upload)

    @staticmethod
    def preview(spec: dict) -> dict:
        return preview(spec)

    def upload_path(self) -> str:
        tmp = os.path.join(self.data, "tmp")
        os.makedirs(tmp, exist_ok=True)
        return os.path.join(tmp, f"upload-{os.urandom(6).hex()}.part")

    def tidy(self):
        """Forget copies and uploads that were left half done."""
        shutil.rmtree(os.path.join(self.data, "tmp"), ignore_errors=True)
