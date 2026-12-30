"""Copie les fichiers MICRO a plat : data/raw/micro_flat/Txx/<fichiers>
(structure attendue par bronze_micro.sql dans le volume Databricks)."""
import shutil
from pathlib import Path

SRC = Path("data/raw/micro/clean")
DST = Path("data/raw/micro_flat")

if DST.exists():
    shutil.rmtree(DST)

for case in sorted(SRC.glob("T*")):
    out = DST / case.name
    out.mkdir(parents=True, exist_ok=True)
    for f in case.rglob("*"):
        if f.is_file():
            shutil.copy2(f, out / f.name)
    print(case.name, "->", len(list(out.iterdir())), "fichiers")
