"""
Script Principal e Ponto de Entrada CLI do Pipeline arbo-process.

Uso:
    python main.py --local saomateus
    python main.py --local colatina
    python main.py --local linhares
    python main.py --local vitoria
"""

import argparse
import sys

from src.config import (
    AVAILABLE_LOCATIONS,
    AVAILABLE_SPECTRAL_INDICES,
    BUFFER_BUEIRO_M,
    BUFFER_FIACAO_M,
    BUFFER_GAS_M,
    BUFFER_POSTE_M,
    BUFFER_TUBULACAO_M,
    DBSCAN_RADIUS_M,
    DEFAULT_LOCATION,
    DEFAULT_SPECTRAL_INDEX,
    EXPORT_COMPARATIVES,
    EXPORT_MAP_IMAGES,
    EXPORT_STATISTICS_LATEX,
    FOCAL_WINDOW_SIZE,
    MAX_INDEX_THRESHOLD,
    MIN_SIDEWALK_WIDTH,
    OUTPUT_DIR,
    SAMPLE_DISTANCE,
    SIDEWALK_MIN_REAL_WIDTH,
    WEIGHT_POST_DISTANCE,
    WEIGHT_POWERLINE_DIST,
    WEIGHT_SIDEWALK_WIDTH,
)
from src.export.consolidar_estatisticas_latex import executar_consolidacao
from src.infrastructure import load_layer_safely
from src.logs.the_logger import get_app_logger
from src.pipeline import (
    MissingInputError,
    PipelineError,
    PipelineExecutionError,
    PipelineResult,
    Stage2Result,
    Stage4Result,
    Stage5Result,
    build_run_context,
    resolve_location_data_paths,
    resolve_municipality_data_paths,
    run_pipeline,
    run_stage_1,
    run_stage_2,
    run_stage_3,
    run_stage_4,
    run_stage_5,
)
from src.visualization.map_exporter import export_all_comparative_stage_maps

logger = get_app_logger()

__all__ = [
    "MissingInputError",
    "PipelineError",
    "PipelineExecutionError",
    "PipelineResult",
    "Stage2Result",
    "Stage4Result",
    "Stage5Result",
    "build_run_context",
    "load_layer_safely",
    "logger",
    "resolve_location_data_paths",
    "resolve_municipality_data_paths",
    "run_pipeline",
    "run_stage_1",
    "run_stage_2",
    "run_stage_3",
    "run_stage_4",
    "run_stage_5",
]


def create_cli_parser() -> argparse.ArgumentParser:
    """Cria o analisador de argumentos de linha de comando."""
    parser = argparse.ArgumentParser(
        description="Pipeline arbo-process de Seleção Arbórea Urbana (ENV + CLI Overrides)"
    )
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
        help=f"Largura mínima de calçada real em metros (padrão {SIDEWALK_MIN_REAL_WIDTH}m)",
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
        "--from-stage",
        type=int,
        choices=[1, 2, 3, 4, 5],
        default=1,
        help="Estágio inicial de processamento (padrão: 1, ponta a ponta). Se > 1, retoma artefatos de estágios anteriores.",
    )
    parser.add_argument(
        "--resume-run",
        type=str,
        default=None,
        help="Caminho para pasta de uma execução prévia para retomada de artefatos.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        default=True,
        help="Sobrescreve rasters pré-processados existentes (padrão: True).",
    )
    parser.add_argument(
        "--no-overwrite",
        action="store_false",
        dest="overwrite",
        help="Reutiliza rasters e artefatos existentes sem recalcular do zero.",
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
    return parser


def main() -> None:
    """Função principal CLI."""
    parser = create_cli_parser()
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

    try:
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
            from_stage=args.from_stage,
            resume_run=args.resume_run,
            overwrite=args.overwrite,
        )
    except MissingInputError as exc:
        logger.error(f"Erro de entrada: {exc}")
        sys.exit(1)
    except PipelineExecutionError as exc:
        logger.error(f"Erro na execução do pipeline: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
