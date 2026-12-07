"""The garden around the hollow, as data: species, zones, drifts, specimens, climbers, and what can be heard and smelt.

Pure Python and numpy, no Blender. `hollow.py` calls `plan(site)` and `senses(site, planting)` and writes the results to
planting.json and senses.json; the Blender stand-ins are drawn from planting.json, and the final plants are meant to be
grown from it in three.js.

Every plant number here is provisional, from general horticultural descriptions, and unchecked. Positions are given as
drift outlines and densities, not plant by plant.
"""

import math

import numpy as np

import land
from land import polar, smooth, inside_polygon, polygon_area

SEED = 20261207
BASIS = "provisional, from general horticultural descriptions, unchecked"
CLEAR_PIER = 0.5  # nothing within this of a pier's foot (measured from its centre plus 0.15 for the pier itself)
EDGE_CLEAR = 0.4  # nothing over EDGE_TALL within this of a path's edge
EDGE_TALL = 0.5

# --- species -------------------------------------------------------------------------------------------------------------
# id: latin, common, form, height [min, max], spread, colours (summer, autumn, winter), flowering months, scent, sound, wildlife

_S = [
    # south: scented low meadow
    ("sesleria_autumnalis", "Sesleria autumnalis", "autumn moor grass", "grass", (0.3, 0.45), 0.4, ("#9fb85a", "#c9c27a", "#b8a878"), [8, 9, 10], None, "faint rustle", ["cover for ground beetles"]),
    ("sporobolus_heterolepis", "Sporobolus heterolepis", "prairie dropseed", "grass", (0.45, 0.7), 0.6, ("#7f9a4e", "#c98a3a", "#c2a878"), [8, 9], "coriander or popcorn scent from the flower heads in late summer", "fine rustle", ["seed for finches"]),
    ("echinacea_pallida", "Echinacea pallida", "pale purple coneflower", "daisy", (0.7, 0.95), 0.45, ("#d9a3c6", "#5a4a3a", "#3e3328"), [6, 7, 8], None, None, ["bees", "butterflies", "seed heads for goldfinches"]),
    ("salvia_caradonna", "Salvia nemorosa 'Caradonna'", "Caradonna sage", "spire", (0.4, 0.55), 0.4, ("#4b3a8c", "#6b6a4a", "#4a4436"), [5, 6, 7, 8, 9], "sage-scented leaves when brushed", None, ["bees"]),
    ("stachys_hummelo", "Stachys officinalis 'Hummelo'", "betony", "spire", (0.4, 0.55), 0.4, ("#b0508c", "#7a6a4a", "#4c4436"), [6, 7, 8], None, None, ["bees"]),
    ("eryngium_yuccifolium", "Eryngium yuccifolium", "rattlesnake master", "button", (0.8, 1.1), 0.5, ("#c9d3c0", "#9a8a5a", "#5c5444"), [7, 8, 9], None, None, ["wasps", "bees"]),
    ("agastache_blue_fortune", "Agastache 'Blue Fortune'", "giant hyssop", "spire", (0.75, 0.95), 0.45, ("#7d73b8", "#6a5a48", "#3e3630"), [7, 8, 9], "anise from leaves and flowers", None, ["bees", "butterflies"]),
    ("allium_summer_beauty", "Allium 'Summer Beauty'", "summer beauty onion", "button", (0.35, 0.5), 0.35, ("#c6a6d6", "#a89a6a", "#6a604a"), [6, 7, 8], "onion when crushed", None, ["bees"]),
    ("calamintha_nepeta", "Calamintha nepeta", "lesser calamint", "groundcover", (0.25, 0.4), 0.4, ("#dfe2f0", "#9aa27a", "#6a6a50"), [7, 8, 9, 10], "mint when brushed", "loud bees", ["bees"]),
    ("thymus_serpyllum", "Thymus serpyllum", "creeping thyme", "groundcover", (0.03, 0.08), 0.3, ("#b88ac0", "#6a7a4a", "#5a6448"), [6, 7], "thyme when stepped on", None, ["bees"]),
    # east: tall grasses
    ("molinia_transparent", "Molinia caerulea subsp. arundinacea 'Transparent'", "tall moor grass", "grass", (1.5, 2.0), 0.6, ("#8aa05a", "#d9a640", "#b89a6a"), [7, 8, 9], None, "dry whisper in wind", ["seed for birds"]),
    ("panicum_shenandoah", "Panicum virgatum 'Shenandoah'", "switch grass", "grass", (1.0, 1.3), 0.6, ("#7a8a4a", "#a8383a", "#a88a6a"), [8, 9], None, "rustle", ["cover for small birds"]),
    ("calamagrostis_karl_foerster", "Calamagrostis x acutiflora 'Karl Foerster'", "feather reed grass", "grass", (1.5, 1.8), 0.6, ("#a8a060", "#d0b878", "#c2aa80"), [6, 7], None, "rattle of stiff stems", ["winter cover"]),
    ("veronicastrum_fascination", "Veronicastrum virginicum 'Fascination'", "Culver's root", "spire", (1.4, 1.7), 0.6, ("#b9a0d8", "#6a5a3a", "#3c3228"), [7, 8], None, None, ["bees", "hoverflies"]),
    ("helenium_moerheim_beauty", "Helenium 'Moerheim Beauty'", "sneezeweed", "daisy", (0.8, 1.0), 0.5, ("#b8441e", "#5a3a28", "#3a2c22"), [7, 8, 9], None, None, ["bees", "butterflies"]),
    ("monarda_scorpion", "Monarda 'Scorpion'", "bergamot", "spire", (1.0, 1.3), 0.5, ("#a4307a", "#5a4a36", "#3a3028"), [7, 8], "bergamot from leaves", "loud bees", ["bees", "butterflies"]),
    ("phlox_paniculata", "Phlox paniculata", "border phlox", "umbel", (0.9, 1.2), 0.6, ("#d88ab8", "#7a6a48", "#3c3428"), [7, 8, 9], "sweet, strongest at dusk", None, ["moths", "butterflies"]),
    ("sanguisorba_red_thunder", "Sanguisorba 'Red Thunder'", "burnet", "button", (1.1, 1.4), 0.6, ("#6a1830", "#7a5a3a", "#4a3a2c"), [7, 8, 9, 10], None, None, ["bees"]),
    # north: woodland edge
    ("hakonechloa_macra", "Hakonechloa macra", "Japanese forest grass", "grass", (0.3, 0.45), 0.5, ("#8aa04a", "#c88a3a", "#b8946a"), [8, 9], None, None, []),
    ("luzula_sylvatica", "Luzula sylvatica", "great wood-rush", "grass", (0.3, 0.45), 0.5, ("#3e5a2e", "#3e5a2e", "#3a5230"), [4, 5], None, None, ["seed for birds"]),
    ("actaea_simplex", "Actaea simplex", "bugbane", "spire", (1.2, 1.8), 0.6, ("#f0ece0", "#5a3a3a", "#3a2c28"), [9, 10], "sweet, honey-like, in autumn", None, ["late bees"]),
    ("epimedium_rubrum", "Epimedium x rubrum", "barrenwort", "groundcover", (0.25, 0.35), 0.4, ("#b03848", "#a85a30", "#8a4a30"), [4, 5], None, None, []),
    ("astrantia_major", "Astrantia major", "masterwort", "umbel", (0.5, 0.7), 0.45, ("#d8c0c8", "#6a6040", "#3c3428"), [6, 7, 8], None, None, ["bees", "hoverflies"]),
    ("geranium_rozanne", "Geranium 'Rozanne'", "cranesbill", "groundcover", (0.35, 0.5), 0.6, ("#5a6ac8", "#a8503a", "#4a3e30"), [6, 7, 8, 9, 10], None, None, ["bees"]),
    ("dryopteris_filix_mas", "Dryopteris filix-mas", "male fern", "fern", (0.8, 1.1), 0.8, ("#4a6a30", "#7a6a38", "#5a4a30"), [], None, None, ["cover for frogs"]),
    ("matteuccia_struthiopteris", "Matteuccia struthiopteris", "shuttlecock fern", "fern", (0.8, 1.2), 0.7, ("#6a9a3a", "#a08a40", "#4a3a28"), [], None, None, ["cover for frogs"]),
    ("hamamelis_intermedia", "Hamamelis x intermedia", "witch hazel", "shrub", (2.5, 4.0), 3.0, ("#4e6a30", "#d8902a", "#e0a020"), [1, 2], "spicy-sweet flowers in winter", None, ["winter bees"]),
    ("viburnum_opulus", "Viburnum opulus", "guelder rose", "shrub", (2.5, 4.0), 3.0, ("#4a6a34", "#a8302a", "#8a2a24"), [5, 6], None, None, ["berries for thrushes", "bees"]),
    ("corylus_avellana", "Corylus avellana", "hazel", "shrub", (3.0, 5.0), 3.5, ("#4e6a34", "#c8a840", "#a89a60"), [1, 2, 3], None, "catkins knock in wind", ["nuts for squirrels and mice", "early pollen"]),
    ("amelanchier_lamarckii", "Amelanchier lamarckii", "snowy mespilus", "tree", (5.0, 7.0), 4.0, ("#5a7038", "#c8502a", "#6a5a50"), [4], None, None, ["berries for blackbirds", "early bees"]),
    ("betula_pendula", "Betula pendula", "silver birch, multi-stem", "tree", (6.0, 8.0), 4.0, ("#7a9a40", "#d8b830", "#e8e4dc"), [4], None, "quaking leaves", ["insects", "siskins"]),
    ("alnus_glutinosa", "Alnus glutinosa", "alder", "tree", (6.0, 8.0), 4.0, ("#3e5a2e", "#4a5a30", "#4a3a30"), [2, 3], None, "leaves", ["siskins", "redpolls"]),
    # west: wet meadow
    ("molinia_caerulea", "Molinia caerulea", "purple moor grass", "grass", (0.6, 0.9), 0.4, ("#7a8a4a", "#c8a040", "#b0946a"), [7, 8, 9], None, "rustle", ["cover"]),
    ("carex_elata", "Carex elata", "tufted sedge", "grass", (0.5, 0.7), 0.5, ("#7a8a3a", "#a89a4a", "#8a7a50"), [5, 6], None, None, ["cover for frogs"]),
    ("filipendula_ulmaria", "Filipendula ulmaria", "meadowsweet", "plume", (0.9, 1.2), 0.6, ("#f0ead0", "#6a5a38", "#4a3c2c"), [6, 7, 8], "sweet, almond and honey", None, ["bees", "hoverflies"]),
    ("eutrochium_maculatum", "Eutrochium maculatum", "Joe Pye weed", "umbel", (1.6, 2.0), 0.8, ("#9a4a6a", "#5a3a30", "#3a2c24"), [7, 8, 9], "faint vanilla", None, ["butterflies", "bees"]),
    ("lythrum_salicaria", "Lythrum salicaria", "purple loosestrife", "spire", (0.9, 1.2), 0.5, ("#b03a8a", "#a8502a", "#4a3a2c"), [7, 8, 9], None, None, ["bees", "butterflies"]),
    ("iris_sibirica", "Iris sibirica", "Siberian iris", "spire", (0.6, 0.8), 0.4, ("#4a4aa8", "#b89040", "#7a6a48"), [5, 6], None, None, ["bees"]),
    ("sanguisorba_officinalis", "Sanguisorba officinalis", "great burnet", "button", (0.9, 1.2), 0.5, ("#6a1a2a", "#7a5a3a", "#4a3a2c"), [7, 8, 9], None, None, ["bees", "scarce large blue (larval food)"]),
    ("persicaria_firetail", "Persicaria amplexicaulis 'Firetail'", "bistort", "spire", (0.9, 1.2), 0.8, ("#b8202a", "#7a3a28", "#3a2c24"), [7, 8, 9, 10], None, None, ["bees"]),
    # bog
    ("caltha_palustris", "Caltha palustris", "marsh marigold", "marginal", (0.2, 0.4), 0.4, ("#e8c818", "#4a6a30", "#3a4a2c"), [3, 4, 5], None, None, ["early bees", "hoverflies"]),
    ("mentha_aquatica", "Mentha aquatica", "water mint", "marginal", (0.2, 0.5), 0.5, ("#a888c0", "#5a6a3a", "#4a4a34"), [7, 8, 9], "strong mint, rising when trodden or brushed", None, ["bees", "butterflies"]),
    ("juncus_effusus", "Juncus effusus", "soft rush", "marginal", (0.6, 0.9), 0.5, ("#5a7a2a", "#7a7a3a", "#6a6a3a"), [6, 7], None, "rattle of stems", ["cover for frogs", "nesting for reed buntings"]),
    # hollow
    ("darmera_peltata", "Darmera peltata", "umbrella plant", "bold_leaf", (0.8, 1.1), 0.9, ("#4a7a2e", "#c8402a", "#4a3a2c"), [4], None, "rain on the leaves", ["early bees"]),
    ("rodgersia_podophylla", "Rodgersia podophylla", "rodgersia", "bold_leaf", (0.8, 1.1), 0.9, ("#4a6030", "#a0482a", "#4a3a2c"), [6, 7], None, "rain on the leaves", ["bees"]),
    ("iris_pseudacorus", "Iris pseudacorus", "yellow flag", "marginal", (0.8, 1.2), 0.5, ("#e0c020", "#9a8a3a", "#6a5a3a"), [5, 6, 7], None, None, ["bees", "dragonfly perches"]),
    ("nymphaea_alba", "Nymphaea (hardy, small)", "water lily", "floating", (0.0, 0.05), 0.9, ("#f2eee8", "#6a5a2a", "#3a3020"), [6, 7, 8, 9], "faint, sweet, mornings", None, ["dragonflies", "frogs", "shade for fish"]),
    ("moss_mix", "Bryophyta, mixed (Thuidium, Polytrichum, Plagiomnium)", "moss", "groundcover", (0.01, 0.06), 0.3, ("#5a8a2a", "#5a8a2a", "#4a7a2a"), [], "damp moss, all year", None, ["water bears", "springtails"]),
]

