"""Render final animation for the last code version of each object in an experiment directory.

Usage:
    python render_final_animation.py <experiment_dir> [color_image_dir]

Example:
    python examples/animation/render_final_animation.py examples/fix/final-version-3 --versions v8
"""
import json
import os
import sys

for k in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'all_proxy']:
    os.environ.pop(k, None)

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "checklist_pipeline", "final_version_3"))

import run_experiment_articulation as exp
from articulation_render import render_animation_frames

COLOR_IMAGE_DIR = os.environ.get("COLOR_IMAGE_DIR", os.path.join(REPO_ROOT, "data", "image"))
INPUT_DIR = os.environ.get("INPUT_DIR", os.path.join(REPO_ROOT, "data", "input"))
EVAL_DIR = os.environ.get("EVAL_DIR", os.path.join(REPO_ROOT, "data", "eval", "image"))


def get_reference_images(category):
    """Find reference images: try data/eval/image/<Category_*>, data/input/<category>, data/image/<category>."""
    # eval/image uses Category_ID format — find exact match by obj_name
    eval_d = os.path.join(EVAL_DIR, category)
    if os.path.exists(eval_d):
        imgs = sorted([os.path.join(eval_d, f) for f in os.listdir(eval_d) if f.lower().endswith('.png')])
        if imgs:
            return imgs
    for base in [INPUT_DIR, COLOR_IMAGE_DIR]:
        d = os.path.join(base, category)
        if os.path.exists(d):
            imgs = sorted([os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith('.png')])
            if imgs:
                return imgs
    return []


def get_latest_code(obj_dir):
    """Return path to the highest-versioned vN_fixed.py in obj_dir/code/."""
    code_dir = os.path.join(obj_dir, "code")
    if not os.path.exists(code_dir):
        return None
    files = sorted([f for f in os.listdir(code_dir) if f.endswith(".py")])
    return os.path.join(code_dir, files[-1]) if files else None


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("experiment_dir")
    parser.add_argument("--ids", nargs="*", default=None)
    parser.add_argument("--versions", nargs="*", default=None, help="e.g. v5 v6 v7")
    args = parser.parse_args()

    experiment_dir = args.experiment_dir.rstrip("/")
    print(f"Experiment: {experiment_dir}")

    obj_dirs = sorted([
        os.path.join(experiment_dir, d)
        for d in os.listdir(experiment_dir)
        if os.path.isdir(os.path.join(experiment_dir, d, "code"))
        and (args.ids is None or d in args.ids)
    ])

    if not obj_dirs:
        print("No object directories with code/ found.")
        sys.exit(1)

    for obj_dir in obj_dirs:
        obj_name = os.path.basename(obj_dir)
        category = obj_name.split("_")[0]

        reference_images = get_reference_images(obj_name) or get_reference_images(category)
        if not reference_images:
            print(f"  {obj_name}: no reference images, skipping")
            continue

        code_dir = os.path.join(obj_dir, "code")
        if args.versions:
            code_files = [os.path.join(code_dir, f"{v}_fixed.py") for v in args.versions
                          if os.path.exists(os.path.join(code_dir, f"{v}_fixed.py"))]
        else:
            code_files = [get_latest_code(obj_dir)] if get_latest_code(obj_dir) else []

        for code_path in code_files:
            ver = os.path.basename(code_path).replace("_fixed.py", "")
            out_dir = os.path.join(obj_dir, "final_result", f"animation_{ver}")
            os.makedirs(out_dir, exist_ok=True)
            print(f"\n  {obj_name} ({ver})")
            with open(code_path) as f:
                code = f.read()
            frame_paths, collisions = render_animation_frames(code, reference_images, out_dir, exp)
            n_col = sum(len(v) for v in collisions.values()) if isinstance(collisions, dict) else 0
            print(f"  Frames: {len(frame_paths)}, collisions: {n_col}")

    print("\nDone.")


if __name__ == "__main__":
    main()
