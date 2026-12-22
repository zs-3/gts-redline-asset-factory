#!/usr/bin/env python3
import json, pathlib, sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "output/vehicles-v1")
manifest_path = root / "manifest.json"
if not manifest_path.is_file():
    raise SystemExit(f"manifest missing: {manifest_path}")
manifest = json.loads(manifest_path.read_text())
errors = []
for name, item in manifest.items():
    for ext in ("blend", "glb", "png"):
        p = root / f"{name}.{ext}"
        if not p.is_file() or p.stat().st_size < (2048 if ext == "blend" else 512):
            errors.append(f"missing or suspiciously small: {p}")
    tris = int(item.get("triangles", 0))
    if tris <= 0:
        errors.append(f"{name}: invalid triangle count {tris}")
    if tris > 30000:
        errors.append(f"{name}: {tris:,} triangles exceeds 30,000 cap")
if not manifest:
    errors.append("manifest has no assets")
if errors:
    print("\n".join(errors))
    raise SystemExit(1)
print(f"Validated {len(manifest)} assets; all under 30,000 triangles.")
for name, item in manifest.items():
    print(f"  {name:20s} {item['triangles']:>6,} tris")
