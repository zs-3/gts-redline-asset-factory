"""Realistic GTS: REDLINE vehicle pack builder.

10 distinct road vehicles. The 30,000 triangle limit is a hard ceiling, never a low-poly target.
Run: blender --background --python-exit-code 1 --python scripts/build_realistic_vehicles.py -- --quality preview
"""
import bpy, math, os, sys, json, argparse
from mathutils import Vector

MAX_TRIANGLES = 30000
OUT_DIR = os.path.abspath("output/realistic-vehicles-v1")

def cli_args():
    argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--quality", choices=("preview", "final"), default="preview")
    p.add_argument("--output", default=OUT_DIR)
    return p.parse_args(argv)

def principled(name, color, metallic=0.0, roughness=0.45, coat=0.0, coat_rough=0.2):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1.0)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1.0)
    bs.inputs["Metallic"].default_value = metallic
    bs.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = coat
        bs.inputs["Coat Roughness"].default_value = coat_rough
    elif "Clearcoat" in bs.inputs:
        bs.inputs["Clearcoat"].default_value = coat
        bs.inputs["Clearcoat Roughness"].default_value = coat_rough
    return m

def make_materials():
    global MAT
    MAT = {
      "rubber": principled("Rubber | satin tyre compound",(.018,.021,.024),0,.82),
      "rubber_side": principled("Rubber | sidewall",(.028,.031,.035),0,.72),
      "glass": principled("Automotive glass | smoked blue",(.025,.075,.105),.36,.16,.35,.08),
      "glass_lens": principled("Lamp lens | clear glass",(.63,.70,.72),.05,.13,.18,.08),
      "chrome": principled("Polished chrome",(.72,.76,.79),.88,.19),
      "brushed": principled("Brushed aluminium",(.42,.46,.49),.78,.30),
      "black_trim": principled("Exterior trim | textured black",(.025,.029,.033),.05,.58),
      "dark_plastic": principled("Interior plastic | charcoal",(.055,.062,.067),.02,.60),
      "interior": principled("Interior vinyl",(.105,.082,.065),0,.66),
      "leather": principled("Seat leather",(.20,.105,.062),0,.48),
      "fabric": principled("Seat fabric",(.11,.12,.13),0,.82),
      "carpet": principled("Cabin carpet",(.035,.038,.040),0,.95),
      "headlamp": principled("Headlamp reflector",(.77,.79,.76),.72,.18),
      "amber": principled("Amber indicator lens",(.95,.39,.055),.05,.25),
      "red_lens": principled("Red tail lamp lens",(.62,.025,.018),.08,.22),
      "blue_lens": principled("Blue emergency lens",(.015,.10,.78),.15,.17),
      "red_emergency": principled("Red emergency lens",(.85,.012,.018),.12,.16),
      "white": principled("Warm white paint",(.82,.82,.77),.32,.25,.65,.14),
      "black": principled("Black paint",(.018,.022,.029),.42,.23,.82,.12),
      "underbody": principled("Underbody coating",(.045,.052,.057),.02,.82),
      "brake": principled("Brake rotor steel",(.27,.29,.30),.78,.39),
      "seatbelt": principled("Seat belt webbing",(.035,.04,.045),0,.84),
    }

def paint(name, color):
    return principled(name, color, metallic=.48, roughness=.25, coat=.82, coat_rough=.12)

def link_parent(obj, root):
    mw = obj.matrix_world.copy()
    obj.parent = root
    obj.matrix_world = mw
    return obj

def bevel(obj, width=.025, segments=2, angle=None):
    # Tiny trims need a single clean chamfer; broad visible edges get at most two bevel bands.
    segments = max(1, min(int(segments), 2))
    if width > 0:
        mod = obj.modifiers.new("Edge radii | manufactured finish", "BEVEL")
        mod.width = width
        mod.segments = segments
        if angle is not None:
            mod.limit_method = "ANGLE"
            mod.angle_limit = angle
        mod.harden_normals = True
        wn = obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
    return obj

