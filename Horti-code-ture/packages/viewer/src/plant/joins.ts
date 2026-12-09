// Joins between stems, drawn (docs/LIVING_STRUCTURE_JOINS.md, step 2, "Drawing it"). The core gives each join where it
// is, its two stems and the days of its states (contract: RenderJoin); the adapter says what is drawn on a day
// (RenderTimeline.joinDraw). This module turns that into the picture:
//
//   lying over   at a crossed join the second stem is drawn lying over the first. The core lays both on their
//                supports' faces, so at a crossing of flush laths their tubes would pass through each other; a rod
//                crossed over another and bound to it bends over it. The upper stem rises from its support over
//                `JOIN_DRAWING.rideDiameters`, by as much as the lower stem is thick on the day.
//   the tie      a band wound twice round the two stems while it is on, and round the member behind them where they
//                lie on one (nothing can pass between a stem and the face it is pressed on, so a gardener ties the
//                crossing to the frame). Its loop is the size the data gives (`holdsMm`, the diameter of stem it
//                holds without pressing; not the band's width, which is `JOIN_DRAWING.tieBandMm`). While the stems are
//                thinner than that it hangs loose, slid down the crossing until it is snug where the stems and the
//                members part below it; once they are thicker it is sunk into their bark. It never enters timber. A
//                screwed join shows a screw head instead.
//   the bark     from grown over, the two stems' surfaces run into one another at the join: the wood program
//                (shaders.ts) draws each tube out to a smooth union of the two, which fills the crease between them
//                and nowhere stands proud of either tube. It is modest on purpose: it fills the crease only and adds
//                no bulge, because a join's own swelling is not known, so none is drawn.
//   a split      once a join has parted the closing goes and the upper stem is drawn a little apart from the lower.
//
// The two stems' wood is drawn by the wood program from a small texture of the joins (one row of eight texels per
// join, `uJoins`), so that the bend, the closing and the split follow the clock as the stems' thickening does. The
// tie and screw are built here on the CPU for the day shown.
import * as THREE from 'three';
import { type Block, type RenderData, type RenderJoin, type RenderStem, type Sourced, blockDistance, provisional } from '@horti/core';
import { hash2 } from '../util.ts';
import { type RenderTimeline, agedShare } from './adapter.ts';
import type { JoinZone } from './wood.ts';

const V3 = THREE.Vector3;
const TAU = Math.PI * 2;

/** The drawing's own numbers for a join. None is about the plant; each is a choice made for the picture, with its basis. */
export const JOIN_DRAWING: {
  rideDiameters: Sourced<number>;
  closingRadii: Sourced<number>;
  splitRadii: Sourced<number>;
  tieBandMm: Sourced<number>;
  tieThicknessMm: Sourced<number>;
  screwHeadMm: Sourced<number>;
} = {
  rideDiameters: provisional(
    8,
    "Over how many of the lower stem's diameters (its diameter at the end of the run) the upper stem of a crossed join is drawn rising from its support to lie over the lower one. The core lays both stems on their supports' faces; a rod crossed over another and bound to it bends over it. Chosen so the bend reads as gentle. A drawing assumption: nothing measured.",
    { range: [5, 12] },
  ),
  closingRadii: provisional(
    1,
    "How far the bark closing over a join is drawn to fill the crease between the two stems when it is full: the blending radius of a smooth union of the two stems' surfaces, as a share of the thinner stem's radius on the day. A join's own swelling is not known (docs/LIVING_STRUCTURE_JOINS.md; species/salix-alba/observations.json gives sections, not outlines), so the closing only fills the crease and adds no bulge of its own: a smooth union stands proud of neither tube except in the crease. Chosen to be modest. A drawing assumption.",
    { range: [0.5, 1.5] },
  ),
  splitRadii: provisional(
    0.3,
    "How far apart the two stems of a join that has parted are drawn, as a share of the lower stem's radius on the day, so that the split shows. A drawing assumption: nothing measured.",
    { range: [0.15, 0.5] },
  ),
  tieBandMm: provisional(
    12,
    "Width of the band of a tie as drawn, mm. The planting plan gives only the size of stem the tie holds (holdsMm), not the band. Soft stretch tie tapes and strap ties sold for young stems and canes are about 10 to 15 mm wide; rubber tree-tie straps for trunks are 25 to 38 mm. Judged from what is sold, not measured. A drawing assumption.",
    { range: [8, 25], unit: 'mm' },
  ),
  tieThicknessMm: provisional(
    2,
    'Thickness of the band of a tie as drawn, mm. Soft tie tapes and rubber strap ties are one to a few millimetres thick. A drawing assumption.',
    { range: [1, 4], unit: 'mm' },
  ),
  screwHeadMm: provisional(
    10,
    'Diameter of the head of a screw holding a join, mm: a common wood screw for stems a few centimetres thick. The planting plan names no screw. A drawing assumption.',
    { range: [8, 14], unit: 'mm' },
  ),
};

/** Texels per join in the joins texture. */
const ROW = 8;

/**
 * The joins texture, shared by every wood program (shaders.ts) as the clock is. Per join (one row, `ROW` texels):
 *   0 lower stem: its contact at the join (xyz), the day that point was born
 *   1 lower stem: its way along there (unit), its radius at the end of the run (m)
 *   2 lower stem: its way out from its support, how far the upper stem's contact already stands out beyond it (m)
 *   3, 4, 5 the upper stem as 0, 1, 2; 5.w is 1 where it lies over the lower (a crossed join), else 0
 *   6 the day's: how far the bark has closed (the blending radius, m), the split (m); the reach of the join along the
 *     stems (m), the reach of its close-set rings (m)
 *   7 the lower stem's anchor and phase in the wind, which the bound wood near the join and the tie move with
 */
