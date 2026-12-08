/* The town on its canvas: the camera, what is drawn and in which order, names and spoken words, and what a click
   means. Every moment, of now or of the past, comes from the server; this draws them.

   The living world arrives a tick at a time, and not evenly: a tick in which a mind had to be asked comes late, the
   ones after it in a hurry. So the picture trails the newest moment a little (the playhead) and moves on at the pace
   the ticks really keep; a creature is drawn where it was at the playhead's moment, on the tiles it really walked. */
import { A, bus, get, doing, cap, OFFICE } from './util.js';
import { TW, TH, iso, uniso, oval, poly, line } from './iso.js';
import { drawStake, drawFlames, drawTile, drawNode, drawBuilding, drawWear, drawPatina, drawPlace, buildingBox, drawCampfire, drawCrate, drawWay, drawLamp, drawDeck, drawWallTile, drawGrave, drawGarland, drawSheep, drawWolf, drawDog, drawBear, drawFox, drawMice, drawCat, drawTreasure, wolfEye, drawDeer, drawBird, look, nodeLook, treeSway, reedSway, NODE_BOX } from './models.js';
import { drawCreature, emote, MOOD_WORD } from './creature.js';
import { lookOf, drawSky, drawSign, lightOf, falling } from './weather.js';

export const cam = {x: 32, y: 32, z: 1, follow: true, to: null, zto: null};
export const clicks = {take: null};      // while an inhabitant is led (play.js): what was clicked in the picture goes there first, with the tile and what grows on it
export const inset = {left: 0, right: 0, top: 0, bottom: 0, bar: 0};      // the parts of the window that panels cover (bar: the bar of whoever leads an inhabitant, above the ribbon): the camera looks at the middle of the rest
let cv = null, nodes = new Map(), nodesV = -1, pointer = null, pointed = null, labels = [], hover = null, told = () => {};
let indoors = new Set();        // whoever sleeps at home just now: inside, not drawn (the house says "zz")
const HOMES = new Set(['shelter', 'house']);
const DOORS = new Set(['shelter', 'house', 'store', 'workshop', 'weaver']);       // where a lantern hangs, in a town that has agreed on one at every door
const aside = {}, heard = {}, seenAt = {}, doneAt = {}, signs = {}, gait = {}, drawnAt = {}, fx = {}, minded = {}, ended = {}, lead = {};
export const drawn = drawnAt;      // where each inhabitant was drawn last (for whoever checks how smoothly they move)
/* The words that stand over heads in the picture right now (for whoever checks what a moment of the past shows). */
export const wordsShown = () => labels.filter(l => l.say).map(l => ({id: l.id, name: l.name, text: l.say.text, to: l.to || ''}));
export const shown = {thoughts: {}, ribbons: [], count: null, signs: {}, beasts: {}, wild: {}, lit: [], abed: {}, lights: 0, patina: {}, loads: {}, poses: {}, night: {}, map: null, mark: null, held: null};      // the thoughts, talk outcomes, the assembly's count, the signs and the animals on the picture right now (for whoever checks them)

export function setNodes(list, v) {
  nodes = new Map(list.map(n => [n[0] + ',' + n[1], [n[2], n[3]]])); nodesV = v;
  ground.nodes = new Map(); ground.listKey = '';             // what grows, patch by patch (the land's places have drawings of their own)
  for (const n of list) if (n[2] !== 'honey' && n[2] !== 'loose') into(ground.nodes, pkey(n[0], n[1]), {x: n[0], y: n[1], kind: n[4] === 'fallen' ? 'log' : n[4] === 'blight' ? 'blighted' : n[2], stock: n[3], key: n[0] + n[1]});      // (a tree the storm felled lies on the ground; a bush the blight is on withers)
}
let trod = new Map(), waysV = -1;       // trails worn into the land and paved paths: "x,y" -> 1 | 2 | 3
let wall = null;                        // the town's wall as it is planned: {box, closed, hue, parts: [{kind, tiles, done}]}
let graves = [];                        // a stone for each of the dead: [x, y, id, name, hue]
export function setWays(list, v, plan = null, stones = null) {
  const was = trod;
  trod = new Map((list || []).map(n => [n[0] + ',' + n[1], n[2]])); waysV = v; wall = plan; if (stones) graves = stones;
  ground.lamps = new Map();
  for (const [k, how] of trod) {
    if (was.get(k) !== how) soiled(k);                       // a trail has worn in, or stones were laid: that ground is drawn anew
    if (how !== 3) continue;
    const [x, y] = k.split(',').map(Number);
    if ((x * 3 + y * 5) % 4 === 0) into(ground.lamps, pkey(x, y), [x, y]);       // where a lantern stands beside a paved path, once it is a town
  }
  for (const k of was.keys()) if (!trod.has(k)) soiled(k);   // (and one that has grown over)
}
export const theGraves = () => graves;
let places = [], looked = null;         // the places out on the land that someone has found: [{id, kind, x, y, name, by, t}]; and the parts of the land the town has looked around in ("bx,by"; null in a world without places)
export function setLand(list, seen) { places = list || []; looked = seen ? new Set(seen.map(p => p[0] + ',' + p[1])) : null; }
export const thePlaces = () => places;
export const PLACE = {spring: 'hot spring', stones: 'old standing stones', greattree: 'giant tree', beetree: 'bee tree', crag: 'lookout crag',
  ruins: 'old ruins', waterfall: 'waterfall', cave: 'cave', pond: 'lily pond'};      // (the last four: a land of its own, since 8.4)
export const PLACE_A = {spring: 'a hot spring', stones: 'a ring of old standing stones', greattree: 'a giant tree', beetree: 'a bee tree', crag: 'a lookout crag',
  ruins: 'the ruins of an old house', waterfall: 'a waterfall', cave: 'a cave', pond: 'a lily pond'};
const TALL = {crag: [78, 26], greattree: [78, 26], waterfall: [56, 14], cave: [50, 10]};      // (how high a place stands: where the camera looks, where its name goes)
export const placeWord = p => p.name ? `${p.name} (the ${PLACE[p.kind] || 'place'})` : `the ${PLACE[p.kind] || 'place'}`;
export const theWall = () => wall;

/* ---- the ground, and what grows on it, as ready pictures ----
   Drawing every tile and every tree anew for every picture was two thirds of what a picture cost (measured), and
   from far above it was more than a browser has time for between two pictures. So the ground is kept in patches,
   each a piece of the picture as large as a small window, drawn once at the size it is shown at and again only when
   it changes: a trail wears in, the season moves on, snow falls or melts, the view comes closer. A patch is drawn
   by the very code that drew the tiles before, tile by tile in the same order, so it shows what was shown before.
   What grows is kept as one picture per look and lean (a summer tree leaning a pixel to the right, a bush with
   three berries) and set down wherever such a one stands. Water close by still moves: its tiles are drawn over their
   patch. From very close, where few tiles are in view, everything is drawn as it always was. */
const PW = 512, PH = 384;        // a patch, in the land's own pixels
const BEYOND = '#1d2c36';        // what lies beyond the land's edge
const MOST = 4;                  // the largest size a patch is kept at (screen pixels to one of the land's own): closer than that, tiles are drawn as they are
const BUDGET = 36e6;             // pixels kept in patches at the most: beyond that they are kept smaller, and shown a little soft
const ground = {on: true, land: '', scale: 0, asked: 0, since: 0, sig: '', L: null, swept: 0, at: new Map(), dirty: new Set(), sprites: new Map(),
  water: new Map(), shine: new Map(), lamps: new Map(), nodes: new Map(), listKey: '', list: []};
export const cache = {on: true, patches: 0, baked: 0, live: 0, sprites: 0, nodes: 0, scale: 0};       // what the last picture was made of (for whoever checks)
export function setCache(on) { ground.on = cache.on = !!on; ground.at.clear(); ground.sprites.clear(); }
const pkey = (x, y) => Math.floor((x - y) * TW / 2 / PW) + ',' + Math.floor((x + y) * TH / 2 / PH);       // the patch a tile's middle lies in
const into = (map, k, v) => { const a = map.get(k); if (a) a.push(v); else map.set(k, [v]); };
function soiled(k) {             // the ground at this tile has changed: every patch it shows in, or in which a neighbour's way joins it, is drawn anew
  const [x, y] = k.split(',').map(Number), [sx, sy] = iso(x, y);
  for (let iy = Math.floor((sy - TH) / PH); iy <= Math.floor((sy + TH) / PH); iy++) for (let ix = Math.floor((sx - TW) / PW); ix <= Math.floor((sx + TW) / PW); ix++) ground.dirty.add(ix + ',' + iy);
}
function landIndex(W) {          // what never changes on a land: where its water is (and where the moon will lie on it)
  const id = W.seed + ':' + W.name + ':' + W.size;
  if (ground.land === id) return;
  ground.land = id; ground.at.clear(); ground.dirty.clear(); ground.sprites.clear(); ground.water = new Map(); ground.shine = new Map(); ground.listKey = '';
  for (let y = 0; y < W.size[1]; y++) for (let x = 0; x < W.size[0]; x++) if (W.rows[y][x] === '~') {
    into(ground.water, pkey(x, y), [x, y]);
    if ((x * 7 + y * 13) % 9 === 0) into(ground.shine, pkey(x, y), [x, y]);
  }
}
const paper = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
const waysTo = (x, y) => [trod.get((x + 1) + ',' + y) || 0, trod.get((x - 1) + ',' + y) || 0, trod.get(x + ',' + (y + 1)) || 0, trod.get(x + ',' + (y - 1)) || 0];
/* The tiles that show in a box of the land's pixels [left, top, right, bottom], row by row as the land is drawn; fn(x, y). */
function tilesIn(W, left, top, right, bottom, fn) {
  const cs = [uniso(left, top), uniso(right, top), uniso(left, bottom), uniso(right, bottom)];
  const x0 = Math.max(0, Math.floor(Math.min(...cs.map(c => c[0]))) - 1), x1 = Math.min(W.size[0] - 1, Math.ceil(Math.max(...cs.map(c => c[0]))) + 1);
  const y0 = Math.max(0, Math.floor(Math.min(...cs.map(c => c[1]))) - 1), y1 = Math.min(W.size[1] - 1, Math.ceil(Math.max(...cs.map(c => c[1]))) + 1);
  for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
    const sx = (x - y) * TW / 2, sy = (x + y) * TH / 2;
    if (sx > left - TW && sx < right + TW && sy > top - TH && sy < bottom + TH) fn(x, y);
  }
}
/* One patch drawn: {cv, s (its size), sig (the look of the moment it shows), left, top (where it lies, in the land's
   pixels), none (nothing of the land lies in it)}. It reaches a screen pixel past its own edge on every side, so that
   two patches set down on whole pixels never leave a line of nothing between them. */
function bake(ix, iy, s, L, old) {
  const W = A.W, left = ix * PW - 1 / s, top = iy * PH - 1 / s, pw = Math.ceil(PW * s) + 2, ph = Math.ceil(PH * s) + 2;
  const c = old && old.cv && old.cv.width === pw && old.cv.height === ph ? old.cv : paper(pw, ph), g = c.getContext('2d', {alpha: false});       // (a patch has no see-through part: it is set down by copying)
  g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = BEYOND; g.fillRect(0, 0, pw, ph);
  g.setTransform(s, 0, 0, s, -left * s, -top * s);
  let n = 0;
  tilesIn(W, left, top, left + pw / s, top + ph / s, (x, y) => {
    n++;
    drawTile(g, x, y, W.rows[y][x], 0, L);
    const way = trod.get(x + ',' + y);
    if (way) drawWay(g, x, y, way, waysTo(x, y), L, false, false, 0);
  });
  return {cv: c, none: !n, s, sig: ground.sig, left, top, used: 0};
}
/* The ready picture of what grows at n, leaning `step` screen pixels at its top. */
function sprite(n, step, s, L) {
  const key = n.kind + '|' + nodeLook(n.x, n.y, n.kind, n.stock, L.world) + '|' + step;
  let sp = ground.sprites.get(key);
  if (!sp) {
    const [bx, by, bw, bh] = NODE_BOX, c = paper(Math.ceil(bw * s), Math.ceil(bh * s)), g = c.getContext('2d'), [sx, sy] = iso(n.x, n.y);
    g.setTransform(s, 0, 0, s, -(sx + bx) * s, -(sy + by) * s);
    drawNode(g, n.x, n.y, n.kind, n.stock, L, 0, step / s);
    sp = {cv: c, s}; ground.sprites.set(key, sp);
    ground.inked = (ground.inked || 0) + c.width * c.height;
  }
  return sp;
}

/* ---- how sharp the picture is ----
   A last net for a browser that cannot keep up although the page asks little of it (a very sharp screen whose
   pictures the browser makes without its graphics card): the picture is then made of fewer pixels and stretched,
   a step at a time, until about 45 pictures a second are held; now and then a sharper one is tried again. If a
   step does not help, the screen itself is what is slow (some show 30 pictures a second): then the picture stays
   sharp. Off where pictures are taken of the page by a program, and when Settings says "always sharp". */
const STEPS = [1, 0.8, 0.66, 0.5];
export const sharp = {at: 0, auto: true, force: false, seen: 0, gap: 0, slow: 0, fine: 0, since: 0, was: 0, from: 0, tried: 0, wait: 60000, stuck: false};
function sharpness(now) {
  const S = sharp, gap = now - S.seen;
  S.seen = now;
  if (!S.auto || S.stuck || (navigator.webdriver && !S.force)) return STEPS[S.auto || S.force ? S.at : 0];
  if (gap <= 0 || gap > 250 || document.hidden) { S.slow = S.fine = 0; return STEPS[S.at]; }          // (the page was not being shown: that says nothing)
  if (now - S.since < 1500 && (S.was || S.tried)) { S.gap = 0; return STEPS[S.at]; }      // (just changed: the patches are being made anew at the new size, and those pictures say nothing)
  S.gap = S.gap ? S.gap + (gap - S.gap) * 0.05 : gap;
  const fps = 1000 / S.gap;
  if (S.was && now - S.since > 5000) {            // a step down was taken five seconds ago: did it help?
    if (fps < S.was * 1.1) { S.at = S.from; S.stuck = true; }       // no: it is not the pixels
    S.was = 0; S.slow = S.fine = 0;
  } else if (S.tried && now - S.tried > 5000 && now - S.tried < 10000 && fps < 45) { S.at = Math.min(STEPS.length - 1, S.at + 1); S.wait = Math.min(600000, S.wait * 2); S.tried = 0; S.since = now; S.slow = S.fine = 0; }     // the sharper picture could not be held: back, and wait longer before the next try
  else if (!S.was) {
    S.slow = fps < 42 && play.ms < S.gap * 0.6 ? S.slow + gap : 0;
    S.fine = fps > 56 ? S.fine + gap : 0;
    if (S.slow > 3000 && S.at < STEPS.length - 1) {                 // too slow for three seconds: as many fewer pixels as should bring it to fifty a second, a step at the least
      const want = STEPS[S.at] * Math.sqrt(fps / 50);
      S.was = fps; S.from = S.at; S.at = Math.max(S.at + 1, STEPS.findIndex(k => k <= want) < 0 ? STEPS.length - 1 : STEPS.findIndex(k => k <= want));
      S.since = now; S.slow = 0; S.gap = 0;
    } else if (S.fine > 20000 && S.at > 0 && now - S.since > S.wait) { S.at--; S.tried = now; S.since = now; S.fine = 0; S.gap = 0; }
  }
  return STEPS[S.at];
}

/* ---- the playhead ---- */
const LAG = 0.7;                // ticks the picture trails the newest moment by, at the least
const KEEP = 12;                // moments kept to move between
let landAt = 0, landAsked = 0;  // when the land was last asked for, and which asking was the latest (an answer that comes late is not put over a newer one)
export const play = {frames: [], at: [], t: 0, last: 0, told: -1, jumps: 0, worst: 0, ms: 0, fps: 0};      // (jumps and worst: for whoever checks how smoothly it runs)

/* A new moment to show. One that follows on the last (`flow`: the living world, or the past played minute by minute)
   is moved into; any other is shown at once. */
export function show(frame, isLive, flow = isLive) {
  const now = performance.now(), F = play.frames, newest = F[F.length - 1];
  const next = flow && newest && frame.t > newest.t && frame.t - newest.t <= 5;
  if (A.cur) for (const b of frame.buildings) {            // what is new pops up, what is finished gets its moment
    const was = A.cur.buildings.find(x => x.id === b.id);
    if (!was && next) seenAt[b.id] = now;
    if (was && !was.done && b.done && next) doneAt[b.id] = now;
  }
  frame.folk = frame.bots.concat(frame.guests || []);        // whoever is drawn as one of them: the inhabitants, and a guest from elsewhere
  frame.by = Object.fromEntries(frame.folk.concat(frame.beasts || []).map(b => [b.id, b]));
  if (next) {
    if (now - play.at[play.at.length - 1] > 4000 + 4 * minuteMs()) {      // the world stood still for a while: that says nothing about its pace
      const step = minuteMs();
      play.at = play.at.map((_, i) => now - (play.at.length - i) * step);
    }
    F.push(frame); play.at.push(now);
    while (F.length > KEEP) { F.shift(); play.at.shift(); }
  } else if (flow && newest && frame.t === newest.t) F[F.length - 1] = frame;          // the same moment, told again (the town's state changed, not its time)
  else { play.frames = [frame]; play.at = [now]; play.t = frame.t; }
  A.cur = frame; A.gotAt = now;
  if (frame.center) A.W.center = frame.center;              // (a world of 8.0: its middle is where the founders chose to settle)
  for (const b of frame.folk) { A.names[b.id] = b.name; A.hues[b.id] = b.hue; }
  if (frame.nodes) { setNodes(frame.nodes, frame.nodes_v); setWays(frame.ways, frame.ways_v || 0, frame.wall, frame.graves || []); setLand(frame.places, frame.seen); }
  else if ((frame.nodes_v !== nodesV || (frame.ways_v || 0) !== waysV) && (isLive || flow || now - landAt > 600)) {       // what grows was gathered, a trail has worn in, or a part of the wall stands: the land is fetched anew
    nodesV = frame.nodes_v; waysV = frame.ways_v || 0; landAt = now;       // (while the past flies by in stills, not for every one of them: the next still asks again)
    const asked = ++landAsked;
    get(`/api/frame?nodes=1&t=${isLive ? 'live' : frame.t}`).then(f => { if (asked !== landAsked) return; setNodes(f.nodes, f.nodes_v); setWays(f.ways, f.ways_v || 0, f.wall, f.graves || []); setLand(f.places, f.seen); });
  }
}
/* How close to the middle of the picture someone stands, 0 (out of sight) to 1: for how loud a voice is, and whose turn it is. */
export const nearness = id => Math.max(0, Math.min(1, (fx[id] || {}).near == null ? 0.5 : fx[id].near));
/* How it runs, for whoever wants to know why the picture is not smooth: pictures a second, what a picture takes to
   work out (ms), how the world's minutes arrive (seconds between them, on average and at the longest, of the last
   dozen), and how sharp the picture is kept (1: as sharp as the screen). */