def box(name, loc, dims, material, root, edge=.02, segments=1, rotation=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if rotation is not None:
        o.rotation_euler = rotation
    if material:
        o.data.materials.append(material)
    bevel(o, edge, segments)
    return link_parent(o, root)

def mesh_object(name, verts, faces, material, root, smooth=False):
    me = bpy.data.meshes.new(name + "_Mesh")
    me.from_pydata(verts, [], faces)
    me.materials.append(material)
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    for poly in me.polygons:
        poly.use_smooth = smooth
    return link_parent(obj, root)

def curve_object(name, points, radius, material, root, cyclic=False):
    data = bpy.data.curves.new(name+"_Curve", "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 8
    data.bevel_depth = radius
    data.bevel_resolution = 2
    spl = data.splines.new("POLY")
    spl.points.add(len(points)-1)
    for p, v in zip(spl.points, points):
        p.co = (v[0],v[1],v[2],1)
    spl.use_cyclic_u = cyclic
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    data.materials.append(material)
    return link_parent(obj, root)

def smooth_profile(keys, t, column):
    # Catmull-Rom interpolation through measured-style body profile stations.
    q = max(0.0, min(0.999999, t)) * (len(keys)-1)
    i = int(q)
    u = q-i
    p0 = keys[max(0,i-1)][column]
    p1 = keys[i][column]
    p2 = keys[min(len(keys)-1,i+1)][column]
    p3 = keys[min(len(keys)-1,i+2)][column]
    return .5*((2*p1)+(-p0+p2)*u+(2*p0-5*p1+4*p2-p3)*u*u+(-p0+3*p1-3*p2+p3)*u*u*u)

def body_profile(style):
    profiles = {
      "sedan":[(-.50,.70,.93,.78),(-.46,.86,1.04,.88),(-.34,.96,1.12,.98),(-.18,1.0,1.13,1.01),(.18,1.0,1.12,1.00),(.37,.95,1.08,.94),(.47,.83,.99,.84),(.50,.70,.88,.72)],
      "luxury":[(-.50,.72,.96,.81),(-.46,.87,1.07,.91),(-.33,.98,1.16,1.01),(-.15,1,1.18,1.04),(.20,1,1.17,1.03),(.39,.96,1.12,.98),(.48,.82,1.02,.87),(.50,.70,.91,.75)],
      "muscle":[(-.50,.72,.89,.74),(-.45,.88,1.04,.86),(-.28,.99,1.20,1.02),(.08,1,1.19,1.04),(.34,.96,1.14,.97),(.47,.83,1.00,.83),(.50,.72,.91,.74)],
      "sports":[(-.50,.70,.78,.65),(-.45,.88,.94,.79),(-.28,1,.99,.85),(.12,1,.98,.84),(.36,.92,.93,.79),(.48,.78,.84,.70),(.50,.66,.77,.63)],
      "suv":[(-.50,.74,1.05,.86),(-.44,.90,1.22,1.00),(-.30,.98,1.40,1.22),(.22,1,1.43,1.24),(.40,.96,1.38,1.18),(.49,.82,1.20,1.00),(.50,.72,1.08,.88)],
      "pickup":[(-.50,.72,.96,.81),(-.45,.88,1.14,.94),(-.25,.99,1.22,1.04),(.18,1,1.22,1.04),(.42,.97,1.21,1.02),(.50,.82,1.09,.90)],
      "van":[(-.50,.78,1.22,1.02),(-.45,.92,1.48,1.23),(-.30,.99,1.72,1.44),(.32,1,1.76,1.47),(.46,.94,1.67,1.38),(.50,.80,1.48,1.21)]
    }
    return profiles.get(style, profiles["sedan"])

def make_body_shell(name, spec, root, bodymat):
    L = spec["length"]; W = spec["width"]
    keys = body_profile(spec.get("profile","sedan"))
    rings = []
    stations = 56
    cross = [
      (0.0,.37),(.66,.37),(.88,.405),(.975,.53),(1.0,.72),
      (.995,.91),(.96,.0),(.82,.0),(.54,.0),(0,.0),
      (-.54,.0),(-.82,.0),(-.96,.0),(-.995,.91),(-1.0,.72),(-.975,.53),(-.88,.405),(-.66,.37)
    ]
    for i in range(stations):
        t=i/(stations-1)
        y_ratio=-.5+t
        width_factor=smooth_profile(keys,t,1)
        deck=smooth_profile(keys,t,2)
        shoulder=smooth_profile(keys,t,3)
        w=W*.5*width_factor
        ring=[]
        for xfac,zfac in cross:
            x=xfac*w
            if zfac==0:
                # Upper side transitions into the broad bonnet/trunk deck.
                if abs(xfac)<=.55:
                    z=deck + (.015 if abs(xfac)<.1 else 0)
                elif abs(xfac)<=.82:
                    z=deck-.025
                elif abs(xfac)<=.96:
                    z=shoulder
                else:
                    z=shoulder-.16
            else:
                z=zfac
            ring.append((x,y_ratio*L,z))
        rings.append(ring)
    verts=[v for r in rings for v in r]
    faces=[]
    n=len(cross)
    for k in range(stations-1):
        for j in range(n):
            a=k*n+j; b=k*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
    faces.append(tuple(range(n-1,-1,-1)))
    faces.append(tuple((stations-1)*n+j for j in range(n)))
    body=mesh_object(name+"_Body_Shell",verts,faces,bodymat,root,True)
    # Cut real wheel wells through both flanks so the tyres sit inside body arches.
    wheel_radius=spec.get("wheel_radius",.43)
    radius=wheel_radius+.105
    wheel_center_z=wheel_radius+.015
    wheel_y=spec["wheelbase"]*.5
    for y in (-wheel_y,wheel_y):
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=W*2.4,
            location=(0,y,wheel_center_z), rotation=(0,math.pi/2,0))
        cutter=bpy.context.object
        cutter.name="TEMP_WheelWell_Cutter"
        mod=body.modifiers.new("Wheel well cutout","BOOLEAN")
        mod.operation="DIFFERENCE"
        mod.object=cutter
        mod.solver="EXACT"
        bpy.context.view_layer.objects.active=body
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter,do_unlink=True)
    bevel(body,.012,2,angle=.55)
    return body

