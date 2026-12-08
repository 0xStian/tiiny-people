/* What stands on the ground: tiles, what grows on them, and the buildings in every stage of being built.
   A building is drawn by a function that gets the tile's kit (iso.js) and `k`, how far it is built (0 to 1). */
import { TW, TH, iso, kit, oval, poly, line, shade } from './iso.js';

const LAND = {      // the colour of each kind of ground, season by season
  spring: {'.': [152, 202, 112], ',': [190, 160, 108], 'f': [114, 172, 98], '^': [170, 166, 158], '~': [96, 164, 216], ':': [128, 182, 208]},
  summer: {'.': [142, 190, 108], ',': [196, 168, 112], 'f': [104, 160, 92], '^': [170, 166, 158], '~': [92, 158, 212], ':': [124, 176, 204]},
  autumn: {'.': [180, 176, 104], ',': [186, 150, 100], 'f': [152, 142, 84], '^': [166, 160, 150], '~': [88, 146, 196], ':': [118, 164, 190]},
  winter: {'.': [186, 200, 180], ',': [180, 170, 152], 'f': [160, 180, 162], '^': [178, 180, 184], '~': [112, 160, 204], ':': [136, 174, 200]},
};
const SNOW = [241, 245, 250], ICE = [205, 226, 240];
const DRY = {'.': [196, 182, 112], 'f': [150, 150, 88], ',': [204, 172, 120]};      // the land in a drought: the grass straw-coloured, the forest floor dusty
const LEAVES = {    // a tree's three shades from below to the top, by season; in autumn each tree turns its own colour
  spring: [['#3f8a45', '#56a652', '#7cc46a']],
  summer: [['#2f6b3a', '#3b8246', '#4f9a55']],
  autumn: [['#b5651d', '#d07f2a', '#e59a3c'], ['#8f2f22', '#b0412c', '#cf5a3a'], ['#a8891f', '#c9a62c', '#e3c146'], ['#6b7a35', '#86923f', '#a3ab52']],
};
const BUSH = {spring: ['#458a45', '#5aa457'], summer: ['#3d7d3f', '#4d9450'], autumn: ['#8a6a35', '#a8843f']};
const grain = (x, y) => (((x * 73856093) ^ (y * 19349663)) >>> 0) % 13 - 6;
const mix3 = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
const hex = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
const rgb = c => `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`;
/* The colours of what is in leaf at this moment: of the season's own set, or between two seasons' sets while one
   comes in. `pick` chooses among a season's sets (in autumn every tree turns its own colour). */
function foliage(L, sets, pick) {
  const of = season => { const s = sets[season]; return s ? (Array.isArray(s[0]) ? s[pick % s.length] : s) : null; };
  const a = of(L.from), b = of(L.season);
  if (!a || !b || L.mix >= 1) return (L.mix >= 1 ? b : b || a) || a;
  return a.map((c, i) => rgb(mix3(hex(c), hex(b[i]), L.mix)));
}
const BEFORE = {spring: 'winter', summer: 'spring', autumn: 'summer', winter: 'autumn'};
/* A world of 8.0 has a look of its own (engine.look_of, sent with the world): a tint for each kind of ground, the
   colour of its shores, its kinds of tree, the colours of its roofs and walls. It rides on the look of the moment
   (L.world) and on what a building is drawn with (env.world); a world of before has none and looks as it always did. */
function retint(c, [dh, ks, kl]) {     // a colour turned round the colour wheel by dh degrees, its saturation and lightness times ks and kl
  const [r, g, b] = c.map(v => v / 255), mx = Math.max(r, g, b), mn = Math.min(r, g, b);
  let h = 0, s = 0, l = (mx + mn) / 2;
  if (mx !== mn) { const d = mx - mn; s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn); h = 60 * (mx === r ? (g - b) / d + (g < b ? 6 : 0) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4); }
  h = ((h + dh) % 360 + 360) % 360; s = Math.max(0, Math.min(1, s * ks)); l = Math.max(0, Math.min(1, l * kl));
  if (!s) return [l * 255, l * 255, l * 255];
  const q = l < 0.5 ? l * (1 + s) : l + s - l * s, p = 2 * l - q, f = u => { u = ((u % 1) + 1) % 1; return u < 1 / 6 ? p + (q - p) * 6 * u : u < 1 / 2 ? q : u < 2 / 3 ? p + (q - p) * (2 / 3 - u) * 6 : p; };
  return [f(h / 360 + 1 / 3) * 255, f(h / 360) * 255, f(h / 360 - 1 / 3) * 255];
}
const TREE_KINDS = ['birch', 'pine', 'round', 'willow'];
const hash01 = (a, b) => ((((a * 374761393) ^ (b * 668265263)) >>> 0) % 1009) / 1009;
/* Which kind of tree stands here, in a world of 8.0 (else the round one there always was): by the world's mix of
   kinds, in stands of a kind with a few others among them. */
export function treeKind(x, y, world) {
  const w = world && world.trees, total = w ? TREE_KINDS.reduce((s, k) => s + (w[k] || 0), 0) : 0;
  if (!total) return 'round';
  let r = (hash01(x, y) < 0.7 ? hash01(x >> 2, (y >> 2) + 7919) : hash01(x + 31, y + 17)) * total;
  for (const k of TREE_KINDS) { r -= w[k] || 0; if (r < 0) return k; }
  return 'round';
}

/* The look of a moment, for everything that is drawn: {season, from (the one before), mix (how far the season has come
   in, 0 to 1), snow (how much lies, 0 to 1), wind (0 to 1), sky, rows (the land, to know a shore from open water)}. */
export function look(season = 'summer', o = {}) {
  const L = {season, from: o.from || BEFORE[season] || season, mix: o.mix == null ? 1 : Math.max(0, Math.min(1, o.mix)), snow: Math.max(0, Math.min(1, o.snow || 0)),
    wind: o.wind || 0, sky: o.sky || 'clear', rows: o.rows || null, ground: {}, dry: Math.max(0, Math.min(1, o.dry || 0)), world: o.world && o.world.tint ? o.world : null};
  for (const ch of Object.keys(LAND.summer)) {
    let c = mix3((LAND[L.from] || LAND.summer)[ch], (LAND[season] || LAND.summer)[ch], L.mix);
    const tint = L.world && (L.world.tint[ch] || (ch === ':' ? L.world.tint['~'] : null));
    if (tint) c = retint(c, tint);
    L.ground[ch] = ch === '~' || ch === ':' ? c : mix3(DRY[ch] && L.dry ? mix3(c, DRY[ch], L.dry * 0.75) : c, SNOW, L.snow * 0.92);
  }
  if (L.world && L.world.shore) L.shore = mix3(L.world.shore, SNOW, L.snow * 0.92);
  return L;
}
const SUMMER = look('summer');
/* How much of each season shows right now: {spring: 0.3, winter: 0.7}. */
const share = L => L.mix >= 1 || L.from === L.season ? {[L.season]: 1} : {[L.from]: 1 - L.mix, [L.season]: L.mix};
/* A fire on the ground: `big` 1 for the meeting place's own, more when the town stands round it. */
export function fire(g, x, y, t, big = 1, glow = false) {
  oval(g, x, y, 7 * big, 3.2 * big, '#4d3b2a');
  const f = (7 + Math.sin(t / 110) * 2) * big, w = big;
  poly(g, [x - 4.5 * w, y, x - 1 * w, y - f - 7 * big, x + 1.5 * w, y - f * 0.6, x + 4.5 * w, y], '#f08a2c'); poly(g, [x - 2.2 * w, y, x, y - f, x + 2.2 * w, y], '#ffd76a');
  if (big > 1) for (let i = 0; i < 3; i++) { const a = (t / 700 + i / 3) % 1; oval(g, x + Math.sin(t / 300 + i * 2.1) * 5, y - f - 8 - a * 22, 1.2 * (1 - a), 1.2 * (1 - a), '#ffd76a'); }      // sparks go up
  if (glow) oval(g, x, y - 4, 40 * big, 20 * big, 'rgba(255,190,90,.16)');
}
/* A crate that nobody brought: what whoever watches the town left by the fire. What is in it shows over its rim
   (food, wood or stone), and it has a faint light of its own. */
export function drawCrate(g, tx, ty, what, t) {
  const [x, y] = iso(tx, ty), K = kit(g, x, y), top = (u, v) => K.P(u, v, 8.8);
  oval(g, x, y + 2, 14, 6, 'rgba(0,0,0,.17)');
  oval(g, x, y - 4, 23, 11.5, `rgba(255,226,140,${0.15 + 0.05 * Math.sin(t / 420)})`);
  K.box(0.15, 0.13, 8, '#a8824a');
  line(g, [...K.P(-0.15, 0.13, 4), ...K.P(0.15, 0.13, 4), ...K.P(0.15, -0.13, 4)], '#7a5a2a', 0.9);
  for (const u of [-0.05, 0.05]) line(g, [...K.P(u, 0.13, 0.4), ...K.P(u, 0.13, 7.6)], '#7a5a2a', 0.8);
  if (what === 'food') for (const [u, v, c] of [[-0.07, -0.03, '#c22f4b'], [0.02, 0.04, '#e0a63c'], [0.07, -0.05, '#c22f4b'], [-0.02, -0.07, '#6aa84f'], [-0.08, 0.06, '#e0a63c']]) { const [px, py] = top(u, v); oval(g, px, py, 3, 2.4, c); }
  else if (what === 'wood') for (const v of [-0.06, 0, 0.06]) { const [ax, ay] = top(-0.11, v), [bx, by] = top(0.11, v); line(g, [ax, ay, bx, by], '#8a5d36', 3.4); oval(g, bx, by, 1.6, 1.7, '#d9b98a'); }
  else for (const [u, v, s] of [[-0.06, -0.02, 1], [0.05, 0.03, 0.9], [0, -0.07, 0.7]]) { const [px, py] = top(u, v); poly(g, [px - 4 * s, py + 1, px - 2 * s, py - 3 * s, px + 2 * s, py - 3.4 * s, px + 4 * s, py, px + 1.5 * s, py + 2], '#96938b'); }
  for (let i = 0; i < 3; i++) { const f = ((t / 1600) + i / 3) % 1; oval(g, x - 8 + i * 8 + Math.sin(t / 500 + i * 2) * 2, y - 11 - f * 16, 1.1 * (1 - f), 1.1 * (1 - f), `rgba(255,236,170,${0.9 * (1 - f)})`); }
}
/* A campfire where the town gathers before it has a meeting place: a few logs, and the fire. */
export function drawCampfire(g, tx, ty, t) {
  const [x, y] = iso(tx, ty);
  line(g, [x - 8, y + 2, x + 7, y - 1], '#6b4a2b', 3.2); line(g, [x - 7, y - 2, x + 8, y + 2.5], '#7a5636', 3.2);
  fire(g, x, y, t, 1.3, true);
}

const DIMS = {shelter: [0.34, 0.3, 31], store: [0.36, 0.36, 19], workshop: [0.36, 0.32, 28], well: [0.24, 0.24, 30], meeting_place: [0.4, 0.4, 14], monument: [0.22, 0.22, 46],
  weaver: [0.33, 0.29, 29], kiln: [0.28, 0.28, 28], smithy: [0.36, 0.31, 30], house: [0.3, 0.26, 30], bridge: [0.3, 0.3, 14], pen: [0.4, 0.4, 15],
  jetty: [0.3, 0.3, 14], lodge: [0.34, 0.3, 29], quarry: [0.38, 0.36, 26], shrine: [0.26, 0.24, 31], healer: [0.3, 0.27, 27],
  lighthouse: [0.27, 0.27, 63], mill: [0.33, 0.3, 40], school: [0.39, 0.31, 30], bathhouse: [0.39, 0.33, 26],
  orchard: [0.42, 0.42, 30], garden: [0.4, 0.36, 12], lookout: [0.2, 0.2, 62], bench: [0.24, 0.12, 10], hut: [0.27, 0.23, 26], cairn: [0.2, 0.2, 24], tavern: [0.42, 0.34, 42]};   // half length along x and y (tiles), height (px)
/* The great works stand in three stages: how high each is after its first, its second and its third. And how far one is,
   in stages: 0 to 1 while its first storey goes up, 1 to 2 while its walls do, 2 to 3 for what makes it what it is. */
export const GREAT = {lighthouse: [20, 46, 63], mill: [13, 37, 40], school: [6, 28, 30], bathhouse: [4, 17, 26]};
const grown = (k, b) => !b.done ? k : (b.level || 1) + (b.up && !Object.keys(b.up.need || {}).length ? b.up.p : 0);
const ROOFS = ['#a4503c', '#8a6a3a', '#5f7f58', '#b0683a'];      // shelters differ a little, by where they stand
const clamp = v => Math.max(0, Math.min(1, v));

export function drawTile(g, x, y, ch, t, L = SUMMER) {
  const [sx, sy] = iso(x, y), n = grain(x, y), parts = share(L);
  let c = L.ground[ch] || L.ground['.'];
  if (L.shore && L.rows && (ch === '.' || ch === ',')) {       // (a world of 8.0) the land along the water: sand, pebbles or mud, as its climate has it
    const R = L.rows, wet = (u, v) => R[v] && (R[v][u] === '~' || R[v][u] === ':');
    if (wet(x - 1, y) || wet(x + 1, y) || wet(x, y - 1) || wet(x, y + 1)) c = mix3(c, L.shore, 0.55);
  }
  if (ch === '~' || ch === ':') {
    const winter = parts.winter || 0;
    if (winter > 0.3 && L.rows) {         // in winter the water freezes along its shores
      const R = L.rows, land = (R[y] && (R[y][x - 1] || '~') !== '~') || (R[y] && (R[y][x + 1] || '~') !== '~') || (R[y - 1] && R[y - 1][x] !== '~') || (R[y + 1] && R[y + 1][x] !== '~');
      if (land) c = mix3(c, ICE, Math.min(1, (winter - 0.3) * 1.4) * (0.55 + 0.4 * L.snow));
    }
    const wave = Math.sin(t / 900 + x * 0.9 + y * 0.6) * (9 - 5 * winter);
    c = [c[0] + wave, c[1] + wave, c[2] + wave / 2];
  }
  poly(g, [sx, sy - TH / 2 - 0.6, sx + TW / 2 + 0.6, sy, sx, sy + TH / 2 + 0.6, sx - TW / 2 - 0.6, sy], `rgb(${c[0] + n | 0},${c[1] + n | 0},${c[2] + n | 0})`);
  if (ch === ':') {                       // a ford: shallow water with stones to step on
    for (const [dx, dy, r] of [[-8, -1, 3.2], [-1, 1.6, 3.7], [7, -0.6, 3]]) { oval(g, sx + dx, sy + dy + 1, r + 0.7, r * 0.55 + 0.5, 'rgba(30,60,80,.22)'); oval(g, sx + dx, sy + dy, r, r * 0.55, (L.snow > 0.3 ? '#dfe3e6' : '#aaa69c')); }
    return;
  }
  if (ch !== '.' && ch !== 'f') return;
  const bare = 1 - L.snow;                // what lies on the ground shows less the more snow covers it
  if (ch === '.' && n > 3 && bare > 0.3) { g.strokeStyle = `rgba(70,120,60,${0.45 * bare * (1 - (parts.winter || 0) * 0.6)})`; g.lineWidth = 1; g.beginPath(); g.moveTo(sx - 6, sy + 2); g.lineTo(sx - 5, sy - 3); g.moveTo(sx + 5, sy + 3); g.lineTo(sx + 7, sy - 2); g.stroke(); }
  if (parts.spring && ch === '.' && (n === -5 || n === -2 || n === 2)) {         // flowers in the meadow
    const a = parts.spring * bare, cols = ['255,255,255', '255,224,102', '244,170,196'];
    for (let i = 0; i < 3; i++) oval(g, sx + ((n * 7 + i * 11) % 19) - 9, sy + ((n * 5 + i * 7) % 9) - 4, 1.5, 1.2, `rgba(${cols[(i + n + 6) % 3]},${a})`);
  }
  if (parts.autumn && (n === -4 || n === 0 || n === 5 || (ch === 'f' && n > 1))) {       // fallen leaves
    const a = parts.autumn * bare * 0.9, cols = ['200,110,40', '170,60,40', '214,160,50'];
    for (let i = 0; i < 3; i++) oval(g, sx + ((n * 9 + i * 13) % 21) - 10, sy + ((n * 3 + i * 5) % 9) - 4, 1.8, 1, `rgba(${cols[(i + n + 6) % 3]},${a})`);
  }
}

/* A path paved with stone, over one tile: flagstones lying flat on the ground. It is laid out in the land's own
   measure (u east, v south, the tile being 1 across) and only then brought onto the screen, so its edges and the
   joints between the stones run as the tiles do, and nothing of it reaches past its own edge. A stretch goes out to
   every side that has a way too; the stones are one filled shape (no seams), the joints faint lines on it. */
const WAYS = [[1, 0], [-1, 0], [0, 1], [0, -1]];           // east, west, south, north: as `to` is given
const cut = (g, a, b, col, width) => { g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.strokeStyle = col; g.lineWidth = width; g.lineCap = 'butt'; g.stroke(); };
function paving(g, x, y, sx, sy, to, snow) {
  const h = 0.16, mid = 0.38, far = 0.52;                 // half its width; where a joint lies; a little past the tile's edge, under the next tile's stones
  const at = (u, v) => [sx + (u - v) * TW / 2, sy + (u + v) * TH / 2];
  const stone = mix3([188, 184, 174], SNOW, snow * 0.55), dark = mix3([112, 106, 96], SNOW, snow * 0.4).map(c => c | 0);
  // the four corners of a stretch from a to b along a side's direction, k to either side of the middle line
  const box = ([du, dv], a, b, k = h) => [at(du * a + dv * k, dv * a - du * k), at(du * b + dv * k, dv * b - du * k), at(du * b - dv * k, dv * b + du * k), at(du * a - dv * k, dv * a + du * k)];
  const lone = !to.some(Boolean), c = lone ? 0.24 : h;    // a stone on its own is a bigger one
  const tint = n => n > 0 ? `rgba(255,255,255,${n * 0.014})` : `rgba(40,34,26,${-n * 0.013})`;
  g.beginPath();                                          // the stones: the middle one and a stretch to every side that goes on
  for (const q of [box(WAYS[0], -c, c, c), ...WAYS.filter((_, i) => to[i]).map(d => box(d, -h, far))]) { g.moveTo(q[0][0], q[0][1]); for (const p of q.slice(1)) g.lineTo(p[0], p[1]); g.closePath(); }
  g.fillStyle = rgb(stone); g.fill();
  poly(g, box(WAYS[0], -c, c, c).flat(), tint(grain(x + 7, y + 3)));         // every stone a shade of its own
  WAYS.forEach((d, i) => {
    if (!to[i]) return;
    poly(g, box(d, h, mid).flat(), tint(grain(x * 3 + i, y * 5 - i)));
    poly(g, box(d, mid, far).flat(), tint(grain(2 * x + d[0], 2 * y + d[1])));       // the one across an edge has the same shade from both sides
  });
  const seam = `rgba(${dark},.42)`, rim = `rgba(${dark},.62)`;
  WAYS.forEach((d, i) => {
    if (!to[i]) { const [a, , , f] = box(d, c, c, c); return cut(g, a, f, rim, 1); }      // this side goes nowhere: the stones end here
    for (const k of [h, mid]) { const [p, , , q] = box(d, k, k); cut(g, p, q, seam, 0.8); }        // joints across: from edge to edge and no further
    const [r, s, u, w] = box(d, h, far);
    cut(g, r, s, rim, 1); cut(g, w, u, rim, 1);                                                   // and the path's two edges
  });
}

/* A way over a tile: a trail worn in by feet (how 1), one trodden deep (2), or a path paved with stone (3). It runs from
   the middle of the tile towards every neighbour that has one too (`to`: what lies to the [east, west, south, north]
   as the land's x and y run: 0 or how that tile is trodden), so the stretches join up. `lamp`: a lantern stands here
   (a town lights its paved paths at night). */
export function drawWay(g, x, y, how, to, L = SUMMER, night = false, lamp = false, t = 0) {
  const [sx, sy] = iso(x, y), snow = L.snow || 0;
  if (how === 3) paving(g, x, y, sx, sy, to, snow);
  else {
    const ends = [[TW / 4, TH / 4], [-TW / 4, -TH / 4], [-TW / 4, TH / 4], [TW / 4, -TH / 4]].map((d, i) => [...d, to[i]]).filter(d => d[2]);
    const earth = mix3(how === 1 ? [176, 150, 104] : [158, 128, 88], SNOW, snow * 0.7);
    const col = `rgba(${earth[0] | 0},${earth[1] | 0},${earth[2] | 0},${how === 1 ? 0.62 : 0.86})`, wide = how === 1 ? 3.4 : 5.4;
    if (!ends.length) oval(g, sx, sy, wide * 1.3, wide * 0.65, col);                                             // a stretch on its own: a worn patch
    for (const [dx, dy, next] of ends) {                  // to the middle of the next tile; only to the edge where the stones begin
      if (next === 3) cut(g, [sx, sy], [sx + dx, sy + dy], col, wide);
      else line(g, [sx, sy, sx + dx * 2.02, sy + dy * 2.02], col, wide);
    }
    if (ends.length) oval(g, sx, sy, wide * 0.72, wide * 0.36, col);
  }
  if (lamp) drawLamp(g, x, y, night, t);
}
/* A lantern on a post beside a paved path; lit at night. */
export function drawLamp(g, x, y, night = false, t = 0) {
  const [sx, sy] = iso(x, y), lx = sx - 9, ly = sy - 3;
  line(g, [lx, ly + 3, lx, ly - 11], '#5a4a3a', 1.8);
  g.fillStyle = night ? '#ffd76a' : '#d9cfa8'; g.fillRect(lx - 2.2, ly - 15.5, 4.4, 4.8);
  line(g, [lx - 3, ly - 15.8, lx + 3, ly - 15.8], '#4a3c2e', 1.4);
  if (night) oval(g, lx, ly - 11, 17 + Math.sin(t / 420 + x) * 1.2, 9, 'rgba(255,205,110,.2)');
}

/* A stone in the graveyard: grey and rounded, with a few flowers in the colour of whoever lies there; snow on it in winter. */
export function drawGrave(g, x, y, hue, L = SUMMER, lit = false) {
  const [sx, sy0] = iso(x, y), sy = sy0 - 2, snow = L.snow || 0;
  oval(g, sx, sy + 4, 11, 4.4, 'rgba(0,0,0,.16)');
  oval(g, sx + 1, sy + 5, 9, 3.4, '#8f7a5c');                                         // the turned earth
  g.fillStyle = '#9d9a92'; g.beginPath(); g.moveTo(sx - 5.5, sy + 3); g.lineTo(sx - 5.5, sy - 8); g.quadraticCurveTo(sx - 5.5, sy - 14, sx, sy - 14); g.quadraticCurveTo(sx + 5.5, sy - 14, sx + 5.5, sy - 8); g.lineTo(sx + 5.5, sy + 3); g.closePath(); g.fill();
  g.fillStyle = '#b9b6ad'; g.beginPath(); g.moveTo(sx - 5.5, sy + 3); g.lineTo(sx - 5.5, sy - 8); g.quadraticCurveTo(sx - 5.5, sy - 14, sx, sy - 14); g.lineTo(sx, sy + 3); g.closePath(); g.fill();
  line(g, [sx - 2.6, sy - 7.5, sx + 2.6, sy - 7.5], 'rgba(70,66,60,.55)', 1); line(g, [sx - 2, sy - 4.5, sx + 2, sy - 4.5], 'rgba(70,66,60,.4)', 1);
  if (snow > 0.2) oval(g, sx, sy - 13.2, 5, 1.8, `rgba(243,246,250,${snow})`);
  else for (const [dx, dy] of [[-8, 4], [-5.5, 6], [7.5, 5]]) { line(g, [sx + dx, sy + dy, sx + dx, sy + dy - 3.5], '#4f8f45', 1); oval(g, sx + dx, sy + dy - 4.4, 1.6, 1.6, `hsl(${hue} 70% 62%)`); }
  if (lit) { oval(g, sx + 7, sy + 2.5, 1.2, 1.8, '#ffd76a'); oval(g, sx + 7, sy + 2, 9, 5, 'rgba(255,205,110,.22)'); }      // a candle, on the day of the burial
}
/* A feast round the fire: a ring of posts with a string of coloured lanterns from one to the next. */
export function drawGarland(g, tx, ty, t, night = false) {
  const [x, y] = iso(tx, ty), n = 8, R = 2.5, cols = ['#e86a5a', '#f2c94c', '#6ab36a', '#5a9ad9', '#c77ad9'];
  const at = i => { const a = i / n * 6.2832 + 0.39; return [x + Math.cos(a) * R * TW / 2 * 0.9, y + Math.sin(a) * R * TH / 2 * 0.9]; };
  for (let i = 0; i < n; i++) {
    const [ax, ay] = at(i), [bx, by] = at(i + 1);
    line(g, [ax, ay, ax, ay - 26], '#6b4a2b', 2);
    g.strokeStyle = 'rgba(250,244,220,.8)'; g.lineWidth = 1; g.beginPath(); g.moveTo(ax, ay - 26); g.quadraticCurveTo((ax + bx) / 2, (ay + by) / 2 - 17, bx, by - 26); g.stroke();
    for (let j = 1; j <= 3; j++) {
      const f = j / 4, px = (1 - f) * (1 - f) * ax + 2 * f * (1 - f) * (ax + bx) / 2 + f * f * bx, py = (1 - f) * (1 - f) * (ay - 26) + 2 * f * (1 - f) * ((ay + by) / 2 - 17) + f * f * (by - 26);
      const sway = Math.sin(t / 500 + i + j) * 0.8;
      oval(g, px + sway, py + 3, 2.4, 3, cols[(i + j) % cols.length]);
      if (night) oval(g, px + sway, py + 3, 7, 6, 'rgba(255,220,140,.16)');
    }
  }
}

/* What grows on a tile. `lean`: how far its top leans, in pixels, instead of what the wind makes of it at moment `t`
   (for a picture of it that is kept and used again: world.js keeps one per look and lean, and sets it down wherever
   such a one stands; then nothing glints either). */
