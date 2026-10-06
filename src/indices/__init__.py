"""
Módulo de cálculo e análise comparativa de índices de vegetação multitemporais.
"""

from src.indices.base import (
    INDEX_REGISTRY,
    IndexResult,
    VegetationIndex,
    get_registered_index,
    list_registered_indices,
    register_index,
)
from src.indices.spectral import (
    Indice,
    NDVI,
    SAVI,
    OSAVI,
    MSAVI,
    INDICES_REGISTRADOS,
)
from src.indices.comparative_plot import render_comparative_figure
from src.indices.exporter import export_index_geotiff
from src.indices.normalization import (
    NormalizationMethod,
    normalize_index_array,
    normalize_minmax,
    normalize_theoretical,
)
from src.indices.pipeline import (
    VegetationIndicesPipeline,
    calculate_index_from_fused_raster,
    extract_city_and_date,
    find_multitemporal_images,
)
from src.indices.statistics import (
    ClassAreaStat,
    IndexAreaStats,
    compute_index_area_stats,
)
from src.indices.visualizer import (
    CLASS_BINS,
    CLASS_LABELS,
    apply_ghost_pixels,
    get_class_hex_colors,
    get_rdylgn_5_colormap,
)

__all__ = [
    "INDEX_REGISTRY",
    "IndexResult",
    "VegetationIndex",
    "register_index",
    "get_registered_index",
    "list_registered_indices",
    "Indice",
    "NDVI",
    "SAVI",
    "OSAVI",
    "MSAVI",
    "INDICES_REGISTRADOS",
    "NormalizationMethod",
    "normalize_index_array",
    "normalize_theoretical",
    "normalize_minmax",
    "apply_ghost_pixels",
    "get_rdylgn_5_colormap",
    "get_class_hex_colors",
    "CLASS_BINS",
    "CLASS_LABELS",
    "ClassAreaStat",
    "IndexAreaStats",
    "compute_index_area_stats",
    "export_index_geotiff",
    "render_comparative_figure",
    "VegetationIndicesPipeline",
    "calculate_index_from_fused_raster",
    "extract_city_and_date",
    "find_multitemporal_images",
]
