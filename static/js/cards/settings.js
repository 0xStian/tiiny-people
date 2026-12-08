/* What the viewer may set for themselves. Kept in this browser. */
import { A, el, bus, post, kept, homeLink, onlooker } from '../util.js';
import { icon } from '../icons.js';
import { openCard, cardOn } from './base.js';
import { runs, sharp } from '../world.js';

export const prefs = {action: false, sound: false, thoughts: 'all', passing: true, work: true, sharp: false, ...JSON.parse(kept.get(':prefs') || '{}')};
prefs.sound = false;               // a page always starts silent: a browser lets sound begin only from a press
if (!['all', 'mine', 'off'].includes(prefs.thoughts)) prefs.thoughts = 'all';
A.thoughts = prefs.thoughts;       // whose thoughts are shown over heads (the town's canvas reads it from here)
sharp.auto = !prefs.sharp;         // the picture may be made of fewer pixels where a browser cannot keep up, unless "always sharp" is chosen
export const savePrefs = () => kept.set(':prefs', JSON.stringify(prefs));
const save = savePrefs;

let voiceLine = null, runLine = null;
/* How it runs, in a sentence or two: so that "it is not smooth" can be told apart into the picture and the town's minutes. */
function running() {
  const r = runs(), pace = A.S.passing ? 0 : (A.S.auto ? 0 : A.S.pace) || 0;
  return `${r.fps} pictures a second; one takes ${r.ms} ms to work out` + (r.kept ? '' : ' (drawn tile by tile: this close, or a very large picture)') + '.'
    + (r.every ? ` A minute of the town arrives every ${r.every.toFixed(2)} s` + (pace ? ` (set: ${pace} s)` : '') + `, the longest wait of the last dozen was ${r.longest.toFixed(1)} s.` : '')
    + (r.sharp < 1 ? ` The picture is kept at ${Math.round(r.sharp * 100)}% of this screen’s sharpness, because the browser could not hold 45 pictures a second at full sharpness.` : '')
    + waiting();
}
/* How long they stand waiting for their next choice, in the town's own minutes: the decision model answers them one or
   two at a time, so the more of them there are and the faster the town runs, the longer each waits. */
export function waiting() {
  const c = A.S.choices, spt = A.W.seconds_per_tick || A.S.pace || 2;
  if (!c || !c.n || A.S.passing) return '';
  const mins = s => { const m = s / spt; return m < 1.5 ? 'about a world minute' : `${Math.round(m)} world minutes`; };
  return ` Whoever has finished something waits ${mins(c.median)} for the next choice (${c.median.toFixed(1)} s; one in ten over ${c.slow.toFixed(1)} s): the Tiiny answers ${Math.round(c.a_minute)} choices a minute, ${c.waiting ? `and ${c.waiting} ${c.waiting === 1 ? 'is' : 'are'} waiting now` : 'and nobody is waiting now'}.`
    + (A.S.auto ? (A.S.brisk > 0.55 ? ` Auto runs the town at ${(2 / A.S.brisk).toFixed(1)}× for it instead of 4×.` : '')
      : c.median / spt >= 7 ? ' The Tiiny answers no faster than that. With Auto the town runs as fast as it can choose for all of them, and nobody stands for long.' : '');
}
setInterval(() => { if (runLine && runLine.isConnected) runLine.textContent = running(); }, 1000);
bus.on('status', () => { if (voiceLine && voiceLine.isConnected) voiceLine.say(); });
bus.on('prefs', () => { if (voiceLine && voiceLine.isConnected) voiceLine.say(); });

/* Who else can open this page, and what they may do there. The program serves it to the network unless it was
   started with --local; other devices watch, unless it was started with --open (a container always is). */