def make_cabin(name,spec,root,bodymat):
    L=spec["length"]; W=spec["width"]
    zb=spec.get("cabin_base",1.10)
    zt=spec.get("roof_z",1.92)
    wb=spec.get("cabin_width",W*.40)
    wt=spec.get("roof_width",W*.34)
    yf=spec.get("cabin_front",L*.205)
    yr=spec.get("cabin_rear",-L*.205)
    rf=spec.get("roof_front",L*.125)
    rr=spec.get("roof_rear",-L*.135)
    # 8-corner greenhouse with sloping front/rear screens.
    verts=[(-wb,yf,zb),(wb,yf,zb),(wb,yr,zb),(-wb,yr,zb),
           (-wt,rf,zt),(wt,rf,zt),(wt,rr,zt),(-wt,rr,zt)]
    faces=[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)]
    shell=mesh_object(name+"_Greenhouse",verts,faces,bodymat,root,True)
    bevel(shell,.018,3,angle=.6)
    glass=MAT["glass"]
    # Front windscreen is a single swept trapezoid set slightly proud of the shell.
    mesh_object(name+"_Windscreen",[
       (-wb*.88,yf+.012,zb+.04),(wb*.88,yf+.012,zb+.04),
       (wt*.90,rf+.010,zt-.045),(-wt*.90,rf+.010,zt-.045)],
       [(0,1,2,3)],glass,root,False)
    mesh_object(name+"_Rear_Glass",[
       (-wb*.86,yr-.012,zb+.04),(wb*.86,yr-.012,zb+.04),
       (wt*.88,rr-.010,zt-.045),(-wt*.88,rr-.010,zt-.045)],
       [(0,1,2,3)],glass,root,False)
    for side in (-1,1):
        xb=side*(wb+.014); xt=side*(wt+.014)
        low=zb+.10; high=zt-.12
        split=(yf+yr)*.5
        # Front and rear side glazing separated by a B-pillar.
        mesh_object(name+"_Front_Side_Glass",[
          (xb,yf-.10,low),(xb,split+.035,low),(xt,split-.04,high),(xt,rf-.08,high)],
          [(0,1,2,3)],glass,root,False)
        mesh_object(name+"_Rear_Side_Glass",[
          (xb,split-.035,low),(xb,yr+.10,low),(xt,rr+.08,high),(xt,split+.04,high)],
          [(0,1,2,3)],glass,root,False)
        # Window surrounds and pillars are separate rubber / painted trim pieces.
        curve_object(name+"_Front_Window_Seal",[
          (xb,yf-.10,low),(xb,split+.035,low),(xt,split-.04,high),(xt,rf-.08,high)],.018,MAT["black_trim"],root)
        curve_object(name+"_Rear_Window_Seal",[
          (xb,split-.035,low),(xb,yr+.10,low),(xt,rr+.08,high),(xt,split+.04,high)],.018,MAT["black_trim"],root)
        curve_object(name+"_Belt_Molding",[(xb,yf-.12,low-.05),(xb,yr+.12,low-.05)],.016,MAT["chrome"],root)
        # A/B/C pillars.
        for y0,y1 in ((yf-.10,rf-.08),(split,split),(yr+.10,rr+.08)):
            curve_object(name+"_Window_Pillar",[(xb,y0,low-.035),(xt,y1,high+.035)],.045,bodymat,root)
    # Roof skin as a gently crowned mesh surface.
    roof_verts=[]
    for j in range(9):
        u=j/8
        y=rf*(1-u)+rr*u
        half=wt*(1-.02*math.sin(math.pi*u))
        for k in range(9):
            v=-1+2*k/8
            z=zt+.035*(1-v*v)
            roof_verts.append((half*v,y,z))
    roof_faces=[]
    for j in range(8):
        for k in range(8):
            a=j*9+k
            roof_faces.append((a,a+1,a+10,a+9))
    mesh_object(name+"_Roof_Skin",roof_verts,roof_faces,bodymat,root,True)

def make_tire(name,x,y,z,r,root):
    # Tyre carcass with rounded shoulders, sidewall, tread blocks and a separate multi-spoke rim.
    bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=r,depth=.30,location=(x,y,z),rotation=(0,math.pi/2,0))
    tire=bpy.context.object;tire.name=name+"_Tyre";tire.data.materials.append(MAT["rubber"])
    for p in tire.data.polygons:p.use_smooth=True
    bevel(tire,.065,4)
    link_parent(tire,root)
    # Raised sidewall beads.
    for sign in (-1,1):
        xx=x+sign*.151
        bpy.ops.mesh.primitive_torus_add(major_radius=r*.78,minor_radius=.035,major_segments=20,minor_segments=6,
             location=(xx,y,z),rotation=(0,math.pi/2,0))
        bead=bpy.context.object;bead.name=name+"_Sidewall_Bead";bead.data.materials.append(MAT["rubber_side"])
        for p in bead.data.polygons:p.use_smooth=True
        link_parent(bead,root)
    # Circumferential tread blocks; the sidewall retains a separate material.
    for i in range(16):
        a=2*math.pi*i/16
        yy=y+math.sin(a)*(r*.94)
        zz=z+math.cos(a)*(r*.94)
        box(name+"_Tread_Block",(x,yy,zz),(.19,.075,.035),MAT["rubber_side"],root,.009,2,rotation=(a,0,0))
    # Brake disc sits behind the alloy wheel face.
    for sign in (-1,1):
        face_x=x+sign*.163
        bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=r*.70,depth=.035,
             location=(face_x,y,z),rotation=(0,math.pi/2,0))
        disc=bpy.context.object;disc.name=name+"_Brake_Disc";disc.data.materials.append(MAT["brake"]);link_parent(disc,root)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=r*.60,depth=.055,
             location=(face_x+sign*.025,y,z),rotation=(0,math.pi/2,0))
        rim=bpy.context.object;rim.name=name+"_Alloy_Rim";rim.data.materials.append(MAT["brushed"])
        bevel(rim,.015,2);link_parent(rim,root)
        # Deep rim barrel ring and machined outer lip.
        bpy.ops.mesh.primitive_torus_add(major_radius=r*.55,minor_radius=.026,major_segments=20,minor_segments=5,
             location=(face_x+sign*.06,y,z),rotation=(0,math.pi/2,0))
        lip=bpy.context.object;lip.name=name+"_Machined_Rim_Lip";lip.data.materials.append(MAT["chrome"]);link_parent(lip,root)
        # Ten machined spokes plus lug nuts.
        for j in range(6):
            a=2*math.pi*j/6
            yy=y+math.sin(a)*r*.34
            zz=z+math.cos(a)*r*.34
            box(name+"_Spoke",(face_x+sign*.075,yy,zz),(.045,.20,.065),MAT["chrome"],root,.012,1,rotation=(a,0,0))
        bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r*.17,depth=.09,
             location=(face_x+sign*.085,y,z),rotation=(0,math.pi/2,0))
        hub=bpy.context.object;hub.name=name+"_Centre_Cap";hub.data.materials.append(MAT["chrome"]);bevel(hub,.012,2);link_parent(hub,root)
        for j in range(5):
            a=2*math.pi*j/5
            yy=y+math.sin(a)*r*.105;zz=z+math.cos(a)*r*.105
            if sign>0:
                bpy.ops.mesh.primitive_uv_sphere_add(segments=8,ring_count=6,radius=.022,location=(face_x+sign*.14,yy,zz))
                lug=bpy.context.object;lug.name=name+"_Wheel_Lug";lug.data.materials.append(MAT["brushed"]);link_parent(lug,root)

