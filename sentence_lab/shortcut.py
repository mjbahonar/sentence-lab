"""A Windows shortcut with the icon of the app: in the Start menu (from there it can be pinned to the taskbar) and in the app folder."""
import os
import subprocess
import sys
from pathlib import Path

from .errors import ApiError

ROOT = Path(__file__).resolve().parent.parent
ICON = Path(__file__).resolve().parent / "icon.ico"
NAME = "Sentence Lab.lnk"

# The values come through the environment, so no folder name needs quoting. WindowStyle 7 = minimised.
SCRIPT = """
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$shell = New-Object -ComObject WScript.Shell
$folders = if ($env:SL_FOLDERS) { $env:SL_FOLDERS -split '\\|' } else { [Environment]::GetFolderPath('Programs'), $env:SL_ROOT }
foreach ($folder in $folders) {
  $file = Join-Path $folder $env:SL_NAME
  $s = $shell.CreateShortcut($file)
  $s.TargetPath = $env:SL_PYTHON
  $s.Arguments = '"' + (Join-Path $env:SL_ROOT 'run.py') + '"'
  $s.WorkingDirectory = $env:SL_ROOT
  $s.IconLocation = $env:SL_ICON + ',0'
  $s.Description = 'Learn any language with sentences'
  $s.WindowStyle = 7
  $s.Save()
  Write-Output $file
}
"""


def create(folders=None):
    """Make the shortcuts and return their paths. folders: other places than the Start menu and the app folder (tests)."""
    if os.name != "nt":
        raise RuntimeError("Shortcuts are made only on Windows.")
    env = dict(os.environ, SL_NAME=NAME, SL_ROOT=str(ROOT), SL_ICON=str(ICON), SL_PYTHON=sys.executable,
               SL_FOLDERS="|".join(str(f) for f in folders or []))
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SCRIPT], env=env, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip() or "PowerShell could not make the shortcut.")
    return [line.strip() for line in r.stdout.decode("utf-8", "replace").splitlines() if line.strip()]


def folders():
    """{"menu": Start menu, "desktop": desktop} as Windows knows them (they can be moved, for example to OneDrive)."""
    import ctypes
    out = {}
    for name, number in (("menu", 2), ("desktop", 16)):
        buf = ctypes.create_unicode_buffer(300)
        if ctypes.windll.shell32.SHGetFolderPathW(None, number, None, 0, buf) == 0:
            out[name] = Path(buf.value)
    return out


def places():
    """Where the icon is: {"menu": bool, "desktop": bool}; None where shortcuts are not possible."""
    return {k: (f / NAME).is_file() for k, f in folders().items()} if os.name == "nt" else None


def switch(place, on):
    where = folders().get(place) if os.name == "nt" else None
    if not where:
        raise ApiError(400, "The icon cannot be put there.")
    try:
        if on:
            create([where])
        elif (where / NAME).is_file():
            (where / NAME).unlink()
    except (OSError, RuntimeError) as e:
        raise ApiError(503, "The icon could not be changed: %s" % e)
    return places()


def main():
    try:
        made = create()
    except (OSError, RuntimeError) as e:
        return "The shortcut could not be made: %s" % e
    print("Made:\n  " + "\n  ".join(made))
    print("Press the Windows key and type Sentence Lab. To pin it: right-click it there, then Pin to taskbar.")
    print("Moved the app folder? Run this once more.")
    return 0
