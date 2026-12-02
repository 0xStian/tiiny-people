/* A GIF made here in the browser, with nothing but this file: a moving picture that plays anywhere, for the film of
   the town so far (one picture a world day). gif(frames, {delay}) takes pictures of one size as ImageData and returns
   a Blob.

   How: one table of 255 colours for the whole film, found by cutting the colours that occur into boxes of equal
   weight (median cut); every pixel takes the nearest of them; from the second picture on, what has not changed is
   left see-through, so that a town which stands still costs almost nothing; then each picture is packed the way a
   GIF asks for (LZW). A browser that changes by a hair what a page reads back from its own picture (Brave does, so
   that pages cannot tell computers apart by it) makes no difference: colours are compared after they have been
   matched to the table, not before. */

/* The colours that occur, cut into `n` boxes of about equal weight; returns [[r, g, b], …]. `samples`: Uint8Array of r, g, b triples. */
function palette(samples, n) {
  const count = samples.length / 3, order = new Uint32Array(count);
  for (let i = 0; i < count; i++) order[i] = i;
  const boxes = [{from: 0, to: count}];
  const span = b => {
    const lo = [255, 255, 255], hi = [0, 0, 0];
    for (let i = b.from; i < b.to; i++) for (let c = 0; c < 3; c++) { const v = samples[order[i] * 3 + c]; if (v < lo[c]) lo[c] = v; if (v > hi[c]) hi[c] = v; }
    const d = [hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]];
    b.axis = d[0] >= d[1] && d[0] >= d[2] ? 0 : d[1] >= d[2] ? 1 : 2; b.wide = d[b.axis]; b.weight = b.wide * Math.sqrt(b.to - b.from);
  };
  span(boxes[0]);
  while (boxes.length < n) {
    let at = -1;
    for (let i = 0; i < boxes.length; i++) if (boxes[i].to - boxes[i].from > 1 && boxes[i].wide > 0 && (at < 0 || boxes[i].weight > boxes[at].weight)) at = i;
    if (at < 0) break;
    const b = boxes[at], part = order.subarray(b.from, b.to), axis = b.axis;
    part.sort((p, q) => samples[p * 3 + axis] - samples[q * 3 + axis]);
    const mid = b.from + (part.length >> 1), second = {from: mid, to: b.to};
    b.to = mid; span(b); span(second); boxes.push(second);
  }
  return boxes.map(b => {
    const sum = [0, 0, 0];
    for (let i = b.from; i < b.to; i++) for (let c = 0; c < 3; c++) sum[c] += samples[order[i] * 3 + c];
    const k = Math.max(1, b.to - b.from);
    return [Math.round(sum[0] / k), Math.round(sum[1] / k), Math.round(sum[2] / k)];
  });
}

/* A picture's pixels packed as a GIF wants them: codes that grow from 9 to 12 bits, in blocks of at most 255 bytes. */
function pack(pixels, out) {
  const CLEAR = 256, END = 257;
  let size = 9, next = 258, cur = 0, bits = 0, block = [];
  const table = new Map();
  const emit = code => {
    cur |= code << bits; bits += size;
    while (bits >= 8) { block.push(cur & 255); cur >>>= 8; bits -= 8; if (block.length === 255) { out.push(255, ...block); block = []; } }
  };
  out.push(8);                       // the smallest code: eight bits a pixel
  emit(CLEAR);
  let prefix = pixels[0];
  for (let i = 1; i < pixels.length; i++) {
    const px = pixels[i], key = (prefix << 8) | px, hit = table.get(key);
    if (hit !== undefined) { prefix = hit; continue; }
    emit(prefix);
    if (next < 4096) { table.set(key, next++); if (next > (1 << size) && size < 12) size++; }
    else { emit(CLEAR); table.clear(); size = 9; next = 258; }
    prefix = px;
  }
  emit(prefix); emit(END);
  if (bits > 0) block.push(cur & 255);
  if (block.length) out.push(block.length, ...block);
  out.push(0);
}

/* frames: [ImageData, …], all of one size. delay: hundredths of a second a picture stays (the last one four times as
   long). onStep(i, n) is called between pictures; it may return a promise (to let the page breathe). */
export async function gif(frames, {delay = 20, onStep = null} = {}) {
  const w = frames[0].width, h = frames[0].height, n = w * h;
  // the colours: a sample of every picture's pixels
  const each = Math.max(1, Math.floor(frames.length * n / 240000)), samples = [];
  for (const f of frames) for (let i = 0; i < n; i += each) samples.push(f.data[i * 4], f.data[i * 4 + 1], f.data[i * 4 + 2]);
  const table = palette(Uint8Array.from(samples), 255), SEE = 255;       // (the 256th is "see through to the picture before")
  while (table.length < 256) table.push([0, 0, 0]);
  const near = new Int16Array(32768).fill(-1);
  const match = (r, g, b) => {
    const key = ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3);
    let hit = near[key];
    if (hit < 0) {
      let best = 1e9;
      for (let i = 0; i < 255; i++) { const c = table[i], d = (c[0] - r) ** 2 + (c[1] - g) ** 2 + (c[2] - b) ** 2; if (d < best) { best = d; hit = i; } }
      near[key] = hit;
    }
    return hit;
  };
  const out = [];
  const word = v => out.push(v & 255, (v >> 8) & 255);
  out.push(...[...'GIF89a'].map(c => c.charCodeAt(0)));
  word(w); word(h); out.push(0xf7, 0, 0);                                    // a table of 256 colours for the whole of it
  for (const c of table) out.push(c[0], c[1], c[2]);
  out.push(0x21, 0xff, 11, ...[...'NETSCAPE2.0'].map(c => c.charCodeAt(0)), 3, 1, 0, 0, 0);       // it plays round and round
  let before = null;
  for (let k = 0; k < frames.length; k++) {
    const d = frames[k].data, now = new Uint8Array(n), px = new Uint8Array(n);
    for (let i = 0; i < n; i++) { now[i] = match(d[i * 4], d[i * 4 + 1], d[i * 4 + 2]); px[i] = before && before[i] === now[i] ? SEE : now[i]; }
    out.push(0x21, 0xf9, 4, before ? 0x05 : 0x04); word(k === frames.length - 1 ? delay * 4 : delay); out.push(SEE, 0);      // what was there stays; one colour is see-through
    out.push(0x2c); word(0); word(0); word(w); word(h); out.push(0);
    pack(px, out);
    before = now;
    if (onStep) await onStep(k + 1, frames.length);
  }
  out.push(0x3b);
  return new Blob([Uint8Array.from(out)], {type: 'image/gif'});
}
