"""Independent read-only inspection; run with Blender -b INPUT.blend --python this.py.

Does not save or modify the input file. In-memory property toggles are restored.
Clearance is sampled static geometry, not collision/navigation/play testing.
"""
import bpy, json, math, hashlib
from pathlib import Path
from collections import Counter
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import interpolate_bezier

ROOT = Path(__file__).resolve().parent.parent
scene = bpy.context.scene
input_path=Path(bpy.data.filepath)
input_sha256=hashlib.sha256(input_path.read_bytes()).hexdigest()
report = {'file':input_path.name,'sha256':input_sha256,'blender':bpy.app.version_string,
          'method':'Read-only reopen; evaluated static geometry and drivers; no render or .blend save.',
          'limitations':['Sampled rays are not continuous capsule collision or navmesh validation.',
                         'Vegetation and overhead/decorative slime are treated as physical obstacles for conservative blockout clearance.',
                         'Low ground-flow and pooled-toe slime objects are explicitly included as intentional wet walking surfacing.',
                         'Floor checks use nest-floor/path geometry plus low slime surfacing, not water as a walkable floor.',
                         'No Unity/VRChat/runtime performance test.']}
report['units']={'system':scene.unit_settings.system,'scale_length_m':scene.unit_settings.scale_length,
                 'length_unit':scene.unit_settings.length_unit}
report['objects']=dict(Counter(o.type for o in scene.objects))
report['linked_libraries']=[l.filepath for l in bpy.data.libraries]
report['linked_objects']=[o.name for o in scene.objects if o.library]
report['render']={'engine':scene.render.engine,'resolution':[scene.render.resolution_x,scene.render.resolution_y],
                  'percentage':scene.render.resolution_percentage,'samples':scene.cycles.samples}
report['images']=[]
for im in bpy.data.images:
    if im.source != 'FILE': continue
    report['images'].append({'name':im.name,'packed':bool(im.packed_file),'path':im.filepath,
                              'relative':im.filepath.startswith('//'),
                              'external_file_exists':Path(bpy.path.abspath(im.filepath)).exists(),
                              'size':list(im.size),'has_data':im.has_data})
report['collections']=[{'name':c.name,'objects':len(c.objects),'hide_render':c.hide_render}
                       for c in scene.collection.children]
controls=next(o for o in scene.objects if o.name.startswith('WORLD_CONTROLS'))
saved_lighting=controls['Lighting_On']
saved_rain=controls['Rain_On']
lights=[o for o in scene.objects if o.type=='LIGHT']
report['lighting']={'objects':[{'name':o.name,'rgb':list(o.data.color),'collections':[c.name for c in o.users_collection]} for o in lights], 'states':{}}
for val in [1.0,0.0,1.0]:
    controls['Lighting_On']=val
    controls.update_tag(refresh={'OBJECT'})
    scene.frame_set(scene.frame_current)
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get();deps.update()
    energies=[float(o.evaluated_get(deps).data.energy) for o in lights]
    world=scene.world.evaluated_get(deps)
    strengths=[float(n.inputs['Strength'].default_value) for n in world.node_tree.nodes if n.type=='BACKGROUND']
    report['lighting']['states'][str(val)]={'energies':energies,'world_background_strengths':strengths}
controls['Lighting_On']=saved_lighting
report['rain_toggle']={}
rain=bpy.data.collections.get('08_RAIN_AND_RIPPLES')
for val in [1.0,0.0,1.0]:
    controls['Rain_On']=val;controls.update_tag(refresh={'OBJECT'})
    scene.frame_set(scene.frame_current);bpy.context.view_layer.update()
    report['rain_toggle'][str(val)]={'objects':len(rain.objects),
        'hidden_for_render':sum(o.hide_render for o in rain.objects),
        'hidden_for_viewport':sum(o.hide_viewport for o in rain.objects)}
