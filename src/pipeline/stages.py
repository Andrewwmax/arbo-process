"""
Estágios Modulares do Pipeline arbo-process (Item 3.07 / A4).

Cada função representa um estágio puro, testável e desacoplado,
recebendo RunContext e insumos tipados, validando colunas e persistindo
artefatos via ArtifactStore.
"""

from dataclasses import dataclass, field
import json
from pathlib import Path
import shutil
from typing import Any, Optional

import geopandas as gpd
import pandas as pd
import rasterio

from src.analysis.funil_descarte import export_funil_descarte
from src.analysis.priority_heatmap import (
    export_priority_heatmap_vector,
    generate_priority_heatmap_raster,
)
from src.columns import (
    COL_BUEIRO_PROXIMO,
    COL_D_BUEIRO,
    COL_D_P,
    COL_D_RE,
    COL_D_TUBULACAO,
    COL_FIACAO_PRESENTE,
    COL_LARGURA_CALCADA,
    COL_ME_P,
    COL_TUBULACAO_PROXIMA,
    SPECIES_DF_MINIMUM_COLUMNS,
    STAGE2_REQUIRED_OUTPUT_COLUMNS,
    STAGE3_REQUIRED_INPUT_COLUMNS,
    STAGE3_REQUIRED_OUTPUT_COLUMNS,
    STAGE4_REQUIRED_INPUT_COLUMNS,
    STAGE4_REQUIRED_OUTPUT_COLUMNS,
    STAGE5_REQUIRED_INPUT_COLUMNS,
    STAGE5_REQUIRED_OUTPUT_COLUMNS,
    validate_stage_columns,
)
from src.config import (
    BUFFER_BUEIRO_M,
    DEFAULT_BAND_NIR,
    DEFAULT_BAND_RED,
    DEFAULT_CRS,
    DIST_MIN_TUBULACAO_RAIZ_M,
    RAIO_PRESENCA_FIACAO_M,
    get_output_dir,
)
from src.context import RunContext
from src.decision_matrix.buffers_exclusion import (
    apply_decision_matrix_exclusions,
    save_decision_matrix_artifact,
)
from src.indices import calculate_index_from_fused_raster
from src.infrastructure.loader import InfraLayers
from src.logs.the_logger import get_app_logger
from src.metrics.spatial_metric import (
    calculate_spatial_metric_optimized,
    compute_nearest_distance_optimized,
    save_spatial_metric_artifact,
)
from src.preprocessing.candidate_mask import (
    compute_radiometric_statistics_from_raster,
    crop_raster_by_polygon,
    export_masked_ndvi_tif,
    preprocess_and_normalize_spectral_raster,
    process_ndvi_tif_file,
    save_candidate_centroids_artifact,
)
from src.preprocessing.spatial_clustering import (
    cluster_vacant_centroids,
    consolidate_cluster_representatives,
)
from src.species_selection.botanical_engine import (
    select_best_species_for_centroids,
    save_species_selection_artifact,
)
from src.width_analysis.main import analyze_polygon_width

logger = get_app_logger()


@dataclass
class Stage2Result:
    """Resultados consolidados da Etapa 2 (Pixels Vagos e Calçadas)."""

    vagos_gdf: gpd.GeoDataFrame
    initial_funnel_counts: dict[str, int]
    width_res: dict[str, Any]
    masked_tif_path: Path
    priority_tif_path: Path
    priority_gpkg_path: Path
    radiometric_stats: Optional[dict[str, Any]] = None


@dataclass
class Stage4Result:
    """Resultados consolidados da Etapa 4 (Matriz de Decisão e Exclusão 2D/3D)."""

    evaluated_gdf: gpd.GeoDataFrame
    buffers_dict: dict[str, Any]
    camadas_usadas: dict[str, int]
    infra_lines_gdf: Optional[gpd.GeoDataFrame] = None
    infra_points_gdf: Optional[gpd.GeoDataFrame] = None


@dataclass
class Stage5Result:
    """Resultados consolidados da Etapa 5 (Seleção Botânica e Espécie Ideal)."""

    final_gdf: gpd.GeoDataFrame
    funil_csv_path: Path
    aptas_count: int
    top_recommended: dict[str, int] = field(default_factory=dict)


