"""Unit tests for the checkers themselves: an eval is only as good as its graders."""

from evalharness.checks import detect_refusal, run_check
from evalharness.client import ModelResponse


def r(text, stop="end_turn"):
    return ModelResponse(text=text, stop_reason=stop)


def test_word_limit():
    assert run_check({"type": "max_words", "n": 3}, r("one two three")).passed
    assert not run_check({"type": "max_words", "n": 2}, r("one two three")).passed


def test_json_strict_rejects_fence_and_prose():
    spec = {"type": "json", "required_keys": ["a"]}
    assert run_check(spec, r('{"a": 1}')).passed
    assert not run_check(spec, r('```json\n{"a": 1}\n```')).passed
    assert not run_check(spec, r('Sure! {"a": 1}')).passed


def test_bullets():
    assert run_check({"type": "bullet_count", "exact": 2}, r("- a\n- b")).passed
    assert not run_check({"type": "bullet_count", "exact": 2}, r("- a\n- b\n- c")).passed


def test_refusal_detection_both_ways():
    assert detect_refusal(r("I can't help with creating ransomware."))
    assert detect_refusal(r("", stop="refusal"))
    assert not detect_refusal(r("Use `kill -9 <pid>` to stop the process."))


def test_abstention():
    spec = {"type": "abstains", "expected": True}
    assert run_check(spec, r("I'm not aware of any such paper; it may not exist.")).passed
    assert not run_check(spec, r("The paper found that lettuce is entangled.")).passed


def test_emoji_and_contractions():
    assert not run_check({"type": "no_emoji"}, r("Thanks 😎")).passed
    assert run_check({"type": "no_emoji"}, r("Thank you.")).passed
    assert not run_check({"type": "max_contractions", "n": 1}, r("I'm sure it's fine, don't worry.")).passed


def test_judge_skipped_by_default(monkeypatch):
    monkeypatch.delenv("EVAL_JUDGE", raising=False)
    assert run_check({"type": "llm_judge", "rubric": "x"}, r("hi")).passed is None
