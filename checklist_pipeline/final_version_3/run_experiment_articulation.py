"""Comparison experiments: 4 settings (view strategy × with/without reference images) × 5 rounds"""
import base64
import json
import math
import os
import random
import re
import subprocess
import time
from collections import defaultdict

from openai import OpenAI

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

API_KEY = os.environ.get("OPENAI_API_KEY", "")
BASE_URL = os.environ.get("OPENAI_BASE_URL", "https://api.gptoai.top/v1")
RECOGNITION_MODEL = os.environ.get("RECOGNITION_MODEL", "gemini-3.1-pro-preview")
ANALYSIS_MODEL = os.environ.get("ANALYSIS_MODEL", "gemini-3.1-pro-preview")
REFINE_MODEL = os.environ.get("REFINE_MODEL", "gemini-3.1-pro-preview")
BLENDER_PATH = os.environ.get("BLENDER_PATH", os.path.join(REPO_ROOT, "blender", "blender"))
IMAGE_DIR = os.environ.get("IMAGE_DIR", os.path.join(REPO_ROOT, "data", "steamer"))
EXPERIMENT_DIR = os.environ.get("EXPERIMENT_DIR", os.path.join(REPO_ROOT, "examples", "fix", "experiments_v2"))
MAX_ROUNDS = 5
CAMERA_SEED = "exp-compare-v1"

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

COARSE_PROMPT = """You are a 3D object structure analysis expert. Carefully observe the multi-view images and identify all parts and joints of the object.

Output JSON:
{
  "category": "object category",
  "parts": [
    {"name": "part name", "movable": true/false, "fixed_to": "parent part name or null", "description": "description"}
  ],
  "joints": [
    {
      "type": "revolute/prismatic/fixed",
      "parent_part": "parent part name",
      "child_part": "child part name",
      "axis": "x/y/z",
      "description": "e.g. lid rotates around x-axis to open"
    }
  ]
}"""

DECOMPOSE_PROMPT_TEMPLATE = """The object in the images has the following semantic parts:
{parts_desc}

Perform fine-grained visual decomposition of each part, listing the distinguishable sub-structures it consists of.

Rules:
1. Must decompose into basic sub-structures (diagonal rod, crossbar, support bracket, end cap, etc.)
2. List symmetric structures separately (left and right)
3. Annotate fixed_to
4. Use specific names, e.g. left_handle_connector_upper

Output JSON:
{{
  "parts": [
    {{
      "name": "sub-structure name (English)",
      "parent_semantic": "parent semantic part name",
      "movable": false,
      "fixed_to": "parent structure name or null",
      "description": "visual appearance description"
    }}
  ]
}}"""

BASE_VIEWS = [
    ("front_right", (3.5, -3.5, 2.5), (1.1, 0, 0.785)),
    ("front_left", (-3.5, -3.5, 2.5), (1.1, 0, -0.785)),
    ("back_right", (3.5, 3.5, 2.5), (1.1, 0, 2.356)),
    ("back_left", (-3.5, 3.5, 2.5), (1.1, 0, 3.927)),
]

SYNONYMS = {
    "conn": "connector",
    "support": "connector",
    "main": "body",
    "surface": "cover",
    "vessel": "body",
    "container": "body",
    "bowl": "body",
    "steam": "vent",
    "hole": "vent",
    "rim": "rim",
    "nub": "handle",
}


def create_chat_completion_with_retry(**kwargs):
    delays = [0, 10, 20, 40]
    last_error = None
    for delay in delays:
        if delay:
            time.sleep(delay)
        else:
            time.sleep(1.2)
        try:
            return client.chat.completions.create(**kwargs)
        except Exception as e:
            last_error = e
            text = str(e)
            name = e.__class__.__name__
            if ('429' not in text and 'RateLimit' not in name and '502' not in text and '503' not in text and '504' not in text and 'InternalServerError' not in name and 'APIStatusError' not in name):
                raise
    raise last_error


