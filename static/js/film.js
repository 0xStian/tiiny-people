/* The town so far: its whole past as a film. The pictures are the copies the world keeps of itself, one a world hour
   (nothing is played again, so it starts at once); the camera stands still over everything that stands at the end,
   and a line on the picture counts the days. The film can be saved as a video where the browser can record a
   canvas, as a GIF of one picture a world day (made here: gif.js), and any view of the town as a picture: all of
   them hold the town alone, without the page around it. */
import { A, $, el, bus, get, cap } from './util.js';
import { icon } from './icons.js';
import { TW, TH, iso } from './iso.js';
import * as world from './world.js';
import { onFrame } from './hud.js';
import { closeCard } from './cards/base.js';
import { gif } from './gif.js';

const SPEEDS = [['A day in 5 seconds', 208], ['A day in 2½ seconds', 104], ['A day in a second', 42]];       // milliseconds a picture (an hour) stays
const MOST = 600;               // pictures in a film at the most: a longer past is shown in steps of several hours
export const film = {on: false, frames: [], at: 0, playing: false, whole: false, every: 1, recording: false, saved: null, gif: null};     // (for whoever checks it)
const GIF_WIDE = 640, GIF_MOST = 240;        // a GIF's width in pixels, and its pictures at the most (a longer past is shown in steps of several days)
let timer = null, before = null, recorder = null, ms = SPEEDS[1][1], bar = null;

