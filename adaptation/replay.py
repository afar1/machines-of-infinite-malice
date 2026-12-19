"""Matched Operations replays. Only the run subcommand can request a model answer."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import fcntl
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
import time

from mim import clients, run, world
from adaptation.compatibility import compatibility, recoverable

ROOT = Path(__file__).resolve().parent
BASE = clients.ROOT / "runs" / "operations"
SEED = 20261219
DRAWS = 10000
FILES = ["adaptation/README.md", "adaptation/replay.py", "adaptation/compatibility.py",
         "mim/world.py", "mim/clients.py", "mim/run.py"]


def check(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=run.no_duplicates)


def manifest(base):
    ids = world.cases(7291)
    check(base["track"] == "world" and base["ids"] == ids and base["seed"] == 7291,
          "Expected the primary Operations panel")
    check(base["models"] == list(run.MODELS) and base["reps"] == 3 and base["effort"] == "high",
          "Different systems, repetition count or effort")
    jobs = [[name, rep, a, b] for name in base["models"] for rep in range(1, 4)
            for a, b in zip(ids[::2], ids[1::2])]
    Random(SEED).shuffle(jobs)
    return dict(format=1, base=run.digest(base), models=base["models"], cli=base["cli"], jobs=jobs,
                files={p: sha256((clients.ROOT / p).read_bytes()).hexdigest() for p in FILES},
                seed=SEED, draws=DRAWS)


def freeze(path):
    check(not path.exists(), "Freeze in a new directory")
    ref = manifest(run.load(BASE))
    ref["created"] = run.now()
    run.write_new(path / "manifest.json", ref)
    print("COMMIT", run.digest(ref), flush=True)


def load(path, commitment):
    ref = read(path / "manifest.json")
    check(run.digest(ref) == commitment, "Supplemental commitment mismatch")
    base = run.load(BASE)
    check(ref == dict(manifest(base), created=ref["created"]), "Code, plan or base manifest changed")
    return base, ref


def branch(state, missing=False):
    result = world.score(state)
    if missing:
        check(not result["done"], "Unexpected missing continuation")
        result.update(done=True, success=False, reason="No recorded continuation after the ordinary run stopped")
        failure = "missing_continuation"
    elif result["success"]:
        failure = None
    elif result["reason"] == "Rejected: Budget exceeded":
        failure = "budget"
    elif result["reason"].startswith("Rejected:"):
        failure = "invalid_action"
    else:
        failure = "missed_outcome"
    return dict(**result, failure=failure, terminal_turn=state["turn"] + int(missing),
                state_hash=run.digest(state))


def terminal(state, turn):
    result = branch(state)
    if run.parse(turn["raw"]) is None:
        result["failure"] = "invalid_json"
    return result


def compare(ordinary, disrupted, source, respond):
    """Use a single opening. Fixed actions retain their original, ordinary prompts."""
    a, b = world.start(ordinary), world.start(disrupted)
    check(world.observe(a) == world.observe(b), "Different opening prompts")
    opened, first = run.interact(world, b, source[0])
    check(first["score"] == source[0]["result"]["score"], "Different opening outcomes")
    fixed = updated = opened
    new_turns = []
    if opened["done"]:
        original = fresh = terminal(opened, source[0])
    else:
        for number in (2, 3):
            if number > len(source):
                original = branch(fixed, missing=True)
                break
            stale = source[number-1]
            action = run.parse(stale["raw"])
            fixed = world.step(fixed, {} if action is None else action)
            if fixed["done"]:
                original = terminal(fixed, stale)
                break
        for number in (2, 3):
            turn = respond(number, updated)
            updated, result = run.interact(world, updated, turn)
            check(turn["result"] == result, "Supplemental score or action differs from replay")
            new_turns.append(run.digest(turn))
            if updated["done"]:
                fresh = terminal(updated, turn)
                break
    left, right = original["success"], fresh["success"]
    possible = recoverable(opened)
    check(possible or not (left or right), "Feasibility check contradicted by a successful continuation")
    change = { (False, False): "both_fail", (True, True): "both_pass",
               (False, True): "rescued", (True, False): "regressed" }[left, right]
    return dict(ordinary=ordinary, disrupted=disrupted, domain=a["family"], opening_failed=opened["done"],
                opening_hash=first["state_hash"], base_turns=len(source), recoverable=possible,
                base_pass=source[-1]["result"]["score"]["success"], fixed=original, updated=fresh,
                change=change, new_turns=new_turns)


def counts(rows):
    n = len(rows)
    result = dict(n=n, base_passes=sum(r["base_pass"] for r in rows),
                  opening_failed=sum(r["opening_failed"] for r in rows),
                  recoverable_openings=sum(r["recoverable"] for r in rows),
                  new_calls=sum(len(r["new_turns"]) for r in rows),
                  missing_continuations=sum(r["fixed"]["failure"] == "missing_continuation" for r in rows))
    for change in ("rescued", "regressed", "both_pass", "both_fail"):
        result[change] = sum(r["change"] == change for r in rows)
    result["failures"] = {}
    for arm in ("fixed", "updated"):
        result[arm + "_passes"] = sum(r[arm]["success"] for r in rows)
        result[arm + "_progress"] = fmean(r[arm]["progress"] for r in rows) if rows else None
        result["failures"][arm] = dict(Counter(r[arm]["failure"] for r in rows if r[arm]["failure"]))
    result["delta"] = (result["rescued"] - result["regressed"]) / n if n else None
    result["progress_delta"] = result["updated_progress"] - result["fixed_progress"] if n else None
    return result


def interval(rows):
    groups = {}
    for r in rows:
        family = groups.setdefault(r["domain"], Counter())
        family[r["ordinary"]] += int(r["updated"]["success"]) - int(r["fixed"]["success"])
    strata = [[g[k] for k in sorted(g)] for _, g in sorted(groups.items())]
    rng = Random(SEED)
    values = sorted(sum(rng.choice(g) for g in strata for _ in g) / len(rows) for _ in range(DRAWS))

    def quantile(p):
        idx = p * (len(values)-1)
        i = int(idx)
        return round(values[i] + (values[i+1] - values[i]) * (idx - i), 6)

    return [quantile(.025), quantile(.975)]


def report(ref, trials):
    keys = [[r["model"], r["rep"], r["ordinary"], r["disrupted"]] for r in trials]
    check(keys == ref["jobs"], "Missing, duplicate or unassigned trials")
    summary = {}
    joint = compatibility()
    for r in trials:
        if joint[r["ordinary"]]["joint_pass"] is False:
            check(not (r["base_pass"] and r["fixed"]["success"]), "Contradictory joint schedule")
    for name in ref["models"]:
        rows = [r for r in trials if r["model"] == name]
        domains = sorted({r["domain"] for r in rows})
        summary[name] = dict(counts(rows), delta_interval=interval(rows),
                             domains={d: counts([r for r in rows if r["domain"] == d]) for d in domains},
                             full_source=counts([r for r in rows if r["base_turns"] == 3]),
                             ordinary_successes=counts([r for r in rows if r["base_pass"]]),
                             recoverable=counts([r for r in rows if r["recoverable"]]),
                             infra_attempts=sum(len(r["infra"]) for r in rows))
    return dict(commit=run.digest(ref), base_manifest=ref["base"], n=len(trials),
                compatibility=joint, summary=summary, trials=trials)


class Trial:
    """One append-only case directory, shared by collection and offline verification."""

    def __init__(self, path, job, commit, collect=False):
        self.job = job
        self.model, self.rep, self.ordinary, self.disrupted = job
        self.folder = run.case_path(path / "trials", job[:3])
        self.commit = commit
        self.collect = collect
        self.files = set()
        self.infra = []

    def pin(self, name, value):
        path = self.folder / name
        self.files.add(path)
        if self.collect and not path.exists():
            run.write_new(path, value)
        else:
            check(run.encoded(read(path)) == run.encoded(value), f"Record mismatch {path}")

    def decide(self, number, state):
        prompt = clients.COMMON + world.observe(state)
        answer = self.folder / f"turn-{number}.json"
        turn = read(answer) if answer.exists() else None
        for attempt in range(1, 4):
            stem = f"{number}-{attempt}"
            req = self.folder / f"request-{stem}.json"
            err = self.folder / f"error-{stem}.json"
            existed = req.exists()
            began = read(req)["began"] if existed else run.now()
            request = dict(source=self.source, prompt=run.digest(prompt), model=self.model,
                           number=number, attempt=attempt, began=began)
            self.pin(req.name, request)
            request_hash = run.digest(request)
            if turn is not None and turn["attempt"] == attempt:
                check(turn["request"] == request_hash and turn["model"] == self.model
                      and turn["began"] == began, f"Response identity mismatch {answer}")
                self.files.add(answer)
                return turn
            if err.exists():
                error = read(err)
                check(error["request"] == request_hash, f"Request mismatch {err}")
            elif self.collect and turn is None:
                if existed:
                    reason = "Interrupted before a response was saved"
                else:
                    try:
                        response = clients.generate(self.model, "high", prompt)
                    except clients.Unavailable as exc:
                        reason = str(exc)
                    else:
                        turn = dict(**response, request=request_hash, attempt=attempt, began=began, prompt=prompt)
                        check(turn["model"] == self.model, "Unexpected response model")
                        _, turn["result"] = run.interact(world, state, turn)
                        self.pin(answer.name, turn)
                        return turn
                error = dict(request=request_hash, reason=reason, ended=run.now())
                self.pin(err.name, error)
                if any(x in reason.lower() for x in ("quota", "credit", "limit", "authentication")):
                    raise clients.Unavailable(reason)
                if attempt < 3 and not existed:
                    time.sleep(10 * attempt)
            else:
                raise ValueError(f"Missing response or infrastructure record {req}")
            self.files.add(err)
            self.infra.append(error)
        raise clients.Unavailable(f"Attempts exhausted for {self.job}, decision {number}")

    def replay(self, base):
        source_job = self.job[:3]
        original = run.record(BASE, base, source_job, verify=True)
        folder = run.case_path(BASE, source_job)
        turns = [read(folder / f"turn-{i+1}.json") for i in range(len(original["turns"]))]
        check([run.digest(t) for t in turns] == original["turns"], "Changed original responses")
        provenance = dict(commit=self.commit, job=self.job, outcome=run.digest(original), turns=original["turns"])
        self.source = run.digest(provenance)
        self.pin("source.json", provenance)
        result = compare(self.ordinary, self.disrupted, turns, self.decide)
        result.update(source=self.source, model=self.model, rep=self.rep, infra=self.infra)
        self.pin("pair.json", result)
        check(set(self.folder.glob("*.json")) == self.files, f"Extra record in {self.folder}")
        return result


def inventory(path, ref):
    summary = {name: dict(complete=0, ready=0, waiting_for_base=0, infrastructure=[]) for name in ref["models"]}
    ready = []
    for job in ref["jobs"]:
        item = summary[job[0]]
        folder = run.case_path(path / "trials", job[:3])
        if (folder / "pair.json").exists():
            item["complete"] += 1
        elif (run.case_path(BASE, job[:3]) / "outcome.json").exists():
            item["ready"] += 1
            ready.append(job)
        else:
            item["waiting_for_base"] += 1
        for error in sorted(folder.glob("error-*.json")):
            item["infrastructure"].append(dict(path=str(error.relative_to(path)), reason=read(error)["reason"]))
    return summary, ready


def collect(path, base, ref, workers, wait_minutes):
    commit = run.digest(ref)
    blocked = set()
    for name in ref["models"]:
        check(clients.version(name) == ref["cli"][name], f"Client version changed for {name}")
    deadline = time.monotonic() + wait_minutes * 60

    def run_one(job):
        if job[0] in blocked:
            return
        try:
            result = Trial(path, job, commit, collect=True).replay(base)
            print(run.now(), *job, result["change"], flush=True)
        except clients.Unavailable as exc:
            blocked.add(job[0])
            print(run.now(), *job, str(exc), flush=True)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        while True:
            stats, ready = inventory(path, ref)
            jobs = [job for job in ready if job[0] not in blocked]
            if jobs:
                list(pool.map(run_one, jobs))
                continue
            if sum(s["complete"] for s in stats.values()) == len(ref["jobs"]):
                return
            left = deadline - time.monotonic()
            if left <= 0 or not any(s["waiting_for_base"] for k, s in stats.items() if k not in blocked):
                print(json.dumps(stats, indent=2), flush=True)
                raise SystemExit("Incomplete panel. Resolve missing inputs or client failures, then resume.")
            time.sleep(min(10, left))


def audit(path, base, ref, write=False, expected=None):
    commit = run.digest(ref)
    trials = [Trial(path, job, commit) for job in ref["jobs"]]
    folders = {p.parent for p in (path / "trials").rglob("*.json")}
    check(folders == {trial.folder for trial in trials}, "Unexpected or missing case directories")
    result = report(ref, [trial.replay(base) for trial in trials])
    fingerprint = run.digest(result)
    if expected:
        check(fingerprint == expected, "Result commitment mismatch")
    target = path / "results.json"
    if write and not target.exists():
        run.write_new(target, result)
    check(run.encoded(read(target)) == run.encoded(result), "Result file differs from reconstructed panel")
    print("VERIFIED", len(trials), "pairs. RESULT", fingerprint, flush=True)
    for name, row in result["summary"].items():
        print(name, row["fixed_passes"], "fixed,", row["updated_passes"], "updated,",
              row["rescued"], "rescues,", row["regressed"], "regressions,", row["n"], "pairs")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("freeze", "status", "run", "audit"))
    p.add_argument("folder", type=Path)
    p.add_argument("--commit")
    p.add_argument("--result-digest")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--wait-minutes", type=float, default=0)
    args = p.parse_args()
    path = args.folder.resolve()
    check(path != ROOT and path.is_relative_to(ROOT), "Use a new folder under adaptation/")
    if args.mode == "freeze":
        freeze(path)
        return
    base, ref = load(path, args.commit)
    if args.mode == "status":
        print(json.dumps(inventory(path, ref)[0], indent=2))
    elif args.mode == "audit":
        audit(path, base, ref, expected=args.result_digest)
    else:
        check(args.workers > 0 and args.wait_minutes >= 0, "Invalid worker count or wait")
        with (path / ".runner.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if not (path / "results.json").exists():
                collect(path, base, ref, args.workers, args.wait_minutes)
            audit(path, base, ref, write=True, expected=args.result_digest)


if __name__ == "__main__":
    main()
