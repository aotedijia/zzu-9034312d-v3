---
name: experimental-apparatus-technical-route
description: Draw or edit experimental setups, process workflows and technical roadmaps from source files, including compartment layouts when the supplied material requires them. Verify SVG, chart evidence and print previews.
---

# Experimental Apparatus & Technical Roadmap Skill (`experimental-apparatus-technical-route`)

Turn real scientific source materials (PDFs, methods sections, apparatus lists, protocol steps, primary biological papers, tabular datasets, or existing SVGs) into **traceable, layered, editable vector apparatus schematics, numbered workflows, phased technical roadmaps, biological compartment diagrams, and pure-vector source-bound charts** with verified PDF/PNG/TIFF/EPS exports.

## Core Scientific Integrity Rules (Mandatory)

1. **Read actual input files first — never assume content from labels.** Always extract and inspect `/input/case.json`, `/input/task.md`, and the real source files (PDFs, CSV/XLSX tables, SVGs) before designing any diagram. When a case provides **primary biological sources (e.g., `figure03`)**, faithfully depict that biological system using `layout.mode: "compartment"` (`extracellular`, `membrane`, `cytoplasm`, `nucleus`, `mitochondria`) and biological entity/relation glyphs (`receptor`, `protein`, `kinase`, `gene`, `cell`, `ligand`, `phosphorylates`, `inhibits`, `translocates`, `transcribes`) — never inject fabricated engineering equipment!
2. **Trace every component, count, port, step number, and stream.** Bind `source_ref` (`file`, `location`, `evidence`) to every unit, `qty`, operating parameter (`°C`, `MPa`, `mL/min`, `W`), step number, and flow arrow. Never invent missing parameters or pipe connections; log gaps in `uncertainties` and mark unspecified links `flow_type: "unconfirmed"` (`[?]`).
3. **Differentiate all flow channels unambiguously.** Distinguish `material`/`feed`/`product` (solid blue/teal), `energy`/`heat`/`optical` (solid amber/orange), `signal`/`control`/`data` (dashed purple), `recycle`/`reflux`/`loop` (dashed green return arc), `waste`/`exhaust` (dashed vermilion), and `inhibits`/`interlock` (flat T-bar), plus full biological relation presets (`phosphorylates`, `binds`, `translocates`, `transcribes`, `converts`, `indirect`, `feedback_positive`, `feedback_negative`). Zero dangling arrows.
4. **Deliver genuinely editable pure-vector sources + real previews.** Output 7-layer editable SVG 1.1 with selectable `<text>`/`<tspan>`, explicit geometric P&ID/biological markers, automatic CJK font discovery (`fc-list`), exact journal physical dimensions (`mm`), pure-vector data charts (zero raster `<image>` heatmaps!), and real rendered PDF/PNG previews verified for grayscale print contrast.
5. **Preserve existing DOM structure on edit tasks.** Edit existing SVGs in place (`edit_apparatus_svg.py`) preserving layers, IDs, and external namespaces (`xlink`/`inkscape`/`sodipodi`/`rdf`), and emit before/after `change_log.json`.
6. **Budget discipline (64 requests / 900s).** Save a verified complete first pass early under `/app/output/` (SVG + PDF + PNG + `result.json`), inspect `export_audit.json` (and PNGs), then refine spacing or labels.

## Quick Mode Decision Table

| Case Requirement | Primary Pipeline | Key Deliverables |
|---|---|---|
| **A1. Apparatus / Workflow / Technical Roadmap** (`LR` or `TB` stages, P&ID glyphs, step badges, insets) | `validate_apparatus.py` → `render_apparatus.py` → `export_and_audit.py` | `<name>.svg`, `<name>.pdf`, `<name>.png`, `provenance_map.json`, `export_audit.json` |
| **A2. Biological Compartment / Mechanism (`figure03`)** (`layout.mode: "compartment"`, biological glyphs/arrows) | `validate_apparatus.py` → `render_apparatus.py` → `export_and_audit.py` | `<name>.svg`, `<name>.pdf`, `<name>.png`, `provenance_map.json`, `export_audit.json` |
| **B. Edit Existing SVG In Place** (`source-preserving edit`) | `source_extractor.py` → `edit_apparatus_svg.py` → `export_and_audit.py` | `<edited>.svg`, `<edited>.pdf`, `<edited>.png`, `change_log.json`, `export_audit.json` |
| **C. Pure-Vector Data Chart** (`bar`, `grouped_bar`, `stacked_bar`, `line`, `scatter`, `box`, `violin`, `heatmap`, `volcano`, `dotplot`) | `source_extractor.py` → `render_data_chart.py` → `export_and_audit.py --skip-export` | `<chart>.svg`, `<chart>.pdf`, `<chart>.png`, `data_mapping.json`, `export_audit.json` |
| **D. Combine Diagram + Chart** (multi-panel vector layout) | Mode A + Mode C → `compose_multipanel.py` → `export_and_audit.py` | `<combined>.svg`, `<combined>.pdf`, `<combined>.png`, `multipanel_manifest.json` |

