/* Portraits and name chips of the inhabitants, used all over the panels. */
import { A, el, bus } from './util.js';
import { portrait, MOOD_TONE } from './creature.js';

export const botOf = id => (A.cur && (A.cur.folk || A.cur.bots).find(b => b.id === id)) || null;      // an inhabitant of the moment shown, or a guest who is there

/* A round portrait. `b`: a bot of the frame (or anything with hue, shape, look, mood). cls: '' (a button to press),
   'mini', 'big' or 'plain' (a picture only). */
export function face(b, cls = '', size = cls === 'mini' ? 26 : cls === 'big' ? 96 : 46) {
  const box = el(cls ? 'span' : 'button', `face ${cls} ${MOOD_TONE[b.mood] || ''}`.trim()), cv = el('canvas');
  box.style.background = `hsl(${b.hue} 55% ${matchMedia('(prefers-color-scheme: dark)').matches ? 26 : 88}%)`;
  box.append(cv);
  if (!cls) box.type = 'button';
  const inner = size - (cls === 'big' ? 8 : cls === 'mini' ? 4 : 6);
  cv.style.width = cv.style.height = inner + 'px';
  portrait(cv, b, 0, {size: inner, asleep: b.task === 'rest' && !b.moving});
  box.redraw = (bot, t = 0, o = {}) => portrait(cv, bot, t, {size: inner, asleep: bot.task === 'rest' && !bot.moving, ...o});
  return box;
}

/* Someone's name with their face, to click on. Those who have died keep their name, without a face. */
export function chip(id, name) {
  const b = botOf(id);
  if (!b) return el('span', 'chipb gone', name || A.names[id] || 'someone');
  const c = el('button', 'chipb', face(b, 'mini'), b.name);
  c.type = 'button';
  c.onclick = () => bus.emit('pick', {bot: id, show: true});
  return c;
}
