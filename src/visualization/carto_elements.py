"""
Módulo de Elementos Cartográficos Especializados (carto_elements.py).

Implementa moldura cartográfica (Neatline), conversão de eixos para coordenadas geográficas (°),
barra de escala gráfica, rosa dos ventos, minimapa de contexto (Estado + Município) e rodapé normatizado.
"""

from pathlib import Path
from typing import Optional, Tuple, Dict, Any
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import geopandas as gpd
from shapely.geometry import box
import pyproj
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

from src.config import DATA_DIR, SUBDIR_CONTEXTO_REGIONAL, DEFAULT_CRS
from src.visualization.map_styles import (
    MAP_RENDER_CONFIG,
    NEATLINE_CONFIG,
    INSET_MAP_CONFIG,
    ZORDER,
    CRS_FOOTER_STRING,
)
from src.logs.the_logger import get_app_logger

logger = get_app_logger()

try:
    from matplotlib_scalebar.scalebar import ScaleBar

    HAS_SCALEBAR = True
except ImportError:
    HAS_SCALEBAR = False


def adicionar_neatline(
    ax: plt.Axes, linewidth: float = 1.0, color: str = "#111111"
) -> None:
    """
    Desenha uma moldura cartográfica (Neatline) estrita de 0.8-1.0pt ao redor da área do mapa.
    """
    neatline = patches.Rectangle(
        (0, 0),
        1,
        1,
        transform=ax.transAxes,
        linewidth=linewidth,
        edgecolor=color,
        facecolor="none",
        zorder=ZORDER["neatline"],
        clip_on=False,
    )
    ax.add_patch(neatline)


def formatar_eixos_geograficos(
    ax: plt.Axes,
    bounds_utm: Tuple[float, float, float, float],
    crs_src: str = "EPSG:31984",
) -> None:
    """
    Formata os eixos x e y com coordenadas geográficas em graus (°) e inclui grid cartográfico discreto.
    """
    minx, miny, maxx, maxy = bounds_utm
    transformer = pyproj.Transformer.from_crs(crs_src, "EPSG:4326", always_xy=True)

    # Calcular ticks para 4 posições principais
    x_ticks = [minx + i * (maxx - minx) / 3 for i in range(4)]
    y_ticks = [miny + i * (maxy - miny) / 3 for i in range(4)]

    ax.set_xticks(x_ticks)
    ax.set_yticks(y_ticks)

    x_labels = []
    for x in x_ticks:
        lon, _ = transformer.transform(x, (miny + maxy) / 2)
        x_labels.append(f"{lon:.2f}°")

    y_labels = []
    for y in y_ticks:
        _, lat = transformer.transform((minx + maxx) / 2, y)
        y_labels.append(f"{lat:.2f}°")

    ax.set_xticklabels(x_labels, fontsize=9)
    ax.set_yticklabels(y_labels, fontsize=9)

    ax.grid(
        True,
        linestyle=MAP_RENDER_CONFIG["grid_linestyle"],
        color=MAP_RENDER_CONFIG["grid_color"],
        alpha=MAP_RENDER_CONFIG["grid_alpha"],
        zorder=0,
    )
    ax.set_xlabel("Longitude", fontsize=10, labelpad=5)
    ax.set_ylabel("Latitude", fontsize=10, labelpad=5)


def adicionar_escala(
    ax: plt.Axes, crs: str = "EPSG:31984", location: str = "lower left"
) -> None:
    """
    Adiciona a barra de escala gráfica no canto inferior esquerdo.
    """
    if HAS_SCALEBAR:
        scalebar = ScaleBar(
            dx=1.0,
            units="m",
            location=location,
            box_alpha=0.85,
            color="#111111",
            box_color="#ffffff",
            scale_loc="bottom",
            font_properties={"size": 9},
        )
        ax.add_artist(scalebar)
    else:
        # Fallback de texto caso a biblioteca não esteja disponível
        ax.text(
            0.03,
            0.03,
            "Escala Métrica (1:5.000)",
            transform=ax.transAxes,
            fontsize=8,
            bbox=dict(
                boxstyle="square,pad=0.3",
                facecolor="white",
                edgecolor="#cccccc",
                alpha=0.9,
            ),
            zorder=ZORDER["scalebar"],
        )


def adicionar_rosa_dos_ventos(
    ax: plt.Axes, location: Tuple[float, float] = (0.95, 0.95)
) -> None:
    """
    Desenha uma rosa dos ventos minimalista e elegante no canto superior direito.
    """
    x, y = location
    ax.annotate(
        "N",
        xy=(x, y),
        xytext=(x, y - 0.06),
        transform=ax.transAxes,
        arrowprops=dict(
            facecolor="#111111",
            edgecolor="#ffffff",
            width=2,
            headwidth=8,
            headlength=10,
        ),
        ha="center",
        va="center",
        fontsize=11,
        fontweight="bold",
        zorder=ZORDER["north_arrow"],
    )


