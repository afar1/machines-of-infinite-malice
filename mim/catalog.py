"""Read provider model catalogs. Detect additions without buying inference or publishing."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

from mim.clients import command


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise RuntimeError("Provider redirect refused")


def api(source):
    key=os.environ.get(source.upper()+"_API_KEY")
    if not key:
        raise RuntimeError(f"No {source.upper()}_API_KEY supplied")
    if source=="openai":
        url="https://api.openai.com/v1/models"
        headers={"Authorization":"Bearer "+key}
    else:
        url="https://api.anthropic.com/v1/models"
        headers={"x-api-key":key, "anthropic-version":"2023-06-01"}
    opener=build_opener(NoRedirect)
    cursor=None
    seen=set()
    while True:
        suffix="?"+urlencode({"after_id":cursor}) if cursor else ""
        req=Request(url+suffix,headers=headers)
        with opener.open(req,timeout=30) as f:
            page=json.load(f)
        for item in page["data"]:
            yield item["id"]
        if not page.get("has_more"):
            return
        cursor=page["last_id"]
        if not cursor or cursor in seen:
            raise RuntimeError("Incomplete provider response")
        seen.add(cursor)


def inventory(source):
    if source=="codex":
        exe=command("gpt-6.3-astra","high")[0]
        raw=json.loads(subprocess.check_output([exe,"debug","models"],timeout=30,stderr=subprocess.DEVNULL))
        entries=raw["models"] if isinstance(raw,dict) else raw
        ids=[m["slug"] for m in entries if m["visibility"]=="list"]
    else:
        ids=list(api(source))
    if not ids or any(not isinstance(k,str) or not k for k in ids):
        raise ValueError("Empty or malformed catalog")
    return sorted(set(ids))


def additions(prior,current):
    if prior["source"]!=current["source"]:
        raise ValueError("Compare snapshots from the same provider")
    return sorted(set(current["ids"])-set(prior["ids"]))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",choices=["codex","openai","anthropic"])
    p.add_argument("snapshot",type=Path)
    p.add_argument("--since",type=Path)
    args=p.parse_args()
    ids=inventory(args.source)
    data={"source":args.source,"observed":datetime.now(timezone.utc).isoformat(),"ids":ids}
    if args.since:
        delta=additions(json.loads(args.since.read_text()),data)
    else:
        delta=[]
    args.snapshot.parent.mkdir(parents=True,exist_ok=True)
    with args.snapshot.open("x") as f:
        json.dump(data,f,indent=2)
    print(json.dumps({"source":args.source,"observed_count":len(ids),"new_since_last":delta}))


if __name__=="__main__":
    main()
