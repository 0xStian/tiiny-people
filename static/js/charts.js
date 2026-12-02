/* Charts. The growth chart: how the town grew, a point a day (inhabitants, and buildings with fields).
   Colours are the page's two series colours, checked for both surfaces; the lines are told apart by a legend
   and by their last values, never by colour alone; a table holds the same numbers. */
import { A, el, svg, bus } from './util.js';

export function growth(days) {
  const box = el('div', 'chart'), out = [];
  if (days.length < 2) return [el('p', 'muted', 'After its second night you can see here how the town grows.')];
  const series = [['s1', 'Inhabitants', d => d.bots], ['s2', 'Buildings and fields', d => d.buildings + d.fields]];
  const legend = el('div', 'legend'); series.forEach(([c, name]) => legend.append(el('span', '', el('i', 'key ' + c), name)));
  const Wd = 380, Hd = 130, L = 24, R = 28, T = 8, B = 18, top = Math.max(10, Math.ceil(Math.max(...days.map(d => Math.max(d.bots, d.buildings + d.fields))) / 10) * 10);
  const x = i => L + (Wd - L - R) * (days.length > 1 ? i / (days.length - 1) : 0), y = v => T + (Hd - T - B) * (1 - v / top), last = days[days.length - 1];
  const g = svg('svg', {viewBox: `0 0 ${Wd} ${Hd}`, role: 'img', tabindex: 0, 'aria-label': `Inhabitants and buildings by day. Day ${last.day + 1}: ${last.bots} inhabitants, ${last.buildings + last.fields} buildings and fields.`});
  for (const v of [0, top / 2, top]) g.append(svg('line', {class: 'grid', x1: L, x2: Wd - R, y1: y(v), y2: y(v)}), svg('text', {x: L - 5, y: y(v) + 3, 'text-anchor': 'end'}, String(v)));
  g.append(svg('text', {x: L, y: Hd - 4}, `day ${days[0].day + 1}`), svg('text', {x: Wd - R, y: Hd - 4, 'text-anchor': 'end'}, `day ${last.day + 1}`));
  const here = A.cur ? days.findIndex(d => d.day === A.cur.clock.day) : -1;
  if (!A.live && here >= 0) g.append(svg('line', {class: 'here', x1: x(here), x2: x(here), y1: T, y2: Hd - B}));
  const ends = series.map(([, , f]) => y(f(last)));
  series.forEach(([c, , f], n) => {
    g.append(svg('path', {class: c, d: days.map((d, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(f(d)).toFixed(1)}`).join('')}), svg('circle', {class: c, cx: x(days.length - 1), cy: ends[n], r: 4}));
    if (Math.abs(ends[0] - ends[1]) >= 12) g.append(svg('text', {class: 'val', x: Wd - R + 8, y: ends[n] + 3.5}, String(f(last))));      // the last value at the line's end, unless the two would collide
  });
  const cross = svg('line', {class: 'cross', y1: T, y2: Hd - B, visibility: 'hidden'}), tip = el('div', 'tip'); tip.hidden = true;
  g.append(cross);
  let at = -1;
  const point = i => {
    at = Math.max(0, Math.min(days.length - 1, i)); const d = days[at];
    cross.setAttribute('x1', x(at)); cross.setAttribute('x2', x(at)); cross.setAttribute('visibility', 'visible');
    tip.replaceChildren(el('div', 'muted', `Day ${d.day + 1}`));
    series.forEach(([c, name, f]) => tip.append(el('div', '', el('i', 'key ' + c), el('b', '', String(f(d))), ' ' + name.toLowerCase())));
    tip.append(el('div', 'muted', `${d.food} food put by · ${d.customs} customs`));
    tip.hidden = false; const px = x(at) / Wd * box.clientWidth; tip.style.left = `${Math.max(0, Math.min(box.clientWidth - tip.offsetWidth, px - tip.offsetWidth / 2))}px`; tip.style.top = `${box.clientHeight + 2}px`;
  };
  const leave = () => { cross.setAttribute('visibility', 'hidden'); tip.hidden = true; at = -1; };
  const go = () => { if (at >= 0) bus.emit('seek', Math.min(A.W.last, Math.max(A.W.first, days[at].day * A.W.day + A.W.day / 2))); };
  g.addEventListener('pointermove', e => { const r = g.getBoundingClientRect(); point(Math.round(((e.clientX - r.left) / r.width * Wd - L) / (Wd - L - R) * (days.length - 1))); });
  g.addEventListener('pointerleave', leave); g.addEventListener('blur', leave); g.addEventListener('click', go);
  g.addEventListener('keydown', e => { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); point((at < 0 ? days.length - 1 : at) + (e.key === 'ArrowLeft' ? -1 : 1)); } else if (e.key === 'Enter') go(); });
  box.append(g, tip);
  const table = el('details', 'table'), t = el('table'), head = el('tr');
  ['Day', 'Inhabitants', 'Buildings', 'Fields', 'Food'].forEach(h => head.append(el('th', '', h))); t.append(head);
  days.slice().reverse().forEach(d => { const tr = el('tr'); [d.day + 1, d.bots, d.buildings, d.fields, d.food].forEach(v => tr.append(el('td', '', String(v)))); t.append(tr); });
  table.append(el('summary', '', 'As a table'), el('div', '', t));
  out.push(legend, box, el('p', 'tiny', 'Click a day to go there.'), table);
  return out;
}

/* ---- the Tiiny's charts ---- */

/* The NPU as one bar: every loaded model a piece as wide as its share, the rest free. The town's models wear the
   colour of what they do, anyone else's are grey and hatched; a key below names each with its share. */
export function npuBar(models) {
  const bar = el('div', 'npu'), key = el('div', 'npu-key'), used = models.reduce((s, m) => s + m.share, 0);
  bar.setAttribute('role', 'img'); bar.setAttribute('aria-label', `The NPU: ${Math.round(used)}% taken by loaded models, ${Math.max(0, Math.round(100 - used))}% free.`);
  for (const m of models) {
    const cls = `r-${m.role || 'other'}`, piece = el('span', cls); piece.style.flex = `0 0 ${Math.max(0.8, m.share)}%`; piece.title = `${m.name}: ${m.share}%`;
    bar.append(piece);
    key.append(el('span', `swatch ${cls}`), el('span', '', m.name, ' ', el('small', '', m.what)), el('b', '', `${m.share}%`));
  }
  key.append(el('span'), el('span', 'muted', 'free'), el('b', '', `${Math.max(0, Math.round((100 - used) * 10) / 10)}%`));
  return [bar, key];
}

/* How often something was done, as bars under one heading; the longest bar is the most. rows: [[label, n]]. */
export function barList(rows, cls) {
  const box = el('div', `bars ${cls}`), top = Math.max(1, ...rows.map(r => r[1]));
  for (const [label, n] of rows) { const b = el('i'); b.style.width = `${n / top * 100}%`; box.append(el('div', 'row', el('span', '', label), el('div', '', b), el('span', '', n.toLocaleString()))); }
  return box;
}

/* One count per hour for the last hours, as columns, with the hour under the pointer said in words. */
export function hourColumns(hours, pick, cls, what) {
  const box = el('div', `hours ${cls}`), Wd = 392, Hd = 74, L = 4, R = 4, T = 6, B = 16, vals = hours.map(pick), top = Math.max(4, ...vals);
  const w = (Wd - L - R) / hours.length, y = v => T + (Hd - T - B) * (1 - v / top), clock = h => `${String(new Date(h * 3600e3).getHours()).padStart(2, '0')}:00`;
  const g = svg('svg', {viewBox: `0 0 ${Wd} ${Hd}`, role: 'img', 'aria-label': `${what} per hour over the last ${hours.length} hours; ${vals.reduce((a, b) => a + b, 0).toLocaleString()} in all.`});
  g.append(svg('line', {class: 'grid', x1: L, x2: Wd - R, y1: y(0), y2: y(0)}), svg('line', {class: 'grid', x1: L, x2: Wd - R, y1: y(top), y2: y(top)}),
    svg('text', {x: L, y: Hd - 3}, clock(hours[0].hour)), svg('text', {x: Wd - R, y: Hd - 3, 'text-anchor': 'end'}, 'now'), svg('text', {x: Wd - R, y: y(top) - 2, 'text-anchor': 'end'}, top.toLocaleString()));
  const tip = el('div', 'tip'); tip.hidden = true;
  hours.forEach((h, i) => {
    const v = vals[i], bar = svg('rect', {x: L + i * w + 1, y: y(v), width: Math.max(1, w - 2), height: Math.max(v ? 1.5 : 0, y(0) - y(v)), rx: 2});
    const hit = svg('rect', {class: 'hit', x: L + i * w, y: T, width: w, height: Hd - T - B});
    hit.addEventListener('pointerenter', () => { bar.classList.add('hot'); tip.hidden = false; tip.textContent = `${clock(h.hour)} to ${clock(h.hour + 1)}: ${v.toLocaleString()} ${what}`; tip.style.left = `${Math.max(0, Math.min(box.clientWidth - tip.offsetWidth, (L + (i + 0.5) * w) / Wd * box.clientWidth - tip.offsetWidth / 2))}px`; tip.style.top = `${box.clientHeight}px`; });
    hit.addEventListener('pointerleave', () => { bar.classList.remove('hot'); tip.hidden = true; });
    g.append(bar, hit);
  });
  box.append(g, tip);
  return box;
}
