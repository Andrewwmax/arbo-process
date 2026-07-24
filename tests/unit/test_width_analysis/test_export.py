import pytest
from pathlib import Path
from shapely.geometry import Point, LineString
from src.width_analysis.measurement import WidthMeasurement
from src.width_analysis.export import export_points, export_cross_sections, export_table


def test_export_points_and_sections(tmp_path):
    """Testa a geração de GeoDataFrames de pontos, linhas e gravação de tabela CSV."""
    meas = WidthMeasurement(
        point=Point(10.0, 5.0),
        distance_along_axis=0.0,
        width=3.5,
        cross_section=LineString([(10.0, 3.25), (10.0, 6.75)]),
        tangent=(1.0, 0.0),
        normal=(0.0, 1.0),
    )
    
    pts_gdf = export_points([meas], crs="EPSG:31984")
    sections_gdf = export_cross_sections([meas], crs="EPSG:31984")
    
    assert len(pts_gdf) == 1
    assert pts_gdf.iloc[0]["largura_m"] == 3.5
    assert len(sections_gdf) == 1
    assert sections_gdf.iloc[0]["largura_m"] == 3.5

    csv_file = str(tmp_path / "medicoes.csv")
    df_csv = export_table([meas], csv_file)
    assert Path(csv_file).exists()
    assert "Largura_m" in df_csv.columns