controls['Rain_On']=saved_rain
controls.update_tag(refresh={'OBJECT'});bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()

def bvh_from_objects(objects):
    vs=[];faces=[];names=[]
    for ob in objects:
        if ob.type not in {'MESH','CURVE','SURFACE','FONT','META'}:continue
        eo=ob.evaluated_get(deps)
        me=eo.to_mesh()
        if me is None:continue
        offset=len(vs);mx=eo.matrix_world
        vs.extend(mx@v.co for v in me.vertices)
        faces.extend(tuple(offset+i for i in p.vertices) for p in me.polygons)
        names.extend([ob.name]*len(me.polygons))
        eo.to_mesh_clear()
    return BVHTree.FromPolygons(vs,faces,all_triangles=False),names,len(vs),len(faces)

wet_floor=[o for o in bpy.data.collections['05_SILVER_SLIME'].all_objects
           if o.name.startswith(('SLIME | thick ground flow','SLIME | pooled toe'))]
groundobs=list(bpy.data.collections['03_NEST_FLOOR_AND_PATHS'].all_objects)+wet_floor
report['intentional_wet_floor_objects']=[o.name for o in wet_floor]
floor_bvh,floor_names,_,_=bvh_from_objects(groundobs)
obstacle_cols=['01_GIANT_TREE','02_SHELTER_ARCHES','04_LEAF_BEDS','05_SILVER_SLIME','06_DAMP_JUNGLE','12_CC0_ROOT_DETAILS']
obstacleobs=[o for c in obstacle_cols for o in bpy.data.collections[c].all_objects if not o.hide_render and o not in wet_floor]
obvh,onames,nv,nf=bvh_from_objects(obstacleobs)
report['evaluated_obstacle_geometry']={'vertices':nv,'polygons':nf,'objects':len(obstacleobs)}
# Vertical clearance rays alone could miss a corridor starting inside a thick trunk.
# Independently test the solid capped major tree/root tubes by ray parity at body heights.
solid_tubes=[]
for ob in obstacleobs:
    if ob.type=='MESH' and ob.name.startswith(('ANCIENT TREE','ROOT ','TRUNK tendon')):
        bounds=[ob.matrix_world@Vector(p) for p in ob.bound_box]
        lo=Vector(tuple(min(p[k] for p in bounds) for k in range(3)))
        hi=Vector(tuple(max(p[k] for p in bounds) for k in range(3)))
        tree,_,_,_=bvh_from_objects([ob])
        solid_tubes.append((ob.name,tree,lo,hi))

def inside_solid_tube(p):
    direction=Vector((.345,.521,.784)).normalized()
    for name,tree,lo,hi in solid_tubes:
        if any(p[k]<lo[k] or p[k]>hi[k] for k in range(3)):continue
        current=p.copy();count=0
        for _ in range(80):
            hit,n,idx,dist=tree.ray_cast(current,direction,220)
            if hit is None:break
            count+=1;current=hit+direction*.0001
        if count%2:return name
    return None

def floor_at(x,y):
    p,n,idx,dist=floor_bvh.ray_cast(Vector((x,y,4)),Vector((0,0,-1)),10)
    return None if p is None else {'z':float(p.z),'normal_z':float(n.z),'object':floor_names[idx]}

report['cameras']=[]
for cam in (o for o in scene.objects if o.type=='CAMERA'):
    floor=floor_at(cam.location.x,cam.location.y)
    report['cameras'].append({'name':cam.name,'position_m':list(cam.location),'lens_mm':cam.data.lens,
        'floor_beneath':floor,'height_above_actual_floor_m':None if floor is None else cam.location.z-floor['z'],
        'claimed_eye_height_m':cam.get('Eye_height_above_surface_m'),
        'claimed_approach_surface_z_m':cam.get('Approach_surface_z_m')})

