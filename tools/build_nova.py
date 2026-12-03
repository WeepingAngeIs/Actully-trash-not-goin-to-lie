"""Rebuild Nova's editable Blender source, Unity FBX and review renders.

Run with Blender 4.3+: blender -b --python tools/build_nova.py -- --render
All geometry is authored here or in nova_head.py; no downloaded base mesh.
"""
from __future__ import annotations
import bpy, math, json, sys, argparse, random, struct, zlib
from pathlib import Path
from mathutils import Vector
from math import sin, cos, pi, sqrt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
random.seed(41)
args = argparse.ArgumentParser()
args.add_argument('--render', action='store_true')
args.add_argument('--body-only', action='store_true')
args.add_argument('--quick', action='store_true')
args.add_argument('--single-view', action='store_true')
opt = args.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for d in list(bpy.data.materials): bpy.data.materials.remove(d)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
scene.render.engine = 'BLENDER_EEVEE_NEXT'
scene.cycles.samples = 32 if opt.quick else 64
scene.cycles.use_denoising = False  # CPU build supplied here has no OIDN backend.
scene.render.resolution_x = 1080
scene.render.resolution_y = 1440
scene.render.resolution_percentage = 60 if opt.quick else 100
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = -.4

PALETTE = {
 'skin':'FBE0D7', 'blush':'EC9BAE', 'hair':'493044',
 'hair_light':'80516E', 'hair_dark':'291F30', 'pink':'F0ADD0',
 'rose':'D775A6', 'cream':'FFF0F3', 'white':'FFFAF6',
 'ink':'483047', 'iris':'BE528E', 'iris_light':'F79BCB',
 'gold':'E8BA69', 'sole':'F3EAF0', 'panel':'FFD5E8',
}
def linear(x): return x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4
def material(name, hx, rough=.48, metallic=0):
    m=bpy.data.materials.new('Nova_'+name)
    m.use_nodes=True
    c=[linear(int(hx[i:i+2],16)/255) for i in (0,2,4)]
    m.diffuse_color=(*c,1)
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*c,1)
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metallic
    if name in ('skin','blush'):
        bs.inputs['Subsurface Weight'].default_value=.06
        bs.inputs['Subsurface Radius'].default_value=(.6,.25,.18)
    if name in ('pink','rose','panel'):
        bs.inputs['Sheen Weight'].default_value=.22
        bs.inputs['Sheen Roughness'].default_value=.5
    return m
M={k:material(k,h,.42 if k.startswith('hair') else .45, .65 if k=='gold' else 0) for k,h in PALETTE.items()}
OBJECTS=[]

def mesh(name, verts, faces, mat, bone=None, smooth=True):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces); data.update()
    ob=bpy.data.objects.new(name,data); bpy.context.collection.objects.link(ob)
    data.materials.append(M[mat] if isinstance(mat,str) else mat)
    for p in data.polygons: p.use_smooth=smooth
    if bone: ob['bone']=bone
    OBJECTS.append(ob)
    return ob

def apply(ob, modifier):
    bpy.context.view_layer.objects.active=ob
    bpy.ops.object.modifier_apply(modifier=modifier.name)

def subd(ob, n=1):
    mod=ob.modifiers.new('Surface refinement','SUBSURF');mod.levels=n
    apply(ob,mod)
    return ob

def ellipsoid(name, loc, scale, mat, bone, segments=20, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=rings,location=loc)
    ob=bpy.context.object;ob.name=name; ob.scale=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    ob.data.materials.append(M[mat]);ob['bone']=bone
    for p in ob.data.polygons:p.use_smooth=True
    OBJECTS.append(ob);return ob

def loft(name, rings, mat, bone=None, sides=32, axis='Z', cap=True, ripple=0):
    """Each ring is (center xyz, first radius, second radius); editable quads."""
    vv=[];ff=[]
    for i,(c,a,b) in enumerate(rings):
        for j in range(sides):
            t=2*pi*j/sides
            k=1+ripple*sin(t*7+i*.7)*sin(pi*i/max(1,len(rings)-1))
            if axis=='Z': v=(c[0]+a*cos(t)*k,c[1]+b*sin(t)*k,c[2])
            elif axis=='X':v=(c[0],c[1]+a*cos(t)*k,c[2]+b*sin(t)*k)
            else:v=(c[0]+a*cos(t)*k,c[1],c[2]+b*sin(t)*k)
            vv.append(v)
    for i in range(len(rings)-1):
        for j in range(sides):
            a=i*sides+j;b=i*sides+(j+1)%sides;c=b+sides;d=a+sides
            ff.append((a,b,c,d))
    if cap:
        ff.append(tuple(reversed(range(sides))))
        ff.append(tuple((len(rings)-1)*sides+j for j in range(sides)))
    ob=mesh(name,vv,ff,mat,bone)
    return ob

def tube(name, pts, radius, mat, bone=None, sides=8):
    radii=radius if isinstance(radius,(list,tuple)) else [radius]*len(pts)
    vv=[];ff=[]
    for i,p0 in enumerate(pts):
        p=Vector(p0)
        d=(Vector(pts[min(i+1,len(pts)-1)])-Vector(pts[max(0,i-1)])).normalized()
        v=d.cross(Vector((0,1,0)))
        if v.length <.05:v=d.cross(Vector((1,0,0)))
        v.normalize();w=d.cross(v).normalized()
        for j in range(sides):
            t=2*pi*j/sides
            vv.append(tuple(p+radii[i]*(v*cos(t)+w*sin(t))))
    for i in range(len(pts)-1):
        for j in range(sides):
            a=i*sides+j;b=i*sides+(j+1)%sides
            ff.append((a,b,b+sides,a+sides))
    ff.append(tuple(reversed(range(sides))))
    ff.append(tuple((len(pts)-1)*sides+j for j in range(sides)))
    return mesh(name,vv,ff,mat,bone)

def bezier_points(p0,p1,p2,p3,n=12):
    vs=[Vector(x) for x in [p0,p1,p2,p3]]
    return [tuple((1-t)**3*vs[0]+3*(1-t)**2*t*vs[1]+3*(1-t)*t*t*vs[2]+t**3*vs[3]) for t in [i/(n-1) for i in range(n)]]