CLIMBERS = {"P1": "rosa-the-generous-gardener", "P2": "wisteria-sinensis", "P3": "lonicera-periclymenum-graham-thomas", "P4": "lonicera-periclymenum-graham-thomas",
            "P5": "clematis-viticella-etoile-violette", "P6": "hydrangea-anomala-subsp-petiolaris", "P7": "hydrangea-anomala-subsp-petiolaris", "P8": "wisteria-sinensis"}
CLIMBER_SCENT = {"rosa-the-generous-gardener": ("old rose, myrrh", [6, 7, 8, 9]), "wisteria-sinensis": ("sweet, heavy", [5]),
                 "lonicera-periclymenum-graham-thomas": ("honeysuckle, strongest at dusk", [6, 7, 8, 9])}


def species_table():
    out = {}
    for sid, latin, common, form, hh, spread, cols, months, scent, sound, wildlife in _S:
        out[sid] = {"latin": latin, "common": common, "form": form, "height_m": list(hh), "spread_m": spread,
                    "colours": {"summer": cols[0], "autumn": cols[1], "winter": cols[2]}, "flowering_months": months,
                    "scent": scent, "sound": sound, "wildlife": wildlife, "basis": BASIS}
    return out


SPECIES = species_table()


def tall(sid):
    return SPECIES[sid]["height_m"][1] > EDGE_TALL


