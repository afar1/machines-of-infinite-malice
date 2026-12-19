"""Post hoc diagnostics only. Never changes or replaces a primary trial."""
from collections import defaultdict
from importlib import import_module

from mim.run import parse


def unwrap(text):
    lines = text.strip().splitlines()
    if len(lines) > 2 and lines[0].strip().lower() in ("```json","```") and lines[-1].strip()=="```":
        return parse("\n".join(lines[1:-1]))
    return None


def sensitivity(manifest,rows):
    env = import_module("mim."+manifest["track"])
    results = {}
    for model in manifest["models"]:
        seen = [r for r in rows if r["primary"] and r["model"]==model]
        if not seen:
            continue
        n = len(seen)
        strict = sum(r["score"]["success"] for r in seen)
        checked = []
        for r in seen:
            if not r["invalid_json"]:
                continue
            state=env.start(r["case"])
            category="invalid"
            for t in r["steps"]:
                obj=parse(t["raw"])
                if obj is None:
                    obj=unwrap(t["raw"])
                    if obj is None:
                        break
                    after=env.score(env.step(state,obj))
                    category="would_pass" if after["success"] else ("would_fail" if after["done"] else "needs_more_turns")
                    break
                state=env.step(state,obj)
            checked.append(dict(case=r["case"],rep=r["rep"],category=category))
        gain=sum(r["category"]=="would_pass" for r in checked)
        maybe=sum(r["category"]=="needs_more_turns" for r in checked)
        res=dict(n=n, strict=strict, invalid=len(checked),diagnostics=checked,
                 fenced_min=strict+gain, fenced_max=strict+gain+maybe)
        if manifest["track"]=="inspections":
            for key,omits in [("other_job",{"nyc-09-4"}),("all_flags",{"nyc-03-3","nyc-07-1","nyc-09-4"})]:
                subset=[r for r in seen if r["case"] not in omits]
                res[key]=dict(n=len(subset), passes=sum(r["score"]["success"] for r in subset),
                              hits=sum(r["score"]["hits"] for r in subset))
        results[model]=res
    return results
