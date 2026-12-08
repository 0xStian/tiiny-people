"""The inhabitants: who they are when they come into the world. What they do is in engine.py, how they choose in minds.py."""

from __future__ import annotations

import collections
import re

TRAITS = ("curious", "sociable", "hardworking", "careful", "generous", "stubborn")
SEXES = ("she", "he")       # every inhabitant is one or the other; a town speaks of its own as she and he, never as "it"
# The words for someone, by what they are. The texts below are written once, with {he}, {him}, {his}, {hers} and
# {himself} (and {He}, {His} … at the start of a sentence) where they speak of an inhabitant, and filled in for each
# one by fill(). (An inhabitant of a world from before they were she and he is "it" in what is shown of that past.)
_WORDS_FOR = {"she": {"he": "she", "him": "her", "his": "her", "hers": "hers", "himself": "herself"},
              "he": {"he": "he", "him": "him", "his": "his", "hers": "his", "himself": "himself"},
              "": {"he": "it", "him": "it", "his": "its", "hers": "its", "himself": "itself"}}
_PRO = {sex: dict(words, **{k.capitalize(): v.capitalize() for k, v in words.items()}) for sex, words in _WORDS_FOR.items()}


def pro(bot) -> dict:
    """The words for this inhabitant: {"he": "she", "him": "her", "his": "her", "hers": "hers", "himself": "herself",
    "He": "She", …}. For a text: f"{p['He']} has no bed.", or fill("{He} has no bed.", bot)."""
    return _PRO[bot.get("sex") if bot.get("sex") in SEXES else ""]


def fill(text: str, bot, *cause) -> str:
    """A text written with {he}, {his} … (and {} for what it is about), said of this inhabitant."""
    return str(text).format(*cause, **pro(bot))


