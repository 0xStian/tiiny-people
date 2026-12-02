#!/usr/bin/env python3
"""Starts Tiiny People in its container (see the Dockerfile). Python's standard library only, like the program.

    start.py [options]    the town's page, for every device that reaches this machine. Options go to the program:
                          --world Riverside (straight into that world), --name box.example (another name this machine
                          is reached by), --port 9000
    start.py health       Docker's health check: does the page answer?

Everything the town keeps is in /data: the worlds in /data/worlds, the login to the Tiiny in /data/tiiny/config.json.
Mount the folder of Tiiny's own tool there (~/.local/tiiny) and the container shares its login; or log in on the
page, under Tiiny.

A container has no screen of its own, so nobody would be "the computer that runs the town": every device that
reaches the page may do everything there (the program's --open), and there is no password. It goes on with the
world that was running when it stopped (--resume).

It doesn't run as root. Whose files the town's are, in this order:
  1. PUID and PGID, if they are given;
  2. where the container's root is not the machine's root (rootless Docker or Podman), root: that is you;
  3. the owner of a folder mounted at /data/tiiny, so that the login in it can be read and stays yours;
  4. the owner of /data, if that is not root (a folder you made yourself);
  5. else user 1000, group 1000.
"""
import json
import os
import re
import sys
import urllib.request

DATA = "/data"
WORLDS = DATA + "/worlds"
LOGIN = DATA + "/tiiny"
PORT_FILE = "/tmp/tiiny-people.port"          # the port the program was started with, for the health check
HERE = os.path.dirname(os.path.abspath(__file__))
APP = next((p for p in (os.path.join(HERE, "tiiny_people.py"), os.path.join(os.path.dirname(HERE), "tiiny_people.py")) if os.path.exists(p)), os.path.join(HERE, "tiiny_people.py"))


def port_asked(args, env) -> int:
    """The port the page gets: the last --port among the options, else TIINY_PEOPLE_PORT, else 8780."""
    port = None
    for i, a in enumerate(args):
        if a == "--port" and i + 1 < len(args):
            port = args[i + 1]
        elif a.startswith("--port="):
            port = a.split("=", 1)[1]
    port = port if port is not None else (env.get("TIINY_PEOPLE_PORT") or "").strip() or "8780"
    if not str(port).isdigit() or not 0 < int(port) < 65536:
        raise SystemExit(f'The port must be a number from 1 to 65535 (it is "{port}").')
    return int(port)


def number(env, key):
    value = (env.get(key) or "").strip()
    if not value:
        return None
    if not value.isdigit():
        raise SystemExit(f'{key} must be a number (it is "{value}"). Run `id` to see yours.')
    return int(value)


def who(env, owner, mounted, machine_root) -> tuple:
    """The user and group the town runs as, and why: (uid, gid, reason). `owner(path)` gives a folder's (uid, gid) or
    None, `mounted(path)` says whether a folder was mounted into the container on its own, `machine_root` whether
    root in here is the machine's root."""
    uid, gid = number(env, "PUID"), number(env, "PGID")
    if uid is not None or gid is not None:
        uid = 1000 if uid is None else uid
        return uid, uid if gid is None else gid, "PUID and PGID"
    if not machine_root:
        return 0, 0, "root in this container is not this machine's root"
    mine = owner(LOGIN) if mounted(LOGIN) else None
    if mine and mine[0] != 0:
        return mine[0], mine[1], f"the owner of the folder mounted at {LOGIN}"
    mine = owner(DATA)
    if mine and mine[0] != 0:
        return mine[0], mine[1], f"the owner of {DATA}"
    return 1000, 1000, "the usual first user"


def owner(path):
    try:
        st = os.stat(path)
        return st.st_uid, st.st_gid
    except OSError:
        return None


def mount_points() -> set:
    """Every folder that something is mounted at. (The kernel's own list: a folder of the same disk mounted a second
    time is not to be told from an ordinary one by looking at it.)"""
    found = set()
    try:
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as f:
            for line in f:
                parts = line.split(" ")
                if len(parts) > 4:           # (a space in a name is written \040 there)
                    found.add(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), parts[4]))
    except OSError:
        pass
    return found


