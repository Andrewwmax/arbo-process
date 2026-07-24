import pytest
import geopandas as gpd
from shapely.geometry import Polygon, MultiPolygon
from src.width_analysis.geometry import clean_geometry, load_polygon


def test_clean_geometry_valid_polygon():
    """Garante que um polígono simples e válido mantêm sua estrutura e é retornado válido."""
    poly = Polygon([(0, 0), (10, 0), (10, 2), (0, 2), (0, 0)])
    cleaned = clean_geometry(poly)
    assert cleaned.is_valid
    assert isinstance(cleaned, (Polygon, MultiPolygon))
    assert pytest.approx(cleaned.area, abs=1e-4) == 20.0


def test_clean_geometry_invalid_self_intersecting():
    """Garante a correção de polígonos inválidos com auto-interseção."""
    # Polígono em 8 (inválido)
    invalid_poly = Polygon([(0, 0), (2, 2), (2, 0), (0, 2), (0, 0)])
    assert not invalid_poly.is_valid

    cleaned = clean_geometry(invalid_poly)
    assert cleaned.is_valid
