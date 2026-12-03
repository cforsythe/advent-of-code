"""Ask Claude Code (`claude -p`) to review a finished solution."""

import asyncio
import html
import os
import re
import tempfile

CLAUDE_BIN = os.environ.get("CLAUDE_BIN", "claude")
MAX_ERROR = 2000

INSTRUCTIONS = """\
I've already solved this Advent of Code puzzle. Review my Python solution below.
Cover, briefly: correctness edge cases it might miss, clarity, time/space complexity,
and more idiomatic Python. Be concise and reply in markdown. Don't rewrite the whole
solution; show short snippets only where they help."""


class ReviewError(Exception):
    """A failure whose message is shown to the user as-is."""


def _text(article: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", article)).strip()


def build_prompt(puzzle: dict, code: str, results: dict) -> str:
    parts = [INSTRUCTIONS, f"# Puzzle: {puzzle.get('title', '')}"]
    parts += [_text(a) for a in puzzle.get("articles", [])]
    parts.append(f"# solution.py\n```python\n{code}\n```")
    answers = []
    for part in ("1", "2"):
        res = results.get(part) or {}
        if res.get("result") is not None:
            elapsed = res.get("elapsed")
            timing = f" ({elapsed:.3f}s)" if isinstance(elapsed, (int, float)) else ""
            answers.append(f"- Part {part}: {res['result']}{timing}")
    if answers:
        parts.append("# Answers from my last run\n" + "\n".join(answers))
    return "\n\n".join(parts)


async def run_claude(prompt: str, timeout: float) -> str:
    # --safe-mode: no CLAUDE.md, plugins, hooks or MCP servers from the host's setup.
    # An empty cwd keeps any project files nearby out of the context too.
    with tempfile.TemporaryDirectory(prefix="aoc-review-") as cwd:
        return await _run(prompt, timeout, cwd)


async def _run(prompt: str, timeout: float, cwd: str) -> str:
    try:
        proc = await asyncio.create_subprocess_exec(
            CLAUDE_BIN, "-p", "--safe-mode", "--tools", "", "--no-session-persistence",
            cwd=cwd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError:
        raise ReviewError("Claude Code CLI not found on the server") from None
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(prompt.encode()), timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise ReviewError(f"Review timed out after {timeout:g}s") from None
    out = stdout.decode(errors="replace").strip()
    if proc.returncode != 0:
        msg = stderr.decode(errors="replace").strip() or out or f"exit code {proc.returncode}"
        raise ReviewError(f"Claude failed: {msg[-MAX_ERROR:]}")
    if not out:
        raise ReviewError("Claude returned an empty review")
    return out
