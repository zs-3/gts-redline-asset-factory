import bpy, math, os, sys, json, argparse
from mathutils import Vector

def args():
    raw=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    p=argparse.ArgumentParser(); p.add_argument("--output",default="output/vehicles-v1")
    return p.parse_args(raw)

OUT=os.path.abspath(args().output); os.makedirs(OUT,exist_ok=True)
MAT={}
def mat(name, color, metallic=0.0, rough=.72):
    if name in MAT: return MAT[name]
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF"); bs.inputs["Base Color"].default_value=(*color,1)
    bs.inputs["Metallic"].default_value=metallic; bs.inputs["Roughness"].default_value=rough
    MAT[name]=m; return m

PAINT={
 "red":(.55,.075,.055),"blue":(.055,.19,.38),"navy":(.025,.055,.12),"cream":(.72,.68,.55),
 "white":(.78,.77,.69),"black":(.035,.04,.05),"yellow":(.82,.52,.035),"orange":(.75,.22,.045),
 "green":(.10,.27,.14),"teal":(.035,.30,.32),"silver":(.40,.43,.45),"brown":(.26,.12,.065),
 "purple":(.25,.10,.30),"grey":(.22,.24,.26),"glass":(.035,.105,.14),"rubber":(.018,.02,.025),
 "chrome":(.48,.52,.54),"light":(.95,.75,.32),"tail":(.48,.025,.018),"blue_light":(.025,.15,.75),
 "red_light":(.75,.025,.02),"gold":(.58,.39,.08),"interior":(.09,.075,.065),"wood":(.30,.16,.07)
}
def M(k): return mat(k,PAINT[k],.35 if k in ("chrome","silver") else 0,.35 if k in ("glass","chrome") else .78)
def assign(obj, material):
    obj.data.materials.append(material); return obj
def bevel(obj, amount=.04, segments=1):
    mod=obj.modifiers.new("small era-appropriate edge chamfers","BEVEL"); mod.width=amount; mod.segments=segments
    mod.profile=.5
    obj.modifiers.new("weighted corner normals","WEIGHTED_NORMAL")
    return obj
def cube(name, loc, scale, material, bevel_amt=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o=bpy.context.object; o.name=name; o.dimensions=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); assign(o,material)
    if bevel_amt: bevel(o,bevel_amt)
    return o
def uv_sphere(name,loc,scale,material,seg=12,rings=8):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=rings,radius=1,location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    assign(o,material); return o
def cyl(name,loc,radius,depth,material,axis="Z",verts=12):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc)
    o=bpy.context.object; o.name=name
    if axis=="X": o.rotation_euler[1]=math.pi/2
    elif axis=="Y": o.rotation_euler[0]=math.pi/2
    assign(o,material); bevel(o,.012,1); return o
def mesh_obj(name, verts, faces, material):
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.materials.append(material); me.update()
    o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o); return o
def bar(name,a,b,r,material,verts=8):
    a,b=Vector(a),Vector(b); d=b-a
    o=cyl(name,(a+b)/2,r,d.length,material,"Z",verts); o.rotation_mode="QUATERNION"; o.rotation_quaternion=d.to_track_quat("Z","Y"); return o
def wheel(name,x,y,z,r=.36,width=.22,hub="chrome"):
    # Wheel cylinder axis X; black tyre, stepped hub and small central cap.
    cyl(name,(x,y,z),r,width,M("rubber"),"X",16)
    side=1 if x>0 else -1
    cyl(name+" sidewall",(x+side*(width*.51),y,z),r*.78,.025,M("grey"),"X",12)
    cyl(name+" alloy rim",(x+side*(width*.60),y,z),r*.53,.028,M(hub),"X",12)
    cyl(name+" hub",(x+side*(width*.69),y,z),r*.17,.03,M("chrome"),"X",10)
def window_quad(name, pts, material):
    return mesh_obj(name,pts,[(0,1,2,3)],material)
