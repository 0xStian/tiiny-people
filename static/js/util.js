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
/* Whether an inhabitant of the moment shown is a she or a he ('' for one from a past from before, or one no more). */
export const sexOf = id => ((A.cur && A.cur.by && A.cur.by[id]) || (A.cur && A.cur.bots.find(b => b.id === id)) || {}).sex || '';
export const kindWord = k => GREAT_WORK[k] || String(k || '').replace('_', ' ');
export const aKind = k => (/^[aeiou]/.test(k) ? 'an ' : 'a ') + kindWord(k);
export const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
export const list = items => items.length < 2 ? (items[0] || '') : `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`;
export const cap = s => s ? s[0].toUpperCase() + s.slice(1) : s;
export const TRADE = {wood: 'woodcutter', stone: 'mason', build: 'builder', farm: 'farmer', fish: 'fisher', weave: 'weaver', smith: 'smith', herd: 'shepherd', heal: 'healer'};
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

/* The offices a town fills for a season, and the colour of the mark each wears by its name. */
export const OFFICE = {speaker: ['speaker', '#e8b83a'], keeper: ['keeper of the store', '#62a86c'], captain: ['captain of the watch', '#6f9fe0']};
/* The great works, as they are called. */
export const GREAT_WORK = {lighthouse: 'lighthouse', mill: 'mill and bakery', school: 'school', bathhouse: 'bathhouse at the hot spring'};
/* Whoever watches the town, as the town speaks of them: by the name it has given, or without one. And what can be asked of them. */
export const whoever = (short = false) => (A.cur && A.cur.watch && A.cur.watch.name) || (short ? 'whoever watches' : 'whoever watches over the town');
export const WISH = {rain: 'rain for the fields', clear: 'a clear sky', food: 'food for the town', wood: 'wood for what the town is building', stone: 'stone for what the town is building', sign: 'a sign that someone is there'};
/* What a bot is doing, in a few words, and the icon for it. `b` is a bot of a frame. */
export function doing(b) {
  const B = id => (A.cur && A.cur.buildings.find(x => x.id === id)) || null, site = B(b.arg);
  const what = site ? kindWord(site.kind) : 'building';
  if (!b.task) return ['thinking what to do', 'think'];
  const t = b.task, way = b.moving;
  if (t === 'gather') return [{food: way ? 'off to find food' : 'gathering food', wood: way ? 'off to cut wood' : 'cutting wood', stone: way ? 'off to break stone' : 'breaking stone',
    reeds: way ? 'off to cut reeds' : 'cutting reeds', clay: way ? 'off to dig clay' : 'digging clay', ore: way ? 'off to the rocks for ore' : 'breaking out ore',
    herbs: way ? 'off to gather herbs' : 'gathering herbs'}[b.arg] || 'gathering', ['food', 'wood', 'stone'].includes(b.arg) ? b.arg : b.arg === 'herbs' ? 'leaf' : 'stone'];
  if (t === 'make') { const at = B(b.at); return [way ? `on the way to the ${at ? kindWord(at.kind) : 'workshop'}` : `making ${madeWord(b.arg)}`, 'hammer']; }
  if (t === 'eat') return ['eating', 'berry'];
  if (t === 'pick') return [way ? 'off to pick fruit' : 'picking fruit', 'berry'];
  if (t === 'leisure') { const [k, wid] = String(b.arg).split(':'), w = B(wid);         // (lives of their own) free time
    return [way ? `off to ${k === 'visit' ? (w && w.name ? w.name : 'somebody’s work') : k === 'play' ? 'the children' : k === 'stars' || k === 'flowers' ? 'the meadow' : k === 'whittle' ? 'whittle at home' : 'the water'}`
      : {fish: 'fishing for fun', swim: 'swimming', skate: 'sliding on the ice', play: 'playing with the children', whittle: 'whittling', sing: 'singing by the water',
         flowers: 'picking flowers', stars: 'watching the stars'}[k] || `spending a while at ${w && w.name ? w.name : 'somebody’s work'}`, k === 'stars' ? 'moon' : k === 'sing' ? 'sound' : 'sun']; }
  if (t === 'rest' && b.ill != null) return [way ? 'going home to lie down: a fever' : 'lying ill with a fever', 'moon'];
  if (t === 'rest') return [way ? 'going home to sleep' : 'asleep', 'moon'];
  if (t === 'tend') return [way ? `on the way to sit with ${pretty(b.arg)}, who is ill` : `sitting with ${pretty(b.arg)}, who is ill`, 'heart'];
  if (t === 'douse') return [way ? 'running with water to the fire' : 'putting out the fire', 'flame'];
  if (t === 'talk') return [way ? `walking over to ${pretty(b.arg)}` : `talking with ${pretty(b.arg)}`, 'chat'];
  if (t === 'idle' && b.ill != null) return ['up and about, weak with a fever', 'leaf'];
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
  // (something happens every day) what someone does about an incident
  const inc = ((A.cur && A.cur.tales && A.cur.tales.now) || []).find(i => i.id === b.arg) || {};
  if (t === 'lost') return [b.lost === 'home' ? 'on the way home again, found' : way ? 'wandering in the forest, lost' : 'lost in the forest, and frightened', 'search'];
  if (t === 'listen') return [way ? 'on the way to the fire, to hear the bard' : 'listening to the bard by the fire', 'sound'];
  if (t === 'search') return [`searching the forest for ${inc.name || 'the lost child'}`, 'search'];
  if (t === 'chase') return [way ? 'off to drive the bear away' : 'shouting and waving at the bear', 'bear'];
  if (t === 'burn') return [way ? 'off to the blighted bushes' : 'cutting out and burning blighted bushes', 'flame'];
  if (t === 'mice') return [way ? 'off to the store, to set traps for the mice' : 'setting traps for the mice in the store', 'mouse'];
  if (t === 'seek') return [way ? 'off to look for the star that fell' : 'looking for the star that fell', 'star'];
  if (t === 'expedition') return [way ? 'on an expedition, following the old map' : 'looking about where the old map leads', 'map'];
  if (t === 'race') return [inc.stage === 'running' && way ? 'running in the footrace!' : way ? 'on the way to the start of the footrace' : inc.stage === 'won' ? 'back from the footrace, out of breath' : 'waiting for the footrace to begin', 'walk'];
  if (t === 'guard') return [way ? 'off to keep watch at the store' : 'keeping watch at the store in the dark', 'eye'];
  if (t === 'visit' && GUEST_DOING[b.guest]) return [GUEST_DOING[b.guest](b, way), b.guest === 'bard' ? 'sound' : b.guest === 'peddler' ? 'pack' : 'walk'];
  if (t === 'visit') return [b.guest === 'trader' ? (b.leaving ? 'going on to the next town' : way ? 'on the way to the town’s store' : 'at the store, with goods and with news from elsewhere')
    : b.leaving ? 'walking on' : way ? 'coming to the town' : 'waiting by the fire, to ask the assembly whether to stay', b.guest === 'trader' ? 'pack' : 'walk'];
  if (t === 'explore') return [b.far ? (way ? 'walking off to look around where nobody has looked yet' : 'looking around where nobody has looked before') : 'looking around', 'compass'];
  if (t === 'outing') {             // out at one of the land's places
    const q = ((A.places && A.places()) || []).find(q => q.id === b.arg) || {}, name = q.name || {spring: 'the hot spring', greattree: 'the giant tree', crag: 'the crag', beetree: 'the bee tree',
      ruins: 'the old ruins', waterfall: 'the waterfall', cave: 'the cave', pond: 'the lily pond'}[q.kind] || 'a place out on the land';
    const swim = A.cur && A.cur.clock && A.cur.clock.season === 'summer';
    return [way ? (q.kind === 'crag' ? `on the way up to ${name}` : `on the way out to ${name}`) : {spring: `bathing in ${name}`, greattree: `sitting under ${name}`, crag: `looking out over the land from ${name}`,
      ruins: `looking round ${name}`, waterfall: swim ? `swimming under ${name}` : `sitting by ${name}`, cave: `exploring ${name} with a torch`, pond: `sitting by ${name}`}[q.kind] || `out at ${name}`, 'compass'];
  }
  if (t === 'wish') return [way ? `on the way to ask ${whoever(true)} for something` : `asking ${whoever(true)} for ${WISH[b.arg] || 'something'}`, 'star'];
  if (t === 'idle') return ['taking it easy', 'leaf'];
  return [t, 'leaf'];
}
/* Who someone from elsewhere is, in a few words; and what it is doing while it is here. */
export const GUEST = {trader: 'a trader who is passing through', stranger: 'a stranger who asks to stay', bard: 'a wandering bard', peddler: 'a peddler with a cart of wares', traveller: 'one of a family of travellers'};
const GUEST_DOING = {bard: (b, way) => b.leaving ? 'walking on to the next town' : way ? 'coming to the town, with a lute' : 'by the fire, waiting to sing tonight',
  peddler: (b, way) => b.leaving ? 'pulling the cart on to the next town' : way ? 'pulling a cart of wares to the town’s store' : 'at the store, with a cart of wares',
  traveller: (b, way) => b.leaving ? 'walking on with the family' : way ? 'coming to the town with the family' : 'waiting by the fire with the family'};
