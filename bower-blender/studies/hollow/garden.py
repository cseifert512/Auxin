"""The garden around the hollow, as data: species, zones, every plant, specimens, climbers, and what can be heard and smelt.

Pure Python and numpy, no Blender. `hollow.py` calls `plan(site)` and `senses(site, planting)` and writes the results to
planting.json and senses.json; Blender draws exactly the plants listed there, and so can the web scene.

The planting is a community, not blocks: every square metre holds several species, drawn from a blended matrix, the
structure perennials' overlapping group fields (sized by each species' sociability), a scatter of tall see-through plants
that recur through the whole garden, strays outside their groups, and a feathered band of scented low plants along the
paths. Every plant number here is provisional, from general horticultural descriptions, and unchecked.
"""

import math

import numpy as np

import land
from land import polar, smooth, inside_polygon, polygon_area

SEED = 20261207
BASIS = "provisional, from general horticultural descriptions, unchecked"
CLEAR_PIER = 0.5  # nothing within this of a pier's foot (measured from its centre plus 0.15 for the pier itself)
EDGE_CLEAR = 0.4  # nothing over EDGE_TALL within this of a path's edge
EDGE_TALL = 0.6  # ankle to knee: sage and betony may spill over the gravel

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
    # scatter: tall, see-through accents through the whole garden
    ("verbena_bonariensis", "Verbena bonariensis", "purpletop vervain", "screen", (1.2, 1.6), 0.4, ("#8a5ab8", "#5a4a3a", "#3a3028"), [7, 8, 9, 10], "faint honey", None, ["butterflies", "bees"]),
    ("digitalis_ferruginea", "Digitalis ferruginea", "rusty foxglove", "spire", (1.1, 1.5), 0.4, ("#b8783a", "#6a5032", "#3c3026"), [6, 7, 8], None, None, ["bumblebees"]),
    ("thalictrum_elin", "Thalictrum 'Elin'", "meadow rue", "screen", (1.8, 2.4), 0.6, ("#c8b0d8", "#7a6a48", "#4a3e30"), [6, 7, 8], None, "fine stems tick in wind", ["hoverflies"]),
    ("moss_mix", "Bryophyta, mixed (Thuidium, Polytrichum, Plagiomnium)", "moss", "groundcover", (0.01, 0.06), 0.3, ("#5a8a2a", "#5a8a2a", "#4a7a2a"), [], "damp moss, all year", None, ["water bears", "springtails"]),
]

CLIMBERS = {"P1": "rosa-the-generous-gardener", "P2": "wisteria-sinensis", "P3": "lonicera-periclymenum-graham-thomas", "P4": "lonicera-periclymenum-graham-thomas",
            "P5": "clematis-viticella-etoile-violette", "P6": "hydrangea-anomala-subsp-petiolaris", "P7": "hydrangea-anomala-subsp-petiolaris", "P8": "wisteria-sinensis"}
HIDE_CLIMBERS = ("lonicera-periclymenum-graham-thomas", "clematis-viticella-etoile-violette")  # the hide's feet: by the boardwalk, and at the far tip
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

# how a species keeps company (Hansen and Stahl): 1 singly, 2 small groups of 3-5, 3 loose groups of 8-15, 4 patches 2-5 m long
SOCIABILITY = {
    "sesleria_autumnalis": 4, "sporobolus_heterolepis": 3, "echinacea_pallida": 2, "salvia_caradonna": 3, "stachys_hummelo": 3, "eryngium_yuccifolium": 1,
    "agastache_blue_fortune": 2, "allium_summer_beauty": 2, "calamintha_nepeta": 3, "thymus_serpyllum": 4,
    "molinia_transparent": 1, "panicum_shenandoah": 3, "calamagrostis_karl_foerster": 3, "veronicastrum_fascination": 2, "helenium_moerheim_beauty": 3,
    "monarda_scorpion": 3, "phlox_paniculata": 2, "sanguisorba_red_thunder": 2,
    "hakonechloa_macra": 4, "luzula_sylvatica": 4, "actaea_simplex": 2, "epimedium_rubrum": 4, "astrantia_major": 3, "geranium_rozanne": 3,
    "dryopteris_filix_mas": 2, "matteuccia_struthiopteris": 4,
    "molinia_caerulea": 3, "carex_elata": 3, "filipendula_ulmaria": 3, "eutrochium_maculatum": 1, "lythrum_salicaria": 2, "iris_sibirica": 3,
    "sanguisorba_officinalis": 2, "persicaria_firetail": 2, "caltha_palustris": 3, "mentha_aquatica": 4, "juncus_effusus": 3,
    "darmera_peltata": 3, "rodgersia_podophylla": 2, "iris_pseudacorus": 3, "nymphaea_alba": 3,
    "verbena_bonariensis": 1, "digitalis_ferruginea": 1, "thalictrum_elin": 1, "moss_mix": 4,
}


def tall(sid):
    return SPECIES[sid]["height_m"][1] > EDGE_TALL


def per_m2(sid):
    """A planting density from the spread, rounded; the matrix grasses are planted closer."""
    return round(1.0 / SPECIES[sid]["spread_m"] ** 2, 1)


# --- zones -----------------------------------------------------------------------------------------------------------------
# bearings anticlockwise from +X about c; r from c

ZONES = {
    "south": {"name": "scented low meadow", "bearings": (-150, -40),
              "matrix": {"sesleria_autumnalis": 0.45, "sporobolus_heterolepis": 0.35, "calamintha_nepeta": 0.2},
              "structure": ["echinacea_pallida", "salvia_caradonna", "stachys_hummelo", "agastache_blue_fortune", "allium_summer_beauty"],
              "edge": ["thymus_serpyllum", "calamintha_nepeta"]},
    "east": {"name": "tall grasses", "bearings": (-40, 40),
             "matrix": {"molinia_transparent": 0.4, "panicum_shenandoah": 0.4, "sesleria_autumnalis": 0.2},
             "structure": ["calamagrostis_karl_foerster", "veronicastrum_fascination", "helenium_moerheim_beauty", "monarda_scorpion", "phlox_paniculata", "sanguisorba_red_thunder"],
             "edge": []},
    "north": {"name": "woodland edge", "bearings": (40, 150),
              "matrix": {"hakonechloa_macra": 0.4, "luzula_sylvatica": 0.4, "epimedium_rubrum": 0.2},
              "structure": ["actaea_simplex", "astrantia_major", "geranium_rozanne", "dryopteris_filix_mas", "matteuccia_struthiopteris"],
              "edge": []},
    "west": {"name": "wet meadow", "bearings": (150, 210),
             "matrix": {"molinia_caerulea": 0.45, "carex_elata": 0.35, "mentha_aquatica": 0.2},
             "structure": ["filipendula_ulmaria", "eutrochium_maculatum", "lythrum_salicaria", "iris_sibirica", "sanguisorba_officinalis", "persicaria_firetail"],
             "edge": []},
    "bog": {"name": "bog", "matrix": {"carex_elata": 0.45, "juncus_effusus": 0.35, "mentha_aquatica": 0.2},
            "structure": ["caltha_palustris", "iris_pseudacorus", "filipendula_ulmaria", "lythrum_salicaria"], "edge": []},
    "hollow": {"name": "the hollow inside the piers", "matrix": {"carex_elata": 0.4, "luzula_sylvatica": 0.35, "epimedium_rubrum": 0.25},
               "structure": ["dryopteris_filix_mas", "matteuccia_struthiopteris", "darmera_peltata", "rodgersia_podophylla", "iris_pseudacorus", "astrantia_major", "nymphaea_alba"],
               "edge": []},
}
LAYER = {}
for _z in ZONES.values():
    for _s in _z["structure"] + _z["edge"]:
        LAYER.setdefault(_s, "structure")
for _s in ["molinia_transparent", "sanguisorba_red_thunder", "sanguisorba_officinalis", "eryngium_yuccifolium", "allium_summer_beauty", "verbena_bonariensis", "digitalis_ferruginea", "thalictrum_elin"]:
    LAYER.setdefault(_s, "scatter")
for _z in ZONES.values():
    for _s in _z["matrix"]:
        LAYER[_s] = "matrix"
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
    z = np.where(f["d_bound"] < 0, 0, z)  # outside the garden: beyond GARDEN_R, or the boundary polygon
    z = np.where(r < zone_start(b), ZONE_IDS["hollow"], z)
    z = np.where(f["bog_q"] < 1.0, ZONE_IDS["bog"], z)
    return z.astype(np.uint8)


# --- where a plant may go ------------------------------------------------------------------------------------------------

