"""OpenAI-compatible & HUMAIN Node CUA client runner."""

from __future__ import annotations

import json
import os
import time
import urllib.request
from dataclasses import dataclass
from typing import Any

HUMAIN_BASE_URL = "https://api.node.humain.com/v1"


@dataclass
class ModelResponse:
    content: str
    latency_ms: float
    input_tokens: int
    output_tokens: int
    reasoning_content: str = ""
    finish_reason: str = ""
    refusal: str = ""
    completion_id: str = ""
    cached_tokens: int = 0
    request_id: str | None = None
    inference_id: str | None = None


class HumainNodeRunner:
    """Zero-dependency HTTP client for HUMAIN Node & OpenAI-compatible baselines."""

    def __init__(
        self,
        model: str = "humain-m3-preview",
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout_s: float = 90.0,
        max_tokens: int = 4096,
    ) -> None:
        self.model = model
        self.api_key = (
            api_key
            or os.environ.get("HUMAIN_NODE_API_KEY")
            or os.environ.get("HUMAIN_NODE_KEY")
            or ""
        )
        self.base_url = (base_url or os.environ.get("HUMAIN_NODE_API_BASE") or HUMAIN_BASE_URL).rstrip("/")
        self.timeout_s = timeout_s
        self.max_tokens = max_tokens

    def chat(self, messages: list[dict[str, Any]], *, stream: bool = False) -> ModelResponse:
        if not self.api_key:
            raise RuntimeError("Missing HUMAIN_NODE_API_KEY. Set env var or run eval with --dry-run.")
        payload = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "max_tokens": self.max_tokens,
                "stream": stream,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url=f"{self.base_url}/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        t0 = time.perf_counter()
        with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
            raw = resp.read().decode("utf-8")
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            body = json.loads(raw)
            usage = body.get("usage", {})
            choice = body["choices"][0]
            msg = choice.get("message", {})
            details = usage.get("prompt_tokens_details") or {}
            return ModelResponse(
                content=msg.get("content") or "",
                reasoning_content=msg.get("reasoning_content") or "",
                finish_reason=str(choice.get("finish_reason") or ""),
                refusal=str(msg.get("refusal") or ""),
                completion_id=str(body.get("id") or ""),
                latency_ms=latency_ms,
                input_tokens=int(usage.get("prompt_tokens", 0)),
                output_tokens=int(usage.get("completion_tokens", 0)),
                cached_tokens=int(details.get("cached_tokens", 0)),
                request_id=resp.headers.get("X-Request-ID"),
                inference_id=resp.headers.get("Inference-Id"),
            )
