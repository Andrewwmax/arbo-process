"""
Módulo measurement.py: Criação de seções transversais, corte com o polígono e cálculo de largura local.
"""

from dataclasses import dataclass
from typing import Tuple, Union, Optional, List
from shapely.geometry import Polygon, MultiPolygon, Point, LineString, MultiLineString
from shapely.geometry.base import BaseGeometry
from src.width_analysis.utils import CROSS_SECTION_LENGTH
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


def create_cross_section(point: Point, normal: Tuple[float, float], length: float = CROSS_SECTION_LENGTH) -> LineString:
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


def _extract_all_linestrings(geom: Optional[BaseGeometry]) -> List[LineString]:
    """
    Extrai recursivamente todos os LineStrings válidos de qualquer tipo geométrico,
    incluindo MultiLineString e GeometryCollection.
    """
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, LineString):
        return [geom]
    if isinstance(geom, MultiLineString):
        return [l for l in geom.geoms if not l.is_empty]
    if hasattr(geom, "geoms"):
        lines = []
        for g in geom.geoms:
            lines.extend(_extract_all_linestrings(g))
        return lines
    return []


def measure_width(
    intersection_geom: Optional[BaseGeometry],
    sample_point: Point,
    max_distance_from_point: float = 2.0,
) -> Tuple[float, Optional[LineString]]:
    """
    Calcula a largura métrica da interseção. Se for MultiLineString ou GeometryCollection
    (múltiplos cortes em polígonos complexos), seleciona o segmento contínuo que intersecta
    ou está mais próximo do ponto de amostragem.
    Descarta segmentos distantes (> max_distance_from_point) para evitar medições espúrias
    em polígonos vizinhos ou trechos desconexos.
    """
    lines = _extract_all_linestrings(intersection_geom)
    if not lines:
        return (0.0, None)

    # Filtra linhas próximas ao ponto de amostragem
    candidate_lines = [l for l in lines if l.distance(sample_point) <= max_distance_from_point]
    if not candidate_lines:
        return (0.0, None)

    closest_line = min(candidate_lines, key=lambda l: l.distance(sample_point))
    return (closest_line.length, closest_line)


def compute_local_width(
    polygon: Union[Polygon, MultiPolygon],
    sample_point: Point,
    distance_along_axis: float,
    normal: Tuple[float, float],
    tangent: Tuple[float, float],
    cross_section_length: float = CROSS_SECTION_LENGTH,
) -> WidthMeasurement:
    """
    Função principal de medição da largura local para um ponto de amostragem.
    Garante que a seção transversal seja rigorosamente recortada dentro do polígono,
    nunca propagando a linha transversal de sondagem (probe line) não recortada.
    """
    probe_line = create_cross_section(sample_point, normal, length=cross_section_length)
    clipped = intersect_polygon(polygon, probe_line)
    width, valid_section = measure_width(clipped, sample_point)

    final_section = valid_section if (valid_section is not None and not valid_section.is_empty) else LineString()

    return WidthMeasurement(
        point=sample_point,
        distance_along_axis=distance_along_axis,
        width=width,
        cross_section=final_section,
        tangent=tangent,
        normal=normal,
    )
