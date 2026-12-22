#!/usr/bin/env python3
"""Validate distinct GTS: REDLINE pixel-art vehicle assets."""
import json, os, sys

root = sys.argv[1] if len(sys.argv) > 1 else "output/vehicles-v4"
required = ["old_sedan", "modern_sedan", "muscle_car", "supercar", "suv", "taxi", "police_cruiser", "work_truck", "delivery_van"]
errors = []
for name in required:
    for ext in (".blend", ".glb"):
        path = os.path.join(root, name + ext)
        if not os.path.isfile(path):
            errors.append("Missing: " + path)
        elif os.path.getsize(path) < 2048:
            errors.append("Suspiciously small: " + path)
    preview = os.path.join(root, "preview_" + name + ".png")
    if not os.path.isfile(preview) or os.path.getsize(preview) < 1024:
        errors.append("Missing pixel-art close-up preview: " + preview)

for filename in ("manifest.json", "vehicles_contact_sheet.png", "vehicles_v4_master.blend"):
    path = os.path.join(root, filename)
    if not os.path.isfile(path) or os.path.getsize(path) < 1024:
        errors.append("Missing or invalid: " + path)

manifest_path = os.path.join(root, "manifest.json")
if os.path.isfile(manifest_path):
    try:
        with open(manifest_path, encoding="utf-8") as handle:
            data = json.load(handle)
        names = {item.get("name") for item in data}
        missing = set(required) - names
        if missing:
            errors.append("Manifest missing vehicles: " + ", ".join(sorted(missing)))
        for item in data:
            if not item.get("style"):
                errors.append("Missing silhouette style for: " + str(item.get("name")))
    except Exception as exc:
        errors.append("Invalid manifest: " + str(exc))

if errors:
    print("\n".join(errors))
    sys.exit(1)
print("Pixel vehicle v4 validation passed: %d distinct models with GLB/BLEND and pixel previews." % len(required))
