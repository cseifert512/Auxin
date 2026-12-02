"""Put the twelve variants on one sheet of design options: options-sheet.png (A1 landscape at 150 dpi) and options-sheet.pdf.

    python -I -B studies/ring-tilt/sheet.py --fonts <folder holding safiro-*.woff2> [--browser <chrome or edge>]

Reads variants.json (labels, what the build found) and each variant's plan.png, elevation.png and view.png (render.py).
Writes sheet.html beside them and prints it with a headless Chrome or Edge. Without --fonts the labels fall back to
the system sans. The fonts are not in this repository.
"""
import html
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
W, H = 4967, 3508  # A1 landscape at 150 dpi
PX_PER_M = 25  # plans and elevations: 400 px for the 16 m every render shows
BAND = {"symmetric": "Symmetric", "gentle": "Gentle asymmetry", "bold": "Bold asymmetry"}
BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "google-chrome",
    "chromium",
]


def art(vid: str, name: str) -> str:
    """The render flattened onto the paper by flatten.py if there is one (a lighter sheet), else the transparent render."""
    for flat in (f"{name}-sheet.png", f"{name}-sheet.jpg"):
        if (HERE / vid / flat).exists():
            return flat
    return f"{name}.png"


def card(vid: str, entry: dict) -> str:
    build = entry.get("build", {})
    found = []
    if "error" in entry:
        found.append(f"Did not build: {html.escape(entry['error'])}")
    else:
        found.append(f"{build['members']} members, {build['joints']['joints']} joints")
        if build["collisions"]:
            found.append(f"{len(build['collisions'])} members collide")
        reasons = {"the two run alongside each other here; no lap is set out": "where two members run alongside, to detail (the baseline has 12)",
                   "four members meet here: each of these two is already cut from both faces, so this lap needs its own detail": "need their own detail: four members meet"}
        milled = HERE / vid / "build.json"
        if milled.exists():
            done = json.loads(milled.read_text(encoding="utf-8"))
            if not done.get("ok"):
                found.append("Blender build failed")
            elif done.get("detail") == "full":
                c = done["blender_checks"]
                clean = "closed" if c["meshes_closed"] else "NOT closed"
                seen = c["mesh_intersections_in_scene"]
                clashes = seen["clashes"]
                word = "overlap" if len(clashes) == 1 else "overlaps"
                clash = f"{len(clashes)} {word} by up to {max(x[2] for x in clashes):g} mm" if clashes else "no clashes"
                found.append(f"Milled in Blender: every member {clean}, {clash}, {seen['lattice_pairs_still_intersecting']} laps not cut clean (baseline 12)")
        for reason, count in build["review_reasons"].items():
            found.append(f"{count} {'joint' if count == 1 else 'joints'} {reasons.get(reason, html.escape(reason))}")
    return f"""
    <section class="card">
      <header><span class="id">{vid.upper()}</span><span class="band {entry['band']}">{BAND[entry['band']]}</span></header>
      <img class="view" src="{vid}/{art(vid, 'view')}" alt="">
      <div class="lower">
        <div class="drawings" title="Plan, north up; elevation from the south">
          <img class="plan" src="{vid}/{art(vid, 'plan')}" alt="Plan">
          <img class="elev" src="{vid}/{art(vid, 'elevation')}" alt="Elevation">
        </div>
        <div class="words">
          <h2>{html.escape(entry['title'])}</h2>
          <p>{html.escape(entry['detail'])}</p>
          <p class="found">{'<br>'.join(found)}</p>
        </div>
      </div>
    </section>"""


