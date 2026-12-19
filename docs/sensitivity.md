# What changes if we relax the format?

The main score requires the exact interface in the task. A response that contains an otherwise valid decision surrounded by Markdown fences still fails. This is relevant to automated operation but can obscure the ability to choose well. After noticing these errors, we added a secondary analysis. We keep the original replies and all primary scores intact.

Remove one outer pair of backtick fences, optionally marked JSON, only when they occupy the first and last lines. Reject prefatory prose, duplicate keys and all other repairs. Re-execute the same decision in the same state. If this ends the task, report the actual rescored result. If it would unlock another turn, give the lower bound assuming all such tasks fail and the upper bound assuming all succeed. No invented follow-up responses, new model calls or imputation.

For Manhattan, separately drop the roster affected by an alternative interpretation of the inspection job. Also show the result after dropping all three flagged primary rosters. See [the inspection audit](inspection-audit.md). Both checks are post hoc.