function others() {
  const app = A.app || {}, p = el('p', 'muted'); p.id = 'others';
  if (onlooker()) { p.textContent = 'You are watching this town from another device: you see all of it, and nothing here changes it. Its speed, questions to its inhabitants, its worlds and its Tiiny are in the hands of the computer that runs it.'; return p; }
  if (!app.hosted) { p.textContent = 'This town is served to this computer only (it was started with --local).'; return p; }
  // Where: the addresses the program found for this computer; in a container (which can't know them), the address this
  // very page was opened at, if that is not the machine's name for itself.
  const where = (app.addresses || []).map(ip => `http://${ip}:${app.port}/`), self = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);
  if (!where.length && !self) where.push(`${location.origin}/`);
  const at = where.length ? where.join(' or ') : `this ${app.container ? 'machine' : 'computer'}’s address, port ${location.port || app.port}`;
  p.append(app.open ? `Every device on your network can open this town at ${at} and do everything you can here. There is no password.`
    : `Other devices on your network can watch this town at ${at}. They see all of it and change nothing. Started with --open, the program lets them do everything; with --local, it serves this computer only.`);
  return p;
}

export function openSettings() {
  const card = openCard('right', 'settings', {title: 'Settings', ic: 'gear'});
  const toggle = (key, label, about) => {
    const b = el('button', 'btn' + (prefs[key] ? ' on' : ''), icon(prefs[key] ? 'check' : 'close', 15), prefs[key] ? 'On' : 'Off'); b.type = 'button';
    b.onclick = () => { prefs[key] = !prefs[key]; save(); b.className = 'btn' + (prefs[key] ? ' on' : ''); b.replaceChildren(icon(prefs[key] ? 'check' : 'close', 15), prefs[key] ? 'On' : 'Off'); bus.emit('prefs'); };
    return el('div', 'house', el('div', 'what', label, el('small', '', about)), b);
  };
  const kinds = {tiiny: ['Full minds', 'The Tiiny chooses, plans, talks and remembers (three models).'], decisions: ['Silent town', 'The Tiiny only chooses (one model): nobody plans or speaks.'],
    'stand-in': ['No Tiiny', 'Simple rules and chance decide; nobody speaks.']};
  const who = el('div', 'opts'), means = el('p', 'tiny', kinds[A.W.mode || 'tiiny'][1]);
  for (const [key, [label, about]] of Object.entries(kinds)) {
    const b = el('button', 'btn' + (key === (A.W.mode || 'tiiny') ? ' on' : ''), label); b.type = 'button'; b.title = about;
    b.onclick = async () => {
      if (key === A.W.mode) return;
      for (const o of who.children) o.disabled = true;
      means.textContent = 'Changing who thinks: the town stops for a moment…';
      const r = await post('/api/worlds/minds', {minds: key});
      if (r.error) { means.textContent = r.error; for (const o of who.children) o.disabled = false; return; }
      location.reload();
    };
    who.append(b);
  }
  if (A.app && A.app.worlds && !onlooker()) card.body.append(el('h3', '', 'Who thinks for this town'), who, means);
  if ((A.W.mode || 'tiiny') === 'tiiny' && A.S.tiiny) {       // voices need the Tiiny's voice model beside the other three
    const on = () => !!A.S.voices, v = el('button', 'btn' + (on() ? ' on' : ''), icon(on() ? 'check' : 'close', 15), on() ? 'On' : 'Off'); v.type = 'button';
    const how = el('p', 'tiny');
    how.say = () => {                                         // where the voices stand, in a sentence
      const t = A.S.tiiny || {};
      how.textContent = !on() ? 'The Tiiny’s voice model speaks what the inhabitants say to each other. Each of them gets a voice of their own (a woman’s for a she, a man’s for a he), and keeps it.'
        : t.voices === 'none' ? 'This Tiiny has no voice model yet. Get one on the welcome page, under Tiiny: the smallest (supertonic-3) takes none of the NPU.'
        : !t.voice_ready ? (t.voice_why || 'The voice model is being got ready…')
        : !prefs.sound ? 'Ready. Switch on the speaker button at the top to hear them: voices are only made while someone listens.'
        : t.voices === 'named' ? 'Each inhabitant has a voice of their own: one of the model’s five women’s voices for a she and one of its five men’s for a he, played a little higher or lower for each, and kept in the world’s file. A line takes a second or two to speak.'
        : t.voices === 'copied' ? 'A voice was made for each inhabitant once and is kept in the world’s file; every line is spoken in it. That takes several seconds a line.'
        : t.voices === 'described' ? 'Each line is made anew from a description of its speaker’s voice, so a voice can change from line to line. With a model that copies a voice on the Tiiny as well (…-Base), each inhabitant keeps one; a model with voices of its own (supertonic-3) is quicker still.'
        : 'They share one voice, played higher or lower for each.';
    };
    v.onclick = async () => { v.disabled = true; const want = !on(); await post('/api/settings', {voices: want}); A.S.voices = want; v.disabled = false; v.className = 'btn' + (want ? ' on' : ''); v.replaceChildren(icon(want ? 'check' : 'close', 15), want ? 'On' : 'Off'); how.say(); };
    how.say(); voiceLine = how;
    v.disabled = onlooker();           // (a watching device hears them; whether they are made is the town's own setting)
    card.body.append(el('h3', '', 'Voices'), el('div', 'house', el('div', 'what', 'Speak aloud', el('small', '', 'what they say, in a voice of their own')), v), how);
  }
  // whose thoughts show over heads: a plan, an evening thought, what one makes of a neighbour, and what came of a talk
  const WHOSE = [['all', 'Everyone’s', 'Up to three at a time; the others show a small thought sign you can point at.'], ['mine', 'Only who I follow', 'Only the inhabitant whose card is open.'],
    ['off', 'Off', 'Nothing is shown over heads but what is said aloud.']];
  const whose = el('div', 'seg'), whoseSays = el('p', 'tiny', WHOSE.find(w => w[0] === prefs.thoughts)[2]);
  for (const [key, label, about] of WHOSE) {
    const b = el('button', 'btn small' + (key === prefs.thoughts ? ' on' : ''), label); b.type = 'button'; b.title = about;
    b.onclick = () => { prefs.thoughts = A.thoughts = key; save(); for (const o of whose.children) o.classList.toggle('on', o === b); whoseSays.textContent = about; bus.emit('prefs'); };
    whose.append(b);
  }
  const full = (A.W.mode || 'tiiny') === 'tiiny' && A.S.tiiny;
  // a night in which the whole town sleeps passes quickly: a setting of the world, not of this browser
  const mark = b => { b.className = 'btn' + (A.S.quick ? ' on' : ''); b.replaceChildren(icon(A.S.quick ? 'check' : 'close', 15), A.S.quick ? 'On' : 'Off'); };
  const quick = el('button', 'btn'); quick.type = 'button'; quick.id = 'quick'; mark(quick); quick.disabled = onlooker();
  quick.onclick = async () => { quick.disabled = true; const r = await post('/api/pace', {quick: !A.S.quick}); if (!r.error) A.S.quick = r.quick; quick.disabled = false; mark(quick); };
  card.body.append(el('h3', '', 'Watching'), toggle('action', 'Follow the action', 'the camera goes to where something happens; the Watch button at the top does the same, with the page out of the way'),
    el('div', 'house', el('div', 'what', 'Quick nights', el('small', '', 'while the whole town sleeps and nothing stirs, a night passes in about twenty seconds')), quick),
    el('div', 'house', el('div', 'what', 'Thoughts over heads', el('small', '', 'in a bubble, as they are had')), whose), whoseSays);
  if (full) card.body.append(toggle('passing', 'Passing thoughts', 'for whoever you follow, the Tiiny writes what goes through their mind'),
    el('p', 'tiny', 'A short request to the chat model whenever the one you follow starts something new, twelve seconds apart at the least. None is written once the chat model has used six tenths of its hourly budget.'));
  card.body.append(el('h3', '', 'Sound'), toggle('work', 'Sounds of work', 'the axe, the pick, the hammer, the hoe: of several at the same work, the nearest is heard'));
  runLine = el('p', 'tiny', running()); runLine.id = 'runs';
  const keen = toggle('sharp', 'Always sharp', 'never make the picture of fewer pixels, even where the browser cannot keep up');
  keen.querySelector('button').addEventListener('click', () => { sharp.auto = !prefs.sharp; if (prefs.sharp) sharp.at = 0; });
  card.body.append(el('h3', '', 'How it runs'), runLine, keen);
  if (full && A.S.tiiny.painter) {         // a painting at the end of each season (on the Tiiny's picture model), or only when asked for
    const mark = b => { b.className = 'btn' + (A.S.paint ? ' on' : ''); b.replaceChildren(icon(A.S.paint ? 'check' : 'close', 15), A.S.paint ? 'On' : 'Off'); };
    const b = el('button', 'btn'); b.type = 'button'; b.id = 'paintings'; mark(b); b.disabled = onlooker();
    b.onclick = async () => { b.disabled = true; const r = await post('/api/settings', {paint: !A.S.paint}).catch(() => ({error: 'The town could not be reached.'})); if (!r.error) A.S.paint = r.paint; b.disabled = false; mark(b); };
    card.body.append(el('h3', '', 'Paintings'), el('div', 'house', el('div', 'what', 'Each season', el('small', '', `one of them paints the town when a season ends, with ${A.S.tiiny.painter.split('/').pop()}`)), b),
      el('p', 'tiny', 'The town stands still for the twenty seconds or so a painting takes, and the picture model is given back afterwards. A painting can also be asked for on the Ours tab of the town’s card.'));
  }
  if (A.W.hard != null) {                  // hard times: fevers and calamities, for this town, from now on
    const row = el('div', 'sortby hardness'), say = el('p', 'tiny');
    const words = {none: 'None: no fevers, no calamities.', some: 'Some: now and then a fever, and in about every second season a flood, a fire, a drought or a blizzard, announced a day ahead.',
      many: 'Many: fevers more often, and a calamity in nearly every season.'};
    const show = () => { for (const b of row.querySelectorAll('button')) b.className = 'btn small' + (b.dataset.hard === (A.W.hard || 'none') ? ' on' : ''); say.textContent = words[A.W.hard || 'none'] + (A.W.hard && A.W.hard !== 'none' ? ' Whoever falls ill is seen through with rest, company and a remedy; the old and the hungry can die of a fever.' : ''); };
    for (const [key, label] of [['none', 'None'], ['some', 'Some'], ['many', 'Many']]) {
      const b = el('button', 'btn small', label); b.type = 'button'; b.dataset.hard = key; b.disabled = onlooker() || !A.live;
      b.onclick = async () => { b.disabled = true; const r = await post('/api/hard', {hard: key}).catch(() => ({error: 'The town could not be reached.'})); b.disabled = false; if (!r.error) { A.W.hard = r.hard; show(); } else say.textContent = r.error; };
      row.append(b);
    }
    show();
    card.body.append(el('h3', '', 'Hard times'), row, say, el('p', 'tiny', onlooker() ? 'Changed on the computer that runs the town.' : 'For this town, from now on. What has begun runs its course.'));
  }
  card.body.append(
    el('h3', '', 'This world'), el('p', 'muted', `“${A.W.name}”, grown from seed ${A.W.seed}. Its file is ${A.W.file_mb} MB.`),
    el('h3', '', 'Looking around'), el('p', 'muted', 'Drag to move, scroll or pinch to zoom. Click an inhabitant to follow her or him, a building to read about it. Drag the ribbon at the bottom to go back in time.'),
    (() => { const b = el('button', 'btn small', icon('picture', 15), el('span', 'label', 'Save this view as a picture')); b.type = 'button'; b.id = 'snap'; b.title = 'The town as you see it now, without the page around it'; b.onclick = () => bus.emit('picture'); return b; })(),
    el('h3', '', onlooker() ? 'This device' : 'Other devices'), others(),
    el('h3', '', 'This program'), (() => { const p = el('p', 'muted', `Tiiny People ${(A.app && A.app.version) || ''}. Its guide, its changes and the place to report a problem: `, homeLink(), '.'); p.id = 'madeby'; return p; })());
}
