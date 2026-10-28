import tempfile
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin
import geopandas as gpd
from shapely.geometry import box

from src.preprocessing.candidate_mask import (
    crop_raster_by_polygon,
    compute_radiometric_statistics_from_raster,
)


def test_crop_raster_by_polygon_and_statistics():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        raw_tif = tmp_path / "teste_raster_20x20.tif"
        polygon_gpkg = tmp_path / "bairro_teste.gpkg"
        out_tif = tmp_path / "teste_raster_recortado.tif"

        # Criar raster 20x20 (origem 0, 20; resolução 1m)
        # Valores: 0.10 na borda externa, 0.80 no centro (vegetação densa)
        data = np.full((20, 20), 0.10, dtype=np.float32)
        data[5:15, 5:15] = 0.80

        transform = from_origin(0.0, 20.0, 1.0, 1.0)
        profile = {
            "driver": "GTiff",
            "height": 20,
            "width": 20,
            "count": 1,
            "dtype": "float32",
            "crs": "EPSG:31984",
            "transform": transform,
            "nodata": np.nan,
        }

        with rasterio.open(raw_tif, "w", **profile) as dst:
            dst.write(data, 1)

        # Polígono do bairro cobrindo apenas x: [5, 15], y: [5, 15] (centro do raster)
        bairro_geom = box(5.0, 5.0, 15.0, 15.0)
        gdf = gpd.GeoDataFrame({"id": [1], "geometry": [bairro_geom]}, crs="EPSG:31984")
        gdf.to_file(polygon_gpkg, driver="GPKG")

        # Executar recorte
        clipped = crop_raster_by_polygon(
            raster_path=raw_tif,
            polygon_path=polygon_gpkg,
            output_path=out_tif,
            crop=True,
        )

        assert clipped.exists()
        with rasterio.open(clipped) as res:
            assert res.width <= 11
            assert res.height <= 11
            arr = res.read(1)
            valid = arr[~np.isnan(arr)]
            assert len(valid) > 0
            assert np.allclose(valid, 0.80)

        # Testar cálculo de estatísticas radiométricas
        stats = compute_radiometric_statistics_from_raster(
            veg_raster_path=clipped,
            municipio_slug="teste_mun",
            spectral_index="MSAVI",
        )

        assert stats["total_pixels_validos"] == len(valid)
        assert np.isclose(stats["msavi_ndvi_medio"], 0.80)
        assert stats["dossel_denso_pct"] == 100.0
        assert stats["superficies_sem_vegetacao_pct"] == 0.0


def test_crop_raster_fallback_on_disjoint_polygon(tmp_path):
    raw_tif = tmp_path / "raster.tif"
    polygon_gpkg = tmp_path / "poligono_fora.gpkg"
    out_tif = tmp_path / "recortado.tif"

    data = np.full((10, 10), 0.5, dtype=np.float32)
    transform = from_origin(0.0, 10.0, 1.0, 1.0)
    profile = {
        "driver": "GTiff",
        "height": 10,
        "width": 10,
        "count": 1,
        "dtype": "float32",
        "crs": "EPSG:31984",
        "transform": transform,
    }
    with rasterio.open(raw_tif, "w", **profile) as dst:
        dst.write(data, 1)

    # Polígono totalmente fora do raster
    disjoint_poly = box(500.0, 500.0, 600.0, 600.0)
    gdf = gpd.GeoDataFrame({"id": [1], "geometry": [disjoint_poly]}, crs="EPSG:31984")
    gdf.to_file(polygon_gpkg, driver="GPKG")

    clipped = crop_raster_by_polygon(
        raster_path=raw_tif,
        polygon_path=polygon_gpkg,
        output_path=out_tif,
        crop=True,
    )
    # Como as geometrias não sobrepõem, faz fallback copiando o raster original
    assert clipped.exists()
    with rasterio.open(clipped) as res:
        assert res.width == 10
        assert res.height == 10

