---
name: virtual-homes
description: Generate seeded virtual test houses in Blender with an exact roof-measurement answer key (facet areas, pitch, azimuth, ridge/hip/valley/eave/rake/flashing lengths, squares, counts, drip edge, starter, ridge cap, valley metal, ice-and-water) and realistic phone, on-roof and drone photo sets with ground-truth camera poses, for grading photogrammetry / roof-measurement pipelines and training Gaussian-splat show models (NVIDIA 3DGRUT / 3DGUT).
---

# Virtual test homes (answer-keyed)

Each house is rebuilt exactly from one integer seed. The answer key is computed from the generated 3-D roof
geometry by an independent module and must agree with the roof builder's own numbers before it is written; the
Blender roof mesh is re-measured in Blender and must equal the key (float32, ~1e-8 relative).

The house spec, exact geometry and answer key (`vhomes.spec`, `vhomes.geometry`, `vhomes.answer_key`) live in the
roof-reports repository (`virtual-homes/` there), checked out next to this one or named by `ROOF_REPORTS`; this
folder keeps the Blender side (camera rigs, scene, renders, lens effects) and `vhomes/__init__.py` joins the two.

## Run

```bash
pip install bpy==5.3.0 numpy shapely pillow          # Python 3.13 (property-model-pipeline tests also need scipy, matplotlib)
python3 virtual-homes/scripts/make_house.py --seed 1 --out virtual_homes                       # full res, all rigs
python3 virtual-homes/scripts/make_house.py --seed 1 --out vh --long-side 1440 --samples 64    # 1080p-class pass
python3 virtual-homes/scripts/make_house.py --seed 1 --out vh --max-per-rig 3 --long-side 480 --samples 8 --device cpu  # smoke test
python3 virtual-homes/scripts/make_house.py --seed 4 --roof-type L --out vh            # roof types: gable, hip, L, T
python3 virtual-homes/scripts/make_house.py --seed 4 --roof-type T --wing-style mixed --out vh   # L/T: gable, hip, mixed
python3 virtual-homes/scripts/export_colmap.py vh/house_001          # COLMAP text dataset for 3DGRUT / 3DGUT
python3 -m pytest -q virtual-homes/tests
```

Output: `house_NNN/{answer_key.json, cameras.json, house.json, scene.blend, render_log.json, renders/{ground,roof,drone}/*.png}`.

## What is in each file

* `answer_key.json`: per facet area (m², ft²), pitch (x/12, degrees), azimuth; totals (area, squares, plan
  area, footprint, predominant pitch); every roof line with its kind and length (ft); counts (box vents, pipe
  boots, skylights, chimneys, ridge vent ft); materials (drip edge, starter, ridge cap, valley metal, step and
  headwall flashing, ice-and-water per IRC R905.1.2 with 36 in rolls); scale-marker corners; builder cross-check.
* `cameras.json`: per image the true pose (world->camera R, t, quaternion; camera centre; Blender matrix), OPENCV
  intrinsics of the final image (the PNG really carries that distortion), exposure / blur / noise applied, and
  device metadata with realistic GPS / compass error (never ground truth).
* Frame: x east, y north, z up, metres, origin = house centre at grade; `geo_origin` maps it to lat/lon.

## Render profile (RTX PRO 6000)

The rig photos are photogrammetry / training views, so `make_house.py` renders them with the DATASET tier of
`property-model-pipeline/scripts/blender/render_rtx6000.py`, imported by path (one copy; `vhomes/blender_scene.py`
`load_profile()`). Needs Blender 4.2 or newer, tested on 5.3.0: run `blender --version` first.

* Cycles on OptiX only (every OptiX device on, CPU devices off), persistent data on, auto tile off, adaptive
  sampling 0.01, OIDN RGB_ALBEDO_NORMAL on the GPU with ACCURATE prefilter, GPU compositor, AgX with "AgX - Medium
  High Contrast", raw PNG 16-bit RGBA, viewport preview 128 with preview denoising.
* Dataset tier: the image size (`--long-side`) and `--samples` are yours; the profile does not force 4K / 1024.
  The final photos stay 8-bit RGB (`post.finish` adds the lens model, blur and noise).
* `--device gpu`: OptiX only, exit 4 with no OptiX GPU. `--device cpu` and `auto` without a GPU are previews.
* A beauty or hero image of a house (4K, 1024 samples) is a different job: use the beauty tier, e.g.
  `blender -b scene.blend --python property-model-pipeline/scripts/blender/render_rtx6000.py -- [--heavy] [--post] [--animation]`.
* Exempt: measurement and check renders (flat emission ids, 1-sample check passes, synthetic sensors).

## Rigs

* ground: ~40 phone photos walking around the house at eye height, 4-12 m outside the eaves.
* roof: ~60 phone photos standing on every walkable facet (<= 8/12; ladder shots from the eave on steeper ones):
  down-slope, across, up-slope, detail and feet shots.
* drone: nadir lawn-mower grid at 35 m with 75 % overlap plus two oblique orbits (25 m and 12 m).

## Roof types

* `gable` (default) and `hip`: one rectangular wing. A hip house is the gable house of the same seed with a hip
  roof (every plane at one pitch, the eave overhang on all four sides).
* `L` and `T`: the main wing (the gable draws, shortened to 75-90 %) plus a cross wing 55-85 % as wide, standing
  3-7.5 m out from the front (65 %) or back wall. `--wing-style` sets the roofs: `gable` (both), `hip` (both) or
  `mixed` (hip main, gable cross wing); left out, the seed draws it (45 / 25 / 30 %). L puts the cross wing near
  one end of the main wing, T near its middle. On a two-storey house the cross wing is one storey 60 % of the time;
  its ridge then stays under the main drip edge and its roof runs on in under the main overhang (real roofing,
  hidden from above). A gable cross wing may differ from the main pitch by 1-2/12; its overhang is then sized so the
  two drip edges sit at one height. The cross wing and its style come from a second random stream, so every other
  draw of the seed (pitch, storeys, colours, details, lighting, cameras' stream) stays as in the gable house.
* Each L/T layout is accepted only if the roof builder makes the plain roof it should (one footprint polygon, main
  2/4 + cross 2/3 facets, no stray or split facet); `spec["plan"]` records the style, side and projection.
* Tests: hip against a closed-form hand calculation (40 seeds); L/T answer key vs builder cross-check for every
  style (25 seeds each, 200 per case checked while building); gable houses are byte-identical to 0.1.0 apart from
  `generator_version`.
* Roof builder fix this needed (`roof-reports/propmodel/roofgeom.py` in the roof-reports repository, shared with the measured houses):
  GEOS (3.13, 3.14) set operations on pieces that share an edge to ~1e-15 m could drop a piece or leave a zero-width
  slit; unions now fall back to a 1e-9 m grid when the plain result loses area or pieces, slits are removed, and the
  half-plane cut no longer emits a box corner twice. The property-model-pipeline tests pass unchanged.

## Status (step 1-2 of the plan, plus hip and L/T)

Gable, hip, L and T roofs with box vents, pipe boots, ridge vents, gutters, downspouts, windows, doors (one front
door, on the longest front wall) and two 24 in checkerboard markers. Next: Dutch hip, gambrel, mansard,
multi-wing, dormers, chimneys, skylights, trees for occlusion.
Real customer photos must never be sent to third-party GPU services; virtual homes are fine.
