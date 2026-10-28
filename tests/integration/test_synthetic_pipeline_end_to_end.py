"""
Teste de Integração Ponta a Ponta com Mini-Bairro Sintético (Item 3.09 / M9).

Cria ambiente vetorial e raster sintético completo (raster 20x20 CBERS-4A 4 bandas,
calçada de 6m, 1 poste, 1 linha de fiação e base botânica), exercita as etapas 1 a 5
via run_pipeline e valida paridade matemática entre versões originais e _optimized.
"""

from pathlib import Path
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point, Polygon

from src.config import DEFAULT_CRS
from src.metrics.spatial_metric import (
    calculate_spatial_metric_optimized,
    calculate_spatial_metric_value,
    compute_nearest_distance,
    compute_nearest_distance_optimized,
)
from src.pipeline.orchestrator import PipelineResult, run_pipeline
from src.preprocessing.candidate_mask import (
    extract_vacant_centroids_from_raster_data,
    extract_vacant_centroids_optimized,
)


def _setup_synthetic_neighborhood(tmp_path: Path) -> dict[str, Path]:
    """Cria arquivos sintéticos de mini-bairro para teste ponta a ponta."""
    data_dir = tmp_path / "dados_sinteticos"
    data_dir.mkdir(parents=True, exist_ok=True)

    # 1. Raster 20x20 pixels de 2 metros de resolução (40m x 40m)
    # Origin: (300000, 7800040), pixel size: 2.0m x 2.0m
    transform = from_origin(300000, 7800040, 2.0, 2.0)
    raster_path = data_dir / "synthetic_fused_cbers.tif"

    # 4 bandas: RED, GREEN, BLUE, NIR
    # RED=500, GREEN=600, BLUE=600, NIR=750 -> NDVI = (750-500)/(750+500) = 0.20 (< 0.3)
    red_band = np.full((20, 20), 500, dtype=np.uint16)
    green_band = np.full((20, 20), 600, dtype=np.uint16)
    blue_band = np.full((20, 20), 600, dtype=np.uint16)
    nir_band = np.full((20, 20), 750, dtype=np.uint16)

    with rasterio.open(
        raster_path,
        "w",
        driver="GTiff",
        height=20,
        width=20,
        count=4,
        dtype=np.uint16,
        crs=DEFAULT_CRS,
        transform=transform,
    ) as dst:
        dst.write(red_band, 1)
        dst.write(green_band, 2)
        dst.write(blue_band, 3)
        dst.write(nir_band, 4)

    # 2. Vetor de calçada (faixa de 40m x 6m na base do raster)
    calcada_poly = Polygon([
        (300000, 7800000),
        (300040, 7800000),
        (300040, 7800006),
        (300000, 7800006),
    ])
    calcada_gdf = gpd.GeoDataFrame({"id": [1], "tipo": ["calcada"]}, geometry=[calcada_poly], crs=DEFAULT_CRS)
    calcada_path = data_dir / "calcada.gpkg"
    calcada_gdf.to_file(calcada_path, driver="GPKG")

    # 3. Vetor de 1 poste (no centro longitudinal da calçada em x=300010, y=7800003)
    poste_pt = Point(300010, 7800003)
    postes_gdf = gpd.GeoDataFrame({"id": [1]}, geometry=[poste_pt], crs=DEFAULT_CRS)
    postes_path = data_dir / "postes.gpkg"
    postes_gdf.to_file(postes_path, driver="GPKG")

    # 4. Vetor de 1 linha de fiação aérea (passando por cima da calçada em y=7800003)
    fio_line = LineString([(300000, 7800003), (300040, 7800003)])
    fiacao_gdf = gpd.GeoDataFrame({"id": [1]}, geometry=[fio_line], crs=DEFAULT_CRS)
    fiacao_path = data_dir / "tensao_bt.gpkg"
    fiacao_gdf.to_file(fiacao_path, driver="GPKG")

    # 5. Polígono delimitador do bairro sintético
    bairro_poly = Polygon([
        (300000, 7800000),
        (300040, 7800000),
        (300040, 7800040),
        (300000, 7800040),
    ])
    bairro_gdf = gpd.GeoDataFrame({"bairro": ["Bairro Sintético"]}, geometry=[bairro_poly], crs=DEFAULT_CRS)
    bairro_path = data_dir / "bairro.gpkg"
    bairro_gdf.to_file(bairro_path, driver="GPKG")

    # 6. Catálogo de espécies botânicas nativas (pequeno e médio porte)
    species_df = pd.DataFrame([
        {
            "identificacao_nome_popular": "Ipê-Amarelo-do-Cerrado",
            "identificacao_especie_cientifico": "Handroanthus chrysotrichus",
            "dimensoes_altura_maxima_comum_m": 4.5,
            "infraestrutura_tipo_de_raiz": "Pivotante profunda",
            "morfologia_formato_da_copa": "Arredondada",
            "dimensoes_dap_maximo_diametro_cm": 30.0,
            "seguranca_presenca_de_espinhos_aculeos": "Ausente",
            "seguranca_alergenicidade_toxicidade": "Atóxica",
            "fruto_comprimento_do_fruto_mm": 20.0,
            "morfologia_tipo_de_folhagem": "Perenifólia",
        },
        {
            "identificacao_nome_popular": "Quaresmeira",
            "identificacao_especie_cientifico": "Tibouchina granulosa",
            "dimensoes_altura_maxima_comum_m": 9.0,
            "infraestrutura_tipo_de_raiz": "Pivotante profunda",
            "morfologia_formato_da_copa": "Piramidal",
            "dimensoes_dap_maximo_diametro_cm": 45.0,
            "seguranca_presenca_de_espinhos_aculeos": "Ausente",
            "seguranca_alergenicidade_toxicidade": "Atóxica",
            "fruto_comprimento_do_fruto_mm": 15.0,
            "morfologia_tipo_de_folhagem": "Perenifólia",
        },
    ])
    species_path = data_dir / "especies.csv"
    species_df.to_csv(species_path, index=False)

    return {
        "data_dir": data_dir,
        "raster": raster_path,
        "calcada": calcada_path,
        "postes": postes_path,
        "fiacao": fiacao_path,
        "bairro": bairro_path,
        "species": species_path,
    }


