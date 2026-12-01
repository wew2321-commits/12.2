#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Experiment 4.4: output-size sensitivity and query-coupled scalability.

Revision notes for submission-hardening:
1. The scale experiment no longer grows irrelevant background satellites while keeping
   a fixed TTC->LEO-1 query cone. Instead it uses a constellation-level semantic target:
   CONTROL_PROCESS_ABNORMAL on any instantiated LEO. Therefore every added LEO enters
   the source-to-goal active search region.
2. Both search-only time and method-preparation+search time are recorded. The latter
   includes simple-graph collapsing / edge expansion / query preparation, but still
   excludes SPARTA/TLE loading and base attack-state graph construction.
3. Query-active node/edge counts are recorded so the manuscript can demonstrate that
   the actual search space, not just total graph size, increases with N_LEO.
"""
from pathlib import Path
import argparse, statistics, time, gc
import networkx as nx
import chapter4_common as c
import publication_figures as pf


def percentile(vals,p):
    s=sorted(vals)
    if not s:
        return float("nan")
    if len(s)==1:
        return s[0]
    x=(len(s)-1)*p
    lo=int(x); hi=min(lo+1,len(s)-1); f=x-lo
    return s[lo]*(1-f)+s[hi]*f


def summarize_times(times, prefix="runtime"):
    return {
        f"{prefix}_median_ms":statistics.median(times),
        f"{prefix}_IQR_ms":percentile(times,0.75)-percentile(times,0.25),
    }


def time_ssc_prepared(H,source,K,repeats,warmups):
    for _ in range(warmups):
        c.ssc_yen_fixed(H,source,c.GOAL_NODE,K)
    times=[]; stats=[]
    for _ in range(repeats):
        t0=time.perf_counter_ns()
        _,st=c.ssc_yen_fixed(H,source,c.GOAL_NODE,K)
        times.append((time.perf_counter_ns()-t0)/1e6)
        stats.append(st)
    out=summarize_times(times,"runtime_search")
    out.update({
        "shortest_path_calls":int(statistics.median(s["shortest_path_calls"] for s in stats)),
        "candidates_inserted":int(statistics.median(s["candidates_inserted"] for s in stats)),
        "max_candidate_queue":int(statistics.median(s["max_candidate_queue"] for s in stats)),
    })
    return out,times


def edge_expanded_search_prepared(H,mapping,source,K):
    if source not in H or c.GOAL_NODE not in H or K<=0:
        return []
    gen=nx.shortest_simple_paths(H,source,c.GOAL_NODE,weight="weight")
    results=[]; sigs=set()
    for path in gen:
        edges=[]; techs=[]; names=[]; costs=[]; nodes=[source]
        for n in path:
            if n not in mapping:
                continue
            u,v,k,d=mapping[n]
            if str(d["technique_id"])==c.GOAL_TECH:
                continue
            edges.append((u,v,k))
            techs.append(str(d["technique_id"]))
            names.append(str(d["technique_name"]))
            costs.append(float(d["risk_cost"]))
            if v!=c.GOAL_NODE:
                nodes.append(v)
        p=c.PathResult(nodes,edges,techs,names,costs,sum(costs))
        if p.signature() not in sigs:
            results.append(p); sigs.add(p.signature())
        if len(results)>=K:
            break
    return results


def time_edge_expanded_prepared(H,mapping,source,K,repeats,warmups):
    for _ in range(warmups):
        edge_expanded_search_prepared(H,mapping,source,K)
    times=[]
    for _ in range(repeats):
        t0=time.perf_counter_ns()
        edge_expanded_search_prepared(H,mapping,source,K)
        times.append((time.perf_counter_ns()-t0)/1e6)
    return summarize_times(times,"runtime_search"),times


def time_method_e2e(G, method, source, target_state, K, repeats, warmups):
    """Time method-specific preparation + Top-K search on a prebuilt attack-state graph."""
    def once():
        if method == "SSC-Yen":
            H=c.prepare_any_leo_query_graph(G,target_state)
            return c.ssc_yen_fixed(H,source,c.GOAL_NODE,K)[0]
        if method == "Simple-graph Yen":
            simple=c.collapse_parallel_graph(G)
            H=c.prepare_any_leo_query_graph(simple,target_state)
            return c.ssc_yen_fixed(H,source,c.GOAL_NODE,K)[0]
        if method == "Edge-expanded Yen":
            Q=c.prepare_any_leo_query_graph(G,target_state)
            H,mapping=c.edge_expanded_graph(Q)
            return edge_expanded_search_prepared(H,mapping,source,K)
        raise ValueError(method)
    for _ in range(warmups): once()
    times=[]
    for _ in range(repeats):
        t0=time.perf_counter_ns(); once(); times.append((time.perf_counter_ns()-t0)/1e6)
    return summarize_times(times,"runtime_e2e"), times


def topk_overlap(paths_a,paths_b,K):
    sa={p.signature() for p in paths_a[:K]}
    sb={p.signature() for p in paths_b[:K]}
    return len(sa&sb)/max(1,K)


def main():
    ap=argparse.ArgumentParser(
        description="Run the full Chapter 4.4 manuscript experiments (30 K repetitions, 5 scale repetitions)."
    )
    ap.add_argument("--criticality",choices=["high","medium","low"],default="medium")
    ap.add_argument("--measure-e2e",action="store_true",
                    help="Also time method-specific preparation + search. This is optional and slower.")
    ap.add_argument("--outdir",default="outputs")
    args=ap.parse_args()

    # Fixed manuscript protocol: reduced/quick experiment modes are intentionally omitted.
    k_repeats = 30
    scale_repeats = 5
    warmups = 2

    here=Path(__file__).resolve().parent
    data=here/"data"
    out=here/args.outdir
    out.mkdir(parents=True,exist_ok=True)
    sp=data/"SPARTA_DATA.txt"
    tle=data/"starlink_leo_case.txt"
    target_object="LEO-1"
    target_state="CONTROL_PROCESS_ABNORMAL"
    source=c.node_id("TTC",c.DEFAULT_INITIAL_STATES)

    # ------------------------------------------------------------------
    # 4.4.1 Output-size sensitivity: fixed representative TTC -> LEO-1 query.
    # ------------------------------------------------------------------
    pack=c.build_attack_state_graph(sp,tle,2,args.criticality)
    G=pack["graph"]
    H=c.prepare_query_graph(G,target_object,target_state)
    k_values=[1,3,5,8,10,12,15]
    krows=[]; kraw=[]
    for k in k_values:
        r,times=time_ssc_prepared(H,source,k,k_repeats,warmups)
        # Backward-compatible column names retained for manuscript scripts.
        r["runtime_median_ms"]=r["runtime_search_median_ms"]
        r["runtime_IQR_ms"]=r["runtime_search_IQR_ms"]
        r.update({"requested_K":k,"V":G.number_of_nodes(),"E":G.number_of_edges()})
        krows.append(r)
        for rep,ms in enumerate(times,1):
            kraw.append({"requested_K":k,"repeat":rep,"runtime_ms":ms})
    c.write_csv(
        out/"4_4_1_k_influence.csv",krows,
        ["requested_K","V","E","runtime_median_ms","runtime_IQR_ms",
         "runtime_search_median_ms","runtime_search_IQR_ms",
         "shortest_path_calls","candidates_inserted","max_candidate_queue"]
    )
    c.write_csv(out/"4_4_1_k_runtime_raw.csv",kraw,["requested_K","repeat","runtime_ms"])

    # ------------------------------------------------------------------
    # 4.4.2 Query-coupled multi-method scalability.
    # IMPORTANT: target = CONTROL_PROCESS_ABNORMAL on ANY LEO.
    # This makes added LEO instances part of the actual source-to-goal search cone.
    # ------------------------------------------------------------------
    scale_values=[2,4,8,16,32]
    scale_rows=[]; scale_raw_rows=[]; diagnostic_rows=[]
    for n in scale_values:
        print(f"[scale] N_LEO={n}", flush=True)
        pk=c.build_attack_state_graph(sp,tle,n,args.criticality)
        GG=pk["graph"]
        total_nodes=GG.number_of_nodes(); total_edges=GG.number_of_edges()

        # Diagnostic: legacy fixed target. Delete the copy immediately afterward.
        H_fixed=c.prepare_query_graph(GG,target_object,target_state)
        fixed_active=c.query_active_region_stats(H_fixed,source)
        del H_fixed; gc.collect()

        # Full SSC-Yen; constellation-level target.
        H_ssc=c.prepare_any_leo_query_graph(GG,target_state)
        active_ssc=c.query_active_region_stats(H_ssc,source)
        ssc_search_nodes=H_ssc.number_of_nodes(); ssc_search_edges=H_ssc.number_of_edges()
        r_ssc,ssc_times=time_ssc_prepared(H_ssc,source,10,scale_repeats,warmups)
        for rep,ms in enumerate(ssc_times,1):
            scale_raw_rows.append({"method":"SSC-Yen","N_LEO":n,"repeat":rep,"runtime_search_ms":ms})
        del H_ssc; gc.collect()
        if args.measure_e2e:
            e2e_ssc,_=time_method_e2e(GG,"SSC-Yen",source,target_state,10,scale_repeats,warmups)
            r_ssc.update(e2e_ssc)
        else:
            r_ssc.update({"runtime_e2e_median_ms":"","runtime_e2e_IQR_ms":""})
        r_ssc.update({
            "method":"SSC-Yen","N_LEO":n,
            "base_graph_nodes":total_nodes,"base_graph_edges":total_edges,
            "search_graph_nodes":ssc_search_nodes,"search_graph_edges":ssc_search_edges,
            **active_ssc,
        })
        scale_rows.append(r_ssc)

        # Simple-graph Yen baseline.
        simpleG=c.collapse_parallel_graph(GG)
        simple_nodes=simpleG.number_of_nodes(); simple_edges=simpleG.number_of_edges()
        H_simple=c.prepare_any_leo_query_graph(simpleG,target_state)
        active_simple=c.query_active_region_stats(H_simple,source)
        simple_search_nodes=H_simple.number_of_nodes(); simple_search_edges=H_simple.number_of_edges()
        r_simple,simple_times=time_ssc_prepared(H_simple,source,10,scale_repeats,warmups)
        for rep,ms in enumerate(simple_times,1):
            scale_raw_rows.append({"method":"Simple-graph Yen","N_LEO":n,"repeat":rep,"runtime_search_ms":ms})
        del H_simple, simpleG; gc.collect()
        if args.measure_e2e:
            e2e_simple,_=time_method_e2e(GG,"Simple-graph Yen",source,target_state,10,scale_repeats,warmups)
            r_simple.update(e2e_simple)
        else:
            r_simple.update({"runtime_e2e_median_ms":"","runtime_e2e_IQR_ms":""})
        r_simple.update({
            "method":"Simple-graph Yen","N_LEO":n,
            "base_graph_nodes":simple_nodes,"base_graph_edges":simple_edges,
            "search_graph_nodes":simple_search_nodes,"search_graph_edges":simple_search_edges,
            **active_simple,
        })
        scale_rows.append(r_simple)

        # Edge-expanded Yen baseline. Build only after earlier graph copies are freed.
        Q=c.prepare_any_leo_query_graph(GG,target_state)
        active_q=c.query_active_region_stats(Q,source)
        H_exp,mapping=c.edge_expanded_graph(Q)
        exp_nodes=H_exp.number_of_nodes(); exp_edges=H_exp.number_of_edges()
        r_exp,expanded_times=time_edge_expanded_prepared(H_exp,mapping,source,10,scale_repeats,warmups)
        for rep,ms in enumerate(expanded_times,1):
            scale_raw_rows.append({"method":"Edge-expanded Yen","N_LEO":n,"repeat":rep,"runtime_search_ms":ms})
        del H_exp, mapping, Q; gc.collect()
        if args.measure_e2e:
            e2e_exp,_=time_method_e2e(GG,"Edge-expanded Yen",source,target_state,10,scale_repeats,warmups)
            r_exp.update(e2e_exp)
        else:
            r_exp.update({"runtime_e2e_median_ms":"","runtime_e2e_IQR_ms":""})
        r_exp.update({
            "method":"Edge-expanded Yen","N_LEO":n,
            "base_graph_nodes":exp_nodes,"base_graph_edges":exp_edges,
            "search_graph_nodes":exp_nodes,"search_graph_edges":exp_edges,
            **active_q,
            "shortest_path_calls":"","candidates_inserted":"","max_candidate_queue":"",
        })
        scale_rows.append(r_exp)

        diagnostic_rows.append({
            "N_LEO":n,
            "total_graph_nodes":total_nodes,
            "total_graph_edges":total_edges,
            "legacy_fixed_target_active_nodes":fixed_active["active_nodes"],
            "legacy_fixed_target_active_edges":fixed_active["active_edges"],
            "revised_any_LEO_target_active_nodes":active_ssc["active_nodes"],
            "revised_any_LEO_target_active_edges":active_ssc["active_edges"],
        })
        del GG, pk; gc.collect()

    c.write_csv(
        out/"4_4_2_method_scalability.csv",scale_rows,
        ["method","N_LEO","base_graph_nodes","base_graph_edges",
         "search_graph_nodes","search_graph_edges","active_nodes","active_edges",
         "runtime_search_median_ms","runtime_search_IQR_ms",
         "runtime_e2e_median_ms","runtime_e2e_IQR_ms",
         "shortest_path_calls","candidates_inserted","max_candidate_queue"]
    )
    c.write_csv(
        out/"4_4_2_method_scalability_raw.csv",scale_raw_rows,
        ["method","N_LEO","repeat","runtime_search_ms"]
    )
    c.write_csv(
        out/"4_4_2_scalability_diagnostic.csv",diagnostic_rows,
        ["N_LEO","total_graph_nodes","total_graph_edges",
         "legacy_fixed_target_active_nodes","legacy_fixed_target_active_edges",
         "revised_any_LEO_target_active_nodes","revised_any_LEO_target_active_edges"]
    )

    pf.apply_sci_style()
    pf.figure_4_4_method_scalability(
        out/"4_4_2_method_scalability.csv",out,
        runtime_col="runtime_search_median_ms",
        raw_csv=out/"4_4_2_method_scalability_raw.csv",
    )

    active_series=[r["revised_any_LEO_target_active_nodes"] for r in diagnostic_rows]
    fixed_series=[r["legacy_fixed_target_active_nodes"] for r in diagnostic_rows]
    report=[
        "Experiment 4.4 submission-hardened performance evaluation",
        f"K values={k_values}; K repeats={k_repeats}; warmups={warmups}",
        f"Scale values={scale_values}; scale repeats={scale_repeats}",
        f"Scale raw timing records={len(scale_raw_rows)} (expected {len(scale_values)*3*scale_repeats}).",
        "Scale target: CONTROL_PROCESS_ABNORMAL on any instantiated LEO (query-coupled scaling).",
        f"Legacy fixed-target active-node range={min(fixed_series)}..{max(fixed_series)}",
        f"Revised query-coupled active-node range={min(active_series)}..{max(active_series)}",
        ("Both search-only and method-preparation+search runtimes are recorded."
         if args.measure_e2e else
         "Search-only runtime is recorded; use --measure-e2e for optional preparation+search timing."),
        "Figure 7 displays medians with 25th-75th percentile IQR error bars; these search-only timings exclude data loading, attack-state graph construction, and query-graph preprocessing.",
        "Use measure_full_pipeline.py for the reviewer-requested end-to-end stage times and peak RSS measurements.",
    ]
    (out/"4_4_validation_report.txt").write_text("\n".join(report),encoding="utf-8")
    print("\n".join(report))


if __name__=="__main__":
    main()
