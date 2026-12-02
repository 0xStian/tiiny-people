"""The container's entry script (docker/start.py, since 6.6): whose files the town's are, which port the page gets,
what is handed to that user and what is left alone, the health check, and what the program is started with. And what
a container relies on: a town that was running when the program stopped is gone on with (--resume).
Nothing here needs Docker: the script's decisions are plain functions. The image itself is built and run by GitHub's
"Container" job (see .github/workflows/ci.yml)."""
import http.server, importlib.util, json, os, socket, subprocess, sys, tempfile, threading, time, unittest, urllib.request
from pathlib import Path
from unittest import mock
from tests import test_host                 # (the module, not its test classes: a class named here would be run here a second time)

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("container_start", str(ROOT / "docker" / "start.py"))
start = importlib.util.module_from_spec(spec)
spec.loader.exec_module(start)


class Who(unittest.TestCase):
    """Whose files the town's are."""

    def who(self, env=None, owners=None, mounts=(), machine_root=True):
        owners = owners or {}
        return start.who(env or {}, lambda path: owners.get(path), lambda path: path in mounts, machine_root)[:2]

    def test_what_is_said_goes_first(self):
        self.assertEqual(self.who({"PUID": "1001", "PGID": "1002"}, {"/data": (5, 5), "/data/tiiny": (6, 6)}, ("/data/tiiny",)), (1001, 1002))
        self.assertEqual(self.who({"PUID": " 1001 "}), (1001, 1001))                  # a user's group is usually its own
        self.assertEqual(self.who({"PGID": "50"}), (1000, 50))
        self.assertEqual(self.who({"PUID": "0", "PGID": "0"}), (0, 0))                # root, if that is asked for
        self.assertEqual(self.who({"PUID": "1001"}, machine_root=False), (1001, 1001))
        for env in ({"PUID": "me"}, {"PGID": "-1"}, {"PUID": "1000", "PGID": "staff"}, {"PUID": "1e3"}):
            with self.assertRaises(SystemExit) as stopped:
                self.who(env)
            self.assertIn("must be a number", str(stopped.exception))

    def test_where_root_is_not_the_machines_root_it_stays(self):
        self.assertEqual(self.who({}, {"/data": (0, 0)}, machine_root=False), (0, 0))      # rootless Docker, Podman: root in there is whoever started it
        self.assertEqual(self.who({}, {"/data": (1001, 1001)}, machine_root=False), (0, 0))

    def test_else_the_owner_of_the_login_that_was_mounted_then_of_the_data_folder(self):
        self.assertEqual(self.who({}, {"/data": (0, 0), "/data/tiiny": (1001, 1002)}, ("/data/tiiny",)), (1001, 1002))
        self.assertEqual(self.who({}, {"/data": (1005, 1005), "/data/tiiny": (1001, 1002)}, ("/data/tiiny",)), (1001, 1002))
        self.assertEqual(self.who({}, {"/data": (1005, 1006), "/data/tiiny": (0, 0)}, ("/data/tiiny",)), (1005, 1006))      # (a login that is root's: not a reason to be root)
        self.assertEqual(self.who({}, {"/data": (1005, 1006), "/data/tiiny": (1001, 1002)}), (1005, 1006))                  # (a folder inside /data is no word on whose it is)
        self.assertEqual(self.who({}, {"/data": (1005, 1006)}), (1005, 1006))

    def test_and_at_last_the_usual_first_user(self):
        self.assertEqual(self.who({}, {"/data": (0, 0)}), (1000, 1000))               # a folder Docker made itself is root's
        self.assertEqual(self.who({}, {}), (1000, 1000))
        self.assertEqual(self.who({"PUID": "", "PGID": " "}, {"/data": (0, 0)}), (1000, 1000))

    def test_it_says_why(self):
        self.assertEqual(start.who({"PUID": "7"}, lambda p: None, lambda p: False, True)[2], "PUID and PGID")
        self.assertIn("/data/tiiny", start.who({}, lambda p: (1001, 1001), lambda p: True, True)[2])
        self.assertIn("not this machine's root", start.who({}, lambda p: None, lambda p: False, False)[2])


