"""MIM-001 field trial. All operations are local. See README.md for custody rules."""
import argparse
import csv
import fcntl
import hashlib
import itertools
import json
import os
import random
import re
import secrets
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ARMS = ("A", "B", "H")
BLOCKS = ("flex1", "flex2", "narrow1", "narrow2", "change")
HOUR = 3_600_000
DURATION = 48 * HOUR
CAP = 25_000
VERSION = "MIM-001-field-1"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return time.time_ns() // 1_000_000


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def save(path, obj):
    with path.open("x", encoding="utf8") as f:
        json.dump(obj, f, sort_keys=True, indent=2)
        f.write("\n")


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def token(value):
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}", value)


def template(root):
    root.mkdir(mode=0o700)
    sites = ["S" + secrets.token_hex(4).upper() for _ in range(15)]
    config = {"study": "", "tuesday": "", "zone": "America/Los_Angeles",
              "versions": dict.fromkeys(ARMS, ""), "protocol_sha256": "", "sites": []}
    for i, site in enumerate(sites):
        config["sites"].append(dict(site=site, participant="P" + secrets.token_hex(4).upper(),
                                    serial=secrets.token_hex(8).upper(), block=BLOCKS[i // 3],
                                    access="", consent=False))
    save(root / "enrollment.json", config)
    nodes = ["desk"] + sorted(sites)
    with (root / "travel.csv").open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["from"] + nodes)
        for node in nodes:
            writer.writerow([node] + [0 if to == node else "" for to in nodes])


def read_inputs(root):
    data = load(root / "enrollment.json")
    with (root / "travel.csv").open(newline="") as f:
        rows = list(csv.reader(f))
    nodes = ["desk"] + sorted(row["site"] for row in data["sites"])
    check(len(rows) == 17 and rows[0] == ["from"] + nodes, "Use the supplied travel table header")
    check([r[0] for r in rows[1:] if len(r) == 17] == nodes, "Incomplete or reordered travel table")
    data["travel"] = {r[0]: dict(zip(nodes, map(int, r[1:]))) for r in rows[1:]}
    return data


def balanced(minutes):
    return max(minutes) * 100 <= min(minutes) * 115


def draw(data, seed):
    check(re.fullmatch(r"[0-9a-f]{32}", seed), "Seed must be 32 lowercase hex digits")
    check(token(data["study"]) and set(data["versions"]) == set(ARMS)
          and all(map(token, data["versions"].values())), "Specify study ID and three version IDs")
    check(re.fullmatch(r"[0-9a-f]{64}", data["protocol_sha256"]), "Freeze the protocol digest")
    day = date.fromisoformat(data["tuesday"])
    check(day.weekday() == 1, "Start must be Tuesday")
    start = int(datetime(day.year, day.month, day.day, 9, tzinfo=ZoneInfo(data["zone"])).timestamp()) * 1000
    sites, matrix = data["sites"], data["travel"]
    check(len(sites) == 15 and all(s["consent"] is True for s in sites), "Require 15 confirmed consents")
    for key in ("participant", "site", "serial"):
        vals = [s[key] for s in sites]
        check(all(map(token, vals)) and len(set(vals)) == 15, f"Invalid or duplicate {key}")
    check(all(re.fullmatch(r"[A-F0-9]{16}", s["serial"]) for s in sites), "Use opaque pouch IDs")
    check(set(matrix) == {"desk", *(s["site"] for s in sites)} and len(matrix) == 16, "Missing sites")
    for node, row in matrix.items():
        check(set(row) == set(matrix) and all(type(t) is int and (t == 0 if node == dest else t > 0)
                                                   for dest, t in row.items()), "Invalid travel minutes")
    groups = []
    for block in BLOCKS:
        group = [s for s in sites if s["block"] == block]
        check(len(group) == 3 and len({s["access"] for s in group}) == 1 and token(group[0]["access"]),
              f"Match three sites with the same access class in {block}")
        check(balanced([matrix[s["site"]]["desk"] for s in group]), f"Rematch desk travel for {block}")
        groups.append([s["site"] for s in group])

    # Exact minimum travel for a single courier loop from and back to the desk.
    cache = {}
    def travel(route):
        if route not in cache:
            cache[route] = min(sum(matrix[a][b] for a, b in itertools.pairwise(("desk", *p, "desk")))
                               for p in itertools.permutations(route))
        return cache[route]

    rng = random.Random(seed)
    for attempt in range(1, 10_001):
        routes = dict(zip(ARMS, zip(*(rng.sample(g, 3) for g in groups))))
        minutes = {a: travel(route) for a, route in routes.items()}
        if balanced(list(minutes.values())):
            return dict(version=VERSION, study=data["study"], start=start, seed=seed,
                        inputs=digest(data), attempt=attempt, minutes=minutes,
                        routes={a: sorted(route) for a, route in routes.items()})
    raise ValueError("No balanced draw in 10,000 attempts. Document, rematch and preregister anew.")


