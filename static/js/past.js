/* The past, played back. Every moment of it comes from the server, rebuilt from what was recorded (no model is asked
   again); this module asks for them one after the other and hands them to the picture.

   Three things can be done with the past:
     seek(t)      a still of one moment (the time ribbon is dragged, a day of the growth chart is pressed);
     moment({t})  "go to this moment": a little before it, the camera on whoever it is about, and played from there
                  at the speed it happened, so that a talk is said line by line as it was, not flown over;
     toggle()     play from where the picture stands, or stop.
   The speeds: the town's own three (one world minute in two seconds, in one, in half a second: the past moves exactly
   as the living town does, every minute shown and walked through), and three for covering ground (ten minutes, an
   hour, six hours a second: the last two show stills, the last from the hourly copies the world keeps). */
import { A, $, get, bus, kept } from './util.js';
import * as world from './world.js';

/* key, label, what it means, world minutes between two moments shown, milliseconds each is shown for */
export const SPEEDS = [['1', '1× · as it happened', 'One world minute in two seconds, as the town lived it', 1, 2000], ['2', '2×', 'Twice as fast', 1, 1000], ['4', '4×', 'Four times as fast', 1, 500],
  ['10m', '10 minutes a second', 'Ten world minutes a second', 2, 200], ['1h', 'an hour a second', 'A world hour a second', 12, 200], ['6h', '6 hours a second', 'Six world hours a second: a day in four seconds', 60, 167]];
const BEFORE = 1;               // world minutes before a moment at which its playing begins: who it is about is seen first, then it happens
let show = null, onStop = null, onPast = () => {}; // main.js's way to put a moment on the screen; what the ribbon wants to know: playing or not, and that the page has left now
let player = null, seekTimer = null;
let speed = SPEEDS.find(s => s[0] === kept.get(':pastspeed')) || SPEEDS[0];

export function setup(showFrame, playingChanged, leftNow) { show = showFrame; onStop = playingChanged; onPast = leftNow || onPast; }
export const playing = () => !!player;
export const speedKey = () => speed[0];
/* Is the past being played as it happened (at one of the town's own speeds)? Then its lines are spoken again, too. */
export const asItWas = () => !!player && player.every === 1;

export function stop() {
  if (!player) return;
  clearInterval(player.timer); player = null;
  world.setPlayed(0);
  if (onStop) onStop(false);
}
export async function goLive() {
  stop(); clearTimeout(seekTimer);
  A.live = true; A.prev = null;
  show(await get('/api/frame?nodes=1'), true); bus.emit('jumped');
}
export function seek(t) {
  stop();
  if (t >= A.W.last) return goLive();
  A.live = false; onPast();
  clearTimeout(seekTimer);
  seekTimer = setTimeout(async () => { show(await get(`/api/frame?nodes=1&t=${Math.max(A.W.first, Math.round(t))}`), false); bus.emit('jumped'); }, 90);
}
/* A step of so many world minutes from the moment shown, forward or back (the arrow keys). */
export function step(by) { if (A.cur) { const t = A.cur.t + by; if (t >= A.W.last) goLive(); else seek(Math.max(A.W.first, t)); } }

export function setSpeed(key) {
  speed = SPEEDS.find(s => s[0] === key) || speed;
  kept.set(':pastspeed', speed[0]);
  if (player) { stop(); play(); }            // (changed while it plays: on from here at the new speed)
}
export function toggle() { if (player) stop(); else if (!A.live) play(); }

function play() {
  const [, , , every, ms] = speed;
  const me = player = {queue: [], busy: false, next: A.cur.t + every, every, ms, timer: null};
  A.live = false;
  world.setPlayed(ms / every);              // how long a world minute lasts on the screen: thoughts and what came of a talk stay to be read by that
  if (onStop) onStop(true);
  const ahead = Math.max(3, Math.ceil(2500 / ms));       // moments kept ready: two and a half seconds of them
  const fill = async () => {
    if (me.busy || me.queue.length >= ahead || me.next > A.W.last) return;
    me.busy = true;
    const got = await get(`/api/frames?from=${me.next}&n=${Math.min(60, ahead * 4)}&every=${every}`).catch(() => ({frames: []}));
    if (player !== me) return;
    me.queue.push(...got.frames);
    me.next = (got.frames.length ? got.frames[got.frames.length - 1].t : A.W.last) + every;
    me.busy = false;
  };
  const turn = () => {
    if (player !== me) return;
    const f = me.queue.shift();
    if (f) show(f, false, every <= 2);        // (moments a minute or two apart are walked through; further apart they are stills)
    else if (me.next > A.W.last && !me.busy) return goLive();       // the past has caught up with now
    fill();
  };
  fill().then(() => { if (player === me) { turn(); me.timer = setInterval(turn, ms); } });
}

/* "Go to this moment". `what`: {t, bot?, building?, place?, pos?}: when, and whom or what it is about. */
export async function moment(what) {
  stop(); clearTimeout(seekTimer);
  const t = Math.max(A.W.first, Math.round(what.t) - BEFORE);
  if (t >= A.W.last - 1) return goLive();
  A.live = false; onPast();
  show(await get(`/api/frame?nodes=1&t=${t}`), false); bus.emit('jumped');
  if (what.bot && A.cur.by[what.bot]) { A.selected = what.bot; world.cam.follow = true; world.cam.to = null; world.lookAt({bot: what.bot}); bus.emit('followed'); }
  else if (!(what.building && world.lookAt({building: what.building}, 1.5)) && !(what.place && world.lookAt({place: what.place}, 1.6)) && what.pos) world.lookAt({pos: what.pos}, 1.5);
  speed = SPEEDS[0];                          // as it happened, whatever speed was last used to cover ground
  if ($('step')) $('step').value = speed[0];
  play();
}

/* In the past, the space bar plays and stops, and the arrow keys step a world minute (with Shift: an hour). Not while something is being typed. */
addEventListener('keydown', e => {
  const on = (e.target && e.target.tagName) || '';
  if (A.live || !A.cur || e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(on) || (e.target && e.target.id === 'track')) return;
  if (e.key === ' ') { if (on !== 'BUTTON') { e.preventDefault(); toggle(); } }      // (on a button the space bar presses that button)
  else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); step((e.key === 'ArrowLeft' ? -1 : 1) * (e.shiftKey ? 60 : 1)); }
});