export const joinUniforms = { uJoins: { value: emptyTexture() } };

function emptyTexture(): THREE.DataTexture {
  const t = new THREE.DataTexture(new Float32Array(ROW * 4), ROW, 1, THREE.RGBAFormat, THREE.FloatType);
  t.needsUpdate = true;
  return t;
}

/**
 * The GPU side of a join, used by the wood program in both its stages: the joins texture, the two stems as cylinders
 * near the join on the day shown (the upper raised over the lower), and the distance from a point to either surface.
 * Needs CLOCK_GLSL (adapter.ts) before it.
 */
export const JOIN_GLSL = /* glsl */ `
uniform highp sampler2D uJoins;
vec4 hortiJ( int slot, int row ) { return texelFetch( uJoins, ivec2( row, slot ), 0 ); }
int hortiSlot( float code ) { return int( floor( ( code - 1.0 ) / 4.0 + 0.001 ) ); }
float hortiS01( float x ) { float t = clamp( x, 0.0, 1.0 ); return t * t * ( 3.0 - 2.0 * t ); }
// the smooth union of two surfaces at distances a and b: never more than min(a, b), and equal to it beyond k of either
float hortiSmin( float a, float b, float k ) { float h = clamp( 0.5 + 0.5 * ( b - a ) / k, 0.0, 1.0 ); return mix( b, a, h ) - k * h * ( 1.0 - h ); }
struct HortiJoin { vec3 ca; vec3 ta; vec3 aa; float ra; vec3 cb; vec3 tb; vec3 ab; float rb; float lift; float k; float reach; int role; };
HortiJoin hortiJoin( float code ) {
  int slot = hortiSlot( code );
  HortiJoin j;
  j.role = int( code - 1.0 - float( slot ) * 4.0 + 0.5 );
  vec4 r0 = hortiJ( slot, 0 ); vec4 r1 = hortiJ( slot, 1 ); vec4 r2 = hortiJ( slot, 2 );
  vec4 r3 = hortiJ( slot, 3 ); vec4 r4 = hortiJ( slot, 4 ); vec4 r5 = hortiJ( slot, 5 ); vec4 r6 = hortiJ( slot, 6 );
  j.ca = r0.xyz; j.ta = r1.xyz; j.aa = r2.xyz; j.ra = stemRadius( r0.w, r1.w );
  j.cb = r3.xyz; j.tb = r4.xyz; j.ab = r5.xyz; j.rb = stemRadius( r3.w, r4.w );
  // the upper stem lies on the lower: its centre stands the lower's diameter (and any split) further out
  j.lift = r5.w > 0.5 ? max( 0.0, 2.0 * j.ra + r6.y - r2.w ) : 0.0;
  j.k = r6.x;
  j.reach = max( r6.z, 1e-4 );
  return j;
}
// how far the upper stem is raised at s along it from the join: all of the lift there, none at the join's reach
float hortiRise( HortiJoin j, float s ) { return j.lift * ( 1.0 - hortiS01( abs( s ) / j.reach ) ); }
// distance from q to the surface of the lower stem (which 0) or the upper (which 1) near the join, and the way out
float hortiDist( HortiJoin j, int which, vec3 q, out vec3 g ) {
  vec3 c;
  vec3 t;
  float r;
  if ( which == 0 ) {
    t = j.ta; r = j.ra; c = j.ca + j.aa * r;
  } else {
    t = j.tb; r = j.rb; c = j.cb + j.ab * ( r + hortiRise( j, dot( q - j.cb, t ) ) );
  }
  vec3 d = q - c;
  d -= t * dot( d, t );
  float l = length( d );
  g = l > 1e-9 ? d / l : j.aa;
  return l - r;
}
`;

/**
 * The vertex side: where a ring vertex near a join is drawn, and its normal. The upper stem (and what it bears near the
 * join) is raised; from grown over, each of the two tubes is drawn out along its own normal to the smooth union of the
 * two (hortiSmin), so that the bark runs from one into the other with no line between them. A vertex whose way
 * out would take it past the middle of the crease (nearer the other stem) is laid on the middle instead, where the
 * other stem's tube meets it: each tube draws its own side of the closing and the fragment stage keeps only that side.
 */
