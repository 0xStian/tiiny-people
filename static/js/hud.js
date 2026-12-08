/* What floats over the town: the town's badge, the roster of faces, the dock, notices, the time ribbon, and the card
   that says why the town stands still. It shows what main.js and the world tell it, and says what was pressed. */
import { A, $, el, bus, post, when, doing, cap, onlooker } from './util.js';
import { icon } from './icons.js';
import { MOOD_TONE, MOOD_WORD } from './creature.js';
import { face } from './faces.js';
import { zoomBy, home } from './world.js';
import { openSetup } from './setup.js';
import { soundOn, setSound, play } from './sound.js';
import { SPEEDS, speedKey, step as stepPast } from './past.js';

/* ---- the badge: the town's name, its time and its sky ---- */
export const SKY = {clear: ['sun', 'clear', 'A fair day.'], cloudy: ['cloud', 'cloudy', 'Clouds, and nothing falling from them.'], fog: ['fog', 'fog', 'Fog lies over the land.'],
  rain: ['rain', 'rain', 'Rain: berries and fields grow faster, and a bed of grass rests less.'], storm: ['storm', 'storm', 'A storm: nobody fishes, being out in it tires, and work on unfinished buildings is undone.'],
  snow: ['snow', 'snow', 'Snow is falling.']};
const MOON = ['no moon tonight', 'a young moon', 'a half moon, growing', 'a moon nearly full', 'a full moon', 'a moon just past full', 'a half moon, waning', 'an old moon'];
function dial(cv, minute, night, moon = 2) {
  const dpr = window.devicePixelRatio || 1, s = 46; cv.width = cv.height = s * dpr;
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const [dusk, dawn] = night, isNight = minute >= dusk || minute < dawn;
  const f = isNight ? ((minute - dusk + 1440) % 1440) / (1440 - dusk + dawn) : (minute - dawn) / (dusk - dawn);     // how far through the night, or the day
  const edge = Math.min(f, 1 - f) * 6, sky = isNight ? '#1b2a4a' : edge < 0.6 ? '#f0a65a' : '#7ec4ee';
  g.fillStyle = sky; g.fillRect(0, 0, s, s);
  const a = Math.PI * (1 - f), x = s / 2 + Math.cos(a) * 15, y = 30 - Math.sin(a) * 17;
  if (isNight) {
    g.fillStyle = 'rgba(255,255,255,.8)'; for (const [sx, sy] of [[9, 12], [33, 9], [22, 20], [38, 22], [14, 26]]) g.fillRect(sx, sy, 1.5, 1.5);
    // the moon as it stands tonight: its lit part to the right while it grows, to the left while it wanes; a faint ring when there is none
    const lit = [0, 0.25, 0.5, 0.75, 1, 0.75, 0.5, 0.25][moon] ?? 0.5, grows = moon <= 4;
    g.save(); g.beginPath(); g.arc(x, y, 6, 0, 7); g.clip();
    g.fillStyle = '#f4efd8'; g.fillRect(x - 7, y - 7, 14, 14);
    g.fillStyle = sky; g.beginPath(); g.arc(x + (grows ? -1 : 1) * 12.4 * lit, y, 6.4, 0, 7); g.fill();
    g.restore();
    if (lit < 0.2) { g.strokeStyle = 'rgba(244,239,216,.45)'; g.lineWidth = 1; g.beginPath(); g.arc(x, y, 5.5, 0, 7); g.stroke(); }
  } else { g.fillStyle = '#ffd24a'; g.beginPath(); g.arc(x, y, 6.5, 0, 7); g.fill(); g.strokeStyle = 'rgba(255,210,74,.5)'; g.lineWidth = 3; g.stroke(); }
  g.fillStyle = isNight ? '#2e5a3a' : '#69ad5c'; g.beginPath(); g.ellipse(s / 2, s + 8, s * 0.8, 20, 0, 0, 7); g.fill();
}
let badgeSig = '', dialSig = '';
function badge(frame) {
  const c = frame.clock, built = frame.buildings.filter(b => b.done && b.kind !== 'field').length;
  const sky = frame.sky && !frame.sky.none ? frame.sky : null;
  const passing = A.live && A.S && A.S.passing;
  const sig = [c.day, c.minute, frame.bots.length, built, A.live, A.W.name, sky && sky.sky, sky && sky.cold, frame.age_name, passing, c.moon].join();
  if (sig === badgeSig) return;
  badgeSig = sig;
  const box = $('badge'); box.classList.toggle('past', !A.live);
  if (!box.firstChild) box.append(el('canvas'), el('div', '', el('h1'), el('div', 'sub')), el('div', 'counts'));
  const tenth = [c.day, Math.floor(c.minute / 10), c.moon].join();      // (the little sky is drawn anew every ten world minutes; the time beside it every minute)
  if (tenth !== dialSig) { dialSig = tenth; dial(box.querySelector('canvas'), c.minute, A.W.night, c.moon == null ? 2 : c.moon); }
  box.querySelector('canvas').title = c.night && c.moon != null ? cap(MOON[c.moon]) : '';
  const look = onlooker() ? el('span', 'tag look', 'watching') : '';
  if (look) look.title = 'You are watching this town from another device: you see everything. What changes it is done on the computer that runs it.';
  box.querySelector('h1').replaceChildren(A.W.name, A.live ? '' : el('span', 'tag', 'the past'), look);
  const sub = box.querySelector('.sub');
  const stage = frame.age_name ? el('button', 'stage', frame.age_name) : null;          // the stage it has reached: a press opens what it has reached, as a tree
  if (stage) { stage.type = 'button'; stage.title = 'What the town has reached, and what comes next'; stage.onclick = () => bus.emit('progress'); }
  sub.replaceChildren(...(stage ? [stage, ' · '] : []), `Day ${c.day + 1} · ${c.season} · ${String(c.hour).padStart(2, '0')}:${String(c.minute % 60).padStart(2, '0')}`);
  if (sky) { const w = el('span', 'sky', icon(SKY[sky.sky][0], 15), SKY[sky.sky][1] + (sky.cold ? ', bitterly cold' : '')); w.title = SKY[sky.sky][2] + (sky.cold ? ' Whoever has no roof over its head loses strength.' : ''); sub.append(el('span', 'skyw', ' · ', w)); }
  if (passing) { const q = el('span', 'sky night', icon('moon', 15), 'the night passes'); q.title = 'The whole town is asleep and nothing stirs: the night passes quickly (Settings).'; sub.append(el('span', 'skyw', ' · ', q)); }
  const n = el('span', 'chip', icon('people', 16), String(frame.bots.length)), h = el('span', 'chip', icon('home', 16), String(built));
  n.title = `${frame.bots.length} inhabitants`; h.title = `${built} buildings`;
  box.querySelector('.counts').replaceChildren(n, h);
  fitDock();
}

