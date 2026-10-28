"""
Módulo de Exportação Integrada de Artefatos Físicos (.gpkg e .csv).

Salva os resultados cartográficos consolidados em GeoPackage mantendo o referencial EPSG:31984
e grava tabelas alfanuméricas em CSV para auditabilidade e relatórios.
"""

import warnings
from typing import Dict
from pathlib import Path
import geopandas as gpd
import pandas as pd
from src.config import DEFAULT_CRS
from src.logs.the_logger import get_app_logger

logger = get_app_logger()


def export_final_artifacts(
    gdf: gpd.GeoDataFrame,
    municipio_slug: str,
    output_dir: str = "04_Codigo_e_Processamento/02_Outputs_Produtos/04_Selecao_Especies",
) -> Dict[str, str]:
    """
    Exporta a camada vetorial final de pontos de cova georreferenciados em GeoPackage (.gpkg)
    e a tabela alfanumérica em CSV.

    DEPRECIADO: sem uso no pipeline principal (apenas testes). Será removido em versão futura.
    """
    warnings.warn(
        "export_final_artifacts está DEPRECIADO e será removido em versão futura.",
        DeprecationWarning,
        stacklevel=2,
    )
    dir_path = Path(output_dir)
    dir_path.mkdir(parents=True, exist_ok=True)
    
    gpkg_file = dir_path / f"especies_selecionadas_{municipio_slug}.gpkg"
    csv_file = dir_path / f"especies_selecionadas_{municipio_slug}.csv"
    
    if gdf.crs is None or gdf.crs.to_string().upper() != DEFAULT_CRS.upper():
        gdf = gdf.to_crs(DEFAULT_CRS)
        
    gdf.to_file(gpkg_file, driver="GPKG", layer="covas_especies_recomendadas")
    
    df_csv = pd.DataFrame(gdf.drop(columns=["geometry"]))
    df_csv.to_csv(csv_file, index=False, encoding="utf-8-sig")
    
    return {
        "gpkg": str(gpkg_file),
        "csv": str(csv_file),
    }