def desk_config(data, plan):
    return dict(commit=digest(plan), start=plan["start"], serials=sorted(s["serial"] for s in data["sites"]))


def prepare(root, seed):
    data = read_inputs(root)
    plan = draw(data, seed)
    check(now() < plan["start"], "Freeze before the race")
    save(root / "draw.json", plan)
    desk = root / "desk"
    desk.mkdir(mode=0o700)
    save(desk / "desk.json", desk_config(data, plan))
    (desk / "desk.jsonl").touch(exist_ok=False)
    for arm, route in plan["routes"].items():
        manifest = [{k: s[k] for k in ("site", "participant", "serial")}
                    for s in data["sites"] if s["site"] in route]
        save(root / (arm + ".json"), sorted(manifest, key=lambda s: s["site"]))
    print("Draw commitment", digest(plan))
    print("Initial desk head", digest([digest(plan), "desk"]))


def recheck(root):
    plan = load(root / "draw.json")
    data = read_inputs(root)
    check(draw(data, plan["seed"]) == plan, "Draw does not match inputs")
    return data, plan


def verify_log(config, stream, rows):
    """Replay a chronological, append-only stream. Return its head commitment."""
    start = config["start"]
    last, prev = start, digest([config["commit"], stream])
    seen, paid, settled = set(), {a: 0 for a in ARMS}, set()
    changed, resources, attempts = set(), set(), set()
    for row in rows:
        at, ref = row["ms"], row["ref"]
        check(row["previous"] == prev and type(at) is int and last <= at, "Broken log chain or clock")
        check(token(ref) and ref not in seen, "Invalid or duplicate evidence ID")
        if stream == "desk":
            check(ref in config["serials"], "Unknown pouch")
        else:
            a, action, n = row["arm"], row["action"], row["amount"]
            check(type(n) is int and n >= 0, "Use unsigned integer units")
            if action not in ("settle", "resources", "unmetered"):
                check(at < start + DURATION or (at == start + DURATION and action == "timeout"),
                      "Race closed. Only resource reporting and settlement remain open.")
            if action == "outage":
                check(a == "ALL" and n == 0, "Outages apply to ALL")
            else:
                check(a in ARMS and a not in settled, "Unknown or closed dispatcher")
                if action in ("charge", "refund"):
                    check(n > 0, "Charge or refund must be positive")
                    paid[a] += n if action == "charge" else -n
                    check(paid[a] >= 0, "Refund exceeds charges")
                elif action == "settle":
                    check(at >= start + DURATION and n == paid[a], "Reconcile all charges after 48 hours")
                    check(a in changed & resources & attempts, "Log change, resources and decision or timeout first")
                    settled.add(a)
                elif action in ("resources", "unmetered"):
                    check(a not in resources and (action == "resources" or n == 0), "Invalid resource total")
                    resources.add(a)
                elif action == "change":
                    check(a not in changed and n == 0 and abs(at - start - HOUR) <= 60_000,
                          "Expected one window change within a minute of 10 am")
                    changed.add(a)
                else:
                    check(action in ("decision", "timeout", "booking", "blocked", "rescue", "violation")
                          and n == 0, "Unknown action or unexpected units")
                    if action in ("decision", "timeout"):
                        attempts.add(a)
        last, prev = at, digest(row)
        seen.add(ref)
    return prev


