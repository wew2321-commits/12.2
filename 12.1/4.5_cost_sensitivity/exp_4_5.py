#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Experiment 4.5: NRS criticality and edge-cost transformation sensitivity."""
from __future__ import annotations
import argparse, math
from pathlib import Path
import chapter4_common as c
import publication_figures as pf

HERE=Path(__file__).resolve().parent
DATA=HERE/"data"
CONFIGS=[
    ("Medium NRS (baseline)","medium","identity"),
    ("Low NRS","low","identity"),
    ("High NRS","high","identity"),
    ("Squared medium costs","medium","square"),
    ("Square-root medium costs","medium","sqrt"),
]
TARGET_OBJECT="LEO-1"
TARGET_STATE="CONTROL_PROCESS_ABNORMAL"


def transform_edge_costs(G, transformation):
    if transformation=="identity":
        return G
    for _,_,_,data in G.edges(keys=True,data=True):
        base=float(data["risk_cost"])
        data["risk_cost"]=base*base if transformation=="square" else math.sqrt(base)
    return G


def boundary_inclusive(paths,K):
    if not paths or K<=0:
        return []
    cutoff=c.path_priority_class(paths[min(K,len(paths))-1])
    selected=[p for p in paths if c.path_priority_class(p)<=cutoff]
    return sorted(selected,key=c.path_priority_key)


def midrank_map(paths):
    ordered=sorted(paths,key=c.path_priority_key)
    groups={}
    for rank,p in enumerate(ordered,1):
        groups.setdefault(c.path_priority_class(p),[]).append(rank)
    class_midrank={key:sum(ranks)/len(ranks) for key,ranks in groups.items()}
    return {p.signature():class_midrank[c.path_priority_class(p)] for p in ordered}


