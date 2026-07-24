import pytest
import geopandas as gpd
from shapely.geometry import Polygon, Point
from src.preprocessing.candidate_mask import (
    filter_vacant_centroids,
    extract_sidewalk_width,
)


def test_extract_sidewalk_width():
    sidewalk_poly = Polygon([(0, 0), (3, 0), (3, 10), (0, 10), (0, 0)])
    gdf = gpd.GeoDataFrame({"id": [1]}, geometry=[sidewalk_poly], crs="EPSG:31984")
    
    width = extract_sidewalk_width(gdf.geometry.iloc[0])
    assert pytest.approx(width, abs=0.1) == 3.0


def test_filter_vacant_centroids():
    pt1 = Point(1.0, 1.0)
    pt2 = Point(5.0, 5.0)
    pt3 = Point(9.0, 9.0)

    centroids_gdf = gpd.GeoDataFrame(
        {
            "ndvi": [0.1, 0.6, 0.1],
            "largura_calcada_m": [2.0, 2.0, 1.0],
        },
        geometry=[pt1, pt2, pt3],
        crs="EPSG:31984",
    )

    filtered_gdf = filter_vacant_centroids(centroids_gdf)

    assert len(filtered_gdf) == 1
    assert filtered_gdf.geometry.iloc[0] == pt1
    assert filtered_gdf["ndvi"].iloc[0] == 0.1
    assert filtered_gdf["largura_calcada_m"].iloc[0] == 2.0
