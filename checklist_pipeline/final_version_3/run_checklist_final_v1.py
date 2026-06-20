"""checklist-two-stage pipeline: geometry refine (5 rounds) + union refine (3 rounds) with checklist tracking."""
import base64
import json
import os
import sys
import time

for _k in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'all_proxy']:
    os.environ.pop(_k, None)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import run_experiment_articulation as exp
from articulation_render import render_animation_frames

DECOMPOSE_PROMPT_STRICT = """The object in the images has the following semantic parts:
{parts_desc}

Perform fine-grained visual decomposition. For each semantic part, identify ALL distinguishable sub-structures visible in the images.

Rules:
1. Parts with visible sub-structures MUST be decomposed (e.g. a tank → tank_body + tank_lid; a seat → seat_ring + seat_lid). Simple indivisible parts (e.g. a single knob or button) may remain as one item.
2. List symmetric structures separately (left_X and right_X)
3. Decompose into primitives: flat panel, cylinder, rod, bracket, cap, ring, knob, hinge, etc.
4. Use specific compound names, e.g. left_handle_upper_connector, tank_rear_panel
5. Set fixed_to to the immediate parent sub-structure name (not the semantic part name)

Output JSON:
{{
  "parts": [
    {{
      "name": "sub-structure name (English)",
      "parent_semantic": "parent semantic part name",
      "movable": false,
      "fixed_to": "parent sub-structure name or null",
      "description": "shape, size, position description"
    }}
  ]
}}"""


def recognize_two_stage(image_paths):
    raw = exp.call_vlm(exp.RECOGNITION_MODEL, image_paths, exp.COARSE_PROMPT)
    coarse = exp.extract_json(raw, {"parts": [], "joints": []})
    joints = coarse.get("joints", [])
    coarse_parts = coarse.get("parts", [])
    parts_desc = "\n".join(f"- {p['name']}: {p.get('description', '')}" for p in coarse_parts)

    fine_parts = []
    for attempt in range(3):
        raw2 = exp.call_vlm(exp.RECOGNITION_MODEL, image_paths, DECOMPOSE_PROMPT_STRICT.format(parts_desc=parts_desc))
        fine_parts = exp.extract_json(raw2, {"parts": []}).get("parts", [])
        if len(fine_parts) > len(coarse_parts):
            break
        print(f"  [recognize] attempt {attempt+1}: only {len(fine_parts)} fine parts, retrying...")

    return fine_parts, joints

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
INPUT_DIR = os.environ.get("INPUT_DIR", os.path.join(REPO_ROOT, "data", "eval", "image"))
OUT_DIR = os.environ.get("OUT_DIR", os.path.join(REPO_ROOT, "examples", "fix", "final-version-3"))
GEOMETRY_ROUNDS = 5
UNION_ROUNDS = 3
MAX_ROUNDS = GEOMETRY_ROUNDS + UNION_ROUNDS

HEADER = "import bpy\n\nbpy.ops.object.select_all(action='SELECT')\nbpy.ops.object.delete()\n\n"

APPEARANCE_PROMPT = """Observe the multi-view images of this object and generate Blender Python code to create it with high visual quality.

Requirements:
1. Use basic shapes (cylinder, cube, sphere) for each part
2. Each part: create, get reference via obj = bpy.context.object, name it via obj.name = "PartName"
3. Only use location and scale for geometry
4. No parenting, no constraints, no drivers
5. Output only the complete Python code."""

ARTICULATION_PROMPT = """Given this Blender Python code for an object's appearance:

```python
{code}
```

Recognized joints:
{joints_text}

Add articulation by appending to the code:
1. Set parent-child: child.parent = parent_obj (use the variable names already in the code)
2. Add LIMIT_ROTATION or LIMIT_LOCATION constraints for movable joints with appropriate axis limits in radians
3. Do NOT change any location/scale/shape — only add .parent and .constraints lines

Blender coordinate system: X=right, Y=forward(into screen), Z=up. Object front face points toward -Y.

Door/lid hinge rules (CRITICAL):
- Hinge Empty must be placed at the EDGE of the door (left edge for left-hinged, right edge for right-hinged, bottom edge for bottom-hinged)
- Hinge Empty rotation_euler=(pi/2, 0, 0) makes local Y = world Z (vertical axis) — correct for side-hinged doors
- Rotation range: min=0, max=+angle (ALWAYS positive for outward-opening). NEVER negative min.
- Example: left-hinged door opens to the left → min_y=0, max_y=1.5708

Prismatic (sliding) joint rules:
- Use owner_space='LOCAL', joint Empty rotation so local Y points outward (-Y world direction)
- Unlock Y: min_y=0, max_y=slide_distance

For objects with MULTIPLE movable parts (e.g. two doors, multiple drawers): add articulation for ALL of them.
4. Output only the complete Python code with articulation added."""

