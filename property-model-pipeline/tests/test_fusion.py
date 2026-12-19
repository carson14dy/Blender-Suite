import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
import pytest
from propmodel.roofgeom import Wing, build
from propmodel import fusion

TRUE = dict(id="M", type="hip", cx=1.0, cy=-0.5, azimuth=12.0, length=14.0, width=9.0,
            eave_height=2.9, pitch=0.5, eave_overhang=0.45, rake_overhang=0.45)


def synth_lidar(w, n=400, noise=0.08, seed=1):
    rng = np.random.default_rng(seed)
    m = build([w])
    minx, miny, maxx, maxy = m.roof_outline().bounds
    pts = []
    while len(pts) < n:
        x, y = rng.uniform(minx, maxx), rng.uniform(miny, maxy)
        z = m.surface_z([[x, y]])[0]
        if not np.isnan(z):
            pts.append([x, y, z + rng.normal(0, noise)])
    return np.array(pts)


def test_fit_recovers_truth_from_lidar_and_outline():
    truth = Wing(**TRUE)
    pts = synth_lidar(truth)
    outline = list(truth.roof_outline().exterior.coords)[:-1]
    start = dict(TRUE, cx=0, cy=0, azimuth=8.0, length=13.0, width=9.8, eave_height=3.3, pitch=0.42)
    spec = {"wings": [start], "free": ["M.cx", "M.cy", "M.azimuth", "M.length", "M.width", "M.eave_height", "M.pitch"]}
    obs = [{"target": "roof_z", "points": pts.tolist(), "sigma": 0.08, "source": "lidar"},
           {"target": "outline", "polygon": outline, "sigma": 0.1, "source": "trace"}]
    res = fusion.fit(spec, obs)
    # every estimate must be within 3 reported sigma of the truth (honest uncertainty)
    for name, true in (("M.length", 14.0), ("M.width", 9.0), ("M.pitch", 0.5), ("M.azimuth", 12.0),
                       ("M.eave_height", 2.9), ("M.cx", 1.0), ("M.cy", -0.5)):
        est = res["params"][name]
        assert abs(est["value"] - true) < 3 * est["sigma"] + 1e-3, (name, est, true)
    assert res["params"]["M.pitch"]["sigma"] < 0.01
    true_area = build([truth]).roof_area()
    assert res["measurements"]["roof.area"] == pytest.approx(true_area, rel=0.01)
    assert 0 < res["measurement_sigma"]["roof.area"] < 0.02 * true_area


def test_conflicting_past_report_is_flagged():
    truth = Wing(**TRUE)
    true_area = build([truth]).roof_area()
    pts = synth_lidar(truth)
    spec = {"wings": [TRUE], "free": ["M.length", "M.width", "M.pitch", "M.eave_height"]}
    obs = [{"target": "roof_z", "points": pts.tolist(), "sigma": 0.08, "source": "lidar"},
           {"target": "M.length", "value": "45.93ft", "sigma": "1in", "source": "tape"},
           {"target": "roof.area", "value": f"{true_area * 0.8 * 10.7639:.0f} sqft", "sigma": "1%",
            "source": "2009 report", "kind": "past_report"}]
    res = fusion.fit(spec, obs)
    flags = {r["source"]: r["flag"] for r in res["residuals"]}
    assert flags["2009 report"] == "EXCLUDED"
    assert flags["tape"] == "ok"
    # robust fit is not dragged far by the blunder
    assert res["measurements"]["roof.area"] == pytest.approx(true_area, rel=0.03)


def test_units_parsing():
    assert fusion.parse_value("roof.area", "25.5 squares") == pytest.approx(2550 / 10.7639104, rel=1e-6)
    assert fusion.parse_value("M.pitch", "6/12") == pytest.approx(0.5)
    assert fusion.parse_value("M.length", "42' 6\"") == pytest.approx(12.954, abs=1e-6)
    assert fusion.parse_sigma("roof.area", "2%", 100.0) == pytest.approx(2.0)