/* The badge and the row of buttons share the top of the page. Where a window is too narrow for both (a laptop, half a
   screen, a long name), the buttons move closer together; where that is not enough they keep their pictures and
   drop their words (each says what it is when pointed at); and at last the badge drops the weather and the counts,
   which the cards have too. */
function fitDock() {
  const box = $('dock'), b = $('badge');
  if (!box.firstChild || !b.firstChild) return;
  b.classList.remove('brief'); box.classList.remove('snug', 'tight');
  if (innerWidth <= 760) return;                 // (a phone: there the buttons have a row of their own)
  const right = b.getBoundingClientRect().right, fits = () => right + 24 + box.offsetWidth <= innerWidth;
  if (fits()) return;
  box.classList.add('snug');
  if (fits()) return;
  box.classList.replace('snug', 'tight');
  if (!fits()) b.classList.add('brief');
}

/* ---- the roster: everyone's face ---- */
const seats = new Map();
function roster(frame) {
  const box = $('roster'), here = new Set(frame.bots.map(b => b.id));
  for (const [id, seat] of seats) if (!here.has(id)) { seat.el.remove(); seats.delete(id); }
  for (const b of frame.bots) {
    const [what, ic] = doing(b), sig = [b.mood, b.task, b.arg, b.moving, b.stage].join();
    let seat = seats.get(b.id);
    if (!seat) {
      const f = face(b), does = el('span', 'does');
      f.append(does); f.onclick = () => bus.emit('pick', {bot: b.id, show: true});
      seat = {el: f, does, sig: ''}; seats.set(b.id, seat); box.append(f);
    }
    if (seat.sig !== sig) {
      seat.sig = sig; seat.el.className = `face ${MOOD_TONE[b.mood] || ''}`; seat.el.redraw(b);
      seat.does.replaceChildren(icon(ic, 14));
      seat.el.title = `${b.name}: ${what} (${MOOD_WORD[b.mood] || b.mood})`; seat.el.setAttribute('aria-label', seat.el.title);
    }
    seat.el.classList.toggle('picked', b.id === A.selected);
  }
}

