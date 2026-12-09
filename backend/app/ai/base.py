"""Provider-independent AI client interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass
class AIResult:
    """Raw structured response plus usage metadata."""
    data: BaseModel
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float
    latency_ms: int
    model: str
    provider: str


class AIProvider(ABC):
    name: str = "base"

    @abstractmethod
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
        """Call the model and return a Pydantic-validated response."""
        ...
