/* Being one of them: whoever watches the town leads one of its inhabitants. A bar above the time ribbon says what she
   or he is at and, whenever there is nothing to do, what could be done now: the world's own list, the one a model
   reads. A click in the picture offers what can be done with what was clicked (talk with her, cut this tree, work on
   that site, walk here). The body stays the inhabitant's own: hunger, sleep and cold apply, led or not. Whoever goes
   away (the page closed, nothing chosen for a while) finds the inhabitant going on by itself, in character. */
import { A, $, el, bus, get, post, cap, pretty, kindWord } from './util.js';
import { icon } from './icons.js';
import { face, botOf } from './faces.js';
import { clicks, lookAt, inset } from './world.js';

const GROUPS = {eat: ['berry', 'Eat'], sleep: ['moon', 'Sleep'], food: ['food', 'Find food'], wood: ['wood', 'Cut wood'], stone: ['stone', 'Break stone'], material: ['reeds', 'Fetch materials'], company: ['chat', 'Company'], family: ['heart', 'Family'],
  field: ['sprout', 'Fields'], work: ['hammer', 'Work on a site'], build: ['home', 'Build'], home: ['home', 'Home'], make: ['hammer', 'Make'], store: ['box', 'The store'], explore: ['compass', 'Look around'],
  place: ['compass', 'Places'], idle: ['wait', 'Do nothing'], attend: ['flag', 'The assembly'], sheep: ['sheep', 'Sheep'], pave: ['stone', 'Pave'], give: ['heart', 'Give'], watch: ['eye', 'Keep watch']};
const DOING = {gather: 'gathering', rest: 'resting', eat: 'eating', idle: 'standing about', talk: 'talking', help: 'working on a site', found: 'marking out a site', make: 'making something', store: 'at the store',
  take: 'at the store', farm: 'in the fields', explore: 'looking around', outing: 'on an outing', attend: 'at the assembly', pave: 'paving', raise: 'with the family', give: 'giving', watch: 'keeping watch', herd: 'herding', shear: 'shearing'};
let me = null, timer = null;

const bar = () => {
  let b = $('playbar');
  if (!b) {
    b = el('section', 'panel playbar'); b.id = 'playbar'; $('hud').append(b);
    if (window.ResizeObserver) new ResizeObserver(() => { inset.bar = b.offsetHeight; }).observe(b);      // the camera looks at the middle of what the bar leaves free: whoever is led is not hidden behind it
  }
  return b;
};
const say = text => bus.emit('notice', {kind: 'tale', ic: 'walk', text});

async function refresh() {
  if (!me) return;
  const d = await get(`/api/options?bot=${me.bot}`).catch(() => null);
  if (!me || !d) return;
  if (!d.bot) { stop(true); return say('The one you led is no longer here.'); }
  me.data = d;
  if (me.near && me.near.t && d.t - me.near.t > 30) me.near = null;      // (what was clicked a while ago is no longer what stands there)
  draw();
}

function choose(o, spot) {
  if (!me) return;
  post('/api/play', {bot: me.bot, intent: o.id, ...(spot ? {spot} : {})}).then(r => { if (r.error) say(r.error); });
  me.open = null; me.near = null; me.wait = Date.now();
  draw(); setTimeout(refresh, 700);
}

