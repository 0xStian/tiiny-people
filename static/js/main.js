/* Tiiny People's page. It starts here: the world is fetched, the town is drawn (world.js), and what floats over it
   (hud.js, cards/) is kept up to date. The page only draws: every moment, of now or of the past, comes from the
   server, and a new one arrives over the stream with every tick of the living world. */
import { A, $, get, post, kept, bus, when, pretty, kindWord, aKind, cap, plural, madeWord, TRADE, list, pro, HOUSE, goods, onlooker } from './util.js';
import * as world from './world.js';
import { initHud, onFrame, onStatus, notice, dockState, setPins, addPin, playing, said } from './hud.js';
import * as past from './past.js';
import * as lead from './play.js';
import * as watch from './watch.js';
import { openFilm, savePicture } from './film.js';
import { openCharacter } from './cards/character.js';
import { openBuilding } from './cards/building.js';
import { openPlace } from './cards/place.js';
import { openStory } from './cards/story.js';
import { openTown } from './cards/town.js';
import { openPeople } from './cards/people.js';
import { openTiiny, betterChat } from './cards/tiiny.js';
import { openSettings, prefs } from './cards/settings.js';
import { closeCard, cardOn } from './cards/base.js';
import { showLobby } from './lobby.js';
import { voice, voiceAgain, ambience, thunderclap, hum, hit, bell, murmur, crowdSays, howl, bleat } from './sound.js';
import { falling, thunder, forced } from './weather.js';

const boot = text => { $('boot').classList.remove('gone'); $('boot').firstElementChild.textContent = text; };

function status(s) {
  A.S = {paused: s.paused, why: s.why, kind: s.why_kind, minds: s.minds, tiiny: s.tiiny, thoughts: s.thoughts, hold: s.hold, voices: s.voices,
    pace: s.pace || s.seconds_per_tick, auto: !!s.auto, quick: s.quick !== false, passing: !!s.passing, choices: s.choices || null, brisk: s.brisk || 0.5};      // the speed that was set, whether the town chooses its own, and whether a night is passing
  if (s.seconds_per_tick) A.W.seconds_per_tick = s.seconds_per_tick;
  if (s.file_mb != null) A.W.file_mb = s.file_mb;
  onStatus(); bus.emit('status'); slow();
}
function frame(f, isLive, flow = isLive) { world.show(f, isLive, flow); onFrame(); bus.emit('frame'); }

/* ---- now and the past: see past.js ---- */

/* ---- whom the camera follows, and which card is open ---- */
/* `show`: the pick comes from a card, a face or a notice, not from the picture itself: then the camera goes there and
   marks it (world.lookAt), so that "look" shows where it is and not only what it is. */
function pick({bot, building, still, place, show}) {
  if (place) { openPlace(place); if (show) world.lookAt({place}, 1.6); return; }                     // one of the land's places
  if (bot && still) { openCharacter(bot); return; }            // (a stone in the graveyard: there is nobody to follow)
  if (bot) { A.selected = bot; world.cam.follow = true; world.cam.to = null; openCharacter(bot); if (show) world.lookAt({bot}); onFrame(); return; }
  if (building) { openBuilding(building); if (show) world.lookAt({building}, 1.5); return; }
  A.selected = null; if (cardOn('left')) closeCard('left'); onFrame();
}
const CARDS = {story: openStory, people: openPeople, town: openTown, tiiny: openTiiny, settings: openSettings};
function card(key) {
  if (key === 'worlds') return showLobby({over: true});       // the other worlds, over this one; it goes on running meanwhile
  const on = cardOn('right'); if (on && on.key === key) closeCard('right'); else CARDS[key]();
}

