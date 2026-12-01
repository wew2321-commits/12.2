
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path
from collections import defaultdict
import math
import textwrap
import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch

def apply_sci_style():
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
        "font.size": 8.5,
        "axes.labelsize": 8.5,
        "axes.titlesize": 9.5,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "legend.fontsize": 7.5,
        "axes.linewidth": 0.8,
        "lines.linewidth": 1.3,
        "lines.markersize": 5,
        "xtick.direction": "out",
        "ytick.direction": "out",
        "xtick.major.width": 0.7,
        "ytick.major.width": 0.7,
        "xtick.major.size": 3.0,
        "ytick.major.size": 3.0,
        "legend.frameon": False,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
    })

def _save(fig, base: Path):
    base.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(base.with_suffix(".png"), dpi=600, bbox_inches="tight", pad_inches=0.04)
    fig.savefig(base.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.04)
    fig.savefig(base.with_suffix(".svg"), bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)

# ---------- helpers for 4.2 ----------

def _parse_node(node: str):
    obj, rest = str(node).split("::", 1)
    body = rest.strip()[1:-1]
    states = [s for s in body.split("|") if s]
    return obj, states

def _short_state(s: str) -> str:
    mapping = {
        "LINK_INJECTABLE": "Link injectable",
        "LINK_JAMMABLE": "Link jammable",
        "LINK_LISTENABLE": "Link listenable",
        "CONTROL_COMMAND_INFO": "Control command info",
        "COMM_MESSAGE": "Comm. messages",
        "LINK_PARAM_INFO": "Link parameters",
        "PROTOCOL_INFO": "Protocol info",
        "CONTROL_CAPABILITY": "Control capability",
        "CONTROL_PROCESS_ABNORMAL": "Control process abnormal",
        "DATA_INTEGRITY_DAMAGED": "Data integrity damaged",
        "SPACECRAFT_FUNCTION_ABNORMAL": "Spacecraft function abnormal",
        "LINK_UNAVAILABLE": "Link unavailable",
        "SERVICE_UNAVAILABLE": "Service unavailable",
    }
    return mapping.get(s, s.replace("_", " ").title())

def _node_caption(node: str, previous: str | None = None):
    obj, states = _parse_node(node)
    if previous is None:
        return obj, "Initial link capabilities"
    pobj, pstates = _parse_node(previous)
    new = [s for s in states if s not in set(pstates)]
    if obj != pobj and not new:
        new = states
    text = ", ".join(_short_state(s) for s in new[-2:]) if new else ", ".join(_short_state(s) for s in states[-1:])
    return obj, text