export const NODE_BOX = [-24, -60, 48, 74];       // the room one of them takes round the middle of its tile: left, top, width, height
/* Which of a kind's looks this one has, as far as it depends on where it stands and how much is left of it (the
   season's part is in the look of the moment). Two that answer the same here are drawn alike at the same lean. */
export function nodeLook(x, y, kind, stock, world = null) {
  if (!stock) return kind === 'tree' && world && world.trees ? '0.' + treeKind(x, y, world) : '0';
  if (kind === 'tree') { const n = grain(x, y); return `1.${((n + 6) * 7 + x) % 4}.${(n + 6) % 3 === 0 ? 1 : 0}` + (world && world.trees ? '.' + treeKind(x, y, world) : ''); }
  if (kind === 'berries') return String(Math.max(2, Math.min(5, stock)));
  return '1';
}
/* How far a tree's top leans at this moment, in pixels: a little always, more in wind. */
export const treeSway = (x, y, t, L) => Math.sin(t / 700 + x * 1.3 + y * 0.7) * (0.5 + 3.2 * (L.wind || 0));
export const reedSway = (x, y, t, L) => Math.sin(t / 620 + x * 1.1 + y * 0.8) * (0.8 + 3 * (L.wind || 0));
export function drawNode(g, x, y, kind, stock, L = SUMMER, t = 0, lean = null) {
  let [sx, sy] = iso(x, y);
  if (kind !== 'fish') sy -= kind === 'berries' ? 4 : kind === 'clay' ? 2 : 6;           // at the back of its tile: whoever walks across passes in front
  const parts = share(L), n = grain(x, y), snow = L.snow, white = a => `rgba(243,246,250,${a})`;
  const leafy = 1 - (parts.winter || 0);                           // how much foliage there is: none in the depth of winter
  if (kind === 'tree' && treeKind(x, y, L.world) !== 'round') { drawTreeOf(g, treeKind(x, y, L.world), sx, sy, x, y, n, stock, L, t, lean, parts, snow, leafy, white); return; }
  if (kind === 'log') {                // (something happens every day) a tree the storm felled: the trunk lies on the ground, its crown browning, and its stump beside it
    oval(g, sx, sy + 3, 17, 5, 'rgba(0,0,0,.17)');
    oval(g, sx - 9, sy + 3, 3.6, 1.8, '#8a6a45'); oval(g, sx - 9, sy + 2.4, 3, 1.3, '#c9a26a');
    const [c0, c1] = foliage(L, LEAVES, (n + 6) * 7 + x);
    oval(g, sx + 12, sy - 6, 8.5 * leafy + 2, 5.5 * leafy + 1.5, shade(c0, -0.18)); oval(g, sx + 9, sy - 9, 6 * leafy + 1.5, 4 * leafy + 1, shade(c1, -0.22));
    line(g, [sx - 7, sy + 1.5, sx + 9, sy - 5.5], '#5f4127', 5.2); line(g, [sx - 7, sy + 0.4, sx + 9, sy - 6.6], '#7a5634', 2);
    oval(g, sx - 7.2, sy + 1.4, 2.6, 2.7, '#c9a26a'); oval(g, sx - 7.2, sy + 1.4, 1.2, 1.3, '#a67c4b');      // the cut end
    if (snow > 0.2) line(g, [sx - 6, sy - 1.5, sx + 8, sy - 8], white(snow), 1.6);
    return;
  }
  if (kind === 'blighted') {           // a berry bush the blight is on: grey-brown and drooping, its berries gone
    oval(g, sx, sy + 1, 11, 4, 'rgba(0,0,0,.12)');
    oval(g, sx, sy - 5, 10.5, 7, '#8b7a5a'); oval(g, sx - 3, sy - 8.5, 6.5, 4.5, '#a08c66');
    for (const [dx, dy] of [[-5, -5], [3, -8], [6, -3], [-1, -10], [1, -4]]) oval(g, sx + dx, sy + dy, 1.4, 1.1, '#5e4f3a');
    line(g, [sx - 8, sy - 3, sx - 11, sy + 1], '#6e5a40', 1.2); line(g, [sx + 8, sy - 3, sx + 11, sy + 1], '#6e5a40', 1.2);
    return;
  }
  if (kind === 'hive') {               // the town's hive, bought from a peddler: a straw skep on a stand, with bees about it
    oval(g, sx, sy + 2, 8, 3, 'rgba(0,0,0,.16)');
    line(g, [sx - 5, sy + 1, sx - 5, sy - 4], '#6b4a2b', 1.4); line(g, [sx + 5, sy + 1, sx + 5, sy - 4], '#6b4a2b', 1.4); g.fillStyle = '#7a5634'; g.fillRect(sx - 7, sy - 5, 14, 2);
    for (const [r, y0, c] of [[6.5, -7, '#c99a40'], [5.8, -10, '#d9b45a'], [4.6, -12.6, '#c99a40'], [3, -14.8, '#d9b45a']]) oval(g, sx, sy + y0, r, 2.6, c);
    oval(g, sx, sy - 7.6, 1.4, 1, '#4a3418');
    if (stock && leafy > 0.4) for (const [dx, dy] of [[-8, -12], [6, -15], [9, -9]]) oval(g, sx + dx, sy + dy, 1, 0.8, '#2f2a1f');
    return;
  }
  if (kind === 'tree') {
    oval(g, sx, sy + 2, 15, 6, 'rgba(0,0,0,.18)');
    g.fillStyle = '#6b4a2b'; g.fillRect(sx - 3, sy - 16, 6, 18);
    if (!stock) { oval(g, sx, sy - 16, 4, 2, '#8a6a45'); if (snow > 0.2) oval(g, sx, sy - 16.5, 4.2, 1.8, white(snow)); return; }
    const sway = lean == null ? treeSway(x, y, t, L) : lean;
    if (leafy < 1) {               // the bare tree: trunk and branches, with snow on them when it lies
      g.fillRect(sx - 2, sy - 34, 4, 20);
      const tw = [[-2, -22, -13, -31], [2, -26, 12, -36], [-1, -30, -8, -42], [1, -33, 6, -45], [0, -34, sway * 0.4, -48]];
      for (const [x0, y0, x1, y1] of tw) line(g, [sx + x0, sy + y0, sx + x1 + sway * 0.5, sy + y1], '#6b4a2b', 2);
      if (snow > 0.2 && leafy < 0.45) for (const [, , x1, y1] of tw) oval(g, sx + x1 + sway * 0.5, sy + y1 - 0.5, 3.6, 1.8, white(Math.min(1, snow * 1.2)));
    }
    if (leafy > 0.02) {            // its leaves, in the season's colours; as winter comes the crown thins, in spring it fills out
      const [c0, c1, c2] = foliage(L, LEAVES, (n + 6) * 7 + x), k = Math.sqrt(leafy);
      oval(g, sx + sway * 0.4, sy - 22, 17 * k, 12 * k, c0); oval(g, sx - 2 + sway * 0.7, sy - 32, 13 * k, 10 * k, c1); oval(g, sx + 1 + sway, sy - 41, 8 * k, 7 * k, c2);
      const bloom = (parts.spring || 0) * leafy;
      if (bloom > 0.5 && (n + 6) % 3 === 0) for (const [dx, dy] of [[-8, -24], [6, -20], [-3, -34], [7, -31], [0, -42], [-10, -18]]) oval(g, sx + dx + sway * 0.6, sy + dy, 1.7, 1.5, '#f6c4d4');     // some are in blossom
    }
    if (snow > 0.2 && leafy > 0.3) { oval(g, sx + sway * 0.7, sy - 44, 6.5, 2.6, white(snow * leafy)); oval(g, sx - 4 + sway * 0.5, sy - 36, 7, 2.6, white(snow * leafy * 0.8)); }
  } else if (kind === 'berries') {
    oval(g, sx, sy + 1, 11, 4, 'rgba(0,0,0,.15)');
    if (leafy < 1) for (const [x1, y1] of [[-8, -9], [-3, -13], [3, -12], [8, -8], [0, -6]]) line(g, [sx, sy, sx + x1, sy + y1], '#7a5a3a', 1.5);      // bare twigs
    if (leafy > 0.02) { const [c0, c1] = foliage(L, BUSH, 0), k = Math.sqrt(leafy); oval(g, sx, sy - 6, 11 * k, 8 * k, c0); oval(g, sx - 3 * k, sy - 10 * k, 7 * k, 5 * k, c1); }
    if (snow > 0.2) oval(g, sx - 1, sy - 12, 8, 3, white(snow));
    if (stock) for (const [dx, dy] of [[-5, -5], [3, -8], [6, -3], [-1, -11], [0, -3]].slice(0, Math.max(2, stock))) oval(g, sx + dx, sy + dy, 2, 2, '#c22f4b');
  } else if (kind === 'boulder') {
    oval(g, sx, sy + 2, 14, 5, 'rgba(0,0,0,.18)');
    if (stock) {
      poly(g, [sx - 13, sy, sx - 8, sy - 13, sx + 3, sy - 17, sx + 13, sy - 7, sx + 11, sy + 3, sx - 6, sy + 5], '#8e8b83'); poly(g, [sx - 8, sy - 13, sx + 3, sy - 17, sx + 2, sy - 6, sx - 6, sy - 3], '#b3b0a8');
      if (snow > 0.2) poly(g, [sx - 9, sy - 11, sx - 7.5, sy - 14, sx + 3, sy - 18, sx + 9, sy - 12, sx + 3, sy - 13.5, sx - 2, sy - 11.5], white(snow));
    } else { oval(g, sx - 4, sy, 4, 2.5, '#8e8b83'); oval(g, sx + 5, sy + 1, 3, 2, '#9c998f'); }
  } else if (kind === 'reeds') {       // a bed of reeds at the shore: tall stalks with brown heads; cut down to stubble; pale and bent in winter
    oval(g, sx, sy + 2, 12, 4.5, 'rgba(0,0,0,.13)');
    const winter = parts.winter || 0, autumn = parts.autumn || 0, sway = lean == null ? reedSway(x, y, t, L) : lean;
    const stalk = winter > 0.5 ? '#b7ad8a' : autumn > 0.5 ? '#a89a52' : '#5f9a48', head = winter > 0.5 ? '#8c7f66' : '#6e4a2c';
    const stalks = [[-9, 17], [-6, 22], [-3, 19], [0, 24], [3, 20], [6, 23], [9, 16], [-1, 15]];
    for (const [i, [dx, h]] of stalks.entries()) {
      const tall = stock ? h * (winter > 0.5 ? 0.8 : 1) : 4 + (i % 3), lean = stock ? sway * (h / 24) + (winter > 0.5 ? dx * 0.18 : 0) : 0;
      line(g, [sx + dx, sy + 1, sx + dx + lean, sy + 1 - tall], stalk, 1.5);
      if (stock && i % 2 === 0) { g.save(); g.translate(sx + dx + lean, sy + 1 - tall); g.rotate(lean * 0.05); oval(g, 0, -2.6, 1.5, 3.4, head); g.restore(); }
      else if (stock) line(g, [sx + dx + lean * 0.6, sy + 1 - tall * 0.6, sx + dx + lean * 0.6 + (dx < 0 ? -4 : 4), sy - 2 - tall * 0.75], stalk, 1.2);      // a leaf
    }
    if (snow > 0.2) oval(g, sx, sy + 1, 10, 3, white(snow * 0.8));
  } else if (kind === 'clay') {        // a pit of clay in the soil: red-brown, wet at the bottom; dug out, an empty hollow
    oval(g, sx, sy, 15, 7, '#6f5136'); oval(g, sx, sy + 0.8, 12.5, 5.4, stock ? '#b06a45' : '#5d452f');
    if (stock) {
      oval(g, sx - 3, sy + 1.2, 6, 2.6, '#c47b52'); oval(g, sx + 4, sy - 0.4, 3.4, 1.8, '#9c5a3a');
      for (const [dx, dy, r] of [[-12, -4, 3], [-8, -6.5, 2.4], [11, -3.5, 2.8]]) oval(g, sx + dx, sy + dy, r, r * 0.72, '#b06a45');      // lumps laid out on the rim
    }
    if (snow > 0.2) for (const [dx, dy] of [[-10, -4], [9, -4], [0, -6.5]]) oval(g, sx + dx, sy + dy, 5, 1.8, white(snow));
  } else if (kind === 'rubble') {      // (8.4) dressed stone from the old ruins, in a heap: less of it the more has been carried off
    oval(g, sx, sy + 3, 14, 5.5, 'rgba(0,0,0,.14)');
    const left = Math.max(1, Math.min(5, Math.ceil((stock || 0) / 6)));
    for (const [dx, dz, w] of [[-5, 0, 5], [4, 0, 5.5], [-0.5, 4, 5], [-6, 4.5, 4], [5, 4.6, 4.2]].slice(0, left)) {
      const x0 = sx + dx, y0 = sy + 2 - dz;
      poly(g, [x0 - w, y0, x0, y0 + w * 0.45, x0 + w, y0, x0 + w, y0 - 3.6, x0, y0 - 3.6 + w * 0.45, x0 - w, y0 - 3.6], '#9e978a');
      poly(g, [x0 - w, y0 - 3.6, x0, y0 - 3.6 - w * 0.45, x0 + w, y0 - 3.6, x0, y0 - 3.6 + w * 0.45], '#c2bcb0');
      if (snow > 0.15) poly(g, [x0 - w, y0 - 3.6, x0, y0 - 3.6 - w * 0.45, x0 + w, y0 - 3.6, x0, y0 - 3.6 + w * 0.45], `rgba(243,246,250,${Math.min(0.9, snow)})`);
    }
  } else if (kind === 'ore') {         // ore in the rock: a dark block with veins that glint; worked out, rubble
    oval(g, sx, sy + 2, 14, 5, 'rgba(0,0,0,.18)');
    if (stock) {
      poly(g, [sx - 12, sy, sx - 9, sy - 12, sx + 1, sy - 16, sx + 12, sy - 8, sx + 11, sy + 3, sx - 5, sy + 5], '#5f5a58'); poly(g, [sx - 9, sy - 12, sx + 1, sy - 16, sx + 2, sy - 6, sx - 6, sy - 3], '#7b7572');
      line(g, [sx - 7, sy - 9, sx - 2, sy - 5, sx + 3, sy - 8], '#c97a3a', 1.6); line(g, [sx + 4, sy - 3, sx + 9, sy - 6], '#c97a3a', 1.6);
      const glint = lean == null ? 0.55 + 0.45 * Math.sin(t / 500 + x * 2 + y) : 0.8;
      for (const [dx, dy] of [[-4, -8], [2, -7], [7, -5]]) oval(g, sx + dx, sy + dy, 1.3, 1.3, `rgba(255,214,140,${glint})`);
      if (snow > 0.2) poly(g, [sx - 9.5, sy - 10.5, sx - 8.5, sy - 13, sx + 1, sy - 17, sx + 8, sy - 12, sx + 2, sy - 13, sx - 3, sy - 10.5], white(snow));
    } else { oval(g, sx - 4, sy, 4, 2.5, '#5f5a58'); oval(g, sx + 5, sy + 1, 3, 2, '#6d6865'); oval(g, sx + 1, sy - 2, 2, 1.4, '#c97a3a'); }
  } else if (kind === 'herbs') {      // herbs in the forest: low green tufts with small white and violet flowers; picked, a few stalks; brown in winter
    oval(g, sx, sy + 2, 10, 3.6, 'rgba(0,0,0,.12)');
    const winter = parts.winter || 0, green = winter > 0.5 ? '#8a7a55' : '#4f9a4a', deep = winter > 0.5 ? '#6d5f42' : '#3b7d3c';
    const tufts = stock ? [[-6, 0, 6], [0, -2, 8], [6, 1, 6], [-2, 3, 5], [4, -4, 5]] : [[-3, 1, 3], [3, 0, 3]];
    for (const [dx, dy, h] of tufts) {
      for (const a of [-0.5, 0, 0.5]) line(g, [sx + dx, sy + dy, sx + dx + a * h * 0.8, sy + dy - h], a ? green : deep, 1.3);
      if (stock && winter < 0.5) oval(g, sx + dx, sy + dy - h - 0.6, 1.5, 1.4, (dx + dy) % 2 ? '#f4f0ff' : '#b58ad8');
    }
    if (snow > 0.2) oval(g, sx, sy - 2, 9, 2.6, white(snow * 0.9));
  } else if (kind === 'fish' && stock) {
    const frozen = (parts.winter || 0) > 0.5;
    if (frozen) oval(g, sx, sy, 8, 4, 'rgba(40,80,120,.75)');      // a hole in the ice
    g.strokeStyle = frozen ? 'rgba(240,248,255,.95)' : 'rgba(255,255,255,.75)'; g.lineWidth = 1.2;
    for (const r of frozen ? [8] : [5, 9]) { g.beginPath(); g.ellipse(sx, sy, r, r / 2, 0, 0, 7); g.stroke(); }
    g.strokeStyle = '#5a7d3a'; g.lineWidth = 2; g.beginPath(); g.moveTo(sx + 12, sy + 2); g.lineTo(sx + 14, sy - 14); g.stroke();
  }
}

/* The trees of a world of 8.0 besides the round one: the pine, green the year round; the birch, white-barked and
   light; the willow, its branches hanging down to the water. Drawn as drawNode draws the round one: a stump when it
   has been felled, bare in the depth of winter (not the pine), snow on it when snow lies. */
const BIRCH = {spring: ['#62a64f', '#7bbd60', '#9bd27c'], summer: ['#4c8f45', '#61a652', '#7dbd68'], autumn: [['#c9a32a', '#dcb93c', '#ecd05c'], ['#d4b23a', '#e6c64e', '#f2da72']]};
const WILLOW = {spring: ['#6d9a45', '#86b257', '#a3c872'], summer: ['#5b8a3e', '#71a04c', '#8cb862'], autumn: [['#a49a3c', '#b8ae4c', '#cdc464']]};
function drawTreeOf(g, kind, sx, sy, x, y, n, stock, L, t, lean, parts, snow, leafy, white) {
  const sway = lean == null ? treeSway(x, y, t, L) : lean;
  const stump = (c, top) => { oval(g, sx, sy - top, 4, 2, c); if (snow > 0.2) oval(g, sx, sy - top - 0.5, 4.2, 1.8, white(snow)); };
  if (kind === 'pine') {
    oval(g, sx, sy + 2, 13, 5, 'rgba(0,0,0,.2)');
    g.fillStyle = '#5d4128'; g.fillRect(sx - 2.5, sy - 12, 5, 14);
    if (!stock) return stump('#8a6a45', 12);
    const cols = (parts.winter || 0) > 0.5 ? ['#244636', '#2b5240', '#335d49'] : ['#25523b', '#2e6346', '#3a7552'];
    [[14, -8, -26], [11, -18, -37], [8, -28, -48]].forEach(([w, y0, y1], i) => {
      const s = sway * (0.25 + i * 0.3);
      poly(g, [sx - w, sy + y0, sx + s, sy + y1, sx + w, sy + y0], cols[i]);
      poly(g, [sx + s, sy + y1, sx + w, sy + y0, sx + 1, sy + y0 + 1.5], 'rgba(0,0,0,.14)');
      if (snow > 0.2) poly(g, [sx - w * 0.6 + s * 0.3, sy + y0 - 4, sx + s, sy + y1, sx + w * 0.6 + s * 0.3, sy + y0 - 4, sx + s * 0.6, sy + y0 - 6.5], white(Math.min(1, snow * 1.1)));
    });
    return;
  }
  if (kind === 'birch') {
    oval(g, sx, sy + 2, 12, 4.5, 'rgba(0,0,0,.16)');
    g.fillStyle = '#ebe7dc'; g.fillRect(sx - 2, sy - (stock ? 30 : 14), 4, stock ? 32 : 16);
    g.fillStyle = '#3d3a36'; for (const [dy, w] of [[-4, 2.4], [-10, 1.6], [-17, 2.2], [-24, 1.4]]) if (stock || dy > -14) g.fillRect(sx - 2 + (dy % 3 ? 1.4 : 0), sy + dy, w, 1.3);
    if (!stock) return stump('#d9d3c4', 14);
    if (leafy < 1) for (const [x0, y0, x1, y1] of [[-1, -24, -9, -36], [1, -26, 8, -38], [0, -29, -3, -44], [0, -30, 4, -46]]) line(g, [sx + x0, sy + y0, sx + x1 + sway * 0.5, sy + y1], '#8d8478', 1.2);
    if (leafy > 0.02) {
      const [c0, c1, c2] = foliage(L, BIRCH, (n + 6) * 5 + y), k = Math.sqrt(leafy);
      oval(g, sx + sway * 0.4, sy - 25, 11 * k, 8.5 * k, c0); oval(g, sx - 5 + sway * 0.6, sy - 32, 8 * k, 7 * k, c1); oval(g, sx + 5 + sway * 0.8, sy - 34, 7 * k, 6 * k, c1); oval(g, sx + sway, sy - 41, 6 * k, 5.5 * k, c2);
    }
    if (snow > 0.2 && leafy > 0.3) oval(g, sx + sway * 0.8, sy - 44, 5, 2.2, white(snow * leafy));
    return;
  }
  // the willow
  oval(g, sx, sy + 2, 17, 6, 'rgba(0,0,0,.18)');
  g.fillStyle = '#5b4630'; g.fillRect(sx - 3, sy - 19, 6, 21);
  if (!stock) return stump('#8a6a45', 19);
  const k = Math.sqrt(leafy), [c0, c1, c2] = leafy > 0.02 ? foliage(L, WILLOW, (n + 6) * 3 + x) : ['#9a8a62', '#a89870', '#b6a67e'];
  if (leafy > 0.02) oval(g, sx + sway * 0.4, sy - 30, 17 * k, 9.5 * k, c1);
  for (let i = 0; i < 9; i++) {                // the hanging branches: green in leaf, thin and pale when bare
    const dx = (i - 4) * 4, top = sy - 33 + Math.abs(dx) * 0.35, low = sy - 9 - (i % 3) * 2.5 + (1 - k) * 4;
    line(g, [sx + dx * 0.7, top, sx + dx * 1.18 + sway * (0.6 + (i % 2) * 0.3), low], i % 2 ? c0 : c2, leafy > 0.02 ? 2.4 : 1);
  }
  if (snow > 0.2) oval(g, sx + sway * 0.4, sy - 37, 12, 3, white(snow * 0.9));
}
/* A stake with a pennant where the founders of a world of 8.0 might settle, with its number and, over it, the place in
   words (as large on the screen at every zoom `z`). */
export function drawStake(g, tx, ty, n, why, t, z = 1) {
  const [x, y] = iso(tx, ty), f = Math.sin(t / 380 + n) * 1.8;
  for (let i = 0; i < 2; i++) { const a = ((t / 1600) + i / 2) % 1; g.strokeStyle = `rgba(255,236,170,${0.65 * (1 - a)})`; g.lineWidth = 1.2; g.beginPath(); g.ellipse(x, y, 8 + a * 24, 4 + a * 12, 0, 0, 7); g.stroke(); }
  oval(g, x, y + 2, 8, 3.2, 'rgba(0,0,0,.2)');
  line(g, [x, y + 1, x, y - 32], '#7a5a3a', 2.2);
  poly(g, [x + 1, y - 32, x + 19 + f, y - 27.5 + f * 0.3, x + 1, y - 22], '#e9c46a');
  g.font = '700 8px system-ui, sans-serif'; g.textAlign = 'center'; g.fillStyle = '#5a3d1e'; g.fillText(String(n), x + 7.5, y - 24.5);
  if (why) {
    const k = 1 / Math.max(0.3, z), text = `${n}. ${why}`;
    g.font = `italic 600 ${12 * k}px Georgia, "Times New Roman", serif`; g.lineJoin = 'round'; g.strokeStyle = 'rgba(253,246,227,.95)'; g.lineWidth = 3.6 * k;
    g.strokeText(text, x, y - 38 - 4 * k); g.fillStyle = '#3a2c1d'; g.fillText(text, x, y - 38 - 4 * k);
  }
  g.textAlign = 'left';
}

/* ---- pieces buildings share ---- */
function log(K, u, v, z = 0) { const [x, y] = K.P(u, v, z); K.quad([[x - 6, y - 1.5], [x + 5, y + 1], [x + 5, y - 2], [x - 6, y - 4.5]], '#8a5d36'); oval(K.g, x + 5, y - 0.5, 1.5, 1.6, '#d9b98a'); }
function rock(K, u, v, s = 1) { const [x, y] = K.P(u, v); poly(K.g, [x - 4 * s, y, x - 2 * s, y - 4 * s, x + 2 * s, y - 4.5 * s, x + 4 * s, y - 1 * s, x + 2 * s, y + 1.5 * s], '#96938b'); poly(K.g, [x - 2 * s, y - 4 * s, x + 2 * s, y - 4.5 * s, x + 1 * s, y - 2 * s, x - 1.5 * s, y - 1.5 * s], '#b9b6ad'); }
function crate(K, u, v, z = 0, s = 0.055) { const [x, y] = K.P(u, v, z), C = kit(K.g, x, y); C.box(s, s, 6, '#a07a3c'); line(K.g, [...C.P(s, -s, 3), ...C.P(s, s, 3), ...C.P(-s, s, 3)], '#7a5a2a', 0.8); }

/* What a site shows before the walls go up: the place marked out with stakes and string, a flag in its founder's
   colour, and what has been brought so far. */
