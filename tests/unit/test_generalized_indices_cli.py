"""
Testes unitários para generalização de índices espectrais e parâmetros de caminhos explícitos.
"""

from pathlib import Path
import tempfile
import pytest
import numpy as np
import rasterio
from rasterio.transform import from_origin
import geopandas as gpd
from shapely.geometry import Polygon

from src.config import (
    DEFAULT_SPECTRAL_INDEX,
    AVAILABLE_SPECTRAL_INDICES,
    MAX_VEGETATION_INDEX_THRESHOLD,
)
from main import resolve_municipality_data_paths
from src.preprocessing.candidate_mask import (
    process_ndvi_tif_file,
    export_masked_ndvi_tif,
    get_registered_index,
)


def test_spectral_indices_config_defaults():
    assert "NDVI" in AVAILABLE_SPECTRAL_INDICES
    assert "SAVI" in AVAILABLE_SPECTRAL_INDICES
    assert "OSAVI" in AVAILABLE_SPECTRAL_INDICES
    assert "MSAVI" in AVAILABLE_SPECTRAL_INDICES
    assert DEFAULT_SPECTRAL_INDEX in AVAILABLE_SPECTRAL_INDICES


def test_resolve_municipality_data_paths_with_explicit_overrides():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        custom_tif = tmp_path / "custom_raster.tif"
        custom_tif.touch()
        custom_calcada = tmp_path / "custom_sidewalk.gpkg"
        custom_calcada.touch()
        custom_csv = tmp_path / "custom_species.csv"
        custom_csv.touch()

        paths = resolve_municipality_data_paths(
            base_dir=tmp_path,
            municipio_slug="saomateus",
            custom_vegetation_raster_path=str(custom_tif),
            custom_sidewalk_vector_path=str(custom_calcada),
            custom_species_csv_path=str(custom_csv),
        )

        assert paths["raster_tif"] == custom_tif
        assert paths["calcada_gpkg"] == custom_calcada
        assert paths["species_csv"] == custom_csv


def test_process_ndvi_tif_file_with_custom_spectral_index():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        tif_path = tmp_path / "multispectral.tif"
        gpkg_path = tmp_path / "calcada.gpkg"

        transform = from_origin(365000, 7924000, 2.0, 2.0)
        profile = {
            "driver": "GTiff",
            "count": 4,
            "dtype": "int16",
            "width": 10,
            "height": 10,
            "crs": "EPSG:31984",
            "transform": transform,
        }

        with rasterio.open(tif_path, "w", **profile) as dst:
            dst.write(np.full((10, 10), 100, dtype=np.int16), 1)  # Blue
            dst.write(np.full((10, 10), 150, dtype=np.int16), 2)  # Green
            dst.write(np.full((10, 10), 200, dtype=np.int16), 3)  # Red
            dst.write(np.full((10, 10), 220, dtype=np.int16), 4)  # NIR

        poly = Polygon([
            (365000, 7924000),
            (365020, 7924000),
            (365020, 7923980),
            (365000, 7923980),
        ])
        gdf = gpd.GeoDataFrame({"id": [1], "geometry": [poly]}, crs="EPSG:31984")
        gdf.to_file(gpkg_path, driver="GPKG")

        # Testa com SAVI
        vagos_savi = process_ndvi_tif_file(
            tif_path=str(tif_path),
            sidewalk_gpkg_path=str(gpkg_path),
            max_ndvi=0.3,
            min_sidewalk_width=0.5,
            spectral_index="SAVI",
        )
        assert not vagos_savi.empty
        assert "tipo_indice" in vagos_savi.columns
        assert vagos_savi["tipo_indice"].iloc[0] == "SAVI"
        assert "indice_vegetacao" in vagos_savi.columns
        assert "ndvi" in vagos_savi.columns

        # Testa com OSAVI
        vagos_osavi = process_ndvi_tif_file(
            tif_path=str(tif_path),
            sidewalk_gpkg_path=str(gpkg_path),
            max_ndvi=0.3,
            min_sidewalk_width=0.5,
            spectral_index="OSAVI",
        )
        assert not vagos_osavi.empty
        assert vagos_osavi["tipo_indice"].iloc[0] == "OSAVI"


def test_export_masked_tif_with_custom_spectral_index():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        tif_path = tmp_path / "multispectral.tif"
        gpkg_path = tmp_path / "calcada.gpkg"
        out_tif = tmp_path / "savi_mascarado.tif"

        transform = from_origin(365000, 7924000, 2.0, 2.0)
        profile = {
            "driver": "GTiff",
            "count": 4,
            "dtype": "int16",
            "width": 10,
            "height": 10,
            "crs": "EPSG:31984",
            "transform": transform,
        }

        with rasterio.open(tif_path, "w", **profile) as dst:
            dst.write(np.full((10, 10), 100, dtype=np.int16), 1)
            dst.write(np.full((10, 10), 150, dtype=np.int16), 2)
            dst.write(np.full((10, 10), 200, dtype=np.int16), 3)
            dst.write(np.full((10, 10), 220, dtype=np.int16), 4)

        poly = Polygon([
            (365000, 7924000),
            (365020, 7924000),
            (365020, 7923980),
            (365000, 7923980),
        ])
        gdf = gpd.GeoDataFrame({"id": [1], "geometry": [poly]}, crs="EPSG:31984")
        gdf.to_file(gpkg_path, driver="GPKG")

        res_path = export_masked_ndvi_tif(
            tif_path=str(tif_path),
            sidewalk_gpkg_path=str(gpkg_path),
            output_tif_path=str(out_tif),
            max_ndvi=0.3,
            spectral_index="SAVI",
        )
        assert Path(res_path).exists()
        with rasterio.open(res_path) as src:
            assert src.count == 1
            arr = src.read(1)
            assert arr.shape == (10, 10)


