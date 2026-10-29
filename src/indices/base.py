"""
Módulo base e tipagem para cálculo extensível de índices de vegetação.

Utiliza o Registry / Strategy Pattern para permitir a inclusão dinâmica
de novos índices espectrais sem modificar o pipeline de processamento.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol, Type, TypeVar, runtime_checkable
import numpy as np


@dataclass(frozen=True)
class IndexResult:
    """Estrutura imutável com o resultado do cálculo de um índice espectral."""
    name: str
    full_name: str
    raw_array: np.ndarray
    normalized_array: np.ndarray
    nodata_mask: np.ndarray


@runtime_checkable
class VegetationIndex(Protocol):
    """Protocolo que define a interface padrão de um índice de vegetação."""
    name: str
    full_name: str

    def compute(self, nir: np.ndarray, red: np.ndarray, **kwargs: object) -> np.ndarray:
        """Calcula o índice espectral bruto a partir das bandas NIR e RED."""
        ...

    def theoretical_bounds(self) -> tuple[float, float]:
        """Retorna os limites teóricos (mínimo, máximo) para normalização física."""
        ...


# Catálogo global de índices registrados
INDEX_REGISTRY: dict[str, VegetationIndex] = {}

T = TypeVar("T", bound=Type[VegetationIndex] | VegetationIndex)


def register_index(name: str) -> Callable[[T], T]:
    """
    Decorador para registrar implementações de VegetationIndex no catálogo global.
    Pode ser aplicado em classes instanciáveis ou instâncias.
    """
    def decorator(cls_or_instance: T) -> T:
        if isinstance(cls_or_instance, type):
            instance = cls_or_instance()
        else:
            instance = cls_or_instance
        INDEX_REGISTRY[name.upper()] = instance
        return cls_or_instance
    return decorator


def get_registered_index(name: str) -> VegetationIndex:
    """Recupera um índice pelo identificador (case-insensitive)."""
    key = name.upper()
    if key not in INDEX_REGISTRY:
        raise KeyError(
            f"Índice '{name}' não está registrado. Disponíveis: {list(INDEX_REGISTRY.keys())}"
        )
    return INDEX_REGISTRY[key]


def list_registered_indices() -> list[str]:
    """Lista todos os nomes de índices registrados."""
    return list(INDEX_REGISTRY.keys())
