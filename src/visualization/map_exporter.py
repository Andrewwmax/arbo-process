"""
Orquestrador de Exportação de Mapas Cartográficos (map_exporter.py).

Renderiza e exporta mapas em conformidade com padrões cartográficos profissionais (PNG 300 DPI, PDF e SVG)
para artigos científicos, relatórios técnicos e apresentações.
"""

from pathlib import Path
from typing import Optional, Dict, Tuple, Literal, List, Union
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.cm import ScalarMappable
import numpy as np
import rasterio
import pyogrio

from src.config import (
    DEFAULT_CRS,
    EXPORT_MAP_IMAGES,
    OUTPUT_DIR,
    OUTPUT_SUBDIR_ESPECIES,
    OUTPUT_SUBDIR_IMAGENS,
    OUTPUT_SUBDIR_INDICES,
    OUTPUT_SUBDIR_MATRIZ,
    OUTPUT_SUBDIR_METRICA,
    OUTPUT_SUBDIR_VAGOS,
)
from src.io.artifact_store import get_artifact_path, get_stage_output_dir
from src.indices.base import get_registered_index
from src.logs.the_logger import get_app_logger
from src.visualization.map_styles import (
    MAP_RENDER_CONFIG,
    NEATLINE_CONFIG,
    COLOR_PALETTES,
    VECTOR_STYLES,
    INFRASTRUCTURE_COLORS,
    INFRASTRUCTURE_STYLES,
    ZORDER,
    SPECIES_TOP5_COLORS,
    SPECIES_OTHER_COLOR,
    SPECIES_ANALYSIS_COLOR,
    SPECIES_ANALYSIS_EDGECOLOR,
    SPECIES_ANALYSIS_ALPHA,
    SPECIES_ANALYSIS_LABEL,
)
from src.columns import LABEL_ESPECIE_EM_ANALISE
from src.visualization.carto_elements import (
    adicionar_neatline,
    formatar_eixos_geograficos,
    adicionar_escala,
    adicionar_rosa_dos_ventos,
    adicionar_minimapa_contexto,
    adicionar_rodape_cartografico,
)

logger = get_app_logger()


def get_image_output_dir() -> Path:
    """Retorna o diretório 05_Imagens_Artefatos via get_stage_output_dir."""
    return get_stage_output_dir("imagens")


def configurar_figura() -> Tuple[plt.Figure, plt.Axes]:
    """Cria e inicializa a figura Matplotlib com fundo branco e proporções cartográficas."""
    fig, ax = plt.subplots(
        figsize=MAP_RENDER_CONFIG["figsize"], dpi=MAP_RENDER_CONFIG["dpi"]
    )
    ax.set_facecolor(MAP_RENDER_CONFIG["bg_color"])
    return fig, ax


def plotar_raster(
    ax: plt.Axes,
    raster_path: Path,
    cmap: str = "YlGn",
    vmin: Optional[float] = None,
    vmax: Optional[float] = None,
    spectral_index: Optional[str] = None,
    red_band: int = 3,
    nir_band: int = 4,
    bg_bairro_gdf: Optional[gpd.GeoDataFrame] = None,
) -> Tuple[np.ndarray, Tuple[float, float, float, float]]:
    """Lê e plota uma camada raster GeoTIFF no eixo principal, com contorno opcional do bairro."""
    with rasterio.open(raster_path) as src:
        if src.count >= max(red_band, nir_band) and spectral_index:
            red = src.read(red_band)
            nir = src.read(nir_band)
            calc_idx = get_registered_index(spectral_index.upper())
            arr = calc_idx.compute(nir=nir, red=red)
        else:
            arr = src.read(1)
        bounds = (src.bounds.left, src.bounds.bottom, src.bounds.right, src.bounds.top)

        arr_masked = np.ma.masked_invalid(arr)
        if src.nodata is not None:
            arr_masked = np.ma.masked_equal(arr_masked, src.nodata)

        im = ax.imshow(
            arr_masked,
            cmap=cmap,
            vmin=vmin,
            vmax=vmax,
            extent=[bounds[0], bounds[2], bounds[1], bounds[3]],
            zorder=ZORDER["raster"],
        )

        if bg_bairro_gdf is not None and not bg_bairro_gdf.empty:
            bairro_style = VECTOR_STYLES["bairro_boundary"]
            bg_bairro_gdf.plot(
                ax=ax,
                color=bairro_style["facecolor"],
                edgecolor=bairro_style["edgecolor"],
                linewidth=bairro_style["linewidth"],
                linestyle=bairro_style["linestyle"],
                alpha=bairro_style["alpha"],
                zorder=bairro_style["zorder"],
            )
            leg_handle = [
                plt.Line2D(
                    [0],
                    [0],
                    color=bairro_style["edgecolor"],
                    lw=bairro_style["linewidth"],
                    linestyle=bairro_style["linestyle"],
                    label=bairro_style["label"],
                )
            ]
            leg = ax.legend(
                handles=leg_handle,
                loc="lower right",
                facecolor="#ffffff",
                edgecolor="#cccccc",
                framealpha=0.95,
                fontsize=9,
            )
            leg.set_zorder(ZORDER["legend"])

        return im, bounds