def guide_samples(ob,spacing=.30):
    pts=[]
    for sp in ob.data.splines:
        if sp.type=='BEZIER':
            for i in range(len(sp.bezier_points)-1):
                a,b=sp.bezier_points[i:i+2]
                pts.extend(ob.matrix_world@p for p in interpolate_bezier(a.co,a.handle_right,b.handle_left,b.co,21)[:-1])
            pts.append(ob.matrix_world@sp.bezier_points[-1].co)
    result=[pts[0]];acc=0.0
    for i in range(1,len(pts)):
        a=pts[i-1];b=pts[i];length=(b-a).length
        while acc+length>=spacing and length>1e-9:
            q=a+(b-a)*((spacing-acc)/length);result.append(q)
            a=q;length=(b-a).length;acc=0
        acc+=length
    result.append(pts[-1])
    return result

report['routes']=[]
guides=[o for o in bpy.data.collections['90_LAYOUT_GUIDES_NOT_RENDERED'].objects if o.name.startswith('ROUTE GUIDE')]
for guide in sorted(guides,key=lambda o:o.name):
    points=guide_samples(guide)
    intended_width=float(guide['intended_clear_width_m'])
    rr={'name':guide.name,'intended_width_m':intended_width,'tested_inner_width_m':2.0,
        'upright_height_m':2.0,'longitudinal_spacing_m':.30,'lateral_spacing_m':.20,
        'sample_count':0,'missing_floor':[],'submerged_floor':[],'obstructions':[],'inside_solid':[],
        'centerline':[],'min_clearance_m':None}
    min_clearance=1e9
    for i,p in enumerate(points):
        tangent=points[min(i+1,len(points)-1)]-points[max(0,i-1)]
        side=Vector((tangent.y,-tangent.x,0)).normalized()
        centerfloor=floor_at(p.x,p.y)
        rr['centerline'].append({'xy':[round(p.x,3),round(p.y,3)],'floor_z':None if centerfloor is None else round(centerfloor['z'],3)})
        for j in range(11):
            lateral=-1+j*.2;q=p+side*lateral;rr['sample_count']+=1
            floor=floor_at(q.x,q.y)
            xyz=[round(q.x,3),round(q.y,3),None if floor is None else round(floor['z'],3)]
            if floor is None:
                rr['missing_floor'].append({'position_m':xyz,'lateral_m':round(lateral,2)});continue
            if floor['z'] < -.01:
                rr['submerged_floor'].append({'position_m':xyz,'lateral_m':round(lateral,2),'floor_object':floor['object']})
            for body_z in [.1,1.0,1.9]:
                inside=inside_solid_tube(Vector((q.x,q.y,floor['z']+body_z)))
                if inside:
                    rr['inside_solid'].append({'position_m':xyz,'lateral_m':round(lateral,2),'body_height_m':body_z,'object':inside})
                    break
            start=Vector((q.x,q.y,floor['z']+.06))
            hit,n,idx,distance=obvh.ray_cast(start,Vector((0,0,1)),50)
            if hit is not None:
                clearance=hit.z-floor['z'];min_clearance=min(min_clearance,clearance)
                if clearance<2.0:
                    rr['obstructions'].append({'position_m':xyz,'lateral_m':round(lateral,2),
                                                'clearance_m':round(clearance,3),'object':onames[idx]})
    rr['min_clearance_m']=None if min_clearance==1e9 else round(min_clearance,3)
    rr['obstruction_counts']=dict(Counter(v['object'] for v in rr['obstructions']))
    rr['inside_solid_counts']=dict(Counter(v['object'] for v in rr['inside_solid']))
    rr['pass_sampled_2m_corridor']=not(rr['missing_floor'] or rr['submerged_floor'] or rr['obstructions'] or rr['inside_solid'])
    report['routes'].append(rr)

