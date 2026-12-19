# Blender-Suite
DeYoung technologies Blender skills

Public Claude Code skills for building models in Blender: measured house models from public data, synthetic test
houses with an exact answer key, and an explainer-figure skill. Each skill is a folder with a `SKILL.md`.

**Measurement lives in roof-reports.** Since 2026-12-19 the measurement code (LiDAR, drip edges, the parametric roof
builder, the robust fit, gates, the report and diagrams; `pm.py` and `propmodel/`), the `virtual-homes` answer key
and the measurement references are in the private `carson14dy/roof-reports` repository, moved with their history.
This repository builds, details, renders and packages the measured model, and needs roof-reports checked out next
to it (`parent/Blender-Suite`, `parent/roof-reports`) or named by `ROOF_REPORTS`: `propmodel/__init__.py` and
`vhomes/__init__.py` here point those packages there.

| Folder | Skill | What it does |
|---|---|---|
| [`property-model-pipeline/`](property-model-pipeline/SKILL.md) | `property-model-pipeline` | Address to a measured Blender model and a roof/siding report with ±1σ on every number. Fuses USGS 3DEP LiDAR, public aerial imagery, city and county GIS footprints and parcels, inspection photos and past reports in one robust least-squares fit, and flags conflicting sources. Also: the demo fast path, roof diagrams, Cycles renders, the GPU render job and studio packaging. |
| [`virtual-homes/`](virtual-homes/SKILL.md) | `virtual-homes` | Seeded synthetic houses with an exact roof answer key (areas, pitch, line lengths, materials) and ground, on-roof and drone photo sets with true camera poses, for grading measurement pipelines and training Gaussian-splat models. Uses the roof builder in `property-model-pipeline/`. |
| [`.claude/skills/anatomy/`](.claude/skills/anatomy/SKILL.md) | `anatomy` | Interactive isometric SVG/WebGL figures that explain a technical idea as a physical object. Third-party, vendored unchanged (see below). |

[`CLAUDE.md`](CLAUDE.md) holds the project rules every Claude Code session in this repository follows.

### Vendored: anatomy

`.claude/skills/anatomy/` is a copy of [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy) at upstream
commit `1482e84`, unchanged and without its `.git`. It is MIT licensed, Copyright (c) 2026 Ryan; the full notice is
in [`.claude/skills/anatomy/LICENSE`](.claude/skills/anatomy/LICENSE) and applies to that folder only. Its
`.github/` folder (CI, issue templates) is upstream's and does not run here. To update it, replace the folder with a
newer upstream copy and record the new commit here.

## Install for Claude Code

Claude Code loads a skill from `<skills folder>/<name>/SKILL.md`, where the skills folder is `~/.claude/skills/`
(user level, every project) or `.claude/skills/` inside a project (project level). The `name` in each `SKILL.md`
front matter matches its folder name, so the folder names must stay as they are.

**In this repository (project level).** Start Claude Code at the repository root. `anatomy` loads from
`.claude/skills/anatomy/` as it is. `property-model-pipeline` and `virtual-homes` sit at the root, so they load only
through a link in `.claude/skills/`:

```bash
ln -s ../../property-model-pipeline .claude/skills/property-model-pipeline
ln -s ../../virtual-homes .claude/skills/virtual-homes
```

Claude Code follows a symlinked skill folder that points inside the project; restart the session after adding the
links. On Windows, clone with symlinks enabled (`git clone -c core.symlinks=true ...`, with Developer Mode on);
otherwise the links check out as small text files and the two skills do not load.

**For every project (user level).** Clone this repository, then copy (or symlink) the three skill folders:

```bash
git clone <this repository's URL> blender-suite
mkdir -p ~/.claude/skills
cp -R blender-suite/property-model-pipeline blender-suite/virtual-homes blender-suite/.claude/skills/anatomy ~/.claude/skills/
```

