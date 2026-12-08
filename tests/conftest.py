import json
import os
import time
from pathlib import Path

import pytest

from evalharness.client import build_client

RESULTS: list[dict] = []
REPORT_DIR = Path(os.getenv("EVAL_REPORT_DIR", Path(__file__).resolve().parent.parent / "reports"))


@pytest.fixture(scope="session")
def model_client():
    return build_client()


@pytest.fixture(scope="session")
def results_sink():
    return RESULTS


def pytest_sessionfinish(session, exitstatus):
    if not RESULTS:
        return
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "run_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mode": os.getenv("EVAL_MODE", "recorded"),
        "client": RESULTS[0]["client"],
        "results": sorted(RESULTS, key=lambda r: r["id"]),
    }
    (REPORT_DIR / "results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    from evalharness.report import write_reports

    paths = write_reports(payload, REPORT_DIR)
    print("\n\nEval report written to:", ", ".join(str(p) for p in paths))
