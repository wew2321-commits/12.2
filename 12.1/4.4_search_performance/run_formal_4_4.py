from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent

cmd = [
    sys.executable,
    str(HERE / "exp_4_4.py"),
    "--outdir", str(HERE / "outputs"),
]
print("Running the full formal Chapter 4.4 experiment (K: 30 repeats; scale: 5 repeats; warm-ups: 2).")
print(" ".join(cmd))
raise SystemExit(subprocess.call(cmd, cwd=HERE))
