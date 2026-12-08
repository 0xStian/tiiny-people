/* An inhabitant's card: who it is, how it is, what it is doing and has in mind; and behind tabs its nature, its
   diary, its talks, its friends, how it chose, and its life. */
import { hear, voice } from '../sound.js';
import { A, el, bus, get, post, kept, when, dayOf, doing, pretty, kindWord, aKind, intentText, KIND, KIND_ICON, plural, cap, list, pro, madeWord, TRADE, HOUSE, onlooker, GUEST } from '../util.js';
import { icon } from '../icons.js';
import { MOOD_TONE, MOOD_WORD } from '../creature.js';
import { face, chip, botOf } from '../faces.js';
import { openCard, closeCard, cardOn, tabs, gauge, fitCards } from './base.js';
import { leading, stop as stopLeading } from '../play.js';
import { cam, lookAt, PLACE, PLACE_A } from '../world.js';

let me = null;        // the card that is open: {id, card, data, tab, head, pane, face, sig, loaded, scroll, stick, slim, meet}
const TABS = [['about', 'About'], ['ask', 'Ask'], ['diary', 'Diary'], ['talks', 'Talks'], ['friends', 'Friends'], ['mind', 'Mind'], ['life', 'Life']];
/* "go to this moment": a little before it, the camera on this inhabitant, and the past played from there as it happened (past.js). */
const seekLink = t => { const b = el('button', 'link', 'go to this moment'); b.type = 'button'; b.title = 'The past, played from just before this moment, as it happened'; b.onclick = () => bus.emit('moment', {t, bot: me && me.id}); return b; };
const modelChip = m => m ? el('span', 'tiny', `written by ${m}`) : null;
/* What a model was told before it answered, fetched when it is asked for. Only the latest exchanges are kept. */
function told(bot, purposes, tick) {
  const d = el('details', 'more'), box = el('div', 'words', '…');
  d.append(el('summary', '', 'What the model was told'), box);
  d.addEventListener('toggle', async () => {
    if (!d.open || d.dataset.got) return;
    d.dataset.got = '1';
    const w = await get(`/api/ask?bot=${bot}&purpose=${purposes}&tick=${tick}`);
    box.textContent = w.prompt || 'These words are no longer kept: the world’s file holds the latest 3,000 exchanges.';
  });
  return d;
}