export const JOIN_VERTEX_GLSL = /* glsl */ `
vec3 hortiJoined( float code, vec3 centre, float r, float scale, float furrow, float alive, inout vec3 n ) {
  HortiJoin j = hortiJoin( code );
  if ( j.role >= 1 && j.lift > 0.0 ) {
    float s = dot( position - j.cb, j.tb );
    float w = 1.0 - hortiS01( abs( s ) / j.reach );
    if ( j.role == 2 ) w *= 1.0 - hortiS01( length( ( position - j.cb ) - j.tb * s ) / j.reach );
    centre += j.ab * j.lift * w;
    float u = abs( s ) / j.reach;
    float slope = u < 1.0 ? -sign( s ) * 6.0 * u * ( 1.0 - u ) / j.reach * j.lift : 0.0;
    if ( j.role == 1 ) n = normalize( n - j.tb * dot( n, j.ab ) * slope );
  }
  vec3 radial = normal;
  vec3 bare = centre + radial * ( r * scale * alive );
  vec3 furrowed = centre + radial * ( r * scale * furrow * alive );
  if ( j.role == 2 || j.k <= 1e-7 || alive < 0.5 ) return furrowed;
  int other = 1 - j.role;
  vec3 g;
  float d0 = hortiDist( j, other, bare, g );
  if ( d0 <= 0.0 || d0 >= j.k ) return furrowed;
  // out along the normal to the smooth union: on this stem's side of the crease it is never more than k / 4 out
  float lo = 0.0;
  float hi = 0.25 * j.k;
  for ( int i = 0; i < 14; i++ ) {
    float m = 0.5 * ( lo + hi );
    if ( hortiSmin( m, hortiDist( j, other, bare + radial * m, g ), j.k ) < 0.0 ) lo = m; else hi = m;
  }
  float t = hi;
  float dq = hortiDist( j, other, bare + radial * t, g );
  if ( dq >= t ) {
    float h = clamp( 0.5 + 0.5 * ( dq - t ) / j.k, 0.0, 1.0 );
    n = normalize( h * n + ( 1.0 - h ) * g );
    // the bark's furrows fade out where it closes over
    return mix( bare, furrowed, 1.0 - smoothstep( 0.0, 0.125 * j.k, t ) ) + radial * t;
  }
  // Past the middle of the crease (where the two stems are equally far): from where the way out crosses it, along
  // the middle out to where both stems are k / 4 away. That is the seam of the union, which the other stem's tube
  // reaches from its side, so the two meet there with no gap. Near where the two touch the way along the middle runs
  // sideways, so it is walked in short steps.
  lo = 0.0;
  hi = t;
  for ( int i = 0; i < 14; i++ ) {
    float m = 0.5 * ( lo + hi );
    if ( hortiDist( j, other, bare + radial * m, g ) > m ) lo = m; else hi = m;
  }
  vec3 q = bare + radial * lo;
  vec3 ga;
  vec3 gb;
  for ( int i = 0; i < 10; i++ ) {
    float da = hortiDist( j, j.role, q, ga );
    float db = hortiDist( j, other, q, gb );
    vec3 sum = ga + gb;
    float l = length( sum );
    vec3 m = l > 1e-4 ? sum / l : radial;
    float step = clamp( ( 0.25 * j.k - 0.5 * ( da + db ) ) * 2.0 / max( l, 0.05 ), -0.25 * j.k, 0.25 * j.k );
    vec3 apart = ga - gb;
    q += m * step - apart * ( ( da - db ) / max( dot( apart, apart ), 0.05 ) );
  }
  hortiDist( j, j.role, q, ga );
  hortiDist( j, other, q, gb );
  n = normalize( ga + gb + 1e-3 * radial );
  return q;
}
// the bound wood near a join moves in the wind with the lower stem, as the tie does
vec3 hortiJoinSway( float code, vec3 own, float flex ) {
  int slot = hortiSlot( code );
  vec4 a = hortiJ( slot, 7 );
  vec4 c = hortiJ( slot, 0 );
  vec4 r6 = hortiJ( slot, 6 );
  float w = 1.0 - hortiS01( distance( position, c.xyz ) / max( r6.z, 1e-4 ) );
  return mix( own, hostOffset( position, a.xyz, a.w, flex ), w );
}
`;

/** The fragment side: of the two tubes drawn out over the crease, each keeps only the side nearer its own stem. */
export const JOIN_FRAGMENT_GLSL = /* glsl */ `
if ( vJoin > 0.5 ) {
  HortiJoin hortiJ0 = hortiJoin( vJoin );
  if ( hortiJ0.role <= 1 && hortiJ0.k > 1e-7 ) {
    vec3 hortiG;
    float hortiOwn = hortiDist( hortiJ0, hortiJ0.role, vJoinP, hortiG );
    float hortiOther = hortiDist( hortiJ0, 1 - hortiJ0.role, vJoinP, hortiG );
    if ( hortiOwn - hortiOther > 0.02 * hortiJ0.k ) discard;
  }
}
`;

const three = (a: ArrayLike<number>, i: number, out = new V3()): THREE.Vector3 => out.set(a[3 * i]!, a[3 * i + 2]!, -a[3 * i + 1]!);

/** The way a stem runs at point `i` (three.js frame, unit), from points at least `span` m before and after it. */
function wayAt(s: RenderStem, i: number, span: number): THREE.Vector3 {
  const n = s.bornDay.length;
  const here = three(s.contact, i);
  let a = i;
  let b = i;
  while (a > 0 && three(s.contact, a).distanceTo(here) < span) a--;
  while (b < n - 1 && three(s.contact, b).distanceTo(here) < span) b++;
  const t = three(s.contact, b).sub(three(s.contact, a));
  return t.lengthSq() > 1e-18 ? t.normalize() : new V3(0, 1, 0);
}

interface End {
  stem: RenderStem;
  i: number;
  /** Index of the stem in the render data, for its phase in the wind (as wood.ts draws it). */
  index: number;
  contact: THREE.Vector3;
  way: THREE.Vector3;
  away: THREE.Vector3;
  finalR: number;
}

interface Slot {
  join: RenderJoin;
  lower: End;
  upper: End;
  /** A crossed join: the upper stem lies over the lower. */
  over: boolean;
  /** How far the upper stem's contact already stands out beyond the lower's (m). */
  standsOut: number;
  reach: number;
  fine: number;
  anchor: THREE.Vector3;
  phase: number;
  stiffDays: readonly [number, number];
  /** The members (and cables) the two stems lie on at the join: a tie goes round them too. */
  frame: FrameBlock[];
}

