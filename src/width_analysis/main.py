"""
Orquestrador Principal do Módulo width_analysis.
Calcula automaticamente a largura local de polígonos a partir da extração do eixo central.
"""

import argparse
from pathlib import Path
from typing import List, Dict, Any, Optional

import geopandas as gpd
from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString

from src.width_analysis.geometry import load_polygon, clean_geometry, load_all_polygons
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
    Executa o fluxo completo de cálculo de largura local para TODAS as feições de calçada do GeoPackage.
    """
    logger.info(f"[WIDTH ANALYSIS] Iniciando análise de largura em todas as feições de: {input_path}")
    
    # 1. Carregamento de todas as feições de polígono de calçada
    polygons = load_all_polygons(input_path)
    
    all_measurements: List[WidthMeasurement] = []
    centerlines: List[LineString] = []
    global_distance = 0.0

    for p_idx, polygon in enumerate(polygons, start=1):
        try:
            # 2. Extração e simplificação do eixo central (Skeleton)
            raw_skeleton = extract_skeleton(polygon)
            centerline = simplify_skeleton(raw_skeleton, min_branch_length=minimum_branch_length)
            
            if centerline is None or centerline.is_empty:
                continue

            # Suporta tanto LineString quanto MultiLineString (múltiplos ramos/faces da quadra)
            branches = [centerline] if isinstance(centerline, LineString) else list(centerline.geoms)

            for b in branches:
                if b.is_empty or b.length == 0:
                    continue
                centerlines.append(b)

                # 3. Amostragem em intervalos fixos
                samples = sample_centerline(b, step=sample_distance)
                total_len = b.length
                
                # 4. Medição de largura local por seção transversal
                for idx, pt in enumerate(samples):
                    dist_along = min(idx * sample_distance, total_len)
                    
                    tangent = compute_tangent(b, distance=dist_along, window=tangent_window)
                    normal = compute_normal(tangent)
                    
                    meas = compute_local_width(
                        polygon=polygon,
                        sample_point=pt,
                        distance_along_axis=global_distance + dist_along,
                        normal=normal,
                        tangent=tangent,
                        cross_section_length=cross_section_length,
                    )
                    all_measurements.append(meas)
                    
                global_distance += total_len
            
        except Exception as e:
            logger.warning(f"[width_analysis] Falha ao processar feição de calçada {p_idx}: {e}")
            continue

    logger.info(f"[width_analysis] Processamento concluído para {len(polygons)} feições. Total de {len(all_measurements)} seções medidas.")

    # 5. Exportação de dados e geração de artefatos
    pts_gdf = export_points(all_measurements, crs=DEFAULT_CRS)
    sections_gdf = export_cross_sections(all_measurements, crs=DEFAULT_CRS)
    
    centerlines_data = [{"id": i+1, "comprimento_m": round(cl.length, 2), "geometry": cl} for i, cl in enumerate(centerlines)]
    centerline_gdf = gpd.GeoDataFrame(centerlines_data, crs=DEFAULT_CRS) if centerlines_data else gpd.GeoDataFrame(columns=["id", "comprimento_m", "geometry"], crs=DEFAULT_CRS)

    if not output_gpkg_path:
        stem = Path(input_path).stem
        output_gpkg_path = str(get_output_dir("01_Pixels_Vagos") / f"largura_poligono_{stem}.gpkg")

    if not output_csv_path:
        stem = Path(input_path).stem
        output_csv_path = str(get_output_dir("01_Pixels_Vagos") / f"largura_poligono_{stem}.csv")

    pts_gdf.to_file(output_gpkg_path, driver="GPKG", layer="pontos_medicao_largura")
    sections_gdf.to_file(output_gpkg_path, driver="GPKG", layer="secoes_transversais")
    centerline_gdf.to_file(output_gpkg_path, driver="GPKG", layer="eixo_central")

    export_table(all_measurements, output_csv_path)

    avg_width = pts_gdf["largura_m"].mean() if not pts_gdf.empty else 0.0
    logger.info(
        f"[WIDTH ANALYSIS] Concluído com sucesso! {len(all_measurements)} seções analisadas em {len(polygons)} calçadas. "
        f"Largura média: {avg_width:.2f}m. Artefato: {output_gpkg_path}"
    )

    return {
        "points_gdf": pts_gdf,
        "sections_gdf": sections_gdf,
        "centerline_gdf": centerline_gdf,
        "output_gpkg": output_gpkg_path,
        "output_csv": output_csv_path,
        "measurements": all_measurements,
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
