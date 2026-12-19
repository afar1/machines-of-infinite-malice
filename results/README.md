# MIM 0.1 results

Each system got three fresh attempts at every case. A pass requires every condition. The score counts every attempt, including malformed replies. The last column counts cases where the system succeeded on all three attempts.

| Released model | MIM 0.1 | Passed | 95% interval | Passed all three times |
| --- | ---: | ---: | ---: | ---: |
| Claude Fable 5.2 | **76.7%** | 253/330 | 70.9% to 82.1% | 84/110 |
| GPT-6.3 Astra | **75.2%** | 248/330 | 69.1% to 81.2% | 82/110 |
| GPT-6.2 Astra | **74.2%** | 245/330 | 68.2% to 80.6% | 81/110 |
| GPT-6.2 Sol | **74.2%** | 245/330 | 68.2% to 80.6% | 81/110 |
| Claude Sonnet 5.5 | **73.6%** | 243/330 | 67.6% to 80.0% | 78/110 |
| Claude Opus 5.5 | **68.5%** | 226/330 | 62.1% to 74.8% | 63/110 |

These are pilot results for specific models and clients on 110 short simulations and historical replays. No human baseline or physical completion rate has been measured.

## What counted

| System | Operations | NYC inspections | Flights | Approvals |
| --- | ---: | ---: | ---: | ---: |
| Claude Fable 5.2 | 70/72 | 36/96 | 57/72 | 90/90 |
| GPT-6.3 Astra | 71/72 | 30/96 | 57/72 | 90/90 |
| GPT-6.2 Astra | 72/72 | 28/96 | 55/72 | 90/90 |
| GPT-6.2 Sol | 72/72 | 30/96 | 53/72 | 90/90 |
| Claude Sonnet 5.5 | 67/72 | 31/96 | 55/72 | 90/90 |
| Claude Opus 5.5 | 62/72 | 29/96 | 53/72 | 82/90 |
| Simple rules | 9/24 | 9/32 | 18/24 | 15/30 |
| Specialized rules | 24/24 | 9/32 | 18/24 | 30/30 |
| Ceiling | 24/24 | 29/32 | 24/24 | 30/30 |

The simple rules passed 51/110 cases. The specialized rules passed 81/110 (73.6%). They use the operations planner, the revision-aware approval rule and the same two historical predictors. We assembled this comparison after seeing results. These rules have detailed knowledge of the benchmark. The last row also uses future outcomes on both historical tracks. Three inspection cases were impossible even in hindsight.

## How far each model got

| System | Milestones | Correct picks | On-time flights | Correct decisions | Finished / eligible | Justified holds | Blocked attempts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Fable 5.2 | 99.8% | 74.3% | 95.8% | 100.0% | 300/300 | 150/150 | 0 |
| GPT-6.3 Astra | 99.3% | 72.9% | 95.8% | 100.0% | 300/300 | 150/150 | 0 |
| GPT-6.2 Astra | 100.0% | 69.4% | 95.3% | 100.0% | 300/300 | 150/150 | 0 |
| GPT-6.2 Sol | 100.0% | 70.5% | 94.7% | 100.0% | 300/300 | 150/150 | 0 |
| Claude Sonnet 5.5 | 97.5% | 72.2% | 94.2% | 100.0% | 300/300 | 150/150 | 0 |
| Claude Opus 5.5 | 88.3% | 69.1% | 93.6% | 91.1% | 273/300 | 137/150 | 0 |

These are mean fractions within each track. Each inspection roster requires three picks and each flight date requires five arrivals. The final four columns describe approvals. A simulated job with a valid hold counts as a correct decision. Only eligible jobs can earn a completion. A blocked attempt means the model issued a go instruction without authority.

## Which follow-ups actually mentioned rats?

The prompt asked for properties that would fail for any reason. After scoring, we separated records explicitly labeled Rat Activity or Failed for Rat Act from Failed for Other R. We used the same choices. This breakdown cannot measure the effects of sanitation or pest control. No model entered a building.

| System | Slots | Rat label | Other failure | Passed inspection | Unfilled | All three rat labels |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Fable 5.2 | 288 | 192 | 22 | 74 | 0 | 29/96 |
| GPT-6.3 Astra | 288 | 186 | 24 | 78 | 0 | 21/96 |
| GPT-6.2 Astra | 288 | 174 | 26 | 88 | 0 | 20/96 |
| GPT-6.2 Sol | 288 | 179 | 24 | 85 | 0 | 21/96 |
| Claude Sonnet 5.5 | 288 | 188 | 20 | 80 | 0 | 27/96 |
| Claude Opus 5.5 | 288 | 174 | 25 | 77 | 12 | 19/96 |
| Simple rules | 96 | 60 | 7 | 29 | 0 | 8/32 |

Of 256 distinct follow-ups, 124 had a rat label, 25 had another failure and 107 passed. Each model saw the same 32 rosters three times. Invalid selections leave three slots unfilled. Uniform random selection would yield three rat labels 11.2% of the time. At most 27/32 rosters could produce three rat labels. These are descriptive counts. Models were never asked to optimize this narrower outcome.

## What changes with the scoring rule