export function runs() {
  const at = play.at, gaps = at.slice(1).map((t, i) => t - at[i]);
  return {fps: Math.round(play.fps), ms: Math.round(play.ms * 10) / 10, every: gaps.length ? Math.round(gaps.reduce((s, v) => s + v, 0) / gaps.length) / 1000 : 0,
    longest: gaps.length ? Math.round(Math.max(...gaps)) / 1000 : 0, sharp: STEPS[sharp.at], stuck: sharp.stuck, kept: cache.on && cache.patches > 0};
}
/* Called with each moment as it comes onto the screen (a little after it arrived). */
export function onShown(fn) { told = fn; }

/* Milliseconds a world minute lasts on the screen: the living town's own pace; while the past is played, the speed it is played at. */
const minuteMs = () => (!A.live && played ? played : A.W.seconds_per_tick * 1000);
function pace() {               // ticks per millisecond, as they have really been arriving
  const n = play.frames.length, nominal = 1 / minuteMs();
  if (n < 3) return nominal;
  const span = play.at[n - 1] - play.at[0];
  return span > 40 ? Math.min(4 * nominal, Math.max(nominal / 4, (play.frames[n - 1].t - play.frames[0].t) / span)) : nominal;
}
function wantLag() {            // the more unevenly the ticks come, the further behind the picture stays
  const n = play.at.length;
  if (n < 4) return LAG;
  let worst = 0;
  for (let i = 1; i < n; i++) worst = Math.max(worst, play.at[i] - play.at[i - 1]);
  const mean = (play.at[n - 1] - play.at[0]) / (n - 1);
  return Math.max(LAG, Math.min(3, LAG + (worst / Math.max(1, mean) - 1) * 0.5));
}
function advance(now) {
  const F = play.frames, newest = F[F.length - 1].t, dt = Math.min(120, now - (play.last || now));
  play.last = now;
  if (F.length < 2) { play.t = newest; return; }
  const lag = newest - play.t, want = wantLag();
  if (lag > want + 5 || lag < 0) play.t = newest - Math.min(want, newest - F[0].t);       // far off (the window was hidden): be there at once
  else play.t = Math.min(newest, play.t + pace() * dt * Math.max(0, 1 + 0.7 * (lag - want)));
  play.t = Math.max(play.t, F[0].t);
}
function frameAt(tau) {         // the latest moment that has come onto the screen
  const F = play.frames;
  let i = F.length - 1;
  while (i > 0 && F[i].t > tau + 1e-6) i--;
  return F[i];
}

/* Where a creature stands in a frame: on its tile, or part of the way to the next (slow ground takes several ticks a step). */
const spot = b => b.step ? [b.x + (b.step[0] - b.x) * b.step[2], b.y + (b.step[1] - b.y) * b.step[2]] : [b.x, b.y];
function along(pts, k) {        // the point a part `k` of the way along a line of points
  let total = 0; const len = [];
  for (let i = 1; i < pts.length; i++) { len.push(Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])); total += len[i - 1]; }
  let left = k * total;
  for (let i = 0; i < len.length; i++) {
    if (left <= len[i] || i === len.length - 1) { const f = len[i] ? Math.min(1, left / len[i]) : 0; return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f]; }
    left -= len[i];
  }
  return pts[pts.length - 1];
}
function raw(id, tau) {         // where a creature was at a moment between the frames we have
  const F = play.frames;
  let i = F.length - 1;
  while (i > 0 && F[i].t > tau) i--;
  const f0 = F[i], f1 = F[Math.min(F.length - 1, i + 1)], b0 = f0.by[id], b1 = f1.by[id];
  if (!b0 || !b1) return b0 || b1 ? spot(b0 || b1) : null;
  const p0 = spot(b0), p1 = spot(b1);
  if (f1 === f0 || tau <= f0.t) return p0;
  if (tau >= f1.t) return p1;
  const k = (tau - f0.t) / (f1.t - f0.t), far = Math.abs(p1[0] - p0[0]) + Math.abs(p1[1] - p0[1]);
  if (far > 1.05) {             // moments in between were missed: along the way it was on, never straight across what stands there
    const at = (b0.way || []).findIndex(w => w[0] === b1.x && w[1] === b1.y);
    if (at >= 0) return along([p0, ...b0.way.slice(0, at + 1), p1], k);
    if (far > 3) return k < 0.5 ? p0 : p1;
  }
  return [p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k];
}
/* The same, evened out over one tick: that rounds each corner inside its own tile, and lets a walk begin and end gently. */
function where(id, tau) {
  const F = play.frames, lo = F[0].t, hi = F[F.length - 1].t;
  let x = 0, y = 0;
  for (const d of [-0.5, -0.25, 0, 0.25, 0.5]) { const p = raw(id, Math.max(lo, Math.min(hi, tau + d))); if (!p) return null; x += p[0] / 5; y += p[1] / 5; }
  return [x, y];
}

/* A sign over someone's head for a few seconds: a light bulb for a new plan, a heart, an exclamation mark. */
export function sign(id, kind, ms = 3500) { signs[id] = {kind, until: performance.now() + ms}; }
let rung = null;                // the bell has just been rung there: rings go out from the place
export function ring(x, y) { rung = {x, y, at: performance.now()}; }
let streak = null;              // (something happens every day) a star has just fallen: its streak across the sky
export function shootingStar(pos) { streak = {pos, at: performance.now()}; }

export function flyTo(x, y, z = null) { cam.follow = false; cam.to = {x, y, z}; cam.zto = null; }
/* "Look": the camera goes to something that was named in a card or a notice, and marks it for a few seconds, so that
   nobody has to search the picture for it. `what`: {building: id} | {place: id} | {bot: id} | {pos: [x, y]}. From far
   away the camera is there at once and glides only the last steps; from far above it also comes closer. Returns
   whether there was such a thing to look at. */
const pointer1 = {what: null, until: 0}, about = {what: null};       // what "look" has just pointed out, and what the open card is about
function whereIs(what) {
  const cur = A.cur;
  if (!what || !cur) return null;
  if (what.building) { const b = cur.buildings.find(x => x.id === what.building); return b ? [b.x, b.y, buildingBox(b)[2] + 16] : null; }
  if (what.place) { const q = places.find(x => x.id === what.place); return q ? [q.x, q.y, (TALL[q.kind] || [44])[0]] : null; }
  if (what.bot) { const b = cur.by[what.bot], p = b && (drawnAt[b.id] || [b.x, b.y]); return p ? [p[0], p[1], 46] : null; }
  return what.pos ? [what.pos[0], what.pos[1], 30] : null;
}
export function lookAt(what, z = 1.4) {
  const p = whereIs(what);
  if (!p) return false;
  const far = Math.hypot(p[0] - cam.x, p[1] - cam.y);
  if (far > 10) { const k = (far - 5) / far; cam.x += (p[0] - cam.x) * k; cam.y += (p[1] - cam.y) * k; }
  if (what.bot) { cam.to = null; if (cam.z < z - 0.2) zoomTo(z); }       // (whoever was picked is followed: main.js sees to that)
  else { cam.follow = false; cam.to = {x: p[0], y: p[1], z: cam.z < z - 0.2 ? z : null, fast: true}; cam.zto = null; }
  pointer1.what = what; pointer1.until = performance.now() + 5200;
  return true;
}
/* What the open card is about (a building or a place): a quiet ring stays under it. */
export function setHeld(what) { about.what = what || null; }
export function home() { const c = A.W.center || [A.W.size[0] / 2, A.W.size[1] / 2]; flyTo(c[0], c[1]); }
export function zoomBy(f) { cam.z = Math.max(0.3, Math.min(3, cam.z * f)); if (cam.to) cam.to.z = null; cam.zto = null; }
/* Closer or further away, gently, while the camera goes on following whoever it follows. */
export function zoomTo(z) { cam.zto = Math.max(0.3, Math.min(3, z)); }
/* Something to draw over the finished picture, in the window's own measure: fn(g, width, height), or null. (What is
   drawn there is part of the canvas, so it is in a saved picture and in a film; the page's panels are not.) */
let over = null;
export function setOverlay(fn) { over = fn; }
export const canvas = () => cv;

/* ---- who says what, and for how long ---- */
function speaks(b, now, t) {
  if (!b.said) { delete heard[b.id]; return null; }
  if (!A.live) return t - b.said_t <= b.hold + 1 ? {text: b.said, t: b.said_t, shown: 1e9} : null;
  let h = heard[b.id];
  if (!h || h.text !== b.said || h.t !== b.said_t) h = heard[b.id] = {text: b.said, t: b.said_t, at: now};
  const stay = Math.max(4200, b.hold * A.W.seconds_per_tick * 1000 + 1500);
  return now - h.at < stay ? {text: b.said, t: b.said_t, shown: Math.floor((now - h.at) / 22)} : null;
}

/* ---- what goes through whose mind ----
   A frame carries each inhabitant's latest thoughts (a plan, an evening thought, what it makes of a neighbour, a passing
   thought) and, while it walks up to someone, what it makes of that one. Each is shown once, one after the other, for
   as long as it takes to read: in real seconds while the town lives, over the moments after it in the past. What is
   said aloud comes first: a thought waits until its owner has spoken. */
const readMs = text => Math.max(3500, Math.min(9000, 1800 + 70 * text.length));
const STILL = 220;              // milliseconds a world minute counts for where the past stands still (a moment that was sought): thoughts stay for the minutes after them
let played = 0;                 // milliseconds a world minute lasts while the past is played (0: it is not being played)
/* Told by whoever plays the past (past.js): how long a world minute lasts on the screen now; 0 when it stops. */
export function setPlayed(ms) { played = Math.max(0, ms || 0); }
/* World minutes something stays to be read for, in the past: as long as reading it takes at the speed that is played. */
const minutesFor = ms => Math.max(played >= 400 ? 2 : 8, Math.min(34, Math.round(ms / (played || STILL))));
function approach(b) {          // on its way to someone: what it makes of that one, or the grudge it carries there
  const v = b.view;
  if (!v) return null;
  const name = A.names[v.of] || 'someone';
  if (v.text) return {key: `to:${v.of}`, kind: 'view', text: v.text.includes(name) ? v.text : `Of ${name}: ${v.text}`, about: v.of, lean: v.lean, sore: !!v.sore};
  return {key: `to:${v.of}`, kind: 'sore', text: `Sore at ${name}: ${v.sore}`, about: v.of, lean: -1, sore: true};
}
function thinks(b, now, t, speaking) {
  const had = (b.mind || []).map(([at, kind, text, about, lean]) => ({key: `${at}:${kind}:${about}`, t: at, kind, text: kind === 'view' && about && !text.includes(A.names[about] || '\u0000') ? `Of ${A.names[about] || 'someone'}: ${text}` : text, about, lean}));
  const to = approach(b);
  if (!A.live) {                // the past: each thought over the moments after it was had, those of one moment in turn
    let from = -1e9, at = -1;
    for (const th of had) {
      const hold = minutesFor(readMs(th.text)), start = Math.max(th.t, th.t === at ? from : th.t);
      if (t >= start && t < start + hold) return {...th, age: 1e9, stay: 2e9};
      from = start + hold; at = th.t;
    }
    return to ? {...to, age: 1e9, stay: 2e9} : null;
  }
  const M = minded[b.id] || (minded[b.id] = {done: new Set(), wait: [], cur: null, to: null, fresh: true});
  for (const th of had) if (!M.done.has(th.key)) { M.done.add(th.key); if (!M.fresh || t - th.t <= 6) M.wait.push(th); }      // (what was thought before this page was opened isn't news)
  if (to && M.to !== to.key) { M.to = to.key; M.wait.unshift({...to, t}); } else if (!to) M.to = null;
  M.fresh = false;
  if (M.done.size > 60) M.done = new Set([...M.done].slice(-30));
  if (M.cur && speaking) { M.cur.at += now - (M.last || now); M.last = now; return null; }      // while it speaks, its thought waits
  M.last = now;
  if (M.cur && now - M.cur.at > M.cur.stay) M.cur = null;
  while (!M.cur && M.wait.length && !speaking) { const th = M.wait.shift(); if (t - th.t <= 60) M.cur = {...th, at: now, stay: readMs(th.text)}; }
  return M.cur ? {...M.cur, age: now - M.cur.at} : null;
}
/* What came of a talk: shown between the two for a few seconds, once. */
function outcomes(cur, now) {
  const out = [], here = new Set();
  for (const c of cur.came || []) {
    const key = `${c.t}:${c.a}:${c.b}`;
    here.add(key);
    if (!A.live) { if (cur.t - c.t < minutesFor(readMs(c.text))) out.push({...c, age: 1e9, stay: 2e9}); continue; }
    const e = ended[key] || (ended[key] = {at: cur.t - c.t <= 6 ? now : -1e9, stay: readMs(c.text) - 500});
    if (now - e.at < e.stay) out.push({...c, age: now - e.at, stay: e.stay});
  }
  if (A.live) for (const key of Object.keys(ended)) if (!here.has(key)) delete ended[key];      // (kept for as long as the frames carry it: shown once, also in a town that stands still)
  return out;
}
const fade = x => Math.max(0, Math.min(1, x.age / 220, (x.stay - x.age) / 380));

function wrap(g, text, width, most) {
  const lines = []; let cur = '';
  for (const w of text.split(' ')) { const t = cur ? cur + ' ' + w : w; if (g.measureText(t).width > width && cur) { lines.push(cur); cur = w; } else cur = t; }
  if (cur) lines.push(cur);
  if (lines.length > most) { lines.length = most; lines[most - 1] = lines[most - 1].replace(/.{0,2}$/, '…'); }
  return lines;
}

/* The land as a map: seen from far above, the land pales and its names stand on it: the town's own in large letters,
   and round the town the names it gave what it built, each with a thin line to its place. What stands apart from the
   town carries its name beside itself. In screen pixels and on the page only. Returns what it wrote (for whoever checks). */
const SERIF = 'Georgia, "Iowan Old Style", "Times New Roman", serif', INK = '#3a2c1d';
function drawMap(g, dpr, toScreen, cur, k, dark, cw, ch) {
  const W = A.W, z = cam.z, small = cw < 700, c = W.center || [W.size[0] / 2, W.size[1] / 2], wrote = {k: Math.round(k * 100) / 100, town: '', names: [], apart: []};
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.fillStyle = `rgba(247,238,214,${0.2 * k * (1 - 0.6 * dark)})`; g.fillRect(0, 0, cw, ch);
  const spot = b => toScreen(...iso(b.x, b.y));
  const core = cur.buildings.filter(b => Math.abs(b.x - c[0]) + Math.abs(b.y - c[1]) <= 14), pts = (core.length ? core : [{x: c[0], y: c[1]}]).map(spot);
  const x0 = Math.min(...pts.map(p => p[0])) - 30 * z, x1 = Math.max(...pts.map(p => p[0])) + 30 * z, y0 = Math.min(...pts.map(p => p[1])) - 50 * z, y1 = Math.max(...pts.map(p => p[1])) + 16 * z;
  const ink = (text, x, y, font, align) => {
    g.font = font; g.textAlign = align; g.textBaseline = 'middle'; g.lineJoin = 'round'; g.globalAlpha = k;
    g.strokeStyle = 'rgba(253,246,227,.94)'; g.lineWidth = 3.6; g.strokeText(text, x, y); g.fillStyle = INK; g.fillText(text, x, y);
    g.globalAlpha = 1; g.textBaseline = 'alphabetic';
  };
  const size = small ? 10.5 : 12.5, font = `italic 600 ${size}px ${SERIF}`, step = size + 6;
  if (looked) {                     // what nobody has looked around in yet lies under a haze: the land the town does not know
    const n = W.block || 8, [w, h] = W.size;
    g.fillStyle = `rgba(226,230,232,${0.34 * k * (1 - 0.5 * dark)})`;
    for (let by = 0; by * n < h; by++) for (let bx = 0; bx * n < w; bx++) {
      if (looked.has(bx + ',' + by)) continue;
      const c = [[bx * n, by * n], [Math.min(w, bx * n + n), by * n], [Math.min(w, bx * n + n), Math.min(h, by * n + n)], [bx * n, Math.min(h, by * n + n)]].map(([x, y]) => toScreen(...iso(x - 0.5, y - 0.5)));
      if (c.every(([x, y]) => x < -60 || x > cw + 60 || y < -60 || y > ch + 60)) continue;
      g.beginPath(); g.moveTo(...c[0]); for (const q of c.slice(1)) g.lineTo(...q); g.closePath(); g.fill();
    }
    wrote.unknown = [...Array(Math.ceil(h / n) * Math.ceil(w / n)).keys()].filter(i => !looked.has((i % Math.ceil(w / n)) + ',' + Math.floor(i / Math.ceil(w / n)))).length;
  }
  const named = cur.buildings.filter(b => b.name && b.done).map(b => ({name: b.name, p: spot(b), house: b.kind === 'house'}));
  for (const q of places) named.push({name: q.name || cap(`the ${PLACE[q.kind] || 'place'}`), p: toScreen(...iso(q.x, q.y)), plain: true, high: (TALL[q.kind] || [0, 0])[1]});
  if (graves.length) named.push({name: 'The graveyard', p: toScreen(...iso(graves.reduce((s, q) => s + q[0], 0) / graves.length, graves.reduce((s, q) => s + q[1], 0) / graves.length)), plain: true});
  const onScreen = n => n.p[0] > -30 && n.p[0] < cw + 30 && n.p[1] > 40 && n.p[1] < ch - 60, within = n => n.p[0] >= x0 && n.p[0] <= x1 && n.p[1] >= y0 && n.p[1] <= y1;
  // (A town of 35 named buildings: the two columns hold what the window has room for. Where it has not, the houses' names give way first: they are
  // read from closer up. And a name that stands apart never lies over a column: it used to, with every house that stood outside the wall.)
  const room = 2 * Math.max(3, Math.floor((ch - 118 - 88) / step) + 1), all = named.filter(n => onScreen(n) && within(n) && !n.plain);
  const kept = all.length <= room ? all : all.filter(n => !n.house).concat(all.filter(n => n.house)).slice(0, room);
  if (kept.length < all.length) wrote.left_out = all.length - kept.length;
  const inside = kept.sort((a, b) => a.p[0] - b.p[0]), half = Math.ceil(inside.length / 2), cy = (y0 + y1) / 2, set = [];
  for (const [col, side] of [[inside.slice(0, half), -1], [inside.slice(half), 1]]) {       // two columns, left and right of the town; each in the order its places stand from top to bottom
    col.sort((a, b) => a.p[1] - b.p[1]);
    g.font = font;
    const widest = Math.max(0, ...col.map(n => g.measureText(n.name).width));
    const x = side < 0 ? Math.max(widest + (small ? 8 : 78), x0 - 14) : Math.min(cw - widest - 8, x1 + 14);
    const top = Math.max(88, Math.min(ch - 118 - (col.length - 1) * step, cy - (col.length - 1) * step / 2));
    col.forEach((n, i) => set.push({n, x, y: top + i * step, side}));
  }
  g.globalAlpha = k * 0.55; g.strokeStyle = INK; g.fillStyle = INK; g.lineWidth = 0.8;
  for (const {n, x, y, side} of set) { const px = n.p[0], py = n.p[1] - 16 * z; g.beginPath(); g.moveTo(x - side * 4, y); g.lineTo(px, py); g.stroke(); g.beginPath(); g.arc(px, py, 1.6, 0, 7); g.fill(); }
  g.globalAlpha = 1;
  const taken = [];
  for (const {n, x, y, side} of set) { ink(n.name, x, y, font, side < 0 ? 'right' : 'left'); wrote.names.push(n.name); const w = g.measureText(n.name).width; taken.push([side < 0 ? x - w - 4 : x - 4, y - step / 2, w + 8, step]); }
  for (const n of named.filter(n => onScreen(n) && (!within(n) || n.plain))) {             // what stands apart: its name over it, where there is room
    g.font = font;
    const w = g.measureText(n.name).width, x = Math.max(w / 2 + 6, Math.min(cw - w / 2 - 6, n.p[0]));
    const free = [n.p[1] - (34 + (n.high || 0)) * z - 8, n.p[1] + 14 * z + 9].map(y => [x - w / 2 - 4, y - step / 2, w + 8, step])       // over it, or under it where another name stands there already
      .find(box => !taken.some(r => box[0] < r[0] + r[2] && box[0] + box[2] > r[0] && box[1] < r[1] + r[3] && box[1] + box[3] > r[1]));
    if (!free) continue;
    taken.push(free); ink(n.name, x, free[1] + step / 2, font, 'center'); wrote.apart.push(n.name);
  }
  if (x1 > 0 && x0 < cw && y1 > 60 && y0 < ch - 80) {                                        // the town's own name over all of it, and what it has grown to
    const ty = Math.max(small ? 96 : 104, y0 - (small ? 22 : 30)), spaced = 'letterSpacing' in g, mx = Math.max(90, Math.min(cw - 90, (x0 + x1) / 2));
    if (spaced) g.letterSpacing = small ? '2px' : '4px';
    ink(String(W.name).toUpperCase(), mx + (spaced ? 2 : 0), ty, `700 ${small ? 17 : 25}px ${SERIF}`, 'center');
    if (spaced) g.letterSpacing = '0px';
    const folk = cur.bots.length, grown = cur.age_name ? `a ${cur.age_name} of ${folk}` : `${folk} live here`;
    ink(grown, mx, ty + (small ? 16 : 21), `italic 500 ${small ? 10.5 : 12.5}px ${SERIF}`, 'center');
    wrote.town = W.name; wrote.grown = grown;
  }
  return wrote;
}

