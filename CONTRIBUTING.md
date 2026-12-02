# Contributing

Thank you for looking in. Bug reports, ideas and changes are all welcome.

- **A bug or an idea:** open an [issue](https://github.com/0xStian/tiiny-people/issues). For a bug, say which version
  it is (bottom of **Settings**), who thinks for the town, and what the program printed.
- **A security problem:** privately, please. [SECURITY.md](SECURITY.md) says how.
- **A change:** a pull request. Small ones are easiest to look at. For something large, open an issue first so we can
  talk about it before you build it.

## Running it from the source

There is nothing to install and nothing to build:

```
python3 tiiny_people.py
```

Without a Tiiny, choose **No Tiiny** in the world maker (it is chosen for you when no Tiiny is set up), or start with
`--minds stand-in`. Stand-in minds decide by rules and chance: the town builds and grows, and nobody talks.

## The tests

```
python3 -m unittest
```

About 500 tests, four to six minutes. They use a stand-in Tiiny (`tests/fake_tiiny.py`) and never reach a real
device. They have to pass on every Python from 3.8 to the newest, and on Linux, macOS and Windows; GitHub runs all
of that for every push. (Windows deletes no file that is still open, so a test closes its world before the folder
it lies in goes: `folder()` in `tests/test_growth.py` sees to the order.)

`checks/` holds what the unit tests cannot see: the page in a real browser, older worlds, the balance of the world's
rules, and the scripts that measured things on a real Tiiny. [checks/README.md](checks/README.md) says what each one
is and what it needs. A change to the page should come with a run of the browser check that covers it.

GitHub also builds the container image and runs it with Docker (`checks/container.py`). With Docker on your own
machine: `docker build -t tiiny-people:check .`, then `python3 checks/container.py tiiny-people:check /tmp/out`.

## How it is built, and what to keep

- **The standard library only.** No package is installed, on purpose: it has to run wherever Python does.
- **No build step.** The page is plain JavaScript modules and one stylesheet, served as they are.
- **The world is deterministic.** `town/engine.py` asks no model and no clock: the same commands give the same world,
  which is what lets every past moment be shown again. Whoever decides (a model, the stand-in, a person) only picks
  from what the world offers.
- **Numbers live in `town/rules.json`,** not in the code.
- **Older worlds keep opening.** A world carries the rules it was made with. When a change adds something to the
  world, raise `ENGINE` in `town/engine.py`, name what was added in `record.ADDED`, and gate it with
  `engine.since(...)`, so an older world gets it from the moment it is opened and its past still plays as it was.
  `checks/oldworlds.py` runs worlds of every earlier version through this.
- **What a model is asked is measured, not guessed.** The wording of the prompts was tried on a device; what was
  found is in [docs/DEVICE_NOTES.md](docs/DEVICE_NOTES.md). A change to a prompt wants a probe like the ones in
  `checks/`, and a line in those notes.
- **A real Tiiny is somebody's device.** A script that uses one sends only the name "Tiiny People", unloads what it
  loaded, deletes nothing, and never sends a password.
- **Plain words on the page.** Short sentences, no jargon, and the page says what it is doing and why it waits.
- **The program decides who may change what, not the page.** A device that watches is refused every change in
  `town/server.py`; the page only leaves out what would be refused (`onlooker()` in `static/js/util.js`). A new
  request that changes something is refused for a watching device by itself: say so only if it should be allowed
  (`WATCHERS_MAY`). A new control belongs behind `onlooker()`.
- **No personal data:** no device name, address, key or serial number in code, tests, documents or pictures. The
  Tiiny tab is only ever pictured with the stand-in Tiiny.

## Where things are

The guide ends with a table of the files: [docs/GUIDE.md](docs/GUIDE.md#what-is-where).

## Licence

By contributing you agree that your contribution is published under the project's [MIT licence](LICENSE).
