import tempfile
from pathlib import Path
import geopandas as gpd
from shapely.geometry import Point
import numpy as np
import rasterio
from rasterio.transform import from_origin
from src.visualization.map_exporter import (
    export_vector_gdf_to_image,
    export_raster_to_image,
    get_image_output_dir,
)


def test_export_vector_gdf_to_image_creates_png_pdf_svg():
    """Testa a geração de imagens cartográficas (PNG, PDF, SVG) a partir de um GeoDataFrame."""
    gdf = gpd.GeoDataFrame(
        {"me_p": [85.5, 42.0], "nome_popular": ["Ipê Amarelo", "Oiti"]},
        geometry=[Point(365000, 7920000), Point(365010, 7920010)],
        crs="EPSG:31984",
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        out_base = Path(tmpdir) / "test_vector.png"
        result_path = export_vector_gdf_to_image(
            gdf=gdf,
            output_png_path=out_base,
            title="Mapa de Teste Vetorial",
            column="me_p",
        )

        assert Path(result_path).exists()
        assert Path(result_path).stat().st_size > 0

        # Verificar se os formatos PDF e SVG também foram gerados
        pdf_path = out_base.with_suffix(".pdf")
        svg_path = out_base.with_suffix(".svg")
        assert pdf_path.exists()
        assert svg_path.exists()


def test_export_raster_to_image_creates_png_pdf_svg():
    """Testa a geração de imagens cartográficas a partir de um arquivo raster GeoTIFF."""
    with tempfile.TemporaryDirectory() as tmpdir:
        raster_path = Path(tmpdir) / "test_raster.tif"
        out_png = Path(tmpdir) / "test_raster.png"

        # Criar raster sintético 10x10
        data = np.random.rand(10, 10).astype(np.float32)
        transform = from_origin(365000, 7920000, 2.0, 2.0)

        with rasterio.open(
            raster_path,
            "w",
            driver="GTiff",
            height=10,
            width=10,
            count=1,
            dtype=data.dtype,
            crs="EPSG:31984",
            transform=transform,
        ) as dst:
            dst.write(data, 1)

        result_path = export_raster_to_image(
            raster_path=raster_path,
            output_png_path=out_png,
            title="Mapa de Teste Raster",
            cmap="YlGn",
        )

        assert Path(result_path).exists()
        assert Path(result_path).stat().st_size > 0


def test_get_image_output_dir_returns_valid_path():
    """Verifica se get_image_output_dir cria e retorna o diretório 05_Imagens_Artefatos."""
    target_dir = get_image_output_dir()
    assert target_dir.exists()
    assert target_dir.name == "05_Imagens_Artefatos"


def test_export_comparative_multiarea_metric_map_creates_artifacts():
    """Testa a geração do novo artefato comparativo com múltiplos municípios usando escala compartilhada."""
    from src.visualization.map_exporter import export_comparative_multiarea_metric_map

    with tempfile.TemporaryDirectory() as tmpdir:
        out_dir = Path(tmpdir)
        res = export_comparative_multiarea_metric_map(export_enabled=True, output_dir=out_dir)
        if res is not None:
            assert Path(res).exists()
            assert Path(res).with_suffix(".pdf").exists()
            assert Path(res).with_suffix(".svg").exists()


def test_export_comparative_multiarea_map_generic_all_stages():
    """Testa a função generalizada export_comparative_multiarea_map e export_all_comparative_stage_maps."""
    from src.visualization.map_exporter import (
        export_comparative_multiarea_map,
        export_all_comparative_stage_maps,
        STAGE_COMPARATIVE_CONFIGS,
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        out_dir = Path(tmpdir)

        # 1. Testar cada etapa individualmente
        for stage_key in STAGE_COMPARATIVE_CONFIGS.keys():
            res = export_comparative_multiarea_map(
                stage_key=stage_key,
                export_enabled=True,
                output_dir=out_dir,
                dpi=72,
            )
            if res is not None:
                assert Path(res).exists()
                assert Path(res).with_suffix(".pdf").exists()
                assert Path(res).with_suffix(".svg").exists()

        # 2. Testar exportação em lote
        batch_res = export_all_comparative_stage_maps(
            export_enabled=True,
            output_dir=out_dir,
            dpi=72,
        )
        assert isinstance(batch_res, dict)
        for stage_k, path_str in batch_res.items():
            assert Path(path_str).exists()


def test_export_maps_with_bairro_background():
    """Valida renderização de mapas vetoriais e raster com camada de contorno do bairro."""
    from shapely.geometry import Polygon

    bairro_poly = Polygon([
        (364900, 7919900),
        (365100, 7919900),
        (365100, 7920100),
        (364900, 7920100),
        (364900, 7919900),
    ])
    bg_bairro_gdf = gpd.GeoDataFrame(
        {"nome": ["Bairro Teste"]},
        geometry=[bairro_poly],
        crs="EPSG:31984",
    )

    gdf = gpd.GeoDataFrame(
        {"me_p": [85.5, 42.0], "nome_popular": ["Ipê Amarelo", "Oiti"]},
        geometry=[Point(365000, 7920000), Point(365010, 7920010)],
        crs="EPSG:31984",
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        out_vec = Path(tmpdir) / "test_vec_bairro.png"
        res_vec = export_vector_gdf_to_image(
            gdf=gdf,
            output_png_path=out_vec,
            title="Mapa Vetorial com Bairro",
            column="me_p",
            bg_bairro_gdf=bg_bairro_gdf,
        )
        assert Path(res_vec).exists()
        assert Path(res_vec).stat().st_size > 0

        # Testar raster com bg_bairro_gdf
        raster_path = Path(tmpdir) / "test_raster.tif"
        out_ras = Path(tmpdir) / "test_ras_bairro.png"
        data = np.random.rand(10, 10).astype(np.float32)
        transform = from_origin(365000, 7920000, 2.0, 2.0)
        with rasterio.open(
            raster_path,
            "w",
            driver="GTiff",
            height=10,
            width=10,
            count=1,
            dtype=data.dtype,
            crs="EPSG:31984",
            transform=transform,
        ) as dst:
            dst.write(data, 1)

        res_ras = export_raster_to_image(
            raster_path=raster_path,
            output_png_path=out_ras,
            title="Mapa Raster com Bairro",
            bg_bairro_gdf=bg_bairro_gdf,
        )
        assert Path(res_ras).exists()
        assert Path(res_ras).stat().st_size > 0


def test_infrastructure_colors_and_styles():
    """Valida a conformidade da paleta determinística de infraestrutura e buffers translúcidos."""
    from src.visualization.map_styles import INFRASTRUCTURE_COLORS, INFRASTRUCTURE_STYLES

    # Paleta fixa
    expected_colors = {
        "poste": "#333333",
        "tensao_bt": "#E65100",
        "tensao_mt": "#B71C1C",
        "agua": "#1976D2",
        "esgoto": "#5D4037",
        "gas": "#8E24AA",
        "bueiro": "#0097A7",
        "centroide_apto": "#2E7D32",
        "centroide_inapto": "#D32F2F",
    }
    for key, expected_hex in expected_colors.items():
        assert key in INFRASTRUCTURE_COLORS
        assert INFRASTRUCTURE_COLORS[key].upper() == expected_hex.upper()

    # Buffers translúcidos com alpha == 0.25
    buffer_keys = [
        "buffer_poste",
        "buffer_fiacao",
        "buffer_tensao_bt",
        "buffer_tensao_mt",
        "buffer_agua",
        "buffer_esgoto",
        "buffer_tubulacao",
        "buffer_gas",
        "buffer_bueiro",
    ]
    for b_key in buffer_keys:
        assert b_key in INFRASTRUCTURE_STYLES
        assert INFRASTRUCTURE_STYLES[b_key]["alpha"] == 0.25
        assert INFRASTRUCTURE_STYLES[b_key]["zorder"] == 4


def test_export_decision_matrix_map(tmp_path):
    """Testa a geração da prancha cartográfica da Etapa 4 com camadas de infra e buffers."""
    from shapely.geometry import LineString, Polygon
    from src.visualization.map_exporter import export_decision_matrix_map

    matriz_gpkg = tmp_path / "matriz_decisao_teste.gpkg"
    out_png = tmp_path / "teste_etapa4_matriz.png"

    # Criar camadas sintéticas
    centroides = gpd.GeoDataFrame(
        {"me_p": [80.0, 0.0], "colisao_gas": [1, 0]},
        geometry=[Point(365000, 7920000), Point(365020, 7920020)],
        crs="EPSG:31984",
    )
    centroides.to_file(matriz_gpkg, driver="GPKG", layer="centroides_avaliados")

    gas_buf = gpd.GeoDataFrame(
        geometry=[Point(365020, 7920020).buffer(3.0)],
        crs="EPSG:31984",
    )
    gas_buf.to_file(matriz_gpkg, driver="GPKG", layer="buffer_gas")

    post_buf = gpd.GeoDataFrame(
        geometry=[Point(365010, 7920010).buffer(1.5)],
        crs="EPSG:31984",
    )
    post_buf.to_file(matriz_gpkg, driver="GPKG", layer="buffer_poste")

    infra_lines = gpd.GeoDataFrame(
        {"tipo_rede": ["Gas", "BT"]},
        geometry=[LineString([(364990, 7920000), (365030, 7920000)]), LineString([(364990, 7920010), (365030, 7920010)])],
        crs="EPSG:31984",
    )
    infra_lines.to_file(matriz_gpkg, driver="GPKG", layer="infraestrutura_linhas")

    infra_points = gpd.GeoDataFrame(
        {"tipo_elemento": ["Poste"]},
        geometry=[Point(365010, 7920010)],
        crs="EPSG:31984",
    )
    infra_points.to_file(matriz_gpkg, driver="GPKG", layer="infraestrutura_pontos")

    bairro_poly = Polygon([
        (364950, 7919950),
        (365050, 7919950),
        (365050, 7920050),
        (364950, 7920050),
        (364950, 7919950),
    ])
    bg_bairro = gpd.GeoDataFrame(geometry=[bairro_poly], crs="EPSG:31984")

    res = export_decision_matrix_map(
        matriz_gpkg_path=matriz_gpkg,
        output_png_path=out_png,
        title="Etapa 4: Matriz de Decisão e Restrições — TESTE",
        municipio_slug="teste",
        bg_bairro_gdf=bg_bairro,
    )

    assert Path(res).exists()
    assert Path(res).stat().st_size > 0
def test_export_species_selection_map(tmp_path):
    """Testa a geração da prancha cartográfica da Etapa 5 com Top 5 espécies e Outras espécies."""
    from shapely.geometry import Polygon
    from src.visualization.map_exporter import export_species_selection_map
    from src.visualization.map_styles import SPECIES_TOP5_COLORS, SPECIES_OTHER_COLOR

    assert len(SPECIES_TOP5_COLORS) == 5
    assert SPECIES_OTHER_COLOR == "#78909C"

    especies_gpkg = tmp_path / "especies_selecionadas_teste.gpkg"
    out_png = tmp_path / "teste_etapa5_especies.png"

    # Criar camada com 7 espécies diferentes para acionar o agrupamento Top 5 + Outras
    species_names = [f"Espécie Nativa {i}" for i in range(1, 8)]
    pts = [Point(365000 + i * 10, 7920000 + i * 10) for i in range(len(species_names))]

    gdf = gpd.GeoDataFrame(
        {
            "cova_id": list(range(1, 8)),
            "me_p": [80.0] * 7,
            "especie_recomendada": species_names,
            "nome_popular": species_names,
            "nome_cientifico": [f"Species {i}" for i in range(1, 8)],
            "porte_recomendado": ["Médio"] * 7,
            "qtd_especies_aptas": [5] * 7,
            "lista_especies_aptas": ["; ".join(species_names)] * 7,
            "especie_opcao_1": species_names,
            "especie_opcao_2": [None] * 7,
            "especie_opcao_3": [None] * 7,
            "especie_opcao_4": [None] * 7,
            "especie_opcao_5": [None] * 7,
        },
        geometry=pts,
        crs="EPSG:31984",
    )
    gdf.to_file(especies_gpkg, driver="GPKG", layer="covas_especies_recomendadas")

    bairro_poly = Polygon([
        (364950, 7919950),
        (365150, 7919950),
        (365150, 7920150),
        (364950, 7920150),
        (364950, 7919950),
    ])
    bg_bairro = gpd.GeoDataFrame(geometry=[bairro_poly], crs="EPSG:31984")

    res = export_species_selection_map(
        especies_gpkg_path=especies_gpkg,
        output_png_path=out_png,
        title="Etapa 5: Espécies Arbóreas Nativas Recomendadas — TESTE",
        municipio_slug="teste",
        bg_bairro_gdf=bg_bairro,
    )

    assert Path(res).exists()
    assert Path(res).stat().st_size > 0
    assert out_png.with_suffix(".pdf").exists()
    assert out_png.with_suffix(".svg").exists()


def test_export_species_selection_map_with_analysis_species(tmp_path):
    """Valida renderização de prancha cartográfica contendo covas com Espécie em análise."""
    from src.visualization.map_exporter import export_species_selection_map
    from src.visualization.map_styles import (
        SPECIES_ANALYSIS_COLOR,
        SPECIES_ANALYSIS_EDGECOLOR,
        SPECIES_ANALYSIS_ALPHA,
        SPECIES_ANALYSIS_LABEL,
    )
    from src.columns import LABEL_ESPECIE_EM_ANALISE

    assert SPECIES_ANALYSIS_COLOR == "#CFD8DC"
    assert SPECIES_ANALYSIS_EDGECOLOR == "#90A4AE"
    assert SPECIES_ANALYSIS_ALPHA == 0.35
    assert SPECIES_ANALYSIS_LABEL == "Espécie em análise"

    especies_gpkg = tmp_path / "especies_com_analise_teste.gpkg"
    out_png = tmp_path / "teste_etapa5_com_analise.png"

    # 4 espécies no Top e 3 covas em análise
    names = ["Espécie A", "Espécie B", "Espécie C", LABEL_ESPECIE_EM_ANALISE, LABEL_ESPECIE_EM_ANALISE]
    pts = [Point(365000 + i * 20, 7920000 + i * 20) for i in range(len(names))]

    gdf = gpd.GeoDataFrame(
        {
            "cova_id": list(range(1, 6)),
            "me_p": [80.0, 75.0, 70.0, 60.0, 50.0],
            "especie_recomendada": names,
            "nome_popular": names,
            "nome_cientifico": names,
            "porte_recomendado": ["Médio", "Pequeno", "Médio", "Em análise", "Em análise"],
            "qtd_especies_aptas": [3, 2, 1, 0, 0],
            "lista_especies_aptas": names,
            "especie_opcao_1": names,
            "especie_opcao_2": [None] * 5,
            "especie_opcao_3": [None] * 5,
            "especie_opcao_4": [None] * 5,
            "especie_opcao_5": [None] * 5,
        },
        geometry=pts,
        crs="EPSG:31984",
    )
    gdf.to_file(especies_gpkg, driver="GPKG", layer="covas_especies_recomendadas")

    res = export_species_selection_map(
        especies_gpkg_path=especies_gpkg,
        output_png_path=out_png,
        title="Etapa 5: Espécies e Análise — TESTE",
        municipio_slug="teste_analise",
    )

    assert Path(res).exists()
    assert Path(res).stat().st_size > 0
    assert out_png.with_suffix(".pdf").exists()
    assert out_png.with_suffix(".svg").exists()





