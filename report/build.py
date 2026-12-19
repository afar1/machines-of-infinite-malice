"""Build one offline research report. All model scores come from audit replay."""
from pathlib import Path
from html import escape
from itertools import product
import json
from math import prod
import re
import sys
from mim import analysis, run, transit, inspections, world, leaderboard
from mim.run import MODELS, ROOT
from prospective import ride
from adaptation import replay

HERE = Path(__file__).resolve().parent
COMMIT = "97166272385fccbcda50e139b2773f5fdd74e90e713ca2fd2ef1fb7874bd9a4f"
NAMES = dict(zip(MODELS, ["GPT-6.3 Astra","Claude Fable 5.2","Claude Opus 5.5"]))
ORDER = ["operations","inspections","dispatch","authority","operations-dev"]


def read(path):
    return json.loads(path.read_text())


def markdown(text):
    # The essay source supports only headings, prose paragraphs, emphasis and HTTPS links.
    result = []
    for block in text.strip().split("\n\n"):
        level = "h2" if block.startswith("## ") else "h1" if block.startswith("# ") else "p"
        body = escape(block.lstrip("# ").strip())
        body = re.sub(r"\[([^\]]+)\]\((https://[^)]+)\)", r'<a href="\2">\1</a>', body)
        body = re.sub(r"\*([^*]+)\*",r"<em>\1</em>",body)
        result.append(f"<{level}>{body}</{level}>")
    return "\n".join(result)


def flight_note(case):
    c=transit._DATA[case]
    options=[]
    for site,origins in c["options"].items():
        for origin, f in origins.items():
            actual=None if f["delay"] is None else f["arrival"]+f["delay"]
            options.append([site,origin,f["flight"],transit._clock(c["deadlines"][site]),
                            transit._clock(actual) if actual is not None else "No arrival",
                            actual is not None and actual<=c["deadlines"][site]])
    return dict(date=c["date"],options=options)


def unsmoothed(ids):
    hits=[]
    for cid in ids:
        c = transit._DATA[cid]
        def likelihood(d):
            flights=[c["options"][k][v] for k,v in d.items()]
            return prod(f["prior_hits"]/f["prior_n"] if f["prior_n"] else .5 for f in flights)
        best=max(transit._assignments(c),key=likelihood)
        s=transit.step(transit.start(cid),{"dispatch":best})
        hits.append(transit.score(s)["success"])
    return sum(hits)


def traces(folder, rows, prompts):
    cases={}
    for r in rows:
        cid=r["case"]
        block=cases.setdefault(cid,{"runs":{}, "primary":r["primary"]})
        if folder=="inspections":
            data=inspections.start(cid)
            block["reality"]={k:{"day":v["date"],"pass":v["passed"]} for k,v in data["sites"].items()}
        if folder=="dispatch":
            block["reality"]=flight_note(cid)
        if folder.startswith("operations"):
            s=world.start(cid)
            block["name"]=s["title"]
        steps=[]
        for t in r["steps"]:
            pid=prompts.setdefault(t["prompt"],len(prompts))
            unit=dict(p=pid,reply=t["raw"],score=t["result"]["score"],time=t["seconds"],at=t["began"])
            if folder.startswith("operations"):
                s=world.step(s,t["result"]["action"] or {})
                unit["events"]=s["history"][-1]["events"]
            steps.append(unit)
        block["runs"].setdefault(r["model"],[]).append(dict(rep=r["rep"],turns=steps))
    return cases


def gather(results, partial=False):
    data=read(results/"results.json")
    data["models"]=NAMES
    prompts={}
    for folder, track in data["tracks"].items():
        manifest, rows = analysis.read_episodes(folder)
        if track["manifest"]!=run.digest(manifest):
            raise ValueError("Summary manifest changed")
        for key,flag in (("primary",True),("development",False)):
            ids=[cid for cid in manifest["ids"] if analysis.split(folder,cid)==flag]
            if ids and analysis.panel(folder,ids,rows,manifest)!=track[key]:
                raise ValueError(f"Summary drift: {folder}")
        track["tasks"]=traces(folder,rows,prompts)
        if folder=="dispatch":
            track["unsmoothed"]=unsmoothed(track["primary"]["ids"])
    if (results/"scores.json").exists():
        board=read(results/"scores.json")
        recomputed,_=leaderboard.compute(board["groups"])
        if board!=recomputed:
            raise ValueError("Leaderboard drift")
        data["models"]=board["models"]
        data["board"]={k:v for k,v in board.items() if k not in ("tracks","sensitivity")}
        for folder,combined in board["tracks"].items():
            track=data["tracks"][folder]
            track.update(primary=combined,sensitivity=board["sensitivity"][folder],clients=board["clients"])
            for group in board["groups"]:
                reference,extra=analysis.read_episodes(group+"/"+folder)
                track.setdefault("additional",[]).append(run.digest(reference))
                subset=[r for r in extra if r["model"] not in run.CONTROLS]
                for cid,details in traces(folder,subset,prompts).items():
                    track["tasks"][cid]["runs"].update(details["runs"])
    data["prompts"]=list(prompts)
    data["atlas"]=read(ROOT/"data/atlas.json")
    data["order"]=[key for key in ORDER if key in data["tracks"]]
    if not partial:
        if set(data["tracks"])!=set(ORDER):
            raise ValueError("Incomplete release")
        supplement=ROOT/"adaptation/operations"
        base,ref=replay.load(supplement,"db4dea6e7949dd60f48537f7326bdc1adc25b608e1ab95c57c347c98fc060e60")
        replay.audit(supplement,base,ref)
        data["adapt"]=read(supplement/"results.json")
        p=ROOT/"prospective/toronto"
        result=ride.replay(p,COMMIT)
        if result!=read(p/"results.json"):
            raise ValueError("Ride forecast changed")
        data["ride"]=result
        data["ride"]["prompts"]=read(p/"tasks.json")["prompts"]
        data["ride"]["replies"]={m:{v.stem:read(v).get("raw","Unavailable") for v in sorted((p/"responses"/m).glob("*.json"))} for m in MODELS}
    return data


def build(results, target, partial, *, check=False):
    data=gather(results,partial)
    html=(HERE/"page.html").read_text()
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c")
    html=html.replace("/*DATA*/",payload).replace("/*STYLE*/",(HERE/"style.css").read_text())
    html=html.replace("/*APP*/",(HERE/"app.js").read_text())
    if not partial:
        essay=(ROOT/"docs/why.md").read_text()
        mini=(ROOT/"tryout/index.html").read_text()
        html=html.replace("<!--ESSAY-->",markdown(essay)).replace("<!--DEMO-->",escape(mini,quote=True))
    if check:
        if not target.exists() or target.read_text()!=html:
            raise ValueError("Report differs from the replayed evidence")
    else:
        target.write_text(html)
    print(target,target.stat().st_size,"bytes")


if __name__=="__main__":
    build(ROOT/"results",ROOT/"index.html",False,check="--check" in sys.argv)
