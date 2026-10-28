import pytest
from src.metrics.spatial_metric import (
    normalize_linear,
    calculate_spatial_metric_value,
)
from src.config import (
    LIMIAR_MIN_CALCADA,
    LIMIAR_IDEAL_CALCADA,
)


def test_normalize_linear():
    assert normalize_linear(1.0, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA) == 0.0
    assert normalize_linear(1.5, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA) == 0.0

    assert normalize_linear(2.5, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA) == 1.0
    assert normalize_linear(4.0, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA) == 1.0

    assert pytest.approx(normalize_linear(2.0, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA), abs=1e-4) == 0.5


def test_spatial_metric_ideal_score():
    score = calculate_spatial_metric_value(
        l_c=3.0,
        d_p=6.0,
        d_re=4.0,
        collisions=[1, 1, 1],
    )
    assert pytest.approx(score, abs=1e-2) == 100.0


def test_spatial_metric_intermediate_score():
    score = calculate_spatial_metric_value(
        l_c=2.0,
        d_p=3.25,
        d_re=2.25,
        collisions=[1, 1, 1],
    )
    assert pytest.approx(score, abs=1e-2) == 50.0


def test_spatial_metric_narrow_sidewalk_returns_zero():
    score = calculate_spatial_metric_value(
        l_c=1.2,
        d_p=6.0,
        d_re=4.0,
        collisions=[1, 1, 1],
    )
    assert score == 0.0
