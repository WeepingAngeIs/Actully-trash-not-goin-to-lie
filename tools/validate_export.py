"""Reimport the shipped FBX in Blender and inspect the actual exported asset.

blender -b --python tools/validate_export.py
This is not a Unity Editor or VRChat client test.
"""
import bpy, json, math, hashlib
from pathlib import Path
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'Unity/NovaAvatar/Assets/Nova/Models/Nova.fbx'
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.fbx(filepath=str(path),use_anim=False,automatic_bone_orientation=False)
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
rigs=[o for o in bpy.context.scene.objects if o.type=='ARMATURE']
report={'test':'Blender reimport of shipped Unity FBX','blender_version':bpy.app.version_string,
        'unity_editor_tested':False,'vrchat_client_tested':False,'file_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'mesh_count':len(meshes),'armature_count':len(rigs),'errors':[],'meshes':[]}
if len(meshes)!=1:report['errors'].append('Expected one skinned mesh.')
if len(rigs)!=1:report['errors'].append('Expected one armature.')
required=['Hips','Spine','Chest','UpperChest','Neck','Head','LeftEye','RightEye','EarLeft','EarRight','Tail01','Tail07']
for side in ['Left','Right']:
    required += [side+n for n in ['Shoulder','UpperArm','LowerArm','Hand','UpperLeg','LowerLeg','Foot','Toes']]
    required += [side+f+s for f in ['Thumb','Index','Middle','Ring','Little'] for s in ['Proximal','Intermediate','Distal']]
if rigs:
    rig=rigs[0]
    report['bone_count']=len(rig.data.bones)
    report['missing_bones']=[n for n in required if n not in rig.data.bones]
    if report['missing_bones']:report['errors'].append('Missing required bones.')
expected=['Blink','BlinkLeft','BlinkRight','Smile']+['vrc.v_'+n for n in ['sil','pp','ff','th','dd','kk','ch','ss','nn','rr','aa','e','ih','oh','ou']]
allpoints=[]
for ob in meshes:
    me=ob.data;me.calc_loop_triangles()
    names={g.index:g.name for g in ob.vertex_groups}
    bad=[];max_influences=0;nonfinite=0
    for v in me.vertices:
        groups=[g for g in v.groups if g.weight>1e-6]
        max_influences=max(max_influences,len(groups))
        if abs(sum(g.weight for g in groups)-1)>1e-4:bad.append(v.index)
        if not all(math.isfinite(x) for x in v.co):nonfinite+=1
        allpoints.append(ob.matrix_world@v.co)
    zero=sum(1 for tri in me.loop_triangles if tri.area<1e-14)
    uv_zero=0
    if me.uv_layers:
        uv=me.uv_layers[0]
        for tri in me.loop_triangles:
            a,b,c=[uv.data[i].uv for i in tri.loops]
            area=abs((b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x))*.5
            if area<1e-16:uv_zero+=1
    keys=me.shape_keys.key_blocks if me.shape_keys else []
    shape_names=[k.name for k in keys]
    shapes={}
    if keys:
        basis=keys[0]
        for key in keys[1:]:
            delta=[(a.co-b.co).length for a,b in zip(key.data,basis.data)]
            shapes[key.name]={'changed_vertices':sum(d>1e-7 for d in delta),'max_delta_m':max(delta,default=0)}
    missing=[n for n in expected if n not in shape_names]
    if missing:report['errors'].append('Missing shapes: '+', '.join(missing))
    no_motion=[n for n,d in shapes.items() if n!='vrc.v_sil' and d['changed_vertices']==0]
    if no_motion:report['errors'].append('Expression shapes have no motion: '+', '.join(no_motion))
    if bad:report['errors'].append('Non-normalized vertex weights: '+str(len(bad)))
    if max_influences>4:report['errors'].append('More than four bone influences.')
    if nonfinite:report['errors'].append('Non-finite vertices.')
    if len(me.materials)!=1:report['errors'].append('Expected one atlas material.')
    if len(me.uv_layers)<1:report['errors'].append('Missing UVs.')
    # Reject a corrupt export with zero-area geometry rather than silently count it.
    if zero:report['errors'].append('Zero-area exported triangles: '+str(zero))
    if uv_zero:report['errors'].append('Zero-area exported UV triangles: '+str(uv_zero))
    entry={'name':ob.name,'vertices':len(me.vertices),'triangles':len(me.loop_triangles),
           'materials':[m.name for m in me.materials],'uv_layers':len(me.uv_layers),
           'max_bone_influences':max_influences,'non_normalized_vertices':len(bad),
           'non_finite_vertices':nonfinite,'zero_area_triangles':zero,'zero_area_uv_triangles':uv_zero,'shapes':shapes}
    report['meshes'].append(entry)
    if me.materials:
        images=[n.image for n in me.materials[0].node_tree.nodes if n.type=='TEX_IMAGE' and n.image]
        report['atlas_images']=[{'name':im.name,'size':list(im.size),'resolved':bool(im.has_data)} for im in images]
        if not images or not all(im.has_data for im in images):report['errors'].append('Palette image not resolved on FBX reimport.')
if allpoints:
    lo=[min(p[i] for p in allpoints) for i in range(3)];hi=[max(p[i] for p in allpoints) for i in range(3)]
    report['bounds_min']=lo;report['bounds_max']=hi;report['height_m']=hi[2]-lo[2]
    if not 1.6<report['height_m']<2:report['errors'].append('Unexpected height/axis on FBX roundtrip.')
report['triangles']=sum(m['triangles'] for m in report['meshes'])
if report['triangles']>70000:report['errors'].append('PC triangle budget exceeded.')
report['passed']=not report['errors']
(ROOT/'Documentation/fbx_validation.json').write_text(json.dumps(report,indent=2)+'\n')
print('NOVA_FBX_VALIDATION '+json.dumps(report))
if report['errors']:raise RuntimeError('; '.join(report['errors']))
