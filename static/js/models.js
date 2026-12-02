/* What stands on the ground: tiles, what grows on them, and the buildings in every stage of being built.
   A building is drawn by a function that gets the tile's kit (iso.js) and `k`, how far it is built (0 to 1). */
import { TW, TH, iso, kit, oval, poly, line, shade } from './iso.js';

const LAND = {      // the colour of each kind of ground, season by season
  spring: {'.': [152, 202, 112], ',': [190, 160, 108], 'f': [114, 172, 98], '^': [170, 166, 158], '~': [96, 164, 216]},
  summer: {'.': [142, 190, 108], ',': [196, 168, 112], 'f': [104, 160, 92], '^': [170, 166, 158], '~': [92, 158, 212]},
  autumn: {'.': [180, 176, 104], ',': [186, 150, 100], 'f': [152, 142, 84], '^': [166, 160, 150], '~': [88, 146, 196]},
  winter: {'.': [186, 200, 180], ',': [180, 170, 152], 'f': [160, 180, 162], '^': [178, 180, 184], '~': [112, 160, 204]},
};
const SNOW = [241, 245, 250], ICE = [205, 226, 240];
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

/* The look of a moment, for everything that is drawn: {season, from (the one before), mix (how far the season has come
   in, 0 to 1), snow (how much lies, 0 to 1), wind (0 to 1), sky, rows (the land, to know a shore from open water)}. */