/* ---- the dock ---- */
const DOCK = [['story', 'Story', 'story'], ['people', 'People', 'people'], ['town', 'Town', 'town'], ['tiiny', 'Tiiny', 'tiiny'], ['settings', 'Settings', 'gear']];
function dock(worlds) {
  const box = $('dock');
  const w = el('button', 'btn', icon('eye', 20), el('span', 'label', 'Watch')); w.type = 'button'; w.id = 'watch';
  w.title = 'Watch: the camera finds what is worth seeing, and a line says what it is'; w.onclick = () => bus.emit('watch');
  const f = el('button', 'btn', icon('film', 20), el('span', 'label', 'Film')); f.type = 'button'; f.id = 'film';
  f.title = 'The town so far, as a film: its whole past in a minute or two, to watch, or to save as a video or a GIF'; f.onclick = () => bus.emit('film');
  box.append(w, f);
  for (const [key, label, ic] of worlds && !onlooker() ? [...DOCK, ['worlds', 'Worlds', 'worlds']] : DOCK) {      // (worlds are opened and closed on the computer that runs them)
    const b = el('button', 'btn', icon(ic, 20), el('span', 'label', label)); b.type = 'button'; b.dataset.card = key; b.title = label;
    if (key === 'tiiny') b.append(el('span', 'pulse'));
    if (key === 'town') b.append(el('span', 'wishmark', icon('star', 11)));          // shown while someone's wish waits for an answer
    b.onclick = () => bus.emit('card', key);
    box.append(b);
  }
  const s = el('button', 'btn', icon('mute', 20)); s.type = 'button'; s.id = 'sound'; s.title = 'Sound: off'; s.setAttribute('aria-label', 'Sound'); s.setAttribute('aria-pressed', 'false');
  s.onclick = () => { setSound(!soundOn()); s.replaceChildren(icon(soundOn() ? 'sound' : 'mute', 20)); s.title = `Sound: ${soundOn() ? 'on' : 'off'}`; s.classList.toggle('on', soundOn()); s.setAttribute('aria-pressed', soundOn()); bus.emit('prefs'); };
  box.append(s);
}
export function dockState(openKey) {
  for (const b of $('dock').children) if (b.dataset.card) b.classList.toggle('on', b.dataset.card === openKey);
  $('hud').classList.toggle('has-right', !!openKey);
}

/* ---- notices: what just happened, each with a way to go and look ---- */
export const said = {n: 0, text: ''};          // the latest notice (whoever watches is told the same words under the picture)
export function notice({kind = 'info', ic = 'info', text, acts = [], ms = 9000}) {
  said.n++; said.text = text;
  play({built: 'jingle', born: 'chime', died: 'low'}[kind] || 'pop');
  const box = $('notices'), n = el('div', 'panel notice'), body = el('div', '', el('p', '', text));
  n.append(el('span', `token k-${kind}`, icon(ic, 18)), body);
  if (acts.length) { const row = el('div', 'acts'); for (const [label, fn] of acts) { const b = el('button', 'link', label); b.type = 'button'; b.onclick = () => { fn(); leave(); }; row.append(b); } body.append(row); }
  const leave = () => { n.classList.add('leaving'); setTimeout(() => n.remove(), 320); };
  box.prepend(n);
  while (box.children.length > 3) box.lastChild.remove();
  setTimeout(leave, ms);
}

/* ---- why the town stands still ---- */
const WAIT = {locked: 'The Tiiny is locked', unset: 'No Tiiny chosen yet', login: 'This computer isn’t logged in to the Tiiny', off: "The Tiiny isn't answering", busy: 'The Tiiny is busy with something else', loading: "Loading the town's minds", model: 'A model is missing',
  held: 'The town has let go of the Tiiny', pause: 'Paused', error: 'Something went wrong', painting: 'The town is being painted'};
