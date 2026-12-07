// Wind: shared uniforms and GLSL.
//
// Two kinds of motion, added together:
//   the push on a plant   a slow gust field that travels downwind over the ground (three scales of value noise,
//                         stretched across the wind so gusts arrive as fronts), plus a sway at the plant's own
//                         frequency so it leans in a gust and recovers past upright. It bends the whole plant as
//                         one field: a point at height h above the root moves by push * flex * h^2 / H, and drops a
//                         little so the stem keeps its length. Neighbours feel nearly the same gust, never the same sway.
//   the flutter of an organ  a quick wobble of one blade, culm, petal or spire, growing with the square of the way
//                         along it. Its frequency travels inside its seed (whole part: tenths of a radian a second),
//                         so anything riding on it can recompute exactly the same wobble at the point it sits on.
//
// Nothing rides by being moved after the fact: a leaf, a head or a floret is placed at rest on its parent, and moves by
// the plant's field at the height it sits at, plus its parent's flutter where it sits, plus its own. The parent's own
// vertices at that point move by exactly the same amount, so nothing detaches or slides.
import * as THREE from 'three';

export const wind = {
  uTime: { value: 0 },
  /** 0 calm .. 1 a strong breeze */
  uWind: { value: 0.45 },
  uWindDir: { value: new THREE.Vector2(0.8, -0.6).normalize() },
};

/** Encode an organ's flutter frequency (radians a second) into its seed, with a random fraction. */
export function flutterSeed(freq: number, rnd: number): number {
  return Math.round(freq * 10) + Math.min(0.999, Math.max(0, rnd));
}

export const WIND_GLSL = /* glsl */ `
uniform float uTime, uWind;
uniform vec2 uWindDir;

float mwHash( vec2 p ) { p = fract( p * vec2( 123.34, 456.21 ) ); p += dot( p, p + 45.32 ); return fract( p.x * p.y ); }
float mwNoise( vec2 p ) {
  vec2 i = floor( p ), f = fract( p );
  vec2 u = f * f * ( 3.0 - 2.0 * f );
  return mix( mix( mwHash( i ), mwHash( i + vec2( 1, 0 ) ), u.x ), mix( mwHash( i + vec2( 0, 1 ) ), mwHash( i + vec2( 1, 1 ) ), u.x ), u.y );
}
// how hard the wind blows at a place just now, 0..1
float gustAt( vec2 xz ) {
  vec2 q = xz - uWindDir * uTime * 2.4;
  vec2 a = vec2( dot( q, uWindDir ), dot( q, vec2( -uWindDir.y, uWindDir.x ) ) );
  float g = mwNoise( a * vec2( 0.16, 0.07 ) ) * 0.55 + mwNoise( a * vec2( 0.42, 0.22 ) + 7.3 ) * 0.3 + mwNoise( a * vec2( 1.1, 0.7 ) + 13.1 ) * 0.15;
  return smoothstep( 0.22, 0.82, g );
}
// the push on a plant rooted at root: leans downwind in gusts, sways at its own frequency
vec2 plantPush( vec2 root, float phase, float freq ) {
  float g = gustAt( root );
  float t = uTime * freq;
  float sway = sin( t + phase ) * 0.6 + sin( t * 1.73 + phase * 2.1 ) * 0.25 + sin( t * 0.43 + phase * 0.7 ) * 0.15;
  float along = 0.2 + 0.8 * g + sway * ( 0.18 + 0.5 * g );
  float across = ( sin( t * 0.71 + phase * 1.3 ) * 0.6 + sin( t * 1.9 + phase ) * 0.4 ) * ( 0.08 + 0.3 * g );
  return ( uWindDir * along + vec2( -uWindDir.y, uWindDir.x ) * across ) * uWind;
}
// the plant's field at height h above its root
vec3 fieldAt( float h, vec2 push, float H, float flex ) {
  h = max( h, 0.0 );
  vec2 d = push * flex * h * h / max( H, 0.1 );
  return vec3( d.x, -0.67 * dot( d, d ) / max( h, 0.05 ), d.y );
}
// one organ's flutter (multiply by its amplitude and the square of the way along it)
vec3 flut( float seed, float g ) {
  float f = floor( seed ) * 0.1;
  float r = fract( seed ) * 6.2832;
  float t = uTime * f;
  return vec3( sin( t + r ) * 0.7 + sin( t * 2.13 + r * 3.0 ) * 0.3,
               sin( t * 1.37 + r * 5.0 ) * 0.3,
               cos( t * 0.91 + r * 2.0 ) * 0.6 + sin( t * 2.71 + r * 7.0 ) * 0.3 ) * ( 0.2 + g ) * uWind;
}
`;
