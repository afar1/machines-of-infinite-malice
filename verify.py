"""Offline evidence audit. No credentials, model calls or network needed."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from mim import analysis, bench, leaderboard
from report import build, tables

ROOT=Path(__file__).resolve().parent


def invoke(*args):
    subprocess.run([sys.executable,"-B",*args],cwd=ROOT,check=True)


def main():
    for package in ["tests","field","adaptation","prospective"]:
        invoke("-m","unittest","discover","-s",package,"-q")
    for line in (ROOT/"runs/inspections/addendum.sha256").read_text().splitlines():
        fingerprint,name=line.split(maxsplit=1)
        if sha256((ROOT/name).read_bytes()).hexdigest()!=fingerprint:
            raise ValueError(f"Inspection source changed: {name}")
    invoke("data/transit/build.py")
    invoke("tryout/build.py","--check")
    result=ROOT/"results"
    assets=[result/file for file in ("results.json","scores.json","episodes.csv","leaderboard.csv","scored-trials.csv")]
    assets.append(ROOT/"runs/december/scores.json")
    if any(not f.exists() for f in assets):
        raise ValueError("Release is missing a score file")
    analysis.summarize(analysis.FOLDERS,result)
    bench.verify(ROOT/"runs/december")
    leaderboard.emit(result,["december"])
    if tables.write(result,check=True) not in (ROOT/"README.md").read_text():
        raise ValueError("Front page scores differ from replay")
    build.build(result,ROOT/"index.html",False,check=True)
    print("Verified scores, transcripts, supplemental checks and report.")


if __name__=="__main__":
    main()
