import os
import numpy as np
import pytest
import geopandas as gpd
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Polygon, Point
from src.preprocessing.candidate_mask import (
    extract_vacant_centroids_from_raster_data,
    filter_vacant_centroids,
)


def test_extract_vacant_centroids_from_raster_data():
    """Testa a conversão de matriz NDVI e transformação affine em GeoDataFrame de centroides."""
    # Matriz 3x3 de teste: (0,0)->0.1 (Vago), (0,1)->0.6 (Dossel), (0,2)->0.2 (Vago)
    ndvi_array = np.array([
        [0.1, 0.6, 0.2],
        [0.8, -0.2, 0.0],
        [0.15, 0.4, 0.25],
    ], dtype=np.float32)

    # Origem UTM em (365000, 7920000) com resolução de 2m
    transform = from_origin(365000, 7920000, 2.0, 2.0)
    
    # Polígono cobrindo a área da matriz com largura 2.5m
    sidewalk_poly = Polygon([
        (364990, 7919990), (365010, 7919990), (365010, 7920010), (364990, 7920010), (364990, 7919990)
    ])
    sidewalk_gdf = gpd.GeoDataFrame({"largura_calcada_m": [2.5]}, geometry=[sidewalk_poly], crs="EPSG:31984")

    centroids_gdf = extract_vacant_centroids_from_raster_data(
        ndvi_array=ndvi_array,
        transform=transform,
        crs="EPSG:31984",
        sidewalk_gdf=sidewalk_gdf,
        max_ndvi=0.3,
    )

    assert not centroids_gdf.empty
    assert "ndvi" in centroids_gdf.columns
    assert "largura_calcada_m" in centroids_gdf.columns
    assert all(centroids_gdf["ndvi"] < 0.3)
    assert all(centroids_gdf["largura_calcada_m"] >= 1.5)
