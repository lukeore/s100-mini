"""Export STEP models for all project boards with KiCad CLI.

Run from any directory with: python tools/export_steps.py
"""

import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BOARDS = (
    ("controller/controller.kicad_pcb", "controller/controller.step"),
    ("tree/tree_a.kicad_pcb", "tree/tree_a.step"),
    ("tree/tree_b.kicad_pcb", "tree/tree_b.step"),
    ("plate/plate.kicad_pcb", "plate/plate.step"),
)


def find_kicad_cli():
    cli = shutil.which("kicad-cli")
    if cli:
        return cli

    installed_cli = Path(r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe")
    if installed_cli.is_file():
        return str(installed_cli)

    raise SystemExit("kicad-cli was not found on PATH or in the default KiCad 10 install directory.")


def main():
    cli = find_kicad_cli()
    failures = []

    for board_name, step_name in BOARDS:
        board = ROOT / board_name
        output = ROOT / step_name
        if not board.is_file():
            failures.append(f"{board_name}: board file not found")
            continue

        print(f"Exporting {board_name} -> {step_name}", flush=True)
        command = [
            cli,
            "pcb",
            "export",
            "step",
            "--subst-models",
            "--include-tracks",
            "--include-pads",
            "--include-silkscreen",
            "--include-soldermask",
            "--drill-origin",
            "--min-distance=0.001mm",
            "-f",
            "-o",
            str(output),
            str(board),
        ]
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode != 0:
            failures.append(f"{board_name}: kicad-cli exited with code {result.returncode}")

    if failures:
        raise SystemExit("STEP export failed:\n" + "\n".join(failures))


if __name__ == "__main__":
    main()
