// Echinacea pallida, pale purple coneflower.
// A low rosette of narrow arching leaves; stiff, nearly leafless stems; on each a domed cone, dark red-brown under
// orange-tipped bristles set in spirals, ringed by long, narrow, pale petals that hang straight down and flutter.
// After flowering the petals shrivel and drop, and the cone stands blackish on its stem all winter.
import { DEG, GOLDEN, PROFILE, across, add, arc, arcAbove, bez, bezTan, lerp, line, mul, ramp, rng, type Grown, type Inst, type PlantRef, type Species, type V3 } from '../strand.ts';
import { flutterSeed } from '../wind.ts';

export const NUMBERS = {
  basis:
    "Provisional. Plant figures are the designer's, from general horticultural descriptions of Echinacea pallida, " +
    'unchecked and not measured. Figures marked (drawing) are this sketch\'s own choices for how it is drawn.',
  leaves: [8, 15] as const,
  leafLength: [0.1, 0.25] as const, // m
  leafWidth: [0.01, 0.03] as const, // m
  stems: [3, 8] as const,
  stemHeight: [0.6, 1.0] as const, // m
  stemWidth: 0.0045, // m (drawing)
  coneWidth: [0.025, 0.04] as const, // m across
  coneHeightShare: 0.55, // dome height as a share of its width (drawing)
  rays: [12, 20] as const,
  rayLength: [0.04, 0.09] as const, // m
  rayWidth: [0.003, 0.006] as const, // m
  bristles: 270, // per cone (drawing)
};

const N = NUMBERS;