def per_m2(sid):
    """A planting density from the spread, rounded; the matrix grasses are planted closer."""
    return round(1.0 / SPECIES[sid]["spread_m"] ** 2, 1)


# --- zones -----------------------------------------------------------------------------------------------------------------
# bearings anticlockwise from +X about c; r from c

ZONES = {
    "south": {"name": "scented low meadow", "bearings": (-150, -40), "r": (7.0, 20.0),
              "matrix": {"sesleria_autumnalis": 6.0, "sporobolus_heterolepis": 3.0},
              "drifts": ["echinacea_pallida", "salvia_caradonna", "stachys_hummelo", "eryngium_yuccifolium", "agastache_blue_fortune", "allium_summer_beauty"],
              "edge": ["thymus_serpyllum", "calamintha_nepeta"], "habitat": "dry"},
    "east": {"name": "tall grasses", "bearings": (-40, 40), "r": (7.5, 20.0),
             "matrix": {"molinia_transparent": 2.0, "panicum_shenandoah": 2.0},
             "drifts": ["calamagrostis_karl_foerster", "veronicastrum_fascination", "helenium_moerheim_beauty", "monarda_scorpion", "phlox_paniculata", "sanguisorba_red_thunder"],
             "edge": ["sesleria_autumnalis"], "habitat": "dry"},
    "north": {"name": "woodland edge", "bearings": (40, 150), "r": (8.0, 22.0),
              "matrix": {"hakonechloa_macra": 4.0, "luzula_sylvatica": 3.0},
              "drifts": ["actaea_simplex", "epimedium_rubrum", "astrantia_major", "geranium_rozanne", "dryopteris_filix_mas", "matteuccia_struthiopteris"],
              "edge": [], "habitat": "shade"},
    "west": {"name": "wet meadow", "bearings": (150, 210), "r": (7.0, 20.0),
             "matrix": {"molinia_caerulea": 4.0, "carex_elata": 3.0},
             "drifts": ["filipendula_ulmaria", "eutrochium_maculatum", "lythrum_salicaria", "iris_sibirica", "sanguisorba_officinalis", "persicaria_firetail"],
             "edge": ["carex_elata"], "habitat": "moist"},
    "bog": {"name": "bog", "matrix": {"carex_elata": 3.0, "juncus_effusus": 2.0},
            "drifts": ["caltha_palustris", "mentha_aquatica", "juncus_effusus"], "edge": [], "habitat": "bog"},
    "hollow": {"name": "the hollow inside the piers", "matrix": {"moss_mix": 20.0, "carex_elata": 1.0},
               "drifts": ["dryopteris_filix_mas", "matteuccia_struthiopteris", "darmera_peltata", "rodgersia_podophylla", "carex_elata", "iris_pseudacorus", "nymphaea_alba", "moss_mix"],
               "edge": [], "habitat": "hollow"},
}
ZONE_IDS = {"south": 1, "east": 2, "north": 3, "west": 4, "bog": 5, "hollow": 6}


