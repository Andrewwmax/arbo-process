import pytest
from src.config import (
    WEIGHT_SIDEWALK_WIDTH,
    WEIGHT_POST_DISTANCE,
    WEIGHT_POWERLINE_DIST,
    LIMIAR_MIN_CALCADA,
    LIMIAR_IDEAL_CALCADA,
    LIMIAR_MIN_POSTE,
    LIMIAR_IDEAL_POSTE,
    LIMIAR_MIN_FIACAO,
    LIMIAR_IDEAL_FIACAO,
    BUFFER_POSTE_M,
    BUFFER_FIACAO_M,
    BUFFER_TUBULACAO_M,
    BUFFER_BUEIRO_M,
    DEFAULT_CRS,
    validate_weights,
)


def test_weights_sum_to_one():
    total_weight = WEIGHT_SIDEWALK_WIDTH + WEIGHT_POST_DISTANCE + WEIGHT_POWERLINE_DIST
    assert pytest.approx(total_weight, abs=1e-6) == 1.0
    assert validate_weights() is True


def test_thresholds_values():
    assert LIMIAR_MIN_CALCADA == 1.5
    assert LIMIAR_IDEAL_CALCADA == 2.5
    assert LIMIAR_MIN_POSTE == 1.5
    assert LIMIAR_IDEAL_POSTE == 5.0
    assert LIMIAR_MIN_FIACAO == 1.5
    assert LIMIAR_IDEAL_FIACAO == 3.0


def test_buffer_radii():
    assert BUFFER_POSTE_M == 1.5
    assert BUFFER_FIACAO_M == 1.5
    assert BUFFER_TUBULACAO_M == 1.0
    assert BUFFER_BUEIRO_M == 5.0


def test_default_crs():
    assert DEFAULT_CRS == "EPSG:31984"


def test_run_output_context_isolation(tmp_path):
    from src.config import (
        OUTPUT_DIR,
        get_output_dir,
        set_run_output_context,
        get_current_run_output_dir,
    )

    # 1. Sem contexto ativo: usa OUTPUT_DIR padrão
    set_run_output_context(None)
    assert get_current_run_output_dir() is None
    default_dir = get_output_dir("01_Pixels_Vagos")
    assert default_dir == OUTPUT_DIR / "01_Pixels_Vagos"

    # 2. Com contexto ativo (ex: datetime_location): usa pasta isolada
    custom_run = tmp_path / "20261002_190000_colatina_saosilvano"
    set_run_output_context(custom_run)
    assert get_current_run_output_dir() == custom_run

    isolated_dir = get_output_dir("01_Pixels_Vagos")
    assert isolated_dir == custom_run / "01_Pixels_Vagos"
    assert isolated_dir.exists()

    # 3. Reseta contexto
    set_run_output_context(None)
    assert get_current_run_output_dir() is None
    assert get_output_dir("01_Pixels_Vagos") == OUTPUT_DIR / "01_Pixels_Vagos"