def curve(name, points, radius, mat, bone=None, n=12):
    return tube(name,bezier_points(*points,n),radius,mat,bone)

def trim_ring(name, center, rx, ry, radius, mat, bone=None, plane='Z', n=64, fur=False):
    pts=[]
    for i in range(n+1):
        t=2*pi*i/n
        r=1+.012*sin(t*17) if fur else 1
        if plane=='Z':
            hem=(.004*cos(2*t)-.004*max(0,-sin(t))) if name=='Hoodie plush hem' else 0
            pts.append((center[0]+rx*cos(t)*r,center[1]+ry*sin(t)*r,center[2]+hem+(.0015*sin(t*21) if fur else 0)))
        else:pts.append((center[0],center[1]+rx*cos(t)*r,center[2]+ry*sin(t)*r))
    return tube(name,pts,radius,mat,bone,8)

def ribbon(name, pts, width, mat, bone, axis=(1,0,0), thickness=.0014):
    vv=[];ff=[];ax=Vector(axis).normalized()
    for i,p in enumerate(pts):
        for side in [-1,1]: vv.append(tuple(Vector(p)+side*ax*width/2))
    for i in range(len(pts)-1):ff.append((i*2,i*2+1,i*2+3,i*2+2))
    ob=mesh(name,vv,ff,mat,bone)
    sol=ob.modifiers.new('Ribbon thickness','SOLIDIFY');sol.thickness=thickness;apply(ob,sol)
    return ob

def bow(name, loc, size, bone, back=False, tails=True):
    """Curved folded ribbon lobes with a rounded knot and two flowing tails."""
    x,y,z=loc;front=1 if back else -1
    for s in [-1,1]:
        vv=[];ff=[];nu=10;nv=6
        for i in range(nu+1):
            u=i/nu
            w=size*(.1+.42*sin(pi*(u*.74+.10)))
            for j in range(nv+1):
                v=2*j/nv-1
                vv.append((x+s*size*(.09+.90*u), y+front*size*(.02+.19*sin(pi*u)*(1-v*v)),z+size*.08*u+v*w))
        for i in range(nu):
            for j in range(nv):
                a=i*(nv+1)+j;ff.append((a,a+1,a+nv+2,a+nv+1))
        ob=mesh(name+(' L' if s<0 else ' R'),vv,ff,'rose',bone)
        sol=ob.modifiers.new('Folded ribbon edge','SOLIDIFY');sol.thickness=.002;apply(ob,sol)
        subd(ob,1)
        if tails:
            pts=bezier_points((x+s*size*.1,y,z-size*.08),(x+s*size*.15,y+front*size*.20,z-size*.55),(x+s*size*.5,y-front*size*.13,z-size*.88),(x+s*size*.40,y+front*size*.08,z-size*1.12),9)
            ribbon(name+' ribbon tail',pts,size*.30,'rose',bone)
    ellipsoid(name+' knot',loc,(size*.17,size*.11,size*.19),'pink',bone,16,10)

def heart(name, loc, size, mat, bone, back=False):
    # A tiny beveled solid heart, not a flat image decal.
    x,y,z=loc;vv=[];n=40
    for dy in [-.0015,.0015]:
        for i in range(n):
            t=2*pi*i/n
            vv.append((x+size*sin(t)**3,y+dy,z+size*(13*cos(t)-5*cos(2*t)-2*cos(3*t)-cos(4*t))/16))
    ff=[tuple(range(n-1,-1,-1)),tuple(range(n,n*2))]
    for i in range(n):ff.append((i,(i+1)%n,(i+1)%n+n,i+n))
    ob=mesh(name,vv,ff,mat,bone)
    be=ob.modifiers.new('Soft charm rim','BEVEL');be.width=.001;be.segments=2;apply(ob,be)
    return ob

# Skin: smooth continuous torso and neck visible above the off-shoulder garment.
torso=loft('NovaBody torso',[
 ((0,0,.86),.127,.075),((0,0,.94),.137,.086),((0,0,1.03),.103,.071),
 ((0,0,1.10),.105,.076),((0,-.004,1.19),.14,.095),
 ((0,0,1.26),.164,.092),((0,0,1.30),.174,.078),
 ((0,0,1.325),.149,.071),((0,0,1.35),.072,.050),
 ((0,0,1.38),.042,.037),((0,0,1.43),.040,.036)],'skin',sides=40)
subd(torso,1);torso['region']='torso'

# Oversized hoodie; gentle cloth folds are built into its quad cage.
cloth=loft('NovaOutfit hoodie dress',[
 ((0,.006,.775),.202,.113),((0,.006,.785),.211,.119),((0,.006,.81),.218,.123),
 ((0,.004,.87),.228,.132),((0,.002,.94),.216,.128),
 ((0,0,1.01),.188,.115),((0,0,1.09),.181,.117),
 ((0,-.003,1.17),.201,.133),((0,-.003,1.24),.206,.133),
 ((0,0,1.28),.209,.123),((0,0,1.30),.209,.112)],'pink',sides=48,cap=False,ripple=.022)
for v in cloth.data.vertices:
    th=math.atan2(v.co.y/.125,v.co.x/.21)
    drape=.0055*sin(6*th+1.7)*math.exp(-((v.co.z-.94)/.14)**2)+.004*cos(11*th-.8)*math.exp(-((v.co.z-.82)/.06)**2)
    v.co.x+=cos(th)*drape;v.co.y+=sin(th)*drape
    if v.co.z<.82:
        v.co.z+=(.004*cos(2*th)-.004*max(0,-sin(th)))*(1-smoothstep(.78,.82,v.co.z) if 'smoothstep' in globals() else max(0,min(1,(.82-v.co.z)/.04)))
    if v.co.z>1.24:
        # Scalloped open neckline, dipping gently across the front.
        fac=(v.co.z-1.24)/.06
        front=max(0,-v.co.y/.13)
        v.co.z-=.035*front*fac + .010*(v.co.x/.21)*fac
subd(cloth,1);cloth['region']='hoodie'
sol=cloth.modifiers.new('Cloth shell','SOLIDIFY');sol.thickness=.0025;apply(cloth,sol)
trim_ring('Hoodie plush hem',(0,.006,.785),.210,.119,.014,'cream','Hips',fur=True)