const fileName = ext => `${String(A.W.name).replace(/[^\w-]+/g, '-').replace(/^-+|-+$/g, '') || 'town'}-${ext}`;
function download(blob, name) {
  const a = el('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.append(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
}
/* The view as it is, as a picture: the canvas holds the town alone, the page's panels are not on it. */
export function savePicture() {
  const cv = world.canvas(), day = A.cur ? A.cur.clock.day + 1 : 0;
  return new Promise(done => cv.toBlob(blob => { if (blob) download(blob, fileName(`day-${day}.png`)); film.saved = blob ? {type: blob.type, size: blob.size, name: fileName(`day-${day}.png`)} : null; done(film.saved); }, 'image/png'));
}

/* Where the camera stands: over everything that stands at the end (and the wall round it), as close as shows it all. */
function stand(end) {
  const pts = end.buildings.map(b => [b.x, b.y]), wall = world.theWall();
  if (wall) pts.push([wall.box[0], wall.box[1]], [wall.box[2], wall.box[3]]);
  const c = A.W.center || [A.W.size[0] / 2, A.W.size[1] / 2];
  pts.push([c[0] - 5, c[1] - 5], [c[0] + 5, c[1] + 5]);
  const x0 = Math.min(...pts.map(p => p[0])) - 2, x1 = Math.max(...pts.map(p => p[0])) + 2, y0 = Math.min(...pts.map(p => p[1])) - 2, y1 = Math.max(...pts.map(p => p[1])) + 2;
  const corners = [iso(x0, y0), iso(x1, y0), iso(x0, y1), iso(x1, y1)], xs = corners.map(p => p[0]), ys = corners.map(p => p[1]);
  const cv = world.canvas(), w = cv.clientWidth, h = cv.clientHeight - 150;
  const z = Math.max(0.35, Math.min(1.5, w / (Math.max(...xs) - Math.min(...xs) + 2 * TW), h / (Math.max(...ys) - Math.min(...ys) + 4 * TH)));
  return {x: (x0 + x1) / 2, y: (y0 + y1) / 2, z};
}
function label(g, w, h, cur) {                    // on the picture itself, so that a saved film says which day it is
  const text = `${A.W.name} · day ${cur.clock.day + 1} · ${cur.clock.season}`;
  g.font = '700 15px system-ui, sans-serif'; g.textAlign = 'left'; g.textBaseline = 'middle';
  const tw = g.measureText(text).width + 22, x = 14, y = h - 96;
  g.fillStyle = 'rgba(24,30,40,.72)'; g.beginPath(); g.roundRect(x, y - 15, tw, 30, 15); g.fill();
  g.fillStyle = '#fbf3df'; g.fillText(text, x + 11, y + 1);
}

function showAt(i) {
  const f = film.frames[i];
  if (!f) return false;
  film.at = i;
  world.show(f, false, false); onFrame();
  if (bar) { bar.pos.max = Math.max(1, film.frames.length - 1); bar.pos.value = i; bar.day.textContent = cap(`day ${f.clock.day + 1}, ${f.clock.season}`); }
  return true;
}
function step() {
  if (!film.playing) return;
  if (showAt(film.at + 1)) return;
  if (!film.whole) return;                       // the next pictures are still on their way
  pause();
  if (recorder && recorder.state === 'recording') setTimeout(() => recorder && recorder.state === 'recording' && recorder.stop(), 500);
}
function play() { if (film.at >= film.frames.length - 1 && film.whole) showAt(0); film.playing = true; clearInterval(timer); timer = setInterval(step, ms); mark(); }
function pause() { film.playing = false; clearInterval(timer); timer = null; mark(); }
function mark() {
  if (!bar) return;
  bar.go.replaceChildren(icon(film.playing ? 'pause' : 'play', 15), el('span', 'label', film.playing ? 'Pause' : film.at >= film.frames.length - 1 && film.whole ? 'Again' : 'Play'));
  bar.video.replaceChildren(icon('film', 15), el('span', 'label', film.recording ? 'Recording… stop' : 'Save as video'));
  bar.video.classList.toggle('on', film.recording);
  const G = film.gif;
  bar.gif.replaceChildren(icon('picture', 15), el('span', 'label', !G ? 'Save as GIF' : G.packing ? `Packing… ${Math.round(G.done / Math.max(1, G.of) * 100)}%` : `Day ${G.done} of ${G.of}…`));
  bar.gif.classList.toggle('on', !!G); bar.gif.disabled = !!G || film.recording;
  bar.video.disabled = !bar.can || !!G;
}

/* The film as a GIF: one picture per world day, at noon, the camera where the film has it; small enough to pass on.
   The days are shown one after the other while it is made (that is where the pictures come from). */
async function saveGif() {
  if (film.gif || film.recording || !film.frames.length) return;
  pause();
  const day = A.W.day, first = Math.ceil((A.W.first - day / 2) / day), last = Math.floor((A.W.last - day / 2) / day);       // the days that have had their noon
  const step = Math.max(1, Math.ceil((last - first + 1) / GIF_MOST)), days = [];
  for (let d = first; d <= last; d += step) days.push(d);
  if (!days.length) days.push(null);                 // (a town not yet half a day old: as it stands)
  const G = film.gif = {done: 0, of: days.length, packing: false};
  mark();
  const cv = world.canvas(), w = Math.min(GIF_WIDE, cv.width), h = Math.max(2, Math.round(w * cv.height / cv.width)), small = el('canvas');
  small.width = w; small.height = h;
  const g = small.getContext('2d', {willReadFrequently: true}), shots = [], was = film.at;
  g.imageSmoothingQuality = 'high';
  for (const d of days) {
    if (!film.on || film.gif !== G) return;          // (the film was left meanwhile)
    const f = d == null ? film.frames[film.frames.length - 1] : ((await get(`/api/film?from=${d * day + day / 2}&n=1`).catch(() => null)) || {frames: []}).frames[0];
    if (f) {
      world.show(f, false, false); onFrame();
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));       // it is on the canvas now
      g.drawImage(cv, 0, 0, w, h); shots.push(g.getImageData(0, 0, w, h));
    }
    G.done++; mark();
  }
  G.packing = true; G.done = 0; G.of = shots.length; mark();
  const blob = shots.length ? await gif(shots, {delay: 22, onStep: async (i, n) => { G.done = i; G.of = n; if (film.gif === G) mark(); await new Promise(r => setTimeout(r, 0)); }}) : null;
  if (film.gif !== G) return;
  const name = fileName(`days-${(days[0] == null ? 0 : days[0]) + 1}-${(days[days.length - 1] == null ? 0 : days[days.length - 1]) + 1}.gif`);
  film.saved = blob ? {type: blob.type, size: blob.size, name, pictures: shots.length, wide: w, high: h} : null;
  film.gif = null;
  if (blob) download(blob, name);
  if (film.on) { showAt(was); mark(); }
}

async function load() {                           // all of the past, a world day's worth of pictures at a time
  const first = A.W.first, hours = Math.max(1, Math.floor((A.W.last - first) / 60));
  film.every = Math.max(1, Math.ceil(hours / MOST));
  let from = first;
  while (film.on) {
    const got = await get(`/api/film?from=${from}&n=24&every=${film.every}`).catch(() => null);
    if (!film.on || !got || !got.frames.length) break;
    for (const f of got.frames) film.frames.push(f);
    if (film.frames.length === got.frames.length) { showAt(0); play(); }
    if (got.frames.length < 24) break;
    from = got.frames[got.frames.length - 1].t + 1;
  }
  film.whole = true; mark();
}