REFINE_ARTICULATION_PROMPT = """Given this Blender Python code:
```python
{code}
```

Recognized joints:
{joints_text}

Review and fix the articulation (.parent and .constraints) to correctly match the joints.
Do NOT modify any geometry (location, scale, shape).
Output only the complete Python code."""

REFINE_ARTICULATION_WITH_FEEDBACK_PROMPT = """Given this Blender Python code:
```python
{code}
```

Recognized joints:
{joints_text}

Specific articulation fixes to apply:
{articulation_edits_json}

Apply ONLY the listed articulation fixes (.parent and .constraints).
Do NOT modify any geometry (location, scale, shape).
CRITICAL: Only modify the joints explicitly listed in the fixes above. Do NOT change .parent or .constraints of any other object not mentioned in the fixes.
If action is "rebuild", call obj.constraints.clear() on that specific object first, then re-add correct constraints.
Blender coords: X=right, Y=forward, Z=up. Hinge Empty rotation_euler=(pi/2,0,0) → local Y = world Z (vertical).
Door rotation: min=0, max=+angle (ALWAYS positive). Hinge at door edge, not center.
Prismatic: owner_space='LOCAL', local Y outward, min_y=0, max_y=distance.
Output only the complete Python code."""

CHECKLIST_PROMPT = """You are analyzing a 3D object to create a quality checklist for a Blender code generation pipeline.

Reference images show the target object. Recognized parts and joints:
Parts: {parts_json}
Joints: {joints_json}

Create specific, verifiable goals the final code must achieve.
- geometry_goals: one item per distinct part or assembly relationship (shape, proportion, structural connections)
- articulation_goals: one item per joint (axis, direction, approximate range)

Output JSON:
{{
  "geometry_goals": [
    {{"id": "G1", "part": "part_name", "description": "specific verifiable goal", "status": "unresolved", "resolution_note": ""}}
  ],
  "articulation_goals": [
    {{"id": "A1", "joint": "joint_name", "description": "specific verifiable goal", "status": "unresolved", "resolution_note": ""}}
  ]
}}"""


def get_color_images(obj_id):
    d = os.path.join(INPUT_DIR, obj_id)
    return sorted([os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith('.png')])


def _fix_blender_api(code):
    import re
    code = code.replace("primitive_sphere_add", "primitive_uv_sphere_add")
    code = code.replace("inputs['Specular']", "inputs['Specular IOR Level']")
    code = code.replace('inputs["Specular"]', 'inputs["Specular IOR Level"]')
    loc_vars = set(re.findall(r'(\w+)\s*=\s*\w+\.constraints\.new\([\'"]LIMIT_LOCATION[\'"]\)', code))
    for var in loc_vars:
        for axis in ('x', 'y', 'z'):
            code = re.sub(
                rf'(\s*){re.escape(var)}\.use_limit_{axis}\s*=\s*True',
                lambda m, v=var, a=axis: f"{m.group(1)}{v}.use_min_{a} = True\n{m.group(1)}{v}.use_max_{a} = True",
                code
            )
    return code


def _extract_code(raw):
    for marker in ["```python", "```"]:
        if marker in raw:
            start = raw.find(marker) + len(marker)
            end = raw.find("```", start)
            return _fix_blender_api(raw[start:end].strip())
    return _fix_blender_api(raw.strip())


