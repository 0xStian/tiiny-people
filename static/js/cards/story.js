/* The town's story: each day told by its chronicler, then what happened as cards (a talk with its words, a building
   with who laid it out and who helped, a vote with who was for and against), each with a way to go and look. */
import { A, el, bus, get, post, kept, when, dayOf, pretty, kindWord, aKind, cap, list, plural, madeWord, TRADE, HOUSE, goods, pro, onlooker } from '../util.js';
import { icon } from '../icons.js';
import { chip } from '../faces.js';
import { openCard, cardOn } from './base.js';
import { betterChat } from './tiiny.js';
import { lookAt } from '../world.js';
import { hear } from '../sound.js';

let me = null;
/* A vote on a custom, in words: taken up or not; or, for one that was put to the vote again, given up or kept. And what
   it changes, for a custom that counts (c.does): from now on, or what it was that ended. */
const ENDED = {sendon: 'sending strangers on', welcome: 'welcoming strangers'};
const verdict = c => c.drop ? (c.kept ? 'The town gave the custom up.' : 'The town kept the custom.') : c.kept ? 'The town took the custom up.' : 'The town said no.';
function changes(c) {
  if (c.drop) return `The custom put to the vote again: “${c.was}” (${c.does})`;
  if (!c.does) return '';
  const gone = (c.ended || []).map(k => ENDED[k]).filter(Boolean);
  return (c.kept ? `From now on: ${c.does}` : `It would have meant: ${c.does}`) + (gone.length ? ` With it, ${gone.join(' and ')} ended.` : '');
}
const FILTERS = [['all', 'All'], ['talk', 'Talk'], ['building', 'Building'], ['made', 'Made'], ['family', 'Family'], ['custom', 'Customs'], ['wild', 'The land & guests'], ['thought', 'Thoughts']];
const IN = {talk: ['talk', 'said', 'tale'], building: ['site', 'built', 'abandoned', 'storm', 'age', 'paved', 'raised', 'moved', 'heir', 'wall'], family: ['born', 'died', 'pair', 'funeral', 'dream', 'titled', 'vision', 'led'], custom: ['custom', 'assembly', 'feast'], made: ['made', 'gave', 'broke', 'skilled'], thought: ['plan', 'note'],
  wild: ['wolves', 'bitten', 'raid', 'taken', 'herded', 'lambs', 'guest', 'trade', 'joined', 'turned', 'discovered', 'sighted', 'dog']};
const ICON = {tale: 'book', titled: 'crown', dog: 'heart', vision: 'moon', led: 'walk', discovered: 'compass', sighted: 'eye', wolves: 'wolf', bitten: 'wolf', raid: 'wolf', taken: 'wolf', herded: 'sheep', lambs: 'sheep', guest: 'pack', trade: 'pack', joined: 'heart', turned: 'walk', talk: 'chat', said: 'chat', site: 'flag', built: 'hammer', born: 'sprout', died: 'feather', custom: 'scroll', assembly: 'scroll', made: 'hammer', gave: 'cloak', broke: 'bolt', skilled: 'crown', age: 'crown', paved: 'stone', raised: 'home', moved: 'home', heir: 'home', wall: 'wall', dream: 'star', pair: 'heart', catch: 'star', feast: 'star', funeral: 'feather', abandoned: 'leaf', plan: 'sun', note: 'moon', storm: 'storm', quarrel: 'bolt', madeup: 'heart'};
const link = (label, fn) => { const b = el('button', 'link', label); b.type = 'button'; b.onclick = fn; return b; };

/* A question about the town as a whole ("who is new here?", "has anyone come close to death?"). Its chronicler answers
   from what the town's record holds and from nothing else; under each answer stands what it was drawn from, to go and
   look. It drives nothing: no event, nobody in the town hears of it. Questions and answers are kept in this browser. */
