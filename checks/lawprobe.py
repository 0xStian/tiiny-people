"""Customs that count, asked of the real Tiiny without running a town: the questions of an assembly at which the
world has customs on offer, put to the models with the inhabitants of one recorded town.
  1. Which custom does the proposer propose? (the decision model: up to three of the catalogue, or one of its own)
  2. The proposer's words for each custom of the catalogue (the chat model): do they begin with "We", are they a
     whole sentence, do they say what was to be proposed?
  3. Does each of the others agree? (the decision model, told what the custom would change): how the yes spreads over
     the town, and whether it follows their nature as the stand-in's vote does.
  4. To give a custom up: the proposer's words, and the votes.
  5. What a few call out about two of them.
Only the name "Tiiny People" is sent; the town's own models are loaded and given back; the Tiiny is left as found.
usage: lawprobe.py WORLD.db OUT.txt"""
import collections, json, os, shutil, sys, tempfile, time
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from town import bots as botlib
from town import engine, host, minds, record, scheduler, society, tiiny

src, out = sys.argv[1], sys.argv[2]
dev = tiiny.Device(os.environ.get("TIINY_CONFIG") or tiiny.CONFIG)       # (a stand-in's, to try the script itself)
before, pending = dev.running()
print("loaded before:", [m.split("/")[-1] for m in before], "| loading:", pending, "| others at work:", dev.others_busy(), flush=True)
if dev.others_busy() or pending:
    sys.exit("the Tiiny is in use: not now")
tmp = tempfile.mkdtemp()
mine = set()
log = open(out, "w")
def say(*a):
    print(*a, flush=True); print(*a, file=log, flush=True)

def patiently(fn, most=420):
    """Do it; when the Tiiny is at work for someone else or still loading, wait and try again, as a town does."""
    t0, told = time.time(), False
    while True:
        try:
            return fn()
        except tiiny.Unavailable as e:
            if e.kind not in ("busy", "loading") or time.time() - t0 > most:
                raise
            if e.kind == "busy" and not told:
                print(f"     (waiting: {e})", flush=True); told = True
            time.sleep(4)

def free_again(most=420):
    t0 = time.time()
    while (dev.others_busy() or dev.in_use()) and time.time() - t0 < most:
        time.sleep(5)
    return not dev.others_busy()

def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sx, sy = sum((x - mx) ** 2 for x in xs) ** 0.5, sum((y - my) ** 2 for y in ys) ** 0.5
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy) if sx and sy else 0.0

