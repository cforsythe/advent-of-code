"""Runs part1(data) and part2(data) from a solution file.

Usage: runner.py <solution.py> <input.txt> <result.json>
Results are written after each part, so a timeout in part 2 still reports part 1.
"""

import contextlib
import importlib.util
import io
import json
import sys
import time
import traceback

sys.dont_write_bytecode = True
MAX_OUTPUT = 100_000

solution_path, input_path, result_path = sys.argv[1:4]

with open(input_path) as f:
    data = f.read()

spec = importlib.util.spec_from_file_location("solution", solution_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

results = {}
for part in (1, 2):
    fn = getattr(module, f"part{part}", None)
    if fn is None:
        results[part] = {"result": None, "error": f"No part{part}(data) function defined\n"}
        continue
    out = io.StringIO()
    start = time.perf_counter()
    try:
        with contextlib.redirect_stdout(out):
            value = fn(data)
        res = {"result": None if value is None else str(value)}
    except Exception as e:
        # Skip this runner's own frame so the traceback starts in the solution.
        res = {"result": None, "error": "".join(traceback.format_exception(type(e), e, e.__traceback__.tb_next))}
    res["elapsed"] = time.perf_counter() - start
    res["stdout"] = out.getvalue()[-MAX_OUTPUT:]
    results[part] = res
    with open(result_path, "w") as f:
        json.dump(results, f)
