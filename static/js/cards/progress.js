/* The Progress tab of the town's card: which stage the town has reached and what the next one asks for, and, branch by
   branch, the tree of what it has done, what it is at, what it could do now and what is still out of reach.
   Everything on it comes from /api/progress (town/progress.py), for now or for the moment of the past that is shown. */
import { A, el, bus, get, cap, kept } from '../util.js';
import { icon } from '../icons.js';
import { chip } from '../faces.js';

const BRANCH = {homes: 'home', food: 'food', making: 'hammer', works: 'flag', together: 'heart', sky: 'star', hard: 'fever', kin: 'rings', ours: 'picture', land: 'compass', trades: 'crown'};
const TOKEN = {done: ['check', 'Reached'], doing: ['hammer', 'Under way'], open: ['plus', 'Possible now'], locked: ['lock', 'Not yet possible']};
const dayOf = t => Math.floor(t / A.W.day) + 1;
const folded = new Set((() => { try { return JSON.parse(kept.get(':progfold') || '[]'); } catch (e) { return []; } })());      // the branches the viewer has folded away
const bar = (p, tone = 'leaf') => { const fill = el('b'); fill.style.width = `${Math.max(0, Math.min(1, p)) * 100}%`; fill.style.background = `var(--${tone})`; return el('div', 'meter', fill); };
const link = (label, title, fn) => { const b = el('button', 'link', label); b.type = 'button'; b.title = title; b.onclick = fn; return b; };

/* What a click on "look" or on a day does: the camera goes there now, or the past is played from that moment. */
function look(n) {
  const L = n.look || {};
  if (L.pos) bus.emit('lookat', {pos: L.pos}); else bus.emit('pick', {...L, show: true});
}
function moment(t, n) {
  const L = n.look || {};
  bus.emit('moment', L.building || L.place || L.pos ? {t, ...L, bot: undefined} : {t, bot: n.by || L.bot});
}

/* The stages on one line: camp, village, town, city; reached ones with their day, the one it is now, the next. */
function stages(d) {
  const row = el('ol', 'stages');
  for (const s of d.stages) {
    const li = el('li', s.state + (s.now ? ' at' : ''), el('span', 'dot', s.state === 'done' ? icon('check', 13) : null), el('b', '', s.name),
      el('small', '', s.state === 'done' && s.t != null ? `day ${dayOf(s.t)}` : s.state === 'next' ? 'next' : ''));
    li.title = s.state === 'done' ? `${cap(s.a)} since day ${s.t != null ? dayOf(s.t) : '?'}` : s.asks.length ? `${cap(s.a)} asks for ${s.asks.join(', ')}` : cap(s.a);
    if (s.state === 'done' && s.t != null && s.t > A.W.first) { li.classList.add('goes'); li.tabIndex = 0; li.setAttribute('role', 'button'); li.onclick = () => bus.emit('moment', {t: s.t}); li.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); li.onclick(); } }; }
    row.append(li);
  }
  const now = d.stages.find(s => s.now), out = [row], nx = d.next;
  if (!nx) out.push(el('p', 'stage-says', `${A.W.name} is ${now ? now.a : 'a town'}`, now && now.t != null && now.t > A.W.first ? ` since day ${dayOf(now.t)}` : '', ': the last stage there is.'));
  else {
    out.push(el('p', 'stage-says', `${A.W.name} is ${now ? now.a : 'a camp'}. To be ${nx.a} it needs:`));
    const need = (label, [has, wants]) => el('div', 'pask' + (has >= wants ? ' met' : ''), el('span', 'tick', icon(has >= wants ? 'check' : 'wait', 14)), el('span', 'what', `${wants} ${label}`), bar(has / Math.max(1, wants), has >= wants ? 'leaf' : 'sun'), el('span', 'has', `${Math.min(has, wants)} of ${wants}`));
    if (nx.people[1]) out.push(need('inhabitants', nx.people));
    if (nx.stands[1]) out.push(need('things built', nx.stands));
    if (nx.has.length) out.push(el('div', 'has-row', ...nx.has.map(h => el('span', 'chip' + (h.done ? ' met' : ' lacks'), icon(h.done ? 'check' : 'wait', 14), h.name))));
    const later = d.stages.filter(s => s.state === 'later');
    for (const s of later) out.push(el('p', 'tiny', `${cap(s.a)} asks for ${s.asks.join(', ')}.`));
  }
  return el('div', 'stagebox', ...out);
}