# ---------- Section 4.2 ----------
def figure_4_2_kill_chain_lanes(topk_csv: Path, outdir: Path, max_chains: int = 10):
    """Draw readable ranked paths with compact state labels and a legend."""
    df = pd.read_csv(topk_csv).head(max_chains)
    # Target the manuscript text width so insertion at full width does not shrink labels.
    row_gap = 0.55
    height = max(8.05, 2.55 + row_gap * len(df))
    fig, ax = plt.subplots(figsize=(5.8, height))
    ax.set_axis_off()
    palette = ["#356A8A", "#4F8068", "#B9841D", "#B45454", "#738852"]
    state_codes = {
        "Link injectable": "LNK", "Link jammable": "LNK", "Link listenable": "LNK",
        "Control command info": "CMD", "Control capability": "CAP",
        "Control process abnormal": "CPA", "Data integrity damaged": "DID",
        "Spacecraft function abnormal": "SFA",
    }
    max_steps = int(df["steps"].max())
    x0, step_gap = 1.15, 1.12
    x_positions = [x0 + j * step_gap for j in range(max_steps + 1)]
    top_y = height - 1.36

    ax.text(0.08, height - 0.20, "Ranked Top-10 kill chains",
            ha="left", va="top", fontsize=11.8, fontweight="bold", color="#18344A")
    ax.text(0.08, height - 0.48,
            "Node labels show the entity and state change; arrow labels are SPARTA technique IDs.",
            ha="left", va="top", fontsize=8.0, color="#44515B")
    ax.text(0.24, height - 0.86, "Rank", ha="center", va="center",
            fontsize=8.0, fontweight="bold", color="#38434D")
    for stage, x in enumerate(x_positions):
        ax.text(x, height - 0.86, f"State {stage}", ha="center", va="center",
                fontsize=8.0, fontweight="bold", color="#38434D")
    ax.text(7.15, height - 0.86, "Cost / steps", ha="center", va="center",
            fontsize=8.0, fontweight="bold", color="#38434D")

    for row_idx, (_, row) in enumerate(df.iterrows()):
        y = top_y - row_idx * row_gap
        nodes = [part.strip() for part in str(row["state_node_sequence"]).split(" -> ")]
        techs = [part.strip() for part in str(row["technique_sequence"]).split(" -> ")]
        xs = x_positions[:len(nodes)]
        ax.text(0.06, y + 0.08, f"KC{int(row['rank']):02d}", ha="left", va="center",
                fontsize=8.2, fontweight="bold", color="#233B4D")
        ax.text(7.15, y + 0.08, f"{float(row['cost']):.3f}\n{int(row['steps'])} steps",
                ha="center", va="center", fontsize=7.8, color="#28343D",
                linespacing=1.15)

        for j, node in enumerate(nodes):
            color = palette[min(j, len(palette) - 1)]
            ax.scatter(xs[j], y + 0.08, s=42, color=color, edgecolor="white",
                       linewidth=0.8, zorder=4)
            obj, state_delta = _node_caption(node, nodes[j - 1] if j else None)
            if j == 0:
                codes = ["LNK"]
            else:
                values = [v.strip() for v in state_delta.split(",")]
                codes = list(dict.fromkeys(state_codes.get(v, v[:3].upper()) for v in values))
            state_label = "+".join(codes)
            ax.text(xs[j], y - 0.08, f"{obj}:{state_label}", ha="center", va="top",
                    fontsize=7.2, color="#26343D", fontweight="bold")

        for j, technique in enumerate(techs):
            x1, x2 = xs[j], xs[j + 1]
            ax.add_patch(FancyArrowPatch((x1 + 0.12, y + 0.08), (x2 - 0.12, y + 0.08),
                                        arrowstyle="-|>", mutation_scale=7.5,
                                        linewidth=0.8, color="#35424C", zorder=2))
            ax.text((x1 + x2) / 2, y + 0.13, technique, ha="center", va="bottom",
                    fontsize=7.4, color="#202B33",
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.35), zorder=3)

    # Abbreviations keep each path row legible at print size; S3 carries full sequences.
    legend = ("LNK = link states; CMD = command information; CAP = control capability; "
              "CPA = control-process abnormality; DID = data-integrity damage; "
              "SFA = spacecraft-function abnormality.")
    ax.text(0.08, 0.76, textwrap.fill(legend, width=103), ha="left", va="top",
            fontsize=7.0, linespacing=1.1, color="#394750")
    ax.text(0.08, 0.47,
            "Complete state-node sequences and full technique names: Supplementary Table S3.",
            ha="left", va="top", fontsize=7.0, color="#394750")
    ax.set_xlim(0, 7.8)
    ax.set_ylim(0.20, height)
    _save(fig, outdir / "4_2a_topk_kill_chain_lanes")

