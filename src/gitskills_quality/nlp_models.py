"""Optional local Laya and explicitly enabled TypeSafe Jev decision adapters."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from hashlib import file_digest
from importlib.metadata import version
from pathlib import Path
from typing import Any, TypedDict
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

JEV_MODEL = "jev-1.14.0"
JEV_URL = "https://api.typesafe.ai/v1/systemone"
JEV_USD_PER_MILLION_INPUT_TOKENS = 0.042
LAYA_REPO = "convaiinnovations/laya"
LAYA_REVISION = "fe2b7719c095b82cdb2bfeedefc1fee30e506c21"
LAYA_PACKAGE_VERSION = "0.3.13"
LAYA_FILES = ["rl_agent_config.json", "model.safetensors", "tokenizer/*", "encoder/*"]
_LAYA_SHA256 = {
    "rl_agent_config.json": "ae287b56bbcf5f8c4f4541ae9dfd00c914c4c48b940b8398c3058af37ba92bbd",
    "model.safetensors": "891102d372688fc2a094dac56a384bc537b87c63f21f9f3dac0be2b7cbc8d86c",
    "tokenizer/tokenizer.json": "6c8aaa9a542084f2457eab775d4eeb51f92a70c0fd9de28d5edb0ddec3c08d30",
    "tokenizer/tokenizer_config.json": "50044de60daaa73df97d262e15a40d4faf0160e7d742df64b377877a1320dd12",
    "encoder/config.json": "bf3ab80598fdccf414855a2ce80f22859e4492d06ca8a62ddd1cfb63972f8979",
}

type Rubrics = Mapping[str, tuple[str, str, str]]


class ChoiceQuestion(TypedDict):
    type: str
    instructions: str
    criteria: dict[str, str]


_OPTION_LEVELS = {"A": 0, "B": 1, "C": 2}
_QUESTION_TEXT = {
    "readability": "How easy is this prose for a developer to read?",
    "clarity": "How clear are the intended actions, references, and conditions?",
    "specificity": "How specific are the details needed to do or verify the actions?",
}


class ModelAdapterError(RuntimeError):
    """A model request, setup, or response failed."""


def build_choice_questions(questions: Rubrics) -> dict[str, ChoiceQuestion]:
    """Map three ordered descriptions to the same discrete choices on both models."""
    if not questions:
        raise ValueError("Supply at least one rubric.")
    payload = {}
    for construct, levels in questions.items():
        if construct not in _QUESTION_TEXT:
            raise ValueError("Unknown construct.")
        if (
            not isinstance(levels, tuple)
            or len(levels) != 3
            or any(not isinstance(level, str) or not level.strip() for level in levels)
            or len(set(levels)) != 3
        ):
            raise ValueError("Supply three distinct, nonempty descriptions per rubric.")
        payload[construct] = {
            "type": "choice",
            "instructions": _QUESTION_TEXT[construct],
            "criteria": dict(zip(_OPTION_LEVELS, levels, strict=True)),
        }
    return payload


def _parse_choices(
    response: Any, questions: Mapping[str, ChoiceQuestion]
) -> dict[str, int]:
    answers = response.get("answers") if isinstance(response, dict) else None
    if not isinstance(answers, dict) or set(answers) != set(questions):
        raise ModelAdapterError("Model response does not contain the expected answers.")
    scores = {}
    for construct, answer in answers.items():
        if not isinstance(answer, dict) or answer.get("type") != "choice":
            raise ModelAdapterError(
                "Model response has a missing or invalid answer type."
            )
        choice = answer.get("choice")
        if not isinstance(choice, str) or choice not in _OPTION_LEVELS:
            raise ModelAdapterError("Model response selected an unknown rubric option.")
        scores[construct] = _OPTION_LEVELS[choice]
    return scores


def _jev_body(text: str, questions: Mapping[str, ChoiceQuestion]) -> bytes:
    return json.dumps(
        {"model": JEV_MODEL, "state": text, "questions": questions},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")


def estimate_jev_input_tokens(text: str, questions: Rubrics) -> int:
    """Use one token per UTF-8 request byte as a sizing scenario, not vendor metering."""
    return len(_jev_body(text, build_choice_questions(questions)))


def estimate_jev_cost_usd(input_tokens: int) -> float:
    """Apply the published input-token price to a token count or planning estimate."""
    if input_tokens < 0:
        raise ValueError("Input tokens must be nonnegative.")
    return input_tokens * JEV_USD_PER_MILLION_INPUT_TOKENS / 1_000_000


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_JEV_OPENER = build_opener(_NoRedirect())


def _retry_delay(retry_after: str | None, attempt: int) -> float:
    delay = float(2**attempt)
    if retry_after is None:
        return delay
    try:
        return max(delay, int(retry_after))
    except ValueError:
        try:
            deadline = parsedate_to_datetime(retry_after)
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=UTC)
            return max(delay, (deadline - datetime.now(UTC)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return delay


class JevAdapter:
    """Send opt-in, bounded requests. Keep credentials and request text out of errors."""

    model = JEV_MODEL
    identity = JEV_MODEL

    def __init__(
        self,
        *,
        allow_remote: bool = False,
        timeout: float = 30,
        max_retries: int = 2,
    ) -> None:
        if timeout <= 0 or not 0 <= max_retries <= 5:
            raise ValueError("Set a positive timeout and zero to five retries.")
        self.allow_remote = allow_remote
        self.timeout = timeout
        self.max_retries = max_retries
        self.last_input_tokens: int | None = None

    @staticmethod
    def fits(text: str, questions: Rubrics) -> bool:
        """Check the UTF-8 sizing scenario against Jev's default text budgets."""
        payload = build_choice_questions(questions)
        return len(_jev_body(text, payload)) <= 64_000 and all(
            len(_jev_body(text, {construct: question})) <= 32_000
            for construct, question in payload.items()
        )

    def score(self, text: str, questions: Rubrics) -> dict[str, int]:
        return _parse_choices(
            self.choice_response(text, questions), build_choice_questions(questions)
        )

    def choice_response(self, text: str, questions: Rubrics) -> dict[str, Any]:
        self.last_input_tokens = None
        if not self.allow_remote:
            raise ModelAdapterError(
                "Jev requests require explicit remote authorization."
            )
        key = os.environ.get("TYPESAFE_API_KEY", "").strip()
        if not key:
            raise ModelAdapterError("Set TYPESAFE_API_KEY to use Jev.")
        payload = build_choice_questions(questions)
        if not self.fits(text, questions):
            raise ModelAdapterError("Input exceeds the Jev planning budget.")
        request = Request(
            JEV_URL,
            data=_jev_body(text, payload),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        request.add_unredirected_header("Authorization", f"Bearer {key}")
        for attempt in range(self.max_retries + 1):
            try:
                with _JEV_OPENER.open(request, timeout=self.timeout) as response:
                    result = json.load(response)
                break
            except HTTPError as error:
                delay = _retry_delay(error.headers.get("Retry-After"), attempt)
                error.close()
                if error.code not in (429, 529) or attempt == self.max_retries:
                    raise ModelAdapterError(f"Jev HTTP error {error.code}.") from None
                if delay > 60:
                    raise ModelAdapterError(
                        f"Jev HTTP error {error.code} requests a retry after {delay:.0f}s."
                    ) from None
                time.sleep(delay)
            except OSError:
                raise ModelAdapterError(
                    "Jev connection or response read failed."
                ) from None
            except ValueError:
                raise ModelAdapterError(
                    "Jev returned an invalid JSON response."
                ) from None
        if not isinstance(result, dict):
            raise ModelAdapterError("Jev returned an invalid response object.")
        usage = result.get("usage")
        input_tokens = usage.get("input_tokens") if isinstance(usage, dict) else None
        if type(input_tokens) is int and input_tokens >= 0:
            self.last_input_tokens = input_tokens
        if result.get("model") != self.model:
            raise ModelAdapterError(
                "Jev returned a different model from the pinned request."
            )
        return result


class LayaAdapter:
    """Run one pinned English Laya checkpoint without routing or rubric truncation."""

    model = f"{LAYA_REPO}@{LAYA_REVISION}"

    def __init__(self, agent: Any, *, build_sequence: Callable[..., Any]) -> None:
        self._agent = agent
        self._build_sequence = build_sequence
        self.identity = f"{self.model}|laya={LAYA_PACKAGE_VERSION}|device={self.device}"
        self._initial_device = self.device

    @classmethod
    def load(
        cls,
        *,
        device: str = "cpu",
        local_files_only: bool = True,
        cache_dir: str | Path | None = None,
        model_dir: str | Path | None = None,
    ) -> LayaAdapter:
        try:
            import laya
            from huggingface_hub import snapshot_download
            from laya.common import build_sequence
        except ImportError:
            raise ModelAdapterError(
                f"Install laya=={LAYA_PACKAGE_VERSION} in the optional Laya environment."
            ) from None
        if version("laya") != LAYA_PACKAGE_VERSION:
            raise ModelAdapterError(
                f"Use the pinned laya=={LAYA_PACKAGE_VERSION} runtime."
            )
        model_dir = model_dir or os.environ.get("GITSKILLS_LAYA_MODEL_DIR")
        if model_dir is None:
            model_dir = snapshot_download(
                LAYA_REPO,
                revision=LAYA_REVISION,
                allow_patterns=LAYA_FILES,
                cache_dir=cache_dir,
                local_files_only=local_files_only,
            )
        snapshot = Path(model_dir).expanduser().resolve()
        _validate_laya_snapshot(snapshot)
        agent = laya.load(str(snapshot), device=device)
        if str(agent.device).partition(":")[0] != device.partition(":")[0]:
            raise ModelAdapterError("Laya did not load on the requested device.")
        return cls(agent, build_sequence=build_sequence)

    @property
    def device(self) -> str:
        return str(self._agent.device)

    def _encode(self, text: str) -> list[int]:
        return self._agent.tok(text, add_special_tokens=False)["input_ids"]

    def count_state_tokens(self, text: str) -> int:
        return len(self._encode(text.replace(self._agent.tok.mask_token, " ")))

    def state_token_budget(self, questions: Rubrics) -> int:
        """Use the pinned runtime's question encoding and reject clipped instructions."""
        max_len = self._agent.cfg.get("max_len", 512)
        head_max_len = self._agent.cfg.get("head_max_len", 192)
        capacity = max_len
        for question in build_choice_questions(questions).values():
            instructions = question["instructions"]
            criteria = question["criteria"]
            sequence, markers = self._build_sequence(
                self._agent.tok,
                "",
                {"t": "choice", "ins": instructions, "crit": criteria},
                max_len,
                head_max_len,
                state_ids=[],
            )
            expected = 4 + len(self._encode(f"choice question: {instructions}"))
            expected += sum(
                1 + len(self._encode(f" {label}: {description}"))
                for label, description in criteria.items()
            )
            if len(sequence) != expected or len(markers) != len(criteria):
                raise ModelAdapterError(
                    "The Laya checkpoint would truncate the rubric."
                )
            capacity = min(capacity, max_len - len(sequence))
        return capacity

    def fits(self, text: str, questions: Rubrics) -> bool:
        if self._agent.tok.mask_token in text:
            return False
        tokens = self.count_state_tokens(text)
        return 0 < tokens <= self.state_token_budget(questions)

    def score(self, text: str, questions: Rubrics) -> dict[str, int]:
        return _parse_choices(
            self.choice_response(text, questions), build_choice_questions(questions)
        )

    def choice_response(self, text: str, questions: Rubrics) -> dict[str, Any]:
        if not self.fits(text, questions):
            raise ModelAdapterError(
                "Laya input is empty, over budget, or contains its mask token."
            )
        payload = build_choice_questions(questions)
        result = self._agent.predict(text, payload)
        if self.device != self._initial_device:
            raise ModelAdapterError("Laya switched devices during inference.")
        return result


def _validate_laya_snapshot(snapshot: Path) -> None:
    try:
        for name, expected in _LAYA_SHA256.items():
            with (snapshot / name).open("rb") as source:
                if file_digest(source, "sha256").hexdigest() != expected:
                    raise ModelAdapterError(
                        f"Laya checkpoint digest mismatch for {name}."
                    )
    except OSError:
        raise ModelAdapterError(
            "The pinned local Laya checkpoint is incomplete."
        ) from None
