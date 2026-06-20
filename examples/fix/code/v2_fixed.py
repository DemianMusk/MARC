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

# Pot body - wider and shorter
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, -0.18))
pot_body = bpy.context.object
pot_body.name = 'PotBody'
pot_body.scale = (1.48, 1.48, 0.72)

# Lid cover - thinner
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, 0.82))
lid = bpy.context.object
lid.name = 'Lid'
lid.scale = (1.36, 1.36, 0.07)

# Lid handle bar
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.08))
lid_handle_bar = bpy.context.object
lid_handle_bar.name = 'LidHandleBar'
lid_handle_bar.scale = (0.42, 0.09, 0.045)

# Lid handle supports - thin cylinders, taller
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.045, depth=0.24, location=(-0.22, 0, 0.96))
lid_handle_left = bpy.context.object
lid_handle_left.name = 'LidHandleLeft'

bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.045, depth=0.24, location=(0.22, 0, 0.96))
lid_handle_right = bpy.context.object
lid_handle_right.name = 'LidHandleRight'

# Left side handle bar - round rod and moved outward
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.055, depth=0.95, location=(-2.02, 0, 0.30), rotation=(0, 1.5708, 0))
left_handle_bar = bpy.context.object
left_handle_bar.name = 'LeftHandleBar'

# Left side handle connectors - longer V-shaped rods
left_handle_conn_upper = create_cylinder_between(
    'LeftHandleConnectorUpper',
    (-1.42, 0.34, 0.52),
    (-1.82, 0.00, 0.30),
    radius=0.035
)

left_handle_conn_lower = create_cylinder_between(
    'LeftHandleConnectorLower',
    (-1.42, -0.34, 0.08),
    (-1.82, 0.00, 0.30),
    radius=0.035
)

# Left handle end cap
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.07, depth=0.22, location=(-2.50, 0, 0.30), rotation=(0, 1.5708, 0))
left_handle_end = bpy.context.object
left_handle_end.name = 'LeftHandleEnd'

# Right side handle bar - round rod and moved outward
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.055, depth=0.95, location=(2.02, 0, 0.30), rotation=(0, 1.5708, 0))
right_handle_bar = bpy.context.object
right_handle_bar.name = 'RightHandleBar'

# Right side handle connectors - longer V-shaped rods
right_handle_conn_upper = create_cylinder_between(
    'RightHandleConnectorUpper',
    (1.42, 0.34, 0.52),
    (1.82, 0.00, 0.30),
    radius=0.035
)

right_handle_conn_lower = create_cylinder_between(
    'RightHandleConnectorLower',
    (1.42, -0.34, 0.08),
    (1.82, 0.00, 0.30),
    radius=0.035
)

# Right handle end cap
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.07, depth=0.22, location=(2.50, 0, 0.30), rotation=(0, 1.5708, 0))
right_handle_end = bpy.context.object
right_handle_end.name = 'RightHandleEnd'

# Small lid vent - keep present
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=1, depth=2, location=(0.52, 0.16, 0.86))
lid_vent = bpy.context.object
lid_vent.name = 'LidVent'
lid_vent.scale = (0.028, 0.028, 0.018)

# Small lid nub
bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.50, -0.10, 0.86))
lid_nub = bpy.context.object
lid_nub.name = 'LidNub'
lid_nub.scale = (0.04, 0.04, 0.025)