def make_fender_lips(name,spec,root,bodymat):
    W=spec["width"]; wb=W*.5+.014; r=spec.get("wheel_radius",.43)+.10
    wheel_z=spec.get("wheel_radius",.43)+.015
    for side in (-1,1):
        for cy in (-spec["wheelbase"]*.5,spec["wheelbase"]*.5):
            points=[]
            for i in range(17):
                a=math.pi*i/16
                points.append((side*wb,cy+math.cos(a)*r,wheel_z+math.sin(a)*r))
            curve_object(name+"_Fender_Lip",points,.025,bodymat,root)

def make_front_rear_details(name,spec,root,bodymat):
    L=spec["length"];W=spec["width"]
    # Front fascia (+Y): grille recess, slats, projector lamps, bumper skin and lower intake.
    yf=L*.505
    box(name+"_Front_Bumper_Beam",(0,yf+.02,.66),(W*.91,.19,.23),MAT["black_trim"],root,.065,4)
    box(name+"_Front_Bumper_Skin",(0,yf+.10,.69),(W*.92,.12,.18),MAT["chrome"],root,.05,4)
    box(name+"_Lower_Intake",(0,yf+.112,.79),(W*.54,.025,.12),MAT["underbody"],root,.018,2)
    box(name+"_Grille_Recess",(0,yf+.118,.99),(W*.36,.035,.25),MAT["black_trim"],root,.025,3)
    for i in range(9):
        x=(i-4)*W*.038
        box(name+"_Grille_Vertical_Slat",(x,yf+.145,.99),(.018,.025,.19),MAT["chrome"],root,.008,2)
    for side in (-1,1):
        x=side*W*.355
        box(name+"_Headlamp_Housing",(x,yf+.10,1.00),(.38,.12,.21),MAT["black_trim"],root,.065,5)
        box(name+"_Headlamp_Reflector",(x,yf+.168,1.01),(.29,.018,.145),MAT["headlamp"],root,.045,4)
        box(name+"_Headlamp_Lens",(x,yf+.181,1.01),(.30,.015,.15),MAT["glass_lens"],root,.045,4)
        box(name+"_Turn_Signal",(side*W*.455,yf+.10,.86),(.13,.10,.075),MAT["amber"],root,.024,3)
        box(name+"_Fog_Lamp",(side*W*.34,yf+.17,.57),(.13,.035,.075),MAT["glass_lens"],root,.03,4)
    # Rear fascia with inset tail lights and bumper step.
    yr=-L*.505
    box(name+"_Rear_Bumper_Beam",(0,yr-.02,.64),(W*.90,.17,.22),MAT["black_trim"],root,.05,4)
    box(name+"_Rear_Bumper_Skin",(0,yr-.09,.68),(W*.90,.10,.15),MAT["chrome"],root,.04,4)
    box(name+"_Rear_Valance",(0,yr-.095,.53),(W*.77,.06,.07),MAT["underbody"],root,.02,2)
    for side in (-1,1):
        x=side*W*.37
        box(name+"_Tail_Lamp_Housing",(x,yr-.02,1.00),(.22,.075,.28),MAT["black_trim"],root,.035,3)
        box(name+"_Tail_Lamp_Red",(x,yr-.067,1.04),(.18,.025,.18),MAT["red_lens"],root,.026,3)
        box(name+"_Reverse_Lamp",(x,yr-.07,.91),(.10,.025,.055),MAT["glass_lens"],root,.014,2)
    box(name+"_Rear_Registration_Plate",(0,yr-.066,.78),(.42,.022,.11),MAT["white"],root,.012,2)

def make_interior(name,spec,root):
    # Visible, furnished cockpit and seating beneath the glazing.
    L=spec["length"];W=spec["width"]
    dash_y=L*.16
    box(name+"_Cabin_Floor",(0,-.05,.72),(W*.72,L*.34,.07),MAT["carpet"],root,.035,3)
    box(name+"_Dashboard_Core",(0,dash_y,1.22),(W*.84,.30,.22),MAT["dark_plastic"],root,.07,5)
    box(name+"_Dashboard_Fascia",(0,dash_y+.155,1.22),(W*.78,.025,.11),MAT["interior"],root,.012,2)
    box(name+"_Instrument_Cluster",(-W*.25,dash_y+.18,1.27),(.27,.026,.13),MAT["black_trim"],root,.018,3)
    box(name+"_Centre_Console",(0,.20,.91),(.25,.74,.16),MAT["interior"],root,.045,4)
    box(name+"_Centre_Console_Display",(0,.36,1.01),(.16,.04,.07),MAT["black_trim"],root,.012,2)
    # Front driver / passenger seat cushions with backs, bolsters and headrests.
    seatmat=MAT["leather"] if spec.get("interior","leather")=="leather" else MAT["fabric"]
    for side in (-1,1):
        x=side*W*.235
        y=.05
        box(name+"_Front_Seat_Base",(x,y,.91),(.62,.65,.16),seatmat,root,.095,6)
        box(name+"_Front_Seat_Back",(x,y-.255,1.30),(.62,.18,.72),seatmat,root,.095,6,rotation=(math.radians(-7),0,0))
        box(name+"_Headrest",(x,y-.34,1.75),(.36,.17,.25),seatmat,root,.09,6)
        for dx in (-.30,.30):
            box(name+"_Seat_Bolster",(x+dx,y-.24,1.30),(.07,.18,.58),seatmat,root,.03,3)
        # Rear-view door cards and arm rests.
        box(name+"_Door_Card",(side*W*.405,-.30,.99),(.045,.95,.38),MAT["interior"],root,.035,3)
        box(name+"_Door_Armrest",(side*W*.40,-.22,1.08),(.07,.38,.07),MAT["leather"],root,.025,3)
    box(name+"_Rear_Bench_Base",(0,-.77,.91),(W*.69,.55,.15),seatmat,root,.09,5)
    box(name+"_Rear_Bench_Back",(0,-.99,1.20),(W*.69,.17,.48),seatmat,root,.08,5)
    # Steering wheel, spokes and column, driver side.
    bpy.ops.mesh.primitive_torus_add(major_radius=.19,minor_radius=.025,major_segments=32,minor_segments=10,
         location=(-W*.245,dash_y-.03,1.39),rotation=(math.pi/2,0,0))
    steering=bpy.context.object;steering.name=name+"_Steering_Wheel";steering.data.materials.append(MAT["black_trim"]);link_parent(steering,root)
    for i in range(3):
        a=2*math.pi*i/3
        box(name+"_Steering_Spoke",(-W*.245+math.sin(a)*.095,dash_y-.03,1.39+math.cos(a)*.095),(.035,.025,.20),MAT["chrome"],root,.012,2,rotation=(a,0,0))
    box(name+"_Steering_Column",(-W*.245,dash_y-.01,1.28),(.07,.36,.07),MAT["dark_plastic"],root,.025,3)
    box(name+"_Rear_View_Mirror",(0,L*.16,1.72),(.26,.055,.055),MAT["black_trim"],root,.02,3)
    box(name+"_Sun_Visor_Left",(-.28,L*.115,1.77),(.28,.16,.035),MAT["interior"],root,.015,2)
    box(name+"_Sun_Visor_Right",(.28,L*.115,1.77),(.28,.16,.035),MAT["interior"],root,.015,2)

