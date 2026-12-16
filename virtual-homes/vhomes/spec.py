"""Seed -> house specification. Every random choice comes from ``numpy.random.default_rng(seed)``.

The spec is plain JSON (dicts, lists, floats) so it can be saved next to the scene and rebuilt exactly.
Roof geometry is described as rectangular *wings* in the format of property-model-pipeline's
``propmodel.roofgeom.Wing`` (centre, azimuth of the ridge, length, width, plate height, pitch, overhangs).
"""
from __future__ import annotations

import math

import numpy as np

from . import GENERATOR_VERSION

ROOF_TYPES = ("gable", "hip", "L", "T")   # next: dutch hip, gambrel, mansard, multi-wing
# L / T: the main wing plus a cross wing. Style = (main roof, cross-wing roof): gable/gable, hip/hip or hip/gable.
WING_STYLES = ("gable", "hip", "mixed")
WING_STYLE_WEIGHTS = (0.45, 0.25, 0.30)

# Approximate sRGB colours of common asphalt shingle blends (photos of manufacturer swatches, averaged).
SHINGLE_COLORS = {
    "charcoal": (66, 66, 68), "weathered_wood": (112, 100, 86), "driftwood": (128, 118, 104),
    "onyx_black": (40, 40, 42), "pewter_gray": (106, 108, 110), "barkwood": (90, 72, 58),
    "slate": (86, 94, 104), "hickory": (112, 84, 62), "hunter_green": (60, 74, 60), "shakewood": (126, 106, 84),
}
SIDING_COLORS = {
    "white": (232, 232, 228), "almond": (226, 214, 190), "clay": (196, 182, 160), "gray": (160, 164, 164),
    "pewter": (128, 132, 134), "sage": (150, 160, 136), "wedgewood_blue": (112, 132, 150), "tan": (196, 176, 146),
    "beige": (214, 200, 174), "red_barn": (140, 60, 50),
}
TRIM_COLORS = {"white": (240, 240, 236), "almond": (226, 214, 190), "black": (36, 36, 36), "bronze": (82, 66, 52)}

# Phone main cameras: 35 mm-equivalent focal length and the full-resolution 4:3 sensor output.
PHONES = {
    "iphone_15": {"equiv_mm": 26.0, "full_res": [4032, 3024]},
    "galaxy_s23": {"equiv_mm": 23.0, "full_res": [4000, 3000]},
    "pixel_8": {"equiv_mm": 25.0, "full_res": [4080, 3072]},
}
DRONES = {"mavic_3e": {"equiv_mm": 24.0, "full_res": [5280, 3956]}}

PITCH_WEIGHTS = {3: 0.04, 4: 0.12, 5: 0.15, 6: 0.18, 7: 0.14, 8: 0.12, 9: 0.08, 10: 0.07, 11: 0.04, 12: 0.06}

SCALE_MARKER_M = 0.6096          # 24 in square checkerboard, 8 x 8 squares of 3 in (crews carry one)

# Sioux Falls, SD area: virtual houses get a plausible (made-up) location for the GPS metadata only.
GEO_BOX = {"lat": (43.48, 43.60), "lon": (-96.82, -96.66), "alt": (430.0, 470.0)}


def _choice(rng, options, p=None):
    keys = list(options)
    return keys[int(rng.choice(len(keys), p=p))]


def _bearing(vec) -> float:
    return round(math.degrees(math.atan2(float(vec[0]), float(vec[1]))), 6) % 360.0


