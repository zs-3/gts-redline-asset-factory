"""GTS: REDLINE vehicle generator v2: shaped low-poly meshes, proper side-facing wheels and detailed vehicle trims."""
import bpy, math, os, sys, json, argparse, bmesh
from mathutils import Vector

def args_cli():
    a=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    p=argparse.ArgumentParser()
    p.add_argument("--quality",choices=("preview","final"),default="preview")
    return p.parse_args(a)

def mat(name,c,rough=.74,metal=0):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color=(*c,1); m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*c,1)
    bs.inputs["Roughness"].default_value=rough
    bs.inputs["Metallic"].default_value=metal
    return m

COL={
"black":(.025,.028,.038),"rubber":(.012,.014,.019),"glass":(.025,.105,.155),
"chrome":(.52,.57,.58),"alloy":(.34,.39,.43),"lamp":(.96,.72,.30),"tail":(.62,.055,.045),
"white":(.82,.79,.68),"cream":(.76,.70,.55),"red":(.62,.055,.065),"blue":(.055,.20,.49),
"navy":(.035,.075,.17),"yellow":(.94,.59,.055),"green":(.19,.48,.11),"orange":(.91,.30,.035),
"teal":(.055,.48,.48),"dark":(.07,.075,.085),"interior":(.10,.12,.15)
}
M={k:mat("GTS_"+k,v,metal=.45 if k in ("chrome","alloy") else 0) for k,v in COL.items()}

def parent(obj,root):
    world=obj.matrix_world.copy()
    obj.parent=root
    obj.matrix_world=world
    return obj

def finish_bevel(o,w=.03,segments=1):
    if w:
        b=o.modifiers.new("crafted_edge_bevel","BEVEL");b.width=w;b.segments=segments
        o.modifiers.new("weighted_corner_normals","WEIGHTED_NORMAL")
    return o

def box(name,loc,dims,material,root,edge=.025,rot=None):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object;o.name=name;o.dimensions=dims
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if rot:o.rotation_euler=rot
    if material:o.data.materials.append(material)
    finish_bevel(o,edge)
    return parent(o,root)

def mesh(name,verts,faces,material,root,edge=0):
    me=bpy.data.meshes.new(name+"_mesh");me.from_pydata(verts,[],faces);me.materials.append(material);me.update()
    bm=bmesh.new();bm.from_mesh(me)
    if bm.faces:bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(me);bm.free();me.update()
    o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o)
    for p in me.polygons:p.use_smooth=False
    finish_bevel(o,edge)
    return parent(o,root)

def panel(name,verts,material,root):
    return mesh(name,verts,[tuple(range(len(verts)))],material,root)

def line(name,points,radius,material,root):
    cu=bpy.data.curves.new(name+"_curve","CURVE");cu.dimensions="3D";cu.resolution_u=1
    cu.bevel_depth=radius;cu.bevel_resolution=1
    sp=cu.splines.new("POLY");sp.points.add(len(points)-1)
    for p,v in zip(sp.points,points):p.co=(*v,1)
    o=bpy.data.objects.new(name,cu);bpy.context.collection.objects.link(o);cu.materials.append(material)
    return parent(o,root)

