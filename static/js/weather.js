/* The sky over the town: rain, storms, snow and fog, drawn over the picture, and the look of the moment (the season
   coming in, the snow that lies). Nothing here decides the weather: the world does (engine.weather); this shows it. */
import { A } from './util.js';
import { look } from './models.js';

/* The look of a frame, for everything that is drawn. `frac`: how far the picture is into that frame's tick. */
const ask = new URLSearchParams(location.search);       // /?season=winter&sky=storm&snow=1&wind=0.8 shows that look, whatever the town's own sky does (for whoever changes the drawing)
export function forced(frame) {
  if (!ask.has('season') && !ask.has('sky') && !ask.has('snow')) return frame;
  const sky = {...(frame.sky || {sky: 'clear', wind: 0, snow: 0})};
  if (ask.has('sky')) sky.sky = ask.get('sky');
  if (ask.has('snow')) sky.snow = Number(ask.get('snow'));
  if (ask.has('wind')) sky.wind = Number(ask.get('wind'));
  return {...frame, sky, clock: ask.has('season') ? {...frame.clock, season: ask.get('season')} : frame.clock};
}
export function lookOf(frame, W, frac = 0) {
  frame = forced(frame);
  const c = frame.clock, sd = W.season_days || 7, seasons = W.seasons || ['spring', 'summer', 'autumn', 'winter'];
  const turn = Math.floor(c.day / sd), season = c.season || seasons[(turn + (W.first_season || 0)) % seasons.length];
  const into = (c.day % sd) + (c.minute + frac) / (W.day || 1440);                // days since this season began
  const sky = frame.sky || {sky: 'clear', wind: 0, snow: 0};
  const dry = frame.calamity && frame.calamity.kind === 'drought' && frame.calamity.upon ? 1 : 0;       // (a drought: the land straw-coloured)
  return look(season, {mix: turn === 0 ? 1 : into, snow: sky.snow, wind: sky.wind, sky: sky.sky, rows: W.rows, dry, world: W.look});       // a world's first season was always there (and a world of 8.0 its own look)
}

/* The light of the hour (8.4): how dark it is (0 by day, 1 at night), how warm (the gold before sunset, the pink after
   sunrise: 0 to 1) and which of the two. The town's night is the same all year (that is when the world sleeps), but the
   evening darkens sooner the nearer winter is: a winter's evening is dark long before the town goes to bed, with its
   windows and lanterns lit; a summer's evening is golden until late. Deep night (from an hour after the town's night
   begins) is as it always was. */
const EARLY = {summer: 0, spring: 40, autumn: 75, winter: 130};          // minutes by which the evening darkens before the town's night
const clamp01 = x => Math.max(0, Math.min(1, x));
export function lightOf(minute, season, W) {
  const [dusk, dawn] = (W && W.night) || [1320, 360], early = EARLY[season] || 0, set = dusk - early;
  let dark = 0;
  if (minute >= set) dark = (minute - set) / (60 + early);               // the evening's twilight, then night: full an hour after the town's night begins
  else if (minute < dawn - 60) dark = 1;
  else if (minute < dawn) dark = (dawn - minute) / 60;
  let warm = 0, kind = '';
  if (minute >= set - 150 && minute < set + 50) { kind = 'dusk'; warm = minute < set ? (minute - set + 150) / 150 : 1 - (minute - set) / 50; }
  else if (minute >= dawn - 20 && minute < dawn + 100) { kind = 'dawn'; warm = minute < dawn + 20 ? (minute - dawn + 20) / 40 : 1 - (minute - dawn - 20) / 80; }
  return {dark: clamp01(dark), warm: clamp01(warm), kind};
}

/* What falls, and how hard: each eases towards what the sky asks for, so that rain sets in and stops. */
const now = {rain: 0, snow: 0, fog: 0, gloom: 0, wind: 0}, drops = [], flakes = [], splashes = [];
let last = 0, flash = 0, nextFlash = 0, onThunder = null;
export function thunder(fn) { onThunder = fn; }       // called when lightning strikes (for the sound of it)
export const falling = () => ({...now});

