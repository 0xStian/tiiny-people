"""What a town has reached, as a tree: the stages from camp to city, and branch by branch what it has done, what it
is at, what it could do now and what is still out of reach (with what that waits for).

Nothing is decided here and nothing is changed: it is made from the world's state at a moment, from its rules (what
unlocks what is read from them, so the tree is right for every world, an older one and a world maker's too), and
from what its record tells of when things happened and who did them."""
import re

from . import bots as botlib
from . import engine

# What the record is asked for: the kinds of event that say when something was reached, and by whom.
KINDS = ("age", "site", "built", "raised", "made", "paved", "wall", "herded", "lambs", "discovered", "wolves", "assembly", "custom", "feast", "pair", "born",
         "joined", "turned", "trade", "titled", "dream", "dog", "skilled", "deed", "wish", "granted", "unanswered", "elected", "work",
         "ill", "recovered", "calamity", "over", "burnt", "doused", "mended", "wed", "of_age", "taught", "founders", "verse", "painted", "year_named")
BRANCHES = (("homes", "Homes", "Where they sleep, and how fine it is"),
            ("food", "Food", "What feeds them"),
            ("making", "Making", "What they make, and what they make it with"),
            ("works", "The town’s works", "What stands for all of them"),
            ("together", "Living together", "What they have agreed on, kept and become to each other"),
            ("sky", "Whoever watches", "What they make of the one who watches over them"),
            ("hard", "Hard times", "What they have come through, and what helps them through it"),
            ("kin", "Generations", "Weddings, the young who come of age, and what the old pass on"),
            ("ours", "Their own", "What they have made their own: a song, words in stone, names for their years, feasts and paintings"),
            ("land", "The land", "What they know of the land round them"),
            ("trades", "Trades", "Whom the town knows for which work"))


ASKS = {"great_work": "a great work", "speaker": "a speaker"}     # what a stage asks for that is no building


def a_kind(rules, kind: str) -> str:
    """A kind of building in words, as the world itself names it: "a weaver's hut", "a meeting place"."""
    text = (rules["buildings"].get(kind) or {}).get("text") or ""
    short = re.split(r",|:| where | that | to ", text)[0].strip()
    return short or ("an " if kind[:1] in "aeiou" else "a ") + kind.replace("_", " ")


