"""Unit tests for ue-asset-guard (stdlib unittest, zero external dependencies)."""

from __future__ import annotations

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from ue_asset_guard.auditor import audit_directory
from ue_asset_guard.cleaner import clean_directory
from ue_asset_guard.cli import main
from ue_asset_guard.rules import AuditConfig
from ue_asset_guard.stats import collect_stats


class TestAuditor(unittest.TestCase):
    def test_clean_assets_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Content" / "Meshes").mkdir(parents=True)
            (root / "Content" / "Meshes" / "SM_Crate_01.uasset").write_bytes(b"mesh")
            (root / "Content" / "Meshes" / "T_Crate_Albedo.png").write_bytes(b"tex")

            report = audit_directory(root)
            self.assertEqual(report.files_scanned, 2)
            self.assertEqual(report.error_count, 0)
            self.assertEqual(report.warning_count, 0)

    def test_detects_naming_prefix_backup_and_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Exports").mkdir()
            (root / "Exports" / "bad name!.fbx").write_bytes(b"123")
            (root / "Exports" / "Prop.fbx").write_bytes(b"123")
            (root / "Exports" / "Prop.obj").write_bytes(b"123")
            (root / "Exports" / "Scene.blend1").write_bytes(b"123")

            report = audit_directory(root)
            codes = {f.code for f in report.findings}
            self.assertIn("INVALID_NAME", codes)
            self.assertIn("MISSING_PREFIX", codes)
            self.assertIn("BLENDER_BACKUP", codes)
            self.assertIn("DUPLICATE_STEM", codes)

    def test_detects_path_length_and_oversized_asset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deep = root / ("a" * 30) / ("b" * 30) / ("c" * 30)
            deep.mkdir(parents=True)
            big_file = deep / "SM_HugeAsset.fbx"
            big_file.write_bytes(b"0" * 2048)

            cfg = AuditConfig(max_path_length=50, max_file_size_mb=0.001)
            report = audit_directory(root, cfg)
            codes = {f.code for f in report.findings}
            self.assertIn("PATH_TOO_LONG", codes)
            self.assertIn("OVERSIZED_ASSET", codes)


class TestCleaner(unittest.TestCase):
    def test_dry_run_preserves_files_and_apply_deletes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Intermediate").mkdir()
            (root / "Intermediate" / "temp.obj").write_bytes(b"abc")
            (root / "Saved").mkdir()
            (root / "Saved" / "log.txt").write_bytes(b"log")
            (root / "Content").mkdir()
            (root / "Content" / "SM_Keep.uasset").write_bytes(b"keep")
            (root / "Content" / "Model.blend1").write_bytes(b"bak")

            dry_report = clean_directory(root, apply=False)
            self.assertFalse(dry_report.applied)
            self.assertEqual(len(dry_report.targets), 3)
            self.assertTrue((root / "Intermediate").exists())
            self.assertTrue((root / "Content" / "Model.blend1").exists())

            applied_report = clean_directory(root, apply=True)
            self.assertTrue(applied_report.applied)
            self.assertEqual(applied_report.errors, [])
            self.assertFalse((root / "Intermediate").exists())
            self.assertFalse((root / "Saved").exists())
            self.assertFalse((root / "Content" / "Model.blend1").exists())
            self.assertTrue((root / "Content" / "SM_Keep.uasset").exists())


class TestStatsAndCLI(unittest.TestCase):
    def test_stats_and_json_cli_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "SM_Hero.fbx").write_bytes(b"x" * 500)
            (root / "T_Hero.png").write_bytes(b"y" * 200)

            stats = collect_stats(root, top_n=5)
            self.assertEqual(stats.total_files, 2)
            self.assertEqual(stats.total_bytes, 700)
            self.assertEqual(stats.largest_files[0].path, "SM_Hero.fbx")

            buf = StringIO()
            with redirect_stdout(buf):
                exit_code = main(["audit", str(root), "--json"])
            self.assertEqual(exit_code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["files_scanned"], 2)
            self.assertEqual(payload["error_count"], 0)


if __name__ == "__main__":
    unittest.main()