/** Collects a mesh's vertices: place, normal, and the anchor, phase, way out and sway of the stem it moves with. */
class Builder {
  readonly pos: number[] = [];
  readonly nor: number[] = [];
  readonly host: number[] = [];
  readonly sup: number[] = [];
  readonly idx: number[] = [];
  count = 0;
  vertex(p: THREE.Vector3, n: THREE.Vector3, slot: Slot, flex: number): number {
    this.pos.push(p.x, p.y, p.z);
    this.nor.push(n.x, n.y, n.z);
    this.host.push(slot.anchor.x, slot.anchor.y, slot.anchor.z, slot.phase);
    this.sup.push(slot.lower.away.x, slot.lower.away.y, slot.lower.away.z, flex);
    return this.count++;
  }
  /** Quads over a grid of `rows` x `cols` vertices from `first`, closed round its rows where `wrap`. */
  grid(first: number, rows: number, cols: number, wrap: boolean, flip: boolean): void {
    const span = wrap ? cols : cols - 1;
    for (let r = 0; r < rows - 1; r++) {
      for (let c = 0; c < span; c++) {
        const a = first + r * cols + c;
        const b = first + r * cols + ((c + 1) % cols);
        const d = a + cols;
        const e = b + cols;
        if (flip) this.idx.push(a, d, b, b, d, e);
        else this.idx.push(a, b, d, b, e, d);
      }
    }
  }
  geometry(): THREE.BufferGeometry {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(this.nor, 3));
    g.setAttribute('aHost', new THREE.Float32BufferAttribute(this.host, 4));
    g.setAttribute('aSup', new THREE.Float32BufferAttribute(this.sup, 4));
    g.setIndex(this.idx);
    g.computeBoundingSphere();
    return g;
  }
}

/** The convex hull of points in a plane (Andrew's monotone chain), anticlockwise. */
function hull(points: [number, number][]): [number, number][] {
  const p = [...points].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const cross = (o: [number, number], a: [number, number], b: [number, number]) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const lower: [number, number][] = [];
  for (const q of p) {
    while (lower.length >= 2 && cross(lower.at(-2)!, lower.at(-1)!, q) <= 0) lower.pop();
    lower.push(q);
  }
  const upper: [number, number][] = [];
  for (const q of p.reverse()) {
    while (upper.length >= 2 && cross(upper.at(-2)!, upper.at(-1)!, q) <= 0) upper.pop();
    upper.push(q);
  }
  return [...lower.slice(0, -1), ...upper.slice(0, -1)];
}

/**
 * `n` points evenly spaced round a closed polygon, anticlockwise, starting where the line x = `x0` leaves it on the
 * side furthest out from the support (greatest y): every strip of a band starts at the same place, over the stems,
 * also where the polygon has a flat top (the face of a member) whose highest corner jumps from one end to the other.
 */
function aroundEvenly(poly: [number, number][], n: number, x0: number): [number, number][] {
  let top = -1;
  let topY = -Infinity;
  let start: [number, number] = poly[0]!;
  for (let k = 0; k < poly.length; k++) {
    const q = poly[k]!;
    const r = poly[(k + 1) % poly.length]!;
    if ((q[0] - x0) * (r[0] - x0) > 0 || q[0] === r[0]) continue;
    const f = (x0 - q[0]) / (r[0] - q[0]);
    const y = q[1] + (r[1] - q[1]) * f;
    if (y > topY) {
      topY = y;
      top = k;
      start = [x0, y];
    }
  }
  if (top < 0) {
    top = 0;
    for (let k = 1; k < poly.length; k++) if (poly[k]![1] > poly[top]![1]) top = k;
    start = poly[top]!;
    top = (top + poly.length - 1) % poly.length;
  }
  // from the start, along the rest of its edge and round
  const p: [number, number][] = [start, ...poly.slice(top + 1), ...poly.slice(0, top + 1)];
  const lengths = p.map((q, k) => Math.hypot(p[(k + 1) % p.length]![0] - q[0], p[(k + 1) % p.length]![1] - q[1]));
  const total = lengths.reduce((x, y) => x + y, 0);
  const out: [number, number][] = [];
  let edge = 0;
  let before = 0;
  for (let k = 0; k < n; k++) {
    const at = (k / n) * total;
    while (edge < p.length - 1 && before + lengths[edge]! < at) before += lengths[edge++]!;
    const f = lengths[edge]! > 0 ? (at - before) / lengths[edge]! : 0;
    const q = p[edge]!;
    const r = p[(edge + 1) % p.length]!;
    out.push([q[0] + (r[0] - q[0]) * f, q[1] + (r[1] - q[1]) * f]);
  }
  return out;
}

/** Points round the band, and strips across it: drawing detail only. */
const BAND_AROUND = 96;
const BAND_ACROSS = 9;
const ELLIPSE_POINTS = 48;
const SCREW_AROUND = 24;
/** Turns of a tie round the two stems, each lying on the one before: drawing detail only. */
const BAND_TURNS = 2;
/** How far along each turn lies from the one before, as a share of the band's width: drawing detail only. */
const BAND_STEP = 0.18;
/** How far the inside of a tie is drawn off what it lies on, m, so that the two faces do not flicker: drawing detail only. */
const TIE_CLEARANCE_M = 0.0003;
/** How far down a crossing a loose tie may be drawn slid, as a share of the join's reach: drawing detail only. */
const TIE_SLIDE = 0.5;
/** The least share of their radius stems keep where a tie they have outgrown is drawn sunk into them: drawing detail only. */
const TIE_SUNK_KEEPS = 0.3;
/** Points round a round member's section: drawing detail only. */
const ROUND_POINTS = 24;

/** A straight piece of a member or cable the stems at a join lie on, in the three.js frame (from the core's `Block`). */
interface FrameBlock {
  a: THREE.Vector3;
  t: THREE.Vector3;
  u: THREE.Vector3;
  v: THREE.Vector3;
  len: number;
  hu: number;
  hv: number;
  round: boolean;
}

/** The perimeter of a closed polygon. */
function perimeter(poly: readonly [number, number][]): number {
  let l = 0;
  for (let k = 0; k < poly.length; k++) {
    const q = poly[k]!;
    const r = poly[(k + 1) % poly.length]!;
    l += Math.hypot(r[0] - q[0], r[1] - q[1]);
  }
  return l;
}