def make_door_and_exterior_details(name,spec,root,bodymat):
    W=spec["width"];L=spec["length"]
    side_x=W*.502
    # Door panel seams, handles, side mouldings, mirror housings and fuel cap.
    for side in (-1,1):
        x=side*side_x
        for y in (-L*.13,L*.12):
            curve_object(name+"_Door_Gap",[(x,y,.65),(x,y,1.08)],.009,MAT["black_trim"],root)
        for y in (-L*.02,L*.22):
            box(name+"_Door_Handle",(side*(side_x+.018),y,1.02),(.035,.16,.045),MAT["chrome"],root,.018,3)
        curve_object(name+"_Lower_Side_Moulding",[(x,-L*.34,.72),(x,L*.34,.72)],.025,MAT["black_trim"],root)
        box(name+"_Side_Mirror_Base",(side*(W*.50),L*.14,1.30),(.14,.12,.10),MAT["black_trim"],root,.04,4)
        box(name+"_Side_Mirror_Housing",(side*(W*.56),L*.14,1.36),(.18,.24,.15),bodymat,root,.06,5)
        box(name+"_Side_Mirror_Glass",(side*(W*.62),L*.14,1.36),(.018,.17,.09),MAT["glass"],root,.018,3)
        box(name+"_Fuel_Filler_Door",(side*(side_x+.012),-L*.32,.96),(.02,.16,.18),bodymat,root,.014,3)
        curve_object(name+"_Window_Belt_Molding",[(side*(side_x+.02),L*.20,1.16),(side*(side_x+.02),-L*.20,1.16)],.018,MAT["black_trim"],root)
    # Front/rear wipers and exhaust outlets.
    for side in (-1,1):
        curve_object(name+"_Wiper_Blade",[(side*.10,L*.205,1.20),(side*.39,L*.20,1.18)],.012,MAT["black_trim"],root)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.055,depth=.18,
             location=(side*W*.30,-L*.51,.49),rotation=(math.pi/2,0,0))
        exhaust=bpy.context.object;exhaust.name=name+"_Exhaust_Tip";exhaust.data.materials.append(MAT["chrome"]);bevel(exhaust,.01,2);link_parent(exhaust,root)

