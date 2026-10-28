"""
Módulo de Pre-processamento e Extração da Máscara de Pixels Vagos e Centroides de Cova.

Foco na Etapa 2: Processa imagens GeoTIFF (.tif) de NDVI do CBERS-4A e vetores GPKG de calçada,
filtrando pixels vagos (NDVI < 0.3 e L_c >= 1.5m), descartando vegetação consolidada (NDVI >= 0.5)
e gerando os centroides geográficos de cova.
"""

import warnings
import os
from pathlib import Path
from typing import Optional, Union
import numpy as np
import geopandas as gpd
import rasterio
from rasterio.mask import mask as rasterio_mask
from scipy.spatial import cKDTree
from rasterio.transform import Affine
from shapely.geometry import Polygon, Point

from src.config import (
    MAX_INDEX_THRESHOLD,
    MAX_NDVI_THRESHOLD,
    MIN_SIDEWALK_WIDTH,
    IDEAL_SIDEWALK_WIDTH,
    DEFAULT_CRS,
    DEFAULT_BAND_RED,
    DEFAULT_BAND_NIR,
    MAX_SEARCH_DISTANCE_M,
    NDVI_DENSE_CANOPY_THRESHOLD,
    get_output_dir,
)
from src.logs.the_logger import get_app_logger
from src.indices.base import get_registered_index, IndexResult
from src.indices.normalization import NormalizationMethod, normalize_index_array
from src.indices.exporter import export_index_geotiff
from src.validation.schema_validator import ensure_metric_crs, sanitize_geometries

logger = get_app_logger()


def preprocess_and_normalize_spectral_raster(
    input_tif_path: Union[str, Path],
    output_dir: Union[str, Path],
    municipio_slug: str,
    spectral_index: str = "NDVI",
    red_band: int = DEFAULT_BAND_RED,
    nir_band: int = DEFAULT_BAND_NIR,
    normalization_method: str = "minmax",
    overwrite: bool = True,
) -> Path:
    """
    Pré-processa a imagem multiespectral bruta de satélite (4 bandas):
    1. Lê as bandas Vermelha (Red) e Infravermelha Próxima (NIR).
    2. Calcula o índice espectral selecionado (NDVI, SAVI, OSAVI, MSAVI).
    3. Aplica normalização padronizada [0.0, 1.0].
    4. Salva o resultado em arquivo GeoTIFF monobanda normalizado em output_dir.
    5. Retorna o Path do arquivo GeoTIFF gerado.
    
    Se o arquivo de entrada já for monobanda (1 banda pré-calculada), valida e retorna o caminho.
    """
    input_path = Path(input_tif_path)
    if not input_path.exists():
        raise FileNotFoundError(f"Imagem raster de entrada não encontrada: {input_path}")

    idx_name = spectral_index.upper()
    dest_dir = Path(output_dir) / municipio_slug
    dest_dir.mkdir(parents=True, exist_ok=True)

    output_tif = dest_dir / f"{input_path.stem}_{idx_name}_NORMALIZADO.tif"

    if output_tif.exists() and not overwrite:
        logger.info(f"[Pré-processamento] Reutilizando raster já existente: {output_tif}")
        return output_tif

    with rasterio.open(input_path) as src:
        # Se for imagem multiespectral com pelo menos as bandas Red e NIR
        if src.count >= max(red_band, nir_band):
            logger.info(
                f"[Pré-processamento] Calculando índice {idx_name} a partir do raster bruto "
                f"(Bandas {red_band} e {nir_band}): {input_path.name}"
            )
            red = src.read(red_band)
            nir = src.read(nir_band)
            profile = src.profile.copy()

            # Máscara de NoData
            nodata_val = src.nodata
            if nodata_val is not None and not np.isnan(nodata_val):
                nodata_mask = (red == nodata_val) | (nir == nodata_val) | ((red == 0) & (nir == 0))
            else:
                nodata_mask = (red == 0) & (nir == 0)

            red = np.where(nodata_mask, np.nan, red.astype(np.float64))
            nir = np.where(nodata_mask, np.nan, nir.astype(np.float64))

            idx = get_registered_index(idx_name)
            raw = idx.compute(nir=nir, red=red)
            norm = normalize_index_array(
                raw,
                method=NormalizationMethod(normalization_method),
                bounds=idx.theoretical_bounds(),
            )
            res = IndexResult(
                name=idx.name,
                full_name=idx.full_name,
                raw_array=raw,
                normalized_array=norm,
                nodata_mask=np.isnan(norm),
            )
            saved_path = export_index_geotiff(res, profile, output_tif, export_normalized=True)
            logger.info(f"[Pré-processamento Concluído] Raster normalizado salvo em: {saved_path}")
            return Path(saved_path)
        else:
            logger.info(f"[Pré-processamento] Arquivo monobanda detectado ({input_path.name}). Utilizando diretamente.")
            return input_path