/* ---- what just happened: a notice, a sign over a head, a mark on the ribbon ---- */
const sexOf = id => ((A.cur && A.cur.by && A.cur.by[id]) || (A.cur && A.cur.bots.find(b => b.id === id)) || {}).sex || '';
function news(events) {
  for (const e of events) {
    const who = pretty(e.bot), look = id => () => pick({bot: id, show: true}), site = () => { openBuilding(e.building); if (!world.lookAt({building: e.building}, 1.5)) world.lookAt({pos: e.pos}, 1.5); };
    const told = said.n;
    if (e.k === 'greet') world.sign(e.a, 'bang', 1500);      // (a new plan shows by itself: the frame carries what each one has in mind)
    else if (e.k === 'declined') world.sign(e.bot, 'cloud', 5000);
    else if (e.k === 'site') {
      const what = e.kind === 'bridge' ? `a bridge across ${plural(e.span, 'tile')} of water, ${e.to === 'island' ? 'to land nobody has set foot on' : 'to cut a long way short'}` : e.kind === 'house' ? `a house of ${pro(sexOf(e.bot)).his} own` : aKind(e.kind);
      notice({kind: 'site', ic: e.kind === 'bridge' ? 'bridge' : e.kind === 'house' ? 'home' : 'flag', text: `${who} marked out the place for ${what}.`, acts: [['Show me', site]]}); addPin(e.t, 'site');
    } else if (e.k === 'built') {
      const text = e.kind === 'bridge' ? `The bridge is finished: ${e.to === 'island' ? 'the land beyond the water can be reached now' : 'the long way round the water is cut short'}. ${who} laid the last plank.`
        : e.kind === 'house' ? `${list((e.owners || [e.bot]).map(pretty))} ${(e.owners || []).length > 1 ? 'have' : 'has'} a house of ${(e.owners || []).length > 1 ? 'their' : pro(sexOf((e.owners || [e.bot])[0])).his} own now.` : `${who} finished the ${kindWord(e.kind)}.`;
      notice({kind: 'built', ic: e.kind === 'bridge' ? 'bridge' : e.kind === 'house' ? 'home' : 'hammer', text, acts: [['Show me', site]], ms: e.kind === 'bridge' ? 14000 : 9000}); addPin(e.t, 'built'); world.sign(e.bot, 'heart', 5000);
    } else if (e.k === 'raising') notice({kind: 'site', ic: 'home', text: `${who} has begun to raise ${pro(sexOf(e.bot)).his} house: it is to be ${HOUSE[e.level] || 'finer'}.`, acts: [['Show me', site]]});
    else if (e.k === 'raised') { notice({kind: 'built', ic: 'home', text: `${list((e.owners || [e.bot]).map(pretty))}’s house is ${HOUSE[e.level] || 'finer'} now.`, acts: [['Show me', site]]}); world.sign(e.bot, 'heart', 5000); }
    else if (e.k === 'moved') notice({kind: 'named', ic: 'home', text: `${list((e.owners || [e.bot]).map(pretty))} moved into the house that stood empty.`, acts: [['Show me', site]]});
    else if (e.k === 'heir') notice({kind: 'named', ic: 'home', text: `The house has come down to ${who}.`, acts: [['Show me', site]]});
    else if (e.k === 'wall') {
      const go = [['Show me', () => world.lookAt({pos: e.pos}, 1.3)]];
      if (e.what === 'planned') { notice({kind: 'site', ic: 'wall', text: `${who} marked out a wall round the town: ${e.parts} parts, with ${plural(e.gates, 'gate')} and ${plural(e.towers, 'tower')}. The work of many days.`, acts: go, ms: 16000}); addPin(e.t, 'wall'); }
      else if (e.closed) { notice({kind: 'built', ic: 'wall', text: `The wall is closed. ${who} set the last stone: no storm undoes what is built behind it now.`, acts: [['Show me', () => world.home()], ['Read more', openTown]], ms: 18000}); addPin(e.t, 'wall'); world.sign(e.bot, 'heart', 6000); }
      else if (e.kind !== 'wall' || e.done % 4 === 0) notice({kind: 'built', ic: 'wall', text: (e.kind === 'gate' ? `${who} finished a gate of the town wall` : e.kind === 'tower' ? `${who} finished a tower of the town wall` : `${who} finished another stretch of the town wall`) + `: ${e.done} of its ${e.of} parts stand.`, acts: go});
    }
    else if (e.k === 'named' && e.dog) notice({kind: 'named', ic: 'heart', text: `${who} has named the dog: “${e.name}”.`, acts: [['Show me', look(e.bot)]]});
    else if (e.k === 'dog' && e.what === 'stays') notice({kind: 'born', ic: 'heart', ms: 14000, text: `The dog that came with the trader has taken to ${who}: it stays.`, acts: [['Show me', look(e.bot)]]});
    else if (e.k === 'dog' && e.what === 'barked') notice({kind: 'died', ic: 'wolf', text: `${e.name || 'The dog'} is barking: wolves are near.`, acts: [['Show me', () => world.lookAt({pos: e.pos}, 1.6)]]});
    else if (e.k === 'titled') { notice({kind: 'named', ic: 'crown', ms: 14000, text: `${who} is called ${e.title} now: ${e.why}.`, acts: [['Show me', look(e.bot)]]}); addPin(e.t, 'titled'); }
    else if (e.k === 'vision') notice({kind: 'tale', ic: 'moon', text: `A dream was sent to ${who}: “${e.text}”`, acts: [['Show me', look(e.bot)]]});
    else if (e.k === 'named' && e.mark) notice({kind: 'named', ic: 'compass', text: `${who} called the ${world.PLACE[e.kind] || 'place'} “${e.name}”.`, acts: [['Show me', () => { openPlace(e.mark); world.lookAt({place: e.mark}, 1.6) || world.lookAt({pos: e.pos}, 1.6); }]]});
    else if (e.k === 'named') notice({kind: 'named', ic: 'star', text: `${who} called the ${kindWord(e.kind)} “${e.name}”.`, acts: [['Show me', () => openBuilding(e.building)]]});
    else if (e.k === 'discovered') {  // a place out on the land that nobody knew of
      const what = {spring: 'a hot spring', stones: 'a ring of old standing stones', greattree: 'a giant tree', beetree: 'a bee tree', crag: 'a lookout crag'}[e.kind] || 'a place';
      notice({kind: 'named', ic: 'compass', text: `${who} ${e.how === 'crag' ? `has seen ${what} from the crag` : `has found ${what}`}${e.way ? `, to the ${e.way} of the town` : ', close to the town'}. Nobody knew of it.`,
        acts: [['Show me', () => { openPlace(e.mark); world.lookAt({place: e.mark}, 1.6) || world.lookAt({pos: e.pos}, 1.6); }]], ms: 14000}); addPin(e.t, 'discovered'); world.sign(e.bot, 'bang', 4000);
    } else if (e.k === 'sighted') notice({kind: 'died', ic: 'eye', text: `From the crag, ${who} has seen a pack of wolves in the hills: they will come at nightfall.`, acts: [['Show me', look(e.bot)]], ms: 14000});
    else if (e.k === 'born') { notice({kind: 'born', ic: 'sprout', text: `${e.name} was born, ${e.sex === 'she' ? 'a girl, ' : e.sex === 'he' ? 'a boy, ' : ''}the child of ${e.parents.map(pretty).join(' and ')}.`, acts: [['Show me', look(e.bot)]], ms: 14000}); addPin(e.t, 'born'); }
    else if (e.k === 'died') { notice({kind: 'died', ic: 'feather', text: `${e.name} died of ${e.why}, ${plural(e.days, 'day')} old.`, ms: 14000}); addPin(e.t, 'died'); }
    else if (e.k === 'abandoned') notice({kind: 'abandoned', ic: 'leaf', text: e.raising ? 'The raising of a house was given up: it stays as it was.' : `The unfinished ${kindWord(e.kind)} was given up.`});
    else if (e.k === 'custom') { notice({kind: 'custom', ic: 'scroll', text: e.drop ? (e.kept ? `The town gave up a custom: “${e.was}”` : `${who} wanted a custom gone, and the town kept it: “${e.was}”`)
        : e.kept ? `The town took up a custom ${who} proposed: “${e.text}”` + (e.does ? ` ${e.does}` : '') : `${who} proposed a custom, and the town said no: “${e.text}”`, acts: [['Read more', openStory]], ms: e.does ? 18000 : 14000}); if (e.kept) addPin(e.t, 'custom'); if (e.pos) crowdSays(e.kept); }
    else if (e.k === 'age') { notice({kind: 'built', ic: 'crown', text: `${A.W.name} has grown into a ${e.name}: ${plural(e.people, 'inhabitant')}, ${e.stands} things built.`, acts: [['Read more', openTown], ['Watch how it grew', openFilm]], ms: 16000}); addPin(e.t, 'age'); }
    else if (e.k === 'paved' && [1, 25, 50, 100, 200, 400].some(m => e.all - e.n < m && m <= e.all))
      notice({kind: 'built', ic: 'stone', text: e.all - e.n < 1 ? `${who} laid the first stones on the town’s most trodden trail.` : `${e.all} stretches of the town’s ways are paved now.`, acts: [['Show me', () => world.lookAt({pos: e.pos}, 1.5)]]});
    else if (e.k === 'made' && e.first) notice({kind: 'built', ic: /cloak|hat|scarf|cloth/.test(e.what) ? 'cloak' : 'hammer', text: `${who} made the town’s first ${madeWord(e.what, e.tier).replace(/^an? /, '')}.`, acts: [['Show me', look(e.bot)]]});
    else if (e.k === 'gave') { notice({kind: 'born', ic: 'cloak', text: `${who} made a ${e.what} for ${pretty(e.to)}, and brought it over.`, acts: [['Show me', look(e.to)]]}); world.sign(e.to, 'heart', 5000); }
    else if (e.k === 'broke' && e.bot === A.selected) notice({kind: 'abandoned', ic: 'bolt', text: `${who}’s ${e.tier} ${e.tool} broke.`});
    else if (e.k === 'skilled' && e.level !== 'practised') notice({kind: 'named', ic: 'crown', text: `${who} is a ${e.level === 'master' ? 'master' : 'skilled'} ${TRADE[e.work] || e.work} now.`, acts: [['Show me', look(e.bot)]]});
    else if (e.k === 'bell') {                 // the town is called together: the bell is heard and seen, and whoever watches can go there
      world.ring(e.pos[0], e.pos[1]); bell(e.kind === 'funeral' ? 0.5 : 1);
      const where = e.site ? 'at the meeting place' : 'round a fire in its middle';
      notice({kind: e.kind === 'funeral' ? 'died' : 'tale', ic: e.kind === 'funeral' ? 'feather' : e.kind === 'feast' ? 'star' : 'chat', acts: [['Show me', () => world.lookAt({pos: e.pos}, 1.5)]], ms: 12000,
        text: e.kind === 'funeral' ? `The bell tolls: ${list(e.names)} ${e.names.length > 1 ? 'are' : 'is'} laid to rest in the graveyard this morning.` : e.kind === 'feast' ? `The bell rings: today is ${e.name}, and the town comes together ${where}.`
          : `The bell rings: the town gathers ${where}.`});
    } else if (e.k === 'assembly') {
      const also = (e.shown || []).length ? ` ${pretty(e.shown[0].by)} shows the town ${pro(sexOf(e.shown[0].by)).his} newborn, ${e.shown[0].name}.` : '';
      const rift = e.dispute ? ` ${pretty(e.dispute.a)} and ${pretty(e.dispute.b)} are called to have it out before everyone.` : '';
      const asks = e.stranger ? ` ${e.stranger.name}, the stranger, asks whether ${pro(e.stranger.sex).he} may stay.` : '';
      notice({kind: 'tale', ic: 'chat', text: `The assembly begins: ${plural(e.there.length, 'inhabitant')} came` + (e.away.length ? `, ${e.away.length === 1 ? pretty(e.away[0]) + ' is' : e.away.length + ' are'} missing.` : '.') + also + rift + asks,
        acts: [['Show me', () => world.lookAt({pos: e.pos}, 1.5)]], ms: also || rift || asks ? 14000 : 9000});
    } else if (e.k === 'feast') notice({kind: 'born', ic: 'star', text: `${cap(e.name)} has begun: ${plural(e.there.length, 'inhabitant')} came` + (e.ate ? `, and ${e.ate} food from the store is on the table.` : '.') +
      ((e.peace || []).length ? ` ${e.peace.map(([a, b]) => `${pretty(a)} and ${pretty(b)}`).join('; ')} let what stood between them be good again.` : ''), acts: [['Show me', () => world.lookAt({pos: e.pos}, 1.5)]], ms: 16000});
    else if (e.k === 'funeral') notice({kind: 'died', ic: 'feather', text: `${plural(e.there.length, 'inhabitant')} ${e.there.length === 1 ? 'stands' : 'stand'} at the grave of ${list(e.names)}.`, acts: [['Show me', () => world.lookAt({pos: e.pos}, 1.7)]], ms: 12000});
    else if (e.k === 'dispersed' && e.dispute) notice({kind: e.dispute.ends === 'settled' ? 'born' : 'tale', ic: e.dispute.ends === 'settled' ? 'heart' : 'chat', text: `${pretty(e.dispute.a)} and ${pretty(e.dispute.b)} had it out before the whole town` + (e.dispute.ends === 'settled' ? ', and made it up.' : ': they did not agree, but it has been said.')});
    else if (e.k === 'dream') { notice({kind: 'born', ic: 'star', text: `What ${who} longed for all ${pro(sexOf(e.bot)).his} life has come true: ${e.dream}.`, acts: [['Show me', look(e.bot)]], ms: 18000}); addPin(e.t, 'dream'); world.sign(e.bot, 'heart', 8000); }
    else if (e.k === 'pair') { notice({kind: 'born', ic: 'heart', text: `${who} and ${pretty(e.other)} are a pair now.`, acts: [['Show me', look(e.bot)]]}); world.sign(e.bot, 'heart', 6000); world.sign(e.other, 'heart', 6000); }
    else if (e.k === 'catch') notice({kind: 'named', ic: 'star', text: `${who} has caught the biggest fish anyone here has seen: ${e.size} cm.`, acts: [['Show me', look(e.bot)]]});
    else if (e.k === 'wolves' && e.what === 'came') {          // out of the dark: they are heard before they are seen
      howl(); setTimeout(howl, 9000);
      notice({kind: 'died', ic: 'wolf', text: e.ready ? `Wolves: ${e.n} of them have come out of the dark, as was seen from the crag. Someone stands ready at the tower, and the town sleeps on.`
        : `Wolves! ${e.n} of them have come out of the dark. Whoever is alone outdoors is in danger.`, acts: [['Show me', () => world.lookAt({pos: e.pos}, 1.3)]], ms: 16000}); addPin(e.t, 'wolves');
    } else if (e.k === 'wolves' && e.what === 'turned') { notice({kind: 'born', ic: 'eye', text: `${who} keeps watch at the tower: the wolves turn back.`, acts: [['Show me', look(e.bot)]], ms: 12000}); world.sign(e.bot, 'heart', 5000); }
    else if (e.k === 'wolves') notice({kind: 'tale', ic: 'wolf', text: 'The wolves are gone.'});
    else if (e.k === 'bitten') { notice({kind: 'died', ic: 'wolf', text: `A wolf has bitten ${who}, who was alone outdoors.`, acts: [['Show me', look(e.bot)]], ms: 12000}); world.sign(e.bot, 'cloud', 6000); }
    else if (e.k === 'raid') notice({kind: 'abandoned', ic: 'wolf', text: `Wolves have broken into the store and taken ${e.food} food.`, acts: [['Show me', site]]});
    else if (e.k === 'taken') notice({kind: 'abandoned', ic: 'wolf', text: `The wolves have taken a sheep ${e.pen ? 'out of the pen' : 'from the wild flock'}.`, acts: [['Show me', () => world.lookAt({pos: e.pos}, 1.5)]]});
    else if (e.k === 'herded') { bleat(); notice({kind: 'built', ic: 'sheep', text: `${who} has herded ${e.n} wild sheep home to the pen.`, acts: [['Show me', site]]}); }
    else if (e.k === 'lambs') { bleat(); notice({kind: 'born', ic: 'sheep', text: e.n === 1 ? 'A lamb was born in the pen.' : `${e.n} lambs were born in the pen.`, acts: [['Show me', site]]}); }
    else if (e.k === 'guest' && e.what === 'came') notice({kind: 'tale', ic: e.kind === 'trader' ? 'pack' : 'walk', acts: [['Show me', look(e.bot)]], ms: 14000,
      text: e.kind === 'trader' ? `${e.name}, the trader, is on the way to the town${e.again ? ' again' : ''}, with goods and with news from elsewhere.` + (e.dog ? ' A dog runs beside ' + pro(e.sex).him + '.' : '')
        : `A stranger, ${e.name}, is on the way to the town: ${pro(e.sex).he} wants to ask the assembly whether ${pro(e.sex).he} may stay.`});
    else if (e.k === 'trade') notice({kind: 'built', ic: 'pack', text: `${e.name}, the trader, took ${goods(e.took)} from the store and left ${goods(e.gave)} for it.`, acts: [['Show me', site]]});
    else if (e.k === 'joined') { notice({kind: 'born', ic: 'heart', text: `${e.name} may stay: ${e.yes} for it, ${e.no} against. ${pro(e.sex).He} lives in ${A.W.name} from now on.`, acts: [['Show me', look(e.bot)]], ms: 16000}); addPin(e.t, 'joined'); crowdSays(true); world.sign(e.bot, 'heart', 8000); }
    else if (e.k === 'turned') { notice({kind: 'abandoned', ic: 'walk', ms: 14000, text: e.unasked ? `The stranger ${e.name} walks on: nobody gave ${pro(e.sex).him} an answer.` : `The town has said no (${e.yes} for, ${e.no} against): the stranger ${e.name} walks on.`}); if (!e.unasked) crowdSays(false); }
    else if (e.k === 'chronicle') notice({kind: 'tale', ic: 'story', text: `Day ${e.day + 1} has been written into the chronicle.`, acts: [['Read it', openStory]]});
    else if (e.k === 'storm') notice({kind: 'abandoned', ic: 'storm', text: `The storm undid ${e.lost}% of the work on the unfinished ${kindWord(e.kind)}.`, acts: e.building ? [['Show me', () => openBuilding(e.building)]] : []});
    else if (e.k === 'sky' && (e.sky === 'storm' || e.sky === 'snow' || e.was === 'storm')) notice({kind: 'tale', ic: e.sky === 'storm' ? 'storm' : e.sky === 'snow' ? 'snow' : 'sun', text: e.sky === 'storm' ? 'A storm is coming up.' : e.sky === 'snow' ? 'It has begun to snow.' : 'The storm is over.'});
    else if (e.k === 'bond' && e.quarrel) { notice({kind: 'abandoned', ic: 'bolt', text: `${who} and ${pretty(e.other)} have quarrelled.`, acts: [['Show me', look(e.bot)]]}); world.sign(e.bot, 'cloud', 6000); world.sign(e.other, 'cloud', 6000); }
    else if (e.k === 'bond' && e.words) { notice({kind: 'abandoned', ic: 'cloud', text: `${who} and ${pretty(e.other)} have parted on bad terms.`, acts: [['Show me', look(e.bot)]]}); world.sign(e.bot, 'cloud', 5000); world.sign(e.other, 'cloud', 5000); }
    else if (e.k === 'bond' && e.aired) notice({kind: 'tale', ic: 'chat', text: `${who} and ${pretty(e.other)} have had it out.`, acts: [['Show me', look(e.bot)]]});
    else if (e.k === 'note' && e.sore) { const o = String(e.kind).split(':')[1]; notice({kind: 'tale', ic: 'cloud', text: `${who} holds something against ${pretty(o)}.`, acts: [['Show me', look(e.bot)]]}); world.sign(e.bot, 'cloud', 5000); }
    else if (e.k === 'bond' && e.made_up) { notice({kind: 'born', ic: 'heart', text: `${who} and ${pretty(e.other)} have made up.`, acts: [['Show me', look(e.bot)]]}); world.sign(e.bot, 'heart', 5000); world.sign(e.other, 'heart', 5000); }
    watch.heard(e, said.n > told ? said.text : '');       // whoever watches is shown it (watch.js): with the words the notice has, where there is one
  }
}

