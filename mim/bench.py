"""Run or verify the fixed 110-case MIM score on additional released models."""
import argparse
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import re
from types import SimpleNamespace

from . import analysis, clients, run
from .run import ROOT

TRACKS = ("operations", "inspections", "dispatch", "authority")


def reference(folder):
    frozen = run.load(ROOT/"runs"/folder)
    ids=[c for c in frozen["ids"] if analysis.split(folder,c)]
    return frozen, ids


def initialize(root,models):
    if len(set(models))!=len(models) or not all(re.fullmatch(r"(?:claude|gpt)-[a-z0-9.-]+",m) for m in models):
        raise ValueError("Supply distinct exact public IDs, not aliases or filenames")
    versions={m:clients.version(m) for m in models}
    score=(ROOT/"docs/score.md").read_text()
    for name in TRACKS:
        base, ids=reference(name)
        target=root/name/"manifest.json"
        if not target.exists():
            manifest={**base,"created":run.now(),"ids":ids,"models":models,"cli":versions,
                      "material":run.material(base["track"],ids),"original":run.digest(base),
                      "score_plan":score,"wrapper":sha256(Path(__file__).read_bytes()).hexdigest()}
            run.write_new(target,manifest)
        current=checked(root,name)
        if current["models"]!=models or current["cli"]!=versions:
            raise ValueError("Use a fresh folder for different entrants or clients")
        print("Frozen", name,run.digest(current),flush=True)


def checked(root,name):
    m=run.load(root/name)
    base,ids=reference(name)
    for key,value in {"track":base["track"], "effort":"high","ids":ids, "original":run.digest(base),
                      "controls":base["controls"], "reps":3,"score_plan":(ROOT/"docs/score.md").read_text(),
                      "wrapper":sha256(Path(__file__).read_bytes()).hexdigest()}.items():
        if m[key]!=value:
            raise ValueError(f"Protocol change in {key}")
    return m


def verify(root):
    scores={}
    for name in TRACKS:
        m=checked(root,name)
        rows=run.audit(root/name,m)
        for model in m["models"]:
            subset=[r for r in rows if r["model"]==model]
            scores.setdefault(model,{})[name]=dict(n=len(subset),passes=sum(r["score"]["success"] for r in subset))
    for model,parts in scores.items():
        n=sum(s["n"] for s in parts.values())
        if n!=330:
            raise ValueError("Incomplete panel")
        passed=sum(s["passes"] for s in parts.values())
        print(f"{model}   {passed}/330   {passed/3.3:.1f}%")
    analysis.save(root,"scores.json",scores)
    return scores


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["run","audit","status","freeze"])
    p.add_argument("folder",type=Path)
    p.add_argument("--models",nargs="+",help="Exact public model IDs for a new evaluation")
    p.add_argument("--workers",type=int,default=2)
    args=p.parse_args()
    if args.command in ("audit","status"):
        if args.command=="audit":
            verify(args.folder)
        else:
            for name in TRACKS:
                run.audit(args.folder/name,checked(args.folder,name),False)
        return
    if not args.models:
        p.error("Use --models with explicit released model IDs")
    args.folder.mkdir(parents=True,exist_ok=True)
    with (args.folder/".runner.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        initialize(args.folder,args.models)
        if args.command=="freeze":
            return
        # Interleave replications across tracks. Keep earlier results when resuming.
        for rep in (1,2,3):
            for name in TRACKS:
                run.execute(args.folder/name,checked(args.folder,name),
                            SimpleNamespace(only=None,workers=args.workers,through=rep))
        verify(args.folder)


if __name__=="__main__":
    main()