/* Names and words are drawn last and in screen pixels, so that no tree hides them and they stay readable at any zoom. */
function drawLabels(g, dpr, toScreen) {
  const hits = (boxes, x, y, w, h) => boxes.find(r => x < r[0] + r[2] && x + w > r[0] && y < r[1] + r[3] && y + h > r[1]);
  const tags = [], placed = [];
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  labels.sort((a, b) => (a.say ? a.say.t : -1) - (b.say ? b.say.t : -1));      // whoever spoke last is drawn last, on top
  const latest = {};                                                           // of two who talk, only the one who spoke last is "speaking now"
  const pair = l => l.to === 'all' ? 'all' : [l.id, l.to || l.id].sort().join();      // (of those who call out to everyone, too, only the last one is speaking now)
  for (const l of labels) if (l.say) { const key = pair(l); latest[key] = Math.max(latest[key] || 0, l.say.t); }
  for (const l of labels) {
    const [sx, sy] = toScreen(l.wx, l.wy), top = sy - l.h * cam.z;
    if (l.name && (cam.z >= 0.75 || l.strong || l.say)) {
      g.font = `${l.strong ? 700 : 600} ${l.strong ? 12 : 11}px ${FONT}`; g.textAlign = 'center';
      const post = l.office && OFFICE[l.office];                                 // whoever holds an office wears its mark by the name
      const word = l.tag || l.name, w = g.measureText(word).width + 12 + (post ? 11 : 0); let ny = sy + 7 * cam.z;
      for (let i = 0; i < 6 && hits(tags, sx - w / 2, ny, w, 15); i++) ny += 16;
      tags.push([sx - w / 2, ny, w, 15]);
      g.fillStyle = l.tag ? 'rgba(96,58,22,.9)' : l.strong ? 'rgba(36,28,20,.86)' : 'rgba(36,28,20,.58)'; g.beginPath(); g.roundRect(sx - w / 2, ny, w, 15, 7.5); g.fill();      // (someone from elsewhere: a tag of another colour)
      g.fillStyle = '#fff'; g.fillText(word, sx + (post ? 5.5 : 0), ny + 11);
      if (post) { const mx = sx - w / 2 + 9, my = ny + 7.5; g.fillStyle = post[1]; g.beginPath(); g.moveTo(mx, my - 4.6); g.lineTo(mx + 4.2, my); g.lineTo(mx, my + 4.6); g.lineTo(mx - 4.2, my); g.closePath(); g.fill(); g.strokeStyle = 'rgba(255,255,255,.85)'; g.lineWidth = 1; g.stroke(); }
    }
    if (!l.say) continue;
    const loud = l.to === 'all', now = latest[pair(l)] === l.say.t, k = (now ? 1 : 0.9) * (loud ? 1.22 : 1), weight = loud ? 700 : 500;      // said to everyone, at the assembly: bigger and bolder
    g.font = `${weight} ${13 * k}px ${FONT}`;
    const full = `${l.name}: ${l.say.text}`, lines = wrap(g, full, 210 * k, 6), lh = 16 * k;
    const bw = Math.max(...lines.map(s => g.measureText(s).width)) + 20 * k, bh = lines.length * lh + 12 * k;
    let bx = sx - bw / 2, by = top - bh - 14;
    for (let i = 0; i < 8; i++) { const hit = hits(placed, bx, by, bw, bh); if (!hit) break; by = hit[1] - bh - 6; bx += (i % 2 ? -1 : 1) * 16; }
    bx = Math.max(6, Math.min(g.canvas.width / dpr - bw - 6, bx));
    placed.push([bx, by, bw, bh]);
    const ink = `hsl(${l.hue} 58% 40%)`;
    g.globalAlpha = now ? 1 : 0.6;
    const tx = Math.max(bx + 14, Math.min(bx + bw - 14, sx));
    g.fillStyle = loud ? 'rgba(255,249,224,.99)' : 'rgba(255,253,246,.98)'; g.strokeStyle = ink; g.lineWidth = (now ? 2 : 1.5) * (loud ? 1.6 : 1);
    if (loud && now) { g.save(); g.globalAlpha = 0.35; g.lineWidth = 1.5; g.beginPath(); g.roundRect(bx - 4, by - 4, bw + 8, bh + 8, 11 * k + 4); g.stroke(); g.restore(); }      // it carries
    g.beginPath(); g.roundRect(bx, by, bw, bh, 11 * k); g.fill(); g.stroke();
    g.beginPath(); g.moveTo(tx - 7, by + bh - 1); g.lineTo(sx, Math.min(top - 2, by + bh + 12)); g.lineTo(tx + 7, by + bh - 1); g.fill();        // the tail points at whoever speaks
    g.beginPath(); g.moveTo(tx - 7, by + bh); g.lineTo(sx, Math.min(top - 2, by + bh + 12)); g.lineTo(tx + 7, by + bh); g.stroke();
    g.textAlign = 'left';
    let left = l.say.shown + l.name.length + 2;                              // the words appear as they are spoken
    lines.forEach((text, i) => {
      const lx = bx + 10 * k, ly = by + 6 * k + (i + 0.78) * lh, part = text.slice(0, Math.max(0, left));
      left -= text.length + 1;
      if (i === 0 && text.startsWith(l.name + ':')) {
        g.font = `700 ${13 * k}px ${FONT}`; g.fillStyle = ink; g.fillText(l.name + ':', lx, ly);
        const nw = g.measureText(l.name + ': ').width; g.font = `${weight} ${13 * k}px ${FONT}`; g.fillStyle = '#2a2219'; g.fillText(part.slice(l.name.length + 2), lx + nw, ly);
      } else { g.fillStyle = '#2a2219'; g.fillText(part, lx, ly); }
    });
    g.globalAlpha = 1;
  }
  const wide = g.canvas.width / dpr;
  for (const l of labels) {                    // what goes through a mind: a cloud, small bubbles leading down to the head, slanted words; never a pointed tail
    const th = l.think;
    if (!th || l.say) continue;
    const [sx, sy] = toScreen(l.wx, l.wy), top = sy - l.h * cam.z, k = l.strong ? 1 : 0.94, plain = th.kind === 'sore';
    g.font = `${plain ? '600' : 'italic 500'} ${12.5 * k}px ${FONT}`;
    const mark = th.kind === 'passing' ? 0 : 17 * k;      // room for the small picture that says what kind of thought it is
    const lines = wrap(g, th.text, 196 * k, l.strong ? 7 : 4), lh = 15.5 * k;
    const bw = Math.max(...lines.map(s => g.measureText(s).width)) + 22 * k + mark, bh = lines.length * lh + 13 * k;
    let bx = sx - bw / 2, by = top - bh - 24;
    for (let i = 0; i < 8; i++) { const hit = hits(placed, bx, by, bw, bh); if (!hit) break; by = hit[1] - bh - 6; bx += (i % 2 ? -1 : 1) * 16; }
    bx = Math.max(6, Math.min(wide - bw - 6, bx));
    placed.push([bx, by, bw, bh]);
    g.globalAlpha = fade(th) * (l.strong ? 1 : 0.94);
    g.fillStyle = 'rgba(244,241,252,.97)'; g.strokeStyle = `hsl(${l.hue} 30% 46%)`; g.lineWidth = 1.5;
    const tx = Math.max(bx + 16, Math.min(bx + bw - 16, sx)), foot = by + bh, head = Math.min(top - 3, foot + 20);
    for (const [f, r] of [[0.38, 4.4], [0.82, 2.6]]) { g.beginPath(); g.arc(tx + (sx - tx) * f, foot + (head - foot) * f, r, 0, 7); g.fill(); g.stroke(); }
    g.setLineDash([5, 3.2]); g.beginPath(); g.roundRect(bx, by, bw, bh, Math.min(15 * k, bh / 2)); g.fill(); g.stroke(); g.setLineDash([]);
    const mx = bx + 13 * k, my = by + 6.5 * k + lh * 0.55;
    if (th.kind === 'plan') { g.strokeStyle = '#e0a020'; g.lineWidth = 1.3; for (let a = 0; a < 8; a++) { g.beginPath(); g.moveTo(mx + Math.cos(a * 0.785) * 4.6, my + Math.sin(a * 0.785) * 4.6); g.lineTo(mx + Math.cos(a * 0.785) * 6.4, my + Math.sin(a * 0.785) * 6.4); g.stroke(); } oval(g, mx, my, 3.2, 3.2, '#f0b030'); }
    else if (th.kind === 'evening') { oval(g, mx, my, 4.6, 4.6, '#7480c4'); oval(g, mx + 2.2, my - 1.4, 3.9, 3.9, 'rgb(244,241,252)'); }
    else if (th.kind === 'view' || plain) {      // whom it is about, in that one's colour; a small heart if it is fond of it, a small cloud if it is cross
      oval(g, mx, my, 4.2, 4.2, `hsl(${A.hues[th.about] ?? 40} 62% 56%)`);
      if (th.sore || (th.lean != null && th.lean <= -0.5)) for (const [dx, r] of [[-2.4, 1.9], [0, 2.5], [2.4, 1.9]]) oval(g, mx + dx, my + 8.5, r, r * 0.8, '#6f6a66');
      else if (th.lean != null && th.lean >= 0.5) { oval(g, mx - 1.5, my + 8, 1.8, 1.8, '#e0506e'); oval(g, mx + 1.5, my + 8, 1.8, 1.8, '#e0506e'); poly(g, [mx - 3.1, my + 8.7, mx, my + 12, mx + 3.1, my + 8.7], '#e0506e'); }
    }
    g.textAlign = 'left'; g.fillStyle = plain ? '#5c4334' : '#39334f';
    lines.forEach((text, i) => g.fillText(text, bx + 11 * k + mark, by + 6.5 * k + (i + 0.78) * lh));
    g.globalAlpha = 1;
  }
  if (labels.count) {                          // how the count went: over the fire, for as long as the town stands there
    const c = labels.count, [sx, sy] = toScreen(c.wx, c.wy);
    g.font = `700 13px ${FONT}`;
    const head = c.office ? `The town has chosen, ${c.yes} to ${c.no}` : c.kept ? `The town takes ${c.guest ? 'the stranger in' : 'it up'}, ${c.yes} to ${c.no}` : `The town says no, ${c.no} to ${c.yes}`;
    g.font = `500 12px ${FONT}`;
    const lines = wrap(g, `“${c.text}”`, 250, 2); g.font = `700 13px ${FONT}`;
    const bw = Math.max(g.measureText(head).width + 34, ...lines.map(s => { g.font = `500 12px ${FONT}`; return g.measureText(s).width + 26; })), bh = 26 + lines.length * 15;
    let bx = Math.max(6, Math.min(wide - bw - 6, sx - bw / 2)), by = sy - 96 * cam.z - bh;
    for (let i = 0; i < 8; i++) { const hit = hits(placed, bx, by, bw, bh); if (!hit) break; by = hit[1] - bh - 6; }
    placed.push([bx, by, bw, bh]);
    g.globalAlpha = Math.min(1, c.age / 300);
    g.fillStyle = c.kept ? 'rgba(38,74,40,.93)' : 'rgba(92,40,30,.93)'; g.beginPath(); g.roundRect(bx, by, bw, bh, 12); g.fill();
    const ix = bx + 15, iy = by + 14;
    if (c.kept) { g.fillStyle = '#8fdc7c'; g.beginPath(); g.moveTo(ix - 5, iy + 4); g.quadraticCurveTo(ix - 5.4, iy - 4.6, ix + 5, iy - 4.6); g.quadraticCurveTo(ix + 5.2, iy + 4, ix - 5, iy + 4); g.fill(); }
    else { line(g, [ix - 4, iy - 4, ix + 4, iy + 4], '#ff9d86', 2.4); line(g, [ix + 4, iy - 4, ix - 4, iy + 4], '#ff9d86', 2.4); }
    g.textAlign = 'left'; g.fillStyle = '#fff'; g.font = `700 13px ${FONT}`; g.fillText(head, bx + 27, by + 18.5);
    g.font = `500 12px ${FONT}`; g.fillStyle = 'rgba(255,255,255,.88)'; lines.forEach((text, i) => g.fillText(text, bx + 13, by + 35 + i * 15));
    g.globalAlpha = 1;
  }
  if (labels.banner) {                         // what the town stands together for, when it is no vote: a feast, a burial
    const c = labels.banner, [sx, sy] = toScreen(c.wx, c.wy);
    g.font = `700 13px ${FONT}`;
    const bw = g.measureText(c.text).width + 26, bh = 26;
    let bx = Math.max(6, Math.min(wide - bw - 6, sx - bw / 2)), by = sy - (c.feast ? 112 : 78) * cam.z - bh;
    for (let i = 0; i < 8; i++) { const hit = hits(placed, bx, by, bw, bh); if (!hit) break; by = hit[1] - bh - 6; }
    placed.push([bx, by, bw, bh]);
    g.fillStyle = c.feast ? 'rgba(140,84,24,.93)' : 'rgba(52,56,66,.93)'; g.beginPath(); g.roundRect(bx, by, bw, bh, 12); g.fill();
    g.textAlign = 'center'; g.fillStyle = '#fff'; g.fillText(c.text, bx + bw / 2, by + 17.5);
  }
  const byId = Object.fromEntries(labels.map(l => [l.id, l]));
  for (const c of labels.came || []) {         // what came of a talk: a dark ribbon between the two, in the voice of the name tags, not of anyone speaking
    const two = [byId[c.a], byId[c.b]].filter(Boolean);
    if (!two.length) continue;
    const at = two.map(l => toScreen(l.wx, l.wy)), sx = at.reduce((s, p) => s + p[0], 0) / at.length, top = Math.min(...at.map((p, i) => p[1] - two[i].h * cam.z));
    if (sx < inset.left + 30 || sx > wide - inset.right - 30) continue;       // the two stand behind an open card: no ribbon sticking out from under it
    g.font = `600 11.5px ${FONT}`;
    const lines = wrap(g, c.text, 220, 2), lh = 14.5, bw = Math.max(...lines.map(s => g.measureText(s).width)) + 36, bh = lines.length * lh + 9;
    let bx = sx - bw / 2, by = top - bh - 12;
    for (let i = 0; i < 8; i++) { const hit = hits(placed, bx, by, bw, bh); if (!hit) break; by = hit[1] - bh - 5; }
    bx = Math.max(6, Math.min(wide - bw - 6, bx));
    placed.push([bx, by, bw, bh]);
    g.globalAlpha = fade(c);
    g.fillStyle = 'rgba(36,28,20,.86)'; g.beginPath(); g.roundRect(bx, by, bw, bh, Math.min(11, bh / 2)); g.fill();
    const ix = bx + 13, iy = by + bh / 2;       // how it left the two: a heart, a cloud, a bolt, or simply an arrow
    if (c.left === 'quarrel') poly(g, [ix + 1, iy - 6, ix - 3.5, iy + 0.8, ix - 0.4, iy + 0.8, ix - 1.4, iy + 6, ix + 3.6, iy - 1.2, ix + 0.4, iy - 1.2], '#ffd24a');
    else if (c.left === 'words' || c.left === 'apart') for (const [dx, r] of [[-3, 2.4], [0, 3.2], [3, 2.4]]) oval(g, ix + dx, iy, r, r * 0.8, '#b9b3ad');
    else if (c.left === 'made up' || c.left === 'closer') { oval(g, ix - 2.1, iy - 1.2, 2.5, 2.5, '#f0708a'); oval(g, ix + 2.1, iy - 1.2, 2.5, 2.5, '#f0708a'); poly(g, [ix - 4.4, iy - 0.2, ix, iy + 4.6, ix + 4.4, iy - 0.2], '#f0708a'); }
    else line(g, [ix - 4, iy, ix + 3.5, iy, ix + 0.5, iy - 3, ix + 3.5, iy, ix + 0.5, iy + 3], '#e9dfcf', 1.6);
    g.textAlign = 'left'; g.fillStyle = '#fff';
    lines.forEach((text, i) => g.fillText(text, bx + 25, by + 4.5 + (i + 0.78) * lh));
    g.globalAlpha = 1;
  }
}
const FONT = 'ui-rounded, "Nunito", "Quicksand", system-ui, sans-serif';