function record() {
  if (recorder && recorder.state === 'recording') return recorder.stop();
  const cv = world.canvas(), type = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm', 'video/mp4'].find(t => window.MediaRecorder && MediaRecorder.isTypeSupported(t));
  if (!type || !cv.captureStream) return;
  const chunks = [], days = `days-${film.frames[0].clock.day + 1}-${film.frames[film.frames.length - 1].clock.day + 1}`;
  recorder = new MediaRecorder(cv.captureStream(30), {mimeType: type, videoBitsPerSecond: 6e6});
  recorder.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data); };
  recorder.onstop = () => {
    const blob = new Blob(chunks, {type: type.split(';')[0]}), name = fileName(`${days}.${type.includes('mp4') ? 'mp4' : 'webm'}`);
    film.recording = false; film.saved = {type: blob.type, size: blob.size, name}; recorder = null; mark();
    if (blob.size) download(blob, name);
  };
  film.recording = true;
  pause(); showAt(0);
  recorder.start(500);
  setTimeout(play, 300);                         // from the first picture on
}

export async function openFilm() {
  if (film.on) return;
  if (!A.live) { bus.emit('live'); await new Promise(r => setTimeout(r, 400)); }
  const end = A.cur;
  film.on = true; film.frames = []; film.at = 0; film.whole = false; film.saved = null;
  before = {x: world.cam.x, y: world.cam.y, z: world.cam.z, follow: world.cam.follow, selected: A.selected};
  closeCard('left'); closeCard('right');
  A.selected = null; A.live = false;
  Object.assign(world.cam, stand(end), {follow: false, to: null, zto: null});
  world.setOverlay(label);
  $('hud').classList.add('filming');
  const btn = (ic, text, title, fn) => { const b = el('button', 'btn small', icon(ic, 15), el('span', 'label', text)); b.type = 'button'; b.title = title; b.onclick = fn; return b; };
  const pos = el('input'); pos.type = 'range'; pos.min = 0; pos.max = 1; pos.value = 0; pos.setAttribute('aria-label', 'Where the film is');
  pos.oninput = () => { pause(); showAt(Number(pos.value)); };
  const speed = el('select', 'btn small'); speed.title = 'How fast the film runs'; speed.setAttribute('aria-label', 'How fast the film runs');
  SPEEDS.forEach(([text, every], i) => { const o = el('option', '', text); o.value = every; if (every === ms) o.selected = true; speed.append(o); });
  speed.onchange = () => { ms = Number(speed.value); if (film.playing) play(); };
  const can = !!(window.MediaRecorder && world.canvas().captureStream);
  bar = {go: btn('play', 'Play', 'Play or pause the film', () => (film.playing ? pause() : play())), pos, day: el('span', 'day', ''),
    video: btn('film', 'Save as video', can ? 'Plays the film from its beginning and saves it as a video file' : 'This browser cannot record the picture', record),
    gif: btn('picture', 'Save as GIF', 'One picture per world day, as a small moving picture that plays anywhere', saveGif)};
  bar.can = can; bar.video.disabled = !can;
  const box = $('caption');
  box.classList.add('film');
  box.replaceChildren(bar.go, bar.day, pos, speed, bar.video, bar.gif, btn('picture', 'Save this picture', 'Saves the picture as it is now', savePicture), btn('close', 'Back to now', 'Leave the film', closeFilm));
  box.hidden = false;
  mark();
  load();
}
export function closeFilm() {
  if (!film.on) return;
  if (recorder && recorder.state === 'recording') recorder.stop();
  pause();
  film.on = false; film.gif = null; bar = null;
  world.setOverlay(null);
  $('hud').classList.remove('filming'); const box = $('caption'); box.classList.remove('film'); box.hidden = true; box.replaceChildren();
  if (before) { Object.assign(world.cam, {x: before.x, y: before.y, z: before.z, follow: before.follow, to: null}); A.selected = before.selected; }
  bus.emit('live');
}
addEventListener('keydown', e => { if (e.key === 'Escape' && film.on) closeFilm(); });
