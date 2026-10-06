"""
Testes unitários para o módulo de estatísticas de calçadas (src/analysis/sidewalk_statistics.py).
"""

import tempfile
import json
from pathlib import Path
import geopandas as gpd
from shapely.geometry import Point, LineString, Polygon
import pytest

from src.analysis.sidewalk_statistics import (
    SidewalkStatsResult,
    compute_sidewalk_statistics,
    format_statistics_table,
    export_sidewalk_statistics_artifacts,
)


def test_compute_sidewalk_statistics_empty_inputs():
    """Valida comportamento defensivo para GeoDataFrames nulos ou vazios."""
    res_none = compute_sidewalk_statistics(pts_gdf=None)
    assert res_none.total_measurements == 0
    assert res_none.total_linear_meters == 0.0
    assert res_none.total_linear_km == 0.0
    assert res_none.real_sidewalks_measurements == 0
    assert res_none.less_than_real_measurements == 0
    assert res_none.accessible_sidewalks_measurements == 0

    empty_gdf = gpd.GeoDataFrame(columns=["largura_m", "geometry"], crs="EPSG:31984")
    res_empty = compute_sidewalk_statistics(pts_gdf=empty_gdf)
    assert res_empty.total_measurements == 0
    assert res_empty.real_sidewalks_measurements == 0


def test_compute_sidewalk_statistics_synthetic_distribution():
    """Valida cálculos exatos de contagem, extensão linear e porcentagens."""
    # 10 amostras: 3 com L < 1.0m, 2 com 1.0 <= L < 1.5m, 5 com L >= 1.5m
    widths = [0.6, 0.8, 0.9, 1.1, 1.3, 1.5, 2.0, 2.2, 2.5, 3.0]
    pts_gdf = gpd.GeoDataFrame(
        {"largura_m": widths},
        geometry=[Point(i * 2.0, 0) for i in range(len(widths))],
        crs="EPSG:31984",
    )

    res = compute_sidewalk_statistics(
        pts_gdf=pts_gdf,
        min_real_width=1.0,
        min_accessible_width=1.5,
        sample_distance=2.0,
    )

    assert res.total_measurements == 10
    # 10 amostras * 2.0m = 20.0m
    assert res.total_linear_meters == 20.0
    assert res.total_linear_km == 0.020

    # < 1.0m: 3 amostras (0.6, 0.8, 0.9)
    assert res.less_than_real_measurements == 3
    assert res.less_than_real_linear_meters == 6.0
    assert res.less_than_real_pct == 30.0

    # >= 1.0m: 7 amostras
    assert res.real_sidewalks_measurements == 7
    assert res.real_sidewalks_linear_meters == 14.0
    assert res.real_sidewalks_pct == 70.0

    # >= 1.5m: 5 amostras (1.5, 2.0, 2.2, 2.5, 3.0)
    assert res.accessible_sidewalks_measurements == 5
    assert res.accessible_sidewalks_linear_meters == 10.0
    assert res.accessible_sidewalks_pct == 50.0

    # Métricas descritivas da calçada real (>= 1.0m: 1.1, 1.3, 1.5, 2.0, 2.2, 2.5, 3.0)
    assert res.min_width == 1.1
    assert res.max_width == 3.0
    assert res.median_width == 2.0
    assert res.mean_width == round((1.1 + 1.3 + 1.5 + 2.0 + 2.2 + 2.5 + 3.0) / 7, 2)