def run_stage_1(
    ctx: RunContext,
    spec_idx: str = "NDVI",
    overwrite: bool = True,
) -> Path:
    """
    Etapa 1: Pré-processamento e Normalização do Índice Espectral de Referência.

    Args:
        ctx: Contexto da execução.
        spec_idx: Sigla do índice espectral (NDVI, SAVI, OSAVI, MSAVI).
        overwrite: Se deve sobrescrever o raster pré-processado.

    Returns:
        Caminho do arquivo GeoTIFF normalizado.
    """
    raw_raster_path = ctx.paths.get("raster_tif")
    fused_raster_path = ctx.paths.get("fused_raster_tif")
    indices_output_dir = ctx.get_stage_dir("indices")

    source_4bands_path: Optional[Path] = None
    if fused_raster_path and Path(fused_raster_path).exists():
        try:
            with rasterio.open(fused_raster_path) as s:
                if s.count >= 4:
                    source_4bands_path = Path(fused_raster_path)
        except Exception:
            pass
    elif raw_raster_path and Path(raw_raster_path).exists():
        try:
            with rasterio.open(raw_raster_path) as s:
                if s.count >= 4:
                    source_4bands_path = Path(raw_raster_path)
        except Exception:
            pass

    if source_4bands_path is not None:
        logger.info(
            f"Etapa 1: Calculando índice {spec_idx} a partir do raster fundido de 4 bandas "
            f"({source_4bands_path.name}) via classe Indice..."
        )
        calculated_index_path = indices_output_dir / f"{source_4bands_path.stem}_{spec_idx}.tif"
        calculate_index_from_fused_raster(
            fused_tif=source_4bands_path,
            index_name=spec_idx,
            output_tif=calculated_index_path,
            red_band=DEFAULT_BAND_RED,
            nir_band=DEFAULT_BAND_NIR,
        )
        normalized_raster_path = preprocess_and_normalize_spectral_raster(
            input_tif_path=calculated_index_path,
            output_dir=indices_output_dir,
            municipio_slug=ctx.municipio_slug,
            spectral_index=spec_idx,
            overwrite=overwrite,
        )
    else:
        logger.info(
            f"Etapa 1: Pré-processando raster para índice {spec_idx} "
            f"a partir de: {raw_raster_path.name if raw_raster_path else 'None'}..."
        )
        normalized_raster_path = preprocess_and_normalize_spectral_raster(
            input_tif_path=raw_raster_path,
            output_dir=indices_output_dir,
            municipio_slug=ctx.municipio_slug,
            spectral_index=spec_idx,
            overwrite=overwrite,
        )

    logger.info(f"Etapa 1: Raster normalizado ({spec_idx}) pronto para o workflow: {normalized_raster_path}")
    return normalized_raster_path