def reset_scene():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes,bpy.data.curves,bpy.data.cameras,bpy.data.lights):
        for d in list(datablocks):
            if d.users==0: datablocks.remove(d)
def side_label(name, text, side, x, y, z, size, material):
    bpy.ops.object.text_add(location=(side*x,y,z))
    o=bpy.context.object; o.name=name; o.data.body=text; o.data.size=size
    o.data.align_x="CENTER"; o.data.align_y="CENTER"; o.data.extrude=.002
    o.rotation_euler=(math.pi/2,0,math.pi/2 if side>0 else -math.pi/2)
    assign(o,material)
    bpy.ops.object.convert(target="MESH")
    bpy.context.object.name=name
    return bpy.context.object

def car_base(name, color, L=4.5,W=1.9, body_h=.92, roof_h=1.45, front_y=2.25, rear_y=-2.25,
             cab_front=1.05,cab_rear=-1.1,cab_w=1.55, wheelbase=2.75, tire=.35, hood_raise=.0,
             roof_len=1.85, body_style="sedan"):
    # Sculpted low-poly body shell: tapered nose/tail, shoulders and changing hood/trunk height.
    paint=M(color); trim=M("black"); glass=M("glass")
    rings=[
        (front_y, .75, .78),
        (front_y-.28, .94, .94+hood_raise),
        (cab_front+.04, .99, body_h),
        (cab_rear-.04, .99, body_h),
        (rear_y+.30, .93, .94),
        (rear_y, .76, .78)
    ]
    verts=[]
    for y,frac,ztop in rings:
        hw=W*frac/2; zb=.43
        verts.extend([(-hw,y,zb),(hw,y,zb),(hw,y,ztop),(-hw,y,ztop)])
    faces=[(0,3,2,1)]
    for i in range(len(rings)-1):
        a=i*4; b=(i+1)*4
        faces.extend([(a,a+1,b+1,b),(a+1,a+2,b+2,b+1),(a+2,a+3,b+3,b+2),(a+3,a,b,b+3)])
    last=(len(rings)-1)*4; faces.append((last,last+1,last+2,last+3))
    body=mesh_obj(name+" sculpted body shell",verts,faces,paint); bevel(body,.045,1)
    # Lower rocker rails and bumpers.
    cube(name+" front bumper",(0,front_y+.05,.43),(W*1.02,.16,.18),M("chrome"),.035)
    cube(name+" rear bumper",(0,rear_y-.04,.43),(W*1.02,.16,.18),M("chrome"),.035)
    cube(name+" front valance",(0,front_y-.03,.57),(W*.92,.10,.12),trim,.02)
    cube(name+" rear valance",(0,rear_y+.03,.57),(W*.92,.10,.12),trim,.02)
    # Cabin is a tapered 3D shell with a sloped windscreen and rear glass.
    yf,yb=cab_front,cab_rear; zbase=body_h; ztop=roof_h
    verts=[(-cab_w/2,yb,zbase),(cab_w/2,yb,zbase),(cab_w/2,yf,zbase),(-cab_w/2,yf,zbase),
           (-cab_w*.43,yb+.20,ztop),(cab_w*.43,yb+.20,ztop),(cab_w*.43,yf-.28,ztop),(-cab_w*.43,yf-.28,ztop)]
    faces=[(0,1,2,3),(4,7,6,5),(0,4,5,1),(3,2,6,7),(0,3,7,4),(1,5,6,2)]
    cabin=mesh_obj(name+" cabin shell",verts,faces,paint); bevel(cabin,.035,1)
    window_quad(name+" windshield",[(-cab_w*.39,yf-.20,ztop-.04),(cab_w*.39,yf-.20,ztop-.04),(cab_w*.46,yf-.02,zbase+.06),(-cab_w*.46,yf-.02,zbase+.06)],glass)
    window_quad(name+" rear glass",[(-cab_w*.39,yb+.16,ztop-.04),(cab_w*.39,yb+.16,ztop-.04),(cab_w*.46,yb+.02,zbase+.06),(-cab_w*.46,yb+.02,zbase+.06)],glass)
    for side in (-1,1):
        x=side*cab_w*.445
        window_quad(name+" front side glass",[(x,yf-.02,zbase+.07),(x,yf-.25,ztop-.08),(x,(yf+yb)/2-.05,ztop-.08),(x,(yf+yb)/2-.05,zbase+.07)],glass)
        window_quad(name+" rear side glass",[(x,(yf+yb)/2+.04,zbase+.07),(x,(yf+yb)/2+.04,ztop-.08),(x,yb+.17,ztop-.08),(x,yb+.02,zbase+.07)],glass)
        cube(name+" mirror",(side*(W*.52),yf-.12,1.13),(.16,.22,.12),paint,.035)
        cube(name+" door handle",(side*(W*.505),-.05,body_h+.02),(.035,.20,.045),M("chrome"),.01)
        cube(name+" rocker trim",(side*(W*.50),0,.52),(.07,L*.62,.10),trim,.02)
        bar(name+" hood character line",(side*W*.31,front_y-.22,.91),(side*W*.31,cab_front+.08,body_h+.015),.012,M("chrome"),6)
        bar(name+" beltline trim",(side*W*.50,front_y-.25,.83),(side*W*.50,rear_y+.25,.83),.012,M("chrome"),6)
    # Four side-facing wheels, multi-part rims and low-poly arch surrounds.
    axle_y=wheelbase/2
    for y in (-axle_y,axle_y):
        for side in (-1,1):
            x=side*(W*.50)
            wheel(name+" wheel",x,y,tire,tire,.22)
            bpy.ops.mesh.primitive_torus_add(major_radius=tire+.025,minor_radius=.035,major_segments=16,minor_segments=6,
                location=(side*(W*.50-.012),y,tire),rotation=(0,math.pi/2,0))
            assign(bpy.context.object,trim); bpy.context.object.name=name+" wheel arch lip"
    # Distinct front fascia and rear lamp clusters.
    cube(name+" grille",(0,front_y+.065,.69),(W*.34,.035,.19),trim,.02)
    for side in (-1,1):
        cube(name+" headlamp",(side*W*.36,front_y+.075,.76),(W*.19,.05,.14),M("light"),.025)
        cube(name+" indicator",(side*W*.45,front_y+.07,.64),(.10,.05,.07),M("orange"),.012)
        cube(name+" tail lamp",(side*W*.39,rear_y-.06,.76),(W*.14,.05,.19),M("tail"),.02)
        bar(name+" rear exhaust",(side*W*.32,rear_y-.14,.34),(side*W*.32,rear_y-.30,.34),.045,M("chrome"),8)
        bar(name+" wiper",(side*.04,yf-.05,zbase+.08),(side*.34,yf-.12,zbase+.08),.018,trim,6)
        bar(name+" door seam",(side*(W*.505),-.68,.57),(side*(W*.505),-.68,body_h+.10),.012,trim,6)
    cube(name+" front plate",(0,front_y+.09,.49),(.42,.025,.09),M("white"),.008)
    cube(name+" rear plate",(0,rear_y-.08,.49),(.42,.025,.09),M("white"),.008)
    return {"front_y":front_y,"rear_y":rear_y,"W":W,"L":L,"roof_h":roof_h,"paint":paint}

