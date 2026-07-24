import pytest
from src.metrics.spatial_metric import calculate_spatial_metric_value


def test_collision_zeros_score():
    score_post_collision = calculate_spatial_metric_value(
        l_c=3.0, d_p=6.0, d_re=4.0, collisions=[0, 1, 1]
    )
    assert score_post_collision == 0.0

    score_powerline_collision = calculate_spatial_metric_value(
        l_c=3.0, d_p=6.0, d_re=4.0, collisions=[1, 0, 1]
    )
    assert score_powerline_collision == 0.0

    score_pipe_collision = calculate_spatial_metric_value(
        l_c=3.0, d_p=6.0, d_re=4.0, collisions=[1, 1, 0]
    )
    assert score_pipe_collision == 0.0
