"""A stand-in Tiiny for the tests: a small web server on this computer that answers the way the device does, in the
formats written down in docs/DEVICE_NOTES.md. Nothing here ever reaches a real device."""
import collections
import json
import re
import socket
import threading
import time
import urllib.parse
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DECISION, CHAT, EMBED, BIG = "PelaAI/KnowLine-4B-Gen5.5", "Qwen/Qwen3-8B", "Qwen/Qwen3-Embedding-0.6B", "Other/Big-Model"
VOICE, CLONE, NAMED = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", "Qwen/Qwen3-TTS-12Hz-1.7B-Base", "Supertone/supertonic-3"
PAINTER, ADD_ON = "Tongyi-MAI/Z-Image-Turbo", "fal/FLUX.2-klein-4B-Background-Remove"       # picture models: the plain one, and an add-on for one job that takes less room
NAMES = ("F1", "F2", "F3", "F4", "F5", "M1", "M2", "M3", "M4", "M5")       # the voices the last one has, as the real one answered when asked
MODELS = [{"id": DECISION, "type": "Text Classification", "npu_usage": 17}, {"id": CHAT, "type": "Text Generation", "npu_usage": 28},
          {"id": EMBED, "type": "Text Embedding", "npu_usage": 1}, {"id": BIG, "type": "Text Generation", "npu_usage": 90},
          {"id": "Other/Small-Chat", "type": "Text Generation", "npu_usage": 20},
          {"id": CLONE, "type": "Text-to-Speech", "npu_usage": 5, "supported": ["Voice Clone"]}, {"id": VOICE, "type": "Text-to-Speech", "npu_usage": 5, "supported": ["Voice Design"]},
          {"id": NAMED, "type": "Text-to-Speech", "npu_usage": 0, "supported": ["Custom Voice"]},
          {"id": PAINTER, "type": "Text-to-Image", "npu_usage": 23}, {"id": ADD_ON, "type": "Text-to-Image", "npu_usage": 19}]
SHOP = [{"model_id": "Other/Tiny-Voice", "type": "Text-to-Speech", "npu_usage": "0", "params": "82M", "supported": ["Custom Voice"], "tags": [{"size": 263000000}]},       # in the store, not on the device
        {"model_id": "Other/Fine-Chat", "type": "Text Generation", "npu_usage": "27", "params": "20B", "supported": ["Reasoning"], "tags": [{"size": 13000000000}]},
        {"model_id": "Other/Picture-Words", "type": "Text Generation", "npu_usage": "19", "params": "7B", "supported": ["Prompt Enhance"], "tags": [{"size": 5000000000}]},
        {"model_id": "Other/Voice-Copier", "type": "Text-to-Speech", "npu_usage": "4", "params": "1B", "supported": ["Voice Clone"], "tags": [{"size": 900000000}]}]
KEY = "test-key-not-a-real-one"
PASSWORD = "the-test-password"


def odds_for(state: str, labels: list, lean: dict) -> dict:
    """Odds a sensible model might give: even, leaning to what the state's words call for and to `lean`."""
    w = {k: float(lean.get(k, lean.get(k.split(":")[0], 1.0))) for k in labels}
    if "may propose a custom" in state and "own" in w and not any(k in lean for k in w):       # asked which custom it proposes: one of its own making, unless a test leans it to one that counts
        w["own"] *= 400
    for words, label, by in (("starving", "eat", 9), ("starving", "food", 9), ("very hungry", "eat", 5), ("very hungry", "food", 4), ("hardly stand", "sleep", 12),
                             ("longs for sleep", "sleep", 8), ("creatures of the town sleep", "sleep", 4), ("feels lonely", "company", 5),
                             ("The bell has rung", "attend", 14)):
        if words in state and label in w:
            w[label] *= by
    total = sum(w.values()) or 1.0
    return {k: v / total for k, v in w.items()}


def refused(questions: dict, words: str = "") -> str:
    """What the real one says when it refuses a request for decisions, as far as that is known ("" when it answers):
    a choice of one, above all. This stand-in used to answer those, and so no test saw what stopped towns for good on
    a Tiiny (issue 1). `words`: a question that holds these is refused as well (a refusal nobody has thought of)."""
    if len(questions) > 64:
        return "at most 64 are supported"
    for qid, q in questions.items():
        if q["type"] == "choice" and not 2 <= len(q["criteria"]) <= 255:
            return f"questions.{qid}: choice needs 2..255 criteria, got {len(q['criteria'])}"
        if words and words in q.get("instructions", ""):
            return f"questions.{qid}: refused by the test"
    return ""


