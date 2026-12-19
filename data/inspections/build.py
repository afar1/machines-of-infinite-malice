"""Construct anonymous rosters at the start of each 2025 month. Use outcomes only for grading."""
from collections import defaultdict
import csv
from datetime import date, timedelta
import gzip
from hashlib import sha256
import json
from pathlib import Path
import random

BASE = Path(__file__).resolve().parent


def day(stamp):
    month, d, year = map(int, stamp[:10].split("/"))
    return date(year, month, d)


def roster():
    archive = BASE/"manhattan.csv.gz"
    if sha256(gzip.decompress(archive.read_bytes())).hexdigest() != json.loads((BASE/"source.json").read_text())["filtered_sha256"]:
        raise ValueError("Archive changed")
    prior = defaultdict(list)
    jobs = defaultdict(list)
    with gzip.open(archive,"rt") as f:
        rows = csv.reader(f)
        next(rows)
        for kind, ticket, job, lot, when, result, approved in rows:
            if not (lot.isdigit() and len(lot)==10 and lot.startswith("1") and job and ticket and approved and result):
                continue
            event = (day(when), day(approved), ticket, kind, result)
            if event[1] < event[0]:
                continue
            if kind in ("Initial","Compliance"):
                prior[lot].append(event)
                jobs[lot,job].append(event)
    cases, used = {}, set()
    for month in range(1,11):
        t = date(2025,month,1)
        eligible = {}
        for (lot,job), records in sorted(jobs.items()):
            if lot in used or lot in eligible:
                continue
            starts = [x for x in records if x[3]=="Initial"]
            checks = [x for x in records if x[3]=="Compliance"]
            if len(starts)!=1 or not checks:
                continue
            a,b = starts[0],min(checks)
            if (not t-timedelta(days=30) <= a[0] <= a[1] < t or a[4]=="Passed"
                    or not t<=b[0]<t+timedelta(days=60)):
                continue
            history = sorted(x for x in prior[lot] if t-timedelta(days=730)<=x[0] and x[1]<t and x[2]!=a[2])
            summary = {k:[sum(e[4]!="Passed" for e in history if e[3]==k),sum(e[3]==k for e in history)]
                       for k in ("Initial","Compliance")}
            eligible[lot] = dict(initial=a[2], followup=b[2], date=str(b[0]), passed=b[4]=="Passed",
                                 seen=(t-a[0]).days, label=a[4], summary=summary,
                                 recent=[f"{(t-x[0]).days}d {x[3][0]}{'P' if x[4]=='Passed' else 'F'}" for x in history[-4:]])
        if len(eligible)<32:
            raise ValueError(f"Not enough sites in {month}: {len(eligible)}")
        order=random.Random(f"MIM-1001-roster-{month}").sample(sorted(eligible),32)
        used.update(order)
        for index in range(4):
            cases[f"nyc-{month:02}-{index+1}"] = {"asof":str(t), "sites":{
                k:eligible[v] for k,v in zip("ABCDEFGH",order[index*8:index*8+8])}}
    return cases


if __name__=="__main__":
    path=BASE/"rosters.json"
    result=roster()
    if path.exists():
        if result!=json.loads(path.read_text()):
            raise ValueError("Replay mismatch")
    else:
        path.write_text(json.dumps(result, indent=2)+"\n")
    print(len(result), "rosters verified")
