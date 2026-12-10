// The 3D view's arithmetic (bower/view3d.mjs), as it stands: node --test tests/test_view3d.mjs
import test from "node:test";
import assert from "node:assert/strict";
import * as V from "../bower/view3d.mjs";

function box(id, kind, lo, hi) {  // a box as a body of the model's schema: eight corners, twelve triangles, faces wound outward
  const [x0, y0, z0] = lo, [x1, y1, z1] = hi;
  const positions = [x0, y0, z0, x1, y0, z0, x1, y1, z0, x0, y1, z0, x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1];
  const indices = [0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7];
  return { id, kind, of: null, color: [0.8, 0.7, 0.5], positions, indices };
}
const near = (a, b, e = 1e-6) => assert.ok(Math.abs(a - b) < e, `${a} is not ${b}`);

test("a matrix times its inverse is the identity, and a look at a point puts it in the middle of the picture", () => {
  const view = { target: [1, 2, 0.5], yaw: 0.7, pitch: 0.3, distance: 6, radius: 1 };
  const m = V.viewProjection(view, 1.5), inv = V.invert(m), id = V.multiply(m, inv);
  id.forEach((v, k) => near(v, k % 5 === 0 ? 1 : 0, 1e-6));
  const [x, y] = V.apply(m, view.target);
  near(x, 0); near(y, 0);
  const eye = V.eyeOf(view);
  near(Math.hypot(eye[0] - 1, eye[1] - 2, eye[2] - 0.5), 6);
});

test("the eye stands on its bearing from the north, clockwise, as the sketch's bearings do", () => {
  const east = V.eyeOf({ target: [0, 0, 0], yaw: Math.PI / 2, pitch: 0, distance: 2, radius: 1 });
  near(east[0], 2); near(east[1], 0);
});

test("framing fits the whole model, and turning and zooming stay within bounds", () => {
  const bodies = [box("A", "timber", [-1, -1, 0], [1, 1, 3])];
  const view = V.frame(bodies, 1.5), m = V.viewProjection(view, 1.5);
  for (const corner of [[-1, -1, 0], [1, 1, 3], [-1, 1, 3], [1, -1, 0]]) {
    const [x, y, z] = V.apply(m, corner);
    assert.ok(Math.abs(x) <= 1 && Math.abs(y) <= 1 && Math.abs(z) <= 1, `${corner} falls outside: ${x}, ${y}, ${z}`);
  }
  assert.ok(V.turn(view, 0, 10).pitch < Math.PI / 2 && V.zoom(view, 1e-9).distance > 0);
});

test("the body under the pointer is the nearest one along the ray, and a hidden kind is passed over", () => {
  const front = box("P1", "timber", [-0.1, -2.1, 0], [0.1, -1.9, 2]), back = box("WALL", "block", [-3, 0.5, 0], [3, 0.7, 2.5]);
  const bodies = [back, front];
  const view = { target: [0, -2, 1], yaw: Math.PI, pitch: 0, distance: 8, radius: 3 };  // from the south, looking north at the post
  const inv = V.invert(V.viewProjection(view, 1)), ray = V.rayFromPixel(50, 50, 100, 100, inv);
  assert.equal(V.pick(bodies, ray).id, "P1");
  assert.equal(V.pick(bodies, ray, (b) => b.kind !== "timber").id, "WALL");
  assert.equal(V.pick(bodies, V.rayFromPixel(1, 1, 100, 100, inv), (b) => b.kind === "timber"), null);
  near(V.rayTriangle([0, 0, 1], [0, 0, -1], [-1, -1, 0], [1, -1, 0], [0, 1, 0]), 1);
});

test("flat shading gives each triangle its own outward normal, and what needs you paints only timber", () => {
  const b = box("A", "timber", [0, 0, 0], [1, 1, 1]), f = V.flat(b.positions, b.indices);
  assert.equal(f.pos.length, b.indices.length * 3);
  near(f.nrm[2], -1);  // the first triangle is the bottom, facing down
  assert.deepEqual(V.colourOf(b, "no", true), V.NEEDS.no);
  assert.deepEqual(V.colourOf(b, "no", false), b.color);
  assert.deepEqual(V.colourOf({ ...b, kind: "hole", color: [0, 0, 0] }, "no", true), [0, 0, 0]);
  assert.deepEqual(V.colourOf({ ...b, kind: "container", color: [0, 0, 0] }, "unknown", true), V.NEEDS.unknown);  // a box of soil is painted as a timber is
  assert.equal(V.group("notch"), "cuts");
});

