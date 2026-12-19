# Adding a released model

MIM 0.1 compares named, publicly released systems. It makes no assumption about a future improvement in intelligence. Each model must actually answer the same 110 cases three times. A test of a newer model is a new result, never an estimate from an earlier score.

## Release workflow

1. Check the provider's announcement, exact model ID and access. Record the date, URL, adapter, effort, client version and whether the provider returns a model identifier. Use a versioned name when one exists. Do not treat private previews, aliases such as “latest”, a renamed product or a benchmark claim as evidence of a new measured system.
2. Freeze against the existing 0.1 task manifests. Use an isolated signed-in account with a sufficient inference allowance. The pilot used Codex and Claude Code in noninteractive mode. There are at most 564 model decisions per entrant, plus infrastructure retries if necessary. Model calls can consume paid usage. No test requires credentials to a bank, a city or a courier.
3. Run all 330 attempts. Keep every invalid model reply and every infrastructure failure. Resume from disk on interruption. Require complete coverage and a clean replay before adding a score.
4. Review score changes against the closest previous release by matched case. Show rates by track, the number of jobs consistently finished, the effect of invalid formatting and any changes to clients. Retain all old reports. Publish from a reviewed change to the leaderboard.
5. Keep 0.1 fixed. Treat scores on this public panel as open-book risks once its source is released. For a fresh test of generalization, freeze new dates, cities and task instances before seeing answers. Name that panel separately. Never swap cases into a published series.

## Run

Use Python 3.11 or later on macOS or Linux. The CLI clients must support the flags in [clients.py](../mim/clients.py). The scorer and replay require only the Python standard library. From the repository root, for example,

```sh
python3 -m mim.bench freeze runs/candidate --models gpt-6.3-astra
python3 -m mim.bench run runs/candidate --models gpt-6.3-astra --workers 2
python3 -m mim.bench status runs/candidate
python3 -m mim.bench audit runs/candidate
```

Substitute the actual release IDs. Supply multiple IDs after `--models` to interleave their runs. Use the same command and folder to resume, or a new folder to run again. The default Codex selection prefers the bundled macOS client when present. Set `MIM_CODEX` to the path of another compatible client. For an added cohort in runs/candidate, generate a combined board in a fresh directory with

```sh
python3 -m mim.leaderboard --groups december candidate --out new-results
python3 -m report.tables new-results
```

Use only distinct IDs in a combined board. If repeating an already scored model, compare the separate runs instead. Keep provider changes out of the frozen engine. For a new API, use the [external adapter interface](external.md) and document the system prompt, available tools, input handling, reasoning budget, retries and response metadata. A publisher must verify model identity, complete capture, public release and task parity before merging a submission. A local digest alone does not authenticate who produced an answer.

## Models in this release

The first three models have [public release references in the scoring contract](score.md). The expanded panel adds [GPT-6.2 Astra and Sol](https://openai.com/index/introducing-gpt-6-2-astra-sol/) and [Claude Sonnet 5.5](https://www.anthropic.com/claude-sonnet-5-5). The latter panel runs only on the primary cases, with the same effort and grading. No extra model was selected based on its score.

For a continuing series, poll the approved provider catalogs on a schedule. Use the release ID and benchmark version as a unique run key. Keep catalog discovery separate from inference authorizations, and score publication separate from both. Publish a new entry only when the release is verified and every assigned case replays. New prompts or different scoring rules need a new benchmark version.

## Detect additions without running them

```sh
python3 -m mim.catalog codex scratch/first.json
python3 -m mim.catalog codex scratch/second.json --since scratch/first.json
```

Run the second command against the last successful snapshot on a cadence of your choice, giving each capture a fresh path. The default example uses the signed-in Codex catalog. Alternatively use `openai` with OPENAI_API_KEY or `anthropic` with ANTHROPIC_API_KEY, following the [OpenAI](https://developers.openai.com/api/reference/resources/models/methods/list) and [Anthropic](https://platform.claude.com/docs/en/api/models/list) catalog APIs. The scanner only reads the source requested. It neither sends model prompts nor publishes anything. Account-specific changes can appear before or after a general release. Check the announcement and use the exact ID in the runner. Keep private catalogs outside the publication bundle.

Do not pass catalog text to a shell as a command. No scheduled paid job is installed by this repository. Run inference on a trusted machine. A public pull request must never run code with model credentials.
