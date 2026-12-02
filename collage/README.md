# collage

Bower forms and real plants as hand-cut collage: a snapshot from `../releases/` clad in pieces of our
own photographs, with plants cut out along their own silhouettes and torn on paper. After the cut-paper
collages on the Bower Rebirth board (Slabbinck, Webb, Dresmé, Pfeffer, Diehl), not its glitch work.
Nothing is generated: two local models only find edges and depth, and every pixel is a photograph's.

| Step | File | Makes |
|---|---|---|
| Cut a plant | `cutout.py <photo> library --id roses --mode depth --point 0.45,0.3` | `library/<id>.png` (RGBA, torn paper margin), `.json` (credit), `-check.jpg` |
| Photo patches | `textures.py <photos_dir> textures` | `textures/*.jpg` and `textures.json` (credits) |
| Clad a snapshot | `python -P serve.py`, open `http://127.0.0.1:5320/collage/still.html?variant=patches&save=bldg-patches` | `out/bldg-patches.png` (transparent) and `.json` (every member's foot and top on the page) |
| Compose | `compose.py recipes/still-02.json` | `out/still-02.jpg` and `.credits.json` |
| Arrange | `compose.py --cut bldg-patches` once, then `http://127.0.0.1:5320/collage/studio.html` | `recipes/<name>.json`; Render runs `compose.py` on it |

A recipe places each cut-out on a member (`"at": "R1.B1.arch.R:foot"`), at a share of the building's
height, in front of or behind it. The studio writes the same file: pick a cut-out, click near a member
(it snaps to the nearest foot or top), drag to nudge, wheel to size, `F` flip, `B` behind or in front,
`Del` remove, Render to see `compose.py`'s result.

**Models** (CPU, onnxruntime, put in `models/`):
- Depth Anything V2 Small, `onnx-community/depth-anything-v2-small`, `onnx/model.onnx` (99 MB), saved as `depth-anything-v2-small.onnx`
- SlimSAM, `Xenova/slimsam-77-uniform`, `onnx/vision_encoder.onnx` (23 MB) and `onnx/prompt_encoder_mask_decoder.onnx` (17 MB), saved as `slimsam-vision-encoder.onnx` and `slimsam-decoder.onnx`

Cut-outs from a wide photo: `--crop x0,y0,x1,y1` cuts from one part of it (its edges tear like the frame's), and `--sky` removes blue sky and cloud around branches and stalks. Who took every source photograph, and its licence, is in `CREDITS.md`.

`--mode depth` (the near layer joined to the point) gives the best plant silhouettes, stems and gaps
included; `--mode sam` outlines one object (a single flower); `both` joins them.

`still.html` loads three.js 0.160 from jsdelivr.
