// Veronicastrum virginicum, Culver's root (a lilac form such as 'Fascination').
// Upright stems ringed with whorls of narrow leaves held out flat; at the top a candelabra of slender spires, a
// central one and several from the upper whorls, each tapering to a fine, gently curved tip and covered in tiny lilac
// florets that open from the base upward. Then brown seed spires that stand through winter.
import { DEG, GOLDEN, PROFILE, across, add, arc, bez, bezTan, lerp, mul, ramp, rng, type Grown, type Inst, type PlantRef, type Species, type V3 } from '../strand.ts';
import { flutterSeed } from '../wind.ts';

export const NUMBERS = {
  basis:
    "Provisional. Plant figures are the designer's, from general horticultural descriptions of Veronicastrum " +
    "virginicum (lilac forms such as 'Fascination'), unchecked and not measured. Figures marked (drawing) are this " +
    "sketch's own choices for how it is drawn.",
  stems: [5, 10] as const,
  stemHeight: [1.2, 1.8] as const, // m, to the top of the central spire
  stemWidth: 0.005, // m (drawing)
  nodeSpacing: [0.08, 0.12] as const, // m
  firstNode: 0.15, // m above the ground (drawing)
  whorl: [3, 7] as const, // leaves at a node
  leafLength: [0.08, 0.15] as const, // m
  leafWidth: [0.015, 0.03] as const, // m
  centralSpire: [0.15, 0.25] as const, // m
  sideSpires: [4, 8] as const,
  sideSpire: [0.08, 0.15] as const, // m
  spireWidth: 0.0075, // m: the spire's body; florets stand out from it to about 1 cm across (drawing)
  floretsPerMetre: 1900, // of spire (drawing: fewer and larger than life)
  floretLength: [0.0045, 0.0065] as const, // m (drawing)
  floretWidth: 0.0034, // m (drawing)
};

const N = NUMBERS;

const FLORET_PAL = {
  palBase: [[0.44, 0.48, 0.36], [0.62, 0.52, 0.78], [0.47, 0.39, 0.33], [0.27, 0.2, 0.15]] as const,
  palTip: [[0.58, 0.52, 0.62], [0.86, 0.78, 0.95], [0.54, 0.44, 0.34], [0.32, 0.24, 0.17]] as const,
};

