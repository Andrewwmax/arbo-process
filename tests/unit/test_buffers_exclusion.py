import pytest
import geopandas as gpd
from shapely.geometry import Point, LineString
from src.decision_matrix.buffers_exclusion import (
    generate_exclusion_buffers,
    apply_decision_matrix_exclusions,
)
from src.config import BUFFER_POSTE_M, BUFFER_FIACAO_M


def test_generate_exclusion_buffers():
    post_gdf = gpd.GeoDataFrame(geometry=[Point(10, 10)], crs="EPSG:31984")
    buffer_gdf = generate_exclusion_buffers(post_gdf, buffer_radius_m=BUFFER_POSTE_M)
    
    assert len(buffer_gdf) == 1
    assert pytest.approx(buffer_gdf.geometry.iloc[0].area, abs=0.1) == 3.14159 * (1.5 ** 2)


def test_apply_decision_matrix_exclusions():
    pt1 = Point(10.5, 10.0)
    pt2 = Point(15.0, 10.0)
    
    centroids_gdf = gpd.GeoDataFrame(
        {"me_p": [80.0, 80.0], "colisao_poste": [1, 1]},
        geometry=[pt1, pt2],
        crs="EPSG:31984",
    )
    
    posts_gdf = gpd.GeoDataFrame(geometry=[Point(10, 10)], crs="EPSG:31984")
    post_buffers = generate_exclusion_buffers(posts_gdf, buffer_radius_m=BUFFER_POSTE_M)
    
    result_gdf = apply_decision_matrix_exclusions(
        centroids_gdf=centroids_gdf,
        buffer_gdfs={"poste": post_buffers},
    )
    
    assert result_gdf.loc[0, "me_p"] == 0.0
    assert result_gdf.loc[0, "colisao_poste"] == 0
    
    assert result_gdf.loc[1, "me_p"] == 80.0
    assert result_gdf.loc[1, "colisao_poste"] == 1
