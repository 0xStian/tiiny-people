"""Sharing the Tiiny. The town thinks only while the device is free for it, and steps aside for everyone else.

ready() is asked before the town thinks. It says no, with the reason in words for the page, when
  * the Tiiny is off, still starting, or locked;
  * another app is working on it, or was a moment ago (QUIET);
  * one of the town's models isn't loaded and doesn't fit beside what is loaded (the listed shares of the NPU may add
    up to 100 at most; past that the device drops a model without saying so);
  * a model of the town was unloaded by someone else: then somebody needed the room, and the town waits a while
    (BACK) before it asks for the room again;
  * the town was told to let go of the Tiiny (release()), until resume().
The town loads its own models when they fit. It never unloads a model it didn't load itself, and when it stops it
gives back the ones it loaded.
"""

from __future__ import annotations

import collections
import json
import re
import threading
import time

from .tiiny import Unavailable

# What the Tiiny calls the kinds of model that can do each of a town's jobs. For talk: its "Text Generation" models,
# and its "Image-Text-to-Text" ones, which write as the others do and can look at a picture besides (most of the
# larger ones are listed that way; until version 5.2 a town could not use them at all).
KIND = {"decision": ("classif",), "chat": ("text generation", "image-text-to-text"), "embedding": ("embed",), "voice": ("text-to-speech", "tts"), "picture": ("text-to-image",)}
REWRITES = re.compile(r"-PE-|prompt[-_ ]?enhanc", re.I)     # models that only rewrite the words a picture is asked for with: they write no talk


def chats(model: dict) -> bool:
    """Of a model whose kind fits the chat job: does it write talk? (Not one that only rewrites picture prompts.)"""
    return not (REWRITES.search(str(model.get("id") or "")) or "Prompt Enhance" in (model.get("can") or model.get("supported") or []))


ASKS = {"decision": "decision model (a “Text Classification” model such as KnowLine)", "chat": "chat model", "embedding": "embedding model", "voice": "voice model",
        "picture": "picture model (a “Text-to-Image” one, such as Z-Image-Turbo)"}
ADD_ON = re.compile(r"background-?remove|object-?remove|outpaint|inpaint|upscal|design-?sheet|-edit\b", re.I)      # picture models made for one job: not for painting a town
SOFT = ("voice",)                       # jobs a town can do without: they never make it wait
DESCRIBED = re.compile(r"voice-?design", re.I)      # voice models that make a voice from a description in words
CLONES = re.compile(r"voice-?clone|tts\S*[-_]base\b", re.I)      # and those that copy a voice from a recording: of use beside one that can make the voice to copy
VOICED = ((re.compile(r"supertonic", re.I), ("F1", "F2", "F3", "F4", "F5", "M1", "M2", "M3", "M4", "M5")),)      # voice models with voices of their own, and the names they answer
# The chat models a town takes by itself, the first of them that is on the Tiiny and fits beside what is loaded.
# Measured on a Tiiny on 2026-11-29 with the same six talks (docs/DEVICE_NOTES.md): the first two write a town's talk more
# naturally than Qwen3-8B and as fast (1.2 to 1.3 s a line), but take more of the NPU. Any other can be chosen.
PREFER = {"chat": ("Qwen/Qwen3.6-35B-A3B", "google/gemma-4-26B-A4B-it", "Qwen/Qwen3-8B")}
SPARE = 10                              # of the NPU, kept free when a larger chat model is taken by choice: for the models chosen after it (remembering, a voice)
ABOUT = {"Qwen/Qwen3.6-35B-A3B": "writes a town’s talk more naturally than Qwen3-8B and as fast (1.3 s a line, measured)",        # what was measured of a chat model, for whoever chooses one
         "google/gemma-4-26B-A4B-it": "writes more naturally than Qwen3-8B and as fast (1.2 s a line, measured), in plainer words",
         "Qwen/Qwen3.8-27B": "wrote best of those tried, but a line takes three times as long (3.7 s, measured)",
         "zai-org/GLM-4.7-Flash": "writes well; a line takes 2.2 s (measured)",
         "Qwen/Qwen3-8B": "the smallest that does the job: 1.2 s a line (measured), in rougher words"}     # to (found by asking: any other name is refused)