def add_sedan(name,color="cream"):
    return car_base(name,color,L=4.55,W=1.86,front_y=2.28,rear_y=-2.27,cab_front=.98,cab_rear=-1.13,cab_w=1.56,roof_h=1.48,body_h=.92,wheelbase=2.75,tire=.34,roof_len=1.8)
def add_coupe(name,color="red"):
    return car_base(name,color,L=4.35,W=1.92,front_y=2.18,rear_y=-2.17,cab_front=.78,cab_rear=-.92,cab_w=1.52,roof_h=1.38,body_h=.94,wheelbase=2.70,tire=.35,roof_len=1.4)
def add_muscle(name,color="blue"):
    d=car_base(name,color,L=4.9,W=2.02,front_y=2.45,rear_y=-2.45,cab_front=.58,cab_rear=-1.30,cab_w=1.65,roof_h=1.42,body_h=.95,wheelbase=2.90,tire=.38,hood_raise=.08)
    cube(name+" raised bonnet scoop",(0,1.60,1.10),(.58,.55,.15),M("black"),.035)
    for s in (-1,1): cube(name+" rocker stripe",(s*1.025,-.05,.76),(.025,1.35,.07),M("white"),.01)
    return d
def add_sports(name,color="orange"):
    d=car_base(name,color,L=4.35,W=2.04,front_y=2.18,rear_y=-2.18,cab_front=1.15,cab_rear=-.78,cab_w=1.52,roof_h=1.25,body_h=.77,wheelbase=2.72,tire=.37)
    cube(name+" front splitter",(0,2.20,.35),(2.1,.30,.09),M("black"),.025)
    for s in (-1,1):
        cube(name+" side intake",(s*1.03,-.15,.86),(.035,.55,.20),M("black"),.02)
        bar(name+" wing support",(s*.58,-1.82,1.0),(s*.58,-1.82,1.34),.035,M("black"))
    cube(name+" rear wing",(0,-1.84,1.35),(1.8,.30,.10),M("black"),.03)
    return d
