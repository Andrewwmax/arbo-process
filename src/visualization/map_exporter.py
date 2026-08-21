"""
Orquestrador de Exportação de Mapas Cartográficos (map_exporter.py).

Renderiza e exporta mapas em conformidade com padrões cartográficos profissionais (PNG 300 DPI, PDF e SVG)
para artigos científicos, relatórios técnicos e apresentações.
"""

from pathlib import Path
from typing import Optional, Dict, Any, Tuple
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from rasterio.plot import show

from src.config import get_output_dir, EXPORT_MAP_IMAGES
from src.logs.the_logger import get_app_logger
from src.visualization.map_styles import (
    MAP_RENDER_CONFIG,
    NEATLINE_CONFIG,
    COLOR_PALETTES,
    VECTOR_STYLES,
    CRS_FOOTER_STRING,
    OUTPUT_FORMATS,
    ZORDER,
)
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
    """Retorna o diretório 05_Imagens_Artefatos dentro de 02_Outputs_Produtos/."""
    return get_output_dir("05_Imagens_Artefatos")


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
) -> Tuple[np.ndarray, Tuple[float, float, float, float]]:
    """Lê e plota uma camada raster GeoTIFF no eixo principal."""
    with rasterio.open(raster_path) as src:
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
        return im, bounds


def plotar_vetores(
    ax: plt.Axes,
    fig: plt.Figure,
    gdf: gpd.GeoDataFrame,
    column: Optional[str] = None,
    cmap: str = "viridis",
    cbar_label: str = "Métrica Espacial (ME_p 0 a 100)",
    bg_gdf: Optional[gpd.GeoDataFrame] = None,
) -> Tuple[float, float, float, float]:
    """Plota camadas vetoriais e gerencia barras de cores (para numéricos) e legendas (para categóricos/camadas)."""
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
                sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=vmin, vmax=vmax))
                sm._A = []
                cbar = fig.colorbar(sm, ax=ax, fraction=0.036, pad=0.04, shrink=0.8)
                cbar.set_label(cbar_label, fontsize=10, labelpad=8)
                cbar.ax.tick_params(labelsize=9)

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
            legend_elements = [
                plt.Line2D([0], [0], color=VECTOR_STYLES["sidewalk"]["color"], lw=1.5, label="Alinhamento de Calçada"),
                plt.Line2D([0], [0], marker="o", color="w", label="Cova Vaga Candidata",
                           markerfacecolor=VECTOR_STYLES["vacant_centroid"]["color"], markersize=8),
            ]
            leg = ax.legend(
                handles=legend_elements,
                loc="lower right",
                facecolor="#ffffff",
                edgecolor="#cccccc",
                framealpha=0.95,
                fontsize=9,
            )
            leg.set_zorder(ZORDER["legend"])

    bounds = tuple(gdf.total_bounds) if not gdf.empty else (0, 0, 100, 100)
    return bounds


def adicionar_colorbar(fig: plt.Figure, ax: plt.Axes, im: Any, label: str) -> None:
    """Adiciona barra de cores proporcional para dados contínuos/rasters."""
    cbar = fig.colorbar(im, ax=ax, fraction=0.036, pad=0.04, shrink=0.8)
    cbar.set_label(label, fontsize=10, labelpad=8)
    cbar.ax.tick_params(labelsize=9)


def formatar_eixos(ax: plt.Axes, bounds_utm: Tuple[float, float, float, float], title: str) -> None:
    """Aplica o título cartográfico, neatline, aspecto quadrado com 5% de margem e eixos em graus geográficos."""
    ax.set_title(title, fontsize=MAP_RENDER_CONFIG["title_fontsize"], fontweight="bold", pad=15)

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
    adicionar_neatline(ax, linewidth=NEATLINE_CONFIG["linewidth"], color=NEATLINE_CONFIG["color"])


