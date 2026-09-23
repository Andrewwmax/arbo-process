"""
Módulo de renderização do painel comparativo multitemporal e gráfico de distribuição de áreas.

Gera para cada imagem/data:
1. Painel multi-mapa contendo todos os índices calculados (NDVI, SAVI, OSAVI, MSAVI) com:
   - Injeção de Ghost Pixels (0, 0) = 0.0 e (-1, -1) = 1.0.
   - Escala calibrada RdYlGn em 5 classes temáticas.
2. Gráfico de área comparativo com barras coloridas nas 5 cores exatas do RdYlGn,
   quantificando a distribuição de área (ha e %) por índice.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.patches import Patch
import numpy as np

from src.indices.base import IndexResult
from src.indices.statistics import IndexAreaStats
from src.indices.visualizer import (
    CLASS_LABELS,
    CLASS_SHORT_LABELS,
    apply_ghost_pixels,
    get_class_hex_colors,
    get_rdylgn_5_colormap,
)


def render_comparative_figure(
    results: Sequence[IndexResult],
    stats: Sequence[IndexAreaStats],
    city_name: str,
    date_str: str,
    output_path: Path | str,
    dpi: int = 300,
    export_pdf: bool = True,
) -> Path:
    """
    Renderiza e salva o painel comparativo unificado com todos os índices e o gráfico de área.

    Args:
        results: Lista de IndexResult com as matrizes normalizadas dos índices.
        stats: Lista de IndexAreaStats calculados para cada índice.
        city_name: Nome do município (ex: 'São Mateus', 'Colatina').
        date_str: Data da imagem (ex: '2024-05-02').
        output_path: Caminho de salvamento da imagem PNG.
        dpi: Resolução gráfica (padrão 300 DPI).
        export_pdf: Se True, também exporta versão vetorial PDF.

    Returns:
        Path do arquivo PNG gerado.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    n_indices = len(results)
    if n_indices == 0:
        raise ValueError("Nenhum resultado de índice fornecido para renderização.")

    cmap, norm = get_rdylgn_5_colormap()
    hex_colors = get_class_hex_colors()

    # Dimensões dinâmicas baseadas no aspect ratio real da cena
    sample_arr = results[0].normalized_array
    H, W = sample_arr.shape
    R = H / W

    if R >= 1.0:  # Retrato ou quadrada (São Mateus, Linhares, Colatina)
        map_w = 5.4
        map_h = map_w * R
        chart_h = 3.8
    else:  # Paisagem (Vitória)
        map_w = 6.8
        map_h = map_w * R
        chart_h = 3.8

    if n_indices == 1:
        ncols = 1
        nrows = 2
        height_ratios = [map_h, chart_h]
        width_ratios = [map_w]
        fig_w = map_w + 3.0
        fig_h = map_h + chart_h + 2.5
        chart_grid_pos = (1, 0)
    elif n_indices == 2:
        ncols = 2
        nrows = 2
        height_ratios = [map_h, chart_h]
        width_ratios = [map_w, map_w]
        fig_w = 2 * map_w + 2.0
        fig_h = map_h + chart_h + 2.5
        chart_grid_pos = (1, slice(None))
    else:
        ncols = 2
        nrows = 3
        height_ratios = [map_h, map_h, chart_h]
        width_ratios = [map_w, map_w]
        fig_w = 2 * map_w + 2.0
        fig_h = 2 * map_h + chart_h + 3.0
        chart_grid_pos = (2, slice(None))

    fig = plt.figure(figsize=(fig_w, fig_h), dpi=dpi)

    gs = gridspec.GridSpec(
        nrows=nrows,
        ncols=ncols,
        height_ratios=height_ratios,
        width_ratios=width_ratios,
        wspace=0.10,
        hspace=0.22,
        left=0.08,
        right=0.92,
        top=0.91,
        bottom=0.045,
    )

    # 1. Plotar Mapas com Ghost Pixels (bem grandes e com proporção idêntica)
    for idx, (res, stat) in enumerate(zip(results, stats)):
        r_idx = idx // ncols
        c_idx = idx % ncols
        ax = fig.add_subplot(gs[r_idx, c_idx])

        plot_matrix = apply_ghost_pixels(res.normalized_array)

        im = ax.imshow(
            plot_matrix,
            cmap=cmap,
            norm=norm,
            interpolation="nearest",
        )

        veg_area = sum(c.area_ha for c in stat.classes[2:])
        ax.set_title(
            f"{res.name} — {res.full_name}\n(Área Vegetada > 0.4: {veg_area:.2f} ha)",
            fontsize=10.5,
            fontweight="bold",
            pad=6,
        )
        ax.set_xticks([])
        ax.set_yticks([])

        # Marca sutil dos cantos para transparência metodológica dos ghost pixels
        ax.text(
            0.02, 0.97, "Ghost Min [0,0]=0.0",
            transform=ax.transAxes,
            fontsize=7.5,
            color="#263238",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#cfd8dc", alpha=0.85),
        )
        ax.text(
            0.98, 0.03, "Ghost Max [n,n]=1.0",
            transform=ax.transAxes,
            fontsize=7.5,
            color="#263238",
            ha="right",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#cfd8dc", alpha=0.85),
        )

    # 2. Plotar Gráfico Comparativo de Área por Classe
    if isinstance(chart_grid_pos[1], slice):
        ax_chart = fig.add_subplot(gs[chart_grid_pos[0], :])
    else:
        ax_chart = fig.add_subplot(gs[chart_grid_pos[0], chart_grid_pos[1]])
    
    index_names = [r.name for r in results]
    x_indices = np.arange(len(index_names))
    n_classes = 5
    bar_width = 0.15
    offset_base = -(n_classes - 1) / 2.0 * bar_width

    for c_idx in range(n_classes):
        offsets = x_indices + offset_base + (c_idx * bar_width)
        areas_ha = [s.classes[c_idx].area_ha for s in stats]
        percentages = [s.classes[c_idx].percentage for s in stats]

        bars = ax_chart.bar(
            offsets,
            areas_ha,
            width=bar_width,
            color=hex_colors[c_idx],
            edgecolor="#37474f",
            linewidth=0.8,
            label=CLASS_LABELS[c_idx],
        )

        for bar, pct in zip(bars, percentages):
            height = bar.get_height()
            if height > 0:
                ax_chart.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    height + 0.3,
                    f"{pct:.1f}%",
                    ha="center",
                    va="bottom",
                    fontsize=8,
                    fontweight="bold",
                )

    ax_chart.set_xticks(x_indices)
    ax_chart.set_xticklabels(index_names, fontsize=11, fontweight="bold")
    ax_chart.set_ylabel("Área Superficial (ha)", fontsize=10, fontweight="bold")
    ax_chart.set_title(
        "Distribuição Quantitativa da Cobertura de Área por Classe de Cor (RdYlGn)",
        fontsize=11.5,
        fontweight="bold",
        pad=8,
    )
    ax_chart.grid(axis="y", linestyle="--", alpha=0.5)
    
    max_val = max(max(s.classes[c].area_ha for c in range(n_classes)) for s in stats)
    ax_chart.set_ylim(0, max_val * 1.32)

    ax_chart.legend(
        title="Classes de Vigor Vegetativo (Normalização [0, 1])",
        title_fontsize=9.5,
        fontsize=8.5,
        loc="upper right",
        framealpha=0.95,
        edgecolor="#b0bec5",
    )

    # Título Geral e Rodapé ABNT
    fig.suptitle(
        f"Comparativo Multiespectral de Índices de Vegetação — {city_name} (Data: {date_str})\n"
        f"Satélite CBERS-4A / WPM Pansharpened (Resolução: 2,0 m) — Escala Discreta RdYlGn com Calibração Absoluta",
        fontsize=13.5,
        fontweight="bold",
        y=0.965,
    )

    plt.figtext(
        0.5,
        0.012,
        "Projeção Cartográfica: SIRGAS 2000 / UTM Zona 24S (EPSG:31984) | Normalização Física: (Índice + 1) / 2 | Ghost Pixels de Controle: [0,0]=0 e [n,n]=1",
        ha="center",
        fontsize=8,
        color="#37474f",
    )

    plt.savefig(output_path, dpi=dpi, bbox_inches="tight")
    if export_pdf:
        pdf_path = output_path.with_suffix(".pdf")
        plt.savefig(pdf_path, format="pdf", bbox_inches="tight")
    plt.close(fig)

    return output_path
