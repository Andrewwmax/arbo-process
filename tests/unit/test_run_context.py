"""
Testes unitários para RunContext e isolamento de execução (Item 3.04 / M6).
"""

from dataclasses import FrozenInstanceError
from pathlib import Path
import geopandas as gpd
from shapely.geometry import Point
import pytest

from src.context import RunContext
from src.config import (
    DEFAULT_CRS,
    OUTPUT_DIR,
    get_output_dir,
    set_run_output_context,
    get_current_run_output_dir,
)
from src.logs.the_logger import get_app_logger


def test_run_context_creation_and_properties(tmp_path: Path):
    """Testa criação e propriedades básicas do RunContext."""
    run_dir = tmp_path / "20261028_120000_saomateus_litoraneo"
    ctx = RunContext(
        run_output_dir=run_dir,
        municipio_slug="saomateus_litoraneo",
        spectral_index="SAVI",
        timestamp="20261028_120000",
    )

    assert ctx.run_output_dir == run_dir
    assert ctx.municipio_slug == "saomateus_litoraneo"
    assert ctx.spectral_index == "SAVI"
    assert ctx.timestamp == "20261028_120000"
    assert ctx.store.base_dir == run_dir
    assert ctx.log_file is not None

    stage2_dir = ctx.get_stage_dir("vagos")
    assert stage2_dir == run_dir / "01_Pixels_Vagos"

    art_path = ctx.get_artifact_path("vagos")
    assert art_path.name == "pixels_vagos_saomateus_litoraneo_savi.gpkg"


def test_run_context_is_immutable(tmp_path: Path):
    """Garante que RunContext é congelado (imutável)."""
    ctx = RunContext(
        run_output_dir=tmp_path,
        municipio_slug="colatina_saosilvano",
    )

    with pytest.raises(FrozenInstanceError):
        ctx.municipio_slug = "outro_municipio"  # type: ignore[misc]


def test_run_context_save_and_load_gdf(tmp_path: Path):
    """Testa ciclo de vida de persistência e leitura pelo RunContext."""
    run_dir = tmp_path / "run_test"
    ctx = RunContext(
        run_output_dir=run_dir,
        municipio_slug="linhares_shell",
        spectral_index="NDVI",
    )

    gdf = gpd.GeoDataFrame(
        {"id": [1], "me_p": [85.0]},
        geometry=[Point(300000, 7800000)],
        crs=DEFAULT_CRS,
    )

    saved_path = ctx.save_gdf(gdf, stage="metrica")
    assert saved_path.exists()
    assert saved_path == run_dir / "02_Metrica_Espacial" / "metrica_espacial_linhares_shell_ndvi.gpkg"

    loaded = ctx.load_gdf(stage="metrica")
    assert len(loaded) == 1
    assert loaded["me_p"].iloc[0] == 85.0


def test_try_finally_resets_run_output_context(tmp_path: Path):
    """
    Verifica que set_run_output_context(None) é executado no bloco finally
    mesmo quando ocorre uma exceção durante o fluxo.
    """
    run_dir = tmp_path / "run_failing"
    set_run_output_context(run_dir)
    assert get_current_run_output_dir() == run_dir

    try:
        raise ValueError("Simulação de falha no pipeline")
    except ValueError:
        pass
    finally:
        set_run_output_context(None)

    assert get_current_run_output_dir() is None
    assert get_output_dir("01_Pixels_Vagos") == OUTPUT_DIR / "01_Pixels_Vagos"


def test_logger_resolves_configured_log_file(monkeypatch, tmp_path: Path):
    """Testa que get_app_logger respeita log_file configurado."""
    custom_log = tmp_path / "custom_test.log"
    monkeypatch.setenv("ARBO_LOG_FILE", str(custom_log))

    logger = get_app_logger(name="test_logger_unique")
    logger.info("Teste de escrita no log configurado")

    assert custom_log.exists()
