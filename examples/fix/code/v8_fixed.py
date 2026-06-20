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

# Pot body
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, -0.42))
pot_body = bpy.context.object
pot_body.name = 'PotBody'
pot_body.scale = (1.48, 1.48, 0.46)

# Lid cover - lowered and thinned to sit close to pot rim
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, 0.345))
lid = bpy.context.object
lid.name = 'Lid'
lid.scale = (1.33, 1.33, 0.012)

# Lid handle supports - shortened and thickened
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.045, depth=0.16, location=(-0.26, 0, 0.435))
lid_handle_left = bpy.context.object
lid_handle_left.name = 'LidHandleLeft'

bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.045, depth=0.16, location=(0.26, 0, 0.435))
lid_handle_right = bpy.context.object
lid_handle_right.name = 'LidHandleRight'

# Lid handle bar - wider, thicker, and slightly lower
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.515))
lid_handle_bar = bpy.context.object
lid_handle_bar.name = 'LidHandleBar'
lid_handle_bar.scale = (0.58, 0.10, 0.05)

# Left side handle bar - moved inward to connect with support rods
bpy.ops.mesh.primitive_cylinder_add(
    vertices=32,
    radius=0.04,
    depth=1.18,
    location=(-2.12, 0, 0.00),
    rotation=(0, 1.5708, 0)
)
left_handle_bar = bpy.context.object
left_handle_bar.name = 'LeftHandleBar'

# Left side handle connectors - endpoints adjusted to truly connect pot and handle bar
left_handle_conn_upper = create_cylinder_between(
    'LeftHandleConnectorUpper',
    (-1.43, 0.26, 0.16),
    (-1.53, 0.00, 0.00),
    radius=0.026,
    vertices=24
)

left_handle_conn_lower = create_cylinder_between(
    'LeftHandleConnectorLower',
    (-1.43, -0.26, -0.12),
    (-1.53, 0.00, 0.00),
    radius=0.026,
    vertices=24
)

# Left handle end cap
bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.055,
    depth=0.16,
    location=(-2.71, 0, 0.00),
    rotation=(0, 1.5708, 0)
)
left_handle_end = bpy.context.object
left_handle_end.name = 'LeftHandleEnd'

# Right side handle bar - mirrored and moved inward
bpy.ops.mesh.primitive_cylinder_add(
    vertices=32,
    radius=0.04,
    depth=1.18,
    location=(2.12, 0, 0.00),
    rotation=(0, 1.5708, 0)
)
right_handle_bar = bpy.context.object
right_handle_bar.name = 'RightHandleBar'

# Right side handle connectors - mirrored for symmetry and real connection
right_handle_conn_upper = create_cylinder_between(
    'RightHandleConnectorUpper',
    (1.43, 0.26, 0.16),
    (1.53, 0.00, 0.00),
    radius=0.026,
    vertices=24
)

right_handle_conn_lower = create_cylinder_between(
    'RightHandleConnectorLower',
    (1.43, -0.26, -0.12),
    (1.53, 0.00, 0.00),
    radius=0.026,
    vertices=24
)

# Right handle end cap
bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.055,
    depth=0.16,
    location=(2.71, 0, 0.00),
    rotation=(0, 1.5708, 0)
)
right_handle_end = bpy.context.object
right_handle_end.name = 'RightHandleEnd'

# Small lid vent - moved to front-right area and slightly reduced
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=1, depth=2, location=(0.56, -0.26, 0.378))
lid_vent = bpy.context.object
lid_vent.name = 'LidVent'
lid_vent.scale = (0.022, 0.022, 0.008)

# Small lid nub
bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.50, -0.10, 0.375))
lid_nub = bpy.context.object
lid_nub.name = 'LidNub'
lid_nub.scale = (0.04, 0.04, 0.020)