"""A grown town on the real Tiiny, looked at for what version 6.1 changes: a copy of a world that already exists is
run at four times the usual speed, with the chat model it was run with before. From the world's own file, for the
stretch of this run and for the same hours of the day before it: how long each inhabitant stood between
finishing one thing and being given the next, how many chosen talks the world refused, how fast the world itself
went, how long a choice took and how busy the decision model was; and whether anyone was asked to raise a child, what
the answer was, and what odds the choice got.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realload.py OUT MINUTES WORLD.db|WORLD.terrarium|WORLD.tiinypeople [CHAT_MODEL]      (AUTO=1: the town chooses its own speed)"""
import collections, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.error, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
out, minutes, src = sys.argv[1], float(sys.argv[2]), sys.argv[3]
CHAT = sys.argv[4] if len(sys.argv) > 4 else ""
PORT = 18857
os.makedirs(out, exist_ok=True)
CFG = os.environ.get("TIINY_CONFIG")                   # (a stand-in's, to try the script itself)
dev = tiiny.Device(CFG or tiiny.CONFIG)
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| others at work:", busy, flush=True)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
with socket.socket() as probe:
    if probe.connect_ex(("127.0.0.1", PORT)) == 0:
        sys.exit(f"something already answers on port {PORT}: an earlier town of this script is still running")
wid = os.path.splitext(os.path.basename(src))[0].split("-day")[0]
data = f"{out}/tw"
shutil.rmtree(data, ignore_errors=True); os.makedirs(data)
shutil.copy(src, f"{data}/{wid}.db")
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", wid, "--port", str(PORT), "--data", data, "--no-browser"] + (["--chat-model", CHAT] if CHAT else []) + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/load-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
def post(p, body, timeout=60):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        with e: return dict(json.loads(e.read() or b"{}"), status=e.code)
t0 = time.time()
stamp = lambda: f"{int(time.time() - t0) // 60:3d}:{int(time.time() - t0) % 60:02d}"
clock = lambda t: f"day {t // 1440 + 1} {t % 1440 // 60:02d}:{t % 60:02d}"
start = began = None
seen = []
try:
    for _ in range(240):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if srv.poll() is not None:
        sys.exit("the town did not start: " + open(f"{out}/load-server.log").read()[-400:])
    w = get("/api/world")
    start = w["last"]
    print(f"  {stamp()}  opened: {w['name']}, {clock(start)}; models: {(w.get('tiiny') or {}).get('models')}", flush=True)
    AUTO = bool(os.environ.get("AUTO"))                # (AUTO=1: the town chooses its own speed, and eases off where the Tiiny cannot keep up)
    print(f"  {stamp()}  speed:", post("/api/pace", {"pace": 0.5, "quick": True, "auto": AUTO}), flush=True)
    last_day = -1
    while time.time() - t0 < minutes * 60:
        time.sleep(10)
        try: w = get("/api/world")
        except Exception as e:
            print(f"  {stamp()}  (no answer from the town: {str(e)[:100]})", flush=True); continue
        t = w["last"]
        if began is None and not w.get("paused") and t > start: began = (time.time(), t)
        if w.get("choices") and w["choices"].get("n"): seen.append((time.time() - t0, t, w["choices"], w.get("brisk") or w.get("seconds_per_tick"), bool(w.get("passing"))))
        if t // 720 != last_day:
            last_day = t // 720
            print(f"  {stamp()}  {clock(t)}: paused: {w.get('paused')} {w.get('why', '')[:70]} | its pace between scenes: {w.get('brisk')} | waiting for choices, as the town counts it: {w.get('choices')}", flush=True)
    w = get("/api/world"); ended = (time.time(), w["last"])
    names = {b["id"]: b["name"] for b in get("/api/frame")["bots"]}
