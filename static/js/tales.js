/* Something happens every day (engine 31): an incident's moments in words, for a notice as it happens and for the
   town's story afterwards. An event {k: 'tale', kind, what, ...} comes from town/tales.py. */
import { A, pretty, pro, list, plural, cap, sexOf } from './util.js';

const WARES = {seedlings: 'seedlings of berry bushes', bees: 'a hive of bees', cat: 'a cat for the store', tool: 'a fine iron tool'};
const names = ids => list((ids || []).map(pretty));
const way = e => e.way ? `to the ${e.way}` : 'near the town';
const bushes = n => n === 1 ? 'one bush' : `${n} bushes`;
const paid = e => e.paid ? Object.entries(e.paid).map(([r, n]) => `${n} ${r}`).join(' and ') : '';

/* An incident's moment in words ('' for one that is not told), its icon, and how it is told: a notice's kind. */
export function taleText(e) {
  const who = pretty(e.bot), k = e.kind, w = e.what, p = pro(e.sex || sexOf(e.bot));
  if (k === 'bard') return {came: `A wandering bard, ${e.name}, is on the way to the town with a lute on ${p.his} back: ${p.he} will sing of the town’s past by the fire tonight.`,
    sang: `${e.name}, the bard, sings of the town’s past by the fire` + ((e.there || []).length ? `: ${plural(e.there.length, 'inhabitant')} listen.` : '.')}[w] || '';
  if (k === 'peddler') return {came: `${e.name}, a peddler, is pulling a cart of wares to the town’s store.`,
    offers: `${e.name}, the peddler, has set up by the store with ${list((e.wares || []).map(x => WARES[x] || x))}. ${pretty(e.asks)} chooses what the town buys.`,
    bought: e.ware ? `${who} bought ${WARES[e.ware] || e.ware} from the peddler for the town` + (paid(e) ? `, for ${paid(e)}` : '') + (e.ware === 'tool' && e.to ? `: it is ${pretty(e.to)}’s now.` : '.')
      : `${who} bought nothing from the peddler.`}[w] || '';
  if (k === 'travellers') return w === 'came' ? `A family of travellers is on the way: ${e.name}, with ${list(e.names || [])}. They want to ask the assembly whether they may stay.` : '';
  if (k === 'lost') return {strayed: `${e.name}, a child, has wandered off into the forest ${way(e)}.`, missing: `${e.name} has not come home! The child is lost in the forest ${way(e)}, and it is getting dark.`,
    found: `${who} has found ${e.name} in the forest, and brings the child home.`, home: `${e.name} has found the way home alone.`}[w] || '';
  if (k === 'bear') return {came: `A bear has come to the berry bushes ${way(e)}! Two or more together can drive it off.`,
    driven: `${names(e.by)} drove the bear away from the berry bushes.`, left: 'The bear has gone back into the forest' + (e.ate ? `, after stripping ${bushes(e.ate)} bare.` : '.'),
    swiped: `The bear went for ${who}, who came too close to it alone.`}[w] || '';
  if (k === 'bumper') return w === 'began' ? 'A time of plenty: the berry bushes are heavy with fruit, and the water is full of fish.' + (e.feast ? ' Tonight the town keeps a feast of plenty.' : '') : '';
  if (k === 'blight') return {began: `A blight is on the berry bushes ${way(e)}: unless the sick bushes are cut out and burnt, it spreads.`, spread: `The blight has spread: ${bushes(e.sick || e.n)} ${(e.sick || e.n) === 1 ? 'is' : 'are'} sick now.`,
    stopped: `${names(e.by)} cut out and burnt the blighted bushes: the blight is stopped.`, over: 'The blight on the berry bushes has burnt itself out.'}[w] || '';
  if (k === 'mice') return {began: 'There are mice in the store! They eat some of the town’s food every hour.', rid: `${names(e.by)} rid the store of the mice` + (e.ate ? `: they had eaten ${e.ate} food.` : '.'),
    over: `The mice have left the store, after eating ${e.ate || 0} food.`}[w] || '';
  if (k === 'star') return {fell: `A star falls from the sky, ${way(e)}!` + ((e.saw || []).length ? ` ${plural(e.saw.length, 'inhabitant')} saw it.` : ' Nobody was awake to see it.'),
    found: `${who} has found the star that fell: a warm, glittering stone.`,
    laid: `${who} lays the star-stone ` + (e.where === 'fire' ? 'by the town’s fire, for everyone to see.' : e.where === 'home' ? `in ${pro(sexOf(e.bot)).his} own home.` : `on the grave of ${e.dead || 'someone'}.`),
    over: 'Nobody found the star that fell: it has sunk into the moss.'}[w] || '';
  if (k === 'map') return {map: `${who} has found an old map, scratched on a piece of bark: it shows something ${way(e)}.`,
    hoard: `Following the old map, ${names(e.party)} found ${e.relic}, left behind by those who lived here long ago.`, reached: `Following the old map, ${who} found a place nobody knew of.`,
    over: 'Nobody followed the old map.'}[w] || '';
  if (k === 'race') return {called: `A footrace at noon, for ${e.feast}: from the fire out to the meadow ${way(e)} and back. Whoever wins is remembered.`,
    started: `They’re off: ${plural((e.runners || []).length, 'runner')} in the footrace!`, won: `${who} wins the footrace at ${e.feast}!`, off: 'Too few came to run: no footrace today.'}[w] || '';
  if (k === 'theft') return {night: 'Something is at the store in the dark…', missing: `Food has gone missing from the store in the night: ${e.food}.` + (e.suspect ? ` Some think ${pretty(e.suspect)} took it.` : ''),
    caught: `It was ${e.thief} that took the food` + (e.bot ? `: ${who} kept watch at the store and saw it.` : ': its tracks were found by the store.') + (e.suspect ? ` ${pretty(e.suspect)} took nothing.` : '')}[w] || '';
  if (k === 'windfall') return w === 'felled' ? `The storm has felled ${plural(e.n, 'tree')} ${way(e)}: wood for the taking.` : '';
  return '';
}

