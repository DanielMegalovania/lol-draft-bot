from __future__ import annotations

import math
from typing import Iterable


def logistic(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def safe_mean(values: Iterable[float]) -> float:
    values = list(values)
    return sum(values) / len(values) if values else 0.0
