"""
Módulo de Pre-processamento e Extração da Máscara de Pixels Vagos e Centroides de Cova.

Foco na Etapa 2: Processa imagens GeoTIFF (.tif) de NDVI do CBERS-4A e vetores GPKG de calçada,
filtrando pixels vagos (NDVI < 0.3 e L_c >= 1.5m), descartando vegetação consolidada (NDVI >= 0.5)
e gerando os centroides geográficos de cova.
"""

import os
from pathlib import Path
from typing import Optional
import numpy as np
import geopandas as gpd
import rasterio
from rasterio.mask import mask as rasterio_mask
from rasterio.transform import Affine
from shapely.geometry import Polygon, Point

from src.config import (
    MAX_NDVI_THRESHOLD,
    MIN_SIDEWALK_WIDTH,
    DEFAULT_CRS,
    get_output_dir,
)
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def extract_sidewalk_width(geometry: Polygon) -> float:
    """
    Calcula uma estimativa da largura do segmento de calçada a partir da geometria (Polygon).
    """
    if not isinstance(geometry, Polygon):
        geometry = geometry.convex_hull
    
    rect = geometry.minimum_rotated_rectangle
    coords = list(rect.exterior.coords)
    side_1 = Point(coords[0]).distance(Point(coords[1]))
    side_2 = Point(coords[1]).distance(Point(coords[2]))
    
    width = min(side_1, side_2)
    return round(width, 2)


from scipy.spatial import cKDTree


