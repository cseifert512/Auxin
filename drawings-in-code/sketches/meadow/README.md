# Meadow: a look test for three perennials

A three.js page that has to show three garden plants are beautiful before any garden is planted with them:
Calamagrostis × acutiflora 'Karl Foerster', Echinacea pallida and Veronicastrum virginicum. There is one specimen of
each in front and a 10 x 5 m bed planted the Oudolf way behind. Sliders set the sun, the wind and the season.

## Run

From the top of the repository (Horti-code-ture must have had `npm install`):

```bash
node Horti-code-ture/node_modules/vite/bin/vite.js --config drawings-in-code/sketches/meadow/vite.config.js
```

Or start `meadow` from the top-level `.claude/launch.json`. It serves on http://localhost:5314.

URL options: `?bed=0` (specimens only), `?view=specimens|sun|walk|head`, `?month=6..14` (6 is 1 June, 14 is
1 March), `?pause=1`, `?dpr=1` (the pixel ratio cap; the default is 1.25). H hides the controls. To check types,
run `node ../../../Horti-code-ture/node_modules/typescript/bin/tsc --noEmit -p .` here.

## How it is made

- `src/strand.ts`: the one primitive. A strip along a cubic Bezier, built per instance in the vertex shader: a
  ribbon (blade, leaf, petal) or a tube (stem, culm, spire, cone). The file also holds the CPU side: curve tools,
  instance packing and the material factory.
- `src/wind.ts`: a gust field that travels over the ground, plus each organ's own flutter. A child organ (a leaf on a
  stem, a head, a floret) moves by the same field and its parent's flutter at the point where it sits, so it stays
  attached.
- `src/haze.ts`: the finest parts (spikelets, bristles, florets), drawn as soft quads that face the camera, with alpha
  to coverage on the MSAA canvas.
- `src/light.ts`: the light through thin tissue, spliced into three's standard material. It is written here on the
  model of the plant kit's `shaders.ts`, because the kit's `patch` is tied to its own organ programs.
- `src/species/*.ts`: one module per plant, each holding its numbers in one object (`NUMBERS`, with a `basis`).
- `src/bed.ts` lays out the plants and the ground. `src/main.ts` sets up the scene, light, depth of field and controls.

## What is provisional

- All plant dimensions are the designer's figures from general horticultural descriptions, unchecked. Figures
  marked "(drawing)" in each `NUMBERS` object were chosen by this sketch to make the drawing work, for example
  spikelets and florets drawn fewer and larger than life.
- The season timings (when panicles close, petals drop, florets open up the spire) and every colour were judged by
  eye. None was measured.
- The sky is the CC0 Poly Haven `meadow_2_2k.hdr` from `bower-blender/studies/inhabited-room/assets` (git-ignored).
  It is turned so that its sun lines up with the page's sun. A gradient sky stands in when the file is absent.
