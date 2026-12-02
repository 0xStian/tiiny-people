/* A card floating over the town: one on the left (an inhabitant or a building), one on the right (what the dock opens). */
import { $, el, bus } from '../util.js';
import { icon } from '../icons.js';
import { inset } from '../world.js';

const open = {left: null, right: null};
const phone = () => innerWidth <= 760;

function insets() {
  inset.left = open.left && !phone() ? 84 + (open.left.el.offsetWidth || 388) : phone() ? 0 : 76;
  inset.right = open.right && !phone() ? 448 : 0;
  inset.bottom = (open.left || open.right) && phone() ? innerHeight * 0.5 : 0;
  // (what stands in the middle of the window, the card that says why the town stands still, keeps clear of the cards: it lay over a card's buttons)
  const hud = $('hud');
  if (hud) { hud.style.setProperty('--card-left', `${open.left && !phone() ? inset.left : 0}px`); hud.style.setProperty('--card-right', `${open.right && !phone() ? inset.right : 0}px`); }
}
addEventListener('resize', insets);

/* Opens a card (closing the one that was on that side). `plain`: the card brings its own head. Returns {el, body, key, close}. */
export function openCard(side, key, {title = '', ic = null, plain = false, onClose = null} = {}) {
  closeCard(side, true);
  if (phone()) closeCard(side === 'left' ? 'right' : 'left');       // on a small screen one card at a time
  const root = el('section', `panel card ${side}`), body = el('div', 'card-body');
  const x = el('button', 'btn round small x', icon('close', 16)); x.type = 'button'; x.title = 'Close'; x.setAttribute('aria-label', 'Close');
  const card = {el: root, body, key, side, x, onClose, close: () => closeCard(side)};
  x.onclick = card.close;
  if (!plain) root.append(el('header', 'card-head', el('h2', '', ic ? icon(ic, 22) : null, title), x));
  root.append(body);
  $('cards').append(root);
  open[side] = card; insets();
  bus.emit('cards', {left: open.left && open.left.key, right: open.right && open.right.key});
  return card;
}
export function closeCard(side, quiet = false) {
  const c = open[side];
  if (!c) return;
  open[side] = null; c.el.remove(); insets();
  if (c.onClose) c.onClose();
  if (!quiet) bus.emit('cards', {left: open.left && open.left.key, right: open.right && open.right.key});
}
export const cardOn = side => open[side];
export const fitCards = insets;        // (a card has changed its width: the picture's middle moves with it)
addEventListener('keydown', e => { if (e.key === 'Escape') { if (open.left) closeCard('left'); else if (open.right) closeCard('right'); } });

/* Tabs inside a card: tabs(['About', 'Diary'], 'About', name => {...}) returns the row of tabs. */
export function tabs(names, on, pick) {
  const row = el('nav', 'tabs'); row.setAttribute('role', 'tablist');
  for (const [key, label] of names) {
    const b = el('button', 'tab' + (key === on ? ' on' : ''), label); b.type = 'button'; b.setAttribute('role', 'tab'); b.setAttribute('aria-selected', key === on);
    b.onclick = () => { for (const o of row.children) { o.classList.toggle('on', o === b); o.setAttribute('aria-selected', o === b); } pick(key); };
    row.append(b);
  }
  return row;
}

/* A gauge with an icon, a name and a number; below a half it turns to a warning colour, and says so in words. */
export function gauge(ic, name, value, low = '') {
  const tone = value < 15 ? 'critical' : value < 30 ? 'serious' : value < 50 ? 'warning' : '';
  const fill = el('b'); fill.style.width = `${Math.max(0, Math.min(100, value))}%`;
  return el('div', `gauge ${tone}`, icon(ic, 17), el('b', '', tone && low ? `${name}: ${low}` : name), el('span', '', String(Math.round(value))), el('i', '', fill));
}
