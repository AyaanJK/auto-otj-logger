"""Uninstall the packaged Auto OTJ Logger application on Windows."""

from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk


APPLICATION_NAME = "Auto OTJ Logger"
MAIN_EXECUTABLE = "AutoOTJLogger.exe"
UNINSTALL_EXECUTABLE = "AutoOTJLoggerUninstall.exe"
MANIFEST_RELATIVE_PATH = "_internal/uninstall_manifest.json"
HISTORY_FILENAME = "submission_history.csv"
SUBMISSION_LOG_FILENAME = "submitted.log"
APP_DATA_DIR = (
    Path(
        os.environ.get("LOCALAPPDATA")
        or Path.home() / "AppData" / "Local"
    )
    / APPLICATION_NAME
)

_CLEANUP_SCRIPT = r"""param(
    [int]$ParentProcessId,
    [string]$InstallDirectory,
    [string]$WorkerDirectory
)

$ErrorActionPreference = "Stop"
$cleanupMessage = $null

try {
    $deadline = [DateTime]::UtcNow.AddMinutes(30)
    while ($true) {
        $parent = Get-Process -Id $ParentProcessId -ErrorAction SilentlyContinue
        if ($null -eq $parent -or $parent.ProcessName -ne "AutoOTJLoggerUninstall") {
            break
        }
        if ([DateTime]::UtcNow -gt $deadline) {
            throw "The uninstaller did not close in time."
        }
        Start-Sleep -Milliseconds 250
    }

    $root = [System.IO.Path]::GetFullPath($InstallDirectory)
    $rootItem = Get-Item -LiteralPath $root -Force
    if (($rootItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "The application folder is a link or junction; it was not removed."
    }

    $manifestDirectory = Join-Path $root "_internal"
    $manifestDirectoryItem = Get-Item -LiteralPath $manifestDirectory -Force
    if (($manifestDirectoryItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "The application manifest folder is a link or junction."
    }
    $manifestPath = Join-Path $root "_internal\uninstall_manifest.json"
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $files = @($manifest.files)
    if ($manifest.version -ne 1 `
        -or $files -cnotcontains "AutoOTJLogger.exe" `
        -or $files -cnotcontains "AutoOTJLoggerUninstall.exe" `
        -or $files -cnotcontains "_internal/uninstall_manifest.json" `
        -or -not ($files | Where-Object { $_.StartsWith("_internal/") })) {
        throw "The application file manifest is invalid."
    }

    $rootPrefix = $root
    if (-not $rootPrefix.EndsWith("\")) {
        $rootPrefix += "\"
    }
    $directories = [System.Collections.Generic.List[string]]::new()

    foreach ($relativePath in $files) {
        if ($relativePath -isnot [string] `
            -or [System.IO.Path]::IsPathRooted($relativePath) `
            -or $relativePath.Contains("\") `
            -or $relativePath.Contains(":")) {
            throw "The application file manifest contains an unsafe path."
        }

        $parts = $relativePath -split "/"
        if ($parts.Length -eq 0 -or ($parts | Where-Object { $_ -in @("", ".", "..") })) {
            throw "The application file manifest contains an unsafe path."
        }

        $target = $root
        for ($index = 0; $index -lt $parts.Length; $index++) {
            $target = Join-Path $target $parts[$index]
            if ($index -lt ($parts.Length - 1)) {
                $directories.Add($target)
                if (Test-Path -LiteralPath $target) {
                    $parentItem = Get-Item -LiteralPath $target -Force
                    if (($parentItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
                        throw "An application folder is a link or junction; files were not removed."
                    }
                }
            }
        }

        $fullTarget = [System.IO.Path]::GetFullPath($target)
        if (-not $fullTarget.StartsWith($rootPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
            throw "The application file manifest points outside its folder."
        }

        if (Test-Path -LiteralPath $fullTarget) {
            $targetItem = Get-Item -LiteralPath $fullTarget -Force
            if (($targetItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -eq 0 `
                -and $targetItem.PSIsContainer) {
                throw "An expected application file was replaced by a folder."
            }
            Remove-Item -LiteralPath $fullTarget -Force -ErrorAction Stop
        }
    }

    foreach ($directory in ($directories | Sort-Object -Unique { $_.Length } -Descending)) {
        if (Test-Path -LiteralPath $directory -PathType Container) {
            $directoryItem = Get-Item -LiteralPath $directory -Force
            if (($directoryItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -eq 0) {
                $children = @(Get-ChildItem -LiteralPath $directory -Force)
                if ($children.Count -eq 0) {
                    Remove-Item -LiteralPath $directory -Force -ErrorAction Stop
                }
            }
        }
    }

    $remaining = @(Get-ChildItem -LiteralPath $root -Force)
    if ($remaining.Count -eq 0) {
        Remove-Item -LiteralPath $root -Force -ErrorAction Stop
    }
}
catch {
    $cleanupMessage = "App data was cleaned, but the uninstaller could not remove some packaged application files:`n`n" +
        $_.Exception.Message
}

try {
    Remove-Item -LiteralPath $WorkerDirectory -Recurse -Force -ErrorAction Stop
}
catch {
    if ($null -eq $cleanupMessage) {
        $cleanupMessage = "The temporary uninstall helper could not be removed:`n`n" +
            $_.Exception.Message
    }
}

if ($null -ne $cleanupMessage) {
    Add-Type -AssemblyName System.Windows.Forms
    [void][System.Windows.Forms.MessageBox]::Show(
        $cleanupMessage,
        "Auto OTJ Logger uninstall",
        [System.Windows.Forms.MessageBoxButtons]::OK,
        [System.Windows.Forms.MessageBoxIcon]::Warning
    )
}
"""


