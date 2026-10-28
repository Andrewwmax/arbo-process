"""
Script Principal de Execução do Pipeline arbo-process (Etapas 2 a 5) com Dados Reais.

Uso:
    python main.py --municipio saomateus
    python main.py --municipio colatina
    python main.py --municipio linhares
    python main.py --municipio vitoria
"""

import sys
import json
import argparse
import rasterio
import pandas as pd
import geopandas as gpd

from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Union

from src.utils import find_first_file, find_matching_file, find_base_multispectral_raster
from src.indices import calculate_index_from_fused_raster
from src.config import (
    ARBO_LOG_FILE,
    DEFAULT_BAND_RED,
    DEFAULT_BAND_NIR,
    validate_weights,
    DEFAULT_CRS,
    DATA_DIR,
    OUTPUT_DIR,
    get_output_dir,
    set_run_output_context,
    AVAILABLE_LOCATIONS,
    DEFAULT_LOCATION,
    LOCATION_ALIASES,
    KEYWORDS_CALCADA,
    KEYWORDS_POSTE,
    KEYWORDS_TENSAO_BT,
    KEYWORDS_TENSAO_MT,
    KEYWORDS_ESGOTO,
    KEYWORDS_AGUA,
    KEYWORDS_GAS,
    KEYWORDS_BUEIRO,
    KEYWORDS_BAIRRO,
    KEYWORDS_ESPECIES,
    KEYWORDS_RASTER,
    KEYWORDS_FUSED_RASTER,
    DEFAULT_SPECTRAL_INDEX,
    AVAILABLE_SPECTRAL_INDICES,
    CUSTOM_VEGETATION_RASTER_PATH,
    CUSTOM_FUSED_RASTER_PATH,
    CUSTOM_SIDEWALK_VECTOR_PATH,
    CUSTOM_SPECIES_CSV_PATH,
    MAX_INDEX_THRESHOLD,
    MIN_SIDEWALK_WIDTH,
    SAMPLE_DISTANCE,
    DBSCAN_RADIUS_M,
    FOCAL_WINDOW_SIZE,
    WEIGHT_SIDEWALK_WIDTH,
    WEIGHT_POST_DISTANCE,
    WEIGHT_POWERLINE_DIST,
    BUFFER_POSTE_M,
    BUFFER_FIACAO_M,
    BUFFER_TUBULACAO_M,
    BUFFER_GAS_M,
    BUFFER_BUEIRO_M,
    RAIO_PRESENCA_FIACAO_M,
    DIST_MIN_TUBULACAO_RAIZ_M,
    SENTINEL_NO_LAYER_DISTANCE,
    EXPORT_MAP_IMAGES,
    EXPORT_COMPARATIVES,
    EXPORT_STATISTICS_LATEX,
    SIDEWALK_MIN_REAL_WIDTH,
)
from src.export.consolidar_estatisticas_latex import executar_consolidacao
from src.context import RunContext
from src.logs.the_logger import get_app_logger
from src.preprocessing.candidate_mask import (
    process_ndvi_tif_file,
    save_candidate_centroids_artifact,
    export_masked_ndvi_tif,
    preprocess_and_normalize_spectral_raster,
    crop_raster_by_polygon,
    compute_radiometric_statistics_from_raster,
)
from src.preprocessing.spatial_clustering import (
    cluster_vacant_centroids,
    consolidate_cluster_representatives,
)
from src.analysis.priority_heatmap import (
    generate_priority_heatmap_raster,
    export_priority_heatmap_vector,
)
from src.analysis.sidewalk_statistics import (
    compute_sidewalk_statistics,
    format_statistics_table,
    export_sidewalk_statistics_artifacts,
)
from src.analysis.funil_descarte import export_funil_descarte
from src.metrics.spatial_metric import (
    calculate_spatial_metric_value,
    calculate_spatial_metric_optimized,
    compute_nearest_distance,
    compute_nearest_distance_optimized,
    save_spatial_metric_artifact,
)
from src.decision_matrix.buffers_exclusion import (
    generate_exclusion_buffers,
    apply_decision_matrix_exclusions,
    save_decision_matrix_artifact,
)
from src.species_selection.botanical_engine import (
    select_best_species_for_centroids,
    save_species_selection_artifact,
)
from src.visualization.map_exporter import (
    export_all_pipeline_stage_maps,
    export_all_comparative_stage_maps,
)
from src.width_analysis.main import analyze_polygon_width
from src.validation.schema_validator import (
    ensure_metric_crs,
    sanitize_geometries,
    validate_required_columns,
)
from src.columns import (
    COL_LARGURA_CALCADA,
    COL_D_P,
    COL_D_RE,
    COL_ME_P,
    COL_D_TUBULACAO,
    COL_D_BUEIRO,
    COL_FIACAO_PRESENTE,
    COL_TUBULACAO_PROXIMA,
    COL_BUEIRO_PROXIMO,
    STAGE2_REQUIRED_OUTPUT_COLUMNS,
    STAGE3_REQUIRED_INPUT_COLUMNS,
    STAGE3_REQUIRED_OUTPUT_COLUMNS,
    STAGE4_REQUIRED_INPUT_COLUMNS,
    STAGE4_REQUIRED_OUTPUT_COLUMNS,
    STAGE5_REQUIRED_INPUT_COLUMNS,
    STAGE5_REQUIRED_OUTPUT_COLUMNS,
    SPECIES_DF_MINIMUM_COLUMNS,
    validate_stage_columns,
)

try:
    from pyogrio.errors import DataSourceError
except ImportError:
    class DataSourceError(Exception):  # type: ignore
        pass

logger = get_app_logger()


def _read_vector_safely_projected(path: Union[str, Path], expected_crs: str = DEFAULT_CRS) -> gpd.GeoDataFrame:
    """Carrega camada vetorial, sanitiza geometrias e assegura CRS métrico projetado."""
    gdf = gpd.read_file(path)
    return ensure_metric_crs(sanitize_geometries(gdf), expected_crs=expected_crs)


