/* The model sheet (sheet.html): every building in every stage, the creatures in their shapes, looks and moods.
   Nothing here is used by the game itself; it exists so that a drawing mistake is seen before it is in a town. */
import { drawTile, drawNode, drawBuilding, drawPatina, drawPlace, drawDeck, drawWallTile, drawGrave, drawGarland, drawWay, drawSheep, drawWolf, drawDog, drawDeer, drawBird, look } from './models.js';
import { drawCreature, emote, portrait } from './creature.js';

const Z = Number(new URLSearchParams(location.search).get('z')) || 2.2;
const COST = {shelter: {wood: 12}, store: {wood: 10, stone: 6}, field: {wood: 4}, workshop: {wood: 12, stone: 12}, well: {stone: 12}, meeting_place: {wood: 10, stone: 10}, monument: {stone: 24},
  weaver: {wood: 14, reeds: 12}, kiln: {stone: 18, clay: 12}, smithy: {stone: 14, bricks: 16, wood: 10}, jetty: {wood: 16}, lodge: {wood: 18, stone: 4}, quarry: {wood: 10, stone: 8}, healer: {wood: 14, stone: 4}, shrine: {stone: 10, wood: 4}};
const STAGES = [['marked out', {p: 0, need: 'all'}], ['half brought', {p: 0, need: 'half'}], ['15%', {p: 0.15}], ['45%', {p: 0.45}], ['72%', {p: 0.72}], ['90%', {p: 0.9}],
  ['done', {done: true}], ['at night', {done: true, night: true}], ['in use', {done: true, full: true}]];
const cv = document.getElementById('sheet'), g = cv.getContext('2d'), dpr = window.devicePixelRatio || 1;
const LOOKS = [['spring', look('spring')], ['summer', look('summer')], ['autumn', look('autumn')], ['winter, no snow', look('winter')], ['winter, snow', look('winter', {snow: 1})],
  ['autumn coming', look('autumn', {mix: 0.5})], ['winter coming', look('winter', {mix: 0.5, snow: 0.3})], ['spring coming', look('spring', {mix: 0.4, snow: 0.3})], ['summer storm', look('summer', {wind: 1})]];
const CW = 76 * Z, CH = 70 * Z, kinds = Object.keys(COST), rows = kinds.length + 36 + 8 * LOOKS.length;
/* The great works (7.1), each in its three stages: going up, standing, the next one rising; then finished by day, by night and under snow. */
const GREATS = {lighthouse: {stone: 24, wood: 12}, mill: {wood: 24, stone: 12}, school: {wood: 22, stone: 14}, bathhouse: {stone: 26, wood: 10}};
const GSTAGES = [['stage 1, half up', {p: 0.5}], ['stage 1 stands', {done: true, level: 1}], ['stage 2, half up', {done: true, level: 1, up: {level: 2, p: 0.5, need: {}}}], ['stage 2 stands', {done: true, level: 2}],
  ['stage 3, half up', {done: true, level: 2, up: {level: 3, p: 0.5, need: {}}}], ['finished', {done: true, level: 3}], ['at night', {done: true, level: 3, night: true}], ['under snow', {done: true, level: 3, snow: 1}],
  ['waits for iron', {done: true, level: 2, up: {level: 3, p: 0, need: {iron: 4}}}]];
cv.style.width = `${CW * STAGES.length + 110}px`; cv.style.height = `${CH * rows + 40}px`;
cv.width = (CW * STAGES.length + 110) * dpr; cv.height = (CH * rows + 40) * dpr;

function cell(col, row, fn, tile = '.', L) {
  g.save(); g.setTransform(dpr * Z, 0, 0, dpr * Z, (110 + CW * (col + 0.5)) * dpr, (40 + CH * (row + 0.72)) * dpr);
  if (tile) drawTile(g, 0, 0, tile, 0, L);
  fn(); g.restore();
}
const oval2 = (g, x, y, rx, ry, fill) => { g.fillStyle = fill; g.beginPath(); g.ellipse(x, y, rx, ry, 0, 0, 7); g.fill(); };
function label(text, x, y, bold) { g.setTransform(dpr, 0, 0, dpr, 0, 0); g.fillStyle = '#dfe6ea'; g.font = `${bold ? 600 : 400} 12px system-ui`; g.textAlign = 'left'; g.fillText(text, x, y); }

