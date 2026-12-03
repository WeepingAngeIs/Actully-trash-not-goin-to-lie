"""Render the reimported FBX in the source studio as an export appearance check."""
import bpy, math
from mathutils import Matrix
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for ob in list(bpy.data.objects):
    if ob.type=='MESH' and ob.parent and ob.parent.type=='ARMATURE':bpy.data.objects.remove(ob,do_unlink=True)
for ob in list(bpy.data.objects):
    if ob.type=='ARMATURE':bpy.data.objects.remove(ob,do_unlink=True)
bpy.ops.import_scene.fbx(filepath=str(ROOT/'Unity/NovaAvatar/Assets/Nova/Models/Nova.fbx'),use_anim=False)
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
for s,side in [(-1,'Right'),(1,'Left')]:
    pb=rig.pose.bones[side+'UpperArm']
    basis=rig.data.bones[side+'UpperArm'].matrix_local.to_3x3()
    pb.rotation_mode='QUATERNION'
    pb.rotation_quaternion=(basis.inverted()@Matrix.Rotation(s*math.radians(58),3,'Y')@basis).to_quaternion()
scene=bpy.context.scene
scene.render.engine='BLENDER_EEVEE_NEXT'
scene.render.resolution_x=900;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
scene.render.filepath=str(ROOT/'Previews/Nova_FBX_Roundtrip.png')
bpy.ops.render.render(write_still=True)
print('NOVA_EXPORTED_APPEARANCE_RENDERED')
