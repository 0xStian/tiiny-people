/* The Tiiny's card: what the device is doing right now, which of its models think for the town and how much each
   has been asked and for what, the latest requests word for word, and what a viewer may set. */
import { A, el, bus, get, post, pretty, when, cap, plural, onlooker } from '../util.js';
import { icon } from '../icons.js';
import { openCard, cardOn } from './base.js';
import { npuBar, barList, hourColumns } from '../charts.js';
import { notice } from '../hud.js';
import { openSetup } from '../setup.js';

let me = null;
const short = m => String(m || '').split('/').pop();
const ROLE = {decision: ['Decides', 'every choice an inhabitant makes', 'choices'], chat: ['Writes', 'plans, talk, thoughts, names', 'things written'],
  embedding: ['Remembers', 'what comes to mind, by meaning', 'memories'], voice: ['Speaks', 'what is said aloud', 'lines spoken']};
const DOES = {decision: 'decides', chat: 'writes', embedding: 'remembers', voice: 'speaks', copier: 'speaks each line in its speaker’s own voice', picture: 'paints a picture'};
const PURPOSE = {choice: 'choices', which: 'second questions', consent: 'asked to raise a child', vote: 'votes on a custom', propose: 'which custom to propose', answer: 'answers to your questions', tale: 'stories by the fire', plan: 'plans', talk: 'talks', reflect: 'evening thoughts',
  custom: 'proposals', name: 'names for buildings', child: 'names for children', found: 'words at a new site', bio: 'portraits', chronicle: 'the chronicle', memory: 'memories stored',
  recall: 'looked up by meaning', speech: 'lines spoken aloud', judge: 'talks weighed', alike: 'lines compared by meaning', saga: 'lives told', muse: 'passing thoughts',
  debate: 'what is called out at the assembly', dispute: 'quarrels had out before the town', plea: 'what a stranger asks of the town', present: 'newborns shown to the town', toast: 'toasts at a feast',
  eulogy: 'words at a grave', town: 'answers of the town', wish: 'wishes spoken aloud', thanks: 'thanks for what came', stand: 'words of those who stand for an office', elect: 'voices for an office', vows: 'vows at a wedding', trade: 'trades chosen on coming of age',
  verse: 'verses of the town’s song', carve: 'words for the stone', year: 'names for the years', paint: 'paintings of the town'};
const ONE = {choice: 'a choice', which: 'which one', consent: 'a yes or no', vote: 'a vote', propose: 'which custom', answer: 'an answer to you', tale: 'a story by the fire', plan: 'a plan', talk: 'a talk', reflect: 'an evening thought', custom: 'a proposal',
  name: 'a name', child: 'a child’s name', found: 'words at a new site', bio: 'a portrait', chronicle: 'the chronicle', memory: 'a memory', recall: 'a look into memory', speech: 'a voice',
  judge: 'a talk weighed', alike: 'a line compared', saga: 'a life told', muse: 'a passing thought', debate: 'the assembly’s answers', dispute: 'a quarrel had out', plea: 'a stranger’s plea', present: 'a newborn shown',
  toast: 'a toast', eulogy: 'words at a grave', town: 'an answer of the town', wish: 'a wish', thanks: 'thanks for what came', stand: 'words of one who stands for an office', elect: 'a voice for an office', vows: 'a vow', trade: 'a trade chosen',
  verse: 'a verse', carve: 'words for the stone', year: 'a year’s name', paint: 'a painting'};
const WRITING = {saga: b => `the story of ${b}’s life`, talk: b => `what ${b} says`, plan: b => `${b}’s plan`, reflect: b => `what ${b} makes of the day`, custom: b => `a custom ${b} proposes`, name: b => `a name ${b} gives`,
  found: b => `what ${b} says at the new site`, bio: b => `a portrait of ${b}`, chronicle: () => 'the day’s chronicle', muse: b => `what goes through ${b}’s mind`, assembly: b => `the assembly: what ${b} proposes, and what the others call out`};
const BUDGETS = [[15000, 'Calm'], [30000, 'Normal'], [60000, 'Lively']];

/* The chat models on the Tiiny that wrote a town's talk more naturally than the one this town uses, when they were
   compared (scheduler.ABOUT says so of each): the best first. */
export const betterChat = (fits, model) => { const mine = (fits.find(f => f.id === model) || {}).about || ''; return /more naturally/.test(mine) ? [] : fits.filter(f => f.about && f.id !== model && /more naturally/.test(f.about)); };