let waitSig = '';
function waiting() {
  const S = A.S, show = S.paused && A.live, sig = show ? S.kind + '|' + S.why : '';
  if (sig === waitSig) return;
  waitSig = sig;
  const box = $('wait'); box.hidden = !show; $('hud').classList.toggle('waits', show);
  if (!show) return box.replaceChildren();
  const acts = el('div', 'acts'), mine = !onlooker();      // (a watching device reads why the town stands still; setting it going is not its part)
  if (mine && S.kind === 'held') { const b = el('button', 'btn go small', icon('play', 14), 'Resume'); b.onclick = () => post('/api/resume'); acts.append(b); }
  if (mine && S.kind === 'pause') { const b = el('button', 'btn go small', icon('play', 14), 'Go on'); b.onclick = () => post('/api/pace', {hold: false}); acts.append(b); }
  if (mine && S.kind === 'locked') { const b = el('button', 'btn go small', icon('unlock', 14), 'Unlock it'); b.title = 'With the key this computer already has'; b.onclick = async () => { b.disabled = true; const r = await post('/api/setup/unlock'); if (r.error) notice({kind: 'abandoned', ic: 'info', text: r.error}); }; acts.append(b); }
  if (mine && ['locked', 'login', 'unset', 'off', 'model'].includes(S.kind) && A.app && A.app.worlds) { const b = el('button', 'btn small', icon('tiiny', 14), S.kind === 'login' ? 'Log in' : S.kind === 'model' ? 'See what is missing' : 'Open Tiiny'); b.onclick = () => openSetup(); acts.append(b); }
  box.replaceChildren(el('span', 'token', icon(S.kind === 'pause' ? 'pause' : S.kind === 'locked' ? 'lock' : S.kind === 'painting' ? 'picture' : 'wait', 20)),
    el('div', '', el('h3', '', WAIT[S.kind] || 'The town stands still'), el('p', 'muted', S.why), acts.children.length ? acts : null));
}

