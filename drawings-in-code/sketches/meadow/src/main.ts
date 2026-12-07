// The meadow look test: scene, light, post, controls.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { wind } from './wind.ts';
import { sun, TISSUE_HOOKS } from './light.ts';
import { view, type V3 } from './strand.ts';
import { horizon, layout, makeGround, plantBed } from './bed.ts';

declare const __MEADOW_HDR__: string;

const params = new URLSearchParams(location.search);
const canvas = document.getElementById('view') as HTMLCanvasElement;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, Number(params.get('dpr') ?? 1.25)));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.92;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;

const scene = new THREE.Scene();
const HAZE_COLOUR = new THREE.Color(0.42, 0.47, 0.5);
scene.fog = new THREE.FogExp2(HAZE_COLOUR, 0.02);
scene.background = HAZE_COLOUR.clone();

const camera = new THREE.PerspectiveCamera(40, 1, 0.03, 300);
camera.position.set(0, 1.25, 7.6);
const controls = new OrbitControls(camera, canvas);
controls.target.set(0, 0.75, 2.4);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.maxPolarAngle = Math.PI * 0.53;
controls.minDistance = 0.08;

// ---- light ------------------------------------------------------------------------------------------------------
const sunLight = new THREE.DirectionalLight(0xfff0dc, 3.0);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(4096, 4096);
const sc = sunLight.shadow.camera;
sc.left = -9.5; sc.right = 9.5; sc.top = 9.5; sc.bottom = -9.5; sc.near = 1; sc.far = 80;
sunLight.shadow.radius = 3;
sunLight.shadow.bias = -0.0002;
sunLight.shadow.normalBias = 0.012;
sunLight.target.position.set(0, 0, -1);
scene.add(sunLight, sunLight.target);
scene.environmentIntensity = 0.55;

let sunAz = -30;
let sunEl = 20;
let hdrSunAzimuth: number | null = null; // atan2(z, x) of the HDRI's own sun, in its own frame
function sunDir(): THREE.Vector3 {
  const az = sunAz * THREE.MathUtils.DEG2RAD;
  const el = sunEl * THREE.MathUtils.DEG2RAD;
  return new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el));
}
function updateSun(): void {
  const d = sunDir();
  sun.uSunDirWorld.value.copy(d);
  sunLight.position.copy(sunLight.target.position).addScaledVector(d, 40);
  // a low sun is warmer and weaker
  const low = THREE.MathUtils.smoothstep(sunEl, 2, 30);
  sunLight.color.setRGB(1.0, 0.8 + 0.15 * low, 0.6 + 0.3 * low);
  sunLight.intensity = 1.6 + 1.8 * low;
  if (hdrSunAzimuth !== null) {
    // turn the sky so its own sun stands where ours does
    const psi = Math.atan2(d.z, d.x);
    const rot = Number(params.get('skyflip') ?? 1) * (hdrSunAzimuth - psi);
    scene.backgroundRotation.set(0, rot, 0);
    horizon.uHorizonRot.value = rot;
    scene.environmentRotation.set(0, rot, 0);
  }
}

