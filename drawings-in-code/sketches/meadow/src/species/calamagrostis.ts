// Calamagrostis × acutiflora 'Karl Foerster', feather reed grass.
// A fountain of arching blades low down, and through it a sheaf of strictly upright culms, each topped by a narrow
// feathery panicle: loose and purplish-bronze in June, a tight buff-gold wand from July, pale straw all winter.
import { DEG, PROFILE, across, add, arc, arcAbove, bez, bezTan, lerp, mul, ramp, rng, type Grown, type Inst, type PlantRef, type Species, type V3 } from '../strand.ts';
import { flutterSeed } from '../wind.ts';

export const NUMBERS = {
  basis:
    "Provisional. Plant figures are the designer's, from general horticultural descriptions of 'Karl Foerster', " +
    'unchecked and not measured. Figures marked (drawing) are this sketch\'s own choices for how it is drawn.',
  clumpBase: [0.35, 0.5] as const, // m across at the base
  blades: [150, 250] as const,
  bladeLength: [0.6, 0.9] as const, // m
  bladeWidth: [0.006, 0.012] as const, // m
  culms: [30, 60] as const,
  culmHeight: [1.5, 1.8] as const, // m, to the panicle tip
  culmWidth: 0.0032, // m (drawing)
  culmLeaves: [1, 2] as const, // short leaves low on a culm (drawing)
  panicleLength: [0.2, 0.3] as const, // m
  panicleWidthOpen: [0.06, 0.08] as const, // m, June
  panicleWidthClosed: [0.02, 0.04] as const, // m, from July
  spikeletsPerPanicle: 280, // (drawing: fewer and larger than life, each a soft spindle)
  spikeletLength: [0.0065, 0.0095] as const, // m (drawing)
  spikeletWidth: 0.002, // m (drawing)
};

const N = NUMBERS;

