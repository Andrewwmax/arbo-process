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
