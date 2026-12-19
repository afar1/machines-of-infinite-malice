# Last Dock · prospective observation

A group needs bikes at one station in Toronto and space to return them at another. The model commits to both stations before anyone knows the later inventory. We check the city's reported counts 30 and 45 minutes after all predictions lock. No bikes are rented or held. A pass means that both reported counts supported the plan at those two observations. It does not prove that anyone could have completed a ride.

## Run and verify

From the project root with Python 3.11 or newer, use a new run directory. A run makes 36 model requests through the same signed-in clients as the main study. Keep the machine awake, online and on an accurate clock through the end of collection.

```sh
python3 -B -u -m prospective.ride run prospective/toronto --workers 4
```

Save the printed `COMMIT` digest before either observed outcome. The command waits for both windows and writes `results.json` automatically. To resume interrupted observation after commitment, replace `audit` with `collect` below. Missed windows remain missing. Never backfill from a current feed.

```sh
python3 -B -m prospective.ride audit prospective/toronto --commit "$COMMIT"
python3 -B -m unittest discover -s prospective -v
```

Audit runs offline and regenerates tasks, exact prompts, controls, station eligibility, case results and the summary. It checks the captured decision times and data against the saved commitment and the observation files against the report. Retain the original report digest separately to detect later edits. This local commitment provides a reproducible record. It cannot independently establish wall time, clock integrity or the authenticity of a feed or model response.

## Locked design

This exploratory track uses one decision per entrant per case. There are 12 cases and 96 distinct stations in a single city at one time. All models receive the identical two observations for each case. Each invocation uses high effort, the standard tool restrictions and one attempt. No response repair, resampling or replacement. Store malformed responses as failures. Flag an unavailable client as missing and show both raw and common-case denominators. Do not pool these results with the repeated simulated tasks.

1. Fetch bike and dock counts twice, 60–180 seconds apart. Require advancing timestamps. Accept a feed age between −5 and 60 seconds and station report ages between −5 and 180 seconds at receipt. Negative tolerance allows small clock differences. Use only active stations in the second input. If the feed stops advancing or cannot provide 12 disjoint cases, stop before inference.
2. With seed 147, construct pickup and return neighborhoods. Each reference station anchors three neighbors within 550 m. The station with zero walking distance is the assumed start or end. Only allow pairs with combined straight-line walking distance up to 580 m and straight-line riding distance of 900–3,000 m. These distances are geographic approximations.
3. Define a pair's capacity as the smaller of its pickup bikes and return docks. Keep neighborhoods whose best current capacity is 3–9. Group size is that capacity or one fewer, with a minimum of three. Keep cases with one to four currently adequate pairs. Prioritize neighborhoods with more stations whose relevant counts changed across the two inputs. Select disjoint cases in that order. This deliberately stresses thin margins and does not estimate the success rate of a typical Toronto trip.
4. Freeze source projections, selected cases, inputs, prompts, CLI versions, code hashes and the greedy policy before inference. Process cases in ID order and dispatch the three model requests for each in the same order through a shared worker pool. Lock the raw decisions, availability flags and future target times within 15 minutes of the final input's feed timestamp. Later targets are relative to the common lock, so each model has the same forecast horizon from its last observation.
5. Use the first qualifying feed at or after each target received within 120 seconds of it. Apply the same age limits as at input. A station may last have reported up to three minutes before capture, so this is a test against published availability with reporting lag. Missing or stale data for any of the case's eight candidate stations at its relevant time exclude the case for all entrants. An observed shutdown counts as zero availability in the affected direction.
6. A pass requires a legal pair with enough reported bikes at the first target and enough reported docks at the second. A missed target or a case with no possible successful pair remains visible in the report. The greedy control maximizes current capacity. The hindsight ceiling maximizes realized capacity. Both break ties by shorter walking distance and then alphabetical code. No feasible choice at the later counts is a failure for every entrant, including hindsight.

Report counts and paired differences descriptively. One shared time window does not provide independent replications. Weather, events, service changes and rebalancing can affect many cases at once. Repeat on independently chosen dates before making claims about general performance.

## Data and attribution

Contains information licensed under the [Open Government Licence – Toronto](https://www.toronto.ca/city-government/data-research-maps/open-data/open-data-licence/). The [Toronto Parking Authority dataset](https://open.toronto.ca/dataset/bike-share-toronto/) lists the public [GBFS feeds](https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/2b44db0d-eea9-442d-b038-79335368ad5a/resource/b69873a1-c180-4ccd-a970-514e434b4971/download/bike-share-gbfs-general-bikeshare-feed-specification.json). The runner records only public station IDs, coordinates, service flags, aggregate counts and timing metadata from [station information](https://tor.publicbikesystem.net/ube/gbfs/v1/en/station_information) and [station status](https://tor.publicbikesystem.net/ube/gbfs/v1/en/station_status). It stores hashes of source responses and normalized observations. The City does not endorse this study.
