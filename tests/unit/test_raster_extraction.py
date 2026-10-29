import numpy as np
import geopandas as gpd
from rasterio.transform import from_origin
from shapely.geometry import Polygon
from src.preprocessing.candidate_mask import (
    extract_vacant_centroids_from_raster_data,
    extract_vacant_centroids_optimized,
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

    centroids_old = extract_vacant_centroids_from_raster_data(
        ndvi_array=ndvi_array,
        transform=transform,
        crs="EPSG:31984",
        sidewalk_gdf=sidewalk_gdf,
        max_ndvi=0.3,
    )

    centroids_opt = extract_vacant_centroids_optimized(
        ndvi_array=ndvi_array,
        transform=transform,
        crs="EPSG:31984",
        sidewalk_gdf=sidewalk_gdf,
        max_ndvi=0.3,
    )

    assert not centroids_old.empty
    assert not centroids_opt.empty
    assert len(centroids_old) == len(centroids_opt)

    # Verifica paridade exata de coordenadas e atributos
    assert np.allclose(centroids_old.geometry.x.values, centroids_opt.geometry.x.values)
    assert np.allclose(centroids_old.geometry.y.values, centroids_opt.geometry.y.values)
    assert np.allclose(centroids_old["ndvi"].values, centroids_opt["ndvi"].values)
    assert all(centroids_opt["ndvi"] < 0.3)
    assert all(centroids_opt["largura_calcada_m"] >= 1.5)


def test_extract_vacant_centroids_discard_narrow_sidewalk():
    """Testa se centroides em calçada estreita (< min_sidewalk_width) são descartados."""
    ndvi_array = np.array([[0.1, 0.2]], dtype=np.float32)
    transform = from_origin(365000, 7920000, 2.0, 2.0)
    sidewalk_poly = Polygon([
        (364990, 7919990), (365010, 7919990), (365010, 7920010), (364990, 7920010), (364990, 7919990)
    ])
    # Largura de calçada 1.2m < 1.5m
    sidewalk_gdf = gpd.GeoDataFrame({"largura_calcada_m": [1.2]}, geometry=[sidewalk_poly], crs="EPSG:31984")

    centroids_old = extract_vacant_centroids_from_raster_data(
        ndvi_array=ndvi_array,
        transform=transform,
        crs="EPSG:31984",
        sidewalk_gdf=sidewalk_gdf,
        max_ndvi=0.3,
        min_sidewalk_width=1.5,
    )
    centroids_opt = extract_vacant_centroids_optimized(
        ndvi_array=ndvi_array,
        transform=transform,
        crs="EPSG:31984",
        sidewalk_gdf=sidewalk_gdf,
        max_ndvi=0.3,
        min_sidewalk_width=1.5,
    )

    assert centroids_old.empty
    assert centroids_opt.empty