function marked(K, a, b, hue, cost, need, t) {
  const g = K.g, c = [[-a, -b], [a, -b], [a, b], [-a, b]];
  K.quad(c.map(([u, v]) => K.P(u, v)), 'rgba(120,90,50,.18)');
  line(g, [...c, c[0]].flatMap(([u, v]) => K.P(u, v, 5)), 'rgba(250,244,220,.9)', 1);
  for (const [u, v] of c) K.pole(u, v, 7, '#7a5a3a', 2.2);
  const [fx, fy] = K.P(-a, -b, 7), wave = Math.sin(t / 260) * 1.5;
  line(g, [fx, fy, fx, fy - 13], '#7a5a3a', 1.6);
  poly(g, [fx, fy - 13, fx + 10, fy - 10.5 + wave, fx, fy - 7.5], `hsl(${hue} 68% 56%)`);
  const got = r => Math.max(0, (cost[r] || 0) - ((need || {})[r] || 0));
  const logs = Math.min(5, Math.ceil(got('wood') / 3)), stones = Math.min(5, Math.ceil(got('stone') / 3));
  for (let i = 0; i < logs; i++) log(K, a + 0.12, b - 0.18 + (i % 3) * 0.1, i >= 3 ? 4 : 0);
  for (let i = 0; i < stones; i++) rock(K, -a + 0.08 + (i % 3) * 0.13, b + 0.14 - (i >= 3 ? 0.07 : 0), i >= 3 ? 0.8 : 1);
}
function scaffold(K, a, b, h) {
  const A = a + 0.06, B = b + 0.06;
  for (const [u, v] of [[-A, B], [A, B], [A, -B]]) K.pole(u, v, h + 6, '#8a6a45', 1.8);
  line(K.g, [...K.P(-A, B, h * 0.55), ...K.P(A, B, h * 0.55), ...K.P(A, -B, h * 0.55)], '#8a6a45', 1.6);
}
const walls = k => clamp(k / 0.7), roofing = k => clamp((k - 0.75) / 0.25);

/* What a town has agreed on about its looks (`env.laws`, its customs that change them: {doors: colour, lanterns: 1,
   flowers: 1, flag: colour}): every door and shutter in one colour, a lantern at every door, flowers at every window,
   one flag over the meeting place and on the towers. Drawn only: nothing of it is kept with the world. */
const PAINT = {red: ['#a83a32', '#cf5d50'], blue: ['#33609c', '#5f8fd0'], green: ['#3a7a48', '#62a86c'], yellow: ['#c99a22', '#ecc758'], white: ['#e6dfcc', '#fbf7ea']};      // a door, and the trim round a window
export const FLAGS = {red: '#d2473c', blue: '#3f78c8', green: '#3f9a57', yellow: '#eabf3a', white: '#f6f2e6'};
const painted = env => (env.laws && PAINT[env.laws.doors]) || null;
/* A door's colour: light in it while someone inside is up; else the town's colour, if it has agreed on one; else its own (by day, by night). */
const doorOf = (env, lit, day, night) => { const p = painted(env); return lit ? '#ffd76a' : p ? (env.night ? shade(p[0], -0.45) : p[0]) : env.night ? night : day; };
const trimOf = (env, own) => { const p = painted(env); return p ? (env.night ? shade(p[1], -0.4) : p[1]) : own; };
/* A lantern hung beside a door, at (u, v) and height z of the building's own tile: lit at night. */
function doorLamp(K, u, v, z, env) {
  if (!(env.laws && env.laws.lanterns)) return;
  const g = K.g, [x, y] = K.P(u, v, z);
  line(g, [x, y - 5.6, x, y - 3.8], '#4a3c2e', 1);
  g.fillStyle = env.night ? '#ffd76a' : '#d9cfa8'; g.fillRect(x - 1.4, y - 3.8, 2.8, 3.5);
  line(g, [x - 1.9, y - 3.9, x + 1.9, y - 3.9], '#4a3c2e', 1.1); line(g, [x - 1.6, y - 0.2, x + 1.6, y - 0.2], '#4a3c2e', 0.9);
  if (env.night) oval(g, x, y + 3, 14 + Math.sin(env.t / 430 + u * 40) * 1, 7.5, 'rgba(255,205,110,.22)');
}
/* A box of flowers under a window in the left wall (from u0 to u1, its sill at height z): in flower from spring to autumn, bare under snow. */
const BOX_BLOOM = ['#f2c94c', '#e86a8a', '#ffffff', '#c084e8', '#f08a4b'];
function windowBox(K, bb, u0, u1, z, env, n = 0) {
  if (!(env.laws && env.laws.flowers)) return;
  const g = K.g, winter = env.snow > 0.3 || env.frozen;
  K.onLeft(bb + 0.004, u0 - 0.012, u1 + 0.012, z, z + 1.5, '#8f6a45', '#5f4326');
  if (winter) { const [x0, y0] = K.P(u0, bb + 0.012, z + 1.9), [x1, y1] = K.P(u1, bb + 0.012, z + 1.9); line(g, [x0, y0, x1, y1], 'rgba(243,246,250,.9)', 1.6); return; }
  for (let i = 0; i < 4; i++) {
    const [x, y] = K.P(u0 + (u1 - u0) * (i + 0.5) / 4, bb + 0.012, z + 2.2);
    oval(g, x, y + 0.5, 1.5, 1, '#4f9440'); oval(g, x, y - 0.6, 1.35, 1.25, BOX_BLOOM[(n + i) % BOX_BLOOM.length]);
  }
}
/* The town's flag on a pole that stands at (u, v) of the tile, `h` high. */
function flagAt(K, u, v, h, colour, t, phase = 0) {
  const g = K.g, [fx, fy] = K.P(u, v, 0), wave = Math.sin(t / 260 + phase) * 1.8;
  line(g, [fx, fy, fx, fy - h], '#6b4a2b', 1.9);
  poly(g, [fx, fy - h, fx + 13, fy - h + 3.2 + wave, fx, fy - h + 7.6], colour, 'rgba(0,0,0,.18)', 0.6);
  oval(g, fx, fy - h - 0.8, 1.3, 1.3, '#d9b84a');
}

const MODELS = {
  shelter(K, k, b, env) {
    const roofs = (env.world && env.world.roofs) || ROOFS, [a, bb] = DIMS.shelter, H = 17, h = H * walls(k), roof = roofs[(b.x * 7 + b.y * 13) % roofs.length];
    K.box(a, bb, h, '#b98352', 0, roofing(k) <= 0);
    if (h > 12) {
      K.onRight(a, -0.09, 0.09, 0, 11, doorOf(env, env.lit && k >= 1, '#5a3b24', '#3d2a1c'));                      // the door, in the gable end: light in it while someone inside is up
      K.onLeft(bb, -0.14, 0.02, 6.5, 12, env.lit && k >= 1 ? '#ffd76a' : env.night ? '#2f2a33' : '#6f4a2c', trimOf(env, '#8a6238'));      // a window
    }
    if (k >= 0.7 && k < 1) K.rafters(a, bb, H, 14, '#8a6a45');
    if (roofing(k) > 0) K.gable(a, bb, H, 14, roof, 0.06, roofing(k), k >= 1 ? env.snow : 0);
    if (k >= 1 && env.world && env.world.roofs && roofMoss(K, a, bb, H, 14, 0.06, 'x', env.age || 0, numberOf(b.id + 'moss'), env.snow || 0)) env.wore = (env.wore || []).concat('roof moss');      // (8.4)
    if (k >= 1) { windowBox(K, bb, -0.14, 0.02, 4.7, env, b.x + b.y); doorLamp(K, a + 0.012, 0.15, 6.6, env); }
  },
  store(K, k, b, env) {
    const [a, bb] = DIMS.store, H = 16, h = H * walls(k);
    K.box(a, bb, h, '#d2ab58', 0, roofing(k) <= 0);
    if (h > 11) {
      K.onRight(a, -0.2, 0.2, 5, 11.5, '#5a4326');                                                                // the counter
      K.onRight(a, -0.2, 0.2, 4, 5.4, '#a8793a');
      K.onLeft(bb, -0.08, 0.1, 0, 11, doorOf(env, false, '#6b4a2b', '#6b4a2b'));                                  // and the door
    }
    if (roofing(k) > 0) {
      K.box(a + 0.03, bb + 0.03, 3 * roofing(k), '#a8793a', H);
      if (k >= 1 && env.snow > 0.15) { const A = a + 0.03, B = bb + 0.03; K.quad([K.P(-A, -B, H + 3), K.P(A, -B, H + 3), K.P(A, B, H + 3), K.P(-A, B, H + 3)], `rgba(243,246,250,${Math.min(0.94, env.snow * 1.1)})`); }
      K.awning('l', a, bb, H, 0.13, 5, '#c94f43', '#f6ead0');
      K.awning('r', a, bb, H, 0.13, 5, '#c94f43', '#f6ead0');
    }
    if (k >= 1) {
      const n = Math.min(4, Math.ceil(Object.values(b.goods || {}).reduce((s, v) => s + v, 0) / 30));
      const at = [[-0.31, 0], [-0.19, 0], [-0.25, 6], [a + 0.1, 0]];      // crates by the door: the fuller the store, the more
      for (let i = 0; i < n; i++) at[i][0] > a ? crate(K, at[i][0], 0.31, 0) : crate(K, at[i][0], bb + 0.09, at[i][1]);
      doorLamp(K, 0.17, bb + 0.012, 7, env);
    }
  },
  workshop(K, k, b, env) {
    const [a, bb] = DIMS.workshop, H = 18, h = H * walls(k);
    K.box(a, bb, h, '#8f8a81', 0, roofing(k) <= 0);
    if (h > 13) {
      K.onRight(a, -0.13, 0.13, 0, 12.5, env.lit && k >= 1 ? '#ff9a4a' : doorOf(env, false, '#3d3832', '#3d3832'));      // the wide door: a fire glows inside while someone works there at night
      K.onLeft(bb, -0.16, -0.02, 7, 12.5, '#4a4640', '#6f6a63');
    }
    if (k >= 0.7 && k < 1) K.rafters(a, bb, H, 10, '#6b5a45');
    if (roofing(k) > 0) K.gable(a, bb, H, 10, '#5d6570', 0.05, roofing(k), k >= 1 ? env.snow * 0.8 : 0);        // (a forge keeps its roof a little warmer)
    if (k >= 1) {
      K.box(0.055, 0.055, 13, '#77726a', H + 4);                                                                  // the chimney stands on the roof's slope
      const [cx, cy] = K.P(0, 0, H + 19), g = K.g, t = env.t;
      for (let i = 0; i < 3; i++) { const f = ((t / 1400) + i / 3) % 1; oval(g, cx + Math.sin(t / 700 + i) * 2 + f * 5, cy - f * 16, 2.5 + f * 3, 2 + f * 2.5, `rgba(236,236,232,${0.5 * (1 - f)})`); }
      doorLamp(K, a + 0.012, 0.19, 7.4, env);
    }
  },
  weaver(K, k, b, env) {
    const [a, bb] = DIMS.weaver, H = 15, h = H * walls(k);
    K.box(a, bb, h, '#c8ad7d', 0, roofing(k) <= 0);                                                               // wattle and clay
    if (h > 11) {
      K.onRight(a, -0.08, 0.08, 0, 10.5, doorOf(env, env.lit && k >= 1, '#5a3b24', '#3d2a1c'));
      K.onLeft(bb, -0.17, -0.01, 6, 11, env.lit && k >= 1 ? '#ffd76a' : env.night ? '#2f2a33' : '#6f4a2c', trimOf(env, '#8a6238'));
    }
    if (k >= 0.7 && k < 1) K.rafters(a, bb, H, 14, '#8a6a45');
    if (roofing(k) > 0) K.gable(a, bb, H, 14, '#cbb061', 0.09, roofing(k), k >= 1 ? env.snow : 0);                // thatched with reeds
    if (k >= 1) {                                                                                                 // cloth on a line beside the hut, each piece dyed another colour
      const g = K.g, v = bb + 0.13, [x0, y0] = K.P(-a - 0.05, v, 13), [x1, y1] = K.P(a + 0.03, v, 13);
      K.pole(-a - 0.05, v, 13, '#7a5a3a', 1.8); K.pole(a + 0.03, v, 13, '#7a5a3a', 1.8);
      line(g, [x0, y0, x1, y1], '#efe6cf', 1);
      const cols = ['#d9534f', '#4f8fd9', '#e3b23c', '#6ab36a'], sway = Math.sin(env.t / 640) * 0.9;
      for (let i = 0; i < 4; i++) {
        const f = (i + 0.5) / 4, cx = x0 + (x1 - x0) * f, cy = y0 + (y1 - y0) * f, dy = (y1 - y0) / 8;
        poly(g, [cx - 3.4, cy - dy, cx + 3.4, cy + dy, cx + 3.4 + sway, cy + dy + 8, cx - 3.4 + sway, cy - dy + 8], cols[i]);
      }
      doorLamp(K, a + 0.012, 0.14, 6.4, env);
    }
  },
  kiln(K, k, b, env) {
    const g = K.g, [x, y] = K.P(0, 0), up = clamp((k - 0.15) / 0.75), t = env.t;
    K.box(0.27, 0.27, 5 * clamp(k / 0.15), '#9c8776');                                                            // a footing of stone
    if (up > 0) {                                                                                                 // and on it the dome, course by course of brick
      const rings = 7, top = Math.ceil(rings * up);
      for (let i = 0; i < top; i++) {
        const f = i / rings, r = Math.sqrt(Math.max(0.05, 1 - f * f * 0.92));
        oval(g, x, y - 6 - f * 19, 15.5 * r, 7.6 * r, i % 2 ? '#b8694b' : '#a55b40');
      }
      if (top < rings) oval(g, x, y - 6 - (top - 1) / rings * 19, 15.5 * 0.5, 7.6 * 0.5, '#3a2a22');             // still open on top
      oval(g, x + 8.5, y - 5.5, 3.6, 5, '#2e221d');                                                               // the fire mouth
    }
    if (k >= 1) {
      oval(g, x + 8.5, y - 4.6, 2.4, 3.2, `rgba(255,${150 + Math.round(40 * Math.sin(t / 170))},70,.95)`);
      if (env.night) oval(g, x + 9, y - 2, 20, 9, 'rgba(255,170,80,.2)');
      for (let i = 0; i < 3; i++) { const f = ((t / 1500) + i / 3) % 1; oval(g, x + Math.sin(t / 800 + i) * 2 + f * 4, y - 27 - f * 16, 2.4 + f * 3, 2 + f * 2.4, `rgba(226,226,222,${0.45 * (1 - f)})`); }
      for (const [u, v, z] of [[-0.4, 0.2, 0], [-0.31, 0.2, 0], [-0.355, 0.2, 3]]) { const [px, py] = K.P(u, v, z); kit(g, px, py).box(0.045, 0.03, 3, '#b8694b'); }      // bricks, stacked to cool
      if (env.snow > 0.15) oval(g, x - 2, y - 24.5, 5, 2, `rgba(243,246,250,${Math.min(0.5, env.snow * 0.5)})`);                                                      // (hardly any snow stays on a kiln)
    }
  },
  smithy(K, k, b, env) {
    const [a, bb] = DIMS.smithy, H = 17, h = H * walls(k), t = env.t;
    K.box(a, bb, h, '#7f7972', 0, roofing(k) <= 0);                                                               // walls of stone
    if (h > 13) {
      K.onRight(a, -0.21, 0.21, 0, 13, '#2c2825');                                                                // open to the front: the forge inside
      if (k >= 1) { K.onRight(a, -0.1, 0.06, 1.5, 6.5, `rgb(255,${140 + Math.round(35 * Math.sin(t / 150))},64)`); K.onRight(a, -0.07, 0.03, 2.2, 4.6, '#ffe08a'); }
      K.onLeft(bb, -0.15, -0.01, 7, 12.5, '#3f3b36', '#5d5851');
    }
    if (k >= 0.7 && k < 1) K.rafters(a, bb, H, 10, '#5a5045');
    if (roofing(k) > 0) K.gable(a, bb, H, 10, '#444b57', 0.05, roofing(k), k >= 1 ? env.snow * 0.5 : 0);
    if (k >= 1) {
      const g = K.g, [cx0, cy0] = K.P(-0.14, -0.06, H + 5), C = kit(g, cx0, cy0);
      C.box(0.07, 0.07, 15, '#6a645d');                                                                           // a big chimney
      const [cx, cy] = K.P(-0.14, -0.06, H + 22);
      for (let i = 0; i < 4; i++) { const f = ((t / 1200) + i / 4) % 1; oval(g, cx + Math.sin(t / 600 + i) * 2.5 + f * 6, cy - f * 19, 2.8 + f * 3.4, 2.2 + f * 2.8, `rgba(120,118,116,${0.55 * (1 - f)})`); }
      for (let i = 0; i < 2; i++) { const f = ((t / 500) + i / 2) % 1; oval(g, cx + Math.sin(t / 210 + i * 3) * 3, cy - f * 12, 0.9, 0.9, `rgba(255,190,90,${1 - f})`); }      // sparks
      const [ax, ay] = K.P(a + 0.17, 0.02), A = kit(g, ax, ay);                                                   // the anvil before the door
      A.box(0.035, 0.03, 4, '#5d4a35'); A.box(0.06, 0.035, 2.6, '#3d3d42', 4);
      if (env.night) { const [gx, gy] = K.P(a + 0.05, 0, 3); oval(g, gx, gy, 22, 10, 'rgba(255,150,70,.2)'); }
    }
  },
  well(K, k, b, env) {
    const g = K.g, [x, y] = K.P(0, 0), r = 0.17, h = 8 * clamp(k / 0.6), rx = r * TW / 2 * 1.25, ry = r * TH / 2 * 1.25;
    g.fillStyle = '#8d8a82'; g.beginPath(); g.ellipse(x, y, rx, ry, 0, 0, Math.PI); g.lineTo(x - rx, y - h); g.ellipse(x, y - h, rx, ry, 0, Math.PI, 0, true); g.closePath(); g.fill();
    oval(g, x, y - h, rx, ry, '#b9b5ab'); oval(g, x, y - h, rx * 0.72, ry * 0.72, k >= 1 ? '#3f7fb5' : '#5a554d');
    if (k > 0.6) {
      const ph = 20 * clamp((k - 0.6) / 0.25);
      line(g, [x - rx, y - h, x - rx, y - h - ph], '#6b4a2b', 2.4); line(g, [x + rx, y - h, x + rx, y - h - ph], '#6b4a2b', 2.4);
      if (k >= 0.9) {
        poly(g, [x - rx - 4, y - h - 19, x, y - h - 28, x + rx + 4, y - h - 19], '#a4503c');
        if (env.snow > 0.15) poly(g, [x - rx - 4, y - h - 19, x, y - h - 28, x + rx + 4, y - h - 19, x + rx, y - h - 20.5, x, y - h - 24.5, x - rx, y - h - 20.5], `rgba(243,246,250,${Math.min(0.94, env.snow * 1.1)})`);
        line(g, [x - rx, y - h - 16, x + rx, y - h - 16], '#6b4a2b', 2);
        line(g, [x, y - h - 16, x, y - h - 7], '#d8cdb0', 1); g.fillStyle = '#7a5a3a'; g.fillRect(x - 2.5, y - h - 8, 5, 4.5);
      }
    }
  },
  meeting_place(K, k, b, env) {
    const g = K.g, n = Math.round(8 * clamp(k / 0.6)), [x, y] = K.P(0, 0);
    for (let i = 0; i < n; i++) { const an = i * Math.PI / 4 + 0.4, u = 0.36 * Math.cos(an), v = 0.36 * Math.sin(an); const [px, py] = K.P(u, v); oval(g, px, py + 1, 5, 2.4, 'rgba(0,0,0,.14)'); oval(g, px, py - 1.5, 4.6, 3.3, '#cfc8b6'); oval(g, px - 1, py - 2.4, 2.4, 1.5, '#e6e0cf'); if (env.snow > 0.15) oval(g, px, py - 3.2, 4, 1.6, `rgba(243,246,250,${Math.min(0.94, env.snow * 1.1)})`); }
    if (k > 0.6) { log(K, -0.1, 0.12); log(K, 0.1, -0.02); }
    if (k >= 1 && env.laws && FLAGS[env.laws.flag]) flagAt(K, -0.4, -0.4, 38, FLAGS[env.laws.flag], env.t, b.x);       // the town's flag, behind the fire
    if (k >= 1) fire(g, x, y, env.t, env.gathered ? 1.5 : 1, env.night || env.gathered);
  },
  healer(K, k, b, env) {       // the healer's hut: a low round-cornered hut of timber under a green thatch, bunches of herbs drying under the eaves, a pot over a small fire by the door, and a bed of herbs
    const g = K.g, [a, bb] = DIMS.healer, H = 15, h = H * walls(k);
    K.box(a, bb, h, '#a8875a', 0, roofing(k) <= 0);
    if (h > 10) {
      K.onRight(a, -0.08, 0.08, 0, 10, doorOf(env, env.lit && k >= 1, '#4f3a28', '#3a2a1c'));
      K.onLeft(bb, -0.16, -0.02, 6, 11, env.lit && k >= 1 ? '#ffd76a' : env.night ? '#2f2a33' : '#5f4a2c', '#7a5a38');
    }
    if (k >= 0.7 && k < 1) K.rafters(a, bb, H, 12, '#8a6a45');
    if (roofing(k) > 0) K.gable(a, bb, H, 12, '#6f8a4a', 0.07, roofing(k), k >= 1 ? env.snow : 0);
    if (k >= 1) {
      for (const [u, c] of [[-0.18, '#5e8f3e'], [-0.05, '#8a6aa8'], [0.08, '#6f9a3c']]) {      // bunches hung to dry, along the eaves
        const [x, y] = K.P(u, bb + 0.03, H - 1.5);
        line(g, [x, y, x, y + 3], '#6b4a2b', 0.8); oval(g, x, y + 5, 2, 3, c); oval(g, x - 1, y + 7, 1.2, 1.5, c);
      }
      const P = sub(K, a + 0.16, -0.12), [px, py] = P.P(0, 0);       // the pot over its fire, by the door
      line(g, [px - 5, py, px - 3, py - 9], '#5a4a3a', 1.2); line(g, [px + 5, py, px + 3, py - 9], '#5a4a3a', 1.2); line(g, [px - 3.5, py - 8.5, px + 3.5, py - 8.5], '#5a4a3a', 1.2);
      if (!env.frozen) fire(g, px, py + 1, env.t, 0.45);
      oval(g, px, py - 4.5, 4, 3.2, '#3d3a36'); oval(g, px, py - 6.8, 3.4, 1.2, '#7aa86a');
      for (let i = 0; i < 2; i++) { const f = ((env.t / 1500) + i / 2) % 1; oval(g, px + Math.sin(env.t / 400 + i) * 2, py - 9 - f * 12, 1.8 * (1 - f) + 0.6, 1.4 * (1 - f) + 0.5, `rgba(235,240,235,${0.55 * (1 - f)})`); }
      const G = sub(K, -a - 0.12, bb - 0.02);                     // the bed of herbs
      for (const [u, v] of [[-0.06, -0.04], [0.04, -0.06], [-0.02, 0.05], [0.07, 0.04]]) { const [x, y] = G.P(u, v); for (const s of [-1, 0, 1]) line(g, [x, y, x + s * 2, y - 5], '#4f9a4a', 1.1); oval(g, x, y - 5.6, 1.2, 1.1, '#b58ad8'); }
    }
  },
  shrine(K, k, b, env) {       // for whoever watches over the town: a small house of stone on a plinth, open towards the town, and a bowl before it in which a flame burns
    const g = K.g, a = 0.16, bb = 0.135, h = 16 * clamp((k - 0.2) / 0.5);
    K.box(0.24, 0.22, 5 * clamp(k / 0.2), '#a5a299');
    if (k > 0.2) K.box(a, bb, h, '#c9c5ba', 5, k < 0.75);
    if (h > 11) {                // the niche in the wall that faces the town: dark by day, a light in it by night
      K.onRight(a + 0.002, -0.065, 0.065, 8, 18, env.night && k >= 1 ? '#3a2f22' : '#4f4a44');
      if (k >= 1) { const [nx, ny] = K.P(a + 0.004, 0, 10.6); oval(g, nx, ny, 1.8, 2.6, env.night ? '#ffd76a' : '#e9dfbf'); if (env.night) oval(g, nx, ny, 6, 6.5, 'rgba(255,205,110,.25)'); }
    }
    if (k >= 0.75) K.gable(a, bb, 21, 8.5 * clamp((k - 0.75) / 0.2), '#8f8c84', 0.05, 1, env.snow || 0);
    if (k >= 1) {                // the bowl before it, on a stone of its own
      const [bx, by] = K.P(0.38, 0.02), B = kit(g, bx, by);
      B.box(0.05, 0.05, 6, '#b3b0a6');
      const [fx, fy] = B.P(0, 0, 6.6), f = 3.8 + Math.sin(env.t / 120 + b.x) * 0.9;
      oval(g, fx, fy, 4.8, 2.2, '#6f6a62'); oval(g, fx, fy - 0.3, 3.5, 1.4, '#3d3a36');
      poly(g, [fx - 2.2, fy - 0.4, fx - 0.3, fy - f - 3.2, fx + 0.9, fy - f * 0.6, fx + 2.2, fy - 0.4], '#f08a2c'); poly(g, [fx - 1.1, fy - 0.4, fx, fy - f, fx + 1.1, fy - 0.4], '#ffd76a');
      if (env.night) oval(g, fx, fy - 2, 18, 9.5, 'rgba(255,190,90,.2)');
    }
  },
  /* The great works (7.1). Each is built in three stages: its first storey, its walls, and what makes it what it is.
     `grown()` says how far one is, from 0 to 3. */
  lighthouse(K, k, b, env) {     // a plinth and the first ring of the tower; then the tower, white with red bands; then the gallery and the light, which goes round at night
    const g = K.g, G = grown(k, b), P = K.P;
    K.box(0.25, 0.25, 6 * clamp(G / 0.4), '#9b978d');
    const top = 6 + 14 * clamp((G - 0.4) / 0.6) + 26 * clamp(G - 1);                    // how high the tower stands: 20 after its first stage, 46 after its second
    for (const [z0, z1, w, c] of [[6, 16, 0.19, '#f1ece0'], [16, 22, 0.18, '#c8473c'], [22, 32, 0.17, '#f1ece0'], [32, 38, 0.16, '#c8473c'], [38, 46, 0.15, '#f1ece0']])
      if (top > z0) K.box(w, w, Math.min(z1, top) - z0, c, z0);
    if (G >= 0.9) K.onRight(0.192, -0.05, 0.05, 6, 14.5, env.night ? '#2f2a26' : '#5a3b24');
    if (top > 31) K.onLeft(0.172, -0.035, 0.035, 25, 30, env.night && G >= 3 ? '#ffd76a' : '#5d6f7c');
    if (G > 2) {
      const f = clamp(G - 2), room = 8 * clamp((f - 0.3) / 0.4), lit = env.night && G >= 3;
      K.box(0.21, 0.21, 2, '#5d5952', 46);                                               // the gallery
      if (room > 0) {
        K.box(0.11, 0.11, room, lit ? '#ffe38a' : '#9fc3d6', 48);                        // the room of the light
        for (const [u, v] of [[-0.11, 0.11], [0.11, 0.11], [0.11, -0.11]]) line(g, [...P(u, v, 48), ...P(u, v, 48 + room)], '#4a443c', 1.2);
      }
      if (f > 0.8) { K.quad([P(-0.13, 0.13, 56), P(0.13, 0.13, 56), P(0, 0, 63)], '#a23a31'); K.quad([P(0.13, 0.13, 56), P(0.13, -0.13, 56), P(0, 0, 63)], '#c8473c');
        if (env.snow > 0.15 && G >= 3) K.quad([P(-0.07, 0.07, 59.5), P(0.07, 0.07, 59.5), P(0, 0, 63.5)], `rgba(243,246,250,${Math.min(0.94, env.snow * 1.1)})`); }
      if (lit) {                                                                         // the light: two beams that go round
        const [lx, ly] = P(0, 0, 52), turn = env.t / 1700;
        for (const off of [0, Math.PI]) {
          const dx = Math.cos(turn + off), dy = Math.sin(turn + off) * 0.5, len = 150, wide = 15, grad = g.createLinearGradient(lx, ly, lx + dx * len, ly + dy * len);
          grad.addColorStop(0, 'rgba(255,236,170,.5)'); grad.addColorStop(1, 'rgba(255,236,170,0)');
          g.fillStyle = grad; g.beginPath(); g.moveTo(lx, ly); g.lineTo(lx + dx * len - dy * wide, ly + dy * len + dx * wide * 0.5); g.lineTo(lx + dx * len + dy * wide, ly + dy * len - dx * wide * 0.5); g.closePath(); g.fill();
        }
        oval(g, lx, ly, 9, 9, 'rgba(255,240,190,.5)');
      }
    }
  },
  mill(K, k, b, env) {           // the ground floor of stone, with the oven; then a storey of timber and the roof; then the sails, which turn, a chimney, and bread on a board by the door
    const g = K.g, G = grown(k, b), P = K.P, a = 0.3, bb = 0.27, H1 = 13, H2 = 25, lit = env.lit && G >= 3;
    const h1 = H1 * clamp(G / 0.8), h2 = (H2 - H1) * clamp((G - 1) / 0.6), roof = clamp((G - 1.6) / 0.4);
    K.box(a, bb, h1, '#aaa59a', 0, G < 1);
    if (h1 > 9) {
      K.onRight(a, -0.07, 0.07, 0, 10, doorOf(env, lit, '#5a3b24', '#3d2a1c'));
      K.onLeft(bb, -0.2, -0.06, 4.5, 9.5, G >= 3 ? (env.night ? '#ff9a4a' : '#c96a3a') : '#3d3832', '#6f6a63');       // the mouth of the oven
    }
    if (G > 1) K.box(a, bb, h2, '#c49a62', H1, roof <= 0);
    if (h2 > 8) K.onLeft(bb, 0.02, 0.14, H1 + 3.5, H1 + 9, lit ? '#ffd76a' : env.night ? '#2c3440' : '#5d6f7c', trimOf(env, '#8a6238'));
    if (G > 1.5 && roof <= 0) K.rafters(a, bb, H2, 12, '#8a6a45');
    if (roof > 0) K.gable(a, bb, H2, 12, '#8a5a3c', 0.05, roof, G >= 3 ? env.snow : 0);
    if (G >= 3) {                                                                        // the bakery's chimney, with its smoke
      const [qx, qy] = P(-0.13, -0.02, 0), C = kit(g, qx, qy);
      C.box(0.045, 0.045, 11, '#8f8a81', H2 + 5);
      const [cx, cy] = C.P(0, 0, H2 + 18);
      for (let i = 0; i < 3; i++) { const f = ((env.t / 1500) + i / 3) % 1; oval(g, cx + Math.sin(env.t / 800 + i) * 2 + f * 6, cy - f * 17, 2.4 + f * 3, 1.9 + f * 2.5, `rgba(236,236,232,${0.5 * (1 - f)})`); }
    }
    if (G > 2) {
      const f = clamp(G - 2), [hx, hy] = P(a + 0.04, 0, H2 + 3), turn = G >= 3 ? env.t / 1300 : 0.6, R = 25 * clamp(f / 0.6);
      line(g, [...P(a, 0, H2 + 3), hx, hy], '#5d4a35', 3);                               // the shaft out of the gable
      for (let i = 0; i < 4; i++) {                                                      // four sails, seen from the side: narrow across, long up and down
        const an = turn + i * Math.PI / 2, ex = hx + Math.cos(an) * R * 0.42, ey = hy + Math.sin(an) * R;
        line(g, [hx, hy, ex, ey], '#6b4a2b', 1.8);
        if (f > 0.5) {
          const nx = -Math.sin(an) * 4.4 * 0.42, ny = Math.cos(an) * 4.4, ix = hx + (ex - hx) * 0.3, iy = hy + (ey - hy) * 0.3;
          poly(g, [ix, iy, ex, ey, ex + nx, ey + ny, ix + nx, iy + ny], env.night ? 'rgba(170,166,150,.92)' : 'rgba(246,238,214,.94)', '#6b4a2b', 0.7);
        }
      }
      oval(g, hx, hy, 2.2, 2.2, '#4a3c2e');
    }
    if (G >= 3) {                                                                        // what came out of the oven, on a board by the door
      const [bx, by] = P(a + 0.11, 0.17);
      line(g, [bx - 6, by - 4, bx + 6, by - 2], '#8a6238', 2.4);
      for (const dx of [-3.5, 0, 3.5]) oval(g, bx + dx, by - 5 + dx * 0.16, 2.1, 1.5, '#d9a45a');
    }
  },
  school(K, k, b, env) {         // its floor and low walls; then the walls, a row of windows and the roof; then the bell in its little tower, and a board by the door
    const g = K.g, G = grown(k, b), P = K.P, a = 0.36, bb = 0.28, H = 17, lit = env.lit && G >= 3;
    const h = 6 * clamp(G / 0.8) + (H - 6) * clamp((G - 1) / 0.6), roof = clamp((G - 1.6) / 0.4);
    K.box(a, bb, h, '#d8c7a0', 0, roof <= 0);
    if (h > 12) {
      K.onRight(a, -0.06, 0.06, 0, 11, doorOf(env, lit, '#5d3f6e', '#3b2a45'));
      for (const u of [-0.27, -0.09, 0.09]) K.onLeft(bb, u, u + 0.12, 6, 12, lit ? '#ffd76a' : env.night ? '#2c3440' : '#5d6f7c', trimOf(env, '#f6ead0'));
    }
    if (G > 1.5 && roof <= 0) K.rafters(a, bb, H, 11, '#8a6a45');
    if (roof > 0) K.gable(a, bb, H, 11, '#5f7f8f', 0.05, roof, G >= 3 ? env.snow : 0);
    if (G > 2) {                                                                         // the bell tower, on the ridge
      const f = clamp(G - 2), [qx, qy] = P(0.18, 0, 0), C = kit(g, qx, qy), th = 10 * clamp(f / 0.6);
      for (const [u, v] of [[-0.05, 0.05], [0.05, 0.05], [0.05, -0.05], [-0.05, -0.05]]) line(g, [...C.P(u, v, H + 9), ...C.P(u, v, H + 9 + th)], '#8a6a45', 1.6);
      if (f > 0.6) {
        C.quad([C.P(-0.075, 0.075, H + 19), C.P(0.075, 0.075, H + 19), C.P(0, 0, H + 25)], '#4f6b79'); C.quad([C.P(0.075, 0.075, H + 19), C.P(0.075, -0.075, H + 19), C.P(0, 0, H + 25)], '#5f7f8f');
        const [bx, by] = C.P(0, 0, H + 13), sw = G >= 3 ? Math.sin(env.t / 900) * 1.2 : 0;
        poly(g, [bx - 2.6 + sw, by + 2.6, bx - 1.6 + sw * 0.5, by - 2.4, bx + 1.6 + sw * 0.5, by - 2.4, bx + 2.6 + sw, by + 2.6], '#d9b84a', '#8a6a2a', 0.7);
      }
    }
    if (G >= 3) {                                                                        // the board by the door, with what was written on it today
      const [bx, by] = P(a + 0.1, 0.19);
      line(g, [bx - 4, by, bx - 3, by - 9], '#6b4a2b', 1.3); line(g, [bx + 4, by + 1.5, bx + 3, by - 7.5], '#6b4a2b', 1.3);
      poly(g, [bx - 5, by - 9.5, bx + 5, by - 8, bx + 5, by - 3, bx - 5, by - 4.5], '#3a4a42', '#6b4a2b', 0.8);
      line(g, [bx - 3, by - 7.6, bx + 2, by - 6.9], 'rgba(255,255,255,.8)', 0.7); line(g, [bx - 3, by - 6, bx + 3, by - 5.1], 'rgba(255,255,255,.8)', 0.7);
    }
  },
  bathhouse(K, k, b, env) {      // out at the hot spring: a basin of stone; then pillars round it; then the roof, with steam drifting out from under it
    const g = K.g, G = grown(k, b), P = K.P, a = 0.36, bb = 0.3, ph = 13 * clamp((G - 1) / 0.8), roof = clamp((G - 2) / 0.7);
    const pillar = (u, v) => { const [qx, qy] = P(u, v, 4); kit(g, qx, qy).box(0.03, 0.03, ph, '#dcd7ca'); };
    K.box(a, bb, 4 * clamp(G / 0.5), '#b5b1a6');
    if (G > 0.5) {
      K.quad([P(-a + 0.06, -bb + 0.06, 4.2), P(a - 0.06, -bb + 0.06, 4.2), P(a - 0.06, bb - 0.06, 4.2), P(-a + 0.06, bb - 0.06, 4.2)], G >= 1 ? (env.night ? '#3f8894' : '#57b3c0') : '#6f6a62');
      if (G >= 1) { const [wx, wy] = P(-0.06, 0.02, 4.4); oval(g, wx, wy, 7, 2.2, 'rgba(255,255,255,.3)'); }
    }
    if (ph > 0) for (const [u, v] of [[-a + 0.03, -bb + 0.03], [a - 0.03, -bb + 0.03], [0, -bb + 0.03]]) pillar(u, v);       // the pillars at the back first
    if (G >= 3) for (let i = 0; i < 4; i++) {                                              // steam, under the roof and out
      const f = ((env.t / 2600) + i / 4) % 1, [sx, sy] = P(-0.16 + i * 0.11, 0.02, 6 + f * 20);
      oval(g, sx + Math.sin(env.t / 900 + i * 1.7) * 3, sy, 4 + f * 5, 3 + f * 3, `rgba(244,246,246,${0.42 * (1 - f)})`);
    }
    if (ph > 0) for (const [u, v] of [[-a + 0.03, bb - 0.03], [a - 0.03, bb - 0.03], [0, bb - 0.03]]) pillar(u, v);
    if (roof > 0) K.gable(a, bb, 17, 7, '#8f6f5a', 0.05, roof, G >= 3 ? env.snow * 0.5 : 0);                               // (a roof over warm water keeps little snow)
    if (G >= 3 && env.night) { const [lx, ly] = P(a - 0.03, bb - 0.03, 12); oval(g, lx, ly, 2, 2.6, '#ffd76a'); oval(g, lx, ly + 3, 13, 7, 'rgba(255,205,110,.2)'); }
  },
  monument(K, k, b, env) {
    K.box(0.2, 0.2, 6 * clamp(k / 0.25), '#a5a299');
    if (k > 0.25) K.box(0.09, 0.09, 32 * clamp((k - 0.25) / 0.65), '#c5c2b8', 6);
    if (k >= 0.9) { const P = K.P; K.quad([P(-0.09, 0.09, 38), P(0.09, 0.09, 38), P(0, 0, 46)], '#aaa79e'); K.quad([P(0.09, 0.09, 38), P(0.09, -0.09, 38), P(0, 0, 46)], '#d6d3c9');
      if (env.snow > 0.15) { const a = Math.min(0.94, env.snow * 1.1); K.quad([P(-0.05, 0.05, 42), P(0.05, 0.05, 42), P(0, 0, 46.5)], `rgba(243,246,250,${a})`); K.quad([P(0.05, 0.05, 42), P(0.05, -0.05, 42), P(0, 0, 46.5)], `rgba(250,252,255,${a})`); } }
  },
};

