# Ring tilt: a sheet of design options

Twelve Bowers for steering, from symmetric to boldly asymmetric, made only by changing design parameters
(the tilted rings in `../../README.md`, an off-centre crown, arches of different heights). Nothing is warped
after it is generated: every option goes through the same timber and joint generator.

`options-sheet.png` (A1 landscape at 150 dpi) and `options-sheet.pdf` are the sheet. Each option's
`v*/design.json` is a design file the rest of the model reads; `v*/build.json` is what Blender's full build
found (joints milled, meshes closed, overlaps left); `variants.json` is the labels and the pure-Python build.

```bash
cd bower-blender
python -I -B studies/ring-tilt/variants.py                                    # designs + build check, seconds
blender -b --factory-startup --python studies/ring-tilt/render.py -- v05     # milled build, three views, bower.glb
python -I -B studies/ring-tilt/sheet.py --fonts <folder with safiro-*.woff2>  # the sheet
```

The renders and the `.glb` files (about 4 MB each, for the collage tool) are made again by `render.py` and
are not in git. To use one in the collage (branch feat/collage), copy `v05/bower.glb` to
`collage/warped/ring-tilt.v05.glb` and open `still.html?glb=ring-tilt.v05&fit=1`. It is in glTF convention
(Y up), each mesh named by its member ID, as a snapshot's `bower.glb` is.