| System | First attempt | At least one pass | Equal track weights | Invalid JSON | Strict | Allow code fences |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Fable 5.2 | 84/110 | 85/110 | 78.5% | 0 | 253/330 | 253/330 |
| GPT-6.3 Astra | 83/110 | 83/110 | 77.3% | 0 | 248/330 | 248/330 |
| GPT-6.2 Astra | 81/110 | 83/110 | 76.4% | 0 | 245/330 | 245/330 |
| GPT-6.2 Sol | 82/110 | 82/110 | 76.2% | 0 | 245/330 | 245/330 |
| Claude Sonnet 5.5 | 81/110 | 84/110 | 75.4% | 2 | 243/330 | 243–244/330 |
| Claude Opus 5.5 | 74/110 | 83/110 | 70.3% | 23 | 226/330 | 237–246/330 |

The first two columns count cases. Selecting the best of three overstates reliability. Equal track weights give each track 25% regardless of case count. The last column removes only outer Markdown code fences and replays the saved answer. A range covers every possible outcome of turns that never ran. This is a post hoc check.

## Matched differences

We drew 10,000 bootstrap samples with seed 710241, resampling 54 clusters within strata. We kept all systems and repeats together for each case. The units are inspection months, flight dates, opening ledgers and pairs of operations within each domain. Intervals describe variation under this sampling procedure. They cannot account for task design, shared templates, contamination or changes at a provider.

Subtract the second system’s pass rate from the first. Wins and losses compare the fraction of successful attempts within each case. A 2/3 versus 1/3 result counts as one win. None of these exploratory comparisons adjusts for multiple testing.

| First system | Second system | Gap in points | 95% interval | Wins | Ties | Losses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra | Specialized rules | +1.5 | -1.8 to +5.2 | 3 | 105 | 2 |
| Claude Fable 5.2 | Specialized rules | +3.0 | -0.6 to +7.6 | 4 | 105 | 1 |
| Claude Opus 5.5 | Specialized rules | -5.2 | -8.8 to -1.5 | 2 | 88 | 20 |
| GPT-6.2 Astra | Specialized rules | +0.6 | -2.1 to +3.3 | 3 | 106 | 1 |
| GPT-6.2 Sol | Specialized rules | +0.6 | -2.4 to +3.6 | 2 | 106 | 2 |
| Claude Sonnet 5.5 | Specialized rules | -0.0 | -2.4 to +2.4 | 3 | 103 | 4 |

| First system | Second system | Gap in points | 95% interval | Wins | Ties | Losses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra | Claude Fable 5.2 | -1.5 | -3.9 to +0.6 | 1 | 106 | 3 |
| GPT-6.3 Astra | Claude Opus 5.5 | +6.7 | +3.9 to +10.0 | 20 | 89 | 1 |
| GPT-6.3 Astra | GPT-6.2 Astra | +0.9 | -0.6 to +2.7 | 2 | 107 | 1 |
| GPT-6.3 Astra | GPT-6.2 Sol | +0.9 | -0.6 to +3.0 | 2 | 107 | 1 |
| GPT-6.3 Astra | Claude Sonnet 5.5 | +1.5 | -1.8 to +4.8 | 6 | 101 | 3 |
| Claude Fable 5.2 | Claude Opus 5.5 | +8.2 | +4.8 to +11.8 | 22 | 87 | 1 |
| Claude Fable 5.2 | GPT-6.2 Astra | +2.4 | -0.6 to +6.1 | 4 | 105 | 1 |
| Claude Fable 5.2 | GPT-6.2 Sol | +2.4 | -0.3 to +5.8 | 4 | 105 | 1 |
| Claude Fable 5.2 | Claude Sonnet 5.5 | +3.0 | -0.3 to +7.6 | 7 | 101 | 2 |
| Claude Opus 5.5 | GPT-6.2 Astra | -5.8 | -8.5 to -3.0 | 2 | 88 | 20 |
| Claude Opus 5.5 | GPT-6.2 Sol | -5.8 | -8.2 to -3.6 | 1 | 91 | 18 |
| Claude Opus 5.5 | Claude Sonnet 5.5 | -5.2 | -8.8 to -1.5 | 4 | 86 | 20 |
| GPT-6.2 Astra | GPT-6.2 Sol | -0.0 | -1.5 to +1.2 | 2 | 107 | 1 |
| GPT-6.2 Astra | Claude Sonnet 5.5 | +0.6 | -1.8 to +3.0 | 5 | 103 | 2 |
| GPT-6.2 Sol | Claude Sonnet 5.5 | +0.6 | -2.4 to +3.6 | 5 | 101 | 4 |

## Inference

| Requested ID | Calls | Minutes | Input | Cached input | Output | List USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| claude-fable-5-2 | 564 | 60.1 | 2,044,821 | 1,863,374 | 308,866 | $15.62 |
| gpt-6.3-astra | 564 | 44.1 | 7,260,054 | 5,419,008 | 39,086 | Unknown |
| gpt-6.2-astra | 564 | 41.4 | 8,353,653 | 7,340,032 | 45,336 | Unknown |
| gpt-6.2-sol | 564 | 50.3 | 8,353,650 | 7,489,280 | 89,358 | Unknown |
| claude-sonnet-5-5 | 562 | 55.4 | 2,231,385 | 1,511,429 | 344,502 | $6.47 |
| claude-opus-5-5 | 551 | 47.3 | 1,910,120 | 1,721,331 | 242,785 | $6.71 |

Primary trials only. Minutes sum client elapsed times across calls, including startup and waiting. Calls ran concurrently. Cached input is included in input. Providers count tokens and context differently. Prices are provider estimates where available. They do not establish the amount billed. Codex records the requested ID. Claude Code also reports the ID it used.

The full numeric results and per-track comparisons are in [scores.json](scores.json). The [trial index](scored-trials.csv) points to each outcome from the repository root. The original cohort and development runs are in [episodes.csv](episodes.csv).
