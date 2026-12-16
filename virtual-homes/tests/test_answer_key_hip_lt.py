"""Hip, L and T houses.

Hip: closed-form hand calculation. One rectangular wing, every plane at pitch p, overhang e on all four sides
(hip ends use the eave overhang). With the roof outline L' = L + 2e by W' = W + 2e (L' > W'):
    plan area      L' W'
    roof area      L' W' sqrt(1 + p^2)              (every plane has the same pitch)
    eaves          2 (L' + W')
    ridge          L' - W'
    hips           4 (W'/2) sqrt(2 + p^2)           (plan run (W'/2) sqrt 2, rise p W'/2)
    facets         2 trapezoids (2L' - W') W'/4 sqrt(1 + p^2), 2 triangles W'^2/4 sqrt(1 + p^2)

L / T: a main wing plus a cross wing. The roof builder and the answer key's independent derivation must agree
(``cross_check``), for every wing style and many seeds; the roof is the plain L / T it should be (facet counts,
valleys or, for a lower cross wing, a wall flashing); the plan area is the union of the roof outlines (plus, for a
lower wing, its roof running on under the upper overhang); the gable house of the same seed keeps its main-wing draws.
"""
import json
import math
import os
import sys

import pytest
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from vhomes import answer_key as A, geometry as G, rigs as R, spec as S  # noqa: E402

FT, FT2 = 0.3048, 0.3048 ** 2


def hip_hand(w):
    e, p = w["eave_overhang"], w["pitch"]
    L, W = w["length"] + 2 * e, w["width"] + 2 * e
    k = math.sqrt(1 + p * p)
    return {"plan_ft2": L * W / FT2, "area_ft2": L * W * k / FT2, "eave": 2 * (L + W) / FT, "ridge": (L - W) / FT,
            "hip": 4 * (W / 2) * math.sqrt(2 + p * p) / FT, "trap_ft2": (2 * L - W) * W / 4 * k / FT2,
            "tri_ft2": W * W / 4 * k / FT2, "footprint_ft2": w["length"] * w["width"] / FT2, "pitch_x12": 12 * p}


@pytest.mark.parametrize("seed", range(1, 41))
def test_hip_matches_hand_calculation(seed):
    spec = S.make_spec(seed, roof_type="hip")
    w = spec["wings"][0]
    assert w["type"] == "hip" and len(spec["wings"]) == 1
    key = A.compute(G.build_house(spec))
    h = hip_hand(w)
    t, lf = key["totals"], key["lines_ft"]
    assert t["roof_plan_area_ft2"] == pytest.approx(h["plan_ft2"], rel=1e-9)
    assert t["roof_area_ft2"] == pytest.approx(h["area_ft2"], rel=1e-9)
    assert t["footprint_area_ft2"] == pytest.approx(h["footprint_ft2"], rel=1e-9)
    assert lf["eave"] == pytest.approx(h["eave"], rel=1e-9)
    assert lf["ridge"] == pytest.approx(h["ridge"], rel=1e-9)
    assert lf["hip"] == pytest.approx(h["hip"], rel=1e-9)
    for k in ("rake", "valley", "transition", "step_flashing", "headwall", "top_edge", "penetration"):
        assert lf[k] == 0.0
    areas = sorted(f["area_ft2"] for f in key["facets"])
    assert areas == pytest.approx([h["tri_ft2"]] * 2 + [h["trap_ft2"]] * 2, rel=1e-9)
    assert all(f["pitch_x12"] == pytest.approx(h["pitch_x12"], abs=1e-9) for f in key["facets"])
    m = key["materials"]
    assert m["drip_edge_ft"] == pytest.approx(h["eave"], rel=1e-9)
    assert m["ridge_cap_ft"] == pytest.approx(h["ridge"] + h["hip"], rel=1e-9)
    assert key["cross_check"]["status"].startswith("agree")
    json.dumps(key)


def test_hip_keeps_the_gable_draws():
    for seed in range(1, 21):
        g, h = S.make_spec(seed), S.make_spec(seed, roof_type="hip")
        assert {**g["wings"][0], "type": "hip"} == h["wings"][0]
        assert g["details"] == h["details"] and g["front_side"] == h["front_side"]


def _outline_union(spec):
    return unary_union([G.rg.Wing(**w).roof_outline() for w in spec["wings"]])


STYLES = [(rt, st) for rt in ("L", "T") for st in S.WING_STYLES]


@pytest.mark.parametrize("roof_type,style", STYLES)
def test_l_t_answer_key_agrees_with_builder(roof_type, style):
    for seed in range(1, 26):
        spec = S.make_spec(seed, roof_type=roof_type, wing_style=style)
        main, cross = spec["wings"]
        assert spec["plan"]["wing_style"] == style
        key = A.compute(G.build_house(spec))                  # raises if the two derivations disagree
        assert key["cross_check"]["status"].startswith("agree")
        want = {"gable": 2, "hip": 4}[main["type"]] + {"gable": 2, "hip": 3}[cross["type"]]
        assert len(key["facets"]) == want, seed
        lf, t = key["lines_ft"], key["totals"]
        assert lf["valley"] > 0 or lf["headwall"] + lf["step_flashing"] > 0, seed   # the wings meet somewhere
        union = _outline_union(spec).area
        if cross["eave_height"] == main["eave_height"]:
            assert lf["valley"] > 0, seed
            assert t["roof_plan_area_ft2"] == pytest.approx(union / FT2, rel=1e-6)
        else:   # a lower wing's roof runs on in under the upper overhang (real roofing, counted twice in plan)
            a, b = (G.rg.Wing(**w) for w in spec["wings"])
            under = b.roof_outline().intersection(a.roof_outline()).difference(a.wall_polygon())
            assert union / FT2 - 1e-6 <= t["roof_plan_area_ft2"] <= (union + under.area) / FT2 + 1e-6
        walls = unary_union([Polygon(G.wing_rectangle(w)) for w in spec["wings"]])
        assert walls.geom_type == "Polygon"
        assert t["footprint_area_ft2"] == pytest.approx(walls.area / FT2, rel=1e-6)
        assert walls.area < 0.97 * walls.minimum_rotated_rectangle.area      # really an L / T, not a rectangle
        for f in key["facets"]:
            assert 0.0 <= f["azimuth_deg"] < 360.0


