"""
Módulo de Validação e Sanitização de Esquemas Espaciais (GeoPandas / Shapely).

Fornece funções para validação de CRS, correção topológica de geometrias e
checagem de colunas obrigatórias com tratamento de erros descritivo.
"""

import geopandas as gpd
import pandas as pd
from shapely.validation import make_valid

from src.config import DEFAULT_CRS
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def validate_crs(gdf: gpd.GeoDataFrame, expected_crs: str = DEFAULT_CRS) -> bool:
    """
    Valida se o GeoDataFrame possui CRS esperado e projetado.
    
    Raises:
        ValueError: Se o CRS estiver indefinido, incorreto ou não for projetado.
    """
    if gdf is None:
        raise ValueError("GeoDataFrame é nulo.")
    if gdf.crs is None:
        raise ValueError("CRS não definido no dataset vetorial.")
    
    crs_str = gdf.crs.to_string()
    expected_epsg = int(expected_crs.split(":")[-1]) if ":" in expected_crs else None
    current_epsg = gdf.crs.to_epsg()
    if crs_str.upper() != expected_crs.upper() and (
        expected_epsg is None or current_epsg != expected_epsg
    ):
        raise ValueError(
            f"CRS incorreto no dataset vetorial. Esperado: '{expected_crs}', "
            f"Encontrado: '{crs_str}'."
        )
    
    if not gdf.crs.is_projected:
        raise ValueError(
            f"CRS não métrico/projetado detectado: '{gdf.crs}'. "
            "Operações métricas exigem projeção plana (ex: UTM)."
        )
    
    return True


def ensure_metric_crs(
    gdf: gpd.GeoDataFrame,
    expected_crs: str = DEFAULT_CRS,
) -> gpd.GeoDataFrame:
    """
    Garante CRS métrico projetado, reprojetando para expected_crs se necessário.
    
    Raises:
        ValueError: Se o CRS for indefinido ou se o CRS final não for métrico/projetado.
    """
    if gdf is None or gdf.empty:
        return gdf
    if gdf.crs is None:
        raise ValueError("CRS ausente no dataset vetorial.")
    
    expected_epsg = int(expected_crs.split(":")[-1]) if ":" in expected_crs else None
    current_epsg = gdf.crs.to_epsg()
    
    needs_reproject = False
    if expected_epsg is not None and current_epsg is not None:
        if current_epsg != expected_epsg:
            needs_reproject = True
    elif gdf.crs.to_string().upper() != expected_crs.upper():
        needs_reproject = True
        
    if needs_reproject:
        logger.debug(
            f"[schema_validator] Reprojetando de '{gdf.crs}' para '{expected_crs}'."
        )
        gdf = gdf.to_crs(expected_crs)
        
    if not gdf.crs.is_projected:
        raise ValueError(
            f"CRS resultante não é métrico/projetado: '{gdf.crs}'. "
            "Operações espaciais exigem CRS métrico (ex: UTM)."
        )
        
    return gdf


def sanitize_geometries(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Aplica a correção de consistência topológica shapely.validation.make_valid()
    e remove geometrias nulas/vazias.
    """
    if gdf is None or gdf.empty:
        return gdf
        
    sanitized_gdf = gdf.copy()
    
    invalid_mask = ~sanitized_gdf.geometry.is_valid
    if invalid_mask.any():
        num_invalid = int(invalid_mask.sum())
        logger.debug(
            f"[schema_validator] Corrigindo {num_invalid} geometrias via make_valid()."
        )
        sanitized_gdf.loc[invalid_mask, "geometry"] = (
            sanitized_gdf.loc[invalid_mask, "geometry"].apply(make_valid)
        )
    
    valid_geoms = ~sanitized_gdf.geometry.is_empty & sanitized_gdf.geometry.notnull()
    sanitized_gdf = sanitized_gdf[valid_geoms]
    
    return sanitized_gdf


def validate_required_columns(
    gdf: gpd.GeoDataFrame | pd.DataFrame,
    required_columns: list[str],
) -> bool:
    """
    Verifica a presença de colunas obrigatórias na tabela de atributos do GeoDataFrame.
    
    Raises:
        ValueError: Se alguma coluna requerida não for encontrada.
    """
    if gdf is None:
        raise ValueError("GeoDataFrame é nulo.")
    missing_cols = [col for col in required_columns if col not in gdf.columns]
    if missing_cols:
        raise ValueError(f"Colunas ausentes na camada espacial: {missing_cols}")
    
    return True
