/* The town is seen from an angle. Tile (x, y) stands at ((x - y) * 32, (x + y) * 16) on the screen; a step up is a
   step towards the top. Everything that stands on a tile is drawn through kit(): it works in the tile's own
   coordinates (u along x, v along y, in tiles from the tile's middle; z up, in pixels), so a door given as "on the
   right wall, from the ground up" can't end up floating. */
export const TW = 64, TH = 32;
export const iso = (x, y) => [(x - y) * TW / 2, (x + y) * TH / 2];
export const uniso = (sx, sy) => [(sx / (TW / 2) + sy / (TH / 2)) / 2, (sy / (TH / 2) - sx / (TW / 2)) / 2];

export function oval(g, x, y, rx, ry, fill) { g.fillStyle = fill; g.beginPath(); g.ellipse(x, y, rx, ry, 0, 0, 7); g.fill(); }
export function poly(g, pts, fill, stroke, width = 1) {
  g.beginPath(); g.moveTo(pts[0], pts[1]);
  for (let i = 2; i < pts.length; i += 2) g.lineTo(pts[i], pts[i + 1]);
  g.closePath();
  if (fill) { g.fillStyle = fill; g.fill(); }
  if (stroke) { g.strokeStyle = stroke; g.lineWidth = width; g.stroke(); }
}
export function line(g, pts, stroke, width = 1) {
  g.beginPath(); g.moveTo(pts[0], pts[1]);
  for (let i = 2; i < pts.length; i += 2) g.lineTo(pts[i], pts[i + 1]);
  g.strokeStyle = stroke; g.lineWidth = width; g.lineCap = 'round'; g.lineJoin = 'round'; g.stroke();
}
export function shade(hex, by) {      // a colour made lighter (by > 0) or darker (by < 0): '#rrggbb', or 'rgb(r,g,b)' (a colour shaded already)
  const f = c => Math.max(0, Math.min(255, Math.round(c + (by > 0 ? (255 - c) * by : c * by))));
  if (hex[0] !== '#') { const [r, g, b] = (hex.match(/\d+(\.\d+)?/g) || [0, 0, 0]).map(Number); return `rgb(${f(r)},${f(g)},${f(b)})`; }
  const n = parseInt(hex.slice(1), 16);
  return `rgb(${f(n >> 16)},${f((n >> 8) & 255)},${f(n & 255)})`;
}

