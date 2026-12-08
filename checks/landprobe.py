"""A land with secrets on the real Tiiny, for a prepared town without running it as a town:
  1. what the decision model chooses: a walk "to look around where nobody has looked yet", against the plain walk it
     was before; going out to a place the town knows of (a bath, the giant tree, the crag, honey) on an ordinary
     morning, and which; the bath for whoever is freezing; the crag on a winter afternoon; the watch on an evening
     when a pack was seen coming
  2. what the chat model writes: a name for each of the five places, and what asking once more brings; the finder
     telling a neighbour of the find; two wondering about the old stones
Only the name "Tiiny People" is sent; what this loads it unloads again.
usage: landprobe.py [TIMES] [names]   (TIMES: how many finders name each place, 4 if left out; names: only the names)"""
import sys, time, collections, shutil, os, tempfile, json
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, scheduler, society, tiiny

n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", busy)
if busy or pending:
    sys.exit("the Tiiny is in use: not now")
tmp = tempfile.mkdtemp()
rules = host.rules_for({"classic": True, "bots": 10, "season": "summer", "weather": "none", "wolves": "shy"})
rules["wolves"]["chance"] = {"shy": 1.0, "bold": 1.0}
rec, base = record.Record.create(os.path.join(tmp, "probe.db"), 7, rules, "Farwater")
day = rules["day"]
base["age"] = 2
ids = sorted(base["bots"], key=lambda k: int(k[1:]))
t = base["tick"] = 9 * day + 9 * 60
homes = []
for kind in ("shelter", "store", "field", "well", "meeting_place", "shelter", "shelter", "workshop", "weaver"):
    hid = f"h{base['next']}"
    base["next"] += 1
    b = base["buildings"][hid] = {"id": hid, "kind": kind, "pos": list(engine._site_for(base, rules, kind)), "done": True, "progress": 9999.0, "by": ids[len(base["buildings"]) % len(ids)],
                                  "since": t - 3 * day, "name": "", "touched": t - 2 * day}
    engine._memo.clear()
    if kind == "store":
        b["goods"] = {"food": 140, "wood": 40, "stone": 30}
    if kind == "shelter":
        homes.append(hid)
    if kind == "field":
        b.update(planted=t - 1000, grown=600)
for i, b in enumerate(base["bots"][k] for k in ids):
    home = base["buildings"][homes[i % len(homes)]]
    b.update(hunger=12.0, energy=82.0, pack={"food": 4}, home=home["id"], pos=list(home["pos"]), born=t - 300 * day, task=None, walked=-10 ** 9)
    for o in ids:
        if o != b["id"]:
            b["bonds"][o] = {"k": 0.3, "l": 0.2}
cx, cy = base["center"]
rec._snapshot(base)
rec.tick = base["tick"]
sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
sched.meter = rec.note
T = society.Thoughts(sched, rec, seed=37, sync=True)
T._voiced = lambda *a: {}
start = time.time()
names = {k: b["name"] for k, b in base["bots"].items()}
place = lambda s, kind: next(m for m in s["marks"].values() if m["kind"] == kind)

def fresh(found=()):
    engine._memo.clear()
    s = json.loads(json.dumps(base))
    for kind in found:
        engine._find(s, rules, s["bots"][ids[1]], place(s, kind), [])
        place(s, kind)["found"]["t"] = s["tick"] - 2 * day
        s["bots"][ids[1]]["feel"] = None
    return s

