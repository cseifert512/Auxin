// Salix alba (white willow), a deciduous tree, drawn as the engine grows it in living structure: one rod led and
// tied along the structure, clothed each summer in its shoots of the year (species/salix-alba/model.json).
//
// What is modelled, and from what (species/salix-alba/morphology.json):
//   - the leaf: lanceolate, "much tapered at both ends", about a sixth as wide as long, on a short stalk (Bean); dull
//     green above and blue-green beneath, silky, "silvery-white at a distance" (RHS). The viewer draws one colour for
//     both faces, so the silver is a grey-green between the two; yellow in autumn (RHS).
//   - the wood: twigs "at first grey with silky down, slowly becoming glabrous and brown" (Bean); bark dark grey and
//     shallowly fissured (RHS, Bean).
// Not drawn: its catkins. The engine forms no flowers on this tree, because which of its wood carries them is not
// established (taxon.json, flowering.wood), so there are none to draw. No other taxon module is imported.
import type * as THREE from 'three';
import { characterNumber, characterRange, parseMorphology } from '@horti/core';
import morphologyJson from '../../../../../species/salix-alba/morphology.json';
import { type Segs, blade, lin, simpleLeaf } from '../kit.ts';
import { THIN_LEAF, type LeafAsset, type TaxonLook, type WoodLook } from '../look.ts';

const morphology = parseMorphology(morphologyJson, 'species/salix-alba/morphology.json');

/** About a sixth as wide as long (worked out from Bean's widths and lengths). */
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

/** Three leaves: narrower, as Bean's middle, broader. Each tapers to both ends; how much it folds and droops is appearance. */
const VARIANTS = [1 - 0.6 * SPREAD, 1, 1 + 0.6 * SPREAD];

function makeLeaf(variant: number, lod: number): THREE.BufferGeometry {
  const halfWidth = (WIDTH_TO_LENGTH / 2) * VARIANTS[variant]!;
  // widest about the middle and drawn out to a point at each end; folded a little along the midrib and arching down
  const shape = { halfWidth, widest: 1, taper: 1.5, fold: 0.16, arch: 0.18, wave: 0.004 };
  return simpleLeaf(blade(shape, SEGS[lod]!, lod === 0), STALK, lod, variant / (VARIANTS.length - 1));
}

const leaf: LeafAsset = {
  key: 'salix-alba/leaf',
  variants: VARIANTS.length,
  lods: LODS,
  make: makeLeaf,
  budget: [240, 80, 24],
  pick: (_lengthM, r) => (r < 0.3 ? 0 : r < 0.75 ? 1 : 2),
  // a dull grey-green, silvered by the silky down (RHS: dull green above, blue-green beneath, silvery-white at a
  // distance); young leaves paler and greyer with their down; yellow in autumn (RHS)
  palette: { greenA: lin('#5f7356'), greenB: lin('#8a9a84'), young: lin('#a7b39a'), autumnA: lin('#c9a93a'), autumnB: lin('#a98a2c') },
  // silky, not glossy
  roughness: 0.72,
  translucency: THIN_LEAF,
  // a small leaf: it can simplify sooner
  detailReach: 0.55,
};

const wood: WoodLook = {
  // grey with down at first, slowly brown (Bean)
  young: lin('#8f8c7b'),
  mature: lin('#76604a'),
  // dark grey bark (RHS)
  old: [0.6, 0.59, 0.57],
  woodyDays: [60, 320],
  oldDays: [700, 2600],
  // "shallowly fissured" (Bean)
  furrowDays: [900, 3200],
  furrow: 0.35,
  stiffDays: [60, 500],
  relief: 2.6,
  roughness: 0.93,
  grain: { streaks: 560, width: 2.6, wobble: 8 },
};

export const look: TaxonLook = {
  taxonId: 'salix-alba',
  // the leaf and the wood are this tree's own, from its morphology file; its catkins are not drawn (see above)
  provisional: false,
  leaves: { default: leaf },
  flowers: null,
  fruits: null,
  appendages: {},
  wood,
};