TALKS = (   # for a stand-in that is to keep a town talking (`vary`): a real model writes something new each time, and a town refuses what was said before
    ("The berries by the grey rocks are ripe.", "Then I take a basket there at noon.", "One will pick berries at noon."),
    ("A heron stood in the reeds this morning.", "It comes whenever the mist lifts.", "They watched for the heron."),
    ("My feet ache from carrying planks.", "Sit a while, the planks can wait.", "One rests its feet."),
    ("The shallows were full of small fish.", "Small fish grow, leave them a season.", "The small fish are left alone."),
    ("Did you taste the water of the spring?", "Sweet, and cold enough to hurt.", "Both like the spring."),
    ("I dreamt of the far shore again.", "Dreams like that want a boat.", "A boat was spoken of."),
    ("The old pine lost a branch last night.", "Good kindling, if nobody claims it.", "The branch becomes kindling."),
    ("Clouds are piling up behind the ridge.", "Then the washing comes in early.", "They expect a shower."),
    ("Who sows the upper patch this year?", "Whoever wakes first, I would say.", "The early one sows."),
    ("The moon was huge over the roofs.", "I slept through it, as always.", "One of them missed the moon."),
    ("Your hammer rings clearer than mine.", "It is the handle, ash and not oak.", "An ash handle is better."),
    ("Somebody left a pebble on my doorstep.", "A gift, or a child's joke.", "Nobody knows about the pebble."),
)


CUSTOMS = ("We greet each other in the morning.", "We leave the last berries on every bush.", "We mend what we break.", "We share our fire with whoever is cold.",
           "We keep quiet by the water at dawn.", "We eat together when the day is done.", "We carry for those who cannot.", "We ask before we take.")
FOR = ("Yes, I am for it! It will do the town good.", "I say yes. We have needed this for a long time.", "For it, gladly. That is how neighbours live.", "Aye, I am for it, and I will keep to it.")
AGAINST = ("No, I am against it. Nobody tells me how to live.", "I say no. We have managed well without it.", "Against it! That only makes for trouble.", "No. It is more than I can promise.")
MUSINGS = ("The wood smells good when it is wet.", "My feet know this path better than I do.", "Somebody ought to mend that fence.", "I could sleep right here in the grass.",
           "The water looks colder than yesterday.", "A few more berries and the basket is full.", "That cloud is shaped like a fish.", "It is quiet without the others about.")


def painting(prompt: str, w: int, h: int) -> bytes:
    """A picture as a picture model sends it (a PNG of the size asked for): a sky over land, in colours that come from
    the words, so that two prompts give two pictures."""
    import struct
    c = zlib.crc32(prompt.encode())
    sky, land = bytes(((c >> 16) & 255, (c >> 8) & 255, 200)), bytes((90, (c & 127) + 80, 60))
    rows = b"".join(b"\x00" + (sky if y < h * 0.55 else land) * w for y in range(h))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b"")