class UninstallError(RuntimeError):
    """Raised when uninstall safety checks or filesystem operations fail."""


def _is_reparse_point(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (is_junction is not None and is_junction())


def _validate_relative_file(relative_path: str) -> tuple[str, ...]:
    if (
        not relative_path
        or "\\" in relative_path
        or ":" in relative_path
        or relative_path.startswith("/")
    ):
        raise UninstallError("The application file manifest contains an unsafe path.")
    parts = tuple(relative_path.split("/"))
    if any(part in {"", ".", ".."} for part in parts):
        raise UninstallError("The application file manifest contains an unsafe path.")
    return parts


def write_install_manifest(install_dir: Path) -> Path:
    root = install_dir.resolve()
    if _is_reparse_point(install_dir) or not root.is_dir():
        raise UninstallError("The packaged application folder is not a normal directory.")

    internal_dir = root / "_internal"
    if (
        not (root / MAIN_EXECUTABLE).is_file()
        or not (root / UNINSTALL_EXECUTABLE).is_file()
        or _is_reparse_point(internal_dir)
        or not internal_dir.is_dir()
    ):
        raise UninstallError("The packaged application files are incomplete.")

    manifest_path = root / MANIFEST_RELATIVE_PATH
    files: list[str] = []
    for path in root.rglob("*"):
        if _is_reparse_point(path):
            raise UninstallError(
                f"The package contains a link or junction that cannot be recorded: {path}"
            )
        if path.is_file() and path != manifest_path:
            files.append(path.relative_to(root).as_posix())

    if not any(path.startswith("_internal/") for path in files):
        raise UninstallError("The packaged application has no internal runtime files.")

    files.append(MANIFEST_RELATIVE_PATH)
    manifest_path.write_text(
        json.dumps({"version": 1, "files": sorted(files)}, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest_path


def read_install_manifest(install_dir: Path) -> tuple[str, ...]:
    if _is_reparse_point(install_dir):
        raise UninstallError("The application folder is a link or junction.")
    try:
        root = install_dir.resolve()
    except OSError as exc:
        raise UninstallError(f"Could not resolve the application folder: {exc}") from exc
    manifest_path = root / MANIFEST_RELATIVE_PATH
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise UninstallError(
            f"Could not read the application file manifest: {exc}"
        ) from exc

    if not isinstance(manifest, dict) or manifest.get("version") != 1:
        raise UninstallError("The application file manifest has an unsupported format.")
    files = manifest.get("files")
    if not isinstance(files, list) or not all(isinstance(item, str) for item in files):
        raise UninstallError("The application file manifest has an invalid file list.")
    if len(files) != len(set(files)):
        raise UninstallError("The application file manifest contains duplicate paths.")

    required = {
        MAIN_EXECUTABLE,
        UNINSTALL_EXECUTABLE,
        MANIFEST_RELATIVE_PATH,
    }
    if not required.issubset(files) or not any(
        path.startswith("_internal/") for path in files
    ):
        raise UninstallError("The application file manifest is incomplete.")

    for relative_path in files:
        parts = _validate_relative_file(relative_path)
        parent = root
        for part in parts[:-1]:
            parent = parent / part
            if _is_reparse_point(parent):
                raise UninstallError(
                    f"An application folder is a link or junction: {parent}"
                )
        target = root.joinpath(*parts)
        if target.exists() and target.is_dir() and not _is_reparse_point(target):
            raise UninstallError(
                f"An expected application file was replaced by a folder: {target}"
            )
    return tuple(files)


def _remove_path(path: Path) -> None:
    if _is_reparse_point(path):
        if path.is_dir():
            path.rmdir()
        else:
            path.unlink()
    elif path.is_dir():
        for child in path.iterdir():
            _remove_path(child)
        path.rmdir()
    elif path.exists():
        path.unlink()


def cleanup_app_data(data_dir: Path, keep_submission_data: bool) -> None:
    preserved_names = (
        {HISTORY_FILENAME.casefold(), SUBMISSION_LOG_FILENAME.casefold()}
        if keep_submission_data
        else set()
    )
    try:
        if _is_reparse_point(data_dir):
            raise UninstallError(f"App data folder is a link or junction: {data_dir}")
        if not data_dir.exists():
            return
        for child in list(data_dir.iterdir()):
            if child.name.casefold() in preserved_names:
                if _is_reparse_point(child):
                    raise UninstallError(
                        f"Cannot preserve a linked submission record: {child}"
                    )
                if child.is_file():
                    continue
            _remove_path(child)
        if not any(data_dir.iterdir()):
            data_dir.rmdir()
    except UninstallError:
        raise
    except OSError as exc:
        raise UninstallError(f"Could not clean app data at {data_dir}: {exc}") from exc


def application_is_running() -> bool:
    result = subprocess.run(
        [
            "tasklist",
            "/FI",
            f"IMAGENAME eq {MAIN_EXECUTABLE}",
            "/FO",
            "CSV",
            "/NH",
        ],
        check=True,
        capture_output=True,
        text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return any(
        row and row[0].casefold() == MAIN_EXECUTABLE.casefold()
        for row in csv.reader(result.stdout.splitlines())
    )


def schedule_installation_cleanup(install_dir: Path) -> None:
    powershell = shutil.which("powershell.exe")
    if powershell is None:
        raise UninstallError("Windows PowerShell could not be found.")

    worker_dir = Path(tempfile.mkdtemp(prefix="auto-otj-logger-uninstall-"))
    script_file = worker_dir / "remove_installation.ps1"
    try:
        script_file.write_text(_CLEANUP_SCRIPT, encoding="utf-8")
        subprocess.Popen(
            [
                powershell,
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
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            close_fds=True,
        )
    except OSError as exc:
        try:
            shutil.rmtree(worker_dir)
        except OSError as cleanup_exc:
            raise UninstallError(
                f"Could not start app-folder cleanup ({exc}); temporary cleanup "
                f"also failed ({cleanup_exc})."
            ) from cleanup_exc
        raise UninstallError(f"Could not start app-folder cleanup: {exc}") from exc


def _show_startup_error(message: str) -> None:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("Auto OTJ Logger uninstall", message, parent=root)
    root.destroy()


def main() -> int:
    if sys.platform != "win32":
        _show_startup_error("This uninstaller is for the Windows release only.")
        return 1

    if not APP_DATA_DIR.is_absolute():
        _show_startup_error("Could not determine the Auto OTJ Logger app data folder.")
        return 1

    install_dir = Path(sys.executable).resolve().parent
    try:
        read_install_manifest(install_dir)
    except UninstallError as exc:
        _show_startup_error(str(exc))
        return 1

    root = tk.Tk()
    root.title("Uninstall Auto OTJ Logger")
    root.resizable(False, False)
    root.columnconfigure(0, weight=1)
    frame = ttk.Frame(root, padding=18)
    frame.grid(row=0, column=0, sticky="nsew")
    frame.columnconfigure(0, weight=1)

    ttk.Label(
        frame,
        text="Choose what to do with Auto OTJ Logger's local data.",
        wraplength=520,
    ).grid(row=0, column=0, sticky="w", pady=(0, 10))
    keep_data = tk.StringVar(value="keep")
    ttk.Radiobutton(
        frame,
        text="Remove all local data, including submission history",
        variable=keep_data,
        value="delete",
    ).grid(row=1, column=0, sticky="w", pady=3)
    ttk.Radiobutton(
        frame,
        text="Keep submission history and duplicate protection",
        variable=keep_data,
        value="keep",
    ).grid(row=2, column=0, sticky="w", pady=3)
    ttk.Label(
        frame,
        text=(
            "Keeping records preserves submission_history.csv and submitted.log. "
            "The history contains your submitted descriptions. Other app data, "
            "including entry files, browser profiles, settings, and diagnostics, "
            "will be removed."
        ),
        wraplength=520,
        justify="left",
    ).grid(row=3, column=0, sticky="w", pady=(8, 12))
    ttk.Label(
        frame,
        text=(
            f"App data: {APP_DATA_DIR}\n"
            f"Package folder: {install_dir}\n"
            "Only packaged files are removed from the package folder; other files "
            "you added there are left alone."
        ),
        wraplength=520,
        justify="left",
    ).grid(row=4, column=0, sticky="w", pady=(0, 14))

    buttons = ttk.Frame(frame)
    buttons.grid(row=5, column=0, sticky="e")
    ttk.Button(buttons, text="Cancel", command=root.destroy).grid(
        row=0, column=0, padx=(0, 8)
    )

    def uninstall() -> None:
        try:
            if application_is_running():
                messagebox.showwarning(
                    "Close Auto OTJ Logger first",
                    "Close Auto OTJ Logger and its dedicated Edge or Brave window, "
                    "then try again.",
                    parent=root,
                )
                return
        except (OSError, subprocess.SubprocessError) as exc:
            messagebox.showerror(
                "Could not check running processes",
                str(exc),
                parent=root,
            )
            return

        keep_submission_data = keep_data.get() == "keep"
        if keep_submission_data:
            details = (
                "Keep submission_history.csv and submitted.log. This retains the "
                "visible history and duplicate protection, but the history file "
                "contains full submission descriptions."
            )
        else:
            details = (
                "Delete all Auto OTJ Logger local data, including the submission "
                "history and duplicate-protection records."
            )
        if not messagebox.askyesno(
            "Confirm uninstall",
            f"{details}\n\nThe packaged application files will also be removed "
            "from:\n{install_dir}\n\nUnrecognized files in that folder will remain.",
            icon="warning",
            parent=root,
        ):
            return

        try:
            cleanup_app_data(APP_DATA_DIR, keep_submission_data)
        except UninstallError as exc:
            messagebox.showerror("Could not clean app data", str(exc), parent=root)
            return

        try:
            schedule_installation_cleanup(install_dir)
        except UninstallError as exc:
            messagebox.showerror(
                "Uninstall incomplete",
                f"App data cleanup finished, but app-folder removal could not be "
                f"scheduled: {exc}\n\nYou can close this window and remove the "
                "downloaded app folder manually.",
                parent=root,
            )
            return

        messagebox.showinfo(
            "Uninstall started",
            "Local data cleanup is complete. The uninstaller will remove the "
            "packaged app files as this window closes.",
            parent=root,
        )
        root.destroy()

    ttk.Button(buttons, text="Uninstall", command=uninstall).grid(row=0, column=1)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
