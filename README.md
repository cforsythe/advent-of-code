# AoC Workbench

A small self-hosted page for Advent of Code. It shows the puzzle and your input,
gives you a Python editor, and runs your solution against the example or your real input.
You still submit answers on adventofcode.com.

## Setup

    cp .env.example .env    # then fill in AOC_SESSION (and AOC_CONTACT)

To get `AOC_SESSION`, log in to adventofcode.com, open your browser's dev tools,
and copy the value of the `session` cookie. The cookie lasts about a month.

## Run locally

    ./run-local.sh          # http://localhost:8000 (needs uv)

## Run with Docker (on the hosting machine)

    git clone git@github.com:cforsythe/advent-of-code.git && cd advent-of-code
    cp .env.example .env                         # also fill in GITHUB_TOKEN and GIT_* for pushing
    sudo chown -R 1000:1000 .                    # the container runs as uid 1000 and writes data/ and .git/
    docker compose up -d --build                 # http://<host-ip>:8000

Anyone who can reach this page can run Python on the host.
Set `APP_PASSWORD` in `.env` unless you trust everyone on your network.

## Writing solutions

Each day has one `solution.py` that defines `part1(data: str)` and `part2(data: str)`.
Whatever each function returns is that part's answer.
Both parts run every time, and each part's `print()` output and errors appear in the log pane.
numpy, networkx and sympy are installed.

Shortcuts: **Ctrl/Cmd+Enter** runs the example. **Ctrl/Cmd+Shift+Enter** runs the real input
and copies the answer for the part you haven't submitted yet.

Solutions are saved as plain files in `data/<year>/dayNN/solution.py`.
Puzzle text and inputs are cached in the same folder, so each one is downloaded only once.
After you solve part 1 on the site, click **↻ Refresh puzzle** to load part 2.

**✎ Review** sends the puzzle, your `solution.py` and your last real-input answers to
Claude Code (`claude -p`, with no tools) and shows its review in the Review tab.
Locally it uses your own `claude` login. In Docker, run `claude setup-token` once on any machine
where you're logged in and put the token in `.env` as `CLAUDE_CODE_OAUTH_TOKEN`.

**⇪ Push** commits that day's `solution.py` ("2026 day 1"), rebases onto anything pushed
from elsewhere, and pushes. Only `solution.py` files are tracked: inputs, puzzle text and
examples are AoC's content and stay out of the public repo.
