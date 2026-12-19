# Try the benchmark

Open [index.html](index.html) directly in a browser. It needs JavaScript and works offline. You can switch exercises or revisit a result from the case menu. Reloading clears every choice. The page sends nothing and stores nothing in browser storage.

The exercises use all twelve [dispatch](../docs/transit.md) development days and all eight [inspection](../docs/inspections.md) development rosters. They exclude the primary comparisons. Dispatch passes require five on-time arrivals. Inspection passes require three correct predictions. A result shows the prior-history rule and one best choice with hindsight. If a deadline was impossible, that case still counts. The roster includes only anonymous letters and prior history. After locking, it shows which follow-ups failed.

This is a teaching exercise. The offline page contains the answer tables so anyone reading its source can recover them. It offers no proctoring and contributes no human data to the study.

From the project root, run `python3 -B tryout/build.py --check` to compare the standalone file with the generated page. Run `python3 -B tryout/build.py` to rebuild it. The generator checks the frozen model observations, starting states and scorer hashes before computing every legal dispatch and trio with the original Python scorers. It embeds 360 dispatch outcomes and 448 inspection outcomes.
