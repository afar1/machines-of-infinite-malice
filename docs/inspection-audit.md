# Manhattan inspection audit

The frozen instructions refer to the first follow-up. Scoring uses the first compliance check on the **same inspection job**. Three of 320 properties also had an earlier compliance visit on a different job. Only one property in the primary panel has a different binary label if the other job is used instead, G in nyc-09-4. All three other-job visits occurred before the roster date. Choosing the earliest check after the roster date changes no labels. For completeness, a sensitivity analysis omits the entire nyc-09-4 roster. It stays in the primary analysis. The other-visit cases were G in nyc-01-4, D in nyc-03-3 and G in nyc-09-4.

Inspection histories use dates. When multiple records share a date, the extractor orders them by approval date and ticket ID instead of inspection time. This changes the fourth-most-recent entry for A on nyc-01-2 and H on nyc-07-1. Counts and outcome labels are unaffected. The records use approval as a proxy for availability. The [city's public portal](https://a816-dohbesp.nyc.gov/IndicatorPublic/Rats/) describes reporting lag. We cannot certify exactly what an outsider saw on those dates.

Property identifiers and tickets come from the public NYC dataset and are linkable back to public records. The model inputs use roster letters and exclude street addresses, property IDs, ticket numbers and future outcomes. The public release keeps inspection ticket numbers for verification. They are linkable to the city archive. The audit slice replaces job and property identifiers with study numbers.

An independent check reconstructed the first compliance visit by timestamp and tested all 2,240 legal selections against recorded results. A passing check means the selected records match the frozen scoring rule. It cannot certify the third-party archive as an original city release.


## Rebuild from the full mirror

The frozen addendum describes the original research workspace. The public bundle includes the 320 selected jobs, with their initial and compliance records in audit.csv. It omits the full 303,778-row intermediate extract to avoid redistributing unrelated property histories. The independent scorer check works offline on this slice. To recreate all feature histories and the selection process, stream the dated mirror through the original filter. This optional step downloads roughly 340 MB and writes data/inspections/manhattan.csv.gz locally.

```sh
curl --fail --location https://huggingface.co/buckets/rats-fyi/rats-nyc/resolve/data/raw/p937-wjvj/2026-04-21/p937-wjvj.csv | python3 data/inspections/extract.py
python3 data/inspections/build.py
python3 data/inspections/subset.py
```

Compare both digests in data/inspections/source.json to the committed values before interpreting a refreshed archive.
