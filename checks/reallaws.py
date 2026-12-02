"""A town on the real Tiiny, looked at for what version 5.3 adds: customs that count. A copy of a world that already
exists (so that it has evenings with an assembly from the first day on) is opened and run at four times the usual
speed, with quick nights and without voices. Noted while it runs: every assembly and what became of it. At the end,
from the world's own file: which customs were on offer to each proposer and what odds the decision model gave them,
the proposer's words (its own, or the catalogue's plain ones), the votes, what a few called out, what the town keeps
now, how long each kind of request took, and how the day of rest and the evenings went (what was chosen then).
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: reallaws.py OUT MINUTES WORLD.db|WORLD.terrarium"""
import collections, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
out, minutes, src = sys.argv[1], float(sys.argv[2]), sys.argv[3]
PORT = 18847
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
if os.environ.get("KEEP"):                             # KEEP=restday,dusk: the town has these customs from the start (everyone was for them), to see them lived with
    from town import engine, host, record, runner
    rec = record.Record(f"{data}/{wid}.db")
    rec.engine_changed(host.RULES); rec.completed(host.RULES)
    state = rec.latest()
    host.new_land(rec, state)
    class Nobody:
        def pending(self, state, rules): return []
    town = runner.Town(rec, state, Nobody())
    town.rules["since"] = dict(town.rules.get("since") or {}, laws=0)
    ids = sorted(state["bots"], key=lambda k: int(k[1:]))
    got = town.apply([{"bot": ids[i % len(ids)], "custom": "", "law": key, "yes": ids, "no": []} for i, key in enumerate(os.environ["KEEP"].split(","))])
    print("  kept from the start:", [(e.get("law"), e.get("kept"), e.get("text")) for e in got if e["k"] == "custom"], "| the town now keeps", sorted(state.get("laws") or {}), flush=True)
    with rec.lock:
        rec.db.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (json.dumps(town.rules),))
        rec.db.commit()
    rec.close()
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", wid, "--port", str(PORT), "--data", data, "--no-browser"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/laws-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST"), timeout=30))
t0 = time.time()
stamp = lambda: f"{int(time.time() - t0) // 60:3d}:{int(time.time() - t0) % 60:02d}"
clock = lambda t: f"day {t // 1440 + 1} {t % 1440 // 60:02d}:{t % 60:02d}"
start = None
try:
    for _ in range(240):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if srv.poll() is not None:
        sys.exit("the town did not start: " + open(f"{out}/laws-server.log").read()[-400:])
    w = get("/api/world")
    start = w["last"]
    print(f"  {stamp()}  opened: {w['name']}, {clock(start)}; made by an earlier version: {w.get('older')}", flush=True)
    try:
        post("/api/settings", {"voices": False})
    except Exception as e:
        print("  (voices could not be switched off:", str(e)[:120], ")", flush=True)
    print(f"  {stamp()}  speed:", post("/api/pace", {"pace": 0.5, "quick": True, "auto": False}), flush=True)
    told, last_day, stood = set(), -1, 0
    while time.time() - t0 < minutes * 60:
        time.sleep(4)
        try:
            w = get("/api/world")
            town = get("/api/town?t=live")
        except Exception as e:
            print(f"  {stamp()}  (no answer from the town: {str(e)[:100]})", flush=True); continue
        t = w["last"]
        if w.get("paused") or w.get("why"):
            stood += 1
            if stood % 15 == 1:
                print(f"  {stamp()}  the town stands still: {w.get('why') or w.get('paused')}", flush=True)
        if t // 1440 != last_day:
            last_day = t // 1440
            print(f"  {stamp()}  {clock(t)}: {sum(len(h['who']) for h in town.get('homes') or [])} inhabitants; customs that count: "
                  f"{[c['key'] for c in town.get('laws') or []]}; of their own making: {len(town.get('customs') or [])}", flush=True)
        for c in town.get("laws") or []:
            if c["key"] not in told:
                told.add(c["key"])
                print(f"  {stamp()}  {clock(t)}: the town keeps “{c['text']}” ({c['key']}) from {clock(c['t'])} on", flush=True)
    w = get("/api/world")
    town = get("/api/town?t=live")
    tiny = get("/api/tiiny")