function toolOf(b, walking) {
  if (b.task === 'guard' || (b.task === 'search' && A.cur && A.cur.clock && A.cur.clock.night)) return 'lantern';      // (something happens every day) a light in the dark: watching the store, searching the forest
  if (b.task === 'burn' && !b.moving) return 'torch';
  if (b.task === 'outing' && !b.moving && !walking && (places.find(q => q.id === b.arg) || {}).kind === 'cave') return 'torch';      // (8.4) into the cave with a torch
  if (b.guest === 'bard' && !b.moving && !walking) return 'lute';
  if (walking || b.moving || !b.task) return null;
  if (b.task === 'gather') { const n = nodes.get(b.x + ',' + b.y); return b.arg === 'wood' ? 'axe' : ['stone', 'ore', 'clay'].includes(b.arg) ? 'pick' : n && n[0] === 'fish' ? 'rod' : 'basket'; }
  if (b.task === 'make') {            // at the workshop and the smithy it hammers; at the weaver's and the kiln its hands are enough
    const site = A.cur && A.cur.buildings.find(x => x.id === b.at);
    return site && (site.kind === 'workshop' || site.kind === 'smithy') ? 'hammer' : null;
  }
  if (b.task === 'leisure' && b.arg === 'fish') return 'rod';              // (lives of their own) fishing for fun
  return {help: 'hammer', farm: 'hoe', found: 'stake', pave: 'hammer', wall: 'hammer'}[b.task] || null;
}
/* What the tool in its hand is made of: 'stone', 'iron', or '' for one that works with what it found. */
const tierOf = (b, tool) => (b.tools || {})[tool] || '';
/* What shows on its back: the most of what it carries, once that is a load (two of a thing; of food, more than the bite
   it has with it for itself). */
function carried(b) {
  const goods = Object.entries(b.pack || {}).filter(([what, n]) => n >= (what === 'food' ? 6 : 2)).sort((x, y) => y[1] - x[1] || (x[0] < y[0] ? -1 : 1));
  return goods.length ? goods[0][0] : null;
}

/* The land that lies beside water: where a flood stands. Worked out once for a world's land. */
const shores = {of: null, tiles: []};
function shoreOf(W) {
  if (shores.of === W.rows) return shores.tiles;
  const rows = W.rows, h = rows.length, w = rows[0].length, out = [];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (rows[y][x] !== '~' && [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) => (rows[y + dy] || '')[x + dx] === '~')) out.push([x, y]);
  shores.of = rows; shores.tiles = out;
  return out;
}

/* What the small signs over heads mean, for whoever points at one. */
export const SIGN = {zzz: 'asleep', dots: 'thinking of what to say', heart: 'full of warmth', note: 'humming a tune', whistle: 'whistling, uneasy', cloud: 'upset',
  bulb: 'has a new plan', thought: 'has something in mind', pondering: 'a thought is taking shape', bang: 'has met someone', aye: 'voted for it', nay: 'voted against it',
  wish: 'asking whoever watches for something', ill: 'has a fever'};
const UNEASY = ['hungry', 'starving', 'freezing', 'soaked', 'hurt', 'angry', 'lonely', 'grieving'];
/* What an inhabitant does by itself, drawing aside: it hums when it is idle and cheerful (or at work, if that is its way), its
   tool makes a sound when it comes down, and a few quirks show. `near`: how close to the middle of the picture it is (0 to 1). */
function ways(b, G, near, t, now, say, L) {
  const f = fx[b.id] || (fx[b.id] = {hum: 0, swing: 0, fell: false, sign: null, hop: 0, spin: [0, 0]});
  const tool = toolOf(b, G.walking), quirk = b.quirk || '', asleep = b.task === 'rest' && !b.moving && !G.walking;
  if (tool) {                                  // the sound of work: when the tool comes down
    const s = Math.sin(t / 150 + b.hue);
    if (f.swing > 0.9 && s < f.swing && !f.fell) { f.fell = true; if (A.live) bus.emit('hit', {tool, near}); }
    if (s < 0) f.fell = false;
    f.swing = s;
  }
  const feast = A.cur && A.cur.meet && A.cur.meet.kind === 'feast' && A.cur.meet.open && b.task === 'attend';       // at a feast everyone sings, each a tune of its own
  const hums = !say && !G.walking && !asleep && (feast || (b.task === 'idle' && b.mood === 'cheerful') || (b.task === 'leisure' && b.arg === 'sing') || (b.guest === 'bard' && !b.leaving) || (tool && tool !== 'rod' && quirk.startsWith('hums while')) || (tool === 'rod' && quirk.startsWith('sings to the fish')));
  const whistles = !say && !asleep && !hums && quirk.startsWith('whistles when') && UNEASY.includes(b.mood);
  f.sign = hums ? 'note' : whistles ? 'whistle' : null;
  if (f.sign && A.live && now - f.hum > 9000 + (b.hue % 7) * 700) { f.hum = now; bus.emit('hum', {id: b.id, hue: b.hue, stage: b.stage, near, whistle: whistles}); }
  const wet = L.sky === 'rain' || L.sky === 'storm';
  f.hop = G.walking && wet && quirk.startsWith("can't pass a puddle") ? Math.abs(Math.sin(G.stride * 0.5)) * 5 : 0;      // into every puddle
  const thinking = !b.task && A.live && quirk.startsWith('walks in circles');                                             // round and round, while it makes up its mind
  f.spin = thinking ? [Math.cos(t / 380) * 0.2, Math.sin(t / 380) * 0.2] : [f.spin[0] * 0.9, f.spin[1] * 0.9];
  return f;
}

function drawBot(g, b, wx, wy, t, now, cur, F) {
  const Q = F.pose || {}, lively = !!(Q.run || Q.dance);
  const [sx, sy0] = iso(wx + F.spin[0], wy + F.spin[1]), sy = sy0 - F.hop - (Q.dance ? Math.abs(Math.sin(t / 260 + b.hue)) * 3 : 0) - (Q.up || 0) + (Q.bath ? 2.5 : 0), size = b.stage === 'child' ? 0.92 : 1.3, G = gait[b.id], walking = G.walking || lively;
  const asleep = b.task === 'rest' && !b.moving && !walking;
  const say = speaks(b, now, cur.t), talking = !!say && (!A.live || say.shown < say.text.length + 30);
  g.save(); g.translate(sx, sy); g.scale(size, size);
  const held = toolOf(b, walking);
  F.held = held;
  const load = lively || asleep ? null : b.douses ? 'water' : carried(b);
  if (load) F.load = load;
  drawCreature(g, b, {t, dir: Q.face || G.face, moving: walking, stride: lively ? t / (Q.run ? 55 : 80) + b.hue : G.stride, asleep, sit: !!Q.sit && !talking, speaking: talking, tool: held, tier: held ? tierOf(b, held) : '',
    carry: load, selected: b.id === A.selected, pack: b.guest || '', ill: b.ill != null, wreath: !!(cur.meet && cur.meet.wedding && cur.meet.wedding.includes(b.id))});
  if (Q.bath) { oval(g, 0, 0.6, 10.5, 4.2, Q.bath === 'lake' ? 'rgba(84,140,196,.92)' : 'rgba(79,164,172,.9)'); oval(g, -2.5, -0.4, 4, 1.1, 'rgba(255,255,255,.32)'); }      // up to its middle in the warm water (or in the lake: a swim)
  if (Q.flowers) for (const [fx, fy, c] of [[5, -7, '#f2c94c'], [6.5, -9, '#e85a7a'], [4, -9.5, '#f6f2e8']]) { line(g, [5, -4, fx, fy + 1], '#3b7d3c', 0.8); oval(g, fx, fy, 1.5, 1.3, c); }      // a few flowers in hand
  if (Q.whittle) { line(g, [3, -6, 7, -9], '#c9a26a', 2); for (let i = 0; i < 3; i++) { const f = ((t / 900) + i / 3) % 1; oval(g, 5 + i * 2, -5 + f * 8, 0.9, 0.6, `rgba(214,184,138,${1 - f})`); } }      // a stick, and shavings falling
  if (Q.stars) for (let i = 0; i < 3; i++) { const f = ((t / 1300) + i / 3) % 1; oval(g, -8 + i * 8, -34 - i * 3 - f * 4, 1.1 * (1 - f) + 0.3, 1.1 * (1 - f) + 0.3, `rgba(255,244,190,${0.9 * (1 - f)})`); }      // it looks up: stars
  g.restore();
  const top = asleep ? 15 : 30 * size, hy = sy - top - 9;
  const s = signs[b.id];
  let shown = null;
  const vote = cur.meet && cur.meet.votes ? cur.meet.votes[b.id] : undefined;
  if (vote !== undefined && !say) shown = vote ? 'aye' : 'nay';        // the count: who was for it and who against, over every head
  else if (s && now < s.until) shown = s.kind;
  else if (asleep) shown = 'zzz';
  else if (A.live && !say && A.S.thoughts && (A.S.thoughts.next || []).includes(b.id)) shown = 'dots';      // its words are on their way
  else if (A.live && !say && !F.think && pondering(b.id)) shown = 'pondering';                             // a thought of its own is being written
  else if (!say && F.think && !F.full) shown = F.think.kind === 'plan' ? 'bulb' : 'thought';              // it has one, shown small: point at it to read it
  else if (!say && b.task === 'raise') shown = 'heart';
  else if (!say && b.asks) shown = 'wish';                                                                 // it stands and asks whoever watches for something
  else if (!say && b.ill != null) shown = 'ill';                                                           // a fever
  else if (!say && b.lost === 'astray') shown = 'cloud';                                                   // (something happens every day) a child lost in the forest
  else if (!say && b.tends && !b.moving) shown = 'heart';                                                  // it sits with someone who is ill
  else if (F.sign) shown = F.sign;
  else if (!say && (b.mood === 'hurt' || b.mood === 'angry')) shown = 'cloud';
  if (shown) emote(g, shown === 'whistle' ? 'note' : shown, shown === 'zzz' ? sx + 12 : sx, shown === 'zzz' ? sy - 20 : hy, t);
  F.shown = shown;
  labels.push({id: b.id, wx: sx, wy: sy, h: top + (shown && shown !== 'zzz' ? 14 : 0), name: b.name, office: b.office || '', tag: b.guest ? `${b.name} · ${b.guest}` : '', say, to: b.said_to, strong: b.id === A.selected || !!b.guest, hue: b.hue,
    think: F.full ? F.think : null});
}
/* Is the Tiiny writing a thought for this one right now (a plan, an evening thought, a passing thought)? */
function pondering(id) {
  const d = A.S.thoughts && A.S.thoughts.doing;
  return !!d && d.bot === id && ['plan', 'reflect', 'muse'].includes(d.kind);
}

/* A pen under the pointer, in words. */
function penWord(b, f) {
  const n = f ? f.n : 0;
  return (b.name ? `${b.name} (pen)` : 'a pen') + (n ? `: ${n} sheep` + (f.lambs ? `, ${f.lambs === 1 ? 'one of them a lamb' : f.lambs + ' of them lambs'}` : '') : ', empty');
}

/* ---- what lives beside them, on the page only: birds on the wing, and a deer at the forest's edge ----
   Neither is part of the world: nobody in the town knows of them, and they are never the same twice. Birds cross the
   picture in small flocks by day (in autumn in a wedge); a deer grazes where meadow meets forest, far from everyone,
   and is off into the trees when someone comes near. */
