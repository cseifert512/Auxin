// The strand: the one primitive every plant here is made of.
//
// A strand is a strip evaluated on the GPU along a cubic Bezier centreline. One small base mesh per shape is drawn
// instanced; the base mesh holds only (s along, v across or around). Each instance carries its own curve (four
// control points) and the numbers that shape, colour and move it, and the vertex shader builds the strip: the
// centreline, its tangent from the moved curve, a frame from that, and the strip about the frame.
//   ribbon  3 across (v = -1, 0, 1): a blade, leaf or petal. Its normals are rounded across the width so a flat blade
//           shades like a curved one; the midline can sit lower than the edges (a V-fold).
//   tube    a ring around: a stem, culm, spire, or (with many rings) the dome of a cone.
// Rows are packed towards the ends, where tips taper and turn.
//
// Thin things far away are kept at least about a pixel wide, and fade by coverage instead (alpha to coverage on an
// MSAA target): a grass blade at ten metres is a soft hairline, not a crawl of broken dashes.
import * as THREE from 'three';
import { WIND_GLSL, wind } from './wind.ts';
import { sun, tissueFragment, tissueUniforms, tissueVertex, type TissueLight } from './light.ts';

export type V3 = [number, number, number];
export type Triple = readonly [number, number, number];
export type Four<T> = readonly [T, T, T, T];

// ---------------------------------------------------------------------------------------------------------------
// Instances, as the CPU writes them

/** The plant an organ belongs to: what its share of the plant's wind is worked out from. */
export interface PlantRef {
  root: V3;
  phase: number;
  /** height the field is scaled to (m) */
  height: number;
  /** how far the plant bends in the wind */
  flex: number;
  /** the plant's own sway frequency (radians a second) */
  sway: number;
}

/** Where an organ rides: the height on its plant it sits at, and its parent's (and grandparent's) flutter there. */
export interface Ride {
  h: number;
  seedP: number;
  ampP: number;
  sP: number;
  seedG?: number;
  ampG?: number;
  sG?: number;
}

export interface Inst {
  /** a strand: four control points. Haze: anchor, axis (direction x length), radial offset at full spread, unused */
  c: readonly [V3, V3, V3, V3];
  /** flutter seed (flutterSeed) */
  seed: number;
  /** width (m); a tube's diameter */
  width: number;
  /** own flutter at the tip, metres in a strong wind */
  amp: number;
  /** turn of a ribbon about its centreline, tip against base (radians) */
  twist: number;
  /** width profile (PROFILE), or the haze shape */
  profile: number;
  /** V-fold of a ribbon as a share of its width; haze: how far it tilts out with spread */
  fold: number;
  /** 0 out in the light .. 1 deep in a clump */
  interior: number;
  /** azimuth of the ribbon's width at rest (radians) */
  side: number;
  /** colour variation (multiplies the palette) */
  tint: Triple;
  /** how far this organ runs ahead (+) or behind (-) its group's season, in units of the group's jitter */
  jitter: number;
  /** it is gone once the group's drop passes this (0..1); 2: never drops */
  drop: number;
  /** stages it lags behind its group (florets opening up a spire) */
  lag: number;
  plant: PlantRef;
  ride?: Ride;
}

export const PROFILE = { blade: 0, lance: 1, petal: 2, stem: 3, spire: 4, dome: 5, culmLeaf: 6 } as const;

const ATTRS = ['iP0', 'iP1', 'iP2', 'iP3', 'iShape', 'iTint', 'iLife', 'iPlant', 'iPlantB', 'iAnchor'] as const;

