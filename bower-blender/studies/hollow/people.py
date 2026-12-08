"""The people in the hollow, made in Blender from cast.py's records: Microsoft Rocketbox avatars (MIT) posed from the
library's own motion-captured takes, adjusted by hand where a place asks for it, set on their seats, floors and paths,
baked to still meshes; and five walkers that loop a walk take, for the web.

    build(site, col, record)          every person in the cast, baked; returns their records
    export_people(path, objects)      garden-people.glb: the still figures, textures inside, Draco-compressed
    export_walkers(path, site, recs)  garden-walkers.glb: five skinned walkers looping a walk take in place
    contact_sheet(folder, objects)    each figure from the front and the side, close

A pose is a take and a frame (stills take one frame), a few bones taken from a second take (the reader's arms from the
newspaper take), and a short list of turns about the figure's own axes (`TURNS`). Called by hollow.py; needs bpy.
"""

import math
from pathlib import Path

import numpy as np

import bpy
from mathutils import Matrix, Quaternion, Vector

import cast as C
import land
import timber

ROCKETBOX = None  # set by hollow.py
TEX_PX = 512
TRIS = {"adult": 6300, "child": 5400}  # per figure after decimation (the library ships one detailed mesh, 7-8.5k)
PROTECT = ("Head", "Neck", "Hand", "Finger", "Eye", "Jaw", "Lip", "Mouth", "Brow", "Tongue", "Cheek", "Nose", "Eyelid")

# pose: (take, frame, [(second take, frame, bones)], [(bone, kind, degrees)]). Kinds turn a bone about the figure's own
# axes through the bone's head: "back"/"forward" about its side axis (a bone pointing up leans back or forward),
# "left"/"right" about the vertical, "tilt_l"/"tilt_r" about the facing direction; "out_l"/"out_r" raise an arm sideways.
ARM_BONES = ("Clavicle", "UpperArm", "Forearm", "Hand", "Finger0", "Finger01", "Finger02", "Finger1", "Finger11", "Finger12",
             "Finger2", "Finger21", "Finger22", "Finger3", "Finger31", "Finger32", "Finger4", "Finger41", "Finger42")
POSES = {
    "stand_look_down": ("f_idle_neutral_01", 120, [], [("Neck", "forward", 14), ("Head", "forward", 22)]),
    "stand_watch": ("f_idle_look_around_01", 40, [], [("Head", "forward", 12)]),
    "stand_look_around": ("f_idle_look_around_01", 150, [], []),
    "stand_child": ("f_idle_neutral_01", 60, [], []),
    "crouch": ("f_crouch_idle", 30, [], [("Neck", "forward", 10), ("Head", "forward", 18)]),
    "walk_left": (None, 27, [], []),  # the walker's own take
    "walk_right": (None, 9, [], []),
    "sit_read": ("m_sit_chair_idle_neutral_01", 40, [],
                 [("Spine2", "forward", 6), ("Neck", "forward", 16), ("Head", "forward", 22),
                  ("L Forearm", "forward_arm", 48), ("R Forearm", "forward_arm", 48)]),
    # the right arm from a standing take hangs by her side; once seated it is swung out until the hand rests on the bench
    "sit_lean_back": ("f_sit_chair_idle_relaxed_01", 60, [("f_idle_neutral_01", 60, tuple("R " + b for b in ARM_BONES))],
                      [("Spine", "back", 8), ("R UpperArm", "out_r", 10), ("Head", "back", 4)]),
    # on a ledge, legs hanging over the edge: the chair take's sit, the knees opened a little, looking down and out
    "sit_edge": ("f_sit_chair_idle_relaxed_01", 200, [], [("L Calf", "back", 14), ("R Calf", "back", 4), ("Neck", "forward", 8), ("Head", "forward", 10)]),
    "sit_talk": ("m_sit_chair_gestic_thoughtful", 60, [], []),
    "sit_listen": ("f_sit_chair_idle_neutral_01", 80, [], []),
    "sit_lounge": ("m_sit_chair_idle_relaxed_01", 60, [], [("Spine", "back", 12), ("L Calf", "back", 38), ("R Calf", "back", 30), ("Head", "back", 10)]),
    "sit_relaxed": ("f_sit_chair_idle_relaxed_01", 200, [], []),
    "sit_relaxed_f": ("f_sit_chair_idle_neutral_01", 200, [], [("Head", "right", 18)]),
    "sit_neutral": ("m_sit_chair_idle_neutral_01", 160, [], [("Head", "left", 15)]),
    "sit_lean_forward": ("m_sit_chair_idle_neutral_01", 100, [], [("Spine", "forward", 12), ("Spine1", "forward", 8), ("Head", "back", 12)]),
    "lie_prone": ("f_idle_neutral_01", 1, [], [("Spine", "back", 12), ("Spine1", "back", 12), ("Spine2", "back", 10), ("Neck", "back", 14), ("Head", "back", 14),
                                               ("L UpperArm", "forward_arm", 100), ("R UpperArm", "forward_arm", 100),
                                               ("L Forearm", "forward_arm", 80), ("R Forearm", "forward_arm", 80),
                                               ("L Calf", "forward", 65), ("R Calf", "forward", 20)]),
}
WALK_TAKES = {"m": ("m_walk_neutral_01", "m_walk_stroll_01"), "f": ("f_walk_neutral_01", "f_walk_stroll_01")}

_takes = {}


def _suffix(name):
    return name.split(" ", 1)[1] if " " in name else name


def take(name):
    """A take's armature, imported once and kept out of the render."""
    if name in _takes:
        return _takes[name]
    before = set(bpy.data.objects)
    bpy.ops.wm.fbx_import(filepath=str(ROCKETBOX / "animations" / f"{name}.fbx"))
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        o.hide_render = True
        if o is not arm and o.type != "ARMATURE":
            if o.parent is None or o.parent is arm:
                o.hide_viewport = True
    act = arm.animation_data.action if arm.animation_data else None
    rng = tuple(int(v) for v in act.frame_range) if act else (1, 1)
    _takes[name] = (arm, rng)
    return _takes[name]


def _rots(arm):
    """Each bone's pose orientation in armature space, by bone suffix. The library's skeletons are all 3ds Max Bipeds
    with the same bone frames, so an orientation means the same limb pose on any of them; their rests do not (a take
    without a mesh comes in with its first frame as its rest), so rests are never compared."""
    return {_suffix(pb.name): pb.matrix.to_quaternion() for pb in arm.pose.bones}


def transfer(rig, take_name, frame, only=None, root_shift=None, ref=None, reset=True):
    """Pose `rig` as the take is at `frame`: each bone's orientation copied relative to its parent (so that a subset,
    `only`, can be laid onto another pose), the take's own lean included; the root keeps its rest place unless
    `root_shift` (armature space) is given. `ref` is the rotation the rig is taken to have (its own by default)."""
    tk, (f0, f1) = take(take_name)
    sc = bpy.context.scene
    sc.frame_set(int(np.clip(frame, f0, f1)))
    Qt = _rots(tk)
    tilt = (rig.matrix_world.to_quaternion() if ref is None else ref).inverted() @ tk.matrix_world.to_quaternion()
    old = _rots(rig)
    new = {}
    pose = {}
    for pb in _ordered(rig):
        key = _suffix(pb.name)
        rest = pb.bone.matrix_local
        par = pb.parent
        base = (pose[par.name] @ par.bone.matrix_local.inverted() @ rest) if par else rest.copy()
        pkey = _suffix(par.name) if par else None
        use = key in Qt and (only is None or any(key.endswith(b) for b in only))
        if use:
            if par is None:
                Q = tilt @ Qt[key]
            elif pkey in Qt:
                Q = new[pkey] @ Qt[pkey].inverted() @ Qt[key]
            else:
                Q = tilt @ Qt[key]
        else:
            Q = new[pkey] @ old[pkey].inverted() @ old[key] if par else old[key]
        new[key] = Q
        loc = base.translation.copy()
        if par is None and root_shift is not None:
            loc = loc + Vector(root_shift)
        M = Matrix.LocRotScale(loc, Q, Vector((1, 1, 1)))
        pb.matrix_basis = base.inverted() @ M
        pose[pb.name] = base @ pb.matrix_basis
    if reset:  # (not while a walk is being keyed: going back to frame 1 replays the rig's own first key over this pose)
        sc.frame_set(1)


def _ordered(rig):
    out, todo = [], [pb for pb in rig.pose.bones if pb.parent is None]
    while todo:
        pb = todo.pop(0)
        out.append(pb)
        todo.extend(pb.children)
    return out