const EXAMPLES = ['Who is the newest in town?', 'Has anyone come close to death?', 'Who builds this town?'];
const townKey = () => `:asked:town:${A.W.name}:${A.W.seed}`;
const townAsked = () => { try { return JSON.parse(kept.get(townKey()) || '[]'); } catch (e) { return []; } };
function askTown(card) {
  if (onlooker()) {                 // a question costs the Tiiny's time: asked on the computer that runs the town
    const quiet = el('div', 'asktown', el('p', 'tiny', 'Questions to the town are asked on the computer that runs it.'));
    quiet.can = () => {};
    return quiet;
  }
  const box = el('div', 'asktown'), q = el('input'), go = el('button', 'btn small', 'Ask'), note = el('p', 'tiny'), said = el('div', 'town-answers'), tries = el('div', 'tries');
  q.type = 'text'; q.maxLength = 200; q.placeholder = 'Ask about the town…'; q.setAttribute('aria-label', 'A question about the town');
  go.type = 'button';
  const dayOfT = t => Math.floor(t / A.W.day) + 1;
  const one = (x, open) => {
    const from = x.from || [], days = [...new Map(from.filter(f => f.t != null).map(f => [dayOfT(f.t), f])).values()].slice(0, 5), who = [...new Set(from.map(f => f.bot).filter(Boolean))].slice(0, 5);
    const src = el('div', 'drawn', el('span', 'tiny', from.length ? 'from the town’s record:' : ''));
    for (const f of days) { const b = el('button', 'link', `day ${dayOfT(f.t)}`); b.type = 'button'; b.title = 'Go to this moment'; b.onclick = () => bus.emit('moment', f.bot ? {t: f.t, bot: f.bot} : {t: f.t}); src.append(b); }
    for (const id of who) src.append(chip(id));
    const told = el('details', 'told', el('summary', '', `what the chronicler was told (${from.length} of ${x.of || from.length} things the record holds)`), ...from.map(f => el('p', '', f.text)));
    const d = el('details', 'town-answer', el('summary', '', x.q), el('p', 'town-a', x.a), src, from.length ? told : null, el('p', 'tiny', `asked on day ${dayOfT(x.t)}` + (x.model ? ` · written by ${x.model}` : '')
      + (x.left ? ` · ${x.left === 1 ? 'one sentence was' : x.left + ' sentences were'} left out: ${x.left === 1 ? 'it' : 'they'} named someone, or gave a number, that the record had not given the chronicler` : '')));
    d.open = open;
    return d;
  };
  const show = () => { const all = townAsked(); said.replaceChildren(...all.slice().reverse().map((x, i) => one(x, i === 0))); tries.hidden = all.length > 0; };
  const ask = async text => {
    text = (text || q.value).trim();
    if (!text || go.disabled) return;
    go.disabled = q.disabled = true; note.textContent = 'The chronicler looks through the town’s record…';
    const r = await post('/api/answer', {question: text}).catch(() => ({error: 'The town could not be reached.'}));
    go.disabled = q.disabled = false;
    if (!me || me.card !== card) return;
    if (r.error || !r.text) { note.textContent = r.error || 'The chronicler found no words.'; return; }
    note.textContent = ''; q.value = '';
    kept.set(townKey(), JSON.stringify(townAsked().concat([{q: text, a: r.text, t: A.cur.t, model: r.model, from: r.from || [], of: r.of, left: r.left_out || 0}]).slice(-12)));
    show();
  };
  go.onclick = () => ask(); q.onkeydown = e => { if (e.key === 'Enter') ask(); e.stopPropagation(); };
  for (const text of EXAMPLES) { const b = el('button', 'link', text); b.type = 'button'; b.onclick = () => { q.value = text; ask(text); }; tries.append(b); }
  const can = () => { const on = A.live && !!A.S.thoughts; if (note.textContent.startsWith('The chronicler looks')) return; q.disabled = go.disabled = !on;
    q.placeholder = !A.S.thoughts ? 'Nobody can answer: this town runs without the Tiiny’s chat model' : !A.live ? 'Back to now to ask about the town' : 'Ask about the town…'; tries.style.display = on ? '' : 'none'; };
  const writer = el('p', 'tiny writer'); writer.hidden = true;
  box.append(el('div', 'row', q, go), tries, note, writer, said);
  box.can = can; can(); show();
  // Who writes the answers. Measured on a Tiiny with twelve questions about a town of twenty: the bigger chat model kept to what it was given in eleven answers, the small one in seven.
  const model = A.S.thoughts && A.S.tiiny && (A.S.tiiny.models || {}).chat;
  if (model) get('/api/tiiny').then(d => {
    const look = d.look, better = look && look.reachable && look.fits ? betterChat(look.fits.chat || [], model) : [], name = id => id.split('/').pop();
    if (!better.length || !me || me.card !== card) return;
    const b = el('button', 'link', `Let ${name(better[0].id)} write`); b.type = 'button';
    b.onclick = async () => { b.disabled = true; const r = await post('/api/settings', {models: {chat: better[0].id}}); writer.textContent = r.error || `${name(better[0].id)} writes this town’s words from now on (it takes half a minute to be ready).`; };
    writer.replaceChildren(`Answers are written by ${name(model)}. ${name(better[0].id)} is on your Tiiny too, and keeps closer to the record. `, b); writer.hidden = false;
  }).catch(() => {});
  return box;
}

