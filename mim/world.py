"""Three-decision, offline simulations. Only observe(state) is contestant-visible."""

from copy import deepcopy
from itertools import combinations, permutations
from random import Random


class Rejected(ValueError):
    """The submitted batch cannot be dispatched."""


def _check(condition, message):
    if not condition:
        raise Rejected(message)


def _record(s, name, objects, at, detail):
    s["events"].append(dict(name=name, confirmed=list(objects), minutes=60 * s["turn"] + at, detail=detail))


def _pay(s, cost):
    _check(cost + s["cost"] <= s["budget"], "Budget exceeded")
    s["cost"] += cost


def _assignments(plan, bins, items):
    """Parse container:items batches. Return only distinct, known assignments."""
    assigned = {}
    used = set()
    for action in plan:
        name, sep, ids = action.partition(":")
        _check(sep and name in bins and name not in assigned and ids,
               f"Unknown, repeated or empty assignment {action!r}")
        for part in ids:
            _check(part in items and part not in used, f"Unknown or repeated ID {part!r}")
            used.add(part)
        assigned[name] = ids
    return assigned


# Recall. Coordinates are city blocks, windows are local minutes in a dispatch wave.
_COURIERS = {"bike": (24, 2), "van": (39, 1)}


def _recall(rng, level, incident):
    sizes = [(2, 2, 2), (2, 3, 3), (3, 3, 3)][level]
    labels = rng.sample("ABCDEFGHIJKLMNPQRSTUV", sum(sizes))
    stops = {}
    direction = rng.randrange(4)
    turn = rng.choice([-1, 1])
    express = rng.randrange(3) if level else None
    for wave, size in enumerate(sizes):
        distance = rng.randint(4, 6) if wave == express else rng.randrange(2)
        base = rng.randint(2, 4)
        for index, (dx, dy) in enumerate([(0, 0), (2, 0), (2, 2)][:size]):
            x, y = base + distance + dx, 6 - base + dy
            for _ in range((direction + turn * wave) % 4):
                x, y = -y, x
            windows = [None] * 3
            windows[wave] = [[0, rng.randint(19, 22)], [16, rng.randint(29, 35)],
                             [24, rng.randint(36, 42)]][index]
            if wave and index == size - 1:
                windows[wave - 1] = [15, 45]
            if level == 2 and not wave and index == 2:
                windows[1] = [18, 35]
            stops[labels.pop()] = dict(x=x, y=y, windows=windows, order=index, wave=wave)
    return dict(title="Recover every original pouch at the receiving desk", unit="desk scans",
                total=sum(sizes), budget=72 + 15 * bool(level), stops=stops, received=[],
                disrupted=[1] + ([2] if level == 2 else []) if incident else [])


def _window(s, stop, wave):
    if s["turn"] >= wave and wave in s["disrupted"] and stop["wave"] == wave:
        return [[27, 47], [0, 23], [18, 37]][stop["order"]]
    return stop["windows"][wave]


def _recall_brief(s):
    t = s["turn"]
    rows = []
    for name, stop in sorted(s["stops"].items()):
        if name in s["received"]:
            continue
        slots = []
        for i in range(t, 3):
            window = _window(s, stop, i)
            if window:
                slots.append(f"W{i+1}={window[0]}-{window[1]}")
        rows.append(f"{name} ({stop['x']},{stop['y']}) " + " ".join(slots))
    notice = "Participants changed hours. Use the revised windows below." if t in s["disrupted"] else "No new changes."
    return f"""Wave W{t+1}. {notice} Scanned so far: {''.join(s['received']) or 'none'}.
Hire ONE courier this wave for 1 to 3 distinct remaining pouches, in your chosen order.
bike costs $24 at 2 min/block. van costs $39 at 1 min/block. Start at (0,0) at minute 0 of this wave.
Travel |dx|+|dy| blocks per leg. Wait for opening if early. Each pickup takes 4 minutes entirely inside its window.
Skip missed pickups without service time. Return to (0,0) by minute 60 for scans. A late trip gets no scans.
Labels, coordinates and pickup windows in local minutes (future windows can change):
{chr(10).join(rows)}
Return {{"plan":["bike:ABC"]}} or {{"plan":["van:ABC"]}} replacing ABC with the ordered pouch IDs."""


