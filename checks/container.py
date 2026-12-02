"""The container image (version 6.6), run with real Docker. Stand-in minds: no Tiiny is asked, nothing is downloaded.
  1. As compose.yaml starts it: host networking, a data folder Docker makes itself. The town runs as user 1000, not
     as root; everything it keeps is that user's; a world made through the page's own requests runs; Docker calls
     the container healthy; stopped, it ends by itself; started again, it goes on with the town that was running.
  2. With a published port and a data folder of your own: it runs as the folder's owner, and takes changes from the
     machine it runs on (which reaches it through Docker's network, like any other device).
  3. With the folder of Tiiny's tool mounted: it runs as that folder's owner, reads the login, and leaves the folder
     exactly as it was.
  4. The program without the entry script's --open, reached through Docker's network: a visitor from outside the
     container watches, and a change is refused; asked from inside the container, it is "this computer".
  5. The image holds the program and nothing of the rest.
GitHub runs this at every push (the "Container" job). To run it yourself: docker build -t tiiny-people:check . and
then this script; it uses ports 8780 and 18780 to 18782 and removes its containers and folders when it is done. It is
written for Docker as it is usually installed; rootless Docker and Podman give other owners and addresses than it
expects (there the container's root is you: see docker/start.py), and it says so instead of running.
usage: container.py IMAGE OUT [UID:GID]
(UID:GID: run as root, the check plays this user: the folders it makes "of your own" are handed to it.)"""
import json, os, shutil, subprocess, sys, time, urllib.error, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
image, out = sys.argv[1], os.path.abspath(sys.argv[2])
NAMES = ["tiiny-people", "tiiny-people-check-2", "tiiny-people-check-3", "tiiny-people-check-4"]
results = []
def check(what, ok, *more):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + what, *([] if ok else more), flush=True); return ok
def docker(*args, cwd=None, timeout=300):
    r = subprocess.run(["docker", *args], capture_output=True, text=True, cwd=cwd, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).strip()
def call(port, path, body=None, headers=None):
    head = {"Content-Type": "application/json"} if body is not None else {}
    head.update(headers or {})
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode() if body is not None else None, headers=head)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            got = r.read()
            return r.status, json.loads(got) if r.headers.get("Content-Type", "").startswith("application/json") else got
    except urllib.error.HTTPError as e:
        with e:
            got = e.read()
            try: return e.code, json.loads(got)
            except ValueError: return e.code, got
def until(fn, secs, every=0.5):
    t0 = time.time()
    while time.time() - t0 < secs:
        try: got = fn()
        except Exception: got = None
        if got: return got
        time.sleep(every)
    return None
def up(port, secs=90):
    return until(lambda: call(port, "/api/app")[0] == 200, secs)
def who_runs(name):
    """(uid, gid) of the program in the container, and whether it is the container's first process (so that
    `docker stop` reaches it). `docker top` needs the pid column to tell a container's processes apart."""
    code, top = docker("top", name, "-eo", "pid,uid,gid,args")
    mine = [line.split(None, 3) for line in top.splitlines() if "/app/tiiny_people.py" in line]
    code, first = docker("exec", name, "cat", "/proc/1/cmdline")
    return ((int(mine[0][1]), int(mine[0][2])) if len(mine) == 1 else None), "/app/tiiny_people.py" in first.replace("\0", " ")
def owners(top, but=()):
    found = set()
    for folder, dirs, files in os.walk(top):
        dirs[:] = [d for d in dirs if os.path.join(folder, d) not in but]
        for name in [folder] + [os.path.join(folder, f) for f in files]:
            st = os.lstat(name)
            found.add((st.st_uid, st.st_gid))
    return found
def healthy(name, secs=75):
    return until(lambda: docker("inspect", "-f", "{{.State.Health.Status}}", name)[1] == "healthy", secs, 2)
def town(port, name="Riverside"):
    st, made = call(port, "/api/worlds", {"name": name, "seed": 5, "minds": "stand-in", "bots": 5})
    if st != 200:
        return False, (st, made)
    t0 = call(port, "/api/frame")[1]["t"]
    return bool(until(lambda: call(port, "/api/frame")[1]["t"] > t0 + 5, 40)), made

if "rootless" in docker("info", "--format", "{{json .SecurityOptions}}")[1]:
    sys.exit("This check is for Docker as it is usually installed: rootless, the owners and addresses it looks for are others.")
def sweep():
    """Remove what the containers left in OUT (some of it belongs to other users: only a container can)."""
    if os.path.isdir(out):
        docker("run", "--rm", "--entrypoint", "sh", "-v", f"{out}:/out", image, "-c", "rm -rf /out/compose /out/mine /out/data3 /out/login")