def plotar_vetores(
    ax: plt.Axes,
    fig: plt.Figure,
    gdf: gpd.GeoDataFrame,
    column: Optional[str] = None,
    cmap: str = "viridis",
    cbar_label: str = "Métrica Espacial (ME_p 0 a 100)",
    bg_gdf: Optional[gpd.GeoDataFrame] = None,
    bg_bairro_gdf: Optional[gpd.GeoDataFrame] = None,
) -> Tuple[float, float, float, float]:
    """Plota camadas vetoriais e gerencia barras de cores e legendas com contorno opcional do bairro."""
    if bg_bairro_gdf is not None and not bg_bairro_gdf.empty:
        bairro_style = VECTOR_STYLES["bairro_boundary"]
        bg_bairro_gdf.plot(
            ax=ax,
            color=bairro_style["facecolor"],
            edgecolor=bairro_style["edgecolor"],
            linewidth=bairro_style["linewidth"],
            linestyle=bairro_style["linestyle"],
            alpha=bairro_style["alpha"],
            zorder=bairro_style["zorder"],
        )

    if bg_gdf is not None and not bg_gdf.empty:
        bg_gdf.plot(
            ax=ax,
            color=VECTOR_STYLES["sidewalk"]["color"],
            linewidth=VECTOR_STYLES["sidewalk"]["linewidth"],
            alpha=VECTOR_STYLES["sidewalk"]["alpha"],
            label=VECTOR_STYLES["sidewalk"]["label"],
            zorder=VECTOR_STYLES["sidewalk"]["zorder"],
        )

    if not gdf.empty:
        if column and column in gdf.columns:
            # Verificar se a coluna é numérica ou categórica
            is_numeric = np.issubdtype(gdf[column].dtype, np.number)

            if is_numeric:
                vmin = float(gdf[column].min()) if not gdf[column].empty else 0.0
                vmax = float(gdf[column].max()) if not gdf[column].empty else 100.0
                if vmin == vmax:
                    vmin, vmax = 0.0, 100.0

                gdf.plot(
                    ax=ax,
                    column=column,
                    cmap=cmap,
                    vmin=vmin,
                    vmax=vmax,
                    markersize=VECTOR_STYLES["vacant_centroid"]["markersize"],
                    alpha=VECTOR_STYLES["vacant_centroid"]["alpha"],
                    zorder=VECTOR_STYLES["vacant_centroid"]["zorder"],
                )

                # Criar colorbar vetorial para a métrica numérica (ex: ME_p)
                sm = plt.cm.ScalarMappable(
                    cmap=cmap, norm=plt.Normalize(vmin=vmin, vmax=vmax)
                )
                sm._A = []
                cbar = fig.colorbar(sm, ax=ax, fraction=0.036, pad=0.04, shrink=0.8)
                cbar.set_label(cbar_label, fontsize=10, labelpad=8)
                cbar.ax.tick_params(labelsize=9)

                # Se houver contorno do bairro, adiciona legenda para identificá-lo
                if bg_bairro_gdf is not None and not bg_bairro_gdf.empty:
                    bairro_style = VECTOR_STYLES["bairro_boundary"]
                    leg_elements = [
                        plt.Line2D(
                            [0],
                            [0],
                            color=bairro_style["edgecolor"],
                            lw=bairro_style["linewidth"],
                            linestyle=bairro_style["linestyle"],
                            label=bairro_style["label"],
                        )
                    ]
                    leg = ax.legend(
                        handles=leg_elements,
                        loc="lower right",
                        facecolor="#ffffff",
                        edgecolor="#cccccc",
                        framealpha=0.95,
                        fontsize=9,
                    )
                    leg.set_zorder(ZORDER["legend"])

            else:
                # Coluna categórica (ex: nome da espécie)
                gdf.plot(
                    ax=ax,
                    column=column,
                    cmap=cmap,
                    categorical=True,
                    legend=True,
                    legend_kwds={
                        "loc": "lower right",
                        "framealpha": 0.95,
                        "title": column.replace("_", " ").title(),
                        "fontsize": 8,
                        "title_fontsize": 9,
                    },
                    markersize=VECTOR_STYLES["vacant_centroid"]["markersize"],
                    alpha=VECTOR_STYLES["vacant_centroid"]["alpha"],
                    zorder=VECTOR_STYLES["vacant_centroid"]["zorder"],
                )
        else:
            # Sem coluna específica: plotar centroides e criar legenda manual de camadas
            gdf.plot(
                ax=ax,
                color=VECTOR_STYLES["vacant_centroid"]["color"],
                markersize=VECTOR_STYLES["vacant_centroid"]["markersize"],
                edgecolor=VECTOR_STYLES["vacant_centroid"]["edgecolor"],
                alpha=VECTOR_STYLES["vacant_centroid"]["alpha"],
                zorder=VECTOR_STYLES["vacant_centroid"]["zorder"],
            )

            # Legenda manual de elementos das camadas vetoriais
            legend_elements = []
            if bg_bairro_gdf is not None and not bg_bairro_gdf.empty:
                bairro_style = VECTOR_STYLES["bairro_boundary"]
                legend_elements.append(
                    plt.Line2D(
                        [0],
                        [0],
                        color=bairro_style["edgecolor"],
                        lw=bairro_style["linewidth"],
                        linestyle=bairro_style["linestyle"],
                        label=bairro_style["label"],
                    )
                )
            legend_elements.extend([
                plt.Line2D(
                    [0],
                    [0],
                    color=VECTOR_STYLES["sidewalk"]["color"],
                    lw=1.5,
                    label="Alinhamento de Calçada",
                ),
                plt.Line2D(
                    [0],
                    [0],
                    marker="o",
                    color="w",
                    label="Cova Vaga Candidata",
                    markerfacecolor=VECTOR_STYLES["vacant_centroid"]["color"],
                    markersize=8,
                ),
            ])
            leg = ax.legend(
                handles=legend_elements,
                loc="lower right",
                facecolor="#ffffff",
                edgecolor="#cccccc",
                framealpha=0.95,
                fontsize=9,
            )
            leg.set_zorder(ZORDER["legend"])

    bounds = tuple(gdf.total_bounds) if not gdf.empty else (
        tuple(bg_bairro_gdf.total_bounds) if bg_bairro_gdf is not None and not bg_bairro_gdf.empty else (0, 0, 100, 100)
    )
    return bounds


def adicionar_colorbar(fig: plt.Figure, ax: plt.Axes, im: ScalarMappable, label: str) -> None:
    """Adiciona barra de cores proporcional para dados contínuos/rasters."""
    cbar = fig.colorbar(im, ax=ax, fraction=0.036, pad=0.04, shrink=0.8)
    cbar.set_label(label, fontsize=10, labelpad=8)
    cbar.ax.tick_params(labelsize=9)


def formatar_eixos(
    ax: plt.Axes, bounds_utm: Tuple[float, float, float, float], title: str
) -> None:
    """Aplica o título cartográfico, neatline, aspecto quadrado com 5% de margem e eixos em graus geográficos."""
    ax.set_title(
        title, fontsize=MAP_RENDER_CONFIG["title_fontsize"], fontweight="bold", pad=15
    )

    minx, miny, maxx, maxy = bounds_utm
    dx = (maxx - minx) * 0.05
    dy = (maxy - miny) * 0.05
    if dx == 0:
        dx = 10.0
    if dy == 0:
        dy = 10.0

    xlim = [minx - dx, maxx + dx]
    ylim = [miny - dy, maxy + dy]

    # Ajustar limites para proporção estritamente quadrada
    width = xlim[1] - xlim[0]
    height = ylim[1] - ylim[0]
    if width > height:
        diff = (width - height) / 2
        ylim[0] -= diff
        ylim[1] += diff
    elif height > width:
        diff = (height - width) / 2
        xlim[0] -= diff
        xlim[1] += diff

    ax.set_xlim(xlim)
    ax.set_ylim(ylim)
    ax.set_aspect("equal", adjustable="box")

    formatar_eixos_geograficos(ax, (xlim[0], ylim[0], xlim[1], ylim[1]))
    adicionar_neatline(
        ax, linewidth=NEATLINE_CONFIG["linewidth"], color=NEATLINE_CONFIG["color"]
    )


def salvar_figura(fig: plt.Figure, output_base_path: Path) -> str:
    """
    Exporta o mapa final nos formatos PNG (300 DPI), PDF vetorial e SVG.
    """
    output_base_path.parent.mkdir(parents=True, exist_ok=True)
    base_no_ext = output_base_path.with_suffix("")

    # Exportar PNG (300 DPI)
    png_path = base_no_ext.with_suffix(".png")
    fig.savefig(
        png_path, dpi=MAP_RENDER_CONFIG["dpi"], bbox_inches="tight", facecolor="white"
    )

    # Exportar PDF (Vetorial)
    pdf_path = base_no_ext.with_suffix(".pdf")
    fig.savefig(pdf_path, bbox_inches="tight", facecolor="white")

    # Exportar SVG
    svg_path = base_no_ext.with_suffix(".svg")
    fig.savefig(svg_path, bbox_inches="tight", facecolor="white")

    plt.close(fig)
    logger.info(
        f"[image_exporter] Artefato cartográfico exportado em PNG/PDF/SVG: {png_path}"
    )
    return str(png_path)


def export_vector_gdf_to_image(
    gdf: gpd.GeoDataFrame,
    output_png_path: Path,
    title: str,
    column: Optional[str] = None,
    cmap: str = "viridis",
    cbar_label: str = "Métrica Espacial (ME_p 0 a 100)",
    legend: bool = True,
    bg_gdf: Optional[gpd.GeoDataFrame] = None,
    bg_bairro_gdf: Optional[gpd.GeoDataFrame] = None,
    note: Optional[str] = None,
    municipio_slug: Optional[str] = None,
) -> str:
    """
    Renderiza um GeoDataFrame seguindo o fluxo de funções cartográficas modulares.
    """
    fig, ax = configurar_figura()
    bounds = plotar_vetores(
        ax,
        fig,
        gdf,
        column=column,
        cmap=cmap,
        cbar_label=cbar_label,
        bg_gdf=bg_gdf,
        bg_bairro_gdf=bg_bairro_gdf,
    )

    adicionar_escala(ax)
    adicionar_rosa_dos_ventos(ax)

    if municipio_slug:
        adicionar_minimapa_contexto(fig, ax, municipio_slug, bounds)

    formatar_eixos(ax, bounds, title)
    adicionar_rodape_cartografico(fig, params_note=note)

    return salvar_figura(fig, output_png_path)