## Skill Paths

```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
```

Workspace: `/app/work`. Final deliverables: `/app/output`.

---

## Step-by-Step Execution Playbook

### Step 0: Probe Environment, Input Contract & Fonts

```bash
python3 "$SKILL_DIR/scripts/env_and_input_probe.py" \
  --input-dir /input \
  --work-dir /app/work \
  --output-dir /app/output \
  --out /app/work/probe_report.json
```

Read `case_id`, `output_contract`, requested output filenames, input files, installed fonts, and export backends.

### Step 1: Extract Ground-Truth Evidence from Actual Source Files

```bash
# Primary PDF (text, tables, OCR fallback, PNG pages)
python3 "$SKILL_DIR/scripts/source_extractor.py" \
  --file /input/<source.pdf> \
  --render-pages-dir /app/work/pdf_pages \
  --out /app/work/extracted_pdf.json

# Source data table (CSV / TSV / XLSX / JSON)
python3 "$SKILL_DIR/scripts/source_extractor.py" \
  --file /input/<data.csv> \
  --out /app/work/extracted_data.json

# Existing SVG (for source-preserving edits)
python3 "$SKILL_DIR/scripts/source_extractor.py" \
  --file /input/<existing.svg> \
  --out /app/work/extracted_svg.json
```

### Step 2: Execute Required Mode(s)

#### Mode A1 & A2: Apparatus, Workflow, Technical Roadmap, or Biological Compartment Diagram

1. **Author `/app/work/apparatus_spec.json`** following [apparatus_and_route_grammar.md](references/apparatus_and_route_grammar.md) and [apparatus_spec_template.json](references/apparatus_spec_template.json):
   - `layout.mode`: default (`LR`/`TB` stage columns for engineering/roadmaps) or `"compartment"` (stacked horizontal biological zones: `extracellular` → `membrane` → `cytoplasm` → `nucleus` → `mitochondria`).
   - `stages` (or `phases`/`groups`/`compartments`/`panels`): ordered zones (`role`: `feed`, `reaction`, `separation`, `analysis`, `control`, `phase_1`..`phase_4`, `extracellular`, `membrane`, `cytoplasm`, `nucleus`, `mitochondria`, `default`).
   - `nodes` (or `components`/`steps`): `id`, `label`, `sublabel`, `component_type` (engineering: `reactor`, `tank`, `pump`, `valve`, `heater`, `condenser`, `filter`, `separator`, `column`, `sensor`, `detector`, `controller`, `source`, `output`, `waste_sink`, `step`, `decision`, `milestone`, `method`, `deliverable`; biological: `receptor`, `protein`, `kinase`, `ligand`, `molecule`, `gene`, `cell`, `tissue`, `complex`, `phenotype`, `metric`, `finding`), optional `step_number` (`"1"`, `"2a"`, `"2b"`), optional `qty`, `stage`, and `source_ref`.
   - `edges` (or `flows`/`connections`): `id`, `source`, `target`, `flow_type`, optional `source_port`/`target_port`, `label`, and `source_ref`.
   - Optional `insets`: local zoom callout boxes (`id`, `target_node`, `title`, `details[]`, `source_ref`).
   - `legend`, `annotations`, `uncertainties`.

2. **Validate Structure & Provenance BEFORE Rendering** (exits `0` on advisory warnings, `1` only on fatal un-renderable errors):

```bash
python3 "$SKILL_DIR/scripts/validate_apparatus.py" \
  --spec /app/work/apparatus_spec.json \
  --out /app/output/apparatus_validation.json
```

3. **Compile to 7-Layer Editable SVG (`mm`-scaled) + Provenance Map**:

```bash
python3 "$SKILL_DIR/scripts/render_apparatus.py" \
  --spec /app/work/apparatus_spec.json \
  --out-svg /app/output/<figure_name>.svg \
  --out-provenance /app/output/provenance_map.json \
  --out-layout /app/work/layout_report.json
```

#### Mode B: Source-Preserving SVG Edit (`source-preserving edit`)

Apply atomic DOM edits (`update_text`, `replace_text`, `update_step_number`, `update_flow_type`, `flip_edge_polarity`, `add_node`, `add_edge`, `sync_legend`, `update_style`, `update_attr`, `translate_element`, `add_annotation`, `remove_element`, `update_viewbox`) while preserving untouched layers, IDs, and namespaces:

```bash
python3 "$SKILL_DIR/scripts/edit_apparatus_svg.py" \
  --input-svg /input/<existing.svg> \
  --ops /app/work/edit_ops.json \
  --out-svg /app/output/<edited_figure>.svg \
  --out-changelog /app/output/change_log.json
```

#### Mode C: 10-Type Pure-Vector Source-Data Charting