/* Drawing on the tile whose middle is at (sx, sy). */
export function kit(g, sx, sy) {
  const P = (u, v, z = 0) => [sx + (u - v) * TW / 2, sy + (u + v) * TH / 2 - z];
  const quad = (pts, fill, stroke, width) => poly(g, pts.flat(), fill, stroke, width);
  const k = {
    P, quad,
    /* A box from the ground (or from z0) up: `a` and `b` are half its length along x and y. `c` is its colour;
       the left wall is drawn darker, the top lighter. */
    box(a, b, h, c, z0 = 0, open = false) {
      quad([P(-a, b, z0), P(a, b, z0), P(a, b, z0 + h), P(-a, b, z0 + h)], shade(c, -0.16));
      quad([P(a, b, z0), P(a, -b, z0), P(a, -b, z0 + h), P(a, b, z0 + h)], c);
      quad([P(-a, -b, z0 + h), P(a, -b, z0 + h), P(a, b, z0 + h), P(-a, b, z0 + h)], shade(c, 0.22));
      if (open) {     // walls without a roof yet: we look down into them
        const w = 0.045, d = Math.min(h, 9);
        quad([P(-a + w, -b + w, z0 + h), P(a - w, -b + w, z0 + h), P(a - w, b - w, z0 + h), P(-a + w, b - w, z0 + h)], shade(c, -0.5));
        quad([P(-a + w, -b + w, z0 + h), P(a - w, -b + w, z0 + h), P(a - w, -b + w, z0 + h - d), P(-a + w, -b + w, z0 + h - d)], shade(c, -0.3));
        quad([P(-a + w, -b + w, z0 + h), P(-a + w, b - w, z0 + h), P(-a + w, b - w, z0 + h - d), P(-a + w, -b + w, z0 + h - d)], shade(c, -0.38));
      }
    },
    /* A rectangle lying on the left wall (the one at v = b): from u0 to u1 along it, from height z0 to z1. */
    onLeft(b, u0, u1, z0, z1, fill, stroke) { quad([P(u0, b, z0), P(u1, b, z0), P(u1, b, z1), P(u0, b, z1)], fill, stroke); },
    /* The same on the right wall (the one at u = a): from v0 to v1 along it. */
    onRight(a, v0, v1, z0, z1, fill, stroke) { quad([P(a, v0, z0), P(a, v1, z0), P(a, v1, z1), P(a, v0, z1)], fill, stroke); },
    /* A ridge roof on walls of height h: the ridge runs along x, so the gable end is on the right wall and the big
       slope faces left. `over` is how far it sticks out, `part` how much of it is covered yet (from the back end). */
    gable(a, b, h, rise, c, over = 0.05, part = 1, snow = 0) {
      const A = a + over, B = b + over, drop = rise * over / b, u1 = -A + 2 * A * part;
      quad([P(-A, -B, h - drop), P(u1, -B, h - drop), P(u1, 0, h + rise), P(-A, 0, h + rise)], shade(c, -0.3));      // the far slope
      if (part >= 1) quad([P(a, -b, h), P(a, b, h), P(a, 0, h + rise)], shade(c, -0.42));                           // under the roof at the gable end
      quad([P(-A, B, h - drop), P(u1, B, h - drop), P(u1, 0, h + rise), P(-A, 0, h + rise)], c);                    // the slope that faces us
      line(g, [...P(-A, 0, h + rise), ...P(u1, 0, h + rise)], shade(c, -0.35), 1.5);
      if (snow > 0.15 && part >= 1) {         // snow lies on it: thick at the ridge, the eaves showing through
        const al = Math.min(0.94, snow * 1.1), low = 0.86;
        quad([P(-A, B * low, h - drop + rise * (1 - low)), P(A, B * low, h - drop + rise * (1 - low)), P(A, 0, h + rise + 1), P(-A, 0, h + rise + 1)], `rgba(243,246,250,${al})`);
        line(g, [...P(-A, 0, h + rise + 1), ...P(A, 0, h + rise + 1)], `rgba(255,255,255,${al})`, 2);
      }
    },
    /* The same roof turned (8.4): its ridge runs along y, so the gable end is on the left wall and the big slope faces right. */
    gableY(a, b, h, rise, c, over = 0.05, part = 1, snow = 0) {
      const A = a + over, B = b + over, drop = rise * over / a, v1 = -B + 2 * B * part;
      quad([P(-A, -B, h - drop), P(-A, v1, h - drop), P(0, v1, h + rise), P(0, -B, h + rise)], shade(c, -0.3));      // the far slope
      if (part >= 1) quad([P(-a, b, h), P(a, b, h), P(0, b, h + rise)], shade(c, -0.42));                           // under the roof at the gable end
      quad([P(A, -B, h - drop), P(A, v1, h - drop), P(0, v1, h + rise), P(0, -B, h + rise)], shade(c, -0.08));      // the slope that faces us
      line(g, [...P(0, -B, h + rise), ...P(0, v1, h + rise)], shade(c, -0.35), 1.5);
      if (snow > 0.15 && part >= 1) {
        const al = Math.min(0.94, snow * 1.1), low = 0.86;
        quad([P(A * low, -B, h - drop + rise * (1 - low)), P(A * low, B, h - drop + rise * (1 - low)), P(0, B, h + rise + 1), P(0, -B, h + rise + 1)], `rgba(243,246,250,${al})`);
        line(g, [...P(0, -B, h + rise + 1), ...P(0, B, h + rise + 1)], `rgba(255,255,255,${al})`, 2);
      }
    },
    raftersY(a, b, h, rise, c) {
      for (let i = 0; i <= 4; i++) { const v = -b + 2 * b * i / 4; line(g, [...P(a, v, h), ...P(0, v, h + rise), ...P(-a, v, h)], c, 1.6); }
      line(g, [...P(0, -b, h + rise), ...P(0, b, h + rise)], c, 2);
    },
    /* The bare timbers of that roof, before it is covered. */
    rafters(a, b, h, rise, c) {
      for (let i = 0; i <= 4; i++) { const u = -a + 2 * a * i / 4; line(g, [...P(u, b, h), ...P(u, 0, h + rise), ...P(u, -b, h)], c, 1.6); }
      line(g, [...P(-a, 0, h + rise), ...P(a, 0, h + rise)], c, 2);
    },
    /* A striped awning hanging out from the top of the right wall (side 'r') or the left one. */
    awning(side, a, b, h, out, drop, c1, c2, n = 6) {
      for (let i = 0; i < n; i++) {
        const s0 = -1 + 2 * i / n, s1 = -1 + 2 * (i + 1) / n, c = i % 2 ? c2 : c1;
        if (side === 'r') quad([P(a, b * s0, h), P(a, b * s1, h), P(a + out, b * s1, h - drop), P(a + out, b * s0, h - drop)], c);
        else quad([P(a * s0, b, h), P(a * s1, b, h), P(a * s1, b + out, h - drop), P(a * s0, b + out, h - drop)], shade(c, -0.12));
      }
    },
    pole(u, v, h, c = '#7a5a3a', w = 2) { line(g, [...P(u, v, 0), ...P(u, v, h)], c, w); },
    disc(u, v, z, ru, fill) { const [x, y] = P(u, v, z); oval(g, x, y, ru * TW / 2, ru * TH / 2, fill); },
    shadow(r = 0.42, alpha = 0.16) { oval(g, sx, sy + 3, r * TW, r * TH, `rgba(0,0,0,${alpha})`); },
  };
  return k;
}