export function openTiiny() {
  const card = openCard('right', 'tiiny', {title: 'The Tiiny', ic: 'tiiny', onClose: () => { if (me && me.card === card) { clearInterval(me.timer); me = null; } }});
  me = {card, sig: '', range: 'used', open: null, words: {}, data: null};
  me.timer = setInterval(load, 3000);
  load();
}
async function load() {
  const mine = me; if (!mine) return;
  const data = await get('/api/tiiny');
  if (me !== mine) return;
  mine.data = data; render();
}

function atWork(S, look) {
  const th = S.thoughts, model = short(S.tiiny && S.tiiny.models.chat);
  if (S.paused) return el('div', 'atwork stands', el('span', 'dot'), el('div', '', 'The town stands still', el('small', '', S.why)));
  if (th && th.doing) {
    const what = (WRITING[th.doing.kind] || (() => 'something'))(pretty(th.doing.bot));
    return el('div', 'atwork on', el('span', 'dot'), el('div', '', `${model} is writing ${what}`, el('small', '', th.waiting ? `${plural(th.waiting, 'more thought')} waiting` : 'nothing else is waiting')));
  }
  const busy = look && look.busy.find(b => b.app === 'Tiiny People');
  if (busy) return el('div', 'atwork on', el('span', 'dot'), el('div', '', `${short(busy.model)} is ${busy.what === 'systemone' ? 'deciding for someone' : 'at work for the town'}`, el('small', '', 'right now')));
  return el('div', 'atwork', el('span', 'dot'), el('div', '', 'Quiet just now', el('small', '', 'the minds wait for the next thing to decide or to say')));
}