/* One entry of the tree. */
function entry(n) {
  const [ic, word] = TOKEN[n.state];
  const token = el('span', `ptoken ${n.state}`, icon(ic, 14)); token.title = word;
  if (n.state === 'doing' && n.p != null) token.style.setProperty('--p', `${Math.round(n.p * 100)}%`);
  const head = el('div', 'pname', el('b', '', cap(n.name)), n.count ? el('span', 'pcount', n.count) : null);
  const meta = [];
  if (n.t != null) meta.push(n.t > A.W.first ? link(`day ${dayOf(n.t)}`, 'Go to this moment: the past, played from there', () => moment(n.t, n)) : el('span', '', 'from the first day'));
  if (n.by) meta.push(chip(n.by));
  if (n.look) meta.push(link('look', 'The camera goes there', () => look(n)));
  const box = el('div', 'pbody', head);
  if (meta.length) box.append(el('div', 'pmeta', ...meta));
  if (n.state === 'doing' && n.p != null) box.append(el('div', 'pbar', bar(n.p, 'sun'), el('span', '', `${Math.round(n.p * 100)}%`)));
  if ((n.needs || []).length) box.append(el('div', 'pneeds', icon('lock', 12), ' needs ', n.needs.join(', ')));
  if (n.text) box.append(el('div', 'ptext', n.text));
  if ((n.items || []).length) {
    const more = el('details', 'pitems', el('summary', '', n.items.length === 1 ? 'show it' : `show all ${n.items.length}`));
    for (const it of n.items) more.append(el('div', 'pitem', el('div', '', it.text ? `“${it.text}”`.replace(/^“(the [A-Z][^:]*): /, '$1: “') : '', it.sub ? el('small', '', it.sub) : null),
      el('div', 'pmeta', it.t != null ? link(`day ${dayOf(it.t)}`, 'Go to this moment', () => bus.emit('moment', it.by ? {t: it.t, bot: it.by} : {t: it.t})) : null, it.by ? chip(it.by) : null)));
    box.append(more);
  }
  return el('div', `pnode ${n.state}`, token, box);
}

/* The entries of a branch as a tree: each hangs under the nearest entry above it that is less deep. */
function tree(nodes) {
  const root = el('ul', 'ptree'), at = [root];
  let last = null, depth = 0;
  for (const n of nodes) {
    const d = Math.max(0, Math.min(n.depth || 0, depth + 1));
    if (d > at.length - 1 && last) { const ul = el('ul'); last.append(ul); at.push(ul); }
    at.length = Math.min(at.length, d + 1);
    const li = el('li', '', entry(n)); li.dataset.key = n.key;
    at[at.length - 1].append(li);
    last = li; depth = at.length - 1;
  }
  return root;
}

/* Fills the pane of the town's card. `mine`: {card, pane, sig}. */
export async function showProgress(mine, still) {
  const d = await get(`/api/progress?t=${A.live ? 'live' : A.cur.t}`);
  if (!still()) return;
  const sig = JSON.stringify([d.stages, d.next, d.branches, A.live, Object.keys(A.names).length]);
  if (sig === mine.sig) return;
  mine.sig = sig;
  const out = [];
  if (!A.live) out.push(el('p', 'tiny past-note', `As it stood on day ${dayOf(d.t)}.`));
  if (d.stages.length) out.push(stages(d));
  const jump = key => {                              // a press on a branch's chip: it is unfolded and brought to the top of the card
    const det = mine.pane.querySelector(`details.pbr[data-key="${key}"]`), body = mine.card.body;
    if (!det) return;
    det.open = true;
    body.scrollTop += det.getBoundingClientRect().top - body.getBoundingClientRect().top - 48;
  };
  const all = el('div', 'pask total', el('span', 'what', 'Reached'), bar(d.done / Math.max(1, d.of)), el('span', 'has', `${d.done} of ${d.of}`));
  const nav = el('div', 'pnav', ...d.branches.map(b => {
    const c = el('button', 'chip pjump' + (b.done >= b.of ? ' full' : ''), icon(BRANCH[b.key] || 'star', 14), `${b.done}/${b.of}`);
    c.type = 'button'; c.title = `${b.name}: ${b.done} of ${b.of} reached`; c.setAttribute('aria-label', c.title); c.onclick = () => jump(b.key);
    return c;
  }));
  out.push(all, nav, el('p', 'tiny plegend', ...Object.entries(TOKEN).map(([k, [ic, word]]) => el('span', 'lg', el('span', `ptoken ${k}`, icon(ic, 11)), word.toLowerCase()))));
  const open = new Set([...mine.pane.querySelectorAll('details.pitems[open]')].map(x => x.closest('li') && x.closest('li').dataset.key));
  for (const b of d.branches) {
    const det = el('details', 'pbr', el('summary', '', el('h3', 'pbranch', icon(BRANCH[b.key] || 'star', 15), ' ', b.name, el('span', 'pof', `${b.done} of ${b.of}`))), el('p', 'tiny pabout', b.about), tree(b.nodes));
    det.dataset.key = b.key; det.open = !folded.has(b.key);
    det.ontoggle = () => { if (det.open) folded.delete(b.key); else folded.add(b.key); kept.set(':progfold', JSON.stringify([...folded])); };
    out.push(det);
  }
  const top = mine.card.body.scrollTop;
  mine.pane.replaceChildren(...out);
  for (const li of mine.pane.querySelectorAll('.ptree li')) if (open.has(li.dataset.key)) { const x = li.querySelector(':scope > .pnode details.pitems'); if (x) x.open = true; }
  mine.card.body.scrollTop = top;
}
