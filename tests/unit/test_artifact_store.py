"""
Testes unitários para o módulo de armazenamento centralizado de artefatos.
"""

from pathlib import Path
import geopandas as gpd
import pytest
from shapely.geometry import Point

from src.config import (
    DEFAULT_CRS,
    OUTPUT_SUBDIR_ESPECIES,
    OUTPUT_SUBDIR_INDICES,
    OUTPUT_SUBDIR_MATRIZ,
    OUTPUT_SUBDIR_METRICA,
    OUTPUT_SUBDIR_VAGOS,
)
from src.io.artifact_store import (
    ArtifactStore,
    get_artifact_path,
    get_stage_output_dir,
    load_artifact_gdf,
    save_artifact_gdf,
)
from src.preprocessing.candidate_mask import save_candidate_centroids_artifact
from src.metrics.spatial_metric import save_spatial_metric_artifact
from src.decision_matrix.buffers_exclusion import save_decision_matrix_artifact
from src.species_selection.botanical_engine import save_species_selection_artifact


def test_get_stage_output_dir_mapping(tmp_path: Path) -> None:
    """Verifica resolução de subdiretórios por número e nome de estágio."""
    assert get_stage_output_dir("vagos", tmp_path).name == OUTPUT_SUBDIR_VAGOS
    assert get_stage_output_dir(2, tmp_path).name == OUTPUT_SUBDIR_VAGOS
    assert get_stage_output_dir("metrica", tmp_path).name == OUTPUT_SUBDIR_METRICA
    assert get_stage_output_dir(3, tmp_path).name == OUTPUT_SUBDIR_METRICA
    assert get_stage_output_dir("matriz", tmp_path).name == OUTPUT_SUBDIR_MATRIZ
    assert get_stage_output_dir(4, tmp_path).name == OUTPUT_SUBDIR_MATRIZ
    assert get_stage_output_dir("especies", tmp_path).name == OUTPUT_SUBDIR_ESPECIES
    assert get_stage_output_dir(5, tmp_path).name == OUTPUT_SUBDIR_ESPECIES
    assert get_stage_output_dir("indices", tmp_path).name == OUTPUT_SUBDIR_INDICES


def test_get_artifact_path_canonical(tmp_path: Path) -> None:
    """Verifica nomes canônicos de artefatos com e sem sufixo de índice."""
    path_vagos = get_artifact_path("vagos", "saomateus", "NDVI", ".gpkg", tmp_path)
    assert path_vagos.name == "pixels_vagos_saomateus_ndvi.gpkg"
    assert path_vagos.parent.name == OUTPUT_SUBDIR_VAGOS

    path_metrica = get_artifact_path(3, "colatina", "SAVI", ".gpkg", tmp_path)
    assert path_metrica.name == "metrica_espacial_colatina_savi.gpkg"
    assert path_metrica.parent.name == OUTPUT_SUBDIR_METRICA

    path_matriz = get_artifact_path("matriz", "linhares", "NDVI", ".gpkg", tmp_path)
    assert path_matriz.name == "matriz_decisao_linhares_ndvi.gpkg"
    assert path_matriz.parent.name == OUTPUT_SUBDIR_MATRIZ

    path_csv = get_artifact_path("especies", "vitoria", "NDVI", ".csv", tmp_path)
    assert path_csv.name == "especies_selecionadas_vitoria_ndvi.csv"
    assert path_csv.parent.name == OUTPUT_SUBDIR_ESPECIES


def test_artifact_store_class_roundtrip(tmp_path: Path) -> None:
    """Verifica salvamento e carregamento via instância de ArtifactStore."""
    store = ArtifactStore(base_dir=tmp_path)
    p = Point(365000, 7920000)
    gdf = gpd.GeoDataFrame(
        {"me_p": [85.0], "largura_calcada_m": [2.5]},
        geometry=[p],
        crs=DEFAULT_CRS,
    )

    saved_path = store.save_gdf(
        gdf=gdf,
        stage="metrica",
        municipio_slug="saomateus",
        spectral_index="NDVI",
    )
    assert saved_path.exists()
    assert saved_path == store.get_path("metrica", "saomateus", "NDVI")

    loaded_gdf = store.load_gdf(
        stage="metrica",
        municipio_slug="saomateus",
        spectral_index="NDVI",
    )
    assert len(loaded_gdf) == 1
    assert loaded_gdf.iloc[0]["me_p"] == 85.0
    assert loaded_gdf.crs.to_string() == DEFAULT_CRS


def test_functional_save_load_roundtrip(tmp_path: Path) -> None:
    """Verifica salvamento e carregamento funcional direto."""
    p = Point(365000, 7920000)
    gdf = gpd.GeoDataFrame(
        {"me_p": [70.0]},
        geometry=[p],
        crs=DEFAULT_CRS,
    )
    saved = save_artifact_gdf(
        gdf=gdf,
        stage="vagos",
        municipio_slug="colatina",
        spectral_index="NDVI",
        base_dir=tmp_path,
    )
    assert saved.exists()
    loaded = load_artifact_gdf(
        stage="vagos",
        municipio_slug="colatina",
        spectral_index="NDVI",
        base_dir=tmp_path,
    )
    assert len(loaded) == 1
    assert loaded.iloc[0]["me_p"] == 70.0


def test_load_artifact_not_found_raises(tmp_path: Path) -> None:
    """Verifica lançamento de FileNotFoundError se artefato não existir."""
    store = ArtifactStore(base_dir=tmp_path)
    with pytest.raises(FileNotFoundError, match="não encontrado"):
        store.load_gdf("vagos", "inexistente", spectral_index="NDVI")


def test_save_artifact_delegators(tmp_path: Path) -> None:
    """Verifica que as funções save_* delegam corretamente ao ArtifactStore."""
    p = Point(365000, 7920000)
    gdf = gpd.GeoDataFrame(
        {"largura_calcada_m": [2.5], "me_p": [90.0]},
        geometry=[p],
        crs=DEFAULT_CRS,
    )

    # 1. save_candidate_centroids_artifact
    out_vagos = save_candidate_centroids_artifact(
        gdf, "saomateus", output_dir=str(tmp_path), spectral_index="NDVI"
    )
    assert Path(out_vagos).exists()
    assert "01_Pixels_Vagos" in out_vagos

    # 2. save_spatial_metric_artifact
    out_metrica = save_spatial_metric_artifact(
        gdf, "saomateus", output_dir=str(tmp_path), spectral_index="NDVI"
    )
    assert Path(out_metrica).exists()
    assert "02_Metrica_Espacial" in out_metrica

    # 3. save_decision_matrix_artifact
    buf_dict = {"poste": gpd.GeoDataFrame(geometry=[p.buffer(1.5)], crs=DEFAULT_CRS)}
    out_matriz = save_decision_matrix_artifact(
        gdf, buf_dict, "saomateus", output_dir=str(tmp_path), spectral_index="NDVI"
    )
    assert Path(out_matriz).exists()
    assert "03_Matriz_Decisao" in out_matriz

    # 4. save_species_selection_artifact
    out_especies = save_species_selection_artifact(
        gdf, "saomateus", output_dir=str(tmp_path), spectral_index="NDVI"
    )
    assert Path(out_especies).exists()
    assert "04_Selecao_Especies" in out_especies
    assert Path(out_especies).with_suffix(".csv").exists()
