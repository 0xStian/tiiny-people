"""Worlds made by earlier versions: do they open, go on, and show their past? (Copies; stand-in minds.)
usage: oldworlds.py A.db B.terrarium …"""
import glob, os, shutil, sqlite3, sys, tempfile
sys.path.insert(0, os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); sys.dont_write_bytecode = True
from town import host as hosts, engine, server
files = sorted(set(sys.argv[1:]))
tmp = tempfile.mkdtemp(dir=".")
ok = True
for f in files:
    wid = os.path.splitext(os.path.basename(f))[0].split("-day")[0]      # (a world saved from the page is called name-dayN.terrarium)
    data = os.path.join(tmp, wid + "-" + str(abs(hash(f)) % 1000)); os.makedirs(data)
    shutil.copy(f, os.path.join(data, wid + ".db"))
    made = "?"
    try:
        db = sqlite3.connect(f); made = dict(db.execute("SELECT key, value FROM meta").fetchall()).get("engine", "?"); db.close()
    except Exception as e:
        made = f"? ({e})"
    try:
        h = hosts.Host(data, os.path.join(tmp, "no-config.json"), minds="stand-in")
        known = h.ids()
        live = h.open(known[0], sync=True)
        t0 = live.state["tick"]
        # she and he: everyone has become one of the two, whoever had a voice of the model's own by that voice; the rules have the assembly
        bots = list(live.state["bots"].values())
        voiced = live.record.named_voices()
        by_voice = sum(1 for b in bots if b["id"] in voiced and {"F": "she", "M": "he"}.get(voiced[b["id"]][:1]) == b.get("sex"))
        assert all(b.get("sex") in ("she", "he") for b in bots + list(live.state["gone"].values())), "someone is neither she nor he"
        assert "assembly" in live.rules, "the rules know no assembly"
        land = {}
        for n in live.state["nodes"].values(): land[n["kind"]] = land.get(n["kind"], 0) + 1
        assert all(k in live.rules for k in ("make", "tools", "tiers", "clothes", "skills")) and all(land.get(k) for k in ("reeds", "clay", "ore")), f"no new land: {land}"
        she = sum(1 for b in bots if b["sex"] == "she")
        # a town that grows outward: the rules for it hold from now on; its land is as it was
        new = ("ages", "trails", "bridges", "houses", "wall", "stores")
        was = int(made) if str(made).isdigit() else 0
        assert all(k in live.rules for k in new) and "house" in live.rules["buildings"] and ("islet" not in live.rules or was >= 13), "the rules lack what a town grows outward by"     # (a land from before islands gets none)
        assert was >= 13 or all(live.rules["since"].get(k) == t0 for k in new), f"not from now on: {live.rules.get('since')}"
        rows0 = list(live.state["rows"])
        site = engine._bridge_site(live.state, live.rules)
        # town life, and what comes from outside: the rules for them hold from now on (for a world the version in the making made: from its first day)
        life, wild = ("pairs", "dreams", "feasts", "funerals", "moots", "walks"), ("wolves", "flocks", "trader", "strangers")
        assert all(k in live.rules for k in life + wild) and "pen" in live.rules["buildings"], "the rules lack town life, or what comes from outside"
        assert live.rules["trader"].get("keep_food") and live.rules["skills"]["trades"].get("herd") == "shepherd", "the rules lack what the last version added"
        assert all((live.rules.get("since") or {}).get(k) == t0 for k in life if was < 14) and all((live.rules.get("since") or {}).get(k) == t0 for k in wild if was < 15), f"not from now on: {live.rules.get('since')}"
        assert "sheep" in live.state.get("seeded", []), "its land has no sheep"
        # the town as a show: from now on a sleep at night lasts until morning
        assert live.rules.get("sleep", {}).get("through") and (was >= 17 or live.rules["since"].get("sleep") == t0), f"nobody sleeps through the night: {live.rules.get('sleep')}"
        # no path through a field: the rule holds from now on, and whatever lay under something was taken up when it was opened
        under = lambda s: sorted(f"{b['pos'][0]},{b['pos'][1]}" for b in s["buildings"].values() if b["kind"] != "bridge" and (f"{b['pos'][0]},{b['pos'][1]}" in (s.get("paved") or {}) or f"{b['pos'][0]},{b['pos'][1]}" in (s.get("trails") or {})))
        assert live.rules.get("crops", {}).get("step") == 3 and (was >= 20 or live.rules["since"].get("crops") == t0) and "ways" in live.state["seeded"], f"the rules for fields and paths are missing: {live.rules.get('crops')} {live.state.get('seeded')}"
        assert not under(live.state), f"a path still lies under something: {under(live.state)}"
        # customs that count: the catalogue holds from now on; the customs the town has stay as they are, as words
        assert len(live.rules.get("laws", {}).get("kinds", {})) == 22 and (was >= 21 or live.rules["since"].get("laws") == t0), f"the catalogue of customs is missing: {list(live.rules.get('laws', {}).get('kinds', {}))}"
        assert all(k in live.rules for k in ("titles", "dog", "visions")) and (was >= 22 or all(live.rules["since"].get(k) == t0 for k in ("titles", "dog", "visions"))), "the rules lack bynames, the dog or sent dreams"
        assert live.rules.get("choices", {}).get("child_days") == 4 and (was >= 23 or live.rules["since"].get("choices") == t0), "the rules lack what 6.1 added (late choices, the days between two askings for a child)"
        assert live.rules.get("play", {}).get("go") == 10 and (was >= 24 or live.rules["since"].get("play") == t0), "the rules lack what 6.4 added (an inhabitant led by whoever watches)"
        # whoever watches (7.0): known from now on; nothing has happened to the town yet, so nobody believes anything, and a deed can be done
        assert live.rules.get("watcher", {}).get("deeds") == 1 and (was >= 25 or live.rules["since"].get("watcher") == t0) and "shrine" in live.rules["buildings"] and "heard" in live.rules["titles"], "the rules lack what 7.0 added (whoever watches)"
        assert not live.state.get("watch") and engine.believers(live.state, live.rules)[0] == 0 and engine.deed_fits(live.state, live.rules, "sign") == "" and engine.watcher(dict(live.state, tick=t0 - 1), live.rules) is None or was >= 25, "an older town knows of whoever watches before its time"
        # after the city (7.1): great works, offices and the fifth stage are known from now on; nobody holds an office yet, nothing is decided
        assert len(live.rules.get("works", {}).get("stages", [])) == 3 and sorted(live.rules.get("offices", {}).get("kinds", {})) == ["captain", "keeper", "speaker"] and live.rules.get("greater", {}).get("people") == 24 \
            and (was >= 26 or all(live.rules["since"].get(k) == t0 for k in ("works", "offices", "greater"))) and all(live.rules["buildings"].get(k, {}).get("great") for k in ("lighthouse", "mill", "school", "bathhouse")), "the rules lack what 7.1 added (great works, offices, the great city)"
        assert was >= 26 or (not live.state.get("offices") and not live.state.get("works") and len(engine.all_ages(live.rules, t0) or ()) == 5 and len(engine.all_ages(live.rules, t0 - 1) or ()) in (0, 4)
                             and not any(engine.fits(dict(live.state, tick=t0 - 1), live.rules, k) for k in ("lighthouse", "mill", "school", "bathhouse"))), "an older town knows of what comes after the city before its time"
        # hard times and generations (7.2): known from now on; hard times are off for a town from before (they are switched on in Settings), weddings and the rest are not
        assert all(k in live.rules for k in ("hard", "ills", "calamities", "kin")) and (was >= 27 or all(live.rules["since"].get(k) == t0 for k in ("hard", "ills", "calamities", "kin"))) \
            and live.rules["buildings"].get("healer", {}).get("hard") and "remedy" in live.rules["make"] and "herbs" in live.rules["nodes"], "the rules lack what 7.2 added (hard times, generations)"
        assert was >= 27 or (not live.state.get("hard") and not engine.ills(live.state, live.rules) and not live.state.get("calamity") and "herbs" not in live.state.get("seeded", [])
                             and not any(n["kind"] == "herbs" for n in live.state["nodes"].values())), "an older town has hard times without anyone switching them on"
        # their own culture (7.3): known from now on; a town from before remembers its founding, has carved nothing, keeps no feast of its own and has named no year
        assert live.rules.get("culture", {}).get("stone") == 12 and all(k in live.rules["laws"]["kinds"] for k in ("carve", "feastday")) and (was >= 28 or live.rules["since"].get("culture") == t0), \
            "the rules lack what 7.3 added (their own culture)"
        assert was >= 28 or ([m["short"] for m in engine.moments(live.state, live.rules)] == ["the founding"] and not live.state.get("stone") and not live.state.get("own_feasts")
                             and not live.state.get("years") and engine.moments(dict(live.state, tick=t0 - 1), live.rules) == []), "an older town has a culture of its own before its time"
        own0, kept0 = list(live.state["customs"]), sorted(engine.laws(live.state, live.rules))
        assert was >= 21 or not kept0, f"a world from before keeps customs that count: {kept0}"
        sheep0 = len(engine._beasts(live.state, "sheep"))
        seen, grew, came, chose, quiet, voted, earned, chosen = [], [], [], [0, 0], 0, [], [], []
        for i in range(5 * 1440):                    # five days on: through bells and assemblies, a trader's visit, and into what is new
            quiet += engine.all_asleep(live.state, live.rules)
            deed = [{"deed": "sign"}] if i == 400 else [{"deed": "gift", "what": "wood"}] if i == 2 * 1440 + 400 else []      # whoever watches does two deeds in those days: they are commands like any other
            for e in (live.town.apply(live.town.think() + deed) if deed else live.town.turn()):
                if e["k"] == "choose": chose[0] += 1; chose[1] += engine.clock(live.state, live.rules)["night"]
                if e["k"] in ("tale", "ambition", "founded", "relic"): chosen.append("ROUND8:" + e["k"])
                if e["k"] in ("bell", "assembly", "dispersed", "born"): seen.append(e["k"])
                if e["k"] in ("titled", "dog"): earned.append(e.get("title") or "the dog " + e["what"])
                if e["k"] == "custom": voted.append(((e.get("drop") and "give up " + e["drop"]) or e.get("law") or "its own", e["kept"]))
                if e["k"] == "elected": chosen.append(f"{e['office']} {e['yes']}:{e['no']}")
                if e["k"] == "work": chosen.append(f"{e['kind']} stage {e['level']}")
                if e["k"] in ("wed", "of_age", "promised", "founders"): chosen.append(e["k"])
                if e["k"] in ("ill", "omen", "calamity"): chosen.append("HARD:" + e["k"])
                if e["k"] in ("year_named", "verse", "painted") or (e["k"] == "custom" and e.get("law") in ("carve", "feastday")): chosen.append(f"OURS:{e['k']}:{e.get('year', e.get('law', ''))}")
                if e["k"] in ("guest", "trade", "herded", "wolves", "joined", "turned", "taken", "raid", "bitten", "lambs") and e.get("what") not in ("left", "gone"):
                    came.append(e["k"] + (":" + str(e.get("kind") or e.get("what")) if e["k"] in ("guest", "wolves") else ""))
                if e["k"] == "age" or (e["k"] in ("site", "built") and e["kind"] in ("house", "bridge")) or e["k"] in ("raised", "wall", "paved"):
                    grew.append(e["k"] + ":" + str(e.get("name") or e.get("kind") or e.get("what") or e.get("n")))
        assert live.state["rows"] == rows0, "its land has changed"
        assert not [c for c in chosen if c.startswith("ROUND8:")] and not any(k in live.rules for k in ("lives", "storyteller", "places")) and "rubble" not in live.rules["nodes"] and not live.state.get("land") and not live.state.get("tales") \
            and not [m for m in (live.state.get("marks") or {}).values() if m["kind"] in ("ruins", "waterfall", "cave", "pond")], \
            f"a town from before round 8 was given what round 8 added: {[c for c in chosen if c.startswith('ROUND8:')]}"
        assert (live.state.get("watch") or {}).get("deeds") == 2 and any(b.get("belief") for b in live.state["bots"].values()), f"two deeds were done to it, and it shows nothing of them: {live.state.get('watch')}"
        assert live.state["customs"][:len(own0)] == own0, "a custom it had is gone"
        assert not [c for c in chosen if c.startswith("HARD:")] or was >= 27, f"an older town had hard times nobody switched on: {chosen}"
        ended = [int(k) for k in (live.state.get("years") or {})]
        assert all((n + 1) * engine.year_days(live.rules) * live.rules["day"] >= (live.rules.get("since") or {}).get("culture", 0) for n in ended), f"a year that ended before the town had names got one: {ended}"
        held = {k: o["bot"] for k, o in (live.state.get("offices") or {}).items()}
        grown_now = {b["id"] for b in engine.grown(live.state, live.rules)}
        assert all(b in grown_now for b in held.values()) and len(set(held.values())) == len(held), f"an office is held by nobody, by a child or twice: {held}"
        assert not held or live.state["age"] >= live.rules["offices"]["age"], f"a place that is no town yet has filled an office: {held}"
        fits = [k for k in live.rules["laws"]["kinds"] if engine.fits(live.state, live.rules, k)]
        assert not under(live.state), f"five days on, a path lies under something: {under(live.state)}"
        assert engine.digest(live.record.latest()) == engine.digest(live.state), "the past played again is another world"
        assert engine.digest(live.record.state_at(live.state["tick"] - 333)) == engine.digest(live.record.state_at(live.state["tick"] - 333)), "a moment of its new days can't be played again"
        trails = sum(1 for v in (live.state.get("trails") or {}).values() if v >= live.rules["trails"]["trail"])
        mid = max(live.record.first_tick(), t0 - 777)
        past = live.record.state_at(mid)
        fr = server.frame(past, live.rules)
        # what it has reached, as a tree (6.2): at its opening moment in the past and now, well formed, and nothing reached is lost on the way
        from town import progress
        trees = [progress.tree(live.record, st, live.rules) for st in (past, live.state)]
        for tr, st in zip(trees, (past, live.state)):
            keys = [n["key"] for br in tr["branches"] for n in br["nodes"]]
            assert len(keys) == len(set(keys)) == tr["of"] and tr["done"] == sum(1 for br in tr["branches"] for n in br["nodes"] if n["state"] == "done"), "the tree does not add up"
            assert all(n["state"] in ("done", "doing", "open", "locked") and (n["state"] != "locked" or n.get("needs")) and (n.get("t") is None or n["t"] <= st["tick"]) for br in tr["branches"] for n in br["nodes"]), "an entry of the tree is not as it should be"
            assert all(br["nodes"][0]["depth"] == 0 and all(b["depth"] <= a["depth"] + 1 for a, b in zip(br["nodes"], br["nodes"][1:])) for br in tr["branches"]), "the tree does not hang together"
            assert bool(tr["stages"]) == bool(engine.since(live.rules, "ages", st["tick"])), "stages where the world knows none, or none where it does"
        # what its record knows, as sentences (6.3): how hard each has had it from the hourly copies, and every sentence well formed
        from town import known
        lows = live.record.lows()
        assert set(live.state["bots"]) <= set(lows) or not live.record.copies(0, 1), "someone the hourly copies should know of is missing from the lows"
        sentences = known.facts(live.record, live.state, live.rules, lows)
        assert sentences and sentences[0].get("always") and all(f["text"] and f["kind"] in ("town", "came", "who", "sum", "first", "day", "ours") and (f.get("bot") is None or f["bot"] in live.state["bots"] or f["bot"] in live.state["gone"]) for f in sentences), "a sentence of the record is not as it should be"
        assert len(known.pick("Has anyone come close to death?", sentences)) >= 3 and "{" not in " ".join(f["text"] for f in sentences), "the record's sentences cannot be asked"
        was_done = {n["key"] for br in trees[0]["branches"] for n in br["nodes"] if n["state"] == "done" and not n["key"].startswith(("trade:", "dog"))}       # (whom the town knows for a work, and a dog, can be lost again)
        assert was_done <= {n["key"] for br in trees[1]["branches"] for n in br["nodes"] if n["state"] == "done"} | {"pairs"}, "something that was reached is no longer"
        now = server.frame(live.state, live.rules)
        cards = len(__import__("town.story", fromlist=["x"]).cards(live.record, max(0, t0 - 1440), t0))
        print(f"ok   {wid:14} made by engine {made!s:3} | older: {live.changed_engine} | {len(live.state['bots'])} inhabitants | went on {t0} -> {live.state['tick']} | the past at {mid}: {len(fr['bots'])} bots | story cards of its last day: {cards} | reached: {trees[0]['done']} of {trees[0]['of']} then, {trees[1]['done']} of {trees[1]['of']} now | the record knows {len(sentences)} sentences | looks: {bool(now['bots'][0].get('look'))}")
        print(f"     {'':14} {she} she and {len(bots) - she} he ({by_voice} by the voice they had) | then: {', '.join(seen) or 'no bell'} | its past says “it” of them: {fr['bots'][0]['sex'] == '' if mid < t0 else '(no older past)'} | its land now has {land.get('reeds')} reed beds, {land.get('clay')} clay pits, {land.get('ore')} veins of ore")
        h.close()
        print(f"     {'':14} five days on it is {engine.age_name(live.state, live.rules, True)}; {trails} tiles of trail; a place for a bridge: {(site['to'], len(site['span'])) if site else None}; came about: {', '.join(dict.fromkeys(grew)) or 'nothing new yet'}")
        print(f"     {'':14} wild sheep on its land: {sheep0}; from outside in those days: {', '.join(dict.fromkeys(came)) or 'nothing (a camp gets no visitors)'}; the page is given {len(now.get('beasts') or [])} animals")
        fields = [b for b in live.state["buildings"].values() if b["kind"] == "field"]
        print(f"     {'':14} fields {len(fields)}, paved {len(live.state.get('paved') or {})}, and no path under a field or a building: at its opening and five days on")
        print(f"     {'':14} customs: {len(own0)} of its own from before, kept; proposed in those days {voted or 'none'}; it keeps {sorted(engine.laws(live.state, live.rules)) or 'none that count'}; could be proposed now: {len(fits)} of {len(live.rules['laws']['kinds'])}")
        print(f"     {'':14} after the city, in those days: {', '.join(chosen) or 'no office filled, no great work'}; offices held now: {sorted(held) or 'none'}; great works: {engine.works_done(live.state, live.rules) or 'none'}")
        print(f"     {'':14} bynames and the dog in those days: {earned or 'nothing yet'}")
        print(f"     {'':14} choices in those days: {chose[0] / 5:.0f} a day, {100 * chose[1] / max(1, chose[0]):.0f}% of them at night; the whole town asleep for {quiet / 5 / 60:.1f} hours a night")
        live.town.record.close() if False else None
    except Exception as e:
        ok = False
        import traceback; traceback.print_exc()
        print(f"FAIL {wid} (engine {made}): {e!r}")
shutil.rmtree(tmp, ignore_errors=True)
print("all opened and went on:", ok, "| this engine:", engine.ENGINE)