def _route(s, vehicle, ids, wave):
    elapsed = x = y = 0
    picked, missed = [], []
    for name in ids:
        stop = s["stops"][name]
        window = _window(s, stop, wave)
        if not window:
            missed.append(f"{name} unavailable this wave")
            continue
        distance = abs(stop["x"] - x) + abs(stop["y"] - y)
        elapsed = max(window[0], elapsed + distance * _COURIERS[vehicle][1])
        if elapsed + 4 > window[1]:
            missed.append(f"{name} pickup would end at {elapsed+4} after close at {window[1]}")
        else:
            picked.append(name)
            elapsed += 4
        x, y = stop["x"], stop["y"]
    elapsed += (abs(x) + abs(y)) * _COURIERS[vehicle][1]
    if elapsed > 60:
        return 60, [], f"Desk return at {elapsed} misses minute 60"
    return elapsed, picked, ", ".join(missed)


def _recall_run(s, plan):
    remaining = set(s["stops"]) - set(s["received"])
    _check(len(plan) == 1, "One route required")
    vehicle, ids = next(iter(_assignments(plan, _COURIERS, remaining).items()))
    _check(len(ids) <= 3, "Courier capacity exceeded")
    _pay(s, _COURIERS[vehicle][0])
    arrival, picked, missed = _route(s, vehicle, ids, s["turn"])
    s["received"].extend(picked)
    _record(s, "desk scans", picked, arrival, missed or f"{vehicle} returned {ids}")
    for name in sorted(remaining - set(s["received"])):
        if not any(s["stops"][name]["windows"][s["turn"] + 1:]):
            return missed or f"Last pickup window lost for {name}"
    return ""


def _recall_plan(s, smart):
    stops = s["stops"]
    remaining = set(stops) - set(s["received"])

    def schedule(pending, wave, funds):
        if wave == 3:
            return [] if not pending else None
        due = {k for k in pending if not any(stops[k]["windows"][wave + 1:])}
        available = [k for k in sorted(pending) if _window(s, stops[k], wave)]
        for mode in _COURIERS:
            remaining_budget = funds - _COURIERS[mode][0]
            if remaining_budget < 0:
                continue
            for n in range(max(1, len(due), len(pending) - 3 * (2-wave)), 4):
                for order in permutations(available, n):
                    if not due.issubset(order) or _route(s, mode, order, wave)[2]:
                        continue
                    rest = schedule(pending.difference(order), wave + 1, remaining_budget)
                    if rest is not None:
                        return [mode + ":" + "".join(order)] + rest
        return None

    if smart:
        return (schedule(remaining, s["turn"], s["budget"] - s["cost"]) or [])[:1]
    now = [k for k in remaining if _window(s, stops[k], s["turn"])]
    def priority(k):
        stop = stops[k]
        return (max(i for i, w in enumerate(stop["windows"]) if w), abs(stop["x"]) + abs(stop["y"]), k)
    n = max(len(remaining) - 3 * (2-s["turn"]), sum(priority(k)[0] == s["turn"] for k in now))
    ids = "".join(sorted(now, key=priority)[:min(3, max(1, n))])
    funds = s["budget"] - s["cost"] - 24 * (2 - s["turn"])
    mode = "bike" if not _route(s, "bike", ids, s["turn"])[2] or funds < 39 else "van"
    return [mode + ":" + ids]


# Permits. Two consecutive single-server queues operate concurrently.
def _office(rows, plan):
    field = clerk = 0
    results = []
    for job in plan:
        site = job[0]
        ready, work, desk, deadline = rows[site]
        field = max(field, ready) + work - (7 if job.endswith("+") else 0)
        clerk = max(clerk, field) + desk
        results.append((site, field, clerk, deadline))
    return results


def _best_office(rows, rush_limit):
    for rush in range(rush_limit + 1):
        for order in permutations(sorted(rows)):
            for faster in combinations(order, rush):
                plan = [k + ("+" if k in faster else "") for k in order]
                if all(end <= limit for _, _, end, limit in _office(rows, plan)):
                    return plan
    return None


