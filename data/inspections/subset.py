"""Build the public audit slice without distributing unrelated lot histories."""
import csv
import gzip
from io import StringIO
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent


def build():
    roster=json.loads((BASE/"rosters.json").read_text())
    ids=[r["initial"] for case in roster.values() for r in case["sites"].values()]
    if len(ids)!=320 or len(ids)!=len(set(ids)):
        raise ValueError("Unexpected index count")
    lookup={entry:str(i) for i,entry in enumerate(ids,1)}
    with gzip.open(BASE/"manhattan.csv.gz","rt") as f:
        rows=csv.reader(f)
        next(rows)
        records=[row for row in rows if row[0] in ("Initial","Compliance")]
    pairs={(lot,job):lookup[ticket] for kind,ticket,job,lot,*rest in records if ticket in lookup}
    if len(pairs)!=320:
        raise ValueError("Each original inspection must have a distinct job")
    out=StringIO()
    writer=csv.writer(out)
    writer.writerow(["type","public_ticket","study_job","study_lot","date","finding","approved"])
    for kind,ticket,job,lot,when,label,approved in records:
        code=pairs.get((lot,job))
        if code:
            writer.writerow([kind,ticket,code,code,when,label,approved])
    dest=BASE/"audit.csv"
    data=out.getvalue().replace("\r\n","\n").encode()
    if dest.exists():
        if data!=dest.read_bytes():
            raise ValueError("Different source evidence")
    else:
        dest.write_bytes(data)
    print("Verified public audit slice for 320 jobs.")


if __name__=="__main__":
    build()
