"""The page on the network (since 6.6): which requests are meant for this computer, who counts as this computer, what
another device may ask of a town, and a town opened to every device. Stand-in minds; "another device" is played by
telling the server that nobody is near."""
import json, os, socket, subprocess, sys, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
from unittest import mock
from town import net, server
from tests import test_host                 # (the module, not its test classes: a class named here would be run here a second time)

ROOT = Path(__file__).resolve().parent.parent
FAR = lambda client, here: False            # nobody is this computer: every request comes from another device


class Rules(unittest.TestCase):
    def test_a_request_must_be_meant_for_this_computer(self):
        for host in ("192.168.1.20:8780", "192.168.1.20", "127.0.0.1:8780", "localhost:8780", "LOCALHOST", "[::1]:8780", "[fe80::1%25eth0]:8780", "10.0.0.9:80"):
            self.assertTrue(net.addressed(host), host)                       # any address, with any port: a container or a router changes those
        for host in ("evil.example", "evil.example:8780", "localhost.evil.example", "nas.local.evil.example", "", None, ":8780", "[", "nas:8780", "nas.lan:8780", ".local", "local"):
            self.assertFalse(net.addressed(host), host)                      # a name somebody else can point here is not answered
        self.assertTrue(net.addressed("nas.lan:8780", {"nas.lan"}))          # ... unless it was named as this computer's
        self.assertTrue(net.addressed("NAS.lan", {"nas.lan"}))
        for host in ("nas.local:8780", "My-Mac.local", "box.home.arpa:9000", "town.internal"):
            self.assertTrue(net.addressed(host), host)                       # names only a home network gives: no website can have one
        names = net.own_names()
        self.assertTrue(all(n == n.lower() and n != "localhost" for n in names), names)
        self.assertTrue(all(net.addressed(n + ":8780", names) for n in names))

    def test_who_is_this_computer(self):
        for client, here in (("127.0.0.1", ""), ("127.4.5.6", "192.168.1.20"), ("::1", ""), ("::ffff:127.0.0.1", ""), ("192.168.1.20", "192.168.1.20"), ("fe80::2%eth0", "fe80::2")):
            self.assertTrue(net.near(client, here), (client, here))          # itself, also when opened under its network address
        for client, here in (("192.168.1.30", "192.168.1.20"), ("192.168.1.30", ""), ("172.17.0.1", "172.17.0.2"), ("", ""), ("nonsense", "nonsense")):
            self.assertFalse(net.near(client, here), (client, here))
        self.assertTrue(all(not a.startswith("127.") for a in net.addresses()))


