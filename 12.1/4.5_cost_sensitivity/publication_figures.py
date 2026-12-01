#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from pathlib import Path
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt


def apply_sci_style():
    mpl.rcParams.update({
        "font.family":"sans-serif","font.sans-serif":["DejaVu Sans","Arial","Helvetica"],
        "font.size":8.5,"axes.labelsize":8.5,"xtick.labelsize":7.5,
        "ytick.labelsize":7.5,"legend.fontsize":7.5,"axes.linewidth":0.8,
        "figure.facecolor":"white","axes.facecolor":"white","savefig.facecolor":"white",
        "pdf.fonttype":42,"ps.fonttype":42,"svg.fonttype":"none",
    })


def _save(fig,base):
    base=Path(base); base.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(base.with_suffix(".png"),dpi=600,bbox_inches="tight",pad_inches=.05)
    fig.savefig(base.with_suffix(".pdf"),bbox_inches="tight",pad_inches=.05)
    fig.savefig(base.with_suffix(".svg"),bbox_inches="tight",pad_inches=.05)
    plt.close(fig)


def figure_4_5_sensitivity(csv_path,outdir):
    df=pd.read_csv(csv_path)
    labels=["Medium\nbaseline","Low NRS","High NRS","Squared\ncosts","Square-root\ncosts"]
    x=range(len(df))
    fig,axes=plt.subplots(1,2,figsize=(8.0,3.35),gridspec_kw={"width_ratios":[1.2,1]})
    ax=axes[0]
    vals=df["jaccard_vs_medium_baseline"].astype(float).tolist()
    bars=ax.bar(list(x),vals,color=["#326A73","#A08AAE","#658C77","#B27F55","#C76E5C"],width=.66)
    ax.set_ylim(0,1.08); ax.set_ylabel("Jaccard overlap with medium-NRS set")
    ax.set_xticks(list(x),labels); ax.grid(axis="y",color="#E6E9EC",linewidth=.65); ax.set_axisbelow(True)
    for b,v in zip(bars,vals): ax.text(b.get_x()+b.get_width()/2,v+.025,f"{v:.3f}",ha="center",va="bottom",fontsize=7.2)
    ax=axes[1]
    added=df["added_paths_vs_baseline"].astype(int).to_numpy()
    removed=df["removed_paths_vs_baseline"].astype(int).to_numpy()
    ax.bar(list(x),added,label="Added",color="#658C77",width=.58)
    ax.bar(list(x),-removed,label="Removed",color="#C76E5C",width=.58)
    ax.axhline(0,color="#555555",linewidth=.65); ax.set_ylabel("Boundary-inclusive paths vs. baseline")
    ax.set_xticks(list(x),labels); ax.grid(axis="y",color="#E6E9EC",linewidth=.65); ax.set_axisbelow(True)
    ax.legend(loc="best",fontsize=7.2)
    for a in axes:
        for edge in ["top","right"]: a.spines[edge].set_visible(False)
        a.spines["left"].set_color("#929AA3"); a.spines["bottom"].set_color("#929AA3")
    fig.tight_layout(w_pad=1.2)
    _save(fig,Path(outdir)/"4_5_cost_sensitivity")
