"""One turn of the world: let the minds answer, carry out their choices, move time on by a tick, and record it all."""

from __future__ import annotations

from . import engine


class Town:
    def __init__(self, record, state, minds):
        self.record, self.state, self.minds = record, state, minds
        self.rules = record.rules()
        self.last_events = []
        if hasattr(minds, "attach"):
            minds.attach(self)

    def think(self, until=None) -> list:
        """What the minds want done now. With minds on the Tiiny this takes a moment and can fail (tiiny.Unavailable):
        then nothing has changed, and it can simply be asked again. `until` (time.monotonic()): minds that can choose
        beside the world (the Tiiny's) are not waited for beyond that moment: see minds.OnTiiny.pending."""
        if until is not None and getattr(self.minds, "beside", False):
            return self.minds.pending(self.state, self.rules, until)
        return self.minds.pending(self.state, self.rules)

    def apply(self, commands: list) -> list:
        """Carry the choices out, move time on by one tick, and record both. Every command is kept, also one the
        world refuses: playing the past again goes through the very same calls."""
        state, rules = self.state, self.rules
        tick = state["tick"]
        events = []
        for cmd in commands:
            events += engine.command(state, rules, cmd)
        events += engine.step(state, rules)
        self.record.save_tick(tick, commands, events, state)
        self.last_events = events
        return events

    def turn(self) -> list:
        return self.apply(self.think())

    def summary(self) -> dict:
        s = self.state
        done = [b for b in s["buildings"].values() if b["done"]]
        food = sum(b["pack"].get("food", 0) for b in s["bots"].values()) + sum(b.get("goods", {}).get("food", 0) for b in done)
        kinds = {}
        for b in done:
            kinds[b["kind"]] = kinds.get(b["kind"], 0) + 1
        return {"tick": s["tick"], "bots": len(s["bots"]), "gone": len(s["gone"]), "food": food, "buildings": kinds,
                "hungry": sum(1 for b in s["bots"].values() if b["hunger"] > 80), "homeless": sum(1 for b in s["bots"].values() if not b["home"])}