def export_raster_to_image(
    raster_path: Path,
    output_png_path: Path,
    title: str,
    cmap: str = "YlGn",
    vmin: Optional[float] = None,
    vmax: Optional[float] = None,
    cbar_label: str = "Valor",
    municipio_slug: Optional[str] = None,
    spectral_index: Optional[str] = None,
    bg_bairro_gdf: Optional[gpd.GeoDataFrame] = None,
) -> str:
    """
    Renderiza um raster GeoTIFF como mapa cartográfico PNG/PDF/SVG com contorno de bairro opcional.
    """
    if not raster_path.exists():
        logger.warning(
            f"[image_exporter] Raster não encontrado para exportação: {raster_path}"
        )
        return ""

    fig, ax = configurar_figura()
    im, bounds = plotar_raster(
        ax,
        raster_path,
        cmap=cmap,
        vmin=vmin,
        vmax=vmax,
        spectral_index=spectral_index,
        bg_bairro_gdf=bg_bairro_gdf,
    )

    adicionar_colorbar(fig, ax, im, cbar_label)
    adicionar_escala(ax)
    adicionar_rosa_dos_ventos(ax)

    if municipio_slug:
        adicionar_minimapa_contexto(fig, ax, municipio_slug, bounds)

    formatar_eixos(ax, bounds, title)
    adicionar_rodape_cartografico(fig)

    return salvar_figura(fig, output_png_path)


