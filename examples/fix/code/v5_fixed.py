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

# Pot body - reduced height by about 20% to make it shorter and wider
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, -0.42))
pot_body = bpy.context.object
pot_body.name = 'PotBody'
pot_body.scale = (1.48, 1.48, 0.46)

# Lid cover - thickness reduced by about 50%
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=2, location=(0, 0, 0.44))
lid = bpy.context.object
lid.name = 'Lid'
lid.scale = (1.36, 1.36, 0.0175)

# Lid handle bar
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.61))
lid_handle_bar = bpy.context.object
lid_handle_bar.name = 'LidHandleBar'
lid_handle_bar.scale = (0.50, 0.08, 0.04)

# Lid handle supports - changed to thin cylinders
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.035, depth=0.22, location=(-0.26, 0, 0.50))
lid_handle_left = bpy.context.object
lid_handle_left.name = 'LidHandleLeft'

bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.035, depth=0.22, location=(0.26, 0, 0.50))
lid_handle_right = bpy.context.object
lid_handle_right.name = 'LidHandleRight'

# Left side handle bar - lengthened to clearly extend outside pot
bpy.ops.mesh.primitive_cylinder_add(
    vertices=32,
    radius=0.04,
    depth=1.50,
    location=(-2.35, 0, -0.02),
    rotation=(0, 1.5708, 0)
)
left_handle_bar = bpy.context.object
left_handle_bar.name = 'LeftHandleBar'

# Left side handle connectors - thin round cylinders
left_handle_conn_upper = create_cylinder_between(
    'LeftHandleConnectorUpper',
    (-1.40, 0.24, 0.18),
    (-1.68, 0.00, -0.02),
    radius=0.022,
    vertices=24
)

left_handle_conn_lower = create_cylinder_between(
    'LeftHandleConnectorLower',
    (-1.40, -0.24, -0.14),
    (-1.68, 0.00, -0.02),
    radius=0.022,
    vertices=24
)

# Left handle end cap
bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.055,
    depth=0.20,
    location=(-3.00, 0, -0.02),
    rotation=(0, 1.5708, 0)
)
left_handle_end = bpy.context.object
left_handle_end.name = 'LeftHandleEnd'

# Right side handle bar - lengthened to clearly extend outside pot
bpy.ops.mesh.primitive_cylinder_add(
    vertices=32,
    radius=0.04,
    depth=1.50,
    location=(2.35, 0, -0.02),
    rotation=(0, 1.5708, 0)
)
right_handle_bar = bpy.context.object
right_handle_bar.name = 'RightHandleBar'

# Right side handle connectors - thin round cylinders
right_handle_conn_upper = create_cylinder_between(
    'RightHandleConnectorUpper',
    (1.40, 0.24, 0.18),
    (1.68, 0.00, -0.02),
    radius=0.022,
    vertices=24
)

right_handle_conn_lower = create_cylinder_between(
    'RightHandleConnectorLower',
    (1.40, -0.24, -0.14),
    (1.68, 0.00, -0.02),
    radius=0.022,
    vertices=24
)

# Right handle end cap
bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.055,
    depth=0.20,
    location=(3.00, 0, -0.02),
    rotation=(0, 1.5708, 0)
)
right_handle_end = bpy.context.object
right_handle_end.name = 'RightHandleEnd'

# Small lid vent - ensured present
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=1, depth=2, location=(0.48, 0.14, 0.475))
lid_vent = bpy.context.object
lid_vent.name = 'LidVent'
lid_vent.scale = (0.03, 0.03, 0.012)

# Small lid nub
bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.50, -0.10, 0.46))
lid_nub = bpy.context.object
lid_nub.name = 'LidNub'
lid_nub.scale = (0.04, 0.04, 0.025)