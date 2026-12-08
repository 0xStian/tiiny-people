"""Thoughts: what the Tiiny's chat model adds to the town. A plan each morning, the words two bots say when they meet,
what a bot makes of its day in the evening, customs the town votes on, names for buildings and children.

A thought never moves a bot. It comes back as a command like any other (a goal, words said aloud, a note, a custom,
a name) and is recorded; from then on the decision model reads it, and that is how words turn into deeds: a bot with
"today I fetch stone for a store" in mind fetches stone.

Thoughts take seconds, the world's tick doesn't wait for them. notice() runs in the world's thread once per tick: it
decides what is worth a thought and puts together everything the model will read, because nothing else may read the
world while it changes. A worker thread then asks the model, and what it gets is handed back through collect().
With sync=True (runs without the page, tests) each thought is finished before the tick goes on.

The wording of the prompts was tried on the device; see docs/DEVICE_NOTES.md before changing it.
"""

from __future__ import annotations

import collections
import heapq
import itertools
import os
import re
import sys
import threading
import time
import traceback

from . import bots as botlib
from . import engine
from . import minds
from . import places
from . import scheduler as schedlib
from .memory import Memory, likeness, pack
from .tiiny import Unavailable

SYSTEM = ("You write what the inhabitants of {town} say and think. {town} is a small town of small creatures between a forest and the water.\n\n"
          "Their world holds this and nothing else: meadow, forest, rock and water; berry bushes, fish, trees and boulders; food, wood and stone, which they carry "
          "in their arms; shelters with beds, a store with a yard, fields, a workshop, a well, a meeting place with a fire, a monument; day and night, four seasons "
          "and the weather; hunger, sleep, work, friends, quarrels, children, old age and death. Never make up a place, a thing or a creature that isn't named to you.\n\n"
          "They talk like neighbours: short spoken sentences, each in their own manner. They say “I” and “you”. Each of them is a she or a he, as you are told: "
          "they speak of one another by name or as “she” and “he”, never as “it”. Answer only with what is asked for: no explanations, no quotation marks, no lists, no stage directions.")
PLAN = ("\n\nWhat {name} could do today: {menu}.\nWhat does {name} set out to do today? One sentence in {his} own words and manner, beginning with “Today”. "
        "Take one thing from that list, and say with whom or why if it matters.")
NEXT = ("\n\n{name} has just finished {what}. What {he} could do now: {menu}.\nWhat does {name} set out to do now? One sentence in {his} own words and manner, "
        "beginning with “Now”. Something new, not what {he} had in mind before.")
OTHER = " Not the same as before: something else."
MINE = " In {his} own words, beginning with “I”."
LINES = ("Begin each line with the speaker's name and a colon. A line is one or two sentences, in that speaker's own manner, and answers the line before it.\n"
         "After the last line, add one line that begins with “So:” and says in a few plain words what the two now know or have settled.")
SCENE = "\n\n{a} walks up to {b}. {topic}\n\nWrite what the two say as a script of {n} lines, taking turns, {a} first. " + LINES
GOES_ON = "\n\n{a} has walked up to {b}. {topic}\n\nTheir talk so far:\n{said}\n\nWrite how it goes on, as a script of {n} more lines, taking turns, {next} first. " + LINES
JUDGE = "How did this talk leave {a} and {b}?"
ROW = "Did {a} and {b} quarrel in this talk: harsh words, an accusation, or one of them hurt or angry?"
WARM = "Was this talk warm: did one of them comfort, thank, forgive or please the other?"
LEFT = {"closer": "closer: warm, glad of each other, or reconciled", "same": "as before: an ordinary talk between neighbours",
        "apart": "further apart: hurt, annoyed or angry with each other"}
ENDED = "{a} came to {b} with something that stood between them. How did their talk end?"
ENDS = {"settled": "settled: one of them said sorry or gave way, and the other accepted it", "open": "left open: each kept to their own view, without more harsh words",
        "worse": "worse: it ended in anger, with harsh words or a new accusation"}
RIFTS = ("a grievance", "making up")       # talks about something that stands between two
ANGLES = ("What was the best moment of {name}'s day, and why?", "What annoyed or worried {name} today?", "Whom did {name} think of today, and why?",
          "What is {name} proud of today, or sorry about?", "What does {name} hope tomorrow brings?", "What did {name} find out about someone today?")
REFLECT = ("\n\nToday {name} {doings}.{talks}\nIt is evening. {angle} Two short sentences, as {name} {himself} would say them, in {his} own manner, beginning with “I”.{thinks}")
THINKS = "\nThen, on a line of its own, one plain sentence that says what {name} makes of {who}: begin that line with the name “{who}”, and speak of {who} as “{who_he}”."
LEAN = "How does {name} feel about {who} in this?"
FEELS = {"fond": "fond: {he} likes, admires, trusts or is grateful to {who}", "plain": "neither: an ordinary remark about a neighbour",
         "cross": "cross: {he} is annoyed with {who}, disappointed, hurt or resentful"}
CUSTOM = ("\n\nThe town has gathered round the fire for its assembly. {name} wants to propose a custom: a rule of living together that everyone in the town should keep. "
          "It has to be a new one, about something the town has no custom for yet. What does {name} propose, aloud, to everyone? One short sentence that starts with “We”.")
# A custom of the world's catalogue (one that changes something): which one, the proposer was asked before; the writer finds the words for it
CUSTOM_OF = ("\n\nThe town has gathered round the fire for its assembly. {name} wants to propose a custom to everyone: {gist}. "
             "What does {name} say, aloud, to everyone? One short sentence in {his} own words that starts with “We”.")
# To give one up. (Asked with the words for a new custom, "wants to propose a custom to everyone: that the town give up one of
# its customs: …", the model said the old custom over again in two of three tries on a Tiiny: “We paint every door … red.”)
CUSTOM_DROP = ("\n\nThe town has gathered round the fire for its assembly. The town keeps this custom: “{was}” {name} has had enough of it, and wants the town to give it up. "
               "What does {name} say, aloud, to everyone? One short sentence in {his} own words that starts with “We” and says that this custom should end.")
GIVES_UP = re.compile(r"\b(?:giv\w+ (?:\w+ ){0,3}up|stop\w*|no longer|no more|end\w*|drop\w*|done with|enough|any ?more|let (?:\w+ ){0,3}go|without|abandon\w*|quit\w*|rid of|away with"
                  r"|should(?: not|n['’]t)|need(?: not|n['’]t)|(?:do not|don['’]t) need|have to change|must change)\b", re.I)
PROPOSED_DROP = "{p}{who_is} has just proposed that the town give up one of its customs: “{was}”"
# What a few of them call out about a proposal. Which side each is on is decided before (they have voted): the writer only finds the words.
DEBATE = ("\n\nThe whole town stands round the fire for its assembly. {matter}\n"
          "Now {who} answer, loudly, so that all can hear. {sides}\n\n"
          "Write what they call out as a script of {n} lines, one line each, in this order: {order}. Begin each line with the speaker's name and a colon; "
          "after it come only that speaker's own words, as called out to everyone (“I”, “we”, “you”). "
          "A line is one or two short sentences in that speaker's own manner, with a reason of the speaker's own: whoever hears it knows at once whether that is a yes or a no.")
I_SAY = re.compile(r"^I say (?:yes|no|aye|nay)\b[,.!:;—–-]*\s*(?:for\s+)?", re.I)
SPOKEN = " Only what each of them calls out, in the first person: no line tells about its speaker."      # (told how each stands to it, the model told about them in one of eight tries: "Senwen says it's unnecessary")
# Which side someone is on, in more words than "for" and "against" (asked that plainly, fourteen of twenty-two lines on the
# device began "I say yes" or "I say no"): how each speaker stands to it is said in words of its own, and the line follows them
SIDES = {True: ("{name} is for it.", "{name} is all for it.", "{name} finds it fair, and says so.", "{name} is for it, and glad that someone said it at last.",
                "{name} is for it, though {he} sees what it will cost.", "{name} likes it, and wants it kept from tomorrow on."),
         False: ("{name} is against it.", "{name} wants none of it.", "{name} is against it: {he} sees more trouble than good in it.",
                 "{name} is against it, and says the town has done well without.", "{name} doubts that anyone would keep it, and says no.",
                 "{name} is against it, and a little offended that it was proposed at all.")}
PROPOSED = "{p}{who_is} has just proposed a custom for everyone: “{text}”"
# A stranger who asks to stay: its own words, and what a few of the town call out. (Who is for it was asked of each of them before.)
ASKED = "{p}{who_is}, a stranger who came to the town today, has just asked all of them whether {he} may stay and live here.{past}"
PLEA = ("\n\n{name} is a stranger here: {he} came to {town} today.{past} Now the whole town stands round the fire for its assembly, and {name} steps forward to ask whether "
        "{he} may stay and live here. What does {name} say, aloud, to everyone? One or two short sentences in {his} own manner: where {he} comes from, and what {he} can do for the town.")
# (How each stands to it is told without a reason that could be said word for word: given "says the town has enough mouths
# to feed", two of four speakers on the device called out exactly that.)
STAY = {True: ("{name} is for letting {g_him} stay.", "{name} is for it, warmly.", "{name} is for it: {he} took to {g_him} at once.", "{name} is for it, and thinks of what {g_he} can do.",
               "{name} is for it, with a condition of {his} own.", "{name} is for it, and thinks of the road {g_he} has behind {g_him}."),
        False: ("{name} is against it.", "{name} is against it, and thinks of the winter.", "{name} is against it: {he} is wary of someone nobody here knows.",
                "{name} is against it for now, and would rather wait and see.", "{name} is against it, and says so without unkindness.", "{name} is against it: {he} finds the town full enough.")}
VOTE = "{p}, who is {rel} to {name}, proposes a custom for the whole town: “{text}” Does {name} agree?"
# Meeting them. A question from whoever watches the town: answered as the inhabitant would, from who it is, how its day went and what it
# remembers that bears on the question. It drives nothing: no event, no memory of having been asked.
ASKED_OF = ("\n\n{mind}A voice that {name} cannot see, friendly and curious, asks {him}: “{question}”\n"
            "What does {name} answer, aloud? One or two short sentences in {his} own manner, about {his} own life and town as they are. Nothing made up: if {he} does not know, {he} says so.")
# A story by the fire: a day of the town's own past, as the chronicle has it, told by one of them in the evening.
TALE = ("\n\nIt is evening. {name} sits by the fire with {others}, and tells them of a day from the town's past. What the chronicle says of that day (day {day}): “{text}”\n"
        "What does {name} tell them, aloud? Two or three short sentences in {his} own manner, forty words at the most, as a story told by the fire, beginning with “I remember”. Only what the chronicle says: nothing made up.")
DOG = ("\n\nA dog came to the town with the trader, and has taken to {name}: it has not left {his} side since. {name} gives it a name. "
       "Answer with that name: one word, or two.")
BUILDING = "\n\n{name} has just finished {what}. What does {name} call it? Answer with a name of two or three words."
PLACE = ("\n\n{name} has just found {what} {where}, where nobody from the town had been. It is {name}'s to name. {name} gives it a name, as one names a place one is fond of. "
         "Answer with that name, two or three words.")       # (asked “What does … call it?”, five of six called the old stones “The Ring of Stones”; asked this way: “Windspire”, “Eagle's Rest”, “The Circle of Echoes”)
CHILD = "{a} and {b} are having a child. The town's names sound like {names}. What do they call their child? Answer with one new name, one word."
# What is said aloud when the town stands together for something other than a vote: a newborn shown, two called to have it
# out, a word at a feast, a farewell at a grave. Who speaks, and how it ends, is decided before: the writer finds the words.
PRESENT = ("\n\nThe town has gathered round the fire for its assembly. {name} holds up {child}, {his} newborn {kid}, for everyone to see, and tells the town {kid_his} name. "
           "What does {name} say, aloud, to everyone? One short sentence in {his} own manner, with the name {child} in it.")
DISPUTE = ("\n\nThe whole town stands round the fire for its assembly. {a} is sore at {b}: {why}. The town has called the two to have it out here, before everyone.{who_is}\n"
           "{how}\nWrite what the two say to each other, loudly, as a script of {n} lines, taking turns, {a} first. Begin each line with the speaker's name and a colon. "
           "A line is one or two sentences, in that speaker's own manner, and answers the line before it.")
SETTLED = {"settled": "{b} sees that {a} has a point and says plainly that {b_he} is sorry, before them all. {a} takes it: in the last line {a} says that it is good again between them.",
           "open": "{b} says calmly how {b_he} sees the matter, and {a} says how {a_he} does. They don't agree, but neither insults the other: it has been said to each other's face, and in the last line they leave it at that."}
TOAST = ("\n\nIt is {feast}.{why} The whole town has come together round the fire to eat, sing and be merry. {name} raises {his} voice and says a few words to everyone. "
         "What does {name} say? One or two short sentences in {his} own manner.")
FEASTS = {"harvest": " The harvest is in, and the store is full for the winter.", "long night": " It is the longest night of the winter, and from now on the days grow again.",
          "thaw": " The snow is going, and spring is here.", "new": " The place has grown: it is {age} now."}
VOWS = ("\n\nIt is the wedding of {name} and {other}: the whole town has come together round the fire to see the two of them share a roof from today on. "
        "{name} turns to {other} and says {his} vow to {other_him}, aloud, so that everyone hears it. What does {name} say? One sentence in {his} own manner, to {other}, beginning with “I”.")
EULOGY = ("\n\n{dead} died in the night, of {why}, {days} days old.{facts} This morning those who knew {dead_him} stand at the grave. {name}, {rel}, says a few words of farewell, aloud. "
          "What does {name} say? One or two short sentences in {his} own manner, with something true about {dead} in them.")
# Their own culture (engine 28): a verse for the town's song at a feast, the words for its stone, a name for a year that has ended, a painting of the town
VERSE = ("\n\nIt is {feast}. The whole town has come together round the fire to eat, sing and be merry. The town has a song of its own: at every feast a verse is added to it, "
         "about what has happened since the feast before. {name} sings the new verse. What has happened since then: {happened}{last} "
         "What does {name} sing? Two short lines about the one thing in it that mattered most to {him}, in simple words; the last words of the two lines rhyme. "
         "Only the two lines, one below the other.")      # (asked "two short lines that rhyme … about what happened", 3 of 6 rhymed on a Tiiny and most crammed in all of it: 6 of 6 this way)
CARVE = ("\n\nThe town has gathered round the fire for its assembly. Its stone stands by the meeting place, and into it the town carves what it wants remembered. "
         "Now this is to be carved: {why}, on day {day}. {name} wants to propose the words for it. What words does {name} propose to carve? "
         "A single line of at most twelve words, plain and solemn, as words carved in stone are. Only the line.")
YEAR = ("The year {n} of {town} has ended. What the town remembers of it:\n{facts}\n\nThe town names each year after what it remembers it by. "
        "Name this year: “the year of” and at most four words more. Only the name.")      # (asked for "a few words", one name in three ran to seven words more)
PAINT = ("\n\nIt is {when}. {name} paints a picture of {town} on a board, with the colours {he} has made from berries, clay and soot.{view} "
         "What is in the picture? Two sentences in {his} own manner: what {he} paints, from where it is seen, and what is in the middle of it. No names.")
OWN_FEAST = " It is a feast the town keeps every year since it decided so, for on this day {why}."
SIGHTS = {"lighthouse": "a lighthouse at the water's edge", "mill": "a mill with a bakery", "school": "a school", "bathhouse": "a bathhouse at the hot spring",
          "monument": "a stone monument", "shrine": "a shrine", "bridge": "a bridge over the water", "meeting_place": "a meeting place with a fire", "well": "a well",
          "healer": "a healer's hut", "smithy": "a smithy", "kiln": "a kiln", "weaver": "a weaver's hut", "pen": "a sheep pen"}
# Whoever watches the town (engine 25): a wish spoken aloud, thanks for what came, and the name the town gives
WISH = ("\n\n{name} has come {where} to ask {someone} for {what}. Nobody has ever seen {whom}; {name} speaks aloud all the same, as to someone who listens. "
        "What does {name} say? One or two short sentences in {his} own manner: {he} says “you” to the one {he} asks, and says what {he} asks for.")
THANKS = ("\n\n{name} asked {someone} for {what}, aloud, and now it has come: {came}. {name} looks up and gives thanks, aloud. "
          "What does {name} say? One short sentence in {his} own manner, in which {he} says “you” to the one {he} thanks.")
WHOSE = ("\n\nThe town has gathered round the fire for its assembly. Most of them believe by now that someone watches over the town, though nobody has ever seen who. "
         "The town has no name for that someone. {name} wants to propose one tonight. What does {name} call whoever watches over the town? "
         "Answer with the name alone: two or three words, beginning with “the”.")
# An office to fill (engine 26): what each of the two who stand for it says to the town
SPEECH = ("\n\nThe town has gathered round the fire for its assembly. Tonight it chooses its {office} for the season to come. {task} "
          "Two stand for it, {name} and {other}. What speaks for {name}: {record}. {name} steps forward. What does {name} say to the town, to be chosen? "
          "One sentence in {his} own manner, to everyone, beginning with “I”.")       # (what speaks for the one who speaks: on a Tiiny one who stood for speaker offered to carry stones for the store)
MAKES = {"sure": "is certain that {someone} watches over the town, and answers", "yes": "believes that {someone} watches over the town",
         "wonders": "wonders whether someone watches over the town", "no": "thinks it was chance and nothing more", "": "does not know what to make of it"}
YOU_MADE = re.compile(r"\b(?:did you (?:make|made)|you(?:['’]ve| have)? made|you make|is (?:that|this) yours)\b", re.I)
AMBITION = ("\n\n{name} has set {his} heart on something, for the days to come: to {text}. What does {name} think to {himself} about it, "
            "and why does it matter to {him}? One short sentence, as {he} would think it, in {his} own manner.")
FULFILLED = ("\n\n{name} has just finished what {he} had set {his} heart on: {work}. Those nearby stop to look at it. "
             "What does {name} say aloud? One short sentence in {his} own manner.")
FOUNDING = ("\n\n{name} and the others have walked into this land from {side}, and have chosen where their town is to stand: {why}. "
            "{name} looks round the place where they will live from now on. What does {name} say aloud to the others? One short sentence in {his} own manner.")
FOUND = "\n\n{name} has just marked out the place where {what} will stand. What does {name} say aloud about it? One short sentence."
# (something happens every day, engine 31) what is said about an incident: one short sentence by whoever it is about, and a wandering bard's song
SONG = ("\n\n{name} is a wandering bard. Tonight {he} sits by the fire of {town} with the town round {him}, and sings of its past, as {he} has heard it told today:\n{facts}\n\n"
        "What does {name} sing? Four short lines about this town and its people, in simple words, using only what is told above; the last words of the first two lines rhyme, "
        "and so do the last words of the other two. Only the four lines, one below the other.")
TOLD_WORDS = {"patter": "\n\n{name} is a peddler, and has just set up {his} cart by the store of {town}, with {wares} to sell. What does {name} call out, to make the town want {his} wares? One or two short sentences in {his} own manner.",
              "kid": "\n\n{name} has searched the forest in the dark for {child}, a child of the town who had been lost since the afternoon, and has found {child_him} at last. What does {name} say to {child}? One short sentence in {his} own manner.",
              "won": "\n\nIt is {feast}. {name} has just won the footrace, out from the fire and back, with the whole town looking on. What does {name} call out? One short sentence in {his} own manner.",
              "cleared": "\n\nFood went missing from the store, and some in the town thought {name} had taken it. Now everyone knows: it was {thief}. What does {name} say to those who thought it of {him}? One short sentence in {his} own manner.",
              "star": "\n\n{name} has found the star that fell from the sky last night: a warm, glittering stone in the grass to the {way}. What does {name} say aloud? One short sentence in {his} own manner.",
              "hoard": "\n\n{name} followed an old map out to the {way} with the others, and has found {relic} that the people who lived here long ago left behind. What does {name} say aloud to the others? One short sentence in {his} own manner."}
WARE_WORDS = {"seedlings": "seedlings of berry bushes", "bees": "a hive of bees", "cat": "a cat that keeps mice out of a store", "tool": "a fine iron tool"}
MUSE = ("\n\n{name} is {doing}. {facet}\nWhat goes through {name}'s mind at this moment? Write only the thought itself, as {name} thinks it: a few plain words "
        "in {his} own manner, twelve at the most. Not “{name} thinks”, nothing said to anyone, no plan for the day.")
THINKS_THAT = r"(?:thinks|thought|wonders|muses|says to (?:it|him|her)self|tells (?:it|him|her)self)"      # how a model introduces a thought it was asked to write bare
SUBJECT = "what to do today, what the town needs, what was promised"
TELLER = ("You are the chronicler of {town}, a small town of small creatures between a forest and the water. They pick berries, catch fish, cut wood and "
          "break stone, build shelters, stores and fields, make friends, quarrel, raise children and grow old. You tell of them warmly and plainly, as a storyteller "
          "would. Each of them is a she or a he, as you are told: speak of them by name or as “she” and “he”, never as “it”. Answer only with what is asked for: no headings, no lists, no quotation marks around it.")
BIO = "{about} {age}\n\nIntroduce {name} to someone who has never met {him}, in one sentence of no more than thirty words, in the present tense (“{name} is …”)."
CHRONICLE = "Day {day} in the town of {town}, {season}. What happened:\n{facts}\n\nTell the story of this day in two or three sentences, in the past tense. Use only what is listed."
REPLY = ("\n\n{you} has walked over to {me}, and they talk. What has been said so far:\n{said}\n\nWhat does {me} say now? One or two short sentences, in {his} own manner, to {you}. "
         "Only {his} words: no name before them, no quotation marks, and nothing about what {he} does.")
REPLY_FIRST = ("\n\n{me} has walked over to {you} to talk{about}. What does {me} say first? One or two short sentences, in {his} own manner, to {you}. "
               "Only {his} words: no name before them, no quotation marks, and nothing about what {he} does.")
ASKED_TOWN = ("Someone who watches {town} asks: “{question}”\n\nWhat the town's record tells that may bear on it:\n{facts}\n\n"
              "Answer the question in one to three plain sentences, as the town's chronicler. Begin with the answer itself, and give the names, the days and the numbers the list has for it. "
              "Say nothing that does not answer the question. Every name, every number and every happening in your answer must stand in the list above: do not add what anyone is like, feels or did unless it is listed. "
              "Only if nothing in the list bears on the question, answer with this one sentence and nothing else: The town's record does not tell.")
SAGA = "What is known of {name}'s life so far:\n{facts}\n\nTell the story of {name}'s life so far in two or three sentences, in the past tense. Use only what is listed."


def card(bot, stage: str) -> str:
    """Who a creature is, for a model that writes its words: its nature as plain words and how it talks. Nothing in
    it is a sentence the creature could say again word for word (models do that with whatever they are handed)."""
    age, p = {"child": "a child", "elder": "old"}.get(stage, "grown up"), botlib.pro(bot)
    return f"{botlib.called(bot)}, called {botlib.byname(bot)}: {age}; {botlib.nature(bot)}. {p['He']} {botlib.speech(bot)}."


def about(state, rules, bid, lately: str = "") -> str:
    """What a model that writes is told about a creature at this moment: who it is, the time and the weather, the
    town and what it could use, what it carries, who its friends are and whom it is sore at, and how it feels. (The
    model that chooses reads minds.situation: that one weighs what a creature does, this one finds its words.)"""
    bot = state["bots"][bid]
    name, p = bot["name"], botlib.pro(bot)
    names = {k: v["name"] for k, v in state["bots"].items()}
    pack = minds._list(f"{n} {r}" for r, n in sorted(bot["pack"].items()) if n) if any(bot["pack"].values()) else "nothing"
    friends = [names[o] for o, b in sorted(bot["bonds"].items(), key=lambda kv: (-kv[1]["l"], kv[0])) if o in state["bots"] and b["l"] > 0.4][:3]
    sore = [f"{names[o]} ({why[0]})" for o, why in sorted((bot.get("sore") or {}).items()) if o in state["bots"]][:2]
    known = sorted(state["bots"], key=lambda o: (-bot["bonds"].get(o, {}).get("k", 0), o))
    lines = [card(bot, botlib.stage(bot, state["tick"], rules)), minds.when(state, rules), minds.town_facts(state, rules), minds.could_use(state, rules),
             f"{name} carries {pack}. " + (f"{p['He']} has a bed in a shelter." if bot["home"] else f"{p['He']} has no bed."),
             f"{p['His']} friends: {minds._list(friends)}." if friends else f"{p['He']} has no close friends yet."]
    if sore:
        lines.append(f"{p['He']} is sore at {minds._list(sore)}.")
    customs = minds.customs_told(state, rules, True)
    if customs:
        lines.append("The town's customs: " + customs)
    dog = engine.dog_of(state, bot) if engine.since(rules, "dog", state["tick"]) else None
    if dog:
        lines.append(f"{p['He']} has a dog" + (f", {dog['name']}," if dog.get("name") else "") + f" that follows {p['him']} everywhere.")
    if bot.get("vision"):
        lines.append(f"Last night {name} had a dream that is still with {p['him']}: “{bot['vision'][0]}”")
    sky = minds.sky_told(state, rules, bot)
    if sky:
        lines.append(sky)
    if lately:
        lines.append(f"Lately {name} {lately}.")
    lines.append(minds.body(bot))
    lines.append("The others in the town: " + minds._list(botlib.called(state["bots"][o]) for o in known if o != bid)[:500] + ".")
    return " ".join(lines)


STOP = frozenset("the a an and or but of to in on at for with is are was were be been it its i you we my your our me us that this these those as so not no do does did "
                 "have has had will would can could shall should there here what when where who how why if then than too very just".split())


def grams(text: str, n: int = 4) -> set:
    """The runs of `n` words in a text that say something (two of the words at least are more than small change)."""
    words = re.findall(r"[a-z’']+", str(text).lower())
    return {g for g in (tuple(words[i:i + n]) for i in range(len(words) - n + 1)) if sum(1 for w in g if w not in STOP) >= 2}


class Phrases:
    """What someone has said lately, as runs of four words. A run used twice already is worn: it isn't said a third
    time. (Counted in a town on a Tiiny: half of all lines used a run of four words their speaker had used before.)"""

    def __init__(self, keep: int = 40, worn: int = 2, n: int = 4):
        self.lines, self.count, self.keep, self.at, self.n = collections.deque(), collections.Counter(), keep, worn, n

    def add(self, text: str):
        mine = grams(text, self.n)
        self.lines.append(mine)
        self.count.update(mine)
        while len(self.lines) > self.keep:
            self.count.subtract(self.lines.popleft())

    def worn(self, text: str) -> list:
        return sorted(" ".join(g) for g in grams(text, self.n) if self.count.get(g, 0) >= self.at)

    def turns(self, text: str) -> list:
        """The worn turns of phrase in a text, each as long as it is worn there: runs that follow on each other are one
        ("to keep the old" and "keep the old ways" are "to keep the old ways")."""
        words = re.findall(r"[a-z’']+", str(text).lower())
        out, start, end = [], None, 0
        for i in range(len(words) - self.n + 1):
            g = tuple(words[i:i + self.n])
            if self.count.get(g, 0) < self.at or sum(1 for w in g if w not in STOP) < 2:
                continue
            if start is not None and i <= end:
                end = i + self.n
                continue
            if start is not None:
                out.append(" ".join(words[start:end]))
            start, end = i, i + self.n
        return out + ([" ".join(words[start:end])] if start is not None else [])

    def most(self, n: int = 5) -> list:
        """The most worn phrases, each as long as it is worn: runs that overlap are one phrase."""
        worn = {g for g, k in self.count.items() if k >= self.at}
        out, used = [], set()
        for g in sorted(worn, key=lambda g: (-self.count[g], g)):
            if g in used:
                continue
            words, grew = list(g), True
            used.add(g)
            while grew:
                grew = False
                for h in sorted(worn - used):
                    if list(h[:3]) == words[-3:]:
                        words.append(h[3])
                    elif list(h[1:]) == words[:3]:
                        words.insert(0, h[0])
                    else:
                        continue
                    used.add(h)
                    grew = True
                    break
            out.append(" ".join(words))
            if len(out) >= n:
                break
        return out


class Script:
    """A talk as a model writes it, taken in piece by piece: "Name: what it says", line after line, and at the end
    "So: what came of it". Whatever else stands there (a heading, what someone does) is nobody's line."""

    END = re.compile(r"^(?:So|Outcome|Result)\s*[:—–-]\s*(.+)$", re.I)       # what came of it, on a line of its own
    INNER = re.compile(r"(?<=[.!?…:—–])\s*\bSo\s*:\s*(.+)$")                # or behind a speaker's name, or at the end of what someone says

    def __init__(self, names):
        self.names, self.buf, self.outcome, self.over = list(names), "", "", False

    def feed(self, piece: str, end: bool = False) -> list:
        """Take in more of the text; returns the lines that are complete now, as [(name, words)]."""
        self.buf += piece
        out = []
        while "\n" in self.buf or (end and self.buf.strip()):
            line, _, self.buf = self.buf.partition("\n")
            got = self._line(line)
            if got:
                out.append(got)
        return out

    def _line(self, line: str):
        line = re.sub(r"^\s*(?:[-–•:]+|\d+[.)])\s*", "", line.replace("**", "").strip())      # "- Kolo: …", "1. Kolo: …", ":Kolo: …" (seen on the device)
        if self.over:
            return None                             # what came of it has been said: the talk is over, whatever a model adds
        end = self.END.search(line) or self.INNER.search(line)
        if end:
            self.outcome, self.over = whole(tidy(end.group(1), 1, 160, spoken=False)), True
            line = line[:end.start()].strip()
        for name in self.names:
            said = re.match(r"^" + re.escape(name) + r"\s*(?:\([^)]{0,40}\))?\s*[:—–]\s*(.+)$", line)
            if said:
                words = aloud(tidy(said.group(1), 2), name)
                return (name, words) if words else None
        return None