// a model as the pieces module writes it with the years: a post always, a timber put in at year 3, a prop gone at year 3, cover in two years, a stem, a plant
function yearsModel() {
  const years = [{ id: "y0", year: 0, name: "Planted" }, { id: "y3", year: 3, name: "Year 3", covered_m: 12 }, { id: "y10", year: 10, name: "Year 10" }];
  const bodies = [box("P1", "timber", [0, 0, 0], [0.1, 0.1, 3]), { ...box("B1", "timber", [0, 0, 2], [2, 0.1, 2.1]), from: "y3" }, { ...box("prop", "timber", [1, 0, 0], [1.1, 0.1, 2]), until: "y3" },
    { ...box("cov.y0", "cover", [0, 0, 0], [0.12, 0.12, 0.5]), of: "c1", year: "y0", pace: "slow" }, { ...box("cov.y3", "cover", [0, 0, 0], [0.12, 0.12, 2.5]), of: "c1", year: "y3", pace: "fast" },
    { ...box("stem.y10", "stem", [0, 0, 0], [0.05, 0.05, 3]), year: "y10" }, { ...box("p1", "plant", [0.2, 0.2, 0], [0.3, 0.3, 0.3]) }];
  return { years, bodies };
}

test("a body is drawn in the years within its from and until, and cover and stems only in their own year", () => {
  const { years, bodies } = yearsModel(), at = (k) => bodies.filter((b) => V.shownInYear(b, years, k)).map((b) => b.id);
  assert.deepEqual(at(0), ["P1", "prop", "cov.y0", "p1"]);
  assert.deepEqual(at(1), ["P1", "B1", "cov.y3", "p1"]);
  assert.deepEqual(at(2), ["P1", "B1", "stem.y10", "p1"]);
  assert.ok(bodies.every((b) => V.shownInYear(b, [], 0)));  // no years: everything, and no slider
  assert.equal(V.yearWords(years[1]), "Year 3: 12 m of cable covered");
  assert.equal(V.yearWords(years[0]), "Year 0: Planted");
  const slow = V.colourOf(bodies[3], null, false), fast = V.colourOf(bodies[4], null, false);
  assert.ok(slow[1] > slow[0] && fast[1] > fast[0] && fast.reduce((a, b) => a + b) > slow.reduce((a, b) => a + b), "both green, fast paler");
  assert.equal(V.group("cover"), "plants"); assert.equal(V.group("plant"), "plants");
});

test("framing fills about two thirds of the picture, a drag of the full width is one turn, and the figure stands 1.75 m on the ground at the front", () => {
  const bodies = [box("WALL", "block", [-3.5, 0.85, 0], [3.5, 1.15, 3])];
  for (const aspect of [2, 1, 0.6]) {
    const s = V.spread(V.frame(bodies, aspect), aspect, V.corners(V.bounds(bodies)));
    assert.ok(Math.abs(s - V.FILL) < 0.01, `${aspect}: ${s}`);
  }
  const view = V.frame(bodies, 2);
  near(V.dragTurn(view, 800, 0, 800, 400).yaw - view.yaw, -2 * Math.PI);
  const f = V.figureFor(bodies, view), b = V.bounds([f]), eye = V.eyeOf(view), mid = V.bounds(bodies).centre;
  near(b.hi[2] - b.lo[2], V.FIGURE_M); near(b.lo[2], 0);
  assert.ok(Math.hypot(b.centre[0] - eye[0], b.centre[1] - eye[1]) < Math.hypot(mid[0] - eye[0], mid[1] - eye[1]), "the figure stands nearer the eye than the model's middle");
  assert.equal(f.kind, "scale");
});

test("the count under what needs you is of the timber shown that year", () => {
  const { years, bodies } = yearsModel(), info = { P1: { worst: "no" }, B1: { worst: "unknown" }, prop: { worst: null } };
  assert.deepEqual(V.needsCount(bodies, info, (b) => V.shownInYear(b, years, 0)), { open: 1, of: 2 });
  assert.deepEqual(V.needsCount(bodies, info, (b) => V.shownInYear(b, years, 1)), { open: 2, of: 2 });
});

