#!/usr/bin/env python3
"""Rebuild full-pipeline summary tables and figures from the raw repeated runs."""
import argparse, csv, statistics
from pathlib import Path
import pandas as pd
import publication_figures as pf

METRICS = [
    "sparta_data_loading_ms", "tle_data_loading_ms", "scenario_instantiation_ms",
    "transition_rule_instantiation_ms", "attack_state_graph_construction_ms",
    "query_preprocessing_ms", "path_search_ms", "end_to_end_wall_ms",
    "peak_rss_mb", "peak_rss_delta_mb",
]

def pct(values, p):
    vals=sorted(float(x) for x in values)
    if len(vals)==1: return vals[0]
    pos=(len(vals)-1)*p; lo=int(pos); hi=min(lo+1,len(vals)-1); frac=pos-lo
    return vals[lo]*(1-frac)+vals[hi]*frac

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--indir",default="outputs/full_pipeline")
    args=ap.parse_args()
    root=Path(__file__).resolve().parent / args.indir
    raw=pd.read_csv(root/"4_4_full_pipeline_raw.csv")
    keys=["N_LEO","target_case","target_state","method"]
    rows=[]
    for grouping,frame in raw.groupby(keys,sort=True):
        n_leo,target_case,target_state,method=grouping
        item={"N_LEO":int(n_leo),"target_case":target_case,"target_state":target_state,
              "method":method,"repeats":int(len(frame))}
        for metric in METRICS:
            values=frame[metric].astype(float).tolist()
            item[metric+"_median"]=round(statistics.median(values),4)
            item[metric+"_IQR"]=round(pct(values,.75)-pct(values,.25),4)
            item[metric+"_q25"]=round(pct(values,.25),4)
            item[metric+"_q75"]=round(pct(values,.75),4)
        for field in ["base_graph_nodes","base_graph_edges","query_graph_nodes","query_graph_edges","returned_paths"]:
            item[field]=int(frame[field].iloc[0])
        rows.append(item)
    summary=pd.DataFrame(rows)
    summary.to_csv(root/"4_4_full_pipeline_summary.csv",index=False,encoding="utf-8-sig")
    compact=summary[["N_LEO","target_case","target_state","method","repeats",
        "base_graph_nodes","base_graph_edges","query_graph_nodes","query_graph_edges","returned_paths",
        "end_to_end_wall_ms_median","end_to_end_wall_ms_IQR","peak_rss_mb_median","peak_rss_mb_IQR",
        "peak_rss_delta_mb_median","peak_rss_delta_mb_IQR"]]
    compact.to_csv(root/"4_4_full_pipeline_compact.csv",index=False,encoding="utf-8-sig")
    pf.apply_sci_style()
    pf.figure_4_4_full_pipeline(root/"4_4_full_pipeline_summary.csv",root)
    print(f"Rebuilt {len(summary)} configuration summaries from {len(raw)} raw runs.")

if __name__=="__main__": main()
