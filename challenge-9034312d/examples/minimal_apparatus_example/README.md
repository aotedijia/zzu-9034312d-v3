# Minimal Apparatus & Workflow Example (SYNTHETIC EXAMPLE ONLY)

> **Important**: All files in this directory are **minimal synthetic examples** demonstrating the Skill's apparatus P&ID glyphs, numbered steps, multi-stream flows (material, energy, signal, recycle, waste), source-preserving SVG edit, and source-bound performance chart. They are **NOT** formal competition test cases or prepared answers.

## Files Included

- `sample_apparatus_source.md` — Synthetic fixed-bed catalytic reactor setup & 5-step operational protocol.
- `sample_apparatus_spec.json` — Illustrative `apparatus_spec.json` with 3 stages (`Feed & Metering`, `Reaction & Thermal Control`, `Separation & Online Analysis`), numbered steps `1`–`5`, `qty: 2` MFC badge, material/energy/signal/recycle/waste streams, and explicit missing-parameter uncertainty.
- `sample_edit_ops.json` — Illustrative source-preserving edit patch (`update_step_number`, `update_flow_type`, `update_text`).
- `sample_sensor_data.csv` & `sample_chart_spec.json` — Synthetic reactor temperature vs. conversion table and chart spec.
- `sample_output_result_example.json` — Labeled illustrative `result.json` output matching `scripts/build_result_json.py` (stamped `_example_notice`; NOT a formal test result).

## Quick Walkthrough

```bash
mkdir -p /tmp/apparatus_demo

python3 scripts/validate_apparatus.py \
  --spec examples/minimal_apparatus_example/sample_apparatus_spec.json \
  --out /tmp/apparatus_demo/validation.json

python3 scripts/render_apparatus.py \
  --spec examples/minimal_apparatus_example/sample_apparatus_spec.json \
  --out-svg /tmp/apparatus_demo/reactor_setup.svg \
  --out-provenance /tmp/apparatus_demo/provenance_map.json \
  --out-layout /tmp/apparatus_demo/layout_report.json

python3 scripts/export_and_audit.py \
  --svg /tmp/apparatus_demo/reactor_setup.svg \
  --out-pdf /tmp/apparatus_demo/reactor_setup.pdf \
  --out-png /tmp/apparatus_demo/reactor_setup.png \
  --preset nature_double \
  --out-audit /tmp/apparatus_demo/export_audit.json

python3 scripts/edit_apparatus_svg.py \
  --input-svg /tmp/apparatus_demo/reactor_setup.svg \
  --ops examples/minimal_apparatus_example/sample_edit_ops.json \
  --out-svg /tmp/apparatus_demo/reactor_setup_edited.svg \
  --out-changelog /tmp/apparatus_demo/change_log.json
```