/* What happened since this browser last looked. */
async function away() {
  const key = `:seen:${A.W.name}:${A.W.seed}`, seen = Number(kept.get(key) || 0);
  setInterval(() => kept.set(key, A.W.last), 5000);
  if (!seen || A.W.last - seen < 180 || seen < A.W.first) return;
  const cards = (await get(`/api/story?from=${seen}&to=${A.W.last}`)).cards, n = k => cards.filter(c => c.kind === k).length;
  const bits = [n('built') && plural(n('built'), 'building') + ' finished', n('site') && plural(n('site'), 'site') + ' marked out', n('born') && plural(n('born'), 'child') .replace('childs', 'children') + ' born',
    n('died') && `${n('died')} died`, (n('custom') + cards.filter(c => c.kind === 'assembly' && c.text).length) && plural(n('custom') + cards.filter(c => c.kind === 'assembly' && c.text).length, 'custom') + ' proposed', n('talk') && plural(n('talk'), 'talk'),
    cards.some(c => c.kind === 'guest' && c.who === 'trader') && 'the trader came by', cards.some(c => (c.kind === 'assembly' && c.stranger && c.stranger.stays) || c.kind === 'joined') && 'a stranger was taken in',
    cards.filter(c => c.kind === 'wolves' && c.what === 'came').length && plural(cards.filter(c => c.kind === 'wolves' && c.what === 'came').length, 'night') + ' with wolves'].filter(Boolean);
  notice({kind: 'tale', ic: 'story', text: `While you were away (since ${when(seen)}): ${bits.length ? bits.join(', ') : 'a quiet time'}.`, acts: [['Read the story', openStory]], ms: 20000});
}

