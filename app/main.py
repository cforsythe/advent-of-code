"""AoC Workbench: fetch Advent of Code puzzles/inputs, edit and run Python solutions."""

import asyncio
import base64
import html
import json
import os
import re
import secrets
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from app.review import ReviewError, build_prompt, run_claude

DATA_DIR = Path(os.environ.get("AOC_DATA_DIR", "/data"))
SESSION = os.environ.get("AOC_SESSION", "").strip()
CONTACT = os.environ.get("AOC_CONTACT", "").strip()
PASSWORD = os.environ.get("APP_PASSWORD", "")
RUN_TIMEOUT = float(os.environ.get("RUN_TIMEOUT", "60"))
REVIEW_TIMEOUT = float(os.environ.get("REVIEW_TIMEOUT", "180"))
MAX_OUTPUT = 100_000
BASE = "https://adventofcode.com"
USER_AGENT = f"aoc-workbench (self-hosted personal tool; contact: {CONTACT or 'unset'})"
APP_DIR = Path(__file__).parent
CALENDAR_TTL = 600  # seconds between calendar refetches
PUZZLE_TTL = 300  # min seconds between automatic puzzle refetches when a part is missing

TEMPLATE = '''def parse(data: str):
    return data.strip().splitlines()


def part1(data: str):
    lines = parse(data)

    return None


def part2(data: str):
    lines = parse(data)

    return None
'''

app = FastAPI(title="AoC Workbench")
_fetch_lock = asyncio.Lock()


# ---------- auth ----------

@app.middleware("http")
async def basic_auth(request: Request, call_next):
    if PASSWORD:
        header = request.headers.get("authorization", "")
        ok = False
        if header.startswith("Basic "):
            try:
                _, _, pw = base64.b64decode(header[6:]).decode().partition(":")
                ok = secrets.compare_digest(pw, PASSWORD)
            except Exception:
                ok = False
        if not ok:
            return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="aoc"'})
    return await call_next(request)


# ---------- helpers ----------

def unlock_time(year: int, day: int) -> datetime:
    # Puzzles unlock at midnight US Eastern (UTC-5) on Dec <day>.
    return datetime(year, 12, day, 5, tzinfo=timezone.utc)


def check_day(year: int, day: int) -> Path:
    if not (2015 <= year <= 2100 and 1 <= day <= 25):
        raise HTTPException(404, "No such day")
    if datetime.now(timezone.utc) < unlock_time(year, day):
        raise HTTPException(403, "This day hasn't unlocked yet")
    path = DATA_DIR / str(year) / f"day{day:02d}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2))


async def aoc_get(path: str) -> str:
    if not SESSION:
        raise HTTPException(500, "AOC_SESSION is not set")
    async with _fetch_lock:  # never hit the site concurrently
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(
                BASE + path,
                cookies={"session": SESSION},
                headers={"User-Agent": USER_AGENT},
            )
    if resp.status_code == 400 or "/auth/login" in str(resp.url):
        raise HTTPException(502, "adventofcode.com rejected the session cookie; it may have expired")
    if resp.status_code == 404:
        raise HTTPException(404, "adventofcode.com says this page doesn't exist (yet)")
    if resp.status_code != 200:
        raise HTTPException(502, f"adventofcode.com returned {resp.status_code}")
    return resp.text


def parse_puzzle(page: str) -> dict:
    articles = re.findall(r'<article class="day-desc">(.*?)</article>', page, re.S)
    articles = [re.sub(r'href="/', f'href="{BASE}/', a) for a in articles]
    answers = re.findall(r"Your puzzle answer was <code>(.*?)</code>", page)
    title_match = re.search(r"<h2>--- Day \d+: (.*?) ---</h2>", page)
    return {
        "title": html.unescape(title_match.group(1)) if title_match else "",
        "articles": articles,
        "answers": [html.unescape(a) for a in answers],
        "fetched_at": time.time(),
    }


def extract_example(article: str) -> str:
    # The first <pre><code> block after "example" is almost always the sample input.
    idx = article.lower().find("example")
    match = re.search(r"<pre><code>(.*?)</code></pre>", article[max(idx, 0):], re.S)
    if not match:
        match = re.search(r"<pre><code>(.*?)</code></pre>", article, re.S)
    if not match:
        return ""
    return html.unescape(re.sub(r"<[^>]+>", "", match.group(1)))


