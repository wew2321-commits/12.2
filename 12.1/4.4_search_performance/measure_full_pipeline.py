#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Full-pipeline runtime and peak-RSS experiment for Section 4.4.

This intentionally has no reduced repetition mode: each configuration requires at
least five fresh data-load / graph-build / query-preparation / search runs.
"""
from __future__ import annotations
import argparse, csv, statistics, threading, time
from pathlib import Path
import networkx as nx
import psutil
import chapter4_common as c

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
SOURCE = c.node_id("TTC", c.DEFAULT_INITIAL_STATES)
METHODS = ("Simple-graph Yen", "Edge-expanded Yen", "Direct multigraph-aware Yen", "SSC-Yen")
TARGET_CASES = ("fixed_LEO1", "any_LEO")
TARGET_STATES = ("CONTROL_PROCESS_ABNORMAL", "DATA_INTEGRITY_DAMAGED",
                 "SPACECRAFT_FUNCTION_ABNORMAL")


def percentile(values, p):
    vals = sorted(values)
    if not vals:
        return float("nan")
    if len(vals) == 1:
        return vals[0]
    pos = (len(vals) - 1) * p
    lo = int(pos); hi = min(lo + 1, len(vals) - 1); frac = pos - lo
    return vals[lo] * (1 - frac) + vals[hi] * frac


class PeakRSS:
    def __init__(self, interval=0.005):
        self.process = psutil.Process()
        self.interval = interval
        self.stop_event = threading.Event()
        self.peak = 0
        self.initial = 0
        self.thread = None

    def _sample(self):
        while not self.stop_event.wait(self.interval):
            try:
                self.peak = max(self.peak, self.process.memory_info().rss)
            except psutil.Error:
                pass

    def __enter__(self):
        self.initial = self.process.memory_info().rss
        self.peak = self.initial
        self.thread = threading.Thread(target=self._sample, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop_event.set()
        self.thread.join()
        self.peak = max(self.peak, self.process.memory_info().rss)

    @property
    def peak_mb(self):
        return self.peak / (1024 * 1024)

    @property
    def delta_mb(self):
        return max(0, self.peak - self.initial) / (1024 * 1024)


def make_query_graph(G, target_case, target_state):
    if target_case == "fixed_LEO1":
        return c.prepare_query_graph(G, "LEO-1", target_state)
    if target_case == "any_LEO":
        return c.prepare_any_leo_query_graph(G, target_state)
    raise ValueError(target_case)


def edge_expanded_search(H, source, K):
    if source not in H or c.GOAL_NODE not in H or K <= 0:
        return []
    gen = nx.shortest_simple_paths(H, source, c.GOAL_NODE, weight="weight")
    paths = []
    signatures = set()
    cutoff_cost = None
    while True:
        try:
            route = next(gen)
        except StopIteration:
            break
        # Auxiliary-node graph costs equal the original transition costs.
        route_cost = sum(float(H[u][v]["weight"]) for u, v in zip(route[:-1], route[1:]))
        if cutoff_cost is not None and round(route_cost, 12) > cutoff_cost:
            break
        nodes = [source]; edges=[]; techs=[]; names=[]; costs=[]
        for node in route:
            if node not in EDGE_MAPPING:
                continue
            u, v, key, data = EDGE_MAPPING[node]
            if str(data.get("technique_id")) == c.GOAL_TECH:
                continue
            edges.append((u, v, str(key)))
            techs.append(str(data["technique_id"]))
            names.append(str(data["technique_name"]))
            costs.append(float(data["risk_cost"]))
            if v != c.GOAL_NODE:
                nodes.append(v)
        result = c.PathResult(nodes, edges, techs, names, costs, sum(costs))
        if result.signature() not in signatures:
            paths.append(result); signatures.add(result.signature())
        if len(paths) >= K and cutoff_cost is None:
            ranked = sorted(paths, key=c.path_priority_key)
            cutoff_cost = round(float(ranked[K - 1].cost), 12)
    return sorted(paths, key=c.path_priority_key)[:K]


def run_method(G, method, target_case, target_state, K):
    prep_start = time.perf_counter()
    if method == "Simple-graph Yen":
        H = make_query_graph(c.collapse_parallel_graph(G), target_case, target_state)
        preparation_seconds = time.perf_counter() - prep_start
        search_start = time.perf_counter()
        result, _ = c.ssc_yen_fixed(H, SOURCE, c.GOAL_NODE, K)
    elif method == "SSC-Yen":
        H = make_query_graph(G, target_case, target_state)
        preparation_seconds = time.perf_counter() - prep_start
        search_start = time.perf_counter()
        result, _ = c.ssc_yen_fixed(H, SOURCE, c.GOAL_NODE, K)
    elif method == "Edge-expanded Yen":
        Q = make_query_graph(G, target_case, target_state)
        H, mapping = c.edge_expanded_graph(Q)
        preparation_seconds = time.perf_counter() - prep_start
        global EDGE_MAPPING
        EDGE_MAPPING = mapping
        search_start = time.perf_counter()
        result = edge_expanded_search(H, SOURCE, K)
    elif method == "Direct multigraph-aware Yen":
        H = make_query_graph(G, target_case, target_state)
        preparation_seconds = time.perf_counter() - prep_start
        search_start = time.perf_counter()
        result, _ = c.direct_multigraph_yen_fixed(H, SOURCE, c.GOAL_NODE, K)
    else:
        raise ValueError(method)
    search_seconds = time.perf_counter() - search_start
    return {
        "preparation_seconds": preparation_seconds,
        "search_seconds": search_seconds,
        "query_nodes": H.number_of_nodes(),
        "query_edges": H.number_of_edges(),
        "returned_paths": len(result),
    }


def parse_int_list(raw):
    vals = [int(x.strip()) for x in raw.split(",") if x.strip()]
    if not vals or any(x < 1 for x in vals):
        raise argparse.ArgumentTypeError("expected comma-separated positive integers")
    return vals


def main():
    ap = argparse.ArgumentParser(description="Full end-to-end resource accounting (minimum 5 repeats per configuration).")
    ap.add_argument("--n-leo", type=parse_int_list, default=[2,4,8,16,32])
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--criticality", choices=["low","medium","high"], default="medium")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--outdir", default="outputs/full_pipeline")
    args = ap.parse_args()
    if args.repeats < 5:
        ap.error("--repeats must be at least 5 to match the review protocol")

    out = HERE / args.outdir
    out.mkdir(parents=True, exist_ok=True)
    raw_rows=[]
    total_runs=len(args.n_leo)*len(TARGET_CASES)*len(TARGET_STATES)*len(METHODS)*args.repeats
    run_idx=0
    for n_leo in args.n_leo:
        for target_case in TARGET_CASES:
            for target_state in TARGET_STATES:
                for method in METHODS:
                    for repeat in range(1, args.repeats+1):
                        run_idx += 1
                        print(f"[{run_idx}/{total_runs}] N_LEO={n_leo} target={target_case} state={target_state} method={method} repeat={repeat}", flush=True)
                        with PeakRSS() as memory:
                            e2e_start=time.perf_counter()
                            pack=c.build_attack_state_graph(
                                DATA/"SPARTA_DATA.txt", DATA/"starlink_leo_case.txt",
                                n_leo, args.criticality, 12,
                            )
                            method_result=run_method(pack["graph"], method, target_case, target_state, args.k)
                            e2e_seconds=time.perf_counter()-e2e_start
                        stage=pack["timings"]
                        raw_rows.append({
                            "N_LEO":n_leo,"target_case":target_case,"target_state":target_state,
                            "method":method,"repeat":repeat,"criticality":args.criticality,"K":args.k,
                            "sparta_data_loading_ms":1000*stage["sparta_data_loading_seconds"],
                            "tle_data_loading_ms":1000*stage["tle_data_loading_seconds"],
                            "scenario_instantiation_ms":1000*stage["scenario_instantiation_seconds"],
                            "transition_rule_instantiation_ms":1000*stage["transition_rule_instantiation_seconds"],
                            "attack_state_graph_construction_ms":1000*stage["attack_state_graph_construction_seconds"],
                            "graph_expansion_total_ms":1000*stage["graph_expansion_total_seconds"],
                            "query_preprocessing_ms":1000*method_result["preparation_seconds"],
                            "path_search_ms":1000*method_result["search_seconds"],
                            "end_to_end_wall_ms":1000*e2e_seconds,
                            "peak_rss_mb":round(memory.peak_mb,3),
                            "peak_rss_delta_mb":round(memory.delta_mb,3),
                            "base_graph_nodes":pack["graph"].number_of_nodes(),
                            "base_graph_edges":pack["graph"].number_of_edges(),
                            "query_graph_nodes":method_result["query_nodes"],
                            "query_graph_edges":method_result["query_edges"],
                            "returned_paths":method_result["returned_paths"],
                        })
    raw_fields=list(raw_rows[0].keys())
    c.write_csv(out/"4_4_full_pipeline_raw.csv",raw_rows,raw_fields)
    grouped={}
    for row in raw_rows:
        key=(row["N_LEO"],row["target_case"],row["target_state"],row["method"])
        grouped.setdefault(key,[]).append(row)
    metrics=["sparta_data_loading_ms","tle_data_loading_ms","scenario_instantiation_ms",
             "transition_rule_instantiation_ms",
             "attack_state_graph_construction_ms","query_preprocessing_ms","path_search_ms",
             "end_to_end_wall_ms","peak_rss_mb","peak_rss_delta_mb"]
    summary=[]
    for (n_leo,target_case,target_state,method),rows in sorted(grouped.items()):
        outrow={"N_LEO":n_leo,"target_case":target_case,"target_state":target_state,"method":method,"repeats":len(rows)}
        for field in metrics:
            vals=[float(r[field]) for r in rows]
            outrow[field+"_median"]=round(statistics.median(vals),4)
            outrow[field+"_IQR"]=round(percentile(vals,.75)-percentile(vals,.25),4)
            outrow[field+"_q25"]=round(percentile(vals,.25),4)
            outrow[field+"_q75"]=round(percentile(vals,.75),4)
        outrow["base_graph_nodes"]=rows[0]["base_graph_nodes"]
        outrow["base_graph_edges"]=rows[0]["base_graph_edges"]
        outrow["query_graph_nodes"]=rows[0]["query_graph_nodes"]
        outrow["query_graph_edges"]=rows[0]["query_graph_edges"]
        outrow["returned_paths"]=rows[0]["returned_paths"]
        summary.append(outrow)
    c.write_csv(out/"4_4_full_pipeline_summary.csv",summary,list(summary[0].keys()))
    import publication_figures as pf
    pf.apply_sci_style()
    pf.figure_4_4_full_pipeline(out/"4_4_full_pipeline_summary.csv",out)
    (out/"4_4_full_pipeline_protocol.txt").write_text(
        "Five or more complete fresh runs per N_LEO × target policy × target state × method configuration. "
        "Each run includes SPARTA/TLE loading, scenario instantiation, transition-rule "
        "instantiation, graph node/edge construction, query-specific preparation "
        "(including baseline transformations), "
        "and Top-K path search. RSS is sampled every 5 ms and reports process peak RSS "
        "and peak increase from the pre-run baseline. Median and IQR are computed across runs.\n",
        encoding="utf-8"
    )
    print(f"Saved {len(raw_rows)} raw runs to {out}")


if __name__ == "__main__":
    EDGE_MAPPING = {}
    main()
