"""Validation rules and defaults for Unreal Engine 5 and Blender assets."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Common Unreal Engine asset prefixes following Epic Games & Allar's style guide.
DEFAULT_UE_PREFIXES: tuple[str, ...] = (
    "A_",
    "ABP_",
    "AC_",
    "AI_",
    "AM_",
    "AO_",
    "B_",
    "BFL_",
    "BML_",
    "BP_",
    "BS_",
    "BT_",
    "C_",
    "CR_",
    "CS_",
    "DA_",
    "DT_",
    "E_",
    "EQS_",
    "F_",
    "FA_",
    "GM_",
    "GS_",
    "HUD_",
    "I_",
    "IA_",
    "IMC_",
    "L_",
    "LS_",
    "M_",
    "MF_",
    "MI_",
    "MM_",
    "MPC_",
    "MT_",
    "NS_",
    "P_",
    "PC_",
    "PM_",
    "PS_",
    "RT_",
    "S_",
    "SC_",
    "SK_",
    "SKM_",
    "SM_",
    "ST_",
    "T_",
    "W_",
    "WBP_",
)

# Extensions checked as 3D / source art exports from Blender or DCC tools.
DCC_ASSET_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".fbx",
        ".glb",
        ".gltf",
        ".obj",
        ".usd",
        ".usda",
        ".usdc",
        ".blend",
        ".png",
        ".tga",
        ".exr",
        ".hdr",
        ".wav",
    }
)

UE_ASSET_EXTENSIONS: frozenset[str] = frozenset({".uasset", ".umap"})

# Directories that should never be scanned during asset validation.
IGNORED_SCAN_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".vs",
        ".vscode",
        ".idea",
        "__pycache__",
        "Binaries",
        "DerivedDataCache",
        "Intermediate",
        "Saved",
        "node_modules",
    }
)

# Ephemeral Unreal Engine directories safe to delete and regenerate.
UE_CLEANABLE_DIRS: tuple[str, ...] = (
    "Binaries",
    "DerivedDataCache",
    "Intermediate",
    "Saved",
)

# Optional IDE metadata directories/files cleaned only with --include-ide.
IDE_CLEANABLE_DIRS: tuple[str, ...] = (
    ".vs",
    ".idea",
)

IDE_CLEANABLE_EXTENSIONS: frozenset[str] = frozenset({".sln", ".suo", ".user"})

# Regex matching Blender auto-backup extensions (.blend1, .blend2, ...).
BLENDER_BACKUP_RE = re.compile(r"^\.blend\d+$", re.IGNORECASE)

# Valid Unreal Engine asset stem: ASCII alphanumeric + underscore only.
VALID_ASSET_STEM_RE = re.compile(r"^[A-Za-z0-9_]+$")


@dataclass(frozen=True)
class AuditConfig:
    """Configuration for asset and project validation."""

    max_path_length: int = 140
    max_file_size_mb: float = 50.0
    check_prefixes: bool = True
    check_duplicates: bool = True
    allowed_prefixes: tuple[str, ...] = field(default_factory=lambda: DEFAULT_UE_PREFIXES)
