#!/usr/bin/env python3
"""Validate a Source-Bound Experimental Apparatus & Technical Roadmap IR (apparatus_spec.json).

Checks:
  1. Required fields, unique IDs, tolerant alias support (stages/phases/groups, nodes/components/steps, edges/flows/connections).
  2. Zero dangling arrows (all flow endpoints must exist).
  3. Step-number consistency: detects duplicate step numbers and backward step order on non-recycle edges.
  4. Port/interface validation and opposite-direction material flow conflict detection.
  5. Source provenance coverage & explicit registration of missing operating parameters / unconfirmed flows.
  6. Multi-stream flow legend consistency.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


VALID_FLOW_TYPES: Dict[str, str] = {
    "material": "material",
    "feed": "material",
    "sample": "material",
    "gas": "material",
    "liquid": "material",
    "product": "material",
    "energy": "energy",
    "heat": "energy",
    "optical": "energy",
    "signal": "information",
    "control": "information",
    "data": "information",
    "recycle": "recycle",
    "reflux": "recycle",
    "loop": "recycle",
    "waste": "waste",
    "exhaust": "waste",
    "sequence": "workflow",
    "precedes": "workflow",
    "depends_on": "workflow",
    "activates": "workflow",
    "inhibits": "interlock",
    "interlock": "interlock",
    "phosphorylates": "workflow",
    "binds": "workflow",
    "translocates": "material",
    "transcribes": "information",
    "converts": "material",
    "indirect": "uncertain",
    "feedback_positive": "recycle",
    "feedback_negative": "interlock",
    "unconfirmed": "uncertain",
}

VALID_PORTS = {"left", "right", "top", "bottom", "inlet", "outlet", "waste", "power", "signal", "auto", ""}


def has_source_ref(item: Dict[str, Any]) -> bool:
    ref = item.get("source_ref")
    if isinstance(ref, str) and ref.strip():
        return True
    if isinstance(ref, dict):
        return bool(str(ref.get("file", "")).strip() or str(ref.get("evidence", "")).strip())
    if isinstance(ref, list) and len(ref) > 0:
        return True
    return False


def parse_step_num(raw: Any) -> Optional[Tuple[int, str]]:
    if raw is None:
        return None
    s = str(raw).strip()
    m = re.match(r"^[sS]?(\d+)([A-Za-z]?)$", s)
    if not m:
        return None
    return int(m.group(1)), m.group(2).lower()


def load_source_categories(data_path: Path, category_col: str) -> Optional[List[str]]:
    if not data_path.exists():
        return None
    ext = data_path.suffix.lower()
    cats: List[str] = []
    seen: Set[str] = set()
    if ext in {".csv", ".tsv"}:
        delim = "\t" if ext == ".tsv" else ","
        with data_path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh, delimiter=delim)
            if not reader.fieldnames or category_col not in reader.fieldnames:
                return None
            for row in reader:
                v = str(row.get(category_col, "")).strip()
                if v and v not in seen:
                    seen.add(v)
                    cats.append(v)
        return cats
    if ext == ".json":
        raw = json.loads(data_path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            for row in raw:
                if isinstance(row, dict) and category_col in row:
                    v = str(row[category_col]).strip()
                    if v and v not in seen:
                        seen.add(v)
                        cats.append(v)
            return cats
    return None


def validate_apparatus(
    spec: Dict[str, Any],
    source_data_path: Optional[Path] = None,
    category_col: str = "",
) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(spec, dict):
        return {"status": "FAIL", "errors": ["Spec root must be a JSON object."], "warnings": []}

    stages = spec.get("stages") or spec.get("phases") or spec.get("groups") or spec.get("compartments") or spec.get("panels") or []
    nodes = spec.get("nodes") or spec.get("components") or spec.get("steps") or []
    edges = spec.get("edges") or spec.get("flows") or spec.get("connections") or []
    legend = spec.get("legend", []) or []
    uncertainties = spec.get("uncertainties", []) or []

    if not spec.get("title"):
        warnings.append("Missing top-level 'title'; a descriptive title improves publication clarity.")
    if not nodes:
        errors.append("No nodes/components/steps defined.")

    uncertain_ids = {
        u.get("element_id") for u in uncertainties if isinstance(u, dict) and u.get("element_id")
    }

    # 1. Stages / Phases
    stage_ids: Set[str] = set()
    for st in stages:
        sid = st.get("id")
        if not sid:
            errors.append("Stage/phase missing 'id'.")
            continue
        if sid in stage_ids:
            errors.append(f"Duplicate stage id: '{sid}'.")
        stage_ids.add(sid)

    # 2. Nodes / Components / Steps
    node_ids: Set[str] = set()
    step_nums: Dict[str, Tuple[int, str]] = {}
    seen_step_labels: Dict[str, str] = {}
    sourced_nodes = 0
    missing_param_count = 0

    for n in nodes:
        nid = n.get("id")
        if not nid:
            errors.append("Node/component missing 'id'.")
            continue
        if nid in node_ids:
            errors.append(f"Duplicate node id: '{nid}'.")
        node_ids.add(nid)

        if not str(n.get("label", "")).strip():
            errors.append(f"Node '{nid}' has an empty label.")

        st_ref = n.get("stage") or n.get("phase") or n.get("group") or n.get("compartment") or n.get("panel")
        if st_ref and st_ref not in stage_ids:
            errors.append(f"Node '{nid}' references unknown stage '{st_ref}'.")

        qty = n.get("qty")
        if qty is not None and (not isinstance(qty, (int, float)) or qty <= 0):
            warnings.append(f"Node '{nid}' has non-positive quantity qty={qty!r}.")

        if n.get("step_number") is not None:
            s_raw = str(n["step_number"]).strip()
            if s_raw in seen_step_labels:
                warnings.append(
                    f"Duplicate step_number '{s_raw}' assigned to both '{seen_step_labels[s_raw]}' and '{nid}' (use 2a/2b for parallel branches)."
                )
            seen_step_labels[s_raw] = nid
            parsed = parse_step_num(s_raw)
            if parsed is not None:
                step_nums[nid] = parsed

        if n.get("missing_params"):
            missing_param_count += len(n["missing_params"])
            if nid not in uncertain_ids:
                warnings.append(
                    f"Node '{nid}' declares missing_params={n['missing_params']}; also record in 'uncertainties'."
                )

        if has_source_ref(n):
            sourced_nodes += 1
        elif nid not in uncertain_ids:
            warnings.append(f"Node '{nid}' ('{n.get('label')}') lacks source_ref and is not in uncertainties.")

    # 3. Edges / Flows / Connections
    edge_ids: Set[str] = set()
    all_endpoints = node_ids | stage_ids
    sourced_edges = 0
    used_categories: Set[str] = set()
    material_pairs: Dict[Tuple[str, str], List[str]] = {}
    inlet_port_usage: Dict[Tuple[str, str], str] = {}

    for idx, e in enumerate(edges):
        eid = e.get("id") or f"flow_{idx + 1}"
        if eid in edge_ids:
            errors.append(f"Duplicate edge/flow id: '{eid}'.")
        edge_ids.add(eid)

        src, tgt = e.get("source"), e.get("target")
        if src not in all_endpoints:
            errors.append(f"Dangling flow '{eid}': unknown source '{src}'.")
        if tgt not in all_endpoints:
            errors.append(f"Dangling flow '{eid}': unknown target '{tgt}'.")

        ftype = str(e.get("flow_type") or e.get("relation_type") or "material").strip().lower()
        if ftype not in VALID_FLOW_TYPES:
            warnings.append(f"Flow '{eid}' uses non-standard flow_type '{ftype}'. Standard: {sorted(VALID_FLOW_TYPES)}.")
            cat = "other"
        else:
            cat = VALID_FLOW_TYPES[ftype]
            used_categories.add(cat)

        sp = str(e.get("source_port", "") or "").strip().lower()
        tp = str(e.get("target_port", "") or "").strip().lower()
        if sp not in VALID_PORTS:
            warnings.append(f"Flow '{eid}' uses non-standard source_port '{sp}'; falling back to auto anchor.")
        if tp not in VALID_PORTS:
            warnings.append(f"Flow '{eid}' uses non-standard target_port '{tp}'; falling back to auto anchor.")

        # Port direction & reversible flow advisories (non-blocking warnings so valid bidirectional loops never halt rendering)
        if sp == "inlet" and cat == "material":
            warnings.append(f"Port direction check on flow '{eid}': material flow exits from 'inlet' port of '{src}'.")
        if tp == "outlet" and cat == "material":
            warnings.append(f"Port direction check on flow '{eid}': material flow enters into 'outlet' port of '{tgt}'.")

        if cat == "material":
            if (tgt, src) in material_pairs:
                warnings.append(
                    f"Opposing material flow between '{src}' and '{tgt}' (edge '{eid}' vs {material_pairs[(tgt, src)]}); consider 'recycle'/'reflux' if return loop."
                )
            material_pairs.setdefault((src, tgt), []).append(eid)

        if src in step_nums and tgt in step_nums and cat not in {"recycle", "information", "interlock"}:
            s_major, _ = step_nums[src]
            t_major, _ = step_nums[tgt]
            if s_major > t_major:
                warnings.append(
                    f"Backward step order on forward flow '{eid}': step {s_major} ('{src}') -> step {t_major} ('{tgt}'). Use flow_type='recycle'/'loop' for intentional return paths."
                )

        if ftype == "unconfirmed" and eid not in uncertain_ids:
            warnings.append(f"Unconfirmed flow '{eid}' should be documented in top-level 'uncertainties'.")

        if has_source_ref(e):
            sourced_edges += 1
        elif eid not in uncertain_ids:
            warnings.append(f"Flow '{eid}' ({src} -> {tgt}) lacks source_ref and is not in uncertainties.")

    # 4. Legend coverage, overcrowding guard & optional data-to-legend bijection
    if not legend and len(edges) > 0:
        warnings.append("No legend entries defined; include a legend explaining all flow channels.")

    edge_density = round(len(edges) / max(1, len(nodes)), 2)
    overcrowded = len(nodes) > 24 or edge_density > 2.2
    if overcrowded:
        warnings.append(
            f"Overcrowding risk: {len(nodes)} nodes and {len(edges)} edges (density={edge_density}). Split into multi-panel figures or group sub-units."
        )

    data_sync: Optional[Dict[str, Any]] = None
    if source_data_path and category_col:
        cats = load_source_categories(source_data_path, category_col)
        if cats is None:
            errors.append(f"Could not read category column '{category_col}' from '{source_data_path}'.")
        else:
            leg_keys = [
                str(it.get("data_category") or it.get("label", "")).strip()
                for it in legend
                if isinstance(it, dict) and it.get("kind", "node") in {"node", "series", "category"}
            ]
            missing = [c for c in cats if c not in leg_keys]
            extra = [k for k in leg_keys if k not in cats]
            data_sync = {"source_categories": cats, "legend_categories": leg_keys, "missing_in_legend": missing, "extra_in_legend": extra}
            if missing:
                warnings.append(f"Source data categories missing from legend: {missing}")
            if extra:
                warnings.append(f"Legend contains categories absent from source data: {extra}")

    node_cov = round(sourced_nodes / len(nodes), 4) if nodes else 1.0
    edge_cov = round(sourced_edges / len(edges), 4) if edges else 1.0
    status = "FAIL" if errors else ("PASS_WITH_WARNINGS" if warnings else "PASS")

    return {
        "status": status,
        "errors": errors,
        "warnings": warnings,
        "review_required": [w for w in warnings if any(term in w for term in (
            "Port direction","Opposing material","Backward step","Duplicate step_number",
            "non-positive quantity","Source data categories missing","absent from source data",
            "lacks source_ref","non-standard source_port","non-standard target_port","non-standard flow_type"))],
        "metrics": {
            "stage_count": len(stages),
            "node_count": len(nodes),
            "edge_count": len(edges),
            "numbered_step_count": len(seen_step_labels),
            "flow_channels_used": sorted(used_categories),
            "missing_param_flags": missing_param_count,
            "edge_density": edge_density,
            "overcrowded": overcrowded,
            "node_source_coverage": node_cov,
            "edge_source_coverage": edge_cov,
        },
        "data_legend_sync": data_sync,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate an apparatus_spec.json.")
    parser.add_argument("--spec", required=True, help="Path to apparatus_spec.json")
    parser.add_argument("--source-data", default="", help="Optional CSV/TSV/JSON source data for legend sync check")
    parser.add_argument("--category-col", default="", help="Category column name in --source-data")
    parser.add_argument("--out", default="", help="Optional validation JSON output path")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero on warnings too")
    args = parser.parse_args()

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    report = validate_apparatus(
        spec,
        source_data_path=Path(args.source_data) if args.source_data else None,
        category_col=args.category_col,
    )
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["status"] == "FAIL":
        return 1
    if args.strict and report["status"] == "PASS_WITH_WARNINGS":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