def add_suv(name,color="green"):
    d=car_base(name,color,L=4.75,W=2.04,front_y=2.38,rear_y=-2.37,cab_front=1.12,cab_rear=-1.65,cab_w=1.78,roof_h=1.88,body_h=1.12,wheelbase=2.85,tire=.43)
    cube(name+" roof rack",(0,-.15,1.95),(1.72,2.65,.07),M("black"),.025)
    for s in (-1,1):
        for y in (-.95,.95): bar(name+" rack rail",(s*.82,y,1.95),(s*.82,y+.35,1.95),.035,M("chrome"))
    return d
def add_pickup(name,color="blue"):
    d=car_base(name,color,L=5.05,W=2.00,front_y=2.53,rear_y=-2.52,cab_front=1.25,cab_rear=-.15,cab_w=1.62,roof_h=1.75,body_h=1.06,wheelbase=3.05,tire=.40)
    # open cargo bed, floor, inner walls and tailgate
    cube(name+" bed floor",(0,-1.48,.91),(1.78,1.80,.12),M("grey"),.03)
    for s in (-1,1): cube(name+" bed wall",(s*.91,-1.48,1.20),(.12,1.85,.54),d["paint"],.035)
    cube(name+" tailgate",(0,-2.40,1.20),(1.80,.12,.54),d["paint"],.035)
    return d
def add_van(name,color="white"):
    d=car_base(name,color,L=5.15,W=2.08,front_y=2.58,rear_y=-2.57,cab_front=1.85,cab_rear=-2.25,cab_w=1.92,roof_h=2.15,body_h=1.18,wheelbase=3.20,tire=.40)
    # replace the impression of a passenger car with tall slab-sided commercial cargo body
    cube(name+" cargo roof",(0,-.15,2.05),(1.98,3.30,.15),d["paint"],.08)
    for s in (-1,1):
        window_quad(name+" cargo side panel",[(s*1.05,-1.95,1.22),(s*1.05,-.35,1.22),(s*1.05,-.35,1.90),(s*1.05,-1.95,1.90)],M("white"))
        cube(name+" sliding door rail",(s*1.055,-.45,1.30),(.025,1.25,.035),M("chrome"),.01)
    return d