def _axes(rig):
    """The figure's own forward, up and side (its right) in world space, from its hips: a take's root can face any way
    in armature space, so the rig's local axes say nothing about where the body faces."""
    R = rig.matrix_world.to_3x3().normalized()
    L = next(b for b in rig.pose.bones if b.name.endswith("L Thigh"))
    Rt = next(b for b in rig.pose.bones if b.name.endswith("R Thigh"))
    a = Vector(L.head) - Vector(Rt.head)
    a.z = 0.0
    if a.length < 1e-6:
        a = Vector((-1, 0, 0))
    u = (R @ Vector((0, 0, 1))).normalized()
    f = (R @ a.cross(Vector((0, 0, 1)))).normalized()
    return f, u, f.cross(u).normalized()


def turn(rig, bone, kind, deg):
    bpy.context.view_layer.update()
    pb = next((b for b in rig.pose.bones if _suffix(b.name) == bone or b.name.endswith(" " + bone)), None)
    if pb is None:
        return
    f, u, r = _axes(rig)
    side = -1.0 if (" L " in f" {pb.name} " or pb.name.split(" ")[1:2] == ["L"]) else 1.0
    axis, sgn = {"back": (r, 1), "forward": (r, -1), "left": (u, 1), "right": (u, -1), "tilt_l": (f, -1), "tilt_r": (f, 1),
                 "out_r": (f, -1), "out_l": (f, 1), "forward_arm": (r, 1)}[kind]
    mw = rig.matrix_world
    mm = mw @ pb.matrix
    h = mm.translation.copy()
    pb.matrix = mw.inverted() @ (Matrix.Translation(h) @ Matrix.Rotation(math.radians(sgn * deg), 4, axis) @ Matrix.Translation(-h) @ mm)
    bpy.context.view_layer.update()


def _hips_forward(rig):
    bpy.context.view_layer.update()
    mw = rig.matrix_world
    L = next(b for b in rig.pose.bones if b.name.endswith("L Thigh"))
    R = next(b for b in rig.pose.bones if b.name.endswith("R Thigh"))
    a = (mw @ L.head) - (mw @ R.head)
    fwd = a.cross(Vector((0, 0, 1)))
    return math.degrees(math.atan2(fwd.y, fwd.x))


def _avatar(col, avatar, name):
    """An avatar's armature and its mesh, materials rebuilt: colour textures at TEX_PX, hair and lashes clipped."""
    folder = ROCKETBOX / avatar
    before = set(bpy.data.objects)
    images = set(bpy.data.images)
    bpy.ops.wm.fbx_import(filepath=str(folder / f"{avatar}.fbx"))
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    body = [o for o in new if o.type == "MESH"]
    for o in new:
        if o.animation_data is not None:
            o.animation_data_clear()
        for c0 in list(o.users_collection):
            c0.objects.unlink(o)
        if o.type in ("ARMATURE", "MESH"):
            col.objects.link(o)
        else:
            bpy.data.objects.remove(o)
    for image in set(bpy.data.images) - images:
        bpy.data.images.remove(image)
    textures = {p.stem.split("_")[1]: p for p in (folder / "textures").iterdir()}
    for o in body:
        for slot in o.material_slots:
            mt = slot.material
            key = next((k for k in ("head", "opacity", "body") if k in mt.name.lower()), "body")
            mt.name = f"{name}_{key}"
            mt.use_nodes = True
            nt = mt.node_tree
            nt.nodes.clear()
            out, p, t = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled"), nt.nodes.new("ShaderNodeTexImage")
            p.inputs["Roughness"].default_value = 0.8
            img = bpy.data.images.load(str(textures[key]), check_existing=True)
            if max(img.size) > TEX_PX:
                img.scale(TEX_PX, TEX_PX)
            img.name = f"{name}_{key}"
            t.image = img
            nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
            if key == "opacity":  # alpha clip at a half: the glTF exporter writes MASK with a 0.5 cutoff
                gt = nt.nodes.new("ShaderNodeMath")
                gt.operation = "GREATER_THAN"
                gt.inputs[1].default_value = 0.5
                nt.links.new(t.outputs["Alpha"], gt.inputs[0])
                nt.links.new(gt.outputs[0], p.inputs["Alpha"])
                try:
                    mt.surface_render_method = "DITHERED"
                except AttributeError:
                    pass
            nt.links.new(p.outputs["BSDF"], out.inputs["Surface"])
    arm.name = f"{name}_rig"
    for o in body:
        o.name = f"{name}_body"
    return arm, body