/* Somebody's own work (lives of their own, 8.1): an orchard, a garden, a lookout, a bench, a hut in the woods, a cairn,
   a tavern. Each grows with how far it is built (k); an orchard bears where it has fruit (b.goods.food), and is bare in
   winter; a garden flowers from spring to autumn; the tavern's windows are lit at night. */
const SEASON = env => (env.L && env.L.season) || 'summer';
Object.assign(MODELS, {
  orchard(K, k, b, env) {
    const g = K.g, season = SEASON(env), bare = season === 'winter', fruit = ((b.goods || {}).food || 0) > 0 && !bare;
    const leaves = season === 'autumn' ? ['#b08a2c', '#c99a35'] : season === 'spring' ? ['#5aa457', '#7cc46a'] : ['#3f8a45', '#56a652'];
    for (const [u, v, i] of [[-0.24, -0.22, 0], [0.12, -0.24, 1], [-0.22, 0.14, 2], [0.16, 0.16, 3]]) {
      const grow = clamp((k - i * 0.12) / 0.5), [x, y] = K.P(u, v), h = 8 + 12 * grow;
      if (grow <= 0) { line(g, [x, y, x, y - 4], '#7a5a3a', 1.4); continue; }      // a stake where a tree will go
      oval(g, x, y + 1, 7 * grow + 2, 3, 'rgba(0,0,0,.14)');
      line(g, [x, y, x, y - h], '#6b4a2b', 2.2);
      if (bare) { for (const s of [-1, 1]) line(g, [x, y - h + 3, x + s * 5 * grow, y - h - 3 * grow], '#6b4a2b', 1.4); if (env.snow > 0.2) oval(g, x, y - h - 1, 4 * grow, 1.6, 'rgba(243,246,250,.9)'); continue; }
      oval(g, x, y - h - 2, 8 * grow, 6 * grow, leaves[0]); oval(g, x - 1.5, y - h - 5, 5.5 * grow, 4.2 * grow, leaves[1]);
      if (season === 'spring' && grow >= 1) for (const [dx, dy] of [[-4, -4], [3, -7], [0, -2]]) oval(g, x + dx, y - h + dy, 1.4, 1.2, '#f6c4d4');      // in blossom
      if (fruit && grow >= 1) for (const [dx, dy] of [[-4, -1], [3, -4], [-1, -6], [5, 0]]) oval(g, x + dx, y - h + dy, 1.7, 1.7, season === 'autumn' ? '#d9822b' : '#c22f4b');
    }
  },
  garden(K, k, b, env) {
    const g = K.g, P = K.P, season = SEASON(env), green = season !== 'winter';
    const fence = (u0, v0, u1, v1) => { line(g, [...P(u0, v0, 3.5), ...P(u1, v1, 3.5)], '#8a6a45', 1.2); for (let i = 0; i <= 4; i++) { const f = i / 4; K.pole(u0 + (u1 - u0) * f, v0 + (v1 - v0) * f, 5, '#7a5a3a', 1.4); } };
    const beds = [[-0.3, -0.26, -0.04, 0.26], [0.04, -0.26, 0.3, -0.02], [0.04, 0.04, 0.3, 0.26]];
    beds.forEach(([u0, v0, u1, v1], i) => {
      if (k < i * 0.25) return;
      K.quad([P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], '#6d5438');
      if (!green || k < 0.7) return;
      const cols = [['#e85a7a', '#f2c94c'], ['#9b6fd4', '#f6f2e8'], ['#4f9a4a', '#e8833a']][i];
      for (let j = 0; j < 6; j++) { const [x, y] = P(u0 + (u1 - u0) * ((j % 3) + 0.5) / 3, v0 + (v1 - v0) * ((j >> 1) % 2 ? 0.7 : 0.3)); line(g, [x, y, x, y - 3.5], '#3b7d3c', 1); oval(g, x, y - 4, 1.8, 1.6, cols[j % 2]); }
    });
    if (k >= 0.5) { fence(-0.38, 0.34, 0.38, 0.34); fence(0.38, -0.34, 0.38, 0.34); }
    if (env.snow > 0.2) K.quad([P(-0.32, -0.28), P(0.32, -0.28), P(0.32, 0.28), P(-0.32, 0.28)], `rgba(243,246,250,${Math.min(0.85, env.snow)})`);
  },
  lookout(K, k, b, env) {
    const g = K.g, P = K.P, H = 44 * clamp(k / 0.8), a = 0.13;
    for (const [u, v] of [[-a, -a], [a, -a], [-a, a], [a, a]]) line(g, [...P(u * 1.25, v * 1.25, 0), ...P(u, v, H)], '#7a5636', 2.2);
    for (let z = 10; z < H - 4; z += 10) { line(g, [...P(-a * 1.2, a * 1.2, z), ...P(a * 1.2, a * 1.2, z + 5)], '#8a6240', 1); line(g, [...P(a * 1.2, -a * 1.2, z), ...P(a * 1.2, a * 1.2, z + 5)], '#8a6240', 1); }
    for (let z = 3; z < H - 2; z += 4) line(g, [...P(a * 1.4, a * 0.4, z), ...P(a * 1.4, -a * 0.4, z)], '#a07a4a', 1);      // the ladder
    if (k >= 0.8) {
      K.box(0.2, 0.2, 3, '#8f6238', H);                                                   // the platform, with a rail
      for (const [u0, v0, u1, v1] of [[-0.2, 0.2, 0.2, 0.2], [0.2, -0.2, 0.2, 0.2]]) line(g, [...P(u0, v0, H + 9), ...P(u1, v1, H + 9)], '#6b4a2b', 1.4);
      if (k >= 0.95) K.gable(0.17, 0.17, H + 13, 8, (env.world && env.world.roofs && env.world.roofs[0]) || '#7d5a3c', 0.05, 1, env.snow);
    }
  },
  bench(K, k, b, env) {
    const g = K.g, P = K.P, wood = '#8f6238', h = 5;
    if (k < 0.3) { line(g, [...P(-0.18, 0, 0), ...P(0.18, 0, 0)], '#7a5a3a', 2); return; }
    for (const u of [-0.17, 0.17]) { K.pole(u, 0.06, h, '#6b4a2b', 1.8); K.pole(u, -0.06, h + 7 * clamp((k - 0.5) / 0.4), '#6b4a2b', 1.8); }
    K.quad([P(-0.21, -0.07, h), P(0.21, -0.07, h), P(0.21, 0.09, h), P(-0.21, 0.09, h)], wood);           // the seat
    if (k >= 0.8) K.quad([P(-0.21, -0.07, h + 3), P(0.21, -0.07, h + 3), P(0.21, -0.07, h + 9), P(-0.21, -0.07, h + 9)], shade(wood, -0.12));      // its back
    if (env.snow > 0.2 && k >= 1) K.quad([P(-0.2, -0.06, h + 0.4), P(0.2, -0.06, h + 0.4), P(0.2, 0.08, h + 0.4), P(-0.2, 0.08, h + 0.4)], `rgba(243,246,250,${Math.min(0.9, env.snow)})`);
  },
  hut(K, k, b, env) {
    const g = K.g, [a, bb] = DIMS.hut, h = 14 * walls(k), log = '#7a5636';
    K.box(a, bb, h, '#8a6240', 0, roofing(k) <= 0);
    for (let z = 2.5; z < h - 0.5; z += 2.6) { line(g, [...K.P(-a, bb, z), ...K.P(a, bb, z)], 'rgba(60,40,20,.45)', 0.7); line(g, [...K.P(a, bb, z), ...K.P(a, -bb, z)], 'rgba(60,40,20,.4)', 0.7); }
    if (h > 9) { K.onRight(a, -0.06, 0.06, 0, 8.5, '#4d3622'); K.onLeft(bb, -0.1, 0.02, 4.5, 8.5, env.night ? '#ffd76a' : '#40505c'); }
    if (roofing(k) > 0) K.gable(a + 0.02, bb + 0.02, 14, 9, '#5f7a46', 0.07, roofing(k), env.snow);       // a roof of turf and moss
    if (k >= 1) { const [cx, cy] = K.P(-0.12, 0.02, 25); for (let i = 0; i < 2; i++) { const f = ((env.t / 2100) + i / 2) % 1; oval(g, cx + f * 4, cy - f * 12, 1.8 + f * 2, 1.4 + f * 1.6, `rgba(232,232,228,${0.35 * (1 - f)})`); } }
  },
  cairn(K, k, b, env) {
    const g = K.g, [x, y] = K.P(0, 0), layers = [[11, 0], [9, 4], [7.5, 8], [6, 12], [4.5, 15.5], [3, 18.5]], n = Math.ceil(layers.length * clamp(k));
    layers.slice(0, n).forEach(([r, z], i) => {
      for (let j = -1; j <= 1; j++) poly(g, [x + j * r * 0.55 - r * 0.4, y - z, x + j * r * 0.55 - r * 0.3, y - z - 4, x + j * r * 0.55 + r * 0.3, y - z - 4.6, x + j * r * 0.55 + r * 0.42, y - z - 0.4], ['#9a968c', '#aaa69c', '#8c887f'][(i + j + 3) % 3]);
    });
    if (k >= 1) { for (const [dx, c] of [[-9, '#f2c94c'], [-6, '#e85a7a'], [8, '#f6f2e8']]) { line(g, [x + dx, y + 2, x + dx, y - 2], '#3b7d3c', 1); oval(g, x + dx, y - 2.6, 1.6, 1.4, c); } }      // flowers laid at its foot
    if (env.snow > 0.2 && n) oval(g, x, y - layers[n - 1][1] - 4, layers[n - 1][0] * 0.5, 1.6, `rgba(243,246,250,${Math.min(0.9, env.snow)})`);
  },
  tavern(K, k, b, env) {
    const g = K.g, [a, bb] = DIMS.tavern, H = 26, h = H * walls(k), wl = env.world && env.world.roofs ? env.world : null;
    const wall = wl ? wl.walls[(b.x * 3 + b.y * 5) % wl.walls.length] : '#c49a62', roof = wl ? shade(wl.roofs[(b.x * 7 + b.y * 13 + 2) % wl.roofs.length], -0.05) : '#8f4a36';
    K.box(a, bb, h, wall, 0, roofing(k) <= 0);
    if (h > 12) {
      for (const u of [-a, a - 0.035]) K.onLeft(bb, u, u + 0.035, 0, h, '#6b4a2b');
      K.onLeft(bb, -a, a, 12.5, 14, '#6b4a2b');
      const lit = env.night ? '#ffd76a' : '#5d6f7c';
      for (const [u0, u1] of [[-0.32, -0.18], [-0.08, 0.06], [0.16, 0.3]]) { K.onLeft(bb, u0, u1, 4.5, 10, lit, '#f4ead2'); if (h > 22) K.onLeft(bb, u0, u1, 16.5, 22, lit, '#f4ead2'); }
      K.onRight(a, -0.09, 0.09, 0, 11, '#5a3d24');                                         // the door, wide
    }
    if (roofing(k) > 0) K.gable(a + 0.02, bb + 0.02, H, 12, roof, 0.06, roofing(k), env.snow);
    if (k >= 1) {                                                                              // its sign: a mug on a board; a lantern by the door; a bench before it
      const [sx, sy] = K.P(a + 0.02, 0.18, 19); line(g, [sx, sy, sx + 9, sy + 4], '#4d3622', 1.4);
      K.quad([[sx + 4, sy + 3], [sx + 11, sy + 6.5], [sx + 11, sy + 13.5], [sx + 4, sy + 10]], '#d9b98a');
      oval(g, sx + 7.5, sy + 9, 1.8, 2.2, '#8a5a2a');
      const [lx, ly] = K.P(a + 0.02, -0.13, 11); oval(g, lx, ly, 1.8, 2.3, env.night ? '#ffd76a' : '#a89a6a'); if (env.night) oval(g, lx, ly + 2, 11, 6, 'rgba(255,205,110,.22)');
    }
  },
});

/* What makes each house its own (8.4), from its own number: which way its ridge runs, how steep its roof is, how
   many windows it has and where, a round window under the gable, a porch over the door, at which end the chimney
   stands, a stovepipe on a timber house. Only in a world of 8.0 on (one with a look of its own); in an older world
   every house is the one house it always was. On the page only: nothing of it is kept with the world. */
const HOUSE_WINDOWS = [[[-0.2, -0.07], [0.06, 0.19]], [[-0.07, 0.06]], [[-0.23, -0.13], [-0.05, 0.05], [0.13, 0.23]], [[-0.21, -0.08], [0.1, 0.2]], [[-0.16, -0.03], [0.09, 0.19]]];
const CLASSIC_HOUSE = {ridge: 'x', rise: 13, wins: HOUSE_WINDOWS[0], porch: false, chimney: -0.13, pipe: false, round: false, classic: true};
export function houseLook(b, env) {
  if (!(env && env.world && env.world.roofs)) return CLASSIC_HOUSE;
  const n = numberOf(b.id);
  return {ridge: n % 3 === 2 ? 'y' : 'x', rise: 11 + (n >>> 2) % 5, wins: HOUSE_WINDOWS[(n >>> 4) % HOUSE_WINDOWS.length], porch: (n >>> 7) % 3 === 0,
          chimney: (n >>> 9) % 2 ? -0.13 : 0.13, pipe: (n >>> 10) % 3 !== 0, round: (n >>> 12) % 3 === 0};
}
/* Moss on a roof that has stood a while (8.4): patches along the lower part of the slope that faces us, more of them
   the older it is; none under snow. `ridge` 'x' or 'y' as the roof is turned. */
