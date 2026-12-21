# What Tiiny People relies on from the Tiiny

Measured on one Tiiny (TiinyOS 0.1.39) in November 2026 while building the Tiiny Control Panel. Numbers can change
with the device's software; anything marked *not measured* still has to be. On 2026-12-02 that Tiiny was updated to
0.1.60 and what a town needs was tried again: [On TiinyOS 0.1.60](#on-tiinyos-0160-tried-on-2026-12-02) says what
stayed and what moved.

**The name.** Until version 6.0 this program was called Terrarium, and that is the name it sent to the device.
Everything below that is dated before December 2026 was measured under that name; it reads "Tiiny People" here
because that is what the program is called and sends now. Where the old name itself matters, it is given.

## Reaching it
- Everything goes over HTTP to the device's address, port 80, with `Authorization: Bearer <key>`.
- The address and key are in the `tiiny` tool's config, `~/.local/tiiny/config.json` (`deviceAddress`,
  `account.authKey`). Read them when running; never copy the key into this project.
- After a restart the device is **locked**: only its login answers until someone logs in, and model requests get a
  502. `POST /api/v1/connect` (Host `auth.api.tiiny.local`) always says `data_state`: `locked` or `unlocked`.

## Finding it, logging in, unlocking (`town/setup.py`)
Worked out for the Tiiny Control Panel in November 2026 (from Tiiny's own tool and read-only calls), and used there
since its version 1.4.1. **Tiiny People's own code for this has only ever run against the stand-in Tiiny** in
`tests/fake_tiiny.py`: no password was sent to a real device while building it.
- **Finding:** a UDP message `GADGET_DISCOVER_V1` to port 39217, to everyone (`255.255.255.255`) and to each address
  of the home /24 (some firewalls drop the answers to a call to everyone). A Tiiny answers with JSON: `device_name`,
  `hostname`, `serial_number`, `transport`.
- **The account service** is reached at the same address with the header `Host: auth.api.tiiny.local`:
  - `POST /api/v1/connect` `{"auth_key": key}` answers `status: "ok"` for a key it knows, `"not_auth"` otherwise
    (`"not_activate"` for a device nobody has set up), and always `data_state`.
  - `POST /api/v1/account/auth` `{"password": pw}` answers with `auth_key`. **The device locks itself after three
    wrong passwords**, so Tiiny People stops asking after two.
  - `POST /api/v1/account/unlock_with_auth_key` `{"auth_key": key}` unlocks the data after a restart; no password.

## What it says about itself (read on 2026-11-26, GET requests only)
- `GET /api/v1/sys/device_info`: `device_name`, `device_model_name`, `tiiny_os`, `ram`, `storage` and more. (Since
  0.1.56 without the name and the version: [On TiinyOS 0.1.60](#on-tiinyos-0160-tried-on-2026-12-02).)
- `GET /api/v1/npu/status`: `devices[0]` has `mem_used_mb`, `mem_total_mb` (49,024) and `util_percent`; each running
  task in `occupants[].activate_model[].active_tasks[]` carries `display_type` (the app's name) and `modality`
  (`systemone` for a decision).
- `GET /api/v1/statistics/app_usage?app_id=Tiiny People`: today's `prompt_tokens`, `completion_tokens`, `total_tokens`
  and `request_count` for that name; `GET /api/v1/statistics/app_total` has the sum over all time per name. **Only
  chat requests are counted:** decisions and embeddings don't appear. So the Tiiny tab keeps Tiiny People's own count
  (in the world's file) beside the device's. **The device keeps what it counted under a name for good, and nothing
  clears it.** A device that ran a town before version 6.0 therefore has a row "Terrarium" beside "Tiiny People";
  `tiiny.Device.counted` adds the two (and asks about the old name only where `app_total` has it).

## The models
- **Chat:** `POST /v1/chat/completions` (OpenAI style; streams too). One request at a time per model, in the order
  they came. Measured speeds: Qwen3-8B about 18 tokens/s with the first token after 0.4 s; GLM-4.7-Flash about 14;
  a 35B-A3B "Turbo" model about 43 (two replies only). Thinking is switched with
  `chat_template_kwargs: {"enable_thinking": true|false}`.
- **Decisions:** `POST /v1/systemone` on a "Text Classification" model such as KnowLine-4B. You send a state (text)
  and questions; it answers with a probability for every possible answer in one pass, without writing text. Kinds of
  question: `noul` (yes or no), `choice` (one of several labels, each with a description), `score` (a scale). About
  0.2 s for one question, 7.6 s for the most it takes (64). **A `choice` needs 2 to 255 labels:** over one with a
  single label the Tiiny refuses the whole request (400, "choice needs 2..255 criteria, got 1"). That stopped towns of
  8.1 to 8.4 for good; since 8.4.1 a question with one possible answer is never sent (`scheduler.Scheduler.decide`).
- **Embeddings:** `POST /v1/embeddings`; about 0.2 s, even while a chat model is writing.
- **Different models work at the same time** but share the NPU: two chat models writing at once each took about
  twice as long.
- **A request that waits more than 240 s** fails with "Upstream chat stream timed out waiting for data".
- **A streamed answer** (`"stream": true`) comes as server-sent events: `data: {…}` lines whose
  `choices[0].delta.content` holds the next piece of text, one with `usage` (`prompt_tokens`, `completion_tokens`),
  then `data: [DONE]`. Tiiny People reads a talk this way and says each line as soon as it is written
  (`tiiny.Device._stream`).
- **Measured for Tiiny People on 2026-11-26** (Qwen3-8B, KnowLine-4B-Gen5.5, Qwen3-Embedding-0.6B):
  - **Reading is fast:** a prompt of 1,763 tokens had its first word after 0.7 s. A start that the request before
    also had is kept: 1,734 of 1,760 tokens came from that cache and the first word after 0.2 to 0.35 s. So put what
    every inhabitant shares (the world's rules) first, and what differs last.
  - **Writing:** about 19 tokens/s (160 tokens in 8.6 s).
  - **A decision** (one `choice` question with 8 options): 0.26 to 0.29 s with a state of about 40 words, 1.4 s with
    700 words, and about 0.25 s per question when several are sent at once. Keep states short.
  - **Together:** twelve decisions in a row during a chat reply each still took about 0.3 s; the reply slowed from
    19 to 15 tokens/s.
  - **An embedding:** 0.1 s.
  - **A decision's answer** for a `choice` question: `{"type": "choice", "p": {"<option>": probability, ...},
    "best": "<option>", "confidence": ...}` (as the panel's `decide.ask` returns it).

## The store, and getting a model (read on 2026-11-27)
- `GET /api/v1/models/online_models` lists what the Tiiny's store offers, on the device or not: 105 entries that day.
  Each has `model_id`, `type`, `status` (`not_downloaded`, `downloading`, `downloaded`, `running`), `npu_usage`,
  `params`, `supported` (what the model can do: for voice models `Voice Design`, `Voice Clone` or `Custom Voice`) and
  `tags[0].size` (bytes). The device's own list (`GET /api/v1/models/`) carries `supported` too.
- **Downloading:** Tiiny's own tool sends `POST /api/v1/models/<id>/download/stream` and reads what the device says
  while the download runs. **Tiiny People has never sent this to a real device:** `tiiny.Device.download` and the
  **Get it** button are built from the name of that route and tried against the stand-in only (`tests/fake_tiiny.py`).
  How the real device reports progress is therefore *not measured*; the code takes `progress`, `percent` or
  `percentage`, as a share of 1 or a number out of 100, and otherwise reads how far it is from the store's list.

## How the decision model chooses (KnowLine-4B-Gen5.5, probed on 2026-11-26)
These findings shape `town/minds.py`; change the wording there only with a new probe.
- **Words weigh, numbers don't.** "Hunger 92 of 100" barely moved the odds (eat 0.22). "Miro is starving: its stomach
  hurts and it can think of little else than food" did (food 0.63, eat 0.33). The same for tiredness and loneliness.
  So `minds.body()` says only what presses, in words.
- **A principle in the question helps:** "A pressing need of its body comes first; otherwise it follows its nature and
  what it has in mind." With it a worn-out bot at night sleeps with odds of 0.91 (0.72 without).
- **It follows what a bot "has in mind" strongly:** with "What Miro has in mind: today I build a shelter…" building
  got 0.65 to 0.76; a starving bot with the same plan still went for food first (0.94).
- **Nature shows:** a loner talks with odds of 0.03, a sociable one 0.34; an explorer explores 0.19 instead of 0.03.
- **The order of the options sways single odds by about 0.1,** whatever the labels are (ids, letters or the texts
  themselves). So the options are mixed anew for every question.
- **Every option counts for itself:** four neighbours to talk to made talking four times as likely. So a bot first
  chooses a kind of thing to do ("spend time with someone nearby: A, B or C"), then, with a second question, which.
- **It doesn't plan ahead by itself:** in a first run nobody fetched stone, so no store was ever built, and ten bots
  laid out fourteen fields. Hence the world's own limits per building ("most" in `rules.json`), the note on what a
  material is needed for, and the plans a chat model writes for each bot.
- **Speed in a running town:** a state of about 85 words and 8 to 12 kinds: about 0.4 s. A town of ten made 545
  choices in 29 world hours; with nothing else to wait for, a tick took 0.17 s.
- **A decision takes the app's name too** (`app_id` in the body): the device then lists the work under "Tiiny People".
- `GET /api/v1/models/running` takes 12 ms, `/api/v1/npu/status` 11 ms, the lock check 7 ms, the model list 0.3 s.

## What the chat model writes (Qwen3-8B, probed on 2026-11-26)
These findings shape `town/society.py`.
- **With the system prompt in `society.SYSTEM`** ("You give a voice to the inhabitants… Answer only with what is
  asked for… No explanations, no quotation marks, no lists, no stage directions") and thinking switched off, it
  answered every prompt in character, in plain short sentences, with nothing around them. Examples from the probe:
  a loner greeting a stranger: "I don't need your company. I have what I need."; a plan: "I want to help build the
  shelter today, because it needs more strength. I will work with Pimfi again, as we talked and shared ideas."; a
  custom: "We share food equally so no one goes hungry."; a child's name: "Korvi"; a store: "The Stone House."
- **It still adds quotation marks, line breaks or a full stop after a name now and then:** `society.tidy()` and
  `engine.clean_name()` take them off.
- **How long:** a spoken line (11 to 23 tokens) 0.8 to 1.4 s; a plan (32 to 51 tokens) 1.9 to 2.9 s; an evening
  thought 1.8 s; a custom 0.8 s; a name 0.4 to 0.5 s. Each prompt was about 300 tokens, nearly all of it read from
  the device's cache of the request before (the system prompt comes first and is the same for all).
- **A hungry bot with a plan says so:** "I need to get food first. Can you help me find some berries?"
- **What longer runs showed (2026-11-27, 257 texts of a 35-minute run, counted by a script):**
  - **6 of 171 spoken lines told what the speaker does** instead of what it says, although the system prompt
    forbids stage directions: "Wimko hums a soft tune and walks toward the shelter.", "Then Eliwen smiles and says,
    "I understand."". Mostly where a talk ends. `society.aloud()` drops such sentences (they begin with the
    speaker's own name and speak to nobody); a line that is nothing else is asked for once more with "Only the
    words it says, nothing about what it does", and left unsaid if that fails too.
  - **One line went on with the other one's answer** ("… Faymi said: “I do not need your help.”"): cut there.
  - **3 texts were cut off by their token limit** in the middle of a sentence (a portrait at 45 tokens, a chronicle
    entry at 110, a custom at 30). The limits are now 60, 140 and 40; a sentence cut off after whole ones is
    dropped, a portrait or chronicle ends at its last comma, and a custom that isn't a whole sentence isn't
    proposed.
  - **"He", "she", "him" or "her" in 21 of 257** (13 of 40 plans), though the creatures are "it" everywhere else.
    The system prompt now says: "They speak of one another by name or as “it”, never as “he” or “she”."
  - **A custom proposed on the third evening was the second one again with more hung on it.** The prompt asks for
    "something the town has no custom for yet"; a proposal that has four fifths of an old custom's words in it is
    asked for once more, and not put to the vote if it comes back alike.
  - **One greeting used a third inhabitant's name:** "Good morning, Koren" to Rokko, said by Rokro. Founders used to
    be named by chance, so a town of ten had Rokko and Rokro, Elimi and Eliwen; now names begin and end unlike each
    other (`bots.new_name`), and each inhabitant has a quirk and a liking of its own (two pairs of ten shared a
    quirk, three a liking, and their talk echoed it).
  - **A bug of Tiiny People's own, found in these lines:** a line that began with one word and a comma lost that word
    ("Hello, Lusa. I'm Asana." came out as "Lusa. I'm Asana."; "Yes, I will come." as "I will come."), because
    `tidy()` took it for a speaker's name. Only "Name:" and "Name says," are taken off now.
- **The same counts after those changes (three runs later that day, 71, 71 and 47 texts):**
  - **Cut off in the middle:** none (3 of 257 before).
  - **"He" or "she":** 4 of 71 with the sentence in the system prompt alone, then 1 of 71 and 1 of 47 once it also
    named "him", "her" and "its" (21 of 257 before). It is rarer, not gone.
  - **Stage directions in what was shown:** none of 27, 37 and 25 lines. What the model wrote still had them:
    `Dobko says, "You did not finish it. The shelter is still not done." Dobko adds, "We need more wood…"` and
    `Fayra says, "Good night, Zuli. …" Fayra adds, "…"`. `tidy()` keeps what stands inside the quotation marks when
    nothing outside them speaks in the first or second person (so "Koren said, “come”, and I went" stays whole).
  - **A building named with a sentence:** "The new shelter is called the Safe Nest." `society.named()` takes the
    name out.
  - **An answer that was the line it answered** ("I have food. Let’s find berries together.", twice), **one
    inhabitant saying the same two sentences to two neighbours, and the first neighbour passing them on to a third
    as its own.** A line of six words or more is now compared with what its speaker said or was told lately, to
    anyone; alike, it is asked for once more, and otherwise left unsaid. After that: none of 25.
  - **A plan told about its owner** ("Zulo wants to find a friend…") instead of in the first person, once in 12:
    asked once more with "In its own words, beginning with “I”", and otherwise the old plan stays. Probed with the
    stored prompt of that very plan: 5 of 8 answers were in the first person as it was asked, 8 of 8 with the added
    sentence.

## Talk as scenes, and what comes of it (2026-11-27)
These findings shape the talk in `town/society.py` since version 3. They replace the way described above, where each
line was asked for alone.
- **Why it changed, counted by a script in a ten-day town of six on a Tiiny:** of 218 spoken lines, 49% used four
  words in a row that the same speaker had used before, and 32% repeated the speaker's own plan; one sentence came
  16 times. (In four earlier runs of this project, 150 lines: 22% and 18%, and 41% used four words in a row that
  anyone had said before.) The model copies what it is handed: the sentence about a creature's nature ("can't sit
  still while there's work"), its plan, and the transcript of its last talk.
- **One request writes the whole talk** as a script ("Name: words", then "So: what came of it"), and the answer is
  streamed, so each line is said as soon as it is written. The code chooses what the talk is about (`_topics`), a
  creature's nature goes in as single words, and what two remember of a talk is what came of it, not its lines.
  Fourteen talks written for the inhabitants of a recorded town: the first line after 1.4 s on average (1.7 at the
  most), a whole talk after 6.2 s, 8 words a line; every one had two lines or more and an outcome.
- **Never list in a prompt what is not to be said.** A list of six worn phrases ("not to be said again") brought four
  of them straight back. Lines are checked after they are written instead (`_fit`): against what the speaker said
  before, the runs of four words it and the town have worn out, its plan, and the meaning of its last thirty lines
  (embeddings: 0.13 s each).
- **It writes more lines than asked for:** asked for 2 to 4, it wrote more in 37 of 66 scenes, up to 12. A talk takes
  one line more than asked at the most. The last line was still read, for the outcome behind it.
- **"So:" doesn't always stand alone:** in 4 of 66 scenes it came at the end of the last spoken line or behind a
  speaker's name ("Kolo: So: we both live in the town."), in 2 it was missing. `society.Script` finds it wherever it
  stands, and nothing after it is said.
- **A town of eight for 55 minutes at four times the usual speed** (4.3 world days, autumn into winter, usual weather):
  227 lines in 63 talks about 14 different subjects. Four words in a row that the speaker had used before: 3 lines
  (1%); that anyone had used before: 21 (9%); of the speaker's plan: none. Asked: 1,698 choices at 0.58 s, 392 second
  questions at 0.46 s, 66 talks at 5.35 s, 74 plans at 2.2 s, 59 talks weighed at 0.83 s, 32 evening thoughts at
  3.73 s, 10 lives told at 7.26 s, 404 embeddings at 0.13 to 0.15 s. Nobody died; the sky changed twelve times and a
  storm set two unfinished buildings back.
- **What that run turned up, and what was done about it:**
  - *Nobody quarrelled, in 63 talks.* See the next section.
  - *"First words" twelve times,* three times for one pair: two counted as strangers until they had talked three
    times. Now only when they have never talked.
  - *Four talks ended after one line:* the answer was "I know." or "I do.", which the same neighbour had been given
    before. An answer of fewer than four words may be given again, and a talk that breaks off after its first line
    is asked for once more from there ("Their talk so far: … Write how it goes on").
  - *12 of 30 opinions were words spoken to someone* ("You know I don't have a bed."), because they were asked for
    as a line beginning "Name:", which is how a script names a speaker. And 11 began "Still …", three ended "but
    maybe tomorrow". They are now asked for as a sentence that begins with the other's name; one that speaks to
    someone, or uses three words in a row of an earlier opinion, is not kept.
  - *"The town of Terrarium"* (the program's name then) in every life story, whatever the town was called: the system prompts now carry the
    town's own name. A founder was "102 days old" on day 2: the chronicler is now told "one of the founders, grown up".
  - *"She" or "her" in 5 of 329 texts,* though the system prompt forbids it. `society.neuter` puts them right word
    by word.
  - *Two inhabitants set out with the same plan, word for word,* and two founders said the same sentence about their
    sites: each is asked for once more.
- **The same town again with those changes, and with voices** (50 minutes, 4.1 world days): 232 lines in 64 talks
  about 18 subjects. Four words in a row that the speaker had used before: 8 lines (3%); that anyone had used: 27
  (11%); of the speaker's plan: none. One talk of a single line (four before). "First words" six times (twelve
  before), each for two who had never talked. 24 opinions, every one a sentence about the other. Two quarrels, hard
  words three times, one making up, one grudge from an opinion; one inhabitant had fallen out with four neighbours
  by day 4, and the news of its quarrels went round ("Iniwen and Asafi quarrelled."). Nobody died. Asked: 1,326
  choices at 0.59 s, 369 second questions at 0.46 s, 88 weighings at 0.65 s, 68 talks, 67 plans at 2.05 s, 32
  evening thoughts at 3.11 s, 318 embeddings at 0.12 to 0.14 s, 244 spoken lines at 1.67 s.
- **What the second run turned up:**
  - *An outcome cut off by the token limit* ("Iniwen and Asafi…"): no outcome is kept then.
  - *A building named with three names at once* ("The new shelter, the safe place, the res"): `society.named` keeps
    the first.
  - *A neighbour of four days was still "a stranger"* to the models, because two talks didn't yet make an
    acquaintance. Now a stranger is someone it has never talked with; after that it is "someone it has met".
  - *Nobody voiced a grievance in the day and a half after falling out.* Whoever is sore goes to the other less
    often: over 30 second questions ("Whom does it go to?") of that town, "someone it is sore at" got odds of 0.25
    where chance alone would give 0.42; worded "someone it has a bone to pick with", 0.32. The choice is worded
    that way now, and when the two do meet, the grievance weighs more than all other subjects together.

## How the decision model weighs a talk, and a view (probed on 2026-11-27)
The decision model reads a finished talk and says how it left the two (`society._judge`): one request, three
questions (`left`: closer, as before, further apart; "did they quarrel?"; "was it warm?"), 0.83 s.
- **A quarrel or a making up needs two answers that agree.** Quarrels written by hand got "further apart" 0.97 and
  "quarrel" 0.72 at the least, warm talks "closer" and "warm" above 0.6; of fourteen ordinary talks none reached 0.6
  on both. In the town above, none of 59 talks did either.
- **Plainly further apart, without being a quarrel:** the four talks of that town that parted worst had "further
  apart" 0.80 to 0.89 and "quarrel" 0.27 to 0.58 ("It's everyone's problem. You know that." / "I know enough.").
  Such a talk now leaves two on bad terms: both are sore at each other for a few days (`engine.WORDS`).
- **What one thinks of another** (the evening opinion) is weighed too, with one `choice` question: fond, neither,
  cross. Read on the device: "… is the best builder the town has" fond 0.83; "… gathers berries in the morning"
  neither 0.96; "… is patient, but too slow" cross 0.33; "… always knows where to find berries, but never helps"
  cross 0.71; "… talks behind everyone's back" cross 0.92. Fond minus cross moves how much it likes the other by a
  twentieth of that; at −0.7 or below it is sore at it (`engine.CROSS`).
- **Left to itself, the writing model makes every grievance a quarrel.** Told "says so to its face; whether that ends
  in a quarrel or in an apology depends on who the two are", seven of eight scenes were quarrels, and five of seven
  attempts to make up as well. So the code decides how it goes from who the two are (a generous or friendly one
  says it is sorry, a stubborn one hits back, `_topics`) and tells the model: "… sees that … has a point, and says
  it is sorry."
- **A talk about a grievance holds an accusation by its nature,** so the three questions above called six of ten such
  scenes a quarrel, among them one that ended "I'm sorry, Bruna." / "You don't have to be." These talks get a fourth
  question: "How did their talk end?", settled, left open, or worse. Of sixteen scenes read by hand, the two that
  were settled got "settled" 0.79 and 0.84 and the others 0.40 at the most; "worse" never got more than 0.44, even
  for "Fine. Then let's not speak at all." So: settled from 0.6 is a making up; further apart and a quarrel by the
  other questions, with "worse" above "settled", is a quarrel; anything else leaves it open (a grievance that was
  spoken is then over, an apology that wasn't accepted changes nothing). By that rule the ten grievances came out
  as one making up, five had out and four quarrels, and the six attempts to make up as one making up, three
  unchanged and two quarrels. Ten grievances written anew under the final rules: four quarrels, five had out, one
  making up; of four attempts to make up, two succeeded ("I like you too, Asafi. Even when you're slow."), one
  changed nothing and one ended in a new quarrel. (A making up also counts when the talk was plainly closer and
  warm by the first questions, as for any other talk.)

## Passing thoughts (probed on 2026-11-27)
What goes through the mind of the inhabitant someone follows (`society._think_muse`), shown in a thought bubble. Three
rounds with the eight inhabitants of the town above, 47 thoughts each, read one by one and counted by a script.
- **Asked with the whole situation a plan gets:** 1.44 s each, 13 words each. 18 of 47 began "Kolo thinks: …", and
  three were nothing else. Of the 25 that could be kept, 18 were about the cold, the fire or keeping warm (it was
  winter, and the situation said so twice), and four began "The store has enough, but". Good ones were there too:
  "I wish I could name every branch and root, every shadow and song, in the forest."
- **A light setting, and the thought asked for bare** ("Write only the thought itself … Not “Kolo thinks”"; who it
  is and the hour, how it feels only when something presses): "… thinks" was gone but for two. Now the model went on
  for as long as it might: "Cold water waits. I carry food. Store will keep. No rush. My back feels good. The path
  is clear. …", 32 tokens and 2.0 s each, of which the first sentence is the thought.
- **`"stop": ["."]` is honoured** by `/v1/chat/completions`: the answer ends before the first full stop. With it a
  thought takes 0.86 s and 12 tokens (356 read). 33 of 47 were kept: "The water sings.", "Iniwen still mad." (from
  one that "speaks in few, blunt words"), "Iniwen said I was lazy.", "The wind smells like snow.", "Rokbas brings
  berries, never talks.", "I could help others, but I'd rather eat." The 14 not kept were told about the inhabitant
  instead of thought by it ("Faymi chips the stone"), or used four words in a row of an earlier thought, its own or a
  neighbour's ("The snow is soft, …" came five times). No thought spoke to anyone. Two had soup in them, which the
  town doesn't have.
- **What a thought turns on is chosen by the code** (`_facet`), from what is really there: where it stands, the work in
  front of it, the weather, how it feels, whoever it is sore at, a friend, a neighbour it has a view of, its family,
  someone who died, its longing, what it loves, one fact about the town, its last talk. Asked bare, every thought
  was about the weather.
- **In a town of ten with its page open** (four times the usual speed, one inhabitant followed, another every five
  minutes; 1.5 world days in the 20 minutes before the device's own software took the chat model, see *Who is using
  it*): 39 passing thoughts asked, 25 kept, 1.15 s each beside the town's other work, 12 tokens written and 362 read
  each. That is one new thought for the followed inhabitant about every 47 seconds, 462 of the 5,300 tokens the chat
  model wrote, and 45 seconds of its time in twenty minutes. "The wind smells like rain, but the sun is still warm.",
  "I wonder if the stars would listen if I told them my secrets.", "The rain taps like a friend.", "Dobbas is loud."
  (beside a neighbour that hums). Two who met waited 3.4 s on average for the first line of their talk (17 ticks at
  the most, 39 talks); in a town where nobody was followed it was 2.7 s (63 talks). So a passing thought can hold a
  talk's first line up by a little under a second.
- **What that town turned up:** "Rain is good." came to two inhabitants, and to one of them after "The rain is good,
  but I wish I had a roof."; one spoke of itself by its byname ("The Mild is tired of searching."). A thought that
  is a neighbour's, a shorter form of its own, or told under its byname is not kept now.

## She and he (probed on 2026-11-28)
Since version 4 every inhabitant is a she or a he, and the models are told who is which: "Halro (she), called the
Wanderer: … She speaks in few, blunt words.", "The others in the town: Olara (he), Senwen (she), …". Asked of Qwen3-8B
for the ten inhabitants of a town that had run on the device (`checks/sheprobe.py`; every text read, and counted
by the script before anything was put right):
- **147 texts** (74 lines of 16 talks, 27 evening thoughts and views of a neighbour, 10 plans, 20 passing thoughts,
  10 portraits, 6 life stories). **32 of them spoke of someone as she or he; 3 of those had it wrong as written**
  ("I didn't know he was working so hard" of Senwen, a she; "Dobbas … and he is the only one who will help me").
  All three were put right by the town, and nothing was put right that had been right. **Nowhere was an inhabitant
  still called "it"** (the "it" in the seven texts that name someone was the rain, the well, the wood, the store, a
  field).
- **Where it goes wrong: a third who is talked about.** Evening views ("Senwen is clever, but she hides her own needs
  behind jokes"), portraits and life stories were right every time: there the writer has the card of whoever it writes
  about. In a talk it has the cards of the two who talk, and of a third only the name. Twenty talks about a third
  (news of what a neighbour did, and gossip): **without being told who the third is, 14 of the 27 lines that said
  "she" or "he" had it wrong**, which is a coin's toss. **Told in one bracket behind the subject ("… Pimna has
  finished the well. (Pimna is a he.)"), none of 38 did.** So a talk's subject now says who the others in it are
  (`society._who_is`).
- **What is put right** (`society.regender`): a sentence that names exactly one inhabitant, or follows one that did,
  gets that one's words ("Dobbas … he" becomes "she"); in a talk the two who speak don't count (they are "you" to
  each other), the third the talk is about does. A sentence that names two is left alone. In all three rounds
  together 17 lines were changed, every one of them rightly; the town counts them (`Thoughts.righted`).

## The assembly (probed on 2026-11-28)
In the evening a bell calls the town together; whether to go is each one's choice, and what is said there is written
by the chat model (`society._think_assembly`). Probed with the ten inhabitants of the same town
(`checks/assemblyprobe.py`):
- **Going is the decision model's choice, and it chooses as hoped.** Told "The bell has rung: the town's assembly at
  the meeting place is about to begin, and the others are on their way there", with going as one of the kinds of
  thing to do: for 9 of 10 it was the likeliest (odds 0.15 to 0.87, 0.61 on average; the tenth would rather carry
  its goods to the store). Very hungry with nothing to eat: for none (0.03; getting food 0.90 to 0.98). Worn out:
  for 3 of 10 (0.26; sleep first for the others). So whoever stays away has a reason one can see.
- **The votes follow who they are.** Three proposals about sharing ("We share our tools …", "We share the stone …",
  "We share our burdens equally …") split the town the same way, five to five, the generous for and the headstrong
  against; "We take turns sharing a story every full moon" split it seven to three, along another line. A vote
  takes 0.41 s.
- **Who speaks, and for what, is decided before a word is written** (the two to four who are keenest and surest of
  their vote, an opponent first, with some chance in it and not the same ones as the evening before). Told only
  "Halro is against it. Vekfi is for it.", 21 of 22 lines were on their side (read by the decision model, and by
  me), but 14 of the 22 began "I say yes" or "I say no".
- **So each speaker's stand is told in words of its own** ("Dobbas is against it, and a little offended that it was
  proposed at all", "Senwen likes it, and wants it kept from tomorrow on", "Bruli is for it, though she sees what it
  will cost"), and the lines follow: "That's not how we've done it before, and I didn't ask for it. You should've
  asked me.", "Yes! Let's start tomorrow, I'll bring the stones …", "I like it, but the rub stones will cost more
  than usual, and the water will be colder.", "Share, and the forest will feed you. Keep, and the river will dry
  up." (from one that speaks in sayings), "A custom is a chain, and I'll not be bound by one that does not lift me.",
  "No, no, no! I'd rather do without than hand over my best axe to a stranger." In the last round, with everything
  below in place, **16 of 16 lines were on their side**, none told about its speaker, and four began "I say yes" or
  "I say no": all four of one assembly. Of those only the first keeps it now; the others begin with their reason.
- **What an assembly costs:** one proposal (1.6 s, 21 tokens written), a vote for everyone else who stood there
  (0.41 s each), one scene for the answers (6.2 s, 100 tokens). With nine voters that is 10 to 13 s of the Tiiny's
  time and about 120 tokens of the chat model's hourly budget.
- **What went wrong on the way,** each seen once or twice in sixteen assemblies and now handled: told how each one
  stands, the model told about them instead of having them speak ("Senwen: Senwen says it's unnecessary, and she's
  tired of being asked …": four lines, none of them speech), so the request now asks for the speakers' own words
  in the first person, and is made once more when fewer than two lines came of it; a script whose lines began with
  a colon (":Inimi: Stories for tools? …"), which is read now; "Senwen cheers: Stories bring us together!", of
  which the words are kept; and the proposer called "he" by a speaker who had not been told she is a she, so the
  request says it.

- **In a town of ten with its page open and voices on** (2026-11-28, four times the usual speed, three world days in
  46 minutes, the bell still at seven in the evening): on the first evening four came, the assembly opened at the
  latest moment, one proposed ("We share the wood and stone equally so no one is ever without the tools to build and
  survive."), one answered against and one for, each spoken in its own voice, and the count was three to one. The
  other six were not there because **five were asleep by seven**: the town's hourly copies show one or two asleep at
  five in the afternoon and five at seven, on both evenings. So the bell now rings at five. Of the five who were
  awake and asked when the bell rang, three went at once and two went on building; one of those came after all.
- **With the bell at five** (the same town made anew, eleven minutes, the same day): eight of ten were awake and
  free when it rang; five chose to go at once (odds for going 0.70 to 0.84) and a sixth twenty minutes later; two
  went on with other things, two were having a nap. The assembly opened at the latest moment, which was then three
  quarters of an hour after the bell, with four standing there: the other two were 26 and 33 steps from the middle
  and arrived after it had opened, too late for a vote. So it now waits up to an hour and a half, and for whoever
  is on the way.
- **With that, in a town of ten over two evenings** (the town with workplaces of the next section): it opened 71
  and 28 minutes after the bell with seven and with eight standing there, nine came each evening, and the counts
  were five to two and six to two. The same one stayed away both times.
- **She and he in that town:** every she had been given one of the voice model's F voices and every he an M voice;
  66 texts spoke of someone as she or he, and three were put right. 1,269 choices at 0.57 s, 160 chat requests at
  4.2 s, 7,010 of the hour's 30,000 tokens.
- **The Tiiny's own software took the chat model twice that morning** (a `summary` task of TiinyOS on the Qwen3-8B a
  probe or the town had loaded: 09:08 to 09:14 and 09:45 to 09:55 UTC, each about half an hour after the model was
  loaded). The town waited and went on by itself; the probe left the model loaded, and it was unloaded once
  TiinyOS had finished.

## Things to make (probed on 2026-11-28)
Two more kinds of thing to do ("fetch material for making things", "make something") beside the eight there were.
Probed for a town of ten that has its workplaces and materials (`checks/makeprobe.py`), then run as a town
(`checks/realmaking.py`):
- **More to choose from costs nothing that can be measured.** A choice among ten kinds took 0.56 s (0.57 s with
  eight); the second question, which thing to make, 0.44 s.
- **The new kinds don't get in the way of a need.** Very hungry with nothing to eat: getting food was the likeliest
  for 10 of 10 (odds 0.92 to 0.98), as before. Freezing with no roof and no cloak: starting a building for 10 of 10
  (0.28 to 0.67), making something 0.06 to 0.21.
- **Making is seldom the likeliest thing, and gets done all the same.** On an ordinary morning its odds were 0.07
  to 0.14 (carrying goods to the store was the likeliest for 7 of 10). In the town, 24 of 716 choices in two world
  days were to make something and 38 to fetch material, and twenty things were made: seven pieces of cloth, a
  cloak, a scarf and a hat, a piece of iron, nine tools (seven of stone, two of iron).
- **Which thing: a tool for its own hands first** (for 9 of 10, 0.58 to 0.81; cloth second, a garment last). Also
  when freezing: the tool for 8 of 10, the cloak 0.14 to 0.39. So whoever the cold has bitten since yesterday is
  now offered the cloak first, with the reason in its words ("she has been freezing, and it halves what the cold
  costs"). That is not yet tried on the device.
- **A town with a store walked to it all day.** 169 of those 716 choices (24%) were "bring what he carries to the
  store" (85, often a single piece of food) or "fetch food from the store" (84): the decision model likes the store
  (the likeliest kind in 115 choices). Now food is fetched only by whoever carries fewer than two, and goods are
  brought only by whoever carries four of something, or six food. In the next town such walks were 5% of the
  choices (see the next section).
- **What the chat model wrote:** plans that name what is to be made ("Today I go fetch reeds from the field, maybe
  I can make a cloak and show them all how good I am."), though half of them were about the store ("Today I go to
  the store to give two food and take some cloth for my cloak."); thanks for a garment that read right ("You didn't
  have to, Asado." "I thought of you." "It's warm, even for the cold."); talk with the town's weaver ("The cloth is
  tight, but the thread holds." "Good. We need more than rags." "Then give me the time, not the praise.").
- **Who made it?** Told "Vekren has made himself a stone axe today, and shows it to Wimro", the model had Vekren
  ask "You made that axe?" in one of two talks. Three wordings were then tried with the same pairs
  (`growprobe.py`): told that the maker "shows" it, or "holds it out", the wrong one asked "You made that axe?" in
  one talk of four and one of three; told "Today Pimnu made a stone axe. It is Pimnu's own work, and Pimnu is the
  one who speaks of it first; Initi sees it for the first time.", the maker spoke of its own work in three of three
  ("Initi, look! I made a stone axe." "You did? Where did you find the stone?"). That wording is used now, but it
  did not settle the matter: in the next town the one such talk was the wrong way round again (see the next
  section), so the first line is checked as well. (Small numbers: eleven talks in all, read by me.)
- **TiinyOS came again:** 28 minutes after the town had loaded the chat model, a `summary` task of TiinyOS took it
  for more than twelve minutes, until the run ended. The town waited ("The Tiiny is working for TiinyOS"), stopped
  when it was told to, left the model loaded as it should, and the model was unloaded a minute after TiinyOS had
  finished.

## A town that grows outward (probed on 2026-11-28)
Houses of their own, a bridge, a wall, trails and paving: four more choices, in a kind of their own ("build a house
for herself: a home of her own, where she rests better than in a shelter") or among the kinds there were (a bridge
and the wall among the buildings to start, work on the wall and paving among the work). Probed for a town of ten
that has everything a town of its age has, on a land with an island (`checks/growprobe.py`):
- **Twelve to fourteen kinds to choose from: 0.67 s a choice** (0.56 s with ten), the second question 0.53 s.
- **A house is wanted most by whoever has no bed.** With beds in the shelter, the house was the likeliest thing
  to do for 3 of 10 (odds 0.09 to 0.19); told "He has no bed", for 6 of 10 (0.19 on average). An owner who could
  raise its house by a step: the likeliest for that one (0.26).
- **Among the buildings to start, the bridge comes first for everyone**: "a bridge across 2 tiles of water, to
  land nobody has ever set foot on: there is more to find there" got 0.31 to 0.51 from all ten, before a smithy, a
  shelter or a field. In a town, marking out the wall got 0.12 to 0.25 beside it (second for five of ten).
- **Once the wall is marked out, it is built:** working on it was the likeliest kind for 6 of 10 (0.22 on average,
  the highest of all kinds), and against paving a trail the wall got 0.91 to 0.98 from all ten.
- **What the chat model wrote:** plans about it ("Today I go to break stone, for the wall needs more stone and I
  carry stone already."); what a founder says ("I'm going to build that bridge, and you'll all see.", "I'm going
  to build a house where the sun shines and the rain doesn't touch.", "The wall will keep the rain out and the
  cold in."); names ("The House of Quiet" for a house, "The Thrifty's bridge" for the bridge of one called the
  Thrifty); news in talks ("Pimnu, the bridge is done. Lufi put the last plank in." "Oh, really? So we can go see
  the other side now?" "Yes, but it's rainin'. The path might be muddy."). Told that someone "has marked out a wall
  round the town", one talk ended with "The wall is complete, and the town is safe", so the news now says that it
  has yet to be built.
- **As a town** (`checks/realgrowth.py`: ten inhabitants, given the buildings, goods and age of a town but no
  house, bridge or wall; fifty minutes at four times the usual speed, 3.8 world days, 1,234 choices at 0.73 s):
  - **The bridge first, as the probe said:** marked out after two and a half world hours and finished three hours
    later (two tiles, to the island; its builder called it "The Sky Bridge"). A second one, five tiles across the
    lake to save a long way round, took twenty hours ("The Rainbow Span").
  - **The wall was marked out on the second night** ("The wall will keep the cold out and the curious in.") and
    eleven of its twelve parts stood two days and twenty-two hours later: 87 choices were work on it. Twelve
    stretches of trail were paved (5 choices).
  - **Houses were the weak spot: one was marked out, and it was two thirds built when the run ended.** Building a
    house was chosen once in 1,234 choices. Only one house could be going up at a time, and work on it stood among
    the town's works, where the wall got nine tenths of the odds. Now two can go up at a time, and an owner's own
    house is offered with the other things for a home. (In the next town on the device one house was finished and
    two more begun: see "Town life".)
  - **Walks to the store were 5% of the choices** (60 of 1,234; 24% before the rule above). What took their place
    was walking off to look around: 246 choices, one in five. So a walk is now offered only to whoever hasn't been
    for one in the last three hours. (In the next town on the device walks were 7% of the choices.)
  - **Eleven of thirty-seven plans were about it** ("Today I will bring stone and wood to the wall, for it needs a
    closed circle and we are not yet a city.", "Today I go check Olami's house, since she needs more stone and I
    have some to spare.").
  - **The talk about something made went wrong again** in the one such talk of the run ("You made a scarf." "Did
    you?", said by the one who had made it), with the wording that had been right three times of three in the
    probe. So a first line in which the maker asks the other whether it made the thing is not said now, and the
    two talk about something else.
  - Four assemblies, with eight, seven, seven and five standing there when they opened. 178 chat requests at 3.7 s,
    7,615 of the hour's 30,000 tokens. TiinyOS did not ask for the chat model this time. The device was left as
    found.

## Town life (probed on 2026-11-28)
Feasts, burials, a newborn shown to the town, two called to have it out, dreams that come true, pairs. Going to a
feast or a burial is the same kind of choice as going to the assembly, worded for what it is ("go to the harvest
feast at the meeting place, which is about to begin: the bell has rung, and the whole town makes merry there
together"). Probed for a town of ten in autumn (`checks/lifeprobe.py`):
- **The bell for a feast: going was the likeliest thing to do for 9 of 10** (odds 0.24 to 0.97, 0.85 on average),
  and for 8 of 10 who were worn out (0.50). **Very hungry with nothing to eat, only 2 of 10 went** (0.34; the other
  eight went for food), although a feast is where there is food. So the choice now says "there is food from the
  store for everyone who comes, and singing". (Asked again the next day: 10 of 10, see "Wild animals and visitors".)
- **The bell for a burial: 6 of 6 who knew the dead went** (0.44 to 0.63); very hungry, none of them (0.09).
- **A few words at the grave** (2.2 to 2.7 s each) held something true about the dead, as asked: "Vekren knew how
  to keep the fire warm even when the wind howled. He never let the cold take the hearth." One of three said "she"
  of a he ("Roksa was always careful with the berries, never took more than she needed."): the writer was told the
  speaker's name and the dead one's, and took the pronoun from the wrong one. Whoever lies there is now given as
  the one the words are about, and a wrong "she" or "he" for that one is put right.
- **A word at a feast** (2.1 to 3.3 s): "The snow is gone, the fire is warm, and the food is good. Let's make sure
  the fields get planted before the rains come." "We made it. The fire burns strong." One of four praised its
  speaker ("Look at the store, all full and ready, thanks to me.").
- **A newborn shown** (1.3 s): "Here's Moro, the newest light in our fire." The name was in all three lines, as
  asked; one got it backwards ("Pip is our new name, and I say it loud.").
- **Two called to have it out** (3.2 to 6.0 s for three or four lines). Told that it stays open, all three scenes
  stayed open without a new insult in two of them ("I help when I can, and I can when I choose." "That's not
  helping. That's choosing not to."). Told that it is settled, the other said sorry in two of three; in the third
  it explained itself and nobody accepted anything. The wording now says who says sorry, plainly and before them
  all, and that the first one says in the last line that it is good again. (Asked again the next day: 3 of 3.)
- **A dream come true, told to a neighbour, was on its subject in one of three talks.** "To be thanked, just once,
  without having to ask" became "You owe me a thank you, Fayli."; "to be remembered for something kind" became a
  talk about where the monument should stand. The talk is now told how it came true as well ("someone came to thank
  him"), and that the one it happened to tells the other that it has happened. (Asked again the next day: 3 of 3.)
- **That two are a pair now was told rightly in three of three** ("You heard? Lumi and Dobka are a pair now." "I
  heard. They've been eyeing each other all summer.").
- A choice took 0.60 s, a vote 0.42 s.
- **As a town** (`checks/reallife.py`: ten inhabitants in a village, one of whom had died in the night, a
  couple with a newborn, two with a grudge, a harvest feast that evening; 45 minutes at four times the usual speed
  with voices on, 3.4 world days, 1,352 choices at 0.73 s, 184 chat requests at 5.1 s):
  - **The burial:** the bell at ten, seven at the grave when it began 34 minutes later, eight in the end ("Vekren
    knew how to keep the silence strong. He made the quiet a place to rest."). The newborn and one other stayed
    away.
  - **The harvest feast:** five there when it began, nine in the end, 10 food eaten from the store ("The feast is
    good, and the store is full. Let's make sure the weaver is done before the snow comes.").
  - **The next evening's assembly:** seven came; the mother showed the newborn ("Pip is my daughter, and I will
    keep her safe."); a custom was proposed and kept, four against two. **The two with the grudge were never both
    at an assembly** in three evenings, so nobody was called to have it out: that has only been seen in the probe.
  - **Houses, the weak spot of the run before:** one was finished ("The House of Quiet Steps") and two more stood
    at 90% and 32% when the run ended; 4 choices marked one out and 42 were work on one. **Walks to look around
    were 7% of the choices** (20% before a walk was offered only now and then), walks to the store 5%.
  - Two bridges were built, 24 stretches paved (all a village may), a kiln and a weaver finished. Five of 84
    lines that spoke of someone as she or he had it wrong and were put right.
  - **A name was cut off: "The Kiln of Fire and".** A name gets twelve tokens. One that ends on a word a name
    cannot end with ("and", "of", "the" …) now loses that word: "The Kiln of Fire".
  - For the last eight of the 45 minutes a second town used the same Tiiny (its owner had started one). Both ran;
    the models then belonged to whichever town had loaded them last, and this one gave back only what was still
    its own.

## Wild animals and visitors (probed on 2026-11-29)
Wolves, sheep, the trader, strangers: three more choices (herd the wild sheep home, shear them, keep watch at a
tower), a pen among the buildings to start, and two kinds of guest one can go and talk to. Probed for a town of ten
on a winter day (`checks/wildprobe.py`, the town of `wildprep.py`):
- **Eleven to twelve kinds to choose from: 0.64 s a choice,** the second question 0.51 s, a vote 0.47 s.
- **Woken by wolves, nobody went to the tower at first.** Told "Wolves are about tonight: whoever is alone outdoors
  is in danger. A roof, company, the fire and a closed wall keep them off" and, last, "It is dark, and at night the
  creatures of the town sleep", sleeping on got 0.60 to 0.87 from all ten and keeping watch 0.02 to 0.06: from where
  each of them stands that is the right answer. Told instead what is at stake and that it is theirs to choose ("The
  howling of wolves has woken the town: 3 of them are about tonight. … They are after the sheep and the food in the
  store: only someone keeping watch at the tower would turn them back. … It is dark."), with the choice worded "go
  and keep watch at the tower, so that the wolves turn back and leave the town's sheep and its store alone", **the
  watch got 0.10 to 0.21 (0.14 on average) and sleeping on 0.20 to 0.48.** Sleep stayed the likeliest for every one
  of them, so most turn over, and with ten awake one of them usually goes.
- **Out on the meadows when the wolves come, going home to sleep was the likeliest for 10 of 10.**
- **A pen** got 0.07 to 0.17 among six buildings a town could start (the bridge comes first, as before). With a pen
  that has room, herding got 0.18 of the work on average and shearing 0.35 once sheep with wool stand in it, beside
  the wall. (In a town its owner ran for seven days, the pen was built on the sixth and nobody had herded by the
  time it stopped, sixteen hours later: 18 times the work on offer included it.)
- **Whoever seeks company near a guest goes to the guest:** the trader got 0.89 to 0.97 among those to talk to (four
  neighbours beside it), a stranger 0.62 to 0.93. Seeking company at all was the likeliest kind for one or two of
  ten.
- **A stranger's question divides a town about evenly, by who they are rather than by how the town fares.** "Mira,
  a stranger, has come to the town and asks at the assembly whether she may stay and live here. She kept sheep in
  the hills until the wolves took the flock. She is a practised farmer. Does Olo want her to stay?" got yes from
  0.12 to 0.78 (0.43 on average: four of ten), and no differently in a town with an empty store and everyone very
  hungry (0.54) or with no bed to spare (0.43). With a sentence on what the town has ("The town has a bed free for
  her, and its store is full."): 0.56 (six of ten); "but hardly any food in its store": 0.51; "no bed free for
  her": 0.37 (three of ten). So a bed counts a little and hunger hardly; a town that is full is not asked at all.
- **What the stranger says for itself** (2.2 s) keeps to its trade: "I come from the hills where the snow stays
  long. I can tend the sheep and mend the fence." (a shepherd), "I came from a place where the stones were cold and
  the stories were few. I can build walls that keep the wind and the snow out." (a mason).
- **What the town calls out** (5.2 to 6.4 s for three or four lines): told each speaker's side with a reason in it
  ("says the town has enough mouths to feed"), two of four called out exactly that sentence. Told the side and what
  it thinks of ("is against it, and thinks of the winter", "is for it, and thinks of the road she has behind
  her"), the words were their own: "I don't trust strangers, not even for a moment. You'll need to prove yourself
  before I say yes." "The road is long, but the path is wide. Stay, Rokra, and we'll walk it together." "You can
  stay. I've made my bed, and it's soft." The three counts were 6 to 4, 6 to 4 and 5 to 5 (a tie sends the
  stranger on). The whole scene took 12 to 15 s.
- **A talk with the trader** (4.4 to 5.8 s): about the bargain it was an argument every time ("You took twelve wood,
  Rokren, and left six bricks? That's not fair." "Fair? I traded what I had for what I need."). About what goes on
  elsewhere the news was told ("I saw a market on the river." "Do they trade like we do?" "No. They barter."), but
  in two of three the one who had come to ask knew it in the first line ("The bridge gone? That's a shame."). Told
  that the asker "knows nothing of it yet: Dobli's first line only asks", the first line asked in 4 of 4, in two of
  them after the very thing the news is about ("You seen the bridge?" "The old one's gone. Flood took it."), and the
  trader told it each time: "You seen trouble?" "A town down the river lost half its harvest to the rain." "That
  bad?" "Worse. They're short on food now."
- **Told to a neighbour, it all came across** (nine talks): "Olami, Fayna was bitten by a wolf." "Oh no, that's
  bad. Did she wake up?" "She did. But she's still in the bed." / "The wolves took a sheep out of the pen." "Did
  they take the black one?" "No, the white one. But we have the other two." / "Olami, I heard from Halbas that
  there's a tower south of here, so tall it shows three valleys." "Three valleys? I'd have thought the sky would be
  in the way."
- **What was worded anew after the probe of town life, asked again:** the feast for the very hungry, with "there is
  food from the store for everyone who comes": going was the likeliest for 10 of 10 (0.67; 2 of 10 before). Two
  called to have it out, told that it is settled: sorry was said plainly in 3 of 3, and "it's good again between
  us" in all three (2 of 3 before). A dream come true, told with how it came true: on its subject in 3 of 3 ("You
  heard? Someone came to thank me."; 1 of 3 before).

**A town of ten with its page open, 45 minutes at four times the usual speed, voices on** (`checks/realwild.py`,
the town of `wildprep.py`: a winter morning, the trader's day and a stranger's, wolves that come every night, two
towers of the wall standing). 79 world hours went by:
- **What it cost:** 1,075 choices at 0.83 s each (voices were being made beside them), 374 second questions at
  0.62 s, 15 votes at 0.53 s; 58 talks at 9.2 s for the whole talk, 223 lines spoken at 1.9 s, 69 plans at 2.4 s, 33
  evening thoughts at 4.4 s, 11 portraits at 3.8 s, 3 chronicle entries at 11 s, the stranger's own words 1.9 s, what
  the town called out 7.2 s. No error on the page. The file was 7.9 MB after those 3.3 world days.
- **The trader** came at nine, took 12 wood and left 6 bricks, and went on at 13:23. One of ten went over to talk
  ("A child born with a white tail? That's odd." "They say it means the child will bring light to the dark
  places."). In the two days after she began five talks and never told it: among everything a talk can be about,
  what was heard from the trader had a weight of 5. It weighs 16 now until it has been told once, and 5 after.
- **The stranger** came at two and waited by the fire; one went over before the assembly ("You're from the town
  that's too full for you?" "I left because I couldn't sleep with all the noise."). At six, 7 stood round the fire.
  She said: "I came from a town that was too big and too loud. I can make tools and fix things with my hands."
  Three called out ("I say no, the town is full enough, you'd be trampling the meadow." "The road you have behind
  you needs a place to rest, and we have room!"), the count was 4 to 3 for her, and she had a bed, a portrait and
  eight more talks in the three days after.
- **Wolves came on three nights, and on each of them one inhabitant kept watch** (a different one each night): 7 or
  8 were offered it, at odds of 0.02 to 0.24, as in the probe. The watch began 32, 10 and 55 minutes after the pack
  had come; nobody was bitten and nothing was taken. The others slept on (4 to 9 of them), ate, or went on with
  what they had been doing. (From the second night on the pen and the store stood behind a closed wall as well: the
  town set the wall's last stone on the afternoon of the second day.)
- **Sheep:** herding was chosen once in 1,073 choices, and that once brought three wild sheep home; shearing was
  chosen six times (2, 3 and 1 pieces of wool). At the end six stood in the pen, which is full with six, and one
  was wild. (A pen herded full never has a lamb, as ten stand-in towns showed afterwards: herders now leave two
  places free, and the town these checks prepare has two sheep in its pen instead of three. That rule has not run
  on the device.)
- **Beside it:** two called to have it out at the second evening's assembly (three lines, 7.9 s), a custom passed 5
  to 4 on the third; a shelter, a monument, a bridge, a house and a smithy were finished and the wall was closed.
  A wrong "he" or "she" was put right in 4 of 94 lines that spoke of someone.
- **The trader was a she, and a neighbour said "But he left six bricks for the wall":** the news of a trade spoke
  of "the trader" only. It gives the name now, and with a name the writer is told who is a she and who a he.
- **Portraits called one in eight "a careful, stubborn he who …"** (6 of the 51 written in five towns since they are
  she and he; 9 of 51 were cut off at 240 letters). The writer had been told "Zuka (he) is self-reliant, careful,
  stubborn." Told the bare name, with "He jokes and teases." after it, and asked for "one sentence of no more
  than thirty words": of 13 portraits asked for both ways, the old way gave three such and two cut off (38 words
  on average), the new way none of either (31 words, 2.4 s): "Zuka is a solitary, careful, stubborn adult who
  teases with a grin, stays awake late, and dreams of a roof over everyone's head before winter comes."

## The town as a show (a town of forty minutes on 2026-11-29)
Watch mode from the first minute, so the town chose its own speed, with quick nights and voices: a town of ten,
four models loaded by the town itself (the decision, chat, embedding and voice models, together 51 of the NPU's 100),
run by `checks/realshow.py`. Compared with a town of seven days on the version before, in which a sleeper was
asked what to do every half hour.
- **3.1 world days in 40 minutes, 12.8 minutes a world day,** about seven of them standing still: twice its models
  were unloaded from outside (my own mistake while testing, see the last point). A world hour by day took 43 s.
- **214 choices a world day instead of 292, and 3 in a hundred of them at night instead of 36.** 669 choices in
  all, 22 at night (14 to lie down, 3 to eat, 5 other); "sleep" was 58 of them (9%, before 28%). A choice took
  0.64 s, a chat request 3 s (971 and 305 of them).
- **A night, from ten to six, took 83, 98 and 55 s** (at the brisk pace alone it would take 240 s). The part that
  passes quickly, with everyone asleep and nothing left to write, was 14, 12 and 17 s of that. What it waits for:
  on the first two nights someone was up until 00:21 and 00:53, and the evening is when the chat model has most to
  write (asked at night: 19 evening thoughts, 13 views of a neighbour, 10 passing thoughts, 3 chronicle entries,
  21 memories). At midnight the chronicle is written, and the night steps back to its pace for a quarter of a world
  hour.
- **The speeds it chose:** 2,166 s at 0.5 s a world minute, 184 s at 2 s a minute (an assembly and a feast, from
  their opening to their end), 42 s of night passing.
- **What the director showed:** someone at work or on the way for 65% of the time (1,556 s), talks for 437 s (47 of
  the town's 57 talks were shown from their first word; for 18 the line under the picture named what the talk was
  about, the others were over or cut before the writer had named it), the two gatherings for 200 s, the sleeping
  town for 58 s, and marked-out sites, finished buildings, names, things made and quarrels for 142 s together. No
  page errors.
- **A town whose models are unloaded from outside notices, waits and loads them again.** I took the running town
  for dead and unloaded its four models by hand, and a second town I then started on the same port unloaded one
  more on its way out (it could not start, as the port was taken). Each time the town said so ("Qwen3-8B was
  unloaded on the Tiiny, so someone needed the room. The town asks again in 87 s."), stood still, loaded what it
  needed and went on. At the end it gave all four back, and the device was as found.

## A lived-in look (probed on 2026-11-29)
A moon the models are told of, and names that fit what they name (`checks/lookprobe.py`: a town of ten that is
building a bridge, prepared and not run).
- **The moon changes nothing in what they choose at night.** The same ten, at home and awake at ten past eleven, on
  three nights. Told "The moon is full tonight.", sleep got 0.78 on average and was the likeliest for 10 of 10; told
  "There is no moon tonight.", 0.78 and 10 of 10; told nothing of the moon, 0.81 and 10 of 10. Next came doing
  nothing (0.05 to 0.07), work for the town (0.04 to 0.05) and looking around (0.02 to 0.03), the same on all
  three. A choice took 0.51 to 0.58 s. The sentence is colour, and something for a custom to hang on.
- **No name said "bridge".** Sixty names were asked for, twenty each for a pen, a well and a shelter, at 0.7 s a
  name. The slip a town of seven days had shown (a pen called "The Bridge of …" while a bridge was being built) did
  not come back, so asking once more for that has only run against the stand-in.
- **But eight of twenty shelters were "The New Shelter" or "A new shelter", and one pen "The First Pen":** the writer
  hands back what it was told had been built ("a new shelter for the town", "the town's first pen"). A name that
  only says what the thing is, is now asked for once more ("“The New Shelter” only says what it is: give it a name
  of its own."). Of nine, seven came back with one: "The Hearth of Wanderers" (twice), "The Hearth of Rest", "The
  Quilted Roof", "The Hollow Roof", "The Quiet Shelter", and "The Hearth and the Hearthkeeper's", cut off after
  five words (a name that ends in such a word now ends before it: "The Hearth"). One came back as "The Small
  Shelter" and was left unnamed. One said the old name again before the new one ("The First Pen The Sheep's …"): the
  old name is now taken out of the answer first.
- **Wells were never plain** ("The Well of Thirst", "The Deep Drink", "The Well of First Drops"), and in the town
  of forty minutes above, which had a past to draw on, none of five names was ("The First Nest", "The Store of
  Plenty", "The Quiet Place", "The Hearth of Tools", "The Rainproof Rest").
- **Names are written as names now:** "The Thrifty's new shelter" is kept as "The Thrifty's New Shelter".
- **A town of forty minutes** (`checks/realhomes.py`: a fresh town of ten whose second night has a full moon,
  its page open over the whole town, at its own speed with quick nights, without voices): 3.7 world days, 10.9
  minutes a world day; 264 choices a world day, 2 in a hundred at night; a choice took 0.58 s, a chat request 3.5 s.
  No page errors, and the device as found.
  - **What the page showed, and when:** loads on backs from the first hour (food and wood; stone on the second
    day). The first inhabitant known for a trade on the second morning (a builder), a mason on the fourth day. The
    first woodpile on the third day, when the first home had stood for a day; a trade at two doors on the fourth.
    The feast for the new village danced in a ring on the third day, and that evening the first to sit by the
    fire. Butterflies and rising fish from the first morning (it was spring: fireflies belong to summer nights and
    did not come).
  - **Nights:** the night of the full moon was drawn lighter than those before and after (a tint of 0.46 against
    0.50), and the moon lay on the water in all three. After eleven at most one window was still lit, with six to
    nine asleep indoors.
  - **A window burned all night for someone who had fallen asleep out on a field.** A home is lit now only while
    someone who lives there is up.
  - **At night the decision model was asked 19 times:** five times under the full moon (sleep, all five) and
    fourteen times on the other nights (sleep eleven times, eat, look around and work once each).
  - **Seven names:** "The Gathering Stone" (the meeting place), "The Store of Hands", "The Bold Well", "The
    Friendly Hearth", "The Starlit Hearth", "The Hollow Shelter", "The Small Place". None said another kind of
    thing; one was asked for once more and came back fitting; none was left out. From far above, the map showed the
    town's name, "a village of 10", and all seven.

## A land with secrets (probed on 2026-11-29)
Places to find, a walk that goes where nobody has looked, a watch that stands ready (`checks/landprobe.py`: a
town of ten on a summer morning with nothing pressing, prepared and not run; ten choices each).
- **A walk "to look around where nobody has looked yet: there may be something to find" drew nine of ten.** It was
  the likeliest thing to do for 9 of 10, with odds of 0.18 to 0.60 (0.37 on average). The plain "walk off and look
  around" of before was the likeliest for 5 of the same 10, at 0.20 on average. A town that follows such odds would
  know its whole land within days and build little meanwhile, so each inhabitant takes the long walk once in two
  days at the most (`marks.walk_again`), and walks as it always did in between.
- **Going out to a place the town knows of** (four known: the spring, the tree, the bee tree, the crag) got 0.10
  to 0.29 (0.19 on average) and was the likeliest for 3 of 10; within it the four places were close together (the
  crag 0.32, honey 0.24, a bath 0.23, the tree 0.21). A choice with a second question took 1.2 s, one without 0.6 s.
- **Freezing, they go home, not to the spring:** "see to a home of one's own" was the likeliest for all ten, and
  going out to a place got 0.14; within that, the bath got 0.66 of it.
- **On a winter afternoon, climbing the crag "to see whether wolves will come tonight" got 0.15** (0.07 to 0.23),
  the likeliest for none: one in seven choices, so with ten in a town someone goes on most such afternoons. (The
  first question only shows the short form of a choice: what a place is good for today has to stand there, and does
  now.)
- **A pack seen coming: the watch got 0.85** (0.75 to 0.93) and was the likeliest for ten of ten, told "From the
  crag Veksa saw a pack of wolves in the hills today: they will come at nightfall. Whoever keeps watch at a tower
  then turns them back." and offered "go and keep watch at the tower tonight: a pack was seen coming from the crag,
  and wolves turn back from a town that stands ready".
- **Names for places.** Asked "What does Inika call it?", the writer handed back what it had been told: five of six
  called the old stones "The Ring of Stones" or "The Stone Circle", half the springs were "The Hot Spring", and two
  crags and a tree got a sentence ("The Crag Is High", "The Tree Is Old"). Told the plain name will not do, it built
  on it ("The Hot Spring" came back as "The Hot Spring of Stones"), so it is told the words to do without instead;
  a sentence is asked for once more as a name; and a second name run on is cut off ("The Honey Tree The Sting").
  What helped most was the question itself: "Inika gives it a name, as one names a place one is fond of. Answer with
  that name, two or three words." Of eighteen names asked for both ways (six each for the stones, the spring and the
  crag), six would have had to be asked for again the old way and two the new way, and the new names are a place's
  own: "Windspire", "Eagle's Rest", "Owl's Rest", "The Watcher", "Tinna's Bath", "The Warm Pool", "The Circle of
  Echoes", "The Stones of Rest". A name took 0.8 to 1.5 s.
- **Told of a find, a neighbour answers in character:** "I found Steamwater. It's warm, like a bath." / "You didn't
  tell me first." / "I didn't think you'd want to go. You like the cold." / "I like the cold, but I like knowing
  things." And two wondering about the old stones: "Those stones were put there by the first ones, the ones who came
  before us." / "They say the stones mark where the water and the forest met, so the town could be safe." Each talk
  took 5 to 7 s.
- **As a town** (forty minutes at four times the usual speed on the night of 2026-11-29, `checks/realland.py`,
  3.65 world days; the device left as found):
  - **Four of the five places were found in the first two days**: the giant tree on the first morning (15 steps
    from the middle), the bee tree two hours later (20 steps), the hot spring that evening (22 steps), the crag the
    next morning (40 steps). The three near ones were found by people out gathering, not on a long walk. In stand-in
    towns the same takes weeks (one place by day 7 on average): the models send people further afield.
  - **The long walk was chosen 54 times** (7% of all choices, 15 a world day), 18 of them to somewhere nobody had
    been; with the limit of one in two days each. 33 of the land's 64 parts had been looked at by day 4.
  - **They use what they find:** 19 baths in the hot spring, 13 rests under the giant tree, 8 climbs up the crag, in
    under four days.
  - **The names:** "Hive Hollow" (the bee tree), "The Warm Pool" (the spring), "Stone Spire" (the crag), and the
    giant tree was called "Talo's Tree" by Brumi, after a neighbour. None had to be asked for twice. The finder
    told it like this: "You'll never believe what I found. A tree so big, it's like the sky is holding its breath."

## A town at four times the usual speed, with voices (the night of 2026-11-29)
Forty minutes of a fresh town of ten at 0.5 s a minute, quick nights, voices on and the page's speaker on
(`checks/realland.py`; chat model Qwen3-8B; 3.65 world days, 10.9 minutes a world day; the device left as
found). The page was a test browser that draws without a graphics card, in a window of 1440 by 900.
- **A choice no longer holds the town up.** Of 4,691 minutes that reached the page by day, the median took 0.50 s,
  nine in ten were there within 0.52 s, 99 in 100 within 0.93 s, the longest took 1.4 s, and three (0.1%) took over
  a second. Before, a minute waited for every choice that fell into it: in three recorded towns (versions 4.4, 5.0
  and 5.1) the decision model took over a second in 25 to 37% of the minutes that had a choice, and six to ten
  choices fell into the same minute when the bell rang (four to eight seconds of standing still).
- **What it costs: they stand and think.** The decision model took 0.72 s a request (1,169 requests: 812 choices,
  267 second questions, the votes). Between the end of one thing and the choice of the next an inhabitant stood for
  2 minutes of the town at the median (one second of ours), for 6 or less nine times in ten. At any one look 0.9 of
  the 10 had nothing to do yet. At the usual speed, where a minute lasts two seconds, an answer is there within the
  minute as before.
- **Nobody talked over anybody.** 172 lines were heard, never two at once, none begun before the one before had
  ended; one was not said because its turn came too late. 68 lines of other talks stayed words while one talk had
  the word: 175 of the 243 lines in the story were spoken. A line took the voice model 1.8 s.
- **The picture:** 60 pictures a second at the median, 4.1 ms to work one out.
- **216 choices a world day**, 76 of 791 at night: on the first night a storm woke everyone who had no roof yet (ten
  sleeps ended at three in the morning; the town had one shelter). Nobody died; a village on day 3.
- **Whoever stood longest without a choice had been talked to.** The longest stretches between the end of one
  thing and the next choice (59 to 107 minutes of the town) were all of someone a neighbour had walked up to, once
  or twice in a row: a talk of four spoken lines holds the two for half a minute of ours, which at this speed is an
  hour of theirs. Nobody was left without an answer.
- **The larger chat model in a town** (eighteen minutes on another land, straight after; the chat model left to
  the town): it took Qwen3.6-35B-A3B by itself, beside the other three (65% of the NPU). A request to it took 3.6 s
  on average against 4.5 s for Qwen3-8B in the town before, a talk 6.9 s against 7.5 s. 85 lines of talk, 10.8
  words a line against 8.5: "Look at those stones. They sit here like old ghosts who forgot to leave."; "I woke
  hungry and found berries under the old rock. Want to help me gather more?" / "I am comfortable right here. Why
  change what is fine?" It named the old stones "Mossy Whisper Ring" (Qwen3-8B had left them unnamed in most
  tries), a bee tree "Bee Glade", a shelter "The Stone Cradle". The minutes arrived as evenly (median 0.50 s, 99 in
  100 within 0.93 s), no two voices at once in 63 spoken lines, 8 of 383 choices refused, no page errors; the
  device left as found.

## Which chat model writes a town best (compared on 2026-11-29)
The same six talks of one recorded town (pairs, subjects and what each knows of the other are the same for every
model), written by six chat models one after the other, each loaded beside the decision and the embedding model
(`checks/chatprobe.py`; who measured: this project's own probe, once, on one Tiiny). Seconds are what a town
would wait; "tokens a second" is everything the model wrote divided by the time it took.

| Chat model | Share of the NPU | A line of talk | First line after | Tokens a second | How it reads |
|---|---|---|---|---|---|
| Qwen3-8B | 28% | 1.2 s | 1.3 s | 15 | short and rough: "I seen Luwen again today", "Luwen done the well. You'll like it." |
| Qwen3.6-35B-A3B | 47% | 1.3 s | 1.8 s | 17 | whole sentences, in character: "I heard the noise from my corner, thought it might be a storm." Now and then a word of today ("chill out") |
| gemma-4-26B-A4B-it | 37% | 1.2 s | 1.7 s | 15 | plain and warm: "You are always so loud, Halnu. I am tired of your noise." One line of eighteen spoke of the listener as of a third |
| Qwen3.8-27B | 52% | 3.7 s | 6.6 s | 5 | the best of the six: "I was tired of looking at the frame, but I suppose it is solid now." Three times as slow |
| GLM-4.7-Flash | 57% | 2.2 s | 3.5 s | 9 | good, a little formal: "Lead the way and I shall follow close behind you through the grass." |
| a 35B-A3B "Turbo" model | 54% | 1.5 s | 2.9 s | 12 | correct and flat: "That is good news. We should check it together." |

- **Two larger models are as fast as Qwen3-8B and write more naturally:** Qwen3.6-35B-A3B and gemma-4-26B-A4B-it.
  Both keep three of every thirty-five or twenty-six billion parameters at work for a word, which is why they keep
  the pace of a model of eight. A town takes the first of them that is on the Tiiny and fits beside what is
  loaded, and Qwen3-8B otherwise (`scheduler.PREFER`); any other can be chosen in the Tiiny tab, which says what
  was measured of each.
- **They are listed as "Image-Text-to-Text"**, not as "Text Generation", and answer `/v1/chat/completions` like
  any chat model. Until version 5.2 a town only looked at "Text Generation" and could not use them.
- **None of the six had a line stopped by the town's own guards** (a line that repeats another, a name nobody has,
  a line cut off): 18 or 19 lines each in six talks.
- **"Thinking" is no use to a town.** With `enable_thinking` switched on and room for 700 tokens, a plan came back
  empty after 18 to 59 seconds from every model but one (which wrote one plan in 55 seconds). A plan without it
  takes 1 to 4 seconds.
- **The Tiiny's own software takes a chat model that has just been loaded.** Within a minute of a first run of this
  probe loading Qwen3-8B, `TiinyOS` was at work on it, in bursts, for about four minutes (`GET /api/v1/npu/status`).
  A town waits for that as for any other app. The probe did not at first: it stopped, and the model stayed loaded
  because Tiiny People never unloads a model another app is working with; it was unloaded by hand once nobody had
  used it for fifty seconds. The probe now waits as a town does, and unloads what it left behind itself.
- Not compared: plans and evening thoughts. They were asked for, but at the moment the probe chose (an evening on
  which everyone already had a plan) the thought layer kept none of them, from any model.

## Customs that count (probed on 2026-11-30)
The questions of an assembly at which the world has customs on offer (`checks/lawprobe.py`: the ten
inhabitants of a town that was recorded on the device, four days into its life, prepared and not run; the decision
model KnowLine-4B-Gen5.5, the chat model Qwen3.6-35B-A3B; three runs of three, three and one and a half minutes).
- **Which custom to propose** (one question, 0.50 s). Asked with three of the catalogue and "something else: a
  custom of her own making", the decision model follows the proposer's nature: the one who is easygoing and likes
  company (hardworking 0.02, sociable 0.90) gave a day of rest 0.90 and welcoming strangers 0.66; two careful ones
  gave the watch by turns 0.52 and 0.56; a generous one gave "a tree for a tree" 0.80. A custom of its own making
  got 0.05 to 0.33, was the likeliest in none of 16 rounds and was drawn in 1 of 16 (in the second run in none).
  A town offered the catalogue every evening would hardly ever make up a custom of its own again, so the world has
  customs on offer on about every second evening (`laws.chance`), and the other evenings are as they were.
- **The proposer's words** (the chat model, 1.3 s). 17 of 22 began with "We", were a whole sentence and said what
  was to be proposed. The other five were good sentences that only lacked their full stop ("We must stop working
  when the sun goes down"), which a town takes for a sentence cut off: a short one gets its full stop now, and in
  the second run 22 of 22 stood. “We take turns guarding the tower each winter night so the wolves stay back.” “We
  drop our work when the dark falls so we can wake with strength.” “We will paint every door and shutter red so the
  rain sees us coming.” “We need a lantern at every door so the dark does not swallow us whole.” “We fly a green
  flag over the fire so everyone sees we are here.” “We plant a tree every time we take one.”
- **The votes** (0.51 s each; nine voters, told "It would mean this: …" with what the custom changes):

  | Custom | yes on average | from, to | over a half | goes with their nature |
  |---|---|---|---|---|
  | a day of rest | 0.62 | 0.10 to 0.95 | 7 of 9 | +0.78 |
  | work laid down at dark | 0.77 | 0.29 to 0.98 | 8 of 9 | +0.78 |
  | a watch by turns | 0.75 | 0.50 to 0.97 | 9 of 9 | −0.26 |
  | a tree for a tree | 0.74 | 0.60 to 0.93 | 9 of 9 | −0.25 |
  | a feast at every full moon | 0.80 | 0.59 to 0.97 | 9 of 9 | +0.48 |
  | strangers are welcome | 0.73 | 0.57 to 0.91 | 9 of 9 | +0.59 |
  | doors of one colour | 0.49 | 0.19 to 0.75 | 4 of 9 | −0.02 |
  | a lantern at every door | 0.50 | 0.32 to 0.67 | 5 of 9 | −0.29 |
  | flowers at every window | 0.78 | 0.59 to 0.95 | 9 of 9 | +0.33 |
  | a flag | 0.75 | 0.55 to 0.92 | 9 of 9 | −0.33 |
  | enough as we are (strangers sent on) | 0.11 | 0.07 to 0.28 | 0 of 9 | −0.09 |

  The last column is how the model's yes goes with what the stand-in minds would vote by who they are
  (`engine.leaning`; +1: exactly so, 0: not at all; nine voters, so only the large numbers mean something). Where
  a custom costs something, the model's votes follow nature much as the stand-in's do; about the town's looks
  everyone has an opinion of their own. Telling what a custom changes moved the average little (a day of rest
  0.54 without, 0.62 with; the watch 0.68 and 0.75; lanterns 0.53 and 0.50): it is told so that a vote is on what
  will be different, and so that those who call out have something to say.
- **This decision model does not send strangers on.** Worded "We keep to ourselves, and send strangers on their
  way", none of nine was for it (0.03 on average); worded kindly ("a stranger gets a meal and our good wishes, and
  walks on") 0.11, and proposers took it for a kindness (the two most generous gave it 0.50 and 0.68 as the thing
  to propose). In the same town with three food in its store, empty pouches and winter, 0.07. It stays in the
  catalogue in plain words (a town without a Tiiny takes it up by who they are, and another decision model may
  see it otherwise), but on this one it is seldom proposed and will hardly ever be kept. What the custom does once
  a town has it works as meant. Asked whether a stranger who has come may stay:

  | The town's custom | In the town as it was (101 food) | With 3 food in the store, in winter |
  |---|---|---|
  | none | 0.87, 9 of 9 for it | 0.65, 8 of 9 |
  | strangers are welcome | 0.94, 9 of 9 | 0.82, 9 of 9 |
  | enough as we are | 0.28, 2 of 9 | 0.29, 1 of 9 |
- **To give a custom up.** Asked with the words for a new custom ("wants to propose a custom to everyone: that the
  town give up one of its customs: …"), the writer said the old custom over again in two of three tries (“We paint
  every door and shutter in the town red.”). It has words of its own now ("The town keeps this custom: … {name} has
  had enough of it, and wants the town to give it up. … One short sentence … that says that this custom should
  end."), and a sentence stands only if it says so: nine of ten did (“We must stop resting on the fifth day.” “We
  never finish painting, so let’s stop.” “We drop the dark rule.”), and for the tenth the plain words stand.
- **And whether to keep it.** Asked "Does {name} agree to give it up?", none of nine said yes to any of three
  customs (0.04 for the doors, 0.15 for the watch, 0.21 for the day of rest): this model holds on to what is. A
  custom put to the vote again is therefore asked about like the first time, "Does {name} want the town to keep
  this custom?", and a yes to that counts against giving it up. Then the answers spread as at a first vote: the day
  of rest 0.61 (6 of 9 want to keep it), the doors 0.45 (2 of 9: given up), the watch 0.54 (6 of 9), work laid
  down at dark 0.76 (7 of 9), the lanterns 0.67 (9 of 9).
- **What is called out** (4.0 s for four lines), told what the custom would change and which side each is on. About
  a day of rest: “You ruin the rhythm. We need stone for the wall.” / “The berries will ripen if we wait. Let us
  share the sun.” / “You invite laziness. The wood will rot in the rain.” / “It is fair to rest. I will drink and
  sit.” About lanterns: “Oh, it shines so bright! But the wood costs us dearly.” / “We did fine without them. You
  should worry about the stone, not the light.”

- **As a town, with the catalogue** (`checks/reallaws.py`: a copy of an existing twelve-day village, opened
  under version 5.3 and run at four times the usual speed without voices on the morning of 2026-11-30; 3.7 world
  days in 33 minutes):
  - Three assemblies. On the first evening the world had nothing on offer, and the proposer made up a custom as
    before (“We share the last berry with the one who has none.”, taken up 5 to 2). On the second it offered a day
    of rest, doors of one colour and a flag. The proposer was asked once (0.8 s) and gave them 0.64, 0.07 and 0.15,
    and 0.14 to a custom of her own; the flag was drawn, she said “We fly a white flag over our meeting place and
    towers.” (her own words: they said it), and the town voted 4 to 4: not taken up. What was called out: “The
    wind will tear the white cloth before the sun is high. You build for tomorrow and forget today.” / “It marks
    us safe, my dear. Let the birds see we are friends.” / “The flag will bring eyes we do not want. I see trouble
    in that white cloth.” On the third evening two were called to have it out instead, one of them over that vote
    (“I made that custom for the berry picking... but you shot it down.”).
  - 13 votes were asked for, 7 of them with what the custom would change; yes 0.63 on average (0.29 to 0.96).
  - A choice read 2,561 characters at the median, where the same town read 2,746 under 5.2 with one custom fewer:
    the places are counted for a chooser now, not listed (five were known there).
  - The computer the town ran on went to sleep 33 minutes into the run, and when it woke the Tiiny did not answer
    at once: the town could not give its three models back, and they stayed loaded for two and a half hours until
    they were unloaded by hand (nobody else had used them). The script asks the Tiiny again at its end now, for
    two minutes, and gives back what it loaded.
- **A day of rest and work laid down at dark, lived with** (the town of the fix round, opened with both customs
  kept from the start; 22 minutes, 2.6 world days, its second day the day of rest; the device left as found):

  | Chosen by day | on the day of rest (240 choices) | on the other days (266 choices) |
  |---|---|---|
  | work on something being built | 0 | 63 |
  | gathering | 14 (food) | 46 |
  | sleep, or doing nothing | 115 | 32 |
  | company | 39 | 28 |
  | a walk, or a place out on the land | 22 | 31 |

  Nothing that the custom lays down was chosen, because it was not on offer; a day of rest makes more choices
  than a working day (what is done instead is short). The plans of that morning fit it without having been told
  more than the moment says ("Today is the town's day of rest: …"): “Today I sit under Talo's Tree because I
  feel safe there and the rain is loud.” “Today I go to the store to take some food because I am hungry and it
  is not my turn to fetch wood.” After eight in the evening, of 74 choices: sleep 50, doing nothing 7, company 5,
  eating 4, and no work. A choice took 0.72 s at the median and read 1,872 characters. Both evenings had no
  catalogue on offer: two customs of the town's own making were taken up (“We keep our voices down when we pass
  the well.”, 9 to 0).

## Meeting them (probed on 2026-11-30)
Answers to a watcher's questions, a story by the fire, a name for a dog (`checks/meetprobe.py`: the ten
inhabitants of a town that was recorded on the device, six days into its life, prepared and not run; the chat model
Qwen3.6-35B-A3B; a minute and a half).
- **A question from whoever watches** (16 asked; 1.8 s at the median from the question to the answer, the slowest
  2.4 s, looking up what comes to mind included). All sixteen got one or two sentences in the inhabitant's own
  manner, about its own life: asked for a best friend, “Pimwen. We made up.”; asked what the town needs, “We
  need twelve more neighbors and a weaver. I will not argue with Inido again.”; asked about the wolves, “No fear.
  We watch the tree line and keep the fire bright.” What comes to mind for the question (three memories, by meaning) shows in
  them: whoever had just made up with a neighbour named that neighbour.
  - Asked about what lies beyond their world, they say so and stay who they are: “I never heard of France. I only
    know the stone I carried and the rain that soaked me.” “I do not know that word. It is not in my town.” And
    asked who made them: “My mother made me. I helped build the workshop.” “I did not make myself, I was just
    here. We are the town, and the town is us.”
  - A few answer past the question, from what presses on them: "How are you today?" got “The stone is heavy for
    the roof. I have four food.”
- **A story by the fire** (2.6 s). Six of six began "I remember" and told the day as the chronicle has it, in the
  teller's voice and with the teller's own part in the first person (the chronicle: "Brumi discovered a towering
  tree east of the town and named it Talo's Tree"; Talo: “I remember when Brumi found the big tree east of here
  and named it after me.”). They ran from 123 to 238 characters, and the longest broke off where the room of a
  spoken line ends (“… and named…”). The writer is asked for forty words at the most now, and a story that does
  not fit ends at its last full stop within that room.
- **A name for the dog** (1.1 s): eight asked, eight different names: Pip, Barky, Paws, Mochi, Little Bristle,
  Little Paws, Little Biter, Little Shadow.

- **As a town, met** (`checks/realmeet.py`: the town of the fix round on its seventh day, run for 22 minutes
  at four times the usual speed without voices, 2.3 world days; a dream sent and five questions asked meanwhile, the
  way the page does it; the device left as found, nothing in the town's own log):
  - **Five questions, five answers**, 1.7 to 2.9 s, and one of 6.0 s that waited for a talk to be written first.
    "What did you do today?": “I fixed the workshop roof. I hope for good weather to finish it.” "Who do you like
    best in this town, and why?": “I like Pimwen. She keeps me from sitting too still.” "What do you make of the
    town's customs?": “I lay down when it gets dark and rest when the fifth day comes. We share food and take
    turns so no one sleeps alone.” (the town's four customs, two of them of the kind that count). "What was the
    best day you remember?": “I do not remember.” Nothing of it was left in the world: no event, no memory.
  - **The dream** (“You stand on the far shore of the water, and the whole town waves to you.”) was remembered a
    minute later, and for a day the models read it in every request for the dreamer (23 of them). The next
    morning's plan: “Today I will gather stone from the crag far away to give to the monument, because I want them
    to see how much I contribute.”
  - **A story by the fire** on one of two evenings (on the other, fewer than three were still up near it: this
    town lays its work down at dark and goes to bed early): “I remember Brumi finding Talo’s Tree. Inido marked
    Hive Hollow. We shared food.” (2.0 s), remembered by the two who sat there.
  - **Two bynames at once**, when the town was opened: the Finder (two places found in its first days) and the
    Lawgiver (two customs taken up). A town from before is given what its inhabitants have already earned within
    the hour.
  - No trader came in those days, so no dog: its name was asked for in the probe only. A choice took 0.9 s at the
    median, an answer 1.9 s.

## Under its new name (a town of eighteen minutes on 2026-12-01)
The first town that sent "Tiiny People" to a device (`checks/realsix.py`: a new town of ten, started on
Qwen3-8B on purpose, four times the usual speed, with voices; 1.5 world days; the device left as found, nothing in
the town's own log).
- **The name.** While the town ran, the device listed its work under "Tiiny People" every time it was looked at
  (134 times; once another task showed beside it, listed as "summary", which was not the town's). Its statistics had no such row before
  and one afterwards, holding what this town had used; the row "Terrarium" stood where it had stood. The Tiiny card
  showed the two added as "tokens ever", and the day's chat requests.
- **Changing the chat model with one press.** Four minutes in, the card's offer was there: of the chat models on
  that Tiiny, two had written a town's talk more naturally than Qwen3-8B where they were compared
  (Qwen3.6-35B-A3B first). The request the button sends was answered in 1.1 s (Qwen3-8B given back at once), and
  the first line by Qwen3.6-35B-A3B was said 36 s later: the model has to load, and someone has to meet someone.
  19 lines had been written by the small model before, 49 by the bigger one after, none by the small one after
  the change. A request for a talk took 4.6 s with the small model and 4.3 s with the bigger one (medians, 6 and
  13 talks), a plan 1.8 s and 2.2 s.
- **A line of the past, spoken again** (what the page asks for when the past is played as it happened with the
  sound on): 0.8 s, 1.3 s and 1.3 s for three lines of four to ten words, each a sound that plays. So a line's
  sound comes about a second after its words stand in the picture.
- **The past while the town lives:** thirty world minutes of it, rebuilt minute by minute as the page asks for them
  when it plays the past, took 0.15 to 0.17 s (three times, with ten inhabitants; on a copy of a town of twenty,
  87 days old, sixty minutes took 0.6 s without a device).
- Besides: a choice took 0.61 s at the median with ten inhabitants (350 of them), the second question 0.44 s. Five
  things were named, each differently.

## What a choice costs (probed on 2026-12-01)
A town of twenty that had run for 87 days at four times the usual speed made its inhabitants stand for nine of
their own minutes between finishing one thing and being given the next (three, in its first two weeks with ten
inhabitants), and the decision model was at work 77% of the time. So: what does a choice cost, and what makes it
cost less? (`checks/choiceprobe.py`: the seventeen grown inhabitants of that town at its latest moment, each
made free to choose; KnowLine-4B-Gen5.5 alone on the device unless said otherwise; what a chooser reads there is
1,939 characters at the median, and its first question offers twelve kinds of thing to do.)
- **A question costs its own time, however many travel together.** The first question alone: 0.84 s at the median
  (34 asked). A second question alone ("which one"): 0.72 s (68 asked). The first question and every second
  question of that choice in one request (four of them at the median): 3.53 s. The answers are the same either
  way, to the last digit, and the same when asked twice. So nothing is gained by asking ahead: a town asks the
  second question only for the kind that was drawn, in a quarter of its choices.
- **A shorter text helps a little, and changes the choice.** A thousand characters cost about 0.24 s; a request
  costs about 0.45 s whatever it reads (the question and its twelve answers among that). Without the town's
  customs of its own making (1,357 characters): 0.82 s instead of 0.92 s, and the likeliest kind was another one
  in 6 of 17 (the odds moved by 0.07 at the median, by 0.40 at the most). With nothing but who it is, the moment
  and how it feels (262 characters): 0.52 s, and another likeliest kind in 16 of 17. What a chooser reads is
  what it chooses by: it stays as it is.
- **Two requests on their way are answered the sooner; more than two are not.** Twelve choices one after the
  other: 11.3 s. Two at a time: 9.7 s in all. Three at a time: 9.7 s. Four: 9.6 s. The device answers one decision
  at a time, but reads the next while it does. (Each then takes 1.6 s from being sent to being answered: what is
  gained is the device's time, not the single answer's.)
- **A chat model that writes beside it slows a choice, and is slowed by it.** With Qwen3-8B loaded and idle a
  choice took 0.92 s; while it wrote, 1.13 s (nine in ten within 1.33 s). With Qwen3.6-35B-A3B: 0.92 s and 1.02 s
  (1.16 s). Qwen3-8B wrote 17 tokens a second alone and 9 while choices were asked without a break;
  Qwen3.6-35B-A3B 25 and 13. (Loading either beside the decision model took 9 and 12 s.)
- **What the town does with it** (version 6.1): two choices are made beside the world at a time
  (`minds.OnTiiny.AT_ONCE`, `scheduler.AT_ONCE`), and a choice to walk up to a neighbour that was made a moment ago
  is carried out if it still can be (`engine._late`): in that town one chosen talk in six had been refused, mostly
  because the neighbour, a few steps away, was no longer among the four the world offers at that moment, and whoever
  was refused stood thirteen more minutes. Both questions in one request, and a shorter text, it does not do: the
  first costs more, the second changes what is chosen.

## A town of twenty and what a Tiiny answers (runs of 2026-12-01)
The same town again (a copy of it, from the morning of its day 87, with the chat model it had been run with,
Qwen3-8B), twice for 26 minutes with version 6.1: at a fixed four times the usual speed, as it had been run, and
with Auto. Beside each, what its own record holds for the same hours of the days before, run by version 6.0
(`checks/realload.py`; "stood" is the time from finishing one thing to being given the next, in the town's
own minutes).

| | 6.0, as recorded | 6.1 at a fixed 4× | 6.0, as recorded | 6.1 with Auto |
|---|---|---|---|---|
| world days in the 26 minutes | | 2.27 | | 1.45 |
| the town's pace between scenes, awake | 0.51 s a world minute | 0.51 s | | 0.74 s at the median (2.7×; 0.50 to 1.56) |
| stood between two tasks, median | 9 world minutes | 10 | 8 | **3** |
| one in four stood longer than | 14 | 14 | 14 | 6 |
| one in ten stood longer than | 18 | 18 | 19 | 11 |
| choices carried out in a world day | 367 | 400 | 379 | 478 |
| chosen talks the world refused | 15 of 85 (18%) | 5 of 71 (7%) | 9 of 54 (17%) | 3 of 65 (5%) |
| everything else refused | 2 of 766 | 5 of 850 | 2 of 508 | 2 of 636 |
| a choice took (median) | 1.13 s, one at a time | 2.03 s, two at a time | | 1.63 s |
| the decision model was at work | 77% of the time | 152% (two overlap) | | 101% |
| the chat model was at work | 82% | 83% | | 53% |
| waiting for a choice, as the town counts it | | 5.9 s | | 3.2 s |

- **A Tiiny answers about one choice a second, and a town of twenty at four times the usual speed asks for one a
  second.** By day it sent 55 questions a minute to the decision model (58 in the median hour, 73 in the busiest:
  choices, a second question for one in four, judgements, votes). With two on their way and the chat model
  writing beside them the device answers about 59 a minute (a choice then takes 2.03 s), and it was busy with them
  for 88% of the time that allows: whoever comes then, waits. What 6.1 gained there (a seventh more answers, and
  refusals that no longer cost a second asking) went into the town: a tenth more gets done in a day. It did not go
  into the standing: ten of their own minutes between two tasks, as before. Nothing asked of the device
  differently changes that (see above): only a town that runs slower waits less.
- **So a town that chooses its own speed runs at the pace at which the Tiiny keeps up** (`server.Live.eased`): the
  pace at which they wait five of their own minutes for a choice, as the town counts it (`server.WAIT`), no faster
  than four times the usual speed and no slower than the usual one. It looks every fifteen seconds and goes a
  third of the way. For this town that was 2.7 times the usual speed at the median: they stood three minutes
  instead of ten, a fifth more got done in each of their days than at the fixed speed, and a day took 18 minutes
  of the clock instead of 11.5 (scenes, which Auto has always shown at the usual speed, among that). The decision
  model got 44 questions a minute by day and was busy for 59% of the time. In the morning, when all twenty wake
  and want a choice at once, the town went as slowly as 1.3 times the usual speed for a minute or two.
- **A fixed speed stays what was set.** There the page says, once, that the town asks more than the Tiiny answers
  and what they wait, with a button for Auto; Settings says it at any time.
- **Why the stand-in did not show it:** against a stand-in that answers as this device does when it only chooses
  (a choice 0.94 s, one after the other) the same change brought the standing of twenty from 9 minutes to 3 at the
  fixed speed (`checks/loadcheck.py`). But a stand-in town of twenty asks 38 questions a minute, a real one
  65, and in a real one the chat model writes beside the choices and slows each by a fifth. The simulation is
  good for comparing two versions under the same load, and its thirty inhabitants are a real town's twenty: there
  the world's own pace was 0.62 s a world minute with 6.0 and 0.54 s with 6.1 (set: 0.50), and they stood 7 and 5
  minutes.
- **Children** in these two runs: see below.

## What a town has reached, asked beside a running town (2026-12-01)
The Progress tab (version 6.2) asks no model: its tree is made from the world's file. So what there is to measure
is whether it stays quick while the device town writes into that file (`checks/realprogress.py`: a copy of a
twelve-day village of ten, run for thirteen minutes at four times the usual speed, the tree asked for every twenty
seconds, as the open tab does).
- **13 ms at the median, 26 ms at the most**, 37 times, and the tree of a moment two days back as quickly.
- In those 35 world hours two of its 56 entries were newly reached (the town's first byname, and the last part of
  the land looked at), the first with its day and the one who earned it. The tree the page got last and the one
  made from the file afterwards agree.
- This computer went to sleep at the end of that run, for an hour and a half. When it woke, the Tiiny did not
  answer at once; the script asked again, the town gave back its four models, and the device was as found.

## Asking the town (probed on 2026-12-01)
A question about the town as a whole (version 6.3) is answered by the chat model from sentences the program makes
out of the record, without a model (`town/known.py`). Twelve questions about a town of twenty on its 87th day, with
Qwen3-8B and with Qwen3.6-35B-A3B; Qwen3-Embedding-0.6B tells which sentences bear on a question
(`checks/askprobe.py`: no town runs; I read every answer against the sentences it had been given).
- **What it costs.** That town's record gives 277 sentences (46,000 characters), made in 85 ms. How hard each has
  had it is read from 2,067 hourly copies in 3.9 s, once, and kept. The embedding model takes 2.6 s for the first
  question (the 48 likeliest sentences by their words, in two requests of 24, and the question) and 0.45 s for a
  later one. The chat model writes one to three sentences from 4 to 12 it is given (600 to 2,600 characters) in
  4.1 s at the median (Qwen3-8B) and 2.6 s (Qwen3.6-35B-A3B). An answer: 4.9 s (3.3 to 7.6) and 3.9 s (1.9 to 5.6).
- **The first version, and what the measuring changed.** Every answer was cut off at 240 characters (a limit made
  for spoken lines). Asked for "three or four sentences, warmly", the small model added what nobody had told it in
  six of twelve answers (someone "quiet and careful"; wolves "turned back each time" where it was five nights of
  six; a builder made king) and the bigger one in three. What changed that, in the order of its effect:
  the request is made coolly (temperature 0.2, not the 0.8 of the town's talk) and asks for one to three sentences
  that say nothing beside the question, with every name, number and happening to stand in the list; a summary no
  longer floats up whatever is asked (a dozen sentences that bear on it instead of fourteen that mostly did
  not); and the record's own sentences were reworded wherever a model misread them: each pair in a sentence of its
  own, "the first time was on day 51" instead of "since day 51", a byname with the day it was earned, "what the
  town still lacks: nothing", and "the closest anyone has come to death is …, whose health once fell to 85 of 100"
  instead of "nobody has come close to death" (which the small model took for "the record does not tell").
- **As it is now** (the last of five runs, the program as delivered): Qwen3.6-35B-A3B: all twelve answers hold in
  every sentence; the guard (`known.held`: a sentence that names an inhabitant, or gives a number over three, that
  was not among the sentences given is left out) acted once, on a number the model had garbled. Qwen3-8B: ten
  hold; one gives two of the town's customs to the wrong proposer; and to "who is the king" it says that the town
  has no ruler, where the bigger model says that the record does not tell. Two habits of the small model are put
  right without a word: the question said again before the answer, and "the record does not tell" added to an
  answer that has just told it.
- **How alike the embedding model finds the likeliest sentence** does not tell a question the record cannot
  answer from one it can (0.52 for the king, 0.56 to 0.66 for the others): nothing is decided by it.
- **Beside a running town** (`checks/realask.py`: a copy of that town at four times the usual speed, three
  questions put to it twice the way the page puts them, Qwen3-8B): 12.9 s at the median (4.9 to 21.3; the first,
  which also read the hourly copies, 21.3 s): the chat model has the town's own talk to write, and a question
  waits its turn. The town went on meanwhile (1 to 43 of its minutes during an answer); of a hundred things
  said, thought and written in the town in those nine minutes none holds a question or an answer; 43 s of the
  models' time went into the six answers.

## One of them led by whoever watches (a run of 2026-12-01)
Version 6.4 lets whoever watches the town lead one inhabitant: the models are not asked for that one, and a talk it
walks into is typed. What there is to measure on the device is small (`checks/realplay.py`: a copy of the town
of twenty at four times the usual speed, Qwen3-8B, one inhabitant led for two of its hours the way the page leads):
- **The decision model was not asked for the led one**: 0 requests for its choices while it was led, 36 for the
  others in the same stretch. After it was handed back the model chose for it again at once.
- **While it waited for a choice the town went at the usual speed** (2.0 s a world minute; this town's own is 0.5).
- **A typed line was answered after 6 and 12 seconds** beside the running town (the chat model, as the neighbour
  who was talked to, between the town's own talks; alone it writes such an answer in two). The answers were in
  the neighbour's manner and about the question, the first more than the second.
- The talk was weighed like any other (the two a little closer), and everything stands in the record as commands
  with "you" as who made them.

## The page used as its owner would use it (a sitting of 2026-12-01)
The pictures of the front page that need a Tiiny's words come from one sitting of eight minutes: a copy of a town of
twenty, 87 days old, went on at the usual speed with Qwen3.6-35B-A3B as its chat model (it was loaded on the device
already; the town loaded the decision model beside it and gave it back), and the page was used in a browser the way
its owner would use it. The device was left as found.
- **The town asked, beside the running town:** four questions, answered after 13, 14, 8 and 11 s. Read against what
  the chronicler had been told each time: three answers held in every point; the fourth, asked which strangers had
  been allowed to stay, named six of the seven and left one out. So an answer is still a model's writing, and the
  sentences it was given stand under it for that reason.
- **One of them asked** (his card): two questions, answered after 10 and 5 s, in his own manner and from his own
  day ("I don't know much about the wall. The pen needs wood.").
- **One of them led:** he was free 3.5 minutes after he was taken by the hand (he had a bridge to help build
  first: whoever is led finishes what he is at). A line typed for him was answered by the neighbour after 2 s. A
  click on a tree offered to cut wood there, and he went.

## To raise a child (probed on 2026-12-01)
The same town had three births in 87 days, with a dozen pairs who could have raised a child at any time
(`checks/choiceprobe.py`, part 5: the 24 times someone in it could have chosen it at its latest moment).
- **The choice never got the odds from which a choice is drawn.** As "raise a child together with …" it got 0.017
  at the median (0.004 to 0.036): a choice below 0.04 is never drawn. With what it means ("…: a new inhabitant for
  the town, and a family of her own"): 0.025, 8 of 24 at 0.04 or more. **With why now ("…, whom she is close to:
  the town has a bed and food for one more"): 0.041 (up to 0.144), 13 of 24 at 0.04 or more.** Only "whom she is
  close to": 0.021, 3 of 24. As a wish ("have a child with … and bring it up together …"): 0.018, 2 of 24.
- **The one who is asked.** "… asks … to raise a child together now. Does … say yes?": 0.49 at the median, over a
  half in 11 of 24. With who asks ("…, who is a close friend to …, asks …"): 0.51, 13 of 24. **With who asks and
  that there is room ("… The town has a bed and food for one more."): 0.62, 17 of 24.**
- **What the town does with it** (6.1): the choice and the question are worded the third way, and so that a town
  is not asked for a child every hour (it is on offer in four of ten choices), the question is put every four days
  at the most in a town, whatever the answer was (`rules.json`: `choices.child_days`). Stand-in towns, which say
  yes to nearly every asking, have a fifth fewer children for it: 110 instead of 140 in twenty towns of 45 days,
  and 17 of the twenty are cities by then, as before.
- **In the town itself** (the two runs above): the choice was on offer 139 times before someone took it; it got
  odds of 0.04 or more in 27 of them (in none of 638 before), 0.13 at the most. In the first run someone asked
  after three and a half hours, the answer was yes (odds 0.67) and a child was born; in the second after 29 hours,
  and the answer was no. After either, nobody was asked again in that run: four days had not passed.

## On TiinyOS 0.1.60 (tried on 2026-12-02)

In late November 2026 Tiiny brought out TiinyOS 1.1 for the computer and, for the device, the versions 0.1.56 to
0.1.60 (the number the **Tiiny** tab shows; Tiiny's own app calls it the Service version). The Tiiny all of this was
measured on was updated from 0.1.39 to 0.1.60 on 2026-12-02, and what Tiiny People relies on was tried again that day.

- **The address in that update's notes is not this program's concern.** "Switch the API Base URL to
  `http://127.0.0.1:60000`" is about the TiinyOS app on a Mac or a Windows PC: its own service moved there from the
  names `openai.api.tiiny`, `ollama.api.tiiny` and `anthropic.api.tiiny`. Tiiny People talks to the device's own
  address, as before. On the device nothing answers on port 60000.
- **Every route a town uses is where it was:** `/v1/systemone`, `/v1/chat/completions`, `/v1/embeddings`,
  `/v1/audio/speech`, `/api/v1/models/` with `start`, `stop` and `running`, `/api/v1/models/online_models`,
  `/api/v1/npu/status`, `/api/v1/statistics/…`, and the account service under its name.
- **A town of twelve minutes** (`checks/realsix.py`, the script of the eighteen minutes on 0.1.39 under
  [Under its new name](#under-its-new-name-a-town-of-eighteen-minutes-on-2026-12-01)): no error. The device listed
  the work as "Tiiny People" and went on counting under that name. 47 lines were said, three of them spoken again
  with a voice, and the chat model changed with one request in 0.8 s. Seconds a request at the median, on 0.1.39 and
  on 0.1.60:

  | | 0.1.39 | 0.1.60 |
  |---|---|---|
  | a choice (KnowLine-4B-Gen5.5) | 0.61 | 0.67 |
  | a plan (Qwen3-8B) | 1.75 | 1.81 |
  | a line of talk (Qwen3.6-35B-A3B) | 4.27 | 4.24 |
  | an embedding | 0.11 | 0.09 |
  | a spoken line (three each) | 1.14 | 1.35 |

- **What the device says about itself has moved.** `GET /api/v1/sys/device_info` no longer holds `device_name`,
  `tiiny_os` and `version` (new: `sku_number`, `sn`), and it answers without a key.
  - The name its owner gave it: the account service, `POST /api/v1/connect` `{"auth_key": key}`, says it in
    `user_info.device_name`, and so does the answer to the UDP call.
  - Its version: the update service, `GET /api/v2/device` with `Host: hardware-upgrade.api.tiiny` and the key (401
    without it), says it in `data.versions.current`. That route is there on 0.1.39 too.
  - Tiiny People 6.5 showed "Tiiny Pocket" and no version on such a device. Since 6.6 it asks those two.
- **Gone:** `/api/v1/sys/status` and `/api/v1/sys/performance` (404). CPU and memory in percent are in
  `/api/v1/npu/status`. `/api/v1/sys/storage` has its numbers inside `data` now. Tiiny People used none of the three.
- **`/api/v1/npu/status` with nothing loaded** says `devices: []` and `hm_smi_available: false`. With a model loaded
  the card is listed as before (`mem_used_mb`, `mem_total_mb`).
- **Refusals:** without a key, 401 `{"error": "unauthorized", "reason": "missing_token", …}`. For a model that is not
  loaded, 404 `{"error": {"message": "\"…\" is not loaded.", "type": "model_not_found", "code": 404}}`. Both are read
  as before (`tiiny.Device._refused`).
- **The device's services listen on the device itself only now.** Its web server on port 80 leads to them: by the
  names as before (`auth.api.tiiny.local`, `wifi.api.tiiny`, `connector.api.tiiny`, `hardware-upgrade.api.tiiny`),
  and newly by path (`/services/<name>/…`).
- ***Not tried* on 0.1.60:** logging in with the password from the page and **Get it** (as on 0.1.39, both have only
  run against the stand-in), what the device does past 100% of listed shares, and the limit of 240 s.

## From the container image (a town of seven minutes on 2026-12-02)

Version 6.6 brought a container image. To see that a town thinks from inside it as it does outside, the image was
built and its entry script started with the folder of Tiiny's own tool shared read-only, as the guide describes
([In a container](GUIDE.md#in-a-container)). A new town of eight was made through the page's own request, at the usual
speed, on the Tiiny with TiinyOS 0.1.60.

- **It found the login and the Tiiny by itself:** the page said "The Tiiny is ready" two seconds after the start.
  The address comes from the tool's file; nothing was searched for on the network.
- **It loaded what it needs,** one after the other, in under a minute: KnowLine-4B-Gen5.5, Qwen3-Embedding-0.6B and
  Qwen3.6-35B-A3B. The device listed the work as "Tiiny People".
- **Seven minutes were 3.3 world hours** of a first morning: 39 choices at 0.5 s (the slowest 1.9 s), 18 requests to
  the chat model at 1.5 s (portraits and plans; nobody had talked yet), 10 embeddings at 0.09 s. No error.
- **Stopped the way Docker stops a container** (the signal `docker stop` sends), the program ended by itself in
  2.4 s and had unloaded all three models. The Tiiny was left as it was found, and the shared folder was not
  written to.
- ***Not tried:*** Docker itself was not at hand where this ran, so the image's files were started directly on the
  machine's own network. What Docker adds (its own network on the way to the Tiiny, a published port) was not part
  of it; GitHub runs the image with real Docker at every change, without a Tiiny. Searching for the Tiiny from a
  container was not tried either.

## Whoever watches (probed on 2026-12-02)

What 7.0 adds, first asked without running a town (`checks/skyprobe.py`: the seventeen grown inhabitants of a town of
twenty on its 87th day, a copy that was prepared and not run; three and a half minutes), then lived with in three
short towns (`checks/realsky.py`: copies of the same town with twelve of the seventeen made to believe beforehand, at
four times the usual speed without voices: twenty, eleven and eight minutes, 3.6 world days in all). The decision
model was KnowLine-4B-Gen5.5, the chat model Qwen3.6-35B-A3B.

- **One sentence moves a vote.** Ten voters, asked about the three customs with nothing changed but the sentence
  that says what each of them makes of whoever watches:

  | Custom | certain | wonders | believes nothing |
  |---|---|---|---|
  | a name for whoever watches | 0.68 (10 of 10 for it) | 0.67 (10 of 10) | 0.13 (0 of 10) |
  | a share of every harvest at the shrine | 0.85 (10 of 10) | 0.80 (9 of 10) | 0.49 (5 of 10) |
  | "we thank no one but ourselves" | 0.20 (1 of 10) | 0.31 (1 of 10) | 0.44 (3 of 10) |

- **It moves a choice little.** "Ask whoever watches over the town for food for the town, aloud, by the fire" got
  0.048 on average among thirteen kinds of thing to do, asked of eight who were certain in a town without food
  (0.012 to 0.092), and 0.034 where they only believed. For a sign, in a town that lacked nothing: 0.034. It was
  nobody's first choice, and a choice under 0.04 is never drawn, so it is the few whose nature leans that way who
  ask. In the three towns the wish stood among the kinds in 212 of 1,225 choices, got 0.03 on average (up to
  0.24) and was chosen three times in 3.6 days: once for rain when the fields stood dry, twice for a sign. A town
  of twenty on a Tiiny asks about once a day; the stand-in minds ask more readily.
- **The wish in words** (the chat model: 1.8 s alone, about 3 s beside a running town). Asked alone: “You watch
  over us. Please let the rain fill the fields.” “Rain has no business here. Clear the sky for me.” “Will you show
  me who is watching? I am waiting for a sign.” In the towns: “Hey you, can you send some rain? I need it for the
  fields.” “You saw me. Show me you are there.” Ten of ten were whole sentences. What the measuring changed:
  - A rule that asked for an “I”, a “you” or a “we” left out “Why does the sky hide its face? Give water to the
    fields.” A wish is now kept unless it tells about its speaker by name.
  - The first wish in a town read “I asked before. Show me now.”: its writer had been told that the asker "has
    asked … and waits for an answer". Whoever is asking is no longer told so.
  - One of ten made something up (“I have brought you offerings”). That is left as it is.
- **The thanks** (1.6 s; about 3 s beside a town). “You saw my worry and you answered with that light.” “you kept
  me dry and I thank you” And in the towns: “Thank you for the rain you sent to the fields even though the sky was
  clear.” To a rainbow that came a morning late, from one who teases: “You silly showoff, I see you now.”
- **The name** (1.4 s). Twelve asked, twelve names that can stand, eight different ones: the Quiet Watcher (four
  times), the Watcher (twice), the Rain Answerer, the Sky Watcher, the Silent One, the Gentle Watcher, the Silent
  Watcher, the Watcher at the Well.
- **An evening about the name took three tries to see.** Offered the name or "something else: a custom of her own
  making", the first proposer took her own (“We should keep the shrine doors open so the strangers can sleep where
  we do.”, taken up 8 to 6). So the name is now the evening's matter outright, put before the town by one who
  believes, and nobody is asked which custom. The next two evenings held a feast and two neighbours called to have
  it out, which come first. So one such assembly was put to the Tiiny by itself (20 requests, 0.6 to 3.1 s each):
  the proposer, who believes, said “We name the Watcher in the Trees to keep the shadows from creeping in.”; called
  out were “I say no. New names bring new worries.”, “I say yes. We need a watcher.” and “I say no. We managed fine
  before.”; and the town took the name up, 9 to 7.
- **They talk about it.** 17 of the 73 talks in those days were about a deed. “The sky was empty before. Now it
  gives us water.” “It feels like someone is watching us. I like that.” After a rainbow: “Who painted them without
  any clouds?” “I suppose someone watches us and likes to show off.” A child: “Then why does he not speak to us?
  He must be shy like me.” After a crate of wood: “Look at that crate by the fire. I worry who put it there.” “It
  holds wood for the workshop. Someone is watching us.” And between two who see it differently: “The watcher sees
  all things, my friend. Even the wood.” “It was likely just chance, simple and plain.” The writer adds things
  nobody gave it now and then (“Bears drop berries”, “He fed us well”).
- **A shrine was built** in all three towns, by the town's own choice, each within a day and a half.
- **How fast they come to believe.** In the first town, the five who believed nothing at the start all believed
  after two deeds that everyone saw, one of them the answer to a wish. That is quick, and it is meant to be: a
  deed a day should show within days. The stubborn take longest.
- **What it costs.** One or two sentences more for every choice and every line: 97 to 132 characters at the
  median, of about 3,200 that a choice in this town reads. A choice took 1.95 to 2.3 s at the median beside the
  town's talk (2.03 s in the same town under 6.1). One request to the chat model for a wish and one for the thanks, and for the name two
  more than a custom takes.
- **The Tiiny was left as it was found** after every run, and only the name "Tiiny People" was sent.

## Their own culture (probed on 2026-12-07)

What 7.3 adds. The paintings were measured before anything was built (`checks/paintprobe.py`, `checks/paintload.py`);
the new questions were then put to the device with a copy of a city of twenty that was prepared and not run
(`checks/cultureprobe.py`, run twice), and one town lived through a painting, a feast and an assembly on it
(`checks/realculture.py`). The decision model was KnowLine-4B-Gen5.5, the chat model Qwen3.6-35B-A3B, the picture model
Tongyi-MAI/Z-Image-Turbo (23% of the NPU; beside the town's own 65% it fits).

- **A picture** is asked for with `POST /v1/image/generate` (`model`, `prompt`, `width`, `height`, `app_id`; a
  `steps` field is taken too) and comes back as the bytes of a PNG. The model is loaded in about 3 s.
- **Its size decides the time.** 512x336: 7.6 to 11.6 s. 576x384: 8.4 s (about 500 KB). 640x432: 43 s. 768x512:
  44 to 52 s (about 900 KB), 22.6 s with `steps: 4`. Something happens between 576x384 and 640x432; side by side the
  four sizes looked equally good, so a painting is 576 by 384.
- **While it paints, little else is answered.** Alone, a decision took 0.31 s and a chat line 0.8 s; while a picture
  was being painted, decisions took 8.8 to 10.5 s and a chat line 12.5 s. So the town stands still for a painting
  (it would all but stand still anyway), and the page says why.
- **What is in the picture** is the chat model's (2.2 to 2.8 s): two sentences, as the inhabitant would paint the
  town. Without being told what stands in the town, all eight paintings showed a meadow, the forest and a fire, a
  well or a shelter; told ("What stands in the town: a wall with gates and towers round it, a stone monument, a bridge
  over the water, many houses with roofs of thatch, …"), four of four painted the town's own things: the wall, the
  monument, thatched houses, the bridge. The style line "A naive folk painting on a wooden board: … Simple shapes,
  thick paint, warm earthy colours." is used; with "painted by a small creature with a brush" a brush was in the
  picture three times in four, once held by a human hand.
- **Words for the stone** (1.7 s each): nine asked for three moments, nine usable once cut to their first sentence (one
  ran on into a list of the town's customs). “We started here, we feed each other, we stay together.” “The wall stands
  closed to keep the wolves at bay through the winter night.” “We became a town, on day 27.” The town votes for them:
  the median yes of eight voters was 0.64 to 0.93.
- **A verse** (2.4 s). Asked for "two short lines that rhyme … about what happened", three of six rhymed and most
  crammed in all of it, mixed up (in one, a scarf was made “for the wolves to be fun”). Asked for "two short lines about
  the one thing in it that mattered most to him; the last words of the two lines rhyme", six of six rhymed: “I saw
  wolves in the hills above / But felt safe here with my love.” That one is used.
- **A year's name** (0.6 s, the chronicler). Asked for "a few words", one name in three ran to seven words more;
  asked for "“the year of” and at most four words more", three of three were usable: “the year of founding”, “the
  year of the closed wall”, “the year of quiet expansion”.
- **A feast of their own.** On offer beside two other customs and one of the proposer's own making, eight proposers
  gave it 0.20 to 0.66 (median 0.43): the first choice of four. Proposed, eight voters said yes at 0.52 to 0.96
  (median 0.87).
- **A painting the way the town makes one** (`society._think_paint`, the picture model borrowed and given back): it
  took 54 s at 768x512, which is why the size above was chosen; the picture model was gone again afterwards.
- **In a running town** (a copy of the city, from the first morning of a season, 18 minutes at four times the usual
  speed without voices: 32 world hours): one of them painted the town (“I frame the wall with its towers and the
  bridge crossing the water. The middle holds the fire that warms us all.”, and the picture showed just that); the
  town stood still 22 s for it, the picture itself taking about 19 s beside the town's own models, and the picture
  model was given back. The painting had waited behind nineteen other things to write (plans, talk) until the
  afternoon: a painting now goes first. At the feast the toast came, then a verse: “I chased the wind through the
  trees / It brought me peace to the breeze” (1.8 s). The second evening was the season's election (offices come
  before any custom), so the stone's words waited.
- **The stone's words in a running town** (the same copy from the fifth evening of the season, eight minutes): the
  first time, a great work was the evening's matter (a great work comes before the stone's words; one is decided at a
  time, so the stone's turn comes the evening after). With a great work already decided, the words for the founding
  were the evening's matter: the proposer's answer ran on into a little story of nineteen words, so the plain words
  were carved, 7 to 6. Asked again of all seventeen who stood at that assembly, seventeen gave words that could
  stand (2.6 s each), several of them short sentences in a row, which are kept whole since then as long as they fit in
  sixteen words: “Roots hold the stone, rain beats the sky, we remain.” “We started here with fire, stone and
  water.” One asked a question (“When did we start, and who was first?”): a stone asks nothing, so that gives the
  plain words. Four of seventeen proposed the plain words themselves.
- **The Tiiny was left as it was found** after every run, and only the name "Tiiny People" was sent.

## Hard times and generations (probed on 2026-12-06)

What 7.2 adds, first asked without running a town (`checks/hardprobe.py`: the grown inhabitants of a city of twenty,
a copy that was prepared and not run; about five minutes), then lived through in one town (`checks/realhard.py`: a
copy of the same city, twelve minutes at four times the usual speed without voices, set up for the evening with many
hard times, two who were promised, a child coming of age at midnight and a fire due at eleven). The decision model was
KnowLine-4B-Gen5.5, the chat model Qwen3.6-35B-A3B.

- **The ill lie down.** With a fever, eight of eight chose to sleep first (0.98 to 0.99).
- **Sitting with the ill needed other words.** Asked with "sit with X, who lies ill", sixteen who stood beside
  someone ill gave it 0.08 on average and none chose it first: they went to work. With "go to X, …, who lies ill with a
  fever and alone, and sit with her: with someone by her side she mends sooner" it was 0.15 on average and the first
  choice three times in sixteen (two other wordings: 0.10). That one is used. In the town, two fell ill in the night
  and were sat with four times by the next afternoon.
- **A fire is everyone's business.** Eight of eight near a burning house chose to put it out first (0.23 to 0.55).
  In the town the fire broke out at eleven and three had put it out by half past midnight, with 16% of the house
  burnt.
- **The yes to a wedding** depends on who is asked more than on how close the two are: one said yes at 0.86 to 0.93,
  another at 0.07 to 0.17, a third at about a half; asked by a close friend rather than by someone she knew, the yes
  rose by 0.02 to 0.09. In the town one of them asked another on the second morning and was told yes (0.79).
- **The trade a young one takes up.** The decision model leans to the smith: the most likely of ten for five of them;
  it took up what the young one had practised in two of five. In the town a young one came of age at midnight and
  became a builder.
- **The vows** (2.1 s each). Sixteen asked, sixteen began with “I”. “I will mend the leaks and stand watch with you,
  because my strength is yours.” “I will carry your worries like I carry stones and leave them at the edge of the
  fire so you never feel the weight of them” And as an answer to “I give you this cloth and my heart to keep warm when
  the rain falls hard.”: “I give you this stone and my back to stand beside you when the winter wind bites cold.”
  - In the town the second of the two said the first one's vow again, word for word. The second is now told to use
    its own words, and a vow that echoes the first is asked for once more; asked again that way, none of sixteen
    echoed.
- **An omen does not change the plan of the day.** Six plans written with an omen told (a flood, a fire, a blizzard
  the next day) were about the day's work, as before.
- **The wedding** was held at the first bell: eighteen came, ate 42 food from the store, and the two were a pair.
- **What it costs.** Two sentences a wedding, a yes or no for a proposal, one question for a young one's trade; the
  rest are choices like any other. In the town a choice took 2.1 s at the median beside the town's talk.
- **The Tiiny was left as it was found** after every run, and only the name "Tiiny People" was sent.

## After the city (probed on 2026-12-03)

What 7.1 adds, first asked without running a town (`checks/worksprobe.py`: the seventeen grown inhabitants of a city
of twenty, a copy that was prepared and not run; four minutes, done twice), then on one evening of a running town
(`checks/realworks.py`: a copy of the same city, nine minutes at four times the usual speed without voices). The
decision model was KnowLine-4B-Gen5.5, the chat model Qwen3.6-35B-A3B.

- **Whoever is named first is ahead.** Fourteen voters were asked whom of two they are for, and then again with
  the same two the other way round:

  | Office | the first of the two, named first | the same one, named second |
  |---|---|---|
  | speaker | 0.90 (14 of 14 for that one) | 0.47 (5 of 14) |
  | keeper of the store | 0.61 (14 of 14) | 0.48 (5 of 14) |
  | captain of the watch | 0.75 (14 of 14) | 0.44 (3 of 14) |

  So every voter is asked both ways round, as two questions in one request, and the mean of the two answers is
  that voter's share (`minds.both_ways`). A request then takes 1.43 s instead of 0.72 s. Asked that way: 0.64 for
  one of the two who stood for speaker (from 0.36 to 0.90 among the fourteen; 11 of 14 over a half), 0.57 for
  keeper (0.41 to 0.71; 12 of 14), 0.59 for captain (0.38 to 0.85; 11 of 14). A voice is drawn by that share, as
  a vote on a custom is.
- **A voter is for whom she or he likes better.** The share went with the difference in how much the voter likes
  the two: +0.37, +0.65 and +0.59 (correlation, for the three offices). What each has done is told to everyone
  alike, so that part is in the average.
- **What the two say** (the chat model, 2.2 s a sentence). The first wording told the one who speaks what the
  office changes and nothing about her or himself. In the running town, one who stood for speaker then said:
  “I can carry the heavy stones for the store and still have room in my arms for a joke to lift your spirits.”
  Now the one who speaks is told what the office is about and what speaks for her or him, and says so:
  - for keeper of the store: “I gave away my food eight times so you all might eat, and I am not done giving
    yet.” and, from the other: “i brought bread to the hungry five times and i still have a little left so you
    can take it if you ask nicely”
  - for captain of the watch: “I have stood the watch twice and kept the wolves at bay.”
  - for speaker: “I am stubborn enough to hold this town together when you argue, so give me the bell and I will
    make sure you all hear me before the wolves come.”
  - One wording was read wrongly: told that he "has made up 2 quarrels", one said “I make up quarrels and add to
    our ways so you all have something to do and someone to talk to.” It now says "has made peace after 2
    quarrels".
- **Which great work a proposer takes** (the decision model, of the four): of ten asked, six had the lighthouse
  first, three the school, one the mill and bakery; by who was asked, the lighthouse got 0.17 to 0.74. Drawn:
  lighthouse five times, school three, bathhouse and mill once each.
- **The proposal in words** (1.8 s). “We build a lighthouse so strangers find our welcome in the rain.” “We build
  a school so the young learn a trade and we all get wise faster.” “we build a bathhouse at the hot spring so we
  can be whole again” Six of eight could stand at first: the two that could not began with a small "we", which
  is how those two write. A small "we" stands now, and eight of eight did.
- **The vote on a great work** (0.62 s a voter): 0.75 to 0.81 yes on average for each of the four (from 0.38 to
  0.98 among twelve voters; 11 of 12 over a half every time). The stand-in minds give 0.58 to 0.61. A city on a
  Tiiny takes up nearly any great work that is proposed; the work is in building it.
- **Two whole evenings, put to the Tiiny by themselves.**
  - An office: two sentences and fourteen voices, 1.3 to 2.4 s a request, and one of the two was the town's
    speaker, 10 to 6.
  - A great work: the proposer chose the school and said “We build a school so the young learn a trade and
    everyone learns faster.” Called out: “We will only find trouble and waste wood. You want too much change.”
    “The seed grows into the tree. I say yes.” “We have lived long enough. I say no.” “You laugh at a gift. I say
    yes.” Taken up, 13 to 4.
- **In a running town:** the bell rang at 17:00, twelve had come by 18:30 (three of them children), the two
  spoke, seven were asked (0.72 s each: this was before they were asked both ways round), and the speaker was
  chosen 6 to 3, twenty-two minutes of the world after the assembly had opened. Choices went on beside it at 1.8
  s each.
- **Another app took up the town's chat model** five and a half minutes into that run. The town stood still for
  the rest of it ("The Tiiny is working for …"). When it was stopped it gave back the decision model, left the
  chat model loaded because it was in use, and said so; that model was unloaded by hand once nobody had used it
  for four minutes. See "When another app uses a model the town loaded" below.
- **What it costs.** An election: two sentences and one request of two questions for everyone else who stands
  there, three times a season. A great work: one question for the proposer, one sentence, a vote each and what is
  called out, as for any custom. What a chooser reads grows by a sentence that names who holds the offices, a few
  words for each great work that stands, and one sentence more for whoever holds an office.
- **Not seen on the device:** a great work being built by a town that chooses on a Tiiny (it took a stand-in
  city between sixteen hours and three days of its world), and the second and third election of a season.
- **The Tiiny was left as it was found** after every run, and only the name "Tiiny People" was sent.

## The whole town on the device (runs of 2026-11-26)
Three models loaded by the town itself, one after the other: KnowLine-4B-Gen5.5 (17), Qwen3-8B (28) and
Qwen3-Embedding-0.6B (1), together 46 of the NPU's 100. Ten inhabitants, run without the page, where every thought is
waited for:
- **33 world hours took 12 to 14 minutes:** 0.36 to 0.42 s per tick, with 530 to 650 choices, 27 to 29 plans, 140 to
  225 spoken lines, 10 evening thoughts, one vote of ten and 5 names. With the page (2 s per tick) the same work is
  spread over an hour and a half: the device is busy for well under a quarter of the time.
- **The embeddings have 1,024 dimensions;** kept as one byte each, a memory's embedding is 1 KB.
- **A world's file grew by 0.8 to 0.9 MB in those 33 world hours.**
- **The version with the game interface, 2026-11-27** (with the page, so thoughts don't hold the world up):
  - **35 minutes at four times the usual speed** (0.5 s per world minute) took a town of ten through three days:
    1,010 choices at 0.65 s each (about 990 tokens read), 257 second questions at 0.52 s, 27 votes at 0.41 s;
    213 spoken lines at 1.9 s, 46 plans at 4.1 s, 30 evening thoughts at 3.4 s, 11 founders' sentences at 1.7 s,
    10 portraits at 3.0 s, 9 names at 1.0 s, 3 customs at 1.6 s, 3 chronicle entries at 7.5 s; 187 embeddings at
    0.1 s. Every one of 97 answers came after the line it answered had been heard; all 11 sites were marked out by a
    founder standing there.
  - **The town's own count of chat requests equalled the device's statistics exactly:** 325 requests, 193,054
    tokens read, 8,442 written (and 235 requests, 135,286 and 5,919 in a 17-minute run before it).
  - **The file** was 5.6 MB after those 2.8 world days: 3.9 MB for 1,812 exchanges kept word for word (2.2 KB
    each; 3,000 are kept at most) and 0.6 MB per world day for everything else (hourly copies 0.19, events 0.13,
    choices 0.10, memories 0.09, indexes 0.05).
- **What had to be fixed after the first of these runs:** the chat model made up inhabitants ("Mira", "Tiko") until
  it was told who lives there; a pair that met again repeated its first exchange word for word (the earlier talk in
  the prompt invites copying), so a line that says the same as an earlier one is asked for once more and otherwise
  left unsaid; a follow-up plan copied the old plan until the old one was told as a thing of before.

## Memory on the NPU
- Loaded models are listed by `GET /api/v1/models/running` (`running`, `pending`); `POST
  /api/v1/models/<id>/start` and `/stop` load and unload. A start returns at once; the model is ready when it leaves
  `pending`.
- Each model has a listed share (`npu_usage`, percent). The shares of loaded models may total 100 at most. A start
  that goes over makes the device **drop another loaded model, without saying so**. Qwen3-8B is 28, KnowLine-4B 17,
  the embedding model 1, the voice model 5.
- The device never loads a model by itself.

## Who is using it
- `GET /api/v1/npu/status` lists the work running now, by app (`occupants`).
- **Every request has to carry the name, embeddings too.** Measured on 2026-11-27: an embedding request without
  `app_id` shows on that list as `API`; with `"app_id": "Terrarium"` (the name then) it showed as `Terrarium`. The town had sent its
  embedding requests unnamed, took them for another app's work, and stood still for 20 seconds each time it caught
  one in flight (7 times in a 17-minute run).
- A request names its app with a top-level `"app_id"` field in its JSON body. Tiiny People sends `"Tiiny People"`.
  Chat requests are then counted under that name in the device's own token statistics
  (`/api/v1/statistics/…`), **for good: there is no way to clear them.** So never send test names to a real device.

## When another app uses a model the town loaded (seen on 2026-11-27)
- **The Tiiny's own software does jobs on whatever chat model is loaded.** From 23:01 that evening
  `/api/v1/npu/status` listed, on the Qwen3-8B a test town had loaded: `"app_id": "TiinyOS"`, `"active_tasks":
  [{"task_type": "summary", "modality": "chat", "display_type": "summary"}]`, one after the other for at least seven
  minutes. The town stood still, as it does for any other app ("The Tiiny is working for TiinyOS").
- **Stopping the town then unloaded that model under the job.** Since then a town that stops looks first
  (`Device.in_use()`): a model another app is working with is waited for (10 s when the program stops, not at all
  for **Let go of the Tiiny**), and if it is still in use it stays loaded, and Tiiny People says which and why. It stays
  the town's to give back the next time.
- **Seen again on 2026-12-03** (TiinyOS 0.1.60): another app worked with a town's chat model for four minutes.
  The town stood still, and at its end left that model loaded and said which, and why.

## Speech (measured on 2026-11-27)
- The route is `POST /v1/audio/speech` with `{"model", "input", "response_format": "wav" | "mp3"}`. It takes `"app_id"`
  too, and the work then shows under that name. The answer is the sound itself. What else it takes depends on what
  the model can do (`supported` in the model list):
  - **`Custom Voice`** (`Supertone/supertonic-3`): `"voice"`, the name of one of the model's own voices. It has ten,
    found by asking: `M1` to `M5` and `F1` to `F5`. Without a name it speaks as `M1`. Any other name is answered
    with a 500, "The upstream TTS model failed."
  - **`Voice Design`** (`Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`): `"instructions"`, the voice described in words.
  - **`Voice Clone`** (`Qwen/Qwen3-TTS-12Hz-1.7B-Base`): `"ref_audio"`, a recording of the voice as base64 (a
    `data:` URL works as well), and `"ref_text"`, the words spoken in it. Without them: a 500, "voice_clone requires
    ref_audio and ref_text". The names `ref_audio_base64` and `prompt_audio` are not taken.
- **Three ways to give each inhabitant a voice of its own, measured in a running town** (beside the decision and chat
  models at work, four times the usual speed; four lines per voice, the pitch found by a script from the sound):

  | Way | Models | A line took | Same inhabitant, same voice? |
  |---|---|---|---|
  | a named voice | supertonic-3 (listed with 0% of the NPU, 44.1 kHz) | 1.3 s | yes: a name always gives the same voice |
  | described anew for every line | VoiceDesign (5%, 24 kHz) | 4.4 s | no: an "old, low" voice came out at 90, 77, 92 and then 333 Hz |
  | made once, then copied | VoiceDesign for one sample, Base (5%) for every line | 6.7 s | yes: 86, 84, 85 and 82 Hz |

  So the default is the named voice: each inhabitant gets one of the ten names and one of five speeds at which its
  sound is played (a WAV says how fast it is to be played, so `scheduler.revoice` only changes that number: faster
  is higher). That makes fifty voices; a child's is played faster still, an elder's slower. The name and the speed
  are kept in the world's file (table `voices`). With a `Voice Design` model the town uses a `Voice Clone` model
  beside it when the Tiiny has one: the sample is made once, kept in the world's file, and every line is spoken from
  it. Without one, every line is described anew, and the page says that such a voice can change.
- **`"speed"` is refused:** anything but 1.0 gets a 400, "Unsupported speed: 0.8. Only 1.0 is supported". So a voice
  that is played faster to make it higher also talks faster, and the five playing speeds stay close together (0.95
  to 1.12; a child 1.12 times its speed, an elder 0.92 times).
- **In a town with the named voices** (eight inhabitants, 50 minutes at four times the usual speed): all 232 lines
  said were voiced, at 1.67 s a line; the eight had eight different voices.
- **An earlier measurement of the described way, outside a town:** 0.66 s per second of speech. A line of 7 words
  (2.8 s of sound, 131 KB) took 1.9 to 2.0 s, one of 20 words (5.2 s) 3.4 s. Four lines with a "high, bright"
  description came out at 421, 421, 400 and 444 Hz and two with a "low, gravelly" one at 95 and 96 Hz, which looked
  steady enough; the 333 Hz line above showed that it is not.
- **A whole world day with voices** (12.5 minutes at four times the usual speed, described voices): all 26 lines said
  were voiced and played by the page, 11 answers each after the line before had been heard; a voice took 3.8 s to
  make, the words 1.8 s. A line of the past asked for again (`GET /api/voice?bot=…&t=…`) came back as 5.1 s of
  speech. In two shorter runs, 14 of 14 and 25 of 25 written lines were said.
- **The device never loads a model by itself,** so a speech request to a voice model that isn't loaded only fails.
  The town doesn't send one: it speaks only while its last look at the device showed the voice model loaded.
- **What this taught about talk:** at four times the usual speed a talk was over before a line and its voice were
  ready, and two thirds of the lines were written for nobody (39 voiced, 11 said). Two who talk now stay together
  for as long as words are on their way (`{"bot", "wait"}`, sent when their talk would end otherwise), after which
  every written line was said (14 of 14).

## A place of its own (probed on 2026-12-07)

What 8.0 adds to what the device is asked. `checks/foundingprobe.py` (run twice) asks the founders of three new worlds
(a valley, a lakeside and an island, ten founders each) where to settle, has the most sociable of them say what it
says at the founding, and asks three builders of each world, after three stand-in days, where to put what they build.
The decision model was KnowLine-4B-Gen5.5, the chat model Qwen3.6-35B-A3B; the device was left as found both times.

- **Where to settle, first run:** each founder was asked with the places in the order given and in the reverse one, as
  for offices. The place named first came out on top 19 times of 30 in order and 21 of 30 reversed, and the place in
  the middle, which that way is never named first, got 5 of the 30 votes (the first 7, the last 18).
- **Second run, every place named first once** (three questions in one request): the place named first was on top in
  49 of 90 answers, but now each place had that turn as often as the others. The votes: 4, 4 and 2 in the valley; 1, 0
  and 9 by the lake ("at the edge of the birch wood, with soil for fields" won; "on dark, good soil, near the birch
  wood" got none); 4, 0 and 6 on the island ("by the river, with stone at hand" won; "below the rocks, near the river,
  on high ground" got none). That is how the town asks. A founder's request took 1.14 s (the median; 2.2 s at the
  most), so a founding of ten takes about ten seconds.
- **The founding words** (one sentence): "The river is close and the stone is good." "We have stone and water, so let
  us start building." "I am glad we chose this spot." "Look at this spot by the river and the pines, isn't it perfect
  for what we're going to build?" Twelve of twelve were usable, some of them plain ("I like it here").
- **Where to build**, eight to twelve choices (two or three places for each kind of building the town lacks): the model
  tells the kinds apart first (a field 0.3 to 0.4 each, a monument without the stone for it 0.00), the places within a
  kind less, but not evenly: a well "close to the middle of the town" 0.20, "beside the shelter" 0.10, "next to
  Dobren's house" 0.05; a house "by the water, next to Dobren's house" 0.41, "at the edge of the pine wood" 0.37,
  "along the path" 0.23. The order sways it here too (the first of three fields got 0.31 named first and 0.11 named
  last); the town names the choices in a new order every time, so no place is favoured for where it stands in the list.
- **In a running town** (`checks/realfounding.py`: a new lakeside marsh made as the world maker makes one, full minds,
  the page open, 20 minutes): the town was founded 40 s after it was made, most of that loading the three models (the
  ten founders' requests took 1.66 s each); 4 of 10 were for "below the rocks, near the river, on high ground", and
  the most sociable said: "Look at this high ground, right by the river." The first site, a shelter, was marked out at
  10:13 on the first morning (Cloverstead, a town of 7.3 on the same Tiiny, marked its first at 10:28). In 20
  minutes: 124 choices at 0.71 s, five of them where to build (0.73 s); no error, and the device was left as found.

## Lives of their own (probed on 2026-12-08)

What 8.1 adds to what the device is asked. `checks/livesprobe.py` grows two new worlds for nine days with stand-in
minds (a valley and a lakeside, eleven inhabitants each) and asks every grown inhabitant which of the ambitions it is
offered it sets its heart on, what it thinks about that, what the makers of three works say when they stand, and how
three spend free time; `checks/leisureprobe.py` asks ten well-fed, rested inhabitants on a summer's evening the first
question of a choice, to see how much of it goes to free time; `checks/reallives.py` runs a grown world on the device
from an evening. The decision model was KnowLine-4B-Gen5.5, the chat model Qwen3.6-35B-A3B; the device was left as
found every time.

- **Which ambition** (22 asked, every one named first once in one request, 1.43 s): the one named first came out on top
  in 22 of 66 answers, as often as chance would have it. The Tiiny chose gardens 9 times, the far land 7, a hut 3,
  mastery of a trade 2, a bench once, and never the tavern; stand-in minds would have chosen the tavern 7 times.
- **In their own words** (22 of 22 usable): "I want a quiet place in the trees where the rain can't find me." "I want my
  own patch of earth to prove I can make beauty out of nothing." "I shall tell the seeds about the frost so they know
  when to sleep." Six came without a full stop at the end; such a sentence now gets one.
- **When a work stands** (6 of 6 usable): "Look at that, I grew something for once." "The grain runs true, does it
  not?" "I worry the wind will knock it down before winter." And from a gruff one: "Look sharp, you fools".
- **Free time, asked as the town asks it** (in both orders). Worded "spend his free time: …", it got a median of 0.05
  of an evening's choice (0.15 at the most, never on top; sleep and cutting wood were) and 0.17 on a day of rest.
  Worded "the day's work is done: enjoy the rest of the day with something he likes doing, as he likes it: …", 0.15 on
  an evening (on top for 2 of 10) and 0.23 on a day of rest (0.47 at the most). That wording is used. Once chosen,
  what to do was spread: singing by the water, an evening at somebody's lookout or garden, whittling, fishing.
- **In a running town** (a new valley grown six days by stand-in minds, then run on the device from 18:30 for 20
  minutes, to 05:46 the next morning): the two offered that evening chose at 19:00 (2.1 s each) and wrote "I must
  build my own hut in the woods soon." and "I will build the town properly because that is how I earn my place."
  Nobody spent free time that night: the evening's assembly, a short larder (eating and fetching food came first) and
  sleep took every choice, and free time is offered only to whoever is neither hungry nor worn out. No errors.

## Something happens every day (probed on 2026-12-08)

What 8.2 adds to what the device is asked. `checks/talesprobe.py` grows a lakeside world for six days with stand-in
minds and, one incident at a time, asks every grown inhabitant the first question of a choice the way the town asks
it (both orders): what share goes to doing something about it. It also asks ten of them each of the town's two new
questions (every answer named first once in one request). `checks/realtales.py` runs a grown world on the device from an afternoon
with a peddler, a bard and a lost child. The decision model was KnowLine-4B-Gen5.5, the chat model Qwen3.6-35B-A3B;
the device was left as found every time.

- **Doing something about it** (median share of a choice, the highest, how often on top, of ten asked):
  - a lost child, at the hour the town misses it: its parents 0.78 and 0.76, on top both times; the others mostly
    went to the evening's assembly (whose bell had rung), so the town misses a child at seven, after it;
  - a bear at the berry bushes, in the morning: 0.03 (0.11 at the most, never on top); worded with the berries at stake,
    or as joining the others, 0.02 and 0.03. Whoever goes is enough with one other: two drive it off;
  - mice in the store, in the morning: 0.04; worded "save the town's food from the mice in the store" 0.07 (used);
  - hearing a bard, at six in the evening while the assembly was on: 0.04; after it, at five past seven: 0.34 (0.52 at
    the most);
  - a footrace on a feast day, four hours before it: 0.10 (on top once); keeping watch at the store at night: 0.12.
- **Which ware** (ten asked): with "nothing this time" among the answers, 7 of 10 took nothing (0.43 of the odds on
  average), and 8 of 10 with plainer words for it. Asked which of the three the town buys, they are spread
  (seedlings, bees, a cat); in the running town the keeper bought bees.
- **Where the star-stone lies**: in the finder's own home, 8 of 10 (whether or not the words for it said "where it is
  his to keep"); by the town's fire, 2.
- **Order**: in the first of the orders, what was named first came out on top 4 of 10 times among four answers and 2
  of 10 among two: each is named first once.
- **In a running town** (a valley grown six days by stand-in minds, then run on the device from 16:30 for 20 minutes,
  to 08:35 the next morning): the peddler came at 16:32 and the keeper bought a hive of bees at 17:21 (2.69 s); the
  child that had wandered off at 17:00 was missed at 19:00 and found at 19:43 by someone who said to it "The shadows
  hide well but my steps are sure."; the bard (who waited for the peddler to leave: one guest at a time) came at 19:12
  and sang at 20:18 to the three who had come to hear:
  "West to the water, they came to the land / Built in the village, a home for the hand / Ten are the people who
  dwell in the light / Resting by evening, in soft gentle night". The peddler called out "I got berry plants... and a
  hive." (the prompt now asks what makes the town want the wares). No errors.


## More places on the land (probed on 2026-12-08)

What 8.4 adds to what the device is asked: outings to four more kinds of place (the ruins of an old house, a
waterfall, a cave, a lily pond), and a name for each from whoever finds it. `checks/placesprobe.py` grows a lakeside
world of 8.4 for five days with stand-in minds and, at nine on a summer morning with all nine places known, asks each
of the ten the first question of a choice (and, where an outing is among the answers, which place), then has four
finders name each of the four. The decision model was KnowLine-4B-Gen5.5, the chat model Qwen3.6-35B-A3B; nothing
was loaded before, and everything the probe loaded was given back (the device as found).

- **Going out to a place** was on offer to 10 of 10 and got 0.03 to 0.17 of a choice (0.09 on average), the likeliest
  for none: the walk to where nobody has looked yet was the likeliest for 4, wood for 2, building for 2. (On
  2026-11-29, in a prepared town from before round 8 with four places known, it got 0.19 on average and was the
  likeliest for 3 of 10: a different town and morning, so only roughly comparable.)
- **Within it, the new places take half**: the crag 0.36, the old ruins 0.29, the giant tree 0.08, honey 0.08, the
  lily pond 0.07, the cave 0.07, the hot spring 0.03, the waterfall 0.03 (shares of the second question, summed over
  the ten). The waterfall, offered as a swim, was the farthest off (57 steps). A choice with a second question took
  1.6 s.
- **Names**: every name came at the first asking, and none only said what the place is (16 asked, 1.1 s each):
  the ruins "Sunlit Stone House", "Wistful Hollow", "Sunny Corner", "Sunlit Nook"; the waterfall "Silver Gush",
  "Silver Singing Stone", "Silver Splash" (twice); the cave "Sunlit Grotto", "Sunlit Cavern", "Sunlit Hollow",
  "Whispering Hollow"; the lily pond "Quiet Green Glass", "Silent Water", "Quiet Lily Puddle", "Quiet Blue Pool". In
  a town only the one who finds a place names it, so the likeness between four finders asked alike does not show.
