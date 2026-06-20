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

# Pot body - slightly taller and less flat
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, -0.36))
pot_body = bpy.context.object
pot_body.name = 'PotBody'
pot_body.scale = (1.34, 1.34, 0.56)

# Lid cover - slightly smaller, thinner, and lowered closer to pot rim
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, 0.272))
lid = bpy.context.object
lid.name = 'Lid'
lid.scale = (1.16, 1.16, 0.0045)

# Lid handle supports - thicker and slightly taller for stronger support
bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.30, 0, 0.342))
lid_handle_left = bpy.context.object
lid_handle_left.name = 'LidHandleLeft'
lid_handle_left.scale = (0.095, 0.085, 0.052)

bpy.ops.mesh.primitive_cube_add(size=1, location=(0.30, 0, 0.342))
lid_handle_right = bpy.context.object
lid_handle_right.name = 'LidHandleRight'
lid_handle_right.scale = (0.095, 0.085, 0.052)

# Lid handle bar - thicker, slightly longer, and raised for better clearance
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.412))
lid_handle_bar = bpy.context.object
lid_handle_bar.name = 'LidHandleBar'
lid_handle_bar.scale = (0.78, 0.16, 0.065)

# Left side handle geometry - shortened and moved inward to connect cleanly
left_bar_center_x = -1.62
left_bar_half_len = 0.21
left_bar_radius = 0.065

bpy.ops.mesh.primitive_cylinder_add(
    vertices=32,
    radius=left_bar_radius,
    depth=left_bar_half_len * 2,
    location=(left_bar_center_x, 0, 0.04),
    rotation=(0, 1.5708, 0)
)
left_handle_bar = bpy.context.object
left_handle_bar.name = 'LeftHandleBar'

# Left handle end cap
bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.082,
    depth=0.11,
    location=(left_bar_center_x - left_bar_half_len - 0.055, 0, 0.04),
    rotation=(0, 1.5708, 0)
)
left_handle_end = bpy.context.object
left_handle_end.name = 'LeftHandleEnd'

# Left handle connectors - extended to truly bridge pot body and handle bar
left_handle_conn_upper = create_cylinder_between(
    'LeftHandleConnectorUpper',
    (-1.30, 0.20, 0.18),
    (left_bar_center_x + left_bar_half_len + 0.01, 0.20, 0.04),
    radius=0.050,
    vertices=24
)

left_handle_conn_lower = create_cylinder_between(
    'LeftHandleConnectorLower',
    (-1.30, -0.20, -0.14),
    (left_bar_center_x + left_bar_half_len + 0.01, -0.20, 0.04),
    radius=0.050,
    vertices=24
)

# Right side handle geometry - mirrored exactly from left
right_bar_center_x = 1.62
right_bar_half_len = 0.21
right_bar_radius = 0.065

bpy.ops.mesh.primitive_cylinder_add(
    vertices=32,
    radius=right_bar_radius,
    depth=right_bar_half_len * 2,
    location=(right_bar_center_x, 0, 0.04),
    rotation=(0, 1.5708, 0)
)
right_handle_bar = bpy.context.object
right_handle_bar.name = 'RightHandleBar'

# Right handle end cap
bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.082,
    depth=0.11,
    location=(right_bar_center_x + right_bar_half_len + 0.055, 0, 0.04),
    rotation=(0, 1.5708, 0)
)
right_handle_end = bpy.context.object
right_handle_end.name = 'RightHandleEnd'

# Right handle connectors - mirrored continuous bridge
right_handle_conn_upper = create_cylinder_between(
    'RightHandleConnectorUpper',
    (1.30, 0.20, 0.18),
    (right_bar_center_x - right_bar_half_len - 0.01, 0.20, 0.04),
    radius=0.050,
    vertices=24
)

right_handle_conn_lower = create_cylinder_between(
    'RightHandleConnectorLower',
    (1.30, -0.20, -0.14),
    (right_bar_center_x - right_bar_half_len - 0.01, -0.20, 0.04),
    radius=0.050,
    vertices=24
)

# Small lid vent - reduced and made more hole-like by embedding into lid
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=1, depth=2, location=(0.62, -0.28, 0.274))
lid_vent = bpy.context.object
lid_vent.name = 'LidVent'
lid_vent.scale = (0.018, 0.018, 0.0035)

# Small lid nub
bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.52, -0.12, 0.298))
lid_nub = bpy.context.object
lid_nub.name = 'LidNub'
lid_nub.scale = (0.028, 0.028, 0.008)