def body_shell(name,L,W,material,root,spec):
    # Separate class profiles create recognisably different silhouettes, not recolours.
    style=spec.get("style","sedan")
    profiles={
      "sedan":[(-.50,.72,.78),(-.46,.90,.98),(-.36,1.00,1.12),(-.20,1.00,1.15),(.22,1.00,1.13),(.38,.96,1.08),(.48,.84,.94),(.50,.74,.82)],
      "suv":[(-.50,.78,.90),(-.44,.94,1.18),(-.30,1.00,1.32),(.25,1.00,1.32),(.42,.96,1.25),(.50,.84,1.05)],
      "pickup":[(-.50,.78,.92),(-.43,.94,1.15),(-.25,1.00,1.20),(.20,1.00,1.20),(.43,.96,1.20),(.50,.86,1.08)],
      "van":[(-.50,.80,1.05),(-.44,.96,1.40),(-.28,1.00,1.48),(.35,1.00,1.48),(.47,.94,1.40),(.50,.82,1.20)],
      "supercar":[(-.50,.70,.70),(-.43,.92,.88),(-.28,1.00,.98),(.24,.98,.94),(.42,.84,.82),(.50,.72,.72)],
      "muscle":[(-.50,.76,.86),(-.44,.96,1.12),(-.30,1.00,1.20),(.25,1.00,1.15),(.43,.90,.98),(.50,.78,.86)]
    }
    rings=[]
    for yf,wf,zt in profiles.get(style,profiles["sedan"]):
        y=yf*L;w=wf*W*.5;shoulder=zt-.18
        rings.append([(-w*.82,y,.46),(w*.82,y,.46),(w,y,.58),(w,y,shoulder),
                      (w*.82,y,zt),(-w*.82,y,zt),(-w,y,shoulder),(-w,y,.58)])
    verts=[v for r in rings for v in r];faces=[];n=8
    for k in range(len(rings)-1):
        for i in range(n):
            a=k*n+i;b=k*n+(i+1)%n;faces.append((a,b,b+n,a+n))
    faces.extend([tuple(range(n-1,-1,-1)),tuple((len(rings)-1)*n+i for i in range(n))])
    return mesh(name+"_formed_shell",verts,faces,material,root,0)

def cabin(name,spec,root,bodymat):
    yf=spec.get("cab_front",-.92);yr=spec.get("cab_rear",.92)
    rf=spec.get("roof_front",-.57);rr=spec.get("roof_rear",.62)
    zb=spec.get("body_top",1.18);zt=spec.get("roof_z",1.92)
    wb=spec.get("cab_width",.80);wt=spec.get("roof_width",.66)
    verts=[(-wb,yf,zb),(wb,yf,zb),(wb,yr,zb),(-wb,yr,zb),
           (-wt,rf,zt),(wt,rf,zt),(wt,rr,zt),(-wt,rr,zt)]
    mesh(name+"_tapered_cabin",verts,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)],bodymat,root,.035)
    panel(name+"_front_windshield",[(-wb*.84,yf-.025,zb+.035),(wb*.84,yf-.025,zb+.035),
        (wt*.88,rf-.018,zt-.045),(-wt*.88,rf-.018,zt-.045)],M["glass"],root)
    panel(name+"_rear_glass",[(-wb*.80,yr+.02,zb+.035),(wb*.80,yr+.02,zb+.035),
        (wt*.86,rr+.02,zt-.045),(-wt*.86,rr+.02,zt-.045)],M["glass"],root)
    for side in (-1,1):
        xlow=side*(wb+.012);xhigh=side*(wt+.012)
        y0=yf+.10;y1=rf+.09;y2=rr-.08;y3=yr-.10
        low=zb+.10;high=zt-.12;split=(y1+y2)*.51
        panel(name+"_front_side_window",[(xlow,y0,low),(xlow,split-.035,low),(xhigh,split-.075,high),(xhigh,y1,high)],M["glass"],root)
        panel(name+"_rear_side_window",[(xlow,split+.045,low),(xlow,y3,low),(xhigh,y2,high),(xhigh,split+.075,high)],M["glass"],root)
        for yy in (y0,split,y3):
            line(name+"_window_pillar",[(xlow,yy,low-.025),(xhigh,yy,high+.025)],.035,M["dark"],root)
        line(name+"_belt_trim",[(xlow,y0,low-.035),(xlow,y3,low-.035)],.022,M["chrome"],root)
    box(name+"_roof",(0,(rf+rr)*.5,zt+.005),(wt*2.02,rr-rf,.045),bodymat,root,.04)
    for side in (-1,1):
        line(name+"_roof_gutter",[(side*wt*.94,rf+.02,zt+.035),(side*wt*.94,rr-.02,zt+.035)],.016,M["chrome"],root)