def figure_4_2_attack_subgraph(topk_csv: Path, outdir: Path):
    """Draw the Top-10 state-transition DAG with readable edge labels and key."""
    df = pd.read_csv(topk_csv)
    path_nodes = []
    first_step = {}
    edge_techs = defaultdict(set)
    for _, row in df.iterrows():
        nodes = [part.strip() for part in str(row["state_node_sequence"]).split(" -> ")]
        techniques = [part.strip() for part in str(row["technique_sequence"]).split(" -> ")]
        path_nodes.append(nodes)
        for i, node in enumerate(nodes):
            first_step[node] = min(first_step.get(node, i), i)
        for u, v, technique in zip(nodes[:-1], nodes[1:], techniques):
            edge_techs[(u, v)].add(technique)

    ordered = sorted(first_step, key=lambda node: (first_step[node], node))
    node_code = {node: f"v{i}" for i, node in enumerate(ordered)}
    positions = {}
    for node in ordered:
        obj, states = _parse_node(node)
        step = first_step[node]
        if step == 0:
            positions[node] = (0.58, 0.0)
        elif step == 1:
            positions[node] = (2.02, 0.0)
        elif step == 2:
            positions[node] = (3.48, 0.0)
        elif "CONTROL_PROCESS_ABNORMAL" in states and "DATA_INTEGRITY_DAMAGED" not in states and "SPACECRAFT_FUNCTION_ABNORMAL" not in states:
            positions[node] = (4.95, 0.98)
        elif "DATA_INTEGRITY_DAMAGED" in states and "CONTROL_PROCESS_ABNORMAL" not in states:
            positions[node] = (4.95, 0.0)
        elif "SPACECRAFT_FUNCTION_ABNORMAL" in states and "CONTROL_PROCESS_ABNORMAL" not in states:
            positions[node] = (4.95, -0.98)
        elif "DATA_INTEGRITY_DAMAGED" in states:
            positions[node] = (6.48, 0.52)
        else:
            positions[node] = (6.48, -0.98)
    # Raise the network into the upper half so the node key fits close beneath it.
    positions = {node: (x, y + 0.82) for node, (x, y) in positions.items()}

    # Match the manuscript text width so labels retain their point size in Word/PDF.
    fig, ax = plt.subplots(figsize=(5.8, 4.45))
    ax.set_axis_off()
    ax.text(0.08, 2.51, "Top-10 attack-state subgraph",
            ha="left", va="top", fontsize=11.2, fontweight="bold", color="#18344A")
    ax.text(0.08, 2.24,
            "Each labeled arrow is one SPARTA transition; parallel transitions are shown as separate arrows.",
            ha="left", va="top", fontsize=7.8, color="#44515B")

    colors = ["#356A8A", "#4F8068", "#B9841D", "#B45454", "#738852"]
    label_positions = {
        ("v0", "v1", "REC-0005.01"): (1.28, 1.08),
        ("v1", "v2", "EX-0001.01"): (2.75, 1.12),
        ("v1", "v2", "IA-0007.02"): (2.75, 0.52),
        ("v2", "v3", "EX-0012.10"): (3.65, 1.30),
        ("v2", "v3", "EX-0013.01"): (4.42, 1.60),
        ("v2", "v4", "EX-0012.11"): (4.22, 1.07),
        ("v2", "v4", "EX-0012.06"): (4.22, 0.50),
        ("v2", "v5", "DE-0001"): (4.05, 0.20),
    }
    for (u, v), techniques_set in sorted(edge_techs.items(), key=lambda item: (node_code[item[0][0]], node_code[item[0][1]])):
        x1, y1 = positions[u]
        x2, y2 = positions[v]
        techniques = sorted(techniques_set)
        count = len(techniques)
        radii = [0.0] if count == 1 else np.linspace(-0.22, 0.22, count)
        dx, dy = x2 - x1, y2 - y1
        length = max((dx * dx + dy * dy) ** 0.5, 1e-9)
        normal = (-dy / length, dx / length)
        for idx, (technique, rad) in enumerate(zip(techniques, radii)):
            ax.add_patch(FancyArrowPatch(
                (x1 + 0.17, y1), (x2 - 0.17, y2),
                arrowstyle="-|>", mutation_scale=9.2, linewidth=0.95,
                color="#39464F", connectionstyle=f"arc3,rad={rad}", zorder=1,
            ))
            offset = (idx - (count - 1) / 2) * 0.28 if count > 1 else 0.13
            key = (node_code[u], node_code[v], technique)
            if key in label_positions:
                lx, ly = label_positions[key]
            else:
                lx = x1 + 0.51 * dx + offset * normal[0]
                ly = y1 + 0.51 * dy + offset * normal[1]
            ax.text(lx, ly, technique, ha="center", va="center", fontsize=7.2,
                    color="#202B33",
                    bbox=dict(boxstyle="round,pad=0.12", facecolor="white",
                              edgecolor="#AAB4BB", linewidth=0.45, alpha=0.99), zorder=5)

    for node in ordered:
        x, y = positions[node]
        color = colors[min(first_step[node], len(colors) - 1)]
        ax.scatter(x, y, s=370, color=color, edgecolor="white", linewidth=1.2, zorder=3)
        ax.text(x, y, node_code[node], ha="center", va="center", fontsize=8.6,
                color="white", fontweight="bold", zorder=4)

    ax.text(0.08, -0.48, "State-node key (the plus sign denotes an added state)",
            ha="left", va="top", fontsize=8.0, fontweight="bold", color="#26343D")
    key_left = ["v0  TTC: LNK", "v1  TTC: +CMD", "v2  LEO-1: CMD+CAP", "v3  LEO-1: +CPA"]
    key_right = ["v4  LEO-1: +DID", "v5  LEO-1: +SFA", "v6  v4 + CPA", "v7  v5 + CPA"]
    for i, (left, right) in enumerate(zip(key_left, key_right)):
        yy = -0.70 - 0.16 * i
        ax.text(0.10, yy, left, ha="left", va="top", fontsize=7.2, color="#33414B")
        ax.text(3.95, yy, right, ha="left", va="top", fontsize=7.2, color="#33414B")
    ax.text(0.08, -1.32,
            "LNK = link states; CMD = command information; CAP = control capability; CPA = control-process abnormality;",
            ha="left", va="top", fontsize=6.4, color="#44515B")
    ax.text(0.08, -1.42,
            "DID = data-integrity damage; SFA = spacecraft-function abnormality.",
            ha="left", va="top", fontsize=6.4, color="#44515B")
    ax.text(0.08, -1.55,
            "Complete state-node sequences and full technique names: Supplementary Table S3.",
            ha="left", va="top", fontsize=6.4, color="#44515B")
    ax.set_xlim(0.02, 7.72)
    ax.set_ylim(-1.75, 2.70)
    _save(fig, outdir / "4_2b_topk_attack_state_subgraph")

