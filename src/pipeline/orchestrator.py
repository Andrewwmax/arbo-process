"""
Orquestrador Principal do Pipeline arbo-process (Item 3.07 / A4).

Fornece build_run_context, resolução de caminhos, execução desacoplada
das etapas 1 a 5 e retorno de PipelineResult com tratamento estruturado de erros.
"""

from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
from typing import Any, Optional

import geopandas as gpd
import pandas as pd

from src.analysis.sidewalk_statistics import (
    compute_sidewalk_statistics,
    export_sidewalk_statistics_artifacts,
    format_statistics_table,
)
from src.config import (
    ARBO_LOG_FILE,
    AVAILABLE_LOCATIONS,
    BUFFER_BUEIRO_M,
    BUFFER_FIACAO_M,
    BUFFER_GAS_M,
    BUFFER_POSTE_M,
    BUFFER_TUBULACAO_M,
    CUSTOM_FUSED_RASTER_PATH,
    CUSTOM_SIDEWALK_VECTOR_PATH,
    CUSTOM_SPECIES_CSV_PATH,
    CUSTOM_VEGETATION_RASTER_PATH,
    DATA_DIR,
    DBSCAN_RADIUS_M,
    DEFAULT_CRS,
    DEFAULT_LOCATION,
    DEFAULT_SPECTRAL_INDEX,
    EXPORT_COMPARATIVES,
    EXPORT_MAP_IMAGES,
    EXPORT_STATISTICS_LATEX,
    FOCAL_WINDOW_SIZE,
    KEYWORDS_BAIRRO,
    KEYWORDS_CALCADA,
    KEYWORDS_ESPECIES,
    KEYWORDS_FUSED_RASTER,
    KEYWORDS_RASTER,
    LOCATION_ALIASES,
    MAX_INDEX_THRESHOLD,
    MIN_SIDEWALK_WIDTH,
    OUTPUT_DIR,
    SAMPLE_DISTANCE,
    SIDEWALK_MIN_REAL_WIDTH,
    WEIGHT_POST_DISTANCE,
    WEIGHT_POWERLINE_DIST,
    WEIGHT_SIDEWALK_WIDTH,
    set_run_output_context,
    validate_weights,
)
from src.context import RunContext
from src.export.consolidar_estatisticas_latex import executar_consolidacao
from src.infrastructure import INFRA_LAYER_SPECS, InfraLayers, load_infrastructure
from src.logs.the_logger import get_app_logger
from src.pipeline.exceptions import MissingInputError, PipelineExecutionError
from src.pipeline.stages import (
    Stage2Result,
    Stage4Result,
    Stage5Result,
    run_stage_1,
    run_stage_2,
    run_stage_3,
    run_stage_4,
    run_stage_5,
)
from src.utils import (
    find_base_multispectral_raster,
    find_first_file,
    find_matching_file,
)
from src.visualization.map_exporter import export_all_pipeline_stage_maps

logger = get_app_logger()


@dataclass
class PipelineResult:
    """Estrutura com os resultados completos de uma execução do pipeline."""

    context: RunContext
    normalized_raster_path: Optional[Path] = None
    vagos_gdf: Optional[gpd.GeoDataFrame] = None
    stage2_result: Optional[Stage2Result] = None
    stage4_result: Optional[Stage4Result] = None
    stage5_result: Optional[Stage5Result] = None
    final_gdf: Optional[gpd.GeoDataFrame] = None
    df_species: Optional[pd.DataFrame] = None
    infra: Optional[InfraLayers] = None
    funnel_counts: dict[str, int] = field(default_factory=dict)
    sidewalk_stats: Optional[dict[str, Any]] = None
    funnel_csv_path: Optional[Path] = None

    @property
    def evaluated_gdf(self) -> Optional[gpd.GeoDataFrame]:
        """Acesso facilitado ao GeoDataFrame avaliado pela Matriz de Decisão."""
        if self.stage4_result is not None:
            return self.stage4_result.evaluated_gdf
        return None

    @property
    def aptos_count(self) -> int:
        """Contagem de centroides classificados como aptos (ME_p > 0)."""
        if self.final_gdf is not None and not self.final_gdf.empty and "me_p" in self.final_gdf.columns:
            return int((self.final_gdf["me_p"] > 0).sum())
        return 0

    @property
    def output_dir(self) -> Path:
        """Diretório de saída isolado desta execução."""
        return self.context.run_output_dir


