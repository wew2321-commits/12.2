#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Experiment 4.2: state-set attack-state graph and Top-K kill-chain validation."""
from pathlib import Path
from collections import Counter, defaultdict
import argparse, csv
import networkx as nx
import chapter4_common as c
import publication_figures as pf

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--top-k",type=int,default=10)
    ap.add_argument("--criticality",choices=["high","medium","low"],default="medium")
    ap.add_argument("--n-leo",type=int,default=2)
    ap.add_argument("--smax",type=int,default=12,
                    help="Maximum state-set cardinality per node used for the main run.")
    ap.add_argument("--outdir",default="outputs/4_2")
    args=ap.parse_args()
    here=Path(__file__).resolve().parent
    data=here/"data"; out=here/args.outdir; out.mkdir(parents=True,exist_ok=True)

    pack=c.build_attack_state_graph(data/"SPARTA_DATA.txt",data/"starlink_leo_case.txt",
                                    args.n_leo,args.criticality,args.smax)
    G=pack["graph"]
    source=c.node_id("TTC",c.DEFAULT_INITIAL_STATES)
    target_object="LEO-1"; target_state="CONTROL_PROCESS_ABNORMAL"
    paths,stats=c.ssc_yen(G,source,target_object,target_state,args.top_k)

    # Graph statistics
    pair_counts=Counter((u,v) for u,v in G.edges())
    parallel_pairs=sum(1 for x in pair_counts.values() if x>1)
    graph_rows=[{
        "SPARTA_version":pack["sparta_version"],"criticality":args.criticality,
        "N_LEO":args.n_leo,"TLE_satellites":"|".join(pack["tle_names"]),
        "rules_defined":len(c.RULES),"rules_skipped":len(pack["skipped_rules"]),
        "Smax":args.smax,
        "Smax_pruned_state_candidates":pack["smax_pruned_candidates"],
        "transition_instances":len(pack["instances"]),
        "V":G.number_of_nodes(),"E":G.number_of_edges(),
        "parallel_node_pairs":parallel_pairs,"requested_K":args.top_k,
        "returned_K":len(paths),
    }]
    c.write_csv(out/"4_2_graph_statistics.csv",graph_rows,graph_rows[0].keys())

    # Transition instances
    rows=[]
    for u,v,k,d in G.edges(keys=True,data=True):
        rows.append({
            "source_node":u,"target_node":v,"edge_key":k,
            "rule_id":d["rule_id"],"technique_id":d["technique_id"],
            "technique_name":d["technique_name"],"NRS":d["nrs"],
            "risk_cost":round(float(d["risk_cost"]),6),
            "transition_type":d["transition_type"],
            "relation_type":d["relation_type"],"protocol":d["protocol"],
        })
    c.write_csv(out/"4_2_transition_instances.csv",rows,rows[0].keys() if rows else [])

    # Parallel transitions
    pr=[]
    for (u,v),cnt in sorted(pair_counts.items()):
        if cnt>1:
            tids=[str(d["technique_id"]) for _,_,_,d in G.edges(u,keys=True,data=True) if _ == u]
            vals=[]
            for k,d in G[u][v].items(): vals.append(str(d["technique_id"]))
            pr.append({"source_node":u,"target_node":v,"parallel_edges":cnt,
                       "techniques":"|".join(sorted(vals))})
    c.write_csv(out/"4_2_parallel_transitions.csv",pr,
                ["source_node","target_node","parallel_edges","techniques"])

    # Top-K results and validation
    top_rows=[c.path_row(i,p) for i,p in enumerate(paths,1)]
    c.write_csv(out/"4_2_topk_kill_chains.csv",top_rows,top_rows[0].keys() if top_rows else
                ["rank","cost","steps","state_node_sequence","technique_sequence","technique_name_sequence","semantic_signature"])
    c.write_csv(
        out/"Supplementary_Table_S3_Top10_complete_paths.csv",
        [{k:row[k] for k in ("rank","cost","steps","state_node_sequence","technique_sequence","technique_name_sequence")} for row in top_rows],
        ["rank","cost","steps","state_node_sequence","technique_sequence","technique_name_sequence"],
    )
    sigs=[p.signature() for p in paths]
    val_rows=[]
    for i,p in enumerate(paths,1):
        vr=c.validate_path(G,p,source,target_object,target_state)
        vr.update({"rank":i,"semantic_unique":sigs.count(p.signature())==1})
        val_rows.append(vr)
    fields=["rank","scene_edges_valid","acyclic","source_valid","target_terminated","no_post_target_extension","cost_consistent","semantic_unique"]
    c.write_csv(out/"4_2_path_validation.csv",val_rows,fields)

    # Same-node-sequence / different-technique-sequence groups
    groups=defaultdict(list)
    for i,p in enumerate(paths,1): groups[tuple(p.nodes)].append((i,p))
    sem=[]
    gid=0
    for nodes,items in groups.items():
        tech_variants={tuple(p.techniques) for _,p in items}
        if len(tech_variants)>1:
            gid+=1
            for rank,p in items:
                sem.append({"group":gid,"rank":rank,"same_state_node_sequence":" -> ".join(nodes),
                            "technique_sequence":" -> ".join(p.techniques),
                            "is_exact_duplicate":False})
    c.write_csv(out/"4_2_semantic_variants.csv",sem,
                ["group","rank","same_state_node_sequence","technique_sequence","is_exact_duplicate"])

    # Validation summary
    summary=[]
    for key in ["scene_edges_valid","acyclic","target_terminated","no_post_target_extension","semantic_unique","cost_consistent"]:
        passed=sum(bool(r[key]) for r in val_rows)
        summary.append({"check":key,"passed":passed,"total":len(val_rows)})
    c.write_csv(out/"4_2_validation_summary.csv",summary,["check","passed","total"])

    # Publication-oriented figures: keep only the two manuscript-facing 4.2 figures.
    pf.apply_sci_style()
    pf.figure_4_2_kill_chain_lanes(out/"4_2_topk_kill_chains.csv", out, max_chains=args.top_k)
    pf.figure_4_2_attack_subgraph(out/"4_2_topk_kill_chains.csv", out)

    # Reviewer-requested Smax check. The reported configuration uses Smax=12;
    # 8 and 16 are compared against the same reference Oracle Top-K.
    smax_rows=[]
    ref_pack=c.build_attack_state_graph(data/"SPARTA_DATA.txt",data/"starlink_leo_case.txt",
                                        args.n_leo,args.criticality,12)
    ref_G=ref_pack["graph"]
    ref_oracle=c.exhaustive_semantic_paths(ref_G,source,target_object,target_state)
    ref_top=ref_oracle[:min(args.top_k,len(ref_oracle))]
    ref_sigs={p.signature() for p in ref_top}
    for smax in (8,12,16):
        spack=c.build_attack_state_graph(data/"SPARTA_DATA.txt",data/"starlink_leo_case.txt",
                                         args.n_leo,args.criticality,smax)
        sG=spack["graph"]
        oracle_s=c.exhaustive_semantic_paths(sG,source,target_object,target_state)
        K_s=min(args.top_k,len(oracle_s))
        ssc_s,_=c.ssc_yen(sG,source,target_object,target_state,K_s)
        oracle_sigs={p.signature() for p in oracle_s[:K_s]}
        local_recovered=len({p.signature() for p in ssc_s}&oracle_sigs)
        reference_recovered=len({p.signature() for p in oracle_s[:K_s]}&ref_sigs)
        smax_rows.append({
            "Smax":smax,
            "graph_nodes":sG.number_of_nodes(),
            "graph_edges":sG.number_of_edges(),
            "feasible_semantic_chains":len(oracle_s),
            "SSC_Yen_recovered_own_Oracle_TopK":f"{local_recovered}/{K_s}",
            "Oracle_TopK_recovered_vs_Smax12":f"{reference_recovered}/{len(ref_top)}",
            "pruned_state_candidates":spack["smax_pruned_candidates"],
            "max_candidate_state_cardinality":spack["max_candidate_state_cardinality"],
        })
    c.write_csv(out/"4_2_smax_sensitivity.csv",smax_rows,list(smax_rows[0].keys()))

    # Representative semantic variants: write simple text report, avoiding ambiguous "duplicate" language.
    report=[
        "Experiment 4.2 revised validation",
        f"V={G.number_of_nodes()}, E={G.number_of_edges()}, transitions={len(pack['instances'])}",
        f"Requested K={args.top_k}, returned K={len(paths)}",
        f"Exact duplicate semantic signatures={len(paths)-len(set(sigs))}",
        f"Same-node/different-technique variant rows={len(sem)}",
        f"Search stats={stats}",
        f"Smax sensitivity rows={smax_rows}",
        "R08-R11 acceptance conditions are conditional modeling qualifications in Supplementary Table S1; operational command acceptance is not measured or enforced as a separate state by this experiment.",
        "Interpretation: same state-node sequence with a different SPARTA technique sequence is retained as a distinct semantic kill chain.",
    ]
    (out/"4_2_validation_report.txt").write_text("\n".join(report),encoding="utf-8")
    print("\n".join(report))

if __name__=="__main__":
    main()
