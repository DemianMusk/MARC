import bpy
from mathutils import Vector

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

def create_cylinder_between(name, p1, p2, radius=0.04, vertices=32):
    p1 = Vector(p1)
    p2 = Vector(p2)
    vec = p2 - p1
    length = vec.length
    mid = (p1 + p2) / 2

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=length,
        location=mid
    )
    obj = bpy.context.object
    obj.name = name

    up = Vector((0, 0, 1))
    quat = up.rotation_difference(vec.normalized())
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = quat
    return obj

# Pot body - slightly tapered / bucket-like
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, -0.18))
pot_body = bpy.context.object
pot_body.name = 'PotBody'
pot_body.scale = (1.48, 1.48, 0.72)

# Shape pot body for a mild taper
bpy.context.view_layer.objects.active = pot_body
pot_body.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='DESELECT')
bpy.ops.mesh.select_mode(type='VERT')
bpy.ops.object.mode_set(mode='OBJECT')

verts = pot_body.data.vertices
top_z = max(v.co.z for v in verts)
bottom_z = min(v.co.z for v in verts)

for v in verts:
    if abs(v.co.z - top_z) < 1e-4:
        v.select = True
    else:
        v.select = False

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.transform.resize(value=(1.08, 1.08, 1.0))
bpy.ops.mesh.select_all(action='DESELECT')
bpy.ops.object.mode_set(mode='OBJECT')

for v in verts:
    if abs(v.co.z - bottom_z) < 1e-4:
        v.select = True
    else:
        v.select = False

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.transform.resize(value=(0.90, 0.90, 1.0))
bpy.ops.object.mode_set(mode='OBJECT')

# Lid cover - lowered and thinned to sit close to pot rim
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, 0.62))
lid = bpy.context.object
lid.name = 'Lid'
lid.scale = (1.36, 1.36, 0.045)

# Lid handle bar - slightly larger/thicker
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.86))
lid_handle_bar = bpy.context.object
lid_handle_bar.name = 'LidHandleBar'
lid_handle_bar.scale = (0.48, 0.11, 0.055)

# Lid handle supports - thicker and taller for clearer connection
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.06, depth=0.30, location=(-0.24, 0, 0.74))
lid_handle_left = bpy.context.object
lid_handle_left.name = 'LidHandleLeft'

bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.06, depth=0.30, location=(0.24, 0, 0.74))
lid_handle_right = bpy.context.object
lid_handle_right.name = 'LidHandleRight'

# Left side handle geometry - ensure continuous assembly with brackets
left_grip_center = (-1.93, 0.00, 0.30)
left_grip_depth = 0.72
left_grip_radius = 0.055

bpy.ops.mesh.primitive_cylinder_add(
    vertices=32,
    radius=left_grip_radius,
    depth=left_grip_depth,
    location=left_grip_center,
    rotation=(0, 1.5708, 0)
)
left_handle_bar = bpy.context.object
left_handle_bar.name = 'LeftHandleBar'

left_handle_conn_upper = create_cylinder_between(
    'LeftHandleConnectorUpper',
    (-1.48, 0.34, 0.52),
    (-1.57, 0.00, 0.30),
    radius=0.04
)

left_handle_conn_lower = create_cylinder_between(
    'LeftHandleConnectorLower',
    (-1.48, -0.34, 0.08),
    (-1.57, 0.00, 0.30),
    radius=0.04
)

bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.07,
    depth=0.18,
    location=(-2.38, 0, 0.30),
    rotation=(0, 1.5708, 0)
)
left_handle_end = bpy.context.object
left_handle_end.name = 'LeftHandleEnd'

# Right side handle geometry - mirrored for symmetry and continuous assembly
right_grip_center = (1.93, 0.00, 0.30)
right_grip_depth = 0.72
right_grip_radius = 0.055

bpy.ops.mesh.primitive_cylinder_add(
    vertices=32,
    radius=right_grip_radius,
    depth=right_grip_depth,
    location=right_grip_center,
    rotation=(0, 1.5708, 0)
)
right_handle_bar = bpy.context.object
right_handle_bar.name = 'RightHandleBar'

right_handle_conn_upper = create_cylinder_between(
    'RightHandleConnectorUpper',
    (1.48, 0.34, 0.52),
    (1.57, 0.00, 0.30),
    radius=0.04
)

right_handle_conn_lower = create_cylinder_between(
    'RightHandleConnectorLower',
    (1.48, -0.34, 0.08),
    (1.57, 0.00, 0.30),
    radius=0.04
)

bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.07,
    depth=0.18,
    location=(2.38, 0, 0.30),
    rotation=(0, 1.5708, 0)
)
right_handle_end = bpy.context.object
right_handle_end.name = 'RightHandleEnd'

# Lid vent - make it a clear small circular through-hole using boolean difference
bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.05,
    depth=0.20,
    location=(-0.50, 0.16, 0.62)
)
lid_vent = bpy.context.object
lid_vent.name = 'LidVent'

bool_mod = lid.modifiers.new(name='LidVentBoolean', type='BOOLEAN')
bool_mod.operation = 'DIFFERENCE'
bool_mod.solver = 'EXACT'
bool_mod.object = lid_vent

bpy.context.view_layer.objects.active = lid
bpy.ops.object.modifier_apply(modifier=bool_mod.name)

# Keep vent object hidden after boolean so scene remains clean
lid_vent.hide_set(True)
lid_vent.hide_render = True

# Small lid nub
bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.52, -0.10, 0.66))
lid_nub = bpy.context.object
lid_nub.name = 'LidNub'
lid_nub.scale = (0.035, 0.035, 0.02)