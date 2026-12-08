/* The Sky tab of the town's card: what whoever watches the town can do to it (one deed a world day: rain, a clear
   sky, a gift by the fire, a sign), what the town asks for, and what each of them makes of it all.
   Everything on it comes from /api/sky (town/story.py), for now or for the moment of the past that is shown; a deed
   and an answered wish go to the world as commands (/api/deed, /api/grant), and only from the computer that runs it. */
import { A, el, bus, get, post, cap, when, plural, pretty, onlooker, WISH } from '../util.js';
import { icon } from '../icons.js';
import { chip } from '../faces.js';

const DEEDS = [['rain', '', 'rain', 'Send rain'], ['clear', '', 'sun', 'Clear the sky'], ['gift', 'food', 'food', 'Leave food'], ['gift', 'wood', 'wood', 'Leave wood'], ['gift', 'stone', 'stone', 'Leave stone'], ['sign', '', 'star', 'Show a sign']];
const MIND = [['sure', 'Certain', 'that someone watches, and answers'], ['yes', 'Believe', 'that someone watches'], ['wonders', 'Wonder', 'whether someone does'], ['no', 'Rain is only rain', 'nobody watches']];
const clock = t => when(t, true);
const link = (label, title, fn) => { const b = el('button', 'link', label); b.type = 'button'; b.title = title; b.onclick = fn; return b; };

/* What a deed does, in a few words under its button. */
function does(d, deed, what) {
  if (deed === 'rain') return `Rain until ${clock(d.until)}: fields and berries grow faster. In winter it is snow.`;
  if (deed === 'clear') return `A clear sky until ${clock(d.until)}, whatever was coming.`;
  if (deed === 'gift') return `A crate with ${d.gifts[what]} ${what} by the fire: it goes to the store.`;
  return d.night ? 'A light with a long tail crosses the night sky.' : 'A rainbow stands over the town, though no rain fell.';
}
/* What was done or asked lately, in a line. */
function told(e) {
  if (e.k === 'deed') {
    const what = {rain: e.sky === 'snow' ? 'Snow' : 'Rain', clear: 'A clear sky', gift: `A crate with ${e.n} ${e.what}`, sign: e.sign === 'comet' ? 'A light in the night sky' : 'A rainbow'}[e.deed] || 'A deed';
    return [e.deed === 'rain' ? 'rain' : e.deed === 'clear' ? 'sun' : e.deed === 'gift' ? 'box' : 'star', `${what}${e.wish ? ', in answer to a wish' : ''}: ${e.saw ? plural(e.saw, 'inhabitant') + ' saw it' : 'nobody was awake to see it'}.`];
  }
  if (e.k === 'wish') return ['chat', `${pretty(e.bot)} asked for ${WISH[e.kind] || e.what}, ${e.at === 'shrine' ? 'at the shrine' : 'by the fire'}.`];
  if (e.k === 'granted') return ['heart', `What ${pretty(e.bot)} had asked for came` + (e.by === 'deed' ? '.' : ' by itself, and was taken for an answer.')];
  return ['cloud', `${pretty(e.bot)} had asked for ${WISH[e.kind] || e.what}, and nothing came.`];
}