// --- the live page (bower/live.html): its own small arithmetic, read from its "live" block as it stands ---
import { readFileSync, writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
const lf = (text) => text.split(String.fromCharCode(13)).join("");  // a checkout may give either file Windows line ends
const PAGE = lf(readFileSync(new URL("../bower/live.html", import.meta.url), "utf8"));
async function liveBlock() {
  const a = PAGE.indexOf("/* live: begins */"), b = PAGE.indexOf("/* live: ends */");
  const file = join(mkdtempSync(join(tmpdir(), "live-")), "live.mjs");
  writeFileSync(file, PAGE.slice(a, b));
  return import("file://" + file.replace(/\\/g, "/"));
}

test("the live page carries the view as it stands, in one script with the server's nonce, and puts no text in as markup", () => {
  const view = PAGE.slice(PAGE.indexOf("/* view3d.mjs: begins */") + 24, PAGE.indexOf("/* view3d.mjs: ends */")).replace(/^\n+|\n+$/g, "");
  assert.equal(view, lf(readFileSync(new URL("../bower/view3d.mjs", import.meta.url), "utf8")).replace(/^\n+|\n+$/g, ""), "run python -m bower.report --build-live");
  assert.equal((PAGE.match(/<script\b/g) || []).length, 1);
  assert.match(PAGE, /<script [^>]*nonce="__NONCE__"/);
  assert.doesNotMatch(PAGE, /innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function|\son[a-z]+=|https?:\/\/|<img|<link|@import|url\(/);
});

test("the live page's rows, lines and the order of the wants", async () => {
  const L = await liveBlock();
  assert.equal(L.rowWords({ short: "a hole too near a timber's end", count: 7, about: ["B2.c1", "B3.c1", "P1.c1", "P2.c1", "P3.c1", "P4.c1", "P5.c1"] }), "7: a hole too near a timber's end (B2.c1, B3.c1 and 5 more)");
  assert.equal(L.rowWords({ word: "no", text: "P3 is stated bolted", count: 1, about: ["P3"] }), "[no] P3 is stated bolted");
  assert.equal(L.whoLine({ by: "agent", words: "restring S8" }, 12), "agent: restring S8, 12 s ago");
  assert.equal(L.whoLine({ by: "hand", words: "back" }, null), "hand: back");
  assert.equal(L.backTitle({ by: "agent", words: "TY20: C2 held to house." }), "Takes back the last change made: agent: TY20: C2 held to house");
  assert.equal(L.backTitle(null), "Nothing to take back");
  assert.equal(V.alongAt({ length: 2, points: [[0, 0, 0], [1, 0, 0], [2, 0, 0]] }, [1.234, 0.3, 0]), 1.23);  // nearest on the pieces between points, not at a point
  assert.equal(V.alongAt({ length: 2, points: [[0, 0, 0], [1, 0, 0], [2, 0, 0]] }, [5, 0, 0]), 2);
  {  // the wheel comes nearer where the pointer is: the point under it stays at the same place in the picture; a slide moves the middle across, not nearer
    const v0 = { target: [0, 0, 1], yaw: 0.6, pitch: 0.3, distance: 10, radius: 3 }, P = [1.5, -0.5, 2.0];
    const px = (v) => V.apply(V.viewProjection(v, 1.5), P);
    const a0 = px(v0), v1 = V.zoomAt(v0, 0.5, P), a1 = px(v1);
    assert.ok(Math.abs(a0[0] - a1[0]) < 1e-6 && Math.abs(a0[1] - a1[1]) < 1e-6, JSON.stringify([a0, a1]));
    assert.ok(Math.abs(v1.distance - 5) < 1e-9);
    const v2 = V.pan(v0, 100, 0, 800);
    assert.equal(v2.distance, v0.distance);
    assert.ok(Math.hypot(...v2.target.map((x, k) => x - v0.target[k])) > 0.1);
  }
  assert.equal(L.routeWords([{ id: "R1:1", kind: "route" }, { id: "R1:1:groove", kind: "channel" }], { line: "P2", m: 2.5, face: "depth+" }), "route R2 --what=water --along=P2:0-2.50:channel@depth+ --serves=");
  { const al = { length: 1, points: [[0, 0, 0], [0, 0, 1]], width: [[1, 0, 0], [1, 0, 0]], depth: [[0, 1, 0], [0, 1, 0]] };
    assert.equal(V.faceAt(al, [-0.05, 0.01, 0.5]), "width-"); assert.equal(V.faceAt(al, [0.01, 0.06, 0.9]), "depth+"); }
  assert.equal(L.waterWords([{ id: "R1:1", kind: "route" }], "C1"), "route R2 --what=water --along= --serves=C1");
  assert.equal(L.hangWords([{ id: "C1", kind: "container" }, { id: "P2", kind: "timber" }], { line: "P2", m: 1.2 }), "container C2 P2@1.20 --volume=");
  assert.equal(L.thingOf({ id: "R1:1:groove", kind: "channel" }), "R1");
  assert.equal(L.thingOf({ id: "C1", kind: "container", of: "P2" }), "C1");
  assert.deepEqual(L.modelFrom({ model: { bodies: [] }, handles: [], along: { P1: { length: 1, points: [] } } }).along, { P1: { length: 1, points: [] } });
  assert.equal(L.busyLine({ busy: true, stops: { unanswered: [{ voice: "plants" }, { voice: "sun" }] } }), "Still working: plants, sun have not answered yet.");
  assert.equal(L.busyLine({ busy: false }), "");
  assert.deepEqual(L.splitAnswer("covP1 no longer holds.\nglue holds.\n\nthe rest"), ["covP1 no longer holds.\nglue holds.", "the rest"]);
  assert.deepEqual(L.wantsInOrder([{ answer: "fine" }, { answer: "not known" }, { answer: "no" }]).map((w) => w.answer), ["no", "not known", "fine"]);
  assert.equal(L.wantLine({ answer: "not known", words: "cover of P1.c1 by y3, at least 3.05 m", said: "not known: at the library's pace the stems can get to the end of P1.c1 by year 3 (the most they can do, so not a promise); a growth run settles it" }),
    "not known: cover of P1.c1 by y3, at least 3.05 m: at the library's pace the stems can get to the end of P1.c1 by year 3 (the most they can do, so not a promise); a growth run settles it");
  assert.equal(L.wantLine({ answer: "fine", words: "apart of house, at least 0.5" }), "fine: apart of house, at least 0.5");  // held says nothing more
  const state = { stops: { groups: [{ rows: [{ short: "a hole too near a timber's end", count: 2, about: ["P1.c1", "P2.c1"], word: "no" }, { text: "P1 sways; more", count: 1, about: ["P1"], word: "unknown" }] }] },
    model: { bodies: [{ id: "P1", kind: "timber", word: "post" }, { id: "P1:hole:P1.c1", kind: "hole", of: "P1" }, { id: "S8", kind: "cable" }] } };
  const info = L.infoFrom(state);
  assert.deepEqual(info.P1, { label: "P1, a post: 1 open", notes: ["P1 sways"], worst: "unknown" });
  assert.equal(info["P1:hole:P1.c1"].label, "a hole for P1.c1: 1 open"); assert.equal(info["P1:hole:P1.c1"].worst, "no");
  assert.equal(info.S8.label, "a cable for S8: nothing open");
});

test("framing fits the timber and the neighbour, not a wide place or the ground", () => {
  const timber = box("P1", "timber", [0, 0, 0], [0.1, 0.1, 3]), wide = box("path", "place", [-20, -20, 0], [20, 20, 0.1]);
  const alone = V.frame([timber], 1.5), both = V.frame([timber, wide], 1.5);
  near(alone.distance, both.distance); assert.deepEqual(alone.target, both.target);
  assert.ok(Math.abs(V.spread(both, 1.5, V.framedPoints([timber, wide]).pts) - V.FILL) < 0.01);
});

test("the live page says what it is doing while it works, and keeps the shell command out of an offer's words", async () => {
  const L = await liveBlock();
  assert.equal(L.doingLine(L.doingWords("/try", { n: 1 }), 40.7), "Trying offer 1: 40 s so far.");
  assert.equal(L.doingWords("/move", { move: "nudge B1 0 0 0.05 0" }), 'Making "nudge B1 0 0 0.05 0"');
  assert.equal(L.doingWords("/look", {}), "Looking again: every check runs");
  const cut = L.offerParts({ words: "Tie T1 to the wall: python -m bower.table tie work/live/hedgescreen T1 B5@0.89 --to=wall", commands: [] });
  assert.deepEqual(cut, { words: "Tie T1 to the wall", command: "python -m bower.table tie work/live/hedgescreen T1 B5@0.89 --to=wall" });
  assert.deepEqual(L.offerParts({ words: "Move it 44 mm in", commands: ["python -m bower.table nudge x"] }), { words: "Move it 44 mm in", command: "python -m bower.table nudge x" });
});

test("a handle dragged moves in the plane facing the eye through its start, or up and down only, snapped to 10 mm, said as the table's nudge", () => {
  const view = { target: [0, 0, 1], yaw: Math.PI, pitch: 0, distance: 10, radius: 2 };  // from the south, level: the picture's plane is east and up
  const start = [0, 0, 1], inv = V.invert(V.viewProjection(view, 1));
  const ray = V.rayFromPixel(60, 40, 100, 100, inv), d = V.dragDelta(start, ray, view);
  near(d[1], 0, 1e-9);  // nothing toward or away from the eye
  const hit = V.rayPlane(ray, start, V.viewAxes(view).z);
  near(hit[0] - start[0], d[0]); near(hit[2] - start[2], d[2]);
  const up = V.dragDelta(start, ray, view, true);
  assert.equal(up[0], 0); assert.equal(up[1], 0); near(up[2], d[2], 1e-9);
  assert.deepEqual(V.snap([0.0123, -0.0026, 0.0474]), [0.01, 0, 0.05]);
  assert.equal(V.mmOf([0.03, 0, 0.04]), 50);
  assert.equal(V.nudgeMove("B1", 2, [0.005, 0, -0.01]), "nudge B1 2 0.005 0 -0.01");  // as bower/handles.py's nudge_words says it
  assert.equal(V.nudgeMove("R.A", 0, [-0, 0.12345, 1]), "nudge R.A 0 0 0.1235 1");
});

test("the keys move a held handle across the picture or straight up, and the ray picks the nearest ball", () => {
  const view = { target: [0, 0, 1], yaw: Math.PI, pitch: 0, distance: 10, radius: 2 };
  const right = V.keyStep(view, "ArrowRight"), up = V.keyStep(view, "PageUp");
  near(Math.hypot(...right), 0.01); near(right[1], 0, 1e-12); assert.deepEqual(up, [0, 0, 0.01]);
  assert.equal(V.keyStep(view, "a"), null);
  const hs = [{ line: "P1", anchor: 1, at: [0, 0, 2], kind: "end" }, { line: "P1", anchor: 0, at: [0, 0, 0], kind: "end" }, { line: "B1", anchor: 0, at: [0, -3, 1], kind: "end" }];
  assert.deepEqual(V.handlesOf(hs, "P1").map((h) => h.anchor), [0, 1]);
  const ray = { origin: [0, -10, 1], dir: [0, 1, 0] };
  assert.equal(V.pickHandle(hs, ray, 0.1).line, "B1");  // nearer the eye than nothing else on that ray
  assert.equal(V.pickHandle(V.handlesOf(hs, "P1"), ray, 0.1), null);
  assert.deepEqual(V.sketchRun(V.handlesOf(hs, "P1"), 1, [0.1, 0, 0]), [[0, 0, 0], [0.1, 0, 2]]);
  assert.ok(V.LEAST_MOVE_M === 0.01);
});

test("a drag is geared: a timber picked is framed nearer, alt drags at a fifth, and each step adds so a press off the ball's centre makes no jump", () => {
  const box = (id, lo, hi) => ({ id, kind: "timber", positions: [lo[0], lo[1], lo[2], hi[0], lo[1], lo[2], hi[0], hi[1], lo[2], lo[0], hi[1], lo[2], lo[0], lo[1], hi[2], hi[0], lo[1], hi[2], hi[0], hi[1], hi[2], lo[0], hi[1], hi[2]], indices: [0, 1, 2] });
  const model = [box("A", [-4, -0.5, 0], [4, 0.5, 3]), box("B5", [-1.8, 0.1, 0.7], [-1.2, 0.25, 2.3])];
  const W = 400, H = 400, whole = V.frame(model, 1);
  const mPerPx = (view) => {  // how far a 15 pixel drag carries a point at the timber's middle
    const inv = V.invert(V.viewProjection(view, 1)), at = [-1.5, 0.17, 1.5], p = V.apply(V.viewProjection(view, 1), at);
    const px = (p[0] + 1) / 2 * W, py = (1 - p[1]) / 2 * H;
    const a = V.dragDelta(at, V.rayFromPixel(px, py, W, H, inv), view), b = V.dragDelta(at, V.rayFromPixel(px + 15, py, W, H, inv), view);
    return Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) / 15;
  };
  const near_ = V.framedOn(whole, [model[1]], 1);
  assert.ok(near_.distance < whole.distance && near_.radius === whole.radius, "nearer, the whole model still drawn");
  const coarse = mPerPx(whole) * 1000, fine = mPerPx(near_) * 1000 * V.FINE;
  assert.ok(mPerPx(near_) < mPerPx(whole) / 2, `${coarse} mm a pixel before`);
  assert.ok(fine < 3, `${fine} mm a pixel with alt, framed on the timber`);
  let g = { run: [0, 0, 0] };
  for (let k = 0; k < 5; k++) g = V.geared(g.run, [0.004, 0, 0], true);
  near(g.run[0], 0.004);  // five fine steps of 4 mm are one of 4 mm
  assert.deepEqual(g.d, [0, 0, 0]);  // and under 10 mm it snaps to nothing
  assert.deepEqual(V.geared([0.006, 0, 0], [0.003, 0, 0]).d, [0.01, 0, 0]);
});

test("a try's card says each check as it stands, which way it went, and when the move can be taken", async () => {
  const L = await liveBlock();
  assert.equal(L.countWords({ no: 1, costs: 2, unknown: 0, fine: 4 }), "1 no, 2 costs");
  assert.equal(L.countWords({ no: 0, costs: 0, unknown: 0, fine: 3 }), "nothing open");
  const said = { check: "meetings", title: "Where timbers meet", state: "said", before: { no: 0, costs: 1, unknown: 0, fine: 2 }, after: { no: 1, costs: 1, unknown: 0, fine: 1 }, came: ["[no] B5: too near"], went: [] };
  assert.equal(L.stageLine(said), "Where timbers meet: 1 costs before, 1 no, 1 costs after");
  assert.equal(L.stageMood(said), "worse");
  assert.equal(L.stageMood({ ...said, came: [], went: ["[costs] B5: glued"] }), "better");
  assert.equal(L.stageLine({ ...said, after: said.before }), "Where timbers meet: 1 costs, as before");
  assert.equal(L.stageLine({ title: "Sun", state: "asking" }), "Sun: asking");
  assert.equal(L.stageLine({ title: "Sun", state: "said", failed: "the sun voice did not answer", before: null, after: null }), "Sun: the sun voice did not answer");
  const t = { stages: [said, { title: "Room", state: "asking" }], quick_done: false, done: false, since_s: 3 };
  assert.match(L.tryingLine(t, 4.2), /^1 of 2 checks have answered, 4 s so far\. It can be taken once/);
  assert.match(L.tryingLine({ ...t, quick_done: true }, 9), /It can be taken now/);
  assert.equal(L.tryingLine({ ...t, done: true, stages: [said, said] }, 30), "All 2 of 2 checks have answered, in 30 s.");
  assert.equal(L.doingWords("/take", { trying: "try-1" }), "Taking the tried move");
  assert.deepEqual(L.answerParts("Moved P2.\nThe long words.", { came: ["[no] S8: x"], went: [], changed: ["stays: [costs] P2: y (0.89 m where it was 1.40 m)"] }),
    { lead: "Moved P2.", lines: ["came: [no] S8: x", "stays: [costs] P2: y (0.89 m where it was 1.40 m)"], text: "Moved P2.\nThe long words." });
  assert.equal(L.stageLine({ title: "Room", state: "said", older: true, before: { no: 0 }, after: { no: 0 } }), "Room *: nothing open, as before");
  assert.deepEqual(L.stageMore({ came: ["[no] B5: x"], went: [], changed: ["stays: [no] S11: 24 mm (24 mm where it was 27 mm)"], asked: "asked whole, as a look asks: standing: 9 checks in 4 s", unanswered: "answered for the folder, not here: standing.joins" }),
    ["came: [no] B5: x", "stays: [no] S11: 24 mm (24 mm where it was 27 mm)", "asked whole, as a look asks: standing: 9 checks in 4 s", "answered for the folder, not here: standing.joins"]);
  assert.deepEqual(L.stageMore({ came: [], went: [], aside: "and 19 more about what the move did not touch" }), ["and 19 more about what the move did not touch"]);  // against an older before, the untouched are counted, not listed
  assert.equal(L.stageLine({ ...said, after: said.before, pending: "1 no: a cure has not been looked for yet" }), "Where timbers meet: 1 costs, as before. 1 no: a cure has not been looked for yet");
  assert.equal(L.stageLine({ ...said, title: "Looking for cures", after: said.before, cured: "2 of 5 no have a cure to offer" }), "Looking for cures: 2 of 5 no have a cure to offer; 1 costs, as before");
});