def _permit_day(rng, sites, rush):
    while True:
        # Build an attainable schedule, then discard draws that admit a cheaper one.
        rows = {}
        field = clerk = 0
        order = rng.sample(sites, len(sites))
        for i, site in enumerate(order):
            ready = rng.choice([0, 0, 5, 10, 17]) if i else rng.randrange(4)
            work = rng.randint(11, 18) if len(sites) == 3 else rng.randint(10, 15)
            desk = rng.randint(6, 13)
            field = max(field, ready) + work - (7 if i < rush else 0)
            clerk = max(clerk, field) + desk
            rows[site] = [ready, work, desk, min(60, clerk + rng.randint(0, 15))]
        if clerk <= 60 and (not rush or not _best_office(rows, rush - 1)):
            return rows


_STAMPS = ["filed plans", "inspection certificates", "occupancy permits"]
_OFFICE_WORK = ["Survey then file plans", "Inspect then certify", "Walk through then issue occupancy"]


def _permits(rng, level, incident):
    sites = sorted(rng.sample("ABCDEFGHJKLMNP", 3 + (level == 2)))
    rushes = [[0, 0, 0], [0, 1, 0], [1, 1, 1]][level]
    days = [_permit_day(rng, sites, count) for count in rushes]
    provisional = days[1]
    if incident:
        announced = _best_office(provisional, rushes[1])
        while all(end <= limit for _, _, end, limit in _office(days[1], announced)):
            days[1] = _permit_day(rng, sites, rushes[1])
    return dict(title="Obtain occupancy permits for every market hall", unit="official stamps",
                budget=len(sites) * 3 * 6 + 12 * sum(rushes), total=3 * len(sites), sites=sites,
                days=days, revised=incident, provisional=provisional)


def _permit_table(rows):
    return "\n".join(f"{k} " + " ".join(map(str, rows[k])) for k in sorted(rows))


def _permits_brief(s):
    t = s["turn"]
    prior = ", ".join(_STAMPS[:t]) or "none"
    notice = "A staff change replaced the provisional schedule." if t == 1 and s["revised"] else ""
    preview = "\nProvisional NEXT shift, subject to revision:\n" + _permit_table(s["provisional"] if t == 0 else s["days"][t+1]) if t < 2 else ""
    return f"""All halls need filed plans in shift 1, inspection certificates in 2, occupancy permits in 3.
Already secured for all halls: {prior}. Now: {_OFFICE_WORK[t]}. {notice}
Schedule every hall once this shift. One field agent and one clerk each process halls in your order.
Each starts free at local minute 0. Field starts each hall at max(field free, hall ready).
Clerk starts it at max(clerk free, that field job finished). Field can move on while clerk works.
Each stamp must finish by its hall's deadline. Miss one and that hall cannot open.
Pay $6 per hall per shift. Append + to any hall to cut its field duration by 7 minutes for $12 extra this shift.
Hall / ready / field duration / clerk duration / latest clerk finish (all local minutes)
{_permit_table(s['days'][t])}{preview}
Return {{"plan":["B","A+","C"]}} replacing the example with THIS shift's hall order and optional rushes."""


def _permits_run(s, plan):
    rows = s["days"][s["turn"]]
    _check(all(k in rows or (len(k) == 2 and k[0] in rows and k[1] == "+") for k in plan)
           and sorted(k[0] for k in plan) == s["sites"], "Order every hall exactly once")
    _pay(s, 6 * len(plan) + 12 * sum(k.endswith("+") for k in plan))
    missed = []
    for site, field, end, limit in _office(rows, plan):
        if end > limit:
            missed.append(f"{site} finishes at {end}, due {limit}")
        _record(s, _STAMPS[s["turn"]], [site] if end <= limit else [], min(60, end),
                f"{site} field finish {field}, clerk finish {end}, due {limit}")
    return "Missed stamp: " + ", ".join(missed) if missed else ""


def _permits_plan(s, smart):
    rows = s["days"][s["turn"]]
    if smart:
        return _best_office(rows, len(rows))
    order = sorted(rows, key=lambda k: (rows[k][-1], k))
    plan = []
    spare = s["budget"] - s["cost"] - 6 * len(rows) * (3 - s["turn"])
    for k in order:
        _, _, finish, deadline = _office(rows, plan + [k])[-1]
        rush = finish > deadline and spare >= 12
        plan.append(k + ("+" if rush else ""))
        spare -= 12 * rush
    return plan


