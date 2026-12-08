/* Watch mode: the town as a show. A director chooses what the camera looks at, stays until the scene is over, and
   says in one line under the picture what it is. It only looks: nothing here changes the town.

   A shot is {rank, kind, min, max (milliseconds), caption (text, or a function of the moment), and where to look:
   `bot` (followed), `pos` (flown to) or `aim` (a function of the moment that gives the place), `z` (how close),
   `done` (a function of the moment: is the scene over?)}. What ranks higher cuts in; what ranks the same waits its
   turn; a talk is never left in its middle for something smaller.

   The same director serves "Follow the action" (Settings): the camera alone, with the page as it is, whenever nobody
   has steered for a while. Besides what happens it shows the place (8.3): a pan over the town at dawn and at dusk, a
   storm coming in over the water, a work that has just been finished.

   A tour (8.3, “While you were away”): the camera goes from one place to the next, a few seconds each, with what
   happened there under the picture; nothing else cuts in, and touching the picture ends it. */
import { A, $, el, bus, post, doing, pretty, onlooker } from './util.js';
import { icon } from './icons.js';
import * as world from './world.js';
import { closeCard } from './cards/base.js';
import { prefs } from './cards/settings.js';

const RANK = {wolves: 9, gathering: 8, life: 7, guest: 6, scenery: 6, rift: 5, talk: 4, made: 3, wander: 1};
const STOP = 5500;              // a tour's stop: so long at each place (milliseconds)
const FRESH = 25000;            // a moment that has waited longer for its turn is no news any more
const HANDS_OFF = 20000;        // "Follow the action": so long after the last touch the camera is the director's again
export const state = {on: false, shot: null, queue: [], shown: [], caption: '', touring: null, toured: []};     // (for whoever checks what it does)
let touched = 0, before = null, seenAt = {}, scenes = {};

const now = () => performance.now();
const active = () => A.live && (state.on || (prefs.action && now() - touched > HANDS_OFF));
const say = s => typeof s.caption === 'function' ? s.caption(A.cur) : s.caption || '';

function look(s) {              // the camera goes where the shot is
  if (s.bot && A.cur && A.cur.by[s.bot]) { A.selected = s.bot; world.cam.follow = true; world.cam.to = null; if (s.z) world.zoomTo(s.z); }
  else if (s.pos) { A.selected = null; world.flyTo(s.pos[0], s.pos[1], s.z || null); }
}
function cut(s) {
  s.at = now();
  state.shot = s; state.shown.push(s.kind); if (state.shown.length > 60) state.shown.shift();
  look(s);
  caption(say(s));
}
function offer(s) {
  s.born = now();
  const cur = state.shot;
  if (!cur || s.rank > cur.rank || (s.rank === cur.rank && cur.rank <= RANK.made && now() - cur.at > cur.min)) cut(s);
  else if (s.kind !== 'talk' && s.rank >= RANK.made) { state.queue.push(s); if (state.queue.length > 8) state.queue.shift(); }      // (a talk is seen from its first word or not at all)
}

/* Something to look at when nothing happens: whoever is up and has been seen least lately; at night, the sleeping town. */
function wander(f) {
  const up = f.bots.filter(b => b.task !== 'rest');
  if (!up.length || A.S.passing) {
    const c = A.W.center || [A.W.size[0] / 2, A.W.size[1] / 2];
    return {rank: RANK.wander, kind: 'night', pos: c, z: 1.0, min: 6000, max: 40000, done: m => m.bots.some(b => b.task !== 'rest') && !A.S.passing,
      caption: m => m.clock.night ? `Night over ${A.W.name}. ${m.bots.every(b => b.task === 'rest') ? 'Everyone is asleep.' : 'Most are asleep.'}` : `${A.W.name} rests.`};
  }
  const lively = b => (b.moving ? 2 : 0) + (b.task && b.task !== 'idle' ? 1 : 0);
  const who = up.slice().sort((a, b) => (seenAt[a.id] || 0) - (seenAt[b.id] || 0) || lively(b) - lively(a) || (a.id < b.id ? -1 : 1))[0];
  seenAt[who.id] = now();
  return {rank: RANK.wander, kind: 'wander', bot: who.id, z: 1.7, min: 9000, max: 22000, done: m => !m.by[who.id] || m.by[who.id].task === 'rest',
    caption: m => { const b = m.by[who.id]; return b ? `${b.name}: ${doing(b)[0]}` : ''; }};
}

