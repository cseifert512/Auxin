// Haze: the finest parts of a plant, drawn as many tiny soft elements riding on strands.
//
// A grass panicle's spikelets, the bristles of a coneflower's cone, the florets of a Culver's root spire. Each is a
// small quad turned about its own axis to face the eye, with a soft spindle or disc for its shape. Edges are soft by
// coverage (alpha to coverage on the MSAA target), so there is nothing to sort and no hard cut-out rim. Each rides its
// strand exactly as a leaf does (mwRide in strand.ts): same field, same flutter at the point it sits on.
//
// Per instance (the Inst fields as haze reads them):
//   c[0]   where it sits on its strand at rest
//   c[1]   its axis at rest, direction times length
//   c[2]   its offset from the strand when the group is fully spread (a June panicle), as a vector
//   fold   how far its axis tilts outward with that spread
//   profile  0 spindle, 1 disc
// The group's lenByStage is its size by stage and widByStage its spread by stage.
import * as THREE from 'three';
import { BASE, type Program } from './strand.ts';

const HAZE_HEAD = /* glsl */ `
varying float vMwShape;
void mwMain( out vec3 P, out vec3 N ) {
  float st = mwStageOf();
  float size = mwAt4( uLenByStage, st ) * step( uDrop, iLife.x );
  float spread = mwAt4( uWidByStage, st );
  vec2 push = plantPush( iPlant.xz, iPlant.w, iPlantB.w );
  float g = gustAt( iPlant.xz );
  float rl = length( iP2.xyz );
  vec3 rdir = rl > 1e-6 ? iP2.xyz / rl : vec3( 0.0 );
  vec3 anchor = iP0.xyz + iP2.xyz * spread + mwRide( push, g ) + flut( iP0.w, g ) * iP2.w;
  float len = length( iP1.xyz );
  vec3 ax = normalize( iP1.xyz / max( len, 1e-6 ) + rdir * iShape.y * spread );
  len *= size;
  vec3 toCam = normalize( cameraPosition - anchor );
  vec3 sd = cross( ax, toCam );
  sd = length( sd ) > 1e-4 ? normalize( sd ) : normalize( cross( ax, vec3( 0.3, 1.0, 0.2 ) ) );
  float w = iP1.w * size;
  float minW = uMinPx * uPixel * distance( anchor, cameraPosition );
#ifdef MW_DEPTH
  minW = 0.0;
#endif
  float wd = max( w, minW * step( 1e-4, size ) );
  float ld = max( len, wd );
  vMwCover = wd > 0.0 ? clamp( ( w * len ) / ( wd * ld ), 0.0, 1.0 ) : 1.0;
  float s = position.x;
  float v = position.y;
  P = anchor + ax * ld * s + sd * v * wd * 0.5;
  vec3 outward = rl > 1e-6 ? rdir : ax;
  N = normalize( toCam * 0.55 + outward * 0.6 + sd * v * 0.45 + ax * ( s - 0.5 ) * 0.3 );
  vec3 col = mix( mwPalBase( st ), mwPalTip( st ), smoothstep( uTipRange.x, uTipRange.y, s ) ) * iTint.rgb;
  vMwCol = col * mwAO( P.y - iPlant.y );
  vMwSV = vec2( s, v );
  vMwShape = iShape.x;
}
`;

const SHAPE = /* glsl */ `
float mwShapeAlpha( vec2 sv, float shape ) {
  float x = sv.x * 2.0 - 1.0;
  if ( shape < 0.5 ) {
    float d = abs( sv.y ) / max( pow( max( 1.0 - x * x, 0.0 ), 0.75 ), 1e-3 );
    return 1.0 - smoothstep( 0.45, 1.0, d );
  }
  return 1.0 - smoothstep( 0.45, 1.0, length( vec2( x, sv.y ) ) );
}
`;

export const HAZE_PROGRAM: Program = {
  key: 'mw-haze',
  defines: {},
  vertexHead: HAZE_HEAD,
  fragHead: 'varying vec3 vMwCol; varying vec2 vMwSV; varying float vMwCover; varying float vMwShape; uniform float uVeins, uMidrib;' + SHAPE,
  fragColor: /* glsl */ `
    diffuseColor.rgb = vMwCol * ( 1.0 + uMidrib * ( 1.0 - abs( vMwSV.y ) ) );
    diffuseColor.a = vMwCover * mwShapeAlpha( vMwSV, vMwShape );
  `,
  depthHead: 'varying vec2 vMwSV; varying float vMwShape;' + SHAPE,
  depthFrag: `{ if ( mwShapeAlpha( vMwSV, vMwShape ) < 0.5 ) discard; }`,
};

export const hazeBase = (): THREE.BufferGeometry => BASE.quad();
