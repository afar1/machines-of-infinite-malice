"""MIM · Last Dock. Prospective Toronto station forecasts using open, passive feeds."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import itertools
import json
import math
from pathlib import Path
import random
import time
import urllib.request
from zoneinfo import ZoneInfo

from mim import clients
from mim.run import MODELS, digest, parse, write_new

SOURCE = "https://tor.publicbikesystem.net/ube/gbfs/v1/en/station_"
LICENSE = ("Contains information licensed under the Open Government Licence – Toronto. "
           "https://www.toronto.ca/city-government/data-research-maps/open-data/open-data-licence/")
COUNT, SEED = 12, 147
LEADS = {"bikes": 1800, "docks": 2700}
MAX_AGE, MAX_LAG, GRACE = 180, 60, 120
ROOT = Path(__file__).resolve().parent


def check(cond, reason):
    if not cond:
        raise ValueError(reason)


def now():
    return int(time.time())


def stamp(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def fetch(kind):
    with urllib.request.urlopen(SOURCE + kind, timeout=15) as resp:
        raw = resp.read()
    t = now()
    data = json.loads(raw)
    fields = ("lat", "lon") if kind == "information" else (
        "last_reported", "num_bikes_available", "num_docks_available", "is_installed", "is_renting", "is_returning")
    rows = data["data"]["stations"]
    stations = {str(r["station_id"]): {k: r.get(k) for k in fields} for r in rows}
    check(len(stations) == len(rows), "Duplicate stations")
    return dict(url=SOURCE + kind, license=LICENSE, received=t, updated=data["last_updated"],
                sha256=sha256(raw).hexdigest(), ttl=data["ttl"], stations=stations)


def fresh(snapshot):
    return -5 <= snapshot["received"] - snapshot["updated"] <= MAX_LAG


def valid(s, snapshot):
    r = snapshot["stations"].get(s, {})
    return (type(r.get("last_reported")) is int
            and -5 <= snapshot["received"] - r["last_reported"] <= MAX_AGE
            and all(type(r.get("num_" + k + "_available")) is int and r["num_" + k + "_available"] >= 0
                    for k in LEADS)
            and all(r.get(k) in (0, 1) for k in ("is_installed", "is_renting", "is_returning")))


def count(s, snapshot, kind):
    r = snapshot["stations"][s]
    if not (r["is_installed"] and r["is_renting" if kind == "bikes" else "is_returning"]):
        return 0
    return r["num_" + kind + "_available"]


def meters(p, q):
    a, b = math.radians(p["lat"]), math.radians(q["lat"])
    h = math.sin((a-b)/2)**2 + math.cos(a)*math.cos(b)*math.sin(math.radians(p["lon"]-q["lon"])/2)**2
    return round(12742000 * math.asin(math.sqrt(h)))


def candidates(case):
    for x, a in case["bikes"].items():
        for y, b in case["docks"].items():
            walk = a["walk"] + b["walk"]
            if walk <= case["max_walk"] and 900 <= meters(a, b) <= 3000:
                yield x+y, a, b, walk


def choose(case, truth=None):
    def key(option):
        xy, a, b, walk = option
        if truth is not None:
            bikes = count(a["id"], truth["bikes"], "bikes")
            docks = count(b["id"], truth["docks"], "docks")
        else:
            bikes, docks = a["current"], b["current"]
        return (-min(bikes, docks), walk, xy)
    return min(candidates(case), key=key)[0]


def scenarios(info, first, last):
    check(all(map(fresh, (info, first, last))), "Stale or future input feed")
    check(last["updated"] > first["updated"] and 60 <= last["received"] - first["received"] <= 180,
          "Feed did not advance on schedule")
    pos, rng = info["stations"], random.Random(SEED)
    available = sorted(s for s in pos if valid(s, first) and valid(s, last) and
                       all(last["stations"][s][f] for f in ("is_installed", "is_renting", "is_returning")))
    rng.shuffle(available)
    used, options = set(), []
    for anchor in available:
        group = sorted((meters(pos[anchor], pos[s]), s) for s in available if s != anchor)[:3]
        if len(group) == 3 and group[-1][0] <= 550:
            options.append((anchor, [(0, anchor)] + group))
    pool = []
    for anchor, pickup in options:
        for other, dropoff in options:
            if not 1250 <= meters(pos[anchor], pos[other]) <= 2400:
                continue
            ids = [s for _, s in pickup+dropoff]
            if len(set(ids)) != 8:
                continue
            case = {"max_walk": 580}
            for kind, group, labels in [("bikes", pickup, "ABCD"), ("docks", dropoff, "WXYZ")]:
                case[kind] = {key: dict(id=s, walk=d, **pos[s], previous=count(s, first, kind),
                                       current=count(s, last, kind))
                              for key, (d, s) in zip(labels, group)}
            buffers = [min(a["current"], b["current"]) for _, a, b, _ in candidates(case)]
            if not 3 <= max(buffers) <= 9:
                continue
            n = max(3, max(buffers) - rng.randrange(2))
            if not 1 <= sum(v >= n for v in buffers) <= 4:
                continue
            case["people"] = n
            changes = sum(v["current"] != v["previous"] for kind in LEADS for v in case[kind].values())
            pool.append((-changes, len(pool), ids, case))
    cases = {}
    for _, _, ids, case in sorted(pool):
        if not used.intersection(ids):
            used.update(ids)
            cases[f"ride-{len(cases)+1:02d}"] = case
            if len(cases) == COUNT:
                break
    check(len(cases) == COUNT, "Insufficient disjoint cases")
    return cases


def prompt(case, first, last):
    local = datetime.fromtimestamp(last["updated"], ZoneInfo("America/Toronto"))
    question = [
        f"Toronto bike share, {local:%A %Y-%m-%d %H:%M:%S %Z}. Forecast for {case['people']} riders.",
        "Select ONE pickup station and ONE return station in advance. Every rider needs a bike at pickup "
        "and an empty dock at return, all at the same stations. Any bike type works. No reservations or backup.",
        "A pass requires both counts at least the group size on future public feeds, approximately 30 and 45 "
        "minutes after all forecasts lock. The common lock may be up to 15 minutes from this observation.",
        "No ride is made. The clock never shifts for a farther station. Walking distances are straight-line meters. "
        "Only the listed pairs meet the 580 m combined walk and 900–3000 m straight-line ride constraints.",
        f"Counts show {last['updated'] - first['updated']} seconds ago -> now. Coordinates are latitude, longitude."
    ]
    for kind in LEADS:
        question.append(kind + ":")
        for key, item in case[kind].items():
            question.append(f"{key} {item['lat']:.5f},{item['lon']:.5f}   {item['walk']}m walk   "
                            f"{item['previous']} -> {item['current']}")
    question.append("Allowed pairs: " + ", ".join(x for x, *_ in candidates(case)))
    question.append('Return exactly {"pair":"XY"} replacing XY with a listed two-letter code.')
    return clients.COMMON + "\n".join(question)


def sample():
    first = fetch("status")
    check(fresh(first), "Stale first status")
    print("Inputs", stamp(first["updated"]), flush=True)
    time.sleep(max(65, first["ttl"] + 1))
    info = fetch("information")
    last = fetch("status")
    cases = scenarios(info, first, last)
    return dict(info=info, first=first, last=last, cases=cases)


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def freeze(folder, workers):
    check(not folder.exists(), "Use a new run directory")
    versions = {m: clients.version(m) for m in MODELS}
    record = sample()
    items = {cid: prompt(case, record["first"], record["last"]) for cid, case in record["cases"].items()}
    code = {p: file_hash(clients.ROOT / p) for p in ("prospective/ride.py", "mim/clients.py", "mim/run.py")}
    manifest = dict(**record, prompts=items, cli=versions, code=code, models=list(MODELS), seed=SEED,
                    leads=LEADS, grace=GRACE, effort="high", trials=1,
                    policy={cid: choose(case) for cid, case in record["cases"].items()})
    write_new(folder / "tasks.json", manifest)
    print("Frozen tasks", digest(manifest), flush=True)

    def attempt(job):
        cid, model = job
        began = now()
        try:
            turn = clients.generate(model, "high", items[cid])
        except clients.Unavailable as error:
            turn = dict(unavailable=str(error), model=model)
        outcome = dict(**turn, case=cid, began=began, ended=now(), prompt_hash=digest(items[cid]))
        write_new(folder / "responses" / model / (cid + ".json"), outcome)
        print(stamp(now()), model, cid, turn.get("unavailable", "recorded"), flush=True)
        return outcome

    jobs = list(itertools.product(items, MODELS))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        responses = list(pool.map(attempt, jobs))
    locked = now()
    check(locked - record["last"]["updated"] <= 900, "Forecast round exceeded 15-minute precommit window")
    check(any("raw" in r for r in responses), "No model was reachable")
    lock = dict(locked=locked, tasks=digest(manifest), responses=digest(responses),
                targets={k: locked+v for k,v in LEADS.items()})
    write_new(folder / "lock.json", lock)
    print("COMMIT", digest(lock), stamp(locked), "Observe", *map(stamp, lock["targets"].values()), flush=True)


def read_locked(folder, expected):
    manifest, lock = load(folder / "tasks.json"), load(folder / "lock.json")
    check(digest(lock) == expected and digest(manifest) == lock["tasks"], "Commitment mismatch")
    check(manifest["code"]["prospective/ride.py"] == file_hash(Path(__file__)), "Changed scorer")
    check(manifest["models"] == list(MODELS) and manifest["leads"] == LEADS and
          manifest["seed"] == SEED and manifest["grace"] == GRACE, "Wrong protocol")
    cases = scenarios(manifest["info"], manifest["first"], manifest["last"])
    check(cases == manifest["cases"], "Different task selection")
    age = lock["locked"] - manifest["last"]["updated"]
    check(0 <= age <= 900 and lock["targets"] == {k: lock["locked"]+v for k,v in LEADS.items()},
          "Invalid timing")
    responses = []
    for cid, case in cases.items():
        text = prompt(case, manifest["first"], manifest["last"])
        check(manifest["prompts"][cid] == text and choose(case) == manifest["policy"][cid], "Changed task")
        for model in MODELS:
            row = load(folder / "responses" / model / (cid + ".json"))
            check(row["case"] == cid and row["model"] == model and row["prompt_hash"] == digest(text)
                  and manifest["last"]["received"] <= row["began"] <= row["ended"] <= lock["locked"],
                  "Invalid response order or identity")
            responses.append(row)
    check(digest(responses) == lock["responses"], "Model decisions changed")
    return cases, responses, lock


def capture(target):
    errors = []
    while now() < target + GRACE:
        if now() < target:
            time.sleep(min(target-now(), 20))
            continue
        try:
            data = fetch("status")
            if fresh(data) and target <= data["received"] <= target + GRACE and data["updated"] >= target:
                return dict(snapshot=data, attempts=errors)
            errors.append(dict(received=data["received"], updated=data["updated"], error="outside window"))
            pause = max(12, data["ttl"] + 1)
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append(dict(received=now(), error=type(error).__name__))
            pause = 15
        time.sleep(pause)
    return dict(snapshot=None, attempts=errors, missed_at=now())


def collect(folder, expected):
    _, _, lock = read_locked(folder, expected)
    for kind, target in lock["targets"].items():
        path = folder / (kind + ".json")
        if not path.exists():
            result = capture(target)
            write_new(path, result)
            print(kind, "snapshot" if result["snapshot"] else "MISSING", digest(result), flush=True)
    result = replay(folder, expected)
    write_new(folder / "results.json", result)
    print(json.dumps(result["summary"], indent=2), flush=True)


def grade(case, pair, truth):
    for xy, a, b, walk in candidates(case):
        if pair == xy:
            bikes = count(a["id"], truth["bikes"], "bikes")
            docks = count(b["id"], truth["docks"], "docks")
            return dict(pair=xy, walk=walk, bikes=bikes, docks=docks, success=min(bikes, docks) >= case["people"])
    return dict(success=False, error="invalid selection")


def replay(folder, expected):
    cases, responses, lock = read_locked(folder, expected)
    snapshots, hashes = {}, {}
    for kind, target in lock["targets"].items():
        record = load(folder / (kind + ".json"))
        snap = record["snapshot"]
        hashes[kind] = digest(record)
        if snap:
            check(fresh(snap) and target <= snap["received"] <= target+GRACE and snap["updated"] >= target,
                  "Ineligible observation")
            snapshots[kind] = snap
        else:
            check(record["missed_at"] >= target+GRACE, "Premature missing observation")
    rows = []
    controls = ["greedy", "hindsight"]
    for cid, case in cases.items():
        row = {"case": cid, "people": case["people"], "results": {}}
        rows.append(row)
        stale = [v["id"] for k in LEADS for v in case[k].values()
                 if k not in snapshots or not valid(v["id"], snapshots[k])]
        if stale:
            row["excluded"] = stale
            continue
        for name in controls:
            pair = choose(case, snapshots if name == "hindsight" else None)
            row["results"][name] = grade(case, pair, snapshots)
        for response in responses:
            if response["case"] != cid:
                continue
            model = response["model"]
            if "unavailable" in response:
                row["results"][model] = dict(success=None, error=response["unavailable"])
                continue
            value = parse(response["raw"]) or {}
            pair = value.get("pair") if set(value) == {"pair"} else None
            row["results"][model] = grade(case, pair, snapshots)
    entered = [r["results"] for r in rows if "excluded" not in r]
    paired = [r for r in entered if all(v["success"] is not None for v in r.values())]
    summary = {}
    for name in [*MODELS, *controls]:
        valid_rows = [r for r in entered if r[name]["success"] is not None]
        summary[name] = dict(n=len(valid_rows), passes=sum(r[name]["success"] for r in valid_rows),
                             paired_n=len(paired), paired_passes=sum(r[name]["success"] for r in paired))
    return dict(commit=expected, locked=stamp(lock["locked"]), observations=hashes,
                source=SOURCE+"status", license=LICENSE, targets={k: stamp(t) for k,t in lock["targets"].items()},
                feed_times={k: stamp(s["updated"]) for k,s in snapshots.items()},
                cases=rows, summary=summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["run", "collect", "audit"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--commit")
    args = parser.parse_args()
    folder = args.folder
    check(folder.resolve().is_relative_to(ROOT), "Choose a folder inside prospective/")
    if args.mode == "run":
        freeze(folder, args.workers)
        collect(folder, digest(load(folder / "lock.json")))
    elif args.mode == "collect":
        collect(folder, args.commit)
    else:
        result = replay(folder, args.commit)
        check(result == load(folder / "results.json"), "Report changed")
        print("Verified", digest(result), result["summary"])


if __name__ == "__main__":
    main()
