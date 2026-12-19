# Evidence and attribution

The public research bundle includes the exact user-visible observations, final model answers and deterministic scoring code. System messages and hidden reasoning are not collected. Provider records here are client-reported. Digests support reproducibility and drift detection. They are neither signatures from providers nor an external timestamp service.

## Inputs

- The [NYC Department of Health and Mental Hygiene](https://data.cityofnewyork.us/Health/Rodent-Inspection/p937-wjvj) publishes inspection records. [The inspection note](inspections.md) describes the dated third-party mirror and selection. Coverage is limited to inspected properties and properties with later recorded outcomes. The project is independent of the City of New York.
- [nycflights13](https://cran.r-project.org/package=nycflights13) contains US Bureau of Transportation Statistics records and is distributed as CC0. The [dispatch note](transit.md) documents the pinned archive and the exact schedule-to-outcome calculation.
- Contains information licensed under the [Open Government Licence – Toronto](https://www.toronto.ca/city-government/data-research-maps/open-data/open-data-licence/). The [Bike Share Toronto](https://open.toronto.ca/dataset/bike-share-toronto/) feed provides the counts. The observation windows are in the [forecast protocol](../prospective/README.md). No endorsement is implied.
- Task descriptions in the [field atlas](field-atlas.md) are proposals. Local sources document the background. No participation or endorsement by a city, inspector, contractor, nonprofit or local operator is implied.

## Reading an episode

Start at the trial index in results/scored-trials.csv. The evidence path identifies an outcome file. In the same folder, read the numbered turn files in order. Each contains the visible prompt, the raw answer, the client measurement and the objective outcome at that point. The task manifest lists the exact files that were frozen. The reconstructed state is committed by its digest. Replaying the code recovers the full state, including intermediate events.

Earlier development records and deterministic controls are in the original capture folders. The release includes three additional models in a separate cohort. Each received the identical primary panel. Run counts describe independent requests to the clients. Repeats on a case are not independent evidence about different situations.

## What a replay checks

The verifier reconstructs the prompt and resulting state at each turn, recomputes the score and checks the decision digests against each terminal outcome. It also recomputes the summary tables from the recorded trials. The independent source tests cover all legal flight assignments and inspection selections. Model identities use release IDs and client records. A new inference run can give a different answer, even at the same setting.

Provider sessions have different system instructions. The benchmark does not equalize hidden reasoning tokens or dollars. The comparison is between named systems as configured. A deployment with better tools, memory or a human assistant may produce different results.

## Where the extra comparisons came from

The original benchmark plan and the inspection addendum were frozen locally. The headline, expanded cohort, response-format analysis and specialized rules came later. The bootstrap comparison uses those same fixed cases. No higher-scoring reply replaces a lower-scoring reply.

The two controls have different meanings across tracks. In the simulations, `witness` uses a planner or an approval rule. On historical cases it consults held-out outcomes. The post hoc specialized comparison uses only the first two and takes `baseline` on both historical tracks. It gets the same facts in structured form and has intimate knowledge of the task design. Models read text. The check in [analysis.py](../mim/analysis.py) regenerates each recorded control action. The combined comparison in [leaderboard.py](../mim/leaderboard.py) uses the same resamples as the models.

The [inspection breakdown](../mim/rat_labels.py) came after the primary scores. It joins each selected follow-up ticket to [the public audit slice](../data/inspections/audit.csv). The archive has four result labels. We group “Rat Activity” and “Failed for Rat Act” as rat activity. “Failed for Other R” counts toward the original any-failure target only. “Passed” counts toward neither. A later rat label does not establish how many animals were present. See the [field design](rat-control.md) for the separate question of sustained reduction.

## Check the supplemental experiments

The following digests commit to inputs and decisions for the Toronto forecast and to the experimental plan and source records for the replanning experiment. They were recorded locally. Offline replay checks consistency, including the timing information on disk. It cannot independently certify those timestamps.

```sh
python3 -B -m prospective.ride audit prospective/toronto --commit 97166272385fccbcda50e139b2773f5fdd74e90e713ca2fd2ef1fb7874bd9a4f
python3 -B -m adaptation.replay audit adaptation/operations --commit db4dea6e7949dd60f48537f7326bdc1adc25b608e1ab95c57c347c98fc060e60
```

The Toronto choices were locked at 23:00:32 UTC on December 19, 2026. The bike feed updated at 23:30:32 and the dock feed at 23:45:43. All 12 routes met the observation requirements. See [each choice and the reported counts](../prospective/toronto/results.json) and the [108 paired replays](../adaptation/operations/results.json).
