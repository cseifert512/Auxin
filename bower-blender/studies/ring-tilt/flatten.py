"""Lay each variant's transparent renders on the sheet's ivory, for a lighter sheet: plan and elevation as RGB PNG, the view as JPEG.

    blender -b --factory-startup --python studies/ring-tilt/flatten.py [-- <study folder>]

The study folder is studies/ring-tilt unless another (studies/arch-lean) is named.

Writes v*/plan-sheet.png, elevation-sheet.png, view-sheet.jpg and inside-sheet.jpg beside the renders; the sheets use them when present.
"""
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(sys.argv[sys.argv.index("--") + 1]).resolve() if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 1 else Path(__file__).resolve().parent
IVORY = np.array([0xFA, 0xF8, 0xF0], dtype=np.float32) / 255.0

for folder in sorted(HERE.glob("v[0-9][0-9]*")):
    for name, fmt, ext in (("plan", "PNG", "png"), ("elevation", "PNG", "png"), ("view", "JPEG", "jpg"), ("inside", "JPEG", "jpg")):
        source = folder / f"{name}.png"
        if not source.exists():
            continue
        image = bpy.data.images.load(str(source))
        image.colorspace_settings.name = "Non-Color"  # work on the stored sRGB values as they are
        w, h = image.size
        px = np.empty(w * h * 4, dtype=np.float32)
        image.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)
        alpha = px[..., 3:4]
        px[..., :3] = px[..., :3] * alpha + IVORY * (1.0 - alpha)
        px[..., 3] = 1.0
        out = bpy.data.images.new(f"{folder.name}-{name}", w, h, alpha=False)
        out.colorspace_settings.name = "Non-Color"
        out.pixels.foreach_set(px.ravel())
        out.filepath_raw = str(folder / f"{name}-sheet.{ext}")
        out.file_format = fmt
        scene = bpy.context.scene
        scene.render.image_settings.file_format = fmt
        scene.render.image_settings.color_mode = "RGB"
        if fmt == "JPEG":
            scene.render.image_settings.quality = 90
        else:
            scene.render.image_settings.compression = 100
        out.save_render(out.filepath_raw, scene=scene)
        bpy.data.images.remove(image)
        bpy.data.images.remove(out)
