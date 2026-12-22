"""Procedural GTS: REDLINE vehicle pack builder.

Run with:
  blender --background --python scripts/build_vehicles.py -- --quality preview
"""
import bpy, math, os, sys, json, argparse
from mathutils import Vector

def args_after_dashes():
    argv=sys.argv
    argv=argv[argv.index("--")+1:] if "--" in argv else []
    p=argparse.ArgumentParser()
    p.add_argument("--quality", choices=("preview","final"), default="preview")
    return p.parse_args(argv)

def mat(name, color, metallic=0.0, roughness=0.78):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1)
    m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*color,1)
    bs.inputs["Metallic"].default_value=metallic
    bs.inputs["Roughness"].default_value=roughness
    return m

PALETTE={
 "paint_red":(0.56,0.12,0.12),"paint_blue":(0.12,0.27,0.48),
 "paint_yellow":(0.85,0.55,0.12),"paint_green":(0.22,0.39,0.25),
 "paint_silver":(0.48,0.49,0.48),"paint_black":(0.075,0.075,0.09),
 "glass":(0.055,0.13,0.19),"rubber":(0.035,0.035,0.045),
 "chrome":(0.62,0.62,0.56),"lamp":(0.95,0.72,0.32),
 "white":(0.78,0.75,0.66),"red":(0.65,0.08,0.08),"blue":(0.08,0.2,0.55)
}
M={k:mat(k,v,0.25 if k in ("chrome",) else 0.0) for k,v in PALETTE.items()}

def bevel(obj, amount=0.07, segments=1):
    mod=obj.modifiers.new("small silhouette bevels","BEVEL")
    mod.width=amount; mod.segments=segments
    obj.modifiers.new("weighted corner normals","WEIGHTED_NORMAL")
    return obj

def cube(name, loc, scale, material, bevel_amt=0.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if material: o.data.materials.append(material)
    if bevel_amt: bevel(o,bevel_amt,1)
    return o

def mesh_obj(name, verts, faces, material):
    me=bpy.data.meshes.new(name+"Mesh"); me.from_pydata(verts,[],faces); me.materials.append(material)
    ob=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(ob)
    bevel(ob,0.035,1)
    return ob

def wheel(name, x, y, z, radius=0.36, width=0.22):
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius, depth=width,
       end_fill_type="NGON", location=(x,y,z), rotation=(math.pi/2,0,0))
    o=bpy.context.object; o.name=name; o.data.materials.append(M["rubber"])
    bevel(o,0.025,1)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius*0.52, depth=width+0.018,
       location=(x,y,z), rotation=(math.pi/2,0,0))
    hub=bpy.context.object; hub.name=name+"_hub"; hub.data.materials.append(M["chrome"])
    bevel(hub,0.015,1)
    return o

def make_car(spec, out_dir):
    bpy.ops.object.select_all(action="DESELECT")
    root=bpy.data.objects.new(spec["name"],None); bpy.context.collection.objects.link(root)
    # Dimensions and recognisable shoulder/hood/trunk profile. Front points toward -Y.
    L=spec.get("length",4.25); W=spec.get("width",1.82); H=spec.get("height",1.25)
    z0=0.68
    lower=cube(spec["name"]+"_lower_body",(0,0,z0),(W,L*0.94,H*0.55),M[spec["paint"]],0.13)
    lower.parent=root
    hood=cube(spec["name"]+"_hood",(0,-L*0.31,z0+H*0.27),(W*0.96,L*0.30,H*0.17),M[spec["paint"]],0.09); hood.parent=root
    trunk=cube(spec["name"]+"_trunk",(0,L*0.34,z0+H*0.22),(W*0.95,L*0.23,H*0.14),M[spec["paint"]],0.07); trunk.parent=root
    # Tapered greenhouse / cabin mesh with sloped windshield and rear glass surfaces.
    y1=-L*0.23; y2=L*0.20; zb=z0+H*0.39; zt=zb+H*0.57
    inset=W*0.17
    verts=[(-W*.44,y1,zb),(W*.44,y1,zb),(-W*.44,y2,zb),(W*.44,y2,zb),
           (-W*.34,y1+0.17,zt),(W*.34,y1+0.17,zt),(-W*.34,y2-0.11,zt),(W*.34,y2-0.11,zt)]
    faces=[(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5),(4,5,7,6)]
    cab=mesh_obj(spec["name"]+"_cabin",verts,faces,M[spec["paint"]]); cab.parent=root
    # Front and rear glass panels, side windows, pillars as separate contrasting elements.
    cube(spec["name"]+"_front_windshield",(0,y1+0.035,zb+H*.23),(W*.68,0.045,H*.34),M["glass"],0.035).parent=root
    cube(spec["name"]+"_rear_glass",(0,y2-0.03,zb+H*.23),(W*.65,0.04,H*.31),M["glass"],0.025).parent=root
    for side in (-1,1):
        for yy in (-0.075,0.105):
            cube(spec["name"]+"_side_window",(side*W*.405,yy,zb+H*.27),(0.035,0.20,H*.30),M["glass"],0.025).parent=root
        cube(spec["name"]+"_mirror",(side*W*.52,-L*.18,zb+H*.10),(0.13,0.18,0.13),M[spec["paint"]],0.035).parent=root
        cube(spec["name"]+"_door_handle",(side*W*.505,0.02,z0+H*.22),(0.025,0.15,0.045),M["chrome"],0.015).parent=root
    # bumpers, grille, lamps, tail lamps, wheel arch trim and skirts
    for yy in (-L*.48,L*.48):
        cube(spec["name"]+"_bumper",(0,yy,z0-H*.07),(W*1.02,0.16,0.18),M["chrome"],0.035).parent=root
    cube(spec["name"]+"_grille",(0,-L*.493,z0+0.01),(W*.32,0.025,0.18),M["paint_black"],0.025).parent=root
    for x in (-W*.34,W*.34):
        cube(spec["name"]+"_headlamp",(x,-L*.49,z0+0.20),(0.22,0.035,0.13),M["lamp"],0.025).parent=root
        cube(spec["name"]+"_tail_lamp",(x,L*.47,z0+0.20),(0.20,0.035,0.14),M["red"],0.02).parent=root
    for x in (-W*.48,W*.48):
        for y in (-L*.30,L*.30):
            w=wheel(spec["name"]+"_wheel",x,y,0.48,0.34 if spec.get("type")!="suv" else 0.39)
            w.parent=root
            # hub is just created after wheel; parent it too
            bpy.context.view_layer.objects.active=w
            for ob in bpy.context.selected_objects:
                if ob.name.endswith("_hub"): ob.parent=root
    # Small roof details and taxi/police identity
    if spec.get("roof_sign"):
        cube(spec["name"]+"_roof_sign",(0,0,zt+0.08),(0.68,0.32,0.16),M[spec["roof_sign"]],0.035).parent=root
    if spec.get("stripe"):
        for side in (-1,1):
            cube(spec["name"]+"_livery",(side*W*.506,0,z0+0.13),(0.025,L*.54,0.16),M[spec["stripe"]],0.012).parent=root
    # Root at ground, all geometry localised by parenting preserving world transforms.
    root.location=(0,0,0)
    # Collision proxy: hidden in render, named for engine-side extraction.
    col=cube(spec["name"]+"_COL",(0,0,0.75),(W*0.92,L*0.90,1.2),None,0)
    col.display_type="WIRE"; col.hide_render=True; col.parent=root
    # Parent all visible objects associated with this model, preserving transforms.
    for ob in list(bpy.context.scene.objects):
        if ob!=root and ob.parent is None and (ob.name.startswith(spec["name"]+"_")):
            ob.parent=root
    return root

