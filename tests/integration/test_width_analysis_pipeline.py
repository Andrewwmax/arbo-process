import pytest
from pathlib import Path
import geopandas as gpd
from shapely.geometry import Polygon
from src.width_analysis.main import analyze_polygon_width


def test_width_analysis_full_pipeline(tmp_path):
    """Testa o fluxo completo do módulo width_analysis salvando artefatos em diretório temporário."""
    # Cria um polígono de calçada simulado (100m de comprimento x 3m de largura)
    poly = Polygon([(0, 0), (100, 0), (100, 3), (0, 3), (0, 0)])
    gdf = gpd.GeoDataFrame([{"geometry": poly}], crs="EPSG:31984")
    
    input_gpkg = str(tmp_path / "calcada_teste.gpkg")
    gdf.to_file(input_gpkg, driver="GPKG")

    output_gpkg = str(tmp_path / "output_largura.gpkg")
    output_csv = str(tmp_path / "output_largura.csv")

    results = analyze_polygon_width(
        input_path=input_gpkg,
        sample_distance=5.0,
        cross_section_length=20.0,
        output_gpkg_path=output_gpkg,
        output_csv_path=output_csv,
    )

    assert Path(output_gpkg).exists()
    assert Path(output_csv).exists()

    pts = results["points_gdf"]
    assert len(pts) > 10
    # A largura calculada nas seções internas deve ser ~3.0m
    mean_w = pts["largura_m"].mean()
    assert pytest.approx(mean_w, abs=0.5) == 3.0
