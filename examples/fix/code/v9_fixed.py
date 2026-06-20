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

# Pot body - slightly less wide and a bit taller to reduce squat look
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, -0.40))
pot_body = bpy.context.object
pot_body.name = 'PotBody'
pot_body.scale = (1.42, 1.42, 0.48)

# Lid cover - slightly smaller, thinner, and closer to pot rim
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, 0.315))
lid = bpy.context.object
lid.name = 'Lid'
lid.scale = (1.26, 1.26, 0.009)

# Lid handle supports - shortened and thickened so handle sits lower
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.060, depth=0.11, location=(-0.30, 0, 0.390))
lid_handle_left = bpy.context.object
lid_handle_left.name = 'LidHandleLeft'

bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.060, depth=0.11, location=(0.30, 0, 0.390))
lid_handle_right = bpy.context.object
lid_handle_right.name = 'LidHandleRight'

# Lid handle bar - wider, thicker, and lower
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.445))
lid_handle_bar = bpy.context.object
lid_handle_bar.name = 'LidHandleBar'
lid_handle_bar.scale = (0.68, 0.12, 0.06)

# Left side handle bar - shorter and moved inward to sit between connectors
bpy.ops.mesh.primitive_cylinder_add(
    vertices=32,
    radius=0.060,
    depth=0.70,
    location=(-1.84, 0, 0.00),
    rotation=(0, 1.5708, 0)
)
left_handle_bar = bpy.context.object
left_handle_bar.name = 'LeftHandleBar'

# Left side handle connectors - thickened and actually connect pot body to handle bar
left_handle_conn_upper = create_cylinder_between(
    'LeftHandleConnectorUpper',
    (-1.38, 0.24, 0.16),
    (-1.49, 0.24, 0.00),
    radius=0.045,
    vertices=24
)

left_handle_conn_lower = create_cylinder_between(
    'LeftHandleConnectorLower',
    (-1.38, -0.24, -0.12),
    (-1.49, -0.24, 0.00),
    radius=0.045,
    vertices=24
)

# Left handle end cap
bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.075,
    depth=0.14,
    location=(-2.26, 0, 0.00),
    rotation=(0, 1.5708, 0)
)
left_handle_end = bpy.context.object
left_handle_end.name = 'LeftHandleEnd'

# Right side handle bar - mirrored
bpy.ops.mesh.primitive_cylinder_add(
    vertices=32,
    radius=0.060,
    depth=0.70,
    location=(1.84, 0, 0.00),
    rotation=(0, 1.5708, 0)
)
right_handle_bar = bpy.context.object
right_handle_bar.name = 'RightHandleBar'

# Right side handle connectors - thickened and actually connect pot body to handle bar
right_handle_conn_upper = create_cylinder_between(
    'RightHandleConnectorUpper',
    (1.38, 0.24, 0.16),
    (1.49, 0.24, 0.00),
    radius=0.045,
    vertices=24
)

right_handle_conn_lower = create_cylinder_between(
    'RightHandleConnectorLower',
    (1.38, -0.24, -0.12),
    (1.49, -0.24, 0.00),
    radius=0.045,
    vertices=24
)

# Right handle end cap
bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.075,
    depth=0.14,
    location=(2.26, 0, 0.00),
    rotation=(0, 1.5708, 0)
)
right_handle_end = bpy.context.object
right_handle_end.name = 'RightHandleEnd'

# Small lid vent - moved farther to front-right and made slightly larger/deeper
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=1, depth=2, location=(0.74, -0.38, 0.342))
lid_vent = bpy.context.object
lid_vent.name = 'LidVent'
lid_vent.scale = (0.030, 0.030, 0.012)

# Small lid nub
bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.52, -0.12, 0.347))
lid_nub = bpy.context.object
lid_nub.name = 'LidNub'
lid_nub.scale = (0.04, 0.04, 0.018)