/* The place itself, now and then: at dawn and at dusk a slow pan across the town (once each a day). */
function scenery(f) {
  const [dusk, dawn] = A.W.night || [1260, 360], m = f.clock.minute, day = f.clock.day;
  const which = m >= dawn && m < dawn + 45 ? 'dawn' : m >= dusk - 50 && m < dusk + 10 ? 'dusk' : '';
  if (!which || scenes[which] === day || A.S.passing) return null;
  scenes[which] = day;
  const c = A.W.center || [A.W.size[0] / 2, A.W.size[1] / 2], r = 7, t0 = now();
  return {rank: RANK.scenery, kind: 'scenery', z: 0.85, min: 11000, max: 14000, aim: () => { const k = Math.min(1, (now() - t0) / 14000); return [c[0] - r + 2 * r * k, c[1] + r * 0.6 - 1.2 * r * k]; },
    caption: which === 'dawn' ? `Dawn over ${A.W.name}.` : `Evening falls over ${A.W.name}.`};
}
/* The water nearest the town's middle (for a storm that comes in over it): [x, y], or the middle itself. */
function water() {
  const rows = A.W.rows, c = A.W.center || [A.W.size[0] / 2, A.W.size[1] / 2];
  let best = null;
  for (let y = Math.max(0, Math.round(c[1]) - 22); y < Math.min(rows.length, Math.round(c[1]) + 23); y++)
    for (let x = Math.max(0, Math.round(c[0]) - 22); x < Math.min(rows[0].length, Math.round(c[0]) + 23); x++)
      if (rows[y][x] === '~') { const d = Math.abs(x - c[0]) + Math.abs(y - c[1]); if (!best || d < best[0]) best = [d, x, y]; }
  return best ? [best[1], best[2]] : c;
}