function render() {
  const mine = me, d = mine.data, S = A.S;
  if (!d) return;
  const sig = JSON.stringify([d.minds, d.look, d.used, d.today, d.hours, d.recent.slice(0, 12).map(r => r.n), S.paused, S.why, S.thoughts && S.thoughts.doing, S.tiiny && [S.tiiny.held, S.tiiny.hour, S.tiiny.budget, S.tiiny.models], mine.range, mine.open, Object.keys(mine.words).length]);
  if (sig === mine.sig) return;
  mine.sig = sig;
  const out = [], body = mine.card.body, top = body.scrollTop;
  if (d.minds !== 'tiiny') {
    body.replaceChildren(el('p', '', 'This town runs on stand-in minds: simple rules and chance. No Tiiny is asked.'), el('p', 'muted', 'Under Settings you can let the Tiiny think for it.'));
    return;
  }
  const look = d.look, t = S.tiiny || d.status.tiiny;
  if (look.device && look.device.name) out.push(el('p', 'muted', icon('tiiny', 16), ` ${look.device.name}` + (look.device.os ? ` · TiinyOS ${look.device.os}` : '')));
  out.push(el('h3', '', 'Right now'), atWork(S, look));

  // the NPU: what is loaded, whose it is, what is free
  out.push(el('h3', '', 'Its NPU'));
  if (!look.reachable) out.push(el('p', 'muted', look.why));
  else {
    const models = look.models.map(m => ({share: m.share, role: m.role, name: short(m.id) + (m.loading ? ' (loading)' : ''), what: m.role ? `${DOES[m.role]} for the town` + (m.ours ? '' : ', was already loaded') : 'loaded by someone else'}));
    out.push(...npuBar(models));
    const others = [...new Set(look.busy.filter(b => b.app !== 'Tiiny People').map(b => b.app))];
    out.push(el('p', 'tiny', (look.memory ? `${look.memory[0]} of ${look.memory[1]} GB of its memory in use. ` : '') + (others.length ? `Working on it right now: ${others.join(', ')}. The town waits.` : 'The shares of loaded models may add up to 100%.')));
  }

  // who thinks for the town, with another model to choose where the Tiiny has one
  out.push(el('h3', '', 'Who thinks for the town'));
  for (const [role, model] of Object.entries(t.models)) {
    const [verb, what] = ROLE[role] || [role, ''], fits = (look.fits && look.fits[role]) || [];
    let pick = el('b', '', model ? short(model) : 'not chosen yet');
    if (fits.length > 1 && !onlooker()) {
      pick = el('select', 'pick'); pick.setAttribute('aria-label', `The model that ${DOES[role]}`);
      for (const f of fits) { const o = el('option', '', `${short(f.id)} (${f.share}%)`); o.value = f.id; o.selected = f.id === model; if (f.about) o.title = f.about; pick.append(o); }
      pick.onchange = async () => { pick.disabled = true; const r = await post('/api/settings', {models: {[role]: pick.value}}); if (r.error) notice({kind: 'abandoned', ic: 'info', text: r.error}); mine.sig = ''; load(); };
    }
    const about = (fits.find(f => f.id === model) || {}).about, better = role === 'chat' ? betterChat(fits, model) : [];
    let swap = null;
    if (better.length && !onlooker()) {                 // a model on this Tiiny that wrote a town's talk better when the two were compared: one press, and it writes this town's words
      swap = el('button', 'btn small go', `Let ${short(better[0].id)} write`); swap.type = 'button'; swap.title = `The town gives ${short(model)} back and loads ${short(better[0].id)}: its talk, plans and thoughts are written by that one from then on.`;
      swap.onclick = async () => { swap.disabled = true; const r = await post('/api/settings', {models: {chat: better[0].id}}); if (r.error) notice({kind: 'abandoned', ic: 'info', text: r.error}); mine.sig = ''; load(); };
    }
    out.push(el('div', 'house', el('div', 'what', el('span', `swatch r-${role}`), ' ', verb, el('small', '', what)), el('div', '', pick, t.ours.includes(model) ? el('div', 'tiny', 'loaded by the town') : null,
      about ? el('div', 'tiny', cap(about) + '.') : null, better.length ? el('div', 'tiny', `On this Tiiny too: ${better.map(f => `${short(f.id)}, which ${f.about}`).join('; ')}.`) : null, swap ? el('div', 'swap', swap) : null)));
  }

  if (d.status.mode === 'decisions') {
    const full = el('button', 'btn small go', 'Give it full minds'); full.type = 'button';
    full.onclick = async () => { full.disabled = true; const r = await post('/api/worlds/minds', {minds: 'tiiny'}); if (r.error) { full.disabled = false; return notice({kind: 'abandoned', ic: 'info', text: r.error}); } location.reload(); };
    out.push(el('div', 'custom', icon('info', 18), el('div', '', 'This is a silent town: only the decision model is used, so nobody plans or speaks. ', A.app && A.app.worlds && !onlooker() ? full : null)));
  }
  // what each model did
  const range = el('div', 'seg');
  for (const [key, label] of [['used', 'Since the world began'], ['today', 'Today']]) { const b = el('button', 'btn small' + (mine.range === key ? ' on' : ''), label); b.type = 'button'; b.onclick = () => { mine.range = key; render(); }; range.append(b); }
  out.push(el('h3', '', 'What each model did'), range);
  const rows = d[mine.range];
  if (!rows.length) out.push(el('p', 'muted', 'Nothing yet.'));
  for (const role of ['decision', 'chat', 'embedding', 'voice']) {
    const mineRows = rows.filter(r => r.role === role);
    if (!mineRows.length) continue;
    const n = mineRows.reduce((s, r) => s + r.n, 0), secs = mineRows.reduce((s, r) => s + r.seconds, 0), read = mineRows.reduce((s, r) => s + r.read, 0), written = mineRows.reduce((s, r) => s + r.written, 0);
    const bits = [`${n.toLocaleString()} requests`, `${(secs / n).toFixed(secs / n < 10 ? 2 : 0)} s each`];
    if (written) bits.push(`${written.toLocaleString()} tokens written`);
    if (read) bits.push(`${read.toLocaleString()} read`);
    const byPurpose = {};
    for (const r of mineRows) byPurpose[r.purpose] = (byPurpose[r.purpose] || 0) + r.n;
    out.push(el('div', `did r-${role}`, el('div', 'head', el('span', 'swatch'), [...new Set(mineRows.map(r => short(r.model)))].join(', '), el('small', '', bits.join(' · '))),
      barList(Object.entries(byPurpose).sort((a, b) => b[1] - a[1]).map(([p, k]) => [PURPOSE[p] || p || 'other', k]), `r-${role}`)));
  }

  // the last day, hour by hour: two small charts, each with its own scale
  out.push(el('h3', '', 'The last 24 hours'), el('p', 'tiny', 'Choices made each hour'), hourColumns(d.hours, h => h.decision, 'r-decision', 'choices'),
    el('p', 'tiny', 'Things written each hour'), hourColumns(d.hours, h => h.chat, 'r-chat', 'things written'));
  const table = el('details', 'table'), tb = el('table'), th = el('tr');
  ['Hour', 'Choices', 'Written', 'Tokens written'].forEach(h => th.append(el('th', '', h))); tb.append(th);
  d.hours.slice().reverse().forEach(h => { const tr = el('tr'); [`${String(new Date(h.hour * 3600e3).getHours()).padStart(2, '0')}:00`, h.decision, h.chat, h.written].forEach(v => tr.append(el('td', '', String(v)))); tb.append(tr); });
  table.append(el('summary', '', 'As a table'), el('div', '', tb)); out.push(table);

  // the hour's budget
  const fill = el('b'); fill.style.width = `${Math.min(100, t.hour / t.budget * 100)}%`; fill.style.background = t.hour > t.budget ? 'var(--warn)' : 'var(--s2)';
  const budget = el('div', 'seg');
  for (const [n, label] of BUDGETS) { const b = el('button', 'btn small' + (t.budget === n ? ' on' : ''), label); b.type = 'button'; b.title = `${n.toLocaleString()} tokens an hour`; b.onclick = async () => { await post('/api/settings', {budget: n}); mine.sig = ''; load(); }; b.disabled = onlooker(); budget.append(b); }
  out.push(el('h3', '', 'How much it may write in an hour'), el('div', 'need', icon('chat', 18), el('div', 'meter', fill), el('span', '', `${t.hour.toLocaleString()} of ${t.budget.toLocaleString()} tokens`)), budget,
    el('p', 'tiny', 'Over that, the town keeps its evening thoughts, proposals and portraits to itself. Plans and talk go on.'));

  // the Tiiny's own count
  if (look.count) out.push(el('h3', '', 'The Tiiny’s own count'), el('div', 'tiles', el('div', 'tile', el('b', '', look.count.today.requests.toLocaleString()), el('span', '', 'chat requests today')),
    el('div', 'tile', el('b', '', (look.count.today.read + look.count.today.written).toLocaleString()), el('span', '', 'tokens today')), el('div', 'tile', el('b', '', look.count.ever.toLocaleString()), el('span', '', 'tokens ever'))),
    el('p', 'tiny', 'What the device itself has counted under the name “Tiiny People”: chat only, and every town that ever used this Tiiny.'
      + (look.count.former ? ` ${look.count.former.toLocaleString()} of the tokens were counted under “Terrarium”, as this program was called before: the device keeps them under that name.` : '')));

  // the latest requests, each with its words on a click
  out.push(el('h3', '', 'The latest requests'));
  for (const r of d.recent.slice(0, 25)) {
    const at = new Date(r.at * 1000), clock = [at.getHours(), at.getMinutes(), at.getSeconds()].map(v => String(v).padStart(2, '0')).join(':');
    const row = el('div', 'asked', el('time', '', clock), el('span', '', el('span', `swatch r-${r.role}`), ` ${cap(ONE[r.purpose] || r.purpose || 'a request')}` + (r.bot ? ` for ${pretty(r.bot)}` : '')),
      el('small', '', `${r.seconds.toFixed(r.seconds < 10 ? 2 : 0)} s` + (r.written ? ` · ${r.written} tokens` : '')));
    row.title = `${short(r.model)}, on ${when(r.tick)}. Click for the words.`;
    row.onclick = async e => { if (e.target.closest('.words')) return; mine.open = mine.open === r.n ? null : r.n; if (mine.open && !mine.words[r.n]) mine.words[r.n] = await get(`/api/ask?n=${r.n}`); render(); };
    if (mine.open === r.n && mine.words[r.n]) { const w = mine.words[r.n]; row.append(el('div', 'words', el('b', '', `${short(r.model)} was told`), w.prompt || '(no longer kept)', el('b', '', 'and answered'), r.role === 'decision' ? odds(w.answer) : w.answer || '(nothing to show)')); }
    out.push(row);
  }
  out.push(el('p', 'tiny', 'The latest 3,000 are kept in the world’s file, word for word.'));

  const b = el('button', 'btn' + (t.held ? ' go' : ''), icon(t.held ? 'play' : 'pause', 16), t.held ? 'Resume' : 'Let go of the Tiiny'); b.type = 'button';
  b.title = t.held ? 'Use the Tiiny again' : 'Unload the models the town loaded, and stand still until you press Resume';
  b.onclick = async () => { b.disabled = true; await post(t.held ? '/api/resume' : '/api/release'); mine.sig = ''; load(); };
  if (!onlooker()) out.push(el('h3', '', 'Sharing it'), el('p', 'muted', 'The town steps aside by itself when another app uses the Tiiny. To free the device at once:'), el('p', '', b));
  if (A.app && A.app.worlds && !onlooker()) { const s = el('button', 'link', 'Another Tiiny, logging in, what it has for a town'); s.type = 'button'; s.onclick = () => openSetup(); out.push(el('p', '', s)); }
  const wasOpen = body.querySelector('details.table[open]');
  body.replaceChildren(...out);
  if (wasOpen) body.querySelector('details.table').open = true;
  body.scrollTop = top;
}

/* A decision model's answer in words: the odds it gave, the likeliest first. */
function odds(answer) {
  try {
    const q = Object.values(JSON.parse(answer))[0];
    return Object.entries(q).sort((a, b) => b[1] - a[1]).map(([k, p]) => `${Math.round(p * 100)} in 100: ${k}`).join('\n');
  } catch (e) { return answer || ''; }
}
bus.on('status', () => { if (me && cardOn('right') === me.card) render(); });