def add_class_equipment(name,spec,root,bodymat):
    kind=spec.get("kind","sedan");L=spec["length"];W=spec["width"]
    if kind=="taxi":
        box(name+"_Taxi_Sign_Base",(0,.02,spec.get("roof_z",1.92)+.10),(.82,.32,.10),MAT["black_trim"],root,.035,4)
        box(name+"_Taxi_Roof_Sign",(0,.02,spec.get("roof_z",1.92)+.19),(.76,.28,.12),paint("Taxi sign | ivory",(.95,.87,.64)),root,.035,4)
        bpy.ops.object.text_add(location=(0,-.125,spec.get("roof_z",1.92)+.252),rotation=(math.radians(90),0,0))
        txt=bpy.context.object;txt.name=name+"_TAXI_Text";txt.data.body="TAXI";txt.data.size=.16;txt.data.align_x="CENTER";txt.data.extrude=.001
        txt.data.materials.append(MAT["black_trim"]);bpy.ops.object.convert(target="MESH");link_parent(bpy.context.object,root)
        for side in (-1,1):
            for i in range(6):
                box(name+"_Taxi_Checker",(side*(W*.515),-.23+i*.085,.83),(.018,.06,.075),MAT["black_trim"],root,.003,1)
    elif kind=="police":
        # White door shells, door badge, readable police lettering, roof lightbar and push bumper.
        for side in (-1,1):
            box(name+"_White_Patrol_Door",(side*(W*.505),-.02,.92),(.035,.86,.42),MAT["white"],root,.045,4)
            box(name+"_Police_Door_Badge",(side*(W*.53),-.02,1.00),(.025,.20,.20),MAT["chrome"],root,.018,3)
            bpy.ops.object.text_add(location=(side*(W*.54),-.02,1.03),rotation=(math.radians(90),0,side*math.radians(90)))
            txt=bpy.context.object;txt.name=name+"_POLICE_Text";txt.data.body="POLICE";txt.data.size=.115;txt.data.align_x="CENTER"
            txt.data.extrude=.001;txt.data.materials.append(MAT["black_trim"])
            bpy.ops.object.convert(target="MESH");link_parent(bpy.context.object,root)
        z=spec.get("roof_z",1.92)
        box(name+"_Lightbar_Housing",(0,0,z+.14),(.98,.28,.10),MAT["black_trim"],root,.035,4)
        for side,material in ((-1,MAT["red_emergency"]),(1,MAT["blue_lens"])):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=1,location=(side*.28,0,z+.22))
            dome=bpy.context.object;dome.name=name+"_Emergency_Dome";dome.scale=(.19,.13,.09);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
            dome.data.materials.append(material)
            for p in dome.data.polygons:p.use_smooth=True
            link_parent(dome,root)
        box(name+"_Push_Bar",(0,L*.515,.76),(W*.73,.10,.35),MAT["black_trim"],root,.035,4)
        box(name+"_Push_Bar_Chrome",(0,L*.54,.79),(W*.60,.035,.055),MAT["chrome"],root,.018,3)
        box(name+"_Radio_Antenna",(W*.25,-.48,z+.22),(.025,.025,.50),MAT["black_trim"],root,.008,2)
    elif kind=="pickup":
        # Functional open bed: ribbed floor, inner wheel tubs, raised side walls and tailgate.
        bed_y=-L*.27;bed_len=L*.38
        box(name+"_Pickup_Bed_Floor",(0,bed_y,.99),(W*.79,bed_len,.055),MAT["underbody"],root,.025,3)
        for side in (-1,1):
            box(name+"_Pickup_Bed_Rail",(side*W*.43,bed_y,1.25),(W*.12,bed_len,.47),bodymat,root,.035,4)
            box(name+"_Pickup_Bed_Inner_Liner",(side*W*.365,bed_y,1.02),(.018,bed_len*.88,.018),MAT["black_trim"],root,.008,2)
            box(name+"_Pickup_Wheel_Tub",(side*W*.22,bed_y,.98),(.22,.56,.22),MAT["black_trim"],root,.07,5)
        for i in range(8):
            box(name+"_Bed_Floor_Rib",(0,bed_y-bed_len*.42+i*bed_len*.12,1.025),(W*.75,.018,.018),MAT["brushed"],root,.006,1)
        box(name+"_Pickup_Tailgate",(0,-L*.49,1.19),(W*.82,.10,.40),bodymat,root,.035,4)
        box(name+"_Pickup_Rear_Bumper",(0,-L*.53,.68),(W*.88,.13,.17),MAT["chrome"],root,.035,4)
    elif kind=="van":
        # Cargo body rear quarter is solid, with sliding door seam and handle.
        for side in (-1,1):
            curve_object(name+"_Van_Sliding_Door_Seam",[(side*W*.506,-.45,.58),(side*W*.506,-.45,1.72),(side*W*.506,.04,1.72),(side*W*.506,.04,.58)],.012,MAT["black_trim"],root)
            box(name+"_Van_Sliding_Door_Handle",(side*W*.515,-.34,1.20),(.03,.18,.05),MAT["chrome"],root,.015,3)
            box(name+"_Van_Cargo_Window",(side*W*.50,-L*.31,1.42),(.025,.58,.40),MAT["glass"],root,.04,4)
    elif kind=="suv":
        z=spec.get("roof_z",2.22)
        for side in (-1,1):
            box(name+"_Roof_Rail",(side*W*.29,-.02,z+.08),(.055,L*.42,.055),MAT["brushed"],root,.018,3)
        box(name+"_Rear_Spare_Wheel_Cover",(0,-L*.53,1.03),(.60,.12,.66),MAT["black_trim"],root,.09,6)

def add_collision(root,spec):
    collision_height=spec.get("roof_z",spec.get("height",2.0))+.20
    bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,collision_height*.50))
    o=bpy.context.object;o.name=root.name+"_COLLISION";o.dimensions=(spec["width"]*.90,spec["length"]*.92,collision_height)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.display_type="WIRE";o.hide_render=True;o.hide_viewport=True
    o["asset_role"]="collision"
    link_parent(o,root)

def build_vehicle(spec):
    name=spec["name"]
    root=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(root)
    root["asset_category"]="vehicle";root["vehicle_class"]=spec.get("kind","car")
    bodymat=paint(spec["paint_name"],spec["paint_color"])
    make_body_shell(name,spec,root,bodymat)
    make_cabin(name,spec,root,bodymat)
    make_front_rear_details(name,spec,root,bodymat)
    make_door_and_exterior_details(name,spec,root,bodymat)
    make_fender_lips(name,spec,root,bodymat)
    make_interior(name,spec,root)
    for side in (-1,1):
        for y in (-spec["wheelbase"]*.5,spec["wheelbase"]*.5):
            x=side*(spec["width"]*.5+.13)
            make_tire(name+"_Wheel",x,y,spec.get("wheel_radius",.43)+.015,spec.get("wheel_radius",.43),root)
    add_class_equipment(name,spec,root,bodymat)
    add_collision(root,spec)
    root.location=(0,0,0)
    return root

def convert_curves_and_text(root):
    for obj in list([root]+list(root.children_recursive)):
        if obj.type in {"CURVE","FONT"}:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True);bpy.context.view_layer.objects.active=obj
            bpy.ops.object.convert(target="MESH")
            converted=bpy.context.object
            if converted!=obj and converted.parent is None:
                link_parent(converted,root)

def unwrap_asset(root):
    # True UV coordinates for every exportable mesh, including small hard-surface parts.
    convert_curves_and_text(root)
    for obj in [root]+list(root.children_recursive):
        if obj.type!="MESH" or obj.get("asset_role")=="collision":
            continue
        if len(obj.data.uv_layers)==0 and len(obj.data.polygons)>0:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True);bpy.context.view_layer.objects.active=obj
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(island_margin=.012,area_weight=0.0,correct_aspect=True,scale_to_bounds=False)
            bpy.ops.object.mode_set(mode="OBJECT")

