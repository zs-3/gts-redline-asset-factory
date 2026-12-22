#!/usr/bin/env python3
"""Basic structural checks for a generated asset pack."""
import os,sys,json
root=sys.argv[1] if len(sys.argv)>1 else "output/vehicles-v1"
required=["sedan","sports_coupe","taxi","police_cruiser","suv"]
errors=[]
for name in required:
    for ext in (".blend",".glb"):
        p=os.path.join(root,name+ext)
        if not os.path.isfile(p) or os.path.getsize(p)<1024:
            errors.append("Missing or suspiciously small: "+p)
manifest=os.path.join(root,"manifest.json")
if not os.path.isfile(manifest): errors.append("manifest.json missing")
else:
    try:
        data=json.load(open(manifest,encoding="utf-8"))
        if len(data)<len(required): errors.append("Manifest has fewer assets than expected")
    except Exception as e: errors.append("Invalid manifest: "+str(e))
if errors:
    print("\n".join(errors)); sys.exit(1)
print("Asset pack validation passed.")