/* Said once for a town, in this browser: its words are written by a chat model, and a better one is on the Tiiny.
   (A town keeps the model it started with: one that ran for 87 days was still on the small one, with the bigger one
   beside it on the device, and nothing but a small line on the Tiiny card to say so.) */
async function hint() {
  if (onlooker() || !A.S.thoughts || !A.S.tiiny || !(A.S.tiiny.models || {}).chat) return;      // (advice for whoever runs the town)
  const key = `:hinted:chat:${A.W.name}:${A.W.seed}`, model = A.S.tiiny.models.chat;
  const look = (await get('/api/tiiny').catch(() => ({}))).look, better = look && look.reachable && look.fits ? betterChat(look.fits.chat || [], model) : [];
  if (!better.length || kept.get(key) === better[0].id) return;
  kept.set(key, better[0].id);
  const name = id => id.split('/').pop();
  notice({kind: 'tale', ic: 'tiiny', ms: 40000, text: `This town’s words are written by ${name(model)}. ${name(better[0].id)} is on your Tiiny too, and ${better[0].about}.`,
    acts: [[`Let ${name(better[0].id)} write`, async () => { const r = await post('/api/settings', {models: {chat: better[0].id}}); notice(r.error ? {kind: 'abandoned', ic: 'info', text: r.error} : {kind: 'built', ic: 'tiiny', text: `${name(better[0].id)} writes this town’s words from now on.`}); }], ['Open Tiiny', openTiiny]]});
}

