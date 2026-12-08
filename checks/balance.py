"""How towns fare over many days with the stand-in minds (no Tiiny): does anyone starve, what gets built, are children
born, do they gather when the bell rings. One world per kind of land and seed, each in a process of its own.
usage: balance.py [DAYS] [SEEDS…] [short] [bold | none] [some | many]      (short: short lives; bold, none: the wolves of these lands; some, many: hard times;
                                                              with TIINY_PEOPLE_NAPS=1 nobody sleeps through the night, as before 5.0)"""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.dont_write_bytecode = True


# the five lands of the world maker (static/js/maker.js)
LANDS = {"valley": {"shape": "valley", "water": 0.5, "forest": 0.5, "rock": 0.5}, "lakeside": {"shape": "lakeside", "water": 0.6, "forest": 0.5, "rock": 0.5},
         "forest": {"shape": "valley", "water": 0.45, "forest": 0.9, "rock": 0.45}, "highlands": {"shape": "valley", "water": 0.3, "forest": 0.4, "rock": 0.9},
         "island": {"shape": "island", "water": 0.5, "forest": 0.5, "rock": 0.55}}


def run(job):
    shape, seed, days, life, wolves, hard = job
    from town import engine, host, minds
    rules = host.rules_for({"classic": True, "bots": 10, "map": LANDS[shape], "life": life, "wolves": wolves, "hard": hard})
    for part, key in (("crops", "step"), ("crops", "aside")):          # (CROPS_STEP, CROPS_ASIDE in the environment: to try the rule for fields with other numbers; CROPS=0: without it)
        if os.environ.get(f"{part.upper()}_{key.upper()}"):
            rules[part][key] = int(os.environ[f"{part.upper()}_{key.upper()}"])
    if os.environ.get("CROPS") == "0":
        rules.pop("crops", None)
    if os.environ.get("LAWS") == "0":          # without the customs that count (to compare)
        rules.pop("laws", None)
    if os.environ.get("TIINY_PEOPLE_NAPS"):       # as it was before 5.0: a sleep ends when its sleeper is rested, at night too (to compare)
        rules.pop("sleep", None)
    wild = {"nights": [], "turned": 0, "bitten": 0, "raids": 0, "food": 0, "taken": 0, "fled": 0, "herded": [], "sheared": 0, "wool": 0, "lambs": 0, "trader": 0, "trades": {}, "joined": [], "turned_away": [],
            "pen": None, "sheep0": 0}
    lived = {"pairs": 0, "dreams": [], "feasts": [], "funerals": 0, "stood": [], "shown": 0, "disputes": [], "catch": 0, "peace": 0}
    met = {"titles": [], "dog": None, "dog_owner": "", "dog_name": "", "barked": 0, "dog_left": 0}       # meeting them: bynames earned, and the dog
    laws = {"taken": [], "down": [], "ended": [], "stayed": [], "planted": 0, "rest_days": 0, "watches": 0}      # customs that count: taken up, voted down, given up again, put to the vote and kept
    land = {"found": [], "visits": {}, "sighted": [], "ready": 0, "seen": {}, "walks": [0, 0], "outposts": {}, "honey": 0, "loose": 0}       # the land's places: when each was found and how, who went there, how much of the land was looked at
    rough = {"ill": 0, "caught": 0, "well": 0, "days": [], "tended": 0, "remedies": 0, "healer": None, "struck": [], "burnt": 0, "doused": 0, "fever_deaths": 0}      # hard times (7.2)
    kin = {"weddings": [], "quiet": 0, "of_age": [], "taught": 0, "founders": None}        # generations (7.2)
    s = engine.new_world(seed, rules)
    wild["sheep0"] = len(engine._beasts(s, "sheep"))
    mind = minds.Scripted(seed)
    t0, seen, born, died, bells = time.time(), [], 0, [], 0
    made, first, broke, chose = {}, {}, 0, [0, 0, 0]
    grew, days_of = {}, lambda: s["tick"] // rules["day"] + 1          # a town that grows outward: when each thing first came about
    site0 = engine._bridge_site(s, rules)
    low = 100.0
    for _ in range(rules["day"] * days):
        told = []                                  # (what a command brings about counts too: a stranger taken in is the answer to one)
        for cmd in mind.pending(s, rules):
            told += engine.command(s, rules, cmd) or []
            if "intent" in cmd:                    # a choice: how many are made, and how many of them at night
                chose[0] += 1
                chose[1] += engine.clock(s, rules)["night"]
                chose[2] += cmd["intent"] == "rest"
                land["walks"][0] += cmd["intent"] == "explore"
        for e in told + engine.step(s, rules):
            k = e["k"]
            if k == "ill":
                rough["ill"] += 1; rough["caught"] += e["why"] == "caught"
            elif k == "recovered":
                rough["well"] += 1; rough["days"].append(e["days"])
            elif k == "tended":
                rough["tended"] += 1
            elif k == "made" and e["what"] == "remedy":
                rough["remedies"] += 1
            elif k == "built" and e["kind"] == "healer":
                rough["healer"] = rough["healer"] or days_of()
            elif k == "calamity":
                rough["struck"].append((days_of(), e["kind"]))
            elif k in ("burnt", "doused"):
                rough[k] += 1
            elif k == "died" and e["why"] == "a fever":
                rough["fever_deaths"] += 1
            elif k == "wed":
                if e.get("name"): kin["weddings"].append(days_of())
                else: kin["quiet"] += 1
            elif k == "of_age":
                kin["of_age"].append((days_of(), e["trade"]))
            elif k == "taught" and e.get("level"):
                kin["taught"] += 1
            elif k == "founders":
                kin["founders"] = days_of()
            if k == "titled":
                met["titles"].append((days_of(), e["title"]))
            elif k == "dog" and e["what"] == "stays":
                met["dog"] = met["dog"] or days_of()
            elif k == "dog" and e["what"] == "barked":
                met["barked"] += 1
            elif k == "named" and e.get("dog"):
                met["dog_name"] = e["name"]
            elif k == "guest" and e.get("dog"):
                met["dog_left"] += 1
            if k == "custom" and e.get("drop"):
                laws["ended" if e["kept"] else "stayed"].append((days_of(), e["drop"], e["yes"], e["no"]))
            elif k == "custom" and e.get("law"):
                laws["taken" if e["kept"] else "down"].append((days_of(), e["law"] + (":" + e["colour"] if e.get("colour") else ""), e["yes"], e["no"]))
                for gone in e.get("ended") or ():
                    laws["ended"].append((days_of(), gone, 0, 0))
            elif k == "done" and e.get("planted"):
                laws["planted"] += 1
            elif k == "choose" and e.get("intent") == "watch" and not engine.wolves_about(s) and not engine.warned(s, rules):
                laws["watches"] += 1
            if k == "bell":
                bells += 1
            elif k == "dispersed" and e["opened"]:
                seen.append((len(e["there"]), len(e["away"])))
            elif k == "born":
                born += 1
            elif k == "died":
                died.append(e["why"])
            elif k == "made":
                what = e["what"] + (":" + e["tier"] if e.get("tier") else "") + ("→" if e.get("for") else "")
                made[what] = made.get(what, 0) + 1
                first.setdefault(what.split(":")[-1] if e.get("tier") else what.rstrip("→"), s["tick"] // rules["day"] + 1)
            elif k == "broke":
                broke += 1
            elif k == "age":
                grew[e["name"]] = days_of()
            elif k in ("site", "built") and e["kind"] in ("house", "bridge"):
                grew.setdefault(f"{e['kind']} {'marked out' if k == 'site' else 'built'}", days_of())
            elif k == "raised":
                grew.setdefault(f"house raised to {e['level']}", days_of())
            elif k == "wall":
                grew.setdefault("wall " + ("closed" if e.get("closed") else "marked out" if e["what"] == "planned" else "first part"), days_of())
            elif k == "paved":
                grew.setdefault("first paving", days_of())
            elif k == "pair":
                lived["pairs"] += 1
            elif k == "dream":
                lived["dreams"].append((days_of(), e["dream"][3:40]))
            elif k == "feast":
                lived["feasts"].append((days_of(), e["name"].replace("the ", ""), len(e["there"]), e["ate"]))
                lived["peace"] += len(e.get("peace") or [])
            elif k == "funeral":
                lived["funerals"] += 1
                lived["stood"].append(len(e["there"]))
            elif k == "assembly":
                lived["shown"] += len(e.get("shown") or [])
            elif k == "catch":
                lived["catch"] += 1
            if k == "discovered":
                land["found"].append((days_of(), e["kind"], e["far"]) + (("from the crag",) if e.get("how") else ()))
            elif k == "visited":
                land["visits"][e["kind"]] = land["visits"].get(e["kind"], 0) + 1
            elif k == "sighted":
                land["sighted"].append(days_of())
            elif k == "wolves" and e["what"] == "came" and e.get("ready"):
                land["ready"] += 1
            elif k == "done" and e["what"] == "explore" and e.get("new"):
                land["walks"][1] += 1
            elif k == "built" and e["kind"] in ("jetty", "lodge", "quarry"):
                land["outposts"][e["kind"]] = days_of()
            elif k == "done" and e["what"] == "gather" and e.get("got"):
                node = s["nodes"].get(f"{s['bots'][e['bot']]['pos'][0]},{s['bots'][e['bot']]['pos'][1]}") if e["bot"] in s["bots"] else None
                if node and node["kind"] in ("honey", "loose"):
                    land[node["kind"]] += e["got"]
            if k == "dispersed" and e.get("dispute"):
                lived["disputes"].append(e["dispute"]["ends"])
            if k == "wolves" and e["what"] == "came":
                wild["nights"].append(days_of())
            elif k == "wolves" and e["what"] == "turned":
                wild["turned"] += 1
            elif k in ("bitten", "fled"):
                wild[k] += 1
            elif k == "raid":
                wild["raids"] += 1
                wild["food"] += e["food"]
            elif k == "taken":
                wild["taken"] += 1
            elif k == "herded":
                wild["herded"].append((days_of(), e["n"]))
            elif k == "sheared":
                wild["sheared"] += 1
                wild["wool"] += e["n"]
            elif k == "lambs":
                wild["lambs"] += e["n"]
            elif k == "guest" and e["what"] == "came" and e["kind"] == "trader":
                wild["trader"] += 1
            elif k == "trade":
                key = f"{next(iter(e['took']))} for {next(iter(e['gave']))}"
                wild["trades"][key] = wild["trades"].get(key, 0) + 1
            elif k == "joined":
                wild["joined"].append((days_of(), e["yes"], e["no"]))
            elif k == "turned":
                wild["turned_away"].append((days_of(), e["yes"], e["no"], bool(e.get("unasked"))))
            elif k == "built" and e["kind"] == "pen" and wild["pen"] is None:
                wild["pen"] = days_of()
        if s["tick"] % 60 == 0 and s["bots"]:
            low = min(low, min(b["health"] for b in s["bots"].values()))
        if s["tick"] % rules["day"] == 720 and engine.rest_day(s, rules):
            laws["rest_days"] += 1
        if s.get("marks") and s["tick"] % rules["day"] == 0 and days_of() - 1 in (3, 7, 14, 30, 45):
            land["seen"][days_of() - 1] = "%d of %d" % engine.looked(s, rules)
    done = {}
    for b in s["buildings"].values():
        if b["done"]:
            done[b["kind"]] = done.get(b["kind"], 0) + 1
    she = sum(1 for b in s["bots"].values() if b.get("sex") == "she")
    tools = {}
    for b in s["bots"].values():
        for kind, (tier, _) in (b.get("tools") or {}).items():
            tools[tier] = tools.get(tier, 0) + 1
    wear = sum(len(b.get("wear") or {}) for b in s["bots"].values())
    trades = {rules["skills"]["trades"][w]: s["bots"][who]["name"] for w, who in engine.trades(s, rules).items()}
    wall = s.get("wall")
    houses = [b.get("level", 1) for b in s["buildings"].values() if b["kind"] == "house" and b["done"]]
    out = {"age": engine.age_name(s, rules), "grew": grew, "bridge_site": (site0["to"], len(site0["span"])) if site0 else None, "houses": sorted(houses),
           "housed": sum(1 for b in s["bots"].values() if b["home"] and s["buildings"].get(b["home"], {}).get("kind") == "house"),
           "wall": (sum(1 for q in wall["parts"] if q["done"]), len(wall["parts"]), wall["closed"]) if wall else None, "paved": len(s.get("paved") or {}),
           "under": sum(1 for b in s["buildings"].values() if b["kind"] != "bridge" and (f"{b['pos'][0]},{b['pos'][1]}" in (s.get("paved") or {}) or (s.get("trails") or {}).get(f"{b['pos'][0]},{b['pos'][1]}", 0) >= rules["trails"]["trail"])),
           "fields": sum(1 for b in s["buildings"].values() if b["kind"] == "field"),
           "trails": sum(1 for v in (s.get("trails") or {}).values() if v >= rules["trails"]["trail"]), "low": round(low, 1), "next": engine._next_age(s, rules), "lived": lived,
           "land": dict(land, there=[m["kind"] for m in (s.get("marks") or {}).values()]), "laws": dict(laws, kept=sorted(engine.laws(s, rules))), "met": dict(met, owner=next((q.get("owner", "") for q in engine._beasts(s, "dog")), "")),
           "rough": rough, "kin": kin, "graves": len(s.get("graves") or []), "far": sorted(round(engine.dream_of(s, rules, b)[0], 2) for b in s["bots"].values() if b.get("came_true") is None),
           "wild": dict(wild, sheep=[sum(1 for q in engine._beasts(s, "sheep") if q.get("pen")), sum(1 for q in engine._beasts(s, "sheep") if not q.get("pen"))],
                        newcomers=sum(1 for b in s["bots"].values() if b.get("came") is not None), shepherd=bool(engine.trades(s, rules).get("herd")))}
    return {"land": shape, "seed": seed, "alive": len(s["bots"]), "she": she, "he": len(s["bots"]) - she, "born": born, "died": died, "bells": bells, "held": len(seen), "chose": chose, "days": days,
            "came": round(sum(a for a, _ in seen) / max(1, len(seen)), 1), "away": round(sum(b for _, b in seen) / max(1, len(seen)), 1),
            "built": done, "secs": round(time.time() - t0), "made": made, "first": first, "broke": broke, "tools": tools, "wear": wear, "trades": trades,
            "goods": {r: sum(st["goods"].get(r, 0) for st in engine._stores(s)) for r in ("wood", "stone", "reeds", "clay", "ore", "cloth", "bricks", "iron", "food")}, "out": out}


if __name__ == "__main__":
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    life = "short" if "short" in sys.argv[2:] else "normal"       # with short lives the old die within weeks: for burials, and a second generation
    wolves = next((x for x in sys.argv[2:] if x in ("bold", "none", "shy")), "shy")
    hard = next((x for x in sys.argv[2:] if x in ("some", "many")), "none")
    seeds = [int(x) for x in sys.argv[2:] if x.isdigit()] or [3, 11]
    jobs = [(shape, seed, days, life, wolves, hard) for shape in ("valley", "lakeside", "forest", "highlands", "island") for seed in seeds]
    with ProcessPoolExecutor(max_workers=int(os.environ.get("WORKERS", 4))) as pool:       # (four at a time: a town may be running on this computer)
        for r in pool.map(run, jobs):
            hunger = sum(1 for w in r["died"] if w.startswith("hunger"))
            print(f"{r['land']:9} seed {r['seed']:3}: {r['alive']:2} alive ({r['she']} she, {r['he']} he), {r['born']} born, {len(r['died'])} died ({hunger} of hunger); "
                  f"bell {r['bells']}×, assembly held {r['held']}×, {r['came']} came and {r['away']} stayed away on average; built {json.dumps(r['built'], sort_keys=True)}; {r['secs']} s", flush=True)
            print(f"          made {json.dumps(r['made'], sort_keys=True, ensure_ascii=False)}; first on day {json.dumps(r['first'], sort_keys=True)}; {r['broke']} tools broke; tools in hand {r['tools']}, garments worn {r['wear']}; "
                  f"trades {r['trades']}; in the store {r['goods']}", flush=True)
            o = r["out"]
            print(f"          a {o['age']}; first on day {json.dumps(o['grew'])}; place for a bridge at the start: {o['bridge_site']}; houses by kind {o['houses']} ({o['housed']} live in one); "
                  f"wall {o['wall']}; paved {o['paved']}, trails {o['trails']} tiles, of them under a field or a building {o['under']} ({o['fields']} fields); lowest health seen {o['low']}; still to come: {json.dumps(o['next'])}", flush=True)
            L = o["lived"]
            print(f"          pairs {L['pairs']}; dreams come true {L['dreams']}; the others are this far: {o['far']}; feasts {L['feasts']} (grudges let go there: {L['peace']}); burials {L['funerals']} (stood at the grave: {L['stood']}), "
                  f"stones in the graveyard {o['graves']}; newborn shown {L['shown']}; called to have it out {L['disputes']}; record fish {L['catch']}", flush=True)
            c = r["chose"]
            print(f"          choices: {c[0] / r['days']:.0f} a world day ({c[0] / r['days'] / max(1, r['alive']):.1f} each, by those alive at the end); at night {100 * c[1] / max(1, c[0]):.0f}%; to sleep {100 * c[2] / max(1, c[0]):.0f}%", flush=True)
            G = o["land"]
            print(f"          the land: places there {G['there']}; found (day, what, steps from the middle) {G['found']}; parts looked at by day {json.dumps(G['seen'])}; walks to look around {G['walks'][0]}, of which to somewhere new {G['walks'][1]}; "
                  f"visits {json.dumps(G['visits'], sort_keys=True)}; honey taken {G['honey']}, loose stones {G['loose']}; a pack seen from the crag on days {G['sighted']}, a watch ready when it came {G['ready']}×; outposts built on day {json.dumps(G['outposts'], sort_keys=True)}", flush=True)
            R, K = o["rough"], o["kin"]
            print(f"          hard times: {R['ill']} fevers ({R['caught']} caught from another), {R['well']} seen through in {sorted(R['days'])} days, {R['fever_deaths']} died of one; sat with {R['tended']}×, remedies brewed {R['remedies']}, "
                  f"a healer's hut on day {R['healer']}; calamities (day, what) {R['struck']}, fires put out {R['doused']}, houses burnt down {R['burnt']}", flush=True)
            print(f"          generations: weddings on days {K['weddings']} (and {K['quiet']} without a feast); came of age (day, trade) {K['of_age']}; lessons that made someone practised {K['taught']}; the last founder died on day {K['founders']}", flush=True)
            C = o["laws"]
            print(f"          customs that count: taken up (day, which, for, against) {C['taken']}; voted down {C['down']}; given up again {C['ended']}; put to the vote again and kept {C['stayed']}; "
                  f"kept at the end {C['kept']}; days of rest held {C['rest_days']}; nights someone went to the tower by turn {C['watches']}; trees planted anew {C['planted']}", flush=True)
            M = o["met"]
            print(f"          bynames earned (day, which) {M['titles']}; a dog came with the trader {M['dog_left']}×, took to someone on day {M['dog']}, is called {M['dog_name'] or 'nothing yet'}, barked at wolves {M['barked']}×; its owner now: {M['owner'] or 'nobody'}", flush=True)
            V = o["wild"]
            print(f"          wolves came on the nights of days {V['nights']}: turned back by a watch {V['turned']}×, bit {V['bitten']}, raided the store {V['raids']}× ({V['food']} food), took {V['taken']} sheep; {V['fled']} ran home; "
                  f"sheep: {V['sheep0']} wild at the start, a pen on day {V['pen']}, herded {V['herded']}, now {V['sheep'][0]} penned and {V['sheep'][1]} wild, {V['lambs']} lambs, shorn {V['sheared']}× ({V['wool']} wool), a shepherd: {V['shepherd']}; "
                  f"the trader came {V['trader']}× and swapped {V['trades']}; strangers taken in {V['joined']} (live there now: {V['newcomers']}), sent on {V['turned_away']}", flush=True)
