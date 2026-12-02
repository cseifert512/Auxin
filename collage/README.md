# collage

Bower forms and real plants as hand-cut collage: a snapshot from `../releases/` clad in pieces of our
own photographs, with plants cut out along their own silhouettes and torn on paper. After the cut-paper
collages on the Bower Rebirth board (Slabbinck, Webb, Dresmé, Pfeffer, Diehl), not its glitch work.
Nothing is generated: two local models only find edges and depth, and every pixel is a photograph's.

**Bower Collage** is one page for the whole job: `python -P serve.py --photos <folder of your photos>`, then
open `http://127.0.0.1:5320/collage/`. Four steps across the top:

1. **Cut**: pick or drop a photo, click the plant (Alt-click what should not come). The cut shows as you
   click; Save puts it in the library with the photo's credit. *Whole plant* keeps everything as near as
   the click; *One flower* outlines one thing; *Remove the sky* for branches; *Frame a part* for wide shots.
2. **Arrange**: pick a cut-out (or drag it on) and click near the building: it holds on to the nearest
   member's foot or top. Drag, wheel to size, `F` flip, `B` behind, `Del`, `Ctrl+Z`. Sheets save themselves.
3. **Treat**: the picture filters (ten, from the Rebirth board, `effects.js`) on one piece, the building
   or the whole sheet. A treated piece or building is saved as a new version; the original stays.
4. **Export**: shape, paper, width; Make the image runs `compose.py` and the sheet's treatment, and lists
   the credits.

Behind the page, and usable alone:

| Step | File | Makes |
|---|---|---|
| Cut a plant | `cutout.py <photo> library --id roses --mode depth --point 0.45,0.3` | `library/<id>.png` (RGBA, torn paper margin), `.json` (credit) |
| Photo patches | `textures.py <photos_dir> textures` | `textures/*.jpg` and `textures.json` (credits) |
| Clad a snapshot | open `/collage/still.html?variant=patches&save=bldg-patches` on the server | `out/bldg-patches.png` and `.json` (every member's foot and top) |
| Compose | `compose.py recipes/still-02.json` | `out/still-02.jpg` and `.credits.json` |

**Models** (CPU, onnxruntime, put in `models/`):
- Depth Anything V2 Small, `onnx-community/depth-anything-v2-small`, `onnx/model.onnx` (99 MB), saved as `depth-anything-v2-small.onnx`
- SlimSAM, `Xenova/slimsam-77-uniform`, `onnx/vision_encoder.onnx` (23 MB) and `onnx/prompt_encoder_mask_decoder.onnx` (17 MB), saved as `slimsam-vision-encoder.onnx` and `slimsam-decoder.onnx`

Cut-outs from a wide photo: `--crop x0,y0,x1,y1` cuts from one part of it (its edges tear like the frame's), and `--sky` removes blue sky and cloud around branches and stalks. Who took every source photograph, and its licence, is in `CREDITS.md`.

`--mode depth` (the near layer joined to the point) gives the best plant silhouettes, stems and gaps
included; `--mode sam` outlines one object (a single flower); `both` joins them.

**Warped buildings** (`warp.py`): Blender bends a frozen snapshot for collage, never writing to `releases/`.
`blender -b --factory-startup -P warp.py -- six-bay-meadow-v2 spire --amount 1 --seed 3` writes
`warped/six-bay-meadow-v2.spire.glb`; warps are twist, bend, melt, burst, spire, wave, fold. Every member keeps its
name, so cut-outs still hold on to its foot and top. Clad one with
`/collage/still.html?glb=six-bay-meadow-v2.spire&variant=ink&fit=0.72&save=warp-spire` (`fit` frames the whole
building; `variant=living` drops the sky and sea patches, `ink` does the same in grey). Recipes `still-04` to `still-10`
are made from the seven warps. All finished stills are on the **Stills** page, `/collage/gallery.html`.

`still.html` loads three.js 0.160 from jsdelivr.