def add_bus(name):
    # Full-size bus: long rectangular coach body, high deck and large window rhythm.
    paint=M("teal"); L=9.0; W=2.5
    cube(name+" chassis",(0,0,1.05),(W,L,1.55),paint,.16)
    cube(name+" roof",(0,0,2.55),(W*.98,L*.96,.22),M("white"),.10)
    cube(name+" lower belt",(0,0,.72),(W*1.01,L*.94,.22),M("white"),.035)
    for s in (-1,1):
        for y in [i*.88-3.5 for i in range(9)]:
            cube(name+" passenger window",(s*1.255,y,1.95),(.035,.68,.78),M("glass"),.025)
        cube(name+" front windscreen",(0,4.51,1.92),(1.72,.04,.94),M("glass"),.04)
        cube(name+" mirror",(s*1.38,4.0,1.70),(.15,.30,.18),M("black"),.03)
    for y in (-3.2,3.2):
        for s in (-1,1): wheel(name+" wheel",s*1.28,y,.65,.48,.25)
    for s in (-1,1):
        cube(name+" headlamp",(s*.92,4.56,1.02),(.25,.05,.16),M("light"),.025)
        cube(name+" tail lamp",(s*.98,-4.56,1.2),(.18,.05,.32),M("tail"),.025)
    return {}
def add_motorcycle(name,style="standard",color="red"):
    paint=M(color); black=M("black"); chrome=M("chrome"); glass=M("glass")
    # Distinct motorcycle geometry with two narrow, side-facing wheels and exposed frame.
    r=.40 if style=="cruiser" else .34
    for y in (-1.05,1.05):
        cyl(name+" tyre",(0,y,r),r,.18,black,"X",16)
        cyl(name+" rim",(0,y,r),r*.56,.20,chrome,"X",12)
        cyl(name+" hub",(0,y,r),r*.16,.22,black,"X",10)
    bar(name+" lower frame",(-.0,-.8,.48),(0,.65,.75),.065,chrome)
    bar(name+" upper frame",(0,-.7,.55),(0,.45,.95),.055,black)
    uv_sphere(name+" engine",(0,-.1,.62),(.30,.38,.30),M("grey"),12,8)
    if style=="sport":
        uv_sphere(name+" fuel tank",(0,.10,1.05),(.34,.58,.32),paint,12,8)
        cube(name+" fairing",(0,.70,1.02),(.64,.70,.70),paint,.14)
        window_quad(name+" windscreen",[(-.22,1.00,1.40),(.22,1.00,1.40),(.18,1.25,1.58),(-.18,1.25,1.58)],glass)
        cube(name+" sport seat",(0,-.58,1.0),(.42,.72,.16),black,.06)
        bar(name+" handlebar",(-.46,.82,1.22),(.46,.82,1.22),.045,black)
        bar(name+" fork L",(-.20,.82,.98),(-.20,1.05,.38),.055,chrome)
        bar(name+" fork R",(.20,.82,.98),(.20,1.05,.38),.055,chrome)
    else:
        uv_sphere(name+" fuel tank",(0,.12,1.02),(.38,.50,.28),paint,12,8)
        cube(name+" saddle",(0,-.55,1.03),(.45,.90,.16),M("black"),.07)
        bar(name+" handlebar",(-.48,.78,1.20),(.48,.78,1.20),.05,chrome)
        bar(name+" fork L",(-.20,.82,.98),(-.20,1.05,.38),.06,chrome)
        bar(name+" fork R",(.20,.82,.98),(.20,1.05,.38),.06,chrome)
        uv_sphere(name+" headlamp",(0,1.18,1.12),(.18,.12,.18),M("light"))
        for s in (-1,1): cube(name+" mirror",(s*.48,.78,1.40),(.08,.10,.18),chrome,.02)
    cube(name+" rear light",(0,-1.12,.95),(.16,.08,.12),M("tail"),.02)
    return {}
def add_taxi(name):
    d=add_sedan(name,"yellow")
    cube(name+" taxi roof sign",(0,.15,1.58),(.68,.25,.18),M("black"),.035)
    cube(name+" taxi sign face",(0,.15,1.68),(.58,.19,.05),M("yellow"),.015)
    for side in (-1,1):
        for i in range(8):
            cube(name+" checker",(side*1.0,-1.02+i*.28,.91),(.035,.14,.12),M("black"),.006)
        side_label(name+" TAXI side lettering","TAXI",side,1.03,-.02,1.02,.22,M("black"))
    return d
