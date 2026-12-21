# Tiiny People: the guide

Everything that is on the page and in the world. What Tiiny People is, and what a town looks like as it grows, is on
the [front page](../README.md).

A small town that runs by itself. Its inhabitants are small creatures, each a she or a he, whose every choice is made
by the AI models on a [Tiiny](https://tiiny.ai/) device: they gather and build, make tools and clothes, wear trails
into the land and pave them, bridge the water, raise houses of their own and a wall round it all; they make friends,
quarrel and make up, come together round a fire in the evening to vote on their customs, raise children and grow
old, through rain, storms and winters. They herd wild sheep home, bargain with a trader who comes by every few
days, take a stranger in or send her on, and on winter nights wolves come out of the dark. They walk off to look
around, and find places nobody knew of: a hot spring, old standing stones, a crag to look out from. A camp becomes
a village, a village a town, a town a city. Everything that happens is recorded, so you can go back to any moment
and watch it again.

![An evening assembly: twelve stand round the fire, a leaf or a cross over each head, and a banner says “The town takes it up, 9 to 3”](images/assembly.png)

*Quietcombe, a town that ran on a Tiiny for 87 of its days, on the evening of day 33. The bell has rung, all twelve
have come to the fire, and they have voted on what Dobfi proposed: a leaf for yes, a cross for no, the count in the
banner. Every proposal, answer, vote and choice here is the models' own. (Unless it says otherwise, the pictures in
this guide show Quietcombe, played back from its record. The world maker and the Tiiny tab were taken with a
stand-in for the Tiiny, so that no real device's name shows.)*

## What you need

- **A Tiiny** on your network, with three models on it (and a fourth if you want voices):

  | For | Kind of model | The one Tiiny People was built with | NPU share |
  |---|---|---|---|
  | every choice | a decision model ("Text Classification") | `PelaAI/KnowLine-4B-Gen5.5` | 17% |
  | plans, talk, thoughts, names | a chat model ("Text Generation") | `Qwen/Qwen3-8B` | 28% |
  | remembering | an embedding model | `Qwen/Qwen3-Embedding-0.6B` | 1% |
  | voices, if you want them | a voice model ("Text-to-Speech") | `Supertone/supertonic-3` | 0% |

  Any model of the right kind works. Tiiny People finds them by itself; a model that is missing can be downloaded to the
  Tiiny from the welcome page, and you can choose another one for each job there (see [The Tiiny](#the-tiiny)).
- **Python 3.8 or newer.** Nothing else is installed: Tiiny People uses the standard library only.
- It was built and tried on Linux. On macOS and Windows its unit tests pass (GitHub runs them there with every
  change), and nobody has used it there by hand yet.
- The Tiiny it was built and measured with ran TiinyOS 0.1.39, as the **Tiiny** tab calls it (Tiiny's own app
  calls that number the Service version). It was tried again on 0.1.60, the update of late November 2026: a town
  runs there as before ([what moved on the device](DEVICE_NOTES.md#on-tiinyos-0160-tried-on-2026-12-02)). The
  address that update's notes name, `http://127.0.0.1:60000`, belongs to the TiinyOS app on a Mac or a Windows PC.
  Tiiny People does not use it: it talks to the Tiiny's own address.

Without a Tiiny you can still try it: a world can run on simple stand-in minds (rules and chance).

## Start it

```
python3 tiiny_people.py
```

Your browser opens the welcome page (or open the address it prints, `http://127.0.0.1:8780/`). It also prints the
address under which other devices at home can watch: see [From other devices](#from-other-devices).

1. **Tiiny** (top left) gets your device ready: it searches the network, you log in once with the Tiiny's password,
   and it shows which model does each job. A missing one has **Get it** beside it. If the `tiiny` tool on this
   computer is already logged in and the models are there, there is nothing to do.
2. **A new world** opens the world maker: choose the land, the founders and how the world goes, and watch the world
   your choices make before you create it.
3. The town starts. It loads its models by itself, which takes about 20 seconds.

| Option | What it does |
|---|---|
| `--world NAME` | Goes straight into that world (and makes it, with the usual choices, if it isn't there) |
| `--days 30` | With `--world`: no page; runs 30 world days as fast as the minds answer and says how the town did |
| `--pace 0.5` | Seconds per world minute for this run, instead of the world's own speed |
| `--minds stand-in` | For this run no Tiiny is asked. `--minds decisions`: a silent town (only the decision model). `--minds tiiny`: full minds |
| `--port 8780`, `--data DIR` | Where the page is served, and the folder the worlds are kept in |
| `--local` | Serves the page to this computer only. Without it, other devices on your network can open it and watch |
| `--open` | Other devices can do everything this computer can, without a password |
| `--name NAME` | Another name this computer is reached by, if the page refuses to answer under it |
| `--resume` | Goes on with the world that was running when the program last stopped (the container starts this way) |
| `--no-browser` | Doesn't open a browser |

Stop it with Ctrl+C. The town gives its models back to the Tiiny and goes on from where it was next time.

## The world maker

![The world maker: choices on the left, the world they make on the right](images/maker.png)

- **The land:** valley, lakeside, deep forest, highlands or island; more or less water, forest and rock; three sizes;
  and a climate (birch vale, pine highland, oak lowland, reedy marsh, rocky coast, or **Surprise me**: the seed
  chooses). A seed makes the land: the same seed and choices always give the same world. Beside the picture it says
  where the founders come into the land and the three places where they may settle, marked with stakes in the
  picture ([A place of its own](#a-place-of-its-own)). Below the picture it says how much
  wood, stone and food lies within a creature's reach (and reeds, clay and ore, for what the town will make later),
  whether there is water worth a bridge and how many wild sheep graze on its far meadows, and warns when that is
  too little to build a town on. A land with nothing beyond its water gets a small island in the water nearest the
  middle, where that is wide enough, with ore in its rock and reeds along its shore.
- **The founders:** four to sixteen, half of them she and half he. Each has a face, a name and a nature. Roll one
  again, give one a name, or press **She** / **He** to make her a he or him a she.
- **How the world goes:** its speed, how long lives are (with short lives, generations change within days of your
  time), how long a season is and which one it begins in, how much the land gives, the weather (none, gentle,
  usual or harsh), and its wolves: none, shy (a small pack, on some winter nights) or bold (a bigger one, on most).
- **A custom to found it on:** one sentence every inhabitant knows from the first day.
- **Who thinks for it:** *full minds* (the Tiiny chooses, plans, talks and remembers: three models), a *silent town*
  (the Tiiny only chooses: one model, and nobody plans or speaks), or *no Tiiny* (simple rules and chance). This
  can be changed later for a town that is there, under **Settings**. On a computer where no Tiiny has been set up,
  *no Tiiny* is chosen to begin with, and the maker says so: a world with full minds would stand and wait for a
  Tiiny that is not there.

### A place of its own

Every world made from version 8.0 on is a place unlike any other (a world from before stays as it was):

![The first morning of a new world: the founders stand at the edge of the land; three stakes with words mark where they may settle: below the rocks near the birch wood, at the edge of the birch wood with stone at hand, by the river with stone at hand. The land nobody has looked around in yet lies under a haze](images/founding.png)

- **Its land.** Rivers run down from its high ground to a lake, the sea or the edge of the land; where one runs
  shallow there is a ford, waded slowly. Its climate colours it and decides what grows: pines in a highland, birches
  in a vale, round oaks in a lowland, willows and reeds in a marsh, pines and bare rock by the sea; and the roofs and
  walls of its houses. Clay is dug by the water; a marsh has much of it, a highland little, and more ore.
- **The founding.** The world begins with the founders at the edge of the land, where they came in. Three places lie
  ahead, each with a numbered stake and a few words. On a Tiiny each founder is asked which one, and votes for the one
  its odds draw; the place most are for is where the town stands (a notice says how many were for it, and the view
  goes there). They walk there and make camp, and the one of them who likes company best says a few words. With
  stand-in minds each votes by its nature: the careful for good soil or the river, the hard-working for the wood or
  the rocks, the sociable and the generous for the water, the curious for the wood or the open meadow. It takes about ten seconds on a Tiiny; the world waits meanwhile.
- **Where things go.** Whoever starts a building is offered two or three places for it, each in words ("a house by the
  water, next to Mira's house"; "a kiln near the clay pits"; "a field on dark soil, beside the other fields"), and the
  decision model chooses one with the building (the question then asks "Which one, and where?"). Each kind of
  building likes its own places: the store and the meeting place the middle and the paths, a workshop the edge of the
  wood or the rocks, a kiln clay, a weaver reeds and water, a smithy ore, a field good soil near water and other
  fields, a pen open meadow, a shrine high ground, a mill the river, a house its partner's, its parents' and its
  friends' houses, the paths and the water. Stand-in minds lean the same way by their nature.
- **Its wall** follows the town round, a few steps out from what stands, with towers where it turns and a gate in each
  quarter where the most feet go. Water and the edge of the land close it where the town reaches that far.
- **Each house its own** (since 8.4): which way its ridge runs, how steep its roof is, how many windows it has and
  where, a round window under the gable, a porch over the door, at which end the chimney stands, a stovepipe on a
  timber house. It follows from the house itself, so it is the same every time you look.
- **The years show** (since 8.4). A roof darkens and gathers moss (none shows under snow), damp creeps up the foot of
  the walls, and on one building in three ivy climbs a corner, higher every week (or a creeper, red in autumn and
  bare in winter). An old timber wall gets a mended board; a workshop that has stood a few days hangs out a sign of
  what is made there: a saw, a horseshoe, a spool, herbs, an arrow. Like what gathers round the homes, this is on the
  page only.
- **Four more kinds of place** lie out on its land (since 8.4), beside the five every land has (see "The land has
  secrets" below), each where the ground is right for it:

  | Place | Where | What it gives |
  |---|---|---|
  | The ruins of an old house | Open ground | Dressed stone to carry home, three at a time; whoever first looks round them finds something its people left behind (an old clay cup, a bronze pin in the shape of a bird …) |
  | A waterfall | Where water falls over rock (not every land has one) | Fish below it; in summer a swim in its pool, which rests and gladdens; in winter it hangs frozen |
  | A cave | A rock face looking out on open ground | Ore at its mouth; nobody inside it gets wet; whoever first goes in with a torch finds paintings on its walls |
  | A lily pond | The water's edge | Reeds round it; a quiet place to sit, and two who sit there together come away closer |

  A world made by 8.0 to 8.3 gets them the first time 8.4 opens it, out where nobody has looked yet.

  ![The four more kinds of place on a summer evening: the ruins of an old house, with someone looking at them; a waterfall falling into a pool, someone swimming in it; a cave in a mound of rock, someone beside its mouth with a torch; reeds and lilies at the edge of a lake, someone sitting by them](images/places.png)

  *A lakeside town of stand-in minds on its sixth day, at half past nine on a clear summer evening: someone is out
  at each of the four.*

## Watching a town

- **The town** fills the window. Drag to look around, scroll or pinch to zoom. Click an inhabitant to follow her or
  him, a building to read about it.
- **At the top** are the town's badge (its name, what it has grown into, the day, the season, the weather, how many
  live there and how much stands) and the row of buttons. In a narrow window the buttons move closer together, then
  drop their words (point at one to read what it is), and at last the badge drops the weather and the counts.
- **Watch** (the first button at the top) turns the town into a show: the page steps aside, and a director takes
  the camera. It looks at what is worth seeing, in this order: wolves, the town gathered round its fire (or a star
  falling), a birth or a death, somebody's work that has just been finished, what happens to the town (a lost child,
  a bear, a bard's song, a footrace it follows), a guest, a quarrel or a making-up, a talk, something built; and when
  nothing happens it walks beside one of them for a while, each in turn. At dawn and at dusk it pans slowly across
  the town, and when a storm comes up it looks out over the water. It stays until a scene is over (a talk is shown
  from its first word or not at all, and never left in its middle for something smaller), and one line under the
  picture says what you are looking at. While you watch this way the town chooses its own speed. A touch gives the
  camera back, with the speed it had. **Follow the action** under **Settings** is the same director with the page
  left as it is.
- **While you were away.** Come back after half an hour or more (the page closed, or out of sight in another tab)
  and the page opens with what happened meanwhile: the headlines, the weightiest first (the town grown into a new
  stage, a great work or somebody's own work that stands, a death, a birth, newcomers taken in, an incident and how
  it ended, the newest painting with a button to see it), three of a kind at the most, each with **Show me**; how
  much else happened; and the chronicle of those days, where it was written. **Show me everything** flies the
  camera from one to the next, a few seconds each, with the headline under the picture (**Next** and **Stop**
  beside it; a touch on the town ends it too). Away for a shorter while that the town ran far on, a notice gives the
  weightiest headline. While the page is out of sight, its tab counts the headlines nobody has seen yet: “(3)
  Quietcombe · Tiiny People”.
- **The faces on the left** are everyone who lives there. The ring says how they are, the small sign what they do.
- **Signs over heads:** point at an inhabitant and the page says what the sign means.

  | Sign | Meaning |
  |---|---|
  | zzz | asleep |
  | three dots | thinking of what to say |
  | a note | humming a tune, or whistling, as some do when they are uneasy (with the speaker on you hear the tune: everyone has their own) |
  | a heart | full of warmth |
  | a small cloud | upset |
  | a light bulb | has a new plan (the small form of the thought bubble: point at it to read the plan) |
  | a small thought cloud | has something in mind (point at it to read it) |
  | a thought cloud with moving dots | the Tiiny is writing her or his thought right now |
  | an exclamation mark | has met someone |
  | a green leaf, a red cross | at the assembly: voted for the custom, or against it |

- **Thoughts over heads.** What an inhabitant has in mind shows in a thought bubble over the head, the moment it is
  had: a cloud with a dashed edge, small bubbles leading down to the head, slanted words. It is never spoken aloud,
  and never mistaken for speech, which has a pointed tail.

  | In the bubble | When |
  |---|---|
  | a plan (a small sun) | when it is written: in the morning, and after something has been finished |
  | an evening thought (a small moon) | in the evening, also over a sleeper |
  | what she or he makes of a neighbour (a dot in that neighbour's colour; a heart for fond, a cloud for cross) | when that view is formed in the evening, and again on the way to that neighbour, so you see what is brought to the talk |
  | a grudge ("Sore at Yorka: she had words with Yorka", in upright letters: Tiiny People's words, not the inhabitant's) | on the way to someone she or he is sore at |
  | a passing thought | for the inhabitant you follow: see below |

  After the last line of a talk, **what came of it** shows between the two for a few seconds, as a dark ribbon with a
  heart, a cloud, a bolt or an arrow for how it left them. To keep the picture readable, speech comes first (a
  thought waits until its owner has spoken), at most three thought bubbles show at once (two on a phone; the others
  keep a small sign), each stays for as long as it takes to read, and from far above there are only signs. Under
  **Settings** you choose whose thoughts show: everyone's, only those of whoever you follow, or nobody's. The past
  shows the thoughts of its day.
- **Passing thoughts.** While you follow an inhabitant (the card is open) in a town with full minds, the chat model
  writes what goes through her or his mind whenever something new is begun, and now and then in between: "The water sings.", "Iniwen said I was lazy.", "The wind smells like snow." Each is one short request of
  about a second, twelve seconds apart at the least, and none is written once the chat model has used six tenths
  of its hourly budget. They are kept (the Diary has them under "In passing", and the past shows them), but they
  drive nothing: the model that chooses never reads them. They can be switched off under **Settings**.

- **Seasons and weather** are drawn and, with the speaker on, heard: flowers in spring, turning and falling leaves
  in autumn, snow on the ground, the roofs and the bare trees in winter; rain with rings on the water, storms with
  lightning and bending trees, snowfall, fog, the shadows of clouds. The badge at the top names the sky.
- **The light of the hour.** A summer's evening has its golden hour, warmest on the side where the sun goes down, then
  a blue twilight; a morning begins pink. The nearer winter, the sooner it gets dark: on a winter's evening it is dark
  from about eight, while in summer it stays light until the town goes to bed. Deep night is the same all year.
  Clouds and rain dull the gold.

  ![A town in the golden hour of a summer evening: warm light over its houses, each of its own shape, its fields and the water](images/golden-hour.png)

  *The same town at half past nine on a clear summer evening.*
- **Nights.** A home's window is lit for as long as someone who lives there is up. When the last of them is asleep
  it goes dark and a "zz" rises from the roof: whoever sleeps at home is indoors and is not drawn (point at the
  house to read who sleeps inside). Whoever has no bed lies by the fire. Windows, lanterns and fires throw warm
  light on the ground.
- **The moon** goes round in eight nights. The dial in the badge shows it (point at it for its name), a night with
  a full moon is lighter than one without, and the full moon lies on the water. On a night with a full moon, and
  on one with none, the inhabitants are told so when they choose what to do.
- **Homes gather things.** A home that has stood for a day gets a woodpile (a bigger one towards winter), later
  flower boxes while things are in flower and a bench by the door; pumpkins lie before some in autumn, and where a
  child lives a snowman stands in the snow. Whoever the town knows for a trade has it at the door: nets and a fish
  for the fisher, an anvil for the smith, a basket of yarn for the weaver, a sheaf, a chopping block, a dressed
  stone, a sawhorse, a shepherd's crook. Which home gets what follows from the home itself, so it is the same every
  time you look.

  ![A town at night under a full moon: lamps along the paved streets, the fire in the middle, fireflies at the water's edge](images/moon.png)

  *Quietcombe on a summer night with a full moon (day 39, eleven at night). Everyone sleeps indoors; the lamps along
  the streets and the fire burn on.*
- **What they carry** is on their backs: logs, stone, a basket of food, reeds, clay, ore, wool, cloth, bricks, iron.
- **Small life.** Two children with nothing to do chase each other round, and one alone skips about. A feast is
  danced in a ring round its fire. Of an evening, whoever idles by the fire sits down and looks into it. A fish
  rises on the water, butterflies cross the meadow on a spring or summer day, and on summer nights fireflies glow
  where the trees begin. All of this, and what gathers round the homes, is on the page only: it changes nothing in
  the world and is not kept with it.
- **From far above the land is a map.** Zoom all the way out: the land pales, the town's name stands over it with
  what it has grown to, and the names the town gave its places stand round it, each with a thin line to its place.

  ![The whole land from far above, the town's name over it and the names of its houses, bridges and places round it](images/map.png)

  *Quietcombe on its last recorded morning, day 87. The names are its inhabitants' own.*
- **The land has secrets.** Out on every land lie places nobody knows of, up to five of them: a hot spring, a ring
  of old standing stones, a giant tree, a bee tree, a lookout crag (and on a land of its own four more: see "A place of
  its own" above). Whoever comes within two tiles of one finds it. A
  notice says who, what and where; the finder gives it a name; from then on it stands in the picture and on the map,
  and a click on it opens its card. Of a place nobody has found, the page is told nothing.
- **Looking around has a point.** Whoever walks off to look around goes to the nearest part of the land in which
  nobody has looked yet (the land is counted in parts of eight tiles by eight), and whoever has looked around there
  has seen what lies in it. Each takes such a long walk once in two days at the most; in between, a walk is a short
  one, as it always was. The **Town** card says how much of the land is known, and on the map the rest lies under a
  haze.

  ![A land from far above on a town's third morning: its name, the names of its first buildings, and out on the land the four places its people have found, each with the name its finder gave it; the land nobody has looked at lies paler](images/land.png)

  *Quietcombe, two days old: "The Honeybark" is a bee tree, "The Ring of Echoes" a ring of old stones, "The Hot
  Place" a hot spring, "The Tree of Quiet Steps" a giant tree. On a Tiiny the first places are found within a day or
  two, by people out gathering; with the stand-in minds it takes a week or more.*
- **What each place is good for:**

  | Place | What it gives |
  |---|---|
  | The hot spring | A bath of forty minutes: it rests, ends being cold or wet through, and keeps the cold off for five hours after |
  | The old standing stones | Loose stones to carry home, two at a time, until they are gone; and something to wonder about in talk |
  | The giant tree | A place to sit a while: whoever has sat there is glad of it for half a day |
  | The bee tree | Honey: three food at a time, and it comes back within a day (not in winter) |
  | The lookout crag | From up there one sees the land for twelve tiles around: those parts count as looked at, and what lies in them is found. On a winter's afternoon one sees the pack that will come at nightfall |

  Nobody goes out to the same place twice within two days, except to the spring when cold or wet.
- **A pack seen coming.** Whether wolves come is settled at noon, so that they can be seen from the crag in the
  afternoon. Then the town knows what the night will bring: from two hours before nightfall someone can go to the
  tower and stand ready, and when the pack comes it turns back at once, and nobody is woken.
- **Outposts.** Once it is a town it can build out where the land gives most: a jetty with a boat where fish stand,
  a woodcutter's lodge among the trees, a quarry among the boulders, each nine steps or more from the town's
  middle. Within five tiles of one, a stroke of that work brings one more, and a walk brings home twice the load.
  The wall is not drawn round them, and the trails to them wear in by themselves.
- **Whoever is far out does not hear the bell** (beyond thirty-two tiles from where the town gathers), and is not
  called back from a long walk.
- **Gravestones** stand at the edge of the town once someone has died. Point at one for the name, click it for the
  life it stands for.
- **Animals.** Wild sheep graze in small flocks on the far meadows; in a pen you see how many the town keeps, which
  are freshly shorn and which are lambs. Wolves come out of the dark at the edge of the land, and their eyes shine
  at night. Birds cross the picture in small flocks (in autumn in a wedge), and now and then a deer grazes where
  meadow meets forest, far from everyone, and is off into the trees when someone comes near. Birds and deer are on
  the page only: nobody in the town knows of them, and they are not kept with the world.
- **Whoever comes from elsewhere** (the trader, a stranger) is drawn like an inhabitant, with packs on the back or
  a bundle on a stick, and wears a tag with what she or he is. Click one for a card: what the trader took and left
  and what news it carries, where a stranger comes from and what trade it knows.
- **An inhabitant's card** shows who she or he is, how she or he feels and why, what is being done and what is in
  mind. Behind the tabs: nature, manner of speaking and dream, the diary (plans and evening thoughts in the
  inhabitant's own words), the talks (what each was about and what came of it), the friends and what is thought of
  each neighbour, how the last choice was made (the odds the decision model gave, and what the model was told), and
  the life so far as the chronicler tells it. Under **About** you also find her or his things (tools with how much
  use is left in them, clothes in their colours), what practice has made of her or him, the mate, the house, and
  how far the dream of a lifetime has come true. The card scrolls as one piece, and its tabs stay at the top:
  press a tab, and what it holds gets the card's whole height (a slim line above the tabs says whose card it is).
  The button with the two arrows makes the card wider, and the page remembers that.
- **Story** tells the town's days: the chronicle of each day, then talks, quarrels and reconciliations, buildings (who
  laid them out, who brought what), births, deaths (with what the last days were) and assemblies (who came and who
  stayed away, what was proposed and called out, who voted for it and who against). **The land & guests** shows
  what came from outside and what was found out there: wolves, sheep, the trader's visits, strangers, places found,
  a pack seen from the crag. Each has **go to this moment**: the past from just before it, with the camera on
  whoever it is about, played as it happened.
  - **The town so far** is the whole past as a film (also behind **Film** at the top, beside **Watch**, and on
    the Town card): the camera stands still over everything that stands at the end, and the days go by, a picture
    for every world hour (the copies the world keeps of itself, so it starts at once): buildings appear, trails
    wear in, seasons pass. A week takes seven seconds to half a minute, as you choose. **Save as video** plays it
    from the beginning and saves it as a file (where the browser can record a picture; where it cannot, the
    button says so). **Save as GIF** makes a small moving picture that plays anywhere: one picture for every
    world day, at noon, 640 pixels wide, a few hundred kilobytes for a week (it is made in the browser, by a
    file of this program's own). **Save this picture** saves what you see. All of them hold the town alone, with
    the day written on it. A picture of any view can be saved under **Settings**, too.
  - **The chronicle as a book** opens every day's entry on one page that prints well, each with what the day is
    remembered by; the years are headed by the names the town gave them, and the town's stone and its song close it.
- **Town** has four tabs. **Town** shows what the place is (a camp, a village, a town, a city, a great city) and
  what it still needs to become more, who holds its offices and which great works it has
  ([After the city](#after-the-city)), who lives where and in whose house, what is put by, what stands, how far the wall is, the
  customs (with what each of those that count changes, and since when), who stands with whom (circles of friends,
  and who is at odds), the trades and who is known for each, what has been made so far, and how the town grew.
- **Sky**, the third tab, is where you do something to the town: see [Whoever watches](#whoever-watches).
- **Ours**, the fourth, is what the town has made its own: its paintings, its song, the words in its stone, its
  years and the feasts it founded. See [Their own culture](#their-own-culture).
- **Progress**, the tab between them, is what the town has reached, as a tree. The badge in the corner says the stage
  ("town"); press that word and the tab opens.

  ![The Progress tab beside a town: camp, village and town reached on days 1, 2 and 27, the city next with what it asks for, and under it the tree of what the town has reached](images/progress.png)
  - **The stages** stand on one line: camp, village, town, city, great city, each with the day it was reached.
    Under it, what the next one asks for, in numbers: "18 inhabitants: 12 of 18", "22 things built: 22 of 22", a smithy, a closed
    wall round it.
  - **The tree** has nine branches (ten where times are hard): homes (a shelter, a house of one's own, a brick house with a chimney, two
    floors and a garden), food (what the land gives, fields, the store, a pen and its sheep, lambs, the jetty,
    honey), making (the workshop and its stone tools; the weaver's hut, cloth, clothes; the kiln, bricks; the
    smithy, iron, iron tools), the town's works (well, meeting place, monument, paved ways, bridges, the wall from
    its marking out to its closing, lodge and quarry, and each of the four great works through its stages), living
    together (assemblies, customs, feasts, pairs, children, strangers taken in, trade, bynames, dreams come true,
    the dog, and the three offices), whoever watches (something nobody
    can explain, a town that believes, a wish spoken and one answered, the shrine, a name), hard times (fevers seen
    through, the healer's hut, a remedy, the Healer, each kind of calamity come through), generations (weddings, the
    young come of age, a trade passed on, the founders' time over), the land (how much of
    it has been looked at, every place found, wolves turned back), and the trades (whom the town knows as its woodcutter,
    mason, builder, farmer, fisher, weaver, smith, shepherd).
  - **Every entry is in one of four states:** reached (with the day, who did it, and how many there are now),
    under way (with how far it is), possible now, or not yet possible, and then it says what it waits for
    ("needs a kiln", "needs to be a town"). What unlocks what is read from the world's own rules, so the tree is
    right for an older world and for one from the world maker.
  - **look** takes the camera there and opens its card. **The day** beside an entry goes back to that moment and
    plays it. While you look at the past, the tree is the one of that day ("As it stood on day 3").
  - A chip for each branch says how much of it is reached ("6/8"); press it to go there. A branch folds away at a
    press on its name, and stays folded.
- **Look, and Show me.** Wherever a card or a notice names something that stands somewhere (**look** beside a
  building or a place on the Town card, **show me** in the story, **Show me** on a notice, a face anywhere), a
  press takes the camera there within a second, however far off it is, and closer if you were watching from far
  above. A ring goes out from the thing and an arrow bobs above it for five seconds, so that you need not search
  the picture for it. While a building's or a place's card is open, a quiet ring stays under it.

  ![“look” beside the quarry in the Progress tab: the camera has gone out to it, a ring lies round it and an arrow bobs above; its card is open on the left, with who laid it out, what was said then, who brought what and who built](images/look.png)
- **Notices** on the right say what happens as it happens, each with **Show me**.
- **The ribbon at the bottom** is time. Pause, or let the town run at 2× or 4×, or at its own speed: with **Auto**
  it goes four times as fast as usual and takes its time (the usual speed) while there is something to hear or to
  fear: an assembly, a feast or a burial that has opened, wolves close to someone. And it goes no faster than the
  Tiiny can choose for all of them: a big town eases off until nobody stands waiting for long, and the button says
  how fast it goes then ("Auto 2.7×"). Drag the ribbon to go back to any
  moment; **Play** plays the past from there; **Back to now** returns to the living town. Looking at the past
  never changes the world.
- **The past plays as it happened.** Its first three speeds are the town's own: 1× is one world minute in two
  seconds, and at 1×, 2× and 4× every minute is shown and walked through, a talk is said line by line as it was,
  and with voices and the sound on its lines are spoken again. Three more cover ground: ten minutes, an hour or
  six hours a second. **Go to this moment**, wherever it stands (a talk on a card, an entry of the story), always
  plays at 1×. While the past stands still, the arrow keys step a world minute (with Shift an hour), and the space
  bar plays and stops.
- **Nights pass quickly.** Once every inhabitant is asleep and nothing stirs (no wolf about, no guest on the road,
  nothing left for the Tiiny to write), the hours until morning go by in seconds, eight of them in about twenty,
  whatever the speed; the badge says "the night passes". As soon as someone wakes, the town is back at its pace. On
  a Tiiny a whole night, from ten to six, took one to one and a half minutes this way: some are up past midnight,
  and the evening's thoughts are written first. It can be switched off under **Settings**.
- **How it runs** (under **Settings**) says in numbers what you see: how many pictures a second the page shows,
  how long one takes to work out, how evenly the town's minutes arrive, and how long whoever has finished something
  waits for the next choice (in the town's own minutes, with how many choices a minute the Tiiny answers, and how
  fast Auto runs the town for it). The ground is kept as ready pictures
  (in patches, drawn again only where a trail wears in, the season moves on, or you come closer), and so is what
  grows on it, which makes a picture cost a quarter of what it did from far above: 7 ms instead of 30 in a window
  of 1920 by 1080 (measured in Chromium; a picture has 16.7 ms at sixty a second). Where a browser still cannot
  hold about 45 pictures a second (a very sharp screen, drawn without a graphics card), the page makes its
  picture of fewer pixels, a step at a time, and tries the sharper one again now and then; **Always sharp**
  switches that off.
- **Worlds** shows your other worlds over the running town, and lets you stop this one.
- **The speaker** switches on sound: a pop for a notice, a tune when a building is finished, a chime for a birth,
  rain, wind, thunder, birds in the morning and crickets at night, an axe or a hammer near the middle of the picture,
  the bell that calls the town together, the murmur of the assembly and its cheer or grumble at the count, the
  howling of wolves, a sheep's bleat, and the inhabitants' voices if the town has them. The page is silent until
  you press it. Work stays in the background: of all who swing the same kind of tool only the nearest is heard,
  one stroke in 0.7 seconds at the most, and from far above hardly at all (the pick is a dull knock of stone);
  **Sounds of work** under **Settings** switches the tools off altogether.
- **Voices** (under **Settings**, for a town with full minds): the Tiiny's voice model speaks what the inhabitants
  say. Each inhabitant has a voice of her or his own, a woman's for a she and a man's for a he, and keeps it: it is
  stored in the world's file, so it is the same tomorrow, after a restart, and on another computer. How the voice
  comes about depends on the voice model:

  | Voice model on the Tiiny | Each inhabitant's voice | A line takes |
  |---|---|---|
  | one with voices of its own (`Supertone/supertonic-3`) | one of its five women's voices for a she, one of its five men's for a he, played a little faster or slower (and so higher or lower) for each inhabitant: twenty-five different ones of each, a child's higher still, an elder's lower | about 1.5 s |
  | one that makes a voice from a description, and one that copies a voice (`…-VoiceDesign` and `…-Base`) | made once from a description of the inhabitant (a young woman, an old man, a small girl …); every line is then spoken in that voice | about 6.7 s |
  | only one that makes a voice from a description | described anew for every line: the voice can change from line to line | about 4.4 s |
  | any other | one voice for all, played higher or lower for each | |

  On an inhabitant's card, **Hear her voice** (or **his**) plays a sample and **Another voice** gives her or him a
  different one for good. Voices are only made while a page has its speaker on. A line is spoken before it shows, so words and voice
  come together, and the two who talk stay together until it has been heard. **Nobody talks over anybody:** one
  talk is spoken at a time. While its line sounds and the answer is being written, what others say elsewhere in
  the town shows as words over their heads and gets no voice; whoever you follow is heard before anyone else; and
  should two lines fall together all the same, the second waits its turn on the page. In the story and in an
  inhabitant's talks, the small speaker beside a line of the past has the Tiiny speak that line again.

## How an inhabitant thinks

1. **The body** (plain code): an inhabitant gets hungry and tired, walks, finishes what was started. Whoever is
   starving eats what she or he carries and, carrying nothing, goes for food unasked: to the store if that holds
   some, otherwise to the nearest food anywhere on the land. Whoever is exhausted falls asleep. Whoever goes to
   sleep at night sleeps until morning (early risers until dawn, the others up to forty minutes longer), unless
   hunger wakes them, or the howling of wolves, or rain and cold under an open sky. Every other choice is the
   model's. (Before, a sleeper was rested after half an hour and asked what to do next all night long: in a town on
   a Tiiny, a fifth of all choices were "sleep", chosen again, and more than a third of all choices were made at
   night. Now it is three in a hundred.)
   **A choice does not hold the town up.** The decision model takes half a second to a second for one, and when
   the bell rings ten are due in the same minute. The town used to wait for each of them: at four times the usual
   speed, where a minute lasts half a second, it stood still for a moment at every single choice, and for four to
   eight seconds at the bell. Now the choices are made beside the world, one after the other as before; a minute
   never waits longer than it lasts, and whoever is still choosing stands and thinks ("thinking what to do")
   until the answer is there. Only when someone has waited ten seconds does the town wait too: a Tiiny that is
   slow slows the town, it does not leave it standing about. (A town run without its page, and every test,
   waits for each choice as before.)
   **Two choices are on their way at a time.** The Tiiny answers them one after the other, but a second one that
   is already there is answered the sooner (twelve choices in 9.7 s instead of 11.3; three at a time are no
   quicker). And **a choice that was made a moment ago is carried out if it still can be**: the world offers only
   the nearest few to talk to, that list changes from minute to minute in a town of twenty, and one chosen talk in
   six used to be refused because the neighbour, a few steps away, was no longer on it.
   **How long they stand between two tasks depends on how many they are and how fast the town runs.** A Tiiny
   answers about one choice a second, whatever is asked of it: both questions of a choice in one request take
   longer than one after the other (3.5 s instead of 1.6), and a shorter text saves a tenth of a second and changes
   what is chosen. A town of twenty at four times the usual speed asks for one choice a second. Measured on a town
   of that size, 26 minutes each way:

   | | before 6.1 | 6.1 at a fixed 4× | 6.1 with Auto |
   |---|---|---|---|
   | they stand between two tasks (median, their own minutes) | 9 | 10 | 3 |
   | one in ten stands longer than | 18 | 18 | 11 |
   | chosen talks the world refuses | 1 in 6 | 1 in 14 | 1 in 22 |
   | choices carried out in one of their days | 367 | 400 | 478 |
   | the town's speed between scenes | 4× | 4× | 2.7× (1.3× to 4×) |

   At a fixed speed what 6.1 gained went into more getting done, not into less standing: the Tiiny was busy nine
   tenths of the time either way. So **Auto runs the town at the pace the Tiiny keeps up with**: the pace at which
   they wait five of their own minutes for a choice, between the usual speed and four times that. A town of ten
   goes at 4× (the Tiiny keeps up with ten: they stood three minutes there before); this town of twenty went at 2.7×, and for a minute or two each morning, when all twenty wake and
   want a choice at once, at 1.3×. A speed you set yourself stays what you set: there the page tells you once that
   the town asks more than the Tiiny answers, with a button for Auto, and **How it runs** under Settings says it at
   any time.
2. **The choices** (the decision model): whenever an inhabitant has nothing to do, the model reads who she or he is,
   how she or he feels, what the town is like, what was done lately and what is in mind, and gives odds for
   everything that is possible right now. A careful one takes the likeliest; one that takes chances follows the
   odds as they are.
3. **The thoughts** (the chat model): a plan each morning, the talk when two meet, what one makes of the day and of
   a neighbour in the evening, what is proposed and called out at the assembly, a name for what was built or for a
   place found out on the land, and, for whoever you follow, what goes through the mind in passing. (A name that
   carries another thing's word, a pen called "The Old Bridge", one that only says what the thing is, "The New
   Shelter", "The Hot Spring", one that is a sentence, "The Tree Is Old", and one that something else in the town
   is called already, is asked for once more, and rather left out than kept.) The embedding model helps to remember what
   matters to the moment, and notices when a line only sounds new.

The world has the last word: a model only ever picks one of the things that are possible, and nothing a bot says
reaches beyond the town. Words turn into deeds because the decision model reads them: a bot with "today I fetch stone
so we can build a store" in mind fetches stone.

- **She and he.** Every inhabitant is a she or a he: half the founders each, a child by chance (leaning a little to
  whichever the town has fewer of). The town speaks of its own that way everywhere: in what the models are told
  ("Mina (she), called the Wanderer … She has no bed."), in what they write, on the cards, in the story. The models
  are told who is which; where one still writes "he" of a she (or the other way round) in a sentence that names
  her, the word is put right before it is shown. Only things are "it".
- **Everyone can be told apart.** Names begin and end unlike each other, and each inhabitant has a byname ("the
  Wanderer"), a quirk, a liking, a manner of speaking ("answers a question with a question") and a dream that
  nobody else in town has, for as long as there are enough to go round. Some quirks show: one hums while she works,
  one jumps in puddles after rain.
- **Building is done together.** One walks to the place and marks it out; others bring the rest of the wood and
  stone; then whoever chooses to works on it, an hour at a time.
- **Things to make.** Besides food, wood and stone the land has reeds at the shore, clay in the soil and ore in the
  rock (scarce). Once the town has a store and a workshop it can build a **weaver's hut**, where reeds become cloth
  and cloth becomes clothes; with a well, a **kiln**, where clay is fired into bricks; and with bricks a **smithy**,
  where ore is smelted into iron. Nothing is made that nobody needs: reeds, clay and ore are only fetched while
  something waits for them, cloth is woven while someone lacks a garment, iron smelted while someone could use a
  tool of it.
- **Tools.** Whoever has done a kind of work a dozen times can make a tool for it at the workshop: an axe for wood,
  a pick for stone, ore and clay, a hammer for building, a hoe for the fields, a rod for fishing. With a tool of
  stone that work goes a third faster, and it lasts about eighty uses. Whoever does a great deal of it can forge one
  of iron at the smithy: almost twice as fast as bare hands, for about three hundred uses. Then it breaks, and a new
  one is wanted. You see what is in a hand: a forked stick, grey stone, bright iron.
- **Clothes.** A cloak halves what the cold costs and keeps the rain off, a hat keeps the rain off, a scarf keeps
  out some of the cold. Each has a colour of its own, is made for oneself or for a friend or a child who has none (a
  gift is remembered), lasts two weeks, and shows on the creature and in its portrait.
- **Trades.** Every piece of work is practice: after thirty pieces one is practised (a tenth faster), after a hundred
  skilled (a quarter), after two hundred and fifty a master (two fifths). Whoever has done most of a kind of work is
  the town's woodcutter, mason, builder, farmer, fisher, weaver or smith, and the models are told so. A child
  starts with a little of what its parents are best at.
![A walled town at noon in the autumn rain: brick houses with gardens, paved streets with lamps, a tower at the corner of the wall, a bridge to an island and another beyond it](images/grown.png)

*Quietcombe on day 44. It paved its first stretch of street on day 2, built its first bridge on day 5, raised its
first house in brick on day 10, marked out the wall on the evening of day 28 and closed it three days later.*

- **A camp, a village, a town, a city.** A place is what it has grown into, and never less again. A *village* has
  four inhabitants, five things built, and among them a shelter, a store and a field. A *town* has twelve
  inhabitants, twelve things built, a workshop, a well, a meeting place and a weaver's hut. A *city* has eighteen,
  twenty-two things built, a smithy and a closed wall. The models are told what the place is and what it still
  needs, so a plan can be about that; the story marks the day.
- **Trails and paths.** Where they walk the ground wears: after a dozen steps on a tile a trail shows, and it makes
  forest as quick to cross as meadow and rock quicker than it was. A trail nobody walks grows over within days. A
  village can pave what is trodden deepest, a stone a tile: on a paved path everyone walks at full pace whatever
  lies under it. A village paves its busiest way (two dozen tiles), a town its streets, and a town lights them:
  lanterns stand along its paved paths at night. **No path runs through a field:** nothing is laid out on a
  paved stretch, and a field not on a trail while other soil lies close by; where something is founded, the
  trail under it is gone; nobody paves a tile on which something stands; and stepping onto a field takes as long
  as stepping onto rock, so that whoever can goes round the crop and the trails bend round it.
- **Bridges.** A village with a workshop can build a bridge: straight across up to six tiles of water, either to
  land nobody can reach on foot or where it saves a walk of two dozen steps or more round the water. It is one work
  from shore to shore (wood and stone for every tile of water); you see the posts go in and the planks being laid.
  When it stands, the land beyond is theirs: its trees, its stone, its ore.
- **Houses of their own.** In a village with a shelter, a store and a workshop, a grown inhabitant can build a house
  (two can be going up at a time): its builder's own, and of whoever its builder has a child with; their
  children live there too. Working on one's own house is offered with the other things one can do for a home, so
  that it isn't forgotten over the town's works (in the town above, one house was begun in four days and never
  finished: only one could be built at a time, and its owner was at the wall). Under a roof of one's own one rests better than in a shelter. A house can be raised
  twice: with a kiln, to walls of brick and a chimney; in a town, to two floors with a garden. Neighbours can lend a
  hand, and the town's own works come first: bricks the smithy or a tower still waits for are not for a private
  wall. A house outlives its builders: it goes to whoever still lives in it, and one that stands empty can be moved
  into. Shelters stay for whoever has no house, and no more of them are built than those need.
- **The wall.** A town can mark out a wall: a ring two tiles outside everything that stands (the fields may lie
  before it), with a tower at every corner, a gate in every side where the most feet go, one more gate wherever land
  would otherwise be cut off, and nothing where the ring runs through water. It is built part by part, two parts at
  a time: stretches of up to four tiles (stone), gates (stone and wood), towers (stone and bricks). A part that
  stands lets nobody through; a gate does, so the trails soon run through the gates. When the last part stands the
  wall is closed: from then on no storm undoes work on anything that is being built inside it. A wall never cuts
  ground off: what lies beyond a bridge counts too, and when a bridge is marked out after the wall, the tile of
  wall where it lands becomes a gate (also in a wall that already stands, and in a world from an earlier version).
  And nobody is walled in: whoever a finished part would shut in (standing on it, or on the place of the part beside
  it, with wall and water on every side) steps down to the nearest ground from which the town can be walked to.
- **Food always has room.** A creature carries food beside the wood and stone, the store's limit counts food only
  (wood and stone lie in its yard), wood and stone are only fetched while something can be built from them, and a
  harvest that can't be carried stays on the field. Food is fetched from the store by whoever has hardly any left,
  and goods are carried there by whoever really has some to bring (in a town on a Tiiny every fourth choice had been
  a walk to the store and back). When someone dies, the story says what the last days were.
- **The weather is a force.** It follows from the world's seed and the time, so the past always shows the same sky.
  Rain makes berries and fields grow faster. Nobody fishes in a storm, a storm undoes some of the work on unfinished
  buildings, and being out in one tires. A cold night without a roof costs health: a fed creature recovers by day,
  a hungry one doesn't. The models are told the weather in words, and a creature that is freezing says so.
- **A talk is a scene.** When two meet, the code chooses what their talk is about from what is really there: news
  the other hasn't heard, hunger, the cold, a feeling and its cause, the weather, a dream, gossip, what they said
  last time, a grievance. The chat model writes the whole short talk as a script, each line in its speaker's own
  manner, and a line that ends it with what came of it. The lines are said one after the other, and what came of
  the talk is what the two remember. Only what was said is kept: what a creature does ("Wimko hums a tune and walks
  off") is nobody's line.
- **Nobody says the same thing over and over.** A line is left out when it repeats what its speaker said before or
  has just been told, uses a run of four words its speaker has used twice lately or the whole town keeps using,
  recites its speaker's plan, or means the same as one of its last thirty lines. If nothing of a talk could be
  said, it is written once more about something else.
- **Talk has consequences.** After a talk the decision model says how it left the two: closer, as before, or further
  apart. Kind words make friends. Hard words leave two sore at each other for days, and a quarrel leaves them angry
  as well. In the evening each forms a view of whoever it dealt with most ("Yorka never lifts a hand at the
  shelter"); a view that is cross enough rankles too. Whoever is sore says so to the other's face when the two meet
  again, and how that goes follows from who they are: a generous one says sorry, a stubborn one gives as good as
  she or he gets. So a grievance is had out, forgiven, or grows into a feud between two who can't stand each other.
  Whoever is sore at a third speaks ill of that one, and a listener who agrees thinks a little less of the third:
  that is how a town comes to have camps. The story, the notices and an inhabitant's card tell all of it.
- **Feelings have causes.** Finishing a building makes proud, a birth joyful, a refusal hurts, a quarrel angers, a
  death is mourned (and whoever had food while a friend starved is not forgiven quickly). They show on a face, and
  the models are told.
- **The assembly.** At five in the afternoon a bell rings: every day once the town has a meeting place, before that
  every third day, round a campfire in its middle (never in a storm, and not in a town of fewer than three
  grown-ups). Work stops, and whether to go is everyone's own choice: the decision model is told that the bell has
  rung, and whoever is starving or worn out sees to that first. Those who go walk there and stand in a ring round
  the fire; children come along. It opens when half the grown-ups are there and nobody else is on the way, at the
  latest an hour and a half after the bell. (The bell rings at five because that is when a town is still
  up: in a town on a Tiiny, half of ten were asleep by seven on each of the first two evenings.)
  - One of them **proposes a custom** aloud: one of her or his own making, in words the chat model finds (one in
    the mould of the customs proposed before it, ending in the very words two earlier ones ended in, is asked for
    once more in other words, and else not proposed that evening), or, on
    an evening on which the world has some on offer, one that changes something (see **Customs that count**
    below). Everyone who stood there when it opened **votes** (the decision model, each for herself or himself;
    whoever comes late has no vote).
  - Two to four of them **call out** what they make of it. Who speaks, and for or against, follows from the votes;
    the chat model only finds the words, each in the speaker's own manner. What is said to everyone stands in a
    bigger, bolder bubble and, with voices on, is spoken.
  - Then **the count**: a green leaf or a red cross over every head, the result over the fire, a cheer or a
    grumble, and they go home. A custom that is kept becomes part of what everyone knows; one that is voted down
    leaves its proposer sore at whoever said no.
  - Who came knows the others a little better. **Who stayed away is noticed:** the story names them, and the next
    day whoever was there asks why.

  - **A newborn is shown to the town** at the first assembly after its birth: a parent holds the child up and says
    its name, and everyone who stands there knows the child a little from then on.
  - **Two who are sore at each other may be called to have it out before everyone:** when a grudge between two who
    stand there is more than a day old (and not on two evenings running), that is the evening's matter instead of a
    custom. Who they are, and some chance, decides whether one says sorry and it is made up or each keeps to their
    view; the chat model writes what they say, loudly, and the town hears it.

  A town without full minds gathers all the same and keeps company; on an evening on which the world has customs
  on offer, one of them proposes one and the others answer by who they are.
- **Customs that count.** A custom of the town's own making is words: everyone knows it, and the models read it.
  The world also has a catalogue of customs that change how a town lives or how it looks, each with what a town
  needs before it fits. On about every second evening up to three of those that fit are on offer. Whoever proposes
  is asked which of them, or one of her or his own making instead (one question to the decision model, which
  follows her or his nature); the chat model finds the proposer's words for it, which stand if they say it (else
  the catalogue's plain sentence does); and whoever votes or calls out is told what it would change. A town keeps
  five of them at the most.

  | A custom | What it changes | On offer once |
  |---|---|---|
  | a day of rest | every fifth day nobody builds, fetches wood or stone, or makes things, and company counts double (food and the fields are seen to) | it is a village |
  | work laid down at dark | from eight in the evening until morning no work is on offer, and everyone rests a little better | a shelter stands |
  | a watch by turns | on winter evenings it is someone's turn to stand at the tower: a pack that comes turns back at once, and the town sleeps on | a tower stands, in a land with wolves |
  | a tree for a tree | near the town a felled tree is planted anew, and comes back twice as fast | a workshop stands |
  | a feast at every full moon | every eighth evening the bell rings for a feast, while the store holds enough | the store is full |
  | strangers are welcome | a stranger who asks to stay is more likely taken in: whoever answers is told the town's custom | it is a village |
  | enough as we are | the other way round: a stranger is more likely sent on (taking up one of the two ends the other) | it is a village |
  | doors of one colour | every door and shutter is painted in the proposer's favourite colour | three homes stand |
  | a lantern at every door | lit at night | three homes stand |
  | flowers at every window | from spring to autumn | two homes stand |
  | a flag | flies over the meeting place and on every tower, in the proposer's colour | a meeting place stands |

  A custom the town has kept for five days can be **put to the vote again** by someone who likes it little:
  everyone is asked whether to keep it, and with more against it than for it, it ends. The Town card lists every
  custom with what it changes and since when; the story and the notice say what a vote changed; on a day of rest a
  notice says so in the morning. What the customs change in the picture (doors, lanterns, flowers, the flag) is
  drawn by the page from what the town keeps, and is in the film of the town's past from the day it was taken up.

  ![A town gathered round its fire in a summer storm; beside it the Town card lists four customs, each with who proposed it, what it changes and since when](images/customs.png)

  *Quietcombe on the evening of day 70. The Town card lists the customs the town keeps: who proposed each, what it
  changes, and since when. Since the day before there are flowers at its windows, too.*
- **Feasts.** On the third day of autumn the town keeps the harvest feast, on the fourth day of winter the feast of
  the long night, on the first day of spring the thaw feast, and on the evening after it has become a village, a
  town or a city, a feast for that. The bell rings as for an assembly, but nothing is voted on: whoever comes eats
  from the store (two each, also whoever comes late), one of them says a few words to everyone, they sing, each a
  tune of its own, under lanterns strung round the fire, and are merry for the rest of the day. Half of the grudges
  between two who are both there are let go.
- **The graveyard.** Whoever dies gets a stone with flowers in the graveyard, a quiet place at the edge of the town
  that is chosen when it is first needed (the dead of earlier days get their stones then, too). At ten the next
  morning the bell tolls, low and slow: whoever knew the dead (had talked with them more than once, was fond of
  them, or is kin) is called, stands at the grave, and the one who was closest says a few words of farewell.
  Whoever took leave is a little lighter for it. Click a stone to read the life it stands for.
- **Children.** A she and a he who are close, with a bed and food for one more, can raise a child. The choice says
  so ("raise a child together with Olo, whom she is close to: the town has a bed and food for one more"), and the
  one who is asked reads who asks and that there is room. In a town the question is put every four days at the
  most, whatever the answer was: a town is not asked for a child every hour, and not full of people who were
  turned down that day. (Before 6.1 the choice read "raise a child together with Olo" and got odds of 0.017 at the
  median on a Tiiny: never the 0.04 from which a choice is drawn. A town of twenty had three births in 87 days.)
- **Pairs.** A she and a he who raise a child are a pair from then on, and the models are told so ("Olo, her
  mate"). They raise their further children with each other, and they live under one roof: in the house of
  whichever has one (the finer, if both have; the other then stands empty for whoever has none), or side by side in
  the shelter. When one dies the other is alone, and may one day be a pair with someone else.
- **Dreams can come true.** Each inhabitant longs for one thing all its life, and each of the twenty dreams hangs on
  something the world can see: a house of one's own within three tiles of water (whoever longs for that marks its
  house out there), a child that grows up, having stood on the far shore, sixty visits from neighbours, one friend
  who is as fond as one is oneself, ten days without a cross word, a custom of one's own taken up, the biggest fish
  anyone has caught, everyone with a bed on the first day of winter, growing old with three friends. The card
  shows how far it is. When it comes true the town is told, the story and the ribbon mark it, and that one is
  happy through and through for three days.
![An autumn evening: the town stands round the fire, and a stranger among them has asked whether she may stay; sheep in the pen, a dog at its owner's heels](images/stranger.png)
![A winter night in the snow: three wolves come out of the dark towards the town, whose windows and lamps are lit](images/night.png)

*Quietcombe. On day 18 Bruren, a stranger who came at two in the afternoon, has asked the assembly whether she may
stay. Four called out what they made of it, and the count was six to four for her. Ten days later, at ten at night,
three wolves came out of the dark; of the wall only the first part stood, and four of the town ran from them. Since
day 33 the town keeps watch at its tower on winter nights, and wolves that came after that turned back.*

- **Sheep and a pen.** A new land has a flock or two of wild sheep, three or four each, on meadows a dozen to
  thirty steps from its middle. A town with a weaver's hut can build a pen (10 wood, room for six). Then someone can
  go out to a flock and herd it home: the sheep come along at the herder's heels, as many as the pen takes with two
  places left free. Sheep in a pen are shorn every third day, a piece of wool each, and two pieces of wool become
  cloth at the weaver's in half the time reeds take. On the first day of spring there are lambs: one for every two
  sheep, as far as the pen has room (the two free places are theirs). Once every pen is full, a town of seventeen
  or more can build another. Whoever herds and shears most becomes the town's shepherd.
- **Wolves.** In a world with wolves, a pack may come at dusk on a winter night, from the edge of the land: (a season lasts seven days, so in a world that begins in spring the first winter is days 22 to 28; the Town
  card says when winter begins, and a notice says so on its first morning) two or
  three on about four nights of ten where they are shy, three or four on three nights of four where they are bold.
  Their howling wakes the town, and everyone chooses anew. They go for whoever is alone outdoors (no roof, nobody
  within two steps, further than four steps from the fire), for sheep, and for the food in a store. A bite costs
  strength, but never the last of it: nobody dies of a wolf alone. A sheep is enough for the whole pack; from a
  store each wolf takes four pieces of food. Whoever sees one within six steps runs for home. What keeps them off:
  a roof, company, the fire of the meeting place, and a closed wall, behind which sheep and store are safe. And once
  a tower of the wall stands, someone can go and keep watch at it: wolves turn back from a town that is watched. At
  dawn, or when they have had what they came for, they go back where they came from.
- **The trader.** Once the place is a village with a store, a trader comes every fifth day at nine in the morning,
  along the same way each time (where a trail wears in), and it is the same trader every time. At the store the
  trader takes twelve of whatever its yard holds most of beyond what the town keeps, and leaves six of something
  the town has use for and hasn't got: iron, bricks, cloth, ore, clay or reeds, or food when the store is low. A
  town with nothing to spare, or lacking nothing, is told the news all the same: the trader carries two pieces of
  news from other towns on every visit, and whoever comes over to talk hears one. What was heard is something to
  tell a neighbour for the next two days. After a good three hours the trader goes on (and waits a while longer
  for whoever is on the way over for a word, two hours at most).
- **Strangers.** Every ninth day, at two in the afternoon, a stranger comes to a village that has a bed free, with a
  past of her or his own and a trade she or he is practised in, and waits by the fire. At the next assembly that is
  the evening's matter: the stranger asks aloud to stay, everyone who stands there answers (the decision model, each
  for herself or himself, told who asks and what the town has: a bed, and how full the store is), two to four call
  out what they make of it, and the count is shown over the fire. With more for it than against, the stranger lives
  in the town from that moment, as one of them. Otherwise, or when no assembly hears the question within two days,
  the stranger walks on. In a town without full minds those who stand there answer by who they are.
- **At midnight the day is written into the chronicle,** from what really happened.
- **Children** are born to a she and a he who are close, where the town has a free bed. They take after their
  parents, and grow up. The old die.

### Meeting them

![An inhabitant's card with two questions asked and answered; beside it the one who was asked, his dog at his side](images/meet.png)

*Two questions asked on Yormi's card in Quietcombe, and his answers; out on the land Yormi himself, with Tiko, the
dog that has taken to him. (The words are those of a larger chat model, Qwen3.6-35B-A3B.)*

- **Ask an inhabitant.** An inhabitant's card has a tab **Ask** with a field for a question (and "ask her
  something" under her name leads there). She or he answers in one or two
  sentences, in her or his own manner: the chat model writes it from who she is, how her day went and what she
  remembers that bears on the question (looked up by meaning). With voices on, the answer is spoken. It drives
  nothing: the town knows nothing of the question, she does not remember having been asked, and it counts against
  the chat model's share for the hour like a passing thought. What was asked and answered is kept in your browser
  only. It needs the chat model (a town that only chooses finds no words), and whoever is asleep answers in the
  morning.
- **Ask the town.** The **Story** card has a field at its top: "Ask about the town…", with three questions to try
  ("Who is the newest in town?", "Has anyone come close to death?", "Who builds this town?"). The town's
  chronicler answers in one to three sentences, from what the town's record holds and from nothing else:
  - **Facts first.** The program puts the record into plain sentences, without asking any model: the town's own
    line; who came when (the founders, strangers taken in with the vote and where they came from, strangers sent
    on, children with their parents); for every inhabitant who she or he is, what she does and has built, where
    she lives and with whom, and how hard she has had it; the town as a whole by what is asked most (the newest,
    the nearest anyone came to death, who went hungry, wolves, whom the town knows for which work, who builds,
    pairs and children, quarrels, customs, what it still lacks); everything in the Progress tree with its day; and
    the chronicle of every day. A town of twenty on its 87th day: 277 sentences, made in a tenth of a second.
  - **How hard each has had it** (the lowest health, the worst hunger, hours of going hungry) is read from the
    world's hourly copies, once (four seconds for two thousand copies) and kept with the world.
  - **What bears on the question** is picked by its words and by the embedding model (how alike a sentence is to
    the question): a dozen sentences at the most, and a day that is named ("what happened on day 54?") brings
    that day.
  - **The chat model gets only those**, and is told to use no name, number or happening that is not among them,
    and to say so when the record does not tell. A sentence of its answer that names an inhabitant, or gives a
    number, that it was not given is left out, and the page says so.
  - **Under each answer** stands what it was drawn from: days to go to, faces to open, and every sentence the
    chronicler was told, so that an answer can be checked.

  It drives nothing: no event, nobody in the town hears of it. It counts against the chat model's share for the
  hour, and questions and answers are kept in your browser only. It needs the chat model.
  **How far to trust it** (twelve questions about a town of twenty, asked on a Tiiny on 2026-12-01, every answer
  read against what the chronicler had been given): with Qwen3.6-35B-A3B all twelve answers held, and one
  sentence was left out for a number nobody had given it. With Qwen3-8B ten held; one gave two of the town's
  customs to the wrong proposer, and asked for a king it said "the town has no ruler", which the record does not
  say either way. Neither named anyone it had not been told of. An answer takes four to five seconds on a Tiiny
  that does nothing else (the first one three more, while the embedding model reads the town's sentences), and
  five to twenty beside a town of twenty at 4×, where the chat model has the town's talk to write as well.
  Where a model that keeps closer to the record is on the Tiiny, the field says so and offers it.
- **Send a dream.** Once a world day, one sentence for one grown inhabitant (under **Ask** on the card). It
  enters the world as a command like any other, so the past plays the same. It is with the dreamer for a day: the
  models read "Last night … had a dream that is still with her: …" before every choice and before the next plan,
  and she remembers it. The story marks it as sent by whoever watches the town.
- **Bynames from deeds.** What someone has done can become what the town calls her or him: the Sentinel (turned
  the wolves back from the tower twice), the Finder (found two places out on the land), the Farwalker (the first
  to cross the water to land nobody had set foot on), the Peacemaker (made up three quarrels), the Lawgiver (two
  customs of hers or his were taken up), the Open-handed (gave of her or his food six times), the Angler (the
  biggest fish anyone has seen), the Shepherd (the one the town knows for its sheep), the Heard (asked whoever
  watches over the town twice, and was answered twice). The first to get there is
  called so from then on, and nobody else; whoever has earned one keeps it. The models are told, and the story and
  the ribbon mark the day.
- **Stories by the fire.** From half past seven in the evening, when three or more are still up near the meeting
  place, the oldest of them tells a day of the town's own past as the chronicle has it: two or three sentences,
  said to everyone (and spoken, with voices on). Whoever sat there remembers it, a child most of all. Once a day,
  in a town that has a chronicle.
- **A dog.** From the trader's second visit on, a dog runs beside the trader while the town has none. It takes to
  the first grown inhabitant who comes over to talk with the trader, and stays: at the heels by day, asleep at the
  door while its owner sleeps indoors. Its owner names it. With a dog the sheep are herded and shorn in half the
  time; a wolf does not take its owner for alone; and when a wolf comes within six steps it barks (once a night):
  its owner is awake at once, and the wolf stops short. If nobody comes over, the dog goes on with the trader and
  comes again. When its owner dies it takes to whoever was closest to her or him.

### Being one of them

![An inhabitant led by whoever watches: his card says “hand back”, and a bar above the time ribbon says “You lead Mido: waits for you: what now?” with what he could do; behind it five of the town are building a bridge](images/play.png)

*You lead one of them: the bar says what he is at and, when he has nothing to do, what he could do now.*

You can be one of them. Their choices are made by a model; for one inhabitant at a time they can be yours.

- **Lead one of them.** An inhabitant's card has **lead her** (or **lead him**). From then on the model is not asked
  for her: a bar above the time ribbon says what she is at and, whenever she has nothing to do, what she could do
  now. It is the world's own list, the one a model reads, sorted by kind (find food, cut wood, break stone, eat,
  sleep, company, fields, build, make, work on a site, places, the assembly …); a press chooses.
- **Or point.** A click in the picture offers what she can do with what you clicked: free ground (**Walk here**,
  or **Build a … here**: the world says whether something can stand there), a tree, a rock, berries, reeds, a
  fishing spot (**Cut wood here**, and it is that tree), a neighbour (**Go and talk**, **Give food**), a site or a
  building, a place out on the land.
- **The body stays hers.** Hunger, sleep and cold apply as to everyone; a starving body eats by itself.
- **The town waits a little.** While she stands and waits for your choice the town goes at the usual speed,
  whatever speed is set; while she is at something, at the speed you set.
- **When you are away** (the page closed, or nothing chosen for a minute and a half while she stands idle) she goes
  on by herself, in character; **Take over again** makes her yours once more. **Hand back** ends it.
- **A talk is yours to say.** When you have walked over to someone, the bar has a field: what you type she says,
  and the other answers in her or his own manner (the chat model, as that inhabitant; spoken, with voices on).
  Up to four lines; **End the talk** ends it, and it is weighed like any other talk (it can make friends, and the
  other remembers it). **Let her find the words** hands the talk to the chat model for both, and so does typing
  nothing for a while. When someone comes over to you, they speak first.
- **At the assembly** the town waits a moment for you. Before anyone proposes: a field for **a custom in your
  own words**, which she then proposes and the others vote on. When someone else proposes, or a stranger asks to
  stay: **For** or **Against**; if you say nothing, she votes as herself.
- **Or come as someone new.** The People card has **come as someone new**: a name, she or he, and where you come
  from. A stranger of your making walks in from the edge of the land, like any stranger, and waits by the fire.
  When the bell has rung and the town is gathered, the bar asks for your plea, and what you type is what the
  stranger says. The town answers as it answers any stranger. If it says yes you live there from then on and lead
  the one you came as; if it says no the stranger walks on, and you can lead one of them or come again.
- **In the record it is all ordinary.** Your choices and lines are commands like a model's, kept with "you" as
  who made them, so the past plays the same; the story marks where you took someone by the hand and where you let
  go. Nothing needs a Tiiny but the words: in a town with stand-in minds you lead, point and build, and nobody
  answers.
- **What it is not:** an action game. The world moves in its own minutes; you say what to do and watch it done.

### Whoever watches

![Rokna stands at the shrine and says “You watch over us. Please let the rain fill the fields.”; beside the town the Sky tab lists six deeds and her wish, with a button to grant it; the Town button carries a star](images/sky.png)

*Rokna asks for rain at the shrine, and the Sky tab offers to grant it. (A recorded town, set up for the picture: her
words are the ones a Tiiny wrote for her when this was probed.)*

They do not know that you are there. Since 7.0 you can do things to the town that nobody in it can explain. What
they make of that is theirs.

- **One deed a world day,** from the **Sky** tab of the Town card:
  - **Send rain.** It rains until the end of the stretch of sky after next (six to nine world hours). Fields and
    berries grow faster, as under any rain. In winter it is snow.
  - **Clear the sky,** for as long, whatever was coming. A storm ends at once.
  - **Leave food, wood or stone:** a crate by the fire, with 14 food, 12 wood or 10 stone. It goes into the store
    (in a camp without one, into the arms of whoever stands nearest), and the crate lies there for half a day.
  - **Show a sign:** a rainbow by day, a light with a long tail by night, for three world hours.

  A button is grey when its deed can't be done just now, and says why: it rains already, or today's deed is done.
  A deed enters the world as a command like any other, so the past plays the same, and a past day shows the sky it
  had.
- **What they make of it.** Every grown inhabitant believes, more or less, that someone watches over the town:
  "rain is only rain", wondering, believing, certain. Whoever is awake and sees a deed believes more (a sign most
  of all; a gift is seen by whoever is near the fire), and whoever sleeps through it only hears of it. The curious
  come to it sooner, the stubborn later. It fades a little with every day on which nothing comes. Children make
  nothing of it yet.
- **The models are told.** Before every choice and every line, one sentence says what this inhabitant makes of it
  ("Sena believes that someone watches over the town."), and for a day after a deed what happened ("Today rain
  came out of a sky that held none."). So it shows in what they choose, say and vote, and two who see it
  differently talk about it.
- **Wishes.** Whoever believes may ask for what the town is short of: food when the store is nearly empty, a clear
  sky after a storm or long rain, rain for fields that stand dry, wood or stone for what is being built. A town
  that lacks nothing asks for a sign that someone is there, every third day at the most.
  - One of the town a day sets out, to the shrine or to the fire, and asks aloud. The chat model writes the
    words.
  - A notice tells you, with **Grant it**. The Town button carries a star while a wish waits, and the Sky tab
    lists it with **Grant**. Granting is the day's deed.
  - A wish waits one world day. Granted, whoever asked gives thanks, believes much more, and the others a little
    more. Left unanswered, whoever asked believes a little less.
  - Rain that falls by itself, or a sky that clears, is taken for an answer too. Who can tell?
- **A name for you.** Once half of the grown ones believe, a name for whoever watches is the matter of the next
  assembly. The proposer names you (the chat model's words), the town votes, and from then on wishes, thoughts
  and the page use the name. Voted down, the matter rests for five days. The name is a custom beside the five a
  town keeps, and like any custom it can be given up again.
- **A shrine.** A village of which half believes may build one, for 10 stone and 4 wood. Wishes are spoken there
  from then on.
- **Two customs that count.** "We leave a share of every harvest at the shrine, for whoever watches over us":
  two food of every harvest, and what the town believes no longer fades. "We thank no one but ourselves for what
  we have": nobody asks for anything, and what the town believes fades three times as fast. Taking up one ends
  the other.
- **The Heard** is the byname of the first who asked twice and was answered twice.
- **Where it shows:** who believes what on the Sky tab and on each card, a filter **The sky** in the story, a blue
  mark on the time ribbon for each deed, and a branch **Whoever watches** in Progress.
- **Without a Tiiny** it all works. A wish has no words then, and the name is one of the world's own ("the Quiet
  One", "the Far Eye").
- **A watching device** sees the signs and the wishes, and can do no deed.
- **A town from before 7.0** is given all this when it is opened. Nothing has happened to it yet, so nobody
  believes anything.
- **How much one deed moves them** (of 1; believing begins at 0.5, asking at 0.45, certainty at 0.8): seeing a
  deed 0.22, a sign 0.30, hearing of one 0.08; being answered 0.35 for whoever asked and 0.12 for the others;
  a wish that came by itself 0.15; one that nothing came of takes 0.08 away; a day takes 0.012.

### After the city

![The four great works, each in its three stages: a lighthouse, a mill and bakery, a school and a bathhouse](images/great-works.png)

*The four great works, each as it stands after its first, its second and its third stage.*

A city is not the end. Since 7.1 a city can take on a great work, a town fills offices, and there is a fifth stage.

- **A great work is decided on at the assembly.** On an evening that has no other matter (no stranger, no quarrel
  to be had out, no office to fill), one of those who stand there proposes one of the great works the city could
  still build. The proposer chooses which (the decision model, from those on offer) and says it in her or his own
  words; the town votes. Voted down, that work rests for five days.
- **Everyone builds it, in three stages.** Someone marks out its place: the lighthouse at the water's edge, the
  bathhouse two steps from the hot spring, the others in the town. Its first storey takes stone and wood; its
  walls 20 bricks and 12 stone; what makes it what it is 4 iron, 4 cloth and 12 wood. So a city needs its kiln,
  its smithy and its weaver for it. One great work at a time, and each of them once. A stage that nobody works
  on waits, however long.
- **What each changes, once all three stages stand:**

  | Great work | What it changes |
  |---|---|
  | Lighthouse | The trader comes every third day instead of every fifth, and strangers every sixth instead of every ninth |
  | Mill and bakery | Every harvest gives half as much again, food in the store keeps twice as long, and the town can grow to forty |
  | School | Every child grows up practised at a trade, and everyone gets practised half as fast again |
  | Bathhouse at the hot spring | A bath in the hot spring rests twice as much, and heals. It needs the spring found |

  The day it stands is kept with a feast.
- **Offices** are filled from a town on, one office an evening, each for a season:
  - **Who stands for it:** the two grown inhabitants who have done most of what the office is about, and are of
    the nature for it. For the speaker that is customs taken up and quarrels made up; for the keeper of the
    store, food given away; for the captain of the watch, wolves turned back from the tower. Nobody holds two.
  - **How it goes:** each of the two says in one sentence why it should be the one (the chat model, told what
    the office is about and what speaks for the one who speaks). Everyone else who stands there is asked whom of
    the two she or he is for (the decision model), told how she or he stands to each and what each has done. The
    question is put both ways round, because a model leans to whoever is named first. The two are each for
    themselves. More voices win; a tie goes to whoever has done more.
  - **What each changes:**

    | Office | What it changes while someone holds it |
    |---|---|
    | Speaker | Quarrels brought before the town are settled more often, and whoever is far out on the land is sent word when the bell rings |
    | Keeper of the store | The trader leaves half as much again for what is taken, and food in the store keeps half as long again |
    | Captain of the watch | On winter nights one of them keeps watch at the tower by turns, without a custom for it. It needs a tower |

  - Whoever holds an office wears its mark by the name: a small diamond, gold for the speaker, green for the
    keeper, blue for the captain. When a season is over the office is open again, and at once when whoever held it
    has died.
- **The great city** is the fifth stage: 24 inhabitants, 30 things built, a great work that stands, and a speaker.
- **Where it shows:** the Town card lists the offices and the great works; a great work's own card shows its three
  stages and what the one that is rising still waits for; Progress has both; the story tells an election with the
  assembly it happened at.

  ![A great city from the north: its lighthouse at the water's edge and its school behind a crowd; the Town card lists who holds the three offices and the great works that stand](images/great-city.png)

  *A copy of Quietcombe that went on for forty days with stand-in minds: a great city on its day 127, with all
  four great works. Luli, among the crowd, wears the captain's mark.*
- **Without a Tiiny** all of it works: each of the stand-in minds is for whichever of the two it likes better, with
  some chance in it, and nobody makes a speech.
- **A town from before 7.1** is given all this when it is opened.

### Hard times

![A house burns at night, glowing in the dark town, and a ring of inhabitants stands round it with water](images/hard-times.png)

*A copy of Quietcombe that went on with stand-in minds, with a fire set up for the picture: a house burns on a
clear night, and the town has come with water.*

A town can have hard times: fevers, and now and then a calamity. **The world maker asks** (none, some or many), and
**Settings** has the same three for a town that exists already, from that moment on. A town from before 7.2 has none
until you switch them on there.

- **Fevers.** Once an hour the world looks at each inhabitant: on a cold or wet night everyone has a small chance of a
  fever, and whoever the cold has bitten, whoever is hungry and whoever is old a greater one ("many" makes it more
  than twice as likely as "some"). A town of fewer than five is spared. A fever is caught in a talk with someone who
  has one, and at the bedside.
- **What a fever does.** Whoever has one is drawn pale, with a drop over the head, and under a blanket when lying
  down. It can only lie down, eat, fetch food, or stay on its feet, weak as it is; it walks slowly, and every choice
  tells it that it has a fever. It passes with rest: a day and a half to two days in a bed under a roof, longer
  outdoors, much longer on its feet. Up and about with it, or hungry, it grows weak; **the old and the hungry can die
  of a fever**. In the old it lasts half as long again and wears them down even in bed: an old one alone outdoors
  dies of it, alone in a bed comes through weak, and with someone by the bed and a remedy is well again in three
  days. Whoever got over one is spared another for twelve days.
- **Care.** Whoever stands within forty steps may go and sit with one who is ill (one at a time, and not again for a
  while): it mends faster for four hours, is given food if it is hungry, and **a remedy**, if the one who sits there
  carries one, halves what is left of the fever. Sitting with the ill is practice at healing, and whoever has seen
  three through a fever is called **the Healer**. One who sits at a bedside may catch it.
- **The healer's hut and herbs.** Where times are hard, herbs grow in the forest (placed once, from numbers of their
  own: the rest of the land stays as it was). A town with hard times wants a healer's hut; there a remedy is brewed
  from three herbs. A town brews as many as it has ill, and one to spare.
- **Two customs** can be proposed once the town has known two fevers: "We keep whoever is ill apart until the fever
  has passed" (nobody walks up to someone ill for a talk, and nobody catches it at the bedside) and "We sit with our
  ill by turns, so that nobody lies alone" (from four in the afternoon it is someone's turn for each one who is ill,
  and whoever is sat with mends almost twice as fast for a while). Taking up one ends the other.
- **Calamities.** Once a day the world asks whether this season brings one: "some" gives about every second season
  one, "many" nearly every season. Never more than one a season, never in its last two days, and a camp is spared.
  The sky announces it a day ahead with an **omen**, which everyone is told, and which the Town card shows:

  | Calamity | Season | Omen | What it does |
  |---|---|---|---|
  | Flood | spring | the water runs brown and high | for a day the water stands over the land beside it: fields there lose what grows on them and cannot be sown, half of the paved ways by the water wash out, bridges need mending (3 wood) |
  | Fire | summer | the air stands still and hot | a house or a shelter catches fire in the night; whoever is within earshot wakes. Whoever comes with water puts it out (a bucket at a time, quicker where a well stands), and so does rain; left alone it burns to the ground and whoever lived there has no roof |
  | Drought | summer | a ring of dust round the sun | four days without rain: fields ripen half as fast, berries come back slowly, the land is drawn straw-coloured. Rain sent from the Sky tab ends it |
  | Blizzard | winter | a ring round the moon, a north wind | more than a day of snow without a break: nobody is called out to an assembly, nobody fishes, and the cold bites whoever is outdoors harder |

- **How hard is hard.** Measured with stand-in minds (`checks/balance.py`, ten towns of forty days for each level,
  on the world maker's five lands): with "some", one to nine fevers a town, each seen through in about two days, and
  one to three calamities; with "many", three to thirteen fevers and three to five calamities. Every fire was put
  out, and nobody died of a fever: a town sits with its ill and brews remedies. With short lives and many hard times,
  five towns of ninety days had 34 to 71 fevers each and lost nobody to one (ten or eleven each died of old age):
  in one of them the town sat with its ill 225 times and brewed 35 remedies. With fewer births than without hard times, those towns ended somewhat smaller.

### Generations

In every town, hard times or not:

- **Weddings.** Two grown ones who are close and know each other well (and are not kin, and are a pair with nobody)
  may ask each other to share a roof. On a Tiiny the one who is asked answers yes or no (the decision model). Said
  yes to, the two are promised, and everyone is told; when the bell next rings in the evening the town keeps their
  **wedding** with a feast (unless a feast day comes first, or one of them lies ill: it waits). The two wear wreaths,
  and each says a vow to the other in a sentence (the chat model; the second hears the first). From then on they are
  a pair and share a roof; two who are wed may raise a child together, whoever they are. If one of them stays away
  three evenings running, they share a roof without the feast.
- **Coming of age.** On the day a child born in the town is grown, it takes up a trade. On a Tiiny the decision model
  chooses, from the trades the town has the place for (weaving where there is a weaver's hut, and so on), told what
  each is and which of them the young one has practised already; with stand-in minds, what it has practised most, or
  the trade the town has the fewest hands for. It starts practised at it and is given the best tool for it the town
  can make.
- **What the old pass on.** Whoever is skilled at a trade (a hundred pieces of that work) may show someone a
  generation younger, a child or a young grown one, how the work is done: a talk with a purpose, after which the
  young one has four pieces of that work more. A young one is shown something every few days, and nobody teaches all
  day. And of an evening by the fire, every other time, the oldest who sits there tells of a day on which someone it
  knew died (as the chronicle has that day).
- **The founders.** The day the last of those who founded the town dies is a notice, a mark on the time ribbon, a
  line in the chronicle, and a card in the story.
- **The families.** The People card has a second view, **Families**: everyone who has lived in the town, the dead
  too, by generation (the founders and whoever came from elsewhere first), each couple with when they were wed or
  became a pair, and their children.

### Their own culture

What a town makes its own grows out of what it remembers: the day it was founded, each new stage it reaches, the day
its wall is closed, each great work it finishes, its first wedding, and the death of the last of its founders. The
**Ours** tab of the Town card lists all of it.

- **The stone.** Once the town has a monument it carves words into it, first for its founding and then, each time,
  for the newest thing it remembers (a wedding is not carved: a stone is for everyone). At the next assembly one of
  those who stand there proposes the words, and the town votes. On a Tiiny the proposer finds its own words (the chat
  model: one line, twelve words at the most); with stand-in minds they are the plain ones, "The wall was closed on day
  40.". A stone holds twelve lines. They are on the Ours tab and on the monument's own card.
- **A feast of their own.** An assembly may found a feast for a day the town remembers: the oldest one that has no
  feast yet. It is kept every year on that day, like the harvest feast, three at the most. On the day of one of the
  world's own feasts the two are one feast: "the feast of the founding and the thaw feast".
- **Years with names.** When a year ends (every 28 days), the chronicler names it after what the town remembers of it,
  "the year of" and a few words ("the year of the closed wall"). Where nobody writes, or no name comes within half a
  day, it is named plainly: after the last thing the town remembers of that year, or after what there was most of
  ("the year of the children", "the year of farewells"), or "the quiet year". The names head the years in the book.
- **The town's song**, on a Tiiny. At every feast, after the toast, one of those who like company sings an older
  verse of the song again and then a new one: two lines about the one thing that mattered most since the feast
  before, told what the chronicle says of those days and the verse before it. The song is on the Ours tab and at the
  end of the book.
- **Paintings**, on a Tiiny that has a picture model (a "Text-to-Image" one, such as Z-Image-Turbo). The morning
  after a season ends, one of them paints the town: the chat model says what is in the picture as that one would
  paint it, told what stands in the town, and the picture model paints it, 576 by 384. Each of them paints in turn,
  the most curious first. The town stands still for the twenty seconds or so it takes (the Tiiny answers little else
  meanwhile) and the page says why. The picture model is loaded only for the painting and given back right after;
  where there is no room for it beside what is loaded, there is no painting (a town never unloads a model it did not
  load). **Paint the town now** on the Ours tab asks for one at any time; **Settings → Paintings** switches off the
  ones at the end of each season. A painting is kept in the world's file (about half a megabyte) and goes with it.
  Press one to see it large, with what its painter said of it.

  ![Four paintings of the same town on wooden boards: standing stones round a fire, red houses above a stone wall, two thatched houses beside a monument under a bridge, and four bridges round a fire](images/paintings.png)

  *Quietcombe as four of its inhabitants painted it on a Tiiny, each told what stands in the town. Rokna: “I paint the
  stone monument from the meadow. The centre is the fire at the meeting place.” Mido: “I see the wall and the bridge in
  the rain, with the store at the heart.” Asaro: “I paint the wall and the bridge and the houses with thatch roofs. The
  stone monument stands in the middle.” Luli: “I paint the wall and the bridges with my hands. The fire burns in the
  middle of the town.”*
- **Where else it shows:** notices, the story (a filter **Ours**), the Progress tab (a branch **Their own**), and what
  the town knows when it is asked.

### Lives of their own

In a world made from version 8.0 on (and one made with 8.0, once 8.1 opens it), every grown inhabitant wants
something beyond today:

![An autumn evening in a lakeside town: a wooden lookout tower and a hut with a mossy roof at the edge of the wood, gardens in flower, orchards in autumn colours, benches by the water; two fish from the shore and one sings, with a note over the head](images/lives.png)

- **An ambition.** Two at a time, in the evening, someone without one is offered three things it might set its heart
  on, the ones that suit it best: by its nature, its trade, its town and its land. On a Tiiny the decision model
  chooses (every one named first once, so that the order sways nothing), and the chat model writes, in its own words,
  why it matters; with stand-in minds it chooses by its nature. From then on the models are told of it every time,
  together with how far it has come, so its plans and choices follow it. Its card says what it is, how far, and what
  came true before.
- **A work of its own** carries its maker's name when it stands: **an orchard** (it bears fruit from its second week
  on, for anyone to pick, except in winter), **a garden** beside its home, **a lookout** on high ground (from up there
  the land within sight counts as looked at, and on a winter's evening a pack in the hills is seen before nightfall),
  **a bench** where the view is best, **a hut** in the woods, **a cairn** for someone it was close to who has died
  (whoever mourns is comforted there), **a tavern** (one in a town). Its maker chooses where, of two or three places
  told in words, marks it out and brings what it takes; anyone may help. A town has one lookout and one tavern, and
  three orchards, two huts, three benches and four gardens at the most.
- **Something to come to:** to walk to every corner of the land (four walks far out), to become the town's master of
  its trade, to make peace with someone it has fallen out with.
- **When it comes true** there is a notice, the maker of a work says a few words to those who come to look, and the
  first to make a work of a kind may be called after it: the Planter, the Gardener, the Lookout, the Hermit, the Host,
  the Wanderer. After four days or so it sets its heart on something new. A work outlives its maker and keeps the name;
  whoever finishes one its maker left is told of.
- **Free time.** On a day of rest, from five in the evening and at night, those who are neither hungry nor worn out
  can spend an hour on something: fishing for fun, a swim (summer), sliding on the ice (winter), playing with the
  children, whittling at home, singing by the water, picking flowers (spring and summer), watching the stars (a clear
  night), an evening at somebody's work. In a storm only whittling at home. It cheers, and whoever spends it side by side
  grows a little closer.
- **Stages ask for fewer inhabitants** in such a world: a town ten, a city fifteen.

### Something happens every day

In a world made from version 8.0 on (and one made with 8.0 or 8.1, once 8.2 opens it), a storyteller keeps the days
from being alike. Every morning at six it looks back over the last two days: after quiet ones something is likely to
happen today, after lively ones less so, and never more than two things at once. Each kind comes in its seasons and
some days after the last of its kind; a falling star and an old map come twice in a town's life at the most. Each is
told in a notice as it happens, marked on the time ribbon, written into the chronicle, and given a card in the story
with what was said about it.

![An autumn evening in a lakeside town: a wandering bard with a lute sits by the fire, and the whole town has sat down round it to listen](images/tales.png)

- **A wandering bard** comes in the afternoon and waits by the fire with a lute. From half past five whoever wants can
  go and listen; at half past seven the bard sings the town's past in four lines (the chat model writes them from what
  the town remembers: its founding, its years, its works, its dead), and those who listened are moved. The bard goes on
  in the morning.
- **A peddler** sets up by the store with three of: seedlings of berry bushes (four bushes planted near the town, ripe
  two days later), a hive of bees (honey from then on, except in winter), a cat for the store (no mice ever again), an
  iron tool for whoever does most of a trade and has none. Whoever keeps the store (or else the eldest) chooses which,
  and the town pays for it with what its store has most of to spare.
- **A family of travellers**, two of them or a pair with their child, asks the assembly to stay, as a stranger does.
  Taken in, the family lives in the town from then on, under one roof where there is room.
- **A lost child.** In the afternoon a child wanders off into the forest; at seven in the evening the town misses it
  and anyone can go and search (its parents first of all). Whoever finds it brings it home and says a few words to it;
  the first to find one is called the Seeker. Nobody found it by morning: it finds its own way home, frightened.
- **A bear** comes to the berry bushes in summer or autumn and eats them bare, one bush after another. Whoever comes
  near it alone runs for home; two or more together, shouting and waving, drive it off (the first is called the
  Bearchaser). Otherwise it goes back into the forest in the evening.
- **A time of plenty** (summer, autumn): every berry bush near the town full at once, one more for every picking of
  berries, catch of fish or take of honey for three days, and a feast of plenty that evening.
- **A blight** (spring, summer) on a few berry bushes spreads to more every day unless the sick ones are cut out and
  burnt; after a few days it burns itself out.
- **Mice in the store** eat a little of its food every hour until traps are set and their holes stopped up (or four
  days have passed).
- **A falling star** streaks across a clear night sky and comes down out on the land, glowing where it lies. By day
  whoever wants can go and look for it; whoever finds it chooses where the star-stone is kept: by the town's fire, at
  home, or on the grave of someone dear. Nobody found it in three days: it sinks into the moss.
- **An old map**, found by someone at work in the forest or the rock, leads to a place nobody knows of yet, or to a
  hoard of the people who lived there long ago (stone, ore, and something the town keeps by its fire).
- **A footrace** on a feast day: whoever wants lines up by the fire in the morning, and at noon they run out to a
  meadow and back. The winner calls out; the first winner is called the Swift.
- **Food gone from the store** in the night. In the morning a few suspect whoever was up then, who is hurt by it. That
  evening anyone can keep watch at the store; whoever does sees what it was. Otherwise its tracks are found the next
  morning. Either way those who suspected are ashamed, and the one they suspected says so before everyone.
- **A storm** now and then fells a stretch of forest near the town: the trees lie on the ground and are cut up in half
  the time.

## The Tiiny

![The Tiiny tab: what is loaded, what each model was asked for](images/tiiny.png)

The **Tiiny** tab shows what the device is doing: its NPU as one bar (the town's models, anyone else's, what is
free), what the minds are at right now, how often each model was asked and for what, the last 24 hours, the device's
own count of tokens, and the latest requests, each with what the model was told and what it answered. You can choose
another model for a job there, and set how much the chat model may write in an hour. For the chat model that is
every model the Tiiny lists as "Text Generation" or as "Image-Text-to-Text": most of its larger models are listed
the second way (they can look at a picture besides), and until version 5.2 a town could not use them. A town keeps
the chat model it has. When another one on the Tiiny wrote a town's talk better where the two were compared, the
tab says so and offers it with one press, and a notice says it once when the town is opened.

**Getting and choosing models:** on the welcome page, **Tiiny** lists the four jobs (decides, writes, remembers,
speaks) with the model that does each. **Change** opens every model the Tiiny's own store has for that job, with
its size and its share of the NPU: one that is downloaded can be used at once, one that isn't has **Get it**, which
has the Tiiny download it and shows how far it is. The models Tiiny People was built with are marked. What you choose
is kept on this computer and used for new worlds; a running town's models are changed in its **Tiiny** tab.
(**Get it** was built against a stand-in for the Tiiny: its request is the one Tiiny's own tool sends, but it has
not yet been tried on a real device.)

The town uses three models, together about half of the Tiiny's NPU (and a small fourth one while voices are on,
which the town never waits for). It loads them itself when they fit beside what is loaded, and gives them back when
it stops. It steps aside for everything else: the world stands still, says why,
and goes on by itself when

- the Tiiny is off, restarting, or locked (**Unlock it** on the card that says so);
- another app is working on it, and for 20 seconds after;
- one of its models was unloaded (someone needed the room: it waits two minutes, then loads it again if it fits);
- you pressed **Let go of the Tiiny**: its models are unloaded at once, until you press **Resume**.

A question the Tiiny answers with an error is asked three times. Then the town goes on without the answer: an
inhabitant does nothing for a while, and what the whole town waits for (a trade, a stranger who asks to stay …) is
settled by who its people are, as in a town without a Tiiny.

It never unloads a model it didn't load, and not one of its own while another app is working with it: stopping waits
a few seconds for that app, and otherwise leaves the model loaded and says so. Its requests carry the name
"Tiiny People", so the Tiiny's own statistics show the town as its own row. (Until version 6.0 the name was
"Terrarium". A Tiiny keeps its counts under a name for good, so a device that ran a town before then shows both
rows; the Tiiny tab adds them.)

**Logging in:** the password you type goes from the page to Tiiny People on this computer, and from there to the
Tiiny's account service. It is kept nowhere. The Tiiny answers with a key, which is saved where the `tiiny` tool
keeps it (`~/.local/tiiny/config.json`, readable only by you), so both share one login. A Tiiny locks itself after
three wrong passwords; Tiiny People stops asking after two.

**The key stays with the Tiiny that gave it.** When you choose another address on the welcome page (another Tiiny,
or the same one after its address has changed), the key this computer has is taken out of that file and is not sent
to whatever answers at the new address. You log in there with that Tiiny's password. Going back to the first
address in the same run needs no password again.

## Worlds, backups, moving

Each world is one file in `~/.local/share/tiiny-people/`. On the welcome page and under **Worlds**:

- **Download** gives you the whole world as one `.tiinypeople` file, taken while it runs: a backup, or to open the
  world on another computer.
- **Bring in a world** takes such a file in. It is checked first, and never put in the place of a world that is
  there.
- **Remove** moves a world's file to the `trash` folder beside the others. Nothing is deleted.

A world's file holds every choice and every word with the moment it took effect, a copy of the whole world once a
world hour, what the bots remember, how often each model was asked, and the latest 3,000 exchanges with the models,
word for word. It holds no key and no address of your Tiiny.

**Before you pass a world on,** know what goes with it: everything your town ever said and did, the names of the
models it used, those latest exchanges with them, and for every hour of your own clock how many requests each
model got and how many tokens it read and wrote, which also tells when the town was running. Nothing in it says
who you are or where your Tiiny is. And a world file you are given is someone else's writing: it is checked before
it is taken in (see [SECURITY.md](../SECURITY.md)), and what its inhabitants say is theirs. Measured with ten inhabitants on a Tiiny: the latest
exchanges take about 6.5 MB once they are 3,000, and everything else grows by about 0.6 MB per world day, which is
some 17 MB per real day at the usual speed.

### It was called Terrarium

Until version 6.0 this program was called Terrarium. Nothing of yours is lost with the name:

- **Your worlds:** at its first start the new version renames the folder `~/.local/share/terrarium/` to
  `~/.local/share/tiiny-people/`, with every world in it, and says so. It waits with that while an older version
  still has a town open there. A folder you name yourself with `--data` is left as it is.
- **Saved worlds:** a file that ends in `.terrarium` is brought in like any other.
- **Starting it:** the program is started with `python3 tiiny_people.py` (the start under the old name went with
  version 6.5).
- **A service** you set up before is called `terrarium`. Switch it off (`systemctl --user disable --now terrarium`)
  and set it up again as below; the new one is called `tiiny-people`.
- **In your browser:** what the page kept (your settings, what you asked whom) is carried over.

## From other devices

The page is on your network. When the program starts, it says where:

```
  page    : http://127.0.0.1:8780/
  network : http://192.168.1.20:8780/   other devices can watch there (--open: they can do everything; --local: this computer only)
```

Open the second address on a phone, a tablet or another computer at home. The same address stands at the bottom of
**Settings**, under **Other devices**. On most home networks the computer's name works as well:
`http://its-name.local:8780/`.

A device that watches sees the town as you do, as it happens. It has **watching** beside the town's name, and the
buttons it could not use are not there:

<img src="images/watching-phone.png" width="300" alt="A phone that watches a town: “watching” beside the town's name, the row of buttons without Worlds, the town, its inhabitants along the bottom, and the speed shown in grey">

*A stand-in town on a phone that watches. The speed shows, and is set on the computer that runs the town.*

| | A watching device | With `--open`, and in a container |
|---|---|---|
| The town as it happens, every card, the story, Progress, the past, the film, voices | yes | yes |
| Speed and pause, a question to an inhabitant or to the town, a dream, a deed, a wish granted, leading someone, a stranger of your making | no | yes |
| Worlds: making, opening, stopping, removing, bringing in, downloading; who thinks for the town | no | yes |
| The Tiiny: finding it, logging in, choosing and fetching models; voices and quick nights | no | yes |

- **Each device looks where it likes.** The camera, Watch mode, the sound, whose thoughts show over heads and how
  far back in time it has gone are its own. Any number of devices can watch at once.
- **What the computer changes shows everywhere:** the speed, a pause, another world. While no town is open, a
  watching device waits on the welcome page and shows the town as soon as there is one.
- **Passing thoughts** are written for whoever the computer's own page follows. A watching device's choice counts
  while that page follows nobody.
- **`--open`** lets every device do everything this computer can. There is no password, so whoever is on your
  network can then also remove a world or type the Tiiny's password. One inhabitant is led at a time, whichever
  device does it: a device that opens the page meanwhile finds the bar at the bottom too, and can choose as well.
- **`--local`** keeps the page to this computer, as it was before version 6.6.

**If the page doesn't open on the other device,** it is nearly always one of these:

- **The two are not on the same network.** A guest Wi-Fi keeps its devices apart, and so does a VPN on either of
  them.
- **The computer's firewall keeps port 8780 closed.** On Fedora Workstation the usual setting lets it through.
  Where `firewalld` doesn't: `sudo firewall-cmd --add-port=8780/tcp --permanent`, then `sudo firewall-cmd --reload`.
  With `ufw`: `sudo ufw allow 8780/tcp`. macOS and Windows ask at the first start whether Python may accept
  connections: say yes (on Windows: for private networks).
- **The address has changed.** A router gives a computer a new one now and then. The start prints the one of the
  moment, and so does **Settings**.
- **The page says it only answers under this computer's own address or name.** Then it was asked for by a name the
  program can't know to be its own, such as one your router made up (`box.lan`). Use the address, or start with
  `--name box.lan`. Its own name, names that end in `.local`, and every address need no such thing.

The page has no password and nothing in it is encrypted: it is made for a home. What that means, and what a watching
device can read, is in [SECURITY.md](../SECURITY.md#who-can-reach-the-page). On a network you share with people you
don't know, start with `--local`.

## Around the clock

```
python3 tiiny_people.py --world NAME --install-service
```

writes a systemd user service for that world (with any other options you add) and prints the three commands that
switch it on, keep it running while you are logged out, and stop it. Stopping gives the Tiiny's models back.
The file it writes passes systemd's own check (`systemd-analyze verify`); running it as a service is untried.

A town that runs as a service is watched like any other: from this computer, and from other devices at home (see
[From other devices](#from-other-devices)). On a machine without a screen of its own, add `--open` to the line above,
so that the town can be steered from wherever you sit; or run it [in a container](#in-a-container), which does that
by itself.

## In a container

For a machine that is always on: a home server, a NAS, a Raspberry Pi. It needs Docker with Compose.

```
curl -O https://raw.githubusercontent.com/0xStian/tiiny-people/main/compose.yaml
docker compose up -d
```

Then open `http://<that machine's address>:8780/` on any device at home, make a world, and leave it to itself.

- **Every device can do everything there,** and there is no password. A container has no screen of its own, so
  nobody would be "the computer that runs the town". [SECURITY.md](../SECURITY.md#in-a-container) says what that
  hands out. To keep the page to the machine itself, publish the port as `127.0.0.1:8780:8780` (the last lines of
  `compose.yaml`).
- **It goes on by itself.** After a restart of the machine or an update of the image, the town that was running
  runs again. A town you stopped on the page (**Worlds**, **Stop it**) stays stopped.
- **Everything it keeps is in one folder,** `tiiny-people-data` beside `compose.yaml`: the worlds in `worlds`, the
  login to the Tiiny in `tiiny`. That folder is the backup. (**Download** on the page gives a single world.)
- **Stopping gives the models back.** `docker compose down` stops the town, which unloads what it loaded on the
  Tiiny. `compose.yaml` allows a minute for that. With plain `docker stop`, add `-t 60`.
- **Updating:** `docker compose pull`, then `docker compose up -d`.

**The Tiiny.** A container gets to your Tiiny in one of two ways:

1. **Log in on the page:** **Tiiny** on the welcome page, then the Tiiny's password, once. The key the Tiiny answers
   with is kept in the data folder.
2. **Share the login of Tiiny's own tool,** if that is set up on the machine: take the `#` from the line with
   `~/.local/tiiny` in `compose.yaml`. The town then uses the same login as the `tiiny` command, and needs no
   password.

With host networking, which `compose.yaml` uses, the town looks for your Tiiny on the network by itself. That
is Linux only. Docker Desktop on macOS and Windows has no host networking: there you publish the port instead (the
last lines of `compose.yaml`) and type the Tiiny's address on the welcome page.

**Whose files they are.** The town does not run as root. It runs as the owner of its data folder; where Docker
made that folder itself, as user 1000. With the tool's folder shared, it runs as that folder's owner, so that the
login stays yours. `PUID` and `PGID` in `compose.yaml` say it outright. In rootless Docker or Podman the container's
root is you, and the town stays that.

| In `compose.yaml` | What it does |
|---|---|
| `command: ["--world", "Riverside"]` | Always this world; it is made at the first start |
| `command: ["--name", "box.lan"]` | Another name the machine is reached by (see [From other devices](#from-other-devices)) |
| `TIINY_PEOPLE_PORT=9000` | Another port, with host networking. With a published port, change its left number instead |
| `PUID=1000`, `PGID=1000` | The user and the group the files belong to |

Without Compose:

```
docker run -d --name tiiny-people --network host --restart unless-stopped -v "$PWD/tiiny-people-data:/data" ghcr.io/0xstian/tiiny-people
```

To build the image yourself, in the project's folder: `docker build -t tiiny-people .`

**What was tried.** GitHub builds the image with every change and runs it with Docker on Linux: started with
`compose.yaml` as it is, with a published port, and with a login folder shared (`checks/container.py`). On a real
Tiiny, a town of seven minutes ran from the image with the tool's folder shared: it found the login, loaded its
three models, and gave them back when it was stopped
([the numbers](DEVICE_NOTES.md#from-the-container-image-a-town-of-seven-minutes-on-2026-12-02)). Where that was done
no Docker could run, so the image was built with Podman and its files were started directly, on the machine's own
network. Not tried: Docker Desktop on macOS and Windows, running containers with Podman, the container managers of
NAS systems, and the way to a real Tiiny through Docker's own network (a published port).

## Going back in time

A past moment is rebuilt from the copy before it and the choices made since; no model is asked again, so the same
past always comes back. Played at one of the town's own speeds it is shown minute by minute; at an hour a second it
is shown in stills twelve minutes apart, and at six hours a second from the copies the world keeps of itself once
a world hour. A world made by an older version of Tiiny People opens and goes on under the rules of this one;
its older past is shown from its hourly copies. A world from before version 3 gets the usual weather from the
moment it is opened. In a world from before version 4 everyone becomes a she or a he at that moment, for good:
whoever has been heard in one of the voice model's own voices is what that voice is, and the others become
whichever the town has fewer of, so that even a town of two can go on. Their one-line portraits are written anew,
and the bell rings from the next evening on. What such a world said in its past stays as it was said: there they
are still "it". A world from before version 4.1 gets reeds, clay and ore on its land, where a new world of its seed
has them and nothing stands, and can build the new workplaces from then on. A world from before version 4.2 wears
trails from then on, becomes what its size and its buildings make it (a village, a town) within the hour, and can
build houses, a bridge and a wall; its land stays as it is, so it gets a bridge only where its water already has
land beyond it or a long way round. In a world from before version 4.3 whoever has a child together is a pair
from the next midnight on, what dreams hang on is counted from the day it is opened, and the first death lays out
the graveyard, with a stone for everyone who died before. A world from before version 4.4 gets wild sheep on its
far meadows, where a new world of its seed has them, and from then on shy wolves in winter, the trader, and
strangers. (A world made while 4.4 was still being built had those in an unfinished form that the page could not
show: it opens like any older world, keeps what it has, and has them as they are meant to be from then on.) In a
world from before version 5.0 whoever goes to sleep at night sleeps until morning from then on. A world from before
version 5.1 has a moon from the moment it is opened. A world from before version 5.2 gets its places where a new
world of its seed has them and nothing stands, knows the land round its middle and nothing further, and can build
outposts from then on; and whatever trail or stones lay under a field or a building in it are taken up once, when
it is opened (a town of an earlier version could pave straight through a planted field). A world that was run
while 5.2 was still being built opens like any older one. A world from before version 5.3 keeps the customs it has,
as words, and can take up customs that count from its next assembly on. A world from before version 5.4 gives
bynames, may get a dog and can be sent dreams from the moment it is opened. In a world from before version 6.1 a
choice made a moment ago is carried out if it still can be, and the town is asked for a child every four days at the
most, from the moment it is opened (its past plays as it was). The Progress tab reads any world: it shows what that
world's rules know, with the days its record tells of (a world from before the stages has no stage line until it is
given them). And any world can be asked about: what its record knows is put into sentences as it is. In a world from before version 6.4 an inhabitant can be led from the moment it is opened.

## What is where

| File | What it does |
|---|---|
| `tiiny_people.py` | Starts it |
| `town/engine.py`, `rules.json`, `mapgen.py`, `bots.py` | The world: what exists, what is possible, what a minute changes. No model is asked here |
| `town/lives.py`, `tales.py`, `places.py` | For worlds made from 8.0 on: ambitions, works of their own and free time; the storyteller and its incidents (`static/js/tales.js` tells them on the page); the four more kinds of place |
| `town/minds.py` | What the decision model is told and how its odds become a choice; the stand-in minds |
| `town/society.py`, `memory.py` | Plans, talk, evening thoughts, customs, names, portraits, the chronicle; what bots remember |
| `town/tiiny.py`, `scheduler.py`, `setup.py` | Talking to the Tiiny, sharing it, getting it ready |
| `town/record.py` | A world's file, and bringing back a past moment |
| `town/story.py` | The town's story, made from what was recorded |
| `town/progress.py` | What the town has reached, as a tree: read from its rules, its state and its record |
| `town/known.py` | What the record knows, as sentences, and which of them bear on a question about the town |
| `static/js/play.js` | Being one of them: the bar of whoever leads an inhabitant, what a click in the picture offers, a talk typed, a word to the assembly, coming as someone new |
| `town/host.py` | The worlds on this computer: making, opening, backing up |
| `static/js/watch.js`, `film.js`, `gif.js`, `book.js`, `cards/away.js` | Watch mode (and the tour of what happened while you were away), the film of the town so far (and the GIF it can be saved as), the chronicle as a book, what happened while you were away |
| `static/js/cards/` | The cards: an inhabitant, a building, a place out on the land, the town (and its Progress, Sky and Ours tabs), the story, the people, the Tiiny, settings |
| `town/net.py` | The page on the network: which requests are meant for this computer, who counts as this computer, under which addresses others find it |
| `Dockerfile`, `compose.yaml`, `docker/start.py` | The container: what the image holds, how it is started, and the entry script that chooses whose files the town's are |
| `town/server.py`, `static/` | The page. `static/sheet.html` shows every building, tree and creature the town is drawn from, in every season; `/?season=winter&sky=snow` shows a town under any sky |
| `tests/` | The unit tests, and the stand-in Tiiny they use (`fake_tiiny.py`) |
| `checks/` | What the unit tests cannot see: the page in a real browser, older worlds, the balance of the rules, and the scripts that measured things on a real Tiiny ([what each is](../checks/README.md)) |
| [`docs/DEVICE_NOTES.md`](DEVICE_NOTES.md) | What is known about the Tiiny that all this relies on, with the measurements |

## Tests

```
python3 -m unittest
```

They use a stand-in Tiiny (`tests/fake_tiiny.py`) and never reach a real device. GitHub runs them with every change:
on Linux with every Python from 3.8 to 3.15, and on macOS and Windows with the newest. It also builds the container
image and runs it with Docker (`checks/container.py`).

What they cannot see (the page in a real browser, worlds made by older versions, whether twenty towns get through
their winters, what a real Tiiny answers) is checked by the scripts in [`checks/`](../checks/README.md).