Supports `bar`, `grouped_bar`, `stacked_bar`, `line`, `scatter`, `box`, `violin`, `heatmap` (pure vector rectangles, zero raster `<image>`!), `volcano`, `dotplot` with bidirectional `set_gid` ↔ source-row `data_mapping.json`:

```bash
python3 "$SKILL_DIR/scripts/render_data_chart.py" \
  --data /input/<source_data.csv> \
  --chart-spec /app/work/chart_spec.json \
  --out-prefix /app/output/<chart_name> \
  --out-mapping /app/output/data_mapping.json \
  --dpi 300
```

#### Mode D: Multi-Panel Lossless Vector Composition (Optional)

```bash
python3 "$SKILL_DIR/scripts/compose_multipanel.py" \
  --panel "a:/app/output/apparatus.svg" \
  --panel "b:/app/output/chart.svg" \
  --cols 0 \
  --preset nature_double \
  --out-svg /app/output/figure_combined.svg \
  --out-manifest /app/output/multipanel_manifest.json
```

### Step 3: Export PDF/PNG/TIFF/EPS Previews & Run 13-Point Publication + Grayscale Audit

```bash
python3 "$SKILL_DIR/scripts/export_and_audit.py" \
  --svg /app/output/<figure_name>.svg \
  --out-pdf /app/output/<figure_name>.pdf \
  --out-png /app/output/<figure_name>.png \
  --dpi 300 \
  --preset nature_double \
  --out-audit /app/output/export_audit.json
```

(Pass `--out-tiff` / `--out-eps` when requested; pass `--skip-export` for charts already exported by `render_data_chart.py`. Verify exact filenames required by `/input/case.json`.)

### Step 4: Assemble Contract-Verified `/app/output/result.json`

```bash
python3 "$SKILL_DIR/scripts/build_result_json.py" \
  --case-json /input/case.json \
  --status completed \
  --summary "<concise factual summary of apparatus/roadmap/chart deliverables and 13-point audit results>" \
  --editable-source /app/output/<figure_name>.svg \
  --export-file /app/output/<figure_name>.pdf \
  --export-file /app/output/<figure_name>.png \
  --validation-json /app/output/apparatus_validation.json \
  --provenance-json /app/output/provenance_map.json \
  --audit-json /app/output/export_audit.json \
  --out /app/output/result.json
```

## Case-specific decisions

- The packaging command above illustrates diagram generation. On chart-only runs use --data-mapping-json with the actual mapping path in place of diagram validation and provenance arguments. On edits pass --changelog-json with the actual log and preserve the input hash. Include only generated evidence files. Add case-specific fields using --extra-fields-json, then compare result.json with the actual output_contract, including nested fields. Preserve honest partial results if a required check cannot be resolved.
- Check the actual endpoint, label, source and legend together on every edited edge. Automatic polarity changes handle local explicit markers from this renderer. Inspect shared markers, CSS and transforms in external SVGs before editing. Never change a shared definition for a single intended edge.
- For long heatmap data specify x_col for columns, y_col for rows and value_col for color. The alternate form uses x_col for columns, group_col for rows and y_col for color. For wide tables use row_col and value_cols. Repeated coordinates require a documented aggregation choice. Compare displayed axis labels, units and color scale to the table. A missing value is distinct from zero.
- --cols 0 chooses the widest equal-width panels within the preset. Respect explicit layout constraints. Recheck minimum point size on the final PDF and inspect the PNG at delivery size. If small, shorten secondary text, increase type sizes and reflow. If a mandatory size remains unmet, set status partial. Print warnings are advisory unless required by the case.
- A nonzero packaging exit can leave a usable partial result. Read uncertainties and output_contract_check, correct the specific failure, then rerun affected steps. Do not repeat an unchanged failing command.

Use the validation report to distinguish draft warnings from unresolved scientific conflicts. A missing title need not interrupt rendering. Invalid ports, reversed process steps and missing categories require review before completion. Express intentional return flows as recycle or reflux where justified. Check that the rendered legend and the stream directions agree with the original. For a line joining replicate summaries, set replicate_mode to mean_sd only when a mean and sample SD are appropriate. Raw observations remain the default. Never combine precomputed uncertainties as if they were replicate observations.

## References

- [references/apparatus_and_route_grammar.md](references/apparatus_and_route_grammar.md) — Multi-stream flow channels, P&ID & biological glyphs, step numbering & roadmap rules.
- [references/apparatus_presets.json](references/apparatus_presets.json) — Engineering & biological component styles, flow presets, stage/compartment palettes, journal/slide dimensions.
- [references/apparatus_spec_template.json](references/apparatus_spec_template.json) — Reusable blank starter template.
- [references/output_contract_guide.md](references/output_contract_guide.md) — Harbor runtime & output contract reference.
- [references/troubleshooting.md](references/troubleshooting.md) — Deterministic handling for apparatus, biological compartment, chart & export failure modes.
- [examples/minimal_apparatus_example/README.md](examples/minimal_apparatus_example/README.md) — Synthetic illustrative walkthrough with labeled example output.
