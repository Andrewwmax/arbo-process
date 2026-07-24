import pytest
from shapely.geometry import LineString, Point
from src.width_analysis.sampling import (
    sample_centerline,
    compute_tangent,
    compute_normal,
)


def test_sample_centerline():
    """Garante a amostragem de pontos em intervalos regulares ao longo da linha."""
    line = LineString([(0, 0), (10, 0)])
    samples = sample_centerline(line, step=2.0)
    
    # 0, 2, 4, 6, 8, 10 -> 6 pontos
    assert len(samples) == 6
    assert samples[0] == Point(0, 0)
    assert samples[1] == Point(2, 0)
    assert samples[-1] == Point(10, 0)


def test_compute_tangent_and_normal_horizontal():
    """Testa tangente e normal para uma linha horizontal orientada a Leste (+X)."""
    line = LineString([(0, 0), (10, 0)])
    dx, dy = compute_tangent(line, distance=5.0, window=0.5)
    
    # Tangente deve ser aproximadamente (1.0, 0.0)
    assert pytest.approx(dx, abs=1e-3) == 1.0
    assert pytest.approx(dy, abs=1e-3) == 0.0

    nx, ny = compute_normal((dx, dy))
    # Normal (-dy, dx) -> (0.0, 1.0)
    assert pytest.approx(nx, abs=1e-3) == 0.0
    assert pytest.approx(ny, abs=1e-3) == 1.0