def voice_kind(model) -> str:
    """What sort of voice model this is: "named" (it has voices of its own whose names are known), "described" (it
    makes a voice from a description in words), "copies" (it speaks in the voice of a recording) or "plain". By what
    the device says the model can do ("supported"); by its name where the device says nothing. `model`: an entry of
    the device's model list, or just a model's name."""
    m = model if isinstance(model, dict) else {"id": model}
    mid, said = str(m.get("id") or ""), m.get("supported") if isinstance(m.get("supported"), list) else []
    if voices_of(mid):
        return "named"
    if "Voice Design" in said or (not said and DESCRIBED.search(mid)):
        return "described"
    if "Voice Clone" in said or (not said and CLONES.search(mid)):
        return "copies"
    return "plain"


def voices_of(model: str, sex: str = "") -> tuple:
    """The names of a voice model's own voices; () for one that has none, or whose names aren't known. `sex`: only
    those of a woman ("she") or of a man ("he"), where the names say which (F1 … M5); all of them where they don't."""
    names = next((names for known, names in VOICED if known.search(str(model))), ())
    return tuple(n for n in names if voice_sex(n) == sex) or names if sex else names


def voice_sex(name: str) -> str:
    """Whose voice a named voice is, as its name says: "she" (F1), "he" (M3), "" when the name doesn't tell."""
    return {"F": "she", "M": "he"}.get(str(name)[:1], "") if re.fullmatch(r"[FM]\d+", str(name)) else ""


def revoice(data: bytes, factor: float) -> bytes:
    """The same recording played `factor` times as fast, and that much higher. A WAV says how fast it is to be played,
    so only that number changes. (This is how ten voices become thirty, and a grown-up's voice a small creature's.)"""
    try:
        i = data.index(b"fmt ")
        rate, flow = int.from_bytes(data[i + 12:i + 16], "little"), int.from_bytes(data[i + 16:i + 20], "little")
    except ValueError:
        return data
    if not rate or abs(factor - 1.0) < 0.005:
        return data
    new = max(4000, min(192000, int(round(rate * factor))))
    return data[:i + 12] + new.to_bytes(4, "little") + int(round(flow * new / rate)).to_bytes(4, "little") + data[i + 20:]


AT_ONCE = 2         # decisions that may be on their way to the Tiiny at the same time (see Scheduler.ask)


def short(model: str) -> str:
    return str(model).split("/")[-1]