finally:
    try: print("\nat work on the Tiiny just now:", dev.in_use(), flush=True)
    except Exception as e: print("(could not ask who is at work:", e, ")")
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
        if left:                                       # the town could not give its models back when it stopped: done here, unless someone is at work with them
            time.sleep(5)
            busy = dev.in_use()
            for m in left:
                if m not in busy and not dev.others_busy():
                    try: dev.unload(m); print("  (given back here:", m.split("/")[-1], ")", flush=True)
                    except Exception as e: print("  (could not unload", m, e, ")", flush=True)
            time.sleep(3)
            after, _ = dev.running()
        print("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before), flush=True)

if start is not None:
    db = sqlite3.connect(f"file:{data}/{wid}.db?mode=ro", uri=True)       # everything that happened, read from the world's own file
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events WHERE tick >= ? ORDER BY n", (start,))]
    asks = db.execute("SELECT tick, role, purpose, bot, seconds, prompt, answer FROM asks WHERE tick >= ? ORDER BY n", (start,)).fetchall()
    used = db.execute("SELECT purpose, SUM(n), ROUND(SUM(seconds), 1), SUM(written) FROM usage GROUP BY purpose ORDER BY 2 DESC").fetchall()
    db.close()
    span = w["last"] - start
    days = span / 1440
    print(f"\n== {w['name']}: from {clock(start)} to {clock(w['last'])}: {span / 60:.1f} world hours ({days:.2f} days) in {minutes:.0f} minutes ({minutes / max(0.01, days):.1f} minutes a world day)")
    bell = [e for e in ev if e["k"] == "bell"]
    held = [e for e in ev if e["k"] == "assembly"]
    feasts = [e for e in ev if e["k"] == "feast"]
    customs = [e for e in ev if e["k"] == "custom"]
    print(f"   the bell rang {len(bell)} times; assemblies held {len(held)}; feasts {[(clock(e['t']), e['name']) for e in feasts]}; strangers asked {sum(1 for e in held if e.get('stranger'))}; called to have it out {sum(1 for e in held if e.get('dispute'))}")
    print(f"   proposals: {len(customs)}: of the catalogue {sum(1 for e in customs if e.get('law'))} (taken up {sum(1 for e in customs if e.get('law') and e['kept'])}), to give one up {sum(1 for e in customs if e.get('drop'))} "
          f"(given up {sum(1 for e in customs if e.get('drop') and e['kept'])}), of their own making {sum(1 for e in customs if not e.get('law') and not e.get('drop'))} (taken up {sum(1 for e in customs if not e.get('law') and not e.get('drop') and e['kept'])})")
    for e in customs:
        what = f"to give up {e['drop']}" if e.get("drop") else e.get("law") or "of its own making"
        print(f"     {clock(e['t'])}: {what}: “{e['text']}” | {'TAKEN UP' if e['kept'] and not e.get('drop') else 'GIVEN UP' if e['kept'] else 'no'} {e['yes']}:{e['no']}" + (f" | {e['does']}" if e.get("does") else ""))
    proposed = [(t, bot, secs, prompt, answer) for t, role, purpose, bot, secs, prompt, answer in asks if purpose == "propose"]
    print(f"   asked which custom {len(proposed)} times (the decision model):")
    for t, bot, secs, prompt, answer in proposed:
        crit = [line.strip()[2:] for line in prompt.split("\n") if line.strip().startswith("- ")]
        try: odds = json.loads(answer).get("q") or {}
        except Exception: odds = {}
        print(f"     {clock(t)} ({secs:.1f} s): odds {json.dumps({k: round(v, 2) for k, v in sorted(odds.items(), key=lambda kv: -kv[1])})}")
        for c in crit: print(f"          - {c[:150]}")
    words = [(t, bot, secs, answer) for t, role, purpose, bot, secs, prompt, answer in asks if purpose == "custom"]
    print("   the proposers' words as the chat model wrote them:", [(clock(t), round(secs, 1), a[:140]) for t, bot, secs, a in words])
    votes = [(t, secs, prompt, answer) for t, role, purpose, bot, secs, prompt, answer in asks if purpose == "vote"]
    with_does = sum(1 for _, _, p, _ in votes if "It would mean this:" in p or "Until now:" in p)
    yes = []
    for _, _, p, a in votes:
        try: yes.append(json.loads(a)["q"].get("yes"))
        except Exception: pass
    yes = [y for y in yes if isinstance(y, (int, float))]
    print(f"   votes asked: {len(votes)}, of which told what the custom would change: {with_does}; yes-odds: " + (f"average {sum(yes) / len(yes):.2f}, from {min(yes):.2f} to {max(yes):.2f}" if yes else "none"))
    loud = [e for e in ev if e["k"] == "say" and e.get("to") == "all"]
    print(f"   said aloud at the assemblies ({len(loud)} lines):")
    for e in loud[:40]: print(f"     {clock(e['t'])} {e.get('bot')}: {e['text'][:170]}")
    print("   the town keeps now:", [(c["key"], c["text"], c.get("colour", "")) for c in town.get("laws") or []], "| of their own making:", town.get("customs"))
    chose = [e for e in ev if e["k"] == "choose"]
    rest = [e for e in chose if (e["t"] // 1440) % 5 == 4 and 360 <= e["t"] % 1440 < 1200]       # (on every fifth day, by day: what is chosen on a day of rest, in a town that keeps one)
    other = [e for e in chose if (e["t"] // 1440) % 5 != 4 and 360 <= e["t"] % 1440 < 1200]
    late = [e for e in chose if e["t"] % 1440 >= 1200]
    by_kind = lambda es: dict(collections.Counter(e["intent"].split(":")[0] for e in es).most_common(10))
    print(f"   choices: {len(chose)} ({len(chose) / max(0.01, days):.0f} a world day); after eight in the evening: {by_kind(late)}")
    print(f"   by day on every fifth day ({len(rest)} choices): {by_kind(rest)} | by day on the other days ({len(other)}): {by_kind(other)}")
    plans = [e for e in ev if e["k"] == "plan" and (e["t"] // 1440) % 5 == 4]
    print("   plans made on a fifth day:", [e["text"][:110] for e in plans][:10])
    refused = collections.Counter(e["intent"].split(":")[0] for e in ev if e["k"] == "refused")
    print("   refused:", dict(refused), "| died:", [(e["name"], e["why"]) for e in ev if e["k"] == "died"], "| born:", [e["name"] for e in ev if e["k"] == "born"])
    times = collections.defaultdict(list)
    for t, role, purpose, bot, secs, prompt, answer in asks: times[(role, purpose)].append(secs)
    print("   seconds a request (median, slowest, how many):", {f"{r}/{p}": (round(sorted(s)[len(s) // 2], 2), round(max(s), 1), len(s)) for (r, p), s in sorted(times.items())})
    lens = [len(p) for t, role, purpose, bot, secs, p, a in asks if purpose == "choice"]
    if lens: print(f"   what the decision model is told for a choice: {sorted(lens)[len(lens) // 2]} characters at the median ({min(lens)} to {max(lens)})")
    print("   asked of the models since the world began (purpose, how often, seconds, tokens written):", used[:14])
    print("   the town's models:", {k: tiny.get(k) for k in ("chat_s", "decision_s", "chats", "decisions", "hour", "budget")})
    print("server log, last lines:\n" + "".join(open(f"{out}/laws-server.log").readlines()[-7:]))
