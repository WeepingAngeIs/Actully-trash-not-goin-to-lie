"""Silver Slug Homeworld: deterministic, editable Blender blockout.

Run from any directory with Blender 4.3+: blender -b --python build_world.py
Optional arguments after --: --preview | --render-final | --no-render
No add-ons, network, Unity or VRChat SDK required. All outputs stay here.
"""
import bpy
import math
import random
import json
import sys
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / 'assets' / 'polyhaven'
RENDERS = ROOT / 'renders'
CHECKS = ROOT / 'checks'
for folder in (RENDERS, CHECKS):
    folder.mkdir(parents=True, exist_ok=True)
random.seed(8183)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = 'Silver Slug | Rootwater Sanctuary'
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
scene.unit_settings.length_unit = 'METERS'
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 128
scene.cycles.use_denoising = False  # This executor's Blender build has no OpenImageDenoise.
scene.cycles.max_bounces = 7
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 4
scene.cycles.transmission_bounces = 4
scene.cycles.volume_bounces = 1
scene.render.threads_mode = 'FIXED'
scene.render.threads = 8
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.film_transparent = False
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = -0.35
scene.render.fps = 24
scene.frame_end = 120
scene.frame_set(1)

def collection(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c

COL = {k: collection(n) for k,n in [
    ('controls','00_README_AND_CONTROLS'),
    ('tree','01_GIANT_TREE'),
    ('roots','02_SHELTER_ARCHES'),
    ('ground','03_NEST_FLOOR_AND_PATHS'),
    ('beds','04_LEAF_BEDS'),
    ('slime','05_SILVER_SLIME'),
    ('plants','06_DAMP_JUNGLE'),
    ('water','07_SWAMP_OCEAN'),
    ('rain','08_RAIN_AND_RIPPLES'),
    ('fog','09_MIST'),
    ('lights','10_LIGHTING_TOGGLE'),
    ('cameras','11_CAMERAS'),
    ('scan','12_CC0_ROOT_DETAILS'),
    ('guides','90_LAYOUT_GUIDES_NOT_RENDERED'),
]}
COL['guides'].hide_render = True

def link_obj(o,c):
    for old in list(o.users_collection):
        old.objects.unlink(o)
    c.objects.link(o)
    return o

def mesh_obj(name,verts,faces,mat,col,uv_xy=False):
    me=bpy.data.meshes.new(name+' | mesh')
    me.from_pydata(verts,[],faces)
    me.update()
    ob=bpy.data.objects.new(name,me)
    col.objects.link(ob)
    if mat:
        me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth=True
    if uv_xy:
        uv=me.uv_layers.new(name='World_meters_2p3')
        for p in me.polygons:
            for li in p.loop_indices:
                v=me.vertices[me.loops[li].vertex_index].co
                uv.data[li].uv=(v.x/2.3,v.y/2.3)
    return ob

def principled(name,color,rough=.4,metal=0.0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.diffuse_color=(*color,1)
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    return m,bs

def noise_bump(mat,scale,strength,distance):
    nt=mat.node_tree
    no=nt.nodes.new('ShaderNodeTexNoise')
    no.inputs['Scale'].default_value=scale
    no.inputs['Detail'].default_value=3
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=strength
    bump.inputs['Distance'].default_value=distance
    nt.links.new(no.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'],nt.nodes.get('Principled BSDF').inputs['Normal'])
    return no,bump

bark,bs=principled('BARK | rain-dark fluted wood',(.055,.084,.077),.34)
bs.inputs['Coat Weight'].default_value=.35
nt=bark.node_tree
tex=nt.nodes.new('ShaderNodeTexCoord')
mapping=nt.nodes.new('ShaderNodeVectorMath');mapping.operation='MULTIPLY'
mapping.inputs[1].default_value=(5.5,5.5,.7)
nt.links.new(tex.outputs['Object'],mapping.inputs[0])
noise=nt.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=2.6;noise.inputs['Detail'].default_value=4
nt.links.new(mapping.outputs[0],noise.inputs['Vector'])
ramp=nt.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position=.22;ramp.color_ramp.elements[0].color=(.012,.027,.024,1)
ramp.color_ramp.elements[1].position=.79;ramp.color_ramp.elements[1].color=(.14,.18,.13,1)
nt.links.new(noise.outputs['Fac'],ramp.inputs[0]);nt.links.new(ramp.outputs[0],bs.inputs['Base Color'])
bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.6;bump.inputs['Distance'].default_value=.12
nt.links.new(noise.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs[0],bs.inputs['Normal'])

moss,bs=principled('MOSS | soaked deep fern',(.038,.115,.052),.48)
noise_bump(moss,12,.48,.065)
stone,bs=principled('STONE | blue slate worn landings',(.13,.19,.20),.27)
bs.inputs['Coat Weight'].default_value=.38
noise_bump(stone,5,.4,.06)
slime,bs=principled('SLIME | thick pearl silver / cool reflections',(.55,.67,.74),.18,.65)
bs.inputs['Coat Weight'].default_value=.48
bs.inputs['Coat Roughness'].default_value=.09
bs.inputs['IOR'].default_value=1.39
bs.inputs['Transmission Weight'].default_value=.06
nt=slime.node_tree
layer=nt.nodes.new('ShaderNodeLayerWeight');layer.inputs['Blend'].default_value=.36
r=nt.nodes.new('ShaderNodeValToRGB')
r.color_ramp.elements[0].color=(.25,.42,.55,1)
r.color_ramp.elements[0].position=.12
r.color_ramp.elements[1].color=(.72,.79,.82,1)
r.color_ramp.elements[1].position=.83
nt.links.new(layer.outputs['Facing'],r.inputs['Fac']);nt.links.new(r.outputs['Color'],bs.inputs['Base Color'])
noise_bump(slime,2.1,.13,.035)

mud,bs=principled('CC0 MUD FOREST | wet 2.3m mapping',(.10,.13,.12),.34)
bs.inputs['Coat Weight'].default_value=.45
nt=mud.node_tree
tx={}
for kind in ('diff','rough','nor_gl'):
    p=ASSETS/('mud_forest_'+kind+'_1k.jpg')
    im=bpy.data.images.load(str(p),check_existing=True)
    if kind!='diff':im.colorspace_settings.name='Non-Color'
    node=nt.nodes.new('ShaderNodeTexImage');node.image=im;tx[kind]=node
mult=nt.nodes.new('ShaderNodeMixRGB');mult.blend_type='MULTIPLY';mult.inputs[0].default_value=1
mult.inputs[2].default_value=(.39,.51,.51,1)
nt.links.new(tx['diff'].outputs[0],mult.inputs[1]);nt.links.new(mult.outputs[0],bs.inputs['Base Color'])
mul=nt.nodes.new('ShaderNodeMath');mul.operation='MULTIPLY';mul.inputs[1].default_value=.53
nt.links.new(tx['rough'].outputs[0],mul.inputs[0]);nt.links.new(mul.outputs[0],bs.inputs['Roughness'])
nm=nt.nodes.new('ShaderNodeNormalMap');nm.inputs['Strength'].default_value=.55
nt.links.new(tx['nor_gl'].outputs[0],nm.inputs['Color']);nt.links.new(nm.outputs[0],bs.inputs['Normal'])

leafmats=[]
for i,c in enumerate([(.025,.105,.064),(.045,.16,.082),(.025,.115,.12),(.07,.19,.09)]):
    m,b=principled('LEAF | wet jade '+str(i+1),c,.3)
    b.inputs['Coat Weight'].default_value=.5
    b.inputs['Coat Roughness'].default_value=.15
    b.inputs['Subsurface Weight'].default_value=.035
    noise_bump(m,24,.15,.014)
    leafmats.append(m)
vein,bs=principled('LEAF VEINS | soft sage',(.16,.26,.14),.36)
water,bs=principled('WATER | still blue swamp ocean',(.024,.064,.082),.17,.36)
bs.inputs['IOR'].default_value=1.333
bs.inputs['Transmission Weight'].default_value=.13
bs.inputs['Coat Weight'].default_value=.3
nt=water.node_tree
no,bump=noise_bump(water,1.1,.24,.12)
tc=nt.nodes.new('ShaderNodeTexCoord');nt.links.new(tc.outputs['Object'],no.inputs['Vector'])
ripplemat,bs=principled('WATER | rain ripple crests',(.15,.28,.34),.15,.5)
rainmat,bs=principled('RAIN | cool droplets',(.24,.38,.5),.16,.18)
bs.inputs['Transmission Weight'].default_value=.3

def bezier_curve(name,points,bevel,mat,col,radii=None):
    cu=bpy.data.curves.new(name+' | curve','CURVE');cu.dimensions='3D';cu.resolution_u=8
    cu.bevel_depth=bevel;cu.bevel_resolution=3
    sp=cu.splines.new('BEZIER');sp.bezier_points.add(len(points)-1)
    for i,(bp,pt) in enumerate(zip(sp.bezier_points,points)):
        bp.co=pt;bp.handle_left_type='AUTO';bp.handle_right_type='AUTO'
        if radii:bp.radius=radii[i]
    ob=bpy.data.objects.new(name,cu);col.objects.link(ob)
    if mat:cu.materials.append(mat)
    return ob

def ellipsoid(name,loc,scale,mat,col,segments=24,rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=rings,location=loc)
    ob=bpy.context.object;ob.name=name;ob.scale=scale
    link_obj(ob,col)
    ob.data.materials.append(mat)
    for p in ob.data.polygons:p.use_smooth=True
    return ob

def catmull(points,radii,per=10):
    ps=[Vector(p) for p in points]
    out=[];rs=[]
    for i in range(len(ps)-1):
        a,b,c,d=ps[max(i-1,0)],ps[i],ps[i+1],ps[min(i+2,len(ps)-1)]
        for j in range(per):
            t=j/per
            p=.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t)
            out.append(p);rs.append(radii[i]*(1-t)+radii[i+1]*t)
    out.append(ps[-1]);rs.append(radii[-1])
    return out,rs

def frame_at(ps,i):
    tan=(ps[min(i+1,len(ps)-1)]-ps[max(i-1,0)]).normalized()
    # A stable section frame prevents a vertical trunk from twisting at inflections.
    right=(Vector((1,0,0))-tan*tan.x) if abs(tan.z)>.88 else tan.cross(Vector((0,0,1)))
    right.normalize();up=right.cross(tan).normalized()
    return right,up

def tube(name,points,radii,col,mat=bark,per=10,sides=24,flute=.08):
    ps,rs=catmull(points,radii,per)
    vs=[];fs=[]
    for i,(p,r) in enumerate(zip(ps,rs)):
        ri,up=frame_at(ps,i)
        for j in range(sides):
            a=j*2*math.pi/sides
            rr=r*(1+flute*math.sin(a*7+i*.11)+flute*.38*math.sin(a*13-i*.1))
            vs.append(tuple(p+rr*(math.cos(a)*ri+math.sin(a)*up)))
    for i in range(len(ps)-1):
        for j in range(sides):
            q=i*sides+j;qn=i*sides+(j+1)%sides
            fs.append((q,qn,qn+sides,q+sides))
    fs.append(tuple(reversed(range(sides))))
    fs.append(tuple((len(ps)-1)*sides+j for j in range(sides)))
    ob=mesh_obj(name,vs,fs,mat,col)
    ob['Editable']='Native mesh; source centerline available in 90_LAYOUT_GUIDES_NOT_RENDERED'
    guide=bezier_curve('SOURCE | '+name,points,.025,None,COL['guides'])
    guide.hide_render=True;guide.hide_set(True)
    guide['radii_m']=radii
    return ob,ps,rs

def cap_slime(name,ps,rs,coverage=1):
    vs=[];fs=[];ns=13
    for i,(p,r) in enumerate(zip(ps,rs)):
        right,up=frame_at(ps,i)
        t=i/(len(ps)-1)
        for j in range(ns):
            f=j/(ns-1)
            a=.10+f*(math.pi-.20)
            lip=.09*math.sin(i*.64+j*1.7)+.04*math.cos(i*.23-j)
            rr=r*(1.04+.062*math.sin(a*7+i*.11)+.023*math.sin(a*13-i*.1)+.018*math.sin(i*.3+j))+.065
            v=p+rr*(math.cos(a)*right+math.sin(a)*up)
            if j in (0,ns-1):v.z-=max(0,lip)*2.1
            vs.append(tuple(v))
    for i in range(len(ps)-1):
        for j in range(ns-1):
            a=i*ns+j;fs.append((a,a+1,a+ns+1,a+ns))
    ob=mesh_obj(name,vs,fs,slime,COL['slime'])
    so=ob.modifiers.new('Viscous cap thickness 8cm','SOLIDIFY');so.thickness=.08
    sub=ob.modifiers.new('Soft slime skin','SUBSURF');sub.levels=1;sub.render_levels=1
    for i in range(7,len(ps)-5,7):
        p=ps[i];r=rs[i];right,up=frame_at(ps,i)
        for side in (-1,1):
            start=p+right*r*side+up*.18
            if start.z<3.8:continue
            length=random.uniform(.28,.85)
            end=start+Vector((side*.03,.02,-length))
            bezier_curve(name+' | hanging drip '+str(i)+' '+str(side),[start,start+Vector((0,0,-length*.42)),end],.075,slime,COL['slime'],[1.5,.65,.18])
            ellipsoid(name+' | drip bead',end,(.068,.068,.105),slime,COL['slime'],12,8)
    return ob

treepts=[(4,11,.8),(4.4,10.2,9),(3.8,10.6,18),(5.2,10.8,26),(4.1,11.8,34),(5.8,12.6,42)]
trunk,_,_=tube('ANCIENT TREE | fluted trunk',treepts,[5.1,4.5,3.6,2.8,1.75,.35],COL['tree'],per=15,sides=48,flute=.14)
trunk['Design_height_m']=44.0

root_specs=[
 ('A | lagoon sweep',[(-15,-13,-.2),(-12,-9,1.4),(-10,-3,6.8),(-5,4,10.6),(3.1,10,11.2)],[.5,1.15,1.65,2.1,2.7]),
 ('B | shoreline roof',[(16,-12,-.2),(13,-7,1.8),(11,-1,7.3),(8,5,10.9),(4.8,10.4,12.8)],[.5,1.15,1.7,2.1,2.7]),
 ('C | left open passage',[(-20,6,-.2),(-15,5,.8),(-12,4,5.6),(-5,9,10.8),(3,11,12.2)],[.3,.85,1.35,1.9,2.5]),
 ('D | right open passage',[(22,10,-.3),(17,9,.7),(13,8,6.2),(9,10,10.2),(5,11,11.8)],[.3,.8,1.4,2.0,2.7]),
 ('E | rear buttress',[(4,28,-.2),(5,22,.8),(5.5,18,4.8),(5.3,13,10.6)],[.4,1.2,2.0,3.4]),
 ('F | far lagoon arch',[(-28,13,-.1),(-23,13,.7),(-19,12,4.5),(-10,11,9.1),(2,11,11.3)],[.25,.65,1.1,1.55,2.4]),
]
root_data=[]
for name,pts,rs in root_specs:
    ob,ps,rad=tube('ROOT '+name,pts,rs,COL['roots'],per=14,sides=28,flute=.1)
    root_data.append((ob,ps,rad))
    if not name.startswith('E'):cap_slime('SILVER mantle | '+name,ps,rad)

# Bark tendons connect the roots to the trunk, giving a grown, fluted silhouette.
for j in range(12):
    a=j*2*math.pi/12
    pts=[]
    for h,r in [(6,4.6),(12,4.4),(20,3.45),(28,2.5),(35,1.4)]:
        pts.append((4+math.cos(a+.1*math.sin(h))*r,10.7+math.sin(a)*r,h))
    tube('TRUNK tendon %02d'%j,pts,[.45,.37,.26,.17,.06],COL['tree'],per=6,sides=10,flute=.04)

branches=[
 ([(4,11,24),(-4,9,27),(-15,8,30),(-29,9,31)], [2.1,1.6,.9,.12]),
 ([(4,11,29),(12,12,32),(24,10,34),(32,7,34.5)],[1.9,1.2,.65,.1]),
 ([(4,11,32),(-5,18,35),(-17,23,36),(-25,25,36)],[1.7,1.1,.6,.1]),
 ([(5,12,35),(11,20,39),(20,24,39.2),(26,26,39)],[1.5,1,.5,.1]),
 ([(4,11,33),(0,4,37),(-10,-1,38.7),(-19,-5,38.5)],[1.6,1.0,.5,.08]),
 ([(5,12,39),(7,6,42),(15,1,43),(21,-2,42)],[1.1,.8,.4,.08]),
]
for j,(pts,rs) in enumerate(branches):
    tube('CANOPY bough %02d'%j,pts,rs,COL['tree'],per=10,sides=20)
    for k in range(2):
        start=Vector(pts[2]);end=Vector(pts[-1])+Vector((random.uniform(-4,4),(-1 if k else 1)*6,random.uniform(0,2)))
        tube('CANOPY fork %02d.%d'%(j,k),[start,(start+end)/2+Vector((0,0,1)),end],[.65,.36,.06],COL['tree'],per=8,sides=12)

def ground_z(x,y):
    rr=math.sqrt((x/15.2)**2+((y-2)/18)**2)
    base=1.15+.07*math.sin(x*.37)*math.cos(y*.4)
    return max(-.6,base-2.8*max(0,rr-.64)**1.35)

def island():
    n=112; rings=23
    vs=[(0,2,ground_z(0,2))];fs=[]
    for ri in range(1,rings+1):
        r=ri/rings
        for j in range(n):
            a=2*math.pi*j/n;wav=1+.035*math.sin(a*5)+.02*math.cos(a*9)
            x=15.4*r*math.cos(a)*wav;y=2+18.2*r*math.sin(a)*wav
            vs.append((x,y,ground_z(x,y)))
    for j in range(n):fs.append((0,1+j,1+(j+1)%n))
    for ri in range(rings-1):
        for j in range(n):
            a=1+ri*n+j;b=1+ri*n+(j+1)%n
            fs.append((a,b,b+n,a+n))
    ob=mesh_obj('NEST ISLAND | gently raised mud shelf',vs,fs,mud,COL['ground'],True)
    ob['Nest_usable_design_m']='approximately 14 x 12 before beds; inspect clear routes'
    return ob
island()

paths={
 '01 Shore arrival':{'points':[(-2,-17),(-1,-13),(0,-9),(0,-5),(.5,-1),(1,3),(1,5)],'width':2.6},
 '02 Lagoon side':{'points':[(.2,-1.5),(-4,-1.5),(-8,-1.5),(-12,-1),(-16,-1)],'width':2.4},
 '03 Jungle side':{'points':[(1,1),(5,1),(9,2),(13,3.8),(17,5)],'width':2.4},
}

def pebble_slab(name,x,y,z,sx,sy,seed):
    rng=random.Random(seed);n=10
    vs=[]
    for h in (z-.23,z):
        for j in range(n):
            a=j*2*math.pi/n
            vs.append((x+sx*math.cos(a)*rng.uniform(.88,1.05),y+sy*math.sin(a)*rng.uniform(.9,1.05),h+rng.uniform(-.026,.026)))
    fs=[tuple(reversed(range(n))),tuple(n+j for j in range(n))]
    for j in range(n):fs.append((j,(j+1)%n,n+(j+1)%n,n+j))
    ob=mesh_obj(name,vs,fs,stone,COL['ground'],True)
    mod=ob.modifiers.new('Soft weathered edges','BEVEL');mod.width=.1;mod.segments=2
    ob.modifiers.new('Weighted landing normals','WEIGHTED_NORMAL')
    return ob

for name,d in paths.items():
    ps,_=catmull([(x,y,max(.18,ground_z(x,y)+.08)) for x,y in d['points']],[1]*len(d['points']),6)
    # A continuous earthen causeway joins the stones, including the outer ends.
    # This is visible modeled floor, not an invisible collider across water gaps.
    vs=[];fs=[]
    for i,p in enumerate(ps):
        tangent=ps[min(i+1,len(ps)-1)]-ps[max(i-1,0)]
        side=Vector((tangent.y,-tangent.x,0)).normalized()
        for j in range(7):
            s=-1+2*j/6
            v=p+side*s*d['width']*.60
            v.z=max(.10,p.z-.04)-.035*abs(s)**2
            vs.append(tuple(v))
    for i in range(len(ps)-1):
        for j in range(6):
            a=i*7+j;fs.append((a,a+1,a+8,a+7))
    strip=mesh_obj('PATH '+name+' | continuous earthen causeway',vs,fs,mud,COL['ground'],True)
    thick=strip.modifiers.new('Earthen path bank thickness','SOLIDIFY');thick.thickness=.28
    for endpoint,p in enumerate([ps[0],ps[-1]]):
        pebble_slab('PATH '+name+' | rounded terminal landing '+str(endpoint),p.x,p.y,p.z-.015,d['width']*.65,d['width']*.65,840+int(name[:2])*10+endpoint)
    # broad, shallow irregular stepping landings, continuous soil between them.
    for i,p in enumerate(ps[::3]):
        pebble_slab('PATH '+name+' | landing %02d'%i,p.x,p.y,p.z+.06,d['width']*.48,.53,510+i+int(name[:2])*100)
    cu=bezier_curve('ROUTE GUIDE | '+name,[(p.x,p.y,p.z+.12) for p in ps[::6]],.025,None,COL['guides'])
    cu.hide_render=True;cu.hide_set(True);cu['intended_clear_width_m']=d['width'];cu['purpose']='Layout guide; no game collision or navmesh'

def leaf(name,center,length,width,angle,mat,col,cup=.18,tip=.3,detail=True):
    ca,sa=math.cos(angle),math.sin(angle)
    def point(t,s):
        w=width*.5*max(.001,math.sin(math.pi*t))**.65
        x=s*w
        y=(t-.5)*length
        z=cup*(abs(s)**1.7)+tip*(t*t)-.12*math.sin(math.pi*t)
        return (center[0]+x*ca-y*sa,center[1]+x*sa+y*ca,center[2]+z)
    vs=[];fs=[];nu=14;nv=8
    for i in range(nu+1):
        for j in range(nv+1):vs.append(point(i/nu,-1+2*j/nv))
    for i in range(nu):
        for j in range(nv):
            a=i*(nv+1)+j;fs.append((a,a+1,a+nv+2,a+nv+1))
    ob=mesh_obj(name,vs,fs,mat,col)
    so=ob.modifiers.new('Leaf thickness','SOLIDIFY');so.thickness=.035 if col==COL['beds'] else .012
    if detail:
        bezier_curve(name+' | midrib',[point(t,0) for t in [0,.2,.45,.7,1]],.028,vein,col)
        for t in [.17,.3,.44,.58,.72,.84]:
            for side in [-1,1]:
                bezier_curve(name+' | vein',[point(t-.05,0),point(t,.45*side),point(t+.06,.92*side)],.009,vein,col)
    return ob

# Three roomy, genuinely leaf-shaped beds under the roof, away from the routes.
bed_centers=[(-5,3.5,2.2), (6.4,-4.0,2.2), (7.0,6.0,2.25)]
for b,(x,y,z) in enumerate(bed_centers):
    floor=ground_z(x,y)
    angle=[-.25,.15,-.4][b]
    ellipsoid('BED %d | moss bolster'%(b+1),(x,y,floor+.18),(1.7,2.35,.3),moss,COL['beds'])
    ob=leaf('BED %d | broad curled sleeping leaf'%(b+1),(x,y,floor+.52),4.4,3.0,angle,leafmats[1],COL['beds'],cup=.50,tip=.55)
    ob['Sleeping_leaf_size_m']='4.4 long x 3.0 wide; rim approx 0.5m above center'
    leaf('BED %d | overlapped side leaf'%(b+1),(x-.7,y+.2,floor+.5),4,1.8,angle-.35,leafmats[0],COL['beds'],cup=.22,tip=.55)
    leaf('BED %d | folded leaf pillow'%(b+1),(x,y+1.35,floor+.72),1.1,2.2,angle,leafmats[2],COL['beds'],cup=.22,tip=.20)
    # Organic canopy leaf held by a curved living stalk; no furniture frame.
    stempts=[(x+1.7,y+1.5,floor),(x+1.8,y+1.7,2.8),(x+1.1,y+1.3,4.0),(x,y+.8,4.2)]
    bezier_curve('BED %d | living leaf stalk'%(b+1),stempts,.12,moss,COL['beds'],[1.3,1,.8,.5])
    leaf('BED %d | shelter leaf'%(b+1),(x,y+.1,4.2),4.8,3.7,angle+.1,leafmats[0],COL['beds'],cup=-.18,tip=.35)
    # Low silver pool lip cradles the bed, without covering the sleeping leaf.
    for j in range(6):
        a=math.pi+j*math.pi/5
        ellipsoid('SLIME | bed rim %d.%d'%(b+1,j),(x+1.6*math.cos(a),y+2.1*math.sin(a),floor+.25),(.62,.5,.25),slime,COL['slime'])

# Thick rounded silver ribbons and irregular pools, including a shoreline ooze.
def slime_ribbon(name,pts,width):
    ps,rs=catmull(pts,[width]*len(pts),10)
    vs=[];fs=[];cols=9
    for i,p in enumerate(ps):
        tangent=(ps[min(i+1,len(ps)-1)]-ps[max(i-1,0)])
        right=Vector((tangent.y,-tangent.x,0)).normalized()
        for j in range(cols):
            s=-1+2*j/(cols-1)
            w=width*(.88+.12*math.sin(i*.8))
            v=p+right*s*w
            v.z+=.1*(1-s*s)+.015*math.sin(i*.6+s)
            vs.append(tuple(v))
    for i in range(len(ps)-1):
        for j in range(cols-1):
            a=i*cols+j;fs.append((a,a+1,a+cols+1,a+cols))
    ob=mesh_obj(name,vs,fs,slime,COL['slime'])
    sol=ob.modifiers.new('Raised viscous thickness','SOLIDIFY');sol.thickness=.12
    sub=ob.modifiers.new('Rounded wet flow','SUBSURF');sub.levels=1
    return ob

for j,xy in enumerate([
 [(-11,-8),(-9,-7),(-8,-4),(-7,0),(-6,2)],
 [(10,-10),(8,-9),(7,-7),(5,-6),(4,-3)],
 [(-7,-9),(-6,-11),(-5,-13),(-6,-15),(-8,-17)],
 [(9,7),(8,5),(6,3),(4,3),(3,4)],
]):
    slime_ribbon('SLIME | thick ground flow %02d'%j,[(x,y,max(.04,ground_z(x,y)+.13)) for x,y in xy],.38 if j!=2 else .7)
for j,(x,y,sx,sy) in enumerate([(-11,-10,2.8,2), (11,-9,2.2,1.6),(-8,-15,2.6,1.5),(-9,-4,1.8,1.1),(9,5,1.8,1.5)]):
    z=max(.04,ground_z(x,y)+.1)
    ellipsoid('SLIME | pooled toe %02d'%j,(x,y,z),(sx,sy,.22),slime,COL['slime'],36,16)

# Ground ferns and broad-leaf undergrowth. Preserve the route corridors.
def dist_segment(p,a,b):
    p,a,b=Vector(p),Vector(a),Vector(b)
    ab=b-a;t=max(0,min(1,(p-a).dot(ab)/max(ab.length_squared,1e-6)))
    return (p-(a+ab*t)).length

def near_route(x,y,extra=2.7):
    for d in paths.values():
        for a,b in zip(d['points'],d['points'][1:]):
            if dist_segment((x,y),a,b)<d['width']/2+extra:return True
    return False

def fern(name,x,y,z,scale=1):
    vs=[];fs=[]
    for branch in range(7):
        a=branch*2*math.pi/7+random.uniform(-.2,.2)
        length=scale*random.uniform(1.1,1.8)
        direction=Vector((math.cos(a),math.sin(a),0))
        side=Vector((-math.sin(a),math.cos(a),0))
        pts=[]
        for j in range(6):
            t=j/5;pt=Vector((x,y,z))+direction*t*length+Vector((0,0,scale*(.18+1.2*t-.75*t*t)))
            pts.append(pt)
        bezier_curve(name+' | frond spine',pts,.012*scale,vein,COL['plants'])
        for k in range(1,10):
            t=k/10
            center=Vector((x,y,z))+direction*t*length+Vector((0,0,scale*(.18+1.2*t-.75*t*t)))
            span=scale*.42*math.sin(math.pi*t)**.6
            for sign in [-1,1]:
                tip=center+side*span*sign+direction*.13*scale+Vector((0,0,.04*scale))
                middle=(center+tip)*.5+Vector((0,0,.04*scale))
                n=len(vs)
                vs.extend([tuple(center-direction*.055*scale),tuple(middle-direction*.11*scale),tuple(tip),tuple(middle+direction*.08*scale),tuple(center+direction*.045*scale)])
                fs.append((n,n+1,n+2,n+3,n+4))
    mesh_obj(name+' | leaflets',vs,fs,leafmats[random.randrange(3)],COL['plants'])

for i in range(72):
    x=random.uniform(-15,17);y=random.uniform(-15,20)
    z=ground_z(x,y)
    if z<.0 or near_route(x,y) or any((x-a)**2+(y-b)**2<10 for a,b,c in bed_centers):continue
    fern('FERN %02d'%i,x,y,z,random.uniform(.65,1.5))
for i,(x,y) in enumerate([(-13,-15),(-15,-8),(15,-14),(17,-7),(16,0),(-13,9),(14,15),(-5,18)]):
    for k in range(4):
        angle=k*1.7+random.uniform(0,.5)
        h=random.uniform(1.1,2.4)
        c=(x+math.sin(angle)*.8,y+math.cos(angle)*.8,max(0,ground_z(x,y))+h)
        bezier_curve('JUNGLE | large leaf stem',[(x,y,max(0,ground_z(x,y))),c],.055,moss,COL['plants'])
        leaf('JUNGLE | wet elephant ear %d.%d'%(i,k),c,random.uniform(2.1,3.4),random.uniform(1.3,2),angle,leafmats[k%3],COL['plants'],cup=-.12,tip=-.4)

# Broad spreading crown: editable combined leaf patches, not solid blob spheres.
def canopy_patch(name,center,radius,count=130):
    vs=[];fs=[]
    for k in range(count):
        a=random.uniform(0,2*math.pi);r=radius*math.sqrt(random.random())
        p=Vector((center[0]+math.cos(a)*r,center[1]+math.sin(a)*r,center[2]+random.uniform(-1.4,1.4)+1.7*(1-r/radius)))
        direction=Vector((math.cos(a),math.sin(a),random.uniform(-.48,.48)))
        side=Vector((-math.sin(a),math.cos(a),0))
        le=random.uniform(.65,1.4);wi=le*random.uniform(.3,.55)
        n=len(vs)
        vs.extend([tuple(p-direction*le),tuple(p-side*wi-direction*le*.35),tuple(p+Vector((0,0,.13))),tuple(p+side*wi-direction*le*.35),tuple(p+direction*le),tuple(p+side*wi*.55+direction*le*.5),tuple(p-side*wi*.55+direction*le*.5)])
        fs.extend([(n,n+1,n+2,n+3),(n+1,n+6,n+4,n+2),(n+2,n+4,n+5,n+3)])
    return mesh_obj(name,vs,fs,leafmats[random.randrange(3)],COL['plants'])

canopy_centers=[(-26,9,32),(-20,9,33),(-12,8,34),(-3,9,35),(9,10,36),(20,9,36),(29,7,35),(-20,24,37),(-13,20,38),(-3,17,39),(7,17,41),(19,23,41),(25,26,40),(-15,-2,40),(-8,2,41),(1,6,43),(11,3,44),(18,0,43)]
for i,c in enumerate(canopy_centers):
    canopy_patch('CROWN | leaf patch %02d'%i,c,random.uniform(5.5,8),300)
    canopy_patch('CROWN | lower layered leaves %02d'%i,(c[0]+1,c[1]-1,c[2]-.9),random.uniform(4.5,6.8),160)
    if i%2==0:
        for k in range(5):
            x=c[0]+random.uniform(-3,3);y=c[1]+random.uniform(-3,3);z=c[2]-.5
            end=z-random.uniform(3,8)
            bezier_curve('CANOPY | rain-soaked hanging vine',[(x,y,z),(x+.2,y+.15,(z+end)/2),(x-.2,y+.1,end)],.035,moss,COL['plants'])

# Ocean geometry includes tiny long waves; rain rings remain separate and editable.
vs=[];fs=[];n=100
for j in range(n+1):
    y=-1500+3000*j/n
    for i in range(n+1):
        x=-1500+3000*i/n
        z=-.10+.018*math.sin(x*.8+y*.45)+.01*math.sin(y*1.7-x*.3)
        vs.append((x,y,z))
for j in range(n):
    for i in range(n):
        a=j*(n+1)+i;fs.append((a,a+1,a+n+2,a+n+1))
mesh_obj('SWAMP OCEAN | 3000m reflective horizon',vs,fs,water,COL['water'])

def ripple(name,x,y,r):
    pts=[]
    for j in range(49):
        a=2*math.pi*j/48;pts.append((x+r*math.cos(a),y+r*math.sin(a),-.04))
    return bezier_curve(name,pts,.008 if r<.6 else .012,ripplemat,COL['rain'])
for i in range(110):
    x=random.uniform(-45,30);y=random.uniform(-40,25)
    if ground_z(x,y)>.0:continue
    rr=random.uniform(.16,.7)
    ripple('RAIN | expanding rings %03d.a'%i,x,y,rr)
    if i%3==0:ripple('RAIN | expanding rings %03d.b'%i,x,y,rr*1.55)

# Rain streaks are static draft geometry, intentionally no simulation claim.
vs=[];fs=[]
for i in range(1800):
    x=random.uniform(-50,40);y=random.uniform(-40,40);z=random.uniform(.2,43)
    if -12<x<14 and -9<y<15 and z<10:continue
    length=random.uniform(.18,.68);w=random.uniform(.004,.010)
    n=len(vs)
    vs.extend([(x-w,y,z),(x+w,y,z),(x+.07+w,y+.02,z-length),(x+.07-w,y+.02,z-length)])
    fs.append((n,n+1,n+2,n+3))
mesh_obj('RAIN | falling streaks / static blockout',vs,fs,rainmat,COL['rain'])

# Quiet distant vegetation provides depth without competing with the hero tree.
for i in range(10):
    x=-55+i*12+random.uniform(-3,3);y=random.uniform(47,64)
    height=random.uniform(14,23)
    tube('DISTANT JUNGLE | slender trunk %02d'%i,[(x,y,-.2),(x+.5,y,height*.6),(x-1,y+1,height)],[.7,.45,.15],COL['plants'],per=6,sides=10)
    canopy_patch('DISTANT JUNGLE | canopy %02d'%i,(x,y,height),random.uniform(5,8),70)

# The CC0 scan is a small accent, not stretched into the main shelter geometry.
before=set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(ASSETS/'single_root_1k.gltf'))
imported=[o for o in bpy.data.objects if o not in before]
scan_meshes=[]
for o in imported:
    link_obj(o,COL['scan'])
    o.name='CC0 Single Root | '+o.name
    if o.type=='MESH':scan_meshes.append(o)
for i,o in enumerate(scan_meshes):
    o.location=(-13,8,ground_z(-13,8)+.25)
    o.rotation_euler[2]=-.45
    o.scale=(2,2,2)
    o['Source']='https://polyhaven.com/a/single_root'
    o['License']='CC0 1.0; Jenelle van Heerden'
    for j,(x,y,ang) in enumerate([(13,-11,.7),(-12,-13,-.5),(12,15,1.4)]):
        dup=o.copy();dup.data=o.data
        COL['scan'].objects.link(dup)
        dup.name='CC0 Single Root | accent %d'%j
        dup.location=(x,y,max(.1,ground_z(x,y)+.2));dup.rotation_euler[2]=ang;dup.scale=(1.5,1.5,1.5)

# One property toggles all illumination, including the world background.
controls=bpy.data.objects.new('WORLD_CONTROLS | Lighting_On / Rain_On',None)
COL['controls'].objects.link(controls);controls.empty_display_type='PLAIN_AXES';controls.empty_display_size=.6
controls.location=(0,2,1.5)
controls['Lighting_On']=1.0;controls.id_properties_ui('Lighting_On').update(min=0,max=1,description='0 turns off ALL scene lights and World illumination. 1 restores the cool rain setup.')
controls['Rain_On']=1.0;controls.id_properties_ui('Rain_On').update(min=0,max=1,description='0 hides the static rain streaks and ripple geometry. Mist has its own collection.')
controls['Draft']='First editable blockout; no upload, Unity import, collision or VRChat performance validation.'
controls['Scale']='1 Blender unit = 1 meter; eye camera 1.65m above its approach surface.'
controls['Reference']='Silver Slug - Extra Slimy Nest; Silver Slug - Rainy Morning. Viewed, not embedded.'

def drive(idblock,prop,index,expression,control):
    fc=idblock.driver_add(prop) if index is None else idblock.driver_add(prop,index)
    dr=fc.driver;dr.type='SCRIPTED';dr.expression=expression
    var=dr.variables.new();var.name='toggle';var.type='SINGLE_PROP'
    var.targets[0].id=controls;var.targets[0].data_path='["'+control+'"]'

world=bpy.data.worlds.new('WORLD | cool overcast / driven toggle');world.use_nodes=True;scene.world=world
bg=world.node_tree.nodes.get('Background');bg.inputs['Color'].default_value=(.19,.29,.42,1)
bg.inputs['Strength'].default_value=.32
drive(bg.inputs['Strength'],'default_value',None,'0.32 * toggle','Lighting_On')

def point_at(ob,p):
    ob.rotation_euler=(Vector(p)-ob.location).to_track_quat('-Z','Y').to_euler()

def area(name,loc,target,power,size,color):
    data=bpy.data.lights.new(name,'AREA');data.energy=power;data.shape='DISK';data.size=size;data.color=color
    ob=bpy.data.objects.new(name,data);COL['lights'].objects.link(ob);ob.location=loc;point_at(ob,target)
    drive(data,'energy',None,str(power)+' * toggle','Lighting_On')
    return ob
area('SKY | overcast lagoon key',(-24,-16,38),(0,4,7),23000,32,(.60,.78,1.0))
area('SKY | blue canopy rim',(19,22,35),(1,7,16),28000,26,(.34,.58,1.0))
area('SKY | reflected water fill',(-14,-26,14),(1,4,4),5500,20,(.45,.73,.94))
area('SKY | diffuse nest bounce',(0,-1,9),(1,3,0),850,10,(.40,.69,.85))
area('SKY | crown top',(2,6,60),(3,9,30),30000,40,(.56,.71,.91))
for o in COL['rain'].objects:
    drive(o,'hide_render',None,'toggle < 0.5','Rain_On')
    drive(o,'hide_viewport',None,'toggle < 0.5','Rain_On')

fog=bpy.data.materials.new('MIST | cool suspended moisture');fog.use_nodes=True
nt=fog.node_tree;nt.nodes.clear()
out=nt.nodes.new('ShaderNodeOutputMaterial');vol=nt.nodes.new('ShaderNodeVolumePrincipled')
vol.inputs['Color'].default_value=(.41,.55,.65,1);vol.inputs['Density'].default_value=.009;vol.inputs['Anisotropy'].default_value=.18
nt.links.new(vol.outputs['Volume'],out.inputs['Volume'])
bpy.ops.mesh.primitive_cube_add(size=2,location=(0,65,23))
o=bpy.context.object;o.name='MIST | distant jungle depth volume';o.scale=(150,35,28);link_obj(o,COL['fog']);o.data.materials.append(fog);o.display_type='WIRE'

def camera(name,loc,target,lens):
    data=bpy.data.cameras.new(name);ob=bpy.data.objects.new(name,data);COL['cameras'].objects.link(ob)
    ob.location=loc;data.lens=lens;data.clip_end=500;point_at(ob,target)
    return ob
wide=camera('CAMERA | Wide shoreline / whole giant tree',(-51,-72,28),(-6,7,21),32)
ex,ey=-1.0,-13.0
# Actual eye height is resolved against the evaluated path below before saving.
eye_ground=max(.18,ground_z(ex,ey)+.08)+.06
eye=camera('CAMERA | Eye level / 1.65m above approach',(ex,ey,eye_ground+1.65),(2,3.3,4.6),22)
eye['Eye_height_above_surface_m']=1.65;eye['Approach_surface_z_m']=eye_ground
scene.camera=wide

# Derive eye placement from the real evaluated floor, including bevelled stones.
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()
floor_hits=[]
for ob in COL['ground'].objects:
    if ob.type!='MESH':continue
    evaluated=ob.evaluated_get(deps)
    inverse=evaluated.matrix_world.inverted()
    origin=inverse@Vector((ex,ey,5))
    direction=(inverse.to_3x3()@Vector((0,0,-1))).normalized()
    hit,loc,normal,index=evaluated.ray_cast(origin,direction,distance=10)
    if hit:floor_hits.append((evaluated.matrix_world@loc).z)
if not floor_hits:raise RuntimeError('Eye camera has no modeled path underneath')
eye_ground=max(floor_hits)
eye.location.z=eye_ground+1.65
point_at(eye,(2,3.3,4.6))
eye['Approach_surface_z_m']=eye_ground

readme=bpy.data.texts.new('START HERE - Silver Slug Homeworld.txt')
readme.write('SILVER SLUG / ROOTWATER SANCTUARY\nFirst editable world blockout for Anya.\n\n1 Blender unit = 1 meter. Giant tree including leaves about 45m tall.\nThree open paths lead to the root nest. Three leaf beds use 4.4 x 3m sleeping leaves.\nAll original tree, roots, slime, leaves, floor and water are native editable meshes/curves.\nCC0 Single Root accents and Mud Forest maps are included and packed.\n\nTOGGLES: select WORLD_CONTROLS in 00_README_AND_CONTROLS; Object Custom Properties.\nLighting_On = 0/1 controls all lamps AND World strength.\nRain_On = 0/1 controls static rain streaks and ripple meshes.\n09_MIST may be disabled independently.\n10_LIGHTING_TOGGLE groups all lamps; hiding only that collection does not mute World.\n\nCAMERAS: wide shoreline and eye level. Rain is static draft geometry.\n90_LAYOUT_GUIDES_NOT_RENDERED contains centerlines and intended route widths.\nNo Unity import, collision, navigation, performance test, VRChat upload or merge.\n\nSee ASTRA_HANDOFF.txt and checks/ for measured checks and exact commit receipt.\n')

scene['Brief']='Anya Silver Slug homeworld: dark rainy swamp ocean; giant living root nest; no technology or warm lights.'
scene['Base_branch_commit']='41e9cfffa1c144b4a535052da81c9a513f6c9498'
scene['Source_folder']='SilverSlugHomeworld/'
scene['Runtime_scope']='Blender blockout only'

# Save self-contained images and convenient viewport; preserve the editable source.
for im in bpy.data.images:
    if im.source=='FILE':
        if not im.has_data:im.reload()
        im.pack()
        if im.filepath:
            try:im.filepath='//'+str(Path(bpy.path.abspath(im.filepath)).relative_to(ROOT))
            except ValueError:pass
for screen in bpy.data.screens:
    for ar in screen.areas:
        if ar.type=='VIEW_3D':
            ar.spaces.active.clip_end=500
            ar.spaces.active.shading.type='MATERIAL'
            ar.spaces.active.region_3d.view_perspective='CAMERA'
bpy.ops.object.select_all(action='DESELECT')
controls.select_set(True);bpy.context.view_layer.objects.active=controls
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'SilverSlugHomeworld_Blockout_v001.blend'),compress=True)

