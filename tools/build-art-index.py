#!/usr/bin/env python3
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
art = root / "museum" / "art"
files = []
for path in sorted(art.rglob("*")):
    if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".webm"}:
        rel = path.relative_to(art)
        if rel.parts and rel.parts[0] == "roomless":
            continue
        files.append(rel.as_posix())

art.mkdir(parents=True, exist_ok=True)
(art / "index.json").write_text(json.dumps(files, indent=2) + "\n", encoding="utf-8")
print(f"Wrote {art / 'index.json'} with {len(files)} files")
