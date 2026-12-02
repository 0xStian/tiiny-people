"""Wild animals and visitors on the real Tiiny, for a prepared town without running it as a town:
  1. what the decision model chooses: a pack is about and the town has been woken (who goes to the tower, who stays
     in?); whoever is out at work when the wolves come; a pen among the buildings to start; herding and shearing
     among the work; whether anyone goes over to the trader, or to a stranger
  2. the town's answer to a stranger who asks to stay: how each of ten answers, in a town whose store is full and in
     one that is hungry
  3. what the chat model writes: a talk with the trader, a talk with a stranger, a stranger's own words before the
     assembly and what a few call out about it (with the count), and news of wolves and of the trader told to a neighbour
Only the name "Tiiny People" is sent; what this loads it unloads again.
  4. (bio) portraits, asked for as they were and as they are now, of the same inhabitants: the ten, and three who
     came as strangers and were taken in
usage: wildprobe.py [TIMES] [again | news] [bio]   (again: only what was worded anew after the first probe: the watch,
                                               the town's answer to a stranger, a talk with the trader, the assembly;
                                               news: only talks with the trader about what goes on elsewhere;
                                               bio: the portraits, and nothing else unless "news" is given too)"""
import sys, time, collections, shutil, os, tempfile, json, re
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, minds, scheduler, society, tiiny
import wildprep

n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
only_news, bio = "news" in sys.argv[2:], "bio" in sys.argv[2:]
again = "again" in sys.argv[2:] or only_news or bio
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", busy)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
tmp = tempfile.mkdtemp()
P = wildprep.town(tmp, save=False)
rules, base, rec, ids, pen, fire, store = P["rules"], P["state"], P["rec"], P["ids"], P["pen"], P["fire"], P["store"]
day, (cx, cy) = rules["day"], base["center"]
for b in base["bots"].values():
    for o in base["bots"]:
        if o != b["id"]:
            b["bonds"][o] = {"k": 0.3, "l": 0.2}
rec._snapshot(base)
rec.tick = base["tick"]
sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
sched.meter = rec.note
T = society.Thoughts(sched, rec, seed=29, sync=True)
T._voiced = lambda *a: {}
start = time.time()
names = {k: b["name"] for k, b in base["bots"].items()}

def fresh():
    engine._memo.clear()
    return json.loads(json.dumps(base))

def at_home(state):
    for b in state["bots"].values():
        b.update(pos=list(state["buildings"][b["home"]]["pos"]), task=None)

def guest(state, kind):
    """Someone from elsewhere who has arrived and stands where it was going."""
    goal = [store["pos"][0] + 1, store["pos"][1]] if kind == "trader" else [fire["pos"][0] + 1, fire["pos"][1]]
    g = engine._arrive(state, rules, engine.Rng(77 + len(state.get("away") or {}) + state["tick"]), kind, goal, state["tick"] + 2 * day)
    g.update(pos=list(goal), here=True)
    g["task"]["path"] = []
    if kind == "trader":
        g["swap"] = {"took": {"wood": 12}, "gave": {"bricks": 6}, "building": store["id"]}
    names[g["id"]] = g["name"]
    return g

