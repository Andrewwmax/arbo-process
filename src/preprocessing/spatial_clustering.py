"""
Módulo spatial_clustering.py: Agrupamento espacial por densidade (DBSCAN) e consolidação de covas.
"""

from typing import Optional
import numpy as np
import geopandas as gpd
from sklearn.cluster import DBSCAN
from shapely.geometry import Point

from src.config import DBSCAN_RADIUS_M
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def cluster_vacant_centroids(
    centroids_gdf: gpd.GeoDataFrame,
    eps: float = DBSCAN_RADIUS_M,
    min_samples: int = 1,
) -> gpd.GeoDataFrame:
    """
    Aplica o algoritmo DBSCAN sobre o conjunto de centroides de pixels vagos para agrupar
    pontos próximos em um raio espacial de eps metros (padrão 20.0m).
    """
    if centroids_gdf is None or centroids_gdf.empty:
        return centroids_gdf

    result_gdf = centroids_gdf.copy()
    coords = np.array([(geom.x, geom.y) for geom in result_gdf.geometry])

    logger.info(f"[DBSCAN] Agrupando {len(result_gdf)} pixels vagos em um raio espacial de {eps}m...")
    dbscan = DBSCAN(eps=eps, min_samples=min_samples, metric="euclidean")
    cluster_labels = dbscan.fit_predict(coords)

    result_gdf["cluster_id"] = cluster_labels
    num_clusters = len(set(cluster_labels) - {-1})
    logger.info(f"[DBSCAN] Identificados {num_clusters} clusters espaciais.")
    return result_gdf


def consolidate_cluster_representatives(
    centroids_gdf: gpd.GeoDataFrame,
    min_distance: float = DBSCAN_RADIUS_M,
) -> gpd.GeoDataFrame:
    """
    Consolida centroides candidatos de cova garantindo um espaçamento mínimo estrito de min_distance (ex: 20.0m)
    entre cada árvore através de amostragem espacial por supressão de vizinhança.
    """
    if centroids_gdf is None or centroids_gdf.empty:
        return centroids_gdf

    # Ordena pontos por maior largura de calçada L_c e menor NDVI
    sort_cols = [col for col in ["largura_calcada_m", "ndvi"] if col in centroids_gdf.columns]
    ascending_flags = [False, True][:len(sort_cols)]
    
    if sort_cols:
        gdf_sorted = centroids_gdf.sort_values(by=sort_cols, ascending=ascending_flags).copy()
    else:
        gdf_sorted = centroids_gdf.copy()

    selected_rows = []
    selected_coords = []

    coords = np.array([(geom.x, geom.y) for geom in gdf_sorted.geometry])
    rows_list = gdf_sorted.to_dict("records")

    for i, pt_coord in enumerate(coords):
        if not selected_coords:
            selected_coords.append(pt_coord)
            selected_rows.append(rows_list[i])
        else:
            dists = np.linalg.norm(np.array(selected_coords) - pt_coord, axis=1)
            if np.min(dists) >= min_distance:
                selected_coords.append(pt_coord)
                selected_rows.append(rows_list[i])

    consolidated_gdf = gpd.GeoDataFrame(selected_rows, crs=centroids_gdf.crs)
    logger.runtime(
        f"[Consolidação Espacial] {len(centroids_gdf)} pixels vagos reduzidos para "
        f"{len(consolidated_gdf)} covas consolidadas com espaçamento mínimo estrito de {min_distance}m."
    )
    return consolidated_gdf