def tree(record, state, rules) -> dict:
    """{"t", "stages": [{"name", "a", "state": "done" | "next" | "later", "now", "t", "asks": [text]}],
    "next": {"name", "a", "people": [has, needs], "stands": [has, needs], "has": [{"name", "done"}]} or None,
    "branches": [{"key", "name", "about", "done", "of", "nodes": [node]}], "done", "of"}.
    A node: {"key", "name", "depth" (how far down its branch it hangs), "state": "done" | "doing" | "open" | "locked",
    and where there is something to say: "t" and "by" (when it was reached and who did it), "count" (how many there
    are, in words), "n" and "of" (the same in numbers, where a bar can show it), "p" (how far it is, 0 to 1),
    "needs": [what it waits for], "text", "items": [{"text", "sub", "t", "by"}], "look": {"building" | "place" |
    "bot": id} (where the camera can go)}."""
    t, bots, B = state["tick"], state["bots"], list(state["buildings"].values())
    since = lambda key: engine.since(rules, key, t)
    ev = {}
    for e in record.events(0, t, kinds=list(KINDS), limit=200000):
        ev.setdefault(e["k"], []).append(e)
    of = lambda kind: ev.get(kind, [])
    ages, now = engine.all_ages(rules, t) or [], engine.age(state, rules)
    stands = {}                                            # kind -> those of it that stand, oldest first
    for b in sorted(B, key=lambda b: (b.get("since", 0), b["id"])):
        if b["done"]:
            stands.setdefault(b["kind"], []).append(b)
    done_kinds = set(stands)
    founder = {e["building"]: e["bot"] for e in of("site") if e.get("building")}
    first_built = {}
    for e in of("built"):
        first_built.setdefault(e["kind"], e)
    who = lambda bid: bid if bid in bots or bid in state["gone"] else None
    some = lambda n, one, many=None: f"{n} {one if n == 1 else many or one + 's'}"

    def node(key, name, st, depth=0, **more):
        return dict({"key": key, "name": name, "depth": depth, "state": st}, **{k: v for k, v in more.items() if v not in (None, "", [], {})})

    def waits(rule, extra=()) -> list:
        """What a rule of the world still waits for: the buildings it needs, the age the town must have reached."""
        out = [a_kind(rules, k) for k in rule.get("needs", ()) if k not in done_kinds]
        if rule.get("age", 0) > now and ages:
            out.append(f"to be {ages[min(rule['age'], len(ages) - 1)]['a']}")
        return out + [x for x in extra if x]

    def built(kind, depth=0, name=None, rule=None, extra=()):
        """A kind of building: standing (since when, laid out by whom, how many), going up, possible now, or locked."""
        own = rules["buildings"].get(kind)
        if not own:
            return None
        rule = own if rule is None else rule
        have, sites, first = stands.get(kind, []), [b for b in B if b["kind"] == kind and not b["done"]], first_built.get(kind)
        going = max((min(1.0, b["progress"] / max(1, engine.work_of(rules, b))) for b in sites), default=None)
        name = name or a_kind(rules, kind)
        if have or first:
            b = have[0] if have else None
            return node(kind, name, "done", depth, t=first["t"] if first else None, by=who(founder.get(first["building"]) or first["bot"]) if first else who(b.get("by")),
                        n=len(have), count="none stands now" if not have else some(len(have), "stands", "stand") if len(have) > 1 else "", look={"building": b["id"]} if b else None,
                        text="" if going is None else f"another is going up: {round(going * 100)}%" if going >= 0.005 else "another is laid out")
        if sites:
            b = max(sites, key=lambda b: b["progress"])
            return node(kind, name, "doing", depth, p=round(going, 3), by=who(b.get("by")), look={"building": b["id"]})
        lacks = waits(rule, extra)
        return node(kind, name, "locked" if lacks else "open", depth, needs=lacks)

    def counted(key, name, events, depth=0, n=None, by="bot", unit=("time", "times"), text="", open_text="", **more):
        """Something that is reached the first time it happens, and counted from then on."""
        n = len(events) if n is None else n
        first = events[0] if events else None
        if not first and not n:
            return node(key, name, "open", depth, text=open_text, **more)
        return node(key, name, "done", depth, t=first["t"] if first else None, by=who(first.get(by)) if first and by else None, n=n, count=some(n, *unit) if unit else "", text=text, **more)

    # -- the stages: camp, village, town, city
    stages, nxt = [], None
    if ages:
        reached = {e["age"]: e["t"] for e in of("age")}
        for i, age in enumerate(ages):
            asks = ([f"{age['people']} inhabitants"] if age.get("people") else []) + ([f"{age['stands']} things built"] if age.get("stands") else []) \
                   + ["a closed wall round it" if k == "wall" else ASKS[k] if k in ASKS else a_kind(rules, k) for k in age.get("has", ())]
            stages.append(dict({"name": age["name"], "a": age["a"], "state": "done" if i <= now else "next" if i == now + 1 else "later", "asks": asks},
                               **({"now": True} if i == now else {}), **({"t": reached.get(i, record.first_tick() if i == 0 else None)} if i <= now else {})))
        want = engine._next_age(state, rules)
        if want:
            walled = bool((state.get("wall") or {}).get("closed"))
            nxt = {"name": want["name"], "a": want["a"], "people": want["people"], "stands": want["stands"],
                   "has": [{"name": "a closed wall round it" if k == "wall" else ASKS[k] if k in ASKS else a_kind(rules, k),
                            "done": walled if k == "wall" else bool(engine.works_done(state, rules)) if k == "great_work" else bool(engine.holder(state, rules, "speaker")) if k == "speaker" else k in done_kinds}
                           for k in ages[now + 1].get("has", ())]}

    out = {key: [] for key, _, _ in BRANCHES}
    add = lambda key, *nodes: out[key].extend(n for n in nodes if n)

    # -- homes: a shelter, a house of one's own, and how fine a house gets
    add("homes", built("shelter"))
    houses = since("houses")
    if houses and rules["buildings"].get("house"):
        add("homes", built("house", 1, rule=houses))
        mine = stands.get("house", [])
        levels = houses.get("levels") or []
        for lv in range(2, len(levels) + 1):               # (a house is of level 1 when it is built; levels[lv - 1] is the step up to lv)
            step, at = levels[lv - 1], [b for b in mine if b.get("level", 1) >= lv]
            first = next((e for e in of("raised") if e.get("level") == lv), None)
            rising = [b for b in mine if b.get("up") and b["up"].get("level") == lv]
            key, name = f"house{lv}", step.get("name") or f"a house of level {lv}"
            if at or first:
                add("homes", node(key, name, "done", lv, t=first["t"] if first else None, by=who(first["bot"]) if first else None, n=len(at), of=len(mine), count=f"{len(at)} of the {some(len(mine), 'house')}",
                                  look={"building": (at[0] if at else mine[0])["id"]} if (at or mine) else None,
                                  text=f"{len(rising)} more being raised" if rising else ""))
            elif rising:
                b = max(rising, key=lambda b: b["up"]["progress"] / max(1, b["up"]["work"]))
                add("homes", node(key, name, "doing", lv, p=round(min(1.0, b["up"]["progress"] / max(1, b["up"]["work"])), 3), by=who(b["up"].get("by")), look={"building": b["id"]}))
            else:
                below = [b for b in mine if b.get("level", 1) == lv - 1]
                lacks = waits(step, [] if below else [(levels[lv - 2].get("name") or "a house") + " first"])
                add("homes", node(key, name, "locked" if lacks else "open", lv, needs=lacks, text=step.get("good", "").replace("{he}", "one") if not lacks else ""))

    # -- food: what the land gives, fields, a store, sheep, the jetty, honey
    add("food", node("gather", "what the land gives: berries and fish", "done", 0, t=record.first_tick()))
    add("food", built("field", 1), built("store", 1))
    flocks = since("flocks")
    if flocks and rules["buildings"].get("pen"):
        sheep = engine._beasts(state, "sheep")
        add("food", built("pen", 1, extra=[] if sheep or stands.get("pen") else ["sheep on the land"]))
        penned = [q for q in sheep if q.get("pen")]
        if stands.get("pen") or of("herded"):
            add("food", counted("sheep", "sheep herded home", of("herded"), 2, n=len(penned), unit=("in the pen", "in the pen"), text=f"{sum(e.get('n', 0) for e in of('herded'))} brought in so far" if of("herded") else "",
                                open_text=f"{len(sheep) - len(penned)} wild ones graze on the far meadows" if len(sheep) > len(penned) else "",
                                look={"building": stands["pen"][0]["id"]} if stands.get("pen") else None))
            add("food", counted("lambs", "lambs in spring", of("lambs"), 3, n=sum(e.get("n", 0) for e in of("lambs")), by="", unit=("born", "born"), open_text="a pen with two sheep or more has lambs when spring comes"))
    if since("outposts"):
        add("food", built("jetty", 1))
    marks = since("marks") and state.get("marks")
    if marks and any(m["kind"] == "beetree" for m in marks.values()):
        m = next(m for m in sorted(marks.values(), key=lambda m: m["id"]) if m["kind"] == "beetree")
        add("food", node("honey", "honey from the bee tree", "done", 1, t=m["found"]["t"], by=who(m["found"]["by"]), look={"place": m["id"]}) if m.get("found")
            else node("honey", "honey", "locked", 1, needs=["a bee tree that stands somewhere out on the land, and that nobody has found yet"]))

    # -- making: the workshop and its tools, the weaver's hut, the kiln, the smithy
    make, tiers, made = since("make") or {}, since("tiers") or {}, state.get("made") or {}
    clothes = [k for k in (rules.get("clothes") or {}) if k in make]
    first_made = {}
    for e in of("made"):
        first_made.setdefault(e["what"], e)
        if e.get("tier"):
            first_made.setdefault(("tier", e["tier"]), e)

    def thing(key, name, items, at, depth, first, text="", extra=()):
        """Something that is made: made already (how many), possible now, or waiting for the place it is made at."""
        n = sum(made.get(k, 0) for k in items)
        place = stands.get(at, [])
        if n or first:
            return node(key, name, "done", depth, t=first["t"] if first else None, by=who(first["bot"]) if first else None, n=n, count=f"{n} made", text=text, look={"building": place[0]["id"]} if place else None)
        lacks = ([] if place else [a_kind(rules, at)]) + [x for x in extra if x]
        return node(key, name, "locked" if lacks else "open", depth, needs=lacks, text=text if not lacks else "")

    def tools(tier, depth, extra=()):
        rule = tiers[tier]
        names = [k for k in made if k.startswith(tier + " ")]
        return thing(f"tools:{tier}", f"{tier} tools", names, rule["at"], depth, first_made.get(("tier", tier)), text=f"whoever works with one is {rule['how']}" if rule.get("how") else "", extra=extra)

    def depth_of(kind, seen=()) -> int:                    # how far down the tree a building hangs: under the last thing it needs
        needs = [k for k in (rules["buildings"].get(kind) or {}).get("needs", ()) if k in shown and k not in seen]
        return 1 + max(depth_of(k, seen + (kind,)) for k in needs) if needs else 0

    if make or tiers:
        shown = [k for k in ("workshop", "weaver", "kiln", "smithy") if k in rules["buildings"]]
        for kind in shown:
            d = depth_of(kind)
            add("making", built(kind, d))
            for tier in tiers:
                if tiers[tier].get("at") == kind and not any(k in make for k in tiers[tier].get("from", ())):      # (tools of what is not itself made first: the stone ones)
                    add("making", tools(tier, d + 1))
            for item, rule in make.items():
                if rule.get("at") != kind or item in clothes or any(k in make for k in rule.get("from", ())):
                    continue
                add("making", thing(item, item, [item], kind, d + 1, first_made.get(item)))
                wear = [k for k in clothes if item in make[k].get("from", ())]          # what is made of it in turn: clothes of cloth, iron tools of iron
                if wear:
                    firsts = sorted((first_made[k] for k in wear if k in first_made), key=lambda e: e["t"])
                    many = lambda k: {"scarf": "scarves"}.get(k, k + "s")
                    add("making", thing("clothes", "clothes: " + ", ".join(many(k) for k in wear), wear, make[wear[0]]["at"], d + 2, firsts[0] if firsts else None,
                                        text=", ".join(some(made[k], k, many(k)) for k in wear if made.get(k)), extra=[] if made.get(item) else [f"{item} first"]))
                for tier in tiers:
                    if item in tiers[tier].get("from", ()):
                        add("making", tools(tier, d + 2, extra=[] if made.get(item) else [f"{item} first"]))

    # -- the town's works
    for kind in ("well", "meeting_place", "monument"):
        add("works", built(kind))
    ways = since("trails")
    if ways and ways.get("pave"):
        paved, pave = state.get("paved") or {}, ways["pave"]
        add("works", counted("paved", "ways paved with stone", of("paved"), 0, n=len(paved), unit=("stretch", "stretches")) if paved or of("paved")
            else node("paved", "ways paved with stone", "locked" if waits(pave) else "open", 0, needs=waits(pave), text="" if waits(pave) else "where many feet have worn a trail, stone can be laid"))
    span = since("bridges")
    if span and rules["buildings"].get("bridge"):
        add("works", built("bridge", 0, rule=span))
    ring = since("wall")
    if ring:
        wall = state.get("wall")
        if wall:
            parts = wall["parts"]
            strong = [q for q in parts if q["kind"] != "wall"]
            planned = next((e for e in of("wall") if e.get("what") == "planned"), None)
            closing = next((e for e in of("wall") if e.get("what") == "part" and e.get("done") == e.get("of")), None)
            add("works", node("wall", "a wall round the town, marked out", "done", 0, t=wall.get("t", planned["t"] if planned else None), by=who(wall.get("by")), count=some(len(parts), "part"),
                              look={"pos": list(parts[0]["tiles"][0])}))
            if strong:
                stood = sum(1 for q in strong if q["done"])
                firsts = next((e for e in of("wall") if e.get("what") == "part" and e.get("kind") != "wall"), None)
                add("works", node("gates", "its gates and towers", "done" if stood == len(strong) else "doing" if stood or any(q.get("progress") for q in strong) else "open", 1,
                                  t=firsts["t"] if firsts else None, by=who(firsts["bot"]) if firsts else None, n=stood, of=len(strong), count=f"{stood} of {len(strong)} stand",
                                  p=round(stood / len(strong), 3) if stood < len(strong) else None, look={"pos": list(strong[0]["tiles"][0])}))
            stood = sum(1 for q in parts if q["done"])
            add("works", node("closed", "the wall closed", "done", 1, t=closing["t"] if closing else None, by=who(closing["bot"]) if closing else None,
                              text="no storm undoes what is built behind it, and wolves stay outside") if wall.get("closed")
                else node("closed", "the wall closed", "doing", 1, p=round(stood / max(1, len(parts)), 3), n=stood, of=len(parts), count=f"{stood} of its {some(len(parts), 'part')} stand"))
        else:
            add("works", node("wall", "a wall round the town", "locked" if waits(ring) else "open", 0, needs=waits(ring)))
    if since("outposts"):
        add("works", built("lodge"), built("quarry"))
    plan = engine.works(state, rules)
    if plan:                           # the great works: decided on at an assembly, one at a time, and built by everyone in stages
        n_stages, under, city = len(plan["stages"]), engine.work_under_way(state, rules), next((i for i, a in enumerate(ages) if a["name"] == "city"), 3)
        raised = {}
        for e in of("work"):
            if e.get("done"):
                raised.setdefault(e["kind"], e)
        for kind in [k for k, b in rules["buildings"].items() if b.get("great")]:
            law, b = ((rules.get("laws") or {}).get("kinds") or {}).get(kind) or {}, engine.work_of_town(state, rules, kind)
            name, does = law.get("a", kind), law.get("does", "").replace("Once it stands, ", "")
            if engine.work_done(state, rules, kind):
                e = raised.get(kind)
                add("works", node(kind, name, "done", 0, t=e["t"] if e else None, by=who(e["bot"]) if e else None, look={"building": b["id"]}, text=does))
            elif b:
                job, level = engine.job_of(b), b.get("level", 1) if b["done"] else 0
                part = min(1.0, job["progress"] / max(1, engine.work_of(rules, b))) if job and not engine.lacking(b) else 0.0
                add("works", node(kind, name, "doing", 0, p=round((level + part) / n_stages, 3), n=level, of=n_stages, count=f"stage {level + 1} of {n_stages}", by=who(b.get("by")), look={"building": b["id"]},
                                  text=("still waits for " + ", ".join(f"{n} {r}" for r, n in sorted(engine.lacking(b).items()))) if job and engine.lacking(b) else ""))
            elif engine.wanted_work(state, rules) == kind:
                add("works", node(kind, name, "doing", 0, p=0.0, count="decided on", text="its place is still to be marked out"))
            else:
                lacks = ([f"to be {ages[city]['a']}"] if now < city and len(ages) > city else []) + (["the hot spring found"] if (law.get("needs") or {}).get("mark") and not engine.found_places(state, law["needs"]["mark"]) else []) \
                        + (["the great work that is under way finished"] if under else [])
                add("works", node(kind, name, "locked" if lacks else "open", 0, needs=lacks, text="" if lacks else "decided on at an assembly, and built by everyone in three stages"))

    # -- living together
    if since("assembly"):
        kept = [e for e in of("custom") if e.get("kept") and not e.get("drop")]
        add("together", counted("assembly", "the town talks things over", of("assembly"), 0, by="", unit=("assembly", "assemblies"), open_text="when the bell rings, whoever hears it comes together"))
        laws = since("laws")
        own, lives_by = [e for e in kept if not e.get("law")], state.get("customs") or []
        add("together", counted("customs", "customs of their own making", own, 1, n=len(lives_by) if lives_by or not own else 0, unit=("it lives by", "it lives by"),
                                text=f"{len(own)} taken up over time: a town keeps a handful, and the oldest fades" if len(own) > len(lives_by) else "",
                                items=[{"text": c} for c in lives_by], open_text="at an assembly someone may propose one"))
        if laws:
            held = engine.kept_customs(state, rules)
            most = int(laws.get("most", len(held)) or len(held))
            items = [{"text": c["text"], "sub": c.get("does", ""), "t": c.get("t"), "by": who(c.get("by"))} for c in held]
            took = next((e for e in kept if e.get("law")), None)          # the first one the town ever took up: reached then, whatever it holds now (a custom can be voted away again)
            add("together", node("laws", "customs that change how the town lives", "done" if held or took else "open", 1, n=len(held), of=most,
                                 count=f"{len(held)} of {most} held now" if held or took else "", t=took["t"] if took else min((c["t"] for c in held if c.get("t") is not None), default=None),
                                 by=who(took["bot"]) if took else None, items=items,
                                 text="" if held or took else "a day of rest, a night watch, a feast at full moon: proposed at an assembly, and kept if most are for it"))
    if since("feasts"):
        names = sorted({e["name"] for e in of("feast")})
        add("together", counted("feasts", "feasts kept", of("feast"), 0, by="", unit=("feast", "feasts"), text=", ".join(names[:4]) + (" …" if len(names) > 4 else ""), open_text="a feast is kept when its day comes and the store holds enough"))
    if since("pairs") or of("pair"):
        pairs = sorted({tuple(sorted((k, b["pair"]))) for k, b in bots.items() if b.get("pair") in bots})
        add("together", counted("pairs", "pairs", of("pair"), 0, n=len(pairs), unit=("pair now", "pairs now"), open_text="two who raise a child are a pair from then on"))
    born = of("born")
    add("together", counted("children", "children born here", born, 1 if (since("pairs") or of("pair")) else 0, unit=("child", "children"), text=", ".join(e["name"] for e in born[:6]) + (" …" if len(born) > 6 else ""),
                            open_text="a she and a he who are close, with a bed and food for one more"))
    if since("strangers"):
        sent = len(of("turned"))
        add("together", counted("strangers", "strangers taken in", of("joined"), 0, unit=("newcomer", "newcomers"), text=", ".join(e["name"] for e in of("joined")[:6]) + (" …" if len(of("joined")) > 6 else "") + (f" ({sent} sent on)" if sent else ""),
                                open_text=(f"{sent} asked and {'was' if sent == 1 else 'were'} sent on" if sent else "now and then a stranger comes and asks to stay")))
    if since("trader"):
        add("together", counted("trade", "trade with the trader", of("trade"), 0, unit=("exchange", "exchanges"), open_text="a trader comes by every few days, and takes what the town has to spare"))
    posts = engine.offices(state, rules)
    if posts:                          # the offices the town fills for a season
        first = {}
        for e in of("elected"):
            first.setdefault(e["office"], e)
        for key, kind in posts["kinds"].items():
            holder, e = engine.holder(state, rules, key), first.get(key)
            if holder or e:
                add("together", node(f"office:{key}", f"a {kind['name']}", "done", 0, t=e["t"] if e else None, by=holder["id"] if holder else None, look={"bot": holder["id"]} if holder else None,
                                     count=f"{len([x for x in of('elected') if x['office'] == key])} chosen so far" if e else "", text=kind["does"] if holder else "nobody holds it just now"))
            else:
                town_age = next((i for i, a in enumerate(ages) if a["name"] == "town"), posts.get("age", 2))
                lacks = ([f"to be {ages[min(posts.get('age', 0), len(ages) - 1)]['a']}"] if ages and now < posts.get("age", 0) else []) + (["a tower of the town's wall"] if kind.get("tower") and not any(
                    q["kind"] == "tower" and q["done"] for q in (state.get("wall") or {}).get("parts", ())) else [])
                add("together", node(f"office:{key}", f"a {kind['name']}", "locked" if lacks else "open", 0, needs=lacks, text="" if lacks else "chosen at an assembly from the two who have done most for it, for a season"))
    titles = since("titles")
    if titles:
        got = {}
        for e in of("titled"):
            got.setdefault(e.get("key") or e.get("title"), e)
        items = [{"text": f"{e['title']}: {e.get('why', '')}".rstrip(": "), "t": e["t"], "by": who(e["bot"])} for e in sorted(got.values(), key=lambda e: e["t"])]
        add("together", node("bynames", "bynames earned", "done" if got else "open", 0, n=len(got), of=len(titles), count=f"{len(got)} of {len(titles)}" if got else "",
                             t=items[0]["t"] if items else None, by=items[0]["by"] if items else None, items=items,
                             text="" if got else "whoever does something the town remembers is called by it"))
    if since("dreams"):
        came = of("dream")
        items = [{"text": e.get("dream", ""), "t": e["t"], "by": who(e["bot"])} for e in came]
        add("together", counted("dreams", "dreams come true", came, 0, unit=("dream", "dreams"), items=items, open_text="each of them has something they hope for"))
    if since("dog"):
        dog = next((q for q in engine._beasts(state, "dog") if q.get("owner")), None)
        stay = next((e for e in of("dog") if e.get("what") == "stays"), None)
        add("together", node("dog", f"a dog, {dog['name']}" if dog and dog.get("name") else "a dog", "done", 0, t=stay["t"] if stay else dog.get("since"), by=who(dog["owner"]), look={"bot": dog["owner"]},
                             text="stays with the one who was kind to it") if dog
            else node("dog", "a dog", "open", 0, text="a stray comes by now and then, and stays with whoever is kind to it"))

    # -- whoever watches: what was done to the town from outside it, what it believes, what it asked for and was given
    if engine.watcher(state, rules):
        deeds, asked, came, none = of("deed"), of("wish"), of("granted"), of("unanswered")
        yes, grown = engine.believers(state, rules)
        half = "half of the town to believe"
        add("sky", counted("deeds", "something nobody can explain", deeds, 0, by="", unit=("deed", "deeds"),
                           open_text="rain out of a clear sky, a crate by the fire, a light in the night: sent from the Sky tab, one a day"))
        add("sky", node("believers", "a town that believes someone watches", "done" if deeds and grown and 2 * yes >= grown else "doing" if deeds else "locked", 1, n=yes, of=grown,
                        p=round(min(1.0, 2 * yes / max(1, grown)), 3) if deeds and 2 * yes < grown else None, count=f"{yes} of {grown} believe it" if deeds else "",
                        needs=[] if deeds else ["something nobody can explain"]))
        add("sky", counted("wishes", "a wish spoken aloud", asked, 1, unit=("wish", "wishes"), text=f"{len(came)} came, {len(none)} did not" if came or none else "",
                           open_text="whoever believes may ask for what the town is short of, at the shrine or by the fire") if asked or deeds
            else node("wishes", "a wish spoken aloud", "locked", 1, needs=["someone to believe"]))
        add("sky", counted("granted", "a wish answered", came, 2, unit=("time", "times"), open_text="granted from the Sky tab, or because the sky brought it by itself") if asked
            else node("granted", "a wish answered", "locked", 2, needs=["a wish spoken aloud"]))
        if rules["buildings"].get("shrine"):
            add("sky", built("shrine", 1, extra=[] if deeds and grown and yes / grown >= rules["buildings"]["shrine"].get("believers", 0) else [half]))
        named = next((e for e in of("custom") if e.get("law") == "calls" and e.get("kept")), None)
        name = engine.watcher_name(state)
        if (since("laws") or {}).get("kinds", {}).get("calls"):
            add("sky", node("name", f"a name for whoever watches: {name}" if name else "a name for whoever watches", "done" if name else "open" if deeds and grown and 2 * yes >= grown else "locked", 1,
                            t=named["t"] if named and name else None, by=who(named["bot"]) if named and name else None, needs=[] if name or (deeds and grown and 2 * yes >= grown) else [half],
                            text="" if name else "proposed at an assembly, and kept if most are for it"))

    # -- hard times: only where the town has them, or has had them
    if since("hard") and (state.get("hard") or of("ill") or of("calamity")):
        sick, well = of("ill"), of("recovered")
        add("hard", counted("fevers", "a fever seen through", well, 0, unit=("fever", "fevers"), text=f"{len(sick)} fell ill in all" if sick else "",
                            open_text="a cold night, hunger or age brings a fever, and it is caught from one another: rest, someone by one's side and a remedy see it through"))
        if rules["buildings"].get("healer"):
            add("hard", built("healer", 1))
        brewed = [e for e in of("made") if e.get("what") == "remedy"] if "remedy" in make else []
        add("hard", counted("remedy", "a remedy", brewed, 2, unit=("brewed", "brewed"), open_text="brewed from three herbs at the healer's hut: it halves what is left of a fever")
            if brewed or "healer" in done_kinds else node("remedy", "a remedy", "locked", 2, needs=[a_kind(rules, "healer")]))
        title = (state.get("titles") or {}).get("healer")
        if (rules.get("titles") or {}).get("healer"):
            add("hard", node("healer_title", "the Healer", "done" if title else "open", 1, by=who(title), look={"bot": title} if title in bots else None,
                             text="" if title else "whoever sees three through a fever is called so"))
        for kind, v in rules["calamities"]["kinds"].items():
            struck = [e for e in of("calamity") if e["kind"] == kind]
            if kind == "fire":
                out_, lost = [e for e in of("doused")], [e for e in of("burnt")]
                add("hard", counted("fire", "a fire put out", out_, 0, by="", unit=("fire", "fires"), text=f"{some(len(lost), 'house')} burnt down" if lost else "",
                                    open_text=v["does"]) if out_ or lost else node("fire", "a fire put out", "open", 0, text=v["does"]))
            else:
                add("hard", counted(kind, {"flood": "a flood withstood", "drought": "a drought come through", "blizzard": "a blizzard weathered"}[kind], struck, 0, by="",
                                    unit=("time", "times"), open_text=v["does"]))

    # -- generations: weddings, coming of age, the old teaching the young, and the founders' passing
    if since("kin"):
        wed = [e for e in of("wed") if e.get("name")]
        add("kin", counted("wedding", "a wedding", wed, 0, unit=("wedding", "weddings"), items=[{"text": e["name"], "t": e["t"], "by": who(e["bot"])} for e in wed][:12],
                           open_text="two who are close may ask each other to share a roof; the town keeps the wedding with a feast"))
        grown_up = of("of_age")
        add("kin", counted("of_age", "a young one come of age", grown_up, 0, unit=("young one", "young ones"), items=[{"text": f"{e.get('name', 'a trade')}", "t": e["t"], "by": who(e["bot"])} for e in grown_up][:12],
                           open_text="on the day a child is grown it takes up a trade, and is given the tool for it"))
        shown = [e for e in of("taught") if e.get("level")]
        add("kin", counted("taught", "a trade passed on", shown, 1, unit=("time", "times"), open_text="the skilled show the young how the work is done"))
        gone_f = next(iter(of("founders")), None)
        founders = [b for b in bots.values() if not b.get("parents") and b.get("came") is None]
        add("kin", node("founders", "the founders' time over", "done" if gone_f else "open", 0, t=gone_f["t"] if gone_f else None, by=who(gone_f["bot"]) if gone_f else None,
                        text=f"{gone_f['name']} was the last of them" if gone_f else f"{some(len(founders), 'founder is', 'founders are')} still alive"))

    # -- their own culture: the town's song, its stone, its years, its own feasts, its paintings
    if since("culture"):
        add("ours", counted("verse", "a verse of the town's song", of("verse"), 0, unit=("verse", "verses"), items=[{"text": e["text"].replace("\n", " / "), "t": e["t"], "by": who(e["bot"])} for e in of("verse")][-12:],
                            open_text="at every feast one of them adds a verse about what has happened since the last one (written by the Tiiny's chat model)"))
        lines = engine.stone_lines(state)
        add("ours", node("stone", "words in the town's stone", "done" if lines else "open" if "monument" in done_kinds else "locked", 0, t=lines[0]["t"] if lines else None,
                         by=who(lines[0]["by"]) if lines else None, n=len(lines) or None, count=some(len(lines), "line") if lines else "", items=[{"text": x["text"], "t": x["t"], "by": who(x["by"])} for x in lines],
                         needs=[] if lines or "monument" in done_kinds else [a_kind(rules, "monument")], text="" if lines else "the town votes on words to carve into its monument: first for its founding, later for what it lives through"))
        named = of("year_named")
        add("ours", counted("year", "a year with a name", named, 0, by="", unit=("year", "years"), items=[{"text": f"year {e['year'] + 1}: {e['name']}", "t": e["t"]} for e in named][-12:],
                            open_text="when a year ends, the chronicler names it after what the town remembers of it"))
        own = [e for e in of("custom") if e.get("law") == "feastday" and e.get("kept")]
        add("ours", counted("own_feast", "a feast of their own", own, 0, unit=("feast", "feasts"), items=[{"text": e.get("feast", ""), "t": e["t"], "by": who(e["bot"])} for e in own],
                            open_text="an assembly may found a feast for a day the town remembers, kept every year after"))
        add("ours", counted("painting", "a painting of the town", of("painted"), 0, unit=("painting", "paintings"),
                            open_text="at the end of each season one of them paints the town, on the Tiiny's picture model"))

    # -- the land
    if marks:
        seen, parts = engine.looked(state, rules)
        add("land", node("looked", "the land looked at", "done" if seen >= parts else "doing", 0, n=seen, of=parts, p=round(seen / max(1, parts), 3) if seen < parts else None,
                         count="all of it" if seen >= parts else f"{seen} of its {parts} parts"))
        found = engine.found_places(state)
        for m in found:
            word = engine.place_rule(rules, m["kind"])
            add("land", node(f"place:{m['id']}", m.get("name") or f"the {word['word']}", "done", 1, t=m["found"]["t"], by=who(m["found"]["by"]), look={"place": m["id"]},
                             text=f"{word['a']}, to the {engine.compass(state['center'], m['pos'])}" if m.get("name") else f"to the {engine.compass(state['center'], m['pos'])}"))
        left = len(marks) - len(found)
        if left:
            add("land", node("places", "one more place out there" if left == 1 else f"{left} more places out there", "open", 1, text="nobody has found " + ("it" if left == 1 else "them") + " yet: whoever walks where nobody has looked may"))
    wolves = since("wolves")
    if wolves and wolves.get("kind", "none") != "none":
        came, turned = [e for e in of("wolves") if e.get("what") == "came"], [e for e in of("wolves") if e.get("what") == "turned"]
        add("land", counted("wolves", "wolves turned back", turned, 0, unit=("night", "nights"), text=f"of the {some(len(came), 'night')} they came" if came else "",
                            open_text=(f"they have come on {len(came)} night{'' if len(came) == 1 else 's'}" if came else "on winter nights they may come") + ": a watch at a tower turns them back"))

    # -- trades: whom the town knows for which work
    skills = since("skills")
    if skills and skills.get("trades"):
        known = engine.trades(state, rules)
        for work, trade in skills["trades"].items():
            where = sorted({r["at"] for r in list(make.values()) + list(tiers.values()) if r.get("skill") == work and r.get("at")} | ({"pen"} if work == "herd" else set()))
            if work == "herd" and not flocks:
                continue
            first = next((e for e in of("skilled") if e.get("work") == work), None)
            if work in known:
                b = bots[known[work]]
                add("trades", node(f"trade:{work}", f"the town’s {trade}", "done", 0, t=first["t"] if first else b.get("came"), by=known[work], look={"bot": known[work]},
                                   text=f"{engine.level(rules, b, work)[1]}: {b['skill'].get(work, 0)} pieces of that work"))
            else:
                lacks = [a_kind(rules, k) for k in where if k in rules["buildings"] and k not in done_kinds] if where and not any(k in done_kinds for k in where) else []
                add("trades", node(f"trade:{work}", f"a {trade}", "locked" if lacks else "open", 0, needs=lacks, text="" if lacks else "nobody is practised at it yet"))

    branches = [{"key": key, "name": name, "about": about, "done": sum(1 for n in out[key] if n["state"] == "done"), "of": len(out[key]), "nodes": out[key]} for key, name, about in BRANCHES if out[key]]
    return {"t": t, "stages": stages, "next": nxt, "branches": branches, "done": sum(b["done"] for b in branches), "of": sum(b["of"] for b in branches)}