/* What has just happened (an event of the town, and the notice the page made of it, if it made one): is it a shot? */
export function heard(e, text) {
  if (!A.cur) return;
  const cur = state.shot, k = e.k, place = e.pos ? {pos: e.pos} : e.bot && A.cur.by[e.bot] ? {bot: e.bot} : null;
  const talking = (m, id) => { const x = m.by[id]; return !!x && (x.task === 'talk' || !!x.pause || (!!x.said && m.t - x.said_t <= (x.hold || 0) + 3)); };
  if (cur && cur.kind === 'gathering' && text && ['assembly', 'custom', 'feast', 'funeral', 'joined', 'turned', 'dispersed'].includes(k)) { cur.caption = text; caption(text); return; }
  if (cur && cur.kind === 'talk' && k === 'say' && cur.pair.includes(e.bot) && cur.pair.includes(e.to)) {
    cur.spoke = true;
    if (e.topic) { cur.caption = `${pretty(cur.pair[0])} and ${pretty(cur.pair[1])}: ${e.topic}`; caption(cur.caption); }
    return;
  }
  if (!active()) return;
  if (k === 'wolves' && e.what === 'came') {
    const pack = m => { const w = (m.beasts || []).filter(q => q.kind === 'wolf'); return w.length ? [w.reduce((s, q) => s + q.x, 0) / w.length, w.reduce((s, q) => s + q.y, 0) / w.length] : null; };
    offer({rank: RANK.wolves, kind: 'wolves', pos: e.pos, z: 1.25, aim: pack, min: 9000, max: 70000, caption: text, done: m => !m.wolves || !(m.beasts || []).some(q => q.kind === 'wolf' && !q.full)});
  } else if (k === 'wolves' && e.what === 'turned' && place) offer({rank: RANK.wolves, kind: 'watch', ...place, z: 1.6, min: 7000, max: 12000, caption: text});
  else if (['bitten', 'raid', 'taken'].includes(k) && place) offer({rank: RANK.wolves, kind: k, ...place, z: 1.6, min: 6000, max: 10000, caption: text});
  else if (k === 'bell') offer({rank: RANK.gathering, kind: 'gathering', pos: e.pos, z: 1.5, min: 12000, max: 600000, caption: text, done: m => !m.meet});
  else if ((k === 'born' || k === 'died' || k === 'dream' || k === 'pair') && place) offer({rank: RANK.life, kind: k, ...place, z: 1.8, min: 8000, max: 13000, caption: text});
  else if ((k === 'wish' || k === 'granted' || k === 'unanswered' || (k === 'deed' && e.deed === 'gift')) && place && text) offer({rank: RANK.life, kind: k, ...place, z: 1.8, min: 8000, max: 13000, caption: text});
  else if (k === 'discovered' && e.pos) offer({rank: RANK.guest, kind: 'found', pos: e.pos, z: 1.7, min: 9000, max: 14000, caption: text});       // a place nobody knew of
  else if (k === 'relic' && e.pos) offer({rank: RANK.guest, kind: 'found', pos: e.pos, z: 1.8, min: 8000, max: 12000, caption: text});            // (8.4) what was found in the ruins, or the cave
  else if (k === 'sky' && e.sky === 'storm') offer({rank: RANK.scenery, kind: 'storm', pos: water(), z: 0.95, min: 9000, max: 13000, caption: text || 'A storm comes in over the water.'});
  else if (k === 'ambition' && e.what === 'fulfilled' && e.building) { const b = A.cur.buildings.find(x => x.id === e.building);       // somebody's work stands: the newest landmark
    if (b) offer({rank: RANK.life, kind: 'work', pos: [b.x, b.y], z: 1.7, min: 8000, max: 12000, caption: text}); }
  else if (k === 'tale' && text) {        // (something happens every day) an incident: looked at, the bear and the race followed
    const bear = m => { const q = (m.beasts || []).find(x => x.kind === 'bear'); return q ? [q.x, q.y] : null; };
    const key = `${e.kind}:${e.what}`;
    if (key === 'bear:came') offer({rank: RANK.life, kind: 'bear', pos: e.pos, aim: bear, z: 1.4, min: 9000, max: 30000, caption: text, done: m => !bear(m)});
    else if (key === 'race:started' && (e.runners || []).length && A.cur.by[e.runners[0]]) offer({rank: RANK.life, kind: 'race', bot: e.runners[0], z: 1.3, min: 12000, max: 45000, caption: text,
      done: m => !((m.tales && m.tales.now) || []).some(i => i.kind === 'race' && i.stage === 'running')});
    else if (['star:fell', 'lost:missing', 'lost:found', 'bard:sang', 'race:won', 'theft:caught', 'map:hoard', 'star:found'].includes(key) && place)
      offer({rank: key === 'star:fell' ? RANK.gathering : RANK.life, kind: e.kind, ...place, z: key === 'star:fell' ? 1.0 : 1.6, min: 8000, max: 13000, caption: text});
    else if (place) offer({rank: RANK.guest, kind: e.kind, ...place, z: 1.5, min: 7000, max: 11000, caption: text});
  }
  else if (k === 'calamity' && e.kind === 'fire' && e.pos) offer({rank: RANK.wolves, kind: 'fire', pos: e.pos, z: 1.45, min: 10000, max: 90000, caption: text,        // a house on fire: until it is out, or gone
    done: m => !(m.buildings || []).some(b => b.id === e.building && b.fire)});
  else if ((k === 'doused' || k === 'burnt') && e.pos) offer({rank: RANK.wolves, kind: k, pos: e.pos, z: 1.6, min: 6000, max: 9000, caption: text});
  else if ((k === 'ill' || k === 'recovered' || k === 'of_age' || k === 'promised') && place && text) offer({rank: RANK.life, kind: k, ...place, z: 1.8, min: 7000, max: 11000, caption: text});
  else if (k === 'sighted' && place) offer({rank: RANK.wolves, kind: 'sighted', ...place, z: 1.5, min: 7000, max: 11000, caption: text});
  else if (k === 'guest' && e.what === 'came') offer({rank: RANK.guest, kind: 'guest', bot: e.bot, z: 1.5, min: 9000, max: 45000, caption: text,
    done: m => { const g = (m.guests || []).find(x => x.id === e.bot); return !g || g.here; }});
  else if ((k === 'trade' || k === 'joined' || k === 'turned') && place) offer({rank: RANK.guest, kind: k, ...place, z: 1.6, min: 7000, max: 11000, caption: text});
  else if (((k === 'bond' && (e.quarrel || e.words || e.made_up || e.aired)) || (k === 'note' && e.sore)) && place && text) offer({rank: RANK.rift, kind: 'rift', ...place, z: 1.8, min: 6000, max: 10000, caption: text});
  else if (k === 'greet' && A.cur.by[e.a] && A.cur.by[e.b])
    offer({rank: RANK.talk, kind: 'talk', bot: e.a, pair: [e.a, e.b], z: 1.9, min: 8000, max: 80000, caption: `${pretty(e.a)} has come over to ${pretty(e.b)}.`, done: m => !talking(m, e.a) && !talking(m, e.b)});
  else if (text && place && ['site', 'built', 'raised', 'raising', 'wall', 'herded', 'lambs', 'catch', 'age', 'made', 'gave', 'paved', 'named', 'moved', 'heir'].includes(k))
    offer({rank: RANK.made, kind: k, ...place, z: 1.5, min: 6000, max: 9000, caption: text});
}