def test_l_t_styles_and_shapes():
    for seed in range(1, 31):
        for rt in ("L", "T"):
            spec = S.make_spec(seed, roof_type=rt)
            main, cross = spec["wings"]
            assert spec["plan"]["wing_style"] in S.WING_STYLES
            assert (main["type"], cross["type"]) == {"gable": ("gable", "gable"), "hip": ("hip", "hip"),
                                                     "mixed": ("hip", "gable")}[spec["plan"]["wing_style"]]
            # the cross wing runs square to the main ridge and stands out from the main wall by its projection
            assert (cross["azimuth"] - main["azimuth"]) % 180.0 == pytest.approx(90.0, abs=1e-6)
            assert 3.0 <= spec["plan"]["cross_wing_projection_m"] <= 7.5
            # T: the cross wing's centre line stays within the middle half of the main wing; L: near one end
            az = math.radians(main["azimuth"])
            ub = abs((cross["cx"] - main["cx"]) * math.sin(az) + (cross["cy"] - main["cy"]) * math.cos(az))
            room = main["length"] / 2 - cross["width"] / 2
            if rt == "T":
                assert ub <= 0.5 * room + 1e-9
            else:
                assert ub >= room - main["rake_overhang"] - main["eave_overhang"] - 1.5 - 1e-9


def test_lower_cross_wings_occur():
    lower = sum(S.make_spec(s, roof_type="L")["wings"][1]["eave_height"] < S.make_spec(s)["wings"][0]["eave_height"]
                for s in range(1, 61))
    assert lower > 5                               # one-storey wings on two-storey houses are part of the mix


def test_l_t_keeps_the_gable_draws():
    keep = ("azimuth", "width", "eave_height", "pitch", "eave_overhang", "rake_overhang", "cx", "cy")
    for seed in range(1, 21):
        g = S.make_spec(seed)
        for rt in ("L", "T"):
            s = S.make_spec(seed, roof_type=rt)
            assert {k: s["wings"][0][k] for k in keep} == {k: g["wings"][0][k] for k in keep}
            assert s["wings"][0]["length"] <= g["wings"][0]["length"]
            assert s["details"] == g["details"] and s["front_side"] == g["front_side"]
            assert s["storeys"] == g["storeys"]


def test_l_t_deterministic_and_style_choice():
    for rt in ("L", "T"):
        assert S.make_spec(7, roof_type=rt) == S.make_spec(7, roof_type=rt)
        a = G.build_house(S.make_spec(7, roof_type=rt))
        b = G.build_house(S.make_spec(7, roof_type=rt))
        assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    seen = {S.make_spec(s, roof_type="L")["plan"]["wing_style"] for s in range(1, 41)}
    assert seen == set(S.WING_STYLES)


def test_bad_arguments():
    with pytest.raises(NotImplementedError):
        S.make_spec(1, roof_type="gambrel")
    with pytest.raises(ValueError):
        S.make_spec(1, roof_type="gable", wing_style="hip")
    with pytest.raises(ValueError):
        S.make_spec(1, roof_type="L", wing_style="dutch")


@pytest.mark.parametrize("roof_type", ["hip", "L", "T"])
def test_details_markers_and_cameras_clear_the_house(roof_type):
    for seed in range(1, 11):
        spec = S.make_spec(seed, roof_type=roof_type)
        h = G.build_house(spec)
        roof = _outline_union(spec)
        planes = {f["id"]: f["plane"] for f in h["facets"]}
        for d in h["details"]:
            a, b, c = planes[d["facet"]]
            x, y, z = d["center"]
            assert z == pytest.approx(a * x + b * y + c, abs=1e-9)
        ground = next(m for m in h["markers"] if m["id"] == "ground")
        assert roof.distance(Point(ground["center"][:2])) > 1.0          # the ground board lies in the open
        for rv in h["ridge_vents"]:
            assert roof.contains(Point(rv["p0"][:2])) and roof.contains(Point(rv["p1"][:2]))
            assert rv["length_m"] > 0.5
        cams = R.make_cameras(h, long_side=640)["cameras"]
        for c in cams:
            if c["rig"] == "ground":
                assert roof.distance(Point(c["pose"]["center"][:2])) > 3.0, (seed, c["image"])
        nadir = [c for c in cams if c.get("shot") == "nadir"]
        corners = [(x, y, h["heights"]["plate_m"]) for g in G.rg._polys(roof) for x, y in g.exterior.coords]
        for p in corners:                                                    # the mapping grid covers the roof
            seen = 0
            for c in nadir:
                uv, z = R.project([p], c)
                k = c["intrinsics"]
                seen += bool(z[0] > 0 and 0 <= uv[0, 0] < k["width"] and 0 <= uv[0, 1] < k["height"])
            assert seen >= 2, (seed, p)
