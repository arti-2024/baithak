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
                       "rules_broken": len(naive["violations"])}
    out["guests"] = sum(u["size"] for u in units)
    return out


def lambda_handler(event, context):
    path = event.get("rawPath", "")
    method = event.get("requestContext", {}).get("http", {}).get("method", "")
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _resp(400, {"error": "Body must be valid JSON"})

    data = model.load()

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