def resolve_municipality_data_paths(
    base_dir: Optional[Path] = None,
    municipio_slug: Optional[str] = None,
    custom_vegetation_raster_path: Optional[str] = None,
    custom_fused_raster_path: Optional[str] = None,
    custom_sidewalk_vector_path: Optional[str] = None,
    custom_species_csv_path: Optional[str] = None,
) -> dict[str, Optional[Path]]:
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

    # 3. Demais vetores de infraestrutura na pasta do local via INFRA_LAYER_SPECS (A8)
    infra_layer_paths = {
        spec.path_key: find_matching_file(location_dir, spec.keywords)
        for spec in INFRA_LAYER_SPECS
    }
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
        **infra_layer_paths,
        "bairro_gpkg": bairro_gpkg,
        "species_csv": species_csv if species_csv and species_csv.exists() else None,
    }

    # Logging detalhado de rastreamento com logger.trace() para cada item resolvido
    for item_key, item_val in paths.items():
        logger.trace(f"[resolve_data_paths] {item_key}: {item_val}")

    return paths


resolve_location_data_paths = resolve_municipality_data_paths


def build_run_context(
    municipio_slug: str,
    spectral_index: str = DEFAULT_SPECTRAL_INDEX,
    custom_vegetation_raster_path: Optional[str] = None,
    custom_fused_raster_path: Optional[str] = None,
    custom_sidewalk_vector_path: Optional[str] = None,
    custom_species_csv_path: Optional[str] = None,
    base_dir: Optional[Path] = None,
    output_dir: Optional[Path] = None,
    run_timestamp: Optional[str] = None,
    params_for_txt: Optional[dict[str, Any]] = None,
    resume_run_dir: Optional[Path | str] = None,
) -> RunContext:
    """
    Constrói e inicializa o RunContext validando todos os insumos obrigatórios.

    Raises:
        MissingInputError: Caso o diretório, raster, vetor de calçadas ou tabela de espécies não sejam encontrados.
    """
    spec_idx = spectral_index.upper()
    data_directory = base_dir or DATA_DIR
    output_directory = output_dir or OUTPUT_DIR

    try:
        paths = resolve_municipality_data_paths(
            base_dir=data_directory,
            municipio_slug=municipio_slug,
            custom_vegetation_raster_path=custom_vegetation_raster_path,
            custom_fused_raster_path=custom_fused_raster_path,
            custom_sidewalk_vector_path=custom_sidewalk_vector_path,
            custom_species_csv_path=custom_species_csv_path,
        )
    except FileNotFoundError as err:
        raise MissingInputError(str(err)) from err

    resolved_slug = str(paths["location_slug"])

    # Validação explícita de insumos obrigatórios (A4)
    if not paths["raster_tif"]:
        raise MissingInputError(
            f"Nenhum arquivo raster GeoTIFF (.tif) encontrado em {paths['location_dir']}"
        )
    if not paths["calcada_gpkg"]:
        raise MissingInputError(
            f"Nenhum arquivo de calçada (.gpkg) encontrado em {paths['location_dir']}"
        )
    if not paths["species_csv"]:
        raise MissingInputError(
            f"Nenhuma tabela de espécies (.csv) encontrada em {paths['location_dir']}"
        )

    if resume_run_dir:
        run_output_dir = Path(resume_run_dir)
        if not run_output_dir.exists() or not run_output_dir.is_dir():
            raise MissingInputError(
                f"Diretório de retomada (--resume-run) não encontrado ou inválido: {run_output_dir}"
            )
        ts = run_timestamp or run_output_dir.name.split("_")[0]
    else:
        ts = run_timestamp or datetime.now().strftime("%Y%m%d_%H%M%S")
        run_output_dir = output_directory / f"{ts}_{resolved_slug}"
        run_output_dir.mkdir(parents=True, exist_ok=True)
    set_run_output_context(run_output_dir)

    run_ctx = RunContext(
        run_output_dir=run_output_dir,
        municipio_slug=resolved_slug,
        spectral_index=spec_idx,
        timestamp=ts,
        paths=paths,
        log_file=ARBO_LOG_FILE,
    )

    # Registro de parâmetros em arquivo TXT para reprodutibilidade
    p = params_for_txt or {}
    eff_threshold = p.get("effective_max_index", MAX_INDEX_THRESHOLD)
    params_txt_content = (
        f"================================================================================\n"
        f"PARÂMETROS DE EXECUÇÃO — PIPELINE ARBO-PROCESS\n"
        f"================================================================================\n"
        f"Data e Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"Local / Estudo de Caso: {resolved_slug}\n"
        f"Diretório da Execução: {run_output_dir}\n"
        f"Diretório Base Configurado (ARBO_OUTPUT_DIR): {output_directory}\n\n"
        f"--------------------------------------------------------------------------------\n"
        f"1. PARÂMETROS UTILIZADOS NESTA EXECUÇÃO:\n"
        f"--------------------------------------------------------------------------------\n"
        f"--local: {resolved_slug}\n"
        f"--spectral-index: {spec_idx}\n"
        f"--max-index-threshold: {eff_threshold}\n"
        f"--min-sidewalk-width: {p.get('min_sidewalk_width', MIN_SIDEWALK_WIDTH)}\n"
        f"--min-real-sidewalk-width: {p.get('min_real_sidewalk_width', SIDEWALK_MIN_REAL_WIDTH)}\n"
        f"--sample-distance: {p.get('sample_distance', SAMPLE_DISTANCE)}\n"
        f"--dbscan-radius: {p.get('dbscan_radius', DBSCAN_RADIUS_M)}\n"
        f"--focal-window: {p.get('focal_window', FOCAL_WINDOW_SIZE)}\n"
        f"--weight-sidewalk: {p.get('weight_sidewalk', WEIGHT_SIDEWALK_WIDTH)}\n"
        f"--weight-post: {p.get('weight_post', WEIGHT_POST_DISTANCE)}\n"
        f"--weight-powerline: {p.get('weight_powerline', WEIGHT_POWERLINE_DIST)}\n"
        f"--buffer-poste: {p.get('buffer_poste', BUFFER_POSTE_M)}\n"
        f"--buffer-fiacao: {p.get('buffer_fiacao', BUFFER_FIACAO_M)}\n"
        f"--buffer-tubulacao: {p.get('buffer_tubulacao', BUFFER_TUBULACAO_M)}\n"
        f"--buffer-bueiro: {p.get('buffer_bueiro', BUFFER_BUEIRO_M)}\n"
        f"--no-export: {not p.get('export_maps', EXPORT_MAP_IMAGES)}\n"
        f"--export-comparatives: {p.get('export_comparatives', EXPORT_COMPARATIVES)}\n"
        f"--from-stage: {p.get('from_stage', 1)}\n"
        f"--overwrite: {p.get('overwrite', True)}\n"
        f"--resume-run: {resume_run_dir or 'None'}\n"
        f"--custom-vegetation-raster-path: {custom_vegetation_raster_path or 'None'}\n"
        f"--custom-fused-raster-path: {custom_fused_raster_path or 'None'}\n"
        f"--custom-sidewalk-vector-path: {custom_sidewalk_vector_path or 'None'}\n"
        f"--custom-species-csv-path: {custom_species_csv_path or 'None'}\n\n"
        f"--------------------------------------------------------------------------------\n"
        f"2. COMANDO EQUIVALENTE DE EXECUÇÃO (CLI):\n"
        f"--------------------------------------------------------------------------------\n"
        f"python main.py \\\n"
        f"  --local {resolved_slug} \\\n"
        f"  --spectral-index {spec_idx} \\\n"
        f"{'  --fused-raster-path ' + str(custom_fused_raster_path) + ' \\\n' if custom_fused_raster_path else ''}"
        f"  --max-index-threshold {eff_threshold} \\\n"
        f"  --min-sidewalk-width {p.get('min_sidewalk_width', MIN_SIDEWALK_WIDTH)} \\\n"
        f"  --min-real-sidewalk-width {p.get('min_real_sidewalk_width', SIDEWALK_MIN_REAL_WIDTH)} \\\n"
        f"  --sample-distance {p.get('sample_distance', SAMPLE_DISTANCE)} \\\n"
        f"  --dbscan-radius {p.get('dbscan_radius', DBSCAN_RADIUS_M)} \\\n"
        f"  --focal-window {p.get('focal_window', FOCAL_WINDOW_SIZE)} \\\n"
        f"  --weight-sidewalk {p.get('weight_sidewalk', WEIGHT_SIDEWALK_WIDTH)} \\\n"
        f"  --weight-post {p.get('weight_post', WEIGHT_POST_DISTANCE)} \\\n"
        f"  --weight-powerline {p.get('weight_powerline', WEIGHT_POWERLINE_DIST)} \\\n"
        f"  --buffer-poste {p.get('buffer_poste', BUFFER_POSTE_M)} \\\n"
        f"  --buffer-fiacao {p.get('buffer_fiacao', BUFFER_FIACAO_M)} \\\n"
        f"  --buffer-tubulacao {p.get('buffer_tubulacao', BUFFER_TUBULACAO_M)} \\\n"
        f"  --buffer-bueiro {p.get('buffer_bueiro', BUFFER_BUEIRO_M)}"
        f"{' --no-export' if not p.get('export_maps', True) else ''}"
        f"{' --export-comparatives' if p.get('export_comparatives', False) else ''}"
        f"{' --from-stage ' + str(p.get('from_stage', 1)) if p.get('from_stage', 1) > 1 else ''}"
        f"{' --resume-run ' + str(resume_run_dir) if resume_run_dir else ''}"
        f"{' --no-overwrite' if not p.get('overwrite', True) else ''}\n\n"
        f"--------------------------------------------------------------------------------\n"
        f"3. INSUMOS RESOLVIDOS PARA ESTA EXECUÇÃO:\n"
        f"--------------------------------------------------------------------------------\n"
        + "\n".join(f"{k}: {v}" for k, v in paths.items())
        + f"\n================================================================================\n"
    )

    p_file = run_output_dir / "parametros_execucao.txt"
    if resume_run_dir and p_file.exists():
        with open(p_file, "a", encoding="utf-8") as f:
            f.write(
                f"\n[RETOMADA DE EXECUÇÃO] Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
                f"A partir da etapa: {p.get('from_stage', 1)} | Overwrite: {p.get('overwrite', True)}\n"
            )
        logger.info(f"Registro de retomada anexado em: {p_file}")
    else:
        p_file.write_text(params_txt_content, encoding="utf-8")
        logger.info(f"Parâmetros da execução salvos em: {p_file}")

    return run_ctx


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
    from_stage: int = 1,
    resume_run: Optional[str] = None,
    overwrite: bool = True,
) -> PipelineResult:
    """
    Executa o pipeline completo do arbo-process de forma desacoplada, testável e com retomada por estágio (A4, A5).

    Returns:
        PipelineResult contendo contexto, GeoDataFrames e estatísticas consolidadas.

    Raises:
        MissingInputError: Quando insumos essenciais não existem.
        PipelineExecutionError: Quando etapas críticas falham.
    """
    spec_idx = spectral_index.upper()
    effective_max_index = (
        max_index_threshold
        if max_index_threshold is not None
        else (max_ndvi if max_ndvi is not None else MAX_INDEX_THRESHOLD)
    )

    logger.runtime(f"=== INICIANDO PIPELINE DE SELEÇÃO ARBÓREA ({spec_idx}): {municipio_slug.upper()} ===")
    validate_weights(w1=weight_sidewalk, w2=weight_post, w3=weight_powerline)

    params_for_txt = {
        "effective_max_index": effective_max_index,
        "min_sidewalk_width": min_sidewalk_width,
        "min_real_sidewalk_width": min_real_sidewalk_width,
        "sample_distance": sample_distance,
        "dbscan_radius": dbscan_radius,
        "focal_window": focal_window,
        "weight_sidewalk": weight_sidewalk,
        "weight_post": weight_post,
        "weight_powerline": weight_powerline,
        "buffer_poste": buffer_poste,
        "buffer_fiacao": buffer_fiacao,
        "buffer_tubulacao": buffer_tubulacao,
        "buffer_gas": buffer_gas,
        "buffer_bueiro": buffer_bueiro,
        "export_maps": export_maps,
        "export_comparatives": export_comparatives,
        "from_stage": from_stage,
        "overwrite": overwrite,
    }

    try:
        run_ctx = build_run_context(
            municipio_slug=municipio_slug,
            spectral_index=spec_idx,
            custom_vegetation_raster_path=custom_vegetation_raster_path,
            custom_fused_raster_path=custom_fused_raster_path,
            custom_sidewalk_vector_path=custom_sidewalk_vector_path,
            custom_species_csv_path=custom_species_csv_path,
            params_for_txt=params_for_txt,
            resume_run_dir=resume_run,
        )

        logger.info(f"Diretório base de dados: {DATA_DIR}")
        logger.info(f"Diretório específico do local: {run_ctx.paths['location_dir']}")
        logger.info(f"Diretório de saída da execução: {run_ctx.run_output_dir}")
        logger.info(f"Raster base de entrada ({spec_idx}) selecionado: {run_ctx.paths['raster_tif']}")
        if run_ctx.paths.get("fused_raster_tif"):
            logger.info(f"Raster fundido de 4 bandas detectado: {run_ctx.paths['fused_raster_tif']}")
        logger.info(f"Vetor de calçadas selecionado: {run_ctx.paths['calcada_gpkg']}")
        logger.info(f"Tabela de espécies selecionada: {run_ctx.paths['species_csv']}")

        # Carregamento da tabela de espécies
        df_species = pd.read_csv(run_ctx.paths["species_csv"])
        logger.info(f"Base de silvicultura carregada: {len(df_species)} espécies nativas registradas.")

        # Etapa 1: Pré-processamento e normalização do raster
        if from_stage <= 1:
            normalized_raster_path = run_stage_1(
                ctx=run_ctx,
                spec_idx=spec_idx,
                overwrite=overwrite,
            )
        else:
            idx_dir = run_ctx.get_stage_dir("indices")
            existing_tifs = list(idx_dir.glob(f"*_{spec_idx}_NORMALIZADO.tif")) + list(idx_dir.glob(f"*_{spec_idx}.tif"))
            if existing_tifs:
                normalized_raster_path = existing_tifs[0]
                logger.info(f"Retomando: reutilizando raster normalizado existente: {normalized_raster_path}")
            else:
                normalized_raster_path = run_stage_1(
                    ctx=run_ctx,
                    spec_idx=spec_idx,
                    overwrite=False,
                )
        run_ctx.paths["raster_tif"] = normalized_raster_path

        # Etapa 2: Extração de centroides vagos e calçadas
        if from_stage <= 2:
            stage2_res = run_stage_2(
                ctx=run_ctx,
                normalized_raster_path=normalized_raster_path,
                effective_max_index=effective_max_index,
                min_sidewalk_width=min_sidewalk_width,
                sample_distance=sample_distance,
                dbscan_radius=dbscan_radius,
                focal_window=focal_window,
            )

            if stage2_res.vagos_gdf.empty:
                logger.warning(f"Nenhum centroide vago atendeu aos critérios iniciais de {spec_idx} e calçada.")
                return PipelineResult(
                    context=run_ctx,
                    normalized_raster_path=normalized_raster_path,
                    vagos_gdf=stage2_res.vagos_gdf,
                    stage2_result=stage2_res,
                    df_species=df_species,
                    funnel_counts=stage2_res.initial_funnel_counts,
                )

            vagos_gdf = stage2_res.vagos_gdf
        else:
            logger.info(f"Retomando a partir do estágio {from_stage}: carregando artefato da Etapa 2 via ArtifactStore...")
            try:
                vagos_gdf = run_ctx.load_gdf(stage="vagos")
            except Exception as e:
                raise PipelineExecutionError(f"Não foi possível carregar artefato da Etapa 2 para retomada: {e}") from e
            initial_funnel_counts = {
                "pixels_vagos": vagos_gdf.attrs.get("funil_pixels_vagos", len(vagos_gdf)),
                "sobre_calcada": vagos_gdf.attrs.get("funil_sobre_calcada", len(vagos_gdf)),
                "lc_min": vagos_gdf.attrs.get("funil_lc_min", len(vagos_gdf)),
            }
            stage2_res = Stage2Result(
                vagos_gdf=vagos_gdf,
                initial_funnel_counts=initial_funnel_counts,
                width_res={},
                masked_tif_path=Path(""),
                priority_tif_path=Path(""),
                priority_gpkg_path=Path(""),
            )

        # Carregamento único de infraestrutura cinza urbana
        infra = load_infrastructure(run_ctx.paths, expected_crs=DEFAULT_CRS)

        # Etapa 3: Métrica Espacial (ME_p)
        if from_stage <= 3:
            vagos_gdf = run_stage_3(
                ctx=run_ctx,
                vagos_gdf=vagos_gdf,
                infra=infra,
                weight_sidewalk=weight_sidewalk,
                weight_post=weight_post,
                weight_powerline=weight_powerline,
            )
        else:
            logger.info(f"Retomando a partir do estágio {from_stage}: carregando artefato da Etapa 3 via ArtifactStore...")
            try:
                vagos_gdf = run_ctx.load_gdf(stage="metrica")
            except Exception as e:
                raise PipelineExecutionError(f"Não foi possível carregar artefato da Etapa 3 para retomada: {e}") from e

        # Etapa 4: Matriz de Decisão por Buffers de Exclusão Rígida (2D/3D)
        if from_stage <= 4:
            stage4_res = run_stage_4(
                ctx=run_ctx,
                vagos_gdf=vagos_gdf,
                infra=infra,
                buffer_poste=buffer_poste,
                buffer_fiacao=buffer_fiacao,
                buffer_tubulacao=buffer_tubulacao,
                buffer_gas=buffer_gas,
                buffer_bueiro=buffer_bueiro,
            )
            evaluated_gdf = stage4_res.evaluated_gdf
        else:
            logger.info(f"Retomando a partir do estágio {from_stage}: carregando artefato da Etapa 4 via ArtifactStore...")
            try:
                evaluated_gdf = run_ctx.load_gdf(stage="matriz")
                stage4_res = Stage4Result(
                    evaluated_gdf=evaluated_gdf,
                    buffers_dict={},
                    camadas_usadas={},
                )
            except Exception as e:
                raise PipelineExecutionError(f"Não foi possível carregar artefato da Etapa 4 para retomada: {e}") from e

        # Etapa 5: Seleção Botânica Automatizada
        stage5_res = run_stage_5(
            ctx=run_ctx,
            evaluated_gdf=evaluated_gdf,
            df_species=df_species,
            initial_funnel_counts=stage2_res.initial_funnel_counts,
        )
        final_gdf = stage5_res.final_gdf

        # Exportação Não-Intrusiva de Mapas
        active_params = {
            "spectral_index": spec_idx,
            "raster_tif_path": str(run_ctx.paths["raster_tif"]) if run_ctx.paths.get("raster_tif") else None,
            "calcada_gpkg_path": str(run_ctx.paths["calcada_gpkg"]) if run_ctx.paths.get("calcada_gpkg") else None,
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
            municipio_slug=run_ctx.municipio_slug,
            export_enabled=export_maps,
            pipeline_params=active_params,
            export_comparatives=export_comparatives,
            bairro_gpkg_path=run_ctx.paths.get("bairro_gpkg"),
        )

        aptos_count = len(final_gdf[final_gdf["me_p"] > 0])
        logger.runtime(
            f"=== PIPELINE CONCLUÍDO PARA {run_ctx.municipio_slug.upper()}: "
            f"{aptos_count}/{len(final_gdf)} centroides aptos com espécies atribuídas. ==="
        )

        # Estatísticas Lineares da Malha de Calçadas
        sidewalk_stats: Optional[dict[str, Any]] = None
        try:
            width_res = stage2_res.width_res
            width_pts = width_res.get("points_gdf") if isinstance(width_res, dict) else None
            centerline_gdf = width_res.get("centerline_gdf") if isinstance(width_res, dict) else None
            sidewalk_stats = compute_sidewalk_statistics(
                pts_gdf=width_pts,
                centerline_gdf=centerline_gdf,
                calcada_gdf=run_ctx.paths.get("calcada_gpkg"),
                min_real_width=min_real_sidewalk_width,
                min_accessible_width=min_sidewalk_width,
                sample_distance=sample_distance,
            )
            export_sidewalk_statistics_artifacts(
                stats=sidewalk_stats,
                output_dir=run_ctx.run_output_dir,
                municipio_slug=run_ctx.municipio_slug,
            )
            stats_table_text = format_statistics_table(sidewalk_stats, municipio_slug=run_ctx.municipio_slug)
            logger.runtime("\n" + stats_table_text)

            p_file = run_ctx.run_output_dir / "parametros_execucao.txt"
            if p_file.exists():
                with open(p_file, "a", encoding="utf-8") as f:
                    f.write("\n\n" + stats_table_text + "\n")
        except Exception as e:
            logger.warning(f"Falha ao consolidar estatísticas de calçadas: {e}")

        # Consolidação Geral de Estatísticas LaTeX
        if export_statistics:
            try:
                logger.runtime("=== EXECUTANDO CONSOLIDAÇÃO GERAL DE ESTATÍSTICAS E GERAÇÃO DE LATEX ===")
                executar_consolidacao(output_root=OUTPUT_DIR)
            except Exception as e:
                logger.warning(f"Falha ao executar consolidação de estatísticas: {e}")

        return PipelineResult(
            context=run_ctx,
            normalized_raster_path=normalized_raster_path,
            vagos_gdf=vagos_gdf,
            stage2_result=stage2_res,
            stage4_result=stage4_res,
            stage5_result=stage5_res,
            final_gdf=final_gdf,
            df_species=df_species,
            infra=infra,
            funnel_counts=stage2_res.initial_funnel_counts,
            sidewalk_stats=sidewalk_stats,
            funnel_csv_path=stage5_res.funil_csv_path,
        )

    finally:
        set_run_output_context(None)
