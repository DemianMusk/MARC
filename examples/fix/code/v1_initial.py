import bpy

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Pot body
bpy.ops.mesh.primitive_cylinder_add(radius=1, depth=2, location=(0, 0, -0.35))
pot_body = bpy.context.object
pot_body.name = 'PotBody'
pot_body.scale = (1.35, 1.35, 0.95)

# Lid
bpy.ops.mesh.primitive_cylinder_add(radius=1, depth=2, location=(0, 0, 0.78))
lid = bpy.context.object
lid.name = 'Lid'
lid.scale = (1.42, 1.42, 0.14)

# Lid top handle base
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.02))
lid_handle_base = bpy.context.object
lid_handle_base.name = 'LidHandleBase'
lid_handle_base.scale = (0.48, 0.12, 0.06)

# Lid top handle arch left
bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.18, 0, 0.92))
lid_handle_left = bpy.context.object
lid_handle_left.name = 'LidHandleLeft'
lid_handle_left.scale = (0.05, 0.12, 0.10)

# Lid top handle arch right
bpy.ops.mesh.primitive_cube_add(size=1, location=(0.18, 0, 0.92))
lid_handle_right = bpy.context.object
lid_handle_right.name = 'LidHandleRight'
lid_handle_right.scale = (0.05, 0.12, 0.10)

# Left side handle bar
bpy.ops.mesh.primitive_cube_add(size=1, location=(-1.82, 0, 0.35))
left_handle_bar = bpy.context.object
left_handle_bar.name = 'LeftHandleBar'
left_handle_bar.scale = (0.34, 0.04, 0.04)

# Left side handle connector upper
bpy.ops.mesh.primitive_cube_add(size=1, location=(-1.48, 0.11, 0.42))
left_handle_conn_upper = bpy.context.object
left_handle_conn_upper.name = 'LeftHandleConnectorUpper'
left_handle_conn_upper.scale = (0.22, 0.04, 0.04)

# Left side handle connector lower
bpy.ops.mesh.primitive_cube_add(size=1, location=(-1.48, -0.11, 0.28))
left_handle_conn_lower = bpy.context.object
left_handle_conn_lower.name = 'LeftHandleConnectorLower'
left_handle_conn_lower.scale = (0.22, 0.04, 0.04)

# Left side handle end cap
bpy.ops.mesh.primitive_cube_add(size=1, location=(-2.14, 0, 0.35))
left_handle_end = bpy.context.object
left_handle_end.name = 'LeftHandleEnd'
left_handle_end.scale = (0.05, 0.18, 0.05)

# Right side handle bar
bpy.ops.mesh.primitive_cube_add(size=1, location=(1.82, 0, 0.35))
right_handle_bar = bpy.context.object
right_handle_bar.name = 'RightHandleBar'
right_handle_bar.scale = (0.34, 0.04, 0.04)

# Right side handle connector upper
bpy.ops.mesh.primitive_cube_add(size=1, location=(1.48, 0.11, 0.42))
right_handle_conn_upper = bpy.context.object
right_handle_conn_upper.name = 'RightHandleConnectorUpper'
right_handle_conn_upper.scale = (0.22, 0.04, 0.04)

# Right side handle connector lower
bpy.ops.mesh.primitive_cube_add(size=1, location=(1.48, -0.11, 0.28))
right_handle_conn_lower = bpy.context.object
right_handle_conn_lower.name = 'RightHandleConnectorLower'
right_handle_conn_lower.scale = (0.22, 0.04, 0.04)

# Right side handle end cap
bpy.ops.mesh.primitive_cube_add(size=1, location=(2.14, 0, 0.35))
right_handle_end = bpy.context.object
right_handle_end.name = 'RightHandleEnd'
right_handle_end.scale = (0.05, 0.18, 0.05)

# Small lid vent
bpy.ops.mesh.primitive_cylinder_add(radius=1, depth=2, location=(0.55, 0.18, 0.82))
lid_vent = bpy.context.object
lid_vent.name = 'LidVent'
lid_vent.scale = (0.05, 0.05, 0.02)

# Small lid nub
bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.52, -0.08, 0.83))
lid_nub = bpy.context.object
lid_nub.name = 'LidNub'
lid_nub.scale = (0.05, 0.05, 0.03)
