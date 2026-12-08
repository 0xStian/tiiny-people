/* The inhabitants: little standing creatures. How one looks comes from the world (its colour, its shape, its ears,
   tail, belly and eyes); its face shows how it is; what it holds shows what it does. The same drawing serves the
   town and the portraits in the panels. Everything is drawn around the creature's feet at (0, 0), about 26 high. */
import { oval, poly, line } from './iso.js';

const FACE = {      // how a mood shows: mouth, eyes, and what else
  content: {m: 'smile'}, cheerful: {m: 'grin', blush: 1}, proud: {m: 'grin', eyes: 'happy'}, glad: {m: 'grin'},
  joyful: {m: 'open', blush: 1, eyes: 'happy'}, grateful: {m: 'smile', blush: 1}, hungry: {m: 'o'}, starving: {m: 'frown', sweat: 1},
  tired: {m: 'flat', lids: 0.45}, exhausted: {m: 'flat', lids: 0.7, sweat: 1}, lonely: {m: 'frown', brows: 1}, hurt: {m: 'frown', brows: 1},
  grieving: {m: 'frown', brows: 1, tear: 1}, angry: {m: 'flat', brows: -1}, relieved: {m: 'smile', blush: 1}, soaked: {m: 'frown', sweat: 1},
  freezing: {m: 'o', brows: 1, shiver: 1}, delighted: {m: 'open', eyes: 'happy', blush: 1},
  touched: {m: 'smile', blush: 1}, fulfilled: {m: 'grin', eyes: 'happy', blush: 1}, merry: {m: 'open', blush: 1}, comforted: {m: 'smile'},
  shaken: {m: 'o', brows: 1, sweat: 1}, afraid: {m: 'o', brows: 1, shiver: 1}, welcome: {m: 'grin', blush: 1},
};
export const MOOD_WORD = {angry: 'angry', relieved: 'relieved', soaked: 'soaked', freezing: 'freezing', delighted: 'delighted',
  content: 'content', cheerful: 'cheerful', proud: 'proud', glad: 'glad', joyful: 'full of joy', grateful: 'grateful', hungry: 'hungry',
  starving: 'starving', tired: 'tired', exhausted: 'worn out', lonely: 'lonely', hurt: 'hurt', grieving: 'grieving',
  touched: 'touched', fulfilled: 'happy through and through', merry: 'merry', comforted: 'comforted', shaken: 'shaken', afraid: 'afraid', welcome: 'glad to be here'};
export const MOOD_TONE = {starving: 'critical', exhausted: 'serious', hungry: 'warning', tired: 'warning', lonely: 'warning', hurt: 'warning', grieving: 'serious',
  angry: 'warning', soaked: 'warning', freezing: 'serious', shaken: 'serious', afraid: 'warning'};   // the rest are good

/* A creature made by an older version of the world has no looks of its own: it gets steady ones from its name. */
export function lookOf(b) {
  if (b.look) return b.look;
  let h = 0; for (const c of String(b.id) + String(b.name)) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return {ears: h % 6, tail: (h >> 3) % 4, belly: (h >> 5) % 3, eyes: (h >> 7) % 3};
}

function body(g, shape, y0) {
  g.beginPath();
  if (shape === 0) g.ellipse(0, y0, 9, 11, 0, 0, 7);
  else if (shape === 1) g.roundRect(-9, y0 - 10, 18, 21, 6);
  else if (shape === 2) { g.moveTo(0, y0 - 13); g.quadraticCurveTo(13, y0 + 4, 7, y0 + 10); g.lineTo(-7, y0 + 10); g.quadraticCurveTo(-13, y0 + 4, 0, y0 - 13); }
  else { g.moveTo(-8, y0 + 10); g.quadraticCurveTo(-12, y0 - 12, 0, y0 - 12); g.quadraticCurveTo(12, y0 - 12, 8, y0 + 10); g.closePath(); }
  g.fill();
}

function ears(g, kind, shape, y0, col, dark, t, hue) {
  const top = shape === 2 ? y0 - 9 : y0 - 9.5, sway = Math.sin(t / 500 + hue) * 0.8;
  if (kind === 1) for (const s of [-1, 1]) { oval(g, s * 6.5, top, 3.4, 3.4, col); oval(g, s * 6.5, top, 1.7, 1.7, dark); }
  else if (kind === 2) for (const s of [-1, 1]) poly(g, [s * 3, top + 1, s * 8.5, top + 2, s * 7, top - 7], col);
  else if (kind === 3) for (const s of [-1, 1]) { g.save(); g.translate(s * 4.5, top); g.rotate(s * 0.18 + sway * 0.05); oval(g, 0, -6, 2.6, 7.5, col); oval(g, 0, -6, 1.2, 5, dark); g.restore(); }
  else if (kind === 4) for (const s of [-1, 1]) { line(g, [s * 3.5, top, s * 5.5 + sway, top - 8], dark, 1.3); oval(g, s * 5.5 + sway, top - 8.5, 1.8, 1.8, col); }
  else if (kind === 5) { line(g, [0, top - 1, sway, top - 7], '#4f8a45', 1.4); g.save(); g.translate(sway, top - 7); g.rotate(0.5); oval(g, 3, 0, 4, 2.2, '#62ad4c'); g.restore(); }
}