# ---------- Section 4.3 ----------
def figure_4_3_semantic_lollipop(comparison_csv: Path, outdir: Path):
    df = pd.read_csv(comparison_csv)
    # enforce clear order
    order = ["Simple-graph Yen", "Edge-expanded Yen", "SSC-Yen"]
    df["method"] = pd.Categorical(df["method"], categories=order, ordered=True)
    df = df.sort_values("method")
    vals = 100 * df["semantic_retention_ratio"].to_numpy()
    labels = df["method"].tolist()

    fig, ax = plt.subplots(figsize=(5.8, 3.2))
    y = np.arange(len(labels))[::-1]
    for yi, v in zip(y, vals):
        ax.hlines(yi, 0, v, linewidth=2.0, color="#888888")
        ax.scatter(v, yi, s=90, zorder=3, edgecolor="black", linewidth=0.7)
        ax.text(v + 2.0, yi, f"{v:.1f}%", va="center", ha="left", fontsize=8.2)
    ax.set_yticks(y); ax.set_yticklabels(labels)
    ax.set_xlim(0, 110)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.set_xlabel("Semantic retention ratio (%)")
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.grid(axis="x", linestyle="--", linewidth=0.5, alpha=0.4)
    _save(fig, outdir/"4_3a_semantic_retention_lollipop")

def figure_4_3_graph_overhead_dumbbell(comparison_csv: Path, outdir: Path):
    df = pd.read_csv(comparison_csv)
    method_map = {r["method"]: r for _, r in df.iterrows()}
    # highlight only the meaningful comparison: Edge-expanded Yen vs SSC-Yen
    expanded = method_map["Edge-expanded Yen"]
    ssc = method_map["SSC-Yen"]
    metrics = [
        ("Graph nodes", float(ssc["graph_nodes"]), float(expanded["graph_nodes"])),
        ("Graph edges", float(ssc["graph_edges"]), float(expanded["graph_edges"])),
    ]

    fig, ax = plt.subplots(figsize=(5.9, 2.9))
    y = np.arange(len(metrics))[::-1]
    xmin = min(min(a,b) for _,a,b in metrics) * 0.9
    xmax = max(max(a,b) for _,a,b in metrics) * 1.08

    for yi, (label, v_ssc, v_exp) in zip(y, metrics):
        ax.hlines(yi, v_ssc, v_exp, linewidth=2.0, color="#999999")
        ax.scatter(v_ssc, yi, s=110, zorder=3, edgecolor="black", linewidth=0.7)
        ax.scatter(v_exp, yi, s=110, zorder=3, edgecolor="black", linewidth=0.7)
        ax.text(v_ssc, yi-0.17, f"SSC-Yen\n{int(v_ssc)}", ha="center", va="top", fontsize=7.6)
        ax.text(v_exp, yi-0.17, f"Edge-expanded\n{int(v_exp)}", ha="center", va="top", fontsize=7.6)

    ax.set_yticks(y); ax.set_yticklabels([m[0] for m in metrics])
    ax.set_xlabel("Graph size")
    ax.set_xlim(xmin, xmax)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.grid(axis="x", linestyle="--", linewidth=0.5, alpha=0.4)
    _save(fig, outdir/"4_3b_graph_overhead_dumbbell")

# ---------- Section 4.4 ----------
def figure_4_4_k_runtime_boxstrip(raw_csv: Path, outdir: Path):
    df = pd.read_csv(raw_csv)
    groups = sorted(df["requested_K"].unique())
    data = [df.loc[df["requested_K"] == k, "runtime_ms"].to_numpy() for k in groups]
    medians = [float(np.median(d)) for d in data]

    fig, ax = plt.subplots(figsize=(6.3, 3.6))
    positions = np.arange(len(groups))
    bp = ax.boxplot(
        data,
        positions=positions,
        widths=0.34,
        showfliers=False,
        patch_artist=True,
        medianprops=dict(color="black", linewidth=1.0),
        boxprops=dict(facecolor="#DDDDDD", edgecolor="black", linewidth=0.8),
        whiskerprops=dict(color="black", linewidth=0.8),
        capprops=dict(color="black", linewidth=0.8),
    )
    # jittered points
    for i, vals in enumerate(data):
        if len(vals):
            jitter = np.linspace(-0.12, 0.12, len(vals))
            ax.scatter(np.full(len(vals), i) + jitter, vals, s=18, alpha=0.65,
                       edgecolor="black", linewidth=0.3)
    # median trend
    ax.plot(positions, medians, marker="o", linewidth=1.2, color="black", label="Median")
    for x, m in zip(positions, medians):
        ax.text(x, m + 0.08, f"{m:.2f}", ha="center", va="bottom", fontsize=7.3)

    ax.set_xticks(positions)
    ax.set_xticklabels(groups)
    ax.set_xlabel("Requested K")
    ax.set_ylabel("Runtime (ms)")
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.grid(axis="y", linestyle="--", linewidth=0.5, alpha=0.4)
    _save(fig, outdir/"4_4a_runtime_by_K_boxstrip")

