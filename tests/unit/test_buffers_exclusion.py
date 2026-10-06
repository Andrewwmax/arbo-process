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


def test_apply_decision_matrix_exclusions_gas():
    from src.config import BUFFER_GAS_M
    assert BUFFER_GAS_M == 3.0

    pt1 = Point(10.0, 10.0)
    pt2 = Point(20.0, 10.0)
    centroids = gpd.GeoDataFrame(
        {"me_p": [90.0, 85.0]},
        geometry=[pt1, pt2],
        crs="EPSG:31984",
    )
    gas_line = LineString([(10.0, 8.0), (10.0, 15.0)])
    gas_gdf = gpd.GeoDataFrame(geometry=[gas_line], crs="EPSG:31984")
    gas_buffer = generate_exclusion_buffers(gas_gdf, buffer_radius_m=BUFFER_GAS_M)

    res = apply_decision_matrix_exclusions(
        centroids_gdf=centroids,
        buffer_gdfs={"gas": gas_buffer},
    )

    # pt1 colide com buffer de gás (distância 0m < 3.0m) -> me_p = 0
    assert res.loc[0, "colisao_gas"] == 0
    assert res.loc[0, "me_p"] == 0.0
    assert res.loc[0, "me_p_bruto"] == 90.0

    # pt2 distante (10m > 3.0m) -> me_p mantido
    assert res.loc[1, "colisao_gas"] == 1
    assert res.loc[1, "me_p"] == 85.0
    assert res.loc[1, "me_p_bruto"] == 85.0


def test_save_decision_matrix_artifact_with_infrastructure(tmp_path):
    import pyogrio
    from src.decision_matrix.buffers_exclusion import save_decision_matrix_artifact

    centroids = gpd.GeoDataFrame(
        {"me_p": [0.0, 75.0], "colisao_gas": [0, 1]},
        geometry=[Point(10, 10), Point(20, 20)],
        crs="EPSG:31984",
    )
    gas_buf = gpd.GeoDataFrame(geometry=[Point(10, 10).buffer(3.0)], crs="EPSG:31984")
    post_buf = gpd.GeoDataFrame(geometry=[Point(15, 15).buffer(1.5)], crs="EPSG:31984")
    infra_lines = gpd.GeoDataFrame(
        {"tipo_rede": ["Gas", "Agua"]},
        geometry=[LineString([(10, 0), (10, 20)]), LineString([(0, 5), (20, 5)])],
        crs="EPSG:31984",
    )
    infra_points = gpd.GeoDataFrame(
        {"tipo_elemento": ["Poste"]},
        geometry=[Point(15, 15)],
        crs="EPSG:31984",
    )

    out_file = save_decision_matrix_artifact(
        centroids_gdf=centroids,
        buffers_dict={"gas": gas_buf, "poste": post_buf},
        municipio_slug="teste_municipio",
        output_dir=str(tmp_path),
        spectral_index="NDVI",
        infra_lines_gdf=infra_lines,
        infra_points_gdf=infra_points,
    )

    layer_tuples = pyogrio.list_layers(out_file)
    layers = [lt[0] for lt in layer_tuples]
    assert "centroides_avaliados" in layers
    assert "buffer_gas" in layers
    assert "buffer_poste" in layers
    assert "infraestrutura_linhas" in layers
    assert "infraestrutura_pontos" in layers

