"""
Testes unitários para o módulo de funil de descarte (src/analysis/funil_descarte.py).
Refs: 2.16, M10.
"""

from pathlib import Path
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point

from src.analysis.funil_descarte import (
    calculate_funnel_statistics,
    export_funil_descarte,
)


def test_calculate_funnel_statistics_computes_exact_counts_and_exclusions():
    """Valida o cálculo exato do funil e das colisões totais e exclusivas."""
    # 5 covas consolidadas pelo DBSCAN
    evaluated_gdf = gpd.GeoDataFrame({
        "me_p": [80.0, 75.0, 0.0, 0.0, 0.0],
        # Ponto 0: livre de tudo
        # Ponto 1: livre de tudo
        # Ponto 2: colisão com poste apenas
        # Ponto 3: colisão com fiação apenas
        # Ponto 4: colisão simultânea com poste E fiação
        "colisao_poste": [1, 1, 0, 1, 0],
        "colisao_fiacao": [1, 1, 1, 0, 0],
    }, geometry=[Point(i, i) for i in range(5)], crs="EPSG:31984")

    final_gdf = evaluated_gdf.copy()
    final_gdf["qtd_especies_aptas"] = [2, 1, 0, 0, 0]

    initial_counts = {
        "pixels_vagos": 1000,
        "sobre_calcada": 600,
        "lc_min": 400,
    }

    df_funnel = calculate_funnel_statistics(
        evaluated_gdf=evaluated_gdf,
        final_gdf=final_gdf,
        initial_counts=initial_counts,
    )

    funnel_dict = dict(zip(df_funnel["etapa"], df_funnel["quantidade"]))
    exc_dict = dict(zip(df_funnel["etapa"], df_funnel["bloqueio_exclusivo"]))

    assert funnel_dict["pixels_vagos_raster"] == 1000
    assert funnel_dict["sobre_calcada"] == 600
    assert funnel_dict["largura_calcada_minima"] == 400
    assert funnel_dict["covas_consolidadas_dbscan"] == 5

    # Colisões:
    # Poste: total = 2 (pontos 2 e 4), exclusivo = 1 (ponto 2)
    assert funnel_dict["bloqueio_poste"] == 2
    assert exc_dict["bloqueio_poste"] == 1

    # Fiação: total = 2 (pontos 3 e 4), exclusivo = 1 (ponto 3)
    assert funnel_dict["bloqueio_fiacao"] == 2
    assert exc_dict["bloqueio_fiacao"] == 1

    # Covas aptas (me_p > 0): 2
    assert funnel_dict["covas_aptas_finais"] == 2

    # Com espécies aptas: 2
    assert funnel_dict["covas_com_especies_aptas"] == 2

    # Covas aptas com espécie em análise (2 - 2 = 0)
    assert funnel_dict["covas_especie_em_analise"] == 0

    # Cenário com cova viável sem espécie compatível
    final_gdf_com_analise = evaluated_gdf.copy()
    final_gdf_com_analise["qtd_especies_aptas"] = [2, 0, 0, 0, 0]
    df_funnel_analise = calculate_funnel_statistics(
        evaluated_gdf=evaluated_gdf,
        final_gdf=final_gdf_com_analise,
        initial_counts=initial_counts,
    )
    funnel_dict_analise = dict(zip(df_funnel_analise["etapa"], df_funnel_analise["quantidade"]))
    assert funnel_dict_analise["covas_aptas_finais"] == 2
    assert funnel_dict_analise["covas_com_especies_aptas"] == 1
    assert funnel_dict_analise["covas_especie_em_analise"] == 1


def test_export_funil_descarte_creates_csv(tmp_path):
    """Valida exportação física do arquivo funil_<slug>.csv."""
    evaluated_gdf = gpd.GeoDataFrame({
        "me_p": [50.0, 0.0],
        "colisao_poste": [1, 0],
    }, geometry=[Point(0, 0), Point(1, 1)], crs="EPSG:31984")

    final_gdf = evaluated_gdf.copy()
    final_gdf["qtd_especies_aptas"] = [1, 0]

    csv_path = export_funil_descarte(
        evaluated_gdf=evaluated_gdf,
        municipio_slug="bairro_teste",
        output_dir=tmp_path,
        final_gdf=final_gdf,
        initial_counts={"pixels_vagos": 100, "sobre_calcada": 50, "lc_min": 20},
    )

    assert csv_path.exists()
    assert csv_path.name == "funil_bairro_teste.csv"

    df_read = pd.read_csv(csv_path)
    assert "etapa" in df_read.columns
    assert "quantidade" in df_read.columns
    assert "pct_covas_dbscan" in df_read.columns
    assert "bloqueio_exclusivo" in df_read.columns
    assert len(df_read) > 0
