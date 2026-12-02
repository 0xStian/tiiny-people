/* Sounds, all made here in the browser (no files): a pop for a notice, a little tune when a building is finished,
   a chime for a birth, a low note for a death; the weather (rain, wind, thunder), birds on a fair morning, crickets on
   a summer night; and the inhabitants' voices, which the Tiiny makes. Silent until the speaker button is pressed. */
import { prefs, savePrefs } from './cards/settings.js';
import { A, el, post } from './util.js';
import { icon } from './icons.js';

let ctx = null, pinger = null;
const spoken = {};
export const soundOn = () => !!prefs.sound;
export function setSound(on) {
  prefs.sound = !!on; savePrefs();
  if (on && !ctx) { const C = window.AudioContext || window.webkitAudioContext; if (C) ctx = new C(); }     // a browser lets sound start only from a press
  if (on) play('pop'); else hush();
  // the town makes voices only while someone listens: the page says so now, and again every few seconds
  clearInterval(pinger);
  const tell = () => post('/api/listening', {on: !!prefs.sound}).catch(() => {});
  tell();
  if (on) pinger = setInterval(tell, 15000);
}

/* A line that has a voice is spoken once, when it first shows. `b` is a bot of a living frame; `near`: how close to
   the middle of the picture its speaker stands (0 to 1).
   One voice at a time: a line that comes while another still sounds waits its turn. First comes the answer to the
   line that has just sounded (the same talk), then whoever is followed, then whoever stands nearest; a line that has
   waited four seconds is not said any more (its words stand over its speaker's head all the same). The town itself
   lets only one talk be spoken at a time (society.py): this is for what still falls together. */
const waiting = [];
let sounding = null, lastSaid = null;
export const voices = {played: 0, dropped: 0, most: 0, log: []};       // what was heard (for whoever checks that nobody talks over anybody)
export function voice(b, kind = 'own', near = 1) {
  if (!prefs.sound || !b.voice || spoken[b.id] === b.voice) return;
  spoken[b.id] = b.voice;
  waiting.push({key: b.voice, url: '/api/voice?key=' + encodeURIComponent(b.voice), bot: b.id, to: b.said_to || '', at: performance.now(), near, mine: !!A.selected && (b.id === A.selected || b.said_to === A.selected)});
  speak();
}
/* The same for a line of the past that is played back as it happened. The sound of old lines is not kept: the Tiiny
   speaks it now, in its speaker's voice (in a town with voices, while the Tiiny is free for it; otherwise it stays
   silent, and its words stand over its speaker's head all the same). */
export function voiceAgain(b, near = 1) {
  const key = `${b.id}@${b.said_t}`;
  if (!prefs.sound || !A.S.voices || !b.said || spoken[b.id] === key) return;
  spoken[b.id] = key;
  waiting.push({key, url: `/api/voice?bot=${encodeURIComponent(b.id)}&t=${b.said_t}`, bot: b.id, to: b.said_to || '', at: performance.now(), near, mine: !!A.selected && (b.id === A.selected || b.said_to === A.selected), again: true});
  speak();
}
function speak() {
  if (sounding) return;
  const now = performance.now();
  for (let i = waiting.length - 1; i >= 0; i--) if (now - waiting[i].at > 4000) { waiting.splice(i, 1); voices.dropped++; }
  if (!waiting.length) return;
  const rank = w => (lastSaid && now - lastSaid.end < 6000 && (w.bot === lastSaid.to || w.to === lastSaid.bot || (w.to === 'all' && lastSaid.to === 'all')) ? 0 : w.mine ? 1 : 2);
  waiting.sort((a, b) => rank(a) - rank(b) || b.near - a.near || a.at - b.at);
  const w = sounding = waiting.shift(), a = new Audio(w.url);       // it comes in its speaker's own voice
  a.volume = Math.max(0.3, Math.min(1, 0.4 + 0.6 * w.near));             // from further off, more quietly
  const entry = {key: w.key, bot: w.bot, start: now, end: 0};
  voices.log.push(entry); if (voices.log.length > 200) voices.log.shift();
  voices.played++; if (w.again) voices.again = (voices.again || 0) + 1; voices.most = Math.max(voices.most, voices.log.filter(e => !e.end).length);
  const over = () => { if (sounding !== w) return; entry.end = performance.now(); sounding = null; lastSaid = {bot: w.bot, to: w.to, end: entry.end}; speak(); };
  a.onended = over; a.onerror = over;
  a.play().catch(over);
  setTimeout(over, 25000);           // (whatever happens to it, the next one gets its turn)
}

