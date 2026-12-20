"""Command-line interface for ue-asset-guard."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ue_asset_guard import __version__
from ue_asset_guard.auditor import audit_directory
from ue_asset_guard.cleaner import clean_directory
from ue_asset_guard.rules import AuditConfig
from ue_asset_guard.stats import collect_stats


def _format_bytes(num_bytes: int) -> str:
    """Format a byte count into a human-readable string."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{num_bytes} B"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ue-asset-guard",
        description=(
            "Zero-dependency CLI tool for Unreal Engine 5 & Blender "
            "asset validation, bloat analysis, and safe project cleanup."
        ),
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # --- audit ---
    audit_cmd = subparsers.add_parser(
        "audit",
        help="Validate UE5/Blender asset naming, path lengths, sizes, and duplicates.",
    )
    audit_cmd.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Target project or asset directory (default: current directory).",
    )
    audit_cmd.add_argument(
        "--max-path-length",
        type=int,
        default=140,
        help="Maximum relative path length before flagging an error (default: 140).",
    )
    audit_cmd.add_argument(
        "--max-size-mb",
        type=float,
        default=50.0,
        help="Maximum asset size in MB before flagging a warning (default: 50.0).",
    )
    audit_cmd.add_argument(
        "--no-prefix-check",
        action="store_true",
        help="Skip Unreal Engine prefix checks (SM_, SK_, M_, T_, BP_, etc.).",
    )
    audit_cmd.add_argument(
        "--no-duplicate-check",
        action="store_true",
        help="Skip duplicate asset stem detection.",
    )
    audit_cmd.add_argument(
        "--strict",
        action="store_true",
        help="Return exit code 1 if any warnings (not just errors) are found.",
    )
    audit_cmd.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output results as formatted JSON (ideal for CI pipelines).",
    )

    # --- clean ---
    clean_cmd = subparsers.add_parser(
        "clean",
        help="Safely remove UE5 build/cache folders and Blender backup files (dry-run by default).",
    )
    clean_cmd.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Target project directory (default: current directory).",
    )
    clean_cmd.add_argument(
        "--apply",
        action="store_true",
        help="Actually delete matched targets (omit for a safe dry-run preview).",
    )
    clean_cmd.add_argument(
        "--include-ide",
        action="store_true",
        help="Also include IDE folders/files (.vs, .idea, .sln, .suo, .user).",
    )
    clean_cmd.add_argument(
        "--keep-blender-backups",
        action="store_true",
        help="Do not delete Blender auto-backup files (.blend1, .blend2, ...).",
    )
    clean_cmd.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output results as formatted JSON.",
    )

    # --- stats ---
    stats_cmd = subparsers.add_parser(
        "stats",
        help="Show disk usage by asset category and list the largest files.",
    )
    stats_cmd.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Target project directory (default: current directory).",
    )
    stats_cmd.add_argument(
        "--top",
        type=int,
        default=10,
        help="Number of largest files to display (default: 10).",
    )
    stats_cmd.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output results as formatted JSON.",
    )

    return parser


def _run_audit(args: argparse.Namespace) -> int:
    target = Path(args.path)
    if not target.is_dir():
        print(f"Error: directory not found: {target}", file=sys.stderr)
        return 2

    cfg = AuditConfig(
        max_path_length=args.max_path_length,
        max_file_size_mb=args.max_size_mb,
        check_prefixes=not args.no_prefix_check,
        check_duplicates=not args.no_duplicate_check,
    )
    report = audit_directory(target, cfg)

    if args.as_json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"Audited {report.files_scanned} asset(s) in {report.root}")
        if not report.findings:
            print("All checks passed with 0 issues.")
        else:
            for item in report.findings:
                print(f"  [{item.severity}] {item.code}: {item.path} — {item.message}")
            print(
                f"\nSummary: {report.error_count} error(s), "
                f"{report.warning_count} warning(s)."
            )

    if report.error_count > 0:
        return 1
    if args.strict and report.warning_count > 0:
        return 1
    return 0


def _run_clean(args: argparse.Namespace) -> int:
    target = Path(args.path)
    if not target.is_dir():
        print(f"Error: directory not found: {target}", file=sys.stderr)
        return 2

    report = clean_directory(
        target,
        apply=args.apply,
        include_ide=args.include_ide,
        include_blender_backups=not args.keep_blender_backups,
    )

    if args.as_json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        mode = "DELETED" if report.applied else "DRY-RUN"
        print(f"[{mode}] Scanned {report.root}")
        if not report.targets:
            print("Nothing to clean.")
        else:
            for item in report.targets:
                print(
                    f"  - ({item.kind}) {item.path} "
                    f"[{_format_bytes(item.size_bytes)}] — {item.reason}"
                )
            verb = "Reclaimed" if report.applied else "Would reclaim"
            print(
                f"\n{verb} {_format_bytes(report.total_bytes)} "
                f"across {len(report.targets)} item(s)."
            )
            if not report.applied:
                print("Run again with --apply to delete these items.")

        if report.errors:
            print("\nErrors:", file=sys.stderr)
            for err in report.errors:
                print(f"  - {err}", file=sys.stderr)

    return 1 if report.errors else 0


def _run_stats(args: argparse.Namespace) -> int:
    target = Path(args.path)
    if not target.is_dir():
        print(f"Error: directory not found: {target}", file=sys.stderr)
        return 2

    report = collect_stats(target, top_n=args.top)

    if args.as_json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(
            f"Project stats for {report.root} "
            f"({report.total_files} files, {_format_bytes(report.total_bytes)})"
        )
        if report.categories:
            print("\nBy category:")
            for cat in report.categories:
                print(
                    f"  {cat.category:<26} "
                    f"{cat.file_count:>5} files  {_format_bytes(cat.total_bytes):>10}"
                )
        if report.largest_files:
            print(f"\nTop {len(report.largest_files)} largest files:")
            for entry in report.largest_files:
                print(f"  {_format_bytes(entry.size_bytes):>10}  {entry.path}")

    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point for the `ue-asset-guard` CLI."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "audit":
        return _run_audit(args)
    if args.command == "clean":
        return _run_clean(args)
    if args.command == "stats":
        return _run_stats(args)

    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
