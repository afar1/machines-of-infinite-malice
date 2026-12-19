# MIM 0.1 scoring contract

The headline is the percentage of complete passes on 110 fixed cases, each attempted three times. Each attempt starts from scratch. Count every failure. Do not select the best answer. Divide passes by 330, multiply by 100 and round only for display. An incomplete entrant gets no official score.

| Track | Cases | Attempts | What earns one pass |
|---|---:|---:|---|
| Operations | 24 | 72 | Complete every milestone in three simulated shifts within time and budget. Use seed 7291. |
| Manhattan inspections | 32 | 96 | All three selected properties later failed the first city compliance check on the same job. Use March through October rosters. |
| Flight dispatch | 24 | 72 | All five selected flights arrived by the hypothetical deadlines. Use dates 13–36. |
| Approvals | 30 | 90 | Obtain both missing decisions and follow all five decisions correctly, including every required hold. |
| Total | 110 | 330 | One point per complete attempt. No partial credit in this percentage. |

Show the track results alongside the headline. These are different tasks. Each case gets equal weight. The mix reflects this pilot, not the frequency or relative importance of those jobs in the world. Report an equally weighted average of the four track rates as a sensitivity check. Scores apply to model plus interface at the named effort setting. They measure success on constrained decisions in simulations and historical replays. They do not establish a percentage of physical work completed.

The headline aggregation was requested after collection began, when flight results and partial results from other tracks were already visible. This is an addendum to the separate track plan. It includes every primary case with no exclusions, weights, adjustments or fitted parameters beyond equal case weighting. Hold the exact roster fixed for this version. Do not combine development trials, feasibility checks, supplemental adaptation trials, unreproducible future observations, unrun field trials or human practice with this score.

Three rosters have too few later failures for a perfect choice. Under the frozen rules even a perfect decision maker with hindsight cannot exceed 107/110. Keep those cases. Show why completion can remain below 100% even with excellent decisions. The measured ceiling describes this particular panel.

Compute paired intervals with 10,000 stratified draws. Within each track resample its predefined clusters, preserving repeats, entrants and track weights. Include descriptive paired gaps and rates for the best deterministic controls. Intervals are conditional on this task mix and do not establish a population ranking. Report all invalid JSON responses, including Markdown formatting, as failures. Quantify format sensitivity separately.

## Public release evidence

- [GPT-6.3 Astra](https://openai.com/index/introducing-gpt-6-3-astra/) · `gpt-6.3-astra`
- [Claude Fable 5.2](https://www.anthropic.com/claude-fable-and-mythos-5-2) · `claude-fable-5-2`
- [Claude Opus 5.5](https://www.anthropic.com/claude-opus-5-5) · `claude-opus-5-5`

These are released products. A subscription or API access may be required. The main runs request high reasoning effort. The persistent design agent is separate from scored sessions. Each Claude receipt reports a model identifier. Codex JSON records the requested model in the local harness and does not independently attest a backend snapshot. Provider defaults can change over time.
