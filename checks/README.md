# Checks

What the unit tests cannot see. These scripts were written while Tiiny People was built, one or two for every stage,
and they are how the claims in the [guide](../docs/GUIDE.md) and the [device notes](../docs/DEVICE_NOTES.md) were checked.
Nothing in here is part of the program.

## What they need

- **Python with Playwright**, for the ones that use a browser: `pip install playwright`, then `playwright install
  chromium`. To use a Chromium you already have, name it: `TIINY_PEOPLE_BROWSER=/path/to/chromium`.
- **A folder for what they leave** (`OUT` below): logs, pictures, the small world a check makes for itself.
- They check the program they lie in. To check another copy of it: `TIINY_PEOPLE_ROOT=/path/to/copy`.
- **One at a time, on a quiet computer.** Several of them measure how smoothly things move or how long something
  takes, and fail when something else keeps the machine busy. `fixcheck.py` wants a pause before it. Each uses a
  port of its own, so a check that is still running must end before it is started again.

```
python3 checks/check_page.py /tmp/out
```

A check prints `PASS` or `FAIL` for each thing it looks at, and the count at the end.

## In a browser, against a stand-in for the Tiiny

No device is asked: a stand-in (`tests/fake_tiiny.py`) answers the way a Tiiny does. The ones with a count in the
last column are run for every version, and that is how they came out at 6.6; the others make pictures or
measure something and were run when they were needed.

