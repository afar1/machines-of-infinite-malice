"""Can one fixed sequence succeed on both members of a primary Operations pair?"""

from itertools import combinations, permutations, product
import json

from mim import world


def shared_route(a, b, visited):
    if a["done"] or b["done"]:
        return world.score(a)["success"] and world.score(b)["success"]
    # A pouch received in just one world cannot be named again in a shared plan.
    if set(a["received"]) != set(b["received"]):
        return False
    left = sorted(set(a["stops"]) - set(a["received"]))
    t = a["turn"]
    key = (t, a["cost"], tuple(left))
    if key in visited:
        return False
    visited.add(key)
    due = {k for k in left if not any(a["stops"][k]["windows"][t+1:])}
    # All orderings of the remaining IDs, even those that miss a pickup.
    for count in range(max(1, len(due), len(left) - 3 * (2-t)), 4):
        for ids in permutations(left, count):
            if not due.issubset(ids):
                continue
            for mode in ("bike", "van"):
                action = {"plan": [mode + ":" + "".join(ids)]}
                if shared_route(world.step(a, action), world.step(b, action), visited):
                    return True
    return False


def permit_minimum(a, b, hour):
    prices = []
    for order in permutations(a["sites"]):
        for rush in product(("", "+"), repeat=len(order)):
            plan = [name + extra for name, extra in zip(order, rush)]
            if all(end <= due for state in (a, b)
                   for _, _, end, due in world._office(state["days"][hour], plan)):
                prices.append(6 * len(plan) + 12 * rush.count("+"))
    return min(prices)


def staffing_floor(a, b):
    # Relax exclusivity and continuity except that someone at hour 2 must cover hour 3.
    roster = a["roster"]
    total = 0
    for hour, (left, right) in enumerate(zip(a["shifts"], b["shifts"]), 1):
        available = [k for k, (_, _, schedule) in roster.items()
                     if str(hour) in schedule and (hour != 2 or k not in (a["absent"], b["absent"]))]
        for x, y in zip(left, right):
            total += min(roster[p][1] + roster[q][1] for p, q in permutations(available, 2)
                         if "L" in roster[p][0] and x in roster[q][0] and y in roster[q][0]
                         and (hour != 2 or "3" in roster[p][2] + roster[q][2]))
    return total


def staffing_possible(state):
    if state["done"]:
        return world.score(state)["success"]
    people = world._available(state)
    options = []
    for i, role in enumerate(state["shifts"][state["turn"]], 1):
        options.append([x+y for x, y in permutations(people, 2)
                        if "L" in people[x][0] and role in people[y][0]
                        and set(x+y).intersection(state["crews"][str(i)])])
    for assignment in product(*options):
        deployed = "".join(assignment)
        if len(set(deployed)) != len(deployed):
            continue
        total = state["cost"] + sum(people[k][1] for k in deployed)
        # All third-hour workers cost at least $4.
        if total + (2 - state["turn"]) * 4 * len(deployed) > state["budget"]:
            continue
        plan = [f"{i}:{pair}" for i, pair in enumerate(assignment, 1)]
        if staffing_possible(world.step(state, {"plan": plan})):
            return True
    return False


def recoverable(state):
    """Hindsight feasibility after this exact first decision in the disrupted world."""
    if state["done"]:
        return False
    funds = state["budget"] - state["cost"]
    if state["family"] == "recall":
        return shared_route(state, state, set())
    if state["family"] == "permits":
        return sum(permit_minimum(state, state, hour) for hour in (1, 2)) <= funds
    if state["family"] == "fabrication":
        if not world._pack(state["cuts"], state["bars"]):
            return False
        funds -= 4 * len(state["cuts"])
        trucks = state["trucks"]
        on_time = [k for k in trucks if trucks[k][2] + 5 <= 60]
        for n in range(1, len(on_time)+1):
            for selected in combinations(on_time, n):
                if sum(trucks[k][1] for k in selected) <= funds:
                    if world._pack(state["weight"], {k: trucks[k][0] for k in selected}):
                        return True
        return False
    return staffing_possible(state)


def compatibility():
    pairs = {}
    ids = world.cases(7291)
    for ordinary, disrupted in zip(ids[::2], ids[1::2]):
        a, b = world.start(ordinary), world.start(disrupted)
        if a["family"] == "recall":
            visited = set()
            answer = dict(joint_pass=shared_route(a, b, visited), route_states=len(visited))
        elif a["family"] == "permits":
            cost = sum(permit_minimum(a, b, t) for t in range(3))
            answer = dict(joint_pass=cost <= a["budget"], minimum_charge=cost, budget=a["budget"])
        elif a["family"] == "fabrication":
            capacity = sum(min(a["trucks"][k][0], b["trucks"][k][0]) for k in a["trucks"]
                           if max(a["trucks"][k][2], b["trucks"][k][2]) + 5 <= 60)
            load = sum(a["weight"].values())
            answer = dict(joint_pass=False if capacity < load else None,
                          joint_capacity_kg=capacity, required_kg=load)
        else:
            lower = staffing_floor(a, b)
            answer = dict(joint_pass=False if lower > a["budget"] else None,
                          staffing_cost_floor=lower, budget=a["budget"])
        pairs[ordinary] = dict(answer, disrupted=disrupted)
    return pairs


if __name__ == "__main__":
    print(json.dumps(compatibility(), indent=2))
