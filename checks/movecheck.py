"""How smoothly the inhabitants move at four times the usual speed, with a stand-in Tiiny that takes as long over a
choice as a real one (0.69 s). The page's drawn positions are sampled every animation frame; the same stream of
moments is also run through the way the page moved them before (one glide per tick), for comparison.
usage: movecheck.py OUT [SECONDS]"""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from playwright.sync_api import sync_playwright
out = sys.argv[1]; secs = int(sys.argv[2]) if len(sys.argv) > 2 else 60; PORT = 18791
os.makedirs(out, exist_ok=True)
fake = FakeTiiny(running=())
fake.lean = {"company": 2, "wood": 3, "stone": 2, "build": 5, "work": 6, "explore": 2, "idle": 0.3, "sleep": 0.4}
fake.delay = {"/v1/systemone": 0.69, "/v1/chat/completions": 2.5}
cfg = fake.config(out)
shutil.rmtree(f"{out}/mv", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "move", "--seed", "21", "--port", str(PORT), "--pace", "0.5", "--data", f"{out}/mv", "--tiiny-config", cfg, "--no-browser"],
                       stdout=open(f"{out}/move-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
errs = []
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    t0 = time.time()
    while time.time() - t0 < 120 and (get("/api/world").get("paused") or get("/api/world")["last"] < 380):
        time.sleep(1)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(4000)
        pg.evaluate("""() => Promise.all([import('/static/js/world.js'), import('/static/js/util.js')]).then(([w, u]) => {
            window.rec = {draws: [], arrivals: []};
            u.bus.on('frame', () => { const f = u.A.cur; window.rec.arrivals.push([performance.now(), f.t, f.bots.map(b => [b.id, b.x, b.y, b.moving ? 1 : 0])]); });
            const tick = () => { const row = [performance.now()]; for (const id in w.drawn) row.push([id, w.drawn[id][0], w.drawn[id][1]]); window.rec.draws.push(row); requestAnimationFrame(tick); };
            requestAnimationFrame(tick);
        })""")
        pg.wait_for_timeout(secs * 1000)
        rec = pg.evaluate("() => window.rec")
        pg.screenshot(path=f"{out}/move.png")
        # Settings says how long they wait for a choice, in the town's own minutes (6.1)
        pg.click("#dock .btn[data-card='settings']"); pg.wait_for_timeout(1600)
        runs_line = pg.inner_text("#runs")
        waited = get("/api/world").get("choices")
        b.close()
finally:
    srv.terminate()
    try: srv.wait(15)
    except Exception: srv.kill()
    fake.close()

# -- the page as it draws now
def steps(draws):
    """Per inhabitant, how far it moved between two drawings (tiles), with the time between them."""
    last, out_ = {}, []
    for row in draws:
        ms = row[0]
        for bid, x, y in row[1:]:
            if bid in last:
                lx, ly, lms = last[bid]
                out_.append((((x - lx) ** 2 + (y - ly) ** 2) ** 0.5, ms - lms, bid, ms))
            last[bid] = (x, y, ms)
    return out_

def report(name, st, moving_share=None):
    d = sorted(s[0] for s in st)
    n = len(d)
    jumps = sum(1 for x in d if x > 0.5)
    print(f"{name}: {n} moves between drawings; the largest {d[-1]:.2f} tiles, 999 in 1000 are under {d[int(n * 0.999)]:.3f}; jumps of more than half a tile: {jumps}")
    return d[-1], jumps

import re
m = re.search(r"waits (about a world minute|\d+ world minutes) for the next choice \(([\d.]+) s; one in ten over ([\d.]+) s\): the Tiiny answers (\d+) choices a minute", runs_line)
print(("PASS" if m and waited and waited["n"] > 20 and 0.3 < waited["median"] < 6 else "FAIL") + " Settings says how long they wait for a choice:", m.group(0) if m else runs_line[-260:], "|", waited)
new = steps(rec["draws"])
arr = rec["arrivals"]
gaps = sorted(b[0] - a[0] for a, b in zip(arr, arr[1:]) if b[1] != a[1])
print(f"{len(arr)} moments arrived in {secs} s; between two ticks: shortest {gaps[0]:.0f} ms, median {gaps[len(gaps) // 2]:.0f} ms, longest {gaps[-1]:.0f} ms (a tick is 500 ms at this speed)")
worst_new, jumps_new = report("as the page draws now ", new)

# -- the same moments, moved the old way: each new moment starts a glide of one tick's length from where the last moment had everyone
old_draws, spt = [], 500.0
ticks = [a for i, a in enumerate(arr) if i == 0 or a[1] != arr[i - 1][1]]
t = ticks[0][0]
end = ticks[-1][0]
i = 0
while t < end:
    while i + 1 < len(ticks) and ticks[i + 1][0] <= t:
        i += 1
    cur = {b[0]: (b[1], b[2]) for b in ticks[i][2]}
    prev = {b[0]: (b[1], b[2]) for b in ticks[i - 1][2]} if i and abs(ticks[i][1] - ticks[i - 1][1]) <= 5 else cur
    k = min(1.0, (t - ticks[i][0]) / spt)
    old_draws.append([t] + [[bid, prev.get(bid, p)[0] + (p[0] - prev.get(bid, p)[0]) * k, prev.get(bid, p)[1] + (p[1] - prev.get(bid, p)[1]) * k] for bid, p in cur.items()])
    t += 1000 / 60
worst_old, jumps_old = report("as the page drew before", steps(old_draws))

# -- standing still in the middle of a walk: a walker that doesn't move for a quarter of a second or more
def stalls(draws, ticks):
    walking = {}
    j = 0
    out_ = 0
    still = {}
    last = {}
    for row in draws:
        ms = row[0]
        while j + 1 < len(ticks) and ticks[j + 1][0] <= ms:
            j += 1
        mv = {b[0]: b[3] for b in ticks[j][2]}
        for bid, x, y in row[1:]:
            if bid in last and mv.get(bid):
                if abs(x - last[bid][0]) + abs(y - last[bid][1]) < 0.0005:
                    still[bid] = still.get(bid, 0) + (ms - last[bid][2])
                    if still[bid] >= 250 and not still.get((bid, "counted")):
                        out_ += 1; still[(bid, "counted")] = True
                else:
                    still[bid] = 0; still[(bid, "counted")] = False
            last[bid] = (x, y, ms)
    return out_
print(f"a walker standing still for a quarter of a second or more, in mid-walk: now {stalls(rec['draws'], ticks)}, before {stalls(old_draws, ticks)}")
print("page errors:", errs or "none")
ok = jumps_new == 0 and worst_new < 0.5 and not errs
print("PASS" if ok else "FAIL", "no jump of half a tile or more, no page errors")
sys.exit(0 if ok else 1)