def evaluated_triangles(root):
    depsgraph=bpy.context.evaluated_depsgraph_get()
    total=0;per_object={};uv_missing=[]
    for obj in [root]+list(root.children_recursive):
        if obj.type!="MESH":continue
        evaluated=obj.evaluated_get(depsgraph)
        mesh=evaluated.to_mesh()
        if mesh is None:continue
        mesh.calc_loop_triangles()
        count=len(mesh.loop_triangles)
        if obj.get("asset_role")!="collision" and len(obj.data.polygons)>0 and len(obj.data.uv_layers)==0:
            uv_missing.append(obj.name)
        evaluated.to_mesh_clear()
        per_object[obj.name]=count
        total+=count
    return total,per_object,uv_missing

def save_blend(path,root):
    objects=[root]+list(root.children_recursive)
    bpy.data.libraries.write(path,set(objects),fake_user=True,compress=True)

def export_glb(path,root):
    bpy.ops.object.select_all(action="DESELECT")
    selected=[]
    for obj in [root]+list(root.children_recursive):
        if obj.get("asset_role")=="collision":continue
        obj.select_set(True);selected.append(obj)
    bpy.context.view_layer.objects.active=root
    bpy.ops.export_scene.gltf(filepath=path,export_format="GLB",use_selection=True,
        export_apply=True,export_draco_mesh_compression_enable=False)

