import geopandas as gpd
import pandas as pd
import pytest
from src.config import DATA_DIR
from src.preprocessing.candidate_mask import filter_vacant_centroids
from src.metrics.spatial_metric import calculate_spatial_metric_value
from src.decision_matrix.buffers_exclusion import apply_decision_matrix_exclusions
from src.species_selection.botanical_engine import select_best_species_for_centroids


def test_integration_pipeline_vitoria():
    species_path = DATA_DIR / "vitoria_ilhadofrade" / "vitoria_especies.csv"
    if not species_path.exists():
        species_path = DATA_DIR / "vitoria_ilhadofrade" / "especies" / "vitoria_especies.csv"
    if not species_path.exists():
        pytest.skip(f"Dados reais de espécies não encontrados em {species_path}")
    df_species = pd.read_csv(species_path)
    assert not df_species.empty
    
    centroids_gdf = gpd.GeoDataFrame(
        {
            "ndvi": [0.12],
            "largura_calcada_m": [3.0],
            "d_p": [7.0],
            "d_re": [5.0],
            "d_tubulacao": [10.0],
            "d_bueiro": [12.0],
        },
        geometry=gpd.points_from_xy([368000], [7753000]),
        crs="EPSG:31984",
    )
    
    vagos_gdf = filter_vacant_centroids(centroids_gdf)
    vagos_gdf["me_p"] = [calculate_spatial_metric_value(3.0, 7.0, 5.0, collisions=[1, 1, 1])]
    
    evaluated_gdf = apply_decision_matrix_exclusions(vagos_gdf, {})
    final_gdf = select_best_species_for_centroids(evaluated_gdf, df_species)
    
    assert final_gdf.loc[0, "especie_ideal"] is not None
