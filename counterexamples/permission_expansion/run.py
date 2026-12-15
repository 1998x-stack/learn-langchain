"""Execute the corresponding V06 experiment in a separate process."""
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    raise SystemExit(subprocess.call([sys.executable, str(root / "harness-evolution/execution_experiments.py"), "permission_expansion"], timeout=20))