def assign_local_width_from_analysis(centroids_gdf: gpd.GeoDataFrame, width_pts_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Atribui a largura local exata L_c a cada centroide candidato utilizando cKDTree sobre os pontos
    de medição gerados pelo módulo width_analysis.
    """
    if width_pts_gdf is None or width_pts_gdf.empty or centroids_gdf.empty:
        return centroids_gdf

    result_gdf = centroids_gdf.copy()
    if width_pts_gdf.crs != result_gdf.crs:
        width_pts_gdf = width_pts_gdf.to_crs(result_gdf.crs)

    meas_coords = np.array([(geom.x, geom.y) for geom in width_pts_gdf.geometry])
    widths = width_pts_gdf["largura_m"].values

    tree = cKDTree(meas_coords)
    cent_coords = np.array([(geom.x, geom.y) for geom in result_gdf.geometry])

    _, indices = tree.query(cent_coords)
    result_gdf["largura_calcada_m"] = widths[indices]
    return result_gdf


def extract_vacant_centroids_from_raster_data(
    ndvi_array: np.ndarray,
    transform: Affine,
    crs: str,
    sidewalk_gdf: gpd.GeoDataFrame,
    max_ndvi: float = MAX_NDVI_THRESHOLD,
    min_sidewalk_width: float = MIN_SIDEWALK_WIDTH,
    width_pts_gdf: Optional[gpd.GeoDataFrame] = None,
) -> gpd.GeoDataFrame:
    """
    Converte uma matriz numpy de NDVI e sua transformação Affine em um GeoDataFrame de Centroides.
    """
    logger.debug(f"Extraindo centroides de matriz de forma {ndvi_array.shape} com max_ndvi < {max_ndvi}")
    
    # Condição: NDVI vago (< max_ndvi) e válido (>= -1.0)
    valid_mask = (ndvi_array < max_ndvi) & (ndvi_array >= -1.0) & (~np.isnan(ndvi_array))
    rows, cols = np.where(valid_mask)
    
    if len(rows) == 0:
        logger.warning("Nenhum pixel vago encontrado na matriz fornecida.")
        return gpd.GeoDataFrame(columns=["ndvi", "largura_calcada_m", "geometry"], crs=crs)
        
    points = []
    ndvi_vals = []
    
    for r, c in zip(rows, cols):
        x, y = transform * (c + 0.5, r + 0.5)
        points.append(Point(x, y))
        ndvi_vals.append(float(ndvi_array[r, c]))
        
    points_gdf = gpd.GeoDataFrame({"ndvi": ndvi_vals}, geometry=points, crs=crs)
    
    # Cruzamento com o vetor de calçadas para filtrar apenas pontos contidos nas calçadas
    if sidewalk_gdf is not None and not sidewalk_gdf.empty:
        if sidewalk_gdf.crs != points_gdf.crs:
            sidewalk_gdf = sidewalk_gdf.to_crs(points_gdf.crs)
            
        joined_gdf = gpd.sjoin(points_gdf, sidewalk_gdf[["geometry"]], how="inner", predicate="intersects")
        joined_gdf = joined_gdf.drop(columns=["index_right"], errors="ignore")
    else:
        joined_gdf = points_gdf

    # Se pontos de medição do width_analysis forem fornecidos, atribui a largura local exata L_c
    if width_pts_gdf is not None and not width_pts_gdf.empty:
        joined_gdf = assign_local_width_from_analysis(joined_gdf, width_pts_gdf)
    elif "largura_calcada_m" not in joined_gdf.columns:
        joined_gdf["largura_calcada_m"] = 2.5

    filtered_gdf = joined_gdf[joined_gdf["largura_calcada_m"] >= min_sidewalk_width].copy()
    logger.info(f"Centroides de pixels vagos extraídos: {len(filtered_gdf)} pontos candidatos.")
    return filtered_gdf


def process_ndvi_tif_file(
    tif_path: str,
    sidewalk_gpkg_path: Optional[str] = None,
    max_ndvi: float = MAX_NDVI_THRESHOLD,
    min_sidewalk_width: float = MIN_SIDEWALK_WIDTH,
    width_pts_gdf: Optional[gpd.GeoDataFrame] = None,
) -> gpd.GeoDataFrame:
    """
    Lê um arquivo GeoTIFF real de NDVI (.tif) via Rasterio e extrai os centroides de pixels vagos.
    """
    logger.info(f"Processando arquivo GeoTIFF de NDVI: {tif_path}")
    
    if not os.path.exists(tif_path):
        raise FileNotFoundError(f"Arquivo raster NDVI não encontrado: {tif_path}")
        
    sidewalk_gdf = None
    if sidewalk_gpkg_path and os.path.exists(sidewalk_gpkg_path):
        logger.info(f"Carregando camada de calçadas: {sidewalk_gpkg_path}")
        sidewalk_gdf = gpd.read_file(sidewalk_gpkg_path)
        
    with rasterio.open(tif_path) as dataset:
        raster_crs = dataset.crs.to_string() if dataset.crs else DEFAULT_CRS
        
        if sidewalk_gdf is not None and not sidewalk_gdf.empty:
            sidewalk_proj = sidewalk_gdf.to_crs(raster_crs)
            geoms = [geom for geom in sidewalk_proj.geometry if geom.is_valid]
            
            try:
                masked_data, masked_transform = rasterio_mask(dataset, geoms, crop=True, nodata=np.nan)
                ndvi_array = masked_data[0]
                transform = masked_transform
            except Exception as e:
                logger.warning(f"Falha no recorte mascarado do raster ({e}). Processando matriz completa.")
                ndvi_array = dataset.read(1)
                transform = dataset.transform
        else:
            ndvi_array = dataset.read(1)
            transform = dataset.transform
            
        centroids_gdf = extract_vacant_centroids_from_raster_data(
            ndvi_array=ndvi_array,
            transform=transform,
            crs=raster_crs,
            sidewalk_gdf=sidewalk_gdf,
            max_ndvi=max_ndvi,
            min_sidewalk_width=min_sidewalk_width,
            width_pts_gdf=width_pts_gdf,
        )
        
    return centroids_gdf


def export_masked_ndvi_tif(
    tif_path: str,
    sidewalk_gpkg_path: Optional[str],
    output_tif_path: str,
    max_ndvi: float = MAX_NDVI_THRESHOLD,
) -> str:
    """
    Gera e salva a imagem raster GeoTIFF com a máscara de NDVI (< max_ndvi) e recorte de calçada,
    preservando o georreferenciamento (CRS, Affine transform, dimensões e metadados) e os valores originais.
    """
    logger.info(f"Gerando GeoTIFF mascarado de NDVI: {output_tif_path}")
    if not os.path.exists(tif_path):
        raise FileNotFoundError(f"Arquivo raster NDVI não encontrado: {tif_path}")

    sidewalk_gdf = None
    if sidewalk_gpkg_path and os.path.exists(sidewalk_gpkg_path):
        sidewalk_gdf = gpd.read_file(sidewalk_gpkg_path)

    with rasterio.open(tif_path) as src:
        profile = src.profile.copy()
        ndvi_array = src.read(1)
        raster_crs = src.crs.to_string() if src.crs else DEFAULT_CRS

        if sidewalk_gdf is not None and not sidewalk_gdf.empty:
            sidewalk_proj = sidewalk_gdf.to_crs(raster_crs)
            geoms = [geom for geom in sidewalk_proj.geometry if geom.is_valid]
            try:
                sidewalk_mask, _ = rasterio_mask(src, geoms, crop=False, invert=False, nodata=np.nan)
                sidewalk_array = sidewalk_mask[0]
                spatial_mask = ~np.isnan(sidewalk_array)
            except Exception as e:
                logger.warning(f"Falha ao aplicar máscara espacial de calçadas no GeoTIFF ({e}).")
                spatial_mask = np.ones(ndvi_array.shape, dtype=bool)
        else:
            spatial_mask = np.ones(ndvi_array.shape, dtype=bool)

        vacant_condition = (ndvi_array < max_ndvi) & (ndvi_array >= -1.0) & (~np.isnan(ndvi_array))
        final_mask = vacant_condition & spatial_mask

        masked_ndvi = np.where(final_mask, ndvi_array, np.nan).astype(np.float32)

        profile.update(
            driver="GTiff",
            count=1,
            dtype=rasterio.float32,
            nodata=np.nan,
        )

        output_path = Path(output_tif_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with rasterio.open(output_path, "w", **profile) as dst:
            dst.write(masked_ndvi, 1)

        logger.info(f"Artefato raster GeoTIFF mascarado salvo com sucesso: {output_path}")
        return str(output_path)


def filter_vacant_centroids(
    centroids_gdf: gpd.GeoDataFrame,
    max_ndvi: float = MAX_NDVI_THRESHOLD,
    min_sidewalk_width: float = MIN_SIDEWALK_WIDTH,
) -> gpd.GeoDataFrame:
    """
    Filtra centroides de cova candidatos atendendo aos critérios de NDVI e largura de calçada.
    """
    filtered = centroids_gdf[
        (centroids_gdf["ndvi"] < max_ndvi) &
        (centroids_gdf["largura_calcada_m"] >= min_sidewalk_width)
    ].copy()
    
    return filtered


def save_candidate_centroids_artifact(
    gdf: gpd.GeoDataFrame,
    municipio_slug: str,
    output_dir: str = None,
) -> str:
    """
    Salva o artefato físico GeoPackage (.gpkg) para a Etapa 2/3.
    """
    output_path = get_output_dir("01_Pixels_Vagos") / f"pixels_vagos_{municipio_slug}.gpkg"
    gdf.to_file(output_path, driver="GPKG", layer="centroides_vagos")
    logger.info(f"Artefato físico salvo: {output_path}")
    return str(output_path)
