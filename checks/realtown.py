"""A town on the real Tiiny for a while, without a page, and then what the models wrote in it: how often a line reuses
words its speaker has used before, what the talks were about, who quarrelled. Only the name "Tiiny People" is sent; the
town loads its own models and gives them back. With "voices" the town speaks, as if someone listened, and at the end
three inhabitants' lines are kept as sound (OUT/voices): the same voice every time?
usage: realtown.py OUT MINUTES [BOTS] [SEASON] [voices]"""
import sys, os, json, time, signal, subprocess, sqlite3, collections, re, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
from town import host, tiiny, record

out, minutes = sys.argv[1], float(sys.argv[2])
bots = int(sys.argv[3]) if len(sys.argv) > 3 else 8
season = sys.argv[4] if len(sys.argv) > 4 else "autumn"
voices = "voices" in sys.argv[5:]
os.makedirs(out, exist_ok=True)
dev = tiiny.Device()
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| others at work:", busy, flush=True)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
data = os.path.join(out, "rt")
shutil.rmtree(data, ignore_errors=True)
h = host.Host(data)
wid = h.create({"name": "Probetown", "seed": 77, "bots": bots, "season": season, "season_days": 3, "weather": "usual", "pace": 0.5, "minds": "tiiny", "map": {"size": 64, "shape": "valley"}})
PORT = 18796
srv = subprocess.Popen([sys.executable, "-B", os.path.join(os.environ.get("TIINY_PEOPLE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tiiny_people.py"), "--world", wid, "--port", str(PORT), "--pace", "0.5", "--data", data, "--no-browser"],
                       stdout=open(os.path.join(out, "realtown-server.log"), "w"), stderr=subprocess.STDOUT)
import urllib.request
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
def post(p, body):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=20))
t0 = time.time()
try:
    if voices:
        for _ in range(40):
            try:
                print("voices:", post("/api/settings", {"voices": True}), flush=True); break
            except Exception:
                time.sleep(1)
    while time.time() - t0 < minutes * 60:
        for _ in range(12):                        # someone listens: said every few seconds, as the page does
            if voices:
                try: post("/api/listening", {"on": True})
                except Exception: pass
            time.sleep(5)
        try:
            w = get("/api/world")
            print(f"  {int((time.time() - t0) / 60):3d} min: day {w['last'] // w['day'] + 1}, {(w['last'] % w['day']) // 60:02d}h" + (f" | waiting: {w['why']}" if w.get("paused") else ""), flush=True)
        except Exception as e:
            print("  (no answer:", e, ")", flush=True)
    if voices:                                     # three who said the most: four of their lines each, spoken again in their kept voice
      try:
            os.makedirs(os.path.join(out, "voices"), exist_ok=True)
            w = get("/api/world")
            says = get(f"/api/events?kinds=say&limit=400&from={max(0, w['last'] - 3 * w['day'])}").get("events", [])
            by = collections.defaultdict(list)
            for e in says:
                if len(e["text"].split()) >= 4:
                    by[e["bot"]].append(e)
            names_now = {b["id"]: b["name"] for b in get("/api/frame")["bots"]} if True else {}
            with open(os.path.join(out, "voices", "lines.txt"), "w") as f:
                for bid in sorted(by, key=lambda b: -len(by[b]))[:3]:
                    picks = by[bid][:: max(1, len(by[bid]) // 4)][:4]
                    for i, e in enumerate(picks):
                        s0 = time.time()
                        try:
                            data = urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/voice?bot={bid}&t={e['t']}", timeout=120).read()
                        except Exception as err:
                            print("  (no voice:", err, ")"); continue
                        name = f"{names_now.get(bid, bid)}-{i + 1}.wav"
                        open(os.path.join(out, "voices", name), "wb").write(data)
                        f.write(f"{name}\t{time.time() - s0:.1f} s\t{e['text']}\n")
            print("voices kept:", sorted(os.listdir(os.path.join(out, "voices"))), flush=True)
            print("status:", json.dumps(get("/api/tiiny").get("status", {}).get("tiiny", {}))[:600], flush=True)
      except Exception as err:
        print("voices not kept:", repr(err), flush=True)
finally:
    srv.send_signal(signal.SIGINT)
    try: srv.wait(40)
    except Exception: srv.kill()
    time.sleep(3)
    after, _ = dev.running()
    print("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before), flush=True)
    print("server log:", open(os.path.join(out, "realtown-server.log")).read()[-600:])

# -- what was written -------------------------------------------------------------------------------------------------
db = sqlite3.connect(f"file:{h.path(wid)}?mode=ro", uri=True)
meta = dict(db.execute("SELECT key, value FROM meta"))
rules = json.loads(meta["rules"]); day = rules["day"]
last = int(meta["last"])
snap = json.loads(record.inflate(db.execute("SELECT state FROM snapshots ORDER BY tick DESC LIMIT 1").fetchone()[0]))
names = {k: b["name"] for k, b in snap["bots"].items()}; names.update({k: g["name"] for k, g in snap["gone"].items()})
words = lambda t: re.findall(r"[a-z’']+", t.lower())
grams = lambda t, n=4: {tuple(w[i:i + n]) for w in [words(t)] for i in range(len(w) - n + 1)}
kinds = collections.Counter(k for (k,) in db.execute("SELECT kind FROM events"))
print(f"\n{(last - int(meta['first'])) / day:.1f} world days in {minutes:.0f} minutes; events: {dict(kinds)}")
said, town, plan = collections.defaultdict(set), set(), {}
c, topics, lines = collections.Counter(), collections.Counter(), []
for tick, kind, bot, d in db.execute("SELECT tick, kind, bot, data FROM events WHERE kind IN ('say', 'plan', 'bond', 'died', 'sky', 'storm', 'note', 'custom', 'chronicle') ORDER BY n"):
    e = json.loads(d)
    if kind == "plan":
        plan[bot] = grams(e["text"]); c["plans"] += 1; lines.append((tick, f"PLAN {names.get(bot)}: {e['text']}")); continue
    if kind == "bond":
        if e.get("quarrel"): c["quarrels"] += 1; lines.append((tick, f"   => QUARREL {names.get(bot)} / {names.get(e['other'])}: {e['why']}"))
        elif e.get("words"): c["hard words"] += 1; lines.append((tick, f"   => HARD WORDS {names.get(bot)} / {names.get(e['other'])}: {e['why']}"))
        elif e.get("aired"): c["had out"] += 1; lines.append((tick, f"   => HAD OUT {names.get(bot)} / {names.get(e['other'])}: {e['why']}"))
        elif e.get("made_up"): c["made up"] += 1; lines.append((tick, f"   => MADE UP {names.get(bot)} / {names.get(e['other'])}: {e['why']}"))
        elif e.get("why"): lines.append((tick, f"   => {e['why']} [{e['by']:+.2f}]"))
        continue
    if kind == "died": lines.append((tick, f"DIED {e['name']} of {e['why']}")); c["died"] += 1; continue
    if kind == "sky": c["sky " + e["sky"]] += 1; continue
    if kind == "storm": c["storm setbacks"] += 1; continue
    if kind == "note":
        c["opinions"] += str(e.get("kind")).startswith("opinion"); c["grudges from opinions"] += bool(e.get("sore"))
        lines.append((tick, f"{'EVENING' if e.get('kind') == 'reflection' else str(e.get('kind')).upper()} {names.get(bot)}: {e['text']}" + (f"  [lean {e['lean']:+.2f}{', SORE' if e.get('sore') else ''}]" if "lean" in e else ""))); continue
    if kind == "custom": lines.append((tick, f"CUSTOM {names.get(bot)}: {e['text']} ({e['yes']}:{e['no']})")); continue
    if kind == "chronicle": lines.append((tick, f"CHRONICLE: {e['text']}")); continue
    g = grams(e["text"]); c["lines"] += 1
    c["own"] += bool(g & said[bot]); c["town"] += bool(g & town); c["plan"] += bool(g & plan.get(bot, set()))
    if e.get("topic"): topics[e["topic"]] += 1; c["talks"] += 1; lines.append((tick, f"-- {names.get(bot)} and {names.get(e.get('to'))}: {e['topic']}"))
    lines.append((tick, f"   {names.get(bot)}: {e['text']}"))
    said[bot] |= g; town |= g
n = max(1, c["lines"])
print(f"{c['lines']} spoken lines in {c['talks']} talks; a line reuses four words in a row its speaker said before: {c['own']} ({100 * c['own'] // n}%); anyone said before: {c['town']} ({100 * c['town'] // n}%); of its own plan: {c['plan']} ({100 * c['plan'] // n}%)")
print("what the talks were about:", dict(topics.most_common()))
per = collections.Counter()
for tick, text in lines:
    if text.startswith("-- "): per["talks"] += 1; last_talk = 0
    elif text.startswith("   ") and not text.startswith("   =>") and per["talks"]: last_talk += 1; per["one line"] += last_talk == 1; per["one line"] -= last_talk == 2
print("talks of one line:", per["one line"], "of", per["talks"], "| opinions:", c["opinions"], "| grudges from opinions:", c["grudges from opinions"], "| swayed by gossip:", kinds.get("sway", 0))
print("hard words:", c["hard words"], "| had out:", c["had out"], "| sore at the end:", {names[k]: {names.get(o, o): w[0] for o, w in (b.get("sore") or {}).items()} for k, b in snap["bots"].items() if b.get("sore")})
print("quarrels:", c["quarrels"], "| made up:", c["made up"], "| died:", c["died"], "| the sky changed to:", {k[4:]: v for k, v in c.items() if k.startswith("sky ")}, "| storm setbacks:", c["storm setbacks"])
print("asked:", db.execute("SELECT role, purpose, SUM(n), ROUND(SUM(seconds) / SUM(n), 2), SUM(read), SUM(written) FROM usage GROUP BY role, purpose ORDER BY 3 DESC").fetchall())
with open(os.path.join(out, "realtown-words.txt"), "w") as f:
    for tick, text in lines:
        f.write(f"d{tick // day + 1} {(tick % day) // 60:02d}:{tick % 60:02d} {text}\n")
print("everything said and written:", os.path.join(out, "realtown-words.txt"))