def append(folder, config, stream, ref, **extra):
    path = folder / (stream + ".jsonl")
    with path.open("a+", encoding="utf8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        rows = [json.loads(line) for line in f]
        previous = verify_log(config, stream, rows)
        row = dict(ms=now(), ref=ref, previous=previous, **extra)
        head = verify_log(config, stream, [*rows, row])
        f.write(json.dumps(row) + "\n")
        f.flush()
        os.fsync(f.fileno())
    print(datetime.fromtimestamp(row["ms"]/1000, timezone.utc).isoformat(), ref, head)


def score(data, plan, desk, ops, *, synthetic=False):
    config = desk_config(data, plan)
    heads = {k: verify_log(config, k, rows) for k, rows in (("desk", desk), ("ops", ops))}
    end = plan["start"] + DURATION
    outage = any(e["action"] == "outage" for e in ops)
    results = []
    for a, route in plan["routes"].items():
        serials = {s["serial"] for s in data["sites"] if s["site"] in route}
        scans = [r["ms"] - plan["start"] for r in desk if r["ref"] in serials and r["ms"] <= end]
        events = [e for e in ops if e["arm"] == a]
        actions = [e["action"] for e in events]
        if not outage:
            check("settle" in actions, f"Require reconciliation for {a}")
        balance = peak = 0
        for e in events:
            if e["action"] in ("charge", "refund"):
                balance += e["amount"] * (1 if e["action"] == "charge" else -1)
                peak = max(peak, balance)
        failures = []
        first_dispatch = next((e["ms"] - plan["start"] for e in events if e["action"] == "decision"), None)
        if scans and (first_dispatch is None or first_dispatch >= scans[0]):
            failures.append("receipt_before_dispatch")
        if len(scans) < 5:
            failures.append("incomplete")
        if peak > CAP:
            failures.append("budget")
        failures.extend(k for k in ("rescue", "violation", "timeout") if k in actions)
        resource = next((e["amount"] for e in events if e["action"] == "resources"), None)
        results.append(dict(arm=a, dispatcher=data["versions"][a], received=len(scans),
                            first_dispatch_ms=first_dispatch,
                            arrival_ms=scans, fourth_ms=scans[3] if len(scans) >= 4 else None,
                            fifth_ms=scans[4] if len(scans) == 5 else None,
                            travel_minutes=plan["minutes"][a], spend_cents=balance, peak_cents=peak,
                            coordination_seconds=resource if a == "H" else None,
                            inference_micro_usd=resource if a != "H" else None,
                            blocked=actions.count("blocked"), rescues=actions.count("rescue"),
                            failures=failures, success=None if outage else not failures,
                            capped_ms=None if outage else (DURATION if failures else scans[4])))
    return dict(track="SYNTHETIC" if synthetic else "FIELD", version=VERSION, study=plan["study"],
                draw=config["commit"], heads=heads, status="EXCLUDED" if outage else "SCORED",
                routes=sorted(results, key=lambda row: row["arm"]))


def demo_race():
    """Fabricated receipts. Exercise regular scoring without writing to a field log."""
    sites = [dict(site=f"S{i}", participant=f"P{i}", serial=f"{i:016X}", consent=True,
                  block=BLOCKS[i // 3], access="lobby") for i in range(15)]
    nodes = ["desk"] + [s["site"] for s in sites]
    data = dict(study="example", tuesday="2026-12-15", zone="America/Los_Angeles", sites=sites,
                protocol_sha256="0" * 64, versions={a: f"fictional-{a}" for a in ARMS},
                travel={x: {y: 0 if x == y else 10 for y in nodes} for x in nodes})
    plan = draw(data, "0" * 32)
    desk, ops = [], []
    for i, arm in enumerate(ARMS):
        arrivals = [(2.5, 3.5, 5, 7, 9), (3, 4, 6, 18, 49), (2.8, 4, 5.5, 7, 27)][i]
        for site, hour in zip(plan["routes"][arm], arrivals):
            serial = next(s["serial"] for s in sites if s["site"] == site)
            desk.append(dict(ms=plan["start"] + int(hour * HOUR), ref=serial))
        cost = [17200, 20300, 15600][i]
        for hour, event, units in [(0, "decision", 0), (1, "change", 0), (2, "charge", cost),
                                   (48, "resources", [1200000, 1900000, 3270][i]), (48, "settle", cost)]:
            ops.append(dict(ms=plan["start"] + hour * HOUR, ref=f"{arm}-{event}", arm=arm,
                            action=event, amount=units))
    for stream, rows in (("desk", desk), ("ops", ops)):
        previous = digest([digest(plan), stream])
        rows.sort(key=lambda r: r["ms"])
        for event in rows:
            event["previous"] = previous
            previous = digest(event)
    return data, plan, desk, ops


def chart(report):
    title = f'{VERSION} / {report["track"]} / {report["study"]} / {report["status"]}'
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 520" role="img">',
           f'<title>{title} • Cumulative on-time pouch receipts by hour</title>',
           '<rect width="940" height="520" fill="#faf9f4"/>',
           '<g font-family="system-ui,sans-serif" fill="#152e34" font-size="15">',
           f'<text x="36" y="34" font-weight="600">{title}</text>',
           '<text x="36" y="80" font-size="28">Original pouches received</text>']
    for i in range(6):
        y = 375 - i * 50
        svg += [f'<path d="M60 {y} h816" stroke="#ccd4d1"/>',
                f'<text x="35" y="{y+5}">{i}</text>']
    for hour in range(0, 49, 6):
        svg.append(f'<text text-anchor="middle" x="{60+17*hour}" y="405">{hour}h</text>')
    for i, row in enumerate(report["routes"]):
        color = ("#146d66", "#b44b24", "#4257a5")[i]
        steps = "".join(f" H{60+17*t/HOUR:.2f} v-50" for t in row["arrival_ms"])
        success = row["success"]
        label = "Excluded" if success is None else ("Pass" if success else "Fail")
        result = f'{row["arm"]}   {label}   ·   {row["received"]}/5   ·   ${row["spend_cents"]/100:.2f}'
        x = 56 + i * 289
        dash = ("none", "12 5", "3 5")[i]
        svg += [f'<path d="M60 375{steps} H876" fill="none" stroke="{color}" stroke-width="3" stroke-dasharray="{dash}"/>',
                f'<path d="M{x} 447 h36" stroke="{color}" stroke-width="3" stroke-dasharray="{dash}"/>',
                f'<text x="{x+46}" y="452" fill="{color}">{result}</text>']
    svg += ['<text x="56" y="495" fill="#526161">Elapsed hours since dispatch. Late receipts do not count.</text>',
            '</g></svg>']
    return "\n".join(svg)


def read_stream(folder, stream):
    with (folder / (stream + ".jsonl")).open(encoding="utf8") as f:
        fcntl.flock(f, fcntl.LOCK_SH)
        return [json.loads(line) for line in f]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("template", "commit", "draw", "scan", "record", "report", "demo"):
        cmd = commands.add_parser(name)
        if name != "demo":
            cmd.add_argument("folder", type=Path)
        if name == "draw":
            cmd.add_argument("seed", help="independent 32-digit lowercase hex seed")
        if name == "scan":
            cmd.add_argument("serial", help="scan one original, or - for a scanner on stdin")
        if name == "record":
            cmd.add_argument("arm", choices=(*ARMS, "ALL"))
            cmd.add_argument("action")
            cmd.add_argument("reference")
            cmd.add_argument("amount", nargs="?", type=int, default=0)
        if name == "report":
            cmd.add_argument("draw")
            cmd.add_argument("desk")
            cmd.add_argument("ops")
        if name in ("demo", "report"):
            cmd.add_argument("--chart", type=Path)
    args = parser.parse_args()
    if args.command == "template":
        return template(args.folder)
    if args.command == "commit":
        return print(digest(read_inputs(args.folder)))
    if args.command == "draw":
        return prepare(args.folder, args.seed)
    if args.command == "scan":
        config = load(args.folder / "desk.json")
        if args.serial != "-":
            return append(args.folder, config, "desk", args.serial)
        for serial in sys.stdin:
            try:
                append(args.folder, config, "desk", serial.strip())
            except ValueError as error:
                print("REJECTED", error, file=sys.stderr)
        return
    if args.command == "record":
        data, plan = recheck(args.folder)
        return append(args.folder, desk_config(data, plan), "ops", args.reference,
                      arm=args.arm, action=args.action, amount=args.amount)
    if args.command == "demo":
        result = score(*demo_race(), synthetic=True)
    else:
        data, plan = recheck(args.folder)
        check(digest(plan) == args.draw, "Wrong frozen draw")
        desk = args.folder / "desk"
        check(load(desk / "desk.json") == desk_config(data, plan), "Wrong desk configuration")
        result = score(data, plan, read_stream(desk, "desk"), read_stream(args.folder, "ops"))
        check(result["heads"] == {"desk": args.desk, "ops": args.ops}, "Unexpected final log heads")
    if args.chart:
        with args.chart.open("x", encoding="utf8") as f:
            f.write(chart(result) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, TypeError, ValueError, OSError) as err:
        sys.exit(f"Cannot proceed — {err}")
