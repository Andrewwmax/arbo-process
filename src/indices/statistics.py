"""
Módulo de estatísticas e quantificação espacial de áreas por classe de vegetação.

Calcula:
- Contagem de pixels por classe de cor.
- Área em metros quadrados (m²) e hectares (ha) usando a resolução espacial real.
- Distribuição percentual (%) das 5 classes para cada índice.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import numpy as np
import pandas as pd
from affine import Affine

from src.indices.visualizer import CLASS_BINS, CLASS_LABELS, get_class_hex_colors


@dataclass(frozen=True)
class ClassAreaStat:
    """Estatística espacial de uma classe de vegetação individual."""
    class_index: int
    label: str
    pixel_count: int
    area_m2: float
    area_ha: float
    percentage: float
    hex_color: str


@dataclass(frozen=True)
class IndexAreaStats:
    """Estatísticas espaciais consolidadas para um índice de vegetação."""
    index_name: str
    pixel_size_m: tuple[float, float]
    total_valid_pixels: int
    total_area_ha: float
    classes: list[ClassAreaStat]

    def to_dataframe(self) -> pd.DataFrame:
        """Exporta os dados estatísticos para um pandas DataFrame estruturado."""
        records = []
        for c in self.classes:
            records.append({
                "indice": self.index_name,
                "classe_idx": c.class_index,
                "classe_rotulo": c.label,
                "pixels": c.pixel_count,
                "area_m2": c.area_m2,
                "area_ha": c.area_ha,
                "porcentagem": c.percentage,
                "cor_hex": c.hex_color,
            })
        return pd.DataFrame.from_records(records)


def compute_index_area_stats(
    index_name: str,
    normalized_array: np.ndarray,
    transform: Affine | tuple[float, float] | None = None,
) -> IndexAreaStats:
    """
    Quantifica a área ocupada por cada uma das 5 classes do pattern RdYlGn.

    Args:
        index_name: Identificador do índice (ex.: 'NDVI', 'SAVI').
        normalized_array: Matriz com valores normalizados no intervalo [0.0, 1.0].
        transform: Matriz afim Affine ou tupla (res_x, res_y) em metros. Padrão 2.0m x 2.0m.

    Returns:
        IndexAreaStats com áreas em m², hectares e porcentagens.
    """
    if transform is None:
        pixel_width, pixel_height = 2.0, 2.0
    elif isinstance(transform, Affine):
        pixel_width = abs(float(transform.a))
        pixel_height = abs(float(transform.e))
    elif isinstance(transform, (tuple, list)) and len(transform) >= 2:
        pixel_width = abs(float(transform[0]))
        pixel_height = abs(float(transform[1]))
    else:
        pixel_width, pixel_height = 2.0, 2.0

    pixel_area_m2 = pixel_width * pixel_height

    # Máscara de pixels válidos (exclui NaNs/Infs)
    valid_mask = np.isfinite(normalized_array)
    valid_values = normalized_array[valid_mask]
    total_valid_pixels = int(np.sum(valid_mask))
    total_area_ha = (total_valid_pixels * pixel_area_m2) / 10_000.0

    hex_colors = get_class_hex_colors()
    class_stats: list[ClassAreaStat] = []

    for i in range(len(CLASS_BINS) - 1):
        low = CLASS_BINS[i]
        high = CLASS_BINS[i + 1]

        # Último intervalo é inclusivo à direita [0.8, 1.0]
        if i == len(CLASS_BINS) - 2:
            in_class = (valid_values >= low) & (valid_values <= high)
        else:
            in_class = (valid_values >= low) & (valid_values < high)

        count = int(np.sum(in_class))
        area_m2 = count * pixel_area_m2
        area_ha = area_m2 / 10_000.0
        pct = (count / total_valid_pixels * 100.0) if total_valid_pixels > 0 else 0.0

        class_stats.append(
            ClassAreaStat(
                class_index=i + 1,
                label=CLASS_LABELS[i],
                pixel_count=count,
                area_m2=round(area_m2, 2),
                area_ha=round(area_ha, 4),
                percentage=round(pct, 2),
                hex_color=hex_colors[i],
            )
        )

    return IndexAreaStats(
        index_name=index_name,
        pixel_size_m=(pixel_width, pixel_height),
        total_valid_pixels=total_valid_pixels,
        total_area_ha=round(total_area_ha, 4),
        classes=class_stats,
    )
