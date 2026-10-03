import pytest
from shapely.geometry import Polygon, Point, LineString
from src.width_analysis.measurement import (
    WidthMeasurement,
    create_cross_section,
    intersect_polygon,
    measure_width,
    compute_local_width,
)


def test_measure_width_rectangular_polygon():
    """Garante o cálculo exato da largura de um retângulo de 2m de largura."""
    # Retângulo de 20m x 2m (Y varia de -1 a 1, X varia de 0 a 20)
    poly = Polygon([(0, -1), (20, -1), (20, 1), (0, 1), (0, -1)])
    pt = Point(10, 0)
    normal = (0.0, 1.0)  # Perpendicular ao eixo X
    tangent = (1.0, 0.0)

    section = create_cross_section(pt, normal, length=100.0)
    clipped = intersect_polygon(poly, section)
    width, line = measure_width(clipped, pt)

    assert pytest.approx(width, abs=1e-3) == 2.0

    meas = compute_local_width(poly, pt, distance_along_axis=10.0, normal=normal, tangent=tangent)
    assert isinstance(meas, WidthMeasurement)
    assert pytest.approx(meas.width, abs=1e-3) == 2.0


def test_compute_local_width_never_returns_unclipped_probe_line():
    """Garante que compute_local_width NUNCA retorne a linha de sondagem de 100m quando não houver corte válido."""
    # Polígono longe do ponto de amostragem
    poly = Polygon([(50, 50), (60, 50), (60, 52), (50, 52), (50, 50)])
    pt = Point(0, 0)
    normal = (0.0, 1.0)
    tangent = (1.0, 0.0)

    meas = compute_local_width(poly, pt, distance_along_axis=0.0, normal=normal, tangent=tangent, cross_section_length=100.0)
    assert meas.width == 0.0
    # A seção transversal NUNCA pode ter comprimento 100.0m
    assert meas.cross_section.length == 0.0
    assert meas.cross_section.is_empty


def test_measure_width_with_geometry_collection():
    """Garante extração correta de linhas a partir de GeometryCollection."""
    from shapely.geometry import GeometryCollection
    pt = Point(5, 0)
    line1 = LineString([(5, -1), (5, 1)])
    coll = GeometryCollection([line1, Point(5, 5)])
    
    width, valid_line = measure_width(coll, pt)
    assert pytest.approx(width, abs=1e-3) == 2.0
    assert valid_line.equals(line1)

