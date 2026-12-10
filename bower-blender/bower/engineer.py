"""The model the standing sieve solves, written out for an engineer to load into a solver of their own.

    python -m bower.engineer <folder> [--phase=<id>] [--bound=timber|hoped] [--out=<file.json>]
    python -m bower.engineer <folder> --page      one page: exactly what is asked of the engineer, by name and figure

The sieve (bower/standing.py) has had no engineer look at it, and the first thing an engineer
asks for is the model, not the answer. This writes the very stick model the sieve solves, for
one year and one bound (by default the first year, timber alone): its nodes, members, materials,
supports, joins and loads, every choice the sieve made that an engineer may reject (`assumed`),
and the sieve's own answer for the same case (`ours`), so that theirs can be set against it.

The case written is the kindest the sieve tries: every join rigid and every foot held in all six
freedoms. Each join and foot says what the sieve also tries it as (a pin). Units are newtons,
metres, kilograms and seconds. Nothing here is a check: it judges nothing.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

if __name__ == "__main__" and not __package__:  # run as a file: be the bower package's module
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import bower  # noqa: F401

    __package__ = "bower"

import numpy as np

from . import notes as N
from .book import BookError
from . import standing as S
from . import structure

SCHEMA = "bower.engineer/1"
BOUNDS = ("timber", "hoped", "grown")  # timber alone (living wood carrying nothing), everything hoped for (the trees at their most), or the trees as the simulator grew them
FREEDOMS = ["ux", "uy", "uz", "rx", "ry", "rz"]


def _r(x, places: int = 6):
    return round(float(x), places) + 0.0


def _vec(v, places: int = 6) -> list:
    return [_r(c, places) for c in v]


def _join_source(label: str) -> tuple[str, str]:
    """What kind of join a pair belongs to, from the words the sieve gave it, and whether the structure states it or the sieve assumed it."""
    if label.startswith("the stem "):
        return "a stem growing on from another", "stated"
    if label.startswith("the bond "):
        return "bond between stems (or a stem and a timber)", "stated"
    if "'s end at " in label:
        return "drawn: line ends that name the same node", "stated"
    for what in S.STATED:
        if label.startswith(f"the {what} joint "):
            return f"stated {what}", "stated"
    if label.startswith("where "):
        return "found where two timbers pass through, touch or run together", "assumed"
    return "joined by the sieve", "assumed"


def _phase(s, phase_id):
    phases = sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"])
    if phase_id is None:
        return phases[0] if phases else None
    found = next((p for p in phases if p.get("id") == phase_id), None)
    if found is None:
        raise SystemExit(f"{s.name} has no phase {phase_id!r}: its phases are {', '.join(p['id'] for p in phases) or 'none'}")
    return found


def model(folder, phase_id: str | None = None, bound: str = "timber", plants=None) -> dict:
    """The model of one year and one bound, as a dict ready to be written as JSON. `plants` is the plants' voice's answer where it has been asked already."""
    from . import meetings as M

    if bound not in BOUNDS:
        raise SystemExit(f"--bound is one of {', '.join(BOUNDS)}, not {bound!r}")
    folder = Path(folder)
    s = structure.read(folder, sound=False)
    book = S.read_book(S.BOOK_PATH)
    mat = S.material(book)
    phase = _phase(s, phase_id)
    pid, year = (phase["id"], phase["year"]) if phase else (None, 0)
    found = M.find(s)
    here, found_here = s, found
    spans = S.stretches(s)
    if spans is not None and pid is not None:
        ids = next(i for pids, i in spans if pid in pids)
        here, found_here = S.in_phase(s, ids), S.meetings_in(found, ids)
    if plants is None:
        plants = S.plants_answer(folder) if s.living_members and s.phases else {}
    plants_said = isinstance(plants, dict)
    plants = plants if plants_said else {}
    push = book.value(S.PUSH_FIGURE) if S.PUSH_FIGURE in book else None
    ratio = S.shear_ratio_figure(book)
    grown = None
    if bound == "grown":
        from . import counts

        counting = [m for m in counts.planned(here).get(pid, []) if m in {x.get("id") for x in here.living_members if isinstance(x, dict)}]
        grown = S.grown_diameters(s, plants, pid, counting, N.state(folder))
        if grown["stale"] or not S.any_grown(s, plants):
            raise SystemExit(f"{s.name}: nothing grown to write a grown model from ({grown['stale'] or 'the plants voice gives no grown thickness'}): node drawings-in-code/table/grow.mjs grows it")
    cases, built, solved_by, n_stems, n_bonds, frame = S.bound_of(here, found_here, mat, plants, pid, year, bound in ("hoped", "grown"), ratio.value, s, push=push, diameters=grown["low"] if grown else None)

    X = np.asarray(frame.points, dtype=float)
    taxa = {p.get("id"): p.get("taxon") for p in s.plants if isinstance(p, dict)}
    plant_of = {m.get("id"): m.get("plant") for m in s.living_members if isinstance(m, dict)}

    nodes = [{"id": f"N{i + 1}", "x": _r(p[0]), "y": _r(p[1]), "z": _r(p[2]), "from": {"line": frame.node_line[i], "at_m": _r(frame.node_at[i], 4)}} for i, p in enumerate(X)]

    # materials: the timber's from the book, each stem kind's from the plants' voice
    def cite(key):
        f = book.get(key)
        return {"source": f.source, "status": f.status, "read": bool(f.read)}

    cls = book.get("timber.class")
    timber_name = cls.unit.split(": ")[-1] if ": " in cls.unit else "timber"
    materials = {timber_name: {
        "E_n_per_m2": mat["E"], "E_from": cite("timber.E_mean_n_per_m2"),
        "G_n_per_m2": mat["G"], "G_from": cite("timber.G_mean_n_per_m2"),
        "density_kg_per_m3": mat["rho"], "density_from": cite("timber.density_kg_per_m3"),
        "class": {"value": timber_name, "status": cls.status, "source": cls.source},
    }}
    stem_material = {}
    for b, (d, e, g, rho) in frame.round_beams.items():
        taxon = taxa.get(plant_of.get(frame.beams[b][5])) or "an unknown kind"
        name = f"green wood of {taxon}"
        if name not in materials:
            fig = S.green_figures(plants, taxon)
            materials[name] = {
                "E_n_per_m2": e, "E_from": {"source": f"the plants' voice: {fig['source']}", "status": fig["status"], "read": not fig["unread"], "note": "the low end of the kind's stiffness"},
                "G_n_per_m2": g, "G_from": {"source": ratio.source, "status": ratio.status, "read": False},
                "density_kg_per_m3": rho, "density_from": {"source": "the plants' voice" if fig["rho"] else "not known: the stem is taken as massless", "status": fig["status"] if fig["rho"] else "guess", "read": not fig["unread"]},
            }
        stem_material[b] = name

    # members: one straight piece between two stations, its section square to it
    chord = X[[b[1] for b in frame.beams]] - X[[b[0] for b in frame.beams]]
    members, q_rows, stretch = [], [], []
    for b, beam in enumerate(frame.beams):
        i, j, hint, width, depth, line, arc = beam
        L = float(np.linalg.norm(chord[b]))
        ex = chord[b] / L
        ey = np.asarray(hint, float) - np.dot(hint, ex) * ex
        ey /= np.linalg.norm(ey)
        flat = np.cross((0.0, 0.0, 1.0), ex)
        flat = flat / np.linalg.norm(flat) if np.linalg.norm(flat) > 1e-9 else np.array([0.0, 1.0, 0.0])
        roll = math.degrees(math.atan2(float(np.dot(np.cross(flat, ey), ex)), float(np.dot(flat, ey))))
        if b in frame.round_beams:
            d = frame.round_beams[b][0]
            section = {"shape": "round", "diameter_m": _r(d)}
            A, Iy, Iz, J, shape = math.pi * d**2 / 4, math.pi * d**4 / 64, math.pi * d**4 / 64, math.pi * d**4 / 32, S.ROUND_SHEAR_SHAPE
            material = stem_material[b]
            rho = frame.round_beams[b][3]
        else:
            section = {"shape": "rectangle", "width_m": _r(width), "depth_m": _r(depth)}
            A, Iy, Iz, J, shape = width * depth, width * depth**3 / 12, depth * width**3 / 12, S.torsion_constant(width, depth), S.SHEAR_SHAPE
            material = timber_name
            rho = mat["rho"]
        members.append({"id": f"M{b + 1}", "nodes": [f"N{i + 1}", f"N{j + 1}"], "is": line, "length_m": _r(L), "arc_m": _r(arc if arc is not None else L), "section": section,
                        "area_m2": A, "I_about_width_axis_m4": Iy, "I_about_depth_axis_m4": Iz, "torsion_constant_m4": J, "shear_shape": _r(shape),
                        "width_axis": _vec(ey), "roll_deg": _r(roll, 3), "material": material})
        q = np.array([0.0, 0.0, -rho * mat["g"] * A]) + np.asarray(frame.per_m.get(b, (0.0, 0.0, 0.0)))
        q_rows.append(q * ((arc if arc is not None else L) / L))
        stretch.append((arc if arc is not None else L) / L)

    held = S.held_feet(frame, "fixed")
    supports = []
    for i in sorted(held):
        foot = i in frame.feet
        tie = frame.held_to.get(i) if not foot else None
        supports.append({"node": f"N{i + 1}", "held": [FREEDOMS[k] for k, h in enumerate(held[i]) if h],
                         "why": "a foot of the structure" if foot else
                                f"tie {tie['id']}: {tie['line']} at {tie['at_m']:.3f} m held to the {tie['to']} ({'stiff' if tie['holds'] == 'stiff' else 'a pin'}), the {tie['to']} taken as rigid and able to hold it, which is the site's to confirm" if tie else
                                "the root of a stem whose timber is gone, taken as a pin (a guess)",
                         **({"tie": tie["id"], "to": tie["to"], "block_point": tie["point"]} if tie else {}),
                         "also_tried_as": "a pin: the three shifts held, the three turns free" if foot else None})

    joins = []
    for (a, b), label in zip(frame.joints, frame.joint_labels):
        kind, states = _join_source(label)
        holds = frame.joint_holds.get((a, b))  # where its meeting states how it holds, that one way only
        joins.append({"nodes": [f"N{a + 1}", f"N{b + 1}"], "kind": kind, "words": label, "states": states, "apart_m": _r(np.linalg.norm(X[b] - X[a]), 4),
                      "stiffness": {f: ("rigid" if holds != "pin" or f.startswith("u") else "free") for f in FREEDOMS},
                      "also_tried_as": None if holds else "a pin: rigid in the three shifts, free in the three turns", **({"holds": holds, "holds_from": "stated on the meeting"} if holds else {})})
    for line_point, stem_point in frame.ties:
        joins.append({"nodes": [f"N{line_point + 1}", f"N{stem_point + 1}"], "kind": "tie of a stem to its timber", "words": "a tie", "states": "stated",
                      "apart_m": _r(np.linalg.norm(X[stem_point] - X[line_point]), 4), "stiffness": {f: ("rigid" if f.startswith("u") else "free") for f in FREEDOMS}, "also_tried_as": None})

    loads = {"own weight": {"per_m_of_chord": [{"member": f"M{b + 1}", "n_per_m": _vec(q, 4)} for b, q in enumerate(q_rows)],
                            "at_nodes": [{"node": f"N{i + 1}", "n": _vec(f, 4), **({"nm": _vec(frame.moments[i], 4)} if i in frame.moments else {})} for i, f in frame.forces.items()]}}
    if frame.containers:  # wet soil hung on it this year: in its own weight, named, with its years
        hung = {c["id"]: c for c in S.containers_of(s, book)}
        loads["own weight"]["containers"] = [{"id": cid, "node": f"N{c['point'] + 1}", "weight_n": _r(c["weight_n"], 3), "arm_m": _r(c["arm_m"], 4), "on": c["line"], "at_m": _r(c["at_m"], 4),
                                              "years": hung[cid]["years"] if cid in hung else None, "why": "a container of wet soil hung off the centre line: its weight at the node and the turn of its arm"}
                                             for cid, c in frame.containers.items()]
    if push:
        for way, word in zip(S.PUSH_WAYS, S.PUSH_WORDS):
            w = np.asarray(way, float)
            loads[f"own weight, pushed {word}"] = {
                "per_m_of_chord": [{"member": f"M{b + 1}", "n_per_m": _vec(q + push * max(-q[2], 0.0) * w, 4)} for b, q in enumerate(q_rows)],
                "at_nodes": [{"node": f"N{i + 1}", "n": _vec(np.asarray(f) + push * max(-f[2], 0.0) * w, 4), **({"nm": _vec(frame.moments[i], 4)} if i in frame.moments else {})} for i, f in frame.forces.items()],
                "sideways": {"share_of_weight": push, "direction": _vec(w), "from": cite(S.PUSH_FIGURE)}}

    # the wind, where the book gives a pressure: each of eight directions, bare and as a sheet, on top of its own weight (as standing.wind asks it)
    wind_names = []
    pressure = float(book.value(S.WIND_FIGURE)) if S.WIND_FIGURE in book else None
    if pressure is not None:
        for w in S.wind_loads(frame, pressure):
            for kind in S.WIND_BOUNDS:
                name = f"own weight and wind {S.WIND_BOUND_WORDS[kind]} from the {w['from']}"
                wind_names.append(name)
                loads[name] = {"per_m_of_chord": [{"member": f"M{b + 1}", "n_per_m": _vec(q + w[kind][b] * stretch[b], 4)} for b, q in enumerate(q_rows)],
                               "at_nodes": [{"node": f"N{i + 1}", "n": _vec(f, 4), **({"nm": _vec(frame.moments[i], 4)} if i in frame.moments else {})} for i, f in frame.forces.items()],
                               "wind": {"pressure_pa": pressure, "from": w["from"], "blowing": _vec(w["toward"]), "area_m2": _r(w[f"{kind}_m2"], 4), "how": S.WIND_HOW[kind], "from_book": cite(S.WIND_FIGURE)}}

    # the worst person hung from it and the worst leaning on it, as standing.people finds them at best, put at the nearest node of this model on that timber
    people_cases = {}
    if s.lines:
        pw = S.people_worst(here, found_here, book)
        best = pw["bounds"].get("best") or pw["bounds"].get("stated")
        for pk in S.PEOPLE_KINDS:
            c = None if not best or best["falls"] else best.get(pk)
            if not c:
                continue
            mine = [i for i, ln in enumerate(frame.node_line) if ln == c["line"]]
            i = min(mine, key=lambda j: abs(frame.node_at[j] - c["at_m"]))
            name = f"own weight and one person {S.PEOPLE_KIND_WORDS[pk]} {c['line']} at {c['at_m']:.2f} m"
            at_nodes = {j: np.asarray(f, float) for j, f in frame.forces.items()}
            at_nodes[i] = at_nodes.get(i, np.zeros(3)) + np.asarray(c["force_n"], float)
            loads[name] = {"per_m_of_chord": [{"member": f"M{b + 1}", "n_per_m": _vec(q, 4)} for b, q in enumerate(q_rows)],
                           "at_nodes": [{"node": f"N{j + 1}", "n": _vec(f, 4), **({"nm": _vec(frame.moments[j], 4)} if j in frame.moments else {})} for j, f in at_nodes.items()],
                           "person": {"kind": pk, "line": c["line"], "at_m": c["at_m"], "node": f"N{i + 1}", "node_at_m": _r(frame.node_at[i], 3), "force_n": _vec(c["force_n"], 3),
                                      "why": f"the worst of every station tried by standing.people, every joint stiff and every foot held fully"}}
            people_cases[name] = (i, c["force_n"])

    # the sieve's own answer for this case
    kind = solved_by["stiff", "fixed"]
    ours = {"words": "the standing sieve's answer: a rough sieve, not an engineer's check", "case": S.CASE_WORDS["stiff", "fixed"], "stands": kind.stands}
    if kind.stands:
        move = np.linalg.norm(kind.shifts[:, :3], axis=1)
        k = int(np.argmax(move))
        ours.update(greatest_movement_m=_r(move[k], 9), at_node=f"N{k + 1}", on=frame.node_line[k], at_m=_r(frame.node_at[k], 3), first_frequency_hz=S.first_frequency(kind, built))
        names = ["own weight"] + [f"own weight, pushed {w}" for w in S.PUSH_WORDS]
        ours["feet"] = [{"node": f"N{i + 1}", "at": _vec(frame.points[i], 4), "units": "N and Nm, the push the support gives the structure: Fx, Fy, Fz, Mx, My, Mz about the node",
                         "by_load": {names[c]: _vec(r, 3) for c, r in enumerate(rows)}} for i, rows in S.foot_holds(frame, built, kind).items()]
        ours["forces"] = []
        for label in dict.fromkeys(frame.joint_labels):
            if not (any(label.startswith(f"the {w} joint ") for w in S.STATED) or label.startswith("the bond ")):
                continue
            by_case = {}
            for key, sv in solved_by.items():
                got = S.join_carries(frame, built, sv, label) if sv.stands else None
                if got:
                    by_case[S.CASE_WORDS[key]] = {names[c]: {"along_n": _r(g[0], 3), "across_n": _r(g[1], 3), "moment_nm": _r(g[2], 3)} for c, g in enumerate(got) if g}
            ours["forces"].append({"join": label, "along": "the first timber it names", "by_case": by_case})
        ours["feet_and_forces_leave_out"] = S.FLOOR_WORDS
        if wind_names:  # the same frame with the wind's loads after its own weight, solved in this case
            windy = S.Frame(**{f: getattr(frame, f) for f in frame.__dataclass_fields__})
            windy.push_share = None
            winds = S.wind_loads(windy, pressure)
            windy.wind = [w[kind] for w in winds for kind in S.WIND_BOUNDS]
            wb = S.assemble(windy, mat)
            ws = S.solve(windy, mat, True, S.held_feet(windy, "fixed"), wb)
            held_by = S._holds_by_load(windy, wb, ws) if ws.stands else {}
            ours["wind"] = {}
            for c, name in enumerate(wind_names, start=1):
                a = ws.by_load[c] if ws.stands else None
                entry = {"stands": bool(a is not None and a.stands)}
                if entry["stands"]:
                    mv = np.linalg.norm(a.shifts[:, :3], axis=1)
                    kk = int(np.argmax(mv))
                    entry.update(greatest_movement_m=_r(mv[kk], 9), at_node=f"N{kk + 1}", on=windy.node_line[kk], at_m=_r(windy.node_at[kk], 3),
                                 feet={f"N{i + 1}": _vec(rows[c], 3) for i, rows in held_by.items() if c in rows})
                ours["wind"][name] = entry
            ours["wind_leaves_out"] = S.WIND_WORDS
    if kind.stands and people_cases:  # each person case solved on this model, every joint stiff and every foot held fully
        ours["people"] = {}
        for name, (i, force) in people_cases.items():
            pf = S.Frame(**{f: getattr(frame, f) for f in frame.__dataclass_fields__})
            pf.forces = dict(frame.forces)
            pf.forces[i] = tuple(float(a) + float(b) for a, b in zip(pf.forces.get(i, (0.0, 0.0, 0.0)), force))
            ps = S.solve(pf, mat, True, S.held_feet(pf, "fixed"), S.assemble(pf, mat))
            entry = {"stands": bool(ps.stands)}
            if ps.stands:
                mv = np.linalg.norm(ps.shifts[:, :3], axis=1)
                kk = int(np.argmax(mv))
                entry.update(greatest_movement_m=_r(mv[kk], 9), at_node=f"N{kk + 1}", on=frame.node_line[kk], at_m=_r(frame.node_at[kk], 3))
            ours["people"][name] = entry
    ours["other_cases"] = [{"case": c["words"], "stands": c["stands"], **({} if c["stands"] else {"mechanism": c["how"], "moving_lines": c["falls_lines"]})} for c in cases if (c["joints"], c["feet"]) != ("stiff", "fixed")]

    assumed_count = sum(1 for j in joins if j["states"] == "assumed")
    rect = len(frame.beams) - len(frame.round_beams)
    assumed = [
        f"Each timber is a chain of straight pieces between stations at most {S.STEP_M:g} m apart, with a station at every joint, foot and fixing: {rect} pieces of timber{f' and {len(frame.round_beams)} of stem' if frame.round_beams else ''}.",
        "A curved timber is not treated as a curved beam: no curved-beam stiffness or stress, and no weakening of curved glulam.",
        f"Shear deformation is included: Timoshenko beams, with shear taken by {S.SHEAR_SHAPE:.3g} of a rectangle's area and {S.ROUND_SHEAR_SHAPE:g} of a circle's.",
        "Each piece's own weight is spread evenly along its chord, scaled up by its arc over its chord.",
        "The material is linear and elastic, the same E and G all along a piece: no creep, no moisture, no duration of load, no knots or grain.",
        "Every join is rigid: its two nodes move as one body across any distance between them, and the sieve also tries every join as a pin. No join's own stiffness, slip or strength is modelled.",
        "Every foot is held in all six freedoms, and the sieve also tries every foot as a pin. The ground does not give.",
    ]
    if assumed_count:
        assumed.append(f"{assumed_count} join{'s are' if assumed_count != 1 else ' is'} assumed where two timbers pass through, touch or run together and nothing states a joint there.")
    if frame.round_beams:
        assumed.append(("A stem counts at the thickness it must reach" if not grown else "A stem counts") + " and at the low end of its kind's stiffness from the plants' voice; its shear stiffness is the timber's share of E, a guess.")
        assumed.append("A stem is tied to its timber at every tie by a link that carries force and no moment; a bond is rigid like a timber join.")
    if grown:
        assumed.append(f"Each stem is at the thickness the simulator grew it to by this year, the low end where it gives a band ({S.GROWN_WORDS}); given at the foot only, the foot's figure is taken all along the stem, which flatters it.")
        if grown["missing"]:
            assumed.append(f"{', '.join(grown['missing'])} {'has' if len(grown['missing']) == 1 else 'have'} no grown figure and {'is' if len(grown['missing']) == 1 else 'are'} taken as bought, at the stock's thickness.")
    if frame.roots:
        assumed.append("A stem whose timber is gone stands on its root, taken as a pin; its ties went with the timber.")
    if s.living_members and bound == "timber":
        assumed.append("Living wood carries nothing: the stems are left out but for their weight on the timber, where the plants' voice gives it.")
    if not plants_said and s.living_members:
        assumed.append("The plants' voice could not be asked, so nothing of the green wood is in this model.")
    if S.cable_words(s):
        assumed.append(S.cable_words(s))
    assumed += [
        ("No wind or snow." if pressure is None else f"Wind as a steady pressure of {pressure:g} Pa from each of eight directions, bare and as a sheet (the load cases named so); no gusts or dynamics, no snow.")
        + (f" People: the worst one person hung from it and the worst one leaning on it, of every station standing.people tries (the load cases named so), each one person, still: no crowd, no swinging, and nothing climbed" if people_cases else " No people.")
        + (" The only other sideways load is a share of its own weight pushed each of four ways in turn: an allowance for a frame not built plumb." if push else ("" if pressure is not None else " No sideways load at all.")),
        "No buckling or other instability: the analysis is linear and first order.",
        "The natural frequency is from masses lumped at the nodes, half of each piece's mass at each end.",
    ]
    return {
        "schema": SCHEMA, "units": {"length": "m", "force": "N", "mass": "kg", "time": "s", "stress": "N/m2"},
        "axes": {"x": "east", "y": "north (the drawing's)", "z": "up", "member": "x along the member from its first node to its second; y its width axis (given); z its depth axis, x cross y"},
        "structure": s.name, "of": N.state(folder), "phase": pid, "year": year, "bound": bound,
        "bound_words": {"timber": "timber alone: living wood carrying nothing", "hoped": "everything hoped for: the trees at their most", "grown": "the trees as the simulator grew them"}[bound],
        "counts": {"nodes": len(nodes), "members": len(members), "joins_stated": sum(1 for j in joins if j["states"] == "stated"), "joins_assumed": assumed_count, "supports": len(supports)},
        "nodes": nodes, "members": members, "materials": materials, "supports": supports, "joins": joins, "loads": loads, "assumed": assumed, "ours": ours,
    }


def asked(folder) -> list:
    """Exactly what is asked of an engineer for this design, each by name with the sieve's own figure: what each tie puts into its block, what
    each foot must hold, each joint stated stiff (a promise for them to keep), each figure the sieve guessed, and each open note it leaves to them.
    Each item: {"of": what it names, "asks": the question in words, "figures": the sieve's figures for it, "from": the check that found it}."""
    said = S.answer(folder, part="is")["notes"]
    out = []
    wind = next((n for n in said if n["check"] == S.WIND and n.get("kind") == "wind"), None)
    pressure = None
    if wind is not None:
        f = wind.get("figures") or {}
        pressure = f"{f['pressure_pa']:g} Pa, {(f.get('pressure') or {}).get('status', 'not said')}, on it as a sheet in full leaf" if isinstance(f.get("pressure_pa"), (int, float)) else "its pressure not given"
        ties = f.get("ties") or {}
        for tid, v in sorted(ties.items(), key=lambda kv: -max((kv[1].get(b) or {}).get("sheared_kn", 0.0) for b in ("bare", "sheet"))):
            most = {k: max((v.get(b) or {}).get(k, 0.0) for b in ("bare", "sheet")) for k in ("pulled_kn", "pushed_kn", "sheared_kn")}
            out.append({"of": tid, "from": S.WIND, "figures": {k: round(x, 2) for k, x in most.items()},
                        "asks": f"{tid}, {v['line']} at {v['at_m']:.2f} m into the {v['to']} ({v.get('holds') or 'pin'}): the fixing, and whether the {v['to']} takes "
                                f"{S._sig(most['sheared_kn'])} kN in shear and {S._sig(max(most['pulled_kn'], most['pushed_kn']))} kN pulled or pushed (the most in a steady wind of {pressure})"})
        for foot, v in (f.get("feet") or {}).items():
            sheet = v.get("sheet") or {}
            turn = sheet.get("turning_knm") or 0.0
            out.append({"of": foot, "from": S.WIND, "figures": {k: round(sheet.get(k) or 0.0, 2) for k in ("pulled_up_kn", "pushed_down_kn", "side_kn", "turning_knm")},
                        "asks": f"{foot}: held down by {S._sig(sheet.get('pulled_up_kn', 0.0))} kN, pushed down {S._sig(sheet.get('pushed_down_kn', 0.0))} kN, "
                                f"{S._sig(sheet.get('side_kn', 0.0))} kN sideways" + (f" and turned {S._sig(turn)} kNm" if turn >= 0.005 else "") + f" at most (a steady wind of {pressure}): its footing"})
    s = structure.read(folder, sound=False)
    for m in S.stated_meetings(s):
        if isinstance(m, dict) and m.get("holds") == "stiff":
            out.append({"of": m.get("id"), "from": S.STATING, "figures": {},
                        "asks": f"{m.get('id')} ({m.get('what')}, {' and '.join(j['line'] for j in m.get('joins', []))}) is stated stiff: the bolts or fixings and their spacing that make it so ({S.PROMISE.split(':')[0].lower()})"})
    rests = {}
    for n in said:
        for r in n.get("rests_on") or []:
            if isinstance(r, dict) and r.get("status") == "guess" and r.get("id"):
                rests[r["id"]] = r
    for rid, r in sorted(rests.items()):
        out.append({"of": rid, "from": "book", "figures": {"value": r.get("value")}, "asks": f"{rid} = {r.get('value'):g} is a guess ({r.get('unit', '').split(',')[0]}): the figure for this site"})
    for n in said:
        if n.get("waits_on") == "engineer" and n["check"] != S.ENGINEER:
            out.append({"of": ", ".join(n.get("about") or []) or "the structure", "from": n["check"], "figures": {}, "asks": n["text"].split(". ")[0] + "."})
    return out


def page(folder) -> str:
    """One page of plain words: what is asked of the engineer, each by name."""
    items = asked(folder)
    s = structure.read(folder, sound=False)
    head = [f"{s.name}: what is asked of the engineer", "",
            "Every figure below is the standing sieve's (bower/standing.py), which no engineer has checked. The model it solves is"
            f" python -m bower.engineer {Path(folder).name} --out=model.json.", ""]
    groups = [("Into what is not ours (ties)", lambda i: i["from"] == S.WIND and i["of"] in {t.get("id") for t in s.ties if isinstance(t, dict)}),
              ("Feet", lambda i: i["from"] == S.WIND and i["of"] not in {t.get("id") for t in s.ties if isinstance(t, dict)}),
              ("Joints stated stiff", lambda i: i["from"] == S.STATING),
              ("Figures the sieve guessed", lambda i: i["from"] == "book"),
              ("Left open for you", lambda i: i["from"] not in (S.WIND, S.STATING, "book"))]
    lines = list(head)
    for title, belongs in groups:
        mine = [i for i in items if belongs(i)]
        if mine:
            lines += [title + ":"] + [f"  - {i['asks']}" for i in mine] + [""]
    return chr(10).join(lines)


def main(argv) -> int:
    import json
    import time

    args = [a for a in argv if not a.startswith("--")]
    opts = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    if "--page" in argv and len(args) == 1:
        print(page(args[0]))
        return 0
    if len(args) != 1 or set(opts) - {"phase", "bound", "out"}:
        print("python -m bower.engineer <folder> [--phase=<id>] [--bound=timber|hoped] [--out=<file.json>] | <folder> --page", file=sys.stderr)
        return 2
    began = time.perf_counter()
    try:
        out = model(args[0], opts.get("phase"), opts.get("bound", "timber"))
    except (BookError, structure.StructureError, ValueError) as e:  # no book of figures, a folder that is not a structure, a year or bound that is not there
        print(f"No model was written: {str(e).rstrip('.')}.", file=sys.stderr)
        return 1
    text = json.dumps(out, indent=1) + "\n"
    if "out" in opts:
        Path(opts["out"]).write_text(text, encoding="utf-8")
        c = out["counts"]
        print(f"{out['structure']}, {out['phase'] or 'as drawn'}, {out['bound']}: {c['nodes']} nodes, {c['members']} members, {c['joins_stated']} joins stated, {c['joins_assumed']} assumed, {c['supports']} supports; {time.perf_counter() - began:.1f} s -> {opts['out']}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