def test_synthetic_neighborhood_pipeline_end_to_end(tmp_path: Path):
    """Executa o pipeline completo (Etapas 1 a 5) com mini-bairro sintético."""
    inputs = _setup_synthetic_neighborhood(tmp_path)
    output_dir = tmp_path / "outputs"

    result = run_pipeline(
        municipio_slug="sintetico",
        custom_vegetation_raster_path=str(inputs["raster"]),
        custom_fused_raster_path=str(inputs["raster"]),
        custom_sidewalk_vector_path=str(inputs["calcada"]),
        custom_species_csv_path=str(inputs["species"]),
        spectral_index="NDVI",
        max_index_threshold=0.3,
        min_sidewalk_width=1.5,
        sample_distance=2.0,
        dbscan_radius=10.0,
        buffer_poste=1.5,
        buffer_fiacao=1.5,
        export_maps=False,
        export_comparatives=False,
        export_statistics=False,
    )

    assert isinstance(result, PipelineResult)
    assert result.context.run_output_dir.exists()
    assert (result.context.run_output_dir / "parametros_execucao.txt").exists()

    # Validação da Etapa 2
    assert result.vagos_gdf is not None
    assert len(result.vagos_gdf) > 0
    assert "largura_calcada_m" in result.vagos_gdf.columns

    # Validação da Etapa 4 (Matriz de Decisão)
    assert result.evaluated_gdf is not None
    assert len(result.evaluated_gdf) == len(result.vagos_gdf)
    assert "colisao_poste" in result.evaluated_gdf.columns
    assert "colisao_fiacao" in result.evaluated_gdf.columns
    assert "me_p" in result.evaluated_gdf.columns

    # Validação da Etapa 5 (Seleção Botânica)
    assert result.final_gdf is not None
    assert "especie_recomendada" in result.final_gdf.columns
    assert "cova_id" in result.final_gdf.columns
    assert result.funnel_csv_path is not None
    assert result.funnel_csv_path.exists()

    # Sob fiação ativa, espécies selecionadas para covas viáveis devem ter porte <= 5m
    aptas_sob_fiacao = result.final_gdf[
        (result.final_gdf["me_p"] > 0) & (result.final_gdf["fiacao_presente"] == True)
    ]
    for _, row in aptas_sob_fiacao.iterrows():
        rec_sp = row["especie_recomendada"]
        if pd.notna(rec_sp):
            # A espécie de porte <= 5m configurada é o Ipê-Amarelo-do-Cerrado (4.5m)
            assert "Handroanthus" in rec_sp or "Ipê" in str(row.get("nome_popular", ""))