sched = rec = None
try:
    path = os.path.join(tmp, "town.db")
    shutil.copy(src, path)
    rec = record.Record(path)
    rec.engine_changed(host.RULES); rec.completed(host.RULES)
    rules = rec.rules()
    day = rules["day"]
    last = rec.last_tick()
    at = (last // day) * day + rules["assembly"]["at"] + 20                  # the latest evening this town has had, a while after the bell
    if at > last: at -= day
    state = rec.state_at(at)
    host.new_land(rec, state)
    rec.tick = state["tick"]
    rules["since"] = dict(rules.get("since") or {}, laws=0)                 # (the catalogue holds at that moment too: this is about the questions, not the town's past)
    cat = rules["laws"]
    sched = scheduler.Scheduler(dev, roles=("decision", "chat", "embedding"))
    sched.meter = rec.note
    T = society.Thoughts(sched, rec, seed=11, sync=True)
    T._voiced = lambda *a, **k: {}
    asked = []                                   # every request: (role, purpose, seconds)
    decide, chat = sched.decide, sched.chat
    def timed_decide(state_, questions, timeout=60, purpose="choice", bot=""):
        t0 = time.time(); r = patiently(lambda: decide(state_, questions, timeout, purpose=purpose, bot=bot)); asked.append(("decision", purpose, time.time() - t0)); return r
    def timed_chat(system, user, max_tokens=60, thinking=False, purpose="", bot="", **kw):
        t0 = time.time(); r = patiently(lambda: chat(system, user, max_tokens, thinking, purpose=purpose, bot=bot, **kw)); asked.append(("chat", purpose, time.time() - t0)); return r
    sched.decide, sched.chat = timed_decide, timed_chat
    t0 = time.time()
    patiently(sched.ready)
    mine.update(m for m in dev.running()[0] if m not in before)
    say(f"the town: {state['name']}, day {state['tick'] // day + 1}, {len(state['bots'])} inhabitants, {engine.age_name(state, rules)}; models ready after {time.time() - t0:.0f} s: "
        f"{ {r: sched.model(r).split('/')[-1] for r in ('decision', 'chat')} }")
    T._look(state, rules, [])
    grown = [b for b in engine.grown(state, rules)]
    ids = [b["id"] for b in grown]
    names = {b["id"]: b["name"] for b in state["bots"].values()}
    keys = list(cat["kinds"])

    def offer(key, bid):
        colour = engine.law_colour(state, rules, key, bid)
        return dict({"id": key, "law": key, "colour": colour}, **{w: engine.law_text(rules, key, w, colour) for w in ("gist", "text", "does")})

    def dropping(key, bid):
        text = engine.law_text(rules, key, "text", engine.law_colour(state, rules, key, bid))
        return {"id": "drop:" + key, "drop": key, "was": text, "colour": "", "gist": f"that the town give up one of its customs: “{text}”", "text": f"We give up our custom: “{text.rstrip('.')}.”",
                "does": engine.law_text(rules, key, "does", engine.law_colour(state, rules, key, bid))}

    def nature(b):
        strong = sorted(botlib.TRAITS, key=lambda t: -abs(b["traits"][t] - 0.5))[:3]
        return ", ".join(f"{t} {b['traits'][t]:.2f}" for t in strong)

    if os.environ.get("ONLY") == "strangers":       # only this: what the town makes of strangers, as it is and when it is short of everything
        say("\n=== Strangers: the two customs, voted on in the town as it is, and in the same town with an almost empty store, empty pouches and winter at the door")
        proposer, voters = grown[0], grown[1:]
        for label, lean in (("as it is", False), ("short of food", True)):
            st = json.loads(json.dumps(state))
            if lean:
                for b in st["buildings"].values():
                    if b.get("goods"): b["goods"]["food"] = min(b["goods"].get("food", 0), 3)
                for b in st["bots"].values():
                    b["pack"].pop("food", None); b["hunger"] = max(b["hunger"], 68.0)
                rules2 = dict(rules, first_season=(3 - (st["tick"] // day) // rules["season_days"]) % 4)       # (and it is winter)
            else:
                rules2 = rules
            engine._memo.clear()
            say(f"  {label}: {minds.town_facts(st, rules2)[:200]} | {minds.when(st, rules2)[:120]}")
            for key in ("sendon", "welcome"):
                o = offer(key, proposer["id"])
                odds = [sched.decide(minds.situation(st, rules2, v["id"]), {"q": {"type": "noul", "instructions": minds.vote_words(o, proposer["name"], engine.knows(v, proposer["id"]), v["name"], o["text"])}},
                                     purpose="vote", bot=v["id"])["q"].get("yes", 0.5) for v in voters]
                say(f"    {key:8} yes on average {sum(odds) / len(odds):.2f} (from {min(odds):.2f} to {max(odds):.2f}); over a half: {sum(1 for p in odds if p > 0.5)} of {len(odds)} | {' '.join(f'{p:.2f}' for p in odds)}")
            g = {"id": "g1", "name": "Mirel", "sex": "she", "guest": "stranger", "pos": list(st["center"]), "here": True}
            for custom in ("", "welcome", "sendon"):
                st2 = json.loads(json.dumps(st))
                if custom: st2["laws"] = {custom: {"t": 0, "by": proposer["id"], "text": rules["laws"]["kinds"][custom]["text"]}}
                room = minds.room_for(st2, rules2, g)
                odds = [sched.decide(minds.situation(st2, rules2, v["id"]), {"q": {"type": "noul", "instructions": minds.ADMIT.format(g="Mirel", g_he="she", g_him="her", past="", room=room, name=v["name"])}},
                                     purpose="vote", bot=v["id"])["q"].get("yes", 0.5) for v in voters]
                say(f"    a stranger asks to stay, the town's custom: {custom or 'none':8} -> yes on average {sum(odds) / len(odds):.2f} (from {min(odds):.2f} to {max(odds):.2f}); over a half: {sum(1 for p in odds if p > 0.5)} of {len(odds)}")
        raise SystemExit(0)

    # 1. which custom
    say("\n=== 1. Which custom does the proposer propose? (three of the catalogue and one of its own making; the odds the decision model gives)")
    picked, own_top, own_drawn, rounds = collections.Counter(), 0, 0, 0
    rng = engine.Rng(7)
    for i, b in enumerate(grown[:8]):
        sit = minds.situation(state, rules, b["id"])
        for r in range(2):
            three = [keys[(i * 3 + r * 5 + k * 4) % len(keys)] for k in range(3)]
            three = list(dict.fromkeys(three))
            on = [offer(k, b["id"]) for k in three]
            crit = dict({o["id"]: o["gist"] for o in on}, own=minds.OWN_CUSTOM.format(**botlib.pro(b)))
            odds = sched.decide(sit, {"q": {"type": "choice", "instructions": minds.WHICH_CUSTOM.format(name=b["name"], **botlib.pro(b)), "criteria": crit}}, purpose="propose", bot=b["id"])["q"]
            drawn = minds.draw({k: v for k, v in (odds or {}).items() if k in crit}, minds.boldness(b), rng)
            top = max(odds, key=odds.get) if odds else "?"
            rounds += 1; own_top += top == "own"; own_drawn += drawn == "own"; picked[drawn] += 1
            say(f"  {b['name']:9} ({nature(b)}): " + ", ".join(f"{k} {v:.2f}" for k, v in sorted(odds.items(), key=lambda kv: -kv[1])) + f"  -> draws {drawn}")
    say(f"  in {rounds} rounds: a custom of its own had the best odds {own_top} times and was drawn {own_drawn} times; drawn: {dict(picked.most_common())}")

    # 2. the proposer's words
    say("\n=== 2. The proposer's words for each custom (the chat model); kept as said when they begin with “We”, are a whole sentence and say it, else the catalogue's plain words stand")
    kept = total = 0
    for i, key in enumerate(keys):
        for b in (grown[i % len(grown)], grown[(i + 4) % len(grown)]):
            o = offer(key, b["id"])
            text = T._chat(T._sit(state, rules, b["id"]) + society.CUSTOM_OF.format(name=b["name"], gist=o["gist"], **T._pro(b["id"])), 40, sentences=1, purpose="custom", bot=b["id"])
            ok = society.own_words(text, o) != o["text"] or text == o["text"]
            total += 1; kept += ok
            say(f"  {key:10} {b['name']:9} {'kept ' if ok else 'PLAIN'} | {text}")
    say(f"  {kept} of {total} kept in the proposer's own words")

    # 3. the votes
    say("\n=== 3. Does each of the others agree? (yes-odds of the decision model, told what the custom would change; and how they go with their nature: +1 exactly as the stand-in would vote, 0 not at all)")
    proposer = grown[0]
    voters = grown[1:]
    sits = {b["id"]: minds.situation(state, rules, b["id"]) for b in voters}
    table = {}
    for key in keys:
        o = offer(key, proposer["id"])
        odds = []
        for v in voters:
            ask = {"q": {"type": "noul", "instructions": minds.vote_words(o, proposer["name"], engine.knows(v, proposer["id"]), v["name"], o["text"])}}
            odds.append(sched.decide(sits[v["id"]], ask, purpose="vote", bot=v["id"])["q"].get("yes", 0.5))
        lean = [engine.leaning(state, rules, v, key) for v in voters]
        table[key] = odds
        say(f"  {key:10} yes on average {sum(odds) / len(odds):.2f} (from {min(odds):.2f} to {max(odds):.2f}); over a half: {sum(1 for p in odds if p > 0.5)} of {len(odds)}; with their nature: {pearson(odds, lean):+.2f}"
            f" | {' '.join(f'{p:.2f}' for p in odds)}")
    say("  the same question without what it would change (as a custom of someone's own making is asked): " +
        ", ".join(f"{key} {sum(sched.decide(sits[v['id']], {'q': {'type': 'noul', 'instructions': society.VOTE.format(p=proposer['name'], rel=engine.knows(v, proposer['id']), text=offer(key, proposer['id'])['text'], name=v['name'])}}, purpose='vote', bot=v['id'])['q'].get('yes', 0.5) for v in voters) / len(voters):.2f}"
                  for key in ("restday", "nightwatch", "sendon", "lanterns")))

    # 4. to give one up
    say("\n=== 4. A custom the town keeps, put to the vote again: the words of whoever wants it gone, and who wants to keep it (as many as that are against giving it up)")
    for key in ("restday", "doors", "nightwatch", "dusk", "lanterns"):
        for b in (grown[2], grown[5 % len(grown)]):
            o = dropping(key, b["id"])
            text = T._chat(T._sit(state, rules, b["id"]) + society.CUSTOM_DROP.format(name=b["name"], was=o["was"], **T._pro(b["id"])), 40, sentences=1, purpose="custom", bot=b["id"])
            ok = society.own_words(text, o) != o["text"]
            say(f"  {key:10} {b['name']:9} {'kept ' if ok else 'PLAIN'} | {text}")
        b = grown[2]
        o = dropping(key, b["id"])
        odds = [sched.decide(sits.get(v["id"]) or minds.situation(state, rules, v["id"]), {"q": {"type": "noul", "instructions": minds.vote_words(o, b["name"], engine.knows(v, b["id"]), v["name"], o["text"])}},
                             purpose="vote", bot=v["id"])["q"].get("yes", 0.5) for v in grown if v is not b]
        say(f"  {key:10} to keep it: yes on average {sum(odds) / len(odds):.2f} (from {min(odds):.2f} to {max(odds):.2f}); want to keep it: {sum(1 for p in odds if p > 0.5)} of {len(odds)}"
            f" | {' '.join(f'{p:.2f}' for p in odds)}")

    # 5. what a few call out
    say("\n=== 5. What a few call out (they are told what the custom would change, and which side each is on)")
    stage = lambda b: botlib.stage(b, state["tick"], rules)
    for key in ("restday", "lanterns"):
        o = offer(key, proposer["id"])
        vs = [{"id": v["id"], "name": v["name"], "rel": engine.knows(v, proposer["id"]), "how": {}, "card": society.card(v, stage(v)), "keen": 0.6 * v["traits"]["sociable"] + 0.4 * v["traits"]["stubborn"]} for v in voters]
        side = {v["id"]: p > 0.5 for v, p in zip(voters, table[key])}
        sure = {v["id"]: abs(p - 0.5) for v, p in zip(voters, table[key])}
        T.done.clear(); T.spoke = set()
        j = {"key": state["tick"], "bot": proposer["id"], "name": proposer["name"], "voters": vs, "proposed": o}
        import itertools
        T._debate(j, o["text"], side, sure, itertools.count())
        say(f"  {proposer['name']}: {o['text']}")
        for c in T.done:
            if "say" in c:
                say(f"     {names[c['bot']]} ({'for' if side[c['bot']] else 'against'}): {c['say']}")

    by = collections.defaultdict(list)
    for role, purpose, secs in asked:
        by[(role, purpose)].append(secs)
    say("\n=== how long the Tiiny took (seconds a request: median, the slowest; how many)")
    for (role, purpose), secs in sorted(by.items()):
        secs.sort()
        say(f"  {role:8} {purpose:8} {secs[len(secs) // 2]:.2f}  {secs[-1]:.2f}  ({len(secs)})")
except tiiny.Unavailable as e:
    say(f"\ncould not be asked: {e}")
finally:
    gave = sched.close() if sched else []
    if rec: rec.close()
    time.sleep(3)
    left = [m for m in dev.running()[0] if m in mine]
    if left:                                     # (something of the Tiiny's own was working with it at that moment: when that is over, it goes too)
        free_again()
        for m in left:
            if m not in dev.in_use():
                dev.unload(m); gave.append(m)
        time.sleep(3)
    after, _ = dev.running()
    say(f"\n(unloaded: {[m.split('/')[-1] for m in gave]})")
    say("loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
    log.close()
    shutil.rmtree(tmp, ignore_errors=True)
