#!/usr/bin/env python3
"""Publication-grade Scientific Data Chart Renderer with Bidirectional Source Provenance.

Supports 10 chart types bound directly to real tabular data (CSV/TSV/XLSX/JSON):
  bar, grouped_bar, stacked_bar, line, scatter, box, violin, heatmap (long & wide),
  volcano, dotplot.

Key guarantees:
  - Bidirectional traceability: every plotted graphic artist is tagged with an explicit
    SVG `id` via Matplotlib `set_gid(...)` and recorded in `data_mapping.json`
    (`svg_to_data` AND `data_to_svg` with 1-based source row index, columns, raw values,
    source SHA256, and exact reproducibility command).
  - Journal presets (`nature_single`, `nature_onehalf`, `nature_double`, `science_double`,
    `cell_double`, `elsevier_double`, `slide_16x9`) with editable text (`svg.fonttype="none"`,
    `pdf.fonttype=42`), Okabe-Ito colorblind/grayscale-safe palettes, automatic CJK font
    discovery (`fc-list`), error-bar meaning footnotes, significance brackets with auto-headroom,
    and optional transparent background export.
"""

from __future__ import annotations

import argparse
from vector_heatmap import draw_heatmap, check_legend
import csv
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_OKABE_ITO = ["#0072B2", "#D55E00", "#009E73", "#E69F00", "#CC79A7", "#56B4E9", "#334155", "#000000"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sanitize_gid(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(raw).strip())
    return cleaned if cleaned and cleaned[0].isalpha() else f"el_{cleaned}"


def has_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" or "\u3000" <= ch <= "\u303f" for ch in text)


def discover_cjk_fonts() -> List[str]:
    found: List[str] = []
    if shutil.which("fc-list"):
        try:
            proc = subprocess.run(["fc-list", ":lang=zh", "family"], capture_output=True, text=True, timeout=6, check=False)
            if proc.returncode == 0:
                fams = [ln.split(",")[0].strip() for ln in proc.stdout.splitlines() if ln.strip()]
                for pref in ("Noto Sans CJK SC", "Noto Sans SC", "WenQuanYi Micro Hei", "Source Han Sans SC", "Microsoft YaHei", "SimHei"):
                    if pref in fams and pref not in found:
                        found.append(pref)
                if not found and fams:
                    found.append(fams[0])
        except Exception:
            pass
    for fallback in ("Noto Sans CJK SC", "Microsoft YaHei", "SimHei", "WenQuanYi Micro Hei"):
        if fallback not in found:
            found.append(fallback)
    return found


def load_presets() -> Dict[str, Any]:
    ref_dir = Path(__file__).resolve().parent.parent / "references"
    for fname in ("chart_presets.json", "apparatus_presets.json"):
        p = ref_dir / fname
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            if "journal_presets" not in data and "presets" in data:
                data["journal_presets"] = data["presets"]
            return data
    return {}


def load_rows(data_path: Path, sheet: Optional[str] = None) -> Tuple[List[str], List[Dict[str, Any]]]:
    suf = data_path.suffix.lower()
    if suf in {".csv", ".tsv"}:
        delim = "\t" if suf == ".tsv" else ","
        with data_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, delimiter=delim)
            return list(reader.fieldnames or []), list(reader)
    if suf == ".json":
        obj = json.loads(data_path.read_text(encoding="utf-8-sig"))
        rows = obj if isinstance(obj, list) else obj.get("rows", obj.get("data", []))
        cols: List[str] = []
        for r in rows:
            if isinstance(r, dict):
                for k in r.keys():
                    if k not in cols:
                        cols.append(k)
        return cols, [r for r in rows if isinstance(r, dict)]
    if suf in {".xlsx", ".xls"}:
        import pandas as pd  # type: ignore

        df = pd.read_excel(str(data_path), sheet_name=sheet or 0)
        return [str(c) for c in df.columns], df.to_dict(orient="records")
    raise RuntimeError(f"Unsupported data format: {suf}")


def to_float(v: Any) -> Optional[float]:
    if v is None:
        return None
    s = str(v).strip()
    if not s or s.lower() in {"na", "nan", "null", "none", "n/a", "-"}:
        return None
    try:
        fv = float(s)
        return fv if math.isfinite(fv) else None
    except ValueError:
        return None