WORDS = {   # a trait in words, low and high (for the model that chooses: it weighs what a creature does)
    "curious": ("keeps to what {he} knows", "is drawn to places {he} hasn't seen yet"),
    "sociable": ("likes to be alone", "is happiest in company"),
    "hardworking": ("takes things easy", "can't sit still while there's work"),
    "careful": ("takes chances", "plans ahead and keeps a reserve"),
    "generous": ("looks after {himself} first", "shares what {he} has"),
    "stubborn": ("goes along with others", "does things {his} own way"),
}
BYNAMES = {   # what the town calls someone whose nature is marked: low and high
    "curious": ("the Homebody", "the Wanderer"), "sociable": ("the Quiet", "the Friendly"), "hardworking": ("the Easygoing", "the Tireless"),
    "careful": ("the Bold", "the Careful"), "generous": ("the Thrifty", "the Generous"), "stubborn": ("the Mild", "the Headstrong"),
}
OR = {        # a second byname for each, for when a neighbour already has the first
    "curious": ("the Settled", "the Curious"), "sociable": ("the Loner", "the Merry"), "hardworking": ("the Unhurried", "the Busy"),
    "careful": ("the Daring", "the Watchful"), "generous": ("the Saving", "the Openhanded"), "stubborn": ("the Gentle", "the Steadfast"),
}
STARTS = ("Mi", "Ta", "Ko", "Sen", "Bru", "Ola", "Pim", "Vek", "Zu", "Hal", "Ini", "Rok", "Fay", "Dob", "Lu", "Asa", "Nef", "Wim", "Yor", "Eli")
ENDS = ("ro", "na", "li", "ko", "ra", "mi", "do", "sa", "ti", "lo", "wen", "bas", "ka", "nu", "fi", "ren")
LOOKS = {"ears": 6, "tail": 4, "belly": 3, "eyes": 3}       # how many kinds of each there are; the page draws them
QUIRKS = (
    "hums while {he} works", "counts everything twice", "collects smooth pebbles", "talks to the trees", "is afraid of deep water",
    "always saves the best berry for last", "names the clouds", "gets up before everyone else", "is always the last to go to sleep",
    "laughs at {his} own jokes", "can't pass a puddle without jumping in", "keeps a lucky twig in {his} pack", "sniffs every flower {he} meets",
    "whistles when {he} is nervous", "tells the same story again and again", "is a little afraid of the dark", "walks in circles when {he} thinks",
    "gives names to the stones {he} breaks", "asks more questions than anyone can answer", "sings to the fish before catching them",
    "sleeps curled up like a ball", "sorts {his} things by colour", "remembers every face and forgets every name", "hates wet feet",
)
LIKES = (
    "fresh berries", "fresh fish", "early mornings", "the smell of cut wood", "warm stones in the sun", "the sound of rain", "a good long talk",
    "quiet evenings", "the sound of the water", "the first light of the day", "a tidy pile of logs", "starry nights", "soft moss", "a job well done",
    "long walks", "sharing a meal", "the wind in the trees", "watching the clouds go by", "the colour of the evening sky", "cold clear water",
    "a full belly", "being of use", "the quiet after rain", "the smell of the forest",
)
FEELINGS = {   # a feeling with a cause, in words for a model; {} is what it is about
    "proud": "is proud: {he} has just finished the {}", "honoured": "is proud: the town calls {him} {} now", "glad": "is glad: the town took up the custom {he} proposed",
    "joyful": "is full of joy about {his} child {}", "hurt": "is hurt: {} turned {him} down", "grieving": "grieves for {}, who died",
    "grateful": "is grateful to {}, who gave {him} food", "angry": "is angry with {} after their quarrel", "relieved": "is relieved: {he} has made up with {}",
    "soaked": "is soaked by the rain and longs for a roof", "freezing": "is freezing: {he} has no roof over {his} head in this cold",
    "delighted": "is delighted by {}", "touched": "is touched: {}",
    "fulfilled": "is happy through and through: what {he} longed for all {his} life has come true ({})",
    "shaken": "is shaken: a wolf went for {him} in the night", "afraid": "is afraid: wolves are about", "welcome": "is glad and a little shy: the town has taken {him} in",
    "merry": "is merry after {}", "comforted": "has taken leave of {} at the graveside, and is a little lighter for it",
    "amazed": "is amazed: {}", "heard": "is moved: {he} asked for {} and it came", "unheard": "is a little low: {he} asked for {} and nothing came",
    "eager": "is eager: {he} has set {his} heart on something, to {}", "achieved": "is proud and glad: {he} has done what {he} set out to do, to {}",
    # (something happens every day)
    "moved": "is moved: {} sang of the town's past by the fire", "lost": "is lost in the forest, cold and frightened, far from home",
    "worried": "is worried sick: {} has not come home", "safe": "is safe again: {} found {him} in the forest", "found": "is glad and proud: {he} found {} in the forest",
    "thankful": "is thankful to {}", "bold": "is proud and still shaking: {he} stood up to a bear with the others", "won": "is proud: {he} won the footrace at {}",
    "wronged": "is hurt: some in the town think {he} took food from the store", "ashamed": "is ashamed: {he} thought {} had taken food from the store",
    "cleared": "is relieved: the whole town knows now that {he} took nothing", "frightened": "is frightened: {}",
    # (more places on the land)
    "wonder": "wonders who left {} there, long before anyone in the town was born",
}
NATURE = {   # the same traits as single words, low and high (for the model that writes: a sentence it would say again, word for word)
    "curious": ("settled", "restless and curious"), "sociable": ("solitary", "sociable"), "hardworking": ("easygoing", "tireless"),
    "careful": ("bold", "careful"), "generous": ("self-reliant", "generous"), "stubborn": ("mild", "stubborn"),
}
SPEECH = (   # how someone talks; each inhabitant of a town has a manner of its own, while there are any left
    "speaks in few, blunt words", "talks fast and jumps from one thought to the next", "answers a question with a question", "speaks slowly and gently",
    "likes to boast a little", "worries aloud about everything", "jokes and teases", "is polite and a little formal", "mumbles and trails off",
    "turns everything into a little story", "speaks in sayings of {his} own making", "gets excited and exclaims a lot", "complains, but fondly",
    "says what {he} thinks, even when it stings", "is dreamy and wanders off the subject", "is dry and matter-of-fact", "flatters whoever {he} talks to",
    "sounds as if {he} were letting one in on a secret", "is gruff, with a soft heart underneath", "sounds cheerful whatever the news",
)
DREAMS = (   # what someone longs for, all its life
    "to have a home of {his} own by the water", "to see a child of {his} own grow up", "to be the one everyone comes to for advice",
    "to see the far shore of the water once", "to build something that stands when {he} is gone", "to never go hungry again",
    "to have one friend {he} can tell everything", "to be left in peace", "to be the best builder the town has known", "to grow the finest field in the town",
    "to make the town laugh", "to know every tree in the forest", "to see everyone under a roof before winter", "to be remembered for something kind",
    "to catch the biggest fish anyone has seen", "to have the last word, for once", "to find the place where the berries grow thickest",
    "to grow old among friends", "to never owe anyone anything", "to be thanked, just once, without having to ask",
)