def wheel(name,x,y,z,r,root):
    # The cylinder axis is X: the visible rim is on the OUTSIDE of the car.
    bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=.30,location=(x,y,z),rotation=(0,math.pi/2,0))
    tire=bpy.context.object;tire.name=name+"_rubber_tire";tire.data.materials.append(M["rubber"]);finish_bevel(tire,.045,2);parent(tire,root)
    out=x+(0.17 if x>0 else -.17)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r*.68,depth=.05,location=(out,y,z),rotation=(0,math.pi/2,0))
    rim=bpy.context.object;rim.name=name+"_alloy_face";rim.data.materials.append(M["alloy"]);finish_bevel(rim,.012);parent(rim,root)
    bpy.ops.mesh.primitive_torus_add(major_radius=r*.61,minor_radius=.033,major_segments=16,minor_segments=6,
        location=(out+(0.03 if x>0 else -.03),y,z),rotation=(0,math.pi/2,0))
    tor=bpy.context.object;tor.name=name+"_rim_lip";tor.data.materials.append(M["chrome"]);parent(tor,root)
    fx=out+(0.04 if x>0 else -.04)
    for i in range(5):
        a=2*math.pi*i/5;yy=y+math.sin(a)*r*.29;zz=z+math.cos(a)*r*.29
        box(name+"_spoke",(fx,yy,zz),(.045,.22,.052),M["chrome"],root,.01,rot=(a,0,0))
    bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=r*.15,depth=.06,
        location=(fx+(0.025 if x>0 else -.025),y,z),rotation=(0,math.pi/2,0))
    hub=bpy.context.object;hub.name=name+"_hub";hub.data.materials.append(M["chrome"]);finish_bevel(hub,.01);parent(hub,root)

def arch(name,side,cy,cz,r,root,material):
    pts=[(side*1.0,cy+math.cos(math.pi*i/16)*r,cz+math.sin(math.pi*i/16)*r) for i in range(17)]
    line(name+"_fender_lip",pts,.04,material,root)

