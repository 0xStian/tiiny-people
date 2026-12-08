"""The map, grown from a seed: water, rock, forest, soil and meadow, and the things that can be gathered on them.

Everything random comes from engine.Rng, so the same seed always gives the same world, whatever the Python version.
Two generators: make(), the land every world had until 8.0 (and every world made before it keeps), and make_land(),
the land of a world made from 8.0 on: real shapes, rivers, a climate, and three places where its founders may settle.
"""

from __future__ import annotations

import math


def _field(rng, w, h, cell):
    """A smooth random field in 0..1: random values on a coarse grid, blended in between."""
    gw, gh = w // cell + 2, h // cell + 2
    grid = [[rng.random() for _ in range(gw)] for _ in range(gh)]
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            gx, gy = x / cell, y / cell
            x0, y0 = int(gx), int(gy)
            fx, fy = gx - x0, gy - y0
            fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
            top = grid[y0][x0] * (1 - fx) + grid[y0][x0 + 1] * fx
            bot = grid[y0 + 1][x0] * (1 - fx) + grid[y0 + 1][x0 + 1] * fx
            row.append(top * (1 - fy) + bot * fy)
        out.append(row)
    return out


SHAPES = ("valley", "lakeside", "island")


def make(rng, rules, w=64, h=64):
    """Returns (rows of terrain characters, {"x,y": node}, the meadow tile the town starts on).

    rules["map"] (all optional) shapes the land: "size" (tiles along a side), "water", "forest" and "rock" (each 0 to 1,
    0.5 being the usual amount), "shape" ("valley": land with lakes; "lakeside": a great lake along one side;
    "island": water all around). Without it the map is the 64 by 64 valley it has always been."""
    opt = rules.get("map") or {}
    w = h = max(32, min(96, int(opt.get("size") or w)))
    more = lambda key: max(-0.5, min(0.5, float(opt.get(key, 0.5)) - 0.5)) * 2        # -1 (hardly any) to 1 (a lot)
    wa, fo, ro, shape = more("water"), more("forest"), more("rock"), opt.get("shape") or "valley"
    chars = {name: t["char"] for name, t in rules["terrain"].items()}
    height, wet, trees = _field(rng, w, h, 12), _field(rng, w, h, 9), _field(rng, w, h, 6)
    cx, cy = w // 2, h // 2
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            hgt, wt, tr = height[y][x], wet[y][x], trees[y][x]
            if shape == "island":            # the land sinks towards the edges, into the sea
                edge = max(abs(x - cx) / cx, abs(y - cy) / cy, abs(x - cx + 1) / cx, abs(y - cy + 1) / cy)
                sink = min(1.0, max(0.0, edge - 0.72) / 0.28)
                hgt, wt = hgt - 1.2 * sink, wt + 1.2 * sink
            elif shape == "lakeside":        # the west lies low and wet
                low = max(0.0, 0.42 - x / w) / 0.42
                hgt, wt = hgt - 0.45 * low, wt + 0.5 * low
            near = max(abs(x - cx), abs(y - cy)) <= 4   # the middle stays open: the town starts there
            if near:
                t = "meadow"
            elif hgt < 0.30 + 0.12 * wa and wt > 0.45 - 0.2 * wa:
                t = "water"
            elif hgt > 0.74 - 0.14 * ro:
                t = "rock"
            elif tr > 0.56 - 0.26 * fo:
                t = "forest"
            elif wt > 0.60 and hgt < 0.50:
                t = "soil"
            else:
                t = "meadow"
            row.append(chars[t])
        rows.append("".join(row))
    water = chars["water"]

    def shore(x, y):
        return rows[y][x] != water and any(0 <= x + dx < w and 0 <= y + dy < h and rows[y + dy][x + dx] == water
                                           for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    nodes = {}
    for y in range(h):
        for x in range(w):
            for kind, n in rules["nodes"].items():
                if n.get("later") or n.get("mark") or n.get("hard") or n.get("made"):
                    continue                           # what a later version added to the land is placed afterwards (see add); what belongs to a landmark comes with it; herbs grow where times are hard; what is made (a hive) is set down by someone
                here = shore(x, y) if n["terrain"] == "shore" else rows[y][x] == chars[n["terrain"]]
                if here and f"{x},{y}" not in nodes and rng.random() < n["density"]:
                    nodes[f"{x},{y}"] = {"kind": kind, "stock": n["stock"], "back": 0}
    return rows, nodes, [cx, cy]


def add(rng, rows, nodes, rules, kinds, taken=(), scale=None, where=None) -> int:
    """What a later version added to the land (reeds at the shore, clay in the soil, ore in the rock), placed on free
    tiles of the right ground from numbers of its own: so the trees and stones of a seed stand where they always
    stood, and a world from before gets the same as a new one. `taken`: tiles where something stands. Returns how
    many places were added. `where` (a land of 8.0): {kind: f(x, y)}, how much likelier it is on that tile.)"""
    w, h = len(rows[0]), len(rows)
    chars = {name: t["char"] for name, t in rules["terrain"].items()}
    water = chars["water"]
    taken = {tuple(t) for t in taken}

    def shore(x, y):
        return rows[y][x] != water and any(0 <= x + dx < w and 0 <= y + dy < h and rows[y + dy][x + dx] == water
                                           for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    added, free = {k: 0 for k in kinds}, {k: [] for k in kinds}
    for y in range(h):
        for x in range(w):
            for kind in kinds:
                n = rules["nodes"][kind]
                roll = rng.random()                    # drawn for every tile, so that what stands somewhere doesn't shift the rest
                here = shore(x, y) if n["terrain"] == "shore" else rows[y][x] == chars[n["terrain"]]
                if here and f"{x},{y}" not in nodes and (x, y) not in taken:
                    if roll < n["density"] * (scale or {}).get(kind, 1.0) * ((where or {}).get(kind) or (lambda x, y: 1.0))(x, y):       # (`scale`: a climate's own measure of it, in a land of 8.0)
                        nodes[f"{x},{y}"] = {"kind": kind, "stock": n["stock"], "back": 0}
                        added[kind] += 1
                    else:
                        free[kind].append((x, y))
    for kind in kinds:                                 # a land with hardly any of something still has a few places of it, where the ground allows
        n = rules["nodes"][kind]
        spots = [s for s in free[kind] if f"{s[0]},{s[1]}" not in nodes]
        while added[kind] < n.get("least", 4) and spots:
            x, y = spots.pop(rng.next() % len(spots))
            nodes[f"{x},{y}"] = {"kind": kind, "stock": n["stock"], "back": 0}
            added[kind] += 1
    return sum(added.values())


def islet(rng, rows, nodes, rules, center, reached, tries=16) -> list:
    """A small island in the water near the town's middle, for a land that has nothing beyond its water: rock in its
    middle with ore in it, trees, reeds along its shore. It is placed where the water is wide enough to leave a few
    tiles of it all round, from numbers of its own (so that everything else of a seed stays where it was), and kept
    only where a bridge can reach it (`reached()` says so). Returns its tiles; [] when no water is wide enough."""
    w, h = len(rows[0]), len(rows)
    chars = {name: t["char"] for name, t in rules["terrain"].items()}
    water, opt = chars["water"], rules.get("islet") or {}
    deep = [[0 if c != water else -1 for c in row] for row in rows]      # how many steps of water lie between a tile and the nearest land
    edge = [(x, y) for y in range(h) for x in range(w) if deep[y][x] == 0]
    while edge:
        nxt = []
        for x, y in edge:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                a, b = x + dx, y + dy
                if 0 <= a < w and 0 <= b < h and deep[b][a] < 0:
                    deep[b][a] = deep[y][x] + 1
                    nxt.append((a, b))
        edge = nxt
    cx, cy = center
    spots = sorted((abs(x - cx) + abs(y - cy), y, x) for y in range(3, h - 3) for x in range(3, w - 3) if deep[y][x] >= 4 and abs(x - cx) + abs(y - cy) <= opt.get("near", 40) + 12)
    # where three tiles of water stay all round first, then two or four; last where only one does
    roomy = sorted((s for s in spots if 5 <= deep[s[1]][s[2]] <= 7), key=lambda s: (abs(deep[s[1]][s[2]] - 6), s))
    tight = [s for s in spots if deep[s[1]][s[2]] == 4]
    for _, y, x in roomy[::max(1, len(roomy) // tries)][:tries] + tight[::max(1, len(tight) // tries)][:tries]:
        wide = deep[y][x] >= 5
        tiles = []
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                a, b, far = x + dx, y + dy, abs(dx) + abs(dy)
                roll = rng.random()
                if wide and (far <= 2 or (far == 3 and roll < 0.5)) and deep[b][a] >= deep[y][x] - 2:
                    tiles.append((a, b))
                elif not wide and max(abs(dx), abs(dy)) <= 1 and deep[b][a] >= 2:
                    tiles.append((a, b))
        if len(tiles) < 8:
            continue
        old, added = list(rows), []
        for a, b in tiles:
            far = abs(a - x) + abs(b - y)
            kind = "rock" if far <= 1 else "forest" if rng.random() < 0.55 else "meadow"
            rows[b] = rows[b][:a] + chars[kind] + rows[b][a + 1:]
        for a, b in tiles:
            key, ground, roll = f"{a},{b}", rows[b][a], rng.random()
            shore = any(rows[b + dy][a + dx] == water for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            what = None
            if ground == chars["rock"]:
                what = "ore" if roll < opt.get("ore", 0.5) and "ore" in rules["nodes"] else "boulder" if roll < 0.8 else None
            elif shore and roll < opt.get("reeds", 0.45) and "reeds" in rules["nodes"]:
                what = "reeds"
            elif ground == chars["forest"] and roll > 1 - opt.get("trees", 0.3):
                what = "tree" if roll > 1 - opt.get("trees", 0.3) / 2 else "berries"
            if what and key not in nodes:
                nodes[key] = {"kind": what, "stock": rules["nodes"][what]["stock"], "back": 0}
                added.append(key)
        if reached():
            return [list(t) for t in tiles]
        rows[:] = old                              # no bridge would reach it from the town's shore: not here
        for key in added:
            del nodes[key]
    return []


# -- the land of a world made from 8.0 on (rules part "land") -------------------------------------------------------------
STEP4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
SIDE_NAMES = ("the west", "the east", "the north", "the south")


def _fbm(rng, w, h, cells, weights) -> list:
    """Smooth fields at several sizes laid over each other (big hills with smaller ones on them), in 0..1."""
    fields = [_field(rng, w, h, c) for c in cells]
    total = sum(weights)
    return [[sum(f[y][x] * wt for f, wt in zip(fields, weights)) / total for x in range(w)] for y in range(h)]


def _quantile(values, share) -> float:
    flat = sorted(values)
    return flat[max(0, min(len(flat) - 1, int(share * len(flat))))] if flat else 0.0


def make_land(rng, rules, w=64, h=64):
    """Returns (rows, nodes, land): the land of a world made from 8.0 on, with `land` = {"climate", "height" (a digit
    0-9 per tile, row by row), "rivers" (their tiles), "sites" (where the founders may settle: [{"pos", "why",
    "kind"}]), "arrival" (the tile at the edge where they come in), "from" (the side they come from)}.

    The shapes (rules["map"]["shape"]) are made real: a valley has an axis it runs along and sides that rise; a
    lakeside has its great lake on a side the seed picks; an island has a ragged coast. Rivers run from high ground
    downhill to a lake, the sea or the edge, with a ford here and there; a climate (rules["land"]["climates"], one
    the maker chose or one by the seed) sets how much forest, rock and water there is, what grows there, and its look."""
    opt, L = rules.get("map") or {}, rules["land"]
    w = h = max(32, min(96, int(opt.get("size") or w)))
    more = lambda key: max(-0.5, min(0.5, float(opt.get(key, 0.5)) - 0.5)) * 2        # -1 (hardly any) to 1 (a lot)
    shape = opt.get("shape") or "valley"
    names = sorted(L["climates"])
    roll = rng.next()
    ckey = opt.get("climate") if opt.get("climate") in L["climates"] else names[roll % len(names)]
    clim = L["climates"][ckey]
    clip = lambda v: max(-1.0, min(1.0, v))
    wa, fo, ro = clip(more("water") + 2 * clim.get("water", 0)), clip(more("forest") + 2 * clim.get("forest", 0)), clip(more("rock") + 2 * clim.get("rock", 0))
    chars = {name: t["char"] for name, t in rules["terrain"].items()}
    water, ford = chars["water"], chars.get("ford", chars["water"])
    height = _fbm(rng, w, h, (16, 8, 4), (0.62, 0.28, 0.10))
    wet = _fbm(rng, w, h, (12, 6), (0.7, 0.3))
    trees = _fbm(rng, w, h, (9, 4), (0.7, 0.3))
    cx, cy = (w - 1) / 2, (h - 1) / 2
    ang, side = rng.random() * math.pi, rng.next() % 4
    for y in range(h):
        for x in range(w):
            hg, wt = height[y][x], wet[y][x]
            if shape == "valley":            # along an axis through the land the floor lies low, and the sides rise
                d = abs((x - cx) * math.sin(ang) - (y - cy) * math.cos(ang)) / (w / 2)
                hg = hg * 0.7 + 0.45 * min(1.0, d)
            elif shape == "lakeside":        # a great lake along the side the seed picked
                edge = (x, w - 1 - x, y, h - 1 - y)[side] / w
                low = max(0.0, 0.42 - edge) / 0.42
                hg, wt = hg - 0.55 * low, wt + 0.5 * low
            elif shape == "island":          # the sea all round, with a ragged coast
                e = max(abs(x - cx) / cx, abs(y - cy) / cy) + (trees[y][x] - 0.5) * 0.3
                sink = min(1.0, max(0.0, e - 0.62) / 0.3)
                hg, wt = hg - 1.1 * sink, wt + 1.0 * sink
            height[y][x], wet[y][x] = hg, wt
    every = [height[y][x] for y in range(h) for x in range(w)]
    share = {"valley": 0.09, "lakeside": 0.2, "island": 0.36}.get(shape, 0.09) + 0.06 * wa
    sea, top = _quantile(every, max(0.02, share)), _quantile(every, 1 - max(0.03, 0.1 + 0.08 * ro))
    mid = _quantile(every, 0.5)
    land_trees = [trees[y][x] for y in range(h) for x in range(w) if sea <= height[y][x] <= top]
    woods = _quantile(land_trees, 1 - max(0.08, 0.3 + 0.15 * fo))
    grid = [[None] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            hg = height[y][x]
            grid[y][x] = (water if hg < sea else chars["rock"] if hg > top else chars["forest"] if trees[y][x] > woods
                          else chars["soil"] if wet[y][x] > 0.6 and hg < mid else chars["meadow"])
    # rivers: from high ground down to the water or the edge
    lo_n, hi_n = (L.get("rivers") or [1, 3])[:2]
    want = lo_n + rng.next() % max(1, hi_n - lo_n + 1)
    peak = _quantile(every, 0.88)
    high = sorted(((height[y][x] + 0.05 * rng.random(), x, y) for y in range(4, h - 4) for x in range(4, w - 4)
                   if height[y][x] >= peak and grid[y][x] != water), reverse=True)
    rivers, used = [], set()
    for _, sx, sy in high:
        if len(rivers) >= want:
            break
        if any(abs(sx - a) + abs(sy - b) < w // 4 for river in rivers for a, b in river[:1]):
            continue
        x, y, path, seen = sx, sy, [(sx, sy)], {(sx, sy)}
        while len(path) < 3 * w:
            if grid[y][x] == water and (x, y) != (sx, sy) or (x, y) in used:
                break                                    # into a lake, the sea, or another river
            if x in (0, w - 1) or y in (0, h - 1):
                break                                    # out of the land
            nxt = [(height[y + dy][x + dx] + 0.025 * rng.random(), x + dx, y + dy) for dx, dy in STEP4
                   if 0 <= x + dx < w and 0 <= y + dy < h and (x + dx, y + dy) not in seen]
            if not nxt:
                break
            _, x, y = min(nxt)
            seen.add((x, y))
            path.append((x, y))
        if len(path) >= 8:
            rivers.append(path)
            used.update(path)
    river_tiles = []
    for path in rivers:
        stretch = L.get("ford", 15)
        for i, (x, y) in enumerate(path):
            if grid[y][x] == water:
                continue
            crossing = 4 < i < len(path) - 4 and i % stretch == stretch // 2
            grid[y][x] = ford if crossing else water
            river_tiles.append([x, y])
            for dx, dy in STEP4:                         # the banks of a river are good soil
                a, b = x + dx, y + dy
                if 0 <= a < w and 0 <= b < h and grid[b][a] == chars["meadow"] and rng.random() < 0.45:
                    grid[b][a] = chars["soil"]
    rows = ["".join(r) for r in grid]
    # what grows and lies on it, in the climate's own measure
    def shore(x, y):
        return rows[y][x] not in (water, ford) and any(0 <= x + dx < w and 0 <= y + dy < h and rows[y + dy][x + dx] == water for dx, dy in STEP4)
    scale = clim.get("nodes") or {}
    nodes = {}
    for y in range(h):
        for x in range(w):
            for kind, n in rules["nodes"].items():
                if n.get("later") or n.get("mark") or n.get("hard") or n.get("made"):
                    continue
                here = shore(x, y) if n["terrain"] == "shore" else rows[y][x] == chars[n["terrain"]]
                if here and f"{x},{y}" not in nodes and rng.random() < n["density"] * scale.get(kind, 1.0):
                    nodes[f"{x},{y}"] = {"kind": kind, "stock": n["stock"], "back": 0}
    walk = [[c not in (water,) for c in row] for row in rows]
    piece = [[0] * w for _ in range(h)]
    sizes = [0]
    for y in range(h):
        for x in range(w):
            if walk[y][x] and not piece[y][x]:
                sizes.append(0)
                stack, piece[y][x] = [(x, y)], len(sizes) - 1
                while stack:
                    a, b = stack.pop()
                    sizes[-1] += 1
                    for dx, dy in STEP4:
                        u, v = a + dx, b + dy
                        if 0 <= u < w and 0 <= v < h and walk[v][u] and not piece[v][u]:
                            piece[v][u] = piece[y][x]
                            stack.append((u, v))
    main = max(range(1, len(sizes)), key=lambda i: sizes[i]) if len(sizes) > 1 else 0
    deciles = [_quantile(every, k / 10) for k in range(1, 10)]
    level = lambda v: sum(1 for d in deciles if v >= d)
    land = {"climate": ckey, "height": ["".join(str(level(height[y][x])) for x in range(w)) for y in range(h)], "rivers": river_tiles}
    land["sites"], land["arrival"], land["from"] = _sites(rules, rows, nodes, height, deciles, piece, main, set(map(tuple, river_tiles)), clim, rng, shape)
    return rows, nodes, land


def _sums(w, h, test) -> list:
    """A table that tells at once how many tiles in any rectangle pass `test` (a summed-area table)."""
    s = [[0] * (w + 1) for _ in range(h + 1)]
    for y in range(h):
        run = 0
        for x in range(w):
            run += 1 if test(x, y) else 0
            s[y + 1][x + 1] = s[y][x + 1] + run
    return s


def _within(s, w, h, x, y, r) -> int:
    x0, y0, x1, y1 = max(0, x - r), max(0, y - r), min(w - 1, x + r), min(h - 1, y + r)
    return s[y1 + 1][x1 + 1] - s[y0][x1 + 1] - s[y1 + 1][x0] + s[y0][x0]


def _sites(rules, rows, nodes, height, deciles, piece, main, river, clim, rng, shape="valley"):
    """Where the founders may settle: up to rules["land"]["sites"] good places of different character, a good way
    apart, on the land they come in on; and the tile where they come in (at the edge of the land, or on an island at
    its coast, by boat), and from which side."""
    L = rules["land"]
    w, h = len(rows[0]), len(rows)
    chars = {name: t["char"] for name, t in rules["terrain"].items()}
    water, rock, forest, soil, meadow = chars["water"], chars["rock"], chars["forest"], chars["soil"], chars["meadow"]
    edge, room = L.get("edge", 7), L.get("room", 26)
    S = {k: _sums(w, h, f) for k, f in (("open", lambda a, b: rows[b][a] in (meadow, soil)), ("river", lambda a, b: (a, b) in river),
                                         ("water", lambda a, b: rows[b][a] == water), ("forest", lambda a, b: rows[b][a] == forest),
                                         ("rock", lambda a, b: rows[b][a] == rock), ("soil", lambda a, b: rows[b][a] == soil))}
    n = lambda k, x, y, r: _within(S[k], w, h, x, y, r)
    looks = []
    for y in range(edge, h - edge):
        for x in range(edge, w - edge):
            if rows[y][x] not in (meadow, soil) or piece[y][x] != main or f"{x},{y}" in nodes:
                continue
            open_ = n("open", x, y, 4)
            if open_ < room:
                continue
            near_river, near_water, woods, stone, fertile = n("river", x, y, 3), n("water", x, y, 3), n("forest", x, y, 5), n("rock", x, y, 6), n("soil", x, y, 4)
            what = {"river": 3.0 if near_river else 0.0, "water": min(near_water, 8) / 2.6 if not near_river else 0.0,
                    "forest": min(woods, 30) / 9.0, "rock": min(stone, 20) / 6.0, "soil": min(fertile, 16) / 5.0, "open": max(0.0, open_ - 50) / 12.0}
            score = (min(near_water + near_river * 2, 8) * 0.45 + min(woods, 25) * 0.06 + min(stone, 15) * 0.08 + min(fertile, 12) * 0.05
                     + open_ * 0.015 + 0.6 * rng.random())
            looks.append((score, x, y, max(sorted(what), key=lambda k: what[k]), what))
    looks.sort(reverse=True)
    chosen = []
    for want_new in (True, False):                   # places of different character first; then any that are far enough apart
        for score, x, y, kind, what in looks:
            if len(chosen) >= L.get("sites", 3):
                break
            if any(abs(x - c["pos"][0]) + abs(y - c["pos"][1]) < L.get("apart", 14) for c in chosen):
                continue
            if want_new and any(c["kind"] == kind for c in chosen):
                continue
            hg = sum(1 for d in deciles if height[y][x] >= d)
            chosen.append({"pos": [x, y], "kind": kind, "why": _site_words(kind, what, hg, clim, shape)})
    # where they come in: at the edge of the land they settle on (an island's coast, by boat), a good walk from every
    # place and not the far side of the world
    rim = [(x, y) for y in range(h) for x in range(w) if (x in (0, w - 1) or y in (0, h - 1)) and piece[y][x] == main and rows[y][x] != water]
    if not rim:                                      # (an island: they come ashore)
        rim = [(x, y) for y in range(1, h - 1) for x in range(1, w - 1) if piece[y][x] == main and rows[y][x] in (meadow, soil)
               and any(rows[y + dy][x + dx] == water for dx, dy in STEP4)]
    far = lambda p: max([abs(p[0] - c["pos"][0]) + abs(p[1] - c["pos"][1]) for c in chosen] or [0])
    near = lambda p: min([abs(p[0] - c["pos"][0]) + abs(p[1] - c["pos"][1]) for c in chosen] or [99])
    good = sorted((far(p) + 6 * rng.random(), p) for p in rim if near(p) >= 10) or sorted((far(p), p) for p in rim)
    at = list(good[len(good) // 4][1]) if good else [w // 2, h // 2]
    dx, dy = at[0] - (w - 1) / 2, at[1] - (h - 1) / 2
    side = (0 if dx < 0 else 1) if abs(dx) >= abs(dy) else (2 if dy < 0 else 3)
    return chosen, at, SIDE_NAMES[side]


def _site_words(kind, what, hg, clim, shape="valley") -> str:
    """A place to settle, in words: what it has most of, and what it has next."""
    wood = clim.get("wood", "wood")
    main = {"river": "by the river", "water": "by the sea" if shape == "island" else "on the lakeshore", "forest": f"at the edge of the {wood}",
            "rock": "below the rocks", "soil": "on dark, good soil", "open": "in a wide meadow"}
    more = {"river": "near the river", "water": "near the water", "forest": f"near the {wood}", "rock": "with stone at hand",
            "soil": "with soil for fields", "open": "with room to grow"}
    second = sorted((k for k in what if k != kind and what[k] >= 1.0 and not {k, kind} <= {"river", "water"}), key=lambda k: -what[k])
    text = main[kind] + (f", {more[second[0]]}" if second else "")
    return text + (", on high ground" if hg >= 8 else "")