def test_snooping_excludes_blunder_and_keeps_answer():
    truth = Wing(**TRUE)
    true_area = build([truth]).roof_area()
    pts = synth_lidar(truth)
    spec = {"wings": [TRUE], "free": ["M.length", "M.width", "M.pitch", "M.eave_height"]}
    obs = [{"target": "roof_z", "points": pts.tolist(), "sigma": 0.08, "source": "lidar"},
           {"target": "roof.area", "value": true_area * 0.75, "sigma": "1%", "source": "old"}]
    res = fusion.fit(spec, obs)
    assert [o["source"] for o in res["excluded"]] == ["old"]
    assert res["measurements"]["roof.area"] == pytest.approx(true_area, rel=0.005)


def test_chained_ties_form_one_group():
    ps = fusion.ParamSpace([dict(id="A"), dict(id="B"), dict(id="C")], ["A.pitch", "B.pitch", "C.pitch"],
                           ties=[["A.pitch", "B.pitch"], ["B.pitch", "C.pitch"]])
    assert len(ps.groups) == 1 and sorted(ps.groups[0]) == ["A.pitch", "B.pitch", "C.pitch"]


def test_outline_rms_reports_true_distance():
    truth = Wing(**TRUE)
    outline = list(truth.roof_outline().exterior.coords)[:-1]
    shifted = [[x + 0.2, y] for x, y in outline]   # 0.2 m east: mean boundary distance ~0.1 m
    spec = {"wings": [TRUE], "free": []}
    res = fusion.fit(spec, [{"target": "outline", "polygon": shifted, "sigma": 0.25, "source": "trace"}])
    row = res["residuals"][0]
    assert 0.05 < row["rms_m"] < 0.2


# --- a lower wing against a taller wall: its inner end is hidden under the taller roof's overhang -------------------
_HOUSE = {"id": "M", "type": "hip", "cx": 0.0, "cy": 0.0, "azimuth": 0.0, "length": 14.0, "width": 10.0,
          "eave_height": 5.6, "pitch": 0.5, "eave_overhang": 0.5, "rake_overhang": 0.5}
_GARAGE = {"id": "G", "type": "gable", "cx": 9.0, "cy": -1.0, "azimuth": 90.0, "length": 8.0, "width": 7.0,
           "eave_height": 2.7, "pitch": 5 / 12, "eave_overhang": 0.45, "rake_overhang": 0.3}


def _garage_obs():
    from shapely.ops import unary_union
    truth = [Wing.from_dict(_HOUSE), Wing.from_dict(_GARAGE)]
    m = build(truth)
    rng = np.random.default_rng(3)
    roof = m.roof_outline()
    x0, y0, x1, y1 = roof.bounds
    xy = np.column_stack([rng.uniform(x0, x1, 4000), rng.uniform(y0, y1, 4000)])
    z = m.surface_z(xy)
    ok = np.isfinite(z)
    pts = np.column_stack([xy[ok], z[ok] + rng.normal(0, 0.05, ok.sum())])[::4]
    walls = unary_union([w.wall_polygon() for w in truth])
    return m, [{"target": "roof_z", "points": pts.tolist(), "sigma": 0.1, "source": "lidar"},
               {"target": "outline", "which": "footprint", "polygon": list(walls.exterior.coords)[:-1], "sigma": 0.25,
                "source": "city walls"}]


def _garage_spec(abut):
    # the S3 start: the garage drawn 0.66 m short of the house wall, as in the roofer benchmark
    g = dict(_GARAGE, cx=9.45, length=7.1)
    spec = {"wings": [dict(_HOUSE), g],
            "free": [f"{w}.{k}" for w in ("M", "G") for k in ("cx", "cy", "azimuth", "length", "width", "eave_height", "pitch")]}
    if abut:
        spec["abut"] = [["G", "M"]]
    return spec


def _gap(params):
    m_east = params["M.cx"]["value"] + params["M.width"]["value"] / 2
    g_west = params["G.cx"]["value"] - params["G.length"]["value"] / 2
    return g_west - m_east