function draw() {
  const b = bar(), d = me.data, who = botOf(me.bot), name = pretty(me.bot);
  b.hidden = false;
  const head = el('div', 'play-head', who ? face(who, 'mini') : null, el('b', '', `You lead ${name}`));
  const hand = el('button', 'btn small', icon('close', 14), el('span', 'label', 'Hand back')); hand.type = 'button'; hand.title = `${name} goes on by ${who && who.sex === 'she' ? 'herself' : who && who.sex === 'he' ? 'himself' : 'itself'} again`; hand.onclick = () => stop();
  const rows = [el('div', 'play-top', head, el('span', 'play-doing'), hand)];
  const doing = rows[0].querySelector('.play-doing');
  if (!d) doing.textContent = '…';
  else if (d.away) {
    doing.textContent = 'goes on alone while you were away';
    const back = el('button', 'btn small go', 'Take over again'); back.type = 'button'; back.onclick = () => post('/api/play', {bot: me.bot}).then(() => setTimeout(refresh, 700));
    rows.push(el('div', 'play-opts', back));
  } else if (d.floor && d.floor.kind !== 'plea') {       // the town is gathered and waits a moment for them: a custom of their own, or their vote
    rows.push(floorRow(d.floor, name));
    doing.textContent = 'stands with the town';
  } else if (d.hand) {
    const H = d.hand, other = pretty(H.with);
    doing.textContent = `talks with ${other}`;
    const said = el('div', 'play-said', ...H.lines.slice(-4).map(([w, text]) => el('p', w === me.bot ? 'mine' : '', el('b', '', pretty(w) + ': '), text)));
    const q = el('input'), go = el('button', 'btn small go', 'Say'), end = el('button', 'btn small', H.lines.length ? 'End the talk' : 'Say nothing'), auto = el('button', 'btn small', `Let ${name} find the words`);
    q.type = 'text'; q.maxLength = 200; q.placeholder = H.waiting ? `${other} is answering…` : H.left > 0 ? `Say something to ${other}…` : 'That was your last word in this talk'; q.disabled = go.disabled = H.waiting || H.left <= 0;
    q.value = me.typed || ''; q.oninput = () => { me.typed = q.value; };
    const tell = body => post('/api/play', {bot: me.bot, ...body}).then(r => { if (r.error) say(r.error); setTimeout(refresh, 500); });
    const send = () => { const text = q.value.trim(); if (!text || go.disabled) return; me.typed = ''; go.disabled = q.disabled = true; tell({say: text}); };
    go.type = end.type = auto.type = 'button'; go.onclick = send; q.onkeydown = e => { if (e.key === 'Enter') send(); e.stopPropagation(); };
    end.onclick = () => tell({end: true}); auto.onclick = () => tell({auto: true});
    rows.push(said, el('div', 'play-say', q, go, end, H.lines.length ? null : auto));
    me.focus = !H.waiting && H.left > 0;
  } else if (d.talking) doing.textContent = 'is in a talk';
  else if (!d.free) doing.textContent = ['talk', 'give'].includes(d.doing.kind) && d.doing.moving ? `is walking over to ${pretty(d.doing.arg)}`
    : `is ${DOING[d.doing.kind] || d.doing.kind}${d.doing.moving ? ' (on the way)' : d.doing.left > 1 ? ` (${d.doing.left} more minutes)` : ''}`;
  else {
    doing.textContent = Date.now() - (me.wait || 0) < 1500 ? '…' : 'waits for you: what now?';
    const by = {};
    for (const o of d.options) (by[o.group] = by[o.group] || []).push(o);
    const groups = el('div', 'play-opts');
    for (const [g, list] of Object.entries(by)) {
      const [ic, label] = GROUPS[g] || ['star', cap(g)];
      const c = el('button', 'chip pgroup' + (me.open === g ? ' on' : ''), icon(ic, 14), list.length === 1 ? cap(list[0].short && g !== 'company' ? label : list[0].text) : `${label} (${list.length})`); c.type = 'button';
      c.title = list.length === 1 ? cap(list[0].text) : list.map(o => cap(o.text)).join('\n');
      c.onclick = () => { if (list.length === 1) choose(list[0]); else { me.open = me.open === g ? null : g; draw(); } };
      groups.append(c);
    }
    rows.push(groups);
    if (me.open && by[me.open]) rows.push(el('div', 'play-list', ...by[me.open].map(o => { const x = el('button', 'btn small', cap(o.short || o.text)); x.type = 'button'; x.title = cap(o.text); x.onclick = () => choose(o); return x; })));
  }
  if (me.near && d && d.free && !d.away) {       // what was clicked in the picture, and what can be done with it
    const N = me.near, acts = el('div', 'play-list');
    for (const [label, o, spot] of N.acts) { const x = el('button', 'btn small go', label); x.type = 'button'; x.onclick = () => choose(o, spot); acts.append(x); }
    rows.push(el('div', 'play-near', el('span', 'tiny', N.what + ':'), acts.children.length ? acts : el('span', 'tiny', N.none || 'nothing to do with it just now')));
  } else if (me.near && d && !d.free) rows.push(el('div', 'play-near', el('span', 'tiny', `${name} is busy: when ${who && who.sex === 'she' ? 'she' : who && who.sex === 'he' ? 'he' : 'it'} has finished, point again.`)));
  const had = document.activeElement && document.activeElement.closest && document.activeElement.closest('#playbar') && document.activeElement.tagName === 'INPUT';
  b.replaceChildren(...rows);
  const field = b.querySelector('.play-say input');
  if (field && !field.disabled && (had || me.focus === true)) { field.focus({preventScroll: true}); field.setSelectionRange(field.value.length, field.value.length); me.focus = false; }
}

