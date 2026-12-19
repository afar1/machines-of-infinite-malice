# Manhattan · Three visits left

## Preregistration addendum

This addition to the primary protocol tests triage. Three visits are available for eight recently failed properties. Pick three whose next recorded compliance inspection will also fail. A hit means any result other than Passed. The test does not count rats, attribute causes, prescribe treatment or evaluate the effects of visits. A failure can reflect a different issue. Some places were never inspected. Results apply only to properties represented in these records.

Use 40 disjoint eight-property rosters. The January and February panels are development. The other 32 are primary. Freeze inputs before model runs and before checking holdout performance. All three entrants receive three trials per roster at high effort. Use a strict pass only for three hits. Also report hits per three picks, absolute difference from the prior-history rule and the mean yield of a uniform selection. Report the hindsight bound. For descriptive uncertainty, resample the eight calendar months in pairs across policies, keeping each month's cases and all repeated trials together. No causal or population claims.

## Evidence

The [New York City Department of Health and Mental Hygiene archive](https://data.cityofnewyork.us/Health/Rodent-Inspection/p937-wjvj) identifies job, property, inspection type, inspection date, approval date and findings. The city explains [how reinspections work](https://www.nyc.gov/site/doh/health/health-topics/rat-inspections.page). The city data service was unavailable at extraction. We used a dated [April 21, 2026 archive mirror](https://huggingface.co/buckets/rats-fyi/rats-nyc/tree/data/raw/p937-wjvj/2026-04-21), not a live city export. The mirror is a provenance limitation. The snapshot may reflect later corrections to older records. Document and source hashes are in data/inspections/source.json.

At the start of each month from January through October 2025, find Manhattan properties with one initial inspection on that job in the four-year extract, conducted in the previous 30 days, approved by the previous day and failed. Require a first compliance result on that job within the next 60 days so every choice is scorable. This is a retrospective eligibility filter. Future results do not determine selection. Choose one job per property in sorted order. Exclude property IDs already sampled. Select 32 properties without replacement by a fixed seeded draw. Use all four panels of eight. The shown history excludes the index inspection and any inspection not yet approved. A missing history means no other eligible records, not a clean bill of health. No model sees ticket IDs, property IDs, dates of the later checks, addresses or labels for the follow-ups.

The rate control ranks the properties by their past failure fraction across both kinds of inspection, with one extra pass and one extra fail for smoothing. Ties follow roster order. For each roster with F later failures, a random selection has expected yield F/8 and pass probability C(F,3)/C(8,3). The hindsight policy sees all outcomes. A roster with fewer than three failures cannot pass, even with perfect information. All rosters stay in the denominator.

## Reproduction

From the project directory run `python3 data/inspections/build.py` to reconstruct rosters from the included seven-column extract. The source can be independently streamed from the archive URL in source.json through `python3 data/inspections/extract.py` to check the raw and filtered digests. Models see only the observation, never the archive. Use `python3 -m mim.inspections audit runs/inspections` to verify the decisions against the frozen cases. See docs/protocol.md for global rules.