const ICON = {bard: 'sound', peddler: 'pack', travellers: 'walk', lost: 'search', bear: 'bear', bumper: 'berry', blight: 'leaf', mice: 'mouse', star: 'star', map: 'map', race: 'walk', theft: 'box', windfall: 'tree2'};
export const taleIcon = e => (e.kind === 'lost' && e.what === 'found') || (e.kind === 'race' && e.what === 'won') ? (e.what === 'won' ? 'crown' : 'heart') : e.kind === 'theft' && e.what === 'caught' ? 'eye' : ICON[e.kind] || 'star';
const TONE = {born: ['bard:sang', 'lost:found', 'lost:home', 'bear:driven', 'bumper:began', 'blight:stopped', 'star:found', 'map:hoard', 'map:reached', 'race:won', 'theft:caught', 'peddler:bought'],
  died: ['lost:missing', 'bear:came', 'bear:swiped', 'blight:began'], abandoned: ['blight:spread', 'mice:began', 'theft:missing', 'race:off'], named: ['star:fell', 'star:laid', 'map:map'], built: ['mice:rid']};
/* How a moment is told: the colour of its notice (and of its card in the story). */
export function taleTone(e) {
  const key = `${e.kind}:${e.what}`;
  for (const [tone, keys] of Object.entries(TONE)) if (keys.includes(key)) return tone;
  return 'tale';
}
/* The moments that get a mark on the time ribbon (as town/story.py TALE_PINS). */
export const TALE_PINS = new Set(['bard:sang', 'peddler:bought', 'lost:found', 'lost:home', 'bear:came', 'bumper:began', 'blight:began', 'mice:began', 'star:fell', 'star:laid', 'map:hoard', 'map:reached',
  'race:won', 'theft:caught', 'windfall:felled']);
/* The moments that stand longest on the screen. */
export const taleMs = e => ['lost:missing', 'bear:came', 'star:fell', 'race:won', 'theft:caught', 'lost:found', 'map:hoard', 'bard:sang'].includes(`${e.kind}:${e.what}`) ? 18000 : 13000;