def test_hidden_wing_end_floats_without_abut_and_is_flagged():
    truth, obs = _garage_obs()
    spec = _garage_spec(abut=False)
    fit = fusion.fit(spec, obs)
    assert _gap(fit["params"]) > 0.3                      # nothing observes that end: the start gap stays
    gaps = fusion.abut_gaps(spec["wings"])
    assert [(g["wing"], g["to"]) for g in gaps] == [("G", "M")] and gaps[0]["gap_m"] == pytest.approx(0.9, abs=0.01)


def test_abut_puts_the_wing_on_the_wall_and_restores_step_flashing():
    truth, obs = _garage_obs()
    fit = fusion.fit(_garage_spec(abut=True), obs)
    assert abs(_gap(fit["params"])) < 0.05
    want = truth.measurements()["edge.sidewall"]
    assert want > 5.0
    assert fit["measurements"]["edge.sidewall"] == pytest.approx(want, rel=0.1)
    assert fusion.abut_gaps([_HOUSE, _GARAGE]) == []          # the true garage touches the wall: nothing to flag


def test_spec_abut_is_never_excluded_as_a_blunder():
    # nothing free can close the gap, so the abut row is the worst residual (30 sigma): data snooping must leave the
    # spec constraint alone (it used to pop an index past the observation list and crash)
    truth, obs = _garage_obs()
    spec = _garage_spec(abut=True)
    spec["free"] = ["G.width", "G.pitch", "G.eave_height"]
    fit = fusion.fit(spec, obs)
    assert not any(str(o.get("source", "")).startswith("spec abut") for o in fit["excluded"])
    row = next(r for r in fit["residuals"] if r["target"] == "abut.G.M")
    assert row["residual_sigma"] > 20


def test_measured_drip_edge_is_matched_to_its_own_wing():
    # the house's east eave runs above the garage roof (LiDAR sees it end to end), but in plan the garage roof covers
    # it, so it is not on the union outline: matched there, the edge pushes the garage off the wall
    wings = [Wing.from_dict(_HOUSE), Wing.from_dict(_GARAGE)]
    x0, y0, x1, y1 = wings[0].roof_outline().bounds
    edge = {"target": "outline", "which": "roof_outline", "segments": [[[x1, y0 + 1], [x1, y1 - 1]]],
            "sigma": 0.05, "source": "drip", "kind": "lidar_drip"}
    union = fusion.Predictor(fusion.prepare([edge])).residuals(wings, {})[0]
    own = fusion.Predictor(fusion.prepare([dict(edge, wings=["M"])])).residuals(wings, {})[0]
    assert np.max(np.abs(own)) < 1e-6
    assert np.max(np.abs(union)) > 5


def test_edge_observations_carry_their_wing():
    from propmodel import edges
    res = {"edges": [{"status": "measured", "drip_segment": [[0, 0], [5, 0]], "sigma_m": 0.04, "facet": "F1",
                      "kind": "eave", "index": 0, "offset_m": 0.01, "stations": 12, "wings": ["M"]}]}
    assert edges.edge_observations(res)[0]["wings"] == ["M"]


def test_crossing_wings_are_not_flagged_as_stopping_short():
    # an L: the cross wing runs 3.5 m into the main wing. With the main wing fitted a few cm lower, its long side
    # passes 0.4 m from the cross wing's wall, but nothing stops short and an abut there would invent step flashing
    main = {"id": "M", "type": "gable", "cx": 0.0, "cy": 0.0, "azimuth": 90.0, "length": 16.0, "width": 9.0,
            "eave_height": 2.75, "pitch": 0.5, "eave_overhang": 0.45, "rake_overhang": 0.3}
    cross = {"id": "W", "type": "gable", "cx": 4.0, "cy": -6.0, "azimuth": 0.0, "length": 10.0, "width": 7.0,
             "eave_height": 2.8, "pitch": 0.5, "eave_overhang": 0.45, "rake_overhang": 0.3}
    assert 0.02 < fusion.abut_distance(main, cross) < 1.5        # the false alarm the overlap test removes
    assert fusion.abut_gaps([main, cross]) == []
    assert fusion.abut_gaps([_HOUSE, dict(_GARAGE, cx=9.45, length=7.1)])  # the real gap is still flagged