def export_decision_matrix_map(
    matriz_gpkg_path: Union[Path, str],
    output_png_path: Union[Path, str],
    title: str,
    municipio_slug: Optional[str] = None,
    bg_bairro_gdf: Optional[gpd.GeoDataFrame] = None,
    bg_calcada_gdf: Optional[gpd.GeoDataFrame] = None,
    note: Optional[str] = None,
) -> str:
    """
    Renderiza a prancha cartográfica completa da Etapa 4 (Matriz de Decisão e Restrições de Infraestrutura).
    Plota simultaneamente linhas físicas, pontos de infraestrutura, buffers de exclusão translúcidos (alpha=0.25)
    e centroides candidatos categorizados por aptidão (Apto / Inapto).
    """
    matriz_path = Path(matriz_gpkg_path)
    output_path = Path(output_png_path)

    if not matriz_path.exists():
        logger.warning(
            f"[image_exporter] Arquivo da Matriz de Decisão não encontrado: {matriz_path}"
        )
        return ""

    try:
        available_layers = [lt[0] for lt in pyogrio.list_layers(matriz_path)]
    except Exception as e:
        logger.warning(f"[image_exporter] Erro ao listar camadas de {matriz_path}: {e}")
        available_layers = []

    if "centroides_avaliados" not in available_layers:
        logger.warning(
            f"[image_exporter] Camada 'centroides_avaliados' não encontrada em {matriz_path}"
        )
        return ""

    centroides_gdf = gpd.read_file(matriz_path, layer="centroides_avaliados").to_crs(
        DEFAULT_CRS
    )

    fig, ax = configurar_figura()

    # Determinar limites geográficos da prancha
    if bg_bairro_gdf is not None and not bg_bairro_gdf.empty:
        bounds = tuple(bg_bairro_gdf.total_bounds)
    elif not centroides_gdf.empty:
        bounds = tuple(centroides_gdf.total_bounds)
    else:
        bounds = (0.0, 0.0, 100.0, 100.0)

    # 1. Limite do Bairro (z=2)
    if bg_bairro_gdf is not None and not bg_bairro_gdf.empty:
        b_style = VECTOR_STYLES["bairro_boundary"]
        bg_bairro_gdf.plot(
            ax=ax,
            edgecolor=b_style["edgecolor"],
            facecolor="#fafafa",
            linewidth=b_style["linewidth"],
            linestyle=b_style["linestyle"],
            alpha=b_style["alpha"],
            zorder=2,
        )

    # 2. Malha de Calçadas (z=3)
    if bg_calcada_gdf is not None and not bg_calcada_gdf.empty:
        bg_calcada_gdf.plot(
            ax=ax,
            color=VECTOR_STYLES["sidewalk"]["color"],
            linewidth=VECTOR_STYLES["sidewalk"]["linewidth"],
            alpha=0.6,
            zorder=3,
        )

    # 3. Buffers Translúcidos de Exclusão (z=4, alpha=0.25)
    buffers_plotted = {}
    buffer_layer_order = [
        ("buffer_gas", "buffer_gas"),
        ("buffer_esgoto", "buffer_esgoto"),
        ("buffer_agua", "buffer_agua"),
        ("buffer_tubulacao", "buffer_tubulacao"),
        ("buffer_tensao_mt", "buffer_tensao_mt"),
        ("buffer_tensao_bt", "buffer_tensao_bt"),
        ("buffer_fiacao", "buffer_fiacao"),
        ("buffer_poste", "buffer_poste"),
        ("buffer_bueiro", "buffer_bueiro"),
    ]
    for layer_name, style_key in buffer_layer_order:
        if layer_name in available_layers:
            try:
                buf_gdf = gpd.read_file(matriz_path, layer=layer_name).to_crs(
                    DEFAULT_CRS
                )
                if not buf_gdf.empty:
                    st = INFRASTRUCTURE_STYLES.get(
                        style_key, INFRASTRUCTURE_STYLES["buffer_poste"]
                    )
                    buf_gdf.plot(
                        ax=ax,
                        facecolor=st["color"],
                        edgecolor=st.get("edgecolor", st["color"]),
                        alpha=0.25,
                        linewidth=st.get("linewidth", 0.6),
                        linestyle=st.get("linestyle", "-"),
                        zorder=4,
                    )
                    buffers_plotted[style_key] = st
            except Exception as e:
                logger.debug(
                    f"[image_exporter] Falha ao plotar camada {layer_name}: {e}"
                )

    # 4. Redes Físicas Lineares (z=5 subterrâneas, z=6 aéreas)
    lines_plotted = set()
    if "infraestrutura_linhas" in available_layers:
        try:
            lines_gdf = gpd.read_file(matriz_path, layer="infraestrutura_linhas").to_crs(
                DEFAULT_CRS
            )
            if not lines_gdf.empty and "tipo_rede" in lines_gdf.columns:
                for tipo in lines_gdf["tipo_rede"].dropna().unique():
                    sub = lines_gdf[lines_gdf["tipo_rede"] == tipo]
                    t_lower = str(tipo).lower()
                    if "gas" in t_lower or "gás" in t_lower:
                        st = INFRASTRUCTURE_STYLES["gas"]
                    elif "esgoto" in t_lower:
                        st = INFRASTRUCTURE_STYLES["esgoto"]
                    elif "agua" in t_lower or "água" in t_lower:
                        st = INFRASTRUCTURE_STYLES["agua"]
                    elif "mt" in t_lower or "media" in t_lower or "média" in t_lower:
                        st = INFRASTRUCTURE_STYLES["tensao_mt"]
                    elif "bt" in t_lower or "baixa" in t_lower:
                        st = INFRASTRUCTURE_STYLES["tensao_bt"]
                    else:
                        st = {
                            "color": "#757575",
                            "linewidth": 0.8,
                            "linestyle": "-",
                            "alpha": 1.0,
                            "zorder": 5,
                            "label": f"Rede ({tipo})",
                        }

                    sub.plot(
                        ax=ax,
                        color=st["color"],
                        linewidth=st["linewidth"],
                        linestyle=st.get("linestyle", "-"),
                        alpha=st.get("alpha", 1.0),
                        zorder=st["zorder"],
                    )
                    lines_plotted.add(str(tipo).upper())
        except Exception as e:
            logger.debug(
                f"[image_exporter] Falha ao plotar infraestrutura_linhas: {e}"
            )

    # 5. Feições Físicas Pontuais (z=7)
    points_plotted = set()
    if "infraestrutura_pontos" in available_layers:
        try:
            pts_gdf = gpd.read_file(matriz_path, layer="infraestrutura_pontos").to_crs(
                DEFAULT_CRS
            )
            if not pts_gdf.empty and "tipo_elemento" in pts_gdf.columns:
                for elem in pts_gdf["tipo_elemento"].dropna().unique():
                    sub = pts_gdf[pts_gdf["tipo_elemento"] == elem]
                    e_lower = str(elem).lower()
                    if "poste" in e_lower:
                        st = INFRASTRUCTURE_STYLES["poste"]
                    elif "bueiro" in e_lower or "drenagem" in e_lower:
                        st = INFRASTRUCTURE_STYLES["bueiro"]
                    else:
                        st = {
                            "color": "#212121",
                            "markersize": 16,
                            "marker": "o",
                            "alpha": 1.0,
                            "zorder": 7,
                            "label": str(elem),
                        }

                    sub.plot(
                        ax=ax,
                        color=st["color"],
                        markersize=st["markersize"],
                        marker=st.get("marker", "o"),
                        alpha=st.get("alpha", 1.0),
                        zorder=st["zorder"],
                    )
                    points_plotted.add(str(elem).lower())
        except Exception as e:
            logger.debug(
                f"[image_exporter] Falha ao plotar infraestrutura_pontos: {e}"
            )

    # 6. Centroides Avaliados: Aptos e Inaptos (z=8 e z=9)
    inaptos_gdf = centroides_gdf[centroides_gdf["me_p"] == 0]
    aptos_gdf = centroides_gdf[centroides_gdf["me_p"] > 0]

    if not inaptos_gdf.empty:
        st_inapto = INFRASTRUCTURE_STYLES["centroide_inapto"]
        inaptos_gdf.plot(
            ax=ax,
            color=st_inapto["color"],
            edgecolor=st_inapto["edgecolor"],
            markersize=st_inapto["markersize"],
            marker=st_inapto["marker"],
            linewidth=st_inapto["linewidth"],
            alpha=st_inapto["alpha"],
            zorder=st_inapto["zorder"],
        )

    if not aptos_gdf.empty:
        st_apto = INFRASTRUCTURE_STYLES["centroide_apto"]
        aptos_gdf.plot(
            ax=ax,
            color=st_apto["color"],
            edgecolor=st_apto["edgecolor"],
            markersize=st_apto["markersize"],
            marker=st_apto["marker"],
            linewidth=st_apto["linewidth"],
            alpha=st_apto["alpha"],
            zorder=st_apto["zorder"],
        )

    # 7. Montagem da Legenda Temática em Blocos
    legend_handles = []

    # Bloco: Aptidão de Covas
    if not aptos_gdf.empty:
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                marker="o",
                color="w",
                markerfacecolor=INFRASTRUCTURE_COLORS["centroide_apto"],
                markeredgecolor="#1B5E20",
                markersize=8,
                label="Cova Apta (ME_p > 0)",
            )
        )
    if not inaptos_gdf.empty:
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                marker="X",
                color="w",
                markerfacecolor=INFRASTRUCTURE_COLORS["centroide_inapto"],
                markeredgecolor="#7F0000",
                markersize=8,
                label="Cova Inapta / Colisão (ME_p = 0)",
            )
        )

    # Bloco: Rede Aérea
    if "poste" in points_plotted:
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                marker="o",
                color="w",
                markerfacecolor=INFRASTRUCTURE_COLORS["poste"],
                markersize=6,
                label="Poste de Energia",
            )
        )
    if "buffer_poste" in buffers_plotted:
        legend_handles.append(
            mpatches.Patch(
                facecolor=INFRASTRUCTURE_COLORS["poste"],
                edgecolor=INFRASTRUCTURE_COLORS["poste"],
                alpha=0.25,
                label="Buffer Poste (1.5m)",
            )
        )
    if any("BT" in s for s in lines_plotted):
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                color=INFRASTRUCTURE_COLORS["tensao_bt"],
                lw=1.5,
                label="Fiação Baixa Tensão (BT)",
            )
        )
    if any("MT" in s for s in lines_plotted):
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                color=INFRASTRUCTURE_COLORS["tensao_mt"],
                lw=1.5,
                label="Fiação Média Tensão (MT)",
            )
        )
    if "buffer_fiacao" in buffers_plotted or "buffer_tensao_bt" in buffers_plotted:
        legend_handles.append(
            mpatches.Patch(
                facecolor=INFRASTRUCTURE_COLORS["fiacao"],
                edgecolor=INFRASTRUCTURE_COLORS["fiacao"],
                alpha=0.25,
                label="Buffer Fiação (1.5m)",
            )
        )

    # Bloco: Rede Subterrânea e Drenagem
    if any("AGUA" in s for s in lines_plotted):
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                color=INFRASTRUCTURE_COLORS["agua"],
                lw=1.5,
                label="Rede de Água",
            )
        )
    if any("ESGOTO" in s for s in lines_plotted):
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                color=INFRASTRUCTURE_COLORS["esgoto"],
                lw=1.5,
                label="Rede de Esgoto",
            )
        )
    if "buffer_tubulacao" in buffers_plotted or "buffer_agua" in buffers_plotted:
        legend_handles.append(
            mpatches.Patch(
                facecolor=INFRASTRUCTURE_COLORS["tubulacao"],
                edgecolor=INFRASTRUCTURE_COLORS["tubulacao"],
                alpha=0.25,
                label="Buffer Tubulação (1.0m)",
            )
        )
    if any("GAS" in s for s in lines_plotted):
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                color=INFRASTRUCTURE_COLORS["gas"],
                lw=1.5,
                label="Rede de Gás Subterrâneo",
            )
        )
    if "buffer_gas" in buffers_plotted:
        legend_handles.append(
            mpatches.Patch(
                facecolor=INFRASTRUCTURE_COLORS["gas"],
                edgecolor=INFRASTRUCTURE_COLORS["gas"],
                alpha=0.25,
                label="Buffer Gás (3.0m)",
            )
        )
    if "bueiro" in points_plotted:
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                marker="s",
                color="w",
                markerfacecolor=INFRASTRUCTURE_COLORS["bueiro"],
                markersize=6,
                label="Bueiro / Drenagem",
            )
        )
    if "buffer_bueiro" in buffers_plotted:
        legend_handles.append(
            mpatches.Patch(
                facecolor=INFRASTRUCTURE_COLORS["bueiro"],
                edgecolor=INFRASTRUCTURE_COLORS["bueiro"],
                alpha=0.25,
                label="Buffer Bueiro (5.0m)",
            )
        )

    # Bloco: Contexto Territorial
    if bg_calcada_gdf is not None and not bg_calcada_gdf.empty:
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                color=VECTOR_STYLES["sidewalk"]["color"],
                lw=1.5,
                label="Alinhamento de Calçada",
            )
        )
    if bg_bairro_gdf is not None and not bg_bairro_gdf.empty:
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                color=VECTOR_STYLES["bairro_boundary"]["edgecolor"],
                lw=VECTOR_STYLES["bairro_boundary"]["linewidth"],
                linestyle=VECTOR_STYLES["bairro_boundary"]["linestyle"],
                label="Limite do Bairro",
            )
        )

    if legend_handles:
        leg = ax.legend(
            handles=legend_handles,
            loc="lower right",
            facecolor="#ffffff",
            edgecolor="#cccccc",
            framealpha=0.95,
            fontsize=7.5,
        )
        leg.set_zorder(ZORDER["legend"])

    adicionar_escala(ax)
    adicionar_rosa_dos_ventos(ax)

    if municipio_slug:
        adicionar_minimapa_contexto(fig, ax, municipio_slug, bounds)

    formatar_eixos(ax, bounds, title)
    adicionar_rodape_cartografico(fig, params_note=note)

    return salvar_figura(fig, output_path)