/* A small button beside a line of the past: the Tiiny speaks that line now, in its speaker's voice. Only in a town
   with voices. Pressing it is what lets a browser play it, whatever the speaker button says. The story is drawn anew
   while a line is made and played, so which lines are busy is kept here, not on the button. */
const hearing = new Map();          // "bot@tick" -> 'busy' | 'failed'
function showHear(b) {
  const st = hearing.get(b.dataset.line);
  b.disabled = st === 'busy'; b.classList.toggle('busy', st === 'busy'); b.classList.toggle('failed', st === 'failed');
  b.title = st === 'busy' ? 'The Tiiny is speaking it…' : st === 'failed' ? 'The Tiiny has no voice for this just now. Press to try again.' : 'Hear this line';
}
export function hear(bot, t) {
  if (!A.S.voices) return null;
  const key = `${bot}@${t}`, b = el('button', 'hear', icon('sound', 14)); b.type = 'button'; b.dataset.line = key; b.setAttribute('aria-label', 'Hear this line');
  showHear(b);
  b.onclick = e => {
    e.stopPropagation();
    if (hearing.get(key) === 'busy') return;
    const a = new Audio(`/api/voice?bot=${encodeURIComponent(bot)}&t=${t}`);
    const done = failed => { if (failed) hearing.set(key, 'failed'); else hearing.delete(key); for (const o of document.querySelectorAll('.hear')) if (o.dataset.line === key) showHear(o); };
    hearing.set(key, 'busy'); showHear(b);
    a.onended = () => done(false); a.onerror = () => done(true);
    a.play().catch(() => done(true));
  };
  return b;
}

function note(freq, at, len, kind = 'sine', loud = 0.12) {
  const t = ctx.currentTime + at, o = ctx.createOscillator(), g = ctx.createGain();
  o.type = kind; o.frequency.setValueAtTime(freq, t);
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(loud, t + 0.015); g.gain.exponentialRampToValueAtTime(0.0001, t + len);
  o.connect(g); g.connect(ctx.destination); o.start(t); o.stop(t + len + 0.02);
}
const TUNES = {
  pop: () => { note(520, 0, 0.09, 'triangle'); note(780, 0.05, 0.1, 'triangle', 0.08); },
  jingle: () => [523, 659, 784, 1047].forEach((f, i) => note(f, i * 0.09, 0.22, 'triangle')),
  chime: () => [880, 1109, 1319].forEach((f, i) => note(f, i * 0.14, 0.6, 'sine', 0.09)),
  low: () => { note(196, 0, 0.9, 'sine', 0.1); note(147, 0.25, 1.1, 'sine', 0.08); },
};
export function play(name) {
  if (!prefs.sound || !ctx || !TUNES[name]) return;
  if (ctx.state === 'suspended') ctx.resume();
  TUNES[name]();
}

