import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# Must be set before app.main is imported: DATA_DIR is read at import time.
os.environ["AOC_DATA_DIR"] = tempfile.mkdtemp(prefix="aoc-test-data-")
os.environ.pop("APP_PASSWORD", None)