def page(record: dict, fonts: Path | None) -> str:
    faces = ""
    if fonts:
        for weight, name in ((400, "regular"), (500, "medium"), (600, "semibold")):
            faces += f"@font-face{{font-family:Safiro;font-weight:{weight};src:url('{(fonts / f'safiro-{name}-webfont.woff2').as_uri()}') format('woff2');}}\n"
    cards = "".join(card(vid, entry) for vid, entry in record.items())
    bar = 5 * PX_PER_M
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Bower, design options: tilted rings</title><style>
{faces}
@page {{ size: 841mm 594mm; margin: 0; }}
@media print {{ html {{ zoom: {841 / 25.4 * 96 / W:.5f}; }} }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: {W}px; height: {H}px; background: #FAF8F0; color: #17160F; font-family: Safiro, "Segoe UI", Helvetica, Arial, sans-serif; }}
body {{ padding: 70px 110px; display: flex; flex-direction: column; gap: 46px; }}
.top {{ display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 2px solid #17160F; padding-bottom: 26px; }}
.top h1 {{ font-size: 64px; font-weight: 500; letter-spacing: -0.5px; }}
.top p {{ font-size: 27px; line-height: 1.35; max-width: 2300px; margin-top: 12px; }}
.key {{ font-size: 24px; text-align: right; line-height: 1.5; }}
.scale {{ display: inline-block; width: {bar}px; height: 10px; border: 2px solid #17160F; border-top: 0; vertical-align: middle; margin-left: 12px; }}
.grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 46px 60px; flex: 1; }}
.card {{ display: flex; flex-direction: column; gap: 10px; }}
.card header {{ display: flex; gap: 18px; align-items: baseline; font-size: 26px; border-top: 1.5px solid #17160F; padding-top: 10px; }}
.id {{ font-weight: 600; }}
.band {{ text-transform: uppercase; letter-spacing: 2px; font-size: 19px; }}
.band.bold {{ font-weight: 600; }}
.view {{ width: 100%; height: 560px; object-fit: cover; object-position: 50% 56%; }}
.lower {{ display: flex; gap: 22px; }}
.drawings {{ display: flex; flex-direction: column; gap: 6px; }}
figure {{ display: flex; flex-direction: column; }}
figcaption {{ font-size: 17px; letter-spacing: 0.5px; margin-top: 2px; }}
.plan {{ width: {16 * PX_PER_M}px; height: {16 * PX_PER_M}px; }}
.elev {{ width: {16 * PX_PER_M}px; height: {round(16 * PX_PER_M * 780 / 1200)}px; }}
.lower .drawings {{ flex-direction: row; align-items: flex-end; gap: 0; }}
.plan {{ margin: -40px 0 -40px -30px; }}
.words h2 {{ font-size: 27px; font-weight: 500; line-height: 1.25; margin-bottom: 10px; }}
.words p {{ font-size: 22px; line-height: 1.4; }}
.words .found {{ font-size: 18px; margin-top: 12px; opacity: 0.8; }}
</style></head><body>
<div class="top">
  <div><h1>Bower, design options: tilted rings</h1>
  <p>The six-bay meadow room on level ground, made asymmetric only through its design parameters: the crown ring and the lantern's base ring tilted out of level,
  hoops turned in plan, the crown set off centre, arches of different heights. Every option is regenerated through the same timber and joint generator; nothing is warped after. The south bay is the front.</p></div>
  <div class="key">In each option: plan (north up) left, elevation from the south right, all at one scale <span class="scale"></span> 5 m<br>Views from the south-south-west at eye height, 1.6 m<br>Figure 1.75 m &nbsp;&middot;&nbsp; 1 December 2026 &nbsp;&middot;&nbsp; branch feat/ring-tilt</div>
</div>
<div class="grid">{cards}</div>
</body></html>"""


def main(argv: list) -> None:
    options = dict(zip(argv[::2], argv[1::2]))
    fonts = Path(options["--fonts"]) if "--fonts" in options else None
    browser = options.get("--browser") or next((b for b in BROWSERS if Path(b).exists() or shutil.which(b)), None)
    record = json.loads((HERE / "variants.json").read_text(encoding="utf-8"))
    sheet = HERE / "sheet.html"
    sheet.write_text(page(record, fonts), encoding="utf-8")
    common = [browser, "--headless=new", "--disable-gpu", "--allow-file-access-from-files", "--hide-scrollbars", "--force-device-scale-factor=1", "--virtual-time-budget=8000"]
    subprocess.run(common + [f"--window-size={W},{H}", f"--screenshot={HERE / 'options-sheet.png'}", sheet.as_uri()], check=True, capture_output=True)
    subprocess.run(common + ["--no-pdf-header-footer", f"--print-to-pdf={HERE / 'options-sheet.pdf'}", sheet.as_uri()], check=True, capture_output=True)
    print("wrote", HERE / "options-sheet.png", "and", HERE / "options-sheet.pdf")


if __name__ == "__main__":
    main(sys.argv[1:])