function face(g, b, y0, dir, o, look) {
  const f = FACE[b.mood] || FACE.content, t = o.t || 0, kid = b.stage === 'child';
  const blink = (t + b.hue * 37) % 4200 < 130, ey = y0 - 3, er = look.eyes === 1 ? [2.3, 3.4] : kid ? [3, 3.3] : [2.6, 3];
  for (const dx of [-3.2, 3.2]) {
    const ex = dx + 1.8 * dir;
    if (o.asleep || blink || f.eyes === 'happy') {
      g.strokeStyle = '#2a2420'; g.lineWidth = 1.1; g.lineCap = 'round'; g.beginPath();
      if (f.eyes === 'happy' && !o.asleep && !blink) g.arc(ex, ey + 1, 2.2, Math.PI * 1.15, Math.PI * 1.85); else { g.moveTo(ex - 2, ey); g.lineTo(ex + 2, ey); }
      g.stroke();
      continue;
    }
    oval(g, ex, ey, er[0], er[1], '#fff'); oval(g, ex + 0.8 * dir, ey + 0.4, 1.25, 1.55, '#1d1a17');
    const lid = Math.max(f.lids || 0, look.eyes === 2 ? 0.34 : 0);
    if (lid) { g.fillStyle = o.col; g.fillRect(ex - er[0] - 0.4, ey - er[1] - 0.4, er[0] * 2 + 0.8, er[1] * 2 * lid + 0.4); }
    if (f.brows) line(g, f.brows < 0 ? [ex - 2.2 * Math.sign(dx), ey - 3.2, ex + 2.2 * Math.sign(dx), ey - 4.9] : [ex - 2.2 * Math.sign(dx), ey - 4.6, ex + 2.2 * Math.sign(dx), ey - 3.4], '#2a2420', f.brows < 0 ? 1.3 : 1);
  }
  const mx = 1.8 * dir, my = y0 + 1.6;
  g.strokeStyle = '#2a2420'; g.fillStyle = '#5a2a2a'; g.lineWidth = 1; g.lineCap = 'round'; g.beginPath();
  let m = o.asleep ? 'flat' : f.m;
  if (o.speaking && !o.asleep) m = Math.sin(t / 110) > 0 ? 'open' : 'o';
  if (m === 'smile') { g.arc(mx, my - 0.6, 2, 0.2 * Math.PI, 0.8 * Math.PI); g.stroke(); }
  else if (m === 'grin') { g.arc(mx, my - 1, 2.6, 0.1 * Math.PI, 0.9 * Math.PI); g.closePath(); g.fill(); }
  else if (m === 'open') { g.ellipse(mx, my + 0.3, 2, 1.8, 0, 0, 7); g.fill(); }
  else if (m === 'o') { g.ellipse(mx, my + 0.2, 1.1, 1.2, 0, 0, 7); g.fill(); }
  else if (m === 'frown') { g.arc(mx, my + 2, 2, 1.2 * Math.PI, 1.8 * Math.PI); g.stroke(); }
  else { g.moveTo(mx - 1.6, my); g.lineTo(mx + 1.6, my); g.stroke(); }
  if (f.blush && !o.asleep) for (const s of [-1, 1]) oval(g, s * 5.6 + 1.2 * dir, y0 + 0.4, 1.7, 1.1, 'rgba(240,110,120,.5)');
  if (f.tear && !o.asleep) { const drop = (t / 900) % 1; oval(g, -3.2 + 1.8 * dir - 1.6, ey + 3 + drop * 5, 0.9, 1.4, `rgba(120,180,240,${0.9 - drop * 0.6})`); }
  if (f.sweat && !o.asleep) { const [x, y] = [7.5 * -dir, y0 - 9]; poly(g, [x, y - 2.4, x + 1.5, y + 0.6, x, y + 1.6, x - 1.5, y + 0.6], 'rgba(130,190,240,.9)'); }
}

/* What it holds while it works. `swing` goes from -1 to 1. `tier`: what the tool is made of: 'stone' (grey, a little
   rough), 'iron' (bright, with a shine), or nothing: then it works with what it found, a bare stick. */
