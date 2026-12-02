/* A building's card: what it is, who laid it out and why, what it still needs, who brought and who built. */
import { A, el, bus, get, when, kindWord, aKind, cap, plural, list, pretty, HOUSE } from '../util.js';
import { icon } from '../icons.js';
import { chip } from '../faces.js';
import { openCard, cardOn } from './base.js';
import { lookAt, setHeld } from '../world.js';

let me = null;
const ICON = {shelter: 'bed', store: 'box', field: 'sprout', workshop: 'hammer', well: 'compass', meeting_place: 'chat', monument: 'star', weaver: 'cloak', kiln: 'bricks', smithy: 'iron', house: 'home', bridge: 'bridge', pen: 'sheep', jetty: 'bridge', lodge: 'wood', quarry: 'stone'};

export async function openBuilding(id) {
  const card = openCard('left', 'building:' + id, {title: '…', ic: 'home', onClose: () => { if (me && me.card === card) { me = null; setHeld(null); } }});
  me = {id, card, sig: ''};
  setHeld({building: id});             // a quiet ring under it, for as long as its card is open
  await refresh();
}
async function refresh() {
  const mine = me; if (!mine) return;
  const d = await get(`/api/building?id=${mine.id}&t=${A.live ? 'live' : A.cur.t}`);
  if (me !== mine) return;
  if (!d.id) { mine.card.body.replaceChildren(el('p', 'empty', 'This building is no longer there.')); return; }
  const sig = JSON.stringify(d);
  if (sig === mine.sig) return;
  mine.sig = sig;
  const what = kindWord(d.kind), h2 = mine.card.el.querySelector('h2');
  const mine_ = d.kind === 'house' && (d.owners || []).length ? `${list(d.owners.map(pretty))}’s house` : '';
  h2.replaceChildren(icon(ICON[d.kind] || 'home', 22), d.name || cap(mine_ ? (d.done ? mine_ : `${mine_}, being built`) : d.done ? `the ${what}` : `${aKind(d.kind)} being built`));
  const about = d.kind === 'house' ? (d.done ? `${cap(d.level_name)}. It belongs to ${(d.owners || []).length ? list(d.owners.map(pretty)) : 'nobody: it stands empty, and whoever has no house may move in'}` : 'A house of one’s own: a home in which its owners rest better than in a shelter')
    : d.kind === 'bridge' ? `A bridge across ${plural(d.span, 'tile')} of water, ${d.to === 'island' ? 'to land nobody could reach on foot' : `which saves a walk of ${d.saves} steps round the water`}` : cap(d.about);
  const out = [el('p', 'muted', `${about}.`)];
  const show = el('button', 'btn small', icon('eye', 15), 'Show me'); show.type = 'button'; show.onclick = () => lookAt({building: mine.id}, 1.5);
  out.push(el('p', '', show));
  if (d.by) {
    out.push(el('h3', '', 'Laid out by'), el('div', 'chips', chip(d.by), el('span', 'muted', `on ${when(d.since)}`)));
    if (d.said) out.push(el('p', 'bio', `“${d.said}”`));
  }
  if (!d.done) {
    out.push(el('h3', '', Object.keys(d.need).length ? 'Still waiting for' : 'Being built'));
    for (const [r, n] of Object.entries(d.cost)) {
      const left = d.need[r] || 0, fill = el('b'); fill.style.width = `${(n - left) / n * 100}%`; fill.style.background = 'var(--wood)';
      out.push(el('div', 'need', icon(r, 18), el('div', 'meter', fill), el('span', '', left ? `${n - left} of ${n} ${r}` : `all ${n} ${r} are there`)));
    }
    if (!Object.keys(d.need).length) { const fill = el('b'); fill.style.width = `${d.progress * 100}%`; fill.style.background = 'var(--sun)'; out.push(el('div', 'need', icon('hammer', 18), el('div', 'meter', fill), el('span', '', `${Math.round(d.progress * 100)}% built`))); }
  } else if (d.finished) out.push(el('h3', '', 'Finished'), el('div', 'chips', el('span', 'muted', `on ${when(d.finished)}, the last stroke by`), chip(d.finished_by)));
  if (d.kind === 'house' && d.done) {           // how fine it is, and what is being made of it
    if (d.up) {
      out.push(el('h3', '', `Being raised: it is to be ${d.up.name || HOUSE[d.up.level] || 'finer'}`));
      const need = Object.entries(d.up.need || {});
      if (need.length) out.push(el('p', '', `Still waiting for ${list(need.map(([r, n]) => `${n} ${r}`))}.`));
      else { const fill = el('b'); fill.style.width = `${d.up.progress * 100}%`; fill.style.background = 'var(--sun)'; out.push(el('div', 'need', icon('hammer', 18), el('div', 'meter', fill), el('span', '', `${Math.round(d.up.progress * 100)}% done`))); }
    } else if (d.next) out.push(el('p', 'muted', `It can be raised by a step: to ${d.next.name}, for ${list(Object.entries(d.next.cost).map(([r, n]) => `${n} ${r}`))}.`));
    else if (d.level >= d.levels) out.push(el('p', 'muted', 'It is as fine as a house gets.'));
  }
  if (d.name && d.named_by) out.push(el('p', 'muted', `${A.names[d.named_by] || 'Its builder'} gave it its name.`));
  const brought = Object.entries(d.brought);
  if (brought.length) { out.push(el('h3', '', 'Who brought what')); for (const [who, res] of brought) out.push(el('div', 'house', chip(who), el('span', 'muted', list(Object.entries(res).map(([r, n]) => `${n} ${r}`))))); }
  const shifts = Object.entries(d.shifts).sort((a, b) => b[1] - a[1]);
  if (shifts.length) { out.push(el('h3', '', 'Who built')); for (const [who, n] of shifts) out.push(el('div', 'house', chip(who), el('span', 'muted', plural(n, 'shift')))); }
  if (d.lives) { out.push(el('h3', '', `Who sleeps here (${d.lives.length} of ${d.beds} beds)`)); out.push(d.lives.length ? el('div', 'chips', ...d.lives.map(id => chip(id))) : el('p', 'muted', 'Nobody yet.')); }
  if (d.kind === 'store' && d.done) {
    const goods = Object.entries(d.goods || {}).filter(([, n]) => n > 0), total = goods.reduce((s, [, n]) => s + n, 0);
    out.push(el('h3', '', `What it holds (${total} of ${d.holds})`), goods.length ? el('div', 'goods', ...goods.map(([r, n]) => el('span', 'chip', icon(r, 15), `${n} ${r}`))) : el('p', 'muted', 'It is empty.'));
  }
  if (d.kind === 'field' && d.done) out.push(el('p', '', d.ready ? 'It is ripe: someone can harvest it.' : 'It grows, or waits to be sown.'));
  if (d.kind === 'pen' && d.done) {             // its sheep, and what is to be had from them
    out.push(el('h3', '', `Its sheep (${d.sheep} of ${d.holds})`));
    out.push(el('p', '', !d.sheep ? (d.wild ? `It stands empty. ${plural(d.wild, 'wild sheep').replace('sheeps', 'sheep')} graze on the far meadows: someone can herd them home.` : 'It stands empty, and no wild sheep are left on this land.')
      : `${d.woolly ? `${d.woolly} of them ${d.woolly === 1 ? 'has' : 'have'} wool to be shorn` : 'Their wool is growing again'}` + (d.lambs ? `; ${d.lambs === 1 ? 'one is a lamb' : d.lambs + ' are lambs'}` : '') + '.'
        + (d.sheep >= d.holds ? ' The pen is full.' : !d.room ? ' The room that is left is kept for the lambs of spring.' : '')
        + (d.wild ? ` ${d.wild} more still graze out on the meadows` + (d.room ? ': someone can herd them home.' : '.') : '')));
    out.push(el('p', 'muted', 'Wool becomes cloth at the weaver’s, quicker than reeds do. On the first day of spring there are lambs. On winter nights wolves go for sheep that no closed wall guards.'));
  }
  const MADE = {workshop: 'Tools of stone are made here: an axe, a pick, a hammer, a hoe, a rod. With one, work goes a third faster; it lasts about eighty uses.',
    weaver: 'Reeds are woven into cloth here, and cloth is made into cloaks, hats and scarves.', kiln: 'Clay is fired into bricks here.',
    smithy: 'Ore is smelted into iron here, and iron forged into tools that last: almost twice as fast as bare hands, for about three hundred uses.'};
  if (MADE[d.kind] && d.done) out.push(el('h3', '', 'What is made here'), el('p', '', MADE[d.kind]));
  const OUT = {jetty: 'Whoever fishes within five tiles of it catches three at a time instead of two, and brings home twice the load.',      // the outposts: out where the land gives most
    lodge: 'Whoever cuts wood within five tiles of it cuts two at a stroke instead of one, and brings home twice the load.', quarry: 'Whoever breaks stone within five tiles of it breaks two at a stroke instead of one, and brings home twice the load.'};
  if (OUT[d.kind]) out.push(el('h3', '', 'An outpost'), el('p', '', (d.done ? '' : 'Once it stands: ') + OUT[d.kind] + ' It lies out on the land, and the wall is not drawn round it.'));
  if (d.at_work && d.at_work.length) out.push(el('div', 'chips', el('span', 'muted', 'at work here'), ...d.at_work.map(id => chip(id))));
  const top = mine.card.body.scrollTop;
  mine.card.body.replaceChildren(...out);
  mine.card.body.scrollTop = top;
}
bus.on('frame', () => { if (me && cardOn('left') === me.card && (A.cur.t % 3 === 0 || !A.live)) refresh(); });
