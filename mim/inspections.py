"""Manhattan reinspection triage using NYC records, one decision per roster."""
import json
from pathlib import Path

ROSTERS=json.loads((Path(__file__).resolve().parents[1]/"data/inspections/rosters.json").read_text())


def cases():
    return list(ROSTERS)


def start(case_id):
    return {"case":case_id, **ROSTERS[case_id]}


def observe(state):
    lines=[
        "Manhattan | Rodent inspection follow-up. Pick exactly THREE properties for extra attention.",
        "Eight properties recently failed an initial inspection. Every property has a later city compliance check.",
        "Find three that will NOT pass their first follow-up, for ANY reason. Best result is three hits.",
        "You are predicting recorded city outcomes. You cannot change them. No address or personal data is available.",
        "The table shows each initial finding and its age, plus other approved inspections in the preceding 730 days.",
        "I = initial, C = compliance, F = did not pass, P = passed. 0/0 means no history of this kind.",
        "Site | initial finding (city label) | age | past I failed/total | past C failed/total | last four other inspections, oldest first"]
    for site,d in state["sites"].items():
        past = ["%s/%s"%tuple(d["summary"][k]) for k in ("Initial","Compliance")]
        lines.append(" | ".join([site,d["label"],str(d["seen"])+"d",*past,", ".join(d["recent"]) or "none"]))
    lines.append('Return {"visit":["A","B","C"]} replacing the examples with three distinct site letters.')
    return "\n".join(lines)


def score(state):
    return state.get("score",dict(success=False, done=False, progress=0, reason="Awaiting selection", minutes=0, cost=0))


def step(state,response):
    if "score" in state:
        raise ValueError("Inspection list closed")
    choice = response.get("visit") if type(response) is dict and set(response)=={"visit"} else None
    valid = (type(choice) is list and len(choice)==3 and all(type(k) is str and k in state["sites"] for k in choice)
             and len(set(choice))==3)
    failed=[k for k,v in state["sites"].items() if not v["passed"]]
    hits=sum(k in failed for k in choice) if valid else 0
    result=dict(success=hits==3, done=True, progress=hits/3, hits=hits, available=len(failed), valid=valid,
                reason=f"{hits}/3 later failed follow-up" if valid else "Invalid selection", minutes=0, cost=0)
    return {**state, "score":result}


def baseline(state):
    def weight(site):
        (n,j),(m,k) = [state["sites"][site]["summary"][kind] for kind in ("Initial","Compliance")]
        return (1+n+m)/(2+j+k)
    return {"visit":sorted(state["sites"],key=weight,reverse=True)[:3]}


def witness(state):
    return {"visit":sorted(state["sites"],key=lambda k:state["sites"][k]["passed"])[:3]}


if __name__=="__main__":
    from . import run
    run.TRACKS += ("inspections",)
    run.main()
