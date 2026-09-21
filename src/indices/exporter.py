"""
Módulo de exportação de rasters GeoTIFF dos índices de vegetação calculados.

Gera arquivos GeoTIFF de alta fidelidade compatíveis com QGIS/ArcGIS,
preservando metadados espaciais (CRS, Transform Afim, Dtype float32, NoData)
e aplicando compressão DEFLATE/LZW otimizada.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import rasterio
from rasterio.profiles import DefaultGTiffProfile

from src.indices.base import IndexResult


def export_index_geotiff(
    result: IndexResult,
    reference_profile: dict,
    output_path: Path | str,
    export_normalized: bool = True,
    nodata_value: float = -9999.0,
) -> Path:
    """
    Grava a matriz do índice em arquivo GeoTIFF georreferenciado.

    Args:
        result: Estrutura IndexResult com arrays brutos e normalizados.
        reference_profile: Metadados do dataset rasterio de origem.
        output_path: Caminho de gravação do arquivo .tif.
        export_normalized: Se True, exporta o array normalizado [0, 1]. Se False, o bruto.
        nodata_value: Valor sentinela para NoData.

    Returns:
        Path do arquivo salvo.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    data = result.normalized_array if export_normalized else result.raw_array
    data_out = np.where(np.isnan(data), nodata_value, data).astype(np.float32)

    # Constrói um profile estritamente limpo e padronizado para 1 banda float32
    height, width = data.shape
    profile = {
        "driver": "GTiff",
        "count": 1,
        "dtype": "float32",
        "nodata": nodata_value,
        "width": width,
        "height": height,
        "crs": reference_profile.get("crs"),
        "transform": reference_profile.get("transform"),
        "compress": "deflate",
    }

    with rasterio.open(output_path, "w", **profile) as dst:
        dst.write(data_out, 1)
        dst.set_band_description(1, f"{result.name} ({'Normalizado' if export_normalized else 'Bruto'})")

    return output_path
