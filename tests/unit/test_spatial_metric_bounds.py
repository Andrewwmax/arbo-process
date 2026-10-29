import pytest
import numpy as np
from src.metrics.spatial_metric import (
    normalize_linear,
    normalize_linear_vectorized,
    calculate_spatial_metric_value,
    calculate_spatial_metric_optimized,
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


def test_normalize_linear_vectorized():
    vals = np.array([1.0, 1.5, 2.0, 2.5, 4.0])
    norm = normalize_linear_vectorized(vals, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA)
    expected = np.array([0.0, 0.0, 0.5, 1.0, 1.0])
    assert np.allclose(norm, expected, atol=1e-4)


def test_spatial_metric_optimized_vectorized():
    l_c = np.array([3.0, 2.0, 1.2])
    d_p = np.array([6.0, 3.25, 6.0])
    d_re = np.array([4.0, 2.25, 4.0])

    scores = calculate_spatial_metric_optimized(l_c, d_p, d_re)
    expected = np.array([100.0, 50.0, 0.0])
    assert np.allclose(scores, expected, atol=1e-2)

    # Com colisões (matriz 2D)
    collisions = np.array([[1, 1, 1], [0, 1, 1], [1, 1, 1]])
    scores_col = calculate_spatial_metric_optimized(l_c, d_p, d_re, collisions=collisions)
    assert scores_col[0] == 100.0
    assert scores_col[1] == 0.0  # colisão zerou
    assert scores_col[2] == 0.0  # calçada estreita zerou


def test_normalize_linear_sentinels_nan_inf():
    # NaN vira 0.0
    assert normalize_linear(np.nan, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA) == 0.0
    # inf e sentinela grande viram 1.0
    assert normalize_linear(np.inf, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA) == 1.0
    assert normalize_linear(9999.0, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA) == 1.0
    # -inf vira 0.0
    assert normalize_linear(-np.inf, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA) == 0.0


def test_normalize_linear_vectorized_sentinels_nan_inf():
    vals = np.array([np.nan, np.inf, -np.inf, 9999.0, 1.5, 2.5])
    norm = normalize_linear_vectorized(vals, LIMIAR_MIN_CALCADA, LIMIAR_IDEAL_CALCADA)
    expected = np.array([0.0, 1.0, 0.0, 1.0, 0.0, 1.0])
    assert np.allclose(norm, expected, atol=1e-4)


def test_spatial_metric_nan_sidewalk_returns_zero():
    score = calculate_spatial_metric_value(
        l_c=np.nan,
        d_p=6.0,
        d_re=4.0,
        collisions=[1, 1, 1],
    )
    assert score == 0.0

    scores = calculate_spatial_metric_optimized(
        l_c=[np.nan, 3.0],
        d_p=[6.0, 6.0],
        d_re=[4.0, 4.0],
    )
    assert scores[0] == 0.0
    assert scores[1] == 100.0


def test_spatial_metric_inf_distance():
    score = calculate_spatial_metric_value(
        l_c=2.5,
        d_p=np.inf,
        d_re=np.inf,
        collisions=[1, 1, 1],
    )
    assert pytest.approx(score, abs=1e-2) == 100.0

    scores = calculate_spatial_metric_optimized(
        l_c=[2.5],
        d_p=[np.inf],
        d_re=[np.inf],
    )
    assert scores[0] == 100.0