def extract_sidewalk_width(geometry: Polygon) -> float:
    """
    Calcula uma estimativa da largura do segmento de calçada a partir da geometria (Polygon).

    DEPRECIADO: sem uso no pipeline principal (apenas testes). Será removido em versão futura.
    """
    warnings.warn(
        "extract_sidewalk_width está DEPRECIADO e será removido em versão futura.",
        DeprecationWarning,
        stacklevel=2,
    )
    if not isinstance(geometry, Polygon):
        geometry = geometry.convex_hull
    
    rect = geometry.minimum_rotated_rectangle
    coords = list(rect.exterior.coords)
    side_1 = Point(coords[0]).distance(Point(coords[1]))
    side_2 = Point(coords[1]).distance(Point(coords[2]))
    
    width = min(side_1, side_2)
    return round(width, 2)


def assign_local_width_from_analysis(
    centroids_gdf: gpd.GeoDataFrame,
    width_pts_gdf: gpd.GeoDataFrame,
    max_search_distance: float = MAX_SEARCH_DISTANCE_M,
) -> gpd.GeoDataFrame:
    """
    Atribui a largura local exata L_c a cada centroide candidato utilizando cKDTree sobre os pontos
    de medição gerados pelo módulo width_analysis.
    
    Aplica um raio de busca máximo (max_search_distance, padrão: 5.0m). Centroides que estejam
    além dessa distância de qualquer ponto de medição do eixo central não possuem medição local válida
    (ex: trecho de calçada não analisado ou fora do alcance), recebendo largura 0.0m para evitar
    a herança espúria de larguras de calçadas de outras ruas distantes.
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

    dists, indices = tree.query(cent_coords, distance_upper_bound=max_search_distance)
    
    assigned_widths = np.zeros(len(cent_coords), dtype=float)
    valid_mask = (dists <= max_search_distance) & (indices < len(widths))
    assigned_widths[valid_mask] = widths[indices[valid_mask]]

    result_gdf["largura_calcada_m"] = assigned_widths
    return result_gdf


def extract_vacant_centroids_from_raster_data(
    ndvi_array: np.ndarray,
    transform: Affine,
    crs: str,
    sidewalk_gdf: gpd.GeoDataFrame,
    max_ndvi: Optional[float] = None,
    max_index_threshold: Optional[float] = None,
    min_sidewalk_width: float = MIN_SIDEWALK_WIDTH,
    width_pts_gdf: Optional[gpd.GeoDataFrame] = None,
    max_search_distance: float = MAX_SEARCH_DISTANCE_M,
) -> gpd.GeoDataFrame:
    """
    Converte uma matriz numpy de vegetação e sua transformação Affine em um GeoDataFrame de Centroides.
    """
    # effective_max (MAX_INDEX_THRESHOLD = 0.30): limiar radiométrico superior que define superfícies sem vegetação
    # (pixels vagos compostos por solo exposto, pavimento ou calçada impermeabilizada)
    effective_max = (
        max_index_threshold
        if max_index_threshold is not None
        else (max_ndvi if max_ndvi is not None else MAX_INDEX_THRESHOLD)
    )
    logger.debug(f"Extraindo centroides de matriz de forma {ndvi_array.shape} com max_index < {effective_max}")
    
    # Condição física: índice vago (< effective_max) e válido radiométricamente (>= -1.0)
    valid_mask = (ndvi_array < effective_max) & (ndvi_array >= -1.0) & (~np.isnan(ndvi_array))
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
            
        cols_to_join = ["geometry"]
        if "largura_calcada_m" in sidewalk_gdf.columns:
            cols_to_join.append("largura_calcada_m")
        joined_gdf = gpd.sjoin(points_gdf, sidewalk_gdf[cols_to_join], how="inner", predicate="intersects")
        joined_gdf = joined_gdf.drop(columns=["index_right"], errors="ignore")
    else:
        joined_gdf = points_gdf

    # Se pontos de medição do width_analysis forem fornecidos, atribui a largura local exata L_c
    if width_pts_gdf is not None and not width_pts_gdf.empty:
        joined_gdf = assign_local_width_from_analysis(
            joined_gdf, width_pts_gdf, max_search_distance=max_search_distance
        )
    elif "largura_calcada_m" not in joined_gdf.columns:
        logger.warning(
            f"Coluna 'largura_calcada_m' ausente e medição de largura indisponível. "
            f"Atribuindo fallback IDEAL_SIDEWALK_WIDTH ({IDEAL_SIDEWALK_WIDTH}m)."
        )
        joined_gdf["largura_calcada_m"] = IDEAL_SIDEWALK_WIDTH

    num_total_candidates = len(joined_gdf)
    # Filtro de acessibilidade (NBR 9050): descarta calçadas estreitas com largura < min_sidewalk_width (1.50m)
    filtered_gdf = joined_gdf[joined_gdf["largura_calcada_m"] >= min_sidewalk_width].copy()
    filtered_gdf.attrs["funil_pixels_vagos"] = len(points)
    filtered_gdf.attrs["funil_sobre_calcada"] = num_total_candidates
    filtered_gdf.attrs["funil_lc_min"] = len(filtered_gdf)
    num_discarded = num_total_candidates - len(filtered_gdf)
    if num_discarded > 0:
        logger.info(
            f"Descarte de centroides por largura de calçada < {min_sidewalk_width:.2f}m "
            f"(ou sem medição próxima a <= {max_search_distance:.1f}m): "
            f"{num_discarded} pontos descartados de {num_total_candidates}."
        )
    logger.info(f"Centroides de pixels vagos extraídos: {len(filtered_gdf)} pontos candidatos.")
    return filtered_gdf


def extract_vacant_centroids_optimized(
    ndvi_array: np.ndarray,
    transform: Affine,
    crs: str,
    sidewalk_gdf: gpd.GeoDataFrame,
    max_ndvi: Optional[float] = None,
    max_index_threshold: Optional[float] = None,
    min_sidewalk_width: float = MIN_SIDEWALK_WIDTH,
    width_pts_gdf: Optional[gpd.GeoDataFrame] = None,
    max_search_distance: float = MAX_SEARCH_DISTANCE_M,
) -> gpd.GeoDataFrame:
    """
    Converte uma matriz numpy de vegetação e sua transformação Affine em um GeoDataFrame
    de Centroides de forma totalmente vetorizada (rasterio.transform.xy + gpd.points_from_xy),
    eliminando o laço Python por pixel (M1).
    """
    effective_max = (
        max_index_threshold
        if max_index_threshold is not None
        else (max_ndvi if max_ndvi is not None else MAX_INDEX_THRESHOLD)
    )
    logger.debug(f"Extraindo centroides vetorizados de matriz de forma {ndvi_array.shape} com max_index < {effective_max}")

    # Condição: índice vago (< effective_max) e válido (>= -1.0)
    valid_mask = (ndvi_array < effective_max) & (ndvi_array >= -1.0) & (~np.isnan(ndvi_array))
    rows, cols = np.where(valid_mask)

    if len(rows) == 0:
        logger.warning("Nenhum pixel vago encontrado na matriz fornecida.")
        return gpd.GeoDataFrame(columns=["ndvi", "largura_calcada_m", "geometry"], crs=crs)

    # Vetorização pura: rasterio.transform.xy + gpd.points_from_xy
    xs, ys = rasterio.transform.xy(transform, rows, cols, offset="center")
    points_gdf = gpd.GeoDataFrame(
        {"ndvi": ndvi_array[rows, cols].astype(float)},
        geometry=gpd.points_from_xy(xs, ys),
        crs=crs,
    )

    # Cruzamento com o vetor de calçadas para filtrar apenas pontos contidos nas calçadas
    if sidewalk_gdf is not None and not sidewalk_gdf.empty:
        if sidewalk_gdf.crs != points_gdf.crs:
            sidewalk_gdf = sidewalk_gdf.to_crs(points_gdf.crs)

        cols_to_join = ["geometry"]
        if "largura_calcada_m" in sidewalk_gdf.columns:
            cols_to_join.append("largura_calcada_m")
        joined_gdf = gpd.sjoin(points_gdf, sidewalk_gdf[cols_to_join], how="inner", predicate="intersects")
        joined_gdf = joined_gdf.drop(columns=["index_right"], errors="ignore")
    else:
        joined_gdf = points_gdf

    # Se pontos de medição do width_analysis forem fornecidos, atribui a largura local exata L_c
    if width_pts_gdf is not None and not width_pts_gdf.empty:
        joined_gdf = assign_local_width_from_analysis(
            joined_gdf, width_pts_gdf, max_search_distance=max_search_distance
        )
    elif "largura_calcada_m" not in joined_gdf.columns:
        logger.warning(
            f"Coluna 'largura_calcada_m' ausente e medição de largura indisponível. "
            f"Atribuindo fallback IDEAL_SIDEWALK_WIDTH ({IDEAL_SIDEWALK_WIDTH}m)."
        )
        joined_gdf["largura_calcada_m"] = IDEAL_SIDEWALK_WIDTH

    num_total_candidates = len(joined_gdf)
    filtered_gdf = joined_gdf[joined_gdf["largura_calcada_m"] >= min_sidewalk_width].copy()
    filtered_gdf.attrs["funil_pixels_vagos"] = len(rows)
    filtered_gdf.attrs["funil_sobre_calcada"] = num_total_candidates
    filtered_gdf.attrs["funil_lc_min"] = len(filtered_gdf)
    num_discarded = num_total_candidates - len(filtered_gdf)
    if num_discarded > 0:
        logger.info(
            f"Descarte de centroides por largura de calçada < {min_sidewalk_width:.2f}m "
            f"(ou sem medição próxima a <= {max_search_distance:.1f}m): "
            f"{num_discarded} pontos descartados de {num_total_candidates}."
        )
    logger.info(f"Centroides de pixels vagos extraídos (otimizado): {len(filtered_gdf)} pontos candidatos.")
    return filtered_gdf


extract_vacant_centroids_from_raster_data_optimized = extract_vacant_centroids_optimized


def process_ndvi_tif_file(
    tif_path: str,
    sidewalk_gpkg_path: Optional[str] = None,
    max_ndvi: Optional[float] = None,
    max_index_threshold: Optional[float] = None,
    min_sidewalk_width: float = MIN_SIDEWALK_WIDTH,
    width_pts_gdf: Optional[gpd.GeoDataFrame] = None,
    spectral_index: str = "NDVI",
    red_band: int = DEFAULT_BAND_RED,
    nir_band: int = DEFAULT_BAND_NIR,
    max_search_distance: float = MAX_SEARCH_DISTANCE_M,
) -> gpd.GeoDataFrame:
    """
    Lê um arquivo GeoTIFF de vegetação (.tif) via Rasterio e extrai os centroides de pixels vagos.
    Suporta tanto rasters pré-calculados (1 banda) quanto imagens multiespectrais (4 bandas Red/NIR),
    calculando o índice espectral selecionado (NDVI, SAVI, OSAVI, MSAVI).
    """
    idx_name = spectral_index.upper()
    effective_max = (
        max_index_threshold
        if max_index_threshold is not None
        else (max_ndvi if max_ndvi is not None else MAX_INDEX_THRESHOLD)
    )
    logger.info(f"Processando arquivo GeoTIFF de vegetação ({idx_name}) com limiar < {effective_max}: {tif_path}")
    
    if not os.path.exists(tif_path):
        raise FileNotFoundError(f"Arquivo raster de vegetação não encontrado: {tif_path}")
        
    sidewalk_gdf = None
    if sidewalk_gpkg_path and os.path.exists(sidewalk_gpkg_path):
        logger.info(f"Carregando camada de calçadas: {sidewalk_gpkg_path}")
        sidewalk_gdf = gpd.read_file(sidewalk_gpkg_path)
        
    with rasterio.open(tif_path) as dataset:
        raster_crs = dataset.crs.to_string() if dataset.crs else DEFAULT_CRS
        
        # Determinar se a imagem é multiespectral (>= 4 bandas) ou índice pré-calculado (1 banda)
        is_multispectral = dataset.count >= max(red_band, nir_band)

        if sidewalk_gdf is not None and not sidewalk_gdf.empty:
            sidewalk_proj = ensure_metric_crs(sanitize_geometries(sidewalk_gdf), raster_crs)
            geoms = [geom for geom in sidewalk_proj.geometry if geom is not None and not geom.is_empty]

            if not geoms:
                logger.warning("Nenhuma geometria válida de calçada encontrada após sanitização. Processando matriz completa.")
                if is_multispectral:
                    red = dataset.read(red_band)
                    nir = dataset.read(nir_band)
                    calc_idx = get_registered_index(idx_name)
                    veg_array = calc_idx.compute(nir=nir, red=red)
                else:
                    veg_array = dataset.read(1)
                transform = dataset.transform
            else:
                try:
                    effective_nodata = dataset.nodata
                    if effective_nodata is None or (isinstance(effective_nodata, float) and np.isnan(effective_nodata)):
                        if np.issubdtype(dataset.dtypes[0], np.floating):
                            effective_nodata = np.nan
                        else:
                            effective_nodata = 0

                    masked_data, masked_transform = rasterio_mask(
                        dataset, geoms, crop=True, nodata=effective_nodata
                    )
                    if is_multispectral:
                        red = masked_data[red_band - 1]
                        nir = masked_data[nir_band - 1]
                        calc_idx = get_registered_index(idx_name)
                        veg_array = calc_idx.compute(nir=nir, red=red)
                    else:
                        veg_array = masked_data[0]
                    transform = masked_transform
                except Exception as e:
                    logger.warning(
                        f"Falha no recorte mascarado do raster via calçadas ({type(e).__name__}: {e}). "
                        f"Ativando fallback de processamento sobre a matriz completa com subsequente interseção espacial."
                    )
                    if is_multispectral:
                        red = dataset.read(red_band)
                        nir = dataset.read(nir_band)
                        calc_idx = get_registered_index(idx_name)
                        veg_array = calc_idx.compute(nir=nir, red=red)
                    else:
                        veg_array = dataset.read(1)
                    transform = dataset.transform
        else:
            if is_multispectral:
                red = dataset.read(red_band)
                nir = dataset.read(nir_band)
                calc_idx = get_registered_index(idx_name)
                veg_array = calc_idx.compute(nir=nir, red=red)
            else:
                veg_array = dataset.read(1)
            transform = dataset.transform
            
        centroids_gdf = extract_vacant_centroids_optimized(
            ndvi_array=veg_array,
            transform=transform,
            crs=raster_crs,
            sidewalk_gdf=sidewalk_gdf,
            max_index_threshold=effective_max,
            min_sidewalk_width=min_sidewalk_width,
            width_pts_gdf=width_pts_gdf,
            max_search_distance=max_search_distance,
        )
        if not centroids_gdf.empty:
            centroids_gdf["indice_vegetacao"] = centroids_gdf["ndvi"]
            centroids_gdf["tipo_indice"] = idx_name
        
    return centroids_gdf


# Alias para generalização conceitual
process_vegetation_index_tif_file = process_ndvi_tif_file


def export_masked_ndvi_tif(
    tif_path: str,
    sidewalk_gpkg_path: Optional[str],
    output_tif_path: str,
    max_ndvi: Optional[float] = None,
    max_index_threshold: Optional[float] = None,
    spectral_index: str = "NDVI",
    red_band: int = 3,
    nir_band: int = 4,
) -> str:
    """
    Gera e salva a imagem raster GeoTIFF com a máscara do índice de vegetação (< max_index_threshold) e recorte de calçada,
    preservando o georreferenciamento (CRS, Affine transform, dimensões e metadados) e os valores originais.
    """
    idx_name = spectral_index.upper()
    effective_max = (
        max_index_threshold
        if max_index_threshold is not None
        else (max_ndvi if max_ndvi is not None else MAX_INDEX_THRESHOLD)
    )
    logger.info(f"Gerando GeoTIFF mascarado de vegetação ({idx_name}) com limiar < {effective_max}: {output_tif_path}")
    if not os.path.exists(tif_path):
        raise FileNotFoundError(f"Arquivo raster de vegetação não encontrado: {tif_path}")

    sidewalk_gdf = None
    if sidewalk_gpkg_path and os.path.exists(sidewalk_gpkg_path):
        sidewalk_gdf = gpd.read_file(sidewalk_gpkg_path)

    with rasterio.open(tif_path) as src:
        profile = src.profile.copy()
        is_multispectral = src.count >= max(red_band, nir_band)

        if is_multispectral:
            red = src.read(red_band)
            nir = src.read(nir_band)
            calc_idx = get_registered_index(idx_name)
            veg_array = calc_idx.compute(nir=nir, red=red)
        else:
            veg_array = src.read(1)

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
                spatial_mask = np.ones(veg_array.shape, dtype=bool)
        else:
            spatial_mask = np.ones(veg_array.shape, dtype=bool)

        vacant_condition = (veg_array < effective_max) & (veg_array >= -1.0) & (~np.isnan(veg_array))
        final_mask = vacant_condition & spatial_mask

        masked_veg = np.where(final_mask, veg_array, np.nan).astype(np.float32)

        profile.update(
            driver="GTiff",
            count=1,
            dtype=rasterio.float32,
            nodata=np.nan,
        )

        output_path = Path(output_tif_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with rasterio.open(output_path, "w", **profile) as dst:
            dst.write(masked_veg, 1)

        logger.info(f"Artefato raster GeoTIFF mascarado salvo com sucesso: {output_path}")
        return str(output_path)


# Alias para generalização conceitual
export_masked_vegetation_tif = export_masked_ndvi_tif


def filter_vacant_centroids(
    centroids_gdf: gpd.GeoDataFrame,
    max_ndvi: Optional[float] = None,
    max_index_threshold: Optional[float] = None,
    min_sidewalk_width: float = MIN_SIDEWALK_WIDTH,
) -> gpd.GeoDataFrame:
    """
    Filtra centroides de cova candidatos atendendo aos critérios de índice de vegetação e largura de calçada.

    DEPRECIADO: sem uso no pipeline principal (apenas testes). Será removido em versão futura.
    """
    warnings.warn(
        "filter_vacant_centroids está DEPRECIADO e será removido em versão futura.",
        DeprecationWarning,
        stacklevel=2,
    )
    effective_max = (
        max_index_threshold
        if max_index_threshold is not None
        else (max_ndvi if max_ndvi is not None else MAX_INDEX_THRESHOLD)
    )
    col = "indice_vegetacao" if "indice_vegetacao" in centroids_gdf.columns else "ndvi"
    filtered = centroids_gdf[
        (centroids_gdf[col] < effective_max) &
        (centroids_gdf["largura_calcada_m"] >= min_sidewalk_width)
    ].copy()
    
    return filtered


def save_candidate_centroids_artifact(
    gdf: gpd.GeoDataFrame,
    municipio_slug: str,
    output_dir: str = None,
    spectral_index: str = "NDVI",
) -> str:
    """
    Salva o artefato físico GeoPackage (.gpkg) para a Etapa 2/3.
    """
    idx_suffix = f"_{spectral_index.lower()}" if spectral_index else ""
    target_dir = Path(output_dir) if output_dir else get_output_dir("01_Pixels_Vagos")
    output_path = target_dir / f"pixels_vagos_{municipio_slug}{idx_suffix}.gpkg"
    gdf.to_file(output_path, driver="GPKG", layer="centroides_vagos")
    logger.info(f"Artefato físico salvo: {output_path}")
    return str(output_path)


def crop_raster_by_polygon(
    raster_path: Union[str, Path],
    polygon_path: Union[str, Path],
    output_path: Union[str, Path],
    crop: bool = True,
    nodata: Optional[float] = None,
    all_touched: bool = False,
) -> Path:
    """
    Recorta e mascara um raster GeoTIFF a partir de uma camada vetorial (ex: bairro_real.gpkg).
    Garante que os pixels externos ao polígono sejam preenchidos com NoData.
    Se crop=True, a extensão (bounding box) é ajustada ao envelope do polígono.
    Preserva CRS, transform espacial e metadados.
    """
    raster_path = Path(raster_path)
    polygon_path = Path(polygon_path)
    output_path = Path(output_path)

    if not raster_path.exists():
        raise FileNotFoundError(f"Raster de entrada não encontrado: {raster_path}")
    if not polygon_path.exists():
        raise FileNotFoundError(f"Vetor de polígono não encontrado: {polygon_path}")

    gdf = gpd.read_file(polygon_path)
    if gdf.empty:
        logger.warning(f"[crop_raster_by_polygon] Vetor vazio em: {polygon_path}. Copiando sem recorte.")
        import shutil
        output_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(raster_path, output_path)
        return output_path

    gdf = sanitize_geometries(gdf)

    with rasterio.open(raster_path) as src:
        # Reprojeta para o CRS do raster se necessário
        if gdf.crs is not None and src.crs is not None and gdf.crs != src.crs:
            gdf = gdf.to_crs(src.crs)

        shapes = [geom for geom in gdf.geometry if geom is not None and not geom.is_empty]
        if not shapes:
            logger.warning(f"[crop_raster_by_polygon] Nenhuma geometria válida em {polygon_path}. Copiando sem recorte.")
            import shutil
            output_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(raster_path, output_path)
            return output_path

        effective_nodata = nodata if nodata is not None else src.nodata
        if effective_nodata is None or (isinstance(effective_nodata, float) and np.isnan(effective_nodata)):
            if np.issubdtype(src.dtypes[0], np.floating):
                effective_nodata = np.nan
            else:
                effective_nodata = 0

        try:
            out_image, out_transform = rasterio_mask(
                src,
                shapes,
                crop=crop,
                nodata=effective_nodata,
                all_touched=all_touched,
            )
        except Exception as e:
            logger.warning(
                f"[crop_raster_by_polygon] Falha no mascaramento do raster ({type(e).__name__}: {e}). "
                f"Copiando raster original sem recorte como fallback."
            )
            import shutil
            output_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(raster_path, output_path)
            return output_path

        out_profile = src.profile.copy()
        out_profile.update({
            "height": out_image.shape[1],
            "width": out_image.shape[2],
            "transform": out_transform,
            "nodata": effective_nodata,
            "compress": "lzw",
        })

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(output_path, "w", **out_profile) as dst:
        dst.write(out_image)

    logger.info(
        f"[crop_raster_by_polygon] Raster recortado com sucesso por {polygon_path.name}: {output_path} "
        f"({out_image.shape[2]}x{out_image.shape[1]} px)"
    )
    return output_path


def compute_radiometric_statistics_from_raster(
    veg_raster_path: Union[str, Path],
    priority_raster_path: Optional[Union[str, Path]] = None,
    municipio_slug: Optional[str] = None,
    spectral_index: str = "MSAVI",
) -> dict:
    """
    Calcula as estatísticas radiométricas a partir de um raster GeoTIFF recortado pelo bairro:
    - total_pixels_validos
    - msavi_ndvi_medio
    - dossel_denso_pct (>= 0.50)
    - superficies_sem_vegetacao_pct (< 0.30)
    - indice_prioridade_pi_medio (se priority_raster_path fornecido)
    """
    veg_path = Path(veg_raster_path)
    if not veg_path.exists():
        raise FileNotFoundError(f"Raster de vegetação não encontrado: {veg_path}")

    with rasterio.open(veg_path) as src:
        arr = src.read(1)
        nodata = src.nodata
        valid = arr[arr != nodata] if nodata is not None else arr
        valid = valid[~np.isnan(valid)]

    if len(valid) == 0:
        logger.warning(f"Nenhum pixel válido encontrado em: {veg_path}")
        return {
            "municipio_slug": municipio_slug or "",
            "spectral_index": spectral_index,
            "total_pixels_validos": 0,
            "msavi_ndvi_medio": float("nan"),
            "dossel_denso_pct": float("nan"),
            "superficies_sem_vegetacao_pct": float("nan"),
            "indice_prioridade_pi_medio": float("nan"),
        }

    veg_mean = float(valid.mean())
    denso_pct = float((valid >= NDVI_DENSE_CANOPY_THRESHOLD).sum() / len(valid) * 100.0)
    vagos_pct = float((valid < MAX_NDVI_THRESHOLD).sum() / len(valid) * 100.0)

    prio_mean = float("nan")
    if priority_raster_path and Path(priority_raster_path).exists():
        with rasterio.open(priority_raster_path) as p_src:
            p_arr = p_src.read(1)
            p_nodata = p_src.nodata
            p_valid = p_arr[p_arr != p_nodata] if p_nodata is not None else p_arr
            p_valid = p_valid[~np.isnan(p_valid)]
            if len(p_valid) > 0:
                prio_mean = float(p_valid.mean())

    stats = {
        "municipio_slug": municipio_slug or "",
        "spectral_index": spectral_index,
        "total_pixels_validos": int(len(valid)),
        "msavi_ndvi_medio": round(veg_mean, 4),
        "dossel_denso_pct": round(denso_pct, 2),
        "superficies_sem_vegetacao_pct": round(vagos_pct, 2),
        "indice_prioridade_pi_medio": round(prio_mean, 2) if not np.isnan(prio_mean) else float("nan"),
    }
    return stats

