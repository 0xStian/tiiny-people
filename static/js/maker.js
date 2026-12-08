/* The world maker: the land, the founders, how the world goes, who thinks for it; and beside the choices, the very
   world they make. Nothing exists until "Create this world" is pressed: until then the program only shows what the
   choices would give. */
import { $, el, get, post, plural, cap } from './util.js';
import { icon } from './icons.js';
import { face } from './faces.js';
import { drawPreview, looking } from './preview.js';
import { iso } from './iso.js';
import { openSetup } from './setup.js';

const A1 = ['River', 'Moss', 'Stone', 'Willow', 'Amber', 'Fern', 'Hazel', 'Pebble', 'Clover', 'Mist', 'Sunny', 'Quiet', 'Berry', 'Reed', 'Lark', 'Honey', 'Maple', 'Otter'];
const A2 = ['side', 'brook', 'hollow', 'field', 'ford', 'haven', 'stead', 'vale', 'nook', 'wick', 'rest', 'bank', 'mere', 'combe'];
const pickOne = list => list[Math.floor(Math.random() * list.length)];
const newName = () => pickOne(A1) + pickOne(A2);
const newSeed = () => Math.floor(Math.random() * 1e9);
const LANDS = [['Valley', {shape: 'valley', water: 0.5, forest: 0.5, rock: 0.5}], ['Lakeside', {shape: 'lakeside', water: 0.6, forest: 0.5, rock: 0.5}], ['Deep forest', {shape: 'valley', water: 0.45, forest: 0.9, rock: 0.45}],
  ['Highlands', {shape: 'valley', water: 0.3, forest: 0.4, rock: 0.9}], ['Island', {shape: 'island', water: 0.5, forest: 0.5, rock: 0.55}]];
export const MINDS = {       // who thinks for a town: a short name, and what that means
  tiiny: ['Full minds', 'The Tiiny chooses, plans, talks and remembers: a decision model makes every choice, a chat model writes plans, talk and evening thoughts, an embedding model helps to remember. Three models, about half of the NPU.'],
  decisions: ['Silent town', 'The Tiiny only chooses: one decision model, about a sixth of the NPU. Nobody plans, speaks or writes a diary. The town works, but it is silent.'],
  'stand-in': ['No Tiiny', 'No model is asked: simple rules and chance decide, and nobody speaks. For trying things out without a Tiiny.'],
};
const CLIMATES = [['', 'Surprise me', 'The seed chooses one of the five'], ['birch', 'Birch vale', 'Light birch woods, fresh green meadows'], ['pine', 'Pine highland', 'Dark pines, grey rock, cool colours'],
  ['oak', 'Oak lowland', 'Round oaks, warm soil, red roofs'], ['marsh', 'Reedy marsh', 'Willows, reeds and clay; fish, few rocks'], ['coast', 'Rocky coast', 'Pines and rock by the sea; slate roofs']];
const span = hours => hours < 1.5 ? `${Math.round(hours * 60)} minutes` : hours < 36 ? `${Math.round(hours)} hours` : `${Math.round(hours / 24)} days`;