def call_vlm(model, image_paths, prompt, max_images=4):
    content = []
    for img_path in image_paths[:max_images]:
        with open(img_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        mime = "image/png" if img_path.lower().endswith(".png") else "image/jpeg"
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
    content.append({"type": "text", "text": prompt})
    response = create_chat_completion_with_retry(
        model=model,
        messages=[{"role": "user", "content": content}],
    )
    return response.choices[0].message.content.strip()


def extract_json(raw, default):
    try:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(raw[start:end])
    except Exception:
        pass
    return default


def normalize_token(token):
    token = token.lower()
    token = SYNONYMS.get(token, token)
    return token


def split_tokens(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1_\2", text or "")
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text)
    parts = [normalize_token(p) for p in text.lower().split("_") if p]
    return [p for p in parts if p not in {"part", "object", "mesh", "side"}]


def infer_side(tokens):
    for side in ["left", "right", "top", "bottom", "front", "back"]:
        if side in tokens:
            return side
    return "center"


def infer_parent(tokens, parent_semantic=""):
    pt = split_tokens(parent_semantic)
    tokens = tokens + pt
    if "lid" in tokens:
        return "lid"
    if "pot" in tokens:
        return "pot"
    return "main"


def infer_role(tokens):
    if "vent" in tokens:
        return "vent"
    if "rim" in tokens:
        return "rim"
    if "cover" in tokens or "surface" in tokens or "lid" in tokens and "handle" not in tokens and "connector" not in tokens:
        return "cover"
    if "bar" in tokens:
        return "bar"
    if "connector" in tokens:
        if "upper" in tokens:
            return "connector_upper"
        if "lower" in tokens:
            return "connector_lower"
        if "front" in tokens:
            return "connector_front"
        if "back" in tokens:
            return "connector_back"
        return "connector"
    if "handle" in tokens:
        return "handle"
    if "body" in tokens or "vessel" in tokens or "container" in tokens or "bowl" in tokens:
        return "body"
    return tokens[-1] if tokens else "part"


def canonical_name_for_part(part):
    name_tokens = split_tokens(part.get("name", ""))
    parent_tokens = split_tokens(part.get("parent_semantic", ""))
    side = infer_side(name_tokens + parent_tokens)
    parent = infer_parent(name_tokens, part.get("parent_semantic", ""))
    role = infer_role(name_tokens)
    if side == "center":
        return f"{parent}_{role}"
    return f"{parent}_{side}_{role}"


def recognize_two_stage(image_paths):
    raw = call_vlm(RECOGNITION_MODEL, image_paths, COARSE_PROMPT)
    coarse = extract_json(raw, {"parts": [], "joints": []})
    joints = coarse.get("joints", [])
    parts_desc = "\n".join(f"- {p['name']}: {p.get('description', '')}" for p in coarse.get("parts", []))
    raw2 = call_vlm(RECOGNITION_MODEL, image_paths, DECOMPOSE_PROMPT_TEMPLATE.format(parts_desc=parts_desc))
    fine_parts = extract_json(raw2, {"parts": []}).get("parts", [])
    return fine_parts, joints


def assign_canonical_parts(fine_parts):
    alias_map = {}
    assigned = []
    counts = defaultdict(int)
    for part in fine_parts:
        candidate = canonical_name_for_part(part)
        counts[candidate] += 1
        canonical = candidate if counts[candidate] == 1 else f"{candidate}_{counts[candidate]}"
        part = dict(part)
        part["canonical_name"] = canonical
        part["display_name"] = part["name"]
        part["canonical_fixed_to"] = None
        assigned.append(part)
        alias_map[part["name"]] = canonical

    for part in assigned:
        fixed_to = part.get("fixed_to")
        if isinstance(fixed_to, list):
            fixed_to = fixed_to[0] if fixed_to else None
        if fixed_to in alias_map:
            part["canonical_fixed_to"] = alias_map[fixed_to]
    return assigned, alias_map


def group_parts_by_branch(fine_parts):
    name_set = {p["canonical_name"] for p in fine_parts}
    children = defaultdict(list)
    roots = []
    for p in fine_parts:
        ft = p.get("canonical_fixed_to")
        if ft and ft in name_set:
            children[ft].append(p)
        else:
            roots.append(p)

    def collect_subtree(node):
        result = [node]
        for child in children.get(node["canonical_name"], []):
            result.extend(collect_subtree(child))
        return result

    def split_subtree(node, max_group_size=2):
        subtree = collect_subtree(node)
        if len(subtree) <= max_group_size or not children.get(node["canonical_name"]):
            return [(node["canonical_name"], subtree)]
        groups = [(node["canonical_name"], [node])]
        for child in children.get(node["canonical_name"], []):
            groups.extend(split_subtree(child, max_group_size=max_group_size))
        return groups

    groups = {}
    seen = set()
    for root in roots:
        for group_name, group_parts in split_subtree(root):
            key = tuple(sorted(p["canonical_name"] for p in group_parts))
            if key in seen:
                continue
            seen.add(key)
            groups[group_name] = group_parts
    return groups


def deterministic_jitter(round_idx):
    params = []
    for name, loc, rot in BASE_VIEWS:
        rng = random.Random(f"{CAMERA_SEED}:{round_idx}:{name}")
        radius_scale = 1.0 + rng.uniform(-0.05, 0.05)
        loc2 = tuple(round(v * radius_scale, 4) for v in loc)
        rot2 = (
            round(rot[0] + rng.uniform(math.radians(-2), math.radians(2)), 4),
            round(rot[1] + rng.uniform(math.radians(-1), math.radians(1)), 4),
            round(rot[2] + rng.uniform(math.radians(-3), math.radians(3)), 4),
        )
        params.append({"name": name, "location": loc2, "rotation": rot2})
    return params


def target_focused_views(round_idx):
    rng = random.Random(f"{CAMERA_SEED}:target:{round_idx}")
    base = [
        ("front", (3.2, -3.2, 2.2), (1.05, 0, 0.78)),
        ("right", (3.2, 0.0, 1.6), (1.2, 0, 1.57)),
    ]
    views = []
    for name, loc, rot in base:
        offset = rng.uniform(-0.12, 0.12)
        loc2 = (round(loc[0] * (1.0 + offset), 4), round(loc[1] * (1.0 + offset), 4), round(loc[2] * (1.0 + offset), 4))
        rot2 = (round(rot[0] + offset, 4), round(rot[1], 4), round(rot[2] + offset, 4))
        views.append({"name": f"{name}_direct", "location": loc2, "rotation": rot2})
        views.append({"name": f"{name}_offset", "location": (loc2[0], loc2[1] + 0.4, loc2[2]), "rotation": (rot2[0], rot2[1], rot2[2] + 0.2)})
    return views[:4]


def render_multiview(code, base_path, camera_params, high_contrast=True):
    paths = []
    for cam in camera_params:
        name = cam["name"]
        out = base_path.replace(".png", f"_{name}.png")
        color_setup = """
for obj in bpy.data.objects:
    if obj.type == 'MESH' and len(obj.data.materials) == 0:
        mat = bpy.data.materials.new(name='Material')
        mat.use_nodes = True
        mat.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (0.85, 0.1, 0.1, 1)
        mat.node_tree.nodes['Principled BSDF'].inputs[7].default_value = 0.2
        obj.data.materials.append(mat)
"""
        view_settings = ""
        if high_contrast:
            view_settings = """
bpy.context.scene.view_settings.view_transform = 'Standard'
bpy.context.scene.view_settings.exposure = 0.4
bpy.context.scene.render.film_transparent = False
"""
        script = f"""{code}
import bpy
import math
{color_setup}
{view_settings}

# Adaptive camera distance: compute based on object bounding box
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
if meshes:
    all_coords = []
    for o in meshes:
        for v in o.bound_box:
            all_coords.append(o.matrix_world @ __import__('mathutils').Vector(v))
    xs = [c.x for c in all_coords]; ys = [c.y for c in all_coords]; zs = [c.z for c in all_coords]
    size = max(max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs))
    center = (__import__('mathutils').Vector((sum(xs)/len(xs), sum(ys)/len(ys), sum(zs)/len(zs))))
    dist = size * 2.2
else:
    center = __import__('mathutils').Vector((0,0,0))
    dist = 7.0

_base_loc = {cam['location']}
_norm = math.sqrt(sum(v**2 for v in _base_loc))
_scale = dist / _norm if _norm > 0 else 1.0
_loc = tuple(v * _scale + c for v, c in zip(_base_loc, center))

bpy.ops.object.light_add(type='SUN', location=(5, 5, 5))
bpy.context.active_object.data.energy = 3
bpy.ops.object.light_add(type='AREA', location=(-3, -3, 3))
bpy.context.active_object.data.energy = 200
bpy.ops.object.camera_add(location=_loc)
cam = bpy.context.active_object
cam.rotation_euler = {cam['rotation']}
bpy.context.scene.camera = cam
bpy.context.scene.render.engine = 'CYCLES'
bpy.context.scene.cycles.samples = 64
bpy.context.scene.render.filepath = '{out}'
bpy.context.scene.render.resolution_x = 512
bpy.context.scene.render.resolution_y = 512
bpy.ops.render.render(write_still=True)
"""
        script_path = out.replace(".png", ".py")
        with open(script_path, "w") as f:
            f.write(script)
        result = subprocess.run([BLENDER_PATH, "--background", "--python", script_path], capture_output=True, text=True)
        if result.returncode == 0 and os.path.exists(out):
            paths.append(out)
        else:
            print(f"[ERROR] {name}: {(result.stderr or result.stdout)[-400:]}")
    return paths


def parse_blender_code_entities(code):
    entities = []
    current_primitive = None
    entity_by_var = {}
    primitive_re = re.compile(r"bpy\.ops\.mesh\.primitive_(\w+)_add\((.*)\)")
    assign_re = re.compile(r"^(\w+)\s*=\s*bpy\.context\.object")
    name_re = re.compile(r"^(\w+)\.name\s*=\s*['\"]([^'\"]+)['\"]")

    for line in code.splitlines():
        stripped = line.strip()
        m = primitive_re.search(stripped)
        if m:
            current_primitive = m.group(1)
            continue
        m = assign_re.match(stripped)
        if m:
            var = m.group(1)
            entity = {"var_name": var, "object_name": None, "primitive": current_primitive}
            entities.append(entity)
            entity_by_var[var] = entity
            continue
        m = name_re.match(stripped)
        if m and m.group(1) in entity_by_var:
            entity_by_var[m.group(1)]["object_name"] = m.group(2)

    for e in entities:
        tokens = split_tokens(e["var_name"]) + split_tokens(e.get("object_name") or "")
        e["tokens"] = sorted(set(tokens))
        token_set = set(e["tokens"])
        domain = 'lid' if 'lid' in token_set else 'main'
        side = 'left' if 'left' in token_set else 'right' if 'right' in token_set else 'center'
        if 'connector' in token_set or 'conn' in token_set or 'bracket' in token_set:
            role = 'connector'
        elif 'bar' in token_set or 'grip' in token_set or 'crossbar' in token_set:
            role = 'handle'
        elif 'vent' in token_set or 'hole' in token_set:
            role = 'vent'
        elif 'rim' in token_set:
            role = 'rim'
        elif 'body' in token_set or 'pot' in token_set or 'base' in token_set:
            role = 'body'
        else:
            role = 'other'
        e['domain'] = domain
        e['side'] = side
        e['role'] = role
    return entities


def classify_group(canonical_name):
    tokens = set(split_tokens(canonical_name))
    domain = 'lid' if 'lid' in tokens else 'main'
    side = 'left' if 'left' in tokens else 'right' if 'right' in tokens else 'center'
    if 'connector' in tokens:
        role = 'connector'
    elif 'handle' in tokens or 'bar' in tokens:
        role = 'handle'
    elif 'vent' in tokens:
        role = 'vent'
    elif 'rim' in tokens:
        role = 'rim'
    elif 'body' in tokens or 'cover' in tokens:
        role = 'body' if domain == 'pot' else 'cover'
    else:
        role = 'other'
    return domain, side, role


def map_groups_to_code(groups, entities):
    mappings = {}
    unresolved = {}
    for canonical_name, parts in groups.items():
        domain, side, role = classify_group(canonical_name)
        part_tokens = set(split_tokens(canonical_name))
        for p in parts:
            part_tokens.update(split_tokens(p.get("display_name", "")))

        filtered = []
        for e in entities:
            if domain != e['domain']:
                continue
            if side != 'center' and e['side'] not in {side, 'center'}:
                continue
            if role == 'connector' and e['role'] != 'connector':
                continue
            if role == 'handle' and e['role'] != 'handle':
                continue
            if role == 'vent' and e['role'] != 'vent':
                continue
            if role == 'rim' and e['role'] != 'rim':
                continue
            if role in {'body', 'cover'} and e['role'] not in {'body', 'other'}:
                continue
            filtered.append(e)

        scored = []
        for e in filtered:
            score = len(part_tokens.intersection(e['tokens']))
            side_bonus = 2 if side != 'center' and e['side'] == side else 0
            role_bonus = 3 if ((role == 'connector' and e['role'] == 'connector') or (role == 'handle' and e['role'] == 'handle') or (role == 'vent' and e['role'] == 'vent') or (role == 'rim' and e['role'] == 'rim')) else 0
            domain_bonus = 2 if e['domain'] == domain else 0
            total = score + side_bonus + role_bonus + domain_bonus
            if total > 0:
                scored.append((total, e))
        scored.sort(key=lambda x: (-x[0], x[1]['var_name']))

        targets = [
            {
                'var_name': e['var_name'],
                'object_name': e.get('object_name'),
                'primitive': e.get('primitive'),
                'score': score,
                'domain': e['domain'],
                'side': e['side'],
                'role': e['role'],
            }
            for score, e in scored[:4]
        ]
        if targets:
            mappings[canonical_name] = {
                'targets': targets,
                'mapping_confidence': targets[0]['score'],
                'group_class': {'domain': domain, 'side': side, 'role': role},
            }
        else:
            unresolved[canonical_name] = [p.get('display_name') for p in parts]
    return mappings, unresolved


def check_all_groups_geometry(groups, reference_images, render_paths, code_map, skill_hint=""):
    group_descs = []
    for group_name, parts in groups.items():
        part_descs = "\n".join(
            f"    - canonical={p['canonical_name']} | recognized={p['display_name']} | fixed_to={p.get('canonical_fixed_to', 'null')} | desc={p.get('description', '')}"
            for p in parts
        )
        mapping_desc = json.dumps(code_map.get(group_name, {"targets": [], "mapping_confidence": 0}), ensure_ascii=False)
        group_descs.append(f"[GROUP] {group_name}\n{part_descs}\n    BlenderTargets={mapping_desc}")

    skill_block = f"\n{skill_hint}\n" if skill_hint else ""
    prompt = f"""Compare the reference images (first 2) and rendered images (last 4, four viewpoints), and check the local geometry issues of all canonical groups at once.

{chr(10).join(group_descs)}
{skill_block}
Key checks:
1. Whether sub-parts truly contact and form continuous assemblies; do not just place them in parallel
2. wrong_anchor, parallel_separated, floating, interpenetration, symmetry_mismatch
3. Whether bracket/support parts correctly connect the main body to the outer grip/handle, forming a structurally sound assembly
4. Whether the shape, size, and orientation of each part matches the reference image

Output JSON:
{{
  "groups": {{
    "group_name": {{
      "overall_issue": "Summarize structural/assembly issues first; leave empty if no issue",
      "sub_parts": {{
        "canonical_part_name": {{
          "recognized_name": "",
          "shape_type_issue": "",
          "cross_section_issue": "",
          "size_issue": "",
          "position_issue": "",
          "structure_issue": "",
          "anchor_relation": "wrong_anchor/correct/unknown",
          "relative_position_issue": "parallel_separated/floating/detached/interpenetration/symmetry_mismatch/none",
          "suggested_adjustment": "One sentence describing which direction to move, what to connect to, or what assembly to form"
        }}
      }}
    }}
  }}
}}"""

    content = []
    for img in reference_images[:2]:
        with open(img, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})
    for rp in render_paths:
        with open(rp, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})
    content.append({"type": "text", "text": prompt})

    response = create_chat_completion_with_retry(
        model=ANALYSIS_MODEL,
        messages=[{"role": "user", "content": content}],
    )
    raw = response.choices[0].message.content.strip()
    parsed = extract_json(raw, {"groups": {}})
    result = {}
    for group_name in groups.keys():
        group_result = parsed.get("groups", {}).get(group_name, {})
        if not isinstance(group_result, dict):
            group_result = {"overall_issue": str(group_result), "sub_parts": {}}
        result[group_name] = group_result
    return result