def export_species_selection_map(
    especies_gpkg_path: Union[Path, str],
    output_png_path: Union[Path, str],
    title: str,
    municipio_slug: Optional[str] = None,
    bg_bairro_gdf: Optional[gpd.GeoDataFrame] = None,
    bg_calcada_gdf: Optional[gpd.GeoDataFrame] = None,
    note: Optional[str] = None,
) -> str:
    """
    Renderiza a prancha cartográfica da Etapa 5 (Seleção e Mapeamento de Espécies Nativas Recomendadas).
    - Mapeia individualmente as 5 espécies nativas mais recorrentes com cores fixas e de alto contraste.
    - Agrupa as demais espécies recomendadas sob 'Outras espécies nativas recomendadas' (#78909C).
    - Plota o limite territorial do bairro (z=2), alinhamento de calçadas (z=3) e covas por espécie (z=6).
    - Monta legenda com as espécies recomendadas e suas contagens amostrais.
    """
    especies_path = Path(especies_gpkg_path)
    output_path = Path(output_png_path)

    if not especies_path.exists():
        logger.warning(
            f"[image_exporter] Arquivo de espécies não encontrado: {especies_path}"
        )
        return ""

    try:
        available_layers = [lt[0] for lt in pyogrio.list_layers(especies_path)]
    except Exception as e:
        logger.warning(f"[image_exporter] Erro ao listar camadas de {especies_path}: {e}")
        available_layers = []

    layer_to_read = (
        "covas_especies_recomendadas"
        if "covas_especies_recomendadas" in available_layers
        else (available_layers[0] if available_layers else None)
    )
    if not layer_to_read:
        logger.warning(f"[image_exporter] Nenhuma camada encontrada em {especies_path}")
        return ""

    gdf = gpd.read_file(especies_path, layer=layer_to_read).to_crs(DEFAULT_CRS)
    if gdf.empty:
        logger.warning(f"[image_exporter] Camada '{layer_to_read}' vazia em {especies_path}")
        return ""

    fig, ax = configurar_figura()

    # Determinar limites geográficos da prancha
    if bg_bairro_gdf is not None and not bg_bairro_gdf.empty:
        bounds = tuple(bg_bairro_gdf.total_bounds)
    elif not gdf.empty:
        bounds = tuple(gdf.total_bounds)
    else:
        bounds = (0.0, 0.0, 100.0, 100.0)

    # 1. Limite do Bairro (z=2)
    if bg_bairro_gdf is not None and not bg_bairro_gdf.empty:
        b_style = VECTOR_STYLES["bairro_boundary"]
        bg_bairro_gdf.plot(
            ax=ax,
            edgecolor=b_style["edgecolor"],
            facecolor="#fafafa",
            linewidth=b_style["linewidth"],
            linestyle=b_style["linestyle"],
            alpha=b_style["alpha"],
            zorder=2,
        )

    # 2. Malha de Calçadas (z=3)
    if bg_calcada_gdf is not None and not bg_calcada_gdf.empty:
        bg_calcada_gdf.plot(
            ax=ax,
            color=VECTOR_STYLES["sidewalk"]["color"],
            linewidth=VECTOR_STYLES["sidewalk"]["linewidth"],
            alpha=0.6,
            zorder=3,
        )

    # 3. Determinar coluna de espécie recomendada
    sp_col = "especie_recomendada"
    if sp_col not in gdf.columns or gdf[sp_col].dropna().empty:
        if "nome_popular" in gdf.columns and not gdf["nome_popular"].dropna().empty:
            sp_col = "nome_popular"
        elif "especie_ideal" in gdf.columns:
            sp_col = "especie_ideal"

    # Filtrar apenas pontos com espécie recomendada atribuída
    valid_points = gdf[gdf[sp_col].notna() & (gdf[sp_col].astype(str).str.strip() != "")].copy()
    if valid_points.empty:
        valid_points = gdf.copy()

    # Segregação: espécies botânicas recomendadas vs. covas viáveis em análise
    is_em_analise = (
        valid_points[sp_col].astype(str).str.strip().str.lower()
        == LABEL_ESPECIE_EM_ANALISE.lower()
    )
    analysis_points = valid_points[is_em_analise].copy()
    botanical_points = valid_points[~is_em_analise].copy()

    # Contagem de recorrência e extração do Top 5 estritamente entre as espécies botânicas
    counts = botanical_points[sp_col].value_counts() if not botanical_points.empty else pd.Series(dtype=int)
    top5_species = list(counts.head(5).index)

    def assign_category(val: object) -> str:
        if val in top5_species:
            return str(val)
        return "Outras espécies nativas recomendadas"

    if not botanical_points.empty:
        botanical_points["categoria_plot"] = botanical_points[sp_col].apply(assign_category)
    else:
        botanical_points["categoria_plot"] = pd.Series(dtype=str)

    # Mapeamento determinístico de cores
    species_color_map = {}
    for i, sp in enumerate(top5_species):
        species_color_map[sp] = SPECIES_TOP5_COLORS[i % len(SPECIES_TOP5_COLORS)]
    species_color_map["Outras espécies nativas recomendadas"] = SPECIES_OTHER_COLOR

    legend_handles = []

    # 4. Plotagem dos pontos e construção da legenda
    # 4.1 Covas com Espécie em Análise (z=5, cinza claro quase transparente)
    if not analysis_points.empty:
        analysis_points.plot(
            ax=ax,
            color=SPECIES_ANALYSIS_COLOR,
            edgecolor=SPECIES_ANALYSIS_EDGECOLOR,
            linewidth=0.5,
            markersize=VECTOR_STYLES["vacant_centroid"]["markersize"] + 4,
            alpha=SPECIES_ANALYSIS_ALPHA,
            zorder=5,
        )
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                marker="o",
                color="w",
                markerfacecolor=SPECIES_ANALYSIS_COLOR,
                markeredgecolor=SPECIES_ANALYSIS_EDGECOLOR,
                markersize=7.5,
                alpha=0.6,
                label=f"{SPECIES_ANALYSIS_LABEL} (n={len(analysis_points)})",
            )
        )

    # 4.2 Top 5 de Espécies Botânicas (z=6)
    for sp in top5_species:
        subset = botanical_points[botanical_points["categoria_plot"] == sp]
        if not subset.empty:
            color = species_color_map[sp]
            subset.plot(
                ax=ax,
                color=color,
                edgecolor="#1b1b1b",
                linewidth=0.5,
                markersize=VECTOR_STYLES["vacant_centroid"]["markersize"] + 6,
                alpha=0.9,
                zorder=6,
            )
            count = len(subset)
            legend_handles.append(
                plt.Line2D(
                    [0],
                    [0],
                    marker="o",
                    color="w",
                    markerfacecolor=color,
                    markeredgecolor="#1b1b1b",
                    markersize=7.5,
                    label=f"{sp} (n={count})",
                )
            )

    # 4.3 Demais espécies botânicas nativas (z=6)
    others_subset = (
        botanical_points[
            botanical_points["categoria_plot"] == "Outras espécies nativas recomendadas"
        ]
        if not botanical_points.empty
        else pd.DataFrame()
    )
    if not others_subset.empty:
        others_subset.plot(
            ax=ax,
            color=SPECIES_OTHER_COLOR,
            edgecolor="#1b1b1b",
            linewidth=0.5,
            markersize=VECTOR_STYLES["vacant_centroid"]["markersize"] + 6,
            alpha=0.9,
            zorder=6,
        )
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                marker="o",
                color="w",
                markerfacecolor=SPECIES_OTHER_COLOR,
                markeredgecolor="#1b1b1b",
                markersize=7.5,
                label=f"Outras espécies nativas (n={len(others_subset)})",
            )
        )

    # Bloco: Contexto Territorial
    if bg_calcada_gdf is not None and not bg_calcada_gdf.empty:
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                color=VECTOR_STYLES["sidewalk"]["color"],
                lw=1.5,
                label="Alinhamento de Calçada",
            )
        )
    if bg_bairro_gdf is not None and not bg_bairro_gdf.empty:
        b_style = VECTOR_STYLES["bairro_boundary"]
        legend_handles.append(
            plt.Line2D(
                [0],
                [0],
                color=b_style["edgecolor"],
                lw=b_style["linewidth"],
                linestyle=b_style["linestyle"],
                label="Limite do Bairro",
            )
        )

    if legend_handles:
        leg = ax.legend(
            handles=legend_handles,
            loc="lower right",
            title="Espécies Recomendadas",
            facecolor="#ffffff",
            edgecolor="#cccccc",
            framealpha=0.95,
            fontsize=7.5,
            title_fontsize=8.5,
        )
        leg.set_zorder(ZORDER["legend"])

    adicionar_escala(ax)
    adicionar_rosa_dos_ventos(ax)

    if municipio_slug:
        adicionar_minimapa_contexto(fig, ax, municipio_slug, bounds)

    formatar_eixos(ax, bounds, title)
    adicionar_rodape_cartografico(fig, params_note=note)

    return salvar_figura(fig, output_path)