/** Instances gathered for one group, ready to become instanced attributes. */
export class Batch {
  readonly data: Record<(typeof ATTRS)[number], number[]> = { iP0: [], iP1: [], iP2: [], iP3: [], iShape: [], iTint: [], iLife: [], iPlant: [], iPlantB: [], iAnchor: [] };
  count = 0;
  push(i: Inst): void {
    const d = this.data;
    const [a, b, c, e] = i.c;
    const r = i.ride;
    d.iP0.push(a[0], a[1], a[2], i.seed);
    d.iP1.push(b[0], b[1], b[2], i.width);
    d.iP2.push(c[0], c[1], c[2], i.amp);
    d.iP3.push(e[0], e[1], e[2], i.twist);
    d.iShape.push(i.profile, i.fold, i.interior, i.side);
    d.iTint.push(i.tint[0], i.tint[1], i.tint[2], i.jitter);
    d.iLife.push(i.drop, i.lag, r?.ampG ?? 0, r?.sG ?? 0);
    d.iPlant.push(i.plant.root[0], i.plant.root[1], i.plant.root[2], i.plant.phase);
    d.iPlantB.push(i.plant.height, i.plant.flex, r ? r.h : -1, i.plant.sway);
    d.iAnchor.push(r?.seedP ?? 0, r?.ampP ?? 0, r?.sP ?? 0, r?.seedG ?? 0);
    this.count++;
  }
  geometry(base: THREE.BufferGeometry): THREE.InstancedBufferGeometry {
    const g = new THREE.InstancedBufferGeometry();
    g.index = base.index;
    g.setAttribute('position', base.getAttribute('position'));
    g.setAttribute('normal', base.getAttribute('normal'));
    for (const name of ATTRS) g.setAttribute(name, new THREE.InstancedBufferAttribute(new Float32Array(this.data[name]), 4));
    g.instanceCount = this.count;
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e4);
    return g;
  }
}

// ---------------------------------------------------------------------------------------------------------------
// Base meshes

/** s along, packed towards both ends */
function rowS(i: number, n: number): number {
  const x = i / n;
  return x * 0.55 + (0.5 - 0.5 * Math.cos(Math.PI * x)) * 0.45;
}

function base(rows: number, cols: number, vOf: (j: number) => number, closed: boolean): THREE.BufferGeometry {
  const pos: number[] = [];
  const nrm: number[] = [];
  const idx: number[] = [];
  const across = closed ? cols + 1 : cols;
  for (let i = 0; i <= rows; i++) {
    for (let j = 0; j < across; j++) {
      pos.push(rowS(i, rows), vOf(j), 0);
      nrm.push(0, 1, 0);
    }
  }
  for (let i = 0; i < rows; i++) {
    for (let j = 0; j < across - 1; j++) {
      const a = i * across + j;
      const b = a + across;
      idx.push(a, b, a + 1, a + 1, b, b + 1);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nrm, 3));
  g.setIndex(idx);
  return g;
}

export const BASE = {
  ribbon: (rows = 20) => base(rows, 3, (j) => j - 1, false),
  tube: (rows = 18, around = 6) => base(rows, around, (j) => j / around, true),
  quad: () => base(1, 2, (j) => j * 2 - 1, false),
};

// ---------------------------------------------------------------------------------------------------------------
// Curves on the CPU: the same Bezier the shader evaluates, so organs can be seated on their parents at rest

export function bez(c: readonly [V3, V3, V3, V3], t: number): V3 {
  const u = 1 - t;
  const a = u * u * u, b = 3 * u * u * t, d = 3 * u * t * t, e = t * t * t;
  return [0, 1, 2].map((k) => a * c[0][k]! + b * c[1][k]! + d * c[2][k]! + e * c[3][k]!) as V3;
}

export function bezTan(c: readonly [V3, V3, V3, V3], t: number): V3 {
  const u = 1 - t;
  const a = 3 * u * u, b = 6 * u * t, d = 3 * t * t;
  const v = [0, 1, 2].map((k) => a * (c[1][k]! - c[0][k]!) + b * (c[2][k]! - c[1][k]!) + d * (c[3][k]! - c[2][k]!)) as V3;
  return norm(v);
}

export const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
export const sub = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const mul = (a: V3, k: number): V3 => [a[0] * k, a[1] * k, a[2] * k];
export const dot = (a: V3, b: V3): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export function norm(a: V3): V3 {
  const l = Math.hypot(a[0], a[1], a[2]) || 1;
  return [a[0] / l, a[1] / l, a[2] / l];
}
export const dirOf = (az: number, el: number): V3 => [Math.cos(el) * Math.cos(az), Math.sin(el), Math.cos(el) * Math.sin(az)];