export function openMaker() {
  const spec = {name: newName(), seed: newSeed(), map: {size: 64, ...LANDS[0][1]}, bots: 10, founders: [], pace: 2, season_days: 7, season: 'spring', life: 'normal', land: 'normal', weather: 'usual', wolves: 'shy', hard: 'none', custom: '', minds: 'tiiny'};
  const root = el('div', 'maker'), body = el('div', 'body'), cv = el('canvas'), facts = el('div', 'facts');
  const cam = {x: 32, y: 32, z: 1.1};
  let look = null, timer = null, n = 0;
  const draw = () => { if (look) drawPreview(cv, look, cam); };
  const refresh = (now = false) => { clearTimeout(timer); timer = setTimeout(async () => {
    const mine = ++n, got = await get('/api/preview?spec=' + encodeURIComponent(JSON.stringify(spec)));
    if (mine !== n || !root.isConnected) return;
    const mid = l => l.sites && l.sites.length ? [l.sites.reduce((s, q) => s + q.pos[0], 0) / l.sites.length, l.sites.reduce((s, q) => s + q.pos[1], 0) / l.sites.length] : l.world.center;
    const moved = !look || look.world.size[0] !== got.world.size[0] || String(mid(look)) !== String(mid(got));      // (a new land of 8.0: the view goes to where its founders may settle)
    look = got;
    if (moved) {
      [cam.x, cam.y] = mid(got);
      if (got.sites && got.sites.length > 1) {           // all of the places in the picture, and a little round them
        const pts = got.sites.map(q => iso(q.pos[0], q.pos[1])), wide = Math.max(...pts.map(p => p[0])) - Math.min(...pts.map(p => p[0])), high = Math.max(...pts.map(p => p[1])) - Math.min(...pts.map(p => p[1]));
        cam.z = Math.max(0.35, Math.min(1.1, (cv.clientWidth || 800) * 0.75 / (wide + 120), (cv.clientHeight || 600) * 0.6 / (high + 120)));
      }
    }
    draw(); founders(); land(); lives();
  }, now ? 0 : 220); };

  /* small makers of the form's parts */
  const field = (label, control, hint) => el('div', 'field', el('span', '', label), control, hint ? el('small', '', hint) : null);
  const choice = (opts, read, write) => {
    const row = el('div', 'opts');
    const paint = () => { for (const b of row.children) b.classList.toggle('on', b.dataset.v === String(read())); };
    for (const [value, label, title] of opts) { const b = el('button', 'btn', label); b.type = 'button'; b.dataset.v = String(value); if (title) b.title = title; b.onclick = () => { write(value); paint(); refresh(); }; row.append(b); }
    paint(); row.paint = paint;
    return row;
  };
  const slider = (key, hint) => { const r = el('input'); r.type = 'range'; r.min = 0; r.max = 1; r.step = 0.05; r.value = spec.map[key]; r.setAttribute('aria-label', cap(key)); r.oninput = () => { spec.map[key] = Number(r.value); lands.paint(); refresh(); }; r.sync = () => { r.value = spec.map[key]; }; return r; };

  /* the name */
  const name = el('input'); name.type = 'text'; name.maxLength = 40; name.value = spec.name; name.oninput = () => { spec.name = name.value; };
  const dice = (title, fn) => { const b = el('button', 'btn round', icon('dice', 17)); b.type = 'button'; b.title = title; b.setAttribute('aria-label', title); b.onclick = fn; return b; };
  body.append(el('h3', '', 'The town'), field('Its name', el('div', 'with', name, dice('Another name', () => { name.value = spec.name = newName(); }))));

  /* the land */
  const sliders = {water: slider('water'), forest: slider('forest'), rock: slider('rock')};
  const lands = choice(LANDS.map(([label, m]) => [JSON.stringify(m), label]), () => JSON.stringify({shape: spec.map.shape, water: spec.map.water, forest: spec.map.forest, rock: spec.map.rock}),
    v => { Object.assign(spec.map, JSON.parse(v)); for (const s of Object.values(sliders)) s.sync(); });
  const seed = el('input'); seed.type = 'number'; seed.min = 0; seed.value = spec.seed; seed.oninput = () => { spec.seed = Math.max(0, Math.floor(Number(seed.value) || 0)); refresh(); };
  const landFacts = el('small', '');
  function land() {
    const c = look.counts, near = look.near;
    landFacts.textContent = `${plural(c.tree || 0, 'tree')}, ${plural(c.berries || 0, 'berry bush').replace('bushs', 'bushes')}, ${plural(c.boulder || 0, 'boulder')}, ${plural(c.fish || 0, 'fishing spot')}; ${plural(c.reeds || 0, 'bed')} of reeds, ${plural(c.clay || 0, 'clay pit')}, ${plural(c.ore || 0, 'vein')} of ore.`;
    const over = look.bridge;             // what a bridge could one day reach
    const bridge = !over ? 'No water here is worth a bridge.' : over.to === 'island' ? `A bridge of ${over.span} ${over.span === 1 ? 'tile' : 'tiles'} could reach land beyond the water.` : `A bridge of ${over.span} ${over.span === 1 ? 'tile' : 'tiles'} could save a walk of ${over.saves} steps round the water.`;
    const sheep = look.sheep ? `${look.sheep} wild sheep graze on its far meadows.` : 'It has no meadow far enough out for wild sheep.';
    const sites = look.sites || [], clim = look.climate;
    const where = sites.length ? el('div', 'panel', `${clim ? cap(clim.name) + '. ' : ''}The founders come into the land from ${look.from}, and on the first morning they choose where to settle: `
      + sites.map((s, i) => `${i + 1}. ${s.why}`).join('; ') + '. The stakes in the picture mark the places.') : null;
    facts.replaceChildren(...(where ? [where] : []), el('div', 'panel', `Within a creature’s reach of ${sites.length ? 'the first of those places' : 'the middle'}: wood in ${near.wood || 0} places, stone in ${near.stone || 0}, food in ${near.food || 0}; reeds in ${near.reeds || 0}, clay in ${near.clay || 0}, ore in ${near.ore || 0}. ${bridge} ${sheep}`),
      ...look.warnings.map(w => el('div', 'panel warn', icon('info', 15), ' ', w)));
  }
  const climates = choice(CLIMATES.map(([v, label, title]) => [v, label, title]), () => spec.map.climate || '', v => { if (v) spec.map.climate = v; else delete spec.map.climate; });
  body.append(el('h3', '', 'The land'), lands, field('Climate', climates, 'Its trees, colours and roofs, and how much of each thing the land holds.'), field('Water', sliders.water), field('Forest', sliders.forest), field('Rock', sliders.rock),
    field('Size', choice([[48, 'Small'], [64, 'Medium'], [80, 'Large']], () => spec.map.size, v => { spec.map.size = v; })),
    field('Seed', el('div', 'with', seed, dice('Another land', () => { seed.value = spec.seed = newSeed(); refresh(true); })), 'The same seed and choices always give the same world.'), el('div', 'field', el('span'), landFacts));

  /* the founders */
  const count = el('input'); count.type = 'range'; count.min = 4; count.max = 16; count.step = 1; count.value = spec.bots; count.setAttribute('aria-label', 'How many founders');
  const countSays = el('span', '', `${spec.bots} founders`), list = el('div', 'founders');
  count.oninput = () => { spec.bots = Number(count.value); countSays.textContent = `${spec.bots} founders`; refresh(); };
  function founders() {
    list.replaceChildren(...look.founders.map((f, i) => {
      const bot = look.frame.bots.find(b => b.id === f.id), nm = el('input'); nm.type = 'text'; nm.maxLength = 14; nm.value = f.name; nm.setAttribute('aria-label', `Name of founder ${i + 1}`);
      nm.onchange = () => { while (spec.founders.length <= i) spec.founders.push({}); const v = nm.value.trim(); if (v) spec.founders[i].name = v; else delete spec.founders[i].name; refresh(true); };
      const roll = el('button', 'btn small', icon('dice', 14), 'Someone else'); roll.type = 'button'; roll.title = 'Another creature in this one’s place';
      roll.onclick = () => { while (spec.founders.length <= i) spec.founders.push({}); const was = spec.founders[i]; spec.founders[i] = {roll: (was.roll || 0) + 1, ...(was.sex ? {sex: was.sex} : {})}; refresh(true); };
      const sex = el('button', 'btn small sex', f.sex === 'she' ? 'She' : 'He'); sex.type = 'button';       // half the founders are she and half he; whoever makes the world may have it otherwise
      sex.title = `${f.name} is a ${f.sex}. Press to make ${f.name} a ${f.sex === 'she' ? 'he' : 'she'}.`; sex.setAttribute('aria-label', `Founder ${i + 1} is a ${f.sex}: change`);
      sex.onclick = () => { while (spec.founders.length <= i) spec.founders.push({}); spec.founders[i].sex = f.sex === 'she' ? 'he' : 'she'; refresh(true); };
      return el('div', 'founder', face(bot, 'plain'), el('div', '', nm, el('small', '', f.byname), el('small', '', cap(f.about.replace(f.name + ' ', '')))), el('div', 'acts', sex, roll));
    }));
  }
  body.append(el('h3', '', 'The founders'), field('How many', count), el('div', 'field', el('span'), countSays), list);

  /* how the world goes */
  const lifeSays = el('small', '');
  function lives() {
    const l = look.world.life, h = d => d * look.world.day * spec.pace / 3600;
    lifeSays.textContent = `At this speed a child is grown up after about ${span(h(l.adult_days))} of your time, old after ${span(h(l.old_days))}; nobody lives longer than ${span(h(l.max_days))}. A world day takes ${span(h(1))}.`;
  }
  body.append(el('h3', '', 'How the world goes'),
    field('Speed', choice([[2, 'Calm', 'A world minute in two seconds'], [1, 'Brisk', 'Twice as fast'], [0.5, 'Fast', 'Four times as fast: the Tiiny works more']], () => spec.pace, v => { spec.pace = v; })),
    field('Lives', choice([['short', 'Short'], ['normal', 'Usual'], ['long', 'Long']], () => spec.life, v => { spec.life = v; })), el('div', 'field', el('span'), lifeSays),
    field('A season', choice([[3, '3 days'], [7, '7 days'], [14, '14 days']], () => spec.season_days, v => { spec.season_days = v; })),
    field('It begins in', choice([['spring', 'Spring'], ['summer', 'Summer'], ['autumn', 'Autumn'], ['winter', 'Winter']], () => spec.season, v => { spec.season = v; })),
    field('The land gives', choice([['scarce', 'Little'], ['normal', 'Enough'], ['plenty', 'Plenty']], () => spec.land, v => { spec.land = v; })),
    field('The weather', choice([['none', 'None', 'A sky that never changes'], ['gentle', 'Gentle', 'Little rain, mild winters, light storms'], ['usual', 'Usual', 'Rain, storms and cold winters'], ['harsh', 'Harsh', 'More storms, and winters that kill the unprepared']],
      () => spec.weather, v => { spec.weather = v; }), 'Rain helps what grows. A storm undoes work on unfinished buildings and keeps everyone from fishing. A winter night without a roof costs strength.'),
    field('Wolves', choice([['none', 'None', 'No wolf ever comes'], ['shy', 'Shy', 'A small pack, on some winter nights'], ['bold', 'Bold', 'A bigger pack, on most winter nights']],
      () => spec.wolves, v => { spec.wolves = v; }), 'They come out of the dark for sheep, for a store that no closed wall guards, and for whoever is alone outdoors. They steal and wound; nobody dies of a wolf alone. A roof, company, the fire, a closed wall and a watch at a tower keep them off.'),
    field('Hard times', choice([['none', 'None', 'No fevers, no calamities'], ['some', 'Some', 'Now and then a fever, and in about every second season a calamity'], ['many', 'Many', 'Fevers more often, and a calamity in nearly every season']],
      () => spec.hard, v => { spec.hard = v; }), 'A fever comes from cold nights, hunger and age, and is caught from one another: rest, company and a remedy from a healer’s hut see it through; the old and the hungry can die of it. A flood, a fire, a drought or a blizzard is announced by an omen a day ahead. Can be changed later in Settings.'));

  /* a custom to found the town on */
  const custom = el('textarea'); custom.maxLength = 160; custom.placeholder = 'We … (leave empty for a town without customs)'; custom.setAttribute('aria-label', 'A founding custom'); custom.oninput = () => { spec.custom = custom.value; };
  body.append(el('h3', '', 'A custom to found it on'), custom, el('p', 'tiny', 'Every inhabitant knows it from the first day, and the models read it whenever they choose or speak.'));

  /* who thinks */
  const ready = el('p', 'tiny');
  let chose = false;                   // have they said themselves who thinks for it?
  async function tiiny() {             // is the Tiiny there for it? If not, say so now, not after the world is made
    const d = await get('/api/setup').catch(() => null);
    if (!d || !root.isConnected) return;
    const none = d.status.state === 'unset';          // this computer knows no Tiiny at all
    if (!chose && (none ? spec.minds === 'tiiny' : spec.minds === 'stand-in')) {       // then the world is one that needs none, until they say otherwise or set one up
      spec.minds = none ? 'stand-in' : 'tiiny'; whoRow.paint(); says();
    }
    const ok = d.status.state === 'ok' && (!d.models || (d.models.ok && d.models.fits));
    const open = el('button', 'link', none ? 'Set up a Tiiny' : 'Open Tiiny'); open.type = 'button'; open.onclick = () => openSetup(tiiny);
    ready.replaceChildren(...(none && spec.minds === 'stand-in' ? [icon('info', 14), ' No Tiiny is set up on this computer, so this world starts without one: it builds and grows, and nobody talks. With a Tiiny every choice is a model’s own, and they speak. ', open]
      : ok ? [icon('check', 14), ' Your Tiiny is ready for a town.']
      : [icon('info', 14), ` Your Tiiny isn’t ready yet: ${d.status.state !== 'ok' ? d.status.why : d.models.ok ? 'there is no room on it beside what is loaded.' : 'it lacks a model a town needs.'} A world made now waits until it is. `, open]));
  }
  const means = el('p', 'tiny'), says = () => { means.textContent = MINDS[spec.minds][1]; };
  const whoRow = choice(Object.entries(MINDS).map(([k, v]) => [k, v[0]]), () => spec.minds, v => { spec.minds = v; chose = true; says(); tiiny(); });
  body.append(el('h3', '', 'Who thinks for it'), whoRow, means, ready,
    el('p', 'tiny', 'This can be changed later, under Settings.'));
  says(); tiiny();

  const note = el('div'), go = el('button', 'btn go', icon('check', 17), 'Create this world'), cancel = el('button', 'btn', 'Cancel'); go.type = cancel.type = 'button';
  cancel.onclick = () => root.remove();
  go.onclick = async () => {
    go.disabled = true;
    const r = await post('/api/worlds', {...spec, name: spec.name.trim() || newName()});
    if (r.error) { go.disabled = false; return note.replaceChildren(el('p', 'tone-critical', r.error)); }
    location.reload();
  };
  root.append(el('div', 'panel side', el('header', '', icon('sprout', 22), el('h2', '', 'A new world')), body, note, el('div', 'foot', cancel, go)), el('div', 'view', cv, facts));
  $('front').append(root);
  looking(cv, cam, draw);
  addEventListener('resize', draw);
  refresh(true);
}