def words_for(prompt: str, turn: int = 0) -> str:
    """What a chat model might write for each of the town's prompts (society.py), with the untidiness models add.
    `turn`: for a talk, another exchange each time (0: always the same one)."""
    if "sings the new verse" in prompt:                         # a verse of the town's song, at a feast (as models write one: with a line of its own before it)
        return ("Here is the new verse:\nWe sang beside the fire tonight,\nand every face was warm and bright." if "The verse before went" in prompt
                else "Here is the new verse:\nWe raised our roofs against the rain,\nand stood together through the pain.")
    if "Four short lines about this town" in prompt:             # a wandering bard's song by the fire (engine 31; with a line of its own before it, as models write one)
        return ("Here is my song:\nThey came from afar with nothing but hope,\nand built by the water with timber and rope.\n"
                "The winters were long but the fire burned bright,\nand that is the town that I sing of tonight.")
    if "is a peddler, and has just set up" in prompt:           # what an incident asks to be said (engine 31)
        return "Seeds and honey, and a cat for your mice! Come and see, good people!"
    if "has searched the forest in the dark for" in prompt:
        return "There you are, little one. Come, they are waiting for you at home."
    if "has just won the footrace" in prompt:
        return "My legs are made of wind today!"
    if "Now everyone knows: it was" in prompt:
        return "I told you it was not me. Let us say no more about it."
    if "has found the star that fell" in prompt:
        return "It is warm, like a coal from the sky."
    if "followed an old map out to" in prompt:
        return "The old ones left this for us to find."
    if "has set " in prompt and "heart on something, for the days to come" in prompt:      # what someone thinks of the ambition it has chosen (engine 30)
        return "I have wanted this since the day we came, and now I will do it."
    if "has just finished what" in prompt and "had set" in prompt:     # the maker of a work, when it stands
        return "There it stands, and every board of it is mine."
    if "have chosen where their town is to stand" in prompt:    # a founder, when the founders have chosen where to settle (engine 29)
        return "Here we stay, all of us. The water is close and the wood is near."
    if "propose to carve?" in prompt:                           # words for the town's stone
        return "I propose we carve: “Here we stood together, and the stone remembers.”"
    if "Name this year" in prompt:                              # the chronicler names a year that has ended
        return "The Year of the Long Rain."
    if "paints a picture of" in prompt:                         # how one of them would paint the town
        return "I paint the houses with thatch roofs and the wall around them, seen from the hill. The fire burns in the middle of the town."
    if "A voice that" in prompt and "cannot see" in prompt:      # a question of whoever watches the town
        return "I am well, thank you. The store is nearly full, and I like that."
    if "What has been said so far:" in prompt and "say now?" in prompt:      # the other's answer in a talk whose one side is typed by whoever leads an inhabitant
        return "I had not thought of it that way. Come by the fire tonight." if prompt.count("\n", prompt.index("What has been said so far:")) > 4 else "That is good to hear. Tell me more."
    if "say first?" in prompt:
        return "There you are. I wanted a word with you."
    if "What the town's record tells that may bear on it:" in prompt:      # a question about the town as a whole: the chronicler answers from what it was told (here: from the weightiest sentence)
        told = re.findall(r"^- (.+)$", prompt, re.M)
        return "As the record tells: " + (told[1] if len(told) > 1 else told[0] if told else "the record does not tell.")
    if "tells them of a day from the town's past" in prompt:     # a story by the fire
        told = re.search(r"\(day \d+\): “(.+?)”\n", prompt)
        return "I remember that day well. " + (told.group(1) if told else "We built a great deal.")
    if "A dog came to the town with the trader" in prompt:
        return "Bramble."
    if "says {his} vow" in prompt or "and says her vow to" in prompt or "and says his vow to" in prompt or "says its vow to" in prompt:      # a vow at a wedding
        who = re.search(r"It is the wedding of (\w+) and (\w+)", prompt)
        if "has just said to" in prompt:                            # the second one, who has heard the first
            return f"I will keep your fire burning through every winter, {who.group(2) if who else 'friend'}."
        return f"I will share my roof and my bread with you, {who.group(2) if who else 'friend'}, as long as I live."
    if "to be chosen? One sentence" in prompt:                 # one of the two who stand for an office
        who = re.search(r"Two stand for it, (\w+) and (\w+)\.", prompt)
        return f"I will hear everyone out, {who.group(2) if who else 'friends'} too, and say plainly what was decided."
    built = re.search(r"wants to propose a custom to everyone: that the town build (.+?),", prompt)
    if built:
        return f"We build {built.group(1)}, all of us together."
    if "speaks aloud all the same" in prompt:                   # a wish, spoken to whoever watches over the town
        return "Whoever you are, hear me: we are short of it. Send it to us, I ask you."
    if "gives thanks, aloud" in prompt:
        return "Thank you, whoever you are: you heard me."
    if "call whoever watches over the town" in prompt:          # the name the town gives them (as a model answers: with quotation marks and a full stop)
        return "“The Quiet Eye.”"
    called = re.search(r"wants to propose a custom to everyone: that whoever watches over the town be called (.+?) from now on", prompt)
    if called:
        return f"We call the one who watches over us {called.group(1)} from now on."
    if "Introduce" in prompt:
        who = re.search(r"Introduce (\w+) to someone who has never met (her|him|it)\b", prompt)
        name, he = (who.group(1), {"her": "she", "him": "he"}.get(who.group(2), "it")) if who else ("Korvi", "it")
        return f"{name} is a careful little creature who hums while {he} works and never passes a puddle without a second look."
    if "Tell the story of this day" in prompt:
        return "It was a busy day in the town. A store was marked out near the middle, and the neighbours talked a great deal."
    if "say aloud about it" in prompt:              # the founder's sentence (not: anyone whose day held a site)
        return "Here our store will stand, close to everyone."
    if "set out to do" in prompt:
        return "Today I fetch stone, so that we can build a store.\nI will ask a friend to come along."
    if "steps forward to ask whether" in prompt:                # a stranger asks the assembly whether to stay
        return "I have walked a long way, and I am good with my hands. Let me stay, and I will work beside you."
    if "Write what the two say as a script" in prompt:          # a talk, as a small model writes one: with a stage direction, quotation marks and a sentence too many
        a, b = re.search(r"\n\n(\w+) walks up to (\w+)\.", prompt).groups()
        if "is a trader who goes from town to town" in prompt:
            return f"{a}: What goes on elsewhere, {b}?\n{b}: More than I can carry. I will tell you what I saw on the way.\nSo: {a} heard what goes on elsewhere."
        if "is a stranger who came to" in prompt:
            return f"{a}: Where do you come from, {b}?\n{b}: From far off. I hope to stay here, if the town will have me.\nSo: {a} knows where {b} comes from."
        if "gives" in prompt and re.search(r"two of (?:her|his|its) food", prompt):
            return f"{a}: Here, take this. You look hungry.\n{b}: Thank you, {a}.\nSo: {b} was given food."
        made = re.search(r"has made an? (\w+) for \w+, who has none", prompt)
        if made:
            return f"{a}: I made this {made.group(1)} for you. Winter is long.\n{b}: For me? I will wear it every day.\nSo: {b} has a {made.group(1)} now."
        if turn:
            one, two, came = TALKS[turn % len(TALKS)]
            return f"{a}: {one}\n{b}: {two}\nSo: {came}"
        return (f"{a}: Good morning! Shall we build something together? I have wood. And more.\n{b}: “Yes, let us do that. The town needs a store.”\n"
                f"({a} nods.)\n{a}: Until later, then.\nSo: They agreed to build a store together.")
    if "What goes through" in prompt:                           # a passing thought, for whoever is being followed
        return MUSINGS[turn % len(MUSINGS)] if turn else "I like the smell of the wood today."
    if "Write how it goes on" in prompt:                        # a talk that broke off after its first line
        a, b = re.search(r"\n\n(\w+) has walked up to (\w+)\.", prompt).groups()
        return f"{b}: That is new to me, {a}. Tell me more by the water.\n{a}: Gladly, when the work is done.\nSo: They will meet by the water."
    if "It is evening" in prompt:
        who = re.search(r"begin that line with the name “(\w+)”", prompt)
        return "Today the work on the store mattered most to me. I trust the others a little more now." + (f"\n{who.group(1)} is a good neighbour, if a slow one." if who else "")
    if "life so far" in prompt:
        who = re.search(r"What is known of (\w+)'s life so far", prompt)
        return f"{who.group(1) if who else 'Korvi'} came into the world when the town was young, built and talked a great deal, and made friends."
    if "holds up" in prompt and "newborn" in prompt:            # a parent shows its newborn to the town
        who = re.search(r"holds up (\w+), (?:her|his|its) newborn (\w+)", prompt)
        return f"This is {who.group(1)}, our {who.group(2)}: be good to {'her' if who.group(2) == 'daughter' else 'him'}." if who else "This is our child."
    if "have it out here, before everyone" in prompt:           # two called to have it out at the assembly: as the town was told it would end
        a, b = re.search(r"\n\n?[^\n]*?(\w+) is sore at (\w+):", prompt).groups()
        if "says" in prompt and "is sorry" in prompt:
            return f"{a}: You wronged me, {b}, and everyone here shall know it.\n{b}: I did, and I am sorry for it, before you all.\n{a}: Then let it be good again between us.\n{b}: Gladly."
        return f"{a}: You wronged me, {b}, and everyone here shall know it.\n{b}: I see that otherwise, and I say so calmly.\n{a}: Then we leave it there."
    if "raises" in prompt and "says a few words to everyone" in prompt:        # a word at a feast
        return "Eat, all of you, and sing: we have earned this day together."
    if "words of farewell" in prompt:                           # at a grave
        who = re.search(r"\n\n(\w+) died in the night", prompt)
        return f"{who.group(1) if who else 'Our friend'} built with us from the first day. We will not forget it."
    if "answer, loudly" in prompt:                              # the assembly: a few call out what they make of a proposal, each on its side
        order = re.search(r"in this order: (.+?)\. Begin", prompt).group(1).split(", ")
        return "\n".join(f"{name}: " + (AGAINST if stands_against(prompt, name) else FOR)[(i + turn) % 4] for i, name in enumerate(order))
    if "propose" in prompt:
        return CUSTOMS[(turn + ("something else" in prompt)) % len(CUSTOMS)] if turn else "We share our food with whoever is hungry."
    if "call their child" in prompt:
        return "Korvi."
    if "call it" in prompt or "gives it a name" in prompt:
        return "“The Stone House.”"
    return "Hm."