export async function openStory() {
  const card = openCard('right', 'story', {title: 'The story so far', ic: 'story', onClose: () => { if (me && me.card === card) me = null; }});
  me = {card, filter: 'all', days: {}, from: null, sig: ''};
  const row = el('div', 'filters');
  for (const [key, label] of FILTERS) { const b = el('button', 'btn small' + (key === 'all' ? ' on' : ''), label); b.type = 'button'; b.onclick = () => { me.filter = key; for (const o of row.children) o.classList.toggle('on', o === b); me.days = {}; load(true); }; row.append(b); }
  me.ask = askTown(card);
  card.el.insertBefore(me.ask, card.body);
  card.el.insertBefore(row, card.body);
  // the past as a whole: the film of the town so far, and its chronicle as a book
  const keep = (ic, text, title, fn) => { const b = el('button', 'btn small', icon(ic, 15), el('span', 'label', text)); b.type = 'button'; b.title = title; b.onclick = fn; return b; };
  card.el.insertBefore(el('div', 'keeps', keep('film', 'The town so far', 'The whole past as a film, the camera standing still: buildings appear, trails wear in, seasons pass', () => bus.emit('film')),
    keep('book', 'The chronicle as a book', 'Every day’s entry on one page that prints well', () => window.open('/book', '_blank', 'noopener'))), card.body);
  await load(true);
}

async function load(fresh) {
  const mine = me; if (!mine) return;
  const now = A.cur.t, today = dayOf(now), first = dayOf(A.W.first);
  if (mine.from == null || fresh) mine.from = Math.max(first, today - 1);
  const thoughts = mine.filter === 'thought' ? '&thoughts=1' : '';
  for (let d = today; d >= mine.from; d--) {
    // a day that is over doesn't change any more; only its chronicle may still be on its way, for a little while after its midnight
    const late = mine.days[d] && d !== today && !mine.days[d].tale && now >= (d + 1) * A.W.day && now <= (d + 1) * A.W.day + 700;
    if (mine.days[d] && d !== today && !late) continue;
    if (!late) {
      const start = Math.max(A.W.first, d * A.W.day), end = Math.min(now, (d + 1) * A.W.day - 1);
      const got = await get(`/api/story?from=${start}&to=${end}&now=${now}${thoughts}`);
      if (me !== mine) return;
      mine.days[d] = got.cards;
    }
    let tale = null;                                                             // what the chronicler wrote about a day is recorded just after its midnight
    if (now >= (d + 1) * A.W.day) {
      tale = (await get(`/api/events?from=${(d + 1) * A.W.day}&to=${(d + 1) * A.W.day + 700}&kinds=chronicle&limit=3`)).events.find(e => e.day === d);
      if (me !== mine) return;
    }
    mine.days[d].tale = tale ? tale.text : '';
  }
  render();
}

