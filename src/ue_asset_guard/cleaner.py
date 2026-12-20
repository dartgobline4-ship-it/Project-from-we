"""Safe cleanup engine for Unreal Engine ephemeral build dirs and Blender backups."""

from __future__ import annotations

import os
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

from ue_asset_guard.rules import (
    BLENDER_BACKUP_RE,
    IDE_CLEANABLE_DIRS,
    IDE_CLEANABLE_EXTENSIONS,
    UE_CLEANABLE_DIRS,
)


@dataclass(frozen=True)
class CleanTarget:
    """A file or directory scheduled for removal."""

    path: str
    kind: str  # "dir" | "file"
    reason: str
    size_bytes: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class CleanReport:
    """Summary of a dry-run or executed cleanup operation."""

    root: str
    applied: bool
    targets: list[CleanTarget]
    errors: list[str]

    @property
    def total_bytes(self) -> int:
        return sum(t.size_bytes for t in self.targets)

    def to_dict(self) -> dict[str, object]:
        return {
            "root": self.root,
            "applied": self.applied,
            "target_count": len(self.targets),
            "total_bytes": self.total_bytes,
            "targets": [t.to_dict() for t in self.targets],
            "errors": self.errors,
        }


def _directory_size(path: Path) -> int:
    """Compute total size in bytes of all files under `path`."""
    total = 0
    for dirpath, _dirnames, filenames in os.walk(path):
        for filename in filenames:
            try:
                total += (Path(dirpath) / filename).stat().st_size
            except OSError:
                continue
    return total


def find_clean_targets(
    root: Path,
    *,
    include_ide: bool = False,
    include_blender_backups: bool = True,
) -> list[CleanTarget]:
    """Discover cleanable Unreal Engine build caches and Blender backup files."""
    resolved_root = root.resolve()
    targets: list[CleanTarget] = []
    seen_dirs: set[Path] = set()

    # 1. Top-level Unreal Engine ephemeral directories (and Plugin subdirectories).
    cleanable_dir_names = set(UE_CLEANABLE_DIRS)
    if include_ide:
        cleanable_dir_names.update(IDE_CLEANABLE_DIRS)

    for dirpath, dirnames, filenames in os.walk(resolved_root):
        current = Path(dirpath)
        if ".git" in dirnames:
            dirnames.remove(".git")

        matched_dirs: list[str] = []
        for dirname in sorted(dirnames):
            if dirname in cleanable_dir_names:
                target_dir = current / dirname
                seen_dirs.add(target_dir)
                matched_dirs.append(dirname)
                reason = (
                    "IDE metadata directory"
                    if dirname in IDE_CLEANABLE_DIRS
                    else "Unreal Engine ephemeral cache/build directory"
                )
                targets.append(
                    CleanTarget(
                        path=target_dir.relative_to(resolved_root).as_posix(),
                        kind="dir",
                        reason=reason,
                        size_bytes=_directory_size(target_dir),
                    )
                )

        # Don't descend into directories already scheduled for deletion.
        for dirname in matched_dirs:
            dirnames.remove(dirname)

        for filename in sorted(filenames):
            file_path = current / filename
            suffix = file_path.suffix.lower()

            if include_blender_backups and BLENDER_BACKUP_RE.match(suffix):
                try:
                    size = file_path.stat().st_size
                except OSError:
                    size = 0
                targets.append(
                    CleanTarget(
                        path=file_path.relative_to(resolved_root).as_posix(),
                        kind="file",
                        reason=f"Blender backup file ({suffix})",
                        size_bytes=size,
                    )
                )
            elif include_ide and suffix in IDE_CLEANABLE_EXTENSIONS:
                try:
                    size = file_path.stat().st_size
                except OSError:
                    size = 0
                targets.append(
                    CleanTarget(
                        path=file_path.relative_to(resolved_root).as_posix(),
                        kind="file",
                        reason=f"IDE project file ({suffix})",
                        size_bytes=size,
                    )
                )

    return targets


def clean_directory(
    root: Path,
    *,
    apply: bool = False,
    include_ide: bool = False,
    include_blender_backups: bool = True,
) -> CleanReport:
    """Dry-run (default) or delete cleanable targets under `root`."""
    resolved_root = root.resolve()
    targets = find_clean_targets(
        resolved_root,
        include_ide=include_ide,
        include_blender_backups=include_blender_backups,
    )
    errors: list[str] = []

    if apply:
        for target in targets:
            full_path = resolved_root / target.path
            try:
                if target.kind == "dir":
                    shutil.rmtree(full_path)
                else:
                    full_path.unlink(missing_ok=True)
            except OSError as exc:
                errors.append(f"{target.path}: {exc}")

    return CleanReport(
        root=str(resolved_root),
        applied=apply,
        targets=targets,
        errors=errors,
    )