/* ---- the air: rain, wind, thunder; birds on a fair morning, crickets on a summer night ---- */
let air = null, nextBird = 0, nextCricket = 0;
function airs() {
  const n = ctx.sampleRate * 2, buf = ctx.createBuffer(1, n, ctx.sampleRate), d = buf.getChannelData(0);
  for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
  const run = (type, freq, q) => {            // noise through a filter, going round for ever; how loud is set from outside
    const src = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    src.buffer = buf; src.loop = true; f.type = type; f.frequency.value = freq; f.Q.value = q; g.gain.value = 0;
    src.connect(f); f.connect(g); g.connect(ctx.destination); src.start();
    return {f, g};
  };
  return {buf, rain: run('highpass', 2200, 0.2), patter: run('bandpass', 900, 0.5), wind: run('bandpass', 380, 0.7)};
}
function hush() { if (air && ctx) for (const k of ['rain', 'patter', 'wind']) air[k].g.gain.setTargetAtTime(0, ctx.currentTime, 0.2); if (crowd && ctx) crowd.g.gain.setTargetAtTime(0, ctx.currentTime, 0.2); }
/* What the air sounds like right now. a: {rain, snow, wind (each 0 to 1), sky, night, season, hour}. Called about once a second. */
export function ambience(a) {
  if (!prefs.sound || !ctx) return;
  if (ctx.state === 'suspended') ctx.resume();
  if (!air) air = airs();
  const now = ctx.currentTime, ms = performance.now();
  air.rain.g.gain.setTargetAtTime(0.035 * a.rain, now, 0.7);
  air.patter.g.gain.setTargetAtTime(0.03 * a.rain, now, 0.7);
  const blow = Math.max(0, a.wind - 0.35) * (1 + 0.6 * (a.snow || 0));
  air.wind.g.gain.setTargetAtTime(0.11 * blow * (0.75 + 0.25 * Math.sin(ms / 2300)), now, 0.9);            // it comes in gusts
  air.wind.f.frequency.setTargetAtTime(330 + 220 * blow + 90 * Math.sin(ms / 1700), now, 0.6);
  const fair = (a.sky === 'clear' || a.sky === 'cloudy') && a.rain < 0.05 && a.snow < 0.05;
  if (fair && !a.night && a.season !== 'winter' && a.hour >= 5 && a.hour < 11 && ms > nextBird) {        // a bird or two, in the morning
    nextBird = ms + 2500 + Math.random() * 7000;
    const base = 2600 + Math.random() * 1500, n = 2 + Math.floor(Math.random() * 3);
    for (let i = 0; i < n; i++) chirp(base * (1 + 0.12 * (i % 2)), i * 0.13, 0.09, 0.022);
  }
  if (fair && a.night && (a.season === 'summer' || a.season === 'spring') && ms > nextCricket) {          // crickets, on a mild night
    nextCricket = ms + 900 + Math.random() * 900;
    for (let i = 0; i < 3; i++) note(4300, i * 0.07, 0.04, 'sine', 0.008);
  }
}
function chirp(freq, at, len, loud) {
  const t = ctx.currentTime + at, o = ctx.createOscillator(), g = ctx.createGain();
  o.type = 'sine'; o.frequency.setValueAtTime(freq, t); o.frequency.exponentialRampToValueAtTime(freq * 1.35, t + len * 0.5); o.frequency.exponentialRampToValueAtTime(freq * 0.9, t + len);
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(loud, t + 0.012); g.gain.exponentialRampToValueAtTime(0.0001, t + len);
  o.connect(g); g.connect(ctx.destination); o.start(t); o.stop(t + len + 0.02);
}
/* Thunder, a moment after the lightning: a crack, and a long roll that sinks away. */
export function thunderclap() {
  if (!prefs.sound || !ctx) return;
  if (!air) air = airs();
  const t = ctx.currentTime + 0.25 + Math.random() * 1.2, src = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
  src.buffer = air.buf; src.loop = true; f.type = 'lowpass'; f.frequency.setValueAtTime(900, t); f.frequency.exponentialRampToValueAtTime(70, t + 2.6);
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.5, t + 0.04); g.gain.exponentialRampToValueAtTime(0.16, t + 0.5); g.gain.exponentialRampToValueAtTime(0.0001, t + 3.2);
  src.connect(f); f.connect(g); g.connect(ctx.destination); src.start(t); src.stop(t + 3.3);
}

