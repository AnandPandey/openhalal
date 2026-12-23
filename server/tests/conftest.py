import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / "python", ROOT / "server"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
