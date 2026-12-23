"""Applies fixes.py to the programs in converted/ and writes the result to repaired/. Run: python repair/build.py"""
from pathlib import Path

from fixes import repair

root = Path(__file__).resolve().parent.parent
(root / "repaired").mkdir(exist_ok=True)
for f in sorted((root / "converted").glob("*.py")):
    code, _ = repair(f.stem, f.read_text())
    (root / "repaired" / f.name).write_text(code)