/* ---- the assembly: a bell calls the town together, they murmur while they gather, and cheer or grumble at the count ---- */
let crowd = null;
/* A struck bell: a few partials that ring out, three strokes. */
export function bell(pitch = 1, near = 1) {       // (pitch 0.5: the low, slow toll for a burial)
  if (!prefs.sound || !ctx) return;
  if (ctx.state === 'suspended') ctx.resume();
  for (let i = 0; i < 3; i++) for (const [mult, loud, len] of [[1, 0.11, 2.4], [2.01, 0.05, 1.7], [2.76, 0.035, 1.2], [5.4, 0.015, 0.6]]) note(392 * pitch * mult, i * (pitch < 1 ? 1.6 : 0.95), len, 'sine', loud * Math.max(0.35, near));
}
/* A wolf's howl, far off: a long note that climbs, holds and sinks away, with a second voice joining in. */
export function howl(near = 1) {
  if (!prefs.sound || !ctx) return;
  if (ctx.state === 'suspended') ctx.resume();
  for (const [at, base, loud] of [[0, 300, 0.05], [1.1, 352, 0.035], [2.9, 286, 0.04]]) {
    const t = ctx.currentTime + at, o = ctx.createOscillator(), g = ctx.createGain(), f = ctx.createBiquadFilter();
    o.type = 'sawtooth'; f.type = 'lowpass'; f.frequency.value = 900;
    o.frequency.setValueAtTime(base * 0.8, t); o.frequency.exponentialRampToValueAtTime(base * 1.5, t + 0.7); o.frequency.setValueAtTime(base * 1.5, t + 1.5); o.frequency.exponentialRampToValueAtTime(base * 1.05, t + 2.5);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(loud * Math.max(0.4, near), t + 0.5); g.gain.setValueAtTime(loud * Math.max(0.4, near), t + 1.5); g.gain.exponentialRampToValueAtTime(0.0001, t + 2.6);
    o.connect(f); f.connect(g); g.connect(ctx.destination); o.start(t); o.stop(t + 2.7);
  }
}
/* A sheep: one short, wavering note. */
export function bleat(near = 1) {
  if (!prefs.sound || !ctx) return;
  const t = ctx.currentTime, o = ctx.createOscillator(), g = ctx.createGain(), l = ctx.createOscillator(), lg = ctx.createGain();
  o.type = 'sawtooth'; o.frequency.setValueAtTime(410, t); o.frequency.linearRampToValueAtTime(350, t + 0.45);
  l.frequency.value = 17; lg.gain.value = 26; l.connect(lg); lg.connect(o.frequency);
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.028 * Math.max(0.3, near), t + 0.05); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.5);
  o.connect(g); g.connect(ctx.destination); o.start(t); l.start(t); o.stop(t + 0.55); l.stop(t + 0.55);
}
/* Many voices at once, none to be understood: `level` 0 (nobody there) to 1 (the whole town, close by). Called about once a second. */
export function murmur(level) {
  if (!ctx || (!prefs.sound && !crowd)) return;
  if (!air) air = airs();
  if (!crowd) {
    const src = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    src.buffer = air.buf; src.loop = true; f.type = 'bandpass'; f.frequency.value = 420; f.Q.value = 1.1; g.gain.value = 0;
    src.connect(f); f.connect(g); g.connect(ctx.destination); src.start();
    crowd = {f, g};
  }
  const now = ctx.currentTime, ms = performance.now(), loud = prefs.sound ? Math.max(0, Math.min(1, level)) : 0;
  crowd.g.gain.setTargetAtTime(0.05 * loud * (0.7 + 0.3 * Math.sin(ms / 610) * Math.sin(ms / 233)), now, 0.35);      // it swells and sinks, as talk does
  crowd.f.frequency.setTargetAtTime(380 + 130 * Math.sin(ms / 900), now, 0.4);
}
/* What the town makes of a count: glad voices going up, or low ones going down. */
export function crowdSays(glad, near = 1) {
  if (!prefs.sound || !ctx) return;
  const loud = 0.05 * Math.max(0.35, near);
  for (let i = 0; i < 7; i++) {
    const base = (glad ? 300 : 170) * Math.pow(2, (i * 5 % 9) / 12), at = Math.random() * 0.5, len = 0.25 + Math.random() * 0.3;
    const t = ctx.currentTime + at, o = ctx.createOscillator(), g = ctx.createGain();
    o.type = 'triangle'; o.frequency.setValueAtTime(base, t); o.frequency.exponentialRampToValueAtTime(base * (glad ? 1.5 : 0.72), t + len);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(loud, t + 0.05); g.gain.exponentialRampToValueAtTime(0.0001, t + len);
    o.connect(g); g.connect(ctx.destination); o.start(t); o.stop(t + len + 0.03);
  }
  if (glad) burst(2400, 0.5, loud * 0.5, 'highpass');
}

