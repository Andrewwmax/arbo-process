"""
Módulo de visualização cartográfica, escalas e injeção de Ghost Pixels.

Implementa:
- Injeção controlada de Ghost Pixels (0, 0) = 0.0 e (-1, -1) = 1.0 para calibração de escala.
- Colormap RdYlGn discretizado estritamente em 5 classes temáticas.
- BoundaryNorm e mapeamento de cores hexadecimais compartilhadas para gráficos.
"""

from __future__ import annotations

from typing import Any
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np


# Limiares padronizados das 5 classes no domínio normalizado [0.0, 1.0]
CLASS_BINS: list[float] = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
CLASS_LABELS: list[str] = [
    "0.0 – 0.2: Não Vegetado / Solo",
    "0.2 – 0.4: Vegetação Rala / Esparsa",
    "0.4 – 0.6: Vegetação Moderada",
    "0.6 – 0.8: Vegetação Densa",
    "0.8 – 1.0: Vegetação Muito Densa",
]
CLASS_SHORT_LABELS: list[str] = [
    "0.0 – 0.2",
    "0.2 – 0.4",
    "0.4 – 0.6",
    "0.6 – 0.8",
    "0.8 – 1.0",
]


def apply_ghost_pixels(norm_matrix: np.ndarray) -> np.ndarray:
    """
    Injeta valores 'ghost' para calibração cartográfica absoluta:
    - O primeiro pixel (0, 0) recebe 0.0 (mínimo absoluto).
    - O último pixel (-1, -1) recebe 1.0 (máximo absoluto).

    Esta operação é realizada em uma cópia e serve exclusivamente para renderização.
    """
    display_matrix = norm_matrix.copy()
    display_matrix[0, 0] = 0.0
    display_matrix[-1, -1] = 1.0
    return display_matrix


def get_rdylgn_5_colormap() -> tuple[mcolors.Colormap, mcolors.BoundaryNorm]:
    """
    Retorna o colormap RdYlGn amostrado em exatamente 5 classes discretas
    e seu respectivo BoundaryNorm fatiado de 0.0 a 1.0.
    """
    base_cmap = plt.get_cmap("RdYlGn")
    cmap = base_cmap.resampled(5).with_extremes(bad=(0.83, 0.83, 0.83, 0.0))  # NoData transparente
    norm = mcolors.BoundaryNorm(CLASS_BINS, ncolors=5)
    return cmap, norm


def get_class_hex_colors() -> list[str]:
    """Retorna as 5 cores hexadecimais exatas do colormap RdYlGn discretizado."""
    cmap, _ = get_rdylgn_5_colormap()
    # Amostra no centro de cada bin
    centers = [0.1, 0.3, 0.5, 0.7, 0.9]
    return [mcolors.to_hex(cmap(val)) for val in centers]