/** How near a stem's contact a member's face is for the stem to lie on it, m. Geometry, not a number about the plant. */
const LIES_ON_M = 0.003;

/**
 * How far off the nearest timber a stem's contact may stand and the tie still be put round that timber too, m: a stem
 * the gardener holds off the face (`TrainingPlan.offFaceM`) is tied to the member across the gap. Geometry, not a
 * number about the plant.
 */
const HELD_OFF_M = 0.15;
/** How far from a join's ends the pieces of the members it is tied to are taken, m: further than a tie reaches. Geometry. */
const FRAME_REACH_M = 0.4;

/**
 * The members or cables the ends of a join lie on, or are held off (either end, where they lie on different ones): for
 * each end, what is nearest its contact, and anything as near to a few millimetres. Every straight piece of those
 * members near the join is taken, not only the piece the contact is on, so that a plane through the join that runs
 * slant across a member meets it in whichever pieces it does: taking only the one piece, a strip of the band away from
 * the contact lost the member, and the band was drawn as a fin off the stems instead of round the member (until 9
 * December 2026). In the three.js frame.
 */
function frameAt(ends: readonly End[], blocks: readonly Block[]): FrameBlock[] {
  const core = (v: { x: number; y: number; z: number }) => new V3(v.x, v.z, -v.y);
  const held = ends.filter((e) => e.away.lengthSq() > 0.25).map((e) => ({ x: e.contact.x, y: -e.contact.z, z: e.contact.y }));
  const hosts = new Set<string>();
  for (const at of held) {
    const near = blocks.map((b) => ({ b, d: blockDistance(b, at) }));
    const least = Math.min(...near.map((n) => n.d));
    if (least > HELD_OFF_M) continue;
    for (const n of near) if (n.d < least + LIES_ON_M) hosts.add(n.b.hostId);
  }
  const out: FrameBlock[] = [];
  for (const b of blocks) {
    if (!hosts.has(b.hostId) || !held.some((at) => blockDistance(b, at) < FRAME_REACH_M)) continue;
    out.push({ a: core(b.a), t: core(b.t), u: core(b.u), v: core(b.v), len: b.len, hu: b.hu, hv: b.hv, round: b.round });
  }
  return out;
}

/**
 * Everything drawn for the joins of one run: the slots of the joins texture, where each stem stands at a join (for
 * wood.ts), and the tie and screw meshes for the day shown.
 */
export class JoinRig {
  readonly group = new THREE.Group();
  /** By stem id: where it stands at a join, for buildWoodGeometry. */
  readonly zones = new Map<string, JoinZone[]>();
  readonly texture: THREE.DataTexture;
  private readonly slots: Slot[] = [];
  private readonly data: Float32Array;
  private readonly tie: THREE.Mesh;
  private readonly screw: THREE.Mesh;
  private shownDay = NaN;

  /**
   * `blocks`: the timber and cables of the Bower the run was grown on (the core's `Timber.blocks`). Given, a tie goes
   * round the member the stems lie on as well as the stems; left out, round the stems alone.
   */
  constructor(run: RenderData, materials: { tie: THREE.Material; screw: THREE.Material; depth: THREE.Material }, stiffDaysOf: (plantId: string) => readonly [number, number], blocks: readonly Block[] = []) {
    this.group.name = 'joins';
    const byId = new Map(run.stems.map((s, index) => [s.id, { s, index }]));
    const endOf = (e: RenderJoin['ends'][number]): End | null => {
      const found = byId.get(e.stemId);
      if (!found || e.stemPoint < 0 || e.stemPoint >= found.s.bornDay.length) return null;
      const { s, index } = found;
      const i = e.stemPoint;
      const finalR = s.radiusMm[i]! / 1000;
      return { stem: s, i, index, contact: three(s.contact, i), way: wayAt(s, i, Math.max(0.02, 2 * finalR)), away: three(s.away, i).normalize(), finalR };
    };
    for (const join of run.joins ?? []) {
      const lower = endOf(join.ends[0]);
      const upper = endOf(join.ends[1]);
      if (!lower || !upper) continue;
      const over = join.how === 'crossed';
      const reach = JOIN_DRAWING.rideDiameters.value! * 2 * Math.max(lower.finalR, 0.004);
      const sin = Math.max(0.3, new V3().crossVectors(lower.way, upper.way).length());
      const fine = (lower.finalR + upper.finalR + JOIN_DRAWING.closingRadii.value! * Math.min(lower.finalR, upper.finalR)) / sin + Math.max(lower.finalR, upper.finalR);
      const a0 = lower.stem;
      const anchor = three(a0.contact, 0).addScaledVector(three(a0.away, 0), a0.radiusMm[0]! / 1000);
      const slot: Slot = {
        join,
        lower,
        upper,
        over,
        standsOut: new V3().subVectors(upper.contact, lower.contact).dot(lower.away),
        reach,
        fine: Math.min(fine, reach),
        anchor,
        phase: hash2(lower.index, 17),
        stiffDays: stiffDaysOf(lower.stem.plantId),
        frame: frameAt([lower, upper], blocks),
      };
      const at = this.slots.length;
      this.slots.push(slot);
      const step = Math.max(0.0008, Math.min(lower.finalR, upper.finalR) / 6);
      const zone = (end: End, role: 0 | 1 | 2): JoinZone => ({ slot: at, role, centre: end.contact.clone(), reach, fine: slot.fine, step, bendStep: reach / 8 });
      this.addZone(lower.stem.id, zone(lower, 0));
      this.addZone(upper.stem.id, zone(upper, 1));
      // what the upper stem bears near the join rises with it
      if (over) {
        for (const s of run.stems) {
          if (s.parentId !== upper.stem.id || s.bornDay.length === 0) continue;
          let near = Infinity;
          for (let k = 0; k < s.bornDay.length; k++) near = Math.min(near, three(s.contact, k).distanceTo(upper.contact));
          if (near < reach) this.addZone(s.id, zone(upper, 2));
        }
      }
    }
    this.data = new Float32Array(Math.max(1, this.slots.length) * ROW * 4);
    this.slots.forEach((s, at) => {
      const put = (row: number, v: THREE.Vector3, w: number) => this.data.set([v.x, v.y, v.z, w], (at * ROW + row) * 4);
      put(0, s.lower.contact, s.lower.stem.bornDay[s.lower.i]!);
      put(1, s.lower.way, s.lower.finalR);
      put(2, s.lower.away, s.standsOut);
      put(3, s.upper.contact, s.upper.stem.bornDay[s.upper.i]!);
      put(4, s.upper.way, s.upper.finalR);
      put(5, s.upper.away, s.over ? 1 : 0);
      this.data.set([0, 0, s.reach, s.fine], (at * ROW + 6) * 4);
      put(7, s.anchor, s.phase);
    });
    this.texture = new THREE.DataTexture(this.data, ROW, Math.max(1, this.slots.length), THREE.RGBAFormat, THREE.FloatType);
    this.texture.needsUpdate = true;
    this.tie = new THREE.Mesh(new THREE.BufferGeometry(), materials.tie);
    this.tie.name = 'joins:ties';
    this.screw = new THREE.Mesh(new THREE.BufferGeometry(), materials.screw);
    this.screw.name = 'joins:screws';
    for (const m of [this.tie, this.screw]) {
      m.castShadow = m.receiveShadow = true;
      m.frustumCulled = false;
      m.customDepthMaterial = materials.depth;
      this.group.add(m);
    }
  }

