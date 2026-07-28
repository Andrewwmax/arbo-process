import pytest
import geopandas as gpd
from shapely.geometry import Point
from src.preprocessing.spatial_clustering import (
    cluster_vacant_centroids,
    consolidate_cluster_representatives,
)


def test_dbscan_clustering_groups_nearby_points():
    """Garante que pontos candidatos em um raio menor que 20m são agrupados no mesmo cluster."""
    # 5 pontos situados a cada 2 metros ao longo do eixo X (X = 0, 2, 4, 6, 8)
    points = [Point(x, 0) for x in range(0, 10, 2)]
    gdf = gpd.GeoDataFrame({
        "ndvi": [0.1, 0.15, 0.2, 0.12, 0.18],
        "largura_calcada_m": [2.5, 2.5, 3.0, 2.5, 2.5],
    }, geometry=points, crs="EPSG:31984")

    clustered_gdf = cluster_vacant_centroids(gdf, eps=20.0, min_samples=1)

    assert "cluster_id" in clustered_gdf.columns
    # Como todos os pontos distam entre si menos de 20m, todos devem pertencer ao mesmo cluster_id (ex: 0)
    unique_clusters = clustered_gdf["cluster_id"].unique()
    assert len(unique_clusters) == 1


def test_consolidate_cluster_representatives_selects_one_point_per_cluster():
    """Garante a seleção de estritamente 1 ponto representativo por cluster."""
    points = [Point(x, 0) for x in range(0, 10, 2)]
    gdf = gpd.GeoDataFrame({
        "ndvi": [0.1, 0.15, 0.2, 0.12, 0.18],
        "largura_calcada_m": [2.5, 2.5, 3.0, 2.5, 2.5],
    }, geometry=points, crs="EPSG:31984")

    clustered_gdf = cluster_vacant_centroids(gdf, eps=20.0, min_samples=1)
    consolidated_gdf = consolidate_cluster_representatives(clustered_gdf)

    # 5 pontos agrupados devem resultar em estritamente 1 ponto consolidado de cova
    assert len(consolidated_gdf) == 1
    # O ponto selecionado como medoide mais próximo do centro (X=4, Y=0) com largura 3.0m
    assert consolidated_gdf.iloc[0]["largura_calcada_m"] == 3.0