# How these read in a world from before they were she and he ("hums while it works"): what such a world has kept leads to the same text.
DOGS = ("Bramble", "Pip", "Moss", "Ash", "Burr", "Nettle", "Tuck", "Wren", "Sorrel", "Flint", "Clover", "Rook")      # what a dog is called where nobody writes a name for it
PASTS = (    # where a stranger who asks to stay comes from
    "{he} kept sheep in the hills until the wolves took the flock", "the river took {his} house in the spring flood", "{he} fished a lake that has gone dry",
    "the town {he} comes from grew too big and too loud for {him}", "{he} walked away from a quarrel that would not end",
    "{he} has been on the road since {he} was a child, and is tired of it", "the mine {he} worked in has given out", "{he} followed the birds south and lost {his} way",
    "{his} people moved on while {he} lay ill, and {he} never found them again", "a fire took the village {he} was born in",
    "{he} was the last one left in a place that everyone else had given up", "{he} carried a trader's packs until the trader had no more use for {him}",
)
NEWS = (     # what a trader tells of the towns it has passed through
    "in the town beyond the hills they have built a mill that the wind turns", "a town down the river has lost half its harvest to the rain",
    "wolves have been seen in the valley to the north, earlier than in other years", "two towns to the east have laid a road of stone between them",
    "a town by the big lake keeps bees now, and trades the honey", "the old bridge at the ford was carried off by the flood, and they are building a new one",
    "in the town beyond the forest a child was born with a white tail, and they hold that to be a good sign", "a town in the hills has chosen its eldest to speak for all of them",
    "the fishers of the long lake pulled out a fish as long as two of them", "a town to the south has a tower so high that three valleys can be seen from it",
    "there is a town where everyone sings at work, and one hears them from far off", "a town in the mountains ran out of wood in the winter, and its people moved in with their neighbours",
    "iron has been found in the red hills, and half a town has gone there to dig", "a town on the river holds a market every tenth day, and traders come from all around",
    "a stranger walked through three towns asking for a place to stay, and the third took the stranger in", "in the reed country they weave cloaks so light that one wears two of them",
)
_OLD = {t.format(**_PRO[""]): t for seq in (QUIRKS, SPEECH, DREAMS) for t in seq}


def _least(seq, used, start):
    """Of `seq`, the one used least often so far; among several, the first from `start` on, going round."""
    least = min(used.get(x, 0) for x in seq)
    return next(x for x in (seq[(start + i) % len(seq)] for i in range(len(seq))) if used.get(x, 0) == least)


def _own(rng, seq, used):
    """One of `seq` that nobody has yet, as far as that goes: the one drawn, or the next free one after it."""
    start = rng.next() % len(seq)
    return next((x for x in (seq[(start + i) % len(seq)] for i in range(len(seq))) if x not in used), seq[start])