/* What the assembly waits for from whoever watches: a custom in their own words, their vote, or (as a stranger) their plea. */
function floorRow(F, name) {
  const tell = body => post('/api/play', {bot: me ? me.bot : '', ...body}).then(r => { if (r.error) say(r.error); });
  const left = el('span', 'tiny', `${F.left} s`);
  if (F.kind === 'vote') {
    const yes = el('button', 'btn small go', 'For'), no = el('button', 'btn small', 'Against'); yes.type = no.type = 'button';
    yes.onclick = () => { tell({vote: true}); yes.disabled = no.disabled = true; }; no.onclick = () => { tell({vote: false}); yes.disabled = no.disabled = true; };
    return el('div', 'play-floor', el('p', '', el('b', '', `${F.by || 'Someone'} puts to the town: `), `“${F.text}”`), el('div', 'play-say', el('span', 'tiny', `${name}’s voice is yours:`), yes, no, left));
  }
  const q = el('input'), go = el('button', 'btn small go', F.kind === 'plea' ? 'Say it' : 'Propose'); q.type = 'text'; q.maxLength = F.kind === 'plea' ? 200 : 140; go.type = 'button';
  q.placeholder = F.kind === 'plea' ? 'Say why you would like to stay…' : 'A custom in your own words: “We …” (or wait, and one of them proposes)';
  q.value = meTyped.floor || ''; q.oninput = () => { meTyped.floor = q.value; };
  const send = () => { const text = q.value.trim(); if (!text) return; meTyped.floor = ''; q.disabled = go.disabled = true; tell(F.kind === 'plea' ? {plea: text} : {propose: text}); };
  go.onclick = send; q.onkeydown = e => { if (e.key === 'Enter') send(); e.stopPropagation(); };
  return el('div', 'play-floor', el('p', '', el('b', '', F.kind === 'plea' ? 'The town is gathered and looks at you. ' : 'The town is gathered. '), F.kind === 'plea' ? 'What do you say?' : `${name} may speak first.`), el('div', 'play-say', q, go, left));
}
const meTyped = {floor: ''};

/* Coming to the town as someone new: a stranger of their making walks in from the edge of the land, waits by the fire,
   and asks the assembly in their own words whether to stay. Taken in, that one is theirs to lead. */
let guest = null, gtimer = null;
function comeForm() {
  const b = bar(); b.hidden = false;
  const name = el('input'), past = el('input'), she = el('button', 'btn small on', 'she'), he = el('button', 'btn small', 'he'), go = el('button', 'btn small go', 'Walk in'), no = el('button', 'btn small', 'Not now');
  let sex = 'she';
  name.type = past.type = 'text'; name.maxLength = 14; name.placeholder = 'A name'; past.maxLength = 120; past.placeholder = 'Where you come from, in a few words (or leave it to chance)';
  for (const x of [she, he, go, no]) x.type = 'button';
  she.onclick = () => { sex = 'she'; she.classList.add('on'); he.classList.remove('on'); }; he.onclick = () => { sex = 'he'; he.classList.add('on'); she.classList.remove('on'); };
  no.onclick = () => { b.hidden = true; };
  go.onclick = async () => {
    const r = await post('/api/play', {come: {name: name.value.trim(), sex, ...(past.value.trim() ? {past: past.value.trim()} : {})}}).catch(() => ({error: 'The town could not be reached.'}));
    if (r.error) return say(r.error);
    watchGuest();
  };
  for (const x of [name, past]) x.onkeydown = e => e.stopPropagation();
  b.replaceChildren(el('div', 'play-top', el('b', '', 'Come to the town as someone new'), el('span', 'play-doing', 'a stranger walks in, waits by the fire, and asks the assembly whether to stay')),
    el('div', 'play-say', name, el('div', 'seg', she, he), past), el('div', 'play-say', go, no));
  name.focus();
}
function watchGuest() {
  clearInterval(gtimer);
  const look = async () => {
    const d = await get('/api/options').catch(() => null);
    if (!d || me) return;
    if (d.bot) { clearInterval(gtimer); guest = null; say('The town has taken you in. From here on you lead the one you came as.'); return resume(); }
    if (!d.guest) { if (guest) { say(`The town said no: ${guest.name} walks on. You can lead one of them, or come again as someone else.`); const b = $('playbar'); if (b) b.hidden = true; } clearInterval(gtimer); guest = null; return; }
    guest = d.guest;
    const b = bar(); b.hidden = false;
    const rows = [el('div', 'play-top', el('b', '', `You are ${guest.name}, a stranger`), el('span', 'play-doing', guest.leaving ? 'walks on' : guest.here ? 'waits by the fire for the assembly, where you ask whether you may stay' : 'on the way to the town'))];
    if (d.floor && d.floor.kind === 'plea') { if (!b.querySelector('.play-floor input') || b.querySelector('.play-floor input').disabled) rows.push(floorRow(d.floor, guest.name)); else return; }
    b.replaceChildren(...rows);
  };
  gtimer = setInterval(look, 1500); look();
}
bus.on('come', () => { if (me) return say('Hand back the one you lead first.'); comeForm(); });

