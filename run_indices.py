#!/usr/bin/env python3
"""
CLI de Execução do Pipeline Modular de Índices de Vegetação Multitemporais.

Exemplo de uso:
    python run_indices.py
    python run_indices.py --input-dir /caminho/imagens --normalization theoretical
    python run_indices.py --single-file /caminho/imagem.tif
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# Adiciona src ao path para execução direta
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (
    DATA_DIR,
    get_output_dir,
    DEFAULT_BAND_RED,
    DEFAULT_BAND_NIR,
    DEFAULT_NORMALIZATION_METHOD,
    EXPORT_COMPARATIVES,
)
from src.indices.pipeline import VegetationIndicesPipeline, find_multitemporal_images

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("run_indices")

DEFAULT_INPUT_DIR = DATA_DIR
DEFAULT_COMP_DIR = get_output_dir("06_Comparativos_Indices")
DEFAULT_RAST_DIR = get_output_dir("01_Indices_Vegetacao")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pipeline Modular de Índices de Vegetação Multitemporais (NDVI, SAVI, OSAVI, MSAVI)."
    )
    parser.add_argument(
        "--input-multispectral-dir", "--input-dir",
        dest="input_dir",
        type=Path,
        default=DEFAULT_INPUT_DIR,
        help=f"Diretório de entrada contendo as imagens multiespectrais brutas de 4 bandas (Padrão: {DEFAULT_INPUT_DIR})",
    )
    parser.add_argument(
        "--single-multispectral-file", "--single-file",
        dest="single_file",
        type=Path,
        default=None,
        help="Caminho explícito para executar o pipeline em um único arquivo GeoTIFF multiespectral (4 bandas).",
    )
    parser.add_argument(
        "--output-comparatives-dir", "--output-comparatives",
        dest="output_comparatives",
        type=Path,
        default=DEFAULT_COMP_DIR,
        help=f"Diretório de destino dos painéis comparativos PNG/PDF (Padrão: {DEFAULT_COMP_DIR})",
    )
    parser.add_argument(
        "--output-rasters-dir", "--output-rasters",
        dest="output_rasters",
        type=Path,
        default=DEFAULT_RAST_DIR,
        help=f"Diretório de destino dos rasters GeoTIFF dos índices gerados (Padrão: {DEFAULT_RAST_DIR})",
    )
    parser.add_argument(
        "--indices", "--index",
        dest="indices",
        nargs="+",
        type=str,
        default=None,
        help="Índice(s) espectral(is) a processar (escolhas: NDVI, SAVI, OSAVI, MSAVI, ou ALL para todos. Padrão: ALL).",
    )
    parser.add_argument(
        "--red-band",
        type=int,
        default=DEFAULT_BAND_RED,
        help=f"Número da banda Vermelha (Red) no GeoTIFF (1-indexado, padrão: {DEFAULT_BAND_RED}).",
    )
    parser.add_argument(
        "--nir-band",
        type=int,
        default=DEFAULT_BAND_NIR,
        help=f"Número da banda Infravermelha (NIR) no GeoTIFF (1-indexado, padrão: {DEFAULT_BAND_NIR}).",
    )
    parser.add_argument(
        "--normalization",
        choices=["theoretical", "minmax"],
        default=DEFAULT_NORMALIZATION_METHOD,
        help=f"Método de normalização numérica para o intervalo [0, 1] (padrão: {DEFAULT_NORMALIZATION_METHOD}).",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=300,
        help="Resolução DPI dos painéis comparativos (padrão: 300).",
    )
    parser.add_argument(
        "--no-rasters",
        action="store_true",
        help="Se informado, ignora a exportação dos rasters GeoTIFF individuais.",
    )
    parser.add_argument(
        "--export-comparatives",
        action="store_true",
        default=EXPORT_COMPARATIVES,
        help="Ativa a exportação dos painéis comparativos PNG/PDF (desativado por padrão).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    # Normalização da lista de índices informados
    selected_indices = None
    if args.indices:
        upper_indices = [idx.strip().upper() for idx in args.indices]
        if "ALL" not in upper_indices:
            selected_indices = upper_indices

    pipeline = VegetationIndicesPipeline(
        red_band=args.red_band,
        nir_band=args.nir_band,
        normalization_method=args.normalization,
        indices=selected_indices,
        dpi=args.dpi,
    )

    if args.single_file:
        if not args.single_file.exists():
            logger.error(f"Arquivo não encontrado: {args.single_file}")
            return 1
        plot_path, _ = pipeline.process_file(
            tif_path=args.single_file,
            output_comparatives_dir=args.output_comparatives,
            output_rasters_dir=args.output_rasters if not args.no_rasters else None,
            export_rasters=not args.no_rasters,
            export_comparatives=args.export_comparatives,
        )
        if plot_path:
            logger.info(f"Processamento concluído para arquivo único. Comparativo gerado em: {plot_path}")
        else:
            logger.info("Processamento concluído para arquivo único (comparativo desativado).")
        return 0

    if not args.input_dir.exists():
        logger.error(f"Diretório de entrada não encontrado: {args.input_dir}")
        return 1

    df_stats = pipeline.process_directory(
        input_dir=args.input_dir,
        output_comparatives_dir=args.output_comparatives,
        output_rasters_dir=args.output_rasters if not args.no_rasters else None,
        export_rasters=not args.no_rasters,
        export_comparatives=args.export_comparatives,
    )

    logger.info(f"Processamento em lote concluído com sucesso. Total de registros gerados: {len(df_stats)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