/* A town that asks more of the Tiiny than it answers says so, once, and offers the speed at which the Tiiny keeps up.
   (A town of twenty at 4×: each stood ten of their own minutes between two tasks, and nothing on the page said why.
   The Tiiny answers about one choice a second, whatever is asked of it: only a slower town waits less.) */
let slowSince = 0;
function slow() {
  if (onlooker()) return;
  const c = A.S.choices, spt = A.S.pace, key = `:hinted:slow:${A.W.name}:${A.W.seed}`;
  if (!A.live || A.S.auto || A.S.hold || A.S.paused || A.S.passing || !c || c.n < 30 || c.median / spt < 7) { slowSince = 0; return; }
  slowSince = slowSince || Date.now();
  if (Date.now() - slowSince < 90000 || kept.get(key)) return;      // (for a minute and a half without a break: not for the bell's ten choices at once)
  kept.set(key, '1');
  notice({kind: 'tale', ic: 'tiiny', ms: 60000, text: `At this speed the town asks more of the Tiiny than it answers (${Math.round(c.a_minute)} choices a minute): whoever has finished something stands for about ${Math.round(c.median / spt)} of their own minutes before the next choice is there. With Auto the town runs as fast as the Tiiny can choose for all of them.`,
    acts: [['Run it with Auto', () => post('/api/pace', {auto: true, hold: false})], ['How it runs', openSettings]]});
}