/* ---- the time ribbon ---- */
let pins = [], trackSig = '', dragging = false, tipEl = null;
const PIN = {painted: '#5f8fbf', year_named: '#8a7a5a', calamity: '#c75a2c', burnt: '#8a2f22', founders: '#5a5048', wed: '#e07aa0', born: '#3f9a57', died: '#6f665b', built: '#9a6a3f', site: '#f2b53a', custom: '#8a5fc0', abandoned: '#988b78', age: '#e0506e', wall: '#7f8a94', dream: '#e8b83a', feast: '#e07a3a', wolves: '#3f4650', joined: '#2f8f8a', titled: '#c9962a', deed: '#5aa0d8', elected: '#b07ad8', work: '#e0506e', tale: '#d08a2a'};
export function setPins(list) { pins = list; trackSig = ''; }
export function addPin(t, kind) { pins.push([t, kind]); trackSig = ''; bus.emit('pinned', kind); }      // (a headline: the tab counts those nobody saw)
function track() {
  const W = A.W, box = $('track'), cv = box.querySelector('canvas'), w = box.clientWidth, h = box.clientHeight;
  const sig = [w, h, W.first, Math.floor(W.last / 30), pins.length].join();
  if (sig !== trackSig && w) {
    trackSig = sig;
    const dpr = window.devicePixelRatio || 1; cv.width = w * dpr; cv.height = h * dpr;
    const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const span = Math.max(1, W.last - W.first), X = t => (t - W.first) / span * w, [dusk, dawn] = W.night, dark = matchMedia('(prefers-color-scheme: dark)').matches;
    g.fillStyle = dark ? '#5d5548' : '#f3e2b4'; g.fillRect(0, 0, w, h);
    for (let d = Math.floor(W.first / W.day); d * W.day <= W.last; d++) {           // the nights, and a line and a number for each day
      g.fillStyle = dark ? '#2d3550' : '#b9c3dd';
      for (const [a, b] of [[d * W.day, d * W.day + dawn], [d * W.day + dusk, (d + 1) * W.day]]) { const x0 = Math.max(0, X(a)), x1 = Math.min(w, X(b)); if (x1 > x0) g.fillRect(x0, 0, x1 - x0, h); }
      const x = X(d * W.day);
      if (x > 2) { g.fillStyle = 'rgba(40,30,20,.45)'; g.fillRect(x, 0, 1.5, h); }
      if (X((d + 1) * W.day) - X(d * W.day) > 44) { g.fillStyle = dark ? 'rgba(244,235,217,.75)' : 'rgba(47,38,28,.7)'; g.font = '700 10px system-ui'; g.fillText(`day ${d + 1}`, Math.max(4, x + 5), 12); }
    }
    for (const [t, kind] of pins) { const x = X(t); g.fillStyle = PIN[kind] || '#888'; g.beginPath(); g.arc(x, h - 8, 3.6, 0, 7); g.fill(); g.strokeStyle = 'rgba(30,20,10,.7)'; g.lineWidth = 1; g.stroke(); }
  }
  const t = A.cur ? A.cur.t : W.last;
  box.querySelector('.hand').style.left = `${Math.max(0, Math.min(100, (t - W.first) / Math.max(1, W.last - W.first) * 100))}%`;
}
function ribbon() {
  const box = $('ribbon');
  const live = el('button', 'btn on', el('span', 'livedot'), el('span', 'label', 'Live')); live.id = 'live'; live.type = 'button'; live.title = 'The town as it is now';
  live.onclick = () => bus.emit('live');
  const speed = el('div', 'seg'); speed.id = 'speed';
  const pace = [['pause', 'pause', 'Pause the town', null], ['1×', 'play', 'One world minute in two seconds', 2], ['2×', 'fast', 'Twice as fast', 1], ['4×', 'faster', 'Four times as fast', 0.5],
    ['Auto', 'auto', 'The town’s own speed: unhurried while there is something to hear (an assembly, a feast, a burial, wolves); in between four times as fast, or as fast as the Tiiny can choose for all of them', 'auto']];
  for (const [label, ic, title, secs] of pace) {
    const b = el('button', 'btn', icon(ic, 15), secs ? el('span', 'label', label) : null); b.type = 'button'; b.title = title; b.dataset.pace = secs || 'hold';
    b.onclick = () => post('/api/pace', secs === 'auto' ? {auto: true, hold: false} : secs ? {pace: secs, hold: false} : {hold: !A.S.hold});
    if (onlooker()) { b.disabled = true; b.title += '. The speed is set on the computer that runs the town'; }      // (it still shows which one it is)
    speed.append(b);
  }
  const replay = el('div', 'seg'); replay.id = 'replay'; replay.hidden = true;
  const playB = el('button', 'btn', icon('play', 15), el('span', 'label', 'Play')); playB.id = 'play'; playB.type = 'button'; playB.title = 'Play the past from here (the space bar does the same)';
  playB.onclick = () => bus.emit('play');
  const sel = el('select', 'btn'); sel.id = 'step'; sel.title = 'How fast the past plays'; sel.setAttribute('aria-label', 'How fast the past plays');
  for (const [key, label, title] of SPEEDS) { const o = el('option', '', label); o.value = key; o.title = title; if (key === speedKey()) o.selected = true; sel.append(o); }
  sel.onchange = () => bus.emit('speed', sel.value);
  replay.append(playB, sel);
  const tr = el('div', 'track', el('canvas'), el('div', 'hand')); tr.id = 'track'; tr.setAttribute('role', 'slider'); tr.setAttribute('aria-label', 'Go back in time'); tr.tabIndex = 0;
  const at = e => { const r = tr.getBoundingClientRect(), f = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)); return [Math.round(A.W.first + f * (A.W.last - A.W.first)), r.left + f * r.width]; };
  const tip = (e, on) => {
    if (!on) { if (tipEl) tipEl.remove(); tipEl = null; return; }
    const [t, x] = at(e); if (!tipEl) { tipEl = el('div', 'panel tip'); box.append(tipEl); }
    tipEl.textContent = cap(when(t)); tipEl.style.left = `${x - box.getBoundingClientRect().left}px`;
  };
  tr.addEventListener('pointerdown', e => { tr.setPointerCapture(e.pointerId); dragging = true; bus.emit('seek', at(e)[0]); tip(e, true); });
  tr.addEventListener('pointermove', e => { if (dragging) bus.emit('seek', at(e)[0]); if (dragging || e.pointerType === 'mouse') tip(e, true); });
  tr.addEventListener('pointerup', () => { dragging = false; }); tr.addEventListener('pointercancel', () => { dragging = false; tip(null, false); });
  tr.addEventListener('pointerleave', () => { if (!dragging) tip(null, false); });
  tr.title = 'Drag to go back in time. Arrow keys: a world minute; with Shift an hour; Page Up and Page Down a day.';
  tr.addEventListener('keydown', e => { const by = {ArrowLeft: e.shiftKey ? -60 : -1, ArrowRight: e.shiftKey ? 60 : 1, PageUp: -A.W.day, PageDown: A.W.day}[e.key]; if (by && A.cur) { e.preventDefault(); if (A.live && by > 0) return; A.live ? bus.emit('seek', A.W.last + by) : stepPast(by); } });
  const zoom = el('div', 'seg zoom');
  for (const [ic, title, fn] of [['minus', 'Further away', () => zoomBy(1 / 1.3)], ['plus', 'Closer', () => zoomBy(1.3)], ['target', 'Back to the middle of the town', () => home()]]) {
    const b = el('button', 'btn round', icon(ic, 16)); b.type = 'button'; b.title = title; b.setAttribute('aria-label', title); b.onclick = fn; zoom.append(b);
  }
  box.append(live, speed, replay, tr, zoom);
}
export function playing(on) { const b = $('play'); b.replaceChildren(icon(on ? 'pause' : 'play', 15), el('span', 'label', on ? 'Stop' : 'Play')); b.classList.toggle('on', !!on); $('step').value = speedKey(); }
function ribbonState() {
  $('live').classList.toggle('on', A.live); $('live').querySelector('.label').textContent = A.live ? 'Live' : 'Back to now';
  $('speed').hidden = !A.live; $('replay').hidden = A.live;
  for (const b of $('speed').children) b.classList.toggle('on', b.dataset.pace === 'hold' ? !!A.S.hold : !A.S.hold && (b.dataset.pace === 'auto' ? !!A.S.auto : !A.S.auto && Number(b.dataset.pace) === A.S.pace));
  const auto = $('speed').querySelector('[data-pace="auto"] .label'), spt = A.W.seconds_per_tick || 0.5;
  const eased = A.S.auto && !A.S.passing && spt > 0.55 ? `Auto ${(2 / spt).toFixed(1)}×` : 'Auto';       // (a town that goes slower than four times the usual speed says how fast it goes: 1.0× while there is something to hear, and what the Tiiny keeps up with in between)
  if (auto && auto.textContent !== eased) auto.textContent = eased;
  $('speed').classList.toggle('passing', !!A.S.passing && A.live); $('speed').title = A.S.passing && A.live ? 'The whole town is asleep: the night passes quickly' : '';
  const p = $('dock').querySelector('.pulse');
  if (p) { p.className = 'pulse' + (A.S.minds !== 'tiiny' ? '' : A.S.paused ? ' stands' : ' thinks'); p.parentElement.title = A.S.minds !== 'tiiny' ? 'Tiiny (not used by this town)' : A.S.paused ? 'Tiiny: the town is waiting' : 'Tiiny: the town is thinking'; }
}

export function initHud({worlds = false} = {}) { dock(worlds); ribbon(); addEventListener('resize', fitDock); addEventListener('resize', () => { trackSig = ''; if (A.cur) track(); }); }
/* A wish waits for an answer: the Town button says so (its Sky tab is where it can be granted). */
let wishSig = null;
function wishes(frame) {
  const n = A.live && frame.watch ? frame.watch.wishes.length : 0;
  if (n === wishSig) return;
  wishSig = n;
  const b = $('dock').querySelector('[data-card="town"]');
  if (!b) return;
  b.classList.toggle('wished', n > 0);
  b.title = n ? `Town · ${n === 1 ? 'a wish waits' : n + ' wishes wait'} for an answer (the Sky tab)` : 'Town';
}
export function onFrame() { if (!A.cur) return; badge(A.cur); roster(A.cur); track(); ribbonState(); waiting(); wishes(A.cur); }
export function onStatus() { if (A.W) { track(); ribbonState(); waiting(); } }