export interface ArcSpec {
  root: V3;
  /** azimuth it sets off on (radians; 0 is +x, a quarter turn is +z) */
  heading: number;
  /** angle above the horizontal it sets off at */
  elev: number;
  length: number;
  /** how far it turns downwards by its tip (negative: it turns up) */
  bend: number;
  /** >1 the turn gathers towards the tip; <1 it turns early */
  bendPow: number;
  /** how far its azimuth drifts by the tip */
  lateral?: number;
}

/**
 * A curve that sets off in a direction and turns down (or up) along its length, as a blade arches under its own
 * weight: traced as a polyline, then fitted with the cubic that keeps its end tangents and best follows the trace.
 */
export function arc(a: ArcSpec): [V3, V3, V3, V3] {
  const K = 24;
  const pts: V3[] = [a.root];
  let p = a.root;
  const dirAt = (x: number): V3 => dirOf(a.heading + (a.lateral ?? 0) * x, a.elev - a.bend * Math.pow(x, a.bendPow));
  for (let k = 1; k <= K; k++) {
    const x = (k - 0.5) / K;
    p = add(p, mul(dirAt(x), a.length / K));
    pts.push(p);
  }
  const P0 = a.root;
  const P3 = p;
  const T0 = dirAt(0);
  const T3 = dirAt(1);
  let a11 = 0, a12 = 0, a22 = 0, r1 = 0, r2 = 0;
  for (let k = 1; k < K; k++) {
    const t = k / K;
    const u = 1 - t;
    const b0 = u * u * u, b1 = 3 * u * u * t, b2 = 3 * u * t * t, b3 = t * t * t;
    const R = sub(pts[k]!, add(mul(P0, b0 + b1), mul(P3, b2 + b3)));
    a11 += b1 * b1;
    a22 += b2 * b2;
    a12 -= b1 * b2 * dot(T0, T3);
    r1 += b1 * dot(T0, R);
    r2 -= b2 * dot(T3, R);
  }
  const det = a11 * a22 - a12 * a12;
  let al = (r1 * a22 - r2 * a12) / det;
  let be = (a11 * r2 - a12 * r1) / det;
  const L = a.length;
  if (!Number.isFinite(al)) al = L / 3;
  if (!Number.isFinite(be)) be = L / 3;
  al = Math.min(0.8 * L, Math.max(0.05 * L, al));
  be = Math.min(0.8 * L, Math.max(0.05 * L, be));
  return [P0, add(P0, mul(T0, al)), sub(P3, mul(T3, be)), P3];
}

/** An arc kept off the ground: its turn is eased until no part of it dips below floorY. */
export function arcAbove(a: ArcSpec, floorY: number): [V3, V3, V3, V3] {
  let spec = a;
  let c = arc(spec);
  for (let k = 0; k < 8; k++) {
    let low = Infinity;
    for (let i = 1; i <= 12; i++) low = Math.min(low, bez(c, i / 12)[1]);
    if (low >= floorY) break;
    spec = { ...spec, bend: spec.bend * 0.85, elev: spec.elev + 0.03 };
    c = arc(spec);
  }
  return c;
}

/** A straight strand from a to b. */
export function line(a: V3, b: V3): [V3, V3, V3, V3] {
  return [a, add(a, mul(sub(b, a), 1 / 3)), add(a, mul(sub(b, a), 2 / 3)), b];
}

// ---------------------------------------------------------------------------------------------------------------
// How a group looks and how it moves with the season

export interface GroupLook {
  /** base and tip colours (sRGB) at the season's four stages */
  palBase: Four<Triple>;
  palTip: Four<Triple>;
  /** where along an organ the tip colour takes over */
  tipRange: readonly [number, number];
  /** length (haze: size) and width (haze: spread) by stage */
  lenByStage: Four<number>;
  widByStage: Four<number>;
  /** stages one organ can run ahead or behind its group */
  jitter: number;
  /** darkening towards the ground: the height it fades over, and how dark at the ground */
  aoHeight: number;
  aoMin: number;
  /** ribbons: longitudinal veins, and a lighter midrib */
  veins: number;
  midrib: number;
  light: TissueLight;
  doubleSided: boolean;
  castShadow: boolean;
}

