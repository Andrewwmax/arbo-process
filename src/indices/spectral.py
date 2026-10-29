"""
Implementações vetorizadas dos índices de vegetação espectrais.

Índices suportados:
- NDVI (Normalized Difference Vegetation Index) - Rouse et al. (1974)
- SAVI (Soil-Adjusted Vegetation Index) - Huete (1988)
- OSAVI (Optimized Soil-Adjusted Vegetation Index) - Rondeaux et al. (1996)
- MSAVI / MSAVI2 (Modified Soil-Adjusted Vegetation Index) - Qi et al. (1994)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, Type
import numpy as np
from src.indices.base import register_index


class Indice(ABC):
    """Classe base abstrata para cálculo de índices de vegetação conforme process_raw_bands_to_indice.py."""

    NODATA_VALUE: float = -9999.0

    @abstractmethod
    def calcular(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        """Executa a fórmula matemática específica do índice."""
        pass

    def processar(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        """
        Aplica validação de máscaras, executa o cálculo e restringe os valores entre -1 e 1.
        """
        invalid_mask = (red <= 0) | (nir <= 0)

        with np.errstate(divide="ignore", invalid="ignore"):
            resultado = self.calcular(red, nir)

        invalid_calc = np.isnan(resultado) | np.isinf(resultado)
        mask_total = invalid_mask | invalid_calc

        resultado = np.clip(resultado, -1.0, 1.0)
        resultado[mask_total] = self.NODATA_VALUE

        return resultado.astype(np.float32)


class NDVI(Indice):
    """Normalized Difference Vegetation Index."""

    def calcular(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        denominador = nir + red
        with np.errstate(divide="ignore", invalid="ignore"):
            res = (nir - red) / denominador
            res[denominador == 0] = self.NODATA_VALUE
        return res


class SAVI(Indice):
    """Soil-Adjusted Vegetation Index (Huete, 1988) com L padrão = 0.5."""

    def __init__(self, l_factor: float = 0.5) -> None:
        self.l_factor = l_factor

    def calcular(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        denominador = nir + red + self.l_factor
        with np.errstate(divide="ignore", invalid="ignore"):
            res = ((nir - red) * (1.0 + self.l_factor)) / denominador
            res[denominador == 0] = self.NODATA_VALUE
        return res


class OSAVI(Indice):
    """Optimized Soil-Adjusted Vegetation Index (Rondeaux et al., 1996)."""

    def calcular(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        denominador = nir + red + 0.16
        with np.errstate(divide="ignore", invalid="ignore"):
            res = (nir - red) / denominador
            res[denominador == 0] = self.NODATA_VALUE
        return res


class MSAVI(Indice):
    """Modified Soil-Adjusted Vegetation Index 2 (Qi et al., 1994)."""

    def calcular(self, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
        termo = (2.0 * nir + 1.0) ** 2 - 8.0 * (nir - red)
        termo_seguro = np.maximum(termo, 0.0)
        res = (2.0 * nir + 1.0 - np.sqrt(termo_seguro)) / 2.0
        res[termo < 0] = self.NODATA_VALUE
        return res


INDICES_REGISTRADOS: Dict[str, Type[Indice]] = {
    "NDVI": NDVI,
    "SAVI": SAVI,
    "OSAVI": OSAVI,
    "MSAVI": MSAVI,
}


@register_index("NDVI")
class NDVIIndex:
    """Índice de Vegetação por Diferença Normalizada (NDVI)."""

    name: str = "NDVI"
    full_name: str = "Normalized Difference Vegetation Index"

    def compute(self, nir: np.ndarray, red: np.ndarray, **kwargs: object) -> np.ndarray:
        nir_f = nir.astype(np.float64)
        red_f = red.astype(np.float64)
        with np.errstate(divide="ignore", invalid="ignore"):
            denom = nir_f + red_f
            valid_mask = (denom != 0) & (~np.isnan(nir_f)) & (~np.isnan(red_f))
            ndvi = np.where(valid_mask, (nir_f - red_f) / denom, np.nan)
            return ndvi.astype(np.float32)

    def theoretical_bounds(self) -> tuple[float, float]:
        return (-1.0, 1.0)


@register_index("SAVI")
class SAVIIndex:
    """Índice de Vegetação Ajustado ao Solo (SAVI)."""

    name: str = "SAVI"
    full_name: str = "Soil-Adjusted Vegetation Index"

    def __init__(self, l_factor: float = 0.5) -> None:
        self.l_factor = float(l_factor)

    def compute(self, nir: np.ndarray, red: np.ndarray, **kwargs: object) -> np.ndarray:
        l = kwargs.get("l_factor", self.l_factor)
        nir_f = nir.astype(np.float64)
        red_f = red.astype(np.float64)
        with np.errstate(divide="ignore", invalid="ignore"):
            denom = nir_f + red_f + l
            valid_mask = (denom != 0) & (~np.isnan(nir_f)) & (~np.isnan(red_f))
            savi = np.where(valid_mask, ((nir_f - red_f) / denom) * (1.0 + l), np.nan)
            return savi.astype(np.float32)

    def theoretical_bounds(self) -> tuple[float, float]:
        return (-1.0, 1.0)


@register_index("OSAVI")
class OSAVIIndex:
    """Índice de Vegetação Ajustado ao Solo Otimizado (OSAVI)."""

    name: str = "OSAVI"
    full_name: str = "Optimized Soil-Adjusted Vegetation Index"

    def __init__(self, factor: float = 0.16) -> None:
        self.factor = float(factor)

    def compute(self, nir: np.ndarray, red: np.ndarray, **kwargs: object) -> np.ndarray:
        factor = kwargs.get("factor", self.factor)
        nir_f = nir.astype(np.float64)
        red_f = red.astype(np.float64)
        with np.errstate(divide="ignore", invalid="ignore"):
            denom = nir_f + red_f + factor
            valid_mask = (denom != 0) & (~np.isnan(nir_f)) & (~np.isnan(red_f))
            osavi = np.where(valid_mask, (nir_f - red_f) / denom, np.nan)
            return osavi.astype(np.float32)

    def theoretical_bounds(self) -> tuple[float, float]:
        return (-1.0, 1.0)


@register_index("MSAVI")
class MSAVIIndex:
    """Índice de Vegetação Ajustado ao Solo Modificado (MSAVI2)."""

    name: str = "MSAVI"
    full_name: str = "Modified Soil-Adjusted Vegetation Index 2"

    def compute(self, nir: np.ndarray, red: np.ndarray, **kwargs: object) -> np.ndarray:
        nir_f = nir.astype(np.float64)
        red_f = red.astype(np.float64)
        with np.errstate(divide="ignore", invalid="ignore"):
            term = 2.0 * nir_f + 1.0
            radicand = term**2 - 8.0 * (nir_f - red_f)
            radicand_clean = np.maximum(radicand, 0.0)
            msavi = (term - np.sqrt(radicand_clean)) / 2.0
            invalid = np.isnan(nir_f) | np.isnan(red_f)
            msavi = np.where(invalid, np.nan, msavi)
            return msavi.astype(np.float32)

    def theoretical_bounds(self) -> tuple[float, float]:
        return (-1.0, 1.0)
