/* Moved from bower-catalog/filters/engine.js (20 Nov 2026, Bower picture filters) so collage and
 * filters are one tool. Unchanged apart from this note. */
/* Bower filters engine v0.
 * Each filter is a pure function (image, params, seed) -> new image.
 * An image is an ImageData, or in Node a plain { width, height, data: Uint8ClampedArray }.
 * Same image + params + seed gives the same bytes.
 * Sizes in params are measured on a 1000 px picture and scaled to the real size,
 * so a small preview and a full size export look alike.
 */
(function (root) {
  'use strict';

  // ---------- basics ----------
  function rng(seed) {
    let a = (seed >>> 0) || 1;
    return function () {
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function hash2(x, y, s) {
    let h = (Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263) + Math.imul(s | 0, 1442695041)) | 0;
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    h ^= h >>> 16;
    return (h >>> 0) / 4294967296;
  }
  function makeImage(w, h) {
    if (typeof ImageData !== 'undefined') return new ImageData(w, h);
    return { width: w, height: h, data: new Uint8ClampedArray(w * h * 4) };
  }
  function cloneImage(img) {
    const o = makeImage(img.width, img.height);
    o.data.set(img.data);
    return o;
  }
  const scaleOf = img => Math.max(img.width, img.height) / 1000;
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const lum = (r, g, b) => 0.299 * r + 0.587 * g + 0.114 * b;
  function smoothstep(a, b, x) {
    const t = clamp((x - a) / (b - a || 1e-6), 0, 1);
    return t * t * (3 - 2 * t);
  }
  function noise(x, y, s) {
    const xi = Math.floor(x), yi = Math.floor(y);
    const xf = x - xi, yf = y - yi;
    const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
    const a = hash2(xi, yi, s), b = hash2(xi + 1, yi, s), c = hash2(xi, yi + 1, s), d = hash2(xi + 1, yi + 1, s);
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  }
  function fbm(x, y, s, oct) {
    let sum = 0, amp = 0.5, f = 1, norm = 0;
    for (let i = 0; i < oct; i++) { sum += amp * noise(x * f, y * f, s + i * 31); norm += amp; amp *= 0.5; f *= 2; }
    return sum / norm;
  }
  function hue(r, g, b) {
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), c = mx - mn;
    if (c === 0) return 0;
    let h;
    if (mx === r) h = ((g - b) / c) % 6;
    else if (mx === g) h = (b - r) / c + 2;
    else h = (r - g) / c + 4;
    h *= 60;
    return h < 0 ? h + 360 : h;
  }
  const hueDist = (a, b) => { const d = Math.abs(a - b) % 360; return d > 180 ? 360 - d : d; };
  function hex(c) { return [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)]; }

  // mean colour of a rectangle, sampled on a stride
  function meanRGB(d, W, H, x, y, w, h) {
    const x0 = clamp(Math.floor(x), 0, W - 1), y0 = clamp(Math.floor(y), 0, H - 1);
    const x1 = clamp(Math.floor(x + w), x0 + 1, W), y1 = clamp(Math.floor(y + h), y0 + 1, H);
    const sx = Math.max(1, ((x1 - x0) / 10) | 0), sy = Math.max(1, ((y1 - y0) / 10) | 0);
    let r = 0, g = 0, b = 0, l2 = 0, n = 0;
    for (let yy = y0; yy < y1; yy += sy) for (let xx = x0; xx < x1; xx += sx) {
      const i = (yy * W + xx) * 4, L = lum(d[i], d[i + 1], d[i + 2]);
      r += d[i]; g += d[i + 1]; b += d[i + 2]; l2 += L * L; n++;
    }
    r /= n; g /= n; b /= n;
    const L = lum(r, g, b);
    return { r, g, b, l: L, sd: Math.sqrt(Math.max(0, l2 / n - L * L)) };
  }
  // copy a rectangle from src to dst with an optional zoom and a colour change
  function copyRect(src, dst, W, H, sx, sy, dx, dy, w, h, zoom, tone) {
    for (let j = 0; j < h; j++) {
      const ty = dy + j; if (ty < 0 || ty >= H) continue;
      const fy = clamp(Math.floor(sy + j * zoom), 0, H - 1);
      for (let i = 0; i < w; i++) {
        const tx = dx + i; if (tx < 0 || tx >= W) continue;
        const fx = clamp(Math.floor(sx + i * zoom), 0, W - 1);
        const a = (fy * W + fx) * 4, b = (ty * W + tx) * 4;
        for (let k = 0; k < 3; k++) {
          const c = src[a + k];
          dst[b + k] = tone > 0 ? c + (255 - c) * tone : c * (1 + tone);
        }
        dst[b + 3] = 255;
      }
    }
  }
  function fillRect(d, W, H, x, y, w, h, rgb, alpha) {
    const a = alpha == null ? 1 : alpha;
    const x0 = clamp(Math.round(x), 0, W), y0 = clamp(Math.round(y), 0, H);
    const x1 = clamp(Math.round(x + w), 0, W), y1 = clamp(Math.round(y + h), 0, H);
    for (let yy = y0; yy < y1; yy++) for (let xx = x0; xx < x1; xx++) {
      const i = (yy * W + xx) * 4;
      d[i] += (rgb[0] - d[i]) * a; d[i + 1] += (rgb[1] - d[i + 1]) * a; d[i + 2] += (rgb[2] - d[i + 2]) * a; d[i + 3] = 255;
    }
  }
  function strokeRect(d, W, H, x, y, w, h, t, rgb) {
    fillRect(d, W, H, x, y, w, t, rgb); fillRect(d, W, H, x, y + h - t, w, t, rgb);
    fillRect(d, W, H, x, y, t, h, rgb); fillRect(d, W, H, x + w - t, y, t, h, rgb);
  }
  function line(d, W, H, x0, y0, x1, y1, t, rgb) {
    const n = Math.max(1, Math.ceil(Math.hypot(x1 - x0, y1 - y0)));
    for (let k = 0; k <= n; k++) {
      const x = x0 + (x1 - x0) * k / n, y = y0 + (y1 - y0) * k / n;
      fillRect(d, W, H, x - t / 2, y - t / 2, t, t, rgb);
    }
  }
  const GLYPHS = {
    0: ['01110', '10001', '10011', '10101', '11001', '10001', '01110'],
    1: ['00100', '01100', '00100', '00100', '00100', '00100', '01110'],
    2: ['01110', '10001', '00001', '00010', '00100', '01000', '11111'],
    3: ['11110', '00001', '00001', '01110', '00001', '00001', '11110'],
    4: ['00010', '00110', '01010', '10010', '11111', '00010', '00010'],
    5: ['11111', '10000', '11110', '00001', '00001', '10001', '01110'],
    6: ['00110', '01000', '10000', '11110', '10001', '10001', '01110'],
    7: ['11111', '00001', '00010', '00100', '01000', '01000', '01000'],
    8: ['01110', '10001', '10001', '01110', '10001', '10001', '01110'],
    9: ['01110', '10001', '10001', '01111', '00001', '00010', '01100'],
  };
  function text(d, W, H, str, x, y, px, rgb) {
    let cx = x;
    for (const ch of String(str)) {
      const g = GLYPHS[ch];
      if (g) for (let r = 0; r < 7; r++) for (let c = 0; c < 5; c++) if (g[r][c] === '1') fillRect(d, W, H, cx + c * px, y + r * px, px, px, rgb);
      cx += 6 * px;
    }
  }
  // polygon coverage, anti-aliased along x
  function polyMask(W, H, pts) {
    const m = new Float32Array(W * H);
    for (let y = 0; y < H; y++) {
      const yc = y + 0.5, xs = [];
      for (let i = 0; i < pts.length; i++) {
        const a = pts[i], b = pts[(i + 1) % pts.length];
        if ((a[1] <= yc && b[1] > yc) || (b[1] <= yc && a[1] > yc)) xs.push(a[0] + (yc - a[1]) / (b[1] - a[1]) * (b[0] - a[0]));
      }
      xs.sort((p, q) => p - q);
      for (let k = 0; k + 1 < xs.length; k += 2) {
        const xa = xs[k], xb = xs[k + 1];
        const i0 = clamp(Math.floor(xa), 0, W - 1), i1 = clamp(Math.floor(xb), 0, W - 1);
        for (let x = i0; x <= i1; x++) {
          const cov = clamp(Math.min(x + 1, xb) - Math.max(x, xa), 0, 1);
          m[y * W + x] = Math.min(1, m[y * W + x] + cov);
        }
      }
    }
    return m;
  }
  function boxBlur(m, W, H, r) {
    if (r < 1) return m;
    const tmp = new Float32Array(W * H), out = new Float32Array(W * H), n = 2 * r + 1;
    for (let y = 0; y < H; y++) {
      let s = 0;
      for (let x = -r; x <= r; x++) s += m[y * W + clamp(x, 0, W - 1)];
      for (let x = 0; x < W; x++) {
        tmp[y * W + x] = s / n;
        s += m[y * W + clamp(x + r + 1, 0, W - 1)] - m[y * W + clamp(x - r, 0, W - 1)];
      }
    }
    for (let x = 0; x < W; x++) {
      let s = 0;
      for (let y = -r; y <= r; y++) s += tmp[clamp(y, 0, H - 1) * W + x];
      for (let y = 0; y < H; y++) {
        out[y * W + x] = s / n;
        s += tmp[clamp(y + r + 1, 0, H - 1) * W + x] - tmp[clamp(y - r, 0, H - 1) * W + x];
      }
    }
    return out;
  }

  // ---------- 1. Block Shift (refs 09, 12, 13, 14) ----------
  function blockShift(img, p, seed) {
    const W = img.width, H = img.height, S = scaleOf(img), src = img.data;
    const out = cloneImage(img), d = out.data, r = rng(seed);
    const u = Math.max(3, Math.round(p.size * S));
    const cols = Math.ceil(W / u), rows = Math.ceil(H / u);
    const n = Math.round(cols * rows * p.amount / 100);
    const thr = p.only / 100 * 255;
    for (let k = 0; k < n; k++) {
      const tw = u * (1 + Math.floor(r() * 3));
      const th = u * (1 + Math.floor(r() * (r() < 0.25 ? 3 : 2)));
      let sx = 0, sy = 0, m = null, ok = false;
      for (let t = 0; t < 14 && !ok; t++) {
        sx = Math.floor(r() * cols) * u; sy = Math.floor(r() * rows) * u;
        m = meanRGB(src, W, H, sx, sy, tw, th);
        ok = thr <= 0 || m.l >= thr;
      }
      if (!ok) continue;
      let dx = Math.round((r() * 2 - 1) * p.distance) * u;
      let dy = Math.round((r() * 2 - 1) * p.distance * (1 - Math.abs(p.drift) / 100)) * u
        - Math.round(r() * p.distance * p.drift / 100) * u;
      if (dx === 0 && dy === 0) dx = u;
      if (r() < p.flat / 100) {
        const lift = 0.35 + r() * 0.4;
        fillRect(d, W, H, sx + dx, sy + dy, tw, th, [m.r + (255 - m.r) * lift, m.g + (255 - m.g) * lift, m.b + (255 - m.b) * lift]);
      } else {
        const tone = r() < 0.65 ? (r() * 2 - 0.8) * p.tint / 100 : 0;
        copyRect(src, d, W, H, sx, sy, sx + dx, sy + dy, tw, th, 1, tone);
      }
    }
    return out;
  }

  // ---------- 2. Pixel Sort (ref 18) ----------
  function pixelSort(img, p, seed) {
    const W = img.width, H = img.height, S = scaleOf(img), src = img.data;
    const out = cloneImage(img), d = out.data, r = rng(seed);
    const lo = Math.min(p.low, p.high) / 100 * 255, hi = Math.max(p.low, p.high) / 100 * 255;
    const y0 = Math.floor(Math.min(p.top, p.bottom) / 100 * H), y1 = Math.ceil(Math.max(p.top, p.bottom) / 100 * H);
    const aw = p.width / 100 * W;
    const ax = (W - aw) * (0.2 + 0.6 * r());
    const maxRun = Math.max(4, p.length * S);
    let y = y0;
    const L = new Float32Array(W);
    while (y < y1) {
      // stepped, ragged edges: the area is cut in horizontal slabs
      const slab = Math.max(2, Math.round((4 + r() * 26) * S));
      const xl = clamp(Math.round(ax + (r() - 0.5) * 0.16 * W), 0, W), xr = clamp(Math.round(ax + aw + (r() - 0.5) * 0.16 * W), 0, W);
      for (let yy = y; yy < Math.min(y + slab, y1); yy++) {
        const row = yy * W * 4;
        for (let x = xl; x < xr; x++) { const i = row + x * 4; L[x] = lum(src[i], src[i + 1], src[i + 2]); }
        let x = xl;
        while (x < xr) {
          if (L[x] < lo || L[x] > hi) { x++; continue; }
          const cap = Math.max(3, Math.round(maxRun * (0.15 + 0.85 * r())));
          let e = x;
          while (e < xr && e - x < cap && L[e] >= lo && L[e] <= hi) e++;
          if (r() < p.stretch / 100) {
            const i = row + x * 4;
            for (let k = x; k < e; k++) { const j = row + k * 4; d[j] = src[i]; d[j + 1] = src[i + 1]; d[j + 2] = src[i + 2]; }
          } else {
            const idx = [];
            for (let k = x; k < e; k++) idx.push(k);
            idx.sort((a, b) => L[a] - L[b]);
            for (let k = 0; k < idx.length; k++) {
              const s = row + idx[k] * 4, t = row + (x + k) * 4;
              d[t] = src[s]; d[t + 1] = src[s + 1]; d[t + 2] = src[s + 2];
            }
          }
          x = e;
        }
      }
      y += slab;
    }
    return out;
  }

  // ---------- 3. Smear (ref 10) ----------
  function smear(img, p, seed) {
    const W = img.width, H = img.height, S = scaleOf(img), src = img.data;
    const out = cloneImage(img), d = out.data, r = rng(seed);
    const mask = new Uint8Array(W * H);
    for (let i = 0, j = 0; i < W * H; i++, j += 4) {
      const R = src[j], G = src[j + 1], B = src[j + 2];
      const mx = Math.max(R, G, B), c = mx - Math.min(R, G, B);
      mask[i] = (c > 18 && mx > 30 && hueDist(hue(R, G, B), p.hue) <= p.width / 2) ? 1 : 0;
    }
    const a = p.angle * Math.PI / 180, ux = Math.cos(a), uy = -Math.sin(a);
    const L = p.length * S, step = Math.max(1, Math.round(1.6 * S)), t = Math.max(1, Math.round(1.3 * S));
    const dens = p.density / 100, spill = p.spill / 100;
    for (let gy = 0; gy < H; gy += step) for (let gx = 0; gx < W; gx += step) {
      const x0 = clamp(gx + Math.floor(r() * step), 0, W - 1), y0 = clamp(gy + Math.floor(r() * step), 0, H - 1);
      const roll = r();
      if (!mask[y0 * W + x0] || roll >= dens) continue;
      const i0 = (y0 * W + x0) * 4, col = [src[i0], src[i0 + 1], src[i0 + 2]];
      const len = L * (0.2 + 0.8 * Math.pow(r(), 0.6));
      let outside = 0;
      for (let k = 1; k < len; k++) {
        const x = Math.round(x0 + ux * k), y = Math.round(y0 + uy * k);
        if (x < 0 || y < 0 || x >= W || y >= H) break;
        if (!mask[y * W + x] && ++outside > spill * len) break;
        const f = k > len * 0.8 ? 1 - (k - len * 0.8) / (len * 0.2) : 1;
        for (let q = 0; q < t; q++) {
          const xx = x + (Math.abs(uy) > 0.5 ? q : 0), yy = y + (Math.abs(uy) > 0.5 ? 0 : q);
          if (xx >= W || yy >= H) continue;
          const j = (yy * W + xx) * 4;
          d[j] += (col[0] - d[j]) * f; d[j + 1] += (col[1] - d[j + 1]) * f; d[j + 2] += (col[2] - d[j + 2]) * f;
        }
      }
    }
    return out;
  }

  // ---------- 4. Erase to Paper (ref 02) ----------
  function eraseToPaper(img, p, seed) {
    const W = img.width, H = img.height, S = scaleOf(img), src = img.data, Lm = Math.max(W, H);
    const out = cloneImage(img), d = out.data;
    const b = Math.max(2, Math.round(p.block * S));
    const cw = Math.ceil(W / b), ch = Math.ceil(H / b);
    const freq = 2 + (100 - p.scale) / 8, st = p.stretch / 10, fb = p.bright / 100;
    const val = new Float32Array(cw * ch);
    for (let by = 0; by < ch; by++) for (let bx = 0; bx < cw; bx++) {
      const cx = (bx + 0.5) * b, cy = (by + 0.5) * b;
      const f = fbm(cx / Lm * freq / st, cy / Lm * freq, seed, 4);
      const m = meanRGB(src, W, H, bx * b, by * b, b, b);
      val[by * cw + bx] = (1 - fb) * f + fb * (m.l / 255)
        + (hash2(bx, by, seed) - 0.5) * 0.16 + (hash2(bx >> 1, by >> 1, seed + 7) - 0.5) * 0.1;
    }
    const sorted = Float32Array.from(val).sort();
    const amt = p.amount / 100;
    const thr = amt <= 0 ? Infinity : sorted[clamp(Math.floor((1 - amt) * sorted.length), 0, sorted.length - 1)];
    const white = [250, 248, 242], tan = [231, 207, 165], w = p.warmth / 100;
    const paper = [0, 1, 2].map(k => white[k] + (tan[k] - white[k]) * w);
    for (let by = 0; by < ch; by++) for (let bx = 0; bx < cw; bx++) {
      if (val[by * cw + bx] >= thr) fillRect(d, W, H, bx * b, by * b, b, b, paper);
    }
    return out;
  }

  // ---------- 5. Mosaic (refs 17, 05) ----------
  function mosaic(img, p, seed) {
    const W = img.width, H = img.height, S = scaleOf(img), src = img.data;
    const out = cloneImage(img), d = out.data, r = rng(seed);
    const bw = Math.round(W * p.border / 100), bh = Math.round(H * p.border / 100);
    const rx = bw, ry = bh, rw = W - 2 * bw, rh = H - 2 * bh;
    const minS = Math.max(3, Math.round(p.smallest * S));
    const maxS = Math.max(minS * 2, Math.round(p.largest * S));
    const pickSource = (w, h, target) => {
      let best = null, bd = Infinity;
      for (let k = 0; k < 10; k++) {
        const z = r() < 0.3 ? 1 + Math.floor(r() * 3) : 1;
        if (w * z >= W || h * z >= H) continue;
        const sx = Math.floor(r() * (W - w * z)), sy = Math.floor(r() * (H - h * z));
        const m = meanRGB(src, W, H, sx, sy, w * z, h * z);
        const dd = target ? (m.r - target.r) ** 2 + (m.g - target.g) ** 2 + (m.b - target.b) ** 2 : 0;
        if (dd < bd) { bd = dd; best = { sx, sy, z, m }; }
        if (!target) break;
      }
      return best;
    };
    if (p.shape === 1) {
      // circles in a regular grid, sorted light to dark
      const c = Math.max(6, Math.round(p.largest * S / 2));
      const cols = Math.floor(rw / c), rows = Math.floor(rh / c);
      const ox = rx + Math.floor((rw - cols * c) / 2), oy = ry + Math.floor((rh - rows * c) / 2);
      const cells = [];
      for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
        let s = { sx: ox + i * c, sy: oy + j * c, z: 1 };
        if (r() < p.shuffle / 100) s = pickSource(c, c, null) || s;
        s.m = meanRGB(src, W, H, s.sx, s.sy, c * s.z, c * s.z);
        cells.push(s);
      }
      cells.sort((a, b) => b.m.l - a.m.l);
      const R = c / 2 - Math.max(1, S);
      for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
        const s = cells[j * cols + i], X = ox + i * c, Y = oy + j * c;
        for (let yy = 0; yy < c; yy++) for (let xx = 0; xx < c; xx++) {
          const t = ((Y + yy) * W + X + xx) * 4;
          const cov = clamp(R - Math.hypot(xx + 0.5 - c / 2, yy + 0.5 - c / 2) + 0.5, 0, 1);
          const f = (Math.min(H - 1, Math.floor(s.sy + yy * s.z)) * W + Math.min(W - 1, Math.floor(s.sx + xx * s.z))) * 4;
          for (let k = 0; k < 3; k++) {
            const bg = d[t + k] * 0.42;
            d[t + k] = bg + (src[f + k] - bg) * cov;
          }
        }
      }
      return out;
    }
    // squares: quadtree, finer where the picture is busy
    const thr = 4 + (100 - p.detail) * 0.6;
    const leaves = [];
    const split = (x, y, s) => {
      const w = Math.min(s, rx + rw - x), h = Math.min(s, ry + rh - y);
      if (w <= 0 || h <= 0) return;
      const m = meanRGB(src, W, H, x, y, w, h);
      if (s / 2 >= minS && (m.sd > thr || r() < 0.12)) {
        const hs = Math.floor(s / 2);
        split(x, y, hs); split(x + hs, y, hs); split(x, y + hs, hs); split(x + hs, y + hs, hs);
      } else leaves.push({ x, y, w, h, m });
    };
    for (let y = ry; y < ry + rh; y += maxS) for (let x = rx; x < rx + rw; x += maxS) split(x, y, maxS);
    for (const L of leaves) {
      if (r() >= p.shuffle / 100) continue;
      const s = pickSource(L.w, L.h, L.m);
      if (!s) continue;
      copyRect(src, d, W, H, s.sx, s.sy, L.x, L.y, L.w, L.h, s.z, (r() - 0.5) * 0.12);
    }
    return out;
  }

  // ---------- 6. Keep Green (refs 03, 11) ----------
  function keepGreen(img, p) {
    const W = img.width, H = img.height, S = scaleOf(img), src = img.data;
    const out = makeImage(W, H), d = out.data;
    let m = new Float32Array(W * H);
    const half = p.width / 2, soft = 4 + p.soft * 0.4, ms = p.minSat / 100 * 120;
    for (let i = 0, j = 0; i < W * H; i++, j += 4) {
      const R = src[j], G = src[j + 1], B = src[j + 2];
      const c = Math.max(R, G, B) - Math.min(R, G, B);
      const wh = p.width >= 180 ? 1 : 1 - smoothstep(half, half + soft, hueDist(hue(R, G, B), p.hue));
      m[i] = wh * smoothstep(ms - 10 - p.soft * 0.2, ms + 10 + p.soft * 0.2, c);
    }
    m = boxBlur(m, W, H, Math.max(1, Math.round(1.2 * S)));
    const k = 1 + p.contrast / 100 * 9, s0 = 1 / (1 + Math.exp(k * 0.5)), s1 = 1 / (1 + Math.exp(-k * 0.5));
    for (let i = 0, j = 0; i < W * H; i++, j += 4) {
      const R = src[j], G = src[j + 1], B = src[j + 2];
      const l = lum(R, G, B) / 255 + p.light / 100;
      const g = ((1 / (1 + Math.exp(-k * (l - 0.5))) - s0) / (s1 - s0)) * 255;
      const w = m[i], L = lum(R, G, B);
      const cr = L + (R - L) * 1.12, cg = L + (G - L) * 1.12, cb = L + (B - L) * 1.12;
      d[j] = g + (cr - g) * w; d[j + 1] = g + (cg - g) * w; d[j + 2] = g + (cb - g) * w; d[j + 3] = 255;
    }
    return out;
  }

  // ---------- 7. One Ink (ref 08) ----------
  const INKS = ['#1c1712', '#1f5a3a'];
  const PAPERS = ['#e7cfa5', '#cfd8cd', '#f7f4ec'];
  function oneInk(img, p) {
    const W = img.width, H = img.height, S = scaleOf(img), src = img.data;
    const out = makeImage(W, H), d = out.data;
    const ink = hex(INKS[p.ink] || INKS[0]), paper = hex(PAPERS[p.paper] || PAPERS[0]);
    const con = 1 + p.contrast / 100 * 2.5, li = p.light / 100;
    const tone = (x, y) => {
      const i = (clamp(Math.round(y), 0, H - 1) * W + clamp(Math.round(x), 0, W - 1)) * 4;
      return clamp(1 - ((lum(src[i], src[i + 1], src[i + 2]) / 255 - 0.5) * con + 0.5 + li), 0, 1);
    };
    if (p.mode === 1) {
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const j = (y * W + x) * 4, k = tone(x, y) > 0.5 ? 1 : 0;
        for (let c = 0; c < 3; c++) d[j + c] = paper[c] + (ink[c] - paper[c]) * k;
        d[j + 3] = 255;
      }
      return out;
    }
    const cell = Math.max(2.5, p.dot * S), a = p.angle * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const u = (x * ca + y * sa) / cell, v = (-x * sa + y * ca) / cell;
      const cu = Math.floor(u), cv = Math.floor(v);
      let cov = 0;
      for (let du = -1; du <= 1 && cov < 1; du++) for (let dv = -1; dv <= 1 && cov < 1; dv++) {
        const U = (cu + du + 0.5), V = (cv + dv + 0.5);
        const k = tone((U * ca - V * sa) * cell, (U * sa + V * ca) * cell);
        const rad = Math.sqrt(k / Math.PI) * 1.02 * cell;
        const dist = Math.hypot(u - U, v - V) * cell;
        cov = Math.max(cov, clamp(rad - dist + 0.5, 0, 1));
      }
      const j = (y * W + x) * 4;
      for (let c = 0; c < 3; c++) d[j + c] = paper[c] + (ink[c] - paper[c]) * cov;
      d[j + 3] = 255;
    }
    return out;
  }

  // ---------- 8. Field Marks (refs 01, 12) ----------
  const MARKS = ['#f2d41c', '#62d46a', '#1c1712', '#f4efe4'];
  function fieldMarks(img, p, seed) {
    const W = img.width, H = img.height, S = scaleOf(img), src = img.data;
    const out = cloneImage(img), d = out.data, r = rng(seed);
    const col = hex(MARKS[p.colour] || MARKS[0]);
    const t = Math.max(1, Math.round(p.weight * S)), fs = Math.max(1, Math.round(1.7 * S));
    const b = Math.max(8, p.size * S);
    // detect: busy, colourful cells score high
    const cells = [];
    const g = Math.max(6, Math.round(b * 0.6));
    for (let y = 0; y + g <= H; y += g) for (let x = 0; x + g <= W; x += g) {
      const m = meanRGB(src, W, H, x, y, g, g);
      const chroma = Math.max(m.r, m.g, m.b) - Math.min(m.r, m.g, m.b);
      cells.push({ x: x + g / 2, y: y + g / 2, s: (m.sd + chroma * 0.6) * (0.6 + 0.8 * r()) });
    }
    cells.sort((a, c) => c.s - a.s);
    const boxes = [];
    for (const c of cells) {
      if (boxes.length >= p.count) break;
      const w = b * (0.55 + 0.9 * r()), h = b * (0.55 + 0.9 * r());
      const bx = c.x - w / 2 + (r() - 0.5) * g * 0.5, by = c.y - h / 2 + (r() - 0.5) * g * 0.5;
      if (bx < t || by < t || bx + w > W - t || by + h > H - 12 * fs) continue;
      if (boxes.some(o => bx < o.x + o.w + 4 * S && o.x < bx + w + 4 * S && by < o.y + o.h + 10 * fs && o.y < by + h + 10 * fs)) continue;
      boxes.push({ x: bx, y: by, w, h });
    }
    // number boxes left to right, top to bottom, like a specimen sheet
    boxes.sort((a, c) => (Math.round(a.y / b) - Math.round(c.y / b)) || a.x - c.x);
    boxes.forEach((o, i) => {
      strokeRect(d, W, H, o.x, o.y, o.w, o.h, t, col);
      if (r() < 0.25) { const s = Math.min(o.w, o.h) * 0.16; strokeRect(d, W, H, o.x + o.w / 2 - s / 2, o.y + o.h / 2 - s / 2, s, s, t, col); }
      if (p.numbers === 0) text(d, W, H, i + 1, o.x + o.w - (String(i + 1).length * 6 - 1) * fs, o.y + o.h + 3 * fs, fs, col);
    });
    for (let k = 0; k < p.crosses; k++) {
      const cx = W * (0.12 + 0.76 * r()), cy = H * (0.12 + 0.76 * r()), s = b * 0.45;
      if (k % 2 === 0) {
        for (const [sx, sy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) line(d, W, H, cx + sx * s * 0.35, cy + sy * s * 0.35, cx + sx * s, cy + sy * s, t, col);
      } else {
        line(d, W, H, cx - s, cy, cx + s, cy, t, col); line(d, W, H, cx, cy - s, cx, cy + s, t, col);
        strokeRect(d, W, H, cx - s * 0.3, cy - s * 0.3, s * 0.6, s * 0.6, t, col);
      }
    }
    for (let k = 0; k < p.rulers; k++) {
      const vertical = k % 2 === 0, len = (vertical ? H : W) * (0.25 + 0.2 * r());
      const x0 = W * (0.08 + 0.84 * r()), y0 = H * (0.08 + 0.84 * r());
      const tick = Math.max(4, 9 * S);
      const n = Math.floor(len / tick);
      if (vertical) {
        const ys = clamp(y0 - len / 2, 0, H - len);
        line(d, W, H, x0, ys, x0, ys + len, t, col);
        for (let i = 0; i <= n; i++) { const L = i % 5 === 0 ? tick * 1.6 : tick * 0.7; line(d, W, H, x0 - L / 2, ys + i * tick, x0 + L / 2, ys + i * tick, t, col); }
      } else {
        const xs = clamp(x0 - len / 2, 0, W - len);
        line(d, W, H, xs, y0, xs + len, y0, t, col);
        for (let i = 0; i <= n; i++) { const L = i % 5 === 0 ? tick * 1.6 : tick * 0.7; line(d, W, H, xs + i * tick, y0 - L / 2, xs + i * tick, y0 + L / 2, t, col); }
      }
    }
    return out;
  }

  // ---------- 9. Wave Strip (ref 04) ----------
  function waveStrip(img, p, seed) {
    const W = img.width, H = img.height, S = scaleOf(img), src = img.data;
    const out = makeImage(W, H), d = out.data, r = rng(seed);
    const paper = hex(PAPERS[2]);
    for (let i = 0; i < W * H * 4; i += 4) { d[i] = paper[0]; d[i + 1] = paper[1]; d[i + 2] = paper[2]; d[i + 3] = 255; }
    const top = Math.min(p.top, p.bottom) / 100 * H, bot = Math.max(p.top, p.bottom) / 100 * H;
    const amp = p.height * S, wl = Math.max(20, p.wave * S);
    const ph = [r() * 6.28, r() * 6.28, r() * 6.28];
    const mx = W * 0.06;
    for (let x = Math.round(mx); x < W - mx; x++) {
      const sh = amp * (0.6 * Math.sin(x / wl * 6.28 + ph[0]) + 0.3 * Math.sin(x / wl * 2.9 + ph[1]) + 0.1 * Math.sin(x / wl * 13 + ph[2]));
      // the strip also leans: each column is stretched a little
      const st = 1 + 0.25 * Math.sin(x / wl * 4.1 + ph[1]) * p.height / 100;
      const ragged = (fbm(x / W * 30, 0.5, seed, 3) - 0.5) * 0.08 * H;
      for (let y = Math.round(top + ragged); y < bot; y++) {
        const ty = Math.round(top + (y - top) * st + sh + (H - bot - top) / 2);
        if (ty < 0 || ty >= H) continue;
        const s = (y * W + x) * 4, t = (ty * W + x) * 4;
        d[t] = src[s]; d[t + 1] = src[s + 1]; d[t + 2] = src[s + 2];
      }
    }
    return out;
  }

  // ---------- 10. Shatter (ref 16) ----------
  function shatter(img, p, seed) {
    const W = img.width, H = img.height, S = scaleOf(img), src = img.data, Lm = Math.max(W, H);
    const out = makeImage(W, H), d = out.data, r = rng(seed);
    const cx = p.x / 100 * W, cy = p.y / 100 * H;
    const n = p.shards;
    const angs = [];
    for (let i = 0; i < n; i++) angs.push((i + 0.2 + 0.6 * r()) / n * Math.PI * 2);
    const rings = [0];
    let rr = Lm * 0.04;
    while (rr < Lm * 1.5) { rings.push(rr); rr *= 1.45 + r() * 0.5; }
    const off = [];
    for (let i = 0; i < n * rings.length; i++) off.push([(r() - 0.5) * p.offset * S, (r() - 0.5) * p.offset * S, (r() - 0.5) * 0.14]);
    const lw = Math.max(1, p.cracks / 100 * 2.2 * S);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const dx = x - cx, dy = y - cy, dist = Math.hypot(dx, dy);
      let a = Math.atan2(dy, dx); if (a < 0) a += Math.PI * 2;
      const wob = (noise(a * 3, dist / Lm * 8, seed) - 0.5) * 0.08;
      const aa = (a + wob + Math.PI * 2) % (Math.PI * 2);
      let si = 0;
      while (si < n && angs[si] < aa) si++;
      si %= n;
      let ri = 0;
      const dw = dist * (1 + (noise(a * 5, 3, seed + 1) - 0.5) * 0.3);
      while (ri + 1 < rings.length && rings[ri + 1] < dw) ri++;
      const o = off[(si * rings.length + ri) % off.length];
      const mag = Math.min(1, dist / (Lm * 0.05));
      const sx = clamp(Math.round(x - o[0] * mag), 0, W - 1), sy = clamp(Math.round(y - o[1] * mag), 0, H - 1);
      const s = (sy * W + sx) * 4, t = (y * W + x) * 4;
      // distance to the nearest radial crack and ring crack
      const prev = angs[(si + n - 1) % n], next = angs[si];
      const da = Math.min(hueDist(aa * 180 / Math.PI, prev * 180 / Math.PI), hueDist(aa * 180 / Math.PI, next * 180 / Math.PI)) * Math.PI / 180;
      const dr = Math.min(Math.abs(dw - rings[ri]), ri + 1 < rings.length ? Math.abs(rings[ri + 1] - dw) : 1e9);
      const crack = Math.min(da * dist, ri > 0 ? dr : 1e9) < lw + (dist < Lm * 0.04 ? lw * 2 : 0);
      const tone = 1 + o[2];
      for (let k = 0; k < 3; k++) d[t + k] = crack ? src[s + k] * 0.18 : src[s + k] * tone + (o[2] > 0.05 ? 25 : 0);
      d[t + 3] = 255;
    }
    return out;
  }

  // ---------- finishes ----------
  function printGrain(img, seed) {
    const W = img.width, H = img.height, Lm = Math.max(W, H), src = img.data;
    const out = makeImage(W, H), d = out.data;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = (y * W + x) * 4;
      const n = (hash2(x, y, seed + 99) - 0.5) * 26 + (fbm(x / Lm * 60, y / Lm * 60, seed + 5, 2) - 0.5) * 22;
      d[i] = src[i] + n; d[i + 1] = src[i + 1] + n; d[i + 2] = src[i + 2] + n * 0.9; d[i + 3] = 255;
    }
    return out;
  }
  function newsprint(img, seed) {
    const W = img.width, H = img.height, Lm = Math.max(W, H), Ms = Math.min(W, H), src = img.data;
    const out = makeImage(W, H), d = out.data, r = rng(seed + 4242);
    const base = hex('#e7cfa5');
    const m = 0.05 * Ms, j = () => (r() - 0.5) * 0.018 * Ms;
    const corners = [[m + j(), m + j()], [W - m + j(), m + j()], [W - m + j(), H - m + j()], [m + j(), H - m + j()]];
    const pts = [];
    for (let i = 0; i < 4; i++) {
      const a = corners[i], b = corners[(i + 1) % 4];
      pts.push(a);
      const segs = 1 + Math.floor(r() * 3);
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]), nx = -(b[1] - a[1]) / len, ny = (b[0] - a[0]) / len;
      for (let s = 1; s < segs; s++) {
        const t = (s + (r() - 0.5) * 0.5) / segs, k = (r() - 0.5) * 0.006 * Ms;
        pts.push([a[0] + (b[0] - a[0]) * t + nx * k, a[1] + (b[1] - a[1]) * t + ny * k]);
      }
    }
    const cut = polyMask(W, H, pts);
    const so = [0.004 * Lm, 0.007 * Lm];
    let sh = polyMask(W, H, pts.map(q => [q[0] + so[0], q[1] + so[1]]));
    sh = boxBlur(boxBlur(sh, W, H, Math.round(0.004 * Lm)), W, H, Math.round(0.004 * Lm));
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x, q = i * 4;
      const fib = fbm(x / Lm * 120, y / Lm * 900, seed + 11, 2) - 0.5;
      const mot = fbm(x / Lm * 6, y / Lm * 6, seed + 13, 3) - 0.5;
      let f = 1 + fib * 0.07 + mot * 0.08 + (hash2(x, y, seed + 17) - 0.5) * 0.06;
      if (hash2(x, y, seed + 19) < 0.0006) f *= 0.72;
      f *= 1 - 0.3 * sh[i];
      const c = cut[i];
      for (let k = 0; k < 3; k++) d[q + k] = base[k] * f * (1 - c) + src[q + k] * c;
      d[q + 3] = 255;
    }
    return out;
  }

  // ---------- registry ----------
  const P = (id, label, min, max, def, extra) => Object.assign({ id, label, min, max, def }, extra || {});
  const C = (id, label, options, def, extra) => Object.assign({ id, label, type: 'choice', options, min: 0, max: options.length - 1, def }, extra || {});
  const FILTERS = [
    { id: 'blockShift', name: 'Block Shift', refs: '09, 12, 13, 14', run: blockShift,
      description: 'Cuts rectangles out of the picture and sets them down a little way off, some lighter, some plain.',
      params: [P('size', 'Block size', 8, 120, 36), P('amount', 'How many blocks', 2, 80, 28), P('distance', 'How far they move', 1, 12, 3),
        P('only', 'Only from bright parts', 0, 95, 0), P('drift', 'Drift, down to up', -100, 100, 0),
        P('tint', 'Lighten or darken blocks', 0, 60, 15), P('flat', 'Plain blocks', 0, 60, 8)] },
    { id: 'pixelSort', name: 'Pixel Sort', refs: '18', run: pixelSort,
      description: 'Inside one area, runs of pixels along each row are sorted by brightness or dragged into streaks.',
      params: [P('low', 'Darkest pixels sorted', 0, 100, 18), P('high', 'Brightest pixels sorted', 0, 100, 82),
        P('top', 'Area top', 0, 100, 45), P('bottom', 'Area bottom', 0, 100, 100), P('width', 'Area width', 10, 100, 70),
        P('stretch', 'Dragged instead of sorted', 0, 100, 35), P('length', 'Longest streak', 10, 600, 260)] },
    { id: 'smear', name: 'Smear', refs: '10', run: smear,
      description: 'Drags one colour, usually the planting, into long streaks at one angle. Everything else stays sharp.',
      params: [P('angle', 'Direction', 0, 180, 62), P('length', 'Streak length', 10, 400, 140), P('hue', 'Colour to smear', 0, 359, 95),
        P('width', 'Colour range', 10, 180, 60), P('density', 'Streak density', 5, 100, 45), P('spill', 'Spill onto other things', 0, 100, 30)] },
    { id: 'eraseToPaper', name: 'Erase to Paper', refs: '02', run: eraseToPaper,
      description: 'Parts of the picture wear away to bare paper in blocky, ragged patches.',
      params: [P('amount', 'How much is erased', 0, 95, 45), P('block', 'Block size', 2, 40, 7), P('scale', 'Patch size', 5, 100, 45),
        P('stretch', 'Horizontal pull', 10, 80, 30), P('bright', 'Bright parts go first', 0, 100, 45), P('warmth', 'Paper warmth', 0, 100, 0)] },
    { id: 'mosaic', name: 'Mosaic', refs: '17, 05', run: mosaic,
      description: 'Breaks the picture into squares, smaller where it is busy, each filled from somewhere else in the picture. Or circles sorted light to dark.',
      params: [C('shape', 'Shape', ['Squares', 'Circles'], 0), P('smallest', 'Smallest tile', 4, 60, 10, { when: { shape: 0 } }),
        P('largest', 'Largest tile', 20, 300, 110), P('detail', 'Finer where busy', 0, 100, 55, { when: { shape: 0 } }),
        P('shuffle', 'Tiles taken from elsewhere', 0, 100, 70), P('border', 'Edge left alone', 0, 30, 8)] },
    { id: 'keepGreen', name: 'Keep Green', refs: '03, 11', run: keepGreen,
      description: 'Built things go to strong grey. Living colour stays.',
      params: [P('hue', 'Colour kept', 0, 359, 100), P('width', 'Colour range', 10, 180, 70), P('minSat', 'Least colourful kept', 0, 100, 16),
        P('soft', 'Soft edge', 0, 100, 35), P('contrast', 'Grey contrast', 0, 100, 55), P('light', 'Grey brightness', -50, 50, 0)] },
    { id: 'oneInk', name: 'One Ink', refs: '08', run: oneInk,
      description: 'One ink on tinted paper, as dots on a slanted screen or as solid shapes.',
      params: [C('mode', 'Print as', ['Dots', 'Solid'], 0), P('dot', 'Dot size', 2, 30, 6, { when: { mode: 0 } }),
        P('angle', 'Screen angle', 0, 75, 45, { when: { mode: 0 } }), P('contrast', 'Contrast', 0, 100, 50), P('light', 'Lightness', -50, 50, 0),
        C('ink', 'Ink', ['Black', 'Green'], 0), C('paper', 'Paper', ['Newsprint', 'Pale green', 'White'], 0)] },
    { id: 'fieldMarks', name: 'Field Marks', refs: '01, 12', run: fieldMarks,
      description: 'Thin survey marks in one colour: boxes around busy spots, numbers, crosshairs and scales.',
      params: [P('count', 'Boxes', 0, 40, 14), P('size', 'Box size', 20, 240, 80), P('weight', 'Line weight', 1, 5, 1),
        P('crosses', 'Crosshairs', 0, 8, 2), P('rulers', 'Scales', 0, 4, 1), C('numbers', 'Numbers', ['On', 'Off'], 0),
        C('colour', 'Mark colour', ['Yellow', 'Bright green', 'Black', 'White'], 0)] },
    { id: 'waveStrip', name: 'Wave Strip', refs: '04', run: waveStrip, extra: true,
      description: 'A band of the picture, its columns pushed up and down by a slow wave, set on white paper.',
      params: [P('top', 'Band top', 0, 100, 30), P('bottom', 'Band bottom', 0, 100, 75), P('height', 'Wave height', 0, 200, 60), P('wave', 'Wave length', 40, 800, 260)] },
    { id: 'shatter', name: 'Shatter', refs: '16', run: shatter, extra: true,
      description: 'Glass broken from one point: shards slip a little and dark cracks run between them.',
      params: [P('x', 'Impact across', 0, 100, 45), P('y', 'Impact down', 0, 100, 35), P('shards', 'Shards', 6, 60, 24),
        P('offset', 'Shard slip', 0, 60, 14), P('cracks', 'Crack weight', 10, 100, 45)] },
  ];
  const BY_ID = {};
  FILTERS.forEach(f => { BY_ID[f.id] = f; });

  function defaults(id) { const o = {}; BY_ID[id].params.forEach(q => { o[q.id] = q.def; }); return o; }
  function normalizeRecipe(rec) {
    if (!rec || typeof rec !== 'object' || !Array.isArray(rec.steps)) throw new Error('not a recipe');
    const steps = rec.steps.slice(0, 3).map(s => {
      const f = BY_ID[s && s.filter];
      if (!f) throw new Error('unknown filter');
      const params = {};
      f.params.forEach(q => {
        const v = Number(s.params && s.params[q.id]);
        params[q.id] = Number.isFinite(v) ? clamp(Math.round(v), q.min, q.max) : q.def;
      });
      return { filter: f.id, params };
    });
    const seed = Number.isFinite(Number(rec.seed)) ? (Math.abs(Math.round(Number(rec.seed))) % 1000000) : 1;
    const fin = rec.finish || {};
    return { v: 1, seed, steps, finish: { newsprint: !!fin.newsprint, grain: !!fin.grain } };
  }
  function applyRecipe(img, rec) {
    const r = normalizeRecipe(rec);
    let cur = img;
    r.steps.forEach((s, i) => { cur = BY_ID[s.filter].run(cur, s.params, r.seed * 7 + i * 1013 + 1); });
    if (r.finish.newsprint) cur = newsprint(cur, r.seed);
    if (r.finish.grain) cur = printGrain(cur, r.seed);
    if (cur === img) cur = cloneImage(img);
    return cur;
  }
  function hashImage(img) {
    let h = 0x811c9dc5;
    const d = img.data;
    for (let i = 0; i < d.length; i++) { h ^= d[i]; h = Math.imul(h, 16777619); }
    return (h >>> 0).toString(16).padStart(8, '0') + '-' + img.width + 'x' + img.height;
  }

  const step = (filter, params) => ({ filter, params: Object.assign(defaults(filter), params || {}) });
  const PRESETS = [
    { id: 'broken-clouds', name: 'Broken clouds', ref: '09', seed: 9, steps: [step('blockShift', { size: 44, amount: 42, distance: 3, only: 62, drift: -35, tint: 18, flat: 14 })] },
    { id: 'sorted-rows', name: 'Sorted rows', ref: '18', seed: 18, steps: [step('pixelSort', {})] },
    { id: 'wind-in-leaves', name: 'Wind in the leaves', ref: '10', seed: 10, steps: [step('smear', {})] },
    { id: 'worn-to-paper', name: 'Worn to paper', ref: '02', seed: 2, steps: [step('eraseToPaper', {})] },
    { id: 'garden-squares', name: 'Garden squares', ref: '17', seed: 17, steps: [step('mosaic', {})] },
    { id: 'circles-light-dark', name: 'Circles, light to dark', ref: '05', seed: 5, steps: [step('mosaic', { shape: 1, largest: 120, shuffle: 85, border: 0 })] },
    { id: 'only-living', name: 'Only the living', ref: '03', seed: 3, steps: [step('keepGreen', {})] },
    { id: 'catalog-ink', name: 'Catalog ink', ref: '08', seed: 8, steps: [step('oneInk', {})] },
    { id: 'specimen-boxes', name: 'Specimen boxes', ref: '01', seed: 1, steps: [step('fieldMarks', { colour: 3, weight: 2, rulers: 0, crosses: 0, count: 18, size: 70 })] },
    { id: 'hillside-survey', name: 'Hillside survey', ref: '12', seed: 12, steps: [step('blockShift', { size: 70, amount: 22, distance: 2, tint: 30, flat: 0 }), step('fieldMarks', { count: 4, size: 110, crosses: 3, rulers: 1 })] },
    { id: 'green-plate', name: 'Green plate on newsprint', ref: '11', seed: 11, finish: { newsprint: true, grain: true }, steps: [step('keepGreen', {}), step('blockShift', { only: 60, amount: 18 })] },
    { id: 'wave-strip', name: 'Wave strip', ref: '04', seed: 4, steps: [step('waveStrip', {})] },
    { id: 'shatter', name: 'Shatter', ref: '16', seed: 16, steps: [step('shatter', {})] },
  ].map(p => ({ id: p.id, name: p.name, ref: p.ref, recipe: normalizeRecipe({ seed: p.seed, steps: p.steps, finish: p.finish }) }));

  const api = { FILTERS, PRESETS, BY_ID, defaults, normalizeRecipe, applyRecipe, hashImage, makeImage, newsprint, printGrain, rng };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root) root.BowerFilters = api;
})(typeof window !== 'undefined' ? window : (typeof globalThis !== 'undefined' ? globalThis : this));