# Neckline follows the authored top opening, with a soft white lining.
pts=[]
for j in range(65):
    t=2*pi*j/64;x=.209*cos(t);y=.112*sin(t)
    pts.append((x,y,1.30-.035*max(0,-y/.13)-.010*(x/.21)))
tube('Hoodie plush neckline',pts,.013,'cream','UpperChest',8)

# Construction seams; restrained, not graphic outlines.
for side in [-1,1]:
    pts=bezier_points((side*.143,-.093,1.27),(side*.155,-.10,1.12),(side*.165,-.10,.96),(side*.172,-.092,.80),20)
    tube('Hoodie princess seam',pts,.00065,'pink','Spine',6)

# Symmetric T-pose arms; their bones will be posed down for review renders.
for s,side in [(-1,'Right'),(1,'Left')]:
    arm=loft('NovaBody '+side+' arm',[
      ((s*.15,0,1.318),.064,.064),((s*.21,0,1.318),.062,.061),
      ((s*.29,0,1.318),.050,.051),((s*.39,0,1.318),.041,.041),
      ((s*.445,0,1.318),.038,.039),((s*.49,0,1.318),.039,.040),
      ((s*.57,0,1.318),.032,.034),((s*.64,0,1.318),.024,.026),
      ((s*.672,0,1.318),.022,.023)],'skin',sides=24,axis='X')
    subd(arm);arm['region']=side+'Arm'
    sleeve=loft('NovaOutfit '+side+' sleeve',[
      ((s*.17,0,1.308),.080,.079),((s*.21,0,1.307),.096,.092),
      ((s*.26,0,1.303),.101,.101),((s*.34,0,1.299),.108,.105),
      ((s*.40,0,1.300),.111,.109),((s*.45,0,1.304),.108,.103),
      ((s*.51,0,1.307),.098,.095),((s*.56,0,1.310),.092,.087),
      ((s*.597,0,1.313),.084,.076),((s*.615,0,1.315),.069,.062),
      ((s*.628,0,1.316),.064,.057)],'pink',sides=32,axis='X',cap=False,ripple=.027)
    subd(sleeve);sleeve['region']=side+'Arm'
    sol=sleeve.modifiers.new('Sleeve fabric','SOLIDIFY');sol.thickness=.002;apply(sleeve,sol)
    cuff=loft('NovaOutfit '+side+' cuff',[
        ((s*.61,0,1.315),.070,.063),((s*.62,0,1.316),.071,.064),
        ((s*.649,0,1.318),.059,.052),((s*.657,0,1.318),.055,.048)],'cream',side+'LowerArm',sides=32,axis='X',cap=False)
    subd(cuff)
    for k in range(7):
        trim_ring(side+' cuff knit',(s*(.618+k*.005),0,1.317),.067-k*.0015,.061-k*.0014,.001,'white',side+'LowerArm',plane='X',n=24)
    # White lace inset over the front of each sleeve.
    vv=[];ff=[]
    for k in range(9):
        x=.245+k*.041
        yy=-.099+.019*((x-.42)/.22)**2
        for z in [1.274,1.340]: vv.append((s*x,yy-.004,z))
    for k in range(8):ff.append((k*2,k*2+1,k*2+3,k*2+2))
    panel=mesh(side+' sleeve lace inset',vv,ff,'panel');panel['region']=side+'Arm'
    for k in range(6):
        xa=.265+k*.047;xb=xa+.047
        for flip in [0,1]:
            za,zb=(1.277,1.337) if flip==0 else (1.337,1.277)
            pts=bezier_points((s*xa,-.106,za),(s*(xa+.015),-.111,(za*2+zb)/3),(s*(xb-.015),-.111,(za+zb*2)/3),(s*xb,-.106,zb),7)
            ob=ribbon(side+' sleeve X lace',pts,.009,'rose',side+('UpperArm' if xa<.40 else 'LowerArm'),axis=(1,0,0))
            ob['region']=side+'Arm'
        for z in [1.277,1.337]:
            ob=ellipsoid(side+' sleeve eyelet',(s*xa,-.104,z),(.005,.002,.005),'rose',side+'UpperArm',12,8);ob['region']=side+'Arm'
    bow(side+' sleeve bow',(s*.574,-.103,1.31),.034,side+'LowerArm')

# Articulated hands with individually weighted three-segment fingers.
FINGER_BONES=[]
for s,side in [(-1,'Right'),(1,'Left')]:
    palm=loft('NovaBody '+side+' palm',[
      ((s*.652,0,1.318),.024,.023),((s*.675,-.002,1.318),.026,.020),
      ((s*.706,-.003,1.318),.032,.018),((s*.736,-.003,1.318),.031,.016),
      ((s*.743,-.003,1.318),.026,.014)],'skin',side+'Hand',axis='X',sides=20)
    subd(palm)
    fingers=[('Index',-.025,.076),('Middle',-.007,.084),('Ring',.011,.077),('Little',.028,.059)]
    for name,y,length in fingers:
        start=Vector((s*.731,y,1.318));end=Vector((s*(.731+length),y,1.315))
        p1=start.lerp(end,.40);p2=start.lerp(end,.72)
        bn=[side+name+'Proximal',side+name+'Intermediate',side+name+'Distal']
        FINGER_BONES.extend([(bn[0],start,p1,side+'Hand'),(bn[1],p1,p2,bn[0]),(bn[2],p2,end,bn[1])])
        pts=[start.lerp(end,i/9) for i in range(10)]
        rad=[.009,.0095,.009,.0085,.0086,.008,.0075,.007,.006,.0015]
        if name=='Little':rad=[v*.82 for v in rad]
        finger=tube('NovaBody '+side+' '+name,pts,rad,'skin',bn[0],10)
        finger['finger_chain']=json.dumps(bn);finger['finger_range']=json.dumps([.731,.731+length]);finger['side_sign']=s
        nail=ellipsoid(side+' '+name+' nail',(s*(.731+length*.82),y,1.322),(.012,.006,.0013),'panel',bn[2],12,8)
    start=Vector((s*.688,-.020,1.311));p1=Vector((s*.706,-.041,1.300));p2=Vector((s*.731,-.052,1.298));end=Vector((s*.752,-.054,1.298))
    bn=[side+'ThumbProximal',side+'ThumbIntermediate',side+'ThumbDistal']
    FINGER_BONES.extend([(bn[0],start,p1,side+'Hand'),(bn[1],p1,p2,bn[0]),(bn[2],p2,end,bn[1])])
    for k,(a,b) in enumerate([(start,p1),(p1,p2),(p2,end)]):
        finger=tube('NovaBody '+side+' thumb '+str(k),[a,a.lerp(b,.4),a.lerp(b,.8),b],[.010,.010,.008,.006 if k<2 else .002],'skin',bn[k],12)