def salvar_figura(fig: plt.Figure, output_base_path: Path) -> str:
    """
    Exporta o mapa final nos formatos PNG (300 DPI), PDF vetorial e SVG.
    """
    output_base_path.parent.mkdir(parents=True, exist_ok=True)
    base_no_ext = output_base_path.with_suffix("")

    # Exportar PNG (300 DPI)
    png_path = base_no_ext.with_suffix(".png")
    fig.savefig(png_path, dpi=MAP_RENDER_CONFIG["dpi"], bbox_inches="tight", facecolor="white")

    # Exportar PDF (Vetorial)
    pdf_path = base_no_ext.with_suffix(".pdf")
    fig.savefig(pdf_path, bbox_inches="tight", facecolor="white")

    # Exportar SVG
    svg_path = base_no_ext.with_suffix(".svg")
    fig.savefig(svg_path, bbox_inches="tight", facecolor="white")

    plt.close(fig)
    logger.info(f"[image_exporter] Artefato cartográfico exportado em PNG/PDF/SVG: {png_path}")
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
    note: Optional[str] = None,
    municipio_slug: Optional[str] = None,
) -> str:
    """
    Renderiza um GeoDataFrame seguindo o fluxo de funções cartográficas modulares.
    """
    fig, ax = configurar_figura()
    bounds = plotar_vetores(ax, fig, gdf, column=column, cmap=cmap, cbar_label=cbar_label, bg_gdf=bg_gdf)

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
) -> str:
    """
    Renderiza um raster GeoTIFF como mapa cartográfico PNG/PDF/SVG.
    """
    if not raster_path.exists():
        logger.warning(
            f"[image_exporter] Raster não encontrado para exportação: {raster_path}"
        )
        return ""

    fig, ax = configurar_figura()
    im, bounds = plotar_raster(ax, raster_path, cmap=cmap, vmin=vmin, vmax=vmax)

    adicionar_colorbar(fig, ax, im, cbar_label)
    adicionar_escala(ax)
    adicionar_rosa_dos_ventos(ax)

    if municipio_slug:
        adicionar_minimapa_contexto(fig, ax, municipio_slug, bounds)

    formatar_eixos(ax, bounds, title)
    adicionar_rodape_cartografico(fig)

    return salvar_figura(fig, output_png_path)


