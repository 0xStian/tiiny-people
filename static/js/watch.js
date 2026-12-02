/* Watch mode: the town as a show. A director chooses what the camera looks at, stays until the scene is over, and
   says in one line under the picture what it is. It only looks: nothing here changes the town.

   A shot is {rank, kind, min, max (milliseconds), caption (text, or a function of the moment), and where to look:
   `bot` (followed), `pos` (flown to) or `aim` (a function of the moment that gives the place), `z` (how close),
   `done` (a function of the moment: is the scene over?)}. What ranks higher cuts in; what ranks the same waits its
   turn; a talk is never left in its middle for something smaller.

   The same director serves "Follow the action" (Settings): the camera alone, with the page as it is, whenever nobody
   has steered for a while. */
import { A, $, el, bus, post, doing, pretty, onlooker } from './util.js';
import { icon } from './icons.js';
import * as world from './world.js';
import { closeCard } from './cards/base.js';
import { prefs } from './cards/settings.js';

const RANK = {wolves: 9, gathering: 8, life: 7, guest: 6, rift: 5, talk: 4, made: 3, wander: 1};
const FRESH = 25000;            // a moment that has waited longer for its turn is no news any more
const HANDS_OFF = 20000;        // "Follow the action": so long after the last touch the camera is the director's again
export const state = {on: false, shot: null, queue: [], shown: [], caption: ''};     // (for whoever checks what it does)
let touched = 0, before = null, seenAt = {};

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
  else if (k === 'discovered' && e.pos) offer({rank: RANK.guest, kind: 'found', pos: e.pos, z: 1.7, min: 9000, max: 14000, caption: text});       // a place nobody knew of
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
  if (!f || !active()) { if (!state.on && state.shot) { state.shot = null; state.queue.length = 0; } return; }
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
export function start() {
  if (state.on || !A.live) return;
  state.on = true; state.shot = null; state.queue.length = 0;
  before = {pace: A.S.pace, auto: A.S.auto, z: world.cam.z};
  closeCard('left'); closeCard('right');
  $('hud').classList.add('watching');
  const box = $('caption'), give = el('button', 'btn small', icon('close', 14), el('span', 'label', 'Take the camera back'));
  give.type = 'button'; give.onclick = stop;
  box.replaceChildren(el('span', 'token', icon('eye', 18)), el('p', '', ''), give); box.hidden = false;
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

export function initWatch() {
  setInterval(tick, 250);
  bus.on('touched', () => { touched = now(); if (state.on) stop(); });
  bus.on('looked', () => { touched = now(); });
  bus.on('pick', () => { touched = now(); });
  bus.on('live', () => { state.shot = null; });
  addEventListener('keydown', e => { if (e.key === 'Escape' && state.on) stop(); });
}
