"""
Módulo skeleton.py: Extração e simplificação do eixo central (Skeleton / Medial Axis).
"""

from typing import Union, Optional
import numpy as np
from scipy.spatial import Voronoi
from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString, Point
from shapely.geometry.base import BaseGeometry
from shapely.ops import linemerge, unary_union
from src.config import EXTRA_SIMPLIFY_TOLERANCE
from src.logs.the_logger import get_app_logger
from src.width_analysis.utils import MINIMUM_BRANCH_LENGTH

logger = get_app_logger()


def safe_linemerge(geom: Optional[BaseGeometry]) -> Union[LineString, MultiLineString]:
    """
    Executa linemerge de forma segura, evitando erros de tipo do Shapely 2.0+
    quando a geometria já é um LineString simples ou contém coleções mistas.
    """
    if geom is None or geom.is_empty:
        return LineString()
    if isinstance(geom, LineString):
        return geom
    if isinstance(geom, MultiLineString):
        if len(geom.geoms) == 1:
            return geom.geoms[0]
        try:
            return linemerge(geom)
        except Exception:
            return geom
    if hasattr(geom, "geoms"):
        lines = []
        for g in geom.geoms:
            if isinstance(g, LineString) and not g.is_empty:
                lines.append(g)
            elif isinstance(g, MultiLineString):
                lines.extend([l for l in g.geoms if not l.is_empty])
        if not lines:
            return LineString()
        if len(lines) == 1:
            return lines[0]
        try:
            return linemerge(lines)
        except Exception:
            return MultiLineString(lines)
    return LineString()


def _fallback_centerline(geom: Polygon) -> LineString:
    """
    Fallback robusto para quando o Voronoi não gera arestas internas válidas.
    Utiliza o eixo medial do retângulo delimitador rotacionado (minimum rotated rectangle)
    e recorta rigorosamente dentro dos limites do polígono para garantir que nenhuma linha
    extrapole o polígono.
    """
    try:
        rect = geom.minimum_rotated_rectangle
        if not isinstance(rect, Polygon) or len(rect.exterior.coords) < 4:
            return LineString()
        coords = list(rect.exterior.coords)
        d01 = Point(coords[0]).distance(Point(coords[1]))
        d12 = Point(coords[1]).distance(Point(coords[2]))
        
        if d01 <= d12:
            # Lados curtos: 0-1 e 2-3
            m1 = ((coords[0][0] + coords[1][0]) / 2.0, (coords[0][1] + coords[1][1]) / 2.0)
            m2 = ((coords[2][0] + coords[3][0]) / 2.0, (coords[2][1] + coords[3][1]) / 2.0)
        else:
            # Lados curtos: 1-2 e 3-0
            m1 = ((coords[1][0] + coords[2][0]) / 2.0, (coords[1][1] + coords[2][1]) / 2.0)
            m2 = ((coords[3][0] + coords[0][0]) / 2.0, (coords[3][1] + coords[0][1]) / 2.0)
        
        axis_line = LineString([m1, m2])
        clipped = axis_line.intersection(geom)
        if clipped.is_empty:
            return LineString()
        if isinstance(clipped, LineString):
            return clipped
        if isinstance(clipped, MultiLineString):
            lines = [l for l in clipped.geoms if not l.is_empty]
            return max(lines, key=lambda l: l.length) if lines else LineString()
        if hasattr(clipped, "geoms"):
            lines = [g for g in clipped.geoms if isinstance(g, LineString) and not g.is_empty]
            return max(lines, key=lambda l: l.length) if lines else LineString()
        return LineString()
    except Exception as e:
        logger.debug(f"[width_analysis] Erro no fallback centerline: {e}")
        return LineString()


