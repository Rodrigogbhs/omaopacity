#!/usr/bin/env python3
"""Parse QML using Qt's formatter without rewriting any source files.

This deliberately checks syntax, not unresolved Quickshell/Omarchy types.
Run qml_smoke.py on an Omarchy installation for an actual runtime check.
"""

from pathlib import Path
import shutil
import subprocess
import sys


def main():
    parser = shutil.which("qmlformat")
    if not parser:
        parser = next((str(path) for path in (
            Path("/usr/lib/qt6/bin/qmlformat"),
            Path("/usr/lib64/qt6/bin/qmlformat"),
        ) if path.is_file()), None)
    if not parser:
        print("Qt 6 qmlformat is required for the QML syntax check.", file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parents[1]
    sources = sorted(path for path in root.rglob("*.qml") if ".git" not in path.parts)
    if not sources:
        print("No QML sources found.", file=sys.stderr)
        return 1
    failed = False
    for source in sources:
        result = subprocess.run(
            [parser, "--ignore-settings", str(source)], stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE, text=True, timeout=30,
        )
        if result.returncode:
            print(f"QML parse failed: {source.relative_to(root)}", file=sys.stderr)
            print(result.stderr, file=sys.stderr)
            failed = True
    if not failed:
        print(f"QML syntax passed: {len(sources)} files")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