SAMPLE = "Good morning. This is how I sound when I talk with my neighbours in the town."      # what a voice says when it is made, and when someone asks to hear it
RATES = (1.0, 1.06, 1.12, 0.95, 1.09)      # how fast a grown inhabitant's voice is played, against the model's own: faster is higher. Small steps: the Tiiny
AGE = {"child": 1.12, "adult": 1.0, "elder": 0.92}     # takes no "speed" for speech (asked: "Only 1.0 is supported"), so a higher voice is also a quicker one. A child's is higher still, an old one's lower


def voice_of(bot, stage: str, take: int = 0) -> str:
    """How a creature sounds, in words for a model that makes a voice from a description. It follows from who the
    creature is, so the same creature is always described the same way; `take`: another voice for it, if asked."""
    tr = bot["traits"]
    h = bot["hue"] + 11 * take
    she = botlib.sex_of(bot) == "she"
    who = ("a small girl" if she else "a small boy") if stage == "child" else ("an old woman" if she else "an old man") if stage == "elder" else ("a young woman" if she else "a young man")
    pitch = ("very high and thin" if stage == "child" else ("thin and a little cracked" if she else "low and a little gravelly") if stage == "elder"
             else (("high and bright", "bright", "warm", "soft", "clear and light") if she else ("bright", "warm", "soft and low", "deep", "full"))[h % 5])
    colour = ("clear", "a little husky", "breathy", "a little nasal", "round and full", "reedy")[(h // 5 + take) % 6]
    pace = "quick" if tr["hardworking"] > 0.6 else "slow and unhurried" if tr["hardworking"] < 0.35 else "calm"
    mood = "lively and friendly" if tr["sociable"] > 0.6 else "quiet and a little shy" if tr["sociable"] < 0.35 else "plain and steady"
    return f"The voice of {who}: {pitch}, {colour}, {pace}, {mood}."


def voice_how(bot, stage: str, take: int = 0) -> dict:
    """What is needed to give a creature its voice at this moment: how old it is, how it would be described, and
    which voice of its own this is (it gets another when asked)."""
    return {"stage": stage, "describe": voice_of(bot, stage, take), "take": take, "sex": botlib.sex_of(bot)}


def wav_seconds(data: bytes) -> float:
    """How long a WAV plays, read from its header (0 when it can't be told)."""
    try:
        i = data.index(b"fmt ")
        rate = int.from_bytes(data[i + 16:i + 20], "little")       # bytes per second
        j = data.index(b"data", i)
        size = int.from_bytes(data[j + 4:j + 8], "little")
        size = len(data) - j - 8 if size in (0, 0xFFFFFFFF) or size > len(data) else size
        return size / rate if rate else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


def same(a: str, b: str) -> bool:
    """Do two lines say the same thing in nearly the same words? (A small model asked twice often answers twice alike.)"""
    wa, wb = (set(re.findall(r"[a-z’']+", t.lower())) for t in (a, b))
    return bool(wa and wb) and len(wa & wb) / len(wa | wb) >= 0.7


SAID = r"(?:says|said|answers|answered|replies|replied|asks|asked|adds|added|whispers|whispered|calls|called)"
TO_SOMEONE = re.compile(r"\b(?:I|me|my|mine|myself|you|your|yours|yourself|we|us|our|ours|let)\b", re.I)      # words of someone who speaks, not of someone told about
WHOLE = re.compile(r"[.!?…][”\"’']?$")        # how a sentence that wasn't cut off ends


def tidy(text, sentences=2, most=240, spoken=True) -> str:
    """A model's answer as one plain line: no quotation marks around it, no line breaks, no more than asked for, and
    nothing that was cut off after a whole sentence. `spoken`: it is something a bot says or thinks, so what a model
    tells around the words goes too: "Asafi says, “…”", "*smiles*", and what the other one answers."""
    text = str(text or "")
    text = re.sub(r"\*\*([^*\n]+)\*\*", r"\1", text)                                              # **bold** is only a way of writing
    if spoken:                                  # *smiles*, (nodding): at the start, the end, or between sentences
        text = re.sub(r"(?:^|(?<=[.!?…])|(?<=[.!?…] ))\s*(?:\*[^*\n]{1,60}\*|\([^()\n]{1,60}\))|(?:\*[^*\n]{1,60}\*|\([^()\n]{1,60}\))\s*$", " ", text)
    text = " ".join(text.replace("*", "").split())
    if spoken:
        text = re.sub(r"^[A-Z][a-z]+(?:: *| " + SAID + r"[,:] *)(?=[A-Z])", "", text)                  # "Asafi: …", "Asafi says, …" → the words alone
        bits = re.split(r"[“\"]([^”\"]*)[”\"]?", text)         # what stands outside quotation marks, and inside, in turn
        if len(bits) > 1 and not any(TO_SOMEONE.search(out) for out in bits[0::2]):
            text = " ".join(b.strip() for b in bits[1::2] if b.strip())      # "Asafi smiles and says, “…” Asafi adds, “…”": the words alone
        else:                                   # its own tale ("Koren said, “come”, and I went") stays; what the model has the other one answer goes
            text = re.split(r"\s+[A-Z][a-z]+ " + SAID + r"[,:] *[“\"]", text)[0]
    else:
        quoted = re.match(r"^[“\"]([^”\"]+)[”\"]$", text)
        if quoted:
            text = quoted.group(1)
    text = text.strip("“”\"' ")
    parts = re.split(r"(?<=[.!?…])\s+", text)[:sentences]
    if len(parts) > 1 and not WHOLE.search(parts[-1]):         # it ran out of room in the middle of a sentence: the whole ones stay
        parts = parts[:-1]
    text = " ".join(parts).strip("“”\" ")
    if len(text) > most:
        text = text[:most].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return text


# What follows “her” when it stands for someone ("I saw her.", "tell her the store is empty") and not before something of hers ("her berries")
AFTER_IT = (r"(?=\s*(?:$|[.,;:!?…”\"]|\b(?:and|or|but|to|in|on|at|for|with|about|from|by|when|while|because|if|as|before|after|again|too|now|today|tomorrow|yesterday|so|then|that|who|is|was|has|had|"
            r"will|would|can|could|did|does|my|your|our|their|the|a|an|some|this|these|those|what|how|where|why|not|up|down|out|off|away|back|home|here|there|once|twice)\b))")


PRONOUN = re.compile(r"\b(?:she|he|her|hers|him|his|herself|himself)\b", re.I)


def _as(text: str, sex: str) -> str:
    """A sentence about a she or a he, with the other one's words put right."""
    def put(word):
        return lambda m: word.capitalize() if m.group(0)[:1].isupper() else word
    if sex == "she":
        text = re.sub(r"\bhimself\b", put("herself"), text, flags=re.I)
        text = re.sub(r"\bhe\b", put("she"), text, flags=re.I)
        text = re.sub(r"\bhim\b", put("her"), text, flags=re.I)
        text = re.sub(r"\bhis\b" + AFTER_IT, put("hers"), text, flags=re.I)       # "the cloak is his."
        return re.sub(r"\bhis\b", put("her"), text, flags=re.I)                  # "his berries"
    text = re.sub(r"\bherself\b", put("himself"), text, flags=re.I)
    text = re.sub(r"\bshe\b", put("he"), text, flags=re.I)
    text = re.sub(r"\bhers\b", put("his"), text, flags=re.I)
    text = re.sub(r"\bher\b" + AFTER_IT, put("him"), text, flags=re.I)           # "I saw her." / "I thought of her because …"
    return re.sub(r"\bher\b", put("his"), text, flags=re.I)                      # "her berries"


def regender(text: str, people: dict, about: str = "") -> str:
    """She is “she” and he is “he”. A model that speaks of an inhabitant in the other one's words is put right where it
    is plain whom a sentence speaks of: the one inhabitant it names, or else the one the sentence before it named (at
    the start: `about`). A sentence that names two is left as it is. `people`: {name: "she" | "he"}."""
    if not people or not text:
        return text
    find = re.compile(r"\b(" + "|".join(re.escape(n) for n in sorted(people, key=len, reverse=True)) + r")(?:’s|'s)?(?![\w’'])")
    out, last = [], about if about in people else ""
    for part in re.split(r"(?<=[.!?…])\s+", text):
        here = list(dict.fromkeys(find.findall(part)))
        who = here[0] if len(here) == 1 else "" if here else last
        last = who
        out.append(_as(part, people[who]) if who else part)
    return " ".join(out)


LOOSE_ENDS = frozenset("and or of the a an for to in on at by with from under over & its our my".split())      # words a name can't end with
# The word for one kind of thing in the name of another: a pen is not called a bridge. (On a Tiiny a pen was named “The
# Bridge of …”: a bridge was being built in the town, and the writer had read of it.) A house, a home, a nest, a rest,
# a hearth are anybody's words. And a name is more than what the thing is: of twenty shelters the writer named for a
# town without a past, seven were “The New Shelter” and one “A new shelter” (`nameless`).
KIND_WORDS = {"bridge": ("bridge",), "store": ("store", "storehouse"), "well": ("well",), "kiln": ("kiln",), "pen": ("pen", "fold"), "shelter": ("shelter",), "workshop": ("workshop",),
              "smithy": ("smithy", "forge"), "weaver": ("weaver", "loom"), "monument": ("monument",), "shrine": ("shrine",), "healer": ("healer", "remedy"), "field": ("field",), "wall": ("wall", "tower", "gate"),
              "jetty": ("jetty", "pier"), "lodge": ("lodge",), "quarry": ("quarry",), "crag": ("crag",)}
# The places out on the land: what each is called when a name has to say it is no such thing, and the words that only
# say what it is. (A spring, a tree, a stone are anybody's words: a shelter may be "The Spring Nest".)
PLACES = {"spring": "hot spring", "stones": "ring of standing stones", "greattree": "giant tree", "beetree": "bee tree", "crag": "crag",
          "ruins": "old ruins", "waterfall": "waterfall", "cave": "cave", "pond": "lily pond"}          # (the last four: more places, engine 32)
PLACE_WORDS = {"spring": ("hot", "warm", "spring", "springs"), "stones": ("standing", "stones", "stone", "ring", "circle"), "greattree": ("giant", "great", "tree"),
               "beetree": ("bee", "bees", "tree", "honey"), "crag": ("lookout", "crag", "rock"),
               "ruins": ("old", "ruin", "ruins", "ruined", "house"), "waterfall": ("water", "waterfall", "falls", "fall"), "cave": ("cave", "cavern", "hole"),
               "pond": ("lily", "lilies", "pond", "pool")}


def misnamed(name: str, kind: str) -> str:
    """The word in a name that says another kind of thing than the one that is named ('' when it fits)."""
    words = set(re.findall(r"[a-z]+", name.lower()))
    return next((w for k, ws in sorted(KIND_WORDS.items()) if k != kind for w in ws if w in words and w not in KIND_WORDS.get(kind, ())), "")


PLAIN = frozenset("the a an new first second other another old town towns our own of for little big small".split())      # words that say nothing of their own
SMALL = frozenset("of the a an and in on at for to by with from under over".split())                                 # words a name writes small, after its first


def nameless(name: str, kind: str) -> bool:
    """Does a name only say what the thing is ("The New Shelter", "A new pen", "The Town's First Well")?"""
    words = re.findall(r"[a-z]+", re.sub(r"[’']s\b", "", name.lower()))
    what = set(KIND_WORDS.get(kind, ())) | set(kind.split("_")) | set(PLACE_WORDS.get(kind, ()))
    return bool(words) and all(w in PLAIN or w in what for w in words)


def name_again(name: str, kind: str) -> str:
    """What the writer is told when a name will not do ('' when it will): it says another kind of thing, or only what
    the thing is."""
    wrong = misnamed(name, kind)
    if wrong:
        what = PLACES.get(kind, kind.replace("_", " "))
        return f" It is {'an' if what[0] in 'aeiou' else 'a'} {what}, not a {wrong}: the name must not say “{wrong}”."
    if re.search(r"\b(?:is|are|was|were|has|have)\b", name.lower()):           # ("The Tree Is Old", "The Crag Is High", on the device)
        return " A name, not a sentence: two or three words, such as only this one could be called."
    if nameless(name, kind):           # (told the name itself, the writer builds on it: "The Hot Spring" came back as "The Hot Spring of Stones". So it is told the words to do without)
        own = [w for w in dict.fromkeys(re.findall(r"[a-z]+", name.lower())) if w in set(KIND_WORDS.get(kind, ())) | set(kind.split("_")) | set(PLACE_WORDS.get(kind, ()))]
        return " That only says what it is. Give it a name of its own, one without " + (f"the word “{own[0]}”" if len(own) == 1 else "the words " + minds._list(f"“{w}”" for w in own)) + "." if own else \
            " That only says what it is: give it a name of its own."
    return ""


def taken_names(state) -> list:
    """The names the town has given to what it built and to the places it found: nothing else is called by one of them."""
    return sorted({b["name"] for b in state["buildings"].values() if b.get("name")} | {m["name"] for m in (state.get("marks") or {}).values() if m.get("name")})


def is_taken(name: str, taken) -> bool:
    """Is this name one the town has already given? "The Long Shelf" and "Long Shelf" are one name."""
    bare = lambda n: " ".join(w for w in re.findall(r"[a-z’']+", str(n).lower()) if w not in ("the", "a", "an"))
    return bool(bare(name)) and bare(name) in {bare(t) for t in taken or ()}


def named(text: str, but: str = "") -> str:
    """The name in an answer that tells of it: "The new shelter is called the Safe Nest." → "The Safe Nest". `but`: a
    name the writer was told will not do, which an answer may repeat before it gives the new one."""
    if but and not re.search(re.escape(but) + r"[”\"]?\s+(?:of|by|in|on|at|under|beside|near|where|that|which)\b", text, flags=re.I):       # ("The First Pen The Sheep's Rest", on the device;
        text = re.sub(r"[“\"]?" + re.escape(but) + r"[”\"]?", " ", text, count=1, flags=re.I).strip(" :.,;!-–—→>\n")                              # not "The Hot Spring of Stones": that is one name)
    inside = re.search(r"[“\"]([^”\"]{2,40})[”\"]", text)
    told = re.search(r"\b(?:is called|will be called|shall be called|call it|calls it|called it|name it|names it|named it|is named|its name is)\s+(.+?)[.!]*$", text)
    name = inside.group(1) if inside else told.group(1) if told else text
    words = re.split(r"\s*[,;:(]", name)[0].split()[:5]                # a name, not a list of them ("The new shelter, the safe place, the res" was seen on the device)
    again = next((i for i, w in enumerate(words) if i >= 2 and w == "The"), None)       # nor two run together ("The Honey Tree The Sting")
    if again:
        words = words[:again]
    while len(words) > 1 and (words[-1].lower().strip(".!") in LOOSE_ENDS or re.search(r"[’']s$", words[-1].strip(".!"))):       # one that was cut off ("The Kiln of Fire and", "The Hearth
        words.pop()                                                                                                             # and the Hearthkeeper's", on the device) ends where it can end
    if len(words) == 1 and words[0].lower().strip(".!") in LOOSE_ENDS:
        return ""
    return " ".join(w if i and w.lower() in SMALL else w[:1].upper() + w[1:] for i, w in enumerate(words))      # ("The Thrifty's new shelter" was seen on the device)


def whole(text: str) -> str:
    """A sentence that was cut off, ended where it can end: at its last comma if most of it stands before that, and
    with “…” otherwise. A whole one comes back as it is."""
    if not text or WHOLE.search(text):
        return text
    head = re.split(r"[,;:](?=[^,;:]*$)", text)[0].rstrip()
    return head + "." if head != text and len(head) >= 0.5 * len(text) else text.rstrip(" ,;:") + "…"


def aloud(text: str, name: str) -> str:
    """Only what was said. A sentence that tells what the speaker does ("Wimko hums a tune and walks off.") is a stage
    direction, however the model was asked; once there is one, only sentences that speak to someone are kept."""
    parts = re.split(r"(?<=[.!?…])\s+", text)
    starts = re.compile(r"^(?:(?:And )?[Tt]hen,? )?" + re.escape(name) + r"(?:’s|'s)?\s+[a-z]")
    told = lambda p: bool(starts.match(p)) and not TO_SOMEONE.search(p)
    if not name or not any(told(p) for p in parts):
        return text
    return " ".join(p for p in parts if TO_SOMEONE.search(p))


def addressed(text: str, name: str) -> bool:
    """Is this something `name` says to someone, and not something told about it? It speaks as “I”, “you” or “we”, or
    at least does not speak of itself by name. (“Why does the sky hide its face? Give water to the fields.” is a wish
    as good as any: a Tiiny wrote it, and a rule that asked for a “you” had left it out.)"""
    return bool(text) and (bool(TO_SOMEONE.search(text)) or not re.search(r"\b" + re.escape(name) + r"\b", text))


def says(text: str, gist: str) -> bool:
    """Does a sentence say what it was asked to say: does it share a word that carries meaning with the gist of it?
    (Words of four letters and more once their ending is off: "painted" and "paint", "resting" and "rest",
    "lanterns" and "lantern"; not "hungry" and "hung".)"""
    plain = {"that", "every", "town", "them", "they", "with", "from", "this", "will", "should", "would", "have", "each", "other", "only", "when", "what", "whoever", "custom", "there", "their",
             "ours", "into", "ones", "everyone", "whenever", "itself"}
    stem = lambda w: next((w[:-len(end)] for end in ("ing", "ed", "es", "s") if w.endswith(end) and len(w) - len(end) >= 4), w)
    stems = lambda s: {stem(w) for w in re.findall(r"[a-z]{4,}", s.lower()) if w not in plain and stem(w) not in plain}
    return bool(stems(text) & stems(gist))


def within(text: str, most: int) -> str:
    """As many whole sentences of a text as fit into `most` characters (a line said aloud has that much room): what
    does not fit is left off at a full stop, never in the middle. (One story by the fire of six ran to 238 characters
    and broke off with “and named…” on a Tiiny.)"""
    out = ""
    for part in re.split(r"(?<=[.!?])\s+", (text or "").strip()):
        if len(out) + len(part) + (1 if out else 0) > most:
            break
        out += (" " if out else "") + part
    return out


def own_words(text: str, pick: dict) -> str:
    """The proposer's sentence for a custom of the catalogue (`pick`: one of engine.offers()) if it can stand, else the
    catalogue's plain words: it begins with “We”, is a whole sentence (a short one that only lacks its full stop
    gets it: five of twenty-two came that way on a Tiiny) and says what was to be proposed; one that proposes to
    give a custom up says so."""
    text = (text or "").strip()
    if text and not WHOLE.search(text) and len(text.split()) <= 18:
        text += "."
    ok = bool(re.match(r"[Ww]e\b", text)) and bool(WHOLE.search(text)) and (bool(GIVES_UP.search(text)) if pick.get("drop") else says(text, pick["gist"]))      # (“we”: some of them write without capitals, and that is their manner)
    return text if ok else pick["text"]


def _names(names: dict, ids) -> str:
    """Several inhabitants by name, in a list: "Mira, Tob and Lin"."""
    got = [names[i] for i in ids if i in names]
    return got[0] if len(got) == 1 else ", ".join(got[:-1]) + " and " + got[-1] if got else ""


def echoes(new: str, old: str) -> bool:
    """Is `new` an old sentence again, or the old one with more hung on it?"""
    wa, wb = (set(re.findall(r"[a-z’']+", t.lower())) for t in (new, old))
    return bool(wa and wb) and len(wa & wb) / min(len(wa), len(wb)) >= 0.8


def verse_of(text) -> str:
    """A verse as a model wrote it: two lines, one below the other, without quotation marks, numbers or a heading;
    "" when it is not two lines of a song."""
    lines = []
    for raw in re.split(r"\n+|\s+/\s+", str(text or "")):
        line = re.sub(r"^\s*(?:\d+[.)]|[-*•]|verse\s*\d*:)\s*", "", raw, flags=re.I).strip(" “”\"'*_")
        if line and not line.endswith(":"):        # ("Here is the new verse:")
            lines.append(line)
    if len(lines) == 1:                            # both lines on one: parted at the comma nearest the middle
        one = lines[0]
        cuts = [m.end() for m in re.finditer(r"[,;] ", one)]
        if cuts:
            mid = min(cuts, key=lambda c: abs(c - len(one) / 2))
            lines = [one[:mid].strip(), one[mid:].strip()]
    lines = lines[:2]
    if len(lines) < 2 or any(len(x) > 90 or len(x.split()) < 3 for x in lines):
        return ""
    return "\n".join(x[:1].upper() + x[1:] for x in lines)


def song_of(text) -> str:
    """A bard's song as a model wrote it: two to four lines, one below the other, without quotation marks, numbers or a
    heading; "" when it is no song."""
    lines = []
    for raw in re.split(r"\n+|\s+/\s+", str(text or "")):
        line = re.sub(r"^\s*(?:\d+[.)]|[-*•]|(?:verse|line|song)\s*\d*:)\s*", "", raw, flags=re.I).strip(" “”\"'*_")
        if line and not line.endswith(":") and len(line) <= 90 and len(line.split()) >= 3:
            lines.append(line[:1].upper() + line[1:])
    return "\n".join(lines[:4]) if len(lines) >= 2 else ""


def carved_line(text) -> str:
    """Words for the town's stone as a model proposed them: the words alone, in whole sentences, as many as fit in sixteen
    words ("We built it. We remember. We endure."); none that asks a question. "" otherwise. (Asked at an assembly on a
    Tiiny, seventeen of seventeen gave words that could stand, several of them as short sentences in a row; once, in a
    running town, the answer ran on into a story of nineteen words.)"""
    words = re.sub(r"^(?:I propose(?: that)?(?: we carve)?|We carve|Let us carve|Carve)\b[^:“\"]{0,30}[:,]?\s*", "", tidy(text, 4), flags=re.I).strip(" “”\"'")
    kept = []
    for part in re.split(r"(?<=[.!?…])\s+", words):
        if kept and len(" ".join(kept + [part]).split()) > 16:
            break
        kept.append(part)
    line = engine.carved(" ".join(kept))
    return line[:1].upper() + line[1:] if line and not line.endswith("?") and 3 <= len(line.split()) <= 16 else ""


def year_words(text) -> str:
    """A year's name as the chronicler gave it: "the year of …", one to six words after that; "" otherwise."""
    name = engine.clean_name(tidy(text, 1, spoken=False), 60)
    found = re.match(r"^(?:the\s+)?year\s+of\s+(.+)$", name, re.I)
    rest = found.group(1).strip() if found else ""
    return f"the year of {rest}" if rest and len(rest.split()) <= 6 else ""


def town_view(state, rules) -> str:
    """What stands in the town, as someone who paints it would see it: its great works first, then its wall, then the
    rest (a sentence for the painter; measured on a Tiiny, without it all eight paintings showed a meadow and a fire)."""
    kinds = collections.Counter(b["kind"] for b in state["buildings"].values() if b["done"])
    out = [SIGHTS[k] for k in ("lighthouse", "mill", "school", "bathhouse") if kinds.get(k)]
    if (state.get("wall") or {}).get("closed"):
        out.append("a wall with gates and towers round it")
    homes = kinds.get("house", 0) + kinds.get("shelter", 0)
    out += [SIGHTS[k] for k in ("monument", "shrine", "bridge") if kinds.get(k)]
    out += ([f"{'many' if homes > 8 else 'a few'} houses with roofs of thatch"] if homes else []) + (["fields"] if kinds.get("field") else [])
    out += [SIGHTS[k] for k in ("meeting_place", "well", "healer", "smithy", "kiln", "weaver", "pen") if kinds.get(k)]
    return f" What stands in the town: {', '.join(out[:9])}." if out else ""


class Thoughts:
    KEEP = {"talk": 40, "assembly": 30, "toast": 40, "vows": 40, "eulogy": 30, "found": 40, "wish": 40, "thanks": 60, "plan": 300, "muse": 30, "reflect": 300, "name": 600, "chronicle": 700, "bio": 5000, "saga": 1400, "tale": 40, "reply": 40, "judged": 90, "year": 700, "paint": 600, "founding": 120, "ambition": 240, "fulfilled": 90, "song": 240, "told": 90}   # ticks after which a thought comes too late
    FIRST = {"talk": 1, "assembly": 1, "toast": 1, "vows": 1, "eulogy": 1, "found": 1, "wish": 1, "thanks": 1, "plan": 2, "name": 3, "muse": 3, "reflect": 4, "chronicle": 5, "bio": 6, "saga": 7, "tale": 1, "reply": 0, "judged": 2, "year": 5, "paint": 0, "founding": 1, "ambition": 3, "fulfilled": 1, "song": 1, "told": 1}                # what is asked first when several wait
    MUSE_EVERY = 12.0      # seconds, at the least, between two passing thoughts of whoever is being followed
    MUSE_BUDGET = 0.6      # the part of the hour's budget beyond which no passing thought is written: plans and talk come first
    PART = 4               # two who talk and are further apart than this have parted: what was still to be said stays unsaid
    STAY = 90              # ticks two wait for each other's words at the most (a model that takes longer has lost them)
    WAITING_TALKS = 2      # more meetings than this waiting to be put into words: the next ones stay wordless
    FLOOR_WAIT = 25.0      # seconds the assembly waits for a word of whoever leads someone who stands there, the town staying together meanwhile
    HAND_WAIT, HAND_LINES = 75.0, 4      # a talk of whoever leads an inhabitant: seconds without a typed line before the led one finds the words itself; and how many lines of theirs a talk holds
    TALE_AT = 1170         # from half past seven in the evening a story may be told by the fire
    PLAN_FROM, REFLECT_AT, SAGA_AT = 360, 1260, 720     # minutes of the day: plans from 06:00, reflections at 21:00 (the bell for the assembly is the world's own: rules.json)
    ALIKE = 0.9            # two lines whose meanings are this close (cosine of their embeddings) are the same line again

    def __init__(self, sched, record, seed=None, sync=False):
        self.sched, self.record, self.memory, self.sync = sched, record, Memory(record), sync
        self.rng = engine.Rng(seed if seed is not None else int.from_bytes(os.urandom(8), "big"))
        self.jobs, self.count, self.cond = [], itertools.count(), threading.Condition()
        self.done = collections.deque()
        self.tick, self.marked = -1, False
        self.planned, self.reflected, self.proposed, self.sung = {}, {}, None, {}
        self.told_tale, self.last_tale = None, None      # the day a story was last told by the fire, and the day it was about
        self.busy = set()                      # bots whose talk is being put into words
        self.hand = None                       # the talk whoever leads an inhabitant is in just now: they type their side of it, the other answers (see hand_say)
        self.waits_for, self.word = None, {}       # what the assembly waits for from whoever leads someone who stands there (their vote, a custom of their own, their plea to stay), and what they have said to it
        self.made = collections.Counter()      # how many thoughts of each kind, for the page
        self.subjects = {}
        self.said = {}                         # (who, to whom) -> its last lines, so that nobody says the same thing twice
        self.lately = {}                       # who -> the longer lines it said to anyone or was told lately: not to be handed on word for word
        self.phrases = {}                      # who -> the runs of words it has used lately (Phrases)
        self.worn = Phrases(keep=300, worn=6)  # the same for the whole town: what everyone keeps saying isn't said again by anyone
        self.meant = {}                        # who -> the meanings of its last lines (embeddings), to tell a line that only sounds new
        self.topics = {}                       # (a, b) sorted -> what their last talks were about
        self.about_last = {}                   # who -> what its last talk was about
        self.outcomes = collections.deque(maxlen=12)       # what came of the town's last talks
        self.opined = Phrases(keep=60, worn=1, n=3)        # what has been thought of anyone lately: an opinion isn't formed in the words of another
        self.moulds = Phrases(keep=24, worn=2)             # the runs of words in the customs proposed so far: a third one in the same mould is not proposed
                                                           # (in an 87-day town on a Tiiny, 14 of 17 customs of its own making ended in the same dozen words)
        self.known_vecs = {}                      # what the embedding model made of the town's sentences, for questions about the town: {sentence: vector}
        self.founded = collections.deque(maxlen=12)        # what the last founders said of their sites
        self.town = ""                                     # the town's name, as the writing model is told it
        self.people, self.sexes = {}, {}                   # who is a she and who a he: by name (the dead too) and by id
        self.meets, self.assembling = {}, None             # assemblies whose words are coming out one after the other; and the one that is being put into words
        self.spoke = set()                                 # who called out at the last assembly: others have the word before them the next time
        self.righted = collections.Counter()               # how often a model called a she “he” or the other way round, among the texts that speak of someone as either;
                                                           # and how often a name said another kind of thing ("named anew"), and was then left out ("left unnamed")
        self.rights = collections.deque(maxlen=30)         # the latest of them, as written and as put right
        self.after = {}                        # bot -> what it has just finished, for the plan that follows
        self.talks, self.talk_ids = {}, itertools.count(1)   # talks whose lines are coming out one after the other
        self.open_talks = {}                   # talks whose words are still being written or waiting: key -> {"a", "b", "t", "written"}
        self.writing = None                    # the bot whose words are being written right now
        self.doing = None                      # the thought that is being had right now: {"kind", "bot"}
        self.told = set()                      # bots that have been introduced (their one-sentence portrait)
        self.chronicled = None
        self.named_year, self.painted_on = None, None      # the last year asked a name for, and the day of the last season's painting
        self.painting = None                   # who paints the town just now: {"bot", "name", "since"} (the town stands still meanwhile: minds.OnTiiny.pending)
        self.paint_why = ""                    # why the last painting came to nothing, for the page
        self.voices = collections.OrderedDict()   # the sound of the latest spoken lines, by the key their say command carries
        self.voicing = threading.RLock()       # a voice is made once, whoever asks for it first (the town's own talk, or someone who wants to hear it)
        self.takes = dict(record.setting("voice_takes", {}) or {})      # bot -> which voice of its own it has (it gets another when someone asks)
        self.had = dict(record.setting("voice_had", {}) or {})          # bot -> the named voices it has had and was rid of: not those again
        self.watched = lambda: ""              # the inhabitant someone is following (set by whoever runs the town): its passing thoughts are written, nobody else's
        self.mused = {}                        # bot -> the tick of its last passing thought
        self.musings = {}                      # bot -> its last passing thoughts, and the runs of words in them: it doesn't think the same thing over and over
        self.facets = {}                       # bot -> what its last three passing thoughts turned on
        self.mused_by_all = Phrases(keep=80, worn=1)      # the runs of words in the town's last passing thoughts: whoever is followed next doesn't think in a neighbour's words
        self.musings_of_all = collections.deque(maxlen=40)      # and the thoughts themselves ("Rain is good." came to two neighbours, a while apart, on the device)
        self.hear = lambda: False              # is anyone listening? (set by whoever runs the town: no voice is made for nobody)
        self.floor, self.unspoken = None, 0    # who has the word just now: (speaker, spoken to, until when); and how many lines went unspoken because another talk had it
        self.floor_lock = threading.Lock()
        self.pace = lambda: 2.0                # seconds a tick takes right now: a spoken line holds a talk for as long as it sounds
        self.stopping, self.thread = False, None

    # -- the world's thread ------------------------------------------------------------------------------------------
    def notice(self, state, rules, events):
        """Once per tick, with what just happened. In sync mode this also does the thinking, and raises Unavailable
        when the Tiiny can't be asked; calling it again goes on where it stopped."""
        if state["tick"] != self.tick:
            self.tick = state["tick"]
            self._look(state, rules, events)
        if self.sync:
            self._work_through()
        elif self.thread is None:
            self.thread = threading.Thread(target=self._work, daemon=True, name="thoughts")
            self.thread.start()

    def collect(self, state=None) -> list:
        """The commands that thoughts have turned into since the last call. What belongs to a talk comes out in its
        order: a line when the one before has been heard (engine.line_time), what came of the talk after its last
        line, and nothing at all once the two have parted. Without `state` everything is handed over as it is."""
        out, later = [], []
        tick = state["tick"] if state else None
        while self.done:
            cmd = self.done.popleft()
            key = cmd.get("_talk")
            if cmd.get("_meet") is not None and state is not None:     # said at the assembly: one after the other, for as long as the town stands together
                meet, seq = state.get("assembly"), self.meets.setdefault(cmd["_meet"], {"next": 0, "at": 0})
                if not meet or not meet["open"] or meet["t"] != cmd["_meet"]:
                    continue                       # they have gone home: what was still to be said, or counted, stays so
                if cmd["_n"] != seq["next"] or tick < seq["at"]:
                    later.append(cmd)
                    continue
                speaker = engine.anyone(state, cmd.get("bot"))
                heard = (cmd.get("hold") or engine.line_time(cmd["say"])) if "say" in cmd else 0
                seq.update(next=seq["next"] + 1, at=tick + heard + (1 if heard else 0))
                if "say" not in cmd or (speaker and (engine.attending(state, speaker) or speaker.get("guest"))):      # (whoever has left meanwhile says nothing)
                    out.append({k: v for k, v in cmd.items() if not k.startswith("_")})
                continue
            if key is None or state is None:
                out.append({k: v for k, v in cmd.items() if not k.startswith("_")})
                continue
            talk = self.talks.setdefault(key, {"next": 0, "at": 0, "over": False, "last": tick})
            a, b = engine.anyone(state, cmd["bot"]), engine.anyone(state, cmd.get("to") or cmd.get("bond"))
            if talk["over"] or not a or not b or abs(a["pos"][0] - b["pos"][0]) + abs(a["pos"][1] - b["pos"][1]) > self.PART:
                talk["over"] = True
                continue
            if cmd["_n"] != talk["next"] or tick < talk["at"]:
                later.append(cmd)
                continue
            heard = (cmd.get("hold") or engine.line_time(cmd["say"])) if "say" in cmd else 0
            talk.update(next=talk["next"] + 1, at=tick + heard, last=tick)
            out.append({k: v for k, v in cmd.items() if not k.startswith("_")})
        self.done.extend(later)
        for key in [k for k, v in self.talks.items() if tick is not None and tick - v["last"] > 200]:
            del self.talks[key]
        if state is not None:                      # while words are being written, or wait to be said, the two stay together
            meet = state.get("assembly")
            if meet and meet["open"] and meet["end"] - tick <= 3 and (self.assembling == meet["t"] or any(c.get("_meet") == meet["t"] for c in later)):
                out.append({"assembly": "hold"})   # and so does a town at its assembly (asked only when it would end otherwise)
            for key in [k for k in self.meets if not meet or k != meet["t"]]:
                del self.meets[key]
            waiting = {c.get("_talk") for c in later}
            for key, talk in list(self.open_talks.items()):
                a, b = state["bots"].get(talk["a"]), engine.anyone(state, talk["b"])
                over = self.talks.get(key, {}).get("over") or not a or not b or tick - talk["t"] > self.STAY or (talk["written"] and key not in waiting)
                if over or abs(a["pos"][0] - b["pos"][0]) + abs(a["pos"][1] - b["pos"][1]) > self.PART:
                    del self.open_talks[key]
                elif a["task"] and a["task"]["kind"] in ("talk", "give") and a["task"]["arg"] == talk["b"] and a["task"].get("met") and a["task"]["left"] <= 2:
                    out.append({"bot": talk["a"], "wait": talk["b"]})      # only when their talk would end otherwise: once every few ticks
        return out

    def speaking_next(self) -> list:
        """The bots whose words are on their way: being written, or waiting for the other to finish."""
        return sorted({c["bot"] for c in list(self.done) if (c.get("_talk") or c.get("_meet") is not None) and "say" in c} | ({self.writing} if self.writing else set()))

    def stop(self):
        with self.cond:
            self.stopping = True
            self.cond.notify_all()
        if self.thread:
            self.thread.join(10)

    def _look(self, state, rules, events):
        tick, now = state["tick"], engine.clock(state, rules)
        self.town = state.get("name") or ""
        if self.hand:
            self._hand_tend(state)
        everyone = list((state.get("away") or {}).values()) + list(state["gone"].values()) + list((state.get("guests") or {}).values()) + list(state["bots"].values())
        self.people, self.sexes = {b["name"]: botlib.sex_of(b) for b in everyone}, {b["id"]: botlib.sex_of(b) for b in everyone}
        day, today = now["day"], state["tick"] - now["minute"]
        if not self.marked:        # after a start in the middle of a day: what was already thought today, and what has been said lately
            self.marked = True
            for e in self.record.events(today, tick, kinds=["plan", "note", "custom"]):
                if e["k"] == "plan":
                    self.planned[e["bot"]] = day
                elif e["k"] == "custom":
                    self.proposed = day
                elif e.get("kind") == "reflection":
                    self.reflected[e["bot"]] = day
                elif e.get("kind") == "story":
                    self.sung[e["bot"]] = day
            for e in self.record.events(0, tick, kinds=["custom"], limit=24):          # the customs proposed so far, whatever became of them: their turns of phrase
                if not e.get("law") and not e.get("drop") and e.get("text"):
                    self.moulds.add(e["text"])
            for e in self.record.events(max(0, tick - 3 * rules["day"]), tick, kinds=["say"], limit=400):
                self._heard(e["bot"], e.get("to") if e.get("to") != "all" else None, e["text"])
            for e in self.record.events(max(0, tick - rules["day"]), tick, kinds=["note"], limit=400):
                if e.get("kind") == "passing":
                    self._mused(e["bot"], e["text"])
        names = engine.names(state)
        for e in events:
            k = e["k"]
            if k == "greet":
                self._talk(state, rules, e)
            elif k == "joined" and e["bot"] in state["bots"]:       # a stranger was taken in: that stays with it, and with those who answered
                self.memory.add(tick, e["bot"], "event", f"I came to {self.town} as a stranger and asked at the assembly whether I might stay. They took me in: {e['yes']} were for it, {e['no']} against.", 0.9)
                for v in e.get("for", []) + e.get("against", []):
                    if v in state["bots"]:
                        self.memory.add(tick, v, "event", (f"I spoke for {e['name']}, who came as a stranger and lives with us now." if v in e.get("for", [])
                                                           else f"I was against taking in {e['name']}, who came as a stranger; the town took {botlib.pro(e)['him']} in all the same."), 0.4, e["bot"])
            elif k == "bitten" and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", "A wolf bit me in the night, when I was alone outdoors.", 0.8)
            elif k == "wolves" and e.get("what") == "turned" and e.get("bot") in state["bots"]:
                self.memory.add(tick, e["bot"], "event", "I kept watch at the tower, and the wolves turned back.", 0.7)
            elif k == "herded" and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", f"I herded {e['n']} wild sheep home to the town's pen.", 0.5)
            elif k == "assembly":
                self._assemble(state, rules, e)
            elif k in ("feast", "funeral"):
                self._gathered(state, rules, e)
            elif k == "dream" and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", f"What I longed for all my life has come true: {e['dream']}.", 0.9)
            elif k == "pair":
                for x, y in ((e["bot"], e["other"]), (e["other"], e["bot"])):
                    if x in state["bots"]:
                        self.memory.add(tick, x, "event", f"{names.get(y, 'Someone')} and I are a pair now.", 0.8)
            elif k == "choose" and e["bot"] == self.watched() and e["bot"] in state["bots"]:
                self._muse(state, rules, e["bot"])
            elif k == "custom" and e["bot"] in state["bots"] and e.get("text"):      # what became of its proposal stays with whoever made it
                told = minds.custom_told(e, mine=True)
                self.memory.add(tick, e["bot"], "event", told + ("" if told.endswith("”") else "."), 0.7)
            elif k == "discovered" and e["bot"] in state["bots"]:       # a place nobody knew of: its finder remembers it, and names it
                what = engine.place_rule(rules, e["kind"])["a"]
                where = f"to the {e['way']} of the town" if e.get("way") else "not far from the town"
                self.memory.add(tick, e["bot"], "event", f"From the crag I saw {what} {where}, which nobody knew of." if e.get("how") == "crag" else f"I found {what} {where}, where nobody had been before me.", 0.8)
                self._add("name", tick, bot=e["bot"], name=names[e["bot"]], mark=e["mark"], thing=e["kind"], what=what, where=where, sit=self._sit(state, rules, e["bot"]), taken=taken_names(state))
            elif k == "named" and e.get("mark") and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", f"I called the {PLACES.get(e['kind'], 'place')} I found “{e['name']}”.", 0.6)
            elif k == "named" and e.get("dog") and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", f"I called my dog “{e['name']}”.", 0.6)
            elif k == "dog" and e.get("what") == "stays" and e["bot"] in state["bots"]:      # the dog that came with the trader: whoever it took to remembers that, and names it
                self.memory.add(tick, e["bot"], "event", "A dog that came with the trader has taken to me, and stays.", 0.8)
                if not e.get("name"):
                    self._add("name", tick, bot=e["bot"], name=names[e["bot"]], dog=e["dog"], thing="dog", what="a dog", where="", sit=self._sit(state, rules, e["bot"]))
            elif k == "titled" and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", f"The town calls me {e['title']} now.", 0.8)
            elif k == "vision" and e["bot"] in state["bots"]:      # a dream that was sent: remembered on waking
                self.memory.add(tick, e["bot"], "event", f"I had a dream: “{e['text']}”", 0.8)
            elif k == "sighted" and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", "From the crag I saw a pack of wolves in the hills: they will come at nightfall.", 0.9)
            elif k == "elected":   # an office was filled: whoever was chosen remembers it, and so does whoever stood against it
                if e["bot"] in state["bots"]:
                    self.memory.add(tick, e["bot"], "event", f"The town chose me as its {e['name']}: {e['yes']} were for me, {e['no']} for {names.get(e['other'], 'the other')}.", 0.9)
                if e["other"] in state["bots"]:
                    self.memory.add(tick, e["other"], "event", f"I stood to be the town's {e['name']}, and the town chose {names.get(e['bot'], 'someone else')}.", 0.6, e["bot"])
            elif k == "work" and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", f"I laid the last stone of {e['a']}: it stands." if e["done"] else f"I finished a stage of {e['a']}: {e['level']} of {e['of']}.", 0.8 if e["done"] else 0.5)
            elif k == "ill" and e["bot"] in state["bots"]:          # hard times (7.2): what stays with whoever lived through them
                self.memory.add(tick, e["bot"], "event", f"I fell ill with a fever{', caught from ' + names[e['from']] if e.get('from') in names else ' after a cold night' if e['why'] == 'cold' else ''}.", 0.7, e.get("from"))
            elif k == "recovered" and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", "The fever has passed." + (f" {_names(names, e['by'])} sat with me." if e.get("by") else ""), 0.6)
                for b in e.get("by") or ():
                    if b in state["bots"]:
                        self.memory.add(tick, b, "event", f"I sat with {names[e['bot']]} through a fever, and it has passed.", 0.6, e["bot"])
            elif k == "wed":
                for x, y in ((e["bot"], e["other"]), (e["other"], e["bot"])):
                    if x in state["bots"]:
                        self.memory.add(tick, x, "event", f"{names.get(y, 'Someone')} and I were wed before the whole town, round the fire." if e.get("name") else f"{names.get(y, 'Someone')} and I share a roof now.", 0.9, y)
            elif k == "of_age" and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", f"I came of age and took up the trade of a {e['name']}.", 0.8)
            elif k == "taught" and e["other"] in state["bots"] and e.get("level"):
                self.memory.add(tick, e["other"], "event", f"{names.get(e['bot'], 'Someone')} showed me how the work is done, and I am {e['level']} at it now.", 0.6, e["bot"])
            elif k == "omen" or (k == "calamity" and e["kind"] != "fire"):
                text = rules["calamities"]["kinds"][e["kind"]]["omen"] if k == "omen" else {"flood": "The water came over its banks.", "drought": "No rain fell, day after day.", "blizzard": "A blizzard came: it snowed without a break."}[e["kind"]]
                for bid in sorted(state["bots"]):
                    if botlib.stage(state["bots"][bid], tick, rules) != "child" or k == "calamity":
                        self.memory.add(tick, bid, "event", text, 0.6 if k == "calamity" else 0.4)
            elif k in ("burnt", "doused"):
                whose = _names(names, e.get("owners") or []) or "a shelter"
                for bid in set(e.get("by") or ()) | set(e.get("owners") or ()) | set(e.get("lived") or ()):
                    if bid in state["bots"]:
                        mine = bid in (e.get("owners") or ()) or bid in (e.get("lived") or ())
                        self.memory.add(tick, bid, "event", (("My house" if mine else f"The house of {whose}" if e.get("owners") else "A shelter") + (" burnt down in the night." if k == "burnt" else " caught fire in the night, and we put it out.")), 0.9 if mine else 0.6)
            elif k == "deed":      # something was done to the town from outside it: whoever saw it does not forget that
                for bid in e.get("saw", []):
                    if bid in state["bots"]:
                        self.memory.add(tick, bid, "event", f"I saw it myself: {minds.happened(e)}.", 0.8)
            elif k in ("wish", "granted", "unanswered") and e["bot"] in state["bots"]:
                asker, whom = state["bots"][e["bot"]], engine.whoever(state)
                where = "at the shrine" if e.get("at") == "shrine" else "by the fire"
                self.memory.add(tick, e["bot"], "event", f"I asked {whom} for {e['what']}, aloud, {where}." if k == "wish" else
                                f"I asked {whom} for {e['what']}, and it came." if k == "granted" else f"I asked {whom} for {e['what']}, and nothing came.", 0.9 if k == "granted" else 0.7)
                if k != "unanswered" and botlib.stage(asker, tick, rules) != "child":
                    deed = next((d for d in events if d["k"] == "deed" and d.get("wish") == e["wish"]), None)      # (the deed that answered it; or it came by itself: who can tell?)
                    came = minds.happened(deed) if deed else {"rain": "rain is falling", "clear": "the sky has cleared"}.get(e["kind"], "it is there")
                    waits = f" {names[e['bot']]} has asked {whom} for {e['what']}, and waits for an answer."      # (it is asking now: told that it has asked, a Tiiny wrote “I asked before. Show me now.”)
                    self._add("wish" if k == "wish" else "thanks", tick, bot=e["bot"], name=names[e["bot"]], sit=self._sit(state, rules, e["bot"]).replace(waits, ""), what=e["what"], came=came,
                              where="to the shrine" if e.get("at") == "shrine" else "to the fire", someone=whom, named=bool(engine.watcher_name(state)),
                              how=voice_how(asker, botlib.stage(asker, tick, rules), self.takes.get(e["bot"], 0)))
            elif k == "visited" and e["bot"] in state["bots"] and e["kind"] in ("spring", "greattree", "crag"):
                self.memory.add(tick, e["bot"], "event", {"spring": "I bathed in the hot spring.", "greattree": "I sat a while under the giant tree.", "crag": "I looked out over the land from the crag."}[e["kind"]], 0.35)
            elif k == "visited" and e["bot"] in state["bots"] and e["kind"] in places.KINDS:       # (more places, engine 32)
                done = next((d for d in events if d["k"] == "done" and d.get("bot") == e["bot"] and d.get("what") == "outing"), {})
                mine = {"ruins": "I looked round the old ruins.", "cave": "I went into the cave with a torch.", "pond": "I sat by the lily pond" + (f" with {', '.join(names.get(o, 'someone') for o in done['with'])}." if done.get("with") else ".")}
                self.memory.add(tick, e["bot"], "event", mine.get(e["kind"]) or ("I swam in the pool under the waterfall." if done.get("swam") else "I sat by the waterfall and listened to the water."), 0.35)
            elif k == "relic" and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", f"In the cave I found {e['what']}. Who made them, and when?" if e["kind"] == "cave" else f"In the old ruins I found {e['what']}. Who left it there?", 0.8)
            elif k == "built":
                self.memory.add(tick, e["bot"], "event", f"I finished the {e['kind'].replace('_', ' ')}.", 0.5)
                self.planned.pop(e["bot"], None)           # that is done: what next?
                self.after[e["bot"]] = f"the {e['kind'].replace('_', ' ')}"
                if e["kind"] != "field" and e["bot"] in state["bots"]:
                    count = sum(1 for b in state["buildings"].values() if b["kind"] == e["kind"] and b["done"])
                    what = f"the town's first {e['kind'].replace('_', ' ')}" if count == 1 else f"a new {e['kind'].replace('_', ' ')} for the town"
                    if e["kind"] == "house":       # (a house is its builder's own; a bridge leads somewhere)
                        what = f"a house of {botlib.pro(state['bots'][e['bot']])['his']} own"
                    elif e["kind"] == "bridge":
                        what = "a bridge across the water, to land nobody had set foot on" if e.get("to") == "island" else "a bridge across the water, which saves everyone a long way round"
                    self._add("name", tick, bot=e["bot"], name=names[e["bot"]], building=e["building"], thing=e["kind"], what=what, sit=self._sit(state, rules, e["bot"]), taken=taken_names(state))
            elif k == "site" or (k == "wall" and e.get("what") == "planned"):
                what = "wall round the whole town, with gates and towers" if k == "wall" else e["kind"].replace("_", " ")
                if k == "site" and e["kind"] == "bridge":
                    what = "bridge across the water, to land nobody has set foot on" if e.get("to") == "island" else "bridge across the water, to save everyone a long way round"
                elif k == "site" and e["kind"] == "house" and e["bot"] in state["bots"]:
                    what = f"house of {botlib.pro(state['bots'][e['bot']])['his']} own"
                self.memory.add(tick, e["bot"], "event", f"I marked out the place for a {what}.", 0.6 if k == "wall" else 0.5)
                if e["bot"] in state["bots"]:
                    founder = state["bots"][e["bot"]]
                    self._add("found", tick, bot=e["bot"], name=names[e["bot"]], what=f"a {what}", sit=self._sit(state, rules, e["bot"]),
                              how=voice_how(founder, botlib.stage(founder, tick, rules), self.takes.get(e["bot"], 0)))
            elif k == "wall" and e.get("closed") and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", "I set the last stone of the town's wall: it is closed now.", 0.8)
            elif k == "raised" and e["bot"] in state["bots"]:
                self.memory.add(tick, e["bot"], "event", "I finished raising a house by a step.", 0.5)
            elif k == "day" and e["day"] > 0 and self.chronicled != e["day"] - 1:
                self.chronicled = e["day"] - 1
                facts = self._day_facts(state, rules, e["day"] - 1, names)
                if facts:
                    season = rules["seasons"][((e["day"] - 1) // rules["season_days"] + rules.get("first_season", 0)) % len(rules["seasons"])]
                    self._add("chronicle", tick, day=e["day"] - 1, town=state["name"], season=season, facts=facts)
            elif k == "ambition" and e["bot"] in state["bots"] and e.get("what") in ("chosen", "fulfilled"):      # (lives of their own) what someone has set its heart on; and the day it stands
                who = state["bots"][e["bot"]]
                if e["what"] == "chosen":
                    self.memory.add(tick, e["bot"], "event", f"I have set my heart on this: to {e['text']}.", 0.8)
                    self._add("ambition", tick, bot=e["bot"], name=who["name"], text=e["text"], sit=self._sit(state, rules, e["bot"]))
                else:
                    self.memory.add(tick, e["bot"], "event", f"I did what I had set my heart on: to {e['text']}.", 0.9)
                    if e.get("name"):            # a work stands: its maker says something to those who come to look
                        self._add("fulfilled", tick, bot=e["bot"], name=who["name"], work=e["name"], sit=self._sit(state, rules, e["bot"]),
                                  how=voice_how(who, botlib.stage(who, tick, rules), self.takes.get(e["bot"], 0)))
            elif k == "tale":                    # (something happens every day) what stays with whoever was in it, and what is said
                self._incident(state, rules, e, names)
            elif k == "joined" and e.get("family"):      # a family of travellers was taken in with whoever asked for it
                for f in e["family"]:
                    if f in state["bots"]:
                        self.memory.add(tick, f, "event", f"We came to {self.town} as a family of travellers, and the town took us in.", 0.9)
            elif k == "founded":                 # the founders have chosen where the town is to stand: the one who likes company best says so
                speaker = max(sorted(state["bots"].values(), key=lambda b: int(b["id"][1:])), key=lambda b: b["traits"]["sociable"])
                for b in state["bots"].values():
                    self.memory.add(tick, b["id"], "event", f"We came into this land from {e['from']} and founded our town {e['why']}.", 0.9)
                self._add("founding", tick, bot=speaker["id"], name=speaker["name"], sit=self._sit(state, rules, speaker["id"]), side=e["from"], why=e["why"],
                          how=voice_how(speaker, botlib.stage(speaker, tick, rules), self.takes.get(speaker["id"], 0)))
            elif k == "born":
                a, b = (e["parents"] + ["", ""])[:2]
                for p, o in ((a, b), (b, a)):
                    if p in state["bots"]:
                        self.memory.add(tick, p, "event", f"My child {e['name']} was born, with {names.get(o, 'someone')}.", 0.9, e["bot"])
                self.memory.add(tick, e["bot"], "event", f"I was born, the child of {names.get(a, 'someone')} and {names.get(b, 'someone')}.", 0.9)
            elif k == "died":
                for o in state["bots"].values():
                    if o["bonds"].get(e["bot"], {}).get("k", 0) > 0.2:
                        self.memory.add(tick, o["id"], "event", f"{e['name']} died of {e['why']}.", 0.8, e["bot"])
            elif k == "declined":
                self.memory.add(tick, e["bot"], "event", f"I asked {names.get(e['by'], 'someone')} to raise a child with me, and was turned down.", 0.6, e["by"])
                self.memory.add(tick, e["by"], "event", f"{names.get(e['bot'], 'someone')} asked me to raise a child, and I said no.", 0.5, e["bot"])
            elif k == "custom" and e.get("kept"):
                self.memory.add(tick, e["bot"], "event", minds.custom_told(e, mine=True).replace("“", "").replace("”", "") if not e.get("drop") else minds.custom_told(e, mine=True) + ".", 0.7)
            elif k == "bond" and (e.get("quarrel") or e.get("made_up")):
                for me, other in ((e["bot"], e["other"]), (e["other"], e["bot"])):
                    if me in state["bots"]:
                        self.memory.add(tick, me, "event", f"I {'quarrelled' if e.get('quarrel') else 'made up'} with {names.get(other, 'someone')}." + (f" {e['why']}" if e.get("why") else ""), 0.8, other)
        rule = engine.culture(state, rules)
        if rule:
            year = engine.year_due(state, rules)
            if year is not None and self.named_year != year:      # a year has ended: the chronicler names it (where it can't, the minds give it a plain name half a day on)
                self.named_year = year
                self._add("year", tick, n=year, town=state["name"], facts=self._year_facts(state, rules, year, names))
            if day > 0 and day % rules["season_days"] == 0 and now["minute"] >= rule["paint"]["at"] and self.painted_on != day and getattr(self.sched, "paints", "") is not None:
                self.painted_on = day                  # the morning after a season has ended (once the Tiiny has been looked at): one of them paints the town, where it can
                if self.paints(seasons=True) and not self.record.events(today, tick, kinds=["painted"], limit=1):
                    ended = rules["seasons"][((day - 1) // rules["season_days"] + rules.get("first_season", 0)) % len(rules["seasons"])]
                    self._paint(state, rules, f"the end of the {ended}")
        follow = self.watched()                    # whoever is being followed and has been at one thing for long (a field takes hours): a thought now and then all the same
        if follow in state["bots"] and not (state["bots"][follow]["task"] and state["bots"][follow]["task"]["kind"] == "rest"):
            self._muse(state, rules, follow, busy=True)
        asked = 0
        for bid in sorted(state["bots"]):          # everyone is introduced once, in a sentence; a few at a time
            bot = state["bots"][bid]
            if bid not in self.told and not bot.get("bio") and asked < 2:
                asked += 1
                self.told.add(bid)
                who, age = self._portrait(state, rules, bot)
                self._add("bio", tick, bot=bid, name=bot["name"], about=who, age=age)
        asleep = lambda b: bool(b["task"]) and b["task"]["kind"] == "rest"
        if now["minute"] >= self.PLAN_FROM:
            for bid in sorted(state["bots"]):
                if self.planned.get(bid) != day and not asleep(state["bots"][bid]):
                    self.planned[bid] = day
                    self._add("plan", tick, bot=bid, name=names[bid], sit=self._sit(state, rules, bid), old=state["bots"][bid]["goal"],
                              after=self.after.pop(bid, ""), menu=self._menu(state, rules, bid),
                              others=[o["goal"] for k, o in sorted(state["bots"].items()) if k != bid and o.get("goal")])
        if tick % 60 == 0 and engine.since(rules, "dog", tick):       # a dog still without a name an hour after it stayed: its owner is asked once more
            for q in engine._beasts(state, "dog"):
                if q.get("owner") in state["bots"] and not q.get("name") and 60 <= tick - q.get("since", 0) <= 600 and not any(j.get("dog") for _, _, j in self.jobs):
                    self._add("name", tick, bot=q["owner"], name=names[q["owner"]], dog=q["id"], thing="dog", what="a dog", where="", sit=self._sit(state, rules, q["owner"]))
        if self.TALE_AT <= now["minute"] < self.REFLECT_AT and tick % 10 == 0:
            self._tale(state, rules)
        if now["minute"] >= self.REFLECT_AT:
            for i, bid in enumerate(sorted(state["bots"])):
                if self.reflected.get(bid) != day:
                    self.reflected[bid] = day
                    bot = state["bots"][bid]
                    doings = minds.lately(self.record.events(today, tick, kinds=minds.LATELY, bot=bid, limit=60), state, bid, most=8)
                    met = collections.Counter(o for o, t in (bot.get("met") or {}).items() if t >= today and o in state["bots"])      # whoever it dealt with today
                    for o in (bot.get("sore") or {}):
                        if o in state["bots"]:
                            met[o] += 2
                    who = [names[o] for o, _ in met.most_common(1)]
                    self._add("reflect", tick, bot=bid, name=names[bid], sit=self._sit(state, rules, bid), doings=doings or "did nothing much", today=today,
                              angle=ANGLES[(day + i) % len(ANGLES)].format(name=names[bid]), who=who, ids={names[o]: o for o in state["bots"]},
                              plan=bot.get("goal", ""))
        if now["minute"] >= self.SAGA_AT:          # every third day, the chronicler tells each one's life so far; not all on one day
            for i, bid in enumerate(sorted(state["bots"])):
                if (day + i) % 3 == 0 and day > 0 and self.sung.get(bid) != day:
                    self.sung[bid] = day
                    facts = self._life_facts(state, rules, bid, names)
                    if len(facts) >= 3:
                        self._add("saga", tick, bot=bid, name=names[bid], facts=facts)

    def _assemble(self, state, rules, e):
        """The assembly has opened. One of those who came proposes a custom aloud, everyone there votes, and a few say
        loudly what they make of it. (A town over its budget stands together all the same, without a proposal.)"""
        tick, meet = state["tick"], state.get("assembly")
        stage = lambda bot: botlib.stage(bot, tick, rules)
        there = [state["bots"][k] for k in e.get("there", []) if k in state["bots"] and stage(state["bots"][k]) != "child"]
        if not meet or len(there) < 2 or self.sched.over_budget():
            return
        who = self.rng.choice(there)
        how = lambda bot: voice_how(bot, stage(bot), self.takes.get(bot["id"], 0))
        self.assembling = meet["t"]
        shown = [{"by": s["by"], "by_name": state["bots"][s["by"]]["name"], "child": s["name"], "sit": self._sit(state, rules, s["by"]), "how": how(state["bots"][s["by"]]),
                  "kid": {"she": "daughter", "he": "son"}.get(state["bots"][s["child"]].get("sex"), "child"), "kid_his": botlib.pro(state["bots"][s["child"]])["his"]}
                 for s in e.get("shown") or [] if s["by"] in state["bots"] and s["child"] in state["bots"]]
        asks = (state.get("guests") or {}).get((e.get("stranger") or {}).get("bot"))
        if asks:                   # a stranger asks whether to stay: that is the evening's matter. Its own words, everyone's answer, and what a few call out
            voters = [{"id": b["id"], "name": b["name"], "sit": minds.situation(state, rules, b["id"]), "rel": "a stranger", "how": how(b), "card": card(b, stage(b)),
                       "keen": 0.6 * b["traits"]["sociable"] + 0.4 * b["traits"]["stubborn"]} for b in there]
            self._add("assembly", tick, key=meet["t"], bot=asks["id"], name=asks["name"], sit="", customs=[], how=how(asks), shown=shown, voters=voters, yours=bool(asks.get("yours")),
                      led=engine.led(state) if any(b["id"] == engine.led(state) for b in there) else "",
                      stranger={"past": e["stranger"].get("past", ""), "room": minds.room_for(state, rules, asks),
                                "scene": card(asks, stage(asks)) + " " + minds.when(state, rules) + " " + minds.town_facts(state, rules)})
            return
        rift = e.get("dispute") if e.get("dispute") and all(x in state["bots"] for x in (e["dispute"]["a"], e["dispute"]["b"])) else None
        if rift:                   # two are called to have it out before everyone: that is the evening's matter, and no custom is proposed
            A, B = state["bots"][rift["a"]], state["bots"][rift["b"]]
            self._add("assembly", tick, key=meet["t"], bot=A["id"], name=A["name"], sit=self._sit(state, rules, A["id"]), customs=[], how=how(A), voters=[], shown=shown,
                      dispute={"a": A["id"], "b": B["id"], "A": A["name"], "B": B["name"], "why": rift["why"], "ends": rift["ends"], "cards": [card(A, stage(A)), card(B, stage(B))],
                               "how": {A["id"]: how(A), B["id"]: how(B)}, "a_he": botlib.pro(A)["he"], "b_he": botlib.pro(B)["he"]})
            return
        office = engine.election_due(state, rules)
        if office:                 # an office to fill: that is the evening's matter. Each of the two says why, and everyone who stands there is for one of them
            a, b = (state["bots"][x] for x in engine.candidates(state, rules, office))
            kind = rules["offices"]["kinds"][office]
            one = lambda c, o: {"id": c["id"], "name": c["name"], "sit": self._sit(state, rules, c["id"]), "how": how(c), "for": minds.stands_for(state, rules, office, c["id"]), "other": o["name"]}
            self._add("assembly", tick, key=meet["t"], bot=a["id"], name=a["name"], sit="", customs=[], how=how(a), shown=shown,
                      election={"office": office, "name": kind["name"], "does": kind["does"], "task": kind.get("task") or kind["does"], "a": one(a, b), "b": one(b, a)},
                      voters=[{"id": v["id"], "name": v["name"], "sit": minds.situation(state, rules, v["id"]), "rel": {a["id"]: engine.knows(v, a["id"]), b["id"]: engine.knows(v, b["id"])}}
                              for v in there if v["id"] not in (a["id"], b["id"])])
            return
        who = engine.keen(state, rules, there, engine.offers(state, rules, who["id"]), self.rng.choice) or who       # (an evening's own matter, a great work or a name for whoever watches: put before the town by one who is for it)
        mine = next((b for b in there if b["id"] == engine.led(state)), None)      # whoever watches the town leads one of those who stand there: that one's vote is theirs, and they may propose a custom in their own words
        self._add("assembly", tick, key=meet["t"], bot=who["id"], name=who["name"], sit=self._sit(state, rules, who["id"]), customs=list(state["customs"]), how=how(who), shown=shown,
                  led=mine["id"] if mine else "", led_name=mine["name"] if mine else "", led_how=how(mine) if mine else None,
                  offers=engine.offers(state, rules, who["id"]), asked=minds.situation(state, rules, who["id"]), bold=minds.boldness(who),      # (customs that count: the world's offer for tonight)
                  voters=[{"id": b["id"], "name": b["name"], "sit": minds.situation(state, rules, b["id"]), "rel": engine.knows(b, who["id"]), "how": how(b),
                           "card": card(b, stage(b)), "keen": 0.6 * b["traits"]["sociable"] + 0.4 * b["traits"]["stubborn"] + (0.5 if engine.sore(b, who["id"]) else 0.0)}
                          for b in there if b is not who])

    def _day_facts(self, state, rules, day, names) -> list:
        """What happened on a day, as plain sentences for the chronicler."""
        n = lambda bid: names.get(bid, "someone")
        kind = lambda e: e["kind"].replace("_", " ")
        facts, talks, gifts, walled = [], 0, 0, (0, 0, 0)
        start = day * rules["day"]
        skies = collections.Counter(engine.weather(state, rules, t)["sky"] for t in range(start, start + rules["day"], engine.BLOCK))
        for sky, text in (("storm", "A storm passed over the town."), ("snow", "Snow fell."), ("rain", "It rained."), ("fog", "The morning was foggy.")):
            if skies.get(sky, 0) >= (1 if sky in ("storm", "fog") else 2):
                facts.append(text if skies[sky] < 5 or sky in ("storm", "fog") else text.replace(".", " for most of the day."))
        for e in self.record.events(start, start + rules["day"] - 1, kinds=["site", "built", "named", "born", "died", "custom", "abandoned", "meet", "storm", "bond", "dispersed", "made", "gave", "skilled", "age",
                                                                              "raised", "moved", "wall", "paved", "dream", "pair", "catch", "feast", "funeral",
                                                                              "wolves", "bitten", "raid", "taken", "guest", "trade", "joined", "turned", "lambs", "herded", "discovered", "sighted", "titled", "dog",
                                                                              "deed", "wish", "granted", "unanswered", "elected", "work",
                                                                              "ill", "recovered", "omen", "calamity", "over", "burnt", "doused", "wed", "of_age", "founders", "hard", "tale", "relic"], limit=900):
            k = e["k"]
            if k == "meet":
                talks, gifts = talks + 1, gifts + bool(e.get("gift"))
            elif k == "tale":            # (something happens every day) an incident, as the chronicle tells it
                text = engine.tales.fact(e, n)
                if text:
                    facts.append(text)
            elif k == "relic":           # (more places, engine 32) what was found in the old ruins, or in the cave
                facts.append(f"{n(e['bot'])} went into the cave with a torch and found {e['what']}." if e["kind"] == "cave" else f"{n(e['bot'])} found {e['what']} in the old ruins.")
            elif k == "elected":
                facts.append(f"The town chose {n(e['bot'])} as its {e['name']}, {e['yes']} to {e['no']} over {n(e['other'])}.")
            elif k == "ill":
                facts.append(f"{n(e['bot'])} fell ill with a fever" + (f", caught from {n(e['from'])}." if e.get("from") else "."))
            elif k == "recovered":
                facts.append(f"{n(e['bot'])}'s fever passed after {e['days']} days" + (f"; {', '.join(n(b) for b in e['by'])} had sat with {botlib.pro(state['bots'].get(e['bot']) or {})['him']}" if e.get("by") else "")
                             + (", and a remedy helped." if e.get("remedy") else "."))
            elif k == "omen":
                facts.append(f"An omen: {e['text'][:1].lower() + e['text'][1:]}")
            elif k == "calamity" and e["kind"] != "fire":
                facts.append({"flood": f"The water came over its banks" + (f": {e['fields']} fields were lost" if e.get("fields") else "") + (f", {e['paved']} stretches of paved way washed out" if e.get("paved") else "")
                              + (f", and {e['bridges']} bridges need mending." if e.get("bridges") else "."),
                              "drought": "A drought began: no rain falls.", "blizzard": "A blizzard came down on the town."}[e["kind"]])
            elif k == "over" and e["kind"] != "fire":
                facts.append({"flood": "The water went back.", "drought": "The drought ended" + (": the rain came at last." if e.get("by") else "."), "blizzard": "The blizzard passed."}[e["kind"]])
            elif k in ("burnt", "doused"):
                whose = (n(e["owners"][0]) + "'s house") if e.get("owners") else "a shelter"
                facts.append(f"In the night {whose} caught fire" + (", and burnt to the ground." if k == "burnt" else f"; {', '.join(n(b) for b in e['by'])} put it out." if e.get("by") else "; the rain put it out."))
            elif k == "wed":
                facts.append(f"{n(e['bot'])} and {n(e['other'])} were wed before the whole town." if e.get("name") else f"{n(e['bot'])} and {n(e['other'])} share a roof now.")
            elif k == "of_age":
                facts.append(f"{n(e['bot'])} came of age and took up the trade of a {e['name']}.")
            elif k == "founders":
                facts.append(f"{e['name']}, the last of those who founded the town, died. None of them is left.")
            elif k == "hard" and (e["kind"] and not e.get("was") or not e["kind"]):
                facts.append("From this day on, times are hard: fevers come, and calamities." if e["kind"] else "From this day on the town is spared hard times.")
            elif k == "work":
                facts.append(f"{e['a'][:1].upper() + e['a'][1:]} stands, finished: {n(e['bot'])} laid the last stone. {e.get('does', '').replace('Once it stands, ', 'From now on ')}".strip() if e["done"]
                             else f"Stage {e['level']} of {e['of']} of {e['a'].partition(' ')[2]} was finished.")
            elif k == "deed":
                text = minds.happened(e)
                facts.append(text[:1].upper() + text[1:] + ". Nobody in the town knows how.")
            elif k == "wish":
                facts.append(f"{n(e['bot'])} asked whoever watches over the town for {e['what']}, aloud, {'at the shrine' if e.get('at') == 'shrine' else 'by the fire'}.")
            elif k in ("granted", "unanswered"):
                facts.append(f"{n(e['bot'])} had asked for {e['what']}, and " + ("it came." if k == "granted" else "nothing came."))
            elif k == "wolves":
                if e.get("what") == "came":
                    facts.append(f"In the night {e['n']} wolves came out of the dark.")
                elif e.get("what") == "turned":
                    facts.append(f"{n(e['bot'])} kept watch at the tower, and the wolves turned back.")
            elif k == "bitten":
                facts.append(f"A wolf bit {n(e['bot'])}, who was alone outdoors.")
            elif k == "raid":
                facts.append(f"Wolves broke into the store and took {e['food']} food.")
            elif k == "taken":
                facts.append("The wolves took a sheep " + ("out of the pen." if e.get("pen") else "from the wild flock."))
            elif k == "guest" and e.get("what") == "came":
                facts.append(f"{e['name']}, the trader, came to the town" + (" again." if e.get("again") else ".") if e["kind"] == "trader" else f"A stranger, {e['name']}, came to the town to ask whether {botlib.pro(e)['he']} might stay.")
            elif k == "trade":
                (took, tn), (gave, gn) = next(iter(e["took"].items())), next(iter(e["gave"].items()))
                facts.append(f"The trader took {tn} {took} from the store and left {gn} {gave} for it.")
            elif k == "joined":
                facts.append(f"The assembly took in {e['name']}, who had come as a stranger" + (f" with {botlib.pro(e)['his']} family" if e.get("family") else "") + f": {e['yes']} for it, {e['no']} against. "
                             + ("They live in the town now." if e.get("family") else f"{botlib.pro(e)['He']} lives in the town now."))
            elif k == "turned":
                facts.append(f"The stranger {e['name']} walked on: " + ("nobody had given an answer." if e.get("unasked") else f"the assembly said no ({e['yes']} for, {e['no']} against)."))
            elif k == "lambs":
                facts.append("A lamb was born in the pen." if e["n"] == 1 else f"{e['n']} lambs were born in the pen.")
            elif k == "herded":
                facts.append(f"{n(e['bot'])} herded {e['n']} wild sheep home to the pen.")
            elif k == "dream":
                facts.append(f"What {n(e['bot'])} had longed for all {botlib.pro(state['bots'].get(e['bot']) or state['gone'].get(e['bot']) or {})['his']} life came true: {e['dream']} ({e.get('how', '')}).")
            elif k == "pair":
                facts.append(f"{n(e['bot'])} and {n(e['other'])} are a pair now.")
            elif k == "catch":
                facts.append(f"{n(e['bot'])} caught the biggest fish anyone in the town has seen: {e['size']} cm.")
            elif k == "feast":
                made_up = [f"{n(a)} and {n(b)}" for a, b in e.get("peace") or []]
                facts.append(f"The town kept {e['name']}: {len(e['there'])} came together, ate {e.get('ate', 0)} food from the store and sang." + (f" {minds._list(made_up)} let what stood between them be good again." if made_up else ""))
            elif k == "funeral":
                facts.append(f"{minds._list(e.get('names') or ['Someone'])} {'were' if len(e.get('names') or []) > 1 else 'was'} laid to rest in the graveyard; {len(e['there'])} stood at the grave.")
            elif k == "dispersed" and e.get("dispute"):
                d = e["dispute"]
                facts.append(f"At the assembly {n(d['a'])} and {n(d['b'])} were called to have it out before everyone" + (", and made it up." if d["ends"] == "settled" else "; they did not agree, but said it to each other's face."))
            elif k == "wall":
                if e.get("what") == "planned":
                    facts.append(f"{n(e['bot'])} marked out a wall round the town: {e['parts']} parts, with {e['gates']} gates and {e['towers']} towers.")
                elif e.get("closed"):
                    facts.append(f"The town's wall is closed: {n(e['bot'])} set the last stone. No storm undoes what is built behind it now.")
                else:
                    walled = (walled[0] + 1, e["done"], e["of"])
            elif k == "raised":
                level = ((rules.get("houses") or {}).get("levels") or [{}] * 4)[min(e["level"], 3) - 1].get("name", "a finer house")
                facts.append(f"The house of {minds._list([n(o) for o in e.get('owners') or [e['bot']]])} was raised by a step: it is {level} now.")
            elif k == "moved":
                facts.append(f"{n(e['bot'])} moved into a house that stood empty.")
            elif k == "paved" and e["all"] - e["n"] < 1:
                facts.append(f"{n(e['bot'])} laid the first stones on the town's most trodden trail.")
            elif k == "age":
                facts.append(f"The {(rules.get('ages') or [{}] * 9)[max(0, e['age'] - 1)].get('name', 'town')} has grown into a {e['name']}: {e.get('people', 0)} live there now.")
            elif k == "made" and e.get("first"):
                facts.append(f"{n(e['bot'])} made the town's first {minds.made(e['what'] + (':' + e['tier'] if e.get('tier') else '')).split(' ', 1)[-1]}.")
            elif k == "gave":
                facts.append(f"{n(e['bot'])} made a {e['what']} for {n(e['to'])}, and brought it over.")
            elif k == "skilled" and e.get("level") in ("skilled", "master"):
                trade = rules.get("skills", {}).get("trades", {}).get(e["work"], e["work"])
                facts.append(f"{n(e['bot'])} is a {'master' if e['level'] == 'master' else 'skilled'} {trade} now.")
            elif k == "dispersed" and e.get("opened") and not e.get("kind"):
                away = [n(b) for b in e.get("away", [])]
                facts.append(f"The town held its assembly: {len(e['there'])} came" + (f", and {minds._list(away[:4])} stayed away." if away else ", everyone who has a say."))
            elif k == "site":
                facts.append(f"{n(e['bot'])} marked out the place for " + ("a bridge across the water." if e["kind"] == "bridge" else "a house of " + botlib.pro(state["bots"].get(e["bot"]) or {})["his"] + " own." if e["kind"] == "house"
                                                                             else f"a {kind(e)}."))
            elif k == "built" and e["kind"] == "bridge":
                facts.append(f"The bridge was finished: {'the land beyond the water can be reached now' if e.get('to') == 'island' else 'the long way round the water is cut short'}. {n(e['bot'])} laid the last plank.")
            elif k == "built" and e["kind"] == "house":
                facts.append(f"{minds._list([n(o) for o in e.get('owners') or [e['bot']]])} {'have' if len(e.get('owners') or []) > 1 else 'has'} a house of {'their' if len(e.get('owners') or []) > 1 else botlib.pro(state['bots'].get(e['bot']) or {})['his']} own now.")
            elif k == "built":
                facts.append(f"{n(e['bot'])} finished the {kind(e)}.")
            elif k == "named":
                facts.append(f"{n(e['bot'])} called the {PLACES.get(e['kind']) if e.get('mark') else kind(e)} “{e['name']}”.")
            elif k == "titled":
                facts.append(f"{n(e['bot'])} is called {e['title']} now: {e['why']}.")
            elif k == "dog" and e.get("what") == "stays":
                facts.append(f"A dog that came with the trader took to {n(e['bot'])}, and stayed.")
            elif k == "discovered":
                where = f"to the {e['way']} of the town" if e.get("way") else "not far from the town"
                facts.append(f"{n(e['bot'])} {'saw from the crag' if e.get('how') == 'crag' else 'found'} {engine.place_rule(rules, e['kind'])['a']} {where}, which nobody had known of.")
            elif k == "sighted":
                facts.append(f"From the crag {n(e['bot'])} saw a pack of wolves in the hills, hours before dark.")
            elif k == "born":
                facts.append(f"{e['name']} was born, the child of {' and '.join(n(p) for p in e['parents'])}.")
            elif k == "died":
                facts.append(f"{e['name']} died of {e['why']}.")
            elif k == "custom":
                facts.append(minds.custom_told(e, n(e["bot"])) + f" ({e['yes']} for, {e['no']} against)." +
                             (f" {e['does']}" if e.get("work") and e.get("kept") else f" From then on: {e['does']}" if e.get("law") and e.get("kept") and e.get("does") else ""))        # (a custom that counts: the chronicler knows what it changed)
            elif k == "abandoned":
                facts.append(f"The unfinished {kind(e)} was given up.")
            elif k == "storm":
                facts.append(f"The storm undid some of the work on the unfinished {kind(e)}.")
            elif k == "bond" and (e.get("quarrel") or e.get("made_up")):
                facts.append(f"{n(e['bot'])} and {n(e['other'])} {'quarrelled' if e.get('quarrel') else 'made up'}." + (f" ({e['why']})" if e.get("why") else ""))
        if walled[0]:
            facts.append(f"The town built on its wall: {walled[0]} more part{'s' if walled[0] > 1 else ''}, {walled[1]} of {walled[2]} stand.")
        if talks:
            facts.append(f"Neighbours talked with each other {talks} times" + (f", and {gifts} times someone gave food away" if gifts else "") + ".")
        return facts[-16:]

    def _life_facts(self, state, rules, bid, names) -> list:
        """A creature's life so far, as plain sentences for the chronicler: where it comes from, what it did and built, whom it is close to and at odds with."""
        from . import story
        bot, tick, day = state["bots"][bid], state["tick"], rules["day"]
        n = lambda o: names.get(o, "someone")
        kind = lambda e: PLACES.get(e.get("what")) if e.get("mark") else str(e.get("what", "")).replace("_", " ")
        when = lambda t: f"On day {t // day + 1}"
        w = botlib.pro(bot)
        grown = {"child": "still a child", "elder": "old now"}.get(botlib.stage(bot, tick, rules), "grown up")
        facts = [f"{botlib.called(bot)} was born in the town on day {max(0, bot['born']) // day + 1}, the child of {' and '.join(n(p) for p in bot['parents'])}, and is {grown}." if bot["parents"]
                 else f"{botlib.called(bot)} came to the town as a stranger on day {bot['came'] // day + 1} and was taken in; {w['he']} is {grown}. {engine.past_of(state, rules, bot)}".strip() if bot.get("came") is not None
                 else f"{botlib.called(bot)} is one of the founders of the town, and is {grown}."]
        life = story.life(self.record, bid, tick)
        for e in life["events"][::-1][-10:]:
            k = e["k"]
            text = {"site": f"{w['he']} marked out the place for a {kind(e)}", "built": f"{w['he']} finished the {kind(e)}", "named": f"{w['he']} called the {kind(e)} “{e.get('name')}”",
                    "discovered": f"{w['he']} found {(rules.get('marks') or {}).get('kinds', {}).get(e.get('what'), {}).get('a', 'a place')} out on the land",
                    "raised": f"{w['his']} house was raised by a step", "moved": f"{w['he']} moved into a house that stood empty", "heir": f"a house came down to {w['him']}",
                    "wall": f"{w['he']} " + ("set the last stone of the town's wall" if e.get("what") == "closed" else "marked out a wall round the town"),
                    "child": f"{w['his']} child {e.get('name')} was born, with {' and '.join(n(p) for p in e.get('with', []))}", "declined": f"{n(e.get('other'))} turned {w['him']} down when {w['he']} asked to raise a child",
                    "granted": f"{w['he']} asked whoever watches over the town for {e.get('what')}, and it came",
                    "said_no": f"{w['he']} turned {n(e.get('other'))} down", "custom": (f"the town {'gave up' if e.get('kept') else 'kept'} a custom {w['he']} wanted gone: “{e.get('was')}”" if e.get("drop") else
                               f"the town {'took up' if e.get('kept') else 'voted down'} the custom {w['he']} proposed: “{e.get('text')}”")}.get(k)
            if text:
                facts.append(f"{when(e['t'])} {text}.")
        d = life["deeds"]
        if d["talks"] or d["shifts"]:
            facts.append(f"So far {w['he']} has talked with neighbours {d['talks']} times, worked {d['shifts']} shifts on buildings and given food away {d['gifts']} times.")
        friends = [n(o) for o, b in sorted(bot["bonds"].items(), key=lambda kv: (-kv[1]["l"], kv[0])) if o in state["bots"] and b["l"] > 0.4][:2]
        if friends:
            facts.append(f"{w['His']} closest friends are {minds._list(friends)}.")
        for o, why in sorted((bot.get("sore") or {}).items()):
            if o in state["bots"]:
                facts.append(f"{w['He']} is sore at {n(o)}: {why[0]}.")
        for m in self.memory.recent(bid, tick, limit=3, kinds=["event"]):
            if "quarrelled" in m["text"] or "made up" in m["text"] or "died" in m["text"]:
                facts.append(m["text"].replace("I ", w["He"] + " ", 1))
        facts.append(f"{w['He']} longs {botlib.dream(bot)}.")
        return facts

    # -- a passing thought, for whoever is being followed ------------------------------------------------------------------
    def _muse(self, state, rules, bid, busy=False):
        """Someone is following this inhabitant, and it has just set out to do something (or, `busy`, has been at the
        same thing for a good while): what goes through its mind is worth a thought, if the last one is a while ago.
        (Not on its way to someone it has a view of or a grudge against: that is what the page shows then.)"""
        bot, tick = state["bots"][bid], state["tick"]
        every = max(8, int(self.MUSE_EVERY / max(0.05, self.pace()))) * (4 if busy else 1)
        if tick - self.mused.get(bid, -10 ** 9) < every or any(j["kind"] == "muse" for _, _, j in self.jobs):
            return
        task = bot["task"]
        if task and task["kind"] in ("talk", "give") and (engine.sore(bot, task["arg"]) or self.memory.recent(bid, tick, limit=1, kinds=["opinion"], about=task["arg"])):
            return
        self.mused[bid] = tick
        kind, facet = self._facet(state, rules, bot)
        self.facets[bid] = (self.facets.get(bid, []) + [kind])[-3:]
        # A light setting: who it is and the hour, and how it feels only when something presses. (With the whole situation of
        # a plan, 18 of 25 thoughts of a winter town were about the cold and the fire, and four began "The store has enough, but".)
        now, sky = engine.clock(state, rules), engine.weather(state, rules)
        h = now["hour"]
        part = "night" if h < 5 or h >= 22 else "early morning" if h < 8 else "morning" if h < 12 else "noon" if h < 14 else "afternoon" if h < 18 else "evening"
        air = {"rain": ", and it rains", "snow": ", and it snows", "fog": ", and foggy", "storm": ", and a storm is raging"}.get(sky["sky"], "")
        pressing = bot["hunger"] >= 55 or bot["energy"] <= 35 or bot["health"] < 70 or botlib.feeling(bot)      # (that it is fed and rested goes without saying: told so, it thought "I am full. I am not lonely.")
        sit = f"{card(bot, botlib.stage(bot, tick, rules))} It is {part} on a {now['season']} day{air}." + (f" {minds.body(bot)}" if pressing else "")      # ("it is morning": the hour, not the creature)
        self._add("muse", tick, bot=bid, name=bot["name"], byname=botlib.byname(bot), sit=sit, doing=minds.now(state, bid), facet=facet, plan=bot.get("goal", ""))

    def _facet(self, state, rules, bot) -> tuple:
        """What a passing thought turns on, chosen from what is really there (as a talk's subject is): asked bare, the
        model gives the same thought every time. Each is one concrete thing. Returns (kind, a sentence for the writer)."""
        bid, name, tick, day = bot["id"], bot["name"], state["tick"], rules["day"]
        names = {k: v["name"] for k, v in state["bots"].items()}
        sky = engine.weather(state, rules)
        x, y = bot["pos"]
        ground = engine._chars(rules).get(state["rows"][y][x], "meadow")
        near = sorted({{"berries": "berry bush", "tree": "tree", "boulder": "boulder", "fish": "fishing spot"}.get(n["kind"], n["kind"]) for key, n in state["nodes"].items()
                       if n["stock"] > 0 and abs(int(key.partition(",")[0]) - x) + abs(int(key.partition(",")[2]) - y) <= 2})
        by = next((b for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if abs(b["pos"][0] - x) + abs(b["pos"][1] - y) <= 2), None)
        place = {"meadow": "in the open meadow", "forest": "among the trees", "rock": "on bare rock", "water": "at the water's edge", "soil": "on bare earth"}.get(ground, "in the open")
        place += f", beside the {by['kind'].replace('_', ' ')}" + ("" if by["done"] else " that is being built") if by else f", near a {near[0]}" if near else ""
        w = botlib.pro(bot)
        out = [(3, "the place", f"{w['He']} is {place}. {w['He']} takes in what is around {w['him']}."),
               (2, "the work", f"{w['His']} mind is on what is in front of {w['him']}."),
               (1.5, "a longing", f"{w['He']} thinks of what {w['he']} longs for: {botlib.dream(bot)}.")]
        if bot.get("likes"):
            out.append((1.5, "a liking", f"{w['He']} loves {bot['likes']}, and thinks of that."))
        tools = sorted((bot.get("tools") or {}).items())
        if tools:                                  # what its hands have made its own
            kind, (tier, left) = tools[self.rng.next() % len(tools)]
            out.append((1.5, "its tool", f"{w['He']} has {'an' if tier[0] in 'aeiou' else 'a'} {tier} {kind} of {w['his']} own." + (" It is nearly worn out." if left <= 8 else "")))
        wear = sorted(bot.get("wear") or {})
        if wear:
            out.append((1.2, "its clothes", f"{w['He']} wears a {wear[self.rng.next() % len(wear)]}, and is glad of it."))
        wet = {"rain": f"Rain is falling on {w['him']}.", "snow": f"Snow is falling on {w['him']}.", "fog": f"Fog lies all around {w['him']}.", "storm": f"A storm is tearing at {w['him']}."}.get(sky["sky"])
        if wet or sky["cold"]:
            out.append((3, "the weather", (wet or "The air is bitterly cold.") + f" {w['He']} notices that."))
        if bot["hunger"] >= 55 or bot["energy"] <= 35 or bot["health"] < 70 or botlib.feeling(bot):
            out.append((3.5, "itself", f"{w['He']} notices how {w['he']} feels."))
        sore = next(((o, why[0]) for o, why in sorted((bot.get("sore") or {}).items()) if o in state["bots"]), None)
        if sore:
            out.append((4, "a grudge", f"{names[sore[0]]} comes to {w['his']} mind: {sore[1]}."))
        friend = next((o for o, b in sorted(bot["bonds"].items(), key=lambda kv: (-kv[1]["l"], kv[0])) if o in state["bots"] and b["l"] > 0.4), None)
        if friend:
            out.append((2, "a friend", f"{w['His']} friend {names[friend]} comes to {w['his']} mind."))
        view = next((m for m in self.memory.recent(bid, tick, limit=3, kinds=["opinion"]) if m["about"] in state["bots"] and m["about"] != (sore or [""])[0]), None)
        if view:
            out.append((2, "a neighbour", f"{names[view['about']]} comes to {w['his']} mind. What {w['he']} thinks of that one: {view['text']}"))
        kin = [k for k in state["bots"].values() if bid in (k.get("parents") or []) or k["id"] in (bot.get("parents") or [])]
        if kin:
            who = kin[self.rng.next() % len(kin)]
            out.append((2.5, "its family", f"{w['His']} {'child' if bid in (who.get('parents') or []) else 'mother' if botlib.sex_of(who) == 'she' else 'father'} {who['name']} comes to {w['his']} mind."))
        gone = [g for g in state["gone"].values() if tick - g["died"] < 2 * day and bot["bonds"].get(g["id"], {}).get("k", 0) > 0.2]
        if gone:
            out.append((4, "the dead", f"{gone[-1]['name']}, who has died, comes to {w['his']} mind."))
        site = next((b for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if not b["done"]), None)
        stores = engine._stores(state)
        town = ([f"The {site['kind'].replace('_', ' ')} is being built, and is not finished yet."] if site else []) \
            + ([f"The store holds {sum(s['goods'].get('food', 0) for s in stores)} food for {len(state['bots'])} inhabitants."] if stores else ["The town has no store yet."]) \
            + ([f"{w['He']} has no bed of {w['his']} own yet."] if not bot["home"] else []) + (lambda kept: [f"The town keeps a custom: “{kept[-1]}”"] if kept else [])([c["text"] for c in engine.kept_customs(state, rules)] + state["customs"])
        out.append((1.5, "the town", town[self.rng.next() % len(town)] + f" {w['He']} thinks of that."))
        last = self.memory.recent(bid, tick, limit=1, kinds=["talk"])
        if last and tick - last[0]["t"] < day // 2 and last[0]["text"]:
            out.append((2.5, "a talk", f"{w['His']} last talk is still with {w['him']}. {last[0]['text']}"))
        was = self.facets.get(bid, [])               # what its last thoughts turned on: asked the same thing in the same place, the model thinks the same thought
        weigh = [(w * (0.1 if k in was[-1:] else 0.35 if k in was else 1), k, text) for w, k, text in out]
        x = self.rng.random() * sum(w for w, _, _ in weigh)
        for w, k, text in weigh:
            x -= w
            if x <= 0:
                return k, text
        return weigh[-1][1:]

    def _mused(self, bid, text):
        have = self.musings.setdefault(bid, (collections.deque(maxlen=12), Phrases(keep=30, worn=1)))
        have[0].append(text)
        have[1].add(text)
        self.mused_by_all.add(text)
        self.musings_of_all.append(text)

    def _think_muse(self, j):
        bid, name = j["bot"], j["name"]
        # The model goes on thinking for as long as it may ("Cold water waits. I carry food. Store will keep. No rush. …", 32 tokens of
        # which the first sentence is the thought): it is told to stop at the first full stop, and the first sentence is what is kept.
        raw = self.sched.chat(self._system(), j["sit"] + MUSE.format(name=name, doing=j["doing"], facet=j["facet"], **self._pro(bid)), 34, purpose="muse", bot=bid, stop=["."])
        text = " ".join(str(raw or "").split("</think>")[-1].split())
        text = re.sub(r"^" + re.escape(name) + r"\s+" + THINKS_THAT + r"\s*[:,]?\s*", "", text).strip()      # "Kolo thinks: …" (17 of 47 on the device): the thought alone
        if text and not WHOLE.search(text) and len(text.split()) <= 18:
            text += "."                            # (it stopped where it was told to: the full stop is ours to put)
        text = self._right(tidy(text[:1].upper() + text[1:], 1, 120))
        own = self._pro(bid)
        told = (r"^(?:Then,? )?(?:" + re.escape(name) + r"(?:’s|'s)?|" + own["He"] + "|" + own["His"] + "|"         # "Faymi chips the stone", "She is tired of searching",
                + re.escape(j.get("byname") or name) + r")\s")                                                    # "Her feet ache", "The Mild longs for the fire"
        if not text or not 2 <= len(text.split()) <= 18 or not WHOLE.search(text) or text.endswith("…") or re.match(told, text, re.I):
            return                                 # nothing, a word, a long one or one cut off in the middle, or one told about it instead of thought by it: no thought this time
        thoughts, words = self.musings.get(bid, ((), None))
        again = (any(same(text, old) or echoes(text, old) for old in thoughts) or any(same(text, old) for old in list(self.lately.get(bid, ())) + list(self.musings_of_all))
                 or bool(words and words.worn(text)) or bool(self.mused_by_all.worn(text))
                 or bool(bid in self.phrases and self.phrases[bid].worn(text)) or (j.get("plan") and len(grams(text) & grams(j["plan"])) >= 2))
        if again:
            return                                 # what it or a neighbour thought before, what it said, or its plan once more: better no bubble than the same one
        self._mused(bid, text)
        self.done.append({"bot": bid, "note": text, "kind": "passing", "model": self._by()})

    def _sit(self, state, rules, bid) -> str:
        return about(state, rules, bid, minds.lately_of(self.record, state, rules, bid))

    def asked(self, state, rules, bid, question: str) -> dict:
        """What is needed to answer a question of whoever watches the town (put together while the world stands
        still for it; the answer is then written outside, see answer()). {} when that one cannot be asked."""
        bot = state["bots"].get(bid)
        question = " ".join(str(question or "").split())[:200]
        if not bot or not question:
            return {}
        return {"bot": bid, "name": bot["name"], "question": question, "sit": self._sit(state, rules, bid), "tick": state["tick"], "day": rules["day"],
                "how": voice_how(bot, botlib.stage(bot, state["tick"], rules), self.takes.get(bid, 0)), "asleep": bool(bot["task"] and bot["task"]["kind"] == "rest" and not bot["task"]["path"])}

    def answer(self, j: dict) -> dict:
        """The inhabitant's answer: {"text", "model", "voice"?}. What it remembers that bears on the question comes to
        its mind first. Nothing of this reaches the world: it is no event, and the inhabitant does not remember it."""
        bid, name = j["bot"], j["name"]
        vec = self._vecs([j["question"]], purpose="recall", bot=bid)[0]
        got = self.memory.recall(bid, j["tick"], vec, k=3, day=j["day"]) if vec else self.memory.recent(bid, j["tick"], limit=3)
        mind = self._mind(name, got).strip()
        raw = self._chat(j["sit"] + ASKED_OF.format(mind=(mind + "\n") if mind else "", name=name, question=j["question"], **self._pro(bid)), 60, sentences=2, purpose="answer", bot=bid)
        text = self._right(aloud(raw, name))
        if not text:
            return {}
        return dict({"text": text, "model": self._by()}, **self._voiced(bid, text, j["how"], "you"))

    # -- the assembly and whoever leads someone who stands there ----------------------------------------------------------
    def _floor(self, key, kind, **more):
        """Wait a little for a word of whoever watches the town: their vote, a custom of their own, their plea to stay
        (`kind`). The town stays together meanwhile. What they said, or None when nothing came in time. What was said
        before it was asked for (a proposal typed as the bell rang) is taken at once; a town that thinks in step with
        its world (a test, a run without its page) does not wait."""
        if kind in self.word:
            return self.word.pop(kind)
        if self.sync:
            return None
        self.waits_for = dict(more, key=key, kind=kind, since=time.monotonic())
        try:
            while kind not in self.word and time.monotonic() - self.waits_for["since"] < self.FLOOR_WAIT and self.assembling == key:
                self.done.append({"assembly": "hold"})
                time.sleep(0.4)
            return self.word.pop(kind, None)
        finally:
            self.waits_for = None

    def floor_state(self):
        """For the page: what the assembly waits for from them just now ({"kind": "vote" | "motion" | "plea", "text", "by", "left": seconds}), or None."""
        f = self.waits_for
        return {"kind": f["kind"], "text": f.get("text", ""), "by": f.get("by", ""), "left": max(0, round(self.FLOOR_WAIT - (time.monotonic() - f["since"])))} if f else None

    def floor_say(self, kind: str, value) -> bool:
        """Their word to the assembly: a vote (True for, False against), a custom of their own ("motion"), a plea."""
        if kind not in ("vote", "motion", "plea") or (kind != "vote" and not " ".join(str(value or "").split())):
            return False
        self.word[kind] = bool(value) if kind == "vote" else " ".join(str(value).split())[:200]
        return True

    # -- a talk of whoever leads an inhabitant: they type what theirs says, the other answers in its own manner -------------
    def _hand_tend(self, state):
        h = self.hand
        job = h["job"]
        A, B = state["bots"].get(job["a"]), engine.anyone(state, job["b"])
        together = bool(A and B and A["task"] and A["task"]["kind"] in ("talk", "give") and A["task"]["arg"] == job["b"] and A["task"].get("met"))
        if not together or engine.led(state) != h["mine"]:
            self._hand_over()                              # they have parted, or the one who was led has been let go: what was said is weighed, and that is that
        elif not h["said"] and not h["waiting"] and time.monotonic() - h["since"] > self.HAND_WAIT:
            self.hand_auto()                               # nothing was typed: the led one finds the words itself, as in any talk
        elif h["said"] and not h["waiting"] and time.monotonic() - h["since"] > 2 * self.HAND_WAIT:
            self._hand_over()                              # (a talk that was left standing ends)
        else:
            self.done.append({"bot": job["a"], "wait": job["b"]})

    def hand_state(self):
        """For the page: the talk whoever leads an inhabitant is in ({"with", "lines": [[who, text]], "waiting": the other
        is finding its answer, "left": how many more lines they can say}), or None."""
        h = self.hand
        return {"with": h["other"], "lines": [list(x) for x in h["said"]], "waiting": bool(h["waiting"]),
                "left": self.HAND_LINES - sum(1 for who, _ in h["said"] if who == h["mine"])} if h else None

    def hand_say(self, text: str) -> bool:
        """What the led one says, as whoever leads it typed it. It is said in the town like any line, the other answers
        (the chat model, as that inhabitant), and the two stay together meanwhile."""
        h, text = self.hand, " ".join(str(text or "").split())[:200]
        if not h or not text or h["waiting"] or sum(1 for who, _ in h["said"] if who == h["mine"]) >= self.HAND_LINES:
            return False
        first = not h["said"]
        h["said"].append((h["mine"], text))
        h.update(since=time.monotonic(), waiting=True)
        self.done.append(dict({"bot": h["mine"], "say": text, "to": h["other"], "model": "you"}, **({"topic": h["job"]["topic"]} if first and h["mine"] == h["job"]["a"] else {})))
        self._add("reply", self.tick, key=h["job"]["key"])
        return True

    def hand_auto(self) -> bool:
        """"Let her find the words": the talk is written as any other, by the chat model for both."""
        h = self.hand
        if not h or h["said"] or (h["waiting"] and h["mine"] == h["job"]["a"]):
            return False
        self.hand = None
        job = h["job"]
        self._add("talk", job["tick"], **{k: v for k, v in job.items() if k not in ("kind", "tick")})
        return True

    def hand_end(self) -> bool:
        if not self.hand:
            return False
        self._hand_over()
        return True

    def _hand_over(self):
        h, self.hand = self.hand, None
        job = h["job"]
        if len(h["said"]) >= 2:
            self._add("judged", self.tick, job=job, said=list(h["said"]), a=job["a"], b=job["b"], key=job["key"])
        else:
            self.busy -= {job["a"], job["b"]}
            self.open_talks.pop(job["key"], None)

    def _think_reply(self, j):
        h = self.hand
        if not h or h["job"]["key"] != j["key"]:
            return
        job, other, mine = h["job"], h["other"], h["mine"]
        names = {job["a"]: job["A"], job["b"]: job["B"]}
        try:
            if h["said"]:
                ask = job["scene"] + REPLY.format(me=names[other], you=names[mine], said="\n".join(f"{names[who]}: {text}" for who, text in h["said"]), **self._pro(other))
            else:
                ask = job["scene"] + REPLY_FIRST.format(me=names[other], you=names[mine], about=f": {job['told']}" if job.get("told") else "", **self._pro(other))
            text = self._right(aloud(self._chat(ask, 70, sentences=2, purpose="talk", bot=other), names[other]))
            if text and self.hand is h:
                first = not h["said"]
                h["said"].append((other, text))
                how = job["how_b"] if other == job["b"] else job["how_a"]
                self.done.append(dict({"bot": other, "say": text, "to": mine, "model": self._by()}, **({"topic": job["topic"]} if first else {}), **self._voiced(other, text, how, mine)))
        finally:
            if self.hand is h:
                h.update(waiting=False, since=time.monotonic())

    def _think_judged(self, j):
        """What a talk with a typed side did to the two: weighed like any other talk, and remembered by both."""
        job, said, by = j["job"], j["said"], self._by()
        try:
            left = self._judge(job, said)
            self.done.append({"bot": job["a"], "bond": job["b"], "by": left, "why": "", "model": by})
            gist = f"We talked. I said: “{said[0][1]}”"
            va, vb = self._vecs([gist, gist], "memory", job["a"])
            first = said[0][0]
            self.memory.add(j["tick"], first, "talk", gist, 0.4, job["b"] if first == job["a"] else job["a"], va)
            self.memory.add(j["tick"], job["b"] if first == job["a"] else job["a"], "talk", f"We talked. {job['A'] if first == job['a'] else job['B']} said: “{said[0][1]}”", 0.4, first, vb)
        finally:
            self.busy -= {job["a"], job["b"]}
            self.open_talks.pop(job["key"], None)

    def town_asked(self, state, rules, question: str, lows=None) -> dict:
        """What is needed to answer a question about the town as a whole: everything its record knows, as sentences
        (known.facts; put together while the world stands still for it). `lows`: record.lows(), read beforehand.
        {} when nothing was asked."""
        from . import known
        question = " ".join(str(question or "").split())[:200]
        if not question:
            return {}
        return {"question": question, "town": state.get("name") or self.town or "the town", "tick": state["tick"], "facts": known.facts(self.record, state, rules, lows),
                "names": sorted(set(engine.names(state).values()))}

    def town_answer(self, j: dict) -> dict:
        """The chronicler's answer to a question about the town: {"text", "model", "from": [the sentences it was given,
        each with what it is about], "of": how many there were to choose from}. Which of them bear on the question
        is told by their words and, where there is an embedding model, by how alike they are to it; the chat model
        gets only those, and is told to use nothing else. Nothing of this reaches the world."""
        from . import known
        facts = j["facts"]
        near = known.pick(j["question"], facts, most=48, room=10 ** 6, within=0.0)             # by words first: what the embedding model is then asked about
        alike = None
        if "embedding" in self.sched.roles and near:
            texts = [f["text"] for f in near]
            new = [x for x in dict.fromkeys(texts) if x not in self.known_vecs]
            for i in range(0, len(new), 24):                                        # (in one request for two dozen: a request costs more than what it reads)
                for text, vec in zip(new[i:i + 24], self._vecs(new[i:i + 24], purpose="town")):
                    if vec:
                        self.known_vecs[text] = vec
            if len(self.known_vecs) > 4000:                                         # (a town's sentences change as it lives: the oldest go)
                for text in list(self.known_vecs)[:1000]:
                    del self.known_vecs[text]
            q = self._vecs([j["question"]], purpose="town")[0]
            if q:
                like = {f["text"]: known.cosine(q, self.known_vecs.get(f["text"])) for f in near}
                alike = [like.get(f["text"]) for f in facts]
                j["alike"] = sorted((round(v, 3) for v in like.values()), reverse=True)
        told = known.pick(j["question"], facts, alike)
        listed = "\n".join("- " + f["text"] for f in told)
        raw = self.sched.chat(TELLER.format(town=j["town"]), ASKED_TOWN.format(town=j["town"], question=j["question"], facts=listed), 230, purpose="town", cool=0.2)
        said = self._right(tidy(raw, 3, most=900, spoken=False))
        text, left_out = known.held(said, listed + " " + j["town"], j.get("names") or (), j["question"])       # a sentence that names someone, or gives a number, that it was not told is left out
        if not text:
            return {} if not said else {"text": "The town's record does not tell.", "model": self._by(), "from": [], "of": len(facts), "left_out": left_out}
        return {"text": text, "model": self._by(), "from": [{k: f[k] for k in ("text", "kind", "t", "bot") if k in f} for f in told], "of": len(facts), "left_out": left_out}

    def _tale(self, state, rules):
        """In the evening, when three or more are still up by the fire: one of them, the oldest, tells a day of the
        town's past as the chronicle has it. Once a day, where there is a chronicle to tell from."""
        tick, day = state["tick"], state["tick"] // rules["day"]
        place = next((b for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["kind"] == "meeting_place" and b["done"]), None)
        if self.told_tale == day or not place or state.get("assembly") or self.sched.over_budget(0.8):
            return
        up = [b for b in state["bots"].values() if abs(b["pos"][0] - place["pos"][0]) + abs(b["pos"][1] - place["pos"][1]) <= 5 and not (b["task"] and b["task"]["kind"] == "rest")]
        grown = [b for b in up if botlib.stage(b, tick, rules) != "child"]
        if len(up) < 3 or not grown:
            return
        told = [e for e in self.record.events(0, tick - rules["day"], kinds=["chronicle"], limit=400) if e.get("text") and e["day"] != self.last_tale]
        if not told:
            return
        self.told_tale = day
        teller = min(grown, key=lambda b: (b["born"], b["id"]))
        mourned = {g["died"] // rules["day"] for g in state["gone"].values() if teller["bonds"].get(g["id"], {}).get("k", 0) >= 0.3}
        of_them = [e for e in told if e["day"] in mourned] if engine.kin(state, rules) else []
        pick = self.rng.next()
        one = of_them[pick % len(of_them)] if of_them and pick % 2 == 0 else told[pick % len(told)]       # (every other evening the oldest tells of a day on which someone it knew died)
        others = [b for b in sorted(up, key=lambda b: b["id"]) if b is not teller]
        self.last_tale = one["day"]
        self._add("tale", tick, bot=teller["id"], name=teller["name"], sit=card(teller, botlib.stage(teller, tick, rules)) + " " + minds.when(state, rules), day=one["day"] + 1, text=one["text"],
                  others=minds._list([b["name"] for b in others][:5]), heard=[(b["id"], botlib.stage(b, tick, rules) == "child") for b in others],
                  how=voice_how(teller, botlib.stage(teller, tick, rules), self.takes.get(teller["id"], 0)))

    def _think_tale(self, j):
        bid, name = j["bot"], j["name"]
        raw = self._chat(j["sit"] + TALE.format(name=name, others=j["others"], day=j["day"], text=j["text"], **self._pro(bid)), 80, sentences=3, purpose="tale", bot=bid)
        text = within(self._right(aloud(raw, name)), 240)
        if not text or len(text.split()) < 6 or not WHOLE.search(text) or text.endswith("…"):
            return
        self._heard(bid, "all", text)
        self.done.append(dict({"bot": bid, "say": text, "to": "all", "topic": "a story by the fire", "model": self._by()}, **self._voiced(bid, text, j["how"], "all")))
        for other, child in j["heard"]:            # whoever heard it remembers it; children most of all
            self.memory.add(self.tick, other, "event", f"By the fire {name} told of day {j['day']}: {text}", 0.7 if child else 0.4, bid)

    def _menu(self, state, rules, bid) -> str:
        """What a creature could set out to do right now, in words: so that a plan is about something that can be done."""
        bot = state["bots"][bid]
        if not engine.free(bot):                   # busy just now: what it could do if it were free
            bot = dict(bot, task=None, pause=0)
            state = dict(state, bots=dict(state["bots"], **{bid: bot}))
        groups = minds.kinds(engine.options(state, rules, bid))
        said = [minds.kind_text(g, members, bot) for g, members in groups.items() if g not in ("idle", "eat")]
        return "; ".join(said) or "rest"

    # -- what a talk is about ----------------------------------------------------------------------------------------
    def _portrait(self, state, rules, bot) -> tuple:
        """What the writer of someone's portrait is told: (who it is, how old and where from). The name stands bare:
        told as “Zuka (he) is careful, stubborn”, the writing model called one in eight “a careful, stubborn he who …”
        (6 of 51 portraits in five towns); she or he is told by the sentences after it."""
        tick, names, w = state["tick"], engine.names(state), botlib.pro(bot)
        stage = botlib.stage(bot, tick, rules)
        age = f"{w['He']} is {'an' if stage[0] in 'ae' else 'a'} {stage}" + (f", the child of {' and '.join(names.get(p, 'someone') for p in bot['parents'])}." if bot["parents"] else ".")
        who = (f"{bot['name']} is {botlib.nature(bot)}. {w['He']} {botlib.speech(bot)}. "
               f"{bot['name']} {botlib.quirk(bot) or botlib.fill('keeps to {himself}', bot)} and loves {bot.get('likes') or 'a quiet day'}. {w['He']} longs {botlib.dream(bot)}.")
        if bot.get("came") is not None:            # someone who came as a stranger: where from (and that this is home now)
            age = f"{w['He']} came to the town as a stranger, was taken in, and lives here now. {engine.past_of(state, rules, bot)}".strip()
        return who, age

    def _topics(self, state, rules, A, B) -> list:
        """Everything this talk could be about, from what is really there: [(weight, kind, what the writer is told,
        how many lines it is worth)]. The plan is one of them, no longer the only one."""
        tick, day = state["tick"], rules["day"]
        a, b, An, Bn = A["id"], B["id"], A["name"], B["name"]
        pa, pb = botlib.pro(A), botlib.pro(B)      # the words for each of the two: she or he
        now, sky = engine.clock(state, rules), engine.weather(state, rules)
        names = engine.names(state)
        out = []
        add = lambda weight, kind, text, lines=4: out.append((weight, kind, text, lines))
        if engine.wolves_about(state):
            add(8, "wolves", "Wolves are about tonight: they have been heard howling. The two talk about it, in low voices.", 3)
        wonder = minds.deed_words(state, rules)
        if wonder:                 # something was done to the town from outside it, today or yesterday: what each of the two makes of it
            someone = engine.watcher_name(state) or "someone"
            makes = lambda bot: "is a child, and wants to know who did that" if botlib.stage(bot, tick, rules) == "child" else MAKES[engine.believes(state, rules, bot)].format(someone=someone)
            ma, mb = makes(A), makes(B)
            add(9 if wonder.startswith("Today") else 4, "a wonder", f"{wonder} " + (f"{An} {ma}, and so does {Bn}." if ma == mb else f"{An} {ma}; {Bn} {mb}.") + " The two talk about it.", 4)
        mine = next((x for x in engine.wishes(state, rules) if x["bot"] == a), None)
        if mine:
            add(5, "a wish", f"{An} has asked {engine.whoever(state)} for {mine['what']}, aloud, and waits for an answer. {An} tells {Bn} about it.", 3)
        heard = A.get("heard")
        if heard and tick - heard[1] < 2 * day and not (B.get("heard") and B["heard"][0] == heard[0]):       # what the trader told
            # (it is what is on its mind until it has told someone: at an even weight, the one who had heard it in a town on the device
            # began five talks in the two days after and never spoke of it)
            told = any(e.get("topic") == "news from elsewhere" for e in self.record.events(heard[1] + 1, tick, kinds=["say"], bot=a, own=True, limit=200))
            add(5 if told else 16, "news from elsewhere", f"{An} has heard from {heard[2]}, the trader, that {heard[0]}. {An} tells {Bn} about it.", 3)
        if engine.since(rules, "marks", tick):
            way = lambda m: (lambda word: f"to the {word} of the town" if word else "close to the town")(engine.compass(state["center"], m["pos"]))
            good = {"spring": "Its water is warm: a bath there takes the cold out of the bones.", "stones": "Who set them there, and what for?", "greattree": "Under it, it is quiet as nowhere else.",
                    "beetree": "There is honey in it.", "crag": "From up there one sees over the whole land.",
                    "ruins": "Who lived there, so long ago?", "waterfall": "The water falls over the rock into a pool.", "cave": "It goes far back into the rock.",
                    "pond": "Lilies float on the water, and reeds grow round it."}
            for m in engine.found_places(state):
                if m["found"]["by"] == a and tick - m["found"]["t"] < 3 * day:       # (told at an even weight it would be kept for itself, as the trader's news was)
                    told = any(e.get("topic") == "a find" for e in self.record.events(m["found"]["t"] + 1, tick, kinds=["say"], bot=a, own=True, limit=200))
                    add(5 if told else 16, "a find", f"{An} has found {engine.mark_name(rules, m, a=True)} {way(m)}, where nobody had been. {good[m['kind']]} {An} tells {Bn} about it.", 3)
                    break
            ring = next((m for m in engine.found_places(state, "stones") if m["found"]["by"] != a), None)
            if ring:
                add(2, "the old stones", f"Out {way(ring)} stand old stones in a ring, set there long before the town. Who set them there, and what for? The two wonder about it.", 3)
        for new, old, pn in ((A, B, pa), (B, A, pb)):
            if new.get("came") is not None and tick - new["came"] < 3 * day:      # someone the town has just taken in
                add(4, "new here", (f"{An} is new in the town: {pn['he']} came as a stranger and was taken in. {An} asks {Bn} how things are done here." if new is A else
                                    f"{Bn} is new in the town: {pn['he']} came as a stranger and was taken in. {An} asks how {pn['he']} is settling in, and where {pn['he']} comes from."), 3)
        ab = A["bonds"].get(b, {"k": 0, "l": 0})
        if ab["k"] < 0.05:                         # they have never talked (a talk is worth 0.06)
            add(9, "first words", f"They have never spoken before. {An} wants to find out who {Bn} is.", 3)
        # Something stands between them: how it goes when they speak of it follows from who they are (asked to decide that for
        # itself, the writing model had seven of eight grievances end in a quarrel, and five of seven attempts to make up as well)
        mild = lambda bot, other: 0.5 * (bot["traits"]["generous"] - 0.5) - 0.6 * (bot["traits"]["stubborn"] - 0.5) + 0.3 * max(0.0, bot["bonds"].get(other, {}).get("l", 0.0))
        draw = self.rng.random() if engine.sore(A, b) or engine.sore(B, a) else 0.0
        if engine.sore(A, b):
            how = (f"{Bn} sees that {An} has a point, and says {pb['he']} is sorry." if draw < 0.35 + mild(B, a) else
                   f"{Bn} won't have it, and gives as good as {pb['he']} gets." if draw > 0.7 + mild(B, a) else
                   f"{Bn} says calmly how {pb['he']} sees the matter. They don't quite agree, and leave it at that.")
            add(30, "a grievance", f"{An} is sore at {Bn}: {engine.sore(A, b)}. {An} says so to {Bn}'s face. {how}", 5)      # it is what is on its mind: little else comes up before that is out
        elif ab["l"] < -0.3:
            add(6, "sharp words", f"{An} can't stand {Bn}, and lets {pb['him']} feel that.", 4)
        if engine.sore(B, a):
            how = (f"{An} has come over to say that {pa['he']} sees the matter differently, and stands {pa['his']} ground." if draw > 0.75 + mild(A, b) else
                   f"{An} has come over to say {pa['he']} is sorry. {Bn} is glad of that, and lets it be good again." if self.rng.random() < 0.6 + mild(B, a) else
                   f"{An} has come over to say {pa['he']} is sorry. {Bn} hears it, but is not ready to forgive yet.")
            add(14, "making up", f"{Bn} is sore at {An}: {engine.sore(B, a)}. {how}", 5)
        feels = lambda bot: bot["feel"][0] if bot.get("feel") else ""
        if B["hunger"] >= 65:
            add(6, "hunger", f"{An} sees that {Bn} is hungry" + (f", and has food with {pa['him']}" if A["pack"].get("food", 0) >= 3 else "") + ".", 3)
        elif feels(B) in ("grieving", "hurt", "freezing", "soaked", "angry"):
            add(5, "comfort", f"{An} sees that {Bn} {botlib.feeling(B)}, and speaks to that.", 4)
        elif feels(B) in ("proud", "joyful", "glad", "relieved"):
            add(3, "good news", f"{An} has heard that {Bn} {botlib.feeling(B)}, and says something about it.", 3)
        if A["hunger"] >= 65 and not A["pack"].get("food"):
            add(7, "hunger", f"{An} is hungry and has nothing to eat. {pa['He']} asks {Bn} for food, or where some is to be had.", 3)
        elif not A["home"] and (now["season"] in ("autumn", "winter") or sky["cold"]):
            add(4, "no roof", f"{An} has no bed and dreads the cold nights. {pa['He']} says so.", 3)
        if feels(A) == "grateful" and A["feel"][2] == Bn:
            add(8, "thanks", f"{An} thanks {Bn} for the food {pa['he']} was given.", 2)
        elif feels(A) == "touched" and str(A["feel"][2]).startswith(Bn + " made"):
            add(9, "thanks", f"{An} is touched: {A['feel'][2]}. {pa['He']} thanks {Bn}.", 3)
        elif botlib.feeling(A):
            add(4, "a feeling", f"{An} {botlib.feeling(A)}. {pa['He']} has to tell someone.", 3)
        for e in self.record.events(tick - day // 2, tick, kinds=["made", "broke"], bot=a, own=True, limit=6)[-2:]:      # what its hands have just made, or broken
            if e["k"] == "made" and (e.get("tier") or e["what"] in (rules.get("clothes") or {})) and not e.get("for"):
                thing = minds.made(e["what"] + (":" + e["tier"] if e.get("tier") else ""))
                # (three wordings were tried on the device, each with the same pairs: told that the maker "shows" it or "holds it out", the other one
                # asked "You made that axe?" in one talk of four and one of three; told as below, the maker spoke of its own work in three of three)
                add(3.5, "something made", f"Today {An} made {thing}. It is {An}'s own work, and {An} is the one who speaks of it first; {Bn} sees it for the first time.", 3)
            elif e["k"] == "broke":
                add(3.5, "a broken tool", f"{An}'s {e['tier']} {e['tool']} broke today. {pa['He']} tells {Bn} about it.", 3)
        trade = [rules["skills"]["trades"][w] for w, who in sorted(engine.trades(state, rules).items()) if who == b]
        if trade:
            add(1.5, "a trade", f"{Bn} is the town's {trade[0]}. {An} asks {pb['him']} how the work goes.", 3)
        news = []                                  # what has happened since yesterday that the other may not know
        if A.get("came_true") is not None and tick - A["came_true"] < 2 * day:       # the dream of a lifetime: it tells everyone
            how = engine.dream_of(state, rules, A)[1] if engine.since(rules, "dreams", tick) else ""
            add(8, "a dream come true", f"What {An} longed for all {pa['his']} life was {botlib.dream(A)}. Now it has come true" + (f" ({how})" if how else "") + f". {An} is full of it, and tells {Bn} that it has happened.", 3)
        for e in self.record.events(tick - day, tick, kinds=["built", "born", "died", "custom", "storm", "bond", "abandoned", "age", "wall", "raised", "dream", "pair", "catch",
                                                              "wolves", "bitten", "raid", "taken", "guest", "trade", "joined", "turned", "lambs", "herded"], limit=80):
            k = e["k"]
            if e.get("bot") == b or e.get("other") == b:
                continue                           # its own doings are no news to it
            n = lambda o: f"{pa['he']} {pa['himself']}" if o == a else names.get(o, "someone")
            if k == "wolves":
                if e.get("what") == "turned":
                    news.append(f"{n(e['bot'])} kept watch at the tower in the night, and the wolves turned back")
                elif e.get("what") == "came":
                    news.append("wolves were about in the night")
            elif k == "bitten":
                news.append(f"{n(e['bot'])} was bitten by a wolf in the night")
            elif k == "raid":
                news.append(f"wolves broke into the store in the night and took {e['food']} food")
            elif k == "taken":
                news.append("the wolves took a sheep " + ("out of the pen" if e.get("pen") else "from the wild flock"))
            elif k == "guest":
                if e.get("what") == "came":
                    news.append(f"{e['name']}, the trader, is in the town" + (" again" if e.get("again") else "") if e["kind"] == "trader"
                                else f"a stranger, {e['name']}, has come and wants to ask the assembly whether {botlib.pro(e)['he']} may stay")
            elif k == "trade":
                (took, tn), (gave, gn) = next(iter(e["took"].items())), next(iter(e["gave"].items()))
                # (named, so that the writer is told whether the trader is a she or a he: told of “the trader” alone, a neighbour in a town
                # on the device said “but he left six bricks” of a she)
                news.append(f"{e.get('name') or 'the trader'}, the trader, took {tn} {took} from the store and left {gn} {gave} for it")
            elif k == "joined":
                news.append(f"the town has taken in {e['name']}, who came as a stranger")
            elif k == "turned":
                news.append(f"the stranger {e['name']} has walked on: " + ("nobody gave an answer" if e.get("unasked") else "the town said no"))
            elif k == "lambs":
                news.append("there is a lamb in the pen" if e["n"] == 1 else f"there are {e['n']} lambs in the pen")
            elif k == "herded":
                news.append(f"{n(e['bot'])} has herded {e['n']} wild sheep home to the pen")
            elif k == "dream":
                if e["bot"] != a:
                    news.append(f"what {names.get(e['bot'], 'someone')} longed for all {botlib.pro(state['bots'].get(e['bot']) or {})['his']} life has come true: {e['dream']}")
            elif k == "pair":
                if a not in (e["bot"], e["other"]):
                    news.append(f"{names.get(e['bot'], 'someone')} and {names.get(e['other'], 'someone')} are a pair now")
            elif k == "catch":
                news.append(f"{n(e['bot'])} has caught the biggest fish anyone has seen, {e['size']} cm long")
            elif k == "age":
                news.append(f"the place has grown into a {e['name']}")
            elif k == "wall" and (e.get("what") == "planned" or e.get("closed")):
                news.append("the town's wall is closed at last" if e.get("closed") else f"{n(e['bot'])} has marked out where a wall is to go round the town, with gates and towers: it has yet to be built")
            elif k == "wall":
                continue
            elif k == "raised":
                news.append(f"{n(e['bot'])} has finished raising " + (f"{pa['his']} own house" if e["bot"] == a else f"{names.get((e.get('owners') or [e['bot']])[0], 'someone')}'s house") + " by a step")
            elif k == "built" and e["kind"] == "bridge":
                news.append(f"the bridge is finished, and {n(e['bot'])} laid the last plank: " + ("the land beyond the water can be reached now" if e.get("to") == "island" else "the long way round the water is cut short"))
            elif k == "built" and e["kind"] == "house":
                news.append(f"{n(e['bot'])} has finished " + (f"{pa['his']} own house" if e["bot"] == a else "a house of " + botlib.pro(state["bots"].get(e["bot"]) or {})["his"] + " own"))
            elif k == "built":
                news.append(f"{n(e['bot'])} has finished the {e['kind'].replace('_', ' ')}")
            elif k == "born":
                news.append(f"{e['name']} was born, the child of {' and '.join(names.get(p, 'someone') for p in e['parents'])}")
            elif k == "died":
                news.append(f"{e['name']} has died of {e['why']}")
            elif k == "custom":
                news.append(f"the town {'gave up' if e.get('kept') else 'kept'} its custom “{e.get('was')}”, which {n(e['bot'])} wanted gone" if e.get("drop") else
                            f"the town {'took up' if e.get('kept') else 'voted down'} the custom {n(e['bot'])} proposed (“{e['text']}”)")
            elif k == "storm":
                news.append(f"the storm undid some of the work on the unfinished {e['kind'].replace('_', ' ')}")
            elif k == "abandoned":
                news.append(f"the unfinished {e['kind'].replace('_', ' ')} was given up")
            elif k == "bond" and e.get("quarrel") and a not in (e["bot"], e["other"]):
                news.append(f"{names.get(e['bot'], 'someone')} and {names.get(e['other'], 'someone')} have quarrelled")
        if news:
            add(4, "news", f"{An} has news for {Bn}: {news[self.rng.next() % len(news)]}.", 3)
        third = next(((o, why[0]) for o, why in sorted((A.get("sore") or {}).items()) if o != b and o in state["bots"]), None)
        if third:
            add(4, "gossip", f"{An} wants to talk about {names[third[0]]}, behind {botlib.pro(state['bots'][third[0]])['his']} back: {third[1]}.", 4)
        else:
            thinks = [m for m in self.memory.recent(a, tick, limit=4, kinds=["opinion"]) if m["about"] not in ("", b) and m["about"] in state["bots"]]
            if thinks:
                add(2.5, "gossip", f"{An} wants to talk about {names[thinks[0]['about']]}. What {An} thinks of {botlib.pro(state['bots'][thinks[0]['about']])['him']}: {thinks[0]['text']}", 4)
        met = state.get("assembled") or {}           # the town's last assembly: staying away is noticed, and asked about
        if met and tick - met["t"] < day:
            if a in met["there"] and b in met["away"]:
                add(4, "the assembly", f"The town held its assembly, and {Bn} did not come. {An} was there, and asks {Bn} why {pb['he']} stayed away.", 3)
            elif a in met["away"] and b in met["there"]:
                add(3, "the assembly", f"The town held its assembly, and {An} did not go. {An} asks {Bn}, who was there, what was said and decided.", 3)
        last = self.memory.recent(a, tick, limit=1, kinds=["talk"], about=b)
        if last and tick - last[0]["t"] < 3 * day and last[0]["text"]:
            add(3, "last time", f"When they last talked: {last[0]['text']} {An} comes back to that.", 4)
        if now["season"] == "autumn":
            left = rules["season_days"] - now["day"] % rules["season_days"]
            add(3, "winter", f"{An} worries about the winter, which comes in {left} day{'s' if left != 1 else ''}: nothing grows then.", 3)
        stores = engine._stores(state)
        if stores and sum(s["goods"].get("food", 0) for s in stores) < 1.5 * len(state["bots"]):
            add(3, "the store", f"{An} worries: the store holds almost no food.", 3)
        if sky["sky"] == "storm":
            add(5, "the weather", "A storm is raging around them. They talk about it.", 2)
        elif sky["sky"] in ("rain", "snow", "fog"):
            add(2, "the weather", {"rain": "It is raining on them", "snow": "Snow is falling on them", "fog": "Fog lies all around them"}[sky["sky"]] + ". They talk about it.", 2)
        lately = minds.lately_of(self.record, state, rules, a, most=3)
        if lately:                                 # what it has been doing, not the sentence of its plan (which it would only recite)
            add(2, "work", f"Lately {An} has {lately.replace('talked with', 'been talking with').replace('slept', 'been asleep')}. {pa['He']} tells {Bn} how that goes, and asks whether {Bn} will lend a hand.", 3)
        add(1.5, "a dream", f"{An} speaks of what {pa['he']} longs for: {botlib.dream(A)}.", 3)
        if ab["l"] > 0.4 and B.get("quirk"):
            add(2.5, "teasing", f"{An} teases {Bn}, fondly: {Bn} {botlib.quirk(B)}.", 3)
        if A.get("quirk"):
            add(1, "a habit", f"{An} {botlib.quirk(A)}, and it shows as the two talk.", 3)
        stage_a, stage_b = botlib.stage(A, tick, rules), botlib.stage(B, tick, rules)
        if stage_a == "elder" and stage_b != "elder":
            add(2.5, "old days", f"{An} is old, and tells {Bn} how things were when {pa['he']} was young.", 3)
        if stage_a == "child":
            add(3, "questions", f"{An} is a child, and asks {Bn} one question after the other.", 4)
        gone = [g for g in state["gone"].values() if tick - g["died"] < 2 * day and A["bonds"].get(g["id"], {}).get("k", 0) > 0.2]
        if gone:
            add(5, "the dead", f"{gone[-1]['name']} has died of {gone[-1]['why']}. They speak of it.", 4)
        if now["night"] or now["hour"] >= 20:
            add(2.5, "good night", "It is late. A few words before sleep.", 2)
        add(1, "small talk", "Nothing in particular: how the day goes.", 2)
        return out

    def _from_elsewhere(self, A, G, told: str) -> list:
        """What a talk with a guest could be about. With the trader: what goes on elsewhere (`told`: the news the world
        has it carry for whoever asks next), the bargain it struck at the store, the road. With a stranger: where it
        comes from (`told`: its past), and what kind of place this is."""
        An, Gn, pg, town = A["name"], G["name"], botlib.pro(G), self.town or "the town"
        if G["guest"] == "trader":
            who = f"{Gn} is a trader who goes from town to town with {pg['his']} packs, and has stopped in {town} today."
            # (told only that the one asks and the other tells, the one who asked knew the news in its first line, two times of three on the device)
            out = [(12, "news from elsewhere", f"{who} {An} has walked over to ask what goes on elsewhere, and knows nothing of it yet: {An}'s first line only asks. "
                                               f"Then {Gn} tells what {pg['he']} saw on the way: {told}.", 4)] if told else []
            swap = G.get("swap")
            if swap:
                (took, n), (gave, m) = next(iter(swap["took"].items())), next(iter(swap["gave"].items()))
                out.append((3, "the trade", f"{who} This morning {pg['he']} took {n} {took} from the town's store and left {m} {gave} for it. {An} asks {pg['him']} about that bargain.", 3))
            return out + [(1.5, "the road", f"{who} {An} asks where {pg['he']} goes next, and how the road is.", 3)]
        who = f"{Gn} is a stranger who came to {town} today and waits by the fire, to ask at the assembly whether {pg['he']} may stay."
        return [(9, "a stranger", f"{who} {An} asks where {pg['he']} comes from. {Gn} tells: {told}" if told else f"{who} {An} asks where {pg['he']} comes from.", 4),
                (3, "a stranger", f"{who} {An} tells {pg['him']} what kind of place {town} is, and what its people will want to know.", 3)]

    def _pick(self, cands, a, b, skip=()):
        """One of the things a talk could be about, by its weight; not what this pair had lately, rarely what this one talked of last."""
        used = self.topics.get(tuple(sorted((a, b))), ())
        weigh = [(w * (0.1 if k in used else 1) * (0.5 if k == self.about_last.get(a) else 1) * (0 if k in skip else 1), k, text, n) for w, k, text, n in cands]
        total = sum(w for w, _, _, _ in weigh)
        if total <= 0:
            return cands[-1][1:]
        x = self.rng.random() * total
        for w, k, text, n in weigh:
            x -= w
            if x <= 0:
                return k, text, n
        return weigh[-1][1:]

    def _talk(self, state, rules, e):
        a, b = e["a"], e["b"]
        waiting = sum(1 for _, _, j in self.jobs if j["kind"] == "talk")
        theirs = engine.led(state) in (a, b) and self.hand is None        # a talk of the one whoever watches the town leads: no scene has to be written for it, so none has to wait
        if a in self.busy or b in self.busy or (waiting >= self.WAITING_TALKS and not theirs) or a not in state["bots"] or not engine.anyone(state, b):
            return                         # they talk, but nobody writes it down
        A, B = state["bots"][a], engine.anyone(state, b)
        guest = B.get("guest")
        self.busy |= {a, b}
        tick = state["tick"]
        stage = lambda bot: botlib.stage(bot, tick, rules)
        key = next(self.talk_ids)
        self.open_talks[key] = {"a": a, "b": b, "t": tick, "written": False}
        cands = ([(9, "a gift", f"{A['name']} has made a {e['thing']} for {B['name']}, who has none, and brings it over.", 3)] if e.get("thing")
                 else [(9, "a gift", f"{A['name']} gives {B['name']}, who is hungry, two of {botlib.pro(A)['his']} food.", 3)] if e.get("gift")
                 else self._from_elsewhere(A, B, e.get("told") or "") if guest else self._topics(state, rules, A, B))
        topic, told, lines = self._pick(cands, a, b)
        thinks = lambda me, other: next((m["text"] for m in self.memory.recent(me, tick, limit=1, kinds=["opinion"], about=other)), "")
        between = (f"What they are to each other: to {A['name']}, {B['name']} is {engine.knows(A, b)}; to {B['name']}, {A['name']} is {engine.knows(B, a)}."
                   + (f" What {A['name']} thinks of {B['name']}: {thinks(a, b)}" if thinks(a, b) else "") + (f" What {B['name']} thinks of {A['name']}: {thinks(b, a)}" if thinks(b, a) else ""))
        if guest:                  # one of the town, and someone who does not live here
            between = f"{A['name']} lives in the town. {B['name']} does not: {botlib.pro(B)['he']} is {engine.guest_is(B)}."
        scene = "\n".join([card(A, stage(A)) + " " + minds.body(A), card(B, stage(B)) + " " + minds.body(B), minds.when(state, rules) + " " + minds.town_facts(state, rules), between])
        third = next((o for o in sorted(A.get("sore") or {}) if o != b and o in state["bots"]), "")      # whom it speaks ill of, if their talk turns to gossip
        job = dict(key=key, a=a, b=b, A=A["name"], B=B["name"], topic=topic, told=told, lines=lines, cands=cands, scene=scene, third=third,
                   how_a=voice_how(A, stage(A), self.takes.get(a, 0)), how_b=voice_how(B, stage(B), self.takes.get(b, 0)),
                   rel_ab=engine.guest_is(B) if guest else engine.knows(A, b), rel_ba="someone who lives in the town" if guest else engine.knows(B, a),
                   plan_a=A.get("goal", ""), plan_b=B.get("goal", ""))
        mine = engine.led(state)
        if mine in (a, b) and self.hand is None:       # one of the two is led by whoever watches: that side of the talk is theirs to say
            self.hand = {"job": dict(job, kind="talk", tick=tick), "mine": mine, "other": b if mine == a else a, "said": [], "since": time.monotonic(), "waiting": False, "state": None}
            if mine == b:                              # the other one came over: it speaks first
                self.hand["waiting"] = True
                self._add("reply", tick, key=key)
            return
        self._add("talk", tick, **job)

    def _add(self, kind, tick, **data):
        job = dict(data, kind=kind, tick=tick)
        with self.cond:
            heapq.heappush(self.jobs, (self.FIRST[kind], next(self.count), job))
            self.cond.notify_all()

    # -- doing the thinking ------------------------------------------------------------------------------------------
    def _skip(self, job) -> bool:
        """Not worth asking for (any more): it comes too late, or it is one of the thoughts a town over its budget
        keeps to itself (evening thoughts and proposals; plans and talk go on)."""
        return (self.tick - job["tick"] > self.KEEP[job["kind"]] or (self.FIRST[job["kind"]] >= 4 and self.sched.over_budget())
                or (job["kind"] == "muse" and self.sched.over_budget(self.MUSE_BUDGET)))

    def _drop(self, job):
        """A thought that won't be had after all: let it be asked for again where that makes sense."""
        if job["kind"] == "talk":
            self.busy -= {job["a"], job["b"]}
            self.open_talks.pop(job.get("key"), None)
        elif job["kind"] == "plan" and self.planned.get(job["bot"]) is not None:
            self.planned.pop(job["bot"], None)
        elif job["kind"] == "bio":
            self.told.discard(job["bot"])
        elif job["kind"] == "assembly" and self.assembling == job["key"]:
            self.assembling = None

    def _do(self, job):
        self.doing = {"kind": job["kind"], "bot": job.get("bot") or job.get("a") or ""}
        try:
            getattr(self, "_think_" + job["kind"])(job)
        finally:
            self.doing = None
        self.made[job["kind"]] += 1

    def _work_through(self):
        """Sync mode: every waiting thought now, in the world's thread. When the Tiiny can't be asked, Unavailable
        goes up to the world's thread and the thoughts wait."""
        while self.jobs:
            job = self.jobs[0][2]
            if self._skip(job):
                heapq.heappop(self.jobs)
                self._drop(job)
                continue
            self.sched.ready()
            try:
                self._do(job)
            except Unavailable:
                if job["kind"] == "talk":          # a talk broken off isn't started again
                    heapq.heappop(self.jobs)
                    self._drop(job)
                raise
            heapq.heappop(self.jobs)
            if job["kind"] == "talk":
                self.busy -= {job["a"], job["b"]}

    def _work(self):
        """The worker thread: one thought after another, the most pressing first."""
        while True:
            with self.cond:
                while not self.jobs and not self.stopping:
                    self.cond.wait(1.0)
                if self.stopping:
                    return
                first, n, job = heapq.heappop(self.jobs)
            if self._skip(job):
                self._drop(job)
                continue
            try:
                self.sched.ready()
                self._do(job)
            except Unavailable:
                if job["kind"] == "talk":
                    self._drop(job)
                else:                              # ask again once the Tiiny is back
                    with self.cond:
                        heapq.heappush(self.jobs, (first, n, job))
                        self.cond.wait(2.0)
            except Exception:
                traceback.print_exc(file=sys.stderr)
                self._drop(job)
            finally:
                if job["kind"] == "talk":
                    self.busy -= {job["a"], job["b"]}

    def _system(self) -> str:
        return SYSTEM.format(town=self.town or "the town")

    def _pro(self, who: str) -> dict:
        """The words for an inhabitant, by name or id: {"he": "she", "his": "her", …}."""
        return botlib.pro({"sex": self.people.get(who) or self.sexes.get(who)})

    def _third(self, text: str, but=(), any_of=False) -> str:
        """The one inhabitant a text names besides `but` ("" when there is none, or more than one); `any_of`: the first
        of them, however many there are."""
        there = [n for n in self.people if n not in but and re.search(r"\b" + re.escape(n) + r"(?![\w])", text or "")]
        return there[0] if there and (any_of or len(there) == 1) else ""

    def _who_is(self, text: str, but=()) -> str:
        """Who the others are that a text names, for a writer who has only been told about the two who talk:
        " (Senwen is a she.)". (Asked on the device without it, both lines that spoke of a third as she or he had it wrong.)"""
        there = [n for n in self.people if n not in but and re.search(r"\b" + re.escape(n) + r"(?![\w])", text or "")][:3]
        return " (" + " ".join(f"{n} is a {self.people[n]}." for n in there) + ")" if there else ""

    def _right(self, text: str, about: str = "", but=()) -> str:
        """What a model wrote, with a “he” for a she (or the other way round) put right where it is plain who is meant.
        `about`: whom it is about from the start; `but`: names that are no sign of that (the two who are talking)."""
        out = regender(text, {n: s for n, s in self.people.items() if n not in but}, about)
        if text and PRONOUN.search(text):
            self.righted["spoke of someone"] += 1
            if out != text:
                self.righted["put right"] += 1
                self.rights.append((text, out))
        return out

    def _teller(self) -> str:
        return TELLER.format(town=self.town or "the town")

    def _chat(self, user, tokens, sentences=2, system=None, purpose="", bot="") -> str:
        return tidy(self.sched.chat(system or self._system(), user, tokens, purpose=purpose, bot=bot), sentences)

    def voice(self, bid: str, how: dict) -> dict:
        """The voice an inhabitant speaks in with the town's voice model: made the first time it speaks, kept in the
        world's file, and the same ever after. `how`: voice_how() of the inhabitant at the moment it speaks.
          * a model with voices of its own: one of them, played a little higher for this inhabitant (no two alike
            while there are enough to go round), higher still for a child and lower for an elder;
          * a model that makes a voice from a description, beside one that copies a voice: a sample is made once (and
            again when a child has grown up, or grown old), and every line is spoken from it;
          * the former alone: the description itself, so each line is made anew and the voice can wander."""
        mode, mid, stage, take = self.sched.voice_mode(), self.sched.model("voice"), how.get("stage") or "adult", int(how.get("take") or 0)
        steady = sum(ord(c) * (i + 3) for i, c in enumerate(bid)) + 7 * take          # a number of its own, the same every time
        with self.voicing:
            kept = self.record.voice(bid, mid)
            if mode == "named":
                if not kept or kept["kind"] != "named":
                    mine = schedlib.voices_of(mid, how.get("sex") or "")        # a woman's voice for a she, a man's for a he
                    names = [n for n in mine if n not in self.had.get(bid, ())] or list(mine)
                    used = collections.Counter(self.record.voices(mid).values())
                    by_name = collections.Counter(n for n, _ in used.elements())
                    name = min((names[(steady + i) % len(names)] for i in range(len(names))), key=lambda n: by_name[n])
                    rate = min((RATES[(steady + i) % len(RATES)] for i in range(len(RATES))), key=lambda r: used[(name, r)])
                    self.record.keep_voice(bid, mid, "named", name, rate)
                    kept = {"name": name, "rate": rate}
                return {"kind": "named", "name": kept["name"], "rate": round(kept["rate"] * AGE.get(stage, 1.0), 3)}
            if mode == "copied":
                if not kept or kept["kind"] != "copied" or not kept["wav"] or kept["name"] != stage:
                    wav = self.sched.sample(how["describe"], SAMPLE, bid)
                    self.record.keep_voice(bid, mid, "copied", stage, 1.0, SAMPLE, wav)
                    kept = {"wav": wav, "said": SAMPLE}
                return {"kind": "copied", "wav": bytes(kept["wav"]), "said": kept["said"], "describe": how["describe"]}
            if mode == "described":
                return {"kind": "described", "describe": how["describe"]}
            return {"kind": "one", "rate": round(RATES[steady % len(RATES)] * AGE.get(stage, 1.0), 3)}

    def another_voice(self, bid: str):
        """Give an inhabitant another voice than the one it has: the next time it speaks, a new one is made and kept."""
        self.takes[bid] = self.takes.get(bid, 0) + 1
        self.record.set_setting("voice_takes", self.takes)
        try:
            kept = self.record.voice(bid, self.sched.model("voice"))
        except Unavailable:
            kept = None
        if kept and kept["kind"] == "named":       # not that one again, until it has had them all
            self.had[bid] = (self.had.get(bid, []) + [kept["name"]])[-(len(schedlib.voices_of(self.sched.model("voice"), schedlib.voice_sex(kept["name"]))) - 1):]
            self.record.set_setting("voice_had", self.had)
        self.record.drop_voice(bid)
        with self.cond:                # how it sounds (its sample) and a line of the past spoken anew are in the new voice from now on; a line it has just
            for key in [k for k in self.voices if k.startswith(bid + "@")]:      # said keeps the sound it was said in: the page may be fetching it this moment
                del self.voices[key]   # (it was dropped too, and a page that asked for it a moment later got "not found": check_page, 2026-12-08)

    FLOOR = 8.0      # seconds a talk keeps the word after its last line has sounded: the answer is still being written

    def _voiced(self, bid: str, text: str, how, to: str = "") -> dict:
        """What a say command gets added when the line is also spoken: {"voice": key, "hold": ticks}; {} when the town
        has no voices, nobody listens, or the voice model can't be had just now.
        One talk is heard at a time: nobody talks over anybody. While a line still sounds, or its answer is being
        written, a line of another talk (`to`: whom this one is said to, "all" at a gathering) gets no voice and is
        shown as words only; whoever the viewer follows takes the word from anyone."""
        if "voice" not in self.sched.roles or not how or not self.hear():
            return {}
        with self.floor_lock:
            now, has, mine = time.monotonic(), self.floor, self.watched()
            if has and now < has[2]:
                same = bid in has[:2] or (to and to != "all" and to in has[:2]) or (to == "all" and has[1] == "all")
                if not same and not (mine and mine in (bid, to) and mine not in has[:2]):
                    self.unspoken += 1
                    return {}
            self.floor = claim = (bid, to, now + 30.0)          # (taken while the line is being made, so that no second one is made beside it)
        try:
            data = self.sched.speak(text, self.voice(bid, how), bid)
        except Unavailable:
            with self.floor_lock:
                if self.floor is claim:
                    self.floor = has
            return {}
        with self.floor_lock:
            if self.floor is claim:
                self.floor = (bid, to, time.monotonic() + wav_seconds(data) + self.FLOOR)
        key = f"{bid}-{next(self.count)}"
        self.keep_voice(key, data)
        return {"voice": key, "hold": max(engine.line_time(text), min(40, int(wav_seconds(data) / max(0.05, self.pace())) + 2))}

    def keep_voice(self, key: str, data: bytes):
        """Keep a line's sound for whoever asks for it next; only the latest are kept."""
        with self.cond:
            self.voices[key] = data
            while len(self.voices) > 60:
                self.voices.popitem(last=False)

    def _by(self) -> str:
        """The chat model's name, kept with what it wrote."""
        try:
            return self.sched.model("chat").split("/")[-1]
        except Unavailable:
            return ""

    # -- what may be said --------------------------------------------------------------------------------------------
    def _fit(self, who, to, text, heard=(), plan="", vec=None) -> str:
        """Why a line shouldn't be said, or "" if nothing speaks against it: "again" (it says what its speaker said
        before, or what it has just been told), "worn" (a run of words its speaker has used twice already),
        "plan" (it recites its speaker's plan), "alike" (it means what an earlier line of its speaker meant)."""
        earlier = self.said.get((who, to), ()) if len(text.split()) >= 4 else ()      # “I know.” may be said to the same neighbour another day
        around = self.lately.get(who, ()) if len(text.split()) >= 6 else ()
        if any(same(text, old) for old in list(earlier) + list(heard) + list(around)):
            return "again"
        if (who in self.phrases and self.phrases[who].worn(text)) or self.worn.worn(text):
            return "worn"                          # its own, or one the whole town has worn out
        if plan and len(grams(text) & grams(plan)) >= 2:
            return "plan"
        if vec is None and self.meant.get(who) and len(text.split()) >= 5:
            vec = self._vecs([text], "alike", who)[0]
        if vec and any(likeness(pack(vec), old) >= self.ALIKE for old in self.meant.get(who, ())):
            return "alike"
        return ""

    def _heard(self, who, to, text, vec=None):
        """A line has been said: its speaker won't say it again, and whoever heard it won't pass it on as its own."""
        self.said.setdefault((who, to), collections.deque(maxlen=4)).append(text)
        self.phrases.setdefault(who, Phrases()).add(text)
        self.worn.add(text)
        if len(text.split()) >= 6:         # a short "Thank you." may be said to everyone
            self.lately.setdefault(who, collections.deque(maxlen=10)).append(text)
            if to:
                self.lately.setdefault(to, collections.deque(maxlen=10)).append(text)
        if vec:
            self.meant.setdefault(who, collections.deque(maxlen=30)).append(pack(vec))

    def _vecs(self, texts, purpose="memory", bot="") -> list:
        if "embedding" not in self.sched.roles:
            return [None] * len(texts)
        try:
            return self.sched.embed(texts, purpose=purpose, bot=bot)
        except Unavailable:
            return [None] * len(texts)             # a memory without its embedding is still a memory

    def _mind(self, name, memories) -> str:
        """Memories as a sentence for a prompt."""
        if not memories:
            return ""
        return f" What comes to {name}'s mind: " + " ".join(m["text"] for m in memories)[:700]

    def _think_talk(self, j):
        """A talk, written as one short scene and said line by line: each line is handed on as soon as it is written
        (and spoken, in a town with voices), so the first is heard while the last is still being thought of."""
        a, b, A, B, tick, key, by = j["a"], j["b"], j["A"], j["B"], j["tick"], j["key"], self._by()
        who = {A: (a, b, j["how_a"], j["plan_a"]), B: (b, a, j["how_b"], j["plan_b"])}
        said, script, topic = [], None, j["topic"]
        halt = {"why": ""}
        third = lambda: self._third(j["told"], (A, B))     # whom they talk about, if it is one neighbour: she is “she”, he is “he”

        def take(name, text):                      # one line, as soon as it is written
            me, other, how, plan = who[name]
            text = self._right(text, third(), but=(A, B))
            if not said and me != a and not halt["why"]:
                halt["why"] = "order"              # a talk that doesn't begin with whoever came over isn't this talk
            if not said and topic == "something made" and YOU_MADE.search(text) and not halt["why"]:
                halt["why"] = "whose"              # whoever made the thing asks the other whether it made it: the wrong way round (seen on the device, however the writer is told)
            if len(said) > j["lines"]:
                halt["why"] = "long"               # a model that doesn't stop: the talk was to be this long
            if halt["why"] or (said and said[-1][0] == me):
                return                             # after a line that couldn't be said, nothing follows; and nobody speaks twice in a row
            vec = self._vecs([text], "alike", me)[0] if len(text.split()) >= 5 else None        # what the line means, to tell one that only sounds new
            why = self._fit(me, other, text, heard=[t for _, t in said], plan=plan, vec=vec)
            if why:
                halt["why"] = why
                return
            self._heard(me, other, text, vec)
            said.append((me, text))
            self.writing = other
            self.done.append(dict({"bot": me, "say": text, "to": other, "model": by, "_talk": key, "_n": len(said) - 1}, **({"topic": topic} if len(said) == 1 else {}),
                                  **self._voiced(me, text, how, other)))
        names = {a: A, b: B}
        try:
            self.writing = a
            for again in (False, True):
                if again and len(said) > 1:
                    break                          # that was a talk
                if again and not said:             # nothing could be said of the first try: once more, about something else
                    topic, j["told"], j["lines"] = self._pick(j["cands"], a, b, skip=(topic,))
                halt["why"] = ""
                most = j["lines"] if not self.sched.over_budget(0.7) else 2
                told = j["told"] + self._who_is(j["told"], (A, B))        # whoever else it is about: a she, or a he
                if said:                           # one line, and an answer that couldn't be said (it had been given before): how the talk goes on from there
                    ask = j["scene"] + GOES_ON.format(a=A, b=B, topic=told, said="\n".join(f"{names[me]}: {text}" for me, text in said), n=max(2, most - 1), next=B)
                else:
                    ask = j["scene"] + SCENE.format(a=A, b=B, topic=told, n=most)
                script = Script([A, B])
                self.sched.chat(self._system(), ask, 60 + 32 * j["lines"], purpose="talk", bot=a, on_text=lambda piece: [take(*line) for line in script.feed(piece)])
                for line in script.feed("", end=True):
                    take(*line)
        finally:
            self.writing = None
            if key in self.open_talks:
                self.open_talks[key]["written"] = True
        if not said:
            return                                 # nothing new to say: they stand together without words
        pair = tuple(sorted((a, b)))
        j["topic"] = topic                         # what it was about in the end (a second try is about something else)
        self.topics.setdefault(pair, collections.deque(maxlen=3)).append(topic)
        self.about_last[a] = topic
        came = script.outcome if script and len(said) >= 2 else ""
        if came:
            came = self._right(came, third(), but=(A, B))
            if self.people.get(A) == self.people.get(B) and self.people.get(A) and not self._third(came, (A, B), any_of=True):
                came = _as(came, self.people[A])   # two of a kind and nobody else in it: whoever is meant is one of the two
        if came and (came.endswith("…") or any(same(came, old) for old in self.outcomes) or self.worn.worn(came)):
            came = ""                              # one that was cut off ("Iniwen and Asafi…"), or the same as the talks before it had, is no outcome
        if came:
            self.outcomes.append(came)
        if len(said) >= 2:                         # what the talk did to the two: the model that weighs things says, and the world keeps it
            left = self._judge(j, said)
            aired = {"aired": True} if topic == "a grievance" else {}       # said to the other's face: over, unless it ended in a quarrel (an apology that wasn't taken changes nothing)
            self.done.append(dict({"bot": a, "bond": b, "by": left, "why": came, "model": by, "_talk": key, "_n": len(said)}, **aired))
            if topic == "gossip" and j.get("third") and left > 0.02:      # ill was spoken of a third, and the two got on: the listener thinks a little less of it now
                self.done.append({"bot": b, "bond": j["third"], "by": -0.03, "one": True, "why": f"{A} spoke ill of {self._pro(j['third'])['him']}", "model": by})
        gist = f"We talked ({topic})." + (f" {came}" if came else f" I said: “{said[0][1]}”")
        va, vb = self._vecs([gist, gist], "memory", a)
        self.memory.add(tick, a, "talk", gist, 0.4, b, va)
        self.memory.add(tick, b, "talk", gist if came else f"We talked ({topic}). {A} said: “{said[0][1]}”", 0.4, a, vb)

    def _judge(self, j, said) -> float:
        """How a talk left the two, as a change in how they like each other: asked of the model that weighs things."""
        names = {j["a"]: j["A"], j["b"]: j["B"]}
        text = (f"{j['A']} and {j['B']} live in the same small town. To {j['A']}, {j['B']} is {j['rel_ab']}; to {j['B']}, {j['A']} is {j['rel_ba']}. They have just talked:\n"
                + "\n".join(f"{names[me]}: {line}" for me, line in said))
        ask = {"left": {"type": "choice", "instructions": JUDGE.format(a=j["A"], b=j["B"]), "criteria": dict(LEFT)},
               "row": {"type": "noul", "instructions": ROW.format(a=j["A"], b=j["B"])}, "warm": {"type": "noul", "instructions": WARM}}
        rift = j.get("topic") in RIFTS
        if rift:
            ask["end"] = {"type": "choice", "instructions": ENDED.format(a=j["A"], b=j["B"]), "criteria": dict(ENDS)}
        try:
            out = self.sched.decide(text, ask, purpose="judge", bot=j["a"])
        except Unavailable:
            return 0.0
        closer, apart, row = out["left"].get("closer", 0.0), out["left"].get("apart", 0.0), out["row"].get("yes", 0.0)
        if rift:
            # A talk about a grievance holds an accusation by its nature, so the questions above call most of them a quarrel
            # (seven of eight on the device). What counts is how it ended: settled (two of sixteen scenes read by hand, 0.79 and
            # 0.84; the others 0.40 at the most), in a quarrel (further apart, harsh words, and rather worse than settled), or open.
            end = out.get("end", {})
            if end.get("settled", 0.0) >= 0.6 or (closer >= 0.6 and out["warm"].get("yes", 0.0) >= 0.6):      # settled, or plainly warm and closer ("Let's not be enemies.")
                return 0.1
            if apart >= 0.6 and row >= 0.6 and end.get("worse", 0.0) > end.get("settled", 0.0):
                return -0.15
            return 0.0
        # A quarrel, or a making up, only when two questions agree (probed on the device: quarrels written by hand got "apart" 0.97
        # and "quarrel" 0.72 at the least; of fourteen ordinary talks none reached 0.6 on both). A talk that plainly left them
        # further apart without being one (in a town of eight on the device: four of 59, "apart" 0.80 to 0.89, "quarrel" 0.27 to
        # 0.58) leaves them on bad terms. Anything else moves them a little.
        if apart >= 0.6 and row >= 0.6:
            return -0.15
        if apart >= 0.75 or (apart >= 0.6 and row >= 0.45):
            return -0.08
        if closer >= 0.6 and out["warm"].get("yes", 0.0) >= 0.6:
            return 0.1
        return round(0.05 * (closer - apart), 2)

    def _think_ambition(self, j):
        text = tidy(self._chat(j["sit"] + AMBITION.format(name=j["name"], text=j["text"], **self._pro(j["bot"])), 50, purpose="ambition", bot=j["bot"]), 1, spoken=False)
        if text and text[-1] not in ".!?…”\"'":
            text += "."                    # (a whole sentence the model left without its full stop, not one cut short: on a Tiiny 6 of 22 came so, 2026-12-08)
        if text:
            self.done.append({"bot": j["bot"], "note": text, "kind": "ambition", "model": self._by()})

    def _think_fulfilled(self, j):
        text = aloud(self._chat(j["sit"] + FULFILLED.format(name=j["name"], work=j["work"], **self._pro(j["bot"])), 40, sentences=1, purpose="fulfilled", bot=j["bot"]), j["name"])
        text = self._right(text) if text else text
        if text:
            self._heard(j["bot"], "all", text)
            self.done.append(dict({"bot": j["bot"], "say": text, "to": "all", "topic": j["work"], "model": self._by()}, **self._voiced(j["bot"], text, j.get("how", ""), "all")))

    def _incident(self, state, rules, e, names):
        """An incident (tales.py): what stays with whoever was in it, and the words it asks for."""
        tick, w, n = state["tick"], e["what"], lambda b: names.get(b, "someone")
        mem = lambda bid, text, weight, about=None: self.memory.add(tick, bid, "event", text, weight, about) if bid in state["bots"] else None
        kind = e["kind"]
        speak = lambda bid, what, to="", topic="", **fill: self._add("told", tick, bot=bid, name=engine.anyone(state, bid)["name"], what=what, to=to, topic=topic or kind,
                                                                    sit=self._scene(state, rules, bid), fill=dict(fill, town=self.town, name=engine.anyone(state, bid)["name"], **self._pro(bid)),
                                                                    how=self._how(state, rules, bid)) if engine.anyone(state, bid) else None
        if kind == "bard" and w == "sang":
            for b in e.get("there") or ():
                mem(b, f"{e['name']}, a wandering bard, sang of our town's past by the fire.", 0.6)
            g = engine.anyone(state, e["bot"])
            if g:
                self._add("song", tick, bot=e["bot"], name=g["name"], sit=self._scene(state, rules, e["bot"]), facts=self._history(state, rules), how=self._how(state, rules, e["bot"]))
        elif kind == "peddler" and w == "offers" and engine.anyone(state, e["bot"]):
            speak(e["bot"], "patter", wares=" and ".join(WARE_WORDS.get(x, x) for x in e.get("wares") or ()) or "wares from far away")
        elif kind == "peddler" and w == "bought" and e.get("ware"):
            mem(e["bot"], f"I bought {WARE_WORDS.get(e['ware'], e['ware'])} from {e.get('name') or 'a peddler'} for the town.", 0.6)
        elif kind == "lost" and w == "found":
            kid = e.get("child")
            mem(e["bot"], f"I found {e['name']} in the forest, lost and cold, and brought the child home.", 0.9, kid)
            mem(kid, f"I got lost in the forest, and {n(e['bot'])} found me.", 0.9, e["bot"])
            for p in (state["bots"].get(kid) or {}).get("parents") or ():
                if p != e["bot"]:
                    mem(p, f"My child {e['name']} was lost in the forest; {n(e['bot'])} found {e['name']}.", 0.9, e["bot"])
            if kid in state["bots"]:
                speak(e["bot"], "kid", to=kid, topic="the lost child", child=e["name"], child_him=botlib.pro(state["bots"][kid])["him"])
        elif kind == "lost" and w == "home":
            mem(e["bot"], "I got lost in the forest, and found my way home alone at dawn.", 0.8)
        elif kind == "bear" and w == "driven":
            for b in e.get("by") or ():
                mem(b, "We drove a bear away from the berry bushes, shouting and waving: " + minds._list(n(o) for o in e["by"] if o != b) + " and I.", 0.8)
        elif kind == "bear" and w == "swiped":
            mem(e["bot"], "A bear went for me at the berry bushes when I came too close alone.", 0.8)
        elif kind == "star" and w == "fell":
            for b in e.get("saw") or ():
                mem(b, "I saw a star fall from the sky in the night.", 0.7)
        elif kind == "star" and w == "found":
            mem(e["bot"], "I found the star that fell from the sky: a warm, glittering stone.", 0.9)
            speak(e["bot"], "star", topic="the star", way=e.get("way") or "edge of the town")
        elif kind == "map" and w == "map":
            mem(e["bot"], "I found an old map that shows something out on the land.", 0.7)
        elif kind == "map" and w in ("hoard", "reached"):
            for b in e.get("party") or ():
                mem(b, f"I followed an old map with the others, and we found {e.get('relic') or 'a place nobody knew of'}.", 0.8)
            if w == "hoard":
                speak(e["bot"], "hoard", to="all", topic="the old map", way=e.get("way") or "far side of the land", relic=e["relic"])
        elif kind == "race" and w == "won":
            mem(e["bot"], f"I won the footrace at {e['feast']}.", 0.9)
            for b in e.get("of") or ():
                if b != e["bot"]:
                    mem(b, f"I ran in the footrace at {e['feast']}; {n(e['bot'])} won it.", 0.5, e["bot"])
            speak(e["bot"], "won", to="all", topic="the footrace", feast=e["feast"])
        elif kind == "theft" and w == "missing" and e.get("suspect"):
            for b in e.get("by") or ():
                mem(b, f"Food went missing from the store in the night, and I think {n(e['suspect'])} took it.", 0.6, e["suspect"])
            mem(e["suspect"], "Food went missing from the store, and some in the town think I took it.", 0.8)
        elif kind == "theft" and w == "caught":
            if e.get("bot"):
                mem(e["bot"], f"I kept watch at the store in the night and saw who took the food: {e['thief']}.", 0.8)
            if e.get("suspect"):
                for b in e.get("by") or ():
                    mem(b, f"I wrongly thought {n(e['suspect'])} had taken food from the store: it was {e['thief']}.", 0.7, e["suspect"])
                mem(e["suspect"], f"It was {e['thief']} that took the food from the store, not me.", 0.8)
                speak(e["suspect"], "cleared", to="all", topic="the theft", thief=e["thief"])
        elif kind in ("mice", "blight") and w in ("rid", "stopped"):
            for b in e.get("by") or ():
                mem(b, "I helped rid the store of mice." if kind == "mice" else "I cut out and burnt the berry bushes the blight was on.", 0.5)

    def _scene(self, state, rules, bid) -> str:
        """What a model that writes someone's words reads first: an inhabitant's situation, or who a guest is."""
        if bid in state["bots"]:
            return self._sit(state, rules, bid)
        g = engine.anyone(state, bid)
        return card(g, botlib.stage(g, state["tick"], rules)) + " " + (engine.past_of(state, rules, g) + " " if g.get("past") else "") + minds.when(state, rules) + " " + minds.town_facts(state, rules)

    def _how(self, state, rules, bid):
        who = engine.anyone(state, bid)
        return voice_how(who, botlib.stage(who, state["tick"], rules), self.takes.get(bid, 0)) if who else None

    def _history(self, state, rules) -> str:
        """What a bard hears of a town's past in a day: what it remembers, its years, its works, its dead."""
        out = []
        if state.get("founded"):
            out.append(f"The founders came into the land from {state['founded']['from']} and settled {state['founded']['why']}.")
        for m in engine.moments(state, rules)[1:][-6:]:
            out.append(f"On day {m['t'] // rules['day'] + 1}, {m['why']}.")
        for k, name in sorted((state.get("years") or {}).items(), key=lambda kv: int(kv[0]))[-2:]:
            out.append(f"The town remembers its year {int(k) + 1} as {name}.")
        works = [b["name"] for b in sorted(state["buildings"].values(), key=lambda b: b["id"]) if b["done"] and engine.lives.own_work(rules, b["kind"]) and b.get("name")][:4]
        if works:
            out.append("It has " + minds._list(works) + ".")
        dead = [g["name"] for g in sorted(state["gone"].values(), key=lambda g: (g.get("died") or 0, g["id"])) if g.get("died") is not None][-3:]
        if dead:
            out.append("It remembers its dead: " + minds._list(dead) + ".")
        out.append(f"{len(state['bots'])} live there now.")
        return "\n".join(out)

    def _think_song(self, j):
        text = self.sched.chat(self._system(), j["sit"] + SONG.format(name=j["name"], town=self.town or "the town", facts=j["facts"], **self._pro(j["bot"])), 110, purpose="song", bot=j["bot"])
        song = song_of(text)
        if song:
            self.done.append(dict({"bot": j["bot"], "say": song, "to": "all", "topic": "song", "hold": 36, "model": self._by()}, **self._voiced(j["bot"], song.replace("\n", " "), j.get("how"), "all")))

    def _think_told(self, j):
        ask = j["sit"] + TOLD_WORDS[j["what"]].format(**j["fill"])
        text = aloud(self._chat(ask, 50 if j["what"] == "patter" else 40, sentences=2 if j["what"] == "patter" else 1, purpose=j["what"], bot=j["bot"]), j["name"])
        text = self._right(text) if text else text
        if text:
            self._heard(j["bot"], j.get("to") or None, text)
            self.done.append(dict({"bot": j["bot"], "say": text, "topic": j.get("topic") or "", "model": self._by(), **({"to": j["to"]} if j.get("to") else {})},
                                  **self._voiced(j["bot"], text, j.get("how"), j.get("to") or "")))

    def _think_founding(self, j):
        text = aloud(self._chat(j["sit"] + FOUNDING.format(name=j["name"], side=j["side"], why=j["why"], **self._pro(j["bot"])), 40, sentences=1, purpose="founding", bot=j["bot"]), j["name"])
        text = self._right(text) if text else text
        if text:
            self._heard(j["bot"], "all", text)
            self.done.append(dict({"bot": j["bot"], "say": text, "to": "all", "topic": "the founding", "model": self._by()}, **self._voiced(j["bot"], text, j.get("how", ""), "all")))

    def _think_found(self, j):
        ask = j["sit"] + FOUND.format(name=j["name"], what=j["what"])
        text = aloud(self._chat(ask, 35, sentences=1, purpose="found", bot=j["bot"]), j["name"])
        if text and any(same(text, old) for old in self.founded):      # what another founder said of its site, word for word: once more
            text = aloud(self._chat(ask + OTHER, 35, sentences=1, purpose="found", bot=j["bot"]), j["name"])
            if any(same(text, old) for old in self.founded):
                return
        text = self._right(text)
        if text and not self._fit(j["bot"], None, text):
            self.founded.append(text)
            self._heard(j["bot"], None, text)
            self.done.append(dict({"bot": j["bot"], "say": text, "model": self._by()}, **self._voiced(j["bot"], text, j.get("how", ""))))

    def _think_bio(self, j):
        text = whole(tidy(self.sched.chat(self._teller(), BIO.format(about=j["about"], age=j["age"], name=j["name"], **self._pro(j["bot"])), 60, purpose="bio", bot=j["bot"]), 1, spoken=False))
        text = self._right(text, j["name"])
        if text:
            self.done.append({"bot": j["bot"], "bio": text, "model": self._by()})

    def _year_facts(self, state, rules, n, names) -> list:
        """What the town remembers of a year that has ended, as plain sentences for the chronicler who names it."""
        day = rules["day"]
        span = engine.year_days(rules) * day
        start, end = n * span, (n + 1) * span - 1
        facts = [f"{m['why'][:1].upper()}{m['why'][1:]} (day {m['t'] // day + 1})." for m in engine.moments(state, rules) if start <= m["t"] <= end]
        ev = self.record.events(start, end, kinds=["born", "died", "wed", "calamity", "built", "joined", "elected"], limit=3000)
        count = collections.Counter(e["k"] for e in ev)
        if count["born"]:
            facts.append(f"{count['born']} {'child was' if count['born'] == 1 else 'children were'} born.")
        dead = [e["name"] for e in ev if e["k"] == "died"]
        if dead:
            facts.append(f"{minds._list(dead[:4])}{f' and {len(dead) - 4} more' if len(dead) > 4 else ''} died.")
        for e in [e for e in ev if e["k"] == "wed" and not e.get("quiet")][:3]:
            facts.append(f"{names.get(e['bot'], 'someone')} and {names.get(e['other'], 'someone')} were wed.")
        for e in [e for e in ev if e["k"] == "calamity"][:3]:
            facts.append(f"A {e['kind']} came over the town (day {e['t'] // day + 1}).")
        if count["joined"]:
            facts.append(f"{count['joined']} {'stranger was' if count['joined'] == 1 else 'strangers were'} taken in.")
        if count["built"]:
            facts.append(f"{count['built']} {'building was' if count['built'] == 1 else 'buildings were'} finished.")
        return facts[:10] or ["The days went by much as before."]

    def _think_year(self, j):
        """The chronicler names a year that has ended; a name that isn't one ("the year of …") gives way to the plain one."""
        name = year_words(self.sched.chat(self._teller(), YEAR.format(n=j["n"] + 1, town=j["town"], facts="\n".join("- " + f for f in j["facts"])), 24, purpose="year"))
        if name:
            self.done.append({"year": j["n"], "name": name, "model": self._by()})

    def paints(self, seasons=False) -> str:
        """The picture model the town paints with: "" where the Tiiny has none (or, `seasons`, where the paintings at
        the end of each season are switched off)."""
        return "" if seasons and not self.record.setting("paint", True) else getattr(self.sched, "paints", "") or ""

    def _painter(self, state, rules):
        """Who paints next: of the grown-ups who are well, whoever has painted least, the most curious first."""
        well = [b for b in engine.grown(state, rules) if not b.get("ill") and not b.get("guest")]
        done = collections.Counter(e["bot"] for e in self.record.events(0, state["tick"], kinds=["painted"], limit=400))
        return min(well, key=lambda b: (done[b["id"]], -b["traits"]["curious"], b["id"])) if well else None

    def _paint(self, state, rules, when) -> bool:
        rule, who = engine.culture(state, rules), self._painter(state, rules)
        if not rule or not who or any(j["kind"] == "paint" for _, _, j in self.jobs) or self.painting:
            return False
        self._add("paint", state["tick"], bot=who["id"], name=who["name"], sit=self._sit(state, rules, who["id"]), town=state["name"], view=town_view(state, rules),
                  when=when, rule=dict(rule["paint"]))
        return True

    def paint_now(self, state, rules) -> str:
        """A painting of the town, asked for by whoever watches it: "" when one of them goes to paint it, else why not."""
        if not engine.culture(state, rules):
            return "This town has no paintings."
        if getattr(self.sched, "paints", "") is None:
            return "The town has not reached the Tiiny yet: a painting can be asked for once it has."
        if not self.paints():
            return self.sched.lacks.get("picture") or "The Tiiny has no picture model (one of the “Text-to-Image” kind, such as Z-Image-Turbo)."
        if self.painting or any(j["kind"] == "paint" for _, _, j in self.jobs):
            return "A painting is on its way already."
        season = engine.clock(state, rules)["season"]
        return "" if self._paint(state, rules, f"a {season} day") else "Nobody is well enough to paint just now."

    def _think_paint(self, j):
        """One of them paints the town: the chat model says what is in the picture as that one would paint it, and the
        picture model paints it. The town stands still meanwhile (minds.OnTiiny.pending): measured on a Tiiny, the
        town's decisions took 9 to 10 s instead of 0.3 while a picture was being painted."""
        self.painting = {"bot": j["bot"], "name": j["name"], "since": time.time()}
        try:
            words = self._right(tidy(self.sched.chat(self._system(), j["sit"] + PAINT.format(when=j["when"], name=j["name"], town=j["town"], view=j["view"], **self._pro(j["bot"])),
                                                     90, purpose="paint", bot=j["bot"]), 2), but=(j["name"],))
            if not words:
                self.paint_why = "The chat model found no words for the picture."
                return
            rule = j["rule"]
            with_ = self.sched.paints or self.sched.painter()
            data = self.sched.paint(rule["style"].format(what=words), rule["width"], rule["height"], bot=j["bot"])
            n = self.record.keep_picture(self.tick, j["bot"], with_, data)
            self.done.append({"bot": j["bot"], "painted": n, "words": words, "with": schedlib.short(with_), "when": j["when"], "model": self._by()})
            self.paint_why = ""
        except Unavailable as e:
            self.paint_why = str(e)
            if e.kind in ("busy", "loading", "off", "locked", "login"):
                raise                                  # (asked again once the Tiiny is back)
        finally:
            self.painting = None

    def _think_chronicle(self, j):
        ask = CHRONICLE.format(day=j["day"] + 1, town=j["town"], season=j["season"], facts="\n".join("- " + f for f in j["facts"]))
        text = self._right(whole(tidy(self.sched.chat(self._teller(), ask, 140, purpose="chronicle"), 3, most=600, spoken=False)))
        if text:
            self.done.append({"chronicle": text, "day": j["day"], "model": self._by()})

    def _think_saga(self, j):
        ask = SAGA.format(name=j["name"], facts="\n".join("- " + f for f in j["facts"]))
        text = self._right(whole(tidy(self.sched.chat(self._teller(), ask, 130, purpose="saga", bot=j["bot"]), 3, most=560, spoken=False)), j["name"])
        if text:
            self.done.append({"bot": j["bot"], "note": text, "kind": "story", "model": self._by()})

    def _subject(self, text):
        if text not in self.subjects:
            vec = self._vecs([text], "recall")[0]
            if vec is None:
                return None
            self.subjects[text] = vec
        return self.subjects[text]

    def _think_plan(self, j):
        bid, name, tick = j["bot"], j["name"], j["tick"]
        mems = self.memory.recent(bid, tick, limit=1, kinds=["reflection"]) + self.memory.recent(bid, tick, limit=2, kinds=["talk"])       # yesterday's thought, and what was agreed on
        vec = self._subject(SUBJECT)
        mems += self.memory.recall(bid, tick, vec, k=1, skip={m["text"] for m in mems}) if vec else []
        was = f" Until now {name} had this in mind: “{j['old']}” That was then." if j.get("old") else ""
        menu, own = j.get("menu") or "rest", self._pro(bid)
        ask = j["sit"] + was + self._mind(name, mems) + (NEXT.format(name=name, what=j["after"], menu=menu, **own) if j.get("after") else PLAN.format(name=name, menu=menu, **own))
        again = lambda text: bool(j.get("old")) and (same(text, j["old"]) or len(grams(text) & grams(j["old"])) >= 3)
        text = self._chat(ask, 50, 1, purpose="plan", bot=bid)
        if text.startswith(name + " "):                             # told about it ("Zulo wants to …") instead of in its own words: once more
            text = self._chat(ask + MINE.format(**own), 50, 1, purpose="plan", bot=bid)
            if text.startswith(name + " "):
                return
        if text and again(text):                                    # the old plan again: once more, and else it keeps the old one
            text = self._chat(ask + OTHER, 50, 1, purpose="plan", bot=bid)
            if again(text):
                return
        if text and any(same(text, o) for o in j.get("others") or ()):      # word for word what a neighbour has set out to do: once more, and then it stands
            other = self._chat(ask + OTHER, 50, 1, purpose="plan", bot=bid)
            if other and not other.startswith(name + " ") and not again(other):
                text = other
        if text:
            text = self._right(text)
            self.done.append({"bot": bid, "goal": text, "model": self._by()})
            self.memory.add(tick, bid, "plan", text, 0.3, "", self._vecs([text], "memory", bid)[0])

    def _think_reflect(self, j):
        bid, name, tick = j["bot"], j["name"], j["tick"]
        talks = self.memory.recent(bid, tick, limit=3, kinds=["talk"], since=j["today"])[::-1]
        said = (" From today's talks: " + " ".join(m["text"] for m in talks)[:600]) if talks else ""
        thinks = "".join(THINKS.format(name=name, who=w, who_he=self._pro(w)["he"]) for w in j.get("who", []))
        raw = self.sched.chat(self._system(), j["sit"] + REFLECT.format(name=name, doings=j["doings"], talks=said, angle=j.get("angle") or ANGLES[0].format(name=name), thinks=thinks, **self._pro(bid)),
                              70 + 30 * len(j.get("who", [])), purpose="reflect", bot=bid)
        lines = [l.replace("*", "").strip() for l in str(raw or "").split("</think>")[-1].splitlines() if l.strip()]
        about = lambda l, w: bool(re.match(r"^[-–• “\"]*" + re.escape(w) + r"(?::|’s\s|'s\s|\s)", l))
        own = [l for l in lines if not any(about(l, w) for w in j.get("who", []))]
        text = self._right(tidy(" ".join(own), 2))
        two = re.split(r"(?<=[.!?…])\s+", text)
        if len(two) == 2 and same(*two):           # the same sentence twice (seen on the device) is said once
            text = two[0]
        if text:
            self.done.append({"bot": bid, "note": text, "kind": "reflection", "model": self._by()})
            self.memory.add(tick, bid, "reflection", text, 0.8, "", self._vecs([text], "memory", bid)[0])
        for w in j.get("who", []):                 # what it thinks of whoever it dealt with most: kept, and told the next time the two talk
            opinion = self._right(self._opinion([l for l in lines if about(l, w)], w), w)
            if opinion and j.get("ids", {}).get(w):
                self.opined.add(opinion.replace(w, "", 1))
                self.memory.add(tick, bid, "opinion", opinion, 0.6, j["ids"][w])
                lean = self._lean(name, w, opinion, bid)
                self.done.append(dict({"bot": bid, "note": opinion, "kind": "opinion:" + j["ids"][w], "model": self._by()}, **({} if lean is None else {"lean": lean})))

    IS = re.compile(r"^(?:an?|the|too|very|so|not|no|quite|rather|more|less)$|(?:ous|less|ss|ful|ish|ive|ent|ant|ble)$", re.I)      # how a remark begins that lacks its “is”
    DOES = re.compile(r"^(?:still|always|never|often|sometimes|only|just|rarely|hardly|also)$|[^s]s$", re.I)                        # and one that begins with what someone does

    def _opinion(self, lines, who: str) -> str:
        """What a model wrote as someone's view of `who`, as one sentence that begins with that name; "" when there is
        none, when it speaks to `who` instead of about it, or when it is what was thought of someone before."""
        spoken = lambda t: bool(re.search(r"\b(?:you|your|yours|yourself|we|us|our)\b", t, re.I) or re.search(r"\b(?:I|I’m|I'm)\b", t))      # words to someone, not about someone
        for line in lines[::-1]:
            line = line.lstrip("-–• ").strip("“”\" ")
            if spoken(line):
                return ""
            if line.startswith(who + ":"):         # written as a note: "Yorka: works alone", "Yorka: It is slow", "Yorka: A good neighbour"
                rest = line.partition(":")[2].strip().strip("“”\" ")
                first = (rest.split() or [""])[0].strip(",.;")
                if re.match(r"^(?:she|he|it)\b", rest, re.I):      # "Yorka: She is slow" → "Yorka is slow"
                    line = who + rest[len(rest.split()[0]):]
                elif rest.startswith(who):
                    line = rest
                elif self.DOES.search(first) and not self.IS.search(first):
                    line = f"{who} {rest[:1].lower()}{rest[1:]}"
                else:
                    line = f"{who} is {rest[:1].lower()}{rest[1:]}"
            text = whole(tidy(line, 1, 160, spoken=False))
            if not text or self.opined.worn(text.replace(who, "", 1)):          # (the name is not what makes two views alike)
                return ""
            return text
        return ""

    def _lean(self, name: str, who: str, opinion: str, bot: str = ""):
        """How what one thinks of another sits with it, from fond (1) to cross (-1): asked of the model that weighs things.
        None when it can't be asked."""
        ask = {"q": {"type": "choice", "instructions": LEAN.format(name=name, who=who), "criteria": {k: v.format(who=who, **self._pro(name)) for k, v in FEELS.items()}}}
        try:
            out = self.sched.decide(f"{name} and {who} live in the same small town. What {name} thinks of {who}: {opinion}", ask, purpose="judge", bot=bot)["q"]
        except Unavailable:
            return None
        return round(out.get("fond", 0.0) - out.get("cross", 0.0), 2)

    def _think_assembly(self, j):
        """The assembly, put into words: the proposal, said aloud to everyone; how each of those who came votes; what a
        few of them call out about it, each on the side its vote has put it on (the code says who speaks and for what:
        the writer only finds the words); and then the count. Every line goes out as soon as it is written."""
        key, bid, name, by, n = j["key"], j["bot"], j["name"], self._by(), itertools.count()
        try:
            for kid in j.get("shown") or []:           # first, whoever has a newborn shows it to the town and says its name
                said = aloud(self._chat(kid["sit"] + PRESENT.format(name=kid["by_name"], child=kid["child"], kid=kid["kid"], kid_his=kid["kid_his"], **self._pro(kid["by"])),
                                        35, sentences=1, purpose="present", bot=kid["by"]), kid["by_name"])
                if said and kid["child"] in said:
                    self.done.append(dict({"bot": kid["by"], "say": said, "to": "all", "model": by, "_meet": key, "_n": next(n)}, **self._voiced(kid["by"], said, kid["how"], "all")))
            if j.get("dispute"):
                self._dispute(j, n)
                return
            if j.get("stranger"):
                self._stranger(j, n)
                return
            if j.get("election"):
                self._election(j, n)
                return
            own = self._floor(key, "motion", by=j.get("led_name", "")) if j.get("led") else None
            own = " ".join(str(own or "").split())[:140]
            if own:                                    # whoever leads one of them proposes a custom in their own words: that one says it, and the others answer as to any proposal
                was = {"id": bid, "name": name}
                bid, name = j["led"], j["led_name"]
                j["voters"] = [v for v in j["voters"] if v["id"] != bid]
                j["how"] = j.get("led_how") or j["how"]
            pick, offer = None, j.get("offers") or []
            if own:
                offer = []
            if offer and offer[0].get("first") and len(offer) == 1:        # the evening has a matter of its own: that is what is proposed
                pick = offer[0]
            elif offer and offer[0].get("first"):      # ... or several to choose from (the great works a city could build): which of them is the proposer's choice
                crit = {o["id"]: o["gist"] for o in offer}
                odds = self.sched.decide(j["asked"], {"q": {"type": "choice", "instructions": minds.WHICH_CUSTOM.format(name=name, **self._pro(bid)), "criteria": crit}}, purpose="propose", bot=bid)["q"]
                chosen = minds.draw({k: v for k, v in (odds or {}).items() if k in crit}, j["bold"], self.rng)
                pick = next((o for o in offer if o["id"] == chosen), offer[0])
            elif offer:                                # the world has customs on offer tonight that would change something: which of them, or one of its own making, is the proposer's choice
                crit = dict({o["id"]: o["gist"] for o in offer}, own=minds.OWN_CUSTOM.format(**self._pro(bid)))
                odds = self.sched.decide(j["asked"], {"q": {"type": "choice", "instructions": minds.WHICH_CUSTOM.format(name=name, **self._pro(bid)), "criteria": crit}}, purpose="propose", bot=bid)["q"]
                chosen = minds.draw({k: v for k, v in (odds or {}).items() if k in crit}, j["bold"], self.rng)
                pick = next((o for o in offer if o["id"] == chosen), None)
            if pick and pick.get("name"):              # a name for whoever watches over the town: the proposer's own, where the writer finds one that can stand
                given = engine.whose_name(named(self._chat(j["sit"] + WHOSE.format(name=name), 10, sentences=1, purpose="name", bot=bid)))
                given = "the " + given[4:] if given.lower().startswith("the ") else given
                if given:
                    pick = dict(pick, name=given, **{w: pick[w].replace(pick["name"], given) for w in ("gist", "text", "does")})
            if pick and pick.get("carve"):             # words for the town's stone: the proposer's own, where the writer finds a line that can stand; else the plain ones
                line = carved_line(self._chat(j["sit"] + CARVE.format(name=name, why=pick["why"], day=pick["on"], **self._pro(bid)), 40, sentences=1, purpose="carve", bot=bid))
                if line:
                    pick = dict(pick, gist=pick["gist"].replace(pick["carve"], line), text=pick["text"].replace(pick["carve"], line), carve=line, line=line)
            if pick and pick.get("carve"):
                text = pick["text"]                    # (said as it is: the line is the proposal)
                j["proposed"] = pick
            elif pick:                                 # the writer finds the proposer's words for it; if it finds none that say it, the plain ones stand
                ask = CUSTOM_DROP.format(name=name, was=pick["was"], **self._pro(bid)) if pick.get("drop") else CUSTOM_OF.format(name=name, gist=pick["gist"], **self._pro(bid))
                text = own_words(self._chat(j["sit"] + ask, 40, sentences=1, purpose="custom", bot=bid), pick)
                if pick.get("name") and pick["name"].lower() not in text.lower():
                    text = pick["text"]                # (the name it proposes has to be in what it says)
                j["proposed"] = pick
            elif own:
                text = own
            else:
                ask = j["sit"] + CUSTOM.format(name=name)
                text = self._chat(ask, 40, sentences=1, purpose="custom", bot=bid)
                stale = lambda t: any(echoes(t, old) for old in j["customs"]) or bool(self.moulds.worn(t))
                if stale(text):                        # the town has that one, or nearly, or it is in the mould of the ones before it: once more, told which turns of phrase to do without
                    worn = self.moulds.turns(text)[:2]
                    text = self._chat(ask + OTHER + (" Without the words " + minds._list(f"“{w}”" for w in worn) + "." if worn else ""), 40, sentences=1, purpose="custom", bot=bid)
                if not text.startswith("We") or not WHOLE.search(text) or stale(text):
                    return                             # no rule, one cut off in the middle, one the town has, or one more in the old mould: nothing is proposed tonight
                self.moulds.add(text)
            self.done.append(dict({"bot": bid, "say": text, "to": "all", "model": "you" if own else by, "_meet": key, "_n": next(n)}, **self._voiced(bid, text, j["how"], "all")))
            yes, no, sure = [bid], [], {}
            try:
                for v in j["voters"]:
                    if v["id"] == j.get("led"):        # the one whoever watches the town leads: its vote is theirs, if they give it while the town waits
                        mine = self._floor(key, "vote", text=text, by=name)
                        if mine is not None:
                            (yes if mine else no).append(v["id"])
                            sure[v["id"]] = 0.5
                            continue
                    ask = {"q": {"type": "noul", "instructions": minds.vote_words(pick, name, v["rel"], v["name"], text) if pick else VOTE.format(p=name, rel=v["rel"], text=text, name=v["name"])}}
                    p = minds.for_it(pick, self.sched.decide(v["sit"], ask, purpose="vote", bot=v["id"])["q"].get("yes", 0.5))
                    (yes if self.rng.random() < p else no).append(v["id"])
                    sure[v["id"]] = abs(p - 0.5)
                self._debate(j, text, {v["id"]: v["id"] in yes for v in j["voters"] if v["id"] in sure}, sure, n)
            except Unavailable:
                pass                                   # the Tiiny has fallen silent: whoever has voted has voted, and that is counted
            self.done.append(dict({"bot": bid, "custom": text, "yes": yes, "no": no, "model": "you" if own else by, "_meet": key, "_n": next(n)},
                                  **({"drop": pick["drop"]} if pick and pick.get("drop") else {"law": pick["law"]} if pick else {}),
                                  **({"name": pick["name"]} if pick and pick.get("name") else {}), **({"line": pick["line"]} if pick and pick.get("line") else {})))
        finally:
            if self.assembling == key:
                self.assembling = None

    def _stranger(self, j, n):
        """A stranger asks the town whether to stay: what it says for itself; how each of those who stand there answers
        (asked of the model that weighs things, each with what it knows and how it feels); what a few of them call
        out; and the count. If nobody could be asked, the world lets them answer by who they are."""
        s, by, key, gid, name = j["stranger"], self._by(), j["key"], j["bot"], j["name"]
        p, past = self._pro(gid), (" " + s["past"] if s["past"] else "")
        own = " ".join(str(self._floor(key, "plea", by=name) or "").split())[:200] if j.get("yours") else ""
        said = own or aloud(self._chat(s["scene"] + PLEA.format(name=name, town=self.town or "the town", past=past, **p), 60, sentences=2, purpose="plea", bot=gid), name)
        if said:
            self._heard(gid, "all", said)
            self.done.append(dict({"bot": gid, "say": said, "to": "all", "model": "you" if own else by, "_meet": key, "_n": next(n)}, **self._voiced(gid, said, j["how"], "all")))
        yes, no, sure = [], [], {}
        try:
            for v in j["voters"]:
                if v["id"] == j.get("led"):
                    mine = self._floor(key, "vote", text=f"{name} asks to stay and live here.", by=name)
                    if mine is not None:
                        (yes if mine else no).append(v["id"])
                        sure[v["id"]] = 0.5
                        continue
                ask = {"q": {"type": "noul", "instructions": minds.ADMIT.format(g=name, g_he=p["he"], g_him=p["him"], past=past, room=s["room"], name=v["name"])}}
                odds = self.sched.decide(v["sit"], ask, purpose="vote", bot=v["id"])["q"].get("yes", 0.5)
                (yes if self.rng.random() < odds else no).append(v["id"])
                sure[v["id"]] = abs(odds - 0.5)
            self._debate(j, said or f"{name} asks to stay.", {v["id"]: v["id"] in yes for v in j["voters"] if v["id"] in sure}, sure, n)
        except Unavailable:
            pass                                   # the Tiiny has fallen silent: whoever has answered has answered
        if sure:
            self.done.append({"admit": gid, "yes": yes, "no": no, "model": by, "_meet": key, "_n": next(n)})

    def _election(self, j, n):
        """The town fills an office: each of the two who stand for it says in a sentence why it should be the one; every
        other grown one who stands there is asked of the model that weighs things whom it is for (told how it stands to
        each, and what each has done); and then the count. The two are each for themselves."""
        e, by, key = j["election"], self._by(), j["key"]
        for c in (e["a"], e["b"]):
            said = aloud(self._chat(c["sit"] + SPEECH.format(office=e["name"], task=e["task"], name=c["name"], other=c["other"], record=c["for"], **self._pro(c["id"])), 40, sentences=1, purpose="stand", bot=c["id"]), c["name"])
            said = self._right(said, but=(c["name"], c["other"])) if said else said
            if said:
                self._heard(c["id"], "all", said)
                self.done.append(dict({"bot": c["id"], "say": said, "to": "all", "model": by, "_meet": key, "_n": next(n)}, **self._voiced(c["id"], said, c["how"], "all")))
        for_a, for_b = [e["a"]["id"]], [e["b"]["id"]]
        try:
            for v in j["voters"]:              # (each is asked both ways round, in one request: see minds.both_ways)
                told = {c["id"]: f"{c['name']}, who is {v['rel'][c['id']]} to {v['name']}: {c['for']}" for c in (e["a"], e["b"])}
                got = self.sched.decide(v["sit"], minds.both_ways(minds.ELECT.format(office=e["name"], task=e["task"], name=v["name"]), told), purpose="elect", bot=v["id"])
                (for_a if self.rng.random() < minds.share_for(got, e["a"]["id"], e["b"]["id"]) else for_b).append(v["id"])
        except Unavailable:
            pass                                   # the Tiiny has fallen silent: whoever has answered has answered, and that is counted
        self.done.append({"elect": e["office"], "a": e["a"]["id"], "b": e["b"]["id"], "for": for_a, "against": for_b, "model": by, "_meet": key, "_n": next(n)})

    def _dispute(self, j, n):
        """Two who are sore at each other have it out before the whole town. How it ends was settled when the assembly
        opened (by who they are, and chance): the writer finds what they say."""
        d, by, spoke = j["dispute"], self._by(), []
        names = [d["A"], d["B"]]
        sexes = [self.sexes.get(d["a"]), self.sexes.get(d["b"])]
        who_is = " (" + ", ".join(f"{nm} is a {sx}" for nm, sx in zip(names, sexes) if sx) + ".)" if any(sexes) else ""
        ask = "\n".join(d["cards"]) + DISPUTE.format(a=d["A"], b=d["B"], why=d["why"], who_is=who_is, n=4 if d["ends"] == "settled" else 3,
                                                     how=SETTLED[d["ends"]].format(a=d["A"], b=d["B"], a_he=d["a_he"], b_he=d["b_he"]))
        ids = {d["A"]: d["a"], d["B"]: d["b"]}

        def take(who, words):
            words = self._right(words, but=tuple(names))
            if not words or len(spoke) >= 4 or (spoke and spoke[-1][0] == who) or any(same(words, old) for _, old in spoke):
                return
            spoke.append((who, words))
            self._heard(ids[who], "all", words)
            self.done.append(dict({"bot": ids[who], "say": words, "to": "all", "model": by, "_meet": j["key"], "_n": next(n)}, **self._voiced(ids[who], words, d["how"][ids[who]], "all")))
        script = Script(names)
        self.sched.chat(self._system(), ask, 150, purpose="dispute", bot=d["a"], on_text=lambda piece: [take(*line) for line in script.feed(piece)])
        for line in script.feed("", end=True):
            take(*line)

    def _gathered(self, state, rules, e):
        """A feast has begun, or a burial: one of those who stand there says a few words to everyone."""
        tick, meet = state["tick"], state.get("assembly")
        stage = lambda bot: botlib.stage(bot, tick, rules)
        there = [state["bots"][k] for k in e.get("there", []) if k in state["bots"] and stage(state["bots"][k]) != "child"]
        if not meet or not there or self.sched.over_budget():
            return
        how = lambda bot: voice_how(bot, stage(bot), self.takes.get(bot["id"], 0))
        if e["k"] == "feast" and all(k in state["bots"] for k in e.get("wedding") or ("",)):      # a wedding: the two say their vows to each other, one after the other
            a, b = (state["bots"][k] for k in e["wedding"])
            self.assembling = meet["t"]
            self._add("vows", tick, key=meet["t"], bot=a["id"], name=a["name"], sit=self._sit(state, rules, a["id"]), how=how(a),
                      other=b["id"], other_name=b["name"], other_sit=self._sit(state, rules, b["id"]), other_how=how(b))
            return
        if e["k"] == "feast":      # whoever likes company best, of three, by chance
            keen = sorted(there, key=lambda b: (-b["traits"]["sociable"], b["id"]))[:3]
            who = keen[self.rng.next() % len(keen)]
            name = e["name"]
            why = next((text for word, text in FEASTS.items() if word in name), "")
            if "new" in name:
                why = FEASTS["new"].format(age=engine.age_name(state, rules, True))
            own = next((f for f in state.get("own_feasts") or [] if name.startswith(f["name"])), None)
            if own:                                # a feast of the town's own: what it is kept for (on a day of the world's own feasts, that one too)
                why = OWN_FEAST.format(why=own["why"]) + why
            self.assembling = meet["t"]
            self._add("toast", tick, key=meet["t"], bot=who["id"], name=who["name"], sit=self._sit(state, rules, who["id"]), feast=name, why=why, how=how(who),
                      song=self._song_for(state, rules, name, who, there, how))
            return
        dead = next((state["gone"][d] for d in e.get("dead", []) if d in state["gone"]), None)
        if not dead:
            return
        kin = lambda b: (dead["id"] in (b.get("parents") or ()), b["id"] in (dead.get("parents") or ()), b["bonds"].get(dead["id"], {}).get("l", 0), b["id"])
        who = max(there, key=kin)
        p = botlib.pro(dead)
        rel = (f"{dead['name']}'s child" if kin(who)[0] else f"{dead['name']}'s {'mother' if who.get('sex') == 'she' else 'father' if who.get('sex') == 'he' else 'parent'}" if kin(who)[1]
               else f"who was close to {dead['name']}" if kin(who)[2] > 0.4 else f"who knew {dead['name']} as a neighbour")
        from . import story
        deeds = story.life(self.record, dead["id"], tick)["deeds"]
        bio = next((x["text"] for x in reversed(self.record.events(0, tick, kinds=["bio"], bot=dead["id"], own=True, limit=20))), "")
        facts = (f" {bio}" if bio else "") + f" In {p['his']} life {p['he']} worked {deeds['shifts']} shifts on the town's buildings, finished {deeds['built']} of them, and had {deeds['children']} children." \
            if deeds["shifts"] or deeds["built"] or deeds["children"] else (f" {bio}" if bio else "")
        self.assembling = meet["t"]
        self._add("eulogy", tick, key=meet["t"], bot=who["id"], name=who["name"], sit=self._sit(state, rules, who["id"]), dead=dead["name"], dead_him=p["him"], why=dead["why"],
                  days=(dead["died"] - dead["born"]) // rules["day"], facts=facts, rel=rel, how=how(who))

    def _think_wish(self, j):
        """Someone asks whoever watches over the town for something, aloud: the words for it. (The wish itself is the
        world's: it stands, and can be answered, whether words are found for it or not.)"""
        whom = j["someone"] if j["named"] else "who that is"
        self._spoken(j, WISH.format(name=j["name"], where=j["where"], someone=j["someone"] + (", as the town calls whoever watches over it," if j["named"] else ""), whom=whom, what=j["what"],
                                    **self._pro(j["bot"])), "wish", 45, 2, "a wish")

    def _think_thanks(self, j):
        self._spoken(j, THANKS.format(name=j["name"], someone=j["someone"], what=j["what"], came=j["came"], **self._pro(j["bot"])), "thanks", 30, 1, "thanks for it")

    def _spoken(self, j, ask, purpose, tokens, sentences, topic):
        """Words said aloud to someone who is not there to be seen: written, put right, and said where the speaker stands."""
        text = aloud(self._chat(j["sit"] + ask, tokens, sentences=sentences, purpose=purpose, bot=j["bot"]), j["name"])
        text = self._right(text, but=(j["name"],)) if text else text
        if addressed(text, j["name"]) and not any(same(text, old) for old in self.said.get((j["bot"], None), ())):
            self._heard(j["bot"], None, text)
            self.done.append(dict({"bot": j["bot"], "say": text, "topic": topic, "model": self._by()}, **self._voiced(j["bot"], text, j.get("how", ""))))

    def _think_toast(self, j):
        n = itertools.count()
        try:
            self._aloud_line(j, TOAST.format(feast=j["feast"], why=j["why"], name=j["name"], **self._pro(j["bot"])), "toast", 60, n=n)
            if j.get("song"):
                self._sing(j["song"], j["key"], n)
        finally:
            if self.assembling == j["key"]:
                self.assembling = None

    def _song_for(self, state, rules, feast, toaster, there, how):
        """What is sung at a feast (engine 28): an older verse of the town's song again, and a new one about what has
        happened since the feast before (its chronicle), by one of those who like company and are curious; None where
        the town keeps no song."""
        if not engine.culture(state, rules):
            return None
        tick = state["tick"]
        pool = [b for b in there if b["id"] != toaster["id"]] or there
        keen = sorted(pool, key=lambda b: (-(b["traits"]["sociable"] + b["traits"]["curious"]), b["id"]))[:3]
        who = keen[self.rng.next() % len(keen)]
        verses = [v["text"] for v in self.record.events(0, tick, kinds=["verse"], limit=300) if v.get("text")]
        before = self.record.events(0, tick - 1, kinds=["feast"], limit=1)
        told = [c["text"] for c in self.record.events(before[-1]["t"] if before else 0, tick, kinds=["chronicle"], limit=3) if c.get("text")]
        return {"bot": who["id"], "name": who["name"], "sit": self._sit(state, rules, who["id"]), "how": how(who), "feast": feast,
                "happened": " ".join(told) or "the days went by much as before.", "last": verses[-1] if verses else "",
                "old": verses[self.rng.next() % len(verses)] if verses else ""}

    def _sing(self, s, key, n):
        """The town's song at a feast: an older verse sung again (nothing new is written for it), then a new verse, if
        the writer finds two lines that are one."""
        if s["old"]:
            self.done.append(dict({"bot": s["bot"], "say": s["old"], "to": "all", "topic": "song", "_meet": key, "_n": next(n)}, **self._voiced(s["bot"], s["old"], s["how"], "all")))
        last = f" The verse before went: “{s['last'].replace(chr(10), ' / ')}”." if s["last"] else ""
        ask = s["sit"] + VERSE.format(feast=s["feast"], name=s["name"], happened=s["happened"], last=last, **self._pro(s["bot"]))
        text = verse_of(self.sched.chat(self._system(), ask, 70, purpose="verse", bot=s["bot"]))
        if text and not any(same(text, v) or echoes(text, v) for v in (s["old"], s["last"]) if v):
            self.done.append(dict({"bot": s["bot"], "say": text, "to": "all", "topic": "verse", "model": self._by(), "_meet": key, "_n": next(n)}, **self._voiced(s["bot"], text, s["how"], "all")))

    def _think_vows(self, j):
        """Two who are wed say their vows: one sentence each, the second hearing the first."""
        try:
            first = ""
            for who, name, sit, how, other, oname in ((j["bot"], j["name"], j["sit"], j["how"], j["other"], j["other_name"]),
                                                      (j["other"], j["other_name"], j["other_sit"], j["other_how"], j["bot"], j["name"])):
                heard = f" {oname} has just said to {name}: “{first}”" if first else ""
                ask = VOWS.format(name=name, other=oname, other_him=self._pro(other)["him"], **self._pro(who)).replace(" What does", heard + " What does", 1)
                if first:                  # (on a Tiiny the second once said the first one's vow again, word for word)
                    ask += f" In {self._pro(who)['his']} own words: not what {oname} said."
                text = ""
                for _ in range(2):
                    text = aloud(self._chat(sit + ask, 40, sentences=1, purpose="vows", bot=who), name)
                    text = self._right(text, but=(name, oname)) if text else text
                    if not (first and text and (same(text, first) or echoes(text, first))):
                        break
                    text = ""              # the same vow again: asked once more, or none
                if text and not any(same(text, old) for old in self.said.get((who, "all"), ())):
                    self._heard(who, "all", text)
                    self.done.append(dict({"bot": who, "say": text, "to": "all", "topic": "a vow", "model": self._by(), "_meet": j["key"], "_n": 0 if not first else 1},
                                          **self._voiced(who, text, how, "all")))
                    first = first or text
        finally:
            if self.assembling == j["key"]:
                self.assembling = None

    def _think_eulogy(self, j):
        self._aloud(j, EULOGY.format(dead=j["dead"], dead_him=j["dead_him"], why=j["why"], days=j["days"], facts=j["facts"], name=j["name"], rel=j["rel"], **self._pro(j["bot"])), "eulogy", 60,
                    about=j["dead"])               # (on the device a farewell for a he said “she”: whoever lies there is whom it is about)

    def _aloud(self, j, ask, purpose, tokens, about=""):
        """One of those gathered says a few words to everyone: written, put right, and said loudly."""
        try:
            self._aloud_line(j, ask, purpose, tokens, about)
        finally:
            if self.assembling == j["key"]:
                self.assembling = None

    def _aloud_line(self, j, ask, purpose, tokens, about="", n=None):
        text = aloud(self._chat(j["sit"] + ask, tokens, sentences=2, purpose=purpose, bot=j["bot"]), j["name"])
        text = self._right(text, about, but=(j["name"],)) if text else text
        if text and not any(same(text, old) for old in self.said.get((j["bot"], "all"), ())):
            self._heard(j["bot"], "all", text)
            self.done.append(dict({"bot": j["bot"], "say": text, "to": "all", "model": self._by(), "_meet": j["key"], "_n": next(n) if n else 0}, **self._voiced(j["bot"], text, j.get("how", ""), "all")))

    def _debate(self, j, text: str, side: dict, sure: dict, n):
        """What is called out about a proposal: two to four of those who voted speak, an opponent first and then in turn
        where the town has two sides, whoever has most to say about it before the others."""
        voters = [v for v in j["voters"] if v["id"] in side]
        most = 2 if self.sched.over_budget(0.7) else min(4, 2 + (len(voters) >= 5) + (len(voters) >= 8))
        # whoever is keen and sure of its vote speaks up, with some chance in it; and not the same ones every evening
        weight = {v["id"]: v["keen"] + sure[v["id"]] + 0.7 * self.rng.random() - (0.8 if v["id"] in self.spoke else 0.0) for v in voters}
        ranked = sorted(voters, key=lambda v: (-weight[v["id"]], v["id"]))
        camps = [[v for v in ranked if not side[v["id"]]], [v for v in ranked if side[v["id"]]]]
        speakers = []
        while len(speakers) < most and any(camps):
            for camp in camps:
                if camp and len(speakers) < most:
                    speakers.append(camp.pop(0))
        if not speakers:
            return
        names, name, by, spoke = [v["name"] for v in speakers], j["name"], self._by(), []
        self.spoke = {v["id"] for v in speakers}
        scene = "\n".join(f"{v['card']} To {v['name']}, {name} is {v['rel']}." for v in speakers)
        guest, g = j.get("stranger"), self._pro(j["bot"])
        words = STAY if guest else SIDES
        stands = [words[side[v["id"]]][(0 if i < 2 and self.rng.random() < 0.3 else 1 + self.rng.next() % (len(words[True]) - 1))].format(name=v["name"], g_him=g["him"], g_he=g["he"], **self._pro(v["id"]))
                  for i, v in enumerate(speakers)]
        sex = self.sexes.get(j["bot"]) or self.people.get(name)
        prop = j.get("proposed") or {}                 # (a custom of the catalogue: those who call out know what it would change)
        matter = (ASKED.format(p=name, who_is=f" ({sex})" if sex else "", he=g["he"], past=(" " + guest["past"] if guest["past"] else "")) if guest
                  else PROPOSED_DROP.format(p=name, who_is=f" ({sex})" if sex else "", was=prop["was"]) + f" (Until now: {prop['does']})" if prop.get("drop")
                  else PROPOSED.format(p=name, who_is=f" ({sex})" if sex else "", text=text) + (f" It would mean this: {prop['does']}" if prop else ""))
        ask = scene + DEBATE.format(matter=matter, who=minds._list(names), n=len(speakers), order=", ".join(names), sides=" ".join(stands))

        def take(who, words):                      # one line, as soon as it is written
            v = next(x for x in speakers if x["name"] == who)
            told = re.match(r"^" + re.escape(who) + r"\s+[a-z]+(?:\s+[a-z]+){0,2}\s*[:,]\s*(?=[“\"A-Z])", words)      # "Senwen cheers: Stories bring us together!" (seen on the device)
            words = words[told.end():].strip("“”\" ") if told else words
            said_so = I_SAY.match(words)              # "I say no, it's not fair. Why should we …": the model's way to begin, often for all four in a row
            if said_so and len(words[said_so.end():].split()) >= 5:
                if any(I_SAY.match(t) for _, t in spoke):       # one of them may say it that way; the others begin with their reason
                    words = words[said_so.end():]
                    words = words[:1].upper() + words[1:]
            words = self._right(words, but=tuple(names))             # (whoever proposed it is spoken of, too: “Why does Bruli think he knows best?”)
            # Everyone speaks once, and nobody says what has just been said, or what it called out at an assembly before. (Not the
            # guards of a talk: whoever is against a custom today means much the same as when it was against one yesterday.)
            before = [t for _, t in spoke] + [text] + list(self.said.get((v["id"], "all"), ()))
            if not words or v["id"] in [s for s, _ in spoke] or any(same(words, old) or echoes(words, old) for old in before):
                return
            self._heard(v["id"], "all", words)
            spoke.append((v["id"], words))
            self.done.append(dict({"bot": v["id"], "say": words, "to": "all", "model": by, "_meet": j["key"], "_n": next(n)}, **self._voiced(v["id"], words, v["how"], "all")))
        for again in (False, True):                # told about them instead of spoken by them: once more, for those who haven't spoken
            if again and len(spoke) >= min(2, len(speakers)):
                break
            script = Script(names)
            self.sched.chat(self._system(), ask + (SPOKEN if again else ""), 40 + 36 * len(speakers), purpose="debate", bot=j["bot"],
                            on_text=lambda piece: [take(*line) for line in script.feed(piece)])
            for line in script.feed("", end=True):
                take(*line)

    def _think_name(self, j):
        if j.get("dog"):                           # the dog that has taken to it: one word, or two
            text = engine.clean_name(named(self._chat(j["sit"] + DOG.format(name=j["name"], **self._pro(j["bot"])), 8, sentences=1, purpose="name", bot=j["bot"])), 16)
            text = " ".join(text.split()[:2]).strip(" .,!")
            if text and text.lower() not in ("dog", "the dog", "a dog"):
                self.done.append({"bot": j["bot"], "name": text, "dog": j["dog"], "model": self._by()})
            return
        ask = PLACE.format(name=j["name"], what=j["what"], where=j["where"]) if j.get("mark") else BUILDING.format(name=j["name"], what=j["what"])      # (a place found out on the land, or something built)
        text = self._chat(j["sit"] + ask, 12, sentences=1, purpose="name", bot=j["bot"])
        text = engine.clean_name(named(text))
        thing = j.get("thing", "")
        # (a town of 35 buildings on a Tiiny had three houses of one name, and two of another: a name is one thing's own)
        taken = lambda name: f" Something in the town is called “{name}” already: this one needs another name." if is_taken(name, j.get("taken")) else ""
        hint = (name_again(text, thing) or taken(text)) if text and thing else ""
        if hint:                                   # a name with another thing's word in it, one that only says what the thing is, or one that is taken: asked once more, and rather none than such a one
            text = engine.clean_name(named(self._chat(j["sit"] + ask + hint, 12, sentences=1, purpose="name", bot=j["bot"]), but=text))
            self.righted["named anew"] += 1
            if text and (name_again(text, thing) or taken(text)):
                text = ""
            if not text:
                self.righted["left unnamed"] += 1
        if text:
            self.done.append(dict({"bot": j["bot"], "name": text, "model": self._by()}, **({"mark": j["mark"]} if j.get("mark") else {"building": j["building"]})))

    def child_name(self, a: str, b: str, taken) -> str:
        """The name two parents give their child; "" when the model has none that is free. Asked at once, in the
        world's thread: it is needed with the choice itself."""
        try:
            text = self.sched.chat(self._system(), CHILD.format(a=a, b=b, names=", ".join(sorted(taken)[:5]) or "Miro, Sena, Olanu"), 8, purpose="child")
        except Unavailable:
            return ""
        name = engine.clean_name((text.split() or [""])[0], 12)
        name = name[:1].upper() + name[1:].lower()
        alike = any(str(n)[:3].lower() == name[:3].lower() for n in taken)       # "Rokka" in a town with a Rokko: the world finds a name instead
        return name if name.isalpha() and len(name) >= 3 and not alike else ""

    def idle(self) -> bool:
        """Is there nothing to write and nothing written that waits to be said? (Then a quiet night may pass quickly.)"""
        return not self.jobs and self.doing is None and not self.done

    def status(self) -> dict:
        doing = self.doing
        if doing and doing["kind"] == "talk" and self.writing:
            doing = {"kind": "talk", "bot": self.writing}
        painting = self.painting
        return {"made": dict(self.made), "waiting": len(self.jobs), "next": self.speaking_next(), "doing": doing, "righted": dict(self.righted), "unspoken": self.unspoken,
                "painting": {"bot": painting["bot"], "name": painting["name"]} if painting else None, "paint_why": self.paint_why}