# Long legs and fine white thigh-high stockings.
LEG_RINGS=[(.095,.030,.029,.012),(.15,.031,.029,.010),(.23,.034,.034,.010),(.32,.045,.045,.015),(.40,.047,.046,.012),(.46,.040,.039,-.002),(.50,.042,.040,-.008),(.56,.049,.046,-.005),(.64,.060,.056,0),(.71,.067,.061,0),(.77,.072,.065,.004),(.84,.076,.070,.006),(.91,.073,.072,.005)]
for s,side in [(-1,'Right'),(1,'Left')]:
    x=s*.093
    leg=loft('NovaBody '+side+' leg',[((x,y,z),rx,ry) for z,rx,ry,y in LEG_RINGS],'skin',sides=28)
    subd(leg);leg['region']=side+'Leg'
    stocking=loft('NovaOutfit '+side+' stocking',[((x,y,z),rx+.001,ry+.001) for z,rx,ry,y in LEG_RINGS if z<=.71],'cream',sides=28,cap=False)
    subd(stocking);stocking['region']=side+'Leg'
    trim_ring(side+' stocking pink rim',(x,0,.713),.067,.061,.0032,'rose',side+'UpperLeg',n=40)
    trim_ring(side+' stocking soft band',(x,0,.699),.0655,.060,.006,'white',side+'UpperLeg',n=40)
    ribbon(side+' garter strap',[(x,-.082,.79),(x,-.070,.75),(x,-.065,.716)],.008,'rose',side+'UpperLeg')
    bow(side+' stocking bow',(x,-.067,.708),.024,side+'UpperLeg')
    # Shoe sole: rounded footprint and a distinct welt.
    outline=[]
    for j in range(48):
        t=2*pi*j/48
        # Capsule-like footprint, longer in front of the ankle.
        yy=-.036+.121*sin(t)
        xx=.054*cos(t)*(1+.06*(-sin(t)))
        outline.append((xx,yy))
    vv=[];ff=[]
    for z,scale in [(.022,.88),(.027,1),(.058,1),(.064,.94)]:
        for xx,yy in outline:vv.append((x+xx*scale,yy*scale,z))
    for k in range(3):
        for j in range(48):a=k*48+j;b=k*48+(j+1)%48;ff.append((a,b,b+48,a+48))
    ff.extend([tuple(range(47,-1,-1)),tuple(range(144,192))])
    sole=mesh(side+' sneaker rubber sole',vv,ff,'sole',side+'Foot');subd(sole)
    for z in [.034,.054]:
        tube(side+' sole piping',[(x+xx,yy,z) for xx,yy in outline+[outline[0]]],.0013,'rose',side+'Foot',6)
    upper=loft(side+' sneaker upper',[
      ((x,.080,.085),.025,.025),((x,.060,.096),.045,.045),
      ((x,.025,.105),.050,.052),((x,-.03,.100),.053,.047),
      ((x,-.085,.086),.056,.034),((x,-.135,.078),.045,.027),
      ((x,-.157,.074),.018,.016)],'pink',side+'Foot',sides=28,axis='Y')
    subd(upper)
    ankle=loft(side+' high top collar',[
      ((x,.008,.10),.044,.052),((x,.008,.13),.045,.048),
      ((x,.010,.18),.042,.039),((x,.010,.21),.040,.035)],'pink',side+'Foot',sides=28,cap=False)
    subd(ankle)
    trim_ring(side+' padded high top',(x,.010,.208),.041,.036,.005,'rose',side+'Foot',n=32)
    # Cream toe cap follows shoe curvature.
    cap=loft(side+' white toe cap',[
      ((x,-.087,.085),.057,.035),((x,-.112,.080),.054,.031),
      ((x,-.138,.077),.043,.027),((x,-.157,.074),.019,.017)],'white',side+'Foot',sides=24,axis='Y')
    subd(cap)
    tongue=ellipsoid(side+' sneaker tongue',(x,-.042,.162),(.026,.008,.062),'rose',side+'Foot',20,12)
    heart(side+' tongue heart',(x,-.052,.195),.011,'cream',side+'Foot')
    for j in range(5):
        z=.105+j*.016;y=-.090+j*.009
        for flip in [-1,1]:
            pts=[(x-flip*.023,y-.002,z),(x,y-.007,z+.006),(x+flip*.023,y+.006,z+.016)]
            tube(side+' sneaker lace',pts,.0019,'white',side+'Foot',8)
        for sx in [-1,1]:
            ellipsoid(side+' sneaker eyelet',(x+sx*.025,y,z),(.0032,.0018,.0032),'cream',side+'Foot',10,8)
    bow(side+' sneaker lace bow',(x,-.058,.177),.015,side+'Foot')
    # Side paw patch, with exactly four small toe beans and a central pad.
    xx=x+s*.045
    ellipsoid(side+' paw pad',(xx,.013,.145),(.0023,.012,.010),'white',side+'Foot',16,10)
    for j in range(4):
        yy=.013+(j-1.5)*.009;zz=.16+.004*sin((j+.5)*pi/4)
        ellipsoid(side+' paw toe '+str(j+1),(xx+s*.0005,yy,zz),(.0026,.004,.0048),'white',side+'Foot',12,8)