def zone_start(bearing_deg):
    """The inner radius of the garden zone a bearing falls in; inside it is the hollow."""
    b = (np.asarray(bearing_deg, float) + 180.0) % 360.0 - 180.0
    r = np.full(b.shape, 7.0)
    r = np.where((b >= -40) & (b < 40), 7.5, r)
    r = np.where((b >= 40) & (b < 150), 8.0, r)
    return r


def zone_of(site, f):
    """Which zone each point lies in (ZONE_IDS), 0 outside the garden."""
    b = np.degrees(f["bearing"])
    r = f["r"]
    z = np.zeros(r.shape, np.uint8)
    z = np.where((b >= -150) & (b < -40), ZONE_IDS["south"], z)
    z = np.where((b >= -40) & (b < 40), ZONE_IDS["east"], z)
    z = np.where((b >= 40) & (b < 150), ZONE_IDS["north"], z)
    z = np.where((b >= 150) | (b < -150), ZONE_IDS["west"], z)
    rmax = np.where(z == ZONE_IDS["north"], 22.0, 20.0)
    rmax = rmax + 2.0 * np.where(z == ZONE_IDS["north"], 0.0, 1.0) * 0.0
    z = np.where(r > land.GARDEN_R, 0, z)
    z = np.where(r < zone_start(b), ZONE_IDS["hollow"], z)
    z = np.where(f["bog_q"] < 1.0, ZONE_IDS["bog"], z)
    return z.astype(np.uint8)


# --- where a plant may go ------------------------------------------------------------------------------------------------

def _seats(site):
    """Circles that stand for seats and platforms: centre, radius."""
    out = [(site.sun, site.sun_r + 0.15)]
    out.append((site.hide["centre"], 1.35))
    out.append((site.north_bench["centre"], 1.1))
    return out


def clear(site, f, sid):
    """Where no plant of this species may stand: works, paths, water, pier feet."""
    edge = land.PATH_W / 2.0 + (EDGE_CLEAR if tall(sid) else 0.05)
    ok = f["d_path"] > edge
    ok &= np.where(np.isfinite(f["deck_out"]), f["deck_out"] > (EDGE_CLEAR if tall(sid) else 0.08), True)
    ok &= f["d_pier"] > 0.15 + CLEAR_PIER
    for centre, rad in _seats(site):
        ok &= np.hypot(f["x"] - centre[0], f["y"] - centre[1]) > rad + (EDGE_CLEAR if tall(sid) else 0.0)
    return ok


def habitat(site, f, sid):
    """Where this species grows, read from the ground."""
    h, form = f["h"], SPECIES[sid]["form"]
    above_pool = h > land.WL + 0.03
    in_bog_water = np.zeros(h.shape, bool)
    for q in site.bog_pools:
        in_bog_water |= (np.hypot(f["x"] - q["centre"][0], f["y"] - q["centre"][1]) < q["r"] * 1.05) & (h < q["level"])
    runnel_bed = f["d_runnel"] < site.runnel_hw(np.clip(f["t_runnel"] / site.runnel_main, 0, 1)) + 0.08
    dry_land = above_pool & ~in_bog_water & ~runnel_bed & (f["d_basin"] > 0.45)
    if form == "floating":
        return (h < land.WL - 0.25) & (f["s"] < -0.5)
    if sid == "iris_pseudacorus":
        return (f["w_shelf"] > 0.4) & (h < land.WL + 0.04) & (h > land.WL - 0.32) | ((f["s"] > -0.3) & (f["s"] < 0.6) & (h < land.WL + 0.15) & (h > land.WL - 0.2))
    if sid == "darmera_peltata":
        return dry_land & (f["d_runnel"] < 1.6) & (f["t_runnel"] < site.runnel_main + 0.02)
    if sid == "moss_mix":
        return dry_land & ((f["d_hum"] < 2.3) | (f["ridge_d"] < 1.4) | (f["d_runnel"] < 1.0) | ((f["s"] > 0) & (f["s"] < 0.9)))
    if sid in ("caltha_palustris", "mentha_aquatica", "juncus_effusus"):
        return ~in_bog_water & ((f["bog_q"] < 1.05) | (f["d_swale"] < 1.0))
    return dry_land


def allowed(site, f, sid):
    return clear(site, f, sid) & habitat(site, f, sid)


def fields_at(site, x, y):
    f = site.fields(x, y)
    f["x"], f["y"] = np.asarray(x, float), np.asarray(y, float)
    return f


# --- drifts ----------------------------------------------------------------------------------------------------------------

def _sector(c, b0, b1, r0, r1, step_deg=4.0):
    bs = np.arange(b0, b1 + 1e-6, step_deg)
    outer = [polar(c, b, r1) for b in bs]
    inner = [polar(c, b, r0) for b in bs[::-1]]
    return np.array(outer + inner)


def _star(seed, radii):
    a = np.linspace(0, 2 * np.pi, len(radii), endpoint=False)
    return seed + np.stack([np.cos(a), np.sin(a)], -1) * radii[:, None]


