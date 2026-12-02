/* The welcome page: the worlds on this computer, each as a card; going on with one, making one, taking one in from
   a file. It is also what the Worlds button shows over a running town. Entering or leaving a world starts the page
   afresh: the program then says whether a town is open, and the page shows that. */
import { $, el, svg, get, post, plural, homeLink, onlooker } from './util.js';
import { icon } from './icons.js';
import { drawPreview, stamp } from './preview.js';
import { openMaker } from './maker.js';
import { openSetup, TIINY } from './setup.js';

let root = null, back = null;

function mark() {       // a jar with a bit of meadow and someone living in it
  const s = svg('svg', {viewBox: '0 0 64 64', 'aria-hidden': 'true'});
  s.append(svg('path', {d: 'M14 27a18 18 0 0 1 36 0v21a6 6 0 0 1-6 6H20a6 6 0 0 1-6-6z', fill: 'rgba(190,225,238,.32)', stroke: '#fff8e6', 'stroke-width': 3}),
    svg('path', {d: 'M15.5 45h33v3a4.5 4.5 0 0 1-4.5 4.5H20a4.5 4.5 0 0 1-4.5-4.5z', fill: '#7a5a36'}), svg('path', {d: 'M15.5 45c5-4 11-4 16.5 0s11.5 4 16.5 0v2.5h-33z', fill: '#69ad5c'}),
    svg('ellipse', {cx: 27, cy: 39, rx: 6, ry: 6.5, fill: '#f2b53a'}), svg('circle', {cx: 25, cy: 37.5, r: 1.7, fill: '#fff'}), svg('circle', {cx: 29.3, cy: 37.5, r: 1.7, fill: '#fff'}),
    svg('circle', {cx: 25.4, cy: 37.8, r: .8, fill: '#2a2219'}), svg('circle', {cx: 29.7, cy: 37.8, r: .8, fill: '#2a2219'}),
    svg('path', {d: 'M41 45V35', stroke: '#3f8a45', 'stroke-width': 2.2, 'stroke-linecap': 'round', fill: 'none'}), svg('path', {d: 'M41 37c0-4 3-6 6.5-6 0 4-3 6-6.5 6z', fill: '#62ad4c'}),
    svg('rect', {x: 24, y: 5, width: 16, height: 6, rx: 3, fill: '#b98352', stroke: '#fff8e6', 'stroke-width': 2}));
  return s;
}
function ago(ts) {
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 90) return 'a moment ago';
  if (s < 5400) return `${Math.round(s / 60)} minutes ago`;
  if (s < 129600) return `${Math.round(s / 3600)} hours ago`;
  return `${Math.round(s / 86400)} days ago`;
}
const MINDS = {tiiny: 'full minds on the Tiiny', decisions: 'silent: the Tiiny only chooses', 'stand-in': 'no Tiiny: stand-in minds'};

/* over: a town is running behind this page; its card says so, and the page can be closed again. */
export async function showLobby({over = false} = {}) {
  if (root) root.remove();
  root = el('div', 'lobby' + (over ? ' over' : ''));
  $('front').append(root);
  if (!over) backdrop();
  await render(over);
}
export function hideLobby() { if (root) root.remove(); root = null; back = null; }

async function backdrop() {       // a land nobody lives in yet, drifting slowly by
  const cv = el('canvas', 'back'); root.prepend(cv);
  const look = await get('/api/preview?spec=' + encodeURIComponent(JSON.stringify({bots: 6})));
  const mine = back = {};
  const c = look.world.center, cam = {x: c[0], y: c[1], z: Math.max(0.8, Math.min(1.4, innerWidth / 900))};
  const step = t => { if (back !== mine || !cv.isConnected) return; cam.x = c[0] + Math.sin(t / 19000) * 7; cam.y = c[1] + Math.cos(t / 23000) * 5; drawPreview(cv, look, cam, t); requestAnimationFrame(step); };
  requestAnimationFrame(step);
}

