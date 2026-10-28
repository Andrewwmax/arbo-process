"""
Testes unitários para InfraLayers e load_infrastructure (Item 3.05 / M4, M5).
"""

from pathlib import Path
import geopandas as gpd
from shapely.geometry import Point, LineString
import pytest

from src.config import DEFAULT_CRS
from src.infrastructure.loader import InfraLayers, load_infrastructure


def test_infra_layers_consolidation_and_counts(tmp_path: Path):
    """Testa propriedades consolidadas e inventário numérico do InfraLayers."""
    p1 = Point(300000, 7800000)
    p2 = Point(300010, 7800010)
    line1 = LineString([(300000, 7800000), (300020, 7800000)])
    line2 = LineString([(300000, 7800010), (300020, 7800010)])

    postes = gpd.GeoDataFrame({"id": [1]}, geometry=[p1], crs=DEFAULT_CRS)
    bt = gpd.GeoDataFrame({"id": [2]}, geometry=[line1], crs=DEFAULT_CRS)
    mt = gpd.GeoDataFrame({"id": [3]}, geometry=[line2], crs=DEFAULT_CRS)
    agua = gpd.GeoDataFrame({"id": [4]}, geometry=[line1], crs=DEFAULT_CRS)
    esgoto = gpd.GeoDataFrame({"id": [5]}, geometry=[line2], crs=DEFAULT_CRS)
    gas = gpd.GeoDataFrame({"id": [6]}, geometry=[line1], crs=DEFAULT_CRS)
    bueiro = gpd.GeoDataFrame({"id": [7]}, geometry=[p2], crs=DEFAULT_CRS)

    infra = InfraLayers(
        postes=postes,
        tensao_bt=bt,
        tensao_mt=mt,
        agua=agua,
        esgoto=esgoto,
        gas=gas,
        bueiro=bueiro,
    )

    # 1. Fiação consolidada (BT + MT)
    assert infra.fiacao is not None
    assert len(infra.fiacao) == 2

    # 2. Tubulação (Água + Esgoto)
    assert infra.tubulacao is not None
    assert len(infra.tubulacao) == 2

    # 3. All pipes (Água + Esgoto + Gás)
    assert infra.all_pipes is not None
    assert len(infra.all_pipes) == 3

    # 4. Summary counts
    counts = infra.get_summary_counts()
    assert counts["postes"] == 1
    assert counts["tensao_bt"] == 1
    assert counts["tensao_mt"] == 1
    assert counts["fiacao_total"] == 2
    assert counts["bueiro"] == 1
    assert counts["agua"] == 1
    assert counts["esgoto"] == 1
    assert counts["gas"] == 1


def test_infra_layers_build_buffers_and_vectors(tmp_path: Path):
    """Testa geração de buffers de exclusão e camadas de visualização."""
    p = Point(300000, 7800000)
    line = LineString([(300000, 7800000), (300020, 7800000)])

    postes = gpd.GeoDataFrame({"id": [1]}, geometry=[p], crs=DEFAULT_CRS)
    bt = gpd.GeoDataFrame({"id": [2]}, geometry=[line], crs=DEFAULT_CRS)
    bueiro = gpd.GeoDataFrame({"id": [3]}, geometry=[p], crs=DEFAULT_CRS)

    infra = InfraLayers(postes=postes, tensao_bt=bt, bueiro=bueiro)

    # Buffers
    buffers = infra.build_exclusion_buffers(
        buffer_poste=1.5,
        buffer_fiacao=1.5,
        buffer_bueiro=5.0,
    )
    assert "poste" in buffers
    assert "bueiro" in buffers
    assert "fiacao" in buffers
    assert "tubulacao" not in buffers  # Não configurado
    assert "gas" not in buffers

    # Visualização
    lines_gdf = infra.build_infra_lines()
    assert lines_gdf is not None
    assert len(lines_gdf) == 1
    assert lines_gdf["tipo_rede"].iloc[0] == "BT"

    points_gdf = infra.build_infra_points()
    assert points_gdf is not None
    assert len(points_gdf) == 2
    assert set(points_gdf["tipo_elemento"]) == {"Poste", "Bueiro"}


def test_load_infrastructure_from_paths(tmp_path: Path):
    """Testa leitura única e segura a partir do dicionário de caminhos."""
    p_file = tmp_path / "postes.gpkg"
    b_file = tmp_path / "bueiro.gpkg"

    p_gdf = gpd.GeoDataFrame({"id": [1]}, geometry=[Point(300000, 7800000)], crs=DEFAULT_CRS)
    p_gdf.to_file(p_file, driver="GPKG")
    p_gdf.to_file(b_file, driver="GPKG")

    paths = {
        "postes_gpkg": str(p_file),
        "bueiro_gpkg": str(b_file),
        "tensao_bt_gpkg": None,
        "tensao_mt_gpkg": None,
        "agua_gpkg": None,
        "esgoto_gpkg": None,
        "gas_gpkg": None,
    }

    infra = load_infrastructure(paths, expected_crs=DEFAULT_CRS)
    assert infra.postes is not None
    assert len(infra.postes) == 1
    assert infra.bueiro is not None
    assert len(infra.bueiro) == 1
    assert infra.tensao_bt is None
    assert infra.fiacao is None