try:
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - start:.0f} s: {sched.status()['models']}", flush=True)
    mind = minds.OnTiiny(sched, seed=5)

    def asked(state, label, who, want, change=lambda b: {}, which=None):
        """The first question for each of `who`: how often the kind `want` is the likeliest, and its odds; `which`: an
        option of that kind, asked for with the second question where the kind has several."""
        first, odds_of, picks, n_kinds = collections.Counter(), [], [], []
        for bid in who:
            keep = json.loads(json.dumps(state["bots"][bid]))
            state["bots"][bid].update(change(state["bots"][bid]))
            engine._memo.clear()
            bot = state["bots"][bid]
            groups = minds.kinds(engine.options(state, rules, bid))
            if want not in groups or (which and not any(m["id"].startswith(which) for m in groups[want])):
                bot.clear(); bot.update(keep)
                continue
            text = minds.situation(state, rules, bid, "")
            odds = mind._ask(text, minds.QUESTION.format(name=names[bid], **botlib.pro(bot)), {g: minds.kind_text(g, groups[g], bot) for g in groups}, "choice", bid)
            first[max(odds, key=odds.get)] += 1; odds_of.append(odds.get(want, 0.0)); n_kinds.append(len(groups))
            if which and len(groups[want]) > 1:
                w = mind._ask(text, minds.WHICH[want].format(name=names[bid], **botlib.pro(bot)), {m["id"]: m.get("short") or m["text"] for m in groups[want]}, "which", bid)
                picks.append(sum(v for k, v in w.items() if k.startswith(which)))
            elif which:
                picks.append(1.0)
            bot.clear(); bot.update(keep)
        said = f"   [{label}] “{want}” is the likeliest kind for {first[want]} of {len(odds_of)}; its odds: {min(odds_of or [0]):.2f} to {max(odds_of or [0]):.2f}, {sum(odds_of) / max(1, len(odds_of)):.2f} on average"
        if which:
            said += f"; within it, “{which}”: {min(picks or [0]):.2f} to {max(picks or [0]):.2f}, {sum(picks) / max(1, len(picks)):.2f} on average"
        print(said + f"; the likeliest otherwise: {dict(first)}; {sum(n_kinds) / max(1, len(n_kinds)):.1f} kinds to choose from", flush=True)

    if not (only_news or bio):
        print("\n== 1. What the decision model chooses")
        s = fresh()
        s["tick"] = (rules["trader"]["every"] - 1) * day + rules["night"][0] + 6            # six minutes after dusk: the pack has come, and the town is awake
        at_home(s)
        den = engine._edge(s, rules, engine.Rng(5))
        s["beasts"].update({f"w{i + 1}": {"id": f"w{i + 1}", "kind": "wolf", "pos": list(den), "den": list(den), "full": False, "path": [], "wait": 0} for i in range(3)})
        kind = next(o["group"] for o in engine.options(s, rules, ids[0]) if o["id"] == "watch")
        asked(s, "woken by the howling, at home: keep watch at the tower?", ids, kind, which="watch")
        asked(s, "the same: or sleep on?", ids, "sleep")
        told = minds.situation(s, rules, ids[0], "")
        print("   what the model is told, for one of them:\n   " + told[-760:])
        groups = minds.kinds(engine.options(s, rules, ids[0]))
        print("   the kinds it chooses from:\n   - " + "\n   - ".join(minds.kind_text(g, groups[g], s["bots"][ids[0]]) for g in groups) + "\n")
        out_there = lambda b: {"pos": [P["flock"][0] - 3, P["flock"][1]], "energy": 70.0}
        asked(s, "out on the meadows, awake, when the wolves have come: home to sleep?", ids, "sleep", out_there)
        s = fresh()
        if not again:
            s["tick"] = P["t"] + 60                                                              # twenty to ten in the morning
            del s["buildings"][pen["id"]]
            for q in s["beasts"].values():
                q["pen"] = ""
            engine._memo.clear()
            for b in s["bots"].values():
                b["pack"] = {"food": 3, "wood": 4}
            asked(s, "a morning with wild sheep on the land and no pen: start a building, and which?", ids, "build", which="build:pen")
            groups = minds.kinds(engine.options(s, rules, ids[0]))
            print("   the buildings to start, as they are worded:\n   - " + "\n   - ".join(m.get("short") or m["text"] for m in groups.get("build", [])) + "\n")
            s = fresh()
            s["tick"] = P["t"] + 60
            asked(s, "a pen that has room, wild sheep on the meadows: herd them home?", ids, "work", which="herd")
            for q in s["beasts"].values():
                q["pen"] = pen["id"]
            engine._memo.clear()
            asked(s, "sheep with wool in the pen: shear them?", ids, "work", which="shear")
            s = fresh()
            s["tick"] = P["t"] + 60
            g = guest(s, "trader")
            asked(s, "the trader stands at the store, three steps away: go over?", ids, "company", lambda b: {"pos": [g["pos"][0] + 2, g["pos"][1] + 1]}, which=f"talk:{g['id']}")
            told = minds.situation(s, rules, ids[0], "")
            print("   what the model is told of it: " + next((x for x in told.split(". ") if "trader" in x), "") + ".")
            s = fresh()
            s["tick"] = P["t"] + 400
            g = guest(s, "stranger")
            asked(s, "a stranger waits by the fire, three steps away: go over?", ids, "company", lambda b: {"pos": [g["pos"][0] + 2, g["pos"][1] + 1]}, which=f"talk:{g['id']}")

        print("\n== 2. A stranger asks to stay: how each of ten answers")
        for label, change in (("a town whose store is full", lambda st: None),
                              ("a town with an empty store, where everyone is very hungry", lambda st: ([st["buildings"][store["id"]]["goods"].update(food=3)] and [b.update(hunger=70.0, pack={}) for b in st["bots"].values()])),
                              ("a town with no bed to spare", lambda st: [st["buildings"].pop(k) for k in [k for k, b in st["buildings"].items() if b["kind"] == "shelter"][2:]])):
            for round_ in range(max(1, n // 2)):
                s = fresh()
                s["tick"] = P["t"] + 500 + round_
                change(s)
                engine._memo.clear()
                g = guest(s, "stranger")
                p, past, yes, room = botlib.pro(g), engine.past_of(s, rules, g), [], minds.room_for(s, rules, g)
                for bid in ids:
                    ask = {"q": {"type": "noul", "instructions": minds.ADMIT.format(g=g["name"], g_he=p["he"], g_him=p["him"], past=" " + past if past else "", room=room, name=names[bid])}}
                    yes.append(sched.decide(minds.situation(s, rules, bid, ""), ask, purpose="vote", bot=bid)["q"].get("yes", 0.5))
                print(f"   [{label}] {g['name']} ({g['sex']}): {past} {room} | yes: {min(yes):.2f} to {max(yes):.2f}, {sum(yes) / len(yes):.2f} on average; {sum(1 for v in yes if v > 0.5)} of 10 would say yes", flush=True)
        print("   the question: " + minds.ADMIT.format(g="Mira", g_he="she", g_him="her", past=" She kept sheep in the hills until the wolves took the flock. She is a practised farmer.", room="The town has a bed free for her, and its store is full.", name="Olo") + "\n")

    print("== 3. What the chat model writes")
    for i in range(n if only_news or not bio else 0):       # a talk with the trader: what goes on elsewhere, the bargain, the road
        s = fresh()
        s["tick"] = P["t"] + 60 + i
        g = guest(s, "trader")
        g["told"] = [0] * i                  # (each asker is told another piece of news)
        a = ids[(3 * i) % len(ids)]
        A = s["bots"][a]
        A["pos"] = [g["pos"][0] + 1, g["pos"][1] + 1]
        T._look(s, rules, [])
        T.done.clear(); T.busy.clear(); T.jobs.clear(); T.topics.clear()
        took = time.time()
        usual = T._pick
        if only_news:                        # (what it is about is chance in a town; here it is the news every time)
            T._pick = lambda cands, x, y, skip=(): next(c for c in cands if c[1] == "news from elsewhere")[1:]
        T._talk(s, rules, {"a": a, "b": g["id"], "guest": "trader", "told": engine.news_of(g)})
        T._pick = usual
        topic = T.jobs[0][2]["topic"] if T.jobs else "?"
        T._work_through()
        print(f"   [the trader: {topic}] ({time.time() - took:.1f} s) told: {engine.news_of(g)}\n      " + " / ".join(f"{names[c['bot']]}: {c['say']}" for c in T.done if "say" in c), flush=True)
    for i in range(0 if again else max(2, n - 1)):           # a talk with a stranger who waits by the fire
        s = fresh()
        s["tick"] = P["t"] + 420 + i
        g = guest(s, "stranger")
        a = ids[(3 * i + 1) % len(ids)]
        s["bots"][a]["pos"] = [g["pos"][0] + 1, g["pos"][1] + 1]
        T._look(s, rules, [])
        T.done.clear(); T.busy.clear(); T.jobs.clear(); T.topics.clear()
        took = time.time()
        T._talk(s, rules, {"a": a, "b": g["id"], "guest": "stranger", "told": engine.past_of(s, rules, g)})
        T._work_through()
        print(f"   [a stranger ({g['sex']}): {engine.past_of(s, rules, g)}] ({time.time() - took:.1f} s)\n      " + " / ".join(f"{names[c['bot']]}: {c['say']}" for c in T.done if "say" in c), flush=True)
    for i in range(0 if only_news or bio else n):   # the assembly: the stranger's own words, what a few call out, and the count
        s = fresh()
        s["tick"] = P["t"] + 430 + i
        g = guest(s, "stranger")
        s["tick"] = (rules["trader"]["every"] - 1) * day + rules["assembly"]["at"] - 1
        events = engine.step(s, rules)
        for b in ids:
            if s["bots"][b]["task"] is None and any(o["id"] == "attend" for o in engine.options(s, rules, b)):
                engine.command(s, rules, {"bot": b, "intent": "attend"})
        for _ in range(200):
            events += engine.step(s, rules)
            if any(e["k"] == "assembly" for e in events):
                break
        opened = next(e for e in events if e["k"] == "assembly")
        T._look(s, rules, [])
        T.done.clear(); T.jobs.clear(); T.busy.clear()
        took = time.time()
        T._assemble(s, rules, opened)
        T._work_through()
        said = [(names.get(c["bot"], c["bot"]), c["say"]) for c in T.done if "say" in c and c.get("to") == "all"]
        count = next(((len(c["yes"]), len(c["no"])) for c in T.done if "admit" in c), None)
        print(f"   [{g['name']} ({g['sex']}) asks to stay: {opened['stranger']['past']}] ({time.time() - took:.1f} s)\n      " + " / ".join(f"{who}: {text}" for who, text in said)
              + f"\n      the count: {count[0]} for, {count[1]} against" if count else "\n      (no count)", flush=True)
    s = fresh()
    T._look(s, rules, [])
    heard = botlib.NEWS[4]
    for i in range(0 if again else n):       # news between neighbours
        a, b, c = ids[(2 * i) % len(ids)], ids[(2 * i + 3) % len(ids)], ids[(2 * i + 5) % len(ids)]
        pa = botlib.pro(s["bots"][a])
        for kind, text in (("news", f"{names[a]} has news for {names[b]}: {('wolves were about in the night', names[c] + ' was bitten by a wolf in the night', 'the wolves took a sheep out of the pen')[i % 3]}."),
                           ("news from elsewhere", f"{names[a]} has heard from Halbas, the trader, that {botlib.NEWS[(4 + 5 * i) % len(botlib.NEWS)]}. {names[a]} tells {names[b]} about it."),
                           ("wolves", "Wolves are about tonight: they have been heard howling. The two talk about it, in low voices.")):
            T._topics = lambda st, r, x, y, kind=kind, text=text: [(9, kind, text, 3)]
            T.done.clear(); T.busy.clear(); T.jobs.clear(); T.topics.clear()
            T._talk(s, rules, {"a": a, "b": b})
            T._work_through()
            print(f"   [{kind}] {text}\n      " + " / ".join(f"{names[c2['bot']]}: {c2['say']}" for c2 in T.done if "say" in c2), flush=True)
    if bio:
        print("\n== 4. Portraits: asked for as before, and as now")
        BEFORE = "{about} {age}\n\nIntroduce {name} to someone who has never met {him}, in one sentence, in the present tense (“{name} is …”)."
        s = fresh()
        folk = [s["bots"][k] for k in ids]
        for i in range(3):                   # three who came as strangers and were taken in
            s["tick"] += 11
            g = guest(s, "stranger")
            g["came"] = s["tick"]
            folk.append(g)
        T._look(s, rules, [])
        T.done.clear(); T.busy.clear(); T.jobs.clear()
        tally = {"before": collections.Counter(), "now": collections.Counter()}
        for bot in folk:
            w, name = botlib.pro(bot), bot["name"]
            stage = botlib.stage(bot, s["tick"], rules)
            age = f"{w['He']} is {'an' if stage[0] in 'ae' else 'a'} {stage}."
            who = (f"{botlib.called(bot)} is {botlib.nature(bot)}. {name} {botlib.speech(bot)}. "
                   f"{name} {botlib.quirk(bot) or botlib.fill('keeps to {himself}', bot)} and loves {bot.get('likes') or 'a quiet day'}. {w['He']} longs {botlib.dream(bot)}.")
            if bot.get("came") is not None:
                age = f"{w['He']} came to the town as a stranger and was taken in. {engine.past_of(s, rules, bot)}".strip()
            about, since = T._portrait(s, rules, bot)
            print(f"   {name} ({bot['sex']}){', taken in as a stranger' if bot.get('came') is not None else ''}:")
            for label, ask in (("before", BEFORE.format(about=who, age=age, name=name, **w)), ("now", society.BIO.format(about=about, age=since, name=name, **w))):
                took = time.time()
                raw = sched.chat(T._teller(), ask, 60, purpose="bio", bot=bot["id"])
                text = T._right(society.whole(society.tidy(raw, 1, spoken=False)), name)
                c = tally[label]
                c["asked"] += 1
                c["a … he/she who"] += bool(re.search(r"\b(?:a|an)\b[^.]{0,60}\b(?:he|she) who\b", text))
                c["cut off"] += text.rstrip().endswith("…")
                c["words"] += len(text.split())
                c["seconds"] += time.time() - took
                if bot.get("came") is not None:
                    c["newcomers"] += 1
                    c["a dwelling made up"] += bool(re.search(r"cottage|cabin|\bhut\b|lives alone|edge of the (?:woods|forest|town)|outskirts", text))
                    c["says where from"] += bool(re.search(r"stranger|came|arrived|new to|newcomer|from (?:a|the|an|her|his)\b|once|left|fled", text))
                print(f"      [{label}] {text}", flush=True)
        print("   what the writer is told now, for the last of them:\n   " + society.BIO.format(about=about, age=since, name=name, **w).replace("\n", "\n   "))
        for label, c in tally.items():
            print(f"   {label}: {c['asked']} portraits, {c['words'] / max(1, c['asked']):.0f} words and {c['seconds'] / max(1, c['asked']):.1f} s each; “a … he/she who”: {c['a … he/she who']}; cut off: {c['cut off']}; "
                  f"of {c['newcomers']} newcomers: a dwelling made up for {c['a dwelling made up']}, where from said for {c['says where from']}")
    u = rec.used()
    print("\n asked:", [(r["purpose"], r["n"], round(r["seconds"], 1), r["written"]) for r in u])
finally:
    print("\nat work on the Tiiny just now:", dev.in_use())
    gave = sched.close()
    rec.close()
    shutil.rmtree(tmp, ignore_errors=True)
    time.sleep(2)
    after, _ = dev.running()
    print("unloaded:", [m.split("/")[-1] for m in gave], "| loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