def _drift(site, i, seeds, axes, sid, zone_mask, rng, cap):
    """One drift: grown out from its seed until it meets a neighbour's ground, unsuitable ground, or its own length."""
    seed, t = seeds[i], axes[i]
    n_rays, step = 40, 0.1
    a_len, b_len = cap
    angles = np.linspace(0, 2 * np.pi, n_rays, endpoint=False)
    dirs = np.stack([np.cos(angles), np.sin(angles)], -1)
    rs = np.arange(step, a_len + step, step)
    P = seed[None, None, :] + dirs[:, None, :] * rs[None, :, None]
    x, y = P[..., 0], P[..., 1]
    f = fields_at(site, x, y)
    # nearest seed in a metric stretched along each seed's own axis, so the cells come out long and interlock
    best = np.full(x.shape, np.inf)
    owner = np.full(x.shape, -1)
    for j, (sj, tj) in enumerate(zip(seeds, axes)):
        vx, vy = x - sj[0], y - sj[1]
        along_, across = vx * tj[0] + vy * tj[1], -vx * tj[1] + vy * tj[0]
        d = np.hypot(along_ / 2.2, across) * (1.0 + 0.12 * land.ripple(x, y, 0.9, j * 1.7))
        better = d < best
        best, owner = np.where(better, d, best), np.where(better, j, owner)
    vx, vy = x - seed[0], y - seed[1]
    along_, across = vx * t[0] + vy * t[1], -vx * t[1] + vy * t[0]
    inside_cap = (along_ / a_len) ** 2 + (across / b_len) ** 2 <= 1.0
    ok = (owner == i) & inside_cap & allowed(site, f, sid) & zone_mask(f)
    radii = np.zeros(n_rays)
    for k in range(n_rays):
        bad = np.where(~ok[k])[0]
        radii[k] = rs[bad[0] - 1] if len(bad) and bad[0] > 0 else (0.0 if len(bad) else rs[-1])
    for _ in range(2):
        radii = 0.25 * np.roll(radii, 1) + 0.5 * radii + 0.25 * np.roll(radii, -1)
    radii *= 0.97 + 0.06 * rng.random(n_rays)
    poly = _star(seed, radii)
    return poly


def _poisson(rng, candidates, spacing, k):
    """Pick up to k points from candidates no closer than spacing."""
    order = rng.permutation(len(candidates))
    out = []
    for i in order:
        p = candidates[i]
        if all(np.hypot(*(p - q)) >= spacing for q in out):
            out.append(p)
            if len(out) >= k:
                break
    return np.array(out)


def _length(poly):
    d = poly[:, None, :] - poly[None, :, :]
    return float(np.sqrt((d ** 2).sum(-1)).max())


def _cluster_seeds(site, species, rng, pts, fz, seeds, sp_of, spacing=2.5):
    """Two groups of drifts per zone, each with one drift of every species, packed close so the drifts meet and interlock.
    Within a group the tallest species take the seeds furthest from a path."""
    far = fz["d_path"] - land.PATH_W / 2
    ok = np.ones(len(pts), bool)
    for sid in species:
        ok &= clear(site, fz, sid) & habitat(site, fz, sid)
    ok &= far > 1.0
    cand = pts[ok]
    farc = far[ok]
    centres = []
    for want_far in (True, False):
        pool = cand[(farc > 4.5)] if want_far else cand[(farc > 1.5) & (farc < 4.5)]
        if not len(pool):
            pool = cand
        for _ in range(200):
            q = pool[rng.integers(len(pool))]
            if all(np.hypot(*(q - c0)) > 9.0 for c0 in centres):
                centres.append(q)
                break
    by_height = sorted(species, key=lambda sid: SPECIES[sid]["height_m"][1])
    for c0 in centres:
        near = cand[np.hypot(cand[:, 0] - c0[0], cand[:, 1] - c0[1]) < 6.5]
        group = []
        for _ in range(400):
            if len(group) >= len(species) or not len(near):
                break
            q = near[rng.integers(len(near))]
            if all(np.hypot(*(q - g)) >= spacing for g in group + seeds):
                group.append(q)
        gf = fields_at(site, np.array([g[0] for g in group]), np.array([g[1] for g in group]))
        order = np.argsort(gf["d_path"])
        for rank, gi in enumerate(order):
            seeds.append(group[gi])
            sp_of.append(by_height[min(rank, len(by_height) - 1)])


def _habitat_seeds(site, zname, species, rng, pts, fz, seeds, sp_of, n):
    """Small places: each species twice where it can grow, the rest to whichever species fits."""
    # each species places two seeds where it can grow, then the rest go to whichever species suits the spot best
    for rnd in range(2):
        for sid in species:
            if len(seeds) >= n:
                break
            ok = allowed(site, fz, sid)
            far = fz["d_path"] - land.PATH_W / 2
            want = ok & (far > (2.0 if SPECIES[sid]["height_m"][1] > 1.0 else 0.4))
            if SPECIES[sid]["height_m"][1] <= 0.6:
                want &= far < 5.0
            if want.sum() < 5:
                want = ok
            cand = pts[want]
            if not len(cand):
                continue
            for _ in range(60):
                p = cand[rng.integers(len(cand))]
                if all(np.hypot(*(p - q)) > (0.9 if SPECIES[sid]["form"] == "floating" else 1.3) for q in seeds):
                    seeds.append(p)
                    sp_of.append(sid)
                    break
    extra = [sid for sid in species if sid not in ("nymphaea_alba", "iris_pseudacorus")]
    while len(seeds) < n:
        sid = extra[len(seeds) % len(extra)]
        cand = pts[allowed(site, fz, sid)]
        placed = False
        for _ in range(60):
            p = cand[rng.integers(len(cand))] if len(cand) else None
            if p is not None and all(np.hypot(*(p - q)) > 1.3 for q in seeds):
                seeds.append(p)
                sp_of.append(sid)
                placed = True
                break
        if not placed:
            break


