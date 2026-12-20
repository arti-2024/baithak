"""AWS Lambda entry point for Baithak (HTTP API, payload format v2).

GET  /sample  -> the demo wedding (families, tables, rules) so the UI can draw it
POST /solve   -> first solve; body {"scenario": "impossible"} shows the failure case
POST /rsvp    -> late RSVP repair; body {"assign": {family: table, ...}}
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from solver import model  # noqa: E402

TIME_LIMIT = 8.0  # API Gateway cuts requests at 30s, so stay well under


def _clean(raw):
    """Validate and normalise a wedding sent by the website."""
    seen, units = {}, []
    for u in (raw.get("units") or [])[:600]:
        name = str(u.get("name", "")).strip()
        if not name:
            continue
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            name = f"{name} ({seen[name]})"
        units.append({"name": name, "side": str(u.get("side", "")),
                      "size": max(1, min(int(u.get("size") or 1), 30)),
                      "wheelchairs": max(0, min(int(u.get("wheelchairs") or 0), 5)),
                      "grandparent": bool(u.get("grandparent")),
                      "priority": max(1, min(int(u.get("priority") or 5), 10)),
                      "rsvp": str(u.get("rsvp", "yes")).lower()})
    tables = [{"id": int(t["id"]), "capacity": max(1, min(int(t.get("capacity", 10)), 60)),
               "zone": t.get("zone") if t.get("zone") in ("warm", "neutral", "draughty") else "neutral",
               "accessible": bool(t.get("accessible")), "row": int(t.get("row", 0)),
               "col": int(t.get("col", 0))} for t in (raw.get("tables") or [])[:200]]
    if not units or not tables:
        raise ValueError("Need at least one family and one table")
    rules = [r for r in (raw.get("rules") or [])
             if r.get("type") in ("keep_apart", "sit_together")
             and len(r.get("units", [])) == 2][:300]
    late = raw.get("late_rsvp") or {"name": "Late family", "size": 3, "side": "",
                                    "wheelchairs": 0, "grandparent": False,
                                    "priority": 8, "rsvp": "yes"}
    guests = sum(u["size"] for u in units if u["rsvp"] == "yes")
    return {"event": {"name": "Your wedding", "guests": guests}, "units": units,
            "tables": tables, "rules": rules, "late_rsvp": late}


def _resp(code, body):
    return {
        "statusCode": code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _summary(data, units, result):
    """The plan plus the numbers the UI and the demo video need."""
    naive = model.evaluate(data, units, model.greedy_naive(data, units))
    out = dict(result)
    out["baseline"] = {"score": naive["score"],
                       "rules_broken": len(naive["violations"]),
                       "examples": naive["violations"][:4]}
    out["guests"] = sum(u["size"] for u in units)
    return out


def lambda_handler(event, context):
    path = event.get("rawPath", "")
    method = event.get("requestContext", {}).get("http", {}).get("method", "")
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _resp(400, {"error": "Body must be valid JSON"})

    try:
        data = _clean(body["data"]) if body.get("data") else model.load()
    except (ValueError, TypeError, KeyError) as err:
        return _resp(400, {"error": f"Could not read the guest list: {err}"})

    if method == "GET" and path.endswith("/sample"):
        return _resp(200, data)

    if method == "POST" and path.endswith("/solve"):
        if body.get("scenario") == "impossible":
            for t in data["tables"]:
                t["accessible"] = False
        units = model.active_units(data)
        result = model.solve(data, units=units, time_limit=TIME_LIMIT)
        return _resp(200, _summary(data, units, result))

    if method == "POST" and path.endswith("/rsvp"):
        prev = body.get("assign")
        if not prev:
            return _resp(400, {"error": "Send the current plan as 'assign'"})
        late = body.get("late_rsvp") or data["late_rsvp"]
        units = model.active_units(data) + [late]
        result = model.solve(data, units=units, prev=prev,
                             move_penalty=model.MOVE_PENALTY,
                             time_limit=TIME_LIMIT)
        out = _summary(data, units, result)
        out["new_family"] = late["name"]
        return _resp(200, out)

    return _resp(404, {"error": "Not found"})
