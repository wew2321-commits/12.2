#!/usr/bin/env python3
"""Prepare Section 4.1 environment metadata and supplementary rule tables."""
from pathlib import Path
import subprocess, sys

HERE = Path(__file__).resolve().parent
for script in ("collect_environment.py", "export_supplementary_rules.py"):
    subprocess.run([sys.executable, str(HERE / script)], check=True, cwd=HERE)
print("Section 4.1 setup outputs are in", HERE / "outputs")
