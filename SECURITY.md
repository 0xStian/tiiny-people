# Security

## Reporting a problem

Please report it privately: on GitHub, open the **Security** tab of this project and choose **Report a vulnerability**
([this link](https://github.com/0xStian/tiiny-people/security/advisories/new)). Say what you did and what happened.
Please don't open a public issue for it.

The newest release is the one that gets fixes.

## What Tiiny People is, for this purpose

A program on your computer. It serves one page to your browser and talks to your Tiiny over your own network. That is
all of it: there is no account, nothing is counted or reported, and neither the program nor the page asks anything of
the internet. (The page's only way out is the link to this project at the bottom of **Settings**, which you press
yourself.)

## Who can reach the page

- **Only this computer.** The page is served on `127.0.0.1`. Another computer cannot open it. (To watch from another
  one, forward the port, for example with `ssh -L 8780:127.0.0.1:8780 thatcomputer`.)
- **Only when this computer is meant.** A request must be addressed to `127.0.0.1`, `localhost` or `[::1]`. A web
  site that points a name of its own at your computer is answered with a refusal.
- **Only the page itself may ask.** A browser says where a request comes from. What another site's page asks is
  refused, also when it only wants to look. A change must come as JSON from the page's own address; a world file
  must come with a header only this page can set.
- **Nobody else may show or read it.** Every answer tells the browser not to hand it to another site and not to show
  it in a frame, and the page may load scripts, styles and pictures only from itself.
- **The page has no password.** Whoever can use this computer (another account on it, another program) can open the
  page and do what you can do there: steer the town, download a world or move one to the trash, have the Tiiny fetch a
  model, choose another Tiiny. They cannot get the Tiiny's key through it. Don't run Tiiny People on a computer you
  share with people you don't trust.

## The Tiiny's key and its password

- **The key** is read from the `tiiny` tool's own file (`~/.local/tiiny/config.json`) each time it is needed. It is
  never written into a world, a log or this project, and the page never gets it.
- **It goes to one place:** the Tiiny that gave it. Choosing another address on the page takes the key out of that
  file rather than sending it to whatever answers there. That Tiiny is logged in to with its own password.
- **The password** you type on the welcome page goes to the program and from there to the Tiiny's account service.
  It is kept nowhere. The key the Tiiny answers with is saved in the file above, readable only by you (on Windows,
  which has no such setting for a single file, your user folder guards it). A Tiiny locks itself after three wrong
  passwords; Tiiny People stops asking after two.
- **Between your computer and the Tiiny** everything travels as plain HTTP, the key included. That is how the device
  is spoken to by every program that uses it. Use it on a network you trust.
- **A limit, said plainly:** logging in from the page and having the Tiiny download a model (**Get it**) were built
  against a stand-in for the Tiiny. No password was sent to a real device while building them. If one of them fails
  on yours, log in with Tiiny's own tool, and please report it.

## World files from someone else

A world file can be passed on, so one you bring in may not be yours. Before it is taken in:

- it is opened for reading only, and must be a database with a world's tables and nothing that runs by itself;
- it must not be larger than 2 GB, and its newest copy of the town must unpack to no more than 64 MB and describe a
  town of a believable size;
- it never takes the place of a world you have.

What such a file can then do: its inhabitants can say whatever its maker wrote into it. The page shows every text as
text (it never builds a page out of it), and your Tiiny's models get it as text too, to which they can only answer
with a choice or a line. A stranger's world can be ugly to read. It cannot run anything.

What **your** world file holds, should you pass it on, is listed in the guide under
[Worlds, backups, moving](docs/GUIDE.md#worlds-backups-moving): every word the town said, the latest exchanges with the
models, and how much each model was used and when. It holds no key and no address of your Tiiny.

## What it does on your Tiiny

- It loads the models a town needs when they fit, and gives them back when the town stops.
- It never unloads a model it did not load, and not one of its own while another app is working with it.
- It has the Tiiny download a model only when you press **Get it**.
- Its requests carry the name "Tiiny People", so the Tiiny's own statistics show them as such.
- It deletes nothing on the device.
