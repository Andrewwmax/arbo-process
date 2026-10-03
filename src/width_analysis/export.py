"""
Módulo export.py: Exportação de resultados em GeoDataFrame, GeoPackage e tabela CSV.
"""

from typing import List
from pathlib import Path
import pandas as pd
import geopandas as gpd
from src.width_analysis.measurement import WidthMeasurement
from src.config import DEFAULT_CRS
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def export_points(measurements: List[WidthMeasurement], crs: str = DEFAULT_CRS) -> gpd.GeoDataFrame:
    """
    Converte as medições em um GeoDataFrame de Pontos contendo os atributos de largura e distância.
    """
    if not measurements:
        return gpd.GeoDataFrame(columns=["id", "distancia_m", "largura_m", "x", "y", "geometry"], geometry="geometry", crs=crs)
    data = []
    for idx, m in enumerate(measurements, start=1):
        data.append({
            "id": idx,
            "distancia_m": round(m.distance_along_axis, 2),
            "largura_m": round(m.width, 2),
            "x": m.point.x,
            "y": m.point.y,
            "geometry": m.point,
        })
    return gpd.GeoDataFrame(data, crs=crs)


def export_cross_sections(measurements: List[WidthMeasurement], crs: str = DEFAULT_CRS) -> gpd.GeoDataFrame:
    """
    Converte as medições em um GeoDataFrame de Linhas (LineString) representando as seções transversais.
    Filtra medições vazias ou com largura zero para não poluir o arquivo vetorial com linhas inexistentes.
    """
    if not measurements:
        return gpd.GeoDataFrame(columns=["id", "distancia_m", "largura_m", "geometry"], geometry="geometry", crs=crs)
    data = []
    for idx, m in enumerate(measurements, start=1):
        if m.cross_section is not None and not m.cross_section.is_empty and m.width > 0:
            data.append({
                "id": idx,
                "distancia_m": round(m.distance_along_axis, 2),
                "largura_m": round(m.width, 2),
                "geometry": m.cross_section,
            })
    if not data:
        return gpd.GeoDataFrame(columns=["id", "distancia_m", "largura_m", "geometry"], geometry="geometry", crs=crs)
    return gpd.GeoDataFrame(data, crs=crs)


def export_table(measurements: List[WidthMeasurement], output_csv_path: str) -> pd.DataFrame:
    """
    Exporta a tabela relacional em formato CSV contendo todas as medições para análise SIG.
    """
    data = []
    for idx, m in enumerate(measurements, start=1):
        data.append({
            "ID": idx,
            "Distancia_m": round(m.distance_along_axis, 2),
            "Largura_m": round(m.width, 2),
            "X": m.point.x,
            "Y": m.point.y,
        })
    df = pd.DataFrame(data)
    
    output_path = Path(output_csv_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    logger.info(f"[width_analysis] Tabela de largura exportada em CSV: {output_path}")
    return df
