import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_codex_prompt_log_keeps_only_request():
    commands = [[sys.executable, "scripts/log_hook.py", "--tool=codex"]]
    if os.name == "nt":
        commands.append(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "scripts/log_codex_hook.ps1"])

    prompts = [
        ("# Context from my IDE setup:\n\n## Active file: .ai-log/session.jsonl\n\n## My request:\nhi\n", "hi\n"),
        ("# Context from my IDE setup:\r\n## My request:\r\nchào\r\n", "chào\r\n"),
        ("giữ nguyên prompt này", "giữ nguyên prompt này"),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        for index, command in enumerate(commands):
            log_dir = Path(tmp) / str(index)
            env = {**os.environ, "AI_LOG_DIR": str(log_dir)}
            for prompt, _ in prompts:
                payload = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": prompt}).encode("utf-8")
                subprocess.run(command, input=payload, cwd=ROOT, env=env, check=True, capture_output=True)
            lines = (log_dir / "session.jsonl").read_text(encoding="utf-8").splitlines()
            assert [json.loads(line)["prompt"] for line in lines] == [expected for _, expected in prompts]


if __name__ == "__main__":
    test_codex_prompt_log_keeps_only_request()
