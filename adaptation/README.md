# How much does replanning help?

This supplemental experiment asks what happens when a model receives updated conditions after making a binding first decision. Both branches face the same simulated disruption with exactly the same opening action, clock, budget and completed work.

This plan was written after the primary experiment began and before requesting any supplemental responses. It leaves the [primary analysis](../docs/protocol.md) unchanged. The [Operations](../docs/world.md) generator deliberately includes changes that can defeat a previously feasible schedule. These cases measure the value of replanning here. They cannot establish how often disruptions happen in the field.

## Commitments

Use every ordinary case in the primary Operations panel at seed 7291. Pair cases 01, 03 and 05 in each of the four domains with 02, 04 and 06 respectively. Keep all three original repetitions for each of the three systems. This gives 36 pairs per system and 108 total. Do not select cases by their original outcome. The ordinary and disrupted prompts must match byte for byte at decision one.

Replay the original first response in the disrupted case. A failed opening counts as a failure in both branches and earns whatever partial progress the simulator confirms. Otherwise, fork the resulting state.

- **Fixed.** Replay the original ordinary run's remaining answers unchanged and in order. Those answers were generated using ordinary observations as the original run proceeded. They were never a single plan written at the outset. Stop as soon as the simulator ends the job. If the ordinary job ended early and the disrupted one needs another decision, record a failed job with no recorded continuation. Preserve all confirmed progress. Never invent a missing action.
- **Updated.** Give the same system the current disrupted observation for each remaining decision. Use the same client version, high effort, strict JSON parser, fresh session per decision and tool restrictions as the primary trial. Never show the original plan, paired answer or score. Make at most two new scored calls per pair, up to 216 total. No retries for a scorable reply.

Malformed JSON, a refusal or another response outside the accepted interface fails under the primary rules. Record invalid JSON separately from parsed actions rejected by the simulator, budget violations, missed outcomes and missing continuations. Keep the exact simulator reason and turn. A missing base file or unavailable client is an incomplete observation. Never convert it to a failed job or a zero. Wait for a complete panel before reporting estimates.

## Analysis

For each system, subtract fixed passes from updated passes and divide by 36. A rescue means only the updated branch passes. A regression means only the fixed branch passes. Report both counts, the two ties, failed openings, missing continuations, mean progress and its paired change. Show the same counts by domain.

Keep three secondary comparisons separate. Show all source runs with three recorded responses, including invalid ones. Show originally successful runs. Finally, show cases where a solution still exists after the recorded first move. These subsets depend on the system's actions. They can differ between systems and can be easier than the full panel.

Use 10,000 bootstrap draws with seed 20261219. Within each domain, sample three of the three opening cases with replacement, carrying all repetitions and both branches together. Report interpolated 2.5th and 97.5th percentiles of the pass-rate differences. The 12 distinct openings provide limited evidence. The interval describes sensitivity to the openings.

Updated answers are fresh samples generated later. The contrast includes both new information and another opportunity to decide. It cannot separate these effects, measure memory across sessions or establish a real-world effect. This is a comparison within each system. Keep it separate from the main results.

## What can be solved

An offline check before supplemental collection found that **no single fixed sequence can pass both versions of any of the 12 pairs**. Consequently, a model that passed the ordinary case will always fail its fixed replay. This is a property of the test. The useful measurement for those runs is how often the model finds a new solution. A fixed replay of an originally unsuccessful plan can still succeed by chance.

Run `python3 -B -m adaptation.compatibility` to inspect the evidence. The check searches joint courier routes and finds the cheapest common permit schedules. For fabrication it adds the smaller of the two load limits for trucks that arrive in time in both versions. For relief it computes a lower bound on staffing costs, even allowing a volunteer at multiple desks and dropping handoff constraints except that someone in hour 2 must be available in hour 3. The bounds rule out success in these six pairs.

The separate recovery calculation fixes each original first action in the disrupted case. With hindsight it searches the remaining routes, checks the cheapest legal permit queues, solves material and freight packing or enumerates qualified crews and handoffs. A first move can leave the task impossible even if the simulator accepts it. Neither check supplies information to the model.

## Collection and verification

Freeze the plan, script, client, simulator, original run manifest and complete list of assigned pairs locally. The underlying base runs can still be in progress. Before each new request, verify the ordinary episode against the frozen simulator and record its outcome and response hashes. Process ready pairs in a seeded shuffle. Use a separate pool of workers. Inputs become ready as the original run finishes.

Retain unsuccessful infrastructure attempts. Allow at most three attempts per new decision, each with the primary client's 240-second timeout. A provider limit pauses that system. A recorded request interrupted before a response was saved consumes an attempt. Reuse every recorded response on resume. Never replace a completed answer. Leave exhausted or missing decisions visible as incomplete.

From the project root run the following commands, saving the printed commitment independently after the first command. Use a new subdirectory for a separate study. The official input is `runs/operations`.

```sh
python3 -B -m adaptation.replay freeze adaptation/operations
python3 -B -u -m adaptation.replay run adaptation/operations --commit "$COMMIT" --workers 4 --wait-minutes 90
python3 -B -m adaptation.replay status adaptation/operations --commit "$COMMIT"
python3 -B -m adaptation.replay audit adaptation/operations --commit "$COMMIT"
python3 -B -m unittest discover -s adaptation -v
```

Only `run` invokes models. It resumes the same folder, waits up to the specified minutes for additional base cases and writes `results.json` only for the complete panel. Save its printed result digest. Supply `--result-digest` to audit against that independent copy. The offline audit rebuilds both branches, checks original and supplemental answers and regenerates the report. Local digests detect drift relative to a trusted copy. They do not prove provider identity or independent registration.
