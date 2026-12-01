#!/usr/bin/env python3
"""One-shot 512-LEO endpoint validation (not formal timing)."""
from pathlib import Path
import time
import chapter4_common as c
import exp_4_4 as e

here=Path(__file__).resolve().parent
sp=here/'data'/'SPARTA_DATA.txt'; tle=here/'data'/'starlink_leo_case.txt'
source=c.node_id('TTC',c.DEFAULT_INITIAL_STATES)
G=c.build_attack_state_graph(sp,tle,512,'medium')['graph']
rows=[]

H=c.prepare_any_leo_query_graph(G,'CONTROL_PROCESS_ABNORMAL')
a=c.query_active_region_stats(H,source)
r,_=e.time_ssc_prepared(H,source,10,1,0)
rows.append({'method':'SSC-Yen','N_LEO':512,'active_nodes':a['active_nodes'],'active_edges':a['active_edges'],'runtime_ms':r['runtime_search_median_ms']})

simple=c.collapse_parallel_graph(G)
Hs=c.prepare_any_leo_query_graph(simple,'CONTROL_PROCESS_ABNORMAL')
a=c.query_active_region_stats(Hs,source)
r,_=e.time_ssc_prepared(Hs,source,10,1,0)
rows.append({'method':'Simple-graph Yen','N_LEO':512,'active_nodes':a['active_nodes'],'active_edges':a['active_edges'],'runtime_ms':r['runtime_search_median_ms']})

Q=c.prepare_any_leo_query_graph(G,'CONTROL_PROCESS_ABNORMAL')
a=c.query_active_region_stats(Q,source)
Hx,m=c.edge_expanded_graph(Q)
r,_=e.time_edge_expanded_prepared(Hx,m,source,10,1,0)
rows.append({'method':'Edge-expanded Yen','N_LEO':512,'active_nodes':a['active_nodes'],'active_edges':a['active_edges'],'runtime_ms':r['runtime_search_median_ms']})

out=here/'outputs'/'4_4_2_512_endpoint_validation.csv'
c.write_csv(out,rows,['method','N_LEO','active_nodes','active_edges','runtime_ms'])
print(out)
for row in rows: print(row)
