#!/usr/bin/env python3
"""Tiiny People: a small town that runs by itself, its every choice made by the AI models on a Tiiny.

    python3 tiiny_people.py                      opens the welcome page: make a world, or go on with one
    python3 tiiny_people.py --world NAME         straight into that world (made with the usual choices if it isn't there)
    python3 tiiny_people.py --world NAME --days 30    no page: run 30 world days as fast as the minds answer
    python3 tiiny_people.py --world NAME --install-service    set it up to run around the clock (a systemd user service)

What a world was made with (its speed, who thinks for it) is kept with the world. These go before it for one run:
    --pace 0.5           seconds per world minute (a world's usual speed is 2: a world day in 48 minutes)
    --minds decisions    only the Tiiny's decision model: the bots choose, but don't plan or speak
    --minds stand-in     without a Tiiny: simple stand-in minds decide, by rules and chance

Every choice an inhabitant makes comes from the Tiiny's decision model; its chat model writes their plans, what they
say to each other and what they make of a day; its embedding model helps them remember. The town loads the models it
needs when they fit, stands still while the Tiiny is off, locked or busy for someone else, and gives its models back
when it stops. Worlds live in ~/.local/share/tiiny-people/, each as one file. (Until version 6.0 this was Terrarium: its worlds'
folder is renamed at the first start, and its world files open as they are.)
"""

from __future__ import annotations

import argparse
import os
import signal
import sys
import time
import webbrowser
from pathlib import Path

from town import host as hosts
from town import server, tiiny

HERE = Path(__file__).resolve().parent
WHO = {"tiiny": "the Tiiny (choices, plans and talk)", "decisions": "the Tiiny's decision model (choices only)", "stand-in": "stand-ins (no Tiiny is asked)"}


def main():
    ap = argparse.ArgumentParser(description="Tiiny People, a self-running bot town")
    ap.add_argument("--world", default="", help="go straight into this world; without it the welcome page opens")
    ap.add_argument("--seed", type=int, default=None, help="for a world that --world makes; random if left out")
    ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--pace", type=float, default=None, help="seconds per world minute for this run, instead of the world's own speed")
    ap.add_argument("--minds", choices=hosts.MINDS, default=None, help="who decides in this run, instead of what the world was made with: "
                    "the Tiiny's models (choices, plans and talk), its decision model only, or simple stand-ins")
    ap.add_argument("--decision-model", default="", help="the Tiiny's model for choices; found by itself if left out")
    ap.add_argument("--chat-model", default="", help="the Tiiny's model for plans and talk; found by itself if left out")
    ap.add_argument("--embedding-model", default="", help="the Tiiny's model for remembering; found by itself if left out")
    ap.add_argument("--tiiny-config", default=tiiny.CONFIG, help="the tiiny tool's config file, if it isn't in the usual place")
    ap.add_argument("--days", type=int, default=0, help="run this many world days without the page, then stop (needs --world)")
    ap.add_argument("--install-service", action="store_true", help="write a systemd user service that runs --world with these options, and say how to switch it on")
    ap.add_argument("--no-browser", action="store_true", help="don't open the page in a browser")
    ap.add_argument("--data", default=None, help="the folder the worlds are kept in (if left out: tiiny-people in your data folder, ~/.local/share)")
    args = ap.parse_args()
    if (args.days or args.install_service) and not args.world:
        sys.exit("Name the world with --world NAME.")
    if args.install_service:
        return install_service(args, ap)
    moved = ""
    if args.data is None:
        args.data, moved = hosts.data_home()
    host = hosts.Host(args.data, args.tiiny_config, minds=args.minds, pace=args.pace,
                      models={"decision": args.decision_model, "chat": args.chat_model, "embedding": args.embedding_model})
    host.tidy()
    print(f"Tiiny People\n  worlds  : {host.data} ({len(host.ids())})" + (f"\n  note    : {moved}" if moved else ""))

    def stop(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)       # stopped as a service: leave the same way as with Ctrl+C
    try:
        live = None
        if args.world:
            wid = args.world if args.world in host.ids() else hosts.slug(args.world)       # a world from before may have capitals in its file's name
            if wid not in host.ids():
                wid = host.create({"name": args.world, "seed": args.seed, "minds": args.minds or "tiiny"})
            live = host.open(wid, sync=bool(args.days))
            s = live.state
            print(f"  world   : “{s['name']}” (seed {s['seed']}), day {s['tick'] // live.rules['day'] + 1}, {len(s['bots'])} inhabitants\n  minds   : {WHO[live.mode]}")
            if live.changed_engine:
                print("  note    : this world was made by an earlier version of Tiiny People. It goes on from where it was; its old past is shown\n"
                      "            from hourly snapshots, and the moments between them may come out a little differently.")
                was = getattr(live, "came_from", None) or 99
                if was < 11:
                    print("            Its inhabitants are she and he from now on, and in the evening a bell calls them together.")
                if was < 12:
                    print("            Its land has reeds, clay and ore now: for cloth, bricks and iron, for tools and clothes.")
                if was < 13:
                    print("            They wear trails into the land from now on, and can build houses of their own, a bridge, and a wall round the town.")
                if was < 14:
                    print("            Whoever has a child together is a pair from now on; dreams can come true; the town keeps feasts, and lays its dead to rest.")
                if was < 15:
                    print("            Wild sheep graze on its far meadows now; on winter nights wolves may come; a trader calls every few days, and now and\n"
                          "            then a stranger asks to stay.")
                if was == 15:
                    print("            It was made while wolves, sheep, the trader and strangers were still being built: from now on it has them as they\n"
                          "            are meant to be.")
                if was < 17:
                    print("            From now on whoever goes to sleep at night sleeps until morning.")
                if was < 18:
                    print("            The land has a moon now, full every eighth night.")
                if was < 19:
                    print("            And it has places nobody knows of yet: whoever walks off to look around may find them.")
                if was < 20:
                    print("            No path runs through a field any more: stones and trails that lay under something were taken up, and fields are walked round.")
                if was < 21:
                    print("            At its assembly the town can now take up customs that change something: a day of rest, a watch by turns, lanterns at every door.")
                if was < 22:
                    print("            Its inhabitants can be asked things and sent a dream, earn bynames by what they do, and a dog may come with the trader.")
                if was < 23:
                    print("            A talk or a child that was chosen a moment ago is no longer lost to a changed list, and the town is asked for a child\n"
                          "            every four days at the most.")
                if was < 24:
                    print("            One of its inhabitants can be led by whoever watches it: \"lead her\" or \"lead him\" on an inhabitant's card.")
        if args.days:
            headless(live.town, args.days)
            if live.sched:
                st = live.sched.status()
                print(f"  the Tiiny: {st['decisions']} decisions, {st['decision_s']} s each" + (f"; {st['chats']} thoughts, {st['chat_s']} s each, {st['written']} tokens written" if st["chats"] else ""))
            return
        httpd = server.serve(host, args.port)
        url = f"http://127.0.0.1:{args.port}/"
        print(f"  page    : {url}\nPress Ctrl+C to stop. A world waits where it is and goes on from there next time.", flush=True)
        if sys.stdout.isatty() and not args.no_browser:
            try:
                webbrowser.open(url)
            except Exception:                 # no browser to open: the address is printed above
                pass
        httpd.serve_forever()
    except hosts.Refused as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        pass
    finally:
        gave = host.close()
        if gave:
            print("  gave back: " + ", ".join(gave) + " (unloaded on the Tiiny)")
        for model, apps in sorted((getattr(host, "left", None) or {}).items()):
            print(f"  left loaded: {model} ({' and '.join(apps)} is working with it on the Tiiny right now; unload it there when that is done)")