function roofMoss(K, a, bb, H, rise, over, ridge, age, n, snow) {
  if (age < 10 || snow > 0.15) return false;
  const A = a + over, B = bb + over, many = Math.min(7, 1 + Math.floor((age - 10) / 5));
  for (let i = 0; i < many; i++) {
    const f = ((n >>> (i * 3)) % 97) / 97, s = 0.62 + (((n >>> (i * 2 + 5)) % 31) / 31) * 0.3, along = -0.85 + 1.7 * ((f + i * 0.37) % 1);
    const [x, y] = ridge === 'y' ? K.P(A * s, B * along, H + rise - (rise + rise * over / a) * s) : K.P(A * along, B * s, H + rise - (rise + rise * over / bb) * s);
    oval(K.g, x, y, 2.6 + (i % 3) * 0.7, 1.3 + (i % 2) * 0.4, i % 2 ? 'rgba(96,128,62,.62)' : 'rgba(78,110,52,.55)');
  }
  return true;
}
/* A house of someone's own, in its three kinds: of timber; of brick with a chimney; of two floors with a garden. Its
   door and shutters are in its builder's colour. `b.up` (being raised by a step): the next kind grows over the old. */
MODELS.house = function (K, k, b, env) {
  const g = K.g, [a, bb] = DIMS.house, lvl = b.level || 1, up = b.done && b.up ? b.up.p : -1, hue = b.hue == null ? 30 : b.hue, t = env.t;
  const one = painted(env), lit = env.lit && k >= 1, glass = lit ? '#ffd76a' : env.night ? '#2c3440' : '#5d6f7c';
  const door = one ? (env.night ? shade(one[0], -0.45) : one[0]) : `hsl(${hue} 48% 38%)`, trim = one ? (env.night ? shade(one[1], -0.4) : one[1]) : `hsl(${hue} 55% 58%)`;      // (a town that has agreed on one colour: that one)
  const wl = env.world && env.world.roofs ? env.world : null, of = (list, i) => list[((i % list.length) + list.length) % list.length];      // (a world of 8.0: its own walls and roofs, each house a little its own)
  const H1 = 15, H3 = 26, timber = wl ? of(wl.walls, b.x * 5 + b.y * 3) : '#c49a62', brick = '#b96f52', hl = houseLook(b, env), rise = hl.rise;
  let H = lvl >= 3 ? H3 : H1, roof = roofing(k), wallC = lvl >= 2 ? brick : timber, floors = lvl >= 3 ? 2 : 1;
  if (up >= 0 && lvl === 2) { H = H1 + (H3 - H1) * clamp(up / 0.7); roof = clamp((up - 0.75) / 0.25); floors = up > 0.45 ? 2 : 1; }      // a second floor goes up: the roof is off until its walls stand
  const h = H * walls(k);
  K.box(a, bb, h, wallC, 0, roof <= 0);
  if (up >= 0 && lvl === 1) K.box(a + 0.003, bb + 0.003, H1 * clamp(up / 0.8), brick);                                            // brick, course by course, in front of the timber
  const bricks = lvl >= 2 ? h : up >= 0 && lvl === 1 ? H1 * clamp(up / 0.8) : 0;
  for (let z = 3.2; z < bricks - 0.5; z += 3.2) { line(g, [...K.P(-a, bb, z), ...K.P(a, bb, z)], 'rgba(255,232,214,.22)', 0.6); line(g, [...K.P(a, bb, z), ...K.P(a, -bb, z)], 'rgba(255,232,214,.26)', 0.6); }
  if (lvl === 1 && h > 6) {            // the timber frame: posts at the corners, a beam under the eaves
    for (const u of [-a, a - 0.035]) K.onLeft(bb, u, u + 0.035, bricks, h, '#7a5636');
    for (const v of [-bb, bb - 0.035]) K.onRight(a, v, v + 0.035, bricks, h, '#8a6240');
    if (bricks < h - 2) { K.onLeft(bb, -a, a, h - 1.7, h, '#7a5636'); K.onRight(a, -bb, bb, h - 1.7, h, '#8a6240'); }
  }
  if (h > 11) {
    K.onRight(a, -0.075, 0.075, 0, 10.5, door); K.onRight(a, 0.035, 0.055, 4.6, 6, '#f0d48a');                                    // the door, in its builder's colour, with a brass knob
    for (const [u0, u1] of hl.wins) {
      K.onLeft(bb, u0, u1, 5.6, 11, glass, '#f4ead2');
      if (lvl >= 2 || one) { K.onLeft(bb, u0 - 0.035, u0, 5.6, 11, trim); K.onLeft(bb, u1, u1 + 0.035, 5.6, 11, trim); }          // shutters
    }
  }
  if (floors >= 2 && h > 22) {         // the upper floor: a band between the floors, and windows of its own
    K.onLeft(bb, -a, a, H1 - 0.6, H1 + 0.9, '#8e5846'); K.onRight(a, -bb, bb, H1 - 0.6, H1 + 0.9, '#9c6450');
    for (const [u0, u1] of hl.wins) { K.onLeft(bb, u0, u1, 17, 22.4, glass, '#f4ead2'); K.onLeft(bb, u0 - 0.035, u0, 17, 22.4, trim); K.onLeft(bb, u1, u1 + 0.035, 17, 22.4, trim); }
    K.onRight(a, -0.06, 0.06, 17, 22.4, glass, '#f4ead2');
  }
  if (h > 11 && k >= 1 && hl.porch) {      // (8.4) a little roof over the door, on two posts
    const pc = lvl >= 2 ? '#8e4a3a' : '#7a5a3a';
    K.quad([K.P(a, -0.11, 12.6), K.P(a, 0.11, 12.6), K.P(a + 0.09, 0.11, 10.4), K.P(a + 0.09, -0.11, 10.4)], pc);
    for (const v of [-0.1, 0.1]) K.pole(a + 0.085, v, 10.4, '#6b4a2b', 1.4);
  }
  const worn = wl && b.done ? clamp((env.age || 0) / 40) : 0;     // (8.4) a roof darkens with the years
  const roof0 = lvl >= 2 && !(up >= 0 && lvl === 2 && roof < 1) || lvl >= 2 ? (wl ? shade(of(wl.roofs, b.x * 7 + b.y * 13 + 1), -0.08) : '#a8483c') : (wl ? of(wl.roofs, b.x * 7 + b.y * 13) : '#7d5a3c');
  const roofC = worn ? shade(roof0, -0.14 * worn) : roof0;
  if ((k >= 0.7 && k < 1) || (up >= 0 && lvl === 2 && up > 0.6 && roof < 1)) (hl.ridge === 'y' ? K.raftersY : K.rafters)(a, bb, H, rise, '#8a6a45');
  if (roof > 0) (hl.ridge === 'y' ? K.gableY : K.gable)(a, bb, H, rise, roofC, 0.06, roof, k >= 1 && roof >= 1 ? env.snow : 0);
  if (wl && k >= 1 && roof >= 1 && roofMoss(K, a, bb, H, rise, 0.06, hl.ridge, env.age || 0, numberOf(b.id + 'moss'), env.snow || 0)) env.wore = (env.wore || []).concat('roof moss');
  if (k >= 1 && h > 11 && hl.round && roof >= 1) {                 // (8.4) a round window under the gable
    const [rx, ry] = hl.ridge === 'y' ? K.P(0, bb, H + rise * 0.36) : K.P(a, 0, H + rise * 0.36);
    oval(g, rx, ry, 2.6, 2.6, '#f4ead2'); oval(g, rx, ry, 1.8, 1.8, glass);
  }
  const stack = lvl >= 2 || (up > 0.8 && lvl === 1);
  const cu = hl.ridge === 'y' ? -0.05 : hl.chimney, cv = hl.ridge === 'y' ? hl.chimney : -0.05;      // (8.4) the chimney stands at one end of the ridge or the other
  const [c0, ch, c1] = hl.classic ? [5, 11, 19] : [rise * 0.55, rise * 0.45 + 7, rise + 8];        // (where it starts, how high it is, where its smoke begins)
  if (stack && roof >= 1 && k >= 1) {  // the chimney, and what comes out of it
    const [cx0, cy0] = K.P(cu, cv, H + c0), C = kit(g, cx0, cy0);
    C.box(0.05, 0.05, ch, '#96604e'); C.box(0.062, 0.062, 1.8, '#7a4a3c', ch);
    const [cx, cy] = K.P(cu, cv, H + c1);
    for (let i = 0; i < 3; i++) { const f = ((t / 1700) + i / 3) % 1; oval(g, cx + Math.sin(t / 900 + i + b.x) * 2 + f * 5, cy - f * 15, 2.2 + f * 2.8, 1.8 + f * 2.2, `rgba(232,232,228,${0.42 * (1 - f)})`); }
  } else if (lvl === 1 && roof >= 1 && k >= 1 && hl.pipe) {      // (8.4) a timber house: a stovepipe through the roof, and smoke from it while someone is up inside
    const [x0, y0] = K.P(cu, cv, H + rise * 0.72), [x1, y1] = K.P(cu, cv, H + rise + 4);
    line(g, [x0, y0, x1, y1], '#4d4a48', 2.4); oval(g, x1, y1, 2.2, 1.1, '#3a3836');
    if (env.lit || (env.L && (share(env.L).winter || 0) > 0.5)) for (let i = 0; i < 2; i++) { const f = ((t / 1500) + i / 2) % 1; oval(g, x1 + f * 4, y1 - 2 - f * 11, 1.6 + f * 2, 1.3 + f * 1.6, `rgba(225,225,222,${0.38 * (1 - f)})`); }
  }
  if (lvl >= 3 && k >= 1) {            // the garden beside it: beds behind a low fence
    const v0 = bb + 0.035, v1 = 0.47, u0 = -0.44, u1 = 0.3, P = K.P, snow = env.snow > 0.15 ? Math.min(0.85, env.snow) : 0;
    K.quad([P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], '#6d5438');
    for (let i = 0; i < 3; i++) {
      const v = v0 + 0.04 + i * 0.055;
      line(g, [...P(u0 + 0.04, v), ...P(u1 - 0.04, v)], '#5a8f45', 2);
      if (!snow) for (let j = 0; j < 5; j++) { const [px, py] = P(u0 + 0.08 + j * 0.15, v); oval(g, px, py - 1.6, 1.5, 1.5, ['#f2c94c', '#e86a8a', '#fff', trim][(i + j + b.x) % 4]); }
    }
    if (snow) K.quad([P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], `rgba(243,246,250,${snow})`);
    for (let j = 0; j <= 6; j++) K.pole(u0 + (u1 - u0) * j / 6, v1, 4.5, '#f4ead2', 1.4);
    for (const z of [2, 4]) line(g, [...P(u0, v1, z), ...P(u1, v1, z)], '#f4ead2', 1);
    K.pole(u0, v0, 4.5, '#f4ead2', 1.4); line(g, [...P(u0, v0, 4), ...P(u0, v1, 4)], '#f4ead2', 1);
  }
  if (lit && h > 11) { const [gx, gy] = K.P(0, bb + 0.1, 4); oval(g, gx, gy, 20, 8, 'rgba(255,205,110,.12)'); }
  if (k >= 1 && h > 11) {
    for (const [u0, u1] of hl.wins) windowBox(K, bb, u0, u1, 3.9, env, b.x + b.y + Math.round(u0 * 10));
    doorLamp(K, a + 0.012, 0.13, 6.4, env);
  }
};
/* The head of a bridge, on the town's own shore: two posts where its planks begin (the planks themselves lie on the
   water tiles, see drawDeck), and a lantern once it stands. */
MODELS.bridge = function (K, k, b, env) {
  const g = K.g, s = b.span && b.span[0] ? [b.span[0][0] - b.x, b.span[0][1] - b.y] : [1, 0], up = 12 * clamp(k / 0.3);
  for (const side of [-1, 1]) {
    const u = s[0] * 0.42 + s[1] * side * 0.2, v = s[1] * 0.42 + s[0] * side * 0.2;
    K.pole(u, v, up, '#6b4a2b', 3);
    if (k >= 1) { const [px, py] = K.P(u, v, 12); g.fillStyle = env.night ? '#ffd76a' : '#d9cfa8'; g.fillRect(px - 2, py - 5, 4, 4.6); line(g, [px - 2.8, py - 5.2, px + 2.8, py - 5.2], '#4a3c2e', 1.3);
      if (env.night) oval(g, px, py - 2, 15, 8, 'rgba(255,205,110,.2)'); }
  }
};
/* A pen: a fence of posts and two rails round a patch of trodden straw, a gate in the side that faces us, a lean-to
   for bad weather and a trough. Its sheep stand in it (`env.flock`: {n, lambs, bare}: how many, how many of them
   lambs, how many freshly shorn). */
/* The outposts: built out where the land gives most, far from the town's block. */
const sub = (K, u, v, z = 0) => Object.assign(kit(K.g, ...K.P(u, v, z)), {g: K.g});       // a kit of its own for something that stands off the tile's middle
Object.assign(MODELS, {
  /* A jetty: planks on posts from the shore out over the water (`env.water`: which way the water lies), a boat
     moored at its end, a rack of nets on the shore. */
  jetty(K, k, b, env) {
    const g = K.g, [wx, wy] = env.water || [1, 0], px = -wy, py = wx, n = 6, laid = Math.max(1, Math.round(n * clamp(k / 0.85))), half = 0.1;
    const at = (along, across, z = 0) => K.P(wx * along + px * across, wy * along + py * across, z);
    const rack = sub(K, -wx * 0.2 - px * 0.16, -wy * 0.2 - py * 0.16);
    if (k >= 0.5) {                  // the nets, hung to dry on the shore
      rack.pole(-0.07, 0, 12, '#7a5a3a', 1.6); rack.pole(0.07, 0, 12, '#7a5a3a', 1.6);
      const [x0, y0] = rack.P(-0.07, 0, 12), [x1, y1] = rack.P(0.07, 0, 12);
      for (let i = 0; i <= 4; i++) { const f = i / 4; line(g, [x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f + 7 - Math.abs(f - 0.5) * 4], 'rgba(235,235,225,.85)', 0.7); }
      for (const z of [3, 6]) line(g, [x0, y0 + z, x1, y1 + z], 'rgba(235,235,225,.8)', 0.7);
    }
    for (let i = 0; i < laid; i++) {  // post by post, plank by plank, out from the shore
      const a0 = 0.08 + i * 0.19, a1 = a0 + 0.19;
      if (i % 2 === 1 || i === laid - 1) for (const s of [-1, 1]) { const [x, y] = at(a1 - 0.03, s * half); line(g, [x, y - 2, x, y + 5], '#5d452c', 2); }
      K.quad([at(a0, -half, 2.5), at(a1, -half, 2.5), at(a1, half, 2.5), at(a0, half, 2.5)], i % 2 ? '#b08a5a' : '#a37d4f', '#7a5a3a', 0.6);
    }
    if (k >= 1) {                    // the boat, moored beside the end of it
      const frozen = env.frozen, bob = frozen ? 0 : Math.sin(env.t / 900 + b.x) * 0.8, [bx, by] = at(0.08 + n * 0.19 - 0.16, half + 0.2, 0);
      g.save(); g.translate(bx, by + bob); g.rotate((wx - wy) > 0 === (px + py > 0) ? -0.42 : 0.42);
      oval(g, 0, 1.5, 12.5, 4.6, 'rgba(0,0,0,.14)'); oval(g, 0, 0, 12, 4.4, '#6b4a2b'); oval(g, 0, -0.8, 10.2, 3.1, '#a57c4c'); oval(g, 0, -0.4, 8.6, 2.2, '#7a5636');
      line(g, [-3.5, -2.6, -3.5, 1.4], '#c9a878', 1.6); line(g, [3.5, -2.6, 3.5, 1.4], '#c9a878', 1.6);
      if (env.snow > 0.3) oval(g, 0, -0.6, 8, 1.8, `rgba(243,246,250,${Math.min(0.9, env.snow)})`);
      g.restore();
      const [ex, ey] = at(0.08 + n * 0.19 - 0.03, -half, 2.5); line(g, [ex, ey, ex, ey - 11], '#5d452c', 1.8);      // a lantern on the last post
      oval(g, ex, ey - 12.5, 2.2, 2.4, env.night ? '#ffd76a' : '#d9cfa8'); if (env.night) oval(g, ex, ey - 12.5, 5, 5, 'rgba(255,215,106,.25)');
    }
  },
  /* A woodcutter's lodge: a cabin of logs under a green roof, trunks stacked beside it, an axe in the block. */
  lodge(K, k, b, env) {
    const g = K.g, [a, bb] = DIMS.lodge, H = 15, h = H * walls(k);
    K.box(a, bb, h, '#8f6238', 0, roofing(k) <= 0);
    for (let z = 3; z < h - 0.5; z += 3) { line(g, [...K.P(-a, bb, z), ...K.P(a, bb, z)], '#6b4526', 0.9); line(g, [...K.P(a, bb, z), ...K.P(a, -bb, z)], '#75502e', 0.9); }
    if (h > 11) {
      K.onRight(a, -0.08, 0.08, 0, 10.5, env.lit && k >= 1 ? '#ffd76a' : env.night ? '#33241a' : '#4d3320');
      K.onLeft(bb, -0.17, -0.03, 5.5, 10.5, env.lit && k >= 1 ? '#ffd76a' : env.night ? '#2f2a33' : '#7d9aa8', '#5d3f22');
    }
    if (k >= 0.7 && k < 1) K.rafters(a, bb, H, 13, '#8a6a45');
    if (roofing(k) > 0) K.gable(a, bb, H, 13, '#4f6b45', 0.07, roofing(k), k >= 1 ? env.snow : 0);
    if (k >= 1) {
      for (const [u, v, z] of [[-a - 0.03, bb + 0.13, 0], [-a + 0.08, bb + 0.15, 0], [-a + 0.19, bb + 0.17, 0], [-a + 0.02, bb + 0.14, 3.4], [-a + 0.13, bb + 0.16, 3.4]]) log(K, u, v, z);
      const [x, y] = K.P(a + 0.17, 0.2); oval(g, x, y, 4.8, 2.5, '#6b4a2b'); g.fillStyle = '#7a5636'; g.fillRect(x - 4.8, y - 4.2, 9.6, 4.2); oval(g, x, y - 4.2, 4.8, 2.5, '#c9a878');
      line(g, [x + 0.6, y - 4.8, x + 6.4, y - 12], '#6b4a2b', 1.4); poly(g, [x - 0.8, y - 4, x + 2.4, y - 6.8, x + 3.6, y - 5, x + 0.6, y - 3], '#8f8c85');
      if (env.snow > 0.15) { const [sx0, sy0] = K.P(-a + 0.08, bb + 0.15, 7.4); oval(g, sx0, sy0, 9, 2, `rgba(243,246,250,${Math.min(0.9, env.snow)})`); }
    }
  },
  /* A quarry: the rock cut back in steps, dressed blocks before it, and a crane of two timbers with a block on its rope. */
  quarry(K, k, b, env) {
    const g = K.g, steps = Math.max(1, Math.round(3 * clamp(k / 0.75))), white = a => `rgba(243,246,250,${Math.min(0.92, a)})`;
    const cut = [[-0.03, -0.13, 0, 0.33, 0.17, 7, '#8e8b83'], [-0.08, -0.2, 7, 0.25, 0.11, 6, '#9c998f'], [-0.13, -0.25, 13, 0.16, 0.07, 5.5, '#a8a59c']];
    for (const [u, v, z, a, bb, h, c] of cut.slice(0, steps)) {
      const C = sub(K, u, v, z); C.box(a, bb, h, c);
      line(g, [...C.P(-a * 0.3, bb, 0), ...C.P(-a * 0.3, bb, h)], shade(c, -0.3), 0.8); line(g, [...C.P(a, bb * 0.2, 0), ...C.P(a, bb * 0.2, h)], shade(c, -0.22), 0.8);      // where the blocks were split off
      if (k >= 1 && env.snow > 0.15) C.quad([C.P(-a, -bb, h), C.P(a, -bb, h), C.P(a, bb, h), C.P(-a, bb, h)], white(env.snow));
    }
    if (k >= 0.45) for (const [u, v, a, bb, h] of [[0.2, 0.2, 0.07, 0.05, 4.6], [0.04, 0.26, 0.06, 0.05, 4], [0.21, 0.19, 0.055, 0.04, 3.6]].slice(0, k >= 1 ? 3 : 1)) {
      const C = sub(K, u, v, u === 0.21 ? 4.6 : 0); C.box(a, bb, h, '#b9b6ad');      // dressed blocks, ready to be carried home
    }
    if (k >= 0.75) {                 // the crane
      const [fx, fy] = K.P(0.26, -0.06), [tx, ty] = K.P(0.26, -0.06, 25), [jx, jy] = K.P(0.02, 0.1, 27), sway = Math.sin(env.t / 1100 + b.x) * 1.2;
      line(g, [fx, fy, tx, ty], '#7a5a3a', 2.2); line(g, [...K.P(0.34, -0.14), tx, ty + 6], '#7a5a3a', 1.4); line(g, [tx, ty, jx, jy], '#8a6a45', 1.8);
      line(g, [jx, jy, jx + sway, jy + 13], '#3a332c', 0.8);
      const C = Object.assign(kit(g, jx + sway, jy + 19), {g}); C.box(0.05, 0.04, 4, '#aeaba2');
    }
    for (const [u, v, s] of [[-0.28, 0.24, 0.9], [-0.16, 0.3, 0.7], [0.3, 0.06, 0.6]]) rock(K, u, v, s);
  },
});

/* A place out on the land that someone has found (rules: marks): the hot spring steams, the old stones stand in their
   ring, the giant tree overtops everything, bees go in and out of the bee tree, the crag stands up from the rock.
   `env`: {L, t, night, stock (what is left to fetch there: honey, loose stones), face (8.4: the side a waterfall, a cave's
   mouth or a pond faces, [dx, dy])}. Since 8.4 a land of its own has four more kinds: the ruins of an old house, a
   waterfall, a cave, a lily pond. */