def add_police(name):
    d=add_sedan(name,"black")
    for side in (-1,1):
        cube(name+" white door panel",(side*1.0,-.05,.98),(.045,1.10,.48),M("white"),.035)
        cube(name+" door badge",(side*1.035,-.05,1.00),(.025,.22,.22),M("gold"),.01)
        side_label(name+" POLICE door lettering","POLICE",side,1.04,-.05,1.00,.19,M("black"))
    cube(name+" lightbar base",(0,.1,1.58),(1.0,.25,.10),M("black"),.02)
    cube(name+" red beacon",(-.28,.1,1.70),(.38,.22,.18),M("red_light"),.04)
    cube(name+" blue beacon",(.28,.1,1.70),(.38,.22,.18),M("blue_light"),.04)
    cube(name+" push bumper",(0,2.38,.50),(1.55,.20,.24),M("black"),.025)
    bar(name+" antenna",(0,-1.65,1.45),(0,-1.72,1.90),.018,M("black"))
    return d
def add_boat(name):
    hull=M("navy"); deck=M("white"); paint=M("red"); glass=M("glass")
    # Tapered hull, pointed bow toward +Y.
    verts=[(-.85,-1.7,.65),(.85,-1.7,.65),(.85,1.25,.65),(-.85,1.25,.65),
           (-.55,-1.45,.12),(.55,-1.45,.12),(.55,.85,.12),(-.55,.85,.12),(0,1.85,.35)]
    faces=[(0,1,2,3),(0,4,5,1),(1,5,6,2),(2,6,8,3),(3,8,7,0),(4,7,6,5),(2,3,8)]
    mesh_obj(name+" hull",verts,faces,hull)
    cube(name+" deck",(0,-.1,.72),(1.55,2.25,.12),deck,.04)
    cube(name+" cabin",(0,-.15,1.18),(1.1,.95,.85),paint,.10)
    for s in (-1,1):
        cube(name+" cabin side window",(s*.56,-.15,1.28),(.025,.60,.40),glass,.015)
    window_quad(name+" windshield",[(-.48,.35,1.50),(.48,.35,1.50),(.48,.42,1.05),(-.48,.42,1.05)],glass)
    for s in (-1,1): cube(name+" rail",(s*.72,.6,.95),(.05,1.2,.40),M("chrome"),.02)
    return {}
def add_helicopter(name):
    paint=M("teal"); glass=M("glass"); black=M("black"); chrome=M("chrome")
    uv_sphere(name+" fuselage",(0,0,1.55),(.78,1.55,.78),paint,16,10)
    uv_sphere(name+" nose",(0,1.15,1.48),(.68,.70,.55),paint,16,10)
    window_quad(name+" cockpit windshield",[(-.52,1.58,1.55),(0,1.78,1.55),(.52,1.58,1.55),(.42,1.45,1.90),(-.42,1.45,1.90)],glass)
    for s in (-1,1):
        window_quad(name+" cabin window",[(s*.70,-.65,1.45),(s*.70,.05,1.45),(s*.70,.05,1.95),(s*.70,-.65,1.95)],glass)
    bar(name+" tail boom",(0,-1.0,1.55),(0,-4.0,1.85),.16,paint,10)
    uv_sphere(name+" tail fin",(0,-3.8,2.05),(.12,.40,.65),paint,10,6)
    bar(name+" tail rotor axle",(-.25,-3.9,1.9),(.25,-3.9,1.9),.06,chrome)
    bar(name+" tail rotor blade vertical",(0,-3.9,1.45),(0,-3.9,2.35),.05,black)
    bar(name+" tail rotor blade horizontal",(-.45,-3.9,1.9),(.45,-3.9,1.9),.05,black)
    # main mast and two crossing blades
    bar(name+" rotor mast",(0,0,2.18),(0,0,2.85),.08,chrome)
    bar(name+" main rotor blade L",(-5.0,0,2.85),(5.0,0,2.85),.045,black)
    bar(name+" main rotor blade F",(0,-5.0,2.85),(0,5.0,2.85),.045,black)
    for s in (-1,1):
        bar(name+" landing skid",(s*.55,-1.45,.55),(s*.55,1.10,.55),.07,black)
        for y in (-1.0,.75): bar(name+" skid strut",(s*.48,y,1.0),(s*.55,y,.55),.045,chrome)
    return {}
