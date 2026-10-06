"""
Testes unitários para o módulo de índices de vegetação (src/indices).
"""

from pathlib import Path
import tempfile
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from src.indices import (
    CLASS_BINS,
    INDEX_REGISTRY,
    apply_ghost_pixels,
    compute_index_area_stats,
    get_registered_index,
    list_registered_indices,
    normalize_theoretical,
    register_index,
    VegetationIndicesPipeline,
    calculate_index_from_fused_raster,
    Indice,
    NDVI,
    SAVI,
    OSAVI,
    MSAVI,
    INDICES_REGISTRADOS,
)
from src.indices.spectral import MSAVIIndex, NDVIIndex, OSAVIIndex, SAVIIndex


def test_registered_indices_presence():
    indices = list_registered_indices()
    for required in ["NDVI", "SAVI", "OSAVI", "MSAVI"]:
        assert required in indices


def test_spectral_indices_canonical_values():
    # Caso canônico: NIR=0.8, RED=0.2
    nir = np.array([[0.8]], dtype=np.float32)
    red = np.array([[0.2]], dtype=np.float32)

    ndvi = NDVIIndex().compute(nir, red)
    assert np.isclose(ndvi[0, 0], 0.6, atol=1e-5)

    savi = SAVIIndex(l_factor=0.5).compute(nir, red)
    assert np.isclose(savi[0, 0], 0.6, atol=1e-5)

    osavi = OSAVIIndex(factor=0.16).compute(nir, red)
    expected_osavi = (0.8 - 0.2) / (0.8 + 0.2 + 0.16)
    assert np.isclose(osavi[0, 0], expected_osavi, atol=1e-4)

    msavi = MSAVIIndex().compute(nir, red)
    # (2*0.8 + 1 - sqrt((2*0.8+1)^2 - 8*(0.8-0.2))) / 2 = (2.6 - sqrt(6.76 - 4.8)) / 2 = (2.6 - 1.4) / 2 = 0.6
    assert np.isclose(msavi[0, 0], 0.6, atol=1e-5)


def test_zero_division_and_nan_tolerance():
    nir = np.array([[0.0, np.nan]], dtype=np.float32)
    red = np.array([[0.0, 0.5]], dtype=np.float32)

    ndvi = NDVIIndex().compute(nir, red)
    assert np.isnan(ndvi[0, 0])
    assert np.isnan(ndvi[0, 1])


def test_normalization_theoretical_strict_range():
    # -1 deve ir para 0.0; 0 deve ir para 0.5; 1 deve ir para 1.0
    arr = np.array([[-1.0, 0.0, 1.0, 2.0, -2.0, np.nan]], dtype=np.float32)
    norm = normalize_theoretical(arr, bounds=(-1.0, 1.0), clip=True)

    assert np.isclose(norm[0, 0], 0.0)
    assert np.isclose(norm[0, 1], 0.5)
    assert np.isclose(norm[0, 2], 1.0)
    assert np.isclose(norm[0, 3], 1.0)  # Clipped em 1.0
    assert np.isclose(norm[0, 4], 0.0)  # Clipped em 0.0
    assert np.isnan(norm[0, 5])


def test_ghost_pixels_injection():
    matrix = np.full((10, 10), 0.5, dtype=np.float32)
    display_matrix = apply_ghost_pixels(matrix)

    assert display_matrix[0, 0] == 0.0
    assert display_matrix[-1, -1] == 1.0
    # Matriz original não deve ser mutada
    assert matrix[0, 0] == 0.5
    assert matrix[-1, -1] == 0.5


def test_area_statistics():
    # Cria uma matriz 10x10 com 20 pixels em cada uma das 5 classes
    vals = [0.1, 0.3, 0.5, 0.7, 0.9]
    data = np.repeat(vals, 20).reshape((10, 10)).astype(np.float32)

    # Pixel 2m x 2m = 4m2 por pixel -> 100 pixels = 400m2 = 0.04 ha
    stats = compute_index_area_stats("TEST", data, transform=(2.0, 2.0))

    assert stats.total_valid_pixels == 100
    assert np.isclose(stats.total_area_ha, 0.04)
    assert len(stats.classes) == 5

    total_pct = sum(c.percentage for c in stats.classes)
    assert np.isclose(total_pct, 100.0)

    for c in stats.classes:
        assert c.pixel_count == 20
        assert np.isclose(c.area_m2, 80.0)
        assert np.isclose(c.percentage, 20.0)


