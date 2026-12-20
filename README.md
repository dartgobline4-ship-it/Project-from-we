# ue-asset-guard

[![CI](https://github.com/dartgobline4-ship-it/ue-asset-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/dartgobline4-ship-it/ue-asset-guard/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)

A lightweight, **zero-dependency** Python CLI tool for **Unreal Engine 5** and **Blender** asset validation, disk bloat analysis, and safe project cleanup.

## Who It Helps

Game developers, technical artists, and indie teams moving assets between Blender and Unreal Engine 5 often run into broken Windows cook paths, inconsistent asset prefixes, stray `.blend1` backups, and gigabytes of regenerated `Intermediate/` or `DerivedDataCache/` folders. `ue-asset-guard` catches these issues locally or in CI using only the Python standard library.

## Features

- **`audit`** — Validates Unreal Engine (`.uasset`, `.umap`) and Blender/DCC exports (`.fbx`, `.glb`, `.gltf`, `.obj`, `.usd`, `.blend`, textures, audio) for:
  - Unreal naming prefixes (`SM_`, `SK_`, `M_`, `MI_`, `T_`, `BP_`, etc.)
  - Spaces or invalid characters in asset filenames
  - Windows/UE cooker path-length limits (default: 140 characters)
  - Oversized source assets (configurable MB threshold)
  - Duplicate asset stems across folders
  - Accidental Blender auto-backup files (`.blend1`, `.blend2`, ...)
  - Machine-readable `--json` output and `--strict` mode for CI pipelines
- **`clean`** — Reclaims disk space by removing ephemeral Unreal Engine build/cache directories (`Binaries`, `DerivedDataCache`, `Intermediate`, `Saved`) and Blender backups. Runs in **dry-run mode by default** and only deletes files when `--apply` is passed.
- **`stats`** — Breaks down project disk usage by asset category and lists the largest files so you can spot bloat before committing or packaging.

## Installation

Requires **Python 3.10+** (no third-party packages required).

```bash
git clone https://github.com/dartgobline4-ship-it/ue-asset-guard.git
cd ue-asset-guard
pip install -e .
```

You can also run it directly without installing:

```bash
PYTHONPATH=src python -m ue_asset_guard --help
```

## Quick-Start Usage

```bash
# 1. Audit a UE5 project or Blender export folder
ue-asset-guard audit /path/to/MyUEProject

# Strict CI mode with JSON output
ue-asset-guard audit /path/to/MyUEProject --strict --json

# 2. Preview cleanable UE5 build caches and Blender backups (safe dry-run)
ue-asset-guard clean /path/to/MyUEProject

# Actually delete the previewed items (add --include-ide for .vs/.sln)
ue-asset-guard clean /path/to/MyUEProject --apply

# 3. Inspect disk usage by category and top 15 largest assets
ue-asset-guard stats /path/to/MyUEProject --top 15
```

## Running Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Roadmap

- [ ] Custom rule configuration via `.ue-asset-guard.toml` / JSON config files
- [ ] Pre-commit hook integration (`pre-commit-hooks.yaml`)
- [ ] Optional `.uproject` plugin dependency & engine version checker
- [ ] Exportable HTML/Markdown audit reports for team reviews

## Contributing

Contributions, bug reports, and feature requests are welcome!

1. Fork the repository and create a feature branch (`git checkout -b feat/my-improvement`).
2. Keep the core CLI zero-dependency (Python standard library only).
3. Add or update unit tests in `tests/` and make sure `python -m unittest discover -s tests -v` passes.
4. Open a pull request describing the change and why it helps UE5/Blender workflows.

## License

MIT License — see [LICENSE](LICENSE) for details.
