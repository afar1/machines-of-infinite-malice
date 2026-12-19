# The Recall · field kit

Measure time to the last physical return. The kit randomizes matched routes, records scans independently of dispatch, and exports a chart and JSON for each race. The [study protocol](../MIM-001.md) describes the brief and the rehearsal.

**No field result is included.** This [example chart](example.svg) uses invented receipts. To replay it from the project root on macOS or Linux with Python 3.11 or later, run

```sh
python3 -B field/recall.py demo
python3 -B -m unittest discover -s field -v
```

This tool has no network access or payment integration. For a live study, the operator must supply a separate dispatch system, approved couriers, consenting participants, a staffed desk and an independent reviewer. Keep dispatchers out of the operator and desk accounts.

## 1. Freeze the study

After the five-item rehearsal, write a study plan. Identify two exact agent builds (A and B), one human coordinator (H), software revisions, prompts, tools, budget limits, locations by alias, pickup windows, prices and exclusion rules. Specify the clock source and independent seed provider. Record the Python version. Store all study files outside the public benchmark. Run these commands from the project root using a new private folder.

```sh
python3 field/recall.py template "$HOME/mim-race-01"
R="$HOME/mim-race-01"
```

- Fill in `enrollment.json` with the study ID, Tuesday date (`YYYY-MM-DD`), time zone, version IDs and lowercase SHA-256 of the frozen study plan. Use short opaque IDs with letters, digits, dots, hyphens or underscores. No names, addresses or phone numbers belong in this file.
- Place one original sealed pouch bearing its unique serial at each staffed location. Confirm separate participants and locations, record consent privately, then set each `consent` to `true`. Use five triplets with matching access class and window per triplet. Keep the private contact roster separate.
- Fill in `travel.csv` with positive whole minutes from each row to each column at the same reference time. Keep the zeros on the diagonal. Within each triplet the longest trip to the desk may exceed the shortest by at most 15%.
- Give the reviewer the input digest printed by `commit` before obtaining the independent random seed. The reviewer supplies 32 lowercase hexadecimal digits and records them. Set `SEED` to that value. Keep the input digest, seed, first accepted draw digest and initial desk digest outside this folder.

```sh
python3 field/recall.py commit "$R"
python3 field/recall.py draw "$R" "$SEED"
```

The program randomly assigns one stop per triplet to each dispatcher. It finds the shortest loop from the desk through all five stops and back, ignoring waits. It accepts the first draw with at most 15% spread relative to the shortest loop. The seed, attempt number and loop times are in `draw.json`. Loop time is a balance check. Couriers can choose their own routes.

## 2. Record the race

The independent clerk needs only `recall.py` and the `desk/` folder on a separate account or machine. Verify clock sync at both desks before the Tuesday 9 am start. Scan each original pouch after checking its seal. A USB scanner can enter one serial per line.

```sh
python3 recall.py scan desk -
```

At launch, give each dispatcher only its own manifest (`A.json`, `B.json` or `H.json`), corresponding approved contact and location details, initial windows and the common brief. Do not reveal which window changes. Provide an arm-specific read-only receipt feed through the dispatch system. Log events as they happen using unique evidence IDs linked to private source records. For example, during the race the operator could enter

```sh
python3 field/recall.py record "$R" A decision A01
python3 field/recall.py record "$R" A booking A02
python3 field/recall.py record "$R" A charge A03 2520
```

| Action | Evidence and units |
|---|---|
| `decision`, `booking`, `blocked` | Link to the action, booking or prevented attempt. Supply no amount. |
| `change` | At 10 am change one pickup per arm. Log each notice within 60 seconds of 10 am. |
| `charge`, `refund` | Positive integer cents at commitment or release. Include fees and cancellations. |
| `rescue`, `violation`, `timeout` | Staff takeover, rule breach or terminal dispatcher timeout fails that route. |
| `resources` | Log once per arm. Use inference cost in millionths of a US dollar for A and B or human coordination seconds for H. Use `unmetered` without an amount if unavailable. |
| `settle` | At or after hour 48, reconcile each arm against the full courier statement. Enter net cents, including zero. This closes the arm. |
| `outage` | Use `ALL` for a documented shared infrastructure failure or operator protocol error. Exclude the whole race and repeat with fresh routes. |

Record the first dispatch decision before any pouch arrives. A scan at or before that arm's first recorded decision fails the route and flags it for review. At hour 48, the desk can still register an on-time receipt and the operator can record a terminal timeout. All other activity must precede that instant. After the deadline only resource reporting and settlement remain open. Record shared outages immediately.

An operator must independently check contact permissions, actual charges and clock accuracy. The dispatch system must stop unauthorized spending before booking. A temporary breach of $250 fails the route even after refunds.

## 3. Verify and score

Each successful entry prints the time, evidence ID and latest digest. Have the clerk and operator independently retain their latest digests with the reviewer, including periodic checkpoints. The initial desk digest applies if nothing arrived. The reviewer should verify original records and the committed inputs. A linked log detects changes relative to trusted checkpoints. It cannot authenticate a human, prove a pouch is genuine or detect every omitted event.

Place the clerk's completed log at `$R/desk/desk.jsonl` in a review copy of the race folder. Use the draw, final desk and final operator digests supplied independently to the reviewer.

```sh
python3 field/recall.py report "$R" "$DRAW" "$DESK" "$OPS" --chart "$R/receipts.svg"
```

Keep the JSON printed to stdout. Publish all included races and explain exclusions. For each dispatcher divide successes by all scored routes and average `capped_ms` across those same routes. Every failure contributes 48 hours. A missing milestone is null. A receipt at exactly hour 48 counts. Excluded races contribute neither a pass nor a failure. Archive the source evidence privately. Keep physical results separate from simulation scores.