/** Where a group is in its year: a stage 0..3 between its palette's keys, and how much of it has dropped. */
export interface GroupState {
  stage: number;
  drop: number;
}

/** The view, shared by every strand: how big a pixel is at one metre, and the least width drawn in pixels. */
export const view = {
  uPixel: { value: 0.001 },
  uMinPx: { value: 0.9 },
};

const INSTANCE_HEAD = /* glsl */ `
attribute vec4 iP0, iP1, iP2, iP3, iShape, iTint, iLife, iPlant, iPlantB, iAnchor;
uniform vec3 uPalBase[ 4 ];
uniform vec3 uPalTip[ 4 ];
uniform vec2 uTipRange;
uniform float uStage, uJitter, uDrop, uAOHeight, uAOMin, uPixel, uMinPx;
uniform vec4 uLenByStage, uWidByStage;
varying vec3 vMwCol;
varying vec2 vMwSV;
varying float vMwCover;

float mwAt4( vec4 v, float st ) {
  st = clamp( st, 0.0, 3.0 );
  return st < 1.0 ? mix( v.x, v.y, st ) : st < 2.0 ? mix( v.y, v.z, st - 1.0 ) : mix( v.z, v.w, st - 2.0 );
}
vec3 mwPalBase( float st ) {
  st = clamp( st, 0.0, 3.0 );
  return st < 1.0 ? mix( uPalBase[ 0 ], uPalBase[ 1 ], st ) : st < 2.0 ? mix( uPalBase[ 1 ], uPalBase[ 2 ], st - 1.0 ) : mix( uPalBase[ 2 ], uPalBase[ 3 ], st - 2.0 );
}
vec3 mwPalTip( float st ) {
  st = clamp( st, 0.0, 3.0 );
  return st < 1.0 ? mix( uPalTip[ 0 ], uPalTip[ 1 ], st ) : st < 2.0 ? mix( uPalTip[ 1 ], uPalTip[ 2 ], st - 1.0 ) : mix( uPalTip[ 2 ], uPalTip[ 3 ], st - 2.0 );
}
float mwStageOf() { return uStage + iTint.w * uJitter - iLife.y; }
// how far everything this organ rides on has moved it, at the point it sits on
vec3 mwRide( vec2 push, float g ) {
  return fieldAt( iPlantB.z, push, iPlantB.x, iPlantB.y )
       + flut( iAnchor.x, g ) * iAnchor.y * iAnchor.z * iAnchor.z
       + flut( iAnchor.w, g ) * iLife.z * iLife.w * iLife.w;
}
float mwAO( float hg ) {
  float ao = mix( uAOMin, 1.0, smoothstep( 0.0, uAOHeight, hg ) );
  return ao * mix( 1.0, 0.5 + 0.5 * smoothstep( 0.0, uAOHeight * 1.8, hg ), iShape.z );
}
`;

