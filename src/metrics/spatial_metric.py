"""
Módulo de Cálculo da Métrica Espacial (ME_p).

Implementa a fórmula matemática contínua da Etapa 3:
ME_p = (w_1 * Norm(L_c) + w_2 * Norm(D_p) + w_3 * Norm(D_re)) * prod(C_i) * 100
"""

from typing import List, Optional, Sequence, Union
from pathlib import Path
import geopandas as gpd
import numpy as np
from scipy.spatial import cKDTree
from shapely import STRtree
from src.config import (
    WEIGHT_SIDEWALK_WIDTH,
    WEIGHT_POST_DISTANCE,
    WEIGHT_POWERLINE_DIST,
    LIMIAR_MIN_CALCADA,
    LIMIAR_IDEAL_CALCADA,
    LIMIAR_MIN_POSTE,
    LIMIAR_IDEAL_POSTE,
    LIMIAR_MIN_FIACAO,
    LIMIAR_IDEAL_FIACAO,
    validate_weights,
    get_output_dir,
    MIN_SIDEWALK_WIDTH,
    SENTINEL_NO_LAYER_DISTANCE,
)
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def normalize_linear(value: float, min_threshold: float, ideal_threshold: float) -> float:
    """
    Realiza a normalização linear de um parâmetro contínuo entre 0.0 e 1.0.
    - Se value é NaN ou value <= min_threshold (inclui -inf) -> 0.0
    - Se value >= ideal_threshold ou value é +inf -> 1.0
    """
    if np.isnan(value) or value <= min_threshold:
        return 0.0
    if value >= ideal_threshold:
        return 1.0
    return float((value - min_threshold) / (ideal_threshold - min_threshold))


def normalize_linear_vectorized(
    values: Union[np.ndarray, Sequence[float]],
    min_threshold: float,
    ideal_threshold: float,
) -> np.ndarray:
    """
    Realiza a normalização linear vetorizada de um array/série de parâmetros entre 0.0 e 1.0.
    Trata explicitamente NaN (-> 0.0) e inf (-> 1.0).
    """
    arr = np.asarray(values, dtype=float)
    if ideal_threshold == min_threshold:
        res = np.where(arr >= ideal_threshold, 1.0, 0.0)
        return np.where(np.isnan(arr), 0.0, res)
    normalized = (arr - min_threshold) / (ideal_threshold - min_threshold)
    clipped = np.clip(normalized, 0.0, 1.0)
    return np.where(np.isnan(arr), 0.0, clipped)


def calculate_spatial_metric_value(
    l_c: float,
    d_p: float,
    d_re: float,
    collisions: List[int],
    w1: float = WEIGHT_SIDEWALK_WIDTH,
    w2: float = WEIGHT_POST_DISTANCE,
    w3: float = WEIGHT_POWERLINE_DIST,
) -> float:
    """
    Calcula a nota da Métrica Espacial (ME_p) de 0 a 100 para um ponto/centroide de cova.
    """
    validate_weights(w1=w1, w2=w2, w3=w3)
    
    collision_operator = 1
    for c in collisions:
        if c == 0:
            collision_operator = 0
            break
            
    # Regra de Acessibilidade (NBR 9050): Calçada < MIN_SIDEWALK_WIDTH (1.5m) é considerada inapta (ME_p = 0.0)
    # Colisões físicas rígidas com infraestrutura (C_i == 0) forçam ME_p = 0.0
    if collision_operator == 0 or np.isnan(l_c) or l_c < MIN_SIDEWALK_WIDTH:
        return 0.0
        
    # Normalização linear contínua [0.0, 1.0]:
    # - Largura de calçada: 1.5m (mínimo normativo) a 2.5m (largura ideal com faixa de serviço)
    # - Distância a postes: 1.5m (mínimo de segurança) a 5.0m (afastamento ideal de manutenção)
    # - Distância à fiação aérea: 1.5m (limiar crítico) a 3.0m (afastamento para porte pleno)
    norm_lc = normalize_linear(l_c, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA)
    norm_dp = normalize_linear(d_p, LIMIAR_MIN_POSTE, LIMIAR_IDEAL_POSTE)
    norm_dre = normalize_linear(d_re, LIMIAR_MIN_FIACAO, LIMIAR_IDEAL_FIACAO)
    
    # Ponderação multicritério: w1 (largura: 0.40), w2 (poste: 0.30), w3 (fiação: 0.30)
    weighted_score = (
        w1 * norm_lc +
        w2 * norm_dp +
        w3 * norm_dre
    )
    
    final_score = round(weighted_score * 100.0, 2)
    return final_score


