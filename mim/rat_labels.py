"""Post hoc decomposition of the inspection score. Never used to choose properties."""
import csv
from collections import Counter
from math import comb

from . import inspections, run

RAT_LABELS={"Failed for Rat Act","Rat Activity"}
OTHER="Failed for Other R"


def decompose(ids, rows):
    with (run.ROOT/"data/inspections/audit.csv").open() as f:
        labels={r["public_ticket"]:r["finding"] for r in csv.DictReader(f) if r["type"]=="Compliance"}
    rosters={}
    counts=Counter()
    for cid in ids:
        sites=inspections.start(cid)["sites"]
        rosters[cid]={}
        for key,site in sites.items():
            finding=labels[site["followup"]]
            if finding not in RAT_LABELS|{OTHER,"Passed"} or (finding=="Passed")!=site["passed"]:
                raise ValueError(f"Unclassified or conflicting inspection label {cid}/{key}")
            rosters[cid][key]=finding
            counts[finding]+=1
    entrants={}
    for r in rows:
        if r["case"] not in rosters or r["model"]=="witness":
            continue
        e=entrants.setdefault(r["model"],dict(trials=0,invalid=0,rat=0,other=0,passed=0,all_rat=0))
        e["trials"]+=1
        if not r["score"]["valid"]:
            e["invalid"]+=1
            continue
        picks=r["steps"][0]["result"]["action"]["visit"]
        selected=[rosters[r["case"]][k] for k in picks]
        hits=sum(v in RAT_LABELS for v in selected)
        others=selected.count(OTHER)
        if hits+others!=r["score"]["hits"]:
            raise ValueError("Inspection decomposition drift")
        e["rat"]+=hits
        e["other"]+=others
        e["passed"]+=selected.count("Passed")
        e["all_rat"]+=int(hits==3)
    available=[sum(f in RAT_LABELS for f in sites.values()) for sites in rosters.values()]
    return dict(entrants=entrants,labels=dict(counts),rosters=rosters,
                uniform_picks=sum(available)/(8*len(ids)),
                uniform_all=sum(comb(n,3) for n in available)/(comb(8,3)*len(ids)),
                possible=sum(n>=3 for n in available))
