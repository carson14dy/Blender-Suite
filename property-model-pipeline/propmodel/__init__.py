"""propmodel lives in the roof-reports repository (measurement: LiDAR, drip edges, roof builder, fit, report).

Blender-Suite keeps only this stub and ``rigs_demo.py`` (camera rigs for the demo renders). The stub points the
package at a roof-reports checkout, so ``from propmodel import roofgeom`` works here unchanged: ``$ROOF_REPORTS``,
else a ``roof-reports`` folder next to this repository (``parent/Blender-Suite`` and ``parent/roof-reports``).
"""
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOF_REPORTS = os.path.abspath(os.environ.get("ROOF_REPORTS")
                               or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))), "roof-reports"))
TOOL = os.path.join(ROOF_REPORTS, "roof-reports")          # the roof-reports skill folder (scripts/pm.py, references/)
_PKG = os.path.join(TOOL, "propmodel")
if not os.path.isfile(os.path.join(_PKG, "__init__.py")):
    raise ImportError(f"propmodel is in the roof-reports repository: clone it next to Blender-Suite or set "
                      f"ROOF_REPORTS (looked in {ROOF_REPORTS})")
__path__ = [_PKG, _HERE]
with open(os.path.join(_PKG, "__init__.py"), encoding="utf-8") as _f:
    exec(compile(_f.read(), os.path.join(_PKG, "__init__.py"), "exec"))
