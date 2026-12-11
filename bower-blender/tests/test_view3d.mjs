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
  assert.equal(L.rowWords({ word: "no", text: "P3 is stated bolted", count: 1, about: ["P3"] }), "[no] P3: P3 is stated bolted");  // as look --stops prints a row alone: its word, what it is about, its first sentence
  assert.equal(L.rowWords({ short: "a place to tend from steps", count: 2, about: ["S1", "S5"], accept_words: "3 to 4" }), "accept 3 to 4: 2: a place to tend from steps (S1 and S5)");
  assert.equal(L.whoLine({ by: "agent", words: "restring S8" }, 12), "agent: restring S8, 12 s ago");
  assert.equal(L.whoLine({ by: "hand", words: "back" }, null), "hand: back");
  assert.equal(L.backTitle({ by: "agent", words: "TY20: C2 held to house." }), "Takes back the last change made: agent: TY20: C2 held to house");
  assert.equal(L.backTitle(null), "Nothing to take back");
  const a = { did: "accept", words: "Accepted 4 costs" }, p = { did: "plant", words: "Planted n1" };
  assert.deepEqual(L.takenBack([a, p], [a]), p);  // Back took the planting away: said, not the accept as if it were new
  assert.equal(L.takenBack([a], [a, p]), null);  // a new move is no back
  assert.equal(L.takenBack(null, [a]), null);
  const offer = "9. Two moves, made as one change: extend B1, then join MT.1. Run B1 on 320 mm past P1 at its start. That stub shows.";
  assert.deepEqual(L.splitFirst(offer), ["9. Two moves, made as one change: extend B1, then join MT.1.", "Run B1 on 320 mm past P1 at its start. That stub shows."]);
  assert.equal(L.splitFirst(offer).join(" "), offer);  // nothing dropped, only folded
  assert.deepEqual(L.splitFirst("Move it 1.65 m along"), ["Move it 1.65 m along", ""]);
  const wind = "stays: [unknown] bent to 36% bare and 122% as a sheet where it was 256%";
  assert.deepEqual(L.whatChanged({ stages: [{ changed: [wind, "and 3 more"] }, { changed: [] }, { changed: [wind, "better: now fine, was no: B1: 268 glue lines"] }] }),
    ["better: now fine, was no: B1: 268 glue lines", wind]);  // once each, a verdict that moved first, the "and N more" line left to the stage
  assert.deepEqual(L.whatChanged(null), []);
  let tie = L.withFlag("tie T1 P1@2.61 --to=wall", "holds", "pin");
  assert.equal(tie, "tie T1 P1@2.61 --to=wall --holds=pin");
  tie = L.withFlag(tie, "holds", "stiff");
  assert.equal(tie, "tie T1 P1@2.61 --to=wall --holds=stiff");  // one only: the second choice replaces the first
  tie = L.withFlag(tie, "why", "it is a screen; the wall's (fixings) $here");
  assert.equal(tie, "tie T1 P1@2.61 --to=wall --holds=stiff --why='it is a screen the walls fixings here'");  // quoted, nothing a shell would read
  assert.equal(L.withFlag(tie, "why", ""), "tie T1 P1@2.61 --to=wall --holds=stiff");
  assert.equal(L.withFlag("join MT.9 P1@1 B1@0.2 --what=", "what", "lap"), "join MT.9 P1@1 B1@0.2 --what=lap");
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
  assert.equal(L.busyLine({ busy: true, stops: { unanswered: [{ voice: "plants", named: "what the plants can climb and how far they get", asking: true }, { voice: "sun", named: "sun and shade", asking: true }] } }),
    "Still working: these checks have not finished yet: what the plants can climb and how far they get; sun and shade.");  // each check by the question it answers, never its id
  assert.equal(L.busyLine({ busy: true, stops: { unanswered: [{ voice: "plants", named: "what the plants can climb", asking: true }, { voice: "sun", named: "sun and shade", how: "waiting", asking: false }] } }),
    "Still working: the check of what the plants can climb has not finished yet.");  // a check with no answer that no process is asking is never said to be working
  assert.equal(L.busyLine({ busy: true, stops: { unanswered: [{ voice: "sun", named: "sun and shade", how: "waiting" }] } }), "Still working.");  // asking not said: not taken as working
  const changed = { stops: { unanswered: [{ voice: "sun", named: "sun and shade", how: "changed", asking: false, tool_changed: true }, { voice: "plants", named: "what the plants can climb", asking: true, tool_changed: false }] } };
  assert.equal(L.lookWhy(changed), "asks again the check of sun and shade: it answered, but the tool itself has changed since");  // said beside Look again, which answers it
  assert.equal(L.busyLine({ busy: false, ...changed }), "");  // and never a working mark for it
  assert.equal(L.lookWhy({ stops: { unanswered: [] } }), "");
  assert.equal(L.olderSaid(["sun and shade", "where timbers meet"]), "Some answers here are from before the tool last changed: Look again asks them afresh (which: 2)");  // short; the checks behind a fold
  assert.equal(L.olderSaid([]), "");
  assert.match(PAGE, /<details id="olderchecks" hidden><summary id="oldersaid"><\/summary><ul id="olderlist"><\/ul><\/details>/);
  assert.equal(L.busyLine({ busy: false }), "");
  assert.deepEqual(L.splitAnswer("covP1 no longer holds.\nglue holds.\n\nthe rest"), ["covP1 no longer holds.\nglue holds.", "the rest"]);
  assert.deepEqual(L.wantsInOrder([{ answer: "fine" }, { answer: "not known" }, { answer: "no" }]).map((w) => w.answer), ["no", "not known", "fine"]);
  assert.equal(L.wantLine({ answer: "not known", words: "cover of P1.c1 by y3, at least 3.05 m", said: "not known: at the library's pace the stems can get to the end of P1.c1 by year 3 (the most they can do, so not a promise); a growth run settles it" }),
    "not known: cover of P1.c1 by y3, at least 3.05 m: at the library's pace the stems can get to the end of P1.c1 by year 3 (the most they can do, so not a promise); a growth run settles it");
  assert.equal(L.wantLine({ answer: "fine", words: "apart of house, at least 0.5" }), "fine: apart of house, at least 0.5");  // held says nothing more
  const state = { stops: { groups: [{ rows: [{ short: "a hole too near a timber's end", count: 2, about: ["P1.c1", "P2.c1"], word: "no" }, { text: "P1 sways; more", count: 1, about: ["P1"], word: "unknown" }] }] },
    model: { bodies: [{ id: "P1", kind: "timber", word: "post" }, { id: "P1:hole:P1.c1", kind: "hole", of: "P1" }, { id: "S8", kind: "cable" }, { id: "P3.c1", kind: "cable" }, { id: "P3", kind: "timber" }],
      on: { S8: { how: "spanned", lines: ["P2", "P3"] }, "P3.c1": { how: "along", lines: ["P3"] } } } };
  const info = L.infoFrom(state);
  assert.deepEqual(info.P1, { label: "P1, a post: 1 open", notes: ["P1 sways"], worst: "unknown" });
  assert.equal(info["P1:hole:P1.c1"].label, "a hole in P1 for P1.c1: 1 open"); assert.equal(info["P1:hole:P1.c1"].worst, "no");
  assert.equal(info.S8.label, "S8, a cable spanned between P2 and P3: nothing open");  // named as a person would, never "a cable for S8"
  assert.equal(info["P3.c1"].label, "P3.c1, a cable along P3: nothing open");
  assert.equal(L.onWords({ id: "S9", kind: "cable" }, {}), "S9, a cable");
  // a notch and a hole say what they are from the body's own fields (model.notch_said, the threaded hole's), nothing made up by the page
  assert.equal(L.onWords({ id: "P3:notch:MT.3", kind: "notch", of: "P3", fit: "curve", name: "notch (cut to the curve)" }, {}), "MT.3 on P3: notch (cut to the curve)");
  assert.equal(L.onWords({ id: "P3:notch:MT.3", kind: "notch", of: "P3" }, {}), "MT.3 on P3: a notch");  // a body that names no fit is not given one
  assert.equal(L.onWords({ id: "B1:hole:S11", kind: "hole", of: "B1", threaded: true, diameter_stated: false }, {}), "hole for S11, threaded through B1: its size waits on the maker (the book gives none)");
  assert.equal(L.onWords({ id: "B1:hole:S11", kind: "hole", of: "B1", threaded: true, diameter_stated: true }, {}), "hole for S11, threaded through B1");
  assert.equal(L.onWords({ id: "B1:hole:S11", kind: "hole", of: "B1" }, {}), "a hole in B1 for S11");  // not said threaded where the body does not say so
  assert.ok(V.INSIDE.has("hole") && V.INSIDE.has("notch") && !V.INSIDE.has("timber"));  // tried, a cut is drawn through its timber
  // the order of putting up: one line a lift in the check's words, its number left to the list; an earlier state's said so; none, nothing shown
  { const o = L.orderLines({ head: "2 steps; none needs a prop.", fresh: false, steps: [{ n: 1, words: "1. The piece of P3 and P4, put together in the shop: stands.", pieces: ["P3", "P4"] }, { n: 2, words: "2. P1 on its foot: stands.", pieces: ["P1"] }] });
    assert.deepEqual(o.lines.map((x) => [x.n, x.pieces, x.words]), [[1, ["P3", "P4"], "The piece of P3 and P4, put together in the shop: stands."], [2, ["P1"], "P1 on its foot: stands."]]);
    assert.ok(o.head.startsWith("2 steps; none needs a prop. (said of an earlier state") && o.head.endsWith("Click a lift to light its timbers in the view."));
    assert.equal(L.orderLines(null), null); assert.equal(L.orderLines({ head: "x", steps: [] }), null); }
  { // pointing at a timber where its own hole lies under the face names the hole; another timber's hole, or one far behind, does not
    const timber = box("B1", "timber", [-0.05, -0.05, 0], [0.05, 0.05, 2]), hole = { ...box("B1:hole:S11", "hole", [-0.01, -0.06, 0.99], [0.01, 0.06, 1.01]), of: "B1" };
    const other = { ...box("B2:hole:S1", "hole", [-0.01, -0.06, 0.49], [0.01, 0.06, 0.51]), of: "B2" };
    const bodies = [timber, hole, other], at = (z) => ({ origin: [0, -5, z], dir: [0, 1, 0] });
    assert.equal(V.cutInside(bodies, at(1.0), V.pick(bodies, at(1.0), (b) => b.kind === "timber")).id, "B1:hole:S11");
    assert.equal(V.cutInside(bodies, at(0.5), V.pick([timber], at(0.5))).id, "B1");
    assert.equal(V.cutInside(bodies, at(1.5), V.pick(bodies, at(1.5))).id, "B1");
  }
});

