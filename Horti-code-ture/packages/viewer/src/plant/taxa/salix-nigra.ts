// Salix nigra (black willow), a deciduous tree, drawn as the engine grows it in living structure: one rod led and
// tied along the structure, clothed each summer in its shoots of the year (species/salix-nigra/model.json).
//
// What is modelled, and from what (species/salix-nigra/morphology.json):
//   - the leaf: lanceolate or linear-lanceolate, "narrowing gradually to a long fine point", sometimes falcate, about
//     an eighth as wide as long, on a very short stalk (Bean): narrower for its length than white willow's. Palish
//     green and almost hairless on both sides (Bean), yellow-green (NRCS): greener than white willow's silky,
//     silvery leaf. Its autumn colour is not in what was read, and is drawn a plain yellow.
//   - the wood: branchlets "yellowish at first, becoming reddish brown by autumn"; bark "dark, deeply furrowed" (Bean).
// Not drawn: its catkins. The engine forms no flowers on this tree, because which of its wood carries them is not
// established (taxon.json, flowering.wood), so there are none to draw. No other taxon module is imported.
import type * as THREE from 'three';
import { characterNumber, characterRange, parseMorphology } from '@horti/core';
import morphologyJson from '../../../../../species/salix-nigra/morphology.json';
import { type Segs, blade, lin, simpleLeaf } from '../kit.ts';
import { THIN_LEAF, type LeafAsset, type TaxonLook, type WoodLook } from '../look.ts';

const morphology = parseMorphology(morphologyJson, 'species/salix-nigra/morphology.json');

/** About an eighth as wide as long (worked out from Bean's widths and lengths). */
const WIDTH_TO_LENGTH = characterNumber(morphology, 'leaf.widthToLength');
/** The stalk's share of the whole leaf, from Bean's stalk and blade. */
const STALK = characterNumber(morphology, 'leaf.stalkShareOfLength');
/** Bean's narrowest and broadest leaf for its length, as a spread about the middle. */
const WIDTHS = characterRange(morphology, 'leaf.widthM');
const SPREAD = (WIDTHS[1] - WIDTHS[0]) / (WIDTHS[1] + WIDTHS[0]);

const LODS = 3;
const SEGS: Segs[] = [
  [6, 12],
  [4, 6],
  [2, 3],
];

/** Four leaves: narrower, as Bean's middle, broader, and one that curves to the side ("sometimes falcate"). */
const VARIANTS = [1 - 0.6 * SPREAD, 1, 1 + 0.6 * SPREAD, 1];
const FALCATE = 3;

function makeLeaf(variant: number, lod: number): THREE.BufferGeometry {
  const halfWidth = (WIDTH_TO_LENGTH / 2) * VARIANTS[variant]!;
  // widest below the middle, drawn out gradually to a long fine point; a little folded, arching down
  const shape = { halfWidth, widest: 0.72, taper: 1.3, fold: 0.12, arch: 0.2, wave: 0.003 };
  const g = simpleLeaf(blade(shape, SEGS[lod]!, lod === 0), STALK, lod, Math.min(1, variant / 2));
  if (variant === FALCATE) {
    // bent to one side towards the tip, as a sickle; the stalk is too short to move
    const pos = g.getAttribute('position');
    for (let i = 0; i < pos.count; i++) pos.setX(i, pos.getX(i) + 0.07 * pos.getZ(i) * pos.getZ(i));
    pos.needsUpdate = true;
    g.computeVertexNormals();
  }
  return g;
}

const leaf: LeafAsset = {
  key: 'salix-nigra/leaf',
  variants: VARIANTS.length,
  lods: LODS,
  make: makeLeaf,
  budget: [240, 80, 24],
  pick: (_lengthM, r) => (r < 0.25 ? 0 : r < 0.6 ? 1 : r < 0.85 ? 2 : FALCATE),
  // palish yellow-green, the same on both sides (Bean; NRCS): greener and plainer than white willow's; young leaves
  // fresher; autumn colour not in what was read, drawn a plain yellow
  palette: { greenA: lin('#5d7a2c'), greenB: lin('#7f9a3e'), young: lin('#9cb24e'), autumnA: lin('#c2a43a'), autumnB: lin('#9d8a32') },
  // hairless, a little smoother than white willow's
  roughness: 0.6,
  translucency: THIN_LEAF,
  // a small leaf: it can simplify sooner
  detailReach: 0.55,
};

const wood: WoodLook = {
  // yellowish at first, reddish brown by autumn (Bean)
  young: lin('#a59a4e'),
  mature: lin('#7a4a31'),
  // dark grey-brown bark (Bean: "dark"; NRCS)
  old: [0.5, 0.46, 0.42],
  woodyDays: [40, 220],
  oldDays: [600, 2400],
  // "deeply furrowed" (Bean)
  furrowDays: [700, 2800],
  furrow: 0.75,
  stiffDays: [60, 500],
  relief: 3.2,
  roughness: 0.95,
  grain: { streaks: 480, width: 3.4, wobble: 12 },
};

export const look: TaxonLook = {
  taxonId: 'salix-nigra',
  // the leaf and the wood are this tree's own, from its morphology file; its catkins are not drawn (see above)
  provisional: false,
  leaves: { default: leaf },
  flowers: null,
  fruits: null,
  appendages: {},
  wood,
};
