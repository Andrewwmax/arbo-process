import tempfile
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin

from src.utils import find_base_multispectral_raster
from src.preprocessing.candidate_mask import preprocess_and_normalize_spectral_raster
from main import resolve_municipality_data_paths


def test_find_base_multispectral_raster_filtering():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        # Criar arquivos derivados que devem ser ignorados
        (tmp_path / "SM_PAN_CBERS_4A_WPM_20260207_195_136_L4_NDVI.tif").touch()
        (tmp_path / "SM_PAN_CBERS_4A_WPM_20260207_195_136_L4_SAVI.tif").touch()
        (tmp_path / "SM_PAN_CBERS_4A_WPM_20260207_195_136_L4_NORMALIZADO.tif").touch()
        (tmp_path / "SM_PAN_CBERS_4A_WPM_20260207_195_136_L4.tif.aux.xml").touch()
        
        # Criar cenas brutas multitemporais
        old_scene = tmp_path / "SM_PAN_CBERS_4A_WPM_20240502_195_137_L4.tif"
        new_scene = tmp_path / "SM_PAN_CBERS_4A_WPM_20260207_195_136_L4.tif"
        old_scene.touch()
        new_scene.touch()
        
        # Outra cidade no mesmo diretório
        (tmp_path / "COL_PAN_CBERS_4A_WPM_20260207_195_138_L4.tif").touch()

        # Deve encontrar a cena mais recente de São Mateus sem sufixo
        selected = find_base_multispectral_raster(tmp_path, "saomateus")
        assert selected is not None
        assert selected.name == new_scene.name

        # Para Colatina
        selected_col = find_base_multispectral_raster(tmp_path, "colatina")
        assert selected_col is not None
        assert selected_col.name == "COL_PAN_CBERS_4A_WPM_20260207_195_138_L4.tif"


def test_preprocess_and_normalize_spectral_raster_synthetic():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        raw_tif = tmp_path / "SM_PAN_CBERS_4A_TEST_L4.tif"
        out_dir = tmp_path / "outputs"

        # Criar imagem multiespectral sintética de 4 bandas (10x10)
        # Banda 1: Blue, Banda 2: Green, Banda 3: Red, Banda 4: NIR
        transform = from_origin(365000, 7920000, 2.0, 2.0)
        profile = {
            "driver": "GTiff",
            "height": 10,
            "width": 10,
            "count": 4,
            "dtype": "uint16",
            "crs": "EPSG:31984",
            "transform": transform,
            "nodata": 0,
        }

        # Simular vegetação: NIR alto (1500), Red baixo (300)
        b1 = np.full((10, 10), 200, dtype=np.uint16)
        b2 = np.full((10, 10), 300, dtype=np.uint16)
        b3 = np.full((10, 10), 300, dtype=np.uint16)
        b4 = np.full((10, 10), 1500, dtype=np.uint16)

        with rasterio.open(raw_tif, "w", **profile) as dst:
            dst.write(b1, 1)
            dst.write(b2, 2)
            dst.write(b3, 3)
            dst.write(b4, 4)

        # Testar pré-processamento para SAVI
        norm_path = preprocess_and_normalize_spectral_raster(
            input_tif_path=raw_tif,
            output_dir=out_dir,
            municipio_slug="saomateus",
            spectral_index="SAVI",
            red_band=3,
            nir_band=4,
            overwrite=True,
        )

        assert norm_path.exists()
        assert "SAVI_NORMALIZADO" in norm_path.name

        with rasterio.open(norm_path) as res:
            assert res.count == 1
            arr = res.read(1)
            # Como é vegetação alta, o índice normalizado deve ser positivo e <= 1.0
            valid = arr[~np.isnan(arr) & (arr != -9999.0)]
            assert len(valid) > 0
            assert np.all(valid >= 0.0)
            assert np.all(valid <= 1.0)


def test_resolve_municipality_data_paths_uses_location_folder_by_default():
    import pytest
    from src.config import DATA_DIR
    sm_dir = DATA_DIR / "saomateus_litoraneo"
    if not sm_dir.exists():
        pytest.skip(f"Diretório de dados reais de São Mateus não encontrado: {sm_dir}")
    paths = resolve_municipality_data_paths(DATA_DIR, "saomateus")

    assert paths["raster_tif"] is not None
    assert "saomateus_litoraneo" in str(paths["raster_tif"])
    assert paths["raster_tif"].name.startswith("SM_PAN_CBERS_4A_WPM_")
    assert paths["raster_tif"].name.endswith(".tif")

