"""Everything that happens, kept in one SQLite file per world, so any moment can be brought back.

What is stored:
  * commands  what the minds decided, with the tick they took effect at (the world's only outside input);
  * events    what happened, for the chronicle and for looking things up (they could be recomputed);
  * snapshots the whole world, once a world day;
  * checks    a fingerprint of the world every so often, to prove a replay matches what really happened;
  * memories  what the bots remember (memory.py). The world never reads them; they shape what a model is told.
  * usage     how often each model was asked, for what, and what it cost, summed by the hour;
  * asks      the latest exchanges with the models, word for word (ASKS_KEPT of them: the oldest make room). They show
              what a bot was told when it chose, which is what one needs to understand why it did what it did.
  * voices    how each inhabitant sounds, for each voice model it has spoken with: the name of its voice and how high
              it is played, or a sample of the voice that was made for it. So it sounds the same tomorrow.
state_at(tick) loads the snapshot before that tick and replays the commands up to it. No model is asked again.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import zlib

from . import engine

CHECK_EVERY = 60     # a fingerprint of the world this often
SNAP_EVERY = 60      # and the whole world: a past moment is never more than this many ticks of replay away. A snapshot
                     # is a few kilobytes. Should the engine ever change, the past still shows right at every snapshot.
ASKS_KEPT = 3000     # exchanges with the models that are kept word for word (about 5 MB)
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS snapshots (tick INTEGER PRIMARY KEY, state BLOB);
CREATE TABLE IF NOT EXISTS commands (n INTEGER PRIMARY KEY AUTOINCREMENT, tick INTEGER, data TEXT);
CREATE TABLE IF NOT EXISTS events (n INTEGER PRIMARY KEY AUTOINCREMENT, tick INTEGER, kind TEXT, bot TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS checks (tick INTEGER PRIMARY KEY, hash TEXT);
CREATE INDEX IF NOT EXISTS commands_tick ON commands (tick);
CREATE INDEX IF NOT EXISTS events_tick ON events (tick);
CREATE INDEX IF NOT EXISTS events_bot ON events (bot, tick);
CREATE TABLE IF NOT EXISTS memories (n INTEGER PRIMARY KEY AUTOINCREMENT, tick INTEGER, bot TEXT, kind TEXT, about TEXT, weight REAL, text TEXT, vec BLOB);
CREATE INDEX IF NOT EXISTS memories_bot ON memories (bot, tick);
CREATE TABLE IF NOT EXISTS usage (hour INTEGER, role TEXT, model TEXT, purpose TEXT, n INTEGER, seconds REAL, read INTEGER, written INTEGER,
                                  PRIMARY KEY (hour, role, model, purpose));
CREATE TABLE IF NOT EXISTS asks (n INTEGER PRIMARY KEY AUTOINCREMENT, at REAL, tick INTEGER, role TEXT, model TEXT, purpose TEXT, bot TEXT, seconds REAL,
                                 read INTEGER, written INTEGER, prompt TEXT, answer TEXT);
CREATE INDEX IF NOT EXISTS asks_bot ON asks (bot, tick);
CREATE TABLE IF NOT EXISTS voices (bot TEXT, model TEXT, kind TEXT, name TEXT, rate REAL, said TEXT, wav BLOB, PRIMARY KEY (bot, model));
CREATE TABLE IF NOT EXISTS pictures (n INTEGER PRIMARY KEY, tick INTEGER, bot TEXT, model TEXT, data BLOB);
"""


