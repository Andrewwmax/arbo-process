import pytest
import numpy as np
import geopandas as gpd
from shapely.geometry import Point, LineString
from src.metrics.spatial_metric import (
    compute_nearest_distance,
    compute_nearest_distance_optimized,
)
from src.config import SENTINEL_NO_LAYER_DISTANCE


def test_nearest_distance_line_van_comparison():
    """
    Testa a correção C1: para uma linha de 2 vértices (vão de fiação),
    compute_nearest_distance (vértices) superestima a distância no meio do vão,
    enquanto compute_nearest_distance_optimized (STRtree) mede a distância real perpendicular.
    """
    # Linha de fiação de 20m com apenas 2 vértices: (0, 0) e (20, 0)
    line = LineString([(0, 0), (20, 0)])
    target_gdf = gpd.GeoDataFrame(geometry=[line], crs="EPSG:31984")

    # Ponto no meio do vão a 2 metros de distância perpendicular: (10, 2)
    point = Point(10, 2)
    points_gdf = gpd.GeoDataFrame(geometry=[point], crs="EPSG:31984")

    dist_old = compute_nearest_distance(points_gdf, target_gdf)
    dist_opt = compute_nearest_distance_optimized(points_gdf, target_gdf)

    # Distância exata perpendicular é 2.0
    assert pytest.approx(dist_opt[0], abs=1e-4) == 2.0

    # Distância ao vértice mais próximo é sqrt(10^2 + 2^2) = 10.198m
    expected_vertex_dist = np.hypot(10, 2)
    assert pytest.approx(dist_old[0], abs=1e-3) == expected_vertex_dist

    # A métrica antiga inflaciona a distância em vãos de fiação
    assert dist_old[0] > dist_opt[0] * 5.0


def test_nearest_distance_empty_targets():
    """Garante retorno de sentinela quando a camada alvo for nula ou vazia."""
    points_gdf = gpd.GeoDataFrame(geometry=[Point(10, 10)], crs="EPSG:31984")

    # None
    dists_none = compute_nearest_distance_optimized(points_gdf, None)
    assert dists_none[0] == SENTINEL_NO_LAYER_DISTANCE

    # Empty
    empty_gdf = gpd.GeoDataFrame(geometry=[], crs="EPSG:31984")
    dists_empty = compute_nearest_distance_optimized(points_gdf, empty_gdf)
    assert dists_empty[0] == SENTINEL_NO_LAYER_DISTANCE


def test_nearest_distance_crs_validation():
    """Garante que GeoDataFrames não projetados (ex: WGS84 graus) lancem erro descritivo."""
    points_geo = gpd.GeoDataFrame(geometry=[Point(-40.3, -20.3)], crs="EPSG:4326")
    target_proj = gpd.GeoDataFrame(geometry=[Point(365000, 7920000)], crs="EPSG:31984")

    with pytest.raises(ValueError, match="CRS métrico projetado"):
        compute_nearest_distance_optimized(points_geo, target_proj)

    points_proj = gpd.GeoDataFrame(geometry=[Point(365000, 7920000)], crs="EPSG:31984")
    target_geo = gpd.GeoDataFrame(geometry=[Point(-40.3, -20.3)], crs="EPSG:4326")

    with pytest.raises(ValueError, match="CRS métrico projetado"):
        compute_nearest_distance_optimized(points_proj, target_geo)
