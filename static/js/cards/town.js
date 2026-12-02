/* The town's card. Two tabs: Town (who lives where, what is put by, what stands, what the town has agreed on, how it
   grew, who stands out) and Progress (the stage it has reached, and the tree of what it has done and can do: progress.js). */
import { A, el, bus, get, post, kept, kindWord, aKind, cap, plural, when, pretty, list, whose, HOUSE } from '../util.js';
import { icon } from '../icons.js';
import { chip } from '../faces.js';
import { openCard, cardOn, tabs } from './base.js';
import { growth } from '../charts.js';
import { showProgress } from './progress.js';

let me = null, story = {day: -1, days: []};
const ICON = {shelter: 'bed', store: 'box', field: 'sprout', workshop: 'hammer', well: 'compass', meeting_place: 'chat', monument: 'star', weaver: 'cloak', kiln: 'bricks', smithy: 'iron', house: 'home', bridge: 'bridge', pen: 'sheep', jetty: 'bridge', lodge: 'wood', quarry: 'stone'};

/* When winter is, in a sentence: "Winter begins on day 22." or "It is winter now, until day 28." */
export function winter(day) {
  const sd = A.W.season_days || 7, seasons = A.W.seasons || ['spring', 'summer', 'autumn', 'winter'], n = seasons.length, turn = Math.floor(day / sd);
  const away = ((seasons.indexOf('winter') - (turn + (A.W.first_season || 0))) % n + n) % n;       // seasons until the next winter (0: it is winter)
  if (seasons.indexOf('winter') < 0) return '';
  return away ? `Winter begins on day ${(turn + away) * sd + 1}.` : `It is winter now, until day ${(turn + 1) * sd}.`;
}