const HEADS = {stone: ['#8f8c85', '#74716b'], iron: ['#cfd8e0', '#8e9aa6']};
function tool(g, kind, y0, dir, swing, tier) {
  g.save(); g.translate(9.5 * dir, y0 + 5); g.scale(dir, 1);
  const head = HEADS[tier];
  if (kind === 'basket') { g.fillStyle = '#a07a3c'; g.fillRect(-1, 0, 7, 4.5); line(g, [-1, 0, 2.5, -3.5, 6, 0], '#7a5a2a', 1); oval(g, 1.5, 0, 1.3, 1.3, '#c22f4b'); oval(g, 4, -0.3, 1.3, 1.3, '#c22f4b'); g.restore(); return; }
  if (kind === 'rod') { g.rotate(0.9); line(g, [0, 0, 0, -17], '#7a5a3a', 1.3); if (head) { oval(g, 0, -3, 1.6, 1.6, head[0]); line(g, [0, -17, 0, -14.5], head[0], 1.6); } g.rotate(-0.9); const [tx, ty] = [13.3, -10.6]; line(g, [tx, ty, tx + 1, ty + 13 + swing], 'rgba(255,255,255,.85)', 0.7); oval(g, tx + 1, ty + 13 + swing, 1, 1, '#d0455e'); g.restore(); return; }
  if (kind === 'lute') {                // (something happens every day) a bard's lute, strummed
    g.rotate(-0.55); oval(g, 1, 2, 4.4, 5.2, '#b07a3c'); oval(g, 1, 2, 1.3, 1.3, '#4a2f18'); line(g, [1, -2.5, 1, -14], '#7a5a3a', 1.6); g.fillStyle = '#5a3c20'; g.fillRect(-0.4, -16, 2.8, 2.5);
    line(g, [0.3, -14, 0.3 + swing * 0.3, 5], 'rgba(255,240,200,.75)', 0.4); line(g, [1.7, -14, 1.7 + swing * 0.3, 5], 'rgba(255,240,200,.75)', 0.4); g.restore(); return; }
  if (kind === 'lantern') {             // a lantern held out in the dark
    line(g, [0, 4, 0, -2], '#6b4a2b', 1.2); g.fillStyle = '#4a3a2a'; g.fillRect(-2.4, -8, 4.8, 6); oval(g, 0, -5, 1.7, 2.1, '#ffd77a'); line(g, [-2.4, -8, 0, -10, 2.4, -8], '#4a3a2a', 0.8);
    const r = g.createRadialGradient(0, -5, 0, 0, -5, 14); r.addColorStop(0, 'rgba(255,215,120,.45)'); r.addColorStop(1, 'rgba(255,215,120,0)'); g.fillStyle = r; g.beginPath(); g.arc(0, -5, 14, 0, 7); g.fill();
    g.restore(); return; }
  if (kind === 'torch') {               // a burning brand, for the blighted bushes
    line(g, [0, 3, 0, -9], '#6b4a2b', 1.8); const f = swing * 0.8;
    poly(g, [-2.4, -9, 0 + f, -15.5, 2.4, -9], '#ff9a3a'); poly(g, [-1.2, -9, 0.4 + f, -13, 1.2, -9], '#ffe27a'); g.restore(); return; }
  if (kind === 'stake') { line(g, [7, 7, 7, 0], '#7a5a3a', 2); g.rotate(0.2 + (swing + 1) * 0.45); line(g, [0, 0, 0, -9], '#6b4a2b', 1.6); g.fillStyle = '#8a857c'; g.fillRect(-2.5, -11.5, 5.5, 3.5); g.restore(); return; }
  g.rotate(0.1 + (swing + 1) * 0.5);       // away from the body and back: never across the face
  line(g, [0, 1, 0, -10], '#6b4a2b', 1.6);
  if (!head) { line(g, [0, -10, 1.6, -12.4], '#6b4a2b', 1.6); line(g, [0, -8, -2, -10], '#6b4a2b', 1.2); g.restore(); return; }      // no tool of its own: a stick with a fork in it
  if (kind === 'axe') { poly(g, [0, -10.5, 5.5, -11.5, 6, -6.5, 0, -7.2], head[0]); line(g, [5.6, -11.3, 6, -6.7], head[1], 1); }
  else if (kind === 'pick') { g.strokeStyle = head[0]; g.lineWidth = 2.2; g.lineCap = 'round'; g.beginPath(); g.moveTo(-5.5, -7.5); g.quadraticCurveTo(0, -12.5, 5.5, -7.5); g.stroke(); }
  else if (kind === 'hammer') { g.fillStyle = head[0]; g.fillRect(-3.5, -12.5, 7, 4); g.fillStyle = head[1]; g.fillRect(-3.5, -9.6, 7, 1.1); }
  else if (kind === 'hoe') { g.fillStyle = head[0]; g.fillRect(0, -10.5, 5, 2.2); }
  if (tier === 'iron') oval(g, kind === 'pick' ? -2.5 : 2.4, kind === 'pick' ? -10.3 : -10.4, 1, 0.7, 'rgba(255,255,255,.9)');      // it shines
  g.restore();
}

/* What it carries on its back, by what it is: logs, a stone, a basket of berries, a sheaf of reeds, a lump of clay, a
   piece of ore, a bundle of wool, a roll of cloth, bricks, a bar of iron. Drawn behind the body. */