def make_car(spec):
    n=spec["name"];L=spec.get("length",4.45);W=spec.get("width",1.88);paint=M[spec.get("paint","blue")]
    root=bpy.data.objects.new(n,None);bpy.context.collection.objects.link(root)
    body_shell(n,L,W,paint,root,spec)
    # separate, shaped deck panels add readable hood/trunk separation without box-like body stacking
    box(n+"_hood_top",(0,-L*.34,1.115),(W*.86,L*.25,.035),M[spec.get("hood",spec.get("paint","blue"))],root,.05)
    box(n+"_boot_top",(0,L*.39,1.055),(W*.81,L*.15,.035),M[spec.get("trunk",spec.get("paint","blue"))],root,.035)
    cabin(n,spec,root,paint)
    # Door panel accents, rocker, handles and mirrors.
    for side in (-1,1):
        x=side*W*.505
        box(n+"_rocker",(x,0,.61),(.055,L*.47,.13),M["dark"],root,.018)
        for yy in (-.42,.53):
            line(n+"_door_gap",[(x,yy,.66),(x,yy,1.10)],.012,M["dark"],root)
        box(n+"_door_handle",(side*W*.515,.08,.99),(.035,.15,.04),M["chrome"],root,.012)
        box(n+"_mirror",(side*W*.55,-.88,1.29),(.15,.18,.13),paint,root,.035)
        box(n+"_mirror_glass",(side*W*.60,-.88,1.29),(.025,.11,.07),M["glass"],root,.01)
        for cy in (spec.get("wheel_rear",-.31)*L,spec.get("wheel_front",.31)*L):arch(n,side,cy,.53,spec.get("wheel_radius",.39)+.10,root,paint)
    for side in (-1,1):
        for cy in (-L*.305,L*.305):
            wheel(n+"_wheel",side*W*.515,cy,.53,.43 if spec.get("kind")=="suv" else .39,root)
    # Front fascia: recessed grille, slats, amber lamps, turn signals and metal bumper.
    front=-L*.505
    box(n+"_front_bumper",(0,front-.045,.66),(W*.91,.17,.19),M["chrome"],root,.035)
    box(n+"_front_valance",(0,front+.025,.80),(W*.90,.07,.12),M["dark"],root,.018)
    box(n+"_grille",(0,front-.018,.91),(W*.34,.045,.18),M["black"],root,.018)
    for i in range(5):box(n+"_grille_bar",(0,front-.045,.85+i*.025),(W*.29,.018,.012),M["chrome"],root,.003)
    for side in (-1,1):
        box(n+"_headlamp",(side*W*.36,front-.04,.94),(.30,.07,.15),M["lamp"],root,.025)
        box(n+"_front_indicator",(side*W*.44,front-.045,.82),(.12,.06,.055),M["tail"],root,.01)
    rear=L*.505
    box(n+"_rear_bumper",(0,rear+.04,.65),(W*.91,.16,.17),M["chrome"],root,.03)
    for side in (-1,1):
        box(n+"_tail_lamp",(side*W*.37,rear+.018,.91),(.22,.055,.24),M["tail"],root,.02)
        box(n+"_reverse_lamp",(side*W*.37,rear+.051,.88),(.09,.018,.07),M["white"],root,.008)
    box(n+"_number_plate",(0,rear+.052,.78),(.43,.025,.12),M["white"],root,.01)
    for side in (-1,1):
        box(n+"_wiper",(side*.22,-L*.205,1.20),(.34,.035,.025),M["dark"],root,.006,rot=(0,0,side*.10))
        box(n+"_exhaust",(side*.30,rear+.12,.52),(.12,.16,.08),M["chrome"],root,.02)
    kind=spec.get("kind","sedan")
    if kind=="police":
        for side in (-1,1):
            panel(n+"_white_patrol_door",[(side*(W*.512),-.38,.72),(side*(W*.512),.55,.72),
                (side*(W*.512),.55,1.08),(side*(W*.512),-.38,1.08)],M["white"],root)
            box(n+"_door_badge",(side*(W*.535),.08,.91),(.035,.20,.20),M["chrome"],root,.012)
            box(n+"_white_side_stripe",(side*(W*.518),0,.73),(.035,L*.48,.065),M["white"],root,.008)
            bpy.ops.object.text_add(location=(side*(W*.535),.08,.91),rotation=(math.pi/2,0,side*math.pi/2))
            lettering=bpy.context.object
            lettering.name=n+"_POLICE_lettering"
            lettering.data.body="POLICE"
            lettering.data.size=.145
            lettering.data.align_x="CENTER"
            lettering.data.extrude=.001
            lettering.data.materials.append(M["dark"])
            bpy.ops.object.convert(target="MESH")
            lettering=bpy.context.object
            lettering.name=n+"_POLICE_lettering_mesh"
            parent(lettering,root)
        # unmistakable roof lightbar: black base, red/blue domes, antenna
        box(n+"_lightbar_base",(0,-.02,2.02),(.94,.25,.10),M["black"],root,.025)
        box(n+"_red_beacon",(-.28,-.02,2.105),(.35,.22,.13),M["red"],root,.035)
        box(n+"_blue_beacon",(.28,-.02,2.105),(.35,.22,.13),M["blue"],root,.035)
        box(n+"_radio_antenna",(0,.62,2.06),(.025,.025,.25),M["black"],root,.006)
        box(n+"_push_bar",(0,front-.15,.83),(W*.70,.08,.23),M["dark"],root,.025)
    elif kind=="taxi":
        box(n+"_taxi_sign_base",(0,-.02,2.02),(.74,.34,.10),M["black"],root,.02)
        box(n+"_taxi_sign",(0,-.02,2.10),(.68,.30,.12),M["yellow"],root,.025)
        for side in (-1,1):
            for k in range(4):box(n+"_checker",(side*(W*.522),-.30+k*.19,.84),(.025,.12,.09),M["black"],root,.005)
    elif kind=="racer":
        box(n+"_front_spliter",(0,front-.15,.53),(W*1.02,.28,.07),M["black"],root,.012)
        box(n+"_rear_spoiler",(0,L*.47,1.40),(W*1.04,.15,.075),M["black"],root,.018)
        for side in (-1,1):
            box(n+"_spoiler_stay",(side*.55,L*.43,1.29),(.06,.09,.23),M["black"],root,.01)
            box(n+"_stripe",(side*.25,-.18,1.15),(.09,1.35,.025),M["white"],root,.006)
    elif kind=="pickup":
        # An actual open pickup bed with separate inner floor, raised rails and tailgate.
        for side in (-1,1):
            box(n+"_bed_side_rail",(side*W*.43,L*.365,1.27),(W*.12,L*.25,.30),paint,root,.025)
            box(n+"_bed_inner",(side*W*.43,L*.365,1.115),(W*.09,L*.21,.025),M["dark"],root,.01)
        box(n+"_bed_front_wall",(0,L*.235,1.27),(W*.88,.10,.30),paint,root,.02)
        box(n+"_tailgate",(0,L*.485,1.21),(W*.86,.09,.27),paint,root,.02)
        box(n+"_bed_floor",(0,L*.36,1.10),(W*.75,L*.23,.035),M["dark"],root,.01)
        box(n+"_front_bullbar",(0,front-.14,.80),(W*.84,.10,.18),M["dark"],root,.02)
    elif kind=="van":
        # Distinct high-roof cargo van, with broad uninterrupted cargo panels.
        box(n+"_cargo_roof",(0,.32,2.23),(W*.84,L*.34,.055),paint,root,.02)
        for side in (-1,1):
            box(n+"_cargo_side_panel",(side*W*.505,.34,1.19),(.035,L*.31,.54),paint,root,.015)
            line(n+"_sliding_door",[(side*W*.525,.02,.68),(side*W*.525,.02,1.65)],.012,M["dark"],root)
    elif kind=="suv":
        box(n+"_roof_rail",(0,0,2.11),(W*.70,L*.40,.055),M["dark"],root,.018)
        for side in (-1,1):box(n+"_roof_rail_side",(side*.58,0,2.14),(.055,L*.40,.06),M["chrome"],root,.012)
    elif kind=="luxury":
        box(n+"_hood_spine",(0,-L*.35,1.14),(.035,L*.23,.025),M["chrome"],root,.006)
    col=box(n+"_COL",(0,0,.87),(W*.88,L*.88,.95),None,root,0)
    col.display_type="WIRE";col.hide_render=True
    root.location=(0,0,0)
    return root