def figure_4_4_scaling_loglog(scale_csv: Path, outdir: Path):
    df = pd.read_csv(scale_csv).sort_values("V")
    x = df["V"].to_numpy(dtype=float)
    y = df["runtime_median_ms"].to_numpy(dtype=float)
    leo = df["N_LEO"].to_numpy(dtype=int)

    fig, ax = plt.subplots(figsize=(5.8, 3.6))
    ax.plot(x, y, marker="o", linewidth=1.4, color="black")
    for xi, yi, li in zip(x, y, leo):
        ax.text(xi, yi*1.06, f"{li}", ha="center", va="bottom", fontsize=7.2)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log", base=10)
    ax.set_xlabel("Attack-state graph size |V|")
    ax.set_ylabel("Median runtime (ms)")
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.grid(which="both", linestyle="--", linewidth=0.5, alpha=0.4)
    _save(fig, outdir/"4_4b_scaling_loglog")


# ====================== V4: simplified manuscript-facing figures ======================

def figure_4_3_efficiency_map(comparison_csv: Path, outdir: Path):
    df = pd.read_csv(comparison_csv)
    colors = {"Simple-graph Yen":"#4C78A8","Edge-expanded Yen":"#E15759","SSC-Yen":"#59A14F"}
    fig, ax = plt.subplots(figsize=(6.2,4.0))
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.grid(axis="both", color="#E6E6E6", linewidth=0.6, linestyle="--", alpha=0.8)

    for _,r in df.iterrows():
        method=r["method"]; x=float(r["graph_nodes"]); y=100.0*float(r["semantic_retention_ratio"])
        ax.scatter(x,y,s=150,color=colors.get(method,"#8F8F8F"),edgecolor="black",linewidth=0.8,zorder=3)
        if method=="Simple-graph Yen":
            off=(22,4); ha="left"
        elif method=="Edge-expanded Yen":
            off=(-24,-12); ha="right"
        else:
            off=(22,-12); ha="left"
        ax.annotate(f"{method}\n|V|={int(r['graph_nodes'])}, |E|={int(r['graph_edges'])}",
                    (x,y),xytext=off,textcoords="offset points",
                    ha=ha,va="center",fontsize=7.5)

    ax.annotate("Better",xy=(0.09,0.90),xytext=(0.23,0.78),
                xycoords="axes fraction",textcoords="axes fraction",
                arrowprops=dict(arrowstyle="->",linewidth=0.9,color="#222222"),
                fontsize=8.0,fontweight="bold")
    ax.set_xlabel("Graph nodes |V|  (smaller is better)")
    ax.set_ylabel("Semantic retention ratio (%)  (higher is better)")
    ax.set_ylim(20,106)
    ax.set_xlim(max(0,float(df["graph_nodes"].min())*0.78),float(df["graph_nodes"].max())*1.12)
    _save(fig,outdir/"4_3_method_efficiency_map")


def figure_4_4_k_trend(raw_csv: Path, outdir: Path):
    df=pd.read_csv(raw_csv)
    groups=sorted(df["requested_K"].unique())
    med=[]; q1=[]; q3=[]
    for k in groups:
        vals=df.loc[df["requested_K"]==k,"runtime_ms"].to_numpy(dtype=float)
        med.append(float(np.median(vals)))
        q1.append(float(np.quantile(vals,0.25)))
        q3.append(float(np.quantile(vals,0.75)))
    groups=np.array(groups,dtype=float); med=np.array(med); q1=np.array(q1); q3=np.array(q3)

    fig,ax=plt.subplots(figsize=(6.0,3.7))
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.grid(axis="y",color="#E6E6E6",linewidth=0.6,linestyle="--",alpha=0.8)
    ax.fill_between(groups,q1,q3,color="#4C78A8",alpha=0.15,linewidth=0)
    ax.plot(groups,med,marker="o",color="#4C78A8",linewidth=1.8)
    for x,y in zip(groups,med):
        ax.text(x,y+0.05*max(med),f"{y:.2f}",ha="center",va="bottom",fontsize=7.2)
    ax.set_xlabel("Requested K"); ax.set_ylabel("Runtime (ms)")
    ax.set_xticks(groups.astype(int))
    ax.text(0.02,0.95,"Shaded band: IQR",transform=ax.transAxes,
            ha="left",va="top",fontsize=7.2,color="#777777")
    _save(fig,outdir/"4_4a_runtime_vs_K")


