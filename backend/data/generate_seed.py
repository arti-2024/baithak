"""Generates seed_wedding.json: a realistic 400-guest winter wedding.

Run from the project root:  python backend/data/generate_seed.py
"""
import json
import os
import random

random.seed(7)

SURNAMES = [
    "Sharma", "Verma", "Gupta", "Singh", "Patel", "Mehta", "Joshi", "Reddy",
    "Iyer", "Nair", "Menon", "Das", "Bose", "Sen", "Roy", "Banerjee",
    "Chatterjee", "Mukherjee", "Ghosh", "Pillai", "Rao", "Naidu", "Kulkarni",
    "Deshmukh", "Patil", "Jain", "Agarwal", "Bansal", "Mittal", "Saxena",
    "Tiwari", "Pandey", "Mishra", "Dubey", "Yadav", "Chauhan", "Rathore",
    "Thakur", "Bhatt", "Trivedi", "Desai", "Shah", "Soni", "Khanna", "Arora",
    "Bhatia", "Sethi", "Ahuja", "Malik", "Kohli", "Sinha", "Jha", "Kumar",
]
TARGET_GUESTS = 400
N_TABLES, TABLE_CAP, COLS = 44, 10, 11


def make_units():
    units = []

    def add(name, size, side, **kw):
        units.append({
            "name": name, "size": size, "side": side, "wheelchairs": 0,
            "grandparent": False, "priority": random.randint(2, 8),
            "rsvp": "yes", **kw,
        })

    # The two uncles who must never share a table (from the brief)
    add("Chopra Uncle family", 4, "bride", priority=6)
    add("Malhotra Uncle family", 3, "bride", priority=6)
    # The grandparents
    add("Nani + Nana", 2, "bride", grandparent=True, priority=10)
    add("Dadi + Dada", 2, "groom", grandparent=True, priority=10, wheelchairs=1)

    total = sum(u["size"] for u in units)
    pool = [(s, side) for s in SURNAMES for side in ("bride", "groom")]
    random.shuffle(pool)
    for surname, side in pool:
        if total >= TARGET_GUESTS:
            break
        size = min(random.choice([2, 3, 4, 4, 5, 5, 6]), TARGET_GUESTS - total)
        add(f"{surname} family ({side} side)", size, side)
        total += size

    # Extra families with needs
    plain = [u for u in units[4:]]
    for u in random.sample(plain, 10):
        u["grandparent"] = True
        u["priority"] = random.randint(8, 10)
    for u in random.sample([p for p in plain if not p["grandparent"]], 4):
        u["wheelchairs"] = 1
    return units


def make_tables():
    tables = []
    for tid in range(1, N_TABLES + 1):
        row, col = divmod(tid - 1, COLS)
        zone = "neutral"
        if col == 0 or (col == 1 and row in (1, 2)):
            zone = "warm"          # near the angeethi / heater: only 6
        elif col >= COLS - 2:
            zone = "draughty"      # near the main door: 8 tables
        accessible = zone == "neutral" and (col == 3 or (col == 4 and row < 2))
        tables.append({"id": tid, "capacity": TABLE_CAP, "zone": zone,
                       "accessible": accessible, "row": row, "col": col})
    return tables


def main():
    units = make_units()
    names = [u["name"] for u in units]
    others = names[4:]
    rules = [{"type": "keep_apart",
              "units": ["Chopra Uncle family", "Malhotra Uncle family"]}]
    for _ in range(3):
        a, b = random.sample(others, 2)
        rules.append({"type": "keep_apart", "units": [a, b]})
    for _ in range(6):
        a, b = random.sample(others, 2)
        rules.append({"type": "sit_together", "units": [a, b]})

    # Families who said no / haven't replied yet (the solver skips them)
    for i, (rs, size) in enumerate([("no", 3), ("no", 4), ("no", 2),
                                    ("pending", 4), ("pending", 3)]):
        units.append({"name": f"{SURNAMES[-1 - i]} family (extra)", "size": size,
                      "side": "groom", "wheelchairs": 0, "grandparent": False,
                      "priority": 5, "rsvp": rs})

    data = {
        "event": {"name": "Sharma & Verma Wedding", "guests": TARGET_GUESTS},
        "units": units,
        "tables": make_tables(),
        "rules": rules,
        "late_rsvp": {"name": "Kapoor family", "size": 5, "side": "bride",
                      "wheelchairs": 0, "grandparent": True, "priority": 8,
                      "rsvp": "yes"},
    }
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "seed_wedding.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    yes = [u for u in units if u["rsvp"] == "yes"]
    print(f"Wrote {out}")
    print(f"{len(yes)} confirmed families, {sum(u['size'] for u in yes)} guests, "
          f"{len(data['tables'])} tables, {len(rules)} rules")


if __name__ == "__main__":
    main()
