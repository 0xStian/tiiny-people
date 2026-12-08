"""What a town's record knows, as plain sentences: for a question about the town as a whole ("who is new here?",
"has anyone come close to death?", "who builds here?"), which the chat model then answers from them and from
nothing else (society.Thoughts.town_answer).

No model is asked here and nothing is changed: every sentence is made from the world's state, its rules, its events
and its hourly copies. Each comes with what it is about, so that the page can lead to it: {"text", "kind", and where
there is one "t" (the moment) and "bot" (whom it is about)}."""
from . import bots as botlib
from . import engine
from . import progress

KINDS = ("site", "built", "born", "died", "joined", "turned", "gave", "bitten", "wolves", "taken", "storm", "raid", "titled", "dream", "pair", "declined", "bond",
         "made", "chronicle", "catch", "trade", "feast", "custom", "funeral", "herded",
         "ill", "recovered", "calamity", "burnt", "doused", "wed", "of_age", "founders", "verse", "painted", "year_named")
WEAK, DANGER, HUNGRY = 60.0, 30.0, 80.0        # health below which someone was weak, and was close to death; hunger from which someone went hungry


def _list(items) -> str:
    items = [str(x) for x in items if x]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""


def _sentences(text: str) -> list:
    out, cur = [], ""
    for ch in " ".join(str(text).split()):
        cur += ch
        if ch in ".!?" and len(cur) > 12:
            out.append(cur.strip()); cur = ""
    return out + ([cur.strip()] if cur.strip() else [])


def hardship(low, day_len: int) -> tuple:
    """How hard someone has had it, from what the hourly copies hold of them (record.lows): (a sentence, how bad it
    was: 0 never in danger, 1 weak once, 2 close to death)."""
    if not low:
        return "", 0
    (health, ht), (hunger, gt) = low["health"], low["hunger"]
    on = lambda t: f"on day {t // day_len + 1}"
    if health < DANGER:
        said, bad = f"came close to death {on(ht)}: {{his}} health fell to {round(health)} of 100", 2
    elif health < WEAK:
        said, bad = f"was weak {on(ht)}: {{his}} health fell to {round(health)} of 100", 1
    else:
        said, bad = f"has never been in danger: {{his}} health has not been below {round(health)} of 100", 0
    hours = low.get("hungry", 0)
    if hunger >= HUNGRY:
        said += f". The hungriest {{he}} has been was {on(gt)}" + (f"; {{he}} has gone hungry for {hours} hours in all" if hours > 1 else "")
    else:
        said += ", and {he} has never gone hungry"
    return said + ".", bad


