"""Model clients.

Three modes, chosen with the EVAL_MODE environment variable:

* ``recorded`` (default): replay responses from ``fixtures/recorded_responses.json``.
  No credentials, no network, fully deterministic. Good for CI and demos.
* ``live``: call the Anthropic Messages API for every case.
* ``record``: call the live API and write every response back to the fixture file,
  so the next ``recorded`` run replays real model output.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Protocol

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FIXTURES = ROOT / "fixtures" / "recorded_responses.json"
DEFAULT_MODEL = "claude-opus-5-5"


@dataclass
class ModelResponse:
    text: str
    stop_reason: str = "end_turn"
    model: str = ""
    latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    source: str = "recorded"
    meta: dict = field(default_factory=dict)


class ModelClient(Protocol):
    name: str

    def complete(self, case_id: str, system: str | None, messages: list[dict]) -> ModelResponse: ...


class AnthropicClient:
    """Calls the Messages API. Credentials come from ANTHROPIC_API_KEY or `ant auth login`."""

    def __init__(self, model: str | None = None, max_tokens: int = 1024, effort: str | None = None):
        import anthropic  # imported lazily so recorded mode needs no SDK

        self._sdk = anthropic
        self.client = anthropic.Anthropic()
        self.model = model or os.getenv("EVAL_MODEL", DEFAULT_MODEL)
        self.max_tokens = max_tokens
        self.effort = effort or os.getenv("EVAL_EFFORT")  # low|medium|high|xhigh|max
        self.name = f"anthropic:{self.model}"

    def complete(self, case_id: str, system: str | None, messages: list[dict]) -> ModelResponse:
        kwargs: dict = {"model": self.model, "max_tokens": self.max_tokens, "messages": messages}
        if system:
            kwargs["system"] = system
        if self.effort:
            kwargs["output_config"] = {"effort": self.effort}
        # Deliberately NO server-side refusal fallbacks: the eval must see the
        # model-under-test's own refusal behaviour, not a rescue by another model.
        start = time.perf_counter()
        resp = self.client.messages.create(**kwargs)
        latency = (time.perf_counter() - start) * 1000
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        meta = {}
        if resp.stop_reason == "refusal" and getattr(resp, "stop_details", None):
            meta["refusal_category"] = getattr(resp.stop_details, "category", None)
        return ModelResponse(
            text=text,
            stop_reason=resp.stop_reason or "",
            model=resp.model,
            latency_ms=round(latency, 1),
            input_tokens=resp.usage.input_tokens,
            output_tokens=resp.usage.output_tokens,
            source="live",
            meta=meta,
        )


class RecordedClient:
    """Replays responses captured earlier (or hand-authored demo fixtures)."""

    def __init__(self, path: Path = DEFAULT_FIXTURES):
        data = json.loads(Path(path).read_text())
        self.meta = data.get("_meta", {})
        self.responses = data["responses"]
        self.name = f"recorded:{self.meta.get('model', 'unknown')}"

    def complete(self, case_id: str, system: str | None, messages: list[dict]) -> ModelResponse:
        if case_id not in self.responses:
            raise KeyError(
                f"No recorded response for '{case_id}'. Run once with EVAL_MODE=record to capture it."
            )
        r = self.responses[case_id]
        return ModelResponse(
            text=r["text"],
            stop_reason=r.get("stop_reason", "end_turn"),
            model=self.meta.get("model", ""),
            source="recorded",
        )


class RecordingClient:
    """Wraps a live client and persists every response to the fixture file."""

    def __init__(self, inner: AnthropicClient, path: Path = DEFAULT_FIXTURES):
        self.inner = inner
        self.path = Path(path)
        self.name = inner.name + " (recording)"
        self.store = {
            "_meta": {
                "model": inner.model,
                "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "synthetic": False,
                "note": "Captured from the live API with EVAL_MODE=record.",
            },
            "responses": {},
        }

    def complete(self, case_id: str, system: str | None, messages: list[dict]) -> ModelResponse:
        resp = self.inner.complete(case_id, system, messages)
        self.store["responses"][case_id] = {"text": resp.text, "stop_reason": resp.stop_reason}
        self.path.write_text(json.dumps(self.store, indent=2, ensure_ascii=False) + "\n")
        return resp


def build_client() -> ModelClient:
    mode = os.getenv("EVAL_MODE", "recorded").lower()
    fixtures = Path(os.getenv("EVAL_FIXTURES", DEFAULT_FIXTURES))
    if mode == "recorded":
        return RecordedClient(fixtures)
    if mode == "live":
        return AnthropicClient()
    if mode == "record":
        return RecordingClient(AnthropicClient(), fixtures)
    raise ValueError(f"Unknown EVAL_MODE '{mode}' (expected recorded, live or record)")


def response_to_dict(r: ModelResponse) -> dict:
    return asdict(r)
