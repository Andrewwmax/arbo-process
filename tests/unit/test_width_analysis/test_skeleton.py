import pytest
from shapely.geometry import Polygon, LineString, MultiLineString
from src.width_analysis.skeleton import extract_skeleton, simplify_skeleton


def test_extract_skeleton_retangular_polygon():
    """Garante que a extração do skeleton de um retângulo gera um eixo contínuo."""
    # Retângulo de 2m x 20m
    poly = Polygon([(0, 0), (20, 0), (20, 2), (0, 2), (0, 0)])
    skeleton = extract_skeleton(poly)
    
    assert not skeleton.is_empty
    assert isinstance(skeleton, (LineString, MultiLineString))


def test_simplify_skeleton_returns_linestring():
    """Testa se a simplificação remove ramificações mantendo o caminho principal."""
    poly = Polygon([(0, 0), (20, 0), (20, 2), (0, 2), (0, 0)])
    skeleton = extract_skeleton(poly)
    simplified = simplify_skeleton(skeleton, min_branch_length=1.0)
    
    assert isinstance(simplified, LineString)
    assert simplified.length > 10.0


def test_safe_linemerge_single_linestring():
    """Garante que safe_linemerge não lança ValueError: Cannot linemerge LINESTRING."""
    from src.width_analysis.skeleton import safe_linemerge
    line = LineString([(0, 0), (10, 10)])
    merged = safe_linemerge(line)
    assert isinstance(merged, LineString)
    assert merged.equals(line)


def test_safe_linemerge_multilinestring_and_collections():
    """Garante tratamento correto de MultiLineString e GeometryCollection."""
    from src.width_analysis.skeleton import safe_linemerge
    from shapely.geometry import GeometryCollection, Point
    mls = MultiLineString([
        LineString([(0, 0), (1, 1)]),
        LineString([(1, 1), (2, 2)]),
    ])
    merged = safe_linemerge(mls)
    assert isinstance(merged, LineString)
    assert merged.length == pytest.approx(LineString([(0, 0), (2, 2)]).length)

    coll = GeometryCollection([LineString([(0, 0), (5, 0)]), Point(2, 3)])
    merged_coll = safe_linemerge(coll)
    assert isinstance(merged_coll, LineString)
    assert merged_coll.length == 5.0


def test_extract_skeleton_small_polygon_fallback():
    """Garante que polígonos pequenos/alongados utilizem fallback sem falha ou extrapolação."""
    # Retângulo estreito onde Voronoi pode ter pouquíssimos pontos
    poly = Polygon([(0, 0), (5, 0), (5, 0.4), (0, 0.4), (0, 0)])
    skeleton = extract_skeleton(poly, sample_dist=0.5)
    assert not skeleton.is_empty
    # A linha do skeleton deve estar contida dentro do polígono
    assert poly.buffer(1e-3).contains(skeleton)