def make_studio():
    floor_mat=principled("Studio floor | neutral graphite",(.115,.125,.14),.05,.78)
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,.0))
    floor=bpy.context.object;floor.name="Studio_Floor";floor.data.materials.append(floor_mat)
    world=bpy.data.worlds.new("GTS Neutral Studio") if bpy.context.scene.world is None else bpy.context.scene.world
    bpy.context.scene.world=world;world.use_nodes=True
    world.node_tree.nodes["Background"].inputs["Color"].default_value=(.24,.27,.31,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value=.32
    lights=[
      ("Key",(-6,7,10),1800,7.0),
      ("Fill",(7,4,6),1050,6.0),
      ("Rim",(1,-7,8),1500,5.0),
      ("Front_Softbox",(0,10,4),650,4.0)
    ]
    for name,loc,power,size in lights:
        bpy.ops.object.light_add(type="AREA",location=loc)
        light=bpy.context.object;light.name="Studio_"+name
        light.data.energy=power;light.data.shape="DISK";light.data.size=size
        light.rotation_euler=(Vector((0,0,1.0))-light.location).to_track_quat("-Z","Y").to_euler()
    bpy.ops.object.camera_add(location=(7.2,9.0,5.9))
    cam=bpy.context.object;cam.name="Presentation_Camera"
    cam.rotation_euler=(Vector((0,0,1.0))-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="PERSP";cam.data.lens=55
    scene=bpy.context.scene;scene.camera=cam
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.max_bounces=5
    scene.cycles.diffuse_bounces=2
    scene.cycles.glossy_bounces=3
    scene.cycles.transmission_bounces=3
    scene.render.resolution_x=1200;scene.render.resolution_y=850;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG";scene.render.image_settings.color_mode="RGBA"
    scene.render.film_transparent=False
    scene.render.image_settings.color_depth="8"
    scene.view_settings.view_transform="AgX" if "AgX" in [x.name for x in bpy.context.scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Standard"
    scene.render.image_settings.compression=18
    scene.render.use_file_extension=True
    return cam

def preview_vehicle(root,all_roots,out_path,quality,lights):
    scene=bpy.context.scene
    # Only the selected vehicle is visible for this close-up.
    old_states={}
    for r in all_roots:
        for o in [r]+list(r.children_recursive):
            old_states[o]=o.hide_render
            o.hide_render=(r is not root)
    # Point the product camera at the vehicle front and driver-side quarter.
    cam=scene.camera
    cam.location=(7.2,9.0,5.9)
    cam.rotation_euler=(Vector((0,0,1.0))-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.lens=55
    scene.render.resolution_x=1100 if quality=="preview" else 1600
    scene.render.resolution_y=780 if quality=="preview" else 1100
    scene.cycles.samples=24 if quality=="preview" else 72
    scene.cycles.use_denoising=True
    scene.render.filepath=out_path
    bpy.ops.render.render(write_still=True)
    for obj,state in old_states.items():
        obj.hide_render=state

def specs():
    return [
      {"name":"classic_sedan","kind":"car","profile":"sedan","length":4.55,"width":1.82,"height":1.48,"wheelbase":2.68,"wheel_radius":.40,"paint_name":"Classic metallic maroon","paint_color":(.30,.055,.045),"roof_z":1.90,"cabin_base":1.13,"cabin_width":.75,"roof_width":.66,"cabin_front":.93,"cabin_rear":-.91,"roof_front":.52,"roof_rear":-.61},
      {"name":"modern_sedan","kind":"car","profile":"sedan","length":4.72,"width":1.88,"height":1.46,"wheelbase":2.78,"wheel_radius":.41,"paint_name":"Deep metallic blue","paint_color":(.025,.09,.24),"roof_z":1.94,"cabin_base":1.14,"cabin_width":.77,"roof_width":.67,"cabin_front":.99,"cabin_rear":-.92,"roof_front":.57,"roof_rear":-.64},
      {"name":"luxury_sedan","kind":"car","profile":"luxury","length":5.02,"width":1.94,"height":1.49,"wheelbase":2.94,"wheel_radius":.42,"paint_name":"Graphite luxury paint","paint_color":(.075,.085,.10),"roof_z":1.98,"cabin_base":1.18,"cabin_width":.80,"roof_width":.69,"cabin_front":1.03,"cabin_rear":-1.00,"roof_front":.59,"roof_rear":-.67,"interior":"leather"},
      {"name":"muscle_coupe","kind":"car","profile":"muscle","length":4.83,"width":1.96,"height":1.40,"wheelbase":2.76,"wheel_radius":.43,"paint_name":"Burnt orange metallic","paint_color":(.52,.105,.025),"roof_z":1.82,"cabin_base":1.20,"cabin_width":.79,"roof_width":.68,"cabin_front":.87,"cabin_rear":-.80,"roof_front":.48,"roof_rear":-.55},
      {"name":"sports_coupe","kind":"car","profile":"sports","length":4.48,"width":1.98,"height":1.28,"wheelbase":2.62,"wheel_radius":.42,"paint_name":"British racing green","paint_color":(.018,.16,.085),"roof_z":1.66,"cabin_base":1.02,"cabin_width":.80,"roof_width":.65,"cabin_front":.86,"cabin_rear":-.78,"roof_front":.46,"roof_rear":-.54,"spoiler":True},
      {"name":"suv","kind":"suv","profile":"suv","length":4.78,"width":2.02,"height":1.95,"wheelbase":2.84,"wheel_radius":.46,"paint_name":"Dark forest green","paint_color":(.035,.12,.075),"roof_z":2.38,"cabin_base":1.43,"cabin_width":.86,"roof_width":.79,"cabin_front":1.00,"cabin_rear":-1.05,"roof_front":.66,"roof_rear":-.80,"interior":"fabric"},
      {"name":"taxi","kind":"taxi","profile":"sedan","length":4.58,"width":1.85,"height":1.48,"wheelbase":2.70,"wheel_radius":.40,"paint_name":"Taxi yellow enamel","paint_color":(.85,.46,.025),"roof_z":1.90,"cabin_base":1.14,"cabin_width":.76,"roof_width":.67,"cabin_front":.94,"cabin_rear":-.91,"roof_front":.53,"roof_rear":-.63},
      {"name":"police_cruiser","kind":"police","profile":"sedan","length":4.82,"width":1.92,"height":1.51,"wheelbase":2.86,"wheel_radius":.42,"paint_name":"Patrol gloss black","paint_color":(.018,.022,.029),"roof_z":1.97,"cabin_base":1.17,"cabin_width":.79,"roof_width":.68,"cabin_front":1.00,"cabin_rear":-.95,"roof_front":.58,"roof_rear":-.65},
      {"name":"pickup","kind":"pickup","profile":"pickup","length":5.18,"width":2.00,"height":1.78,"wheelbase":3.10,"wheel_radius":.46,"paint_name":"Work truck silver","paint_color":(.35,.39,.42),"roof_z":1.94,"cabin_base":1.17,"cabin_width":.79,"roof_width":.68,"cabin_front":1.02,"cabin_rear":.05,"roof_front":.62,"roof_rear":-.12},
      {"name":"cargo_van","kind":"van","profile":"van","length":5.34,"width":2.04,"height":2.45,"wheelbase":3.25,"wheel_radius":.45,"paint_name":"Commercial white","paint_color":(.78,.80,.78),"roof_z":2.37,"cabin_base":1.48,"cabin_width":.84,"roof_width":.81,"cabin_front":1.05,"cabin_rear":-.95,"roof_front":.79,"roof_rear":-.74,"interior":"fabric"}
    ]

def main():
    args=cli_args()
    global OUT_DIR
    OUT_DIR=os.path.abspath(args.output)
    os.makedirs(OUT_DIR,exist_ok=True)
    make_materials()
    cam=make_studio()
    all_roots=[]; manifest=[]
    for spec in specs():
        root=build_vehicle(spec)
        unwrap_asset(root)
        triangles,per_object,uv_missing=evaluated_triangles(root)
        if triangles>MAX_TRIANGLES:
            print("TRIANGLE DIAGNOSTICS for",spec["name"])
            for object_name,count in sorted(per_object.items(),key=lambda item:item[1],reverse=True)[:35]:
                print("  %8d  %s"%(count,object_name))
            print("UVs missing:",uv_missing[:30])
            raise RuntimeError("%s exceeds hard triangle budget: %d > %d"%(spec["name"],triangles,MAX_TRIANGLES))
        glb=os.path.join(OUT_DIR,spec["name"]+".glb")
        blend=os.path.join(OUT_DIR,spec["name"]+".blend")
        export_glb(glb,root)
        save_blend(blend,root)
        item={
          "name":spec["name"],"category":"vehicle","vehicle_class":spec["kind"],
          "dimensions_m":[spec["width"],spec["length"],spec["height"]],
          "forward_axis":"+Y","origin":"ground_center",
          "triangle_count":triangles,"triangle_limit":MAX_TRIANGLES,
          "files":[spec["name"]+".blend",spec["name"]+".glb","preview_"+spec["name"]+".png"],
          "collision_object":root.name+"_COLLISION",
          "mesh_triangle_counts":per_object,"uv_missing_objects":uv_missing
        }
        all_roots.append(root);manifest.append(item)
    # Render every vehicle separately so geometry can be judged at useful size.
    for root,item in zip(all_roots,manifest):
        preview=os.path.join(OUT_DIR,"preview_"+item["name"]+".png")
        preview_vehicle(root,all_roots,preview,args.quality,None)
        print("Rendered",item["name"],"triangles:",item["triangle_count"])
    with open(os.path.join(OUT_DIR,"manifest.json"),"w",encoding="utf-8") as f:
        json.dump(manifest,f,indent=2)
    # Master source file retains all models arranged in a neat inspection grid.
    for i,root in enumerate(all_roots):
        root.location=((i%5-2)*6.5,(i//5)*7.0,0)
    cam.location=(12,16,23)
    cam.rotation_euler=(Vector((0,3.5,1.0))-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.lens=42
    bpy.context.scene.render.filepath=os.path.join(OUT_DIR,"master_scene_preview.png")
    bpy.context.scene.render.resolution_x=1600;bpy.context.scene.render.resolution_y=1000
    bpy.context.scene.cycles.samples=24
    bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_DIR,"realistic_vehicles_master.blend"))
    print("REALISTIC VEHICLE PACK COMPLETE:",len(manifest),"assets")

if __name__=="__main__":
    main()
