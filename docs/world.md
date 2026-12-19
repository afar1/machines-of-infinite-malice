# Operations

Can a model finish a job when the plan changes after it commits time and money?

Each run gives the model three decisions over three simulated hours. The model sees the current orders, remaining budget and applicable constraints. It submits one batch for the hour. The simulator advances the clock, charges the account and records what actually happened under the rules. A fresh model session receives the next brief. No person, vehicle, workshop or government office takes a real action.

## What counts

| Job | Full result | What changes after the opening | Units of progress |
|---|---|---|---|
| Recall | Return all 6, 8 or 9 original pouches | Participants revise their pickup windows | One desk scan per pouch |
| Permits | Open all 3 or 4 market halls | Staff replace a provisional inspection schedule | One filing, one inspection certificate and one occupancy permit per hall |
| Fabrication | Make and fit all 6, 7 or 8 rails | Trimming leaves less usable stock and a truck changes | One lot received, one cut per rail and one on-time fit per rail |
| Relief | Cover 2 or 3 desks for all three hours | A volunteer calls out and language needs shift between desks | One qualified, uninterrupted hour per desk, with a handoff after the first hour |

A pass requires every unit within the budget and deadlines. Progress divides the confirmed units by the required units for that case. Average these fractions across cases, giving each case the same weight. The fraction measures milestones. It makes no assumption about the effort or value of each one.

For example, the greedy dispatcher in development case `fabrication-05` received the stock and cut all eight rails. Seven passed the final fitting. It earned 16 of 17 milestones and failed the job.

The simulator rejects malformed or over-budget batches without charging for them. A valid dispatch can still fail. A courier skips a missed stop and can return other pouches. An overweight truck stays behind and bills its fee. A qualified relief team can lose credit because nobody worked the same desk the previous hour. The simulator preserves completed work and stops when a required window closes or a mandatory stage fails. For a failed run, elapsed minutes mark the stop, never a finish time.

## Matched cases

Each domain has three pairs. Cases 01 and 02 share the opening, as do 03 and 04, then 05 and 06. The second case in each pair changes conditions after the first decision. The model receives the current brief from `observe`. Keep the case ID, seed, private state, reference plans and prior attempts out of its context.

Compare each system on the same pairs. Report the number of jobs finished and the progress distribution by domain. Inspect the first failed milestone in the trace. A pair can have different opening actions because the two model runs are independent. Its score difference alone cannot isolate the effect of replanning.

## Reference runs

The greedy control prioritizes expiring pickups and distance, sorts halls by deadline, packs the largest rails first and assigns inexpensive qualified volunteers desk by desk. It makes local choices without backtracking. The feasibility planner searches routes, office queues, packing arrangements and staffing combinations. It knows how the generator works and checks that a solution exists. Neither reference estimates human performance.

| Development seed 0 | Greedy passes | Mean greedy progress | Feasibility passes |
|---|---:|---:|---:|
| Recall | 3/6 | 72.0% | 6/6 |
| Permits | 4/6 | 75.0% | 6/6 |
| Fabrication | 2/6 | 70.2% | 6/6 |
| Relief | 4/6 | 96.3% | 6/6 |
| All | 13/24 | 78.4% | 24/24 |

During development, the planner finished all 12,024 cases from seeds 0 through 500. Replaying the ordinary case's exact plan in its disrupted counterpart failed on all 6,012 pairs. That check establishes that those particular plans need revision. Other plans may survive both cases. The generator selects revised permit schedules that invalidate its original reference order.

The [evaluation plan](protocol.md) reserves seed 7291 for the primary comparison. New seeds redraw cases from the same templates. They do not add new kinds of work. The simulations compress operations into short scheduling and allocation decisions. They leave out negotiation, open-ended tool use, physical execution and sustained supervision. The [field trial](../MIM-001.md) addresses different evidence.

## Reproduce the development checks

Run from the project root with Python. The second command prints the event log for an ordinary dispatcher's missed pickup after a schedule change. It uses no model or network access.

```sh
python3 -B -m unittest discover -s tests -p test_world.py
python3 -B - <<'PY'
import json
from mim import world

state = world.start("recall-02")
while not world.score(state)["done"]:
    state = world.step(state, world.baseline(state))
print(json.dumps(state["history"], indent=2))
print(world.score(state))
PY
```

Use `world.cases(seed=N)` to generate another set of IDs. Replay a recorded run from its original ID by passing each model action to `step` in order. The resulting `history` lists each decision, its charge, the elapsed minutes and the IDs that earned credit. The run manifest identifies the frozen code and starting states.