def add_plane(name):
    paint=M("cream"); glass=M("glass"); trim=M("red")
    # Narrow fuselage with broad wings and a high tail; propeller is a separate mesh.
    uv_sphere(name+" fuselage",(0,0,1.55),(.42,2.55,.43),paint,16,10)
    uv_sphere(name+" nose",(0,2.25,1.55),(.42,.55,.40),paint,12,8)
    cube(name+" wing",(0,-.05,1.48),(8.2,1.15,.16),paint,.06)
    cube(name+" wing centre",(0,-.05,1.48),(1.25,1.45,.18),trim,.03)
    cube(name+" tailplane",(0,-2.05,1.85),(2.25,.65,.12),paint,.04)
    cube(name+" vertical tail",(0,-2.25,2.20),(.14,.55,.95),trim,.04)
    window_quad(name+" windscreen",[(-.30,1.35,1.78),(.30,1.35,1.78),(.30,1.65,1.66),(-.30,1.65,1.66)],glass)
    for s in (-1,1):
        bar(name+" wing strut",(s*.45,-.2,1.1),(s*3.2,-.2,1.42),.035,M("chrome"))
        wheel(name+" landing wheel",s*.55,1.35,.38,.20,.12)
    bar(name+" propeller shaft",(0,2.55,1.55),(0,2.85,1.55),.07,M("chrome"))
    bar(name+" propeller blade A",(0,2.88,.80),(0,2.88,2.30),.055,M("black"))
    bar(name+" propeller blade B",(-.75,2.88,1.55),(.75,2.88,1.55),.055,M("black"))
    return {}

BUILDERS=[
 ("sedan",lambda:add_sedan("sedan","cream")),
 ("classic_coupe",lambda:add_coupe("classic_coupe","red")),
 ("muscle_car",lambda:add_muscle("muscle_car","blue")),
 ("sports_coupe",lambda:add_sports("sports_coupe","orange")),
 ("suv",lambda:add_suv("suv","green")),
 ("taxi",lambda:add_taxi("taxi")),
 ("police_cruiser",lambda:add_police("police_cruiser")),
 ("pickup_truck",lambda:add_pickup("pickup_truck","blue")),
 ("delivery_van",lambda:add_van("delivery_van","white")),
 ("city_bus",lambda:add_bus("city_bus")),
 ("motorcycle",lambda:add_motorcycle("motorcycle","standard","red")),
 ("sport_bike",lambda:add_motorcycle("sport_bike","sport","blue")),
 ("speedboat",lambda:add_boat("speedboat")),
 ("helicopter",lambda:add_helicopter("helicopter")),
 ("prop_plane",lambda:add_plane("prop_plane")),
]