export async function openCharacter(id) {
  if (me && me.id === id && cardOn('left') === me.card) return;
  const tab = me ? me.tab : 'about';
  me = null;                         // the card that is open makes way for this one: that is no letting go of anyone (it used to unpick the new one)
  const card = openCard('left', 'bot:' + id, {plain: true, onClose: () => { if (me && me.card === card) { me = null; bus.emit('unpick'); } }});
  /* The card is one column that scrolls as a whole: who it is and how it is, then the tabs, then what the open tab
     holds. The tabs stay at the top when the head has scrolled away, with a slim line that says whose card it is: so
     what a tab holds can have the card's whole height (it used to get what the head left it: nothing, on a small
     screen). A click on a tab brings it there at once. */
  me = {id, card, tab, data: null, sig: '', loaded: {}, head: el('div', 'head'), pane: el('div', 'pane'), face: null, meet: el('div', 'meet'),
    scroll: el('div', 'card-scroll'), stick: el('div', 'stick'), slim: el('div', 'slim')};
  card.body.remove();
  card.el.classList.add('inhabitant');
  card.el.classList.toggle('big', kept.get(':bigcard') === '1');
  me.tabs = tabs(onlooker() ? TABS.filter(t => t[0] !== 'ask') : TABS, tab, key => { me.tab = key; pane(true); });      // (asking and dreams are for the computer that runs the town)
  me.stick.append(me.slim, me.tabs);
  me.scroll.append(me.head, me.stick, me.pane);
  card.el.append(me.scroll);
  const mine = me;
  me.scroll.addEventListener('scroll', () => mine.stick.classList.toggle('stuck', mine.scroll.scrollTop >= mine.head.offsetHeight - 2), {passive: true});
  fitCards();
  await refresh();
}
/* Makes the card wider (and back): more of a diary or a talk on a line. The page remembers it. */
function bigger() {
  const b = el('button', 'btn round small', icon(me && me.card.el.classList.contains('big') ? 'narrower' : 'wider', 15)); b.type = 'button';
  const say = () => { const on = me.card.el.classList.contains('big'); b.title = on ? 'Make the card narrower again' : 'Make the card wider: more to read'; b.setAttribute('aria-label', b.title); b.setAttribute('aria-pressed', on); };
  b.onclick = () => { const on = me.card.el.classList.toggle('big'); kept.set(':bigcard', on ? '1' : '0'); fitCards(); fit(); head(); };
  say();
  return b;
}
/* What a tab holds is at least as tall as the card has room for, so that the tabs can always come to the top. */
function fit() { if (me) me.pane.style.minHeight = `${Math.max(0, me.scroll.clientHeight - me.stick.offsetHeight)}px`; }
addEventListener('resize', fit);
/* To the open tab: the tabs at the top of the card, its text below them. */
function toTab() { if (me) me.scroll.scrollTo({top: me.head.offsetHeight, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'}); }
export const characterOpen = () => me && me.id;

async function refresh() {
  const mine = me; if (!mine) return;
  const data = await get(`/api/bot?id=${mine.id}&t=${A.live ? 'live' : A.cur.t}`);
  if (me !== mine) return;
  if (data.gone) return gone(data.gone);
  if (data.away) return away(data.away);
  if (!data.id) return closeCard('left');
  mine.data = data;
  head(); meet(); fit(); pane(false);
}

/* Meeting them (the tab "Ask"): a question to this inhabitant, answered as she or he would (the Tiiny's chat model
   writes it, from who she or he is, how the day went and what she or he remembers); and a dream to send, one a world
   day for the whole town. Built once for a card, so that what is being typed stays while the card around it is drawn
   anew. What was asked and answered is kept in this browser only: the town knows nothing of it. */
const asked = id => { try { return JSON.parse(kept.get(`.asked.${A.W.name}.${id}`) || '[]'); } catch (e) { return []; } };
const keep = (id, list) => kept.set(`.asked.${A.W.name}.${id}`, JSON.stringify(list.slice(-12)));
function meet() {
  const d = me.data, box = me.meet, w = pro(d.sex);
  const can = A.live && !d.guest;
  box.classList.toggle('off', !can);
  if (!box.dataset.built) {
    box.dataset.built = '1';
    const said = el('div', 'answers'), q = el('input'), go = el('button', 'btn small', 'Ask'), note = el('p', 'tiny');
    q.type = 'text'; q.maxLength = 200; q.setAttribute('aria-label', `A question for ${d.name}`);
    const show = () => { const all = asked(d.id);        // everything asked so far, the latest first
      said.replaceChildren(...(all.length ? all.slice().reverse().flatMap(x => [el('p', 'meet-q', x.q), el('p', 'meet-a', x.a)])
        : [el('p', 'muted', `Nothing asked yet. ${d.name} answers as ${w.he} is: from what ${w.he} knows, how ${w.his} day went, and what ${w.he} remembers.`)])); };
    const ask = async () => {
      const text = q.value.trim();
      if (!text || go.disabled) return;
      go.disabled = true; note.textContent = `${d.name} thinks…`;
      const r = await post('/api/answer', {bot: d.id, question: text}).catch(() => ({error: 'The town could not be reached.'}));
      go.disabled = false;
      if (!me || me.id !== d.id) return;
      if (r.error || !r.text) { note.textContent = r.error || `${d.name} found no words.`; return; }
      note.textContent = ''; q.value = '';
      keep(d.id, asked(d.id).concat([{q: text, a: r.text, t: A.cur.t}])); show();
      if (r.voice) voice({id: d.id, voice: r.voice, said_to: 'you'}, 'own', 1);
    };
    go.type = 'button'; go.onclick = ask; q.onkeydown = e => { if (e.key === 'Enter') ask(); e.stopPropagation(); };
    const dream = el('input'), send = el('button', 'btn small', 'Send'), dnote = el('p', 'tiny');
    dream.type = 'text'; dream.maxLength = 160; dream.setAttribute('aria-label', `A dream for ${d.name}`);
    const give = async () => {
      const text = dream.value.trim();
      if (!text || send.disabled) return;
      send.disabled = true;
      const r = await post('/api/dream', {bot: d.id, text}).catch(() => ({error: 'The town could not be reached.'}));
      send.disabled = false;
      if (!me || me.id !== d.id) return;
      dnote.textContent = r.error || `Sent. ${d.name} will find it on ${w.his} mind, and it stands before whatever ${w.he} plans next.`;
      if (!r.error) dream.value = '';
    };
    send.type = 'button'; send.onclick = give; dream.onkeydown = e => { if (e.key === 'Enter') give(); e.stopPropagation(); };
    const more = el('div', 'dreams');
    more.append(el('h3', '', 'Send a dream'), el('p', 'tiny', `One sentence, once a world day for the whole town. ${d.name} finds it on ${w.his} mind, and it stands before whatever ${w.he} plans next.`), el('div', 'row', dream, send), dnote);
    const off = el('p', 'muted off-note', 'Asking and dreams are for the town as it is now. Go back to now (the button at the bottom left) to ask.');
    box.append(off, el('div', 'row', q, go), note, said, more);
    Object.assign(box, {q, dream, more, dnote, show, off});
    show();
  }
  box.off.textContent = d.guest ? `${d.name} is not of the town: there is nothing to ask ${w.him} here.` : 'Asking and dreams are for the town as it is now. Go back to now (the button at the bottom left) to ask.';
  box.q.placeholder = A.S.thoughts ? `Ask ${d.name} something…` : 'Asking needs the Tiiny’s chat model';       // (a town that only chooses, or runs without a Tiiny, finds no words)
  box.q.disabled = !A.S.thoughts || !can;
  box.dream.placeholder = A.cur.dreamt ? 'The town has had its dream for today' : `A sentence ${d.name} dreams tonight…`;
  box.dream.disabled = !!A.cur.dreamt || d.stage === 'child' || !can;
  box.more.hidden = A.W.visions === false;
}
bus.on('frame', () => { if (me && (A.cur.t % 2 === 0 || !A.live)) refresh(); });

function gone(g) {
  const w = pro(g.sex), out = [];
  me.stick.hidden = true;
  me.head.replaceChildren(el('div', 'who', el('div', '', el('h2', '', g.name), el('p', 'sub', `lived ${plural(g.days, 'day')}, and died of ${g.why} on ${when(g.died)}`)), me.card.x));
  if (g.grave) { const show = el('button', 'link', 'show'); show.type = 'button'; show.onclick = () => lookAt({pos: g.grave}, 1.8); out.push(el('p', '', icon('feather', 17), ` ${w.He} lies in the town’s graveyard. `, show)); }
  if (g.bio) out.push(el('p', 'bio', g.bio));
  if (g.saga && g.saga.text) out.push(el('h3', '', `${w.His} story`), el('p', 'saga', g.saga.text), el('p', 'tiny', `As the chronicler told it on ${when(g.saga.t)}.`));
  const parents = (g.parents || []).map(p => chip(p, A.names[p]));
  if (parents.length) out.push(el('div', 'chips', el('span', 'muted', 'Child of'), ...parents));
  const k = (g.life || {}).deeds;
  if (k) {
    const tile = (n, label) => el('div', 'tile', el('b', '', String(n)), el('span', '', label));
    out.push(el('h3', '', `What ${w.he} did`), el('div', 'tiles', tile(k.wood, 'wood cut'), tile(k.stone, 'stone broken'), tile(k.food, 'food gathered'), tile(k.shifts, 'shifts of building'),
      tile(k.built, k.built === 1 ? 'building finished' : 'buildings finished'), tile(k.talks, 'talks'), tile(k.children, k.children === 1 ? 'child' : 'children')));
  }
  out.push(el('p', 'muted', `${g.name} is remembered by those who knew ${w.him}.`));
  me.pane.replaceChildren(...out);
}

/* Someone who came through and is no longer here: the trader between two visits, a stranger who walked on. */
function away(a) {
  const w = pro(a.sex), trader = a.guest === 'trader', passed = {bard: 'a wandering bard, gone on', peddler: 'a peddler, gone on', traveller: 'a traveller, gone on'}[a.guest];
  me.stick.hidden = true;
  me.head.replaceChildren(el('div', 'who', el('div', '', el('h2', '', a.name), el('p', 'sub', trader ? 'a trader, on the road' : passed || 'a stranger who walked on')), me.card.x));
  if (passed) { me.pane.replaceChildren(el('p', 'bio', `${a.name} came through the town, and went on on ${when(a.left)}.`)); return; }
  me.pane.replaceChildren(el('p', 'bio', trader ? `${a.name} goes from town to town with ${w.his} packs, and comes by here every few days. ${w.He} was last here on ${when(a.left)}` + (a.visits > 1 ? `, for the ${a.visits}${['th', 'st', 'nd', 'rd'][a.visits % 10 < 4 && Math.floor(a.visits / 10) % 10 !== 1 ? a.visits % 10 : 0]} time.` : '.')
    : `${a.name} came to the town as a stranger and asked whether ${w.he} might stay. ${w.He} walked on on ${when(a.left)}.`));
}

function head() {
  const d = me.data, b = botOf(d.id) || {...d, task: d.task && d.task.kind, arg: d.task ? d.task.arg : '', moving: d.task && d.task.moving, low: 80};
  if (!me.face) { me.face = face(b, 'big'); animate(); }
  me.face.className = `face big ${MOOD_TONE[d.mood] || ''}`;
  const tone = MOOD_TONE[d.mood] || 'good', [what, ic] = doing(b);
  const w = pro(d.sex);
  const sub = d.guest ? `${d.sex ? d.sex + ', ' : ''}${GUEST[d.guest] || 'from elsewhere'}`
    : `${d.sex ? d.sex + ', ' : ''}${d.stage}, ${plural(d.days, 'day')} old` + (d.parents.length ? `, child of ${list(d.parents.map(p => p.name))}` : '') + (d.came != null ? `, came as a stranger on day ${dayOf(d.came) + 1}` : '');
  const mood = el('span', `mood tone-${tone}`, icon(tone === 'good' ? 'heart' : 'info', 16), MOOD_WORD[d.mood] || d.mood);
  if (d.feel) mood.title = `${w.He} ${d.feel}.`;
  const show = el('button', 'link', cam.follow && A.selected === d.id ? 'following' : 'follow'); show.type = 'button';
  show.onclick = () => bus.emit('pick', {bot: d.id});
  me.stick.hidden = false;
  if (!me.tools) me.tools = el('div', 'tools', bigger(), me.card.x);
  const ask = el('button', 'link ask', `ask ${w.him} something`); ask.type = 'button';
  ask.onclick = () => { me.tabs.children[TABS.findIndex(t => t[0] === 'ask')].click(); setTimeout(() => { if (me && me.meet.q && !me.meet.q.disabled) me.meet.q.focus({preventScroll: true}); }, 400); };
  const kids = [el('div', 'who', me.face, el('div', '', el('h2', '', d.name, el('small', '', d.byname)), el('p', 'sub', sub), mood, d.feel ? el('span', 'tiny', ` · ${w.he} ${d.feel}`) : null,
    d.guest || onlooker() ? null : el('div', '', ask)), me.tools)];
  const slimSig = [d.name, what, ic, tone].join('|');
  if (me.slimSig !== slimSig) {      // whose card this is, for when the head has scrolled away: a face, the name, what it is doing, and the card's two buttons again
    me.slimSig = slimSig;
    const x = el('button', 'btn round small x', icon('close', 14)); x.type = 'button'; x.title = 'Close'; x.setAttribute('aria-label', 'Close'); x.onclick = me.card.close;
    const up = el('button', 'who-up', face(b, 'mini'), el('b', '', d.name)); up.type = 'button'; up.title = `Back to the top of ${d.name}’s card`;
    up.onclick = () => me.scroll.scrollTo({top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
    me.slim.replaceChildren(up, el('span', 'doing', icon(ic, 15), ' ', cap(what)), bigger(), x);
  }
  if (d.bio) kids.push(el('p', 'bio', d.bio));
  if (d.guest === 'trader') {          // someone from elsewhere: what it is to the town, what it brought, what it has to tell
    kids.push(el('p', 'bio', `${d.name} goes from town to town with ${w.his} packs, and comes by here every few days` + (d.visits > 1 ? `: ${w.he} has been here ${d.visits} times.` : '.')));
    if (d.swap) kids.push(el('div', 'carry', el('span', 'muted', 'Took from the store'), ...Object.entries(d.swap.took).map(([r, n]) => el('span', 'chip', icon(r, 15), `${n} ${r}`)),
      el('span', 'muted', 'and left'), ...Object.entries(d.swap.gave).map(([r, n]) => el('span', 'chip', icon(r, 15), `${n} ${r}`))));
    if (d.news) kids.push(el('div', 'plan', el('small', '', 'has news from elsewhere, for whoever comes to talk'), cap(d.news) + '.'));
  } else if (d.guest === 'bard') kids.push(el('p', 'bio', (d.past ? d.past + ' ' : '') + `Tonight ${w.he} sings of the town’s past by the fire, and in the morning ${w.he} goes on.`));
  else if (d.guest === 'peddler') kids.push(el('p', 'bio', (d.past ? d.past + ' ' : '') + `${w.He} has set up by the store with wares the town has never had.`));
  else if (d.guest === 'traveller') kids.push(el('p', 'bio', `${w.He} has come with a family of travellers, who ask the assembly whether they may stay.`));
  else if (d.guest) kids.push(el('p', 'bio', (d.past ? d.past + ' ' : '') + `${w.He} waits by the fire: when the bell rings, ${w.he} will ask the assembly whether ${w.he} may stay.`));
  else if (d.came != null && d.past && !d.bio) kids.push(el('p', 'bio', `${w.He} came to the town as a stranger and was taken in. ${d.past}`));
  if (d.heard) kids.push(el('div', 'plan', el('small', '', `heard from ${d.heard[2]}, the trader`), cap(d.heard[0]) + '.'));
  if (d.vision) kids.push(el('div', 'plan', el('small', '', 'a dream that is still with ' + w.him), d.vision));
  if (d.office) kids.push(el('p', 'dream office', icon('crown', 15), ` The town’s ${d.office.name}, chosen on ${when(d.office.t).split(',')[0]} for a season. ${d.office.does}`));
  if (d.believes) kids.push(el('p', 'dream believes', icon('star', 15), ' ' + {sure: `Is certain that ${d.watcher || 'someone'} watches over the town, and answers.`, yes: `Believes that ${d.watcher || 'someone'} watches over the town.`,
    wonders: 'Wonders whether someone watches over the town.', no: 'Thinks nobody watches over the town: rain is only rain.'}[d.believes]));
  if (d.dog) kids.push(el('p', 'dream', icon('heart', 15), d.dog.name ? ` Has a dog, ${d.dog.name}, that follows ${w.him} everywhere.` : ` A dog has taken to ${w.him}, and follows ${w.him} everywhere.`));
  if (d.dream && !d.guest) kids.push(el('p', 'dream', icon('star', 15), ` Longs ${d.dream}.`));
  if (d.ambition) kids.push(el('p', 'dream ambition', icon('flag', 15), ` Has set ${w.his} heart on this: to ${d.ambition.text}.`));      // (lives of their own)
  let lead = null;                          // be this one: its choices are yours from then on (play.js), until you hand it back
  if (A.live && !d.guest && d.stage !== 'child' && A.W.play && !onlooker()) {
    const mine = leading() === d.id;
    lead = el('button', 'link lead', mine ? 'hand back' : `lead ${w.him}`); lead.type = 'button';
    lead.title = mine ? `${d.name} goes on by ${w.himself || 'itself'} again` : `Be ${d.name}: you choose what ${w.he} does, by the bar at the bottom or by clicking in the picture`;
    lead.onclick = () => { if (mine) stopLeading(); else bus.emit('lead', d.id); setTimeout(head, 900); };
  }
  kids.push(el('div', 'now', icon(ic, 19), cap(what), show, lead));
  if (d.goal) kids.push(el('div', 'plan', el('small', '', 'has in mind'), d.goal));
  if (d.guest) return put(kids);        // (a guest's needs are its own affair)
  kids.push(el('div', 'gauges', gauge('berry', 'Fed', 100 - d.hunger, 'hungry'), gauge('moon', 'Rested', d.energy, 'tired'), gauge('chat', 'Company', d.social, 'lonely'), gauge('health', 'Health', d.health, 'weak')));
  const carry = el('div', 'carry', el('span', 'muted', 'Carries'));
  const pack = Object.entries(d.pack);
  if (pack.length) for (const [r, n] of pack) carry.append(el('span', 'chip', icon(r, 15), `${n} ${r}`)); else carry.append(el('span', 'chip', 'nothing'));
  if (d.carry_food) carry.title = `${w.His} arms hold ${d.carry} pieces of wood and stone (${d.load} now); food has a pouch of its own for ${d.carry_food} (${d.pack.food || 0} now).`;
  kids.push(carry);
  put(kids);
}
/* The head, drawn anew (it is, every other moment). Whoever is reading below it is not moved when it grows or shrinks by a line. */
function put(kids) {
  const was = me.head.offsetHeight, top = me.scroll.scrollTop;
  me.head.replaceChildren(...kids);
  const by = me.head.offsetHeight - was;
  if (by && top >= was - 2) me.scroll.scrollTop = top + by;
}

function animate() {            // the big portrait lives: it blinks, it talks, it sleeps
  const mine = me;
  const step = t => {
    if (me !== mine) return;      // the card is closed, or shows someone else now
    const b = botOf(mine.id);
    if (b) mine.face.redraw(b, t, {speaking: !!b.said && A.live});
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
const GROUP = {eat: 'eat', store: 'store', rest: 'sleep', talk: 'company', give: 'give', raise: 'family', help: 'work', farm: 'field', build: 'build', explore: 'explore', idle: 'idle', take: 'food',
  make: 'make', attend: 'attend', wall: 'work', pave: 'work', improve: 'home', move: 'home', herd: 'work', shear: 'work', watch: 'watch'};
/* The kind of thing a choice was, as the first question named it. */
const groupOf = intent => { const [k, arg] = String(intent).split(':'); return k === 'gather' ? (['reeds', 'clay', 'ore'].includes(arg) ? 'material' : arg) : k === 'build' && arg === 'house' ? 'home' : GROUP[k]; };

/* ---- the tabs ---- */
async function pane(fresh) {
  const mine = me, d = mine.data, tab = mine.tab;
  let data = d;
  if (fresh) toTab();                // a tab was pressed: it comes to the top of the card, and what it holds gets the card's height
  if (tab === 'diary' || tab === 'talks' || tab === 'mind' || tab === 'life') {
    const now = A.cur.t;
    if (fresh || !mine.loaded[tab] || now - mine.loaded[tab].t >= 15 || now < mine.loaded[tab].t) {
      if (fresh && !mine.loaded[tab]) mine.pane.replaceChildren(el('p', 'empty', '…'));
      mine.loaded[tab] = {t: now, data: await get(`/api/bot?id=${mine.id}&part=${tab}&t=${A.live ? 'live' : A.cur.t}`)};
      if (me !== mine || mine.tab !== tab) return;
    }
    data = mine.loaded[tab].data;
  }
  const sig = tab + JSON.stringify(tab === 'about' ? [d.nature, d.quirk, d.likes, d.parents, d.children, d.home, d.saga, d.ill, d.trade, d.promised, d.pair] : tab === 'friends' ? d.bonds : tab === 'ask' ? d.id : data);
  if (sig === mine.sig && !fresh) return;
  mine.sig = sig;
  mine.pane.replaceChildren(...PANES[tab](d, data));
}

const PANES = {
  ask() { return [me.meet]; },       // (built once, in meet(): what is being typed stays)
  about(d) {
    const out = [], w = pro(d.sex);
    if (d.ill) {                           // a fever: how far it has gone, who has sat with her or him, whether a remedy was given
      const fill = el('b'); fill.style.width = `${Math.round((1 - d.ill.left) * 100)}%`; fill.style.background = 'var(--leaf)';
      out.push(el('h3', '', 'A fever'), el('p', '', icon('fever', 15), ` Since ${when(d.ill.t)}` + (d.ill.other ? `, caught from ${pretty(d.ill.other)}` : d.ill.why === 'cold' ? ', after a cold night' : d.ill.why === 'hunger' ? ': hunger had weakened ' + w.him : d.ill.why === 'age' ? ': age weakens ' + w.him : '')
        + `. It passes with rest, best in a bed under a roof, and sooner with someone by ${w.his} side.` + (d.ill.remedy ? ' A remedy has halved what was left of it.' : '')),
        el('div', 'need', icon('health', 18), el('div', 'meter', fill), el('span', '', `${Math.round((1 - d.ill.left) * 100)}% of the way through`)));
      if ((d.ill.by || []).length) out.push(el('div', 'chips', el('span', 'muted', 'Sat with ' + w.him + ':'), ...d.ill.by.map(p => chip(p.id, p.name))));
    }
    if (d.saga && d.saga.text) out.push(el('h3', '', `${w.His} story so far`), el('p', 'saga', d.saga.text), el('p', 'tiny', `As the chronicler told it on ${when(d.saga.t)}.`));
    out.push(el('h3', '', 'Nature'));
    for (const [, v, low, high] of d.nature) {
      const dot = el('b'); dot.style.left = `${Math.round(v * 100)}%`;
      out.push(el('div', 'trait', el('span', v < 0.4 ? 'is' : '', low), el('i', '', dot), el('span', v > 0.6 ? 'is' : '', high)));
    }
    if (d.quirk) out.push(el('h3', '', `${w.His} ways`), el('div', 'chips', el('span', 'chip', icon('star', 15), cap(d.quirk)), el('span', 'chip', icon('heart', 15), `Loves ${d.likes}`),
      d.speech ? el('span', 'chip', icon('chat', 15), cap(d.speech)) : null));
    if ((d.tools || []).length || (d.wear || []).length) {      // what is hers or his: tools with how much use is left in them, clothes in their colours
      const things = el('div', 'chips');
      for (const tl of d.tools || []) {
        const fill = el('b'); fill.style.width = `${Math.round(100 * tl.left / tl.of)}%`;
        const c = el('span', `chip tool ${tl.tier}`, icon('hammer', 15), `${tl.tier} ${tl.kind}`, el('i', 'wearbar', fill));
        c.title = `${cap(tl.good)} ${tl.tier === 'iron' ? 'almost twice as fast' : 'a third faster'} with it. ${tl.left} of ${tl.of} uses left.`;
        things.append(c);
      }
      for (const g of d.wear || []) {
        const dot = el('i', 'dye'); dot.style.background = `hsl(${g.hue} 62% 46%)`;
        const c = el('span', 'chip', dot, g.kind); c.title = `It ${g.good}. Good for ${plural(g.days, 'more day')}.`;
        things.append(c);
      }
      out.push(el('h3', '', `${w.His} things`), things);
    }
    if ((d.skills || []).some(s => s.level)) {                  // what practice has made of her or him
      out.push(el('h3', '', `What ${w.he} is good at`), el('div', 'chips', ...d.skills.filter(s => s.level).map(s => {
        const c = el('span', 'chip', icon(s.known ? 'crown' : 'star', 15), s.known ? `the town’s ${s.trade}` : `${s.level} ${s.trade}`);
        c.title = `${cap(s.level)}: ${s.done} pieces of that work done.` + (s.known ? ' Nobody in the town has done more of it.' : '');
        return c;
      })));
    }
    if (A.S.voices && A.live) {            // how she or he sounds, and another voice if this one doesn't suit
      const play = el('button', 'btn small', icon('sound', 14), `Hear ${w.his} voice`), other = el('button', 'link', 'Another voice'); play.type = other.type = 'button';
      let now = null;                      // the sample that is playing
      const sound = () => { if (now) now.pause(); const a = now = new Audio(`/api/voice?bot=${d.id}&sample=1&at=${Date.now()}`); play.classList.add('on'); a.onended = a.onerror = () => { if (now === a) play.classList.remove('on'); }; a.play().catch(() => play.classList.remove('on')); };
      play.onclick = sound;
      other.onclick = async () => { other.disabled = true; await post('/api/voice/new', {bot: d.id}); other.disabled = false; sound(); };
      other.title = `${w.He} gets another voice, and keeps that one from now on`;
      out.push(el('div', 'chips voicing', play, onlooker() ? null : other));
    }
    if (d.dream_far) {                     // what she or he longs for, and how far it has come true
      const [share, words] = d.dream_far, fill = el('b'); fill.style.width = `${Math.round(share * 100)}%`; fill.style.background = d.came_true != null ? 'var(--leaf)' : 'var(--sun)';
      out.push(el('h3', '', d.came_true != null ? `${w.His} dream has come true` : `What ${w.he} longs for`), el('p', '', icon('star', 15), ` ${cap(d.dream)}.`),
        el('div', 'need', icon(d.came_true != null ? 'check' : 'star', 18), el('div', 'meter', fill), el('span', '', d.came_true != null ? `it came true on ${when(d.came_true)}` : words)));
    }
    if (d.ambition || (d.ambitions_done || []).length) {          // (lives of their own) what she or he has set her or his heart on, and what came of the ones before
      out.push(el('h3', '', `What ${w.he} has set ${w.his} heart on`));
      if (d.ambition) {
        const [share, words] = d.ambition.far || [0, ''], fill = el('b'); fill.style.width = `${Math.round(share * 100)}%`; fill.style.background = 'var(--sun)';
        out.push(el('p', '', icon('flag', 15), ` To ${d.ambition.text}, since ${when(d.ambition.t).split(',')[0]}.`));
        if (d.ambition.words) out.push(el('p', 'quote', `“${d.ambition.words}”`));
        out.push(el('div', 'need', icon('flag', 18), el('div', 'meter', fill), el('span', '', words || '')));
      } else out.push(el('p', 'muted', `Nothing just now: ${w.he} will set ${w.his} heart on something new before long.`));
      for (const x of (d.ambitions_done || []).slice().reverse()) out.push(el('p', 'muted', icon('check', 14), ` To ${x.text}: done on ${when(x.t).split(',')[0]}` + (x.name ? ` (${x.name})` : '') + '.'));
    }
    out.push(el('h3', '', 'Family'));
    const fam = el('div', 'chips');
    if (d.promised) fam.append(el('span', 'muted', 'To be wed to'), chip(d.promised.id, d.promised.name), el('span', 'muted', 'when the bell next rings ·'));
    if (d.pair) fam.append(el('span', 'muted', 'A pair with'), chip(d.pair.id, d.pair.name), el('span', 'muted', '·'));
    if (d.parents.length) fam.append(el('span', 'muted', 'Child of'), ...d.parents.map(p => chip(p.id, p.name)));
    if (d.children.length) fam.append(el('span', 'muted', d.parents.length ? '· parent of' : 'Parent of'), ...d.children.map(p => chip(p.id, p.name)));
    if (!fam.children.length) fam.append(el('span', 'muted', 'One of the town’s founders, with no children yet.'));
    out.push(fam);
    if (d.trade) out.push(el('p', 'tiny', icon('sprout', 14), ` Took up the trade of a ${d.trade.name} on coming of age.`));
    const fams = el('button', 'link', 'the families of the town'); fams.type = 'button'; fams.onclick = () => bus.emit('families');
    out.push(el('p', 'tiny', 'All of them, generation by generation: ', fams, '.'), el('h3', '', 'Home'));
    if (d.home) {
      const show = el('button', 'link', 'show'); show.type = 'button'; show.onclick = () => bus.emit('pick', {building: d.home.id});
      const others = (d.home.owners || []).filter(o => o.id !== d.id).map(o => o.name);
      const where = d.home.kind !== 'house' ? `Sleeps in ${d.home.name ? `“${d.home.name}”` : aKind(d.home.kind)}.`
        : d.home.own ? `Has a house of ${w.his} own${others.length ? `, together with ${list(others)}` : ''}: ${HOUSE[d.home.level] || 'a house'}.` : `Lives in ${others.length ? list(others) + '’s house' : 'a house'}.`;
      out.push(el('p', '', icon(d.home.kind === 'house' ? 'home' : 'bed', 17), ` ${where} `, show));
    } else out.push(el('p', 'muted', `No bed yet: ${w.he} sleeps under the open sky.`));
    return out;
  },
  diary(d, data) {
    if (!data.diary.length && !(data.passing || []).length) return [el('p', 'empty', `${d.name} has written nothing down yet. Plans come in the morning, thoughts in the evening.`)];
    const out = []; let day = -1;
    for (const e of data.diary) {
      if (dayOf(e.t) !== day) { day = dayOf(e.t); out.push(el('div', 'dayhead', `Day ${day + 1}`)); }
      out.push(el('div', 'entry', el('div', 'meta', icon(e.kind === 'plan' ? 'sun' : 'moon', 14), e.kind === 'plan' ? `${when(e.t, true)}, a plan` : `${when(e.t, true)}, looking back`, seekLink(e.t)),
        el('p', 'words', e.text), modelChip(e.model), e.model ? told(d.id, e.kind === 'plan' ? 'plan' : 'reflect', e.t) : null));
    }
    if ((data.passing || []).length) {      // what went through its mind while someone followed it
      out.push(el('h3', '', 'In passing'), el('p', 'tiny', `Written by the Tiiny while you followed ${d.name}: what went through ${pro(d.sex).his} mind as ${pro(d.sex).he} set about something.`));
      for (const e of data.passing) out.push(el('div', 'entry passing', el('div', 'meta', cap(when(e.t, true)), seekLink(e.t)), el('p', 'words', e.text)));
    }
    return out;
  },
  talks(d, data) {
    if (!data.talks.length) return [el('p', 'empty', `${d.name} hasn't talked with anyone lately.`)];
    return data.talks.map(talk => {
      const other = talk.a === d.id ? talk.b : talk.a, box = el('div', 'talk');
      for (const l of talk.lines) {
        const said = el('div', 'said' + (l.bot === d.id ? ' mine' : ''), el('b', '', pretty(l.bot), hear(l.bot, l.t)), l.text);
        said.style.borderColor = `hsl(${A.hues[l.bot] ?? 40} 50% 62%)`;      // each in their own colour, as over their heads
        box.append(said);
      }
      const how = {quarrel: ', a quarrel', words: ', hard words', 'made up': ', making up', aired: ', had out'}[talk.left] || '';
      return el('div', 'entry', el('div', 'meta', other ? chip(other) : icon('chat', 14), other ? `${cap(when(talk.t))}${how}` : `${cap(when(talk.t))}, ${talk.loud ? 'called out at the assembly' : 'said aloud'}`, talk.topic ? el('span', 'about', talk.topic) : null, seekLink(talk.t)), box,
        talk.outcome ? el('p', 'outcome', icon(talk.left === 'quarrel' ? 'bolt' : talk.left === 'words' ? 'cloud' : talk.left === 'made up' || talk.left === 'closer' ? 'heart' : 'next', 14), ' ', talk.outcome) : null, modelChip(talk.model));
    });
  },
  friends(d) {
    if (!d.bonds.length) return [el('p', 'empty', `${d.name} doesn't know anyone well yet.`)];
    return d.bonds.map(f => {
      const b = botOf(f.id), fill = el('b'); fill.style.width = `${Math.max(0, f.l) * 100}%`;
      const what = el('div', 'name', f.name, el('small', '', f.here ? f.word : 'gone, but remembered'));
      if (f.sore) what.append(el('small', 'sore', icon('bolt', 12), ` ${cap(f.sore)}`));
      if (f.thinks) what.append(el('small', 'thinks', `“${f.thinks}”`));
      const row = el('div', 'friend', b ? face(b, 'mini') : el('span'), what, el('div', 'meter', fill));
      row.title = `How much ${d.name} likes ${f.name}: ${Math.round(Math.max(0, f.l) * 100)} of 100` + (f.thinks ? `. What ${pro(d.sex).he} thinks of ${f.name}, in ${pro(d.sex).his} own words, is below the name.` : '');
      if (b) { row.style.cursor = 'pointer'; row.onclick = () => bus.emit('pick', {bot: f.id}); }
      return row;
    });
  },
  mind(d, data) {
    const out = [];
    if (!data.choices.length) out.push(el('p', 'empty', A.S.minds === 'tiiny' ? 'No choice by the decision model yet.' : 'This town runs on stand-in minds: they choose by simple rules, and keep no odds.'));
    data.choices.forEach((c, i) => {
      const box = el('div', 'odds'), o = c.odds;
      const rows = (odds, text, ic, took) => Object.entries(odds || {}).forEach(([k, p]) => { const fill = el('b'); fill.style.width = `${p * 100}%`; box.append(el('div', 'row' + (took(k) ? ' took' : ''), icon(ic(k), 15), el('span', '', text(k)), el('div', 'meter', fill), el('span', '', String(Math.round(p * 100))))); });
      rows(o.kind, k => KIND[k] || k, k => KIND_ICON[k] || 'leaf', k => k === groupOf(c.intent));
      if (o.which) { box.append(el('p', 'tiny', 'and then, which one:')); rows(o.which, k => intentText(k), () => 'next', k => k === c.intent); }
      if (o.yes != null) box.append(el('p', 'tiny', `The other said yes with odds of ${Math.round(o.yes * 100)} in 100.`));
      const head = el('div', 'meta', icon('bars', 14), `${cap(when(c.t))}: chose to ${intentText(c.intent)}`, seekLink(c.t));
      const wrap = el(i ? 'details' : 'div', i ? 'entry more' : 'entry');
      if (i) wrap.append(el('summary', '', `${cap(when(c.t))}: ${intentText(c.intent)}`), box, told(d.id, 'choice', c.t));
      else wrap.append(head, el('p', 'tiny', `The odds the decision model gave${c.model ? ` (${c.model})` : ''}, out of 100:`), box, told(d.id, 'choice', c.t));
      out.push(wrap);
    });
    if (data.memories.length) { out.push(el('h3', '', 'Remembers')); for (const m of data.memories) out.push(el('div', 'entry', el('div', 'meta', icon(m.kind === 'talk' ? 'chat' : m.kind === 'plan' ? 'sun' : m.kind === 'reflection' ? 'moon' : 'star', 14), cap(when(m.t))), el('p', '', m.text))); }
    return out;
  },
  life(d, data) {
    const k = data.deeds, tile = (n, label) => el('div', 'tile', el('b', '', String(n)), el('span', '', label));
    const out = [el('h3', '', 'Deeds'), el('div', 'tiles', tile(k.wood, 'wood cut'), tile(k.stone, 'stone broken'), tile(k.food, 'food gathered'), tile(k.shifts, 'shifts of building'),
      tile(k.sites, k.sites === 1 ? 'site marked out' : 'sites marked out'), tile(k.built, k.built === 1 ? 'building finished' : 'buildings finished'), tile(k.talks, 'talks'), tile(k.gifts, 'gifts of food'), tile(k.children, k.children === 1 ? 'child' : 'children'), ...(k.made ? [tile(k.made, k.made === 1 ? 'thing made' : 'things made')] : [])),
      el('h3', '', `${pro(d.sex).His} story`)];
    const text = e => ({born: () => `was born, the child of ${list(e.parents.map(pretty))}`, site: () => `marked out the place for ${aKind(e.what)}`, built: () => `finished the ${kindWord(e.what)}`,
      dream: () => `saw what ${pro(d.sex).he} had longed for all ${pro(d.sex).his} life come true: ${e.dream}`, pair: () => `became a pair with ${pretty(e.other)}`,
      catch: () => `caught the biggest fish anyone had seen: ${e.size} cm`,
      raised: () => `saw ${pro(d.sex).his} house raised by a step: ${HOUSE[e.level] || 'a finer house'}`, moved: () => 'moved into a house that stood empty', heir: () => 'came into a house',
      wall: () => e.what === 'closed' ? 'set the last stone of the town’s wall' : 'marked out a wall round the town',
      named: () => `called the ${e.mark ? (PLACE[e.what] || 'place') + ' out on the land' : kindWord(e.what)} “${e.name}”`,
      discovered: () => `found ${PLACE_A[e.what] || 'a place'} out on the land${e.way ? ', to the ' + e.way : ''}`, child: () => `had a child, ${e.name}, with ${list(e.with.map(pretty))}`, custom: () => e.kept ? `proposed a custom the town took up: “${e.text}”` : `proposed a custom the town turned down: “${e.text}”`,
      granted: () => `asked whoever watches over the town for ${e.what}, and it came`,
      elected: () => `was chosen as the town’s ${e.name}, ${e.yes} to ${e.no} over ${pretty(e.other)}`, stood: () => `stood to be the town’s ${e.name}, and the town chose ${pretty(e.other)}`,
      work: () => `laid the last stone of ${e.a}`,
      ill: () => 'fell ill with a fever' + (e.other ? `, caught from ${pretty(e.other)}` : ''), recovered: () => `got over a fever, after ${e.days} days`, tended: () => `sat with ${pretty(e.other)} through a fever`,
      wed: () => e.feast ? `was wed to ${pretty(e.other)} before the whole town` : `came to share a roof with ${pretty(e.other)}`,
      of_age: () => `came of age and took up the trade of a ${e.name}` + (e.tool ? `, and was given ${e.tier === 'iron' ? 'an iron' : 'a stone'} ${e.tool} for it` : ''),
      taught: () => `showed ${pretty(e.other)} how the work of a ${TRADE[e.work] || e.work} is done`, learnt: () => `was shown by ${pretty(e.other)} how the work of a ${TRADE[e.work] || e.work} is done, and is ${e.level} at it now`,
      doused: () => e.burnt ? 'fought a fire that burnt a house to the ground' : 'helped put out a fire', fire: () => e.burnt ? `lost ${pro(d.sex).his} home to a fire` : `saw ${pro(d.sex).his} home catch fire, and put out`,
      declined: () => `asked ${pretty(e.other)} to raise a child, and was turned down`, said_no: () => `said no when ${pretty(e.other)} asked to raise a child`,
      made: () => `made ${e.first ? 'the town’s first ' + madeWord(e.what, e.tier).replace(/^an? /, '') : madeWord(e.what, e.tier)}` + (e.for ? ` for ${pretty(e.for)}` : ''),
      given: () => `was given a ${e.what} that ${pretty(e.other)} had made`, skilled: () => `became a ${e.level === 'master' ? 'master' : 'skilled'} ${TRADE[e.work] || e.work}`,
      quarrel: () => `quarrelled with ${pretty(e.other)}` + (e.why ? ` (${e.why.replace(/\.$/, '')})` : ''), made_up: () => `made up with ${pretty(e.other)}`,
      words: () => `had words with ${pretty(e.other)}` + (e.why ? ` (${e.why.replace(/\.$/, '')})` : ''), aired: () => `had it out with ${pretty(e.other)}`,
      bitten: () => 'was bitten by a wolf, alone outdoors in the night', herded: () => `herded ${e.n} wild sheep home to the pen`, watch: () => 'kept watch at the tower, and the wolves turned back',
      joined: () => `came to the town as a stranger, asked the assembly to stay, and was taken in (${e.yes} for it, ${e.no} against)`}[e.k] || (() => `: ${e.k}`))();
    const ic = {born: 'sprout', site: 'flag', built: 'hammer', named: 'star', discovered: 'compass', child: 'sprout', custom: 'scroll', declined: 'heart', said_no: 'heart', quarrel: 'bolt', made_up: 'heart', words: 'cloud', aired: 'next',
      made: 'hammer', given: 'cloak', skilled: 'crown', raised: 'home', moved: 'home', heir: 'home', wall: 'wall', dream: 'star', pair: 'heart', catch: 'star',
      bitten: 'wolf', herded: 'sheep', watch: 'eye', joined: 'walk', granted: 'star', elected: 'crown', stood: 'crown', work: 'star',
      ill: 'fever', recovered: 'health', tended: 'heart', wed: 'rings', of_age: 'sprout', taught: 'book', learnt: 'book', doused: 'drop', fire: 'flame'};
    if (!data.events.length) out.push(el('p', 'muted', d.parents.length || d.guest || d.came != null ? 'Nothing of note yet.' : `${d.name} was there when the town began. Nothing else of note yet.`));
    for (const e of data.events) out.push(el('div', 'entry', el('div', 'meta', icon(ic[e.k], 14), cap(when(e.t)), seekLink(e.t)), el('p', '', `${d.name} ${text(e)}.`)));
    return out;
  },
};
