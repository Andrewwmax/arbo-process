"""
Orquestrador de Exportação de Mapas em Imagem (map_exporter).

Renderiza e exporta imagens de alta resolução (PNG 300 DPI) para cada etapa
do modelo de arborização urbana sem alterar os arquivos vetoriais ou matriciais de origem.
"""

from pathlib import Path
from typing import Optional, Dict, Any
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from rasterio.plot import show

from src.config import get_output_dir, EXPORT_MAP_IMAGES
from src.logs.the_logger import get_app_logger
from src.visualization.map_styles import MAP_RENDER_CONFIG, COLOR_PALETTES, VECTOR_STYLES

logger = get_app_logger()


def get_image_output_dir() -> Path:
    """Retorna o diretório 05_Imagens_Artefatos dentro de 02_Outputs_Produtos/."""
    return get_output_dir("05_Imagens_Artefatos")


def export_vector_gdf_to_image(
    gdf: gpd.GeoDataFrame,
    output_png_path: Path,
    title: str,
    column: Optional[str] = None,
    cmap: str = "viridis",
    legend: bool = True,
    bg_gdf: Optional[gpd.GeoDataFrame] = None,
    note: Optional[str] = None,
) -> str:
    """
    Renderiza um GeoDataFrame como mapa vetorial PNG de alta qualidade.
    """
    fig, ax = plt.subplots(figsize=MAP_RENDER_CONFIG["figsize"], dpi=MAP_RENDER_CONFIG["dpi"])
    ax.set_facecolor(MAP_RENDER_CONFIG["bg_color"])

    if bg_gdf is not None and not bg_gdf.empty:
        bg_gdf.plot(
            ax=ax,
            color=VECTOR_STYLES["sidewalk"]["color"],
            linewidth=VECTOR_STYLES["sidewalk"]["linewidth"],
            alpha=VECTOR_STYLES["sidewalk"]["alpha"],
            label=VECTOR_STYLES["sidewalk"]["label"],
        )

    if not gdf.empty:
        if column and column in gdf.columns:
            gdf.plot(
                ax=ax,
                column=column,
                cmap=cmap,
                legend=legend,
                markersize=VECTOR_STYLES["vacant_centroid"]["markersize"],
                alpha=VECTOR_STYLES["vacant_centroid"]["alpha"],
            )
        else:
            gdf.plot(
                ax=ax,
                color=VECTOR_STYLES["vacant_centroid"]["color"],
                markersize=VECTOR_STYLES["vacant_centroid"]["markersize"],
                edgecolor=VECTOR_STYLES["vacant_centroid"]["edgecolor"],
                alpha=VECTOR_STYLES["vacant_centroid"]["alpha"],
            )

    ax.set_title(title, fontsize=MAP_RENDER_CONFIG["title_fontsize"], fontweight="bold", pad=15)
    ax.set_axis_off()

    if note:
        fig.text(
            0.5,
            0.01,
            note,
            ha="center",
            va="bottom",
            fontsize=8,
            style="italic",
            color="#2c3e50",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#f8f9fa", edgecolor="#bdc3c7", alpha=0.9),
        )

    plt.tight_layout()

    output_png_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_png_path, dpi=MAP_RENDER_CONFIG["dpi"], bbox_inches="tight", facecolor="white")
    plt.close(fig)

    logger.info(f"[image_exporter] Imagem PNG exportada com sucesso: {output_png_path}")
    return str(output_png_path)


def export_raster_to_image(
    raster_path: Path,
    output_png_path: Path,
    title: str,
    cmap: str = "YlGn",
    vmin: Optional[float] = None,
    vmax: Optional[float] = None,
) -> str:
    """
    Renderiza um raster GeoTIFF como mapa PNG.
    """
    if not raster_path.exists():
        logger.warning(f"[image_exporter] Raster não encontrado para exportação: {raster_path}")
        return ""

    with rasterio.open(raster_path) as src:
        arr = src.read(1)
        fig, ax = plt.subplots(figsize=MAP_RENDER_CONFIG["figsize"], dpi=MAP_RENDER_CONFIG["dpi"])
        ax.set_facecolor(MAP_RENDER_CONFIG["bg_color"])

        # Mascarar nodata / NaNs
        arr_masked = np.ma.masked_invalid(arr)
        if src.nodata is not None:
            arr_masked = np.ma.masked_equal(arr_masked, src.nodata)

        im = ax.imshow(arr_masked, cmap=cmap, vmin=vmin, vmax=vmax)
        plt.colorbar(im, ax=ax, fraction=0.036, pad=0.04)

        ax.set_title(title, fontsize=MAP_RENDER_CONFIG["title_fontsize"], fontweight="bold", pad=15)
        ax.set_axis_off()
        plt.tight_layout()

        output_png_path.parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(output_png_path, dpi=MAP_RENDER_CONFIG["dpi"], bbox_inches="tight", facecolor="white")
        plt.close(fig)

    logger.info(f"[image_exporter] Imagem raster PNG exportada com sucesso: {output_png_path}")
    return str(output_png_path)