export const calamagrostis: Species = {
  name: 'Feather reed grass',
  latin: "Calamagrostis × acutiflora 'Karl Foerster'",
  groups: {
    blades: {
      shape: 'ribbon',
      look: {
        palBase: [[0.2, 0.3, 0.11], [0.25, 0.33, 0.13], [0.52, 0.44, 0.26], [0.5, 0.44, 0.32]],
        palTip: [[0.44, 0.53, 0.25], [0.62, 0.6, 0.32], [0.8, 0.7, 0.46], [0.82, 0.76, 0.6]],
        tipRange: [0.0, 1.0],
        lenByStage: [1, 1, 0.98, 0.94],
        widByStage: [1, 1, 0.85, 0.7],
        jitter: 0.25,
        aoHeight: 0.4,
        aoMin: 0.35,
        veins: 0.05,
        midrib: 0.12,
        light: { wrap: 0.35, through: 0.9, throughTint: [1.1, 1.15, 0.55], scatter: 1.4, scatterPow: 6, held: 0.45, roughness: 0.5, gloss: 0.35 },
        doubleSided: true,
        castShadow: true,
      },
    },
    culms: {
      shape: 'tube',
      look: {
        palBase: [[0.33, 0.42, 0.2], [0.52, 0.5, 0.28], [0.72, 0.6, 0.38], [0.74, 0.66, 0.5]],
        palTip: [[0.46, 0.32, 0.3], [0.66, 0.52, 0.3], [0.76, 0.64, 0.42], [0.8, 0.72, 0.56]],
        tipRange: [0.82, 0.9],
        lenByStage: [1, 1, 1, 1],
        widByStage: [1, 1, 1, 0.95],
        jitter: 0.15,
        aoHeight: 0.5,
        aoMin: 0.35,
        veins: 0,
        midrib: 0,
        light: { wrap: 0.3, through: 0.5, throughTint: [1.1, 1.1, 0.7], scatter: 1.0, scatterPow: 6, held: 0.3, roughness: 0.45, gloss: 0.4 },
        doubleSided: false,
        castShadow: true,
      },
    },
    panicles: {
      shape: 'haze',
      look: {
        palBase: [[0.4, 0.25, 0.34], [0.6, 0.45, 0.24], [0.72, 0.6, 0.38], [0.76, 0.68, 0.52]],
        palTip: [[0.56, 0.4, 0.5], [0.78, 0.62, 0.36], [0.84, 0.72, 0.5], [0.86, 0.8, 0.66]],
        tipRange: [0.2, 1.0],
        lenByStage: [1, 1, 0.95, 0.85],
        widByStage: [1, 0.36, 0.34, 0.32],
        jitter: 0.12,
        aoHeight: 0.4,
        aoMin: 0.6,
        veins: 0,
        midrib: 0.15,
        light: { wrap: 0.45, through: 0.85, throughTint: [1.1, 1.0, 0.8], scatter: 1.15, scatterPow: 5, held: 0.6, roughness: 0.8, gloss: 0 },
        doubleSided: true,
        castShadow: true,
      },
    },
  },
  season(m) {
    const flowers = ramp(m, [[6, 0], [7.1, 1], [9.5, 2], [13, 3]]);
    return {
      blades: { stage: ramp(m, [[6, 0], [8.5, 0.3], [10, 1], [11.2, 2], [13, 3]]), drop: 0 },
      culms: { stage: flowers, drop: 0 },
      panicles: { stage: flowers, drop: 0 },
    };
  },
  grow(seed: number, root: V3, push: (group: string, inst: Inst) => void): Grown {
    const r = rng(seed);
    const vigour = 0.9 + 0.2 * r();
    const plant: PlantRef = { root, phase: r() * 6.283, height: lerp(N.culmHeight, 0.5) * vigour, flex: 0.11, sway: 1.5 + 0.5 * r() };
    const clumpR = (lerp(N.clumpBase, r()) / 2) * vigour;
    const tint = (k: number): [number, number, number] => {
      const v = 1 - k + 2 * k * r();
      return [v * (0.95 + 0.1 * r()), v, v * (0.9 + 0.18 * r())];
    };

    // the fountain of leaves
    const nBlades = Math.round(lerp(N.blades, r()));
    for (let i = 0; i < nBlades; i++) {
      const out = Math.sqrt(r());
      const a = r() * Math.PI * 2;
      const at: V3 = [root[0] + Math.cos(a) * clumpR * out * 0.85, root[1], root[2] + Math.sin(a) * clumpR * out * 0.85];
      const heading = a + (r() - 0.5) * 1.1;
      const L = lerp(N.bladeLength, r()) * (1 - 0.2 * out * r()) * vigour;
      const c = arcAbove({
        root: at,
        heading,
        elev: (84 - 30 * out + (r() - 0.5) * 16) * DEG,
        length: L,
        bend: (35 + 105 * Math.pow(r(), 1.2) + 30 * out) * DEG,
        bendPow: 1.3 + r() * 0.9,
        lateral: (r() - 0.5) * 0.7,
      }, root[1] + 0.015);
      push('blades', {
        c, seed: flutterSeed(9 + 6 * r(), r()), width: lerp(N.bladeWidth, r()), amp: 0.025 + 0.05 * r(),
        twist: (r() - 0.5) * 1.8, profile: PROFILE.blade, fold: 0.06 + 0.08 * r(), interior: 1 - out, side: heading + Math.PI / 2,
        tint: tint(0.13), jitter: r() * 2 - 1, drop: 2, lag: 0, plant,
      });
    }

    // the culms, each with a leaf or two low down and a panicle at its top
    const nCulms = Math.round(lerp(N.culms, r()));
    let top = 0;
    for (let i = 0; i < nCulms; i++) {
      const out = Math.sqrt(r());
      const a = r() * Math.PI * 2;
      const at: V3 = [root[0] + Math.cos(a) * clumpR * out * 0.5, root[1], root[2] + Math.sin(a) * clumpR * out * 0.5];
      const H = lerp(N.culmHeight, r()) * vigour;
      const c = arc({ root: at, heading: a + (r() - 0.5) * 0.4, elev: (90 - 2 - 5.5 * out - 2 * r()) * DEG, length: H, bend: (r() - 0.35) * 5 * DEG, bendPow: 1.6, lateral: (r() - 0.5) * 0.3 });
      top = Math.max(top, c[3][1] - root[1]);
      const cSeed = flutterSeed(4.2 + 2.2 * r(), r());
      const cAmp = 0.025 + 0.035 * r();
      const jit = r() * 2 - 1;
      push('culms', { c, seed: cSeed, width: N.culmWidth * (0.85 + 0.3 * r()), amp: cAmp, twist: 0, profile: PROFILE.stem, fold: 0, interior: 1 - out, side: a, tint: tint(0.08), jitter: jit, drop: 2, lag: 0, plant });

      const nLeaves = Math.round(lerp(N.culmLeaves, r()));
      for (let k = 0; k < nLeaves; k++) {
        const s = 0.1 + 0.22 * r();
        const p = bez(c, s);
        const h = a + (r() - 0.5) * 2.2;
        push('blades', {
          c: arcAbove({ root: p, heading: h, elev: (58 + 14 * r()) * DEG, length: 0.18 + 0.15 * r(), bend: (30 + 40 * r()) * DEG, bendPow: 1.4, lateral: (r() - 0.5) * 0.4 }, root[1] + 0.02),
          seed: flutterSeed(10 + 4 * r(), r()), width: 0.005 + 0.003 * r(), amp: 0.02, twist: (r() - 0.5) * 1.2, profile: PROFILE.culmLeaf,
          fold: 0.1, interior: 0.5, side: h + Math.PI / 2, tint: tint(0.12), jitter: jit, drop: 2, lag: 0, plant,
          ride: { h: p[1] - root[1], seedP: cSeed, ampP: cAmp, sP: s },
        });
      }

      // the panicle: spikelets set about the top of the culm, spread when open, gathered in when closed
      const pl = lerp(N.panicleLength, r());
      const s0 = 1 - pl / H;
      const wOpen = lerp(N.panicleWidthOpen, r()) * 0.5;
      for (let k = 0; k < N.spikeletsPerPanicle; k++) {
        const x = Math.pow(r(), 0.9);
        const s = s0 + x * (1 - s0) * 0.985;
        const p = bez(c, s);
        const t = bezTan(c, s);
        const [u, w] = across(t);
        const phi = r() * Math.PI * 2;
        const radial = add(mul(u, Math.cos(phi)), mul(w, Math.sin(phi)));
        const R = wOpen * Math.pow(Math.sin(Math.PI * Math.pow(x, 0.62)), 0.9) * (1 - 0.25 * x);
        const rr = R * (0.2 + 0.8 * Math.sqrt(r()));
        push('panicles', {
          c: [p, mul(t, lerp(N.spikeletLength, r())), mul(radial, rr), [0, 0, 0]],
          seed: flutterSeed(14 + 6 * r(), r()), width: N.spikeletWidth * (0.8 + 0.4 * r()), amp: 0.002 + 0.002 * r(),
          twist: 0, profile: 0, fold: 0.9, interior: 0, side: 0, tint: tint(0.1), jitter: jit + (r() - 0.5) * 0.4, drop: 2, lag: 0, plant,
          ride: { h: p[1] - root[1], seedP: cSeed, ampP: cAmp, sP: s },
        });
      }
    }
    return { height: top, heads: [] };
  },
};