def export_all_pipeline_stage_maps(
    municipio_slug: str,
    export_enabled: bool = True,
    pipeline_params: Optional[Dict[str, object]] = None,
    export_comparatives: bool = False,
    bairro_gpkg_path: Optional[Union[str, Path]] = None,
) -> Dict[str, str]:
    """
    Varre os artefatos gerados em 02_Outputs_Produtos/ e exporta os mapas em PNG (300 DPI), PDF e SVG.
    """
    if not export_enabled or not EXPORT_MAP_IMAGES:
        logger.info(
            f"[image_exporter] Exportação de mapas desativada (--no-export). Pulando renderização."
        )
        return {}

    img_dir = get_image_output_dir()
    rendered_images: Dict[str, str] = {}

    params_note = None
    if pipeline_params:
        params_note = "Parâmetros da Simulação: " + " \n ".join(
            f"{k}: {v}" for k, v in pipeline_params.items()
        )

    # Carrega contorno do bairro para plano de fundo se disponível
    bg_bairro_gdf = None
    resolved_bairro_path = (
        bairro_gpkg_path
        or (pipeline_params.get("bairro_gpkg_path") if pipeline_params else None)
        or (pipeline_params.get("bairro_gpkg") if pipeline_params else None)
    )
    if resolved_bairro_path:
        b_p = Path(resolved_bairro_path)
        if b_p.exists():
            try:
                bg_bairro_gdf = gpd.read_file(b_p).to_crs(DEFAULT_CRS)
                logger.debug(f"[image_exporter] Contorno do bairro carregado para fundo: {b_p.name}")
            except Exception as e:
                logger.warning(
                    f"[image_exporter] Falha ao carregar vetor do bairro ({b_p}): {e}"
                )

    # Carrega contorno de calçadas para plano de fundo se disponível
    bg_calcada_gdf = None
    resolved_calcada_path = (
        (pipeline_params.get("calcada_gpkg_path") if pipeline_params else None)
        or (pipeline_params.get("calcada_gpkg") if pipeline_params else None)
    )
    if resolved_calcada_path:
        c_p = Path(resolved_calcada_path)
        if c_p.exists():
            try:
                bg_calcada_gdf = gpd.read_file(c_p).to_crs(DEFAULT_CRS)
                logger.debug(f"[image_exporter] Vetor de calçadas carregado para fundo: {c_p.name}")
            except Exception as e:
                logger.debug(f"[image_exporter] Falha ao carregar vetor de calçadas ({c_p}): {e}")

    spec_idx = (
        pipeline_params.get("spectral_index") if pipeline_params else None
    ) or "NDVI"
    spec_idx = str(spec_idx).upper()

    # 0. Etapa 1: Cobertura Vegetal do Índice de Referência Normalizado (Cena Completa)
    ref_raster_str = pipeline_params.get("raster_tif_path") if pipeline_params else None
    ref_raster_path = Path(ref_raster_str) if ref_raster_str else None
    if not ref_raster_path or not ref_raster_path.exists():
        indices_dir = get_stage_output_dir("indices") / municipio_slug
        candidates = list(indices_dir.glob(f"*_{spec_idx}_NORMALIZADO.tif"))
        if candidates:
            ref_raster_path = candidates[0]

    if ref_raster_path and ref_raster_path.exists():
        out_png = img_dir / f"{municipio_slug}_etapa1_{spec_idx.lower()}.png"
        rendered_images[f"etapa1_{spec_idx.lower()}"] = export_raster_to_image(
            ref_raster_path,
            out_png,
            f"Etapa 1: Cobertura Vegetal de Referência ({spec_idx}) — {municipio_slug.upper()}",
            cmap=COLOR_PALETTES.get("etapa1", "RdYlGn"),
            cbar_label=f"Índice {spec_idx}",
            municipio_slug=municipio_slug,
            spectral_index=spec_idx,
            bg_bairro_gdf=bg_bairro_gdf,
        )

    idx_l = spec_idx.lower()

    # 1. Etapa 2: Pixels Vagos
    pixels_vagos_gpkg = get_artifact_path(
        stage="vagos",
        municipio_slug=municipio_slug,
        spectral_index=spec_idx,
    )
    if pixels_vagos_gpkg.exists():
        gdf = gpd.read_file(pixels_vagos_gpkg)
        out_png = img_dir / f"{municipio_slug}_etapa2_{idx_l}_pixels_vagos.png"
        res_map = export_vector_gdf_to_image(
            gdf,
            out_png,
            f"Etapa 2: Pixels Vagos Consolidados ({spec_idx}) — {municipio_slug.upper()}",
            municipio_slug=municipio_slug,
            bg_bairro_gdf=bg_bairro_gdf,
        )
        rendered_images[f"etapa2_{idx_l}_pixels_vagos"] = res_map
        rendered_images["etapa2_pixels_vagos"] = res_map

    # 2. Etapa 2: GeoTIFF de Índice de Vegetação Mascarado (NDVI, SAVI, OSAVI, MSAVI)
    veg_tif = (
        get_stage_output_dir("vagos") / f"{idx_l}_mascarado_{municipio_slug}.tif"
    )
    if veg_tif.exists():
        out_png = img_dir / f"{municipio_slug}_etapa2_{idx_l}_mascarado.png"
        res_map = export_raster_to_image(
            veg_tif,
            out_png,
            f"Etapa 2: Cobertura Vegetal {spec_idx} Mascarada — {municipio_slug.upper()}",
            cmap=COLOR_PALETTES.get(idx_l, COLOR_PALETTES["ndvi"]),
            cbar_label=f"Índice {spec_idx}",
            municipio_slug=municipio_slug,
            spectral_index=spec_idx,
            bg_bairro_gdf=bg_bairro_gdf,
        )
        rendered_images[f"etapa2_{idx_l}_mascarado"] = res_map

    # 3. Etapa 2 Extra: Mapa de Calor de Prioridade Térmica (PI)
    priority_tif = (
        get_stage_output_dir("vagos")
        / f"mapa_prioridade_arborizacao_{municipio_slug}_{idx_l}.tif"
    )
    if priority_tif.exists():
        out_png = img_dir / f"{municipio_slug}_etapa2_{idx_l}_prioridade_termica.png"
        res_map = export_raster_to_image(
            priority_tif,
            out_png,
            f"Mapa Diagnóstico: Índice de Prioridade de Arborização ({spec_idx}) — {municipio_slug.upper()}",
            cmap=COLOR_PALETTES["priority"],
            vmin=0.0,
            vmax=1.0,
            cbar_label="Prioridade (PI 0.0 a 1.0)",
            municipio_slug=municipio_slug,
            bg_bairro_gdf=bg_bairro_gdf,
        )
        rendered_images[f"etapa2_{idx_l}_prioridade_termica"] = res_map
        rendered_images["prioridade_termica"] = res_map

    # 4. Etapa 3: Métrica Espacial (ME_p)
    me_gpkg = get_artifact_path(
        stage="metrica",
        municipio_slug=municipio_slug,
        spectral_index=spec_idx,
    )
    if me_gpkg.exists():
        gdf = gpd.read_file(me_gpkg)
        out_png = img_dir / f"{municipio_slug}_etapa3_{idx_l}_metrica_espacial.png"
        res_map = export_vector_gdf_to_image(
            gdf,
            out_png,
            f"Etapa 3: Métrica Espacial de Aptidão (ME_p / {spec_idx}) — {municipio_slug.upper()}",
            column="me_p",
            cmap=COLOR_PALETTES["spatial_metric"],
            cbar_label="Métrica Espacial ME_p (0 a 100)",
            municipio_slug=municipio_slug,
            bg_bairro_gdf=bg_bairro_gdf,
        )
        rendered_images[f"etapa3_{idx_l}_metrica_espacial"] = res_map
        rendered_images["etapa3_metrica_espacial"] = res_map

    # 5. Etapa 4: Matriz de Decisão
    matriz_gpkg = get_artifact_path(
        stage="matriz",
        municipio_slug=municipio_slug,
        spectral_index=spec_idx,
    )
    if matriz_gpkg.exists():
        out_png = img_dir / f"{municipio_slug}_etapa4_{idx_l}_matriz_decisao.png"
        res_map = export_decision_matrix_map(
            matriz_gpkg_path=matriz_gpkg,
            output_png_path=out_png,
            title=f"Etapa 4: Matriz de Decisão e Restrições Físicas ({spec_idx}) — {municipio_slug.upper()}",
            municipio_slug=municipio_slug,
            bg_bairro_gdf=bg_bairro_gdf,
            bg_calcada_gdf=bg_calcada_gdf,
            note=params_note,
        )
        rendered_images[f"etapa4_{idx_l}_matriz_decisao"] = res_map
        rendered_images["etapa4_matriz_decisao"] = res_map

    # 6. Etapa 5: Seleção de Espécies (inclui observação dos parâmetros na parte inferior)
    especies_gpkg = get_artifact_path(
        stage="especies",
        municipio_slug=municipio_slug,
        spectral_index=spec_idx,
    )
    if especies_gpkg.exists():
        out_png = img_dir / f"{municipio_slug}_etapa5_{idx_l}_especies_selecionadas.png"
        res_map = export_species_selection_map(
            especies_gpkg_path=especies_gpkg,
            output_png_path=out_png,
            title=f"Etapa 5: Espécies Arbóreas Nativas Recomendadas ({spec_idx}) — {municipio_slug.upper()}",
            municipio_slug=municipio_slug,
            bg_bairro_gdf=bg_bairro_gdf,
            bg_calcada_gdf=bg_calcada_gdf,
            note=params_note,
        )
        rendered_images[f"etapa5_{idx_l}_especies_selecionadas"] = res_map
        rendered_images["etapa5_especies_selecionadas"] = res_map

    # 7. Novos Artefatos: Painéis Comparativos Multi-Área com Escala Global Compartilhada (Etapas 2 a 5)
    # Executado apenas quando explicitamente solicitado (--export-comparatives ou ARBO_EXPORT_COMPARATIVES=true)
    if export_comparatives and export_enabled:
        comp_maps = export_all_comparative_stage_maps(
            export_enabled=export_enabled, spectral_index=spec_idx
        )
        rendered_images.update(comp_maps)

    return rendered_images


