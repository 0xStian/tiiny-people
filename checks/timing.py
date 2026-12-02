"""How long the page's requests take on a world: a copy is opened with stand-in minds and asked like the page asks."""
import json, os, shutil, sys, tempfile, threading, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.dont_write_bytecode = True
from town import host as hosts, server
src = sys.argv[1]
tmp = tempfile.mkdtemp(dir="."); shutil.copy(src, os.path.join(tmp, os.path.basename(src)))
h = hosts.Host(tmp, os.path.join(tmp, "none.json"), minds="stand-in", pace=30)
live = h.open(h.ids()[0])
httpd = server.serve(h, 0); threading.Thread(target=httpd.serve_forever, daemon=True).start()
port = httpd.server_address[1]
def get(p):
    t0 = time.time(); data = urllib.request.urlopen(f"http://127.0.0.1:{port}{p}", timeout=120).read(); return time.time() - t0, len(data), json.loads(data)
t, n, w = get("/api/world"); last, day = w["last"], w["day"]
bots = get("/api/frame")[2]["bots"]; b = bots[0]["id"]
print(f"{os.path.basename(src)}: {os.path.getsize(src) / 1e6:.1f} MB, {last // day + 1} world days, {len(bots)} inhabitants")
for name, path in (("world", "/api/world"), ("frame (now)", "/api/frame?nodes=1"), ("frame (a past moment)", f"/api/frame?nodes=1&t={last - 3333}"), ("town", "/api/town"), ("town (past)", f"/api/town?t={last - 3333}"),
                   ("story (today)", f"/api/story?from={last - last % day}&to={last}&now={last}"), ("story (yesterday)", f"/api/story?from={last - last % day - day}&to={last - last % day - 1}&now={last}"),
                   ("pins", "/api/pins"), ("history", "/api/history"), ("a card", f"/api/bot?id={b}"), ("its diary", f"/api/bot?id={b}&part=diary"), ("its talks", f"/api/bot?id={b}&part=talks"),
                   ("its life", f"/api/bot?id={b}&part=life"), ("its mind", f"/api/bot?id={b}&part=mind"), ("tiiny", "/api/tiiny"), ("60 frames of the past", f"/api/frames?from={last - 5000}&n=60&every=5")):
    times = []
    for _ in range(3):
        t, n, _ = get(path); times.append(t)
    print(f"   {name:24} {min(times) * 1000:7.0f} ms (slowest of three {max(times) * 1000:5.0f} ms), {n / 1024:7.1f} KB")
h.close(); httpd.shutdown(); shutil.rmtree(tmp, ignore_errors=True)
