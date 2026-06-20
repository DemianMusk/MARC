"""Reusable articulation animation rendering module"""
import json, os, subprocess, math

ANALYZE_PROMPT = """The reference images show the target 3D object. Analyze the Blender Python code to identify ALL articulated joints.

```python
{code}
```

Priority for selection: doors/lids > drawers/sliders. Include ALL movable parts (e.g. both doors of a two-door fridge, all drawers).

Axis rules:
- LIMIT_ROTATION: unlocked axis (min != max) is the rotation axis
- LIMIT_LOCATION owner_space='LOCAL'/'WORLD': unlocked axis is slide axis
- LIMIT_LOCATION owner_space='CUSTOM' with space_object rotation_euler=(pi/2,0,0): local Z → world Y, report axis="y"

Output JSON:
{{
  "joints": [
    {{
      "var_name": "variable name in code",
      "object_name": "exact Blender object name string",
      "type": "revolute or prismatic",
      "axis": "x, y, or z in WORLD space",
      "rotation_direction": 1,
      "base_rotation": [rx, ry, rz],
      "base_location": [x, y, z],
      "max_translation": 0.3,
      "description": "what moves"
    }}
  ]
}}

Output only JSON"""


def analyze_joints(code, reference_images, exp):
    prompt = ANALYZE_PROMPT.format(code=code)
    raw = exp.call_vlm(exp.REFINE_MODEL, reference_images[:2], prompt)
    return exp.extract_json(raw, {"joints": []}).get("joints", [])


def build_animation_script(code, joint, frame_idx, out_path, cam_side=1):
    obj_name = joint.get("object_name") or joint["var_name"]
    jtype = joint["type"]
    axis = joint.get("axis", "x")
    ax_idx = {"x": 0, "y": 1, "z": 2}[axis]

    if jtype == "revolute":
        direction = joint.get("rotation_direction", 1)
        angle_rad = math.radians(45.0 * frame_idx) * direction
        move_code = (
            f'\nobj = bpy.data.objects.get("{obj_name}")\n'
            "if obj:\n"
            "    for c in list(obj.constraints):\n"
            "        if c.type == 'LIMIT_ROTATION': obj.constraints.remove(c)\n"
            f"    obj.rotation_euler[{ax_idx}] += {angle_rad}\n"
        )
    else:
        dist = joint.get("max_translation", 0.3) * frame_idx / 2.0
        base_loc = list(joint.get("base_location", [0, 0, 0]))
        base_loc[ax_idx] += dist
        # For prismatic joints using a joint Empty with LOCAL space + local Y as slide axis,
        # drive the Empty's location along its local Y instead of world axis.
        move_code = (
            f'\nobj = bpy.data.objects.get("{obj_name}")\n'
            "if obj:\n"
            "    for c in list(obj.constraints):\n"
            "        if c.type == 'LIMIT_LOCATION': obj.constraints.remove(c)\n"
            f"    local_y = obj.matrix_world.to_3x3() @ mathutils.Vector((0, {dist}, 0))\n"
            f"    base = mathutils.Vector(({base_loc[0]}, {base_loc[1]}, {base_loc[2]}))\n"
            "    obj.location = base + local_y\n"
        )

    side = cam_side
    if axis == "x":
        cam_dir = f"({0.5}, {-1.0 * side}, 0.4)"
    elif axis == "y":
        cam_dir = f"({1.0 * side}, {-0.5}, 0.4)"
    else:
        cam_dir = f"({0.6 * side}, {-0.6 * side}, 0.7)"

    camera_code = (
        "\nmeshes = [o for o in bpy.data.objects if o.type == 'MESH']\n"
        "if meshes:\n"
        "    all_coords = []\n"
        "    for o in meshes:\n"
        "        for v in o.bound_box:\n"
        "            all_coords.append(o.matrix_world @ mathutils.Vector(v))\n"
        "    xs = [c.x for c in all_coords]; ys = [c.y for c in all_coords]; zs = [c.z for c in all_coords]\n"
        "    size = max(max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs))\n"
        "    cx = sum(xs)/len(xs); cy = sum(ys)/len(ys); cz = sum(zs)/len(zs)\n"
        "    dist = size * 2.5\n"
        "else:\n"
        "    cx = cy = cz = 0; dist = 7.0\n"
        f"\nd = mathutils.Vector({cam_dir}).normalized()\n"
        "cam_loc = mathutils.Vector((cx, cy, cz)) + d * dist\n"
        "bpy.ops.object.light_add(type='SUN', location=(5,5,8))\n"
        "bpy.context.active_object.data.energy = 3\n"
        "bpy.ops.object.camera_add(location=cam_loc)\n"
        "cam = bpy.context.active_object\n"
        "target = bpy.data.objects.new('CamTarget', None)\n"
        "bpy.context.collection.objects.link(target)\n"
        "target.location = (cx, cy, cz)\n"
        "con = cam.constraints.new('TRACK_TO')\n"
        "con.target = target\n"
        "con.track_axis = 'TRACK_NEGATIVE_Z'\n"
        "con.up_axis = 'UP_Y'\n"
        "bpy.context.scene.camera = cam\n"
        "bpy.context.scene.render.engine = 'CYCLES'\n"
        "bpy.context.scene.cycles.samples = 64\n"
        f"bpy.context.scene.render.filepath = '{out_path}'\n"
        "bpy.context.scene.render.resolution_x = 512\n"
        "bpy.context.scene.render.resolution_y = 512\n"
        "bpy.ops.render.render(write_still=True)\n"
    )

    collision_code = (
        "\nfrom mathutils.bvhtree import BVHTree\n"
        "dg = bpy.context.evaluated_depsgraph_get()\n"
        f'moving_obj = bpy.data.objects.get("{obj_name}")\n'
        "if moving_obj:\n"
        "    def get_subtree(obj):\n"
        "        r = [obj]\n"
        "        for c in obj.children_recursive: r.append(c)\n"
        "        return r\n"
        "    moving_set = set(o.name for o in get_subtree(moving_obj))\n"
        "    moving_meshes = [o for o in get_subtree(moving_obj) if o.type == 'MESH']\n"
        "    static_meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.name not in moving_set]\n"
        "    for a in moving_meshes:\n"
        "        for b in static_meshes:\n"
        "            overlaps = BVHTree.FromObject(a, dg).overlap(BVHTree.FromObject(b, dg))\n"
        "            if overlaps:\n"
        '                print("COLLISION: " + a.name + " x " + b.name + " (" + str(len(overlaps)) + " triangles)")\n'
    )

    return code + "\n\nimport bpy, math, mathutils\n" + move_code + camera_code + collision_code