def calculate_spatial_metric_optimized(
    l_c: Union[np.ndarray, Sequence[float]],
    d_p: Union[np.ndarray, Sequence[float]],
    d_re: Union[np.ndarray, Sequence[float]],
    collisions: Optional[Union[np.ndarray, Sequence[int], Sequence[Sequence[int]]]] = None,
    w1: float = WEIGHT_SIDEWALK_WIDTH,
    w2: float = WEIGHT_POST_DISTANCE,
    w3: float = WEIGHT_POWERLINE_DIST,
    min_sidewalk_width: float = MIN_SIDEWALK_WIDTH,
    limiar_min_calcada: float = LIMIAR_MIN_CALCADA,
    limiar_ideal_calcada: float = LIMIAR_IDEAL_CALCADA,
    limiar_min_poste: float = LIMIAR_MIN_POSTE,
    limiar_ideal_poste: float = LIMIAR_IDEAL_POSTE,
    limiar_min_fiacao: float = LIMIAR_MIN_FIACAO,
    limiar_ideal_fiacao: float = LIMIAR_IDEAL_FIACAO,
) -> np.ndarray:
    """
    Calcula de forma vetorizada (NumPy) a nota da Métrica Espacial (ME_p 0 a 100)
    para um conjunto de centroides de cova, eliminando loops iterrows() (M2).
    """
    validate_weights(w1=w1, w2=w2, w3=w3)

    l_c_arr = np.asarray(l_c, dtype=float)
    d_p_arr = np.asarray(d_p, dtype=float)
    d_re_arr = np.asarray(d_re, dtype=float)

    norm_lc = normalize_linear_vectorized(l_c_arr, limiar_min_calcada, limiar_ideal_calcada)
    norm_dp = normalize_linear_vectorized(d_p_arr, limiar_min_poste, limiar_ideal_poste)
    norm_dre = normalize_linear_vectorized(d_re_arr, limiar_min_fiacao, limiar_ideal_fiacao)

    weighted = w1 * norm_lc + w2 * norm_dp + w3 * norm_dre
    score = weighted * 100.0

    # Aplica operador de colisão se fornecido
    if collisions is not None:
        col_arr = np.asarray(collisions)
        if col_arr.ndim == 2:
            has_collision = np.any(col_arr == 0, axis=1)
            score = np.where(has_collision, 0.0, score)
        elif col_arr.ndim == 1:
            score = np.where(col_arr == 0, 0.0, score)

    # Regra de Acessibilidade: Calçada < MIN_SIDEWALK_WIDTH ou NaN recebe ME_p = 0.0 (B5, M3)
    score = np.where(np.isnan(l_c_arr) | (l_c_arr < min_sidewalk_width), 0.0, score)

    return np.round(score, 2)