def test_registry_extensibility():
    @register_index("CUSTOM_RATIO")
    class CustomRatioIndex:
        name = "CUSTOM_RATIO"
        full_name = "Custom Simple Ratio"
        def compute(self, nir, red, **kwargs):
            return (nir / (red + 1e-6)).astype(np.float32)
        def theoretical_bounds(self):
            return (0.0, 10.0)

    idx = get_registered_index("CUSTOM_RATIO")
    assert idx.name == "CUSTOM_RATIO"
    assert "CUSTOM_RATIO" in list_registered_indices()


def test_pipeline_execution_synthetic_raster():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        tif_input = tmp_path / "SM_PAN_CBERS_4A_WPM_20240502_195_137_L4.tif"
        out_comp = tmp_path / "comparativos"
        out_rast = tmp_path / "rasters"

        # Cria GeoTIFF sintético com 4 bandas (Shape: 20x20)
        transform = from_origin(408615.0, 7934674.0, 2.0, 2.0)
        profile = {
            "driver": "GTiff",
            "count": 4,
            "dtype": "int16",
            "width": 20,
            "height": 20,
            "crs": "EPSG:31984",
            "transform": transform,
        }

        with rasterio.open(tif_input, "w", **profile) as dst:
            dst.write(np.full((20, 20), 100, dtype=np.int16), 1)  # Blue
            dst.write(np.full((20, 20), 150, dtype=np.int16), 2)  # Green
            dst.write(np.full((20, 20), 200, dtype=np.int16), 3)  # Red
            dst.write(np.full((20, 20), 600, dtype=np.int16), 4)  # NIR

        pipeline = VegetationIndicesPipeline(
            red_band=3,
            nir_band=4,
            indices=["NDVI", "SAVI", "OSAVI", "MSAVI"],
            dpi=72,  # Rápido para testes
        )

        # 1. Com export_comparatives=False (padrão), não deve gerar comparativos
        comp_path_none, _ = pipeline.process_file(
            tif_path=tif_input,
            output_comparatives_dir=out_comp,
            output_rasters_dir=out_rast,
            export_rasters=False,
            export_comparatives=False,
        )
        assert comp_path_none is None

        # 2. Com export_comparatives=True, gera a figura comparativa
        comp_path, stats_list = pipeline.process_file(
            tif_path=tif_input,
            output_comparatives_dir=out_comp,
            output_rasters_dir=out_rast,
            export_rasters=True,
            export_comparatives=True,
        )

        assert comp_path is not None
        assert comp_path.exists()
        assert comp_path.with_suffix(".pdf").exists()
        assert len(stats_list) == 4  # NDVI, SAVI, OSAVI, MSAVI

        # Verifica rasters gerados
        cidade_folder = out_rast / "são_mateus"
        assert cidade_folder.exists()
        generated_tifs = list(cidade_folder.glob("*.tif"))
        assert len(generated_tifs) == 4


def test_indice_classes_processing():
    # Testa instâncias diretas de Indice (process_raw_bands_to_indice.py)
    red = np.array([[200, 0, -10]], dtype=np.float32)
    nir = np.array([[800, 0, 500]], dtype=np.float32)

    ndvi_calc = NDVI()
    res = ndvi_calc.processar(red, nir)
    assert np.isclose(res[0, 0], (800 - 200) / (800 + 200), atol=1e-4)
    assert res[0, 1] == Indice.NODATA_VALUE  # red <= 0 or nir <= 0
    assert res[0, 2] == Indice.NODATA_VALUE  # red <= 0

    savi_calc = SAVI(l_factor=0.5)
    res_savi = savi_calc.processar(red, nir)
    assert np.isclose(res_savi[0, 0], ((800 - 200) * 1.5) / (800 + 200 + 0.5), atol=1e-4)

    osavi_calc = OSAVI()
    res_osavi = osavi_calc.processar(red, nir)
    assert np.isclose(res_osavi[0, 0], (800 - 200) / (800 + 200 + 0.16), atol=1e-4)

    msavi_calc = MSAVI()
    res_msavi = msavi_calc.processar(red, nir)
    assert -1.0 <= res_msavi[0, 0] <= 1.0