function load(g, what, y0, dir) {
  const x = -7.5 * dir;
  if (what === 'wood') { for (const dy of [0, -3.2]) { g.fillStyle = '#8a5d36'; g.fillRect(x - 4, y0 + 2 + dy, 8, 2.8); oval(g, x + 4 * dir, y0 + 3.4 + dy, 1.2, 1.4, '#d9b98a'); } }
  else if (what === 'stone') { poly(g, [x - 4, y0 + 5, x - 3, y0, x + 2, y0 - 1, x + 4, y0 + 3, x + 2, y0 + 6], '#96938b'); }
  else if (what === 'food') { oval(g, x, y0 + 3, 4, 3.6, '#a07a3c'); oval(g, x - 1.5, y0 + 0.6, 1.4, 1.4, '#c22f4b'); oval(g, x + 1.5, y0 + 0.4, 1.4, 1.4, '#c22f4b'); }
  else if (what === 'reeds') { for (const dx of [-2.2, 0, 2.2]) line(g, [x + dx, y0 + 6, x + dx - 1.2 * dir, y0 - 7], '#b9a25c', 1.5); line(g, [x - 3.2, y0 + 1.5, x + 3.2, y0 + 1.5], '#7a6a3a', 1.4); }
  else if (what === 'clay') { oval(g, x, y0 + 3, 4.4, 3.4, '#a8623f'); oval(g, x - 1.2, y0 + 1.8, 2, 1.3, '#c07a54'); }
  else if (what === 'ore') { poly(g, [x - 4, y0 + 5, x - 3, y0, x + 2, y0 - 1, x + 4, y0 + 3, x + 2, y0 + 6], '#5f5a58'); line(g, [x - 2, y0 + 2, x + 1, y0 + 3.5], '#c97a3a', 1.3); }
  else if (what === 'wool') { for (const [dx, dy, r] of [[-2, 3, 3], [2, 3.4, 2.8], [0, 0.6, 3]]) oval(g, x + dx, y0 + dy, r, r * 0.85, '#f1ede3'); }
  else if (what === 'cloth') { g.fillStyle = '#d9534f'; g.beginPath(); g.roundRect(x - 4.5, y0 + 0.5, 9, 5, 2.4); g.fill(); line(g, [x - 4.5, y0 + 3, x + 4.5, y0 + 3], '#f6ead0', 0.9); }
  else if (what === 'bricks') { for (const [dx, dy] of [[-2.4, 3], [2.4, 3], [0, 0]]) { g.fillStyle = '#b8694b'; g.fillRect(x + dx - 2.3, y0 + dy, 4.6, 2.7); } }
  else if (what === 'water') { g.fillStyle = '#8a6a45'; g.beginPath(); g.moveTo(x - 4, y0 - 1); g.lineTo(x + 4, y0 - 1); g.lineTo(x + 3, y0 + 6); g.lineTo(x - 3, y0 + 6); g.closePath(); g.fill(); oval(g, x, y0 - 1, 4, 1.4, '#5fa8d8'); line(g, [x - 4, y0 - 1, x, y0 - 5, x + 4, y0 - 1], '#5a4a3a', 0.8); }
  else if (what === 'herbs') { for (const dx of [-2, 0, 2]) line(g, [x + dx, y0 + 6, x + dx * 1.6, y0 - 2], '#4f9a4a', 1.4); oval(g, x - 3, y0 - 2, 1.4, 1.3, '#b58ad8'); oval(g, x + 3, y0 - 1.6, 1.4, 1.3, '#f4f0ff'); }
  else if (what === 'remedy') { g.fillStyle = '#7a4f2a'; g.beginPath(); g.roundRect(x - 2.5, y0 + 1, 5, 5.5, 1.6); g.fill(); g.fillStyle = '#c9b48a'; g.fillRect(x - 1.2, y0 - 0.6, 2.4, 1.8); }
  else if (what === 'iron') { g.fillStyle = '#8e9aa6'; g.fillRect(x - 4.5, y0 + 2.5, 9, 2.6); g.fillStyle = '#cfd8e0'; g.fillRect(x - 4.5, y0 + 2.5, 9, 0.9); }
}