# What each engine added to the rules of a world (as paths into rules.json): a world from before gets it when it is opened
ADDED = {11: ("assembly",),
         12: ("nodes.reeds", "nodes.clay", "nodes.ore", "buildings.weaver", "buildings.kiln", "buildings.smithy", "make", "tools", "tiers", "clothes", "skills"),
         13: ("ages", "trails", "bridges", "buildings.house", "houses", "wall", "stores"),
         14: ("pairs", "dreams", "feasts", "funerals", "moots", "walks"),
         15: ("wolves", "flocks", "trader", "strangers", "buildings.pen"),
         16: ("trader.keep_food", "trader.low_food", "skills.trades.herd", "flocks.spare"),
         17: ("sleep",),
         18: ("moon",),
         19: ("marks", "outposts", "nodes.honey", "nodes.loose", "buildings.jetty", "buildings.lodge", "buildings.quarry", "assembly.earshot", "marks.walk_again"),
         20: ("crops",),
         21: ("laws",),
         22: ("titles", "dog", "visions"),
         23: ("choices",),
         24: ("play",),
         25: ("watcher", "buildings.shrine", "laws.kinds.calls", "laws.kinds.offering", "laws.kinds.ourselves", "titles.heard"),
         26: ("works", "greater", "offices", "buildings.lighthouse", "buildings.mill", "buildings.school", "buildings.bathhouse",
              "laws.kinds.lighthouse", "laws.kinds.mill", "laws.kinds.school", "laws.kinds.bathhouse"),
         27: ("hard", "ills", "calamities", "kin", "nodes.herbs", "buildings.healer", "make.remedy", "skills.trades.heal", "laws.kinds.apart", "laws.kinds.vigil", "titles.healer"),
         28: ("culture", "laws.kinds.carve", "laws.kinds.feastday"),
         30: ("lives", "buildings.orchard", "buildings.garden", "buildings.lookout", "buildings.bench", "buildings.hut", "buildings.cairn", "buildings.tavern", "land.place.orchard", "land.place.garden", "land.place.lookout", "land.place.bench", "land.place.hut", "land.place.cairn", "land.place.tavern"),
         31: ("storyteller", "nodes.hive"),
         32: ("places", "nodes.rubble")}       # (15 was a version in the making: a world it made gets what was still missing)
LEFT_OUT = ("wolves",)       # what a world maker may leave out of a world: a world that could have had it and has not is not given it
LAND_ONLY = set(ADDED[30]) | set(ADDED[31]) | set(ADDED[32])   # what is given only to a world made from 8.0 on (with a land of its own): a town from before stays exactly as it was


def inflate(blob, most: int = 64 * 1024 * 1024) -> bytes:
    """A snapshot unpacked, but never to more than `most` bytes: a world's file may come from someone else."""
    try:
        d = zlib.decompressobj()
        out = d.decompress(blob, most)
    except (zlib.error, TypeError) as e:
        raise ValueError(f"That snapshot can't be read: {e}")
    if d.unconsumed_tail:
        raise ValueError("That snapshot is larger than a world can be.")
    return out


