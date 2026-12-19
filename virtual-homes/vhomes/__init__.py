"""Virtual test homes: seeded houses with an exact answer key and realistic photo sets.

``spec``, ``geometry`` and ``answer_key`` live in the roof-reports repository (``virtual-homes/vhomes`` there); this
package keeps the Blender side (rigs, scene, render, post) and points at that folder: ``$ROOF_REPORTS``, else a
``roof-reports`` checkout next to this repository.

Pipeline (each stage is deterministic in the house seed):

1. ``spec.make_spec(seed)``            -> house parameters (pure Python)
2. ``geometry.build_house(spec)``      -> exact roof/wall geometry, placed details, scale markers
3. ``answer_key.compute(house)``       -> measurements computed from that geometry (independent of the builder)
4. ``rigs.make_cameras(house)``        -> ground / roof / drone camera poses + intrinsics (ground truth)
5. ``blender_scene.build(house)``      -> scene.blend (needs bpy + numpy only)
6. ``render.render_cameras(...)``      -> raw Cycles renders (needs bpy)
7. ``post.finish(...)``                -> lens distortion, blur, noise -> renders/<rig>/*.png (numpy + Pillow)

Units: metres inside, feet / squares in the report. Frame: x east, y north, z up, origin at the house centre on
the ground (z = 0 is finished grade).
"""

import os

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOF_REPORTS = os.path.abspath(os.environ.get("ROOF_REPORTS")
                               or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))), "roof-reports"))
_PKG = os.path.join(ROOF_REPORTS, "virtual-homes", "vhomes")
if not os.path.isfile(os.path.join(_PKG, "answer_key.py")):
    raise ImportError(f"vhomes.spec/geometry/answer_key are in the roof-reports repository: clone it next to "
                      f"Blender-Suite or set ROOF_REPORTS (looked in {ROOF_REPORTS})")
__path__ = [_PKG, _HERE]

GENERATOR_VERSION = "0.1.0"