async def get_puzzle(day_dir: Path, year: int, day: int, force: bool = False) -> dict:
    cache = day_dir / "puzzle.json"
    puzzle = read_json(cache, None)
    stale = puzzle is not None and len(puzzle["articles"]) < 2 and time.time() - puzzle["fetched_at"] > PUZZLE_TTL
    if puzzle is None or stale or force:
        puzzle = parse_puzzle(await aoc_get(f"/{year}/day/{day}"))
        write_json(cache, puzzle)
    return puzzle


async def ensure_input(day_dir: Path, year: int, day: int) -> Path:
    path = day_dir / "input.txt"
    if not path.exists():
        path.write_text(await aoc_get(f"/{year}/day/{day}/input"))
    return path


def solution_state(day_dir: Path, puzzle: dict) -> dict:
    code_path = day_dir / "solution.py"
    example_path = day_dir / "example.txt"
    meta = read_json(day_dir / "meta.json", {})
    if not code_path.exists():
        code_path.write_text(TEMPLATE)
    if not example_path.exists() and puzzle["articles"]:
        example_path.write_text(extract_example(puzzle["articles"][0]))
    return {
        "code": code_path.read_text(),
        "example": example_path.read_text() if example_path.exists() else "",
        "expected1": meta.get("expected1", ""),
        "expected2": meta.get("expected2", ""),
    }


# ---------- API ----------

@app.get("/api/years")
def years():
    now = datetime.now(timezone.utc)
    latest = now.year if now.month == 12 else now.year - 1
    return {"years": list(range(latest, 2014, -1)), "contact_set": bool(CONTACT), "session_set": bool(SESSION)}


@app.get("/api/calendar/{year}")
async def calendar(year: int):
    cache = DATA_DIR / str(year) / "calendar.json"
    cal = read_json(cache, None)
    if cal is None or time.time() - cal["fetched_at"] > CALENDAR_TTL:
        page = await aoc_get(f"/{year}")
        days = sorted({int(d) for d in re.findall(rf'href="/{year}/day/(\d+)"', page)})
        # Star counts come from each calendar link's aria-label ("two stars") or class ("calendar-verycomplete").
        stars = {}
        for tag in re.findall(rf'<a[^>]*href="/{year}/day/\d+"[^>]*>', page):
            d = int(re.search(r"/day/(\d+)", tag).group(1))
            if "two stars" in tag or "verycomplete" in tag:
                stars[d] = 2
            elif "one star" in tag or "complete" in tag:
                stars[d] = max(stars.get(d, 0), 1)
            else:
                stars.setdefault(d, 0)
        cal = {"days": days, "stars": stars, "fetched_at": time.time()}
        write_json(cache, cal)
    titles = {}
    for d in cal["days"]:
        p = read_json(DATA_DIR / str(year) / f"day{d:02d}" / "puzzle.json", None)
        if p:
            titles[d] = p["title"]
    return {
        "days": [
            {"day": d, "title": titles.get(d, ""), "stars": cal["stars"].get(str(d), 0)}
            for d in cal["days"]
        ]
    }


@app.get("/api/day/{year}/{day}")
async def get_day(year: int, day: int):
    day_dir = check_day(year, day)
    puzzle = await get_puzzle(day_dir, year, day)
    await ensure_input(day_dir, year, day)
    return {
        "title": puzzle["title"],
        "articles": puzzle["articles"],
        "answers": puzzle["answers"],
        "url": f"{BASE}/{year}/day/{day}",
        **solution_state(day_dir, puzzle),
    }


@app.post("/api/day/{year}/{day}/refresh")
async def refresh_day(year: int, day: int):
    day_dir = check_day(year, day)
    puzzle = read_json(day_dir / "puzzle.json", None)
    if puzzle and time.time() - puzzle["fetched_at"] < 10:
        raise HTTPException(429, "Just refreshed; wait a few seconds")
    await get_puzzle(day_dir, year, day, force=True)
    return await get_day(year, day)


class SolutionBody(BaseModel):
    code: str
    example: str = ""
    expected1: str = ""
    expected2: str = ""


class RunBody(SolutionBody):
    target: str = "example"  # "example" or "input"


def save_solution(day_dir: Path, body: SolutionBody) -> None:
    (day_dir / "solution.py").write_text(body.code)
    (day_dir / "example.txt").write_text(body.example)
    meta = read_json(day_dir / "meta.json", {})
    meta.update(expected1=body.expected1, expected2=body.expected2)
    write_json(day_dir / "meta.json", meta)


@app.put("/api/day/{year}/{day}")
def put_solution(year: int, day: int, body: SolutionBody):
    save_solution(check_day(year, day), body)
    return {"ok": True}