def setup(quality,center_x):
    bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
    floor=mat("studio_floor",(.24,.23,.25),.88)
    bpy.ops.mesh.primitive_plane_add(size=120,location=(center_x,0,.17))
    pl=bpy.context.object;pl.name="preview_floor";pl.data.materials.append(floor)
    # Three broad area lights prevent the far end of an asset lineup from going black.
    light_specs=[
      ("Key_Light",(center_x-7,-7,12),5200,13),
      ("Fill_Light",(center_x+8,-3,9),3600,11),
      ("Rim_Light",(center_x+1,8,11),4200,12)
    ]
    for name,loc,energy,size in light_specs:
        bpy.ops.object.light_add(type="AREA",location=loc)
        o=bpy.context.object;o.name=name;o.data.energy=energy;o.data.shape="DISK";o.data.size=size
        o.rotation_euler=(Vector((center_x,0,1))-o.location).to_track_quat("-Z","Y").to_euler()
    sc=bpy.context.scene
    if sc.world is None:sc.world=bpy.data.worlds.new("GTS_Studio_World")
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value=(.32,.31,.34,1)
    bg.inputs["Strength"].default_value=.55
    bpy.ops.object.camera_add(location=(8,-12,8))
    cam=bpy.context.object;target=Vector((center_x,0,1.0))
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="ORTHO";cam.data.ortho_scale=7.2;sc.camera=cam
    # Workbench gives flat graphic shading; render small, then nearest-neighbour upscale.
    sc.render.engine="BLENDER_WORKBENCH"
    sc.display.shading.light="STUDIO"
    sc.display.shading.studio_light="paint.sl"
    sc.display.shading.color_type="MATERIAL"
    sc.display.shading.show_shadows=True
    sc.display.shading.show_cavity=True
    sc.display.shading.cavity_type="BOTH"
    sc.display.shading.curvature_ridge_factor=1.8
    sc.display.shading.curvature_valley_factor=1.4
    sc.display.shading.show_object_outline=True
    sc.display.shading.object_outline_color=(.012,.010,.022)
    sc.display.shading.background_type="WORLD"
    sc.display.shading.show_specular_highlight=False
    sc.render.resolution_x=480;sc.render.resolution_y=320;sc.render.resolution_percentage=100
    sc.render.image_settings.file_format="PNG"
    sc.render.image_settings.color_mode="RGBA"
    sc.render.film_transparent=True
    return cam