def test_parity_original_vs_optimized_spatial_algorithms():
    """Valida a equivalência matemática estrita entre funções originais e _optimized."""
    # 1. Paridade de Distância Ponto-Ponto: compute_nearest_distance × compute_nearest_distance_optimized
    pts = gpd.GeoDataFrame(
        geometry=[Point(0, 0), Point(5, 5), Point(10, 0), Point(20, 20)],
        crs=DEFAULT_CRS,
    )
    point_targets = gpd.GeoDataFrame(
        geometry=[Point(2, 0), Point(5, 10), Point(10, 5)],
        crs=DEFAULT_CRS,
    )

    d_orig_pts = compute_nearest_distance(pts, point_targets)
    d_opt_pts = compute_nearest_distance_optimized(pts, point_targets)
    np.testing.assert_allclose(d_orig_pts, d_opt_pts, atol=1e-5, err_msg="Discrepância no cálculo de distância para pontos")

    # Para alvos lineares, STRtree calcula a distância ortogonal contínua real (C1),
    # enquanto a versão legada calculava apenas para os vértices amostrados (cKDTree).
    line_targets = gpd.GeoDataFrame(
        geometry=[LineString([(0, 10), (10, 10)])],
        crs=DEFAULT_CRS,
    )
    d_opt_line = compute_nearest_distance_optimized(pts, line_targets)
    # A distância perpendicular exata de (5, 5) à reta horizontal y=10 é exatamente 5.0
    assert np.isclose(d_opt_line[1], 5.0, atol=1e-5)

    # 2. Paridade da Métrica Espacial: calculate_spatial_metric_value × calculate_spatial_metric_optimized
    lc_arr = np.array([1.2, 1.8, 2.5, 3.0, 4.0])
    dp_arr = np.array([0.5, 2.0, 5.0, 6.0, 10.0])
    dre_arr = np.array([1.0, 2.0, 3.0, 4.0, 5.0])

    m_orig = [
        calculate_spatial_metric_value(l, p, r, collisions=[1, 1, 1])
        for l, p, r in zip(lc_arr, dp_arr, dre_arr, strict=True)
    ]
    m_opt = calculate_spatial_metric_optimized(
        lc_arr, dp_arr, dre_arr,
        collisions=np.ones((len(lc_arr), 3), dtype=int),
    )
    np.testing.assert_allclose(m_orig, m_opt, atol=1e-5, err_msg="Discrepância no cálculo vetorizado da ME_p")

    # 3. Paridade de Extração de Centroides Vagos
    ndvi_matrix = np.array([
        [0.10, 0.25, 0.40],
        [0.05, 0.50, 0.15],
        [0.80, 0.20, 0.22],
    ], dtype=np.float32)
    transform = from_origin(0, 30, 10, 10)
    sidewalk_poly = Polygon([(0, 0), (30, 0), (30, 30), (0, 30)])
    sidewalk_gdf = gpd.GeoDataFrame({"geometry": [sidewalk_poly]}, crs=DEFAULT_CRS)

    orig_gdf = extract_vacant_centroids_from_raster_data(
        ndvi_array=ndvi_matrix,
        transform=transform,
        crs=DEFAULT_CRS,
        sidewalk_gdf=sidewalk_gdf,
        max_index_threshold=0.3,
        min_sidewalk_width=1.5,
    )
    opt_gdf = extract_vacant_centroids_optimized(
        ndvi_array=ndvi_matrix,
        transform=transform,
        crs=DEFAULT_CRS,
        sidewalk_gdf=sidewalk_gdf,
        max_index_threshold=0.3,
        min_sidewalk_width=1.5,
    )

    assert len(orig_gdf) == len(opt_gdf), "Contagem divergente de centroides vagos extraídos"
    np.testing.assert_allclose(
        orig_gdf["ndvi"].to_numpy(),
        opt_gdf["ndvi"].to_numpy(),
        atol=1e-5,
    )
    orig_coords = [(p.x, p.y) for p in orig_gdf.geometry]
    opt_coords = [(p.x, p.y) for p in opt_gdf.geometry]
    assert set(orig_coords) == set(opt_coords), "Coordenadas divergentes entre extratores"