def run_stage_2(
    ctx: RunContext,
    normalized_raster_path: Path,
    effective_max_index: float,
    min_sidewalk_width: float,
    sample_distance: float,
    dbscan_radius: float,
    focal_window: int,
) -> Stage2Result:
    """
    Etapa 2: Processamento do Raster de Vegetação e Extração dos Centroides Vagos.
    """
    spec_idx = ctx.spectral_index
    municipio_slug = ctx.municipio_slug
    vagos_output_dir = ctx.get_stage_dir("vagos")
    indices_output_dir = ctx.get_stage_dir("indices")

    logger.info("Etapa 2: Executando análise automática da largura local das calçadas (width_analysis)...")
    width_res = analyze_polygon_width(
        input_path=str(ctx.paths["calcada_gpkg"]),
        sample_distance=sample_distance,
    )
    width_pts_gdf = width_res.get("points_gdf")

    logger.info(f"Etapa 2: Processando raster GeoTIFF com índice {spec_idx} (< {effective_max_index}) com L_c local exata...")
    vagos_gdf = process_ndvi_tif_file(
        tif_path=str(normalized_raster_path),
        sidewalk_gpkg_path=str(ctx.paths["calcada_gpkg"]),
        max_index_threshold=effective_max_index,
        min_sidewalk_width=min_sidewalk_width,
        width_pts_gdf=width_pts_gdf,
        spectral_index=spec_idx,
    )

    if vagos_gdf.empty:
        logger.warning(f"Nenhum centroide vago atendeu aos critérios iniciais de {spec_idx} e calçada.")
        return Stage2Result(
            vagos_gdf=vagos_gdf,
            initial_funnel_counts={"pixels_vagos": 0, "sobre_calcada": 0, "lc_min": 0},
            width_res=width_res,
            masked_tif_path=Path(""),
            priority_tif_path=Path(""),
            priority_gpkg_path=Path(""),
            radiometric_stats=None,
        )

    initial_funnel_counts = {
        "pixels_vagos": vagos_gdf.attrs.get("funil_pixels_vagos", len(vagos_gdf)),
        "sobre_calcada": vagos_gdf.attrs.get("funil_sobre_calcada", len(vagos_gdf)),
        "lc_min": vagos_gdf.attrs.get("funil_lc_min", len(vagos_gdf)),
    }

    logger.info(f"Etapa 2: Aplicando agrupamento por densidade DBSCAN e supressão de vizinhança (raio de {dbscan_radius}m)...")
    vagos_clustered = cluster_vacant_centroids(vagos_gdf, eps=dbscan_radius, min_samples=1)
    vagos_gdf = consolidate_cluster_representatives(vagos_clustered, min_distance=dbscan_radius)
    validate_stage_columns(vagos_gdf, STAGE2_REQUIRED_OUTPUT_COLUMNS, "Etapa 2 - Pixels Vagos")

    art_vagos = save_candidate_centroids_artifact(vagos_gdf, municipio_slug, spectral_index=spec_idx)
    logger.info(f"[Etapa 2 Concluída] Artefato físico de centroides consolidados: {art_vagos}")

    output_tif_path = vagos_output_dir / f"{spec_idx.lower()}_mascarado_{municipio_slug}.tif"
    export_masked_ndvi_tif(
        tif_path=str(normalized_raster_path),
        sidewalk_gpkg_path=str(ctx.paths["calcada_gpkg"]),
        output_tif_path=str(output_tif_path),
        max_index_threshold=effective_max_index,
        spectral_index=spec_idx,
    )

    # Se o índice for diferente de NDVI, manter cópia legada
    if spec_idx != "NDVI":
        legacy_ndvi_path = vagos_output_dir / f"ndvi_mascarado_{municipio_slug}.tif"
        try:
            shutil.copy2(output_tif_path, legacy_ndvi_path)
        except Exception:
            pass

    logger.info(f"[Etapa 2 Concluída] Artefato físico raster GeoTIFF mascarado: {output_tif_path}")

    # Geração do Mapa Diagnóstico de Prioridade Arbórea e Déficit Vegetal
    priority_tif_path = vagos_output_dir / f"mapa_prioridade_arborizacao_{municipio_slug}_{spec_idx.lower()}.tif"
    generate_priority_heatmap_raster(
        tif_path=str(normalized_raster_path),
        output_tif_path=str(priority_tif_path),
        window_size=focal_window,
    )
    priority_gpkg_path = vagos_output_dir / f"mapa_prioridade_arborizacao_{municipio_slug}_{spec_idx.lower()}.gpkg"
    export_priority_heatmap_vector(vagos_gdf, str(priority_tif_path), str(priority_gpkg_path))

    # Geração do Raster Específico do Bairro para Estatísticas Radiométricas
    radiometric_stats: Optional[dict[str, Any]] = None
    bairro_gpkg_file = ctx.paths.get("bairro_gpkg")
    if bairro_gpkg_file and Path(bairro_gpkg_file).exists():
        try:
            logger.info("Gerando rasters específicos recortados pelo bairro para cálculo de estatísticas radiométricas...")
            bairro_veg_stat_path = indices_output_dir / f"{normalized_raster_path.stem}_bairro_estatisticas.tif"
            crop_raster_by_polygon(
                raster_path=normalized_raster_path,
                polygon_path=bairro_gpkg_file,
                output_path=bairro_veg_stat_path,
                crop=True,
            )

            bairro_prio_stat_path = vagos_output_dir / f"mapa_prioridade_bairro_estatisticas_{municipio_slug}_{spec_idx.lower()}.tif"
            crop_raster_by_polygon(
                raster_path=priority_tif_path,
                polygon_path=bairro_gpkg_file,
                output_path=bairro_prio_stat_path,
                crop=True,
            )

            radiometric_stats = compute_radiometric_statistics_from_raster(
                veg_raster_path=bairro_veg_stat_path,
                priority_raster_path=bairro_prio_stat_path,
                municipio_slug=municipio_slug,
                spectral_index=spec_idx,
            )
            rad_json_file = ctx.run_output_dir / "estatisticas_radiometricas.json"
            with open(rad_json_file, "w", encoding="utf-8") as f:
                json.dump(radiometric_stats, f, indent=2, ensure_ascii=False)

            logger.runtime(
                f"[Estatísticas Radiométricas - Bairro {municipio_slug.upper()}] "
                f"Pixels Válidos: {radiometric_stats['total_pixels_validos']} | "
                f"{spec_idx} Médio: {radiometric_stats['msavi_ndvi_medio']} | "
                f"Dossel Denso: {radiometric_stats['dossel_denso_pct']}% | "
                f"Vazios/Sem Veg: {radiometric_stats['superficies_sem_vegetacao_pct']}% | "
                f"Prioridade PI Média: {radiometric_stats['indice_prioridade_pi_medio']}"
            )
        except Exception as e:
            logger.warning(f"Não foi possível gerar raster específico do bairro para estatísticas: {e}")

    return Stage2Result(
        vagos_gdf=vagos_gdf,
        initial_funnel_counts=initial_funnel_counts,
        width_res=width_res,
        masked_tif_path=output_tif_path,
        priority_tif_path=priority_tif_path,
        priority_gpkg_path=priority_gpkg_path,
        radiometric_stats=radiometric_stats,
    )


