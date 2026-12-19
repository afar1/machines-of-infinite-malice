"""Generate the offline reader exercise from frozen development observations and scorers."""
from argparse import ArgumentParser
from base64 import b64encode
from functools import partial
from hashlib import sha256
from itertools import permutations, combinations
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mim import transit, inspections
from mim.run import digest

HERE = Path(__file__).resolve().parent
pack = partial(json.dumps, separators=(",", ":"), ensure_ascii=True)


def frozen(env, track, case_ids):
    manifest = json.loads((ROOT / "runs" / track / "manifest.json").read_text())
    filename = "mim/" + Path(env.__file__).name
    material = manifest["material"]
    if sha256((ROOT / filename).read_bytes()).hexdigest() != material["files"][filename]:
        raise ValueError(f"{filename} changed since freeze")
    for cid in case_ids:
        state = env.start(cid)
        if digest([state, env.observe(state)]) != material["initial"][cid]:
            raise ValueError(f"Observation changed since freeze for {cid}")
        yield state


def seal(env, state, actions, key, outcome):
    scores = {}
    total = 5 if env is transit else 3
    for action in actions:
        result = env.score(env.step(state, action))
        hits = round(result["progress"] * total)
        if not result["done"] or result["success"] != (hits == total):
            raise ValueError("Unexpected scoring rule")
        scores[key(action)] = hits
    if len(scores) != (30 if env is transit else 56):
        raise ValueError("Unexpected number of legal choices")
    rule, best = key(env.baseline(state)), key(env.witness(state))
    if scores[best] != max(scores.values()):
        raise ValueError("Unexpected hindsight bound")
    # Offline pages cannot secure a hidden answer. Keep reveals out of the rendered
    # page and the accessibility tree until the user commits.
    return b64encode(pack(dict(scores=scores, rule=rule, best=best, outcome=outcome)).encode()).decode()


def dispatches():
    table = ROOT / "data/transit/cases.json"
    expected = json.loads((ROOT / "runs/dispatch/manifest.json").read_text())["material"]["files"]
    if sha256(table.read_bytes()).hexdigest() != expected["data/transit/cases.json"]:
        raise ValueError("Flight data changed since freeze")
    data = json.loads(table.read_text())
    for state in frozen(transit, "dispatch", [f"transit-{n:02}" for n in range(1, 13)]):
        c = data[state["case_id"]]
        units = [k for k, v in c["stock"].items() for _ in range(v)]
        actions = ({"dispatch": dict(zip(c["deadlines"], order))} for order in sorted(set(permutations(units))))
        def key(action):
            return "".join(action["dispatch"][k] for k in c["deadlines"])
        schedule = {d: {k: [r["arrival"], r["prior_hits"], r["prior_n"]] for k, r in flights.items()}
                    for d, flights in c["options"].items()}
        arrivals = {d: {k: r["arrival"] + r["delay"] if r["delay"] is not None else None
                        for k, r in flights.items()} for d, flights in c["options"].items()}
        sealed = seal(transit, state, actions, key, dict(day=c["date"], arrivals=arrivals))
        yield dict(stock=c["stock"], limits=c["deadlines"], schedule=schedule, reveal=sealed)


def rosters():
    ids = [f"nyc-{month:02}-{n}" for month in (1, 2) for n in range(1, 5)]
    for state in frozen(inspections, "inspections", ids):
        sites = state["sites"]
        public = {k: {attr: site[attr] for attr in ("label", "summary", "seen", "recent")}
                  for k, site in sites.items()}
        actions = ({"visit": list(group)} for group in combinations(sites, 3))
        key = lambda action: "".join(sorted(action["visit"]))
        failures = [k for k, v in sites.items() if not v["passed"]]
        yield dict(sites=public, reveal=seal(inspections, state, actions, key, dict(failures=failures)))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Recompute without writing the page")
    args = parser.parse_args()
    data = pack([list(dispatches()), list(rosters())]).replace("<", "\\u003c")
    html = (HERE / "template.html").read_text(encoding="utf8")
    output = HERE / "index.html"
    rendered = html.replace("%%CASES%%", data)
    if args.check:
        if rendered != output.read_text(encoding="utf8"):
            raise SystemExit("Reader exercise differs from the frozen cases or the template")
        print("Verified 12 dispatches and eight rosters against the frozen scorers.")
    else:
        output.write_text(rendered, encoding="utf8")