def test_calculate_index_from_fused_raster_synthetic(tmp_path):
    # Cria raster sintético de 4 bandas (B3=Red, B4=NIR)
    fused_tif = tmp_path / "synthetic_fused.tif"
    out_ndvi_tif = tmp_path / "synthetic_NDVI.tif"

    profile = {
        "driver": "GTiff",
        "height": 10,
        "width": 10,
        "count": 4,
        "dtype": rasterio.int16,
        "crs": "EPSG:31984",
        "transform": from_origin(365000, 7818000, 2.0, 2.0),
    }

    with rasterio.open(fused_tif, "w", **profile) as dst:
        dst.write(np.full((10, 10), 100, dtype=np.int16), 1)  # Blue
        dst.write(np.full((10, 10), 150, dtype=np.int16), 2)  # Green
        dst.write(np.full((10, 10), 200, dtype=np.int16), 3)  # Red
        dst.write(np.full((10, 10), 800, dtype=np.int16), 4)  # NIR

    # 1. Sucesso com NDVI
    res_path = calculate_index_from_fused_raster(
        fused_tif=fused_tif,
        index_name="NDVI",
        output_tif=out_ndvi_tif,
        red_band=3,
        nir_band=4,
    )
    assert res_path.exists()

    with rasterio.open(res_path) as dst:
        assert dst.count == 1
        assert dst.crs.to_string() == "EPSG:31984"
        assert dst.nodata == -9999.0
        data = dst.read(1)
        expected_ndvi = (800 - 200) / (800 + 200)  # 0.6
        assert np.allclose(data, expected_ndvi, atol=1e-4)

    # 2. Erro se bandas insuficientes
    short_tif = tmp_path / "short_bands.tif"
    short_profile = profile.copy()
    short_profile["count"] = 2
    with rasterio.open(short_tif, "w", **short_profile) as dst:
        dst.write(np.zeros((10, 10), dtype=np.int16), 1)
        dst.write(np.zeros((10, 10), dtype=np.int16), 2)

    with pytest.raises(ValueError, match="possui apenas 2 bandas"):
        calculate_index_from_fused_raster(short_tif, "NDVI", tmp_path / "out.tif")

    # 3. Erro se índice inválido
    with pytest.raises(ValueError, match="não suportado"):
        calculate_index_from_fused_raster(fused_tif, "INVALID_IDX", tmp_path / "out.tif")


def test_calculate_index_from_real_cbers_raster(tmp_path):
    from src.config import DATA_DIR

    raster_dir = DATA_DIR / "colatina_saosilvano" / "raster"
    if not raster_dir.exists():
        pytest.skip("Diretório de raster de Colatina não encontrado.")

    real_fused_candidates = list(raster_dir.glob("*.tif"))
    if not real_fused_candidates:
        pytest.skip("Imagem real CBERS-4A não encontrada no diretório local de dados.")

    real_fused = real_fused_candidates[0]
    out_ndvi = tmp_path / "real_colatina_NDVI.tif"
    res_path = calculate_index_from_fused_raster(
        fused_tif=real_fused,
        index_name="NDVI",
        output_tif=out_ndvi,
        red_band=3,
        nir_band=4,
    )
    assert res_path.exists()
    with rasterio.open(res_path) as src:
        assert src.count == 1
        assert src.nodata == -9999.0
        data = src.read(1)
        valid = data[data != -9999.0]
        if valid.size > 0:
            assert np.all(valid >= -1.0)
            assert np.all(valid <= 1.0)

