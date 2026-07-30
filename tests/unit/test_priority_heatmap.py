import os
import pytest
import numpy as np
import rasterio
from rasterio.transform import from_origin
import geopandas as gpd
from shapely.geometry import Point

from src.analysis.priority_heatmap import (
    compute_inverted_ndvi,
    compute_focal_statistics,
    compute_priority_index,
    generate_priority_heatmap_raster,
    export_priority_heatmap_vector,
)


def test_compute_inverted_ndvi():
    """Garante a inversão matemática EI = 1.0 - NDVI."""
    ndvi = np.array([[0.2, 0.8], [-0.1, np.nan]], dtype=np.float32)
    ei = compute_inverted_ndvi(ndvi)

    assert pytest.approx(ei[0, 0], abs=1e-4) == 0.8
    assert pytest.approx(ei[0, 1], abs=1e-4) == 0.2
    assert pytest.approx(ei[1, 0], abs=1e-4) == 1.1
    assert np.isnan(ei[1, 1])


def test_compute_focal_statistics_and_priority_index():
    """Testa o cálculo da média focal, desvio padrão focal e índice de prioridade normalizado (0.0 a 1.0)."""
    ei = np.array([
        [0.8, 0.8, 0.8, 0.1, 0.1],
        [0.8, 0.9, 0.8, 0.1, 0.1],
        [0.8, 0.8, 0.8, 0.1, 0.1],
        [0.2, 0.2, 0.2, 0.1, 0.1],
        [0.2, 0.2, 0.2, 0.1, 0.1],
    ], dtype=np.float32)

    ei_mean, ei_std = compute_focal_statistics(ei, window_size=3)
    priority = compute_priority_index(ei_mean, ei_std)

    assert priority.shape == ei.shape
    # O valor do índice de prioridade deve estar estritamente no intervalo [0.0, 1.0]
    valid_p = priority[~np.isnan(priority)]
    assert np.min(valid_p) >= 0.0
    assert np.max(valid_p) <= 1.0


def test_generate_priority_heatmap_raster(tmp_path):
    """Testa a geração do arquivo GeoTIFF de prioridade preservando georreferenciamento."""
    transform = from_origin(360000, 7900000, 2.0, 2.0)
    crs = "EPSG:31984"
    ndvi_data = np.ones((10, 10), dtype=np.float32) * 0.2

    input_tif = str(tmp_path / "input_ndvi.tif")
    with rasterio.open(
        input_tif,
        "w",
        driver="GTiff",
        height=10,
        width=10,
        count=1,
        dtype=np.float32,
        crs=crs,
        transform=transform,
        nodata=np.nan,
    ) as dst:
        dst.write(ndvi_data, 1)

    output_tif = str(tmp_path / "mapa_prioridade_teste.tif")
    res_path = generate_priority_heatmap_raster(input_tif, output_tif, window_size=3)

    assert os.path.exists(res_path)

    with rasterio.open(res_path) as out_ds:
        assert out_ds.crs.to_string() == crs
        assert out_ds.transform == transform
        assert out_ds.width == 10
        assert out_ds.height == 10