| Script | What it looks at | At 6.6 |
|---|---|---|
| `check_page.py OUT` | the town page: HUD, every card, the past, voices, the waiting card, a phone, the dark look | 66 of 66 pass |
| `lobby.py OUT` | welcome page, world maker, download, bring in, remove | 22 of 22 pass |
| `setupcheck.py OUT` | finding the Tiiny, logging in, the two-refusals stop, unlocking | 22 of 22 pass |
| `mindscheck.py OUT` | changing who thinks for a town | 9 of 9 pass |
| `pictures_standin.py OUT` | retakes docs/images/maker.png and docs/images/tiiny.png with a stand-in that answers as slowly as a real Tiiny (the two pictures that would show a device's name) |  |
| `sheet.py OUT` | the model sheet as a picture |  |
| `movecheck.py OUT [SECONDS]` | how smoothly inhabitants move at 4x with a stand-in as slow as a real Tiiny, against the old way of moving them | 2 of 2 pass |
| `skyshots.py OUT` | pictures of a town in every season and under every sky (the page's /?season=…&sky=…&snow=… shows any look) |  |
| `dramashots.py WORLD.db OUT` | pictures of a recorded town's quarrels as the page tells them (a copy, opened with stand-in minds) |  |
| `assemblycheck.py OUT [nofire]` | the assembly: a world prepared a quarter of an hour before the bell; ring, loud words, the count, the story's card | 14 of 14 pass |
| `makingcheck.py OUT` | things to make: a town prepared with its workplaces; tools in hands, clothes, the cards, the story | 10 of 10 pass |
| `lifecheck.py OUT` | town life: a world prepared on the morning of a feast day, with one who died in the night, a newborn, an old grudge, a dream about to come true; the burial, the feast, the assembly; the cards, the story (about ten minutes) | 22 of 22 pass |
| `growthcheck.py OUT` | a town that grows outward: a town prepared with houses in their three kinds, a bridge half built, a wall partly standing, trails and a paved stretch; the cards, the story, the past, a phone | 20 of 20 pass |
| `wildcheck.py OUT` | wild animals and visitors: a town prepared (wildprep.py) on a winter morning with a pen, a wild flock and towers; the trader, the sheep herded home, a stranger at the assembly, wolves at night and a watch; birds and a deer; the cards, the story, the past, a phone (about fifteen minutes) | 34 of 34 pass |
| `showcheck.py OUT` | the town as a show: a town prepared on a summer afternoon; Auto speed, the Watch button and what the director shows (someone at work, a talk, the assembly), a touch; a night that passes quickly with nobody asked; the film, a saved picture and video; the chronicle as a book; a phone (about six minutes) | 28 of 28 pass |
| `lookcheck.py OUT` | a lived-in look: Hearthmere on a summer evening with a full moon (what gathers round the homes, a trade at every door, loads, children at play, butterflies, a fish, the map from far above and on a phone, sitting by the fire, lit windows and sleepers indoors, fireflies, the moon on the water, what the minds are told) and Frostmere on a winter night without a moon (a darker night, a snowman where a child lives); the model sheet (about five minutes) | 27 of 27 pass |
| `landcheck.py OUT` | a land with secrets: Farwater on a summer morning (nothing is told of a place nobody has found; someone walks by the old stones, finds and names them; a walk to where nobody has looked; in the hot spring, under the giant tree, up on the crag; the three outposts and their cards; the land on the Town card, in the story, on the map and on a phone) and Coldwater on a winter afternoon (a pack seen from the crag, a watch that stands ready, a town that sleeps on); the model sheet (about six minutes) | 23 of 23 pass |
| `fixcheck.py OUT` | what a nine-day town showed its owner: "look" in a card goes there and marks it (a far building, a place, a face, from far above, on a phone); the picture from kept patches against the picture drawn tile by tile; never two voices at once; the pick in numbers; Settings' "How it runs"; when winter is; the Film button; winter coming in; the film as a GIF; fewer pixels on a very sharp screen (three towns, about seven minutes) (its step about a window too large to draw at full sharpness measures pictures a second: run it alone, right after another check it has failed twice and then passed alone) | 30 of 30 pass |
| `lawcheck.py OUT` | customs that count: Lanternfield on the evening of a day of rest with four customs kept (doors and shutters in one colour, lanterns, a flag: told to the page and drawn; the notice of the day; the Town card with what each changes); the bell, a proposer asked which custom, the vote, the notice and the story with what it changed; one given up earlier that day; a phone; the same town by night (a lantern lit at every door) and without customs (none of it drawn) | 22 of 22 pass |
| `meetcheck.py OUT` | meeting them: Hearthside on a summer evening (a dog at its owner's side and on the owner's card; a question asked on the card, answered, and still there when the card is opened again; a dream sent, a notice, the card, the story, no second one that day; a byname on a card; at half past seven the oldest by the fire tells a day of the town's past; the story's cards for all of it; a phone) | 19 of 19 pass |
| `sixcheck.py OUT` | what 6.0 changed: Hearthside, a town of ten that has talked for a while (the new name on the page and to the device, what the browser kept under the old name carried over; an inhabitant's card at four window sizes and on a phone: how much of a tab's text shows, seven tabs, the slim line, the Ask tab, the wider card; "go to this moment" on a talk: played as it happened, its lines one after the other, every speed measured, steps, a line spoken again, back to now) (about four minutes) | 32 of 32 pass |
| `waitcheck.py OUT` | what 6.1 changed on the page: a town that asks more of a (stand-in) Tiiny than it answers says so once at a fixed 4x and offers Auto; with Auto it runs at the pace the Tiiny keeps up with, the Auto button and Settings say how fast that is, and by its record they stand for fewer minutes | 13 of 13 pass |
| `progresscheck.py OUT [DAYS]` | the Progress tab (6.2): Mossford, a stand-in town grown for three weeks without the page (the stage in the badge opens the tab; the stages with their days and what the next asks for; every entry of the tree in its state; look; a day goes back to that moment and the tree is that day's; folding; the Town tab as it was; a phone); makes the README's picture | 20 of 20 pass |
| `askcheck.py OUT [DAYS]` | asking the town (6.3): Reedwater, a stand-in town grown for eight days, then served with the stand-in's chat and embedding models (the field on the Story card and three questions to try; the answer with the days, faces and sentences it was drawn from; kept over a reload; nothing asked of the past or of a town without a chat model; a phone) | 19 of 19 pass |
| `playcheck.py OUT` | being one of them (6.4), first half: Fernhollow, a stand-in town of three days ("lead her" on a card, the bar and what it offers, the town taking its time while the led one waits, a choice from the bar, a click on free ground and on a tree, a neighbour, the story, a reload, handing back, a phone) | 16 of 16 pass |
| `wordscheck.py OUT` | being one of them, second half, against the stand-in Tiiny: a talk whose one side you type; coming as a stranger of your making and asking the assembly to stay in your own words (about six minutes: the afternoon has to pass until the bell) | 12 of 12 pass |
| `firststart.py OUT` | the first start on a computer that knows nothing of Tiiny People or of a Tiiny (6.5): an empty home folder; the welcome page with the version and the project's address; the world maker choosing "No Tiiny" by itself and saying why; a town that runs at once; the badge and the row of buttons at seven window widths; what another site's page is refused; where other devices can watch, in the start's words and in Settings (6.6); nothing written but the world | 12 of 12 pass |
| `hostcheck.py OUT` | the page on the network (6.6): one stand-in town open as the computer that runs it, as another device, and as another device of a town started with `--open`. The computer keeps every control and its Settings say where others can watch; the other device says "watching" by the town's name, sees the town move, opens a card, the story and the past, and has no speed to set, no Worlds button, nothing to ask and nobody to lead; a change it asks for all the same is refused and the page says why; the speed set on the computer shows on it; a town that is stopped sends it to a welcome page with nothing to press, and it shows the town again by itself ("another device" is played by a second door whose server is told that nobody is near) | 21 of 21 pass |

## Without a browser

| Script | What it does |
|---|---|
| `links.py [ROOT]` | every link and picture in the documents leads to something that is there (GitHub runs it with every change) |
| `container.py IMAGE OUT` | the container image, with real Docker (6.6; GitHub runs it with every change): started with `compose.yaml` as it is, with a published port and a folder of your own, with the folder of Tiiny's tool mounted, and the program without `--open` watched through Docker's own network: who it runs as and whose its files are, a stand-in world made through the page's requests, healthy, stopped cleanly, back by itself when started again. It needs Docker, not Playwright |
| `loadcheck.py OUT [INHABITANTS…]` | how long inhabitants stand waiting for a choice at 4x, by how many they are: a town grown with stand-in minds, then run with its minds on a stand-in Tiiny that answers as slowly as the real one and one request after the other (FAKE=… TIINY_PEOPLE_ROOT=older: an older version's town with this version's stand-in, to compare) |
| `oldworlds.py A.db B.terrarium …` | copies of older worlds: do they open, go on (five days), show their past? is everyone she or he, does the bell ring, has the land its reeds, clay, ore and sheep, do the rules hold from now on? |
| `balance.py [DAYS] [SEEDS…] [short] [bold \| none]` | stand-in towns on the world maker's five lands (valley, lakeside, deep forest, highlands, island): who lives, what is built and made, how the assemblies go, what wolves, sheep, the trader and strangers bring about |
| `quality.py WORLD.db` | what the models wrote in a recorded world, scanned for the usual slips |
| `timing.py WORLD.db` | how long each of the page's requests takes on a copy of that world |
| `wildprep.py` | not a check: it prepares the winter town that `wildcheck.py` and `realwild.py` look at |

## On a real Tiiny

**These use your device.** They send only the name "Tiiny People", load the models a town needs, and give back
what they loaded. None deletes or downloads anything, and none sends a password. Each looks first whether the
Tiiny is free and stops if something else is at work on it; run them only then. The `real…` scripts run a town for
the minutes you give; the `…probe` scripts ask the models without running a town. `WORLD` is a world file: a copy
of it is used, never the file itself.

Each was run on a real Tiiny when the thing it measures was built, and **not on a device again since**: the date
is the day of that run, and what it found is in the device notes under the heading named. The last column says
whether the script, started against the stand-in at 6.5, still ran through. Where it did not, the script is
kept as it was: a record of how something was measured, not a check to rely on. At 6.5 all of them ran through, two after a one-line mend.

| Script | What it measures | On a device | Against the stand-in at 6.5 |
|---|---|---|---|
| `choiceprobe.py WORLD OUT.txt` | what a choice costs (two questions in one request, a shorter text, several at once, beside a chat model) and the choice to raise a child in five wordings: asked with the inhabitants of a recorded town, no town is run (ONLY=5: the last part alone) | 2026-12-01: [What a choice costs](../docs/DEVICE_NOTES.md#what-a-choice-costs-probed-on-2026-12-01) | ran through |
| `realload.py OUT MINUTES WORLD [CHAT_MODEL]` | a copy of a grown town at 4x: how long they stand between two tasks, refused talks, the world's pace, askings for a child; against the same hours of the day before, as recorded | 2026-12-01: [A town of twenty and what a Tiiny answers](../docs/DEVICE_NOTES.md#a-town-of-twenty-and-what-a-tiiny-answers-runs-of-2026-12-01) | ran through |
| `realprogress.py OUT MINUTES WORLD [CHAT_MODEL]` | the Progress tab beside a town that runs on the device (6.2): the tree asked for every twenty seconds, how long the answer takes, what was newly reached, and whether it is the tree the world's file gives afterwards (prints numbers only, no names) | 2026-12-01: [What a town has reached, asked beside a running town](../docs/DEVICE_NOTES.md#what-a-town-has-reached-asked-beside-a-running-town-2026-12-01) | ran through |
| `askprobe.py WORLD OUT.txt [CHAT_MODEL …]` | twelve questions about a recorded town, answered by its chronicler with each of two chat models (no town is run): seconds, the sentences it was given, the answer, to be read one against the other (OUT.txt names the world's inhabitants; ONLY=4,11: those questions alone) | 2026-12-01: [Asking the town](../docs/DEVICE_NOTES.md#asking-the-town-probed-on-2026-12-01) | ran through |
| `realask.py OUT MINUTES WORLD [CHAT_MODEL]` | three questions put to a town while it runs on the device, the way the page puts them: seconds beside the running town, what the guard left out, that nothing reached the world (answers in OUT/answers.txt) | 2026-12-01: [Asking the town](../docs/DEVICE_NOTES.md#asking-the-town-probed-on-2026-12-01) | ran through |
| `realplay.py OUT MINUTES WORLD [CHAT_MODEL]` | one inhabitant of a running town led the way the page leads it (6.4): taken, a talk chosen, two lines typed and answered, handed back; that the decision model is not asked for it, the town's pace while it waits, seconds until an answer (the lines in OUT/talk.txt) | 2026-12-01: [One of them led by whoever watches](../docs/DEVICE_NOTES.md#one-of-them-led-by-whoever-watches-a-run-of-2026-12-01) | ran through |
| `realsix.py OUT MINUTES` | a new town under the new name: the name on the device and in its statistics, the change of chat model with one request, a line of the past spoken again | 2026-12-01: [Under its new name](../docs/DEVICE_NOTES.md#under-its-new-name-a-town-of-eighteen-minutes-on-2026-12-01); 2026-12-02 on TiinyOS 0.1.60: [On TiinyOS 0.1.60](../docs/DEVICE_NOTES.md#on-tiinyos-0160-tried-on-2026-12-02) | ran through |
| `realnew.py OUT MINUTES` | a town with its page, numbers against the device's own statistics | 26 to 28 November 2026 | ran through |
| `realvoice.py OUT MINUTES` | the same with voices | 26 to 28 November 2026 | ran through |
| `realfinal.py OUT MINUTES` | a whole world day with voices, a past line spoken on request | 26 to 28 November 2026 | ran through |
| `tts_measure.py OUT MODEL…` | how long a voice model takes, and how steady a described voice is | 26 to 28 November 2026 | ran through |
| `reallook.py OUT MINUTES` | reads the Tiiny tab's data every second while a town runs: does it ever come back empty? | 26 to 28 November 2026 | ran through |
| `realtown.py OUT MINUTES [BOTS] [SEASON] [voices]` | a town without a page, then what the models wrote: phrase reuse, subjects, quarrels; with voices, lines kept as sound | 26 to 28 November 2026 | ran through |
| `dramaprobe.py WORLD.db [PAIRS]` | where ill feeling comes from: opinions weighed, an evening, grievances said to the other's face (inhabitants of a recorded world, a copy) | 26 to 28 November 2026 | ran through |
| `voicesamples.py WORLD.db OUT` | three inhabitants of a recorded world speak their own lines in the voices a town keeps for them | 26 to 28 November 2026 | ran through |
| `museprobe.py WORLD.db [N] [BOTS]` | passing thoughts written for the inhabitants of a recorded world (a copy): each with what it turned on, kept or not, and the counts | 26 to 28 November 2026 | ran through |
| `realthoughts.py OUT MINUTES` | a town with its page open and one inhabitant followed: which thoughts the page showed, what passing thoughts cost, pictures | 26 to 28 November 2026 | ran through |
| `talkprobe.py WORLD.db [SCENES] [TICK] [MODEL]` | talks written for the inhabitants of a recorded world (a copy), without running it | 26 to 28 November 2026 | ran through |
| `voicemeasure.py OUT [named] [copied] [described]` | three ways to a voice of one's own: time per line, and whether a voice stays the same | 26 to 28 November 2026 | ran through |
| `sheprobe.py WORLD.db [TALKS] [thirds [nohint]]` | she and he: how often the writing model has it wrong, as written, and what is put right | 2026-11-28: [She and he](../docs/DEVICE_NOTES.md#she-and-he-probed-on-2026-11-28) | ran through |
| `meetprobe.py WORLD.db OUT.txt` | meeting them, asked without running a town: sixteen answers to a watcher's questions (two of them from beyond their world), a day of the chronicle told by the fire, names for a dog | 2026-11-30: [Meeting them](../docs/DEVICE_NOTES.md#meeting-them-probed-on-2026-11-30) | ran through |
| `lawprobe.py WORLD.db OUT.txt` | customs that count, asked without running a town: which custom a proposer takes, its words for each, how the others vote (and whether that goes with their nature), giving one up and keeping it, what is called out (ONLY=strangers: the two customs about strangers, also in a town short of food) | 2026-11-30: [Customs that count](../docs/DEVICE_NOTES.md#customs-that-count-probed-on-2026-11-30) | ran through |
| `reallaws.py OUT MINUTES WORLD` | a copy of an existing world run at four times the usual speed without voices: every assembly, what was on offer and at what odds, the proposers' words, the votes, what the town keeps | 2026-11-30: [Customs that count](../docs/DEVICE_NOTES.md#customs-that-count-probed-on-2026-11-30) | ran through |
| `realmeet.py OUT MINUTES WORLD` | a copy of an existing world run at four times the usual speed without voices; a dream is sent and five questions are asked meanwhile: the answers and their seconds, what the dreamer planned and chose, stories by the fire, bynames, the dog | 2026-11-30: [Meeting them](../docs/DEVICE_NOTES.md#meeting-them-probed-on-2026-11-30) | ran through |
| `assemblyprobe.py WORLD.db [N]` | the assembly: what the decision model does when the bell has rung; N assemblies put into words, each line's side checked | 2026-11-28: [The assembly](../docs/DEVICE_NOTES.md#the-assembly-probed-on-2026-11-28) | ran through |
| `realassembly.py OUT MINUTES [voices] [keep]` | a town with its page open, watched for its assemblies: timed, photographed, summed up | 26 to 28 November 2026 | ran through |
| `growprobe.py [TALKS]` | a town that grows outward: what the decision model chooses with a house, a bridge and the wall on offer; founders' words, names, news | 2026-11-28: [A town that grows outward](../docs/DEVICE_NOTES.md#a-town-that-grows-outward-probed-on-2026-11-28) | ran through |
| `realgrowth.py OUT MINUTES [voices]` | a town ready to grow outward, its page open: houses, bridges, the wall, paving; how often it walks to the store | 2026-11-28: [A town that grows outward](../docs/DEVICE_NOTES.md#a-town-that-grows-outward-probed-on-2026-11-28) | ran through |
| `lifeprobe.py [TIMES]` | town life: who goes to a feast and to a burial; a farewell, a word at a feast, a newborn shown, two having it out | 2026-11-28: [Town life](../docs/DEVICE_NOTES.md#town-life-probed-on-2026-11-28) | ran through |
| `realmaking.py OUT MINUTES [voices]` | a town prepared with its workplaces, its page open: what gets made, paved and built, the assemblies, who holds and wears what | 2026-11-28: [Things to make](../docs/DEVICE_NOTES.md#things-to-make-probed-on-2026-11-28) | ran through |
| `makeprobe.py [TALKS]` | things to make: what the decision model chooses with two more kinds of thing to do; plans and talks about what was made | 2026-11-28: [Things to make](../docs/DEVICE_NOTES.md#things-to-make-probed-on-2026-11-28) | ran through |
| `reallife.py OUT MINUTES [voices]` | a town on the morning of a feast day with a burial ahead, its page open: the gatherings, houses, walks | 2026-11-28: [Town life](../docs/DEVICE_NOTES.md#town-life-probed-on-2026-11-28) | ran through |
| `wildprobe.py [TIMES] [again \| news] [bio]` | wild animals and visitors: who keeps watch when wolves come, a pen, herding, going over to a guest; the town's answer to a stranger; talks with the trader and a stranger, the plea and what is called out; bio: portraits in the old wording and the new | 2026-11-29: [Wild animals and visitors](../docs/DEVICE_NOTES.md#wild-animals-and-visitors-probed-on-2026-11-29) | ran through |
| `realwild.py OUT MINUTES [voices]` | the town of wildprep.py on the device, its page open: the trader, the sheep, the stranger, the wolves and the watch | 2026-11-29: [Wild animals and visitors](../docs/DEVICE_NOTES.md#wild-animals-and-visitors-probed-on-2026-11-29) | ran through |
| `realshow.py OUT MINUTES [voices]` | a fresh town watched in watch mode: what the director shows, the town's own speed, how long each night takes, choices a world day and at night | 2026-11-29: [The town as a show](../docs/DEVICE_NOTES.md#the-town-as-a-show-a-town-of-forty-minutes-on-2026-11-29) | ran through |
| `lookprobe.py [TIMES] [names]` | a lived-in look: what the decision model chooses on a night with a full moon, with none, and on one of which nothing is said; names for a pen, a well and a shelter in a town that is building a bridge, and what asking once more brings | 2026-11-29: [A lived-in look](../docs/DEVICE_NOTES.md#a-lived-in-look-probed-on-2026-11-29) | ran through |
| `chatprobe.py WORLD.db OUT.txt MODEL [MODEL…]` | which chat model writes a town best: the same scenes of one recorded town (talks, plans, evening and passing thoughts, the chronicle) written by each model; seconds a talk and a line, tokens a second, lines the guards would not let be said, and every line, side by side at the end (TALKS, PLANS, MUSES, THINK by environment) | 2026-11-29: [Which chat model writes a town best](../docs/DEVICE_NOTES.md#which-chat-model-writes-a-town-best-compared-on-2026-11-29) | ran through |
| `landprobe.py [TIMES] [names]` | a land with secrets: the walk to where nobody has looked against the plain walk; going out to a known place, and to which; the bath when freezing; the crag on a winter afternoon; the watch when a pack was seen coming; names for the five places; talk about a find and about the old stones | 2026-11-29: [A land with secrets](../docs/DEVICE_NOTES.md#a-land-with-secrets-probed-on-2026-11-29) | ran through |
| `realland.py OUT MINUTES [SEED]` | a fresh town with its page open over the land: every walk to look around, how much of the land is known day by day, each place found and its name, who goes out to the places, whether anyone gets into trouble far from home; the map | 2026-11-29: [A land with secrets](../docs/DEVICE_NOTES.md#a-land-with-secrets-probed-on-2026-11-29) | ran through |
| `realhomes.py OUT MINUTES` | a fresh town whose second night has a full moon, its page open over the whole town: what gathers round the homes and when, loads, sitting, dancing, lit windows, the night's tint, small life, the map, the names it gave | 2026-11-29: [A lived-in look](../docs/DEVICE_NOTES.md#a-lived-in-look-probed-on-2026-11-29) | ran through |

