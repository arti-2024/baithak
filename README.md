# Baithak

**Every guest, the right seat. Even after the last RSVP.**

Built solo for WeMakeDevs x AWS Winter Hacks 2026 (the *Shaadi Seating Solver* brief).

- **Live demo:** https://baithak-z00lqs.amplify.app/
- **API:** https://9ugrvqgd8g.execute-api.ap-south-1.amazonaws.com (`GET /sample`, `POST /solve`, `POST /rsvp`)
- **Code:** https://github.com/arti-2024/baithak

---

## Press release (working backwards)

**Baithak seats a 400-guest winter wedding in seconds, and fixes it when a family RSVPs late by moving only the families it has to.**

Every Indian wedding planner knows the pain: grandparents must be away from the draught, wheelchairs need space, two uncles cannot share a table, and everyone wants the warm tables. Planners juggle names on paper for days, and one late RSVP can undo it all.

Baithak turns the guest list into a valid plan, shows why each family sits where it does, and when a late family replies, it adds them and moves as few people as possible. If no plan can work, it says why in plain words instead of failing.

### FAQ

**Who is it for?** A wedding planner or the family doing the seating, a few days before the event.

**What happens when a family RSVPs late?** Baithak keeps everyone where they are unless a move is truly needed. In the demo, a late family of five moved just one other family.

**What if the rules cannot all be met?** It explains the conflict, for example: "Accessible tables are full: wheelchair families need 26 seats but accessible tables only have 0."

---

## What it does

| Rule | Type | How it is handled |
|---|---|---|
| Table capacity | Hard | Never exceeded |
| Wheelchair space | Hard | Wheelchair families only at accessible tables, with one extra seat of space counted |
| Grandparents away from the draught | Hard | Never placed at draughty tables near the door |
| Two uncles at separate tables | Hard | Keep-apart pairs always at different tables |
| Warm tables are scarce | Soft | Warm seats go to the highest-priority families |
| Families who want to sit together | Soft | Rewarded in the score |
| Late RSVP | Repair | A penalty on every family that moves, so few move |

## Results (demo wedding: 400 guests, 99 families, 44 tables, 10 rules)

| | Baithak (CP-SAT) | Basic "first table with room" method |
|---|---|---|
| Rules broken | **0** | 8 |
| Plan score | **about 3,370** | 2,376 |
| Time | about 8 s (live on AWS) | instant |

- Late RSVP (family of 5): **1 family moved**, solved in about 1 s, 0 rules broken.
- Impossible case: returns a plain-language reason instead of an error.

## How it works

The solver is Google OR-Tools **CP-SAT**. Each family is a unit; each unit gets exactly one table. Hard rules are constraints, so a returned plan can never break them. Soft rules add to the score. For a repair, the old plan is passed in as a hint and every family that leaves its old table costs points, so the cheapest fix moves very few families.

## Architecture (all on AWS)

```mermaid
flowchart LR
  U[Planner's browser] --> A[AWS Amplify<br/>static website]
  A -->|HTTPS| G[Amazon API Gateway<br/>HTTP API]
  G --> L[AWS Lambda<br/>Python 3.12 + OR-Tools CP-SAT]
```

- **AWS Amplify** hosts the website.
- **Amazon API Gateway** exposes `/sample`, `/solve` and `/rsvp`.
- **AWS Lambda** runs the solver (3008 MB, about 173 MB package).
- Deployed with **AWS SAM** (`template.yaml`).

## Project layout

```
backend/
  handler.py            Lambda entry point
  solver/model.py       CP-SAT model, repair, checker, baseline
  data/generate_seed.py builds the demo wedding
  data/seed_wedding.json
frontend/index.html     the website (no build step)
template.yaml           SAM template
```

## Run it yourself

```bash
python -m venv .venv && .venv\Scripts\activate
pip install ortools
python backend/data/generate_seed.py
python backend/solver/model.py        # solve, late RSVP, impossible case
sam build && sam deploy --guided      # deploy the API
```

## Limits and next steps

- The guest list is the built-in demo wedding. CSV import is the obvious next feature.
- The plan is held in the browser; each late RSVP is applied to the original plan. Saving plan versions in DynamoDB is next.
- The first request after a quiet period takes longer because Lambda has to start up.
- On the free Lambda size the solver may return "best found" instead of "proven best", still with zero broken rules.
