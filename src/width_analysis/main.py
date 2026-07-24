"""
Orquestrador Principal do Módulo width_analysis.
Calcula automaticamente a largura local de polígonos a partir da extração do eixo central.
"""

import argparse
from pathlib import Path
from typing import List, Dict, Any, Optional

import geopandas as gpd
from shapely.geometry import Polygon, MultiPolygon

from src.width_analysis.geometry import load_polygon, clean_geometry
from src.width_analysis.skeleton import extract_skeleton, simplify_skeleton
from src.width_analysis.sampling import sample_centerline, compute_tangent, compute_normal
from src.width_analysis.measurement import compute_local_width, WidthMeasurement
from src.width_analysis.export import export_points, export_cross_sections, export_table
from src.width_analysis.utils import (
    SAMPLE_DISTANCE,
    CROSS_SECTION_LENGTH,
    TANGENT_WINDOW,
    MINIMUM_BRANCH_LENGTH,
)
from src.config import DEFAULT_CRS, get_output_dir
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def analyze_polygon_width(
    input_path: str,
    sample_distance: float = SAMPLE_DISTANCE,
    cross_section_length: float = CROSS_SECTION_LENGTH,
    tangent_window: float = TANGENT_WINDOW,
    minimum_branch_length: float = MINIMUM_BRANCH_LENGTH,
    output_gpkg_path: Optional[str] = None,
    output_csv_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Executa o fluxo completo de cálculo de largura local de um polígono vetorial.
    """
    logger.runtime(f"[width_analysis] Iniciando análise de largura do polígono: {input_path}")
    
    # 1. Carregamento e higienização geométrica
    polygon = load_polygon(input_path)
    polygon = clean_geometry(polygon)

    # 2. Extração e simplificação do eixo central (Skeleton)
    raw_skeleton = extract_skeleton(polygon)
    centerline = simplify_skeleton(raw_skeleton, min_branch_length=minimum_branch_length)

    logger.info(f"[width_analysis] Eixo central extraído com sucesso. Comprimento: {centerline.length:.2f}m")

    # 3. Amostragem em intervalos fixos
    samples = sample_centerline(centerline, step=sample_distance)
    logger.info(f"[width_analysis] Amostrados {len(samples)} pontos ao longo do eixo central.")

    # 4. Medição de largura local por seção transversal
    measurements: List[WidthMeasurement] = []
    
    total_len = centerline.length
    for idx, pt in enumerate(samples):
        # Distância proporcional ao longo do eixo
        dist_along = min(idx * sample_distance, total_len)
        
        tangent = compute_tangent(centerline, distance=dist_along, window=tangent_window)
        normal = compute_normal(tangent)
        
        meas = compute_local_width(
            polygon=polygon,
            sample_point=pt,
            distance_along_axis=dist_along,
            normal=normal,
            tangent=tangent,
            cross_section_length=cross_section_length,
        )
        measurements.append(meas)

    # 5. Exportação de dados e geração de artefatos
    pts_gdf = export_points(measurements, crs=DEFAULT_CRS)
    sections_gdf = export_cross_sections(measurements, crs=DEFAULT_CRS)
    centerline_gdf = gpd.GeoDataFrame([{"id": 1, "comprimento_m": round(centerline.length, 2), "geometry": centerline}], crs=DEFAULT_CRS)

    if not output_gpkg_path:
        stem = Path(input_path).stem
        output_gpkg_path = str(get_output_dir("01_Pixels_Vagos") / f"largura_poligono_{stem}.gpkg")

    if not output_csv_path:
        stem = Path(input_path).stem
        output_csv_path = str(get_output_dir("01_Pixels_Vagos") / f"largura_poligono_{stem}.csv")

    # Grava camadas no GeoPackage
    pts_gdf.to_file(output_gpkg_path, driver="GPKG", layer="pontos_medicao_largura")
    sections_gdf.to_file(output_gpkg_path, driver="GPKG", layer="secoes_transversais")
    centerline_gdf.to_file(output_gpkg_path, driver="GPKG", layer="eixo_central")

    export_table(measurements, output_csv_path)

    avg_width = pts_gdf["largura_m"].mean()
    logger.runtime(
        f"[width_analysis] Concluído com sucesso! {len(measurements)} seções analisadas. "
        f"Largura média: {avg_width:.2f}m. Artefato: {output_gpkg_path}"
    )

    return {
        "points_gdf": pts_gdf,
        "sections_gdf": sections_gdf,
        "centerline_gdf": centerline_gdf,
        "output_gpkg": output_gpkg_path,
        "output_csv": output_csv_path,
        "measurements": measurements,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Módulo width_analysis: Cálculo Automático da Largura Local de Polígonos")
    parser.add_argument("--input", required=True, help="Caminho do vetor de polígono (.gpkg, .shp, .geojson)")
    parser.add_argument("--step", type=float, default=SAMPLE_DISTANCE, help="Passo de amostragem em metros")
    parser.add_argument("--cross-len", type=float, default=CROSS_SECTION_LENGTH, help="Comprimento da linha transversal")
    args = parser.parse_args()

    analyze_polygon_width(
        input_path=args.input,
        sample_distance=args.step,
        cross_section_length=args.cross_len,
    )
