from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from otj_uninstall import (
    MANIFEST_RELATIVE_PATH,
    _CLEANUP_SCRIPT,
    UninstallError,
    cleanup_app_data,
    read_install_manifest,
    write_install_manifest,
)


class UninstallerTests(unittest.TestCase):
    def test_remove_all_app_data_deletes_the_app_data_folder(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "Auto OTJ Logger"
            (data_dir / "browser_profile" / "Default").mkdir(parents=True)
            (data_dir / "submission_history.csv").write_text(
                "private history", encoding="utf-8"
            )
            (data_dir / "submitted.log").write_text("duplicate guard", encoding="utf-8")
            (data_dir / "otj_entries.csv").write_text("entries", encoding="utf-8")

            cleanup_app_data(data_dir, keep_submission_data=False)

            self.assertFalse(data_dir.exists())

    def test_keep_submission_data_preserves_history_and_duplicate_guard_only(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "Auto OTJ Logger"
            (data_dir / "browser_profile" / "Default").mkdir(parents=True)
            (data_dir / "submission_history.csv").write_text(
                "history contents", encoding="utf-8"
            )
            (data_dir / "submitted.log").write_text(
                "duplicate guard contents", encoding="utf-8"
            )
            (data_dir / "otj_entries.csv").write_text("entries", encoding="utf-8")
            (data_dir / "gui_theme.txt").write_text("dark", encoding="utf-8")

            cleanup_app_data(data_dir, keep_submission_data=True)

            self.assertEqual(
                {path.name for path in data_dir.iterdir()},
                {"submission_history.csv", "submitted.log"},
            )
            self.assertEqual(
                (data_dir / "submission_history.csv").read_text(encoding="utf-8"),
                "history contents",
            )
            self.assertEqual(
                (data_dir / "submitted.log").read_text(encoding="utf-8"),
                "duplicate guard contents",
            )

    def test_cleanup_missing_app_data_is_a_no_op(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "missing"

            cleanup_app_data(data_dir, keep_submission_data=True)

            self.assertFalse(data_dir.exists())

    def test_manifest_lists_packaged_files_and_manifest_itself(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            install_dir = Path(directory)
            (install_dir / "_internal").mkdir()
            (install_dir / "AutoOTJLogger.exe").write_bytes(b"app")
            (install_dir / "AutoOTJLoggerUninstall.exe").write_bytes(b"uninstaller")
            (install_dir / "_internal" / "runtime.dll").write_bytes(b"runtime")

            manifest_path = write_install_manifest(install_dir)
            files = read_install_manifest(install_dir)

            self.assertTrue(
                os.path.samefile(
                    manifest_path, install_dir / MANIFEST_RELATIVE_PATH
                )
            )
            self.assertIn("AutoOTJLogger.exe", files)
            self.assertIn("AutoOTJLoggerUninstall.exe", files)
            self.assertIn("_internal/runtime.dll", files)
            self.assertIn(MANIFEST_RELATIVE_PATH, files)

    def test_manifest_rejects_parent_directory_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            install_dir = Path(directory)
            (install_dir / "_internal").mkdir()
            (install_dir / "AutoOTJLogger.exe").write_bytes(b"app")
            (install_dir / "AutoOTJLoggerUninstall.exe").write_bytes(b"uninstaller")
            manifest_path = install_dir / MANIFEST_RELATIVE_PATH
            manifest_path.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "files": [
                            "AutoOTJLogger.exe",
                            "AutoOTJLoggerUninstall.exe",
                            "_internal/uninstall_manifest.json",
                            "_internal/runtime.dll",
                            "../keep.txt",
                        ],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(UninstallError, "unsafe path"):
                read_install_manifest(install_dir)

    @unittest.skipUnless(
        os.name == "nt" and shutil.which("powershell.exe"),
        "the packaged-file cleanup helper requires Windows PowerShell",
    )
    def test_cleanup_helper_leaves_unmanifested_files_alone(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            install_dir = root / "Auto OTJ Logger"
            internal_dir = install_dir / "_internal"
            internal_dir.mkdir(parents=True)
            (install_dir / "AutoOTJLogger.exe").write_bytes(b"app")
            (install_dir / "AutoOTJLoggerUninstall.exe").write_bytes(b"uninstaller")
            (internal_dir / "runtime.dll").write_bytes(b"runtime")
            write_install_manifest(install_dir)
            extra_file = install_dir / "user-notes.txt"
            extra_file.write_text("keep this file", encoding="utf-8")

            worker_dir = root / "worker"
            worker_dir.mkdir()
            script_file = worker_dir / "remove_installation.ps1"
            script_file.write_text(_CLEANUP_SCRIPT, encoding="utf-8")
            subprocess.run(
                [
                    shutil.which("powershell.exe") or "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-WindowStyle",
                    "Hidden",
                    "-File",
                    str(script_file),
                    str(os.getpid()),
                    str(install_dir),
                    str(worker_dir),
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=30,
            )

            self.assertEqual(extra_file.read_text(encoding="utf-8"), "keep this file")
            self.assertFalse((install_dir / "AutoOTJLogger.exe").exists())
            self.assertFalse((install_dir / "AutoOTJLoggerUninstall.exe").exists())
            self.assertFalse((internal_dir / "runtime.dll").exists())


if __name__ == "__main__":
    unittest.main()