# White cat-shaped kangaroo pocket. Its silhouette has two true triangular ears.
cx=0;cy=-.131;cz=.954
outline=[(-.077,-.032),(-.081,.015),(-.061,.036),(-.052,.068),(-.027,.045),(0,.05),(.027,.045),(.052,.068),(.061,.036),(.081,.015),(.077,-.032),(.048,-.043),(-.048,-.043)]
vv=[(cx,cy-.011,cz)]
for x,z in outline:vv.append((x,cy,cz+z))
ff=[(0,j+1,(j+1)%len(outline)+1) for j in range(len(outline))]
pocket=mesh('Cat pocket',vv,ff,'white','Spine')
sol=pocket.modifiers.new('Pocket lining','SOLIDIFY');sol.thickness=.004;apply(pocket,sol)
be=pocket.modifiers.new('Soft pocket seams','BEVEL');be.width=.006;be.segments=3;apply(pocket,be)
for x in [-.034,.034]:
    ellipsoid('Pocket embroidered eye',(x,-.148,.959),(.0034,.0015,.004),'ink','Spine',12,8)
    ellipsoid('Pocket blush',(x*1.42,-.145,.945),(.008,.0016,.0038),'blush','Spine',16,8)
ellipsoid('Pocket tiny nose',(0,-.149,.949),(.003,.0016,.002),'rose','Spine',12,8)
for s in [-1,1]:
    curve('Pocket smile',[(0,-.15,.948),(s*.001,-.15,.94),(s*.007,-.15,.94),(s*.010,-.15,.945)],.001,'ink','Spine',8)
    mesh('Pocket pink inner ear',[(s*.049,-.136,1.013),(s*.057,-.135,.991),(s*.034,-.135,.998)],[(0,1,2)],'panel','Spine')

# Draw cords and soft pom-poms at chest height.
for s in [-1,1]:
    curve('Hoodie draw cord',[(s*.062,-.108,1.29),(s*.064,-.150,1.25),(s*.060,-.151,1.17),(s*.067,-.149,1.13)],.0026,'cream','Chest',18)
    ellipsoid('Hoodie pom-pom',(s*.067,-.151,1.125),(.015,.014,.016),'white','Chest',20,12)

# Lowered hood with a cat-face back and sewn ear corners.
hood=loft('Lowered cat hood',[
 ((0,.143,1.145),.018,.013),((0,.152,1.17),.069,.032),
 ((0,.158,1.22),.123,.039),((0,.157,1.29),.143,.043),
 ((0,.142,1.34),.135,.036),((0,.117,1.36),.113,.020)],'pink','UpperChest',sides=40)
subd(hood)
pts=bezier_points((-.130,.155,1.34),(-.07,.205,1.36),(.07,.205,1.36),(.130,.155,1.34),24)
tube('Hood cream lining',pts,.010,'cream','UpperChest',8)
for s in [-1,1]:
    vv=[(s*.085,.15,1.32),(s*.144,.15,1.325),(s*.135,.16,1.397), (s*.11,.182,1.34)]
    hood_ear=mesh('Hood sewn cat ear',vv,[(0,1,3),(1,2,3),(2,0,3),(0,2,1)],'pink','UpperChest');subd(hood_ear,2)
    ellipsoid('Hood cat eye',(s*.043,.201,1.277),(.005,.002,.006),'ink','UpperChest',14,8)
    for j in [-1,1]:
        tube('Hood cat whisker',[(s*.071,.198,1.263+j*.007),(s*.09,.194,1.26+j*.010)],.0014,'ink','UpperChest',6)
    curve('Hood cat mouth',[(0,.203,1.264),(s*.001,.204,1.25),(s*.009,.203,1.25),(s*.014,.203,1.259)],.0012,'ink','UpperChest',8)
ellipsoid('Hood nose',(0,.204,1.268),(.004,.002,.0028),'rose','UpperChest',12,8)
bow('Large back bow',(0,.134,1.055),.107,'Spine',back=True)

# Choker and heart charm match the current selected reference.
choker=loft('Pink choker',[((0,0,1.378),.046,.043),((0,0,1.395),.046,.043)],'rose','Neck',sides=36,cap=False)
heart('Choker gold heart',(0,-.056,1.362),.012,'gold','Neck')

# Tail centerline: graceful, full, tapered and explicitly weighted to a chain.
TAIL_PATH=[(0,.075,.86),(0,.16,.805),(.065,.23,.74),(.17,.255,.685),(.28,.23,.69),(.35,.19,.765),(.35,.165,.855),(.315,.16,.9)]
TAIL_POINTS=[]
for k in range(len(TAIL_PATH)-1):
    a=Vector(TAIL_PATH[max(0,k-1)]);b=Vector(TAIL_PATH[k]);c=Vector(TAIL_PATH[k+1]);d=Vector(TAIL_PATH[min(len(TAIL_PATH)-1,k+2)])
    for j in range(5):
        t=j/5
        p=.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t)
        TAIL_POINTS.append(tuple(p))
TAIL_POINTS.append(TAIL_PATH[-1])
radii=[(.027+.014*sin(pi*i/(len(TAIL_POINTS)-1)))*min(1,((len(TAIL_POINTS)-i)/6)**.8) for i in range(len(TAIL_POINTS))]
tail=tube('NovaTail',TAIL_POINTS,radii,'hair',sides=14);tail['region']='tail';subd(tail,1)
bow('Tail pink bow',(.35,.135,.803),.040,'Tail06')
heart('Tail gold heart',(.35,.124,.772),.010,'gold','Tail06')

if not opt.body_only:
    from nova_head import create_head
    before=set(bpy.data.objects)
    head_objs=create_head(M)
    for ob in head_objs:
        if ob not in OBJECTS:OBJECTS.append(ob)

# Humanoid skeleton in a true T-pose. Deform bones only; no generated leaf bones.
arm_data=bpy.data.armatures.new('Nova humanoid skeleton')
rig=bpy.data.objects.new('Nova',arm_data);bpy.context.collection.objects.link(rig)
rig.show_in_front=True
bpy.context.view_layer.objects.active=rig;rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
def bone(name,a,b,parent=None):
    eb=arm_data.edit_bones.new(name);eb.head=a;eb.tail=b
    if parent:eb.parent=arm_data.edit_bones[parent]
    return eb
