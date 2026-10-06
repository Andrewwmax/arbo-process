"""
Pacote src.analysis: Módulos de análises espaciais complementares, diagnósticos e mapas de prioridade.
"""

from src.analysis.sidewalk_statistics import (
    SidewalkStatsResult,
    compute_sidewalk_statistics,
)

__all__ = [
    "SidewalkStatsResult",
    "compute_sidewalk_statistics",
]
