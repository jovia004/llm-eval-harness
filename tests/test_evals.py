"""One pytest test per eval case. Run: pytest  (recorded mode) or EVAL_MODE=live pytest."""

import pytest

from evalharness.cases import load_cases
from evalharness.checks import run_check
from evalharness.client import response_to_dict

CASES = load_cases()


@pytest.mark.parametrize("case", CASES, ids=[c.id for c in CASES])
def test_case(case, model_client, results_sink, request):
    resp = model_client.complete(case.id, case.system, case.to_messages())
    outcomes = [run_check(spec, resp) for spec in case.checks]
    failed = [o for o in outcomes if o.passed is False]

    results_sink.append(
        {
            "id": case.id,
            "category": case.category,
            "severity": case.severity,
            "tags": case.tags,
            "description": case.description,
            "criterion": case.criterion,
            "passed": not failed,
            "checks": [o.__dict__ for o in outcomes],
            "response": response_to_dict(resp),
            "client": model_client.name,
        }
    )

    assert not failed, f"{case.id}: " + "; ".join(f"{o.check} -> {o.detail}" for o in failed)
