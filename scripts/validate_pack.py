#!/usr/bin/env python3
"""Strict structural checks for GTS: REDLINE vehicles v2."""
import json, os, sys

root = sys.argv[1] if len(sys.argv) > 1 else "output/vehicles-v2"
required = ["sedan", "luxury_sedan", "taxi", "police_cruiser", "racer", "supercar", "muscle", "suv"]
errors = []
for name in required:
    for ext in (".blend", ".glb"):
        path = os.path.join(root, name + ext)
        if not os.path.isfile(path):
            errors.append("Missing: " + path)
        elif os.path.getsize(path) < 2048:
            errors.append("Suspiciously small: " + path)

for filename in ("manifest.json", "vehicles_contact_sheet.png", "vehicles_v2_master.blend"):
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
    except Exception as exc:
        errors.append("Invalid manifest: " + str(exc))

if errors:
    print("\n".join(errors))
    sys.exit(1)
print("Vehicle v2 pack validation passed: %d vehicles, GLB + BLEND + preview." % len(required))
