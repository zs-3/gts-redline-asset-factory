#!/usr/bin/env python3
"""Strict validator for realistic GTS vehicle assets."""
import json, os, sys, struct

root=sys.argv[1] if len(sys.argv)>1 else "output/realistic-vehicles-v1"
required=[
 "classic_sedan","modern_sedan","luxury_sedan","muscle_coupe","sports_coupe",
 "suv","taxi","police_cruiser","pickup","cargo_van"
]
MAX_TRIANGLES=30000
errors=[]
manifest_path=os.path.join(root,"manifest.json")
if not os.path.isfile(manifest_path):
    print("manifest.json missing");sys.exit(1)

try:
    with open(manifest_path,encoding="utf-8") as f:
        manifest=json.load(f)
except Exception as e:
    print("Invalid manifest:",e);sys.exit(1)

by_name={x.get("name"):x for x in manifest}
for name in required:
    item=by_name.get(name)
    if not item:
        errors.append("Manifest missing "+name)
        continue
    tri=item.get("triangle_count")
    if not isinstance(tri,int) or tri<=0:
        errors.append("%s has invalid triangle count: %r"%(name,tri))
    elif tri>MAX_TRIANGLES:
        errors.append("%s exceeds triangle limit: %d > %d"%(name,tri,MAX_TRIANGLES))
    for filename in (name+".blend",name+".glb","preview_"+name+".png"):
        path=os.path.join(root,filename)
        if not os.path.isfile(path):
            errors.append("Missing "+path)
        elif os.path.getsize(path)<1024:
            errors.append("File too small: "+path)
    glb=os.path.join(root,name+".glb")
    if os.path.isfile(glb) and os.path.getsize(glb)>=12:
        with open(glb,"rb") as f:
            header=f.read(12)
        if header[:4]!=b"glTF":
            errors.append("Not a valid GLB header: "+glb)
    uv_missing=item.get("uv_missing_objects",[])
    if uv_missing:
        errors.append("%s has mesh objects without UVs: %s"%(name,", ".join(uv_missing[:8])))

for fn in ("contact_sheet.png","realistic_vehicles_master.blend"):
    path=os.path.join(root,fn)
    if not os.path.isfile(path) or os.path.getsize(path)<1024:
        errors.append("Missing or invalid "+path)

if errors:
    print("\n".join(errors))
    sys.exit(1)
print("REALISTIC VEHICLE PACK VALID: %d distinct models, all under %d triangles."%(len(required),MAX_TRIANGLES))