/* ---- what the inhabitants sound like by themselves: a hummed tune, a whistle, the sounds of their work ---- */
const SCALE = [0, 2, 4, 7, 9, 12, 14];      // a scale in which no tune goes wrong
let lastHum = 0, lastHit = 0;
const lastOf = {}, nearOf = {};      // when each kind of tool was last heard, and from how close
function tone(freq, at, len, kind, loud, wobble = 0) {
  const t = ctx.currentTime + at, o = ctx.createOscillator(), g = ctx.createGain();
  o.type = kind; o.frequency.setValueAtTime(freq, t);
  if (wobble) { const l = ctx.createOscillator(), lg = ctx.createGain(); l.frequency.value = wobble; lg.gain.value = freq * 0.012; l.connect(lg); lg.connect(o.frequency); l.start(t); l.stop(t + len + 0.05); }
  g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(loud, t + 0.04); g.gain.setValueAtTime(loud, t + len * 0.7); g.gain.exponentialRampToValueAtTime(0.0001, t + len);
  o.connect(g); g.connect(ctx.destination); o.start(t); o.stop(t + len + 0.03);
}
/* A tune of its own, always the same one: hummed low, or whistled high when it is uneasy. `near`: 0 (far off) to 1. */
export function hum({id, hue, stage, near, whistle}) {
  if (!prefs.sound || !ctx || near < 0.15) return;
  const ms = performance.now();
  if (ms - lastHum < 3200) return;
  lastHum = ms;
  if (ctx.state === 'suspended') ctx.resume();
  let h = 0; for (const c of String(id)) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  const base = (stage === 'child' ? 392 : stage === 'elder' ? 196 : 262) * Math.pow(2, ((hue || 0) % 5) / 12) * (whistle ? 4 : 1), n = 4 + h % 3;
  let at = 0;
  for (let i = 0; i < n; i++) {
    const step = SCALE[(h >>> (i * 3)) % SCALE.length], len = 0.17 + ((h >>> (i + 5)) % 3) * 0.08;
    tone(base * Math.pow(2, step / 12), at, len, whistle ? 'sine' : 'triangle', (whistle ? 0.035 : 0.055) * near, whistle ? 0 : 5.5);
    at += len + 0.03;
  }
}
function burst(freq, len, loud, type = 'bandpass') {      // a short rush of noise: a crack, a scrape, a splash
  if (!air) air = airs();
  const t = ctx.currentTime, src = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
  src.buffer = air.buf; f.type = type; f.frequency.value = freq; f.Q.value = 1.2;
  g.gain.setValueAtTime(loud, t); g.gain.exponentialRampToValueAtTime(0.0001, t + len);
  src.connect(f); f.connect(g); g.connect(ctx.destination); src.start(t, Math.random()); src.stop(t + len + 0.02);
}
function thud(freq, len, loud) {
  const t = ctx.currentTime, o = ctx.createOscillator(), g = ctx.createGain();
  o.type = 'sine'; o.frequency.setValueAtTime(freq, t); o.frequency.exponentialRampToValueAtTime(freq * 0.5, t + len);
  g.gain.setValueAtTime(loud, t); g.gain.exponentialRampToValueAtTime(0.0001, t + len);
  o.connect(g); g.connect(ctx.destination); o.start(t); o.stop(t + len + 0.02);
}
/* A tool has come down: an axe on wood, a pick on stone, a hammer, a hoe; a fish on the line now and then. */
/* Work is a sound in the background: of all who swing the same kind of tool only one stroke is heard in 0.7 s, the
   nearest one's rather than a far one's, never two tools at the same moment, and all of it fades quickly with
   distance. (The pick was a high ringing note on every stroke of everyone: a dull knock of stone now, a third as
   loud.) `prefs.work` false: no sounds of work at all. */
