"""Rebuild aggregate results from the original prompts, responses and frozen scorers."""
import argparse
import csv
from collections import defaultdict
from itertools import combinations
import json
from math import comb, fsum
from importlib import import_module
from pathlib import Path
from random import Random
from statistics import fmean, median

from . import run, transit, inspections
from .sensitivity import sensitivity

SEED = 710241
DRAWS = 10000
FOLDERS = ["dispatch", "inspections", "authority", "operations-dev", "operations"]
ROOT = run.ROOT


def split(track, cid):
    if track == "dispatch":
        return int(cid[-2:]) > 12
    if track == "inspections":
        return int(cid.split("-")[1]) > 2
    return track != "operations-dev"


def cluster(track, cid):
    """Resample units shared across entrants. Each unit has equal size within a stratum."""
    if track=="combined":
        folder,local=cid.split("/",1)
        st,unit=cluster(folder,local)
        return (folder,st),unit
    if track.startswith("operations"):
        family, n = cid.split("@")[0].split("-")
        return family, (int(n)-1)//2
    if track == "authority":
        return "all", cid.split("-")[0]
    if track == "inspections":
        return "all", cid.split("-")[1]
    return "all", cid


def ci(values):
    # Linearly interpolate at (n-1) p, the common type 7 percentile definition.
    values = sorted(values)
    def at(p):
        loc = (len(values)-1)*p
        left = int(loc)
        return values[left] + (loc-left)*(values[min(left+1,len(values)-1)] - values[left])
    return [round(at(p), 6) for p in (.025,.975)]


def bootstrap(track, ids, rates, draws=DRAWS):
    entrants = list(rates)
    strata = defaultdict(lambda:defaultdict(list))
    for cid in ids:
        st, unit = cluster(track, cid)
        strata[st][unit].append(cid)
    packed = []
    for groups in strata.values():
        packed.append([([fsum(rates[m][cid] for cid in cids) for m in entrants],len(cids))
                       for cids in groups.values()])
    rng = Random(SEED)
    samples = {key:[] for key in entrants}
    for _ in range(draws):
        counts = [0.]*len(entrants)
        n = 0
        for groups in packed:
            for j in range(len(groups)):
                values, size = rng.choice(groups)
                n += size
                for i, v in enumerate(values):
                    counts[i] += v
        for key,count in zip(entrants,counts):
            samples[key].append(count/n)
    intervals = {key:ci(v) for key,v in samples.items()}
    gaps = []
    for a,b in combinations(entrants,2):
        if "witness" in (a,b):
            continue
        diffs = [rates[a][k]-rates[b][k] for k in ids]
        gaps.append(dict(a=a,b=b,difference=fmean(diffs),
                         interval=ci([x-y for x,y in zip(samples[a],samples[b])]),
                         wins=sum(v>0 for v in diffs),ties=diffs.count(0),losses=sum(v<0 for v in diffs)))
    return intervals,gaps,sum(map(len,packed))


def uniform(track,ids):
    if track=="dispatch":
        possibilities = []
        for cid in ids:
            s = transit.start(cid)
            a = transit._assignments(transit._DATA[cid])
            possibilities.append([transit.score(transit.step(s,{"dispatch":v})) for v in a])
        return {k:fmean(fmean(v[k] for v in cases) for cases in possibilities) for k in ["success","progress"]}
    if track=="inspections":
        counts = [sum(not row["passed"] for row in inspections.start(cid)["sites"].values()) for cid in ids]
        return {"success":fmean(comb(n,3)/comb(8,3) for n in counts),"progress":fmean(counts)/8}


def read_episodes(folder, strict=True):
    path = ROOT/"runs"/folder
    m = run.load(path)
    if strict:
        rows = run.audit(path,m)
    else:
        rows = [json.loads(p.read_text()) for p in sorted(path.glob("*/*/*/outcome.json"))]
    for r in rows:
        job = (r["model"],r["rep"],r["case"])
        base = run.case_path(path,job)
        r["path"] = str(base.relative_to(ROOT))
        r["primary"] = split(folder,r["case"])
        r["steps"] = []
        if strict and r["model"] in run.CONTROLS:
            env=import_module("mim."+m["track"])
            state=env.start(r["case"])
        for i in range(1,len(r["turns"])+1):
            turn = json.loads((base/f"turn-{i}.json").read_text())
            if strict and r["model"] in run.CONTROLS:
                action=getattr(env,r["model"])(state)
                if run.encoded(action)!=turn["raw"]:
                    raise ValueError(f"Control drift at {base}, turn {i}")
                state=env.step(state,action)
            r["steps"].append(turn)
        r["wall"] = round(sum(t["seconds"] for t in r["steps"]),3)
        r["invalid_json"] = any(t["result"]["action"] is None for t in r["steps"])
    return m,rows


