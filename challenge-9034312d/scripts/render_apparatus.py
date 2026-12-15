#!/usr/bin/env python3
"""7-Layer Experimental Apparatus, Workflow & Technical Roadmap Editable SVG Compiler.

Features:
  - Engineering/lab unit glyphs: jacketed reactor, cylinder tank, pump impeller, bowtie valve,
    thermal heater/condenser coil, packed separator column, instrument sensor, milestone card, diamond gate.
  - Circular numbered step badges (1, 2a, 2b, 3) and component quantity badges (x2, x3).
  - Port-aware pipe/connector anchoring (inlet/outlet/top/bottom/left/right/waste).
  - Multi-stream flow differentiation (material, product, energy/heat, signal/control, recycle, waste, interlock, unconfirmed [?])
    using universal explicit geometric markers.
  - Exact journal/slide physical dimensions in millimeters (mm) + embedded <metadata> provenance.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as _xml_escape


DEFAULT_FONT_STACK = (
    "Arial, Helvetica, 'Liberation Sans', 'DejaVu Sans', 'Noto Sans CJK SC', sans-serif"
)


def has_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" or "\u3000" <= ch <= "\u303f" for ch in text)


def pick_svg_font_stack(raw_blob: str, base_stack: str) -> str:
    if not has_cjk(raw_blob):
        return base_stack
    cjk_pref = "Noto Sans CJK SC"
    if shutil.which("fc-list"):
        try:
            proc = subprocess.run(["fc-list", ":lang=zh", "family"], capture_output=True, text=True, timeout=5, check=False)
            if proc.returncode == 0 and proc.stdout.strip():
                fams = [ln.split(",")[0].strip() for ln in proc.stdout.splitlines() if ln.strip()]
                for cand in ("Noto Sans CJK SC", "Noto Sans SC", "WenQuanYi Micro Hei", "Source Han Sans SC", "Microsoft YaHei", "SimHei"):
                    if cand in fams:
                        cjk_pref = cand
                        break
                else:
                    cjk_pref = fams[0]
        except Exception:
            pass
    quoted = f"'{cjk_pref}'" if " " in cjk_pref else cjk_pref
    return f"{quoted}, {base_stack}" if cjk_pref not in base_stack else base_stack


def escape(val: Any) -> str:
    return _xml_escape(str(val), {'"': "&quot;", "'": "&apos;"})


def sanitize_id(raw: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(raw)).strip("_") or "elem"


def load_presets() -> Dict[str, Any]:
    p = Path(__file__).resolve().parent.parent / "references" / "apparatus_presets.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"presets": {}, "stage_themes": {}, "component_styles": {}, "flow_styles": {}}


def estimate_text_width(text: str, font_size: float, bold: bool = False) -> float:
    w = 0.0
    for ch in text:
        if ord(ch) > 0x2E80:
            w += font_size * 1.02
        elif ch in "MW@#%&":
            w += font_size * 0.82
        elif ch in "ilI1|.,:;!'\" ":
            w += font_size * 0.34
        elif ch.isupper():
            w += font_size * 0.68
        else:
            w += font_size * 0.56
    return w * (1.06 if bold else 1.0)


def wrap_text(text: str, max_width: float, font_size: float, bold: bool = False) -> List[str]:
    lines: List[str] = []
    for para in str(text).split("\n"):
        para = para.strip()
        if not para:
            continue
        if any(ord(c) > 0x2E80 for c in para):
            cur = ""
            for ch in para:
                if cur and estimate_text_width(cur + ch, font_size, bold) > max_width:
                    lines.append(cur.strip())
                    cur = ch
                else:
                    cur += ch
            if cur.strip():
                lines.append(cur.strip())
        else:
            cur = ""
            for word in para.split():
                cand = f"{cur} {word}".strip()
                if cur and estimate_text_width(cand, font_size, bold) > max_width:
                    lines.append(cur)
                    cur = word
                else:
                    cur = cand
            if cur:
                lines.append(cur)
    return lines or [""]


def compute_node_size(node: Dict[str, Any], font_size: float, sub_font_size: float) -> Tuple[float, float, List[str], List[str]]:
    ctype = str(node.get("component_type") or node.get("entity_type") or node.get("role") or "step").lower()
    min_w = float(node.get("min_width", 142.0))
    max_w = float(node.get("max_width", 226.0))
    pad_x, pad_y = 20.0, 15.0
    if ctype == "decision":
        pad_x, pad_y = 30.0, 22.0
    elif ctype in {"reactor", "heater", "furnace", "cooler", "condenser", "pump", "valve", "column", "filter", "separator", "gene", "milestone"}:
        pad_y = 19.0
    if ctype in {"sensor", "detector", "analyzer", "receptor"}:
        pad_x = 24.0

    label = str(node.get("label", node["id"]))
    sublabel = str(node.get("sublabel", "") or "")
    exp_w = node.get("width") or node.get("w")
    exp_h = node.get("height") or node.get("h")
    wrap_lim = max(78.0, (float(exp_w) - 2 * pad_x) if exp_w else (max_w - 2 * pad_x))
    ll = wrap_text(label, wrap_lim, font_size, True)
    sl = wrap_text(sublabel, wrap_lim, sub_font_size, False) if sublabel else []

    max_lw = max(
        [estimate_text_width(ln, font_size, True) for ln in ll]
        + [estimate_text_width(ln, sub_font_size, False) for ln in sl]
        + [72.0]
    )
    w = max(min_w, min(max_w, max_lw + 2 * pad_x))
    if exp_w:
        w = max(float(exp_w), max_lw + 2 * pad_x)
    lh, sh = font_size * 1.32, sub_font_size * 1.26
    ch = len(ll) * lh + (len(sl) * sh + 4.0 if sl else 0.0)
    h = max(52.0 if ctype != "decision" else 70.0, ch + 2 * pad_y)
    if exp_h:
        h = max(float(exp_h), ch + 2 * pad_y)
    return round(w, 1), round(h, 1), ll, sl


def assign_ranks(nids: List[str], edges: List[Dict[str, Any]], exp_ranks: Dict[str, int]) -> Dict[str, int]:
    id_set = set(nids)
    adj: Dict[str, List[str]] = defaultdict(list)
    indeg: Dict[str, int] = {nid: 0 for nid in nids}
    for e in edges:
        ft = str(e.get("flow_type") or e.get("relation_type") or "material").lower()
        if ft in {"recycle", "reflux", "loop", "signal", "control", "feedback_positive", "feedback_negative"}:
            continue
        s, t = e.get("source"), e.get("target")
        if s in id_set and t in id_set and s != t:
            adj[s].append(t)
            indeg[t] += 1
    ranks: Dict[str, int] = {}
    q = deque([nid for nid in nids if indeg[nid] == 0])
    if not q and nids:
        q.append(nids[0])
    for nid in q:
        ranks[nid] = exp_ranks.get(nid, 0)
    while q:
        u = q.popleft()
        for v in adj[u]:
            ranks[v] = max(ranks.get(v, 0), ranks[u] + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    for nid in nids:
        ranks.setdefault(nid, exp_ranks.get(nid, 0))
    for nid, r in exp_ranks.items():
        if nid in id_set:
            ranks[nid] = int(r)
    return ranks


def compute_layout(
    spec: Dict[str, Any], font_size: float, sub_font_size: float
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, float]]:
    nodes = spec.get("nodes") or spec.get("components") or spec.get("steps") or []
    edges = spec.get("edges") or spec.get("flows") or spec.get("connections") or []
    stages = spec.get("stages") or spec.get("phases") or spec.get("groups") or spec.get("compartments") or spec.get("panels") or []
    lcfg = spec.get("layout", {}) or {}
    lmode = str(lcfg.get("mode") or "").lower()
    bio_roles = {"extracellular", "membrane", "cytoplasm", "nucleus", "mitochondria"}
    is_bio_compartment = (lmode == "compartment") or any(str(s.get("role", "")).lower() in bio_roles for s in stages)
    stage_flow = str(lcfg.get("stage_flow") or lcfg.get("compartment_flow") or lcfg.get("direction") or ("TB" if is_bio_compartment else "LR")).upper()
    h_gap = float(lcfg.get("h_gap", 88.0))
    v_gap = float(lcfg.get("v_gap", 50.0))
    stage_pad = float(lcfg.get("stage_padding", 26.0))
    header_h = 30.0
    margin_x = float(lcfg.get("margin_x", 44.0))
    title_h = 68.0 if spec.get("subtitle") else 48.0
    margin_top = float(lcfg.get("margin_top", title_h + 18.0))

    node_boxes: Dict[str, Dict[str, Any]] = {}
    for idx, n in enumerate(nodes):
        nid = n["id"]
        w, h, ll, sl = compute_node_size(n, font_size, sub_font_size)
        node_boxes[nid] = {
            "node": n,
            "order": idx,
            "w": w,
            "h": h,
            "label_lines": ll,
            "sub_lines": sl,
            "x": float(n["x"]) if n.get("x") is not None else None,
            "y": float(n["y"]) if n.get("y") is not None else None,
        }

    efsize = max(9.5, font_size - 2.3)
    max_elw = max([estimate_text_width(str(e.get("label", "")), efsize) + 24.0 for e in edges if e.get("label")] + [0.0])
    eff_h_gap = max(h_gap, min(140.0, max_elw * 0.82))

    stage_boxes: Dict[str, Dict[str, Any]] = {}
    all_manual = all(b["x"] is not None and b["y"] is not None for b in node_boxes.values())

    if stages and not all_manual:
        st_order = [s["id"] for s in stages]
        st_meta = {s["id"]: s for s in stages}
        grouped: Dict[str, List[str]] = defaultdict(list)
        ungrouped: List[str] = []
        for n in nodes:
            sid = n.get("stage") or n.get("phase") or n.get("group") or n.get("compartment") or n.get("panel")
            if sid and sid in st_meta:
                grouped[sid].append(n["id"])
            else:
                ungrouped.append(n["id"])

        local_coords: Dict[str, Tuple[float, float]] = {}
        local_dims: Dict[str, Tuple[float, float]] = {}

        for sid in st_order:
            sobj = st_meta[sid]
            snids = grouped.get(sid, [])
            if not snids:
                local_dims[sid] = (200.0, 110.0)
                continue
            sedges = [e for e in edges if e.get("source") in snids and e.get("target") in snids]
            exp_r = {nid: int(node_boxes[nid]["node"]["rank"]) for nid in snids if node_boxes[nid]["node"].get("rank") is not None}
            sranks = assign_ranks(snids, sedges, exp_r)
            by_r: Dict[int, List[str]] = defaultdict(list)
            for nid in snids:
                by_r[sranks[nid]].append(nid)
            sdir = str(sobj.get("direction", "TB" if stage_flow == "LR" else "LR")).upper()
            sorted_r = sorted(by_r.keys())

            if sdir == "TB":
                y_off = stage_pad + header_h
                max_wt = 0.0
                for r in sorted_r:
                    row_nids = by_r[r]
                    row_h = max(node_boxes[nid]["h"] for nid in row_nids)
                    x_off = stage_pad
                    for nid in row_nids:
                        b = node_boxes[nid]
                        local_coords[nid] = (x_off, y_off + (row_h - b["h"]) / 2.0)
                        x_off += b["w"] + eff_h_gap * 0.72
                    max_wt = max(max_wt, x_off - eff_h_gap * 0.72 + stage_pad)
                    y_off += row_h + v_gap * 0.78
                local_dims[sid] = (max(210.0, max_wt), max(130.0, y_off - v_gap * 0.78 + stage_pad))
            elif len(sorted_r) == 1 and len(snids) > 1 and stage_flow == "TB":
                # Parallel nodes in a horizontal band (e.g. multiple receptors in membrane compartment): lay out side-by-side in rows
                max_per_row = 4
                y_off = stage_pad + header_h
                max_wt = 0.0
                for start_i in range(0, len(snids), max_per_row):
                    row_nids = snids[start_i : start_i + max_per_row]
                    row_h = max(node_boxes[nid]["h"] for nid in row_nids)
                    x_off = stage_pad
                    for nid in row_nids:
                        b = node_boxes[nid]
                        local_coords[nid] = (x_off, y_off + (row_h - b["h"]) / 2.0)
                        x_off += b["w"] + eff_h_gap * 0.72
                    max_wt = max(max_wt, x_off - eff_h_gap * 0.72 + stage_pad)
                    y_off += row_h + v_gap * 0.72
                local_dims[sid] = (max(220.0, max_wt), max(120.0, y_off - v_gap * 0.72 + stage_pad))
            else:
                x_off = stage_pad
                max_ht = 0.0
                for r in sorted_r:
                    col_nids = by_r[r]
                    col_w = max(node_boxes[nid]["w"] for nid in col_nids)
                    y_off = stage_pad + header_h
                    for nid in col_nids:
                        b = node_boxes[nid]
                        local_coords[nid] = (x_off + (col_w - b["w"]) / 2.0, y_off)
                        y_off += b["h"] + v_gap * 0.72
                    max_ht = max(max_ht, y_off - v_gap * 0.72 + stage_pad)
                    x_off += col_w + eff_h_gap * 0.85
                local_dims[sid] = (max(220.0, x_off - eff_h_gap * 0.85 + stage_pad), max(120.0, max_ht))

        max_cross = max([ch if stage_flow == "LR" else cw for cw, ch in local_dims.values()] + [320.0])
        stage_gap = float(lcfg.get("stage_gap", 46.0))
        cur_x, cur_y = margin_x, margin_top

        for sid in st_order:
            cw, ch = local_dims[sid]
            sobj = st_meta[sid]
            snids = grouped.get(sid, [])
            if stage_flow == "LR":
                bx, by, bw, bh = cur_x, margin_top, cw, max_cross
                inner_dy = (bh - ch) / 2.0
                for nid in snids:
                    lx, ly = local_coords[nid]
                    node_boxes[nid]["x"] = round(bx + lx, 1)
                    node_boxes[nid]["y"] = round(by + inner_dy + ly, 1)
                stage_boxes[sid] = {"stage": sobj, "x": round(bx, 1), "y": round(by, 1), "w": round(bw, 1), "h": round(bh, 1)}
                cur_x += bw + stage_gap
            else:
                bx, by, bw, bh = margin_x, cur_y, max_cross, ch
                inner_dx = (bw - cw) / 2.0
                for nid in snids:
                    lx, ly = local_coords[nid]
                    node_boxes[nid]["x"] = round(bx + inner_dx + lx, 1)
                    node_boxes[nid]["y"] = round(by + ly, 1)
                stage_boxes[sid] = {"stage": sobj, "x": round(bx, 1), "y": round(by, 1), "w": round(bw, 1), "h": round(bh, 1)}
                cur_y += bh + stage_gap

        if ungrouped:
            ux, uy = margin_x, (margin_top + max_cross + stage_gap) if stage_flow == "LR" else (cur_y + 14.0)
            for nid in ungrouped:
                b = node_boxes[nid]
                b["x"], b["y"] = round(ux, 1), round(uy, 1)
                ux += b["w"] + eff_h_gap * 0.75
    elif not all_manual:
        nids = [n["id"] for n in nodes]
        exp_r = {n["id"]: int(n["rank"]) for n in nodes if n.get("rank") is not None}
        ranks = assign_ranks(nids, edges, exp_r)
        by_r: Dict[int, List[str]] = defaultdict(list)
        for nid in nids:
            by_r[ranks[nid]].append(nid)
        sorted_r = sorted(by_r.keys())
        col_w = {r: max(node_boxes[nid]["w"] for nid in by_r[r]) for r in sorted_r}
        col_h = {r: sum(node_boxes[nid]["h"] for nid in by_r[r]) + v_gap * max(0, len(by_r[r]) - 1) for r in sorted_r}
        max_h = max(col_h.values()) if col_h else 120.0
        cx = margin_x
        for r in sorted_r:
            cy = margin_top + (max_h - col_h[r]) / 2.0
            for nid in by_r[r]:
                b = node_boxes[nid]
                b["x"] = round(cx + (col_w[r] - b["w"]) / 2.0, 1)
                b["y"] = round(cy, 1)
                cy += b["h"] + v_gap
            cx += col_w[r] + eff_h_gap

    all_x = [b["x"] for b in node_boxes.values()] + [sb["x"] for sb in stage_boxes.values()]
    all_y = [b["y"] for b in node_boxes.values()] + [sb["y"] for sb in stage_boxes.values()]
    sx = max(0.0, margin_x - min(all_x)) if all_x else 0.0
    sy = max(0.0, margin_top - min(all_y)) if all_y else 0.0
    if sx > 0 or sy > 0:
        for b in node_boxes.values():
            b["x"], b["y"] = round(b["x"] + sx, 1), round(b["y"] + sy, 1)
        for sb in stage_boxes.values():
            sb["x"], sb["y"] = round(sb["x"] + sx, 1), round(sb["y"] + sy, 1)

    cmax_x = max([b["x"] + b["w"] for b in node_boxes.values()] + [sb["x"] + sb["w"] for sb in stage_boxes.values()] + [700.0])
    cmax_y = max([b["y"] + b["h"] for b in node_boxes.values()] + [sb["y"] + sb["h"] for sb in stage_boxes.values()] + [340.0])
    return node_boxes, stage_boxes, {"margin_x": margin_x, "margin_top": margin_top, "content_max_x": round(cmax_x, 1), "content_max_y": round(cmax_y, 1)}


def port_anchor(box: Dict[str, Any], port: str, other_cx: float, other_cy: float, pad: float = 2.0) -> Tuple[float, float]:
    p = (port or "").strip().lower()
    cx, cy = box["x"] + box["w"] / 2.0, box["y"] + box["h"] / 2.0
    if p in {"left", "inlet"}:
        return round(box["x"] - pad, 1), round(cy, 1)
    if p in {"right", "outlet"}:
        return round(box["x"] + box["w"] + pad, 1), round(cy, 1)
    if p in {"top", "power"}:
        return round(cx, 1), round(box["y"] - pad, 1)
    if p in {"bottom", "waste", "signal"}:
        return round(cx, 1), round(box["y"] + box["h"] + pad, 1)
    # Auto border intersection
    dx, dy = other_cx - cx, other_cy - cy
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return cx, cy
    hw, hh = box["w"] / 2.0 + pad, box["h"] / 2.0 + pad
    scale = min(hw / abs(dx) if abs(dx) > 1e-6 else 1e9, hh / abs(dy) if abs(dy) > 1e-6 else 1e9)
    return round(cx + dx * scale, 1), round(cy + dy * scale, 1)


def render_explicit_marker(kind: str, tip_x: float, tip_y: float, dx: float, dy: float, color: str, elem_id: str) -> str:
    mag = math.hypot(dx, dy) or 1.0
    ux, uy = dx / mag, dy / mag
    px, py = -uy, ux
    if kind == "arrow":
        bx, by = tip_x - ux * 10.5, tip_y - uy * 10.5
        return (
            f'<polygon id="{escape(elem_id)}" points="{round(tip_x,1)},{round(tip_y,1)} '
            f'{round(bx + px * 4.6,1)},{round(by + py * 4.6,1)} {round(bx - px * 4.6,1)},{round(by - py * 4.6,1)}" '
            f'fill="{escape(color)}" stroke="{escape(color)}" stroke-width="0.5"/>'
        )
    if kind == "open_arrow":
        bx, by = tip_x - ux * 11.0, tip_y - uy * 11.0
        return (
            f'<polygon id="{escape(elem_id)}" points="{round(tip_x,1)},{round(tip_y,1)} '
            f'{round(bx + px * 5.0,1)},{round(by + py * 5.0,1)} {round(bx - px * 5.0,1)},{round(by - py * 5.0,1)}" '
            f'fill="#FFFFFF" stroke="{escape(color)}" stroke-width="1.5"/>'
        )
    if kind == "tbar":
        return (
            f'<line id="{escape(elem_id)}" x1="{round(tip_x + px * 7.5,1)}" y1="{round(tip_y + py * 7.5,1)}" '
            f'x2="{round(tip_x - px * 7.5,1)}" y2="{round(tip_y - py * 7.5,1)}" '
            f'stroke="{escape(color)}" stroke-width="2.8" stroke-linecap="round"/>'
        )
    return ""


def render_unit_shape(shape: str, x: float, y: float, w: float, h: float, fill: str, stroke: str, sw: float) -> str:
    s = shape.lower()
    if s == "reactor":
        # Double-walled jacketed reactor vessel
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" ry="12" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
            f'<rect x="{round(x + 4, 1)}" y="{round(y + 4, 1)}" width="{round(w - 8, 1)}" height="{round(h - 8, 1)}" rx="8" ry="8" fill="none" stroke="{escape(stroke)}" stroke-width="0.9" stroke-dasharray="4,2"/>'
        )
    if s == "cylinder":
        ry = 6.5
        cx, rx = round(x + w / 2.0, 1), round(w / 2.0, 1)
        body = f"M {x},{y + ry} L {x},{y + h - ry} A {rx},{ry} 0 0,0 {x + w},{y + h - ry} L {x + w},{y + ry} Z"
        return (
            f'<path d="{body}" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
            f'<ellipse cx="{cx}" cy="{y + ry}" rx="{rx}" ry="{ry}" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
        )
    if s == "pump":
        # Unit card + impeller circle emblem on left border
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" ry="8" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
            f'<circle cx="{round(x + 12, 1)}" cy="{round(y + h - 10, 1)}" r="6" fill="#FFFFFF" stroke="{escape(stroke)}" stroke-width="1.2"/>'
            f'<polygon points="{round(x + 16, 1)},{round(y + h - 10, 1)} {round(x + 9, 1)},{round(y + h - 13.5, 1)} {round(x + 9, 1)},{round(y + h - 6.5, 1)}" fill="{escape(stroke)}"/>'
        )
    if s == "valve":
        # Unit card + small P&ID bowtie valve symbol at bottom center
        mx, by = round(x + w / 2.0, 1), round(y + h - 7.0, 1)
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" ry="6" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
            f'<polygon points="{mx - 9},{by - 4} {mx - 9},{by + 4} {mx},{by} {mx + 9},{by - 4} {mx + 9},{by + 4} {mx},{by}" fill="{escape(stroke)}" fill-opacity="0.35" stroke="{escape(stroke)}" stroke-width="1"/>'
        )
    if s == "heater":
        # Unit card + thermal zigzag coil along bottom strip
        cy = round(y + h - 7.0, 1)
        zx = round(x + w * 0.25, 1)
        step = round((w * 0.5) / 6.0, 1)
        pts = " ".join(f"{round(zx + i * step, 1)},{cy + (-3.5 if i % 2 else 3.5)}" for i in range(7))
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" ry="8" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
            f'<polyline points="{pts}" fill="none" stroke="{escape(stroke)}" stroke-width="1.3"/>'
        )
    if s == "column":
        # Separator/filter column with internal packing lines
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" ry="10" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
            f'<line x1="{round(x + 8, 1)}" y1="{round(y + 8, 1)}" x2="{round(x + w - 8, 1)}" y2="{round(y + 8, 1)}" stroke="{escape(stroke)}" stroke-width="0.9" stroke-dasharray="3,2"/>'
            f'<line x1="{round(x + 8, 1)}" y1="{round(y + h - 8, 1)}" x2="{round(x + w - 8, 1)}" y2="{round(y + h - 8, 1)}" stroke="{escape(stroke)}" stroke-width="0.9" stroke-dasharray="3,2"/>'
        )
    if s == "sensor":
        dx = min(14.0, w * 0.12)
        cy = round(y + h / 2.0, 1)
        pts = f"{x + dx},{y} {x + w - dx},{y} {x + w},{cy} {x + w - dx},{y + h} {x + dx},{y + h} {x},{cy}"
        return f'<polygon points="{pts}" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
    if s == "milestone":
        # Amber roadmap milestone banner + diamond emblem
        mx, my = round(x + w - 14.0, 1), round(y + 12.0, 1)
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" ry="6" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{round(sw + 0.4, 1)}"/>'
            f'<polygon points="{mx},{my - 6} {mx + 6},{my} {mx},{my + 6} {mx - 6},{my}" fill="{escape(stroke)}"/>'
        )
    if s == "receptor":
        # Transmembrane biological receptor glyph (capsule + flanking transmembrane bars)
        r = round(min(w, h) / 2.0, 1)
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" ry="{r}" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{round(sw + 0.3, 1)}"/>'
            f'<line x1="{round(x + 12, 1)}" y1="{round(y - 3, 1)}" x2="{round(x + 12, 1)}" y2="{round(y + h + 3, 1)}" stroke="{escape(stroke)}" stroke-width="1.6"/>'
            f'<line x1="{round(x + w - 12, 1)}" y1="{round(y - 3, 1)}" x2="{round(x + w - 12, 1)}" y2="{round(y + h + 3, 1)}" stroke="{escape(stroke)}" stroke-width="1.6"/>'
        )
    if s == "gene":
        # Promoter/gene locus box with top bent transcription arrow accent
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" ry="3" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
            f'<path d="M {round(x + 10, 1)},{round(y + 11, 1)} L {round(x + 10, 1)},{round(y + 4, 1)} L {round(x + 24, 1)},{round(y + 4, 1)}" fill="none" stroke="{escape(stroke)}" stroke-width="1.4"/>'
        )
    if s == "cell":
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" ry="16" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
            f'<rect x="{round(x + 3.5, 1)}" y="{round(y + 3.5, 1)}" width="{round(w - 7, 1)}" height="{round(h - 7, 1)}" rx="13" ry="13" fill="none" stroke="{escape(stroke)}" stroke-width="0.8" stroke-opacity="0.6"/>'
        )
    if s == "diamond":
        cx, cy = round(x + w / 2.0, 1), round(y + h / 2.0, 1)
        return f'<polygon points="{cx},{y} {x + w},{cy} {cx},{y + h} {x},{cy}" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
    if s == "pill":
        r = round(min(w, h) / 2.0, 1)
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" ry="{r}" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
    if s == "rect":
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" ry="2" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" ry="8" fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="{sw}"/>'


def boxes_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], pad: float = 3.0) -> bool:
    return not (a[0] + a[2] + pad <= b[0] or b[0] + b[2] + pad <= a[0] or a[1] + a[3] + pad <= b[1] or b[1] + b[3] + pad <= a[1])


def detect_overlaps(node_boxes: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    items = list(node_boxes.items())
    out = []
    for i in range(len(items)):
        id1, b1 = items[i]
        for j in range(i + 1, len(items)):
            id2, b2 = items[j]
            ox = min(b1["x"] + b1["w"], b2["x"] + b2["w"]) - max(b1["x"], b2["x"])
            oy = min(b1["y"] + b1["h"], b2["y"] + b2["h"]) - max(b1["y"], b2["y"])
            if ox > 1.0 and oy > 1.0:
                out.append({"node_a": id1, "node_b": id2, "overlap_w": round(ox, 1), "overlap_h": round(oy, 1)})
    return out


def compile_apparatus_svg(
    spec: Dict[str, Any], presets_db: Dict[str, Any], font_override: str = ""
) -> Tuple[str, Dict[str, Any], Dict[str, Any]]:
    stage_themes = presets_db.get("stage_themes", {})
    comp_styles = presets_db.get("component_styles", {})
    flow_styles = presets_db.get("flow_styles", {})
    preset_name = str(spec.get("journal_preset", "nature_double"))
    preset = presets_db.get("presets", {}).get(preset_name, {})

    base_stack = (
        font_override
        or spec.get("font_family")
        or ", ".join(f"'{f}'" if " " in f else f for f in preset.get("font_stack", []))
        or DEFAULT_FONT_STACK
    )
    font_family = pick_svg_font_stack(json.dumps(spec, ensure_ascii=False), base_stack)
    font_size = float(spec.get("font_size", 12.2))
    sub_font_size = float(spec.get("sub_font_size", max(9.5, font_size - 2.2)))

    node_boxes, stage_boxes, bounds = compute_layout(spec, font_size, sub_font_size)
    edges = spec.get("edges") or spec.get("flows") or spec.get("connections") or []
    legend_items: List[Dict[str, Any]] = list(spec.get("legend", []) or [])
    if not legend_items:
        used_ft = []
        for e in edges:
            ft = str(e.get("flow_type") or e.get("relation_type") or "material").lower()
            if ft not in used_ft:
                used_ft.append(ft)
        for ft in used_ft:
            fs = flow_styles.get(ft, {"stroke": "#334155", "marker_end": "arrow", "dasharray": "none"})
            legend_items.append({"kind": "edge", "label": ft.replace("_", " ").title(), "flow_type": ft, **fs})

    annotations = list(spec.get("annotations", []) or [])
    ann_footer = [a for a in annotations if a.get("x") is None or a.get("y") is None]
    insets = list(spec.get("insets", []) or [])

    inset_band_h = 0.0
    if insets:
        max_ins_lines = max(len(ins.get("details") or []) for ins in insets)
        inset_band_h = 34.0 + max(1, max_ins_lines) * 16.0 + 18.0

    legend_cols = 3
    legend_rows = math.ceil(len(legend_items) / legend_cols) if legend_items else 0
    legend_h = (28.0 + legend_rows * 25.0 + 12.0) if legend_items else 0.0
    extra_bottom = (
        34.0
        + (inset_band_h + 18.0 if inset_band_h else 0.0)
        + (len(ann_footer) * 18.0 + 14.0 if ann_footer else 0.0)
        + (legend_h + 18.0 if legend_h else 0.0)
    )

    canvas_w = round(max(float(spec.get("canvas", {}).get("min_width", 820.0)), bounds["content_max_x"] + bounds["margin_x"]), 1)
    canvas_h = round(max(float(spec.get("canvas", {}).get("min_height", 380.0)), bounds["content_max_y"] + extra_bottom), 1)

    target_w_mm = float(spec.get("canvas", {}).get("width_mm") or preset.get("width_mm", 183.0))
    max_h_mm = float(spec.get("canvas", {}).get("max_height_mm") or preset.get("max_height_mm", 247.0))
    target_h_mm = round(target_w_mm * (canvas_h / canvas_w), 1)
    if target_h_mm > max_h_mm:
        sc = max_h_mm / target_h_mm
        target_h_mm = round(max_h_mm, 1)
        target_w_mm = round(target_w_mm * sc, 1)

    provenance_elements: List[Dict[str, Any]] = []

    # Layer 1: Background
    l1 = [
        '  <g id="layer-background" data-layer="background">',
        f'    <rect id="canvas-bg" x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="#FFFFFF"/>',
        "  </g>",
    ]

    # Layer 2: Stages / Phases
    l2 = ['  <g id="layer-stages" data-layer="stages">']
    for sid_key, sb in stage_boxes.items():
        st = sb["stage"]
        role = str(st.get("role", "default")).lower()
        th = stage_themes.get(role, stage_themes.get("default", {}))
        fill = st.get("fill") or th.get("fill", "#F8FAFC")
        stroke = st.get("stroke") or th.get("stroke", "#94A3B8")
        tcol = st.get("text_color") or th.get("text", "#1E293B")
        svg_id = f"stage-{sanitize_id(sid_key)}"
        sref = json.dumps(st.get("source_ref"), ensure_ascii=False) if st.get("source_ref") else ""
        title_txt = str(st.get("label", sid_key))
        l2.append(f'    <g id="{svg_id}" data-stage-id="{escape(sid_key)}" data-source-ref="{escape(sref)}">')
        l2.append(f"      <title>{escape(title_txt)}</title>")
        l2.append(
            f'      <rect x="{sb["x"]}" y="{sb["y"]}" width="{sb["w"]}" height="{sb["h"]}" rx="10" ry="10" '
            f'fill="{escape(fill)}" stroke="{escape(stroke)}" stroke-width="1.4"'
            + (' stroke-dasharray="6,3"' if role == "membrane" else "")
            + "/>"
        )
        l2.append(
            f'      <rect x="{sb["x"]}" y="{sb["y"]}" width="{sb["w"]}" height="28" rx="10" ry="10" '
            f'fill="{escape(stroke)}" fill-opacity="0.16" stroke="none"/>'
        )
        l2.append(
            f'      <text x="{sb["x"] + 12}" y="{sb["y"] + 19}" font-family="{escape(font_family)}" '
            f'font-size="{round(font_size - 0.5, 1)}" font-weight="700" fill="{escape(tcol)}">{escape(title_txt)}</text>'
        )
        l2.append("    </g>")
        provenance_elements.append({"id": sid_key, "svg_id": svg_id, "kind": "stage", "label": title_txt, "source_ref": st.get("source_ref")})
    l2.append("  </g>")

    # Layer 3: Flows / Pipes / Dependencies (lines/markers below nodes; edge-label pills above nodes!)
    l3 = ['  <g id="layer-edges" data-layer="edges">']
    l3_labels = ['  <g id="layer-edge-labels" data-layer="edge-labels">']
    all_boxes: Dict[str, Dict[str, Any]] = {**stage_boxes, **node_boxes}
    node_rects = [(b["x"], b["y"], b["w"], b["h"]) for b in node_boxes.values()]
    placed_labels: List[Tuple[float, float, float, float]] = []

    pair_counts: Dict[Tuple[str, str], int] = defaultdict(int)
    pair_seen: Dict[Tuple[str, str], int] = defaultdict(int)
    for e in edges:
        pair_counts[tuple(sorted([str(e.get("source")), str(e.get("target"))]))] += 1

    for idx, e in enumerate(edges):
        eid = e.get("id") or f"flow_{idx + 1}"
        src_id, tgt_id = e.get("source"), e.get("target")
        if src_id not in all_boxes or tgt_id not in all_boxes:
            continue
        sb, tb = all_boxes[src_id], all_boxes[tgt_id]
        scx, scy = sb["x"] + sb["w"] / 2.0, sb["y"] + sb["h"] / 2.0
        tcx, tcy = tb["x"] + tb["w"] / 2.0, tb["y"] + tb["h"] / 2.0

        ft = str(e.get("flow_type") or e.get("relation_type") or "material").lower()
        fstyle = flow_styles.get(ft, {"stroke": "#0072B2", "marker_end": "arrow", "dasharray": "none", "width": 2.0})
        stroke = e.get("stroke") or fstyle.get("stroke", "#0072B2")
        sw = float(e.get("stroke_width", fstyle.get("width", 2.0)))
        dash = e.get("stroke_dasharray") or fstyle.get("dasharray", "none")
        m_end = e.get("marker_end", fstyle.get("marker_end", "arrow"))

        x1, y1 = port_anchor(sb, e.get("source_port", ""), tcx, tcy, pad=2.0)
        x2, y2 = port_anchor(tb, e.get("target_port", ""), scx, scy, pad=3.0)

        pkey = tuple(sorted([str(src_id), str(tgt_id)]))
        occ = pair_seen[pkey]
        pair_seen[pkey] += 1
        coff = float(e.get("curve_offset", 0.0))
        if coff == 0.0:
            if pair_counts[pkey] > 1:
                coff = (28.0 if occ % 2 == 0 else -28.0) * (1 + occ // 2)
            elif ft in {"recycle", "reflux", "loop", "feedback_positive", "feedback_negative"}:
                coff = -72.0

        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / dist, dx / dist
        shorten = 8.0 if m_end in {"arrow", "open_arrow"} else (2.5 if m_end == "tbar" else 0.0)

        if abs(coff) > 1e-3:
            cpx = round(max(18.0, min(canvas_w - 18.0, mx + nx * coff)), 1)
            cpy = round(max(18.0, min(canvas_h - 18.0, my + ny * coff)), 1)
            edx, edy = x2 - cpx, y2 - cpy
            emag = math.hypot(edx, edy) or 1.0
            px2, py2 = round(x2 - (edx / emag) * shorten, 1), round(y2 - (edy / emag) * shorten, 1)
            path_d = f"M {x1} {y1} Q {cpx} {cpy} {px2} {py2}"

            def curve_pt(t: float) -> Tuple[float, float]:
                mt = 1.0 - t
                return (mt * mt * x1 + 2 * mt * t * cpx + t * t * x2, mt * mt * y1 + 2 * mt * t * cpy + t * t * y2)
        else:
            edx, edy = dx, dy
            px2, py2 = round(x2 - (dx / dist) * shorten, 1), round(y2 - (dy / dist) * shorten, 1)
            path_d = f"M {x1} {y1} L {px2} {py2}"

            def curve_pt(t: float) -> Tuple[float, float]:
                return (x1 + dx * t, y1 + dy * t)

        dash_attr = f' stroke-dasharray="{escape(str(dash))}"' if dash and dash != "none" else ""
        sref = json.dumps(e.get("source_ref"), ensure_ascii=False) if e.get("source_ref") else ""
        sid = f"edge-{sanitize_id(eid)}"

        l3.append(
            f'    <g id="{sid}" data-edge-id="{escape(eid)}" data-source="{escape(str(src_id))}" '
            f'data-target="{escape(str(tgt_id))}" data-flow-type="{escape(ft)}" data-source-ref="{escape(sref)}">'
        )
        l3.append(f"      <title>{escape(f'{src_id} --[{ft}]--> {tgt_id}')}</title>")
        l3.append(
            f'      <path id="{sid}-path" d="{path_d}" fill="none" stroke="{escape(stroke)}" '
            f'stroke-width="{sw}" stroke-linecap="round"{dash_attr}/>'
        )
        if m_end and m_end != "none":
            mk = render_explicit_marker(m_end, x2, y2, edx, edy, stroke, f"{sid}-marker-end")
            if mk:
                l3.append(f"      {mk}")

        raw_lbl = str(e.get("label", "") or "").strip()
        if ft == "unconfirmed" and "[?]" not in raw_lbl:
            raw_lbl = f"[?] {raw_lbl}".strip()
        if raw_lbl:
            efsize = max(9.5, round(font_size - 2.3, 1))
            ew = round(estimate_text_width(raw_lbl, efsize) + 12.0, 1)
            eh = round(efsize + 7.0, 1)
            is_horiz = abs(dy) < 28.0 and abs(coff) < 1e-3
            cands: List[Tuple[float, float]] = []
            if is_horiz:
                cx0, cy0 = curve_pt(0.5)
                cands.extend([(cx0, cy0 - 15.0), (cx0, cy0 + 16.0), (cx0, cy0)])
            else:
                for tv in (0.5, 0.36, 0.64, 0.28, 0.72):
                    ptx, pty = curve_pt(tv)
                    cands.extend([(ptx, pty), (ptx + nx * 18, pty + ny * 18), (ptx - nx * 18, pty - ny * 18), (ptx, pty - 18), (ptx, pty + 18)])
            cx_c, cy_c = cands[0]
            for px_c, py_c in cands:
                cbox = (px_c - ew / 2.0, py_c - eh / 2.0, ew, eh)
                if cbox[0] < 8 or cbox[0] + ew > canvas_w - 8:
                    continue
                if any(boxes_overlap(cbox, nr, 3.0) for nr in node_rects):
                    continue
                if any(boxes_overlap(cbox, pl, 4.0) for pl in placed_labels):
                    continue
                cx_c, cy_c = px_c, py_c
                break
            lx, ly = round(cx_c, 1), round(cy_c, 1)
            placed_labels.append((lx - ew / 2.0, ly - eh / 2.0, ew, eh))
            l3_labels.append(
                f'    <g id="{sid}-label-group">'
                f'<rect x="{round(lx - ew/2, 1)}" y="{round(ly - eh/2, 1)}" width="{ew}" height="{eh}" '
                f'rx="3.5" ry="3.5" fill="#FFFFFF" fill-opacity="0.95" stroke="{escape(stroke)}" stroke-opacity="0.38" stroke-width="0.75"/>'
                f'<text id="{sid}-label" x="{lx}" y="{round(ly + efsize * 0.34, 1)}" text-anchor="middle" '
                f'font-family="{escape(font_family)}" font-size="{efsize}" fill="#1E293B">{escape(raw_lbl)}</text></g>'
            )
        l3.append("    </g>")
        provenance_elements.append(
            {"id": eid, "svg_id": sid, "kind": "flow", "source": src_id, "target": tgt_id, "flow_type": ft, "label": raw_lbl, "source_ref": e.get("source_ref")}
        )
    l3.append("  </g>")
    l3_labels.append("  </g>")

    # Layer 4: Apparatus Components / Workflow Steps
    l4 = ['  <g id="layer-nodes" data-layer="nodes">']
    for nid, b in node_boxes.items():
        n = b["node"]
        ctype = str(n.get("component_type") or n.get("entity_type") or n.get("role") or "step").lower()
        cstyle = comp_styles.get(ctype, comp_styles.get("step", {}))
        shape = str(n.get("shape") or cstyle.get("shape", "rounded_rect"))
        fill = n.get("fill") or cstyle.get("fill", "#F8FAFC")
        stroke = n.get("stroke") or cstyle.get("stroke", "#0072B2")
        tcol = n.get("text_color") or cstyle.get("text", "#0F172A")
        sw = float(n.get("stroke_width", 1.7))
        sref = json.dumps(n.get("source_ref"), ensure_ascii=False) if n.get("source_ref") else ""
        sid = f"node-{sanitize_id(nid)}"

        l4.append(
            f'    <g id="{sid}" data-entity-id="{escape(nid)}" data-component-type="{escape(ctype)}" '
            f'data-step-number="{escape(str(n.get("step_number") or ""))}" '
            f'data-bbox="{b["x"]},{b["y"]},{b["w"]},{b["h"]}" data-source-ref="{escape(sref)}">'
        )
        l4.append(f"      <title>{escape(str(n.get('label', nid)))}</title>")
        l4.append("      " + render_unit_shape(shape, b["x"], b["y"], b["w"], b["h"], fill, stroke, sw))

        ll, sl = b["label_lines"], b["sub_lines"]
        lh, sh = font_size * 1.32, sub_font_size * 1.26
        tot_h = len(ll) * lh + (len(sl) * sh + 3.0 if sl else 0.0)
        sy = b["y"] + (b["h"] - tot_h) / 2.0 + font_size * 0.85
        cx = round(b["x"] + b["w"] / 2.0, 1)

        l4.append(
            f'      <text id="{sid}-label" x="{cx}" y="{round(sy, 1)}" text-anchor="middle" '
            f'font-family="{escape(font_family)}" font-size="{font_size}" font-weight="700" fill="{escape(tcol)}">'
        )
        for li, ln in enumerate(ll):
            l4.append(f'        <tspan x="{cx}" dy="{"0" if li == 0 else round(lh, 1)}">{escape(ln)}</tspan>')
        l4.append("      </text>")

        if sl:
            sub_y = sy + (len(ll) - 1) * lh + sh + 2.5
            l4.append(
                f'      <text id="{sid}-sublabel" x="{cx}" y="{round(sub_y, 1)}" text-anchor="middle" '
                f'font-family="{escape(font_family)}" font-size="{sub_font_size}" fill="#475569">'
            )
            for si, sln in enumerate(sl):
                l4.append(f'        <tspan x="{cx}" dy="{"0" if si == 0 else round(sh, 1)}">{escape(sln)}</tspan>')
            l4.append("      </text>")

        # Circular step number badge at top-left
        if n.get("step_number") is not None and str(n["step_number"]).strip():
            snum = str(n["step_number"]).strip()
            bx_s, by_s = round(b["x"] + 2.0, 1), round(b["y"] + 2.0, 1)
            l4.append(
                f'      <g id="{sid}-step-badge">'
                f'<circle cx="{bx_s}" cy="{by_s}" r="10.5" fill="{escape(stroke)}" stroke="#FFFFFF" stroke-width="1.4"/>'
                f'<text id="{sid}-step-text" x="{bx_s}" y="{round(by_s + 3.5, 1)}" text-anchor="middle" '
                f'font-family="{escape(font_family)}" font-size="9.2" font-weight="700" fill="#FFFFFF">{escape(snum)}</text></g>'
            )

        # Quantity badge (x2, x3) at top-right if qty > 1
        qty = n.get("qty")
        if qty is not None and float(qty) > 1:
            qtxt = f"x{int(qty)}" if float(qty).is_integer() else f"x{qty}"
            qx, qy = round(b["x"] + b["w"] - 14.0, 1), round(b["y"] - 8.0, 1)
            l4.append(
                f'      <g id="{sid}-qty-badge">'
                f'<rect x="{qx}" y="{qy}" width="24" height="15" rx="4" ry="4" fill="#0F172A"/>'
                f'<text x="{round(qx + 12, 1)}" y="{round(qy + 11, 1)}" text-anchor="middle" '
                f'font-family="{escape(font_family)}" font-size="8.8" font-weight="700" fill="#FFFFFF">{escape(qtxt)}</text></g>'
            )

        l4.append("    </g>")
        provenance_elements.append(
            {
                "id": nid,
                "svg_id": sid,
                "kind": "component",
                "component_type": ctype,
                "step_number": n.get("step_number"),
                "qty": qty,
                "label": n.get("label"),
                "sublabel": n.get("sublabel"),
                "source_ref": n.get("source_ref"),
            }
        )
    l4.append("  </g>")

    # Layer 5a: Local Zoom Inset Callouts (insets)
    l_insets = ['  <g id="layer-insets" data-layer="insets">']
    inset_start_y = bounds["content_max_y"] + 26.0
    if insets:
        n_ins = len(insets)
        avail_w = canvas_w - 2 * bounds["margin_x"]
        ins_gap = 20.0
        ins_w = round((avail_w - ins_gap * (n_ins - 1)) / n_ins, 1)
        for ii, ins in enumerate(insets):
            iid = ins.get("id") or f"inset_{ii + 1}"
            sid = f"inset-{sanitize_id(iid)}"
            ix = round(bounds["margin_x"] + ii * (ins_w + ins_gap), 1)
            iy = round(inset_start_y, 1)
            ih = round(inset_band_h, 1)
            tgt_id = ins.get("target_node")
            sref = json.dumps(ins.get("source_ref"), ensure_ascii=False) if ins.get("source_ref") else ""
            l_insets.append(f'    <g id="{sid}" data-inset-id="{escape(iid)}" data-target-node="{escape(str(tgt_id or ""))}" data-source-ref="{escape(sref)}">')
            if tgt_id and tgt_id in node_boxes:
                tb = node_boxes[tgt_id]
                tx_c = round(tb["x"] + tb["w"] / 2.0, 1)
                ty_b = round(tb["y"] + tb["h"], 1)
                l_insets.append(
                    f'      <line x1="{round(tb["x"] + tb["w"] * 0.35, 1)}" y1="{ty_b}" x2="{round(ix + 18, 1)}" y2="{iy}" '
                    f'stroke="#B45309" stroke-width="1.2" stroke-dasharray="4,3"/>'
                )
                l_insets.append(
                    f'      <line x1="{round(tb["x"] + tb["w"] * 0.65, 1)}" y1="{ty_b}" x2="{round(ix + ins_w - 18, 1)}" y2="{iy}" '
                    f'stroke="#B45309" stroke-width="1.2" stroke-dasharray="4,3"/>'
                )
            l_insets.append(
                f'      <rect x="{ix}" y="{iy}" width="{ins_w}" height="{ih}" rx="8" ry="8" '
                f'fill="#FFFBEB" stroke="#B45309" stroke-width="1.4" stroke-dasharray="5,3"/>'
            )
            l_insets.append(
                f'      <text x="{ix + 12}" y="{iy + 19}" font-family="{escape(font_family)}" '
                f'font-size="{round(sub_font_size + 0.6, 1)}" font-weight="700" fill="#78350F">{escape(str(ins.get("title", "Zoom Detail")))}</text>'
            )
            for di, dline in enumerate(ins.get("details") or []):
                l_insets.append(
                    f'      <text x="{ix + 18}" y="{round(iy + 36 + di * 16.0, 1)}" font-family="{escape(font_family)}" '
                    f'font-size="{round(sub_font_size, 1)}" fill="#334155">• {escape(str(dline))}</text>'
                )
            l_insets.append("    </g>")
            provenance_elements.append({"id": iid, "svg_id": sid, "kind": "inset", "target_node": tgt_id, "title": ins.get("title"), "source_ref": ins.get("source_ref")})
    l_insets.append("  </g>")

    # Layer 5: Annotations
    l5 = ['  <g id="layer-annotations" data-layer="annotations">']
    fy = (inset_start_y + inset_band_h + 20.0) if insets else (bounds["content_max_y"] + 28.0)
    for ai, ann in enumerate(annotations):
        aid = ann.get("id") or f"ann_{ai + 1}"
        txt = str(ann.get("text", "")).strip()
        if not txt:
            continue
        sid = f"ann-{sanitize_id(aid)}"
        sref = json.dumps(ann.get("source_ref"), ensure_ascii=False) if ann.get("source_ref") else ""
        if ann.get("x") is not None and ann.get("y") is not None:
            l5.append(
                f'    <text id="{sid}" x="{ann["x"]}" y="{ann["y"]}" font-family="{escape(font_family)}" '
                f'font-size="{round(sub_font_size, 1)}" fill="#334155" data-source-ref="{escape(sref)}">{escape(txt)}</text>'
            )
        else:
            l5.append(
                f'    <text id="{sid}" x="{bounds["margin_x"]}" y="{round(fy, 1)}" font-family="{escape(font_family)}" '
                f'font-size="{round(sub_font_size, 1)}" font-style="italic" fill="#475569" data-source-ref="{escape(sref)}">{escape(txt)}</text>'
            )
            fy += 18.0
        provenance_elements.append({"id": aid, "svg_id": sid, "kind": "annotation", "text": txt, "source_ref": ann.get("source_ref")})
    l5.append("  </g>")

    # Layer 6: Legend
    l6 = ['  <g id="layer-legend" data-layer="legend">']
    if legend_items:
        lx0, ly0 = bounds["margin_x"], round(fy + 8.0, 1)
        lw = round(canvas_w - 2 * bounds["margin_x"], 1)
        l6.append(f'    <rect id="legend-frame" x="{lx0}" y="{ly0}" width="{lw}" height="{legend_h}" rx="6" ry="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1"/>')
        l6.append(f'    <text x="{lx0 + 14}" y="{ly0 + 19}" font-family="{escape(font_family)}" font-size="{round(sub_font_size + 0.5, 1)}" font-weight="700" fill="#1E293B">Legend</text>')
        col_w = (lw - 28.0) / legend_cols
        for li, item in enumerate(legend_items):
            col, row = li % legend_cols, li // legend_cols
            ix, iy = round(lx0 + 14.0 + col * col_w, 1), round(ly0 + 40.0 + row * 25.0, 1)
            kind = str(item.get("kind", "edge")).lower()
            lbl = str(item.get("label", ""))
            lid = f"legend-item-{li + 1}"
            if kind == "edge":
                ft = str(item.get("flow_type") or item.get("relation_type") or "material").lower()
                fs = flow_styles.get(ft, {})
                st = item.get("stroke") or fs.get("stroke", "#334155")
                me = item.get("marker_end", fs.get("marker_end", "arrow"))
                da = item.get("dasharray") or fs.get("dasharray", "none")
                da_attr = f' stroke-dasharray="{escape(str(da))}"' if da and da != "none" else ""
                x_end = ix + 34.0
                line_end = x_end - (7.5 if me in {"arrow", "open_arrow"} else 1.5)
                mk = render_explicit_marker(me, x_end, iy - 3.5, 1.0, 0.0, st, f"{lid}-marker") if me and me != "none" else ""
                l6.append(
                    f'    <g id="{lid}" data-legend-kind="edge">'
                    f'<line x1="{ix}" y1="{iy - 3.5}" x2="{line_end}" y2="{iy - 3.5}" stroke="{escape(st)}" stroke-width="2.0"{da_attr}/>'
                    f'{mk}<text x="{ix + 44}" y="{iy}" font-family="{escape(font_family)}" '
                    f'font-size="{round(sub_font_size, 1)}" fill="#1E293B">{escape(lbl)}</text></g>'
                )
            else:
                ct = str(item.get("component_type") or item.get("role") or "step").lower()
                cs = comp_styles.get(ct, {})
                fl = item.get("fill") or cs.get("fill", "#E8F4FD")
                st = item.get("stroke") or cs.get("stroke", "#0072B2")
                l6.append(
                    f'    <g id="{lid}" data-legend-kind="node">'
                    f'<rect x="{ix}" y="{iy - 11}" width="24" height="14" rx="3.5" ry="3.5" fill="{escape(fl)}" stroke="{escape(st)}" stroke-width="1.4"/>'
                    f'<text x="{ix + 32}" y="{iy}" font-family="{escape(font_family)}" '
                    f'font-size="{round(sub_font_size, 1)}" fill="#1E293B">{escape(lbl)}</text></g>'
                )
    l6.append("  </g>")

    # Layer 7: Titles & Panel Labels
    l7 = ['  <g id="layer-titles-panels" data-layer="titles-panels">']
    if spec.get("panel_label"):
        l7.append(f'    <text id="figure-panel-label" x="18" y="30" font-family="{escape(font_family)}" font-size="{round(font_size + 5.5, 1)}" font-weight="700" fill="#0F172A">{escape(str(spec["panel_label"]))}</text>')
    if spec.get("title"):
        l7.append(f'    <text id="figure-title" x="{round(canvas_w / 2.0, 1)}" y="30" text-anchor="middle" font-family="{escape(font_family)}" font-size="{round(font_size + 3.5, 1)}" font-weight="700" fill="#0F172A">{escape(str(spec["title"]))}</text>')
    if spec.get("subtitle"):
        l7.append(f'    <text id="figure-subtitle" x="{round(canvas_w / 2.0, 1)}" y="50" text-anchor="middle" font-family="{escape(font_family)}" font-size="{round(sub_font_size + 0.5, 1)}" fill="#475569">{escape(str(spec["subtitle"]))}</text>')
    l7.append("  </g>")

    prov_meta = {
        "schema_version": "1.0.0",
        "case_id": spec.get("case_id"),
        "diagram_type": "apparatus_and_technical_route",
        "title": spec.get("title"),
        "element_count": len(provenance_elements),
        "uncertainties": spec.get("uncertainties", []),
    }
    metadata_block = f'  <metadata id="scientific-provenance">\n    <![CDATA[{json.dumps(prov_meta, ensure_ascii=False)}]]>\n  </metadata>'

    svg_doc = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{target_w_mm}mm" height="{target_h_mm}mm" viewBox="0 0 {canvas_w} {canvas_h}" version="1.1">',
            metadata_block,
            *l1,
            *l2,
            *l3,
            *l4,
            *l3_labels,
            *l_insets,
            *l5,
            *l6,
            *l7,
            "</svg>",
            "",
        ]
    )

    overlaps = detect_overlaps(node_boxes)
    layout_report = {
        "canvas": {"width": canvas_w, "height": canvas_h, "width_mm": target_w_mm, "height_mm": target_h_mm, "journal_preset": preset_name},
        "font_family": font_family,
        "node_count": len(node_boxes),
        "stage_count": len(stage_boxes),
        "edge_count": len(edges),
        "overlaps": overlaps,
        "overlap_free": len(overlaps) == 0,
    }
    prov_map = {
        "schema_version": "1.0.0",
        "case_id": spec.get("case_id"),
        "diagram_type": "apparatus_and_technical_route",
        "sources": spec.get("sources", []),
        "elements": provenance_elements,
        "uncertainties": spec.get("uncertainties", []),
    }
    return svg_doc, prov_map, layout_report


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile apparatus_spec.json to a 7-layer editable SVG.")
    parser.add_argument("--spec", required=True)
    parser.add_argument("--out-svg", required=True)
    parser.add_argument("--out-provenance", default="")
    parser.add_argument("--out-layout", default="")
    parser.add_argument("--font-family", default="")
    args = parser.parse_args()

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    svg_doc, prov_map, layout_report = compile_apparatus_svg(spec, load_presets(), font_override=args.font_family)

    out_svg = Path(args.out_svg)
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    out_svg.write_text(svg_doc, encoding="utf-8")
    if args.out_provenance:
        p = Path(args.out_provenance)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(prov_map, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.out_layout:
        p = Path(args.out_layout)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(layout_report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({"status": "ok", "svg": str(out_svg), "canvas": layout_report["canvas"], "overlap_free": layout_report["overlap_free"], "provenance_elements": len(prov_map["elements"])}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
