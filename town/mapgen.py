"""The map, grown from a seed: water, rock, forest, soil and meadow, and the things that can be gathered on them.

Everything random comes from engine.Rng, so the same seed always gives the same world, whatever the Python version.
"""

from __future__ import annotations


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
                if n.get("later") or n.get("mark"):
                    continue                           # what a later version added to the land is placed afterwards (see add); what belongs to a landmark comes with it
                here = shore(x, y) if n["terrain"] == "shore" else rows[y][x] == chars[n["terrain"]]
                if here and f"{x},{y}" not in nodes and rng.random() < n["density"]:
                    nodes[f"{x},{y}"] = {"kind": kind, "stock": n["stock"], "back": 0}
    return rows, nodes, [cx, cy]


def add(rng, rows, nodes, rules, kinds, taken=()) -> int:
    """What a later version added to the land (reeds at the shore, clay in the soil, ore in the rock), placed on free
    tiles of the right ground from numbers of its own: so the trees and stones of a seed stand where they always
    stood, and a world from before gets the same as a new one. `taken`: tiles where something stands. Returns how
    many places were added."""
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
                    if roll < n["density"]:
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
