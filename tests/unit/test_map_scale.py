"""
Testes unitários para o módulo de escala cartográfica global (map_scale.py).
"""

import tempfile
from pathlib import Path
import numpy as np
import pytest
import matplotlib.pyplot as plt
import geopandas as gpd
from shapely.geometry import Point

from src.visualization.map_scale import (
    ScaleMode,
    EnvironmentalMapScale,
    EnvironmentalMap,
    MapCollection,
)


def test_global_scale_calculation_across_multiple_maps():
    """
    Testa o cálculo do mínimo e máximo globais com os 4 mapas do exemplo do usuário:
    Mapa 1: 12.4 a 87.2
    Mapa 2: 25.1 a 91.8
    Mapa 3: 7.3 a 73.5
    Mapa 4: 18.9 a 96.2
    GLOBAL_MIN esperado: 7.3, GLOBAL_MAX esperado: 96.2
    """
    map1 = np.array([12.4, 50.0, 87.2])
    map2 = np.array([25.1, 60.0, 91.8])
    map3 = np.array([7.3, 40.0, 73.5])
    map4 = np.array([18.9, 50.0, 96.2])

    scale = EnvironmentalMapScale(cmap="viridis", mode=ScaleMode.GLOBAL)
    scale.add_map(name="Colatina", data=map1)
    scale.add_map(name="Linhares", data=map2)
    scale.add_map(name="São Mateus", data=map3)
    scale.add_map(name="Vitória", data=map4)

    g_min, g_max = scale.calculate_scale()

    assert pytest.approx(g_min, 0.01) == 7.3
    assert pytest.approx(g_max, 0.01) == 96.2
    assert scale.global_min is not None and pytest.approx(scale.global_min, 0.01) == 7.3
    assert scale.global_max is not None and pytest.approx(scale.global_max, 0.01) == 96.2


def test_same_pixel_value_gets_exact_same_color():
    """
    Verifica que um pixel com valor 50 no Mapa A e 50 no Mapa B
    recebe exatamente o mesmo valor normalizado e a mesma cor RGBA.
    """
    map_a = np.array([[10.0, 50.0], [90.0, 30.0]])
    map_b = np.array([[40.0, 50.0], [70.0, 85.0]])

    scale = EnvironmentalMapScale(cmap="viridis", mode="global")
    scale.add_data(map_a, name="Mapa A")
    scale.add_data(map_b, name="Mapa B")
    scale.build()

    color_a_50 = scale.color(50.0)
    color_b_50 = scale.color(50.0)

    # Cores RGBA idênticas
    np.testing.assert_array_almost_equal(color_a_50, color_b_50)

    # Valor normalizado idêntico
    norm_val = scale.normalize(50.0)
    expected_norm = (50.0 - 10.0) / (90.0 - 10.0)
    assert pytest.approx(norm_val, 0.001) == expected_norm


def test_fixed_mode_scale():
    """Testa o modo de escala 'fixed' com limites predefinidos (ex: 0 a 100)."""
    scale = EnvironmentalMapScale(mode="fixed", vmin=0.0, vmax=100.0)
    scale.add_data(np.array([20.0, 45.0, 80.0]))

    assert scale.global_min == 0.0
    assert scale.global_max == 100.0
    assert pytest.approx(scale.normalize(50.0), 0.001) == 0.5


def test_percentile_mode_removes_outliers():
    """Testa o modo de escala 'percentile' para ignorar valores anômalos extremos."""
    # Dados com valores entre 10 e 90, mais anomalias em -9999 e 99999
    base_data = np.linspace(10, 90, 100)
    outliers = np.array([-9999.0, 99999.0])
    full_data = np.concatenate([base_data, outliers])

    scale = EnvironmentalMapScale(mode=ScaleMode.PERCENTILE, percentile_range=(2.0, 98.0))
    scale.add_data(full_data)
    scale.build()

    assert scale.global_min > 0.0
    assert scale.global_max < 100.0


def test_colorbar_generation_with_brazilian_formatting():
    """Testa a geração de Colorbar com formato numérico brasileiro (vírgula)."""
    fig, ax = plt.subplots()
    ax.imshow(np.random.rand(10, 10))

    scale = EnvironmentalMapScale(cmap="viridis", mode="fixed", vmin=7.32, vmax=96.18)
    cbar = scale.add_colorbar(
        ax_or_fig=fig,
        ax=ax,
        label="Índice de Potencial Ambiental",
        decimals=2,
        format_pt_br=True,
        num_ticks=5,
    )

    assert cbar is not None
    ticks = cbar.get_ticks()
    assert len(ticks) == 5
    assert pytest.approx(ticks[0], 0.01) == 7.32
    assert pytest.approx(ticks[-1], 0.01) == 96.18

    plt.close(fig)


