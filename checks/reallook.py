"""On the real Tiiny: does the Tiiny tab's look at the device ever come back empty while a town runs? Polls it every
second for some minutes and says why whenever it does. Only "Tiiny People" is sent; the town unloads what it loaded."""
import os
import json, subprocess, sys, time, urllib.request, shutil, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.dont_write_bytecode = True
from town import tiiny
out, minutes = sys.argv[1], float(sys.argv[2]); PORT = 18814
dev = tiiny.Device(); before = dev.running()
print("before:", [m.split("/")[-1] for m in before[0]], before[1])
shutil.rmtree(f"{out}/kw", ignore_errors=True)
srv = subprocess.Popen([sys.executable, "-B", os.path.join(os.environ.get("TIINY_PEOPLE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tiiny_people.py"), "--world", "Lookrun", "--seed", "21", "--port", str(PORT), "--pace", "0.3", "--data", f"{out}/kw"],
                       stdout=open(f"{out}/look-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=30))
seen, whys, slow = collections.Counter(), collections.Counter(), []
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    t0 = time.time()
    while time.time() - t0 < minutes * 60:
        t1 = time.time()
        try:
            t = get("/api/tiiny")
        except Exception as e:
            seen[f"the page's request failed: {e!r}"[:90]] += 1; time.sleep(1); continue
        took = time.time() - t1
        if took > 2: slow.append(round(took, 1))
        look = t["look"]
        if not look["reachable"]:
            seen["not reachable"] += 1; whys[(look["kind"], look["why"][:110], round(time.time() - t0))] += 1
        elif not look["models"]:
            seen["reachable but no models"] += 1
        else:
            seen["fine: " + str(len(look["models"])) + " models, memory " + ("there" if look["memory"] else "missing") + ", name " + ("there" if look["device"].get("name") else "missing") + ", count " + ("there" if look["count"] else "missing")] += 1
        time.sleep(1)
    w = get("/api/world")
    print(f"ran {minutes} min to tick {w['last']}; looks: {dict(seen)}")
    for k, n in whys.items(): print("   why:", k, "x", n)
    print("   looks that took over 2 s:", slow[:20])
finally:
    srv.terminate()
    try: srv.wait(60)
    except Exception: srv.kill()
    time.sleep(3)
    after = dev.running()
    log = open(f"{out}/look-server.log").read()
    print("after:", [m.split("/")[-1] for m in after[0]], after[1], "| as found:", sorted(after[0]) == sorted(before[0]), "| tracebacks:", log.count("Traceback"))