/* What it wears: {cloak: hue, hat: hue, scarf: hue} (a frame's way), or [{kind, hue}] (a card's). */
function wearing(b) {
  const w = b.wear;
  return !w ? {} : Array.isArray(w) ? Object.fromEntries(w.map(x => [x.kind, x.hue])) : w;
}
const cloth = (hue, light = 46, sat = 62) => `hsl(${hue} ${sat}% ${light}%)`;
/* A cloak hangs from the shoulders behind the body and shows on both sides of it and below; its clasp is drawn later, on the body. */
function cloakBehind(g, shape, y0, hue, sway) {
  const top = shape === 2 ? y0 - 5 : y0 - 6.5, wide = shape === 1 ? 12.5 : 12;
  g.fillStyle = cloth(hue, 40);
  g.beginPath(); g.moveTo(-6, top); g.quadraticCurveTo(-wide - 2, y0 + 2, -wide + sway, y0 + 11.5); g.lineTo(wide + sway, y0 + 11.5); g.quadraticCurveTo(wide + 2, y0 + 2, 6, top); g.closePath(); g.fill();
  g.fillStyle = cloth(hue, 32); g.beginPath(); g.moveTo(-wide + sway, y0 + 11.5); g.lineTo(wide + sway, y0 + 11.5); g.lineTo(wide - 1.5 + sway, y0 + 9.5); g.lineTo(-wide + 1.5 + sway, y0 + 9.5); g.closePath(); g.fill();      // its hem
}
function cloakFront(g, shape, y0, hue, dir) {
  const y = shape === 2 ? y0 + 0.5 : y0 + 3.2, w = shape === 2 ? 7.5 : 9.2;
  g.strokeStyle = cloth(hue, 40); g.lineWidth = 2.6; g.lineCap = 'round';
  g.beginPath(); g.moveTo(-w, y - 1.5); g.quadraticCurveTo(0, y + 2.6, w, y - 1.5); g.stroke();                 // the collar, round the neck
  oval(g, 1.2 * dir, y + 1.6, 1.5, 1.5, '#f1d37a');                                                              // and its clasp
}
function scarf(g, shape, y0, hue, dir, sway) {
  const y = shape === 2 ? y0 + 1.5 : y0 + 4.4, w = shape === 2 ? 7.2 : 8.8;
  g.strokeStyle = cloth(hue, 50, 70); g.lineWidth = 3; g.lineCap = 'round';
  g.beginPath(); g.moveTo(-w, y - 1.2); g.quadraticCurveTo(0, y + 2.2, w, y - 1.2); g.stroke();
  g.lineWidth = 2.6; g.beginPath(); g.moveTo(-4.5 * dir, y + 1); g.lineTo(-5.5 * dir + sway, y + 7.5); g.stroke();                       // one end hangs down
  line(g, [-6.6 * dir + sway, y + 7.6, -4.4 * dir + sway, y + 7.6], cloth(hue, 36, 70), 1.1);                                         // with a fringe
}
function hat(g, shape, y0, hue, dir) {
  const top = shape === 2 ? y0 - 9.5 : shape === 3 ? y0 - 11 : shape === 1 ? y0 - 9.6 : y0 - 10, wide = shape === 2 ? 7.5 : 10.5;
  oval(g, 0.8 * dir, top + 0.4, wide, 2.7, cloth(hue, 44, 55));                                                    // the brim
  g.fillStyle = cloth(hue, 52, 55); g.beginPath(); g.ellipse(0.5 * dir, top - 2.2, wide * 0.56, 4.3, 0, Math.PI, 0); g.closePath(); g.fill();      // the crown
  line(g, [-wide * 0.55 + 0.5 * dir, top - 1.6, wide * 0.55 + 0.5 * dir, top - 1.6], cloth((hue + 180) % 360, 38, 50), 1.3);                  // a band round it
}

/* What someone from elsewhere has on the back: a trader its packs (a bedroll on top, a pot at the side), a stranger
   a bundle on a stick over the shoulder. Drawn behind the body. */
function packs(g, kind, y0, dir, sway, moving = true) {
  const x = -10.5 * dir;                // (far enough back to show behind every shape of body)
  if (kind === 'bard' && !moving) return;                       // (something happens every day: a bard plays its lute, rather)
  if (kind === 'bard') {                // a bard's lute on its back, as it walks
    g.save(); g.translate(x, y0 - 2); g.rotate(0.5 * dir); oval(g, 0, 3, 4.2, 5, '#b07a3c'); oval(g, 0, 3, 1.2, 1.2, '#4a2f18'); line(g, [0, -1.5, 0, -12], '#7a5a3a', 1.6); g.restore(); return; }
  if (kind === 'trader' || kind === 'peddler') {
    g.fillStyle = '#7d5a34'; g.beginPath(); g.roundRect(x - 5.5, y0 - 5.5, 11, 15, 3); g.fill();
    g.fillStyle = '#946c40'; g.beginPath(); g.roundRect(x - 4.5, y0 - 0.5, 9, 6.5, 2); g.fill();                 // a pocket
    line(g, [x - 5.5, y0 + 1.8, x + 5.5, y0 + 1.8], '#5f4326', 1);
    g.fillStyle = '#b8503e'; g.beginPath(); g.roundRect(x - 6.5, y0 - 9.2, 13, 4.6, 2.3); g.fill();              // the bedroll
    line(g, [x - 3, y0 - 9.2, x - 3, y0 - 4.6], '#f1d37a', 1); line(g, [x + 3, y0 - 9.2, x + 3, y0 - 4.6], '#f1d37a', 1);
    line(g, [x - 5 * dir, y0 + 3, x - 6.5 * dir + sway, y0 + 8], '#5f4326', 0.9); oval(g, x - 6.5 * dir + sway, y0 + 9.4, 2.1, 1.8, '#8e9aa6');      // a pot dangles from it
  } else {
    line(g, [5 * dir, y0 + 4, -13.5 * dir, y0 - 10], '#7a5a3a', 1.5);                                            // the stick
    oval(g, -14 * dir, y0 - 6.4 + sway * 0.5, 4.6, 4.2, '#b9a27a'); oval(g, -15 * dir, y0 - 7.4 + sway * 0.5, 2, 1.7, '#cdb88f'); oval(g, -13.5 * dir, y0 - 10.4, 1.3, 1.2, '#9a8562');
  }
}