def stands_against(prompt: str, name: str) -> bool:
    """Which side the writer of an assembly's answers is told a speaker is on: is it against the proposal?"""
    told = prompt.split("answer, loudly, so that all can hear.")[1].split("\n")[0].strip()
    mine = re.search(r"(?:^|\. )" + re.escape(name) + r" [^.]*\.", told)
    return bool(mine) and any(w in mine.group(0) for w in ("against", "none of it", "says no"))


def spoken(text: str, rate: int = 16000, hz: float = 220) -> bytes:
    """A WAV as long as the words would take to say (a third of a second each), with a quiet hum in it: `hz` is the voice."""
    import math, struct
    n = int(rate * max(0.4, 0.33 * len(text.split())))
    pcm = b"".join(struct.pack("<h", int(1200 * math.sin(i * 2 * math.pi * hz / rate))) for i in range(n))
    return b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(pcm)) + pcm


def tone(data: bytes) -> float:
    """The voice of a WAV made by spoken(), in Hz as it would be heard (played as fast as the WAV itself says)."""
    import struct
    i = data.index(b"fmt ")
    rate = struct.unpack("<I", data[i + 12:i + 16])[0]
    j = data.index(b"data", i)
    pcm = struct.unpack(f"<{(len(data) - j - 8) // 2}h", data[j + 8:j + 8 + (len(data) - j - 8) // 2 * 2])
    ups = sum(1 for a, b in zip(pcm, pcm[1:]) if a < 0 <= b)
    return ups / (len(pcm) / rate)


def voice_hz(seed: str) -> float:
    """The hum that stands for a voice: every name, and every description, has its own."""
    return 110.0 + sum(ord(c) * (i + 1) for i, c in enumerate(str(seed))) % 260


def vector(text: str) -> list:
    """A small embedding: texts that share words point the same way. It is the same on every run and every computer
    (Python's own `hash` of a word is another one each time a program starts, so which sentence came out likeliest
    used to change now and then)."""
    v = [0.0] * 32
    for w in text.lower().split():
        v[zlib.crc32(w.strip(".,:;!?“”").encode("utf-8")) % 32] += 1.0
    return v


class FakeTiiny:
    def __init__(self, running=(DECISION,), models=None):
        self.models = [dict(m) for m in (models or MODELS)]
        self.running, self.pending = list(running), {}
        self.locked, self.busy, self.load_time = False, [], 0.0
        self.vary, self.turn = False, 0          # vary: a talk is another exchange each time (for a town that is to keep talking)
        self.lean, self.yes, self.no_odds, self.as_list = {}, 0.8, False, False
        self.refuses = ""                  # a decision question that holds these words is refused (a 400), however often it is asked
        self.say = None                    # set to make the chat model write this, whatever it is asked
        self.newer, self.system = False, "0.0.0"    # newer: it answers like a Tiiny since TiinyOS 0.1.56 (it no longer says its name and version itself); system: its version
        self.names = []                    # names it gives to what was built, one after the other (then the usual one)
        self.delay = {}                    # path -> seconds an answer takes (a real device needs about 0.7 s for a choice)
        self.one_by_one = 0.0              # > 0: like the real device, it answers the requests of one kind one after the other; so many seconds of each
        self.queues = collections.defaultdict(threading.Lock)      # are spent before its turn comes (measured: 0.13 s of a choice of 0.94 s)
        self.shop = [dict(m) for m in SHOP]   # what its store offers beyond what is on it
        self.fetch_time, self.fetch_fails, self.fetched = 0.3, "", {}      # how long a download takes, what it fails with (if set), how far each one is
        self.offline = False               # no way out to the store
        self.counted = {}                  # app -> [prompt tokens, completion tokens, requests]: the device's own statistics (chat only)
        self.passwords = []                # every password that was tried on it
        self.new = False                   # a device nobody has set up yet
        self.painted = []                  # what its picture model was asked to paint (the prompts)
        self.requests, self.lock = [], threading.RLock()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def stream(self, obj):
                """A chat answer the way the device sends it when asked to: piece by piece, as server-sent events."""
                text = obj["choices"][0]["message"]["content"]
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                for piece in re.findall(r"\S+\s*", text):
                    self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": {"content": piece}}]}).encode() + b"\n\n")
                    self.wfile.flush()
                self.wfile.write(b"data: " + json.dumps({"choices": [], "usage": obj["usage"]}).encode() + b"\n\ndata: [DONE]\n\n")

            def reply(self, status, obj):
                data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
                self.send_response(status)
                self.send_header("Content-Type", ("image/png" if obj[:4] == b"\x89PNG" else "audio/wav") if isinstance(obj, bytes) else "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def handle_any(self, method):
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                body = json.loads(raw) if raw else None
                if fake.delay:
                    path, takes = self.path.split("?")[0], fake.delay.get(self.path.split("?")[0], 0)
                    if fake.one_by_one and takes:
                        time.sleep(min(takes, fake.one_by_one))
                        with fake.queues[path]:
                            time.sleep(max(0.0, takes - fake.one_by_one))
                    else:
                        time.sleep(takes)
                with fake.lock:
                    fake.requests.append({"method": method, "path": self.path, "body": body, "host": self.headers.get("Host"), "auth": self.headers.get("Authorization")})
                    status, obj = fake.answer(method, self.path, body, self.headers)
                if status == 200 and isinstance(body, dict) and body.get("stream") and self.path.startswith("/v1/chat/completions"):
                    return self.stream(obj)
                if status == 200 and method == "POST" and self.path.endswith("/download/stream"):
                    return self.fetch(obj["model"])
                self.reply(status, obj)

            def fetch(self, mid):
                """A download, told as it goes; at the end the model is on the device."""
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                for step in range(1, 5):
                    time.sleep(fake.fetch_time / 4)
                    if fake.fetch_fails and step == 2:
                        self.wfile.write(b"data: " + json.dumps({"status": "error", "message": fake.fetch_fails}).encode() + b"\n\n")
                        fake.fetched.pop(mid, None)
                        return
                    fake.fetched[mid] = step * 25
                    self.wfile.write(b"data: " + json.dumps({"status": "downloading", "progress": step * 25}).encode() + b"\n\n")
                    self.wfile.flush()
                with fake.lock:
                    one = next(m for m in fake.shop if m["model_id"] == mid)
                    fake.shop.remove(one)
                    fake.models.append({"id": mid, "type": one["type"], "npu_usage": float(one["npu_usage"]), "supported": list(one.get("supported") or [])})      # (the real one's list says what a model can do, too)
                    fake.fetched.pop(mid, None)
                self.wfile.write(b"data: " + json.dumps({"status": "completed", "progress": 100}).encode() + b"\n\n")

            def do_GET(self):
                self.handle_any("GET")

            def do_POST(self):
                self.handle_any("POST")

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)       # "is a Tiiny there?", as the real one answers it
        self.udp.bind(("127.0.0.1", 0))
        self.udp.settimeout(0.2)
        self.udp_port = self.udp.getsockname()[1]
        self.hearing = True
        threading.Thread(target=self._hear, daemon=True).start()

    def _hear(self):
        while self.hearing:
            try:
                data, who = self.udp.recvfrom(1024)
            except socket.timeout:
                continue
            except OSError:
                return
            if data == b"GADGET_DISCOVER_V1":
                self.udp.sendto(json.dumps({"device_name": "Stand-in Tiiny", "serial_number": "TEST-0001", "hostname": "tiiny-test", "transport": ["wifi"]}).encode(), who)

    def config(self, folder) -> str:
        """A config file like the tiiny tool's, pointing at this stand-in."""
        path = f"{folder}/config.json"
        with open(path, "w") as f:
            json.dump({"deviceAddress": f"127.0.0.1:{self.port}", "account": {"authKey": KEY}}, f)
        return path

    def close(self):
        self.hearing = False
        self.udp.close()
        self.httpd.shutdown()
        self.httpd.server_close()

    def asked(self, path) -> list:
        with self.lock:
            return [r for r in self.requests if r["path"].split("?")[0] == path]

    def share(self, mid) -> float:
        return next((m["npu_usage"] for m in self.models if m["id"] == mid), 0)

    def _settle(self):
        now = time.monotonic()
        for mid, at in list(self.pending.items()):
            if now >= at:
                del self.pending[mid]
                self.running.append(mid)

    def answer(self, method, path, body, headers):
        path, _, qs = path.partition("?")
        query = {k: urllib.parse.unquote_plus(v) for k, v in (p.split("=", 1) for p in qs.split("&") if "=" in p)}      # (a name with a space in it arrives as %20, as on the device)
        if path == "/api/v1/connect":         # the account service: it answers also while the data is locked
            known = (body or {}).get("auth_key") == KEY
            said = "not_activate" if self.new else "ok" if known else "not_auth"
            return 200, {"status": said, "data_state": "locked" if self.locked else "unlocked", "user_info": {"user_name": "tester", **({"device_name": "Stand-in Tiiny"} if known else {})}}
        if path == "/api/v1/account/auth":
            self.passwords.append((body or {}).get("password"))
            if (body or {}).get("password") == PASSWORD and not self.new:
                return 200, {"status": "ok", "auth_key": KEY, "user_info": {"user_name": "tester"}}
            return 200, {"status": "not_activate" if self.new else "pwd_error", "msg": "password error"}
        if path == "/api/v1/account/unlock_with_auth_key":
            if (body or {}).get("auth_key") == KEY:
                self.locked = False
                return 200, {"status": "ok"}
            return 200, {"status": "not_auth"}
        if self.locked:
            return 502, {"error": "bad gateway"}
        if headers.get("Authorization") != "Bearer " + KEY:
            return 401, {"error": {"message": "not_auth"}}
        self._settle()
        if path == "/api/v1/models/":
            return 200, {"data": self.models}
        if path == "/api/v1/models/online_models":      # the store: what is on the device, and what could be
            if self.offline:
                return 503, {"error": {"message": "store unreachable"}}
            here = [{"model_id": m["id"], "type": m["type"], "npu_usage": str(m["npu_usage"]), "params": "", "supported": m.get("supported", []), "tags": [{"size": 1000000000}],
                     "status": "running" if m["id"] in self.running else "downloaded", "progress": "100"} for m in self.models]
            return 200, here + [dict(m, status="downloading" if m["model_id"] in self.fetched else "not_downloaded", progress=str(self.fetched.get(m["model_id"], 0))) for m in self.shop]
        if method == "POST" and path.startswith("/api/v1/models/") and path.endswith("/download/stream"):
            mid = path[len("/api/v1/models/"):-len("/download/stream")]
            if not any(m["model_id"] == mid for m in self.shop):
                return 404, {"error": {"message": "no such model in the store"}}
            return 200, {"model": mid}
        if path == "/api/v1/models/running":
            return 200, {"running": list(self.running), "pending": list(self.pending)}
        if path == "/api/v1/npu/status":
            used = sum(self.share(m) for m in self.running) / 100 * 49024
            return 200, {"devices": [{"util_percent": 0.0, "mem_used_mb": used, "mem_total_mb": 49024.0}],
                         "occupants": [{"app_id": a, "activate_model": [{"model_name": CHAT, "active_request_count": 1,
                                                                         "active_tasks": [{"app_id": a, "display_type": a, "modality": "chat"}]}]} for a in self.busy]}
        if path == "/api/v1/sys/device_info":
            if self.newer:                 # (since TiinyOS 0.1.56: neither the name its owner gave it nor its version)
                return 200, {"device_model_name": "Test", "ram": "80 GB (32 GB on SoC, 48 GB on dNPU)", "sku_number": "Default", "sn": "TEST-0001"}
            return 200, {"device_name": "Stand-in Tiiny", "device_model_name": "Test", "tiiny_os": self.system, "ram": "80 GB (32 GB on SoC, 48 GB on dNPU)"}
        if path == "/api/v2/device":        # its update service (asked by the name hardware-upgrade.api.tiiny; it wants the key)
            return 200, {"code": 0, "message": "", "data": {"versions": {"current": self.system}, "activity": {"status": "idle"}, "reboot_pending": False}}
        if path == "/api/v1/statistics/app_usage":
            c = self.counted.get(query.get("app_id", ""), [0, 0, 0])
            return 200, {"prompt_tokens": c[0], "completion_tokens": c[1], "total_tokens": c[0] + c[1], "request_count": c[2]}
        if path == "/api/v1/statistics/app_total":
            return 200, {app: {"total_tokens": c[0] + c[1], "models": {CHAT: c[0] + c[1]}} for app, c in self.counted.items()}
        if path.startswith("/api/v1/models/") and path.endswith(("/start", "/stop")):
            mid = path[len("/api/v1/models/"):].rsplit("/", 1)[0]
            if not any(m["id"] == mid for m in self.models):
                return 404, {"error": {"message": "no such model"}}
            if path.endswith("/stop"):
                self.running = [m for m in self.running if m != mid]
                self.pending.pop(mid, None)
                return 200, {"ok": True}
            if mid not in self.running and mid not in self.pending:
                while sum(self.share(m) for m in self.running + list(self.pending)) + self.share(mid) > 100 and self.running:
                    self.running.pop(0)          # the device makes room by itself, and says nothing
                self.pending[mid] = time.monotonic() + self.load_time
                self._settle()
            return 200, {"ok": True}
        if path == "/v1/image/generate":       # a picture model paints what it is told, at the size it is asked for
            mid = (body or {}).get("model")
            if mid not in self.running:
                return 404, {"error": {"message": f'"{mid}" is not loaded.'}}
            self.painted.append(body.get("prompt") or "")
            return 200, painting(body.get("prompt") or "", int(body.get("width") or 1024), int(body.get("height") or 1024))
        if path in ("/v1/systemone", "/v1/chat/completions", "/v1/embeddings", "/v1/audio/speech"):
            mid = (body or {}).get("model")
            if mid not in self.running:
                return 404, {"error": {"message": f'"{mid}" is not loaded.'}}
            if path == "/v1/audio/speech":
                voice, sample = body.get("voice"), body.get("ref_audio")
                if mid == NAMED and voice and voice not in NAMES:        # as the real one does with a name it doesn't know
                    return 500, {"error": {"message": "The upstream TTS model failed.", "type": "model_error"}}
                if mid == CLONE:
                    if not (sample and body.get("ref_text")):
                        return 500, {"error": {"message": "voice_clone requires ref_audio and ref_text", "type": "model_error"}}
                    import base64
                    return 200, spoken(body.get("input") or "", hz=tone(base64.b64decode(sample)))          # it speaks in the voice of the sample
                return 200, spoken(body.get("input") or "", hz=voice_hz(voice or "M1") if mid == NAMED else voice_hz(body.get("instructions") or ""))
            if path == "/v1/chat/completions":
                self.turn += 1
                text = self.say if self.say is not None else words_for(body["messages"][-1]["content"], self.turn if self.vary else 0)
                if self.say is None and self.names and ("call it" in body["messages"][-1]["content"] or "gives it a name" in body["messages"][-1]["content"]):
                    text = self.names.pop(0)
                c = self.counted.setdefault(body.get("app_id") or "default", [0, 0, 0])
                c[0], c[1], c[2] = c[0] + 300, c[1] + len(text.split()) * 2, c[2] + 1
                return 200, {"choices": [{"message": {"role": "assistant", "content": text}}], "usage": {"prompt_tokens": 300, "completion_tokens": len(text.split()) * 2}}
            if path == "/v1/embeddings":
                texts = body["input"] if isinstance(body["input"], list) else [body["input"]]
                return 200, {"data": [{"index": i, "embedding": vector(t)} for i, t in enumerate(texts)]}
            wrong = refused(body["questions"], self.refuses)
            if wrong:                      # (one bad question, and none of the request is answered: as on the device)
                return 400, {"error": {"message": wrong}}
            answers = {}
            for qid, q in body["questions"].items():
                if self.no_odds:
                    answers[qid] = {"type": q["type"]}
                elif q["type"] == "noul":
                    answers[qid] = {"type": "noul", "noul": self.yes}
                else:
                    p = odds_for(str(body["state"]) + " " + q.get("instructions", ""), list(q["criteria"]), self.lean)
                    best = max(p, key=p.get)
                    answers[qid] = {"type": "choice", "choice": best, "confidence": p[best], "probabilities": list(p.values()) if self.as_list else p}
            return 200, {"model": mid, "answers": answers, "usage": {"input_tokens": len(str(body["state"]).split()), "output_tokens": 0}}
        return 404, {"error": {"message": "not found"}}
