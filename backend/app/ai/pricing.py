"""Approximate token pricing per 1M tokens (USD), input/output."""
from __future__ import annotations

# Keep conservative; update as vendor pricing changes.
PRICING: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gemini-1.5-flash": (0.075, 0.30),
    "gemini-1.5-pro": (1.25, 5.00),
    "gemini-2.0-flash": (0.10, 0.40),
}

_DEFAULT = (0.15, 0.60)


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    pin, pout = PRICING.get(model, _DEFAULT)
    return (prompt_tokens / 1_000_000) * pin + (completion_tokens / 1_000_000) * pout