export function look(season = 'summer', o = {}) {
  const L = {season, from: o.from || BEFORE[season] || season, mix: o.mix == null ? 1 : Math.max(0, Math.min(1, o.mix)), snow: Math.max(0, Math.min(1, o.snow || 0)),
    wind: o.wind || 0, sky: o.sky || 'clear', rows: o.rows || null, ground: {}};
  for (const ch of Object.keys(LAND.summer)) {
    const c = mix3((LAND[L.from] || LAND.summer)[ch], (LAND[season] || LAND.summer)[ch], L.mix);
    L.ground[ch] = ch === '~' ? c : mix3(c, SNOW, L.snow * 0.92);
  }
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
/* A campfire where the town gathers before it has a meeting place: a few logs, and the fire. */
export function drawCampfire(g, tx, ty, t) {
  const [x, y] = iso(tx, ty);
  line(g, [x - 8, y + 2, x + 7, y - 1], '#6b4a2b', 3.2); line(g, [x - 7, y - 2, x + 8, y + 2.5], '#7a5636', 3.2);
  fire(g, x, y, t, 1.3, true);
}

const DIMS = {shelter: [0.34, 0.3, 31], store: [0.36, 0.36, 19], workshop: [0.36, 0.32, 28], well: [0.24, 0.24, 30], meeting_place: [0.4, 0.4, 14], monument: [0.22, 0.22, 46],
  weaver: [0.33, 0.29, 29], kiln: [0.28, 0.28, 28], smithy: [0.36, 0.31, 30], house: [0.3, 0.26, 30], bridge: [0.3, 0.3, 14], pen: [0.4, 0.4, 15],
  jetty: [0.3, 0.3, 14], lodge: [0.34, 0.3, 29], quarry: [0.38, 0.36, 26]};   // half length along x and y (tiles), height (px)
const ROOFS = ['#a4503c', '#8a6a3a', '#5f7f58', '#b0683a'];      // shelters differ a little, by where they stand
const clamp = v => Math.max(0, Math.min(1, v));

export function drawTile(g, x, y, ch, t, L = SUMMER) {
  const [sx, sy] = iso(x, y), n = grain(x, y), parts = share(L);
  let c = L.ground[ch] || L.ground['.'];
  if (ch === '~') {
    const winter = parts.winter || 0;
    if (winter > 0.3 && L.rows) {         // in winter the water freezes along its shores
      const R = L.rows, land = (R[y] && (R[y][x - 1] || '~') !== '~') || (R[y] && (R[y][x + 1] || '~') !== '~') || (R[y - 1] && R[y - 1][x] !== '~') || (R[y + 1] && R[y + 1][x] !== '~');
      if (land) c = mix3(c, ICE, Math.min(1, (winter - 0.3) * 1.4) * (0.55 + 0.4 * L.snow));
    }
    const wave = Math.sin(t / 900 + x * 0.9 + y * 0.6) * (9 - 5 * winter);
    c = [c[0] + wave, c[1] + wave, c[2] + wave / 2];
  }
  poly(g, [sx, sy - TH / 2 - 0.6, sx + TW / 2 + 0.6, sy, sx, sy + TH / 2 + 0.6, sx - TW / 2 - 0.6, sy], `rgb(${c[0] + n | 0},${c[1] + n | 0},${c[2] + n | 0})`);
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
export function nodeLook(x, y, kind, stock) {
  if (!stock) return '0';
  if (kind === 'tree') { const n = grain(x, y); return `1.${((n + 6) * 7 + x) % 4}.${(n + 6) % 3 === 0 ? 1 : 0}`; }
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
  } else if (kind === 'ore') {         // ore in the rock: a dark block with veins that glint; worked out, rubble
    oval(g, sx, sy + 2, 14, 5, 'rgba(0,0,0,.18)');
    if (stock) {
      poly(g, [sx - 12, sy, sx - 9, sy - 12, sx + 1, sy - 16, sx + 12, sy - 8, sx + 11, sy + 3, sx - 5, sy + 5], '#5f5a58'); poly(g, [sx - 9, sy - 12, sx + 1, sy - 16, sx + 2, sy - 6, sx - 6, sy - 3], '#7b7572');
      line(g, [sx - 7, sy - 9, sx - 2, sy - 5, sx + 3, sy - 8], '#c97a3a', 1.6); line(g, [sx + 4, sy - 3, sx + 9, sy - 6], '#c97a3a', 1.6);
      const glint = lean == null ? 0.55 + 0.45 * Math.sin(t / 500 + x * 2 + y) : 0.8;
      for (const [dx, dy] of [[-4, -8], [2, -7], [7, -5]]) oval(g, sx + dx, sy + dy, 1.3, 1.3, `rgba(255,214,140,${glint})`);
      if (snow > 0.2) poly(g, [sx - 9.5, sy - 10.5, sx - 8.5, sy - 13, sx + 1, sy - 17, sx + 8, sy - 12, sx + 2, sy - 13, sx - 3, sy - 10.5], white(snow));
    } else { oval(g, sx - 4, sy, 4, 2.5, '#5f5a58'); oval(g, sx + 5, sy + 1, 3, 2, '#6d6865'); oval(g, sx + 1, sy - 2, 2, 1.4, '#c97a3a'); }
  } else if (kind === 'fish' && stock) {
    const frozen = (parts.winter || 0) > 0.5;
    if (frozen) oval(g, sx, sy, 8, 4, 'rgba(40,80,120,.75)');      // a hole in the ice
    g.strokeStyle = frozen ? 'rgba(240,248,255,.95)' : 'rgba(255,255,255,.75)'; g.lineWidth = 1.2;
    for (const r of frozen ? [8] : [5, 9]) { g.beginPath(); g.ellipse(sx, sy, r, r / 2, 0, 0, 7); g.stroke(); }
    g.strokeStyle = '#5a7d3a'; g.lineWidth = 2; g.beginPath(); g.moveTo(sx + 12, sy + 2); g.lineTo(sx + 14, sy - 14); g.stroke();
  }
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
    const [a, bb] = DIMS.shelter, H = 17, h = H * walls(k), roof = ROOFS[(b.x * 7 + b.y * 13) % ROOFS.length];
    K.box(a, bb, h, '#b98352', 0, roofing(k) <= 0);
    if (h > 12) {
      K.onRight(a, -0.09, 0.09, 0, 11, doorOf(env, env.lit && k >= 1, '#5a3b24', '#3d2a1c'));                      // the door, in the gable end: light in it while someone inside is up
      K.onLeft(bb, -0.14, 0.02, 6.5, 12, env.lit && k >= 1 ? '#ffd76a' : env.night ? '#2f2a33' : '#6f4a2c', trimOf(env, '#8a6238'));      // a window
    }
    if (k >= 0.7 && k < 1) K.rafters(a, bb, H, 14, '#8a6a45');
    if (roofing(k) > 0) K.gable(a, bb, H, 14, roof, 0.06, roofing(k), k >= 1 ? env.snow : 0);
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
  monument(K, k, b, env) {
    K.box(0.2, 0.2, 6 * clamp(k / 0.25), '#a5a299');
    if (k > 0.25) K.box(0.09, 0.09, 32 * clamp((k - 0.25) / 0.65), '#c5c2b8', 6);
    if (k >= 0.9) { const P = K.P; K.quad([P(-0.09, 0.09, 38), P(0.09, 0.09, 38), P(0, 0, 46)], '#aaa79e'); K.quad([P(0.09, 0.09, 38), P(0.09, -0.09, 38), P(0, 0, 46)], '#d6d3c9');
      if (env.snow > 0.15) { const a = Math.min(0.94, env.snow * 1.1); K.quad([P(-0.05, 0.05, 42), P(0.05, 0.05, 42), P(0, 0, 46.5)], `rgba(243,246,250,${a})`); K.quad([P(0.05, 0.05, 42), P(0.05, -0.05, 42), P(0, 0, 46.5)], `rgba(250,252,255,${a})`); } }
  },
};

/* A house of someone's own, in its three kinds: of timber; of brick with a chimney; of two floors with a garden. Its
   door and shutters are in its builder's colour. `b.up` (being raised by a step): the next kind grows over the old. */
MODELS.house = function (K, k, b, env) {
  const g = K.g, [a, bb] = DIMS.house, lvl = b.level || 1, up = b.done && b.up ? b.up.p : -1, hue = b.hue == null ? 30 : b.hue, t = env.t;
  const one = painted(env), lit = env.lit && k >= 1, glass = lit ? '#ffd76a' : env.night ? '#2c3440' : '#5d6f7c';
  const door = one ? (env.night ? shade(one[0], -0.45) : one[0]) : `hsl(${hue} 48% 38%)`, trim = one ? (env.night ? shade(one[1], -0.4) : one[1]) : `hsl(${hue} 55% 58%)`;      // (a town that has agreed on one colour: that one)
  const H1 = 15, H3 = 26, timber = '#c49a62', brick = '#b96f52';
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
    for (const [u0, u1] of [[-0.2, -0.07], [0.06, 0.19]]) {
      K.onLeft(bb, u0, u1, 5.6, 11, glass, '#f4ead2');
      if (lvl >= 2 || one) { K.onLeft(bb, u0 - 0.035, u0, 5.6, 11, trim); K.onLeft(bb, u1, u1 + 0.035, 5.6, 11, trim); }          // shutters
    }
  }
  if (floors >= 2 && h > 22) {         // the upper floor: a band between the floors, and windows of its own
    K.onLeft(bb, -a, a, H1 - 0.6, H1 + 0.9, '#8e5846'); K.onRight(a, -bb, bb, H1 - 0.6, H1 + 0.9, '#9c6450');
    for (const [u0, u1] of [[-0.2, -0.07], [0.06, 0.19]]) { K.onLeft(bb, u0, u1, 17, 22.4, glass, '#f4ead2'); K.onLeft(bb, u0 - 0.035, u0, 17, 22.4, trim); K.onLeft(bb, u1, u1 + 0.035, 17, 22.4, trim); }
    K.onRight(a, -0.06, 0.06, 17, 22.4, glass, '#f4ead2');
  }
  if ((k >= 0.7 && k < 1) || (up >= 0 && lvl === 2 && up > 0.6 && roof < 1)) K.rafters(a, bb, H, 13, '#8a6a45');
  if (roof > 0) K.gable(a, bb, H, 13, lvl >= 2 && !(up >= 0 && lvl === 2 && roof < 1) || lvl >= 2 ? '#a8483c' : '#7d5a3c', 0.06, roof, k >= 1 && roof >= 1 ? env.snow : 0);
  const stack = lvl >= 2 || (up > 0.8 && lvl === 1);
  if (stack && roof >= 1 && k >= 1) {  // the chimney, and what comes out of it
    const [cx0, cy0] = K.P(-0.13, -0.05, H + 5), C = kit(g, cx0, cy0);
    C.box(0.05, 0.05, 11, '#96604e'); C.box(0.062, 0.062, 1.8, '#7a4a3c', 11);
    const [cx, cy] = K.P(-0.13, -0.05, H + 19);
    for (let i = 0; i < 3; i++) { const f = ((t / 1700) + i / 3) % 1; oval(g, cx + Math.sin(t / 900 + i + b.x) * 2 + f * 5, cy - f * 15, 2.2 + f * 2.8, 1.8 + f * 2.2, `rgba(232,232,228,${0.42 * (1 - f)})`); }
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
    for (const [u0, u1] of [[-0.2, -0.07], [0.06, 0.19]]) windowBox(K, bb, u0, u1, 3.9, env, b.x + b.y + Math.round(u0 * 10));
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
   `env`: {L, t, night, stock (what is left to fetch there: honey, loose stones)}. */
export function drawPlace(g, x, y, kind, env = {}) {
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
  K.shadow(b.kind === 'well' || b.kind === 'monument' ? 0.3 : 0.44, b.done ? 0.17 : 0.1);
  const dims = DIMS[b.kind];
  if (!b.done) marked(K, dims[0] + 0.05, dims[1] + 0.05, env.hue, b.cost || env.cost, b.need, env.t);
  if (b.done || (!wait && k > 0)) {
    model(K, Math.max(k, b.done ? 1 : 0.04), b, env);
    if (!b.done && !['meeting_place', 'well', 'bridge', 'jetty', 'quarry'].includes(b.kind)) scaffold(K, dims[0], dims[1], dims[2] * 0.62);
    if (b.done && b.up) scaffold(K, dims[0], dims[1], (b.level === 2 ? 40 : dims[2]) * 0.72);      // a house that is being raised
  }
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
    const wins = b.kind === 'house' ? [[-0.2, -0.07, 3.9], [0.06, 0.19, 3.9]] : [[-0.14, 0.02, 4.7]];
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

/* Where a building's top is on the screen (for a progress bar, a name, a pointer): [x, y of its foot, its height]. */
export function buildingBox(b) {
  const [sx, sy] = iso(b.x, b.y);
  return [sx, sy, (DIMS[b.kind] || [0, 0, 6])[2] + (b.kind === 'house' && b.level >= 3 ? 11 : 0)];
}