def _seats(site):
    """Circles that stand for the timber forms off the paths: every seat ribbon with the ribs of its back, the planting
    coming right up to them on the berm behind; and the hide's leaf: centre, radius."""
    out = []
    for name, sp in site.seat_specs.items():
        if name == "deck_wave":
            continue
        k = max(int(0.25 / max(float(sp["s"][1] - sp["s"][0]), 1e-3)), 1)
        fr = sp.get("front", -np.asarray(sp["back"]))
        for i in range(0, len(sp["s"]), k):
            b = -float(fr[i])  # the back's (or the berm's) side, 0 at a backless crossover
            out.append((sp["line"][i] + sp["across"][i] * 0.05 * b, land.SEAT_W / 2 + 0.15))
    leaf = site.hide["outline"]
    for q in leaf[::4]:
        out.append((q, 0.35))
    out.append((leaf.mean(axis=0), 1.2))
    return out


def island(f):
    """The pointed islands between channels that part or meet: planted low."""
    return (f["d_edge"] > 0) & (f["d_edge"] + f["d_edge2"] < 3.0)


def clear(site, f, sid):
    """Where no plant of this species may stand: works, paths, water, pier feet; nothing tall on an island."""
    edge = land.PATH_W / 2.0 + (EDGE_CLEAR if tall(sid) else 0.05)
    ok = f["d_path"] > edge
    ok &= np.where(np.isfinite(f["deck_out"]), f["deck_out"] > (EDGE_CLEAR if tall(sid) else 0.08), True)
    ok &= f["d_pier"] > 0.15 + CLEAR_PIER
    if tall(sid):
        ok &= ~island(f)
    for centre, rad in _seats(site):
        ok &= np.hypot(f["x"] - centre[0], f["y"] - centre[1]) > rad + (EDGE_CLEAR if tall(sid) else 0.0)
    return ok


def habitat(site, f, sid):
    """Where this species grows, read from the ground."""
    h, form = f["h"], SPECIES[sid]["form"]
    above_pool = (h > land.WL + 0.03) | (f["s"] > 2.5)  # the pool's level only matters near the pool
    in_bog_water = np.zeros(h.shape, bool)
    for q in site.bog_pools:
        in_bog_water |= (np.hypot(f["x"] - q["centre"][0], f["y"] - q["centre"][1]) < q["r"] * 1.05) & (h < q["level"])
    runnel_bed = f["d_runnel"] < site.runnel_hw(np.clip(f["t_runnel"] / site.runnel_main, 0, 1)) + 0.08
    dry_land = above_pool & ~in_bog_water & ~runnel_bed & (f["d_basin"] > 0.45)
    if form == "floating":
        return (h < land.WL - 0.25) & (f["s"] < -0.5)
    if sid == "iris_pseudacorus":
        return (f["w_shelf"] > 0.4) & (f["s"] < 1.0) & (h < land.WL + 0.04) & (h > land.WL - 0.32) | ((f["s"] > -0.3) & (f["s"] < 0.6) & (h < land.WL + 0.15) & (h > land.WL - 0.2))
    if sid == "darmera_peltata":
        return dry_land & (f["d_runnel"] < 1.6) & (f["t_runnel"] < site.runnel_main + 0.02)
    if sid == "moss_mix":
        return dry_land & ((f["d_hum"] < 2.3) | (f["ridge_d"] < 1.4) | (f["d_runnel"] < 1.0) | ((f["s"] > 0) & (f["s"] < 0.9)))
    if sid == "caltha_palustris":
        return ~in_bog_water & (f["bog_q"] < 1.05)
    if sid == "juncus_effusus":
        return ~in_bog_water & ((f["bog_q"] < 1.05) | (f["d_swale"] < 1.0))
    if sid == "mentha_aquatica":
        b = np.degrees(f["bearing"])
        return ~in_bog_water & above_pool & ((f["bog_q"] < 1.1) | (f["d_swale"] < 2.5) | (((b > 140) | (b < -140)) & (f["r"] > 6.5)))
    return dry_land


def allowed(site, f, sid):
    return clear(site, f, sid) & habitat(site, f, sid)


def fields_at(site, x, y):
    f = site.fields(x, y)
    f["x"], f["y"] = np.asarray(x, float), np.asarray(y, float)
    return f


def _sector(c, b0, b1, r0, r1, step_deg=4.0):
    """A zone's outline: bearings b0..b1 between r0 and r1 (a number, or a function of the bearing: the garden's edge)."""
    bs = np.arange(b0, b1 + 1e-6, step_deg)
    outer = [polar(c, b, r1(b) if callable(r1) else r1) for b in bs]
    inner = [polar(c, b, r0) for b in bs[::-1]]
    return np.array(outer + inner)


# --- the planting: communities, not blocks -----------------------------------------------------------------------------
#
# Every square metre holds several species. Candidate sites are spread over the planted ground at about 7.7 per m²; at each
# site a layer is drawn (scatter about 7%, structure about a third where the structure fields are strong, matrix the rest)
# and then a species within it, by weighted chance from what the ground there carries:
#   matrix     the zone's three matrix species, their shares drifting on a slow noise, cross-faded between zones
#   structure  each perennial's presence field: soft clump kernels sized by its sociability, stretched along the flow round
#              the Bower, repeated across its zone, plus small stray kernels up to three group radii out (self-seeding)
#   scatter    a few tall see-through and accent plants at a steady low rate through every zone
#   edge band  the scented low plants, densest within 0.6 m of a path's edge, thinning out by 2 m, mixed with the matrix
# Big plants then push away smaller neighbours closer than about 0.38 of their spread.

SCATTER = ["molinia_transparent", "sanguisorba_red_thunder", "sanguisorba_officinalis", "eryngium_yuccifolium", "allium_summer_beauty",
           "verbena_bonariensis", "digitalis_ferruginea", "thalictrum_elin"]
LAYER_CODES = {"matrix": 0, "structure": 1, "scatter": 2, "stray": 3, "edge band": 4}
SPACING = 0.36  # candidate sites: about 7.7 per m²
BLEND = 1.75  # half-width of the band over which neighbouring zones cross-fade
P_SCATTER, P_STRUCTURE = 0.07, 0.33
# group sizes by sociability (Hansen and Stahl): radius along the flow, across it, groups per species in a zone
SOC_GROUPS = {1: (0.35, 0.35, (6, 9)), 2: (0.6, 0.5, (4, 6)), 3: (1.2, 0.8, (3, 5)), 4: (2.0, 0.95, (3, 4))}


def deadwood(site):
    """Where the stump (with its branch pile) and the log in the bog lie: their first places, moved to the nearest spot
    at least a metre clear of every path and the deck if a path now runs there."""
    first = {"stump": site.piers["P3"] + np.array([-1.0, 0.85]),
             "log": site.bog + site.bog_axis * 0.3 + np.array([-site.bog_axis[1], site.bog_axis[0]]) * 1.6}
    out = {}
    for name, p in first.items():
        rings = [(0.0, 0.0)] + [(r, a) for r in np.arange(0.4, 4.01, 0.4) for a in np.arange(0, 360, 20)]
        q = np.array([p + r * np.array([math.cos(math.radians(a)), math.sin(math.radians(a))]) for r, a in rings])
        f = site.fields(q[:, 0], q[:, 1])
        ok = (f["d_path"] - land.PATH_W / 2 > 1.4) & np.where(np.isfinite(f["deck_out"]), f["deck_out"] > 1.2, True) & (f["h"] > land.WL + 0.1)
        out[name] = q[int(np.argmax(ok))] if ok.any() else p
    return out


def works(site):
    """Discs kept free of plants: the seep's face and lip, the sitting boulder, the stepping stones, the dead wood.
    The positions are the site's own (hollow.py places the things there)."""
    out = []
    out.append((site.seat, 0.65))
    out.append((site.basin - site.to_c * 0.42, 0.4))
    for q, size, _ in site.stones:
        out.append((q, size * 0.5 + 0.12))
    pc = site.pc
    bank_end, water_end = pc + np.array([-2.4, -0.4]), pc + np.array([-0.7, -0.05])
    dd = water_end - bank_end
    out += [(bank_end, 0.5), ((bank_end + water_end) / 2, 0.45), (bank_end - dd / np.linalg.norm(dd) * 0.35, 0.7)]
    dw = deadwood(site)
    sp = dw["stump"]
    out += [(sp, 0.5), (sp + np.array([0.75, -0.45]), 0.65)]
    out.append((dw["log"], 1.0))
    return out


def zone_weights(site, f):
    """Each zone's weight at each point, cross-faded over BLEND either side of every boundary; they sum to 1 in the garden."""
    b = np.degrees(f["bearing"])
    r = np.maximum(f["r"], 0.5)
    w = {}
    for zn in ("south", "east", "north", "west"):
        b0, b1 = ZONES[zn]["bearings"]
        mid, half = (b0 + b1) / 2, (b1 - b0) / 2
        off = (b - mid + 180) % 360 - 180
        inside_m = np.radians(half - np.abs(off)) * r
        w[zn] = smooth(-BLEND, BLEND, inside_m)
    hol = 1 - smooth(-BLEND, BLEND, r - zone_start(b))
    bog = 1 - smooth(0.85, 1.25, f["bog_q"])
    for zn in ("south", "east", "north", "west"):
        w[zn] = w[zn] * (1 - hol) * (1 - bog)
    w["hollow"] = hol * (1 - bog)
    w["bog"] = bog
    return w