/* `tab`: 'town' or 'progress'; without it, the one that was open last. */
export async function openTown(tab) {
  const on = cardOn('right');
  if (on && me && me.card === on && tab && me.tab !== tab) return me.to(tab);       // (it is open already: only the tab changes)
  const card = openCard('right', 'town', {title: A.W.name, ic: 'town', onClose: () => { if (me && me.card === card) me = null; }});
  const first = tab || (kept.get(':towntab') === 'progress' ? 'progress' : 'town'), pane = el('div', 'pane');
  const mine = me = {card, pane, sig: '', tab: first, live: A.live};
  kept.set(':towntab', first);
  const pick = key => { mine.tab = key; mine.sig = ''; kept.set(':towntab', key); card.body.scrollTop = 0; pane.replaceChildren(el('p', 'empty', '…')); refresh(); };
  const row = tabs([['town', 'Town'], ['progress', 'Progress']], first, pick);
  mine.to = key => { for (const b of row.children) if ((b.textContent === 'Progress') === (key === 'progress')) b.click(); };
  card.body.classList.add('tabbed');
  card.body.append(el('div', 'stick', row), pane);
  await refresh();
}
async function refresh() {
  const mine = me; if (!mine) return;
  if (mine.tab === 'progress') return showProgress(mine, () => me === mine && mine.tab === 'progress');
  const day = Math.floor(A.W.last / A.W.day);
  const [d, hist] = await Promise.all([get(`/api/town?t=${A.live ? 'live' : A.cur.t}`), story.day === day ? story : get('/api/history').then(h => (story = {day, days: h.days}))]);
  if (me !== mine || mine.tab !== 'town') return;
  const cur = A.cur, sig = JSON.stringify([d, cur.buildings.map(b => [b.id, b.done, b.name, b.p]), hist.days.length, A.live, cur.clock.day]);
  if (sig === mine.sig) return;
  mine.sig = sig;
  const B = id => cur.buildings.find(b => b.id === id), open = id => { const b = el('button', 'link', 'look'); b.type = 'button'; b.onclick = () => bus.emit('pick', {building: id, show: true}); return b; };
  const out = [];
  if (d.age_name) {                    // a camp, a village, a town, a city: and what stands between it and the next
    const nx = d.next_age, bits = nx ? [nx.people[0] < nx.people[1] ? `${nx.people[1]} inhabitants (it has ${nx.people[0]})` : null, nx.stands[0] < nx.stands[1] ? `${nx.stands[1]} things built (it has ${nx.stands[0]})` : null,
      ...nx.lacks.map(k => k === 'wall' ? 'a closed wall round it' : aKind(k))].filter(Boolean) : [];
    const more = el('button', 'link', 'What it has reached'); more.type = 'button'; more.onclick = () => mine.to('progress');
    out.push(el('p', 'bio', `${A.W.name} is ${/^[aeiou]/.test(d.age_name) ? 'an' : 'a'} ${d.age_name}.` + (nx ? (bits.length ? ` To be ${nx.a} it still needs ${list(bits)}.` : ` It is about to be ${nx.a}.`) : ''), ' ', more));
  }
  if (d.feast) out.push(el('p', 'bio', `Today is ${d.feast}: when the bell rings, the town comes together to eat, sing and be merry.`));
  out.push(el('h3', '', 'Who lives where'));
  for (const h of d.homes) {
    const b = h.id && B(h.id);
    const what = !h.id ? 'Under the open sky' : (b && b.name) || (b && b.kind === 'house' ? cap(whose(b) || 'a house') : 'A shelter');
    out.push(el('div', 'house', el('div', 'what', what, el('small', '', !h.id ? 'no bed yet' : b && b.kind === 'house' ? HOUSE[b.level] || 'a house' : plural(h.who.length, 'sleeper'))), el('div', 'chips', ...h.who.map(id => chip(id)))));
  }
  const C = d.camps;
  if (C && (C.circles.length || C.odds.length)) {
    out.push(el('h3', '', 'Who stands with whom'));
    for (const c of C.circles) out.push(el('div', 'house', el('div', 'what', c.length === 2 ? 'Two friends' : `A circle of ${c.length} friends`), el('div', 'chips', ...c.map(id => chip(id)))));
    for (const o of C.odds) out.push(el('div', 'house', el('div', 'what', icon('bolt', 15), ' At odds', el('small', '', o.why ? `${pretty(o.who)}: ${o.why}` : 'They can’t stand each other')), el('div', 'chips', chip(o.a), chip(o.b))));
    if (C.alone.length && C.circles.length) out.push(el('div', 'house', el('div', 'what', 'On their own'), el('div', 'chips', ...C.alone.map(id => chip(id)))));
  }
  if ((d.pairs || []).length) { out.push(el('h3', '', 'Pairs')); for (const [a, b] of d.pairs) out.push(el('div', 'chips', icon('heart', 15), chip(a), chip(b))); }
  if ((d.dreams || []).length) { out.push(el('h3', '', 'Dreams come true')); for (const x of d.dreams) out.push(el('div', 'house', el('div', 'what', cap(x.dream), el('small', '', `since ${when(x.t)}`)), el('div', 'chips', chip(x.bot)))); }
  out.push(el('h3', '', 'Put by'));
  const kinds = ['food', 'wood', 'stone', ...['reeds', 'clay', 'ore', 'wool', 'cloth', 'bricks', 'iron'].filter(r => d.goods[r] || d.carried[r])];
  const goods = kinds.map(r => el('span', 'chip', icon(r, 15), `${d.goods[r] || 0} ${r}`));
  out.push(cur.buildings.some(b => b.kind === 'store' && b.done) ? el('div', 'goods', ...goods, el('span', 'tiny', 'in the store')) : el('p', 'muted', 'The town has no store yet. Everyone keeps what they carry.'));
  out.push(el('div', 'goods', ...kinds.map(r => el('span', 'chip', icon(r, 15), `${d.carried[r] || 0} ${r}`)), el('span', 'tiny', 'carried')));
  if ((d.trades || []).length) {          // who the town knows for which work
    out.push(el('h3', '', 'Trades'));
    for (const tr of d.trades) out.push(el('div', 'house', el('div', 'what', icon('crown', 15), ' ', `The town’s ${tr.trade}`, el('small', '', `${tr.level}: ${tr.done} pieces of that work`)), el('div', 'chips', chip(tr.bot))));
  }
  const made = Object.entries(d.made || {}).filter(([k]) => !['cloth', 'bricks', 'iron'].includes(k));
  if (made.length) out.push(el('h3', '', 'Made so far'), el('div', 'goods', ...made.map(([k, n]) => el('span', 'chip', icon(/cloak|hat|scarf/.test(k) ? 'cloak' : 'hammer', 15), `${n} × ${k}`))));
  out.push(el('h3', '', 'What stands'));
  const built = cur.buildings.filter(b => b.kind !== 'field'), fields = cur.buildings.filter(b => b.kind === 'field');
  if (!built.length && !fields.length) out.push(el('p', 'muted', 'Nothing yet: the town is only beginning.'));
  for (const b of built) out.push(el('div', 'house', el('div', 'what', icon(ICON[b.kind] || 'home', 16), ' ', b.name || cap(whose(b) || kindWord(b.kind)),
    el('small', '', !b.done ? `being built, ${Math.round(b.p * 100)}%` : b.kind === 'house' ? (HOUSE[b.level] || 'a house') + (b.up ? `, being raised: ${Math.round(b.up.p * 100)}%` : '') : kindWord(b.kind))), b.by ? chip(b.by) : null, open(b.id)));
  if (d.wall) {                        // the wall round it all: how far it is
    const W = d.wall, fill = el('b'); fill.style.width = `${W.done / W.parts * 100}%`; fill.style.background = 'var(--sun)';
    out.push(el('div', 'house', el('div', 'what', icon('wall', 16), ' ', W.closed ? 'The town wall, closed' : 'The town wall, being built',
      el('small', '', W.closed ? `${plural(W.gates, 'gate')}, ${plural(W.towers, 'tower')}: no storm undoes what is built behind it` : `${W.done} of its ${W.parts} parts stand (${plural(W.gates, 'gate')}, ${plural(W.towers, 'tower')})`)), W.by ? chip(W.by) : null),
      W.closed ? null : el('div', 'need', icon('wall', 18), el('div', 'meter', fill), el('span', '', `marked out on ${when(W.t)}`)));
  }
  if (d.paved) out.push(el('p', 'muted', `${plural(d.paved, 'stretch')}${d.paved === 1 ? '' : 'es'} of its ways ${d.paved === 1 ? 'is' : 'are'} paved with stone.`.replace('stretchs', 'stretch')));
  if (fields.length) out.push(el('p', 'muted', `${plural(fields.filter(f => f.done).length, 'field')}` + (fields.some(f => !f.done) ? `, and ${plural(fields.filter(f => !f.done).length, 'more')} being laid out` : '') + (fields.some(f => f.ready) ? `; ${fields.filter(f => f.ready).length} ripe` : '') + '.'));
  if (d.land) {                        // the land round it: how much of it anyone has looked around in, and the places found out there
    const G = d.land, fill = el('b'); fill.style.width = `${G.seen / Math.max(1, G.parts) * 100}%`; fill.style.background = 'var(--leaf)';
    out.push(el('h3', '', 'The land round it'));
    out.push(el('div', 'need', icon('compass', 18), el('div', 'meter', fill), el('span', '', G.seen >= G.parts ? 'all of it has been looked at' : `${G.seen} of its ${G.parts} parts have been looked at`)));
    for (const q of G.places) {
      const go = el('button', 'link', 'look'); go.type = 'button'; go.onclick = () => bus.emit('pick', {place: q.id, show: true});
      out.push(el('div', 'house', el('div', 'what', icon('compass', 16), ' ', q.name || cap(`the ${q.word}`), el('small', '', `${q.name ? `the ${q.word}, ` : ''}${q.way ? `to the ${q.way}` : 'close by'}, found on ${when(q.t)}`)), chip(q.by), go));
    }
    const left = G.there - G.places.length;
    out.push(el('p', 'muted', !G.places.length ? 'Nobody has found anything out there yet. Whoever walks off to look around where nobody has looked may.'
      : left > 0 ? `There is more out there that nobody has found: ${left === 1 ? 'one place' : left + ' places'}.` : 'Every place this land has is known now.'));
  }
  if (d.flock || d.wolves !== 'none' || d.trader || (d.guests || []).length || (d.newcomers || []).length) {      // what lives beside them, and who comes by
    out.push(el('h3', '', 'Beside them, and from elsewhere'));
    if (d.flock && (d.flock.penned || d.flock.wild)) out.push(el('p', '', icon('sheep', 15), ' ', d.flock.penned ? `${d.flock.penned} sheep in the pen` + (d.flock.wild ? `, ${d.flock.wild} more on the far meadows.` : '.')
      : `${plural(d.flock.wild, 'wild sheep').replace('sheeps', 'sheep')} on the far meadows. With a pen (a weaver first), they can be herded home.`));
    if (d.wolves !== 'none') out.push(el('p', d.wolves_about ? '' : 'muted', icon('wolf', 15), ' ', d.wolves_about ? 'Wolves are about tonight.' : `On winter nights wolves may come (${d.wolves}). ${winter(cur.clock.day)} A roof, company, the fire and a closed wall keep them off; a watch at a tower turns them back.`));
    for (const g of d.guests || []) out.push(el('div', 'house', el('div', 'what', icon(g.guest === 'trader' ? 'pack' : 'walk', 15), ' ', g.guest === 'trader' ? 'The trader is in town' : 'A stranger asks to stay',
      el('small', '', g.here ? (g.guest === 'trader' ? 'at the store' : 'waits by the fire for the assembly') : 'on the way')), el('div', 'chips', chip(g.id, g.name))));
    if (d.trader && !(d.guests || []).some(g => g.guest === 'trader')) out.push(el('p', 'muted', icon('pack', 15), ' ', `${d.trader.name}, the trader, comes by every few days` + (d.trader.left != null ? `: last on ${when(d.trader.left)}.` : '.')));
    if ((d.newcomers || []).length) out.push(el('div', 'house', el('div', 'what', 'Came as strangers, and were taken in'), el('div', 'chips', ...d.newcomers.map(n => chip(n.bot)))));
  }
  out.push(el('h3', '', 'Customs'));
  const laws = d.laws || [];               // the ones that count: what each changes, since when, and who proposed it
  for (const c of laws) {
    const day = c.key === 'restday' && c.next != null ? (c.next === cur.clock.day ? ' Today is that day.' : ` The next one is day ${c.next + 1}.`) : '';
    out.push(el('div', 'custom law', icon(c.look ? 'star' : 'scroll', 18), el('div', '', `“${c.text}”`, el('small', '', `${c.does}${day} Kept since ${when(c.t).split(',')[0]}.`)), A.names[c.by] ? chip(c.by) : null));
  }
  for (const c of d.customs) out.push(el('div', 'custom', icon('scroll', 18), c));
  if (!laws.length && !d.customs.length) out.push(el('p', 'muted', 'None yet. When the bell rings the town gathers, and someone may propose one.'));
  else if (laws.length) out.push(el('p', 'tiny', 'A custom with its effect written under it changes how the town lives or looks. After five days it can be put to the vote again.'));
  const film = el('button', 'btn small', icon('film', 15), el('span', 'label', 'Watch it as a film')); film.type = 'button'; film.title = 'Its whole past in a minute or two: buildings appear, trails wear in, seasons pass'; film.onclick = () => bus.emit('film');
  out.push(el('h3', '', 'The town so far'), el('p', '', film), ...growth(hist.days));
  if (d.records.length) {
    out.push(el('h3', '', 'Who stands out'));
    for (const r of d.records) out.push(el('div', 'house', el('div', 'what', cap(r.what), el('small', '', r.text)), el('div', 'chips', chip(r.bot), r.other ? chip(r.other) : null)));
  }
  if (d.fish && d.fish.best && A.names[d.fish.by]) out.push(el('p', 'muted', `The biggest fish anyone here has seen: ${d.fish.best} cm, caught by ${A.names[d.fish.by]}.`));
  if (d.gone.length) { out.push(el('h3', '', d.graves ? 'In the graveyard' : 'In memory')); for (const g of d.gone.slice(0, 12)) out.push(el('p', 'muted', `${g.name}, who lived ${plural(Math.floor((g.died - g.born) / A.W.day), 'day')} and died of ${g.why} on ${when(g.died)}.`)); }
  const top = mine.card.body.scrollTop, wasOpen = mine.pane.querySelector('details.table[open]');
  mine.pane.replaceChildren(...out);
  if (wasOpen) { const t = mine.pane.querySelector('details.table'); if (t) t.open = true; }
  mine.card.body.scrollTop = top;
}
bus.on('frame', () => {
  if (!me || cardOn('right') !== me.card) return;
  const turned = me.live !== A.live;         // from now into the past or back: shown at once (a town that stands still sends no further moment to wait for)
  me.live = A.live;
  if (turned || A.cur.t % (me.tab === 'progress' ? 15 : 5) === 0 || !A.live) refresh();
});