def run_stage_3(
    ctx: RunContext,
    vagos_gdf: gpd.GeoDataFrame,
    infra: InfraLayers,
    weight_sidewalk: float,
    weight_post: float,
    weight_powerline: float,
) -> gpd.GeoDataFrame:
    """
    Etapa 3: Cálculo da Métrica Espacial (ME_p) com dados de infraestrutura.
    """
    logger.info("Etapa 3: Carregando camadas de infraestrutura cinza e medindo distâncias euclidianas...")
    validate_stage_columns(vagos_gdf, STAGE3_REQUIRED_INPUT_COLUMNS, "Etapa 3 - Entrada Métrica")

    d_p_vals = compute_nearest_distance_optimized(vagos_gdf, infra.postes)
    d_re_vals = compute_nearest_distance_optimized(vagos_gdf, infra.fiacao)

    vagos_gdf[COL_D_P] = d_p_vals
    vagos_gdf[COL_D_RE] = d_re_vals

    logger.info("Calculando a fórmula ponderada da Métrica Espacial (ME_p 0 a 100) de forma vetorizada...")
    vagos_gdf[COL_ME_P] = calculate_spatial_metric_optimized(
        l_c=vagos_gdf[COL_LARGURA_CALCADA].to_numpy(),
        d_p=vagos_gdf[COL_D_P].to_numpy(),
        d_re=vagos_gdf[COL_D_RE].to_numpy(),
        collisions=None,
        w1=weight_sidewalk,
        w2=weight_post,
        w3=weight_powerline,
    )
    validate_stage_columns(vagos_gdf, STAGE3_REQUIRED_OUTPUT_COLUMNS, "Etapa 3 - Saída Métrica")

    art_metric = save_spatial_metric_artifact(vagos_gdf, ctx.municipio_slug, spectral_index=ctx.spectral_index)
    logger.info(f"[Etapa 3 Concluída] Artefato físico: {art_metric}")
    return vagos_gdf


