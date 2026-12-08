/* A place out on the land, as the town knows it: who found it and when, where it lies, what it is good for, and who
   has been there since. (Of a place nobody has found the page is told nothing.) */
import { A, el, bus, get, when, cap, plural } from '../util.js';
import { icon } from '../icons.js';
import { chip } from '../faces.js';
import { openCard, cardOn } from './base.js';
import { lookAt, setHeld } from '../world.js';
import { drawTile, drawPlace, look } from '../models.js';

let me = null;
const GROUND = {spring: '^', stones: '.', greattree: 'f', beetree: 'f', crag: '^', ruins: '.', waterfall: '^', cave: '^', pond: '.'};

export async function openPlace(id) {
  const card = openCard('left', 'place:' + id, {title: '…', ic: 'compass', onClose: () => { if (me && me.card === card) { me = null; setHeld(null); } }});
  me = {id, card, sig: ''};
  setHeld({place: id});
  await refresh();
}
function picture(d) {                 // the place as it looks in this season, on a tile of its own ground
  const cv = el('canvas', 'place-pic'), dpr = window.devicePixelRatio || 1, w = 300, h = d.kind === 'crag' || d.kind === 'greattree' ? 190 : d.kind === 'waterfall' || d.kind === 'cave' ? 160 : 130;
  cv.width = w * dpr; cv.height = h * dpr; cv.style.width = `${w}px`; cv.style.height = `${h}px`;
  cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', `${cap(d.a)} as it looks now`);
  const g = cv.getContext('2d'), sky = A.cur.sky || {}, L = look(A.cur.clock.season, {snow: sky.snow || 0});
  g.setTransform(dpr * 2.2, 0, 0, dpr * 2.2, w / 2 * dpr, (h - 34) * dpr);
  for (const [x, y] of [[-1, -1], [0, -1], [-1, 0], [0, 0], [1, 0], [0, 1]]) drawTile(g, x, y, GROUND[d.kind] || '.', 0, L);
  if (d.face) drawTile(g, d.face[0], d.face[1], '~', 0, L);        // (8.4) the water before a waterfall or a pond
  drawPlace(g, 0, 0, d.kind, {L, t: 0, night: false, stock: d.stock ? d.stock[0] : 0, face: d.face});
  return cv;
}
async function refresh() {
  const mine = me; if (!mine) return;
  const d = await get(`/api/place?id=${mine.id}&t=${A.live ? 'live' : A.cur.t}`);
  if (me !== mine) return;
  if (!d.id) { mine.card.el.querySelector('h2').replaceChildren(icon('compass', 22), 'A place out on the land'); mine.card.body.replaceChildren(el('p', 'empty', 'At this moment nobody had found it yet.')); mine.sig = ''; return; }
  const sig = JSON.stringify([d, A.cur.clock.season, Math.round(((A.cur.sky || {}).snow || 0) * 4)]);
  if (sig === mine.sig) return;
  mine.sig = sig;
  mine.card.el.querySelector('h2').replaceChildren(icon('compass', 22), d.name || cap(d.a));
  const where = `${d.way ? `to the ${d.way} of the town` : 'close to the town'}, ${plural(d.far, 'step')} from its middle`;
  const out = [picture(d), el('p', 'muted', `${cap(d.a)}${d.name ? '' : ', which has no name yet'}, ${where}.`)];
  const show = el('button', 'btn small', icon('eye', 15), 'Show me'); show.type = 'button'; show.onclick = () => lookAt({place: mine.id}, 1.6);
  out.push(el('p', '', show));
  out.push(el('h3', '', 'Found by'), el('div', 'chips', chip(d.by), el('span', 'muted', `on ${when(d.t)}`)));
  if (d.name && d.named_by) out.push(el('p', 'muted', `${A.names[d.named_by] || 'Its finder'} gave it its name.`));
  out.push(el('h3', '', 'What it is good for'), el('p', '', d.gives));
  if (d.relic) out.push(el('h3', '', 'What was found there'), el('div', 'chips', chip(d.relic.by), el('span', 'muted', `found ${d.relic.what}, on ${when(d.relic.t)}`)));      // (8.4)
  if (d.stock) {
    const [left, of, what] = d.stock, fill = el('b'); fill.style.width = `${left / of * 100}%`; fill.style.background = 'var(--sun)';
    out.push(el('div', 'need', icon(what === 'food' ? 'berry' : 'stone', 18), el('div', 'meter', fill), el('span', '', d.kind === 'beetree' ? (left ? `${left} of ${of} honey to take` : 'the comb is empty for now') : left ? `${left} of ${of} loose stones left` : 'the loose stones are all carried off')));
  }
  if (d.kind !== 'stones' && d.kind !== 'beetree') {
    out.push(el('h3', '', 'Who has been there'));
    if (d.been.length) for (const v of d.been) out.push(el('div', 'house', chip(v.bot), el('span', 'muted', `${v.n === 1 ? 'once' : v.n === 2 ? 'twice' : v.n + ' times'}, last on ${when(v.t)}`)));
    else out.push(el('p', 'muted', 'Nobody has gone out there since it was found.'));
  }
  const top = mine.card.body.scrollTop;
  mine.card.body.replaceChildren(...out);
  mine.card.body.scrollTop = top;
}
bus.on('frame', () => { if (me && cardOn('left') === me.card && (A.cur.t % 5 === 0 || !A.live)) refresh(); });