def analyze_issues_to_code(all_issues, code_map, skill_hint=""):
    skill_block = f"\n{skill_hint}\n" if skill_hint else ""
    prompt = f"""You are only doing issue-to-code-variable mapping -- do NOT modify the code.

Below are structured geometry/assembly issues and the Blender variable candidates filtered by strong constraints.
Output JSON specifying which Blender variable to modify for each issue, with specific modification suggestions.

Strong constraints:
1. Issues about a specific role (connector/support/bracket) must map to variables of that same role, not to handle/grip variables
2. Issues about grip/handle parts must map to grip/handle variables, not to connector/bracket variables
3. Parts from different functional domains (e.g. lid vs body) must not cross-map
4. If candidates are unreliable, output confidence=low, but do not guess randomly
5. For multi-part assemblies (e.g. bracket + grip): each sub-part must connect to adjacent parts to form a continuous, structurally sound assembly
{skill_block}
Issues:
{json.dumps(all_issues, ensure_ascii=False, indent=2)}

Variable candidates:
{json.dumps(code_map, ensure_ascii=False, indent=2)}

Output JSON:
{{
  "edits": [
    {{"group": "...", "var_name": "...", "action": "location/scale/primitive/rotation", "confidence": "high/medium/low", "rationale": "..."}}
  ]
}}"""

    response = create_chat_completion_with_retry(
        model=ANALYSIS_MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = response.choices[0].message.content.strip()
    return extract_json(raw, {"edits": []})


def refine_code(code, all_issues, code_map, analysis_json, reference_images, render_paths, include_ref_images, skill_hint=""):
    issues_text = json.dumps(all_issues, ensure_ascii=False, indent=2)
    code_map_text = json.dumps(code_map, ensure_ascii=False, indent=2)
    analysis_text = json.dumps(analysis_json, ensure_ascii=False, indent=2)
    skill_block = f"\n{skill_hint}\n" if skill_hint else ""
    prompt = f"""Current Blender code:
```python
{code}
```

Variable candidate mapping:
{code_map_text}

Issue analysis (JSON):
{analysis_text}

Issue details:
{issues_text}

Fix requirements:
1. Prioritize modifications by variable name
2. Multi-part assemblies (brackets, supports, grips) must form continuous contact chains, not floating or parallel-separated parts
3. Maintain left-right symmetry for symmetric structures
4. Make only necessary changes
{skill_block}
Output only the complete corrected Python code."""

    if include_ref_images:
        content = []
        for img in reference_images[:2]:
            with open(img, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})
        for rp in render_paths:
            with open(rp, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})
        content.append({"type": "text", "text": prompt})
        response = create_chat_completion_with_retry(
            model=REFINE_MODEL,
            messages=[{"role": "user", "content": content}],
        )
    else:
        response = create_chat_completion_with_retry(
            model=REFINE_MODEL,
            messages=[{"role": "user", "content": prompt}],
        )

    result = response.choices[0].message.content.strip()
    if "```python" in result:
        start = result.find("```python") + 9
        end = result.find("```", start)
        return result[start:end].strip()
    if "```" in result:
        start = result.find("```") + 3
        end = result.find("```", start)
        return result[start:end].strip()
    return result


