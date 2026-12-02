# Changelog

What changed in each version of Tiiny People, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

The first number of a version is a round of work that changed what a town is, the second a stage of that round, and
a third, where there is one, a fix.
A world made by any version opens in every later one, and goes on under the newer rules from the moment it is opened.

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