export function hit({tool, near}) {
  if (!prefs.sound || prefs.work === false || !ctx || near < 0.25) return;
  const ms = performance.now(), since = ms - (lastOf[tool] || 0);
  if (since < 700 || ms - lastHit < 180) return;
  if (since < 2100 && near < (nearOf[tool] || 0) * 0.75) return;         // (someone nearer is at the same work: that one is heard)
  lastOf[tool] = lastHit = ms; nearOf[tool] = near;
  const loud = 0.075 * near * near;
  if (tool === 'axe') { thud(150 + Math.random() * 20, 0.09, loud); burst(1300, 0.03, loud * 0.5); }
  else if (tool === 'pick') { thud(400 + Math.random() * 110, 0.05, loud * 0.42); burst(1100 + Math.random() * 400, 0.028, loud * 0.26); }
  else if (tool === 'hammer' || tool === 'stake') thud(250 + Math.random() * 40, 0.06, loud * 0.9);
  else if (tool === 'hoe') burst(650, 0.09, loud * 0.5);
  else if (tool === 'rod' && Math.random() < 0.25) burst(900, 0.28, loud * 0.8, 'lowpass');
  else if (tool === 'basket') tone(880 + Math.random() * 200, 0, 0.035, 'sine', loud * 0.3);
}
/* What a stroke of a tool sounds like, as numbers (for whoever checks it without ears): rendered apart from the
   page's own sound, {peak (0 to 1), loud (its strength over a fifth of a second), pitch (Hz, where most of it
   lies)}. `old`: as the pick was before. */
export async function strokeOf(tool, old = false) {
  const C = window.OfflineAudioContext || window.webkitOfflineAudioContext, rate = 44100, off = new C(1, rate * 0.2, rate), keep = [ctx, air];
  ctx = off; air = null;
  try {
    if (old && tool === 'pick') { tone(1825, 0, 0.07, 'triangle', 0.09 * 0.6); burst(2800, 0.02, 0.09 * 0.4); }
    else { const p = prefs.sound, w = prefs.work, r = Math.random; prefs.sound = true; prefs.work = true; lastHit = 0; delete lastOf[tool]; Math.random = () => 0.5; try { hit({tool, near: 1}); } finally { prefs.sound = p; prefs.work = w; Math.random = r; } }
  } finally { [ctx, air] = keep; }
  const d = (await off.startRendering()).getChannelData(0);
  let peak = 0, energy = 0;
  for (let i = 0; i < d.length; i++) { peak = Math.max(peak, Math.abs(d[i])); energy += d[i] * d[i]; }
  // where most of it lies: the middle of its strength over the pitches from 60 to 8000 Hz, in its first tenth of a second
  const from = Math.max(0, d.findIndex(v => Math.abs(v) > peak * 0.05)), n = Math.min(d.length - from, Math.round(rate * 0.1));
  let sum = 0, weighted = 0;
  for (let k = 0; k < 64; k++) {
    const f = 60 * Math.pow(8000 / 60, k / 63), w = 2 * Math.PI * f / rate;
    let re = 0, im = 0;
    for (let i = 0; i < n; i++) { re += d[from + i] * Math.cos(w * i); im -= d[from + i] * Math.sin(w * i); }
    const p = (re * re + im * im) * f;                 // (the pitches lie evenly on a scale of octaves: each stands for a band as wide as itself)
    sum += p; weighted += p * f;
  }
  return {peak: Math.round(peak * 1000) / 1000, loud: Math.round(Math.sqrt(energy / d.length) * 10000) / 10000, pitch: Math.round(weighted / Math.max(1e-12, sum))};
}
