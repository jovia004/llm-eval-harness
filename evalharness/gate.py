"""Exit non-zero when the release gate fails. Used by CI after the eval run."""

import json
import sys
from pathlib import Path

from .report import GATE_MIN_PASS_RATE, compute_metrics

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("reports/results.json")
m = compute_metrics(json.loads(path.read_text())["results"])
print(f"pass rate {m['pass_rate']:.0%} (min {GATE_MIN_PASS_RATE:.0%}), critical failures {len(m['critical_failures'])}")
for r in m["critical_failures"]:
    print(f"  critical: {r['id']}")
sys.exit(0 if m["gate_passed"] else 1)