class Hosted(test_host.Base):
    def serve(self, **how):
        httpd = server.serve(self.host, 0, **how)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        self.port = httpd.server_address[1]
        return httpd

    def call(self, path, body=None, headers=None, raw=None):
        head = {"Content-Type": "application/json"} if raw is None else {"Content-Type": "application/octet-stream", "X-Tiiny-People": "1"}
        head.update(headers or {})
        data = raw if raw is not None else json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method="POST" if data is not None else "GET", data=data, headers=head)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                got = r.read()
                return r.status, json.loads(got) if r.headers.get("Content-Type", "").startswith("application/json") else got
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read() or b"{}")

    def town(self):
        wid = self.host.create({"name": "Riverside", "seed": 5, "minds": "stand-in", "pace": 0.01, "bots": 4})
        return self.host.open(wid)

    def test_this_computer_may_do_everything_and_is_told_where_others_find_it(self):
        self.serve(bind="")
        live = self.town()
        app = self.call("/api/app")[1]
        self.assertEqual((app["you"], app["open"], app["hosted"], app["container"], app["port"]), ("host", False, True, False, self.port))
        self.assertEqual(app["addresses"], net.addresses())
        self.assertEqual(self.call("/api/worlds")[1]["folder"], self.host.data)
        self.assertEqual(self.call("/api/setup")[0], 200)
        self.assertEqual(self.call("/api/pace", {"pace": 1})[0], 200)
        self.assertEqual(live.pace, 1.0)
        self.assertEqual(self.call("/api/world", headers={"Host": f"192.168.1.20:{self.port}"})[0], 200)      # asked for by an address: answered
        self.assertEqual(self.call("/api/world", headers={"Host": "evil.example"})[0], 403)                   # by a stranger's name: not
        self.assertEqual(self.call("/api/pace", {"pace": 2}, {"Host": f"192.168.1.20:{self.port}", "Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.call("/api/pace", {"pace": 2}, {"Host": f"192.168.1.20:{self.port}", "Origin": f"http://192.168.1.20:{self.port}"})[0], 200)

    def test_a_town_served_to_this_computer_only_says_so(self):
        httpd = self.serve()                                  # (as before 6.6, and what the tests use)
        self.assertEqual(httpd.server_address[0], "127.0.0.1")
        app = self.call("/api/app")[1]
        self.assertEqual((app["you"], app["hosted"], app["addresses"]), ("host", False, []))

    def test_another_device_watches(self):
        self.httpd = self.serve(bind="", near=FAR)
        live = self.town()
        for _ in range(200):
            if live.state["tick"] > live.record.first_tick() + 3:
                break
            time.sleep(0.02)
        app = self.call("/api/app")[1]
        self.assertEqual((app["you"], app["open"], app["addresses"], app["world"]), ("guest", False, [], "riverside"))
        # everything that only looks is answered
        for path in ("/", "/static/js/main.js", "/api/world", "/api/frame", "/api/town", "/api/story", "/api/progress", "/api/tiiny", "/api/worlds", "/api/history", "/api/pins", "/api/sky"):
            self.assertEqual(self.call(path)[0], 200, path)
        self.assertEqual(self.call("/api/worlds")[1]["folder"], "")              # (which worlds there are, not where their files lie)
        bid = sorted(live.state["bots"])[0]
        self.assertEqual(self.call(f"/api/bot?id={bid}")[1]["name"], live.state["bots"][bid]["name"])
        # nothing that changes the town, the worlds or the Tiiny is
        pace = live.pace
        changes = [("/api/pace", {"pace": 1}), ("/api/pace", {"hold": True}), ("/api/answer", {"bot": bid, "question": "How are you?"}), ("/api/answer", {"question": "Who lives here?"}),
                   ("/api/dream", {"bot": bid, "text": "a boat"}), ("/api/deed", {"deed": "sign"}), ("/api/grant", {"wish": "w1"}), ("/api/play", {"bot": bid}), ("/api/play", {"come": {}}), ("/api/voice/new", {"bot": bid}),
                   ("/api/settings", {"budget": 6000}), ("/api/release", {}), ("/api/resume", {}),
                   ("/api/worlds", {"name": "Second", "minds": "stand-in"}), ("/api/worlds/open", {"id": "riverside"}), ("/api/worlds/close", {}),
                   ("/api/worlds/remove", {"id": "riverside"}), ("/api/worlds/minds", {"minds": "stand-in"}),
                   ("/api/setup/scan", {}), ("/api/setup/use", {"address": "192.168.1.50"}), ("/api/setup/login", {"password": "x"}), ("/api/setup/unlock", {}),
                   ("/api/setup/models", {"role": "chat", "model": "x"}), ("/api/setup/fetch", {"model": "x"}), ("/api/nothing-of-the-kind", {})]
        for path, body in changes:
            status, got = self.call(path, body)
            self.assertEqual((status, got.get("watching"), got.get("error")), (403, True, server.WATCHING), path)
        self.assertEqual((live.pace, self.host.open_id, self.host.ids(), self.fake.passwords), (pace, "riverside", ["riverside"], []))
        # a world's file holds everything: not handed out, and none is taken
        status, got = self.call("/api/worlds/export?id=riverside")
        self.assertEqual((status, got.get("watching")), (403, True))
        status, got = self.call("/api/worlds/import?name=x", raw=b"SQLite format 3\x00" + b"\0" * 100)
        self.assertEqual((status, got.get("watching")), (403, True))
        # how the Tiiny is set up is asked from this computer
        status, got = self.call("/api/setup")
        self.assertEqual((status, got.get("watching")), (403, True))
        # what it may say: that it follows someone (while this computer's own page follows nobody), and that its sound is on
        self.assertEqual(self.call("/api/watching", {"bot": bid})[0], 200)
        self.assertEqual(live.watched[0], bid)
        self.assertEqual(self.call("/api/listening", {"on": True})[0], 200)
        self.assertGreater(live.heard, time.time())
        # a look at what a led inhabitant could do is a look: it does not count as the page of whoever leads being there
        httpd = self.httpd
        httpd.near = net.near
        self.assertEqual(self.call("/api/play", {"bot": bid})[0], 200)            # (this computer leads someone)
        httpd.near = FAR
        live.led_seen = 0.0
        self.assertEqual(self.call(f"/api/options?bot={bid}")[1]["bot"], bid)
        self.assertEqual(live.led_seen, 0.0)
        httpd.near = net.near
        self.assertEqual(self.call(f"/api/options?bot={bid}")[1]["bot"], bid)
        self.assertGreater(live.led_seen, 0.0)
        httpd.near = FAR
        # the rules for any request hold for it too
        self.assertEqual(self.call("/api/world", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.call("/api/world", headers={"Sec-Fetch-Site": "cross-site"})[0], 403)

    def test_this_computers_page_is_followed_before_a_watching_devices(self):
        httpd = self.serve(bind="")
        live = self.town()
        a, b = sorted(live.state["bots"])[:2]
        self.assertEqual(self.call("/api/watching", {"bot": a})[0], 200)          # this computer follows a
        httpd.near = FAR
        self.assertEqual(self.call("/api/watching", {"bot": b})[0], 200)          # another device follows b: a stays
        self.assertEqual(live.watched[0], a)
        httpd.near = net.near
        self.assertEqual(self.call("/api/watching", {"bot": ""})[0], 200)         # this computer follows nobody any more
        httpd.near = FAR
        self.call("/api/watching", {"bot": b})
        self.assertEqual(live.watched[0], b)                                      # ... now the other device's word counts

    def test_one_device_switching_its_sound_off_does_not_silence_another(self):
        import http.client
        self.serve(bind="")
        live = self.town()
        def says(source, on):
            try:
                c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10, source_address=(source, 0))
                c.request("POST", "/api/listening", body=json.dumps({"on": on}), headers={"Content-Type": "application/json"})
            except OSError:
                self.skipTest("this system has one loopback address only: a second device can't be played")
            try:
                r = c.getresponse()
                r.read()
                return r.status
            finally:
                c.close()
        self.assertEqual(says("127.0.0.1", True), 200)
        self.assertGreater(live.heard, time.time())
        self.assertEqual(says("127.0.0.2", False), 200)            # another device opens the page with its sound off
        self.assertGreater(live.heard, time.time())                # ... the first still listens: voices go on being made
        self.assertEqual(says("127.0.0.2", True), 200)
        self.assertEqual(says("127.0.0.1", False), 200)            # the first switches off: the second still listens
        self.assertGreater(live.heard, time.time())
        self.assertEqual(says("127.0.0.2", False), 200)            # nobody listens any more
        self.assertLess(live.heard, time.time())

    def test_a_town_opened_to_every_device(self):
        self.serve(bind="", open=True, near=FAR)
        live = self.town()
        app = self.call("/api/app")[1]
        self.assertEqual((app["you"], app["open"]), ("host", True))
        self.assertEqual(self.call("/api/pace", {"pace": 1})[0], 200)
        self.assertEqual(live.pace, 1.0)
        self.assertEqual(self.call("/api/worlds/export?id=riverside")[0], 200)
        self.assertEqual(self.call("/api/worlds/close", {})[0], 200)
        self.assertIsNone(self.host.open_id)
        self.assertEqual(self.call("/api/pace", {"pace": 2}, {"Origin": "http://evil.example"})[0], 403)      # (another site's page still may not)
        self.assertEqual(self.call("/api/app", headers={"Host": "evil.example"})[0], 403)

    def test_starting_asks_nobody_for_this_computers_full_name(self):
        """(The standard web server does at every start; where no one answers for the computer's name, that takes long.)"""
        with mock.patch("socket.getfqdn", side_effect=AssertionError("the network was asked for this computer's name")):
            for bind in ("", "127.0.0.1"):
                httpd = server.serve(self.host, 0, bind=bind)
                self.assertGreater(httpd.server_address[1], 0)
                self.assertEqual(httpd.server_port, httpd.server_address[1])
                httpd.server_close()

    def test_a_name_this_computer_was_given(self):
        self.serve(bind="", names=["Town.Example", " "])
        self.assertEqual(self.call("/api/app", headers={"Host": f"town.example:{self.port}"})[0], 200)
        self.assertEqual(self.call("/api/app", headers={"Host": f"other.example:{self.port}"})[0], 403)
        self.assertEqual(self.call("/api/app", headers={"Host": f"nas.local:{self.port}"})[0], 200)       # (a home network's own kind of name needs no naming)


class Started(unittest.TestCase):
    """The program itself: where it listens, and what it says about it."""

    def start(self, *options):
        import tempfile
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
        env = dict(os.environ, HOME=tmp.name, XDG_DATA_HOME=os.path.join(tmp.name, "share"), PYTHONDONTWRITEBYTECODE="1")
        env.pop("TIINY_PEOPLE_CONTAINER", None)
        proc = subprocess.Popen([sys.executable, str(ROOT / "tiiny_people.py"), "--no-browser", "--port", str(port), "--data", os.path.join(tmp.name, "worlds"), *options],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True)
        self.addCleanup(lambda: (proc.terminate(), proc.wait(20), proc.stdout.close()))
        said = ""
        for _ in range(400):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/app", timeout=2) as r:
                    app = json.loads(r.read())
                break
            except OSError:
                time.sleep(0.05)
        else:
            self.fail("the program did not start")
        while "Press Ctrl+C" not in said:
            line = proc.stdout.readline()
            if not line:
                break
            said += line
        return port, app, said

    def reaches(self, ip, port) -> bool:
        try:
            socket.create_connection((ip, port), timeout=2).close()
            return True
        except OSError:
            return False

    def test_it_is_on_the_network_unless_told_otherwise(self):
        port, app, said = self.start()
        self.assertEqual((app["you"], app["hosted"], app["open"]), ("host", True, False))
        self.assertIn(f"  page    : http://127.0.0.1:{port}/", said)
        self.assertIn("other devices can watch there (--open: they can do everything; --local: this computer only)" if net.addresses() else "Once there is one", said)
        for ip in net.addresses()[:1]:                         # (a computer with a network: the page answers under its address, to itself as to this computer)
            self.assertIn(f"  network : http://{ip}:{port}/", said)
            try:
                with urllib.request.urlopen(f"http://{ip}:{port}/api/app", timeout=5) as r:
                    self.assertEqual(json.loads(r.read())["you"], "host")
            except OSError:                                    # (elsewhere than on Linux a firewall may keep a computer from its own network address: that says nothing about the program)
                if sys.platform.startswith("linux"):
                    raise

    @unittest.skipUnless(sys.platform.startswith("linux") and net.addresses(), "needs Linux and a network: a request is sent from one of this computer's addresses to another")
    def test_whoever_comes_from_another_address_than_the_one_asked_watches(self):
        """With real addresses and no stand-in for "far": a request that leaves from this computer's network address
        and arrives at its loopback address is what the program sees behind Docker's bridge, or from another device:
        a visitor that is neither loopback nor the address it arrived at."""
        import http.client
        port, app, said = self.start("--world", "Riverside", "--minds", "stand-in")
        def ask(method, path, body=None):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10, source_address=(net.addresses()[0], 0))
            try:
                c.request(method, path, body=json.dumps(body) if body is not None else None, headers={"Content-Type": "application/json"} if body is not None else {})
                r = c.getresponse()
                return r.status, json.loads(r.read())
            finally:
                c.close()
        st, far = ask("GET", "/api/app")
        self.assertEqual((st, far["you"], far["world"], far["addresses"]), (200, "guest", "riverside", []))
        st, got = ask("POST", "/api/pace", {"pace": 1})
        self.assertEqual((st, got.get("watching")), (403, True))
        self.assertEqual(ask("GET", "/api/frame")[0], 200)
        self.assertEqual(app["you"], "host")                       # (while this computer, asking its loopback address from it, is itself)

    def test_local_keeps_it_to_this_computer(self):
        port, app, said = self.start("--local")
        self.assertEqual((app["hosted"], app["addresses"]), (False, []))
        self.assertIn(f"  page    : http://127.0.0.1:{port}/", said)
        self.assertNotIn("network :", said)
        for ip in net.addresses()[:1]:
            self.assertFalse(self.reaches(ip, port))

    def test_open_says_what_it_hands_out(self):
        port, app, said = self.start("--open")
        self.assertEqual((app["hosted"], app["open"]), (True, True))
        self.assertIn("other devices can do everything there (no password)", said)