def load_layer_safely(
    path: Optional[Union[str, Path]],
    layer_name: str,
    expected_crs: str = DEFAULT_CRS,
    required: bool = False,
) -> Optional[gpd.GeoDataFrame]:
    """
    Carrega camada vetorial com captura de exceções específicas, validação de CRS e log detalhado (A1).
    """
    if not path or not Path(path).exists():
        if required:
            raise FileNotFoundError(f"Camada obrigatória '{layer_name}' não encontrada: {path}")
        return None

    try:
        gdf = _read_vector_safely_projected(path, expected_crs=expected_crs)
        logger.info(f"Camada '{layer_name}' carregada com sucesso ({len(gdf)} feições): {Path(path).name}")
        return gdf
    except (DataSourceError, FileNotFoundError, ValueError, OSError) as e:
        msg = f"Falha ao carregar camada '{layer_name}' ({path}): {type(e).__name__} - {e}"
        if required:
            logger.error(msg)
            raise
        logger.warning(msg)
        return None
    except Exception as e:
        msg = f"Erro inesperado ao carregar camada '{layer_name}' ({path}): {type(e).__name__} - {e}"
        if required:
            logger.error(msg)
            raise
        logger.warning(msg)
        return None


def resolve_municipality_data_paths(
    base_dir: Optional[Path] = None,
    municipio_slug: Optional[str] = None,
    custom_vegetation_raster_path: Optional[str] = None,
    custom_fused_raster_path: Optional[str] = None,
    custom_sidewalk_vector_path: Optional[str] = None,
    custom_species_csv_path: Optional[str] = None,
) -> Dict[str, Optional[Path]]:
    """
    Mapeia os caminhos reais dos arquivos de entrada (.tif, .gpkg e .csv) para um determinado local
    (cidade_bairro), buscando estritamente na pasta de primeiro nível sob base_dir / location_slug.
    """
    base_dir = Path(base_dir) if base_dir else DATA_DIR
    slug_raw = (municipio_slug or DEFAULT_LOCATION).strip().lower()
    location_slug = LOCATION_ALIASES.get(slug_raw, slug_raw)

    if (base_dir / location_slug).is_dir():
        location_dir = base_dir / location_slug
    elif (base_dir / slug_raw).is_dir():
        location_dir = base_dir / slug_raw
    elif base_dir.is_dir() and (custom_vegetation_raster_path or custom_sidewalk_vector_path or custom_fused_raster_path):
        location_dir = base_dir
    else:
        raise FileNotFoundError(
            f"Diretório do local de estudo não encontrado: {base_dir / location_slug}. "
            f"Locais disponíveis: {AVAILABLE_LOCATIONS}"
        )

    # 1. Raster multiespectral bruto de satélite (CLI > ENV > busca na pasta do local)
    if custom_vegetation_raster_path and Path(custom_vegetation_raster_path).exists():
        raster_tif = Path(custom_vegetation_raster_path)
    elif CUSTOM_VEGETATION_RASTER_PATH and Path(CUSTOM_VEGETATION_RASTER_PATH).exists():
        raster_tif = Path(CUSTOM_VEGETATION_RASTER_PATH)
    else:
        raster_tif = find_base_multispectral_raster(location_dir, location_slug, KEYWORDS_RASTER)

    # 1.1. Raster fundido de 4 bandas RGB+NIR (CLI > ENV > busca na subpasta raster/ do local)
    if custom_fused_raster_path and Path(custom_fused_raster_path).exists():
        fused_raster_tif = Path(custom_fused_raster_path)
    elif CUSTOM_FUSED_RASTER_PATH and Path(CUSTOM_FUSED_RASTER_PATH).exists():
        fused_raster_tif = Path(CUSTOM_FUSED_RASTER_PATH)
    else:
        fused_raster_tif = find_matching_file(location_dir, KEYWORDS_FUSED_RASTER, extension="*.tif")

    # Se raster_tif não foi localizado mas fused_raster_tif existe, usa fused_raster_tif como base
    if raster_tif is None and fused_raster_tif is not None:
        raster_tif = fused_raster_tif

    # 2. Vetor de calçadas (CLI > ENV > busca na pasta do local)
    if custom_sidewalk_vector_path and Path(custom_sidewalk_vector_path).exists():
        calcada_gpkg = Path(custom_sidewalk_vector_path)
    elif CUSTOM_SIDEWALK_VECTOR_PATH and Path(CUSTOM_SIDEWALK_VECTOR_PATH).exists():
        calcada_gpkg = Path(CUSTOM_SIDEWALK_VECTOR_PATH)
    else:
        calcada_gpkg = find_matching_file(location_dir, KEYWORDS_CALCADA)

    # 3. Demais vetores de infraestrutura na pasta do local
    postes_gpkg = find_matching_file(location_dir, KEYWORDS_POSTE)
    tensao_bt_gpkg = find_matching_file(location_dir, KEYWORDS_TENSAO_BT)
    tensao_mt_gpkg = find_matching_file(location_dir, KEYWORDS_TENSAO_MT)
    esgoto_gpkg = find_matching_file(location_dir, KEYWORDS_ESGOTO)
    agua_gpkg = find_matching_file(location_dir, KEYWORDS_AGUA)
    gas_gpkg = find_matching_file(location_dir, KEYWORDS_GAS)
    bueiro_gpkg = find_matching_file(location_dir, KEYWORDS_BUEIRO)
    bairro_gpkg = find_matching_file(location_dir, KEYWORDS_BAIRRO)

    # 4. Tabela de espécies botânicas (CLI > ENV > busca na pasta do local)
    if custom_species_csv_path and Path(custom_species_csv_path).exists():
        species_csv = Path(custom_species_csv_path)
    elif CUSTOM_SPECIES_CSV_PATH and Path(CUSTOM_SPECIES_CSV_PATH).exists():
        species_csv = Path(CUSTOM_SPECIES_CSV_PATH)
    else:
        species_csv = (
            find_matching_file(location_dir, KEYWORDS_ESPECIES, extension="*.csv")
            or find_first_file(location_dir, "*.csv")
        )

    paths = {
        "location_slug": location_slug,
        "location_dir": location_dir,
        "raster_tif": raster_tif,
        "fused_raster_tif": fused_raster_tif,
        "calcada_gpkg": calcada_gpkg,
        "postes_gpkg": postes_gpkg,
        "tensao_bt_gpkg": tensao_bt_gpkg,
        "tensao_mt_gpkg": tensao_mt_gpkg,
        "esgoto_gpkg": esgoto_gpkg,
        "agua_gpkg": agua_gpkg,
        "gas_gpkg": gas_gpkg,
        "bueiro_gpkg": bueiro_gpkg,
        "bairro_gpkg": bairro_gpkg,
        "species_csv": species_csv if species_csv and species_csv.exists() else None,
    }

    # Logging detalhado de rastreamento com logger.trace() para cada item resolvido
    for item_key, item_val in paths.items():
        logger.trace(f"[resolve_data_paths] {item_key}: {item_val}")

    return paths

resolve_location_data_paths = resolve_municipality_data_paths