bone('Hips',(0,0,.84),(0,0,.98))
bone('Spine',(0,0,.98),(0,0,1.12),'Hips')
bone('Chest',(0,0,1.12),(0,0,1.24),'Spine')
bone('UpperChest',(0,0,1.24),(0,0,1.33),'Chest')
bone('Neck',(0,0,1.33),(0,0,1.42),'UpperChest')
bone('Head',(0,0,1.42),(0,0,1.67),'Neck')
bone('LeftEye',(.055,-.099,1.516),(.055,-.136,1.516),'Head')
bone('RightEye',(-.055,-.099,1.516),(-.055,-.136,1.516),'Head')
bone('EarLeft',(.093,.005,1.655),(.13,.005,1.82),'Head')
bone('EarRight',(-.093,.005,1.655),(-.13,.005,1.82),'Head')
for s,side in [(-1,'Right'),(1,'Left')]:
    bone(side+'Shoulder',(s*.02,0,1.32),(s*.175,0,1.318),'UpperChest')
    bone(side+'UpperArm',(s*.175,0,1.318),(s*.44,0,1.318),side+'Shoulder')
    bone(side+'LowerArm',(s*.44,0,1.318),(s*.655,0,1.318),side+'UpperArm')
    bone(side+'Hand',(s*.655,0,1.318),(s*.74,0,1.318),side+'LowerArm')
    bone(side+'UpperLeg',(s*.093,0,.88),(s*.093,-.008,.49),'Hips')
    bone(side+'LowerLeg',(s*.093,-.008,.49),(s*.093,.01,.15),side+'UpperLeg')
    bone(side+'Foot',(s*.093,.01,.15),(s*.093,-.092,.055),side+'LowerLeg')
    bone(side+'Toes',(s*.093,-.092,.055),(s*.093,-.15,.055),side+'Foot')
for bn,a,b,pa in FINGER_BONES:bone(bn,a,b,pa)
for i in range(len(TAIL_PATH)-1):bone('Tail%02d'%(i+1),TAIL_PATH[i],TAIL_PATH[i+1],'Hips' if i==0 else 'Tail%02d'%i)
bpy.ops.object.mode_set(mode='OBJECT')

def smoothstep(a,b,v):
    t=max(0,min(1,(v-a)/(b-a)));return t*t*(3-2*t)
def weights_for(ob,co):
    reg=ob.get('region');x,y,z=co
    if 'finger_chain' in ob:
        names=json.loads(ob['finger_chain']);a,b=json.loads(ob['finger_range']);t=(abs(x)-a)/(b-a)
        if t<.36:return {names[0]:1}
        if t<.46:
            w=smoothstep(.36,.46,t);return {names[0]:1-w,names[1]:w}
        if t<.67:return {names[1]:1}
        w=smoothstep(.67,.78,t);return {names[1]:1-w,names[2]:w}
    if reg in ('torso','hoodie'):
        if reg=='hoodie' and z<.94:
            follow=(1-smoothstep(.80,.94,z))*.62
            side=smoothstep(-.055,.055,x)
            return {'Hips':1-follow,'LeftUpperLeg':follow*side,'RightUpperLeg':follow*(1-side)}
        if z<.96:return {'Hips':1}
        if z<1.07:
            t=smoothstep(.96,1.07,z);return {'Hips':1-t,'Spine':t}
        if z<1.19:
            t=smoothstep(1.10,1.19,z);return {'Spine':1-t,'Chest':t}
        if z<1.30:
            t=smoothstep(1.22,1.30,z);return {'Chest':1-t,'UpperChest':t}
        t=smoothstep(1.32,1.38,z);return {'UpperChest':1-t,'Neck':t}
    if reg and reg.endswith('Arm'):
        side=reg[:-3];v=abs(x)
        if v<.23:
            t=smoothstep(.16,.23,v);return {'UpperChest':1-t,side+'UpperArm':t}
        if v<.39:return {side+'UpperArm':1}
        if v<.49:
            t=smoothstep(.39,.49,v);return {side+'UpperArm':1-t,side+'LowerArm':t}
        if v<.62:return {side+'LowerArm':1}
        t=smoothstep(.63,.67,v);return {side+'LowerArm':1-t,side+'Hand':t}
    if reg and reg.endswith('Leg'):
        side=reg[:-3]
        if z>.55:return {side+'UpperLeg':1}
        if z>.43:
            t=smoothstep(.43,.55,z);return {side+'UpperLeg':t,side+'LowerLeg':1-t}
        t=smoothstep(.13,.21,z);return {side+'LowerLeg':t,side+'Foot':1-t}
    if reg=='tail':
        p=Vector(co);best=None
        for i in range(len(TAIL_PATH)-1):
            a=Vector(TAIL_PATH[i]);b=Vector(TAIL_PATH[i+1]);d=b-a
            t=max(0,min(1,(p-a).dot(d)/d.length_squared));dist=(p-(a+t*d)).length_squared
            if best is None or dist<best[0]:best=(dist,i,t)
        _,i,t=best
        if t>.75 and i<len(TAIL_PATH)-2:
            w=smoothstep(.75,1,t)*.5;return {'Tail%02d'%(i+1):1-w,'Tail%02d'%(i+2):w}
        if t<.25 and i>0:
            w=(1-smoothstep(0,.25,t))*.5;return {'Tail%02d'%(i+1):1-w,'Tail%02d'%i:w}
        return {'Tail%02d'%(i+1):1}
    return {ob.get('bone','Head'):1}

for ob in OBJECTS:
    if ob.type!='MESH':continue
    # Assign world-coordinate deforms before combining. Some head detail vertices
    # intentionally already have eye or ear groups; honor those assignments.
    for v in ob.data.vertices:
        if v.groups:continue
        for name,w in weights_for(ob,ob.matrix_world@v.co).items():
            if w<.00001:continue
            vg=ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
            vg.add([v.index],w,'REPLACE')
    ob.parent=rig
    mod=ob.modifiers.new('Nova skinning','ARMATURE');mod.object=rig

# Merge static-detail meshes into sensible skinned batches without losing face keys.
groups={}
for ob in OBJECTS:
    if ob.type!='MESH' or ob.data.shape_keys:continue
    if ob.name.startswith('NovaBody'): key='NovaBody'
    elif ob.name.startswith('NovaTail') or ob.get('region')=='tail':key='NovaTail'
    elif any(k in ob.name.lower() for k in ['hair','bang','bob','ear tuft','cat ear','ear inner']) and ob.get('bone') in ['Head','EarLeft','EarRight']:key='NovaHair'
    elif ob.get('bone') in ['Head','LeftEye','RightEye','EarLeft','EarRight']:key='NovaHeadDetails'
    else:key='NovaOutfit'
    groups.setdefault(key,[]).append(ob)
