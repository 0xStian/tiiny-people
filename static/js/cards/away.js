/* While you were away (8.3): what happened in the town while this page was closed, or out of sight, for half an hour
   or more. The headlines, the weightiest first (the town grown into a new stage, a work that stands, a death, a birth,
   newcomers, an incident and how it ended, the newest painting), each with “Show me”; “Show me everything” flies the
   camera from one to the next with the headline under the picture; and the chronicle of those days, where it was
   written. It only reads: the server makes the headlines from the town's record (town/story.py: away). */
import { A, el, get, when, plural } from '../util.js';
import { icon } from '../icons.js';
import { openCard } from './base.js';
import { openStory } from './story.js';
import { viewPainting } from './ours.js';
import { tour } from '../watch.js';
import { lookAt } from '../world.js';

export const away = {shown: null};        // (what was shown last, for whoever checks)

const gone = ms => ms >= 2 * 86400000 ? `${Math.round(ms / 86400000)} days` : ms >= 5400000 ? `${Math.round(ms / 3600000)} hours` : ms >= 3600000 ? 'an hour' : `${Math.max(1, Math.round(ms / 60000))} minutes`;

/* The card: `from` and `to` are moments of the town; `ms`, how long this page was away (0: not known). */
export async function openAway(from, to, ms = 0) {
  const got = await get(`/api/away?from=${from}&to=${to}`).catch(() => null);
  if (!got || !got.heads) return null;
  away.shown = {from: got.from, to: got.to, heads: got.heads.map(h => h.text), more: got.more, chronicle: got.chronicle.length};
  const card = openCard('right', 'away', {title: 'While you were away', ic: 'clock'}), days = Math.floor((got.to - got.from) / A.W.day);
  const span = `From ${when(got.from)} to ${when(got.to)}` + (days >= 1 ? ` (${plural(days, 'day')} in ${A.W.name})` : '') + (ms ? `: you were away for ${gone(ms)}.` : '.');
  const kids = [el('p', 'muted', span)];
  const stops = got.heads.filter(h => h.where).map(h => ({where: h.where, caption: h.text}));
  if (stops.length > 1) {
    const all = el('button', 'btn', icon('eye', 16), el('span', 'label', 'Show me everything')); all.type = 'button';
    all.title = 'The camera flies to each of them in turn, with what happened under the picture';
    all.onclick = () => { card.close(); tour(stops); };
    kids.push(el('div', 'away-acts', all));
  }
  if (!got.heads.length) kids.push(el('p', 'empty', 'A quiet time: nothing that would make a headline.'));
  for (const h of got.heads) {
    const acts = [];
    if (h.where) { const b = el('button', 'link', 'Show me'); b.type = 'button'; b.onclick = () => lookAt(h.where, 1.5); acts.push(b); }
    if (h.picture != null) { const b = el('button', 'link', 'See the painting'); b.type = 'button'; b.onclick = () => viewPainting({n: h.picture, t: h.t, bot: h.bot, name: A.names[h.bot] || '', words: h.words, with: h.with, when: h.when}); acts.push(b); }
    kids.push(el('div', 'item', el('span', `token k-${h.tone}`, icon(h.ic, 17)), el('div', '', el('div', 'line', h.text), el('div', 'tiny', when(h.t), ...acts.flatMap(a => [' · ', a])))));
  }
  const story = el('button', 'link', 'Read the story'); story.type = 'button'; story.onclick = () => openStory();
  kids.push(el('p', 'tiny', got.more ? `And ${plural(got.more, 'other thing')} besides. ` : '', story));
  if (got.chronicle.length) {
    kids.push(el('h3', '', 'From the chronicle'));
    for (const c of got.chronicle) kids.push(el('p', 'tale', el('b', '', `Day ${c.day}. `), c.text));
  }
  card.body.replaceChildren(el('div', 'away', ...kids));
  return card;
}
