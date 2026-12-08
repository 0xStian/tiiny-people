/* A still picture of a world that isn't running: the land, what grows on it, and its founders where they start.
   Used behind the welcome page and in the world maker. It draws with the very pieces the game draws with. */
import { TW, TH, iso, uniso } from './iso.js';
import { drawTile, drawNode, drawStake } from './models.js';
import { lookOf } from './weather.js';
import { drawCreature } from './creature.js';

/* look: what /api/preview answers. cam: {x, y, z} in tiles and zoom. `still`: no creatures (a backdrop). */
export function drawPreview(cv, look, cam, t = 0, still = false) {
  const dpr = window.devicePixelRatio || 1, cw = cv.clientWidth, ch = cv.clientHeight;
  if (!cw || !ch) return;
  if (cv.width !== Math.round(cw * dpr) || cv.height !== Math.round(ch * dpr)) { cv.width = Math.round(cw * dpr); cv.height = Math.round(ch * dpr); }
  const g = cv.getContext('2d'), W = look.world, z = cam.z, [cx, cy] = iso(cam.x, cam.y);
  g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = '#1d2c36'; g.fillRect(0, 0, cv.width, cv.height);
  g.setTransform(dpr * z, 0, 0, dpr * z, cv.width / 2 - cx * z * dpr, cv.height / 2 - cy * z * dpr);
  const hw = cw / 2 / z, hh = ch / 2 / z + 70;
  const cs = [uniso(cx - hw, cy - hh), uniso(cx + hw, cy - hh), uniso(cx - hw, cy + hh), uniso(cx + hw, cy + hh)];
  const x0 = Math.max(0, Math.floor(Math.min(...cs.map(c => c[0]))) - 1), x1 = Math.min(W.size[0] - 1, Math.ceil(Math.max(...cs.map(c => c[0]))) + 1);
  const y0 = Math.max(0, Math.floor(Math.min(...cs.map(c => c[1]))) - 1), y1 = Math.min(W.size[1] - 1, Math.ceil(Math.max(...cs.map(c => c[1]))) + 1);
  const seen = (x, y) => { const [sx, sy] = iso(x, y); return Math.abs(sx - cx) < hw + TW && Math.abs(sy - cy) < hh + TH; };
  if (!look.nodeAt) look.nodeAt = new Map(look.frame.nodes.map(n => [n[0] + ',' + n[1], n]));
  const things = [], L = lookOf(look.frame, W);
  for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
    if (!seen(x, y)) continue;
    drawTile(g, x, y, W.rows[y][x], t, L);
    const n = look.nodeAt.get(x + ',' + y);
    if (n) things.push([x + y, () => drawNode(g, x, y, n[2], n[3], L, t)]);
  }
  for (const s of (look.frame.arriving && look.frame.arriving.sites) || []) things.push([s.x + s.y + 0.6, () => drawStake(g, s.x, s.y, s.n, still ? '' : s.why, t, z)]);      // a world of 8.0: where its founders may settle
  if (!still) {
    const spot = {};
    for (const b of look.frame.bots) {       // several on one tile stand side by side
      const k = b.x + ',' + b.y, i = spot[k] = (spot[k] || 0) + 1, off = i === 1 ? [0, 0] : [0.35 * Math.cos(i * 2.1), 0.35 * Math.sin(i * 2.1)];
      things.push([b.x + b.y + off[0] + off[1] + 0.3, () => { const [sx, sy] = iso(b.x + off[0], b.y + off[1]); g.save(); g.translate(sx, sy); g.scale(1.3, 1.3); drawCreature(g, b, {t, dir: i % 2 ? 1 : -1}); g.restore(); }]);
    }
  }
  things.sort((a, b) => a[0] - b[0]).forEach(th => th[1]());
  g.setTransform(1, 0, 0, 1, 0, 0);
}

/* Drag to look around, wheel or pinch to zoom. `again` is called when the picture has to be drawn anew. */
export function looking(cv, cam, again) {
  const down = new Map(); let pinch = 0;
  cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); down.set(e.pointerId, [e.clientX, e.clientY]); pinch = 0; });
  cv.addEventListener('pointermove', e => {
    if (!down.has(e.pointerId)) return;
    const [px, py] = down.get(e.pointerId); down.set(e.pointerId, [e.clientX, e.clientY]);
    if (down.size === 2) { const [a, b] = [...down.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) cam.z = Math.max(0.25, Math.min(3, cam.z * d / pinch)); pinch = d; return again(); }
    const dx = (e.clientX - px) / cam.z, dy = (e.clientY - py) / cam.z;
    cam.x -= (dx / (TW / 2) + dy / (TH / 2)) / 2; cam.y -= (dy / (TH / 2) - dx / (TW / 2)) / 2; again();
  });
  for (const ev of ['pointerup', 'pointercancel']) cv.addEventListener(ev, e => down.delete(e.pointerId));
  cv.addEventListener('wheel', e => { e.preventDefault(); cam.z = Math.max(0.25, Math.min(3, cam.z * (e.deltaY < 0 ? 1.12 : 1 / 1.12))); again(); }, {passive: false});
}

/* A world as a stamp: its land seen from the same angle, a few pixels a tile, with a dot for every building. */
const LAND = {'.': '#8ebe6c', ',': '#c4a870', 'f': '#5f9a55', '^': '#a8a49c', '~': '#5c9ed4'};
export function stamp(cv, thumb) {
  const [w, h] = thumb.size, dpr = window.devicePixelRatio || 1, k = 152 / (w + h), W = Math.round((w + h) * k), H = Math.round((w + h) * k / 2) + 4;
  cv.style.width = W + 'px'; cv.style.height = H + 'px'; cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const at = (x, y) => [(x - y + h) * k, (x + y) * k / 2 + 2];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const [px, py] = at(x, y); g.fillStyle = LAND[thumb.rows[y][x]] || LAND['.']; g.fillRect(px - k, py, 2 * k + 0.5, k + 0.5); }
  for (const [x, y, kind] of thumb.marks || []) { const [px, py] = at(x, y); g.fillStyle = kind === 'field' ? '#7b5a36' : '#b0483a'; g.fillRect(px - 2, py - 2, 4, 3); }
}