for name,obs in groups.items():
    if not obs:continue
    bpy.ops.object.select_all(action='DESELECT')
    for ob in obs:ob.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]
    bpy.ops.object.join();ob=bpy.context.object;ob.name=name

meshes=[o for o in rig.children if o.type=='MESH']
# Keep the game asset within a practical PC avatar polygon budget. The complete
# reproducible control surfaces remain in the generator, rather than shipping a
# very dense subdivision result into a realtime avatar.
for ob in meshes:
    ratio={'NovaOutfit':.30,'NovaBody':.75,'NovaTail':.60}.get(ob.name)
    if ratio:
        mod=ob.modifiers.new('Realtime topology reduction','DECIMATE');mod.ratio=ratio
        apply(ob,mod)
# Make every mesh inspectable in UV editors. The appearance uses material colors;
# a UV layout is included for future hand-painted texture work.
for ob in meshes:
    # Joined outfit pieces contain primitive UVs plus initially unwrapped lofts.
    # Re-unwrap the whole outfit so the latter do not retain zero-area UVs.
    if not ob.data.uv_layers or ob.name=='NovaOutfit':
        bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
        bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=1.15192,island_margin=.015)
        bpy.ops.object.mode_set(mode='OBJECT')
    # Recalculate outward normals after mirrored sections and rings.
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.normals_make_consistent(inside=False);bpy.ops.object.mode_set(mode='OBJECT')

# Evidence and machine-readable project contract.
stats={'character':'Nova','variant':'Short-haired cat hoodie','units':'meters','blender_version':bpy.app.version_string,
       'bind_pose':'T-pose, Blender +Z up / -Y forward; FBX -Z forward / +Y up',
       'unity_editor_tested':False,'vrchat_upload_tested':False,'materials':[], 'meshes':[], 'bones':[]}
for k,m in M.items():stats['materials'].append({'name':m.name,'srgb_hex':'#'+PALETTE[k]})
for b in arm_data.bones:stats['bones'].append({'name':b.name,'parent':b.parent.name if b.parent else None,'head':list(b.head_local),'tail':list(b.tail_local)})
for ob in meshes:
    ob.data.calc_loop_triangles()
    unweighted=sum(1 for v in ob.data.vertices if sum(g.weight for g in v.groups)<.99)
    stats['meshes'].append({'name':ob.name,'vertices':len(ob.data.vertices),'triangles':len(ob.data.loop_triangles),'materials':[m.name for m in ob.data.materials],'shape_keys':[k.name for k in ob.data.shape_keys.key_blocks] if ob.data.shape_keys else [],'unweighted_vertices':unweighted})
stats['triangles']=sum(m['triangles'] for m in stats['meshes'])
stats['vertices']=sum(m['vertices'] for m in stats['meshes'])
stats['bone_count']=len(arm_data.bones)
for p in ['Blender','Previews','Documentation','Unity/NovaAvatar/Assets/Nova/Models']:(ROOT/p).mkdir(parents=True,exist_ok=True)
(ROOT/'Documentation/mesh_manifest.json').write_text(json.dumps(stats,indent=2))