def save_blend_asset(path,root):
    bpy.data.libraries.write(path,set([root]+list(root.children_recursive)),fake_user=True,compress=True)

def smart_uv(root):
    # Each mesh gets a real UV map; this keeps later pixel texture atlases possible.
    for ob in [root]+list(root.children_recursive):
        if ob.type!="MESH" or not ob.data.polygons or len(ob.data.uv_layers)>0:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True);bpy.context.view_layer.objects.active=ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(island_margin=.025,area_weight=0.0,correct_aspect=True,scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")

def export_asset(root,spec,out):
    smart_uv(root)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [root]+list(root.children_recursive):o.select_set(True)
    bpy.context.view_layer.objects.active=root
    bpy.ops.export_scene.gltf(filepath=os.path.join(out,spec["name"]+".glb"),export_format="GLB",
        use_selection=True,export_draco_mesh_compression_enable=False,export_apply=True)
    save_blend_asset(os.path.join(out,spec["name"]+".blend"),root)

def main():
    args=args_cli();out=os.path.abspath("output/vehicles-v4");os.makedirs(out,exist_ok=True)
    specs=[
      {"name":"old_sedan","paint":"cream","style":"sedan","length":4.40,"width":1.84,"roof_z":1.83,"cab_front":-.88,"cab_rear":.88,"roof_front":-.54,"roof_rear":.54,"wheel_rear":-.32,"wheel_front":.32,"wheel_radius":.37},
      {"name":"modern_sedan","paint":"blue","style":"sedan","length":4.55,"width":1.90,"roof_z":1.91,"cab_front":-.94,"cab_rear":.90,"roof_front":-.59,"roof_rear":.60,"wheel_rear":-.33,"wheel_front":.33,"wheel_radius":.39},
      {"name":"muscle_car","paint":"orange","style":"muscle","kind":"racer","length":4.75,"width":1.96,"roof_z":1.84,"cab_front":-.55,"cab_rear":.94,"roof_front":-.25,"roof_rear":.57,"cab_width":.80,"roof_width":.68,"wheel_rear":-.34,"wheel_front":.34,"wheel_radius":.41},
      {"name":"supercar","paint":"green","style":"supercar","kind":"racer","length":4.55,"width":2.00,"roof_z":1.55,"cab_front":-.82,"cab_rear":.66,"roof_front":-.49,"roof_rear":.39,"cab_width":.78,"roof_width":.62,"wheel_rear":-.34,"wheel_front":.34,"wheel_radius":.40},
      {"name":"suv","paint":"red","style":"suv","kind":"suv","length":4.65,"width":2.02,"roof_z":2.12,"cab_front":-.96,"cab_rear":1.04,"roof_front":-.68,"roof_rear":.83,"cab_width":.88,"roof_width":.78,"wheel_rear":-.34,"wheel_front":.34,"wheel_radius":.44},
      {"name":"taxi","paint":"yellow","style":"sedan","kind":"taxi","length":4.40,"width":1.86,"roof_z":1.86,"cab_front":-.91,"cab_rear":.89,"roof_front":-.56,"roof_rear":.57,"wheel_rear":-.32,"wheel_front":.32,"wheel_radius":.38},
      {"name":"police_cruiser","paint":"black","style":"sedan","kind":"police","length":4.72,"width":1.94,"roof_z":1.90,"cab_front":-.91,"cab_rear":.92,"roof_front":-.57,"roof_rear":.60,"wheel_rear":-.34,"wheel_front":.34,"wheel_radius":.40},
      {"name":"work_truck","paint":"red","style":"pickup","kind":"pickup","length":4.95,"width":2.02,"roof_z":1.92,"cab_front":-.98,"cab_rear":.12,"roof_front":-.68,"roof_rear":-.05,"cab_width":.88,"roof_width":.76,"wheel_rear":-.34,"wheel_front":.34,"wheel_radius":.43},
      {"name":"delivery_van","paint":"white","style":"van","kind":"van","length":5.10,"width":2.05,"roof_z":2.22,"cab_front":-1.00,"cab_rear":.98,"roof_front":-.73,"roof_rear":.80,"cab_width":.90,"roof_width":.82,"wheel_rear":-.35,"wheel_front":.35,"wheel_radius":.43}
    ]
    cam=setup(args.quality,0)
    roots=[]
    for i,spec in enumerate(specs):
        root=make_car(spec)
        export_asset(root,spec,out)  # each GLB and BLEND is exported at ground-centred origin
        roots.append(root)

    # Render each asset separately at a useful scale for visual review.
    scene=bpy.context.scene
    all_members={r:[r]+list(r.children_recursive) for r in roots}
    for i,root in enumerate(roots):
        saved_locations={r:r.location.copy() for r in roots}
        saved_hidden={o:o.hide_render for group in all_members.values() for o in group}
        for r in roots:
            for ob in all_members[r]:
                ob.hide_render=(r is not root)
        root.location=(0,0,0)
        cam.location=(7.6,-11.5,8.2)
        cam.rotation_euler=(Vector((0,0,1.0))-cam.location).to_track_quat("-Z","Y").to_euler()
        cam.data.ortho_scale=6.9
        scene.render.resolution_x=480;scene.render.resolution_y=320
        for obj in scene.objects:
            if obj.name=="Key_Light":obj.location=(5,-5,9);obj.data.energy=2600;obj.data.size=8
            elif obj.name=="Fill_Light":obj.location=(-5,-2,7);obj.data.energy=1900;obj.data.size=7
            elif obj.name=="Rim_Light":obj.location=(0,6,8);obj.data.energy=2200;obj.data.size=8
        scene.render.filepath=os.path.join(out,"preview_"+specs[i]["name"]+".png")
        bpy.ops.render.render(write_still=True)
        for r,loc in saved_locations.items():r.location=loc
        for ob,hidden in saved_hidden.items():ob.hide_render=hidden

    # Two-row asset overview: every vehicle remains large enough to recognise.
    for i,root in enumerate(roots):
        root.location=((i%4-1.5)*5.7,(i//4)*7.0,0)
    center_y=3.5
    cam.location=(8,-18+center_y,14+center_y*.15)
    target=Vector((0,center_y,1.0))
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale=26
    scene.render.resolution_x=640;scene.render.resolution_y=440
    for obj in scene.objects:
        if obj.name=="Key_Light":obj.location=(-5,-5,17);obj.data.energy=9000;obj.data.size=20
        elif obj.name=="Fill_Light":obj.location=(10,1,14);obj.data.energy=7500;obj.data.size=18
        elif obj.name=="Rim_Light":obj.location=(0,12,16);obj.data.energy=8500;obj.data.size=18
    scene.render.filepath=os.path.join(out,"vehicles_contact_sheet.png")
    bpy.ops.render.render(write_still=True)
    manifest=[]
    for s in specs:
        manifest.append({"name":s["name"],"style":s.get("style"),"forward_axis":"-Y","units":"meters","origin":"ground_center",
            "files":[s["name"]+".blend",s["name"]+".glb"],"collision_object":s["name"]+"_COL","kind":s.get("kind","sedan")})
    with open(os.path.join(out,"manifest.json"),"w",encoding="utf-8") as f:json.dump(manifest,f,indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out,"vehicles_v4_master.blend"))

if __name__=="__main__":main()
