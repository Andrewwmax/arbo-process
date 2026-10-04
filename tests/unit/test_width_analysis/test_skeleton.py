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
    simplified = simplify_skeleton(skeleton, min_branch_length=1.5)
    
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


def test_simplify_skeleton_preserves_multiple_branches():
    """Garante que simplify_skeleton NÃO descarta ramos principais de quadras e anéis."""
    # MultiLineString com 4 lados de uma quadra (cada um com 20m) e uma espícula curta de 0.5m
    side1 = LineString([(0, 0), (20, 0)])
    side2 = LineString([(20, 0), (20, 20)])
    side3 = LineString([(20, 20), (0, 20)])
    side4 = LineString([(0, 20), (0, 0)])
    spicule = LineString([(0, 0), (-0.5, -0.5)])

    mls = MultiLineString([side1, side2, side3, side4, spicule])
    simplified = simplify_skeleton(mls, min_branch_length=2.0)

    # Deve preservar os 4 lados da quadra
    assert isinstance(simplified, (LineString, MultiLineString))
    # O comprimento total deve ser pelo menos 80m (4 lados de 20m)
    assert simplified.length >= 80.0
    # A espícula de 0.5m foi descartada
    assert simplified.length < 80.5


def test_extract_skeleton_donut_polygon():
    """Garante que um polígono com furo (quadra de calçada fechada) extraia eixos em múltiplos lados."""
    # Calçada de 2m de largura contornando uma quadra de 40m x 40m
    exterior = [(0, 0), (40, 0), (40, 40), (0, 40), (0, 0)]
    interior = [[(2, 2), (38, 2), (38, 38), (2, 38), (2, 2)]]
    donut = Polygon(exterior, interior)

    sk = extract_skeleton(donut, sample_dist=1.0)
    assert not sk.is_empty
    # O esqueleto de uma quadra de 40x40 tem perímetro médio ~ 4 * 38 = 152m
    assert sk.length > 50.0
    simp = simplify_skeleton(sk, min_branch_length=2.0)
    assert simp.length > 50.0