def new_name(rng, taken) -> str:
    """A name nobody has had. It begins and ends unlike the others' names as far as that goes: Rokko and Rokro in one
    town are hard to tell apart, for whoever watches and for the models."""
    starts = collections.Counter(s for n in taken for s in STARTS if str(n).startswith(s))
    ends = collections.Counter(e for n in taken for e in ENDS if str(n).endswith(e))
    for _ in range(200):
        i, j = rng.next() % len(STARTS), rng.next() % len(ENDS)
        name = _least(STARTS, starts, i) + _least(ENDS, ends, j)
        if name not in taken:
            return name
    return f"{rng.choice(STARTS)}{rng.choice(ENDS)}{len(taken)}"


def new_bot(rng, bid, name, pos, tick, parents=(), traits=None, food=0, look=None, hue=None, others=(), sex=None) -> dict:
    """A bot as the world keeps it. Needs run from 0 to 100: hunger grows, energy and company run down.
    `others`: those it will live among; it gets a quirk and a liking none of them has, while there are any left.
    `sex`: "she" or "he" (whoever makes the bot says which: founders are half and half, a child's is chance; without
    one it is a bot as they were before there were she and he, which only the replayed past of an older world makes)."""
    others = list(others)
    had = lambda key: {_OLD.get(o.get(key), o.get(key)) for o in others}
    return {
        "id": bid, "name": name, "pos": list(pos), "born": tick, "parents": list(parents), **({"sex": sex} if sex in SEXES else {}),
        "traits": traits or {t: round(rng.random(), 2) for t in TRAITS},
        "hue": rng.randint(0, 359) if hue is None else hue, "shape": rng.randint(0, 3),
        "look": look or {k: rng.randint(0, n - 1) for k, n in LOOKS.items()},
        "quirk": _own(rng, QUIRKS, had("quirk")), "likes": _own(rng, LIKES, {o.get("likes") for o in others}),
        "speech": _own(rng, SPEECH, had("speech")), "dream": _own(rng, DREAMS, had("dream")),
        "hunger": 25.0, "energy": 85.0, "social": 70.0, "health": 100.0,
        "pack": {"food": food} if food else {}, "home": None, "task": None,
        "bonds": {}, "sore": {}, "last_child": -10 ** 9, "asked": {}, "met": {}, "said": None, "goal": "", "bio": "", "feel": None, "idle": 0, "pause": 0,
    }


def _steady(bot, seq, salt: str):
    """One of `seq` that is always the same for this bot: for those who came into the world before it had such things."""
    h = 0
    for c in f"{bot['id']}{bot['name']}{salt}":
        h = (h * 131 + ord(c)) % 1000003
    return seq[h % len(seq)]


def _said(bot, kept: str) -> str:
    """A kept text about this inhabitant, in the words for her or him."""
    return fill(_OLD.get(kept, kept), bot) if kept else ""


def sex_of(bot) -> str:
    """"she" or "he"; for someone who came into the world before that was kept, always the same one of the two."""
    return bot.get("sex") if bot.get("sex") in SEXES else _steady(bot, SEXES, "sex")


def called(bot) -> str:
    """A name with what a writer has to know about it: "Yorka (she)"."""
    return f"{bot['name']} ({bot['sex']})" if bot.get("sex") in SEXES else bot["name"]


def resaid(why: str, bot) -> str:
    """Why someone is sore, as it was put before they were she and he ("it quarrelled with Yorka"), in the words for
    her or him."""
    w = pro(bot)
    why = re.sub(r"^it (?=quarrelled |had words |finds that )", w["he"] + " ", why)
    return why.replace(" the custom it proposed", f" the custom {w['he']} proposed").replace(" turned it down when it asked ", f" turned {w['him']} down when {w['he']} asked ")


def quirk(bot) -> str:
    """What marks them ("hums while she works"); "" for one that has none."""
    return _said(bot, bot.get("quirk") or "")


def speech(bot) -> str:
    """How they talk ("speaks in few, blunt words")."""
    return _said(bot, bot.get("speech") or _steady(bot, SPEECH, "speech"))


def dream(bot) -> str:
    """What they long for ("to have a home of his own by the water")."""
    return _said(bot, bot.get("dream") or _steady(bot, DREAMS, "dream"))