test("a pick reaches what it runs along or climbs in one press: the timber under a cable, the cable and bed under the leaves", async () => {
  const L = await liveBlock();
  const model = { bodies: [{ id: "P3", kind: "timber" }, { id: "P3.c1", kind: "cable" }, { id: "S4", kind: "cable" }, { id: "p1:cover:y1:slow", kind: "cover", of: "p1" }, { id: "P3:hole:S4", kind: "hole", of: "P3" }],
    on: { "P3.c1": { how: "along", lines: ["P3"] }, S4: { how: "spanned", lines: ["P3", "P4"] }, C1: { how: "hung on", lines: ["P2"] } },
    plants: [{ id: "p1", bed: "bed1", climbs: ["P3.c1", "P3"] }] };
  assert.deepEqual(L.throughOf(model.bodies[1], model), [{ id: "P3", kind: "timber", words: "P3, the timber it runs along" }]);
  assert.deepEqual(L.throughOf(model.bodies[2], model).map((x) => x.words), ["P3, the timber it is spanned from", "P4, the timber it is spanned to"]);
  assert.deepEqual(L.throughOf(model.bodies[3], model), [{ id: "P3.c1", kind: "cable", words: "P3.c1, the cable p1 climbs" }, { id: "P3", kind: "timber", words: "P3, the timber p1 climbs" }, { id: "bed1", kind: "bed", words: "bed1, the bed p1 grows from" }]);
  assert.deepEqual(L.throughOf(model.bodies[4], model), [{ id: "P3", kind: "timber", words: "P3, the timber it is in" }]);
  assert.deepEqual(L.throughOf(model.bodies[0], model), []);  // a timber is what is reached
  assert.deepEqual(L.throughOf({ id: "C1", kind: "container" }, model).map((x) => x.words), ["P2, the timber it hangs on"]);
});

test("every bed is drawn: one with no plant yet gets the marker /model sends for it, and says it is empty", async () => {
  const L = await liveBlock();
  const j = { model: { bodies: [{ id: "bed1:plant:y1", kind: "plant", of: "bed1", positions: [], indices: [] }] }, plants: [{ id: "p1", bed: "bed1", climbs: ["P1"] }],
    beds: [{ id: "bed1:bed", kind: "plant", of: "bed1" }, { id: "bed2:bed", kind: "plant", of: "bed2" }] };
  const model = L.modelFrom(j);
  assert.deepEqual(model.bodies.map((b) => b.id), ["bed1:plant:y1", "bed2:bed"]);  // the planted bed keeps the model's own marker
  assert.equal(L.infoFrom({ stops: { groups: [] }, model })["bed2:bed"].label, "bed2, a bed with nothing planted in it yet: nothing open");
  assert.equal(L.plantedWords([{ id: "p6", taxon: "akebia-quinata", bed: "bed2", climbs: ["P2.c1", "S4"] }]), "p6 (akebia-quinata) would grow from bed2 and climb P2.c1 and S4");
  const failed = L.modelFrom({ ...j, model: { bodies: [], error: "the model could not be made: a test's reason" } });
  assert.equal(failed.bodies.length, 0);  // no beds drawn alone over a model that could not be made: the view says why
  assert.equal(failed.error, "the model could not be made: a test's reason");
});

