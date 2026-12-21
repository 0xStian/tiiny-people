# Changelog

What changed in each version of Tiiny People, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

The first number of a version is a round of work that changed what a town is, the second a stage of that round, and
a third, where there is one, a fix.
A world made by any version opens in every later one, and goes on under the newer rules from the moment it is opened.

## [8.4.1] - 2026-12-21

A town could stand still for good with "The Tiiny answered 400: … choice needs 2..255 criteria, got 1", and starting
the program again did not help. A town that stopped that way goes on where it stood as soon as this version opens it.

### Fixed

- **The town that stopped for good** ([issue 1](https://github.com/0xStian/tiiny-people/issues/1), in every version
  since 8.1). In the evening a few inhabitants are offered ambitions to choose from. From about the third week on, a
  single one is often all that is left: in eight test towns, 17 of the 26 offers between day 21 and day 31. The town
  asked the Tiiny to choose among that one, the Tiiny refuses a choice of one, and the same question was asked again
  every two seconds while the town stood still. So sooner or later this met nearly every town. Where there is one thing
  to choose, it is now taken without a question: an ambition, a place to settle, a custom to propose. (In a town whose
  inhabitants only choose and do not speak, an evening with a single custom on offer used to pass without a proposal.)
- **No refused question holds a town for good any more.** What the whole town waits for (where the founders settle,
  what someone sets its heart on, what is bought from a peddler, the trade of a young one who comes of age, whether a
  stranger may stay) is asked three times when the Tiiny answers with an error. Then it is settled by who the
  inhabitants are, as in a town without a Tiiny, and the town goes on. A Tiiny that is off, locked, loading or busy
  with another app is waited for, as before.

### Tests

- The stand-in Tiiny refuses a choice of one, as the real one does. It used to answer it, which is why no test saw this.
- `checks/setupcheck.py` failed on lands where the founders walk far to their place: it now waits until they are there.

Thanks to DocHogan, who found this and tracked down the cause, and to DocHogan and DNSGeek, who each sent a fix.

## [8.4] - 2026-12-08

What round 8 had planned for the look of a world and the land and then left out, now in: the light of the hour,
houses each of their own shape, the years on the buildings, and four more kinds of place on a land of its own. The
light is for every town; the rest is for worlds made from 8.0 on (a town from before keeps the look it had). Engine
32: a world of 8.0 to 8.3 gets the new places the first time this version opens it.

### Added

- **The light of the hour.** The page knew only full night, which fell between ten and eleven in the evening all year
  round; until then the light was flat midday. Now a summer's evening has its golden hour, the light warmest on the
  side where the sun goes down, then a blue twilight; a morning begins pink. The nearer winter, the sooner the evening
  darkens: on a winter's evening it is dark from about eight, the windows and lanterns lit, while in summer it stays
  light until late. Deep night is as it always was. Every town gets this.
- **Each house its own** (a world made from 8.0 on): which way its ridge runs, how steep its roof is, how many
  windows it has and where, a round window under the gable, a porch over the door, at which end the chimney stands,
  a stovepipe on a timber house.
- **The years on the buildings** (a world made from 8.0 on): roofs darken and gather moss (none shows under snow);
  damp creeps up the foot of the walls; on one building in three, ivy climbs a corner, higher every week (or a
  creeper, red in autumn and bare in winter); an old timber wall gets a mended board; a workshop that has stood a
  while hangs out a sign of what is made there (a saw, a horseshoe, a spool, herbs, an arrow).
- **Four more kinds of place** on a land of its own, each where the ground is right for it and a good way out:
  - **the ruins of an old house**, on open ground: dressed stone to carry home, and whoever first looks round them
    finds something its people left behind (an old clay cup, a bronze pin in the shape of a bird …): a notice, the
    place's card, the story and the chronicle tell of it;
  - **a waterfall**, where water falls over rock into a pool: fish below it, a swim in summer that rests the more, a
    rainbow in its spray on a summer's day; in winter it hangs frozen;
  - **a cave** in a rock face that looks out on open ground: ore at its mouth, nobody inside it gets wet, and
    whoever first goes in with a torch finds paintings on its walls;
  - **a lily pond** at the water's edge: reeds round it, dragonflies over it in summer, and two who sit there
    together come away closer.

  Like the five places every land has, they are found by walking near them and named by whoever found them, and an
  outing to each is an option in its own words. In forty test lands there were ruins and a lily pond in every one, a
  cave in 37, a waterfall in 26 (it needs rock near the water).

### Changed

- A world made by 8.0 to 8.3 is given the four places the first moment 8.4 opens it: out where nobody has looked yet
  if its land still has such parts, and anywhere out on the land if not (someone walking by comes upon them). Its
  past plays as it was. A town from before 8.0 gets none of this.

## [8.3] - 2026-12-08

Coming back. The last stage of "a world that lives": the page tells you what changed while you were away, and shows
the place itself. Only the page changed: a town runs as in 8.2, and every town gets this, old or new.

### Added

- **While you were away.** Come back after half an hour or more (the page closed, or out of sight in another tab)
  and the page opens with what happened meanwhile: the headlines, the weightiest first (the town grown into a new
  stage, a great work or somebody's own work that stands, a death, a birth, newcomers taken in, an incident and how
  it ended, the newest painting), three of a kind at the most, each with **Show me**; how much else happened; and
  the chronicle of those days, where it was written. Away for a shorter while that the town ran far on, a notice
  gives the weightiest headline.
- **Show me everything**: the camera flies from one headline to the next, a few seconds each, with what happened
  there under the picture (**Next** and **Stop** beside it).
- **The tab counts what nobody saw.** While the page is out of sight, its title counts the headlines (what gets a
  mark on the time ribbon): “(3) Riverside · Tiiny People”. Looked at again, it is the town's name alone.
- **Watch mode shows the place too:** at dawn and at dusk a slow pan across the town, a storm coming in over the
  water, somebody's work the moment it is finished; and what happens to the town (a star falling, a lost child and
  whoever finds it, a bear, the bard's song, a footrace it follows from the start).

### Fixed

- In 8.2, the chronicle's sentences for an incident were all made at once, each with its own names: on a day with a
  bear, a falling star or a footrace one of them lacked a name, and the town stood still for ten seconds ("Something
  went wrong in the town's minds"), that day went unwritten in the chronicle, and a few things of that minute were
  not remembered. Each sentence is now made only for its own moment.

## [8.2] - 2026-12-08

Something happens every day. The third stage of "a world that lives": a storyteller keeps the days from being alike.

### Added

- **The storyteller.** Every morning it looks back over the last two days: how much happened that the town would
  tell of. After quiet days something is likely to happen today, after lively ones less so, and never more than two
  things at once. What it is, is drawn from a catalogue, each kind in its seasons and a while after the last of its
  kind; a falling star and an old map come twice in a town's life at the most. Everything is drawn from the world's
  seed, so the past plays again as it was.
- **Thirteen kinds of incident**, each an episode of hours or days:
  - **A wandering bard** comes in the afternoon and sings the town's past by the fire in the evening, in four lines the
    chat model writes from what the town remembers; whoever comes to listen is moved. In the morning the bard goes on.
  - **A peddler** comes to the store with three wares the town has never had: seedlings of berry bushes (planted near
    the town), a hive of bees (honey from then on), a cat for the store (no mice ever again) or an iron tool for whoever
    needs one most. Whoever keeps the store, or else the eldest, chooses which the town buys with what it has to spare.
  - **A family of travellers** (two, or a pair with their child) asks the assembly to stay. Taken in, they stay
    together, under one roof where there is room; turned away, they walk on together.
  - **A child lost in the forest.** It wanders off in the afternoon; at seven in the evening the town misses it. Its
    parents and others go out to search; whoever finds it says a few words to it and brings it home (and the first to
    find one is called the Seeker). Nobody found it by morning: it finds its own way home.
  - **A bear at the berry bushes** eats them bare one after another. Whoever comes near it alone runs; two or more,
    shouting and waving, drive it off (the first to stand up to one is called the Bearchaser). Otherwise it goes back
    into the forest in the evening.
  - **A time of plenty**: every berry bush near the town full at once, more from every picking and catch for three days,
    and a feast of plenty that evening.
  - **A blight on the berry bushes** spreads from bush to bush every day unless the sick ones are cut out and burnt.
  - **Mice in the store** eat some of its food every hour until enough traps are set, or for four days.
  - **A falling star** streaks across a clear night sky and comes down out on the land, glowing where it lies. Whoever
    finds it chooses where the star-stone is kept: by the town's fire, at home, or on the grave of someone dear.
  - **An old map**, found by someone at work in the forest, leads to a place nobody knows of, or to something the people
    who lived there long ago left behind (a bronze bell, a carved staff …), which the town keeps by its fire.
  - **A footrace on a feast day**: whoever wants runs from the fire out to a meadow and back; the winner calls out, and
    the first winner is called the Swift.
  - **Food gone from the store** in the night: the next morning a few suspect whoever was up in the night, and that one
    is hurt. Whoever keeps watch at the store the next night sees what it was (a fox, a badger, a pair of crows), or its
    tracks are found; those who suspected are ashamed, and say so.
  - **A storm fells a stretch of forest**: the trees lie on the ground, quick work for whoever cuts them up.
- **Where it shows**: a notice for each moment, and the town's chronicle tells it; the time ribbon marks the main ones;
  the story has a card for each, with what was said (the bard's song, the finder's words). On the land: the bear, the
  fox, mice darting round the store and a cat by its door, felled trees, withered bushes, a hive, the streak of a
  falling star and the stone glowing where it lies, the star-stone and the old ones' things by the fire; a bard with a
  lute, listeners sitting round the fire, lanterns at night, runners racing.

### Changed

- A guest with a long way to walk (a bard, a peddler, travellers) walks the whole way in a world made from 8.0 on: a
  bard in a test town was caught for days between two stretches of the way, each ending nearer the other. A world from
  before walks as it always did.
- A feeling that had no words for the models now has them ("is frightened: the fire").

### Fixed

- Asking for another voice for an inhabitant no longer throws away the sound of the line it has just said: the page
  could ask for that line a moment later and get "not found" (a page error in the browser's console).

### For towns that exist already

- A town from before round 8 gets none of this. A world made with 8.0 or 8.1 is given the storyteller when 8.2 opens
  it, from that moment on: its past plays as it was.

### Measured on a Tiiny

- The new choices and questions were put to a Tiiny before they were relied on: see [Something happens every
  day](docs/DEVICE_NOTES.md#something-happens-every-day-probed-on-2026-12-08). A parent of a lost child goes to search
  (0.77 of the choice); after the evening's assembly, a third of the choice goes to hearing the bard. Asked whether to
  buy one of the peddler's wares "or nothing", 7 of 10 took nothing: the town is asked which of them it buys. Few go
  near a bear or bother with mice (0.03 and 0.07): two together are enough to drive the bear off, and mice leave after
  four days by themselves.

## [8.1] - 2026-12-08

Lives of their own. The second stage of "a world that lives": every inhabitant wants something beyond today, and
leaves something of its own on the map.

### Added

- **Ambitions.** In the evening, a few at a time, a grown inhabitant without one is offered three things it might set
  its heart on, by what suits it: its nature, its trade, its town and its land. On a Tiiny the decision model chooses
  (with every one named first once); with stand-in minds each chooses by its nature. The chat model then writes why it
  matters, in its own words ("I want a quiet place in the trees where the rain can't find me."), and from then on the
  models are told of it every time, so plans and choices follow it for days.
  - **A work of its own**, which carries its name: an orchard ("Mira's orchard"), a garden beside its home, a lookout
    on high ground, a bench where the view is best, a hut in the woods, a cairn for someone it lost, a tavern. Its maker
    chooses where, of two or three places told in words, and anyone may help to build it. A town has one lookout and
    one tavern, three orchards at the most.
  - **Something to come to**: to walk to every corner of the land, to become the town's master of a trade, to make
    peace with someone it has fallen out with.
  - When it comes true: a notice, its maker says a few words, and the first to make a work of each kind may be called
    after it ("the Planter", "the Gardener", "the Hermit", "the Host", "the Wanderer"). A few days later the next
    ambition is chosen. A work outlives its maker, keeps its name, and can be finished by someone else.
- **What the works are good for.** An orchard bears fruit from its second week on, for anyone to pick (not in
  winter). From the lookout the land within sight counts as looked at, and on a winter's evening a pack in the hills
  is seen before nightfall, as from the crag. At a bench, a garden, a hut, the tavern or the lookout there is somewhere
  to spend an evening; at a cairn whoever mourns is comforted.
- **Free time.** On a day of rest, in the evening and after dark, "do nothing in particular" now has company: fishing
  for fun, a swim in summer, sliding on the ice in winter, playing with the children, whittling, singing by the water,
  picking flowers, watching the stars, an evening at somebody's work. Each suits a nature and a moment, cheers, and those
  who spend it side by side grow a little closer. Each is drawn: a rod at the water, a swimmer in the lake, a singer
  with notes over the head, shavings falling, flowers in hand.
- **Stages ask for fewer inhabitants:** a town 10 instead of 12, a city 15 instead of 18. In thirty days with stand-in
  minds two new towns became towns on days 9 and 10 and cities on days 26 and 28 (made the 7.3 way: towns on days 11
  and 18, no city).
- **Where it shows:** what someone has set its heart on in its card (how far it has come, in its own words, and what
  came true before), the works on the map and their own cards (whose, for whom, whether it bears), notices, the story
  (a filter "Building"), the time ribbon.

### For towns that exist already

- A town from before round 8 gets none of this, and stays as it was. A world made with 8.0 is given it when it is
  opened, from that moment on: its past plays as it was.

### Measured on a Tiiny

- The new questions were put to a Tiiny before they were relied on: see [Lives of their
  own](docs/DEVICE_NOTES.md#lives-of-their-own-probed-on-2026-12-08). Asked with every ambition named first once, the
  one named first came out on top in 22 of 66 answers: no more than chance. The Tiiny chose otherwise than the
  stand-ins would (gardens and the far land, never the tavern). A thought it left without its full stop gets one,
  instead of looking cut off. Free time is offered as "the day's work is done: enjoy the rest of the day with something
  he likes doing": worded plainly ("spend his free time"), it got 5% of a well-fed inhabitant's choice on a summer's
  evening and was hardly ever spent; worded so, 15%, and 23% on a day of rest.

## [8.0] - 2026-12-07

A place of its own. The first stage of a new round, "a world that lives": every new world is a place unlike any other,
and its people decide where they live and where everything goes.

### Added

- **A land of its own.** A new world is made by a new land maker. Rivers run down from its high ground to a lake, the
  sea or the edge of the land, with fords where they run shallow (a ford can be waded, slowly). A valley has an axis,
  a lakeside its lake on one side, an island a ragged coast. There is no ready meadow in the middle any more: the
  town stands wherever its founders choose.
- **A climate.** Birch vale, pine highland, oak lowland, reedy marsh or rocky coast: the world maker lets you choose
  one or leave it to the seed. It sets the colours of the land, which trees grow there (pines, birches, round oaks,
  willows), the colours of roofs and walls, and how much of each thing the land holds (a marsh has clay and reeds and
  few rocks; a highland has ore). Clay lies by the water now, along rivers and shores.
- **The founders choose where to settle.** A new world begins with its founders at the edge of the land, where they
  came in. Three places of different kinds lie ahead, each described in words ("at the edge of the birch wood, with
  soil for fields", "by the river, with stone at hand", "below the rocks, on high ground"), and marked with a
  numbered stake. On a Tiiny each founder is asked which one, with every place named first once (see below); with
  stand-in minds each chooses by its nature. The place most of them are for is where the town stands; they walk there
  and make camp, and the one who likes company best says a few words. The world maker shows the three places too.
- **A town that grows its own way.** Whoever starts a building chooses where it goes, of two or three places of
  different kinds, each in words ("a house by the water, next to Mira's house", "a workshop at the edge of the pine
  wood", "a kiln near the clay pits"). Each kind of building likes its own places: a workshop the wood or the rocks,
  a kiln clay, a weaver reeds, a smithy ore, a field good soil and water, a pen open meadow, a house its kin, its
  friends and the paths. A dash of the world's own chance on top: no two towns grow alike.
- **A wall that follows the town.** A town's wall runs round what stands, a few steps out, with towers where it turns
  and a gate in every quarter where the most feet go, instead of a square.
- **Where it shows:** the stakes and their words while the founders stand at the edge; a notice when they have
  chosen ("4 of 8 were for it"), and the view goes there; the founding in the story (with what one of them said) and
  on the time ribbon; the climate in the world maker. The guide has a section on it: [A place of its own](docs/GUIDE.md#a-place-of-its-own).

### For towns that exist already

- Nothing changes. A town made before 8.0 keeps its land, its square, its wall and its look, and every past moment of
  it plays again as it was. Only worlds made from 8.0 on get all of this.

### Measured on a Tiiny

- The new questions were put to a Tiiny before they were relied on: see [A place of its
  own](docs/DEVICE_NOTES.md#a-place-of-its-own-probed-on-2026-12-07). What that changed: asked with the three places
  in the order given and in the reverse one (as offices are), the place in the middle got 5 of 30 founders' votes,
  because the decision model leans to what is named first and the middle one is never first. Each founder is now
  asked with every place named first once, in one request (about 1.1 seconds a founder).
- A new world on a Tiiny with full minds was founded 40 seconds after it was made (most of it loading the models), and
  its first shelter was marked out at 10:13 on the first morning, as early as in a town of 7.3.

## [7.3] - 2026-12-07

Their own culture. The fourth and last stage of the round.

### Added

- **What a town remembers.** Its founding, each new stage it reaches, the day its wall is closed, each great work it
  finishes, its first wedding, and the death of its last founder. Everything below grows out of that.
- **The stone.** Once a town has a monument, it carves words into it: first for its founding, then for what it lives
  through after that. One of those at the assembly proposes the words (on a Tiiny in its own words; with stand-in
  minds the plain ones, "The wall was closed on day 40."), and the town votes. Twelve lines at the most.
- **A feast of their own.** An assembly may found a feast for a day the town remembers, kept every year on that day:
  three at the most. On the day of one of the world's own feasts the two are one ("the feast of the founding and the
  thaw feast").
- **Years with names.** When a year ends, the chronicler names it after what the town remembers of it ("the year of
  the closed wall"). Where nobody writes, it gets a plain name: after the last thing remembered, or what there was
  most of ("the year of the children"), or "the quiet year". The names head the years in the book.
- **The town's song** (on a Tiiny). At every feast, after the toast, one of them sings an older verse again and then
  a new one: two lines about the one thing that mattered most since the feast before.
- **Paintings** (on a Tiiny with a picture model). The morning after a season ends, one of them paints the town: the
  chat model says what is in the picture, as that one would paint it, and the Tiiny's picture model paints it. The
  town stands still for the twenty seconds or so it takes; the picture model is loaded only for that and given back
  right after. **Paint the town now** asks for one at any time; Settings can switch off the ones at the end of each
  season. The paintings are kept in the world's file.
- **Where it shows:** a fourth tab on the Town card, **Ours** (the paintings, the song, the stone, the years, the
  feasts of their own, what the town remembers), notices, the monument's own card, the story (a filter "Ours"),
  Progress (a branch "Their own"), the book, and the town's answers when it is asked. The guide has a section on it:
  [Their own culture](docs/GUIDE.md#their-own-culture).

### For towns that exist already

- A town from an earlier version is given all of this when it is opened. It remembers its founding (and nothing
  else from before that moment); a monument it has already gets its first words, for the founding, as a new one does;
  the years that ended before it was opened keep no name.

### Measured on a Tiiny

- The painting was measured before it was built, and the new questions were put to a Tiiny: see [Their own
  culture](docs/DEVICE_NOTES.md#their-own-culture-probed-on-2026-12-07). What that changed before release: a picture
  is 576 by 384 (about 8 seconds; from 640 by 432 up it takes 43 seconds and more), the town stands still while one
  is painted (decisions took 9 to 10 seconds instead of 0.3 meanwhile), the painter is told what stands in the town
  (without it all eight paintings showed a meadow and a fire), a verse is about the one thing that mattered most
  (asked for all of it, half of them rhymed and most crammed everything in), a year's name is "the year of" and
  four words at the most, a painting goes before anything else that waits to be written, and the stone keeps a
  proposer's short sentences together (as many as fit in sixteen words).

## [7.2] - 2026-12-06

Hard times and generations. The third stage of the round.

### Added

- **Hard times, if you want them.** The world maker asks: hard times none, some or many. For a town that exists
  already they stay off until you switch them on in **Settings**, for that town, from that moment on.
  - **Fevers.** A cold or wet night, a cold that has bitten someone, hunger or old age can bring a fever, and a fever
    is caught from one another in a talk. Whoever has one is drawn pale, lies down, and can do little else; it
    passes with rest (best under a roof), sooner with someone sitting by the bed, and a remedy halves what is left
    of it. Up and about with it, or hungry, someone grows weak, and the old and the hungry can die of it.
  - **Care.** Anyone may go and sit with whoever lies ill, bring a remedy, and give food. Herbs grow in the forest
    where times are hard; a **healer's hut** brews a remedy from three of them; whoever does that work becomes
    practised at healing, and whoever has seen three through a fever is called **the Healer**.
  - **Two customs** the assembly can take up once the town has known fevers: "We keep whoever is ill apart" (nobody
    walks up to the ill for a talk, and nobody catches it at the bedside) and "We sit with our ill by turns" (each
    evening it is someone's turn, and whoever is sat with mends faster).
  - **Calamities**, one a season at the most, each announced by an omen a day ahead: a **flood** in spring (the
    water stands over the land beside it, the fields there lose what grows on them, paved ways wash out, bridges
    need mending), a **fire** in summer (a house or a shelter burns in the night: whoever comes with water puts it
    out, quicker where a well stands, and so does rain; left alone it burns to the ground), a **drought** in summer
    (four days without rain: the fields ripen half as fast, the land is drawn straw-coloured, and rain sent from the
    Sky tab ends it), and a **blizzard** in winter (snow without a break for more than a day: nobody is called out,
    and the cold bites harder).
- **Generations**, in every town.
  - **Weddings.** Two who are close may ask each other to share a roof. Said yes to, they are wed when the bell next
    rings in the evening: the town keeps a feast for them, they wear wreaths, and each says a vow to the other (the
    chat model; the second hears the first). From then on they are a pair, and may raise a child together, whoever
    they are.
  - **Coming of age.** On the day a child is grown it takes up a trade (on a Tiiny the decision model chooses, from
    the trades the town has the place for, and it knows what the young one has practised) and is given the tool for
    it.
  - **What the old pass on.** Whoever is skilled may show someone a generation younger how the work is done; the
    young one is the better at it for that. And by the fire, every other evening, the oldest tells of a day on
    which someone it knew died.
  - **The founders.** The day the last of those who founded the town dies is told.
  - **The families**, on the People card: everyone who has lived in the town, the dead too, generation by
    generation, each couple with its children.
- **Where it shows:** notices, the Town card (hard times, who lies ill, what is coming, who is to be wed), an
  inhabitant's card (a fever, a trade, a wedding to come), a building's card (on fire, scorched, damaged by a flood),
  the story (a filter "Hard times"), Progress (two branches: Hard times, Generations), and the picture (flames, the
  flood, the dry land, the blizzard, the ill, buckets of water, wreaths). The guide has two sections on it: [Hard
  times](docs/GUIDE.md#hard-times) and [Generations](docs/GUIDE.md#generations).

### For towns that exist already

- A town from an earlier version is given all of this when it is opened, but hard times stay off until they are
  switched on in Settings. Weddings, coming of age, lessons and the families come at once.

### Measured on a Tiiny

- The new questions and sentences were put to a Tiiny, and a town lived through an evening of hard times and
  generations on it: see [Hard times and generations](docs/DEVICE_NOTES.md#hard-times-and-generations-probed-on-2026-12-06).
  What that changed before release: the choice to sit with someone ill says that the ill one lies alone and mends
  sooner with someone by the bed (asked plainly, nobody chose it), and the second of two at a wedding is told to say
  its vow in its own words (once it said the first one's again).

## [7.1] - 2026-12-03

After the city. The second stage of the round.

### Added

- **Great works.** A city can decide at its assembly to build one: a lighthouse, a mill and bakery, a school, or a
  bathhouse at the hot spring. The proposer chooses which, the town votes, and then everyone builds it in three
  stages, with stone and wood, then bricks, then iron and cloth. One at a time, and each of them once. Each changes
  something once it stands:
  - the **lighthouse** brings the trader every third day instead of every fifth, and strangers more often;
  - the **mill and bakery** makes every harvest half as big again, lets stored food keep twice as long, and lets
    the town grow to forty;
  - the **school** has every child grow up practised at a trade, and everyone learn half as fast again;
  - the **bathhouse** makes a bath in the hot spring rest twice as much, and heal.
- **Offices.** From a town on, three offices are filled at the assembly, each for a season: a **speaker**, a
  **keeper of the store** and a **captain of the watch**. The world names the two who have done most for it, each
  says in a sentence why it should be the one, and everyone who stands there is for one of them. Whoever holds an
  office wears its mark by the name.
  - With a speaker, quarrels brought before the town are settled more often, and whoever is far out on the land is
    sent word when the bell rings.
  - With a keeper, the trader leaves half as much again, and food in the store keeps longer.
  - With a captain, the tower is manned by turns on winter nights without a custom for it.
- **A fifth stage, the great city:** 24 inhabitants, 30 things built, a great work that stands, and a speaker.
- **Where it shows:** offices and great works on the Town card and in Progress, a great work's stages on its own
  card and in the picture, a notice for every election and every stage, and the election told with its assembly
  in the story. The guide has a section on it: [After the city](docs/GUIDE.md#after-the-city).

### Changed

- A proposal for a custom is kept in the proposer's own words when it begins with a small "we" too: some
  inhabitants write without capitals, and on a Tiiny their sentences were replaced by the plain ones.
- The Tiiny card names the kinds of request that had only their short name: wishes and thanks, toasts, words at
  a grave, a stranger's plea, quarrels had out, answers of the town.

### For towns that exist already

- A town from an earlier version is given all this when it is opened: a town fills its offices on its next plain
  evenings, and a city is offered the great works.

## [7.0] - 2026-12-02

They notice you. The first stage of a round of new content for the town itself.

### Added

- **A deed a day.** The Town card has a third tab, **Sky**. From it you can do one thing a world day to the town
  that nobody in it can explain: send rain, clear the sky, leave a crate of food, wood or stone by the fire, or show
  a sign (a rainbow by day, a light with a long tail by night). A deed is a command like any other, so the past
  plays the same and shows the sky it had.
- **What they make of it.** Every grown inhabitant believes, more or less, that someone watches over the town.
  Whoever sees a deed believes more, and it fades with the days on which nothing comes. Both models read it in one
  sentence, so it shows in what they choose, say and vote, and two who see it differently talk about it.
- **Wishes.** Whoever believes may ask aloud for what the town is short of: one of them a day, at the shrine or by
  the fire, in words the chat model writes. A notice offers **Grant it**, the Town button carries a star while a
  wish waits, and the Sky tab lists it. Granted, whoever asked gives thanks and believes much more; left
  unanswered, a little less. Rain that comes by itself is taken for an answer too.
- **They name you.** Once half of the grown ones believe, a name for whoever watches is the matter of the next
  assembly: proposed in the proposer's own words, voted on, and used from then on.
- **A shrine,** which a believing town may build, and where wishes are spoken once it stands. Two customs that
  count: a share of every harvest left at the shrine (what the town believes no longer fades), and thanking no one
  but themselves (nobody asks for anything, and it fades faster). A byname, **the Heard**, for whoever asked twice
  and was answered twice.
- **Where it shows:** who believes what on the Sky tab and on each card, a filter "The sky" in the story, a mark
  on the time ribbon for each deed, and a branch "Whoever watches" in Progress.
- The guide has a section on it: [Whoever watches](docs/GUIDE.md#whoever-watches).

### For towns that exist already

- A town from an earlier version is given all this when it is opened. Nothing has happened to it yet, so nobody
  believes anything: its first deed is yours to choose.
- A watching device sees the signs and the wishes, and can do no deed.

## [6.6] - 2026-12-02

On your network, and in a container.

### Added

- **Other devices at home can watch the town.** The page is served to your network, and the start prints the address:
  open it on a phone, a tablet or another computer. A watching device sees the town as it happens, looks where it
  likes, opens every card, reads the story and winds the past back. It changes nothing: the speed, questions,
  leading someone, the worlds and the Tiiny stay with the computer that runs the town. It has **watching** beside
  the town's name, and the buttons it could not use are not drawn. There is no password.
- **`--open`** lets every device do everything, **`--local`** keeps the page to this computer as before, and
  **`--name`** names the computer where the page refuses to answer under a name of it. **Settings** says where
  others find the page and what they may do. The guide has a section on it:
  [From other devices](docs/GUIDE.md#from-other-devices).
- **A container,** for a machine that is always on: `docker compose up -d` with the `compose.yaml` that is now part
  of the project, and the town is at that machine's address. Each release publishes the image
  (`ghcr.io/0xstian/tiiny-people`) for x86-64 and ARM. It runs as an ordinary user, keeps everything in one folder,
  shares the login of Tiiny's own tool if you let it, and gives its models back when it is stopped. In a container
  every device can do everything. The guide: [In a container](docs/GUIDE.md#in-a-container).
- **`--resume`** goes on with the world that was running when the program last stopped. The container starts that
  way, so a town is back by itself after a restart or an update; a town you stopped on the page stays stopped.

### Changed

- **Which requests the page answers.** It used to answer only when asked for as `127.0.0.1` or `localhost`. Now a
  request may also ask for any IP address, this computer's own name, a name given with `--name`, or a name only a
  home network gives (`.local`, `.home.arpa`, `.internal`). A website that points a name of its own at your computer
  is still refused, and so is every request from another site's page.
- **Several pages at once.** One device that switches its sound off no longer silences the voices for another, and
  passing thoughts are written for whoever the computer's own page follows before a watching device's choice.
- **Tried on TiinyOS 0.1.60.** A town ran there for twelve minutes as it does on 0.1.39: no error, and a choice
  took 0.67 s at the median against 0.61 s. What moved on the device for a program that talks to it is in
  [docs/DEVICE_NOTES.md](docs/DEVICE_NOTES.md#on-tiinyos-0160-tried-on-2026-12-02). The address those update notes
  name, `http://127.0.0.1:60000`, belongs to the TiinyOS app on a Mac or a Windows PC; Tiiny People does not use it.
- **The stand-in Tiiny of the tests** can answer like the newer device.
- **GitHub builds the image with every change and runs it with Docker** (`checks/container.py`), and a new browser
  check opens one town as the computer and as another device (`checks/hostcheck.py`).
- **One browser check no longer depends on luck** (`checks/landcheck.py`). Its lookout had often left the crag
  before the page was open, and whoever walked off to look around sometimes found the last unknown place, which the
  check did not expect. It now holds the town until the page is there, and takes both outcomes of the walk.

### Fixed

- **The Tiiny tab names your Tiiny and its version again on a device with the update of late November 2026**
  (TiinyOS 0.1.56 and later). Such a device no longer says either where it used to, so the tab showed "Tiiny
  Pocket" and no version. The name is now asked of the device's account service and the version of its update
  service.

### Security

- **The page is on your network now, without a password.** Read
  [Who can reach the page](SECURITY.md#who-can-reach-the-page) before you start it on a network you share with
  people you don't know: a watching device reads everything the town says and what its models were asked, and
  nothing is encrypted. `--local` is the start for such a network.

## [6.5] - 2026-12-02

The first public version.

### Added

- **Tiiny People is on GitHub,** with a front page that shows a town growing, this change log, notes on security and
  on contributing, and tests that run on GitHub with every change: on Linux with every Python from 3.8 to 3.15, on
  macOS and on Windows.
- **A computer that knows no Tiiny** starts a new world on stand-in minds by itself, and says so. Before, the world
  maker offered full minds first, and such a world stood waiting for a Tiiny that was not there.
- **Settings and the welcome page** show the version and where the project lives.

### Changed

- **The top of the page fits a narrower window.** On a laptop, or with half the screen, the row of buttons used to lie
  over the town's badge. Now the buttons move closer together; where that is not enough they keep their pictures and
  drop their words; and at last the badge drops the weather and the counts.
- **Whoever you lead is no longer hidden behind the bar** on a small window: the camera looks at the middle of what
  the bar leaves free.
- **The manual** is [docs/GUIDE.md](docs/GUIDE.md), and the notes on the device are
  [docs/DEVICE_NOTES.md](docs/DEVICE_NOTES.md). Every picture in them was taken again with this version.
- **The check scripts** are in `checks/` and run from wherever the project lies. A new one, `firststart.py`, starts
  the program on a computer that knows nothing of it or of a Tiiny.

### Security

- **The Tiiny's key stays with the Tiiny that gave it.** Choosing another address on the page used to send the key
  this computer has to whatever answered there. Now the key is taken out of the `tiiny` tool's file instead, and the
  other Tiiny is logged in to with its own password. Going back to the first address in the same run needs no
  password again.
- **Another site's page can ask the program nothing,** not even to look, and cannot show the town's page in a frame.
  Changes were already taken from the page itself only.

### Removed

- `terrarium.py`, which started the program under its old name. Start it with `python3 tiiny_people.py`. Worlds
  saved under the old name (`.terrarium`) open as before.

## Before it was public

Tiiny People was built between 26 November and 1 December 2026, until 6.0 under the name Terrarium.

| Version | Day | What it brought |
|---|---|---|
| 6.4 | 1 Dec | **Being one of them:** lead an inhabitant (a bar of what it could do now, or a click in the picture), type its side of a talk, vote and propose at the assembly, or come to the town as a stranger of your own making |
| 6.3 | 1 Dec | **Ask the town:** a question about the town as a whole, answered from its record, with what the answer was drawn from |
| 6.2 | 1 Dec | **The Progress tab:** the stages, and branch by branch what the town has reached, is at, could do now and cannot do yet |
| 6.1 | 1 Dec | **A town of twenty at full speed:** Auto runs at the pace the Tiiny keeps up with; a talk that can still happen happens; the choice to raise a child says what it means |
| 6.0 | 1 Dec | **The name Tiiny People.** An inhabitant's card that can be read on a laptop. Going back to a moment plays it as it happened |
| 5.4 | 30 Nov | **Meeting them:** ask an inhabitant a question, send one a dream, bynames that are earned, a dog that stays, stories by the fire |
| 5.3 | 30 Nov | **Customs that count:** a day of rest, a night watch, replanting, lanterns, a welcome for strangers, a feast under the full moon: each changes how the town lives |
| 5.2 | 30 Nov | **A land with secrets:** places nobody knows of, walks to look around, outposts. The Tiiny's larger chat models can write for a town |
| 5.1 | 29 Nov | **A lived-in look:** the moon, lit windows, what gathers round a home, small life in the grass and the water |
| 5.0 | 29 Nov | **The town as a show:** Watch mode, Auto speed, the film of the town so far, nights that pass quickly |
| 4.4 | 29 Nov | Wild sheep and a pen for them, wolves in winter, a trader, strangers who ask to stay |
| 4.3 | 28 Nov | **Town life:** pairs and children, feasts, burials and a graveyard, quarrels and making up, dreams of one's own |
| 4.2 | 28 Nov | **A town that grows outward:** trails that wear in and get paved, houses of one's own, bridges, a wall; a camp becomes a village, a town, a city |
| 4.1 | 28 Nov | **Things to make:** tools, clothes, bricks and iron, and the workplaces for them |
| 4.0 | 28 Nov | She and he. **The assembly:** a bell in the evening, proposals, votes, customs |
| 3.1 | 27 Nov | Thoughts over their heads |
| 3.0 | 27 Nov | Weather and seasons that matter, a voice of its own for everyone, smoother movement, talk that repeats itself less, models chosen and fetched from the page |
| 2.0 | 26 Nov | **A game to look at:** the town seen from an angle, a page that is all town with cards over it, the Tiiny tab, the welcome page and the world maker, worlds to download and bring in, finding a Tiiny and logging in, voices |
| 1.0 | 26 Nov | A town that runs by itself on a Tiiny: a decision model chooses, a chat model plans and talks, and everything is recorded so that any moment can be gone back to |

[6.6]: https://github.com/0xStian/tiiny-people/releases/tag/v6.6
[6.5]: https://github.com/0xStian/tiiny-people/releases/tag/v6.5