/* A click in the picture while someone is led: what the led one could do with what was clicked. true: the click is ours. */
function clicked(c) {
  if (!me || !me.data || !A.live) return false;
  if (c.bot === me.bot) return false;                       // (a click on oneself opens the card, as ever)
  const opts = me.data.options || [], acts = [], id = c.bot || c.building || c.place || '';
  let what = 'This spot', none = '';
  if (c.bot) {
    what = `With ${pretty(c.bot)}`;
    for (const o of opts) if (o.id.endsWith(':' + c.bot)) acts.push([o.id.startsWith('talk') ? 'Go and talk' : o.id.startsWith('give') ? 'Give food' : o.id.startsWith('raise') ? 'Raise a child together' : cap(o.short || o.text), o]);
    if (!acts.length) { acts.push(['Go and talk', {id: 'talk:' + c.bot}]); none = ''; }      // (not among the nearest few just now: the world says whether the two can still meet)
  } else if (c.building) {
    const bld = A.cur.buildings.find(x => x.id === c.building);
    what = bld ? cap(bld.name || kindWord(bld.kind)) : 'That building';
    for (const o of opts) if (o.id.endsWith(':' + c.building) || o.place === c.building || (bld && bld.kind === 'store' && o.group === 'store')) acts.push([cap(o.short || o.text), o]);
  } else if (c.place) {
    what = 'That place';
    for (const o of opts) if (o.id.endsWith(':' + c.place)) acts.push([cap(o.short || o.text), o]);
  } else {
    if (c.node) {
      what = cap({tree: 'this tree', boulder: 'this rock', berries: 'these berries', fish: 'this fishing spot', reeds: 'these reeds', clay: 'this clay', ore: 'this ore'}[c.node.kind] || 'this');
      const gives = {tree: 'wood', boulder: 'stone', berries: 'food', fish: 'food', reeds: 'reeds', clay: 'clay', ore: 'ore'}[c.node.kind];
      const o = opts.find(x => x.id === 'gather:' + gives);
      if (o && c.node.stock > 0) acts.push([{tree: 'Cut wood here', boulder: 'Break stone here', berries: 'Pick these', fish: 'Fish here', reeds: 'Cut these reeds', clay: 'Dig here', ore: 'Break ore here'}[c.node.kind] || 'Gather here', o, c.node.at]);
      else none = c.node.stock > 0 ? 'nothing to carry it in just now' : 'nothing left here';
    }
    if (!c.node) {                           // free ground: walk there, or build there (the world says whether something can stand on it)
      acts.push(['Walk here', {id: 'go'}, c.tile]);
      for (const o of opts) if (o.group === 'build' && !/bridge|jetty|lodge|quarry/.test(o.id)) acts.push([`Build ${/^[aeiou]/.test(o.id.split(':')[1]) ? 'an' : 'a'} ${kindWord(o.id.split(':')[1])} here`, o, c.tile]);
    }
  }
  me.near = {what, acts, none, t: me.data.t};
  if (id && !acts.length) me.near.none = 'nothing to do with it just now';
  draw();
  return true;
}

export async function start(bot) {
  const r = await post('/api/play', {bot}).catch(() => ({error: 'The town could not be reached.'}));
  if (r.error) return say(r.error);
  me = {bot, data: null, open: null, near: null};
  clicks.take = clicked;
  bus.emit('pick', {bot, show: true});
  bus.emit('leading', bot);
  clearInterval(timer); timer = setInterval(refresh, 1500);
  draw(); setTimeout(refresh, 600);
}
export function stop(quiet) {
  if (!me) return;
  if (!quiet) post('/api/play', {bot: ''});
  me = null; clicks.take = null; clearInterval(timer);
  const b = $('playbar'); if (b) b.hidden = true;
  bus.emit('leading', '');
}
export const leading = () => me ? me.bot : '';

/* When the page opens: is someone being led already (a reload, another window)? Then the bar is there again. */
export async function resume() {
  const d = await get('/api/options').catch(() => null);
  if (d && !d.bot && d.guest) return watchGuest();          // (they came as a stranger, and the town has not answered yet)
  if (!d || !d.bot) return;
  me = {bot: d.bot, data: d, open: null, near: null};
  clicks.take = clicked;
  bus.emit('leading', d.bot);
  clearInterval(timer); timer = setInterval(refresh, 1500);
  draw();
}
bus.on('lead', start);
bus.on('frame', () => { if (me && me.data && !A.live) { const b = $('playbar'); if (b) b.hidden = true; } else if (me) { const b = $('playbar'); if (b) b.hidden = false; } });