/* o: {t, dir (1 right, -1 left), moving, stride (where its feet are in their step, when it walks), asleep, sit, speaking, tool,
   tier (what that tool is made of), carry (what is on its back: 'wood', 'stone', 'food', 'reeds', …), selected, bust (no feet, no shadow)}.
   What it wears comes with the creature itself (b.wear). */
export function drawCreature(g, b, o = {}) {
  const look = lookOf(b), t = o.t || 0, dir = o.dir || 1, old = b.stage === 'elder';
  const sat = (old ? 24 : 66) * (o.ill ? 0.45 : 1), light = (b.low != null && b.low < 20 ? 43 : 56) + (o.ill ? 7 : 0);       // (a fever: pale)
  const col = `hsl(${b.hue} ${sat}% ${light}%)`, dark = `hsl(${b.hue} ${sat}% ${light - 20}%)`, pale = `hsl(${b.hue} ${sat}% ${light + 17}%)`;
  const wear = wearing(b);
  if (o.asleep && !o.bust) {
    oval(g, 0, 1, 12, 4, 'rgba(0,0,0,.2)');
    const breathe = Math.sin(t / 900 + b.hue) * 0.5;
    oval(g, 0, -4.5, 12, 7 + breathe, col); oval(g, 5 * dir, -5.5, 5.2, 4.2, pale);
    if (wear.cloak != null) { g.fillStyle = cloth(wear.cloak, 40); g.beginPath(); g.ellipse(-2.5 * dir, -5, 9.5, 6.4 + breathe, 0, Math.PI, 0); g.closePath(); g.fill(); }      // it sleeps under its cloak
    line(g, [5 * dir - 3.4, -6, 5 * dir - 1, -6], '#2a2420', 1); line(g, [5 * dir + 1, -6, 5 * dir + 3.4, -6], '#2a2420', 1);
    if (o.ill) { g.fillStyle = '#d9cbe6'; g.beginPath(); g.ellipse(-2 * dir, -4.2, 9.8, 5.6 + breathe, 0, Math.PI, 0); g.closePath(); g.fill(); g.fillStyle = '#f4f2ee'; g.fillRect(5 * dir - 3, -10.2, 6, 1.8); }      // under a blanket, a cloth on its brow
    return;
  }
  const step = o.moving ? Math.sin(o.stride != null ? o.stride : t / 90 + b.hue) : 0, swing = o.tool ? Math.sin(t / 150 + b.hue) : 0;
  const bob = o.sit ? Math.sin(t / 800 + b.hue) * 0.3 : o.moving ? Math.abs(step) * 2 : Math.sin(t / 600 + b.hue) * 0.6 + (o.speaking ? Math.abs(Math.sin(t / 130)) : 0) + (o.tool ? Math.max(0, swing) * 0.8 : 0);
  const y0 = (o.sit ? -8.6 : -12) - bob;        // sitting (by the fire, of an evening): lower, its feet stretched out before it
  if (!o.bust) {
    oval(g, 0, 1, 10, 4, 'rgba(0,0,0,.22)');
    if (o.selected) { g.strokeStyle = '#fff'; g.lineWidth = 2; g.beginPath(); g.ellipse(0, 1, 13.5, 6, 0, 0, 7); g.stroke(); }
  }
  const shiver = (FACE[b.mood] || {}).shiver && !o.moving;        // freezing: it trembles where it stands
  if (shiver) { g.save(); g.translate(Math.sin(t / 26 + b.hue) * 0.7, 0); }
  if (look.tail === 1) oval(g, -8.5 * dir, y0 + 6, 3, 3, dark);
  else if (look.tail === 2) { g.strokeStyle = dark; g.lineWidth = 2.2; g.lineCap = 'round'; g.beginPath(); g.arc(-10 * dir, y0 + 4, 3.4, 0.2, Math.PI * 1.5); g.stroke(); }
  else if (look.tail === 3) { g.save(); g.translate(-9 * dir, y0 + 6); g.rotate(-0.6 * dir); oval(g, -3 * dir, 0, 4.4, 2.3, '#62ad4c'); g.restore(); }
  if (!o.bust && !o.sit) for (const s of [-1, 1]) oval(g, s * 4, -1 - Math.max(0, s * -step) * 2.5, 3, 2, dark);
  if (o.carry) load(g, o.carry, y0, dir);
  const flap = o.moving ? Math.sin((o.stride != null ? o.stride : t / 90) * 0.5) * 1.2 : Math.sin(t / 800 + b.hue) * 0.4;
  if (wear.cloak != null) cloakBehind(g, b.shape, y0, wear.cloak, flap);
  if (o.pack && !o.bust) packs(g, o.pack, y0, dir, flap, !!o.moving);
  ears(g, look.ears, b.shape, y0, col, dark, t, b.hue);
  g.fillStyle = col; body(g, b.shape, y0);
  if (look.belly === 0) oval(g, 1.5 * dir, y0 + 5, 5.5, 4.6, pale);
  else if (look.belly === 2) for (const [dx, dy] of [[-3.2, 5.6], [0, 7.2], [3.2, 5.6]]) oval(g, dx + 1.5 * dir, y0 + dy, 1.3, 1.2, pale);
  if (old) { oval(g, -1.5, y0 - 10.4, 3, 1.8, '#eceae4'); oval(g, 1.8, y0 - 10.8, 2.4, 1.6, '#f6f4ee'); }
  if (o.sit && !o.bust) for (const s of [-1, 1]) { const fx = s * 3.9 + 2.2 * dir, fy = 1.6 + Math.sin(t / 700 + b.hue + s) * 0.25; oval(g, fx, fy, 3.3, 2.3, dark); oval(g, fx + 0.3 * dir, fy - 0.5, 1.9, 1.1, col); }     // its soles towards whoever looks
  face(g, b, y0, dir, {...o, col}, look);
  if (wear.cloak != null) cloakFront(g, b.shape, y0, wear.cloak, dir);
  if (wear.scarf != null) scarf(g, b.shape, y0, wear.scarf, dir, flap);
  if (wear.hat != null) hat(g, b.shape, y0, wear.hat, dir);
  if (o.wreath) for (let i = 0; i < 7; i++) { const a = Math.PI * (0.05 + i * 0.15); oval(g, Math.cos(a) * 6.4 * (i % 2 ? 1 : 0.96), y0 - 9.2 - Math.sin(a) * 2.2, 1.7, 1.5, ['#f6c4d4', '#ffffff', '#f2c94c'][i % 3]); }      // a wreath of flowers, at its wedding
  if (o.tool) tool(g, o.tool, y0, dir, swing, o.tier);
  if (shiver) g.restore();
}

