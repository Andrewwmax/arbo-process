"""
Módulo de normalização numérica para índices espectrais.

Converte os valores brutos dos índices de vegetação para o intervalo estrito [0.0, 1.0],
preservando valores de NoData (NaNs) e assegurando estabilidade multitemporal.
"""

from __future__ import annotations

from enum import Enum
import numpy as np
from src.config import PERCENTILE_MAX_NORMALIZATION, PERCENTILE_MIN_NORMALIZATION


class NormalizationMethod(str, Enum):
    """Métodos de normalização numérica suportados."""
    THEORETICAL = "theoretical"
    MINMAX = "minmax"


def normalize_theoretical(
    array: np.ndarray,
    bounds: tuple[float, float] = (-1.0, 1.0),
    clip: bool = True,
) -> np.ndarray:
    """
    Normalização física canônica baseada nos limites teóricos do índice:
    Norm = (Val - Min_teorico) / (Max_teorico - Min_teorico).

    Para índices no domínio [-1.0, 1.0], a fórmula se reduz a: (Val + 1.0) / 2.0.
    Garante invariância de escala física entre cenas de épocas distintas.
    """
    min_b, max_b = bounds
    range_b = max_b - min_b
    if range_b == 0:
        raise ValueError("Limites teóricos inválidos: min_b não pode ser igual a max_b.")

    with np.errstate(divide="ignore", invalid="ignore"):
        normalized = (array.astype(np.float64) - min_b) / range_b
        if clip:
            normalized = np.clip(normalized, 0.0, 1.0)
        # Preserva NaNs originais
        nan_mask = np.isnan(array) | np.isinf(array)
        normalized[nan_mask] = np.nan
        return normalized.astype(np.float32)


def normalize_minmax(
    array: np.ndarray,
    percentiles: tuple[float, float] | None = None,
    clip: bool = True,
) -> np.ndarray:
    """
    Normalização empírica pelos valores observados na cena:
    Norm = (Val - Min_obs) / (Max_obs - Min_obs).
    """
    valid = array[np.isfinite(array)]
    if len(valid) == 0:
        return np.full_like(array, np.nan, dtype=np.float32)

    if percentiles is not None:
        p_low, p_high = percentiles
        min_val = float(np.percentile(valid, p_low))
        max_val = float(np.percentile(valid, p_high))
    else:
        min_val = float(np.min(valid))
        max_val = float(np.max(valid))

    range_val = max_val - min_val
    if range_val == 0:
        res = np.zeros_like(array, dtype=np.float32)
        res[~np.isfinite(array)] = np.nan
        return res

    with np.errstate(divide="ignore", invalid="ignore"):
        normalized = (array.astype(np.float64) - min_val) / range_val
        if clip:
            normalized = np.clip(normalized, 0.0, 1.0)
        normalized[~np.isfinite(array)] = np.nan
        return normalized.astype(np.float32)


def normalize_index_array(
    array: np.ndarray,
    method: NormalizationMethod | str = NormalizationMethod.MINMAX,
    bounds: tuple[float, float] = (-1.0, 1.0),
    percentiles: tuple[float, float] | None = (
        PERCENTILE_MIN_NORMALIZATION,
        PERCENTILE_MAX_NORMALIZATION,
    ),
) -> np.ndarray:
    """Função de alto nível para normalização de arrays de índices."""
    if isinstance(method, str):
        method = NormalizationMethod(method.lower())

    if method == NormalizationMethod.THEORETICAL:
        return normalize_theoretical(array, bounds=bounds, clip=True)
    elif method == NormalizationMethod.MINMAX:
        return normalize_minmax(array, percentiles=percentiles, clip=True)
    else:
        raise ValueError(f"Método de normalização não suportado: {method}")

