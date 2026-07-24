import os
from pathlib import Path
import pytest
import geopandas as gpd
import pandas as pd
from src.preprocessing.candidate_mask import filter_vacant_centroids
from src.metrics.spatial_metric import calculate_spatial_metric_value
from src.decision_matrix.buffers_exclusion import generate_exclusion_buffers, apply_decision_matrix_exclusions
from src.species_selection.botanical_engine import select_best_species_for_centroids


def test_integration_pipeline_colatina():
    base_dir = Path("/mnt/01969D9544CEF769/GDRIVE/Momentum/03_Dados_e_Bases")
    species_path = base_dir / "03_Atributos_Ecologicos" / "colatina" / "colatina_especies.csv"
    if not species_path.exists():
        species_path = base_dir / "03_Atributos_Ecologicos" / "colatina_especies.csv"
    
    assert species_path.exists()
    df_species = pd.read_csv(species_path)
    assert not df_species.empty
    
    centroids_gdf = gpd.GeoDataFrame(
        {
            "ndvi": [0.1],
            "largura_calcada_m": [2.5],
            "d_p": [6.0],
            "d_re": [4.0],
            "d_tubulacao": [10.0],
            "d_bueiro": [10.0],
        },
        geometry=gpd.points_from_xy([320000], [7840000]),
        crs="EPSG:31984",
    )
    
    vagos_gdf = filter_vacant_centroids(centroids_gdf)
    vagos_gdf["me_p"] = [calculate_spatial_metric_value(2.5, 6.0, 4.0, collisions=[1, 1, 1])]
    
    evaluated_gdf = apply_decision_matrix_exclusions(vagos_gdf, {})
    final_gdf = select_best_species_for_centroids(evaluated_gdf, df_species)
    
    assert final_gdf.loc[0, "especie_ideal"] is not None