async function start() {
  const [file, app] = await Promise.all([get('/static/version.json').catch(() => ({})), get('/api/app').catch(() => null)]);
  if (!app || app.error || app.version !== file.version)
    return boot('Tiiny People has been updated on this computer, but the program that is running is the old one. Stop it (Ctrl+C) and start it again, then reload this page.');
  A.app = app;
  document.body.classList.toggle('onlooker', onlooker());
  if (app.worlds && !app.world) { $('boot').classList.add('gone'); return showLobby(); }      // no town is open: the welcome page
  $('hud').hidden = false;
  A.W = await get('/api/world');
  A.places = world.thePlaces;
  document.title = `${A.W.name} · Tiiny People`;
  const cv = $('world'), c = A.W.center || [A.W.size[0] / 2, A.W.size[1] / 2];
  world.cam.x = c[0]; world.cam.y = c[1]; world.cam.z = Math.max(0.7, Math.min(1.7, innerWidth / ((innerWidth > 760 ? 15 : 7) * 64)));
  world.inset.left = innerWidth > 760 ? 76 : 0;
  initHud({worlds: app.worlds});
  bus.on('pick', pick); bus.on('unpick', () => { A.selected = null; onFrame(); });
  bus.on('card', card); bus.on('cards', c => dockState(c.right)); bus.on('watch', watch.toggle); bus.on('film', openFilm); bus.on('picture', savePicture);
  watch.initWatch();
  past.setup(frame, playing, onStatus);
  bus.on('seek', past.seek); bus.on('live', past.goLive); bus.on('play', past.toggle); bus.on('moment', past.moment); bus.on('speed', past.setSpeed);
  bus.on('followed', onFrame);
  bus.on('progress', () => openTown('progress'));
  bus.on('notice', notice);                                 // (a part of the page that has something to say, without knowing how it is said)
  if (!onlooker()) lead.resume();                           // someone may be led already (the page was loaded anew)           // the stage in the corner badge was pressed
  bus.on('lookat', what => world.lookAt(what, 1.5));        // something without a card of its own: a stretch of the wall
  world.start(cv);
  world.onShown(f => {                          // a line sounds when its moment is on the screen; one of the past, played back as it happened, is spoken again
    if (A.live) (f.folk || f.bots).forEach(b => b.voice && voice(b, A.S.tiiny && A.S.tiiny.voices, world.nearness(b.id)));
    else if (past.asItWas()) (f.folk || f.bots).forEach(b => b.said && f.t - b.said_t <= 1 && voiceAgain(b, world.nearness(b.id)));
  });
  setInterval(() => { if (A.live && A.cur && A.cur.wolves && Math.random() < 0.3) howl(0.6); }, 21000);        // while a pack is about, it is heard now and then
  thunder(thunderclap);
  bus.on('hum', hum); bus.on('hit', hit);
  // Whom this page follows: the Tiiny writes that one's passing thoughts (said every few seconds, and at once when it changes).
  let followed = null;
  const watching = () => { const who = A.live && !document.hidden && prefs.passing && A.selected ? A.selected : ''; if (who || followed) post('/api/watching', {bot: who}).catch(() => {}); followed = who; };
  setInterval(watching, 8000); bus.on('pick', () => setTimeout(watching, 50)); bus.on('unpick', () => setTimeout(watching, 50)); bus.on('prefs', watching);
  setInterval(() => { const f = A.cur && forced(A.cur); if (f) ambience({...falling(), sky: (f.sky || {}).sky || 'clear', night: f.clock.night, season: f.clock.season, hour: f.clock.hour}); }, 900);
  setInterval(() => {                           // many voices at once while the town stands together; quieter while one of them has the word
    const f = A.live && A.cur && A.cur.meet ? A.cur : null, there = f ? f.bots.filter(b => b.task === 'attend' && !b.moving) : [];
    murmur(there.length >= 2 ? Math.min(1, there.length / 7) * (there.some(b => b.said && b.said_to === 'all' && f.t - b.said_t <= b.hold) ? 0.35 : 1) : 0);
  }, 700);
  status(A.W);
  frame(await get('/api/frame?nodes=1'), true);
  setPins((await get('/api/pins')).pins);
  $('boot').classList.add('gone');
  const es = new EventSource('/api/stream');
  let opened = 0;
  es.onopen = async () => {                     // the stream came back after a break: if the program was changed meanwhile, start afresh
    if (opened++ && (await get('/api/app').catch(() => ({}))).version !== app.version) location.reload();
  };
  es.onerror = async () => {                    // the stream broke: has this world been closed (from another window)? then back to the welcome page
    const now = await get('/api/app').catch(() => null);
    if (now && !now.error && now.world !== app.world) location.reload();
  };
  let season = null, rested = -1;
  es.onmessage = m => {
    const f = JSON.parse(m.data);
    A.W.last = f.t; status(f);
    if (f.quiet === 'rest' && rested !== f.clock.day && !f.clock.night) {         // the town's day of rest: said once that day, to whoever watches
      rested = f.clock.day;
      notice({kind: 'tale', ic: 'heart', ms: 14000, text: 'Today is the town’s day of rest: by its custom nobody builds, fetches wood or stone, or makes things. There is food to see to, and each other.'});
    }
    if (season && f.clock.season !== season && f.clock.season === 'winter')       // the first morning of winter: said once, with what it means
      notice({kind: 'tale', ic: 'snow', ms: 16000, text: 'Winter has come: nothing grows now, and the town lives on what it has stored.' + (A.W.wolves && A.W.wolves !== 'none' ? ' On its nights wolves may come out of the dark.' : '')});
    season = f.clock.season;
    if (A.live && !past.playing()) { frame(f, true); news(f.events || []); } else onStatus();
  };
  away();
  setTimeout(hint, 6000);
  if (A.W.older) notice({kind: 'tale', ic: 'info', ms: 20000, text: 'This world was made by an earlier version of Tiiny People. It goes on from where it was; its older past is shown from hourly snapshots, and the moments between them may come out a little differently.'
    + (A.W.older_from && A.W.older_from < 11 ? ' New to it: its inhabitants are she and he from now on (their portraits are being written anew), and in the evening a bell calls them together.' : '')
    + (A.W.older_from && A.W.older_from < 12 ? ' Its land has reeds, clay and ore now: for cloth, bricks and iron, for tools and clothes.' : '')
    + (A.W.older_from && A.W.older_from < 13 ? ' From now on they wear trails into the land, and can build houses of their own, a bridge, and a wall round the town.' : '')
    + (A.W.older_from && A.W.older_from < 14 ? ' Whoever has a child together is a pair now; dreams can come true; the town keeps feasts, and lays its dead to rest.' : '')
    + (A.W.older_from && A.W.older_from < 15 ? ' Wild sheep graze on its far meadows now; on winter nights wolves may come; a trader calls every few days, and now and then a stranger asks to stay.' : '')
    + (A.W.older_from === 15 ? ' It was made while wolves, sheep, the trader and strangers were still being built: from now on it has them as they are meant to be, and they can be seen.' : '')
    + (A.W.older_from && A.W.older_from < 17 ? ' From now on whoever goes to sleep at night sleeps until morning.' : '')
    + (A.W.older_from && A.W.older_from < 18 ? ' The land has a moon now, full every eighth night.' : '')
    + (A.W.older_from && A.W.older_from < 19 ? ' And it has places nobody knows of yet: whoever walks off to look around may find them.' : '')
    + (A.W.older_from && A.W.older_from < 20 ? ' No path runs through a field any more: stones and trails that lay under something were taken up, and fields are walked round.' : '')
    + (A.W.older_from && A.W.older_from < 21 ? ' And at its assembly the town can now take up customs that change something: a day of rest, a watch by turns, lanterns at every door.' : '')
    + (A.W.older_from && A.W.older_from < 22 ? ' Its inhabitants can be asked things and sent a dream (on their cards), earn bynames by what they do, and a dog may come with the trader.' : '')
    + (A.W.older_from && A.W.older_from < 23 ? ' A talk that was chosen a moment ago is no longer lost when the neighbours have moved, and the town is asked for a child every four days at the most.' : '')
    + (A.W.older_from && A.W.older_from < 24 ? ' And you can be one of them now: “lead her” or “lead him” on an inhabitant’s card.' : '')});
}
start();
