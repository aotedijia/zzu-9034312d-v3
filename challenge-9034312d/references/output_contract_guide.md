# Harbor Runtime & Apparatus/Roadmap Output Contract

## 1. Execution Paths & Budget Discipline

- **Installed Skill location**: `/skills/weekly-skill` (locally overrideable via `SKILL_DIR`).
- **Inputs**: `/input/case.json`, `/input/task.md`, and primary source materials (PDFs, methods sections, apparatus BOMs, CSV/TSV/XLSX tables, existing SVGs) under `/input/`.
- **Workspace**: `/app/work`.
- **Final deliverables**: `/app/output` (editable layered `.svg`, rendered `.pdf`/`.png` and optional `.tiff`/`.eps`, `provenance_map.json`, `change_log.json`, `data_mapping.json`, `export_audit.json`, `result.json`).
- **Budget**: 64 requests, 900 seconds, 16384 tokens/response. Produce a verified first pass early and refine incrementally.

## 2. Source-First Ground Truth

1. Always read actual files in `/input/` before drafting any unit, pipe, step, or chart — never assume domain content from labels (e.g., if `figure03` is biological, follow the primary biological paper faithfully rather than forcing chemistry apparatus labels).
2. Never fabricate missing operating parameters (`°C`, `MPa`, `mL/min`, `W`), missing pipe connections, or synthetic chart numbers; document gaps honestly in `uncertainties`.
3. Match exact filenames and `output_contract` fields declared in `/input/case.json` and verify every file on disk via `build_result_json.py`.