class Scheduler:
    QUIET = 20.0     # seconds the Tiiny must have been free of other apps' work before the town goes on
    BACK = 120.0     # seconds before the town asks again for room that was taken from it
    CHECK = 3.0      # while all is well, look again this often
    BUDGET = 30000   # tokens the chat model may write for the town in an hour (it writes about 68,000 flat out)
    STALE = 12.0     # seconds the last good look at the device stands when one read of it fails

    def __init__(self, device, roles=("decision",), models=None, clock=time.monotonic, budget=None):
        self.device, self.roles, self.clock = device, tuple(roles), clock
        self.nap = time.sleep                  # how the town waits a moment (tests wait on a clock of their own)
        self.left = {}                         # the town's models that stayed loaded when it let go, because another app was working with them: {model: [apps]}
        self.budget = self.BUDGET if budget is None else budget
        self._wrote = collections.deque()
        self.named = dict(models or {})          # role -> a model the user asked for
        self.picked = {}                         # role -> the model in use
        self.ours = set()                        # models the town loaded itself
        self.held = False
        self.eager = False                       # asked to take the Tiiny up again: load the models now, not when a bot next needs one
        self.lock = threading.RLock()
        self.ask = {r: threading.Lock() for r in KIND}   # the device answers one request per model at a time
        # Decisions are the exception: two may be on their way at once. The device still answers them one after the other, but
        # the second is read while the first is being answered: twelve choices took 9.7 s two at a time and 11.3 s one after
        # the other (measured on 2026-12-01; three or four at a time were no quicker than two).
        self.ask["decision"] = threading.BoundedSemaphore(AT_ONCE)
        self._ok_until = 0.0
        self._other_at = None
        self._seen, self._gone = set(), {}
        self.have, self.lacks = set(), {}        # jobs the town can do without: those whose model is loaded now, and why the others aren't
        self.paints = None                       # the picture model the town would paint with, as last seen on the Tiiny ("": none; None: not looked yet)
        self.painting = ""                       # the picture model the town has borrowed just now, to paint
        self._list, self._list_at = None, 0.0
        self.meter = None                        # called for every request: meter(role, model, purpose, bot, seconds, read, written, prompt, answer)
        self.sampling = {}                       # further fields for every chat request (how freely the model draws its words)
        self._view, self._info, self._count, self._good = None, None, None, None
        self.stats = {"decisions": 0, "decision_s": 0.0, "chats": 0, "chat_s": 0.0, "read": 0, "written": 0, "embeddings": 0, "since": time.time()}

    # -- which models ------------------------------------------------------------------------------------------------
    def _models(self, fresh=False) -> list:
        now = self.clock()
        if fresh or self._list is None or now - self._list_at > 300:
            self._list, self._list_at = self.device.models(), now
        return self._list

    def _share(self, mid) -> float:
        for m in self._models():
            if m["id"] == mid:
                return float(m.get("npu_usage") or 0)
        return 0.0

    def model(self, role, running=()) -> str:
        """The model for a role: the one named when starting, else one that is loaded, else the usual one (for talk:
        the best of those measured that is on the Tiiny and fits beside what is loaded), else the one that takes the
        least room."""
        if role in self.picked:
            return self.picked[role]
        models = self._models()
        ids = {m["id"] for m in models}
        want = self.named.get(role)
        if want:
            if want not in ids:
                models = self._models(fresh=True)
                if want not in {m["id"] for m in models}:
                    raise Unavailable(f"The Tiiny has no model called {want}.", "model")
            self.picked[role] = want
            return want
        fits = [m for m in models if any(k in str(m.get("type") or "").lower() for k in KIND[role]) and (role != "chat" or chats(m))]
        if role == "voice":                    # not the ones that only copy a voice from a recording: such a one serves beside another (copier())
            fits = [m for m in fits if voice_kind(m) != "copies"]
        if not fits:
            raise Unavailable(f"The Tiiny has no {ASKS[role]}. Download one in its model list.", "model")
        # for voices: first one with voices of its own (each inhabitant keeps one, and a line takes a second), then one that makes a voice from a description
        rank = lambda m: ("named", "described", "plain").index(voice_kind(m)) if role == "voice" else 0
        prefer = PREFER.get(role, ())
        taken = sum(self._share(x) for x in set(running) | set(self.picked.values()))          # what is loaded, and what was chosen for the jobs before this one
        roomy = lambda m: m["id"] in running or taken + float(m.get("npu_usage") or 0) + SPARE <= 100
        order = lambda m: prefer.index(m["id"]) if m["id"] in prefer and (roomy(m) or m["id"] == prefer[-1]) else len(prefer)      # (the last of them is the usual one whatever is loaded: for it the town waits, as it always did)
        fits.sort(key=lambda m: (rank(m), m["id"] not in running, order(m), float(m.get("npu_usage") or 999), m["id"]))
        self.picked[role] = fits[0]["id"]
        return self.picked[role]

    def copier(self) -> str:
        """The model that speaks in a voice once it has a sample of it, for a town whose voice model makes voices from
        descriptions: with it every inhabitant's voice is made once and kept. "" when the Tiiny has none."""
        mid = self.picked.get("voice") or ""
        if self._voice(mid) != "described":
            return ""
        near = lambda m: (m["id"].split("/")[0] != mid.split("/")[0], float(m.get("npu_usage") or 999), m["id"])      # one of the same family first
        return next((m["id"] for m in sorted(self._models(), key=near) if any(k in str(m.get("type") or "").lower() for k in KIND["voice"]) and voice_kind(m) == "copies"), "")

    def _voice(self, mid: str) -> str:
        """voice_kind() of a model by its name, from the device's list if that is at hand."""
        try:
            return voice_kind(next((m for m in self._models() if m["id"] == mid), mid))
        except Unavailable:
            return voice_kind(mid)

    def voice_mode(self) -> str:
        """How the town's voices come about: "" (it has none), "none" (no voice model on the Tiiny), "named" (the
        model has voices of its own: each inhabitant gets one and keeps it), "copied" (a voice is made for each
        inhabitant once, and every line is spoken in it), "described" (every line is made anew from a description of
        the voice: it can wander), "one" (one voice for all, played higher or lower for each)."""
        if "voice" not in self.roles:
            return ""
        mid = self.picked.get("voice") or ""
        if not mid:
            return "none"
        kind = self._voice(mid)
        if kind == "described":
            return "copied" if "copier" in self.have else "described"
        return "named" if kind == "named" else "one"

    # -- may the town think now? -------------------------------------------------------------------------------------
    def ready(self):
        """Returns when the town may use the Tiiny now; otherwise raises Unavailable with the reason."""
        with self.lock:
            now = self.clock()
            if self.held:
                raise Unavailable("The town has let go of the Tiiny. It goes on when you press Resume.", "held")
            if now < self._ok_until:
                return
            run, pend = self.device.running()          # raises when the Tiiny is off or locked
            others = self.device.others_busy()
            if others:
                self._other_at = now
                raise Unavailable(f"The Tiiny is working for {' and '.join(others)}. The town waits until it is free.", "busy")
            if self._other_at is not None and now - self._other_at < self.QUIET:
                raise Unavailable(f"The Tiiny was just in use. The town goes on in {int(self.QUIET - (now - self._other_at)) + 1} s if it stays free.", "busy")
            for role in sorted(self.roles, key=lambda r: r in SOFT):      # what the town can't do without comes first
                try:
                    mid = self.model(role, run)
                    self._have(role, mid, run, pend, now)
                    if role in SOFT:
                        self.have.add(role)
                        self.lacks.pop(role, None)
                except Unavailable as e:
                    if role not in SOFT:
                        raise
                    self.have.discard(role)
                    self.lacks[role] = str(e)
            self.paints = self.painter()                   # (a picture model is only loaded to paint: see paint())
            if "voice" in self.have and self.copier():     # and the model that keeps each voice the same, where the town's voices are made from descriptions
                try:
                    self._have("copier", self.copier(), run, pend, now)
                    self.have.add("copier")
                except Unavailable:
                    self.have.discard("copier")            # without it every line is made anew: the voices are there all the same
            else:
                self.have.discard("copier")
            self._ok_until = now + self.CHECK
            self.eager = False

    def _have(self, role, mid, run, pend, now):
        """See to it that a role's model is loaded: returns when it is, loads it when there is room, and says why not
        otherwise (by raising Unavailable; for a job the town can do without, ready() lets that pass)."""
        if mid in run:
            self._seen.add(mid)
            self._gone.pop(mid, None)
            return
        if pend:                               # one load at a time, its own or anyone's
            raise Unavailable(f"Loading {' and '.join(short(m) for m in pend)} on the Tiiny…", "loading")
        if mid in self._seen:                  # it was there and isn't any more: someone took the room
            self._seen.discard(mid)
            self.ours.discard(mid)
            self._gone[mid] = now
        if mid in self._gone and now - self._gone[mid] < self.BACK:
            raise Unavailable(f"{short(mid)} was unloaded on the Tiiny, so someone needed the room. The town asks again in "
                              f"{int(self.BACK - (now - self._gone[mid])) + 1} s.", "model")
        there = sorted(set(run) | set(pend))
        used = sum(self._share(x) for x in there)
        need = self._share(mid)
        if used + need > 100:
            raise Unavailable(f"No room on the Tiiny for {short(mid)} ({need:g}% of the NPU): {', '.join(short(x) for x in there)} "
                              f"take{'s' if len(there) == 1 else ''} {used:g}%. The town waits; it never unloads a model it didn't load.", "model")
        self.device.load(mid)
        self.ours.add(mid)
        self._gone.pop(mid, None)
        raise Unavailable(f"Loading {short(mid)} on the Tiiny…", "loading")

    def _failed(self):
        self._ok_until = 0.0

    # -- painting ----------------------------------------------------------------------------------------------------
    PAINT_LOAD = 120.0   # seconds a picture model may take to load

    def painter(self) -> str:
        """The picture model the town paints with: the one named when starting (if the Tiiny has it), else of the
        Tiiny's "Text-to-Image" models a plain one (not an add-on made for a single job) that takes the least room.
        "" when there is none."""
        try:
            models = self._models()
        except Unavailable:
            return self.paints or ""
        want = self.named.get("picture")
        if want:
            return want if want in {m["id"] for m in models} else ""
        fits = sorted((m for m in models if any(k in str(m.get("type") or "").lower() for k in KIND["picture"])),
                      key=lambda m: (bool(ADD_ON.search(m["id"])), float(m.get("npu_usage") or 999), m["id"]))
        return fits[0]["id"] if fits else ""

    def paint(self, prompt: str, width: int, height: int, bot: str = "") -> bytes:
        """A picture painted by the Tiiny's picture model (painter()), as PNG bytes. The model is loaded for it when
        it isn't, and given back right after: it takes room the town's own models don't need in between. Raises
        Unavailable when there is none, no room beside what is loaded, or the Tiiny is at work for someone else."""
        with self.ask["picture"]:
            mid = self.painter()
            if not mid:
                raise Unavailable(f"The Tiiny has no {ASKS['picture']}.", "model")
            run, pend = self.device.running()
            others = self.device.others_busy()
            if others:
                raise Unavailable(f"The Tiiny is working for {' and '.join(others)}. The painting waits until it is free.", "busy")
            borrowed = mid not in run
            if borrowed:
                if pend:
                    raise Unavailable(f"Loading {' and '.join(short(m) for m in pend)} on the Tiiny…", "loading")
                used, need = sum(self._share(x) for x in run), self._share(mid)
                if used + need > 100:
                    raise Unavailable(f"No room on the Tiiny for {short(mid)} ({need:g}% of the NPU) beside {', '.join(short(x) for x in run)} ({used:g}%): "
                                      "the town never unloads a model it didn't load, so there is no painting.", "model")
                self.device.load(mid)
                with self.lock:
                    self.ours.add(mid)
            with self.lock:
                self.painting = mid
            try:
                for _ in range(int(self.PAINT_LOAD)):        # (measured: Z-Image-Turbo is there 3 s after it was asked for)
                    if not borrowed or mid in self.device.running()[0]:
                        break
                    self.nap(1.0)
                else:
                    raise Unavailable(f"{short(mid)} did not load on the Tiiny.", "model")
                t0 = self.clock()
                data = self.device.paint(mid, prompt, width, height)
                self._note("picture", mid, "paint", bot, self.clock() - t0, prompt=prompt)
                return data
            finally:
                if borrowed:
                    try:
                        self.device.unload(mid)
                    except Unavailable:
                        pass
                with self.lock:
                    self.painting = ""
                    if borrowed:
                        self.ours.discard(mid)

    # -- asking ------------------------------------------------------------------------------------------------------
    def _note(self, role, model, purpose, bot, seconds, read=0, written=0, prompt="", answer=""):
        if self.meter:
            try:
                self.meter(role, model, purpose, bot, seconds, read, written, prompt, answer)
            except Exception:                    # the count must never stop the town
                pass

    def decide(self, state: str, questions: dict, timeout=60, purpose="choice", bot="") -> dict:
        # A choice of one is no question. The Tiiny refuses it, and with it everything else in the same request (400:
        # "choice needs 2..255 criteria, got 1"), so it is never sent: what would be answered is known.
        known = {qid: {label: 1.0 for label in q["criteria"]} for qid, q in questions.items() if q["type"] == "choice" and len(q["criteria"]) < 2}
        questions = {qid: q for qid, q in questions.items() if qid not in known}
        if not questions:
            return known
        mid = self.model("decision")
        with self.ask["decision"]:
            t0 = self.clock()
            try:
                out = self.device.decide(mid, state, questions, timeout)
            except Unavailable:
                self._failed()
                raise
            took = self.clock() - t0
            read = self.device.read_now() if hasattr(self.device, "read_now") else getattr(self.device, "read_last", 0)
            with self.lock:
                self.stats["decisions"] += 1
                self.stats["decision_s"] += took
        asked = state + "".join(f"\n\n{q.get('instructions', '')}" + "".join(f"\n  - {text}" for text in (q.get("criteria") or {}).values()) for q in questions.values())
        self._note("decision", mid, purpose, bot, took, read, 0, asked, json.dumps(out, separators=(",", ":")))
        return dict(out, **known)

    def chat(self, system: str, user: str, max_tokens=60, thinking=False, purpose="", bot="", on_text=None, stop=None, cool=None) -> str:
        """`on_text`: called with each piece of the answer as it is written. `stop`: where the model is to stop writing
        (a list of strings; the answer ends before the first of them)."""
        mid = self.model("chat")
        with self.ask["chat"]:
            t0 = self.clock()
            try:
                more = dict(self.sampling, **({"stop": list(stop)} if stop else {}), **({"temperature": cool} if cool is not None else {}))        # (`cool`: how freely the words are drawn for this one request: low for what must stay with what it was told)
                text, usage = self.device.chat(mid, system, user, max_tokens, thinking, on_text=on_text, more=more)
            except Unavailable:
                self._failed()
                raise
            took = self.clock() - t0
            self.stats["chats"] += 1
            self.stats["chat_s"] += took
            self.stats["read"] += usage["read"]
            self.stats["written"] += usage["written"]
            self._wrote.append((self.clock(), usage["written"]))
        self._note("chat", mid, purpose, bot, took, usage["read"], usage["written"], user, text)
        return text

    def written_this_hour(self) -> int:
        now = self.clock()
        while self._wrote and now - self._wrote[0][0] > 3600:
            self._wrote.popleft()
        return sum(n for _, n in self._wrote)

    def over_budget(self, part=1.0) -> bool:
        """Has the chat model written more for the town in the last hour than `part` of its budget?"""
        return self.written_this_hour() > self.budget * part

    def embed(self, texts: list, purpose="memory", bot="") -> list:
        mid = self.model("embedding")
        with self.ask["embedding"]:
            t0 = self.clock()
            try:
                out = self.device.embed(mid, texts)
            except Unavailable:
                self._failed()
                raise
            took = self.clock() - t0
            self.stats["embeddings"] += len(texts)
        self._note("embedding", mid, purpose, bot, took, 0, 0, " | ".join(str(t)[:300] for t in texts), "")
        return out

    def speak(self, text: str, voice=None, bot: str = "") -> bytes:
        """A line spoken by the voice model, as a WAV. `voice` says in whose voice: {"kind": "named", "name", "rate"},
        {"kind": "copied", "wav", "said"}, {"kind": "described", "describe"} or {"kind": "one", "rate"} (a plain
        description in words also does). Raises Unavailable when there is no voice to be had right now; whoever asked
        then simply goes without."""
        if "voice" not in self.have:               # never asked of a model that isn't loaded
            raise Unavailable(self.lacks.get("voice") or "The town's voice isn't ready yet.", "model")
        voice = {"kind": "described", "describe": voice} if isinstance(voice, str) else dict(voice or {})
        kind, mid = voice.get("kind") or "", self.model("voice")
        with self.ask["voice"]:
            t0 = self.clock()
            try:
                if kind == "named":
                    data = revoice(self.device.speak(mid, text, voice=voice.get("name") or ""), voice.get("rate") or 1.0)
                elif kind == "copied" and voice.get("wav") and "copier" in self.have:
                    mid = self.copier()
                    data = self.device.speak(mid, text, sample=voice["wav"], said=voice.get("said") or "")
                elif self._voice(mid) == "described":
                    data = self.device.speak(mid, text, voice.get("describe") or "")
                else:
                    data = revoice(self.device.speak(mid, text), voice.get("rate") or 1.0)
            except Unavailable:
                self.have.discard("voice")         # until the next look at the device says it is there
                self._failed()
                raise
            took = self.clock() - t0
            self.stats["spoken"] = self.stats.get("spoken", 0) + 1
        how = voice.get("name") or voice.get("describe") or ("in a copied voice" if kind == "copied" else "")
        self._note("voice", mid, "speech", bot, took, 0, 0, (how + " | " if how else "") + text, f"{len(data)} bytes of sound")
        return data

    def sample(self, describe: str, text: str, bot: str = "") -> bytes:
        """A voice made from a description, saying `text`: the sample every later line of that inhabitant is spoken from."""
        if "voice" not in self.have:
            raise Unavailable(self.lacks.get("voice") or "The town's voice isn't ready yet.", "model")
        mid = self.model("voice")
        with self.ask["voice"]:
            t0 = self.clock()
            try:
                data = self.device.speak(mid, text, describe)
            except Unavailable:
                self._failed()
                raise
            took = self.clock() - t0
        self._note("voice", mid, "voice", bot, took, 0, 0, describe + " | " + text, f"{len(data)} bytes of sound")
        return data

    def voices(self, on: bool) -> list:
        """Switch the town's voices on or off. Off gives the voice model back if the town had loaded it."""
        with self.lock:
            gave = []
            if on and "voice" not in self.roles:
                self.roles = self.roles + ("voice",)
            elif not on and "voice" in self.roles:
                self.roles = tuple(r for r in self.roles if r != "voice")
                also = self.copier()
                for mid in (self.picked.pop("voice", None), also):
                    if mid in self.ours:
                        try:
                            self.device.unload(mid)
                            gave.append(mid)
                        except Unavailable:
                            pass
                        self.ours.discard(mid)
                    self._seen.discard(mid)
            self.have.discard("voice")
            self.have.discard("copier")
            self.lacks.pop("voice", None)
            self._ok_until, self._view = 0.0, None
            return gave

    # -- what the viewer may change --------------------------------------------------------------------------------
    def set_model(self, role: str, model: str) -> list:
        """Use another model for a role from now on. The one the town had loaded for it is given back. Returns what
        was unloaded."""
        with self.lock:
            old = self.picked.pop(role, None) or self.named.get(role)
            self.named[role] = model
            gave = []
            if old and old != model and old in self.ours and old not in (self.picked.get(r) or self.named.get(r) for r in self.roles if r != role):
                try:
                    self.device.unload(old)
                    gave.append(old)
                except Unavailable:
                    pass
                self.ours.discard(old)
            self._seen.discard(old)
            self._gone.pop(old, None)
            self.have.discard(role)
            self._ok_until, self._view = 0.0, None
            return gave

    # -- a look at the device, for the page ---------------------------------------------------------------------------
    def overview(self) -> dict:
        """What the Tiiny is doing right now: what is loaded and whose it is, who is working on it, its memory, and
        its own count of the town's tokens. Only reads; kept a few seconds; never raises."""
        now = self.clock()
        with self.lock:
            if self._view and now - self._view[0] < 3:
                return self._view[1]
        out = {"reachable": True, "why": "", "kind": "", "models": [], "used": 0.0, "busy": [], "memory": None, "util": None, "device": {}, "count": None, "fits": {}}
        try:
            run, pend = self.device.running()
            catalog = {m["id"]: m for m in self._models()}
            mine = {self.picked.get(r) or self.named.get(r): r for r in self.roles}
            if "copier" in self.have:              # the model that speaks each line in an inhabitant's kept voice
                mine[self.copier()] = "copier"
            if self.painting:                      # the picture model, borrowed for a painting
                mine[self.painting] = "picture"
            for mid in run + [p for p in pend if p not in run]:
                share = float(catalog.get(mid, {}).get("npu_usage") or 0)
                out["models"].append({"id": mid, "share": share, "ours": mid in self.ours, "role": mine.get(mid, ""), "loading": mid in pend and mid not in run,
                                      "type": str(catalog.get(mid, {}).get("type") or "")})
                out["used"] += share
            for role in self.roles:              # the models that could do each job, for choosing another
                out["fits"][role] = [dict({"id": m["id"], "share": float(m.get("npu_usage") or 0)}, **({"about": ABOUT[m["id"]]} if role == "chat" and m["id"] in ABOUT else {})) for m in sorted(catalog.values(), key=lambda m: m["id"])
                                     if any(k in str(m.get("type") or "").lower() for k in KIND[role]) and not (role == "voice" and voice_kind(m) == "copies") and (role != "chat" or chats(m))]
            npu = self.device.npu()
            for occ in npu.get("occupants") or []:
                for m in (occ.get("activate_model") or []) if isinstance(occ, dict) else []:
                    for task in m.get("active_tasks") or []:
                        out["busy"].append({"app": str(task.get("display_type") or task.get("app_id") or occ.get("app_id") or "API"), "model": str(m.get("model_name") or ""),
                                            "what": str(task.get("modality") or "")})
            dev = (npu.get("devices") or [None])[0]
            if isinstance(dev, dict) and dev.get("mem_total_mb"):
                out["memory"] = [round(float(dev.get("mem_used_mb") or 0) / 1024, 1), round(float(dev["mem_total_mb"]) / 1024, 1)]
                out["util"] = dev.get("util_percent")
        except Unavailable as e:
            if e.kind in ("off", "error") and self._good and now - self._good[0] < self.STALE:
                return self._good[1]             # one read that failed isn't a Tiiny that is gone (seen once in some 470 looks)
            out.update(reachable=False, why=str(e), kind=e.kind)
        if out["reachable"]:
            if self._info is None or now - self._info[0] > 600:
                try:
                    info = self.device.info()
                    self._info = (now, {"name": str(info.get("device_name") or info.get("device_model_name") or "Tiiny"), "os": str(info.get("tiiny_os") or ""),
                                        "memory": str(info.get("ram") or "")})
                except Unavailable:
                    self._info = (now, {})
            if self._count is None or now - self._count[0] > 30:
                try:
                    self._count = (now, self.device.counted())
                except Unavailable:
                    self._count = (now, None)
            out["device"], out["count"] = self._info[1], self._count[1]
        with self.lock:
            self._view = (now, out)
            if out["reachable"]:
                self._good = (now, out)
        return out

    # -- letting go --------------------------------------------------------------------------------------------------
    LEAVE = 10.0     # seconds the town waits, when it stops, for another app to finish what it is doing with one of the town's models

    def _give_back(self, patient=False) -> list:
        """Unload what the town loaded. Not a model another app is working with at this moment (the Tiiny's own software
        was seen doing a job on a town's chat model): with `patient` the town waits a little for that to end; a model
        still in use then stays loaded, stays the town's to give back, and is named in `self.left`."""
        done, self.left = [], {}
        used = lambda: {m: apps for m, apps in self._in_use().items() if m in self.ours}
        busy, end = used(), self.clock() + self.LEAVE
        while patient and busy and self.clock() < end:
            self.nap(1.0)
            busy = used()
        for mid in sorted(self.ours):
            if mid in busy:
                self.left[mid] = busy[mid]
                continue
            try:
                self.device.unload(mid)
                done.append(mid)
            except Unavailable:
                pass
        self.ours.intersection_update(self.left)
        self._seen.clear()
        self._gone.clear()
        self.have.clear()
        self._ok_until = 0.0
        return done

    def _in_use(self) -> dict:
        try:
            return self.device.in_use()
        except Unavailable:
            return {}

    def release(self) -> list:
        """Free the Tiiny now: unload what the town loaded, and don't use the device until resume()."""
        with self.lock:
            self.held = True
            return self._give_back()

    def resume(self):
        with self.lock:
            self.held = False
            self.eager = True
            self._ok_until = 0.0

    def close(self) -> list:
        """The town stops: give back the models it loaded (see _give_back for the one another app is working with)."""
        with self.lock:
            return self._give_back(patient=True)

    def status(self) -> dict:
        s = dict(self.stats)
        return {"models": {r: self.picked.get(r) or self.named.get(r) or "" for r in self.roles}, "ours": sorted(self.ours), "held": self.held,
                "voices": self.voice_mode(), "copier": self.copier() if "voice" in self.roles else "",
                "voice_ready": "voice" in self.have, "voice_why": "" if "voice" in self.have else self.lacks.get("voice", ""), "painter": self.paints or "",
                "decisions": s["decisions"], "decision_s": round(s["decision_s"] / s["decisions"], 2) if s["decisions"] else None,
                "chats": s["chats"], "chat_s": round(s["chat_s"] / s["chats"], 1) if s["chats"] else None, "read": s["read"], "written": s["written"],
                "hour": self.written_this_hour(), "budget": self.budget, "since": s["since"]}
