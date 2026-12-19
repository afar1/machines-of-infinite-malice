"""Run the 330-attempt MIM panel using an explicitly supplied local adapter."""

import argparse
from contextlib import redirect_stdout
import fcntl
from hashlib import file_digest
from importlib import import_module
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time
from types import SimpleNamespace

from . import bench, clients, run

USAGE = {"input", "output", "cached", "reasoning", "usd_list"}


class Invalid(ValueError):
    """A safe diagnostic. Adapter output and command arguments stay out of logs."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


def checksum(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=run.no_duplicates)


def identity(name, model, version, command_hash):
    safe = r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}"
    require(re.fullmatch(safe, name) and name.lower() not in (*run.CONTROLS, "manifest.json", "infra.jsonl"),
            "Use --name with a safe, distinct leaderboard ID")
    require(re.fullmatch(safe, version), "Supply a short public --adapter-version")
    require(len(model) <= 256 and all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+@:-]*", part)
                                      for part in model.split("/")), "Invalid release ID")
    require(re.fullmatch(r"[0-9a-f]{64}", command_hash), "Invalid command fingerprint")
    return dict(name=name, model=model, version=version, command_hash=command_hash,
                interface=checksum(Path(__file__)))


def receipt(spec, reply):
    require(isinstance(reply, dict) and set(reply) <= {"raw", "model", "usage"}
            and isinstance(reply.get("raw"), str), "Malformed adapter envelope")
    require(reply.get("model") == spec["model"], "Adapter returned a different model")
    usage = reply.get("usage", {})
    require(isinstance(usage, dict) and usage.keys() <= USAGE, "Invalid usage fields")
    for key, amount in usage.items():
        valid = type(amount) is int or (key == "usd_list" and type(amount) is float and math.isfinite(amount))
        require(valid and amount >= 0, "Invalid usage amount")
    return dict(model=spec["name"], reported_model=reply["model"], identity="adapter_reported",
                raw=reply["raw"], **usage)


class Adapter:
    COMMON = clients.COMMON
    Unavailable = clients.Unavailable

    def __init__(self, args):
        command = args.adapter
        require(command and args.model and args.adapter_version,
                "Supply --model, --adapter-version and a final --adapter command")
        exe = Path(command[0])
        require(exe.is_absolute() and exe.is_file() and os.access(exe, os.X_OK),
                "The adapter must begin with an absolute executable path")
        require(all(re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", k) for k in args.credential_env),
                "Pass credential variable names only")
        self.command = list(command)
        self.variables = sorted(set(args.credential_env))
        fingerprint = run.digest([checksum(exe), command[1:], self.variables])
        self.spec = identity(args.name or args.model, args.model, args.adapter_version, fingerprint)
        self.cwd = args.folder.resolve() / ".adapter-work"

    def version(self, model):
        require(model == self.spec["name"], "Unexpected model")
        return self.spec["version"]

    def generate(self, model, effort, prompt):
        self.version(model)
        request = run.encoded(dict(model=self.spec["model"], effort=effort, prompt=prompt))
        env = {"PATH": os.defpath}
        for name in self.variables:
            if not os.environ.get(name):
                raise clients.Unavailable("Missing adapter credential")
            env[name] = os.environ[name]
        began = time.monotonic()
        try:
            proc = subprocess.run(self.command, cwd=self.cwd, input=request.encode("utf8"), env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=240)
            if proc.returncode:
                raise clients.Unavailable("Adapter failed")
            record = receipt(self.spec, run.parse(proc.stdout.decode("utf8")))
            record["raw"].encode("utf8")
            require(not any(env[k] in record["raw"] for k in self.variables), "Credential echoed by adapter")
        except subprocess.TimeoutExpired:
            raise clients.Unavailable("Adapter timeout") from None
        except Invalid as exc:
            raise clients.Unavailable(str(exc)) from None
        except (OSError, UnicodeError, ValueError, OverflowError):
            raise clients.Unavailable("Adapter could not supply a response") from None
        return dict(record, seconds=round(time.monotonic() - began, 3))


def track_manifest(track, spec, created):
    base, ids = bench.reference(track)
    require(base["effort"] == "high" and base["reps"] == 3 and tuple(base["controls"]) == run.CONTROLS,
            "Primary scoring contract changed")
    return dict(base, created=created, ids=ids, models=[spec["name"]], cli={spec["name"]: spec["version"]},
                original=run.digest(base), material=run.material(base["track"], ids),
                score_plan=(run.ROOT / "docs/score.md").read_text(), wrapper=checksum(Path(bench.__file__)),
                external=spec)


def manifests(root, spec=None):
    """Reconstruct trusted track names and case IDs before using any imported manifest."""
    result = {}
    initialize = spec is not None
    for track in bench.TRACKS:
        path = root / track / "manifest.json"
        if initialize and not path.exists():
            run.write_new(path, track_manifest(track, spec, run.now()))
        saved = read(path)
        if spec is None:
            e = saved["external"]
            spec = identity(e["name"], e["model"], e["version"], e["command_hash"])
        current = track_manifest(track, spec, saved["created"])
        require(run.encoded(saved) == run.encoded(current), f"Changed {track} manifest or adapter")
        result[track] = current
    require(sum(len(m["ids"]) for m in result.values()) == 110, "Wrong primary case count")
    return result


def verify(root, panels, partial=False, save=False):
    scores = {}
    for track, manifest in panels.items():
        path = root / track
        spec = manifest["external"]
        env = import_module("mim." + manifest["track"])
        rows = run.audit(path, manifest, require_all=not partial)
        for row in rows:
            name = row["model"]
            folder = run.case_path(path, (name, row["rep"], row["case"]))
            state = env.start(row["case"])
            for i in range(1, len(row["turns"]) + 1):
                turn = read(folder / f"turn-{i}.json")
                if name in run.CONTROLS:
                    require(turn["raw"] == run.encoded(getattr(env, name)(state)), "Control action mismatch")
                    state = env.step(state, turn["result"]["action"])
                else:
                    usage = {k: turn[k] for k in USAGE if k in turn}
                    data = receipt(spec, dict(model=turn["reported_model"], raw=turn["raw"], usage=usage))
                    require(all(turn[k] == v for k, v in data.items()), "Recorded identity mismatch")
        entrants = [r for r in rows if r["model"] == spec["name"]]
        scores[track] = dict(n=len(entrants), passes=sum(r["score"]["success"] for r in entrants))
    if partial:
        return
    total = sum(s["n"] for s in scores.values())
    require(total == 330, "Incomplete panel")
    passed = sum(s["passes"] for s in scores.values())
    output = {spec["name"]: scores}
    path = root / "scores.json"
    if save and not path.exists():
        run.write_new(path, output)
    require(run.encoded(read(path)) == run.encoded(output), "Score file differs from replay")
    print(f"{spec['name']}   {passed}/330   {passed/3.3:.1f}%")
    return output


def execute(root, panels, adapter, workers):
    adapter.cwd.mkdir(exist_ok=True)
    require(not adapter.cwd.is_symlink() and not any(adapter.cwd.iterdir()), "Adapter work directory is not empty")
    # Only this CLI process supplies a different client. The runner owns retries, turns and scoring.
    previous = run.clients
    try:
        run.clients = adapter
        for rep in (1, 2, 3):
            for track, manifest in panels.items():
                print(f"Trial {rep} · {track}", flush=True)
                # The shared runner's progress text may quote an invalid model answer.
                with open(os.devnull, "w") as quiet, redirect_stdout(quiet):
                    run.execute(root / track, manifest, SimpleNamespace(only=None, workers=workers, through=rep))
    finally:
        run.clients = previous
    verify(root, panels, save=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("freeze", "run", "status", "audit"))
    p.add_argument("folder", type=Path)
    p.add_argument("--model", help="Exact ID sent to and confirmed by the provider adapter")
    p.add_argument("--name", help="Safe leaderboard ID when the provider ID contains separators")
    p.add_argument("--adapter-version")
    p.add_argument("--credential-env", action="append", default=[], metavar="NAME")
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--adapter", nargs=argparse.REMAINDER, help="Absolute executable and arguments, last")
    args = p.parse_args()
    root = args.folder
    if args.mode in ("status", "audit"):
        require(args.adapter is None, "Offline modes do not accept an adapter")
        verify(root, manifests(root), partial=args.mode == "status")
        return
    require(args.workers > 0, "Use at least one worker")
    adapter = Adapter(args)
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".runner.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        panels = manifests(root, adapter.spec)
        for track, manifest in panels.items():
            print("Frozen", track, run.digest(manifest), flush=True)
        if args.mode == "run":
            execute(root, panels, adapter, args.workers)


if __name__ == "__main__":
    try:
        main()
    except Invalid as exc:
        raise SystemExit(str(exc)) from None
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, RecursionError):
        raise SystemExit("Invalid files, permissions or adapter settings. Check the frozen run.") from None
