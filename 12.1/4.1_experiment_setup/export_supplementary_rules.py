#!/usr/bin/env python3
from pathlib import Path
import csv
import chapter4_common as c
HERE=Path(__file__).resolve().parent
SPARTA=HERE/"data"/"SPARTA_DATA.txt"
CONDITIONAL_EFFECTS = {
    "EX-0001": "Conditional CONTROL_CAPABILITY: replayed authentic traffic must satisfy the target's applicable link-geometry, time-tag, counter, or mode acceptance conditions. LINK_INJECTABLE alone is insufficient.",
    "EX-0001.01": "Conditional CONTROL_CAPABILITY: a previously accepted command PDU with valid timing, counter, and mode conditions is required. LINK_INJECTABLE alone is insufficient.",
    "IA-0007.02": "Conditional CONTROL_CAPABILITY: command transmission must come from a compromised, mission-owned ground system and use valid mission waveforms, framing, dictionaries, and scheduling. LINK_INJECTABLE alone is insufficient.",
    "EX-0014": "Conditional CONTROL_PROCESS_ABNORMAL: forged inputs must pass the target's sanity checks and be treated as trustworthy by onboard processing. LINK_INJECTABLE and LINK_PARAM_INFO alone are insufficient.",
}
out=HERE/"outputs"
out.mkdir(exist_ok=True)
metas={}
for crit in ["low","medium","high"]:
    ver,techs,n=c.load_sparta(SPARTA,crit)
    metas[crit]=techs
rows=[]
for r in c.RULES:
    encoded_constraints = [
        f"source type in {{{'|'.join(r.source_types)}}}",
        f"listed pre-states {{{'|'.join(sorted(r.pre_states))}}}",
        f"transition type {r.transition_type}",
        f"target type in {{{'|'.join(r.target_types)}}}",
    ]
    if r.relation_types:
        encoded_constraints.append(f"relation in {{{'|'.join(r.relation_types)}}}")
    if r.protocol:
        encoded_constraints.append(f"protocol {r.protocol}")
    condition = CONDITIONAL_EFFECTS.get(r.technique_id)
    if condition:
        effect_basis = (
            condition + " These successful-acceptance conditions are stated as modeling "
            "qualifications; they are not independently verified from operational telemetry "
            "or enforced as separate input states by the supplied code."
        )
    else:
        effect_basis = (
            f"The encoded effect is limited to the listed add-state(s) "
            f"{{{'|'.join(sorted(r.add_states))}}} when the listed constraints hold; no "
            "additional effect is inferred."
        )
    row={
      "rule_id":r.rule_id,"technique_id":r.technique_id,
      "technique_name":metas["medium"].get(r.technique_id,{}).get("name",""),
      "source_types":"|".join(r.source_types),"target_types":"|".join(r.target_types),
      "transition_type":r.transition_type,"pre_states":"|".join(sorted(r.pre_states)),
      "add_states":"|".join(sorted(r.add_states)),
      # Keep machine-readable state IDs unchanged and provide a separate
      # publication display field for conditional-effect footnote markers.
      "add_states_display":"|".join(sorted(r.add_states)) + (
          "*" if r.rule_id in {"R08","R09","R10"} else
          "†" if r.rule_id == "R11" else ""),
      "effect_footnote_marker":"*" if r.rule_id in {"R08","R09","R10"} else
                               "†" if r.rule_id == "R11" else "",
      "relation_types":"|".join(r.relation_types),"protocol":r.protocol,
      "NRS_low":metas["low"].get(r.technique_id,{}).get("nrs",""),
      "NRS_medium":metas["medium"].get(r.technique_id,{}).get("nrs",""),
      "NRS_high":metas["high"].get(r.technique_id,{}).get("nrs",""),
      "mapping_provenance":"Scenario rule curated from SPARTA technique semantics and the manuscript scene/state constraints",
      "encoded_execution_constraints":"; ".join(encoded_constraints),
      "effect_condition_validation_basis":effect_basis,
      "validation_scope":"Programmatically checked for consistency with the encoded pre-states, entity types, relationship/protocol filters, and state continuity; not empirically validated against operational satellite telemetry or command acknowledgements.",
    }
    rows.append(row)
fields=list(rows[0].keys())
with (out/"Supplementary_Table_S1_SPARTA_state_transition_rules.csv").open("w",newline="",encoding="utf-8-sig") as f:
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
state_rows=[]
for key,label in c.STATE_LABELS.items():
    if key in c.INFO_STATES: cat="transferable_information"
    elif key in c.IMPACT_STATES: cat="impact"
    else: cat="local_capability_or_access"
    state_rows.append({"state_id":key,"english_label":label,"category":cat})
with (out/"Supplementary_Table_S2_state_dictionary.csv").open("w",newline="",encoding="utf-8-sig") as f:
    w=csv.DictWriter(f,fieldnames=["state_id","english_label","category"]); w.writeheader(); w.writerows(state_rows)
rule_ids=[r["rule_id"] for r in rows]
expected=[f"R{i:02d}" for i in range(1,25)]
if len(rows) != 24 or rule_ids != expected:
    raise RuntimeError(f"Expected 24 consecutive rule IDs R01-R24; got {rule_ids}")
print(f"Exported {len(rows)} consecutive rules (R01-R24) and {len(state_rows)} states")