def _zone_drifts(site, zname, zid, rng, grid, gf, gz):
    """Seeds for a zone's drifts, species chosen so tall ones stand back from the paths, each species at least twice."""
    spec = ZONES[zname]
    species = spec["drifts"]
    n = int(np.clip(2 * len(species), 7, 12)) if zname != "hollow" else 16
    in_zone = gz == zid
    zone_mask = (lambda f, zid=zid: zone_of(site, f) == zid)
    # candidate seed positions: in the zone and clear for the shortest species, so some are left for every species
    pts, fz = grid[in_zone], {k: v[in_zone] if isinstance(v, np.ndarray) and v.shape == gz.shape else v for k, v in gf.items()}
    seeds, sp_of = [], []
    if zname in ("bog", "hollow"):
        _habitat_seeds(site, zname, species, rng, pts, fz, seeds, sp_of, n)
    else:
        _cluster_seeds(site, species, rng, pts, fz, seeds, sp_of)
    seeds = np.array(seeds)
    # the long axis runs round the Bower (tangential) in the garden; along the ground's fall in the hollow, roughly
    axes = []
    for p in seeds:
        rad = (p - site.c) / np.linalg.norm(p - site.c)
        tang = np.array([-rad[1], rad[0]])
        a = math.radians(rng.normal(0, 25))
        axes.append(np.array([tang[0] * math.cos(a) - tang[1] * math.sin(a), tang[0] * math.sin(a) + tang[1] * math.cos(a)]))
    axes = np.array(axes)
    drifts = []
    small = zname in ("bog", "hollow")
    for i, sid in enumerate(sp_of):
        cap = (rng.uniform(1.0, 2.0), rng.uniform(0.6, 1.1)) if small else (rng.uniform(1.6, 3.5), rng.uniform(1.0, 1.9))
        if SPECIES[sid]["form"] == "floating":
            cap = (rng.uniform(0.8, 1.3), rng.uniform(0.5, 0.8))
        poly = _drift(site, i, seeds, axes, sid, zone_mask, rng, cap)
        area = polygon_area(poly)
        if area < 0.6:
            continue
        drifts.append({"species": sid, "plants_per_m2": per_m2(sid), "outline": np.round(poly, 3).tolist(),
                       "area_m2": round(area, 2), "length_m": round(_length(poly), 2)})
    # any species left with fewer than two drifts gets more, on ground no drift has taken
    for sid in species:
        tries = 0
        while sum(d["species"] == sid for d in drifts) < 2 and tries < 25:
            tries += 1
            free = allowed(site, fz, sid)
            for d in drifts:
                free &= ~inside_polygon(pts[:, 0], pts[:, 1], np.array(d["outline"]))
            cand = pts[free]
            if not len(cand):
                break
            p = cand[rng.integers(len(cand))]
            if min(np.hypot(*(seeds - p).T)) < 1.0:
                continue
            rad = (p - site.c) / np.linalg.norm(p - site.c)
            seeds = np.vstack([seeds, p])
            axes = np.vstack([axes, [-rad[1], rad[0]]])
            cap = (rng.uniform(1.0, 2.0), rng.uniform(0.6, 1.1)) if small else (rng.uniform(1.6, 3.5), rng.uniform(1.0, 1.9))
            poly = _drift(site, len(seeds) - 1, seeds, axes, sid, zone_mask, rng, cap)
            area = polygon_area(poly)
            if area >= 0.6:
                drifts.append({"species": sid, "plants_per_m2": per_m2(sid), "outline": np.round(poly, 3).tolist(),
                               "area_m2": round(area, 2), "length_m": round(_length(poly), 2)})
    return drifts


def _edges(site):
    """Every gravel edge low plants can line: the paths (both sides) and the sun circle's rim."""
    out = []
    for pname, path in site.paths.items():
        out.append((pname, path["points"], path["s"], land.PATH_W / 2, path["boardwalk"] > 0.01, (1, -1)))
    a = np.linspace(0, 2 * np.pi, 160)
    ring = site.sun + site.sun_r * np.stack([np.cos(a), np.sin(a)], -1)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(ring, axis=0).T))])
    out.append(("sun_circle", ring[::-1], s, 0.0, np.zeros(len(ring), bool), (1,)))
    return out


def _edge_strips(site, zname, zid, rng):
    """Low plants along the gravel edges, in strips 2.5 to 5 m long, alternating species and sides."""
    strips = []
    species = ZONES[zname]["edge"]
    if not species:
        return strips
    k = 0
    for pname, pts, s, half, wet, sides in _edges(site):
        f = fields_at(site, pts[:, 0], pts[:, 1])
        inz = zone_of(site, f) == zid
        for side in sides:
            pos = rng.uniform(0, 2.0)
            while pos < s[-1] - 2.0:
                L = rng.uniform(2.2, 4.2)
                sel = (s >= pos) & (s <= pos + L)
                if sel.sum() > 4 and inz[sel].mean() > 0.95 and not wet[sel].any():
                    sid = species[k % len(species)]
                    width = 0.3 if SPECIES[sid]["height_m"][1] < 0.1 else rng.uniform(0.45, 0.7)
                    q = pts[sel]
                    d = np.gradient(q, axis=0)
                    d /= np.linalg.norm(d, axis=1)[:, None]
                    nrm = np.stack([d[:, 1], -d[:, 0]], -1) * side
                    e0 = half + 0.03
                    taper = np.sin(np.linspace(0, np.pi, len(q))) ** 0.35
                    inner = q + nrm * e0
                    outer = q + nrm * (e0 + width * taper[:, None])
                    poly = np.vstack([inner, outer[::-1]])
                    ff = fields_at(site, poly[:, 0], poly[:, 1])
                    if habitat(site, ff, sid).mean() > 0.85 and (ff["d_pier"] > 0.65).all() and (ff["d_path"] > land.PATH_W / 2 - 0.05).all():
                        strips.append({"species": sid, "plants_per_m2": per_m2(sid), "outline": np.round(poly, 3).tolist(),
                                       "area_m2": round(polygon_area(poly), 2), "length_m": round(L, 2), "edge_of": pname})
                        k += 1
                pos += L + rng.uniform(0.6, 1.8)
    return strips


def _bog_outline(site, n=64):
    out = []
    for a in np.linspace(0, 2 * np.pi, n, endpoint=False):
        d = np.array([math.cos(a), math.sin(a)])
        rs = np.linspace(0.1, 8.0, 160)
        q = site.bog_q(site.bog[0] + d[0] * rs, site.bog[1] + d[1] * rs)
        r = rs[np.argmax(q >= 1.0)]
        out.append(site.bog + d * r)
    return np.array(out)


