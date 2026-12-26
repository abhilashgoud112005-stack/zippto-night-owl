"""Rebuild from the original competition files."""
import os
from pathlib import Path
import subprocess
import sys

STEPS = [
    "profiling",
    "cleaning",
    "economics",
    "run_queries",
    "experiment",
    "customer_behaviour",
    "forecasting",
    "build_reports",
    "build_database",
]

if __name__ == "__main__":
    for step in STEPS:
        print("Running", step, flush=True)
        subprocess.run([sys.executable, "-m", "src."+step], check=True,
                       cwd=Path(__file__).resolve().parent, env=dict(os.environ, PYTHONUTF8="1"))