export const INTENT = {gather: {food: 'get food', wood: 'cut wood', stone: 'break stone'}, eat: 'eat', take: 'fetch food from the store', store: 'bring goods to the store', rest: 'sleep',
  explore: 'look around', idle: 'do nothing for a while', farm: 'work in the fields', attend: 'go to the assembly', pave: 'pave the trail', wall: 'work on the town wall',
  move: 'move into the empty house', improve: 'raise the house by a step', herd: 'herd the wild sheep home', shear: 'shear the sheep', watch: 'keep watch at the tower'};
const OUTING = {spring: 'bathe in', greattree: 'sit a while under', crag: 'look out from', beetree: 'take honey from', ruins: 'look round', waterfall: 'go out to', cave: 'go into', pond: 'sit by'};
export const LEISURE = {fish: 'fish for fun', swim: 'swim', skate: 'slide on the ice', play: 'play with the children', whittle: 'whittle', sing: 'sing by the water',
  flowers: 'pick flowers', stars: 'watch the stars', visit: 'spend a while at somebody’s work'};
export function intentText(intent) {
  const [k, arg] = String(intent).split(':'), b = A.cur && A.cur.buildings.find(x => x.id === arg);
  if (k === 'leisure') return LEISURE[arg] || 'spend free time';
  if (k === 'pick') return 'pick fruit';
  const TALE = {listen: 'hear the bard sing', search: 'search the forest for the lost child', chase: 'drive the bear away', burn: 'burn the blighted bushes', mice: 'rid the store of mice',
    seek: 'look for the star that fell', expedition: 'follow the old map', race: 'run in the footrace', guard: 'keep watch at the store'};
  if (TALE[k]) return TALE[k];
  if (k === 'gather') return INTENT.gather[arg] || {reeds: 'cut reeds', clay: 'dig clay', ore: 'break out ore', herbs: 'gather herbs'}[arg] || 'gather';
  if (k === 'talk') return `talk with ${pretty(arg)}`;
  if (k === 'give') return `give food to ${pretty(arg)}`;
  if (k === 'raise') return `raise a child with ${pretty(arg)}`;
  if (k === 'wed') return `ask ${pretty(arg)} to share a roof`;
  if (k === 'teach') return `show ${pretty(arg)} how the work is done`;
  if (k === 'tend') return `sit with ${pretty(arg)}, who is ill`;
  if (k === 'douse') return 'put out the fire';
  if (k === 'help') return `work on the ${b ? kindWord(b.kind) : 'building'}`;
  if (k === 'build') return arg === 'wall' ? 'mark out a wall round the town' : arg === 'house' ? 'build a house of one’s own' : `start ${aKind(arg)}`;
  if (k === 'make') return `make ${madeWord(String(intent).slice(5))}`;
  if (k === 'wish') return `ask ${whoever(true)} for ${WISH[arg] || 'something'}`;
  if (k === 'outing') { const q = ((A.places && A.places()) || []).find(q => q.id === arg); return q ? `${OUTING[q.kind] || 'go out to'} ${q.name || 'the ' + ({spring: 'hot spring', greattree: 'giant tree', crag: 'crag', beetree: 'bee tree', ruins: 'old ruins', waterfall: 'waterfall', cave: 'cave', pond: 'lily pond'}[q.kind] || 'place')}` : 'go out to a place on the land'; }
  return INTENT[k] || intent;
}
export const KIND = {eat: 'eat', food: 'get food', wood: 'cut wood', stone: 'break stone', store: 'bring goods to the store', sleep: 'sleep', company: 'seek company',
  give: 'give food away', family: 'raise a child', work: 'work on a building', field: 'work in the fields', build: 'start a building', explore: 'look around', idle: 'do nothing', attend: 'go to the assembly',
  material: 'fetch material', make: 'make something', home: 'see to a home of one’s own', watch: 'keep watch', place: 'go out to a place on the land', wish: 'ask whoever watches',
  care: 'sit with someone ill', fire: 'put out a fire', teach: 'show someone young the work', wed: 'ask someone to share a roof',
  ambition: 'work toward what it has set its heart on', leisure: 'spend free time', incident: 'see to what is going on'};
export const KIND_ICON = {eat: 'berry', food: 'berry', wood: 'wood', stone: 'stone', store: 'box', sleep: 'moon', company: 'chat', give: 'heart', family: 'sprout', work: 'hammer',
  field: 'sprout', build: 'flag', explore: 'compass', idle: 'leaf', attend: 'chat', material: 'stone', make: 'hammer', home: 'home', watch: 'eye', place: 'compass', wish: 'star',
  care: 'heart', fire: 'flame', teach: 'book', wed: 'rings', ambition: 'star', leisure: 'sun', incident: 'alert'};
/* What a house is, by how far it has been raised. */
export const HOUSE = ['', 'a timber house', 'a brick house with a chimney', 'a house of two floors with a garden'];
/* Whose a building of a frame is, in words: "Mina’s house", "Mina and Olo’s house"; '' for what belongs to all. */
export const whose = b => b && b.kind === 'house' && (b.owners || []).length ? `${list(b.owners.map(pretty))}’s house` : '';
