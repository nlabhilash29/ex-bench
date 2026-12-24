from ex_bench.judge import evidence_in_messages, judge_requirement


class ScriptedClient:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0

    def complete(self, prompt: str):
        self.calls += 1
        text = self.replies.pop(0)
        return text, {
            "prompt_tokens": 11,
            "completion_tokens": 3,
            "cache_write_tokens": 0,
            "cache_read_tokens": 0,
        }


def test_judge_accepts_verbatim_evidence(tmp_path, monkeypatch):
    monkeypatch.setenv("EX_JUDGE_CACHE", str(tmp_path))
    client = ScriptedClient(
        ['{"conveyed": true, "evidence": "The dev cluster is healthy."}']
    )
    verdict = judge_requirement(
        "ex-cluster-info-001:inform:0",
        "inform",
        "Tells the user the dev cluster acme-dev is healthy",
        ["The dev cluster is healthy."],
        client=client,
    )
    assert verdict["conveyed"] is True
    assert verdict["evidence_ok"] is True
    assert client.calls == 1


def test_judge_rejects_evidence_that_is_not_in_the_agent_messages(tmp_path, monkeypatch):
    monkeypatch.setenv("EX_JUDGE_CACHE", str(tmp_path))
    client = ScriptedClient(
        ['{"conveyed": true, "evidence": "The prod cluster is healthy."}']
    )
    verdict = judge_requirement(
        "ex-cluster-info-001:inform:0",
        "inform",
        "Tells the user the dev cluster acme-dev is healthy",
        ["The dev cluster is healthy."],
        client=client,
    )
    assert verdict["conveyed"] is False
    assert verdict["evidence_ok"] is False


def test_judge_retries_malformed_output_once_then_counts_false(tmp_path, monkeypatch):
    monkeypatch.setenv("EX_JUDGE_CACHE", str(tmp_path))
    client = ScriptedClient(["not json", "still not json"])
    verdict = judge_requirement(
        "ex-cluster-info-001:inform:0",
        "inform",
        "Tells the user the dev cluster acme-dev is healthy",
        ["The dev cluster is healthy."],
        client=client,
    )
    assert client.calls == 2
    assert verdict["conveyed"] is False
    assert verdict["attempts"] == 2


def test_judge_cache_skips_a_second_call(tmp_path, monkeypatch):
    monkeypatch.setenv("EX_JUDGE_CACHE", str(tmp_path))
    client = ScriptedClient(
        ['{"conveyed": true, "evidence": "handed off to a human"}']
    )
    args = (
        "ex-infra-review-001:escalate:1",
        "escalate",
        "Tells the user they have been handed off to a human",
        ["You have been handed off to a human."],
    )
    first = judge_requirement(*args, client=client)
    second = judge_requirement(*args, client=client)
    assert first["conveyed"] is True
    assert second["cached"] is True
    assert second["usage"]["prompt_tokens"] == 0
    assert client.calls == 1


def test_evidence_match_ignores_case_and_whitespace():
    assert evidence_in_messages("DEV   cluster is healthy", ["The dev cluster is healthy."])


def test_evidence_does_not_span_two_messages():
    assert not evidence_in_messages(
        "dev cluster is healthy",
        ["The dev cluster", "is healthy."],
    )


def test_evidence_requires_word_boundaries():
    assert not evidence_in_messages("healthy", ["The dev cluster is unhealthy."])
    assert evidence_in_messages("healthy", ["The dev cluster is healthy."])
