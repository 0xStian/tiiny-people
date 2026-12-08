/* The Ours tab of the town's card (engine 28): what the town has made its own. Paintings of the town by its own
   inhabitants (made on the Tiiny's picture model), the town's song (a verse added at each feast), the words carved into
   its stone, its years with the names they were given, the feasts it keeps for days of its own, and what it remembers.
   Everything comes from /api/culture (town/story.py), for now or for the moment of the past that is shown; a painting
   is asked for with /api/paint, and only from the computer that runs the town. */
import { A, el, bus, get, post, cap, when, plural, onlooker } from '../util.js';
import { icon } from '../icons.js';

const link = (label, title, fn) => { const b = el('button', 'link', label); b.type = 'button'; b.title = title; b.onclick = fn; return b; };
const dayNo = t => Math.floor(t / A.W.day) + 1;
const nth = n => n + (n % 10 === 1 && n !== 11 ? 'st' : n % 10 === 2 && n !== 12 ? 'nd' : n % 10 === 3 && n !== 13 ? 'rd' : 'th');
const pic = (n) => `/api/picture?n=${n}&w=${encodeURIComponent(A.W.name)}-${A.W.seed}`;
/* When a painting was made, in words: "at the end of the spring, day 29" or "on a summer day, day 31" (as the town
   said when it was painted; a painting without that word: the day alone). */
export function painted(p) {
  const w = p.when || '';
  return (w ? (w.startsWith('the end') ? 'at ' : 'on ') + w + ', ' : 'on ') + `day ${dayNo(p.t)}`;
}

/* A painting large, over everything, with what its painter said of it. Escape or the button closes it. */
export function viewPainting(p) {
  const shut = () => { box.remove(); document.removeEventListener('keydown', key, true); if (was && was.focus) was.focus(); };
  const key = e => { if (e.key === 'Escape') { e.stopPropagation(); shut(); } };
  const was = document.activeElement, close = el('button', 'btn small', icon('close', 14), 'Close');
  close.type = 'button'; close.onclick = shut;
  const img = el('img'); img.src = pic(p.n); img.alt = p.words ? `A painting of ${A.W.name} by ${p.name}: ${p.words}` : `A painting of ${A.W.name} by ${p.name}`;
  const go = link('Go to this moment', 'The town as it was when this was painted', () => { shut(); bus.emit('moment', {t: p.t, bot: p.bot}); });
  const box = el('div', 'painting-view', el('figure', 'panel', img, el('figcaption', '', p.words ? el('p', 'words', `“${p.words}”`) : null,
    el('p', 'tiny', `Painted by ${p.name} ${painted(p)}` + (p.with ? `, on your Tiiny with ${p.with}` : '') + '. ', go), close)));
  box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', `A painting by ${p.name}`);
  box.onclick = e => { if (e.target === box) shut(); };
  document.addEventListener('keydown', key, true);
  document.body.append(box);
  close.focus();
}

