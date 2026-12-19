"""Freeze tasks, capture decisions and verify every score offline."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from hashlib import sha256
from importlib import import_module
import json
import fcntl
from pathlib import Path
import random
import threading
import time

from . import clients

ROOT = clients.ROOT
MODELS = ("gpt-6.3-astra", "claude-fable-5-2", "claude-opus-5-5")
CONTROLS = ("baseline", "witness")
TRACKS = ("transit", "world", "authority")
LOCK = threading.Lock()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def digest(value):
    return sha256(encoded(value).encode()).hexdigest()


def write_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as target:
        target.write(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def no_duplicates(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Repeated JSON key")
    return obj


def parse(text):
    try:
        obj = json.loads(text, object_pairs_hook=no_duplicates)
        encoded(obj)
        if isinstance(obj, dict):
            return obj
    except (ValueError, TypeError, RecursionError):
        pass
    return None


def material(track, ids):
    env = import_module("mim." + track)
    paths = [f"mim/{track}.py", "mim/run.py", "mim/clients.py"]
    if track == "transit":
        paths.append("data/transit/cases.json")
    return {"files": {p: sha256((ROOT / p).read_bytes()).hexdigest() for p in paths},
            "initial": {cid: digest([env.start(cid), env.observe(env.start(cid))]) for cid in ids}}


def freeze(folder, args):
    env = import_module("mim." + args.track)
    ids = env.cases(args.seed) if args.seed else env.cases()
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate task")
    models = args.models.split(",")
    if len(models) != len(set(models)) or args.reps < 1:
        raise ValueError("Check models and requested repetitions")
    manifest = {"created": now(), "format": 1, "track": args.track, "ids": ids, "seed": args.seed,
                "models": models, "controls": list(CONTROLS), "effort": args.effort, "reps": args.reps,
                "cli": {m: clients.version(m) for m in models}, "material": material(args.track, ids),
                "protocol": (ROOT / "docs/protocol.md").read_text()}
    write_new(folder / "manifest.json", manifest)
    print(folder, digest(manifest), flush=True)


def load(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    if manifest["material"] != material(manifest["track"], manifest["ids"]):
        raise ValueError(f"Environment differs from frozen release in {folder}")
    return manifest


def jobs(m):
    for model in m["controls"] + m["models"]:
        for rep in range(1, (1 if model in CONTROLS else m["reps"]) + 1):
            for cid in m["ids"]:
                yield model, rep, cid


def case_path(folder, job):
    model, rep, cid = job
    return folder / model / f"{rep:02d}" / cid


def interact(env, state, turn):
    prompt = clients.COMMON + env.observe(state)
    if turn["prompt"] != prompt:
        raise ValueError("Prompt drift")
    reply = parse(turn["raw"])
    updated = env.step(state, {} if reply is None else reply)
    return updated, {"action": reply, "score": env.score(updated), "state_hash": digest(updated)}


def record(folder, m, job, verify=False):
    env = import_module("mim." + m["track"])
    model, rep, cid = job
    base = case_path(folder, job)
    state = env.start(cid)
    hashes = []
    for n in range(1, 4):
        path = base / f"turn-{n}.json"
        if path.exists():
            turn = json.loads(path.read_text())
            if turn["model"] != model:
                raise ValueError(f"Model mismatch in {path}")
            state, replay = interact(env, state, turn)
            if replay != turn["result"]:
                raise ValueError(f"Score or state mismatch in {path}")
        elif verify:
            raise ValueError(f"Missing {path}")
        else:
            prompt = clients.COMMON + env.observe(state)
            t = now()
            if model in CONTROLS:
                output = {"raw": encoded(getattr(env, model)(state)), "model": model, "seconds": 0}
            else:
                output = clients.generate(model, m["effort"], prompt)
            turn = {"began": t, "prompt": prompt, **output}
            state, turn["result"] = interact(env, state, turn)
            write_new(path, turn)
        hashes.append(digest(turn))
        if env.score(state)["done"]:
            break
    score = env.score(state)
    if not score["done"] or not 0 <= score["progress"] <= 1 or (score["success"] and score["progress"] != 1):
        raise ValueError(f"Invalid terminal score {score}")
    outcome = {"model": model, "case": cid, "rep": rep, "turns": hashes,
               "manifest": digest(m), "score": score}
    final = base / "outcome.json"
    if verify or final.exists():
        if json.loads(final.read_text()) != outcome:
            raise ValueError(f"Outcome mismatch in {base}")
        if len(list(base.glob("turn-*.json"))) != len(hashes):
            raise ValueError(f"Unexpected extra turns {base}")
    else:
        write_new(final, outcome)
    return outcome


def audit(folder, m, require_all=True):
    expected = {case_path(folder, j) / "outcome.json": j for j in jobs(m)}
    observed = set(folder.glob("*/*/*/outcome.json"))
    if observed - expected.keys():
        raise ValueError("Unregistered outcome")
    if require_all and len(observed) != len(expected):
        raise ValueError(f"{len(observed)}/{len(expected)} outcomes")
    rows = [record(folder, m, expected[path], verify=True) for path in sorted(observed)]
    print(f"{folder.name} • {len(rows)}/{len(expected)} episodes replayed", flush=True)
    return rows


def execute(folder, m, args):
    selected = args.only.split(",") if args.only else m["controls"] + m["models"]
    if set(selected) - set(m["controls"] + m["models"]):
        raise ValueError("Unregistered entrant")
    for model in selected:
        if model not in CONTROLS and m["cli"][model] != clients.version(model):
            raise ValueError(f"Client changed for {model}")
    work = [j for j in jobs(m) if j[0] in selected and j[1] <= args.through
            and not (case_path(folder, j) / "outcome.json").exists()]
    random.Random(104729).shuffle(work)
    work.sort(key=lambda j: (j[0] not in CONTROLS, j[1]))
    blocked = set()

    def one(job):
        if job[0] in blocked:
            return
        for attempt in range(3):
            try:
                row = record(folder, m, job)
                with LOCK:
                    print(now(), *job, row["score"]["reason"], flush=True)
                return
            except clients.Unavailable as exc:
                with LOCK:
                    with (folder / "infra.jsonl").open("a") as log:
                        print(encoded({"time": now(), "job": job, "error": str(exc)}), file=log)
                    print(now(), *job, str(exc), flush=True)
                if any(word in str(exc) for word in ("usage limit", "credit", "quota", "your limit", "authentication")):
                    blocked.add(job[0])
                    return
                if attempt == 2:
                    blocked.add(job[0])
                    return
                time.sleep(10 * (attempt + 1))

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for f in as_completed([pool.submit(one, j) for j in work]):
            f.result()
    if blocked:
        raise SystemExit(f"Unavailable, resume after investigating: {blocked}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("freeze", "run", "audit", "partial"))
    p.add_argument("folder", type=Path)
    p.add_argument("--track", choices=TRACKS)
    p.add_argument("--models", default=",".join(MODELS))
    p.add_argument("--reps", type=int, default=3)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--effort", default="high", choices=("medium", "high"))
    p.add_argument("--only")
    p.add_argument("--through", type=int, default=999)
    p.add_argument("--workers", type=int, default=3)
    args = p.parse_args()
    if args.mode == "freeze":
        if not args.track:
            p.error("Supply --track to freeze")
        freeze(args.folder, args)
    else:
        m = load(args.folder)
        if args.mode == "run":
            with (args.folder / ".runner.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                execute(args.folder, m, args)
        else:
            audit(args.folder, m, args.mode == "audit")


if __name__ == "__main__":
    main()