  private addZone(stemId: string, zone: JoinZone): void {
    let list = this.zones.get(stemId);
    if (!list) this.zones.set(stemId, (list = []));
    list.push(zone);
  }

  /** Joins drawn: those whose two stems the data has. */
  get count(): number {
    return this.slots.length;
  }

  /** Vertices of the tie and screw meshes as last built. */
  get tieVertices(): number {
    return this.tie.geometry.getAttribute('position')?.count ?? 0;
  }
  get screwVertices(): number {
    return this.screw.geometry.getAttribute('position')?.count ?? 0;
  }

  /** The closing (blending radius, m) and split (m) written for join `at` on the day last shown. */
  dayOf(at: number): { closing: number; split: number } {
    return { closing: this.data[(at * ROW + 6) * 4]!, split: this.data[(at * ROW + 6) * 4 + 1]! };
  }

  /** Show the joins as they are on `day`: the texture's day row, and the ties and screws. */
  update(t: RenderTimeline, day: number): void {
    joinUniforms.uJoins.value = this.texture;
    if (day === this.shownDay) return;
    this.shownDay = day;
    const ties = new Builder();
    const screws = new Builder();
    this.slots.forEach((s, at) => {
      const draw = t.joinDraw(s.join, day);
      const ra = t.stemRadiusM(s.lower.stem, s.lower.i, day);
      const rb = t.stemRadiusM(s.upper.stem, s.upper.i, day);
      const closing = draw.closed * JOIN_DRAWING.closingRadii.value! * Math.min(ra, rb);
      const split = draw.parted ? JOIN_DRAWING.splitRadii.value! * ra : 0;
      this.data[(at * ROW + 6) * 4] = closing;
      this.data[(at * ROW + 6) * 4 + 1] = split;
      if (ra <= 0 || rb <= 0) return;
      const lift = s.over ? Math.max(0, 2 * ra + split - s.standsOut) : 0;
      const flex = 1 - agedShare(day - s.lower.stem.bornDay[s.lower.i]!, s.stiffDays);
      const ca = s.lower.contact.clone().addScaledVector(s.lower.away, ra);
      const cb = s.upper.contact.clone().addScaledVector(s.upper.away, rb + lift);
      if (draw.tieHoldsM !== null) this.band(ties, s, ra, rb, lift, draw.tieHoldsM, flex);
      if (draw.screw) this.screwHead(screws, s, cb, rb, flex);
    });
    this.texture.needsUpdate = true;
    this.tie.geometry.dispose();
    this.tie.geometry = ties.geometry();
    this.screw.geometry.dispose();
    this.screw.geometry = screws.geometry();
  }