Keep `property-model-pipeline` and `virtual-homes` side by side under one parent folder, with the roof-reports
checkout next to this repository: both import their measurement half from it, and `property-model-pipeline/scripts/gpu/grut_env.sh` finds
`../virtual-homes/gpu/grut_install.sh` the same way. The commands in both `SKILL.md` files are written from the
repository root (`python3 ../roof-reports/roof-reports/scripts/pm.py ...` for the measurement steps); from a
user-level install, run them from
`~/.claude/skills/` or with full paths.

## Requirements

* **Python 3.10 or newer** (the tests run on 3.13): `pip install -r property-model-pipeline/requirements.txt`
  (numpy, scipy, shapely, laspy with lazrs, pillow, requests, pytest).
* **Blender**: either the `bpy` module (`pip install bpy==5.3.0` on Python 3.13; the wheel must match the Python
  version) or a Blender install passed with `--blender /path/to/blender`. `virtual-homes` needs `bpy`. An open
  Blender can also be driven through the [blender-mcp](https://github.com/ahujasid/blender-mcp) addon with
  `property-model-pipeline/scripts/blender/send_to_mcp.py` (optional).
* **ffmpeg / ffprobe**: video encoding and the render and Topaz tests.
* **Node.js 20.10+ with Chrome or Chromium** for `anatomy`. Its kit uses only Node's built-in modules (no
  `npm install`). Its checks look for Chrome in the usual places; anywhere else (cloud sessions, CI), set
  `CHROME_PATH` to the Chrome or Chromium binary.
* **Node.js with the `playwright` package and its Chromium** (`npm install -g playwright && npx playwright install
  chromium`) for the studio smoke test and the report PDF in `property-model-pipeline/scripts/studio/`; the scripts
  look in `NODE_PATH` and the global npm root. Without them those steps report "not run" and their tests skip.
* Optional: `shellcheck` (`pip install shellcheck-py`) for the GPU script lint test; the `agent-reach` CLI (from the
  agent-reach skill, not in this repo) for `pm.py gather` (accuracy tier only).
* No API keys: the data sources are public. `PROPMODEL_CACHE` moves the download cache (default
  `~/.cache/propmodel`).

## Tests

```bash
# property-model-pipeline: from its own folder (tests/conftest.py also lets it run from the repository root)
(cd property-model-pipeline && python3 -m pytest -q tests)

# virtual-homes: run from the repository root
python3 -m pytest -q virtual-homes/tests

# both in one run, from the repository root
python3 -m pytest -q property-model-pipeline/tests virtual-homes/tests

# anatomy (from its folder; needs Node and Chrome; a few tests also need react, react-dom, typescript and
# esbuild on NODE_PATH, as in its .github/workflows/ci.yml)
(cd .claude/skills/anatomy && CHROME_PATH=/path/to/chrome node --test scripts/*.test.mjs)
```

Tests that need `bpy`, ffmpeg, Playwright or shellcheck skip when the tool is missing. Tests use synthetic places
and values only.

## Privacy and data rules

This repository is public. The full rules are in [`CLAUDE.md`](CLAUDE.md); in short:

* Public data only: no logins, tokens, CAPTCHA or bot-wall workarounds, undocumented or private APIs. Every ArcGIS
  query names its fields (`outFields=*` is refused in code).
* House data never enters the repository: no street addresses, house numbers, parcel ids, house coordinates,
  house slugs, studio URLs or job folders. Job folders live in scratch space outside the repo.
* Never store owner, occupant, taxpayer, buyer, seller or contractor names, mailing addresses, or free-text remarks
  from public records.
* Real photos (listing, owner, street-level, inspection) stay in the job folder and never go to a third-party
  service. Only renders of the measured model may be sent out.
* Before a commit: the tests pass on a fresh run and the diff has no address tokens. `python3 -m propmodel.privacy
  scan DIR` (from `property-model-pipeline/`) checks job output for owner and other name fields.