def mounted(path) -> bool:
    return path in mount_points() or os.path.ismount(path)


def machine_root() -> bool:
    """Is user 0 in here user 0 of the machine? (Rootless Docker and Podman map it to whoever started the container.)"""
    try:
        with open("/proc/self/uid_map") as f:
            inside, outside = f.readline().split()[:2]
        return (int(inside), int(outside)) == (0, 0)
    except (OSError, ValueError):
        return True


def give(top, uid, gid, mounted=mounted) -> int:
    """Hand what lies in `top` and isn't theirs yet to uid:gid. Links are not followed, and folders mounted on their
    own are left alone (the folder of Tiiny's tool stays whose it is). Returns how many could not be handed over."""
    failed = 0

    def own(path):
        nonlocal failed
        try:
            st = os.lstat(path)
            if (st.st_uid, st.st_gid) != (uid, gid):
                os.chown(path, uid, gid, follow_symlinks=False)
        except OSError:
            failed += 1

    own(top)
    for folder, dirs, files in os.walk(top):
        dirs[:] = [d for d in dirs if not mounted(os.path.join(folder, d))]
        for name in dirs + files:
            own(os.path.join(folder, name))
    return failed


def health(env) -> int:
    try:
        with open(PORT_FILE) as f:
            port = int(f.read().strip())
    except (OSError, ValueError):
        port = port_asked([], env)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/app", timeout=4) as r:
            return 0 if r.status == 200 and "version" in json.loads(r.read()) else 1
    except Exception:
        return 1


def main(args, env):
    if args[:1] == ["health"]:
        return health(env)
    port = port_asked(args, env)
    if os.getuid() == 0:
        uid, gid, why = who(env, owner, mounted, machine_root())
        for folder in (DATA, WORLDS) + (() if mounted(LOGIN) else (LOGIN,)):
            os.makedirs(folder, exist_ok=True)
        if uid != 0:
            # Give /data to its user, then carry on as that user. (Some network shares don't allow changing owners:
            # then the folder has to be writable for that user already.)
            if give(DATA, uid, gid):
                print(f"Note: couldn't give everything in {DATA} to user {uid} (group {gid}). If worlds can't be saved, make the data folder writable for that user.", flush=True)
            try:
                os.setgroups([])
                os.setgid(gid)
                os.setuid(uid)
            except OSError as e:
                raise SystemExit(f"Couldn't become user {uid}, group {gid} ({why}): {e}. Set PUID and PGID to a user this container knows; PUID=0 keeps root.")
        print(f"Tiiny People in a container, as user {uid}, group {gid} ({why}).", flush=True)
    else:                                   # started as someone already (docker run --user): nothing to hand over
        for folder in (WORLDS, LOGIN):
            try:
                os.makedirs(folder, exist_ok=True)
            except OSError:
                pass
        print(f"Tiiny People in a container, as user {os.getuid()}, group {os.getgid()} (the user it was started as).", flush=True)
    if not os.access(WORLDS, os.W_OK):
        print(f"Note: {WORLDS} can't be written by user {os.getuid()}. Worlds can't be made or saved until it can (PUID and PGID say whose the folder is).", flush=True)
    config = LOGIN + "/config.json"
    if os.path.exists(config) and not os.access(config, os.R_OK):
        st = os.stat(config)
        print(f"Note: the login in {config} belongs to user {st.st_uid} and can't be read by user {os.getuid()}. Start the container with PUID={st.st_uid} and PGID={st.st_gid}, or log in on the page.", flush=True)
    try:
        with open(PORT_FILE, "w") as f:
            f.write(str(port))
    except OSError:
        pass
    os.environ.update(TIINY_PEOPLE_CONTAINER="1", HOME=DATA)
    os.execv(sys.executable, [sys.executable, APP, "--open", "--resume", "--no-browser", "--data", WORLDS, "--tiiny-config", config, "--port", str(port), *args])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
