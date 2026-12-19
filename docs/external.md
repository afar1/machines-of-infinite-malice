# Run a model through a local adapter

A release outside the bundled clients can take the same [330 scored attempts](score.md). Supply one trusted executable that accepts a single JSON request on standard input and returns one JSON object on standard output. The benchmark starts a fresh process per decision, up to 564 scored calls plus infrastructure retries. Only `run` calls the executable.

Use Python 3.11 or later on macOS or Linux. Follow the [release checks](public-models.md) first. Record the public release and exact version, provider settings, weights or endpoint, system prompts, tool restrictions and how high effort maps to the provider. A returned identifier is the adapter's assertion. Replay cannot independently verify the provider or the weights.

## Interface

The request includes only the provider ID, requested effort and exact prompt. The adapter must forward the prompt unchanged into a fresh session without tools, hidden examples, lookup, answer repair or additional attempts.

```json
{"model":"org/release:7b","effort":"high","prompt":"…"}
```

Return the actual model ID and unmodified final answer. Keep the answer as a string, including malformed JSON, Markdown, refusals and empty replies. The runner scores it.

```json
{"model":"org/release:7b","raw":"{\"visit\":[\"A\",\"B\",\"C\"]}","usage":{"input":640,"output":22}}
```

Optional usage fields are nonnegative integer token counts `input`, `output`, `cached`, `reasoning` and a nonnegative numeric `usd_list`. Include cached inputs in the input total. Omit unknown fields. The shared board sums available token counts, so check individual records for missing usage before making cost comparisons.

Exit nonzero only if no answer was obtained. A process error, 240-second timeout, malformed envelope or identity mismatch is an infrastructure failure. The existing runner allows three attempts per invocation and saves a failure log. An invalid answer inside a valid envelope counts as a scored failure and gets no retry.

## Commands

Replace the illustrative ID and executable below. The optional `--name` gives provider IDs containing slashes or colons a safe directory and leaderboard label. The exact `--model` still has to match the returned ID. Supply `--adapter` last, followed by an absolute executable path and any literal arguments.

```sh
python3 -B -m mim.external freeze runs/candidate --model org/release:7b --name org-release-7b --adapter-version local-1 --adapter /absolute/path/to/adapter
python3 -B -m mim.external run runs/candidate --model org/release:7b --name org-release-7b --adapter-version local-1 --workers 2 --adapter /absolute/path/to/adapter
python3 -B -m mim.external status runs/candidate
python3 -B -m mim.external audit runs/candidate
python3 -B -m mim.leaderboard --groups december candidate --out combined-results
```

Repeat the run command to resume. Use a new directory per release. The freeze records a fingerprint of the executable, arguments and permitted environment variable names. Prefer a self-contained executable. If you supply an interpreter and a script path, the fingerprint covers the interpreter and the path string. Pin the script and dependencies separately.

The runner supplies a minimal environment. If needed, add `--credential-env PROVIDER_KEY` before `--adapter` to forward an existing variable by name during inference. Keep credentials out of argument values. The runner discards standard error and saves only validated response fields and generic infrastructure errors. Raw answers are retained as evidence. Review them before sharing. The executable runs with your local permissions. Use trusted code in an isolated environment.

Status replays completed episodes. Audit requires all 330 attempts and both controls on all 110 cases. It checks case commitments, provider IDs, deterministic control actions and the recorded scores without needing the executable, credentials or network. Publish only after auditing the external cohort.

## Example using an existing local server

This example assumes an already running offline server at `127.0.0.1:8000` that accepts the fields below, returns the exact served model ID and supports high reasoning effort. The script makes one loopback request, follows no redirects and contains no download logic. Configure the server itself to use preloaded weights with no remote fallback. Save it as an executable with the absolute path of your Python interpreter on the first line.

```python
#!/usr/bin/python3
import http.client
import json
import sys

request = json.load(sys.stdin)
body = {"model": request["model"], "reasoning_effort": request["effort"],
        "messages": [{"role": "user", "content": request["prompt"]}], "stream": False}
conn = http.client.HTTPConnection("127.0.0.1", 8000, timeout=230)
conn.request("POST", "/v1/chat/completions", json.dumps(body), {"Content-Type": "application/json"})
response = conn.getresponse()
if response.status != 200:
    sys.exit(1)
result = json.load(response)
message = result["choices"][0]["message"]
raw = message.get("content") or message.get("refusal") or ""
usage = result.get("usage") or {}
counts = {name: usage[field] for name, field in [("input", "prompt_tokens"), ("output", "completion_tokens")]
          if usage.get(field) is not None}
print(json.dumps({"model": result["model"], "raw": raw, "usage": counts}))
```
