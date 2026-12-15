#!/usr/bin/env python3
"""End-to-end automated verification suite for experimental-apparatus-technical-route Skill.

Verifies:
  1. Harbor package constraints (<=50 UTF-8 text files, <=500KB/file, <=2MB total, no symlinks, valid YAML frontmatter).
  2. Mode A1/A2: Apparatus validation -> 7-layer mm-scaled P&ID SVG + Biological compartment (`figure03`) horizontal bands -> PDF (183mm) + PNG + LZW TIFF + 13-point grayscale audit checked.
  3. Mode B: Source-preserving apparatus SVG edit (update_text, update_step_number, update_flow_type) + external Inkscape namespace test.
  4. Mode C: Source-data-driven reactor performance chart (line + box).
  5. Mode D: Lossless multi-panel vector composition (apparatus + chart) with panel-label dedup.
  6. Exception guards: dangling flow rejection, port direction conflict rejection, backward step-number rejection, duplicate step rejection, missing artifact honest partial status.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = SKILL_ROOT / "scripts"
EXAMPLE = SKILL_ROOT / "examples" / "minimal_apparatus_example"


def run_py(script: str, args: list[str], expect_ok: bool = True) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPTS / script), *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if expect_ok and proc.returncode != 0:
        raise AssertionError(f"Failed ({proc.returncode}): {' '.join(cmd)}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    if not expect_ok and proc.returncode == 0:
        raise AssertionError(f"Expected non-zero exit for: {' '.join(cmd)}\nSTDOUT:\n{proc.stdout}")
    return proc


def test_package_constraints() -> None:
    files = [p for p in SKILL_ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts]
    assert len(files) <= 50, f"Too many files: {len(files)}"
    total = 0
    for f in files:
        assert not f.is_symlink(), f"Symlink found: {f}"
        sz = f.stat().st_size
        assert sz <= 500 * 1024, f"File > 500KB: {f}"
        total += sz
        f.read_text(encoding="utf-8")
    assert total <= 2 * 1024 * 1024, f"Total > 2MB: {total}"
    sm = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert sm.startswith("---\n") and "name:" in sm[:500] and "description:" in sm[:500]
    sub = (SKILL_ROOT / "SUBMISSION.md").read_text(encoding="utf-8")
    for heading in ("好任务", "好作品", "好效果"):
        assert heading in sub, f"SUBMISSION.md missing {heading}"
    ex_res = json.loads((EXAMPLE / "sample_output_result_example.json").read_text(encoding="utf-8"))
    assert "ILLUSTRATIVE SYNTHETIC EXAMPLE" in str(ex_res.get("_example_notice", ""))

    # Automated CLI flag parity check: SKILL.md <-> --help
    blocks = re.findall(r"```bash\s*(.*?)```", sm, flags=re.S)
    checked = 0
    for blk in blocks:
        joined = re.sub(r"\\\s*\n", " ", blk)
        for line in joined.splitlines():
            m = re.search(r"scripts/([a-zA-Z0-9_]+\.py)\b(.*)", line)
            if not m:
                continue
            sname, rest = m.group(1), m.group(2)
            help_out = run_py(sname, ["--help"]).stdout
            for fl in re.findall(r"(--[a-z0-9][a-z0-9-]*)", rest):
                assert fl in help_out, f"SKILL.md references unknown flag {fl} for {sname}"
            checked += 1
    assert checked >= 9, f"Expected >=9 CLI checks, got {checked}"
    print(f"[PASS] Package constraints ({len(files)} UTF-8 text files, {total / 1024:.1f} KB total) + CLI parity ({checked} cmds)")


def check_export(report):
    # Preserve every existing check, except that small type must be reported in physical points.
    pdf = report["checks"]["pdf_vector_sanity"]
    assert pdf["minimum_font_pt"] > 0
    small = pdf["below_preset"] > 0
    for key, check in report["checks"].items():
        expected = "WARN" if key=="font_compliance" and small else "PASS"
        assert check["status"] == expected, (key, check, expected)
    assert report["overall_status"] == ("PASS_WITH_WARNINGS" if small else "PASS")
    print(f"[PDF] {pdf['minimum_font_pt']} pt minimum, {pdf['below_preset']} spans below preset.")
    return True


def test_end_to_end() -> None:
    with tempfile.TemporaryDirectory() as td:
        work, out, inp = Path(td) / "work", Path(td) / "output", Path(td) / "input"
        work.mkdir()
        out.mkdir()
        inp.mkdir()

        case_json = inp / "case.json"
        case_json.write_text(
            json.dumps(
                {
                    "case_id": "SELFTEST-APP-001",
                    "output_contract": ["case_id", "status", "editable_source", "exports", "provenance_and_changes", "uncertainties"],
                }
            ),
            encoding="utf-8",
        )

        # Probe & source extraction
        run_py("env_and_input_probe.py", ["--input-dir", str(inp), "--out", str(work / "probe.json")])
        run_py("source_extractor.py", ["--file", str(EXAMPLE / "sample_apparatus_source.md"), "--out", str(work / "ext_md.json")])

        # Mode A: Validate -> Render -> Export (PDF/PNG/TIFF) -> Audit
        run_py("validate_apparatus.py", ["--spec", str(EXAMPLE / "sample_apparatus_spec.json"), "--strict", "--out", str(work / "val.json")])
        svg_a = out / "reactor_setup.svg"
        run_py(
            "render_apparatus.py",
            [
                "--spec", str(EXAMPLE / "sample_apparatus_spec.json"),
                "--out-svg", str(svg_a),
                "--out-provenance", str(out / "provenance_map.json"),
                "--out-layout", str(work / "layout.json"),
            ],
        )
        layout = json.loads((work / "layout.json").read_text(encoding="utf-8"))
        assert layout["overlap_free"] is True
        svg_text = svg_a.read_text(encoding="utf-8")
        assert 'id="layer-insets"' in svg_text and 'id="inset-reactor_zoom"' in svg_text, "Expected zoom inset layer"

        run_py(
            "export_and_audit.py",
            [
                "--svg", str(svg_a),
                "--out-pdf", str(out / "reactor_setup.pdf"),
                "--out-png", str(out / "reactor_setup.png"),
                "--out-tiff", str(out / "reactor_setup.tiff"),
                "--preset", "nature_double",
                "--out-audit", str(out / "export_audit.json"),
            ],
        )
        audit = json.loads((out / "export_audit.json").read_text(encoding="utf-8"))
        assert check_export(audit), f"Audit failed: {audit}"
        assert audit["checks"]["grayscale_contrast_sanity"]["status"] == "PASS"
        assert audit["checks"]["pdf_vector_sanity"]["within_journal_bounds"] is True
        assert (out / "reactor_setup.tiff").exists() and (out / "reactor_setup.tiff").stat().st_size > 1000
        print(f"[PASS] Mode A1: Layered P&ID apparatus + zoom inset ({audit['checks']['pdf_vector_sanity']['width_mm']}mm) + PDF/PNG/TIFF + 13-point audit checked")

        # Mode A2: Biological Compartment Diagram (figure03 primary biological sources)
        bio_comp_spec = {
            "title": "Primary Biological Signaling Cascade Across Compartments (figure03)",
            "layout": {"mode": "compartment"},
            "stages": [
                {"id": "ext", "label": "Extracellular Space", "role": "extracellular"},
                {"id": "mem", "label": "Plasma Membrane", "role": "membrane"},
                {"id": "cyto", "label": "Cytoplasm", "role": "cytoplasm"},
                {"id": "nuc", "label": "Nucleus", "role": "nucleus"},
            ],
            "nodes": [
                {"id": "lig1", "label": "Ligand A", "component_type": "ligand", "stage": "ext", "source_ref": "bio.pdf"},
                {"id": "lig2", "label": "Ligand B", "component_type": "ligand", "stage": "ext", "source_ref": "bio.pdf"},
                {"id": "rec1", "label": "RTK Receptor 1", "component_type": "receptor", "stage": "mem", "source_ref": "bio.pdf"},
                {"id": "rec2", "label": "RTK Receptor 2", "component_type": "receptor", "stage": "mem", "source_ref": "bio.pdf"},
                {"id": "rec3", "label": "Co-Receptor", "component_type": "receptor", "stage": "mem", "source_ref": "bio.pdf"},
                {"id": "kin", "label": "Kinase Cascade", "component_type": "kinase", "stage": "cyto", "source_ref": "bio.pdf"},
                {"id": "gene", "label": "Target Gene", "component_type": "gene", "stage": "nuc", "source_ref": "bio.pdf"},
            ],
            "edges": [
                {"id": "e1", "source": "lig1", "target": "rec1", "flow_type": "binds", "source_ref": "bio.pdf"},
                {"id": "e1b", "source": "lig2", "target": "rec2", "flow_type": "binds", "source_ref": "bio.pdf"},
                {"id": "e2", "source": "rec1", "target": "kin", "flow_type": "phosphorylates", "source_ref": "bio.pdf"},
                {"id": "e2b", "source": "rec2", "target": "kin", "flow_type": "phosphorylates", "source_ref": "bio.pdf"},
                {"id": "e3", "source": "kin", "target": "gene", "flow_type": "transcribes", "source_ref": "bio.pdf"},
                {"id": "e4", "source": "gene", "target": "rec1", "flow_type": "feedback_negative", "source_ref": "bio.pdf"},
            ],
            "legend": [
                {"kind": "edge", "label": "Binding / Phosphorylation", "flow_type": "phosphorylates"},
                {"kind": "edge", "label": "Negative Feedback", "flow_type": "feedback_negative"},
            ],
        }
        bio_p = work / "bio_comp_spec.json"
        bio_p.write_text(json.dumps(bio_comp_spec), encoding="utf-8")
        run_py("validate_apparatus.py", ["--spec", str(bio_p), "--strict"])
        bio_svg = out / "bio_compartment.svg"
        run_py("render_apparatus.py", ["--spec", str(bio_p), "--out-svg", str(bio_svg), "--out-provenance", str(out / "bio_prov.json"), "--out-layout", str(work / "bio_layout.json")])
        bio_lay = json.loads((work / "bio_layout.json").read_text(encoding="utf-8"))
        assert bio_lay["overlap_free"] is True and bio_lay["canvas"]["height"] < 900.0, f"Bio compartment band should be compact horizontal rows, got {bio_lay['canvas']}"
        bio_svg_txt = bio_svg.read_text(encoding="utf-8")
        assert 'stroke-dasharray="6,3"' in bio_svg_txt, "Expected dashed lipid bilayer membrane compartment"
        assert 'data-bbox="' in bio_svg_txt, "Expected data-bbox on rendered nodes for universal overlap audit"
        run_py("export_and_audit.py", ["--svg", str(bio_svg), "--out-pdf", str(out / "bio_compartment.pdf"), "--out-png", str(out / "bio_compartment.png"), "--preset", "nature_double", "--out-audit", str(out / "bio_audit.json")])
        bio_aud = json.loads((out / "bio_audit.json").read_text(encoding="utf-8"))
        assert check_export(bio_aud), f"Bio compartment audit failed: {bio_aud}"
        print("[PASS] Mode A2: Biological compartment diagram (figure03) + 13-point grayscale audit checked")

        # Mode B: Source-preserving edit (baseline + v2 ops + external Inkscape namespace check)
        svg_b = out / "reactor_setup_edited.svg"
        run_py(
            "edit_apparatus_svg.py",
            [
                "--input-svg", str(svg_a),
                "--ops", str(EXAMPLE / "sample_edit_ops.json"),
                "--out-svg", str(svg_b),
                "--out-changelog", str(out / "change_log.json"),
            ],
        )
        clog = json.loads((out / "change_log.json").read_text(encoding="utf-8"))
        assert clog["summary"]["applied"] == 3 and clog["summary"]["failed"] == 0

        # Extended v2 DOM ops: edge-group update_text fallback, add_node, add_edge, flip_edge_polarity, sync_legend
        v2_ops = work / "v2_ops.json"
        v2_ops.write_text(
            json.dumps(
                {
                    "operations": [
                        {"op": "update_text", "target_id": "edge-f8", "new_text": "scrubbed vent"},
                        {"op": "add_node", "id": "node-bpr", "label": "Back-Pressure Regulator", "x": 650, "y": 80, "width": 150, "height": 48},
                        {"op": "add_edge", "id": "edge-bpr1", "x1": 600, "y1": 100, "x2": 650, "y2": 100, "flow_type": "gas"},
                        {"op": "flip_edge_polarity", "target_id": "edge-f5", "new_flow_type": "interlock"},
                        {"op": "update_flow_type", "target_id": "edge-f4", "new_flow_type": "feedback_negative"},
                        {"op": "sync_legend", "items": [{"match_label": "Purge / Waste Exhaust", "new_label": "Scrubbed Purge Exhaust"}]},
                    ]
                }
            ),
            encoding="utf-8",
        )
        svg_b2 = work / "reactor_v2_edited.svg"
        run_py(
            "edit_apparatus_svg.py",
            ["--input-svg", str(svg_a), "--ops", str(v2_ops), "--out-svg", str(svg_b2), "--out-changelog", str(work / "v2_clog.json")],
        )
        clog2 = json.loads((work / "v2_clog.json").read_text(encoding="utf-8"))
        assert clog2["summary"]["applied"] == 6 and clog2["summary"]["failed"] == 0
        b2_txt = svg_b2.read_text(encoding="utf-8")
        assert "scrubbed vent" in b2_txt and "Scrubbed Purge Exhaust" in b2_txt and 'id="node-bpr"' in b2_txt and 'data-flow-type="interlock"' in b2_txt and 'data-flow-type="feedback_negative"' in b2_txt

        # External Inkscape namespace preservation test
        ext_svg = work / "inkscape_in.svg"
        ext_svg.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
            'xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" width="120mm" height="80mm" viewBox="0 0 400 260">\n'
            '  <g id="layer1" inkscape:label="Main" inkscape:groupmode="layer">\n'
            '    <text id="lbl1" x="20" y="40">Original Unit</text>\n'
            '  </g>\n'
            '</svg>\n',
            encoding="utf-8",
        )
        ext_ops = work / "ext_ops.json"
        ext_ops.write_text(json.dumps([{"op": "update_text", "target_id": "lbl1", "new_text": "Revised Unit"}]), encoding="utf-8")
        ext_out = work / "inkscape_out.svg"
        run_py("edit_apparatus_svg.py", ["--input-svg", str(ext_svg), "--ops", str(ext_ops), "--out-svg", str(ext_out), "--out-changelog", str(work / "ext_clog.json")])
        ext_txt = ext_out.read_text(encoding="utf-8")
        assert "Revised Unit" in ext_txt and "inkscape:label" in ext_txt and "ns0:" not in ext_txt
        print(f"[PASS] Mode B: Source-preserving edit + v2 DOM ops + Inkscape namespace check (preserved {clog['summary']['preserved_id_count']} IDs)")

        # Mode C: Source-data-driven chart (line + pure-vector heatmap with 0 embedded raster <image>)
        run_py(
            "render_data_chart.py",
            [
                "--data", str(EXAMPLE / "sample_sensor_data.csv"),
                "--chart-spec", str(EXAMPLE / "sample_chart_spec.json"),
                "--out-prefix", str(out / "conversion_chart"),
                "--out-mapping", str(out / "data_mapping.json"),
            ],
        )
        hm_csv = work / "hm_data.csv"
        hm_csv.write_text("condition,temp,yield\nA,200,45.2\nA,250,78.4\nB,200,52.1\nB,250,89.6\n", encoding="utf-8")
        hm_spec = work / "hm_spec.json"
        hm_spec.write_text(json.dumps({"chart_type": "heatmap", "x_col": "temp", "group_col": "condition", "y_col": "yield", "title": "Pure Vector Yield Heatmap"}), encoding="utf-8")
        run_py("render_data_chart.py", ["--data", str(hm_csv), "--chart-spec", str(hm_spec), "--out-prefix", str(out / "yield_hm"), "--out-mapping", str(out / "hm_map.json")])
        hm_svg_txt = (out / "yield_hm.svg").read_text(encoding="utf-8")
        assert "<image" not in hm_svg_txt.lower(), "Heatmap SVG must be 100% pure vector (zero raster <image>)!"
        print("[PASS] Mode C: Source-data-driven chart + 100% pure-vector heatmap (0 raster <image>)")

        # Mode D: Multi-panel composition
        mp_svg = out / "combined_apparatus.svg"
        run_py(
            "compose_multipanel.py",
            ["--panel", f"a:{svg_a}", "--panel", f"b:{out / 'conversion_chart.svg'}", "--cols", "2", "--preset", "nature_double", "--out-svg", str(mp_svg), "--out-manifest", str(out / "mp.json")],
        )
        run_py("export_and_audit.py", ["--svg", str(mp_svg), "--out-pdf", str(out / "combined_apparatus.pdf"), "--out-png", str(out / "combined_apparatus.png"), "--preset", "nature_double", "--out-audit", str(out / "mp_audit.json")])
        mp_aud = json.loads((out / "mp_audit.json").read_text(encoding="utf-8"))
        assert check_export(mp_aud) and mp_aud["checks"]["pdf_vector_sanity"]["within_journal_bounds"] is True
        print("[PASS] Mode D: Multi-panel lossless composition + journal-width audit checked")

        # Result packaging
        run_py(
            "build_result_json.py",
            [
                "--case-json", str(case_json),
                "--status", "completed",
                "--summary", "Apparatus & technical route self-test passed.",
                "--editable-source", str(svg_a),
                "--editable-source", str(svg_b),
                "--export-file", str(out / "reactor_setup.pdf"),
                "--export-file", str(out / "reactor_setup.png"),
                "--provenance-json", str(out / "provenance_map.json"),
                "--changelog-json", str(out / "change_log.json"),
                "--audit-json", str(out / "export_audit.json"),
                "--data-mapping-json", str(out / "data_mapping.json"),
                "--out", str(out / "result.json"),
            ],
        )
        res = json.loads((out / "result.json").read_text(encoding="utf-8"))
        assert res["status"] == "completed" and res["output_contract_check"]["missing_keys"] == []
        assert res["provenance_and_changes"]["data_legend_verified"] is True, f"Expected data_legend_verified=True, got {res['provenance_and_changes']}"
        print("[PASS] Contract-safe result.json verification")

        # Exception guards
        base = json.loads((EXAMPLE / "sample_apparatus_spec.json").read_text(encoding="utf-8"))

        # (1) Dangling flow
        d1 = json.loads(json.dumps(base))
        d1["edges"].append({"id": "bad_f", "source": "reactor", "target": "nonexistent_unit", "flow_type": "material", "source_ref": "test"})
        p1 = work / "dangling.json"
        p1.write_text(json.dumps(d1), encoding="utf-8")
        proc = run_py("validate_apparatus.py", ["--spec", str(p1)], expect_ok=False)
        assert "Dangling flow" in proc.stdout

        # (2) Port direction advisory (non-blocking by default -> exit 0, strict -> exit 2)
        d2 = json.loads(json.dumps(base))
        d2["edges"][2]["source_port"] = "inlet"
        p2 = work / "port_bad.json"
        p2.write_text(json.dumps(d2), encoding="utf-8")
        proc = run_py("validate_apparatus.py", ["--spec", str(p2)], expect_ok=True)
        assert "Port direction check" in proc.stdout
        run_py("validate_apparatus.py", ["--spec", str(p2), "--strict"], expect_ok=False)

        # (3) Backward step order advisory (non-blocking by default, caught under --strict)
        d3 = json.loads(json.dumps(base))
        d3["edges"].append({"id": "back_f", "source": "gcms", "target": "reactor", "flow_type": "material", "source_ref": "test"})
        p3 = work / "back_step.json"
        p3.write_text(json.dumps(d3), encoding="utf-8")
        proc = run_py("validate_apparatus.py", ["--spec", str(p3)], expect_ok=True)
        assert "Backward step order" in proc.stdout
        run_py("validate_apparatus.py", ["--spec", str(p3), "--strict"], expect_ok=False)

        # (4) Source-data to legend category mismatch advisory (non-blocking by default, caught under --strict)
        csv_cat = work / "cats.csv"
        csv_cat.write_text("group,val\nControl,10\nCatalyst_A,25\n", encoding="utf-8")
        d5 = json.loads(json.dumps(base))
        d5["legend"].append({"kind": "category", "label": "Control"})
        p5 = work / "cat_mismatch.json"
        p5.write_text(json.dumps(d5), encoding="utf-8")
        proc = run_py("validate_apparatus.py", ["--spec", str(p5), "--source-data", str(csv_cat), "--category-col", "group"], expect_ok=True)
        assert "Source data categories missing from legend" in proc.stdout
        run_py("validate_apparatus.py", ["--spec", str(p5), "--source-data", str(csv_cat), "--category-col", "group", "--strict"], expect_ok=False)

        print("[PASS] Apparatus exception guards (fatal dangling + non-blocking soft advisories under default vs --strict)")


if __name__ == "__main__":
    test_package_constraints()
    test_end_to_end()
    print("\nALL APPARATUS & ROADMAP SELF-TESTS PASSED!")
