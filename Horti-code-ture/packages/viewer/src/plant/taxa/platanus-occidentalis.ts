// Platanus occidentalis (American sycamore), a deciduous tree, drawn as the engine grows it in living structure: one
// rod led and tied along the structure, clothed each summer in its shoots of the year
// (species/platanus-occidentalis/model.json).
//
// What is modelled, and from what (species/platanus-occidentalis/morphology.json):
//   - the leaf: broad, a little broader than long, with three lobes, sometimes five, "usually very shallow" and
//     tapering from their bases (Trees and Shrubs Online, Johnson 2025), on a long stalk (a choice: no stalk length
//     was read). Its colour is not in what was read and is drawn a mid green. Its veins are drawn palmate, a main
//     vein from the top of the stalk out to each lobe, as plane leaves are veined; no source read describes them.
//   - the wood: bark "flaking in fine coloured scales, brown, grey and whitish" (Johnson), the patchwork white,
//     cream, grey and brown the RHS grows it for. The viewer's bark has no patches: it is drawn pale, with a few broad
//     wandering streaks of darker and lighter, which reads as patchy and is no more than that.
// Not drawn: its flower heads and fruit balls. The engine forms no flowers on this tree, because which of its wood
// carries them is not established (taxon.json, flowering.wood). No other taxon module is imported.
import type * as THREE from 'three';
import { characterNumber, characterRange, parseMorphology } from '@horti/core';
import morphologyJson from '../../../../../species/platanus-occidentalis/morphology.json';
import { type PalmateShape, type PalmateVeins, type Segs, lin, palmateBlade, palmateTexture, simpleLeaf, veinUv } from '../kit.ts';
import { THIN_LEAF, type LeafAsset, type TaxonLook, type WoodLook } from '../look.ts';

const morphology = parseMorphology(morphologyJson, 'species/platanus-occidentalis/morphology.json');

/** Three lobes usually, five at most (Johnson). */
const LOBES = characterRange(morphology, 'leaf.lobeCount');
/** A little broader than long (worked out from Johnson's figures). */
const WIDTH_TO_LENGTH = characterNumber(morphology, 'leaf.widthToLength');
/** The stalk's share of the whole leaf: a choice, no stalk length having been read. */
const STALK = characterNumber(morphology, 'leaf.stalkShareOfLength');

const LODS = 3;
// fine enough round the outline that a lobe comes to a point rather than a bump
const SEGS: Segs[] = [
  [72, 7],
  [36, 3],
  [18, 2],
];

/** Where the side lobes stand from the tip, radians, on each variant. */
const sideAngle = (variant: number) => 0.9 + 0.06 * variant;
/** Where the two small lobes of a five-lobed leaf stand, radians. */
const SMALL = 1.85;

/**
 * The blade as a fan from the stalk: a broad body, shallow lobes that are wide at the base and drawn to a point
 * ("taper from their bases", Johnson), a shallow notch at the stalk. Each lobe is two bumps on the outline, a broad
 * low one for its base and a narrow one for its point. The side lobes stand out at about fifty degrees from the tip,
 * and on a five-lobed leaf two small ones nearer the stalk. How far the lobes reach and how wide they are is
 * appearance, set so that the blade comes out about as broad as the morphology file says for its length.
 */
function shapeOf(lobes: number, variant: number): PalmateShape {
  const side = sideAngle(variant);
  // the broader the leaf is to be for its length, the farther out the side lobes stand
  const sideReach = 0.1 + 0.12 * (WIDTH_TO_LENGTH - 1);
  const lobe = (angle: number, base: number, point: number, scale = 1) => [
    { angle, reach: base * scale, width: 0.42 * scale },
    { angle, reach: point * scale, width: 0.11 * scale },
  ];
  const list = [...lobe(0, 0.16, 0.2), ...lobe(side, sideReach, 0.17), ...lobe(-side, sideReach, 0.17)];
  if (lobes >= 5) list.push(...lobe(SMALL, 0.05, 0.08, 0.8), ...lobe(-SMALL, 0.05, 0.08, 0.8));
  return { body: 1, lobes: list, sinus: { depth: 0.32, width: 0.5 }, fold: 0.05, arch: 0.12, pucker: 0.012 };
}

/** Two three-lobed leaves and one of five, the most Johnson gives. */
const VARIANTS = [LOBES[0], LOBES[0], LOBES[1]];

/**
 * The veins: one main vein from the top of the stalk out to each lobe, five of them so that a five-lobed leaf has
 * one for each of its lobes (on a three-lobed leaf the outer two are short and low), with secondaries off them and
 * a fine net. Palmate, as plane leaves are veined; no source read describes them, so all of this is appearance.
 */