def test_main_cli_arguments_parsing():
    import subprocess
    import sys

    # Test main.py --help
    cmd = [sys.executable, "main.py", "--help"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0
    assert "--spectral-index" in res.stdout
    assert "--custom-vegetation-raster-path" in res.stdout
    assert "--custom-sidewalk-vector-path" in res.stdout
    assert "--custom-species-csv-path" in res.stdout
    assert "--max-index-threshold" in res.stdout
    assert "--max-index-treshold" in res.stdout
    assert "--max-ndvi" in res.stdout


def test_run_indices_cli_arguments_parsing():
    import subprocess
    import sys

    cmd = [sys.executable, "run_indices.py", "--help"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0
    assert "--indices" in res.stdout
    assert "--input-multispectral-dir" in res.stdout
    assert "--single-multispectral-file" in res.stdout
    assert "--output-comparatives-dir" in res.stdout
    assert "--output-rasters-dir" in res.stdout


def test_filter_vacant_centroids_with_max_index_threshold():
    from src.preprocessing.candidate_mask import filter_vacant_centroids
    from shapely.geometry import Point

    gdf = gpd.GeoDataFrame(
        {
            "ndvi": [0.1, 0.25, 0.4, 0.6],
            "indice_vegetacao": [0.1, 0.25, 0.4, 0.6],
            "largura_calcada_m": [2.0, 2.0, 2.0, 2.0],
            "geometry": [Point(0, 0), Point(1, 1), Point(2, 2), Point(3, 3)],
        },
        crs="EPSG:31984",
    )

    filtered = filter_vacant_centroids(gdf, max_index_threshold=0.3)
    assert len(filtered) == 2
    assert (filtered["indice_vegetacao"] < 0.3).all()


def test_export_all_pipeline_stage_maps_includes_etapa1():
    from src.visualization.map_exporter import export_all_pipeline_stage_maps

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        tif_path = tmp_path / "reference_ndvi.tif"

        transform = from_origin(365000, 7924000, 2.0, 2.0)
        profile = {
            "driver": "GTiff",
            "count": 1,
            "dtype": "float32",
            "width": 10,
            "height": 10,
            "crs": "EPSG:31984",
            "transform": transform,
        }
        with rasterio.open(tif_path, "w", **profile) as dst:
            dst.write(np.full((10, 10), 0.4, dtype=np.float32), 1)

        pipeline_params = {
            "spectral_index": "SAVI",
            "raster_tif_path": str(tif_path),
        }

        rendered = export_all_pipeline_stage_maps(
            municipio_slug="saomateus",
            export_enabled=True,
            pipeline_params=pipeline_params,
        )

        assert "etapa1_savi" in rendered
        assert Path(rendered["etapa1_savi"]).exists()


def test_artifact_and_map_filenames_contain_spectral_index():
    from src.preprocessing.candidate_mask import save_candidate_centroids_artifact
    from src.metrics.spatial_metric import save_spatial_metric_artifact
    from src.decision_matrix.buffers_exclusion import save_decision_matrix_artifact
    from src.species_selection.botanical_engine import save_species_selection_artifact

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)

        gdf = gpd.GeoDataFrame(
            {"me_p": [100.0], "nome_popular": ["Ipê"], "largura_calcada_m": [2.5]},
            geometry=[Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])],
            crs="EPSG:31984",
        )

        # Test candidate centroids filename
        art_vagos = save_candidate_centroids_artifact(gdf, "saomateus", output_dir=str(tmp_path), spectral_index="SAVI")
        assert "pixels_vagos_saomateus_savi.gpkg" in art_vagos
        assert Path(art_vagos).exists()

        # Test spatial metric filename
        art_metric = save_spatial_metric_artifact(gdf, "saomateus", output_dir=str(tmp_path), spectral_index="SAVI")
        assert "metrica_espacial_saomateus_savi.gpkg" in art_metric
        assert Path(art_metric).exists()

        # Test decision matrix filename
        art_matriz = save_decision_matrix_artifact(gdf, {}, "saomateus", output_dir=str(tmp_path), spectral_index="SAVI")
        assert "matriz_decisao_saomateus_savi.gpkg" in art_matriz
        assert Path(art_matriz).exists()

        # Test species selection filename
        art_especies = save_species_selection_artifact(gdf, "saomateus", output_dir=str(tmp_path), spectral_index="SAVI")
        assert "especies_selecionadas_saomateus_savi.gpkg" in art_especies
        assert Path(art_especies).exists()
        assert (tmp_path / "especies_selecionadas_saomateus_savi.csv").exists()