def setup_camera(objects):
    # Bounds-driven orthographic three-quarter view with enough room for rotors/wings.
    bpy.context.view_layer.update()
    pts=[]
    for o in objects:
        if o.type=="MESH":
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    if not pts: pts=[Vector((0,0,0)),Vector((1,1,1))]
    lo=Vector(tuple(min(p[i] for p in pts) for i in range(3)))
    hi=Vector(tuple(max(p[i] for p in pts) for i in range(3)))
    centre=(lo+hi)/2; span=max(hi.x-lo.x,hi.y-lo.y,hi.z-lo.z)
    bpy.ops.object.camera_add(location=(centre.x+span*1.45,centre.y+span*1.75,centre.z+span*1.35))
    cam=bpy.context.object; cam.name="Preview Camera"; cam.data.type="ORTHO"; cam.data.ortho_scale=span*2.15
    cam.rotation_euler=(Vector(centre)-cam.location).to_track_quat("-Z","Y").to_euler()
    bpy.context.scene.camera=cam
    bpy.ops.object.light_add(type="AREA",location=(centre.x+span,centre.y-span,centre.z+span*2))
    key=bpy.context.object; key.data.energy=span*span*110; key.data.shape="DISK"; key.data.size=span*1.1
    key.rotation_euler=(Vector(centre)-key.location).to_track_quat("-Z","Y").to_euler()
    bpy.ops.object.light_add(type="AREA",location=(centre.x-span,centre.y+span,centre.z+span*.7))
    fill=bpy.context.object; fill.data.energy=span*span*45; fill.data.size=span
    fill.rotation_euler=(Vector(centre)-fill.location).to_track_quat("-Z","Y").to_euler()
    world=bpy.context.scene.world or bpy.data.worlds.new("Studio World"); bpy.context.scene.world=world
    world.use_nodes=True; world.node_tree.nodes["Background"].inputs[0].default_value=(.12,.14,.17,1)
    world.node_tree.nodes["Background"].inputs[1].default_value=.65
    return cam
def export_one(name,builder):
    reset_scene(); builder()
    # Triangulated budget estimate from polygon tessellation, before export.
    meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    tris=sum(sum(max(0,len(p.vertices)-2) for p in o.data.polygons) for o in meshes)
    if tris>30000: raise RuntimeError(f"{name}: {tris} triangles exceeds 30000")
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    # Preview settings.
    setup_camera(meshes)
    scene=bpy.context.scene
    scene.render.engine="BLENDER_EEVEE_NEXT" if bpy.app.version >= (4,2,0) else "BLENDER_EEVEE"
    try: scene.eevee.taa_render_samples=24
    except Exception: pass
    scene.render.resolution_x=640; scene.render.resolution_y=480; scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"; scene.render.film_transparent=False
    scene.view_settings.view_transform="Standard"; scene.view_settings.look="Medium High Contrast"; scene.view_settings.exposure=0; scene.view_settings.gamma=1
    scene.render.filepath=os.path.join(OUT,name+".png")
    bpy.ops.render.render(write_still=True)
    # Save editable scene.
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,name+".blend"))
    # Export only model meshes; omit studio camera and lights.
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT,name+".glb"),export_format="GLB",use_selection=True,export_apply=True)
    return {"triangles":tris,"blend":name+".blend","glb":name+".glb","preview":name+".png"}
def main():
    manifest={}
    for name,fn in BUILDERS:
        print("BUILD",name,flush=True)
        manifest[name]=export_one(name,fn)
    with open(os.path.join(OUT,"manifest.json"),"w") as f: json.dump(manifest,f,indent=2)
    # Contact sheet is generated with Pillow if available; individual PNGs remain authoritative.
    try:
        from PIL import Image,ImageDraw
        names=list(manifest); cell=(320,260); cols=3; rows=math.ceil(len(names)/cols)
        sheet=Image.new("RGB",(cols*cell[0],rows*cell[1]),(35,39,44)); draw=ImageDraw.Draw(sheet)
        for i,n in enumerate(names):
            im=Image.open(os.path.join(OUT,n+".png")).convert("RGB"); im.thumbnail((cell[0]-12,cell[1]-36))
            x=(i%cols)*cell[0]+(cell[0]-im.width)//2; y=(i//cols)*cell[1]+5
            sheet.paste(im,(x,y)); draw.text(((i%cols)*cell[0]+10,(i//cols)*cell[1]+cell[1]-24),n,fill=(240,240,240))
        sheet.save(os.path.join(OUT,"contact_sheet.png"))
    except Exception as e: print("contact sheet skipped:",e)
    print("BUILT",len(manifest),"assets",flush=True)
if __name__=="__main__": main()