export async function showOurs(mine, still) {
  const d = await get(`/api/culture?t=${A.live ? 'live' : A.cur.t}`);
  if (!still()) return;
  const sig = JSON.stringify([d, A.live, onlooker(), mine.said || '', Object.keys(A.names).length]);
  if (sig === mine.sig) return;
  mine.sig = sig;
  const out = [], town = A.W.name;
  if (!d.has) { mine.pane.replaceChildren(el('p', 'empty', 'This world keeps nothing of its own yet: it is from before towns had songs and paintings.')); return; }
  if (!A.live) out.push(el('p', 'tiny past-note', `As it stood on ${when(A.cur.t)}.`));
  out.push(el('p', 'bio', `What ${town} has made its own: paintings of itself, a song that grows at every feast, words in its stone, names for its years, and feasts for days it remembers.`));

  // -- paintings
  out.push(el('h3', '', d.pictures.length ? `Paintings (${d.pictures.length})` : 'Paintings'));
  const now = A.live && !onlooker() && d.writes, busy = d.painting;
  const model = (d.painter || '').split('/').pop();
  const note = el('p', 'muted', busy ? `${busy.name} is painting the town just now. The town stands still meanwhile: about twenty seconds.`
    : !d.writes ? 'Paintings are made on the Tiiny: this town runs without its chat model.'
    : !d.painter ? 'Your Tiiny has no picture model (one of the “Text-to-Image” kind, such as Z-Image-Turbo): without one, nobody here paints.'
    : (d.seasons ? `At the end of each season one of them paints the town, on your Tiiny with ${model}.` : `One of them paints the town when you ask for it, on your Tiiny with ${model} (the paintings at the end of each season are switched off in Settings).`)
      + ' The town stands still for the twenty seconds or so it takes, and the model is given back afterwards.');
  out.push(note);
  if (d.paint_why && !busy) out.push(el('p', 'tiny', `The last painting came to nothing: ${d.paint_why}`));
  if (now && d.painter) {
    const b = el('button', 'btn small', icon('picture', 15), 'Paint the town now'); b.type = 'button'; b.disabled = !!busy;
    b.onclick = async () => {
      b.disabled = true;
      const r = await post('/api/paint', {}).catch(() => ({error: 'The town could not be reached.'}));
      mine.said = r.error || 'One of them goes to paint the town.'; mine.sig = ''; showOurs(mine, still);
    };
    out.push(el('div', 'row', b, mine.said ? el('span', 'tiny', mine.said) : null));
  } else if (onlooker() && d.painter) out.push(el('p', 'tiny', 'A painting is asked for on the computer that runs the town.'));
  if (d.pictures.length) {
    const grid = el('div', 'gallery');
    for (const p of d.pictures.slice().reverse()) {
      const img = el('img'); img.src = pic(p.n); img.alt = `A painting of ${town} by ${p.name}`; img.loading = 'lazy';
      const b = el('button', 'painting', img, el('span', 'tiny', `${p.name}, ${painted(p)}`)); b.type = 'button'; b.title = p.words ? `“${p.words}”` : '';
      b.onclick = () => viewPainting(p);
      grid.append(b);
    }
    out.push(grid);
  }

  // -- the song
  out.push(el('h3', '', d.song.length ? `The town’s song (${plural(d.song.length, 'verse')})` : 'The town’s song'));
  if (!d.song.length) out.push(el('p', 'muted', d.writes ? `At every feast one of them adds a verse about what has happened since the last one, and an older verse is sung again. ${town} has no verse yet.`
    : 'Verses are written by the Tiiny’s chat model: this town runs without it.'));
  for (const v of d.song) out.push(el('div', 'verse', el('p', 'lines', v.text), el('p', 'tiny', `sung by ${v.name}${v.feast ? ` at ${v.feast}` : ''}, day ${dayNo(v.t)} `, link('Go there', 'The town as it was when this was sung', () => bus.emit('moment', {t: v.t, bot: v.bot})))));

  // -- the stone
  out.push(el('h3', '', 'The stone'));
  if (!d.monument && !d.stone.length) out.push(el('p', 'muted', `${town} has no monument yet. Once one stands, the town votes on words to carve into it: first for its founding, later for what it lives through.`));
  if (d.stone.length) {
    const stone = el('div', 'stone');
    for (const s of d.stone) stone.append(el('p', 'carved', s.text));
    out.push(stone);
    out.push(el('p', 'tiny', d.stone.map(s => `“${s.text}”: proposed by ${s.name}, carved on day ${dayNo(s.t)}.`).join(' ')));
  }
  if (d.carve) out.push(el('p', 'muted', `Waiting to be carved, when an assembly agrees: ${cap(d.carve.why)}.`));
  else if (d.monument && !d.stone.length) out.push(el('p', 'muted', `Nothing is carved into ${town}’s monument yet. Its first words, for the founding, come up at an assembly after the next midnight.`));

  // -- the years
  out.push(el('h3', '', 'The years'));
  const years = [];
  for (const y of d.years) years.push(el('div', 'house', el('div', 'what', `Year ${y.n + 1}`, el('small', '', `days ${y.n * d.year_days + 1}–${(y.n + 1) * d.year_days}`)), el('div', '', cap(y.name))));
  years.push(el('div', 'house', el('div', 'what', `Year ${d.year + 1}`, el('small', '', `from day ${d.year * d.year_days + 1}`)), el('div', 'muted', 'still going: it is named when it ends')));
  out.push(...years);

  // -- feasts of their own
  out.push(el('h3', '', 'Feasts of their own'));
  if (!d.feasts.length) out.push(el('p', 'muted', `None yet. An assembly may found a feast for a day ${town} remembers, kept every year after (${d.most_feasts} at the most).`));
  for (const f of d.feasts) out.push(el('div', 'house', el('div', 'what', cap(f.name), el('small', '', `every year, on the ${nth(f.day)} day of ${f.season}`)),
    el('div', '', el('p', 'muted', `For on that day ${f.why}. Proposed by ${f.by}, kept since day ${dayNo(f.t)}.`))));

  // -- what the town remembers
  out.push(el('h3', '', 'What the town remembers'));
  for (const m of d.moments.slice().reverse()) out.push(el('p', 'muted', el('b', '', `Day ${dayNo(m.t)}: `), `${cap(m.why)}.`));

  const top = mine.card.body.scrollTop;
  mine.pane.replaceChildren(...out);
  mine.card.body.scrollTop = top;
}
