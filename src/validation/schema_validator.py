"""
Módulo de Validação e Sanitização de Esquemas Espaciais (GeoPandas / Shapely).

Fornece funções para validação de CRS, correção topológica de geometrias e
checagem de colunas obrigatórias com tratamento de erros descritivo.
"""

from typing import List
import geopandas as gpd
from shapely.validation import make_valid
from src.config import DEFAULT_CRS


def validate_crs(gdf: gpd.GeoDataFrame, expected_crs: str = DEFAULT_CRS) -> bool:
    """
    Valida se o GeoDataFrame possui o CRS (Sistema de Referência de Coordenadas) esperado.
    
    Raises:
        ValueError: Se o CRS estiver indefinido ou diferente do esperado.
    """
    if gdf.crs is None:
        raise ValueError("CRS não definido no dataset vetorial.")
    
    crs_str = gdf.crs.to_string()
    if crs_str.upper() != expected_crs.upper() and gdf.crs.to_epsg() != int(expected_crs.split(":")[-1]):
        raise ValueError(
            f"CRS incorreto no dataset vetorial. Esperado: '{expected_crs}', Encontrado: '{crs_str}'."
        )
    
    return True


def sanitize_geometries(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Aplica a correção de consistência topológica shapely.validation.make_valid()
    e remove geometrias nulas/vazias.
    """
    sanitized_gdf = gdf.copy()
    
    invalid_mask = ~sanitized_gdf.geometry.is_valid
    if invalid_mask.any():
        sanitized_gdf.loc[invalid_mask, "geometry"] = sanitized_gdf.loc[invalid_mask, "geometry"].apply(make_valid)
    
    sanitized_gdf = sanitized_gdf[~sanitized_gdf.geometry.is_empty & sanitized_gdf.geometry.notnull()]
    
    return sanitized_gdf


def validate_required_columns(gdf: gpd.GeoDataFrame, required_columns: List[str]) -> bool:
    """
    Verifica a presença de colunas obrigatórias na tabela de atributos do GeoDataFrame.
    
    Raises:
        ValueError: Se alguma coluna requerida não for encontrada.
    """
    missing_cols = [col for col in required_columns if col not in gdf.columns]
    if missing_cols:
        raise ValueError(f"Colunas ausentes na camada espacial: {missing_cols}")
    
    return True
