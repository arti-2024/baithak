# Baithak 🪔

### Seats 400 guests in about 8 seconds. Fixes a late RSVP by moving 1 family, not 91.

*Every guest, the right seat. Even after the last RSVP.*

**[Live demo](https://baithak-z00lqs.amplify.app/)** · **[Code](https://github.com/arti-2024/baithak)** · API: `https://9ugrvqgd8g.execute-api.ap-south-1.amazonaws.com`

Built solo for the WeMakeDevs x AWS Winter Hacks 2026 brief: *Shaadi Seating Solver.*

![Baithak seating map](docs/screenshot.png)

---

## The story

Meera is planning the seating for her cousin's winter wedding. 400 guests. 44 tables.

- Nani and Nana must sit **away from the draught** by the door.
- Dadi's **wheelchair** needs a table with room to spare.
- Chopra Uncle and Malhotra Uncle must **never share a table**.
- And every family wants the **warm tables** by the angeethi. There are only six.

She has been juggling names on paper for days. Then the Kapoors, a family of five, reply at the last minute.

Redo the plan and 91 of 99 families get a new table. Squeeze them in by hand and something breaks.

**Baithak** (बैठक, "a gathering where people sit together") makes the first plan in seconds, and when the Kapoors reply, it makes the one move that is actually needed.

```
              ======  MANDAP · STAGE  ======
   warm (angeethi)          neutral            draughty (door)
   [01] [02]  [03A] [04] [05] [06] [07] [08]  [09] [10] [11]
   [12] [13]  [14]  [15A] ...                 ...  ...  [22]
   A = wheelchair accessible    gold ring = moved after a late RSVP
```

## Try it in 60 seconds

1. Open the [live demo](https://baithak-z00lqs.amplify.app/) and wait for the map to fill by itself (about 8 to 15 seconds while the solver wakes up). Press **Re-solve live on AWS** to run it again.
2. Click any table to see **why those families sit there**.
3. Press **Thoda Adjust** to add the late Kapoor family. Gold tables show what changed.
4. Press **Try an impossible case** to see a plain-language explanation instead of an error.
5. Bring your own wedding: download the sample sheet, fill it in, upload it, and press **Seat my guests** (details below).

Winter touches: crystal snowflakes that drift away from your pointer (there is a switch to turn them off), twinkling fairy lights, and a marigold garland.

## Why it wins on the hard part

The brief says the hard part is *finding a workable plan when everyone wants the same warm tables, then adjusting it when a family RSVPs at the last minute.*

| Demo wedding: 400 guests, 99 families, 44 tables, 10 rules | Result |
|---|---|
| Rules broken by Baithak | **0** |
| Rules broken by a basic "first table with room" method | 8 |
| Plan score, Baithak vs basic | **about 3,370** vs 2,376 |
| First plan, live on AWS | about 8 seconds |
| Late RSVP, family of 5, Baithak | **1 family moved**, about 1 second |
| Late RSVP, plain re-solve from scratch | 91 of 99 families moved |
| No valid plan exists | explains why, never crashes |

*Numbers come from our own runs on the seed wedding; the solver can differ slightly from run to run.*

## Use it for your own wedding

Planners upload a guest list as **Excel (.xlsx, .xls), CSV, or a Word (.docx) table**. One row per family. Only the name is required.

| Column | Meaning | Example |
|---|---|---|
| `family_name` | Who is coming | Nani + Nana |
| `guests` | Seats needed | 2 |
| `grandparent` | Keep away from the draught | yes |
| `wheelchair` | Wheelchair users (a number, or yes) | 1 |
| `priority` | 1 to 10, how much they deserve a warm table | 10 |
| `rsvp` | yes, no or pending (only "yes" families are seated) | yes |
| `keep_apart_from` | Families that must not share a table | Malhotra Uncle family |
| `sit_with` | Families who want the same table | Verma family |

Then set the venue (number of tables, seats per table, and how many are warm, draughty and accessible) and press **Seat my guests**. Late RSVPs and the impossible-case explanation work on your list too. PDF tables are not supported yet, because they cannot be read reliably.

## Not an AI guess. A guarantee.

Baithak does not ask a chatbot to "try its best." It uses **Google OR-Tools CP-SAT**, a constraint solver.

- **Hard rules are constraints**, so a returned plan can never break them: capacity, wheelchair tables, grandparents out of the draught, uncles apart.
- **Soft rules are scored**: warm tables go to the highest-priority families, and families who want to sit together get rewarded.
- **Repairs stay calm**: the old plan is passed back in, and every family that leaves its old table costs points. The cheapest fix moves almost nobody.
- **Impossible is an answer**: when the rules cannot all hold, you get the reason, for example *"Accessible tables are full: wheelchair families need 26 seats but accessible tables only have 0."*

## Architecture, all on AWS

```mermaid
flowchart LR
  U[Planner's browser] --> A[AWS Amplify<br/>website]
  A -->|HTTPS| G[Amazon API Gateway<br/>/sample /solve /rsvp]
  G --> L[AWS Lambda<br/>Python 3.12 + OR-Tools CP-SAT]
```

- **AWS Amplify** hosts the site.
- **Amazon API Gateway** exposes three routes.
- **AWS Lambda** runs the solver (3008 MB, about 173 MB package).
- Deployed with **AWS SAM** from `template.yaml`.

## Press release (working backwards)

**Baithak seats a 400-guest winter wedding in seconds, and fixes it when a family RSVPs late by moving only the families it has to.**

Every Indian wedding planner knows the pain of seating plans. Baithak turns the guest list into a valid plan, explains each seat, and when a late family replies, adds them with the fewest possible moves.

**FAQ**

- *Who is it for?* A wedding planner, or the family doing the seating, a few days before the event. They upload their own list from Excel, CSV or Word.
- *What if the rules cannot all be met?* Baithak explains the conflict in plain words.
- *Why "Thoda Adjust"?* Because that is what every Indian family says when one more guest arrives. The button does exactly that: a little adjusting, not a reshuffle.

## Project layout

```
backend/
  handler.py              Lambda entry point (/sample, /solve, /rsvp)
  solver/model.py         CP-SAT model, repair, rule checker, baseline
  data/generate_seed.py   builds the demo wedding
  data/seed_wedding.json
frontend/index.html       the website (no build step)
template.yaml             AWS SAM template
```

## Run it yourself

```bash
python -m venv .venv && .venv\Scripts\activate
pip install ortools
python backend/data/generate_seed.py
python backend/solver/model.py        # first solve, late RSVP, impossible case
sam build && sam deploy --guided      # deploy the API
```

## Honest limits, and what's next

- The table layout is generated from simple venue numbers; drawing a custom floor plan is a next step.
- Each late RSVP is applied to the original plan. Saving plan versions in **DynamoDB** comes next.
- After a quiet period, the first request is slower while Lambda starts up.
- On this Lambda size the solver may report "best found" instead of "proven best", still with zero broken rules.

---

*Baithak: because every wedding runs on a little adjusting.*
