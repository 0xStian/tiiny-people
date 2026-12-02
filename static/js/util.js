/* Small things every part of the page uses: making elements, asking the server, the state they share. */
export const $ = id => document.getElementById(id);

/* el('div', 'card big', 'text', otherElement, …): an element with classes and what is inside it. */
export function el(tag, cls, ...kids) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  for (const k of kids.flat()) if (k != null && k !== false) e.append(k);
  return e;
}
export const svg = (tag, attrs = {}, text) => {
  const e = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text != null) e.textContent = text;
  return e;
};
export const get = async path => (await fetch(path)).json();
/* What this browser keeps for the page (its settings, what was asked of whom, up to where the town's story was seen).
   Until 6.0 it was kept under the program's old name: what is found there is carried over, once. A browser that keeps
   nothing (private windows do that) is no error: then nothing is kept. */
export const kept = {
  get(key) {
    try {
      let v = localStorage.getItem('tiinypeople' + key);
      if (v == null && (v = localStorage.getItem('terrarium' + key)) != null) { localStorage.setItem('tiinypeople' + key, v); localStorage.removeItem('terrarium' + key); }
      return v;
    } catch (e) { return null; }
  },
  set(key, value) { try { localStorage.setItem('tiinypeople' + key, String(value)); } catch (e) { /* not kept, then */ } },
};
export const post = async (path, body = {}) => {
  const got = await (await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Tiiny-People': '1'}, body: JSON.stringify(body)})).json();
  if (got && got.watching) refused(got.error);
  return got;
};
/* The page draws no control that a watching device can't use. Should one slip through, this says why nothing happened. */
let refusedAt = 0;
function refused(text) {
  if (Date.now() - refusedAt < 8000) return;
  refusedAt = Date.now();
  bus.emit('notice', {kind: 'abandoned', ic: 'info', text: `${text} This device is watching.`});
}

/* What the parts tell each other: bus.on('pick', fn), bus.emit('pick', {...}). */
const heard = {};
export const bus = {
  on(name, fn) { (heard[name] = heard[name] || []).push(fn); },
  emit(name, data) { for (const fn of heard[name] || []) fn(data); },
};

/* The state the whole page shares. W: the world (its map and rules); cur: the moment shown; live: is that moment now?;
   selected: the inhabitant that is followed; S: who decides and whether the town waits; names, hues: of everyone ever seen. */
/* Where this program lives, and a link there (the page's only way out: nothing is fetched from it). */
export const HOME = 'https://github.com/0xStian/tiiny-people';
export function homeLink(text = HOME.replace('https://', '')) {
  const a = document.createElement('a');
  a.className = 'link home'; a.href = HOME; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = text;
  return a;
}
export const A = {app: null, W: null, cur: null, prev: null, live: true, selected: null, S: {paused: false, why: '', minds: 'stand-in'}, names: {}, hues: {}, gotAt: 0};
/* Is this page open on another device than the computer that runs the town, and the town not opened to every device?
   Then it watches: it sees everything and changes nothing (the program says which it is, and refuses what a watching
   device would send). */
export const onlooker = () => !!(A.app && A.app.you === 'guest');

export const pretty = id => A.names[id] || 'someone';
export const kindWord = k => String(k || '').replace('_', ' ');
export const aKind = k => (/^[aeiou]/.test(k) ? 'an ' : 'a ') + kindWord(k);
export const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
export const list = items => items.length < 2 ? (items[0] || '') : `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`;
export const cap = s => s ? s[0].toUpperCase() + s.slice(1) : s;
export const TRADE = {wood: 'woodcutter', stone: 'mason', build: 'builder', farm: 'farmer', fish: 'fisher', weave: 'weaver', smith: 'smith', herd: 'shepherd'};
/* So much of something, in words: {wood: 12} → "12 wood". */
export const goods = things => list(Object.entries(things || {}).map(([r, n]) => `${n} ${r}`));
/* What is made, in words, from how the world names it: "axe:stone" is a stone axe, "scarf:b7" a scarf for someone, "cloth" cloth. */
export function madeWord(arg, tier) {
  const [what, rest] = String(arg || '').split(':'), of = tier || (rest === 'stone' || rest === 'iron' ? rest : '');
  if (of) return `${of === 'iron' ? 'an' : 'a'} ${of} ${what}`;
  if (['cloth', 'bricks', 'iron'].includes(what)) return what + (rest === 'wool' ? ' from wool' : '');
  return `a ${what}` + (rest && A.names[rest] ? ` for ${A.names[rest]}` : '');
}
/* The words for an inhabitant: `sex` is 'she' or 'he' (anything else: one of a past from before they were either, “it”).
   pro('she') → {he: 'she', him: 'her', his: 'her', himself: 'herself', He: 'She', Him: 'Her', His: 'Her'}. */
const WORDS_FOR = {she: {he: 'she', him: 'her', his: 'her', himself: 'herself'}, he: {he: 'he', him: 'him', his: 'his', himself: 'himself'}, '': {he: 'it', him: 'it', his: 'its', himself: 'itself'}};
export function pro(sex) {
  const w = WORDS_FOR[sex] || WORDS_FOR[''];
  return {...w, He: cap(w.he), Him: cap(w.him), His: cap(w.his)};
}

/* A tick as words: "day 2, 14:05". */
export function when(t, short = false) {
  const day = A.W ? A.W.day : 1440, d = Math.floor(t / day) + 1, m = t % day;
  const clock = `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
  return short ? clock : `day ${d}, ${clock}`;
}
export const dayOf = t => Math.floor(t / (A.W ? A.W.day : 1440));

/* What a bot is doing, in a few words, and the icon for it. `b` is a bot of a frame. */
export function doing(b) {
  const B = id => (A.cur && A.cur.buildings.find(x => x.id === id)) || null, site = B(b.arg);
  const what = site ? kindWord(site.kind) : 'building';
  if (!b.task) return ['thinking what to do', 'think'];
  const t = b.task, way = b.moving;
  if (t === 'gather') return [{food: way ? 'off to find food' : 'gathering food', wood: way ? 'off to cut wood' : 'cutting wood', stone: way ? 'off to break stone' : 'breaking stone',
    reeds: way ? 'off to cut reeds' : 'cutting reeds', clay: way ? 'off to dig clay' : 'digging clay', ore: way ? 'off to the rocks for ore' : 'breaking out ore'}[b.arg] || 'gathering', ['food', 'wood', 'stone'].includes(b.arg) ? b.arg : 'stone'];
  if (t === 'make') { const at = B(b.at); return [way ? `on the way to the ${at ? kindWord(at.kind) : 'workshop'}` : `making ${madeWord(b.arg)}`, 'hammer']; }
  if (t === 'eat') return ['eating', 'berry'];
  if (t === 'rest') return [way ? 'going home to sleep' : 'asleep', 'moon'];
  if (t === 'talk') return [way ? `walking over to ${pretty(b.arg)}` : `talking with ${pretty(b.arg)}`, 'chat'];
  if (t === 'give') return [way ? `bringing food to ${pretty(b.arg)}` : `giving food to ${pretty(b.arg)}`, 'heart'];
  if (t === 'raise') return [`raising a child with ${pretty(b.arg)}`, 'sprout'];
  if (t === 'found') return [b.arg === 'wall' ? (way ? 'off to mark out the town’s wall' : 'marking out the town’s wall') : way ? `off to mark out ${aKind(b.arg)}` : `marking out ${aKind(b.arg)}`, 'flag'];
  if (t === 'help' && site && site.done && site.up) return [way ? `on the way to the ${what} that is being raised` : Object.keys(site.up.need || {}).length ? `bringing materials to the ${what}` : `raising the ${what}`, 'hammer'];
  if (t === 'help') return [way ? `on the way to the ${what}` : site && site.need && Object.keys(site.need).length ? `bringing materials to the ${what}` : `building the ${what}`, 'hammer'];
  if (t === 'wall') return [way ? 'on the way to the town wall' : 'building the town wall', 'wall'];
  if (t === 'move') return ['moving into a house', 'home'];
  if (t === 'farm') return [way ? 'on the way to the field' : 'working the field', 'sprout'];
  if (t === 'store') return ['bringing goods to the store', 'box'];
  if (t === 'take') return ['fetching food from the store', 'box'];
  if (t === 'attend') return [way ? 'on the way to the assembly' : 'at the assembly', 'chat'];
  if (t === 'pave') return [way ? 'off to pave the trail' : 'paving the trail', 'stone'];
  if (t === 'herd') return [b.out ? 'off to herd the wild sheep home' : 'driving the sheep home to the pen', 'sheep'];
  if (t === 'shear') return [way ? 'on the way to the pen' : 'shearing the sheep', 'sheep'];
  if (t === 'watch') return [way ? 'off to the tower, to keep watch' : 'keeping watch at the tower', 'eye'];
  if (t === 'flee') return ['running for home: wolves!', 'wolf'];
  if (t === 'visit') return [b.guest === 'trader' ? (b.leaving ? 'going on to the next town' : way ? 'on the way to the town’s store' : 'at the store, with goods and with news from elsewhere')
    : b.leaving ? 'walking on' : way ? 'coming to the town' : 'waiting by the fire, to ask the assembly whether to stay', b.guest === 'trader' ? 'pack' : 'walk'];
  if (t === 'explore') return [b.far ? (way ? 'walking off to look around where nobody has looked yet' : 'looking around where nobody has looked before') : 'looking around', 'compass'];
  if (t === 'outing') {             // out at one of the land's places
    const q = ((A.places && A.places()) || []).find(q => q.id === b.arg) || {}, name = q.name || {spring: 'the hot spring', greattree: 'the giant tree', crag: 'the crag', beetree: 'the bee tree'}[q.kind] || 'a place out on the land';
    return [{spring: way ? `on the way out to ${name}` : `bathing in ${name}`, greattree: way ? `on the way out to ${name}` : `sitting under ${name}`, crag: way ? `on the way up to ${name}` : `looking out over the land from ${name}`}[q.kind] || `on the way out to ${name}`, 'compass'];
  }
  if (t === 'idle') return ['taking it easy', 'leaf'];
  return [t, 'leaf'];
}
export const INTENT = {gather: {food: 'get food', wood: 'cut wood', stone: 'break stone'}, eat: 'eat', take: 'fetch food from the store', store: 'bring goods to the store', rest: 'sleep',
  explore: 'look around', idle: 'do nothing for a while', farm: 'work in the fields', attend: 'go to the assembly', pave: 'pave the trail', wall: 'work on the town wall',
  move: 'move into the empty house', improve: 'raise the house by a step', herd: 'herd the wild sheep home', shear: 'shear the sheep', watch: 'keep watch at the tower'};
const OUTING = {spring: 'bathe in', greattree: 'sit a while under', crag: 'look out from', beetree: 'take honey from'};
export function intentText(intent) {
  const [k, arg] = String(intent).split(':'), b = A.cur && A.cur.buildings.find(x => x.id === arg);
  if (k === 'gather') return INTENT.gather[arg] || {reeds: 'cut reeds', clay: 'dig clay', ore: 'break out ore'}[arg] || 'gather';
  if (k === 'talk') return `talk with ${pretty(arg)}`;
  if (k === 'give') return `give food to ${pretty(arg)}`;
  if (k === 'raise') return `raise a child with ${pretty(arg)}`;
  if (k === 'help') return `work on the ${b ? kindWord(b.kind) : 'building'}`;
  if (k === 'build') return arg === 'wall' ? 'mark out a wall round the town' : arg === 'house' ? 'build a house of one’s own' : `start ${aKind(arg)}`;
  if (k === 'make') return `make ${madeWord(String(intent).slice(5))}`;
  if (k === 'outing') { const q = ((A.places && A.places()) || []).find(q => q.id === arg); return q ? `${OUTING[q.kind] || 'go out to'} ${q.name || 'the ' + ({spring: 'hot spring', greattree: 'giant tree', crag: 'crag', beetree: 'bee tree'}[q.kind] || 'place')}` : 'go out to a place on the land'; }
  return INTENT[k] || intent;
}
export const KIND = {eat: 'eat', food: 'get food', wood: 'cut wood', stone: 'break stone', store: 'bring goods to the store', sleep: 'sleep', company: 'seek company',
  give: 'give food away', family: 'raise a child', work: 'work on a building', field: 'work in the fields', build: 'start a building', explore: 'look around', idle: 'do nothing', attend: 'go to the assembly',
  material: 'fetch material', make: 'make something', home: 'see to a home of one’s own', watch: 'keep watch', place: 'go out to a place on the land'};
export const KIND_ICON = {eat: 'berry', food: 'berry', wood: 'wood', stone: 'stone', store: 'box', sleep: 'moon', company: 'chat', give: 'heart', family: 'sprout', work: 'hammer',
  field: 'sprout', build: 'flag', explore: 'compass', idle: 'leaf', attend: 'chat', material: 'stone', make: 'hammer', home: 'home', watch: 'eye', place: 'compass'};
/* What a house is, by how far it has been raised. */
export const HOUSE = ['', 'a timber house', 'a brick house with a chimney', 'a house of two floors with a garden'];
/* Whose a building of a frame is, in words: "Mina’s house", "Mina and Olo’s house"; '' for what belongs to all. */
export const whose = b => b && b.kind === 'house' && (b.owners || []).length ? `${list(b.owners.map(pretty))}’s house` : '';
