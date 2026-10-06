"""
Pipeline de orquestração para cálculo e análise comparativa multitemporal de índices de vegetação.

Realiza:
1. Varredura e descoberta automatizada dos arquivos multitemporais (ignorando artefatos de saída prévios).
2. Leitura otimizada das bandas Red e NIR via Rasterio.
3. Execução de todos os índices registrados (NDVI, SAVI, OSAVI, MSAVI).
4. Normalização padronizada [0.0, 1.0].
5. Cálculo de métricas e áreas para as 5 classes do pattern RdYlGn.
6. Exportação de rasters GeoTIFF individuais e do painel comparativo de alta resolução.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Sequence
import numpy as np
import pandas as pd
import rasterio

from src.indices.base import (
    INDEX_REGISTRY,
    IndexResult,
    get_registered_index,
    list_registered_indices,
)
from src.indices.comparative_plot import render_comparative_figure
from src.indices.exporter import export_index_geotiff
from src.indices.normalization import NormalizationMethod, normalize_index_array
from src.indices.statistics import IndexAreaStats, compute_index_area_stats

logger = logging.getLogger("arbo.indices.pipeline")

# Mapeamento de prefixos de cidades no projeto
CITY_PREFIX_MAP = {
    "SM": "São Mateus",
    "COL": "Colatina",
    "LIN": "Linhares",
    "VIX": "Vitória",
}

# Sufixos de exclusão para evitar reprocessar produtos derivados
EXCLUDE_SUFFIXES = (
    "_NDVI.tif",
    "_SAVI.tif",
    "_OSAVI.tif",
    "_MSAVI.tif",
    "_NORMALIZADO.tif",
    ".aux.xml",
)


def extract_city_and_date(filepath: Path | str) -> tuple[str, str]:
    """Extrai o nome do município e a data (YYYY-MM-DD) do nome do arquivo."""
    stem = Path(filepath).stem.upper()
    prefix = stem.split("_")[0]
    city = CITY_PREFIX_MAP.get(prefix, prefix)

    # Expressão regular para data no formato YYYYMMDD
    date_match = re.search(r"(20\d{2})(\d{2})(\d{2})", stem)
    if date_match:
        date_str = f"{date_match.group(1)}-{date_match.group(2)}-{date_match.group(3)}"
    else:
        date_str = "Data_Indeterminada"

    return city, date_str


def find_multitemporal_images(input_dir: Path | str) -> list[Path]:
    """
    Varre a pasta de entrada localizando imagens GeoTIFF de 4 bandas,
    filtrando arquivos temporários ou de índices já calculados.
    """
    input_path = Path(input_dir)
    if not input_path.exists():
        raise FileNotFoundError(f"Diretório de entrada não encontrado: {input_path}")

    candidates = sorted(list(input_path.glob("*.tif")) + list(input_path.glob("*.tiff")))
    valid_files: list[Path] = []

    for f in candidates:
        fname = f.name.upper()
        if any(fname.endswith(suffix.upper()) for suffix in EXCLUDE_SUFFIXES):
            logger.debug(f"Arquivo ignorado (sufixo derivado): {f.name}")
            continue
        valid_files.append(f)

    return valid_files


class VegetationIndicesPipeline:
    """Orquestrador do processamento multitemporal de índices de vegetação."""

    def __init__(
        self,
        red_band: int = 3,
        nir_band: int = 4,
        normalization_method: NormalizationMethod | str = NormalizationMethod.THEORETICAL,
        indices: Sequence[str] | None = None,
        dpi: int = 300,
    ):
        self.red_band = red_band
        self.nir_band = nir_band
        self.normalization_method = NormalizationMethod(normalization_method)
        self.indices_to_run = [i.upper() for i in (indices or list_registered_indices())]
        self.dpi = dpi

    def process_file(
        self,
        tif_path: Path | str,
        output_comparatives_dir: Path | str,
        output_rasters_dir: Path | str | None = None,
        export_rasters: bool = True,
        export_comparatives: bool = False,
    ) -> tuple[Path | None, list[IndexAreaStats]]:
        """
        Processa um arquivo de imagem individual gerando todos os índices,
        rasters GeoTIFF e opcionalmente o painel comparativo com gráfico de área.
        """
        tif_path = Path(tif_path)
        output_comparatives_dir = Path(output_comparatives_dir)
        output_comparatives_dir.mkdir(parents=True, exist_ok=True)

        city_name, date_str = extract_city_and_date(tif_path)
        logger.info(f"Processando imagem: {tif_path.name} | Cidade: {city_name} | Data: {date_str}")

        with rasterio.open(tif_path) as src:
            if src.count < max(self.red_band, self.nir_band):
                raise ValueError(
                    f"Arquivo {tif_path.name} possui apenas {src.count} bandas. "
                    f"Requer bandas {self.red_band} (Red) e {self.nir_band} (NIR)."
                )

            red = src.read(self.red_band)
            nir = src.read(self.nir_band)
            profile = src.profile.copy()
            transform = src.transform

            # Mascara pixels de NoData (fundo preto / fora do limite cartográfico do bairro)
            nodata_val = src.nodata
            if nodata_val is not None and not np.isnan(nodata_val):
                nodata_mask = (red == nodata_val) | (nir == nodata_val) | ((red == 0) & (nir == 0))
            else:
                nodata_mask = (red == 0) & (nir == 0)

            red = np.where(nodata_mask, np.nan, red.astype(np.float64))
            nir = np.where(nodata_mask, np.nan, nir.astype(np.float64))

        results: list[IndexResult] = []
        all_stats: list[IndexAreaStats] = []

        for index_name in self.indices_to_run:
            idx = get_registered_index(index_name)
            logger.debug(f"Calculando índice {idx.name} ({idx.full_name})...")

            raw = idx.compute(nir=nir, red=red)
            norm = normalize_index_array(
                raw,
                method=self.normalization_method,
                bounds=idx.theoretical_bounds(),
            )
            nodata_mask = np.isnan(norm)

            res = IndexResult(
                name=idx.name,
                full_name=idx.full_name,
                raw_array=raw,
                normalized_array=norm,
                nodata_mask=nodata_mask,
            )
            results.append(res)

            # Cálculo de estatísticas e áreas
            stats = compute_index_area_stats(
                index_name=idx.name,
                normalized_array=norm,
                transform=transform,
            )
            all_stats.append(stats)

            # Exportação de GeoTIFF individual
            if export_rasters and output_rasters_dir is not None:
                out_r_dir = Path(output_rasters_dir) / city_name.lower().replace(" ", "_")
                out_r_dir.mkdir(parents=True, exist_ok=True)
                tif_name = f"{tif_path.stem}_{idx.name}_NORMALIZADO.tif"
                export_index_geotiff(res, profile, out_r_dir / tif_name, export_normalized=True)

        comp_path = None
        if export_comparatives:
            # Renderização do Painel Comparativo Integrado
            city_slug = city_name.lower().replace(" ", "_")
            plot_filename = f"comparativo_indices_{city_slug}_{date_str.replace('-', '')}.png"
            comp_path = output_comparatives_dir / plot_filename

            render_comparative_figure(
                results=results,
                stats=all_stats,
                city_name=city_name,
                date_str=date_str,
                output_path=comp_path,
                dpi=self.dpi,
                export_pdf=True,
            )
            logger.info(f"Painel comparativo gerado com sucesso: {comp_path.name}")

        return comp_path, all_stats

    def process_directory(
        self,
        input_dir: Path | str,
        output_comparatives_dir: Path | str,
        output_rasters_dir: Path | str | None = None,
        export_rasters: bool = True,
        export_comparatives: bool = False,
    ) -> pd.DataFrame:
        """
        Varre e processa todos os arquivos multitemporais da pasta,
        retornando um DataFrame consolidado com todas as áreas por data e índice.
        """
        files = find_multitemporal_images(input_dir)
        if not files:
            logger.warning(f"Nenhuma imagem multiespectral válida encontrada em: {input_dir}")
            return pd.DataFrame()

        logger.info(f"Iniciando processamento em lote: {len(files)} arquivos multitemporais encontrados.")
        all_records: list[pd.DataFrame] = []

        for f in files:
            city, date_str = extract_city_and_date(f)
            _, stats_list = self.process_file(
                tif_path=f,
                output_comparatives_dir=output_comparatives_dir,
                output_rasters_dir=output_rasters_dir,
                export_rasters=export_rasters,
                export_comparatives=export_comparatives,
            )
            for s in stats_list:
                df_s = s.to_dataframe()
                df_s["arquivo_origem"] = f.name
                df_s["cidade"] = city
                df_s["data"] = date_str
                all_records.append(df_s)

        consolidated_df = pd.concat(all_records, ignore_index=True)
        csv_out = Path(output_comparatives_dir) / "estatisticas_areas_consolidadas.csv"
        consolidated_df.to_csv(csv_out, index=False, encoding="utf-8")
        logger.info(f"Relatório estatístico CSV consolidado gravado em: {csv_out}")

        return consolidated_df


def calculate_index_from_fused_raster(
    fused_tif: Path | str,
    index_name: str,
    output_tif: Path | str,
    red_band: int = 3,
    nir_band: int = 4,
) -> Path:
    """
    Calcula um índice de vegetação diretamente a partir de um raster GeoTIFF de 4 bandas
    (RGB+NIR fundido com pancromática e recortado pela AOI), utilizando a classe Indice.

    Salva um GeoTIFF monobanda Float32 com compressão LZW, preservando CRS e transform espacial.
    """
    fused_path = Path(fused_tif)
    if not fused_path.exists():
        raise FileNotFoundError(f"Arquivo raster fundido não encontrado: {fused_path}")

    idx_key = index_name.upper().strip()
    from src.indices.spectral import INDICES_REGISTRADOS

    if idx_key not in INDICES_REGISTRADOS:
        raise ValueError(
            f"Índice '{index_name}' não suportado. Escolhas válidas: {list(INDICES_REGISTRADOS.keys())}"
        )

    with rasterio.open(fused_path) as src:
        if src.count < max(red_band, nir_band):
            raise ValueError(
                f"A imagem {fused_path.name} possui apenas {src.count} bandas, "
                f"mas são necessárias as bandas {red_band} (Red) e {nir_band} (NIR)."
            )

        red = src.read(red_band).astype(np.float32)
        nir = src.read(nir_band).astype(np.float32)
        profile = src.profile.copy()

    calculator = INDICES_REGISTRADOS[idx_key]()
    index_array = calculator.processar(red, nir)

    output_path = Path(output_tif)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    profile.update(
        dtype=rasterio.float32,
        count=1,
        nodata=calculator.NODATA_VALUE,
        compress="lzw",
    )

    with rasterio.open(output_path, "w", **profile) as dst:
        dst.write(index_array, 1)

    logger.info(
        f"Índice {idx_key} gerado com sucesso a partir de {fused_path.name} -> {output_path}"
    )
    return output_path
