/* Everyone at a glance: a face, a name, how they are and what they are doing. */
import { A, el, bus, get, doing, cap, onlooker, when, plural, pretty } from '../util.js';
import { icon } from '../icons.js';
import { MOOD_WORD, MOOD_TONE, emote } from '../creature.js';
import { SIGN } from '../world.js';
import { face } from '../faces.js';
import { openCard, cardOn } from './base.js';

let me = null;
const SORT = [['name', 'name'], ['mood', 'how they are'], ['age', 'age']], BAD = {critical: 0, serious: 1, warning: 2};

export function openPeople(view = 'all') {
  const card = openCard('right', 'people', {title: 'Who lives here', ic: 'people', onClose: () => { if (me && me.card === card) me = null; }});
  me = {card, sort: 'name', sig: '', view: view === 'families' ? 'families' : 'all'};
  if (A.W.play && A.live && !onlooker()) {             // be one of them: lead someone (on their card), or come as someone new
    const come = el('button', 'link', 'come as someone new'); come.type = 'button'; come.title = 'A stranger of your making walks in from the edge of the land and asks the assembly whether to stay'; come.onclick = () => bus.emit('come');
    card.el.insertBefore(el('p', 'tiny be-one', 'To be one of them: open someone’s card and press “lead her” or “lead him”, or ', come, '.'), card.body);
  }
  render();
}
/* Everyone or the families: two views of the card. */
function views(mine) {
  const row = el('div', 'sortby people-views', 'Show');
  for (const [key, label] of [['all', 'Everyone'], ['families', 'Families']]) {
    const b = el('button', 'btn small' + (key === mine.view ? ' on' : ''), label); b.type = 'button';
    b.onclick = () => { mine.view = key; mine.sig = ''; mine.fam = null; render(); };
    row.append(b);
  }
  return row;
}
const GEN = ['', 'The founders, and whoever came from elsewhere', 'Their children', 'Their grandchildren', 'The fourth generation', 'The fifth generation'];
const life = (p, day) => `${Math.floor(p.born / day) + 1 > 0 ? 'born on day ' + (Math.floor(p.born / day) + 1) : 'there from the first day'}` + (p.alive ? '' : `, died on day ${Math.floor(p.died / day) + 1}` + (p.why ? ` of ${p.why}` : ''));
/* One of them in the families: a face (pale for whoever has died), the name, and the dates. */
function member(id, f) {
  const p = f.people[id] || {}, mini = face({...p, id, mood: 'content', stage: 'adult', low: 80, look: p.look || {ears: 0, tail: 0, belly: 0, eyes: 0}}, 'mini', 34);
  const b = el('button', 'kin' + (p.alive ? '' : ' gone'), mini, el('div', '', el('b', '', p.name || 'someone'), el('small', '', life(p, f.day) + (p.trade ? ` · ${p.trade}` : '') + (p.came != null ? ' · came from elsewhere' : ''))));
  b.type = 'button'; b.onclick = () => bus.emit('pick', {bot: id, show: true});
  return b;
}
async function families(mine) {
  const t = A.live ? 'live' : A.cur.t;
  if (!mine.fam || mine.fam.t !== t || mine.fam.at < Date.now() - 15000) {
    const data = await get(`/api/families?t=${t}`);
    if (me !== mine || mine.view !== 'families') return null;
    mine.fam = {t, at: Date.now(), data};
  }
  const f = mine.fam.data, out = [];
  const gens = Math.max(1, f.generations || 1);
  out.push(el('p', 'bio', `${plural(gens, 'generation')} ${gens === 1 ? 'has' : 'have'} lived in ${A.W.name}: ${plural(Object.keys(f.people).length, 'inhabitant')} in all, ${Object.values(f.people).filter(p => !p.alive).length} of them dead.`
    + (f.founders_gone != null ? ` The last of the founders died on ${when(f.founders_gone)}.` : '')));
  for (let g = 1; g <= gens; g++) {
    const couples = f.couples.filter(c => c.gen === g), alone = Object.entries(f.people).filter(([, p]) => p.gen === g && p.alone).sort((a, b) => a[1].born - b[1].born);
    if (!couples.length && !alone.length) continue;
    out.push(el('h3', '', GEN[g] || `Generation ${g}`));
    for (const c of couples) {
      const on = t => when(t).split(',')[0], before = t => t < (A.W.first || 0);
      const how = c.wed ? (c.wed.feast ? `wed on ${on(c.wed.t)}` : `a pair since ${on(c.wed.t)}`) : before(c.t) ? 'a pair from before the town began' : `a pair since ${on(c.t)}`;
      const box = el('div', 'family', el('div', 'couple', member(c.a, f), el('span', 'with', icon(c.wed ? 'rings' : 'heart', 15), el('small', '', how)), member(c.b, f)));
      if (c.children.length) box.append(el('div', 'children', el('small', 'muted', c.children.length === 1 ? 'their child:' : 'their children:'), ...c.children.map(k => member(k, f))));
      out.push(box);
    }
    if (alone.length) out.push(el('div', 'family alone', el('small', 'muted', g === 1 ? 'on their own:' : 'not (yet) a pair:'), ...alone.map(([k]) => member(k, f))));
  }
  return out;
}
async function render() {
  const mine = me;
  if (mine.view === 'families') {
    const sig = 'families:' + (A.live ? 'live' : A.cur.t) + ':' + Math.floor(Date.now() / 15000);
    if (sig === mine.sig) return;
    mine.sig = sig;
    const out = await families(mine);
    if (!out || me !== mine) return;
    const top = mine.card.body.scrollTop;
    mine.card.body.replaceChildren(views(mine), ...out);
    mine.card.body.scrollTop = top;
    return;
  }
  const bots = A.cur.bots.slice();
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
  mine.card.body.replaceChildren(views(mine), row, grid, signs());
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
bus.on('families', () => openPeople('families'));