def run_stage_4(
    ctx: RunContext,
    vagos_gdf: gpd.GeoDataFrame,
    infra: InfraLayers,
    buffer_poste: float,
    buffer_fiacao: float,
    buffer_tubulacao: float,
    buffer_gas: float,
    buffer_bueiro: float,
) -> Stage4Result:
    """
    Etapa 4: Matriz de Decisão por Buffers de Exclusão Rígida (2D/3D).
    """
    logger.info("Etapa 4: Gerando buffers de exclusão rígida e aplicando a Matriz de Decisão...")
    validate_stage_columns(vagos_gdf, STAGE4_REQUIRED_INPUT_COLUMNS, "Etapa 4 - Entrada Matriz")

    buffers_dict = infra.build_exclusion_buffers(
        buffer_poste=buffer_poste,
        buffer_fiacao=buffer_fiacao,
        buffer_tubulacao=buffer_tubulacao,
        buffer_gas=buffer_gas,
        buffer_bueiro=buffer_bueiro,
    )
    infra_lines_gdf = infra.build_infra_lines(target_crs=DEFAULT_CRS)
    infra_points_gdf = infra.build_infra_points(target_crs=DEFAULT_CRS)

    camadas_usadas = infra.get_summary_counts()
    logger.info(
        f"[Inventário de Camadas Utilizadas - {ctx.municipio_slug.upper()}] "
        + " | ".join(f"{k}: {v} feições" for k, v in camadas_usadas.items())
    )
    with open(ctx.run_output_dir / "camadas_utilizadas.json", "w", encoding="utf-8") as f:
        json.dump(camadas_usadas, f, indent=2)

    evaluated_gdf = apply_decision_matrix_exclusions(vagos_gdf, buffers_dict)

    evaluated_gdf[COL_D_TUBULACAO] = compute_nearest_distance_optimized(evaluated_gdf, infra.all_pipes)
    evaluated_gdf[COL_D_BUEIRO] = compute_nearest_distance_optimized(evaluated_gdf, infra.bueiro)
    evaluated_gdf[COL_FIACAO_PRESENTE] = evaluated_gdf[COL_D_RE] <= RAIO_PRESENCA_FIACAO_M
    evaluated_gdf[COL_TUBULACAO_PROXIMA] = evaluated_gdf[COL_D_TUBULACAO] < DIST_MIN_TUBULACAO_RAIZ_M
    evaluated_gdf[COL_BUEIRO_PROXIMO] = evaluated_gdf[COL_D_BUEIRO] < BUFFER_BUEIRO_M
    validate_stage_columns(evaluated_gdf, STAGE4_REQUIRED_OUTPUT_COLUMNS, "Etapa 4 - Saída Matriz")

    art_matriz = save_decision_matrix_artifact(
        centroids_gdf=evaluated_gdf,
        buffers_dict=buffers_dict,
        municipio_slug=ctx.municipio_slug,
        spectral_index=ctx.spectral_index,
        infra_lines_gdf=infra_lines_gdf,
        infra_points_gdf=infra_points_gdf,
    )
    logger.info(f"[Etapa 4 Concluída] Artefato físico: {art_matriz}")

    return Stage4Result(
        evaluated_gdf=evaluated_gdf,
        buffers_dict=buffers_dict,
        camadas_usadas=camadas_usadas,
        infra_lines_gdf=infra_lines_gdf,
        infra_points_gdf=infra_points_gdf,
    )


def run_stage_5(
    ctx: RunContext,
    evaluated_gdf: gpd.GeoDataFrame,
    df_species: pd.DataFrame,
    initial_funnel_counts: dict[str, int],
) -> Stage5Result:
    """
    Etapa 5: Seleção Botânica Automatizada por Município e Ranqueamento.
    """
    logger.info("Etapa 5: Selecionando a Espécie Ideal nativa regional para cada cova viável...")
    validate_stage_columns(evaluated_gdf, STAGE5_REQUIRED_INPUT_COLUMNS, "Etapa 5 - Entrada Espécies")
    if df_species is not None and not df_species.empty:
        validate_stage_columns(df_species, SPECIES_DF_MINIMUM_COLUMNS, "Etapa 5 - Base de Espécies")

    final_gdf = select_best_species_for_centroids(evaluated_gdf, df_species)
    validate_stage_columns(final_gdf, STAGE5_REQUIRED_OUTPUT_COLUMNS, "Etapa 5 - Saída Espécies")

    art_especies = save_species_selection_artifact(final_gdf, ctx.municipio_slug, spectral_index=ctx.spectral_index)
    aptas_count = int((final_gdf["qtd_especies_aptas"] > 0).sum())
    top_dist = dict(final_gdf["especie_recomendada"].dropna().value_counts().head(5))
    logger.info(
        f"[Etapa 5 Concluída] {aptas_count} covas com espécies aptas. Top 5 recomendadas: {top_dist}. Artefatos: {art_especies}"
    )

    funil_csv_path = export_funil_descarte(
        evaluated_gdf=evaluated_gdf,
        municipio_slug=ctx.municipio_slug,
        output_dir=ctx.run_output_dir,
        final_gdf=final_gdf,
        initial_counts=initial_funnel_counts,
    )
    logger.info(f"[Funil de Descarte] Artefato consolidado exportado: {funil_csv_path}")

    return Stage5Result(
        final_gdf=final_gdf,
        funil_csv_path=Path(funil_csv_path),
        aptas_count=aptas_count,
        top_recommended=top_dist,
    )
