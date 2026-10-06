"""
Pacote src.analysis: Módulos de análises espaciais complementares, diagnósticos e mapas de prioridade.
"""

from src.analysis.sidewalk_statistics import (
    SidewalkStatsResult,
    compute_sidewalk_statistics,
    format_statistics_table,
    export_sidewalk_statistics_artifacts,
)

__all__ = [
    "SidewalkStatsResult",
    "compute_sidewalk_statistics",
    "format_statistics_table",
    "export_sidewalk_statistics_artifacts",
]