function want(sky, winter) {
  const s = sky.sky, wind = sky.wind || 0;
  return {rain: s === 'rain' ? 0.55 : s === 'storm' && !winter ? 1 : 0, snow: s === 'snow' ? 0.6 : s === 'storm' && winter ? 1 : 0, fog: s === 'fog' ? 1 : 0,
    gloom: s === 'storm' ? 1 : s === 'rain' || s === 'snow' ? 0.45 : s === 'cloudy' || s === 'fog' ? 0.22 : 0, wind: s === 'storm' ? Math.max(0.7, wind) : wind};
}

/* A sign in the sky, sent by whoever watches the town: a rainbow by day, a light with a long tail by night. `f`: how
   far through its time it is (0 to 1). It comes and goes softly; the comet crosses the sky meanwhile. */
export function drawSign(g, cw, ch, dpr, kind, f, t) {
  const a = Math.max(0, Math.min(1, f * 8, (1 - f) * 8));
  if (!(a > 0)) return;
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  if (kind === 'rainbow') {
    const cx = cw / 2, cy = ch * 1.02, R = Math.max(cw * 0.47, ch * 0.74), band = Math.max(6, R * 0.02);
    g.lineCap = 'butt'; g.lineWidth = band + 0.6;
    ['226,74,74', '240,150,60', '245,214,80', '110,190,100', '90,150,220', '140,110,200'].forEach((c, i) => {
      g.strokeStyle = `rgba(${c},${0.5 * a})`; g.beginPath(); g.ellipse(cx, cy, R - i * band, (R - i * band) * 0.84, 0, Math.PI, 2 * Math.PI); g.stroke();
    });
  } else {                               // from the right to the left, slowly, its tail behind it
    const x = cw * (0.84 - 0.6 * f), y = ch * (0.1 + 0.07 * f), len = Math.min(cw * 0.3, 320), tx = x + len * 0.98, ty = y - len * 0.2;
    const tail = g.createLinearGradient(x, y, tx, ty);
    tail.addColorStop(0, `rgba(255,248,220,${0.85 * a})`); tail.addColorStop(0.25, `rgba(190,220,255,${0.4 * a})`); tail.addColorStop(1, 'rgba(160,200,255,0)');
    g.fillStyle = tail; g.beginPath(); g.moveTo(x, y - 3.2); g.lineTo(tx, ty - 15); g.lineTo(tx, ty + 11); g.lineTo(x, y + 3.2); g.closePath(); g.fill();
    const glow = g.createRadialGradient(x, y, 0, x, y, 26);
    glow.addColorStop(0, `rgba(255,255,240,${a})`); glow.addColorStop(0.3, `rgba(220,235,255,${0.5 * a})`); glow.addColorStop(1, 'rgba(200,225,255,0)');
    g.fillStyle = glow; g.beginPath(); g.arc(x, y, 26, 0, 7); g.fill();
    g.fillStyle = `rgba(255,255,255,${a})`; g.beginPath(); g.arc(x, y, 3.2 + 0.5 * Math.sin(t / 180), 0, 7); g.fill();
  }
  g.setTransform(1, 0, 0, 1, 0, 0);
}

