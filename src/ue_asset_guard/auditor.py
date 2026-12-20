"""Asset validation engine for Unreal Engine 5 and Blender pipelines."""

from __future__ import annotations

import os
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from ue_asset_guard.rules import (
    BLENDER_BACKUP_RE,
    DCC_ASSET_EXTENSIONS,
    IGNORED_SCAN_DIRS,
    UE_ASSET_EXTENSIONS,
    VALID_ASSET_STEM_RE,
    AuditConfig,
)


@dataclass(frozen=True)
class Finding:
    """A single validation finding reported by the auditor."""

    severity: str  # "ERROR" | "WARN"
    code: str
    path: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass(frozen=True)
class AuditReport:
    """Aggregated validation results for a scanned root directory."""

    root: str
    files_scanned: int
    findings: list[Finding]

    @property
    def error_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == "ERROR")

    @property
    def warning_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == "WARN")

    def to_dict(self) -> dict[str, object]:
        return {
            "root": self.root,
            "files_scanned": self.files_scanned,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "findings": [f.to_dict() for f in self.findings],
        }


def _iter_asset_files(root: Path) -> Iterable[Path]:
    """Yield files under root, skipping ignored build/VCS directories."""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_SCAN_DIRS)
        for filename in sorted(filenames):
            yield Path(dirpath) / filename


def audit_directory(root: Path, config: AuditConfig | None = None) -> AuditReport:
    """Validate Unreal Engine and Blender assets under `root`."""
    cfg = config or AuditConfig()
    resolved_root = root.resolve()
    findings: list[Finding] = []
    files_scanned = 0
    stems_by_name: dict[str, list[str]] = defaultdict(list)

    max_bytes = int(cfg.max_file_size_mb * 1024 * 1024)

    for file_path in _iter_asset_files(resolved_root):
        rel_path = file_path.relative_to(resolved_root).as_posix()
        suffix = file_path.suffix.lower()
        stem = file_path.stem

        # Always flag Blender auto-backup files anywhere in the project.
        if BLENDER_BACKUP_RE.match(suffix):
            files_scanned += 1
            findings.append(
                Finding(
                    severity="WARN",
                    code="BLENDER_BACKUP",
                    path=rel_path,
                    message=f"Blender backup file ({suffix}) should not be committed or shipped.",
                )
            )
            continue

        is_ue_asset = suffix in UE_ASSET_EXTENSIONS
        is_dcc_asset = suffix in DCC_ASSET_EXTENSIONS
        if not (is_ue_asset or is_dcc_asset):
            continue

        files_scanned += 1

        # 1. Check Windows/UE cooker path length limit.
        if len(rel_path) > cfg.max_path_length:
            findings.append(
                Finding(
                    severity="ERROR",
                    code="PATH_TOO_LONG",
                    path=rel_path,
                    message=(
                        f"Relative path is {len(rel_path)} chars "
                        f"(limit: {cfg.max_path_length}); may fail Unreal cooking on Windows."
                    ),
                )
            )

        # 2. Check filename characters (spaces, hyphens, non-ASCII).
        if not VALID_ASSET_STEM_RE.match(stem):
            findings.append(
                Finding(
                    severity="ERROR",
                    code="INVALID_NAME",
                    path=rel_path,
                    message=(
                        f"Asset stem '{stem}' contains spaces or invalid characters; "
                        "use ASCII letters, numbers, and underscores only."
                    ),
                )
            )

        # 3. Check Unreal naming prefix convention for .uasset and 3D/texture exports.
        if cfg.check_prefixes and (is_ue_asset or suffix in {".fbx", ".glb", ".gltf", ".obj"}):
            if not any(stem.startswith(prefix) for prefix in cfg.allowed_prefixes):
                findings.append(
                    Finding(
                        severity="WARN",
                        code="MISSING_PREFIX",
                        path=rel_path,
                        message=(
                            f"Asset '{stem}' does not start with a standard Unreal prefix "
                            "(e.g., SM_, SK_, M_, MI_, T_, BP_)."
                        ),
                    )
                )

        # 4. Check file size threshold.
        try:
            size_bytes = file_path.stat().st_size
        except OSError:
            size_bytes = 0

        if size_bytes > max_bytes:
            size_mb = size_bytes / (1024 * 1024)
            findings.append(
                Finding(
                    severity="WARN",
                    code="OVERSIZED_ASSET",
                    path=rel_path,
                    message=(
                        f"File size is {size_mb:.1f} MB "
                        f"(threshold: {cfg.max_file_size_mb:.1f} MB)."
                    ),
                )
            )

        # Track stems for duplicate detection.
        if cfg.check_duplicates:
            stems_by_name[stem.lower()].append(rel_path)

    if cfg.check_duplicates:
        for stem_lower, paths in sorted(stems_by_name.items()):
            if len(paths) > 1:
                findings.append(
                    Finding(
                        severity="WARN",
                        code="DUPLICATE_STEM",
                        path=paths[0],
                        message=(
                            f"Asset stem '{stem_lower}' appears in {len(paths)} locations: "
                            + ", ".join(paths)
                        ),
                    )
                )

    return AuditReport(
        root=str(resolved_root),
        files_scanned=files_scanned,
        findings=findings,
    )
