/* Everyone at a glance: a face, a name, how they are and what they are doing. */
import { A, el, bus, doing, cap, onlooker } from '../util.js';
import { MOOD_WORD, MOOD_TONE, emote } from '../creature.js';
import { SIGN } from '../world.js';
import { face } from '../faces.js';
import { openCard, cardOn } from './base.js';

let me = null;
const SORT = [['name', 'name'], ['mood', 'how they are'], ['age', 'age']], BAD = {critical: 0, serious: 1, warning: 2};

export function openPeople() {
  const card = openCard('right', 'people', {title: 'Who lives here', ic: 'people', onClose: () => { if (me && me.card === card) me = null; }});
  me = {card, sort: 'name', sig: ''};
  if (A.W.play && A.live && !onlooker()) {             // be one of them: lead someone (on their card), or come as someone new
    const come = el('button', 'link', 'come as someone new'); come.type = 'button'; come.title = 'A stranger of your making walks in from the edge of the land and asks the assembly whether to stay'; come.onclick = () => bus.emit('come');
    card.el.insertBefore(el('p', 'tiny be-one', 'To be one of them: open someone’s card and press “lead her” or “lead him”, or ', come, '.'), card.body);
  }
  render();
}
function render() {
  const mine = me, bots = A.cur.bots.slice();
  const sig = JSON.stringify([mine.sort, bots.map(b => [b.id, b.mood, b.task, b.arg, b.moving, b.stage])]);
  if (sig === mine.sig) return;
  mine.sig = sig;
  bots.sort((a, b) => mine.sort === 'mood' ? (BAD[MOOD_TONE[a.mood]] ?? 3) - (BAD[MOOD_TONE[b.mood]] ?? 3) || a.name.localeCompare(b.name)
    : mine.sort === 'age' ? ['elder', 'adult', 'child'].indexOf(a.stage) - ['elder', 'adult', 'child'].indexOf(b.stage) || a.name.localeCompare(b.name) : a.name.localeCompare(b.name));
  const row = el('div', 'sortby', 'Sort by');
  for (const [key, label] of SORT) { const b = el('button', 'btn small' + (key === mine.sort ? ' on' : ''), label); b.type = 'button'; b.onclick = () => { mine.sort = key; render(); }; row.append(b); }
  const grid = el('div', 'people');
  for (const b of bots) {
    const p = el('button', 'person', face(b, 'mini', 40), el('div', '', el('b', '', b.name), el('small', `tone-${MOOD_TONE[b.mood] || 'good'}`, MOOD_WORD[b.mood] || b.mood), el('small', '', cap(doing(b)[0]))));
    p.type = 'button'; p.onclick = () => bus.emit('pick', {bot: b.id, show: true});
    p.querySelector('.face').style.width = p.querySelector('.face').style.height = '44px';
    grid.append(p);
  }
  const top = mine.card.body.scrollTop;
  mine.card.body.replaceChildren(row, grid, signs());
  if (A.cur.gone) mine.card.body.append(el('p', 'tiny', `${A.cur.gone} more lived here once. The Town card remembers them.`));
  mine.card.body.scrollTop = top;
}
/* What the small signs over their heads mean: each drawn as it is in the town. */
function signs() {
  const list = el('div', 'signs');
  for (const [kind, means] of Object.entries(SIGN)) {
    if (kind === 'whistle') continue;            // (drawn as the note: one that whistles when uneasy has the same sign)
    const c = document.createElement('canvas'), k = Math.min(2, window.devicePixelRatio || 1);
    c.width = 30 * k; c.height = 24 * k; c.style.width = '30px'; c.style.height = '24px';
    const g = c.getContext('2d'); g.scale(k * 1.25, k * 1.25);
    emote(g, kind, 12, 10, 0);
    list.append(el('div', 'sign', c, cap(means) + (kind === 'note' ? ', or whistling' : '')));
  }
  return el('div', 'legend', el('h3', '', 'The signs over their heads'), list);
}
bus.on('frame', () => { if (me && cardOn('right') === me.card) render(); });