def export_all_pipeline_stage_maps(
    municipio_slug: str,
    export_enabled: bool = True,
    pipeline_params: Optional[Dict[str, Any]] = None,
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
        params_note = "Parâmetros da Simulação: " + " | ".join(
            f"{k}: {v}" for k, v in pipeline_params.items()
        )

    # 1. Etapa 2: Pixels Vagos
    pixels_vagos_gpkg = (
        get_output_dir("01_Pixels_Vagos") / f"pixels_vagos_{municipio_slug}.gpkg"
    )
    if pixels_vagos_gpkg.exists():
        gdf = gpd.read_file(pixels_vagos_gpkg)
        out_png = img_dir / f"{municipio_slug}_etapa2_pixels_vagos.png"
        rendered_images["etapa2_pixels_vagos"] = export_vector_gdf_to_image(
            gdf,
            out_png,
            f"Etapa 2: Pixels Vagos Consolidados — {municipio_slug.upper()}",
            municipio_slug=municipio_slug,
        )

    # 2. Etapa 2: GeoTIFF NDVI Mascarado
    ndvi_tif = (
        get_output_dir("01_Pixels_Vagos") / f"ndvi_mascarado_{municipio_slug}.tif"
    )
    if ndvi_tif.exists():
        out_png = img_dir / f"{municipio_slug}_etapa2_ndvi_mascarado.png"
        rendered_images["etapa2_ndvi_mascarado"] = export_raster_to_image(
            ndvi_tif,
            out_png,
            f"Etapa 2: Cobertura Vegetal NDVI Mascarada — {municipio_slug.upper()}",
            cmap=COLOR_PALETTES["ndvi"],
            cbar_label="Índice NDVI",
            municipio_slug=municipio_slug,
        )

    # 3. Etapa 2 Extra: Mapa de Calor de Prioridade Térmica (PI)
    priority_tif = (
        get_output_dir("01_Pixels_Vagos")
        / f"mapa_prioridade_arborizacao_{municipio_slug}.tif"
    )
    if priority_tif.exists():
        out_png = img_dir / f"{municipio_slug}_prioridade_termica.png"
        rendered_images["prioridade_termica"] = export_raster_to_image(
            priority_tif,
            out_png,
            f"Mapa Diagnóstico: Índice de Prioridade de Arborização (PI) — {municipio_slug.upper()}",
            cmap=COLOR_PALETTES["priority"],
            vmin=0.0,
            vmax=1.0,
            cbar_label="Prioridade (PI 0.0 a 1.0)",
            municipio_slug=municipio_slug,
        )

    # 4. Etapa 3: Métrica Espacial (ME_p)
    me_gpkg = (
        get_output_dir("02_Metrica_Espacial")
        / f"metrica_espacial_{municipio_slug}.gpkg"
    )
    if me_gpkg.exists():
        gdf = gpd.read_file(me_gpkg)
        out_png = img_dir / f"{municipio_slug}_etapa3_metrica_espacial.png"
        rendered_images["etapa3_metrica_espacial"] = export_vector_gdf_to_image(
            gdf,
            out_png,
            f"Etapa 3: Métrica Espacial de Aptidão (ME_p) — {municipio_slug.upper()}",
            column="me_p",
            cmap=COLOR_PALETTES["spatial_metric"],
            cbar_label="Métrica Espacial ME_p (0 a 100)",
            municipio_slug=municipio_slug,
        )

    # 5. Etapa 4: Matriz de Decisão
    matriz_gpkg = (
        get_output_dir("03_Matriz_Decisao") / f"matriz_decisao_{municipio_slug}.gpkg"
    )
    if matriz_gpkg.exists():
        gdf = gpd.read_file(matriz_gpkg)
        out_png = img_dir / f"{municipio_slug}_etapa4_matriz_decisao.png"
        rendered_images["etapa4_matriz_decisao"] = export_vector_gdf_to_image(
            gdf,
            out_png,
            f"Etapa 4: Matriz de Decisão e Restrições Físicas — {municipio_slug.upper()}",
            municipio_slug=municipio_slug,
        )

    # 6. Etapa 5: Seleção de Espécies (inclui observação dos parâmetros na parte inferior)
    especies_gpkg = (
        get_output_dir("04_Selecao_Especies")
        / f"especies_selecionadas_{municipio_slug}.gpkg"
    )
    if especies_gpkg.exists():
        gdf = gpd.read_file(especies_gpkg)
        out_png = img_dir / f"{municipio_slug}_etapa5_especies_selecionadas.png"
        rendered_images["etapa5_especies_selecionadas"] = export_vector_gdf_to_image(
            gdf,
            out_png,
            f"Etapa 5: Espécies Arbóreas Nativas Recomendadas — {municipio_slug.upper()}",
            column="nome_popular" if "nome_popular" in gdf.columns else None,
            cmap=COLOR_PALETTES["species_qualitative"],
            note=params_note,
            municipio_slug=municipio_slug,
        )

    # 7. Novo Artefato: Painel Comparativo Multi-Área com Escala Cartográfica Global Compartilhada
    comp_path = export_comparative_multiarea_metric_map(export_enabled=export_enabled)
    if comp_path:
        rendered_images["comparativo_global_metrica_espacial"] = comp_path

    return rendered_images


def export_comparative_multiarea_metric_map(
    export_enabled: bool = True,
    output_dir: Optional[Path] = None,
    mode: str = "global",
    vmin: Optional[float] = None,
    vmax: Optional[float] = None,
) -> Optional[str]:
    """
    Gera um novo artefato cartográfico comparativo consolidado em escala global compartilhada
    (EnvironmentalMapScale e MapCollection) reunindo os dados da Métrica Espacial (ME_p)
    de todas as áreas de estudo já processadas (Colatina, Linhares, São Mateus, Vitória).

    Não substitui nenhum artefato existente; adiciona o produto comparativo multi-área
    em formatos PNG (300 DPI), PDF vetorial e SVG em 05_Imagens_Artefatos/.
    """
    if not export_enabled or not EXPORT_MAP_IMAGES:
        return None

    # Importação local para evitar ciclo
    from src.visualization.map_scale import MapCollection, ScaleMode

    target_dir = output_dir or get_image_output_dir()
    me_dir = get_output_dir("02_Metrica_Espacial")

    municipio_titles = {
        "saomateus": "Bairro Litorâneo — São Mateus",
        "colatina": "Bairro São Silvano — Colatina",
        "linhares": "Bairro Shell — Linhares",
        "vitoria": "Ilha do Frade — Vitória",
    }

    collection = MapCollection(
        name="Comparativo de Métrica Espacial (ME_p) — ES",
        cmap=COLOR_PALETTES.get("spatial_metric", "viridis"),
        mode=mode,
        vmin=vmin,
        vmax=vmax,
    )

    found_any = False
    for slug, title in municipio_titles.items():
        gpkg_path = me_dir / f"metrica_espacial_{slug}.gpkg"
        if gpkg_path.exists():
            try:
                gdf = gpd.read_file(gpkg_path)
                if not gdf.empty and "me_p" in gdf.columns:
                    collection.add_map(
                        map_or_name=slug,
                        data=gdf,
                        title=title,
                        column="me_p",
                    )
                    found_any = True
            except Exception as e:
                logger.warning(f"[image_exporter] Falha ao carregar {gpkg_path} para comparativo: {e}")

    if not found_any:
        return None

    out_base = target_dir / "comparativo_metrica_espacial_escala_global.png"
    num_maps = len(collection.maps)
    ncols = 2 if num_maps > 1 else 1

    collection.plot_grid(
        ncols=ncols,
        a4_format=True,
        orientation="landscape",
        main_title="Painel Comparativo: Métrica Espacial de Aptidão (ME_p) — Áreas Metropolitanas ES",
        cbar_label="Métrica Espacial ME_p (0 a 100)",
        format_pt_br=True,
        decimals=2,
        explicit_min_max=True,
        output_path=out_base,
    )

    logger.info(f"[image_exporter] Novo artefato comparativo A4 com escala global gerado: {out_base}")
    return str(out_base)