def dream_key(bot) -> str:
    """Which of DREAMS this one's is, as it stands in the table (whatever words the world has kept for it)."""
    kept = bot.get("dream") or _steady(bot, DREAMS, "dream")
    return _OLD.get(kept, kept)


def nature(bot) -> str:
    """Its nature in a few plain words, the most marked first: "restless and curious, tireless, self-reliant"."""
    strong = sorted(TRAITS, key=lambda t: (-abs(bot["traits"][t] - 0.5), t))[:3]
    return ", ".join(NATURE[t][bot["traits"][t] >= 0.5] for t in strong)


def child_traits(rng, a: dict, b: dict) -> dict:
    """A child's traits: somewhere between its parents', nudged a little."""
    out = {}
    for t in TRAITS:
        mix = rng.random()
        v = a["traits"][t] * mix + b["traits"][t] * (1 - mix) + (rng.random() - 0.5) * 0.3
        out[t] = round(min(1.0, max(0.0, v)), 2)
    return out


def child_look(rng, a: dict, b: dict) -> tuple:
    """How a child looks: each feature from one of its parents, now and then one of its own; a colour between theirs."""
    look = {}
    for k, n in LOOKS.items():
        from_parent = (a if rng.random() < 0.5 else b).get("look", {}).get(k, 0)
        look[k] = rng.randint(0, n - 1) if rng.random() < 0.12 else from_parent
    d = (b["hue"] - a["hue"] + 540) % 360 - 180          # the short way round the colour wheel
    hue = int(a["hue"] + d * rng.random() + rng.randint(-12, 12)) % 360
    return look, hue


def age_days(bot, tick, rules) -> int:
    return (tick - bot["born"]) // rules["day"]


def stage(bot, tick, rules) -> str:
    d = age_days(bot, tick, rules)
    return "child" if d < rules["life"]["adult_days"] else "elder" if d >= rules["life"]["old_days"] else "adult"


def describe(bot, full=False) -> str:
    """The bot's nature in a sentence, for a model to read. `full` adds its quirk and what it likes: colour for a
    model that writes, noise for one that only chooses."""
    strong = sorted(TRAITS, key=lambda t: -abs(bot["traits"][t] - 0.5))[:3]
    text = f"{bot['name']} " + ", ".join(fill(WORDS[t][bot["traits"][t] >= 0.5], bot) for t in strong) + "."
    if full and bot.get("quirk"):
        text += f" {bot['name']} {quirk(bot)} and loves {bot.get('likes') or 'a quiet day'}."
    return text


def byname(bot, taken=()) -> str:
    """What the town calls it: "the Careful". The byname it was given when it came into the world, if it has one;
    else the trait that marks it most. `taken`: bynames others have; of its three most marked traits it then gets
    the first that gives a byname of its own (three Homebodies among ten read alike)."""
    if bot.get("title"):               # a byname earned by a deed: that is what the town calls it from then on
        return bot["title"]
    if bot.get("byname"):
        return bot["byname"]
    order = sorted(TRAITS, key=lambda t: (abs(bot["traits"][t] - 0.5), t), reverse=True)
    names = [names[t][bot["traits"][t] >= 0.5] for t in order[:3] for names in (BYNAMES, OR)]
    return next((n for n in names if n not in taken), names[0])


def feeling(bot) -> str:
    """A feeling the bot has for a reason, as words for a model ("" if none)."""
    feel = bot.get("feel")
    return fill(FEELINGS[feel[0]], bot, feel[2]) if feel and feel[0] in FEELINGS else ""


def mood(bot) -> str:
    """How the bot is, in one word, for its face: what presses first, then what it feels, then how it fares."""
    if bot["hunger"] >= 85:
        return "starving"
    if bot["energy"] <= 12:
        return "exhausted"
    if bot["hunger"] >= 65:
        return "hungry"
    if bot.get("feel"):
        return bot["feel"][0]
    if bot["energy"] <= 30:
        return "tired"
    if bot["social"] <= 20:
        return "lonely"
    if bot["social"] >= 60 and bot["hunger"] < 45 and bot["energy"] > 45:
        return "cheerful"
    return "content"