export async function showSky(mine, still) {
  const d = await get(`/api/sky?t=${A.live ? 'live' : A.cur.t}`);
  if (!still()) return;
  const sig = JSON.stringify([d, A.live, onlooker(), mine.said || '', Object.keys(A.names).length]);
  if (sig === mine.sig) return;
  mine.sig = sig;
  const out = [], town = A.W.name;
  if (d.off) { mine.pane.replaceChildren(el('p', 'empty', 'This world knows nothing of whoever watches it.')); return; }
  if (!A.live) out.push(el('p', 'tiny past-note', `As it stood on ${when(A.cur.t)}.`));
  const [yes, of] = d.believers;
  out.push(el('p', 'bio', !d.deeds ? `Nobody in ${town} knows that anyone watches. One thing a day can be done to the town that nobody there can explain. What they make of it is theirs.`
    : d.name ? `${town} calls whoever watches over it ${d.name}. ${yes} of its ${of} grown inhabitants believe that someone does.`
    : `${yes} of the ${of} grown inhabitants of ${town} believe that someone watches over it. They have no name for that someone yet.`));

  // -- a deed
  const can = A.live && !onlooker();
  out.push(el('h3', '', 'A deed'));
  out.push(el('p', 'muted', !A.live ? 'You are looking at the past: a deed is done in the present.' : onlooker() ? 'Deeds are done on the computer that runs the town.'
    : d.left ? (d.each === 1 ? 'One a day: today’s is still to be done.' : `${d.left} of today’s ${d.each} are still to be done.`) : 'Done for today. The next one tomorrow.'));
  const grid = el('div', 'deeds');
  for (const [deed, what, ic, label] of DEEDS) {
    const why = d.can[deed], b = el('button', 'btn small', icon(ic, 15), label); b.type = 'button'; b.dataset.deed = deed + (what ? ':' + what : '');
    b.disabled = !can || !!why; b.title = !can ? '' : why || does(d, deed, what);
    b.onclick = async () => {
      b.disabled = true;
      const r = await post('/api/deed', {deed, what}).catch(() => ({error: 'The town could not be reached.'}));
      mine.said = r.error || 'It is done.'; mine.sig = ''; showSky(mine, still);
    };
    const cannot = can && why && d.left;           // (it can't be done just now, for a reason of its own: the sky is that way already)
    grid.append(el('div', 'deed' + (cannot ? ' off' : ''), b, el('small', '', cannot ? why : does(d, deed, what))));
  }
  out.push(grid);
  if (mine.said) out.push(el('p', 'tiny deed-said', mine.said));
  if (d.dreams) out.push(el('p', 'tiny', 'A dream can be sent to one of them as well, once a day: from that inhabitant’s card.'));

  // -- what they ask for
  out.push(el('h3', '', 'Wishes'));
  for (const w of d.wishes) {
    const [deed, what] = {rain: ['rain', ''], clear: ['clear', ''], food: ['gift', 'food'], wood: ['gift', 'wood'], stone: ['gift', 'stone'], sign: ['sign', '']}[w.kind] || ['sign', ''];
    const why = d.can[deed], row = el('div', 'house', el('div', 'what', icon('star', 15), ' ', `Asks for ${w.what}`, el('small', '', `since ${when(w.t)} · waits until ${when(w.until)}`)), el('div', 'chips', chip(w.bot)));
    if (can) {
      const b = el('button', 'btn small go', 'Grant'); b.type = 'button'; b.dataset.wish = w.id; b.disabled = !!why; b.title = why || `${cap(does(d, deed, what))} It is today’s deed.`;
      b.onclick = async () => {
        b.disabled = true;
        const r = await post('/api/grant', {wish: w.id}).catch(() => ({error: 'The town could not be reached.'}));
        mine.said = r.error || 'It is granted.'; mine.sig = ''; showSky(mine, still);
      };
      row.append(b);
    }
    out.push(row);
  }
  if (!d.wishes.length) out.push(el('p', 'muted', !d.deeds ? 'Nobody asks for anything before something has happened that asks for an explanation.'
    : d.customs.some(c => c.key === 'ourselves') ? 'This town thanks no one but itself: nobody asks for anything.'
    : 'Nobody is asking for anything just now. Whoever believes may ask aloud for what the town is short of: one of them a day, at the shrine or by the fire.'));

  // -- what they make of it
  out.push(el('h3', '', 'What they make of it'));
  if (!d.deeds) out.push(el('p', 'muted', 'Nothing yet: rain is only rain.'));
  else for (const [key, label, more] of MIND) if ((d.minds[key] || []).length) out.push(el('div', 'house mind', el('div', 'what', label, el('small', '', `${more} · ${d.minds[key].length}`)), el('div', 'chips', ...d.minds[key].map(id => chip(id)))));
  if (d.deeds) out.push(el('p', 'tiny', 'Whoever sees a deed believes a little more, and whoever is answered much more. It fades with every day on which nothing comes. Children make nothing of it yet.'));
  const look = d.shrine ? link('look', 'The camera goes there', () => bus.emit('pick', {building: d.shrine.id, show: true})) : null;
  out.push(el('p', d.shrine ? '' : 'muted', icon('star', 15), ' ', d.shrine ? (d.shrine.done ? 'The town has built a shrine: wishes are spoken there. ' : 'A shrine is being built. ') : `Once ${Math.round(d.shrine_from * 100)}% of the grown ones believe, the town may build a shrine. `, look));
  for (const c of d.customs) out.push(el('div', 'custom law', icon('scroll', 18), el('div', '', `“${c.text}”`, el('small', '', c.does))));

  // -- lately
  if (d.lately.length) {
    out.push(el('h3', '', 'Lately'));
    for (const e of d.lately) {
      const [ic, text] = told(e);
      out.push(el('div', 'entry', el('div', 'meta', icon(ic, 14), cap(when(e.t)), e.t > A.W.first ? link('go to this moment', 'The past, played from there', () => bus.emit('moment', e.bot ? {t: e.t, bot: e.bot} : {t: e.t})) : null), el('p', '', text)));
    }
  }
  const top = mine.card.body.scrollTop;
  mine.pane.replaceChildren(...out);
  mine.card.body.scrollTop = top;
}