def extract_skeleton(geom: Union[Polygon, MultiPolygon], sample_dist: float = 0.5) -> Union[LineString, MultiLineString]:
    """
    Extrai o eixo central (skeleton) de um polígono utilizando diagrama de Voronoi.
    """
    logger.debug("[width_analysis] Extraindo skeleton por diagrama de Voronoi...")
    if geom is None or geom.is_empty:
        return LineString()

    if isinstance(geom, MultiPolygon):
        skeletons = [extract_skeleton(p, sample_dist) for p in geom.geoms if not p.is_empty]
        valid_skeletons = [s for s in skeletons if s and not s.is_empty]
        if not valid_skeletons:
            return LineString()
        if len(valid_skeletons) == 1:
            return valid_skeletons[0]
        return safe_linemerge(unary_union(valid_skeletons))

    # Amostragem densa de pontos no contorno (exterior e buracos)
    boundary_points = []
    exterior = geom.exterior
    if exterior is None or exterior.length == 0:
        return LineString()

    distances = np.arange(0, exterior.length, sample_dist)
    for d in distances:
        pt = exterior.interpolate(d)
        boundary_points.append((pt.x, pt.y))

    for interior in geom.interiors:
        if interior.length == 0:
            continue
        int_distances = np.arange(0, interior.length, sample_dist)
        for d in int_distances:
            pt = interior.interpolate(d)
            boundary_points.append((pt.x, pt.y))

    if len(boundary_points) < 4:
        return _fallback_centerline(geom)

    pts_arr = np.array(boundary_points)
    try:
        vor = Voronoi(pts_arr)
    except Exception as e:
        logger.debug(f"[width_analysis] Voronoi falhou ({e}), usando fallback.")
        return _fallback_centerline(geom)

    # Filtra arestas do Voronoi contidas no polígono com tolerância a corredores estreitos
    inside_lines = []
    buffered_geom = geom.buffer(EXTRA_SIMPLIFY_TOLERANCE)
    for v1_idx, v2_idx in vor.ridge_vertices:
        if v1_idx >= 0 and v2_idx >= 0:
            p1 = Point(vor.vertices[v1_idx])
            p2 = Point(vor.vertices[v2_idx])
            line = LineString([p1, p2])
            
            # Verifica se a linha do Voronoi está contida no polígono
            if geom.contains(line) or geom.covers(line):
                inside_lines.append(line)
            elif buffered_geom.contains(line):
                # Para calçadas muito estreitas (< 1m), oscilações milimétricas de vértices
                # não devem romper a continuidade: recorta rigorosamente dentro do polígono
                clipped = line.intersection(geom)
                if isinstance(clipped, LineString) and clipped.length > 0.01:
                    inside_lines.append(clipped)
                elif isinstance(clipped, MultiLineString):
                    inside_lines.extend([l for l in clipped.geoms if l.length > 0.01])

    if not inside_lines:
        return _fallback_centerline(geom)

    merged = safe_linemerge(unary_union(inside_lines))
    if merged.is_empty:
        return _fallback_centerline(geom)
    return merged


def simplify_skeleton(
    skeleton: Union[LineString, MultiLineString],
    min_branch_length: float = MINIMUM_BRANCH_LENGTH,
) -> Union[LineString, MultiLineString]:
    """
    Simplifica o skeleton removendo espículas secundárias e preservando TODOS os ramos
    relevantes de calçadas em anel (quadras), bifurcações ou trechos múltiplos.
    Retorna LineString (se apenas um ramo) ou MultiLineString (se múltiplos ramos válidos).
    """
    logger.debug("[width_analysis] Simplificando skeleton e eliminando ramificações...")
    if skeleton is None or skeleton.is_empty:
        return LineString()

    if isinstance(skeleton, LineString):
        return skeleton

    if isinstance(skeleton, MultiLineString):
        lines = [l for l in skeleton.geoms if not l.is_empty]
        if not lines:
            return LineString()

        valid_lines = [l for l in lines if l.length >= min_branch_length]
        if not valid_lines:
            # Em calçadas pequenas com ramos menores que min_branch_length,
            # preserva as maiores linhas para não descartar a calçada
            max_len = max(l.length for l in lines)
            valid_lines = [l for l in lines if l.length >= max_len * 0.5]
            if not valid_lines:
                valid_lines = lines

        union_geom = unary_union(valid_lines)
        if isinstance(union_geom, LineString):
            return union_geom

        merged = safe_linemerge(union_geom)
        if isinstance(merged, LineString):
            return merged
        elif isinstance(merged, MultiLineString):
            # Preserva TODOS os ramos que atendam ao comprimento mínimo
            final_branches = [b for b in merged.geoms if b.length >= min_branch_length]
            if not final_branches:
                final_branches = list(merged.geoms)
            if len(final_branches) == 1:
                return final_branches[0]
            return MultiLineString(final_branches)

    return LineString()