export const veronicastrum: Species = {
  name: "Culver's root",
  latin: 'Veronicastrum virginicum (lilac form)',
  groups: {
    leaves: {
      shape: 'ribbon',
      look: {
        palBase: [[0.17, 0.26, 0.11], [0.24, 0.3, 0.12], [0.5, 0.42, 0.18], [0.35, 0.26, 0.15]],
        palTip: [[0.26, 0.37, 0.16], [0.32, 0.38, 0.15], [0.6, 0.5, 0.22], [0.4, 0.3, 0.17]],
        tipRange: [0, 1],
        lenByStage: [1, 1, 0.95, 0.8],
        widByStage: [1, 1, 0.85, 0.6],
        jitter: 0.3,
        aoHeight: 0.6,
        aoMin: 0.45,
        veins: 0.03,
        midrib: 0.2,
        light: { wrap: 0.3, through: 0.75, throughTint: [1.05, 1.15, 0.55], scatter: 1.0, scatterPow: 6, held: 0.4, roughness: 0.55, gloss: 0.25 },
        doubleSided: true,
        castShadow: true,
      },
    },
    stems: {
      shape: 'tube',
      look: {
        palBase: [[0.26, 0.3, 0.16], [0.3, 0.3, 0.16], [0.36, 0.28, 0.18], [0.24, 0.17, 0.12]],
        palTip: [[0.3, 0.36, 0.18], [0.34, 0.33, 0.18], [0.36, 0.28, 0.18], [0.26, 0.19, 0.13]],
        tipRange: [0, 1],
        lenByStage: [1, 1, 1, 1],
        widByStage: [1, 1, 1, 0.95],
        jitter: 0.2,
        aoHeight: 0.6,
        aoMin: 0.45,
        veins: 0,
        midrib: 0,
        light: { wrap: 0.25, through: 0.3, throughTint: [1, 1, 0.8], scatter: 0.4, scatterPow: 6, held: 0.2, roughness: 0.55, gloss: 0.3 },
        doubleSided: false,
        castShadow: true,
      },
    },
    spires: {
      shape: 'spire',
      look: {
        ...FLORET_PAL,
        tipRange: [0.0, 1.0],
        lenByStage: [1, 1, 1, 1],
        widByStage: [0.8, 1, 0.95, 0.9],
        jitter: 0.1,
        aoHeight: 0.6,
        aoMin: 1,
        veins: 0,
        midrib: 0,
        light: { wrap: 0.35, through: 0.6, throughTint: [1, 0.95, 1.05], scatter: 1.0, scatterPow: 5, held: 0.4, roughness: 0.8, gloss: 0 },
        doubleSided: false,
        castShadow: true,
      },
    },
    florets: {
      shape: 'haze',
      look: {
        ...FLORET_PAL,
        tipRange: [0.2, 1.0],
        lenByStage: [0.5, 1, 0.75, 0.6],
        widByStage: [1, 1, 1, 1],
        jitter: 0.12,
        aoHeight: 0.6,
        aoMin: 1,
        veins: 0,
        midrib: 0.12,
        light: { wrap: 0.45, through: 1.0, throughTint: [1.0, 0.95, 1.08], scatter: 1.8, scatterPow: 4, held: 0.6, roughness: 0.85, gloss: 0 },
        doubleSided: true,
        castShadow: true,
      },
    },
  },
  season(m) {
    // florets: buds in June, opening up the spires through July and August, brown seed from September
    const fl = ramp(m, [[6, 0], [7, 1], [8, 1.9], [9, 2.6], [10.5, 3.2], [14, 4.2]]);
    return {
      leaves: { stage: ramp(m, [[6, 0], [9, 1], [10.5, 2], [12, 3]]), drop: ramp(m, [[10.3, 0], [11.6, 1]]) },
      stems: { stage: ramp(m, [[6, 0], [9, 1], [10.5, 2], [13, 3]]), drop: 0 },
      spires: { stage: fl, drop: 0 },
      florets: { stage: fl, drop: 0 },
    };
  },
  grow(seed: number, root: V3, push: (group: string, inst: Inst) => void): Grown {
    const r = rng(seed);
    const vigour = 0.88 + 0.24 * r();
    const plant: PlantRef = { root, phase: r() * 6.283, height: lerp(N.stemHeight, 0.5) * vigour, flex: 0.07, sway: 1.6 + 0.5 * r() };
    const tint = (k: number): [number, number, number] => {
      const v = 1 - k + 2 * k * r();
      return [v * (0.95 + 0.1 * r()), v * (0.96 + 0.08 * r()), v * (0.93 + 0.14 * r())];
    };
    const heads: V3[] = [];
    let top = 0;

    const florets = (sc: readonly [V3, V3, V3, V3], len: number, spSeed: number, spAmp: number, ride: { h: number; seedP: number; ampP: number; sP: number }, lag0: number, jit: number): void => {
      const n = Math.round(len * N.floretsPerMetre);
      const phase = r() * 6.283;
      for (let k = 0; k < n; k++) {
        const x = 0.02 + 0.96 * ((k + r() * 0.8) / n);
        const p = bez(sc, x);
        const t = bezTan(sc, x);
        const [u, w] = across(t);
        const phi = phase + k * GOLDEN;
        const radial = add(mul(u, Math.cos(phi)), mul(w, Math.sin(phi)));
        const rad = N.spireWidth * 0.5 * Math.pow(Math.max(1 - x, 0), 0.65) * 0.8;
        const at = add(p, mul(radial, rad));
        const axis = mul(add(mul(radial, 0.85), mul(t, 0.55)), lerp(N.floretLength, r()) * (1 - 0.35 * x));
        push('florets', {
          c: [at, axis, [0, 0, 0], [0, 0, 0]], seed: spSeed, width: N.floretWidth * (1 - 0.3 * x) * (0.85 + 0.3 * r()), amp: 0, twist: 0, profile: 0, fold: 0,
          interior: 0, side: 0, tint: tint(0.08), jitter: jit + (r() - 0.5) * 0.3, drop: 2, lag: lag0 + x * 1.1, plant,
          ride: { h: ride.h, seedP: spSeed, ampP: spAmp, sP: x, seedG: ride.seedP, ampG: ride.ampP, sG: ride.sP },
        });
      }
    };

    const nStems = Math.round(lerp(N.stems, r()));
    for (let i = 0; i < nStems; i++) {
      const a = r() * 6.283;
      const out = Math.sqrt(r());
      const at: V3 = [root[0] + Math.cos(a) * 0.13 * out, root[1], root[2] + Math.sin(a) * 0.13 * out];
      const total = lerp(N.stemHeight, r()) * vigour;
      const central = lerp(N.centralSpire, r());
      const H = total - central;
      const c = arc({ root: at, heading: a, elev: (90 - 3 - 9 * out - 3 * r()) * DEG, length: H, bend: (r() - 0.35) * 8 * DEG, bendPow: 1.5, lateral: (r() - 0.5) * 0.4 });
      const sSeed = flutterSeed(4.5 + 2 * r(), r());
      const sAmp = 0.02 + 0.025 * r();
      const jit = r() * 2 - 1;
      push('stems', { c, seed: sSeed, width: N.stemWidth * (0.85 + 0.3 * r()), amp: sAmp, twist: 0, profile: PROFILE.stem, fold: 0, interior: 0.3, side: a, tint: tint(0.08), jitter: jit, drop: 2, lag: 0, plant });

      // whorls of leaves held out flat, each whorl turned from the last
      const nodes: number[] = [];
      for (let l = N.firstNode + r() * 0.05; l < H - 0.04; l += lerp(N.nodeSpacing, r())) nodes.push(l / H);
      let turn = r() * 6.283;
      nodes.forEach((s, ni) => {
        const p = bez(c, s);
        const along = ni / Math.max(1, nodes.length - 1);
        const n = Math.max(N.whorl[0], Math.min(N.whorl[1], Math.round(4.6 + (r() + r() - 1) * 1.6)));
        turn += Math.PI / n;
        const size = 0.65 + 0.35 * Math.sin(Math.PI * Math.min(1, 0.25 + along * 0.85));
        for (let k = 0; k < n; k++) {
          const az = turn + (k / n) * 6.283 + (r() - 0.5) * 0.25;
          const off: V3 = [Math.cos(az) * 0.003, 0, Math.sin(az) * 0.003];
          push('leaves', {
            c: arc({ root: add(p, off), heading: az, elev: (14 - 16 * along + (r() - 0.5) * 14) * DEG, length: lerp(N.leafLength, r()) * size, bend: (22 + 26 * r()) * DEG, bendPow: 1.7, lateral: (r() - 0.5) * 0.4 }),
            seed: flutterSeed(8 + 4 * r(), r()), width: lerp(N.leafWidth, r()) * (0.75 + 0.25 * size), amp: 0.008 + 0.008 * r(), twist: (r() - 0.5) * 0.7,
            profile: PROFILE.lance, fold: 0.1 + 0.05 * r(), interior: 0.2 * (1 - along), side: az + Math.PI / 2, tint: tint(0.1), jitter: jit + (r() - 0.5) * 0.6,
            drop: 0.03 + 0.94 * r(), lag: 0, plant, ride: { h: p[1] - root[1], seedP: sSeed, ampP: sAmp, sP: s },
          });
        }
      });

      // the candelabra: the central spire, and side spires from the upper whorls
      const tip = c[3];
      const T = bezTan(c, 1);
      const az0 = Math.atan2(T[2], T[0]);
      const cRide = { h: tip[1] - root[1], seedP: sSeed, ampP: sAmp, sP: 1 };
      const cc = arc({ root: tip, heading: az0 + (r() - 0.5) * 2, elev: Math.min(89.5, 90 - Math.acos(Math.min(1, T[1])) / DEG) * DEG, length: central, bend: (4 + 14 * r()) * DEG, bendPow: 2.2, lateral: (r() - 0.5) * 0.6 });
      const cSeed = flutterSeed(6 + 3 * r(), r());
      const cAmp = 0.012 + 0.012 * r();
      push('spires', { c: cc, seed: cSeed, width: N.spireWidth, amp: cAmp, twist: 0, profile: PROFILE.spire, fold: 0, interior: 0, side: a, tint: tint(0.06), jitter: jit, drop: 2, lag: 0.5, plant, ride: cRide });
      florets(cc, central, cSeed, cAmp, cRide, 0, jit);
      top = Math.max(top, cc[3][1] - root[1]);
      heads.push(bez(cc, 0.5));

      const nSide = Math.round(lerp(N.sideSpires, r()));
      const upper = nodes.slice(-2);
      for (let k = 0; k < nSide; k++) {
        const s = upper.length ? upper[k % upper.length]! : 0.95;
        const p = bez(c, s);
        const az = turn + (k / nSide) * 6.283 + (r() - 0.5) * 0.5;
        const len = lerp(N.sideSpire, r()) * (s > 0.97 ? 1 : 0.9);
        const sc = arc({ root: p, heading: az, elev: (34 + 26 * r()) * DEG, length: len, bend: -(30 + 30 * r()) * DEG, bendPow: 0.55, lateral: (r() - 0.5) * 0.5 });
        const spSeed = flutterSeed(6 + 3 * r(), r());
        const spAmp = 0.01 + 0.01 * r();
        const sRide = { h: p[1] - root[1], seedP: sSeed, ampP: sAmp, sP: s };
        push('spires', { c: sc, seed: spSeed, width: N.spireWidth * 0.85, amp: spAmp, twist: 0, profile: PROFILE.spire, fold: 0, interior: 0, side: az, tint: tint(0.06), jitter: jit, drop: 2, lag: 0.7, plant, ride: sRide });
        florets(sc, len, spSeed, spAmp, sRide, 0.2, jit);
      }
    }
    return { height: top, heads };
  },
};