function draw(t) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = '#20303a'; g.fillRect(0, 0, cv.width, cv.height);
  STAGES.forEach(([name], c) => label(name, 110 + CW * c + 8, 22, true));
  kinds.forEach((kind, r) => {
    label(kind.replace('_', ' '), 10, 40 + CH * (r + 0.6), true);
    STAGES.forEach(([, s], c) => {
      const cost = COST[kind], need = s.need === 'all' ? {...cost} : s.need === 'half' ? Object.fromEntries(Object.entries(cost).map(([k, v]) => [k, Math.floor(v / 3)])) : s.done ? null : {};
      const b = {id: 'h' + r, kind, x: 0, y: 0, done: !!s.done, p: s.p || 0, need, ready: !!s.full, grow: s.full ? 1 : s.night ? 0.5 : 0, goods: s.full ? {food: 80, wood: 30} : {}};
      if (kind === 'jetty') cell(c, r, () => { drawTile(g, 1, 0, '~', t); drawBuilding(g, b, {t, night: !!s.night, lit: !!s.night, hue: 20 + r * 47, cost, water: [1, 0]}); }, '.');      // (a jetty stands on the shore: water beside it)
      else cell(c, r, () => drawBuilding(g, b, {t, night: !!s.night, lit: !!s.night, hue: 20 + r * 47, cost}), kind === 'field' ? ',' : kind === 'quarry' ? '^' : kind === 'lodge' ? 'f' : '.');
    });
  });
  let r = kinds.length + 1;
  Object.entries(GREATS).forEach(([kind, cost]) => {
    label(kind, 10, 40 + CH * (r + 0.6), true);
    GSTAGES.forEach(([name, s], c) => {
      cell(c, r, () => { if (kind === 'lighthouse') drawTile(g, 1, 0, '~', t); drawBuilding(g, {id: 'g' + r, kind, x: 0, y: 0, p: 0, need: s.done ? null : {}, ...s}, {t, night: !!s.night, lit: !!s.night, hue: 200, cost, snow: s.snow || 0}); });
      label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98));
    });
    r++;
  });
  const bot = (over = {}) => ({id: 'b1', name: 'Miro', hue: 205, shape: 0, stage: 'adult', mood: 'content', low: 80, look: {ears: 0, tail: 0, belly: 0, eyes: 0}, ...over});
  label('shapes, ears', 10, 40 + CH * (r + 0.6), true);
  for (let c = 0; c < STAGES.length; c++) cell(c, r, () => { g.scale(1.3, 1.3); drawCreature(g, bot({shape: c % 4, hue: 20 + c * 40, look: {ears: c % 6, tail: c % 4, belly: c % 3, eyes: c % 3}}), {t, dir: c % 2 ? -1 : 1}); });
  r++; label('moods', 10, 40 + CH * (r + 0.6), true);
  const moods = ['content', 'cheerful', 'proud', 'joyful', 'hungry', 'starving', 'tired', 'lonely', 'grieving'];
  moods.forEach((m, c) => { cell(c, r, () => { g.scale(1.3, 1.3); drawCreature(g, bot({mood: m, hue: 150 + c * 22, shape: (c + 1) % 4, look: {ears: (c + 2) % 6, tail: 1, belly: 0, eyes: 0}}), {t, dir: 1}); }); label(m, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('at work', 10, 40 + CH * (r + 0.6), true);
  const tools = ['axe', 'pick', 'hammer', 'basket', 'rod', 'hoe', 'stake', null, null];
  tools.forEach((tl, c) => { cell(c, r, () => { g.scale(1.3, 1.3); drawCreature(g, bot({hue: 300 + c * 30, shape: c % 4, look: {ears: c % 6, tail: 2, belly: 2, eyes: 1}}), {t, dir: c % 2 ? -1 : 1, tool: tl, moving: c === 7, speaking: c === 8, carry: c === 7 ? 'wood' : null}); }); label(tl || (c === 7 ? 'walking, wood' : 'speaking'), 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('ages, loads, signs', 10, 40 + CH * (r + 0.6), true);
  const more = [['child', {stage: 'child'}, {}, 0.85], ['adult', {}, {}], ['elder', {stage: 'elder'}, {}], ['asleep', {}, {asleep: true}], ['stone', {}, {carry: 'stone'}], ['food', {}, {carry: 'food'}], ['selected', {}, {selected: true}], ['weak', {low: 10, mood: 'starving'}, {}], ['signs', {}, {}]];
  more.forEach(([name, over, o, size = 1], c) => { cell(c, r, () => { g.scale(1.3 * size, 1.3 * size); drawCreature(g, bot({hue: 40 + c * 33, shape: (c + 2) % 4, look: {ears: (c + 3) % 6, tail: 3, belly: 1, eyes: 2}, ...over}), {t, dir: 1, ...o}); if (name === 'signs') ['zzz', 'heart', 'bulb', 'note', 'bang', 'dots', 'cloud'].forEach((e, i) => emote(g, e, -34 + i * 12, -34 - (i % 2) * 12, t)); }); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('what grows', 10, 40 + CH * (r + 0.6), true);
  [['tree', 12, 'f'], ['tree', 0, 'f'], ['berries', 5, 'f'], ['berries', 0, 'f'], ['boulder', 30, '^'], ['boulder', 0, '^'], ['fish', 8, '~'], [null, 0, ','], [null, 0, '~']].forEach(([kind, stock, tile], c) => cell(c, r, () => kind && drawNode(g, 0, 0, kind, stock), tile));
  r++; label('for making', 10, 40 + CH * (r + 0.6), true);
  [['reeds', 6, '.'], ['reeds', 0, '.'], ['clay', 24, ','], ['clay', 0, ','], ['ore', 14, '^'], ['ore', 0, '^'], ['herbs', 4, 'f'], ['herbs', 0, 'f'], [null, 0, '.']].forEach(([kind, stock, tile], c) => cell(c, r, () => kind && drawNode(g, 0, 0, kind, stock, undefined, t), tile));
  r++; label('tools, clothes', 10, 40 + CH * (r + 0.6), true);
  const kit2 = [['bare hands', {}, {tool: 'axe'}], ['stone axe', {}, {tool: 'axe', tier: 'stone'}], ['iron axe', {}, {tool: 'axe', tier: 'iron'}], ['iron pick', {}, {tool: 'pick', tier: 'iron'}], ['stone hammer', {}, {tool: 'hammer', tier: 'stone'}],
    ['a cloak', {wear: {cloak: 215}}, {}], ['a hat', {wear: {hat: 40}}, {}], ['a scarf', {wear: {scarf: 350}}, {}], ['all three', {wear: {cloak: 130, hat: 20, scarf: 280}}, {moving: true}]];
  kit2.forEach(([name, over, o], c) => { cell(c, r, () => { g.scale(1.3, 1.3); drawCreature(g, bot({hue: 190 + c * 37, shape: c % 4, look: {ears: (c + 1) % 6, tail: c % 4, belly: c % 3, eyes: 0}, ...over}), {t, dir: c % 2 ? -1 : 1, ...o}); }); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  // a town that grows outward: houses in their three kinds, a bridge, the wall
  const house = (over = {}) => ({id: 'hh', kind: 'house', x: 0, y: 0, done: true, p: 1, need: null, level: 1, hue: 205, ...over}), HC = {wood: 22, stone: 4};
  r++; label('a house', 10, 40 + CH * (r + 0.6), true);
  [['marked out', {done: false, p: 0, need: {...HC}}], ['45%', {done: false, p: 0.45, need: {}}], ['90%', {done: false, p: 0.9, need: {}}], ['of timber', {}], ['at night', {}, true], ['being raised', {up: {level: 2, p: 0.5, need: {}}}],
    ['of brick', {level: 2, hue: 20}], ['a floor goes on', {level: 2, hue: 20, up: {level: 3, p: 0.55, need: {}}}], ['two floors', {level: 3, hue: 320}]]
    .forEach(([name, over, night], c) => { cell(c, r, () => drawBuilding(g, house(over), {t, night: !!night, lit: !!night, hue: over.hue || 205, cost: HC})); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('a bridge', 10, 40 + CH * (r + 0.6), true);
  const bridge = (over = {}) => ({id: 'hb', kind: 'bridge', x: 0, y: 0, done: false, p: 0, need: {wood: 6}, span: [[1, 0]], cost: {wood: 12, stone: 4}, ...over});
  [['marked out', bridge(), '.'], ['its head', bridge({done: true, need: null}), '.'], ['at night', bridge({done: true, need: null}), '.', true]].forEach(([name, b, tile, night], c) => { cell(c, r, () => drawBuilding(g, b, {t, night: !!night, hue: 150, cost: b.cost}), tile); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  [['posts', 0.3, [1, 0]], ['half laid', 0.7, [1, 0]], ['laid', 1, [1, 0]], ['the other way', 1, [0, 1]], ['half, that way', 0.7, [0, -1]], ['in snow', 1, [1, 0], look('winter', {snow: 1})]]
    .forEach(([name, k, along, L], i) => { cell(3 + i, r, () => drawDeck(g, 0, 0, {along, k}, L), '~', L); label(name, 110 + CW * (3 + i) + 8, 40 + CH * (r + 0.98)); });
  r++; label('the wall', 10, 40 + CH * (r + 0.6), true);
  [['marked out', {kind: 'wall', along: 'x', k: 0}], ['begun', {kind: 'wall', along: 'x', k: 0, begun: true}], ['half up', {kind: 'wall', along: 'x', k: 0.5, begun: true}], ['a stretch', {kind: 'wall', along: 'x', k: 1}], ['the other way', {kind: 'wall', along: 'y', k: 1}],
    ['a gate', {kind: 'gate', along: 'x', k: 1}], ['a gate, that way', {kind: 'gate', along: 'y', k: 1}], ['a tower rising', {kind: 'tower', along: 'x', k: 0.55, begun: true}], ['a tower', {kind: 'tower', along: 'x', k: 1, hue: 20}]]
    .forEach(([name, q], c) => { cell(c, r, () => drawWallTile(g, 0, 0, q, {t, night: false, snow: 0})); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('the wall at night, in snow', 10, 40 + CH * (r + 0.6), true);
  [[{kind: 'wall', along: 'x', k: 1}, true, 0], [{kind: 'gate', along: 'x', k: 1}, true, 0], [{kind: 'gate', along: 'y', k: 1}, true, 0], [{kind: 'tower', along: 'x', k: 1, hue: 200}, true, 0], [{kind: 'wall', along: 'x', k: 1}, false, 1], [{kind: 'wall', along: 'y', k: 1}, false, 1],
    [{kind: 'gate', along: 'x', k: 1}, false, 1], [{kind: 'tower', along: 'x', k: 1, hue: 200}, false, 1], [{kind: 'gate', along: 'x', k: 0.5, begun: true}, false, 0]]
    .forEach(([q, night, snow], c) => cell(c, r, () => drawWallTile(g, 0, 0, q, {t, night, snow}), '.', snow ? look('winter', {snow: 1}) : undefined));
  r++; label('graves, a feast', 10, 40 + CH * (r + 0.6), true);
  [['a stone', 20, undefined, false], ['another', 200, undefined, false], ['the day of the burial', 320, undefined, true], ['in autumn', 90, look('autumn'), false], ['in snow', 140, look('winter', {snow: 1}), false]]
    .forEach(([name, hue, L, lit], c) => { cell(c, r, () => drawGrave(g, 0, 0, hue, L, lit), '.', L); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  cell(6, r, () => { g.scale(0.36, 0.36); drawGarland(g, 0, 0, t, false); }, null); label('lanterns for a feast', 110 + CW * 6 + 8, 40 + CH * (r + 0.98));
  cell(8, r, () => { g.scale(0.36, 0.36); drawGarland(g, 0, 0, t, true); }, null); label('at night', 110 + CW * 8 + 8, 40 + CH * (r + 0.98));
  // wild animals and visitors: a pen and its sheep, wolves, a deer, birds, whoever comes from elsewhere; and the ways under everyone's feet
  const pen = (over = {}) => ({id: 'hp', kind: 'pen', x: 0, y: 0, done: true, p: 1, need: null, ...over}), PC = {wood: 10};
  r++; label('a pen', 10, 40 + CH * (r + 0.6), true);
  [['marked out', {done: false, p: 0, need: {...PC}}], ['30%', {done: false, p: 0.3, need: {}}], ['70%', {done: false, p: 0.7, need: {}}], ['empty', {}], ['three sheep', {}, {n: 3, lambs: 0, bare: 0}], ['full, two lambs', {}, {n: 6, lambs: 2, bare: 0}],
    ['just shorn', {}, {n: 4, lambs: 0, bare: 4}], ['at night', {}, {n: 5, lambs: 1, bare: 1}, true], ['in snow', {}, {n: 4, lambs: 0, bare: 0}, false, look('winter', {snow: 1})]]
    .forEach(([name, over, flock, night, L], c) => { cell(c, r, () => drawBuilding(g, pen(over), {t, night: !!night, hue: 95, cost: PC, flock, snow: L ? 1 : 0}), '.', L); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('sheep, wolves', 10, 40 + CH * (r + 0.6), true);
  [['a sheep', () => drawSheep(g, 0, 0, {t, dir: 1})], ['the other way', () => drawSheep(g, 0, 0, {t: t + 900, dir: -1})], ['walking', () => drawSheep(g, 0, 0, {t, dir: 1, walking: true, stride: t / 90})],
    ['shorn', () => drawSheep(g, 0, 0, {t, dir: 1, bare: true})], ['a lamb', () => drawSheep(g, 0, 0, {t, dir: -1, lamb: true})], ['a wolf', () => drawWolf(g, 0, 0, {t, dir: 1})],
    ['on the prowl', () => drawWolf(g, 0, 0, {t, dir: -1, walking: true, stride: t / 80})], ['howling', () => drawWolf(g, 0, 0, {t, dir: 1, howl: true})], ['slinking off', () => drawWolf(g, 0, 0, {t, dir: -1, full: true, walking: true, stride: t / 80})]]
    .forEach(([name, fn], c) => { cell(c, r, fn, c >= 5 ? 'f' : '.'); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('a deer, birds, guests', 10, 40 + CH * (r + 0.6), true);
  [['grazing', () => drawDeer(g, 0, 0, {t, dir: 1, pose: 'graze'})], ['alert, a stag', () => drawDeer(g, 0, 0, {t, dir: -1, pose: 'alert', stag: true})], ['off into the trees', () => drawDeer(g, 0, 0, {t, dir: 1, pose: 'run', stride: t / 55})],
    ['birds', () => { for (let i = 0; i < 4; i++) drawBird(g, -19 + i * 13, -3 + (i % 2) * 7, t, i * 1.7); }], ['a wedge of them', () => { for (let i = 0; i < 7; i++) drawBird(g, -Math.ceil(i / 2) * 7 + 12, 1 + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 3.4, t, i * 1.3, 0.8); }],
    ['the trader', () => { g.scale(1.3, 1.3); drawCreature(g, bot({hue: 28, shape: 1, look: {ears: 2, tail: 0, belly: 1, eyes: 0}}), {t, dir: 1, pack: 'trader'}); }],
    ['on the road', () => { g.scale(1.3, 1.3); drawCreature(g, bot({hue: 28, shape: 1, look: {ears: 2, tail: 0, belly: 1, eyes: 0}}), {t, dir: -1, pack: 'trader', moving: true}); }],
    ['a stranger', () => { g.scale(1.3, 1.3); drawCreature(g, bot({hue: 265, shape: 3, look: {ears: 4, tail: 2, belly: 0, eyes: 1}}), {t, dir: 1, pack: 'stranger'}); }],
    ['walking on', () => { g.scale(1.3, 1.3); drawCreature(g, bot({hue: 265, shape: 3, mood: 'lonely', look: {ears: 4, tail: 2, belly: 0, eyes: 1}}), {t, dir: -1, pack: 'stranger', moving: true}); }]]
    .forEach(([name, fn], c) => { cell(c, r, fn, c < 3 ? 'f' : '.'); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('the town’s dog', 10, 40 + CH * (r + 0.6), true);
  [['a dog', () => { g.scale(1.25, 1.25); drawDog(g, 0, 0, {t, dir: 1}); }], ['trotting', () => { g.scale(1.25, 1.25); drawDog(g, 0, 0, {t, dir: -1, walking: true, stride: t / 80}); }],
    ['asleep at the door', () => { drawBuilding(g, {id: 'h', kind: 'shelter', x: 0, y: 0, done: true, p: 1, need: null}, {t, night: true, hue: 30, cost: COST.shelter}); g.translate(24, 9); g.scale(1.25, 1.25); drawDog(g, 0, 0, {t, dir: 1, asleep: true}); }],
    ['at the heels', () => { g.save(); g.scale(1.3, 1.3); drawCreature(g, bot({hue: 120, shape: 2, look: {ears: 1, tail: 1, belly: 0, eyes: 0}}), {t, dir: 1, moving: true}); g.restore(); g.translate(-22, 8); g.scale(1.25, 1.25); drawDog(g, 0, 0, {t, dir: 1, walking: true, stride: t / 80}); }]]
    .forEach(([name, fn], c) => { cell(c, r, fn, '.'); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('ways', 10, 40 + CH * (r + 0.6), true);
  [['a trail', 1, [1, 1, 0, 0]], ['trodden deep', 2, [0, 0, 2, 2]], ['paved', 3, [3, 3, 0, 0]], ['the other way', 3, [0, 0, 3, 3]], ['a corner', 3, [3, 0, 3, 0]], ['a crossing', 3, [3, 3, 3, 3]], ['an end, a trail goes on', 3, [0, 3, 0, 0]],
    ['one stone', 3, [0, 0, 0, 0]], ['lit at night', 3, [3, 3, 0, 3], true]]
    .forEach(([name, how, to, lamp], c) => { cell(c, r, () => drawWay(g, 0, 0, how, to, undefined, !!lamp, !!lamp, t)); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  // a lived-in look: what gathers round a home, what a trade leaves at its door, what they carry, and a home by night
  const home = (id, L, about, over = {}, night = false, lit = false) => () => { const b = {id, kind: 'shelter', x: 0, y: 0, done: true, p: 1, need: null, hue: 30, ...over};
    drawBuilding(g, b, {t, night, lit, hue: b.hue, cost: COST.shelter, snow: L ? L.snow : 0}); drawPatina(g, b, {t, L, snow: L ? L.snow : 0, home: about}); };
  r++; label('a home with time', 10, 40 + CH * (r + 0.6), true);
  [['new', home('h1', look('summer'), {age: 0})], ['a day on', home('h1', look('summer'), {age: 1.5})], ['after some days', home('h2', look('summer'), {age: 5})], ['in spring', home('h3', look('spring'), {age: 9})],
    ['in autumn', home('h4', look('autumn'), {age: 9, trade: 'farm'}), look('autumn')], ['in snow, a child', home('h2', look('winter', {snow: 1}), {age: 9, child: true}), look('winter', {snow: 1})],
    ['a house', home('h6', look('summer'), {age: 9}, {kind: 'house', level: 2, hue: 200})], ['with a garden', home('h6', look('summer'), {age: 9, trade: 'weave'}, {kind: 'house', level: 3, hue: 320})],
    ['a brick house in autumn', home('h4', look('autumn'), {age: 9}, {kind: 'house', level: 2, hue: 20}), look('autumn')]]
    .forEach(([name, fn, L], c) => { cell(c, r, fn, '.', L); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('a trade at the door', 10, 40 + CH * (r + 0.6), true);
  ['fish', 'smith', 'weave', 'farm', 'wood', 'stone', 'build', 'herd'].forEach((trade, c) => { cell(c, r, home('h3', look('summer'), {age: 4, trade}, c % 2 ? {kind: 'house', level: 1, hue: 40 + c * 40} : {})); label({fish: 'the fisher', smith: 'the smith', weave: 'the weaver', farm: 'the farmer', wood: 'the woodcutter', stone: 'the mason', build: 'the builder', herd: 'the shepherd'}[trade], 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  cell(8, r, home('h3', look('summer'), {age: 4, trade: 'fish'}, {kind: 'house', level: 3, hue: 280})); label('beside a garden', 110 + CW * 8 + 8, 40 + CH * (r + 0.98));
  r++; label('what they carry', 10, 40 + CH * (r + 0.6), true);
  ['wood', 'stone', 'food', 'reeds', 'clay', 'ore', 'wool', 'cloth', 'bricks'].forEach((what, c) => { cell(c, r, () => { g.scale(1.3, 1.3); drawCreature(g, bot({hue: 20 + c * 38, shape: c % 4, look: {ears: c % 6, tail: c % 4, belly: c % 3, eyes: 0}}), {t, dir: c % 2 ? -1 : 1, moving: true, stride: t / 90, carry: what}); }); label(what, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('a home by night', 10, 40 + CH * (r + 0.6), true);
  [['someone is up', home('h2', look('summer'), {age: 5}, {}, true, true)], ['all asleep', home('h2', look('summer'), {age: 5}, {}, true, false)], ['a house, lit', home('h6', look('summer'), {age: 5}, {kind: 'house', level: 2, hue: 200}, true, true)],
    ['a house, dark', home('h6', look('summer'), {age: 5}, {kind: 'house', level: 3, hue: 200}, true, false)], ['iron on the back', () => { g.scale(1.3, 1.3); drawCreature(g, bot({hue: 260, shape: 1}), {t, dir: 1, moving: true, stride: t / 90, carry: 'iron'}); }],
    ['by the fire', () => { g.scale(1.3, 1.3); drawCreature(g, bot({hue: 120, shape: 2}), {t, dir: 1, sit: true}); }], ['dancing', () => { g.scale(1.3, 1.3); g.translate(0, -Math.abs(Math.sin(t / 260)) * 3); drawCreature(g, bot({hue: 320, shape: 3, mood: 'merry'}), {t, dir: Math.sin(t / 900) > 0 ? 1 : -1, moving: true, stride: t / 70}); }]]
    .forEach(([name, fn], c) => { cell(c, r, fn); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  // a land with secrets: the five places someone may find, and what goes on at them; a jetty whichever way its water lies
  const PLACES = [['spring', '^', 'a hot spring'], ['stones', '.', 'old standing stones'], ['greattree', 'f', 'a giant tree'], ['beetree', 'f', 'a bee tree'], ['crag', '^', 'a lookout crag']];
  r += 2; label('places to find', 10, 40 + CH * (r + 0.6), true);      // (a row is left free above each: the giant tree is taller than a row)
  PLACES.forEach(([kind, ground, name], c) => { cell(c, r, () => drawPlace(g, 0, 0, kind, {L: look('summer'), t, stock: kind === 'stones' ? 36 : 9}), ground); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  [['honey gone', 'beetree', 'f', {stock: 0}], ['the stones carried off', 'stones', '.', {stock: 0}], ['the spring at night', 'spring', '^', {night: true}], ['the bee tree at night', 'beetree', 'f', {stock: 9, night: true}]]
    .forEach(([name, kind, ground, env], i) => { cell(5 + i, r, () => drawPlace(g, 0, 0, kind, {L: look('summer'), t, ...env}), ground); label(name, 110 + CW * (5 + i) + 8, 40 + CH * (r + 0.98)); });
  r += 2; label('out at a place', 10, 40 + CH * (r + 0.6), true);
  [['bathing', () => { drawPlace(g, 0, 0, 'spring', {L: look('winter', {snow: 1}), t}); g.translate(0, 2.5); g.scale(1.3, 1.3); drawCreature(g, bot({hue: 20, shape: 1}), {t, dir: 1, sit: true}); oval2(g, 0, 0.6, 10.5, 4.2, 'rgba(79,164,172,.9)'); }, '^', look('winter', {snow: 1})],
    ['under the tree', () => { drawPlace(g, 0, 0, 'greattree', {L: look('summer'), t}); g.translate(6, 6); g.scale(1.3, 1.3); drawCreature(g, bot({hue: 300, shape: 2}), {t, dir: -1, sit: true}); }, 'f'],
    ['looking out', () => { drawPlace(g, 0, 0, 'crag', {L: look('summer'), t}); g.translate(8, -24); g.scale(1.3, 1.3); drawCreature(g, bot({hue: 150, shape: 3}), {t, dir: 1}); }, '^'],
    ['a jetty, water to the south', () => { drawTile(g, 0, 1, '~', t); drawBuilding(g, {id: 'hj', kind: 'jetty', x: 0, y: 0, done: true, p: 1, need: null}, {t, hue: 40, cost: COST.jetty, water: [0, 1]}); }, '.'],
    ['to the west', () => { drawTile(g, -1, 0, '~', t); drawBuilding(g, {id: 'hj', kind: 'jetty', x: 0, y: 0, done: true, p: 1, need: null}, {t, hue: 40, cost: COST.jetty, water: [-1, 0]}); }, '.'],
    ['to the north', () => { drawTile(g, 0, -1, '~', t); drawBuilding(g, {id: 'hj', kind: 'jetty', x: 0, y: 0, done: true, p: 1, need: null}, {t, hue: 40, cost: COST.jetty, water: [0, -1]}); }, '.'],
    ['in ice and snow', () => { const L = look('winter', {snow: 1}); drawTile(g, 1, 0, '~', t, L); drawBuilding(g, {id: 'hj', kind: 'jetty', x: 0, y: 0, done: true, p: 1, need: null}, {t, hue: 40, cost: COST.jetty, water: [1, 0], frozen: true, snow: 1}); }, '.', look('winter', {snow: 1})],
    ['a lodge in snow', () => drawBuilding(g, {id: 'hl', kind: 'lodge', x: 0, y: 0, done: true, p: 1, need: null}, {t, hue: 40, cost: COST.lodge, snow: 1}), 'f', look('winter', {snow: 1})],
    ['a quarry in snow', () => drawBuilding(g, {id: 'hq', kind: 'quarry', x: 0, y: 0, done: true, p: 1, need: null}, {t, hue: 40, cost: COST.quarry, snow: 1}), '^', look('winter', {snow: 1})]]
    .forEach(([name, fn, ground, L], c) => { cell(c, r, fn, ground, L); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  // the seasons: what grows and what was built, in each of them (the wind moves the trees: `t` runs)
  const done = kind => ({id: 'h', kind, x: 0, y: 0, done: true, p: 1, need: null, ready: kind === 'field', grow: 1, goods: {food: 40}});
  // what a town has agreed on about its looks: doors and shutters in one colour, a lantern at every door, flowers at every window, one flag
  const sights = [['a town’s customs', {doors: 'blue', lanterns: 1, flowers: 1, flag: 'red'}, false, look('summer')], ['by night', {doors: 'blue', lanterns: 1, flowers: 1, flag: 'red'}, true, look('summer')],
    ['other colours, snow', {doors: 'yellow', lanterns: 1, flowers: 1, flag: 'green'}, false, look('winter', {snow: 1})]];
  for (const [name, laws, night, L] of sights) {
    r++; label(name, 10, 40 + CH * (r + 0.6), true);
    const env = (cost, more = {}) => ({t, night, lit: false, hue: 30, cost, snow: L.snow, laws, frozen: L.season === 'winter', ...more});
    [['shelter', () => drawBuilding(g, done('shelter'), env(COST.shelter))], ['a house', () => drawBuilding(g, house({level: 1, hue: 150}), env(HC, {hue: 150}))],
      ['two floors', () => drawBuilding(g, house({level: 3, hue: 280}), env(HC, {hue: 280}))], ['store', () => drawBuilding(g, done('store'), env(COST.store))],
      ['workshop', () => drawBuilding(g, done('workshop'), env(COST.workshop))], ['weaver', () => drawBuilding(g, done('weaver'), env(COST.weaver))],
      ['meeting place', () => drawBuilding(g, done('meeting_place'), env(COST.meeting_place))], ['a tower', () => drawWallTile(g, 0, 0, {kind: 'tower', along: 'x', k: 1, hue: 40}, {t, night, snow: L.snow, laws})],
      ['without them', () => drawBuilding(g, house({level: 2, hue: 150}), {t, night, lit: false, hue: 150, cost: HC, snow: L.snow})]]
      .forEach(([what, fn], c) => { cell(c, r, fn, '.', L); if (name === 'a town’s customs') label(what, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  }
  for (const [name, L] of LOOKS) {
    r++; label(name, 10, 40 + CH * (r + 0.6), true);
    [['tree', 12, 'f'], ['tree', 0, 'f'], ['berries', 5, 'f'], ['berries', 0, 'f'], ['boulder', 30, '^'], ['fish', 8, '~'], [null, 0, '.'], [null, 0, ','], [null, 0, '~']]
      .forEach(([kind, stock, tile], c) => cell(c, r, () => kind && drawNode(g, 0, 0, kind, stock, L, t), tile, L));
    r++;
    ['shelter', 'store', 'workshop', 'well', 'meeting_place', 'monument', 'field'].forEach((kind, c) => cell(c, r, () => drawBuilding(g, done(kind), {t, night: false, hue: 30, cost: COST[kind], snow: L.snow}), kind === 'field' ? ',' : '.', L));
    cell(7, r, () => drawBuilding(g, {...done('field'), ready: false, grow: 0.5}, {t, night: false, hue: 30, cost: COST.field, snow: L.snow}), ',', L);
    cell(8, r, () => drawBuilding(g, done('shelter'), {t, night: true, hue: 30, cost: COST.shelter, snow: L.snow}), '.', L);
    r++;
    [['reeds', 6, '.'], ['clay', 24, ','], ['ore', 14, '^']].forEach(([kind, stock, tile], c) => cell(c, r, () => drawNode(g, 0, 0, kind, stock, L, t), tile, L));
    ['weaver', 'kiln', 'smithy'].forEach((kind, c) => cell(3 + c, r, () => drawBuilding(g, done(kind), {t, night: false, hue: 30, cost: COST[kind], snow: L.snow}), '.', L));
    cell(6, r, () => drawBuilding(g, done('smithy'), {t, night: true, hue: 30, cost: COST.smithy, snow: L.snow}), '.', L);
    [[7, {wear: {cloak: 20, scarf: 200}}, 0], [8, {wear: {cloak: 280, hat: 95, scarf: 50}, stage: 'elder'}, 2]].forEach(([c, over, shape]) => cell(c, r, () => { g.scale(1.3, 1.3); drawCreature(g, bot({hue: 150 + c * 40, shape, ...over}), {t, dir: 1}); }, '.', L));
    r++;
    [1, 2, 3].forEach((level, c) => cell(c, r, () => drawBuilding(g, house({level, hue: 30 + c * 120}), {t, night: false, hue: 30 + c * 120, cost: HC, snow: L.snow}), '.', L));
    cell(3, r, () => drawBuilding(g, house({level: 3, hue: 280}), {t, night: true, hue: 280, cost: HC, snow: L.snow}), '.', L);
    cell(4, r, () => drawDeck(g, 0, 0, {along: [1, 0], k: 1}, L), '~', L);
    [['wall', 'x'], ['gate', 'x'], ['tower', 'x'], ['wall', 'y']].forEach(([kind, along], c) => cell(5 + c, r, () => drawWallTile(g, 0, 0, {kind, along, k: 1, hue: 40}, {t, night: false, snow: L.snow}), '.', L));
    r++;
    cell(0, r, () => drawBuilding(g, pen(), {t, night: false, hue: 95, cost: PC, flock: {n: 4, lambs: 1, bare: 1}, snow: L.snow}), '.', L);
    cell(1, r, () => drawSheep(g, 0, 0, {t, dir: 1}), '.', L); cell(2, r, () => drawWolf(g, 0, 0, {t, dir: -1}), 'f', L); cell(3, r, () => drawDeer(g, 0, 0, {t, dir: 1, pose: 'alert', stag: true}), 'f', L);
    [[1, [1, 1, 0, 0]], [2, [2, 2, 0, 0]], [3, [3, 3, 0, 0]], [3, [3, 3, 3, 3]], [3, [0, 3, 3, 0]]].forEach(([how, to], c) => cell(4 + c, r, () => drawWay(g, 0, 0, how, to, L, false, false, t), c === 4 ? 'f' : '.', L));
    r += 2;                              // the places out on the land, and the outposts, as this season shows them
    PLACES.forEach(([kind, ground], c) => cell(c, r, () => drawPlace(g, 0, 0, kind, {L, t, stock: kind === 'stones' ? 36 : 9}), ground, L));
    cell(5, r, () => { drawTile(g, 1, 0, '~', t, L); drawBuilding(g, {id: 'hj', kind: 'jetty', x: 0, y: 0, done: true, p: 1, need: null}, {t, hue: 40, cost: COST.jetty, water: [1, 0], snow: L.snow, frozen: L.season === 'winter'}); }, '.', L);
    cell(6, r, () => drawBuilding(g, {id: 'hl', kind: 'lodge', x: 0, y: 0, done: true, p: 1, need: null}, {t, hue: 40, cost: COST.lodge, snow: L.snow}), 'f', L);
    cell(7, r, () => drawBuilding(g, {id: 'hq', kind: 'quarry', x: 0, y: 0, done: true, p: 1, need: null}, {t, hue: 40, cost: COST.quarry, snow: L.snow}), '^', L);
    r++;                                 // homes with what has gathered round them, as this season shows it
    [['h2', {age: 9, child: true}, {}], ['h4', {age: 9, trade: 'farm'}, {}], ['h6', {age: 9, trade: 'fish'}, {kind: 'house', level: 2, hue: 200}], ['h8', {age: 9, trade: 'wood', child: true}, {kind: 'house', level: 3, hue: 30}], ['h10', {age: 9, trade: 'herd'}, {kind: 'house', level: 1, hue: 120}]]
      .forEach(([id, about, over], c) => cell(c, r, home(id, L, about, over), '.', L));
  }
  r += 2; label('more places (8.4)', 10, 40 + CH * (r + 0.6), true);      // a land of its own has four more kinds of place: here in summer, and as the seasons show them
  [['ruins', '.', {}, 'old ruins'], ['waterfall', '^', {face: [1, 0]}, 'a waterfall'], ['waterfall', '^', {face: [0, 1], L: look('winter', {snow: 1})}, 'frozen'], ['cave', '^', {face: [1, 0]}, 'a cave'],
   ['cave', '^', {face: [0, 1], L: look('winter', {snow: 1})}, 'a cave in snow'], ['pond', '.', {face: [1, 0]}, 'a lily pond'], ['pond', '.', {face: [0, 1], L: look('autumn')}, 'in autumn'],
   ['pond', '.', {face: [1, 0], L: look('winter', {snow: 1})}, 'iced over'], ['ruins', '.', {L: look('winter', {snow: 1})}, 'ruins in snow']]
    .forEach(([kind, ground, env, name], c) => { const L = env.L || look('summer'); cell(c, r, () => { if (env.face) drawTile(g, env.face[0], env.face[1], '~', t, L); drawPlace(g, 0, 0, kind, {L, t, face: env.face}); }, ground, L); label(name, 110 + CW * c + 8, 40 + CH * (r + 0.98)); });
  r++; label('portraits', 10, 40 + CH * (r + 0.6), true);
  requestAnimationFrame(draw);
}
// portraits are separate canvases, as in the panels
const holder = document.createElement('div'); holder.style.cssText = `position:absolute;left:110px;top:${40 + CH * (rows - 1) + 60}px;display:flex;gap:14px`;
document.body.append(holder);
const faces = ['content', 'cheerful', 'proud', 'joyful', 'hungry', 'tired', 'lonely', 'grieving', 'asleep'].map((m, i) => {
  const c = document.createElement('canvas'); c.style.cssText = 'width:72px;height:72px;border-radius:50%;background:#f3ead6'; holder.append(c);
  return [c, {id: 'p' + i, name: 'P', hue: i * 40, shape: i % 4, stage: i === 7 ? 'elder' : 'adult', mood: m === 'asleep' ? 'content' : m, low: 80, look: {ears: i % 6, tail: i % 4, belly: i % 3, eyes: i % 3}}, m === 'asleep'];
});
(function tick(t) { faces.forEach(([c, b, asleep]) => portrait(c, b, t, {asleep})); requestAnimationFrame(tick); })(0);
requestAnimationFrame(draw);
