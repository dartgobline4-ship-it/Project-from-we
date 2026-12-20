"""Disk usage and asset bloat analyzer for Unreal Engine and Blender projects."""

from __future__ import annotations

import os
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from ue_asset_guard.rules import IGNORED_SCAN_DIRS

CATEGORY_BY_EXT: dict[str, str] = {
    ".uasset": "Unreal Assets",
    ".umap": "Unreal Maps",
    ".fbx": "3D Meshes (FBX/OBJ/GLTF)",
    ".obj": "3D Meshes (FBX/OBJ/GLTF)",
    ".glb": "3D Meshes (FBX/OBJ/GLTF)",
    ".gltf": "3D Meshes (FBX/OBJ/GLTF)",
    ".usd": "3D Meshes (FBX/OBJ/GLTF)",
    ".usda": "3D Meshes (FBX/OBJ/GLTF)",
    ".usdc": "3D Meshes (FBX/OBJ/GLTF)",
    ".blend": "Blender Source Files",
    ".png": "Textures",
    ".tga": "Textures",
    ".exr": "Textures",
    ".hdr": "Textures",
    ".jpg": "Textures",
    ".jpeg": "Textures",
    ".dds": "Textures",
    ".wav": "Audio",
    ".ogg": "Audio",
    ".mp3": "Audio",
}


@dataclass(frozen=True)
class FileEntry:
    """Single file size entry."""

    path: str
    size_bytes: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class CategorySummary:
    """Aggregated file count and disk usage for an asset category."""

    category: str
    file_count: int
    total_bytes: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class StatsReport:
    """Disk usage breakdown and largest files under a project root."""

    root: str
    total_files: int
    total_bytes: int
    categories: list[CategorySummary]
    largest_files: list[FileEntry]

    def to_dict(self) -> dict[str, object]:
        return {
            "root": self.root,
            "total_files": self.total_files,
            "total_bytes": self.total_bytes,
            "categories": [c.to_dict() for c in self.categories],
            "largest_files": [f.to_dict() for f in self.largest_files],
        }


def collect_stats(root: Path, *, top_n: int = 10) -> StatsReport:
    """Analyze disk usage by asset category and return the largest files."""
    resolved_root = root.resolve()
    cat_counts: dict[str, int] = defaultdict(int)
    cat_bytes: dict[str, int] = defaultdict(int)
    entries: list[FileEntry] = []

    for dirpath, dirnames, filenames in os.walk(resolved_root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_SCAN_DIRS)
        for filename in filenames:
            file_path = Path(dirpath) / filename
            try:
                size = file_path.stat().st_size
            except OSError:
                continue

            rel_path = file_path.relative_to(resolved_root).as_posix()
            category = CATEGORY_BY_EXT.get(file_path.suffix.lower(), "Other")
            cat_counts[category] += 1
            cat_bytes[category] += size
            entries.append(FileEntry(path=rel_path, size_bytes=size))

    categories = [
        CategorySummary(
            category=cat,
            file_count=cat_counts[cat],
            total_bytes=cat_bytes[cat],
        )
        for cat in sorted(cat_bytes, key=lambda c: cat_bytes[c], reverse=True)
    ]

    entries.sort(key=lambda e: (-e.size_bytes, e.path))
    total_bytes = sum(e.size_bytes for e in entries)

    return StatsReport(
        root=str(resolved_root),
        total_files=len(entries),
        total_bytes=total_bytes,
        categories=categories,
        largest_files=entries[: max(0, top_n)],
    )
