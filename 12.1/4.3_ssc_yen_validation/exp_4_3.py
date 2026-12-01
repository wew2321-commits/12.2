#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Experiment 4.3: semantic correctness, baseline comparison, and SSC-Yen ablation."""
from pathlib import Path
import argparse, statistics, time, platform
import chapter4_common as c
import publication_figures as pf

def percentile(values,p):
    values=sorted(values)
    if len(values)==1: return values[0]
    pos=(len(values)-1)*p
    lo=int(pos); hi=min(lo+1,len(values)-1); f=pos-lo
    return values[lo]*(1-f)+values[hi]*f

def eval_against_oracle(paths, oracle, K):
    sigs=[p.signature() for p in paths]
    oracle_top=oracle[:min(K,len(oracle))]
    oracle_sigs=[p.signature() for p in oracle_top]
    inter=len(set(sigs)&set(oracle_sigs))
    out={
        "returned_semantic_chains":len(sigs),
        "distinct_semantic_chains":len(set(sigs)),
        "exact_duplicates":len(sigs)-len(set(sigs)),
        "oracle_topK_recovered":inter,
        "semantic_retention_ratio":inter/max(1,len(oracle_sigs)),
        "missing_from_oracle_topK":len(set(oracle_sigs)-set(sigs)),
        "extra_vs_oracle_topK":len(set(sigs)-set(oracle_sigs)),
    }
    out.update(c.audit_topk_with_ties(paths,oracle,K))
    return out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--criticality",choices=["high","medium","low"],default="medium")
    ap.add_argument("--max-k",type=int,default=15)
    ap.add_argument("--outdir",default="outputs/4_3")
    args=ap.parse_args()

    here=Path(__file__).resolve().parent
    data=here/"data"
    out=here/args.outdir
    out.mkdir(parents=True,exist_ok=True)

    pack=c.build_attack_state_graph(data/"SPARTA_DATA.txt",data/"starlink_leo_case.txt",2,args.criticality)
    G=pack["graph"]
    source=c.node_id("TTC",c.DEFAULT_INITIAL_STATES)
    target_object="LEO-1"
    target_state="CONTROL_PROCESS_ABNORMAL"

    # Independent exhaustive oracle on the representative graph.
    oracle=c.exhaustive_semantic_paths(G,source,target_object,target_state)
    K=min(args.max_k,len(oracle))
    oracle_top=oracle[:K]

    # Four-method comparison. Graph sizes are counted after query preparation,
    # at the actual search input supplied to each method.
    ssc,stats=c.ssc_yen(G,source,target_object,target_state,K)
    Q_ssc=c.prepare_query_graph(G,target_object,target_state)
    collapsed=c.collapse_parallel_graph(G)
    simple,_=c.ssc_yen(collapsed,source,target_object,target_state,K)
    Q_simple=c.prepare_query_graph(collapsed,target_object,target_state)
    direct,direct_stats=c.direct_multigraph_yen(
        G,source,target_object,target_state,K
    )
    expanded,exV,exE=c.edge_expanded_topk(G,source,target_object,target_state,K)
    Q_edge=c.prepare_query_graph(G,target_object,target_state)
    expanded_graph,edge_mapping=c.edge_expanded_graph(Q_edge)

    rows=[]
    for name,paths,V,E,expanded_flag in [
        ("Simple-graph Yen",simple,Q_simple.number_of_nodes(),Q_simple.number_of_edges(),"No"),
        ("Edge-expanded Yen",expanded,exV,exE,"Yes"),
        ("Direct multigraph-aware Yen",direct,Q_ssc.number_of_nodes(),Q_ssc.number_of_edges(),"No"),
        ("SSC-Yen",ssc,Q_ssc.number_of_nodes(),Q_ssc.number_of_edges(),"No"),
    ]:
        r=eval_against_oracle(paths,oracle,K)
        r.update({
            "method":name,
            "graph_nodes":V,
            "graph_edges":E,
            "graph_expansion":expanded_flag,
        })
        rows.append(r)

    # Reviewer-requested direct-baseline runtime; report preparation + search
    # because each method has a different query-graph transformation.
    runtime_functions={
        "Simple-graph Yen":lambda:c.ssc_yen(collapsed,source,target_object,target_state,K),
        "Edge-expanded Yen":lambda:c.edge_expanded_topk(G,source,target_object,target_state,K),
        "Direct multigraph-aware Yen":lambda:c.direct_multigraph_yen(
            G,source,target_object,target_state,K),
        "SSC-Yen":lambda:c.ssc_yen(G,source,target_object,target_state,K),
    }
    runtime_raw=[]
    for name,run_method in runtime_functions.items():
        run_method()  # one untimed warm-up
        durations=[]
        for rep in range(1,6):
            t0=time.perf_counter_ns(); run_method(); durations.append((time.perf_counter_ns()-t0)/1e6)
            runtime_raw.append({"method":name,"repeat":rep,"prep_search_runtime_ms":durations[-1]})
        matching=next(r for r in rows if r["method"]==name)
        matching["prep_search_runtime_median_ms"]=statistics.median(durations)
        matching["prep_search_runtime_IQR_ms"]=percentile(durations,.75)-percentile(durations,.25)
    c.write_csv(out/"4_3_runtime_raw.csv",runtime_raw,
                ["method","repeat","prep_search_runtime_ms"])
    (out/"4_3_runtime_environment_note.txt").write_text(
        f"Runtime columns include query preparation and Top-K search; values were recorded on {platform.platform()} with Python {platform.python_version()} and NetworkX {__import__('networkx').__version__}. Rerun on the manuscript-reported Windows system before using absolute times in the paper.\n",
        encoding="utf-8",
    )
    fields=[
        "method","graph_nodes","graph_edges","graph_expansion",
        "returned_semantic_chains","distinct_semantic_chains","exact_duplicates",
        "oracle_topK_recovered","semantic_retention_ratio",
        "missing_from_oracle_topK","extra_vs_oracle_topK",
        "priority_valid_topK","strict_better_required","strict_better_recovered",
        "cutoff_tie_group_size","cutoff_cost","cutoff_steps",
        "prep_search_runtime_median_ms","prep_search_runtime_IQR_ms"
    ]
    c.write_csv(out/"4_3_method_comparison.csv",rows,fields)

    # Manuscript-facing compact comparison table.
    table_rows=[]
    for r in rows:
        table_rows.append({
            "Method":r["method"],
            "Semantic retention (%)":round(100*r["semantic_retention_ratio"],1),
            f"Recovered Oracle Top-{K}":f'{r["oracle_topK_recovered"]}/{K}',
            "Tie-aware priority valid":r["priority_valid_topK"],
            "Search graph nodes |V|":r["graph_nodes"],
            "Search graph edges |E|":r["graph_edges"],
            "Prep+search median (ms)":round(r["prep_search_runtime_median_ms"],4),
            "Prep+search IQR (ms)":round(r["prep_search_runtime_IQR_ms"],4),
            "Graph expansion":r["graph_expansion"],
        })
    c.write_csv(out/"4_3_manuscript_table.csv",table_rows,table_rows[0].keys())

    # Exact Top-K and inclusive boundary-tie audit for the manuscript.
    c.write_csv(out/"4_3_oracle_top15.csv",[c.path_row(i,p) for i,p in enumerate(oracle_top,1)],
                ["rank","cost","steps","state_node_sequence","technique_sequence",
                 "technique_name_sequence","semantic_signature"])
    cutoff=c.path_priority_class(oracle_top[-1]) if oracle_top else (0,0)
    boundary=[p for p in oracle if c.path_priority_class(p)==cutoff]
    inclusive=[p for p in oracle if c.path_priority_class(p)<cutoff]+boundary
    inclusive.sort(key=c.path_priority_key)
    tie_audit=c.audit_topk_with_ties(ssc,oracle,K)
    tie_audit.update({
        "valid_semantic_chains":len(oracle),
        "exact_topK_size":len(oracle_top),
        "boundary_inclusive_size":len(inclusive),
        "boundary_tie_group_size":len(boundary),
    })
    c.write_csv(out/"4_3_oracle_boundary_tie_audit.csv",[tie_audit],tie_audit.keys())
    c.write_csv(out/"4_3_oracle_boundary_inclusive_paths.csv",
                [c.path_row(i,p) for i,p in enumerate(inclusive,1)],
                ["rank","cost","steps","state_node_sequence","technique_sequence",
                 "technique_name_sequence","semantic_signature"])

    # Auditable description of the query graph and edge-specific auxiliary-node transform.
    expansion_audit=[{
        "full_attack_graph_nodes":G.number_of_nodes(),
        "full_attack_graph_edges":G.number_of_edges(),
        "query_graph_nodes_before_expansion":Q_edge.number_of_nodes(),
        "query_graph_edges_before_expansion":Q_edge.number_of_edges(),
        "auxiliary_nodes_added":expanded_graph.number_of_nodes()-Q_edge.number_of_nodes(),
        "net_edges_added":expanded_graph.number_of_edges()-Q_edge.number_of_edges(),
        "expanded_search_graph_nodes":expanded_graph.number_of_nodes(),
        "expanded_search_graph_edges":expanded_graph.number_of_edges(),
        "query_preparation":"Target-satisfying nodes are made absorbing and connected to the internal zero-cost goal sink before method-specific search.",
        "transformation":"Each edge in the query-prepared graph, including the internal goal edge, is replaced by a two-arc path through one edge-specific auxiliary node; the first arc carries the original cost and the second has zero cost.",
    }]
    c.write_csv(out/"4_3_edge_expansion_audit.csv",expansion_audit,expansion_audit[0].keys())
    del expanded_graph,edge_mapping,Q_edge

    # Ablation: remove one SSC-Yen semantic safeguard at a time.
    variants=[
        ("Full SSC-Yen","semantic","exact","semantic"),
        ("w/o technique-aware prefix","node_only","exact","semantic"),
        ("w/o exact parallel-edge removal","semantic","all_parallel","semantic"),
        ("w/o semantic signature","semantic","exact","node_only"),
    ]
    sweep_k=[k for k in [3,10,15] if k<=K]
    ablation_rows=[]
    for k in sweep_k:
        oracle_k=oracle[:k]
        for name,prefix_mode,edge_mode,sig_mode in variants:
            paths,st=c.ssc_yen_variant(
                G,source,target_object,target_state,k,
                prefix_mode=prefix_mode,
                edge_ban_mode=edge_mode,
                signature_mode=sig_mode,
            )
            r=eval_against_oracle(paths,oracle[:k],k)
            r.update({
                "variant":name,
                "requested_K":k,
                "shortest_path_calls":st["shortest_path_calls"],
                "candidates_inserted":st["candidates_inserted"],
                "max_candidate_queue":st["max_candidate_queue"],
            })
            ablation_rows.append(r)
    c.write_csv(
        out/"4_3_ablation.csv",ablation_rows,
        ["variant","requested_K","returned_semantic_chains","distinct_semantic_chains",
         "exact_duplicates","oracle_topK_recovered","semantic_retention_ratio",
         "missing_from_oracle_topK","extra_vs_oracle_topK",
         "priority_valid_topK","strict_better_required","strict_better_recovered",
         "cutoff_tie_group_size","cutoff_cost","cutoff_steps",
         "shortest_path_calls","candidates_inserted","max_candidate_queue"]
    )

    # ------------------------------------------------------------------
    # Mechanism-isolation toy case for technique-aware root-prefix matching.
    # The representative satellite scene does not always expose this mechanism,
    # so a tiny deterministic multigraph is used to demonstrate exactly when the
    # semantic prefix is required.
    # ------------------------------------------------------------------
    toy = c.build_prefix_ablation_toy_graph()
    toy_k = 4
    toy_full, _ = c.ssc_yen_variant_fixed(
        toy, "s", "t", toy_k,
        prefix_mode="semantic", edge_ban_mode="exact", signature_mode="semantic"
    )
    toy_node_prefix, _ = c.ssc_yen_variant_fixed(
        toy, "s", "t", toy_k,
        prefix_mode="node_only", edge_ban_mode="exact", signature_mode="semantic"
    )
    toy_full_set = {p.signature() for p in toy_full}
    toy_node_set = {p.signature() for p in toy_node_prefix}
    toy_rows = [
        {
            "variant": "Full semantic-prefix SSC-Yen",
            "returned_semantic_chains": len(toy_full),
            "distinct_semantic_chains": len(toy_full_set),
            "missing_vs_full": 0,
            "extra_vs_full": 0,
        },
        {
            "variant": "Node-only root-prefix ablation",
            "returned_semantic_chains": len(toy_node_prefix),
            "distinct_semantic_chains": len(toy_node_set),
            "missing_vs_full": len(toy_full_set - toy_node_set),
            "extra_vs_full": len(toy_node_set - toy_full_set),
        },
    ]
    c.write_csv(
        out/"4_3_prefix_toy_case.csv", toy_rows,
        ["variant","returned_semantic_chains","distinct_semantic_chains",
         "missing_vs_full","extra_vs_full"]
    )

    # ------------------------------------------------------------------
    # Boundary/robustness behavior. These are algorithm contract tests rather
    # than performance benchmarks.
    # ------------------------------------------------------------------
    boundary_rows = []

    # B1: unreachable semantic target -> empty result.
    unreachable, _ = c.ssc_yen(G, source, target_object, "ADMIN_PRIVILEGE", 10)
    boundary_rows.append({
        "case": "Unreachable target",
        "requested_K": 10, "available_paths": 0,
        "returned_paths": len(unreachable),
        "expected_behavior": "Return empty set",
        "passed": len(unreachable) == 0,
    })

    # B2: K larger than available paths -> return all available unique paths.
    import networkx as nx
    tiny = nx.MultiDiGraph()
    tiny.add_nodes_from(["s", "t"])
    for idx, tech in enumerate(["T_A", "T_B"], 1):
        tiny.add_edge(
            "s", "t", key=f"e{idx}", rule_id="BOUNDARY",
            technique_id=tech, technique_name=tech, nrs=25.0,
            risk_cost=float(idx), transition_type="toy", relation_type="", protocol=""
        )
    tiny_paths, _ = c.ssc_yen_variant_fixed(tiny, "s", "t", 10)
    boundary_rows.append({
        "case": "K exceeds available paths",
        "requested_K": 10, "available_paths": 2,
        "returned_paths": len(tiny_paths),
        "expected_behavior": "Return all available unique paths",
        "passed": len(tiny_paths) == 2 and len({p.signature() for p in tiny_paths}) == 2,
    })

    # B3: source already satisfies target -> no zero-step kill chain (m >= 1).
    source_target_paths, _ = c.ssc_yen(G, source, "TTC", "LINK_LISTENABLE", 10)
    boundary_rows.append({
        "case": "Source already satisfies target",
        "requested_K": 10, "available_paths": 0,
        "returned_paths": len(source_target_paths),
        "expected_behavior": "Return empty set; zero-step chain excluded",
        "passed": len(source_target_paths) == 0,
    })
    c.write_csv(
        out/"4_3_boundary_robustness.csv", boundary_rows,
        ["case","requested_K","available_paths","returned_paths",
         "expected_behavior","passed"]
    )

    # Exact correctness audit for full SSC-Yen.
    corr=[]
    for i in range(K):
        op=oracle[i]
        sp=ssc[i] if i<len(ssc) else None
        corr.append({
            "rank":i+1,
            "oracle_cost":round(op.cost,6),
            "ssc_cost":round(sp.cost,6) if sp else "",
            "oracle_steps":op.steps,
            "ssc_steps":sp.steps if sp else "",
            "same_semantic_signature":bool(sp and sp.signature()==op.signature()),
            "same_priority_key":bool(sp and c.path_priority_key(sp)==c.path_priority_key(op)),
        })
    c.write_csv(out/"4_3_ssc_vs_oracle.csv",corr,corr[0].keys())

    pf.apply_sci_style()
    pf.figure_4_3_semantic_retention_bar(out/"4_3_method_comparison.csv",out)
    pf.figure_4_3_ablation_heatmap(out/"4_3_ablation.csv",out)
    pf.figure_4_3_prefix_toy_case(out/"4_3_prefix_toy_case.csv", out)

    set_equal={p.signature() for p in ssc}=={p.signature() for p in oracle_top}
    report=[
        "Experiment 4.3 enhanced validation",
        f"Oracle semantic chains={len(oracle)}; evaluated top K={K}",
        f"SSC-Yen Top-K semantic set equals Oracle Top-K set={set_equal}",
        f"SSC-Yen exact duplicate count={next(r['exact_duplicates'] for r in rows if r['method']=='SSC-Yen')}",
        f"Direct multigraph-aware Yen exact duplicate count={next(r['exact_duplicates'] for r in rows if r['method']=='Direct multigraph-aware Yen')}",
        f"Top-K boundary audit={tie_audit}",
        f"Direct baseline search stats={direct_stats}",
        "Ablations separately remove technique-aware prefix matching, exact parallel-edge removal, and semantic-signature deduplication.",
        f"Search stats (full SSC-Yen)={stats}",
        f"Prefix toy case: full={len(toy_full)}, node-only={len(toy_node_prefix)}, common={len(toy_full_set & toy_node_set)}, missing={len(toy_full_set-toy_node_set)}, extra={len(toy_node_set-toy_full_set)}",
        f"Boundary cases passed={sum(bool(r['passed']) for r in boundary_rows)}/{len(boundary_rows)}",
    ]
    (out/"4_3_validation_report.txt").write_text("\n".join(report),encoding="utf-8")
    print("\n".join(report))

if __name__=="__main__":
    main()
