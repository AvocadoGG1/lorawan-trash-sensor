"""Run in a separate Blender background process. Does not touch an open session."""
import bpy
from mathutils import Vector
from pathlib import Path

ROOT = Path(__file__).resolve().parent
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.length_unit = 'MILLIMETERS'

def material(name, color, roughness=.38):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color,1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color,1)
    shader.inputs['Roughness'].default_value = roughness
    return mat

teal = material('Printed teal polymer', (.015,.20,.165))
ground = material('Warm neutral backdrop', (.77,.78,.76), .85)

def load_part(filename, name, offset):
    bpy.ops.wm.stl_import(filepath=str(ROOT / filename))
    obj = bpy.context.object
    obj.name = name
    obj.scale = (.001,.001,.001)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.location = offset
    obj.data.materials.append(teal)
    mod = obj.modifiers.new('Small edge highlights - render only', 'BEVEL')
    mod.width = .00025
    mod.segments = 3
    mod.limit_method = 'ANGLE'
    obj['status'] = 'Estimated photo-based concept; dimensions not measured'
    return obj

body = load_part('body_usb_c.stl','USB-C body - estimated 80 x 86 x 32 mm',(0,0,0))
lid = load_part('lid.stl','Cover - print orientation',(.096,0,0))

bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.0003))
bpy.context.object.name = 'Studio ground - not part of enclosure'
bpy.context.object.data.materials.append(ground)

def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()

bpy.ops.object.camera_add(location=(-.135,-.18,.40))
cam = bpy.context.object
cam.name = 'Concept camera'
aim(cam,(.041,0,.009))
cam.data.type = 'ORTHO'
cam.data.ortho_scale = .225
cam.data.lens = 50
scene.camera = cam

for name,loc,power,size in [
    ('Large soft key',(-.1,-.10,.27),1.5,.20),
    ('Top fill',(.18,.10,.20),1,.16),
    ('Front fill',(-.20,-.13,.08),.35,.10)]:
    bpy.ops.object.light_add(type='AREA',location=loc)
    lamp = bpy.context.object
    lamp.name=name
    lamp.data.energy=power
    lamp.data.shape='DISK'
    lamp.data.size=size
    aim(lamp,(.04,0,0))

scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.78,.82,.85,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.4
scene.render.engine='CYCLES'
scene.cycles.samples=40
scene.cycles.use_denoising=True
scene.render.resolution_x=1600
scene.render.resolution_y=1150
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.filepath=str(ROOT/'enclosure_preview.png')
scene.view_settings.view_transform='AgX'
scene.view_settings.exposure=-.5
scene.render.film_transparent=False
bpy.context.preferences.filepaths.save_version=0
scene['design_status']='Unmeasured concept. See README.md. No validated electronics mounts.'

# Keep the editable meshes selected when the file is opened.
bpy.ops.object.select_all(action='DESELECT')
body.select_set(True)
lid.select_set(True)
bpy.context.view_layer.objects.active=body
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'enclosure_concept.blend'))
bpy.ops.render.render(write_still=True)
print('Saved model and rendered preview in', ROOT)