report['geometry_bounds']={}
for cn in ['01_GIANT_TREE','02_SHELTER_ARCHES','04_LEAF_BEDS']:
    points=[o.matrix_world@Vector(corner) for o in bpy.data.collections[cn].all_objects if o.type in {'MESH','CURVE'} for corner in o.bound_box]
    lo=[min(p[k] for p in points) for k in range(3)]
    hi=[max(p[k] for p in points) for k in range(3)]
    report['geometry_bounds'][cn]={'min_m':lo,'max_m':hi,'extent_m':[hi[k]-lo[k] for k in range(3)]}

# Full hero extent includes the giant tree, its own roots, and crown leaf meshes.
# Distant jungle and bed shelter leaves are explicitly excluded.
hero=list(bpy.data.collections['01_GIANT_TREE'].all_objects)+list(bpy.data.collections['02_SHELTER_ARCHES'].all_objects)
hero += [o for o in scene.objects if o.name.startswith('CROWN |')]
hero_points=[];highest_name=None;highest_z=-float('inf')
for ob in hero:
    if ob.type not in {'MESH','CURVE'}:continue
    eo=ob.evaluated_get(deps);me=eo.to_mesh()
    if me is None:continue
    world_points=[eo.matrix_world@v.co for v in me.vertices]
    hero_points.extend(world_points)
    top=max((p.z for p in world_points),default=-float('inf'))
    if top>highest_z:highest_z=top;highest_name=ob.name
    eo.to_mesh_clear()
lo=[min(p[k] for p in hero_points) for k in range(3)]
hi=[max(p[k] for p in hero_points) for k in range(3)]
report['hero_tree_including_crown']={'min_m':lo,'max_m':hi,'extent_m':[hi[k]-lo[k] for k in range(3)],
    'height_root_bottom_to_crown_top_m':hi[2]-lo[2],
    'crown_top_above_nominal_water_zero_m':hi[2],
    'highest_object':highest_name,'crown_mesh_count':sum(o.name.startswith('CROWN |') for o in hero),
    'excludes':'Distant jungle, bed shelter leaves, lighting, rain, mist.'}

report['warnings']=[]
if any(not im['packed'] for im in report['images']):report['warnings'].append('Not all image bytes are packed; .blend alone is not yet independently portable.')
for cam in report['cameras']:
    if cam['claimed_eye_height_m'] is not None:
        if cam['floor_beneath'] is None:report['warnings'].append('Eye camera has no nest-floor/path geometry directly beneath it; 1.65m is not a measured standing height.')
        elif abs(cam['height_above_actual_floor_m']-1.65)>.03:report['warnings'].append('Eye camera is not 1.65m above measured floor (see cameras).')
for r in report['routes']:
    if not r['pass_sampled_2m_corridor']:
        report['warnings'].append(r['name']+': sampled 2m corridor has obstructions or missing/submerged floor; see route details.')

report['input_unchanged_during_audit']=hashlib.sha256(input_path.read_bytes()).hexdigest()==input_sha256
if not report['input_unchanged_during_audit']:report['warnings'].append('Input file changed on disk during this inspection; rerun against stable file.')
out=ROOT/'checks'/'independent_audit.json'
out.write_text(json.dumps(report,indent=2)+'\n')
print('AUDIT_WARNINGS',json.dumps(report['warnings']))
print('AUDIT_IMAGES',json.dumps(report['images']))
print('AUDIT_LIGHTING',json.dumps(report['lighting']['states']))
print('AUDIT_CAMERAS',json.dumps(report['cameras']))
print('AUDIT_ROUTES',json.dumps([{k:v for k,v in r.items() if k not in {'centerline','missing_floor','submerged_floor','obstructions','inside_solid'}} | {'missing_floor_count':len(r['missing_floor']),'submerged_floor_count':len(r['submerged_floor'])} for r in report['routes']]))
print('AUDIT_GEOMETRY',json.dumps(report['geometry_bounds']))
print('AUDIT_FULL_HERO_TREE',json.dumps(report['hero_tree_including_crown']))
print('AUDIT_SHA256',input_sha256)
