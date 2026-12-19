"""The rig photos use render_rtx6000.py's DATASET tier (imported by path from property-model-pipeline, one copy)."""
import importlib.util
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAVE_BPY = importlib.util.find_spec("bpy") is not None
MAKE = os.path.join(ROOT, "scripts", "make_house.py")
pytestmark = pytest.mark.skipif(not HAVE_BPY, reason="bpy not installed")


def _env(**kw):
    env = {k: v for k, v in os.environ.items() if k != "RTX6000_ALLOW_CPU"}
    env.update(kw)
    return env


def test_setup_render_uses_the_dataset_tier():
    sys.path.insert(0, ROOT)
    import bpy
    from vhomes import blender_scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 640, 480
    assert blender_scene.setup_render(samples=7, device="cpu", seed=3) == "CPU"
    prof = blender_scene.load_profile()
    assert os.path.samefile(prof.__file__, os.path.join(ROOT, "..", "property-model-pipeline", "scripts", "blender",
                                                       "render_rtx6000.py"))
    rb = prof.readback(bpy, sc)
    assert rb["samples"] == 7 and rb["resolution"] == [640, 480]               # the caller's size and samples
    assert (rb["file_format"], rb["color_depth"], rb["color_mode"]) == ("PNG", "16", "RGBA")
    assert rb["compute_device_type"] == "OPTIX" and rb["denoiser"] == "OPENIMAGEDENOISE"
    assert rb["look"] == "AgX - Medium High Contrast" and rb["use_persistent_data"] and not rb["use_auto_tile"]
    assert rb["cpu_devices_active"] == []
    with pytest.raises(SystemExit) as e:                                      # gpu: OptiX only, no CPU fallback
        blender_scene.setup_render(samples=7, device="gpu")
    assert e.value.code == 4


def test_make_house_device_gpu_exits_4_without_optix(tmp_path):
    r = subprocess.run([sys.executable, MAKE, "--seed", "1", "--out", str(tmp_path), "--max-per-rig", "1",
                        "--long-side", "96", "--samples", "2", "--device", "gpu", "--no-blend"],
                       capture_output=True, text=True, timeout=600, env=_env())
    assert r.returncode == 4, r.stderr[-1500:]
    assert not list(tmp_path.glob("house_*/renders/*/*.png"))


def test_make_house_cpu_preview_renders_a_small_set(tmp_path):
    r = subprocess.run([sys.executable, MAKE, "--seed", "1", "--out", str(tmp_path), "--max-per-rig", "1",
                        "--long-side", "96", "--samples", "2", "--device", "cpu", "--no-blend"],
                       capture_output=True, text=True, timeout=900, env=_env())
    assert r.returncode == 0, r.stderr[-1500:]
    assert "PREVIEW" in r.stdout
    pngs = list(tmp_path.glob("house_*/renders/*/*.png"))
    assert len(pngs) == 3
    from PIL import Image
    assert all(Image.open(p).mode == "RGB" for p in pngs)                     # post.finish reads the 16-bit RGBA raw
    assert json.loads(r.stdout.strip().splitlines()[-1])["device"] == "CPU"
