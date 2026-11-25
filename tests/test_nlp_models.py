import io
import json
from email.message import Message
from hashlib import sha256
from urllib.error import HTTPError, URLError

import pytest

from gitskills_quality import nlp_models

RUBRICS = {"clarity": ("Unclear.", "Somewhat clear.", "Clear.")}


def _response(answer="B", *, model=nlp_models.JEV_MODEL, tokens=63):
    return {
        "model": model,
        "usage": {"input_tokens": tokens},
        "answers": {"clarity": {"type": "choice", "choice": answer}},
    }


def _http_error(code, retry_after=None):
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return HTTPError(
        nlp_models.JEV_URL,
        code,
        "private sample",
        headers,
        io.BytesIO(b"private sample"),
    )


def test_jev_disabled_even_when_a_key_is_present(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "local-test-key")
    monkeypatch.setattr(nlp_models._JEV_OPENER, "open", _unexpected_request)
    with pytest.raises(
        nlp_models.ModelAdapterError, match="explicit remote authorization"
    ):
        nlp_models.JevAdapter().score("Local synthetic state.", RUBRICS)


def _unexpected_request(*args, **kwargs):
    pytest.fail("Unexpected request")


def test_jev_mock_request_is_pinned_and_reads_reported_tokens(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "local-test-key")

    def open_request(request, *, timeout):
        assert timeout == 30
        assert request.full_url == nlp_models.JEV_URL
        assert request.get_method() == "POST"
        assert request.get_header("Authorization") == "Bearer local-test-key"
        assert json.loads(request.data) == {
            "model": nlp_models.JEV_MODEL,
            "state": "Local synthetic state.",
            "questions": nlp_models.build_choice_questions(RUBRICS),
        }
        assert len(request.data) == nlp_models.estimate_jev_input_tokens(
            "Local synthetic state.", RUBRICS
        )
        return io.BytesIO(json.dumps(_response()).encode())

    monkeypatch.setattr(nlp_models._JEV_OPENER, "open", open_request)
    adapter = nlp_models.JevAdapter(allow_remote=True)
    assert adapter.score("Local synthetic state.", RUBRICS) == {"clarity": 1}
    assert adapter.last_input_tokens == 63
    assert nlp_models.estimate_jev_cost_usd(1_000_000) == pytest.approx(0.042)
    assert not adapter.fits("a" * 32_000, RUBRICS)


def test_jev_retries_only_documented_retryable_responses(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "local-test-key")
    calls = iter([_http_error(429, 4), _http_error(529), _response("C")])
    waits = []

    def open_request(request, *, timeout):
        result = next(calls)
        if isinstance(result, HTTPError):
            raise result
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr(nlp_models._JEV_OPENER, "open", open_request)
    monkeypatch.setattr(nlp_models.time, "sleep", waits.append)
    adapter = nlp_models.JevAdapter(allow_remote=True)
    assert adapter.score("Local synthetic state.", RUBRICS) == {"clarity": 2}
    assert waits == [4, 2]


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (_http_error(402), "HTTP error 402"),
        (_http_error(429, 61), "retry after 61s"),
        (URLError("private sample"), "connection or response read failed"),
    ],
)
def test_jev_errors_omit_provider_body_and_do_not_retry(monkeypatch, error, message):
    monkeypatch.setenv("TYPESAFE_API_KEY", "local-test-key")
    calls = []

    def open_request(request, *, timeout):
        calls.append(request)
        raise error

    monkeypatch.setattr(nlp_models._JEV_OPENER, "open", open_request)
    adapter = nlp_models.JevAdapter(allow_remote=True)
    with pytest.raises(nlp_models.ModelAdapterError, match=message) as result:
        adapter.score("Local synthetic state.", RUBRICS)
    assert len(calls) == 1
    assert "private sample" not in str(result.value)
    assert adapter.last_input_tokens is None


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (_response(model="jev-latest"), "different model"),
        (_response("unexpected"), "unknown rubric option"),
        ({"model": nlp_models.JEV_MODEL, "answers": {}}, "expected answers"),
    ],
)
def test_jev_rejects_unusable_responses(monkeypatch, response, message):
    monkeypatch.setenv("TYPESAFE_API_KEY", "local-test-key")
    monkeypatch.setattr(
        nlp_models._JEV_OPENER,
        "open",
        lambda *args, **kwargs: io.BytesIO(json.dumps(response).encode()),
    )
    with pytest.raises(nlp_models.ModelAdapterError, match=message):
        nlp_models.JevAdapter(allow_remote=True).score(
            "Local synthetic state.", RUBRICS
        )


class _Tokenizer:
    mask_token = "[MASK]"

    def __call__(self, text, *, add_special_tokens):
        assert not add_special_tokens
        return {"input_ids": list(range(len(text.split())))}


class _LocalAgent:
    cfg = {"max_len": 30, "head_max_len": 23}
    tok = _Tokenizer()
    device = "cpu"

    def predict(self, text, questions):
        assert text == "Local synthetic state."
        assert questions == nlp_models.build_choice_questions(RUBRICS)
        return _response("A", model="laya-rl-agent", tokens=24)


def _build_sequence(tok, text, question, max_len, head_max_len, *, state_ids):
    assert text == "" and state_ids == []
    assert max_len == 30 and head_max_len == 23
    assert question["t"] == "choice"
    assert question["crit"] == {"A": "Unclear.", "B": "Somewhat clear.", "C": "Clear."}
    return list(range(25)), [13, 16, 20]


def test_laya_rejects_empty_or_truncated_inputs_and_uses_same_choices():
    adapter = nlp_models.LayaAdapter(_LocalAgent(), build_sequence=_build_sequence)
    assert adapter.state_token_budget(RUBRICS) == 5
    assert adapter.fits("1 2 3 4 5", RUBRICS)
    assert not adapter.fits("1 2 3 4 5 6", RUBRICS)
    with pytest.raises(nlp_models.ModelAdapterError, match="empty, over budget"):
        adapter.score("1 2 3 4 5 6", RUBRICS)
    assert not adapter.fits("", RUBRICS)
    assert not adapter.fits("Masked [MASK] text", RUBRICS)
    assert adapter.score("Local synthetic state.", RUBRICS) == {"clarity": 0}


def test_laya_refuses_a_clipped_rubric():
    adapter = nlp_models.LayaAdapter(
        _LocalAgent(),
        build_sequence=lambda *_args, **_kwargs: ([0] * 24, [13, 16, 20]),
    )
    with pytest.raises(nlp_models.ModelAdapterError, match="truncate the rubric"):
        adapter.fits("Local synthetic state.", RUBRICS)


def test_laya_rejects_a_mismatched_local_file(tmp_path, monkeypatch):
    expected = b"local model fixture"
    monkeypatch.setattr(
        nlp_models, "_LAYA_SHA256", {"model.safetensors": sha256(expected).hexdigest()}
    )
    model = tmp_path / "model.safetensors"
    model.write_bytes(expected)
    nlp_models._validate_laya_snapshot(tmp_path)
    model.write_bytes(b"changed model fixture")
    with pytest.raises(nlp_models.ModelAdapterError, match="digest mismatch"):
        nlp_models._validate_laya_snapshot(tmp_path)
