import pytest
import geopandas as gpd
from shapely.geometry import Point, Polygon
from src.validation.schema_validator import (
    validate_crs,
    sanitize_geometries,
    validate_required_columns,
)


def test_validate_crs_success():
    gdf = gpd.GeoDataFrame(geometry=[Point(365000, 7920000)], crs="EPSG:31984")
    assert validate_crs(gdf, expected_crs="EPSG:31984") is True


def test_validate_crs_failure():
    gdf_nocrs = gpd.GeoDataFrame(geometry=[Point(0, 0)])
    with pytest.raises(ValueError, match="CRS não definido"):
        validate_crs(gdf_nocrs, expected_crs="EPSG:31984")

    gdf_wrongcrs = gpd.GeoDataFrame(geometry=[Point(0, 0)], crs="EPSG:4326")
    with pytest.raises(ValueError, match="CRS incorreto"):
        validate_crs(gdf_wrongcrs, expected_crs="EPSG:31984")


def test_sanitize_geometries():
    invalid_poly = Polygon([(0, 0), (2, 2), (2, 0), (0, 2), (0, 0)])
    gdf = gpd.GeoDataFrame(geometry=[invalid_poly], crs="EPSG:31984")
    assert not gdf.geometry.iloc[0].is_valid

    sanitized_gdf = sanitize_geometries(gdf)
    assert sanitized_gdf.geometry.iloc[0].is_valid


def test_validate_required_columns_success():
    gdf = gpd.GeoDataFrame({"largura_m": [2.5], "id_poste": [10]}, geometry=[Point(0, 0)])
    assert validate_required_columns(gdf, ["largura_m", "id_poste"]) is True


def test_validate_required_columns_missing():
    gdf = gpd.GeoDataFrame({"largura_m": [2.5]}, geometry=[Point(0, 0)])
    with pytest.raises(ValueError, match="Colunas ausentes"):
        validate_required_columns(gdf, ["largura_m", "id_poste"])