const SIDE_DEG = (sideAngle(1) * 180) / Math.PI;
const SMALL_DEG = (SMALL * 180) / Math.PI;
const VEINS: PalmateVeins = {
  origin: 0.15,
  span: 1.25,
  main: [
    { deg: 0, length: 0.78 },
    { deg: -SIDE_DEG, length: 0.6 },
    { deg: SIDE_DEG, length: 0.6 },
    { deg: -SMALL_DEG, length: 0.3 },
    { deg: SMALL_DEG, length: 0.3 },
  ],
  secondary: { angle: 50, spacing: 0.085, first: 0.1, reach: 0.26, curve: 14 },
  net: { cell: 0.04, jitter: 0.8 },
  width: { main: 0.018, secondary: 0.008, net: 0.003 },
  ground: 0.74,
  pale: { main: 0.18, secondary: 0.1, net: 0.03 },
  tint: { main: 0.55, secondary: 0.35, net: 0.12 },
  relief: { vein: 0.4, pucker: 0.15 },
  seed: 47,
};

/**
 * Where the main veins meet on the blade as palmateBlade builds it: the centre of its fan, which sits above the
 * notch at the stalk by the blade's reach straight back, on a blade scaled to unit length (the kit's own working).
 */
function centreOf(shape: PalmateShape): number {
  const reach = (theta: number) => {
    let r = shape.body;
    for (const l of shape.lobes) r += l.reach * Math.exp(-(((theta - l.angle) / l.width) ** 2));
    return r * (1 - shape.sinus.depth * Math.exp(-(((Math.PI - Math.abs(theta)) / shape.sinus.width) ** 2)));
  };
  return reach(Math.PI) / (reach(Math.PI) + reach(0));
}

function makeLeaf(variant: number, lod: number): THREE.BufferGeometry {
  const shape = shapeOf(VARIANTS[variant]!, variant);
  const blade = palmateBlade(shape, SEGS[lod]!, lod === 0);
  // the leaf's own texture, laid from the point where its veins meet, its side veins turned on to this leaf's lobes
  const centre = centreOf(shape);
  const side = (sideAngle(variant) * 180) / Math.PI;
  const bearings = [0, -side, side, -SMALL_DEG, SMALL_DEG];
  const pos = blade.getAttribute('position');
  const uv = blade.getAttribute('uv');
  for (let i = 0; i < pos.count; i++) uv.setXY(i, ...veinUv(VEINS, pos.getX(i), pos.getZ(i) - centre, bearings));
  uv.needsUpdate = true;
  return simpleLeaf(blade, STALK, lod, variant / (VARIANTS.length - 1));
}

const leaf: LeafAsset = {
  key: 'platanus-occidentalis/leaf',
  variants: VARIANTS.length,
  lods: LODS,
  make: makeLeaf,
  budget: [1200, 260, 100],
  // three lobes usually (Johnson)
  pick: (_lengthM, r) => (r < 0.45 ? 0 : r < 0.85 ? 1 : 2),
  // a mid green, paler while young and still hairy (Johnson); with a texture of its own, greenB is the paler green the
  // veins are drawn towards; autumn colour not in what was read, drawn yellow-brown
  palette: { greenA: lin('#3f6a2b'), greenB: lin('#7f9a5a'), young: lin('#93a86a'), autumnA: lin('#b38a3a'), autumnB: lin('#8a6430') },
  roughness: 0.62,
  texture: palmateTexture(VEINS, 512, 1),
  translucency: THIN_LEAF,
  // a large leaf: the wisteria's distances
  detailReach: 1,
};

const wood: WoodLook = {
  // the colour of a new shoot is not in what was read: a brownish green
  young: lin('#7d7448'),
  mature: lin('#8b7a63'),
  // whitish, flaking to brown and grey (Johnson; RHS)
  old: [0.98, 0.95, 0.88],
  woodyDays: [60, 300],
  // planes flake early: the pale bark shows on stems a few years old
  oldDays: [400, 1600],
  // flaking, not furrowed, until the trunk is old ("often becoming rugged on older trunks")
  furrowDays: [2000, 6000],
  furrow: 0.12,
  stiffDays: [60, 500],
  relief: 1.6,
  roughness: 0.88,
  // a few broad streaks that wander: a patchwork, as near as the bark texture comes to scales
  grain: { streaks: 70, width: 30, wobble: 44 },
};

export const look: TaxonLook = {
  taxonId: 'platanus-occidentalis',
  // the leaf and the wood are this tree's own, from its morphology file; its flowers and fruit are not drawn (see above)
  provisional: false,
  leaves: { default: leaf },
  flowers: null,
  fruits: null,
  appendages: {},
  wood,
};