def figure_4_4_scale_trend(scale_csv: Path, outdir: Path):
    df=pd.read_csv(scale_csv).sort_values("N_LEO")
    x=df["N_LEO"].to_numpy(dtype=float)
    y=df["runtime_median_ms"].to_numpy(dtype=float)
    v=df["V"].to_numpy(dtype=int)

    fig,ax=plt.subplots(figsize=(6.0,3.8))
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.grid(axis="y",color="#E6E6E6",linewidth=0.6,linestyle="--",alpha=0.8)
    ax.plot(x,y,marker="o",color="#59A14F",linewidth=1.8)
    ax.set_xscale("log",base=2); ax.set_yscale("log")
    ax.set_xlabel("LEO instances"); ax.set_ylabel("Median runtime (ms)")
    ax.set_xticks(x); ax.get_xaxis().set_major_formatter(mpl.ticker.ScalarFormatter())
    idxs=sorted(set([0,len(df)//2,len(df)-1]))
    for i in idxs:
        ax.annotate(f"|V|={v[i]:,}",(x[i],y[i]),xytext=(0,10),
                    textcoords="offset points",ha="center",fontsize=7.2)
    _save(fig,outdir/"4_4b_runtime_vs_LEO_scale")


# ====================== FINAL manuscript-facing figures ======================

def figure_4_3_semantic_retention_bar(comparison_csv: Path, outdir: Path):
    """Compact lollipop figure. Percentages come directly from the experiment CSV."""
    df = pd.read_csv(comparison_csv)
    methods = ["Simple-graph Yen", "Edge-expanded Yen", "SSC-Yen"]
    values = [
        100.0 * float(df.loc[df["method"] == name, "semantic_retention_ratio"].iloc[0])
        for name in methods
    ]
    fig, ax = plt.subplots(figsize=(6.0, 2.65))
    yvals = np.array([2, 1, 0])
    # Deliberately avoid wide solid bars: thin rules plus high-contrast endpoints.
    for y, value in zip(yvals, values):
        ax.plot([0, value], [y, y], linewidth=1.5, color="#B6BEC7", zorder=1)
        ax.scatter([value], [y], s=84, color="#326A73",
                   edgecolor="white", linewidth=1.0, zorder=3)
        ax.annotate(f"{value:.0f}%", (value, y),
                    xytext=(7, 0), textcoords="offset points",
                    ha="left", va="center", fontsize=9, fontweight="bold")
    ax.set_yticks(yvals, labels=methods)
    ax.set_xlim(-2, 116)
    ax.set_ylim(-0.55, 2.55)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.set_xlabel("Semantic retention ratio (%)")
    ax.grid(False)
    ax.tick_params(axis="y", length=0, pad=9)
    ax.tick_params(axis="x", length=3)
    for edge in ["top", "right", "left"]:
        ax.spines[edge].set_visible(False)
    ax.spines["bottom"].set_color("#BABFC5")
    fig.subplots_adjust(left=0.31, right=0.92, bottom=0.23, top=0.96)
    _save(fig, outdir/"4_3_semantic_retention")


def figure_4_4_runtime_vs_k(raw_csv: Path, outdir: Path):
    """Clean median-time line with markers; IQR remains available in CSV, not shaded."""
    df = pd.read_csv(raw_csv)
    ks = sorted(df["requested_K"].unique())
    median = np.array([
        float(np.median(df.loc[df["requested_K"] == k, "runtime_ms"]))
        for k in ks
    ])
    x = np.asarray(ks, dtype=float)
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.plot(x, median, marker="o", linewidth=1.55, markersize=5.3,
            color="#326A73", markerfacecolor="#326A73",
            markeredgecolor="white", markeredgewidth=0.7)
    ax.set_xlabel("Requested K")
    ax.set_ylabel("Median search runtime (ms)")
    ax.set_xticks(x.astype(int))
    ax.set_xlim(x.min()-0.6, x.max()+0.7)
    ax.set_ylim(bottom=0, top=float(max(median)*1.18))
    ax.grid(axis="y", color="#E6E9EC", linewidth=0.65)
    ax.set_axisbelow(True)
    for edge in ["top", "right"]:
        ax.spines[edge].set_visible(False)
    ax.spines["left"].set_color("#929AA3")
    ax.spines["bottom"].set_color("#929AA3")
    for i in [0, len(x)-1]:
        ax.annotate(f"{median[i]:.2f} ms", (x[i], median[i]),
                    xytext=(0, 9), textcoords="offset points",
                    fontsize=7.6, ha="center")
    _save(fig, outdir/"4_4a_runtime_vs_K")


def figure_4_4_runtime_vs_graph_size(scale_csv: Path, outdir: Path):
    """
    Section 4.4.2.
    Log-log scalability plot: attack-state graph size |V| versus median runtime.
    Point annotations show the corresponding number of LEO instances.
    """
    df = pd.read_csv(scale_csv).sort_values("V")
    x = df["V"].to_numpy(dtype=float)
    y = df["runtime_median_ms"].to_numpy(dtype=float)
    nleo = df["N_LEO"].to_numpy(dtype=int)

    fig, ax = plt.subplots(figsize=(6.0, 3.7))
    ax.plot(x, y, marker="o", linewidth=1.7)

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Attack-state graph nodes |V|")
    ax.set_ylabel("Median runtime (ms)")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(which="both", linestyle="--", linewidth=0.5, alpha=0.30)
    ax.set_axisbelow(True)

    # Annotate every point with N_LEO; short numeric labels are easy to scan.
    for xi, yi, n in zip(x, y, nleo):
        ax.annotate(str(n), (xi, yi), xytext=(0, 7),
                    textcoords="offset points", ha="center",
                    va="bottom", fontsize=7.2)

    ax.text(0.02, 0.96, "Labels: number of LEO instances",
            transform=ax.transAxes, ha="left", va="top", fontsize=7.2)

    _save(fig, outdir/"4_4b_runtime_vs_graph_size")


# ====================== ENHANCED manuscript-facing figures ======================

def figure_4_3_ablation_heatmap(ablation_csv: Path, outdir: Path):
    """
    Heatmap of Oracle Top-K recovery rate for SSC-Yen ablation variants.
    Rows: algorithm variants. Columns: requested K.
    """
    df=pd.read_csv(ablation_csv)
    variants=list(dict.fromkeys(df["variant"].tolist()))
    ks=sorted(df["requested_K"].unique())
    mat=np.zeros((len(variants),len(ks)),dtype=float)
    for i,v in enumerate(variants):
        for j,k in enumerate(ks):
            row=df[(df["variant"]==v)&(df["requested_K"]==k)].iloc[0]
            mat[i,j]=100.0*float(row["semantic_retention_ratio"])

    fig,ax=plt.subplots(figsize=(6.6,3.5))
    im=ax.imshow(mat,aspect="auto",vmin=0,vmax=100)
    ax.set_xticks(np.arange(len(ks)))
    ax.set_xticklabels([str(k) for k in ks])
    ax.set_yticks(np.arange(len(variants)))
    ax.set_yticklabels(variants)
    ax.set_xlabel("Requested K")
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            value=mat[i,j]
            ax.text(j,i,f"{value:.0f}%",ha="center",va="center",
                    fontsize=7.3)
    cbar=fig.colorbar(im,ax=ax,pad=0.02)
    cbar.set_label("Oracle Top-K recovery (%)")
    for sp in ax.spines.values():
        sp.set_visible(False)
    _save(fig,outdir/"4_3_ablation_heatmap")


def figure_4_4_method_scalability(
    scale_csv: Path, outdir: Path,
    runtime_col: str = "runtime_search_median_ms",
    suffix: str = "",
):
    """Three-method scalability across the full 2..512 LEO range.

    runtime_col selects either search-only time or method-preparation+search time.
    No shaded band is used so the style matches the K-runtime figure.
    """
    df = pd.read_csv(scale_csv)
    methods = ["Simple-graph Yen", "Edge-expanded Yen", "SSC-Yen"]
    style = {
        "Simple-graph Yen": ("#A08AAE", "o"),
        "Edge-expanded Yen": ("#B27F55", "s"),
        "SSC-Yen": ("#326A73", "D"),
    }
    legend = {
        "Simple-graph Yen": "Simple-graph Yen (semantic loss)",
        "Edge-expanded Yen": "Edge-expanded Yen",
        "SSC-Yen": "SSC-Yen",
    }
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for method in methods:
        part = df[df["method"] == method].sort_values("N_LEO")
        if part.empty: continue
        color, marker = style[method]
        ax.plot(part["N_LEO"], part[runtime_col],
                color=color, marker=marker, markersize=5.3,
                markeredgecolor="white", markeredgewidth=0.7,
                linewidth=1.55, label=legend[method])
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xlabel("LEO instances")
    ylabel = "Median search runtime (ms)" if "search" in runtime_col else "Median preparation + search runtime (ms)"
    ax.set_ylabel(ylabel)
    vals = sorted(df["N_LEO"].unique())
    ax.set_xticks(vals)
    ax.get_xaxis().set_major_formatter(mpl.ticker.ScalarFormatter())
    ax.grid(axis="y", color="#E6E9EC", linewidth=0.65)
    ax.set_axisbelow(True)
    for edge in ["top", "right"]:
        ax.spines[edge].set_visible(False)
    ax.spines["left"].set_color("#929AA3")
    ax.spines["bottom"].set_color("#929AA3")
    ax.legend(loc="upper left", fontsize=7.0)
    _save(fig, outdir/("4_4b_method_scalability" + suffix))


def figure_4_4_active_search_space(diagnostic_csv: Path, outdir: Path):
    """Diagnostic showing why the revised scale query is technically stronger."""
    df = pd.read_csv(diagnostic_csv).sort_values("N_LEO")
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    ax.plot(df["N_LEO"], df["legacy_fixed_target_active_nodes"],
            marker="o", linewidth=1.45, label="Legacy fixed LEO-1 target")
    ax.plot(df["N_LEO"], df["revised_any_LEO_target_active_nodes"],
            marker="D", linewidth=1.55, label="Revised any-LEO target")
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xlabel("LEO instances")
    ax.set_ylabel("Query-active state nodes")
    vals=sorted(df["N_LEO"].unique())
    ax.set_xticks(vals); ax.get_xaxis().set_major_formatter(mpl.ticker.ScalarFormatter())
    ax.grid(axis="y", color="#E6E9EC", linewidth=0.65)
    for edge in ["top","right"]: ax.spines[edge].set_visible(False)
    ax.legend(loc="upper left", fontsize=7.0)
    _save(fig,outdir/"4_4b_query_active_space_diagnostic")


def figure_4_3_prefix_toy_case(toy_csv: Path, outdir: Path):
    """Compact mechanism-isolation figure for technique-aware root-prefix matching."""
    df=pd.read_csv(toy_csv)
    full=int(df.loc[df["variant"].str.startswith("Full"),"distinct_semantic_chains"].iloc[0])
    ab=int(df.loc[df["variant"].str.startswith("Node-only"),"distinct_semantic_chains"].iloc[0])
    miss=int(df.loc[df["variant"].str.startswith("Node-only"),"missing_vs_full"].iloc[0])
    fig,ax=plt.subplots(figsize=(6.0,2.7))
    ax.axis("off")
    xs={"s":0.6,"a":2.0,"b":3.4,"c":4.8,"t":6.2}
    ys={"s":0.9,"a":1.35,"b":0.55,"c":1.35,"t":0.9}
    # Only a representative subset of edges is drawn; parallel edges are marked x2.
    for u,v,label in [("s","a","×2"),("s","b",""),("a","b","×2"),
                      ("a","c",""),("a","t",""),("b","c",""),
                      ("b","t","×2"),("c","t","×2")]:
        x1,y1=xs[u],ys[u]; x2,y2=xs[v],ys[v]
        ax.annotate("",xy=(x2-0.12,y2),xytext=(x1+0.12,y1),
                    arrowprops=dict(arrowstyle="->",lw=1.0,color="#70777F"))
        if label:
            ax.text((x1+x2)/2,(y1+y2)/2+0.12,label,ha="center",fontsize=7.2)
    for n in ["s","a","b","c","t"]:
        ax.scatter(xs[n],ys[n],s=145,edgecolor="white",linewidth=0.9,zorder=3)
        ax.text(xs[n],ys[n],n,ha="center",va="center",fontsize=7.2,fontweight="bold",color="white")
    ax.text(0.4,0.08,
            f"Semantic-prefix SSC-Yen: {full} paths   |   Node-only prefix: {ab} paths   |   Missing: {miss}",
            fontsize=8.0,ha="left",va="bottom")
    ax.set_xlim(0,6.8); ax.set_ylim(0,1.85)
    _save(fig,outdir/"4_3_prefix_toy_case")


def figure_4_4_nrs_heatmap(overlap_csv: Path, outdir: Path):
    """
    Pairwise Top-10 semantic-set overlap under Low/Medium/High SPARTA NRS criticality.
    """
    df=pd.read_csv(overlap_csv)
    order=["low","medium","high"]
    mat=np.zeros((3,3),dtype=float)
    for i,a in enumerate(order):
        for j,b in enumerate(order):
            row=df[(df["criticality_a"]==a)&(df["criticality_b"]==b)].iloc[0]
            mat[i,j]=100.0*float(row["top10_overlap_ratio"])

    fig,ax=plt.subplots(figsize=(4.5,3.8))
    im=ax.imshow(mat,aspect="equal",vmin=0,vmax=100)
    labels=[x.capitalize() for x in order]
    ax.set_xticks(np.arange(3)); ax.set_xticklabels(labels)
    ax.set_yticks(np.arange(3)); ax.set_yticklabels(labels)
    ax.set_xlabel("Criticality setting")
    ax.set_ylabel("Criticality setting")
    for i in range(3):
        for j in range(3):
            value=mat[i,j]
            ax.text(j,i,f"{value:.0f}%",ha="center",va="center",
                    fontsize=8)
    cbar=fig.colorbar(im,ax=ax,pad=0.03)
    cbar.set_label("Top-10 overlap (%)")
    for sp in ax.spines.values():
        sp.set_visible(False)
    _save(fig,outdir/"4_4c_nrs_sensitivity_heatmap")
