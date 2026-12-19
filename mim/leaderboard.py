"""The released, repeatable MIM score. Use matched primary panels only."""
import argparse
import csv
from io import StringIO
from statistics import fmean

from . import run, bench, analysis, rat_labels
from .sensitivity import sensitivity

ROOT = run.ROOT
PRIMARY = list(run.MODELS)
EXTRA = ["gpt-6.2-astra", "gpt-6.2-sol", "claude-sonnet-5-5"]
DISPLAY = dict(zip(PRIMARY+EXTRA,["GPT-6.3 Astra","Claude Fable 5.2","Claude Opus 5.5",
                                  "GPT-6.2 Astra","GPT-6.2 Sol","Claude Sonnet 5.5"]))
REFERENCES=["baseline","witness"]
# Secondary comparison. The historical witnesses see outcomes and are ineligible.
SPECIALIST={"operations":"witness", "authority":"witness",
            "dispatch":"baseline", "inspections":"baseline"}


def assemble(folder,groups):
    manifest,rows=analysis.read_episodes(folder)
    ids=[c for c in manifest["ids"] if analysis.split(folder,c)]
    keep=[r for r in rows if r["primary"]]
    models=manifest["models"].copy()
    for group in groups:
        current=bench.checked(ROOT/"runs"/group,folder)
        if set(models).intersection(current["models"]) or current["ids"]!=ids:
            raise ValueError("Duplicate entrant or unmatched cases")
        models.extend(current["models"])
        _,extra=analysis.read_episodes(group+"/"+folder)
        for r in extra:
            if r["model"] in current["models"]:
                r["primary"]=True
                keep.append(r)
    m={**manifest, "models":models}
    return m,ids,keep


def combined(tracks,models):
    if "specialist" in models:
        raise ValueError("Reserved control name. Supply another leaderboard ID.")
    entrants=models+REFERENCES
    rates={k:{} for k in entrants}
    overall={}
    for key in entrants:
        parts={t:tracks[t]["entrants"][key] for t in tracks}
        for t,p in parts.items():
            rates[key].update({t+"/"+c:v for c,v in p["cases"].items()})
        n=sum(p["n"] for p in parts.values())
        passes=sum(p["passes"] for p in parts.values())
        if len(rates[key])!=110 or n!=(330 if key in models else 110):
            raise ValueError("Cannot score an incomplete panel")
        overall[key]=dict(n=n,passes=passes,success=passes/n,balanced=fmean(p["success"] for p in parts.values()),
                          tracks={t:p["passes"] for t,p in parts.items()},
                          invalid=sum(p["invalid"] for p in parts.values()),consistent=sum(p["consistent"] for p in parts.values()),
                          first=sum(p["first"] for p in parts.values()),any_pass=sum(p["any_pass"] for p in parts.values()),
                          calls=sum(p["calls"] for p in parts.values()),
                          input_tokens=sum(p["in_tokens"] for p in parts.values()),
                          output_tokens=sum(p["out_tokens"] for p in parts.values()),
                          cached=sum(p["cached"] for p in parts.values()),
                          seconds=round(sum(p["seconds"] for p in parts.values()),3),
                          list_usd=round(sum(p["usd_list"] for p in parts.values()),4)
                          if all(p["usd_list"] is not None for p in parts.values()) else None)
    rates["specialist"]={t+"/"+c:v for t,ref in SPECIALIST.items()
                         for c,v in tracks[t]["entrants"][ref]["cases"].items()}
    intervals,gaps,units=analysis.bootstrap("combined",list(rates[models[0]]),rates)
    for k,v in overall.items():
        v["interval"]=intervals[k]
    scores=rates["specialist"]
    comparison=dict(policy=SPECIALIST, n=len(scores), passes=int(sum(scores.values())),
                    interval=intervals["specialist"],
                    gaps=[g for g in gaps if g["b"]=="specialist" and g["a"] in models])
    return dict(entrants=overall,gaps=[g for g in gaps if g["b"]!="specialist"],
                units=units,specialist=comparison)


def compute(groups):
    panels={}
    estimates={}
    clients={}
    records=[]
    models=None
    for folder in bench.TRACKS:
        manifest,ids,rows=assemble(folder,groups)
        if models is not None and manifest["models"]!=models:
            raise ValueError("Inconsistent entrants across tracks")
        models=manifest["models"]
        panels[folder]=analysis.panel(folder,ids,rows,manifest)
        estimates[folder]=sensitivity(manifest,rows)
        if folder=="inspections":
            panels[folder]["findings"]=rat_labels.decompose(ids,rows)
        for group in ["",*groups]:
            meta=run.load(ROOT/"runs"/group/folder)
            for m,ver in meta["cli"].items():
                if clients.setdefault(m,ver)!=ver:
                    raise ValueError("Client changed across tracks")
        for r in rows:
            s=r["score"]
            records.append(dict(track=folder,case_id=r["case"],model=r["model"],trial=r["rep"],
                                pass_flag=int(s["success"]),progress=round(s["progress"],8),
                                calls=len(r["steps"]),seconds=r["wall"],invalid_json=int(r["invalid_json"]),
                                evidence=r["path"]+"/outcome.json"))
    board=combined(panels,models)
    board.update(tracks=panels,sensitivity=estimates,clients=clients,models={k:DISPLAY.get(k,k) for k in models},
                 groups=groups,version="0.1",bootstrap_seed=analysis.SEED,bootstrap_draws=analysis.DRAWS)
    return board,records


def csv_bytes(items):
    buf=StringIO()
    w=csv.DictWriter(buf,fieldnames=list(items[0]))
    w.writeheader()
    w.writerows(items)
    return buf.getvalue().encode()


def emit(target,groups):
    target.mkdir(parents=True,exist_ok=True)
    board,rows=compute(groups)
    analysis.save(target,"scores.json",board)
    summary=[]
    for k,v in board["entrants"].items():
        entry={"model":k,"passes":v["passes"],"trials":v["n"],"percent":round(v["success"]*100,3),
               "low":round(100*v["interval"][0],3),"high":round(100*v["interval"][1],3),
               "all_three":v["consistent"] if k in board["models"] else None,**v["tracks"]}
        print(entry,flush=True)
        summary.append(entry)
    for name,items in [("leaderboard.csv",summary),("scored-trials.csv",rows)]:
        dest=target/name
        body=csv_bytes(items)
        if dest.exists():
            if body!=dest.read_bytes():
                raise ValueError(f"Release mismatch: {name}")
        else:
            dest.write_bytes(body)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--groups",nargs="*",default=["december"])
    p.add_argument("--out",type=run.Path,default=ROOT/"results")
    a=p.parse_args()
    emit(a.out,a.groups)
