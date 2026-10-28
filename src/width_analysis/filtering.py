"""
Módulo filtering.py: Filtro pós-processamento de medições de largura local.

Remove resultados anômalos causados por desvios angulares em curvas, esquinas
e artefatos de eixos mediais, sem modificar o cálculo geométrico fundamental.
"""

from typing import List, Tuple
import numpy as np
from src.width_analysis.measurement import WidthMeasurement
from src.width_analysis.utils import (
    MAX_WIDTH,
    SPIKE_RATIO,
    SPIKE_DIFF,
    MIN_WIDTH,
    WINDOW_DISTANCE,
)
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def filter_width_measurements(
    measurements: List[WidthMeasurement],
    max_width: float = MAX_WIDTH,
    spike_ratio: float = SPIKE_RATIO,
    spike_diff: float = SPIKE_DIFF,
    min_width: float = MIN_WIDTH,
    window_distance: float = WINDOW_DISTANCE,
) -> Tuple[List[WidthMeasurement], List[WidthMeasurement]]:
    """
    Aplica filtro determinístico posterior ao processamento nas medições de largura.

    Critérios de filtragem:
    1. Piso mínimo: Descarta larguras <= min_width (medições zeradas ou nulas).
    2. Teto físico: Descarta medições > max_width (teto de calçadas urbanas, padrão 6.0m).
    3. Disparidade local (Spike): Descarta pontos em curvas/esquinas cuja largura é
       desproporcional à mediana dos vizinhos no mesmo eixo
       (w > spike_ratio * local_med e (w - local_med) > spike_diff).

    Retorna:
        Tuple contendo (medições_filtradas_válidas, medições_anômalas_descartadas).
    """
    if not measurements:
        return [], []

    n = len(measurements)
    widths = np.array([m.width for m in measurements], dtype=float)
    dists = np.array([m.distance_along_axis for m in measurements], dtype=float)

    valid_mask = np.ones(n, dtype=bool)

    # 1. Filtro de piso mínimo (descarta medições zeradas ou negativas)
    valid_mask[widths <= min_width] = False

    # 2. Filtro de teto máximo físico (descarta aberrações que ultrapassam o limite de calçada urbana)
    valid_mask[widths > max_width] = False

    # 3. Filtro de disparidade local (spikes em curvas e quinas)
    for i in range(n):
        if not valid_mask[i]:
            continue

        w = widths[i]
        d = dists[i]

        # Seleciona vizinhos dentro da janela espacial de distância ao longo do eixo
        near_indices = np.where(np.abs(dists - d) <= window_distance)[0]

        # Considera apenas vizinhos preliminarmente válidos para a referência da mediana local
        candidate_widths = widths[near_indices]
        valid_neighbors = candidate_widths[(candidate_widths > min_width) & (candidate_widths <= max_width)]

        if len(valid_neighbors) > 1:
            local_med = float(np.median(valid_neighbors))
            if local_med > 0 and (w > spike_ratio * local_med) and ((w - local_med) > spike_diff):
                valid_mask[i] = False

    filtered_measurements = [m for idx, m in enumerate(measurements) if valid_mask[idx]]
    removed_outliers = [m for idx, m in enumerate(measurements) if not valid_mask[idx]]

    logger.info(
        f"[width_analysis] Filtro pós-processamento aplicado: "
        f"{len(removed_outliers)} medições anômalas removidas de {n} total "
        f"({len(filtered_measurements)} retidas / {len(filtered_measurements)/n*100:.1f}% válidas)."
    )

    if removed_outliers:
        sample_removed = [f"idx={idx}(w={m.width:.2f}m, dist={m.distance_along_axis:.1f}m)" for idx, m in enumerate(measurements) if not valid_mask[idx]][:5]
        logger.debug(f"[width_analysis] Exemplos de medições filtradas: {', '.join(sample_removed)}")

    return filtered_measurements, removed_outliers
