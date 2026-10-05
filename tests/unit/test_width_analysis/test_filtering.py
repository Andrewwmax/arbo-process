import pytest
from shapely.geometry import Point, LineString
from src.width_analysis.measurement import WidthMeasurement
from src.width_analysis.filtering import filter_width_measurements


def _make_meas(dist: float, width: float) -> WidthMeasurement:
    """Função auxiliar para construir instâncias de WidthMeasurement de teste."""
    pt = Point(dist, 0.0)
    line = LineString([(dist, -width / 2.0), (dist, width / 2.0)]) if width > 0 else LineString()
    return WidthMeasurement(
        point=pt,
        distance_along_axis=dist,
        width=width,
        cross_section=line,
        tangent=(1.0, 0.0),
        normal=(0.0, 1.0),
    )


def test_filter_empty_measurements():
    """Garante comportamento gracioso com lista vazia."""
    clean, removed = filter_width_measurements([])
    assert clean == []
    assert removed == []


def test_filter_hard_max_cutoff():
    """Garante que medições absurdas que ultrapassam o teto físico urbano (> 6.0m) sejam descartadas."""
    measurements = [
        _make_meas(0.0, 2.0),
        _make_meas(2.0, 2.2),
        _make_meas(4.0, 51.94),  # Aberração típica de esquina longitudinal
        _make_meas(6.0, 2.1),
        _make_meas(8.0, 2.0),
    ]

    clean, removed = filter_width_measurements(measurements, max_width=6.0)

    assert len(clean) == 4
    assert len(removed) == 1
    assert removed[0].width == 51.94
    assert all(m.width <= 6.0 for m in clean)


def test_filter_min_width_zero():
    """Garante descarte de medições nulas ou negativas (largura <= 0)."""
    measurements = [
        _make_meas(0.0, 2.0),
        _make_meas(2.0, 0.0),  # Interseção nula/falha
        _make_meas(4.0, 2.1),
    ]

    clean, removed = filter_width_measurements(measurements, min_width=0.0)

    assert len(clean) == 2
    assert len(removed) == 1
    assert removed[0].width == 0.0


def test_filter_corner_spike_detection():
    """Garante que desvios angulares em curvas/esquinas sejam identificados pela disparidade local."""
    # Calçada de 1.2m que na quina sofre desvio e mede 3.8m (< 6.0m mas > 2x mediana local)
    measurements = [
        _make_meas(0.0, 1.20),
        _make_meas(2.0, 1.22),
        _make_meas(4.0, 3.80),  # Spike de esquina
        _make_meas(6.0, 1.25),
        _make_meas(8.0, 1.20),
    ]

    clean, removed = filter_width_measurements(
        measurements,
        max_width=6.0,
        spike_ratio=2.0,
        spike_diff=1.5,
        window_distance=6.0,
    )

    assert len(clean) == 4
    assert len(removed) == 1
    assert removed[0].width == 3.80
    assert clean[2].width == 1.25


def test_filter_preserves_gradual_widening():
    """Garante que alargamentos graduais legítimos de calçada (ex: 1.5m para 2.5m) NÃO sejam descartados."""
    measurements = [
        _make_meas(0.0, 1.50),
        _make_meas(2.0, 1.70),
        _make_meas(4.0, 1.90),
        _make_meas(6.0, 2.20),
        _make_meas(8.0, 2.50),
    ]

    clean, removed = filter_width_measurements(
        measurements,
        max_width=6.0,
        spike_ratio=2.0,
        spike_diff=1.5,
    )

    assert len(clean) == 5
    assert len(removed) == 0
