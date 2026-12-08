"""A town on the real Tiiny, looked at for what version 7.0 adds: whoever watches. A copy of a world that already
exists is opened (it is given the new rules as any older world is), and the script plays whoever watches it: a deed
on each world day, and a wish granted when one waits. Before the town starts, part of it is made to believe (as if
deeds had been seen before: the script's own doing, in the copy), so that wishes and the name can come within the
minutes this runs. It runs at four times the usual speed, with quick nights and without voices.
Noted while it runs: every deed, wish and answer. At the end, from the world's own file: how often “ask whoever
watches” was among the choices and what odds it got, the wishes and thanks as the chat model wrote them, what was
said about the deeds in talks, the name the town was offered and how it voted, and how long each request took.
Only the name "Tiiny People" is sent; the town loads its own models and gives them back.
usage: realsky.py OUT MINUTES WORLD.db|WORLD.terrarium [share of the grown ones who believe, 0 to 1: 0.7] [HH:MM[+DAYS]]
HH:MM: the copy is first run on with stand-in minds, without the Tiiny, until that time of its day (to begin shortly
before the evening's assembly, say); +DAYS: and so many days further."""
import collections, json, os, shutil, signal, socket, sqlite3, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be run instead of the one being worked on)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import tiiny
out, minutes, src = sys.argv[1], float(sys.argv[2]), sys.argv[3]
share = float(sys.argv[4]) if len(sys.argv) > 4 else 0.7
begin = sys.argv[5] if len(sys.argv) > 5 else ""
PORT = 18849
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
if share > 0:                                          # some of them believe already, as if deeds had been seen on earlier days
    from town import engine, host, record
    rec = record.Record(f"{data}/{wid}.db")
    rec.engine_changed(host.RULES); rec.completed(host.RULES)
    state = rec.latest()
    host.new_land(rec, state)
    if begin:                                          # on to that time of day, with stand-in minds: the Tiiny is not asked for it
        from town import minds, runner
        town = runner.Town(rec, state, minds.Scripted(11))
        want, more = int(begin[:2]) * 60 + int(begin[3:5]), int(begin[6:] or 0) if "+" in begin else 0
        while state["tick"] % 1440 != want:
            town.turn()
        for _ in range(more * 1440):
            town.turn()
        print(f"  run on without the Tiiny to day {state['tick'] // 1440 + 1} {begin[:5]}", flush=True)
    grown = sorted(engine.grown(state, rec.rules()), key=lambda b: int(b["id"][1:]))
    for i, b in enumerate(grown):
        b["belief"] = (0.9 if i % 3 == 0 else 0.6) if i < share * len(grown) else 0.0
    state["watch"] = {"deeds": 3, "day": -1, "today": 0, "skies": [], "wishes": [], "next": 1, "name": ""}
    rec._snapshot(state)
    print(f"  made to believe: {sum(1 for b in grown if b['belief'] >= 0.5)} of the {len(grown)} grown ones ({sum(1 for b in grown if b['belief'] >= 0.8)} of them certain)", flush=True)
    rec.close()
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", wid, "--port", str(PORT), "--data", data, "--no-browser", "--local"] + (["--tiiny-config", CFG] if CFG else []),
                       stdout=open(f"{out}/sky-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=20))
def post(p, body):
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Tiiny-People": "1"}, method="POST"), timeout=30))
    except urllib.error.HTTPError as e:
        with e:
            return json.loads(e.read() or b"{}")
t0 = time.time()
stamp = lambda: f"{int(time.time() - t0) // 60:3d}:{int(time.time() - t0) % 60:02d}"
clock = lambda t: f"day {t // 1440 + 1} {t % 1440 // 60:02d}:{t % 60:02d}"
start = w = town = tiny = None
try:
    for _ in range(240):
        try: get("/api/world"); break
        except Exception: time.sleep(0.5)
    if srv.poll() is not None:
        sys.exit("the town did not start: " + open(f"{out}/sky-server.log").read()[-400:])
    w = get("/api/world")
    start = w["last"]
    print(f"  {stamp()}  opened: {w['name']}, {clock(start)}; made by an earlier version: {w.get('older')}", flush=True)
    try:
        post("/api/settings", {"voices": False})
    except Exception as e:
        print("  (voices could not be switched off:", str(e)[:120], ")", flush=True)
    print(f"  {stamp()}  speed:", post("/api/pace", {"pace": 0.5, "quick": True, "auto": False}), flush=True)
    seen, stood, did = set(), 0, {}
    while time.time() - t0 < minutes * 60:
        time.sleep(4)
        try:
            w = get("/api/world")
            sky = get("/api/sky?t=live")
        except Exception as e:
            print(f"  {stamp()}  (no answer from the town: {str(e)[:100]})", flush=True); continue
        t = w["last"]
        if w.get("paused") or w.get("why"):
            stood += 1
            if stood % 15 == 1:
                print(f"  {stamp()}  the town stands still: {w.get('why') or w.get('paused')}", flush=True)
            continue
        for e in reversed(sky.get("lately") or []):
            key = (e["t"], e["k"], e.get("bot"), e.get("deed"))
            if key not in seen:
                seen.add(key)
                print(f"  {stamp()}  {clock(e['t'])}: " + (f"a deed: {e['deed']} {e.get('what') or e.get('sign') or e.get('sky') or ''}, seen by {e.get('saw')}" + (" (in answer to a wish)" if e.get("wish") else "") if e["k"] == "deed"
                      else f"{e['bot']} asks for {e['kind']} at the {e.get('at')}" if e["k"] == "wish" else f"what {e['bot']} asked for came ({e.get('by')})" if e["k"] == "granted" else f"{e['bot']} asked for {e['kind']}: nothing came"), flush=True)
        day, minute = t // 1440, t % 1440
        if sky.get("left") and day not in did and 420 <= minute < 1140:
            waits = [x for x in sky.get("wishes") or [] if t - x["t"] >= 25]             # (a wish is granted when its words have had time to be said)
            if waits:
                r = post("/api/grant", {"wish": waits[0]["id"]})
                print(f"  {stamp()}  {clock(t)}: granting the wish of {waits[0]['bot']} for {waits[0]['kind']}: {r}", flush=True)
                if r.get("ok"): did[day] = "grant"
            elif minute >= 780 and not sky.get("wishes"):                              # nobody has asked by early afternoon: a deed of one's own, another kind each day
                deed, what = [("sign", ""), ("gift", "food"), ("rain", ""), ("gift", "wood")][day % 4]
                if sky["can"].get(deed):
                    deed, what = "sign", ""
                r = post("/api/deed", {"deed": deed, "what": what})
                print(f"  {stamp()}  {clock(t)}: a deed of its own: {deed} {what}: {r}", flush=True)
                if r.get("ok"): did[day] = deed
    w = get("/api/world")
    sky = get("/api/sky?t=live")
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

if start is not None and w and tiny is not None:
    db = sqlite3.connect(f"file:{data}/{wid}.db?mode=ro", uri=True)       # everything that happened, read from the world's own file
    ev = [json.loads(d) for (d,) in db.execute("SELECT data FROM events WHERE tick >= ? ORDER BY n", (start,))]
    asks = db.execute("SELECT tick, role, purpose, bot, seconds, prompt, answer FROM asks WHERE tick >= ? ORDER BY n", (start,)).fetchall()
    db.close()
    span = w["last"] - start
    days = span / 1440
    print(f"\n== {w['name']}: from {clock(start)} to {clock(w['last'])}: {span / 60:.1f} world hours ({days:.2f} days) in {minutes:.0f} minutes")
    deeds, wishes, came, none = ([e for e in ev if e["k"] == k] for k in ("deed", "wish", "granted", "unanswered"))
    print(f"   deeds {len(deeds)}: {[(clock(e['t']), e['deed'], e.get('what') or e.get('sign') or e.get('sky') or '', len(e.get('saw') or [])) for e in deeds]}")
    print(f"   wishes {len(wishes)}: {[(clock(e['t']), e['bot'], e['kind'], e['at']) for e in wishes]}; came {[(clock(e['t']), e['bot'], e['by']) for e in came]}; nothing came {len(none)}")
    said = [e for e in ev if e["k"] == "say" and e.get("topic") in ("a wish", "thanks for it")]
    print(f"   said aloud to whoever watches ({len(said)}):")
    for e in said: print(f"     {clock(e['t'])} {e['bot']} ({e['topic']}): {e['text'][:200]}")
    for purpose in ("wish", "thanks"):
        wrote = [(t, bot, secs, a) for t, role, p, bot, secs, prompt, a in asks if p == purpose]
        print(f"   the chat model was asked for {'a wish' if purpose == 'wish' else 'thanks'} {len(wrote)} times:", [(clock(t), bot, round(secs, 1), (a or '')[:160]) for t, bot, secs, a in wrote])
    choices = [(t, bot, prompt, answer) for t, role, p, bot, secs, prompt, answer in asks if p == "choice"]
    with_wish, odds_wish, first = 0, [], 0
    for t, bot, prompt, answer in choices:
        if ", aloud, at the shrine" not in prompt and ", aloud, by the fire" not in prompt:
            continue
        with_wish += 1
        try: odds = json.loads(answer).get("q") or {}
        except Exception: odds = {}
        if "wish" in odds:
            odds_wish.append(odds["wish"]); first += max(odds, key=odds.get) == "wish"
    told = sum(1 for _, _, prompt, _ in choices if "watches over the town" in prompt)
    print(f"   choices asked of the decision model: {len(choices)}; told what the one who chooses makes of whoever watches: {told}; with a wish among the kinds: {with_wish}"
          + (f"; the odds it got: average {sum(odds_wish) / len(odds_wish):.3f}, from {min(odds_wish):.3f} to {max(odds_wish):.3f}; best of all {first} times" if odds_wish else ""))
    chose = collections.Counter(e["intent"].split(":")[0] for e in ev if e["k"] == "choose")
    print(f"   chosen: {dict(chose.most_common(14))}")
    about = [e for e in ev if e["k"] == "say" and e.get("topic") in ("a wonder", "a wish") and e.get("to") and e.get("to") != "all"]
    print(f"   talks about it begun: {len(about)}")
    lines = [e for e in ev if e["k"] == "say" and e.get("to") and e.get("to") != "all"]
    for first_line in about[:6]:
        pair = {first_line["bot"], first_line.get("to")}
        talk = [e for e in lines if {e["bot"], e.get("to")} == pair and 0 <= e["t"] - first_line["t"] <= 40]
        print(f"     {clock(first_line['t'])} ({first_line['topic']}):")
        for e in talk[:5]: print(f"        {e['bot']}: {e['text'][:190]}")
    customs = [e for e in ev if e["k"] == "custom"]
    for e in customs:
        what = f"to give up {e['drop']}" if e.get("drop") else e.get("law") or "of its own making"
        print(f"   proposed {clock(e['t'])}: {what}: “{e['text']}” | {'TAKEN UP' if e['kept'] and not e.get('drop') else 'GIVEN UP' if e['kept'] else 'no'} {e['yes']}:{e['no']}" + (f" | name: {e['name']}" if e.get("name") else ""))
    named = [(clock(t), bot, round(secs, 1), a) for t, role, p, bot, secs, prompt, a in asks if p == "name" and "call whoever watches over the town" in prompt]
    print("   asked for a name for whoever watches:", named)
    print(f"   now: {sky.get('believers')} believe; the town calls whoever watches: {sky.get('name') or '(no name)'}; shrine: {sky.get('shrine')}; customs about it: {[c['key'] for c in sky.get('customs') or []]}")
    print("   what they make of it now:", {k: len(v) for k, v in (sky.get("minds") or {}).items()})
    times = collections.defaultdict(list)
    for t, role, purpose, bot, secs, prompt, answer in asks: times[(role, purpose)].append(secs)
    print("   seconds a request (median, slowest, how many):", {f"{r}/{p}": (round(sorted(s)[len(s) // 2], 2), round(max(s), 1), len(s)) for (r, p), s in sorted(times.items())})
    lens = [len(p) for t, role, purpose, bot, secs, p, a in asks if purpose == "choice"]
    if lens: print(f"   what the decision model is told for a choice: {sorted(lens)[len(lens) // 2]} characters at the median ({min(lens)} to {max(lens)})")
    print("   refused:", dict(collections.Counter(e["intent"].split(":")[0] for e in ev if e["k"] == "refused")), "| died:", [(e["name"], e["why"]) for e in ev if e["k"] == "died"])
    print("   the town's models:", {k: tiny.get(k) for k in ("chat_s", "decision_s", "chats", "decisions", "hour", "budget")})
    print("server log, last lines:\n" + "".join(open(f"{out}/sky-server.log").readlines()[-7:]))
