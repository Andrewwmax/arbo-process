"""
Módulo da Matriz de Decisão e Geração de Buffers de Exclusão Rígida 2D/3D.

Foco na Etapa 4: Gera buffers de segurança ao redor de postes (1,5m), fiação (1,5m),
tubulações de água e esgoto (1,0m), gás subterrâneo (3,0m) e bueiros (5,0m), aplicando
os operadores binários C_i e zerando a nota ME_p de centroides em colisão.
"""

from typing import Dict, Optional
from pathlib import Path
import geopandas as gpd
from src.config import (
    get_output_dir,
)
from src.logs.the_logger import get_app_logger
from src.validation.schema_validator import sanitize_geometries

logger = get_app_logger()


def generate_exclusion_buffers(input_gdf: gpd.GeoDataFrame, buffer_radius_m: float) -> gpd.GeoDataFrame:
    """
    Gera buffers bidimensionais de segurança ao redor das geometrias de infraestrutura.
    Exige CRS métrico projetado para cálculo dimensional correto.
    """
    if input_gdf is None or input_gdf.empty:
        return gpd.GeoDataFrame(geometry=[], crs=input_gdf.crs if input_gdf is not None else None)
        
    sanitized = sanitize_geometries(input_gdf)
    if sanitized.crs is None or not sanitized.crs.is_projected:
        raise ValueError(
            f"generate_exclusion_buffers exige CRS métrico projetado, mas encontrou: '{sanitized.crs}'"
        )
    buffered_geoms = sanitized.geometry.buffer(buffer_radius_m)
    buffer_gdf = gpd.GeoDataFrame(geometry=buffered_geoms, crs=sanitized.crs)
    return buffer_gdf


def apply_decision_matrix_exclusions(
    centroids_gdf: gpd.GeoDataFrame,
    buffer_gdfs: Dict[str, gpd.GeoDataFrame],
) -> gpd.GeoDataFrame:
    """
    Executa a sobreposição espacial dos centroides com os buffers de exclusão rígida.
    Se o centroide coincidir com qualquer buffer de infraestrutura, o operador C_i correspondente
    é marcado como 0 e a nota ME_p é imediatamente zerada.
    Preserva a coluna me_p_bruto com o valor anterior às exclusões.
    """
    result_gdf = centroids_gdf.copy()
    if "me_p_bruto" not in result_gdf.columns and "me_p" in result_gdf.columns:
        result_gdf["me_p_bruto"] = result_gdf["me_p"].copy()
    
    for key, buf_gdf in buffer_gdfs.items():
        col_name = f"colisao_{key}"
        if col_name not in result_gdf.columns:
            result_gdf[col_name] = 1
            
        if buf_gdf is not None and not buf_gdf.empty:
            if buf_gdf.crs != result_gdf.crs:
                buf_gdf = buf_gdf.to_crs(result_gdf.crs)
                
            intersected_indices = gpd.sjoin(result_gdf, buf_gdf, how="inner", predicate="intersects").index.unique()
            if len(intersected_indices) > 0:
                result_gdf.loc[intersected_indices, col_name] = 0
                result_gdf.loc[intersected_indices, "me_p"] = 0.0
                
    return result_gdf


def save_decision_matrix_artifact(
    centroids_gdf: gpd.GeoDataFrame,
    buffers_dict: Dict[str, gpd.GeoDataFrame],
    municipio_slug: str,
    output_dir: Optional[str] = None,
    spectral_index: str = "NDVI",
    infra_lines_gdf: Optional[gpd.GeoDataFrame] = None,
    infra_points_gdf: Optional[gpd.GeoDataFrame] = None,
) -> str:
    """
    Salva o artefato físico GeoPackage (.gpkg) para a Etapa 4 contendo a camada de centroides
    filtrados, as camadas de buffers de exclusão e as feições físicas de infraestrutura.
    """
    idx_suffix = f"_{spectral_index.lower()}" if spectral_index else ""
    target_dir = Path(output_dir) if output_dir else get_output_dir("03_Matriz_Decisao")
    output_path = target_dir / f"matriz_decisao_{municipio_slug}{idx_suffix}.gpkg"
    
    if output_path.exists():
        try:
            output_path.unlink()
        except OSError as e:
            logger.warning(f"Não foi possível remover arquivo anterior {output_path}: {e}")

    centroids_gdf.to_file(output_path, driver="GPKG", layer="centroides_avaliados")
    
    for name, buf_gdf in buffers_dict.items():
        if buf_gdf is not None and not buf_gdf.empty:
            buf_gdf.to_file(output_path, driver="GPKG", layer=f"buffer_{name}")
            
    if infra_lines_gdf is not None and not infra_lines_gdf.empty:
        infra_lines_gdf.to_file(output_path, driver="GPKG", layer="infraestrutura_linhas")

    if infra_points_gdf is not None and not infra_points_gdf.empty:
        infra_points_gdf.to_file(output_path, driver="GPKG", layer="infraestrutura_pontos")

    logger.info(f"Artefato de Matriz de Decisão salvo: {output_path}")
    return str(output_path)