/* Draw the sky's doings over the finished picture. g is in device pixels; cw, ch are the canvas in CSS pixels. */
export function drawSky(g, cw, ch, dpr, t, L, season, dark = 0) {       // L: the look of the moment (its sky and wind)
  const ms = performance.now(), dt = Math.min(100, ms - (last || ms)), w = want({sky: L.sky || 'clear', wind: L.wind || 0}, season === 'winter');
  last = ms;
  for (const k of Object.keys(now)) now[k] += (w[k] - now[k]) * Math.min(1, dt / 1400);
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  if (now.gloom > 0.02) { g.fillStyle = `rgba(38,48,66,${0.26 * now.gloom * (1 - dark * 0.6)})`; g.fillRect(0, 0, cw, ch); }
  const area = cw * ch / 1e6, lean = 3 + 9 * now.wind;                       // how far the wind carries what falls, per step down
  if (now.rain > 0.03) {
    const n = Math.min(520, Math.round(360 * area * now.rain));
    while (drops.length < n) drops.push([Math.random() * (cw + 200) - 100, Math.random() * ch, 0.7 + Math.random() * 0.6]);
    drops.length = Math.min(drops.length, n);
    g.strokeStyle = `rgba(214,230,246,${0.3 + 0.25 * now.rain})`; g.lineWidth = 1.1; g.beginPath();
    for (const d of drops) {
      const v = (0.55 + 0.5 * now.rain) * d[2] * dt;
      d[1] += v; d[0] -= v * lean / 14;
      if (d[1] > ch) { if (splashes.length < 60) splashes.push([d[0], ch * (0.25 + Math.random() * 0.75), ms]); d[1] = -10; d[0] = Math.random() * (cw + 200) - 100; }
      g.moveTo(d[0], d[1]); g.lineTo(d[0] + lean * d[2], d[1] - 14 * d[2]);
    }
    g.stroke();
    g.strokeStyle = 'rgba(226,238,250,.5)'; g.lineWidth = 1;
    for (let i = splashes.length - 1; i >= 0; i--) {                         // where a drop lands: a small ring
      const [x, y, at] = splashes[i], f = (ms - at) / 300;
      if (f >= 1) { splashes.splice(i, 1); continue; }
      g.globalAlpha = 0.6 * (1 - f); g.beginPath(); g.ellipse(x, y, 1 + 5 * f, 0.5 + 2.5 * f, 0, 0, 7); g.stroke();
    }
    g.globalAlpha = 1;
  } else { drops.length = 0; splashes.length = 0; }
  if (now.snow > 0.03) {
    const n = Math.min(480, Math.round(330 * area * now.snow));
    while (flakes.length < n) flakes.push([Math.random() * (cw + 200) - 100, Math.random() * ch, 0.6 + Math.random() * 0.9, Math.random() * 6.28]);
    flakes.length = Math.min(flakes.length, n);
    g.fillStyle = 'rgba(255,255,255,.9)'; g.beginPath();
    for (const f of flakes) {
      const v = (0.05 + 0.1 * now.snow) * f[2] * dt;
      f[1] += v; f[0] += Math.sin(t / 700 + f[3]) * 0.3 - v * lean / 5;
      if (f[1] > ch + 4) { f[1] = -6; f[0] = Math.random() * (cw + 200) - 100; }
      if (f[0] < -110) f[0] += cw + 200;
      g.moveTo(f[0] + 1.3 * f[2], f[1]); g.arc(f[0], f[1], 1.3 * f[2], 0, 7);
    }
    g.fill();
    if (now.snow > 0.75) { g.fillStyle = `rgba(236,242,250,${0.18 * (now.snow - 0.75) * 4})`; g.fillRect(0, 0, cw, ch); }      // a snowstorm whitens everything
  } else flakes.length = 0;
  if (now.fog > 0.03) for (let i = 0; i < 4; i++) {                          // fog: soft banks drifting by
    const y = ch * (0.18 + 0.22 * i), x = ((t / (90 + 30 * i) + i * 400) % (cw + 900)) - 450;
    const fog = g.createRadialGradient(x, y, 20, x, y, 480);
    fog.addColorStop(0, `rgba(236,240,240,${0.42 * now.fog})`); fog.addColorStop(1, 'rgba(236,240,240,0)');
    g.fillStyle = fog; g.fillRect(0, 0, cw, ch);
    g.fillStyle = `rgba(232,236,236,${0.05 * now.fog})`; g.fillRect(0, 0, cw, ch);
  }
  if (now.gloom > 0.85 && now.rain > 0.7) {                                  // a thunderstorm: lightning now and then
    if (!nextFlash) nextFlash = ms + 2500 + Math.random() * 6000;
    if (ms > nextFlash) { flash = ms; nextFlash = ms + 5000 + Math.random() * 11000; if (onThunder) onThunder(); }
  } else nextFlash = 0;
  if (flash && ms - flash < 420) { const f = (ms - flash) / 420, a = f < 0.12 ? 0.55 : f < 0.25 ? 0.1 : f < 0.36 ? 0.4 : 0.4 * (1 - (f - 0.36) / 0.64); g.fillStyle = `rgba(255,255,244,${a})`; g.fillRect(0, 0, cw, ch); }
  g.setTransform(1, 0, 0, 1, 0, 0);
}