test("a row that came with a no carries the cures the try found for it, each to try with the move; one whose cures are still sought says so", async () => {
  const L = await liveBlock();
  const st = { came: ["[no] S12, B2: spanned between P3 and P4, runs through B2", "[costs] S12: a hole"], came_cures: [[{ k: 0, words: "Move S12's end on P4", moves: ["respan S12 P3@3.01 P4@2.10"] }], []], came_looking: [false, false],
    went: ["[no] S8: x"], aside: "and 3 more" };
  assert.deepEqual(L.stageRows(st), [
    { text: "came: [no] S12, B2: spanned between P3 and P4, runs through B2", cures: [{ k: 0, words: "Move S12's end on P4", moves: ["respan S12 P3@3.01 P4@2.10"] }], looking: false },
    { text: "came: [costs] S12: a hole", cures: [], looking: false }, { text: "went: [no] S8: x", cures: [], looking: false }, { text: "and 3 more", cures: [], looking: false }]);
  assert.deepEqual(L.stageRows({ came: ["[no] MT.9: x"], came_looking: [true], went: [] }), [{ text: "came: [no] MT.9: x", cures: [], looking: true }]);
  assert.deepEqual(L.stageRows({ came: ["[no] MT.9: x"], went: [] }), [{ text: "came: [no] MT.9: x", cures: [], looking: false }]);  // a server without cures on its rows: the rows as they were
});