function item(c) {
  const kind = c.kind, who = id => chip(id), box = el('div', '');
  const meta = el('div', 'meta', cap(when(c.t, true)), link('go to this moment', () => bus.emit('moment', {t: c.t, bot: c.bot || c.a, building: c.building, place: c.mark, pos: c.pos})));       // the past from just before it, played as it happened
  if (A.live && (c.pos || c.bot || c.a) && kind !== 'died') meta.append(link('show me', () => {
    if (!c.pos) return bus.emit('pick', {bot: c.bot || c.a, show: true});
    bus.emit('pick', c.mark ? {place: c.mark} : {building: c.building});
    if (!lookAt(c.mark ? {place: c.mark} : {building: c.building}, 1.5)) lookAt({pos: c.pos}, 1.5);      // (what stood there may be gone: then the place itself)
  }));
  box.append(meta);
  if (kind === 'talk' || kind === 'said') {
    const how = {quarrel: ' quarrelled', words: ' had words', 'made up': ' made up', aired: ' had it out'}[c.left] || ' talked';
    box.append(el('div', 'line', who(c.a), kind === 'talk' ? ' and ' : ' said aloud', kind === 'talk' ? who(c.b) : null, kind === 'talk' ? how : '', c.topic ? el('span', 'about', c.topic) : null));
    const talk = el('div', 'talk');
    for (const l of c.lines) { const said = el('div', 'said' + (l.bot === c.a ? '' : ' mine'), el('b', '', pretty(l.bot), hear(l.bot, l.t)), l.text); said.style.borderColor = `hsl(${A.hues[l.bot] ?? 40} 50% 62%)`; talk.append(said); }
    box.append(talk);
    if (c.outcome) box.append(el('p', 'outcome', icon(c.left === 'quarrel' ? 'bolt' : c.left === 'words' ? 'cloud' : c.left === 'made up' || c.left === 'closer' ? 'heart' : 'next', 14), ' ', c.outcome));
  } else if (kind === 'site') {
    const what = c.what === 'bridge' ? `a bridge across ${plural(c.span || 1, 'tile')} of water, ${c.to === 'island' ? 'to land nobody has set foot on' : 'to cut a long way short'}`
      : c.what === 'house' ? 'a house of ' + ((c.owners || []).length > 1 ? `their own, for ${list(c.owners.map(pretty))}` : 'one’s own') : aKind(c.what);
    box.append(el('div', 'line', who(c.bot), ` marked out the place for ${what}`));
    if (c.said) box.append(el('p', 'quote', `“${c.said}”`, c.said_t != null ? hear(c.bot, c.said_t) : null));
  } else if (kind === 'built') {
    const what = c.what === 'bridge' ? (c.to === 'island' ? 'bridge: the land beyond the water can be reached now' : 'bridge: the long way round the water is cut short')
      : c.what === 'house' ? `house${(c.owners || []).length ? ' of ' + list(c.owners.map(pretty)) : ''}` : kindWord(c.what);
    box.append(el('div', 'line', who(c.bot), ` finished the ${what}` + (c.name ? `, and called it “${c.name}”` : '')));
    if (c.helpers && c.helpers.length) box.append(el('div', 'votes', 'with what was brought by', ...c.helpers.map(who)));
  } else if (kind === 'born') box.append(el('div', 'line', who(c.bot), ` was born, ${c.sex === 'she' ? 'a girl, ' : c.sex === 'he' ? 'a boy, ' : ''}the child of ${list(c.parents.map(pretty))}`));
  else if (kind === 'died') { box.append(el('div', 'line', `${c.name} died of ${c.why}, ${c.days} days old`)); if (c.last) box.append(el('p', 'muted', c.last)); }
  else if (kind === 'abandoned') box.append(el('div', 'line', `The unfinished ${kindWord(c.what)} was given up`));
  else if (kind === 'storm') box.append(el('div', 'line', `The storm undid ${c.lost}% of the work on the unfinished ${kindWord(c.what)}`));

  else if (kind === 'wolves') box.append(c.what === 'came' ? el('div', 'line', `Wolves came out of the dark: ${c.n} of them`) : el('div', 'line', who(c.bot), ' kept watch at the tower, and the wolves turned back'));
  else if (kind === 'bitten') box.append(el('div', 'line', 'A wolf bit ', who(c.bot), ', who was alone outdoors'));
  else if (kind === 'raid') box.append(el('div', 'line', `Wolves broke into the store and took ${c.food} food`));
  else if (kind === 'taken') box.append(el('div', 'line', `The wolves took a sheep ${c.building ? 'out of the pen' : 'from the wild flock'}`));
  else if (kind === 'herded') box.append(el('div', 'line', who(c.bot), ` herded ${c.n} wild sheep home to the pen`));
  else if (kind === 'lambs') box.append(el('div', 'line', c.n === 1 ? 'A lamb was born in the pen' : `${c.n} lambs were born in the pen`));
  else if (kind === 'guest') box.append(el('div', 'line', c.who === 'trader' ? '' : 'A stranger, ', chip(c.bot, c.name), c.who === 'trader' ? `, the trader, came to the town${c.again ? ' again' : ''}` : `, came to the town to ask whether ${pro(c.sex).he} might stay`));
  else if (kind === 'trade') box.append(el('div', 'line', chip(c.bot, c.name), `, the trader, took ${goods(c.took)} from the store and left ${goods(c.gave)} for it`));
  else if (kind === 'joined' || kind === 'turned') {
    box.append(el('div', 'line', kind === 'joined' ? 'The town took in ' : 'The stranger ', chip(c.bot, c.name), kind === 'joined' ? ', who had come as a stranger' : c.unasked ? ` walked on: nobody gave ${pro(c.sex).him} an answer` : ' walked on: the town said no'));
    if (!c.unasked) { const votes = el('div', 'votes', icon('check', 14), `${c.yes} for`); for (const id of c.for || []) votes.append(who(id)); votes.append(el('span', '', ' · '), icon('close', 14), `${c.no} against`); for (const id of c.against || []) votes.append(who(id)); box.append(votes); }
  }
  else if (kind === 'dream') box.append(el('div', 'line', 'What ', who(c.bot), ' longed for all life long has come true'), el('p', 'quote', `${cap(c.dream)}.`), c.how ? el('p', 'muted', cap(c.how) + '.') : null);
  else if (kind === 'pair') box.append(el('div', 'line', who(c.bot), ' and ', who(c.other), ' are a pair now'));
  else if (kind === 'catch') box.append(el('div', 'line', who(c.bot), ` caught the biggest fish anyone here has seen: ${c.size} cm`));
  else if (kind === 'tale') box.append(el('div', 'line', 'By the fire, ', who(c.bot), ' told of a day from the town’s past'), el('p', 'quote', `“${c.text}”`, hear(c.bot, c.t)));
  else if (kind === 'titled') box.append(el('div', 'line', who(c.bot), ` is called ${c.title} now`), el('p', 'muted', `${cap(c.why)}.` + (c.was ? ` Until then: ${c.was}.` : '')));
  else if (kind === 'dog') box.append(el('div', 'line', c.what === 'barked' ? `${c.name || 'The dog'} barked in the night: wolves were near` : 'The dog that came with the trader has taken to ', c.what === 'barked' ? null : who(c.bot)),
    c.what === 'barked' ? null : el('p', 'muted', 'It stays, and follows at the heels.'));
  else if (kind === 'led') box.append(el('div', 'line', c.what === 'begun' ? 'You took ' : c.what === 'ended' ? 'You handed ' : c.what === 'away' ? 'You were away: ' : 'You were back with ', who(c.bot),
    c.what === 'begun' ? ' by the hand' : c.what === 'ended' ? ' back' : c.what === 'away' ? ' went on alone' : ''),
    el('p', 'muted', c.what === 'begun' ? `From here on ${pro(((A.cur.by || {})[c.bot] || {}).sex).his} choices were yours.` : c.what === 'ended' && c.since != null ? `Led by you since ${when(c.since)}.` : c.what === 'away' ? 'In character, as before; yours again at your next choice.' : ''));
  else if (kind === 'vision') box.append(el('div', 'line', 'A dream was sent to ', who(c.bot)), el('p', 'quote', `“${c.text}”`), el('p', 'muted', 'Sent by whoever watches the town. It is with the dreamer for a day.'));
  else if (kind === 'discovered') {
    const what = {spring: 'a hot spring', stones: 'a ring of old standing stones', greattree: 'a giant tree', beetree: 'a bee tree', crag: 'a lookout crag'}[c.what] || 'a place';
    box.append(el('div', 'line', who(c.bot), c.how === 'crag' ? ` saw ${what} from the crag` : ` found ${what}`, c.way ? `, to the ${c.way} of the town` : ', close to the town'),
      el('p', 'muted', (c.name ? `It was named “${c.name}”. ` : '') + `Nobody had known of it: it lies ${plural(c.far, 'step')} from the town’s middle.`));
  } else if (kind === 'sighted') box.append(el('div', 'line', 'From the crag, ', who(c.bot), ' saw a pack of wolves in the hills, hours before dark'), el('p', 'muted', 'So the town knew what the night would bring.'));
  else if (kind === 'feast' || kind === 'funeral') {      // the town stood together for something other than a vote
    box.append(el('div', 'line', kind === 'feast' ? `The town kept ${c.name}: ${plural(c.there.length, 'inhabitant')} came` + (c.ate ? `, and ate ${c.ate} food from the store` : '')
      : `${list(c.names || [])} ${(c.names || []).length > 1 ? 'were' : 'was'} laid to rest: ${plural(c.there.length, 'inhabitant')} stood at the grave`));
    if (kind === 'funeral' && c.there.length) box.append(el('div', 'votes', 'there were', ...c.there.map(who)));
    if (c.lines.length) { const talk = el('div', 'talk'); c.lines.forEach(l => { const said = el('div', 'said loud', el('b', '', pretty(l.bot), hear(l.bot, l.t)), l.text); said.style.borderColor = `hsl(${A.hues[l.bot] ?? 40} 50% 62%)`; talk.append(said); }); box.append(talk); }
    for (const [a, b] of c.peace || []) box.append(el('p', 'outcome', icon('heart', 14), ' ', `${pretty(a)} and ${pretty(b)} let what stood between them be good again.`));
    if (kind === 'feast' && c.away.length) box.append(el('div', 'votes', 'stayed away', ...c.away.map(who)));
  }
  else if (kind === 'raised') box.append(el('div', 'line', `${list((c.owners || [c.bot]).map(pretty))}’s house was raised by a step: it is ${HOUSE[c.level] || 'finer'} now`), el('div', 'votes', 'the last stroke by', who(c.bot)));
  else if (kind === 'moved') box.append(el('div', 'line', who(c.bot), ' moved into the house that stood empty'));
  else if (kind === 'heir') box.append(el('div', 'line', 'The house came down to ', who(c.bot)));
  else if (kind === 'wall') box.append(el('div', 'line', who(c.bot), c.what === 'planned' ? ` marked out a wall round the town: ${c.of} parts, with ${plural(c.gates, 'gate')} and ${plural(c.towers, 'tower')}`
    : c.closed ? ' set the last stone: the town’s wall is closed' : ` finished ${c.part === 'gate' ? 'a gate' : c.part === 'tower' ? 'a tower' : 'another stretch'} of the town wall (${c.done} of ${c.of} parts stand)`));
  else if (kind === 'paved') box.append(el('div', 'line', c.n <= 4 ? who(c.bot) : '', c.n <= 4 ? ' laid the first stones on the town’s most trodden trail' : `${c.n} stretches of the town’s ways are paved now`));
  else if (kind === 'age') box.append(el('div', 'line', `${A.W.name} has grown into a ${c.name}`), el('p', 'muted', `${plural(c.people, 'inhabitant')}, ${c.stands} things built.`));
  else if (kind === 'made') box.append(el('div', 'line', who(c.bot), ` made ${c.first ? 'the town’s first ' + madeWord(c.what, c.tier).replace(/^an? /, '') : madeWord(c.what, c.tier)}`));
  else if (kind === 'gave') box.append(el('div', 'line', who(c.bot), ` made a ${c.what} for `, who(c.to), ', and brought it over'));
  else if (kind === 'broke') box.append(el('div', 'line', who(c.bot), `’s ${c.tier} ${c.what} broke: worn out by work`));
  else if (kind === 'skilled') box.append(el('div', 'line', who(c.bot), ` is a ${c.level === 'master' ? 'master' : 'skilled'} ${TRADE[c.work] || c.work} now`));
  else if (kind === 'assembly') {      // the town gathered: who came, what was proposed and called out, and the count
    box.append(el('div', 'line', `The town gathered ${c.site ? 'at the meeting place' : 'round a fire in its middle'}: ${plural(c.there.length, 'inhabitant')} came`));
    if (c.away.length) box.append(el('div', 'votes', 'stayed away', ...c.away.map(who)));
    for (const s of c.shown || []) box.append(el('p', 'outcome', icon('sprout', 14), ' ', `${pretty(s.by)} showed the town a newborn: ${s.name}.`));
    if (c.dispute) box.append(el('p', 'outcome', icon(c.dispute.ends === 'settled' ? 'heart' : 'chat', 14), ' ', `${pretty(c.dispute.a)} and ${pretty(c.dispute.b)} were called to have it out before everyone (${c.dispute.why}). ` +
      (c.dispute.ends === 'settled' ? 'They made it up.' : 'They did not agree, but it has been said.')));
    const guest = c.stranger;          // a stranger asked whether to stay: what it said for itself, what was called out, and the town's answer
    if (guest) box.append(el('p', 'outcome', icon('walk', 14), ' ', `${guest.name}, a stranger, asked the town whether ${pro(guest.sex).he} might stay.` + (guest.past ? ` ${guest.past}` : '')));
    if (c.lines.length) {
      const talk = el('div', 'talk');
      c.lines.forEach((l, i) => { const said = el('div', 'said loud' + (i ? ' mine' : ''), el('b', '', guest && l.bot === guest.bot ? guest.name : pretty(l.bot), hear(l.bot, l.t)), l.text); said.style.borderColor = `hsl(${A.hues[l.bot] ?? 40} 50% 62%)`; talk.append(said); });
      box.append(talk);
    }
    if (guest && guest.yes != null) {
      box.append(el('p', 'outcome', icon(guest.stays ? 'check' : 'close', 14), ' ', guest.stays ? `The town took ${pro(guest.sex).him} in: ${guest.name} lives here now.` : `The town said no, and ${guest.name} walked on.`));
      const votes = el('div', 'votes', icon('check', 14), `${guest.yes} for`);
      for (const id of guest.for || []) votes.append(who(id));
      votes.append(el('span', '', ' · '), icon('close', 14), `${guest.no} against`);
      for (const id of guest.against || []) votes.append(who(id));
      box.append(votes);
    } else if (guest) box.append(el('p', 'muted', 'Nobody found the words that evening.'));
    if (c.text) {
      box.append(el('p', 'outcome', icon(c.kept ? 'check' : 'close', 14), ' ', verdict(c)));
      if (changes(c)) box.append(el('p', 'muted', changes(c)));
      const votes = el('div', 'votes', icon('check', 14), `${c.yes} for`);
      for (const id of c.for || []) votes.append(who(id));
      votes.append(el('span', '', ' · '), icon('close', 14), `${c.no} against`);
      for (const id of c.against || []) votes.append(who(id));
      box.append(votes);
    } else if (!c.dispute && !guest) box.append(el('p', 'muted', 'Nothing was proposed: they kept each other company.'));
  } else if (kind === 'custom') {
    box.append(el('div', 'line', who(c.bot), c.drop ? (c.kept ? ' proposed to give a custom up, and the town did' : ' proposed to give a custom up, and the town kept it')
      : c.kept ? ' proposed a custom, and the town took it up' : ' proposed a custom, and the town said no'), el('p', 'quote', `“${c.text}”`));
    if (changes(c)) box.append(el('p', 'muted', changes(c)));
    const votes = el('div', 'votes', icon('check', 14), `${c.yes} for`);
    for (const id of c.for || []) votes.append(who(id));
    votes.append(el('span', '', ' · '), icon('close', 14), `${c.no} against`);
    for (const id of c.against || []) votes.append(who(id));
    box.append(votes);
  } else if (kind === 'plan' || kind === 'note') box.append(el('div', 'line', who(c.bot), kind === 'plan' ? ' made a plan' : ' looked back on the day'), el('p', 'quote', c.text));
  const tone = kind === 'plan' || kind === 'note' ? 'thought' : kind === 'storm' || kind === 'broke' || c.left === 'quarrel' || c.left === 'words' ? 'abandoned' : c.left === 'made up' || kind === 'gave' ? 'born'
    : kind === 'dream' || kind === 'pair' || kind === 'feast' || kind === 'lambs' || kind === 'joined' || (kind === 'wolves' && c.what === 'turned') ? 'born' : kind === 'funeral' || kind === 'bitten' || kind === 'wolves' ? 'died'
    : kind === 'raid' || kind === 'taken' || kind === 'turned' ? 'abandoned' : kind === 'herded' || kind === 'trade' ? 'built' : kind === 'guest' ? 'named' : kind === 'catch' || kind === 'discovered' || kind === 'titled' || kind === 'vision' || kind === 'tale' ? 'named' : kind === 'dog' ? (c.what === 'barked' ? 'died' : 'born') : kind === 'sighted' ? 'died' : kind === 'made' || kind === 'skilled' || kind === 'raised' || (kind === 'wall' && c.what !== 'planned') ? 'built' : kind === 'wall' ? 'site' : kind === 'moved' || kind === 'heir' ? 'named' : kind;
  return el('div', 'item', el('span', `token k-${tone}`, icon(c.left === 'quarrel' ? 'bolt' : c.left === 'words' ? 'cloud' : c.left === 'made up' ? 'heart' : ICON[kind] || 'info', 17)), box);
}

