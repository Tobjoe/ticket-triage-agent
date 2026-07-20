"""Loading helpers for the synthetic knowledge base and mock CRM."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_DATA_DIR = Path(__file__).resolve().parents[3] / "data"


def _load(name: str) -> list[dict]:
    path = _DATA_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Data file not found: {path}")
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ValueError(f"Expected a list in {name}")
    return data


@lru_cache(maxsize=1)
def load_knowledge_base() -> tuple[dict, ...]:
    return tuple(_load("knowledge_base.json"))


@lru_cache(maxsize=1)
def load_customers() -> tuple[dict, ...]:
    return tuple(_load("customers.json"))