def install_service(args, ap):
    """Write ~/.config/systemd/user/tiiny-people.service: this Tiiny People, with the options it was called with. Nothing
    is switched on here; the commands for that are printed."""
    if args.days:
        sys.exit("A service runs the town with its page; leave --days out.")
    keep = []
    for name in ("world", "port", "pace", "minds", "decision_model", "chat_model", "embedding_model", "data", "tiiny_config"):
        value = getattr(args, name)
        if value != ap.get_default(name) and value not in ("", None):       # folders as full paths: a service starts somewhere else
            keep += ["--" + name.replace("_", "-"), os.path.abspath(value) if name in ("data", "tiiny_config") else str(value)]
    folder = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "systemd", "user")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "tiiny-people.service")
    quote = lambda a: '"' + a.replace("\\", "\\\\").replace('"', '\\"') + '"'
    unit = ("[Unit]\nDescription=Tiiny People, a town that runs by itself\nAfter=network-online.target\n\n"
            f"[Service]\nExecStart={quote(sys.executable)} {quote(str(HERE / 'tiiny_people.py'))}{''.join(' ' + quote(a) for a in keep)}\n"
            "Restart=on-failure\nRestartSec=15\nTimeoutStopSec=60\n\n[Install]\nWantedBy=default.target\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write(unit)
    print(f"Wrote {path}\n\nSwitch it on, now and at every start of this computer:\n    systemctl --user daemon-reload\n    systemctl --user enable --now tiiny-people\n"
          "Keep it running while you are logged out:\n    loginctl enable-linger\n"
          "See how it is doing, or stop it:\n    systemctl --user status tiiny-people\n    systemctl --user disable --now tiiny-people\n\n"
          "If a service of the old name still runs (terrarium.service), switch that one off first:\n    systemctl --user disable --now terrarium\n\n"
          "Stopping it gives the Tiiny's models back, and the world goes on from where it was at the next start.")


def headless(town, days):
    t0, said = time.time(), None
    left = days * town.rules["day"]
    while left > 0:
        try:
            town.turn()
            left -= 1
            said = None
        except tiiny.Unavailable as e:
            if str(e) != said:
                said = str(e)
                print(f"  waiting : {said}")
            time.sleep(2)
    print(f"  {days} world days in {time.time() - t0:.0f} s: {town.summary()}")


if __name__ == "__main__":
    main()
