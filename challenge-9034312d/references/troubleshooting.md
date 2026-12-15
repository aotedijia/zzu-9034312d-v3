# Apparatus & Technical Roadmap Troubleshooting Playbook

Deterministic handling for all 6 failure modes evaluated under **Reliable Experience**:

## 1. Missing Component Parameters (`missing_parameter`)
- **Handling**: Never invent temperatures, pressures, flow rates, dimensions, or sample sizes absent from the source text. Omit unstated values from labels, tag `missing_params: ["pressure"]` if helpful, and log them in `uncertainties`.

## 2. Ambiguous Process Order or Unspecified Connections
- **Handling**: If the source text leaves step ordering or pipe direction ambiguous, use `flow_type: "unconfirmed"` (dotted line + `[?]` badge) and record the ambiguity verbatim in `uncertainties`. Never guess upstream/downstream polarity.

## 3. Port / Interface Conflicts
- **Handling**: `validate_apparatus.py` detects when an edge references invalid ports, when opposite-direction material flows collide on the same unit without an explicit recycle/loop tag, or when step numbers contradict edge direction (`step 3 -> step 1` on a non-recycle edge). Fix the IR before compiling.

## 4. Missing Fonts or CJK Box Glyphs (`□□□`)
- **Handling**: Run `env_and_input_probe.py` to detect installed Latin & CJK sans-serif fonts (`fc-list`) and emit a prioritized font-family stack. All arrows, valves, coils, T-bars, and step badges are drawn in pure SVG 1.1 geometry.

## 5. Export Backend Failures
- **Handling**: `export_and_audit.py` automatically traverses `rsvg-convert` → `inkscape` → `cairosvg` → `chromium` → `pymupdf` → `libreoffice` (+ Pillow LZW TIFF & `inkscape`/`pdftops`/`gs` EPS) and reports honest failure details if all backends fail.

## 6. Canvas Overflow & Overcrowded Layouts
- **Handling**: `render_apparatus.py` dynamically expands node boxes for wrapped text and aligns stage frames to exact journal `mm` widths. `export_and_audit.py` verifies `bbox_within_viewbox`, `node_overlap_check`, and PNG `border_dark_px` clipping automatically.