function tick() {
  const f = A.cur;
  if (state.touring) { if (now() - state.touring.at > STOP) next(); return; }        // a tour: nothing else, until it is over
  if (!f || !active()) { if (!state.on && state.shot) { state.shot = null; state.queue.length = 0; } return; }
  if (!state.shot || state.shot.rank < RANK.scenery) { const sc = scenery(f); if (sc) offer(sc); }
  const t = now(), s = state.shot;
  if (s) {
    const age = t - s.at;
    if (s.aim) { const p = s.aim(f); if (p) world.flyTo(p[0], p[1], s.z); }
    else if (s.bot && !f.by[s.bot]) s.max = 0;                                 // whoever it followed is gone
    if (typeof s.caption === 'function') caption(say(s));
    const min = s.kind === 'talk' && !s.spoke ? 4500 : s.min;                   // (two who stand together and say nothing are not looked at for long)
    if (age <= s.max && !(age > min && (!s.done || s.done(f) || (s.kind === 'talk' && !s.spoke)))) return;
    state.shot = null;
  }
  state.queue = state.queue.filter(q => t - q.born < FRESH || (q.done && !q.done(f)));
  if (state.queue.length) { state.queue.sort((a, b) => b.rank - a.rank || a.born - b.born); return cut(state.queue.shift()); }
  cut(wander(f));
}

/* ---- the line under the picture ---- */
function caption(text) {
  state.caption = text || '';
  const box = $('caption');
  if (!box || !state.on) return;
  box.querySelector('p').textContent = state.caption;
}
function watchBox() {             // the line under the picture while the town is watched, with the button that ends it
  const box = $('caption'), give = el('button', 'btn small', icon('close', 14), el('span', 'label', 'Take the camera back'));
  give.type = 'button'; give.onclick = stop;
  box.replaceChildren(el('span', 'token', icon('eye', 18)), el('p', '', state.caption), give); box.hidden = false;
  $('hud').classList.add('watching');
}
export function start() {
  if (state.on || !A.live) return;
  state.on = true; state.shot = null; state.queue.length = 0;
  before = {pace: A.S.pace, auto: A.S.auto, z: world.cam.z};
  closeCard('left'); closeCard('right');
  watchBox();
  if (!A.S.auto && !onlooker()) post('/api/pace', {auto: true, hold: false}).catch(() => {});      // the town chooses its own speed while it is watched this way
  bus.emit('watching', true);
  tick();
}
export function stop() {
  if (!state.on) return;
  state.on = false; state.shot = null; state.queue.length = 0;
  $('hud').classList.remove('watching'); $('caption').hidden = true;
  if (before && !before.auto && !onlooker()) post('/api/pace', {pace: before.pace || 2}).catch(() => {});      // the speed it had before
  A.selected = null; world.cam.zto = null;
  touched = now();
  bus.emit('watching', false); bus.emit('frame');
}
export const toggle = () => (state.on ? stop() : start());

/* A tour of places (8.3): [{where: {bot} | {building} | {pos}, caption}], a few seconds each, in order. */
export function tour(stops) {
  stops = (stops || []).filter(s => s && s.where);
  if (!stops.length || !A.live) return;
  state.touring = {stops, i: -1, at: 0}; state.toured = [];
  closeCard('left'); closeCard('right');
  const box = $('caption'), more = el('button', 'btn small', icon('next', 14), el('span', 'label', 'Next')), end = el('button', 'btn small', icon('close', 14), el('span', 'label', 'Stop'));
  more.type = end.type = 'button'; more.onclick = next; end.onclick = endTour;
  box.replaceChildren(el('span', 'token', icon('eye', 18)), el('p', '', ''), more, end); box.hidden = false;
  $('hud').classList.add('watching');
  next();
}
function next() {
  const T = state.touring;
  if (!T) return;
  T.i++; T.at = now();
  if (T.i >= T.stops.length) return endTour();
  const s = T.stops[T.i];
  world.lookAt(s.where, s.z || 1.5);
  state.toured.push(s.caption);
  const p = $('caption').querySelector('p'); if (p) p.textContent = `${T.i + 1} of ${T.stops.length}: ${s.caption}`;
}
export function endTour() {
  if (!state.touring) return;
  state.touring = null;
  if (state.on) { state.shot = null; return watchBox(); }        // (watch mode was on: it goes on)
  $('hud').classList.remove('watching'); $('caption').hidden = true;
  bus.emit('frame');
}

export function initWatch() {
  setInterval(tick, 250);
  bus.on('touched', () => { touched = now(); if (state.touring) endTour(); else if (state.on) stop(); });
  bus.on('looked', () => { touched = now(); });
  bus.on('pick', () => { touched = now(); });
  bus.on('live', () => { state.shot = null; });
  addEventListener('keydown', e => { if (e.key === 'Escape' && state.on) stop(); });
}
