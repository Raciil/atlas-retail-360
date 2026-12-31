"""Copie les fichiers STANDARD a plat dans data/raw/standard_flat."""
import shutil
from pathlib import Path

SRC = Path("data/raw/standard")
DST = Path("data/raw/standard_flat")

DST.mkdir(parents=True, exist_ok=True)
count = 0

for f in SRC.rglob("*B0001_FULL*"):
    if f.suffix not in {".csv", ".jsonl", ".parquet"}:
        continue
    name = f"{f.parent.name}__{f.name}" if f.name.startswith("B0001") else f.name
    shutil.copy2(f, DST / name)
    print(name)
    count += 1

print(count, "fichiers copies (attendu : 14)")