def _save_json(data, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _build_image_content(image_paths):
    content = []
    for p in image_paths:
        with open(p, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        mime = "image/png" if p.lower().endswith(".png") else "image/jpeg"
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
    return content


def generate_appearance_code(reference_images):
    raw = exp.call_vlm(exp.RECOGNITION_MODEL, reference_images, APPEARANCE_PROMPT)
    return _extract_code(raw)


def add_articulation(code, joints):
    prompt = ARTICULATION_PROMPT.format(
        code=code, joints_text=json.dumps(joints, ensure_ascii=False, indent=2))
    raw = exp.create_chat_completion_with_retry(
        model=exp.REFINE_MODEL,
        messages=[{"role": "user", "content": prompt}]
    ).choices[0].message.content.strip()
    return _extract_code(raw)


def refine_articulation(code, joints):
    prompt = REFINE_ARTICULATION_PROMPT.format(
        code=code, joints_text=json.dumps(joints, ensure_ascii=False, indent=2))
    raw = exp.create_chat_completion_with_retry(
        model=exp.REFINE_MODEL,
        messages=[{"role": "user", "content": prompt}]
    ).choices[0].message.content.strip()
    return _extract_code(raw)


def generate_checklist(reference_images, fine_parts, joints):
    prompt = CHECKLIST_PROMPT.format(
        parts_json=json.dumps(fine_parts, ensure_ascii=False, indent=2),
        joints_json=json.dumps(joints, ensure_ascii=False, indent=2),
    )
    raw = exp.call_vlm(exp.RECOGNITION_MODEL, reference_images[:4], prompt)
    return exp.extract_json(raw, {"geometry_goals": [], "articulation_goals": []})


def apply_checklist_updates(checklist, updates, new_geo_items, new_art_items):
    index = {item["id"]: item for item in checklist["geometry_goals"] + checklist["articulation_goals"]}
    for u in updates:
        if u["id"] in index:
            index[u["id"]]["status"] = u["status"]
            index[u["id"]]["resolution_note"] = u.get("resolution_note", "")
    g_next = max((int(i["id"][1:]) for i in checklist["geometry_goals"]), default=0) + 1
    for item in (new_geo_items or []):
        item["id"] = f"G{g_next}"
        g_next += 1
        checklist["geometry_goals"].append(item)
    a_next = max((int(i["id"][1:]) for i in checklist["articulation_goals"]), default=0) + 1
    for item in (new_art_items or []):
        item["id"] = f"A{a_next}"
        a_next += 1
        checklist["articulation_goals"].append(item)
    return checklist


def evaluate_with_checklist(render_paths, reference_images, checklist, prev_issues, groups, code_map):
    group_descs = []
    for group_name, parts in groups.items():
        part_descs = "\n".join(
            f"    - canonical={p['canonical_name']} | recognized={p['display_name']} | fixed_to={p.get('canonical_fixed_to','null')} | desc={p.get('description','')}"
            for p in parts
        )
        mapping_desc = json.dumps(code_map.get(group_name, {"targets": [], "mapping_confidence": 0}), ensure_ascii=False)
        group_descs.append(f"[GROUP] {group_name}\n{part_descs}\n    BlenderTargets={mapping_desc}")

    geo_goals = [g for g in checklist["geometry_goals"]]
    prompt = f"""Compare reference images (first 2) and rendered images (last {len(render_paths)}), evaluate geometry quality.

Current geometry checklist:
{json.dumps(geo_goals, ensure_ascii=False, indent=2)}

Previous round issues (for context):
{json.dumps(prev_issues, ensure_ascii=False, indent=2)}

Groups to check:
{chr(10).join(group_descs)}

Key checks:
1. Whether sub-parts truly contact and form continuous assemblies
2. wrong_anchor, parallel_separated, floating, interpenetration, symmetry_mismatch
3. Shape, size, and orientation of each part vs reference

Tasks:
1. Identify geometry issues for each group.
2. For each geometry checklist item, assess resolution status.
3. Add new items for newly observed problems not in checklist.

Output JSON:
{{
  "issues": {{
    "group_name": {{
      "overall_issue": "",
      "sub_parts": {{
        "canonical_part_name": {{
          "recognized_name": "",
          "shape_type_issue": "",
          "cross_section_issue": "",
          "size_issue": "",
          "position_issue": "",
          "structure_issue": "",
          "anchor_relation": "correct/wrong_anchor/unknown",
          "relative_position_issue": "none/parallel_separated/floating/detached/interpenetration/symmetry_mismatch",
          "suggested_adjustment": ""
        }}
      }}
    }}
  }},
  "checklist_updates": [
    {{"id": "G1", "status": "resolved/partially_resolved/unresolved", "resolution_note": ""}}
  ],
  "new_checklist_items": [
    {{"id": "G_NEW", "part": "", "description": "", "status": "unresolved", "resolution_note": ""}}
  ]
}}"""

    content = _build_image_content(reference_images[:2] + render_paths)
    content.append({"type": "text", "text": prompt})
    raw = exp.create_chat_completion_with_retry(
        model=exp.ANALYSIS_MODEL,
        messages=[{"role": "user", "content": content}],
    ).choices[0].message.content.strip()
    parsed = exp.extract_json(raw, {"issues": {}, "checklist_updates": [], "new_checklist_items": []})
    issues = {g: parsed.get("issues", {}).get(g, {}) for g in groups}
    return {
        "issues": issues,
        "checklist_updates": parsed.get("checklist_updates", []),
        "new_checklist_items": parsed.get("new_checklist_items", []),
    }


def reflect_with_checklist(issues, checklist, code_map):
    unresolved = [g for g in checklist["geometry_goals"] if g["status"] != "resolved"]
    prompt = f"""You are doing issue-to-code-variable mapping. Do NOT modify any code.

Geometry issues:
{json.dumps(issues, ensure_ascii=False, indent=2)}

Variable candidates:
{json.dumps(code_map, ensure_ascii=False, indent=2)}

Checklist (focus on unresolved/partially_resolved):
{json.dumps(unresolved, ensure_ascii=False, indent=2)}

Strong constraints:
1. Connector issues → connector variables only; handle issues → handle variables only
2. No cross-domain mapping (lid vs body)
3. Prioritize edits addressing unresolved checklist items

Output JSON:
{{
  "edits": [
    {{"group": "", "var_name": "", "action": "location/scale/primitive/rotation", "confidence": "high/medium/low", "rationale": "", "checklist_ref": "G1 or null"}}
  ]
}}"""
    raw = exp.create_chat_completion_with_retry(
        model=exp.ANALYSIS_MODEL,
        messages=[{"role": "user", "content": prompt}],
    ).choices[0].message.content.strip()
    return exp.extract_json(raw, {"edits": []})


def evaluate_union_with_checklist(static_paths, anima_paths, reference_images, checklist, prev_issues, groups, code_map):
    group_descs = []
    for group_name, parts in groups.items():
        part_descs = "\n".join(
            f"    - canonical={p['canonical_name']} | recognized={p['display_name']} | fixed_to={p.get('canonical_fixed_to','null')} | desc={p.get('description','')}"
            for p in parts
        )
        mapping_desc = json.dumps(code_map.get(group_name, {"targets": [], "mapping_confidence": 0}), ensure_ascii=False)
        group_descs.append(f"[GROUP] {group_name}\n{part_descs}\n    BlenderTargets={mapping_desc}")

    all_images = reference_images[:2] + static_paths[:4] + anima_paths[:6]
    prompt = f"""You are evaluating a 3D articulated object.
- Reference images (first 2): target appearance
- Static renders (next {len(static_paths[:4])}): current geometry from 4 viewpoints
- Animation frames (last {len(anima_paths[:6])}): articulation motion sequence

Full checklist:
{json.dumps(checklist, ensure_ascii=False, indent=2)}

Previous issues (for context):
{json.dumps(prev_issues, ensure_ascii=False, indent=2)}

Groups:
{chr(10).join(group_descs)}

Tasks:
1. Check geometry issues (same format as before).
2. When animation frames reveal interior structure (e.g. open door/lid), check if the interior is empty or missing expected components (walls, shelves, racks, etc.). Report missing interior parts as geometry_issues.
3. Check articulation issues: does motion match expected joint behavior?
4. Update ALL checklist items (geometry and articulation).
5. Add new items for newly discovered problems.

Output JSON:
{{
  "geometry_issues": {{
    "group_name": {{
      "overall_issue": "",
      "sub_parts": {{
        "canonical_part_name": {{
          "recognized_name": "",
          "shape_type_issue": "",
          "cross_section_issue": "",
          "size_issue": "",
          "position_issue": "",
          "structure_issue": "",
          "anchor_relation": "correct/wrong_anchor/unknown",
          "relative_position_issue": "none/parallel_separated/floating/detached/interpenetration/symmetry_mismatch",
          "suggested_adjustment": ""
        }}
      }}
    }}
  }},
  "articulation_issues": [
    {{
      "joint": "",
      "issue_type": "wrong_axis/wrong_range/wrong_direction/collision/no_motion/correct",
      "description": "",
      "suggested_fix": ""
    }}
  ],
  "checklist_updates": [
    {{"id": "G1 or A1", "status": "resolved/partially_resolved/unresolved", "resolution_note": ""}}
  ],
  "new_geo_items": [{{"id": "G_NEW", "part": "", "description": "", "status": "unresolved", "resolution_note": ""}}],
  "new_art_items": [{{"id": "A_NEW", "joint": "", "description": "", "status": "unresolved", "resolution_note": ""}}]
}}"""

    content = _build_image_content(all_images)
    content.append({"type": "text", "text": prompt})
    raw = exp.create_chat_completion_with_retry(
        model=exp.ANALYSIS_MODEL,
        messages=[{"role": "user", "content": content}],
    ).choices[0].message.content.strip()
    parsed = exp.extract_json(raw, {
        "geometry_issues": {}, "articulation_issues": [],
        "checklist_updates": [], "new_geo_items": [], "new_art_items": [],
    })
    geometry_issues = {g: parsed.get("geometry_issues", {}).get(g, {}) for g in groups}
    return {
        "geometry_issues": geometry_issues,
        "articulation_issues": parsed.get("articulation_issues", []),
        "checklist_updates": parsed.get("checklist_updates", []),
        "new_geo_items": parsed.get("new_geo_items", []),
        "new_art_items": parsed.get("new_art_items", []),
    }


def reflect_union_with_checklist(geometry_issues, articulation_issues, checklist, code_map):
    unresolved = [g for g in checklist["geometry_goals"] + checklist["articulation_goals"] if g["status"] != "resolved"]
    prompt = f"""Plan code modifications for a 3D articulated object. Do NOT write any code.

Geometry issues:
{json.dumps(geometry_issues, ensure_ascii=False, indent=2)}

Articulation issues:
{json.dumps(articulation_issues, ensure_ascii=False, indent=2)}

Variable candidates:
{json.dumps(code_map, ensure_ascii=False, indent=2)}

Checklist (focus on unresolved/partially_resolved):
{json.dumps(unresolved, ensure_ascii=False, indent=2)}

Output JSON:
{{
  "geometry_edits": [
    {{"group": "", "var_name": "", "action": "location/scale/primitive/rotation", "confidence": "high/medium/low", "rationale": ""}}
  ],
  "articulation_edits": [
    {{
      "joint": "",
      "action": "fix_axis/fix_range/fix_direction/fix_parent/rebuild",
      "target_var": "",
      "details": "",
      "confidence": "high/medium/low"
    }}
  ]
}}"""
    raw = exp.create_chat_completion_with_retry(
        model=exp.ANALYSIS_MODEL,
        messages=[{"role": "user", "content": prompt}],
    ).choices[0].message.content.strip()
    return exp.extract_json(raw, {"geometry_edits": [], "articulation_edits": []})


def refine_articulation_with_feedback(code, joints, articulation_edits):
    if not articulation_edits:
        return refine_articulation(code, joints)
    prompt = REFINE_ARTICULATION_WITH_FEEDBACK_PROMPT.format(
        code=code,
        joints_text=json.dumps(joints, ensure_ascii=False, indent=2),
        articulation_edits_json=json.dumps(articulation_edits, ensure_ascii=False, indent=2),
    )
    raw = exp.create_chat_completion_with_retry(
        model=exp.REFINE_MODEL,
        messages=[{"role": "user", "content": prompt}],
    ).choices[0].message.content.strip()
    return _extract_code(raw)


def run_checklist_two_stage(object_id, out_dir):
    print(f"\n{'='*60}\n{object_id}\n{'='*60}")
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(os.path.join(out_dir, "code"), exist_ok=True)

    reference_images = get_color_images(object_id)
    print(f"Color images: {len(reference_images)}")

    print("Recognizing parts...")
    fine_parts, joints = exp.recognize_two_stage(reference_images)
    fine_parts, alias_map = exp.assign_canonical_parts(fine_parts)
    groups = exp.group_parts_by_branch(fine_parts)
    print(f"Found {len(groups)} groups, {len(joints)} joints")

    _save_json({
        "fine_parts": fine_parts, "joints": joints,
        "groups": {k: [p["canonical_name"] for p in v] for k, v in groups.items()},
    }, os.path.join(out_dir, "recognition.json"))

    print("Generating checklist...")
    checklist = generate_checklist(reference_images, fine_parts, joints)
    _save_json(checklist, os.path.join(out_dir, "checklist.json"))
    print(f"Checklist: {len(checklist['geometry_goals'])} geometry goals, {len(checklist['articulation_goals'])} articulation goals")

    print("Stage 1: Generating appearance code...")
    appearance_code = HEADER + generate_appearance_code(reference_images)
    with open(os.path.join(out_dir, "v0_appearance.py"), "w") as f:
        f.write(appearance_code)

    print("Stage 2: Adding articulation...")
    current_code = HEADER + add_articulation(appearance_code, joints)
    with open(os.path.join(out_dir, "v0_initial.py"), "w") as f:
        f.write(current_code)

    summary = {"object_id": object_id, "joints_recognized": joints, "rounds": []}
    prev_issues = {}
    skill_memory = exp.load_skill_memory(out_dir)

    # Geometry rounds
    for r in range(1, GEOMETRY_ROUNDS + 1):
        round_start = time.time()
        round_dir = os.path.join(out_dir, f"round_{r}")
        os.makedirs(round_dir, exist_ok=True)
        print(f"\n  Round {r}/{MAX_ROUNDS} [geometry]")

        camera_params = exp.deterministic_jitter(r)
        static_paths = exp.render_multiview(current_code, os.path.join(round_dir, f"render_v{r-1}.png"), camera_params)

        entities = exp.parse_blender_code_entities(current_code)
        code_map, unresolved_map = exp.map_groups_to_code(groups, entities)

        relevant_skills = exp.retrieve_relevant_skills(skill_memory, prev_issues)
        skill_block = exp.format_skills_for_prompt(relevant_skills)
        if skill_block:
            print(f"  Injecting {len(relevant_skills)} skill(s)")

        eval_result = evaluate_with_checklist(static_paths, reference_images, checklist, prev_issues, groups, code_map)
        issues = eval_result["issues"]
        checklist = apply_checklist_updates(checklist, eval_result["checklist_updates"], eval_result["new_checklist_items"], [])
        _save_json(checklist, os.path.join(out_dir, "checklist.json"))

        analysis = reflect_with_checklist(issues, checklist, code_map)

        num_issues = sum(1 for g in issues.values() if g and g.get("overall_issue"))
        print(f"  Issues: {num_issues}")

        _save_json({
            "round": r, "phase": "geometry", "camera_params": camera_params,
            "issues": issues, "analysis": analysis,
            "code_map": code_map, "unresolved_map": unresolved_map,
            "checklist_snapshot": checklist,
        }, os.path.join(round_dir, "round_log.json"))

        time.sleep(30)
        refined = exp.refine_code(current_code, issues, code_map, analysis, reference_images, static_paths, include_ref_images=False, skill_hint=skill_block)
        current_code = HEADER + refine_articulation(refined, joints)

        with open(os.path.join(out_dir, "code", f"v{r}_fixed.py"), "w") as f:
            f.write(current_code)
        exp.render_multiview(current_code, os.path.join(round_dir, f"after_v{r}.png"), camera_params)

        new_skills = exp.extract_skills_from_round(issues, analysis, skill_memory)
        for ns in new_skills:
            ns["id"] = f"skill_{len(skill_memory) + 1:03d}"
            ns["source_round"] = r
            ns["hit_count"] = 0
            skill_memory.append(ns)
        for s in relevant_skills:
            s["hit_count"] = s.get("hit_count", 0) + 1
        exp.save_skill_memory(out_dir, skill_memory)

        prev_issues = issues
        elapsed = int(time.time() - round_start)
        summary["rounds"].append({"round": r, "phase": "geometry", "num_issues": num_issues, "elapsed_seconds": elapsed})
        print(f"  Done ({elapsed}s)")

    # Union rounds
    for r in range(GEOMETRY_ROUNDS + 1, MAX_ROUNDS + 1):
        round_start = time.time()
        round_dir = os.path.join(out_dir, f"round_{r}")
        os.makedirs(round_dir, exist_ok=True)
        print(f"\n  Round {r}/{MAX_ROUNDS} [union]")

        camera_params = exp.deterministic_jitter(r)
        static_paths = exp.render_multiview(current_code, os.path.join(round_dir, f"render_v{r-1}.png"), camera_params)
        anima_dir = os.path.join(round_dir, "animation")
        anima_paths, collisions = render_animation_frames(current_code, reference_images, anima_dir, exp)
        print(f"  Rendered: {len(static_paths)} static + {len(anima_paths)} animation frames")

        entities = exp.parse_blender_code_entities(current_code)
        code_map, unresolved_map = exp.map_groups_to_code(groups, entities)

        relevant_skills = exp.retrieve_relevant_skills(skill_memory, prev_issues)
        skill_block = exp.format_skills_for_prompt(relevant_skills)
        if skill_block:
            print(f"  Injecting {len(relevant_skills)} skill(s)")

        eval_result = evaluate_union_with_checklist(static_paths, anima_paths, reference_images, checklist, prev_issues, groups, code_map)
        checklist = apply_checklist_updates(checklist, eval_result["checklist_updates"], eval_result["new_geo_items"], eval_result["new_art_items"])
        _save_json(checklist, os.path.join(out_dir, "checklist.json"))

        reflect_result = reflect_union_with_checklist(eval_result["geometry_issues"], eval_result["articulation_issues"], checklist, code_map)

        num_geo = sum(1 for g in eval_result["geometry_issues"].values() if g and g.get("overall_issue"))
        num_art = sum(1 for a in eval_result["articulation_issues"] if a.get("issue_type") != "correct")
        print(f"  Geometry issues: {num_geo}, Articulation issues: {num_art}")

        _save_json({
            "round": r, "phase": "union", "camera_params": camera_params,
            "geometry_issues": eval_result["geometry_issues"],
            "articulation_issues": eval_result["articulation_issues"],
            "geometry_edits": reflect_result["geometry_edits"],
            "articulation_edits": reflect_result["articulation_edits"],
            "code_map": code_map, "unresolved_map": unresolved_map,
            "collisions": collisions,
            "checklist_snapshot": checklist,
        }, os.path.join(round_dir, "round_log.json"))

        time.sleep(30)
        refined_geo = exp.refine_code(
            current_code, eval_result["geometry_issues"], code_map,
            {"edits": reflect_result["geometry_edits"]},
            reference_images, static_paths, include_ref_images=False,
            skill_hint=skill_block,
        )
        # Union geometry rollback: only reject catastrophic regressions (tolerance=3)
        candidate_static = exp.render_multiview(refined_geo, os.path.join(round_dir, f"candidate_v{r}.png"), camera_params)
        if candidate_static:
            candidate_eval = evaluate_with_checklist(candidate_static, reference_images, checklist, prev_issues, groups, code_map)
            candidate_geo_num = sum(1 for g in candidate_eval["issues"].values() if g and g.get("overall_issue"))
            if candidate_geo_num > num_geo + 3:
                print(f"  [union rollback] geo candidate {candidate_geo_num} > {num_geo}+3, keeping geo")
                refined_geo = current_code
        all_art_correct = all(a.get("issue_type") in ("correct", "collision") for a in eval_result["articulation_issues"])
        if all_art_correct and not reflect_result["articulation_edits"]:
            current_code = HEADER + refined_geo
        else:
            current_code = HEADER + refine_articulation_with_feedback(refined_geo, joints, reflect_result["articulation_edits"])

        with open(os.path.join(out_dir, "code", f"v{r}_fixed.py"), "w") as f:
            f.write(current_code)
        exp.render_multiview(current_code, os.path.join(round_dir, f"after_v{r}.png"), camera_params)

        new_skills = exp.extract_skills_from_round(eval_result["geometry_issues"], reflect_result, skill_memory)
        for ns in new_skills:
            ns["id"] = f"skill_{len(skill_memory) + 1:03d}"
            ns["source_round"] = r
            ns["hit_count"] = 0
            skill_memory.append(ns)
        for s in relevant_skills:
            s["hit_count"] = s.get("hit_count", 0) + 1
        exp.save_skill_memory(out_dir, skill_memory)

        prev_issues = eval_result["geometry_issues"]
        elapsed = int(time.time() - round_start)
        summary["rounds"].append({"round": r, "phase": "union", "num_geo_issues": num_geo, "num_art_issues": num_art, "elapsed_seconds": elapsed})
        print(f"  Done ({elapsed}s)")

    _save_json(summary, os.path.join(out_dir, "summary.json"))
    print(f"\n✅ {object_id} done")
    return summary


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--ids", nargs="+", required=True)
    args = parser.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)
    for oid in args.ids:
        out = os.path.join(OUT_DIR, oid)
        if os.path.exists(os.path.join(out, "summary.json")):
            print(f"Skip {oid} (already done)")
            continue
        try:
            run_checklist_two_stage(oid, out)
        except Exception as e:
            import traceback; traceback.print_exc()
            print(f"\n❌ {oid} failed: {e}")
    print("\nAll done!")


if __name__ == "__main__":
    main()