def resolve_dados_e_bases_dir() -> Path:
    """Retorna o caminho configurado para o diretório de dados (DATA_DIR)."""
    return DATA_DIR


def adicionar_minimapa_contexto(
    fig: plt.Figure,
    main_ax: plt.Axes,
    municipio_slug: str,
    bairro_bounds_utm: Tuple[float, float, float, float],
    base_dir: Optional[Path] = None,
) -> None:
    """
    Adiciona um minimapa de contexto no canto superior esquerdo (20% da figura)
    exibindo o Estado do Espírito Santo (ES) com o município estudado destacado em vermelho.
    """
    if base_dir is None:
        base_dir = resolve_dados_e_bases_dir()

    ctx_dir = base_dir / SUBDIR_CONTEXTO_REGIONAL
    es_path = ctx_dir / "espirito_santo.gpkg"
    if not es_path.exists():
        es_path = base_dir / "07_Divisa_Estado" / "espirito_santo.gpkg"

    mun_prefix = municipio_slug.split("_")[0]
    municipio_path = ctx_dir / f"{mun_prefix}_limites_municipio.gpkg"
    if not municipio_path.exists():
        municipio_path = ctx_dir / f"{municipio_slug}_limites_municipio.gpkg"
    if not municipio_path.exists():
        municipio_path = (
            base_dir / "06_Limites_Municipios" / f"{mun_prefix}_limites_municipio.gpkg"
        )

    if not es_path.exists() or not municipio_path.exists():
        logger.warning(
            f"[carto_elements] Minimapa omitido (arquivos do estado/município não encontrados: {es_path} | {municipio_path})"
        )
        return

    try:
        es_gdf = gpd.read_file(es_path)
        mun_gdf = gpd.read_file(municipio_path)

        if es_gdf.crs is None or es_gdf.crs.to_string() != "EPSG:31984":
            es_gdf = es_gdf.to_crs("EPSG:31984")
        if mun_gdf.crs is None or mun_gdf.crs.to_string() != "EPSG:31984":
            mun_gdf = mun_gdf.to_crs("EPSG:31984")

        # Inset Axes no início absoluto da quina superior esquerda (borderpad=0.0)
        ax_inset = inset_axes(
            main_ax,
            width="22%",
            height="22%",
            loc="upper left",
            borderpad=0.0,
        )
        ax_inset.set_facecolor("#ffffff")

        # 1. Estado do Espírito Santo (Fundo do Minimapa)
        es_gdf.plot(
            ax=ax_inset,
            color=INSET_MAP_CONFIG["state_bg_color"],
            edgecolor=INSET_MAP_CONFIG["state_edge_color"],
            linewidth=0.5,
            zorder=1,
        )

        # 2. Município Estudado Destacado em Vermelho
        mun_gdf.plot(
            ax=ax_inset,
            color=INSET_MAP_CONFIG["study_area_fill"],
            edgecolor=INSET_MAP_CONFIG["study_area_edge"],
            linewidth=0.8,
            zorder=2,
        )

        # Ajustar a extensão da visualização para todo o Estado do ES com margem de 5% e aspecto igual
        e_minx, e_miny, e_maxx, e_maxy = es_gdf.total_bounds
        dx = (e_maxx - e_minx) * 0.05
        dy = (e_maxy - e_miny) * 0.05
        ax_inset.set_xlim(e_minx - dx, e_maxx + dx)
        ax_inset.set_ylim(e_miny - dy, e_maxy + dy)
        ax_inset.set_aspect("equal", adjustable="box")

        ax_inset.set_xticks([])
        ax_inset.set_yticks([])
        adicionar_neatline(ax_inset, linewidth=0.8, color="#111111")

    except Exception as e:
        logger.warning(
            f"[carto_elements] Erro ao renderizar minimapa do estado/município: {e}"
        )


def adicionar_rodape_cartografico(
    fig: plt.Figure,
    fonte_dados: str = "CBERS-4A / Processamento Próprio",
    crs_str: str = CRS_FOOTER_STRING,
    params_note: Optional[str] = None,
) -> None:
    """
    Adiciona o rodapé informativo cartográfico com Projeção/CRS, fonte dos dados e parâmetros de simulação.
    """
    footer_text = f"Projeção: {crs_str} | Fonte: {fonte_dados}"
    if params_note:
        footer_text += "\n"
        # footer_text += f"\n{params_note}"

    fig.text(
        0.5,
        0.01,
        footer_text,
        ha="center",
        va="bottom",
        fontsize=8,
        style="italic",
        color="#2c3e50",
        bbox=dict(
            boxstyle="round,pad=0.4",
            facecolor="#f8f9fa",
            edgecolor="#cfd8dc",
            alpha=0.95,
        ),
    )