def render_animation_frames(code, reference_images, out_dir, exp):
    """Render 6 animation frames (front+back, 3 each), return (frame_paths, collisions)"""
    joints = analyze_joints(code, reference_images, exp)
    if not joints:
        return [], {}

    # Use up to 2 joints (prefer revolute); render 3 frames per joint from front view only
    selected = [j for j in joints if j["type"] == "revolute"] or joints
    selected = selected[:2]
    os.makedirs(out_dir, exist_ok=True)

    with open(os.path.join(out_dir, "joint.json"), "w") as f:
        json.dump({"selected": selected[0], "all": joints}, f, indent=2)

    frame_paths = []
    collisions = {}
    global_idx = 0
    for ji, joint in enumerate(selected):
        for cam_side, side_name in [(1, "front"), (-1, "back")]:
            for i in range(3):
                out_png = os.path.join(out_dir, f"anima_j{ji}_{side_name}_{i}.png")
                script = build_animation_script(code, joint, i, out_png, cam_side=cam_side)
                script_path = os.path.join(out_dir, f"anima_frame_j{ji}_{side_name}_{i}.py")
                with open(script_path, "w") as f:
                    f.write(script)
                result = subprocess.run(
                    [exp.BLENDER_PATH, "--background", "--python", script_path],
                    capture_output=True, text=True
                )
                if result.returncode == 0:
                    frame_paths.append(out_png)
                    cols = [l for l in (result.stdout + result.stderr).splitlines() if l.startswith("COLLISION:")]
                    if cols:
                        collisions[global_idx] = cols
                else:
                    print(f"  Animation frame j{ji}_{side_name}_{i} failed: {(result.stderr or result.stdout)[-200:]}")
                global_idx += 1

    return frame_paths, collisions