def setup_scene(out_dir, quality):
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    # Ground plane and studio setup
    floor=mat("preview_ground",(0.105,0.10,0.13))
    cube("preview_ground",(0,0,-0.12),(30,30,0.2),floor,0)
    bpy.ops.object.light_add(type="AREA", location=(5,-7,12)); light=bpy.context.object
    light.data.energy=1800; light.data.shape="DISK"; light.data.size=9
    bpy.ops.object.camera_add(location=(10,-13,12)); cam=bpy.context.object
    cam.rotation_euler=(Vector((0,0,0.8))-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="ORTHO"; cam.data.ortho_scale=17
    bpy.context.scene.camera=cam
    scene=bpy.context.scene; scene.render.engine="BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples=16 if quality=="preview" else 48
    scene.render.resolution_x=1400; scene.render.resolution_y=900; scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.view_settings.view_transform="Standard"
    scene.display.shading.light="STUDIO"

def main():
    args=args_after_dashes()
    blend_dir=os.path.abspath("output/vehicles-v1")
    os.makedirs(blend_dir,exist_ok=True)
    setup_scene(blend_dir,args.quality)
    specs=[
      {"name":"sedan","paint":"paint_silver","length":4.2,"width":1.82,"height":1.18},
      {"name":"sports_coupe","paint":"paint_red","length":4.25,"width":1.88,"height":1.10},
      {"name":"taxi","paint":"paint_yellow","length":4.35,"width":1.84,"height":1.24,"roof_sign":"lamp"},
      {"name":"police_cruiser","paint":"paint_black","length":4.55,"width":1.90,"height":1.24,"roof_sign":"white","stripe":"white"},
      {"name":"suv","paint":"paint_green","length":4.45,"width":1.95,"height":1.55,"type":"suv"},
    ]
    manifest=[]
    for i,s in enumerate(specs):
        root=make_car(s,blend_dir)
        root.location=(i*5.2,0,0)
        # Select this model (plus children) and export GLB.
        bpy.ops.object.select_all(action="DESELECT")
        for ob in bpy.context.scene.objects:
            if ob==root or ob.parent==root:
                ob.select_set(True)
        bpy.context.view_layer.objects.active=root
        name=s["name"]
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(blend_dir,name+".blend"))
        bpy.ops.export_scene.gltf(filepath=os.path.join(blend_dir,name+".glb"),
                                  export_format="GLB",use_selection=True)
        manifest.append({"name":name,"dimensions_m":[s["width"],s["length"],s["height"]],
                         "forward_axis":"-Y","origin":"ground_center","format":["blend","glb"],
                         "collision":name+"_COL"})
    # Full pack preview
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.scene.render.filepath=os.path.join(blend_dir,"vehicles_contact_sheet.png")
    bpy.ops.render.render(write_still=True)
    with open(os.path.join(blend_dir,"manifest.json"),"w") as f: json.dump(manifest,f,indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(blend_dir,"vehicles_v1_master.blend"))

if __name__=="__main__": main()