const STRAND_HEAD = /* glsl */ `
vec3 mwA, mwB, mwC, mwD, mwOff, mwOwn;
vec2 mwPush;
float mwChild;

vec3 mwBez( float t ) { float u = 1.0 - t; return u * u * u * mwA + 3.0 * u * u * t * mwB + 3.0 * u * t * t * mwC + t * t * t * mwD; }
vec3 mwCentre( float s ) {
  vec3 c = mwBez( s );
  vec3 f = mwChild > 0.5 ? mwOff : fieldAt( c.y - iPlant.y, mwPush, iPlantB.x, iPlantB.y );
  return c + f + mwOwn * s * s;
}
// width (ribbon) or radius (tube) along s, as a share of the instance's width
float mwProfile( float id, float s ) {
  if ( id < 0.5 ) {        // grass blade: near parallel, a long fine point
    return mix( 0.6, 1.0, smoothstep( 0.0, 0.1, s ) ) * ( 1.0 - pow( smoothstep( 0.3, 1.0, s ), 1.25 ) );
  } else if ( id < 1.5 ) { // lance: narrow base, widest a third along, drawn out to a point
    return pow( sin( 3.14159 * pow( s, 0.7 ) ), 0.85 ) * mix( 0.25, 1.0, smoothstep( 0.0, 0.08, s ) );
  } else if ( id < 2.5 ) { // ray petal: a strap, narrow at its base, rounded at its end
    return mix( 0.4, 1.0, smoothstep( 0.0, 0.35, s ) ) * sqrt( max( 0.0, 1.0 - pow( s, 7.0 ) ) ) * ( 1.0 - 0.12 * s );
  } else if ( id < 3.5 ) { // stem
    return 1.0 - 0.35 * s;
  } else if ( id < 4.5 ) { // spire: swelling a little, then a long fine taper
    return pow( max( 1.0 - s, 0.0 ), 0.65 ) * mix( 0.7, 1.0, smoothstep( 0.0, 0.12, s ) );
  } else if ( id < 5.5 ) { // dome of a cone: a rounded seat, full three tenths up, rounded over the top
    float lo = sqrt( mix( 0.06, 1.0, smoothstep( 0.0, 0.3, s ) ) );
    float hi = sqrt( max( 0.0, 1.0 - pow( max( s - 0.3, 0.0 ) / 0.7, 2.0 ) ) );
    return lo * hi;
  } else {                 // culm leaf: a short blade
    return mix( 0.5, 1.0, smoothstep( 0.0, 0.08, s ) ) * ( 1.0 - pow( smoothstep( 0.15, 1.0, s ), 1.1 ) );
  }
}

void mwMain( out vec3 P, out vec3 N ) {
  float st = mwStageOf();
  float lenK = mwAt4( uLenByStage, st );
  float widK = mwAt4( uWidByStage, st );
  float alive = step( uDrop, iLife.x );
  mwA = iP0.xyz;
  mwB = mwA + ( iP1.xyz - mwA ) * lenK;
  mwC = mwA + ( iP2.xyz - mwA ) * lenK;
  mwD = mwA + ( iP3.xyz - mwA ) * lenK;
  float s = position.x;
  mwChild = step( 0.0, iPlantB.z );
  mwPush = plantPush( iPlant.xz, iPlant.w, iPlantB.w );
  float g = gustAt( iPlant.xz );
  mwOff = mwRide( mwPush, g );
  mwOwn = flut( iP0.w, g ) * iP2.w;
  float e = 0.012;
  float s1 = max( s - e, 0.0 ), s2 = min( s + e, 1.0 );
  vec3 C = mwCentre( s );
  vec3 C1 = mwCentre( s1 ), C2 = mwCentre( s2 );
  vec3 T = normalize( C2 - C1 );
  float tw = iP3.w * s;
#ifdef MW_RIBBON
  tw += flut( iP0.w + 0.37, g ).y * 1.4 * s * min( 1.0, iP2.w * 12.0 );
#endif
  vec3 side0 = vec3( cos( iShape.w ), 0.0, sin( iShape.w ) );
  vec3 sd = side0 - T * dot( side0, T );
  sd = length( sd ) > 1e-4 ? normalize( sd ) : normalize( cross( T, vec3( 0.0, 0.0, 1.0 ) ) );
  sd = sd * cos( tw ) + cross( T, sd ) * sin( tw );
  vec3 Nf = cross( sd, T );
  float minW = uMinPx * uPixel * distance( C, cameraPosition );
#ifdef MW_DEPTH
  minW = 0.0;
#endif
#ifdef MW_RIBBON
  float w = mwProfile( iShape.x, s ) * iP1.w * widK * alive;
  float wd = s > 0.999 ? 0.0 : max( w, minW * alive );
  vMwCover = wd > 0.0 ? clamp( w / wd, 0.0, 1.0 ) : 1.0;
  float v = position.y;
  P = C + sd * v * wd * 0.5 + Nf * abs( v ) * iShape.y * wd;
  N = normalize( Nf + sd * v * ( 0.6 - 2.0 * iShape.y ) );
#else
  float rk = iP1.w * 0.5 * widK * alive;
  float r = mwProfile( iShape.x, s ) * rk;
  float dr = ( mwProfile( iShape.x, s2 ) - mwProfile( iShape.x, s1 ) ) * rk;
  float dl = max( distance( C2, C1 ), 1e-5 );
  float rd = max( r, minW * 0.5 * alive * step( s, 0.999 ) );
  vMwCover = rd > 0.0 ? clamp( r / rd, 0.0, 1.0 ) : 1.0;
  float ang = position.y * 6.28318;
  vec3 radial = cos( ang ) * sd + sin( ang ) * Nf;
  P = C + radial * rd;
  N = normalize( radial - T * ( dr / dl ) );
#endif
  vec3 col = mix( mwPalBase( st ), mwPalTip( st ), smoothstep( uTipRange.x, uTipRange.y, s ) ) * iTint.rgb;
  vMwCol = col * mwAO( P.y - iPlant.y );
  vMwSV = vec2( s, position.y );
}
`;