def _wing_set_ok(wings, styles) -> bool:
    """Accept a main + cross wing layout only if the roof builder makes the plain L / T roof it should.

    The cross wing's ridge stays at least 0.3 m under the main ridge (a one-storey wing on a two-storey house: under
    the main drip edge), the footprint is one polygon, no facet is split in pieces or hidden from above (except a
    lower wing's roof running on in under the main eave overhang), and the facet count is exactly
    main (2 gable / 4 hip) + cross wing (2 gable / 3 hip: its inner end dies under the main roof)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    from .geometry import rg, wing_rectangle

    fp = unary_union([Polygon(wing_rectangle(w)) for w in wings])
    if fp.geom_type != "Polygon":
        return False
    objs = [rg.Wing(**w) for w in wings]
    a = objs[0]
    tops = [w.eave_height + rg._ridge_rise(w) for w in objs]
    margin = 0.3 + (0.25 * a.pitch if styles[1] == "hip" else 0.0)   # a hip apex sits 0.25 m past the main ridge
    if tops[1] > tops[0] - margin:
        return False
    lower = objs[1].eave_height < a.eave_height - 0.5
    if lower and tops[1] > a.eave_height - a.pitch * a.eave_overhang - 0.3:
        return False
    try:
        model = rg.build(objs)
    except Exception:                               # noqa: BLE001 - a builder failure only rejects this layout
        return False
    want = {"gable": 2, "hip": 4}[styles[0]] + {"gable": 2, "hip": 3}[styles[1]]
    if len(model.facets) != want:
        return False
    for f in model.facets:
        if f.hidden_from_above and not (lower and f.wings == ["B"]):
            return False
        if f.poly.geom_type != "Polygon" or f.poly.area < 0.5 or f.poly.interiors:
            return False
    return True


def _cross_wing(rng, main: dict, roof_type: str, style: str, storeys: int, front_dir) -> dict | None:
    """Sample a cross wing for an L / T house (rejection sampling with the roof builder). None if nothing fits."""
    az = math.radians(main["azimuth"])
    u = np.array([math.sin(az), math.cos(az)])
    styles = {"gable": ("gable", "gable"), "hip": ("hip", "hip"), "mixed": ("hip", "gable")}[style]
    L, W = main["length"], main["width"]
    for _ in range(80):
        wb = round(W * float(rng.uniform(0.55, 0.85)), 2)       # cross wing width
        proj = round(float(rng.uniform(3.0, 7.5)), 2)          # how far the wing stands out from the main wall
        sdir = front_dir if rng.random() < 0.65 else -front_dir  # toward the street (garage, front room) or the yard
        p12 = round(main["pitch"] * 12)
        if rng.random() < 0.3 and styles[1] == "gable":          # a hip cross wing keeps the main pitch (see below)
            p12 = int(np.clip(p12 + int(rng.choice([-2, -1, 1, 2])), 3, 12))
        plate = main["eave_height"]
        if storeys == 2 and rng.random() < 0.6:                 # one-storey garage / family room on a two-storey house
            plate = round(float(rng.uniform(2.90, 3.40)), 2)
        if roof_type == "L":
            # the cross wing's side eave stays >= 0.3 m inside the main wing's end wall: a flush end (side wall in line
            # with the main end wall) runs one wing's overhang over the other's and the two derivations of the
            # answer key no longer agree on those edges
            main_end_oh = main["eave_overhang"] if styles[0] == "hip" else main["rake_overhang"]
            inset = main_end_oh + main["eave_overhang"] + float(rng.uniform(0.3, 1.5))
            ub = float(rng.choice([-1.0, 1.0])) * (L / 2 - wb / 2 - inset)
        else:
            ub = float(rng.uniform(-1.0, 1.0)) * max(0.0, L / 2 - wb / 2 - 1.5) * 0.5
        # gable cross wing: its inner end wall stands one rake overhang short of the main wing's centre line, so the
        # inner overhang ends on that line and the whole inner gable lies under the main roof.
        # hip cross wing (same pitch as the main wing): its ridge ends in a hip apex half its width in from the inner
        # wall, so the inner end runs across the main ridge and the apex sits 0.25 m behind it; the inner hip then runs
        # parallel to, and below, the main back slope (an apex in front of the ridge can stand out of the main roof)
        inner = main["rake_overhang"] if styles[1] == "gable" else -(wb / 2 + 0.25)
        outer = W / 2 + proj
        c = np.array([main["cx"], main["cy"]]) + u * ub + sdir * (inner + outer) / 2
        # same plate, other pitch: the overhang is sized so both drip edges sit at one height (one fascia line, as
        # framed); unequal drip heights leave few-cm sloped stubs where the eaves meet
        eave_oh = main["eave_overhang"]
        if plate == main["eave_height"] and p12 / 12.0 != main["pitch"]:
            eave_oh = main["eave_overhang"] * main["pitch"] / (p12 / 12.0)
        wing = {
            "id": "B", "type": styles[1], "cx": float(c[0]), "cy": float(c[1]), "azimuth": _bearing(sdir),
            "length": round(outer - inner, 4), "width": wb, "eave_height": plate, "pitch": p12 / 12.0,
            "eave_overhang": eave_oh, "rake_overhang": main["rake_overhang"],
        }
        main_w = dict(main, type=styles[0])
        if _wing_set_ok([main_w, wing], styles):
            return {"main": main_w, "wing": wing, "projection_m": proj,
                    "toward": "front" if float(np.dot(sdir, front_dir)) > 0 else "back"}
    return None


def make_spec(seed: int, house_id: str | None = None, roof_type: str = "gable", wing_style: str | None = None) -> dict:
    """Return the full specification of one virtual house (deterministic in ``seed``, ``roof_type`` and ``wing_style``).

    ``roof_type`` is one of ROOF_TYPES. ``wing_style`` (L / T only) is one of WING_STYLES; None draws it from the seed.
    A gable house of a given seed is the same house whatever else is added: a hip house only changes the roof type,
    and the L / T cross wing and its style come from a second random stream, the main wing keeping every draw of the
    gable spec (only its length is shortened)."""
    if roof_type not in ROOF_TYPES:
        raise NotImplementedError(f"roof type {roof_type!r} is not built yet (available: {ROOF_TYPES})")
    if wing_style is not None and (roof_type not in ("L", "T") or wing_style not in WING_STYLES):
        raise ValueError(f"wing_style {wing_style!r} needs roof_type L or T and one of {WING_STYLES}")
    rng = np.random.default_rng(seed)
    house_id = house_id or f"house_{seed:03d}"

    storeys = int(rng.choice([1, 2], p=[0.6, 0.4]))
    if storeys == 1:
        area = rng.uniform(111.0, 223.0)                    # 1200-2400 ft2 on one floor
        plate = rng.uniform(2.90, 3.40)                     # wall plate above grade (incl. 0.3-0.6 m foundation)
    else:
        area = rng.uniform(84.0, 149.0)                     # 900-1600 ft2 per floor
        plate = rng.uniform(5.70, 6.30)
    aspect = rng.uniform(1.3, 2.0)
    width = round(math.sqrt(area / aspect), 2)
    length = round(width * aspect, 2)
    pitch12 = int(_choice(rng, PITCH_WEIGHTS, p=np.array(list(PITCH_WEIGHTS.values())) / sum(PITCH_WEIGHTS.values())))
    eave_oh = round(rng.uniform(0.30, 0.60), 2)
    rake_oh = round(rng.uniform(0.30, 0.60), 2)
    ridge_az = float(rng.choice([0.0, 90.0]))
    if rng.random() < 0.3:
        ridge_az += round(rng.uniform(-20.0, 20.0), 1)
    front_side = str(rng.choice(["+v", "-v"]))            # eave side facing the street (front door, driveway)

    wings = [{
        "id": "A", "type": "hip" if roof_type == "hip" else "gable", "cx": 0.0, "cy": 0.0,
        "azimuth": ridge_az % 360.0, "length": length, "width": width, "eave_height": round(plate, 2),
        "pitch": pitch12 / 12.0, "eave_overhang": eave_oh, "rake_overhang": rake_oh,
    }]
    plan = None
    if roof_type in ("L", "T"):
        rng2 = np.random.default_rng([int(seed), 0x4C54])     # cross-wing stream: the main-wing draws stay as above
        style = wing_style or _choice(rng2, dict.fromkeys(WING_STYLES), p=np.array(WING_STYLE_WEIGHTS))
        a = math.radians(wings[0]["azimuth"])
        v_dir = np.array([-math.cos(a), math.sin(a)])
        front_dir = v_dir if front_side == "+v" else -v_dir
        main = dict(wings[0], length=round(max(length * float(rng2.uniform(0.75, 0.90)), 1.25 * width), 2))
        made = _cross_wing(rng2, main, roof_type, style, storeys, front_dir)
        if made is None:                                       # never seen in tests; a plain gable/hip is not an L
            raise RuntimeError(f"seed {seed}: no {roof_type} layout passed the roof builder checks")
        wings = [made["main"], made["wing"]]
        plan = {"wing_style": style, "cross_wing_toward": made["toward"],
                "cross_wing_projection_m": made["projection_m"]}

    ridge_vent = bool(rng.random() < 0.5)
    details = {
        "ridge_vent": ridge_vent,
        "box_vents": 0 if ridge_vent else int(rng.integers(2, 7)),
        "pipe_boots": int(rng.integers(1, 5)),
        "chimneys": 0, "skylights": 0,                      # step 3
    }

    tod = _choice(rng, {"morning": 0, "midday": 0, "afternoon": 0})
    sun_az = {"morning": rng.uniform(95, 140), "midday": rng.uniform(160, 200), "afternoon": rng.uniform(220, 265)}[tod]
    sun_el = {"morning": rng.uniform(15, 35), "midday": rng.uniform(45, 65), "afternoon": rng.uniform(20, 45)}[tod]

    shingle = _choice(rng, SHINGLE_COLORS)
    siding = _choice(rng, SIDING_COLORS)
    trim = _choice(rng, TRIM_COLORS, p=[0.7, 0.15, 0.08, 0.07])
    out = {
        "schema": "vhomes.spec/1",
        "generator_version": GENERATOR_VERSION,
        "house_id": house_id,
        "seed": int(seed),
        "roof_type": roof_type,
        "storeys": storeys,
        "front_side": front_side,
        "wings": wings,
        "materials": {
            "shingle_style": _choice(rng, {"architectural": 0, "three_tab": 0}, p=[0.75, 0.25]),
            "shingle_color_name": shingle, "shingle_color": list(SHINGLE_COLORS[shingle]),
            "siding_color_name": siding, "siding_color": list(SIDING_COLORS[siding]),
            "trim_color_name": trim, "trim_color": list(TRIM_COLORS[trim]),
            "gutter_color": list(TRIM_COLORS[trim]) if trim != "black" else [36, 36, 36],
            "siding_exposure_m": float(rng.choice([0.1016, 0.1270, 0.1778])),   # 4, 5, 7 in laps
            "foundation_height_m": round(float(rng.uniform(0.25, 0.55)), 2),
        },
        "details": details,
        "site": {
            "lat": round(float(rng.uniform(*GEO_BOX["lat"])), 6),
            "lon": round(float(rng.uniform(*GEO_BOX["lon"])), 6),
            "ground_alt_m": round(float(rng.uniform(*GEO_BOX["alt"])), 1),
            "lawn_half_size_m": 40.0,
        },
        "lighting": {"time_of_day": tod, "sun_azimuth_deg": round(float(sun_az), 1),
                     "sun_elevation_deg": round(float(sun_el), 1),
                     "air_density": round(float(rng.uniform(0.8, 1.6)), 2),
                     "aerosol_density": round(float(rng.uniform(0.6, 2.5)), 2)},
        "capture": {"phone": _choice(rng, PHONES), "drone": "mavic_3e"},
        "scale_marker_m": SCALE_MARKER_M,
        "trees": [],                                        # step 3: partial occlusion
    }
    if plan is not None:
        out["plan"] = plan
    return out
