import os
import pytest
import numpy as np
import rasterio
from rasterio.transform import from_origin
import geopandas as gpd
from shapely.geometry import Polygon
from src.preprocessing.candidate_mask import export_masked_ndvi_tif


def test_export_masked_ndvi_tif_preserves_georeferencing_and_metadata(tmp_path):
    """
    Garante que a exportação da imagem GeoTIFF mascarada preserva a transformação Affine,
    CRS, dimensões, metadados e os valores originais de NDVI dos pixels vagos.
    """
    # 1. Cria um arquivo GeoTIFF temporário simulado (10x10 pixels, resolução de 2m)
    transform = from_origin(360000, 7900000, 2.0, 2.0)
    crs = "EPSG:31984"
    ndvi_data = np.array([
        [0.1, 0.2, 0.6, 0.8, 0.1],
        [0.15, 0.25, 0.7, 0.9, 0.2],
        [0.05, 0.1, 0.55, 0.4, 0.1],
        [0.2, 0.28, 0.8, 0.85, 0.25],
        [0.12, 0.18, 0.65, 0.75, 0.15],
    ], dtype=np.float32)

    input_tif = str(tmp_path / "input_ndvi.tif")
    with rasterio.open(
        input_tif,
        "w",
        driver="GTiff",
        height=ndvi_data.shape[0],
        width=ndvi_data.shape[1],
        count=1,
        dtype=ndvi_data.dtype,
        crs=crs,
        transform=transform,
        nodata=np.nan,
    ) as dst:
        dst.write(ndvi_data, 1)

    # 2. Cria um vetor de calçada cobrindo a região esquerda (cols 0 e 1)
    poly = Polygon([(360000, 7900000), (360004, 7900000), (360004, 7899990), (360000, 7899990), (360000, 7900000)])
    gdf = gpd.GeoDataFrame([{"geometry": poly}], crs=crs)
    input_gpkg = str(tmp_path / "calcada.gpkg")
    gdf.to_file(input_gpkg, driver="GPKG")

    output_tif = str(tmp_path / "ndvi_mascarado_teste.tif")

    # 3. Executa a exportação mascarada
    result_path = export_masked_ndvi_tif(
        tif_path=input_tif,
        sidewalk_gpkg_path=input_gpkg,
        output_tif_path=output_tif,
        max_ndvi=0.3,
    )

    assert os.path.exists(result_path)

    # 4. Lê o arquivo GeoTIFF gerado e verifica se os metadados e georreferenciamento foram mantidos 100%
    with rasterio.open(result_path) as out_ds:
        assert out_ds.crs.to_string() == crs
        assert out_ds.transform == transform
        assert out_ds.width == ndvi_data.shape[1]
        assert out_ds.height == ndvi_data.shape[0]

        masked_array = out_ds.read(1)
        
        # Pixels dentro da calçada com NDVI < 0.3 devem manter seus valores internos exatos
        assert pytest.approx(masked_array[0, 0], abs=1e-4) == 0.1
        assert pytest.approx(masked_array[0, 1], abs=1e-4) == 0.2

        # Pixels com NDVI >= 0.3 ou fora da calçada devem ser NaN (nodata)
        assert np.isnan(masked_array[0, 2])
        assert np.isnan(masked_array[0, 3])


def test_assign_local_width_from_analysis_distance_cutoff():
    """Garante que centroides além de max_search_distance recebam largura 0.0 e não herdem larguras distantes."""
    from shapely.geometry import Point
    from src.preprocessing.candidate_mask import assign_local_width_from_analysis

    # Dois centroides: um próximo (1m) e outro distante (20m) da medição
    cent_close = Point(0.0, 1.0)
    cent_far = Point(0.0, 20.0)
    centroids_gdf = gpd.GeoDataFrame([{"geometry": cent_close}, {"geometry": cent_far}], crs="EPSG:31984")

    # Ponto de medição do width_analysis na origem com largura 3.5m
    meas_pt = Point(0.0, 0.0)
    width_pts_gdf = gpd.GeoDataFrame([{"geometry": meas_pt, "largura_m": 3.5}], crs="EPSG:31984")

    res = assign_local_width_from_analysis(centroids_gdf, width_pts_gdf, max_search_distance=5.0)

    # O ponto próximo deve herdar 3.5m
    assert pytest.approx(res.iloc[0]["largura_calcada_m"], abs=1e-3) == 3.5
    # O ponto distante deve ser zerado (0.0m)
    assert res.iloc[1]["largura_calcada_m"] == 0.0
