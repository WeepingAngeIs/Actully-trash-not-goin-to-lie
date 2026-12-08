"""Render the two saved blockout cameras without rewriting the .blend.

blender -b SilverSlugHomeworld_Blockout_v001.blend --python render_views.py
Optional -- --preview renders smaller review images. No post-production edits.
"""
import bpy,sys,json,time,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
scene=bpy.context.scene
path=Path(bpy.data.filepath)
before=hashlib.sha256(path.read_bytes()).hexdigest()
preview='--preview' in sys.argv
scene.render.engine='CYCLES'
scene.cycles.use_denoising=False
scene.cycles.samples=24 if preview else 128
scene.render.resolution_x=1600
scene.render.resolution_y=1000
scene.render.resolution_percentage=55 if preview else 100
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
receipt={'blender':bpy.app.version_string,'blend_sha256':before,'engine':'Cycles CPU','samples':scene.cycles.samples,'denoising':False,'post_production':False,'outputs':[]}
for label,name in [('Wide','CAMERA | Wide shoreline / whole giant tree'),('EyeLevel','CAMERA | Eye level / 1.65m above approach')]:
    scene.camera=bpy.data.objects[name]
    target=root/'renders'/('SilverSlug_'+label+('_preview' if preview else '')+'.png')
    scene.render.filepath=str(target)
    start=time.time();print('RENDER_BEGIN',label,flush=True)
    bpy.ops.render.render(write_still=True)
    receipt['outputs'].append({'file':str(target.relative_to(root)),'seconds':round(time.time()-start,2),'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'camera':name})
    print('RENDER_FINISHED',label,flush=True)
receipt['input_blend_unchanged']=before==hashlib.sha256(path.read_bytes()).hexdigest()
(root/'checks'/('preview_receipt.json' if preview else 'render_receipt.json')).write_text(json.dumps(receipt,indent=2)+'\n')
print('RENDER_RECEIPT',json.dumps(receipt),flush=True)