class Port(unittest.TestCase):
    def test_the_port_the_page_gets(self):
        self.assertEqual(start.port_asked([], {}), 8780)
        self.assertEqual(start.port_asked([], {"TIINY_PEOPLE_PORT": " 9000 "}), 9000)
        self.assertEqual(start.port_asked(["--world", "Riverside", "--port", "9100"], {"TIINY_PEOPLE_PORT": "9000"}), 9100)      # an option goes before the setting
        self.assertEqual(start.port_asked(["--port", "9100", "--port=9200"], {}), 9200)                                           # and the last one counts, as for the program
        self.assertEqual(start.port_asked(["--port"], {}), 8780)
        for args, env in ((["--port", "none"], {}), ([], {"TIINY_PEOPLE_PORT": "0"}), ([], {"TIINY_PEOPLE_PORT": "70000"}), (["--port=-1"], {})):
            with self.assertRaises(SystemExit):
                start.port_asked(args, env)


class Handing(unittest.TestCase):
    """What is handed to the town's user, and what is left alone."""

    def test_everything_in_the_folder_but_what_was_mounted_on_its_own(self):
        with tempfile.TemporaryDirectory() as top:
            for sub in ("worlds/trash", "tiiny/bin"):
                os.makedirs(os.path.join(top, sub))
            for name in ("worlds/riverside.db", "worlds/trash/old.db", "tiiny/config.json", "tiiny/bin/tiiny", "settings.json"):
                Path(top, name).write_text("x")
            if hasattr(os, "symlink") and os.name == "posix":
                os.symlink("/etc/hostname", os.path.join(top, "worlds", "link"))
            me = os.lstat(top)
            asked = []
            with mock.patch.object(start.os, "chown", lambda path, uid, gid, follow_symlinks=True: asked.append((os.path.relpath(path, top), uid, gid, follow_symlinks)), create=True):
                failed = start.give(top, me.st_uid + 1, me.st_gid + 1, mounted=lambda path: path == os.path.join(top, "tiiny"))
            self.assertEqual(failed, 0)
            got = {a[0].replace(os.sep, "/") for a in asked}
            self.assertLessEqual({".", "worlds", "worlds/trash", "worlds/riverside.db", "worlds/trash/old.db", "settings.json"}, got)
            self.assertFalse([g for g in got if g.startswith("tiiny")], got)                 # the folder of Tiiny's tool stays whose it is
            self.assertTrue(all(a[1:] == (me.st_uid + 1, me.st_gid + 1, False) for a in asked), asked)      # (and no link is followed out of the folder)
            asked.clear()
            with mock.patch.object(start.os, "chown", lambda *a, **k: asked.append(a), create=True):
                self.assertEqual(start.give(top, me.st_uid, me.st_gid, mounted=lambda path: False), 0)
            self.assertEqual(asked, [])                                                      # what is theirs already is not touched

    def test_what_cannot_be_handed_over_is_counted_and_not_the_end(self):
        def refuse(*a, **k):
            raise PermissionError("not on this share")
        with tempfile.TemporaryDirectory() as top:
            Path(top, "a.db").write_text("x")
            me = os.lstat(top)
            with mock.patch.object(start.os, "chown", refuse, create=True):
                self.assertEqual(start.give(top, me.st_uid + 1, me.st_gid + 1, mounted=lambda path: False), 2)

    @unittest.skipUnless(os.path.exists("/proc/self/mountinfo"), "the list of mounts is Linux's")
    def test_what_is_mounted_is_read_from_the_kernel(self):
        points = start.mount_points()
        self.assertIn("/", points)
        self.assertTrue(start.mounted("/"))
        with tempfile.TemporaryDirectory() as top:
            self.assertFalse(start.mounted(top))
        self.assertIn(start.machine_root(), (True, False))


class Health(unittest.TestCase):
    def serve(self, answer):
        class One(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps(answer).encode()
                self.send_response(200 if self.path == "/api/app" else 404)
                self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body)))
                self.end_headers(); self.wfile.write(body)
            def log_message(self, *a):
                pass
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), One)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        return httpd.server_address[1]

    def test_the_page_answers_or_it_does_not(self):
        port = self.serve({"version": "6.6"})
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(start, "PORT_FILE", os.path.join(tmp, "none")):
                self.assertEqual(start.health({"TIINY_PEOPLE_PORT": str(port)}), 0)
            Path(tmp, "port").write_text(str(port))
            with mock.patch.object(start, "PORT_FILE", os.path.join(tmp, "port")):          # the port the program was started with goes before the setting
                self.assertEqual(start.health({"TIINY_PEOPLE_PORT": "1"}), 0)
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0)); closed = s.getsockname()[1]
            with mock.patch.object(start, "PORT_FILE", os.path.join(tmp, "none")):
                self.assertEqual(start.health({"TIINY_PEOPLE_PORT": str(closed)}), 1)       # nothing there
                self.assertEqual(start.health({"TIINY_PEOPLE_PORT": str(self.serve({"something": "else"}))}), 1)      # something else there