export function drawPlace(g, x, y, kind, env = {}) {
  if (MORE_PLACES[kind]) { MORE_PLACES[kind](g, x, y, env); return; }
  const [sx, sy] = iso(x, y), L = env.L || SUMMER, t = env.t || 0, parts = share(L), snow = L.snow > 0.15 ? Math.min(0.94, L.snow) : 0, white = a => `rgba(243,246,250,${a})`;
  const winter = parts.winter || 0, n = grain(x, y);
  if (kind === 'spring') {           // a basin of warm water among stones; it never freezes, and steams the more the colder it is
    oval(g, sx, sy + 2, 23, 10.5, 'rgba(0,0,0,.16)');
    const rim = [[-19, 0, 5.4], [-14, -5.6, 5], [-6, -8.4, 5.6], [4, -8.6, 5.2], [13, -6, 5.4], [19, -0.6, 5], [14, 5, 5.2], [5, 7.6, 5.6], [-6, 7.8, 5.2], [-15, 5, 5]];
    for (const [dx, dy, r] of rim.slice(0, 6)) { oval(g, sx + dx, sy + dy, r, r * 0.66, '#8e8b83'); oval(g, sx + dx - 0.8, sy + dy - 1.2, r * 0.62, r * 0.36, '#aeaba2'); if (snow) oval(g, sx + dx, sy + dy - 1.8, r * 0.7, r * 0.3, white(snow)); }
    oval(g, sx, sy, 15.5, 6.6, '#3f8f9a'); oval(g, sx - 1, sy - 0.6, 12.5, 4.8, '#5fb5ba'); oval(g, sx - 4, sy - 1.6, 5, 1.6, 'rgba(255,255,255,.35)');
    for (const [dx, dy, r] of rim.slice(6)) { oval(g, sx + dx, sy + dy, r, r * 0.66, '#8e8b83'); oval(g, sx + dx - 0.8, sy + dy - 1.2, r * 0.62, r * 0.36, '#aeaba2'); if (snow) oval(g, sx + dx, sy + dy - 1.8, r * 0.7, r * 0.3, white(snow)); }
    const puffs = 3 + Math.round(3 * Math.max(winter, env.night ? 0.6 : 0));
    for (let i = 0; i < puffs; i++) {
      const f = ((t / 2600 + i / puffs + n * 0.07) % 1 + 1) % 1, dx = Math.sin(t / 900 + i * 2.1) * 3 + (i - puffs / 2) * 3.4;
      oval(g, sx + dx, sy - 4 - f * 24, 3 + f * 5, 2.2 + f * 3, `rgba(255,255,255,${0.34 * (1 - f) * (0.7 + 0.3 * winter)})`);
    }
  } else if (kind === 'stones') {    // old standing stones in a ring, one of them fallen; loose ones lie about while any are left
    oval(g, sx, sy + 2, 24, 11, 'rgba(0,0,0,.13)');
    const ring = [[-17, -3, 15, 0], [-9, -8, 19, 1], [2, -9.5, 17, 0], [12, -7, 21, 1], [18, -1, 14, 0], [10, 6, 18, 1], [-12, 5, 16, 0]].sort((p, q) => p[1] - q[1]);
    const fallen = [-1, 7];
    for (const [dx, dy, h, tilt] of ring) {
      const lean = (tilt ? 1.6 : -1.2), w = 3.4;
      poly(g, [sx + dx - w, sy + dy, sx + dx - w + lean * 0.5, sy + dy - h, sx + dx + w * 0.4 + lean, sy + dy - h - 2, sx + dx + w + lean * 0.4, sy + dy - h * 0.92, sx + dx + w, sy + dy], '#8a877f');
      poly(g, [sx + dx - w, sy + dy, sx + dx - w + lean * 0.5, sy + dy - h, sx + dx + w * 0.4 + lean, sy + dy - h - 2, sx + dx + lean * 0.2, sy + dy - 1], '#a9a69d');
      if (!winter && (dx + n) % 3) oval(g, sx + dx - 1, sy + dy - 2.5, 1.8, 1.3, '#6f8f52');           // moss at its foot
      if (snow) oval(g, sx + dx + lean * 0.7, sy + dy - h - 1.4, 3.2, 1.3, white(snow));
    }
    poly(g, [sx + fallen[0] - 9, sy + fallen[1], sx + fallen[0] - 7, sy + fallen[1] - 3.4, sx + fallen[0] + 7, sy + fallen[1] - 4.4, sx + fallen[0] + 9.5, sy + fallen[1] - 1, sx + fallen[0] + 6, sy + fallen[1] + 1.6], '#96938b');
    if (snow) oval(g, sx + fallen[0], sy + fallen[1] - 3.4, 7, 1.5, white(snow));
    const loose = Math.min(4, Math.ceil((env.stock || 0) / 9));
    for (const [dx, dy] of [[17, 8], [-21, 6], [6, 11.5], [-6, 12]].slice(0, loose)) { oval(g, sx + dx, sy + dy, 3.6, 2.2, '#8e8b83'); oval(g, sx + dx - 0.6, sy + dy - 0.8, 2.2, 1.2, '#b3b0a8'); }
  } else if (kind === 'greattree' || kind === 'beetree') {
    const big = kind === 'greattree', s = big ? 2.05 : 1.28, by = sy - 6, leafy = 1 - winter, sway = Math.sin(t / 900 + x * 1.3 + y * 0.7) * (0.4 + 2.4 * L.wind) * (big ? 0.7 : 1);
    oval(g, sx, by + 3, 16 * s, 6.4 * s, 'rgba(0,0,0,.2)');
    const trunk = '#5f4126', tw = 3.6 * s, th = 20 * s;
    poly(g, [sx - tw * 1.5, by + 2, sx - tw, by - th * 0.5, sx - tw * 0.8, by - th, sx + tw * 0.8, by - th, sx + tw, by - th * 0.5, sx + tw * 1.5, by + 2], trunk);
    poly(g, [sx - tw * 1.5, by + 2, sx - tw, by - th * 0.5, sx - tw * 0.8, by - th, sx - tw * 0.1, by - th, sx - tw * 0.2, by + 2], shade(trunk, 0.14));
    for (const dx of [-1.9, 1.8]) line(g, [sx + dx * tw * 0.6, by + 1.5, sx + dx * tw * 1.1, by + 3.6], trunk, 2 * s * 0.6);       // roots
    if (!big) {                      // the hollow where the bees live, and the comb in it
      oval(g, sx + 1.2, by - th * 0.55, 2.9, 3.9, '#2a1c10'); if (env.stock) oval(g, sx + 1.2, by - th * 0.5, 1.8, 2.2, '#e3a82c');
    }
    const top = by - th;
    if (leafy < 1) {                 // bare: its great limbs, with snow on them when it lies
      const limbs = [[-2, 0, -15, -11], [2, -2, 14, -15], [-1, -6, -9, -22], [1, -8, 7, -25], [0, -9, 1, -29], [-3, -3, -19, -4], [3, -4, 19, -8]];
      for (const [x0, y0, x1, y1] of limbs) line(g, [sx + x0 * s, top + y0 * s, sx + x1 * s + sway * 0.5, top + y1 * s], trunk, 2.4 * s * 0.6);
      if (snow && leafy < 0.45) for (const [, , x1, y1] of limbs) oval(g, sx + x1 * s + sway * 0.5, top + y1 * s - 0.6, 3.6 * s * 0.7, 1.7, white(Math.min(1, snow * 1.2)));
    }
    if (leafy > 0.02) {              // in leaf: the season's colours (in autumn its own), and a crown that thins as winter comes
      const [c0, c1, c2] = foliage(L, LEAVES, (n + 6) * 5 + x), k = Math.sqrt(leafy);
      oval(g, sx + sway * 0.3, top - 3 * s, 19 * s * k, 12 * s * k, c0); oval(g, sx - 9 * s + sway * 0.5, top - 9 * s, 12 * s * k, 9 * s * k, c0); oval(g, sx + 10 * s + sway * 0.5, top - 8 * s, 12 * s * k, 9 * s * k, c0);
      oval(g, sx - 2 * s + sway * 0.7, top - 15 * s, 15 * s * k, 10.5 * s * k, c1); oval(g, sx + 2 * s + sway, top - 24 * s, 9.5 * s * k, 7.5 * s * k, c2);
      if ((parts.spring || 0) * leafy > 0.5 && !big) for (const [dx, dy] of [[-9, -6], [7, -4], [-3, -16], [8, -14], [0, -25], [-12, -2]]) oval(g, sx + dx * s + sway * 0.6, top + dy * s, 1.8, 1.6, '#f6c4d4');
      if (snow) { oval(g, sx + 2 * s + sway, top - 27 * s, 7 * s, 2.6 * s * 0.6, white(snow * leafy)); oval(g, sx - 4 * s + sway * 0.6, top - 18 * s, 9 * s, 2.6 * s * 0.6, white(snow * leafy * 0.8)); }
    }
    if (!big && env.stock && winter < 0.5 && !env.night) for (let i = 0; i < 5; i++) {        // the bees, by day, while there is honey and it is not winter
      const a = t / (380 + i * 37) + i * 1.3, r = 7 + (i % 3) * 3.4, bx = sx + 1.2 + Math.cos(a) * r, bz = by - th * 0.55 + Math.sin(a * 1.3) * r * 0.55;
      oval(g, bx, bz, 1.25, 0.95, '#2a2420'); oval(g, bx, bz, 0.7, 0.6, '#f0c23a');
    }
  } else if (kind === 'crag') {      // a spire of rock that stands above everything round it, with a ledge to look out from and a cairn on it
    const by = sy - 4;
    oval(g, sx, by + 5, 22, 9.5, 'rgba(0,0,0,.2)');
    poly(g, [sx - 20, by + 4, sx - 15, by - 12, sx - 9, by - 30, sx - 3, by - 46, sx + 4, by - 49, sx + 9, by - 38, sx + 13, by - 22, sx + 19, by - 6, sx + 21, by + 4, sx + 6, by + 8, sx - 9, by + 8], '#7f7c75');
    poly(g, [sx - 15, by - 12, sx - 9, by - 30, sx - 3, by - 46, sx + 4, by - 49, sx + 1, by - 33, sx - 3, by - 18, sx - 6, by + 2, sx - 20, by + 4], '#a3a097');
    poly(g, [sx + 1, by - 33, sx + 9, by - 38, sx + 13, by - 22, sx + 5, by - 17, sx - 3, by - 18], '#8f8c84');
    line(g, [sx - 9, by - 30, sx - 5, by - 14], '#8d8a82', 0.9); line(g, [sx + 9, by - 38, sx + 7, by - 20, sx + 12, by - 4], '#6f6c66', 0.9);
    poly(g, [sx - 4, by - 18, sx + 5, by - 17, sx + 13, by - 22, sx + 16, by - 19, sx + 6, by - 13, sx - 5, by - 14], '#b7b4ab');           // the ledge
    for (const [dx, dy, r] of [[-2.4, -49.5, 2.2], [1.2, -50.2, 2], [-0.4, -52.6, 1.7], [0, -54.6, 1.2]]) oval(g, sx + dx, by + dy, r, r * 0.72, '#96938b');      // the cairn
    line(g, [sx + 2.6, by - 50, sx + 2.6, by - 61], '#6b4a2b', 1.1); poly(g, [sx + 2.6, by - 61, sx + 9, by - 59.4 + Math.sin(t / 240) * 0.8, sx + 2.6, by - 57.4], '#c8553d');
    if (snow) { poly(g, [sx - 4.5, by - 44, sx - 3, by - 47, sx + 4, by - 50, sx + 7, by - 43, sx + 1, by - 44.5], white(snow)); poly(g, [sx - 4, by - 18.6, sx + 5, by - 17.6, sx + 13, by - 22.6, sx + 14.6, by - 21, sx + 6, by - 15.6, sx - 4.4, by - 16.4], white(snow)); }
  }
}

/* The four more kinds of place (8.4). */
const STONE = '#aaa395', ROCK = '#8c8880';
/* A mound of rock, wider at its foot than at its top (half `a` there, `top` up there, `H` high), with boulders on its
   rim, moss on it in the green of the year and snow when it lies. Returns where a point lies on the side that faces
   `fx` (1: the right side, 0: the left one): on(s, z), `s` from -1 to 1 across that side, `z` up it. */
function outcrop(K, a, top, H, c, fx, snow, green) {
  const g = K.g, P = K.P, at = z => a - (a - top) * z / H;
  oval(g, ...P(0, 0), (a + 0.08) * 64, (a + 0.08) * 32, 'rgba(0,0,0,.18)');
  const ring = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
  K.quad(ring.map(([u, v]) => P(u * top, v * top, H)), shade(c, 0.2));                                                     // the top
  K.quad([P(-a, a, 0), P(a, a, 0), P(top, top, H), P(-top, top, H)], shade(c, -0.16));                                    // the left side
  K.quad([P(a, a, 0), P(a, -a, 0), P(top, -top, H), P(top, top, H)], c);                                                  // the right side
  for (const [u, v, z] of [[-0.6, 1, 0.3], [0.2, 1, 0.55], [1, -0.4, 0.35], [1, 0.5, 0.65]]) { const k = at(H * z); line(g, [...P(u * k - 0.06, v * k, H * z), ...P(u * k + 0.08, v * k + (v === 1 ? 0 : 0.1), H * z - 1)], shade(c, -0.3), 0.8); }      // cracks
  for (const [u, v, r, dz] of [[-1, -1, 10, 2], [0.1, -1, 8, 3], [-1, 0.15, 8, 1], [0.95, 0.95, 7, -1], [-0.2, -0.2, 9, 4]]) { const [bx, by] = P(u * top, v * top, H + dz); oval(g, bx, by, r, r * 0.55, shade(c, 0.1 + (u + v) * 0.05)); }      // boulders on its rim
  if (green > 0.4 && !snow) for (const [u, v] of [[-0.5, -0.3], [0.3, 0.1], [-0.7, 0.6]]) { const [bx, by] = P(u * top, v * top, H + 3); oval(g, bx, by, 5, 2.2, '#6f9a4a'); }
  if (snow) { const [qx, qy] = P(-0.05, -0.05, H + 4); oval(g, qx, qy, top * 64 + 6, top * 32 + 3, `rgba(243,246,250,${snow})`); }
  return (s, z) => { const k = at(z); return fx ? P(k + 0.004, s * k, z) : P(s * k, k + 0.004, z); };
}
const MORE_PLACES = {
  ruins(g, x, y, env) {              // what is left of an old house of stone: broken walls, a doorway without its lintel, grass where its floor was
    const [sx, sy] = iso(x, y), K = Object.assign(kit(g, sx, sy), {g}), L = env.L || SUMMER, parts = share(L), snow = L.snow > 0.15 ? Math.min(0.94, L.snow) : 0, n = grain(x, y);
    const green = (parts.spring || 0) + (parts.summer || 0), white = a => `rgba(243,246,250,${a})`, S = 1.32, Z = 1.2;
    oval(g, sx, sy + 2, 34, 15, 'rgba(0,0,0,.12)');
    K.quad([K.P(-0.4, -0.32), K.P(0.4, -0.32), K.P(0.4, 0.35), K.P(-0.4, 0.35)], snow ? white(snow * 0.8) : green > 0.4 ? '#7da35a' : '#8f9a62');      // the old floor, overgrown
    const block = (u, v, au, av, h, c = STONE) => { const [px, py] = K.P(u * S, v * S); const B = kit(g, px, py); B.box(au * S, av * S, h * Z, c); if (snow) { const [qx, qy] = B.P(0, 0, h * Z); oval(g, qx, qy, (au + av) * S * 40, 2.2, white(snow)); } };
    for (const [u0, u1, h] of [[-0.3, -0.15, 17], [-0.15, -0.02, 11], [0.06, 0.18, 19], [0.18, 0.3, 8]]) block((u0 + u1) / 2, -0.24, (u1 - u0) / 2, 0.035, h);       // the back wall, broken
    for (const [v0, v1, h] of [[-0.2, -0.04, 14], [0.02, 0.14, 6]]) block(-0.3, (v0 + v1) / 2, 0.035, (v1 - v0) / 2, h, shade(STONE, -0.05));                      // what stands of the side wall
    block(0.29, -0.1, 0.03, 0.03, 15, shade(STONE, 0.04)); block(0.29, 0.12, 0.03, 0.03, 12, shade(STONE, 0.04));                                                   // the posts of a doorway
    for (const [u, v, h] of [[0.08, 0.26, 4], [-0.12, 0.27, 3]]) block(u, v, 0.07, 0.025, h, shade(STONE, -0.08));                                                 // the front wall, down to its footing
    const [lx, ly] = K.P(0.42 * S, 0.04 * S); poly(g, [lx - 9, ly + 1, lx - 7, ly - 3.4, lx + 8, ly - 1, lx + 7, ly + 3.4], shade(STONE, -0.12));                    // the lintel, fallen
    if (!snow) for (let i = 0; i < 9; i++) { const [gx, gy] = K.P((-0.24 + ((i * 37 + n * 5) % 47) / 100) * S, (-0.16 + ((i * 53 + n * 3) % 38) / 100) * S); line(g, [gx - 1.4, gy, gx - 2, gy - 3.6, gx, gy, gx + 0.4, gy - 4.4, gx + 1.4, gy, gx + 2.4, gy - 3], green > 0.4 ? '#4f7f3a' : '#8a8a5a', 0.9); }
    if (green > 0.4 && !snow) {        // a young tree growing where the hearth was, and ivy on the tallest wall
      const [tx, ty] = K.P(-0.08 * S, 0.02 * S); line(g, [tx, ty, tx, ty - 15], '#6b4a2b', 1.5); oval(g, tx, ty - 17, 7, 5.6, '#5f9a46'); oval(g, tx + 2, ty - 21, 4.6, 4, '#74b055');
      for (let z = 2, i = 0; z < 19; z += 2.2, i++) { const [ix, iy] = K.P((0.08 + Math.sin(z) * 0.012) * S, -0.205 * S, z); oval(g, ix + (i % 2 ? 1.6 : -1.6), iy, 1.4, 1, i % 2 ? '#3e7038' : '#2f5f32'); }
    }
  },
  waterfall(g, x, y, env) {          // water falls over a lip of rock into a pool: foam where it lands, spray over it; in winter it hangs frozen
    const [sx, sy] = iso(x, y), K = Object.assign(kit(g, sx, sy), {g}), L = env.L || SUMMER, parts = share(L), t = env.t || 0, snow = L.snow > 0.15 ? Math.min(0.94, L.snow) : 0;
    const [fx, fy] = env.face || [1, 0], frozen = (parts.winter || 0) > 0.5, H = 32;
    const [px, py] = K.P(fx * 0.8, fy * 0.8);                      // the pool, in the water before the rock
    oval(g, px, py, 22, 10, frozen ? 'rgba(220,236,244,.85)' : 'rgba(150,210,226,.75)');
    const on = outcrop(K, 0.37, 0.24, H, ROCK, fx, snow, (parts.spring || 0) + (parts.summer || 0));       // the rock it falls from
    const w = 0.34;
    K.quad([on(-w, H), on(w, H), fx ? K.P(-0.1, w * 0.24, H) : K.P(w * 0.24, -0.1, H), fx ? K.P(-0.1, -w * 0.24, H) : K.P(-w * 0.24, -0.1, H)], frozen ? '#cfe3ec' : '#6fb6cf');     // the stream over the top, to the lip
    K.quad([on(-w, H), on(w, H), on(w, 0), on(-w, 0)], frozen ? '#e4f1f6' : '#bfe3ef');       // the falling water
    if (frozen) for (let i = 0; i < 7; i++) { const [ix, iy] = on(-w + 2 * w * (i + 0.5) / 7, H - 1); poly(g, [ix - 1.2, iy, ix + 1.2, iy, ix, iy + 6 + (i % 3) * 5], '#f4fafc'); }
    else {
      for (let i = 0; i < 8; i++) {      // streaks running down it
        const s0 = -w + 2 * w * (i + 0.5) / 8, f = ((t / 650) + i * 0.37) % 1, z0 = H * (1 - f), [ax, ay] = on(s0, z0), [bx, by] = on(s0, Math.max(0, z0 - 8));
        line(g, [ax, ay, bx, by], 'rgba(255,255,255,.78)', 1);
      }
      const [lx, ly] = on(0, 0);
      for (let i = 0; i < 7; i++) { const f = ((t / 900) + i / 7) % 1; oval(g, lx + Math.sin(i * 2.4) * 11 * (0.4 + f), ly + 3 - f * 7, 2.6 + f * 3.4, 1.6 + f * 1.6, `rgba(255,255,255,${0.72 * (1 - f)})`); }      // foam, and spray
      if ((parts.summer || 0) > 0.5 && !env.night) { g.save(); g.globalAlpha = 0.22; for (const [c, r] of [['#ff6b6b', 16], ['#ffd76a', 14], ['#6bd17a', 12], ['#6bb7ff', 10]]) { g.strokeStyle = c; g.lineWidth = 1.6; g.beginPath(); g.arc(lx, ly + 5, r, Math.PI * 1.1, Math.PI * 1.9); g.stroke(); } g.restore(); }      // a rainbow in the spray, on a summer's day
    }
  },
  cave(g, x, y, env) {               // a mound of rock with a dark mouth in the side that looks out on open ground
    const [sx, sy] = iso(x, y), K = Object.assign(kit(g, sx, sy), {g}), L = env.L || SUMMER, parts = share(L), snow = L.snow > 0.15 ? Math.min(0.94, L.snow) : 0;
    const [fx] = env.face || [1, 0], H = 26;
    const on = outcrop(K, 0.38, 0.2, H, ROCK, fx, snow, (parts.spring || 0) + (parts.summer || 0));
    const arch = [...on(0.46, 0)]; for (let i = 0; i <= 12; i++) { const th = Math.PI * i / 12; arch.push(...on(0.46 * Math.cos(th), 8.5 + 7.5 * Math.sin(th))); } arch.push(...on(-0.46, 0));
    poly(g, arch, '#1d1916'); poly(g, arch.map((p, i) => i % 2 ? p + 1.6 : p), '#2a2420');      // the mouth, and the dark inside it
    for (const s0 of [-0.6, 0.62]) { const [bx, by] = on(s0, 1.2); oval(g, bx, by, 3.6, 2.1, shade(ROCK, -0.12)); }
    if ((parts.winter || 0) > 0.5) for (let i = 0; i < 5; i++) { const [ix, iy] = on(-0.3 + i * 0.15, 15.6 - Math.abs(i - 2) * 1.5); poly(g, [ix - 1, iy, ix + 1, iy, ix, iy + 4 + (i % 2) * 2], '#eef6fa'); }
  },
  pond(g, x, y, env) {               // lilies on the water before it, reeds at its edge, a flat stone to sit on; in winter it is iced over
    const [sx, sy] = iso(x, y), K = Object.assign(kit(g, sx, sy), {g}), L = env.L || SUMMER, parts = share(L), t = env.t || 0, n = grain(x, y);
    const [fx, fy] = env.face || [1, 0], winter = (parts.winter || 0) > 0.5, autumn = (parts.autumn || 0) > 0.5, bloom = (parts.summer || 0) + (parts.spring || 0) * 0.6;
    const W = (a, b) => K.P(fx * (0.55 + a) - fy * b, fy * (0.55 + a) - fx * b);      // a point out on the water: `a` further out, `b` along the shore
    if (winter) { const [px, py] = W(0.35, 0); oval(g, px, py, 25, 11, 'rgba(226,240,246,.8)'); line(g, [px - 12, py - 2, px + 5, py + 3, px + 13, py + 1], 'rgba(255,255,255,.9)', 0.8); }
    else {
      for (const [a, b, r] of [[0.1, -0.22, 4.6], [0.3, -0.05, 5.4], [0.2, 0.2, 4.2], [0.5, 0.12, 5], [0.45, -0.25, 3.8], [0.62, -0.08, 4.4], [0.06, 0.05, 3.6]]) {
        const [px, py] = W(a, b), c = autumn ? '#9a8a3a' : '#4f8f45';
        oval(g, px, py, r, r * 0.5, c); poly(g, [px, py, px + r, py - r * 0.18, px + r, py + r * 0.18], 'rgba(90,150,170,.9)');       // a pad, with its notch
      }
      if (bloom > 0.4) for (const [a, b, c] of [[0.3, -0.05, '#f6b3c8'], [0.5, 0.12, '#ffffff'], [0.62, -0.08, '#f29ab5']]) { const [px, py] = W(a, b); oval(g, px - 1, py - 2.2, 2.2, 1.8, c); oval(g, px + 0.6, py - 2.6, 1.6, 1.6, shade(c, -0.06)); oval(g, px, py - 2.6, 0.8, 0.8, '#f2c94c'); }
      if ((parts.summer || 0) > 0.5 && !env.night) for (let i = 0; i < 2; i++) {      // dragonflies over the water
        const a = t / (520 + i * 90) + i * 2.1, [px, py] = W(0.3 + Math.cos(a) * 0.2, Math.sin(a * 1.3) * 0.25);
        line(g, [px - 2.4, py - 9, px + 2.4, py - 9], '#3f8fb8', 1); oval(g, px - 1.3, py - 9.8, 1.6, 0.7, 'rgba(220,240,255,.8)'); oval(g, px + 1.3, py - 9.8, 1.6, 0.7, 'rgba(220,240,255,.8)');
      }
    }
    const [rx, ry] = K.P(fx * 0.3 + fy * 0.2, fy * 0.3 + fx * 0.2);     // reeds at the water's edge
    for (let i = 0; i < 7; i++) { const dx = (i - 3) * 2.2, h = 12 + ((i * 7 + n) % 5) * 2; line(g, [rx + dx, ry, rx + dx * 1.3, ry - h], winter ? '#a89a72' : autumn ? '#b0a050' : '#5f8a3f', 1); if (i % 2 && !winter) oval(g, rx + dx * 1.3, ry - h + 1.5, 1.1, 2.6, '#6b4a2b'); }
    const [stx, sty] = K.P(-fx * 0.12 - fy * 0.18, -fy * 0.12 - fx * 0.18); oval(g, stx, sty, 7.5, 3.6, '#9a958a'); oval(g, stx - 0.6, sty - 1, 6, 2.4, '#b3aea3');       // the flat stone
  },
};

const SLOTS = [[-0.17, -0.1], [0.12, -0.19], [-0.02, 0.1], [0.21, 0.07], [-0.24, 0.17], [0.07, 0.25], [-0.08, -0.24], [0.24, -0.06]];
MODELS.pen = function (K, k, b, env) {
  const [a, bb] = DIMS.pen, g = K.g, flock = env.flock || {n: 0, lambs: 0, bare: 0}, snow = k >= 1 && env.snow > 0.15 ? Math.min(0.85, env.snow) : 0;
  const posts = 7.5 * clamp(k / 0.45), rails = clamp((k - 0.35) / 0.55), wood = '#8a6642', pale = '#a67c50';
  K.quad([K.P(-a, -bb), K.P(a, -bb), K.P(a, bb), K.P(-a, bb)], snow ? `rgba(240,243,247,${snow})` : 'rgba(206,178,112,.6)');                    // trodden straw
  const fence = (u0, v0, u1, v1, gate = false) => {
    const n = 4;
    for (let i = 0; i <= n; i++) K.pole(u0 + (u1 - u0) * i / n, v0 + (v1 - v0) * i / n, posts, wood, 2);
    for (let i = 0; i < n; i++) {
      if (gate && i === 2) continue;                       // the gate stands open a hand's breadth: drawn below
      const f0 = i / n, f1 = Math.min((i + 1) / n, rails);          // the rails go on from one end of a side to the other
      if (f1 <= f0) continue;
      for (const z of [3, 6]) line(g, [...K.P(u0 + (u1 - u0) * f0, v0 + (v1 - v0) * f0, z), ...K.P(u0 + (u1 - u0) * f1, v0 + (v1 - v0) * f1, z)], pale, 1.3);
    }
  };
  fence(-a, -bb, a, -bb); fence(-a, -bb, -a, bb);          // the two sides at the back
  if (k >= 0.8) {                                          // the lean-to in the far corner, and the trough
    const [hx, hy] = K.P(-0.2, -0.22), H = kit(g, hx, hy);
    for (const [u, v] of [[-0.13, 0.1], [0.13, 0.1], [0.13, -0.1]]) H.pole(u, v, 10, wood, 1.8);
    H.quad([H.P(-0.16, -0.13, 12.5), H.P(0.16, -0.13, 12.5), H.P(0.16, 0.14, 9.5), H.P(-0.16, 0.14, 9.5)], snow ? '#e9edf2' : '#9a7a4a');
    line(g, [...H.P(-0.16, 0.14, 9.5), ...H.P(0.16, 0.14, 9.5)], '#6f5433', 1.2);
    const [tx, ty] = K.P(0.24, -0.26), T = kit(g, tx, ty);
    T.box(0.09, 0.04, 3, '#7a5a3a'); T.quad([T.P(-0.075, -0.025, 3.2), T.P(0.075, -0.025, 3.2), T.P(0.075, 0.025, 3.2), T.P(-0.075, 0.025, 3.2)], '#6aa6d0');
  }
  if (k >= 1) for (let i = 0; i < Math.min(flock.n, SLOTS.length); i++) {      // its sheep, the ones at the back first
    const order = SLOTS.map((s, j) => [s[0] + s[1], j]).sort((p, q) => p[0] - q[0])[i][1], [u, v] = SLOTS[order], [px, py] = K.P(u, v);
    drawSheep(g, px, py, {t: env.t + order * 977, dir: order % 2 ? 1 : -1, lamb: order < flock.lambs, bare: order >= flock.n - flock.bare, small: 0.95, night: env.night});
  }
  fence(-a, bb, a, bb); fence(a, -bb, a, bb, true);        // the two sides that face us; the gate is in the right one
  if (rails > 0.9) { const [gx, gy] = K.P(a, 0, 0), [ex, ey] = K.P(a + 0.1, 0.16, 0); for (const z of [3, 6]) line(g, [gx, gy - z, ex, ey - z], pale, 1.3); line(g, [ex, ey, ex, ey - 7], wood, 1.6); }
};

/* A sheep: a cloud of wool on four thin legs, with a dark head that goes down to graze now and then. `o`: {t, dir (1: it
   looks right), walking, stride, lamb, bare (freshly shorn: thin and pale), small (a scale, for the ones in a pen)}. */