def _specimens(site, rng):
    """The woodland edge's trees and shrubs, and their places."""
    c = site.c
    trees = []
    plan = [("betula_pendula", 5), ("amelanchier_lamarckii", 4), ("alnus_glutinosa", 2)]
    taken = []

    def place(sid, b_range, r_range, spacing, tries=400):
        for _ in range(tries):
            b, r = rng.uniform(*b_range), rng.uniform(*r_range)
            p = polar(c, b, r)
            f = fields_at(site, np.array([p[0]]), np.array([p[1]]))
            if f["d_path"][0] < land.PATH_W / 2 + 1.6 or f["d_pier"][0] < 2.0:
                continue
            if any(np.hypot(*(p - q)) < max(spacing, sp) for q, sp in taken):
                continue
            taken.append((p, spacing))
            return p
        return None

    for sid, n in plan:
        for _ in range(n):
            b_range = (128, 152) if sid == "alnus_glutinosa" else (44, 146)
            p = place(sid, b_range, (12.0, 21.0), 3.4)
            if p is not None:
                hmin, hmax = SPECIES[sid]["height_m"]
                trees.append({"species": sid, "position_m": np.round(p, 3).tolist(), "height_m": round(rng.uniform(5.0, 8.0) if sid != "amelanchier_lamarckii" else rng.uniform(5.0, 6.5), 2),
                              "stems": int(rng.integers(3, 6)), "facing_deg": round(rng.uniform(0, 360), 1)})
    shrubs = []
    for sid, n, r_range in (("hamamelis_intermedia", 2, (11.6, 13.0)), ("viburnum_opulus", 3, (10.5, 18.0)), ("corylus_avellana", 3, (13.0, 20.0))):
        for _ in range(n):
            p = place(sid, (46, 146), r_range, 2.6)
            if p is not None:
                hmin, hmax = SPECIES[sid]["height_m"]
                shrubs.append({"species": sid, "position_m": np.round(p, 3).tolist(), "height_m": round(rng.uniform(hmin, hmax), 2), "facing_deg": round(rng.uniform(0, 360), 1)})
    return trees, shrubs


def plan(site, seed=SEED):
    """planting.json: species, zones with matrix and drifts, specimens, climbers."""
    rng = np.random.default_rng(seed)
    c = site.c
    g = 0.5
    xs = np.arange(c[0] - 23, c[0] + 23 + 1e-6, g)
    X, Y = np.meshgrid(xs, xs + (c[1] - c[0]))
    gf = fields_at(site, X, Y)
    gz = zone_of(site, gf)
    grid = np.stack([X, Y], -1)
    zones = {}
    for zname, spec in ZONES.items():
        zid = ZONE_IDS[zname]
        if zname == "bog":
            outline = _bog_outline(site)
        elif zname == "hollow":
            bs = np.arange(-180, 180, 4.0)
            outline = np.array([polar(c, b, float(zone_start(np.array([b]))[0])) for b in bs])
        else:
            b0, b1 = spec["bearings"]
            r1 = spec["r"][1]
            outline = _sector(c, b0, b1, float(zone_start(np.array([(b0 + b1) / 2]))[0]), land.GARDEN_R)
        drifts = _zone_drifts(site, zname, zid, rng, grid, gf, gz)
        drifts += _edge_strips(site, zname, zid, rng)
        zones[zname] = {
            "id": zid, "name": spec["name"], "outline": np.round(outline, 3).tolist(),
            "bearings_deg": list(spec["bearings"]) if "bearings" in spec else None,
            "r_m": list(spec["r"]) if "r" in spec else None,
            "matrix": [{"species": sid, "plants_per_m2": d} for sid, d in spec["matrix"].items()],
            "edge_rule": f"nothing taller than {EDGE_TALL} m within {EDGE_CLEAR} m of a path edge; "
                         + (f"along the edges: {', '.join(spec['edge'])}" if spec["edge"] else "the matrix runs to the edge only where it is low"),
            "drifts": drifts,
        }
    trees, shrubs = _specimens(site, rng)
    zones["north"]["specimens"] = {"trees": trees, "shrubs": shrubs}
    # the woodland's shade plants run in under the lattice toward the seep: two hollow drifts of fern and Luzula on the north side
    climbers = [{"pier": pid, "position_m": np.round(site.piers[pid], 3).tolist(), "species_id": CLIMBERS[pid],
                 "library": "Horti-code-ture/species/" + CLIMBERS[pid]} for pid in sorted(site.piers)]
    used = sorted({d["species"] for z in zones.values() for d in z["drifts"]} | {m["species"] for z in zones.values() for m in z["matrix"]}
                  | {t["species"] for t in trees + shrubs})
    return {
        "about": "The planting of the garden around the Bower's hollow, as data for growing the plants elsewhere (three.js). "
                 "Drift outlines are polygons in metres, in the building's plan coordinates; densities are plants per square metre. "
                 "Every species number is " + BASIS + ".",
        "seed": seed,
        "c": np.round(c, 3).tolist(),
        "rules": {"pier_clear_m": CLEAR_PIER, "path_edge_clear_m": EDGE_CLEAR, "path_edge_tall_m": EDGE_TALL,
                  "matrix": "fills each zone's outline outside its drifts, paths, water and seats",
                  "positions": "not listed plant by plant: scatter within each outline at its density"},
        "species": {sid: SPECIES[sid] for sid in used},
        "zones": zones,
        "climbers": climbers,
    }


def check(planting):
    """Each species in at least two drifts; drift lengths; counts."""
    count, lengths = {}, []
    for z in planting["zones"].values():
        for d in z["drifts"]:
            count[d["species"]] = count.get(d["species"], 0) + 1
            lengths.append(d["length_m"])
    lonely = {k: v for k, v in count.items() if v < 2}
    want = {sid for z in ZONES.values() for sid in z["drifts"] + z["edge"]}
    missing = sorted(want - set(count))
    return count, lonely, missing, (min(lengths), max(lengths))


# --- senses ----------------------------------------------------------------------------------------------------------------

def _centroid(poly):
    p = np.asarray(poly)
    return p.mean(axis=0)