class Entry(unittest.TestCase):
    """What the program is started with, and as whom. Nothing is really handed over or started here."""

    def run_main(self, args, env, uid, **more):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        data = os.path.join(tmp.name, "data")
        did = {"exec": None, "became": []}
        fakes = dict(getuid=lambda: uid if not did["became"] else did["became"][-1], getgid=lambda: uid, execv=lambda prog, argv: did.__setitem__("exec", (prog, argv)),
                     setgroups=lambda groups: did["became"].append(("groups", groups)), setgid=lambda gid: did["became"].append(("gid", gid)),
                     setuid=lambda new: did["became"].append(new), chown=lambda *a, **k: None, access=lambda path, mode: True)
        fakes.update(more.pop("os", {}))
        printed = []
        with mock.patch.multiple(start, DATA=data, WORLDS=data + "/worlds", LOGIN=data + "/tiiny", PORT_FILE=os.path.join(tmp.name, "port"), machine_root=lambda: more.get("machine_root", True),
                                 mounted=lambda path: bool(more.get("login_mounted")) and path == data + "/tiiny", owner=lambda path: more.get("owners", {}).get(os.path.relpath(path, data))), \
             mock.patch.multiple(start.os, create=True, **fakes), mock.patch.dict(start.os.environ, {}, clear=False), mock.patch("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a)))):
            code = start.main(list(args), dict(env))
            home, mark = os.environ.get("HOME"), os.environ.get("TIINY_PEOPLE_CONTAINER")
        port = Path(tmp.name, "port").read_text() if os.path.exists(os.path.join(tmp.name, "port")) else None
        return dict(did, data=data, printed="\n".join(printed), port=port, code=code, home=home, mark=mark, made=sorted(os.listdir(data)) if os.path.isdir(data) else [])

    def test_as_root_it_makes_the_folders_becomes_the_user_and_starts_the_town_for_every_device(self):
        got = self.run_main(["--world", "Riverside"], {"PUID": "1001", "PGID": "1002"}, 0)
        self.assertEqual(got["became"], [("groups", []), ("gid", 1002), 1001])              # the groups first, the user last: afterwards it couldn't
        prog, argv = got["exec"]
        self.assertEqual(prog, sys.executable)
        self.assertEqual(argv, [sys.executable, start.APP, "--open", "--resume", "--no-browser", "--data", got["data"] + "/worlds", "--tiiny-config", got["data"] + "/tiiny/config.json",
                                "--port", "8780", "--world", "Riverside"])                  # what was asked for comes last: it goes before the usual
        self.assertTrue(os.path.exists(start.APP), start.APP)
        self.assertEqual((got["made"], got["port"], got["home"], got["mark"]), (["tiiny", "worlds"], "8780", got["data"], "1"))
        self.assertIn("as user 1001, group 1002 (PUID and PGID)", got["printed"])

    def test_a_login_that_was_mounted_decides_whose_the_town_is_and_is_not_made_here(self):
        owners = {"tiiny": (1001, 1003), ".": (0, 0)}
        got = self.run_main([], {"TIINY_PEOPLE_PORT": "9000"}, 0, owners=owners)            # a folder of that name inside /data: the usual user
        self.assertEqual(got["became"], [("groups", []), ("gid", 1000), 1000])
        self.assertEqual(got["made"], ["tiiny", "worlds"])
        got = self.run_main([], {"TIINY_PEOPLE_PORT": "9000"}, 0, owners=owners, login_mounted=True)      # mounted on its own: its owner
        self.assertEqual(got["became"], [("groups", []), ("gid", 1003), 1001])
        self.assertEqual((got["made"], got["port"]), (["worlds"], "9000"))
        self.assertEqual(got["exec"][1][got["exec"][1].index("--port") + 1], "9000")
        self.assertIn("as user 1001, group 1003 (the owner of the folder mounted at", got["printed"])

    def test_where_root_is_whoever_started_it_nothing_is_handed_over(self):
        got = self.run_main([], {}, 0, machine_root=False)
        self.assertEqual(got["became"], [])
        self.assertIn("as user 0, group 0 (root in this container is not this machine's root)", got["printed"])
        self.assertIsNotNone(got["exec"])

    def test_started_as_someone_it_stays_that(self):
        got = self.run_main(["--name", "box.example"], {"PUID": "1001"}, 1234)
        self.assertEqual(got["became"], [])
        self.assertIn("as user 1234", got["printed"])
        self.assertEqual(got["exec"][1][-2:], ["--name", "box.example"])

    def test_what_cannot_work_is_said(self):
        def no(*a, **k):
            raise PermissionError("Operation not permitted")
        with self.assertRaises(SystemExit) as stopped:
            self.run_main([], {"PUID": "1001"}, 0, os={"setgid": no})
        self.assertIn("PUID=0 keeps root", str(stopped.exception))
        got = self.run_main([], {}, 1234, os={"access": lambda path, mode: False})
        self.assertIn("can't be written by user 1234", got["printed"])
        self.assertIsNotNone(got["exec"])                                                   # (it starts all the same: the page says what is wrong with a world)

    def test_the_health_check_is_asked_for_by_its_name(self):
        with mock.patch.object(start, "health", lambda env: 7):
            self.assertEqual(start.main(["health"], {}), 7)


class GoesOn(test_host.Base):
    """A town that was running when the program stopped is gone on with by --resume; one that was stopped is not."""

    def town(self, name="Riverside"):
        return self.host.create({"name": name, "seed": 5, "minds": "stand-in", "bots": 4})

    def kept(self):
        with open(os.path.join(self.host.data, "settings.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_the_program_notes_which_world_runs(self):
        wid = self.town()
        self.assertNotIn("running", self.host.prefs)
        self.host.open(wid)
        self.assertEqual(self.kept().get("running"), wid)
        self.host.close()                                           # the program ends: the note stays
        self.assertEqual(self.kept().get("running"), wid)
        self.host.open(wid)
        self.host.stop()                                            # someone stops it: it goes
        self.assertNotIn("running", self.kept())
        self.assertIsNone(self.host.open_id)
        other = self.town("Second")
        self.host.open(wid); self.host.open(other)                  # another world is opened: that one runs now
        self.assertEqual(self.kept().get("running"), other)
        self.host.rethink("decisions")                              # who thinks is changed: still running
        self.assertEqual(self.kept().get("running"), other)
        self.host.remove(other)                                     # it is removed: nothing to go on with
        self.assertNotIn("running", self.kept())

    def test_a_run_without_the_page_is_not_noted(self):
        wid = self.town()
        self.host.open(wid, sync=True)
        self.assertNotIn("running", self.host.prefs)

    def test_what_this_computer_prefers_is_kept_beside_it(self):
        self.host.prefs["models"] = {"chat": "a-model"}
        wid = self.town()
        self.host.open(wid)
        self.host.stop()
        self.assertEqual(self.kept(), {"models": {"chat": "a-model"}})


class Restarted(unittest.TestCase):
    """The program itself, started again in the same folder."""

    def start(self, data, *options):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
        env = dict(os.environ, HOME=data, XDG_DATA_HOME=os.path.join(data, "share"), PYTHONDONTWRITEBYTECODE="1")
        env.pop("TIINY_PEOPLE_CONTAINER", None)
        proc = subprocess.Popen([sys.executable, str(ROOT / "tiiny_people.py"), "--no-browser", "--local", "--port", str(port), "--data", os.path.join(data, "worlds"),
                                 "--tiiny-config", os.path.join(data, "no-tiiny.json"), *options], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True)
        stop = lambda: (proc.terminate(), proc.wait(30), proc.stdout.close()) if proc.poll() is None else proc.stdout.close()
        self.addCleanup(stop)
        for _ in range(600):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/app", timeout=2) as r:
                    return port, json.loads(r.read()), stop
            except OSError:
                time.sleep(0.05)
        self.fail("the program did not start")

    def post(self, port, path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body or {}).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())

    def test_it_goes_on_with_the_world_that_was_running_and_not_with_one_that_was_stopped(self):
        import shutil
        data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, data, ignore_errors=True)       # (after the programs are stopped: Windows deletes no file that is still open)
        port, app, stop = self.start(data, "--resume")
        self.assertIsNone(app["world"])                                 # nothing ran before: the welcome page
        self.assertEqual(self.post(port, "/api/worlds", {"name": "Riverside", "seed": 5, "minds": "stand-in", "bots": 4})["id"], "riverside")
        stop()
        port, app, stop = self.start(data)                              # without --resume: the welcome page, as ever
        self.assertIsNone(app["world"])
        stop()
        port, app, stop = self.start(data, "--resume")                  # with it: the town is back by itself
        self.assertEqual((app["world"], app["name"]), ("riverside", "Riverside"))
        self.post(port, "/api/worlds/close")                            # someone stops it on the page
        stop()
        port, app, stop = self.start(data, "--resume")
        self.assertIsNone(app["world"])                                 # ... and it stays stopped
        stop()