// ---- sky --------------------------------------------------------------------------------------------------------
const pmrem = new THREE.PMREMGenerator(renderer);
function gradientSky(): void {
  const sky = new THREE.Scene();
  const geo = new THREE.SphereGeometry(50, 32, 16);
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    uniforms: {},
    vertexShader: 'varying vec3 vD; void main(){ vD = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader:
      'varying vec3 vD; void main(){ float h = vD.y; vec3 top = vec3(0.32,0.48,0.78); vec3 hor = vec3(0.85,0.86,0.84); vec3 gnd = vec3(0.25,0.22,0.18);' +
      ' vec3 c = h > 0.0 ? mix(hor, top, pow(h, 0.6)) : mix(hor, gnd, pow(-h, 0.4)); gl_FragColor = vec4(c, 1.0); }',
  });
  sky.add(new THREE.Mesh(geo, mat));
  ground.material.fog = true;
  ground.material.needsUpdate = true;
  const env = pmrem.fromScene(sky, 0.02).texture;
  scene.environment = env;
  scene.background = new THREE.Color(0.78, 0.82, 0.86);
  setNote('Sky: gradient (the HDRI was not found).');
}
/** A small, soft copy of the sky (128 x 64), rows from the bottom up as a texture is read. */
function blurredSky(img: { data: Float32Array; width: number; height: number }): THREE.DataTexture {
  const W = 128, H = 64;
  const out = new Float32Array(W * H * 4);
  const cw = img.width / W, ch = img.height / H;
  for (let j = 0; j < H; j++) {
    for (let i = 0; i < W; i++) {
      let r = 0, g = 0, b = 0, n = 0;
      // each cell takes in its neighbours across, for a softer horizon
      for (let y = Math.floor((H - 1 - j) * ch); y < (H - j) * ch; y += 2) {
        for (let x = Math.floor((i - 1) * cw); x < (i + 2) * cw; x += 2) {
          const xx = ((x % img.width) + img.width) % img.width;
          const k = (y * img.width + xx) * 4;
          r += Math.min(img.data[k]!, 6); g += Math.min(img.data[k + 1]!, 6); b += Math.min(img.data[k + 2]!, 6);
          n++;
        }
      }
      const o = (j * W + i) * 4;
      out[o] = r / n; out[o + 1] = g / n; out[o + 2] = b / n; out[o + 3] = 1;
    }
  }
  const t = new THREE.DataTexture(out, W, H, THREE.RGBAFormat, THREE.FloatType);
  t.wrapS = THREE.RepeatWrapping;
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  return t;
}

function loadSky(): void {
  if (!__MEADOW_HDR__) return gradientSky();
  new HDRLoader().setDataType(THREE.FloatType).load(
    __MEADOW_HDR__,
    (tex) => {
      tex.mapping = THREE.EquirectangularReflectionMapping;
      // find the sky's own sun: the brightest texel in the upper half
      const img = tex.image as { data: Float32Array; width: number; height: number };
      let best = -1, bu = 0;
      for (let y = 0; y < img.height; y++) {
        for (let x = 0; x < img.width; x += 2) {
          const i = (y * img.width + x) * 4;
          const l = img.data[i]! + img.data[i + 1]! + img.data[i + 2]!;
          if (l > best) { best = l; bu = x / img.width; }
        }
      }
      hdrSunAzimuth = (bu - 0.5) * Math.PI * 2;
      // the haze takes the colour of the sky just above the horizon, so the ground fades into it
      const fog = new THREE.Color(0, 0, 0);
      let nf = 0;
      for (let y = Math.floor(img.height * (0.5 - 4 / 180)); y < img.height * (0.5 + 1 / 180); y++) {
        for (let x = 0; x < img.width; x += 4) {
          const i = (y * img.width + x) * 4;
          fog.r += Math.min(img.data[i]!, 4); fog.g += Math.min(img.data[i + 1]!, 4); fog.b += Math.min(img.data[i + 2]!, 4);
          nf++;
        }
      }
      fog.multiplyScalar(0.85 / nf);
      (scene.fog as THREE.FogExp2).color.copy(fog);
      scene.environment = pmrem.fromEquirectangular(tex).texture;
      horizon.uHorizon.value = blurredSky(img);
      horizon.uHorizonK.value = 0.8;
      scene.background = tex;
      scene.backgroundIntensity = 0.8;
      scene.backgroundBlurriness = 0.12;
      updateSun();
    },
    undefined,
    () => gradientSky(),
  );
}

// ---- the planting -----------------------------------------------------------------------------------------------
const t0 = performance.now();
const bed = plantBed(layout(params.get('bed') !== '0'));
scene.add(bed.root);
const ground = makeGround() as THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
scene.add(ground);
const buildMs = performance.now() - t0;