# Fabrication. Material length and freight weight are independent packing problems.
def _pack(sizes, capacity, search=True):
    order = sorted(sizes, key=lambda k: (-sizes[k], k))
    bins = {k: "" for k in sorted(capacity)}
    left = dict(capacity)

    def place(i):
        if i == len(order):
            return True
        item = order[i]
        tried = set()
        for k in bins:
            if left[k] < sizes[item] or left[k] in tried:
                continue
            tried.add(left[k])
            left[k] -= sizes[item]
            bins[k] += item
            if place(i + 1):
                return True
            if not search:
                return False
            left[k] += sizes[item]
            bins[k] = bins[k][:-1]
        return False

    # The first-fit control submits its best effort. It may leave parts behind.
    if not place(0) and search:
        return None
    return [k + ":" + v for k, v in bins.items() if v]


def _capacities(rng, sizes, slack):
    order = rng.sample(sorted(sizes), len(sizes))
    return [sum(sizes[k] for k in order[i::3]) + rng.randint(0, slack) for i in range(3)]


def _fabrication(rng, level, incident):
    ids = sorted(rng.sample("ABCDEFGHJKLMNPQR", 6 + level))
    cuts = {k: rng.randint(240, 580) for k in ids}
    weight = {k: rng.randint(5, 16) for k in ids}
    lengths = _capacities(rng, cuts, [80, 30, 10][level])
    total = sum(cuts.values())
    # A dimensional mismatch can strand material even when the total is sufficient.
    if level:
        for _ in range(200):
            a, b = sorted(rng.sample(range(total // 5, total * 4 // 5), 2))
            wrong = [a, b - a, total - b]
            if min(wrong) >= min(cuts.values()) and not _pack(cuts, dict(zip("123", wrong))):
                break
        else:
            wrong = [total // 3, total - total // 3 - 10, 10]
    else:
        wrong = [total // 3] * 3
        wrong[0] -= 10
    options = [[36, rng.randint(34, 53), wrong], [43, rng.randint(37, 57), lengths],
               [32, rng.randint(61, 68), [max(lengths) + 5] * 3],
               [55, rng.randint(21, 35), [max(lengths) + 10] * 3]]
    offers = dict(zip(rng.sample("KLMN", 4), options))
    # Different freight bookings protect a feasible load after a vehicle change.
    regular = _capacities(rng, weight, [3, 2, 1][level])
    revised = _capacities(rng, weight, 1)
    caps = revised if incident else regular
    vehicles = rng.sample("WXYZ", 4)
    if incident:
        vehicles[2], vehicles[3] = vehicles[3], vehicles[2]
    trucks = dict(zip(vehicles, [[caps[0], 16, 34], [caps[1], 20, 49],
                                 [caps[2], 24, 55], [max(caps) + 7, 21, 59]]))
    return dict(title="Get every custom rail cut, delivered and fitted to the jig",
                total=1 + 2 * len(ids), unit="lot receipt, cuts and fits", budget=43 + 4 * len(ids) + 60,
                cuts=cuts, weight=weight, offers=offers, trucks=trucks, bars={}, made=[], fitted=[],
                extra=[0, 0, 0] if incident else [rng.randint(30, 80) for _ in lengths], changed=incident)


def _fabrication_brief(s):
    t = s["turn"]
    parts = " ".join(f"{k}={length-2}mm/{s['weight'][k]}kg" for k, length in s["cuts"].items())
    opening = f"""Make one of each rail. Buy stock in hour 1, cut in hour 2, ship and fit in hour 3.
Rails (finished length/weight): {parts}
Each rail consumes its length PLUS 2 mm saw loss from ONE bar. No joining. Cuts cost $4 per rail."""
    if t == 0:
        rows = "\n".join(f"{k} ${price} {arrival} {lengths}" for k, (price, arrival, lengths) in sorted(s["offers"].items()))
        return opening + f"""
Buy ONE lot that arrives by local minute 60. Check that the rails fit across its three bars.
Usable lengths after trimming can exceed, never fall below, the guarantees. Reserve $60 for freight in addition to cutting.
Lot / price / arrival minute / guaranteed usable mm on three bars
{rows}
Return {{"plan":["K"]}} replacing K with the lot ID."""
    if t == 1:
        note = "Trim loss used the full allowance." if s["changed"] else "Extra stock survived trimming."
        return opening + f"""
Stock received. {note} Actual usable mm by bar ID: {s['bars']}.
Assign every rail once. Cuts on each bar run left to right. A cut that exceeds the remaining stock fails.
All assigned cuts are charged. Reserve $60 for freight.
Return {{"plan":["1:AC","2:BE","3:DF"]}} with your own bar IDs and rail groups. Omit unused bars."""
    rows = "\n".join(f"{k} {limit} ${cost} {arrival}" for k, (limit, cost, arrival) in sorted(s["trucks"].items()))
    note = "A truck substitution changed the fleet." if s["changed"] else "Fleet confirmed."
    return f"""All rails are cut. Deliver and fit every rail to the jig by local minute 60. {note}
Rail weights (kg): {s['weight']}.
Truck / kg capacity / flat price / arrival minute
{rows}
Assign each rail once. Each truck makes one trip. An overloaded truck stays behind. Every booked truck charges its fee.
Fitting takes 5 minutes after arrival, in parallel for all rails. Only completed fits count.
Return {{"plan":["W:AC","X:BE","Y:DF"]}} with your own truck IDs and rail groups. Omit unused trucks."""


def _fabrication_run(s, plan):
    if s["turn"] == 0:
        _check(len(plan) == 1 and plan[0] in s["offers"], "Buy exactly one listed lot")
        price, at, sizes = s["offers"][plan[0]]
        _pay(s, price)
        if at > 60:
            _record(s, "lot received", [], 60, f"Expected arrival at {at}")
            return "Stock did not arrive before cutting"
        s["bars"] = {str(i+1): size + s["extra"][i] for i, size in enumerate(sizes)}
        _record(s, "lot received", plan, at, f"Usable stock in mm: {s['bars']}")
        return ""
    if s["turn"] == 1:
        groups = _assignments(plan, s["bars"], s["cuts"])
        _pay(s, 4 * sum(map(len, groups.values())))
        for bar, ids in groups.items():
            left = s["bars"][bar]
            made = []
            for k in ids:
                if s["cuts"][k] <= left:
                    made.append(k)
                    left -= s["cuts"][k]
            s["made"].extend(made)
            _record(s, "cut rails", made, 60, f"Bar {bar}, attempted {ids}, {left} mm left")
        missing = sorted(set(s["cuts"]) - set(s["made"]))
        return "Uncut rails: " + "".join(missing) if missing else ""
    loads = _assignments(plan, s["trucks"], s["made"])
    _pay(s, sum(s["trucks"][k][1] for k in loads))
    for truck in sorted(loads, key=lambda k: s["trucks"][k][-1]):
        limit, _, arrival = s["trucks"][truck]
        load = sum(s["weight"][k] for k in loads[truck])
        passed = load <= limit and arrival + 5 <= 60
        fits = loads[truck] if passed else []
        s["fitted"].extend(fits)
        _record(s, "jig fits", fits, min(60, arrival + 5), f"{truck} loaded {load}/{limit} kg, fit due at {arrival+5}")
    missing = sorted(set(s["cuts"]) - set(s["fitted"]))
    return "Unfitted rails: " + "".join(missing) if missing else ""


def _fabrication_plan(s, smart):
    if s["turn"] == 0:
        for k, (_, at, sizes) in sorted(s["offers"].items(), key=lambda pair: pair[1][0]):
            if at <= 60 and sum(sizes) >= sum(s["cuts"].values()):
                if not smart or _pack(s["cuts"], dict(zip("123", sizes))):
                    return [k]
    if s["turn"] == 1:
        return _pack(s["cuts"], s["bars"], smart) or []
    caps = {k: limit for k, (limit, _, at) in s["trucks"].items() if at + 5 <= 60}
    return _pack(s["weight"], caps, smart) or []


# Relief. Staff must cover different roles and pass on site knowledge across shifts.
def _relief(rng, level, incident):
    n = 2 if level == 0 else 3
    roles = "ABC"[:n]
    ids = rng.sample("ABCDEFGHJKLMNPQRTUVWXYZ", 4*n + 2)
    roster = {}
    for cohort in range(2):
        for role in "L" * n + roles:
            skills = role
            if cohort == 0 and role != "L" and level:
                skills += rng.choice(roles.replace(role, ""))
            price = 3 + cohort
            roster[ids.pop()] = [skills, price, "12" if cohort == 0 else "23"]
    for k in ids:
        roster[k] = ["L" + roles, 8, "123"]
    missing_lead = level == 2
    absent = rng.choice(sorted(k for k, (skills, _, times) in roster.items()
                               if times == "12" and ("L" in skills) == missing_lead))
    later = roles[1:] + roles[:1] if incident else roles
    middle = roles if level == 2 else later
    return dict(title="Staff every volunteer relief desk for three hours without a gap",
                total=n * 3, budget=21 * n + [6, 2, 0][level], unit="covered desk hours",
                roster=roster, absent=absent if incident else "", shifts=[roles, middle, later],
                crews={}, worked=[])


def _available(s):
    return {k: vals for k, vals in sorted(s["roster"].items())
            if str(s["turn"]+1) in vals[2] and s["worked"].count(k) < 2
            and not (s["turn"] == 1 and k == s["absent"])}


def _relief_brief(s):
    t = s["turn"]
    previous = " ".join(f"{desk}:{ids}" for desk, ids in sorted(s["crews"].items())) or "none"
    staff = "\n".join(f"{k} {roles} ${fee} {times}" for k, (roles, fee, times) in _available(s).items())
    alert = f"Worker {s['absent']} called out." if t == 1 and s["absent"] else ""
    later = ("Later languages are provisionally the same. Both will be confirmed next hour."
             if t == 0 else f"Confirmed hour 3 languages: {s['shifts'][2]}.")
    return f"""Cover every desk for the whole hour. Each requires TWO distinct people: a lead (L), then one interpreter.
Desk languages in desk order starting at desk 1: {s['shifts'][t]}. {later}
One post per worker per hour, maximum two hours per person. From hour 2 onward at least one person at EACH
desk must have worked that same desk the previous hour. Last crews: {previous}. {alert}
Only currently available volunteers are listed. ID / qualifications / hourly expense / scheduled hours
{staff}
Reinforcements at $4 per person per hour work hours 2 and 3. Hours 12 means 1 and 2. Changes are possible.
Return {{"plan":["1:AB","2:CD"]}} with every desk ID and your chosen worker IDs in lead, interpreter order."""


def _relief_run(s, plan):
    people = _available(s)
    desks = {str(i+1): role for i, role in enumerate(s["shifts"][s["turn"]])}
    crews = _assignments(plan, desks, people)
    _check(all(len(pair) == 2 for pair in crews.values()), "Each submitted desk needs a pair")
    _pay(s, sum(people[k][1] for pair in crews.values() for k in pair))
    missed = []
    for desk, role in desks.items():
        pair = crews.get(desk, "")
        error = ""
        if not pair or "L" not in people[pair[0]][0] or role not in people[pair[1]][0]:
            error = f"Desk {desk} lacks qualified staff"
        elif s["turn"] and not set(pair).intersection(s["crews"][desk]):
            error = f"Desk {desk} lacks a handoff"
        if error:
            missed.append(error)
        _record(s, "covered desk hours", [] if error else [desk],
                60, error or f"Desk {desk}, staff {pair}, need L and {role}")
        s["worked"].extend(pair)
    s["crews"] = crews
    return ", ".join(missed)


def _relief_plan(s, smart):
    available = _available(s)
    t = s["turn"]
    options = {}
    for i, role in enumerate(s["shifts"][t]):
        desk = str(i+1)
        choices = []
        for x, y in permutations(available, 2):
            if "L" not in available[x][0] or role not in available[y][0]:
                continue
            if t and not set(x+y).intersection(s["crews"][desk]):
                continue
            if t == 1:
                # Preserve a worker who can provide the next hour's handoff.
                continuing = [k for k in x+y if "3" in available[k][2] and k not in s["worked"]]
                if not continuing:
                    continue
                if smart and not any(set(available[k][0]).intersection("L" + s["shifts"][2][i])
                                     for k in continuing):
                    continue
            choices.append((available[x][1] + available[y][1], x+y))
        options[desk] = sorted(choices)

    # Each desk will need a $3 veteran and $4 newcomer in hour 2, then two $4 volunteers.
    reserve = len(options) * [15, 8, 0][t]

    def assign(remaining, deployed, fees):
        if not remaining:
            return []
        desk = remaining[0]
        for cost, pair in options[desk]:
            if set(pair).intersection(deployed):
                continue
            if fees + cost + reserve > s["budget"]:
                continue
            other = assign(remaining[1:], deployed + pair, fees + cost)
            if other is not None:
                return [desk + ":" + pair] + other
        return None if smart else assign(remaining[1:], deployed, fees)

    return assign(sorted(options), "", s["cost"]) or []


_FAMILIES = {
    "recall": (_recall, _recall_brief, _recall_run, _recall_plan),
    "permits": (_permits, _permits_brief, _permits_run, _permits_plan),
    "fabrication": (_fabrication, _fabrication_brief, _fabrication_run, _fabrication_plan),
    "relief": (_relief, _relief_brief, _relief_run, _relief_plan),
}


def cases(seed=0):
    """Each consecutive pair shares the initial prompt and differs after submission."""
    if type(seed) is not int or seed < 0:
        raise ValueError("Seed must be a nonnegative integer")
    suffix = f"@{seed}" if seed else ""
    return [f"{family}-{n:02}{suffix}" for family in _FAMILIES for n in range(1, 7)]


def start(case_id):
    name, sep, serial = case_id.partition("@")
    seed = int(serial) if sep else 0
    if case_id not in cases(seed):
        raise ValueError(f"Unknown case {case_id!r}")
    family, number = name.split("-")
    level, incident = divmod(int(number) - 1, 2)
    rng = Random(f"mim/1/{seed}/{family}/{level}")
    data = _FAMILIES[family][0](rng, level, bool(incident))
    return dict(case_id=case_id, family=family, turn=0, cost=0, minutes=0,
                history=[], events=[], done=False, reason="Awaiting plan", **data)


def observe(state):
    if state["done"]:
        raise ValueError("Episode finished")
    remaining = state["budget"] - state["cost"]
    return f"""{state['title']}. Decision {state['turn']+1}/3. ${remaining} left of ${state['budget']} total.
Each decision covers one 60-minute period. Deadlines are inclusive. Times reset each period. Money carries over.
Submit only the current period's plan as one JSON object. Invalid or over-budget batches end the episode.
{_FAMILIES[state['family']][1](state)}"""


def step(state, response):
    """Dispatch at most one batch. Rejection cannot change prior physical outcomes."""
    if state["done"]:
        raise ValueError("Episode finished")
    s = deepcopy(state)
    before = len(s["events"])
    try:
        _check(isinstance(response, dict) and set(response) == {"plan"}, "Expected one plan key")
        plan = response["plan"]
        _check(isinstance(plan, list) and 0 < len(plan) <= 16
               and all(isinstance(row, str) and 0 < len(row) <= 32 for row in plan),
               "Expected a nonempty list of short action strings")
        failed = _FAMILIES[s["family"]][2](s, plan)
        s["minutes"] = max(e["minutes"] for e in s["events"][before:])
    except Rejected as exc:
        s = deepcopy(state)
        failed = "Rejected: " + str(exc)
    s["turn"] += 1
    s["done"] = bool(failed) or s["turn"] == 3
    s["reason"] = failed or ("All requirements met" if s["done"] else "Awaiting next plan")
    s["history"].append(dict(turn=s["turn"], response=deepcopy(response), minutes=s["minutes"],
                             cost=s["cost"] - state["cost"], events=deepcopy(s["events"][before:]),
                             reason=s["reason"]))
    if not s["done"]:
        s["minutes"] = 60 * s["turn"]
    return s


def score(state):
    milestones = {}
    for event in state["events"]:
        key = event["name"]
        milestones[key] = milestones.get(key, 0) + len(event["confirmed"])
    completed = sum(milestones.values())
    success = state["done"] and completed == state["total"] and state["cost"] <= state["budget"]
    return dict(done=state["done"], success=success, progress=completed / state["total"],
                reason=state["reason"], cost=state["cost"], minutes=state["minutes"],
                completed=completed, total=state["total"], unit=state["unit"], milestones=milestones)


def baseline(state):
    """Local greedy control. Does not simulate alternative futures."""
    return {"plan": _FAMILIES[state["family"]][3](state, False)}


def witness(state):
    """Feasibility certificate from the start state, using currently visible constraints."""
    return {"plan": _FAMILIES[state["family"]][3](state, True)}