# Registro Dinâmico de Configurações das Etapas para Painéis Comparativos Multi-Área
STAGE_COMPARATIVE_CONFIGS: Dict[str, Dict[str, object]] = {
    "etapa2_pixels_vagos": {
        "title": "Painel Comparativo: Pixels Vagos Consolidados (Etapa 2) — ES",
        "subfolder": OUTPUT_SUBDIR_VAGOS,
        "stage": "vagos",
        "file_pattern": "pixels_vagos_{slug}_{idx}.gpkg",
        "type": "vector",
        "column": None,
        "cmap": "viridis",
        "shared_colorbar": False,
        "cbar_label": None,
        "output_filename": "comparativo_etapa2_{idx}_pixels_vagos.png",
        "mode": "global",
    },
    "etapa2_ndvi_mascarado": {
        "title": "Painel Comparativo: Cobertura Vegetal Mascarada (Etapa 2) — ES",
        "subfolder": OUTPUT_SUBDIR_VAGOS,
        "file_pattern": "{idx}_mascarado_{slug}.tif",
        "type": "raster",
        "cmap": COLOR_PALETTES["ndvi"],
        "shared_colorbar": True,
        "cbar_label": "Índice de Vegetação Mascarado",
        "output_filename": "comparativo_etapa2_{idx}_mascarado.png",
        "mode": "global",
    },
    "prioridade_termica": {
        "title": "Painel Comparativo: Índice de Prioridade de Arborização (PI) — ES",
        "subfolder": OUTPUT_SUBDIR_VAGOS,
        "file_pattern": "mapa_prioridade_arborizacao_{slug}_{idx}.tif",
        "type": "raster",
        "cmap": COLOR_PALETTES["priority"],
        "shared_colorbar": True,
        "cbar_label": "Prioridade (PI: 0.0 a 1.0)",
        "output_filename": "comparativo_etapa2_{idx}_prioridade_termica.png",
        "mode": "fixed",
        "vmin": 0.0,
        "vmax": 1.0,
    },
    "etapa3_metrica_espacial": {
        "title": "Painel Comparativo: Métrica Espacial de Aptidão ME_p (Etapa 3) — ES",
        "subfolder": OUTPUT_SUBDIR_METRICA,
        "stage": "metrica",
        "file_pattern": "metrica_espacial_{slug}_{idx}.gpkg",
        "type": "vector",
        "column": "me_p",
        "cmap": COLOR_PALETTES["spatial_metric"],
        "shared_colorbar": True,
        "cbar_label": "Métrica Espacial ME_p (0 a 100)",
        "output_filename": "comparativo_etapa3_{idx}_metrica_espacial.png",
        "mode": "global",
    },
    "etapa4_matriz_decisao": {
        "title": "Painel Comparativo: Matriz de Decisão e Aptidão Física (Etapa 4) — ES",
        "subfolder": OUTPUT_SUBDIR_MATRIZ,
        "stage": "matriz",
        "file_pattern": "matriz_decisao_{slug}_{idx}.gpkg",
        "type": "vector",
        "layer": "centroides_avaliados",
        "column": "me_p",
        "cmap": "RdYlGn",
        "shared_colorbar": True,
        "cbar_label": "Aptidão Pós-Matriz (ME_p: 0 Inapto, >0 Apto)",
        "output_filename": "comparativo_etapa4_{idx}_matriz_decisao.png",
        "mode": "global",
    },
    "etapa5_especies_selecionadas": {
        "title": "Painel Comparativo: Espécies Arbóreas Nativas Recomendadas (Etapa 5) — ES",
        "subfolder": OUTPUT_SUBDIR_ESPECIES,
        "stage": "especies",
        "file_pattern": "especies_selecionadas_{slug}_{idx}.gpkg",
        "type": "vector",
        "column": "especie_recomendada",
        "cmap": COLOR_PALETTES["species_qualitative"],
        "shared_colorbar": False,
        "cbar_label": "Espécies Recomendadas",
        "output_filename": "comparativo_etapa5_{idx}_especies_selecionadas.png",
        "mode": "global",
    },
}

STAGE_KEY_ALIASES: Dict[str, str] = {
    "pixels_vagos": "etapa2_pixels_vagos",
    "ndvi": "etapa2_ndvi_mascarado",
    "ndvi_mascarado": "etapa2_ndvi_mascarado",
    "prioridade": "prioridade_termica",
    "prioridade_termica": "prioridade_termica",
    "metrica": "etapa3_metrica_espacial",
    "metrica_espacial": "etapa3_metrica_espacial",
    "matriz": "etapa4_matriz_decisao",
    "matriz_decisao": "etapa4_matriz_decisao",
    "especies": "etapa5_especies_selecionadas",
    "especies_selecionadas": "etapa5_especies_selecionadas",
}