finally:
    try: print("\nat work on the Tiiny just now:", dev.in_use(), flush=True)
    except Exception as e: print("(could not ask who is at work:", str(e)[:100], ")")
    if srv.poll() is None:
        srv.send_signal(signal.SIGINT)
        try: srv.wait(240)
        except Exception: print("the town did not stop in four minutes: stopped by force"); srv.kill()
    time.sleep(3)
    after = None
    for attempt in range(40):                          # (the Tiiny may not answer at once: this computer may have slept while the town ran. Asked again for two minutes)
        try:
            after, _ = dev.running(); break
        except Exception as e:
            if attempt == 0: print("(the Tiiny does not answer yet:", str(e)[:100], ": asking again for a while)", flush=True)
            time.sleep(3)
    if after is None:
        print("THE TIINY DID NOT ANSWER: what this town loaded may still be loaded there. Look again, and unload it.", flush=True)
    else:
        left = [m for m in after if m not in before]
        if left:
            time.sleep(5)
            busy = dev.in_use()
            for m in left:
                if m not in busy and not dev.others_busy():
                    try: dev.unload(m); print("  (given back here:", m.split("/")[-1], ")", flush=True)
                    except Exception as e: print("  (could not unload", m, e, ")", flush=True)
            time.sleep(3)
            after, _ = dev.running()
        print("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before), flush=True)

def stretch(db, a, b):
    """What a stretch of the world's record says about waiting and refusing."""
    last, gaps, chosen, refused = {}, [], collections.Counter(), collections.Counter()
    for tick, kind, bot, d in db.execute("SELECT tick, kind, bot, data FROM events WHERE kind IN ('done', 'choose', 'refused') AND tick >= ? AND tick < ? ORDER BY n", (a, b)):
        if kind == "done": last[bot] = tick
        else:
            what = json.loads(d)["intent"].split(":")[0]
            (chosen if kind == "choose" else refused)[what] += 1
            if kind == "choose" and bot in last:
                g = tick - last.pop(bot)
                if 0 <= g <= 240: gaps.append(g)
    gaps.sort()
    n, r = sum(chosen.values()), sum(refused.values())
    talks = chosen["talk"] + refused["talk"]
    return (f"{n} choices carried out ({n / max(0.01, (b - a) / 1440):.0f} a world day); stood between two tasks: {gaps[len(gaps) // 2] if gaps else '-'} world minutes at the median, one in four over "
            f"{gaps[len(gaps) * 3 // 4] if gaps else '-'}, one in ten over {gaps[int(len(gaps) * 0.9)] if gaps else '-'} ({len(gaps)} times); chosen talks refused: {refused['talk']} of {talks}"
            + (f" ({100 * refused['talk'] / talks:.0f}%)" if talks else "") + f"; everything else refused: {r - refused['talk']} of {n + r - talks}")

if start is not None:
    db = sqlite3.connect(f"file:{data}/{wid}.db?mode=ro", uri=True)
    span = ended[1] - start
    print(f"\n== {wid}: from {clock(start)} to {clock(ended[1])}: {span / 60:.1f} world hours ({span / 1440:.2f} days) in {minutes:.0f} minutes")
    if began: print(f"   the world took {(ended[0] - began[0]) / max(1, ended[1] - began[1]):.2f} s a world minute once its models were loaded (set 0.50{', or what the town chose: Auto' if os.environ.get('AUTO') else ''})")
    paces = sorted(x[3] for x in seen if x[3] and not x[4])
    if paces and os.environ.get("AUTO"): print(f"   the pace the town chose between scenes, while awake ({len(paces)} looks): {paces[len(paces) // 2]:.2f} s a world minute at the median ({2 / paces[len(paces) // 2]:.1f}x), {paces[0]:.2f} to {paces[-1]:.2f}")
    print("   this run   :", stretch(db, start, ended[1] + 1))
    days = -(-span // 1440)
    print(f"   the same hours {'the day' if days == 1 else str(days) + ' days'} before:", stretch(db, start - days * 1440, start - days * 1440 + span), "(as it was recorded, by the version that ran it then)")
    asks = db.execute("SELECT at, tick, role, model, purpose, seconds, prompt, answer FROM asks WHERE at >= ? ORDER BY n", (t0,)).fetchall()
    times, busy = collections.defaultdict(list), collections.Counter()
    for at, t, role, model, purpose, secs, p, a in asks:
        times[(role, model.split("/")[-1], purpose)].append(secs); busy[role] += secs
    wall = (asks[-1][0] - asks[0][0]) if len(asks) > 1 else 1
    print("   seconds a request (median, slowest, how many):", {f"{r}/{m}/{p}": (round(sorted(s)[len(s) // 2], 2), round(max(s), 1), len(s)) for (r, m, p), s in sorted(times.items()) if len(s) >= 5})
    print(f"   the models were at work: decision {100 * busy['decision'] / wall:.0f}% of the time, chat {100 * busy['chat'] / wall:.0f}% (their requests' seconds over {wall:.0f} s; two decisions may overlap)")
    if seen:
        m = sorted(x[2]["median"] for x in seen); s = sorted(x[2]["slow"] for x in seen)
        print(f"   as the town itself counted it while it ran ({len(seen)} looks): waiting for a choice {m[len(m) // 2]:.1f} s at the median of the looks (the worst look {m[-1]:.1f} s); one in ten over {s[len(s) // 2]:.1f} s; answered {sorted(x[2]['a_minute'] for x in seen)[len(seen) // 2]:.0f} a minute")
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events WHERE tick >= ? AND kind IN ('choose', 'declined', 'born', 'pair', 'refused') ORDER BY n", (start,))]
    raised = [e for e in ev if e["k"] == "choose" and e["intent"].startswith("raise:")]
    print(f"   children: asked and said yes {len(raised)} times {[(clock(e['t']), names.get(e['bot'], e['bot']), names.get(e['intent'].split(':')[1], '?'), (e.get('odds') or {}).get('yes')) for e in raised]}; "
          f"asked and turned down {[(clock(e['t']), names.get(e['bot'], e['bot']), names.get(e['by'], '?')) for e in ev if e['k'] == 'declined']}; born {sum(1 for e in ev if e['k'] == 'born')}; refused {sum(1 for e in ev if e['k'] == 'refused' and e['intent'].startswith('raise:'))}")
    fam, offered = [], 0
    for at, t, role, model, purpose, secs, p, a in asks:
        if purpose == "choice" and "raise a child together with" in (p or ""):
            offered += 1
            try: fam.append(json.loads(a)["q"].get("family", 0.0))
            except Exception: pass
    fam.sort()
    n_choice = sum(1 for x in asks if x[4] == "choice")
    print(f"   to raise a child was among the choices {offered} times of {n_choice}" + (f"; the odds it got: {fam[len(fam) // 2]:.3f} at the median, {fam[-1]:.3f} at the most, {sum(1 for f in fam if f >= 0.04)} at 0.04 or more" if fam else ""))
    log = open(f"{out}/load-server.log").read()
    print("   errors in the town's own log:", log.count("Traceback"), "| its last lines:\n" + "".join(log.splitlines(True)[-3:]))
    db.close()
