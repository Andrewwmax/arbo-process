"""
Módulo measurement.py: Criação de seções transversais, corte com o polígono e cálculo de largura local.
"""

from dataclasses import dataclass
from typing import Tuple, Union, Optional, Any
from shapely.geometry import Polygon, MultiPolygon, Point, LineString, MultiLineString
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


@dataclass
class WidthMeasurement:
    point: Point
    distance_along_axis: float
    width: float
    cross_section: LineString
    tangent: Tuple[float, float]
    normal: Tuple[float, float]


def create_cross_section(point: Point, normal: Tuple[float, float], length: float = 100.0) -> LineString:
    """
    Constrói a linha de seção transversal perpendicular estendendo-se por length / 2 para ambos os lados do ponto.
    """
    nx, ny = normal
    half_len = length / 2.0

    p1 = Point(point.x - nx * half_len, point.y - ny * half_len)
    p2 = Point(point.x + nx * half_len, point.y + ny * half_len)

    return LineString([p1, p2])


def intersect_polygon(polygon: Union[Polygon, MultiPolygon], cross_section: LineString) -> Union[LineString, MultiLineString]:
    """
    Realiza a interseção espacial da linha transversal com o polígono.
    """
    if polygon is None or polygon.is_empty or cross_section is None or cross_section.is_empty:
        return LineString()

    intersection = cross_section.intersection(polygon)
    return intersection


def measure_width(intersection_geom: Union[LineString, MultiLineString, Any], sample_point: Point) -> Tuple[float, Optional[LineString]]:
    """
    Calcula a largura métrica da interseção. Se for MultiLineString (múltiplos cortes em polígonos complexos),
    seleciona o segmento contínuo que intersecta ou que está mais próximo do ponto de amostragem.
    """
    if intersection_geom is None or intersection_geom.is_empty:
        return (0.0, None)

    if isinstance(intersection_geom, LineString):
        return (intersection_geom.length, intersection_geom)

    if isinstance(intersection_geom, MultiLineString):
        lines = list(intersection_geom.geoms)
        
        # Procura a linha que contém ou está mais próxima do ponto de amostragem
        closest_line = min(lines, key=lambda l: l.distance(sample_point))
        return (closest_line.length, closest_line)

    # Caso a interseção resulte em GeometryCollection, extrai linhas
    lines = [g for g in getattr(intersection_geom, "geoms", []) if isinstance(g, LineString)]
    if not lines:
        return (0.0, None)

    closest_line = min(lines, key=lambda l: l.distance(sample_point))
    return (closest_line.length, closest_line)


def compute_local_width(
    polygon: Union[Polygon, MultiPolygon],
    sample_point: Point,
    distance_along_axis: float,
    normal: Tuple[float, float],
    tangent: Tuple[float, float],
    cross_section_length: float = 100.0,
) -> WidthMeasurement:
    """
    Função principal de medição da largura local para um ponto de amostragem.
    """
    cross_section = create_cross_section(sample_point, normal, length=cross_section_length)
    clipped = intersect_polygon(polygon, cross_section)
    width, valid_section = measure_width(clipped, sample_point)

    return WidthMeasurement(
        point=sample_point,
        distance_along_axis=distance_along_axis,
        width=width,
        cross_section=valid_section if valid_section else cross_section,
        tangent=tangent,
        normal=normal,
    )