def _decimate(body, child):
    """A collapse decimation to TRIS, the face and hands held back by a vertex group."""
    for o in body:
        me = o.data
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        target = TRIS["child" if child else "adult"]
        if tris <= target:
            continue
        g = o.vertex_groups.new(name="protect")
        idx = {vg.index: vg.name for vg in o.vertex_groups}
        for v in me.vertices:
            w = max((e.weight for e in v.groups if any(k in idx.get(e.group, "") for k in PROTECT)), default=0.0)
            if w > 0.05:
                g.add([v.index], min(1.0, w * 1.5), "REPLACE")
        mod = o.modifiers.new("decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = target / tris
        mod.vertex_group = "protect"
        mod.invert_vertex_group = True  # weighted (face, hands) vertices are kept
        mod.vertex_group_factor = 4.0
        mod.use_collapse_triangulate = True
        o.modifiers.move(o.modifiers.find(mod.name), 0)  # before the armature: decimated at rest, then posed


def _lowest(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objs:
        oe = o.evaluated_get(dg)
        mw = oe.matrix_world
        co = np.array([v.co[:] for v in oe.data.vertices])
        M = np.array(mw)
        pts.append(co @ M[:3, :3].T + M[:3, 3])
    return np.vstack(pts)


def _place_root(rig, at, facing_deg, measured_deg):
    """Stand the rig at `at` (x, y, z) turned so that its hips face `facing_deg`."""
    rig.rotation_euler[2] += math.radians(facing_deg - measured_deg)
    rig.location = Vector(at)
    bpy.context.view_layer.update()


def make(col, rec, site):
    """One person, posed and placed; returns (rig, body, info)."""
    name = rec["name"]
    arm, body = _avatar(col, rec["avatar"], name)
    _decimate(body, rec["child"])
    pose = rec["pose"]
    sex = "f" if rec["avatar"].startswith("Female") else "m"
    tk, frame, extra, turns = POSES[pose]
    if tk is None:  # a stroller strolls; a walker walks
        tk = WALK_TAKES[sex][1 if rec["role"].startswith("west") else 0]
    rig = arm
    rig.rotation_euler = (0.0, 0.0, 0.0)
    rig.location = (0.0, 0.0, 0.0)
    if pose.startswith("walk_"):  # mid-stride with both feet on the ground: the frame where they stand most nearly level
        frame = _double_support(rig, tk, lead="L" if pose == "walk_left" else "R")
    transfer(rig, tk, frame)
    for t2, fr2, bones in extra:
        transfer(rig, t2, fr2, only=bones)
    info = {"take": tk, "frame": frame}
    if pose == "lie_prone":
        h = C._vec(rec["facing_deg"])
        # local +Z (up the spine) along the heading, local -Y (the chest) down to the floor
        zl = Vector((h[0], h[1], 0.0))
        yl = Vector((0, 0, 1))
        xl = yl.cross(zl)
        R = Matrix((xl, yl, zl)).transposed()
        rig.rotation_euler = R.to_euler()
        rig.location = Vector((0, 0, 0))
        bpy.context.view_layer.update()
    else:
        measured = _hips_forward(rig)
        _place_root(rig, (0.0, 0.0, 0.0), 0.0, measured)
        rig.rotation_euler[2] += math.radians(rec["facing_deg"])
        bpy.context.view_layer.update()
    for bone, kind, deg in turns:
        b = bone if " " in bone else bone
        turn(rig, b, kind, deg)
    if rec.get("look_deg"):
        turn(rig, "Neck", "left", 0.35 * rec["look_deg"])
        turn(rig, "Head", "left", 0.65 * rec["look_deg"])
    if rec.get("turn_to"):  # a talker turns their shoulders and head toward the other
        tgt = np.asarray(rec["turn_to"]) - np.asarray(rec["xy"])
        ang = (math.degrees(math.atan2(tgt[1], tgt[0])) - rec["facing_deg"] + 180) % 360 - 180
        ang = float(np.clip(ang, -70, 70))
        turn(rig, "Spine1", "left", 0.25 * ang)
        turn(rig, "Spine2", "left", 0.2 * ang)
        turn(rig, "Head", "left", 0.35 * ang)
    x, y = rec["xy"]
    if "seat" in rec:
        info.update(_seat(rig, body, rec, site))
        if rec["pose"] == "sit_lean_back":
            info["hand_above_seat_m"] = _hand_on_seat(rig, info["seat_point_m"][2])
    elif rec.get("ledge"):  # sitting on an edge, legs over it: hips on the ledge, the feet held clear of what is below
        f = C._vec(rec["facing_deg"])
        info.update(_seat_at(rig, body, (x, y, rec["z"]), f, None, feet_above=rec.get("feet_above_m")))
    else:
        P = _lowest(body)
        low = float(P[:, 2].min())
        rig.location = Vector((rig.location.x + x, rig.location.y + y, rig.location.z + rec["z"] + 0.003 - low))
        bpy.context.view_layer.update()
        info["feet_above_surface_m"] = 0.003
        info["levelled_m"] = round(_level_on_ground(site, rig, body), 3)
    info.update(_contacts(rig, body))
    return rig, body, info


def _bone(rig, key):
    return next((b for b in rig.pose.bones if _suffix(b.name) == key or b.name.endswith(" " + key)), None)


def _contacts(rig, body):
    """Where the body meets what holds it up: each foot's lowest point (and where it is in plan) and the underside of
    the seat of the body under the hips. For the audit."""
    bpy.context.view_layer.update()
    P = _lowest(body)
    mw = rig.matrix_world
    out = {"feet": []}
    for side in ("L", "R"):
        ft, toe = _bone(rig, f"{side} Foot"), _bone(rig, f"{side} Toe0")
        if ft is None:
            continue
        a = np.array(mw @ ft.head)
        b = np.array(mw @ toe.head) if toe is not None else a
        mid = (a + b) / 2
        d = np.hypot(P[:, 0] - mid[0], P[:, 1] - mid[1])
        sel = P[(d < 0.16) & (P[:, 2] < a[2] + 0.04)]
        if not len(sel):
            continue
        z0 = float(sel[:, 2].min())
        low = sel[sel[:, 2] < z0 + 0.015]
        out["feet"].append({"side": side, "xy": [round(float(v), 3) for v in low[:, :2].mean(0)], "z": round(z0, 4),
                            "heel_toe": [[round(float(a[0]), 3), round(float(a[1]), 3)], [round(float(b[0]), 3), round(float(b[1]), 3)]]})
    pw = mw @ _pelvis(rig).head
    d2 = (P[:, 0] - pw.x) ** 2 + (P[:, 1] - pw.y) ** 2
    under = P[(d2 < 0.17 ** 2) & (P[:, 2] < pw.z + 0.05) & (P[:, 2] > pw.z - 0.3)]
    if len(under):
        k = int(np.argmin(under[:, 2]))
        out["sit_bottom"] = [round(float(under[k, 0]), 3), round(float(under[k, 1]), 3), round(float(under[k, 2]), 4)]
    out["pelvis"] = [round(float(pw.x), 3), round(float(pw.y), 3), round(float(pw.z), 3)]
    out["height_m"] = round(float(P[:, 2].max() - P[:, 2].min()), 3)
    return out


def _double_support(rig, take_name, lead="L"):
    """The frame of a walk take where both feet are on the ground (their lowest points most nearly level), with the
    given foot in front."""
    tk, (f0, f1) = take(take_name)
    best = None
    for f in range(f0, f1 + 1):
        transfer(rig, take_name, f)
        bpy.context.view_layer.update()
        mw = rig.matrix_world
        h, fwdp = {}, {}
        fwd = Vector((math.cos(math.radians(_hips_forward(rig))), math.sin(math.radians(_hips_forward(rig))), 0.0))
        for side in ("L", "R"):
            ft, toe = _bone(rig, f"{side} Foot"), _bone(rig, f"{side} Toe0")
            pts = [mw @ ft.head] + ([mw @ toe.head, mw @ toe.tail] if toe is not None else [])
            h[side] = min(p.z for p in pts)
            fwdp[side] = (mw @ ft.head).dot(fwd)
        front = "L" if fwdp["L"] > fwdp["R"] else "R"
        stride = abs(fwdp["L"] - fwdp["R"])
        score = (front != lead, round(abs(h["L"] - h["R"]) / max(float(rig.matrix_world.to_scale()[0]), 1e-6), 3), -stride)
        if best is None or score < best[0]:
            best = (score, f)
    return best[1]


def _pelvis(rig):
    return next(b for b in rig.pose.bones if b.name.endswith("Pelvis"))


def _seat(rig, body, rec, site):
    """Set a sitter's hips over the seat point, lowered until the underside of the seat of their body just touches the
    strakes; if their feet then sink below the floor, swing the lower legs forward until they rest on it."""
    el = site.timber[rec["seat"]]
    i = rec["sample"]
    q, fwd = timber.seat_point(el, i, 0.5)
    floor = float(np.asarray(el["spec"]["base_z"])[i])
    if rec.get("faces") == "garden":  # a backless seat sat on facing the other way from the one seat_point gives
        fwd = -np.asarray(fwd)
    if el["spec"].get("on") == "edge":  # an edge seat's floor is the edging's top; the feet rest on the ground beside it
        floor -= land.EDGING_UP
    return _seat_at(rig, body, q, fwd, floor)


SITE = []  # the site, for rays from inside the posing (set by build)


def _foot_gaps(site, rig, body):
    """Each foot's height above what is straight under it (by a ray onto the built scene), and what that is."""
    out = {}
    for ft in _contacts(rig, body)["feet"]:
        nm, z, _ = ray_down(site, ft["xy"][0], ft["xy"][1], ft["z"] + 0.3)
        out[ft["side"]] = (None if z is None else ft["z"] - z, nm)
    return out


def _level_on_ground(site, rig, body):
    """A standing figure moved up or down so that its two feet sit as evenly as they can on what is under them."""
    g = _foot_gaps(site, rig, body)
    gaps = [v[0] for v in g.values() if v[0] is not None and v[1] != "water"]
    if not gaps:
        return 0.0
    dz = -(max(gaps) + min(gaps)) / 2
    rig.location.z += dz
    bpy.context.view_layer.update()
    return dz


def _seat_at(rig, body, q, fwd, floor, feet_above=None):
    """The hips over q (x, y, top of what is sat on), lowered until the body's seat touches it; with a floor, the lower
    legs swung forward (feet sinking) or the thighs let down (feet hanging) until the feet are on it; with feet_above
    and no floor, the knees opened until the feet are clear of that height."""
    bpy.context.view_layer.update()
    pw = rig.matrix_world @ _pelvis(rig).head
    # the hips a little behind the seat's middle: the thighs lie forward over its front
    target = Vector((q[0] - fwd[0] * 0.04, q[1] - fwd[1] * 0.04))
    rig.location = rig.location + Vector((target.x - pw.x, target.y - pw.y, 0.0))
    bpy.context.view_layer.update()
    pw = rig.matrix_world @ _pelvis(rig).head
    move, feet = 0.0, 0.0
    for attempt in range(6):
        P = _lowest(body)
        d2 = (P[:, 0] - pw.x) ** 2 + (P[:, 1] - pw.y) ** 2
        under = P[(d2 < 0.17 ** 2) & (P[:, 2] < pw.z + 0.05) & (P[:, 2] > pw.z - 0.3), 2]
        bottom = float(under.min()) if len(under) else pw.z - 0.1
        dz = q[2] + 0.004 - bottom
        rig.location.z += dz
        move += dz
        pw.z += dz
        bpy.context.view_layer.update()
        if floor is None:
            break
        P = _lowest(body)
        d2 = (P[:, 0] - pw.x) ** 2 + (P[:, 1] - pw.y) ** 2
        feet = float(P[d2 > 0.32 ** 2, 2].min()) - floor
        if feet > -0.01 or attempt == 5:
            break
        for calf in ("L Calf", "R Calf"):
            turn(rig, calf, "back", 7.0)  # the knee opens: the foot swings forward and up
    def retouch():
        nonlocal move
        bpy.context.view_layer.update()
        P = _lowest(body)
        d2 = (P[:, 0] - pw.x) ** 2 + (P[:, 1] - pw.y) ** 2
        under = P[(d2 < 0.17 ** 2) & (P[:, 2] < pw.z + 0.05) & (P[:, 2] > pw.z - 0.3), 2]
        if len(under):
            dz = q[2] + 0.004 - float(under.min())
            rig.location.z += dz
            move += dz
            pw.z += dz
            bpy.context.view_layer.update()

    def feet_low():
        P = _lowest(body)
        d2 = (P[:, 0] - pw.x) ** 2 + (P[:, 1] - pw.y) ** 2
        return float(P[d2 > 0.32 ** 2, 2].min())
    if floor is not None:  # each foot onto what is really under it: a hanging foot's thigh let down, a sinking foot's knee opened
        for side in ("L", "R"):
            for _ in range(14):
                g = _foot_gaps(SITE[0], rig, body).get(side) if SITE else None
                gap = (g[0] if g and g[0] is not None else None)
                if gap is None:
                    break
                if gap > 0.012:
                    turn(rig, f"{side} Thigh", "forward", 2.0)
                    retouch()
                elif gap < -0.012:
                    turn(rig, f"{side} Calf", "back", 3.0)
                else:
                    break
        feet = feet_low() - floor
    if floor is None and feet_above is not None:
        for _ in range(16):
            if feet_low() >= feet_above:
                break
            for calf in ("L Calf", "R Calf"):
                turn(rig, calf, "back", 6.0)
        retouch()
    out = {"seat_point_m": [round(float(v), 3) for v in q], "moved_to_touch_m": round(move, 3)}
    if floor is not None:
        out["feet_above_floor_m"] = round(feet, 3)
    if feet_above is not None:
        out["feet_lowest_m"] = round(feet_low(), 3)
    return out


def _hand_on_seat(rig, top):
    """Swing the right arm out from the side, a few degrees at a time, until the palm rests on the seat's top (the
    hand's lowest point within 2 cm above it). Returns the hand's height above the seat."""
    hand_bones = [b for b in rig.pose.bones if " R " in f" {b.name} " and any(k in b.name for k in ("Hand", "Finger"))]

    def low():
        bpy.context.view_layer.update()
        mw = rig.matrix_world
        return min(min((mw @ b.head).z, (mw @ b.tail).z) for b in hand_bones) - top
    h = low()
    for _ in range(30):
        if 0.0 <= h <= 0.02:
            break
        turn(rig, "R UpperArm", "out_r", 2.0 if h < 0 else -2.0)
        h2 = low()
        if (h < 0) != (h2 < 0) and abs(h2) > abs(h):
            turn(rig, "R UpperArm", "out_r", -2.0 if h < 0 else 2.0)
            break
        h = h2
    return round(float(low()), 3)


def bake(rig, body, name, at):
    """The posed figure as one still mesh, its origin at `at` (plan x, y and the surface it stands on)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    meshes = []
    for o in body:
        oe = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(oe, preserve_all_data_layers=False, depsgraph=dg)
        me.transform(Matrix.Translation(-Vector(at)) @ o.matrix_world)
        meshes.append(me)
    me = meshes[0]
    obj = bpy.data.objects.new(name, me)
    for col in rig.users_collection:
        col.objects.link(obj)
    obj.location = Vector(at)
    obj["hollow_kind"] = "person"
    for o in body:
        bpy.data.objects.remove(o)
    return obj


def build(site, col, record, keep_rigs=()):
    """Every person in the cast: posed, placed, baked. Returns (records, baked objects by name, rigs kept)."""
    people = C.cast(site)
    SITE[:] = [site]
    snap(site, people)
    rows = {r["name"]: r for r in C.manners(site, people)}
    _look_away(site, people)
    objs, rigs, out = {}, {}, []
    for rec in people:
        try:
            rig, body, info = make(col, rec, site)
        except Exception as e:  # noqa: BLE001  one figure failing should not stop the rest
            import traceback
            traceback.print_exc()
            print(f"PERSON FAILED {rec['name']}: {e!r}")
            continue
        at = (rec["xy"][0], rec["xy"][1], float(info.get("seat_point_m", [0, 0, rec["z"] if rec["z"] is not None else 0])[2]) if "seat" in rec else rec["z"])
        if rec["role"] in keep_rigs:
            rigs[rec["name"]] = (rig, body, rec)
        obj = bake(rig, [o for o in body], rec["name"], at) if rec["role"] not in keep_rigs else None
        if obj is not None:
            bpy.data.objects.remove(rig)
            objs[rec["name"]] = obj
        r = {"name": rec["name"], "avatar": rec["avatar"], "child": rec["child"], "pose": rec["pose"], "does": rec["does"], "where": rec["where"],
             "position_m": [round(float(v), 3) for v in at], "facing_deg": rec["facing_deg"],
             "camera": {"clear_of_walk_m": rows[rec["name"]]["clear_m"], "min_angle_to_camera_deg": rows[rec["name"]]["min_angle_deg"]}}
        for k in ("seat", "sample", "path", "route", "look_deg", "with", "watches", "faces", "ledge", "feet_above_m", "looks_at", "role", "stone"):
            if k in rec:
                r[k] = rec[k]
        r.update({k: v for k, v in info.items() if k in ("moved_to_touch_m", "feet_above_floor_m", "seat_point_m", "take", "frame", "hand_above_seat_m",
                                                         "feet", "sit_bottom", "pelvis", "height_m", "feet_lowest_m")})
        record.append(r)
        out.append(r)
    if objs:
        mats = atlas(list(objs.values()))
        print(f"people: {len(objs)} figures on {len(mats)} atlas materials")
    return out, objs, rigs


ATLAS_PX = 2048
TILE_PX = {"body": 512, "head": 256, "opacity": 256}  # a tile per figure's texture in the shared atlases (heads and hair are small at garden distance)


def _image_px(img, size):
    """An image's pixels as (size, size, 4) float32, reduced by block averages (or sampled when not a whole factor)."""
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    if w == size and h == size:
        return a
    if w % size == 0 and h % size == 0:
        return a.reshape(size, h // size, size, w // size, 4).mean((1, 3))
    ys, xs = (np.arange(size) * h // size), (np.arange(size) * w // size)
    return a[ys][:, xs]


def atlas(objs):
    """Pack every figure's textures into a few shared atlases (colour, and a second set for the alpha-clipped hair and
    lashes), each figure's UVs moved onto its tiles, so that all the still figures draw with a handful of materials.
    Pixels are copied, not rendered. Returns the materials made."""
    tiles = []  # (object, slot index, key, image)
    for o in objs:
        for si, slot in enumerate(o.material_slots):
            mt = slot.material
            if mt is None or not mt.use_nodes:
                continue
            tex = next((n for n in mt.node_tree.nodes if n.type == "TEX_IMAGE" and n.image is not None), None)
            if tex is None:
                continue
            base = mt.name.split(".")[0]
            key = next((k for k in ("opacity", "head", "body") if base.endswith("_" + k)), "body")
            tiles.append((o, si, key, tex.image))
    groups = {"opaque": [t for t in tiles if t[2] != "opacity"], "mask": [t for t in tiles if t[2] == "opacity"]}
    cell = max(TILE_PX.values())
    per_row = ATLAS_PX // cell
    made = []
    for gname, items in groups.items():
        if not items:
            continue
        items = sorted(items, key=lambda t: -TILE_PX[t[2]])
        places, cells, sub = [], 0, []  # (atlas index, x px, y px, tile px)
        for t in items:
            tp = TILE_PX[t[2]]
            if tp == cell:
                places.append(divmod(cells, per_row * per_row) + (tp,))
                cells += 1
            else:
                if not sub:
                    k = cells
                    cells += 1
                    n = cell // tp
                    sub = [(k, i, j) for j in range(n) for i in range(n)]
                k, i, j = sub.pop(0)
                places.append(divmod(k, per_row * per_row) + (tp, i * tp, j * tp))
        n_atlas = (cells + per_row * per_row - 1) // (per_row * per_row)
        sheets = []
        for a in range(n_atlas):
            used = min(per_row * per_row, cells - a * per_row * per_row)
            rows = (used + per_row - 1) // per_row
            sheets.append(np.zeros((rows * cell, ATLAS_PX, 4), np.float32))
        uv_moves = []
        for t, pl in zip(items, places):
            o, si, key, img = t
            a, k = pl[0], pl[1]
            tp = pl[2]
            ox, oy = (k % per_row) * cell, (k // per_row) * cell
            if len(pl) > 3:
                ox, oy = ox + pl[3], oy + pl[4]
            sheets[a][oy:oy + tp, ox:ox + tp] = _image_px(img, tp)
            uv_moves.append((o, si, a, ox, oy, tp))
        mats = []
        for a, px in enumerate(sheets):
            H = px.shape[0]
            img = bpy.data.images.new(f"people_{gname}_{a}", ATLAS_PX, H, alpha=True)
            img.pixels.foreach_set(px.ravel())
            img.pack()
            mt = bpy.data.materials.new(f"people_{gname}_{a}")
            mt.use_nodes = True
            nt = mt.node_tree
            nt.nodes.clear()
            out, p, tx = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled"), nt.nodes.new("ShaderNodeTexImage")
            p.inputs["Roughness"].default_value = 0.8
            tx.image = img
            nt.links.new(tx.outputs["Color"], p.inputs["Base Color"])
            if gname == "mask":
                gt = nt.nodes.new("ShaderNodeMath")
                gt.operation = "GREATER_THAN"
                gt.inputs[1].default_value = 0.5
                nt.links.new(tx.outputs["Alpha"], gt.inputs[0])
                nt.links.new(gt.outputs[0], p.inputs["Alpha"])
                try:
                    mt.surface_render_method = "DITHERED"
                except AttributeError:
                    pass
            nt.links.new(p.outputs["BSDF"], out.inputs["Surface"])
            mats.append((mt, H))
            made.append(mt)
        for o, si, a, ox, oy, tp in uv_moves:  # this slot's faces onto its tile, half a texel in from the tile's edge
            me = o.data
            mt, H = mats[a]
            uvl = me.uv_layers.active
            if uvl is None:
                continue
            mi = np.empty(len(me.polygons), np.int32)
            me.polygons.foreach_get("material_index", mi)
            lt = np.empty(len(me.polygons), np.int32)
            me.polygons.foreach_get("loop_total", lt)
            per_loop = np.repeat(mi, lt)
            uv = np.empty(len(me.loops) * 2, np.float32)
            uvl.data.foreach_get("uv", uv)
            uv = uv.reshape(-1, 2)
            m = per_loop == si
            u = np.clip(uv[m], 0.0, 1.0)
            uv[m, 0] = (ox + 0.5 + u[:, 0] * (tp - 1)) / ATLAS_PX
            uv[m, 1] = (oy + 0.5 + u[:, 1] * (tp - 1)) / H
            uvl.data.foreach_set("uv", uv.ravel())
            me.materials[si] = mt
    for o in objs:  # slots that now hold the same atlas are merged, so each figure draws once per atlas
        me = o.data
        uniq = []
        for mt in me.materials:
            if mt not in uniq:
                uniq.append(mt)
        if len(uniq) == len(me.materials):
            continue
        remap = np.array([uniq.index(mt) for mt in me.materials], np.int32)
        mi = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", mi)
        me.polygons.foreach_set("material_index", remap[mi])
        me.materials.clear()
        for mt in uniq:
            me.materials.append(mt)
    return made


def _look_away(site, people):
    """A seated person the camera sees from the front turns their head away (up to 40 degrees) where that helps."""
    walk = C.camera_walk(site)
    for p in people:
        if "seat" not in p or p["pose"] in ("sit_read",):
            continue
        a0 = C._min_angle(walk, site.c, p["xy"], p["facing_deg"])
        if a0 >= C.AWAY_DEG:
            continue
        best = max(np.linspace(-40, 40, 17), key=lambda d: C._min_angle(walk, site.c, p["xy"], p["facing_deg"] + d))
        p["look_deg"] = round(float(best), 1)


# --- what holds each person up, and whether where they are makes sense ------------------------------------------------

STAND_ON = {"gravel", "boardwalk", "deck", "tongue", "hide leaf", "stepping stone", "pavement", "promenade", "kerb", "setts"}
SIT_ON = {"seat", "tongue", "deck", "hide leaf", "edge seat"}
SKIP_KINDS = {"person", "plant_standin", "tree", "shrub", "sense", "camera", "grass_blade"}
GAP_M = 0.02
BOARD_STEP_MAX = 0.12  # a step this high where gravel meets the boards is reported as the garden's fault
TRIP_STEPS = []


def _hidden_people(hide=True):
    for o in bpy.data.objects:
        if o.name.startswith("person_") or o.get("hollow_kind") in SKIP_KINDS or o.name.startswith("HOL_plan_line") or o.type not in ("MESH",):
            o.hide_viewport = hide
    bpy.context.view_layer.update()


def surface_name(site, obj, x, y):
    """What a ray has met, named as the audit names surfaces (None: pass through it)."""
    if obj is None:
        return "nothing"
    name, k, el = obj.name, obj.get("hollow_kind", ""), obj.get("element", "")
    if name.startswith("person_") or k in SKIP_KINDS or name.startswith("HOL_plan_line"):
        return None
    if k == "terrain":
        if site.boundary is not None and float(site.garden_edge(np.array([x]), np.array([y]))[0]) < 0.0:
            return "ground beyond the edge"
        if float(C.walk_sd(site, np.array([[x, y]]))[0]) <= 0.0:
            return "gravel"
        f = site.fields(np.array([x]), np.array([y]))
        z = site.zones(f)
        if z["mud"][0] > 0.5 or z["wet"][0] > 0.5:
            return "mud"
        if z["grass"][0] > 0.5:
            return "mown grass"
        return "planting bed"
    if "water" in k or "water" in name.lower() or k in ("pool", "stream"):
        return "water"
    if name.startswith("HOL_pavement"):
        return "pavement"
    if name.startswith("HOL_promenade"):
        return "promenade"
    if name.startswith("HOL_kerb"):
        return "kerb"
    if name.startswith("HOL_city_floor") or name.startswith("HOL_crossing") or name.startswith("HOL_road"):
        return "road"
    if el == "tongue":
        return "tongue"
    if el in ("deck", "deck_upstand") or k == "deck":
        return "deck" if el != "deck_upstand" else "deck upstand"
    if el.startswith("edge_seat"):
        return "edge seat"
    if k == "seat":
        return "seat"
    if el == "hide_leaf":
        return "hide leaf"
    if k == "hide":
        return "hide hood"
    if "setts" in el or "setts" in name:
        return "setts"
    if el == "edging" or "stone_edging" in name or (k == "edging" and "path" not in el):
        return "stone edging"
    if k == "edging":
        return "path edging"
    if k in ("boardwalk", "path") or name.startswith("HOL_boardwalk"):
        return "boardwalk"
    if k == "stepping_stone":
        return "stepping stone"
    if k in ("context",):
        return "city: " + name.replace("HOL_", "")
    return k or name


FOOT_R = 0.03  # a foot is about 10 cm across: it bridges the 8 mm gaps between boards that a single ray falls through


def ray_down(site, x, y, z_from, reach=3.0):
    """What a foot rests on below (x, y, z_from): the highest of five rays, at the point and FOOT_R either side of it
    both ways, so that a ray slipping between two boards does not read as the ground under the boardwalk."""
    best = ("nothing", None, None)
    for dx, dy in ((0.0, 0.0), (FOOT_R, 0.0), (-FOOT_R, 0.0), (0.0, FOOT_R), (0.0, -FOOT_R)):
        h = ray1(site, x + dx, y + dy, z_from, reach)
        if h[1] is not None and (best[1] is None or h[1] > best[1] + 1e-6):
            best = h
    return best


def ray_body(site, x, y, z_from, reach=3.0):
    """The surface under a body's centre: the middle (median) of the same five rays, so that neither one ray slipping
    between two boards nor one catching an edge 3 cm away decides the height."""
    hs = [ray1(site, x + dx, y + dy, z_from, reach) for dx, dy in ((0.0, 0.0), (FOOT_R, 0.0), (-FOOT_R, 0.0), (0.0, FOOT_R), (0.0, -FOOT_R))]
    hs = sorted([h for h in hs if h[1] is not None], key=lambda h: h[1])
    return hs[len(hs) // 2] if hs else ("nothing", None, None)


def ray1(site, x, y, z_from, reach=3.0):
    """The first surface straight below (x, y, z_from): its name, height and object."""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    o = Vector((x, y, z_from))
    for _ in range(12):
        hit, loc, nrm, idx, obj, mat = sc.ray_cast(dg, o, Vector((0, 0, -1)), distance=reach)
        if not hit:
            return "nothing", None, None
        nm = surface_name(site, obj, loc.x, loc.y)
        if nm is not None:
            return nm, float(loc.z), obj
        reach -= (o.z - loc.z) + 1e-4
        o = Vector((x, y, loc.z - 1e-4))
        if reach <= 0:
            break
    return "nothing", None, None


def ray_side(site, origin, direction, length):
    """What a level ray meets within `length` (name, distance), or (None, None)."""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    o = Vector(origin)
    d = Vector(direction).normalized()
    left = length
    for _ in range(8):
        hit, loc, nrm, idx, obj, mat = sc.ray_cast(dg, o, d, distance=left)
        if not hit:
            return None, None
        nm = surface_name(site, obj, loc.x, loc.y)
        if nm is not None and nm != "water":
            return nm, float((loc - Vector(origin)).length)
        left -= (loc - o).length + 1e-4
        o = loc + d * 1e-4
        if left <= 0:
            break
    return None, None


def snap(site, people):
    """Each standing person's height, and every route's, from what is really under them (a ray down onto the built
    scene): not from the site's sums. Sitters keep their seats."""
    _hidden_people(True)
    try:
        for rec in people:
            if "seat" in rec or rec.get("ledge"):
                continue
            x, y = rec["xy"]
            z0 = rec["z"] if rec["z"] is not None else float(site.h1(x, y))
            nm, z, _ = ray_down(site, x, y, z0 + 0.6)
            if z is not None and nm != "water":
                rec["z"] = round(z, 4)
            r = rec.get("route")
            if r:
                for _pass in range(3):  # again with the line's own new heading, till the feet sit level
                    X = np.asarray(r["polyline"], float)
                    n = len(X)
                    for k, q in enumerate(r["polyline"]):
                        t = X[(k + 1) % n, :2] - X[k - 1, :2]
                        t /= max(float(np.linalg.norm(t)), 1e-9)
                        nl = np.array([-t[1], t[0]])
                        # where the two feet would stand on different surfaces (the side of a boardwalk standing above the
                        # gravel beside it), the line moved across, up to 0.3 m, onto the one the centre is on
                        found = False
                        for shift in (0.0, 0.05, -0.05, 0.1, -0.1, 0.15, -0.15, 0.2, -0.2, 0.25, -0.25, 0.3, -0.3, 0.35, -0.35, 0.4, -0.4):
                            c = np.asarray(q[:2]) + nl * shift
                            hs = [ray_down(site, *(c + nl * 0.11 * sg), q[2] + 0.6) for sg in (-1, 1)]
                            zs = [h[1] for h in hs]
                            if all(zz is not None for zz in zs) and abs(zs[0] - zs[1]) <= 0.03 and all(h[0] in STAND_ON for h in hs):
                                q[0], q[1] = round(float(c[0]), 3), round(float(c[1]), 3)
                                found = True
                                break
                        if not found and _pass == 2:
                            prof = [(round(float(s_), 1), *[(h[0], None if h[1] is None else round(h[1], 3)) for h in [ray_down(site, *(np.asarray(q[:2]) + nl * s_), q[2] + 0.6)]])
                                    for s_ in np.arange(-0.6, 0.61, 0.1)]
                            print(f"SNAP no even footing for {rec['name']} at {np.round(q[:2], 2).tolist()}: {prof}")
                        nm, z, _ = ray_body(site, q[0], q[1], q[2] + 0.6)  # the station's height: the ground under the body
                        if z is not None and nm != "water":
                            q[2] = round(float(np.mean(zs)) if found and abs(float(np.mean(zs)) - z) < 0.04 else z, 4)  # between the feet where they stand level
    finally:
        _hidden_people(False)


def _on_path(site, q):
    """The path (or "outside") a point is on: the nearest centreline within its half width, else None."""
    if site.boundary is not None and float(site.garden_edge(np.array([q[0]]), np.array([q[1]]))[0]) < 0:
        return "outside"
    best = None
    for name, p in site.paths.items():
        d = np.hypot(*(p["points"] - q).T)
        j = int(np.argmin(d))
        if d[j] <= p["width"][j] / 2 + 0.1 and (best is None or d[j] < best[0]):
            best = (d[j], name)
    return best[1] if best else None


def _ang(a, b):
    return abs((a - b + 180.0) % 360.0 - 180.0)


def audit(site, recs, still_names, extra_obstacles=None):
    """Every person: what holds them up and by how much, whether they are somewhere a person would be, clear of things
    and of each other, facing something; every walker's route, every 0.25 m. Prints a table; returns the rows and the
    number that fail."""
    import cast as Cm
    walkers = [r for r in recs if r.get("route") and r.get("role") in Cm.WALKERS]
    stills = [r for r in recs if r["name"] in still_names]
    by_role = {r.get("role", r["name"].split("_", 1)[1]): r for r in recs}
    obstacles = list(extra_obstacles or [])  # (name, x, y, radius)
    if site.boundary is not None and getattr(site, "plot", None):
        obstacles += [("lamp", l["at"][0], l["at"][1], 0.15) for l in site.plot["lamps"]]
        obstacles += [("bollard", b[0], b[1], 0.1) for b in site.plot["bollards"]]
    obstacles += [("Bower pier", float(v[0]), float(v[1]), 0.35) for v in site.piers.values()]
    rows = []
    _hidden_people(True)
    try:
        for r in recs:
            role = r.get("role", r["name"].split("_", 1)[1])
            fails, notes = [], []
            sitting = "seat" in r or r.get("ledge")
            child = r.get("child")
            # support: each foot, and the hips of a sitter
            feet = r.get("feet") or []
            if len(feet) < 2:
                fails.append("feet not found")
            for ft in feet:
                nm, z, _ = ray_down(site, ft["xy"][0], ft["xy"][1], ft["z"] + 0.3)
                gap = None if z is None else ft["z"] - z
                notes.append(f"{ft['side']}:{nm}{'' if gap is None else f' {gap:+.3f}'}")
                if r.get("ledge"):
                    if nm != "water" or gap is None or gap < GAP_M:
                        fails.append(f"{ft['side']} foot not clear above the water ({nm}, {gap})")
                    continue
                ok_on = STAND_ON | ({"mown grass"} if sitting else set())
                if nm not in ok_on:
                    fails.append(f"{ft['side']} foot on {nm}")
                elif gap is None or abs(gap) > GAP_M:
                    fails.append(f"{ft['side']} foot {gap:+.3f} m off the {nm}")
            if r.get("stone") is not None:  # meant to be on a stepping stone: each foot well inside that stone's top
                q, size, _ = site.stones[int(r["stone"])]
                for ft in feet:
                    d_in = size / 2 * 0.8 - float(np.hypot(ft["xy"][0] - q[0], ft["xy"][1] - q[1]))
                    nm1 = ray1(site, ft["xy"][0], ft["xy"][1], ft["z"] + 0.3)[0]
                    if nm1 != "stepping stone" or d_in < 0.06:
                        fails.append(f"{ft['side']} foot not on its stone's top ({nm1}, {d_in:+.2f} m inside)")
                    else:
                        notes.append(f"{ft['side']} foot {d_in:.2f} m inside the stone's edge")
            if sitting:
                sb = r.get("sit_bottom")
                if sb is None:
                    fails.append("hips not found")
                else:
                    nm, z, _ = ray_down(site, sb[0], sb[1], sb[2] + 0.1)
                    gap = None if z is None else sb[2] - z
                    notes.append(f"hips:{nm}{'' if gap is None else f' {gap:+.3f}'}")
                    if nm not in SIT_ON or gap is None or abs(gap) > GAP_M:
                        fails.append(f"hips {gap} m off the {nm}")
            # place: clear of things (level rays from the body's axis) and of the fixed obstacles
            x, y = (r.get("pelvis") or r["position_m"])[:2]
            base = min(f["z"] for f in feet) if feet else r["position_m"][2]
            if not sitting:
                reach = (0.15 if child else 0.2) + 0.25
                for hgt in ((0.4, 0.8) if child else (0.5, 1.0, 1.5)):
                    for a in np.linspace(0, 2 * np.pi, 12, endpoint=False):
                        nm, d = ray_side(site, (x, y, base + hgt), (math.cos(a), math.sin(a), 0.0), reach)
                        if nm is not None:
                            fails.append(f"within {d:.2f} m of {nm} at {hgt} m")
                            break
            for (on, ox, oy, rad) in obstacles:
                d = math.hypot(x - ox, y - oy) - rad - 0.2
                if d < 0.25:
                    fails.append(f"{d + 0.2:.2f} m from a {on}")
            # sense: facing
            f = r["facing_deg"]
            walking = r["pose"].startswith("walk_")
            if sitting and not r.get("ledge"):
                el = site.timber[r["seat"]]
                q, fwd = timber.seat_point(el, r["sample"], 0.5)
                if r.get("faces") == "garden" or (r.get("faces") == "promenade" and np.dot(fwd, el["spec"]["across"][r["sample"]]) > 0):
                    fwd = -np.asarray(fwd)
                if _ang(f, C._deg(fwd)) > 45:
                    fails.append(f"faces {_ang(f, C._deg(fwd)):.0f} deg off the way the seat faces")
            elif not walking and not r.get("ledge"):
                targets = [("the Bower", site.c), ("the pool", site.pc), ("the bog", np.asarray(site.bog))]
                for other in (r.get("with") or []) + (r.get("watches") or []):
                    if other in by_role:
                        targets.append((other, np.asarray(by_role[other]["position_m"][:2])))
                if r.get("looks_at"):
                    targets.append(("across the road", np.asarray(r["looks_at"])))
                seen = [tn for tn, tq in targets if np.hypot(*(np.asarray(tq) - (x, y))) < 30 and _ang(C._deg(np.asarray(tq) - (x, y)), f) <= 50]
                if r["pose"] in ("crouch",) or role == "stone_child":
                    seen = seen or ["the water below"]
                if not seen:
                    fails.append("faces nothing in particular")
                else:
                    notes.append("faces " + seen[0])
                nm, d = ray_side(site, (x, y, base + (0.8 if child else 1.2)), (math.cos(math.radians(f)), math.sin(math.radians(f)), 0.0), 0.8)
                if nm is not None:
                    fails.append(f"faces {nm} {d:.2f} m away")
            if walking and r["name"] in still_names and r.get("path"):
                hp = site.paths[r["path"]]
                dd = np.hypot(*(hp["points"] - (x, y)).T)
                j = int(np.argmin(dd))
                s_j = float(hp["s"][j])
                p0, d0, nl, hw, lev = site.path_frame(r["path"], s_j)
                hd = C._vec(f)
                along = float(np.dot(hd, d0))
                if abs(along) < math.cos(math.radians(20)):
                    fails.append("not pointing along the path")
                off = float(np.dot(np.asarray(r["position_m"][:2]) - p0, nl)) * (1 if along > 0 else -1)
                if off > -0.05:
                    fails.append(f"on the left of the path ({off:+.2f} m)")
            # children: with an adult, within 4 m, turned toward them
            if child:
                ok = False
                for other in recs:
                    if other.get("child") or other is r:
                        continue
                    orole = other.get("role", other["name"].split("_", 1)[1])
                    linked = role in (other.get("with") or []) + (other.get("watches") or []) or orole in (r.get("with") or [])
                    if not linked:
                        continue
                    ox, oy = (other.get("pelvis") or other["position_m"])[:2]
                    dist = math.hypot(ox - x, oy - y)
                    if dist <= 4.0 and _ang(other["facing_deg"], C._deg(np.array([x - ox, y - oy]))) <= 100:
                        ok = True
                if not ok:
                    fails.append("no adult within 4 m turned toward them")
            rows.append({"name": r["name"], "pose": r["pose"], "fails": fails, "notes": notes})
        # people and people: together 0.45 to 0.9 m, strangers 1.2 m or more
        P = {r["name"]: np.asarray((r.get("pelvis") or r["position_m"])[:2], float) for r in recs}
        role_of = {r["name"]: r.get("role", r["name"].split("_", 1)[1]) for r in recs}
        for i, a in enumerate(recs):
            for b in recs[i + 1:]:
                if a["name"] in [w["name"] for w in walkers] and b["name"] in [w["name"] for w in walkers]:
                    continue  # walkers' starting stills pass each other on the web; their routes are checked below
                d = float(np.hypot(*(P[a["name"]] - P[b["name"]])))
                ra, rb = role_of[a["name"]], role_of[b["name"]]
                aw, bw = (a.get("with") or []), (b.get("with") or [])
                mutual = rb in aw and ra in bw
                linked = rb in aw + (a.get("watches") or []) or ra in bw + (b.get("watches") or [])
                bad = None
                if mutual and not 0.45 <= d <= 0.9:
                    bad = f"{d:.2f} m from {b['name']} (together: 0.45 to 0.9)"
                elif not linked and d < 1.2:
                    bad = f"{d:.2f} m from {b['name']} (strangers: 1.2 or more)"
                elif linked and d < 0.45:
                    bad = f"{d:.2f} m from {b['name']}"
                if bad:
                    next(rw for rw in rows if rw["name"] == a["name"])["fails"].append(bad)
        # the walkers' routes
        still_xy = [(r["name"], np.asarray((r.get("pelvis") or r["position_m"])[:2])) for r in stills if r.get("role") not in Cm.WALKERS]
        lines = {}
        for w in walkers:
            rt = w["route"]
            X = np.asarray(rt["polyline"], float)
            t, nl = Cm._frame(X[:, :2])
            fails = []
            kinds = np.where(site.garden_edge(X[:, 0], X[:, 1]) >= 0.0, "in", "out") if site.boundary is not None else np.array(["in"] * len(X))
            okw = Cm.route_ok(site, X[:, :2], kinds)
            if (~okw).any():
                fails.append(f"{int((~okw).sum())} points off the path's width less 0.3 m, first at {np.round(X[~okw][0, :2], 2).tolist()}")
            surf_bad, gap_bad = [], []
            steps, trips = [], []
            for k in range(len(X)):
                hz = []
                for sgn in (-1, 1):
                    q = X[k, :2] + nl[k] * 0.11 * sgn
                    nm, z, _ = ray_down(site, q[0], q[1], X[k, 2] + 0.3)
                    hz.append((nm, z))
                    if nm not in STAND_ON:
                        surf_bad.append((k, nm))
                if all(n_ in STAND_ON and z_ is not None for n_, z_ in hz):
                    za, zb = hz[0][1], hz[1][1]
                    if abs(X[k, 2] - za) <= GAP_M and abs(X[k, 2] - zb) <= GAP_M:
                        continue
                    if hz[0][0] != hz[1][0] and abs(za - zb) <= 0.07 and abs(X[k, 2] - max(za, zb)) <= GAP_M:
                        steps.append((k, round(abs(za - zb), 3), f"{hz[0][0]}/{hz[1][0]}"))  # a threshold crossed underfoot
                        continue
                    if {hz[0][0], hz[1][0]} == {"boardwalk", "gravel"} and abs(za - zb) <= BOARD_STEP_MAX and min(abs(X[k, 2] - za), abs(X[k, 2] - zb)) <= GAP_M:
                        # the boards' end standing proud of the gravel: a step in the garden itself, which the walker steps
                        # up or down; a fault in the land and the boardwalk's end, reported, not the walker's
                        TRIP_STEPS.append({"at": [round(float(X[k, 0]), 2), round(float(X[k, 1]), 2)], "height_m": round(abs(za - zb), 3), "by": w["name"]})
                        trips.append((np.round(X[k, :2], 2).tolist(), round(abs(za - zb), 3)))
                        continue
                    worst = max((X[k, 2] - za, hz[0][0]), (X[k, 2] - zb, hz[1][0]), key=lambda g: abs(g[0]))
                    gap_bad.append((k, round(worst[0], 3), worst[1]))
            if surf_bad:
                fails.append(f"{len(surf_bad)} foot stations on {sorted(set(n for _, n in surf_bad))}, first at {np.round(X[surf_bad[0][0], :2], 2).tolist()}")
            if gap_bad:
                wg = max(gap_bad, key=lambda g: abs(g[1] or 9))
                fails.append(f"{len(gap_bad)} foot stations off the surface by more than 2 cm (worst {wg[1]} m on {wg[2]} at {np.round(X[wg[0], :2], 2).tolist()}; "
                             f"all at {sorted(set(tuple(np.round(X[g[0], :2], 1).tolist()) for g in gap_bad))[:6]})")
            near = [(nm, float(np.min(np.hypot(*(X[:, :2] - q).T)))) for nm, q in still_xy]
            close = [(nm, round(d, 2)) for nm, d in near if d < 0.8]
            if close:
                fails.append(f"passes within 0.8 m of {close}")
            hits = []
            for k in range(0, len(X)):
                for hgt in (0.6, 1.2):
                    for a in np.linspace(0, 2 * np.pi, 8, endpoint=False):
                        nm, d = ray_side(site, (X[k, 0], X[k, 1], X[k, 2] + hgt), (math.cos(a), math.sin(a), 0.0), 0.3)
                        if nm is not None and nm not in ("gravel", "pavement", "promenade", "setts", "kerb", "boardwalk", "stone edging", "path edging"):
                            hits.append((k, nm))
                            break
            if hits:
                fails.append(f"{len(hits)} stations within 0.3 m of {sorted(set(n for _, n in hits))}, first at {np.round(X[hits[0][0], :2], 2).tolist()}")
            rr = Cm.turn_radii(X[:, :2], closed=True)
            notes = [f"{rt['name']} {rt['length_m']} m, tightest turn {rr.min():.2f} m"]
            if trips:
                notes.append(f"steps over the boardwalk's end at {len(trips)} stations (a step in the garden up to {max(t_[1] for t_ in trips)} m, at {trips[0][0]})")
            if steps:
                notes.append(f"crosses {len(steps)} threshold stations (largest {max(g[1] for g in steps)} m, {steps[0][2]})")
            lines[w["name"]] = (X, t)
            row = next(rw for rw in rows if rw["name"] == w["name"])
            row["fails"] += fails
            row["notes"] += notes
        # walkers who meet pass on opposite sides
        names = list(lines)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                Xa, ta = lines[a]
                Xb, tb = lines[b]
                D = np.hypot(Xa[:, None, 0] - Xb[None, :, 0], Xa[:, None, 1] - Xb[None, :, 1])
                ia, ib = np.nonzero(D < 1.0)
                wrong = 0
                for p_, q_ in zip(ia, ib):
                    if np.dot(ta[p_], tb[q_]) < -0.85 and _on_path(site, Xa[p_, :2]) == _on_path(site, Xb[q_, :2]):  # meeting head on, on the same way
                        v_ = Xb[q_, :2] - Xa[p_, :2]
                        side = float(ta[p_][0] * v_[1] - ta[p_][1] * v_[0])
                        if side < 0.05:  # the other should pass on my left
                            wrong += 1
                if wrong:
                    next(rw for rw in rows if rw["name"] == a)["fails"].append(f"meets {b} on the wrong side at {wrong} stations")
    finally:
        _hidden_people(False)
    nfail = sum(1 for rw in rows if rw["fails"])
    print("\\nAUDIT ------------------------------------------------------------------------------------------------")
    for rw in rows:
        print(f"{'FAIL' if rw['fails'] else ' ok '} {rw['name']:24s} {rw['pose']:18s} {'; '.join(rw['notes'])[:110]}")
        for fl in rw["fails"]:
            print(f"        - {fl}")
    print(f"AUDIT: {len(rows)} people, {nfail} fail" + ("  <<<<<<<<<<<<<<<< NOT CLEAN" if nfail else "  (clean)"))
    return rows, nfail


# --- walkers: a walk take looped in place on a skinned figure ----------------------------------------------------------

def walk_cycle(rig, take_name):
    """Key a walk take onto the rig, in place: every bone's rotation, and the hips' rise and sway (the take's own travel
    taken out). Returns the loop's frames, seconds and the speed it walks at (from the take's travel)."""
    tk, (f0, f1) = take(take_name)
    sc = bpy.context.scene
    locs = []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        locs.append(np.array(tk.matrix_world.translation))
    locs = np.array(locs)
    travel = locs[-1] - locs[0]
    dist = float(np.hypot(travel[0], travel[1]))
    secs = (f1 - f0) / sc.render.fps
    lin = np.array([locs[0] + travel * k / (f1 - f0) for k in range(f1 - f0 + 1)])
    wobble = locs - lin
    wobble[:, 2] = locs[:, 2] - locs[:, 2].mean()
    # the rig's armature space is in its own units (the fbx's centimetres): the pose is laid on as if the rig were not
    # turned (ref), so the wobble only needs that scale taken out; the rig's turn then turns it all
    Rinv = np.eye(3) / float(rig.matrix_world.to_scale()[0])
    act = bpy.data.actions.new(f"{rig.name}_walk")
    rig.animation_data_create()
    rig.animation_data.action = act
    for k, f in enumerate(range(f0, f1 + 1)):
        w_arm = Rinv @ wobble[k]
        transfer(rig, take_name, f, root_shift=tuple(w_arm), ref=Quaternion(), reset=False)
        for pb in rig.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=k + 1)
            if pb.parent is None:
                pb.keyframe_insert("location", frame=k + 1)
    sc.frame_set(1)
    ad = rig.animation_data
    if getattr(ad, "action_slot", None) is None and getattr(act, "slots", None):  # Blender 5: the action plays only through its slot
        ad.action_slot = act.slots[0]
    return {"frames": f1 - f0 + 1, "seconds": round(secs, 3), "speed_mps": round(dist / secs, 3), "take": take_name}


def walk_keys(rig):
    """Proof the walk is keyed: on each thigh and forearm, how many distinct rotations its keys hold, and the loop's
    length in frames, read from the rig's own action."""
    act = rig.animation_data.action if rig.animation_data else None
    out = {}
    if act is None:
        return out
    try:
        fcs = list(act.fcurves)
    except AttributeError:  # Blender 5: keys live in the layers' strips' channelbags
        fcs = [fc for ly in act.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]
    for fc in fcs:
        if not fc.data_path.endswith("rotation_quaternion") or not any(k in fc.data_path for k in ("Thigh", "Forearm")) or fc.array_index != 1:
            continue
        vals = {round(k.co[1], 4) for k in fc.keyframe_points}
        out[fc.data_path.split('"')[1].split()[-2] + " " + fc.data_path.split('"')[1].split()[-1]] = (len(fc.keyframe_points), len(vals))
    return out


def export_people(path, objs):
    """garden-people.glb: the still figures only, textures inside (WebP), meshes Draco-compressed."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
                              export_image_format="WEBP", export_image_quality=82, export_materials="EXPORT", export_animations=False,
                              export_skins=False, export_morph=False, export_draco_mesh_compression_enable=True,
                              export_draco_mesh_compression_level=6, export_draco_position_quantization=14,
                              export_draco_normal_quantization=10, export_draco_texcoord_quantization=12, export_extras=True)
    return _glb_stats(path)


def export_walkers(path, rigs):
    """garden-walkers.glb: the five walkers, skinned, each looping its walk in place at the origin facing +x (plan)."""
    bpy.ops.object.select_all(action="DESELECT")
    objs = []
    for rig, body in rigs:
        rig.select_set(True)
        objs.append(rig)
        for o in body:
            o.select_set(True)
            objs.append(o)
    for rig, _ in rigs:
        wk = walk_keys(rig)
        print(f"WALK KEYS {rig.name}: {wk}")
        thighs = [v[1] for k, v in wk.items() if "Thigh" in k]
        if not thighs or max(thighs) <= 5:  # a frozen walk is not exported
            print(f"WALKERS NOT EXPORTED: {rig.name}'s thigh holds {max(thighs) if thighs else 0} distinct values")
            return {"frozen": rig.name}
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
                              export_image_format="WEBP", export_image_quality=80, export_animations=True, export_animation_mode="ACTIONS",
                              export_skins=True, export_morph=False, export_force_sampling=False, export_optimize_animation_size=False,
                              export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                              export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_texcoord_quantization=12)
    return _glb_stats(path)


def read_walk_clips(path):
    """garden-walkers.glb read back: per clip its length in seconds, and on a thigh and a forearm rotation track the
    number of keys and of distinct values among them (more than one means the walk moves)."""
    import json
    import struct
    d = Path(path).read_bytes()
    jl = struct.unpack("<I", d[12:16])[0]
    gl = json.loads(d[20:20 + jl])
    B = d[20 + jl + 8:]

    def acc(i):
        a = gl["accessors"][i]
        bv = gl["bufferViews"][a["bufferView"]]
        n = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(B, dtype=np.float32, count=a["count"] * n, offset=bv.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(a["count"], n)
    out = {}
    for an in gl.get("animations", []):
        rec = {}
        for ch in an["channels"]:
            nm = gl["nodes"][ch["target"]["node"]].get("name", "")
            if ch["target"]["path"] != "rotation" or not (nm.endswith("L Thigh") or nm.endswith("R Forearm")):
                continue
            smp = an["samplers"][ch["sampler"]]
            t, v = acc(smp["input"]), acc(smp["output"])
            rec["seconds"] = round(float(t[-1, 0] - t[0, 0]), 3)
            rec[nm.split()[-2] + " " + nm.split()[-1]] = {"keys": len(t), "distinct": int(len(np.unique(np.round(v, 4), axis=0)))}
        out[an["name"]] = rec
    return out


def _glb_stats(path):
    import json
    import struct
    d = Path(path).read_bytes()
    jl = struct.unpack("<I", d[12:16])[0]
    gl = json.loads(d[20:20 + jl])
    tris = 0
    for m in gl.get("meshes", []):
        for p in m["primitives"]:
            if "indices" in p:
                tris += gl["accessors"][p["indices"]]["count"] // 3
    return {"bytes": len(d), "triangles": tris, "meshes": len(gl.get("meshes", [])), "materials": len(gl.get("materials", [])),
            "images": len(gl.get("images", [])), "animations": len(gl.get("animations", []))}


# --- the contact sheet ------------------------------------------------------------------------------------------------

def contact_sheet(folder, objs, recs, size=(480, 400)):
    """Each figure once, in place, from 4 m away at eye level in a three-quarter view (45 degrees off its facing, on
    its right), the others hidden so that none stands in front; the parts are joined into sheets outside Blender."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    sc = bpy.context.scene
    saved = (sc.camera, sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath)
    sc.render.resolution_x, sc.render.resolution_y = size
    cam_data = bpy.data.cameras.new("HOL_sheet_cam")
    cam_data.lens = 35
    cam = bpy.data.objects.new("HOL_sheet_cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    written = []
    by = {r["name"]: r for r in recs}
    for name, o in objs.items():
        rec = by.get(name)
        if rec is None:
            continue
        for other in objs.values():
            other.hide_render = other is not o
        P = _lowest([o])
        lo, hi = P.min(0), P.max(0)
        c0 = (lo + hi) / 2
        f = C._vec(rec["facing_deg"] - 45.0)
        eye = np.array([c0[0] + f[0] * 4.0, c0[1] + f[1] * 4.0, lo[2] + 1.6])
        cam.location = Vector(eye)
        cam.rotation_euler = Vector(c0 - eye).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(folder / f"{name}.jpg")
        sc.render.image_settings.file_format = "JPEG"
        bpy.ops.render.render(write_still=True)
        written.append(sc.render.filepath)
    for other in objs.values():
        other.hide_render = False
    sc.camera, sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath = saved
    bpy.data.objects.remove(cam)
    return written