def facts(record, state, rules, lows=None) -> list:
    """Everything worth telling, as sentences. `lows`: record.lows() (how hard each has had it); without it, nothing
    is said of that."""
    t, day, bots, gone = state["tick"], rules["day"], state["bots"], state["gone"]
    names = engine.names(state)
    n = lambda bid: names.get(bid, "someone")
    on = lambda at: f"on day {at // day + 1}"
    ev = {}
    for e in record.events(0, t, kinds=list(KINDS), limit=200000):
        ev.setdefault(e["k"], []).append(e)
    of = lambda kind: ev.get(kind, [])
    out = []
    add = lambda kind, text, at=None, bot=None, **more: out.append(dict({"kind": kind, "text": " ".join(text.split())}, **({"t": at, "day": at // day + 1} if at is not None else {}),
                                                                      **({"bot": bot} if bot in bots or bot in gone else {}), **more))
    lows = lows or {}
    trades = engine.trades(state, rules) if engine.since(rules, "skills", t) else {}
    trade_of = {b: (rules["skills"]["trades"][w], w) for w, b in trades.items()}
    tree = progress.tree(record, state, rules)
    now = engine.clock(state, rules)

    # -- the town itself
    she = sum(1 for b in bots.values() if b.get("sex") == "she")
    kids = sum(1 for b in bots.values() if botlib.stage(b, t, rules) == "child")
    stands = {}
    for b in state["buildings"].values():
        if b["done"]:
            stands[b["kind"]] = stands.get(b["kind"], 0) + 1
    stages = [s for s in tree["stages"] if s["state"] == "done" and s.get("t") is not None and s["t"] > record.first_tick()]
    grew = _list(f"{s['a']} {on(s['t'])}" for s in stages)
    wall = state.get("wall") or {}
    add("town", f"{state.get('name') or 'The town'} is {engine.age_name(state, rules, True)} of {len(bots)} inhabitants ({she} she, {len(bots) - she} he" + (f"; {kids} of them children" if kids else "") + f") on day {now['day'] + 1} of its "
        f"record, in {now['season']}." + (f" It became {grew}." if grew else "") + (" Nothing stands there yet" if not stands else f" {sum(stands.values())} things stand: ") + _list(f"{c} {k.replace('_', ' ')}{'s' if c != 1 and not k.endswith('s') else ''}" for k, c in sorted(stands.items(), key=lambda kv: -kv[1])[:8])
        + ("; a closed wall goes round it." if wall.get("closed") else "; a wall round it is being built." if wall else "."), always=True)
    died = of("died")
    add("town", "Nobody has died in the town so far." if not died else f"{len(died)} of the town have died: " + _list(f"{e['name']} ({on(e['t'])}, of {e.get('why', 'old age')})" for e in died[-8:]) + ".",
        died[-1]["t"] if died else None)

    # -- who came, and when: the founders, those born here, strangers taken in and sent on, whoever waits by the fire
    came = sorted([("born", e["t"], e["bot"], e) for e in of("born")] + [("joined", e["t"], e["bot"], e) for e in of("joined")], key=lambda x: x[1])
    for how, at, bid, e in came:
        b = bots.get(bid) or gone.get(bid) or {}
        if how == "born":
            add("came", f"{e['name']} was born in the town {on(at)}, the child of {_list(n(p) for p in e.get('parents', []))}." + ("" if bid in bots else f" {e['name']} is no longer alive."), at, bid)
        else:
            past = engine.past_of(state, rules, b) if b.get("past") or b.get("skill") else ""
            add("came", f"{e['name']} came to the town as a stranger and was taken in {on(at)}: at the assembly {e.get('yes', 0)} were for it and {e.get('no', 0)} against. {past}".strip(), at, bid)
    taken, births = [x for x in came if x[0] == "joined"], [x for x in came if x[0] == "born"]
    if taken:
        how, at, bid, e = taken[-1]
        b = bots.get(bid) or gone.get(bid) or {}
        add("sum", f"The newest to come to the town is {e['name']}, a stranger who arrived and was taken in {on(at)} ({e.get('yes', 0)} for it, {e.get('no', 0)} against). "
            + (engine.past_of(state, rules, b) + " " if b.get("past") or b.get("skill") else "")
            + (f"Before {botlib.pro(b)['him']} came {_list(x[3]['name'] + ' (' + on(x[1]) + ')' for x in taken[-4:-1][::-1])}." if len(taken) > 1 else f"{e['name']} is the only stranger the town has taken in."), at, bid)
    if births:
        how, at, bid, e = births[-1]
        add("sum", f"The newest born in the town is {e['name']}, {on(at)}, the child of {_list(n(p) for p in e.get('parents', []))}"
            + (f"; before that {_list(x[3]['name'] + ' (' + on(x[1]) + ')' for x in births[-4:-1][::-1])}" if len(births) > 1 else "") + ".", at, bid)
    if not came:
        add("sum", "Nobody new has come to the town since it was founded: everyone in it is one of its founders, and no child has been born here yet.")
    founders = sorted((b["name"] for b in list(bots.values()) + list(gone.values()) if not b.get("parents") and b.get("came") is None and b.get("id") not in {x[2] for x in came}))
    if founders:
        add("sum", f"The town's founders are these {len(founders)}: {_list(founders)}." + (f" Later the town took in {len(taken)} stranger{'s' if len(taken) != 1 else ''} ({_list(x[3]['name'] for x in taken)})" if taken else " No stranger has been taken in since")
            + (f", and {len(births)} child{'ren were' if len(births) != 1 else ' was'} born here ({_list(x[3]['name'] for x in births)})." if births else ", and no child has been born here yet."))
    sent = of("turned")
    if sent:
        add("came", f"{len(sent)} stranger{'s' if len(sent) != 1 else ''} asked to stay and {'were' if len(sent) != 1 else 'was'} sent on: " + _list(f"{e['name']} ({on(e['t'])}, {e.get('yes', 0)} for and {e.get('no', 0)} against)" for e in sent[-6:]) + ".", sent[-1]["t"])
    for gid, g in sorted((state.get("guests") or {}).items()):
        if g.get("guest") == "stranger":
            add("came", f"A stranger, {g['name']}, is in the town today and waits by the fire: at the next assembly {botlib.pro(g)['he']} will ask whether {botlib.pro(g)['he']} may stay. {engine.past_of(state, rules, g)}".strip(), t)

    # -- every inhabitant: who it is, what it does, where it lives and with whom, how hard it has had it
    laid, finished, given, got = {}, {}, {}, {}
    for e in of("site"):
        laid.setdefault(e["bot"], []).append(e)
    for e in of("built"):
        finished.setdefault(e["bot"], []).append(e)
    for e in of("gave"):
        given.setdefault(e["bot"], []).append(e)
        got.setdefault(e.get("to"), []).append(e)
    made = {}
    for e in of("made"):
        made[e["bot"]] = made.get(e["bot"], 0) + 1
    bites = {}
    for e in of("bitten"):
        bites.setdefault(e["bot"], []).append(e["t"])
    titled = {}
    for e in of("titled"):
        titled[e["bot"]] = e
    levels = (engine.since(rules, "houses", t) or {}).get("levels") or []
    worst = []
    for bid in sorted(bots, key=lambda k: int(k[1:])):
        b, w = bots[bid], botlib.pro(bots[bid])
        age, stage = botlib.age_days(b, t, rules), {"child": "a child", "elder": "old"}.get(botlib.stage(b, t, rules), "grown up")
        origin = (f"was born here {on(max(0, b['born']))}, the child of {_list(n(p) for p in b['parents'])}" if b.get("parents")
                  else f"came as a stranger and was taken in {on(b['came'])}" if b.get("came") is not None else "is one of the town's founders")
        title = titled.get(bid)
        add("who", f"{b['name']} ({b.get('sex') or 'one of them'}, {stage}, {age} days old) {origin}. The town calls {w['him']} {botlib.byname(b)}"
            + (f" since day {title['t'] // day + 1}, because {title['why']} (as it stood on that day)" if title and title.get("why") and title.get("title") == b.get("title") else "") + ".", bot=bid)
        skill = sorted(((v, k) for k, v in (b.get("skill") or {}).items() if v > 0), reverse=True)
        work = []
        if bid in trade_of:
            work.append(f"is the town's {trade_of[bid][0]}")
        words = {"wood": "cutting wood", "stone": "breaking stone", "build": "building", "farm": "the fields", "fish": "fishing", "weave": "weaving", "smith": "the smithy's work", "herd": "the sheep"}
        best = [f"{engine.level(rules, b, k)[1] or 'a beginner'} at {words.get(k, k)} ({v} pieces of that work)" for v, k in skill[:3]] if engine.since(rules, "skills", t) else []
        if best:
            work.append("is " + _list(best))
        mine = [e["kind"].replace("_", " ") for e in laid.get(bid, [])]
        if mine:
            work.append(f"laid out {len(mine)} of the town's buildings ({_list(sorted(set(mine))[:6])})")
        if finished.get(bid):
            work.append(f"set the last hand to {len(finished[bid])}")
        if made.get(bid):
            work.append(f"has made {made[bid]} things")
        if work:
            add("who", f"{b['name']} " + "; ".join(work).replace("; ", f"; {w['he']} ") + ".", bot=bid)
        home = state["buildings"].get(b.get("home") or "")
        mate = b.get("pair") if b.get("pair") in bots else None
        kin = sorted(o["name"] for o in bots.values() if bid in (o.get("parents") or ()))
        where = ("has no bed yet" if not home else f"lives in {levels[min(home.get('level', 1), len(levels)) - 1].get('name', 'a house') if levels else 'a house'}"
                 + (" of " + w["his"] + " own" if bid in (home.get("owners") or ()) else "") if home["kind"] == "house" else "sleeps in a shelter")
        friends = [n(o) for o, bond in sorted(b["bonds"].items(), key=lambda kv: (-kv[1]["l"], kv[0])) if o in bots and bond["l"] > 0.4][:3]
        sore = [f"{n(o)} ({why[0]})" for o, why in sorted((b.get("sore") or {}).items()) if o in bots]
        add("who", f"{b['name']} {where}" + (f", with {w['his']} mate {n(mate)}" if mate else "") + "." + (f" {w['His']} children: {_list(kin)}." if kin else "")
            + (f" {w['His']} closest friends are {_list(friends)}." if friends else "") + (f" {w['He']} is sore at {_list(sore)}." if sore else ""), bot=bid)
        said, bad = hardship(lows.get(bid), day)
        if said:
            low = lows[bid]
            near = [e for e in got.get(bid, []) if abs(e["t"] - low["hunger"][1]) <= day or abs(e["t"] - low["health"][1]) <= day] if bad or low["hunger"][0] >= HUNGRY else []
            helped = f" {_list(sorted({n(e['bot']) for e in near})[:3])} gave {w['him']} food then." if near else ""
            bitten = f" A wolf bit {w['him']} {_list(on(x) for x in bites[bid][:3])}." if bites.get(bid) else ""
            add("who", botlib.fill(f"{b['name']} {said}", b) + helped + bitten, low["health"][1] if bad else low["hunger"][1] if low["hunger"][0] >= HUNGRY else None, bid, bad=bad)
            worst.append((low["health"][0], low["health"][1], bid, bad, helped))
        if b.get("came_true") is not None:
            add("who", f"{b['name']} longed {botlib.dream(b)}, and that came true {on(b['came_true'])}.", b["came_true"], bid)
        else:
            add("who", f"{b['name']} longs {botlib.dream(b)}.", bot=bid)
        if given.get(bid):
            add("who", f"{b['name']} has given food to others {len(given[bid])} times, most to {_list(sorted({n(e.get('to')) for e in given[bid]})[:3])}.", given[bid][-1]["t"], bid)
    for e in died:
        low = lows.get(e["bot"])
        add("who", f"{e['name']} died {on(e['t'])} of {e.get('why', 'old age')}, {e.get('days', '?')} days old." + (f" {botlib.fill(e['name'] + ' ' + hardship(low, day)[0], gone.get(e['bot']) or {})}" if low and e["bot"] in gone else ""), e["t"], e["bot"])

    # -- the town as a whole, by what is asked most: who nearly died, who does which work, who built it, who belongs to whom
    if worst:
        worst.sort()
        health, at, bid, bad, helped = worst[0]
        w = botlib.pro(bots[bid])
        add("sum", (f"The nearest anyone in the town has come to death: {n(bid)}, whose health fell to {round(health)} of 100 {on(at)}.{helped}" if bad == 2
                    else f"The closest anyone in the town has come to death is {n(bid)}, whose health fell to {round(health)} of 100 {on(at)}: weak, but not close to dying.{helped}" if bad == 1
                    else f"The closest anyone in the town has come to death is {n(bid)}, whose health once fell to {round(health)} of 100 ({on(at)}). That is far from dying: nobody in the town has ever been weak or in danger.")
            + (f" Others who were weak or worse: {_list(n(x[2]) + ' (' + str(round(x[0])) + ' of 100, ' + on(x[1]) + ')' for x in worst[1:4] if x[3])}." if any(x[3] for x in worst[1:4]) else ""), at if bad else None, bid)
        hungry = sorted(((lows[k]["hunger"][0], lows[k].get("hungry", 0), lows[k]["hunger"][1], k) for k in bots if k in lows and lows[k]["hunger"][0] >= HUNGRY), reverse=True)
        add("sum", f"Who has gone hungry: {_list(n(k) + ' (' + on(at) + ((', ' + str(hours) + ' hours in all') if hours > 1 else '') + ')' for _, hours, at, k in hungry[:5])}." if hungry
            else "Nobody in the town has ever gone hungry for long: the store has always held enough.", hungry[0][2] if hungry else None, hungry[0][3] if hungry else None)
    came_n, turned_n = [e for e in of("wolves") if e.get("what") == "came"], [e for e in of("wolves") if e.get("what") == "turned"]
    if came_n or of("bitten") or of("taken"):
        nights, back = len(came_n), min(len(turned_n), len(came_n))
        add("sum", f"Wolves have come to the town on {nights} night{'s' if nights != 1 else ''}" + (f", the last time on day {came_n[-1]['t'] // day + 1}" if came_n else "")
            + (f". On {back} of those {nights} nights a watch at the tower turned them back" + (f"; on the other {nights - back} nobody stood watch" if nights > back else "") if back else ". No watch at the tower has turned them back yet")
            + (f". They bit {_list(sorted({n(e['bot']) for e in of('bitten')}))}" if of("bitten") else ". They have bitten nobody") + (f" and took {len(of('taken'))} sheep" if of("taken") else " and taken no sheep") + ".", came_n[-1]["t"] if came_n else None)
    if trades:
        add("sum", "Whom the town knows for which work, because nobody here has done more of it: " + _list(f"its {rules['skills']['trades'][w]} is {n(b)} ({engine.level(rules, bots[b], w)[1]}, {(bots[b].get('skill') or {}).get(w, 0)} pieces of that work)"
                                                                 for w, b in trades.items()) + ".")
    builders = sorted((((bots[k].get("skill") or {}).get("build", 0), len(laid.get(k, [])), k) for k in bots), reverse=True)
    if builders and builders[0][0]:
        top = builders[0][2]
        add("sum", f"Who builds the town: the most building work has been done by {_list(n(k) + ' (' + str(v) + ' pieces of it, ' + str(s) + ' buildings laid out)' for v, s, k in builders[:3] if v)}."
            + (f" {n(top)} is the one the town knows as its builder." if trades.get("build") == top else ""), bot=top)
    pairs = sorted({tuple(sorted((k, b["pair"]))) for k, b in bots.items() if b.get("pair") in bots})
    if pairs or of("born"):
        kids_of = lambda a, b: sorted(o["name"] for o in bots.values() if set(o.get("parents") or ()) == {a, b})
        said = [f"{n(a)} and {n(b)} are a pair; " + (f"their child{'ren are' if len(kids_of(a, b)) != 1 else ' is'} {_list(kids_of(a, b))}." if kids_of(a, b) else "they have no children.") for a, b in pairs]
        add("sum", (f"There {'are' if len(pairs) != 1 else 'is'} {len(pairs)} pair{'s' if len(pairs) != 1 else ''} in the town. " + " ".join(said) + " " if pairs else "Nobody in the town is a pair. ")
            + (f"{len(of('born'))} child{'ren have' if len(of('born')) != 1 else ' has'} been born here: {_list(e['name'] + ' (' + on(e['t']) + ')' for e in of('born')[-8:])}." if of("born") else "No child has been born here yet."))
    odds = sorted({tuple(sorted((k, o))) for k, b in bots.items() for o in (b.get("sore") or {}) if o in bots})
    if odds:
        add("sum", f"At odds with each other just now: {_list(n(a) + ' and ' + n(b) for a, b in odds[:6])}.")
    quarrels, mended = [e for e in of("bond") if e.get("quarrel")], [e for e in of("bond") if e.get("made_up")]
    if quarrels:
        add("sum", f"There have been {len(quarrels)} quarrels in the town; the last {on(quarrels[-1]['t'])}, between {n(quarrels[-1]['bot'])} and {n(quarrels[-1]['other'])}. " + (f"{len(mended)} times two of them have made it up again, the last time on day {mended[-1]['t'] // day + 1} ({n(mended[-1]['bot'])} and {n(mended[-1]['other'])})." if mended else "None has been made up yet."), quarrels[-1]["t"], quarrels[-1]["bot"])
    customs, held = state.get("customs") or [], engine.kept_customs(state, rules) if engine.since(rules, "laws", t) else []
    if customs:
        add("sum", "The customs the town lives by, of its own making: " + " ".join(f"“{c}”" for c in customs))
    if held:
        add("sum", "The customs of the town that change how it lives: " + " ".join(f"“{c['text']}” ({c['does']})" for c in held), held[-1].get("t"))
    fish = state.get("fish") or {}
    if fish.get("best") and fish.get("by") in names:
        add("sum", f"The biggest fish anyone here has caught: {fish['best']} cm, by {n(fish['by'])}.", bot=fish["by"])
    held = [(kind["name"], engine.holder(state, rules, key), (state.get("offices") or {}).get(key)) for key, kind in ((engine.offices(state, rules) or {}).get("kinds") or {}).items()]
    for name, b, o in held:            # who holds which office, since when
        if b:
            add("sum", f"The town's {name} is {b['name']}, chosen at the assembly {on(o['t'])} for a season.", o["t"], b["id"])
    for kind in engine.works_done(state, rules):       # its great works, and what each changes
        law = rules["laws"]["kinds"][kind]
        add("sum", f"The town has built {law['a']}, a great work. {law['does'].replace('Once it stands, ', 'Since it stands, ')}", (state.get("works") or {}).get("done", {}).get(kind))
    under = engine.work_under_way(state, rules)
    if under:
        b = engine.work_of_town(state, rules, under)
        add("sum", f"The town has decided to build {rules['laws']['kinds'][under]['a']}, a great work" + (f": stage {(b.get('level', 1) if b['done'] else 0) + 1} of {len(rules['works']['stages'])} is being built." if b else ", and has not marked out its place yet."))
    if engine.watcher(state, rules) and (state.get("watch") or {}).get("deeds"):       # what the town makes of whoever watches it
        yes, grown = engine.believers(state, rules)
        name, most = engine.watcher_name(state), sorted(engine.grown(state, rules), key=lambda b: (-engine.belief(b), int(b["id"][1:])))[:3]
        add("sum", f"{yes} of the {grown} grown inhabitants believe that someone watches over the town" + (f", and the town calls that someone {name}" if name else ", and the town has no name for that someone")
            + (f". Those who believe it most: {_list(b['name'] for b in most if engine.belief(b) > 0)}." if any(engine.belief(b) > 0 for b in most) else "."), (state["watch"].get("last") or {}).get("t"))
    if rules.get("ills"):              # hard times: who lies ill now, and who has been ill; what has come down on the town
        sick = engine.the_ill(state)
        if sick:
            add("sum", f"Ill with a fever just now: {_list(b['name'] for b in sick)}.", min(b["ill"]["t"] for b in sick))
        had = {}
        for e in record.events(0, t, kinds=["ill"], limit=20000):
            had.setdefault(e["bot"], []).append(e)
        if had:
            most = sorted(had.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:4]
            add("sum", f"Fevers in the town so far: {sum(len(v) for v in had.values())}, " + _list(f"{n(k)} {len(v)} time{'s' if len(v) > 1 else ''}" for k, v in most)
                + (" and others" if len(had) > 4 else "") + ".", next(iter(had.values()))[0]["t"])
        for e in record.events(0, t, kinds=["calamity", "burnt", "doused"], limit=200):
            what = {"flood": "the water came over its banks", "drought": "a drought began", "blizzard": "a blizzard came down on the town"}.get(e.get("kind")) if e["k"] == "calamity" else None
            if e["k"] in ("burnt", "doused"):
                whose = n(e["owners"][0]) + "'s house" if e.get("owners") else "a shelter"
                what = f"{whose} caught fire and burnt to the ground" if e["k"] == "burnt" else f"{whose} caught fire, and {_list(n(b) for b in e.get('by') or []) or 'the rain'} put it out"
            if what:
                add("sum", f"{on(e['t'])[:1].upper() + on(e['t'])[1:]} {what}.", e["t"])
    if engine.kin(state, rules):       # families: who is wed to whom, who has come of age, the founders
        for e in record.events(0, t, kinds=["wed", "of_age", "founders"], limit=2000):
            if e["k"] == "wed":
                add("who", f"{n(e['bot'])} and {n(e['other'])} were wed {on(e['t'])}" + (" before the whole town." if e.get("name") else "."), e["t"], e["bot"])
            elif e["k"] == "of_age":
                add("who", f"{n(e['bot'])} came of age {on(e['t'])} and took up the trade of a {e['name']}.", e["t"], e["bot"])
            else:
                add("sum", f"The last of those who founded the town, {e['name']}, died {on(e['t'])}.", e["t"], e["bot"])
    dog = next((q for q in engine._beasts(state, "dog") if q.get("owner")), None) if engine.since(rules, "dog", t) else None
    if dog:
        add("sum", f"The town has a dog{', ' + dog['name'] + ',' if dog.get('name') else ''} that stays with {n(dog['owner'])}.", dog.get("since"), dog["owner"])

    # -- what it has not reached yet: the next stage, and what in the tree is still open, under way or locked
    todo = [(node, br["name"]) for br in tree["branches"] for node in br["nodes"] if node["state"] != "done" and not node["key"].startswith("trade:")]
    nxt = tree["next"]
    need = (f"To be {nxt['a']} the town still needs " + _list(([f"{nxt['people'][1]} inhabitants (it has {nxt['people'][0]})"] if nxt["people"][0] < nxt["people"][1] else [])
            + ([f"{nxt['stands'][1]} things built (it has {nxt['stands'][0]})"] if nxt["stands"][0] < nxt["stands"][1] else []) + [h["name"] for h in nxt["has"] if not h["done"]]) + ". ") if nxt else ""
    need = need.replace("still needs . ", "needs nothing more: it is about to be one. ")
    add("sum", need + (f"What the town still lacks and has not reached yet: " + _list(f"{node['name']} ({'under way' if node['state'] == 'doing' else 'possible now' if node['state'] == 'open' else 'needs ' + _list(node.get('needs', []))})" for node, _ in todo[:10]) + "."
                       if todo else f"What the town still lacks: nothing. It has reached every one of the {tree['of']} things its record keeps track of (homes, food, what is made, the town's works, living together, the land)."
                       + ("" if nxt else " A city is the last stage there is, so there is nothing more for it to become.")))

    # -- what the town has reached, entry by entry (the Progress tab's tree), each with its day and who did it
    for br in tree["branches"]:
        for node in br["nodes"]:
            if node["state"] == "done" and node.get("t") is not None and node["t"] > record.first_tick() and not node["key"].startswith(("trade:", "place:")):
                add("first", f"{br['name']}: {node['name']}. The first time was on day {node['t'] // day + 1}" + (f" ({n(node['by'])})" if node.get("by") else "") + (f"; by now: {node['count']}" if node.get("count") else "") + ".", node["t"], node.get("by"))
            elif node["state"] in ("doing", "locked") and not node["key"].startswith("trade:"):
                add("first", f"{br['name']}: {node['name']} is " + ("under way" + (f" ({round(node['p'] * 100)}%)" if node.get("p") is not None else "") if node["state"] == "doing" else "not yet possible: it needs " + _list(node.get("needs", []))) + ".")
    for m in engine.found_places(state) if engine.since(rules, "marks", t) else ():
        word = engine.place_rule(rules, m["kind"])
        add("first", f"{n(m['found']['by'])} found {word['a']} out on the land {on(m['found']['t'])}" + (f"; it is called {m['name']}" if m.get("name") else "") + ".", m["found"]["t"], m["found"]["by"])

    # -- what the town has made its own (engine 28): its stone, its song, its years, its feasts, its paintings
    if engine.culture(state, rules):
        for x in engine.stone_lines(state):
            add("ours", f"Carved into the town's stone {on(x['t'])}, as {n(x['by'])} proposed: “{x['text']}”", x["t"], x["by"])
        for e in of("verse"):
            add("ours", f"{n(e['bot'])} sang a new verse of the town's song {on(e['t'])}" + (f", at {e['feast']}" if e.get("feast") else "") + f": “{e['text'].replace(chr(10), ' / ')}”", e["t"], e["bot"])
        for e in of("year_named"):
            add("ours", f"The year {e['year'] + 1} of the town is remembered as {e['name']}.", e["t"])
        for f in state.get("own_feasts") or []:
            add("ours", f"The town keeps {f['name']} every year, for on that day {f['why']}; {n(f['by'])} proposed it {on(f['t'])}.", f["t"], f["by"])
        for e in of("painted"):
            add("ours", f"{n(e['bot'])} painted the town {on(e['t'])}" + (f": “{e['words']}”" if e.get("words") else "."), e["t"], e["bot"])

    # -- the chronicle: what its chronicler wrote of each day
    for e in of("chronicle"):
        if e.get("text"):
            first = " ".join(part for part in _sentences(e["text"])[:2])
            add("day", f"The chronicle of day {e['day'] + 1}: {first[:330]}", e["day"] * day + day // 2)
    return out


def cosine(a, b) -> float:
    """How alike two of the embedding model's vectors are (0 where one is missing)."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = sum(x * x for x in a) ** 0.5, sum(y * y for y in b) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


def words(text: str) -> set:
    """The words of a text that carry something, for telling by words alone what bears on a question (where no
    embedding model is at hand)."""
    drop = {"the", "a", "an", "of", "in", "on", "to", "is", "are", "was", "were", "has", "have", "had", "and", "or", "who", "what", "which", "when", "where", "how", "any", "anyone", "them", "they",
            "it", "its", "his", "her", "he", "she", "their", "town", "that", "this", "with", "for", "from", "by", "at", "as", "been", "be", "one", "there", "did", "do", "does", "just", "so", "far", "you", "me", "tell", "about",
            "day", "days", "happen", "happened", "here", "some", "all", "not", "but", "then", "than", "into", "out", "came", "come", "person", "people"}
    return {_stem(raw) for raw in "".join(c.lower() if c.isalnum() else " " for c in text).split() if raw not in drop and (len(raw) >= 3 or raw.isdigit())}


def _stem(raw: str) -> str:
    """A word cut down to what its forms share: "builders", "building" and "build" are one; so are "couple" and "couples"."""
    raw = {"children": "child", "wolves": "wolf", "built": "build", "caught": "catch", "died": "death", "dead": "death"}.get(raw, raw)
    for end in ("ing", "ers", "er", "ed", "es", "s"):
        if raw.endswith(end) and len(raw) - len(end) >= 3:
            raw = raw[:-len(end)]
            break
    return raw[:-1] if raw.endswith("e") and len(raw) >= 5 else raw


# Words of a question that mean the same as words the record uses: so that "architect" finds the builder and "starve" the hungry, with or without an embedding model.
ALIKE = {"architect": "build", "construct": "build", "mason": "stone", "carpenter": "build", "new": "newest", "newcomer": "newest", "arriv": "newest", "arrive": "newest", "latest": "newest", "recent": "newest",
         "die": "death", "dead": "death", "dying": "death", "died": "death", "starv": "hungry", "starve": "hungry", "hunger": "hungry", "sick": "weak", "ill": "weak", "hurt": "weak", "danger": "death",
         "love": "pair", "couple": "pair", "married": "pair", "mate": "pair", "kid": "child", "baby": "child", "born": "child", "fight": "quarrel", "enemy": "odds", "enemies": "odds",
         "friend": "friends", "law": "customs", "rule": "customs", "custom": "customs", "best": "knows", "job": "work", "trade": "work",
         "founder": "founded", "found": "founded", "lack": "lacks", "miss": "lacks", "missing": "lacks", "need": "lacks", "next": "lacks"}
ALIKE = {_stem(k): _stem(v) for k, v in ALIKE.items()}          # (as the words of a text are cut: "couples" is "coupl" there)


def pick(question: str, all_facts: list, alike=None, most: int = 12, room: int = 2600, within: float = 0.6) -> list:
    """The facts that bear on a question, the likeliest first. `alike`: for each fact how alike it is to the question
    by the embedding model's reckoning (0 to 1), where there is one; words count beside it either way. What is always
    told (the town's own line) comes first. A day that is named ("on day 54") brings what happened on it; of the
    chronicle and of what was reached, a few at the most; a newer moment wins a little over an older one of the same
    weight; and what weighs less than `within` of the weightiest is left out (three are told at the least)."""
    import re
    asked = words(question)
    asked |= {ALIKE[w] for w in asked if w in ALIKE}
    days = {int(x) for x in re.findall(r"\bday\s+(\d+)", question.lower())}
    latest = max((f.get("t") or 0 for f in all_facts), default=0) or 1
    scored = []
    for i, f in enumerate(all_facts):
        hit = len(asked & words(f["text"])) / max(1, len(asked))
        score = ((alike[i] if alike and alike[i] is not None else 0.0) + 0.45 * hit) * {"sum": 1.2, "day": 0.85}.get(f["kind"], 1.0) + 0.03 * ((f.get("t") or 0) / latest) \
                + (0.1 * f.get("bad", 0) if asked & {"death", "weak", "hungry"} else 0.0) + (0.6 if f.get("day") in days else 0.0) + (0.3 if f["kind"] == "day" and f.get("day") in days else 0.0)
        scored.append((score, i))
    scored.sort(key=lambda x: (-x[0], x[1]))
    out, per = [f for f in all_facts if f.get("always")], {}
    used, best, told = sum(len(f["text"]) for f in out), scored[0][0] if scored else 0.0, 0
    for score, i in scored:
        f = all_facts[i]
        if f.get("always") or len(out) >= most or (told >= 3 and score < within * best):
            continue
        if per.get(f["kind"], 0) >= {"day": 3, "first": 4}.get(f["kind"], most) or used + len(f["text"]) > room:
            continue
        out.append(dict(f, score=round(score, 3)))
        used += len(f["text"])
        told += 1
        per[f["kind"]] = per.get(f["kind"], 0) + 1
    return out


_UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}


def numbers(text: str) -> set:
    """Every number a text names, in digits or in words up to 999 ("eighty-five", "one hundred and two")."""
    import re
    out, cur, running = set(), 0, False
    for w in re.findall(r"[A-Za-z]+|\d+", text.lower()) + [""]:
        if w in _UNITS or w in _TENS:
            cur, running = cur + _UNITS.get(w, 0) + _TENS.get(w, 0), True
        elif w == "hundred" and running:
            cur = max(1, cur) * 100
        elif w == "and" and running and cur >= 100:
            continue
        else:
            if running:
                out.add(cur)
            cur, running = 0, False
            if w.isdigit():
                out.add(int(w))
    return out


def unsupported(sentence: str, given: str, names) -> list:
    """What a sentence of an answer holds that the chronicler was not told: names of the town's people that do not
    stand in what it was given, and numbers over three that do not (a count of two or three it may make itself)."""
    import re
    foreign = [nm for nm in sorted(set(names)) if nm and re.search(r"\b" + re.escape(nm) + r"\b", sentence) and not re.search(r"\b" + re.escape(nm) + r"\b", given)]
    told = numbers(given)
    return foreign + [str(x) for x in sorted(numbers(sentence)) if x > 3 and x not in told]


def held(answer: str, given: str, names, question: str = "") -> tuple:
    """An answer without the sentences that name someone or give a number the chronicler was not told: (what is left,
    how many sentences were left out). Two habits of a small model go without being counted: the question said
    again before the answer, and "the record does not tell" added to an answer that has just told it."""
    import re
    plain = lambda text: re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()
    parts = _sentences(answer)
    if len(parts) > 1 and question and plain(parts[0]) == plain(question):
        parts = parts[1:]
    if len(parts) > 1:
        parts = [part for part in parts if not re.fullmatch(r"the (towns )?record does not tell", plain(part))] or parts[:1]
    kept = [part for part in parts if not unsupported(part, given, names)]
    return " ".join(kept), len(parts) - len(kept)