  /**
   * The tie: a band `JOIN_DRAWING.tieBandMm` wide wound BAND_TURNS times round the two stems and the member behind
   * them, each turn lying on the one before and stepped a little along it. At a crossing it goes round the waist of the
   * crossing, its width along the line that halves the narrower angle between the stems; side by side, round both.
   *
   * Its loop is as long as a snug one round the stems and member at the waist, and as much longer as a loop round a
   * stem `holds` thick (the data's `holdsMm`: the diameter of stem it holds without pressing) is than one round the
   * thicker stem. Where the stems are thinner the loop is longer than what it goes round, and hangs: it is
   * drawn slid down the crossing until it is snug where the stems and the members part below the waist, and any slack
   * left over stands evenly off them. Where the stems are thicker it is drawn sunk into their bark, never into the
   * member. Each strip across the band is pulled round the sections of the stems and members in its own plane (their
   * convex hull), so it follows them as they part across its width.
   */
  private band(b: Builder, s: Slot, ra: number, rb: number, lift: number, holds: number, flex: number): void {
    // tied to the frame as well, it moves with the frame: not at all
    if (s.frame.length) flex = 0;
    const out = s.lower.away;
    const flat = (v: THREE.Vector3) => v.clone().addScaledVector(out, -v.dot(out)).normalize();
    const ta = flat(s.lower.way);
    let tb = flat(s.upper.way);
    if (ta.dot(tb) < 0) tb = tb.negate();
    const width = JOIN_DRAWING.tieBandMm.value! / 1000;
    const thick = JOIN_DRAWING.tieThicknessMm.value! / 1000;
    const crossed = s.join.how === 'crossed' && ta.dot(tb) < 0.995;
    const across = crossed ? ta.clone().add(tb).normalize() : ta.clone();
    const along = crossed ? ta.clone().sub(tb).normalize() : new V3().crossVectors(out, ta).normalize();
    // the band is built in the frame (along, out, across), and its faces wound for one that is right-handed: at a
    // crossing, which of the two stems is the lower decides which way `along` points, and the other way the band was
    // wound inside out, so that only its inside and its edges were drawn (a sliver at the waist) until 9 December 2026
    if (new V3().crossVectors(along, out).dot(across) < 0) along.negate();
    // down the crossing, where the stems and members part below it: a loose tie slides that way
    const down = crossed && Math.abs(across.y) > 0.3 ? -Math.sign(across.y) : 0;
    const ca = s.lower.contact.clone().addScaledVector(out, ra);
    // the two stems as drawn on the day (the upper lifted over the lower by the wood program's `lift`), each with
    // `keep` of its radius where the tie is sunk into it
    const today = (keep: number) => [
      { c: s.lower.contact.clone().addScaledVector(out, ra), t: ta, r: ra * keep },
      { c: s.upper.contact.clone().addScaledVector(s.upper.away, rb + lift), t: tb, r: rb * keep },
    ];
    // the outline round the stems and members in the plane `d` along `across` from the waist, in that plane's frame:
    // x along `along`, y out from the support, from the point `d` along `across` from `ca`
    const outline = (d: number, stems: { c: THREE.Vector3; t: THREE.Vector3; r: number }[]): [number, number][] => {
      const o = ca.clone().addScaledVector(across, d);
      const pts: [number, number][] = [];
      for (const st of stems) {
        // where the stem's centre line crosses the plane, and its section there: an ellipse, longer the more the stem
        // lies across the plane (held to four radii where it all but lies in it)
        const tv = st.t.dot(across);
        const lean = Math.sign(tv || 1) * Math.max(Math.abs(tv), 0.25);
        const rel = new V3().subVectors(st.c, o);
        const k = -rel.dot(across) / lean;
        const x = rel.dot(along) + k * st.t.dot(along);
        const y = rel.dot(out) + k * st.t.dot(out);
        const rx = st.r / Math.abs(lean);
        for (let e = 0; e < ELLIPSE_POINTS; e++) pts.push([x + rx * Math.cos((e / ELLIPSE_POINTS) * TAU), y + st.r * Math.sin((e / ELLIPSE_POINTS) * TAU)]);
      }
      for (const f of s.frame) {
        // the member's section in the plane: its own section carried along it on to the plane
        const nt = f.t.dot(across);
        if (Math.abs(nt) < 0.2) continue;
        const corners: [number, number][] = f.round
          ? Array.from({ length: ROUND_POINTS }, (_, e) => [f.hu * Math.cos((e / ROUND_POINTS) * TAU), f.hv * Math.sin((e / ROUND_POINTS) * TAU)])
          : [[f.hu, f.hv], [-f.hu, f.hv], [-f.hu, -f.hv], [f.hu, -f.hv]];
        for (const [cu, cv] of corners) {
          const q = f.a.clone().addScaledVector(f.u, cu).addScaledVector(f.v, cv);
          const at = q.addScaledVector(f.t, new V3().subVectors(o, q).dot(across) / nt);
          const on = new V3().subVectors(at, f.a).dot(f.t);
          if (on < -0.002 || on > f.len + 0.002) continue;
          const rel = at.sub(o);
          pts.push([rel.dot(along), rel.dot(out)]);
        }
      }
      return hull(pts);
    };
    // snug round the stems and members at the waist, and the room it gives the thicker stem: a loop that holds a stem
    // `holds` thick without pressing is longer than a snug one round a thinner stem by the difference of their girths
    const loop = perimeter(outline(0, today(1))) + Math.PI * (holds - 2 * Math.max(ra, rb));
    // where it hangs, and how far it is sunk into stems that have outgrown it
    let slid = 0;
    let keep = 1;
    const snugAt = (d: number) => perimeter(outline(down * d, today(1))) - loop;
    if (snugAt(0) > 0) {
      let lo = TIE_SUNK_KEEPS;
      let hi = 1;
      for (let i = 0; i < 20; i++) {
        const m = (lo + hi) / 2;
        if (perimeter(outline(0, today(m))) > loop) hi = m;
        else lo = m;
      }
      keep = lo;
    } else if (down !== 0) {
      let lo = 0;
      let hi = TIE_SLIDE * s.reach;
      if (snugAt(hi) < 0) lo = hi;
      else
        for (let i = 0; i < 24; i++) {
          const m = (lo + hi) / 2;
          if (snugAt(m) < 0) lo = m;
          else hi = m;
        }
      slid = lo;
    }
    const stems = today(keep);
    // slack the slide did not take up (where it could slide no further, or not at all) stands evenly off what the band
    // goes round, the same all across it: a band does not flare at one edge
    const loose = Math.max(0, loop - perimeter(outline(down * slid, stems))) / TAU;
    // where each strip's points start: over the middle of the two stems where they cross the strip's plane
    const crossX = (d: number) => {
      const o = ca.clone().addScaledVector(across, d);
      let x = 0;
      for (const st of stems) {
        const rel = new V3().subVectors(st.c, o);
        const tv = st.t.dot(across);
        const lean = Math.sign(tv || 1) * Math.max(Math.abs(tv), 0.25);
        x += (rel.dot(along) - (rel.dot(across) / lean) * st.t.dot(along)) / stems.length;
      }
      return x;
    };
    // each turn a little along from the one before, as a band wound on is, so that the turns show
    const shift = (t: number) => (t - (BAND_TURNS - 1) / 2) * BAND_STEP * width;
    for (let turn = 0; turn < BAND_TURNS; turn++) {
      const outer: THREE.Vector3[][] = [];
      const inner: THREE.Vector3[][] = [];
      const normals: THREE.Vector3[][] = [];
      for (let j = 0; j < BAND_ACROSS; j++) {
        const w = (j / (BAND_ACROSS - 1) - 0.5) * width + shift(turn);
        const d = down * slid + w;
        // out by the thickness of the turns it lies on, and down to what is under them where it runs past their edge
        let over = 0;
        for (let t = 0; t < turn; t++) over += thick * (1 - THREE.MathUtils.smoothstep(Math.abs(w - shift(t)) - width / 2, 0, 2 * thick));
        const poly = outline(d, stems);
        const ring = aroundEvenly(poly, BAND_AROUND, crossX(d));
        const origin = ca.clone().addScaledVector(across, d);
        const rowOut: THREE.Vector3[] = [];
        const rowIn: THREE.Vector3[] = [];
        const rowN: THREE.Vector3[] = [];
        for (let k = 0; k < BAND_AROUND; k++) {
          const prev = ring[(k + BAND_AROUND - 1) % BAND_AROUND]!;
          const next = ring[(k + 1) % BAND_AROUND]!;
          // outward normal of an anticlockwise outline: the tangent turned clockwise
          let nx = next[1] - prev[1];
          let ny = -(next[0] - prev[0]);
          const l = Math.hypot(nx, ny) || 1;
          nx /= l;
          ny /= l;
          const [x, y] = ring[k]!;
          const at = (by: number) => origin.clone().addScaledVector(along, x + nx * by).addScaledVector(out, y + ny * by);
          const base = TIE_CLEARANCE_M + loose + over;
          rowIn.push(at(base));
          rowOut.push(at(base + thick));
          rowN.push(along.clone().multiplyScalar(nx).addScaledVector(out, ny).normalize());
        }
        outer.push(rowOut);
        inner.push(rowIn);
        normals.push(rowN);
      }
      // outer face, inner face, and the two edges
      const outerAt = b.count;
      for (let j = 0; j < BAND_ACROSS; j++) for (let k = 0; k < BAND_AROUND; k++) b.vertex(outer[j]![k]!, normals[j]![k]!, s, flex);
      b.grid(outerAt, BAND_ACROSS, BAND_AROUND, true, false);
      const innerAt = b.count;
      for (let j = 0; j < BAND_ACROSS; j++) for (let k = 0; k < BAND_AROUND; k++) b.vertex(inner[j]![k]!, normals[j]![k]!.clone().negate(), s, flex);
      b.grid(innerAt, BAND_ACROSS, BAND_AROUND, true, true);
      for (const [j, sign] of [[0, -1], [BAND_ACROSS - 1, 1]] as const) {
        const edgeAt = b.count;
        const n = across.clone().multiplyScalar(sign);
        for (let k = 0; k < BAND_AROUND; k++) b.vertex(inner[j]![k]!, n, s, flex);
        for (let k = 0; k < BAND_AROUND; k++) b.vertex(outer[j]![k]!, n, s, flex);
        // wound to face `n`: from the inner ring to the outer, round the way the band goes, faces against `across`
        b.grid(edgeAt, 2, BAND_AROUND, true, sign > 0);
      }
    }
  }

