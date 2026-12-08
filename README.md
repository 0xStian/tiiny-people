<div align="center">

# Tiiny People

**A small town that lives on your Tiiny.**

Ten small creatures arrive at a campfire. From then on every choice is theirs: what to build, whom to befriend,<br>
what to vote for. Each one is made by an AI model on the [Tiiny](https://tiiny.ai/) on your desk.<br>
You watch a camp become a city. Or you walk in.

[![Tests](https://github.com/0xStian/tiiny-people/actions/workflows/ci.yml/badge.svg)](https://github.com/0xStian/tiiny-people/actions/workflows/ci.yml)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)](#start-a-town)
[![Nothing to install](https://img.shields.io/badge/dependencies-none-2ea44f)](#start-a-town)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

![Quietcombe from above, a picture a day: a campfire and two shelters, then houses and fields, a wall, bridges, a city; the badge in the corner counts the days through spring, summer, autumn and winter](docs/images/quietcombe-87-days.gif)

*Quietcombe, 87 days in a quarter of a minute: from ten founders at a campfire to a walled city of twenty.<br>
Nobody told them to build any of it.*

</div>

## What it is

A game you mostly watch. The world is simple and strict: hunger, weather, wood and stone, four seasons, wolves in
winter. The minds are not written by anyone:

- **Every choice** an inhabitant makes is a question to a model on your Tiiny. The world lists what she could do right
  now, the model gives each its odds, and one is taken.
- **Every word** is written by a second model: what they plan in the morning, what they say to each other, what they
  think back on at night, the name they give a house, the town's chronicle.
- **Nothing is scripted and nothing leaves your home.** No cloud, no account, no key to buy. The program is Python's
  standard library and a page in your browser, and in any other browser at home: the town can be watched from
  every device on your network.

Quietcombe, the town in these pictures, ran for 87 of its days on one Tiiny. All of it is the models' doing: 23,466
choices and 5,398 lines of talk.

## Every world its own place

A new world is a land of its own: rivers run down from its high ground, with fords where they run shallow, and it has
a climate (a birch vale, a pine highland, an oak lowland, a reedy marsh or a rocky coast) that sets its trees, its
colours, its roofs and what the land holds. Its founders come in at the edge of the land, and on the first morning
each of them is asked where the town is to stand, of three places described in words ("by the river, with stone at
hand"); one of them says a few words about it. From then on whoever builds chooses where, of two or three places ("a
house by the water, next to Mira's house"), so every town grows its own way, and its wall follows it round. Each
house has a shape of its own, and the years show on them: moss on the roofs, ivy up the walls, a sign over the
workshop. Out on the land lie places nobody knows of yet, of nine kinds, among them a hot spring, a giant tree, a
lookout crag, the ruins of an old house where the first to look round finds what its people left behind, a waterfall to swim
under in summer, a cave with paintings on its walls, a lily pond where two who sit together come away closer. And the
light changes with the hour and the season: a golden summer evening, a winter's evening dark by eight.

And everyone in it wants something beyond today. In the evening, one or two at a time, they set their hearts on
something that suits them: a work that will carry their name (an orchard, a garden, a lookout on high ground, a bench
where the view is best, a hut in the woods, a cairn for someone they lost, a tavern), or something to come to (every
corner of the land, mastery of their trade, peace with someone). The Tiiny chooses which, and says in their own words
why it matters ("I want a quiet place in the trees where the rain can't find me."). Friends help to build it, and when
it stands it is theirs: "Mira's orchard". In their free time they fish, swim, slide on the ice, sing by the water,
whittle, pick flowers and watch the stars.

And something happens every day: a wandering bard sings the town's past by the fire, a peddler sells it bees or a cat
for the store, a child is lost in the forest and searched for, a bear raids the berry bushes, a star falls in the
night and someone finds it, an old map leads to what the people before them left behind. A storyteller makes such a
thing likelier after quiet days; who goes to search or to listen is the Tiiny's choice, and what is said is its own. Leave
it running and come back hours later: the page opens with what happened while you were away, the weightiest first,
and flies you round to see each of them.

![Four new worlds after a week, side by side, each with lookouts, gardens, orchards and huts of its inhabitants' own: Birchford among birches on a river with sandy banks, Pinemere along a deep blue lake among dark pines with slate roofs, Saltholm on a rocky island coast in the rain, Reedwater astride a murky river among willows](docs/images/four-lands.png)

## From a campfire to a city

<table>
<tr>
<td width="50%"><img src="docs/images/stage-1-camp.png" alt="Day 1: ten creatures round a campfire in the rain, two shelters, forest and water all around"><br><b>Day 1, a camp.</b> Ten founders, two shelters, rain. One of them says: <i>“You’re wet, I’m proud.”</i></td>
<td width="50%"><img src="docs/images/stage-2-village.png" alt="Day 7: shelters, a first house, fields, a store and a well round the fire; two bridges lead over an island"><br><b>Day 7, a village.</b> Fields, a store, a well, a kiln, the first house of someone’s own, and bridges to the island.</td>
</tr>
<tr>
<td><img src="docs/images/stage-3-town.png" alt="Day 31: the town inside a stone wall with a tower at its corner, paved streets, a smithy and a kiln"><br><b>Day 31, a town.</b> The wall is closed: twelve parts, three of them gates and one a tower, built in three days.</td>
<td><img src="docs/images/stage-4-city.png" alt="Day 87: a walled city of brick houses with gardens, two bridges, fields and a pen with sheep"><br><b>Day 87, a city.</b> Twenty inhabitants, 35 buildings, and all but one of its houses two floors high with a garden.</td>
</tr>
</table>

A camp becomes a village, a village a town, a town a city, and each step asks for more: a city needs eighteen
inhabitants, twenty-two things built, a smithy and a closed wall. The **Progress** tab keeps count of what a town has
reached, what it is at, what it could do now and what is still out of reach.

A city is not the end. It can decide at its assembly on a great work, and everyone builds it in three stages: a
lighthouse that brings the trader more often, a mill and bakery that makes every harvest go further, a school, or a
bathhouse at the hot spring. A town chooses a speaker, a keeper of the store and a captain of the watch, each for a
season: two stand for it, each says why, and everyone is for one of them. Standing for keeper of the store, Wimra
said: *“I gave away my food eight times so you all might eat, and I am not done giving yet.”*

![The four great works, each in its three stages: a lighthouse, a mill and bakery, a school and a bathhouse](docs/images/great-works.png)

Generations pass. Two who are close ask each other to share a roof, and the town keeps their wedding with a feast at
which each says a vow; a child who comes of age takes up a trade; the skilled show the young how the work is done. And
if you want hard times, a town gets them: fevers that are caught from one another and seen through with rest, company
and a remedy from the healer's hut, and once a season a flood, a fire, a drought or a blizzard, each announced by an
omen the day before.

And a town makes things its own. It carves words into its monument for the days it remembers (*“Quietcombe stands,
rooted in spring rain.”*), founds feasts for them and keeps them every year, gives each year a name when it ends
(*the year of the closed wall*), and adds a verse to its own song at every feast. On a Tiiny with a picture model, one
of them paints the town at the end of each season.

![Four paintings of the same town on wooden boards: standing stones round a fire, red houses above a stone wall, two thatched houses beside a monument under a bridge, and four bridges round a fire](docs/images/paintings.png)

*Quietcombe as four of its inhabitants painted it on a Tiiny, each told what stands in the town. Rokna: “I paint the
stone monument from the meadow. The centre is the fire at the meeting place.” Mido: “I see the wall and the bridge in
the rain, with the store at the heart.” Asaro: “I paint the wall and the bridge and the houses with thatch roofs. The
stone monument stands in the middle.” Luli: “I paint the wall and the bridges with my hands. The fire burns in the
middle of the town.”*

![The Progress tab beside the town on day 30: camp, village and town reached on days 1, 2 and 27, the city next with what it asks for, and under it the tree of what has been reached](docs/images/progress.png)

*Quietcombe on day 30: to be a city it still needs six more inhabitants and the last parts of its wall. The wall
was closed the next day; the people took until day 82.*

## Nobody is scripted

![Two creatures talk by a frozen pond in the snow; their words appear over their heads one after the other](docs/images/talk.gif)

*Day 28, by the frozen pond. Out on the land stands a ring of old stones that one of them found on the first day.
This is the talk as it was said, played back from the record.*

They talk about what happens to them: the assembly they missed, the sheep, a roof that leaks, news the trader brought
from a town beyond the hills. Talk makes friends and sometimes enemies. A quarrel can be made up, or carried along for
weeks.

They also name what they build. Seen from far above, the land becomes a map with the names they gave:

![The whole land from far above: the walled city in the middle, its name over it, and round it the names its inhabitants gave their houses, bridges and places](docs/images/map.png)

*The Kiln of Quiet Fire. The Moon-Threader. The Long Reach Bridge. The Ring of Echoes, which is what they call the
old stones.*

## They make their own customs

Every evening a bell rings and whoever comes to the fire can propose something. The others say what they make of it,
and then they vote: a leaf for yes, a cross for no.

![An autumn evening: the town stands round the fire, a stranger among them; one after the other speaks, then leaves and crosses appear over their heads and a banner gives the count](docs/images/stranger.gif)

*Day 18. A stranger has followed the birds south and lost her way. She asks whether she may stay.*

> **Bruren:** I came from the north, where the snows come early. I can tend the sheep and help build the house.<br>
> **Rokna:** I say no, not yet. We don’t know your ways.<br>
> **Elilo:** Let her stay, she walks like the wind, and her path is her own.<br>
> **Mido:** She is a shadow, and shadows do not belong here.<br>
> **Dobfi:** She’s been walking long, let her rest, and share the fire.

Six to four. Bruren stayed, and by the end of that evening the town called her the Shepherd.

Nine strangers came to Quietcombe; seven were taken in and two walked on. In 64 assemblies the town voted on 31
customs of its own wording. Some of them:

| Day | Someone proposed | The vote |
|---|---|---|
| 1 | “We take turns sharing a story every full moon to remember who we are and where we came from.” | 5 to 0 |
| 33 | “We need to watch the tower every winter night so the wolves turn back.” | 9 to 3 |
| 39 | “We welcome any stranger who asks to stay, for they may bring new strength to our town.” | 8 to 3 |
| 62 | “We should hang a lantern at every door so the town is lit at night.” | 4 to 8: no |
| 74 | “We should stop watching the tower and let the wolves come, for they are part of the forest and the water, and we are not so small as to fear them.” | 3 to 11: no |

Some customs are words to live by. Others change the world: since day 33 someone stands at the tower on winter
nights, and the wolves turn back.

![The town round its fire in the evening: a banner says “The town takes it up, 9 to 3”, with a leaf or a cross over each head](docs/images/assembly.png)

## Hard nights

![A winter night in the snow: three wolves come out of the dark towards the town, whose windows and lamps are lit; one stretch of wall stands](docs/images/night.png)

*Day 28, half past ten at night. Three wolves, and of the wall only the first part stands. Three days later it was
closed.*

Winter is cold without a roof. Storms set back what is half built. A town that eats more than it gathers goes hungry,
and whoever stays hungry dies. Nobody died in Quietcombe's 87 days. That is not promised to any town.

At the end of each day, everyone thinks back on it:

![A winter night seen from above; over two of the inhabitants hang their thoughts about the day](docs/images/evening.png)

*“I brought food to the store, and I cut reeds for the roof. I named the clouds again, and I watched the fish in the
water.”*

## Wind it back

![The time ribbon at the bottom of the page is dragged from day 87 back to the first days: the city shrinks to a village, days and nights fly by; then the past plays forward](docs/images/rewind.gif)

Everything that happens is recorded: every choice, every word, the moment it took effect. Drag the ribbon at the
bottom to any moment of any day. Press **go to this moment** beside a talk and it plays as it happened. The town's
whole past can be watched as a film, saved as a GIF (the one at the top of this page was made from Quietcombe's
record), or read as a chronicle that the town wrote itself, a day at a time:

> *Day 29.* The rain fell steadily all day, and two lambs were born in the pen, their soft cries adding to the quiet
> hum of the town. […] Pimsa, who had dreamed of seeing the far shore, stood on it at last, her heart full as she
> watched the water shimmer.

## Meet them

![The card of Yormi the Finder beside the town: his portrait in words, his dog Tiko, what he longs for, what he has in mind today, how fed and rested he is; he stands in the quarry with the dog beside him](docs/images/inhabitant.png)

Each of them has a nature, a dream, a plan for the day, friends and grudges, a diary, and a byname the town gave for
something done: the Farwalker was the first to cross the water, the Sentinel turned the wolves back twice. The card
also shows what the model was told before a choice, and the odds it gave.

You can ask any of them a question, and send one a dream. Asked what he thinks of the wall, Yormi said: *“I don’t
know much about the wall. The pen needs wood.”*

## Ask the town

![The Story card beside the living town: the question “Who is the best builder of the town?” and its answer, with the two inhabitants it was drawn from and a line that says which model wrote it](docs/images/story.png)

Ask the town anything about itself. The answer is written from its record and from nothing else, and under it stands
what it was drawn from: the days, the inhabitants, and every sentence the chronicler was told. Quietcombe, asked
whether anyone had come close to death: *“Olaka came closest to death on day 55, when health fell to 85 of 100.”*
A quiet town.

It is still a model's writing. Of four questions in this sitting, three were answered right in every point; the
fourth named six of the seven strangers the town took in and left one out. That is what the sources are for.

## Walk in

![A small window on the town: a bar says “You lead Mido: waits for you: what now?”; he talks with Rokna, a typed line and her answer appear; then a click on a tree offers “Cut wood here”, and he walks over](docs/images/walk-in.gif)

*You lead Mido. Typed: “Good morning! What does the town need most just now?” Rokna, in her own words: “You are bright
as the sun, Mido. We need more wood for the store.” So: a click on a tree, and **Cut wood here**.*

For one inhabitant at a time, the choices can be yours. **Lead her** on any card, and a bar shows what she could do
right now: it is the world's own list, the one a model reads. Or click in the picture: a tree, a rock, a field, a
neighbour, free ground. When you have walked up to someone, you type what she says, and the other answers. At the
assembly you can propose a custom in your own words, and vote. Or you come to the town as a stranger of your own
making and ask to stay. The town decides.

Her body stays hers: she gets hungry and tired, and when you are away she goes on by herself.

## They notice you

![Rokna stands at the shrine and says “You watch over us. Please let the rain fill the fields.”; beside the town the Sky tab lists six deeds and her wish, with a button to grant it](docs/images/sky.png)

They don't know you are there. Send rain out of a clear sky, leave a crate of food by the fire, let a light cross
the night: one deed a day, and what they make of it is theirs. Some decide that someone watches over the town. Others
say rain is only rain, and the two have it out:

*“Look at this rain, Asaro! It falls from a sky that was clear. Someone is watching us.” “It is just chance, Mido.
The clouds gathered and the water fell. There is no watcher here.”*

Those who believe begin to ask: for rain when the fields are dry, for food when the store is empty. You can grant it.
Once half the town believes, the assembly votes on a name for you, and a believing town builds a shrine.

## The Tiiny does the thinking

![The Tiiny tab: the device's NPU as one bar with the town's three models on it, who thinks for the town, and what each model was asked for](docs/images/tiiny.png)

*The Tiiny tab, here with a stand-in for the device, so that no real one's name shows.*

| For | Kind of model | The one it was built with | NPU share |
|---|---|---|---|
| every choice | a decision model | `PelaAI/KnowLine-4B-Gen5.5` | 17% |
| plans, talk, thoughts, names, the chronicle | a chat model | `Qwen/Qwen3-8B` | 28% |
| remembering | an embedding model | `Qwen/Qwen3-Embedding-0.6B` | 1% |
| voices, if you want them | a voice model | `Supertone/supertonic-3` | 0% |

- **About one choice a second.** That is what a Tiiny answers, and a town of twenty at four times the usual speed
  asks for about that much. With **Auto** the town runs at the pace your Tiiny keeps up with.
- **It shares.** The town loads its models when they fit and gives them back when it stops. When another app needs
  the Tiiny, the town stands still, says why, and goes on by itself afterwards.
- **Any model of the right kind works.** A larger chat model writes better talk; the page offers it when your Tiiny
  has one. A missing model can be fetched from the Tiiny's store from the welcome page.
- **What was measured** on a real Tiiny while building this, and how, is in the
  [device notes](docs/DEVICE_NOTES.md): useful for anyone building something of their own on one.

## Start a town

```
git clone https://github.com/0xStian/tiiny-people
cd tiiny-people
python3 tiiny_people.py
```

Your browser opens the welcome page. **Tiiny** (top left) finds your device and shows which model does each job;
**A new world** opens the world maker, where you choose the land, the founders and how the world goes, and see the
world your choices make before you create it.

![The world maker: choices on the left, the world they make on the right](docs/images/maker.png)

You need a Tiiny on your network with the three models above, Python 3.8 or newer, and a browser. Nothing is
installed. It was built on Linux with a Tiiny on TiinyOS 0.1.39, and tried again on 0.1.60, the update of late
November 2026. On macOS and Windows its unit tests pass, and nobody has used it there by hand yet.

**Watch it from the sofa.** The start also prints an address like `http://192.168.1.20:8780/`. Open it on a phone, a
tablet or another computer at home: every device on your network can watch the town live, look around, read every
card and wind the past back. Only the computer that runs the town changes things, and there is no password.
`--open` lets every device do everything; `--local` keeps the page to this computer, as it was before 6.6. The guide
has the rest under [From other devices](docs/GUIDE.md#from-other-devices), and what all this means for a network you
share with others is in [SECURITY.md](SECURITY.md#who-can-reach-the-page).

**On a machine that is always on** (a home server, a NAS, a Raspberry Pi) it runs in a container:

```
curl -O https://raw.githubusercontent.com/0xStian/tiiny-people/main/compose.yaml
docker compose up -d
```

Then open `http://<that machine's address>:8780/` on any device, make a world, and leave it to itself. It goes on
by itself after a restart or an update. More under [In a container](docs/GUIDE.md#in-a-container).

**No Tiiny?** It still runs. A world can be made with stand-in minds, which decide by rules and chance: the town
builds, grows and gets through its winters, and nobody talks. On a computer that knows no Tiiny, that is what the
world maker chooses for you.

## Read on

- **[The guide](docs/GUIDE.md):** everything on the page and in the world, how an inhabitant thinks, worlds and
  backups, watching from other devices, running it around the clock or in a container.
- **[Device notes](docs/DEVICE_NOTES.md):** what a Tiiny does when asked, measured.
- **[Checks](checks/README.md):** how all of it was checked, in a browser and on a device.
- **[Changes](CHANGELOG.md)**, **[contributing](CONTRIBUTING.md)**, **[security](SECURITY.md)**.

## About

Tiiny People is an independent project made for Tiiny owners. It is not affiliated with or endorsed by Tiiny;
"Tiiny" belongs to its owner. The code is under the [MIT licence](LICENSE).

The pictures show Quietcombe, a town that ran on one Tiiny for 87 of its days. Its words are the models' own,
clumsy ones included: those 87 days were written by `Qwen3-8B`, and the questions and the typed talk on this page
were answered by `Qwen3.6-35B-A3B`, a larger chat model.
