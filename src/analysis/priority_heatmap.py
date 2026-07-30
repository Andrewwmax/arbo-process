"""
Módulo priority_heatmap.py: Gerador Diagnóstico de Mapa de Prioridade Arbórea e Déficit Vegetal.

Calcula a inversão do NDVI (Índice de Exposição EI = 1.0 - NDVI), estatística focal de vizinhança
(Média e Desvio Padrão Focal) e gera o Mapa de Calor de Prioridade (0 a 100) como output complementar.
"""

from pathlib import Path
from typing import Tuple, Optional
import numpy as np
import scipy.ndimage as ndimage
import rasterio
import geopandas as gpd

from src.config import FOCAL_WINDOW_SIZE, DEFAULT_CRS, get_output_dir
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def compute_inverted_ndvi(ndvi_array: np.ndarray) -> np.ndarray:
    """
    Calcula a inversão do NDVI gerando o Índice de Exposição Urbana (EI = 1.0 - NDVI).
    Valores próximos a 1.0 indicam ausência de vegetação (asfalto, solo exposto e concreto).
    """
    # Identifica pixels inválidos, nodata (-9999) ou fora do intervalo [-1, 1]
    invalid_mask = np.isnan(ndvi_array) | (ndvi_array < -1.0) | (ndvi_array > 1.0)
    
    clean_ndvi = np.where(invalid_mask, np.nan, ndvi_array)
    ei = 1.0 - clean_ndvi
    ei[invalid_mask] = np.nan
    return ei.astype(np.float32)


def compute_focal_statistics(
    ei_array: np.ndarray,
    window_size: int = FOCAL_WINDOW_SIZE,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Calcula a Média Focal e o Desvio Padrão Focal sobre uma janela móvel (window_size x window_size).
    """
    nan_mask = np.isnan(ei_array) | (ei_array < 0.0) | (ei_array > 2.0)
    
    # Preenche NaNs temporariamente com a média para evitar contaminação do filtro focal
    valid_mean = float(np.nanmean(ei_array[~nan_mask])) if not np.all(nan_mask) else 0.0
    filled_ei = np.where(nan_mask, valid_mean, ei_array).astype(np.float64)

    # Média Focal E[X]
    ei_mean = ndimage.uniform_filter(filled_ei, size=window_size, mode="nearest")

    # Média Focal dos Quadrados E[X^2]
    ei_sq_mean = ndimage.uniform_filter(filled_ei**2, size=window_size, mode="nearest")

    # Desvio Padrão Focal Var[X] = E[X^2] - (E[X])^2
    variance = np.maximum(0.0, ei_sq_mean - (ei_mean**2))
    ei_std = np.sqrt(variance)

    # Restaura a máscara de NaNs originais
    ei_mean[nan_mask] = np.nan
    ei_std[nan_mask] = np.nan

    return ei_mean.astype(np.float32), ei_std.astype(np.float32)


def compute_priority_index(ei_mean: np.ndarray, ei_std: np.ndarray) -> np.ndarray:
    """
    Calcula o Índice de Prioridade de Arborização normalizado no intervalo [0.0, 1.0].
    PI_raw = Norm(EI_mean) * (1.0 + Norm(EI_std))
    PI_norm = (PI_raw - min_raw) / (max_raw - min_raw + 1e-6)
    """
    nan_mask = np.isnan(ei_mean) | np.isnan(ei_std)

    min_mean, max_mean = np.nanmin(ei_mean), np.nanmax(ei_mean)
    min_std, max_std = np.nanmin(ei_std), np.nanmax(ei_std)

    # Normalização min-max [0, 1]
    norm_mean = (ei_mean - min_mean) / (max_mean - min_mean + 1e-6) if max_mean > min_mean else np.zeros_like(ei_mean)
    norm_std = (ei_std - min_std) / (max_std - min_std + 1e-6) if max_std > min_std else np.zeros_like(ei_std)

    raw_priority = norm_mean * (1.0 + norm_std)
    min_raw, max_raw = np.nanmin(raw_priority), np.nanmax(raw_priority)

    if max_raw > min_raw:
        priority = (raw_priority - min_raw) / (max_raw - min_raw + 1e-6)
    else:
        priority = np.zeros_like(raw_priority)

    priority = np.clip(priority, 0.0, 1.0)
    priority[nan_mask] = np.nan

    return priority.astype(np.float32)


def generate_priority_heatmap_raster(
    tif_path: str,
    output_tif_path: str,
    window_size: int = FOCAL_WINDOW_SIZE,
) -> str:
    """
    Gera o raster GeoTIFF do Mapa de Prioridade Arbórea (0 a 100) preservando georreferenciamento e perfil espacial.
    """
    logger.info(f"[priority_heatmap] Gerando mapa de calor de prioridade (janela focal = {window_size}x{window_size}): {output_tif_path}")

    with rasterio.open(tif_path) as src:
        profile = src.profile.copy()
        ndvi_array = src.read(1)

        ei_array = compute_inverted_ndvi(ndvi_array)
        ei_mean, ei_std = compute_focal_statistics(ei_array, window_size=window_size)
        priority_matrix = compute_priority_index(ei_mean, ei_std)

        profile.update(
            driver="GTiff",
            count=1,
            dtype=rasterio.float32,
            nodata=np.nan,
        )

        output_path = Path(output_tif_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with rasterio.open(output_path, "w", **profile) as dst:
            dst.write(priority_matrix, 1)

        logger.info(f"[priority_heatmap] Artefato GeoTIFF de prioridade salvo: {output_path}")
        return str(output_path)


def export_priority_heatmap_vector(
    centroids_gdf: gpd.GeoDataFrame,
    priority_tif_path: str,
    output_gpkg_path: str,
) -> str:
    """
    Extrai as notas do mapa de prioridade nos centroides de cova candidatos e exporta a camada vetorial GeoPackage.
    """
    if centroids_gdf is None or centroids_gdf.empty:
        return output_gpkg_path

    logger.info(f"[priority_heatmap] Amostrando valores de prioridade nos centroides para GeoPackage: {output_gpkg_path}")
    result_gdf = centroids_gdf.copy()

    with rasterio.open(priority_tif_path) as src:
        coords = [(geom.x, geom.y) for geom in result_gdf.geometry]
        sampled_vals = [val[0] for val in src.sample(coords)]
        result_gdf["prioridade_termica_score"] = [round(float(v), 2) if not np.isnan(v) else 0.0 for v in sampled_vals]

    output_path = Path(output_gpkg_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result_gdf.to_file(output_path, driver="GPKG", layer="zonas_prioritarias")

    logger.info(f"[priority_heatmap] Artefato vetorial de prioridade salvo: {output_path}")
    return str(output_path)
