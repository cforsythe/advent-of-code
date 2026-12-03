import json
import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import review
from app.main import DATA_DIR, app


def fake_claude(tmp_path: Path, monkeypatch, body: str) -> Path:
    """Install a fake `claude` executable whose shell body is `body`."""
    script = tmp_path / "claude"
    script.write_text("#!/bin/sh\n" + body)
    script.chmod(0o755)
    monkeypatch.setattr(review, "CLAUDE_BIN", str(script))
    return script


def test_build_prompt_includes_puzzle_code_and_results():
    prompt = review.build_prompt(
        {"title": "Trebuchet", "articles": ["<p>Find <em>calibration</em></p>"]},
        "def part1(d): return 1",
        {"1": {"result": "142", "elapsed": 0.01}},
    )
    assert "Trebuchet" in prompt
    assert "Find calibration" in prompt
    assert "def part1(d): return 1" in prompt
    assert "142" in prompt


def test_build_prompt_without_results():
    prompt = review.build_prompt({"title": "T", "articles": []}, "x = 1", {})
    assert "x = 1" in prompt
    assert "Answers" not in prompt


async def test_run_claude_returns_stdout(tmp_path, monkeypatch):
    log = tmp_path / "log"
    fake_claude(tmp_path, monkeypatch, f'printf "%s|" "$@" > {log}\ncat >> {log}\nprintf "## Review\\nok\\n"\n')
    out = await review.run_claude("PROMPT-MARKER", 5)
    assert out == "## Review\nok"
    args, _, stdin = log.read_text().rpartition("|")
    assert args.split("|") == ["-p", "--safe-mode", "--tools", "", "--no-session-persistence"]
    assert stdin == "PROMPT-MARKER"


async def test_run_claude_runs_in_empty_dir(tmp_path, monkeypatch):
    # No CLAUDE.md/AGENTS.md or repo around the CLI: it gets only the prompt.
    log = tmp_path / "log"
    fake_claude(tmp_path, monkeypatch, f'cat > /dev/null\n{{ pwd; ls -A; }} > {log}\necho ok\n')
    await review.run_claude("p", 5)
    cwd, *entries = log.read_text().splitlines()
    assert entries == []
    assert Path(cwd).resolve() != Path.cwd().resolve()


async def test_run_claude_nonzero_exit(tmp_path, monkeypatch):
    fake_claude(tmp_path, monkeypatch, 'echo "Invalid API key · Please run /login" >&2\nexit 1\n')
    with pytest.raises(review.ReviewError, match="Please run /login"):
        await review.run_claude("p", 5)


async def test_run_claude_missing_binary(monkeypatch):
    monkeypatch.setattr(review, "CLAUDE_BIN", "/nonexistent/claude")
    with pytest.raises(review.ReviewError, match="Claude Code CLI not found"):
        await review.run_claude("p", 5)


async def test_run_claude_timeout(tmp_path, monkeypatch):
    fake_claude(tmp_path, monkeypatch, "exec sleep 5\n")
    start = time.monotonic()
    with pytest.raises(review.ReviewError, match=r"timed out after 0\.5"):
        await review.run_claude("p", 0.5)
    assert time.monotonic() - start < 2


def write_puzzle():
    day_dir = DATA_DIR / "2026" / "day01"
    day_dir.mkdir(parents=True, exist_ok=True)
    (day_dir / "puzzle.json").write_text(json.dumps(
        {"title": "T", "articles": ["<p>a</p>", "<p>b</p>"], "answers": [], "fetched_at": time.time()}
    ))
    return day_dir


def test_review_endpoint(tmp_path, monkeypatch):
    day_dir = write_puzzle()
    fake_claude(tmp_path, monkeypatch, "cat > /dev/null\necho 'looks good'\n")
    resp = TestClient(app).post("/api/day/2026/1/review", json={"code": "x = 1", "results": {}})
    assert resp.status_code == 200
    assert resp.json() == {"review": "looks good"}
    assert (day_dir / "solution.py").read_text() == "x = 1"


def test_review_endpoint_error(tmp_path, monkeypatch):
    write_puzzle()
    fake_claude(tmp_path, monkeypatch, "echo 'token expired' >&2\nexit 1\n")
    resp = TestClient(app).post("/api/day/2026/1/review", json={"code": "x = 1"})
    assert resp.status_code == 502
    assert "token expired" in resp.json()["detail"]