function render() {
  const mine = me, out = [], today = dayOf(A.cur.t), seasons = A.W.seasons;
  const sig = JSON.stringify([mine.filter, mine.days, mine.from]);
  if (sig === mine.sig) return;
  mine.sig = sig;
  for (const d of Object.keys(mine.days).map(Number).sort((a, b) => b - a)) {
    const cards = mine.days[d].filter(c => c.kind !== 'chronicle' && (mine.filter === 'all' || IN[mine.filter].includes(c.kind)));
    out.push(el('div', 'dayhead', `Day ${d + 1}`, el('small', '', `${seasons[(Math.floor(d / A.W.season_days) + (A.W.first_season || 0)) % seasons.length]}${d !== today ? '' : A.live ? ', today' : ', up to the moment you are looking at'}`)));
    if (mine.days[d].tale && mine.filter === 'all') out.push(el('div', 'tale', el('small', '', 'From the chronicle'), mine.days[d].tale));
    if (!cards.length) out.push(el('p', 'muted', d === today ? 'Nothing to tell yet today.' : 'Nothing of this kind happened.'));
    for (const c of cards.slice().reverse()) out.push(item(c));
  }
  if (mine.from > dayOf(A.W.first)) { const more = el('button', 'btn small', 'Earlier days'); more.type = 'button'; more.onclick = () => { mine.from = Math.max(dayOf(A.W.first), mine.from - 2); load(false); }; out.push(el('p', '', more)); }
  const top = mine.card.body.scrollTop;
  mine.card.body.replaceChildren(...out);
  mine.card.body.scrollTop = top;
}
let due = 0;
bus.on('frame', () => { if (me && cardOn('right') === me.card && A.cur.t !== due && (A.cur.t % 4 === 0 || !A.live)) { due = A.cur.t; load(false); } });
bus.on('jumped', () => { if (me) { me.days = {}; me.from = null; load(true); } });
bus.on('frame', () => { if (me && me.ask && cardOn('right') === me.card) me.ask.can(); });        // (asking is for the town as it is now, and for a town whose chat model writes)
bus.on('status', () => { if (me && me.ask && cardOn('right') === me.card) me.ask.can(); });