export function drawSheep(g, sx, sy, o = {}) {
  const t = o.t || 0, dir = o.dir || 1, s = (o.lamb ? 0.62 : 1) * (o.small || 1), step = o.walking ? Math.sin(o.stride != null ? o.stride : t / 90) : 0;
  const graze = !o.walking && Math.sin(t / 1700) > 0.25, bob = o.walking ? Math.abs(step) * 0.9 : 0;
  g.save(); g.translate(sx, sy); g.scale(s, s);
  oval(g, 0, 1, 9, 3.4, 'rgba(0,0,0,.2)');
  for (const [dx, k] of [[-4.5, 1], [-2, -1], [2.6, 1], [5, -1]]) line(g, [dx, -3.5, dx + (o.walking ? step * k * 1.6 : 0), 0.4], '#4a433d', 1.5);      // legs
  const wool = o.bare ? '#e9dccb' : '#f3efe4', shade_ = o.bare ? '#d6c6b2' : '#dcd6c8', y = -8 - bob;
  if (o.bare) { oval(g, 0, y, 7, 4.2, shade_); oval(g, -0.4, y - 0.6, 6.4, 3.5, wool); }
  else {
    for (const [dx, dy, r] of [[-5, 0.4, 3.9], [-1.5, 1.3, 4.3], [2.6, 0.8, 4.1], [5, -0.6, 3.3]]) oval(g, dx, y + dy, r, r * 0.92, shade_);
    for (const [dx, dy, r] of [[-5, -1, 3.7], [-1.5, -1.9, 4.4], [2.4, -1.7, 4.2], [5.2, -1.8, 3.2], [0.5, 0.4, 4.6]]) oval(g, dx, y + dy, r, r * 0.9, wool);
  }
  const hx = 8.3 * dir, hy = graze ? y + 5.2 : y - 1.2;                 // the head: down in the grass, or up
  oval(g, hx, hy, 2.9, 3.3, '#4a433d'); oval(g, hx - 2.3 * dir, hy - 2.2, 1.8, 1, '#4a433d');                               // and an ear
  if (!o.bare) oval(g, hx - 1.4 * dir, hy - 2.9, 2.3, 1.7, wool);       // a tuft between the ears
  oval(g, hx + 1 * dir, hy - 0.7, 0.6, 0.7, o.night ? '#e9e2c9' : '#f5f1e6');
  oval(g, -8 * dir, y - 0.4, 1.9, 1.7, wool);                           // the tail
  g.restore();
}

/* A wolf: lean and grey, low on its legs, the tail behind it. `o`: {t, dir, walking, stride, full (it has had what it
   came for: it slinks off, tail low), howl (head up)}. Its eyes are drawn again after dark has been laid over the
   picture (wolfEyes), so that they shine. */
export function drawWolf(g, sx, sy, o = {}) {
  const t = o.t || 0, dir = o.dir || 1, step = o.walking ? Math.sin(o.stride != null ? o.stride : t / 80) : 0, bob = o.walking ? Math.abs(step) * 1.1 : Math.sin(t / 700) * 0.4;
  const fur = '#6a6f78', dark = '#4b5058', pale = '#9aa0a8';
  g.save(); g.translate(sx, sy);
  oval(g, 0, 1, 12, 4, 'rgba(0,0,0,.22)');
  for (const [dx, k] of [[-7, 1], [-4.5, -1], [4.5, 1], [7, -1]]) line(g, [dx, -6, dx + (o.walking ? step * k * 2.6 : 0), 0.4], dark, 1.9);
  const y = -9.5 - bob;
  g.strokeStyle = fur; g.lineWidth = 3.4; g.lineCap = 'round'; g.beginPath(); g.moveTo(-9 * dir, y + 0.5); g.quadraticCurveTo(-15 * dir, y + (o.full ? 5 : -1), -16.5 * dir, y + (o.full ? 7.5 : 3) + Math.sin(t / 400) * 0.8); g.stroke();      // the tail
  oval(g, 0, y, 10.5, 4.6, fur); oval(g, 1 * dir, y + 1.7, 8, 2.6, pale); oval(g, -6 * dir, y - 0.6, 5, 4.2, fur); oval(g, 6.5 * dir, y - 1.2, 5.2, 4.6, dark);       // body, belly, haunch, shoulders
  const up = o.howl ? -5.5 : 0, hx = 11.5 * dir, hy = y - 4.5 + up * 0.7;
  g.save(); g.translate(hx, hy); g.rotate((o.howl ? -0.75 : 0.12) * dir);
  oval(g, 0, 0, 4.4, 3.7, fur); poly(g, [2 * dir, -1.6, 8.2 * dir, 0.4, 2 * dir, 2.4], fur); oval(g, 7.6 * dir, 0.5, 1.1, 0.9, '#22252a');      // head, snout, nose
  for (const e of [-1.8, 1.2]) poly(g, [e * dir - 1.2, -2.6, e * dir + 0.4, -7.2, e * dir + 2, -2.4], dark);                                       // ears
  oval(g, 2.2 * dir, -0.9, 0.9, 0.9, '#f2d24a');
  g.restore(); g.restore();
}
/* (something happens every day) A bear at the berry bushes: big, brown, on all fours; it lumbers off when the town drives
   it away. And a fox: small, red, with a white tip to its tail, off with what it took from the store. */
export function drawBear(g, sx, sy, o = {}) {
  const t = o.t || 0, dir = o.dir || 1, step = o.walking ? Math.sin(o.stride != null ? o.stride : t / 110) : 0, bob = o.walking ? Math.abs(step) * 1.2 : Math.sin(t / 900) * 0.5;
  const fur = '#6b4a32', dark = '#4a3221', pale = '#9a7556';
  g.save(); g.translate(sx, sy);
  oval(g, 0, 1, 15, 5, 'rgba(0,0,0,.24)');
  for (const [dx, k] of [[-8, 1], [-4.5, -1], [5, 1], [8.5, -1]]) line(g, [dx, -7, dx + (o.walking ? step * k * 2.4 : 0), 0.4], dark, 3.4);
  const y = -11 - bob;
  oval(g, -1 * dir, y, 13, 7, fur); oval(g, 5 * dir, y - 2.5, 6.5, 6, fur); oval(g, -8 * dir, y - 0.5, 5.5, 5.5, fur); oval(g, 0, y + 3, 9, 3, dark);      // body, hump, rump, belly
  const hx = 12 * dir, hy = y - 2 + (o.eating ? 4 + Math.sin(t / 300) : 0);
  oval(g, hx, hy, 5.2, 4.6, fur); oval(g, hx + 4 * dir, hy + 1.2, 2.6, 2, pale); oval(g, hx + 5.8 * dir, hy + 0.6, 1, 0.8, '#1d1a17');      // head, muzzle, nose
  for (const e of [-2.6, 1.8]) { oval(g, hx + e * dir, hy - 4.2, 1.8, 1.7, fur); oval(g, hx + e * dir, hy - 4.2, 0.9, 0.8, dark); }       // round ears
  oval(g, hx + 2.2 * dir, hy - 1.2, 0.8, 0.8, '#1d1a17');
  g.restore();
}
export function drawFox(g, sx, sy, o = {}) {
  const t = o.t || 0, dir = o.dir || 1, step = o.walking ? Math.sin(o.stride != null ? o.stride : t / 60) : 0, bob = o.walking ? Math.abs(step) * 0.8 : 0;
  const fur = '#d9792e', dark = '#8a4a1c', pale = '#f4e6d2';
  g.save(); g.translate(sx, sy);
  oval(g, 0, 1, 8, 2.6, 'rgba(0,0,0,.2)');
  for (const [dx, k] of [[-4, 1], [-2.4, -1], [2.6, 1], [4.2, -1]]) line(g, [dx, -3.4, dx + (o.walking ? step * k * 1.8 : 0), 0.4], '#3a2416', 1.3);
  const y = -5.6 - bob;
  g.strokeStyle = fur; g.lineWidth = 3.2; g.lineCap = 'round'; g.beginPath(); g.moveTo(-5 * dir, y); g.quadraticCurveTo(-10 * dir, y - 1, -12 * dir, y + 2 + Math.sin(t / 300)); g.stroke();
  oval(g, -12.2 * dir, y + 2.4 + Math.sin(t / 300), 1.6, 1.4, pale);                                          // the white tip of its tail
  oval(g, 0, y, 6.2, 2.8, fur); oval(g, 0.5 * dir, y + 1.1, 4.6, 1.4, pale);
  const hx = 6.8 * dir, hy = y - 2.2;
  oval(g, hx, hy, 2.8, 2.3, fur); poly(g, [hx + 1.2 * dir, hy - 0.4, hx + 5.4 * dir, hy + 0.8, hx + 1.2 * dir, hy + 1.6], pale); oval(g, hx + 5.2 * dir, hy + 0.8, 0.6, 0.5, '#1d1a17');
  for (const e of [-1.2, 0.9]) poly(g, [hx + e * dir - 0.9, hy - 1.6, hx + e * dir, hy - 5, hx + e * dir + 0.9, hy - 1.6], dark);
  g.restore();
}
/* Mice at the store: a few of them darting about its foot. And the town's cat, sitting by the door, its tail curling. */
export function drawMice(g, sx, sy, t, n = 3) {
  for (let i = 0; i < Math.min(4, n); i++) {
    const a = t / (520 + i * 90) + i * 2.1, r = 9 + 3 * Math.sin(t / 700 + i), x = sx + Math.cos(a) * r, y = sy + 4 + Math.sin(a) * r * 0.5, d = -Math.sin(a) > 0 ? 1 : -1;
    oval(g, x, y, 2.2, 1.3, '#7d7468'); oval(g, x + 1.9 * d, y - 0.5, 1.2, 1, '#8c8377'); oval(g, x + 1.5 * d, y - 1.4, 0.6, 0.6, '#b0a497');
    line(g, [x - 2 * d, y, x - 4.5 * d, y - 0.8 + Math.sin(t / 150 + i)], '#6a6258', 0.6);
  }
}
export function drawCat(g, sx, sy, t) {
  oval(g, sx, sy + 1, 4.5, 1.6, 'rgba(0,0,0,.2)');
  oval(g, sx, sy - 3, 3.6, 3.8, '#c98a4a'); oval(g, sx + 0.6, sy - 8, 2.8, 2.5, '#c98a4a');
  poly(g, [sx - 1.6, sy - 9.4, sx - 1.2, sy - 12, sx + 0.2, sy - 10], '#a66a32'); poly(g, [sx + 1.2, sy - 10, sx + 2.4, sy - 12.2, sx + 2.8, sy - 9.4], '#a66a32');
  oval(g, sx - 0.3, sy - 8.3, 0.5, 0.5, '#2a241c'); oval(g, sx + 1.6, sy - 8.3, 0.5, 0.5, '#2a241c');
  g.strokeStyle = '#c98a4a'; g.lineWidth = 1.4; g.lineCap = 'round'; g.beginPath(); g.moveTo(sx - 3, sy - 1); g.quadraticCurveTo(sx - 7, sy - 1 + Math.sin(t / 600) * 2, sx - 6, sy - 6); g.stroke();
}
/* What the town keeps of an incident: the star-stone that fell from the sky, glowing softly; what an old map led to. */
export function drawTreasure(g, sx, sy, kind, t, night = false) {
  if (kind === 'star') {
    const glow = 0.55 + 0.25 * Math.sin(t / 700);
    const r = g.createRadialGradient(sx, sy - 4, 0, sx, sy - 4, night ? 22 : 12);
    r.addColorStop(0, `rgba(190,225,255,${(night ? 0.55 : 0.3) * glow})`); r.addColorStop(1, 'rgba(190,225,255,0)');
    g.fillStyle = r; g.beginPath(); g.arc(sx, sy - 4, night ? 22 : 12, 0, 7); g.fill();
    oval(g, sx, sy, 5, 2, 'rgba(0,0,0,.2)');
    poly(g, [sx - 4, sy, sx - 2.5, sy - 5.5, sx + 1, sy - 7, sx + 4, sy - 4, sx + 3, sy], '#7f93ad'); poly(g, [sx - 2.5, sy - 5.5, sx + 1, sy - 7, sx + 0.5, sy - 3.5], '#c9dcf2');
    for (let i = 0; i < 3; i++) { const f = ((t / 1100) + i / 3) % 1; oval(g, sx - 4 + i * 4, sy - 8 - f * 6, 0.9 * (1 - f) + 0.2, 0.9 * (1 - f) + 0.2, `rgba(235,245,255,${0.9 * (1 - f)})`); }
    return;
  }
  oval(g, sx, sy + 1, 6, 2.2, 'rgba(0,0,0,.2)');                        // an old thing on a flat stone, a glint of metal
  poly(g, [sx - 5, sy, sx - 4, sy - 2.5, sx + 4, sy - 2.5, sx + 5, sy], '#8e8b83');
  oval(g, sx, sy - 5, 2.8, 3, '#a8873e'); oval(g, sx, sy - 7.5, 1.5, 1, '#c9a84f'); oval(g, sx + 0.8, sy - 6, 0.6, 0.6, 'rgba(255,250,220,.9)');
}
/* Where a wolf's eye is on the picture, for the light that is put there after dark (the same geometry as drawWolf). */
/* A dog: sandy, with a white chest and a dark ear. It trots at someone's heels, stands and wags its tail, or lies
   curled up asleep at a door (`o.asleep`). */
export function drawDog(g, sx, sy, o = {}) {
  const t = o.t || 0, dir = o.dir || 1, step = o.walking ? Math.sin(o.stride != null ? o.stride : t / 80) : 0, fur = '#b9844c', dark = '#7d5632', pale = '#f3e9d6';
  g.save(); g.translate(sx, sy);
  oval(g, 0, 1, 8, 3, 'rgba(0,0,0,.2)');
  if (o.asleep) {                      // curled up, its nose on its paws
    oval(g, 0, -2.6, 7.2, 3.6, fur); oval(g, -1 * dir, -1.6, 4.8, 2.1, pale);
    oval(g, 5.2 * dir, -2.2, 2.9, 2.4, fur); oval(g, 4.2 * dir, -3.9, 1.6, 1.3, dark);
    line(g, [-6.5 * dir, -2, -3 * dir, -0.3], fur, 1.8);
    g.restore(); return;
  }
  const bob = o.walking ? Math.abs(step) * 0.8 : 0, y = -6.5 - bob, wag = Math.sin(t / (o.walking ? 90 : 140)) * (o.walking ? 1.2 : 2.6);
  for (const [dx, k] of [[-4, 1], [-2.2, -1], [2.4, 1], [4.2, -1]]) line(g, [dx, -3.2, dx + (o.walking ? step * k * 1.7 : 0), 0.4], dark, 1.5);       // legs
  oval(g, 0, y, 6.4, 3.3, fur); oval(g, 3.4 * dir, y + 1, 2.7, 2.1, pale);                                    // the body, and its white chest
  line(g, [-6 * dir, y - 0.6, -8.4 * dir, y - 4 + wag], fur, 1.7);                                            // the tail, wagging
  const hx = 6.6 * dir, hy = y - 2.6;
  oval(g, hx, hy, 3.3, 3, fur); poly(g, [hx + 1.4 * dir, hy - 0.7, hx + 5 * dir, hy + 0.6, hx + 1.4 * dir, hy + 1.8], fur); oval(g, hx + 4.7 * dir, hy + 0.5, 0.9, 0.8, '#2a2420');      // head, snout, nose
  poly(g, [hx - 1.6 * dir, hy - 2, hx - 0.4 * dir, hy - 4.4, hx + 0.8 * dir, hy - 2], dark);                  // an ear
  oval(g, hx + 1.2 * dir, hy - 0.6, 0.6, 0.7, '#1d1a17');
  g.restore();
}
export function wolfEye(sx, sy, dir = 1, k = 1) { return [sx + 13.6 * dir * k, sy - 15 * k]; }

/* A deer at the forest's edge: brown, on long legs, with a white tail. `o`: {t, dir, pose ('graze' | 'alert' | 'run'), stride, stag}. */
export function drawDeer(g, sx, sy, o = {}) {
  const t = o.t || 0, dir = o.dir || 1, run = o.pose === 'run', step = run ? Math.sin(o.stride != null ? o.stride : t / 60) : 0, hide = '#a8794a', dark = '#7d5632', pale = '#e2cfae';
  g.save(); g.translate(sx, sy - (run ? Math.abs(step) * 3 : 0));
  oval(g, 0, 1 + (run ? Math.abs(step) * 3 : 0), 11, 3.6, 'rgba(0,0,0,.2)');
  for (const [dx, k] of [[-6.5, 1], [-4, -1], [4.2, 1], [6.6, -1]]) line(g, [dx, -8, dx + (run ? step * k * 4 : 0), 0.4], dark, 1.5);
  const y = -12;
  oval(g, 0, y, 9.5, 4.4, hide); oval(g, 0.5 * dir, y + 2, 7, 2.2, pale); oval(g, -8.6 * dir, y - 1.6, 2.2, 2.6, '#f6f1e4');              // body, belly, the white tail
  const down = o.pose === 'graze' && Math.sin(t / 2100) > -0.2;
  const nx = 8 * dir, [hx, hy] = down ? [14 * dir, y + 8] : [12.5 * dir, y - 10.5];
  g.strokeStyle = hide; g.lineWidth = 3.4; g.lineCap = 'round'; g.beginPath(); g.moveTo(nx, y - 1.5); g.lineTo(hx - 1.6 * dir, hy + (down ? -2 : 2.4)); g.stroke();      // the neck
  oval(g, hx, hy, 3.1, 2.5, hide); poly(g, [hx + 1 * dir, hy - 1.4, hx + 5.6 * dir, hy + 0.5, hx + 1 * dir, hy + 1.7], hide); oval(g, hx + 5.2 * dir, hy + 0.5, 0.8, 0.7, '#3a2a1c');
  for (const e of [-1, 1]) poly(g, [hx - 2 * dir + e, hy - 1.6, hx - 3.6 * dir + e * 1.6, hy - 5.4, hx - 0.6 * dir + e, hy - 2.2], dark);                             // ears
  if (o.stag && !down) for (const e of [-1, 1]) { line(g, [hx - 1 * dir, hy - 2.4, hx - 1.4 * dir + e * 2.2, hy - 8.5, hx - 0.4 * dir + e * 3.8, hy - 11.5], '#d8c7a6', 1.1); line(g, [hx - 1.3 * dir + e * 1.9, hy - 7.2, hx + 0.8 * dir + e * 2.6, hy - 9.4], '#d8c7a6', 1); }
  oval(g, hx + 1.4 * dir, hy - 0.5, 0.7, 0.8, '#1d1a17');
  g.restore();
}

/* A bird on the wing, seen from below and far off: two strokes that beat. `k`: how big, `phase`: where its wings are. */
export function drawBird(g, x, y, t, phase = 0, k = 1, col = 'rgba(40,44,52,.82)') {
  const flap = Math.sin(t / 95 + phase), w = 4.6 * k, lift = (1.2 + flap * 2.4) * k;
  g.strokeStyle = col; g.lineWidth = 1.25 * k; g.lineCap = 'round'; g.lineJoin = 'round';
  g.beginPath(); g.moveTo(x - w, y - lift); g.quadraticCurveTo(x - w * 0.45, y - lift * 0.2 - 0.8 * k, x, y); g.quadraticCurveTo(x + w * 0.45, y - lift * 0.2 - 0.8 * k, x + w, y - lift); g.stroke();
}

/* One tile of a bridge's planks, over the water. `d`: {along: [dx, dy] (the way it runs), k: how much of this tile
   is built (0 to 1: first the posts go into the water, then the planks are laid from the near end), snow}. */
export function drawDeck(g, x, y, d, L = SUMMER) {
  if (d.k <= 0) return;
  const [sx, sy] = iso(x, y), K = Object.assign(kit(g, sx, sy), {g}), [ax, ay] = d.along, z = 3, wide = 0.2;
  const at = (s, w, h = z) => K.P(ax * s + ay * w, ay * s + ax * w, h);       // s: along the bridge (-0.5 to 0.5), w: across it
  const posts = clamp(d.k / 0.4), planks = clamp((d.k - 0.4) / 0.6);
  for (const w of [-wide, wide]) for (const s of [-0.25, 0.25]) line(g, [...at(s, w, -4), ...at(s, w, -4 + (z + 4) * posts)], '#5d4127', 2.6);      // posts down into the water
  if (planks <= 0) return;
  const e = -0.5 + planks;
  K.quad([at(-0.5, -wide), at(e, -wide), at(e, wide), at(-0.5, wide)], '#b58d5c');
  K.quad([at(-0.5, wide), at(e, wide), at(e, wide, z - 2.2), at(-0.5, wide, z - 2.2)], '#8a6640');
  for (let s = -0.5 + 0.125; s < e - 0.01; s += 0.125) line(g, [...at(s, -wide), ...at(s, wide)], 'rgba(90,62,34,.55)', 0.9);                       // plank by plank
  if (L.snow > 0.15) K.quad([at(-0.5, -wide * 0.8), at(e, -wide * 0.8), at(e, wide * 0.8), at(-0.5, wide * 0.8)], `rgba(243,246,250,${Math.min(0.8, L.snow)})`);
  if (planks >= 1) for (const w of [-wide, wide]) {                           // a rail on either side
    for (const s of [-0.5, 0, 0.5]) line(g, [...at(s, w), ...at(s, w, z + 7)], '#6b4a2b', 1.8);
    line(g, [...at(-0.5, w, z + 6.4), ...at(0.5, w, z + 6.4)], '#7a5636', 1.6);
  }
}
/* One tile of the town's wall. `q`: {kind: 'wall' | 'gate' | 'tower', along: 'x' | 'y' (the way the wall runs here), k: how
   far it is built (0: only marked out; 1: it stands), begun, hue (of whoever marked the wall out, for the towers' flags)}. */
export function drawWallTile(g, x, y, q, env) {
  const [sx, sy] = iso(x, y), K = Object.assign(kit(g, sx, sy), {g}), x_ = q.along === 'x', k = q.k, stone = '#a8a49a', dark = '#8f8b82';
  const box = (u, v, a, b, h, c, z0 = 0) => { const [px, py] = x_ ? K.P(u, v, z0) : K.P(v, u, z0), C = kit(g, px, py); C.box(x_ ? a : b, x_ ? b : a, h, c); };      // a and u along the wall, b and v across it
  const snow = (a, b, z) => { if (env.snow > 0.15 && k >= 1) { const A = x_ ? a : b, B = x_ ? b : a; K.quad([K.P(-A, -B, z), K.P(A, -B, z), K.P(A, B, z), K.P(-A, B, z)], `rgba(243,246,250,${Math.min(0.9, env.snow)})`); } };
  if (k <= 0) {                        // marked out: stakes and a string along the line; where work has begun, the first stones lie ready
    const e = x_ ? [[-0.5, 0], [0.5, 0]] : [[0, -0.5], [0, 0.5]];
    line(g, [...K.P(e[0][0], e[0][1], 4), ...K.P(e[1][0], e[1][1], 4)], `rgba(250,244,220,${q.begun ? 0.9 : 0.5})`, 1);
    K.pole(e[0][0] * 0.9, e[0][1] * 0.9, 5, '#7a5a3a', 1.8);
    if (q.begun) { rock(K, 0.1, 0.18); rock(K, -0.12, 0.22, 0.8); rock(K, 0.02, 0.27, 0.9); }
    return;
  }
  oval(g, sx, sy + 3, 30, 10, 'rgba(0,0,0,.12)');
  if (q.kind === 'tower') {
    const H = 34 * k;
    K.box(0.3, 0.3, H, dark);
    if (k > 0.5) { K.onLeft(0.3, -0.05, 0.05, H * 0.45, H * 0.45 + 6, '#3f3b36'); K.onRight(0.3, -0.05, 0.05, H * 0.45, H * 0.45 + 6, '#3f3b36'); }      // arrow slits
    if (k >= 1) {
      for (const [u, v] of [[-0.24, -0.24], [0.24, -0.24], [-0.24, 0.24], [0.24, 0.24]]) { const [px, py] = K.P(u, v, H); kit(g, px, py).box(0.07, 0.07, 4.5, stone); }
      snow(0.3, 0.3, H);
      const [fx, fy] = K.P(0, 0, H + 4), wave = Math.sin(env.t / 260 + x) * 1.6;
      line(g, [fx, fy, fx, fy - 17], '#6b4a2b', 1.7);
      poly(g, [fx, fy - 17, fx + 11, fy - 14.2 + wave, fx, fy - 11], (env.laws && FLAGS[env.laws.flag]) || `hsl(${q.hue == null ? 40 : q.hue} 68% 56%)`);
      if (env.night) { K.onLeft(0.3, -0.05, 0.05, H * 0.45, H * 0.45 + 6, '#ffd76a'); K.onRight(0.3, -0.05, 0.05, H * 0.45, H * 0.45 + 6, '#ffd76a'); }      // a watch light
    } else scaffoldAt(K, 0.33, 0.33, H + 5);
    return;
  }
  if (q.kind === 'gate') {             // two stout posts, an arch over the way, the leaves of the gate standing open
    const H = 24 * k;
    box(-0.36, 0, 0.14, 0.17, H, dark); box(0.36, 0, 0.14, 0.17, H, dark);
    if (k >= 0.75) {
      box(0, 0, 0.5, 0.17, 6.5, stone, 17.5);
      if (k >= 1) {
        for (const u of [-0.4, -0.14, 0.14, 0.4]) box(u, 0, 0.065, 0.17, 3.6, stone, 24);
        const leaf = (u, swing) => { const p0 = x_ ? K.P(u, 0.17, 0) : K.P(0.17, u, 0), p1 = x_ ? K.P(u + swing * 0.06, 0.4, 0) : K.P(0.4, u + swing * 0.06, 0); K.quad([p0, p1, [p1[0], p1[1] - 15], [p0[0], p0[1] - 15]], '#7a5636', '#5a3f26', 1); };
        leaf(-0.22, -1); leaf(0.22, 1);
        snow(0.5, 0.17, 27.6);
        if (env.night) { const [lx, ly] = x_ ? K.P(-0.36, 0.19, 13) : K.P(0.19, -0.36, 13); oval(g, lx, ly, 2.2, 2.6, '#ffd76a'); oval(g, lx, ly + 4, 15, 8, 'rgba(255,205,110,.2)'); }
      }
    }
    if (k < 1) scaffoldAt(K, x_ ? 0.52 : 0.2, x_ ? 0.2 : 0.52, H + 5);
    return;
  }
  const H = 19 * k;                    // a stretch of wall, with its battlements once it stands
  box(0, 0, 0.5, 0.14, H, stone);
  if (k >= 1) { for (const u of [-0.375, -0.125, 0.125, 0.375]) box(u, 0, 0.066, 0.14, 4, stone, 19); snow(0.5, 0.14, 19); }
  else scaffoldAt(K, x_ ? 0.52 : 0.17, x_ ? 0.17 : 0.52, H + 5);
}
function scaffoldAt(K, a, b, h) {
  for (const [u, v] of [[-a, b], [a, b], [a, -b]]) K.pole(u, v, h, '#8a6a45', 1.6);
  line(K.g, [...K.P(-a, b, h * 0.6), ...K.P(a, b, h * 0.6), ...K.P(a, -b, h * 0.6)], '#8a6a45', 1.4);
}

