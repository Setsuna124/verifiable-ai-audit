"""Model registry helpers and a small linear inference model."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .crypto import hash_obj


def model_root_for(model_id: str, version: str, config: dict[str, Any]) -> str:
    """Deterministic model root for the toy linear model."""
    return hash_obj({"model_id": model_id, "version": version, "config": config})


@dataclass(frozen=True)
class LinearModel:
    model_id: str
    version: str
    w: int
    b: int

    def config(self) -> dict[str, Any]:
        return {"architecture": "linear_toy", "w": self.w, "b": self.b, "modulus": "safe_prime_q"}

    def model_root(self) -> str:
        return model_root_for(self.model_id, self.version, self.config())

    def infer(self, x: int) -> int:
        from .zk_linear import Q
        return (self.w * x + self.b) % Q


DEFAULT_MODEL = LinearModel("toy-linear", "1.0", w=7, b=3)
