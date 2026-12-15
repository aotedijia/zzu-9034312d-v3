# Experimental Apparatus & Technical Roadmap Skill (`experimental-apparatus-technical-route`)

An Agent-callable Skill for generating, source-preservingly editing, composing, and auditing **source-bound experimental apparatus schematics, numbered process workflows, multi-stream flow diagrams, phased technical roadmaps, biological spatial compartment diagrams (`figure03`), and 10-type pure-vector data charts** from primary research materials.

## Failure-Mode → Deterministic Guard Matrix

| Common Baseline Agent Failure | Deterministic Guard in This Skill | Verifiable Evidence Artifact |
|---|---|---|
| Hallucinated components, missing units, or invented operating parameters | Source-bound IR (`validate_apparatus.py`) checks `source_ref`, `qty`, `missing_params`, overcrowding & optional `--source-data` legend bijection | `apparatus_validation.json`, `provenance_map.json` |
| Reversed pipes, dangling arrows, port conflicts, or out-of-order step numbers | Fatal dangling-flow rejection + non-blocking advisory checks for port direction, monotonic step numbers & opposing material flows (`--strict` optional) | `apparatus_validation.json` |
| Conflating material, energy, signal, recycle, and waste lines | 4-stream + recycle/waste/interlock + biological compartment/relation visual grammar with distinct colors, dashing, geometric markers & `layer-insets` zoom callouts | Layered SVG (`layer-edges`, `layer-insets`, `layer-legend`) |
| Flat raster screenshot, garbled CJK fonts, or poor B&W print legibility | Pure SVG 1.1 `mm`-scaled output, `fc-list` CJK font discovery, zero-raster pure-vector heatmaps, 6-backend `PDF`/`PNG`/`TIFF`/`EPS` + 13-point grayscale contrast audit | `export_audit.json` (`within_journal_bounds`, `grayscale_contrast_sanity`, `no_raster_fake`) |
| Destructive redraw on edits or broken namespaces | Namespace-preserving `edit_apparatus_svg.py` (`update_text`, `update_step_number`, `update_flow_type`, `flip_edge_polarity`, `add_node`, `add_edge`, `sync_legend`) | `change_log.json` (`preserved_id_count`) |

## Script & Resource Inventory (Version, Path, Source, Dependencies, Usage Conditions)

| Path | Version | Source | Runtime Dependencies | Usage Condition |
|---|---|---|---|---|
| `SKILL.md` | 2.0.0 | Original (this Skill) | None | Agent entry point, Quick Mode Decision Table & execution playbook |
| `SUBMISSION.md` | 2.0.0 | Original | None | Structured Skill overview (Problem, Architecture & Verification) |
| `scripts/env_and_input_probe.py` | 1.1.0 | Original | Python 3.9+ stdlib | Step 0: inspect `/input/case.json`, `task.md`, fonts & backends |
| `scripts/source_extractor.py` | 1.1.0 | Original | stdlib + optional `pymupdf`/`pdfplumber`/`pdftotext`/`tesseract` | Step 1: faithful PDF/OCR, CSV/TSV/XLSX/JSON & SVG extraction |
| `scripts/validate_apparatus.py` | 2.0.0 | Original | Python 3.9+ stdlib | Fatal dangling/schema guard + non-blocking soft advisories (`--strict` optional) & `--source-data` legend sync |
| `scripts/render_apparatus.py` | 2.0.0 | Original | Python 3.9+ stdlib | Compile `apparatus_spec.json` → 7-layer `mm`-scaled P&ID/workflow/roadmap OR biological `compartment` SVG + `insets` + auto CJK fonts |
| `scripts/edit_apparatus_svg.py` | 2.0.0 | Original | Python 3.9+ stdlib | Namespace-preserving DOM editor (14 ops covering all 32 engineering & biological flow types + CJK fonts) |
| `scripts/render_data_chart.py` | 2.0.0 | Original | `matplotlib`, `numpy`, optional `pandas`/`openpyxl` | 10-type pure-vector source-bound charts (`bar`/`grouped_bar`/`stacked_bar`/`line`/`scatter`/`box`/`violin`/pure-vector `heatmap`/`volcano`/`dotplot`) + bidirectional `set_gid` provenance |
| `scripts/compose_multipanel.py` | 2.0.0 | Original | Python 3.9+ stdlib | Lossless multi-panel vector SVG composer with ID prefixing, height clamping & panel-label deduplication |
| `scripts/export_and_audit.py` | 2.0.0 | Original | `Pillow`, `numpy`, `pymupdf` + auto-detected CLI (`rsvg-convert`/`inkscape`/`chromium`/`gs`) | Multi-format export (`PDF`/`PNG`/`TIFF`/`EPS`) + 13-point publication & ITU-R BT.601 grayscale audit |
| `scripts/build_result_json.py` | 2.0.0 | Original | Python 3.9+ stdlib | Verify artifacts (SHA256) & assemble contract-safe `result.json` |
| `references/apparatus_presets.json` | 2.0.0 | Original | None | P&ID & biological glyphs, 32 flow/relation styles, stage & biological compartment palettes, journal/slide presets |
| `references/apparatus_and_route_grammar.md` | 2.0.0 | Original | None | Engineering apparatus, multi-stream flow, step numbering, roadmap & biological compartment visual rules |
| `references/apparatus_spec_template.json` | 1.0.0 | Original | None | Reusable blank starter template for `apparatus_spec.json` |
| `references/output_contract_guide.md` | 1.0.0 | Original | None | Harbor runtime & output contract reference |
| `references/troubleshooting.md` | 1.0.0 | Original | None | Deterministic handling for all 6 apparatus/workflow exception modes |
| `examples/minimal_apparatus_example/*` | 2.0.0 | Original (synthetic only) | Same as above | Illustrative walkthrough & labeled `sample_output_result_example.json` (NOT formal test outputs) |
| `tests/run_self_test.py` | 2.0.0 | Original | `matplotlib`, `numpy`, `Pillow`, `pymupdf` | Automated verification suite (Mode A1/A2/B/C/D + 13-point audit + CLI parity, runs in temporary directory) |

