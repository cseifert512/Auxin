# The green spreads: storyboard for a second website intro

A proposal, not built. The website's opening scene (in the private website repo, `daniel-web-new`) walks out of the Bower in the hollow and rises to a wide view of the park in its drawn city block. A second version, behind its own `?scene=` name, keeps scrolling: the boxes round the park turn into Bower buildings, nearest first, with birds, sound and people coming with the green. The first version stays exactly as it is.

Open `index.html` in a browser (it is self-contained; the fonts come from Google Fonts). The same page is published privately as a claude.ai artifact.

## What is in the page

- Three buildings drawn at their real height, at one scale, over the box each replaces: C becomes the Basket (a woven tower of balconies on the park's east side), E the Cascade (vaulted terraces with hanging gardens, facing the park), L the Tree House (the tallest box becomes a tree of homes). Previews are in `views/`.
- Eight beats: scroll share, camera, what changes, what we hear, shown on a measured plan of the block.
- Six building generators for `bower-blender`: arcade, basket, cascade, tree house, bridge, and the room generator that exists today.
- What each of the sixteen buildings round the park becomes, measured from the website's `public/world/city.glb`.

## Where it stands (8 December 2026)

- The user's direction: be ambitious. People still live in these buildings and shops stay at street level, but the buildings should be curvy timber full of plants, and new generators are welcome.
- Not yet decided: whether the spread stops at the sixteen buildings (the proposal) or runs on into the fog; where the sound comes from (commercial site, so no non-commercial licences; proposal is to record our own plus CC0).
- Nothing is built. Another session was finishing the people and the park's edge in the present intro; building waits until the user says that is done.
- The drawings are hand-made SVG of what the generators would make, not generator output. No Blender run, no headless render.

## Next, once the user says go

1. Arcade and basket generators in `bower-blender` (they make most of what beats 5 and 6 show), held to the room generator's rules: laps flush on one layer, joiner's bend radii, named member curves.
2. Generate the sixteen buildings on their measured footprints and export them lean for the web, like the hollow.
3. The new scene in the website repo behind its own `?scene=` name, loaded after the first frame, with phone tier and stills. Nothing committed there without the user's say-so.

## Sources

`src/` rebuilds the page and previews (Node 24). `measure.mjs` lists the buildings in `city.glb` (args: the glb, the three.js package folder, the output json). `build2.cjs` writes `index.html` from `page2.tpl.html`, `sketch2.js` (the drawings), `drawcss.txt` and `D2.json` (the measured plan). `look2.cjs` and `plan.cjs` render the drawings and the plan to PNG with `sharp` (pass its package folder; the website repo has one).
