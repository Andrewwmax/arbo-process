import pytest
import geopandas as gpd
from shapely.geometry import Point
from pathlib import Path
from main import load_layer_safely


def test_load_layer_safely_missing_not_required():
    result = load_layer_safely("caminho_inexistente_12345.gpkg", "teste_camada", required=False)
    assert result is None


def test_load_layer_safely_missing_required():
    with pytest.raises(FileNotFoundError):
        load_layer_safely("caminho_inexistente_12345.gpkg", "teste_camada", required=True)


def test_load_layer_safely_valid_file(tmp_path):
    valid_gpkg = tmp_path / "postes_teste.gpkg"
    gdf = gpd.GeoDataFrame({"id": [1, 2]}, geometry=[Point(365000, 7920000), Point(365010, 7920010)], crs="EPSG:31984")
    gdf.to_file(valid_gpkg, driver="GPKG")

    loaded = load_layer_safely(valid_gpkg, "postes", required=True)
    assert loaded is not None
    assert len(loaded) == 2
    assert loaded.crs.to_string() == "EPSG:31984"


def test_load_layer_safely_corrupt_file(tmp_path):
    corrupt_file = tmp_path / "corrupto.gpkg"
    corrupt_file.write_text("isto nao e um geopackage valido")

    loaded = load_layer_safely(corrupt_file, "corrupto", required=False)
    assert loaded is None
