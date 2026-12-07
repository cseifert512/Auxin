// The meadow look test. Like the studio, it uses the one copy of three.js and vite installed in
// Horti-code-ture/node_modules, through aliases, so these plants can later share a renderer with the
// plant kit's climbers and the building.
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = fileURLToPath(new URL('.', import.meta.url));
const repo = resolve(here, '../../..');
const slashed = (p) => p.replaceAll('\\', '/');
const horti = slashed(resolve(process.env.HORTI_DIR ?? resolve(repo, 'Horti-code-ture')));
const three = `${horti}/node_modules/three`;
// the sky: a CC0 Poly Haven HDRI kept (git-ignored) with the inhabited-room study; a gradient sky stands in without it
const hdr = resolve(repo, 'bower-blender/studies/inhabited-room/assets/polyhaven/hdris/meadow_2_2k.hdr');

export default {
  root: here,
  base: './',
  cacheDir: resolve(here, '.vite'),
  define: { __MEADOW_HDR__: JSON.stringify(existsSync(hdr) ? `/@fs/${slashed(hdr)}` : '') },
  resolve: {
    alias: [
      { find: /^three\/addons\/(.*)$/, replacement: `${three}/examples/jsm/$1` },
      { find: /^three$/, replacement: `${three}/build/three.module.js` },
    ],
  },
  server: { port: 5314, strictPort: true, fs: { allow: [repo] } },
  build: { target: 'es2023', outDir: resolve(here, 'dist'), emptyOutDir: true },
};
