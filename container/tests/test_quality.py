"""Golden-prompt checks — degenerate output must fail, good output must pass."""

import pytest
from backend import measure, quality


def _case(**kw):
    return {"id": "t", "prompt": "p", **kw}


def test_good_response_passes():
    result = quality.check_response(
        _case(min_words=3, must_match=[r"def\s+foo"]), "def foo(): pass"
    )
    assert result["passed"]
    assert result["failures"] == []


def test_short_output_fails():
    result = quality.check_response(_case(min_words=150), "too short")
    assert not result["passed"]
    assert "expected at least 150" in result["failures"][0]


def test_short_output_says_when_it_was_truncated():
    result = quality.check_response(
        _case(min_words=150), "", "length", reasoning_chars=2356
    )
    assert not result["passed"]
    assert "truncated at max_tokens" in result["failures"][0]
    assert "2356 chars of reasoning" in result["failures"][0]


def test_missing_pattern_fails():
    result = quality.check_response(
        _case(must_match=[r"ZEPHYR-4417"]), "I don't recall the token."
    )
    assert not result["passed"]
    assert "missing expected pattern" in result["failures"][0]


def test_forbidden_pattern_fails():
    result = quality.check_response(
        _case(must_not_match=[r"as an AI"]), "As an AI, I cannot."
    )
    assert not result["passed"]


def test_repetition_loop_is_caught():
    text = "\n".join(["The answer is definitely this one."] * 20)
    result = quality.check_response(_case(min_words=1), text)
    assert not result["passed"]
    assert "degenerate repetition" in result["failures"][0]


def test_varied_output_is_not_flagged_as_repetitive():
    text = "\n".join(
        f"Line number {i} says something different entirely." for i in range(20)
    )
    assert quality.repetition_ratio(text) < quality.MAX_REPETITION_RATIO
    assert quality.check_response(_case(min_words=1), text)["passed"]


def test_short_output_never_counts_as_repetitive():
    assert quality.repetition_ratio("one line only, quite long though") == 0.0


def test_default_cases_are_wellformed():
    for case in quality.DEFAULT_CASES:
        assert case["id"] and case["prompt"]
        assert isinstance(case.get("min_words", 0), int)


@pytest.fixture
def stub_chat(monkeypatch):
    replies: dict[str, str] = {}

    def fake(_port, _model, prompt, _system, _max_tokens, _timeout):
        return {"text": replies.get(prompt, ""), "decode_tps": 10.0}

    monkeypatch.setattr(measure, "chat_once", fake)
    return replies


def test_run_quality_reports_pass_rate(stub_chat):
    cases = [
        _case(id="a", prompt="a?", min_words=1, must_match=["yes"]),
        _case(id="b", prompt="b?", min_words=1, must_match=["no"]),
    ]
    stub_chat["a?"] = "yes indeed"
    stub_chat["b?"] = "maybe"
    report = quality.run_quality(8081, "m", cases=cases)
    assert report["passed"] == 1
    assert report["total"] == 2
    assert report["pass_rate"] == 0.5


def test_request_failure_counts_as_a_failed_case(monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("connection refused")

    monkeypatch.setattr(measure, "chat_once", boom)
    report = quality.run_quality(8081, "m", cases=[_case(min_words=1)])
    assert report["pass_rate"] == 0.0
    assert "connection refused" in report["cases"][0]["failures"][0]


def test_judge_score_parsed_and_averaged(stub_chat, monkeypatch):
    monkeypatch.setattr(quality, "judge_response", lambda *_a, **_k: 4)
    stub_chat["a?"] = "an answer"
    report = quality.run_quality(
        8081,
        "m",
        cases=[_case(prompt="a?", min_words=1)],
        judge_url="http://j/v1",
        judge_model="j",
    )
    assert report["judge_mean"] == 4.0


def test_unreachable_judge_does_not_fail_the_run(stub_chat, monkeypatch):
    monkeypatch.setattr(quality, "judge_response", lambda *_a, **_k: None)
    stub_chat["a?"] = "an answer"
    report = quality.run_quality(
        8081,
        "m",
        cases=[_case(prompt="a?", min_words=1)],
        judge_url="http://j/v1",
        judge_model="j",
    )
    assert report["judge_mean"] is None
    assert report["pass_rate"] == 1.0