test("a thin thing tried or picked is drawn grown by a few pixels: a tube of radius r becomes one of r + d, whichever way its faces are wound", () => {
  const ring = (z, r) => [0, 1, 2, 3, 4, 5, 6, 7].flatMap((i) => [r * Math.cos(i * Math.PI / 4), r * Math.sin(i * Math.PI / 4), z]);
  const positions = [...ring(0, 0.002), ...ring(3, 0.002), 0, 0, 0, 0, 0, 3], indices = [];
  for (let i = 0; i < 8; i++) { const j = (i + 1) % 8; indices.push(i, j, 8 + j, i, 8 + j, 8 + i, 16, j, i, 17, 8 + i, 8 + j); }  // wound outward
  for (const faces of [indices, indices.map((_, k) => indices[k - (k % 3) + [0, 2, 1][k % 3]])]) {  // and the same wound inward
    const out = V.inflate(positions, faces, 0.01);
    for (let v = 0; v < 16; v++) near(Math.hypot(out[3 * v], out[3 * v + 1]), 0.012, 2e-3);
  }
  // an open tube (no end caps) that sags along a 4 m span, its first point in the middle ring: the sign of the volume its faces close is a guess there; it must still grow, never shrink
  const rings = 9, sag = (k) => [k * 0.5, 0, -0.3 * Math.sin(Math.PI * k / (rings - 1))];
  const at = (k, i) => { const [x, , z] = sag(k); return [x, 0.002 * Math.cos(i * Math.PI / 4), z + 0.002 * Math.sin(i * Math.PI / 4)]; };
  const open = [], openFaces = [];
  for (const k of [4, ...[...Array(rings).keys()].filter((k) => k !== 4)]) for (let i = 0; i < 8; i++) open.push(...at(k, i));
  const slot = (k) => (k === 4 ? 0 : k < 4 ? k + 1 : k);  // where ring k was put: the middle ring first
  for (let k = 0; k + 1 < rings; k++) for (let i = 0; i < 8; i++) { const j = (i + 1) % 8, a = 8 * slot(k), b = 8 * slot(k + 1); openFaces.push(a + i, a + j, b + j, a + i, b + j, b + i); }
  const radius = (p, v, k) => { const [x, , z] = sag(k); return Math.hypot(p[3 * v + 1], p[3 * v + 2] - z); };
  for (const faces of [openFaces, openFaces.map((_, k) => openFaces[k - (k % 3) + [0, 2, 1][k % 3]])]) {
    const out = V.inflate(open, faces, 0.01);
    for (let k = 1; k + 1 < rings; k++) for (let i = 0; i < 8; i++) assert.ok(radius(out, 8 * slot(k) + i, k) > 0.011, `ring ${k} drawn thinner: ${radius(out, 8 * slot(k) + i, k)} m`);
  }
  near(V.pxToM({ distance: 10 }, 800) * 800, 2 * 10 * Math.tan(V.FOV / 2));
  assert.ok(V.THIN.has("cable") && V.THIN.has("tie") && V.THIN.has("route") && !V.THIN.has("timber"));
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
  assert.equal(L.offerMark({ words: "Move it", unjudged: true }), "not yet tried against the other checks");  // quiet words until the poll brings the verdict
  assert.deepEqual(L.offerMoves({ commands: ["python -m bower.table restring 'my folder' P3.c1 --from=P3@0.2", "python -m bower.table restring work/x S11 --to=B5@1.6"] }), ["restring P3.c1 --from=P3@0.2", "restring S11 --to=B5@1.6"]);  // each move of one change on its own line, the folder left out
  assert.deepEqual(L.offerMoves({ commands: ["python -m bower.table nudge x B1 0 0 0.05 0"] }), []);  // one move: its words say it
  assert.deepEqual(L.keepBody({ ok: false, answer: "move 3 was taken back at once", taken_back: 3, keep_n: 3 }, { n: 3 }), { n: 3, keep: true });  // from the table's fields
  assert.deepEqual(L.keepBody({ ok: false, answer: "...", taken_back: 5, keep_n: 5 }, { trying: "t1" }), { n: 5, keep: true });  // a tried offer taken from the card: the offer the table names
  assert.equal(L.keepBody({ ok: false, answer: "To keep it anyway, take it again saying so" }, { n: 3 }), null);  // never learned from the words
  assert.equal(L.keepBody({ ok: false, taken_back: 3, keep_n: null }, { n: 3 }), null);  // keep_n None: no button
  assert.equal(L.takenBackWords({ ok: false, taken_back: 3, keep_n: null }), "It was taken back; it cannot be taken again saying keep from here (its offer number no longer holds).");
  assert.equal(L.takenBackWords({ ok: false, taken_back: 3, keep_n: 3 }), "");
  assert.equal(L.keepBody({ ok: false, taken_back: 3, keep_n: 3 }, { n: 3, keep: true }), null);  // never offered twice
  assert.equal(L.nowSaid("Nothing counted yet is yours to do; not yet counted: x.\nThe fabricator ...", "Nothing counted yet is yours to do; not yet counted: x."), true);  // a look's first line: not said again
  assert.equal(L.nowSaid("Took offer 3.\nNow: 2 yours.", "2 yours."), true);
  assert.equal(L.nowSaid("Took offer 3.", "2 yours."), false);
  assert.deepEqual(L.breaksWords({ makes_noes: [{ check: "wants.held", text: "cov-T2 (cover of T2.c1, at least 60% by year 5): not held." }, { check: "room" }] }), ["would break: cov-T2 (cover of T2.c1, at least 60% by year 5): not held."]);
  assert.equal(L.acceptedWords({ by: "hand", why: "the client asked" }), "accepted by hand: the client asked");
  assert.equal(L.acceptedWords({ by: "agent" }), "accepted by agent, no reason given");
  assert.equal(L.doingWords("/accept", { n: [3, 4] }), "Accepting cost 3, 4");
  assert.equal(L.offerMark({ words: "Move it" }), "");  // judged and clean: nothing beside it
  assert.equal(L.offerMark({ words: "Move it", makes_noes: [{ check: "room", short: "x" }] }), "cures this, but makes a new no");  // never a plain cure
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

test("a click picks what its ray hits first: a timber a few pixels off wins only where it lies nearer the eye", () => {
  const view = { target: [0, 0, 1], yaw: Math.PI, pitch: 0, distance: 8, radius: 3 };  // from the south, looking north
  const inv = V.invert(V.viewProjection(view, 1)), ray = V.rayFromPixel(50, 50, 100, 100, inv);
  const slack = V.nearPixels(V.PICK_SLACK_PX).map(([dx, dy]) => V.rayFromPixel(50 + dx, 50 + dy, 100, 100, inv));
  const boxC1 = box("C1", "container", [-0.2, -0.3, 0.8], [0.2, 0.1, 1.2]);
  const behind = box("B1", "timber", [0.03, 0.5, 0], [0.08, 0.6, 2]);  // a timber behind the box, its edge a pixel or two off the pointer
  assert.equal(V.pickNear([behind, boxC1], ray, slack).id, "C1");  // hit square, the box wins: the timber hidden behind it is never caught
  const wall = box("WALL", "block", [-3, 0.5, 0], [3, 0.7, 2.5]), front = box("P1", "timber", [0.03, -2.0, 0], [0.10, -1.97, 2]);
  assert.equal(V.pick([wall, front], ray).id, "WALL");  // the pointer misses the thin post by a hair...
  assert.equal(V.pickNear([wall, front], ray, slack).id, "P1");  // ...and the click still takes it, as it stands in front of the wall
  const cable = box("S1", "cable", [0.03, -2.0, 0], [0.036, -1.994, 2]);
  assert.equal(V.pick([wall, cable], ray).id, "WALL");
  const m = V.viewProjection(view, 1), onScreen = (list) => V.nearOnScreen(list, m, inv, 50, 50, 100, 100, V.NEAR_PX);
  assert.equal(onScreen([wall, cable]).id, "S1");  // a cable a fraction of a pixel wide, missed by a hair, between the slack rays: still taken
  const far = box("P3", "timber", [0.25, -2.0, 0], [0.27, -1.98, 2]);  // a thin post 7 or 8 pixels off the pointer, as one far off on the screen is missed by a hand
  assert.equal(onScreen([wall, far]).id, "P3");
  assert.ok(onScreen([wall, far]).t < V.pick([wall], ray).t);  // in front of the wall, so the click takes it
  assert.equal(onScreen([wall, box("P4", "timber", [0.9, -2.0, 0], [0.92, -1.98, 2])]), null);  // far off on the screen: not taken
  assert.equal(onScreen([wall]), null);  // a wall is no thin thing
  const leaves = { ...box("p1:cover:y1:slow", "cover", [-0.3, -1.0, 0], [0.05, -0.6, 2]), of: "p1" }, hidden = box("P2", "timber", [0.08, 0.0, 0], [0.14, 0.03, 2]);
  assert.equal(slack.map((r) => V.pick([hidden], r)).some(Boolean), true);  // a ray a few pixels off reaches the timber behind the leaves...
  assert.equal(V.pickNear([leaves, hidden], ray, slack).id, "p1:cover:y1:slow");  // ...but it is not caught through them
  assert.equal(V.pickNear([], ray, slack), null);  // empty ground or sky: nothing
});

test("Escape is the page's unless a box is being typed in, a hand's wobble is still a click, and a ball's first press comes near about the ball", () => {
  assert.equal(V.isTyping({ tagName: "INPUT", type: "text" }), true);
  assert.equal(V.isTyping({ tagName: "INPUT", type: "checkbox" }), false);
  assert.equal(V.isTyping({ tagName: "TEXTAREA" }), true);
  assert.equal(V.isTyping({ tagName: "CANVAS" }), false);
  assert.equal(V.isTyping({ tagName: "DIV", isContentEditable: true }), true);
  assert.equal(V.isTyping(null), false);
  assert.equal(V.isClick(2, 3), true); assert.equal(V.isClick(4, 4), false);
  const timber = box("B5", "timber", [-1.8, 0.1, 0.7], [-1.2, 0.25, 2.3]), whole = V.frame([box("A", "timber", [-4, -0.5, 0], [4, 0.5, 3]), timber], 1);
  const at = [-1.5, 0.17, 1.5], px = (v) => V.apply(V.viewProjection(v, 1), at);
  const near_ = V.nearAbout(whole, [timber], 1, at);
  assert.ok(near_.distance < whole.distance / 1.5, "nearer");
  const a = px(whole), b = px(near_);
  assert.ok(Math.abs(a[0] - b[0]) < 1e-6 && Math.abs(a[1] - b[1]) < 1e-6, "the ball stays under the pointer");
  assert.equal(V.nearAbout(near_, [timber], 1, at), near_);  // a second press: already near, the camera stays
});

test("the fast cover is drawn see-through round the slow one, the key says so, and a try's ghost is not the pick's blue", () => {
  const { bodies } = yearsModel();
  assert.equal(V.seeThrough(bodies[4]), true); assert.equal(V.seeThrough(bodies[3]), false); assert.equal(V.seeThrough(bodies[0]), false);
  assert.ok(V.FAST_ALPHA > 0.1 && V.FAST_ALPHA < 0.6);
  assert.match(V.legendWords(false, 0, 0, true), /slow pace.*see-through.*fast pace/);
  assert.equal(V.legendWords(false, 0, 0, false), "");
  assert.match(V.legendWords(true, 2, 10, false), /^Red: no\. .*2 of 10 timbers/);
  const apart = Math.hypot(...V.GHOST.map((c, k) => c - V.PICKED[k]));
  assert.ok(apart > 0.4, `the ghost's tint is ${apart} from the pick's`);
});

test("a plant's cover and a bed's marker say who they are, and gather that plant's notes", async () => {
  const L = await liveBlock();
  const model = { years: [{ id: "y1", year: 1, name: "Year 1" }], plants: [{ id: "p2", taxon: "akebia-quinata", bed: "bed2", climbs: ["P2.c1"] }, { id: "q1", taxon: "lonicera-henryi", bed: "bed2", climbs: ["P2.c1", "S8"] }],
    bodies: [{ id: "p2:cover:y1:slow", kind: "cover", of: "p2", year: "y1", pace: "slow", length_m: 1.1, breadth_m: { base: 0.085, tip: 0.085 } },
             { id: "p2:cover:y1:fast", kind: "cover", of: "p2", year: "y1", pace: "fast", length_m: 2.1, breadth_m: { base: 0.175, tip: 0.175 } },
             { id: "bed2:plant:y1", kind: "plant", of: "bed2", year: "y1" }] };
  const state = { stops: { groups: [{ rows: [{ short: "no figure for the dry wood in them", word: "unknown", about: ["p1", "p2"] }, { short: "a vine's own note", word: "no", about: ["q1"] }, { short: "rain at the beds not held", word: "unknown", about: ["bed2"] }] }] }, model };
  const info = L.infoFrom(state);
  assert.equal(L.thingOf(model.bodies[1]), "p2");
  assert.equal(info["p2:cover:y1:fast"].label, "p2, akebia-quinata, climbs P2.c1 from bed2. By Year 1: 1.10 m up it at the slow pace, 85 mm broad; 2.10 m at the fast, 175 mm broad: 1 open");
  assert.deepEqual(info["p2:cover:y1:fast"].notes, ["no figure for the dry wood in them"]);
  assert.equal(info["p2:cover:y1:slow"].label, info["p2:cover:y1:fast"].label);  // the slow and the fast say the same plant
  assert.equal(info["bed2:plant:y1"].label, "bed2, where 2 plants grow: p2, akebia-quinata, climbs P2.c1; q1, lonicera-henryi, climbs P2.c1, S8: 3 open");
  assert.equal(info["bed2:plant:y1"].worst, "no");
  const lone = { id: "x:cover:y1:slow", kind: "cover", of: "x", year: "y1", pace: "slow", length_m: 2.909, breadth_m: { base: 0.05, tip: 0.09 } };
  assert.match(L.coverWords(lone, { bodies: [lone], years: model.years }), /^x's cover\. By Year 1: 2\.91 m up it at the slow pace, 50 to 90 mm broad \(no fast reach drawn this year\)$/);
  assert.deepEqual(L.modelFrom({ model: { bodies: [] }, plants: model.plants }).plants, model.plants);
});

test("a move that takes two places: the second click fills it with the next free name, or says why it cannot take that place", async () => {
  const L = await liveBlock();
  const taken = ["P2", "B1", "B2", "S1", "S2", "S10", "MT.1", "MT.8", "wall", "p1", "p2", "bed2", "P2.c1"];
  assert.equal(L.nextName(taken, "S"), "S3"); assert.equal(L.nextName(taken, "MT."), "MT.2"); assert.equal(L.nextName([], "T"), "T1");
  const first = { line: "P2", m: 2.791, point: [0, 0, 2.79] }, onB1 = { kind: "timber", id: "B1", line: "B1", m: 1.2, point: [1, 0.2, 2.1] };
  assert.equal(L.TWO.span.button(first), "Span a cable from P2 at 2.79 m to...");
  assert.deepEqual(L.fillTwo("span", first, onB1, taken), { move: "span S3 P2@2.79 B1@1.20", cursor: 23 });
  const touching = { ...onB1, point: [0.08, 0.05, 2.8] };  // B1 where it crosses P2: the two clicked faces a section apart
  assert.equal(L.fillTwo("join", first, touching, taken).move, "join MT.2 P2@2.79 B1@1.20 --what=");
  assert.match(L.fillTwo("join", first, onB1, taken).refused, /^Not B1 at 1\.20 m: it is 1\.23 m from P2 at 2\.79 m, and a joint is where two timbers touch: where B1 crosses or meets P2\.$/);  // no joint where they do not meet: the model would draw nothing, the check would say no
  { // with the lines known, the joint goes where the centre lines come nearest near the two clicks
    const line = (from, to, n = 21) => ({ length: Math.hypot(...to.map((v, k) => v - from[k])), points: Array.from({ length: n }, (_, i) => from.map((v, k) => v + (to[k] - v) * i / (n - 1))) });
    const alongs = { P2: line([0, 0, 0], [0, 0, 3], 31), B1: line([0.1, 0, 2], [1.1, 0, 3]) };  // B1 leaves P2's side at 2 m, 100 mm off its centre line
    const made = L.fillTwo("join", { line: "P2", m: 2.2, point: [0.05, 0, 2.2] }, { kind: "timber", id: "B1", line: "B1", m: 0.35, point: [0.35, 0, 2.3] }, taken, alongs);
    assert.equal(made.move, "join MT.2 P2@2.00 B1@0.00 --what=");
    assert.match(made.said, /^Where P2 and B1 come nearest near your clicks: P2 at 2\.00 m, B1 at 0\.00 m, 100 mm centre to centre\.$/);
    const far = L.fillTwo("join", { line: "P2", m: 0.5, point: [0.05, 0, 0.5] }, { kind: "timber", id: "B1", line: "B1", m: 1.0, point: [0.8, 0, 2.7] }, taken, { P2: line([0, 0, 0], [0, 0, 1]), B1: alongs.B1 });
    assert.match(far.refused, /^Not B1 at 1\.00 m: near your clicks it comes .* m from P2, centre to centre, and a joint is where two timbers touch/);
  }
  assert.equal(L.fillTwo("branch", first, { kind: "block", id: "wall", point: [0.512, 0.749, 1.8], normal: [0, -1, 0] }, taken).move, "branch B3 P2@2.79 --to=0.51,0.6,1.8");  // just off the wall's face
  { const wall = box("wall", "block", [-3, 0.75, 0], [3, 1.05, 3]), hit = V.pick([wall], { origin: [0, -5, 1], dir: [0, 1, 0] });
    assert.deepEqual(hit.normal.map((x) => Math.round(x)), [0, -1, 0]); }  // the face's normal, toward the eye
  assert.equal(L.fillTwo("branch", first, { kind: "ground", id: "ground", point: [1.234, -0.5, 0] }, taken).move, "branch B3 P2@2.79 --to=1.23,-0.5,0");
  assert.equal(L.fillTwo("tie", first, { kind: "block", id: "wall", point: [0, 0.75, 2] }, taken).move, "tie T1 P2@2.79 --to=wall");
  const hole = { kind: "hole", id: "B1:hole:S8", line: "B1", m: 0.4, point: [1, 0, 2] };  // a click on a cut is a place on its timber
  assert.equal(L.fillTwo("span", first, hole, taken).move, "span S3 P2@2.79 B1@0.40");
  // a click the move cannot take: said in words, nothing filled
  assert.match(L.fillTwo("span", first, { kind: "block", id: "wall", point: [0, 0, 0] }, taken).refused, /^Not wall, a neighbour: a cable spans from a timber to a timber\.$/);
  assert.match(L.fillTwo("span", first, { ...onB1, id: "P2", line: "P2" }, taken).refused, /another timber/);
  assert.match(L.fillTwo("tie", first, onB1, taken).refused, /^Not B1 at 1\.20 m: .*neighbour/);
  assert.match(L.fillTwo("branch", first, { kind: "sky", id: "", point: null }, taken).refused, /^Not nothing there: /);
  // a plant: the bed picked, then what it climbs; the kind left where the cursor is
  const bed = { bed: "bed2", point: [0, 0, 0] };
  assert.equal(L.TWO.plant.button(bed), "Plant in bed2 to climb...");
  const planted = L.fillTwo("plant", bed, { kind: "cable", id: "P2.c1", point: [0, 0, 1] }, taken);
  assert.deepEqual(planted, { move: "plant p3  bed2 P2.c1", cursor: 9 });
  assert.equal(L.fillTwo("plant", bed, onB1, taken).move, "plant p3  bed2 B1");
  assert.match(L.fillTwo("plant", bed, { kind: "block", id: "wall", point: [0, 0, 0] }, taken).refused, /climbs a cable or a timber/);
  assert.equal(L.placeWords(onB1), "B1 at 1.20 m"); assert.equal(L.placeWords({ kind: "ground", point: [1.234, 2, 0] }), "the ground at 1.23, 2");
  assert.deepEqual(L.modelFrom({ model: { bodies: [] }, taken }).taken, taken);
  assert.ok(V.ON_TIMBER.has("hole") && !V.ON_TIMBER.has("cable"));
});

test("a try's card says each check as it stands, which way it went, and when the move can be taken", async () => {
  const L = await liveBlock();
  assert.equal(L.countWords({ no: 1, costs: 2, unknown: 0, fine: 4 }), "1 no, 2 costs");
  assert.equal(L.countWords({ no: 0, costs: 0, unknown: 0, fine: 3 }), "nothing open");
  const said = { check: "meetings", title: "Where timbers meet", state: "said", before: { no: 0, costs: 1, unknown: 0, fine: 2 }, after: { no: 1, costs: 1, unknown: 0, fine: 1 }, came: ["[no] B5: too near"], went: [], came_open: 1, went_open: 0 };
  assert.equal(L.stageLine(said), "Where timbers meet: 1 costs before, 1 no, 1 costs after");
  assert.equal(L.stageMood(said), "worse");
  assert.equal(L.stageMood({ ...said, came: [], went: ["[costs] B5: glued"], came_open: 0, went_open: 1 }), "better");
  assert.equal(L.stageMood({ ...said, came: ["[no] B5: too near"], came_open: 0, went_open: 0 }), "said");  // the counts are the fact, never a row's words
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
  assert.deepEqual(L.answerParts("Took P2.", { came: ["[no] B2a: x"], went: [], changed: [], aside: "and 3 more about what the move did not touch", also: [{ named: "what the planting gives", how: "changed", rows: ["[unknown] n1: its carbon"] }] }).lines,
    ["came: [no] B2a: x", "and 3 more about what the move did not touch", "also, since the check of what the planting gives was asked again (not the move's doing): [unknown] n1: its carbon"]);  // a check asked again is said apart from the move's own rows
  assert.equal(L.undrawnWords([{ id: "B2a.bound", kind: "meetings", changed: ["bolts", "bolt count"] }]), "not drawn in the model: B2a.bound's bolts and bolt count");  // a bolt try: what the model does not draw, said, never "nothing would change"
  assert.equal(L.undrawnWords([]), "");
  assert.equal(L.stageLine({ title: "Room", state: "said", older: true, before: { no: 0 }, after: { no: 0 } }), "Room *: nothing open, as the last look said by older checks");
  // a before that is not like the after is never set against it as if the move made the difference
  assert.equal(L.stageLine({ title: "How it stands", state: "said", older: true, before: { unknown: 0 }, after: { unknown: 8 } }), "How it stands *: 8 unknown after; the last look said nothing open, but by older checks, so it is no fair before");
  assert.equal(L.stageLine({ title: "How it stands", state: "said", unheard: true, before: { unknown: 0 }, after: { unknown: 8 } }), "How it stands: 8 unknown after; not asked before (the last look had no answer from it)");
  assert.deepEqual(L.stageMore({ came: ["[no] B5: x"], went: [], changed: ["stays: [no] S11: 24 mm (24 mm where it was 27 mm)"], asked: "asked whole, as a look asks: standing: 9 checks in 4 s", unanswered: "answered for the folder, not here: standing.joins" }),
    ["came: [no] B5: x", "stays: [no] S11: 24 mm (24 mm where it was 27 mm)", "asked whole, as a look asks: standing: 9 checks in 4 s", "answered for the folder, not here: standing.joins"]);
  assert.deepEqual(L.stageMore({ came: [], went: [], aside: "and 19 more about what the move did not touch" }), ["and 19 more about what the move did not touch"]);  // against an older before, the untouched are counted, not listed
  assert.equal(L.stageLine({ ...said, after: said.before, pending: "1 no: a cure has not been looked for yet" }), "Where timbers meet: 1 costs, as before. 1 no: a cure has not been looked for yet");
  assert.equal(L.stageLine({ ...said, title: "Looking for cures", after: said.before, cured: "2 of 5 no have a cure to offer" }), "Looking for cures: 2 of 5 no have a cure to offer; 1 costs, as before");
});

test("the grown layer: a band a cable by how much the run covers, the stems as lines by plant, said apart from the estimate", async () => {
  const supports = [{ support: "c1", length_m: 2, plants: ["p1"], points: [[0, 0, 0], [0, 0, 1], [0, 0, 2]], phases: [{ phase: "y1", year: 1, as_modelled_m: 0, low_m: 0, high_m: 0.2 }, { phase: "y5", year: 5, as_modelled_m: 2, low_m: 1.2, high_m: 2 }], falls: [], unled: null },
    { support: "gone", length_m: 1, plants: [], points: [], phases: [{ phase: "y5", year: 5, as_modelled_m: 1 }] }];
  const bands = V.bandsOf(supports);
  assert.deepEqual(bands.map((b) => [b.support, b.phase, b.share]), [["c1", "y1", 0], ["c1", "y5", 1]]);  // a support the design does not hold is not drawn
  assert.deepEqual(bands[0].colour, V.GROWN_PALE); assert.deepEqual(bands[1].colour, V.GROWN_DEEP);  // pale for nothing covered, deep for all of it
  const t = V.tubeAlong(supports[0].points, 0.03, 6);
  assert.equal(t.positions.length, 3 * 3 * 6); assert.equal(t.indices.length, 2 * 6 * 6);  // three rings of six, two spans of twelve triangles
  near(Math.hypot(t.positions[0], t.positions[1]), 0.03);
  const sets = V.stemSegments([{ plant: "p2", order: 0, points: [[0, 0, 0], [0, 0, 1], [0, 0, 2]] }, { plant: "p2", order: 2, points: [[0, 0, 1], [0.2, 0, 1.1]] }, { plant: "p1", order: 0, points: [[1, 0, 0]] }], ["p1", "p2"]);
  assert.deepEqual(sets.map((x) => [x.plant, x.order0, x.pos.length]), [["p2", true, 12], ["p2", false, 6]]);  // a stem of one point draws nothing; side shoots apart from the stems from the bed
  assert.deepEqual(sets[0].colour, V.STEM_HUES[1]);  // coloured by the plant's place among the plants
  const tubes = V.stemTubes([{ plant: "p2", order: 0, points: [[0, 0, 0], [0, 0, 1], [0, 0, 2]] }, { plant: "p2", order: 0, points: [[1, 0, 0], [1, 0, 1]] }, { plant: "p2", order: 1, points: [[0, 0, 1], [0.2, 0, 1.1]] }], ["p1", "p2"]);
  assert.deepEqual(tubes.map((x) => [x.plant, x.positions.length / 3, x.indices.length / 3]), [["p2", 18 + 12, 24 + 12]]);  // the stems from the bed as solid tubes, one body a plant; side shoots stay lines
  assert.deepEqual(tubes[0].colour, V.STEM_HUES[1]); assert.ok(V.SHOOT_ALPHA >= 0.85);
  // a stem is a plant: dark green or brown against the pale ground and a grey wall, lit (x1) and in shade (x0.58, the shader's least); side shoots lighter, never paler than the wall
  const ground = [0.98, 0.98, 0.97], wall = [0.7, 0.7, 0.7], shaded = wall.map((v) => v * 0.58);
  for (const c of V.STEM_HUES) {
    const s = V.shootColour(c);
    assert.ok(V.contrast(c, ground) >= 7 && V.contrast(c, wall) >= 3.5 && V.contrast(c.map((v) => v * 0.58), shaded) >= 2.4, c);  // the stem from the bed, a tube shaded as the wall is
    assert.ok(V.contrast(s, ground) >= 4.5 && V.contrast(s, wall) >= 2.2, s);  // a side shoot, a line drawn unshaded
    assert.ok(V.luminance(s) > V.luminance(c) && V.luminance(s) < V.luminance(wall), s);
    assert.ok(c[2] < Math.max(c[0], c[1]) && c[2] <= c[1], c);  // greens and browns: never blue or violet
  }
  near(Math.hypot(tubes[0].positions[0], tubes[0].positions[1]), V.STEM_TUBE_M);
  assert.match(V.legendWords(false, 0, 0, true, { stems: true, stale: true }), /^Grown, the simulator's run of this design: .*how much, not where.*The grown stems: those from the bed dark and thick, side shoots thin and a lighter green.*faded/);
  assert.ok(!/Estimate/.test(V.legendWords(false, 0, 0, true, { stems: false })));  // never both
  assert.match(V.legendWords(false, 0, 0, true, null), /^Estimate, the library's pace: /);
  const L = await liveBlock();
  const stems = { ok: true, run: "as_modelled", not_drawn: ["the low and high runs", "thickness", "leaves"], stale: true, says: "This growth run is of the design as it stood before your last changes: grow again to see it as it is now.", phase: { phase: "y5", year: 5, stems: [] } };
  const w = L.grownWords({ fresh: true, supports }, "y5", stems);
  assert.equal(w.head, "Shown: grown, the simulator's run of this design.");
  assert.equal(w.stems, "Grown stems at the end of year 5, as modelled (the low and high runs, thickness and leaves are not drawn). This growth run is of the design as it stood before your last changes: grow again to see it as it is now.");
  assert.equal(w.rows[0], "c1: 2 m of its 2 m covered as modelled (the low and high runs: 1.2 m to 2 m), climbed by p1");
  assert.match(L.grownWords({ supports }, "y3", { ok: false, missing: true, answer: "No grown stems for this design." }).head, /The run has no figures for this year: it has y1 and y5\.$/);  // only the run's own years
  assert.equal(L.grownWords({ supports }, "y5", { ok: false, missing: true, answer: "No grown stems for this design." }).stems, "No grown stems for this design.");
  const falls = L.grownWords({ supports: [{ ...supports[0], falls: [{ run: "as_modelled", plant: "p1", from_phase: "y1", phase: "y5", from_m: 0.3, to_m: 0, why: ["trim_to_bounds"] }] }] }, "y5", null).rows;
  assert.equal(falls[1], "p1's grown cover on c1 falls from 0.3 m by y1 to 0 m by y5 (the simulator says: trim_to_bounds)");
});

test("what the simulator said of a cable: its fall said in the plants check's words, listed in a fold of that cable's own, and a mark on the cable that opens to the same words", async () => {
  const L = await liveBlock();
  const said = [{ plant: "p1", run: "as_modelled", kind: "no_way_on", years: [1, 3], words: "Of p1 at c1, the simulator had a stem find no way on there.", in_text: false },
    { plant: "p1", run: "low", kind: "stopped", years: [2, 2], words: "Of p1 at c1, the simulator had a stem stop there.", in_text: true }];
  const fall = { run: "as_modelled", plant: "p1", from_phase: "y1", phase: "y5", from_m: 0.3, to_m: 0, why: ["trim_to_bounds"], words: "p1's stem on c1 was cut back to the bounds between y1 and y5." };
  const c1 = { support: "c1", length_m: 2, plants: ["p1"], points: [[0, 0, 0], [0, 0, 1], [0, 0, 3]], phases: [{ phase: "y5", year: 5, as_modelled_m: 1, low_m: 1, high_m: 1 }], falls: [fall, { ...fall, plant: null, why: ["p1: trim_to_bounds"], words: "together, cut back" }], said, unled: null };
  const quiet = { ...c1, support: "c2", falls: [], said: [] };
  const w = L.grownWords({ supports: [c1, quiet] }, "y5", null);
  assert.equal(w.rows[1], fall.words);  // the words, not "trim_to_bounds"
  assert.ok(!w.rows.some((r) => /trim_to_bounds/.test(r)));
  assert.deepEqual(w.said, [{ support: "c1", words: [said[0].words, said[1].words, fall.words] }]);  // only the cable something was said of; the plant's own fall, not the together figure
  const marks = L.grownMarks({ supports: [c1, quiet, { ...c1, support: "gone", points: [] }] });
  assert.deepEqual(marks.map((m) => [m.id, m.at]), [["said:c1", [0, 0, 1.5]]]);  // half way along the cable; a support the design does not hold gets none
  assert.deepEqual(marks[0].notes, w.said[0].words);
  assert.match(marks[0].label, /^c1: what the simulator said of it \(3\); the mark is on the cable, not at the place$/);
  const balls = V.saidBodies(marks);
  assert.equal(balls.length, 1); assert.equal(balls[0].kind, "said"); assert.equal(V.group("said"), "plants");
  near(Math.max(...balls[0].positions.filter((_, i) => i % 3 === 2)), 1.5 + V.SAID_RADIUS_M);
  assert.match(PAGE, /class: "said", name: "grown-said"/);  // one cable's fold open at a time
  assert.match(PAGE, /marks: grownMarks\(model\.grown\)/);
});

test("an offer of several moves lists each, with a try of it and the moves before it beside every one but the last, which is the offer's own try", async () => {
  const L = await liveBlock();
  assert.deepEqual(L.offerMoves({ commands: ["python -m bower.table nudge work/x P1 1 0 0 0.05", "python -m bower.table restring work/x P1.c1 --tension=low"] }), ["nudge P1 1 0 0 0.05", "restring P1.c1 --tension=low"]);
  assert.equal(L.uptoWords(3), "3 moves, taken as one change. To see what each adds, try the moves up to it; \"try\" beside the offer tries all 3.");
  assert.equal(L.uptoButton(1), "try this one"); assert.equal(L.uptoButton(2), "try 1 to 2");
  assert.match(L.NUMBERED_TRIES, /data-do='upto'/);  // its number is the last look's: it waits while a move changes the design, as the offer's own try does
  assert.match(PAGE, /else if \(b\.dataset\.do === "upto"\) tryIt\(\{ n: \+b\.dataset\.n, upto: \+b\.dataset\.k \}\)/);
  assert.match(PAGE, /data: \{ do: "upto", n: String\(n\), k: String\(i \+ 1\) \}/);
});

test("the page says which design is open and lists the others to open, in words; a design that cannot be read is said in words, not a status number", async () => {
  const L = await liveBlock();
  assert.equal(L.designHead({ name: "arbour", opened: "t3-grown/arbour" }), "Open: arbour, work/t3-grown/arbour. Open another design");
  assert.equal(L.designRow({ name: "arbour", path: "t3-grown/arbour", changed: "2026-12-10 18:35" }), "arbour: work/t3-grown/arbour, changed 2026-12-10 18:35");
  assert.equal(L.designRow({ name: "arbour", path: "t3-grown/arbour", changed: "2026-12-10 18:35", moves: 54, grown: true }), "arbour: work/t3-grown/arbour, changed 2026-12-10 18:35, 54 moves, grown");  // copies told apart
  assert.match(PAGE, /\$\{typed \? "" : `&most=\$\{DESIGNS_FIRST\}`\}/); assert.equal(L.DESIGNS_FIRST, 12);  // the newest listed at once on opening, before anything is typed
  assert.equal(L.designsSaid({ designs: new Array(200).fill({}), count: 368, depth: 3 }), "368 designs, the newest 200 shown: search to find another (folders under work/ to 3 deep whose name is the design's own; work/grove is left out), newest first.");
  assert.equal(L.designsSaid({ designs: [], count: 0, depth: 3 }), "No design matches.");
  assert.equal(L.stateFault(500, "arbour: is in a folder called 'hedgescreen'"), "This design could not be read: arbour: is in a folder called 'hedgescreen'. Open another design below, or put it right and the page shows it again.");
  assert.doesNotMatch(L.stateFault(500, ""), /500/);
  assert.match(PAGE, /fetch\(withToken\(`\/designs\?q=/); assert.match(PAGE, /fetch\(withToken\("\/open"\)/);
  assert.match(PAGE, /if \(r\.ok && j\.ok\) \{ location\.reload\(\); return; \}/);  // the page begins again from the design now served
});

test("every request the page makes carries the token as a well-formed address, a path with its own query too", async () => {
  const L = await liveBlock();
  assert.equal(L.tokenUrl("/model", "a b"), "/model?t=a%20b");
  assert.equal(L.tokenUrl("/stems?phase=y1", "tok"), "/stems?phase=y1&t=tok");  // "?t=" after a "?" was refused (403): the page said "the server said 403" under grown
  assert.equal(L.tokenUrl("/state", "tok", "&since=v1"), "/state?t=tok&since=v1");
  for (const a of [L.tokenUrl("/stems?phase=y10", "x/y"), L.tokenUrl("/taxa", "x/y"), L.tokenUrl("/state", "x/y", "&since=1")]) {
    const u = new URL(a, "http://127.0.0.1:1");
    assert.equal(u.searchParams.getAll("t").length, 1); assert.equal(u.searchParams.get("t"), "x/y"); assert.equal((a.match(/\?/g) || []).length, 1);
  }
  const script = PAGE.slice(PAGE.indexOf("/* live: ends */"));
  const fetches = script.match(/\bfetch\(/g) || [];
  assert.ok(fetches.length >= 6, fetches.length);
  assert.equal((script.match(/\bfetch\(withToken\(/g) || []).length, fetches.length, "a fetch( that does not go through withToken");
  assert.doesNotMatch(PAGE, /XMLHttpRequest|EventSource|new WebSocket|navigator\.sendBeacon/);  // no other way of asking the server
  assert.match(script, /const withToken = \(path, extra = ""\) => tokenUrl\(path, token, extra\)/);
});

test("with grown shown the year control stops only at the run's phases and says the grown figure; with the estimate, every year as before", async () => {
  const years = [{ id: "y0", year: 0 }, { id: "y1", year: 1 }, { id: "y2", year: 2 }, { id: "y3", year: 3 }, { id: "y5", year: 5 }, { id: "y10", year: 10 }];
  assert.deepEqual(V.yearStops(years, null), [0, 1, 2, 3, 4, 5]);
  assert.deepEqual(V.yearStops(years, ["y10", "y1", "y5", "y3", "y7"]), [1, 3, 4, 5]);  // a phase the model has no year for is not a stop
  assert.deepEqual(V.yearStops(years, ["y7"]), [0, 1, 2, 3, 4, 5]);
  assert.equal(V.nearestStop([1, 3, 4, 5], 2), 3); assert.equal(V.nearestStop([1, 3, 4, 5], 0), 1); assert.equal(V.nearestStop([1, 3], 5), 3); assert.equal(V.nearestStop([1, 3], 3), 3);
  const L = await liveBlock();
  const grown = { supports: [
    { support: "c1", unled: null, phases: [{ phase: "y1", year: 1, as_modelled_m: 0.25, low_m: 0.1, high_m: 0.3 }, { phase: "y10", year: 10, as_modelled_m: 2, low_m: 1.5, high_m: 2 }, { phase: "y3", year: 3, as_modelled_m: 1, low_m: 0.5, high_m: 1.2 }] },
    { support: "c2", unled: { support: "c2", plants: ["q6"], said: [] }, phases: [{ phase: "y1", year: 1, as_modelled_m: 0, low_m: 0, high_m: 0 }, { phase: "y3", year: 3, as_modelled_m: 0.5, low_m: 0.6, high_m: 0.4 }] }] };
  assert.deepEqual(L.grownPhases(grown), ["y1", "y3", "y10"]);
  assert.equal(L.grownYearWords(grown, { id: "y3", year: 3, covered_m: 43.9 }), "Year 3, grown: 1.5 m of cable covered as modelled (the low run 1.1 m, the high run 1.6 m); on 1 of the 2 the run left out a plant it did not lead onto it, so the figure there is not a reading of the design");
  assert.equal(L.grownYearWords(grown, { id: "y10", year: 10 }), "Year 10, grown: 2 m of cable covered as modelled (the low run 1.5 m, the high run 2 m)");
  assert.equal(L.grownYearWords(grown, { id: "y2", year: 2 }), "Year 2: the growth run has no figures for this year");
  assert.equal(V.yearWords({ id: "y1", year: 1, covered_m: 22.216 }), "Year 1: 22.2 m of cable covered");  // the estimate's words, unchanged
  assert.match(PAGE, /view\.yearsShown\(leaves === "grown" \? grownPhases\(g\) : null, leaves === "grown" \? \(y\) => grownYearWords\(g, y\) : null\)/);
});