try:
    while True:
        try:
            sched.ready(); break
        except tiiny.Unavailable as e:
            if e.kind != "loading": raise
            print("  ", e, flush=True); time.sleep(3)
    print(f"ready after {time.time() - start:.0f} s: {sched.status()['models']}", flush=True)
    mind = minds.OnTiiny(sched, seed=5)

    def asked(state, label, want, r=rules, which=True):
        """The first question for each of the ten: how often `want` is the likeliest kind and its odds; and, where that
        kind has several choices, what the second question makes of them."""
        first, odds_of, picks, took, last = collections.Counter(), [], collections.Counter(), time.time(), ""
        for bid in ids:
            bot = state["bots"][bid]
            groups = minds.kinds(engine.options(state, r, bid))
            if want not in groups:
                continue
            last = minds.kind_text(want, groups[want], bot)
            odds = mind._ask(minds.situation(state, r, bid, ""), minds.QUESTION.format(name=names[bid], **botlib.pro(bot)), {g: minds.kind_text(g, groups[g], bot) for g in groups}, "choice", bid)
            first[max(odds, key=odds.get)] += 1
            odds_of.append(odds.get(want, 0.0))
            if which and len(groups[want]) > 1:
                w = mind._ask(minds.situation(state, r, bid, ""), minds.WHICH[want].format(name=names[bid], **botlib.pro(bot)), {m["id"]: m.get("short") or m["text"] for m in groups[want]}, "which", bid)
                for k, v in w.items():
                    picks[(state["marks"].get(k.partition(":")[2]) or {}).get("kind", k)] += v
        said = f"   [{label}] “{want}” was on offer to {len(odds_of)} of 10 and the likeliest for {first[want]}; its odds: {min(odds_of or [0]):.2f} to {max(odds_of or [0]):.2f}, {sum(odds_of) / max(1, len(odds_of)):.2f} on average"
        if picks:
            said += "; within it: " + ", ".join(f"{k} {v / max(1, len(odds_of)):.2f}" for k, v in picks.most_common())
        print(said + f"; the likeliest otherwise: {dict(first)}; {(time.time() - took) / max(1, len(odds_of)):.2f} s each\n      as the model reads it: {last}", flush=True)

    only_names = "names" in sys.argv[2:]
    if only_names:
        asked = lambda *a, **k: None
    print("\n== 1. What the decision model chooses")
    s = fresh()
    asked(s, "a summer morning, nothing found yet: the walk to where nobody has looked", "explore")
    plain = dict(rules, since={"marks": 10 ** 9, "outposts": 10 ** 9})
    asked(s, "the same morning with the plain walk it was before", "explore", r=plain)
    s = fresh(("spring", "greattree", "crag", "beetree"))
    place(s, "spring")["name"] = "Steamwater"
    asked(s, "four places known, an ordinary morning", "place")
    told = minds.situation(s, rules, ids[0], "")
    if not only_names:
        print("      what the model is told of the land: " + " ".join(x for x in told.split(". ") if "land round" in x or "Out there" in x)[:400])
    for b in s["bots"].values():
        b["feel"] = ["freezing", s["tick"] + 30, ""]
    asked(s, "the same, everyone freezing", "place")
    w = fresh(("crag",))
    winter = dict(rules, first_season=3)
    w["tick"] = 3 * day + 13 * 60          # (with winter as the first season, the fourth day is a winter's day)
    assert engine.clock(w, winter)["season"] == "winter"
    for b in w["bots"].values():
        b["been"] = {place(w, "crag")["id"]: w["tick"] - 300}
    asked(w, "a winter afternoon, the crag known", "place", r=winter, which=False)
    w["tick"] = 3 * day + rules["night"][0] - 90
    w["wall"] = {"box": [cx - 8, cy - 8, cx + 8, cy + 8], "parts": [{"kind": "tower", "tiles": [[cx + 8, cy + 8]], "need": {}, "work": 1, "progress": 1, "done": True}], "t": 0, "by": ids[0], "closed": False}
    w["wolves_due"] = {"day": engine.clock(w, winter)["day"], "come": True, "seen": ids[2]}
    engine._memo.clear()
    asked(w, "that evening: a pack was seen from the crag, a tower stands", "watch", r=winter, which=False)
    if not only_names:
        print("      what the model is told: " + " ".join(x for x in minds.situation(w, winter, ids[0], "").split(". ") if "From the crag" in x or "keeps watch" in x)[:300])

    print("\n== 2. What the chat model writes")
    s = fresh()
    for kind in rules["marks"]["kinds"]:
        m, tally, shown, took = place(s, kind), collections.Counter(), [], time.time()
        what = rules["marks"]["kinds"][kind]["a"]
        way = engine.compass(s["center"], m["pos"])
        where = f"to the {way} of the town" if way else "not far from the town"
        for bid in ids[:n]:
            sit = T._sit(s, rules, bid)
            ask = society.PLACE.format(name=names[bid], what=what, where=where)      # (the wording the town uses)
            name = engine.clean_name(society.named(T._chat(sit + ask, 12, sentences=1, purpose="name", bot=bid)))
            tally["asked"] += 1
            hint = society.name_again(name, kind) if name else ""
            line = name or "(none)"
            if hint:
                wrong = society.misnamed(name, kind)
                tally[f"says “{wrong}”" if wrong else "only says what it is"] += 1
                name2 = engine.clean_name(society.named(T._chat(sit + ask + hint, 12, sentences=1, purpose="name", bot=bid), but=name))
                still = not name2 or bool(society.name_again(name2, kind))
                tally["left unnamed" if still else "a name of its own when asked once more"] += 1
                line += f"  →  {name2 or '(none)'}{' (will not do either: left unnamed)' if still else ''}"
            shown.append(line)
        print(f"   [{what}] {dict(tally)}; {(time.time() - took) / max(1, tally['asked']):.1f} s a name: " + " | ".join(shown), flush=True)
    print("   what the writer is told, for the last of them:\n   " + (sit + ask)[-420:].replace("\n", "\n   "))
    s = fresh(("spring", "stones"))
    place(s, "spring")["name"] = "Steamwater"
    place(s, "spring")["found"].update(by=ids[0], t=s["tick"] - 200)
    T._look(s, rules, [])
    usual = T._pick
    for a, b, topic in () if only_names else ((ids[0], ids[3], "a find"), (ids[0], ids[5], "a find"), (ids[4], ids[6], "the old stones")):
        s["bots"][a]["pos"], s["bots"][b]["pos"] = [cx, cy], [cx + 1, cy]
        T.done.clear(); T.busy.clear(); T.jobs.clear(); T.topics.clear()
        took = time.time()
        T._pick = lambda cands, x, y, skip=(), topic=topic: next(c for c in cands if c[1] == topic)[1:]
        T._talk(s, rules, {"a": a, "b": b})
        T._pick = usual
        text = next((c[2] for c in T._topics(s, rules, s["bots"][a], s["bots"][b]) if c[1] == topic), "")
        T._work_through()
        print(f"   [{topic}] ({time.time() - took:.1f} s) the writer was told: {text}\n      " + " / ".join(f"{names[c['bot']]}: {c['say']}" for c in T.done if "say" in c), flush=True)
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