export const echinacea: Species = {
  name: 'Pale purple coneflower',
  latin: 'Echinacea pallida',
  groups: {
    leaves: {
      shape: 'ribbon',
      look: {
        palBase: [[0.21, 0.31, 0.13], [0.28, 0.32, 0.14], [0.36, 0.27, 0.14], [0.27, 0.2, 0.13]],
        palTip: [[0.36, 0.46, 0.22], [0.4, 0.42, 0.19], [0.46, 0.34, 0.18], [0.33, 0.24, 0.15]],
        tipRange: [0, 1],
        lenByStage: [1, 1, 0.95, 0.85],
        widByStage: [1, 1, 0.8, 0.55],
        jitter: 0.3,
        aoHeight: 0.15,
        aoMin: 0.45,
        veins: 0.03,
        midrib: 0.18,
        light: { wrap: 0.3, through: 0.6, throughTint: [1.05, 1.15, 0.55], scatter: 0.8, scatterPow: 6, held: 0.35, roughness: 0.6, gloss: 0.2 },
        doubleSided: true,
        castShadow: true,
      },
    },
    stems: {
      shape: 'tube',
      look: {
        palBase: [[0.27, 0.35, 0.16], [0.33, 0.3, 0.17], [0.19, 0.14, 0.1], [0.14, 0.1, 0.08]],
        palTip: [[0.36, 0.3, 0.24], [0.3, 0.24, 0.16], [0.15, 0.11, 0.08], [0.11, 0.08, 0.06]],
        tipRange: [0.6, 1],
        lenByStage: [1, 1, 1, 1],
        widByStage: [1, 1, 0.95, 0.9],
        jitter: 0.2,
        aoHeight: 0.25,
        aoMin: 0.45,
        veins: 0,
        midrib: 0,
        light: { wrap: 0.25, through: 0.3, throughTint: [1, 1, 0.8], scatter: 0.4, scatterPow: 6, held: 0.2, roughness: 0.55, gloss: 0.3 },
        doubleSided: false,
        castShadow: true,
      },
    },
    rays: {
      shape: 'ribbon',
      look: {
        palBase: [[0.68, 0.4, 0.56], [0.7, 0.42, 0.58], [0.5, 0.36, 0.38], [0.36, 0.26, 0.22]],
        palTip: [[0.93, 0.78, 0.89], [0.94, 0.8, 0.9], [0.62, 0.52, 0.48], [0.42, 0.32, 0.26]],
        tipRange: [0.0, 0.85],
        lenByStage: [0.5, 1, 0.8, 0.6],
        widByStage: [0.75, 1, 0.45, 0.3],
        jitter: 0.12,
        aoHeight: 0.3,
        aoMin: 0.8,
        veins: 0.12,
        midrib: 0.05,
        light: { wrap: 0.45, through: 1.15, throughTint: [1.05, 0.95, 1.0], scatter: 2.0, scatterPow: 5, held: 0.6, roughness: 0.85, gloss: 0 },
        doubleSided: true,
        castShadow: true,
      },
    },
    cones: {
      shape: 'dome',
      look: {
        palBase: [[0.24, 0.24, 0.12], [0.24, 0.2, 0.1], [0.12, 0.08, 0.05], [0.07, 0.05, 0.04]],
        palTip: [[0.44, 0.2, 0.09], [0.3, 0.14, 0.08], [0.13, 0.08, 0.06], [0.08, 0.06, 0.05]],
        tipRange: [0.12, 0.3],
        lenByStage: [1, 1, 1, 1],
        widByStage: [1, 1, 0.95, 0.92],
        jitter: 0.2,
        aoHeight: 0.3,
        aoMin: 1,
        veins: 0,
        midrib: 0,
        light: { wrap: 0.2, through: 0.0, throughTint: [1, 1, 1], scatter: 0, scatterPow: 6, held: 0, roughness: 0.75, gloss: 0.15 },
        doubleSided: false,
        castShadow: true,
      },
    },
    bristles: {
      shape: 'haze',
      look: {
        palBase: [[0.3, 0.1, 0.05], [0.26, 0.1, 0.06], [0.13, 0.08, 0.06], [0.08, 0.06, 0.05]],
        palTip: [[0.92, 0.5, 0.12], [0.55, 0.27, 0.1], [0.2, 0.13, 0.08], [0.12, 0.09, 0.07]],
        tipRange: [0.25, 0.95],
        lenByStage: [1, 1, 0.9, 0.85],
        widByStage: [1, 1, 1, 1],
        jitter: 0.15,
        aoHeight: 0.3,
        aoMin: 1,
        veins: 0,
        midrib: 0.1,
        light: { wrap: 0.35, through: 0.6, throughTint: [1.1, 0.9, 0.6], scatter: 1.0, scatterPow: 5, held: 0.3, roughness: 0.6, gloss: 0.1 },
        doubleSided: true,
        castShadow: false,
      },
    },
  },
  season(m) {
    const cone = ramp(m, [[6, 0], [8, 1], [10, 2], [13, 3]]);
    return {
      leaves: { stage: ramp(m, [[6, 0], [9, 1], [11, 2], [13, 3]]), drop: ramp(m, [[11.5, 0], [14, 0.55]]) },
      stems: { stage: ramp(m, [[6, 0], [8.5, 1], [10.5, 2], [13, 3]]), drop: 0 },
      rays: { stage: ramp(m, [[6, 0], [6.6, 1], [7.7, 1], [8.3, 2], [9, 3]]), drop: ramp(m, [[7.8, 0], [8.8, 1]]) },
      cones: { stage: cone, drop: 0 },
      bristles: { stage: cone, drop: 0 },
    };
  },
  grow(seed: number, root: V3, push: (group: string, inst: Inst) => void): Grown {
    const r = rng(seed);
    const vigour = 0.88 + 0.24 * r();
    const plant: PlantRef = { root, phase: r() * 6.283, height: lerp(N.stemHeight, 0.5) * vigour, flex: 0.05, sway: 2.0 + 0.6 * r() };
    const tint = (k: number): [number, number, number] => {
      const v = 1 - k + 2 * k * r();
      return [v * (0.95 + 0.1 * r()), v * (0.96 + 0.08 * r()), v * (0.93 + 0.14 * r())];
    };

    // the rosette
    const nLeaves = Math.round(lerp(N.leaves, r()));
    const a0 = r() * 6.283;
    for (let i = 0; i < nLeaves; i++) {
      const a = a0 + i * GOLDEN + (r() - 0.5) * 0.4;
      const at: V3 = [root[0] + Math.cos(a) * 0.02, root[1], root[2] + Math.sin(a) * 0.02];
      const heading = a + (r() - 0.5) * 0.3;
      push('leaves', {
        c: arcAbove({ root: at, heading, elev: (55 + 28 * r()) * DEG, length: lerp(N.leafLength, 0.3 + 0.7 * r()) * vigour, bend: (60 + 60 * r()) * DEG, bendPow: 1.3 + 0.5 * r(), lateral: (r() - 0.5) * 0.6 }, root[1] + 0.01),
        seed: flutterSeed(8 + 4 * r(), r()), width: lerp(N.leafWidth, 0.2 + r() * 0.6), amp: 0.01 + 0.01 * r(), twist: (r() - 0.5) * 1.0,
        profile: PROFILE.lance, fold: 0.1 + 0.06 * r(), interior: 0.6, side: heading + Math.PI / 2, tint: tint(0.12), jitter: r() * 2 - 1, drop: 0.05 + 0.9 * r(), lag: 0, plant,
      });
    }

    // stems, each with its head
    const heads: V3[] = [];
    let top = 0;
    const nStems = Math.round(lerp(N.stems, r()));
    for (let i = 0; i < nStems; i++) {
      const a = r() * 6.283;
      const at: V3 = [root[0] + Math.cos(a) * 0.04 * r(), root[1], root[2] + Math.sin(a) * 0.04 * r()];
      const H = lerp(N.stemHeight, r()) * vigour;
      const c = arc({ root: at, heading: a, elev: (90 - 6 - 13 * r()) * DEG, length: H, bend: (r() - 0.6) * 16 * DEG, bendPow: 1.4, lateral: (r() - 0.5) * 0.8 });
      const sSeed = flutterSeed(5 + 2.5 * r(), r());
      const sAmp = 0.03 + 0.03 * r();
      const jit = r() * 2 - 1;
      push('stems', { c, seed: sSeed, width: N.stemWidth * (0.85 + 0.3 * r()), amp: sAmp, twist: 0, profile: PROFILE.stem, fold: 0, interior: 0.3, side: a, tint: tint(0.08), jitter: jit, drop: 2, lag: 0, plant });

      const tip = c[3];
      top = Math.max(top, tip[1] - root[1]);
      heads.push(tip);
      const T = bezTan(c, 1);
      const ride = { h: tip[1] - root[1], seedP: sSeed, ampP: sAmp, sP: 1 };
      const D = lerp(N.coneWidth, r());
      const Hc = D * N.coneHeightShare;
      const below = D * 0.22;
      const base = add(tip, mul(T, -below));
      const Ltot = below + Hc;
      push('cones', { c: line(base, add(tip, mul(T, Hc))), seed: sSeed, width: D, amp: 0, twist: 0, profile: PROFILE.dome, fold: 0, interior: 0, side: a, tint: tint(0.1), jitter: jit, drop: 2, lag: 0, plant, ride });

      // bristles in spirals over the dome (phyllotaxis): the same dome the shader draws (profile 5)
      const [u, w] = across(T);
      const R = D / 2;
      for (let k = 0; k < N.bristles; k++) {
        const f = (k + 0.5) / N.bristles;
        const rho = Math.sqrt(f) * 0.97;
        const s = 0.3 + 0.7 * Math.sqrt(1 - rho * rho);
        const phi = k * GOLDEN;
        const radial = add(mul(u, Math.cos(phi)), mul(w, Math.sin(phi)));
        const p = add(add(base, mul(T, s * Ltot)), mul(radial, R * rho));
        const n = add(mul(radial, rho / R), mul(T, Math.sqrt(1 - rho * rho) / (0.7 * Ltot)));
        const nl = Math.hypot(n[0], n[1], n[2]);
        const axis = mul(n, (0.003 + 0.0012 * r()) / nl);
        push('bristles', { c: [p, axis, [0, 0, 0], [0, 0, 0]], seed: sSeed, width: 0.0013, amp: 0, twist: 0, profile: 0, fold: 0, interior: 0, side: 0, tint: tint(0.1), jitter: jit, drop: 2, lag: 0, plant, ride });
      }

      // the rays, hanging from under the rim of the cone
      const nRays = Math.round(lerp(N.rays, r()));
      const ring = add(tip, mul(T, D * 0.0));
      const rot = r() * 6.283;
      for (let k = 0; k < nRays; k++) {
        const az = rot + (k / nRays) * 6.283 + (r() - 0.5) * 0.18;
        const at2 = add(ring, [Math.cos(az) * R * 0.85, 0, Math.sin(az) * R * 0.85]);
        push('rays', {
          c: arc({ root: at2, heading: az, elev: -(12 + 30 * r()) * DEG, length: lerp(N.rayLength, r()), bend: (35 + 40 * r()) * DEG, bendPow: 0.8 + 0.5 * r(), lateral: (r() - 0.5) * 1.1 }),
          seed: flutterSeed(10 + 5 * r(), r()), width: lerp(N.rayWidth, r()), amp: 0.01 + 0.012 * r(), twist: (r() - 0.5) * 2.2,
          profile: PROFILE.petal, fold: 0.04 + 0.05 * r(), interior: 0, side: az + Math.PI / 2, tint: tint(0.08), jitter: jit + (r() - 0.5) * 0.5,
          drop: 0.03 + 0.94 * r(), lag: 0, plant, ride,
        });
      }

      // one or two small leaves low on the stem
      if (r() < 0.6) {
        const s = 0.12 + 0.15 * r();
        const p = bez(c, s);
        const h = a + (r() - 0.5) * 3;
        push('leaves', {
          c: arc({ root: p, heading: h, elev: (40 + 20 * r()) * DEG, length: 0.06 + 0.06 * r(), bend: 50 * DEG, bendPow: 1.2 }),
          seed: flutterSeed(9, r()), width: 0.008, amp: 0.008, twist: 0.3, profile: PROFILE.lance, fold: 0.12, interior: 0.2, side: h + Math.PI / 2,
          tint: tint(0.1), jitter: jit, drop: 2, lag: 0, plant, ride: { h: p[1] - root[1], seedP: sSeed, ampP: sAmp, sP: s },
        });
      }
    }
    return { height: top, heads };
  },
};