def main():
    ap=argparse.ArgumentParser(description="Re-rank the same feasible TT&C semantic paths under five cost configurations.")
    ap.add_argument("--top-k",type=int,default=15)
    ap.add_argument("--n-leo",type=int,default=2)
    ap.add_argument("--smax",type=int,default=12)
    ap.add_argument("--outdir",default="outputs")
    args=ap.parse_args()
    out=HERE/args.outdir; out.mkdir(parents=True,exist_ok=True)
    source=c.node_id("TTC",c.DEFAULT_INITIAL_STATES)

    records=[]
    base_path_set=None
    base_inclusive=None
    base_midrank=None
    base_graph_stats=None
    all_inclusive={}
    all_exact={}
    topology_reference=None
    feasible_reference=None

    for label,criticality,transformation in CONFIGS:
        pack=c.build_attack_state_graph(DATA/"SPARTA_DATA.txt",DATA/"starlink_leo_case.txt",
                                        args.n_leo,criticality,args.smax)
        G=transform_edge_costs(pack["graph"],transformation)
        topology={(u,v,str(k)) for u,v,k in G.edges(keys=True)}
        if topology_reference is None:
            topology_reference=topology
        topology_same=(topology==topology_reference)
        oracle=c.exhaustive_semantic_paths(G,source,TARGET_OBJECT,TARGET_STATE)
        path_set={p.signature() for p in oracle}
        if feasible_reference is None:
            feasible_reference=path_set
        feasible_same=(path_set==feasible_reference)
        K=min(args.top_k,len(oracle))
        exact=oracle[:K]
        inclusive=boundary_inclusive(oracle,K)
        ssc,stats=c.ssc_yen(G,source,TARGET_OBJECT,TARGET_STATE,K)
        tie_audit=c.audit_topk_with_ties(ssc,oracle,K)
        if label=="Medium NRS (baseline)":
            base_path_set=path_set
            base_inclusive=inclusive
            base_midrank=midrank_map(inclusive)
            base_graph_stats={"nodes":G.number_of_nodes(),"edges":G.number_of_edges(),"valid_paths":len(oracle)}
        current_sigs={p.signature() for p in inclusive}
        base_sigs={p.signature() for p in (base_inclusive or [])}
        intersection=current_sigs&base_sigs
        union=current_sigs|base_sigs
        current_midrank=midrank_map(inclusive)
        mean_shift=(sum(abs(current_midrank[s]-base_midrank[s]) for s in intersection)/len(intersection)) if intersection else 0.0
        added=current_sigs-base_sigs
        removed=base_sigs-current_sigs
        jaccard=len(intersection)/len(union) if union else 1.0
        records.append({
            "cost_configuration":label,
            "criticality":criticality,
            "edge_transform":transformation,
            "graph_nodes":G.number_of_nodes(),
            "graph_edges":G.number_of_edges(),
            "feasible_semantic_chains":len(oracle),
            "same_query_graph_edge_set_as_baseline":topology_same,
            "same_feasible_semantic_set_as_baseline":feasible_same,
            "exact_topK_size":len(exact),
            "boundary_inclusive_topK_size":len(inclusive),
            "jaccard_vs_medium_baseline":round(jaccard,6),
            "added_paths_vs_baseline":len(added),
            "removed_paths_vs_baseline":len(removed),
            "mean_absolute_midrank_shift_shared_paths":round(mean_shift,6),
            "SSC_Yen_exact_Oracle_TopK_recovered":f"{len({p.signature() for p in ssc}&{p.signature() for p in exact})}/{K}",
            "SSC_Yen_strictly_better_paths_recovered":f"{tie_audit['strict_better_recovered']}/{tie_audit['strict_better_required']}",
            "SSC_Yen_tie_aware_priority_valid":tie_audit["priority_valid_topK"],
            "SSC_Yen_returned_paths":len(ssc),
            "shortest_path_calls":stats["shortest_path_calls"],
        })
        all_inclusive[label]=inclusive
        all_exact[label]=exact

    # Explicitly check the invariant requested in the review before publishing outputs.
    if not all(r["same_query_graph_edge_set_as_baseline"] and r["same_feasible_semantic_set_as_baseline"] for r in records):
        raise RuntimeError("A cost-only sensitivity configuration changed graph topology or feasible semantic paths.")

    c.write_csv(out/"4_5_cost_sensitivity.csv",records,list(records[0].keys()))
    path_rows=[]
    for label,paths in all_exact.items():
        for rank,p in enumerate(paths,1):
            row={"cost_configuration":label,**c.path_row(rank,p)}
            path_rows.append(row)
    c.write_csv(out/"4_5_exact_top15_paths.csv",path_rows,
                ["cost_configuration","rank","cost","steps","state_node_sequence","technique_sequence","technique_name_sequence","semantic_signature"])
    boundary_rows=[]
    for label,paths in all_inclusive.items():
        for rank,p in enumerate(paths,1):
            row={"cost_configuration":label,**c.path_row(rank,p)}
            boundary_rows.append(row)
    c.write_csv(out/"4_5_boundary_inclusive_paths.csv",boundary_rows,
                ["cost_configuration","rank","cost","steps","state_node_sequence","technique_sequence","technique_name_sequence","semantic_signature"])

    pf.apply_sci_style()
    pf.figure_4_5_sensitivity(out/"4_5_cost_sensitivity.csv",out)
    table_lines=[
        "# Section 4.5 sensitivity outputs",
        "",
        f"The evaluated graph contains {base_graph_stats['nodes']} state nodes and {base_graph_stats['edges']} transition edges; exhaustive enumeration found {base_graph_stats['valid_paths']} semantic paths.",
        "All five configurations retained the same query-graph edge set and feasible semantic-path set. Only edge costs and the resulting ranking changed.",
        "",
        "| Cost configuration | Boundary-inclusive Top-K size | Jaccard vs. medium | Added/removed | Mean absolute midrank shift | SSC-Yen tie-aware valid |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for r in records:
        table_lines.append(
            f"| {r['cost_configuration']} | {r['boundary_inclusive_topK_size']} | "
            f"{r['jaccard_vs_medium_baseline']:.3f} | {r['added_paths_vs_baseline']}/{r['removed_paths_vs_baseline']} | "
            f"{r['mean_absolute_midrank_shift_shared_paths']:.3f} | {r['SSC_Yen_tie_aware_priority_valid']} |"
        )
    table_lines += [
        "",
        "The boundary-inclusive set includes every path tied with the K-th chain on total transformed cost and attack-step count. Midrank is the average rank within each equal-cost/equal-step group; rank shift is averaged over paths shared with the medium-NRS baseline.",
        "",
        "This is a cost-ranking sensitivity experiment on the representative TT&C scenario. It does not validate CVSS/exploit mappings and does not provide experimental validation for non-TT&C attack objectives.",
    ]
    (out/"MANUSCRIPT_4_5_TABLE.md").write_text("\n".join(table_lines)+"\n",encoding="utf-8")
    (out/"4_5_validation_report.txt").write_text(
        f"Configs={len(records)}; graph={base_graph_stats['nodes']} nodes/{base_graph_stats['edges']} edges; "
        f"feasible semantic paths={base_graph_stats['valid_paths']}; "
        f"all topology and feasible-path invariants held={all(r['same_query_graph_edge_set_as_baseline'] and r['same_feasible_semantic_set_as_baseline'] for r in records)}.\n",
        encoding="utf-8"
    )
    print((out/"4_5_validation_report.txt").read_text(encoding="utf-8"),end="")


if __name__=="__main__":
    main()