def compute_nearest_distance(points_gdf: gpd.GeoDataFrame, target_gdf: gpd.GeoDataFrame) -> np.ndarray:
    """
    Calcula a distância euclidiana para a feição mais próxima utilizando cKDTree para alta performance.
    Suporta geometrias de ponto, linha, polígono e geometrias multipartes (MultiPoint, MultiLineString, MultiPolygon).
    Exige CRS métrico projetado para cálculo em metros.
    """
    if points_gdf is None or points_gdf.empty:
        return np.array([])
    if target_gdf is None or target_gdf.empty:
        return np.full(len(points_gdf), SENTINEL_NO_LAYER_DISTANCE)
        
    if points_gdf.crs is not None and not points_gdf.crs.is_projected:
        raise ValueError(f"compute_nearest_distance exige CRS métrico projetado nos pontos: '{points_gdf.crs}'")
    if target_gdf.crs is not None:
        if not target_gdf.crs.is_projected:
            raise ValueError(f"compute_nearest_distance exige CRS métrico projetado no alvo: '{target_gdf.crs}'")
        if points_gdf.crs is not None and target_gdf.crs != points_gdf.crs:
            target_gdf = target_gdf.to_crs(points_gdf.crs)

    pts_coords = np.array([(geom.x, geom.y) for geom in points_gdf.geometry])
    
    target_pts = []
    for geom in target_gdf.geometry:
        if geom is None or geom.is_empty:
            continue
            
        if hasattr(geom, "geoms"):  # Geometria multiparte
            for sub_geom in geom.geoms:
                if hasattr(sub_geom, "coords"):
                    target_pts.extend(list(sub_geom.coords))
                elif hasattr(sub_geom, "exterior"):
                    target_pts.extend(list(sub_geom.exterior.coords))
        elif hasattr(geom, "coords"):
            target_pts.extend(list(geom.coords))
        elif hasattr(geom, "exterior"):
            target_pts.extend(list(geom.exterior.coords))
            
    if not target_pts:
        return np.full(len(points_gdf), SENTINEL_NO_LAYER_DISTANCE)
        
    tree = cKDTree(target_pts)
    distances, _ = tree.query(pts_coords)
    return distances


def compute_nearest_distance_optimized(points_gdf: gpd.GeoDataFrame, target_gdf: gpd.GeoDataFrame) -> np.ndarray:
    """
    Calcula a distância euclidiana exata ponto-geometria (STRtree) em metros.
    
    Diferente de compute_nearest_distance (que calcula apenas a distância aos vértices
    discretos via cKDTree), esta versão calcula a distância contínua ao segmento de linha,
    polígono ou ponto mais próximo da geometria alvo, mitigando superestimação
    de distâncias em vãos de fiação e linhas com poucos vértices (C1).
    """
    if points_gdf is None or points_gdf.empty:
        return np.array([])
    if target_gdf is None or target_gdf.empty:
        return np.full(len(points_gdf), SENTINEL_NO_LAYER_DISTANCE, dtype=float)
        
    if points_gdf.crs is not None and not points_gdf.crs.is_projected:
        raise ValueError(f"compute_nearest_distance_optimized exige CRS métrico projetado nos pontos: '{points_gdf.crs}'")
    if target_gdf.crs is not None:
        if not target_gdf.crs.is_projected:
            raise ValueError(f"compute_nearest_distance_optimized exige CRS métrico projetado no alvo: '{target_gdf.crs}'")
        if points_gdf.crs is not None and target_gdf.crs != points_gdf.crs:
            target_gdf = target_gdf.to_crs(points_gdf.crs)

    valid_targets = [geom for geom in target_gdf.geometry if geom is not None and not geom.is_empty]
    if not valid_targets:
        return np.full(len(points_gdf), SENTINEL_NO_LAYER_DISTANCE, dtype=float)

    tree = STRtree(valid_targets)
    point_geoms = points_gdf.geometry.values
    indices, distances = tree.query_nearest(point_geoms, return_distance=True, all_matches=False)
    
    out_distances = np.full(len(points_gdf), SENTINEL_NO_LAYER_DISTANCE, dtype=float)
    if len(indices) > 0 and len(indices[0]) > 0:
        out_distances[indices[0]] = distances
        
    return out_distances


def save_spatial_metric_artifact(
    gdf: gpd.GeoDataFrame,
    municipio_slug: str,
    output_dir: Optional[str] = None,
    spectral_index: str = "NDVI",
) -> str:
    """
    Salva o artefato físico GeoPackage (.gpkg) para a Etapa 3.
    """
    idx_suffix = f"_{spectral_index.lower()}" if spectral_index else ""
    target_dir = Path(output_dir) if output_dir else get_output_dir("02_Metrica_Espacial")
    output_path = target_dir / f"metrica_espacial_{municipio_slug}{idx_suffix}.gpkg"
    
    gdf.to_file(output_path, driver="GPKG", layer="metrica_espacial")
    logger.info(f"Artefato de Métrica Espacial salvo: {output_path}")
    return str(output_path)

