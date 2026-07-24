"""
Módulo skeleton.py: Extração e simplificação do eixo central (Skeleton / Medial Axis).
"""

from typing import Union, List
import numpy as np
from scipy.spatial import Voronoi
from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString, Point
from shapely.ops import linemerge, unary_union
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def extract_skeleton(geom: Union[Polygon, MultiPolygon], sample_dist: float = 0.5) -> Union[LineString, MultiLineString]:
    """
    Extrai o eixo central (skeleton) de um polígono utilizando diagrama de Voronoi.
    """
    logger.debug("[width_analysis] Extraindo skeleton por diagrama de Voronoi...")
    if isinstance(geom, MultiPolygon):
        skeletons = [extract_skeleton(p, sample_dist) for p in geom.geoms if not p.is_empty]
        return linemerge(unary_union(skeletons))

    # Amostragem densa de pontos no contorno (exterior e buracos)
    boundary_points = []
    exterior = geom.exterior
    distances = np.arange(0, exterior.length, sample_dist)
    for d in distances:
        pt = exterior.interpolate(d)
        boundary_points.append((pt.x, pt.y))

    for interior in geom.interiors:
        int_distances = np.arange(0, interior.length, sample_dist)
        for d in int_distances:
            pt = interior.interpolate(d)
            boundary_points.append((pt.x, pt.y))

    pts_arr = np.array(boundary_points)
    vor = Voronoi(pts_arr)

    # Filtra arrestas do Voronoi contidas estritamente no polígono
    inside_lines = []
    for v1_idx, v2_idx in vor.ridge_vertices:
        if v1_idx >= 0 and v2_idx >= 0:
            p1 = Point(vor.vertices[v1_idx])
            p2 = Point(vor.vertices[v2_idx])
            line = LineString([p1, p2])
            
            # Verifica se a linha transversal do Voronoi está contida no polígono
            if geom.contains(line) or geom.covers(line):
                inside_lines.append(line)

    if not inside_lines:
        # Fallback para linha simples entre centroides/extremos se Voronoi falhar
        rect = geom.minimum_rotated_rectangle
        coords = list(rect.exterior.coords)
        return LineString([coords[0], coords[2]])

    merged = linemerge(unary_union(inside_lines))
    return merged


def simplify_skeleton(skeleton: Union[LineString, MultiLineString], min_branch_length: float = 3.0) -> LineString:
    """
    Simplifica o skeleton removendo ramificações secundárias (espículas) e retendo o caminho contínuo mais longo.
    """
    logger.debug("[width_analysis] Simplificando skeleton e eliminando ramificações...")
    if isinstance(skeleton, LineString):
        return skeleton

    if isinstance(skeleton, MultiLineString):
        lines = list(skeleton.geoms)
        valid_lines = [l for l in lines if l.length >= min_branch_length]
        if not valid_lines:
            valid_lines = lines

        union_geom = unary_union(valid_lines)
        if isinstance(union_geom, LineString):
            return union_geom

        merged = linemerge(union_geom)
        if isinstance(merged, LineString):
            return merged
        elif isinstance(merged, MultiLineString):
            sorted_merged = sorted(list(merged.geoms), key=lambda l: l.length, reverse=True)
            return sorted_merged[0]

    return skeleton