async function render(over) {
  const mine = root, data = await get('/api/worlds');
  if (root !== mine) return;
  const worlds = data.worlds, note = el('div');
  const say = (text, bad) => note.replaceChildren(el('div', 'panel note' + (bad ? ' warn' : ''), text));
  const enter = async id => { const r = await post('/api/worlds/open', {id}); if (r.error) return say(r.error, true); location.reload(); };
  const kids = [...mine.querySelectorAll('canvas.back')];
  if (over) { const x = el('button', 'btn round x', icon('close', 18)); x.type = 'button'; x.title = 'Back to the town'; x.setAttribute('aria-label', 'Back to the town'); x.onclick = hideLobby; kids.push(x); }
  const looks = onlooker();        // another device: it sees which worlds there are, and waits for one to be opened
  const chip = el('button', 'btn tiinychip', el('i'), icon('tiiny', 18), el('span', '', 'Tiiny')); chip.type = 'button';
  const tiiny = async () => { const d = await get('/api/setup').catch(() => null); if (d && chip.isConnected) { chip.classList.toggle('ok', d.status.state === 'ok' && (!d.models || d.models.ok)); chip.lastChild.textContent = `Tiiny: ${d.status.state === 'ok' && d.models && !d.models.ok ? 'a model is missing' : TIINY[d.status.state]}`; } };
  chip.onclick = () => openSetup(tiiny); if (!looks) tiiny();
  kids.push(looks ? null : chip, el('div', 'wordmark', mark(), el('h1', '', 'Tiiny People')), el('p', 'tagline', 'A small town that runs by itself, its every choice made by a Tiiny.'));
  const acts = el('div', 'acts'), running = worlds.find(w => w.open), latest = worlds.find(w => !w.broken);
  if (over && running) { const b = el('button', 'btn big go', icon('play', 18), `Back to ${running.name}`); b.type = 'button'; b.onclick = hideLobby; acts.append(b); }
  else if (latest) { const b = el('button', 'btn big go', icon('play', 18), `Go on with ${latest.name}`); b.type = 'button'; b.onclick = () => enter(latest.id); acts.append(b); }
  const make = el('button', 'btn big' + (worlds.length ? '' : ' go'), icon('plus', 18), 'A new world'); make.type = 'button'; make.onclick = () => openMaker();
  const file = el('input'); file.type = 'file'; file.accept = '.tiinypeople,.terrarium,.db'; file.hidden = true;
  const take = el('button', 'btn big', icon('upload', 18), 'Bring in a world'); take.type = 'button'; take.title = 'A world file from another computer, or a backup'; take.onclick = () => file.click();
  file.onchange = async () => {
    const f = file.files[0]; if (!f) return;
    say(`Taking in ${f.name}…`);
    const r = await (await fetch('/api/worlds/import', {method: 'POST', headers: {'Content-Type': 'application/octet-stream', 'X-Tiiny-People': '1'}, body: f})).json().catch(() => ({error: 'That didn’t work.'}));      // it keeps the name it has inside
    if (r.error) return say(r.error, true);
    await render(over);
  };
  acts.append(make, take, file);
  if (looks) {
    acts.replaceChildren();
    say('No town is open just now. One is opened on the computer that runs Tiiny People, and this page shows it as soon as it is.');
    waitForATown();
  }
  kids.push(acts, note);
  const grid = el('div', 'worlds');
  for (const w of worlds) {
    const cv = el('canvas'), facts = w.broken ? 'This file can’t be read as a world.' : `Day ${w.day} · ${plural(w.bots, 'inhabitant')} · ${plural(w.buildings, 'building')}` + (w.customs ? ` · ${plural(w.customs, 'custom')}` : '');
    const row = el('div', 'row'), card = el('div', 'panel world', cv, el('div', '', el('h3', '', w.name), el('p', 'facts', facts, el('br'), w.open ? '' : `${ago(w.played)} · `, `${w.mb} MB · ${MINDS[w.minds] || w.minds}`), row));
    if (w.thumb) stamp(cv, w.thumb);
    if (looks) { if (w.open) row.append(el('span', 'running', el('i'), 'running now')); grid.append(card); continue; }
    if (w.open) {
      const stop = el('button', 'btn small', icon('pause', 14), 'Stop it'); stop.type = 'button'; stop.title = 'The town stands still and gives its models back to the Tiiny; it goes on when you open it again';
      stop.onclick = async () => { await post('/api/worlds/close'); location.reload(); };
      row.append(el('span', 'running', el('i'), 'running now'), stop);
    } else if (!w.broken) { const open = el('button', 'btn small go', icon('play', 14), 'Open'); open.type = 'button'; open.onclick = () => enter(w.id); row.append(open); }
    if (!w.broken) { const dl = el('a', 'btn small', icon('download', 14), 'Download'); dl.href = `/api/worlds/export?id=${encodeURIComponent(w.id)}`; dl.download = ''; dl.title = 'The whole world as one file: a backup, or to open it on another computer'; row.append(dl); }
    const rm = el('button', 'btn small', icon('trash', 14), 'Remove'); rm.type = 'button';
    rm.onclick = () => {
      const yes = el('button', 'btn small', 'Yes, remove it'), no = el('button', 'btn small', 'No'); yes.type = no.type = 'button';
      no.onclick = () => render(over);
      yes.onclick = async () => { const r = await post('/api/worlds/remove', {id: w.id}); if (r.error) return say(r.error, true); if (w.open) location.reload(); else render(over); };
      row.replaceChildren(el('span', 'muted', 'Its file goes to the trash folder.'), yes, no);
    };
    row.append(rm);
    grid.append(card);
  }
  kids.push(grid, looks ? null : el('p', 'foot', worlds.length ? 'Each world is one file in ' : 'Worlds will be kept in ', el('code', '', data.folder), '. One town runs at a time.'),
    el('p', 'foot madeby', `Tiiny People ${data.version || ''} · `, homeLink()));
  mine.replaceChildren(...kids.filter(Boolean));
}

/* A watching device on the welcome page: as soon as a town is open, the page shows it. */
let waits = 0;
function waitForATown() {
  if (waits) return;
  waits = setInterval(async () => { const app = await get('/api/app').catch(() => null); if (app && app.world) location.reload(); }, 4000);
}
