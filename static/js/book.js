/* The chronicle as a book: every day's entry as its chronicler wrote it, on one page that prints well. */
const el = (tag, cls, ...kids) => { const e = document.createElement(tag); if (cls) e.className = cls; for (const k of kids) if (k != null) e.append(k); return e; };
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);

async function open() {
  const box = document.getElementById('book');
  let got = null;
  try { got = await (await fetch('/api/book')).json(); } catch (e) { got = null; }
  if (!got || got.error || !got.days) return box.replaceChildren(el('p', 'empty', 'No town is open: start one, and its chronicle is here.'));
  document.title = `The chronicle of ${got.name} · Tiiny People`;
  const print = el('button', '', 'Print, or save as PDF'); print.type = 'button'; print.onclick = () => window.print();
  const out = [el('h1', '', `The chronicle of ${got.name}`),
    el('p', 'sub', got.days.length ? `Days ${got.days[0].day + 1} to ${got.days[got.days.length - 1].day + 1}, as its chronicler wrote them at each midnight.` : 'Nothing has been written yet.'), print];
  if (!got.days.length) out.push(el('p', 'empty', 'A day is written into the chronicle at its midnight, in a town with full minds. Come back after the first night.'));
  let year = -1;
  for (const d of got.days) {
    const named = (got.years || {})[String(d.year)];          // (a year that has ended has a name: its chronicler gave it)
    if (d.year !== year && (year >= 0 || d.year > 0 || named)) out.push(el('p', 'year', `The ${['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth'][d.year] || `${d.year + 1}th`} year` + (named ? `: ${named}` : '')));
    year = d.year;
    const s = el('section', '', el('h2', '', el('b', '', `Day ${d.day + 1}`), ` · ${d.season}`), el('p', '', d.text));
    if (d.marks.length) s.append(el('ul', '', ...d.marks.map(m => el('li', '', cap(m)))));
    out.push(s);
  }
  if ((got.stone || []).length) out.push(el('section', '', el('h2', '', el('b', '', 'The stone')), ...got.stone.map(s => el('p', '', `“${s.text}”`, el('small', '', ` carved on day ${Math.floor(s.t / (got.day || 1440)) + 1}`)))));
  if ((got.song || []).length) out.push(el('section', 'song', el('h2', '', el('b', '', 'The town’s song')), ...got.song.map(v => el('p', 'verse', v.text, el('small', '', ` (${v.name}${v.feast ? ', ' + v.feast : ''})`)))));
  box.replaceChildren(...out);
}
open();