summary={'blender':bpy.app.version_string,'scene':scene.name,'unit_scale_m':scene.unit_settings.scale_length,'objects':len(scene.objects),'mesh_objects':sum(o.type=='MESH' for o in scene.objects),'curve_objects':sum(o.type=='CURVE' for o in scene.objects),'mesh_vertices':sum(len(o.data.vertices) for o in scene.objects if o.type=='MESH'),'mesh_polygons':sum(len(o.data.polygons) for o in scene.objects if o.type=='MESH'),'images':[{'name':im.name,'packed':bool(im.packed_file),'filepath':im.filepath} for im in bpy.data.images if im.source=='FILE'],'leaf_beds':3,'route_specs':paths,'eye_height_above_surface_m':1.65,'render_resolution':[1600,1000],'render_engine':scene.render.engine,'notes':['Static rain geometry; not a simulation.','Route widths are design guides until separately checked.','No Unity or VRChat testing.']}
(CHECKS/'build_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print('SILVER_SLUG_BUILD_SAVED',json.dumps({k:v for k,v in summary.items() if k not in ('images','route_specs')}),flush=True)

args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
if '--no-render' not in args:
    preview='--preview' in args
    scene.render.resolution_percentage=55 if preview else 100
    scene.cycles.samples=24 if preview else 128
    for cam,label in [(wide,'Wide'),(eye,'EyeLevel')]:
        scene.camera=cam
        scene.render.filepath=str(RENDERS/('SilverSlug_'+label+('_preview' if preview else '')+'.png'))
        print('RENDER_BEGIN',label,flush=True)
        bpy.ops.render.render(write_still=True)
    scene.camera=wide
    scene.render.resolution_percentage=100
    scene.cycles.samples=128
    print('SILVER_SLUG_RENDER_COMPLETE',flush=True)