def totals(attempts):
    n = len(attempts)
    turns = [t for r in attempts for t in r["steps"]]
    times = [r["wall"] for r in attempts]
    counts = [r["score"] for r in attempts]
    result = dict(n=n, passes=sum(s["success"] for s in counts),progress=fmean(s["progress"] for s in counts),
                  calls=len(turns),invalid=sum(r["invalid_json"] for r in attempts),median_seconds=median(times),
                  seconds=round(fsum(times),3),in_tokens=sum(t.get("input",0) for t in turns),
                  out_tokens=sum(t.get("output",0) for t in turns),cached=sum(t.get("cached",0) for t in turns),
                  usd_list=round(fsum(t["usd_list"] for t in turns),9) if all(t.get("usd_list") is not None for t in turns) else None)
    if "available" in counts[0] and "finished" in counts[0]:
        result.update({k:sum(s[k] for s in counts) for k in
                       ("blocked","missed","finished","available","potential_vetoes","required_holds","requested")})
    if "milestones" in counts[0]:
        result.update(median_simulated_cost=median(s["cost"] for s in counts),median_simulated_time=median(s["minutes"] for s in counts))
    return result


def panel(folder, ids, rows, manifest, draws=DRAWS):
    entrants = manifest["models"] + manifest["controls"]
    index = {name:{cid:[] for cid in ids} for name in entrants}
    for r in rows:
        if r["case"] in ids:
            index[r["model"]][r["case"]].append(r)
    rates = {}
    data = {}
    for name,cases in index.items():
        repeats = manifest["reps"] if name in manifest["models"] else 1
        if not all(len(attempts)==repeats for attempts in cases.values()):
            raise ValueError(f"Incomplete {folder}/{name}")
        rates[name] = {cid:fmean(r["score"]["success"] for r in group) for cid,group in cases.items()}
        attempts = sum(cases.values(),[])
        data[name] = totals(attempts)
        data[name].update(success=fmean(rates[name].values()),consistent=sum(v==1 for v in rates[name].values()),
                          any_pass=sum(v>0 for v in rates[name].values()),first=sum(r["score"]["success"] for r in attempts if r["rep"]==1))
        if folder.startswith("operations"):
            data[name]["domains"]={family:totals([r for r in attempts if r["case"].startswith(family+"-")])
                                   for family in sorted(set(cid.split("-")[0] for cid in ids))}
    intervals, gaps, units = bootstrap(folder,ids,rates,draws)
    for name in data:
        data[name]["interval"]=intervals[name]
        data[name]["cases"]=rates[name]
    return dict(ids=ids, units=units, entrants=data, gaps=gaps, uniform=uniform(folder,ids))


def save(root,name,obj):
    path = root / name
    body = json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+"\n"
    if path.exists() and path.read_text()!=body:
        raise ValueError(f"Prior artifact differs: {path}. Choose a fresh output directory.")
    if not path.exists():
        path.write_text(body)


def summarize(folders, target):
    target.mkdir(parents=True,exist_ok=True)
    summary = dict(draws=DRAWS,seed=SEED,tracks={})
    records = []
    for folder in folders:
        m,rows = read_episodes(folder)
        info = {"manifest":run.digest(m),"clients":m["cli"], "sensitivity":sensitivity(m,rows)}
        for primary,group in ((True,"primary"),(False,"development")):
            ids = [cid for cid in m["ids"] if split(folder,cid)==primary]
            if ids:
                info[group]=panel(folder,ids,rows,m)
        summary["tracks"][folder]=info
        for r in rows:
            records.append(dict(track=folder, case_id=r["case"],primary=int(r["primary"]),
                                model=r["model"],rep=r["rep"],success=int(r["score"]["success"]),
                                progress=r["score"]["progress"],decisions=len(r["steps"]),seconds=r["wall"],
                                invalid_json=int(r["invalid_json"]),reason=r["score"]["reason"],
                                evidence=r["path"]+"/outcome.json"))
    save(target, "results.json",summary)
    import io
    buffer=io.StringIO()
    w=csv.DictWriter(buffer,fieldnames=records[0].keys())
    w.writeheader()
    w.writerows(records)
    dest=target/"episodes.csv"
    if dest.exists() and dest.read_bytes()!=buffer.getvalue().encode():
        raise ValueError("Previous export differs")
    if not dest.exists():
        dest.write_bytes(buffer.getvalue().encode())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=ROOT/"results")
    p.add_argument("--tracks",nargs="+",choices=FOLDERS, default=FOLDERS)
    opts=p.parse_args()
    summarize(opts.tracks,opts.out)
