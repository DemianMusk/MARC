# Final Version 3 Checklist Pipeline

This directory contains a self-contained copy of the `final_version_3` pipeline for generating articulated Blender objects from multi-view images and rendering final animation results.

## Contents

```text
checklist_pipeline/final_version_3/
  run_checklist_final_v1.py      # Main checklist two-stage generation pipeline
  run_experiment_articulation.py # VLM calls, rendering helpers, code refinement utilities
  articulation_render.py         # Final articulation animation frame renderer
examples/animation/
  render_final_animation.py      # Render final_result/animation_v* from generated code
examples/fix/code/               # Optional starter code directory used by run_experiment_articulation.py
requirements.txt
```

## Runtime Requirements

- Python 3.10+
- Blender executable
- Packages in `requirements.txt`
- OpenAI-compatible API endpoint and key

Install dependencies:

```bash
pip install -r requirements.txt
```

Set environment variables:

```bash
export OPENAI_API_KEY="your_api_key"
export OPENAI_BASE_URL="https://api.gptoai.top/v1"
export BLENDER_PATH="/path/to/blender"
```

Optional variables:

```bash
export RECOGNITION_MODEL="gemini-3.1-pro-preview"
export ANALYSIS_MODEL="gemini-3.1-pro-preview"
export REFINE_MODEL="gemini-3.1-pro-preview"
export INPUT_DIR="$(pwd)/data/eval/image"
export OUT_DIR="$(pwd)/examples/fix/final-version-3"
```

## Input Layout

The default input path is `data/eval/image`, with one directory per object:

```text
data/eval/image/ObjectCategory_12345/
  input1.png
  input2.png
  input3.png
  input4.png
```

## Run Pipeline

Run selected object IDs:

```bash
python checklist_pipeline/final_version_3/run_checklist_final_v1.py --ids Microwave_7263 Oven_101908
```

Outputs are written to `examples/fix/final-version-3` by default.

## Render Final Animation

Render the latest code version:

```bash
python examples/animation/render_final_animation.py examples/fix/final-version-3
```

Render a specific version such as `v8`:

```bash
python examples/animation/render_final_animation.py examples/fix/final-version-3 --versions v8
```

Each object's animation result is saved under:

```text
examples/fix/final-version-3/<ObjectId>/final_result/animation_v8/
```

## Notes

- API keys are read from environment variables and are not stored in source code.
- Paths are relative to this repository unless overridden by environment variables.
- Large generated outputs and image datasets should usually be committed selectively or managed with Git LFS.