// ---- post: depth of field (optional) ----------------------------------------------------------------------------
let composer: EffectComposer | null = null;
let bokeh: BokehPass | null = null;
function makeComposer(): void {
  const size = renderer.getDrawingBufferSize(new THREE.Vector2());
  const rt = new THREE.WebGLRenderTarget(size.x, size.y, { type: THREE.HalfFloatType, samples: 4 });
  composer = new EffectComposer(renderer, rt);
  composer.addPass(new RenderPass(scene, camera));
  bokeh = new BokehPass(scene, camera, { focus: 5, aperture: 0.0009, maxblur: 0.006 });
  composer.addPass(bokeh);
  composer.addPass(new OutputPass());
  resize();
}

// ---- size -------------------------------------------------------------------------------------------------------
function resize(): void {
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  const px = renderer.getDrawingBufferSize(new THREE.Vector2()).y;
  view.uPixel.value = (2 * Math.tan((camera.fov * Math.PI) / 360)) / px;
  composer?.setPixelRatio(renderer.getPixelRatio());
  composer?.setSize(w, h);
}
window.addEventListener('resize', resize);
resize();

// ---- controls ---------------------------------------------------------------------------------------------------
const $ = <T extends HTMLElement>(id: string): T => document.getElementById(id) as T;
function setNote(s: string): void {
  const n = $('note');
  n.textContent = (n.textContent ? n.textContent + ' ' : '') + s;
}
if (!TISSUE_HOOKS.direct || !TISSUE_HOOKS.shadow) setNote('three.js moved the lines the thin-tissue light hangs on: stock lighting in part.');

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
function monthLabel(m: number): string {
  const i = Math.floor(m - 1) % 12;
  const f = m - Math.floor(m);
  return `${f < 0.34 ? 'early' : f < 0.67 ? 'mid' : 'late'} ${MONTHS[i]}`;
}
function bind(id: string, fmt: (v: number) => string, on: (v: number) => void): void {
  const el = $<HTMLInputElement>(id);
  const out = $(id + 'V');
  const set = (): void => {
    const v = Number(el.value);
    out.textContent = fmt(v);
    on(v);
  };
  el.addEventListener('input', set);
  const q = params.get(id);
  if (q !== null) el.value = q;
  set();
}
bind('sunAz', (v) => `${v.toFixed(0)}°`, (v) => { sunAz = v; updateSun(); });
bind('sunEl', (v) => `${v.toFixed(1)}°`, (v) => { sunEl = v; updateSun(); });
bind('wind', (v) => v.toFixed(2), (v) => { wind.uWind.value = v; });
bind('month', monthLabel, (v) => bed.setSeason(v));

let paused = params.get('pause') === '1';
const pauseBtn = $<HTMLButtonElement>('pause');
const syncPause = (): void => { pauseBtn.setAttribute('aria-pressed', String(paused)); };
pauseBtn.onclick = () => { paused = !paused; syncPause(); };
syncPause();

let dof = false;
const dofBtn = $<HTMLButtonElement>('dof');
dofBtn.onclick = () => {
  dof = !dof;
  dofBtn.setAttribute('aria-pressed', String(dof));
  if (dof && !composer) makeComposer();
};
$('bare').onclick = () => document.body.classList.add('bare');
$('unbare').onclick = () => document.body.classList.remove('bare');
window.addEventListener('keydown', (e) => { if (e.key === 'h' || e.key === 'H') document.body.classList.toggle('bare'); });

