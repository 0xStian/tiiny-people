"""What the inhabitants remember: what was said to them, what they planned, what they made of a day.

Memories live in the world's file beside its events, each with the tick it was made at, so looking at a past moment
shows what a bot remembered then. They are not part of the world's state: the world never reads them. They only
shape what a model is told about a bot, and what the model then makes of it is recorded as a command like any other.

Each memory can carry an embedding (the Tiiny's embedding model), kept as one byte per dimension. recall() picks
what comes to mind for a subject: by likeness to it, by how recent the memory is, and by how much it mattered.
"""

from __future__ import annotations

import array
import math


def pack(vec) -> bytes:
    """An embedding as one signed byte per dimension, its length normed away (likeness only needs the direction)."""
    if not vec:
        return b""
    top = max(abs(x) for x in vec) or 1.0
    return array.array("b", [max(-127, min(127, int(round(127 * x / top)))) for x in vec]).tobytes()


def likeness(a: bytes, b: bytes) -> float:
    """Cosine of two packed embeddings; 0 when one is missing."""
    if not a or not b or len(a) != len(b):
        return 0.0
    x, y = array.array("b", a), array.array("b", b)
    dot = sum(p * q for p, q in zip(x, y))
    nx, ny = math.sqrt(sum(p * p for p in x)), math.sqrt(sum(q * q for q in y))
    return dot / (nx * ny) if nx and ny else 0.0


class Memory:
    def __init__(self, record):
        self.rec = record

    def add(self, tick: int, bot: str, kind: str, text: str, weight: float = 0.5, about: str = "", vec=None):
        """Keep a memory. `kind`: talk, plan, reflection, event. `about`: the other bot it concerns, if one.
        `weight`: how much it matters, 0 to 1."""
        with self.rec.lock:
            self.rec.db.execute("INSERT INTO memories (tick, bot, kind, about, weight, text, vec) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                (int(tick), bot, kind, about or "", float(weight), " ".join(str(text).split())[:600], pack(vec) if vec else b""))

    def _rows(self, where, args, limit):
        with self.rec.lock:
            rows = self.rec.db.execute(f"SELECT tick, kind, about, weight, text, vec FROM memories WHERE {where} ORDER BY tick DESC, n DESC LIMIT ?", args + [limit]).fetchall()
        return [{"t": r[0], "kind": r[1], "about": r[2], "weight": r[3], "text": r[4], "vec": r[5]} for r in rows]

    def recent(self, bot: str, tick: int, limit: int = 8, kinds=None, about=None, since: int = 0) -> list:
        """The bot's newest memories up to `tick`, newest first."""
        where, args = "bot = ? AND tick <= ? AND tick >= ?", [bot, int(tick), int(since)]
        if kinds:
            where += " AND kind IN (%s)" % ",".join("?" * len(kinds))
            args += list(kinds)
        if about:
            where += " AND about = ?"
            args.append(about)
        out = self._rows(where, args, limit)
        for m in out:
            del m["vec"]
        return out

    def recall(self, bot: str, tick: int, vec, k: int = 3, day: int = 1440, skip=()) -> list:
        """What comes to the bot's mind for a subject (`vec`, its embedding): the k memories that score best on
        likeness to it, on being recent (half as strong after two days) and on having mattered. Oldest first."""
        want = pack(vec)
        scored = []
        for m in self._rows("bot = ? AND tick <= ?", [bot, int(tick)], 300):
            if m["text"] in skip:
                continue
            score = likeness(want, m["vec"]) + 0.5 * 0.5 ** ((tick - m["t"]) / (2 * day)) + 0.5 * m["weight"]
            scored.append((score, m))
        best = sorted(scored, key=lambda x: -x[0])[:k]
        out = sorted((m for _, m in best), key=lambda m: m["t"])
        for m in out:
            del m["vec"]
        return out