def test_compute_sidewalk_statistics_with_centerline():
    """Valida proporção linear ancorada no comprimento real do eixo central."""
    # Linha central com 500 metros
    line = LineString([(0, 0), (500, 0)])
    centerline_gdf = gpd.GeoDataFrame(
        {"comprimento_m": [500.0]},
        geometry=[line],
        crs="EPSG:31984",
    )

    # 100 pontos: 20 com L=0.8m (<1.0m) e 80 com L=1.8m (>=1.0m)
    widths = [0.8] * 20 + [1.8] * 80
    pts_gdf = gpd.GeoDataFrame(
        {"largura_m": widths},
        geometry=[Point(i * 5.0, 0) for i in range(len(widths))],
        crs="EPSG:31984",
    )

    res = compute_sidewalk_statistics(
        pts_gdf=pts_gdf,
        centerline_gdf=centerline_gdf,
        min_real_width=1.0,
        min_accessible_width=1.5,
    )

    assert res.total_linear_meters == 500.0
    assert res.total_linear_km == 0.5
    assert res.less_than_real_measurements == 20
    assert res.less_than_real_linear_meters == 100.0
    assert res.less_than_real_pct == 20.0

    assert res.real_sidewalks_measurements == 80
    assert res.real_sidewalks_linear_meters == 400.0
    assert res.real_sidewalks_pct == 80.0

    assert res.accessible_sidewalks_measurements == 80
    assert res.accessible_sidewalks_linear_meters == 400.0
    assert res.accessible_sidewalks_pct == 80.0


def test_compute_sidewalk_statistics_all_below_or_above():
    """Valida limites onde todas as calçadas são virtuais (<1.0m) ou todas são acessíveis."""
    # Caso 1: Todas < 1.0m
    pts_all_low = gpd.GeoDataFrame(
        {"largura_m": [0.5, 0.7, 0.9]},
        geometry=[Point(0, 0), Point(1, 0), Point(2, 0)],
        crs="EPSG:31984",
    )
    res_low = compute_sidewalk_statistics(pts_all_low, min_real_width=1.0, sample_distance=2.0)
    assert res_low.less_than_real_measurements == 3
    assert res_low.real_sidewalks_measurements == 0
    assert res_low.accessible_sidewalks_measurements == 0
    assert res_low.mean_width == 0.0

    # Caso 2: Todas >= 1.5m
    pts_all_high = gpd.GeoDataFrame(
        {"largura_m": [1.6, 2.0, 2.5]},
        geometry=[Point(0, 0), Point(1, 0), Point(2, 0)],
        crs="EPSG:31984",
    )
    res_high = compute_sidewalk_statistics(pts_all_high, min_real_width=1.0, min_accessible_width=1.5, sample_distance=2.0)
    assert res_high.less_than_real_measurements == 0
    assert res_high.real_sidewalks_measurements == 3
    assert res_high.accessible_sidewalks_measurements == 3
    assert res_high.real_sidewalks_pct == 100.0
    assert res_high.accessible_sidewalks_pct == 100.0


def test_format_statistics_table():
    """Valida que a formatação em texto contém todas as seções e títulos essenciais."""
    widths = [0.8, 1.2, 1.6, 2.0]
    pts_gdf = gpd.GeoDataFrame(
        {"largura_m": widths},
        geometry=[Point(i, 0) for i in range(len(widths))],
        crs="EPSG:31984",
    )
    stats = compute_sidewalk_statistics(pts_gdf, min_real_width=1.0, sample_distance=2.0)
    table_text = format_statistics_table(stats, municipio_slug="linhares")

    assert "ESTATÍSTICAS DA MALHA DE CALÇADAS URBANAS" in table_text
    assert "LINHARES" in table_text
    assert "Sem calçada física (< 1.0m)" in table_text
    assert "Calçadas reais (>= 1.0m)" in table_text
    assert "Acessíveis / Aptas (>= 1.5m)" in table_text
    assert "Métricas descritivas das calçadas reais" in table_text


def test_export_sidewalk_statistics_artifacts():
    """Valida geração de arquivos físicos TXT e JSON no diretório de saída."""
    widths = [0.5, 1.5, 2.0]
    pts_gdf = gpd.GeoDataFrame(
        {"largura_m": widths},
        geometry=[Point(i, 0) for i in range(len(widths))],
        crs="EPSG:31984",
    )
    stats = compute_sidewalk_statistics(pts_gdf, sample_distance=2.0)

    with tempfile.TemporaryDirectory() as tmpdir:
        txt_p, json_p = export_sidewalk_statistics_artifacts(stats, tmpdir, municipio_slug="colatina")
        assert txt_p.exists()
        assert json_p.exists()

        # Valida conteúdo JSON
        with open(json_p, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["total_measurements"] == 3
        assert data["municipio_slug"] == "colatina"
        assert "less_than_real_measurements" in data
        assert "real_sidewalks_measurements" in data