def flow_dir(site, p):
    """The flow a group is stretched along: round the Bower in the garden, round the pool in the hollow."""
    centre = site.pc if np.hypot(*(p - site.c)) < 6.5 else site.c
    rad = (p - centre) / max(np.linalg.norm(p - centre), 1e-6)
    return np.array([-rad[1], rad[0]])


def _kernel(x, y, g):
    t = np.array([math.cos(math.radians(g["direction_deg"])), math.sin(math.radians(g["direction_deg"]))])
    vx, vy = x - g["centre"][0], y - g["centre"][1]
    a = (vx * t[0] + vy * t[1]) / g["radius_along_m"]
    c = (-vx * t[1] + vy * t[0]) / g["radius_across_m"]
    return np.exp(-0.9 * (a * a + c * c))


def _groups(site, rng, pts, fz, wz, zn, sid, run=None):
    """Clump centres for one species in one zone, and their strays."""
    soc = SOCIABILITY[sid]
    ra, rc, (n0, n1) = SOC_GROUPS[soc]
    ok = allowed(site, fz, sid) & (wz > 0.6)
    if SPECIES[sid]["height_m"][1] > 1.0:  # taller kinds lean away from the paths, loosely
        ok &= (fz["d_path"] - land.PATH_W / 2) > rng.uniform(0.4, 1.4)
    cand = pts[ok]
    out = []
    if not len(cand):
        return out
    n = int(rng.integers(n0, n1 + 1))
    centres = []
    if run is not None:
        centres = list(run)
    for _ in range(300):
        if len(centres) >= n:
            break
        q = cand[rng.integers(len(cand))]
        if all(np.hypot(*(q - c0)) > 2.2 * ra + 1.2 for c0 in centres):
            centres.append(q)
    for q in centres:
        t = flow_dir(site, q)
        ang = math.degrees(math.atan2(t[1], t[0])) + rng.normal(0, 18)
        s = rng.uniform(0.8, 1.25)
        g = {"zone": zn, "kind": "group", "centre": np.round(q, 3).tolist(), "radius_along_m": round(ra * s, 2), "radius_across_m": round(rc * s, 2), "direction_deg": round(ang, 1)}
        out.append(g)
        for _ in range(int(rng.integers(1, 3))):  # strays: self-sown, up to three group radii out
            a = rng.uniform(0, 2 * np.pi)
            dist = rng.uniform(1.2, 3.0) * ra * s
            p = np.asarray(q) + dist * np.array([math.cos(a), math.sin(a)])
            out.append({"zone": zn, "kind": "stray", "centre": np.round(p, 3).tolist(), "radius_along_m": 0.3, "radius_across_m": 0.3, "direction_deg": 0.0})
    return out


def _candidates(site, rng):
    c = site.c
    if site.boundary is None:
        R = land.GARDEN_R
        xs = np.arange(c[0] - R, c[0] + R, SPACING)
        ys = np.arange(c[1] - R, c[1] + R, SPACING)
    else:
        lo, hi = site.boundary.min(0), site.boundary.max(0)
        xs = np.arange(lo[0], hi[0], SPACING)
        ys = np.arange(lo[1], hi[1], SPACING)
    X, Y = np.meshgrid(xs, ys)
    x = X.ravel() + rng.uniform(-0.42, 0.42, X.size) * SPACING
    y = Y.ravel() + rng.uniform(-0.42, 0.42, Y.size) * SPACING
    keep = site.garden_edge(x, y) >= 0
    return x[keep], y[keep]


def _woodland_run(site):
    """Ferns and masterwort in from the woodland edge under the lattice toward the seep, as one run of groups."""
    line = np.array([polar(site.c, 100, 14.0), polar(site.c, 108, 10.5), polar(site.c, 116, 7.5), site.hummock + site.lat * 1.6 + site.to_c * 0.6])
    return [land.along(line, t)[0] for t in np.linspace(0, 1, 7)]


# --- the walk band: a path cut through planting ---------------------------------------------------------------------------
#
# Along every path, place and the deck, 0 to BAND_W from the gravel's (or the deck's) edge, the planting is denser and
# graded: ankle to knee at the edge, spilling over it; knee to chest behind; emergents beyond 2 m; now and then a
# see-through plant right at the edge, a veil to look through. A third of it is matrix; the rest structure plants in
# groups of 3 to 9 (by sociability) and a scatter, all from the zone's own community. Tall on one side answers low on
# the other, the sides swapping every 4 to 8 m. Islands between braids stay knee height or lower; the sight lines stay
# under 1 m.

BAND_W = 4.0
BAND_SPACING = 0.262  # candidate sites in the band: about 14.6 per m², about 10 per m² once big plants have cleared their neighbours
BAND_MATRIX = 0.33
BAND_SCATTER = 0.06
ANKLE, KNEE = 0.7, 1.45  # height classes by the species' top height: ankle to knee, knee to chest, emergent
ISLAND_TOP = 0.7  # nothing taller on an island between braids
SIGHT_TOP = 1.0  # nothing taller within a sight line
HEM_W, HEM_TOP = 1.0, 0.45  # along a plot's edge: the first metre inside the edging no taller than this
ROAD_TALL = (1.0, 4.5, 1.2)  # along the two roads, from 1 to 4.5 m inside the edge, the structure plants taller than 1.2 m are favoured
STRETCH = (4.0, 8.0)  # tall on one side, low on the other, for this long
PLANT_CAP = 16000  # the whole garden; over it, the far planting without a path is thinned
# each zone's community for the band; the class each species falls in follows from its height
BAND_PALETTE = {
    "south": ["sesleria_autumnalis", "calamintha_nepeta", "thymus_serpyllum", "salvia_caradonna", "stachys_hummelo", "allium_summer_beauty",
              "sporobolus_heterolepis", "echinacea_pallida", "agastache_blue_fortune", "eryngium_yuccifolium", "sanguisorba_red_thunder",
              "molinia_transparent", "verbena_bonariensis", "digitalis_ferruginea"],
    "east": ["sesleria_autumnalis", "calamintha_nepeta", "salvia_caradonna", "allium_summer_beauty", "echinacea_pallida", "agastache_blue_fortune",
             "helenium_moerheim_beauty", "monarda_scorpion", "phlox_paniculata", "panicum_shenandoah", "sanguisorba_red_thunder",
             "molinia_transparent", "calamagrostis_karl_foerster", "veronicastrum_fascination", "thalictrum_elin"],
    "north": ["hakonechloa_macra", "luzula_sylvatica", "epimedium_rubrum", "geranium_rozanne", "astrantia_major", "dryopteris_filix_mas",
              "matteuccia_struthiopteris", "actaea_simplex", "thalictrum_elin", "digitalis_ferruginea"],
    "west": ["mentha_aquatica", "carex_elata", "geranium_rozanne", "iris_sibirica", "molinia_caerulea", "filipendula_ulmaria", "sanguisorba_officinalis",
             "persicaria_firetail", "lythrum_salicaria", "eutrochium_maculatum", "thalictrum_elin"],
    "bog": ["caltha_palustris", "mentha_aquatica", "carex_elata", "juncus_effusus", "iris_pseudacorus", "filipendula_ulmaria", "lythrum_salicaria",
            "eutrochium_maculatum"],
    "hollow": ["epimedium_rubrum", "luzula_sylvatica", "carex_elata", "astrantia_major", "dryopteris_filix_mas", "matteuccia_struthiopteris",
               "darmera_peltata", "rodgersia_podophylla", "iris_pseudacorus", "nymphaea_alba"],
}
VEILS = {"south": ["verbena_bonariensis", "molinia_transparent", "sanguisorba_red_thunder"], "east": ["molinia_transparent", "verbena_bonariensis", "thalictrum_elin", "sanguisorba_red_thunder"],
         "north": ["thalictrum_elin"], "west": ["thalictrum_elin", "sanguisorba_officinalis"], "bog": ["sanguisorba_officinalis"], "hollow": []}
GROUP_SIZE = {1: (1, 3), 2: (3, 5), 3: (4, 8), 4: (6, 9)}  # plants in a group, by sociability


def height_class(sid):
    top = SPECIES[sid]["height_m"][1]
    return 0 if top <= ANKLE else (1 if top <= KNEE else 2)


def _free(site, f, x, y, specimens):
    """Ground no plant takes: the seep face, works, trunks and shrub stems."""
    free = ~((f["d_basin"] < 0.5) | ((f["d_hum"] < 1.9) & (f["front"] > 0.3)))
    if getattr(site, "plot", None):  # not on the stone edging
        free &= f["d_bound"] > land.EDGING_W + 0.06
    for centre, rad in works(site):
        free &= np.hypot(x - centre[0], y - centre[1]) > rad
    for t in specimens[0]:
        free &= np.hypot(x - t["position_m"][0], y - t["position_m"][1]) > 0.55
    for t in specimens[1]:
        free &= np.hypot(x - t["position_m"][0], y - t["position_m"][1]) > 0.45 * SPECIES[t["species"]]["spread_m"]
    return free


