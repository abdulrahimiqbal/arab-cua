"""Multi-provider multimodal vision CUA runner (HUMAIN Node, OpenRouter, OpenAI, Gemini)."""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.request
from dataclasses import dataclass
from typing import Any

PROVIDER_PRESETS: dict[str, tuple[str, str]] = {
    "humain": ("https://api.node.humain.com/v1", "HUMAIN_NODE_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "minimax": ("https://api.minimax.io/v1", "MINIMAX_API_KEY"),
}


@dataclass
class VisionResponse:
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


class MultimodalCUARunner:
    """Sends real PNG browser screenshots (`image_url` data URIs) to HUMAIN Node or baseline providers."""

    def __init__(
        self,
        model: str = "humain-m3-preview",
        *,
        provider: str = "humain",
        api_key: str | None = None,
        base_url: str | None = None,
        max_tokens: int = 2048,
        timeout_s: float = 90.0,
    ) -> None:
        self.model = model
        self.provider = provider
        default_url, env_var = PROVIDER_PRESETS.get(provider, PROVIDER_PRESETS["humain"])
        self.base_url = (base_url or os.environ.get(f"{provider.upper()}_API_BASE") or default_url).rstrip("/")
        self.api_key = api_key or os.environ.get(env_var) or os.environ.get("HUMAIN_NODE_KEY") or ""
        self.max_tokens = max_tokens
        self.timeout_s = timeout_s

    def infer_from_screenshot(
        self,
        *,
        system_prompt: str,
        user_text: str,
        screenshot_png: bytes,
        history: list[dict[str, Any]] | None = None,
    ) -> VisionResponse:
        if not self.api_key:
            raise RuntimeError(f"Missing API key for provider '{self.provider}'.")

        b64 = base64.b64encode(screenshot_png).decode("ascii")
        messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        if history:
            messages.extend(history)
        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_text},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{b64}"},
                    },
                ],
            }
        )

        payload = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "max_tokens": self.max_tokens,
                "temperature": 0.0,
                "stream": False,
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
            return VisionResponse(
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
