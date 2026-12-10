"""Build and verify the Team 05 submission package.

Member 5 (E) owns this file.  The build copies the official entry point and the
``tablut_bot`` package into a clean directory, rejects any import outside the
Python standard library, runs a smoke test from the packaged directory, and
optionally writes the submission zip.

Run:

    python build_team.py
    python build_team.py --no-zip --skip-smoke
"""

from __future__ import annotations

import argparse
import ast
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parent
ENTRY = "Team05.py"
PACKAGE = "tablut_bot"
LOCAL_MODULES = {Path(ENTRY).stem, PACKAGE}
SMOKE_TEST = """
from Team05 import Player
from tablut_bot import is_legal_move

BOARD = [
    [".", ".", ".", "A", "A", "A", ".", ".", "."],
    [".", ".", ".", ".", "A", ".", ".", ".", "."],
    [".", ".", ".", ".", "D", ".", ".", ".", "."],
    ["A", ".", ".", ".", "D", ".", ".", ".", "A"],
    ["A", "A", "D", "D", "K", "D", "D", "A", "A"],
    ["A", ".", ".", ".", "D", ".", ".", ".", "A"],
    [".", ".", ".", ".", "D", ".", ".", ".", "."],
    [".", ".", ".", ".", "A", ".", ".", ".", "."],
    [".", ".", ".", "A", "A", "A", ".", ".", "."],
]

player = Player()
assert player.TOTAL_SECONDS <= 60.0, player.TOTAL_SECONDS
move = player.play_attacker([list(row) for row in BOARD])
assert is_legal_move(BOARD, True, move), move
print("smoke ok")
"""


def third_party_imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
    allowed = set(sys.stdlib_module_names) | LOCAL_MODULES | {"__future__"}
    return sorted(name for name in names if name not in allowed)


def check_imports(root: Path) -> list[str]:
    problems = []
    for path in sorted(root.rglob("*.py")):
        for name in third_party_imports(path):
            problems.append(f"{path.relative_to(root)} imports {name}")
    return problems


def run_smoke_test(root: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-c", SMOKE_TEST],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise SystemExit(f"smoke test failed:\n{result.stdout}\n{result.stderr}")
    print(result.stdout.strip())


def build(output: Path, make_zip: bool = True, smoke: bool = True) -> Path:
    if not (PROJECT_ROOT / ENTRY).is_file():
        raise SystemExit(f"missing entry point: {PROJECT_ROOT / ENTRY}")
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    shutil.copy2(PROJECT_ROOT / ENTRY, output / ENTRY)
    shutil.copytree(
        PROJECT_ROOT / PACKAGE,
        output / PACKAGE,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )

    problems = check_imports(output)
    if problems:
        shutil.rmtree(output)
        raise SystemExit("non-standard imports found:\n  " + "\n  ".join(problems))

    if smoke:
        run_smoke_test(output)

    if make_zip:
        archive = output.with_suffix(".zip")
        if archive.exists():
            archive.unlink()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as handle:
            for path in sorted(output.rglob("*")):
                if path.is_file():
                    handle.write(path, Path("Team05") / path.relative_to(output))
        return archive
    return output


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Build the Team 05 submission package")
    parser.add_argument("--output", default=str(PROJECT_ROOT / "dist" / "Team05"))
    parser.add_argument("--no-zip", action="store_true")
    parser.add_argument("--skip-smoke", action="store_true")
    args = parser.parse_args(argv)

    output = Path(args.output)
    result = build(output, make_zip=not args.no_zip, smoke=not args.skip_smoke)
    print(f"built {result}")
    for path in sorted(output.rglob("*.py")):
        print(f"  {path.relative_to(output)}  {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