for n in NAMES:
    docker("rm", "-f", n)
sweep()
os.makedirs(out, exist_ok=True)
me = (os.getuid(), os.getgid())
if me[0] == 0 and len(sys.argv) > 3:
    me = tuple(int(n) for n in sys.argv[3].split(":"))
def mine_now(*paths):
    """A folder "of your own": what the check made belongs to whoever runs it; run as root, to the user it plays."""
    if me != (os.getuid(), os.getgid()):
        for p in paths:
            os.chown(p, *me)
try:
    # ---- 5. what the image holds
    code, held = docker("run", "--rm", "--entrypoint", "ls", image, "/app")
    check("the image holds the program, its page, its entry script and the licence, and nothing else", sorted(held.split()) == ["LICENSE", "start.py", "static", "tiiny_people.py", "town"], held)
    cfg = json.loads(docker("image", "inspect", image, "--format", "{{json .Config}}")[1])
    well = json.loads(docker("image", "inspect", image, "--format", "{{json .Config.Healthcheck}}")[1] or "null")
    check("it says its port, its data folder and how to ask whether it is well", "8780/tcp" in (cfg.get("ExposedPorts") or {}) and "/data" in (cfg.get("Volumes") or {})
          and (well or {}).get("Test", [])[-2:] == ["/app/start.py", "health"] and cfg.get("Entrypoint") == ["python3", "/app/start.py"], cfg, well)
    print("   size:", docker("image", "inspect", image, "--format", "{{.Size}}")[1], "bytes", flush=True)

    # ---- 1. as compose.yaml starts it
    comp = f"{out}/compose"
    os.makedirs(comp)
    text = open(f"{ROOT}/compose.yaml", encoding="utf-8").read()
    assert text.count("image: ghcr.io/0xstian/tiiny-people:latest") == 1
    with open(f"{comp}/compose.yaml", "w", encoding="utf-8") as f:
        f.write(text.replace("image: ghcr.io/0xstian/tiiny-people:latest", f"image: {image}"))
    code, said = docker("compose", "up", "-d", cwd=comp)
    check("docker compose up -d starts it, with compose.yaml as it is (but for the image's name)", code == 0 and up(8780), said[-400:], docker("logs", "tiiny-people")[1][-600:])
    st, app = call(8780, "/api/app")
    check("the page answers on port 8780 of the machine: a container, open to every device", st == 200 and (app.get("container"), app.get("open"), app.get("you"), app.get("world")) == (True, True, "host", None), app)
    ran, made = town(8780)
    check("a world made through the page's own request runs", ran, made)
    data = f"{comp}/tiiny-people-data"
    runs, first = who_runs("tiiny-people")
    check("the town runs as user 1000, group 1000, not as root, and is the container's first process", runs == (1000, 1000) and first, runs, first, docker("top", "tiiny-people", "-eo", "pid,uid,gid,args")[1])
    check("everything in the data folder (which Docker made, as root) is that user's now", owners(data) == {(1000, 1000)} and os.path.isfile(f"{data}/worlds/riverside.db"), owners(data))
    check("Docker calls the container healthy", healthy("tiiny-people"), docker("inspect", "-f", "{{json .State.Health}}", "tiiny-people")[1][-500:])
    logs = docker("logs", "tiiny-people")[1]
    check("its log says who it runs as and where the page is, and nothing went wrong", "as user 1000, group 1000 (the usual first user)" in logs and "other devices can do everything there (no password)" in logs and "Traceback" not in logs, logs[-600:])
    t0 = time.time()
    code, said = docker("compose", "stop", cwd=comp)
    took = time.time() - t0
    code, ended = docker("inspect", "-f", "{{.State.ExitCode}}", "tiiny-people")
    check(f"stopped, it ends by itself and cleanly ({took:.1f} s)", ended == "0" and took < 25, ended, took, docker("logs", "tiiny-people")[1][-300:])
    code, said = docker("compose", "start", cwd=comp)
    back = up(8780) and until(lambda: call(8780, "/api/app")[1].get("world") == "riverside", 30)
    check("started again, it goes on with the town that was running", back, call(8780, "/api/app"), docker("logs", "tiiny-people")[1][-400:])
    docker("compose", "down", cwd=comp)

    # ---- 2. a published port, a data folder of your own
    mine = f"{out}/mine"
    os.makedirs(mine)
    mine_now(mine)
    expect = me if me[0] != 0 else (1000, 1000)
    code, said = docker("run", "-d", "--name", NAMES[1], "-p", "18780:8780", "-v", f"{mine}:/data", image, "--name", "box.example")
    check("with a published port and a data folder of your own, it starts", code == 0 and up(18780), said[-300:], docker("logs", NAMES[1])[1][-600:])
    runs, first = who_runs(NAMES[1])
    check(f"it runs as the folder's owner (user {expect[0]}, group {expect[1]})", runs == expect and first, runs, docker("logs", NAMES[1])[1][:300])
    ran, made = town(18780)
    check("a world runs there too, and its files are that user's", ran and owners(mine) == {expect}, made, owners(mine))
    st, got = call(18780, "/api/pace", {"pace": 1}, {"Host": "192.168.1.20:18780", "Origin": "http://192.168.1.20:18780"})
    check("a change is taken from outside the container, asked for by the machine's address", st == 200 and got.get("ok"), st, got)
    check("it answers under a name it was given and under a home network's name, not under a stranger's",
          call(18780, "/api/app", headers={"Host": "box.example:18780"})[0] == 200 and call(18780, "/api/app", headers={"Host": "nas.local:18780"})[0] == 200
          and call(18780, "/api/app", headers={"Host": "evil.example:18780"})[0] == 403)
    docker("rm", "-f", NAMES[1])

    # ---- 3. the folder of Tiiny's tool, mounted
    if me[0] != 0:
        login = f"{out}/login"
        os.makedirs(f"{login}/bin")
        with open(f"{login}/config.json", "w") as f:
            json.dump({"deviceAddress": "127.0.0.1:9", "account": {"authKey": "a-key-for-this-check"}}, f)       # (nothing answers there: the check asks no Tiiny)
        os.chmod(f"{login}/config.json", 0o600)
        mine_now(login, f"{login}/bin", f"{login}/config.json")
        look = lambda: {os.path.relpath(os.path.join(d, n), login): (s.st_uid, s.st_gid, s.st_mode, s.st_mtime) for d, ds, fs in os.walk(login) for n in ds + fs for s in [os.lstat(os.path.join(d, n))]}
        before = look()
        code, said = docker("run", "-d", "--name", NAMES[2], "-p", "18781:8780", "-v", f"{out}/data3:/data", "-v", f"{login}:/data/tiiny", image)
        check("with the folder of Tiiny's tool mounted, it starts", code == 0 and up(18781), said[-300:], docker("logs", NAMES[2])[1][-600:])
        runs, first = who_runs(NAMES[2])
        logs = docker("logs", NAMES[2])[1]
        check("it runs as that folder's owner, and says why", runs == me and "the owner of the folder mounted at /data/tiiny" in logs, runs, logs[:300])
        st, setup = call(18781, "/api/setup")
        check("it reads the login in it", st == 200 and setup["status"].get("has_key") is True and setup["status"].get("address") == "127.0.0.1:9", st, setup)
        check("the mounted folder is left exactly as it was, and the worlds' folder is that user's", look() == before and owners(f"{out}/data3", but=(f"{out}/data3/tiiny",)) == {me}, look(), owners(f"{out}/data3"))
        docker("rm", "-f", NAMES[2])
    else:
        print("SKIP the mounted login (this check runs as root: a folder of root's is no reason to run as root)", flush=True)

    # ---- 4. watching, through Docker's own network (the program without the entry script's --open)
    code, said = docker("run", "-d", "--name", NAMES[3], "-p", "18782:8780", "--entrypoint", "python3", image, "/app/tiiny_people.py", "--no-browser", "--data", "/tmp/worlds", "--world", "Lookout", "--minds", "stand-in")
    check("the program without --open starts", code == 0 and up(18782), said[-300:], docker("logs", NAMES[3])[1][-600:])
    st, app = call(18782, "/api/app")
    check("a visitor from outside the container is told that it watches", st == 200 and (app.get("you"), app.get("open"), app.get("world"), app.get("addresses")) == ("guest", False, "lookout", []), app)
    st, got = call(18782, "/api/pace", {"pace": 1})
    check("its change is refused, with the sentence the page shows", st == 403 and got.get("watching") is True and "Only the computer that runs this town" in got.get("error", ""), st, got)
    check("what it may read, it reads: the town, the story", call(18782, "/api/frame")[0] == 200 and call(18782, "/api/story")[0] == 200 and call(18782, "/api/worlds/export?id=lookout")[0] == 403)
    code, inside = docker("exec", NAMES[3], "python3", "-c", "import json, urllib.request as u; print(json.load(u.urlopen('http://127.0.0.1:8780/api/app'))['you'])")
    check("asked from inside the container, it is the computer that runs the town", inside.strip() == "host", inside)
    docker("rm", "-f", NAMES[3])
finally:
    if os.path.isdir(f"{out}/compose"):
        docker("compose", "down", cwd=f"{out}/compose")
    for n in NAMES:
        docker("rm", "-f", n)
    sweep()
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