class Record:
    def __init__(self, path):
        self.path = str(path)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self.db.execute("PRAGMA trusted_schema = OFF")         # (the file may be someone else's: host.check_file has looked at it, and this holds whatever it holds)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript(SCHEMA)
        self.tick = int(self.meta("last", 0))       # the world's tick, as last saved (for what is noted between ticks)
        self._asked = 0

    # -- a world's start and its rules -------------------------------------------------------------------------------
    @classmethod
    def create(cls, path, seed: int, rules: dict, name: str = "New town"):
        rec = cls(path)
        if rec.meta("seed") is not None:
            raise ValueError("That file already holds a world.")
        state = engine.new_world(seed, rules, name)
        with rec.lock:
            rec.db.execute("BEGIN")
            for k, v in (("seed", str(seed)), ("name", name), ("rules", json.dumps(rules)), ("first", str(state["tick"])), ("last", str(state["tick"])),
                         ("engine", str(engine.ENGINE))):
                rec.db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
            rec._snapshot(state)
            rec.db.execute("COMMIT")
        rec.tick = state["tick"]
        return rec, state

    def meta(self, key, default=None):
        with self.lock:
            row = self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row[0] if row else default

    def rules(self) -> dict:
        return json.loads(self.meta("rules"))

    def first_tick(self) -> int:
        return int(self.meta("first", 0))

    def last_tick(self) -> int:
        return int(self.meta("last", 0))

    # -- writing ------------------------------------------------------------------------------------------------------
    def _snapshot(self, state):
        blob = zlib.compress(json.dumps(state, separators=(",", ":")).encode(), 6)
        self.db.execute("INSERT OR REPLACE INTO snapshots VALUES (?, ?)", (state["tick"], blob))

    def engine_changed(self, usual: dict = None) -> bool:
        """Was this world made by another version of the engine? Then note the change and say so: the old past is
        shown from its snapshots, and the moments between them may come out a little differently. `usual`: the rules
        a new world gets today; what a later engine added to them (ADDED) is given to this world too, with the usual
        numbers, and nothing it has is changed. (A world made while a version was still in the making may lack a part
        of what its own engine added: it gets that as well.)"""
        was = self.meta("engine", "1")
        if was == str(engine.ENGINE):
            return False
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine', ?)", (str(engine.ENGINE),))
            self.db.execute("INSERT OR REPLACE INTO meta VALUES ('engine_changes', ?)",
                            (json.dumps(json.loads(self.meta("engine_changes", "[]")) + [[self.last_tick(), was, str(engine.ENGINE)]]),))
            rules = self.rules()
            if was.isdigit() and int(was) < 10 and "weather" not in rules:
                # a world from before there was weather gets the usual sky, from this moment on: its past keeps the one it had
                rules["weather"] = {"wet": 0.0, "cold": 1.0, "storm": 1.0, "kind": "usual", "from": self.last_tick()}
            for since, paths in sorted(ADDED.items()):
                for path in paths if usual and was.isdigit() else ():
                    if int(was) >= since and path in LEFT_OUT:
                        continue                       # its maker chose to do without
                    if path in LAND_ONLY and not (rules.get("start") or {}).get("land"):
                        continue                       # (a town from before round 8 stays as it was)
                    have, want, keys = rules, usual, path.split(".")
                    for key in keys[:-1]:
                        have, want = have.setdefault(key, {}) if isinstance(have, dict) else None, (want or {}).get(key)
                    if isinstance(have, dict) and isinstance(want, dict) and keys[-1] in want and keys[-1] not in have:
                        have[keys[-1]] = json.loads(json.dumps(want[keys[-1]]))
                        if len(keys) == 1:             # a whole part of the rules: it holds from now on, so the world's past plays as it was
                            rules.setdefault("since", {})[path] = self.last_tick()
            self.db.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (json.dumps(rules),))
        return True

    def completed(self, usual: dict) -> list:
        """A world made while its own version was still being built may lack a number that came late (a part of a part
        of the rules: the bell's earshot, the two days between long walks): it gets that now, and nothing it has is
        changed. A whole part it lacks stays out: its maker may have chosen to do without. Returns what was added."""
        rules, added = self.rules(), []
        for path in [p for n in sorted(ADDED) if n >= 19 for p in ADDED[n]]:       # (19 was the first version a town was run on while it was being built)
            if path in LAND_ONLY and not (rules.get("start") or {}).get("land"):
                continue
            keys = path.split(".")
            have, want = rules, usual
            for key in keys[:-1]:
                have, want = (have.get(key) if isinstance(have, dict) else None), (want or {}).get(key)
            if len(keys) > 1 and isinstance(have, dict) and isinstance(want, dict) and keys[-1] in want and keys[-1] not in have:
                have[keys[-1]] = json.loads(json.dumps(want[keys[-1]]))
                added.append(path)
        if added:
            with self.lock:
                self.db.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (json.dumps(rules),))
        return added

    def add_command(self, tick: int, cmd: dict):
        """A command given to the world between two turns (what an older world is given when it is opened): kept where
        it was given, so that playing the past again gives it too."""
        with self.lock:
            self.db.execute("INSERT INTO commands (tick, data) VALUES (?, ?)", (tick, json.dumps(cmd, separators=(",", ":"))))

    def named_voices(self) -> dict:
        """Which of a voice model's own voices each inhabitant speaks in, whatever the model: {bot: name}."""
        with self.lock:
            return {b: n for b, n in self.db.execute("SELECT bot, name FROM voices WHERE kind = 'named'")}

    def drop_copied_voices(self):
        with self.lock:
            self.db.execute("DELETE FROM voices WHERE kind = 'copied'")

    def save_tick(self, tick: int, commands: list, events: list, state: dict, snapshot: bool = False):
        """Record one turn of the world: the commands given at `tick`, then the step to tick + 1 (`state` is after it)."""
        with self.lock:
            self.db.execute("BEGIN")
            for c in commands:
                self.db.execute("INSERT INTO commands (tick, data) VALUES (?, ?)", (tick, json.dumps(c, separators=(",", ":"))))
            for e in events:
                self.db.execute("INSERT INTO events (tick, kind, bot, data) VALUES (?, ?, ?, ?)",
                                (e["t"], e["k"], e.get("bot") or e.get("a"), json.dumps(e, separators=(",", ":"))))
            if state["tick"] % CHECK_EVERY == 0:
                self.db.execute("INSERT OR REPLACE INTO checks VALUES (?, ?)", (state["tick"], engine.digest(state)))
            if snapshot or state["tick"] % SNAP_EVERY == 0:
                self._snapshot(state)
            self.db.execute("INSERT OR REPLACE INTO meta VALUES ('last', ?)", (str(state["tick"]),))
            self.db.execute("COMMIT")
            self.tick = state["tick"]

    # -- what was asked of the models -------------------------------------------------------------------------------
    def note(self, role, model, purpose="", bot="", seconds=0.0, read=0, written=0, prompt="", answer="", at=None):
        """Count one request to a model, and keep it word for word among the latest."""
        at = time.time() if at is None else at
        key = (int(at // 3600), role, model, purpose or "")
        with self.lock:
            done = self.db.execute("UPDATE usage SET n = n + 1, seconds = seconds + ?, read = read + ?, written = written + ? WHERE hour = ? AND role = ? AND model = ? AND purpose = ?",
                                   (float(seconds), int(read), int(written)) + key).rowcount
            if not done:
                self.db.execute("INSERT INTO usage VALUES (?, ?, ?, ?, 1, ?, ?, ?)", key + (float(seconds), int(read), int(written)))
            cur = self.db.execute("INSERT INTO asks (at, tick, role, model, purpose, bot, seconds, read, written, prompt, answer) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                  (at, self.tick, role, model, purpose or "", bot or "", float(seconds), int(read), int(written), str(prompt)[:6000], str(answer)[:2000]))
            self._asked += 1
            if self._asked % 200 == 0:
                self.db.execute("DELETE FROM asks WHERE n <= ?", (cur.lastrowid - ASKS_KEPT,))

    def used(self, since_hour: int = 0) -> list:
        """What each model was asked for since an hour (hours since 1970; 0: ever), summed: [{"role", "model",
        "purpose", "n", "seconds", "read", "written"}], the most asked first."""
        with self.lock:
            rows = self.db.execute("SELECT role, model, purpose, SUM(n), SUM(seconds), SUM(read), SUM(written) FROM usage WHERE hour >= ? GROUP BY role, model, purpose "
                                   "ORDER BY 4 DESC, 1, 2, 3", (int(since_hour),)).fetchall()
        return [{"role": r[0], "model": r[1], "purpose": r[2], "n": r[3], "seconds": round(r[4], 2), "read": r[5], "written": r[6]} for r in rows]

    def used_by_hour(self, hours: int = 24, now=None) -> list:
        """The last hours, oldest first: [{"hour", "decision": requests, "chat": requests, "written": tokens}]."""
        last = int((time.time() if now is None else now) // 3600)
        with self.lock:
            rows = self.db.execute("SELECT hour, role, SUM(n), SUM(written) FROM usage WHERE hour > ? GROUP BY hour, role", (last - hours,)).fetchall()
        out = {h: {"hour": h, "decision": 0, "chat": 0, "embedding": 0, "voice": 0, "written": 0} for h in range(last - hours + 1, last + 1)}
        for hour, role, n, written in rows:
            if hour in out:
                out[hour][role] = out[hour].get(role, 0) + n
                out[hour]["written"] += written or 0
        return [out[h] for h in sorted(out)]

    def asks(self, limit: int = 40) -> list:
        """The latest requests, newest first, without their words."""
        with self.lock:
            rows = self.db.execute("SELECT n, at, tick, role, model, purpose, bot, seconds, read, written FROM asks ORDER BY n DESC LIMIT ?", (int(limit),)).fetchall()
        return [dict(zip(("n", "at", "tick", "role", "model", "purpose", "bot", "seconds", "read", "written"), r)) for r in rows]

    def ask(self, n=None, bot=None, purposes=(), tick=None):
        """One request with what was asked and answered: by its number, or the latest one for a bot with one of
        these purposes at or shortly before a tick. None if it isn't kept (any more)."""
        with self.lock:
            if n is not None:
                row = self.db.execute("SELECT n, at, tick, role, model, purpose, bot, seconds, read, written, prompt, answer FROM asks WHERE n = ?", (int(n),)).fetchone()
            else:
                marks = ",".join("?" * len(purposes))
                row = self.db.execute("SELECT n, at, tick, role, model, purpose, bot, seconds, read, written, prompt, answer FROM asks WHERE bot = ? AND tick <= ? AND tick >= ? "
                                      f"AND purpose IN ({marks}) ORDER BY n DESC LIMIT 1", [bot, int(tick), int(tick) - 60] + list(purposes)).fetchone()
        return dict(zip(("n", "at", "tick", "role", "model", "purpose", "bot", "seconds", "read", "written", "prompt", "answer"), row)) if row else None

    # -- how the inhabitants sound ------------------------------------------------------------------------------------------
    def voice(self, bot: str, model: str):
        """The voice an inhabitant has with a voice model: {"kind", "name", "rate", "said", "wav"}, or None."""
        with self.lock:
            row = self.db.execute("SELECT kind, name, rate, said, wav FROM voices WHERE bot = ? AND model = ?", (bot, model)).fetchone()
        return dict(zip(("kind", "name", "rate", "said", "wav"), row)) if row else None

    def keep_voice(self, bot: str, model: str, kind: str, name: str = "", rate: float = 1.0, said: str = "", wav: bytes = b""):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO voices VALUES (?, ?, ?, ?, ?, ?, ?)", (bot, model, kind, name, float(rate), said, wav))

    def drop_voice(self, bot: str):
        with self.lock:
            self.db.execute("DELETE FROM voices WHERE bot = ?", (bot,))

    def voices(self, model: str) -> dict:
        """Whose voice is which with this model: {bot: (name, rate)}."""
        with self.lock:
            return {b: (n, r) for b, n, r in self.db.execute("SELECT bot, name, rate FROM voices WHERE model = ?", (model,))}

    # -- the town's paintings (engine 28: the "painted" event names one by its number) ------------------------------------
    def keep_picture(self, tick: int, bot: str, model: str, data: bytes) -> int:
        """Keep a painting with the world. Returns its number (one more than any before, so that a number is never
        given twice, also after the town went back to an earlier moment)."""
        with self.lock:
            n = (self.db.execute("SELECT MAX(n) FROM pictures").fetchone()[0] or 0) + 1
            self.db.execute("INSERT INTO pictures VALUES (?, ?, ?, ?, ?)", (n, int(tick), bot, model, data))
        return n

    def picture(self, n: int) -> bytes:
        with self.lock:
            row = self.db.execute("SELECT data FROM pictures WHERE n = ?", (int(n),)).fetchone()
        return row[0] if row else b""

    # -- what the viewer has set for this world ------------------------------------------------------------------------
    def setting(self, key, default=None):
        raw = self.meta("set:" + key)
        try:
            return default if raw is None else json.loads(raw)
        except ValueError:
            return default

    def set_setting(self, key, value):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", ("set:" + key, json.dumps(value)))

    # -- reading ------------------------------------------------------------------------------------------------------
    def state_at(self, tick: int) -> dict:
        """The world as it was at `tick`: the snapshot before it, with the recorded choices played again."""
        tick = max(self.first_tick(), min(int(tick), self.last_tick()))
        with self.lock:
            row = self.db.execute("SELECT tick, state FROM snapshots WHERE tick <= ? ORDER BY tick DESC LIMIT 1", (tick,)).fetchone()
            state = json.loads(inflate(row[1]))
            rows = self.db.execute("SELECT tick, data FROM commands WHERE tick >= ? AND tick < ? ORDER BY n", (state["tick"], tick)).fetchall()
        rules = self.rules()
        i = 0
        while state["tick"] < tick:
            while i < len(rows) and rows[i][0] == state["tick"]:
                engine.command(state, rules, json.loads(rows[i][1]))
                i += 1
            engine.step(state, rules)
        return state

    def walk(self, start: int, count: int, every: int = 1):
        """`count` moments from `start`, `every` ticks apart (no further than now), replayed in one go."""
        last = self.last_tick()
        state = self.state_at(start)
        rules = self.rules()
        for _ in range(count):
            yield state
            target = state["tick"] + every
            if target > last:
                return
            with self.lock:
                rows = self.db.execute("SELECT tick, data FROM commands WHERE tick >= ? AND tick < ? ORDER BY n", (state["tick"], target)).fetchall()
            state = json.loads(json.dumps(state))
            i = 0
            while state["tick"] < target:
                while i < len(rows) and rows[i][0] == state["tick"]:
                    engine.command(state, rules, json.loads(rows[i][1]))
                    i += 1
                engine.step(state, rules)

    def copies(self, start: int, count: int, every: int = 1) -> list:
        """The world's kept copies from `start` on, oldest first: every `every`-th of them, `count` at the most, as
        [state]. Nothing is played again: a copy is the world as it stood at the full hour (for the film of its past)."""
        with self.lock:
            ticks = [r[0] for r in self.db.execute("SELECT tick FROM snapshots WHERE tick >= ? ORDER BY tick", (int(start),))]
            rows = [self.db.execute("SELECT state FROM snapshots WHERE tick = ?", (t,)).fetchone() for t in ticks[::max(1, int(every))][:max(1, int(count))]]
        return [json.loads(inflate(r[0])) for r in rows]

    def lows(self, hungry: float = 80.0) -> dict:
        """How hard each inhabitant has had it, from the world's hourly copies (nothing is played again):
        {bot: {"health": [the lowest, tick], "hunger": [the worst, tick], "hungry": hours at `hungry` or over}}.
        Read once and kept with the world (meta "lows"); a later call reads only the copies made since. A long past
        takes a few seconds the first time: two thousand copies, four seconds."""
        try:
            kept = json.loads(self.meta("lows") or "{}")
        except ValueError:
            kept = {}
        upto, bots = (kept.get("upto", -1), kept.get("bots") or {}) if kept.get("hungry") == hungry else (-1, {})
        with self.lock:
            ticks = [r[0] for r in self.db.execute("SELECT tick FROM snapshots WHERE tick > ? ORDER BY tick", (int(upto),))]
        for t in ticks:
            with self.lock:
                row = self.db.execute("SELECT state FROM snapshots WHERE tick = ?", (t,)).fetchone()
            if not row:
                continue
            try:
                state = json.loads(inflate(row[0]))
            except ValueError:
                continue
            for bid, b in (state.get("bots") or {}).items():
                health, hunger = float(b.get("health", 100.0)), float(b.get("hunger", 0.0))
                low = bots.setdefault(bid, {"health": [health, t], "hunger": [hunger, t], "hungry": 0})
                if health < low["health"][0]:
                    low["health"] = [round(health, 1), t]
                if hunger > low["hunger"][0]:
                    low["hunger"] = [round(hunger, 1), t]
                if hunger >= hungry and t % SNAP_EVERY == 0:
                    low["hungry"] += 1
        if ticks:
            with self.lock:
                self.db.execute("INSERT OR REPLACE INTO meta VALUES ('lows', ?)", (json.dumps({"upto": ticks[-1], "hungry": hungry, "bots": bots}, separators=(",", ":")),))
        return bots

    def latest(self) -> dict:
        return self.state_at(self.last_tick())

    def days(self, day_len: int, upto: int = None) -> list:
        """The town at the start of each world day, from the snapshots (nothing is replayed): one small dict a day,
        for a look at how it grew."""
        upto = self.last_tick() if upto is None else int(upto)
        known = self.__dict__.setdefault("_days", {})          # a day that is over doesn't change any more
        with self.lock:
            ticks = [r[0] for r in self.db.execute("SELECT tick FROM snapshots WHERE tick % ? = 0 AND tick <= ? ORDER BY tick", (day_len, upto))]
            for tick in ticks:
                if tick in known:
                    continue
                s = json.loads(inflate(self.db.execute("SELECT state FROM snapshots WHERE tick = ?", (tick,)).fetchone()[0]))
                done = [b for b in s["buildings"].values() if b["done"]]
                known[tick] = {"day": tick // day_len, "bots": len(s["bots"]), "gone": len(s["gone"]), "buildings": len([b for b in done if b["kind"] != "field"]),
                               "fields": len([b for b in done if b["kind"] == "field"]), "customs": len(s["customs"]) + len(s.get("laws") or {}),
                               "food": sum(b.get("goods", {}).get("food", 0) for b in done) + sum(b["pack"].get("food", 0) for b in s["bots"].values())}
        return [known[t] for t in ticks]

    def size(self) -> int:
        """The world's file on disk, in bytes (with what is still waiting to be written into it)."""
        import os
        return sum(os.path.getsize(p) for p in (self.path, self.path + "-wal") if os.path.exists(p))

    def check(self, tick: int):
        with self.lock:
            row = self.db.execute("SELECT hash FROM checks WHERE tick = ?", (tick,)).fetchone()
        return row[0] if row else None

    def events(self, start: int, end: int, kinds=None, bot=None, limit: int = 2000, own: bool = False) -> list:
        """What happened from `start` to `end`, oldest first (the newest `limit` of it). `bot`: only what concerns
        this bot or building; with `own`, only what it did itself (much quicker over a long past)."""
        q, args = "SELECT data FROM events WHERE tick >= ? AND tick <= ?", [start, end]
        if kinds:
            q += " AND kind IN (%s)" % ",".join("?" * len(kinds))
            args += list(kinds)
        if bot and own:
            q += " AND bot = ?"
            args.append(bot)
        elif bot:
            q += " AND (bot = ? OR data LIKE ?)"
            args += [bot, f'%"{bot}"%']
        with self.lock:
            rows = self.db.execute(q + " ORDER BY n DESC LIMIT ?", args + [limit]).fetchall()
        return [json.loads(r[0]) for r in rows][::-1]

    def close(self):
        with self.lock:
            self.db.close()