def export_comparative_multiarea_map(
    stage_key: str = "etapa3_metrica_espacial",
    export_enabled: bool = True,
    output_dir: Optional[Path] = None,
    mode: Optional[str] = None,
    vmin: Optional[float] = None,
    vmax: Optional[float] = None,
    a4_format: bool = True,
    orientation: Literal["landscape", "portrait"] = "landscape",
    dpi: int = 300,
    decimals: int = 2,
    format_pt_br: bool = True,
    spectral_index: Optional[str] = "NDVI",
) -> Optional[str]:
    """
    Gera dinamicamente um artefato cartográfico comparativo multi-área para qualquer etapa do pipeline,
    padronizado no formato ISO 216 A4 (paisagem/retrato) com subplots estritamente quadrados (1:1)
    e escala global compartilhada (EnvironmentalMapScale e MapCollection).

    Formatos de exportação gerados simultaneamente: PNG (300 DPI), PDF vetorial e SVG.
    """
    if not export_enabled or not EXPORT_MAP_IMAGES:
        return None

    from src.visualization.map_scale import MapCollection

    resolved_key = STAGE_KEY_ALIASES.get(stage_key, stage_key)
    if resolved_key not in STAGE_COMPARATIVE_CONFIGS:
        logger.warning(
            f"[image_exporter] Etapa desconhecida '{stage_key}'. "
            f"Opções disponíveis: {list(STAGE_COMPARATIVE_CONFIGS.keys())}"
        )
        return None

    cfg = STAGE_COMPARATIVE_CONFIGS[resolved_key]
    target_dir = output_dir or get_stage_output_dir("imagens")
    target_dir.mkdir(parents=True, exist_ok=True)
    stage_subfolder = str(cfg["subfolder"])

    municipio_specs = [
        {"slug": "saomateus_litoraneo", "aliases": ["saomateus_litoraneo", "saomateus", "sao_mateus"], "title": "Bairro Litorâneo — São Mateus"},
        {"slug": "colatina_saosilvano", "aliases": ["colatina_saosilvano", "colatina"], "title": "Bairro São Silvano — Colatina"},
        {"slug": "linhares_shell", "aliases": ["linhares_shell", "linhares"], "title": "Bairro Shell — Linhares"},
        {"slug": "vitoria_ilhadofrade", "aliases": ["vitoria_ilhadofrade", "vitoria"], "title": "Ilha do Frade — Vitória"},
    ]

    scale_mode = mode or cfg.get("mode", "global")
    scale_vmin = vmin if vmin is not None else cfg.get("vmin")
    scale_vmax = vmax if vmax is not None else cfg.get("vmax")

    collection = MapCollection(
        name=cfg["title"],
        cmap=cfg.get("cmap", "viridis"),
        mode=scale_mode,
        vmin=scale_vmin,
        vmax=scale_vmax,
    )

    idx_l = spectral_index.lower() if spectral_index else "ndvi"
    stage_ident = cfg.get("stage")

    found_any = False
    for spec in municipio_specs:
        slug = spec["slug"]
        title = spec["title"]
        file_path = None
        for cand_slug in spec["aliases"]:
            # 1. Busca prioritária nas pastas de execução recente (datetime_location)
            matching_runs = sorted(OUTPUT_DIR.glob(f"*_{cand_slug}"), reverse=True)
            for r_dir in matching_runs:
                if not r_dir.is_dir():
                    continue
                if stage_ident:
                    cand_file = get_artifact_path(
                        stage=str(stage_ident),
                        municipio_slug=cand_slug,
                        spectral_index=idx_l,
                        base_dir=r_dir,
                    )
                else:
                    cand_sub = get_stage_output_dir(stage_subfolder, base_dir=r_dir)
                    cand_file = cand_sub / str(cfg["file_pattern"]).format(
                        slug=cand_slug, idx=idx_l
                    )
                if cand_file.exists():
                    file_path = cand_file
                    break

            if file_path and file_path.exists():
                break

            # 2. Busca na pasta de saída base (OUTPUT_DIR / subfolder)
            if stage_ident:
                candidate = get_artifact_path(
                    stage=str(stage_ident),
                    municipio_slug=cand_slug,
                    spectral_index=idx_l,
                )
            else:
                candidate = get_stage_output_dir(stage_subfolder) / str(cfg["file_pattern"]).format(
                    slug=cand_slug, idx=idx_l
                )
            if candidate.exists():
                file_path = candidate
                break

        if file_path and file_path.exists():
            try:
                if cfg["type"] == "raster":
                    collection.add_map(
                        map_or_name=slug,
                        data=file_path,
                        title=title,
                    )
                    found_any = True
                elif cfg["type"] == "vector":
                    layer_name = cfg.get("layer")
                    if layer_name:
                        gdf = gpd.read_file(file_path, layer=layer_name)
                    else:
                        gdf = gpd.read_file(file_path)
                    if not gdf.empty:
                        col = cfg.get("column")
                        if col and col not in gdf.columns:
                            fallback_cols = ["especie_recomendada", "nome_popular", "especie_ideal", "me_p"]
                            for fc in fallback_cols:
                                if fc in gdf.columns:
                                    col = fc
                                    break
                        collection.add_map(
                            map_or_name=slug,
                            data=gdf,
                            title=title,
                            column=col,
                        )
                        found_any = True
            except Exception as e:
                logger.warning(
                    f"[image_exporter] Falha ao carregar '{file_path}' para painel comparativo: {e}"
                )

    if not found_any:
        return None

    out_filename = cfg["output_filename"]
    if "{idx}" in out_filename:
        out_filename = out_filename.format(idx=idx_l)
    out_base = target_dir / out_filename

    num_maps = len(collection.maps)
    ncols = 2 if num_maps > 1 else 1

    collection.plot_grid(
        ncols=ncols,
        a4_format=a4_format,
        orientation=orientation,
        main_title=cfg["title"],
        shared_colorbar=cfg.get("shared_colorbar", True),
        cbar_label=cfg.get("cbar_label") or "Valor",
        format_pt_br=format_pt_br,
        decimals=decimals,
        explicit_min_max=True,
        dpi=dpi,
        output_path=out_base,
    )

    logger.info(
        f"[image_exporter] Painel comparativo A4 dinâmico gerado com sucesso: {out_base}"
    )
    return str(out_base)


def export_all_comparative_stage_maps(
    stages: Optional[List[str]] = None,
    export_enabled: bool = True,
    output_dir: Optional[Path] = None,
    dpi: int = 300,
    spectral_index: Optional[str] = "NDVI",
) -> Dict[str, str]:
    """
    Varre e exporta dinamicamente todos os painéis comparativos multi-área disponíveis (Etapas 2 a 5).
    """
    if not export_enabled or not EXPORT_MAP_IMAGES:
        return {}

    target_stages = stages or list(STAGE_COMPARATIVE_CONFIGS.keys())
    results: Dict[str, str] = {}

    for stage in target_stages:
        res = export_comparative_multiarea_map(
            stage_key=stage,
            export_enabled=export_enabled,
            output_dir=output_dir,
            dpi=dpi,
            spectral_index=spectral_index,
        )
        if res:
            results[f"comparativo_{stage}"] = res

    return results


def export_comparative_multiarea_metric_map(
    export_enabled: bool = True,
    output_dir: Optional[Path] = None,
    mode: str = "global",
    vmin: Optional[float] = None,
    vmax: Optional[float] = None,
    spectral_index: Optional[str] = "NDVI",
) -> Optional[str]:
    """Alias retrocompatível para export_comparative_multiarea_map(stage_key='etapa3_metrica_espacial')."""
    return export_comparative_multiarea_map(
        stage_key="etapa3_metrica_espacial",
        export_enabled=export_enabled,
        output_dir=output_dir,
        mode=mode,
        vmin=vmin,
        vmax=vmax,
        spectral_index=spectral_index,
    )