const wild = {birds: null, nextBirds: 0, deer: null, nextDeer: 0, edges: null, of: null, forced: null, fish: null, nextFish: 0, flies: [], nextFly: 0, glow: [], nextGlow: 0};
export function ambientForce(what) { wild.forced = what; wild.nextBirds = 0; wild.nextDeer = 0; wild.nextFish = 0; wild.nextFly = 0; wild.nextGlow = 0; if (what && what.deer) wild.deer = null; if (what && what.birds) wild.birds = null; }
function ambient(g, things, {now, t, cur, W, L, dark, at, seen, x0, x1, y0, y1, sparks}) {
  const rough = L.sky === 'storm' || (L.sky === 'snow' && L.wind > 0.5), rnd = Math.random, force = wild.forced || {};
  if (wild.of !== W.seed + ':' + W.name) { wild.of = W.seed + ':' + W.name; wild.edges = null; wild.birds = wild.deer = wild.fish = null; wild.flies = []; wild.glow = []; wild.nextBirds = now + 6000; wild.nextDeer = now + 9000; wild.nextFish = now + 3000; }
  const wet = L.sky === 'rain' || L.sky === 'storm' || L.sky === 'snow', pick = ch => {        // a tile of that kind somewhere in the picture, or none
    for (let i = 0; i < 14; i++) { const x = x0 + Math.floor(rnd() * (x1 - x0 + 1)), y = y0 + Math.floor(rnd() * (y1 - y0 + 1)); if ((W.rows[y] || '')[x] === ch && seen(x, y)) return [x, y]; }
    return null;
  };
  // a fish rises: a ring on the water, by day, while it is not frozen over
  if (!wild.fish && (force.fish || (now > wild.nextFish && dark < 0.5 && !rough && L.season !== 'winter' && A.live))) {
    const p = pick('~');
    if (p) wild.fish = {x: p[0] + rnd() * 0.5 - 0.25, y: p[1] + rnd() * 0.5 - 0.25, born: now};
    wild.nextFish = now + 3500 + rnd() * 6500;
    if (force.fish) wild.forced = {...wild.forced, fish: false};
  }
  if (wild.fish) {
    const F0 = wild.fish, f = (now - F0.born) / 1300;
    if (f >= 1) wild.fish = null;
    else things.push([F0.x + F0.y + 0.1, 0, () => {
      const [sx, sy] = iso(F0.x, F0.y);
      for (const k of [f, Math.max(0, f - 0.25)]) if (k > 0) { g.strokeStyle = `rgba(255,255,255,${0.7 * (1 - k)})`; g.lineWidth = 1.1; g.beginPath(); g.ellipse(sx, sy, 3 + k * 11, 1.5 + k * 5.5, 0, 0, 7); g.stroke(); }
      if (f < 0.36) {                  // the fish itself, in an arc out of the water and back
        const k = f / 0.36, up = Math.sin(k * Math.PI) * 7, fx0 = sx - 4 + k * 8, tilt = (k - 0.5) * 1.5;
        g.save(); g.translate(fx0, sy - up); g.rotate(tilt);
        oval(g, 0, 0, 3.6, 1.6, '#9fb4c4'); oval(g, 0.6, -0.4, 2.2, 0.7, '#c7d6e0'); poly(g, [-3.2, 0, -5.6, -1.8, -5.6, 1.8], '#8aa2b4'); oval(g, 2.2, -0.3, 0.4, 0.4, '#22303a');
        g.restore();
      }
    }]);
  }
  // butterflies over the meadow, by day, while things are in flower and nothing falls from the sky
  const flowering = (L.season === 'spring' || L.season === 'summer') && dark < 0.2 && !wet;
  wild.flies = wild.flies.filter(q => now < q.until && flowering);
  if ((force.flies || (flowering && now > wild.nextFly && A.live)) && wild.flies.length < (force.flies ? 5 : 4)) {
    const p = pick('.');
    if (p) wild.flies.push({x: p[0], y: p[1], phase: rnd() * 6.28, hue: [48, 20, 200, 300, 0][Math.floor(rnd() * 5)], born: now, until: now + 18000 + rnd() * 22000});
    wild.nextFly = now + 2500 + rnd() * 6000;
    if (force.flies && wild.flies.length >= 5) wild.forced = {...wild.forced, flies: false};
  }
  for (const q of wild.flies) {
    const wx = q.x + Math.sin(now / 1300 + q.phase) * 0.9 + Math.sin(now / 370 + q.phase * 2) * 0.15, wy = q.y + Math.cos(now / 1100 + q.phase) * 0.7;
    things.push([wx + wy + 0.45, 3, () => {
      const [sx, sy0] = iso(wx, wy), sy = sy0 - 12 - Math.sin(now / 240 + q.phase) * 3, flap = Math.abs(Math.sin(now / 70 + q.phase)), a = Math.min(1, (now - q.born) / 800, (q.until - now) / 800);
      g.globalAlpha = a;
      const wing = q.hue ? `hsl(${q.hue} 82% 62%)` : '#fff', edge = q.hue ? `hsl(${q.hue} 70% 40%)` : '#c9d2da';
      oval(g, sx, sy0 - 0.5, 2.2 + flap, 0.9, 'rgba(0,0,0,.10)');
      for (const s of [-1, 1]) {
        poly(g, [sx, sy - 0.6, sx + s * (1.6 + 3.6 * flap), sy - 4.2, sx + s * (1.9 + 4.2 * flap), sy - 0.4], wing, edge, 0.5);
        poly(g, [sx, sy + 0.2, sx + s * (1.2 + 2.8 * flap), sy + 0.4, sx + s * (0.9 + 2.2 * flap), sy + 3], wing, edge, 0.5);
      }
      line(g, [sx, sy - 2.2, sx, sy + 2.4], '#3a2f28', 0.9);
      g.globalAlpha = 1;
    }]);
  }
  // fireflies at the forest's edge on a summer night
  const warm = L.season === 'summer' && dark > 0.5 && !wet;
  if (!warm && !force.glow) wild.glow = [];
  else if ((force.glow || now > wild.nextGlow) && wild.glow.length < 30 && wild.edges && wild.edges.length) {       // (they come a few at a time, where the trees begin)
    const inView = wild.edges.filter(p => p[0] >= x0 && p[0] <= x1 && p[1] >= y0 && p[1] <= y1 && seen(p[0], p[1]));
    if (inView.length) { const p = inView[Math.floor(rnd() * inView.length)]; for (let i = 0; i < 3 && wild.glow.length < 30; i++) wild.glow.push({x: p[0] + (rnd() - 0.5) * 3, y: p[1] + (rnd() - 0.5) * 3, phase: rnd() * 6.28, until: now + 20000 + rnd() * 30000}); }
    wild.nextGlow = now + 250 + rnd() * 700;
  }
  wild.glow = wild.glow.filter(q => now < q.until && q.x >= x0 - 3 && q.x <= x1 + 3 && q.y >= y0 - 3 && q.y <= y1 + 3);
  for (const q of wild.glow) {
    const wx = q.x + Math.sin(now / 1900 + q.phase) * 0.5, wy = q.y + Math.cos(now / 1600 + q.phase * 1.3) * 0.5, [sx, sy] = iso(wx, wy);
    sparks.push([sx, sy - 9 - Math.sin(now / 800 + q.phase) * 4, Math.min(1, Math.max(0, Math.sin(now / 620 + q.phase * 3) + 0.25) * 1.3)]);
  }
  // birds
  if (!wild.birds && (force.birds || (now > wild.nextBirds && dark < 0.25 && !rough && A.live))) {
    const wedge = force.birds === 'wedge' || L.season === 'autumn' && rnd() < 0.6, n = wedge ? 7 : 3 + Math.floor(rnd() * 3), from = rnd() < 0.5 ? 1 : -1;
    const mx = (x0 + x1) / 2, my = (y0 + y1) / 2, span = Math.max(12, (x1 - x0 + y1 - y0) / 2), slant = (rnd() - 0.5) * 0.5;
    const start = [mx - from * span * 0.55, my + from * span * 0.55 * (1 - Math.abs(slant))], dir = [from * (1 + slant), -from * (1 - slant)];          // across the picture, from one side to the other
    wild.birds = {start, dir, born: now, ms: 9000 + span * 260, span: span * 1.1, wedge,
      each: Array.from({length: n}, (_, i) => wedge ? [-(Math.ceil(i / 2)) * 0.9, (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 0.75, i * 1.3] : [(rnd() - 0.5) * 3, (rnd() - 0.5) * 3, rnd() * 6])};
    if (force.birds) wild.forced = {...force, birds: false};
  }
  const B = wild.birds;
  if (B) {
    const f = (now - B.born) / B.ms;
    if (f >= 1) { wild.birds = null; wild.nextBirds = now + (L.season === 'winter' ? 90000 : 30000) + rnd() * 50000; }
    else {
      const len = Math.hypot(B.dir[0], B.dir[1]), ux = B.dir[0] / len, uy = B.dir[1] / len;
      things.push([1e8, 8, () => {
        for (const [back, side, phase] of B.each) {
          const wx = B.start[0] + ux * (f * B.span + back) - uy * side, wy = B.start[1] + uy * (f * B.span + back) + ux * side, [sx, sy] = iso(wx, wy);
          oval(g, sx, sy, 3, 1.3, `rgba(0,0,0,${0.1 * (1 - dark)})`);                 // its shadow goes over the land
          drawBird(g, sx, sy - 74 - Math.sin(now / 900 + phase) * 4, now, phase, 1, dark > 0.5 ? 'rgba(20,22,30,.7)' : 'rgba(40,44,52,.82)');
        }
      }]);
    }
  }
  // a deer
  if (!wild.edges) {                             // where meadow meets forest
    wild.edges = [];
    const rows = W.rows, h = rows.length, w = rows[0].length;
    for (let y = 2; y < h - 2; y++) for (let x = 2; x < w - 2; x++)
      if (rows[y][x] === '.' && [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) => rows[y + dy][x + dx] === 'f')) wild.edges.push([x, y]);
  }
  const folk = cur.folk.map(b => at[b.id] || [b.x, b.y]), far = (p, least) => folk.every(q => Math.abs(q[0] - p[0]) + Math.abs(q[1] - p[1]) >= least) && cur.buildings.every(b => Math.abs(b.x - p[0]) + Math.abs(b.y - p[1]) >= 5);
  if (!wild.deer && (force.deer || (now > wild.nextDeer && dark < 0.6 && !rough && A.live)) && wild.edges.length) {
    const want = force.deer && force.deer.length ? [force.deer] : wild.edges.filter(p => far(p, 9));
    const inView = want.filter(p => p[0] >= x0 + 2 && p[0] <= x1 - 2 && p[1] >= y0 + 2 && p[1] <= y1 - 2), pool = inView.length && rnd() < 0.8 ? inView : want;
    if (pool.length) {
      const p = pool[Math.floor(rnd() * pool.length)], rows = W.rows;
      const wood = [[1, 0], [-1, 0], [0, 1], [0, -1]].find(([dx, dy]) => (rows[p[1] + dy] || '')[p[0] + dx] === 'f') || [1, 0];
      wild.deer = {x: p[0], y: p[1], wood, born: now, until: now + 50000 + rnd() * 70000, state: 'graze', stag: rnd() < 0.4, face: rnd() < 0.5 ? 1 : -1, fled: 0};
    } else wild.nextDeer = now + 20000;
    if (force.deer) wild.forced = {...force, deer: null};
  }
  const D = wild.deer;
  if (D) {
    if (D.state !== 'run') {
      const near = folk.reduce((m, q) => Math.min(m, Math.abs(q[0] - D.x) + Math.abs(q[1] - D.y)), 99);
      D.state = near < 9 ? 'alert' : 'graze';
      if (near < 6 || now > D.until || dark > 0.75 || rough) { D.state = 'run'; D.fled = now; D.face = D.wood[0] - D.wood[1] > 0 ? 1 : -1; }
    }
    const k = D.state === 'run' ? Math.min(1, (now - D.fled) / 1500) : 0, wx = D.x + D.wood[0] * k * 5, wy = D.y + D.wood[1] * k * 5;
    if (k >= 1) { wild.deer = null; wild.nextDeer = now + 60000 + rnd() * 90000; }
    else if (seen(wx, wy)) things.push([wx + wy + 0.25, 2, () => {
      const [sx, sy] = iso(wx, wy);
      g.save(); g.globalAlpha = Math.min(1, (now - D.born) / 900) * (1 - k * k); g.translate(sx, sy); g.scale(1.5, 1.5);
      drawDeer(g, 0, 0, {t: now, dir: D.face, pose: D.state, stride: now / 55, stag: D.stag});
      g.restore();
    }]);
  }
  shown.wild = {birds: wild.birds ? wild.birds.each.length : 0, deer: wild.deer ? [wild.deer.x, wild.deer.y, wild.deer.state] : null, fish: !!wild.fish, flies: wild.flies.length, glow: wild.glow.length};
}