def run_pipeline(
    municipio_slug: str,
    spectral_index: str = DEFAULT_SPECTRAL_INDEX,
    custom_vegetation_raster_path: Optional[str] = None,
    custom_fused_raster_path: Optional[str] = None,
    custom_sidewalk_vector_path: Optional[str] = None,
    custom_species_csv_path: Optional[str] = None,
    max_index_threshold: Optional[float] = None,
    max_ndvi: Optional[float] = None,
    min_sidewalk_width: float = MIN_SIDEWALK_WIDTH,
    min_real_sidewalk_width: float = SIDEWALK_MIN_REAL_WIDTH,
    sample_distance: float = SAMPLE_DISTANCE,
    dbscan_radius: float = DBSCAN_RADIUS_M,
    focal_window: int = FOCAL_WINDOW_SIZE,
    weight_sidewalk: float = WEIGHT_SIDEWALK_WIDTH,
    weight_post: float = WEIGHT_POST_DISTANCE,
    weight_powerline: float = WEIGHT_POWERLINE_DIST,
    buffer_poste: float = BUFFER_POSTE_M,
    buffer_fiacao: float = BUFFER_FIACAO_M,
    buffer_tubulacao: float = BUFFER_TUBULACAO_M,
    buffer_gas: float = BUFFER_GAS_M,
    buffer_bueiro: float = BUFFER_BUEIRO_M,
    export_maps: bool = EXPORT_MAP_IMAGES,
    export_comparatives: bool = EXPORT_COMPARATIVES,
    export_statistics: bool = EXPORT_STATISTICS_LATEX,
):
    spec_idx = spectral_index.upper()
    effective_max_index = (
        max_index_threshold
        if max_index_threshold is not None
        else (max_ndvi if max_ndvi is not None else MAX_INDEX_THRESHOLD)
    )
    logger.runtime(f"=== INICIANDO PIPELINE DE SELEÇÃO ARBÓREA ({spec_idx}): {municipio_slug.upper()} ===")
    validate_weights(w1=weight_sidewalk, w2=weight_post, w3=weight_powerline)

    paths = resolve_municipality_data_paths(
        base_dir=DATA_DIR,
        municipio_slug=municipio_slug,
        custom_vegetation_raster_path=custom_vegetation_raster_path,
        custom_fused_raster_path=custom_fused_raster_path,
        custom_sidewalk_vector_path=custom_sidewalk_vector_path,
        custom_species_csv_path=custom_species_csv_path,
    )
    municipio_slug = str(paths["location_slug"])
    resolved_slug = municipio_slug

    # -------------------------------------------------------------------------
    # Criação do Diretório Isolado de Execução: datetime + location_slug
    # -------------------------------------------------------------------------
    run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_output_dir = OUTPUT_DIR / f"{run_timestamp}_{municipio_slug}"
    run_output_dir.mkdir(parents=True, exist_ok=True)
    set_run_output_context(run_output_dir)
    try:
        run_ctx = RunContext(
            run_output_dir=run_output_dir,
            municipio_slug=municipio_slug,
            spectral_index=spec_idx,
            timestamp=run_timestamp,
            paths=paths,
            log_file=ARBO_LOG_FILE,
        )

        # -------------------------------------------------------------------------
        # Registro dos Parâmetros e Comando CLI da Execução em Arquivo TXT
        # -------------------------------------------------------------------------
        params_txt_content = (
            f"================================================================================\n"
            f"PARÂMETROS DE EXECUÇÃO — PIPELINE ARBO-PROCESS\n"
            f"================================================================================\n"
            f"Data e Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Local / Estudo de Caso: {municipio_slug}\n"
            f"Diretório da Execução: {run_output_dir}\n"
            f"Diretório Base Configurado (ARBO_OUTPUT_DIR): {OUTPUT_DIR}\n\n"
            f"--------------------------------------------------------------------------------\n"
            f"1. PARÂMETROS UTILIZADOS NESTA EXECUÇÃO:\n"
            f"--------------------------------------------------------------------------------\n"
            f"--local: {municipio_slug}\n"
            f"--spectral-index: {spec_idx}\n"
            f"--max-index-threshold: {effective_max_index}\n"
            f"--min-sidewalk-width: {min_sidewalk_width}\n"
            f"--min-real-sidewalk-width: {min_real_sidewalk_width}\n"
            f"--sample-distance: {sample_distance}\n"
            f"--dbscan-radius: {dbscan_radius}\n"
            f"--focal-window: {focal_window}\n"
            f"--weight-sidewalk: {weight_sidewalk}\n"
            f"--weight-post: {weight_post}\n"
            f"--weight-powerline: {weight_powerline}\n"
            f"--buffer-poste: {buffer_poste}\n"
            f"--buffer-fiacao: {buffer_fiacao}\n"
            f"--buffer-tubulacao: {buffer_tubulacao}\n"
            f"--buffer-bueiro: {buffer_bueiro}\n"
            f"--no-export: {not export_maps}\n"
            f"--export-comparatives: {export_comparatives}\n"
            f"--custom-vegetation-raster-path: {custom_vegetation_raster_path or 'None'}\n"
            f"--custom-fused-raster-path: {custom_fused_raster_path or 'None'}\n"
            f"--custom-sidewalk-vector-path: {custom_sidewalk_vector_path or 'None'}\n"
            f"--custom-species-csv-path: {custom_species_csv_path or 'None'}\n\n"
            f"--------------------------------------------------------------------------------\n"
            f"2. COMANDO EQUIVALENTE DE EXECUÇÃO (CLI):\n"
            f"--------------------------------------------------------------------------------\n"
            f"python main.py \\\n"
            f"  --local {municipio_slug} \\\n"
            f"  --spectral-index {spec_idx} \\\n"
            f"{'  --fused-raster-path ' + str(custom_fused_raster_path) + ' \\\n' if custom_fused_raster_path else ''}"
            f"  --max-index-threshold {effective_max_index} \\\n"
            f"  --min-sidewalk-width {min_sidewalk_width} \\\n"
            f"  --min-real-sidewalk-width {min_real_sidewalk_width} \\\n"
            f"  --sample-distance {sample_distance} \\\n"
            f"  --dbscan-radius {dbscan_radius} \\\n"
            f"  --focal-window {focal_window} \\\n"
            f"  --weight-sidewalk {weight_sidewalk} \\\n"
            f"  --weight-post {weight_post} \\\n"
            f"  --weight-powerline {weight_powerline} \\\n"
            f"  --buffer-poste {buffer_poste} \\\n"
            f"  --buffer-fiacao {buffer_fiacao} \\\n"
            f"  --buffer-tubulacao {buffer_tubulacao} \\\n"
            f"  --buffer-bueiro {buffer_bueiro}"
            f"{' --no-export' if not export_maps else ''}"
            f"{' --export-comparatives' if export_comparatives else ''}\n\n"
            f"--------------------------------------------------------------------------------\n"
            f"3. INSUMOS RESOLVIDOS PARA ESTA EXECUÇÃO:\n"
            f"--------------------------------------------------------------------------------\n"
            + "\n".join(f"{k}: {v}" for k, v in paths.items())
            + f"\n================================================================================\n"
        )
        (run_output_dir / "parametros_execucao.txt").write_text(params_txt_content, encoding="utf-8")
        logger.info(f"Parâmetros da execução e comando CLI salvos em: {run_output_dir / 'parametros_execucao.txt'}")

        logger.info(f"Diretório base de dados: {DATA_DIR}")
        logger.info(f"Diretório específico do local: {paths['location_dir']}")
        logger.info(f"Diretório de saída da execução: {run_output_dir}")

        # Validação dos arquivos essenciais
        if not paths["raster_tif"]:
            logger.error(f"Nenhum arquivo raster GeoTIFF (.tif) encontrado em {paths['location_dir']}")
            sys.exit(1)

        if not paths["calcada_gpkg"]:
            logger.error(f"Nenhum arquivo de calçada (.gpkg) encontrado em {paths['location_dir']}")
            sys.exit(1)

        if not paths["species_csv"]:
            logger.error(f"Nenhuma tabela de espécies (.csv) encontrada em {paths['location_dir']}")
            sys.exit(1)

        logger.info(f"Raster base de entrada ({spec_idx}) selecionado: {paths['raster_tif']}")
        if paths.get("fused_raster_tif"):
            logger.info(f"Raster fundido de 4 bandas detectado: {paths['fused_raster_tif']}")
        logger.info(f"Vetor de calçadas selecionado: {paths['calcada_gpkg']}")
        logger.info(f"Tabela de espécies selecionada: {paths['species_csv']}")

        # Carregamento da tabela de espécies
        df_species = pd.read_csv(paths["species_csv"])
        logger.info(f"Base de silvicultura carregada: {len(df_species)} espécies nativas registradas.")

        # -------------------------------------------------------------------------
        # Etapa 1: Pré-processamento e Normalização do Índice Espectral de Referência
        # -------------------------------------------------------------------------
        raw_raster_path = paths["raster_tif"]
        fused_raster_path = paths.get("fused_raster_tif")
        indices_output_dir = get_output_dir("01_Indices_Vegetacao")

        # Detecta se há imagem de 4 bandas (RGB + NIR) para cálculo direto com a classe Indice
        source_4bands_path = None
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
                municipio_slug=municipio_slug,
                spectral_index=spec_idx,
                overwrite=True,
            )
        else:
            logger.info(
                f"Etapa 1: Pré-processando raster para índice {spec_idx} "
                f"a partir de: {raw_raster_path.name if raw_raster_path else 'None'}..."
            )
            normalized_raster_path = preprocess_and_normalize_spectral_raster(
                input_tif_path=raw_raster_path,
                output_dir=indices_output_dir,
                municipio_slug=municipio_slug,
                spectral_index=spec_idx,
                overwrite=True,
            )

        # Atualiza paths["raster_tif"] para que todas as etapas seguintes utilizem o raster normalizado gerado
        paths["raster_tif"] = normalized_raster_path
        logger.info(f"Etapa 1: Raster normalizado ({spec_idx}) pronto para o workflow: {paths['raster_tif']}")

        # -------------------------------------------------------------------------
        # Etapa 2: Processamento do Raster de Vegetação e Extração dos Centroides Vagos
        # -------------------------------------------------------------------------
        logger.info("Etapa 2: Executando análise automática da largura local das calçadas (width_analysis)...")
        width_res = analyze_polygon_width(
            input_path=str(paths["calcada_gpkg"]),
            sample_distance=sample_distance,
        )
        width_pts_gdf = width_res.get("points_gdf")

        logger.info(f"Etapa 2: Processando raster GeoTIFF com índice {spec_idx} (< {effective_max_index}) com L_c local exata...")
        vagos_gdf = process_ndvi_tif_file(
            tif_path=str(paths["raster_tif"]),
            sidewalk_gpkg_path=str(paths["calcada_gpkg"]),
            max_index_threshold=effective_max_index,
            min_sidewalk_width=min_sidewalk_width,
            width_pts_gdf=width_pts_gdf,
            spectral_index=spec_idx,
        )

        if vagos_gdf.empty:
            logger.warning(f"Nenhum centroide vago atendeu aos critérios iniciais de {spec_idx} e calçada.")
            return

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

        output_tif_path = str(get_output_dir("01_Pixels_Vagos") / f"{spec_idx.lower()}_mascarado_{municipio_slug}.tif")
        export_masked_ndvi_tif(
            tif_path=str(paths["raster_tif"]),
            sidewalk_gpkg_path=str(paths["calcada_gpkg"]),
            output_tif_path=output_tif_path,
            max_index_threshold=effective_max_index,
            spectral_index=spec_idx,
        )
        # Se o índice for diferente de NDVI, manter cópia legada para ferramentas que esperam ndvi_mascarado
        if spec_idx != "NDVI":
            legacy_ndvi_path = str(get_output_dir("01_Pixels_Vagos") / f"ndvi_mascarado_{municipio_slug}.tif")
            try:
                import shutil
                shutil.copy2(output_tif_path, legacy_ndvi_path)
            except Exception:
                pass

        logger.info(f"[Etapa 2 Concluída] Artefato físico raster GeoTIFF mascarado: {output_tif_path}")

        # Geração do Mapa Diagnóstico de Prioridade Arbórea e Déficit Vegetal (output local complementar)
        priority_tif_path = str(get_output_dir("01_Pixels_Vagos") / f"mapa_prioridade_arborizacao_{municipio_slug}_{spec_idx.lower()}.tif")
        generate_priority_heatmap_raster(
            tif_path=str(paths["raster_tif"]),
            output_tif_path=priority_tif_path,
            window_size=focal_window,
        )
        priority_gpkg_path = str(get_output_dir("01_Pixels_Vagos") / f"mapa_prioridade_arborizacao_{municipio_slug}_{spec_idx.lower()}.gpkg")
        export_priority_heatmap_vector(vagos_gdf, priority_tif_path, priority_gpkg_path)

        # Geração do Raster Específico do Bairro para Cálculo de Estatísticas Radiométricas
        bairro_gpkg_file = paths.get("bairro_gpkg")
        if bairro_gpkg_file and Path(bairro_gpkg_file).exists():
            try:
                logger.info("Gerando rasters específicos recortados pelo bairro para cálculo de estatísticas radiométricas...")
                # 1. Raster de vegetação recortado exclusivamente para estatísticas do bairro
                bairro_veg_stat_path = indices_output_dir / f"{Path(paths['raster_tif']).stem}_bairro_estatisticas.tif"
                crop_raster_by_polygon(
                    raster_path=paths["raster_tif"],
                    polygon_path=bairro_gpkg_file,
                    output_path=bairro_veg_stat_path,
                    crop=True,
                )

                # 2. Raster de prioridade recortado exclusivamente pelo bairro
                bairro_prio_stat_path = get_output_dir("01_Pixels_Vagos") / f"mapa_prioridade_bairro_estatisticas_{municipio_slug}_{spec_idx.lower()}.tif"
                crop_raster_by_polygon(
                    raster_path=priority_tif_path,
                    polygon_path=bairro_gpkg_file,
                    output_path=bairro_prio_stat_path,
                    crop=True,
                )

                # 3. Cálculo das estatísticas radiométricas sobre a área exata do bairro
                rad_stats = compute_radiometric_statistics_from_raster(
                    veg_raster_path=bairro_veg_stat_path,
                    priority_raster_path=bairro_prio_stat_path,
                    municipio_slug=municipio_slug,
                    spectral_index=spec_idx,
                )
                rad_json_file = run_output_dir / "estatisticas_radiometricas.json"
                with open(rad_json_file, "w", encoding="utf-8") as f:
                    json.dump(rad_stats, f, indent=2, ensure_ascii=False)

                logger.runtime(
                    f"[Estatísticas Radiométricas - Bairro {municipio_slug.upper()}] "
                    f"Pixels Válidos: {rad_stats['total_pixels_validos']} | "
                    f"{spec_idx} Médio: {rad_stats['msavi_ndvi_medio']} | "
                    f"Dossel Denso: {rad_stats['dossel_denso_pct']}% | "
                    f"Vazios/Sem Veg: {rad_stats['superficies_sem_vegetacao_pct']}% | "
                    f"Prioridade PI Média: {rad_stats['indice_prioridade_pi_medio']}"
                )
            except Exception as e:
                logger.warning(f"Não foi possível gerar raster específico do bairro para estatísticas: {e}")

        # -------------------------------------------------------------------------
        # Etapa 3: Cálculo da Métrica Espacial (ME_p) com dados de infraestrutura
        # -------------------------------------------------------------------------
        logger.info("Etapa 3: Carregando camadas de infraestrutura cinza e medindo distâncias euclidianas...")
        validate_stage_columns(vagos_gdf, STAGE3_REQUIRED_INPUT_COLUMNS, "Etapa 3 - Entrada Métrica")

        # Carregamento seguro com captura de exceções específicas e validação de CRS (A1, M5)
        postes_gdf = load_layer_safely(paths.get("postes_gpkg"), "postes")
        bt_gdf = load_layer_safely(paths.get("tensao_bt_gpkg"), "tensao_bt")
        mt_gdf = load_layer_safely(paths.get("tensao_mt_gpkg"), "tensao_mt")

        tensao_gdfs = [g for g in [bt_gdf, mt_gdf] if g is not None and not g.empty]
        fiacao_gdf = pd.concat(tensao_gdfs, ignore_index=True) if tensao_gdfs else None

        # Medição contínua exata de D_p e D_re ponto-geometria (C1)
        d_p_vals = compute_nearest_distance_optimized(vagos_gdf, postes_gdf)
        d_re_vals = compute_nearest_distance_optimized(vagos_gdf, fiacao_gdf)

        vagos_gdf[COL_D_P] = d_p_vals
        vagos_gdf[COL_D_RE] = d_re_vals

        # Cálculo contínuo da Métrica Espacial (ME_p: 0 a 100):
        # Ponderação linear das três restrições urbanas normalizadas [0.0, 1.0]:
        # - Largura da calçada (w1 = weight_sidewalk, padrão 0.40): favorece calçadas mais largas
        # - Distância a postes (w2 = weight_post, padrão 0.30): favorece afastamento de luminárias
        # - Distância à fiação (w3 = weight_powerline, padrão 0.30): favorece afastamento de condutores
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

        art_metric = save_spatial_metric_artifact(vagos_gdf, municipio_slug, spectral_index=spec_idx)
        logger.info(f"[Etapa 3 Concluída] Artefato físico: {art_metric}")

        # -------------------------------------------------------------------------
        # Etapa 4: Matriz de Decisão por Buffers de Exclusão Rígida (2D/3D)
        # -------------------------------------------------------------------------
        logger.info("Etapa 4: Gerando buffers de exclusão rígida e aplicando a Matriz de Decisão...")
        validate_stage_columns(vagos_gdf, STAGE4_REQUIRED_INPUT_COLUMNS, "Etapa 4 - Entrada Matriz")

        buffers_dict = {}
        infra_lines_list = []
        infra_points_list = []

        if postes_gdf is not None and not postes_gdf.empty:
            buffers_dict["poste"] = generate_exclusion_buffers(postes_gdf, buffer_radius_m=buffer_poste)
            p_gdf = postes_gdf.copy()
            p_gdf["tipo_elemento"] = "Poste"
            infra_points_list.append(p_gdf[["geometry", "tipo_elemento"]])

        bueiro_gdf = load_layer_safely(paths.get("bueiro_gpkg"), "bueiro")
        if bueiro_gdf is not None and not bueiro_gdf.empty:
            buffers_dict["bueiro"] = generate_exclusion_buffers(bueiro_gdf, buffer_radius_m=buffer_bueiro)
            b_gdf = bueiro_gdf.copy()
            b_gdf["tipo_elemento"] = "Bueiro"
            infra_points_list.append(b_gdf[["geometry", "tipo_elemento"]])
            logger.info(f"Etapa 4: Rede de bueiros/drenagem incorporada com buffer de {buffer_bueiro}m.")

        if bt_gdf is not None and not bt_gdf.empty:
            bt_copy = bt_gdf.copy()
            bt_copy["tipo_rede"] = "BT"
            infra_lines_list.append(bt_copy[["geometry", "tipo_rede"]])

        if mt_gdf is not None and not mt_gdf.empty:
            mt_copy = mt_gdf.copy()
            mt_copy["tipo_rede"] = "MT"
            infra_lines_list.append(mt_copy[["geometry", "tipo_rede"]])

        if fiacao_gdf is not None and not fiacao_gdf.empty:
            buffers_dict["fiacao"] = generate_exclusion_buffers(fiacao_gdf, buffer_radius_m=buffer_fiacao)

        agua_gdf = load_layer_safely(paths.get("agua_gpkg"), "agua")
        if agua_gdf is not None and not agua_gdf.empty:
            a_copy = agua_gdf.copy()
            a_copy["tipo_rede"] = "Agua"
            infra_lines_list.append(a_copy[["geometry", "tipo_rede"]])

        esgoto_gdf = load_layer_safely(paths.get("esgoto_gpkg"), "esgoto")
        if esgoto_gdf is not None and not esgoto_gdf.empty:
            e_copy = esgoto_gdf.copy()
            e_copy["tipo_rede"] = "Esgoto"
            infra_lines_list.append(e_copy[["geometry", "tipo_rede"]])

        pipe_gdfs = [g for g in [esgoto_gdf, agua_gdf] if g is not None and not g.empty]
        if pipe_gdfs:
            tubulacao_gdf = pd.concat(pipe_gdfs, ignore_index=True)
            buffers_dict["tubulacao"] = generate_exclusion_buffers(tubulacao_gdf, buffer_radius_m=buffer_tubulacao)
            logger.info(f"Etapa 4: Tubulações subterrâneas consolidadas com buffer de {buffer_tubulacao}m ({len(tubulacao_gdf)} feições).")

        gas_gdf = load_layer_safely(paths.get("gas_gpkg"), "gas")
        if gas_gdf is not None and not gas_gdf.empty:
            buffers_dict["gas"] = generate_exclusion_buffers(gas_gdf, buffer_radius_m=buffer_gas)
            g_copy = gas_gdf.copy()
            g_copy["tipo_rede"] = "Gas"
            infra_lines_list.append(g_copy[["geometry", "tipo_rede"]])
            logger.info(f"Etapa 4: Rede de gás subterrâneo incorporada com buffer de {buffer_gas}m ({len(gas_gdf)} feições).")

        camadas_usadas = {
            "postes": len(postes_gdf) if postes_gdf is not None else 0,
            "tensao_bt": len(bt_gdf) if bt_gdf is not None else 0,
            "tensao_mt": len(mt_gdf) if mt_gdf is not None else 0,
            "fiacao_total": len(fiacao_gdf) if fiacao_gdf is not None else 0,
            "bueiro": len(bueiro_gdf) if bueiro_gdf is not None else 0,
            "agua": len(agua_gdf) if agua_gdf is not None else 0,
            "esgoto": len(esgoto_gdf) if esgoto_gdf is not None else 0,
            "gas": len(gas_gdf) if gas_gdf is not None else 0,
        }
        logger.info(
            f"[Inventário de Camadas Utilizadas - {municipio_slug.upper()}] "
            + " | ".join(f"{k}: {v} feições" for k, v in camadas_usadas.items())
        )
        with open(run_output_dir / "camadas_utilizadas.json", "w", encoding="utf-8") as f:
            json.dump(camadas_usadas, f, indent=2)

        infra_lines_gdf = (
            gpd.GeoDataFrame(pd.concat(infra_lines_list, ignore_index=True), crs=DEFAULT_CRS)
            if infra_lines_list
            else None
        )
        infra_points_gdf = (
            gpd.GeoDataFrame(pd.concat(infra_points_list, ignore_index=True), crs=DEFAULT_CRS)
            if infra_points_list
            else None
        )

        evaluated_gdf = apply_decision_matrix_exclusions(vagos_gdf, buffers_dict)

        # Medição contínua de distâncias a tubulações e bueiros para subsidiar regras botânicas (C3):
        # - all_pipes: consolida água, esgoto e gás canalizado para verificar conflito radicular
        # - fiacao_presente: d_re <= RAIO_PRESENCA_FIACAO_M (3.0m) impõe restrição de porte vertical (<= 5.0m)
        # - tubulacao_proxima: d_tubulacao < DIST_MIN_TUBULACAO_RAIZ_M (2.0m) exige raízes pivotantes profundas
        # - bueiro_proximo: d_bueiro < BUFFER_BUEIRO_M (1.5m) evita caducifólias para mitigar entupimento
        all_pipes = [g for g in [agua_gdf, esgoto_gdf, gas_gdf] if g is not None and not g.empty]
        tubulacao_geom_gdf = pd.concat(all_pipes, ignore_index=True) if all_pipes else None
        evaluated_gdf[COL_D_TUBULACAO] = compute_nearest_distance_optimized(evaluated_gdf, tubulacao_geom_gdf)
        evaluated_gdf[COL_D_BUEIRO] = compute_nearest_distance_optimized(evaluated_gdf, bueiro_gdf)
        evaluated_gdf[COL_FIACAO_PRESENTE] = evaluated_gdf[COL_D_RE] <= RAIO_PRESENCA_FIACAO_M
        evaluated_gdf[COL_TUBULACAO_PROXIMA] = evaluated_gdf[COL_D_TUBULACAO] < DIST_MIN_TUBULACAO_RAIZ_M
        evaluated_gdf[COL_BUEIRO_PROXIMO] = evaluated_gdf[COL_D_BUEIRO] < BUFFER_BUEIRO_M
        validate_stage_columns(evaluated_gdf, STAGE4_REQUIRED_OUTPUT_COLUMNS, "Etapa 4 - Saída Matriz")

        art_matriz = save_decision_matrix_artifact(
            centroids_gdf=evaluated_gdf,
            buffers_dict=buffers_dict,
            municipio_slug=municipio_slug,
            spectral_index=spec_idx,
            infra_lines_gdf=infra_lines_gdf,
            infra_points_gdf=infra_points_gdf,
        )
        logger.info(f"[Etapa 4 Concluída] Artefato físico: {art_matriz}")

        # -------------------------------------------------------------------------
        # Etapa 5: Seleção Botânica Automatizada por Município e Ranqueamento
        # -------------------------------------------------------------------------
        logger.info("Etapa 5: Selecionando a Espécie Ideal nativa regional para cada cova viável...")
        validate_stage_columns(evaluated_gdf, STAGE5_REQUIRED_INPUT_COLUMNS, "Etapa 5 - Entrada Espécies")
        if df_species is not None and not df_species.empty:
            validate_stage_columns(df_species, SPECIES_DF_MINIMUM_COLUMNS, "Etapa 5 - Base de Espécies")
        final_gdf = select_best_species_for_centroids(evaluated_gdf, df_species)
        validate_stage_columns(final_gdf, STAGE5_REQUIRED_OUTPUT_COLUMNS, "Etapa 5 - Saída Espécies")
        art_especies = save_species_selection_artifact(final_gdf, municipio_slug, spectral_index=spec_idx)
        aptas_count = int((final_gdf["qtd_especies_aptas"] > 0).sum())
        top_dist = dict(final_gdf["especie_recomendada"].dropna().value_counts().head(5))
        logger.info(
            f"[Etapa 5 Concluída] {aptas_count} covas com espécies aptas. Top 5 recomendadas: {top_dist}. Artefatos: {art_especies}"
        )

        funil_csv_path = export_funil_descarte(
            evaluated_gdf=evaluated_gdf,
            municipio_slug=municipio_slug,
            output_dir=run_output_dir,
            final_gdf=final_gdf,
            initial_counts=initial_funnel_counts,
        )
        logger.info(f"[Funil de Descarte] Artefato consolidado exportado: {funil_csv_path}")


        # -------------------------------------------------------------------------
        # Exportação Não-Intrusiva de Artefatos Cartográficos em Imagem PNG (300 DPI)
        # -------------------------------------------------------------------------
        active_params = {
            "spectral_index": spec_idx,
            "raster_tif_path": str(paths["raster_tif"]) if paths.get("raster_tif") else None,
            "calcada_gpkg_path": str(paths["calcada_gpkg"]) if paths.get("calcada_gpkg") else None,
            "max_index_threshold": effective_max_index,
            "max_ndvi": effective_max_index,
            "min_sidewalk_width": f"{min_sidewalk_width}m",
            "sample_distance": f"{sample_distance}m",
            "dbscan_radius": f"{dbscan_radius}m",
            "focal_window": focal_window,
            "pesos": f"({weight_sidewalk}, {weight_post}, {weight_powerline})",
            "buffers": f"(poste:{buffer_poste}m, fiação:{buffer_fiacao}m, tubo:{buffer_tubulacao}m, gás:{buffer_gas}m, bueiro:{buffer_bueiro}m)",
        }
        export_all_pipeline_stage_maps(
            municipio_slug=municipio_slug,
            export_enabled=export_maps,
            pipeline_params=active_params,
            export_comparatives=export_comparatives,
            bairro_gpkg_path=paths.get("bairro_gpkg"),
        )

        aptos_count = len(final_gdf[final_gdf["me_p"] > 0])
        logger.runtime(
            f"=== PIPELINE CONCLUÍDO PARA {municipio_slug.upper()}: "
            f"{aptos_count}/{len(final_gdf)} centroides aptos com espécies atribuídas. ==="
        )

        # -------------------------------------------------------------------------
        # Estatísticas e Métricas Lineares da Malha de Calçadas Urbanas
        # -------------------------------------------------------------------------
        try:
            width_pts = width_res.get("points_gdf") if "width_res" in locals() and isinstance(width_res, dict) else None
            centerline_gdf = width_res.get("centerline_gdf") if "width_res" in locals() and isinstance(width_res, dict) else None
            sidewalk_stats = compute_sidewalk_statistics(
                pts_gdf=width_pts,
                centerline_gdf=centerline_gdf,
                calcada_gdf=paths.get("calcada_gpkg"),
                min_real_width=min_real_sidewalk_width,
                min_accessible_width=min_sidewalk_width,
                sample_distance=sample_distance,
            )
            export_sidewalk_statistics_artifacts(
                stats=sidewalk_stats,
                output_dir=run_output_dir,
                municipio_slug=municipio_slug,
            )
            stats_table_text = format_statistics_table(sidewalk_stats, municipio_slug=municipio_slug)
            logger.runtime("\n" + stats_table_text)

            # Anexar ao arquivo de parâmetros de execução
            p_file = run_output_dir / "parametros_execucao.txt"
            if p_file.exists():
                with open(p_file, "a", encoding="utf-8") as f:
                    f.write("\n\n" + stats_table_text + "\n")
        except Exception as e:
            logger.warning(f"Falha ao consolidar estatísticas de calçadas: {e}")

        if export_statistics:
            try:
                logger.runtime("=== EXECUTANDO CONSOLIDAÇÃO GERAL DE ESTATÍSTICAS E GERAÇÃO DE LATEX ===")
                executar_consolidacao(output_root=OUTPUT_DIR)
            except Exception as e:
                logger.warning(f"Falha ao executar consolidação de estatísticas: {e}")

    finally:
        set_run_output_context(None)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipeline arbo-process de Seleção Arbórea (ENV + CLI Overrides)")
    parser.add_argument(
        "--local",
        "--municipio",
        "--cidade",
        dest="local",
        default=DEFAULT_LOCATION,
        help=f"Local/Município a processar (escolhas: {', '.join(AVAILABLE_LOCATIONS)}, padrão: {DEFAULT_LOCATION})",
    )
    parser.add_argument(
        "--spectral-index",
        "--index",
        choices=AVAILABLE_SPECTRAL_INDICES,
        default=DEFAULT_SPECTRAL_INDEX,
        help=f"Índice espectral de vegetação a calcular/utilizar ({', '.join(AVAILABLE_SPECTRAL_INDICES)}, padrão: {DEFAULT_SPECTRAL_INDEX})",
    )
    parser.add_argument(
        "--custom-vegetation-raster-path",
        "--raster-path",
        type=str,
        default=None,
        help="Caminho explícito para arquivo raster GeoTIFF (.tif) multiespectral ou de índice de vegetação",
    )
    parser.add_argument(
        "--fused-raster-path",
        "--custom-fused-raster-path",
        dest="custom_fused_raster_path",
        type=str,
        default=None,
        help="Caminho explícito para arquivo raster GeoTIFF (.tif) fundido de 4 bandas (RGB+NIR CBERS-4A)",
    )
    parser.add_argument(
        "--custom-sidewalk-vector-path",
        "--sidewalk-path",
        type=str,
        default=None,
        help="Caminho explícito para arquivo vetorial de calçadas (.gpkg/.geojson/.shp)",
    )
    parser.add_argument(
        "--custom-species-csv-path",
        "--species-path",
        type=str,
        default=None,
        help="Caminho explícito para arquivo tabular CSV com catálogo de espécies botânicas",
    )
    parser.add_argument(
        "--max-index-threshold",
        "--max-vegetation-threshold",
        "--max-ndvi",
        dest="max_index_threshold",
        type=float,
        default=MAX_INDEX_THRESHOLD,
        help=f"Corte máximo do índice espectral (NDVI/SAVI/OSAVI/MSAVI) para cova vaga (padrão {MAX_INDEX_THRESHOLD})",
    )
    parser.add_argument(
        "--min-sidewalk-width",
        type=float,
        default=MIN_SIDEWALK_WIDTH,
        help=f"Largura mínima de calçada transitável em metros (padrão {MIN_SIDEWALK_WIDTH}m)",
    )
    parser.add_argument(
        "--min-real-sidewalk-width",
        type=float,
        default=SIDEWALK_MIN_REAL_WIDTH,
        help=f"Largura mínima de calçada real em metros (padrão {SIDEWALK_MIN_REAL_WIDTH}m, abaixo disso é desconsiderada como calçada inexistente/virtual)",
    )
    parser.add_argument(
        "--sample-distance",
        type=float,
        default=SAMPLE_DISTANCE,
        help=f"Passo de amostragem na calçada em metros (padrão {SAMPLE_DISTANCE}m)",
    )
    parser.add_argument(
        "--dbscan-radius",
        type=float,
        default=DBSCAN_RADIUS_M,
        help=f"Raio do DBSCAN em metros para agrupamento de covas (padrão {DBSCAN_RADIUS_M}m)",
    )
    parser.add_argument(
        "--focal-window",
        type=int,
        default=FOCAL_WINDOW_SIZE,
        help=f"Janela focal em pixels para mapa de prioridade (padrão {FOCAL_WINDOW_SIZE})",
    )
    parser.add_argument(
        "--weight-sidewalk",
        type=float,
        default=WEIGHT_SIDEWALK_WIDTH,
        help=f"Peso w1 da largura da calçada (padrão {WEIGHT_SIDEWALK_WIDTH})",
    )
    parser.add_argument(
        "--weight-post",
        type=float,
        default=WEIGHT_POST_DISTANCE,
        help=f"Peso w2 da distância ao poste (padrão {WEIGHT_POST_DISTANCE})",
    )
    parser.add_argument(
        "--weight-powerline",
        type=float,
        default=WEIGHT_POWERLINE_DIST,
        help=f"Peso w3 da distância à fiação (padrão {WEIGHT_POWERLINE_DIST})",
    )
    parser.add_argument(
        "--buffer-poste",
        type=float,
        default=BUFFER_POSTE_M,
        help=f"Raio do buffer de exclusão de postes em metros (padrão {BUFFER_POSTE_M}m)",
    )
    parser.add_argument(
        "--buffer-fiacao",
        type=float,
        default=BUFFER_FIACAO_M,
        help=f"Raio do buffer de exclusão de fiação em metros (padrão {BUFFER_FIACAO_M}m)",
    )
    parser.add_argument(
        "--buffer-tubulacao",
        type=float,
        default=BUFFER_TUBULACAO_M,
        help=f"Raio do buffer de exclusão de tubulações em metros (padrão {BUFFER_TUBULACAO_M}m)",
    )
    parser.add_argument(
        "--buffer-gas",
        type=float,
        default=BUFFER_GAS_M,
        help=f"Raio do buffer de exclusão de gás subterrâneo em metros (padrão {BUFFER_GAS_M}m)",
    )
    parser.add_argument(
        "--buffer-bueiro",
        type=float,
        default=BUFFER_BUEIRO_M,
        help=f"Raio do buffer de exclusão de bueiros em metros (padrão {BUFFER_BUEIRO_M}m)",
    )
    parser.add_argument(
        "--no-export",
        action="store_false",
        dest="export_maps",
        help="Desativa a exportação automática de mapas em imagem PNG (ativada por padrão)",
    )
    parser.add_argument(
        "--export-comparatives",
        action="store_true",
        default=EXPORT_COMPARATIVES,
        help="Ativa a exportação de painéis comparativos multi-área (desativado por padrão)",
    )
    parser.add_argument(
        "--only-comparatives",
        action="store_true",
        default=False,
        help="Executa apenas a geração dos painéis comparativos consolidados de todas as áreas e sai",
    )
    parser.add_argument(
        "--export-statistics",
        action="store_true",
        default=EXPORT_STATISTICS_LATEX,
        help="Ativa a exportação de estatísticas consolidadas em CSV e preenchimento de LaTeX",
    )
    parser.add_argument(
        "--only-statistics",
        action="store_true",
        default=False,
        help="Executa apenas a consolidação das estatísticas das últimas execuções e preenchimento de LaTeX e sai",
    )
    args = parser.parse_args()

    if args.only_comparatives:
        logger.runtime(f"=== GERANDO APENAS PAINÉIS COMPARATIVOS MULTI-ÁREA ({args.spectral_index.upper()}) ===")
        export_all_comparative_stage_maps(
            export_enabled=True,
            spectral_index=args.spectral_index.upper(),
        )
        logger.runtime("=== PAINÉIS COMPARATIVOS FINALIZADOS COM SUCESSO ===")
        sys.exit(0)

    if args.only_statistics:
        logger.runtime("=== GERANDO APENAS CONSOLIDAÇÃO DE ESTATÍSTICAS E LATEX ===")
        executar_consolidacao(output_root=OUTPUT_DIR)
        logger.runtime("=== CONSOLIDAÇÃO FINALIZADA COM SUCESSO ===")
        sys.exit(0)

    run_pipeline(
        municipio_slug=args.local,
        spectral_index=args.spectral_index,
        custom_vegetation_raster_path=args.custom_vegetation_raster_path,
        custom_fused_raster_path=args.custom_fused_raster_path,
        custom_sidewalk_vector_path=args.custom_sidewalk_vector_path,
        custom_species_csv_path=args.custom_species_csv_path,
        max_index_threshold=args.max_index_threshold,
        min_sidewalk_width=args.min_sidewalk_width,
        min_real_sidewalk_width=args.min_real_sidewalk_width,
        sample_distance=args.sample_distance,
        dbscan_radius=args.dbscan_radius,
        focal_window=args.focal_window,
        weight_sidewalk=args.weight_sidewalk,
        weight_post=args.weight_post,
        weight_powerline=args.weight_powerline,
        buffer_poste=args.buffer_poste,
        buffer_fiacao=args.buffer_fiacao,
        buffer_tubulacao=args.buffer_tubulacao,
        buffer_gas=args.buffer_gas,
        buffer_bueiro=args.buffer_bueiro,
        export_maps=args.export_maps,
        export_comparatives=args.export_comparatives,
        export_statistics=args.export_statistics,
    )
