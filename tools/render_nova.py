"""Render actual model views from the saved .blend, including a facial smoke pose.

blender -b Blender/Nova.blend --python tools/render_nova.py
"""
import bpy
from mathutils import Vector
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
scene=bpy.context.scene
scene.render.engine='BLENDER_EEVEE_NEXT'
scene.render.resolution_x=900
scene.render.resolution_y=1200
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.film_transparent=False
camera=scene.camera
camera.data.clip_end=5000
views=[
 ('Nova_ThreeQuarter',(2.65,-6,2.25),(0,0,.96),2.08),
 ('Nova_Front',(0,-6,1),(0,0,.96),2.08),
 ('Nova_Back',(0,6,1),(0,0,.96),2.08),
 ('Nova_Side',(6,0,1),(0,0,.96),2.08),
 ('Nova_Portrait',(1,-4,1.72),(0,0,1.54),.73),
 ('Nova_Expression',(1,-4,1.72),(0,0,1.54),.73),
]
for name,pos,target,scale in views:
    camera.location=pos
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale=scale
    if name=='Nova_Expression':
        keys=bpy.data.objects['NovaFace'].data.shape_keys.key_blocks
        keys['Blink'].value=1
        keys['vrc.v_aa'].value=.8
    scene.render.filepath=str(ROOT/'Previews'/f'{name}.png')
    bpy.ops.render.render(write_still=True)
    print('NOVA_RENDER_COMPLETE '+name,flush=True)
