"""Baithak seating solver (Google OR-Tools CP-SAT).

Hard rules (never broken): table capacity, wheelchair families only at
accessible tables, grandparent families never at draughty tables, keep-apart
pairs at different tables.
Soft rules (scored): warm tables go to high-priority families, sit-together
pairs share a table.
Repair mode: pass the previous plan and a move penalty, so a late RSVP only
moves the few families that really have to move.
"""
import json
import os
import time

from ortools.sat.python import cp_model

ZONE_VALUE = {"warm": 3, "neutral": 1, "draughty": 0}
TOGETHER_BONUS = 60
MOVE_PENALTY = 1000


def load(path=None):
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "data", "seed_wedding.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def seats(u):
    """Seats a family needs. A wheelchair takes one extra seat of space."""
    return u["size"] + u.get("wheelchairs", 0)


def active_units(data):
    return [u for u in data["units"] if u["rsvp"] == "yes"]


def allowed(u, t):
    if u.get("wheelchairs", 0) and not t["accessible"]:
        return False
    if u.get("grandparent") and t["zone"] == "draughty":
        return False
    return True


def reward(u, t):
    return u["priority"] * seats(u) * ZONE_VALUE[t["zone"]]


def evaluate(data, units, assign):
    """Score a plan and list every rule it breaks (works for any plan)."""
    tables = {t["id"]: t for t in data["tables"]}
    used = {tid: 0 for tid in tables}
    violations, score = [], 0
    by_name = {u["name"]: u for u in units}
    for u in units:
        tid = assign.get(u["name"])
        if tid is None:
            violations.append(f"{u['name']} has no seat")
            continue
        used[tid] += seats(u)
        t = tables[tid]
        score += reward(u, t)
        if u.get("wheelchairs", 0) and not t["accessible"]:
            violations.append(f"{u['name']} needs a wheelchair-accessible table")
        if u.get("grandparent") and t["zone"] == "draughty":
            violations.append(f"{u['name']} is seated in a draught")
    for tid, n in used.items():
        if n > tables[tid]["capacity"]:
            violations.append(f"Table {tid} is over capacity")
    together = 0
    for r in data["rules"]:
        a, b = r["units"]
        if a not in by_name or b not in by_name:
            continue
        same = assign.get(a) is not None and assign.get(a) == assign.get(b)
        if r["type"] == "keep_apart" and same:
            violations.append(f"{a} and {b} must be kept apart")
        if r["type"] == "sit_together" and same:
            together += 1
            score += TOGETHER_BONUS
    return {"score": score, "violations": violations, "together": together}


def explain_infeasible(data, units):
    """Plain-language reason when no valid plan exists."""
    cap = sum(t["capacity"] for t in data["tables"])
    need = sum(seats(u) for u in units)
    if need > cap:
        return f"Not enough seats: {need} needed, only {cap} available."
    acc_cap = sum(t["capacity"] for t in data["tables"] if t["accessible"])
    acc_need = sum(seats(u) for u in units if u.get("wheelchairs", 0))
    if acc_need > acc_cap:
        return (f"Accessible tables are full: wheelchair families need "
                f"{acc_need} seats but accessible tables only have {acc_cap}.")
    safe_cap = sum(t["capacity"] for t in data["tables"] if t["zone"] != "draughty")
    safe_need = sum(seats(u) for u in units if u.get("grandparent"))
    if safe_need > safe_cap:
        return "There are not enough draught-free seats for all grandparent families."
    return ("These rules cannot all hold at once with the current tables. "
            "Try adding a table or relaxing a keep-apart pair.")