// ---- camera presets ---------------------------------------------------------------------------------------------
let walk: number | null = null; // walk-by: the time it began
const presetButtons = Array.from(document.querySelectorAll<HTMLButtonElement>('#presets button'));
function preset(name: string): void {
  walk = null;
  camera.fov = 40;
  const d = sunDir();
  const toSun = new THREE.Vector3(d.x, 0, d.z).normalize();
  if (name === 'specimens') {
    camera.position.set(0, 1.35, 5.7);
    controls.target.set(0, 0.78, 2.5);
    camera.fov = 46;
  } else if (name === 'sun') {
    // low, looking through the bed towards the sun, standing clear of the specimens
    const mid = new THREE.Vector3(0, 0, -2.0);
    const across = new THREE.Vector3(-toSun.z, 0, toSun.x);
    const specimens = bed.plants.filter((p) => p.specimen);
    let at = mid.clone().addScaledVector(toSun, -5.6);
    for (const shift of [0, 1, -1, 2, -2, 3, -3]) {
      const c = mid.clone().addScaledVector(toSun, -5.6).addScaledVector(across, shift * 0.9);
      if (specimens.every((p) => Math.hypot(p.x - c.x, p.z - c.z) > 1.4)) { at = c; break; }
    }
    camera.position.copy(at).setY(0.62);
    controls.target.copy(at).addScaledVector(toSun, 6).setY(1.2);
    camera.fov = 46;
  } else if (name === 'walk') {
    walk = performance.now();
    camera.fov = 50;
  } else if (name === 'head') {
    const heads = bed.specimenHeads.echinacea;
    const head = heads.reduce<V3 | null>((b, h) => (!b || h[1] > b[1] ? h : b), null) ?? [0, 0.8, 2.7];
    const t = new THREE.Vector3(head[0], head[1] - 0.02, head[2]);
    // three-quarters against the light, so the petals are lit through
    const side = toSun.clone().negate().applyAxisAngle(new THREE.Vector3(0, 1, 0), 0.75);
    camera.position.copy(t).addScaledVector(side, 0.3).add(new THREE.Vector3(0, -0.03, 0));
    controls.target.copy(t);
    camera.fov = 35;
  }
  camera.updateProjectionMatrix();
  resize();
  presetButtons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset['preset'] === name)));
}
presetButtons.forEach((b) => (b.onclick = () => preset(b.dataset['preset']!)));
controls.addEventListener('start', () => {
  walk = null;
  presetButtons.forEach((b) => b.setAttribute('aria-pressed', 'false'));
});
preset(params.get('view') ?? 'specimens');

// ---- loop -------------------------------------------------------------------------------------------------------
const stats = $('stats');
let frames = 0, fpsT = performance.now(), fps = 0;
let last = performance.now();
let running = false;
function frame(now: number): void {
  if (!running) return;
  requestAnimationFrame(frame);
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;
  if (!paused) wind.uTime.value += dt;
  if (walk !== null) {
    const t = (now - walk) / 1000;
    // to and fro along the front of the bed, easing at each end
    const x = -4.6 * Math.cos(t * 0.075);
    camera.position.set(x, 1.6, 1.6);
    controls.target.set(x + 1.6, 0.9, -1.6);
  }
  controls.update();
  if (dof && composer && bokeh) {
    // focus on the orbit target; a near subject gets a shallower field, as a lens would give it
    const focus = camera.position.distanceTo(controls.target);
    const u = bokeh.uniforms as Record<string, THREE.IUniform>;
    u['focus']!.value = focus;
    u['aperture']!.value = 0.0009 * THREE.MathUtils.clamp(2 / focus, 0.6, 4);
    composer.render(dt);
  } else {
    renderer.render(scene, camera);
  }
  frames++;
  if (now - fpsT > 500) {
    fps = (frames * 1000) / (now - fpsT);
    frames = 0;
    fpsT = now;
    const info = renderer.info.render;
    const c = bed.counts;
    stats.textContent = `${fps.toFixed(0)} fps · ${bed.instances.toLocaleString()} instances · ${(info.triangles / 1e6).toFixed(2)} M tris · plants ${c.calamagrostis}/${c.echinacea}/${c.veronicastrum}`;
  }
}
function start(): void {
  if (running || document.hidden) return;
  running = true;
  last = performance.now();
  requestAnimationFrame(frame);
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden) running = false;
  else start();
});

loadSky();
updateSun();
start();

// for checking from the console and from a headless browser
Object.assign(window, { meadow: { renderer, scene, camera, controls, bed, preset, buildMs, wind, setMonth: (m: number) => bed.setSeason(m) } });
console.info(`meadow: ${bed.instances} instances in ${bed.groups.length} groups, built in ${buildMs.toFixed(0)} ms`);