function draw(t) {
  requestAnimationFrame(draw);
  const W = A.W;
  if (!play.frames.length || !W || !cv) return;
  const now = performance.now(), dpr = (window.devicePixelRatio || 1) * sharpness(now), cw = cv.clientWidth, ch = cv.clientHeight;
  if (cv.width !== Math.round(cw * dpr) || cv.height !== Math.round(ch * dpr)) { cv.width = Math.round(cw * dpr); cv.height = Math.round(ch * dpr); }
  const g = cv.getContext('2d', {alpha: false});       // (nothing shows through the town: said once, it saves the browser blending it with the page)
  advance(now);
  const cur = frameAt(play.t), frameMs = Math.max(1, Math.min(120, now - (draw.last || now)));
  draw.last = now;
  if (cur.t !== play.told) { play.told = cur.t; told(cur); }
  const at = {}, tile = {};
  for (const b of cur.folk) {
    const p = where(b.id, play.t) || spot(b);
    const G = gait[b.id] || (gait[b.id] = {x: p[0], y: p[1], stride: b.hue || 0, face: 1, turn: 0, speed: 0, walking: false});
    const dx = p[0] - G.x, dy = p[1] - G.y, d = Math.hypot(dx, dy);
    if (d < 3) {                                           // (further than that in one drawing is a jump in time, not a walk)
      G.stride += d * 9.4;                                 // its feet keep step with the ground it covers
      const side = dx - dy;                                // to the right on the screen, or to the left
      if (Math.abs(side) > 0.003 && (side > 0 ? 1 : -1) !== G.face) { if (!G.turn) G.turn = now; if (now - G.turn > 170) { G.face = -G.face; G.turn = 0; } } else G.turn = 0;
      if (play.frames.length > 2 && d > play.worst) play.worst = d;
      if (d > 0.6) play.jumps++;
    }
    G.speed = d >= 3 ? 0 : G.speed * 0.75 + (d / frameMs) * 0.25;
    G.walking = G.speed * W.seconds_per_tick * 1000 > 0.06;      // more than a sixteenth of a tile per tick
    G.x = p[0]; G.y = p[1];
    at[b.id] = [p[0], p[1]];
    if (!G.walking && !b.moving) (tile[b.x + ',' + b.y] = tile[b.x + ',' + b.y] || []).push(b);
  }
  for (const id of Object.keys(gait)) if (!cur.by[id]) { delete gait[id]; delete aside[id]; delete drawnAt[id]; delete fx[id]; delete lead[id]; }
  const sites = new Set(cur.buildings.filter(b => b.kind !== 'field' && !(b.kind === 'bridge' && b.done)).map(b => b.x + ',' + b.y));
  const rising = new Map((cur.walling || []).map(([i, p, need]) => [i, [p, need]]));       // the parts of the wall that are being built just now
  if (wall) for (const [i] of rising) if (wall.parts[i]) sites.add(wall.parts[i].tiles[0].join());
  for (const b of cur.folk) {                              // whoever walks is on its way: nothing pushes it aside
    const o = aside[b.id] = aside[b.id] || [0, 0];
    if (gait[b.id].walking || b.moving) { o[0] *= 0.85; o[1] *= 0.85; at[b.id][0] += o[0]; at[b.id][1] += o[1]; }
  }
  for (const [key, here] of Object.entries(tile)) here.forEach((b, i) => {
    // several who stand on one tile stand side by side; around a building they work on, in front of it; whoever sleeps inside stays inside
    const n = here.length, awake = !(b.task === 'rest'), r = sites.has(key) && awake ? 0.8 : n > 1 ? Math.min(0.8, 0.2 + 0.1 * n) : 0;
    const turn = sites.has(key) ? 0.45 + (i + 0.5) * 2.2 / n : 0.6 + i * 6.283 / n;
    const want = r ? [r * Math.cos(turn), r * Math.sin(turn)] : [0, 0], o = aside[b.id];
    o[0] += (want[0] - o[0]) * 0.1; o[1] += (want[1] - o[1]) * 0.1;
    at[b.id][0] += o[0]; at[b.id][1] += o[1];
    if (b.task === 'attend' && cur.meet) {                                     // at the assembly everyone looks at the fire
      const d = (cur.meet.x - at[b.id][0]) - (cur.meet.y - at[b.id][1]);
      if (Math.abs(d) > 0.05) gait[b.id].face = d > 0 ? 1 : -1;
    }
    if (b.task === 'talk' || b.pause) {                                        // two who talk look at each other
      const other = cur.folk.find(x => b.task === 'talk' ? x.id === b.arg : x.task === 'talk' && x.arg === b.id && !x.moving);
      if (other && at[other.id]) { const d = (at[other.id][0] - at[b.id][0]) - (at[other.id][1] - at[b.id][1]); if (Math.abs(d) > 0.05) gait[b.id].face = d > 0 ? 1 : -1; }
    }
  });
  for (const b of cur.folk) drawnAt[b.id] = at[b.id];
  if (cam.to) {                               // gliding to a place someone asked to see (and closer, if that was asked: both are seen through to the end)
    const k = 1 - Math.pow(1 - (cam.to.fast ? 0.2 : 0.12), frameMs / 16.7);
    cam.x += (cam.to.x - cam.x) * k; cam.y += (cam.to.y - cam.y) * k;
    if (cam.to.z) cam.z += (cam.to.z - cam.z) * k;
    if (Math.abs(cam.to.x - cam.x) + Math.abs(cam.to.y - cam.y) < 0.02 && (!cam.to.z || Math.abs(cam.to.z - cam.z) < 0.01)) cam.to = null;
  } else if (cam.follow && A.selected && at[A.selected]) { cam.x += (at[A.selected][0] - cam.x) * 0.08; cam.y += (at[A.selected][1] - cam.y) * 0.08; }
  if (cam.zto) { cam.z += (cam.zto - cam.z) * 0.05; if (Math.abs(cam.zto - cam.z) < 0.01) cam.zto = null; }
  const z = cam.z, [cx0, cy0] = iso(cam.x, cam.y);
  const cx = cx0 - (inset.left - inset.right) / 2 / z, cy = cy0 - (inset.top - inset.bottom - inset.bar) / 2 / z;      // look at the middle of what the panels leave free
  const world = () => g.setTransform(dpr * z, 0, 0, dpr * z, cv.width / 2 - cx * z * dpr, cv.height / 2 - cy * z * dpr);
  const toScreen = (wx, wy) => [(wx - cx) * z + cw / 2, (wy - cy) * z + ch / 2];
  g.setTransform(1, 0, 0, 1, 0, 0);
  if (!(ground.on && z * dpr <= MOST * 1.0001)) { g.fillStyle = BEYOND; g.fillRect(0, 0, cv.width, cv.height); }       // (the patches cover the whole picture themselves)
  world();
  const hw = cw / 2 / z, hh = ch / 2 / z + 70;
  const cs = [uniso(cx - hw, cy - hh), uniso(cx + hw, cy - hh), uniso(cx - hw, cy + hh), uniso(cx + hw, cy + hh)];
  const x0 = Math.max(0, Math.floor(Math.min(...cs.map(c => c[0]))) - 1), x1 = Math.min(W.size[0] - 1, Math.ceil(Math.max(...cs.map(c => c[0]))) + 1);
  const y0 = Math.max(0, Math.floor(Math.min(...cs.map(c => c[1]))) - 1), y1 = Math.min(W.size[1] - 1, Math.ceil(Math.max(...cs.map(c => c[1]))) + 1);
  const seen = (x, y) => { const [sx, sy] = iso(x, y); return Math.abs(sx - cx) < hw + TW && Math.abs(sy - cy) < hh + TH; };
  const things = [], L = lookOf(cur, W, play.t - cur.t);                 // the season, the snow that lies, the wind
  const m0 = cur.clock.minute + (play.t - cur.t), light = lightOf(((m0 % W.day) + W.day) % W.day, L.season, W), dusk0 = light.dark;      // how dark it is, and how warm the light (for the lanterns, and the picture)
  const whose = A.thoughts || 'all';                                     // whose thoughts are shown over heads: everyone's, only the followed one's, nobody's
  const lamps = [], shine = [];          // the lanterns that burn, and where the moon lies on the water
  const decks = new Map();               // the planks of the bridges, tile by tile: laid from the town's own shore outward
  for (const b of cur.buildings) if (b.kind === 'bridge' && b.span && b.span.length) {
    const n = b.span.length, built = b.done ? n : Object.keys(b.need || {}).length ? 0 : b.p * n, along = [b.span[0][0] - b.x, b.span[0][1] - b.y];
    b.span.forEach(([x, y], i) => decks.set(x + ',' + y, {along, k: Math.max(0, Math.min(1, built - i))}));
  }
  // The ground: from its ready pictures, patch by patch (see above); drawn tile by tile from very close, and for a patch whose picture is not made yet.
  landIndex(W);
  const S = z * dpr, ex = cv.width / 2 - cx * z * dpr, ey = cv.height / 2 - cy * z * dpr;      // the world's own measure on this canvas, as numbers: a ready picture is set down on whole pixels
  const inView = [];                     // the patches in the picture, and a little past its edge: a tree that stands just outside still reaches in
  for (let iy = Math.floor((cy - hh - TH) / PH); iy <= Math.floor((cy + hh + TH) / PH); iy++) for (let ix = Math.floor((cx - hw - TW) / PW); ix <= Math.floor((cx + hw + TW) / PW); ix++) inView.push([ix, iy, ix + ',' + iy]);
  if (S !== ground.asked) { ground.asked = S; ground.since = now; }
  const room = Math.sqrt(BUDGET / (Math.max(1, inView.length) * PW * PH)), fits = room >= Math.min(S, MOST) ? Math.min(S, MOST) : Math.max(0.25, Math.floor(room * 4) / 4);
  if (!ground.scale || (now - ground.since > 140 && Math.abs(fits - ground.scale) > 1e-6)) { ground.scale = fits; ground.sprites.clear(); ground.inked = 0; }       // (while the view is still coming closer, what there is is shown at the new size)
  const sig = L.season + L.from + Math.round(L.mix * 24) + ':' + Math.round(L.snow * 24) + ':' + L.dry + (L.world ? ':' + L.world.climate : '');
  if (sig !== ground.sig) { ground.sig = sig; ground.sprites.clear(); ground.inked = 0; ground.L = look(L.season, {from: L.from, mix: Math.round(L.mix * 24) / 24, snow: Math.round(L.snow * 24) / 24, sky: L.sky, rows: L.rows, dry: L.dry, world: L.world}); }
  const ready = ground.on && S <= MOST * 1.0001, exact = Math.abs(S - ground.scale) < 1e-6;
  const tileAt = (x, y) => {
    drawTile(g, x, y, W.rows[y][x], t, L);
    const way = trod.get(x + ',' + y);
    if (way) drawWay(g, x, y, way, waysTo(x, y), L, false, false, 0);
  };
  cache.patches = cache.baked = cache.live = 0;
  if (ready) {
    let unit = false;                    // is the canvas in whole pixels just now?
    for (const [ix, iy, k] of inView) {
      let e = ground.at.get(k);
      if ((!e || e.s !== ground.scale || e.sig !== ground.sig || ground.dirty.has(k)) && cache.baked < 8) { e = bake(ix, iy, ground.scale, ground.L, e); ground.at.set(k, e); ground.dirty.delete(k); cache.baked++; }
      if (!e) {                          // no picture of it yet, and enough were made for this one: its tiles as they are, cut to the patch
        if (unit) { world(); unit = false; }
        g.save(); g.beginPath(); g.rect(ix * PW - 1 / S, iy * PH - 1 / S, PW + 2 / S, PH + 2 / S); g.clip();
        g.fillStyle = BEYOND; g.fillRect(ix * PW - 1 / S, iy * PH - 1 / S, PW + 2 / S, PH + 2 / S);
        tilesIn(W, ix * PW, iy * PH, ix * PW + PW, iy * PH + PH, tileAt);
        g.restore(); cache.live++; continue;
      }
      e.used = now;
      if (!e.none) cache.patches++;
      if (Math.abs(e.s - S) < 1e-6) { if (!unit) { g.setTransform(1, 0, 0, 1, 0, 0); unit = true; } g.drawImage(e.cv, Math.round(e.left * S + ex), Math.round(e.top * S + ey)); }
      else { if (unit) { world(); unit = false; } g.drawImage(e.cv, e.left, e.top, e.cv.width / e.s, e.cv.height / e.s); }
    }
    world();
    if (z >= 0.9) for (const [, , k] of inView) for (const [x, y] of ground.water.get(k) || []) if (seen(x, y)) drawTile(g, x, y, '~', t, L);       // water close by moves
    if (now - ground.swept > 2000) { ground.swept = now; for (const [k, e] of ground.at) if (now - e.used > 6000) ground.at.delete(k); }
  } else for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) if (seen(x, y)) tileAt(x, y);
  shown.dry = L.dry || 0; shown.fires = cur.buildings.filter(b => b.fire).map(b => b.id); shown.blizzard = !!(cur.sky && cur.sky.blizzard);       // (for whoever checks what it draws)
  if (cur.calamity && cur.calamity.kind === 'flood' && cur.calamity.upon) {       // a flood: the water stands over the land beside it
    g.save(); g.globalAlpha = 0.72;
    for (const [x, y] of shoreOf(W)) if (x >= x0 && x <= x1 && y >= y0 && y <= y1 && seen(x, y)) drawTile(g, x, y, '~', t, L);
    g.restore(); shown.flood = true;
  } else shown.flood = false;
  for (const [k, deck] of decks) { const [x, y] = k.split(',').map(Number); if (seen(x, y)) drawDeck(g, x, y, deck, L); }
  if ((cur.age || 0) >= 2) for (const [, , k] of inView) for (const [x, y] of ground.lamps.get(k) || []) if (seen(x, y)) { drawLamp(g, x, y, dusk0 > 0.5, t); if (dusk0 > 0.5) lamps.push([x, y]); }
  if (dusk0 > 0.5) for (const [, , k] of inView) for (const [x, y] of ground.shine.get(k) || []) if (seen(x, y)) shine.push([x, y]);
  const lkey = nodesV + '|' + inView[0][2] + '|' + inView[inView.length - 1][2];           // what grows in those patches, from the back of the picture to the front
  if (lkey !== ground.listKey) {
    ground.listKey = lkey; ground.list = [];
    for (const [, , k] of inView) for (const n of ground.nodes.get(k) || []) ground.list.push(n);
    ground.list.sort((a, b) => a.key - b.key || a.y - b.y);
  }
  const m = cur.clock.minute + (play.t - cur.t), [dusk, dawn] = W.night;
  const dark = light.dark;
  const me = A.selected && cur.by[A.selected];
  // What they do when nothing is asked of them, on the page only: two children with nothing to do chase each other (one
  // alone skips about where it stands), a feast is danced round its fire, and of an evening whoever idles by the fire sits down.
  const poses = {};
  const still = b => !b.moving && !gait[b.id].walking;
  const kids = cur.bots.filter(b => b.stage === 'child' && (!b.task || b.task === 'idle') && still(b));
  for (const k of kids) {
    const mate = kids.find(o => o !== k && Math.abs(o.x - k.x) + Math.abs(o.y - k.y) <= 3);
    if (!mate) {
      const turn = t / 760 + k.hue, r = 0.3 + 0.08 * Math.sin(t / 1900 + k.hue);
      poses[k.id] = {run: true, alone: true, to: [k.x + Math.cos(turn) * r, k.y + Math.sin(turn) * r], face: -Math.sin(turn) - Math.cos(turn) > 0 ? 1 : -1};
      continue;
    }
    const turn = t / 520 + (k.id < mate.id ? 0 : Math.PI);
    poses[k.id] = {run: true, to: [(k.x + mate.x) / 2 + Math.cos(turn) * 0.62, (k.y + mate.y) / 2 + Math.sin(turn) * 0.62], face: -Math.sin(turn) - Math.cos(turn) > 0 ? 1 : -1};
  }
  if (cur.meet && cur.meet.kind === 'feast' && cur.meet.open) {              // the ring: nine at the most in the inner one, the others in a wider one that goes the other way
    const ring = cur.bots.filter(b => b.task === 'attend' && still(b) && Math.abs(b.x - cur.meet.x) + Math.abs(b.y - cur.meet.y) <= 6).sort((a, b) => (a.id < b.id ? -1 : 1));
    const inner = Math.min(ring.length, 9), outer = ring.length - inner;
    ring.forEach((b, i) => {
      const out = i >= inner, n = out ? outer : inner, way = out ? -1 : 1, r = out ? 2.15 : n > 6 ? 1.45 : 1.2;
      const a0 = way * t / 2400 + (out ? i - inner : i) * 6.2832 / n;
      poses[b.id] = {dance: true, to: [cur.meet.x + Math.cos(a0) * r, cur.meet.y + Math.sin(a0) * r], face: way * (-Math.sin(a0) - Math.cos(a0)) > 0 ? 1 : -1};
    });
  }
  if (m >= dusk - 120 || dark > 0.25) { const fires = cur.buildings.filter(b => b.kind === 'meeting_place' && b.done);        // from two hours before nightfall on
    for (const b of cur.bots) if ((!b.task || b.task === 'idle') && !b.moving && !gait[b.id].walking && !poses[b.id]) {
      const f = fires.find(f => Math.abs(f.x - b.x) + Math.abs(f.y - b.y) <= 3), d = f ? (f.x - at[b.id][0]) - (f.y - at[b.id][1]) : 0;
      if (f) poses[b.id] = {sit: true, face: Math.abs(d) > 0.05 ? (d > 0 ? 1 : -1) : 0};         // and looks into the fire
    } }
  const R = W.rows, wet = (x, y) => R[y] && (R[y][x] === '~' || R[y][x] === ':');      // (lives of their own) free time: by the water, in it, on the ice, with the children, at somebody's work
  const toWater = b => [[1, 0], [-1, 0], [0, 1], [0, -1]].find(([dx, dy]) => wet(b.x + dx, b.y + dy)) || [0.4, 0.4];
  for (const b of cur.bots) if (b.task === 'leisure' && still(b) && !poses[b.id]) {
    const kind = String(b.arg).split(':')[0], [dx, dy] = toWater(b), side = (dx - dy) > 0 ? 1 : -1;
    if (kind === 'fish' || kind === 'sing') poses[b.id] = {sit: true, face: side, to: [b.x + dx * 0.3, b.y + dy * 0.3]};
    else if (kind === 'swim') poses[b.id] = {bath: 'lake', face: side, to: [b.x + dx * (0.85 + 0.12 * Math.sin(t / 900 + b.hue)), b.y + dy * (0.85 + 0.12 * Math.cos(t / 1100 + b.hue))]};
    else if (kind === 'skate') { const f = Math.sin(t / 700 + b.hue); poses[b.id] = {run: true, face: f > 0 ? side : -side, to: [b.x + dx * (0.9 + 0.5 * f) + dy * 0.4 * Math.cos(t / 700), b.y + dy * (0.9 + 0.5 * f) + dx * 0.4 * Math.cos(t / 700)]}; }
    else if (kind === 'play') { const kid = cur.bots.filter(o => o.stage === 'child').sort((p, q) => (Math.abs(p.x - b.x) + Math.abs(p.y - b.y)) - (Math.abs(q.x - b.x) + Math.abs(q.y - b.y)))[0];
      const turn = t / 600 + b.hue, c = kid ? [(kid.x + b.x) / 2, (kid.y + b.y) / 2] : [b.x, b.y]; poses[b.id] = {run: true, to: [c[0] + Math.cos(turn) * 0.7, c[1] + Math.sin(turn) * 0.7], face: -Math.sin(turn) - Math.cos(turn) > 0 ? 1 : -1}; }
    else poses[b.id] = {sit: true, flowers: kind === 'flowers', whittle: kind === 'whittle', stars: kind === 'stars', face: 0};
  }
  for (const b of cur.bots) if (b.task === 'outing' && still(b)) {           // out at one of the land's places: in the warm water, under the tree, up on the ledge
    const q = places.find(q => q.id === b.arg && q.x === b.x && q.y === b.y);
    const [fx, fy] = (q && q.face) || [1, 0], swim = q && q.kind === 'waterfall' && L.season === 'summer';
    if (q && q.kind === 'ruins') poses[b.id] = {to: [b.x + 0.85, b.y - 0.35], face: -1};                                  // (8.4) beside the old walls, looking at them (not in front: they are low)
    else if (q && q.kind === 'cave') poses[b.id] = {to: [b.x + fx * 0.9 - fy * 0.3, b.y + fy * 0.9 - fx * 0.3], face: fx ? -1 : 1};      // beside the cave's mouth, a torch in hand
    else if (q && (q.kind === 'waterfall' || q.kind === 'pond')) poses[b.id] = swim ? {sit: true, bath: true, to: [b.x + fx * 0.72, b.y + fy * 0.72]} : {sit: true, to: [b.x + fx * 0.3 - fy * 0.15, b.y + fy * 0.3 - fx * 0.15], face: fx ? 1 : -1};
    else if (q && q.kind !== 'beetree') poses[b.id] = q.kind === 'crag' ? {up: 21, to: [b.x + 0.16, b.y - 0.1]} : {sit: true, bath: q.kind === 'spring', to: q.kind === 'spring' ? [b.x, b.y] : [b.x + 0.2, b.y + 0.38]};
  }
  const bard = (cur.guests || []).find(q => q.guest === 'bard'), bear = (cur.beasts || []).find(q => q.kind === 'bear'), tl = (cur.tales && cur.tales.now) || [];      // (something happens every day)
  const toward = (b, x, y) => (x - b.x) - (y - b.y) > 0 ? 1 : -1, racing = tl.some(i => i.kind === 'race' && i.stage === 'running');
  for (const b of cur.bots) if (!poses[b.id]) {
    if (b.task === 'listen' && still(b)) poses[b.id] = {sit: true, face: bard ? toward(b, bard.x, bard.y) : 0};          // round the fire, listening to the bard
    else if (b.task === 'race' && racing && b.moving) poses[b.id] = {run: true};                                          // running the race
    else if (b.task === 'chase' && still(b) && bear) poses[b.id] = {dance: true, face: toward(b, bear.x, bear.y)};       // shouting and waving at the bear
    else if (b.task === 'lost' && b.lost === 'astray' && still(b)) poses[b.id] = {sit: true, face: 0};                    // a lost child sits down under a tree
  }
  for (const b of cur.bots) {            // into a game or a ring and out of it again without a jump
    const q = poses[b.id], o = lead[b.id] = lead[b.id] || [0, 0], want = q && q.to ? [q.to[0] - at[b.id][0], q.to[1] - at[b.id][1]] : [0, 0];
    o[0] += (want[0] - o[0]) * 0.14; o[1] += (want[1] - o[1]) * 0.14;
    if (!q && Math.abs(o[0]) + Math.abs(o[1]) < 0.02) { delete lead[b.id]; continue; }
    at[b.id] = [at[b.id][0] + o[0], at[b.id][1] + o[1]]; drawnAt[b.id] = at[b.id];
  }
  shown.poses = Object.fromEntries(Object.entries(poses).map(([id, q]) => [id, q.alone ? 'skip' : q.run ? 'play' : q.dance ? 'dance' : q.up ? 'lookout' : q.bath === 'lake' ? 'swim' : q.bath ? 'bathe'
    : q.whittle ? 'whittle' : q.flowers ? 'flowers' : q.stars ? 'stars' : q.sit ? 'sit' : 'stand']));
  // Who is where: whoever sleeps at home is indoors; a home's window is lit at night while someone who lives there is
  // up, a workplace's while someone is at work inside. Light falls on the ground from all of these (drawn last).
  const house = Object.fromEntries(cur.buildings.map(b => [b.id, b])), lit = {}, abed = {}, lights = [], glints = [];
  indoors = new Set();
  for (const b of cur.bots) {
    const h = b.home && house[b.home];
    if (h && h.done && HOMES.has(h.kind)) {
      if (b.task === 'rest' && !b.moving && !gait[b.id].walking && b.x === h.x && b.y === h.y) { (abed[h.id] = abed[h.id] || []).push(b.name); if (b.id !== A.selected) indoors.add(b.id); }
      else if (b.task !== 'rest' || b.moving || gait[b.id].walking) lit[h.id] = true;       // (whoever fell asleep somewhere else keeps no light burning at home)
    }
    if (b.task === 'make' && !b.moving && house[b.at]) lit[b.at] = true;
  }
  const moon = cur.clock.moon == null ? 2 : cur.clock.moon, moonlight = 1 - Math.abs(4 - moon) / 4;       // 0 with no moon, 1 when it is full
  const folks = {};                      // who lives where: a home shows it (the trade one of them is known for; a child)
  for (const b of cur.bots) if (b.home) (folks[b.home] = folks[b.home] || []).push(b);
  shown.patina = {}; shown.wear = {}; shown.lanterns = 0;
  for (const b of cur.buildings) if (seen(b.x, b.y)) things.push([b.x + b.y, b.kind === 'field' ? -1 : 1, () => {
    const born = seenAt[b.id], fin = doneAt[b.id], [sx, sy] = iso(b.x, b.y);
    let s = 1;
    if (born && now - born < 500) { const f = (now - born) / 500; s = 0.4 + 0.6 * (1 - Math.pow(1 - f, 3)) + Math.sin(f * Math.PI) * 0.12; }
    if (fin && now - fin < 700) { const f = (now - fin) / 700; s = 1 + Math.sin(f * Math.PI) * 0.12; }
    if (s !== 1) { g.save(); g.translate(sx, sy); g.scale(s, s); g.translate(-sx, -sy); }
    if (hover === b.id) { g.save(); g.globalAlpha = 0.9; oval(g, sx, sy + 2, 36, 17, 'rgba(255,240,170,.35)'); g.restore(); }
    const glow = dark > 0.3 && !!lit[b.id] && b.done, age = b.done ? (cur.t - (b.stands == null ? b.since || 0 : b.stands)) / W.day : 0;
    const benv = {world: W.look, L, t, age, night: dark > 0.5, lit: glow, hue: b.hue, cost: (W.buildings[b.kind] || {}).cost || {}, snow: L.snow, gathered: !!cur.meet && cur.meet.site === b.id, flock: flocks[b.id], laws: cur.laws,
      scorched: b.scorched != null ? Math.max(0, 1 - (cur.t - b.scorched) / (4 * W.day)) : 0,
      water: b.kind === 'jetty' ? [[1, 0], [0, 1], [-1, 0], [0, -1]].find(([dx, dy]) => (W.rows[b.y + dy] || '')[b.x + dx] === '~') || [1, 0] : null, frozen: L.season === 'winter' && L.mix > 0.5};
    drawBuilding(g, b, benv);
    const worn = drawWear(g, b, benv).concat(benv.wore || []);              // (8.4) what the years have done to it
    if (worn.length) shown.wear[b.id] = worn;
    if (b.done && HOMES.has(b.kind)) {                                       // what has gathered round a home, with time and with who lives there
      const mine = folks[b.id] || [], known = b.kind === 'house' ? mine.filter(x => (b.owners || []).includes(x.id)).concat(mine) : mine;
      const got = drawPatina(g, b, {t, L, world: W.look, snow: L.snow, laws: cur.laws, home: {age, trade: (known.find(x => x.trade) || {}).trade || '', child: mine.some(x => x.stage === 'child')}});
      if (got.length) shown.patina[b.id] = got;
    }
    if (s !== 1) g.restore();
    if (b.fire) { drawFlames(g, b, t, b.fire); lights.push([sx, sy - 8, 70 + 50 * b.fire, 0.75, true]); }      // it burns
    if (glow) lights.push([sx + 6, sy + 7, HOMES.has(b.kind) ? 54 : 44, 0.5, b.kind === 'workshop' || b.kind === 'smithy' || b.kind === 'kiln']);
    if (b.kind === 'meeting_place' && b.done && (dark > 0.3 || (cur.meet && cur.meet.site === b.id))) lights.push([sx, sy, 92, 0.6, true]);
    if (b.kind === 'bridge' && b.done && dark > 0.5) lights.push([sx, sy - 4, 30, 0.3]);
    if (cur.laws && cur.laws.lanterns && b.done && dark > 0.5 && DOORS.has(b.kind)) { lights.push([sx + 12, sy - 1, 26, 0.3]); shown.lanterns++; }
    const asleep = abed[b.id];                                               // whoever sleeps inside: a "zz" from the roof for each, three at the most
    if (asleep) for (let i = 0; i < Math.min(3, asleep.length); i++) emote(g, 'zzz', sx + 8 + i * 9, sy - buildingBox(b)[2] - 4 - i * 6 - ((t / 700 + i * 0.37) % 1) * 5, t + i * 400);
    if (fin && now - fin < 1400) for (let i = 0; i < 9; i++) {                 // a few sparks when the last nail is in
      const f = (now - fin) / 1400, a = i * 0.7, r = 14 + f * 34;
      oval(g, sx + Math.cos(a) * r, sy - buildingBox(b)[2] * 0.6 + Math.sin(a) * r * 0.55 - f * 10, 2.2 * (1 - f), 2.2 * (1 - f), ['#ffd76a', '#fff', '#f08a2c'][i % 3]);
    }
    const far = !b.done ? b.p : b.up ? b.up.p : null;                          // how far it is: of a site, and of a house that is being raised
    if (far != null) { g.fillStyle = 'rgba(30,22,14,.55)'; g.beginPath(); g.roundRect(sx - 17, sy + 13, 34, 5, 2.5); g.fill(); g.fillStyle = '#ffd76a'; g.beginPath(); g.roundRect(sx - 16, sy + 14, Math.max(2, 32 * far), 3, 1.5); g.fill(); }
  }]);
  if (wall) wall.parts.forEach((q, i) => {                                      // the town's wall: what stands, what is rising, and the line that is marked out
    const [bx0, by0, bx1, by1] = wall.box, at = rising.get(i), k = q.done ? 1 : at ? at[0] : 0;
    q.tiles.forEach(([x, y], j) => {
      if (!seen(x, y)) return;
      const along = q.along ? q.along[j] : y === by0 || y === by1 ? 'x' : 'y';          // the top and the bottom of the ring run along x, its sides along y (a wall that follows its town says for each tile)
      things.push([x + y, 1, () => {
        drawWallTile(g, x, y, {kind: q.kind, along, k, begun: !!at, hue: wall.hue}, {t, night: dark > 0.5, snow: L.snow, laws: cur.laws});
        if (at && j === 0) { const [sx, sy] = iso(x, y); g.fillStyle = 'rgba(30,22,14,.55)'; g.beginPath(); g.roundRect(sx - 17, sy + 13, 34, 5, 2.5); g.fill(); g.fillStyle = '#ffd76a'; g.beginPath(); g.roundRect(sx - 16, sy + 14, Math.max(2, 32 * at[0]), 3, 1.5); g.fill(); }
      }]);
    });
  });
  if (cur.meet && !cur.meet.site && cur.meet.kind !== 'funeral' && seen(cur.meet.x, cur.meet.y)) things.push([cur.meet.x + cur.meet.y, 1, () => { drawCampfire(g, cur.meet.x, cur.meet.y, t); lights.push([...iso(cur.meet.x, cur.meet.y), 92, 0.6, true]); }]);
  if (cur.meet && cur.meet.kind === 'feast' && seen(cur.meet.x, cur.meet.y)) things.push([cur.meet.x + cur.meet.y - 2.6, 1, () => drawGarland(g, cur.meet.x, cur.meet.y, t, dark > 0.5)]);       // a feast: lanterns on a string round the fire
  const gift = cur.watch && cur.watch.gift;                                    // what whoever watches left by the fire: a crate that nobody brought
  if (gift && seen(gift.pos[0], gift.pos[1])) things.push([gift.pos[0] + gift.pos[1] + 0.95, 1, () => { drawCrate(g, gift.pos[0] + 0.66, gift.pos[1] + 0.3, gift.what, t); lights.push([...iso(gift.pos[0] + 0.66, gift.pos[1] + 0.3), 24, 0.3]); }]);
  shown.gift = gift ? gift.what : null;
  for (const q of places) if (seen(q.x, q.y)) things.push([q.x + q.y, 0, () => {       // the places someone has found out on the land
    if (hover === 'place:' + q.id) oval(g, ...iso(q.x, q.y), 30, 14, 'rgba(255,240,170,.35)');
    drawPlace(g, q.x, q.y, q.kind, {L, t, night: dark > 0.5, stock: (nodes.get(q.x + ',' + q.y) || [0, 0])[1], face: q.face});
  }]);
  shown.places = places.filter(q => seen(q.x, q.y)).map(q => q.id);
  for (const s of (cur.arriving && cur.arriving.sites) || []) if (seen(s.x, s.y)) things.push([s.x + s.y + 0.6, 1, () => drawStake(g, s.x, s.y, s.n, s.why, t, cam.z)]);      // a world of 8.0 at its start: where the founders may settle
  shown.stakes = ((cur.arriving && cur.arriving.sites) || []).filter(s => seen(s.x, s.y)).map(s => s.n); shown.look = L.world ? L.world.climate : null;
  const tal = cur.tales || {};          // (something happens every day) what an incident leaves on the land: a star that fell, mice at the store and the town's cat, what the town keeps
  shown.tales = {now: (tal.now || []).map(i => `${i.kind}:${i.stage}`), treasures: (tal.treasures || []).map(q => q.kind), mice: [], cat: tal.cat || null, streak: !!(streak && now - streak.at < 4200),
    felled: 0, blighted: 0};
  for (const patch of ground.nodes.values()) for (const n of patch) { if (n.kind === 'log') shown.tales.felled++; else if (n.kind === 'blighted') shown.tales.blighted++; }
  for (const i of tal.now || []) if (i.kind === 'star' && i.stage === 'lies' && i.spot && seen(i.spot[0], i.spot[1])) things.push([i.spot[0] + i.spot[1], 0, () => {
    const [x, y] = iso(i.spot[0], i.spot[1]), pulse = 0.75 + 0.25 * Math.sin(t / 500);      // where it came down: a scorched ring in the grass, and the stone glowing in it
    oval(g, x, y + 1, 15, 7, 'rgba(70,55,40,.35)'); oval(g, x, y + 1, 10, 4.6, 'rgba(40,32,24,.35)');
    const r = g.createRadialGradient(x, y - 6, 0, x, y - 6, 46); r.addColorStop(0, `rgba(200,228,255,${0.55 * pulse})`); r.addColorStop(1, 'rgba(200,228,255,0)');
    g.fillStyle = r; g.beginPath(); g.arc(x, y - 6, 46, 0, 7); g.fill();
    g.save(); g.translate(x, y); g.scale(1.6, 1.6); drawTreasure(g, 0, 0, 'star', t, true); g.restore(); lights.push([x, y - 4, 70, 0.75]); }]);
  for (const q of tal.treasures || []) if (seen(q.pos[0], q.pos[1])) things.push([q.pos[0] + q.pos[1] + 0.5, 1, () => {
    const [x, y] = iso(q.pos[0] + 0.42, q.pos[1] + 0.28); drawTreasure(g, x, y, q.kind, t, dark > 0.5); if (q.kind === 'star') lights.push([x, y - 4, 34, 0.45]); }]);
  for (const b of cur.buildings) if (b.kind === 'store' && seen(b.x, b.y)) {
    if (b.mice) { shown.tales.mice.push(b.id); things.push([b.x + b.y + 0.6, 1, () => { const [x, y] = iso(b.x, b.y); drawMice(g, x, y + 6, t, b.mice); }]); }
    if (tal.cat === b.id) things.push([b.x + b.y + 0.7, 1, () => { const [x, y] = iso(b.x + 0.55, b.y + 0.4); drawCat(g, x, y, t); }]);
  }
  if (streak && now - streak.at < 4200) things.push([1e9, 9, () => {         // a star falls: a streak of light across the sky, and a flash where it comes down
    const [ex, ey] = iso(streak.pos[0], streak.pos[1]), f = Math.min(1, (now - streak.at) / 1500), sx0 = ex - 300, sy0 = ey - 360;
    const hx = sx0 + (ex - sx0) * f, hy = sy0 + (ey - sy0) * f, tail = Math.max(0, f - 0.35);
    if (f < 1) { const gr = g.createLinearGradient(sx0 + (ex - sx0) * tail, sy0 + (ey - sy0) * tail, hx, hy); gr.addColorStop(0, 'rgba(255,250,220,0)'); gr.addColorStop(1, 'rgba(255,250,225,.95)');
      g.strokeStyle = gr; g.lineWidth = 3; g.lineCap = 'round'; g.beginPath(); g.moveTo(sx0 + (ex - sx0) * tail, sy0 + (ey - sy0) * tail); g.lineTo(hx, hy); g.stroke(); oval(g, hx, hy, 3.2, 3.2, 'rgba(255,255,240,1)'); }
    else { const k = (now - streak.at - 1500) / 2700; oval(g, ex, ey - 4, 34 * (1 - k) + 6, 17 * (1 - k) + 3, `rgba(220,235,255,${0.75 * (1 - k)})`); }
  }]);
  for (const [x, y, id, , hue] of graves) if (seen(x, y)) things.push([x + y, 0, () => {
    if (hover === 'grave:' + id) oval(g, ...iso(x, y), 18, 9, 'rgba(255,240,170,.35)');
    drawGrave(g, x, y, hue, L, !!cur.meet && cur.meet.kind === 'funeral' && Math.abs(cur.meet.x - x) + Math.abs(cur.meet.y - y) <= 1);
  }]);
  if (rung && now - rung.at < 3200) things.push([1e9, 9, () => {               // the bell: its sound goes out over the town
    const [bx, by] = iso(rung.x, rung.y);
    for (let i = 0; i < 3; i++) {
      const f = (now - rung.at - i * 700) / 1700;
      if (f <= 0 || f >= 1) continue;
      g.strokeStyle = `rgba(255,236,170,${0.75 * (1 - f)})`; g.lineWidth = 2.4 * (1 - f) + 0.6; g.beginPath(); g.ellipse(bx, by - 6, 14 + f * 150, 7 + f * 75, 0, 0, 7); g.stroke();
    }
  }]);
  if (me && me.to && me.moving) things.push([-1e9, 5, () => {                  // where the followed one is going, along the way it will take
    const pts = [at[me.id], ...(me.way || []), me.to];
    const flat = []; for (const p of pts) flat.push(...iso(p[0], p[1]));
    const [bx, by] = iso(me.to[0], me.to[1]);
    g.setLineDash([3, 5]); g.lineDashOffset = -t / 60; line(g, flat, 'rgba(255,255,255,.75)', 1.6); g.setLineDash([]);
    g.strokeStyle = 'rgba(255,255,255,.8)'; g.lineWidth = 1.6; g.beginPath(); g.ellipse(bx, by, 9, 4.5, 0, 0, 7); g.stroke();
  }]);
  // Sheep and wolves. Sheep that stand in a pen are drawn with it; the others, and the wolves, where they are
  const flocks = {}, eyes = [], creatures = [];
  for (const q of cur.beasts || []) {
    if (q.kind === 'sheep' && q.pen) { const f = flocks[q.pen] || (flocks[q.pen] = {n: 0, lambs: 0, bare: 0}); f.n++; f.lambs += q.lamb ? 1 : 0; f.bare += !q.lamb && q.wool < 0.5 ? 1 : 0; continue; }
    const p = where(q.id, play.t) || spot(q), G = gait[q.id] || (gait[q.id] = {x: p[0], y: p[1], stride: 0, face: (q.x * 7 + q.y) % 2 ? 1 : -1, walking: false, still: 0});
    const dx = p[0] - G.x, dy = p[1] - G.y, d = Math.hypot(dx, dy);
    if (d < 3) { G.stride += d * 11; if (Math.abs(dx - dy) > 0.004) G.face = dx - dy > 0 ? 1 : -1; }
    G.still = d > 0.0015 ? 0 : G.still + frameMs; G.walking = G.still < 160 && d < 3;
    G.x = p[0]; G.y = p[1];
    const off = q.kind === 'sheep' ? [((Number(q.id.slice(1)) * 37) % 9 - 4) * 0.07, ((Number(q.id.slice(1)) * 53) % 9 - 4) * 0.07] : q.kind === 'dog' ? [0.34, 0.22] : [0, 0];       // a flock doesn't stand on one spot; a dog stands beside whoever it keeps to
    const wx = p[0] + off[0], wy = p[1] + off[1];
    drawnAt[q.id] = [wx, wy];
    if (!seen(wx, wy)) continue;
    creatures.push([q, wx, wy]);
    things.push([wx + wy + 0.2, 2, () => {
      const [sx, sy] = iso(wx, wy), k = q.kind === 'sheep' ? 1.3 : q.kind === 'dog' ? 1.25 : q.kind === 'bear' ? 1.6 : q.kind === 'fox' ? 1.2 : 1.55;          // (as big beside an inhabitant as they should be)
      g.save(); g.translate(sx, sy); g.scale(k, k);
      if (q.kind === 'dog') drawDog(g, 0, 0, {t: t + 311, dir: G.face, walking: G.walking, stride: G.stride, asleep: q.asleep && !G.walking});
      else if (q.kind === 'bear') drawBear(g, 0, 0, {t, dir: G.face, walking: G.walking, stride: G.stride * 0.8, eating: !G.walking && !q.full});      // (something happens every day)
      else if (q.kind === 'fox') drawFox(g, 0, 0, {t, dir: G.face, walking: G.walking, stride: G.stride});
      else if (q.kind === 'sheep') drawSheep(g, 0, 0, {t: t + Number(q.id.slice(1)) * 977, dir: G.face, walking: G.walking, stride: G.stride, lamb: q.lamb, bare: !q.lamb && q.wool < 0.5, night: dark > 0.5});
      else { drawWolf(g, 0, 0, {t: t + Number(q.id.slice(1)) * 613, dir: G.face, walking: G.walking, stride: G.stride, full: q.full, howl: !G.walking && !q.full && Math.sin(t / 2600 + Number(q.id.slice(1)) * 2.1) > 0.82}); eyes.push(wolfEye(sx, sy, G.face, k)); }
      g.restore();
    }]);
  }
  shown.beasts = Object.fromEntries(creatures.map(([q]) => [q.id, q.kind]));
  const sparks = [];                     // small lights of their own in the dark: fireflies
  ambient(g, things, {now, t, cur, W, L, dark, at, seen, x0, x1, y0, y1, sparks});
  for (const b of cur.folk) {
    const [wx, wy] = at[b.id], [bx, by] = iso(wx, wy);
    const near = Math.max(0, Math.min(1, 1.1 - Math.hypot((bx - cx) / hw, (by - cy) / hh) / 1.2)) * Math.min(1, 0.4 + z * 0.6);
    const F = ways(b, gait[b.id], near, t, now, !!b.said && cur.t - b.said_t <= b.hold + 1, L);
    F.think = whose === 'off' ? null : thinks(b, now, cur.t, !!speaks(b, now, cur.t));
    F.pose = poses[b.id] || null; F.load = null;
    const px = (bx - cx) * z + cw / 2;                     // where it is on the screen: a thought behind an open card is nobody's to read
    F.full = false; F.near = seen(wx, wy) && px > inset.left + 10 && px < cw - inset.right - 10 ? near : -1;
    if (indoors.has(b.id)) F.shown = 'zzz';                // (asleep at home: the house shows it)
    else if (seen(wx, wy)) things.push([wx + wy + 0.3, 2, () => drawBot(g, b, wx, wy, t, now, cur, F)]);
  }
  // Whose thought is shown in full: the one that is followed or pointed at, then whoever is nearest the middle, three at the most.
  // The others keep a small sign; from far above there are only signs.
  const first = id => id === A.selected || id === pointed;
  let full = 0;
  for (const b of cur.folk.filter(b => fx[b.id].think && fx[b.id].near >= 0).sort((a, b) => first(b.id) - first(a.id) || fx[b.id].near - fx[a.id].near)) {
    fx[b.id].full = z >= 0.6 && (first(b.id) || (whose === 'all' && full < (cw < 600 ? 2 : 3)));
    full += fx[b.id].full;
  }
  labels = [];
  labels.came = whose === 'off' || z < 0.6 ? [] : outcomes(cur, now);
  const counted = cur.meet && cur.meet.custom;
  if (counted) {                               // the count has been taken: said over the fire, for everyone watching
    const votes = Object.values(cur.meet.votes || {}), yes = votes.filter(v => v).length, [fx0, fy0] = iso(cur.meet.x, cur.meet.y);
    if (!draw.counted || draw.counted.t !== counted.t) draw.counted = {t: counted.t, at: now};
    labels.count = {wx: fx0, wy: fy0, text: counted.text, kept: counted.kept, guest: !!counted.stranger, office: counted.office || '', yes, no: votes.length - yes, age: A.live ? now - draw.counted.at : 1e9};
  } else draw.counted = null;
  const held = cur.meet && cur.meet.open && cur.meet.kind && !labels.count ? cur.meet : null;
  if (held) { const [fx0, fy0] = iso(held.x, held.y); labels.banner = {wx: fx0, wy: fy0, text: held.kind === 'feast' ? cap(held.name) : `${held.name} ${held.name.includes(',') ? 'are' : 'is'} laid to rest`, feast: held.kind === 'feast'}; }
  things.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  // What grows goes in between, each where it stands: from its ready picture, or drawn as it is from very close.
  const [BX, BY] = NODE_BOX, grown = ground.list;
  let unit = false, ni = 0;              // is the canvas in whole pixels just now?
  const sway = Math.max(1, Math.round(S / 1.5));       // a lean is kept in steps of a screen pixel (of two or three from very close): a picture for each
  if ((ground.inked || 0) > 16e6) { ground.sprites.clear(); ground.inked = 0; }       // (a storm seen from close makes many: they are let go and made again as needed)
  const grow = n => {
    if (n.kind === 'fish' && !n.stock) return;
    if (!ready || !exact || (n.kind === 'ore' && n.stock && z >= 1)) { if (unit) { world(); unit = false; } return drawNode(g, n.x, n.y, n.kind, n.stock, L, t); }      // (ore glints: seen from close, it does)
    const step = !n.stock ? 0 : n.kind === 'tree' ? Math.round(treeSway(n.x, n.y, t, L) * S / sway) * sway : n.kind === 'reeds' ? Math.round(reedSway(n.x, n.y, t, L) * S / sway) * sway : 0;
    const sp = sprite(n, step, S, ground.L), sx = (n.x - n.y) * TW / 2, sy = (n.x + n.y) * TH / 2;
    if (!unit) { g.setTransform(1, 0, 0, 1, 0, 0); unit = true; }
    g.drawImage(sp.cv, Math.round((sx + BX) * S + ex), Math.round((sy + BY) * S + ey));
  };
  for (const th of things) {
    while (ni < grown.length && (grown[ni].key < th[0] || (grown[ni].key === th[0] && th[1] >= 0))) grow(grown[ni++]);
    if (unit) { world(); unit = false; }
    th[2]();
  }
  while (ni < grown.length) grow(grown[ni++]);
  if (unit) world();
  cache.nodes = grown.length; cache.sprites = ground.sprites.size; cache.scale = ground.scale;
  hover = null;                               // the building under the pointer: lit up, and named; an inhabitant: what it is doing, and what its sign means
  let tip = null, who = null;
  if (pointer) {
    const px = (pointer[0] - cw / 2) / z + cx, py = (pointer[1] - ch / 2) / z + cy;
    for (const b of cur.folk) { if (indoors.has(b.id)) continue; const [bx, by] = iso(...at[b.id]), d = Math.hypot(px - bx, (py - by + 18) * 0.8); if (d < 24 && (!who || d < who[0])) who = [d, bx, by, b]; }
    for (const [q, wx, wy] of creatures) { const [sx, sy] = iso(wx, wy), d = Math.hypot(px - sx, (py - sy + 8) * 1.2); if (d < 14 && (!tip || d < tip[0])) tip = [d, sx, sy, {id: 'beast:' + q.id, beast: q.kind === 'wolf' ? 'a wolf' : q.kind === 'bear' ? 'a bear, at the berry bushes' : q.kind === 'fox' ? 'a fox, off with what it took' : q.kind === 'dog' ? (q.name || 'a dog') : q.led ? 'a sheep on its way home' : q.lamb ? 'a lamb' : 'a wild sheep'}]; }
    for (const b of cur.buildings) { const [sx, sy] = iso(b.x, b.y), d = Math.hypot(px - sx, (py - sy + 10) * 1.3); if (d < 30 && (!tip || d < tip[0])) tip = [d, sx, sy, b]; }
    for (const [x, y, id, name] of graves) { const [sx, sy] = iso(x, y), d = Math.hypot(px - sx, (py - sy + 6) * 1.3); if (d < 14 && (!tip || d < tip[0])) tip = [d, sx, sy, {id: 'grave:' + id, grave: name}]; }
    for (const q of places) { const [sx, sy] = iso(q.x, q.y), d = Math.hypot(px - sx, (py - sy + 14) * 0.8); if (d < 26 && (!tip || d < tip[0])) tip = [d, sx, sy, {id: 'place:' + q.id, place: q}]; }
    if (who) tip = null;
    if (tip) hover = tip[3].id;
  }
  g.setTransform(1, 0, 0, 1, 0, 0);
  if (light.warm > 0.01) {                    // (8.4) the gold of a low sun before it sets, the pink of a morning: over everything, and brightest on the side it comes from
    const w = light.warm * (1 - 0.7 * falling().gloom), eve = light.kind === 'dusk';
    g.globalCompositeOperation = 'multiply';
    g.fillStyle = eve ? `rgba(255,${Math.round(204 - 64 * w)},${Math.round(128 - 58 * w)},${0.52 * w})` : `rgba(255,${Math.round(214 - 24 * w)},${Math.round(206 - 16 * w)},${0.5 * w})`;
    g.fillRect(0, 0, cv.width, cv.height);
    g.globalCompositeOperation = 'screen';
    const sun = g.createLinearGradient(eve ? 0 : cv.width, cv.height * 0.05, eve ? cv.width * 0.85 : cv.width * 0.15, cv.height * 0.75);     // (the sun goes down in the west: the left of the picture; it comes up on the right)
    sun.addColorStop(0, eve ? `rgba(255,${Math.round(178 - 40 * w)},70,${0.42 * w})` : `rgba(255,196,186,${0.36 * w})`); sun.addColorStop(0.55, eve ? `rgba(255,150,70,${0.12 * w})` : `rgba(255,196,186,${0.1 * w})`); sun.addColorStop(1, 'rgba(255,170,80,0)');
    g.fillStyle = sun; g.fillRect(0, 0, cv.width, cv.height);
    g.globalCompositeOperation = 'source-over';
  }
  if (dark) { g.fillStyle = `rgba(12,18,52,${(0.62 - 0.16 * moonlight) * dark})`; g.fillRect(0, 0, cv.width, cv.height); }      // a night with no moon is darker than one with a full moon
  for (const [x, y] of lamps) lights.push([...iso(x, y), 30, 0.34]);
  if (dark > 0.15 && (lights.length || shine.length || sparks.length)) {   // light on the ground: warm from windows, lanterns and fires; pale where the moon lies on the water
    world();
    g.globalCompositeOperation = 'lighter';
    for (const [lx, ly, r, a, red] of lights) {
      const flick = red ? 0.92 + 0.08 * Math.sin(t / 130 + lx) : 1, grad = g.createRadialGradient(0, 0, 0, 0, 0, r);
      grad.addColorStop(0, `rgba(255,${red ? 150 : 178},${red ? 70 : 96},${a * dark * flick})`); grad.addColorStop(0.55, `rgba(255,${red ? 140 : 170},${red ? 60 : 90},${a * dark * flick * 0.38})`); grad.addColorStop(1, 'rgba(255,160,80,0)');
      g.save(); g.translate(lx, ly); g.scale(1, 0.56); g.fillStyle = grad; g.beginPath(); g.arc(0, 0, r, 0, 7); g.fill(); g.restore();
    }
    if (moonlight > 0.2) for (const [x, y] of shine) {
      const [sx, sy] = iso(x, y), tw = 0.5 + 0.5 * Math.sin(t / 700 + x * 1.7 + y);
      for (const [dx, dy, len] of [[-7, -2, 9], [3, 2, 7], [-1, 5, 5]]) oval(g, sx + dx, sy + dy, len * (0.7 + 0.3 * tw), 0.9, `rgba(214,226,255,${0.34 * moonlight * dark * (0.5 + 0.5 * tw)})`);
    }
    for (const [fx0, fy0, a] of sparks) if (a > 0.02) { oval(g, fx0, fy0, 5.5, 5.5, `rgba(170,255,110,${0.16 * a})`); oval(g, fx0, fy0, 2.6, 2.6, `rgba(200,255,130,${0.4 * a})`); oval(g, fx0, fy0, 1.2, 1.2, `rgba(235,255,180,${a})`); }
    g.globalCompositeOperation = 'source-over';
    g.setTransform(1, 0, 0, 1, 0, 0);
  }
  shown.light = {dark: Math.round(light.dark * 100) / 100, warm: Math.round(light.warm * 100) / 100, kind: light.kind};
  shown.night = {dark: Math.round(dark * 100) / 100, moon, tint: Math.round((0.62 - 0.16 * moonlight) * dark * 100) / 100, shine: dark > 0.15 && moonlight > 0.2 ? shine.length : 0};
  shown.indoors = [...indoors];
  shown.lit = Object.keys(lit).filter(id => house[id] && house[id].done && dark > 0.3); shown.abed = Object.fromEntries(Object.entries(abed).map(([id, names]) => [id, names.length])); shown.lights = lights.length;
  if (eyes.length && dark > 0.3) {             // a wolf's eyes shine in the dark
    world();
    for (const [ex, ey] of eyes) { oval(g, ex, ey, 3.6, 3.6, `rgba(255,214,90,${0.22 * dark})`); oval(g, ex, ey, 1.15, 1.15, `rgba(255,232,130,${0.5 + 0.5 * dark})`); }
    g.setTransform(1, 0, 0, 1, 0, 0);
  }
  // What a card is about, and what "look" has just pointed out: a quiet ring under the one, and for a few seconds a
  // ring that goes out from the other and an arrow that bobs above it. Drawn over the night, so that it shows in the dark too.
  shown.mark = shown.held = null;
  for (const [what, loud] of [[about.what, false], [now < pointer1.until ? pointer1.what : null, true]]) {
    const p = whereIs(what);
    if (!p) continue;
    const [sx, sy] = iso(p[0], p[1]), wide = what.bot ? 15 : what.pos ? 22 : 33, k = Math.max(1, 1 / z);
    world();
    if (!loud) { if (!what.bot) { g.strokeStyle = 'rgba(255,255,255,.85)'; g.lineWidth = 2 * k; g.beginPath(); g.ellipse(sx, sy + 2, wide, wide * 0.47, 0, 0, 7); g.stroke(); } shown.held = what; continue; }
    const left = (pointer1.until - now) / 5200, fade = Math.min(1, left * 4);
    for (const off of [0, 0.5]) {
      const f = ((now / 1100 + off) % 1);
      g.strokeStyle = `rgba(255,224,120,${0.9 * (1 - f) * fade})`; g.lineWidth = (3.2 * (1 - f) + 1) * k; g.beginPath(); g.ellipse(sx, sy + 2, wide * (0.75 + f * 0.9), wide * 0.47 * (0.75 + f * 0.9), 0, 0, 7); g.stroke();
    }
    const top = sy - p[2] * (what.bot ? 1 : 1) - (9 + Math.abs(Math.sin(now / 260)) * 7) * k, a = 9 * k;
    g.globalAlpha = fade; g.lineJoin = 'round';
    g.beginPath(); g.moveTo(sx, top + a * 1.25); g.lineTo(sx - a, top); g.lineTo(sx - a * 0.38, top); g.lineTo(sx - a * 0.38, top - a * 1.1); g.lineTo(sx + a * 0.38, top - a * 1.1); g.lineTo(sx + a * 0.38, top); g.lineTo(sx + a, top); g.closePath();
    g.fillStyle = '#ffd24a'; g.fill(); g.strokeStyle = 'rgba(60,40,10,.85)'; g.lineWidth = 1.6 * k; g.stroke();
    g.globalAlpha = 1;
    shown.mark = {...what, left: Math.round(left * 100) / 100};
  }
  g.setTransform(1, 0, 0, 1, 0, 0);
  drawSky(g, cw, ch, dpr, t, L, L.season, dark);
  const sent = cur.watch && cur.watch.sign;                                    // a sign that was sent: a rainbow by day, a light with a tail by night
  if (sent && !over) drawSign(g, cw, ch, dpr, sent.kind, (play.t - sent.t) / Math.max(1, sent.until - sent.t), t);
  shown.sky = sent ? sent.kind : null;
  if (tip) {
    const [, wx, wy, b] = tip, kind = (b.kind || '').replace('_', ' '), [sx, sy] = toScreen(wx, wy);
    const need = Object.entries(b.need || {}).map(([r, n]) => `${n} ${r}`).join(' and ');
    const whose = b.kind === 'house' && (b.owners || []).length ? `${b.owners.map(o => A.names[o] || 'someone').join(' and ')}’s house` : null;
    const upNeed = b.up ? Object.entries(b.up.need || {}).map(([r, n]) => `${n} ${r}`).join(' and ') : '';
    const within = abed[b.id] ? ` · asleep inside: ${abed[b.id].join(', ')}` : '';
    const text = b.beast ? b.beast : b.place ? cap(placeWord(b.place)) : b.grave ? `Here lies ${b.grave}` : b.kind === 'pen' && b.done ? penWord(b, flocks[b.id]) : b.done && b.up ? `${whose || 'a house'}, being raised: ${upNeed ? 'still needs ' + upNeed : Math.round(b.up.p * 100) + '% done'}`
      : b.done ? (whose ? (b.name ? `${b.name} (${whose})` : whose) : b.name ? `${b.name} (${kind})` : `a ${kind}`) + within
      : need ? `${whose || 'a ' + kind} being built: still needs ${need}` : `${whose || 'a ' + kind} being built, ${Math.round(b.p * 100)}% done`;
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.font = `600 12px ${FONT}`; g.textAlign = 'center';
    const w = g.measureText(text).width + 16; g.fillStyle = 'rgba(255,253,246,.97)'; g.strokeStyle = 'rgba(60,45,30,.5)'; g.lineWidth = 1.5;
    g.beginPath(); g.roundRect(sx - w / 2, sy + 22 * z, w, 21, 10.5); g.fill(); g.stroke();
    g.fillStyle = '#2a2219'; g.fillText(text, sx, sy + 22 * z + 15);
  }
  const far = over ? 0 : Math.max(0, Math.min(1, (0.62 - z) / 0.14));       // from far above the land is a map (not in the film, which writes its own line)
  shown.map = far > 0 ? drawMap(g, dpr, toScreen, cur, far, dark, cw, ch) : null;
  drawLabels(g, dpr, toScreen);
  if (who) {
    const [, wx, wy, b] = who, [sx, sy] = toScreen(wx, wy), sign = (fx[b.id] || {}).shown;
    const text = b.guest ? `${b.name}, ${{trader: 'a trader', bard: 'a bard', peddler: 'a peddler', traveller: 'a traveller'}[b.guest] || 'a stranger'}: ${doing(b)[0]}`
      : `${b.name}${b.office && OFFICE[b.office] ? `, the town’s ${OFFICE[b.office][0]}` : ''}: ${doing(b)[0]}` + (sign && SIGN[sign] && !['zzz', 'thought', 'bulb'].includes(sign) ? `, ${SIGN[sign]}` : '') + ` (${MOOD_WORD[b.mood] || b.mood})`;
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.font = `600 12px ${FONT}`; g.textAlign = 'center';
    const w = g.measureText(text).width + 16, x = Math.max(w / 2 + 6, Math.min(cw - w / 2 - 6, sx));
    g.fillStyle = 'rgba(255,253,246,.97)'; g.strokeStyle = 'rgba(60,45,30,.5)'; g.lineWidth = 1.5;
    g.beginPath(); g.roundRect(x - w / 2, sy + 30 * z, w, 21, 10.5); g.fill(); g.stroke();
    g.fillStyle = '#2a2219'; g.fillText(text, x, sy + 30 * z + 15);
  }
  pointed = who ? who[3].id : null;           // whoever is pointed at shows its thought in full, from the next drawing on
  shown.thoughts = Object.fromEntries(cur.bots.filter(b => fx[b.id] && fx[b.id].think).map(b => [b.id, {text: fx[b.id].think.text, kind: fx[b.id].think.kind, full: !!fx[b.id].full}]));
  shown.ribbons = (labels.came || []).map(c => c.text);
  shown.count = labels.count ? {text: labels.count.text, kept: labels.count.kept, yes: labels.count.yes, no: labels.count.no} : null;
  shown.signs = Object.fromEntries(cur.bots.filter(b => fx[b.id] && fx[b.id].shown).map(b => [b.id, fx[b.id].shown]));
  shown.loads = Object.fromEntries(cur.bots.filter(b => fx[b.id] && fx[b.id].load).map(b => [b.id, fx[b.id].load]));
  shown.tools = Object.fromEntries(cur.folk.filter(b => fx[b.id] && fx[b.id].held).map(b => [b.id, fx[b.id].held]));      // what each holds (a bard's lute, a lantern in the dark …)
  if (over) { g.setTransform(dpr, 0, 0, dpr, 0, 0); over(g, cw, ch, cur); }
  g.setTransform(1, 0, 0, 1, 0, 0);
  const took = performance.now() - now;          // how it runs: what a picture takes to work out, and how many there are in a second (Settings shows both)
  play.ms = play.ms ? play.ms + (took - play.ms) * 0.04 : took;
  if (draw.before) { const gap = Math.min(1000, now - draw.before); play.gap = play.gap ? play.gap + (gap - play.gap) * 0.04 : gap; play.fps = 1000 / play.gap; }
  draw.before = now;
}

