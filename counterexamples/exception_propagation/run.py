"""Run the actual historical implementation in an isolated process."""
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    raise SystemExit(subprocess.call([sys.executable, str(root / "harness-evolution/experiments.py"), "exception_propagation"], timeout=20))