  /** A screw's pan head on the upper stem over the join, pressed a little into the bark. */
  private screwHead(b: Builder, s: Slot, cb: THREE.Vector3, rb: number, flex: number): void {
    const out = s.upper.away;
    const r = JOIN_DRAWING.screwHeadMm.value! / 2000;
    const h = 0.3 * 2 * r;
    const sink = 0.1 * 2 * r;
    const base = cb.clone().addScaledVector(out, rb);
    const e1 = s.upper.way.clone().addScaledVector(out, -s.upper.way.dot(out)).normalize();
    const e2 = new V3().crossVectors(out, e1);
    // profile from the middle of the dome to the rim and down into the bark: (radius, height)
    const profile: [number, number][] = [
      [0, h],
      [0.5 * r, 0.93 * h],
      [0.8 * r, 0.75 * h],
      [0.97 * r, 0.4 * h],
      [r, 0.15 * h],
      [r, -sink],
    ];
    const first = b.count;
    for (let p = 0; p < profile.length; p++) {
      const [pr, ph] = profile[p]!;
      const [qr, qh] = profile[Math.min(profile.length - 1, p + 1)]!;
      const [or, oh] = profile[Math.max(0, p - 1)]!;
      // the profile's normal, from its neighbours
      const tr = qr - or;
      const th = qh - oh;
      for (let k = 0; k < SCREW_AROUND; k++) {
        const a = (k / SCREW_AROUND) * TAU;
        const radial = e1.clone().multiplyScalar(Math.cos(a)).addScaledVector(e2, Math.sin(a));
        const pos = base.clone().addScaledVector(radial, pr).addScaledVector(out, ph);
        const n = radial.clone().multiplyScalar(th).addScaledVector(out, -tr).normalize();
        if (p === 0) n.copy(out);
        b.vertex(pos, n, s, flex);
      }
    }
    b.grid(first, profile.length, SCREW_AROUND, true, true);
  }

  dispose(): void {
    this.tie.geometry.dispose();
    this.screw.geometry.dispose();
    this.texture.dispose();
    if (joinUniforms.uJoins.value === this.texture) joinUniforms.uJoins.value = emptyTexture();
  }
}