def test_environmental_map_entity_and_plot():
    """Testa a classe EnvironmentalMap e renderização integrada."""
    scale = EnvironmentalMapScale(cmap="viridis", mode="global")
    data = np.array([[10, 20], [30, 40]], dtype=float)

    env_map = EnvironmentalMap(
        name="sao_mateus",
        data=data,
        scale=scale,
        title="Bairro Litorâneo — São Mateus",
    )

    assert env_map.local_min == 10.0
    assert env_map.local_max == 40.0

    fig, ax = plt.subplots()
    im = env_map.plot(ax=ax)
    assert im is not None
    plt.close(fig)


def test_map_collection_and_grid_export():
    """Testa MapCollection, orquestração de múltiplos mapas e exportação de grid comparativo."""
    collection = MapCollection(name="Cidades Metropolitanas ES", cmap="viridis", mode=ScaleMode.GLOBAL)

    m1 = np.random.uniform(10, 50, size=(10, 10))
    m2 = np.random.uniform(30, 90, size=(10, 10))
    m3 = np.random.uniform(5, 70, size=(10, 10))
    m4 = np.random.uniform(20, 100, size=(10, 10))

    collection.add_map("colatina", m1, title="São Silvano — Colatina")
    collection.add_map("linhares", m2, title="Shell — Linhares")
    collection.add_map("sao_mateus", m3, title="Litorâneo — São Mateus")
    collection.add_map("vitoria", m4, title="Ilha do Frade — Vitória")

    scale = collection.build_scale()
    assert scale.global_min is not None and scale.global_min <= 10.0
    assert scale.global_max is not None and scale.global_max >= 90.0

    with tempfile.TemporaryDirectory() as tmpdir:
        out_png = Path(tmpdir) / "grid_comparativo.png"
        fig, axes, cbar = collection.plot_grid(
            ncols=2,
            cbar_label="Índice de Potencial de Arborização",
            output_path=out_png,
        )

        assert out_png.exists()
        assert out_png.stat().st_size > 0
        assert cbar is not None
        plt.close(fig)


def test_geodataframe_and_masked_array_support():
    """Testa suporte a GeoDataFrames com colunas numéricas e Masked Arrays com NoData."""
    # GeoDataFrame
    gdf = gpd.GeoDataFrame(
        {"me_p": [15.0, 35.0, 75.0, 95.0], "nome": ["A", "B", "C", "D"]},
        geometry=[Point(0, 0), Point(1, 1), Point(2, 2), Point(3, 3)],
    )

    # Masked Array com NoData
    raw_arr = np.array([[-9999.0, 20.0], [50.0, 80.0]])
    masked_arr = np.ma.masked_equal(raw_arr, -9999.0)

    scale = EnvironmentalMapScale(mode="global")
    scale.add_data(gdf, name="vetores_mep", column="me_p")
    scale.add_data(masked_arr, name="raster_nodata")
    scale.build()

    # Mínimo deve ser 15.0 (ignora -9999), Máximo 95.0
    assert scale.global_min == 15.0
    assert scale.global_max == 95.0


def test_map_scale_sampling_reproducibility():
    """Verifica que a amostragem em ScaleMode.PERCENTILE é 100% determinística graças a RANDOM_SEED."""
    # Vetor grande com 600_000 elementos
    large_data = np.linspace(0.0, 100.0, 600_000, dtype=np.float32)

    scale1 = EnvironmentalMapScale(mode=ScaleMode.PERCENTILE)
    scale1.add_map("mapa_a", large_data)

    scale2 = EnvironmentalMapScale(mode=ScaleMode.PERCENTILE)
    scale2.add_map("mapa_a", large_data)

    assert len(scale1._raw_samples) == 1
    assert len(scale2._raw_samples) == 1
    assert len(scale1._raw_samples[0]) == 200_000
    # Amostras devem ser estritamente idênticas
    assert np.array_equal(scale1._raw_samples[0], scale2._raw_samples[0])

