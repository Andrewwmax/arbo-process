import geopandas as gpd
import pandas as pd
import pytest
from src.config import DATA_DIR
from src.preprocessing.candidate_mask import filter_vacant_centroids
from src.metrics.spatial_metric import calculate_spatial_metric_value
from src.decision_matrix.buffers_exclusion import generate_exclusion_buffers, apply_decision_matrix_exclusions
from src.species_selection.botanical_engine import select_best_species_for_centroids


def test_integration_pipeline_sao_mateus():
    species_path = DATA_DIR / "saomateus_litoraneo" / "saomateus_especies.csv"
    if not species_path.exists():
        species_path = DATA_DIR / "saomateus_litoraneo" / "especies" / "saomateus_especies.csv"
    if not species_path.exists():
        pytest.skip(f"Dados reais de espécies não encontrados em {species_path}")
    df_species = pd.read_csv(species_path)
    assert not df_species.empty
    
    centroids_gdf = gpd.GeoDataFrame(
        {
            "ndvi": [0.1, 0.1],
            "largura_calcada_m": [2.5, 2.5],
            "d_p": [6.0, 1.0],
            "d_re": [4.0, 4.0],
            "d_tubulacao": [10.0, 10.0],
            "d_bueiro": [10.0, 10.0],
        },
        geometry=gpd.points_from_xy([365000, 365100], [7920000, 7920050]),
        crs="EPSG:31984",
    )
    
    vagos_gdf = filter_vacant_centroids(centroids_gdf)
    assert len(vagos_gdf) == 2
    
    vagos_gdf["me_p"] = [
        calculate_spatial_metric_value(row["largura_calcada_m"], row["d_p"], row["d_re"], collisions=[1, 1, 1])
        for _, row in vagos_gdf.iterrows()
    ]
    
    assert vagos_gdf.loc[0, "me_p"] == 100.0
    
    posts_gdf = gpd.GeoDataFrame(geometry=gpd.points_from_xy([365100], [7920050]), crs="EPSG:31984")
    buffers_dict = {"poste": generate_exclusion_buffers(posts_gdf, buffer_radius_m=1.5)}
    
    evaluated_gdf = apply_decision_matrix_exclusions(vagos_gdf, buffers_dict)
    
    assert evaluated_gdf.loc[0, "me_p"] == 100.0
    assert evaluated_gdf.loc[1, "me_p"] == 0.0
    
    final_gdf = select_best_species_for_centroids(evaluated_gdf, df_species)
    
    assert final_gdf.loc[0, "especie_ideal"] is not None
    assert final_gdf.loc[1, "especie_ideal"] is None
