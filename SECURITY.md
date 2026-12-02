# Security

## Reporting a problem

Please report it privately: on GitHub, open the **Security** tab of this project and choose **Report a vulnerability**
([this link](https://github.com/0xStian/tiiny-people/security/advisories/new)). Say what you did and what happened.
Please don't open a public issue for it.

The newest release is the one that gets fixes.

## What Tiiny People is, for this purpose

A program on your computer. It serves one page to your browser, and since version 6.6 to the other devices on your
network, and it talks to your Tiiny over that network. That is all of it: there is no account, nothing is counted or
reported, and neither the program nor the page asks anything of the internet. (The page's only way out is the link
to this project at the bottom of **Settings**, which you press yourself.)

## Who can reach the page

Since version 6.6 the page is served to your network, so that a town can be watched from any device at home. **There
is no password.** What a device can do there depends on how the program was started:

| Started | Who can open the page | What they can do |
|---|---|---|
| as usual | this computer, and every device on your network | this computer: everything. Other devices: watch |
| with `--open`, or in the container | this computer, and every device on your network | everything |
| with `--local` | this computer only | everything |

- **What a watching device sees:** all of the town, now and back to its first day. That is every word that was
  said, the story, what each model was asked and what it answered, the Tiiny tab (your Tiiny's name, its models,
  what it is doing), and the names of the worlds on this computer.
- **What it cannot do:** change anything. The program itself refuses every change that does not come from the
  computer it runs on: the speed, a question to an inhabitant, leading one, a world made, opened, stopped or
  removed, anything about the Tiiny. It hands no world's file to a watching device, takes none from it, and does
  not say where the files lie.
- **Who counts as this computer:** a request that comes from one of the computer's own addresses. No other device
  can pretend to: the answer would go to the computer and never reach it. A program on this computer that passes
  requests on (a proxy such as nginx or Caddy, a tunnel, a forwarded port) makes every visitor look like this
  computer. Behind one, everybody can do everything.
- **What `--open` hands out,** and the container always: everything this computer may do, to every device that
  reaches the page. That includes moving worlds to the trash, having the Tiiny fetch a model, choosing another
  Tiiny, and typing the Tiiny's password. It is meant for a home.
- **Nothing is encrypted.** The page travels as plain HTTP, like everything between this computer and the Tiiny.
  Whoever can listen on your network can read along. On a network you share with people you don't know (a café, a
  dormitory, an office), start with `--local`.
- **Your firewall still decides.** Where it keeps port 8780 closed, no other device gets in, whatever the program
  does. Don't forward that port on your router: the page is made for your home, not for the internet.

The guards against websites are as they were:

- **Only when this computer is meant.** A request must ask for an IP address, `localhost`, this computer's own name,
  a name you gave with `--name`, or a name that only a home network gives (one that ends in `.local`, `.home.arpa`
  or `.internal`). A website that points a name of its own at your computer is answered with a refusal.
- **Only the page itself may ask.** A browser says where a request comes from. What another site's page asks is
  refused, also when it only wants to look. A change must come as JSON from the page's own address; a world file
  must come with a header only this page can set.
- **Nobody else may show or read it.** Every answer tells the browser not to hand it to another site and not to show
  it in a frame, and the page may load scripts, styles and pictures only from itself.
- **On this computer itself** nothing has changed. Whoever can use it (another account on it, another program) can
  open the page and do what you can do there: steer the town, download a world or move one to the trash, have the
  Tiiny fetch a model, choose another Tiiny. They cannot get the Tiiny's key through it. Don't run Tiiny People on a
  computer you share with people you don't trust.

These guards keep websites out. They are no protection against somebody who is on your network and able to tamper
with it: that is what "nothing is encrypted" means.

## In a container

- **Every device can do everything,** as with `--open`. A container has no screen of its own, so nobody would be
  "the computer that runs the town", and from inside Docker's network the machine itself looks like any other
  visitor. To keep the page to the machine the container runs on, publish its port as `127.0.0.1:8780:8780`.
- **It does not run as root.** It runs as the user its data folder belongs to (or the one you name with `PUID` and
  `PGID`), and gives up root before the program starts. [docker/start.py](docker/start.py) says how that user is
  chosen.
- **The image holds the program and Python,** nothing else. Nothing is fetched or installed when it starts.
- **The login to the Tiiny** lies in the data folder (`tiiny/config.json`), or in the folder of Tiiny's own tool if
  you mount that. Both are files only their owner can read.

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
- **With `--open` and in the container** the password can be typed on any device. It then travels from that device
  to the program as plain HTTP too. And any device can choose another Tiiny there, which takes the key out of the
  file (see above). A watching device can do neither.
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
