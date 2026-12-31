import shutil
from pathlib import Path

src = Path("data/raw/standard/clean")
dst = Path("data/raw/standard_flat")
dst.mkdir(parents=True, exist_ok=True)

total = 0
for folder in sorted(p for p in src.iterdir() if p.is_dir()):
    files = [f for f in folder.rglob("*") if f.suffix in {".csv", ".jsonl", ".parquet"}]
    if len(files) != 1:
        raise SystemExit(f"{folder.name}: {[f.name for f in files]}")
    name = f"{folder.name}__B0001_FULL{files[0].suffix}"
    shutil.copy2(files[0], dst / name)
    print(files[0].name, "->", name)
    total += 1