/* A small sign above a head. */
export function emote(g, kind, x, y, t) {
  const s = Math.sin(t / 160);
  if (kind === 'zzz') { g.fillStyle = '#55649a'; g.textAlign = 'center'; g.font = 'bold 9px system-ui'; g.fillText('z', x - 2, y + 3); g.font = 'bold 6px system-ui'; g.fillText('z', x + 4, y - 2 + s); return; }
  if (kind === 'dots') {
    g.fillStyle = 'rgba(255,255,255,.95)'; g.strokeStyle = 'rgba(40,30,20,.35)'; g.lineWidth = 1; g.beginPath(); g.roundRect(x - 10, y - 6, 20, 12, 6); g.fill(); g.stroke();
    for (const i of [-1, 0, 1]) oval(g, x + i * 5, y + Math.sin(t / 150 + i * 1.2) * 1.6, 1.6, 1.6, '#5a5046');
    return;
  }
  if (kind === 'thought' || kind === 'pondering') {      // a small cloud with two bubbles leading down to the head: a thought (its dots move while it is still being written)
    const cy = y - 5;
    g.fillStyle = 'rgba(244,241,252,.97)'; g.strokeStyle = 'rgba(70,62,100,.55)'; g.lineWidth = 1;
    for (const [dx, dy, r] of [[2.5, 5.5, 2.1], [0.5, 9.5, 1.3]]) { g.beginPath(); g.arc(x + dx, cy + dy + 2, r, 0, 7); g.fill(); g.stroke(); }
    g.beginPath(); g.roundRect(x - 10.5, cy - 6.5, 21, 12.5, 6.2); g.fill(); g.stroke();
    for (const i of [-1, 0, 1]) oval(g, x + i * 5, cy - 0.2 + (kind === 'pondering' ? Math.sin(t / 170 + i * 1.3) * 1.5 : 0), 1.5, 1.5, '#6a618f');
    return;
  }
  const up = Math.sin(t / 300) * 1.2;
  if (kind === 'heart') { const hy = y - 2 + up; oval(g, x - 2.6, hy, 3, 3, '#e0506e'); oval(g, x + 2.6, hy, 3, 3, '#e0506e'); poly(g, [x - 5.3, hy + 1.2, x, hy + 7, x + 5.3, hy + 1.2], '#e0506e'); }
  else if (kind === 'bulb') { oval(g, x, y - 2 + up, 4.2, 4.6, '#ffd24a'); g.fillStyle = '#9a8f7a'; g.fillRect(x - 2, y + 2.4 + up, 4, 2.6); for (const a of [-2.3, -1.57, -0.84]) line(g, [x + Math.cos(a) * 6.5, y - 2 + up + Math.sin(a) * 6.5, x + Math.cos(a) * 8.8, y - 2 + up + Math.sin(a) * 8.8], '#ffd24a', 1.2); }
  else if (kind === 'note') { const ny = y + up; oval(g, x - 1.5, ny + 3, 2.4, 1.8, '#3a332c'); line(g, [x + 0.6, ny + 3, x + 0.6, ny - 5, x + 4.5, ny - 3.5], '#3a332c', 1.3); }
  else if (kind === 'bang') { g.fillStyle = '#e08a2a'; g.font = 'bold 13px system-ui'; g.textAlign = 'center'; g.fillText('!', x, y + 4 + up); }
  else if (kind === 'cloud') { for (const [dx, r] of [[-4, 3], [0, 4], [4, 3]]) oval(g, x + dx, y + up, r, r * 0.8, '#6f6a66'); }
  else if (kind === 'aye') {         // a vote for it: a green leaf on a white disc
    const ly = y - 1 + up;
    oval(g, x, ly, 7.2, 7.2, 'rgba(255,253,246,.96)'); g.strokeStyle = '#3f8f3a'; g.lineWidth = 1.2; g.beginPath(); g.arc(x, ly, 7.2, 0, 7); g.stroke();
    g.fillStyle = '#4aa544'; g.beginPath(); g.moveTo(x - 4, ly + 3.4); g.quadraticCurveTo(x - 4.4, ly - 3.8, x + 4, ly - 3.8); g.quadraticCurveTo(x + 4.2, ly + 3.4, x - 4, ly + 3.4); g.fill();
    line(g, [x - 3.6, ly + 3.2, x + 2.6, ly - 2.6], '#e8f6e2', 1);
  } else if (kind === 'ill') {       // a fever: a drop of sweat, and a little wavy heat over it
    const wy = y + up;
    poly(g, [x - 2, wy - 1, x, wy - 6, x + 2, wy - 1], '#7fb8e0'); oval(g, x, wy, 2.6, 2.6, '#7fb8e0'); oval(g, x - 0.8, wy - 0.6, 0.8, 0.8, 'rgba(255,255,255,.8)');
    for (const dx of [-5, 5]) { g.strokeStyle = 'rgba(214,96,70,.85)'; g.lineWidth = 1; g.beginPath(); g.moveTo(x + dx, wy + 2); g.quadraticCurveTo(x + dx + 1.6, wy - 1, x + dx, wy - 3); g.quadraticCurveTo(x + dx - 1.6, wy - 5, x + dx, wy - 7); g.stroke(); }
  } else if (kind === 'wish') {      // it asks whoever watches for something: a small star that brightens and dims
    const wy = y - 2 + up, r = 5 + Math.sin(t / 210) * 0.9, q = r * 0.3;
    oval(g, x, wy, r * 1.5, r * 1.5, 'rgba(255,226,140,.22)');
    poly(g, [x, wy - r, x + q, wy - q, x + r, wy, x + q, wy + q, x, wy + r, x - q, wy + q, x - r, wy, x - q, wy - q], '#ffe08a', 'rgba(120,90,20,.6)', 0.8);
  } else if (kind === 'nay') {       // a vote against it: a red cross on a white disc
    const ly = y - 1 + up;
    oval(g, x, ly, 7.2, 7.2, 'rgba(255,253,246,.96)'); g.strokeStyle = '#b8402c'; g.lineWidth = 1.2; g.beginPath(); g.arc(x, ly, 7.2, 0, 7); g.stroke();
    line(g, [x - 3.2, ly - 3.2, x + 3.2, ly + 3.2], '#c9452f', 2.2); line(g, [x + 3.2, ly - 3.2, x - 3.2, ly + 3.2], '#c9452f', 2.2);
  }
}

/* A portrait: the creature's upper half, facing us, on a canvas of any size. */
export function portrait(canvas, b, t = 0, o = {}) {
  const dpr = window.devicePixelRatio || 1, size = o.size || canvas.clientWidth || parseInt(canvas.style.width) || canvas.width;
  if (canvas.width !== Math.round(size * dpr)) canvas.width = canvas.height = Math.round(size * dpr);
  const g = canvas.getContext('2d'), k = size * dpr / 31;
  g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, canvas.width, canvas.height);
  g.setTransform(k, 0, 0, k, canvas.width / 2, canvas.height * 0.98);
  drawCreature(g, b, {t, dir: 0.35, bust: true, ...o});
}
