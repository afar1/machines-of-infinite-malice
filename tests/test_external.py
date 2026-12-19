"""The subprocess fixtures are offline Python programs. No model or credentials needed."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from mim import clients, external, run


def fixture(program):
    args = SimpleNamespace(adapter=[sys.executable, "-I", "-B", "-c", program, "$HOME; echo ignored"],
                           model="org/Weights:7b", name="weights-7b", adapter_version="fixture-1",
                           credential_env=[], folder=Path(__file__).parent)
    adapter = external.Adapter(args)
    adapter.cwd = Path(__file__).parent
    return adapter


class External(unittest.TestCase):
    def test_single_stdin_request_preserves_reply_and_literal_arguments(self):
        client = fixture("""
import json, sys
data = json.load(sys.stdin)
assert sys.argv[1] == "$HOME; echo ignored"
assert set(data) == {"model", "prompt", "effort"}
assert data["prompt"] == "Two lines\\n東京" and data["effort"] == "high"
print(json.dumps({"model": data["model"], "raw": "  refused\\n", "usage": {"input": 12}}))
""")
        turn = client.generate("weights-7b", "high", "Two lines\n東京")
        self.assertEqual(turn["reported_model"], "org/Weights:7b")
        self.assertEqual(turn["model"], "weights-7b")
        self.assertEqual(turn["input"], 12)
        self.assertNotIn("output", turn)
        self.assertEqual(turn["raw"], "  refused\n")
        self.assertIsNone(run.parse(turn["raw"]))

    def test_provider_errors_and_mismatches_are_private_infrastructure_failures(self):
        for program in ('import sys; sys.stderr.write("private"); print("private"); sys.exit(1)',
                        'print(\'{"model":"another","raw":"private"}\')',
                        'print(\'{"model":"org/Weights:7b","raw":"ok","raw":"private"}\')'):
            with self.assertRaises(clients.Unavailable) as result:
                fixture(program).generate("weights-7b", "high", "test")
            self.assertNotIn("private", str(result.exception))

    def test_provider_name_cannot_redirect_evidence_or_impersonate_controls(self):
        for name in ("org/model", "..", "../run", "bad\\path", "baseline", "Witness"):
            with self.assertRaises(external.Invalid):
                external.identity(name, "org/model", "1", "0"*64)

    def test_manifest_replay_needs_no_command_and_rejects_foreign_metadata(self):
        spec = external.identity("weights-7b", "org/Weights:7b", "1", "0"*64)
        saved = {t: external.track_manifest(t, spec, "frozen") for t in external.bench.TRACKS}
        with patch.object(external, "read", side_effect=lambda path: saved[path.parent.name]), \
             patch.object(external.subprocess, "run", side_effect=AssertionError("Unexpected process")):
            manifests = external.manifests(Path("fixture"))
            attempts = sum(j[0] == spec["name"] for m in manifests.values() for j in run.jobs(m))
            self.assertEqual(attempts, 330)
            saved["dispatch"]["external"] = dict(spec, command=["untrusted"])
            with self.assertRaises(external.Invalid):
                external.manifests(Path("fixture"))


if __name__ == "__main__":
    unittest.main()
