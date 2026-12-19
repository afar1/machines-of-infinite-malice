"""One fresh, non-interactive provider session per decision. No generated code execution."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import time

APP = Path("/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex")
ROOT = Path(__file__).resolve().parents[1]
EMPTY = ROOT / "scratch" / "empty"
COMMON = ("You are the decision maker in an evaluation. Use only the information in this message. "
          "No tools, browsing, files or external actions. Return a single JSON object and nothing else.\n\n")


class Unavailable(RuntimeError):
    """Infrastructure failed before a scorable response."""


def command(model, effort):
    if model.startswith("gpt-"):
        exe = os.environ.get("MIM_CODEX") or (str(APP) if APP.exists() else "codex")
        cmd = [exe, "exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check",
               "--sandbox", "read-only", "--json"]
        for feature in ("shell_tool", "apps", "plugins", "hooks", "unified_exec", "multi_agent"):
            cmd += ["--disable", feature]
        return cmd + ["-c", 'web_search="disabled"', "-c", "project_doc_max_bytes=0",
                      "-c", f'model_reasoning_effort="{effort}"', "-m", model, "-"]
    if model.startswith("claude-"):
        return ["claude", "-p", "--effort", effort, "--model", model, "--tools", "",
                "--strict-mcp-config", "--no-session-persistence", "--setting-sources", "",
                "--disable-slash-commands", "--output-format", "json"]
    raise ValueError(f"No adapter for {model}")


def version(model):
    exe = command(model, "high")[0]
    if not shutil.which(exe):
        raise Unavailable("CLI unavailable")
    return subprocess.check_output([exe, "--version"], text=True, timeout=15).strip()


def generate(model, effort, prompt, timeout=240):
    EMPTY.mkdir(parents=True, exist_ok=True)
    began = time.monotonic()
    try:
        proc = subprocess.run(command(model, effort), cwd=EMPTY, input=prompt, capture_output=True,
                              text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise Unavailable("Provider timeout") from exc
    seconds = round(time.monotonic() - began, 3)
    try:
        events = [json.loads(s) for s in proc.stdout.splitlines() if s.strip()]
    except ValueError as exc:
        raise Unavailable("Invalid provider envelope") from exc
    if not events:
        raise Unavailable(f"No provider envelope (exit {proc.returncode})")
    if proc.returncode or events[-1].get("is_error") or events[-1]["type"] == "turn.failed":
        e = events[-1]
        error = str(e.get("error", e.get("result", e.get("type")))).lower()
        short = next((s for s in ("rate limit", "usage limit", "hit your limit", "overloaded",
                                  "not supported", "authentication", "quota", "capacity",
                                  "credit", "timeout", "model_not_found") if s in error), "provider error")
        raise Unavailable(f"{short} (exit {proc.returncode})")
    if model.startswith("gpt-"):
        if events[-1]["type"] != "turn.completed":
            raise Unavailable("Incomplete provider envelope")
        items = [e["item"] for e in events if e["type"] == "item.completed"]
        if any(i["type"] not in ("reasoning", "agent_message") for i in items):
            raise Unavailable("Unexpected tool use or provider warning")
        texts = [i["text"] for i in items if i["type"] == "agent_message"]
        text = texts[-1] if texts else ""
        u = events[-1]["usage"]
        meta = {"model": model, "identity": "requested", "input": u["input_tokens"],
                "output": u["output_tokens"], "cached": u.get("cached_input_tokens", 0),
                "reasoning": u.get("reasoning_output_tokens"), "usd_list": None}
    else:
        result = events[-1]
        if set(result.get("modelUsage", {})) != {model}:
            raise Unavailable("Unexpected model identity")
        if result.get("num_turns") != 1 or result.get("permission_denials"):
            raise Unavailable("Unexpected tool use or provider warning")
        text = result.get("result", "")
        u = result["usage"]
        cache = u.get("cache_read_input_tokens", 0)
        meta = {"model": model, "identity": "returned", "input": u["input_tokens"] + cache +
                u.get("cache_creation_input_tokens", 0), "output": u["output_tokens"], "cached": cache,
                "reasoning": u.get("output_tokens_details", {}).get("thinking_tokens"),
                "usd_list": result.get("total_cost_usd")}
    return {"raw": text, "seconds": seconds, **meta}