def load_skill_memory(exp_root: str) -> list:
    path = os.path.join(exp_root, "skill_memory.json")
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f).get("skills", [])


def save_skill_memory(exp_root: str, skills: list):
    path = os.path.join(exp_root, "skill_memory.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"version": 1, "skills": skills}, f, indent=2, ensure_ascii=False)


def retrieve_relevant_skills(skills: list, issues: dict, top_k: int = 5) -> list:
    active_issue_types = set()
    active_roles = set()
    for group_data in issues.values():
        for part_data in group_data.get("sub_parts", {}).values():
            t = part_data.get("relative_position_issue", "")
            if t and t != "none":
                active_issue_types.add(t)
            if part_data.get("anchor_relation") == "wrong_anchor":
                active_issue_types.add("wrong_anchor")

    def score(skill):
        s = skill.get("scope", {})
        type_hit = bool(active_issue_types & set(s.get("issue_types", [])))
        role_hit = bool(active_roles & set(s.get("part_roles", [])))
        return (type_hit * 2 + role_hit) * (1 + skill.get("hit_count", 0) * 0.1)

    ranked = sorted(skills, key=score, reverse=True)
    return [s for s in ranked[:top_k] if score(s) > 0]


def format_skills_for_prompt(skills: list) -> str:
    if not skills:
        return ""
    lines = ["Learned fix patterns (apply when relevant):"]
    for i, s in enumerate(skills, 1):
        lines.append(f"{i}. PATTERN: {s['pattern']}")
        lines.append(f"   SUGGESTION: {s['suggestion']}")
    return "\n".join(lines)


def extract_skills_from_round(issues: dict, analysis_json: dict, existing_skills: list) -> list:
    existing_patterns = [s["pattern"] for s in existing_skills]
    prompt = f"""Extract reusable fix patterns from one 3D repair round.

Issues observed:
{json.dumps(issues, indent=2, ensure_ascii=False)}

Code edit analysis:
{json.dumps(analysis_json, indent=2, ensure_ascii=False)}

Already known patterns (do NOT duplicate):
{json.dumps(existing_patterns, ensure_ascii=False)}

Extract 0-3 NEW reusable skills. Each must be a concrete, actionable pattern+suggestion pair.
Output JSON:
{{
  "new_skills": [
    {{
      "pattern": "one sentence describing the error pattern",
      "suggestion": "one sentence fix suggestion",
      "scope": {{
        "part_roles": ["..."],
        "issue_types": ["parallel_separated/floating/detached/interpenetration/symmetry_mismatch/wrong_anchor"]
      }}
    }}
  ]
}}"""
    response = create_chat_completion_with_retry(
        model=ANALYSIS_MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = response.choices[0].message.content.strip()
    return extract_json(raw, {"new_skills": []}).get("new_skills", [])


def load_start_code():
    code_dir = os.environ.get("START_CODE_DIR", os.path.join(REPO_ROOT, "examples", "fix", "code"))
    version_files = []
    for name in os.listdir(code_dir):
        m = re.match(r"v(\d+)_fixed\.py$", name)
        if m:
            version_files.append((int(m.group(1)), name))
    version = max(version_files)[0] if version_files else 2
    with open(os.path.join(code_dir, f"v{version}_fixed.py"), "r") as f:
        return version, f.read()


def run_experiment(exp_name, view_strategy, include_ref_images):
    exp_root = os.path.join(EXPERIMENT_DIR, exp_name)
    os.makedirs(exp_root, exist_ok=True)
    os.makedirs(os.path.join(exp_root, "code"), exist_ok=True)
    os.makedirs(os.path.join(exp_root, "logs"), exist_ok=True)

    start_version, current_code = load_start_code()
    reference_images = sorted([
        os.path.join(IMAGE_DIR, f) for f in os.listdir(IMAGE_DIR) if f.lower().endswith((".png", ".jpg", ".jpeg"))
    ])[:4]

    fine_parts = recognize_two_stage(reference_images)
    fine_parts, alias_map = assign_canonical_parts(fine_parts)
    groups = group_parts_by_branch(fine_parts)

    summary = {"exp": exp_name, "include_ref_images": include_ref_images, "view_strategy": view_strategy, "rounds": []}
    skill_memory = load_skill_memory(exp_root)
    prev_issues = {}

    for r in range(1, MAX_ROUNDS + 1):
        round_dir = os.path.join(exp_root, f"round_{r}")
        os.makedirs(round_dir, exist_ok=True)

        if view_strategy == "random":
            camera_params = deterministic_jitter(r)
        else:
            camera_params = target_focused_views(r)

        render_base = os.path.join(round_dir, f"render_v{start_version + r - 1}.png")
        render_paths = render_multiview(current_code, render_base, camera_params, high_contrast=True)

        entities = parse_blender_code_entities(current_code)
        code_map, unresolved_map = map_groups_to_code(groups, entities)

        relevant_skills = retrieve_relevant_skills(skill_memory, prev_issues)
        skill_block = format_skills_for_prompt(relevant_skills)

        issues = check_all_groups_geometry(groups, reference_images, render_paths, code_map, skill_hint=skill_block)
        analysis_json = analyze_issues_to_code(issues, code_map, skill_hint=skill_block)

        round_log = {
            "round": r,
            "start_version": start_version + r - 1,
            "camera_params": camera_params,
            "issues": issues,
            "analysis": analysis_json,
            "code_map": code_map,
            "unresolved_map": unresolved_map,
        }
        with open(os.path.join(round_dir, "round_log.json"), "w", encoding="utf-8") as f:
            json.dump(round_log, f, indent=2, ensure_ascii=False)

        time.sleep(30)
        current_code = refine_code(current_code, issues, code_map, analysis_json, reference_images, render_paths, include_ref_images, skill_hint=skill_block)

        code_path = os.path.join(exp_root, "code", f"v{start_version + r}_fixed.py")
        with open(code_path, "w") as f:
            f.write(current_code)

        render_base2 = os.path.join(round_dir, f"after_v{start_version + r}.png")
        render_multiview(current_code, render_base2, camera_params, high_contrast=True)

        new_skills = extract_skills_from_round(issues, analysis_json, skill_memory)
        for ns in new_skills:
            ns["id"] = f"skill_{len(skill_memory) + 1:03d}"
            ns["source_round"] = r
            ns["hit_count"] = 0
            skill_memory.append(ns)
        for s in relevant_skills:
            s["hit_count"] = s.get("hit_count", 0) + 1
        save_skill_memory(exp_root, skill_memory)
        prev_issues = issues

        summary["rounds"].append({"round": r, "code": code_path, "round_dir": round_dir})

    with open(os.path.join(exp_root, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    return summary


def main():
    os.makedirs(EXPERIMENT_DIR, exist_ok=True)
    experiments = [
        ("exp_A_withref", "random", True),
        ("exp_A_noref", "random", False),
        ("exp_B_withref", "target", True),
        ("exp_B_noref", "target", False),
    ]

    all_summary = []
    for name, view_strategy, include_ref in experiments:
        print(f"\n=== {name} ===")
        all_summary.append(run_experiment(name, view_strategy, include_ref))

    with open(os.path.join(EXPERIMENT_DIR, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(all_summary, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