def senses(site, planting):
    out = []

    def add(kind, what, pos, radius, months, tod, source, note):
        z = site.h1(float(pos[0]), float(pos[1]))
        out.append({"kind": kind, "what": what, "position_m": [round(float(pos[0]), 3), round(float(pos[1]), 3), round(z + 0.3, 3)],
                    "radius_m": radius, "months": months, "time_of_day": tod, "source": source, "note": note})

    allyear = list(range(1, 13))
    add("sound", "seep_trickle", site.basin, 4.0, allyear, "all day", "water off the seep's lip into the basin", "a thin fall of about 0.25 m; steady, quiet, louder after rain")
    for k, t in enumerate(site.runnel_steps):
        p, _ = land.along(site.runnel, t * site.runnel_main)
        add("sound", "runnel_step", p, 2.5, allyear, "all day", f"water over the stones of step {k + 1}", "a small chatter over a 5 to 8 cm drop")
    add("sound", "overflow", land.along(site.overflow, 0.35)[0], 3.0, allyear, "all day, louder after rain", "the pool's overflow through bay B8", "a low gurgle when the pool is full")
    add("sound", "frogs", site.bog, 12.0, [3, 4, 5, 6], "evening and night", "common frogs and toads in the bog pools", "spawning chorus in early spring")
    add("sound", "reeds_and_rushes", site.bog + site.bog_axis * 1.5, 5.0, allyear, "when windy", "Juncus and Carex in the bog", "dry rattle in winter")
    east = planting["zones"]["east"]
    for k, b in enumerate((-28, -6, 16, 32)):
        add("sound", "wind_in_tall_grass", polar(site.c, b, 15.0), 6.0, [7, 8, 9, 10, 11, 12, 1, 2], "when windy", "Molinia, Panicum and Calamagrostis", "a long hiss that moves across the zone; strongest from late summer through winter")
    for z in planting["zones"].values():
        for d in z["drifts"]:
            if d["species"] in ("calamintha_nepeta", "agastache_blue_fortune", "monarda_scorpion"):
                add("sound", "bees", _centroid(d["outline"]), 2.5, SPECIES[d["species"]]["flowering_months"], "sunny days, midday", f"bees on {SPECIES[d['species']]['common']}", "a steady hum close to the flowers")
    north = planting["zones"]["north"]["specimens"]
    for t in north["shrubs"][:3]:
        add("sound", "birds", t["position_m"], 8.0, allyear, "dawn and evening", f"wrens, robins, blackbirds in the {SPECIES[t['species']]['common']}", "song in spring, alarm calls when walked past")
    for t in north["trees"]:
        if t["species"] == "betula_pendula":
            add("sound", "quaking_birch_leaves", t["position_m"], 5.0, [5, 6, 7, 8, 9, 10], "when breezy", "silver birch leaves", "a soft patter even in light wind")
    for name, path in site.paths.items():
        mid = path["points"][len(path["points"]) // 2]
        add("sound", "gravel_underfoot", mid, 1.0, allyear, "when walked", f"bound gravel on the {name} path", "property of the path surface: crunch under each step")
        if path["boardwalk"].any():
            i = int(np.where(path["boardwalk"] > 0.99)[0][len(np.where(path["boardwalk"] > 0.99)[0]) // 2])
            add("sound", "boardwalk_knock", path["points"][i], 1.0, allyear, "when walked", f"timber boardwalk on the {name} path", "property of the path surface: hollow knock of boards over wet ground")
    p, n, hi, ho, z = site.deck_frame(site.s_swell)
    add("sound", "boardwalk_knock", p, 1.0, allyear, "when walked", "the deck by the pool", "property of the deck surface: hollow knock of boards over water")
    # scents
    for z in planting["zones"].values():
        for d in z["drifts"]:
            sc = SPECIES[d["species"]]["scent"]
            if sc and d["species"] != "moss_mix":
                tod = "dusk" if "dusk" in sc else ("when brushed or trodden" if ("brushed" in sc or "trodden" in sc or "stepped" in sc or "crushed" in sc) else "warm days")
                add("scent", d["species"], _centroid(d["outline"]), 3.0, SPECIES[d["species"]]["flowering_months"] or allyear, tod, SPECIES[d["species"]]["common"], sc)
        for m in z["matrix"]:
            sc = SPECIES[m["species"]]["scent"]
            if sc and m["species"] == "sporobolus_heterolepis":
                for b in (-130, -95, -60):
                    add("scent", m["species"], polar(site.c, b, 13.0), 6.0, SPECIES[m["species"]]["flowering_months"], "warm afternoons", SPECIES[m["species"]]["common"], sc)
    for t in north["shrubs"]:
        if SPECIES[t["species"]]["scent"]:
            add("scent", t["species"], t["position_m"], 6.0, SPECIES[t["species"]]["flowering_months"], "mild winter days", SPECIES[t["species"]]["common"], SPECIES[t["species"]]["scent"])
    for cl in planting["climbers"]:
        if cl["species_id"] in CLIMBER_SCENT:
            note, months = CLIMBER_SCENT[cl["species_id"]]
            add("scent", cl["species_id"].replace("-", "_"), cl["position_m"], 4.0, months, "dusk" if "dusk" in note else "warm days", f"climber on pier {cl['pier']}", note + " (provisional)")
    add("scent", "damp_moss", site.basin, 3.0, allyear, "all day, strongest after rain", "moss on the seep's rocks", "cool, green, earthy")
    add("scent", "wet_earth", site.bog, 6.0, allyear, "after rain and on warm evenings", "the bog's peat and mud", "earthy, a little sulphur in late summer")
    for e in out:
        pass
    counts = {}
    for e in out:
        key = (e["kind"], e["what"])
        counts[key] = counts.get(key, 0) + 1
        e["name"] = f"SENSE_{e['kind']}_{e['what']}_{counts[key]:02d}"
    return {"about": "What can be heard and smelt in the garden, as points with a reach. Positions in metres; months 1 to 12. "
                     "Every entry is " + BASIS + ".", "senses": out}