function drawField(g, b, env) {
  const [sx, sy] = iso(b.x, b.y), K = Object.assign(kit(g, sx, sy), {g});
  const till = b.done ? 1 : clamp(b.p / 0.9), e = 0.46;
  if (!b.done) marked(K, e, e, env.hue, env.cost, b.need, env.t);
  if (till > 0) K.quad([K.P(-e, -e), K.P(-e + 2 * e * till, -e), K.P(-e + 2 * e * till, e), K.P(-e, e)], '#7b5a36');
  if (b.done && env.snow > 0.15) K.quad([K.P(-e, -e), K.P(e, -e), K.P(e, e), K.P(-e, e)], `rgba(243,246,250,${Math.min(0.85, env.snow)})`);
  const rows = 5;
  for (let i = 0; i < rows; i++) {
    const v = -e + (i + 0.5) * 2 * e / rows;
    if (till > 0) line(g, [...K.P(-e + 0.04, v), ...K.P(-e + 2 * e * till - 0.04, v)], '#684a2b', 1.4);
    if (!b.done || (!b.ready && !b.grow)) continue;
    for (let j = 0; j < 6; j++) {
      const [px, py] = K.P(-e + 0.1 + j * (2 * e - 0.2) / 5, v), gr = b.ready ? 1 : b.grow;
      if (b.ready) { line(g, [px, py, px, py - 6], '#b99a2e', 1.4); oval(g, px, py - 7, 1.9, 3, '#e8c84a'); }
      else { line(g, [px, py, px, py - 1.5 - 4 * gr], '#4f9440', 1.4); if (gr > 0.4) oval(g, px + 1.4, py - 3 - 3 * gr, 1.6, 1, '#62ad4c'); }
    }
  }
}

/* A building at its place. `env`: {t (ms, for what moves), night, hue (its founder's colour), cost (what its kind takes)}.
   Returns nothing; a site that isn't finished also shows how far it is. */
export function drawBuilding(g, b, env) {
  if (b.kind === 'field') return drawField(g, b, env);
  const [sx, sy] = iso(b.x, b.y), K = Object.assign(kit(g, sx, sy), {g}), model = MODELS[b.kind];
  const k = b.done ? 1 : b.p, wait = !b.done && Object.keys(b.need || {}).length > 0;
  if (!model) { K.box(0.3, 0.3, 14, '#999999'); return; }
  K.shadow(b.kind === 'well' || b.kind === 'monument' || b.kind === 'shrine' ? 0.3 : 0.44, b.done ? 0.17 : 0.1);
  const dims = DIMS[b.kind];
  if (!b.done) marked(K, dims[0] + 0.05, dims[1] + 0.05, env.hue, b.cost || env.cost, b.need, env.t);
  if (b.done || (!wait && k > 0)) {
    model(K, Math.max(k, b.done ? 1 : 0.04), b, env);
    const great = GREAT[b.kind];
    if (!b.done && great) scaffold(K, dims[0], dims[1], great[0] + 2);                             // a great work: its scaffold stands as high as the stage that is going up
    else if (!b.done && !['meeting_place', 'well', 'bridge', 'jetty', 'quarry'].includes(b.kind)) scaffold(K, dims[0], dims[1], dims[2] * 0.62);
    if (b.done && b.up && great) scaffold(K, dims[0], dims[1], great[Math.min(2, b.level || 1)] + 2);
    else if (b.done && b.up) scaffold(K, dims[0], dims[1], (b.level === 2 ? 40 : dims[2]) * 0.72);      // a house that is being raised
  }
  if (b.done && env.scorched) for (const [u, v, z, r] of [[-0.12, dims[1], dims[2] * 0.62, 5], [0.1, dims[1], dims[2] * 0.4, 4], [dims[0], 0.08, dims[2] * 0.55, 4.5]]) {      // soot where the fire licked up the walls
    const [x, y] = K.P(u, v, z); oval(g, x, y, r * 1.3, r, `rgba(40,30,26,${0.42 * env.scorched})`);
  }
  if (b.mend) {                                                    // the flood has damaged it: planks lie ready, and a rope with a red rag says to keep off
    log(K, -0.2, 0.26); log(K, -0.14, 0.32, 3);
    const [x0, y0] = K.P(0.2, -0.22, 0), [x1, y1] = K.P(0.2, 0.22, 0);
    line(g, [x0, y0, x0, y0 - 10], '#7a5a3a', 1.4); line(g, [x1, y1, x1, y1 - 10], '#7a5a3a', 1.4); line(g, [x0, y0 - 8, (x0 + x1) / 2, (y0 + y1) / 2 - 6, x1, y1 - 8], '#d8cfb6', 0.9);
    poly(g, [(x0 + x1) / 2, (y0 + y1) / 2 - 6, (x0 + x1) / 2 + 3, (y0 + y1) / 2 - 3, (x0 + x1) / 2 - 1, (y0 + y1) / 2 - 2], '#c9452f');
  }
}

/* A building on fire: flames over its roof that grow with the heat, sparks, and a column of smoke. `heat` 0 to 1. */
export function drawFlames(g, b, t, heat) {
  const [sx, sy] = iso(b.x, b.y), top = (DIMS[b.kind] || [0, 0, 20])[2], n = 3 + Math.round(4 * heat);
  for (let i = 0; i < 5; i++) {                                    // the smoke, drifting up and off
    const f = ((t / 2600) + i / 5) % 1;
    oval(g, sx - 4 + f * 26 + Math.sin(t / 900 + i) * 3, sy - top - 18 - f * 70, 9 + f * 16, 6 + f * 10, `rgba(70,64,62,${0.42 * (1 - f) * (0.4 + heat)})`);
  }
  oval(g, sx, sy - top * 0.5, 40 * (0.5 + heat), 26 * (0.5 + heat), `rgba(255,150,60,${0.14 + 0.12 * heat})`);
  for (let i = 0; i < n; i++) {
    const u = (i / Math.max(1, n - 1) - 0.5) * 30, h = (10 + 16 * heat) * (0.7 + 0.3 * Math.sin(t / 90 + i * 1.7)), x = sx + u * 0.9, y = sy - top + 4 + Math.abs(u) * 0.25;
    poly(g, [x - 5, y, x - 1.5, y - h, x + 1, y - h * 0.55, x + 5, y], '#f08a2c'); poly(g, [x - 2.5, y, x, y - h * 0.62, x + 2.5, y], '#ffd76a');
  }
  for (let i = 0; i < 4; i++) { const f = ((t / 700) + i / 4) % 1; oval(g, sx + Math.sin(t / 300 + i * 2.1) * 12, sy - top - 14 - f * 30, 1.4 * (1 - f), 1.4 * (1 - f), '#ffd76a'); }
}

/* What gathers round a home with time, and with who lives there: a woodpile, a bench by the door, flower boxes while
   things are in flower, pumpkins in autumn, a snowman where a child lives, and something of the trade the one who
   lives there is known for (nets, an anvil, yarn, a sheaf, a chopping block, a dressed stone, a sawhorse, a crook).
   On the page only: which home gets what follows from the building's own number, the days it has stood and its
   people (`env.home`: {age, trade, child}); nothing of it is kept with the world. Returns what it drew. */
const numberOf = s => { let h = 7; for (const ch of String(s)) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return h; };
const BLOOM = ['#f2c94c', '#e86a8a', '#ffffff', '#c084e8', '#f08a4b'];
const SIGNS = {
  fish(K, g, t) {              // nets hung to dry between two poles, and a fish on a string
    K.pole(-0.05, 0, 13, '#7a5a3a', 1.6); K.pole(0.09, 0, 13, '#7a5a3a', 1.6);
    const [x0, y0] = K.P(-0.05, 0, 13), [x1, y1] = K.P(0.09, 0, 13), sway = Math.sin(t / 900) * 0.6;
    for (let i = 0; i <= 4; i++) { const f = i / 4; line(g, [x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, x0 + (x1 - x0) * f + sway, y0 + (y1 - y0) * f + 8 - Math.abs(f - 0.5) * 4], 'rgba(235,235,225,.85)', 0.7); }
    for (const z of [3, 6]) line(g, [x0 + sway * z / 8, y0 + z, x1 + sway * z / 8, y1 + z], 'rgba(235,235,225,.8)', 0.7);
    const [fx, fy] = K.P(0.09, 0, 9); oval(g, fx + 2.6, fy + 2, 2.6, 1.2, '#9fb4c4'); poly(g, [fx + 4.8, fy + 2, fx + 6.6, fy + 0.8, fx + 6.6, fy + 3.2], '#9fb4c4');
  },
  smith(K) { K.box(0.035, 0.03, 4, '#5d4a35'); K.box(0.06, 0.035, 2.6, '#3d3d42', 4); },
  weave(K, g) { const [x, y] = K.P(0, 0); oval(g, x, y - 1, 6, 3.6, '#a07a3c'); oval(g, x, y - 2.4, 5, 2.6, '#7a5a2a'); for (const [dx, dy, c] of [[-2.2, -3.6, '#d9534f'], [1.8, -4, '#4f8fd9'], [-0.2, -5.6, '#e3b23c']]) oval(g, x + dx, y + dy, 2.1, 2, c); },
  farm(K, g) { const [x, y] = K.P(0, 0); for (const dx of [-3, -1.5, 0, 1.5, 3]) line(g, [x + dx * 0.4, y, x + dx, y - 12], '#d9b84a', 1.4); line(g, [x - 2.4, y - 5, x + 2.4, y - 5], '#8a6a2a', 1.4); for (const dx of [-3, 0, 3]) oval(g, x + dx, y - 12.6, 1.2, 1.9, '#e6c95a'); },
  wood(K, g) { const [x, y] = K.P(0, 0); oval(g, x, y, 5.5, 2.8, '#6b4a2b'); g.fillStyle = '#7a5636'; g.fillRect(x - 5.5, y - 5, 11, 5); oval(g, x, y - 5, 5.5, 2.8, '#c9a878'); line(g, [x + 1, y - 5.6, x + 7, y - 13], '#6b4a2b', 1.5); poly(g, [x - 0.6, y - 4.4, x + 2.8, y - 7.4, x + 4, y - 5.4, x + 1, y - 3.4], '#8f8c85'); },
  stone(K, g) { K.box(0.06, 0.045, 5, '#b9b6ad'); const [x, y] = K.P(0.1, 0.03); poly(g, [x - 3, y, x - 2, y - 3, x + 2, y - 3.4, x + 3, y - 0.6, x + 1.4, y + 1], '#96938b'); },
  build(K, g) { const P = K.P; for (const u of [-0.07, 0.07]) { line(g, [...P(u - 0.02, -0.03), ...P(u, 0, 6), ...P(u + 0.02, 0.03)], '#8a6a45', 1.3); } line(g, [...P(-0.1, 0, 6), ...P(0.1, 0, 6)], '#8a6a45', 1.6); K.quad([P(-0.12, -0.02, 6.6), P(0.12, -0.02, 6.6), P(0.12, 0.02, 6.6), P(-0.12, 0.02, 6.6)], '#d9b98a'); },
  herd(K, g) { const [x, y] = K.P(0, 0); line(g, [x, y, x + 3, y - 15], '#7a5a3a', 1.5); g.strokeStyle = '#7a5a3a'; g.lineWidth = 1.5; g.lineCap = 'round'; g.beginPath(); g.arc(x + 5.2, y - 15.4, 2.3, Math.PI, Math.PI * 2.1); g.stroke(); oval(g, x - 3.4, y - 1.6, 2, 2.3, '#c9a84a'); },
};
export function drawPatina(g, b, env) {
  if (!b.done || (b.kind !== 'shelter' && b.kind !== 'house') || b.up) return [];
  const home = env.home || {}, [sx, sy] = iso(b.x, b.y), K = Object.assign(kit(g, sx, sy), {g}), [a, bb] = DIMS[b.kind], n = numberOf(b.id), age = home.age || 0, t = env.t || 0;
  const parts = share(env.L || SUMMER), snow = env.snow > 0.15 ? Math.min(0.9, env.snow) : 0, garden = b.kind === 'house' && (b.level || 1) >= 3, out = [];
  const at = (u, v, z = 0) => { const [x, y] = K.P(u, v, z); return Object.assign(kit(g, x, y), {g}); };
  const green = (parts.spring || 0) + (parts.summer || 0);
  if (age >= 2 && green > 0.4 && n % 2 === 0 && !(env.laws && env.laws.flowers)) {      // flower boxes under the windows, while things are in flower (a town that keeps flowers at every window has them anyway)
    const wins = b.kind === 'house' ? houseLook(b, env).wins.map(([u0, u1]) => [u0, u1, 3.9]) : [[-0.14, 0.02, 4.7]];
    for (const [u0, u1, z] of wins) {
      K.onLeft(bb + 0.004, u0 - 0.012, u1 + 0.012, z, z + 1.5, '#8f6a45', '#5f4326');
      for (let i = 0; i < 3; i++) { const [x, y] = K.P(u0 + (u1 - u0) * (i + 0.5) / 3, bb + 0.012, z + 2.3); oval(g, x, y, 1.4, 1.3, BLOOM[(n + i + Math.round(u0 * 10)) % BLOOM.length]); }
    }
    out.push('flowers');
  }
  if (age >= 1 && n % 4 !== 0) {                                 // a woodpile against the wall: higher towards winter
    // (logs stacked against the wall, seen end-on: a row of three and two on top; a second stack beside it towards winter)
    const more = (parts.autumn || 0) + (parts.winter || 0) > 0.5, along = garden ? [0, 1] : [1, 0], [u0, v0] = garden ? [a + 0.035, -bb - 0.02] : [-a - 0.03, bb + 0.035];
    const end = (i, z) => { const [x, y] = K.P(u0 + along[0] * i * 0.118, v0 + along[1] * i * 0.118, z); oval(g, x, y - 2, 2.5, 2.5, '#6b4a2b'); oval(g, x, y - 2, 1.75, 1.75, '#d9b98a'); oval(g, x, y - 2, 0.6, 0.6, '#b08a5a'); };
    const rows = more ? [[0, 1, 2, 3], [0.5, 1.5, 2.5], [1, 2]] : [[0, 1, 2], [0.5, 1.5]];
    rows.forEach((row, level) => row.forEach(i => end(i, level * 3.5)));
    if (snow) rows[rows.length - 1].forEach(i => { const [x, y] = K.P(u0 + along[0] * i * 0.118, v0 + along[1] * i * 0.118, (rows.length - 1) * 3.5 + 4.4); oval(g, x, y, 2.8, 1.2, `rgba(243,246,250,${snow})`); });
    out.push('woodpile');
  }
  if (age >= 3 && n % 3 !== 1) {                                 // a bench by the door
    const C = at(a + 0.08, 0.17);
    C.box(0.022, 0.075, 1, '#a57c4c', 2.6); for (const v of [-0.06, 0.06]) { const [x, y] = C.P(0, v); g.fillStyle = '#6b4a2b'; g.fillRect(x - 0.9, y - 2.6, 1.8, 2.8); }
    if (snow) { const [x, y] = C.P(0, 0, 3.8); oval(g, x, y, 4.5, 1.6, `rgba(243,246,250,${snow})`); }
    out.push('bench');
  }
  if ((parts.autumn || 0) > 0.5 && age >= 1 && (home.trade === 'farm' || n % 3 === 1)) {       // pumpkins before the house in autumn
    const [u, v] = garden ? [a + 0.1, 0.02] : [0.03, bb + 0.11];
    for (const [du, dv, r] of [[0, 0, 3.4], [0.07, 0.02, 2.6], [-0.05, 0.04, 2.2]]) { const [x, y] = K.P(u + du, v + dv); oval(g, x, y - r * 0.6, r, r * 0.78, '#e2812a'); oval(g, x - r * 0.3, y - r * 0.8, r * 0.3, r * 0.5, '#f09a3e'); line(g, [x, y - r * 1.3, x + 0.8, y - r * 1.75], '#5a7a3a', 1.1); }
    out.push('pumpkins');
  }
  if ((parts.winter || 0) > 0.5 && env.snow > 0.35 && home.child) {                           // a snowman where a child lives
    const [x, y] = K.P(a + 0.13, bb + 0.1);
    oval(g, x, y + 1, 6, 2.4, 'rgba(0,0,0,.12)'); oval(g, x, y - 3.5, 5, 4.6, '#f3f6fa'); oval(g, x, y - 10, 3.8, 3.5, '#f7f9fc'); oval(g, x, y - 15, 2.8, 2.6, '#fbfcfe');
    oval(g, x - 1, y - 15.5, 0.5, 0.5, '#2a2420'); oval(g, x + 1, y - 15.5, 0.5, 0.5, '#2a2420'); poly(g, [x, y - 14.8, x + 3, y - 14.2, x, y - 14], '#e8842c');
    line(g, [x - 3.5, y - 10.5, x - 7.5, y - 13.5], '#6b4a2b', 1); line(g, [x + 3.5, y - 10.5, x + 7.5, y - 13], '#6b4a2b', 1);
    line(g, [x - 2.6, y - 12.6, x + 2.6, y - 12.6], `hsl(${b.hue == null ? 350 : b.hue} 62% 50%)`, 1.6);
    out.push('snowman');
  }
  if (home.trade && SIGNS[home.trade] && age >= 1) {             // and what the one who lives here is known for
    const C = at(...(garden ? [a + 0.11, -bb - 0.03] : [-a - 0.05, bb + 0.13]));
    SIGNS[home.trade](C, g, t);
    out.push(home.trade);
  }
  return out;
}

/* Wear (8.4; only in a world of 8.0 on, one with a look of its own): what the years do to a building that has walls,
   from the days it has stood (`env.age`) and its own number. Damp darkens the foot of its walls and moss gathers
   there; on one in three, ivy (or a creeper, red in autumn and bare in winter) climbs a corner, higher every week; a
   timber wall gets a mended board; and a workshop that has stood a while hangs out a sign of what is made there. On
   the page only: nothing of it is kept with the world. Returns what it drew. */
const WALLED = {house: 15, shelter: 17, store: 16, workshop: 18, weaver: 15, smithy: 17, healer: 15, lodge: 15, hut: 14, tavern: 26};
const TIMBER = new Set(['shelter', 'lodge', 'hut', 'healer']);
const TRADE_SIGN = {
  workshop(g, x, y) { poly(g, [x - 3, y + 1, x + 3, y - 1.2, x + 3, y + 0.6, x - 3, y + 2.8], '#c9ccd0'); for (let i = 0; i < 4; i++) line(g, [x - 2.4 + i * 1.5, y + 2.4 - i * 0.55, x - 2 + i * 1.5, y + 3.4 - i * 0.55], '#8a8d92', 0.7); line(g, [x + 3, y - 0.3, x + 4.4, y - 0.8], '#7a5636', 1.6); },      // a saw
  weaver(g, x, y) { g.fillStyle = '#4f7fc9'; g.fillRect(x - 1.6, y - 1.4, 3.2, 4.4); oval(g, x, y - 1.6, 2.6, 0.9, '#8a6238'); oval(g, x, y + 3.1, 2.6, 0.9, '#8a6238'); line(g, [x + 1.6, y + 1, x + 3.4, y + 2.8], '#4f7fc9', 0.6); },      // a spool of thread
  smithy(g, x, y) { g.strokeStyle = '#3d3d42'; g.lineWidth = 1.5; g.beginPath(); g.arc(x, y + 0.6, 2.4, Math.PI * 0.95, Math.PI * 2.05, true); g.stroke(); },                                                       // a horseshoe
  healer(g, x, y) { oval(g, x - 0.8, y + 0.5, 1.4, 2.6, '#4f8f45'); oval(g, x + 1.2, y + 0.9, 1.3, 2.2, '#5fa052'); line(g, [x, y + 3, x, y - 1.6], '#3b6b34', 0.6); },                                                    // herbs
  lodge(g, x, y) { line(g, [x - 3, y + 2, x + 3, y - 1.4], '#6b4a2b', 1); poly(g, [x + 3.6, y - 1.8, x + 1.6, y - 1.6, x + 2.8, y - 0.1], '#8f8c85'); line(g, [x - 3, y + 2, x - 3.6, y + 0.6], '#d9d4c4', 0.9); },               // an arrow
};
export function drawWear(g, b, env) {
  if (!b.done || b.up || !(env.world && env.world.roofs) || !(b.kind in WALLED)) return [];
  const [a, bb] = DIMS[b.kind], H = b.kind === 'house' && (b.level || 1) >= 3 ? 26 : WALLED[b.kind], age = env.age || 0, n = numberOf(b.id + 'wear');
  const [sx, sy] = iso(b.x, b.y), K = Object.assign(kit(g, sx, sy), {g}), out = [], parts = share(env.L || SUMMER);
  const wet = clamp((age - 3) / 30);
  if (wet > 0) {                                                // damp at the foot of the walls, and moss in it
    K.onLeft(bb + 0.002, -a, a, 0, 1.2 + 2.4 * wet, `rgba(46,58,34,${0.3 * wet})`); K.onRight(a + 0.002, -bb, bb, 0, 1.2 + 2.4 * wet, `rgba(46,58,34,${0.26 * wet})`);
    const tufts = Math.round(6 * wet);
    for (let i = 0; i < tufts; i++) {
      const f = (((n >>> (i * 2)) % 89) / 89 + i * 0.29) % 1, onL = i % 2 === 0, [x, y] = onL ? K.P(-a + 2 * a * f, bb + 0.01, 0.6) : K.P(a + 0.01, -bb + 2 * bb * f, 0.6);
      oval(g, x, y, 2 + (i % 3) * 0.6, 1.2, parts.winter > 0.5 ? 'rgba(70,92,58,.6)' : 'rgba(84,124,58,.72)');
    }
    out.push('damp');
  }
  if (n % 3 === 0 && age >= 6) {                                // ivy (or a creeper) up one corner
    const creeper = (n >>> 3) % 2 === 1, top = Math.min(H * 0.92, 3 + (age - 6) * 0.55), leftWall = (n >>> 4) % 2 === 0;
    const at = z => { const w = Math.sin(z * 0.55 + n % 7) * 0.012; return leftWall ? K.P(-a + 0.035 + w, bb + 0.006, z) : K.P(a + 0.006, -bb + 0.04 + w, z); };
    const bare = creeper && parts.winter > 0.5, red = creeper ? (parts.autumn || 0) : 0;
    const pts = []; for (let z = 0; z <= top; z += 1.5) pts.push(...at(z));
    line(g, pts, bare ? '#6a5240' : '#4d5a32', 0.9);
    if (!bare) for (let z = 1, i = 0; z <= top; z += 1.6, i++) {
      const [x, y] = at(z), side = i % 2 ? 1 : -1, spread = z > top * 0.55 ? 1 + (z - top * 0.55) / (top * 0.45 + 0.01) * 1.6 : 1;
      const c = red > 0.5 ? (i % 3 ? '#b84a2c' : '#d0702e') : creeper ? (i % 2 ? '#4f8a3c' : '#5f9a46') : (i % 2 ? '#2f5f32' : '#3e7038');
      oval(g, x + side * 1.6 * spread, y, 1.5, 1.1, c);
      if (spread > 1.6) oval(g, x - side * 1.2 * spread, y + 0.8, 1.3, 1, c);
    }
    out.push(creeper ? 'creeper' : 'ivy');
  }
  if (TIMBER.has(b.kind) && age >= 15 && n % 4 === 1) {         // a board mended, lighter than the rest
    const u = -a + 0.08 + ((n >>> 6) % 5) * 0.06;
    K.onLeft(bb + 0.003, u, u + 0.09, 3 + (n % 3), 5.2 + (n % 3), '#c9a878', 'rgba(90,64,40,.6)');
    for (const du of [0.012, 0.078]) { const [x, y] = K.P(u + du, bb + 0.004, 4.1 + (n % 3)); oval(g, x, y, 0.45, 0.45, '#3a2a1c'); }
    out.push('mended');
  }
  if (TRADE_SIGN[b.kind] && age >= 4) {                         // a sign hung out from the front corner, on an iron arm
    const z = Math.min(H - 2, 13), [x0, y0] = K.P(a - 0.04, bb + 0.004, z), [x1, y1] = K.P(a - 0.04, bb + 0.16, z), sway = Math.sin((env.t || 0) / 1100 + n) * 0.5;
    line(g, [x0, y0, x1, y1], '#3a3532', 1.2);
    const bx = x1 + 1 + sway, by = y1 + 1.5;
    line(g, [x1 + 3, y1 - 1.4, bx + 3, by - 1.4], '#3a3532', 0.6); line(g, [x1 - 1, y1 + 0.6, bx - 1, by + 0.6], '#3a3532', 0.6);
    poly(g, [bx + 4.5, by - 1.4, bx - 3.5, by + 1.2, bx - 3.5, by + 7.6, bx + 4.5, by + 5], '#d9b98a', '#6b4a2b', 0.8);
    TRADE_SIGN[b.kind](g, bx + 0.5, by + 2);
    out.push('sign');
  }
  return out;
}

/* Where a building's top is on the screen (for a progress bar, a name, a pointer): [x, y of its foot, its height]. */
export function buildingBox(b) {
  const [sx, sy] = iso(b.x, b.y);
  if (GREAT[b.kind]) return [sx, sy, GREAT[b.kind][b.done ? Math.min(2, (b.level || 1) - (b.up ? 0 : 1)) : 0]];       // (a great work is as high as the stage it has reached, or is at)
  return [sx, sy, (DIMS[b.kind] || [0, 0, 6])[2] + (b.kind === 'house' && b.level >= 3 ? 11 : 0)];
}
