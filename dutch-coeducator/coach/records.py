"""Reuse the existing file-based student storage contract."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / ".github" / "skills" / "dutch-teacher" / "scripts" / "student_records.py"
spec = importlib.util.spec_from_file_location("dutch_student_records", HELPER)
if spec is None or spec.loader is None:
    raise RuntimeError("The student storage helper is unavailable.")
storage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(storage)