def export_all_pipeline_stage_maps(
    municipio_slug: str,
    export_enabled: bool = True,
    pipeline_params: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    """
    Varre os artefatos gerados no diretório 02_Outputs_Produtos/ e exporta os mapas em PNG de alta resolução.
    """
    if not export_enabled or not EXPORT_MAP_IMAGES:
        logger.info(f"[image_exporter] Exportação de mapas desativada (--no-export). Pulando renderização.")
        return {}

    img_dir = get_image_output_dir()
    rendered_images: Dict[str, str] = {}

    params_note = None
    if pipeline_params:
        params_note = "Parâmetros Utilizados na Simulação: " + " | ".join(
            f"{k}: {v}" for k, v in pipeline_params.items()
        )

    # 1. Etapa 2: Pixels Vagos
    pixels_vagos_gpkg = get_output_dir("01_Pixels_Vagos") / f"pixels_vagos_{municipio_slug}.gpkg"
    if pixels_vagos_gpkg.exists():
        gdf = gpd.read_file(pixels_vagos_gpkg)
        out_png = img_dir / f"{municipio_slug}_etapa2_pixels_vagos.png"
        rendered_images["etapa2_pixels_vagos"] = export_vector_gdf_to_image(
            gdf, out_png, f"Etapa 2: Pixels Vagos Consolidados — {municipio_slug.upper()}"
        )

    # 2. Etapa 2: GeoTIFF NDVI Mascarado
    ndvi_tif = get_output_dir("01_Pixels_Vagos") / f"ndvi_mascarado_{municipio_slug}.tif"
    if ndvi_tif.exists():
        out_png = img_dir / f"{municipio_slug}_etapa2_ndvi_mascarado.png"
        rendered_images["etapa2_ndvi_mascarado"] = export_raster_to_image(
            ndvi_tif, out_png, f"Etapa 2: Cobertura Vegetal NDVI Mascarada — {municipio_slug.upper()}", cmap=COLOR_PALETTES["ndvi"]
        )

    # 3. Etapa 2 Extra: Mapa de Calor de Prioridade Térmica (PI)
    priority_tif = get_output_dir("01_Pixels_Vagos") / f"mapa_prioridade_arborizacao_{municipio_slug}.tif"
    if priority_tif.exists():
        out_png = img_dir / f"{municipio_slug}_prioridade_termica.png"
        rendered_images["prioridade_termica"] = export_raster_to_image(
            priority_tif, out_png, f"Mapa Diagnóstico: Índice de Prioridade de Arborização (PI 0 a 1.0) — {municipio_slug.upper()}", cmap=COLOR_PALETTES["priority"], vmin=0.0, vmax=1.0
        )

    # 4. Etapa 3: Métrica Espacial (ME_p)
    me_gpkg = get_output_dir("02_Metrica_Espacial") / f"metrica_espacial_{municipio_slug}.gpkg"
    if me_gpkg.exists():
        gdf = gpd.read_file(me_gpkg)
        out_png = img_dir / f"{municipio_slug}_etapa3_metrica_espacial.png"
        rendered_images["etapa3_metrica_espacial"] = export_vector_gdf_to_image(
            gdf, out_png, f"Etapa 3: Métrica Espacial de Aptidão (ME_p) — {municipio_slug.upper()}", column="me_p", cmap=COLOR_PALETTES["spatial_metric"]
        )

    # 5. Etapa 4: Matriz de Decisão
    matriz_gpkg = get_output_dir("03_Matriz_Decisao") / f"matriz_decisao_{municipio_slug}.gpkg"
    if matriz_gpkg.exists():
        gdf = gpd.read_file(matriz_gpkg)
        out_png = img_dir / f"{municipio_slug}_etapa4_matriz_decisao.png"
        rendered_images["etapa4_matriz_decisao"] = export_vector_gdf_to_image(
            gdf, out_png, f"Etapa 4: Matriz de Decisão e Restrições Físicas — {municipio_slug.upper()}"
        )

    # 6. Etapa 5: Seleção de Espécies (inclui observação dos parâmetros na parte inferior)
    especies_gpkg = get_output_dir("04_Selecao_Especies") / f"especies_selecionadas_{municipio_slug}.gpkg"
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
        )

    return rendered_images