def _take(f, keep):
    return {k: (v[keep] if isinstance(v, np.ndarray) and v.shape == keep.shape else v) for k, v in f.items()}


def walk_edges(site, x, y):
    """For each point: distance from the nearest walking edge (a path's gravel or boardwalk, a place, the deck), which
    edge (a key), how far along it, which side of it (+1/-1; places and the deck +1), and its direction there."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = np.full(x.shape, np.inf)
    key = np.full(x.shape, -1)
    s = np.zeros(x.shape)
    side = np.ones(x.shape)
    tx, ty = np.ones(x.shape), np.zeros(x.shape)
    keys = []

    def take(e, ss, sd, tg):
        m = e < d
        d[m], s[m], side[m], key[m] = e[m], ss[m], sd[m], len(keys) - 1
        tx[m], ty[m] = tg[0][m], tg[1][m]

    for name, path in site.paths.items():
        keys.append(name)
        pts = path["points"]
        dp, tp, sd = land.to_polyline(x, y, pts, reach=BAND_W + 2.0)
        if not np.isfinite(dp).any():
            continue
        ss = tp * path["s"][-1]
        hw = np.interp(ss, path["s"], path["width"]) / 2
        tg = np.gradient(pts, axis=0)
        tg /= np.maximum(np.linalg.norm(tg, axis=1)[:, None], 1e-9)
        i = np.clip(np.searchsorted(path["s"], ss), 0, len(pts) - 1)
        take(dp - hw, ss, np.where(sd >= 0, 1.0, -1.0), (tg[i, 0], tg[i, 1]))
    for name, pl in getattr(site, "places", {}).items():
        keys.append(name)
        ol = np.asarray(pl["outline"])
        loop = np.vstack([ol, ol[:1]])
        dp, tp, _ = land.to_polyline(x, y, loop, reach=BAND_W + 2.0)
        per = float(np.hypot(*np.diff(loop, axis=0).T).sum())
        dp = np.where(inside_polygon(x, y, ol), -np.where(np.isfinite(dp), dp, 1.0), dp)
        vx, vy = x - ol.mean(0)[0], y - ol.mean(0)[1]
        r = np.maximum(np.hypot(vx, vy), 1e-6)
        take(dp, tp * per, np.ones(x.shape), (-vy / r, vx / r))
    keys.append("deck")
    dout = site.deck_out(x, y)[0] if hasattr(site, "deck_out") else np.full(x.shape, np.inf)
    dout = np.where(np.isfinite(dout), dout, np.inf)
    vx, vy = x - site.c[0], y - site.c[1]
    r = np.maximum(np.hypot(vx, vy), 1e-6)
    take(dout, np.arctan2(vy, vx) * 6.0, np.ones(x.shape), (-vy / r, vx / r))
    return {"d": d, "key": key, "s": s, "side": side, "tangent": np.stack([tx, ty], -1), "keys": keys}


def rhythm(edges, rng):
    """Tall (+1) or low (-1) on this side here: along each edge stretches of 4 to 8 m, the two sides opposite, eased
    over half a metre at each change."""
    out = np.zeros(edges["d"].shape)
    for k in range(len(edges["keys"])):
        m = edges["key"] == k
        if not m.any():
            continue
        ss = edges["s"][m]
        lo, hi = float(ss.min()) - 1.0, float(ss.max()) + 1.0
        b, sign = [lo - rng.uniform(0, STRETCH[1])], float(rng.choice([-1.0, 1.0]))
        while b[-1] < hi:
            b.append(b[-1] + rng.uniform(*STRETCH))
        b = np.array(b)
        j = np.clip(np.searchsorted(b, ss) - 1, 0, len(b) - 2)
        val = sign * np.where(j % 2 == 0, 1.0, -1.0)
        to_change = np.minimum(ss - b[j], b[j + 1] - ss)
        out[m] = val * np.clip(to_change / 0.5, 0.0, 1.0) * edges["side"][m]
    return out


def sight_lines(site):
    """The views kept open (nothing over SIGHT_TOP), as plan polygons: from the threshold toward the Bower's front bay,
    a cone 6 m wide at the Bower; from the east channel into the sun eddy's opening; from the hide out over the bog."""
    out = {}
    eye = np.asarray(site.S.get("threshold_eye", land.along(site.paths["centre"]["points"], min(3.0 / site.paths["centre"]["s"][-1], 0.3))[0]), float)
    bay = np.asarray(site.bay["in"], float)
    d = (bay - eye) / np.linalg.norm(bay - eye)
    n = np.array([-d[1], d[0]])
    out["threshold to the front bay"] = np.array([eye - n * 0.4, eye + n * 0.4, bay + n * 3.0, bay - n * 3.0])
    if "eddy" in getattr(site, "places", {}) and "east" in site.paths:
        ol = np.asarray(site.places["eddy"]["outline"])
        ec = ol.mean(0)
        dp, tp, _ = land.to_polyline(np.array([ec[0]]), np.array([ec[1]]), site.paths["east"]["points"])
        L = site.paths["east"]["s"][-1]
        ch = [land.along(site.paths["east"]["points"], float(np.clip(tp[0] + k / L, 0, 1)))[0] for k in (-3.0, 0.0, 3.0)]
        out["east channel into the eddy"] = _hull(np.vstack([ol, np.array(ch)]))
    if getattr(site, "hide", None) is not None:
        hc = np.asarray(site.hide["outline"]).mean(0)
        bo = _bog_outline(site, 24)
        b = site.bog
        d = (b - hc) / np.linalg.norm(b - hc)
        n = np.array([-d[1], d[0]])
        w = float(np.max(np.abs((bo - b) @ n)))
        out["hide over the bog"] = np.array([hc - n * 0.5, hc + n * 0.5, b + n * w, b - n * w])
    return out


def _hull(p):
    p = sorted(map(tuple, np.asarray(p, float)))
    def half(pts):
        h = []
        for q in pts:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(q)
        return h
    lo, hi = half(p), half(p[::-1])
    return np.array(lo[:-1] + hi[:-1])


def caps(site, f, x, y, lines=None):
    """The tallest a plant may grow at each point: ISLAND_TOP on an island between braids, SIGHT_TOP in a sight line."""
    cap = np.full(np.shape(x), np.inf)
    cap = np.where(island(f), ISLAND_TOP, cap)
    if getattr(site, "plot", None):  # inside the edging, a hem of low spilling plants for the first metre
        cap = np.where(f["d_bound"] < HEM_W, np.minimum(cap, HEM_TOP), cap)
    for poly in (lines if lines is not None else sight_lines(site)).values():
        cap = np.where(inside_polygon(x, y, poly), np.minimum(cap, SIGHT_TOP), cap)
    return cap


def _matrix(site, x, y, wz, names, index):
    """Matrix shares, drifting on a slow noise, blended across zones."""
    M = np.zeros((len(x), len(names)))
    for zn, z in ZONES.items():
        for k, (s, share) in enumerate(z["matrix"].items()):
            drift = np.exp(0.9 * land.ripple(x, y, 5.5, 3.1 * index[s] + k))
            M[:, index[s]] += wz[zn] * share * drift
    return M


def _pick(rng, W):
    tot = W.sum(1)
    out = np.full(len(W), -1)
    good = tot > 0
    if good.any():
        cum = np.cumsum(W[good], 1) / tot[good, None]
        out[good] = (cum < rng.uniform(0, 1, good.sum())[:, None]).sum(1)
    return np.minimum(out, W.shape[1] - 1)