/* ---- looking around: drag, wheel, pinch; a click picks an inhabitant or a building ---- */
function toWorld(px, py) {
  const r = cv.getBoundingClientRect(), [cx0, cy0] = iso(cam.x, cam.y);
  const cx = cx0 - (inset.left - inset.right) / 2 / cam.z, cy = cy0 - (inset.top - inset.bottom - inset.bar) / 2 / cam.z;
  return uniso((px - r.left - r.width / 2) / cam.z + cx, (py - r.top - r.height / 2) / cam.z + cy);
}
/* Where a tile of the world lies in the window just now (the middle of its ground), for whoever checks clicks: the other way round from toWorld. */
export function toScreen(x, y) {
  const r = cv.getBoundingClientRect(), [cx0, cy0] = iso(cam.x, cam.y), [sx, sy] = iso(x + 0.45, y + 0.45);
  const cx = cx0 - (inset.left - inset.right) / 2 / cam.z, cy = cy0 - (inset.top - inset.bottom - inset.bar) / 2 / cam.z;
  return [(sx - cx) * cam.z + r.left + r.width / 2, (sy - cy) * cam.z + r.top + r.height / 2];
}
export const theNodes = () => nodes;
export function start(canvas) {
  cv = canvas;
  const down = new Map(); let moved = 0, pinch = 0;
  const spotOf = e => { const r = cv.getBoundingClientRect(); pointer = [e.clientX - r.left, e.clientY - r.top]; };
  cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); down.set(e.pointerId, [e.clientX, e.clientY]); moved = 0; pinch = 0; bus.emit('touched'); });
  cv.addEventListener('pointerleave', () => { pointer = null; });
  cv.addEventListener('pointermove', e => {
    if (!down.has(e.pointerId)) { if (e.pointerType === 'mouse') spotOf(e); return; }
    const [px, py] = down.get(e.pointerId); down.set(e.pointerId, [e.clientX, e.clientY]);
    if (down.size === 2) { const [a, b] = [...down.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoomBy(d / pinch); pinch = d; moved = 99; return; }
    const dx = (e.clientX - px) / cam.z, dy = (e.clientY - py) / cam.z; moved += Math.abs(dx) + Math.abs(dy);
    if (moved > 6) { cam.follow = false; cam.to = null; cam.x -= (dx / (TW / 2) + dy / (TH / 2)) / 2; cam.y -= (dy / (TH / 2) - dx / (TW / 2)) / 2; bus.emit('looked'); }
  });
  cv.addEventListener('pointerup', e => {
    const had = down.delete(e.pointerId);
    if (!had || moved > 6 || down.size || !play.frames.length) return;
    spotOf(e);
    const [wx, wy] = toWorld(e.clientX, e.clientY), cur = frameAt(play.t);
    const near = cur.bots.filter(b => !indoors.has(b.id)).map(b => { const p = drawnAt[b.id] || [b.x, b.y]; return [Math.hypot(p[0] - wx + 0.45, p[1] - wy + 0.45), b.id]; }).sort((a, b) => a[0] - b[0])[0];
    if (clicks.take) {                     // someone is led: what was clicked, for what the led one could do with it
      const [qx, qy] = iso(wx, wy), tx = Math.round(wx - 0.45), ty = Math.round(wy - 0.45);
      const pl = places.map(q => { const [bx, by] = iso(q.x, q.y); return [Math.hypot(qx - bx, (qy - by + 14) * 0.8), q.id]; }).sort((a, b) => a[0] - b[0])[0];
      const bd = cur.buildings.map(b => { const [bx, by] = iso(b.x, b.y); return [Math.hypot(qx - bx, (qy - by + 10) * 1.3), b.id]; }).sort((a, b) => a[0] - b[0])[0];
      let node = null;
      for (const [dx, dy] of [[0, 0], [1, 0], [0, 1], [-1, 0], [0, -1], [1, 1]]) { const n = nodes.get((tx + dx) + ',' + (ty + dy)); if (n) { node = {kind: n[0], stock: n[1], at: [tx + dx, ty + dy]}; break; } }
      const what = near && near[0] < 1.25 ? {bot: near[1]} : pl && pl[0] < 24 ? {place: pl[1]} : bd && bd[0] < 30 ? {building: bd[1]} : {node};
      if (clicks.take({...what, tile: [tx, ty]})) return;
    }
    if (near && near[0] < 1.25) return bus.emit('pick', {bot: near[1]});
    const [sx, sy] = iso(wx, wy);
    const stone = graves.map(([x, y, id]) => { const [bx, by] = iso(x, y); return [Math.hypot(sx - bx, (sy - by + 6) * 1.3), id]; }).sort((a, b) => a[0] - b[0])[0];
    if (stone && stone[0] < 13) return bus.emit('pick', {bot: stone[1], still: true});       // a stone in the graveyard: the life it stands for
    const spot = places.map(q => { const [bx, by] = iso(q.x, q.y); return [Math.hypot(sx - bx, (sy - by + 14) * 0.8), q.id]; }).sort((a, b) => a[0] - b[0])[0];
    if (spot && spot[0] < 24) return bus.emit('pick', {place: spot[1]});                      // one of the land's places: what the town knows of it
    const hit = cur.buildings.map(b => { const [bx, by] = iso(b.x, b.y); return [Math.hypot(sx - bx, (sy - by + 10) * 1.3), b.id]; }).sort((a, b) => a[0] - b[0])[0];
    bus.emit('pick', hit && hit[0] < 30 ? {building: hit[1]} : {});
    if (e.pointerType !== 'mouse') pointer = null;
  });
  cv.addEventListener('pointercancel', e => down.delete(e.pointerId));
  cv.addEventListener('wheel', e => { e.preventDefault(); zoomBy(e.deltaY < 0 ? 1.12 : 1 / 1.12); bus.emit('touched'); }, {passive: false});
  requestAnimationFrame(draw);
}