def solve(data, units=None, prev=None, move_penalty=0, time_limit=10.0):
    units = units if units is not None else active_units(data)
    tables = data["tables"]
    t0 = time.time()
    m = cp_model.CpModel()
    x = {}
    for i, u in enumerate(units):
        for t in tables:
            if allowed(u, t):
                x[i, t["id"]] = m.NewBoolVar(f"x_{i}_{t['id']}")
        m.AddExactlyOne([x[i, t["id"]] for t in tables if (i, t["id"]) in x])

    for t in tables:  # capacity
        m.Add(sum(seats(u) * x[i, t["id"]] for i, u in enumerate(units)
                  if (i, t["id"]) in x) <= t["capacity"])

    idx = {u["name"]: i for i, u in enumerate(units)}
    objective = [reward(u, t) * x[i, t["id"]]
                 for i, u in enumerate(units) for t in tables
                 if (i, t["id"]) in x]

    for r in data["rules"]:
        a, b = r["units"]
        if a not in idx or b not in idx:
            continue
        ia, ib = idx[a], idx[b]
        if r["type"] == "keep_apart":
            for t in tables:
                if (ia, t["id"]) in x and (ib, t["id"]) in x:
                    m.Add(x[ia, t["id"]] + x[ib, t["id"]] <= 1)
        else:  # sit_together (soft)
            zs = []
            for t in tables:
                if (ia, t["id"]) in x and (ib, t["id"]) in x:
                    z = m.NewBoolVar(f"z_{ia}_{ib}_{t['id']}")
                    m.Add(z <= x[ia, t["id"]])
                    m.Add(z <= x[ib, t["id"]])
                    zs.append(z)
            objective += [TOGETHER_BONUS * z for z in zs]

    if prev:  # repair mode: stay put unless there is a real reason to move
        for u in units:
            i, p = idx[u["name"]], prev.get(u["name"])
            if p is not None and (i, p) in x:
                objective.append(move_penalty * x[i, p])
        for (i, tid), var in x.items():
            m.AddHint(var, 1 if prev.get(units[i]["name"]) == tid else 0)

    m.Maximize(sum(objective))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = 8
    status = solver.Solve(m)
    elapsed = round(time.time() - t0, 2)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {"status": "impossible", "assign": {}, "solve_time": elapsed,
                "reason": explain_infeasible(data, units), "moved": []}

    assign = {}
    for (i, tid), var in x.items():
        if solver.Value(var):
            assign[units[i]["name"]] = tid
    result = evaluate(data, units, assign)
    moved = [n for n, tid in assign.items()
             if prev and n in prev and prev[n] != tid]
    result.update({
        "status": "optimal" if status == cp_model.OPTIMAL else "best found",
        "assign": assign, "solve_time": elapsed, "moved": moved})
    return result


def greedy_naive(data, units=None):
    """Baseline: seat families in list order at the first table with room."""
    units = units if units is not None else active_units(data)
    free = {t["id"]: t["capacity"] for t in data["tables"]}
    assign = {}
    for u in units:
        for t in data["tables"]:
            if free[t["id"]] >= seats(u):
                free[t["id"]] -= seats(u)
                assign[u["name"]] = t["id"]
                break
    return assign


def add_late_rsvp(data, plan, move_penalty=MOVE_PENALTY):
    """A new family replies late: add them and repair the plan."""
    units = active_units(data) + [data["late_rsvp"]]
    return solve(data, units=units, prev=plan["assign"],
                 move_penalty=move_penalty)


if __name__ == "__main__":
    data = load()
    units = active_units(data)
    print(f"Seating {sum(u['size'] for u in units)} guests "
          f"({len(units)} families) at {len(data['tables'])} tables...\n")

    plan = solve(data)
    print(f"1) First solve: {plan['status']} in {plan['solve_time']}s | "
          f"score {plan['score']} | rules broken: {len(plan['violations'])} | "
          f"sit-together pairs met: {plan['together']}")

    naive = evaluate(data, units, greedy_naive(data, units))
    print(f"   Basic method: score {naive['score']} | "
          f"rules broken: {len(naive['violations'])}")

    fixed = add_late_rsvp(data, plan)
    print(f"\n2) Late RSVP (Kapoor family of 5): {fixed['status']} in "
          f"{fixed['solve_time']}s | families moved: {len(fixed['moved'])} "
          f"{fixed['moved']} | rules broken: {len(fixed['violations'])}")

    # 3) Impossible case: every wheelchair family, but no accessible tables
    broken = json.loads(json.dumps(data))
    for t in broken["tables"]:
        t["accessible"] = False
    bad = solve(broken, time_limit=5)
    print(f"\n3) Impossible case -> {bad['status']}: {bad.get('reason')}")