def walk_band(site, rng, specimens, names, index):
    """The band's plants: x, y, species index, layer code, zone id, height cap; and its groups."""
    if site.boundary is None:
        R = land.GARDEN_R
        lo, hi = site.c - R, site.c + R
    else:
        lo, hi = site.boundary.min(0), site.boundary.max(0)
    X, Y = np.meshgrid(np.arange(lo[0], hi[0], BAND_SPACING), np.arange(lo[1], hi[1], BAND_SPACING))
    x = X.ravel() + rng.uniform(-0.42, 0.42, X.size) * BAND_SPACING
    y = Y.ravel() + rng.uniform(-0.42, 0.42, Y.size) * BAND_SPACING
    keep = site.garden_edge(x, y) >= 0
    x, y = x[keep], y[keep]
    e = walk_edges(site, x, y)
    keep = (e["d"] > 0) & (e["d"] < BAND_W)
    x, y = x[keep], y[keep]
    e = {k: (v[keep] if isinstance(v, np.ndarray) and len(v) == len(keep) else v) for k, v in e.items()}
    f = fields_at(site, x, y)
    keep = _free(site, f, x, y, specimens)
    x, y, f = x[keep], y[keep], _take(f, keep)
    e = {k: (v[keep] if isinstance(v, np.ndarray) and len(v) == len(keep) else v) for k, v in e.items()}
    n, S = len(x), len(names)
    d = e["d"]
    tau = rhythm(e, rng)
    dd = d + 1.0 * tau  # the tall side brings everything nearer the walk, the low side holds it back
    cap = caps(site, f, x, y)
    wz = zone_weights(site, f)
    zone_ids = zone_of(site, f)
    # where each species may stand here, and how much it is wanted at this distance from the edge
    ok = np.zeros((n, S), bool)
    want = np.zeros((n, S))
    w_cls = [(1 - smooth(0.45, 1.0, dd)) * 1.0 + 0.12,                              # ankle to knee: at the edge, and a little throughout
             (smooth(0.35, 0.8, dd) * (1 - 0.65 * smooth(2.2, 3.2, dd)) + 0.03) * (0.4 + 0.6 * smooth(-0.6, 0.6, tau)),  # knee to chest: behind
             smooth(1.6, 2.6, dd) * (0.12 + 0.88 * smooth(-0.5, 0.5, tau))]          # emergents: beyond 2 m, mostly on the tall side
    seats = _seats(site)
    for zn, pal in BAND_PALETTE.items():
        for sid in pal:
            j = index[sid]
            top = SPECIES[sid]["height_m"][1]
            a = allowed(site, f, sid) & (top <= cap)
            ok[:, j] |= a
            w = w_cls[height_class(sid)] * wz[zn]
            if sid == "thymus_serpyllum":
                w = w * (1 - smooth(0.2, 0.5, d)) * 2.0  # trodden at the very edge
            want[:, j] += np.where(a, w, 0.0)
    veil_ok = np.zeros((n, S), bool)
    for zn, vs in VEILS.items():
        for sid in vs:
            j = index[sid]
            a = habitat(site, f, sid) & (f["d_path"] > land.PATH_W / 2 + 0.1) & np.where(np.isfinite(f["deck_out"]), f["deck_out"] > 0.12, True)
            a &= (f["d_pier"] > 0.15 + CLEAR_PIER) & (SPECIES[sid]["height_m"][1] <= cap)
            for centre, rad in seats:
                a &= np.hypot(x - centre[0], y - centre[1]) > rad
            veil_ok[:, j] |= a & (wz[zn] > 0.3)
    M = _matrix(site, x, y, wz, names, index)
    # the matrix in the band: only what is not too tall for where it stands
    hmax = np.where(dd < 0.6, ANKLE, np.where(dd < 2.0, KNEE, 9.0))
    tops = np.array([SPECIES[s]["height_m"][1] for s in names])
    okm = np.zeros((n, S), bool)
    for s in {s for z in ZONES.values() for s in z["matrix"]}:
        j = index[s]
        okm[:, j] = allowed(site, f, s) & (tops[j] <= np.minimum(hmax, cap))
    M = M * okm
    # groups: seeds through the band, each a species drawn from what is wanted at the seed, sized by its sociability
    groups = []
    member = np.full(n, -1)
    gsp = []
    order = rng.permutation(n)
    claimed = np.zeros(n, bool)
    cell = 1.0
    grid = {}
    for i, (a, b) in enumerate(zip(x, y)):
        grid.setdefault((int(a // cell), int(b // cell)), []).append(i)
    target = (1 - BAND_MATRIX - BAND_SCATTER) * n
    got = 0
    for i in order:
        if got >= target:
            break
        if claimed[i] or want[i].sum() <= 0:
            continue
        j = int(_pick(rng, want[i:i + 1])[0])
        if j < 0:
            continue
        sid = names[j]
        k0, k1 = GROUP_SIZE[SOCIABILITY.get(sid, 2)]
        size = int(rng.integers(k0, k1 + 1))
        t = e["tangent"][i]
        nb = [m for di in (-1, 0, 1) for dj in (-1, 0, 1) for m in grid.get((int(x[i] // cell) + di, int(y[i] // cell) + dj), ())]
        nb = np.array([m for m in nb if not claimed[m] and ok[m, j]], int)
        if not len(nb):
            continue
        vx, vy = x[nb] - x[i], y[nb] - y[i]
        along = vx * t[0] + vy * t[1]
        across = -vx * t[1] + vy * t[0]
        dist = np.hypot(along / 1.5, across / 0.75)  # drifts along the walk
        take = nb[np.argsort(dist)[:size]]
        take = take[dist[np.argsort(dist)[:size]] < 1.2]
        if not len(take):
            continue
        claimed[take] = True
        member[take] = len(groups)
        gsp.append(j)
        got += len(take)
        zn = [z for z, zid in ZONE_IDS.items() if zid == zone_ids[i]]
        groups.append({"zone": zn[0] if zn else "edge", "kind": "walk group", "species": sid, "centre": [round(float(x[i]), 3), round(float(y[i]), 3)],
                       "plants": int(len(take)), "direction_deg": round(math.degrees(math.atan2(t[1], t[0])), 1)})
    choice = np.full(n, -1)
    code = np.full(n, LAYER_CODES["matrix"])
    g = member >= 0
    choice[g] = np.array(gsp, int)[member[g]] if len(gsp) else -1
    code[g] = LAYER_CODES["structure"]
    rest = np.where(~g)[0]
    u = rng.uniform(0, 1, len(rest))
    p_scat = BAND_SCATTER / max(1 - got / max(n, 1), 1e-6)
    veil_here = (1 - smooth(0.3, 1.2, d[rest])) * 1.0 + 0.25  # the veil plants most often right at the edge
    sc = rest[(u < p_scat * veil_here) & veil_ok[rest].any(1)]
    if len(sc):
        choice[sc] = _pick(rng, veil_ok[sc].astype(float))
        code[sc] = LAYER_CODES["scatter"]
    mr = np.where(choice < 0)[0]
    if len(mr):
        # the matrix, and at the very edge the low spillers mixed in with it
        Wm = M[mr] + 0.8 * want[mr] * (np.array([height_class(s) == 0 for s in names])[None, :])
        choice[mr] = _pick(rng, Wm)
        code[mr] = LAYER_CODES["matrix"]
    miss = np.where(choice < 0)[0]
    if len(miss):
        choice[miss] = _pick(rng, want[miss])
    keep = choice >= 0
    return {"x": x[keep], "y": y[keep], "species": choice[keep], "layer": code[keep], "zone": zone_ids[keep], "cap": cap[keep],
            "d": d[keep], "groups": groups}


def plant_all(site, rng, specimens):
    """Every plant: x, y, species, size factor, turn, layer. Also the groups and zone mixes behind them."""
    names = sorted({s for z in ZONES.values() for s in list(z["matrix"]) + z["structure"] + z["edge"]} | set(SCATTER)
                   | {s for p in BAND_PALETTE.values() for s in p})
    index = {s: i for i, s in enumerate(names)}
    wb = walk_band(site, np.random.default_rng(rng.integers(1 << 31)), specimens, names, index)
    x, y = _candidates(site, rng)
    keep = walk_edges(site, x, y)["d"] >= BAND_W  # the open beds: beyond the band
    x, y = x[keep], y[keep]
    f = fields_at(site, x, y)
    pts = np.stack([x, y], -1)
    free = _free(site, f, x, y, specimens)
    x, y, pts = x[free], y[free], pts[free]
    f = _take(f, free)
    wz = zone_weights(site, f)
    zone_ids = zone_of(site, f)
    ok = {s: allowed(site, f, s) for s in names}
    for s in SCATTER:  # an occasional tall see-through plant may stand right at a path's edge
        ok[s] = habitat(site, f, s) & (f["d_path"] > land.PATH_W / 2 + 0.12) & np.where(np.isfinite(f["deck_out"]), f["deck_out"] > 0.15, True) & (f["d_pier"] > 0.15 + CLEAR_PIER)
        for centre, rad in _seats(site):
            ok[s] &= np.hypot(x - centre[0], y - centre[1]) > rad
    M = _matrix(site, x, y, wz, names, index)
    edge_d = f["d_path"] - land.PATH_W / 2
    edge = 1 - smooth(0.6, 2.0, edge_d)
    E = np.zeros_like(M)
    for zn, z in ZONES.items():
        for s in z["edge"]:
            E[:, index[s]] += 1.6 * edge * wz[zn] / max(len(z["edge"]), 1)
    # structure fields
    groups = {}
    run = _woodland_run(site)
    for zn, z in ZONES.items():
        for s in z["structure"]:
            r_here = None
            if s in ("dryopteris_filix_mas", "astrantia_major", "matteuccia_struthiopteris") and zn in ("north", "hollow"):
                r_here = [p for p in run if zone_weights(site, fields_at(site, np.array([p[0]]), np.array([p[1]])))[zn][0] > 0.5][::2]
            groups.setdefault(s, []).extend(_groups(site, rng, pts, f, wz[zn], zn, s, r_here))
    for s, zn, band in (("echinacea_pallida", "east", (-48, -30)), ("sanguisorba_red_thunder", "south", (-52, -36)), ("astrantia_major", "west", (148, 160))):
        sel = (np.degrees(f["bearing"]) > band[0]) & (np.degrees(f["bearing"]) < band[1])
        groups.setdefault(s, []).extend(_groups(site, rng, pts, f, sel.astype(float), zn, s))
    S = np.zeros_like(M)
    ST = np.zeros_like(M)
    for s, gs in groups.items():
        j = index[s]
        for g in gs:
            k = _kernel(x, y, g)
            if g["kind"] == "stray":
                ST[:, j] += 0.7 * k
            else:
                S[:, j] += k
        if SPECIES[s]["height_m"][1] > 1.0:  # lower toward the paths and seats, not strictly
            S[:, j] *= 0.35 + 0.65 * smooth(0.0, 1.6, edge_d)
    if getattr(site, "plot", None):  # tallest along the two roads: the tall structure plants of each zone drawn to them
        kinds = site.edge_kind_at(x, y)
        road = np.isin(kinds, [site.EDGE_KINDS.index(k) for k in ("road_sw", "road_se", "road_e")])
        band = road * smooth(ROAD_TALL[0] - 0.3, ROAD_TALL[0] + 0.3, f["d_bound"]) * (1 - smooth(ROAD_TALL[1] - 1.0, ROAD_TALL[1], f["d_bound"]))
        for zn, z in ZONES.items():
            tall_ones = [s for s in z["structure"] if SPECIES[s]["height_m"][1] > ROAD_TALL[2]]
            for s in tall_ones:
                S[:, index[s]] += 1.2 * band * wz[zn] / max(len(tall_ones), 1)
    C = np.zeros_like(M)
    f["wet_hint"] = np.clip(wz["west"] + wz["bog"] + 0.5 * wz["hollow"], 0, 1)
    for s in SCATTER:
        wet = s == "thalictrum_elin"
        C[:, index[s]] = (0.4 + 1.6 * f["wet_hint"]) if wet else 1.0
    okm = np.stack([ok[s] for s in names], -1)
    cap_open = caps(site, f, x, y)
    okm &= np.array([SPECIES[s]["height_m"][1] for s in names])[None, :] <= cap_open[:, None]
    M, E, S, ST, C = M * okm, E * okm, S * okm, ST * okm, C * okm
    T = (S + ST).sum(1)
    lo, hi = 0.0, 50.0
    for _ in range(40):  # scale the structure fields so that about a third of the plants are structure
        k = (lo + hi) / 2
        if np.clip(k * T, 0, 0.62).mean() < P_STRUCTURE:
            lo = k
        else:
            hi = k
    p_struct = np.clip(k * T, 0, 0.62)
    p_scat = np.where(C.sum(1) > 0, P_SCATTER, 0.0)
    u = rng.uniform(0, 1, len(x))
    layer = np.where(u < p_scat, 2, np.where(u < p_scat + p_struct * (1 - p_scat), 1, 0))
    choice = np.full(len(x), -1)
    code = np.full(len(x), -1)

    def pick(rows, W):
        tot = W.sum(1)
        good = tot > 0
        cum = np.cumsum(W[good], 1) / tot[good, None]
        r = rng.uniform(0, 1, good.sum())[:, None]
        out = np.full(len(rows), -1)
        out[good] = (cum < r).sum(1)
        return out
    for lay in (2, 1, 0):
        rows = np.where((layer == lay) & (choice < 0))[0]
        if not len(rows):
            continue
        if lay == 2:
            W = C[rows]
        elif lay == 1:
            W = S[rows] + ST[rows]
        else:
            W = M[rows] + E[rows]
        got = pick(rows, W)
        choice[rows] = got
        if lay == 1:
            stray = ST[rows, np.maximum(got, 0)] > S[rows, np.maximum(got, 0)]
            code[rows] = np.where(stray, LAYER_CODES["stray"], LAYER_CODES["structure"])
        elif lay == 0:
            is_edge = E[rows, np.maximum(got, 0)] > M[rows, np.maximum(got, 0)]
            code[rows] = np.where(is_edge, LAYER_CODES["edge band"], LAYER_CODES["matrix"])
        else:
            code[rows] = LAYER_CODES["scatter"]
        # where the drawn layer had nothing that grows here, fall back to any that does
        miss = rows[got < 0]
        if len(miss):
            W2 = (M + E + S + ST + 0.2 * C)[miss]
            g2 = pick(miss, W2)
            choice[miss] = g2
            code[miss] = LAYER_CODES["matrix"]
    keep = choice >= 0
    x, y, choice, code, zone_ids, cap_open = x[keep], y[keep], choice[keep], code[keep], zone_ids[keep], cap_open[keep]
    n_open = len(x)
    x = np.concatenate([x, wb["x"]])
    y = np.concatenate([y, wb["y"]])
    choice = np.concatenate([choice, wb["species"]])
    code = np.concatenate([code, wb["layer"]])
    zone_ids = np.concatenate([zone_ids, wb["zone"]]).astype(np.uint8)
    cap = np.concatenate([cap_open, wb["cap"]])
    in_band = np.concatenate([np.zeros(n_open, bool), np.ones(len(wb["x"]), bool)])
    for g in wb["groups"]:
        groups.setdefault(g["species"], []).append(g)
    # big plants push smaller neighbours away
    spread = np.array([SPECIES[names[i]]["spread_m"] for i in choice])
    alive = np.ones(len(x), bool)
    cell = 0.5
    grid = {}
    for i, (a, b) in enumerate(zip(x, y)):
        grid.setdefault((int(a // cell), int(b // cell)), []).append(i)
    for i in np.argsort(-spread):
        if not alive[i] or spread[i] < 0.6:
            continue
        reach = 0.38 * spread[i]
        ci, cj = int(x[i] // cell), int(y[i] // cell)
        nr = int(math.ceil(reach / cell))
        for di in range(-nr, nr + 1):
            for dj in range(-nr, nr + 1):
                for j in grid.get((ci + di, cj + dj), ()):
                    if j != i and alive[j] and spread[j] < spread[i] and (x[j] - x[i]) ** 2 + (y[j] - y[i]) ** 2 < reach * reach:
                        alive[j] = False
    x, y, choice, code, zone_ids, cap, in_band = x[alive], y[alive], choice[alive], code[alive], zone_ids[alive], cap[alive], in_band[alive]
    # too many: thin the open beds furthest from any walk (the far quarters without a path)
    thinned = max(len(x) - PLANT_CAP, 0)
    if thinned:
        far = smooth(BAND_W, BAND_W + 5.0, walk_edges(site, x, y)["d"]) * ~in_band
        go = rng.choice(len(x), thinned, replace=False, p=far / far.sum())
        live = np.ones(len(x), bool)
        live[go] = False
        x, y, choice, code, zone_ids, cap, in_band = x[live], y[live], choice[live], code[live], zone_ids[live], cap[live], in_band[live]
    size = rng.uniform(0.75, 1.3, len(x))
    tops = np.array([SPECIES[names[i]]["height_m"][1] for i in choice])
    size = np.where(np.isfinite(cap), np.minimum(size, cap / np.maximum(tops, 1e-3)), size)  # under an island's or a sight line's cap, at full size too
    turn = rng.uniform(0, 360, len(x))
    return {"names": names, "x": x, "y": y, "species": choice, "size": size, "turn": turn, "layer": code, "zone": zone_ids, "groups": groups,
            "in_band": in_band, "thinned": thinned}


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
            if f["d_path"][0] < land.PATH_W / 2 + 1.6 or f["d_pier"][0] < 2.0 or f["d_bound"][0] < (2.0 if getattr(site, "plot", None) else 1.0):
                continue
            if getattr(site, "plot", None) and min(np.hypot(*(np.asarray(l["at"]) - p)) for l in site.plot["lamps"]) < LAMP_CLEAR:
                continue
            if any(np.hypot(*(p - q)) < rq + 1.2 for q, rq in seats):
                continue
            if any(np.hypot(*(p - q)) < max(spacing, sp) for q, sp in taken):
                continue
            taken.append((p, spacing))
            return p
        return None

    seats = _seats(site)
    sp = site.seat_specs["serpentine"]
    mid = len(sp["s"]) // 2
    for half, sign in ((slice(0, mid), 1.0), (slice(mid, None), -1.0)):  # a birch behind each bay of the serpentine
        L, A = sp["line"][half], sp["across"][half]
        chord = L[-1] - L[0]
        nrm = np.array([-chord[1], chord[0]]) / np.linalg.norm(chord)
        j = int(np.argmax(np.abs((L - L[0]) @ nrm)))
        p = L[j] + A[j] * sign * 1.7
        taken.append((p, 2.0))
        trees.append({"species": "betula_pendula", "position_m": np.round(p, 3).tolist(), "height_m": round(rng.uniform(6.0, 7.5), 2), "stems": 3, "facing_deg": round(rng.uniform(0, 360), 1)})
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


EDGE_SIDES = ((-26, -9), (-30, -1), (-29, 9), (-20, 22), (14, 24), (23, 14), (21, -6))  # the boundary's west, north and east sides, in order
EDGE_IN = (2.0, 4.0)  # an edge tree stands this far inside the boundary
EDGE_PATH_CLEAR = 3.0  # and at least this far from a path's edge
EDGE_TREES = (("betula_pendula", 0.45), ("amelanchier_lamarckii", 0.3), ("alnus_glutinosa", 0.25))


# trees along a plot's edge, by what lies beyond it: (trunk's distance inside the edge, spacing within a group, gap
# between groups, group size); None leaves that side open
EDGE_BY_KIND = {"road_sw": ((1.5, 3.2), (3.5, 5.0), (5.0, 9.0), (2, 4)),      # crowns over the pavement, trunks 1.5 m in
                "road_se": None, "road_e": None,                               # the street side kept open: the Bower seen from it
                "wall": ((0.8, 2.4), (3.0, 4.5), (3.5, 6.0), (2, 4)),         # close along the 27 m building's wall
                "lane": ((1.2, 3.0), (3.5, 5.0), (4.0, 7.0), (2, 3)),
                "promenade": ((1.0, 1.8), (4.0, 5.5), (1.0, 3.0), (4, 7))}    # a loose row just inside, shading the promenade
LAMP_CLEAR = 2.0  # no trunk nearer a lamp than this


def _plot_edge_trees(site, rng, taken):
    """Multi-stem trees along the plot's edge, side by side as EDGE_BY_KIND says: a loose row inside the promenade,
    close along the wall, 1.5 m in along the south-west road, none along the street to the south-east. None within
    EDGE_PATH_CLEAR of a path's edge (2 m by the promenade row), on a place, seat or the bog, within LAMP_CLEAR of a lamp,
    or south-west of the sun eddy, where it would shade it."""
    ring = np.vstack([site.boundary, site.boundary[:1]])
    line, s = land.resample(ring, 0.1)
    tg = np.gradient(line, axis=0)
    tg /= np.linalg.norm(tg, axis=1)[:, None]
    inward = np.stack([-tg[:, 1], tg[:, 0]], -1)
    probe = line + inward * 0.5
    if land.inside_polygon(probe[:, 0], probe[:, 1], site.boundary).mean() < 0.5:
        inward = -inward
    kind = site.edge_kind_at(line[:, 0], line[:, 1])
    lamps = np.array([l["at"] for l in site.plot["lamps"]], float)
    seats = _seats(site)
    eddy = site.places["eddy"]["outline"].mean(0)
    names = [n for n, _ in EDGE_TREES]
    probs = np.array([p for _, p in EDGE_TREES])
    out = []
    pos, left, cur = 0.5, 0, None
    while pos < s[-1] - 0.5:
        i = int(np.searchsorted(s, pos))
        k = site.EDGE_KINDS[kind[min(i, len(kind) - 1)]]
        rule = EDGE_BY_KIND.get(k)
        if rule is None:
            pos += 0.7
            cur = None
            continue
        (d0, d1), within, gap, size = rule
        if k != cur:
            cur, left = k, int(rng.integers(size[0], size[1] + 1))
        q = line[i] + inward[i] * rng.uniform(d0, d1) + tg[i] * rng.uniform(-0.4, 0.4)
        f = fields_at(site, np.array([q[0]]), np.array([q[1]]))
        rel = q - eddy
        b = math.degrees(math.atan2(rel[1], rel[0]))
        clear_path = 2.0 if k == "promenade" else EDGE_PATH_CLEAR
        ok = (f["d_edge"][0] > clear_path and f["bog_q"][0] > 1.2 and d0 - 0.05 <= f["d_bound"][0] <= d1 + 0.3
              and float(np.min(np.hypot(*(lamps - q).T))) > LAMP_CLEAR
              and not (-180 <= b <= -90 and np.hypot(*rel) < 16.0)
              and all(np.hypot(*(q - c0)) > r0 + 1.0 for c0, r0 in seats)
              and all(np.hypot(*(q - np.asarray(t["position_m"]))) > 3.0 for t in taken + out))
        if ok:
            sid = names[int(rng.choice(len(names), p=probs))]
            out.append({"species": sid, "position_m": np.round(q, 3).tolist(), "height_m": round(float(rng.uniform(5.5, 8.0) if sid != "amelanchier_lamarckii" else rng.uniform(4.5, 6.5)), 2),
                        "stems": int(rng.integers(3, 6)), "facing_deg": round(float(rng.uniform(0, 360)), 1), "edge": True, "edge_side": k})
            left -= 1
            if left <= 0:
                pos += float(rng.uniform(*gap)) + float(rng.uniform(*within))
                left = int(rng.integers(size[0], size[1] + 1))
            else:
                pos += float(rng.uniform(*within))
        else:
            pos += 0.7
    return out


def _edge_trees(site, rng, taken):
    if getattr(site, "plot", None):
        return _plot_edge_trees(site, rng, taken)
    """Multi-stem trees 2 to 4 m inside the boundary along its west, north and east sides: loose groups of two to four,
    3.5 to 5 m apart within a group, gaps of 6 to 11 m between groups. None within EDGE_PATH_CLEAR of a path's edge or on a
    place, seat or the bog; none to the south-west of the sun eddy, where it would shade it; the south side left open, so
    that the Bower is seen from the street."""
    side = np.array(EDGE_SIDES, float)
    line, s = land.resample(side, 0.1)
    tg = np.gradient(line, axis=0)
    tg /= np.linalg.norm(tg, axis=1)[:, None]
    inward = np.stack([-tg[:, 1], tg[:, 0]], -1)
    mid = line[len(line) // 2]
    if not land.inside_polygon(np.array([mid[0] + inward[len(line) // 2, 0]]), np.array([mid[1] + inward[len(line) // 2, 1]]), site.boundary)[0]:
        inward = -inward
    seats = _seats(site)
    eddy = site.places["eddy"]["outline"].mean(0)
    names = [n for n, _ in EDGE_TREES]
    probs = np.array([p for _, p in EDGE_TREES])
    out, pos, left = [], float(rng.uniform(1.0, 4.0)), int(rng.integers(2, 5))
    while pos < s[-1] - 1.0:
        i = int(np.searchsorted(s, pos))
        q = line[i] + inward[i] * rng.uniform(*EDGE_IN) + tg[i] * rng.uniform(-0.6, 0.6)
        f = fields_at(site, np.array([q[0]]), np.array([q[1]]))
        rel = q - eddy
        b = math.degrees(math.atan2(rel[1], rel[0]))
        ok = (f["d_edge"][0] > EDGE_PATH_CLEAR and f["bog_q"][0] > 1.2 and 2.0 <= f["d_bound"][0] <= 4.0
              and not (-180 <= b <= -90 and np.hypot(*rel) < 16.0)
              and all(np.hypot(*(q - c0)) > r0 + 1.5 for c0, r0 in seats)
              and all(np.hypot(*(q - np.asarray(t["position_m"]))) > 3.0 for t in taken + out))
        if ok:
            sid = names[int(rng.choice(len(names), p=probs))]
            out.append({"species": sid, "position_m": np.round(q, 3).tolist(), "height_m": round(float(rng.uniform(5.5, 8.0) if sid != "amelanchier_lamarckii" else rng.uniform(4.5, 6.5)), 2),
                        "stems": int(rng.integers(3, 6)), "facing_deg": round(float(rng.uniform(0, 360)), 1), "edge": True})
            left -= 1
            if left <= 0:
                pos += float(rng.uniform(6.0, 11.0))
                left = int(rng.integers(2, 5))
            else:
                pos += float(rng.uniform(3.5, 5.0))
        else:
            pos += 0.7
    return out


def plan(site, seed=SEED):
    """planting.json: species, zones with their mixes and groups, every plant, specimens, climbers."""
    rng = np.random.default_rng(seed)
    c = site.c
    trees, shrubs = _specimens(site, rng)
    if site.boundary is not None:  # a city pocket: an edge of trees along its west, north and east sides
        trees += _edge_trees(site, np.random.default_rng(seed + 1), trees)
        for t in trees:
            t["crown_width_m"] = round(SPECIES[t["species"]]["spread_m"] * (0.9 if t.get("edge") else 1.0) * t["height_m"] / 6.5, 2)
    P = plant_all(site, rng, (trees, shrubs))
    names = P["names"]
    zones = {}
    for zn, spec in ZONES.items():
        if zn == "bog":
            outline = _bog_outline(site)
        elif zn == "hollow":
            bs = np.arange(-180, 180, 4.0)
            outline = np.array([polar(c, b, float(zone_start(np.array([b]))[0])) for b in bs])
        else:
            b0, b1 = spec["bearings"]
            outline = _sector(c, b0, b1, float(zone_start(np.array([(b0 + b1) / 2]))[0]), land.GARDEN_R if site.boundary is None else site.edge_r)
        zid = ZONE_IDS[zn]
        here = P["zone"] == zid
        counts = np.bincount(P["species"][here], minlength=len(names))
        total = int(here.sum())
        zones[zn] = {
            "id": zid, "name": spec["name"], "outline": np.round(outline, 3).tolist(),
            "bearings_deg": list(spec["bearings"]) if "bearings" in spec else None,
            "mix_intended": {"matrix": spec["matrix"], "structure": spec["structure"], "edge_band": spec["edge"], "scatter": SCATTER,
                             "layers": {"matrix": "about 55-60% of plants", "structure": "about 30-35%", "scatter": "about 7%", "strays": "about 10% of each structure species"}},
            "mix": {names[i]: round(int(n) / max(total, 1), 4) for i, n in sorted(enumerate(counts), key=lambda t: -t[1]) if n},
            "plants": total,
            "groups": {s: [g for g in gs if g["zone"] == zn] for s, gs in P["groups"].items() if any(g["zone"] == zn for g in gs)},
        }
    zones["north"]["specimens"] = {"trees": trees, "shrubs": shrubs}
    climbers = [{"pier": pid, "position_m": np.round(site.piers[pid], 3).tolist(), "species_id": CLIMBERS[pid],
                 "library": "Horti-code-ture/species/" + CLIMBERS[pid]} for pid in sorted(site.piers)]
    for foot, sid in zip(site.hide["feet"], HIDE_CLIMBERS):  # one at each of the hide's two bundled feet, to grow up its hood
        climbers.append({"pier": None, "support": "hide foot", "position_m": np.round(foot, 3).tolist(), "species_id": sid,
                         "library": "Horti-code-ture/species/" + sid})
    used = sorted(set(names) | {t["species"] for t in trees + shrubs})
    species = {}
    for sid in used:
        d = dict(SPECIES[sid])
        d["layer"] = LAYER.get(sid, "structure")
        d["also"] = ["scatter"] if (sid in SCATTER and d["layer"] != "scatter") else []
        d["sociability"] = SOCIABILITY.get(sid, 1)
        species[sid] = d
    per = np.bincount(P["species"], minlength=len(names))
    nb = int(P["in_band"].sum())
    band_note = {"plants": nb, "plants_in_open_beds": int(len(P["x"]) - nb), "open_bed_plants_thinned": P["thinned"], "width_m": BAND_W,
                 "matrix_share_intended": BAND_MATRIX, "classes_m": {"ankle to knee": [0, ANKLE], "knee to chest": [ANKLE, KNEE], "emergent": [KNEE, None]},
                 "rhythm_stretch_m": list(STRETCH), "plant_cap": PLANT_CAP}
    per_layer = {k: int((P["layer"] == v).sum()) for k, v in LAYER_CODES.items()}
    plants = {
        "about": {"count": int(len(P["x"])), "per_species": {names[i]: int(n) for i, n in sorted(enumerate(per), key=lambda t: -t[1])},
                  "per_layer": per_layer,
                  "format": "parallel arrays, one entry per plant: x_m, y_m (plan coordinates), species (index into species_order), "
                            "size (factor 0.75-1.3 on the species' height and spread), turn_deg (about z), layer (index into layers), zone (zone id). "
                            "Ground level is not given: read it from layout.json's height grid.",
                  "how": "Two kinds of ground. The walk band, 0 to 4 m from every path's, place's and the deck's edge: sites at about 14.6 per m², "
                         "a third of them matrix, the rest structure plants in groups of 1 to 9 drifting along the walk (by sociability) and a few "
                         "see-through veils right at the edge, all from the zone's own community; graded ankle to knee at the edge, knee to chest "
                         "behind, emergents beyond 2 m, with tall on one side of the walk answering low on the other in stretches of 4 to 8 m; "
                         "islands between braids no taller than 0.7 m and the sight lines no taller than 1.0 m. The open beds beyond: sites "
                         "on a jittered grid at about 7.7 per m², each given a layer and then a species by weighted chance from the matrix "
                         "shares, structure fields, edge band and scatter rate there. Then big plants clear smaller neighbours within 0.38 of "
                         "their spread.",
                  "walk_band": band_note},
        "species_order": names, "layers": list(LAYER_CODES),
        "x_m": np.round(P["x"], 2).tolist(), "y_m": np.round(P["y"], 2).tolist(), "species": P["species"].astype(int).tolist(),
        "size": np.round(P["size"], 2).tolist(), "turn_deg": np.round(P["turn"]).astype(int).tolist(),
        "layer": P["layer"].astype(int).tolist(), "zone": P["zone"].astype(int).tolist(),
    }
    return {
        "about": "The planting of the garden around the Bower's hollow, every plant listed, for drawing in Blender and growing in three.js. "
                 "Plan coordinates in metres. Every species number is " + BASIS + ".",
        "seed": seed, "c": np.round(c, 3).tolist(),
        "rules": {"pier_clear_m": CLEAR_PIER, "path_edge_clear_m": EDGE_CLEAR, "path_edge_tall_m": EDGE_TALL,
                  "exception": "scatter plants (tall, see-through) may stand at a path's edge", "zone_blend_m": 2 * BLEND,
                  "walk_band_m": BAND_W, "island_top_m": ISLAND_TOP, "sight_line_top_m": SIGHT_TOP,
                  "sight_lines": {k: np.round(v, 2).tolist() for k, v in sight_lines(site).items()}},
        "species": species, "zones": zones, "plants": plants, "climbers": climbers,
    }


def check(planting):
    p = planting["plants"]["about"]
    return {"plants": p["count"], "per_layer": p["per_layer"], "top": list(p["per_species"].items())[:10]}


def densest(planting, sid, top=2):
    """The centres of a species' densest groups, by the plants that grew there: (centre, radius) pairs."""
    P = planting["plants"]
    names = P["species_order"]
    if sid not in names:
        return []
    j = names.index(sid)
    sel = np.array(P["species"]) == j
    x, y = np.array(P["x_m"])[sel], np.array(P["y_m"])[sel]
    if not len(x):
        return []
    gs = [g for z in planting["zones"].values() for g in z["groups"].get(sid, []) if g["kind"] == "group"]
    if not gs:
        return [(np.array([x.mean(), y.mean()]), 3.0)]
    scored = []
    for g in gs:
        R = max(g["radius_along_m"], 0.6) * 1.6
        near = np.hypot(x - g["centre"][0], y - g["centre"][1]) < R
        if near.sum():
            scored.append((int(near.sum()), np.array([x[near].mean(), y[near].mean()]), round(max(2.0, R + 1.0), 1)))
    scored.sort(key=lambda t: -t[0])
    return [(c0, r0) for _, c0, r0 in scored[:top]]


# --- senses ----------------------------------------------------------------------------------------------------------------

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
    for sid in ("calamintha_nepeta", "agastache_blue_fortune", "monarda_scorpion"):  # at the centroids of each species' densest groups
        for centre, rad in densest(planting, sid):
            add("sound", "bees", centre, rad, SPECIES[sid]["flowering_months"], "sunny days, midday", f"bees on {SPECIES[sid]['common']}", "a steady hum close to the flowers")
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
    for sid in planting["plants"]["species_order"]:
        sc = SPECIES[sid]["scent"]
        if not sc or sid == "moss_mix":
            continue
        tod = "dusk" if "dusk" in sc else ("when brushed or trodden" if ("brushed" in sc or "trodden" in sc or "stepped" in sc or "crushed" in sc) else "warm days")
        if sid == "sporobolus_heterolepis":  # a matrix grass: its scent hangs over the whole south meadow
            for b in (-130, -95, -60):
                add("scent", sid, polar(site.c, b, 13.0), 6.0, SPECIES[sid]["flowering_months"], "warm afternoons", SPECIES[sid]["common"], sc)
            continue
        for centre, rad in densest(planting, sid):
            add("scent", sid, centre, rad, SPECIES[sid]["flowering_months"] or allyear, tod, SPECIES[sid]["common"], sc)
    for t in north["shrubs"]:
        if SPECIES[t["species"]]["scent"]:
            add("scent", t["species"], t["position_m"], 6.0, SPECIES[t["species"]]["flowering_months"], "mild winter days", SPECIES[t["species"]]["common"], SPECIES[t["species"]]["scent"])
    for cl in planting["climbers"]:
        if cl["species_id"] in CLIMBER_SCENT:
            note, months = CLIMBER_SCENT[cl["species_id"]]
            add("scent", cl["species_id"].replace("-", "_"), cl["position_m"], 4.0, months, "dusk" if "dusk" in note else "warm days", (f"climber on pier {cl['pier']}" if cl['pier'] else "climber at the hide's foot"), note + " (provisional)")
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