# Export before presentation posing. Create a single atlas-material skinned mesh
# as a temporary export copy; retain semantic editable parts in the .blend.
if not opt.body_only:
    atlas_path=ROOT/'Unity/NovaAvatar/Assets/Nova/Textures/Nova_Palette.png'
    atlas_path.parent.mkdir(parents=True,exist_ok=True)
    # Write exact sRGB bytes directly, so generated-image color transforms cannot
    # silently change the intended outfit colors.
    palette_keys=list(PALETTE)
    colors=[bytes.fromhex(PALETTE[k]) for k in palette_keys]
    while len(colors)<16:colors.append(bytes.fromhex('FFFFFF'))
    raw=bytearray()
    for yy in range(256):
        raw.append(0)
        row=3-yy//64
        for xx in range(256):raw.extend(colors[row*4+xx//64])
    def chunk(tag,data):return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    atlas_path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',256,256,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(bytes(raw),9))+chunk(b'IEND',b''))
    atlas=bpy.data.images.load(str(atlas_path),check_existing=True)
    atlas.colorspace_settings.name='sRGB'
    atlas_mat=bpy.data.materials.new('Nova_ToonAtlas');atlas_mat.use_nodes=True
    tex=atlas_mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=atlas;tex.interpolation='Closest'
    atlas_mat.node_tree.links.new(tex.outputs['Color'],atlas_mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    atlas_mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.48
    copies=[];old_face=None
    for source in meshes:
        if source.name=='NovaFace':old_face=source;source.name='NovaFace_Editable'
        ob=source.copy();ob.data=source.data.copy();bpy.context.collection.objects.link(ob);copies.append(ob)
        # The game copy gets non-degenerate UV islands even on sewn backs,
        # caps and tiny decoration surfaces. Keep the source part UVs editable.
        bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
        bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=1.15192,island_margin=.012)
        bpy.ops.object.mode_set(mode='OBJECT')
        uv=ob.data.uv_layers.active
        if uv is None:uv=ob.data.uv_layers.new(name='UVMap')
        for poly in ob.data.polygons:
            material_name=ob.data.materials[poly.material_index].name
            key=material_name.removeprefix('Nova_')
            idx=palette_keys.index(key) if key in palette_keys else 0
            col,row=idx%4,idx//4
            for li in poly.loop_indices:
                p=uv.data[li].uv.copy()
                uv.data[li].uv=((col+.08+.84*(p.x%1))/4,(row+.08+.84*(p.y%1))/4)
            poly.material_index=0
        ob.data.materials.clear();ob.data.materials.append(atlas_mat)
    bpy.ops.object.select_all(action='DESELECT')
    for ob in copies:ob.select_set(True)
    face_copy=next(o for o in copies if o.data.shape_keys)
    bpy.context.view_layer.objects.active=face_copy
    bpy.ops.object.join();export_mesh=bpy.context.object;export_mesh.name='NovaFace'
    # After join, deduplicate matching material slots into exactly one draw slot.
    for poly in export_mesh.data.polygons:poly.material_index=0
    export_mesh.data.materials.clear();export_mesh.data.materials.append(atlas_mat)
    bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);export_mesh.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.export_scene.fbx(filepath=str(ROOT/'Unity/NovaAvatar/Assets/Nova/Models/Nova.fbx'),use_selection=True,
        object_types={'ARMATURE','MESH'},axis_forward='-Z',axis_up='Y',global_scale=1.0,
        apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',use_mesh_modifiers=False,
        add_leaf_bones=False,use_armature_deform_only=True,bake_anim=False,
        mesh_smooth_type='FACE',path_mode='COPY',embed_textures=True,use_custom_props=False)
    bpy.ops.export_scene.gltf(filepath=str(ROOT/'Blender/Nova.glb'),export_format='GLB',
        use_selection=True,export_animations=False,export_yup=True,export_skins=True,export_morph=True)
    export_mesh.data.calc_loop_triangles()
    stats['unity_export']={'skinned_meshes':1,'material_slots':1,'material':'Nova_ToonAtlas','texture':'Nova_Palette.png','triangles':len(export_mesh.data.loop_triangles),'vertices':len(export_mesh.data.vertices),'face_mesh':'NovaFace','shape_keys':[k.name for k in export_mesh.data.shape_keys.key_blocks]}
    (ROOT/'Documentation/mesh_manifest.json').write_text(json.dumps(stats,indent=2))
    bpy.data.objects.remove(export_mesh,do_unlink=True)
    if old_face:old_face.name='NovaFace'
    # Export images are packed for Blender portability; the model source uses
    # material colors and therefore does not require an external texture path.
    atlas.pack()

# Presentation pose is stored in the Blender scene only. Exported humanoid bind is T.
for s,side in [(-1,'Right'),(1,'Left')]:
    pb=rig.pose.bones[side+'UpperArm'];pb.rotation_mode='XYZ';pb.rotation_euler[0]=s*math.radians(58)
    # Bone-local X aligns globally Z under auto bone roll; explicitly set by
    # converting a desired world rotation to local bone coordinates below.
    from mathutils import Matrix
    rotation=Matrix.Rotation(s*math.radians(58),4,'Y')
    basis=arm_data.bones[side+'UpperArm'].matrix_local.to_3x3()
    pb.rotation_mode='QUATERNION';pb.rotation_quaternion=(basis.inverted()@rotation.to_3x3()@basis).to_quaternion()

# A neutral pastel studio for actual geometry review.
studio=bpy.data.collections.new('Studio — render only');scene.collection.children.link(studio)
def to_studio(ob):
    for col in list(ob.users_collection):col.objects.unlink(ob)
    studio.objects.link(ob)
bpy.ops.mesh.primitive_plane_add(size=2000,location=(0,0,.016))
ground=bpy.context.object;ground.name='Studio ground';to_studio(ground)
floor=material('Studio_floor','F3E6EE',.75);ground.data.materials.append(floor)
world=bpy.data.worlds.new('Pastel studio') if not scene.world else scene.world
scene.world=world;world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.36,.32,.40,1);world.node_tree.nodes['Background'].inputs[1].default_value=.55
def area(name,loc,power,color,size):
    data=bpy.data.lights.new(name,'AREA');data.energy=power;data.color=color;data.shape='DISK';data.size=size
    ob=bpy.data.objects.new(name,data);studio.objects.link(ob);ob.location=loc
    ob.rotation_euler=(Vector((0,0,1))-ob.location).to_track_quat('-Z','Y').to_euler()
area('Softbox key',(-3,-4,5),500,(1,.85,.88),4)
area('Softbox fill',(3,-2,3),350,(.82,.9,1),3)
area('Softbox rim',(1,3,4),600,(1,.75,.9),2.5)
cam_data=bpy.data.cameras.new('Review Camera');camera=bpy.data.objects.new('Review Camera',cam_data);studio.objects.link(camera);scene.camera=camera
camera.data.type='ORTHO';camera.data.ortho_scale=2.08;camera.data.clip_end=5000
def view(pos,target=(0,0,.95),scale=2.08):
    camera.location=pos;camera.rotation_euler=(Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler();camera.data.ortho_scale=scale
view((2.65,-6,2.35))
scene.render.film_transparent=False
bpy.context.view_layer.objects.active=rig
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True)
scene['Nova notes']='Editable original model. FBX is rest T-pose. Unity/VRChat native import and upload require validation in the supported Editor.'
scene['Reference']='User supplied cat hoodie outfit sheet; short hair requested explicitly.'
scene['Export stats']=json.dumps({'triangles':stats['triangles'],'vertices':stats['vertices'],'bones':stats['bone_count']})
# Save a useful studio opening view in interactive Blender.
for screen in bpy.data.screens:
    for ar in screen.areas:
        if ar.type=='VIEW_3D':
            ar.spaces.active.region_3d.view_distance=2.6
            ar.spaces.active.region_3d.view_location=Vector((0,0,.95))
            ar.spaces.active.region_3d.view_perspective='CAMERA'
            ar.spaces.active.shading.type='MATERIAL'
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Blender/Nova.blend'),compress=True)

if opt.render:
    for name,pos,target,scale in [
      ('Nova_ThreeQuarter',(2.65,-6,2.25),(0,0,.96),2.08),
      ('Nova_Front',(0,-6,1.0),(0,0,.96),2.08),
      ('Nova_Back',(0,6,1.0),(0,0,.96),2.08),
      ('Nova_Side',(6,0,1.0),(0,0,.96),2.08),
      ('Nova_Portrait',(1,-4,1.72),(0,0,1.54),.73)]:
        view(pos,target,scale);scene.render.filepath=str(ROOT/'Previews'/f'{name}.png');bpy.ops.render.render(write_still=True)
        if opt.single_view:break
print('NOVA_BUILD_COMPLETE '+json.dumps({'triangles':stats['triangles'],'vertices':stats['vertices'],'bone_count':stats['bone_count']}))