## Installation & Font Setup (Outside Preconfigured Harbor Containers)

```bash
pip install matplotlib numpy pillow pymupdf pdfplumber pandas openpyxl
sudo apt-get update && sudo apt-get install -y \
  librsvg2-bin poppler-utils ghostscript tesseract-ocr \
  fonts-liberation fonts-dejavu fonts-noto-cjk
```

## Quick Verification

```bash
python3 tests/run_self_test.py
```

See [examples/minimal_apparatus_example/README.md](examples/minimal_apparatus_example/README.md) for a minimal synthetic walkthrough.

## Scope & Limitations

- **In scope**: Experimental apparatus schematics, P&ID unit layouts, numbered operational workflows, multi-stream material/energy/signal/recycle/waste diagrams, phased research roadmaps, biological spatial compartment diagrams (for primary biological source cases such as `figure03`), source-preserving SVG edits, and 10-type pure-vector source-data charts.
- **Out of scope**: Numerical curve fitting/statistical modeling, scientific feasibility evaluation of experimental plans, and CAD 3D mechanical drafting.

## Local revision 1.2.1

The SKILL.md section on case-specific decisions documents the additional arguments and output checks. The new scripts/vector_heatmap.py helper draws individually addressable cells, verifies discrete legend labels where applicable, and uses the same Matplotlib dependency as render_data_chart.py. It is original code included in this directory. Chart records count from one after the header. Retain separate source tables, validation reports and mappings with the outputs. The rendered PDF is the reference for font size. Automatic fitting maximizes panel width within the preset and does not guarantee legibility.

Run python tests/run_self_test.py and python tests/regression.py with the listed Python dependencies. These synthetic checks exercise chart bindings, missing categories, marker changes, error handling and print scale. Audit warnings describe remaining issues and must be reviewed against each work order. Do not infer official benchmark results from these tests.

## Reproducing a public-data check

For an independent check, use the [Michelson optical experiment report](https://www.gutenberg.org/ebooks/11753), the section on the optical method and the 100 consecutive sets of observations from June 5 through July 2. Use the air speed column in its original order. Verify that the arithmetic mean rounds to the report's uncorrected mean. Distinguish this from the temperature-adjusted value and the vacuum estimate.

A heatmap check can use five consecutive blocks of 20 records, with position in the block on the horizontal axis. These blocks serve only to organize the display. Check every mapping entry against its own source row and confirm that the axis and color bar labels match the encoded fields. Inspect the editable drawing, edit a label and compare the untouched edges. Read the exported PDF at publication scale. This is local quality assurance with public historical data, independent of the official cases.
