"""OpenAI provider using JSON-mode chat completions."""
from __future__ import annotations

import asyncio
import json
import time

from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel, ValidationError

from app.ai.base import AIProvider, AIResult, T
from app.ai.pricing import estimate_cost


class OpenAIProvider(AIProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str) -> None:
        self._client = AsyncOpenAI(api_key=api_key)
        self.model = model

    async def structured(
        self,
        *,
        system: str,
        prompt: str,
        response_model: type[T],
        max_tokens: int,
        temperature: float,
        timeout_s: int,
    ) -> AIResult:
        schema_hint = json.dumps(
            {k: str(v.get("type", "any")) for k, v in response_model.model_json_schema().get("properties", {}).items()}
        )
        full_system = (
            f"{system}\nRespond ONLY with a JSON object matching this schema: {schema_hint}. "
            "No markdown fences, no prose."
        )
        start = time.monotonic()
        try:
            resp = await asyncio.wait_for(
                self._client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": full_system},
                        {"role": "user", "content": prompt},
                    ],
                    max_tokens=max_tokens,
                    temperature=temperature,
                    response_format={"type": "json_object"},
                ),
                timeout=timeout_s,
            )
        except asyncio.TimeoutError as exc:
            raise TimeoutError("openai request timed out") from exc
        except OpenAIError as exc:
            raise RuntimeError(f"openai error: {exc}") from exc
        latency = int((time.monotonic() - start) * 1000)

        usage = resp.usage
        pt = usage.prompt_tokens if usage else 0
        ct = usage.completion_tokens if usage else 0
        raw = resp.choices[0].message.content or "{}"
        try:
            data = response_model.model_validate_json(raw)
        except ValidationError as exc:
            raise RuntimeError(f"openai returned invalid JSON: {exc}") from exc

        return AIResult(
            data=data,
            prompt_tokens=pt,
            completion_tokens=ct,
            total_tokens=pt + ct,
            cost_usd=estimate_cost(self.model, pt, ct),
            latency_ms=latency,
            model=self.model,
            provider=self.name,
        )
