"""
Módulo geometry.py: Responsável por carregamento e higienização geométrica.
"""

import warnings
from typing import Union, List, Optional
from pathlib import Path
import geopandas as gpd
from shapely.geometry import Polygon, MultiPolygon
from shapely.validation import make_valid
from src.config import MIN_HOLE_AREA_M2, MIN_POLYGON_AREA_M2
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def _read_vector_safely(file_path: str) -> gpd.GeoDataFrame:
    """
    Carrega arquivo vetorial selecionando preferencialmente a camada de calçadas caso
    o GeoPackage contenha múltiplas camadas (ex: 'calcada' e 'dissolvido').
    """
    try:
        import pyogrio
        layers_info = pyogrio.list_layers(file_path)
        if len(layers_info) > 1:
            layer_names = [l[0] for l in layers_info]
            for candidate in ["calcada", "calcada_real", layer_names[0]]:
                if candidate in layer_names:
                    return gpd.read_file(file_path, layer=candidate)
    except Exception:
        pass
    return gpd.read_file(file_path)


def load_polygon(file_path: str) -> Union[Polygon, MultiPolygon]:
    """
    Carrega um arquivo geoespacial (Shapefile, GeoPackage, GeoJSON) e retorna a geometria consolidada do polígono.

    DEPRECIADO: sem uso no pipeline principal (apenas testes). Será removido em versão futura.
    """
    warnings.warn(
        "load_polygon está DEPRECIADO e será removido em versão futura.",
        DeprecationWarning,
        stacklevel=2,
    )
    logger.info(f"[width_analysis] Carregando vetor: {file_path}")
    if not Path(file_path).exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")

    gdf = _read_vector_safely(file_path)
    if gdf.empty:
        raise ValueError("O arquivo vetorial carregado está vazio.")

    combined_geom = gdf.union_all()
    return clean_geometry(combined_geom)


def load_all_polygons(file_path: str) -> List[Polygon]:
    """
    Carrega todas as feições de polígono individuais do arquivo vetorial (Shapefile, GPKG, GeoJSON),
    garantindo que cada trecho/quadra de calçada do bairro seja analisado individualmente.
    """
    logger.info(f"[width_analysis] Carregando feições individuais do vetor: {file_path}")
    if not Path(file_path).exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")

    gdf = _read_vector_safely(file_path)
    if gdf.empty:
        raise ValueError("O arquivo vetorial carregado está vazio.")

    polygons: List[Polygon] = []
    for geom in gdf.geometry:
        if geom is None or geom.is_empty:
            continue
        cleaned = clean_geometry(geom)
        if cleaned is None:
            continue
        if isinstance(cleaned, Polygon):
            if cleaned.area > MIN_POLYGON_AREA_M2:
                polygons.append(cleaned)
        elif isinstance(cleaned, MultiPolygon):
            for sub_p in cleaned.geoms:
                if not sub_p.is_empty and sub_p.area > MIN_POLYGON_AREA_M2:
                    polygons.append(sub_p)

    logger.info(f"[width_analysis] Total de feições de calçada extraídas para análise: {len(polygons)}")
    return polygons


def clean_geometry(geom: Union[Polygon, MultiPolygon], min_hole_area: float = MIN_HOLE_AREA_M2) -> Optional[Union[Polygon, MultiPolygon]]:
    """
    Corrige geometrias inválidas via make_valid() e remove furos/buracos internos pequenos.
    Retorna None se a geometria não contiver polígonos válidos (ex: linhas ou pontos espúrios).
    """
    if geom is None or geom.is_empty:
        return None

    if not geom.is_valid:
        logger.debug("Geometria inválida detectada. Aplicando make_valid().")
        geom = make_valid(geom)

    # Função interna para remover buracos pequenos de um Polygon simples
    def remove_small_holes(poly: Polygon) -> Polygon:
        if not poly.interiors:
            return poly
        valid_interiors = [
            interior for interior in poly.interiors
            if Polygon(interior).area >= min_hole_area
        ]
        return Polygon(poly.exterior, valid_interiors)

    if isinstance(geom, Polygon):
        cleaned = remove_small_holes(geom)
    elif isinstance(geom, MultiPolygon):
        cleaned_polys = [remove_small_holes(p) for p in geom.geoms if not p.is_empty]
        cleaned = MultiPolygon(cleaned_polys)
    else:
        # Se make_valid retornou GeometryCollection, extrai apenas os Polígonos
        polys = [g for g in getattr(geom, "geoms", [geom]) if isinstance(g, (Polygon, MultiPolygon))]
        if not polys:
            return None
        cleaned = polys[0] if len(polys) == 1 else MultiPolygon(polys)

    return cleaned