const STRAND_FRAG = /* glsl */ `
  diffuseColor.rgb = vMwCol;
#ifdef MW_RIBBON
  {
    float mwV = abs( vMwSV.y );
    diffuseColor.rgb *= 1.0 + uMidrib * ( 1.0 - smoothstep( 0.0, 0.16, mwV ) ) * ( 1.0 - vMwSV.x * 0.7 );
    diffuseColor.rgb *= 1.0 - uVeins * ( 0.5 + 0.5 * cos( vMwSV.y * 3.14159 * 6.0 ) ) * smoothstep( 0.0, 0.25, vMwSV.x );
  }
#endif
  diffuseColor.a = vMwCover;
`;

export interface Program {
  key: string;
  defines: Record<string, string>;
  vertexHead: string;
  fragHead: string;
  fragColor: string;
  /** in the shadow pass: declarations, and GLSL that may discard (haze shapes) */
  depthHead?: string;
  depthFrag?: string;
}

export const STRAND_PROGRAM = (kind: 'ribbon' | 'tube'): Program => ({
  key: `mw-strand-${kind}`,
  defines: kind === 'ribbon' ? { MW_RIBBON: '' } : {},
  vertexHead: STRAND_HEAD,
  fragHead: 'varying vec3 vMwCol; varying vec2 vMwSV; varying float vMwCover; uniform float uVeins, uMidrib;',
  fragColor: STRAND_FRAG,
});

const linear = (t: Triple): THREE.Vector3 => {
  const c = new THREE.Color().setRGB(t[0], t[1], t[2], THREE.SRGBColorSpace);
  return new THREE.Vector3(c.r, c.g, c.b);
};

export interface GroupMaterials {
  material: THREE.MeshStandardMaterial;
  depth: THREE.MeshDepthMaterial;
  /** what changes with the season */
  state: { uStage: THREE.IUniform<number>; uDrop: THREE.IUniform<number> };
}