@app.post("/api/day/{year}/{day}/run")
async def run_solution(year: int, day: int, body: RunBody):
    day_dir = check_day(year, day)
    save_solution(day_dir, body)

    with tempfile.TemporaryDirectory() as tmp:
        if body.target == "input":
            input_path = await ensure_input(day_dir, year, day)
        else:
            input_path = Path(tmp) / "example.txt"
            input_path.write_text(body.example)
        result_path = Path(tmp) / "result.json"
        proc = await asyncio.create_subprocess_exec(
            sys.executable, str(APP_DIR / "runner.py"),
            str(day_dir / "solution.py"), str(input_path), str(result_path),
            cwd=day_dir,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        timed_out = False
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), RUN_TIMEOUT)
        except asyncio.TimeoutError:
            proc.kill()
            stdout, stderr = await proc.communicate()
            timed_out = True
        result = read_json(result_path, {})

    parts = {}
    for part, expected in ((1, body.expected1.strip()), (2, body.expected2.strip())):
        res = result.get(str(part))
        if res is None:
            continue
        answer = res.get("result")
        res["match"] = (answer == expected) if body.target == "example" and expected and answer is not None else None
        parts[part] = res
    return {
        "parts": parts,
        # Output from module level / crashes outside part1/part2.
        "stdout": stdout.decode(errors="replace")[-MAX_OUTPUT:],
        "stderr": stderr.decode(errors="replace")[-MAX_OUTPUT:],
        "timed_out": timed_out,
        "timeout": RUN_TIMEOUT,
    }


async def git(*args: str, repo: Path, env: dict | None = None) -> str:
    # safe.directory: in Docker the mounted repo is owned by a different uid than the container user.
    proc = await asyncio.create_subprocess_exec(
        "git", "-c", "safe.directory=*", *args, cwd=repo,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        env={**os.environ, **(env or {})},
    )
    out, _ = await asyncio.wait_for(proc.communicate(), 60)
    text = out.decode(errors="replace").strip()
    if proc.returncode != 0:
        raise HTTPException(500, f"git failed: {text}")
    return text


async def git_remote(repo: Path) -> tuple[list[str], str, dict]:
    """Returns (config args, remote, env) for pull/push.

    With GITHUB_TOKEN set (Docker), talk to GitHub over HTTPS using the token;
    otherwise use origin with the host's own git credentials.
    """
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        return [], "origin", {}
    origin = await git("remote", "get-url", "origin", repo=repo)
    match = re.search(r"github\.com[:/](.+?)(?:\.git)?$", origin)
    if not match:
        raise HTTPException(500, f"origin isn't a GitHub remote: {origin}")
    helper = '!f() { echo username=x-access-token; echo "password=$GITHUB_TOKEN"; }; f'
    config = ["-c", "credential.helper=", "-c", f"credential.helper={helper}"]
    return config, f"https://github.com/{match.group(1)}.git", {"GITHUB_TOKEN": token}


class ReviewBody(SolutionBody):
    results: dict = {}  # last run's {"1": {"result", "elapsed"}, ...}, if any


@app.post("/api/day/{year}/{day}/review")
async def review_solution(year: int, day: int, body: ReviewBody):
    day_dir = check_day(year, day)
    save_solution(day_dir, body)
    puzzle = await get_puzzle(day_dir, year, day)
    try:
        review = await run_claude(build_prompt(puzzle, body.code, body.results), REVIEW_TIMEOUT)
    except ReviewError as e:
        raise HTTPException(502, str(e))
    return {"review": review}


@app.post("/api/day/{year}/{day}/push")
async def push_solution(year: int, day: int, body: SolutionBody):
    day_dir = check_day(year, day)
    save_solution(day_dir, body)
    try:
        repo = Path(await git("rev-parse", "--show-toplevel", repo=day_dir))
    except HTTPException:
        raise HTTPException(500, "The data folder isn't inside a git repository")

    await git("add", str(day_dir / "solution.py"), repo=repo)
    committed = False
    if await git("diff", "--cached", "--name-only", repo=repo):
        await git("commit", "-m", f"{year} day {day}", repo=repo)
        committed = True

    # Rebase onto anything pushed from another machine first, so the push isn't rejected.
    config, remote, env = await git_remote(repo)
    branch = await git("rev-parse", "--abbrev-ref", "HEAD", repo=repo)
    await git(*config, "pull", "--rebase", "--autostash", remote, branch, repo=repo, env=env)
    await git(*config, "push", remote, f"HEAD:{branch}", repo=repo, env=env)
    return {"committed": committed, "message": f"Pushed {year} day {day}" if committed else "No changes; pushed any earlier commits"}


@app.get("/")
def index():
    return FileResponse(APP_DIR / "static" / "index.html")
