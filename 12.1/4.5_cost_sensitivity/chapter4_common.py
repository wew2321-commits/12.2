#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shared implementation for the revised Chapter 4 experiments.

Key revisions versus the legacy experiment:
1. A state node is object + state SET, consistent with v_i=<d_i,S_i>.
2. A rule is executable when its prerequisite set is a subset of the current state set.
3. Internal transitions retain valid states and add newly produced states.
4. For cross-object transitions, attacker information states that remain meaningful are
   carried to the target object; source-bound capability states are not copied.
5. Exact duplicate kill chains are removed by a semantic signature:
      (state-node sequence, SPARTA-technique sequence)
   while same-node-sequence / different-technique-sequence chains are retained.
6. The search target is a semantic condition: target object contains the requested impact
   state. A zero-cost internal sink is used only by the search implementation and is
   removed from reported kill chains.
"""
from __future__ import annotations

import csv, heapq, json, math
from time import perf_counter
from collections import defaultdict, deque
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

import networkx as nx

# ---------------------------------------------------------------------------
# State system aligned with the revised manuscript
# ---------------------------------------------------------------------------

STATE_LABELS = {
    "NETWORK_REACHABLE": "Network reachable",
    "LINK_LISTENABLE": "Communication link listenable",
    "LINK_JAMMABLE": "Communication link jammable",
    "LINK_INJECTABLE": "Communication link injectable",
    "SERVICE_ACCESSIBLE": "Service accessible",
    "MANAGEMENT_INTERFACE_ACCESSIBLE": "Management interface accessible",
    "CONTROL_INTERFACE_ACCESSIBLE": "Control interface accessible",
    "USER_PRIVILEGE": "User privilege obtained",
    "ADMIN_PRIVILEGE": "Admin privilege obtained",
    "CONTROL_CAPABILITY": "Object control capability obtained",
    "NETWORK_ADDRESS_INFO": "Network address information obtained",
    "NETWORK_TOPOLOGY_INFO": "Network topology information obtained",
    "PROTOCOL_INFO": "Protocol information obtained",
    "LINK_PARAM_INFO": "Link parameter information obtained",
    "COMM_MESSAGE": "Communication message obtained",
    "CREDENTIAL_INFO": "Credential information obtained",
    "CONTROL_COMMAND_INFO": "Control command information obtained",
    "TELEMETRY_INFO": "Telemetry information obtained",
    "CONTROL_PARAM_INFO": "Control parameter information obtained",
    "CONTROL_PROCESS_ABNORMAL": "Control process abnormal",
    "DATA_INTEGRITY_DAMAGED": "Data integrity damaged",
    "SPACECRAFT_FUNCTION_ABNORMAL": "Spacecraft function abnormal",
    "LINK_UNAVAILABLE": "Communication link unavailable",
    "SERVICE_UNAVAILABLE": "Service unavailable",
}

INFO_STATES = {
    "NETWORK_ADDRESS_INFO", "NETWORK_TOPOLOGY_INFO", "PROTOCOL_INFO",
    "LINK_PARAM_INFO", "COMM_MESSAGE", "CREDENTIAL_INFO",
    "CONTROL_COMMAND_INFO", "TELEMETRY_INFO", "CONTROL_PARAM_INFO",
}

IMPACT_STATES = {
    "CONTROL_PROCESS_ABNORMAL", "DATA_INTEGRITY_DAMAGED",
    "SPACECRAFT_FUNCTION_ABNORMAL", "LINK_UNAVAILABLE", "SERVICE_UNAVAILABLE",
}

# ---------------------------------------------------------------------------
# Scene and rules
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SceneObject:
    object_id: str
    object_type: str
    segment: str
    protocols: Tuple[str, ...]

@dataclass(frozen=True)
class SceneRelation:
    source: str
    target: str
    relation_type: str
    protocol: str

@dataclass(frozen=True)
class Rule:
    rule_id: str
    technique_id: str
    source_types: Tuple[str, ...]
    target_types: Tuple[str, ...]
    pre_states: frozenset[str]
    add_states: frozenset[str]
    transition_type: str   # "internal" or "cross"
    relation_types: Tuple[str, ...] = ()
    protocol: str = ""
    note: str = ""

def F(*items: str) -> frozenset[str]:
    return frozenset(items)

# The rule IDs/technique IDs are preserved from the user's legacy experimental set,
# but prerequisites/postconditions are updated to the revised standard-state system.
RULES: Tuple[Rule, ...] = (
    Rule("R01","REC-0003",("TTC","GS","UT"),("TTC","GS","UT"),
         F("LINK_LISTENABLE"),F("PROTOCOL_INFO"),"internal"),
    Rule("R02","REC-0003.03",("TTC","GS","UT"),("TTC","GS","UT"),
         F("LINK_LISTENABLE"),F("LINK_PARAM_INFO"),"internal"),
    Rule("R03","REC-0005",("TTC","GS","UT"),("TTC","GS","UT"),
         F("LINK_LISTENABLE"),F("COMM_MESSAGE"),"internal"),
    Rule("R04","REC-0005.01",("TTC",),("TTC",),
         F("LINK_LISTENABLE"),F("CONTROL_COMMAND_INFO"),"internal",protocol="CCSDS USLP"),
    Rule("R05","REC-0005.02",("GS",),("GS",),
         F("LINK_LISTENABLE"),F("COMM_MESSAGE"),"internal",protocol="CCSDS USLP"),
    Rule("R06","REC-0003.02",("TTC",),("TTC",),
         F("PROTOCOL_INFO"),F("CONTROL_COMMAND_INFO"),"internal",protocol="CCSDS USLP"),
    Rule("R07","REC-0003.01",("TTC","GS","UT"),("TTC","GS","UT"),
         F("LINK_PARAM_INFO"),F("PROTOCOL_INFO"),"internal"),

    # TT&C / link-facing object -> spacecraft. Parallel semantic alternatives are intentional.
    Rule("R08","EX-0001",("TTC",),("LEO",),
         F("COMM_MESSAGE","LINK_INJECTABLE"),F("CONTROL_CAPABILITY"),"cross",
         ("TelemetryTrackingCommand",),"CCSDS USLP"),
    Rule("R09","EX-0001.01",("TTC",),("LEO",),
         F("CONTROL_COMMAND_INFO","LINK_INJECTABLE"),F("CONTROL_CAPABILITY"),"cross",
         ("TelemetryTrackingCommand",),"CCSDS USLP"),
    Rule("R10","IA-0007.02",("TTC",),("LEO",),
         F("CONTROL_COMMAND_INFO","LINK_INJECTABLE"),F("CONTROL_CAPABILITY"),"cross",
         ("TelemetryTrackingCommand",),"CCSDS USLP"),
    Rule("R11","EX-0014",("TTC","GS","UT"),("LEO",),
         F("LINK_PARAM_INFO","LINK_INJECTABLE"),F("CONTROL_PROCESS_ABNORMAL"),"cross",
         ("TelemetryTrackingCommand","GroundServiceLink","UserAccessLink")),
    Rule("R12","EX-0016",("TTC","GS","UT"),("LEO",),
         F("LINK_PARAM_INFO","LINK_JAMMABLE"),F("LINK_UNAVAILABLE"),"cross",
         ("TelemetryTrackingCommand","GroundServiceLink","UserAccessLink")),
    Rule("R13","EX-0016.01",("TTC",),("LEO",),
         F("LINK_JAMMABLE"),F("LINK_UNAVAILABLE"),"cross",
         ("TelemetryTrackingCommand",),"CCSDS USLP"),

    # Spacecraft-side impact realization.
    Rule("R14","EX-0012.10",("LEO",),("LEO",),
         F("CONTROL_CAPABILITY"),F("CONTROL_PROCESS_ABNORMAL"),"internal"),
    Rule("R15","EX-0013.01",("LEO",),("LEO",),
         F("CONTROL_CAPABILITY"),F("CONTROL_PROCESS_ABNORMAL"),"internal"),
    Rule("R16","EX-0012.11",("LEO",),("LEO",),
         F("CONTROL_CAPABILITY"),F("DATA_INTEGRITY_DAMAGED"),"internal"),
    Rule("R17","EX-0012.12",("LEO",),("LEO",),
         F("CONTROL_CAPABILITY"),F("DATA_INTEGRITY_DAMAGED"),"internal"),
    Rule("R18","DE-0001",("LEO",),("LEO",),
         F("CONTROL_CAPABILITY"),F("SPACECRAFT_FUNCTION_ABNORMAL"),"internal"),
    Rule("R19","EX-0008",("LEO",),("LEO",),
         F("CONTROL_CAPABILITY"),F("SPACECRAFT_FUNCTION_ABNORMAL"),"internal"),
    Rule("R20","EX-0012",("LEO",),("LEO",),
         F("CONTROL_CAPABILITY"),F("DATA_INTEGRITY_DAMAGED"),"internal"),
    Rule("R21","EX-0012.06",("LEO",),("LEO",),
         F("CONTROL_CAPABILITY"),F("DATA_INTEGRITY_DAMAGED"),"internal"),
    Rule("R22","DE-0002.03",("LEO",),("LEO",),
         F("LINK_UNAVAILABLE"),F("SERVICE_UNAVAILABLE"),"internal"),
    Rule("R23","EX-0013",("LEO",),("LEO",),
         F("SERVICE_UNAVAILABLE"),F("SPACECRAFT_FUNCTION_ABNORMAL"),"internal"),
    Rule("R24","EX-0012.08",("LEO",),("LEO",),
         F("DATA_INTEGRITY_DAMAGED"),F("SPACECRAFT_FUNCTION_ABNORMAL"),"internal"),
)

# Initial attack capability is a scenario assumption, not generated by the chain.
DEFAULT_INITIAL_STATES = F("LINK_LISTENABLE", "LINK_INJECTABLE", "LINK_JAMMABLE")

def parse_tle_names(path: Path) -> List[str]:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    names = []
    i = 0
    while i + 2 < len(lines):
        if lines[i].strip() and lines[i+1].startswith("1 ") and lines[i+2].startswith("2 "):
            names.append(lines[i].strip())
            i += 3
        else:
            i += 1
    return names

def build_scene(tle_path: Path, n_leo: int = 2, tle_names: Optional[Sequence[str]] = None) -> Tuple[Dict[str,SceneObject], List[SceneRelation], List[str]]:
    tle_names = list(tle_names) if tle_names is not None else parse_tle_names(tle_path)
    if n_leo < 1 or n_leo > len(tle_names):
        raise ValueError(f"n_leo must be in [1,{len(tle_names)}]")
    leo_ids = [f"LEO-{i+1}" for i in range(n_leo)]
    objects: Dict[str,SceneObject] = {
        "FW": SceneObject("FW","FW","Ground",("TCP/IP",)),
        "RT": SceneObject("RT","RT","Ground",("TCP/IP",)),
        "SDG": SceneObject("SDG","SDG","Ground",("TCP/IP",)),
        "GCS": SceneObject("GCS","GCS","Ground",("TCP/IP",)),
        "TTC": SceneObject("TTC","TTC","Ground",("TCP/IP","CCSDS USLP")),
        "GS": SceneObject("GS","GS","Ground",("TCP/IP","CCSDS USLP")),
        "DPS": SceneObject("DPS","DPS","Ground",("TCP/IP",)),
        "UE": SceneObject("UE","UE","User",("TCP/IP",)),
        "UT": SceneObject("UT","UT","User",("TCP/IP","3GPP NR-NTN")),
    }
    for lid in leo_ids:
        objects[lid] = SceneObject(
            lid, "LEO", "Space",
            ("CCSDS USLP","3GPP NR-NTN","CCSDS BPv7/LTP")
        )

    rels: List[SceneRelation] = []
    def bidir(a,b,r,p):
        rels.extend([SceneRelation(a,b,r,p), SceneRelation(b,a,r,p)])
    bidir("FW","RT","GroundNetwork","TCP/IP")
    bidir("RT","SDG","GroundNetwork","TCP/IP")
    bidir("SDG","GCS","GroundNetwork","TCP/IP")
    bidir("SDG","DPS","GroundNetwork","TCP/IP")
    bidir("GCS","TTC","GroundNetwork","TCP/IP")
    bidir("GS","DPS","GroundNetwork","TCP/IP")
    bidir("UE","UT","UserNetwork","TCP/IP")
    for lid in leo_ids:
        bidir("TTC",lid,"TelemetryTrackingCommand","CCSDS USLP")
        bidir("GS",lid,"GroundServiceLink","CCSDS USLP")
        bidir("UT",lid,"UserAccessLink","3GPP NR-NTN")
    if n_leo >= 2:
        for i,lid in enumerate(leo_ids):
            bidir(lid,leo_ids[(i+1)%n_leo],"InterSatelliteLink","CCSDS BPv7/LTP")
    rels = list(dict.fromkeys(rels))
    return objects, rels, tle_names[:n_leo]

# ---------------------------------------------------------------------------
# SPARTA NRS
# ---------------------------------------------------------------------------

def load_sparta(path: Path, criticality: str = "medium") -> Tuple[str,Dict[str,dict],int]:
    bundle = json.loads(path.read_text(encoding="utf-8"))
    field = {
        "high":"x_aerospace_high_notional_risk_rank_score",
        "medium":"x_aerospace_medium_notional_risk_rank_score",
        "low":"x_aerospace_low_notional_risk_rank_score",
    }[criticality]
    version = "unknown"; techniques = {}; n_all = 0
    for obj in bundle.get("objects", []):
        if obj.get("type") == "x-sparta-collection":
            version = str(obj.get("x_sparta_version","unknown"))
        if obj.get("type") != "attack-pattern":
            continue
        tid = obj.get("x_mitre_id")
        if not tid:
            continue
        if obj.get("kill_chain_phases"):
            n_all += 1
        raw = obj.get(field)
        try: nrs = float(raw)
        except (TypeError,ValueError): nrs = None
        techniques[str(tid)] = {
            "name": str(obj.get("name",tid)),
            "nrs": nrs,
            "deprecated": "[DEPRECATED]" in str(obj.get("name","")).upper()
        }
    return version, techniques, n_all

def risk_cost(nrs: float) -> float:
    return (25.0 - float(nrs)) / 24.0

# ---------------------------------------------------------------------------
# State-set graph construction
# ---------------------------------------------------------------------------

def node_id(object_id: str, states: Iterable[str]) -> str:
    return f"{object_id}::" + "{" + "|".join(sorted(set(states))) + "}"

def parse_node_id(node: str) -> Tuple[str,frozenset[str]]:
    obj, rest = node.split("::",1)
    inner = rest.strip()
    if not (inner.startswith("{") and inner.endswith("}")):
        raise ValueError(node)
    body = inner[1:-1]
    return obj, frozenset(x for x in body.split("|") if x)

def _rel_index(relations: Sequence[SceneRelation]):
    d = defaultdict(list)
    for r in relations:
        d[(r.source,r.target)].append(r)
    return d

def _protocol_ok(rule: Rule, source: SceneObject, rel: Optional[SceneRelation]) -> bool:
    if not rule.protocol: return True
    if rel is not None: return rel.protocol == rule.protocol
    return rule.protocol in source.protocols

def build_attack_state_graph(
    sparta_path: Path,
    tle_path: Path,
    n_leo: int = 2,
    criticality: str = "medium",
    max_states_per_node: int = 12,
):
    t0 = perf_counter()
    t = perf_counter()
    version, techniques, n_all = load_sparta(sparta_path, criticality)
    sparta_load_seconds = perf_counter() - t
    t = perf_counter()
    all_tle_names = parse_tle_names(tle_path)
    tle_load_seconds = perf_counter() - t
    t = perf_counter()
    objects, relations, tle_names = build_scene(tle_path, n_leo, all_tle_names)
    rel_idx = _rel_index(relations)
    scenario_instantiation_seconds = perf_counter() - t

    graph_construction_start = perf_counter()
    graph_mutation_seconds = 0.0
    # Seed the link-facing entry objects. The paper's representative query starts at TTC.
    seeds = {
        "TTC": DEFAULT_INITIAL_STATES,
        "GS": F("LINK_LISTENABLE","LINK_INJECTABLE","LINK_JAMMABLE"),
        "UT": F("LINK_LISTENABLE","LINK_INJECTABLE","LINK_JAMMABLE"),
    }

    G = nx.MultiDiGraph()
    q = deque()
    seen = set()
    instances = []
    skipped_rules = []
    smax_pruned_candidates = 0
    max_candidate_state_cardinality = 0

    def add_state(obj_id: str, states: frozenset[str]):
        nonlocal smax_pruned_candidates, max_candidate_state_cardinality, graph_mutation_seconds
        max_candidate_state_cardinality = max(max_candidate_state_cardinality, len(states))
        if len(states) > max_states_per_node:
            smax_pruned_candidates += 1
            return None
        mutation_start = perf_counter()
        nid = node_id(obj_id, states)
        if nid not in G:
            o = objects[obj_id]
            G.add_node(nid, object_id=obj_id, object_type=o.object_type,
                       segment=o.segment, states="|".join(sorted(states)))
        if nid not in seen:
            seen.add(nid); q.append(nid)
        graph_mutation_seconds += perf_counter() - mutation_start
        return nid

    for oid, st in seeds.items():
        if oid in objects: add_state(oid, st)

    while q:
        u = q.popleft()
        src_id, states = parse_node_id(u)
        src = objects[src_id]
        for rule in RULES:
            meta = techniques.get(rule.technique_id)
            if meta is None or meta.get("deprecated") or meta.get("nrs") is None:
                continue
            if src.object_type not in rule.source_types:
                continue
            if not rule.pre_states.issubset(states):
                continue

            if rule.transition_type == "internal":
                if src.object_type not in rule.target_types or not _protocol_ok(rule,src,None):
                    continue
                new_states = frozenset(set(states) | set(rule.add_states))
                if new_states == states:
                    continue
                v = add_state(src_id,new_states)
                if v is None: continue
                key = f"{rule.rule_id}|{rule.technique_id}|{src_id}|{u}>{v}"
                if not G.has_edge(u,v,key):
                    mutation_start = perf_counter()
                    G.add_edge(u,v,key=key,rule_id=rule.rule_id,
                               technique_id=rule.technique_id, technique_name=meta["name"],
                               nrs=meta["nrs"], risk_cost=risk_cost(meta["nrs"]),
                               transition_type="internal", relation_type="",
                               protocol=rule.protocol)
                    graph_mutation_seconds += perf_counter() - mutation_start
                    instances.append((rule.rule_id,rule.technique_id,src_id,src_id,u,v))
            else:
                for dst_id,dst in objects.items():
                    if dst.object_type not in rule.target_types or dst_id == src_id:
                        continue
                    for rel in rel_idx.get((src_id,dst_id),()):
                        if rule.relation_types and rel.relation_type not in rule.relation_types:
                            continue
                        if not _protocol_ok(rule,src,rel):
                            continue
                        # Only information states are carried across objects; source-bound
                        # capabilities stay on the source object.
                        carried = set(states) & INFO_STATES
                        new_states = frozenset(carried | set(rule.add_states))
                        v = add_state(dst_id,new_states)
                        if v is None: continue
                        key = f"{rule.rule_id}|{rule.technique_id}|{src_id}>{dst_id}|{u}>{v}"
                        if not G.has_edge(u,v,key):
                            mutation_start = perf_counter()
                            G.add_edge(u,v,key=key,rule_id=rule.rule_id,
                                       technique_id=rule.technique_id, technique_name=meta["name"],
                                       nrs=meta["nrs"], risk_cost=risk_cost(meta["nrs"]),
                                       transition_type="cross", relation_type=rel.relation_type,
                                       protocol=rel.protocol)
                            graph_mutation_seconds += perf_counter() - mutation_start
                            instances.append((rule.rule_id,rule.technique_id,src_id,dst_id,u,v))

    for rule in RULES:
        meta = techniques.get(rule.technique_id)
        if meta is None: skipped_rules.append((rule.rule_id,rule.technique_id,"not found"))
        elif meta.get("deprecated"): skipped_rules.append((rule.rule_id,rule.technique_id,"deprecated"))
        elif meta.get("nrs") is None: skipped_rules.append((rule.rule_id,rule.technique_id,"NRS unavailable"))

    graph_construction_seconds = perf_counter() - graph_construction_start
    transition_rule_instantiation_seconds = max(0.0, graph_construction_seconds-graph_mutation_seconds)
    return {
        "graph":G, "objects":objects, "relations":relations, "tle_names":tle_names,
        "instances":instances, "sparta_version":version, "n_all":n_all,
        "techniques":techniques, "skipped_rules":skipped_rules,
        "smax_pruned_candidates":smax_pruned_candidates,
        "max_candidate_state_cardinality":max_candidate_state_cardinality,
        "timings": {
            "sparta_data_loading_seconds": sparta_load_seconds,
            "tle_data_loading_seconds": tle_load_seconds,
            "scenario_instantiation_seconds": scenario_instantiation_seconds,
            "transition_rule_instantiation_seconds": transition_rule_instantiation_seconds,
            "attack_state_graph_construction_seconds": graph_mutation_seconds,
            "graph_expansion_total_seconds": graph_construction_seconds,
            "build_total_seconds": perf_counter() - t0,
        },
    }

# ---------------------------------------------------------------------------
# Query sink + path result
# ---------------------------------------------------------------------------

GOAL_NODE = "__GOAL__"
GOAL_TECH = "__GOAL__"

@dataclass
class PathResult:
    nodes: List[str]
    edges: List[Tuple[str,str,str]]
    techniques: List[str]
    technique_names: List[str]
    edge_costs: List[float]
    cost: float

    @property
    def steps(self) -> int:
        return len(self.techniques)

    def signature(self):
        return (tuple(self.nodes), tuple(self.techniques))

def is_target_node(node: str, target_object: str, target_state: str) -> bool:
    """Return True when a state-set node satisfies the semantic target condition."""
    if node == GOAL_NODE:
        return False
    obj, states = parse_node_id(node)
    return obj == target_object and target_state in states


def prepare_query_graph_by_objects(
    G: nx.MultiDiGraph,
    target_objects: Iterable[str],
    target_state: str,
) -> nx.MultiDiGraph:
    """
    Build a query-specific graph for a target SET of scene objects.

    This helper is used only by the scalability experiment. It preserves the
    manuscript's strict target-termination rule while allowing a
    constellation-level query such as "control process abnormal on any LEO".
    Every target-satisfying state node becomes absorbing and connects to a
    zero-cost internal GOAL sink.
    """
    targets = set(target_objects)
    H = G.copy()
    H.add_node(GOAL_NODE, object_id="GOAL", object_type="GOAL", segment="", states=target_state)

    matches = []
    for n in list(H.nodes()):
        if n == GOAL_NODE:
            continue
        obj, states = parse_node_id(n)
        if obj in targets and target_state in states:
            matches.append(n)

    for n in matches:
        for u, v, k in list(H.out_edges(n, keys=True)):
            H.remove_edge(u, v, k)
        key = f"GOAL|{n}"
        H.add_edge(
            n, GOAL_NODE, key=key,
            rule_id="GOAL", technique_id=GOAL_TECH,
            technique_name="Goal termination", nrs=25.0, risk_cost=0.0,
            transition_type="goal", relation_type="", protocol=""
        )
    return H


def prepare_any_leo_query_graph(G: nx.MultiDiGraph, target_state: str) -> nx.MultiDiGraph:
    """Constellation-level target query used by the scale experiment.

    Added LEO instances must participate in the source-to-goal search space;
    otherwise merely duplicating disconnected/irrelevant satellites measures
    background graph scanning rather than Top-K search-space growth.
    """
    leo_objects = sorted({
        d.get("object_id") for _, d in G.nodes(data=True)
        if str(d.get("object_type", "")) == "LEO"
    })
    return prepare_query_graph_by_objects(G, leo_objects, target_state)


def query_active_region_stats(H: nx.MultiDiGraph, source: str, target: str = GOAL_NODE) -> dict:
    """Return the source-to-target active cone of a prepared query graph.

    Nodes are counted only if they are reachable from the source and can also
    reach the target. This diagnostic prevents a misleading scalability setup
    where the total graph grows while the actual query-relevant search space
    remains constant.
    """
    if source not in H or target not in H:
        return {"active_nodes": 0, "active_edges": 0}
    reachable = nx.descendants(H, source) | {source}
    reverse = H.reverse(copy=False)
    coreachable = nx.descendants(reverse, target) | {target}
    active = reachable & coreachable
    edges = sum(1 for u, v, _ in H.edges(keys=True) if u in active and v in active)
    return {"active_nodes": len(active), "active_edges": edges}


def build_prefix_ablation_toy_graph() -> nx.MultiDiGraph:
    """Minimal deterministic case where node-only prefixes miss a valid chain.

    Two labeled parallel s->a transitions share the same state-node prefix.
    The four semantic paths combine each transition with two suffix edges.
    During deviation from the second path, node-only matching bans the first
    accepted path's next transition and misses one valid top-K combination.
    This constructed case isolates the prefix mechanism; it is not a satellite
    attack scenario.
    """
    G = nx.MultiDiGraph()
    for n in ["s", "a", "d", "t"]:
        G.add_node(n)
    edges = [
        ("s","a","e1","T3",0.1),
        ("s","a","e2","T5",0.4),
        ("a","d","e3","T4",0.4),
        ("d","t","e4","T2",0.4),
        ("d","t","e5","T4",0.1),
    ]
    for u, v, k, tech, cost in edges:
        G.add_edge(
            u, v, key=k, rule_id="TOY", technique_id=tech,
            technique_name=tech, nrs=25.0, risk_cost=cost,
            transition_type="toy", relation_type="", protocol=""
        )
    return G


def prepare_query_graph(G: nx.MultiDiGraph, target_object: str, target_state: str) -> nx.MultiDiGraph:
    """
    Build a query-specific graph with strict target termination.

    Any state node that already satisfies the target condition is made absorbing:
    all of its original outgoing transitions are removed and replaced by a zero-cost
    edge to the internal GOAL sink. This implements the manuscript rule that a kill
    chain terminates immediately when the target state is reached.
    """
    H = G.copy()
    H.add_node(GOAL_NODE, object_id="GOAL", object_type="GOAL", segment="", states=target_state)

    matches = [n for n in list(H.nodes()) if is_target_node(n, target_object, target_state)]

    for n in matches:
        # Strict target termination: no transition may leave a target-satisfying node.
        outgoing = list(H.out_edges(n, keys=True))
        for u, v, k in outgoing:
            H.remove_edge(u, v, k)

        key = f"GOAL|{n}"
        H.add_edge(
            n, GOAL_NODE, key=key,
            rule_id="GOAL",
            technique_id=GOAL_TECH,
            technique_name="Goal termination",
            nrs=25.0,
            risk_cost=0.0,
            transition_type="goal",
            relation_type="",
            protocol=""
        )
    return H

def strip_goal(p: PathResult) -> PathResult:
    if p.nodes and p.nodes[-1] == GOAL_NODE:
        return PathResult(
            nodes=p.nodes[:-1], edges=p.edges[:-1], techniques=p.techniques[:-1],
            technique_names=p.technique_names[:-1], edge_costs=p.edge_costs[:-1],
            cost=sum(p.edge_costs[:-1])
        )
    return p

# ---------------------------------------------------------------------------
# SSC-Yen
# ---------------------------------------------------------------------------

def _best_path(
    G: nx.MultiDiGraph, source: str, target: str,
    banned_nodes: Optional[Set[str]]=None,
    banned_edges: Optional[Set[Tuple[str,str,str]]]=None,
    stats: Optional[dict]=None,
) -> Optional[PathResult]:
    if stats is not None: stats["shortest_path_calls"] = stats.get("shortest_path_calls",0)+1
    banned_nodes = banned_nodes or set()
    banned_edges = banned_edges or set()
    if source in banned_nodes or target in banned_nodes or source not in G or target not in G:
        return None

    # The heap uses the manuscript's complete deterministic ranking key.
    # Sequence keys break exact cost/step ties during shortest-path search.
    heap = [(0.0, 0, (source,), (), 0, 0.0, source, [source], [], [], [], [])]
    tie = 0
    best = {}
    while heap:
        cost_key, steps, node_seq, tech_seq, _, exact_cost, u, nodes, edges, techs, names, costs = heapq.heappop(heap)
        label = (cost_key, steps, node_seq, tech_seq)
        if u in best and best[u] <= label:
            continue
        best[u] = label
        if u == target:
            return PathResult(nodes, edges, techs, names, costs, sum(costs))
        outgoing = sorted(
            G.out_edges(u, keys=True, data=True),
            key=lambda item: (str(item[1]), str(item[3].get("technique_id", "")), str(item[2])),
        )
        for _, v, k, d in outgoing:
            ek = (u, v, str(k))
            if ek in banned_edges or v in banned_nodes or v in nodes:
                continue
            ec = float(d["risk_cost"])
            next_nodes = nodes + [v]
            next_techs = techs + [str(d["technique_id"])]
            next_cost = exact_cost + ec
            tie += 1
            heapq.heappush(
                heap,
                (round(next_cost, 12), steps + 1, tuple(next_nodes), tuple(next_techs),
                 tie, next_cost, v, next_nodes, edges + [ek], next_techs,
                 names + [str(d["technique_name"])], costs + [ec]),
            )
    return None

def _prefix_sig(p: PathResult, edge_count: int):
    return (tuple(p.nodes[:edge_count+1]), tuple(p.techniques[:edge_count]))

def ssc_yen_fixed(G: nx.MultiDiGraph, source: str, target: str, K: int):
    if K <= 0: return [], {"shortest_path_calls":0,"candidates_inserted":0,"max_candidate_queue":0}
    stats = {"shortest_path_calls":0,"candidates_inserted":0,"max_candidate_queue":0}
    first = _best_path(G,source,target,stats=stats)
    if first is None: return [], stats
    A=[first]; accepted={first.signature()}; B=[]; cand=set(); tie=0
    while len(A) < K:
        current=A[-1]
        for i in range(len(current.nodes)-1):
            spur_node=current.nodes[i]
            root=PathResult(
                current.nodes[:i+1], current.edges[:i], current.techniques[:i],
                current.technique_names[:i], current.edge_costs[:i],
                sum(current.edge_costs[:i])
            )
            banned_edges=set()
            psig=_prefix_sig(current,i)
            for old in A:
                if len(old.nodes)>i and _prefix_sig(old,i)==psig and i < len(old.edges):
                    banned_edges.add(old.edges[i])
            spur=_best_path(G,spur_node,target,set(root.nodes[:-1]),banned_edges,stats)
            if spur is None: continue
            p=PathResult(root.nodes[:-1]+spur.nodes,root.edges+spur.edges,
                         root.techniques+spur.techniques,
                         root.technique_names+spur.technique_names,
                         root.edge_costs+spur.edge_costs,root.cost+spur.cost)
            sig=p.signature()
            if sig in accepted or sig in cand: continue
            tie+=1
            heapq.heappush(B,(path_priority_key(p),tie,p)); cand.add(sig)
            stats["candidates_inserted"] += 1
            stats["max_candidate_queue"] = max(stats["max_candidate_queue"],len(B))
        while B:
            _,_,nxt=heapq.heappop(B); cand.discard(nxt.signature())
            if nxt.signature() not in accepted:
                A.append(nxt); accepted.add(nxt.signature()); break
        else:
            break
    return A, stats

def ssc_yen(G: nx.MultiDiGraph, source: str, target_object: str, target_state: str, K: int):
    # The manuscript defines a kill chain with m >= 1 attack techniques.
    # If the source already satisfies the target condition, do not emit a
    # zero-step "path" as a kill chain.
    if source in G and is_target_node(source, target_object, target_state):
        return [], {"shortest_path_calls":0,"candidates_inserted":0,"max_candidate_queue":0}
    H=prepare_query_graph(G,target_object,target_state)
    paths,stats=ssc_yen_fixed(H,source,GOAL_NODE,K)
    return [strip_goal(p) for p in paths],stats

# ---------------------------------------------------------------------------
# Exhaustive oracle and baselines for the small 4.3 graph
# ---------------------------------------------------------------------------

def exhaustive_semantic_paths(G: nx.MultiDiGraph, source: str, target_object: str, target_state: str,
                              max_node_paths: int=200000) -> List[PathResult]:
    if source in G and is_target_node(source, target_object, target_state):
        return []
    H=prepare_query_graph(G,target_object,target_state)
    D=nx.DiGraph(H)
    out=[]; count=0
    for nodes in nx.all_simple_paths(D,source,GOAL_NODE):
        count += 1
        if count > max_node_paths: raise RuntimeError("Oracle node-path limit exceeded")
        choices=[]
        for u,v in zip(nodes[:-1],nodes[1:]):
            choices.append([(u,v,str(k),d) for k,d in H[u][v].items()])
        for combo in product(*choices):
            edges=[]; techs=[]; names=[]; costs=[]
            for u,v,k,d in combo:
                edges.append((u,v,k)); techs.append(str(d["technique_id"]))
                names.append(str(d["technique_name"])); costs.append(float(d["risk_cost"]))
            out.append(strip_goal(PathResult(nodes.copy(),edges,techs,names,costs,sum(costs))))
    unique={p.signature():p for p in out}
    vals=list(unique.values())
    vals.sort(key=path_priority_key)
    return vals

def collapse_parallel_graph(G: nx.MultiDiGraph) -> nx.MultiDiGraph:
    H=nx.MultiDiGraph()
    for n,d in G.nodes(data=True): H.add_node(n,**d)
    for u,v in G.edges():
        if H.has_edge(u,v): continue
        candidates=[]
        for k,d in G[u][v].items():
            candidates.append((float(d["risk_cost"]),str(d["technique_id"]),str(k),d))
        _,_,k,d=min(candidates,key=lambda x:(x[0],x[1],x[2]))
        H.add_edge(u,v,key=k,**d)
    return H

def edge_expanded_graph(G: nx.MultiDiGraph):
    """Return a simple directed graph and mapping from auxiliary nodes to original edge data."""
    H=nx.DiGraph()
    for n,d in G.nodes(data=True): H.add_node(n,kind="state",**d)
    mapping={}
    idx=0
    for u,v,k,d in G.edges(keys=True,data=True):
        idx+=1; aux=f"__E{idx}__"
        mapping[aux]=(u,v,str(k),d)
        H.add_node(aux,kind="edge")
        H.add_edge(u,aux,weight=float(d["risk_cost"]))
        H.add_edge(aux,v,weight=0.0)
    return H,mapping

def edge_expanded_topk(G: nx.MultiDiGraph, source: str, target_object: str, target_state: str, K: int):
    # Add goal edges before expanding so all semantic target nodes map to one target.
    Q=prepare_query_graph(G,target_object,target_state)
    H,mapping=edge_expanded_graph(Q)
    if source not in H or GOAL_NODE not in H: return []
    gen=nx.shortest_simple_paths(H,source,GOAL_NODE,weight="weight")
    results=[]
    seen=set()
    cutoff_cost=None
    for path in gen:
        edges=[]; techs=[]; names=[]; costs=[]; nodes=[source]
        for n in path:
            if n in mapping:
                u,v,k,d=mapping[n]
                if str(d["technique_id"]) == GOAL_TECH: continue
                edges.append((u,v,k)); techs.append(str(d["technique_id"]))
                names.append(str(d["technique_name"])); costs.append(float(d["risk_cost"]))
                if v != GOAL_NODE: nodes.append(v)
        p=PathResult(nodes,edges,techs,names,costs,sum(costs))
        cost_key=round(float(p.cost),12)
        if cutoff_cost is not None and cost_key>cutoff_cost:
            break
        if p.signature() not in seen:
            results.append(p); seen.add(p.signature())
        if len(results)>=K and cutoff_cost is None:
            provisional=sorted(results,key=path_priority_key)
            cutoff_cost=round(float(provisional[min(K,len(provisional))-1].cost),12)
    results.sort(key=path_priority_key)
    return results[:K], H.number_of_nodes(), H.number_of_edges()

# ---------------------------------------------------------------------------
# Validation/output helpers
# ---------------------------------------------------------------------------

def validate_path(G: nx.MultiDiGraph, p: PathResult, source: str, target_object: str, target_state: str):
    edge_ok=True
    for (u,v,k),tid in zip(p.edges,p.techniques):
        if not G.has_edge(u,v,k): edge_ok=False; break
        if str(G[u][v][k]["technique_id"]) != tid: edge_ok=False; break

    simple=len(p.nodes)==len(set(p.nodes))
    start_ok=bool(p.nodes) and p.nodes[0]==source

    end_ok=False
    early_target=False
    if p.nodes:
        end_ok=is_target_node(p.nodes[-1], target_object, target_state)
        early_target=any(
            is_target_node(n, target_object, target_state)
            for n in p.nodes[:-1]
        )

    cost2=sum(float(G[u][v][k]["risk_cost"]) for u,v,k in p.edges)
    return {
        "scene_edges_valid":edge_ok,
        "acyclic":simple,
        "source_valid":start_ok,
        "target_terminated":bool(end_ok and not early_target),
        "no_post_target_extension":not early_target,
        "cost_consistent":abs(cost2-p.cost)<1e-9,
    }

def write_csv(path: Path, rows: Iterable[dict], fields: Sequence[str]):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(fields)); w.writeheader(); w.writerows(rows)

def path_priority_key(p: PathResult):
    """Complete deterministic key: cost, steps, state-node sequence, techniques."""
    return (round(float(p.cost), 12), int(p.steps), tuple(p.nodes), tuple(p.techniques))


def path_priority_class(p: PathResult):
    """Primary and secondary ranking criteria used for boundary-tie audits."""
    return (round(float(p.cost), 12), int(p.steps))


def audit_topk_with_ties(paths: Sequence[PathResult], oracle: Sequence[PathResult], K: int) -> dict:
    """Tie-aware Top-K correctness audit.

    The manuscript states that paths with equal total cost and equal step count
    have no further relative priority. Therefore, if K cuts through a tie group,
    there is no unique semantic Oracle Top-K set. This audit requires all paths
    strictly better than the K-th priority boundary and allows any member of the
    boundary tie group to fill the remaining slots.
    """
    if K <= 0 or not oracle:
        return {
            "priority_valid_topK": len(paths) == 0,
            "strict_better_required": 0,
            "strict_better_recovered": 0,
            "cutoff_tie_group_size": 0,
            "cutoff_cost": "",
            "cutoff_steps": "",
        }
    kk=min(K,len(oracle))
    cutoff=path_priority_class(oracle[kk-1])
    strict=[p for p in oracle if path_priority_class(p) < cutoff]
    tie=[p for p in oracle if path_priority_class(p) == cutoff]
    strict_sigs={p.signature() for p in strict}
    got=list(paths[:kk]); got_sigs={p.signature() for p in got}
    valid=(
        len(got) == kk
        and strict_sigs.issubset(got_sigs)
        and all(path_priority_class(p) <= cutoff for p in got)
        and len(got_sigs) == len(got)
    )
    return {
        "priority_valid_topK": valid,
        "strict_better_required": len(strict_sigs),
        "strict_better_recovered": len(strict_sigs & got_sigs),
        "cutoff_tie_group_size": len(tie),
        "cutoff_cost": cutoff[0],
        "cutoff_steps": cutoff[1],
    }


def path_row(rank: int, p: PathResult):
    return {
        "rank":rank,
        "cost":round(p.cost,6),
        "steps":p.steps,
        "state_node_sequence":" -> ".join(p.nodes),
        "technique_sequence":" -> ".join(p.techniques),
        "technique_name_sequence":" -> ".join(p.technique_names),
        "semantic_signature":repr(p.signature()),
    }


# ---------------------------------------------------------------------------
# Ablation variants for Section 4.3
# ---------------------------------------------------------------------------

def _node_prefix_sig(p: PathResult, edge_count: int):
    """Node-only root prefix used by an ablation variant."""
    return tuple(p.nodes[:edge_count+1])

def _path_sig_by_mode(p: PathResult, signature_mode: str):
    if signature_mode == "semantic":
        return p.signature()
    if signature_mode == "node_only":
        return tuple(p.nodes)
    raise ValueError(f"Unknown signature_mode={signature_mode}")

def ssc_yen_variant_fixed(
    G: nx.MultiDiGraph,
    source: str,
    target: str,
    K: int,
    prefix_mode: str = "semantic",
    edge_ban_mode: str = "exact",
    signature_mode: str = "semantic",
):
    """
    Ablation-capable SSC-Yen.

    prefix_mode:
      - semantic: root prefix is compared by node sequence + technique sequence.
      - node_only: root prefix is compared only by state-node sequence.

    edge_ban_mode:
      - exact: ban only the concrete transition edge used after the matching root.
      - all_parallel: ban every parallel edge between the same two state nodes.

    signature_mode:
      - semantic: deduplicate by (state-node sequence, technique sequence).
      - node_only: deduplicate by state-node sequence only.

    The full SSC-Yen configuration is semantic/exact/semantic.
    """
    if K <= 0:
        return [], {"shortest_path_calls":0,"candidates_inserted":0,"max_candidate_queue":0}

    stats = {"shortest_path_calls":0,"candidates_inserted":0,"max_candidate_queue":0}
    first = _best_path(G, source, target, stats=stats)
    if first is None:
        return [], stats

    A = [first]
    accepted = {_path_sig_by_mode(first, signature_mode)}
    B = []
    cand = set()
    tie = 0

    while len(A) < K:
        current = A[-1]
        for i in range(len(current.nodes)-1):
            spur_node = current.nodes[i]
            root = PathResult(
                current.nodes[:i+1], current.edges[:i], current.techniques[:i],
                current.technique_names[:i], current.edge_costs[:i],
                sum(current.edge_costs[:i])
            )

            banned_edges = set()
            current_prefix = (
                _prefix_sig(current, i) if prefix_mode == "semantic"
                else _node_prefix_sig(current, i)
            )

            for old in A:
                if len(old.nodes) <= i or i >= len(old.edges):
                    continue
                old_prefix = (
                    _prefix_sig(old, i) if prefix_mode == "semantic"
                    else _node_prefix_sig(old, i)
                )
                if old_prefix != current_prefix:
                    continue

                if edge_ban_mode == "exact":
                    banned_edges.add(old.edges[i])
                elif edge_ban_mode == "all_parallel":
                    u, v, _ = old.edges[i]
                    if G.has_edge(u, v):
                        for kk in G[u][v].keys():
                            banned_edges.add((u, v, str(kk)))
                else:
                    raise ValueError(f"Unknown edge_ban_mode={edge_ban_mode}")

            spur = _best_path(
                G, spur_node, target,
                set(root.nodes[:-1]), banned_edges, stats
            )
            if spur is None:
                continue

            p = PathResult(
                root.nodes[:-1] + spur.nodes,
                root.edges + spur.edges,
                root.techniques + spur.techniques,
                root.technique_names + spur.technique_names,
                root.edge_costs + spur.edge_costs,
                root.cost + spur.cost
            )
            sig = _path_sig_by_mode(p, signature_mode)
            if sig in accepted or sig in cand:
                continue

            tie += 1
            heapq.heappush(B, (path_priority_key(p), tie, p))
            cand.add(sig)
            stats["candidates_inserted"] += 1
            stats["max_candidate_queue"] = max(stats["max_candidate_queue"], len(B))

        while B:
            _, _, nxt = heapq.heappop(B)
            cand.discard(_path_sig_by_mode(nxt, signature_mode))
            sig = _path_sig_by_mode(nxt, signature_mode)
            if sig not in accepted:
                A.append(nxt)
                accepted.add(sig)
                break
        else:
            break
    return A, stats


def ssc_yen_variant(
    G: nx.MultiDiGraph,
    source: str,
    target_object: str,
    target_state: str,
    K: int,
    prefix_mode: str = "semantic",
    edge_ban_mode: str = "exact",
    signature_mode: str = "semantic",
):
    H = prepare_query_graph(G, target_object, target_state)
    paths, stats = ssc_yen_variant_fixed(
        H, source, GOAL_NODE, K,
        prefix_mode=prefix_mode,
        edge_ban_mode=edge_ban_mode,
        signature_mode=signature_mode,
    )
    return [strip_goal(p) for p in paths], stats


def direct_multigraph_yen_fixed(
    G: nx.MultiDiGraph, source: str, target: str, K: int
):
    """Generic Yen-style enumeration over exact directed multigraph edges.

    A path is identified by its state-node sequence and exact transition-edge
    sequence. Root-prefix matching uses the same edge identities, so parallel
    transitions are retained without relying on SSC-Yen's technique-prefix
    adaptation. This provides an edge-aware multigraph baseline.
    """
    if K <= 0:
        return [], {"shortest_path_calls": 0, "candidates_inserted": 0,
                    "max_candidate_queue": 0}
    stats = {"shortest_path_calls": 0, "candidates_inserted": 0,
             "max_candidate_queue": 0}
    first = _best_path(G, source, target, stats=stats)
    if first is None:
        return [], stats

    edge_signature = lambda p: (tuple(p.nodes), tuple(p.edges))
    accepted_paths = [first]
    accepted = {edge_signature(first)}
    candidates = []
    candidate_signatures = set()
    tie = 0

    while len(accepted_paths) < K:
        current = accepted_paths[-1]
        for i in range(len(current.nodes) - 1):
            spur_node = current.nodes[i]
            root_nodes = current.nodes[:i + 1]
            root_edges = current.edges[:i]
            banned_edges = set()
            for old in accepted_paths:
                if len(old.edges) > i and tuple(old.nodes[:i + 1]) == tuple(root_nodes) \
                        and tuple(old.edges[:i]) == tuple(root_edges):
                    banned_edges.add(old.edges[i])
            spur = _best_path(G, spur_node, target, set(root_nodes[:-1]),
                              banned_edges, stats)
            if spur is None:
                continue
            path = PathResult(
                root_nodes[:-1] + spur.nodes,
                root_edges + spur.edges,
                current.techniques[:i] + spur.techniques,
                current.technique_names[:i] + spur.technique_names,
                current.edge_costs[:i] + spur.edge_costs,
                sum(current.edge_costs[:i]) + spur.cost,
            )
            sig = edge_signature(path)
            if sig in accepted or sig in candidate_signatures:
                continue
            tie += 1
            heapq.heappush(candidates, (path_priority_key(path), tie, path))
            candidate_signatures.add(sig)
            stats["candidates_inserted"] += 1
            stats["max_candidate_queue"] = max(stats["max_candidate_queue"],
                                                 len(candidates))
        while candidates:
            _, _, next_path = heapq.heappop(candidates)
            sig = edge_signature(next_path)
            candidate_signatures.discard(sig)
            if sig not in accepted:
                accepted_paths.append(next_path)
                accepted.add(sig)
                break
        else:
            break
    return accepted_paths, stats


def direct_multigraph_yen(
    G: nx.MultiDiGraph, source: str, target_object: str,
    target_state: str, K: int
):
    """Run the edge-aware multigraph baseline on a prepared query graph."""
    H = prepare_query_graph(G, target_object, target_state)
    paths, stats = direct_multigraph_yen_fixed(H, source, GOAL_NODE, K)
    return [strip_goal(p) for p in paths], stats
