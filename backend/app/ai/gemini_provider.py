"""Google Gemini provider with JSON response mode."""
from __future__ import annotations

import asyncio
import json
import time

import google.generativeai as genai
from pydantic import BaseModel, ValidationError

from app.ai.base import AIProvider, AIResult, T
from app.ai.pricing import estimate_cost


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str) -> None:
        genai.configure(api_key=api_key)
        self.model = model
        self._model = genai.GenerativeModel(model)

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
        full_prompt = (
            f"{system}\nRespond ONLY with a JSON object matching this schema: {schema_hint}.\n\n"
            f"USER INPUT:\n{prompt}"
        )
        gen_config = genai.GenerationConfig(
            response_mime_type="application/json",
            temperature=temperature,
            max_output_tokens=max_tokens,
        )
        start = time.monotonic()
        try:
            resp = await asyncio.wait_for(
                self._model.generate_content_async(full_prompt, generation_config=gen_config),
                timeout=timeout_s,
            )
        except asyncio.TimeoutError as exc:
            raise TimeoutError("gemini request timed out") from exc
        except Exception as exc:
            raise RuntimeError(f"gemini error: {exc}") from exc
        latency = int((time.monotonic() - start) * 1000)

        meta = getattr(resp, "usage_metadata", None)
        pt = int(getattr(meta, "prompt_token_count", 0) or 0)
        ct = int(getattr(meta, "candidates_token_count", 0) or 0)
        raw = resp.text or "{}"
        try:
            data = response_model.model_validate_json(raw)
        except ValidationError as exc:
            raise RuntimeError(f"gemini returned invalid JSON: {exc}") from exc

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