def inject_svg_metadata(svg_path: Path, prov_meta: Dict[str, Any]) -> None:
    txt = svg_path.read_text(encoding="utf-8")
    if 'id="scientific-provenance"' in txt:
        return
    meta_xml = f'\n <metadata id="scientific-provenance">\n  <![CDATA[{json.dumps(prov_meta, ensure_ascii=False)}]]>\n </metadata>\n'
    m = re.search(r"<svg\b[^>]*>", txt)
    if m:
        pos = m.end()
        svg_path.write_text(txt[:pos] + meta_xml + txt[pos:], encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Render publication-grade scientific chart with bidirectional source mapping.")
    parser.add_argument("--data", required=True, help="Source data table (CSV/TSV/XLSX/JSON)")
    parser.add_argument("--chart-spec", required=True, help="Chart specification JSON")
    parser.add_argument("--out-prefix", required=True, help="Output file prefix (creates .svg, .pdf, .png)")
    parser.add_argument("--out-mapping", required=True, help="Output bidirectional data_mapping.json")
    parser.add_argument("--dpi", type=int, default=300, help="PNG DPI (default: 300)")
    parser.add_argument("--transparent", action="store_true", help="Export with transparent figure/axes background")
    args = parser.parse_args()

    import matplotlib  # type: ignore

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # type: ignore
    import numpy as np  # type: ignore

    data_path = Path(args.data)
    spec = json.loads(Path(args.chart_spec).read_text(encoding="utf-8-sig"))
    presets = load_presets()
    j_table = presets.get("journal_presets") or {}
    preset_name = str(spec.get("journal_preset") or "nature_double")
    jp = j_table.get(preset_name, j_table.get("nature_double", {}))

    columns, rows = load_rows(data_path, sheet=spec.get("sheet"))
    src_sha = sha256_file(data_path)
    heatmap_info = None
    chart_type = str(spec.get("chart_type") or "grouped_bar").strip().lower()

    x_col = spec.get("x_col") or spec.get("x")
    y_col = spec.get("y_col") or spec.get("y")
    group_col = spec.get("group_col") or spec.get("group") or spec.get("hue")
    err_col = spec.get("err_col") or spec.get("yerr") or spec.get("error_col")
    val_col = spec.get("value_col") or spec.get("z_col")
    row_col = spec.get("row_col")
    size_col = spec.get("size_col")
    color_col = spec.get("color_col")
    label_col = spec.get("label_col")
    n_col = spec.get("n_col")

    for field in (x_col, y_col, group_col, err_col, val_col, row_col, size_col, color_col, label_col, n_col):
        if field and field not in columns:
            raise ValueError(f"Unknown column {field!r}. Available: {columns}")
    if not rows:
        raise ValueError("No source records.")
    # Configure editable vector typography + CJK discovery
    base_pt = float(spec.get("base_font_pt") or jp.get("base_font_pt", 8.8))
    title_pt = float(spec.get("title_font_pt") or jp.get("title_font_pt", 10.2))
    tick_pt = float(spec.get("tick_font_pt") or jp.get("tick_font_pt", 7.8))
    lw_pt = float(spec.get("line_width_pt") or jp.get("line_width_pt", 1.4))
    ax_lw = float(spec.get("axis_width_pt") or jp.get("axis_width_pt", 0.85))

    raw_blob = json.dumps(spec, ensure_ascii=False) + json.dumps(rows[:50], ensure_ascii=False)
    font_list = list(spec.get("font_sans") or jp.get("font_stack") or ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"])
    if has_cjk(raw_blob):
        cjk_f = discover_cjk_fonts()
        font_list = cjk_f + [f for f in font_list if f not in cjk_f]

    plt.rcParams["svg.fonttype"] = "none"
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["font.sans-serif"] = font_list
    plt.rcParams["font.size"] = base_pt
    plt.rcParams["axes.linewidth"] = ax_lw

    pal_name = str(spec.get("palette") or "okabe_ito")
    pal_dict = presets.get("palettes") or {}
    palette = list(spec.get("colors") or pal_dict.get(pal_name) or DEFAULT_OKABE_ITO)
    markers = presets.get("markers") or ["o", "s", "^", "D", "v", "P", "X"]
    linestyles = presets.get("linestyles") or ["-", "--", "-.", ":"]

    width_mm = float(spec.get("width_mm") or jp.get("width_mm", 183.0))
    height_mm = float(spec.get("height_mm") or jp.get("default_height_mm", 108.0))
    transparent = bool(args.transparent or spec.get("transparent", False))

    fig, ax = plt.subplots(figsize=(width_mm / 25.4, height_mm / 25.4), constrained_layout=True)
    if transparent:
        fig.patch.set_alpha(0.0)
        ax.patch.set_alpha(0.0)

    svg_to_data: Dict[str, Dict[str, Any]] = {}
    data_to_svg: Dict[str, List[str]] = {}
    skipped_rows: List[Dict[str, Any]] = []
    legend_alignment: List[Dict[str, Any]] = []

    auto_sd_used = False
    missing_cells = []

    def bind_element(gid: str, row_idx: Any, payload: Dict[str, Any]) -> str:
        clean_id = sanitize_gid(gid)
        if clean_id in svg_to_data:
            k = 2
            while f"{clean_id}_{k}" in svg_to_data:
                k += 1
            clean_id = f"{clean_id}_{k}"
        if isinstance(row_idx, list):
            svg_to_data[clean_id] = {"source_file": data_path.name, "row_indices": row_idx, **payload}
            for ri_item in row_idx:
                data_to_svg.setdefault(str(ri_item), []).append(clean_id)
        else:
            svg_to_data[clean_id] = {"source_file": data_path.name, "row_index": row_idx, **payload}
            data_to_svg.setdefault(str(row_idx), []).append(clean_id)
        return clean_id

    def ordered_unique(col_name: str, explicit_order: Optional[List[str]] = None) -> List[str]:
        if explicit_order:
            return [str(v) for v in explicit_order]
        out: List[str] = []
        for r in rows:
            sv = str(r.get(col_name, "")).strip()
            if sv and sv not in out:
                out.append(sv)
        return out

    # ---------------- CHART RENDERERS ----------------
    if chart_type in {"bar", "grouped_bar", "stacked_bar"}:
        if not x_col or not y_col:
            raise KeyError(f"{chart_type} requires x_col and y_col. Available: {columns}")
        x_cats = ordered_unique(x_col, spec.get("category_order"))
        g_cats = ordered_unique(group_col, spec.get("series_order")) if group_col else [spec.get("series_label") or y_col]
        if chart_type == "bar" and len(g_cats)>1:
            chart_type = "grouped_bar"
        horizontal = bool(spec.get("horizontal", False))

        # Collect ALL rows per (x, g) so raw replicate observations aggregate cleanly (mean ± SD) instead of overwriting
        agg_mode = str(spec.get("agg") or "mean").strip().lower()
        cell_rows: Dict[Tuple[str, str], List[Tuple[int, float, Optional[float], Optional[str]]]] = {}
        for ridx, r in enumerate(rows, start=1):
            xv = str(r.get(x_col, "")).strip()
            gv = str(r.get(group_col, "")).strip() if group_col else g_cats[0]
            yv = to_float(r.get(y_col))
            if not xv or yv is None:
                skipped_rows.append({"row_index": ridx, "reason": f"Missing/non-numeric {y_col}"})
                continue
            ev = to_float(r.get(err_col)) if err_col else None
            nv = str(r.get(n_col)).strip() if n_col and r.get(n_col) not in (None, "") else None
            cell_rows.setdefault((xv, gv), []).append((ridx, yv, ev, nv))

        x_pos = np.arange(len(x_cats), dtype=float)
        n_g = len(g_cats)
        bar_w = (0.76 / max(1, n_g)) if chart_type == "grouped_bar" else 0.58
        positive = np.zeros(len(x_cats), dtype=float)
        negative = np.zeros(len(x_cats), dtype=float)
        y_top_seen = 0.0
        rng_bar = np.random.default_rng(42)

        for gi, gv in enumerate(g_cats):
            col = (spec.get("color_map") or {}).get(gv, palette[gi % len(palette)])
            legend_alignment.append({"series": gv, "color": col})
            offs = (gi - (n_g - 1) / 2.0) * bar_w if chart_type == "grouped_bar" else 0.0
            labelled = False
            for xi, xv in enumerate(x_cats):
                entries = cell_rows.get((xv, gv))
                if not entries:
                    missing_cells.append({"group":gv, "x":xv})
                    continue
                if len(entries) == 1:
                    ridx, yv, ev, nv = entries[0]
                    row_ref: Any = ridx
                    raw_vals = [yv]
                    gid_seed = f"bar-r{ridx}-{xv}-{gv}"
                else:
                    raw_vals = [e[1] for e in entries]
                    row_ref = [e[0] for e in entries]
                    arr_v = np.asarray(raw_vals, dtype=float)
                    if agg_mode == "median":
                        yv = float(np.median(arr_v))
                    elif agg_mode == "sum":
                        yv = float(np.sum(arr_v))
                    else:
                        yv = float(np.mean(arr_v))
                    if err_col and any(e[2] is not None for e in entries):
                        ev = float(np.mean([e[2] for e in entries if e[2] is not None]))
                    elif agg_mode != "sum" and len(raw_vals) >= 2:
                        ev = float(np.std(arr_v, ddof=1))
                        auto_sd_used = True
                    else:
                        ev = None
                    nv = str(len(raw_vals))
                    gid_seed = f"bar-r{row_ref[0]}_{row_ref[-1]}-{xv}-{gv}"

                bottoms = negative if yv < 0 else positive
                pos = x_pos[xi] + offs
                lbl_for_leg = gv if not labelled else "_nolegend_"
                labelled = True
                gid = bind_element(
                    gid_seed,
                    row_ref,
                    {
                        "x_col": x_col, "y_col": y_col, "group_col": group_col, "err_col": err_col,
                        "x": xv, "group": gv, "y": round(yv, 6), "err": round(ev, 6) if ev is not None else None,
                        "n": len(raw_vals), "agg": agg_mode if len(raw_vals) > 1 else "raw", "raw_values": raw_vals,
                    },
                )
                if horizontal:
                    rects = ax.barh(
                        pos, yv, height=bar_w * 0.92, left=bottoms[xi] if chart_type == "stacked_bar" else 0.0,
                        xerr=ev if ev is not None else None, capsize=3, color=col, edgecolor="#1E293B", linewidth=0.65,
                        label=lbl_for_leg, error_kw={"ecolor": "#0F172A", "elinewidth": 1.0, "capthick": 1.0},
                    )
                else:
                    rects = ax.bar(
                        pos, yv, width=bar_w * 0.92, bottom=bottoms[xi] if chart_type == "stacked_bar" else 0.0,
                        yerr=ev if ev is not None else None, capsize=3, color=col, edgecolor="#1E293B", linewidth=0.65,
                        label=lbl_for_leg, error_kw={"ecolor": "#0F172A", "elinewidth": 1.0, "capthick": 1.0},
                    )
                for rect in rects:
                    rect.set_gid(gid)
                if len(entries) > 1 and spec.get("show_points", True) and not horizontal and chart_type != "stacked_bar":
                    for r_e, y_e, _, _ in entries:
                        jx = pos + float(rng_bar.uniform(-bar_w * 0.18, bar_w * 0.18))
                        ax.scatter([jx], [y_e], color="#0F172A", s=14, alpha=0.7, zorder=4)
                top_val = (bottoms[xi] if chart_type == "stacked_bar" else 0.0) + max(yv + (ev or 0.0), max(raw_vals) if (len(entries) > 1 and spec.get("show_points", True)) else yv)
                y_top_seen = max(y_top_seen, top_val)
                if chart_type == "stacked_bar":
                    bottoms[xi] += yv
                if spec.get("show_values", False) and not horizontal:
                    val_str = f"{yv:g}" + (f"\n(n={nv})" if (nv and n_col) else "")
                    ax.text(pos, top_val + max(abs(y_top_seen) * 0.02, 0.2), val_str, ha="center", va="bottom", fontsize=max(6.2, tick_pt - 0.6), color="#1E293B")

        if horizontal:
            ax.set_yticks(x_pos)
            ax.set_yticklabels(x_cats, fontsize=tick_pt)
            ax.set_xlabel(spec.get("y_label") or y_col, fontsize=base_pt, fontweight="bold")
            ax.set_ylabel(spec.get("x_label") or x_col, fontsize=base_pt, fontweight="bold")
            ax.xaxis.grid(True, linestyle="--", alpha=0.35, color="#94A3B8")
        else:
            ax.set_xticks(x_pos)
            rot = int(spec.get("x_rotation", 28 if (len(x_cats) >= 6 or any(len(c) > 14 for c in x_cats)) else 0))
            ax.set_xticklabels(x_cats, fontsize=tick_pt, rotation=rot, ha="right" if rot else "center")
            ax.set_xlabel(spec.get("x_label") or x_col, fontsize=base_pt, fontweight="bold")
            ax.set_ylabel(spec.get("y_label") or y_col, fontsize=base_pt, fontweight="bold")
            ax.yaxis.grid(True, linestyle="--", alpha=0.35, color="#94A3B8")
            ax.set_axisbelow(True)

        # Significance brackets with automatic headroom
        sigs = spec.get("significance") or []
        if sigs and not horizontal:
            y_lo, y_hi = ax.get_ylim()
            base_h = max(y_hi, y_top_seen)
            step_h = max(base_h * 0.10, (y_hi - y_lo) * 0.11, 1.0)
            for si, sg in enumerate(sigs):
                x1_raw, x2_raw = sg.get("x1", 0), sg.get("x2", 1)
                x1_v = float(x_cats.index(x1_raw)) if isinstance(x1_raw, str) and x1_raw in x_cats else float(x1_raw)
                x2_v = float(x_cats.index(x2_raw)) if isinstance(x2_raw, str) and x2_raw in x_cats else float(x2_raw)
                yb = base_h + step_h * (0.45 + si * 0.95)
                h_leg = step_h * 0.22
                b_line = ax.plot([x1_v, x1_v, x2_v, x2_v], [yb - h_leg, yb, yb, yb - h_leg], color="#0F172A", linewidth=1.0)[0]
                b_line.set_gid(f"sig-bracket-{si + 1}")
                ax.text((x1_v + x2_v) / 2.0, yb + step_h * 0.08, str(sg.get("label", "*")), ha="center", va="bottom", fontsize=max(7.0, tick_pt), fontweight="bold", color="#0F172A")
            ax.set_ylim(y_lo, base_h + step_h * (len(sigs) + 0.9))

        if group_col and len(g_cats) > 1:
            ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=tick_pt, title=spec.get("legend_title") or group_col, title_fontsize=tick_pt)

    elif chart_type == "line":
        g_cats = ordered_unique(group_col, spec.get("series_order")) if group_col else [spec.get("series_label") or y_col]
        for gi, gv in enumerate(g_cats):
            col = (spec.get("color_map") or {}).get(gv, palette[gi % len(palette)])
            mk = markers[gi % len(markers)]
            ls = linestyles[gi % len(linestyles)]
            legend_alignment.append({"series": gv, "color": col, "marker": mk, "linestyle": ls})
            pts = []
            for ridx, r in enumerate(rows, start=1):
                if group_col and str(r.get(group_col, "")).strip() != gv:
                    continue
                xv = to_float(r.get(x_col))
                yv = to_float(r.get(y_col))
                if yv is None:
                    skipped_rows.append({"row_index": ridx, "reason": f"Non-numeric {y_col}"})
                    continue
                ev = to_float(r.get(err_col)) if err_col else None
                pts.append((ridx, xv if xv is not None else str(r.get(x_col, "")).strip(), yv, ev))
            if not pts:
                continue
            replicate_mode=spec.get("replicate_mode","raw")
            if replicate_mode not in {"raw","mean_sd"}:
                raise ValueError("Use raw or mean_sd for replicate_mode.")
            if replicate_mode=="mean_sd":
                if err_col:
                    raise ValueError("Do not recompute sample SD from a pre-summarized error column.")
                groups = {}
                for rnum,xval,yval,_ in pts:
                    groups.setdefault(xval,[]).append((rnum,yval))
                pts = []
                for xval,group in groups.items():
                    vals=[y for _,y in group]
                    err=float(np.std(vals,ddof=1)) if len(vals)>1 else None
                    auto_sd_used |= err is not None
                    pts.append(([i for i,_ in group],xval,float(np.mean(vals)),err))
            xs = [p[1] for p in pts]
            ys = [p[2] for p in pts]
            es = [p[3] for p in pts]
            line_obj = ax.plot(xs, ys, color=col, marker=mk, linestyle=ls, linewidth=lw_pt, markersize=5.2, label=gv)[0]
            line_obj.set_gid(sanitize_gid(f"series-{gi+1}-{gv}"))
            if any(e is not None for e in es):
                ax.errorbar(xs, ys, yerr=[e if e is not None else np.nan for e in es], fmt="none", ecolor=col, elinewidth=1.0, capsize=2.8, alpha=0.85)
            for ridx, xv_i, yv_i, ev_i in pts:
                sc = ax.scatter([xv_i], [yv_i], color=col, marker=mk, s=22, zorder=4)
                first_id = ridx[0] if isinstance(ridx,list) else ridx
                gid = bind_element(f"pt-r{first_id}-{gv}", ridx, {"x_col": x_col, "y_col": y_col, "group": gv, "x": xv_i, "y": yv_i, "err": ev_i, "replicate_mode":replicate_mode})
                sc.set_gid(gid)
        ax.set_xlabel(spec.get("x_label") or x_col, fontsize=base_pt, fontweight="bold")
        ax.set_ylabel(spec.get("y_label") or y_col, fontsize=base_pt, fontweight="bold")
        ax.grid(True, linestyle="--", alpha=0.35, color="#94A3B8")
        if len(g_cats) > 1 or group_col:
            ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=tick_pt)

    elif chart_type in {"scatter", "volcano", "dotplot"}:
        if chart_type == "volcano":
            fc_thr = float(spec.get("fc_threshold", 1.0))
            p_thr = float(spec.get("p_threshold", 0.05))
            neglog_thr = -math.log10(max(p_thr, 1e-300))
            is_raw_p = bool(spec.get("y_is_pvalue", False))
            ax.axvline(-fc_thr, color="#64748B", linestyle="--", linewidth=0.9)
            ax.axvline(fc_thr, color="#64748B", linestyle="--", linewidth=0.9)
            ax.axhline(neglog_thr, color="#64748B", linestyle="--", linewidth=0.9)
            cat_colors = {"Up": "#D55E00", "Down": "#0072B2", "NS": "#94A3B8"}
            for k, v in cat_colors.items():
                legend_alignment.append({"series": k, "color": v})
            seen_leg = set()
            for ridx, r in enumerate(rows, start=1):
                xv = to_float(r.get(x_col))
                yv_raw = to_float(r.get(y_col))
                if xv is None or yv_raw is None:
                    skipped_rows.append({"row_index": ridx, "reason": "Missing x/y"})
                    continue
                yv = (-math.log10(max(yv_raw, 1e-300))) if is_raw_p else yv_raw
                state = "Up" if (xv >= fc_thr and yv >= neglog_thr) else ("Down" if (xv <= -fc_thr and yv >= neglog_thr) else "NS")
                lbl_l = state if state not in seen_leg else "_nolegend_"
                seen_leg.add(state)
                sc = ax.scatter([xv], [yv], color=cat_colors[state], s=26 if state != "NS" else 16, alpha=0.88, edgecolors="#FFFFFF", linewidths=0.35, label=lbl_l)
                gid = bind_element(f"volcano-r{ridx}", ridx, {"x_col": x_col, "y_col": y_col, "x": xv, "y": yv, "state": state, "label": r.get(label_col) if label_col else None})
                sc.set_gid(gid)
                if label_col and state != "NS" and r.get(label_col):
                    ax.annotate(str(r[label_col]), (xv, yv), xytext=(4, 3), textcoords="offset points", fontsize=max(6.2, tick_pt - 0.8), color="#0F172A")
            ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=tick_pt)
        elif chart_type == "dotplot":
            x_cats = ordered_unique(x_col, spec.get("category_order"))
            y_cats = ordered_unique(y_col)
            s_vals = [to_float(r.get(size_col)) for r in rows] if size_col else []
            s_max = max((v for v in s_vals if v is not None), default=1.0) or 1.0
            c_vals = [to_float(r.get(color_col)) for r in rows] if color_col else []
            c_min = min((v for v in c_vals if v is not None), default=0.0)
            c_max = max((v for v in c_vals if v is not None), default=1.0)
            cmap = plt.get_cmap(spec.get("cmap") or "viridis")
            mappable = None
            for ridx, r in enumerate(rows, start=1):
                xs, ys = str(r.get(x_col, "")).strip(), str(r.get(y_col, "")).strip()
                if xs not in x_cats or ys not in y_cats:
                    continue
                sv = to_float(r.get(size_col)) if size_col else 1.0
                cv = to_float(r.get(color_col)) if color_col else 0.5
                if sv is None or cv is None:
                    skipped_rows.append({"row_index": ridx, "reason": "Non-numeric size/color"})
                    continue
                sz = 28.0 + 180.0 * (sv / s_max)
                sc = ax.scatter([x_cats.index(xs)], [y_cats.index(ys)], s=[sz], c=[cv], cmap=cmap, vmin=c_min, vmax=c_max, edgecolors="#1E293B", linewidths=0.6)
                mappable = sc
                gid = bind_element(f"dot-r{ridx}", ridx, {"x": xs, "y": ys, "size": sv, "color": cv})
                sc.set_gid(gid)
            ax.set_xticks(range(len(x_cats)))
            ax.set_xticklabels(x_cats, fontsize=tick_pt, rotation=24 if len(x_cats) > 5 else 0)
            ax.set_yticks(range(len(y_cats)))
            ax.set_yticklabels(y_cats, fontsize=tick_pt)
            if mappable is not None and color_col:
                cb = fig.colorbar(mappable, ax=ax, pad=0.02)
                if cb.solids is not None:
                    cb.solids.set_rasterized(False)
                cb.set_label(spec.get("color_label") or color_col, fontsize=tick_pt)
        else:
            g_cats = ordered_unique(group_col, spec.get("series_order")) if group_col else [spec.get("series_label") or y_col]
            for gi, gv in enumerate(g_cats):
                col = (spec.get("color_map") or {}).get(gv, palette[gi % len(palette)])
                mk = markers[gi % len(markers)]
                legend_alignment.append({"series": gv, "color": col, "marker": mk})
                first = True
                for ridx, r in enumerate(rows, start=1):
                    if group_col and str(r.get(group_col, "")).strip() != gv:
                        continue
                    xv, yv = to_float(r.get(x_col)), to_float(r.get(y_col))
                    if xv is None or yv is None:
                        skipped_rows.append({"row_index": ridx, "reason": "Non-numeric x/y"})
                        continue
                    sc = ax.scatter([xv], [yv], color=col, marker=mk, s=36, alpha=0.88, edgecolors="#1E293B", linewidths=0.45, label=gv if first else "_nolegend_")
                    first = False
                    gid = bind_element(f"pt-r{ridx}-{gv}", ridx, {"x_col": x_col, "y_col": y_col, "group": gv, "x": xv, "y": yv})
                    sc.set_gid(gid)
                    if label_col and r.get(label_col):
                        ax.annotate(str(r[label_col]), (xv, yv), xytext=(4, 3), textcoords="offset points", fontsize=max(6.2, tick_pt - 0.8))
            if len(g_cats) > 1 or group_col:
                ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=tick_pt)
        ax.set_xlabel(spec.get("x_label") or x_col, fontsize=base_pt, fontweight="bold")
        ax.set_ylabel(spec.get("y_label") or y_col, fontsize=base_pt, fontweight="bold")
        ax.grid(True, linestyle="--", alpha=0.35, color="#94A3B8")

    elif chart_type in {"box", "violin"}:
        x_cats = ordered_unique(x_col, spec.get("category_order"))
        grouped_vals: List[List[float]] = []
        grouped_rows: List[List[Tuple[int, float]]] = []
        for xc in x_cats:
            vals, rlist = [], []
            for ridx, r in enumerate(rows, start=1):
                if str(r.get(x_col, "")).strip() == xc:
                    fv = to_float(r.get(y_col))
                    if fv is not None:
                        vals.append(fv)
                        rlist.append((ridx, fv))
                    else:
                        skipped_rows.append({"row_index": ridx, "reason": f"Non-numeric {y_col}"})
            grouped_vals.append(vals)
            grouped_rows.append(rlist)

        positions = list(range(1, len(x_cats) + 1))
        if chart_type == "box":
            bp = ax.boxplot(grouped_vals, positions=positions, patch_artist=True, widths=0.55, medianprops={"color": "#0F172A", "linewidth": 1.6})
            for bi, patch in enumerate(bp["boxes"]):
                col = palette[bi % len(palette)]
                patch.set_facecolor(col)
                patch.set_alpha(0.75)
                patch.set_edgecolor("#1E293B")
                patch.set_gid(sanitize_gid(f"box-{x_cats[bi]}"))
                legend_alignment.append({"series": x_cats[bi], "color": col})
        else:
            vp = ax.violinplot(grouped_vals, positions=positions, showmeans=True, showmedians=True)
            for bi, body in enumerate(vp["bodies"]):
                col = palette[bi % len(palette)]
                body.set_facecolor(col)
                body.set_alpha(0.72)
                body.set_edgecolor("#1E293B")
                body.set_gid(sanitize_gid(f"violin-{x_cats[bi]}"))
                legend_alignment.append({"series": x_cats[bi], "color": col})

        # Overlay jittered source points with exact per-row GIDs
        rng = np.random.default_rng(42)
        for bi, rlist in enumerate(grouped_rows):
            for ridx, fv in rlist:
                jx = positions[bi] + float(rng.uniform(-0.12, 0.12))
                sc = ax.scatter([jx], [fv], color="#0F172A", s=16, alpha=0.72, zorder=4)
                gid = bind_element(f"obs-r{ridx}-{x_cats[bi]}", ridx, {"x_col": x_col, "y_col": y_col, "x": x_cats[bi], "y": fv})
                sc.set_gid(gid)
        ax.set_xticks(positions)
        ax.set_xticklabels(x_cats, fontsize=tick_pt)
        ax.set_xlabel(spec.get("x_label") or x_col, fontsize=base_pt, fontweight="bold")
        ax.set_ylabel(spec.get("y_label") or y_col, fontsize=base_pt, fontweight="bold")
        ax.yaxis.grid(True, linestyle="--", alpha=0.35, color="#94A3B8")

    elif chart_type == "heatmap":
        heatmap_info = draw_heatmap(fig, ax, rows, columns, spec, x_col, y_col, group_col,
                                    bind_element, skipped_rows, tick_pt, base_pt)
    elif chart_type in {"pie", "donut"}:
        if not x_col or not y_col:
            raise KeyError(f"{chart_type} requires x_col and y_col. Available: {columns}")
        labels_p, vals_p, ridxs_p = [], [], []
        for ridx, r in enumerate(rows, start=1):
            xv = str(r.get(x_col, "")).strip()
            yv = to_float(r.get(y_col))
            if not xv or yv is None or yv < 0:
                skipped_rows.append({"row_index": ridx, "reason": f"Missing/negative {y_col}"})
                continue
            labels_p.append(xv)
            vals_p.append(yv)
            ridxs_p.append(ridx)
        pie_pal = palette if (spec.get("colors") or spec.get("palette")) else list(pal_dict.get("grayscale_safe") or ["#0F172A", "#0072B2", "#E69F00", "#009E73", "#CC79A7", "#94A3B8"])
        cols_p = [pie_pal[i % len(pie_pal)] for i in range(len(labels_p))]
        w_props = {"edgecolor": "#FFFFFF", "linewidth": 1.4}
        if chart_type == "donut":
            w_props["width"] = 0.45
        wedges, _, autotexts = ax.pie(
            vals_p, colors=cols_p, autopct="%1.1f%%", startangle=90,
            pctdistance=0.76 if chart_type == "donut" else 0.64,
            wedgeprops=w_props, textprops={"fontsize": max(6.8, tick_pt), "fontweight": "bold"},
        )
        for i, w in enumerate(wedges):
            gid = bind_element(f"wedge-r{ridxs_p[i]}-{labels_p[i]}", ridxs_p[i], {"x_col": x_col, "y_col": y_col, "label": labels_p[i], "value": vals_p[i]})
            w.set_gid(gid)
            legend_alignment.append({"series": labels_p[i], "color": cols_p[i], "value": vals_p[i]})
            hx = cols_p[i].lstrip("#")
            if len(hx) == 6:
                lum = 0.299 * int(hx[0:2], 16) + 0.587 * int(hx[2:4], 16) + 0.114 * int(hx[4:6], 16)
                autotexts[i].set_color("#0F172A" if lum > 145 else "#FFFFFF")
            else:
                autotexts[i].set_color("#FFFFFF")
        ax.legend(wedges, [f"{l} ({v:g})" for l, v in zip(labels_p, vals_p)], title=spec.get("legend_title") or x_col, loc="center left", bbox_to_anchor=(1.0, 0.5), frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=tick_pt, title_fontsize=tick_pt)
        ax.set_aspect("equal")

    else:
        raise ValueError(f"Unsupported chart_type: {chart_type}")

    # Axis scales & styling
    if chart_type not in {"heatmap", "pie", "donut"}:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        if spec.get("y_scale") and str(spec["y_scale"]).lower() != "linear":
            ax.set_yscale(str(spec["y_scale"]).lower())
        if spec.get("x_scale") and str(spec["x_scale"]).lower() != "linear":
            ax.set_xscale(str(spec["x_scale"]).lower())
        if spec.get("y_lim") and len(spec["y_lim"]) == 2:
            ax.set_ylim(spec["y_lim"][0], spec["y_lim"][1])

    if chart_type in {"bar","grouped_bar","stacked_bar","line","scatter"}:
        swap = chart_type in {"bar","grouped_bar","stacked_bar"} and horizontal
        for axis, code in ((ax.xaxis,"y" if swap else "x"),(ax.yaxis,"x" if swap else "y")):
            unit = spec.get(code+"_unit")
            lab = axis.get_label_text()
            if unit and not (lab.endswith(f"({unit})") or lab.endswith(f"[{unit}]") or lab.endswith(f" {unit}") or lab==str(unit)):
                axis.set_label_text(f"{lab} ({unit})")
    if not svg_to_data and chart_type in {"bar","grouped_bar","stacked_bar","line","scatter","heatmap"}:
        raise ValueError("No usable values for the requested data mapping.")
    legend_ok = check_legend(ax,[r["series"] for r in legend_alignment]) if chart_type in {
        "bar","grouped_bar","stacked_bar","line","scatter"} else None
    # Titles, panel label & scientific footnote (constrained_layout-safe via supxlabel!)
    if spec.get("title"):
        ax.set_title(str(spec["title"]), fontsize=title_pt, fontweight="bold", pad=10, color="#0F172A")
    if spec.get("panel_label"):
        pl_el = fig.text(0.01, 0.985, str(spec["panel_label"]), fontsize=title_pt + 2.5, fontweight="bold", ha="left", va="top", color="#0F172A")
        pl_el.set_gid("figure-panel-label")

    foot_parts: List[str] = []
    if spec.get("subtitle"):
        foot_parts.append(str(spec["subtitle"]))
    if err_col and spec.get("error_bar_type"):
        foot_parts.append(f"Error bars: mean ± {spec['error_bar_type']}")
    elif auto_sd_used:
        foot_parts.append("Error bars: mean ± SD (aggregated from replicate rows)")
    if spec.get("sample_size"):
        foot_parts.append(str(spec["sample_size"]))
    if spec.get("footnote"):
        foot_parts.append(str(spec["footnote"]))
    if foot_parts:
        fig.supxlabel(" | ".join(foot_parts), fontsize=max(6.2, tick_pt - 0.8), style="italic", color="#475569")

    out_prefix = Path(args.out_prefix)
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    svg_out = out_prefix.with_suffix(".svg")
    pdf_out = out_prefix.with_suffix(".pdf")
    png_out = out_prefix.with_suffix(".png")

    fig.savefig(str(svg_out), format="svg", transparent=transparent)
    fig.savefig(str(pdf_out), format="pdf", transparent=transparent)
    fig.savefig(str(png_out), format="png", dpi=args.dpi, transparent=transparent)
    plt.close(fig)

    prov_meta = {
        "schema_version": "1.1.0",
        "chart_type": chart_type,
        "journal_preset": preset_name,
        "source_file": data_path.name,
        "source_sha256": src_sha,
        "mapped_elements": len(svg_to_data),
        "skipped_rows": len(skipped_rows),
    }
    inject_svg_metadata(svg_out, prov_meta)
    import xml.etree.ElementTree as ET
    from collections import Counter
    ids = Counter(e.get("id") for e in ET.parse(svg_out).iter())
    bad_ids = [k for k in svg_to_data if ids[k] != 1]
    if bad_ids:
        raise ValueError(f"Ambiguous or absent mapped SVG IDs: {bad_ids[:8]}")

    mapping_doc = {
        "schema_version": "1.1.0",
        "source_file": str(data_path),
        "source_sha256": src_sha,
        "chart_type": chart_type,
        "journal_preset": preset_name,
        "dimensions_mm": {"width_mm": width_mm, "height_mm": height_mm},
        "repro_command": f"python3 scripts/render_data_chart.py --data {data_path.name} --chart-spec {Path(args.chart_spec).name} --out-prefix {out_prefix.name} --out-mapping {Path(args.out_mapping).name} --dpi {args.dpi}",
        "columns": columns,
        "row_count": len(rows),
        "mapped_element_count": len(svg_to_data),
        "skipped_rows": skipped_rows,
        "legend_series_alignment": legend_alignment,
        "legend_bijection_verified": legend_ok,
        "missing_cells": missing_cells,
        "heatmap": heatmap_info,
        "svg_to_data": svg_to_data,
        "data_to_svg": data_to_svg,
        "outputs": {"svg": str(svg_out), "pdf": str(pdf_out), "png": str(png_out)},
    }
    mp = Path(args.out_mapping)
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text(json.dumps(mapping_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({"status": "ok", "svg": str(svg_out), "pdf": str(pdf_out), "png": str(png_out), "mapped_elements": len(svg_to_data), "skipped_rows": len(skipped_rows)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