/** The standard material of one group, with its program and its tissue light spliced in, and its shadow's material. */
export function groupMaterials(prog: Program, look: GroupLook): GroupMaterials {
  const state = { uStage: { value: 0 }, uDrop: { value: 0 } };
  const own: Record<string, THREE.IUniform> = {
    ...state,
    uPalBase: { value: look.palBase.map(linear) },
    uPalTip: { value: look.palTip.map(linear) },
    uTipRange: { value: new THREE.Vector2(...look.tipRange) },
    uLenByStage: { value: new THREE.Vector4(...look.lenByStage) },
    uWidByStage: { value: new THREE.Vector4(...look.widByStage) },
    uJitter: { value: look.jitter },
    uAOHeight: { value: look.aoHeight },
    uAOMin: { value: look.aoMin },
    uVeins: { value: look.veins },
    uMidrib: { value: look.midrib },
    ...tissueUniforms(look.light),
  };
  const shared = { ...wind, ...view, uSunDirWorld: sun.uSunDirWorld };
  const vertex = (vs: string, depth: boolean): string => {
    vs = vs.replace('#include <common>', '#include <common>\n' + WIND_GLSL + INSTANCE_HEAD + prog.vertexHead);
    if (depth) {
      vs = vs.replace('#include <begin_vertex>', 'vec3 mwP, mwN; mwMain( mwP, mwN ); vec3 transformed = mwP;');
    } else {
      vs = vs
        .replace('#include <beginnormal_vertex>', 'vec3 mwP, mwN; mwMain( mwP, mwN ); vec3 objectNormal = mwN;')
        .replace('#include <begin_vertex>', 'vec3 transformed = mwP;');
      vs = tissueVertex(vs);
    }
    return vs;
  };

  const material = new THREE.MeshStandardMaterial({
    roughness: look.light.roughness,
    metalness: 0,
    side: look.doubleSided ? THREE.DoubleSide : THREE.FrontSide,
    alphaToCoverage: true,
  });
  material.defines = { ...prog.defines };
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, shared, own);
    shader.vertexShader = vertex(shader.vertexShader, false);
    let fs = tissueFragment(shader.fragmentShader);
    fs = fs.replace('#include <common>', '#include <common>\n' + prog.fragHead).replace('#include <color_fragment>', prog.fragColor);
    shader.fragmentShader = fs;
  };
  material.customProgramCacheKey = () => prog.key;

  const depth = new THREE.MeshDepthMaterial();
  depth.defines = { ...prog.defines, MW_DEPTH: '' };
  depth.side = THREE.DoubleSide;
  depth.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, shared, own);
    shader.vertexShader = vertex(shader.vertexShader, true);
    if (prog.depthFrag) {
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', '#include <common>\n' + (prog.depthHead ?? ''))
        .replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\n' + prog.depthFrag);
    }
  };
  depth.customProgramCacheKey = () => prog.key + '-depth';
  return { material, depth, state };
}

/** One group as a mesh: its instances drawn on a base mesh with its materials. */
export function groupMesh(batch: Batch, baseGeo: THREE.BufferGeometry, mats: GroupMaterials, castShadow: boolean): THREE.Mesh {
  const mesh = new THREE.Mesh(batch.geometry(baseGeo), mats.material);
  mesh.customDepthMaterial = mats.depth;
  mesh.castShadow = castShadow;
  mesh.receiveShadow = true;
  mesh.frustumCulled = false;
  return mesh;
}

// ---------------------------------------------------------------------------------------------------------------
// What a species module provides

export type Shape = 'ribbon' | 'tube' | 'spire' | 'dome' | 'haze';

export interface GroupDef {
  shape: Shape;
  look: GroupLook;
}

/** What growing one plant returns besides its organs. */
export interface Grown {
  height: number;
  /** points worth looking at closely: flower heads */
  heads: V3[];
}

export interface Species {
  name: string;
  latin: string;
  groups: Record<string, GroupDef>;
  /** where each group is in its year, for a month (6 = 1 June .. 14 = 1 March) */
  season(month: number): Record<string, GroupState>;
  /** one plant from a seed, its organs pushed group by group */
  grow(seed: number, root: V3, push: (group: string, inst: Inst) => void): Grown;
}

/** A small seeded random generator (mulberry32). */
export function rng(seed: number): () => number {
  let a = Math.floor(seed * 2654435761) >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Piecewise linear in the month: [[month, value], ...], held flat beyond the ends. */
export function ramp(m: number, keys: readonly (readonly [number, number])[]): number {
  const first = keys[0]!;
  if (m <= first[0]) return first[1];
  for (let i = 1; i < keys.length; i++) {
    const [m1, v1] = keys[i]!;
    const [m0, v0] = keys[i - 1]!;
    if (m <= m1) return v0 + ((v1 - v0) * (m - m0)) / (m1 - m0);
  }
  return keys[keys.length - 1]![1];
}

export const lerp = (r: readonly [number, number], t: number): number => r[0] + (r[1] - r[0]) * t;
export const DEG = Math.PI / 180;
export const GOLDEN = Math.PI * (3 - Math.sqrt(5));

/** Two unit vectors at right angles to t. */
export function across(t: V3): [V3, V3] {
  const ref: V3 = Math.abs(t[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0];
  const u = norm(cross(t, ref));
  return [u, cross(t, u)];
}
