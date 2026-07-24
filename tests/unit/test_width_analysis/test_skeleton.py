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
